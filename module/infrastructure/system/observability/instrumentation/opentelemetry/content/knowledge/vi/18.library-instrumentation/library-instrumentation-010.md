# Giữ nguyên kết quả, ngoại lệ, cơ chế hủy và hành vi của thư viện

Instrumentation một thư viện Java cần bổ sung dữ liệu quan sát mà không làm thay đổi hợp đồng mà người gọi đang dựa vào. Người dùng thư viện kỳ vọng cùng chữ ký API, cùng giá trị trả về, cùng loại và cùng instance exception, cùng quy tắc timeout/cancellation, thứ tự callback và đặc tính đồng bộ hay bất đồng bộ. Nếu instrumentation vô tình đổi một trong các hành vi này, lỗi quan sát có thể trở thành lỗi nghiệp vụ.

Với module OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY, custom instrumentation thường được dùng khi Java Agent chưa hỗ trợ một thư viện hoặc một thao tác đặc thù. Nguyên tắc cốt lõi là **instrumentation phải quan sát hoạt động của thư viện, không trở thành một phần làm thay đổi semantics của nó**. Hãy tạo span quanh ranh giới phù hợp, ghi nhận kết quả và lỗi, rồi trả quyền điều khiển về cho thư viện theo đúng cách ban đầu.

## 1. Hợp đồng hành vi cần bảo toàn

Một API thư viện không chỉ được định nghĩa bởi tên method và kiểu trả về. Người gọi còn phụ thuộc vào các thuộc tính hành vi:

- Giá trị trả về, bao gồm null, object identity và các giá trị biên.
- Loại exception, checked/unchecked, nguyên nhân và instance được ném.
- Thời điểm exception xuất hiện: ngay trong lời gọi hay sau đó qua Future/callback.
- Cơ chế hủy, kết quả của cancel và trạng thái isCancelled/isDone.
- Timeout và cách xử lý InterruptedException.
- Blocking hay non-blocking; thread nào chạy callback.
- Thứ tự, số lần gọi và khả năng reentrant của callback.
- Backpressure, demand và thứ tự signal của reactive/stream API.
- Ownership và lifecycle của stream, iterator, connection hoặc resource.
- Tính lazy, side effect và thứ tự đánh giá.

Instrumentation có thể tạo thêm span, event hoặc attributes. Nó không nên tự ý thay đổi những thuộc tính trên.

## 2. Wrapper phải trong suốt với caller

Một wrapper instrumentation thường nằm quanh lời gọi thư viện:

~~~mermaid
flowchart LR
    A["Caller"] --> B["Instrumentation wrapper"]
    B --> C["Library operation"]
    C --> D["Original result / exception"]
    D --> B
    B --> E["Record telemetry"]
    B --> F["Return same result or rethrow"]
    F --> A
~~~

Wrapper nhận đầu vào, gọi operation đúng một lần, quan sát kết quả hoặc exception, sau đó trả kết quả hoặc ném lại exception. Không retry, không sửa tham số, không tự chuyển đổi giá trị và không nuốt lỗi.

Các câu hỏi cần trả lời trước khi viết wrapper:

1. Method có thể trả null không?
2. Method có ném checked exception không?
3. Caller có dựa vào identity của object trả về không?
4. Method có thể trả Future/CompletionStage/Publisher hoặc stream lazy không?
5. Cancellation có phải kết quả bình thường của API không?
6. Method có thể được gọi lại hoặc chạy đồng thời không?
7. Có instrumentation sẵn trong Java Agent cho cùng method không?

Nếu chưa hiểu hợp đồng gốc, hãy đọc tài liệu API hoặc kiểm thử hành vi của thư viện trước khi thêm instrumentation.

## 3. Instrument lời gọi đồng bộ mà không đổi kết quả

Với method đồng bộ trả về một giá trị, có thể dùng Callable làm abstraction nội bộ để giữ cả kết quả lẫn checked exception.

