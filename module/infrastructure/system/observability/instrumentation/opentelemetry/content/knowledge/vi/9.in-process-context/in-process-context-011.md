# Kiểm tra và chẩn đoán Scope bị dùng sai

Trong OpenTelemetry Java, Context xác định các giá trị ngữ cảnh đang có hiệu lực, còn Scope quản lý khoảng thời gian một Context được kích hoạt trên luồng thực thi hiện tại. Khi gọi makeCurrent(), ứng dụng nhận một Scope; khi đóng Scope, Context trước đó được khôi phục. Cơ chế này giúp span con kế thừa đúng parent, baggage và các giá trị tương quan trong phạm vi xử lý.

Scope phải được quản lý đúng vòng đời. Nếu quên đóng, đóng sai thứ tự hoặc đóng trên thread khác với thread đã mở, Context có thể bị rò sang công việc tiếp theo hoặc bị khôi phục sai. Hậu quả thường không làm ứng dụng dừng ngay; thay vào đó, trace có thể nối nhầm request, span có parent không mong đợi, log mang trace ID sai hoặc baggage của một tác vụ xuất hiện trong tác vụ khác.

Với ứng dụng Java/Spring Boot, cách phòng tránh cơ bản là dùng try-with-resources, giữ Scope trong phạm vi đồng bộ ngắn và truyền Context qua executor/callback bằng cơ chế wrap. Khi có lỗi, cần xác định thread mở Scope, thread đóng Scope, thứ tự lồng nhau và Context trước/sau mỗi phạm vi. Bài này tập trung vào cách nhận diện, tái hiện và sửa các lỗi Scope thường gặp.

## Scope làm nhiệm vụ gì?

Context là cấu trúc dữ liệu bất biến; Scope là handle cho việc kích hoạt Context đó trong một phạm vi thực thi. Gọi context.makeCurrent() sẽ:

1. Ghi nhớ Context đang có hiệu lực trước đó.
2. Kích hoạt Context mới làm Context.current() trên luồng hiện tại.
3. Trả về Scope để ứng dụng đóng khi phạm vi kết thúc.

Khi Scope.close() được gọi đúng cách, ContextStorage khôi phục Context trước đó. Nếu Scope được lồng nhau, việc đóng phải theo thứ tự ngược với thứ tự mở:

~~~mermaid
sequenceDiagram
    participant T as Thread
    participant S as ContextStorage
    T->>S: Context A.makeCurrent()
    Note over T,S: A là current
    T->>S: Context B.makeCurrent()
    Note over T,S: B là current
    T->>S: B.close()
    Note over T,S: A được khôi phục
    T->>S: A.close()
    Note over T,S: Context ban đầu được khôi phục
~~~

Scope không phải bản sao của Context và không phải đối tượng cần truyền sang thread khác. Context có thể được giữ lại hoặc truyền qua tác vụ bất đồng bộ; Scope đại diện cho một lần kích hoạt Context trên thread nơi nó được tạo.

## Quy tắc vòng đời cần giữ

| Quy tắc | Ý nghĩa | Cách thực hiện |
|---|---|---|
| Đóng mọi Scope đã mở | Context trước đó cần được khôi phục | Dùng try-with-resources hoặc finally |
| Đóng theo thứ tự LIFO | Scope mở sau phải đóng trước | Lồng try-with-resources theo cấu trúc gọi |
| Đóng trên cùng thread | Scope gắn với ContextStorage của thread đã kích hoạt nó | Không chuyển Scope sang executor hoặc callback khác |
| Chỉ đóng một lần | Mỗi lần makeCurrent() có một lần đóng tương ứng | Không gọi close() ở nhiều nhánh độc lập |
| Giữ phạm vi ngắn | Tránh để Context tồn tại ngoài công việc cần nó | Đóng Scope ngay khi thao tác kết thúc |
| Truyền Context, không truyền Scope | Tác vụ khác cần snapshot Context để tự kích hoạt | Capture Context rồi dùng wrap hoặc makeCurrent() ở thread nhận |

Các quy tắc này áp dụng cho Scope của Context, kể cả Scope được trả về từ span.makeCurrent(). Việc gọi span.end() và việc đóng Scope là hai trách nhiệm khác nhau: end() kết thúc vòng đời span; close() khôi phục Context hiện tại.

