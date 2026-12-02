# Kiểm thử cạnh tranh và bảo toàn thứ tự khi offload

Trong Netty, mỗi channel được đăng ký với một EventLoop. Các callback của pipeline thường chạy tuần tự trên EventLoop đó, vì vậy một handler thông thường có thể cập nhật trạng thái theo thứ tự nhận sự kiện mà không cần khóa. Khi chuyển công việc sang executor khác để tránh làm nghẽn I/O, mô hình thực thi thay đổi: các tác vụ có thể chạy đồng thời và hoàn tất theo thứ tự khác với thứ tự nhận dữ liệu.

Bài học này tập trung vào cách nhận diện đúng phạm vi tuần tự hóa, kiểm thử khả năng chạy đồng thời giữa các channel và bảo đảm phản hồi của cùng một channel vẫn được phát ra theo thứ tự yêu cầu.

Sau bài học, bạn có thể:

- Phân biệt EventLoop, executor gắn với một handler và worker pool do ứng dụng quản lý.
- Xác định phần trạng thái nào được phép truy cập từ nhiều thread.
- Viết kiểm thử chứng minh callback của cùng một handler context giữ thứ tự.
- Tạo tình huống hoàn tất ngược thứ tự để kiểm tra bộ đệm kết quả.
- Kiểm thử concurrency bằng latch hoặc barrier có timeout, không dựa vào thời gian ngủ tùy ý.

## 1. Hiểu đúng các luồng thực thi

EventLoop xử lý I/O và các tác vụ của những channel đã đăng ký với nó. Một EventLoop có thể phục vụ nhiều channel, nhưng các callback chạy trên chính EventLoop đó được thực thi tuần tự. Khi pipeline được cấu hình thông thường, các handler của channel cũng chạy trên EventLoop.

Netty cho phép gắn một EventExecutorGroup vào handler:

```java
DefaultEventExecutorGroup businessGroup =
        new DefaultEventExecutorGroup(4);

channel.pipeline().addLast(
        businessGroup,
        "business",
        new BusinessHandler()
);
```

Khi đó Netty chọn một EventExecutor từ group cho ChannelHandlerContext tương ứng. Với DefaultEventExecutorGroup, executor được chọn là executor có thứ tự: các callback được gửi đến cùng context được xử lý tuần tự trên executor đó. Nhiều context, chẳng hạn context của các channel khác nhau, có thể được phân bổ cho các executor khác nhau và chạy đồng thời.

Điểm cần phân biệt là bảo đảm trên chỉ áp dụng cho việc thực thi callback của context. Nếu callback tự gửi nhiều tác vụ sang một worker pool khác, các tác vụ đó có thể hoàn tất theo thứ tự bất kỳ. Ví dụ, yêu cầu thứ nhất cần 80 ms còn yêu cầu thứ hai chỉ cần 5 ms; phản hồi thứ hai có thể sẵn sàng trước phản hồi thứ nhất.

```mermaid
sequenceDiagram
    participant IO as Channel EventLoop
    participant H as Handler
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant O as Outbound pipeline

    IO->>H: Nhận yêu cầu #0
    H->>W1: Gửi xử lý #0
    IO->>H: Nhận yêu cầu #1
    H->>W2: Gửi xử lý #1
    W2-->>H: Hoàn tất #1 trước
    W1-->>H: Hoàn tất #0 sau
    Note over H,O: Nếu ghi ngay khi hoàn tất, thứ tự phản hồi có thể là #1 rồi #0
```

Vì vậy, trước khi viết test, hãy xác định rõ bạn đang kiểm tra bảo đảm nào:

| Phạm vi | Hành vi cần kỳ vọng |
|---|---|
| Nhiều callback gửi đến cùng một ChannelHandlerContext dùng executor có thứ tự | Callback được xử lý tuần tự theo thứ tự gửi đến executor |
| Hai channel có context được phân bổ cho executor khác nhau | Có thể chạy đồng thời |
| Một handler tự gửi nhiều tác vụ sang worker pool | Tác vụ có thể hoàn tất đồng thời và sai thứ tự |
| Nhiều worker cùng ghi trực tiếp kết quả ra một channel | Thứ tự ghi phụ thuộc vào thời điểm các worker gọi write |
| Kết quả được đưa về EventLoop và phát qua bộ đệm theo sequence | Có thể bảo toàn thứ tự đầu vào |