~~~java
<T> T instrument(
        Tracer tracer,
        String spanName,
        Callable<T> operation) throws Exception {

    Span span = tracer.spanBuilder(spanName)
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();

    try (Scope scope = span.makeCurrent()) {
        return operation.call();
    } catch (Exception | Error failure) {
        span.recordException(failure);
        span.setStatus(StatusCode.ERROR);
        throw failure;
    } finally {
        span.end();
    }
}
~~~

Ví dụ gọi wrapper:

~~~java
Order order = instrument(
    tracer,
    "orders.load",
    () -> orderLibrary.load(orderId)
);
~~~

Cách này giữ nguyên giá trị trả về của operation. Nếu operation ném exception, wrapper ghi nhận rồi ném lại chính object exception đó; nó không đổi checked exception thành RuntimeException và không bọc trong một exception mới.

Trong code production, cần bảo đảm lỗi nội bộ của instrumentation không che mất kết quả hoặc exception của thư viện. Exporter nên xử lý bất đồng bộ qua SDK; không thực hiện network export đồng bộ trong wrapper. Nếu một instrumentation hook có thể ném lỗi runtime, hãy cô lập lỗi đó theo chính sách best-effort và giữ nguyên lỗi gốc của thư viện.

## 4. Không đổi loại hoặc identity của exception

Đây là lỗi thường gặp khi viết instrumentation:

~~~java
try {
    return library.execute(request);
} catch (Exception exception) {
    span.recordException(exception);
    throw new RuntimeException(exception);
}
~~~

Đoạn code trên thay đổi exception mà caller nhận được. Caller đang bắt một loại exception cụ thể có thể không còn bắt được lỗi sau khi wrapper đổi nó thành RuntimeException.

Cách đúng là ghi nhận rồi ném lại cùng exception:

~~~java
try {
    return library.execute(request);
} catch (IOException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

Các quy tắc:

- Giữ nguyên exception class.
- Giữ nguyên exception instance khi hợp đồng cho phép ném lại cùng instance.
- Giữ nguyên cause và suppressed exceptions.
- Không đổi checked exception thành unchecked exception.
- Không thay exception bằng một lỗi telemetry.
- Không retry sau khi exception xảy ra trừ khi thư viện vốn có retry semantics đó.
- Không ghi nhận cùng một exception nhiều lần ở mọi lớp wrapper nếu tạo trace noise.

Với generic wrapper dùng Callable, catch Exception và Error rồi rethrow cùng biến giúp giữ nguyên object được ném. Không bắt Throwable rồi nuốt lỗi; Error như OutOfMemoryError hoặc LinkageError không phải lỗi nghiệp vụ để instrumentation bỏ qua.

## 5. Span lifecycle và Scope lifecycle là hai việc khác nhau

Span mô tả khoảng thời gian của operation. Scope xác định Context nào đang current trên luồng thực thi hiện tại. Scope thường chỉ nên mở trong lúc code đồng bộ đang chạy; span có thể sống lâu hơn nếu operation hoàn tất bất đồng bộ.

~~~java
Span span = tracer.spanBuilder("cache.refresh").startSpan();

try (Scope scope = span.makeCurrent()) {
    cache.refresh(key);
} finally {
    span.end();
}
~~~

Trong ví dụ đồng bộ, operation kết thúc trước khi method trả về nên Scope và span đều được đóng ở cuối lời gọi.

Không giữ Scope mở qua ranh giới thread hoặc cho đến khi một Future hoàn tất. Scope là trạng thái context của luồng hiện tại; giữ nó lâu có thể làm log hoặc span khác nhận nhầm context. Với operation bất đồng bộ, capture Context chứa span rồi kích hoạt nó trong callback hoàn tất.

## 6. Không đổi blocking, thread hoặc thứ tự thực thi

Instrumentation không nên:

- Tạo thread mới chỉ để gọi method thư viện.
- Chuyển lời gọi từ caller thread sang executor khác.
- Chờ Future hoàn tất nếu API ban đầu trả Future ngay.
- Thêm synchronized hoặc lock quanh method.
- Thêm sleep, polling hoặc retry.
- Đổi callback từ synchronous sang asynchronous hoặc ngược lại.
- Thay đổi thứ tự callback.
- Gọi callback nhiều hơn một lần.
- Giữ lock trong lúc export telemetry.
- Gọi API logging có thể re-enter chính thư viện đang instrument.

Một wrapper có thêm thread hoặc blocking có thể làm thay đổi latency, thread affinity, transaction context, thread-local state và thứ tự xử lý. Nếu cần đo thời gian, dùng timestamp/span duration trong SDK; không tạo cơ chế đo riêng làm thay đổi đường chạy.

## 7. Instrument method trả về CompletionStage

Với API trả về CompletionStage hoặc CompletableFuture, method thường hoàn tất trước khi operation thực sự hoàn tất. Span cần bắt đầu trước lời gọi thư viện và kết thúc khi stage đạt trạng thái terminal.

Một cách tiếp cận minh họa:

~~~java
<T> CompletionStage<T> instrumentAsync(
        Tracer tracer,
        String spanName,
        Supplier<CompletionStage<T>> operation) {

    Span span = tracer.spanBuilder(spanName).startSpan();
    Context spanContext = Context.current().with(span);

    CompletionStage<T> stage;
    try (Scope scope = span.makeCurrent()) {
        stage = operation.get();
    } catch (RuntimeException | Error failure) {
        span.recordException(failure);
        span.setStatus(StatusCode.ERROR);
        span.end();
        throw failure;
    }

    if (stage == null) {
        span.end();
        return null;
    }

    try {
        stage.whenComplete(
            spanContext.wrapBiConsumer((value, failure) -> {
                try {
                    if (failure != null) {
                        if (failure instanceof CancellationException) {
                            span.addEvent("operation.cancelled");
                        } else {
                            span.recordException(failure);
                            span.setStatus(StatusCode.ERROR);
                        }
                    }
                } finally {
                    span.end();
                }
            })
        );
    } catch (RuntimeException instrumentationFailure) {
        // Không thay đổi stage hoặc kết quả mà caller nhận được.
        span.end();
    }

    return stage;
}
~~~

Đây là mẫu minh họa; cần điều chỉnh theo phiên bản OpenTelemetry API và loại CompletionStage thực tế. Điểm quan trọng là trả lại đúng stage gốc. Phương thức whenComplete tạo một stage phụ thuộc; wrapper không trả stage phụ thuộc đó vì nó có thể làm thay đổi object identity, cancellation propagation hoặc các semantics mà caller đang dựa vào.

Không gọi get() hoặc join() để chờ stage chỉ nhằm kết thúc span. Việc đó biến API non-blocking thành blocking và có thể gây deadlock nếu callback cần thread hiện tại.

## 8. Cancellation là một kết quả cần được bảo toàn

Cancellation có thể là một phần bình thường trong hợp đồng của thư viện. Ví dụ, caller hủy request khi client disconnect, timeout hoặc không còn cần kết quả.

Instrumentation cần:

- Không tự gọi cancel nếu caller không yêu cầu.
- Không đổi CancellationException thành một exception khác.
- Không biến cancellation thành success.
- Không tự đánh dấu mọi cancellation là lỗi hệ thống.
- Ghi nhận cancellation như event hoặc outcome riêng khi phù hợp.
- Kết thúc span khi operation thật sự chuyển sang trạng thái terminal.
- Giữ nguyên kết quả boolean của Future.cancel(mayInterruptIfRunning).

Với CompletableFuture, callback hoàn tất có thể nhận CancellationException. Hãy phân biệt cancellation với lỗi thực thi thông thường. Việc có đặt span status ERROR hay không cần theo semantics của operation và chính sách telemetry; không nên mặc định mọi cancellation đều là lỗi.

## 9. Không thay đổi Future contract

Future cung cấp các hành vi như get, get(timeout), cancel, isCancelled và isDone. Instrumentation không được chờ kết quả hoặc thay đổi cách caller điều khiển Future.

Nếu phải bọc Future để quan sát cancellation, wrapper cần delegate đầy đủ:

| Method | Hành vi cần giữ |
|---|---|
| get() | Giữ blocking và exception semantics của delegate |
| get(timeout, unit) | Giữ timeout, TimeUnit và exception semantics |
| cancel(boolean) | Trả đúng boolean từ delegate và chuyển nguyên tham số |
| isCancelled() | Trả đúng trạng thái delegate |
| isDone() | Trả đúng trạng thái delegate |

Tuy nhiên, wrapper Future tạo object mới nên có thể thay đổi identity, concrete type, equality hoặc hành vi code phụ thuộc implementation. Chỉ dùng wrapper khi API cho phép và đã kiểm thử các đặc tính này. Nếu không, instrument tại task execution boundary hoặc dùng hook được thư viện hỗ trợ.

## 10. Timeout và interruption

Timeout có thể được biểu diễn theo nhiều cách: method ném TimeoutException, Future.get(timeout) ném TimeoutException, HTTP client trả response timeout hoặc thư viện tự hủy operation.

Instrumentation cần ghi nhận đúng tầng phát sinh timeout. Không tự đặt timeout mới nếu thư viện chưa có. Không đổi timeout caller truyền vào. Không kéo dài thời gian chờ chỉ để chờ telemetry.

Nếu bắt InterruptedException để ghi nhận rồi ném lại, phải giữ nguyên semantics interrupt. Nếu code không tiếp tục ném InterruptedException và quyết định xử lý nó, cần khôi phục interrupt flag theo hợp đồng của API.

~~~java
try {
    return library.awaitResult(timeout, unit);
} catch (InterruptedException failure) {
    span.addEvent("operation.interrupted");
    Thread.currentThread().interrupt();
    throw failure;
} catch (TimeoutException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

Ví dụ này giả định method khai báo cả hai exception và việc khôi phục interrupt flag phù hợp với hợp đồng của thư viện. Không khôi phục cờ một cách máy móc nếu API gốc đã có quy tắc xử lý interruption riêng; hãy giữ nguyên hành vi mà caller mong đợi.

## 11. Callback API và callback identity

Một số thư viện nhận callback như Listener, Handler, CompletionHandler hoặc Consumer. Để tạo span quanh callback, instrumentation có thể cần wrap callback. Việc này có thể thay đổi identity và concrete type của callback, vì vậy phải xem đó là thay đổi có rủi ro.

Nếu buộc phải wrap:

- Chuyển tiếp mọi phương thức mà interface yêu cầu.
- Gọi callback gốc đúng số lần và đúng thứ tự.
- Truyền nguyên đối số và giữ nguyên null.
- Giữ nguyên exception callback ném ra theo hợp đồng.
- Không tự gọi callback khi đăng ký hoặc hủy.
- Không thay đổi thread gọi callback.
- Không giữ callback lâu hơn lifecycle cần thiết.
- Xem xét equals/hashCode/toString nếu thư viện dùng callback làm key.

Ưu tiên extension point hoặc instrumentation hook chính thức của thư viện nếu có. Nếu callback identity là một phần hợp đồng, không bọc callback ở tầng public API; hãy instrument tại điểm thực thi bên trong thư viện hoặc dùng Java Agent extension.

## 12. Reactive Publisher: giữ backpressure và signal

Với Reactor, RxJava hoặc Reactive Streams, method có thể trả Publisher trước khi công việc bắt đầu. Operation thường chỉ bắt đầu khi subscriber subscribe.

Instrumentation phải tôn trọng lifecycle:

- Tạo span theo subscription nếu mỗi subscription là một lần thực thi.
- Không subscribe nội bộ chỉ để đo thời gian.
- Không request thêm element ngoài demand của subscriber.
- Không buffer hoặc drop element.
- Không đổi thứ tự onNext, onError và onComplete.
- Chuyển tiếp cancel đúng một lần.
- Giữ nguyên error signal và object lỗi.
- Không đổi scheduler hoặc thread.
- Kích hoạt Context phù hợp khi callback xử lý signal.

Không tạo một span duy nhất tại thời điểm Publisher được xây dựng rồi kết thúc ngay khi method trả về; thời gian đó thường chỉ đo việc tạo pipeline chứ không đo operation. Cũng không giữ Scope ThreadLocal mở suốt reactive pipeline vì signal có thể chạy trên nhiều thread.

Dùng instrumentation chính thức của Reactor hoặc thư viện nếu có. Custom operator cần được kiểm thử với nhiều subscription, cancel, retry, error, empty completion và backpressure.

## 13. Stream, Iterator và API lazy

Một số thư viện trả về Stream, Iterator, Iterable hoặc cursor mà dữ liệu chỉ được đọc khi caller tiêu thụ. Nếu span kết thúc ngay khi method tạo stream trả về, span chỉ đo thời gian tạo đối tượng chứ không đo thời gian đọc dữ liệu.

Có thể instrument quá trình tiêu thụ bằng wrapper cho iterator hoặc stream, nhưng wrapper có thể làm thay đổi identity, concrete type, characteristics, close behavior hoặc parallel semantics.

Các nguyên tắc:

- Không consume stream trước caller.
- Không gọi iterator hoặc spliterator thêm lần để đo.
- Không đổi thứ tự element.
- Không buffer toàn bộ dữ liệu.
- Giữ nguyên exception xảy ra khi lazy evaluation.
- Giữ nguyên close/close handler và ownership.
- Không đổi parallel/sequential mode.
- Không giữ span mở nếu caller bỏ dở mà không đóng resource; xác định rõ cách kết thúc và cleanup.

Với cursor/database result, không đóng resource do caller sở hữu. Nếu API có hook close rõ ràng, có thể kết thúc span khi cursor đóng; cần tránh làm close được gọi hai lần hoặc đổi exception của close.

## 14. Đặt span boundary đúng với semantics của thư viện

Span name nên mô tả operation ổn định, không chứa dữ liệu động. Span kind phải phản ánh vai trò thực tế:

- INTERNAL cho logic thư viện chạy trong process.
- CLIENT cho lời gọi đến dependency bên ngoài nếu thư viện là client.
- SERVER cho điểm nhận request nếu thư viện thực sự cung cấp server boundary.
- PRODUCER/CONSUMER cho thao tác messaging theo semantics tương ứng.

Không tạo INTERNAL span bao quanh mọi method nhỏ. Chọn operation có ý nghĩa chẩn đoán như cache.lookup, database.transaction hoặc message.publish. Nếu HTTP client instrumentation đã tạo CLIENT span, custom instrumentation không nên tạo thêm CLIENT span cho cùng outbound call.

Span boundary phải khớp thời gian operation thực sự chạy. Với lazy hoặc async API, không kết thúc span chỉ vì method factory đã trả về.

## 15. Attributes và semantic conventions

Attributes bổ sung thông tin để truy vấn và phân loại span. Ưu tiên semantic conventions hiện hành khi thư viện thao tác với HTTP, database, RPC, messaging hoặc network.

Ví dụ một operation cache nội bộ có thể dùng các thuộc tính ổn định:

~~~java
span.setAttribute("cache.system", "redis");
span.setAttribute("cache.operation", "get");
span.setAttribute("server.address", redisHost);
~~~

Tên thuộc tính cần phù hợp với semantic conventions của signal và loại operation. Trước khi tạo custom key, kiểm tra xem đã có convention chuẩn cho ý nghĩa đó chưa.

Không đưa secret, token, nội dung payload nhạy cảm hoặc ID duy nhất vào attributes nếu không có nhu cầu rõ ràng. Giá trị có cardinality cao có thể làm tăng chi phí backend và khó truy vấn.

## 16. Ghi nhận lỗi mà không sửa lỗi gốc

Khi operation thất bại, span có thể ghi exception và status ERROR. Việc này không có nghĩa instrumentation được quyền xử lý lỗi thay cho thư viện.

~~~java
try {
    return client.fetch(resource);
} catch (IOException failure) {
    span.recordException(failure);
    span.setStatus(StatusCode.ERROR);
    throw failure;
}
~~~

Các lưu ý:

- Chỉ ghi exception ở lớp có đủ ngữ cảnh để mô tả operation.
- Không log stack trace nhiều lần ở mọi wrapper.
- Không thay đổi message hoặc cause của exception.
- Không đổi kết quả retry thành error cuối nếu thư viện vẫn đang retry.
- Với cancellation, timeout và interruption, ghi nhận outcome phù hợp thay vì gộp tất cả thành một loại lỗi.
- Nếu exception bị thư viện chuyển đổi theo hợp đồng, ghi nhận exception tại boundary mà caller thực sự quan sát được và tránh ghi lặp ở các tầng dưới.

## 17. Tránh duplicate instrumentation

Trước khi viết custom instrumentation, kiểm tra Java Agent và các integration hiện có. Nếu agent đã instrument method, custom wrapper có thể tạo span trùng hoặc lặp attributes.

| Dấu hiệu | Nguyên nhân có thể |
|---|---|
| Hai span cùng kind và gần như cùng thời gian | Agent và custom instrumentation cùng instrument một operation |
| Hai CLIENT span cho một HTTP call | HTTP client instrumentation bị bật hai lần |
| Span custom trở thành root ngoài dự kiến | Context không được capture hoặc parent scope không active |
| Exception event bị lặp | Nhiều wrapper cùng record một exception |
| Latency tăng sau khi thêm agent | Wrapper thêm blocking, logging hoặc exporter synchronous |

Chọn một lớp sở hữu auto instrumentation cho từng operation. Custom span nên bổ sung ranh giới nghiệp vụ mà agent chưa quan sát, không lặp lại span đã có.

## 18. Best-effort instrumentation và lỗi telemetry

Telemetry là dữ liệu quan sát; lỗi export không nên làm operation thư viện thất bại. SDK thường dùng processor/exporter bất đồng bộ để tách đường ghi measurement khỏi network I/O.

Thiết kế instrumentation cần:

- Tránh gọi Collector trực tiếp trong đường xử lý thư viện.
- Tránh network I/O hoặc serialization nặng trên caller thread.
- Giữ exporter failure trong telemetry pipeline.
- Không ném lỗi cấu hình instrumentation vào caller khi thư viện có thể chạy bình thường.
- Không dùng logger đang được instrument để báo lỗi telemetry theo cách gây recursion.
- Giới hạn attributes và exception payload.
- Đóng provider/exporter theo lifecycle của ứng dụng, không đóng resource do thư viện/caller sở hữu.

Best-effort không có nghĩa là che mọi lỗi triển khai. Hãy báo lỗi instrumentation qua diagnostic channel riêng, nhưng không thay thế kết quả hoặc exception của operation đang được instrument.

## 19. Kiểm thử tương đương hành vi trước và sau instrumentation

Kiểm thử không chỉ xác nhận span được export. Cần chứng minh instrumentation giữ nguyên hợp đồng thư viện.

| Tình huống | Điều cần xác minh |
|---|---|
| Thành công | Giá trị trả về bằng giá trị gốc; giữ null và object identity nếu API yêu cầu |
| Checked exception | Cùng loại exception, cùng instance nếu có thể, cùng cause |
| Runtime exception/Error | Được ném lại, không bị bọc hoặc nuốt |
| Cancellation | Trạng thái và boolean cancel không đổi |
| Timeout | Cùng timeout, loại exception và thời điểm quan sát |
| Interruption | Interrupt semantics không bị mất |
| Callback | Số lần, thứ tự, thread và exception propagation giữ nguyên |
| Async | Caller không bị block; trả đúng stage/Future theo hợp đồng |
| Reactive | Demand, signal order, error và cancellation giữ nguyên |
| Lazy stream | Không eager consume; close và ownership được bảo toàn |
| Concurrent calls | Không rò Context/MDC giữa các operation |

Một chiến lược hữu ích là chạy cùng bộ contract tests trên implementation gốc và implementation đã instrument, rồi so sánh kết quả quan sát được. Kiểm tra telemetry riêng: span parent, duration, status, attributes và số span không bị nhân đôi.

## 20. Ví dụ kiểm thử giữ nguyên exception instance

~~~java
IOException expected = new IOException("library failure");

when(library.execute()).thenThrow(expected);

IOException actual = assertThrows(
    IOException.class,
    () -> instrument(
        tracer,
        "library.execute",
        library::execute
    )
);

assertSame(expected, actual);
~~~

Ví dụ này kiểm tra wrapper không thay exception instance. Có thể bổ sung test cho return object identity:

~~~java
Object expectedResult = new Object();
when(library.load()).thenReturn(expectedResult);

Object actualResult = instrument(
    tracer,
    "library.load",
    library::load
);

assertSame(expectedResult, actualResult);
~~~

Dùng assertion của test framework để kiểm tra identity thay vì chỉ so sánh equals. Nếu API không cam kết identity, vẫn nên kiểm tra giá trị và semantics mà hợp đồng công khai yêu cầu.

## 21. Checklist bảo toàn hành vi

- [ ] Chữ ký public API và kiểu trả về không bị thay đổi ngoài thiết kế.
- [ ] Operation gốc được gọi đúng một lần.
- [ ] Giá trị trả về, null và identity được giữ theo hợp đồng.
- [ ] Exception class, cause và instance được giữ; không wrap tùy tiện.
- [ ] Cancellation và kết quả của cancel không bị thay đổi.
- [ ] Timeout và interruption giữ nguyên semantics.
- [ ] Không thêm blocking, retry, thread hoặc lock.
- [ ] Callback giữ số lần gọi, thứ tự, thread và exception behavior.
- [ ] Future/CompletionStage trả về đúng object khi identity là một phần hợp đồng.
- [ ] Reactive demand, signal và cancellation được bảo toàn.
- [ ] Stream/Iterator vẫn lazy và giữ ownership/close behavior.
- [ ] Scope được đóng đúng thread; span kết thúc khi operation thực sự hoàn tất.
- [ ] Không instrument trùng với Java Agent hoặc integration khác.
- [ ] Export telemetry không nằm đồng bộ trong đường xử lý thư viện.
- [ ] Contract tests bao phủ success, exception, cancellation, timeout và concurrency.

## 22. Kết luận

Custom instrumentation chỉ đáng tin cậy khi caller không nhận ra hành vi thư viện đã thay đổi. Hãy giữ nguyên giá trị trả về, exception, cancellation, timeout, thread, callback, backpressure và lifecycle resource. Với API đồng bộ, span bao quanh đúng lời gọi; với API bất đồng bộ hoặc lazy, span phải theo đến khi operation thực sự hoàn tất mà không biến lời gọi thành blocking hay eager execution.

Dùng OpenTelemetry Context để quản lý parentage, Scope trong đúng execution boundary và SDK processor/exporter để chuyển telemetry bất đồng bộ. Kiểm thử hợp đồng thư viện trước và sau instrumentation, kiểm tra duplicate spans và cô lập lỗi telemetry khỏi đường chạy nghiệp vụ. Đó là nền tảng để bổ sung observability mà vẫn giữ nguyên kết quả, ngoại lệ, cơ chế hủy và hành vi mà người dùng thư viện mong đợi.