## Lỗi 1: quên đóng Scope

Ví dụ không an toàn:

~~~java
public void processRequest() {
    Scope scope = requestContext.makeCurrent();
    orderService.process();
    // Không đóng scope.
}
~~~

Sau khi processRequest() kết thúc, Context của requestContext vẫn có thể còn là current trên thread đó. Nếu thread được tái sử dụng bởi thread pool, tác vụ kế tiếp có thể nhìn thấy span hoặc giá trị tương quan của request trước. Điều này làm trace mới nối nhầm vào trace cũ hoặc khiến log có trace ID không liên quan.

Cách sửa:

~~~java
public void processRequest() {
    try (Scope scope = requestContext.makeCurrent()) {
        orderService.process();
    }
}
~~~

try-with-resources bảo đảm Scope được đóng khi khối kết thúc bình thường, return sớm hoặc ném exception. Nếu không thể dùng try-with-resources, đặt close() trong finally:

~~~java
Scope scope = requestContext.makeCurrent();
try {
    orderService.process();
} finally {
    scope.close();
}
~~~

Không để việc đóng Scope phụ thuộc vào nhánh thành công. Mọi đường thoát sau khi makeCurrent() thành công đều phải đi qua vị trí đóng.

## Lỗi 2: đóng Scope sai thứ tự

Giả sử Context A được kích hoạt trước, sau đó Context B được kích hoạt bên trong A. Trạng thái mong đợi là B hiện hành trong phạm vi B; khi B đóng, A được khôi phục; khi A đóng, Context ban đầu được khôi phục.

Ví dụ sai khi tự quản lý close():

~~~java
Scope scopeA = contextA.makeCurrent();
Scope scopeB = contextB.makeCurrent();

scopeA.close(); // Sai: A được đóng trước khi B.
scopeB.close();
~~~

Đóng A trước làm ContextStorage khôi phục trạng thái trước A trong khi B vẫn đang được xem là phạm vi hiện hành. Khi B đóng sau đó, nó có thể khôi phục lại A dù A đã kết thúc. Kết quả là Context không trở về trạng thái mong đợi.

Hãy lồng các phạm vi để cấu trúc mã tự bảo đảm LIFO:

~~~java
try (Scope scopeA = contextA.makeCurrent()) {
    performOuterOperation();

    try (Scope scopeB = contextB.makeCurrent()) {
        performInnerOperation();
    }

    // Context A lại là current ở đây.
}
// Context trước A được khôi phục ở đây.
~~~

Nếu phải lưu Scope vào biến và đóng thủ công, hãy tổ chức một khối finally lồng nhau để bảo đảm Scope mở sau được đóng trước. Tránh lưu nhiều Scope trong collection rồi đóng theo thứ tự không xác định.

## Lỗi 3: đóng Scope trên thread khác

Scope được tạo khi một Context được kích hoạt trên một thread. Với ContextStorage dựa trên ThreadLocal, việc gọi close() trên thread khác không thể khôi phục ThreadLocal của thread ban đầu. Vì vậy, không chuyển Scope qua CompletableFuture, executor, scheduler hoặc callback để đóng ở nơi khác.

Ví dụ sai về mặt vòng đời:

~~~java
Scope scope = context.makeCurrent();

executor.execute(() -> {
    // Không đóng Scope được tạo ở thread gọi.
    scope.close();
});
~~~

Thread gửi đã kích hoạt Context nhưng không đóng Scope trên chính thread đó. Thread nhận lại cố đóng Scope mà nó không sở hữu. Context trên thread gửi có thể bị rò, còn trạng thái trên thread nhận cũng có thể bị thay đổi không đúng dự kiến.

Cách đúng là truyền Context sang tác vụ và tạo Scope mới trên thread thực thi:

~~~java
Context captured = Context.current();

executor.execute(() -> {
    try (Scope scope = captured.makeCurrent()) {
        performBackgroundWork();
    }
});
~~~

Ở ví dụ này, thread nhận tự mở và đóng Scope từ Context được capture. Có thể dùng Context.wrap() để wrapper tự quản lý Scope, khi đó không cần mở thêm một Scope cho cùng Context:

~~~java
Context captured = Context.current();
executor.execute(captured.wrap(() -> performBackgroundWork()));
~~~

Quy tắc là truyền dữ liệu Context, để thread nhận tự kích hoạt và tự đóng Scope của nó. Không truyền Scope từ thread gửi.

## Lỗi 4: Scope bị đóng hai lần hoặc bị đóng từ nhiều nhánh

Một Scope đại diện cho một lần kích hoạt. Mỗi lần makeCurrent() cần một lần close() tương ứng. Không dựa vào giả định rằng gọi close() nhiều lần luôn an toàn; hành vi kiểm tra và cảnh báo có thể phụ thuộc ContextStorage và phiên bản thư viện.

Ví dụ dễ gây lỗi:

~~~java
Scope scope = context.makeCurrent();
try {
    performOperation();
} catch (RuntimeException error) {
    scope.close();
    throw error;
} finally {
    scope.close(); // Có thể đóng lần thứ hai.
}
~~~

Cách sửa là để một vị trí duy nhất sở hữu việc đóng:

~~~java
Scope scope = context.makeCurrent();
try {
    performOperation();
} finally {
    scope.close();
}
~~~

Ưu tiên try-with-resources để trình biên dịch và cấu trúc khối lệnh quản lý việc đóng:

~~~java
try (Scope scope = context.makeCurrent()) {
    performOperation();
}
~~~

Không gọi close() ở catch rồi lại gọi trong finally. Nếu có nhiều tầng cần quản lý Context, mỗi tầng nên tự mở Scope của mình và đóng trong chính phạm vi đó.

## Lỗi 5: giữ Scope qua thời gian chờ hoặc callback bất đồng bộ

Một Scope thường được kích hoạt trên thread hiện tại. Giữ nó mở trong lúc chờ I/O hoặc future có thể khiến thread đó tiếp tục mang Context trong khi đã chuyển sang việc khác. Nếu callback chạy trên thread khác, Scope cũng không thể tự di chuyển theo callback.

Ví dụ không nên làm:

~~~java
Scope scope = context.makeCurrent();
try {
    return remoteClient.callAsync()
        .whenComplete((value, error) -> scope.close());
} catch (RuntimeException error) {
    scope.close();
    throw error;
}
~~~

Callback có thể chạy trên thread khác; đồng thời Scope của thread gọi bị giữ mở trong toàn bộ thời gian chờ. Cả hai điều này đều làm vòng đời Context khó dự đoán.

Thay vào đó, đóng Scope ngay sau khi đăng ký công việc, rồi kích hoạt Context được capture bên trong callback:

~~~java
Context captured = Context.current();
CompletionStage<Result> stage;

try (Scope scope = captured.makeCurrent()) {
    stage = remoteClient.callAsync();
}

return stage.whenComplete((value, error) -> {
    try (Scope callbackScope = captured.makeCurrent()) {
        continueWorkflow(value, error);
    }
});
~~~

Nếu cần span bao phủ toàn bộ thời gian của tác vụ bất đồng bộ, giữ đối tượng Span cho đến khi callback hoàn tất và gọi span.end() trong callback. Tuy nhiên, Scope vẫn chỉ được mở trong từng đoạn callback trên thread thực thi tương ứng. Không giữ Scope xuyên suốt thời gian chờ.

## Lỗi 6: rò Context trong thread pool

Thread pool tái sử dụng thread cho nhiều tác vụ. Nếu một tác vụ không đóng Scope, tác vụ sau có thể nhìn thấy Context còn sót. Triệu chứng thường không ổn định: chỉ một số request có trace ID sai, lỗi xuất hiện khi tải cao hoặc phụ thuộc thread nào được executor chọn.

Một kịch bản điển hình:

~~~mermaid
flowchart TD
    A["Task 1 trên worker thread"] --> B["Kích hoạt Context của request A"]
    B --> C["Quên đóng Scope"]
    C --> D["Worker thread được tái sử dụng"]
    D --> E["Task 2 của request B"]
    E --> F["Context A còn sót bị nhìn thấy"]
    F --> G["Trace hoặc log của B bị gắn nhầm"]