## 2. Những lỗi cạnh tranh thường gặp

**Trạng thái mutable bị truy cập từ nhiều thread.** Một biến đếm, ArrayList hoặc HashMap trong handler có thể an toàn khi chỉ được truy cập trên một EventLoop. Sau khi chuyển phần đọc hoặc ghi biến đó sang worker pool, giả định này không còn đúng. Dùng AtomicLong cho bộ đếm độc lập, cấu trúc dữ liệu concurrent khi cần chia sẻ thực sự, hoặc tốt hơn là giữ trạng thái của từng channel trên một executor duy nhất.

**Phản hồi hoàn tất sai thứ tự.** Việc gửi request theo thứ tự không có nghĩa là các Future hoàn tất theo thứ tự. Nếu mỗi worker gọi ctx.writeAndFlush ngay khi xong, phản hồi có thể đảo vị trí. Nếu giao thức yêu cầu phản hồi theo thứ tự request, hãy gán sequence tại điểm nhận request và chỉ phát kết quả liên tục từ sequence kế tiếp.

**Gọi thao tác channel từ worker tùy tiện.** Một số thao tác Netty có thể được gọi từ thread khác vì API sẽ điều phối công việc về EventLoop, nhưng nhiều worker cùng gọi write vẫn không tạo ra thứ tự nghiệp vụ mong muốn. Đưa kết quả về channel.eventLoop() rồi cập nhật trạng thái và ghi theo một luồng thực thi duy nhất.

**Giữ ByteBuf sau khi callback kết thúc.** ByteBuf có reference counting. Nếu handler chuyển ByteBuf sang worker sau khi callback trả về, buffer có thể đã bị giải phóng. Cách an toàn thường là giải mã thành DTO bất biến rồi gửi DTO sang worker. Nếu thực sự phải chuyển ByteBuf, cần retain trước khi chuyển và release trong finally tại worker. Với SimpleChannelInboundHandler, cần đặc biệt chú ý cơ chế tự release sau channelRead0.

**Hàng đợi công việc không có giới hạn.** Offload chỉ chuyển điểm nghẽn từ EventLoop sang worker pool nếu hệ thống nhận dữ liệu nhanh hơn tốc độ xử lý. Hàng đợi tăng liên tục làm tăng độ trễ và bộ nhớ. Dùng pool có giới hạn, giới hạn số tác vụ đang xử lý trên mỗi channel và áp dụng backpressure. Tránh CallerRunsPolicy cho pool được gọi từ EventLoop: khi hàng đợi đầy, chính EventLoop có thể phải chạy công việc nặng.

## 3. Chọn cách offload phù hợp

### 3.1. Offload cả handler bằng EventExecutorGroup

Cách này phù hợp khi các callback của handler cần chạy tách khỏi I/O EventLoop, nhưng vẫn cần xử lý tuần tự theo từng context. Ví dụ, một handler gọi dịch vụ đồng bộ có độ trễ đáng kể:

```java
final class BusinessHandler extends ChannelInboundHandlerAdapter {
    private final BusinessService service;

    BusinessHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        Request request = (Request) message;
        Response response = service.handle(request);
        ctx.writeAndFlush(response);
    }
}
```

Đăng ký handler bằng pipeline.addLast(businessGroup, ...) để callback của handler chạy trên executor được cấp. Các callback của cùng context được tuần tự hóa, vì vậy trạng thái riêng của context có thể được quản lý đơn giản hơn. Tuy nhiên, một callback chậm vẫn chiếm thread của executor đó. Nếu cần xử lý nhiều request của cùng channel song song, phải chủ động thiết kế worker pool và cơ chế sắp xếp kết quả.

