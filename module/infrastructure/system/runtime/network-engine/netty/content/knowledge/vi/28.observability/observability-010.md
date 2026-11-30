# Truy vết qua callback và ranh giới bộ thực thi

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, chúng ta xây dựng client/server mạng bất đồng bộ với Netty, sử dụng `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; đồng thời phải quản lý `ByteBuf`, reference counting, backpressure, TLS và tránh chặn event loop. Khả năng quan sát hệ thống (*observability*) là điều kiện để xác định một yêu cầu đang bị chậm, lỗi hoặc bị mất ở đâu trong luồng xử lý bất đồng bộ.

Giả sử một request đến server qua TCP, được giải mã trong pipeline, được chuyển sang bộ thực thi xử lý nghiệp vụ, tiếp tục gọi dịch vụ khác qua client Netty, rồi quay lại một `ChannelFutureListener` khi response được ghi. Các bước có thể diễn ra trên **nhiều thread**, tại những thời điểm khác nhau. Nếu chỉ đặt một `traceId` trong `ThreadLocal` hoặc MDC rồi cho rằng nó “tự đi theo request”, log và span có thể mất liên kết, thậm chí dính sang request khác sử dụng lại cùng worker thread.

Trọng tâm bài học: **truy vết đi theo thao tác logic, còn thread chỉ là nơi thực thi từng đoạn ngắn**. Để bảo toàn quan hệ nhân quả qua callback, future và executor, phải chủ động **capture → propagate → activate → restore** ngữ cảnh truy vết.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Phân biệt `trace`, `span`, `span context`, `requestId`, `traceparent`, MDC và context dạng `ThreadLocal`.
2. Xác định các ranh giới bất đồng bộ trong Netty: inbound handler, outbound listener, `EventLoop.execute/schedule`, `DefaultEventExecutorGroup` và `CompletableFuture`.
3. Truyền ngữ cảnh qua callback bằng cách capture ở thời điểm đăng ký, kích hoạt khi callback chạy và khôi phục context trước đó khi kết thúc.
4. Tạo span có cha–con phù hợp, giữ một span cho cả vòng đời request mà không để scope mở qua thời gian chờ bất đồng bộ.
5. Tách lỗi transport, lỗi nghiệp vụ và lỗi ghi response; đối chiếu log, metrics, trace để chẩn đoán.
6. Kiểm thử context propagation, ngăn MDC rò rỉ giữa request và tránh ghi nhận dữ liệu nhạy cảm.

## 2. Vấn đề: cùng một request, nhiều thread và nhiều callback

Một kết nối Netty gắn với một `EventLoop` để xử lý các sự kiện I/O của Channel. Các handler trong pipeline mặc định chạy trên event loop của Channel, nhưng có thể gán một `EventExecutorGroup` riêng cho handler hoặc chuyển công việc sang executor khác. `ChannelFutureListener` được gọi khi future hoàn tất; không được giả định listener sẽ luôn chạy trong scope hoặc thread đang gọi `addListener`.

Ví dụ một request có thể đi qua các bước sau:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant W as Business worker
    participant B as Backend
    C->>E: TCP frame / Request R17
    Note over E: Decode, extract traceparent
    E->>E: Start SERVER span
    E->>W: workerPool.execute(task)
    Note over E,W: Ranh giới executor / ThreadLocal không tự truyền
    W->>B: Gọi backend với trace context
    B-->>W: Kết quả
    W->>E: eventLoop.execute(complete)
    Note over W,E: Ranh giới callback lần nữa
    E-->>C: writeAndFlush(response)
    Note over E: ChannelFutureListener ghi kết quả send
    E->>E: End SERVER span
~~~

Một số lỗi quan sát điển hình:

- Log inbound có `traceId=T1` nhưng log trong worker lại không có trace ID.
- Worker pool xử lý request T2 ngay sau T1 và log T2 vẫn mang `traceId=T1` vì quên dọn MDC.
- Outbound client tạo trace mới khiến service downstream không nối được vào trace của request upstream.
- Một server span kết thúc ngay khi handler trả về, trong khi truy vấn database và ghi response còn đang chạy.
- Mọi thao tác trên cùng Channel bị gộp vào một span, dù TCP/HTTP/2 hoặc giao thức tùy chỉnh cho phép nhiều request đang in-flight.

Cần mô hình ngữ cảnh theo **request và nhánh công việc**, thay vì theo tuổi thọ thread hoặc kết nối.

## 3. Ngôn ngữ chung của distributed tracing

| Khái niệm | Ý nghĩa | Phạm vi thường gặp |
| --- | --- | --- |
| **Trace** | Toàn bộ chuỗi công việc liên quan một thao tác xuyên nhiều thành phần | Từ request vào đến các tác vụ và dịch vụ liên quan |
| **Span** | Một đơn vị công việc có tên, thời gian bắt đầu/kết thúc, thuộc tính và sự kiện | Xử lý request, truy vấn DB, RPC outbound |
| **Span context** | `traceId`, `spanId` và flags/tracestate để liên kết, có thể truyền qua mạng | Giữa các tiến trình hoặc trong process |
| **Parent–child** | Span con diễn tả một bước trong span cha | Server → business → outbound RPC |
| **Span link** | Liên kết một span đến span context khác khi cha–con không diễn đạt đúng | Batch từ nhiều nguồn, công việc bất đồng bộ tách rời |
| **Request/correlation ID** | ID nghiệp vụ hoặc ID giao thức để đối chiếu request–response | Correlation, idempotency, tra cứu nghiệp vụ |
| **MDC** | Bản đồ key–value trong thread dành cho logging | Log tại đoạn mã hiện đang chạy |
| **Context** | Đối tượng mang ngữ cảnh đang active, ví dụ OpenTelemetry `Context` | Đi qua scopes trong process và propagator qua mạng |

**`requestId` không thay thế `traceId`.** Một request có thể tạo nhiều span cùng trace, có thể retry nhiều lần, hoặc tạo nhiều RPC; ngược lại, một trace có thể bao gồm nhiều yêu cầu con. `traceparent` mang thông tin truy vết chuẩn W3C nhưng không xác nhận kết quả nghiệp vụ và không phải token bảo mật.

Để minh họa, một trace có cấu trúc:

~~~text
Trace aaaa... (traceId)
└─ SERVER /orders.create            [spanId 01]
   ├─ INTERNAL validate-order       [spanId 02]
   ├─ CLIENT inventory.reserve      [spanId 03]
   │  └─ SERVER inventory.reserve   [spanId 04, dịch vụ khác]
   └─ INTERNAL persist-order        [spanId 05]
~~~

Nếu backend được gọi sau một khoảng chờ hoặc một executor hop, nó vẫn thuộc trace gốc khi context được truyền đúng. Nếu callback dùng nhầm context đang có trên worker thread tại lúc chạy, parent có thể thành span của một request hoàn toàn khác.

## 4. Có những ranh giới nào cần truyền context?

Không phải mọi API tạo ra ranh giới thread mới, và không phải việc dùng cùng thread là bảo đảm đúng context. Hãy xác định **khi nào đăng ký công việc và khi nào nó thực sự chạy**.

| Điểm chuyển giao | Điều gì xảy ra | Việc cần làm |
| --- | --- | --- |
| `channelRead(...)` sau decoder | Handler nhận message từ inbound pipeline | Extract context từ metadata của request và tạo SERVER span |
| `ctx.fireChannelRead(msg)` | Message đi tiếp trong pipeline, có thể vào executor gán riêng | Đảm bảo handler kế tiếp có context gắn với message/operation; không trông chờ `ThreadLocal` |
| `channel.writeAndFlush(msg)` + `addListener` | Write bất đồng bộ, listener chạy khi future hoàn tất | Capture context và re-activate trong listener |
| `eventLoop.execute(task)` / `schedule(task,...)` | Task chạy sau, có thể trên thread khác với caller | Capture trước enqueue; activate khi task chạy |
| `pipeline.addLast(group, handler)` | Handler được Netty điều phối qua `EventExecutorGroup` | Truyền context rõ ràng theo request khi chuyển handler/executor |
| `CompletableFuture.thenApplyAsync(...)` / `whenComplete(...)` | Continuation có thể chạy ở executor/luồng hoàn tất | Wrap từng continuation hoặc dùng executor có context propagation |
| Callback từ HTTP/DB/RPC client | Kết quả trả về qua callback API khác | Re-activate context của thao tác gốc; hoàn tất span một lần |
| Message sang service khác | Qua HTTP headers, gRPC metadata, binary protocol fields | Inject trace context vào request outbound; extract ở bên nhận |

**Không dựa vào việc Netty gán cùng EventLoop cho Channel để bỏ qua propagation.** Một EventLoop phục vụ nhiều Channel, và một Channel có thể có nhiều request đồng thời trong ứng dụng hỗ trợ multiplexing. ThreadLocal chỉ phản ánh đoạn mã hiện đang chạy trên thread ấy.

## 5. Bốn thao tác cốt lõi: capture → propagate → activate → restore

Trong OpenTelemetry Java, `Context.current()` cho biết context hiện tại trong scope đang active. Một `Context` có thể được giữ lại để dùng ở callback khác; `makeCurrent()` trả về `Scope`, cần đóng trong cùng thread sau khi thực thi đoạn mã.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.netty.channel.ChannelFuture;

// Được gọi khi ngữ cảnh request đã được kích hoạt.
void writeObserved(ChannelFuture writeFuture) {
    Context captured = Context.current(); // Capture NGAY khi đăng ký callback

    writeFuture.addListener(future -> {
        try (Scope scope = captured.makeCurrent()) {
            // Span.current(), log correlation và các child span
            // thấy context của thao tác đã capture.
            if (!future.isSuccess()) {
                reportWriteFailure(future.cause()); // hàm ứng dụng
            }
        } // Scope đóng: trả lại context trước callback
    });
}
~~~

`Scope` chỉ nên tồn tại trong **khoảng thời gian đoạn mã đồng bộ đang chạy**. Không được mở scope ở inbound handler rồi để đó trong lúc chờ future hoàn thành và đóng nó từ thread của callback. Việc đó vừa sai ngữ nghĩa ThreadLocal vừa có thể làm rò context sang request khác.

Vòng đời đúng:

~~~text
Inbound callback:
    activate(requestContext)
    registerCallback(capture requestContext)
    deactivate(requestContext)       # trả lại thread state ngay

... thời gian chờ, có thể chạy nhiều request khác ...

Completion callback:
    activate(capturedRequestContext)
    observe result / schedule next step
    deactivate(capturedRequestContext)
~~~

Nếu cần tạo span con ngay trong callback, dùng `SpanBuilder` khi context đúng đang active hoặc gọi `setParent(...)` rõ ràng. Tạo span vào lúc một đoạn công việc thực sự bắt đầu; end khi công việc logic hoàn thành, không dựa vào việc callback registration đã trả về.

## 6. Truyền context qua `EventLoop`, worker pool và callback quay lại

Trong Netty, xử lý I/O phải nhanh và không blocking. Nếu thao tác nghiệp vụ có I/O chặn, dùng executor chuyên dụng có hàng đợi hữu hạn; khi hoàn thành, chuyển tác vụ ghi kết quả về executor thích hợp. Việc context propagation phải có ở **cả chiều đi lẫn chiều về**.

Đoạn mã dưới minh họa một utility chuyển `Runnable` qua executor, chủ động đặt context tại thread thực thi. Đây là ví dụ phần **context propagation**, chưa bao gồm chính sách timeout, hủy, backpressure hay xử lý lỗi khi executor ngừng hoạt động.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

final class TraceAwareTasks {
    private TraceAwareTasks() {}

    static Runnable wrap(Context captured, Runnable task) {
        return () -> {
            try (Scope scope = captured.makeCurrent()) {
                task.run();
            }
        };
    }

    static void submit(Executor executor, Runnable task) {
        Context captured = Context.current();
        executor.execute(wrap(captured, task));
    }
}
~~~

Ví dụ sử dụng hai ranh giới:

~~~java
// Trong inbound handler, requestContext đã active.
Context requestContext = Context.current();

blockingPool.execute(TraceAwareTasks.wrap(requestContext, () -> {
    // Chạy trên dedicated worker; gọi API chặn nếu chính sách cho phép.
    OrderResult result = orderService.process(command);

    // Lên lịch trở lại executor của handler để tương tác với pipeline.
    ctx.executor().execute(
        TraceAwareTasks.wrap(requestContext, () -> {
            ctx.writeAndFlush(encode(result));
        })
    );
}));
~~~

Lưu ý vận hành:

- `ctx.executor()` là executor được gắn với handler context này; nếu handler đặt trong một `EventExecutorGroup`, nó có thể khác `ctx.channel().eventLoop()`. Code điều phối state của một handler cần nhất quán với executor sở hữu state đó.
- `ctx.channel().eventLoop()` là EventLoop I/O của Channel. Không dùng `Thread.sleep()`, `Future.sync()/await()`, JDBC blocking hoặc gọi API chặn trên EventLoop.
- `execute(...)` có thể ném `RejectedExecutionException` khi queue đầy hoặc shutdown. Đường lỗi phải hoàn tất/huỷ request, ghi nhận lỗi và kết thúc span đúng một lần. Mẫu code trên cần được bao bởi error handling của ứng dụng ở nơi gọi.
- Nếu `command` giữ `ByteBuf` hoặc object tham chiếu tới buffer của decoder, chỉ chuyển qua worker khi ownership được bảo đảm: decode thành object độc lập, copy hoặc `retain/release` đúng cặp. Context tracing không kéo dài vòng đời reference-counted buffer.
- Khi các task bất đồng bộ có thể hoàn thành sai thứ tự, ghép kết quả theo `requestId` hoặc correlation ID, không dựa vào thứ tự callback.

### 6.1. Khi handler được gán `DefaultEventExecutorGroup`

Netty cho phép:

~~~java
import io.netty.util.concurrent.DefaultEventExecutorGroup;

DefaultEventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);
pipeline.addLast(businessGroup, "businessHandler", businessHandler);
~~~

Như vậy callback của `businessHandler` chạy trên một `EventExecutor` thuộc group thay vì trực tiếp trên Channel EventLoop mặc định. Tuy nhiên, đây không phải bảo đảm cho MDC hoặc OpenTelemetry context tự theo message. Cần extract/activate context của **từng request** trong handler đó, hoặc thiết kế một dạng message wrapper giữ context.

Thêm nữa, `DefaultEventExecutorGroup` không nên bị xem là pool không giới hạn cho thao tác blocking lâu. Những Channel chia sẻ các executor có thể chờ nhau; nếu offload tới pool chuyên dụng khác, phải kiểm soát queue và giới hạn số job đồng thời. Khi service shutdown, giải phóng group và hoàn tất các request bị hủy theo lifecycle đã thiết kế.

## 7. Duy trì trace qua `CompletableFuture` và listener

`CompletableFuture` có sự khác nhau đáng kể:

- `thenApply(...)` hoặc `whenComplete(...)` *có thể* chạy trên thread hoàn tất future hoặc ngay trên thread đăng ký khi future đã hoàn tất.
- `thenApplyAsync(...)`, `whenCompleteAsync(...)` dùng executor (mặc định có thể là pool chung nếu không truyền executor), và không có lý do để giả định chúng tự mang context hiện tại.
- Kết quả của một lời gọi async có thể quay lại sau khi request đã timeout hoặc Channel đã đóng.

Ví dụ dùng wrapper:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

Context requestContext = Context.current();
CompletableFuture<OrderResult> result = callBackendAsync(command);

result.whenComplete((value, failure) -> {
    try (Scope scope = requestContext.makeCurrent()) {
        if (failure != null) {
            recordFailure(failure);
        } else {
            recordResult(value);
        }

        // Nếu còn một ranh giới enqueue khác:
        ctx.executor().execute(
            TraceAwareTasks.wrap(requestContext, () -> {
                finishRequestIfPending(value, failure);
            })
        );
    }
});
~~~

Đây là **pseudocode gắn trong một handler**: `callBackendAsync`, `recordFailure` và `finishRequestIfPending` là các hàm ứng dụng. Với hệ thống thực, cần xử lý `RejectedExecutionException`, hủy/timeout và đảm bảo kết quả được xử lý một lần kể cả khi callback chạy sau khi Channel đóng.

Một lỗi tinh vi là chỉ bọc executor cho giai đoạn đầu rồi quên các continuation sau nó. Hãy vẽ chuỗi callback và đánh dấu từng chỗ **task được đăng ký để chạy về sau**; propagation chỉ đầy đủ khi tất cả những điểm vượt ranh giới đều được bao phủ. Một số thư viện tracing/instrumentation cung cấp wrapper tự động, nhưng phải xác minh phạm vi hỗ trợ và hành vi thực tế thay vì trộn nhiều cách instrument không kiểm soát.

## 8. Tạo SERVER span từ dữ liệu giao thức và lan truyền sang RPC khác

### 8.1. Context cần đi qua biên giới mạng

Khi client Netty gọi server khác, Java `Context.current()` không thể tự xuyên qua TCP. Protocol cần trường metadata để mang trace context. HTTP thường dùng W3C `traceparent` và `tracestate`; với giao thức nhị phân tự thiết kế, phải dành vùng header/metadata tương ứng và giới hạn kích thước/định dạng.

Ví dụ metadata minh họa:

~~~text
requestId: order-8172
operation: CreateOrder
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorA=value
payloadLength: 172
payload: ...
~~~

`traceparent` trong ví dụ là giá trị theo định dạng W3C; các trường cụ thể phụ thuộc protocol. `requestId` dành cho business correlation, `traceparent` dành cho quan hệ trace. Không dựa vào trace ID để xác thực user hoặc chống replay; input từ bên ngoài là không đáng tin, cần giới hạn kích thước, kiểm tra format và chính sách tin cậy/sampling.

### 8.2. Extract phía server, inject phía client

OpenTelemetry cung cấp `TextMapPropagator`; có thể tạo `TextMapGetter` và `TextMapSetter` cho loại request/response metadata riêng. Ví dụ giản lược:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.Map;

// RpcEnvelope có metadata(Map<String,String>).
record RpcEnvelope(Map<String, String> metadata, byte[] payload) {}

TextMapGetter<RpcEnvelope> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(RpcEnvelope carrier) {
        return carrier.metadata().keySet();
    }

    @Override
    public String get(RpcEnvelope carrier, String key) {
        return carrier == null ? null : carrier.metadata().get(key);
    }
};

TextMapSetter<Map<String, String>> setter =
    (headers, key, value) -> headers.put(key, value);

// Server nhận request và extract parent từ metadata.
Context remoteParent = propagator.extract(
    Context.current(), incomingRpc, getter);
Span serverSpan = tracer.spanBuilder("rpc.CreateOrder")
    .setSpanKind(SpanKind.SERVER)
    .setParent(remoteParent)
    .startSpan();
Context serverContext = remoteParent.with(serverSpan);

try (Scope scope = serverContext.makeCurrent()) {
    // Decode / validate / register task với context này.
    scheduleBusinessWork(serverContext, incomingRpc);
} // Scope đóng ngay; serverSpan.end() khi operation thực sự hoàn tất.

// Khi tạo outbound RPC:
// activeContext là context của CLIENT span tương ứng.
Map<String, String> outboundHeaders = new java.util.HashMap<>();
propagator.inject(activeContext, outboundHeaders, setter);
~~~

Đoạn trên là **mảnh ghép Java API**, các biến `propagator`, `tracer`, `incomingRpc`, `activeContext` và `scheduleBusinessWork` do ứng dụng cung cấp. `RpcEnvelope` minh họa một protocol có metadata; code thực tế cần validate số lượng/kích thước header. Đối với RPC outbound, hãy bắt đầu **CLIENT span**, tạo `activeContext = parent.with(clientSpan)` rồi inject từ context đó; phía nhận tạo SERVER span làm con theo `remoteParent` sau khi extract.

**Điểm dễ sai:** nếu gọi `propagator.inject(Context.current(), ...)` ở worker/callback mà chưa activate request context, traceparent được inject có thể trống hoặc thuộc request khác. Trước khi inject, xác định đúng context của CLIENT span.

### 8.3. Có nên lưu context trong `Channel.attr(...)`?

Chỉ phù hợp khi dữ liệu thực sự thuộc **cả phiên/Channel** (ví dụ tenant xác thực, thông tin kết nối). Với server có nhiều request đồng thời trên cùng Channel, lưu `currentRequestContext` vào Channel attribute sẽ bị request sau ghi đè, gây ghép trace sai.

Với request–response protocol, ưu tiên map có vòng đời rõ ràng theo `requestId`/stream ID, trong đó mỗi entry giữ context, deadline và trạng thái xử lý. Hoàn tất hoặc timeout phải loại bỏ entry. Với HTTP/2, WebSocket multiplexing hoặc một giao thức tự triển khai nhiều lệnh song song, ranh giới request càng phải rõ.

## 9. Quản lý vòng đời span khi có timeout, retry, cancel và lỗi

Một span đo **thời gian của thao tác đã định nghĩa**, không phải thời gian ThreadLocal active. Quy tắc triển khai:

- **Server span:** bắt đầu khi xác định request hợp lệ ở ingress (theo chính sách instrument) và kết thúc khi operation hoàn thành hoặc lỗi/hủy/timeout. Nếu chọn end lúc response được queue để gửi, cần ghi rõ điều đó; nếu chọn end sau write future, span bao gồm cả giai đoạn outbound write. Không dùng hai mốc khác nhau mà không giải thích.
- **Client span:** bắt đầu cho outbound operation, kết thúc khi nhận được phản hồi/ngữ nghĩa hoàn tất hoặc gặp lỗi/timeout. Thành công của `writeAndFlush` không đồng nghĩa server đã xử lý nghiệp vụ.
- **Span con:** đo các bước có ý nghĩa (encode, truy vấn DB, RPC, xử lý business); tránh tạo một span cho từng byte hoặc từng thao tác trivial gây tốn overhead.
- **Retry:** một operation logic có thể có nhiều attempt. Có thể đặt span CLIENT cho từng attempt hoặc thêm event vào span logic, miễn là tên, quan hệ và thuộc tính diễn đạt đúng.
- **Cancellation:** đóng Channel không chắc chắn job đã ngừng; giải phóng tài nguyên và kết thúc span theo chính sách, đồng thời ghi nhận khả năng backend vẫn đang xử lý.
- **Completion race:** callback thành công, timeout và channelInactive có thể chạy sát nhau. Dùng trạng thái hoàn tất một lần để tránh `span.end()` hai lần hoặc trả response hai lần.

Một pattern đơn giản để kết thúc span đúng một lần:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import java.util.concurrent.atomic.AtomicBoolean;

final class RequestTraceLifecycle {
    private final Span span;
    private final AtomicBoolean done = new AtomicBoolean(false);

    RequestTraceLifecycle(Span span) { this.span = span; }

    void finish(Throwable failure) {
        if (!done.compareAndSet(false, true)) return;

        if (failure != null) {
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR);
        }
        span.end();
    }
}
~~~

Đây là mẫu tối giản, không quy định error semantics cho tất cả trường hợp (ví dụ client cancel hoặc timeout có thể ghi thêm `event`/`attribute` phù hợp). Nếu cần ghi thuộc tính hoặc sự kiện liên quan completion, thực hiện chúng **trước khi end span**. Không ghi thông tin nhạy cảm vào exception message hoặc span attribute.

Với callback write:

~~~java
// requestContext chứa server span; lifecycle đã tạo cho request.
Context requestContext = Context.current();
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener(f -> {
    try (Scope scope = requestContext.makeCurrent()) {
        if (!f.isSuccess()) lifecycle.finish(f.cause());
        else lifecycle.finish(null);
    }
});
~~~

Ở đây chọn **mốc kết thúc là write future hoàn tất**; do đó span phản ánh quãng thời gian cho đến khi Netty hoàn tất outbound write theo ngữ nghĩa pipeline, không xác nhận client đã nhận hoặc xử lý response. Trong code production, nhánh `writeAndFlush(...)` ném lỗi trực tiếp và đường executor rejection cũng phải gọi `finish(...)` để không treo span.

## 10. MDC và log correlation: có traceId vẫn có thể ghi log sai

Nhiều ứng dụng dùng SLF4J/Logback và MDC:

~~~java
import org.slf4j.MDC;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import java.util.Map;

static void withTraceMdc(Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        SpanContext span = Span.current().getSpanContext();
        if (span.isValid()) {
            MDC.put("traceId", span.getTraceId());
            MDC.put("spanId", span.getSpanId());
        } else {
            MDC.remove("traceId");
            MDC.remove("spanId");
        }
        action.run();
    } finally {
        if (previous == null) MDC.clear();
        else MDC.setContextMap(previous);
    }
}
~~~

Hàm này **không tự kích hoạt OpenTelemetry Context**. Gọi nó *bên trong* `try (Scope scope = captured.makeCurrent())`; `Span.current()` lúc đó mới trỏ đến span đúng.

Ví dụ kết hợp:

~~~java
Runnable observed = () -> {
    try (Scope scope = capturedContext.makeCurrent()) {
        withTraceMdc(() -> {
            logger.info("Processing order {}", safeOrderId);
            performStep();
        });
    }
};
workerPool.execute(observed);
~~~

Những điều cần chú ý:

- MDC là thread-local map; nếu không khôi phục trong `finally`, worker thread được tái sử dụng sẽ ghi nhầm `traceId` của request trước.
- `Scope.close()` và khôi phục MDC đều phải chạy khi kết thúc đoạn mã trên **cùng thread** đã activate. Đừng đưa một `Scope` sang thread khác để đóng.
- Tích hợp logging–tracing qua instrumentation có thể tự thêm trace/span ID vào log. Nếu đã có cơ chế này, tránh gắn duplicate hoặc dùng hai nguồn ID không nhất quán; kiểm tra cấu hình thực tế.
- `traceId`, `spanId` là trường correlation kỹ thuật. Không đưa token, credential, toàn bộ payload, nội dung bí mật hay dữ liệu người dùng không cần thiết vào MDC/trace.
- Đừng dùng `traceId` hoặc `userId` làm label metrics có cardinality lớn; để correlation chi tiết cho trace/log.

## 11. Phân biệt log, metric, span và sự kiện Netty

| Câu hỏi vận hành | Dữ liệu phù hợp | Ví dụ |
| --- | --- | --- |
| Request cụ thể đi qua những thành phần nào? | Distributed trace | SERVER span → DB span → CLIENT RPC span |
| Bao nhiêu request lỗi theo loại/route? | Metric có label cardinality hữu hạn | `request_errors_total{operation,error_kind}` |
| Vì sao request R17 thất bại? | Log kèm traceId, requestId và error kind | “backend timeout after 2 attempts” |
| Tắc ở EventLoop hay worker pool? | EventLoop latency, queue depth, active workers và span duration | Queue chờ 200 ms, handler thực thi 5 ms |
| Mất kết nối hay timeout nghiệp vụ? | Channel lifecycle event, transport metrics, client/server spans | `channelInactive` trước business ACK |
| Có rò `ByteBuf` hoặc queue tăng? | Memory/allocator metrics và leak logs | Direct memory tăng dù traffic giảm |

Một bộ metric minh họa:

- `rpc_requests_total{operation,outcome}`, `rpc_request_duration_seconds{operation}` và `rpc_inflight_requests{operation}`.
- `channel_active`, `channel_inactive_total{reason}`, `connection_establish_duration_seconds` và `tls_handshake_duration_seconds`.
- `eventloop_task_queue_depth`, `eventloop_scheduling_delay_seconds`, `business_executor_queue_depth` và `business_executor_rejected_total`.
- `outbound_write_failures_total`, `request_timeout_total`, `bytebuf_allocator_used_direct_bytes` và `channel_nonwritable_total`.

Tên metric phụ thuộc hệ đo đạc và API xuất metrics; không phải mọi metric đều có sẵn tự động trong Netty. Không tạo instrumentation quá nặng ngay trên EventLoop; việc xuất log đồng bộ hoặc gửi telemetry qua mạng trực tiếp trong handler có thể tăng độ trễ và khiến hệ thống tự làm nặng sự cố.

**Tránh kết luận chỉ từ một trace:** sampling có thể loại bớt span; trace không đầy đủ cũng có thể do lỗi propagation hoặc telemetry exporter chậm. Dùng metric tổng hợp và log liên kết để kiểm chứng.

## 12. Tracing qua timeout, callback trễ và backpressure

Khi callback đến muộn, ba vấn đề thường chồng lên nhau:

1. Request đã quá deadline; promise logic đã hoàn tất bằng timeout.
2. Worker vẫn trả kết quả; một callback đang giữ context của request cũ.
3. Channel đã đóng hoặc không writable; việc ghi response có thể fail và buffer cần được giải phóng đúng chủ sở hữu.

Cách xử lý:

- Giữ `RequestState` theo `requestId` với `Context` đã capture, deadline, trạng thái `PENDING/COMPLETED/CANCELLED`, ownership payload và timer.
- Bất kỳ completion path nào cũng thực hiện compare-and-set để chỉ xử lý cuối cùng một lần. Đường timeout phải hủy timer/cleanup map; callback muộn nhận ra state đã kết thúc và chỉ thu hồi tài nguyên còn giữ.
- Nếu công việc được chuyển từ inbound sang worker, payload `ByteBuf` cần được decode thành dữ liệu độc lập hoặc `retain` có kiểm soát; sau completion/error/cancel giải phóng đúng một lần. Việc trace context còn sống **không** đồng nghĩa `ByteBuf` còn quyền được giữ.
- Với `Channel.isWritable() == false`, áp dụng backpressure và queue hữu hạn; không tạo vô hạn callback hoặc response buffer. Đặt thuộc tính/event trên span nếu waiting thời gian dài có ý nghĩa chẩn đoán.
- Không để telemetry exporter, logger hay callback instrumentation gọi `Future.sync()`, `Thread.sleep()` hoặc blocking I/O trên EventLoop.

Có thể chọn mô hình **span xử lý nghiệp vụ** kết thúc khi kết quả logic có sẵn và một **span gửi response** đo hoạt động ghi; như vậy phần xử lý không bị trộn với chậm outbound do client nhận chậm. Dù chọn cách nào, cần ghi rõ semantic span để dashboard so sánh nhất quán.

## 13. Ví dụ phân tích một sự cố end-to-end

Bối cảnh: server nhận `CreateOrder` qua Netty/TLS. Trace T9 gồm các hoạt động:

~~~text
Time       Thread / Executor       Event                       Trace/Span
00.000     eventloop-2             Decode R17, extract T9       T9 / SERVER s1
00.003     eventloop-2             Register business task      T9 / SERVER s1
00.011     worker-4                Validate order               T9 / INTERNAL s2
00.017     worker-4                Start inventory RPC          T9 / CLIENT s3
00.221     client-eventloop-1      RPC timeout callback         T9 / CLIENT s3
00.223     worker-4                Finish business (error)      T9 / SERVER s1
00.226     eventloop-2             writeAndFlush(error)         T9 / SERVER s1
00.229     eventloop-2             write listener completed     T9 / SERVER s1
~~~

Nếu log `RPC timeout callback` không có traceId, hãy kiểm tra nơi capture context khi đăng ký callback và nơi activate khi nó chạy. Nếu log của request kế tiếp mang traceId T9, hãy kiểm tra `finally` của MDC và `Scope.close()`. Nếu chỉ có SERVER span 3 ms trong khi metric p99 request khoảng 229 ms, có thể span đã end ngay sau lúc enqueue worker thay vì chờ hoàn tất operation.

Không suy ra “RPC đã xử lý thất bại” chỉ vì write future thành công hoặc timeout. Nếu outbound RPC có tác dụng phụ và kết quả mơ hồ, cần tuân theo hợp đồng idempotency và tra cứu trạng thái; tracing chỉ cung cấp bằng chứng diễn biến, không tự bảo đảm exactly-once.

## 14. Kiểm thử ngữ cảnh qua callback và executor

`EmbeddedChannel` hữu ích để kiểm tra codec, pipeline handler, các event/channel promise trong điều kiện kiểm soát. Các kiểm thử liên quan đến thực sự đổi thread nên dùng executor thử nghiệm có kiểm soát hoặc thread pool nhỏ; không giả lập bằng cách cho mọi callback chạy cùng một thread rồi kết luận đã truyền context đúng.

| Kịch bản | Điều cần xác minh |
| --- | --- |
| Inbound request có `traceparent` hợp lệ | SERVER span có đúng trace ID, parent từ remote; không tạo trace gốc mới không cần thiết |
| Hai request đồng thời trên một Channel | Mỗi request có context riêng, không đè lên nhau qua Channel attribute |
| `ChannelFutureListener` chạy sau khi inbound handler trả về | Listener vẫn thấy context đã capture, scope đóng sau callback |
| Listener chạy inline vì future hoàn tất sẵn | Context vẫn đúng, không phụ thuộc thứ tự callback |
| Task chạy trên worker thread tái sử dụng | Request kế tiếp không nhận MDC/trace của request trước |
| `CompletableFuture` hoàn tất trên thread khác | Continuation có đúng parent span khi record log hoặc tạo child span |
| Worker executor quá tải và từ chối task | Request được hoàn tất bằng lỗi, không treo pending state/span |
| Channel đóng trước callback | Không double-complete; timer, ByteBuf, pending map được cleanup |
| Timeout và response đến gần đồng thời | Chỉ một nhánh kết thúc request/span; callback trễ được xử lý an toàn |
| Outbound RPC đến server khác | Server downstream extract được đúng `traceparent` từ CLIENT span |
| Inbound `traceparent` sai định dạng | Không crash parser, có hành vi fallback và giới hạn header theo chính sách |
| Sampling bỏ span | Nghiệp vụ vẫn chạy đúng; metric/log không phụ thuộc span có được export |

### 14.1. Một ví dụ kiểm thử chủ ý đổi thread

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

// Trích đoạn kiểm thử; parentContext là context có span đang active.
ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch latch = new CountDownLatch(1);
AtomicReference<String> observedTraceId = new AtomicReference<>();
Context captured = parentContext;

try {
    executor.execute(TraceAwareTasks.wrap(captured, () -> {
        observedTraceId.set(Span.current().getSpanContext().getTraceId());
        latch.countDown();
    }));

    if (!latch.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Callback chưa hoàn tất");
    }
    String expected = Span.fromContext(captured)
                          .getSpanContext().getTraceId();
    if (!expected.equals(observedTraceId.get())) {
        throw new AssertionError("Trace context bị thất lạc");
    }
} finally {
    executor.shutdownNow();
}
~~~

Test trên là ví dụ trích đoạn, không phải lớp JUnit hoàn chỉnh. Phần `await` chỉ xuất hiện **trong thread kiểm thử**, tuyệt đối không đặt trong Netty EventLoop. Với MDC, thêm một task thứ hai không mang trace, chạy trên cùng executor, và assert rằng MDC không còn ID cũ sau khi callback đầu kết thúc.

Khi bật OpenTelemetry SDK hoặc javaagent trong test, tránh kiểm tra tuyệt đối span count nếu instrumentation tự động cũng tạo span; thay vào đó xác minh parent ID, trace ID, status, thời điểm end và cleanup. Kiểm thử throughput/overhead của instrumentation cũng nên thực hiện riêng trước khi bật sampling cao trong production.

## 15. Checklist áp dụng vào dự án Netty

1. Xác định **đơn vị truy vết là request/operation**, không phải thread hay toàn Channel; phân biệt span, correlation ID và business ID.
2. Extract `traceparent` tại ingress; tạo SERVER span, đặt đúng parent và giữ context theo vòng đời request.
3. Capture `Context` ngay lúc đăng ký `ChannelFutureListener`, `EventLoop.schedule`, `CompletableFuture` hoặc enqueue vào executor.
4. Activate context bên trong từng callback/task bằng `try (Scope scope = ...makeCurrent())`; scope đóng trong cùng thread khi đoạn mã kết thúc.
5. Nếu dùng MDC, đồng bộ từ span đang active và khôi phục MDC trong `finally` để tránh rò sang request khác.
6. Inject context của CLIENT span vào metadata khi gọi service qua TCP/UDP/HTTP; không coi `ThreadLocal` là cơ chế truyền qua mạng.
7. Ghi rõ mốc bắt đầu/kết thúc từng span; timeout, cancellation, write failure và callback trễ đều đi qua cơ chế hoàn tất một lần.
8. Giữ async path phi chặn, queue hữu hạn; không dùng tracing để giữ `ByteBuf`, request object hoặc worker task sống quá deadline.
9. Quan sát trace đi cùng metric EventLoop/worker queue, request latency, lỗi transport và backpressure; hạn chế dữ liệu nhạy cảm và cardinality.
10. Kiểm thử ít nhất một ranh giới đổi thread thật và một tình huống worker thread tái sử dụng để phát hiện thất lạc hoặc lẫn context.

**Tự kiểm tra:** một handler trên `eventloop-1` tạo SERVER span rồi gọi `CompletableFuture.supplyAsync(...)`. Bên trong `supplyAsync`, `Span.current()` trỏ đến span nào? **Không có bảo đảm** nó sẽ là SERVER span của request, vì scope dạng ThreadLocal không tự vượt qua executor boundary. Cần capture context trước khi enqueue, activate trong task và đóng scope sau khi task chạy xong. Quy tắc tương tự áp dụng cho callback quay lại EventLoop và `ChannelFutureListener`.