~~~

Để điều tra, ghi nhận thread name, trace ID, span ID và một correlation ID không nhạy cảm tại điểm bắt đầu/kết thúc tác vụ. So sánh Context.current() trước khi mở Scope, bên trong Scope và sau khi đóng. Trong kiểm thử, chạy nhiều tác vụ tuần tự trên cùng một single-thread executor để tăng khả năng tái hiện rò Context.

Để phòng tránh:

- Dùng Context.wrap(Runnable) hoặc Context.wrap(Callable) khi truyền tác vụ.
- Đóng mọi Scope bằng try-with-resources.
- Không lưu Scope vào field của singleton hoặc object dùng chung giữa request.
- Không dùng static mutable variable để lưu Context hiện tại.
- Kiểm tra Context.current() sau khi callback hoặc tác vụ kết thúc.
- Không tự wrap thêm nếu Java Agent, Spring hoặc framework đã quản lý context propagation; xác định một cơ chế rõ ràng.

## Chẩn đoán bằng Context.current() và Span.current()

Khi nghi ngờ Scope bị dùng sai, hãy kiểm tra Context tại các ranh giới quan trọng:

1. Trước khi gọi makeCurrent().
2. Ngay sau khi Scope được mở.
3. Trước khi Scope đóng.
4. Ngay sau khi Scope đóng.
5. Khi một tác vụ bắt đầu trên executor hoặc callback.

Có thể ghi nhận định danh span hiện tại mà không cần xuất toàn bộ Context:

~~~java
private void logCurrentTrace(String location) {
    Span span = Span.current();
    SpanContext spanContext = span.getSpanContext();

    if (spanContext.isValid()) {
        logger.debug(
            "Context at {}: traceId={}, spanId={}, thread={}",
            location,
            spanContext.getTraceId(),
            spanContext.getSpanId(),
            Thread.currentThread().getName()
        );
    } else {
        logger.debug(
            "Context at {} has no valid current span; thread={}",
            location,
            Thread.currentThread().getName()
        );
    }
}
~~~

Ví dụ này chỉ ghi trace ID, span ID và thread name. Không dump toàn bộ Context, baggage hoặc environment vào log vì chúng có thể chứa dữ liệu nhạy cảm. Nếu dùng correlation ID tùy chỉnh, hãy ghi giá trị đã được kiểm soát và tuân thủ chính sách dữ liệu của ứng dụng.

Mẫu kiểm tra trước/sau Scope:

~~~java
logCurrentTrace("before-scope");
try (Scope scope = requestContext.makeCurrent()) {
    logCurrentTrace("inside-scope");
    handleRequest();
}
logCurrentTrace("after-scope");
~~~

Kết quả mong đợi là Context bên trong phản ánh span của requestContext; sau khi Scope đóng, span trước đó được khôi phục. Nếu sau Scope vẫn thấy span vừa đóng hoặc thấy Context của request khác, hãy kiểm tra Scope có bị bỏ quên, đóng sai thứ tự hoặc có thread nào khác đang sử dụng chung Scope hay không.

## Bật kiểm tra nghiêm ngặt trong môi trường phát triển

OpenTelemetry Java Context có chế độ strict context checking trong một số phiên bản. Có thể bật bằng system property sau khi xác nhận phiên bản thư viện đang dùng hỗ trợ:

~~~bash
java -Dio.opentelemetry.context.enableStrictContext=true -jar app.jar
~~~

Chế độ strict giúp phát hiện một số lỗi như Scope không được đóng đúng cách, đóng sai thứ tự hoặc đóng trên thread không phù hợp. Dùng nó trong môi trường phát triển và kiểm thử để tìm lỗi sớm. Không coi việc không có cảnh báo là bằng chứng duy nhất rằng mọi Context đều được truyền đúng; vẫn cần kiểm tra trace thực tế và các nhánh bất đồng bộ.

Nếu phiên bản thư viện không hỗ trợ property này hoặc đang dùng ContextStorage tùy chỉnh, hãy xem tài liệu đúng phiên bản và cơ chế ContextStorage đang được nạp. Không tự triển khai ContextStorage riêng chỉ để che cảnh báo, vì điều đó có thể làm mất các bảo đảm vòng đời.