Không dùng chung một handler có trạng thái mutable cho nhiều channel nếu chưa thiết kế đồng bộ. Annotation @Sharable chỉ cho phép tái sử dụng một instance; nó không tự làm cho các field trở nên thread-safe. Nếu handler được chia sẻ, mọi trạng thái dùng chung phải có cơ chế an toàn rõ ràng.

### 3.2. Offload từng tác vụ và đưa kết quả về EventLoop

Khi cần xử lý song song nhiều request của cùng channel, có thể giữ handler trên EventLoop, gán sequence ngay lúc nhận request, gửi phần tính toán sang worker pool và đưa kết quả về EventLoop. EventLoop là nơi duy nhất cập nhật bộ đệm và phát phản hồi.

Ví dụ dưới đây dùng Java record để biểu diễn dữ liệu bất biến. Giả sử handler được thêm vào pipeline theo cách thông thường, không gắn EventExecutorGroup, nên channelRead và phần flush kết quả đều chạy trên channel EventLoop.

```java
record Request(String value) {}
record Response(long sequence, String value) {}
record Completion(Response response, Exception error) {}

final class OrderedOffloadHandler extends ChannelInboundHandlerAdapter {
    private final Executor workers;

    // Các field này chỉ được truy cập trên channel EventLoop.
    private long nextSubmitted;
    private long nextToWrite;
    private final Map<Long, Completion> completed = new HashMap<>();

    OrderedOffloadHandler(Executor workers) {
        this.workers = workers;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object message) {
        if (!(message instanceof Request request)) {
            ctx.fireChannelRead(message);
            return;
        }

        long sequence = nextSubmitted++;

        try {
            workers.execute(() -> {
                Completion completion;
                try {
                    String value = process(request);
                    completion = new Completion(
                            new Response(sequence, value), null);
                } catch (Exception error) {
                    completion = new Completion(null, error);
                }

                Completion result = completion;
                ctx.channel().eventLoop().execute(() -> {
                    if (!ctx.channel().isActive()) {
                        return;
                    }
                    completed.put(sequence, result);
                    flushInOrder(ctx);
                });
            });
        } catch (RejectedExecutionException rejected) {
            // Không để sequence bị khuyết khi worker pool từ chối tác vụ.
            completed.put(sequence, new Completion(null, rejected));
            flushInOrder(ctx);
        }
    }

    private void flushInOrder(ChannelHandlerContext ctx) {
        for (;;) {
            Completion completion = completed.remove(nextToWrite);
            if (completion == null) {
                break;
            }

            if (completion.error() != null) {
                ctx.fireExceptionCaught(completion.error());
            } else {
                ctx.write(completion.response());
            }
            nextToWrite++;
        }
        ctx.flush();
    }

    private String process(Request request) throws Exception {
        // Thực hiện công việc CPU-bound; không truy cập trạng thái channel ở đây.
        return request.value().trim();
    }
}
```

Trong ví dụ này, worker chỉ tính toán và tạo Completion. Worker không sửa HashMap, không tăng nextToWrite và không ghi trực tiếp response. Mọi kết quả được gửi về channel.eventLoop(); EventLoop đưa chúng vào map rồi phát các sequence liên tiếp. Nếu sequence 1 hoàn tất trước sequence 0, kết quả 1 được giữ lại cho đến khi kết quả 0 đến.

Cần xử lý cả trường hợp thất bại. Nếu một tác vụ bị từ chối hoặc lỗi nhưng không tạo Completion cho sequence tương ứng, bộ đệm sẽ chờ mãi sequence bị thiếu và chặn mọi phản hồi phía sau. Ví dụ trên chuyển lỗi thành Completion rồi chuyển tiếp exception theo thứ tự. Ứng dụng thực tế cần quyết định rõ lỗi nào tạo response lỗi, lỗi nào đóng channel và cách xử lý khi EventLoop đã dừng.

Bộ đệm có thể tăng không giới hạn nếu một request đầu tiên bị treo trong khi các request sau liên tục hoàn tất. Hãy đặt giới hạn số request đang bay và kích thước hàng đợi. Khi đạt ngưỡng cao, có thể tạm dừng đọc bằng ChannelConfig.setAutoRead(false); khi số tác vụ giảm xuống ngưỡng thấp, bật đọc lại. Cần bảo đảm việc dừng và bật đọc được điều phối trên EventLoop. Một lựa chọn khác là tuần tự hóa công việc theo từng channel; cách đó đơn giản hơn nhưng giảm mức song song.