## Tích hợp Spring MVC, @Async và WebFlux

Trong Spring MVC, Java Agent hoặc Spring Boot instrumentation thường kích hoạt Context trong lúc xử lý request. Mã nghiệp vụ chạy đồng bộ trong phạm vi đó có thể đọc Span.current(). Không nên tự mở một Scope khác cho cùng một Context chỉ vì muốn truy cập span; chỉ mở Scope mới khi thực sự cần kích hoạt một Context khác.

Với phương thức @Async hoặc TaskExecutor, việc thực thi có thể chuyển sang thread pool. Cần bảo đảm executor được cấu hình context propagation phù hợp với phiên bản Spring/OpenTelemetry đang dùng. Một TaskDecorator có thể wrap Runnable bằng Context được capture khi submit, nhưng không nên cài đặt đồng thời nhiều lớp propagation có chức năng giống nhau mà chưa kiểm tra thứ tự.

Spring WebFlux dùng Reactor Context để mang dữ liệu qua chuỗi toán tử reactive. Reactor Context khác với OpenTelemetry Context và không được quản lý bằng cách giữ một Scope mở từ lúc tạo publisher đến khi subscribe hoàn tất. Dùng instrumentation và cơ chế context propagation tương ứng để kết nối hai hệ thống; với custom operator hoặc scheduler, kiểm thử việc chuyển thread và khôi phục Context.

## Quy trình khoanh vùng lỗi Scope

Khi phát hiện trace nối nhầm hoặc Context không được khôi phục, thực hiện theo thứ tự:

1. **Xác định thread:** ghi thread mở Scope và thread đóng Scope; nếu khác nhau, kiểm tra cách truyền tác vụ.
2. **Tìm điểm mở:** tìm các lời gọi makeCurrent() và xác định ai sở hữu Scope tương ứng.
3. **Tìm mọi đường thoát:** kiểm tra return sớm, exception, cancellation và callback để bảo đảm đều đóng Scope.
4. **Kiểm tra thứ tự:** dựng lại thứ tự mở/đóng của các Scope lồng nhau; xác nhận đóng theo LIFO.
5. **Kiểm tra số lần đóng:** tìm các close() ở catch, finally và callback có thể cùng chạy.
6. **Kiểm tra thread pool:** chạy lại với executor một thread và nhiều tác vụ liên tiếp để phát hiện Context rò.
7. **Kiểm tra framework:** xác định Java Agent, Spring starter, TaskDecorator hoặc Reactor instrumentation đã thực hiện propagation chưa.
8. **Bật strict checking:** nếu phiên bản hỗ trợ, bật trong test hoặc môi trường phát triển và xử lý cảnh báo tại nguồn.
9. **Đối chiếu trace:** xem parent span ID, trace ID, span duration và log correlation sau khi sửa.

Không nên sửa lỗi bằng cách gọi Context.root() ở mọi nơi hoặc chủ động xóa Context trước mỗi tác vụ. Cách đó có thể che triệu chứng nhưng làm đứt trace hợp lệ. Hãy khôi phục đúng Context trước đó bằng cách đóng Scope đúng thread và đúng thứ tự.

## Kiểm thử Scope trong Java

Một bộ kiểm thử nên xác minh Context được khôi phục sau cả thành công lẫn exception:

~~~java
Context before = Context.current();
Context request = before.with(REQUEST_ID, "req-test");

try (Scope scope = request.makeCurrent()) {
    assertThat(Context.current().get(REQUEST_ID)).isEqualTo("req-test");
    performOperation();
}

assertThat(Context.current()).isSameAs(before);
~~~

Kiểm tra nhánh exception:

~~~java
Context before = Context.current();
Context request = before.with(REQUEST_ID, "req-failure");

assertThatThrownBy(() -> {
    try (Scope scope = request.makeCurrent()) {
        throw new IllegalStateException("test failure");
    }
}).isInstanceOf(IllegalStateException.class);

assertThat(Context.current()).isSameAs(before);
~~~

Kiểm tra truyền Context qua executor bằng single-thread executor:

~~~java
ExecutorService executor = Executors.newSingleThreadExecutor();
Context captured = Context.current().with(REQUEST_ID, "req-async");