## 4. Kiểm thử bằng EmbeddedChannel

EmbeddedChannel hữu ích để kiểm tra pipeline mà không cần mở socket thật. Nó giúp kiểm tra thứ tự callback, chuyển tiếp message và logic của handler. Khi dùng executor ngoài EmbeddedEventLoop, hãy đồng bộ bằng CountDownLatch, Future hoặc công cụ tương đương. runPendingTasks() chỉ xử lý các task thuộc embedded event loop; nó không tự chờ mọi worker của DefaultEventExecutorGroup hay ExecutorService.

### 4.1. Chứng minh cùng một handler context giữ thứ tự

Test sau gửi ba message liên tiếp vào handler đã offload. Dù group có nhiều thread, context của handler được gắn với một executor cụ thể; các callback của context đó phải được xử lý tuần tự.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.List;
import java.util.concurrent.CopyOnWriteArrayList;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OffloadOrderingTest {
    @Test
    void callbacksOfOneHandlerContextKeepArrivalOrder() throws Exception {
        DefaultEventExecutorGroup group =
                new DefaultEventExecutorGroup(2);
        EmbeddedChannel channel = new EmbeddedChannel();

        List<Integer> observed = new CopyOnWriteArrayList<>();
        CountDownLatch completed = new CountDownLatch(3);

        channel.pipeline().addLast(group, new ChannelInboundHandlerAdapter() {
            @Override
            public void channelRead(ChannelHandlerContext ctx, Object message) {
                try {
                    observed.add((Integer) message);
                } finally {
                    ReferenceCountUtil.release(message);
                    completed.countDown();
                }
            }
        });

        try {
            channel.writeInbound(10, 20, 30);

            assertTrue(completed.await(3, TimeUnit.SECONDS),
                    "Handler không xử lý đủ message trong thời hạn");
            assertEquals(List.of(10, 20, 30), observed);
        } finally {
            channel.finishAndReleaseAll();
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Test kiểm tra thứ tự chính xác thay vì chỉ kiểm tra số lượng message. Nếu muốn kiểm tra thêm rằng handler thực sự chạy ngoài I/O EventLoop, có thể ghi nhận kết quả của ctx.executor().inEventLoop() và ctx.channel().eventLoop().inEventLoop() bên trong callback; tránh phụ thuộc vào tên thread vì tên thread có thể thay đổi giữa môi trường chạy.

### 4.2. Chứng minh hai channel có thể chạy đồng thời

Test tiếp theo gắn hai handler instance vào hai EmbeddedChannel, dùng chung một group có hai executor. Mỗi callback báo đã vào vùng xử lý rồi chờ latch. Test chỉ mở latch sau khi cả hai callback cùng đi vào; điều này chứng minh có overlap thực sự, không phải suy luận từ thời gian chạy ngắn.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.ReferenceCountUtil;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class OffloadConcurrencyTest {
    private static ChannelInboundHandlerAdapter blockingProbe(
            CountDownLatch entered,
            CountDownLatch release,
            AtomicInteger active,
            AtomicInteger maxActive) {

        return new ChannelInboundHandlerAdapter() {
            @Override
            public void channelRead(ChannelHandlerContext ctx, Object message)
                    throws Exception {
                int current = active.incrementAndGet();
                maxActive.accumulateAndGet(current, Math::max);
                entered.countDown();

                try {
                    if (!release.await(3, TimeUnit.SECONDS)) {
                        throw new AssertionError("Không được giải phóng callback");
                    }
                } finally {
                    active.decrementAndGet();
                    ReferenceCountUtil.release(message);
                }
            }
        };
    }

    @Test
    void differentChannelsCanUseDifferentGroupThreads() throws Exception {
        DefaultEventExecutorGroup group =
                new DefaultEventExecutorGroup(2);
        EmbeddedChannel first = new EmbeddedChannel();
        EmbeddedChannel second = new EmbeddedChannel();

        CountDownLatch entered = new CountDownLatch(2);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger active = new AtomicInteger();
        AtomicInteger maxActive = new AtomicInteger();

        first.pipeline().addLast(group,
                blockingProbe(entered, release, active, maxActive));
        second.pipeline().addLast(group,
                blockingProbe(entered, release, active, maxActive));

        try {
            first.writeInbound("first");
            second.writeInbound("second");

            assertTrue(entered.await(3, TimeUnit.SECONDS),
                    "Hai channel không cùng đi vào callback");
            assertEquals(2, maxActive.get());
        } finally {
            release.countDown();
            first.finishAndReleaseAll();
            second.finishAndReleaseAll();
            group.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Hai handler trong test là hai instance riêng. Nếu thay bằng một instance dùng chung, handler phải được thiết kế phù hợp với quy tắc chia sẻ của Netty và mọi field dùng chung phải an toàn khi nhiều executor truy cập. Test này kiểm tra concurrency giữa hai channel; nó không chứng minh nhiều callback của cùng một context chạy song song.

### 4.3. Kiểm tra bộ đệm khi kết quả hoàn tất ngược thứ tự

Với handler tự gửi công việc sang worker pool, hãy tạo một test buộc kết quả sequence 1 đến trước sequence 0. Có thể kiểm tra logic bộ đệm độc lập bằng một lớp nhỏ chỉ được gọi trên EventLoop:

```java
final class OrderedResultBuffer<T> {
    private long nextSequence;
    private final Map<Long, T> ready = new HashMap<>();

    void complete(long sequence, T value, Consumer<T> emit) {
        ready.put(sequence, value);

        while (ready.containsKey(nextSequence)) {
            T next = ready.remove(nextSequence);
            emit.accept(next);
            nextSequence++;
        }
    }
}
```

Test đơn vị có thể hoàn tất sequence 1 trước, xác nhận chưa có output, sau đó hoàn tất sequence 0 và xác nhận output là 0 rồi 1:

```java
@Test
void emitsInSequenceWhenWorkersCompleteInReverseOrder() {
    List<String> output = new ArrayList<>();
    OrderedResultBuffer<String> buffer = new OrderedResultBuffer<>();

    buffer.complete(1, "second", output::add);
    assertEquals(List.of(), output);

    buffer.complete(0, "first", output::add);
    assertEquals(List.of("first", "second"), output);
}
```

OrderedResultBuffer ở đây không thread-safe. Đó là chủ ý: trong ứng dụng, mọi lần gọi complete phải được điều phối về cùng channel EventLoop. Nếu muốn dùng lớp này từ nhiều thread, phải bổ sung cơ chế đồng bộ hoặc thay đổi thiết kế để chỉ một thread sở hữu trạng thái.

## 5. Ma trận kiểm thử nên có

| Tình huống | Cách tạo tình huống | Điều cần khẳng định |
|---|---|---|
| Callback cùng context | Gửi nhiều message liên tiếp vào handler dùng DefaultEventExecutorGroup | Không mất, lặp hoặc đảo thứ tự callback |
| Hai channel độc lập | Gắn hai context vào group có ít nhất hai executor; dùng latch giữ cả hai callback | Số callback đồng thời đạt ít nhất 2 |
| Worker hoàn tất ngược thứ tự | Cho tác vụ sau hoàn tất trước tác vụ đầu | Output vẫn theo sequence đầu vào |
| Worker pool đầy | Dùng pool và hàng đợi có giới hạn, gửi vượt ngưỡng | Có chính sách từ chối hoặc backpressure; không làm EventLoop chạy công việc nặng |
| Một tác vụ lỗi | Làm một sequence ném exception | Sequence lỗi được xử lý; không tạo lỗ hổng khiến các kết quả sau bị giữ mãi |
| Channel đóng khi worker đang chạy | Đóng channel trước khi worker hoàn tất | Kết quả muộn không ghi vào channel đã đóng; tài nguyên vẫn được giải phóng |
| ByteBuf chuyển sang worker | Dùng buffer reference-counted và kiểm tra vòng đời | Không truy cập buffer đã release; retain/release cân bằng |
| Tải kéo dài | Gửi nhiều request trong khi giới hạn worker | In-flight và hàng đợi không tăng vô hạn |

## 6. Đồng bộ test ổn định

Không dùng Thread.sleep để đoán rằng worker đã chạy xong. Thời gian thực thi thay đổi theo máy, tải CI và lịch chạy thread. Hãy dùng:

- CountDownLatch để chờ đủ callback đã vào hoặc đã hoàn tất.
- CyclicBarrier khi nhiều worker phải cùng đến một điểm trước khi tiếp tục.
- Future.get(timeout, unit) để chờ một tác vụ cụ thể và nhận exception của nó.
- AtomicInteger để đo số tác vụ đang chạy và mức concurrency cao nhất.
- CopyOnWriteArrayList hoặc một cấu trúc thread-safe khi test cần thu thập kết quả từ nhiều thread.

Mọi thao tác chờ phải có timeout. Đặt việc mở latch và đóng channel trong finally để test thất bại vẫn giải phóng worker. Sau test, đóng EmbeddedChannel và gọi shutdownGracefully() cho executor group hoặc worker pool do test tạo ra. Không để thread nền sống qua nhiều test vì chúng làm kết quả phụ thuộc thứ tự chạy.

EmbeddedChannel phù hợp để kiểm tra logic pipeline và điều phối task. Những hành vi phụ thuộc socket thật, kernel, TCP backpressure, TLS handshake hoặc vòng đời kết nối cần có integration test với transport thực. Không nên dùng một test EmbeddedChannel để kết luận toàn bộ hành vi mạng ở môi trường production.

## 7. Chẩn đoán khi test thất bại

Khi thứ tự bị đảo, ghi log tối thiểu channel id, sequence đầu vào, sequence hoàn tất, sequence được ghi ra, tên hoặc định danh thread, số tác vụ đang bay và độ sâu hàng đợi. So sánh ba mốc nhận, hoàn tất và phát phản hồi để xác định việc đảo thứ tự xảy ra ở worker pool hay ở outbound pipeline.

Nếu test concurrency không đạt mức đồng thời mong muốn, kiểm tra số executor trong group, cách các ChannelHandlerContext được gắn executor và việc callback có đang chặn một thread hay không. Một group có nhiều thread không có nghĩa một context đơn lẻ sẽ tự chạy callback song song.

Nếu test thứ tự treo, kiểm tra sequence đầu tiên chưa có Completion, nhánh exception, nhánh từ chối tác vụ và trường hợp channel đóng. Một lỗ hổng sequence thường làm bộ đệm giữ toàn bộ kết quả phía sau.

## 8. Checklist trước khi đưa offload vào production

- [ ] Đã xác định executor sở hữu từng field mutable.
- [ ] Đã xác định thứ tự nào cần bảo toàn: thứ tự nhận, thứ tự xử lý hay thứ tự phản hồi.
- [ ] Nếu xử lý song song cùng channel, sequence được gán tại một điểm tuần tự.
- [ ] Kết quả được đưa về channel EventLoop trước khi cập nhật trạng thái và ghi theo thứ tự.
- [ ] Mọi sequence đều có kết quả thành công, kết quả lỗi hoặc trạng thái hủy được xử lý.
- [ ] Worker pool và số tác vụ đang bay có giới hạn.
- [ ] Chính sách queue đầy không đẩy công việc nặng trở lại EventLoop.
- [ ] ByteBuf được retain/release đúng nếu vượt qua ranh giới callback.
- [ ] Channel đóng và executor shutdown không để lại task hoặc tài nguyên chưa giải phóng.
- [ ] Test đã bao gồm thứ tự callback, concurrency giữa channel, hoàn tất ngược thứ tự và lỗi worker.

Khi các kiểm thử này ổn định, bạn có bằng chứng rằng việc offload đạt mục tiêu tách công việc khỏi I/O EventLoop, đồng thời vẫn giữ được các bảo đảm về thứ tự và vòng đời tài nguyên mà giao thức của ứng dụng yêu cầu.