try {
    Future<String> result = executor.submit(
        captured.wrap(() -> Context.current().get(REQUEST_ID))
    );
    assertThat(result.get()).isEqualTo("req-async");
} finally {
    executor.shutdown();
}
~~~

Các ví dụ giả định đã khai báo REQUEST_ID và các thư viện kiểm thử tương ứng. Ngoài giá trị custom key, nên kiểm tra Span.current() trước, trong và sau Scope; xác nhận tác vụ tiếp theo trên cùng executor không nhìn thấy Context của tác vụ trước. Khi kiểm tra Scope, không cố tình đóng trên thread khác trong test thường xuyên vì hành vi đó là vi phạm hợp đồng; nếu cần xác minh cảnh báo strict, cô lập test để lỗi không ảnh hưởng các test khác.

## Bảng triệu chứng và hướng xử lý

| Triệu chứng quan sát | Nguyên nhân có thể | Hướng xử lý ưu tiên |
|---|---|---|
| Trace của request mới có parent thuộc request trước | Scope bị quên đóng hoặc Context thread pool bị rò | Đóng Scope trong finally; kiểm tra tác vụ trên cùng worker thread |
| Context sau khối xử lý không trở về giá trị ban đầu | Đóng Scope sai thứ tự hoặc đóng thiếu | Dùng try-with-resources lồng nhau theo LIFO |
| Strict context báo close trên thread khác | Scope được truyền sang callback/executor | Truyền Context và mở Scope mới trên thread nhận |
| Một số callback có trace, một số callback thành root | Context không được capture hoặc propagation không nhất quán | Capture Context tại nơi submit và dùng wrapper |
| Log có trace ID nhưng span không nằm trong trace mong đợi | MDC hoặc log correlation còn giá trị cũ, hoặc Context hiện tại bị rò | So sánh Span.current() với MDC; kiểm tra cleanup và instrumentation logging |
| Test đơn lẻ chạy qua nhưng test suite lỗi ngẫu nhiên | Thread pool dùng chung bị rò Context giữa test | Dùng executor cô lập, đóng Scope và shutdown executor trong finally |
| Context bị mất sau khi chuyển sang Reactor scheduler | Thiếu hoặc cấu hình sai Reactor context propagation | Kiểm tra instrumentation và cơ chế Reactor/OpenTelemetry tương ứng |

## Checklist trước khi đưa xử lý Context vào production

- Mọi makeCurrent() đều có một close() tương ứng.
- Scope luôn đóng trong try-with-resources hoặc finally.
- Các Scope lồng nhau được đóng theo thứ tự LIFO.
- Scope chỉ được đóng trên thread đã tạo nó.
- Không truyền Scope qua executor, CompletableFuture hoặc callback.
- Context được capture và truyền sang tác vụ async bằng wrapper hoặc integration được hỗ trợ.
- Không giữ Scope mở trong lúc chờ I/O hoặc future hoàn tất.
- Không lưu Scope trong field dùng chung hoặc static mutable state.
- Context.current() sau xử lý phản ánh đúng Context trước đó.
- Java Agent, Spring starter, @Async và Reactor không bị cấu hình context propagation trùng lặp.
- Log chẩn đoán không làm lộ baggage, secret hoặc dữ liệu cá nhân.
- Strict context checking được cân nhắc bật trong test/dev nếu phiên bản hỗ trợ.
- Trace thực tế được kiểm tra để xác nhận parent, trace ID và log correlation đúng.

Scope là cơ chế quản lý thời gian một Context được kích hoạt, vì vậy lỗi Scope thường biểu hiện thành lỗi tương quan dữ liệu thay vì lỗi chức năng dễ nhận thấy. Hãy giữ Scope ngắn, đóng trên đúng thread và theo thứ tự ngược với lúc mở. Khi công việc chuyển sang thread khác, truyền Context để thread nhận tự kích hoạt và khôi phục nó. Kết hợp try-with-resources, kiểm tra Context trước/sau phạm vi, test với thread pool và strict context checking sẽ giúp phát hiện sớm lỗi rò hoặc khôi phục Context sai trong ứng dụng Java/Spring Boot.
