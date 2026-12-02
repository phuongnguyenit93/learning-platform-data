# CPU cao do tác vụ dài, vòng lặp hoặc tải quá mức

CPU cao trong một ứng dụng Netty thường xuất hiện cùng độ trễ tăng, timeout, hàng đợi phình to hoặc kết nối phản hồi chậm. Tuy vậy, phần trăm CPU của tiến trình chưa đủ để kết luận EventLoop có vấn đề. Một tác vụ tính toán chạy quá lâu trên EventLoop, một vòng lặp không có điểm dừng, một luồng CPU riêng bị bão hòa và lượng yêu cầu vượt quá năng lực xử lý có thể tạo ra biểu hiện gần giống nhau nhưng cần cách xử lý khác nhau.

Bài học này hướng dẫn lần theo đường đi từ triệu chứng đến luồng đang tiêu thụ CPU, xác định tác vụ gây nghẽn, sau đó chọn cách sửa phù hợp với mô hình xử lý bất đồng bộ của Netty. Mục tiêu là giữ EventLoop đủ nhẹ để tiếp tục phục vụ các Channel, đồng thời giới hạn công việc CPU để hệ thống không tự tạo thêm hàng đợi khi đã quá tải.

## 1. Nhận diện đúng loại sự cố

Ba nhóm nguyên nhân thường bị gộp chung dưới tên “CPU cao”:

| Nhóm | Dấu hiệu thường gặp | Câu hỏi cần trả lời |
|---|---|---|
| Tác vụ dài chiếm EventLoop | Một hoặc vài EventLoop thread dùng CPU cao; nhiều Channel gắn với loop đó cùng tăng độ trễ | Handler, callback hay tác vụ được schedule nào chạy quá lâu? |
| Vòng lặp nóng hoặc công việc lặp vô ích | Một thread gần như luôn chạy; stack trace lặp lại ở cùng đoạn code; số lần retry/poll tăng bất thường | Điều kiện thoát, trạng thái tiến triển và khoảng nghỉ của vòng lặp có đúng không? |
| Tải vượt năng lực | Nhiều thread cùng bận; request đến nhanh hơn request hoàn tất; queue và thời gian chờ tăng liên tục | Tốc độ nhận việc, chi phí CPU mỗi việc và giới hạn concurrency có cân bằng không? |

Một tiến trình có thể đồng thời gặp nhiều nhóm. Ví dụ, tải tăng làm hàng đợi CPU phình ra; mỗi request lại kích hoạt một vòng lặp retry; các callback hoàn tất tiếp tục chạy trên EventLoop. Vì vậy cần đo theo thread và theo giai đoạn xử lý thay vì chỉ nhìn một con số CPU tổng.

## 2. Hiểu phần việc của EventLoop

Netty dùng EventLoop để xử lý các sự kiện I/O và tác vụ gắn với Channel. Một Channel thường được đăng ký trên một EventLoop trong suốt vòng đời của nó. EventLoop lần lượt xử lý các sự kiện như đọc dữ liệu, gọi handler, ghi dữ liệu, tác vụ được đưa vào executor và tác vụ định thời.

Mô hình một thread xử lý tuần tự giúp giảm tranh chấp trạng thái và hạn chế nhu cầu khóa trong pipeline. Đổi lại, một handler chạy lâu sẽ trì hoãn mọi công việc đang chờ trên cùng EventLoop. Nếu một EventLoop quản lý nhiều Channel, sự cố ở một Channel có thể làm các Channel khác cùng loop chậm theo.

```mermaid
flowchart LR
    A[Channel A] --> L[EventLoop thread]
    B[Channel B] --> L
    C[Channel C] --> L
    L --> R[Read event]
    R --> H[Pipeline handler]
    H --> Q[Task queue]
    Q --> W[Write event]
    H --> X[CPU task quá dài]
    X --> D[Các event khác phải chờ]
```

EventLoop không phải một thread dành riêng cho từng Channel. Tăng số Channel vì thế không đồng nghĩa tăng số thread xử lý. Cũng không nên mặc định rằng tăng số EventLoop thread sẽ giải quyết được handler chặn lâu: nó có thể phân tán tải trong một số trường hợp, nhưng không làm cho một tác vụ đơn lẻ chạy nhanh hơn và có thể làm CPU tranh chấp nhiều hơn.

## 3. Phân biệt CPU cao với EventLoop bị chặn

EventLoop bị chặn không nhất thiết tiêu thụ CPU cao. `Thread.sleep`, `Future.get`, `CompletableFuture.join`, chờ khóa, gọi API đồng bộ hoặc đọc file đồng bộ có thể khiến EventLoop đứng chờ trong khi CPU của thread thấp. Ngược lại, một vòng lặp tính toán không dừng có thể dùng gần một lõi CPU liên tục mà không hề chờ I/O.

Hãy phân biệt ba chỉ số:

- **CPU của thread:** thời gian CPU thực sự được thread sử dụng. Một thread cao liên tục gợi ý công việc tính toán hoặc vòng lặp nóng.
- **Thời gian wall-clock của handler:** tổng thời gian từ lúc handler bắt đầu đến lúc kết thúc, bao gồm cả thời gian chờ. Handler có wall-clock dài nhưng CPU thấp thường đang chờ hoặc bị deschedule.
- **Độ trễ EventLoop:** thời gian một tác vụ nhỏ phải chờ trước khi được EventLoop thực thi. Độ trễ này tăng cho thấy loop đang bận, bị chặn hoặc bị hệ điều hành thiếu CPU.

Đo đồng thời ba chỉ số giúp tránh sửa nhầm. Chẳng hạn, chuyển một lời gọi I/O đồng bộ sang executor có thể giải phóng EventLoop; nhưng nếu nguyên nhân là vòng lặp tính toán trên worker pool, chỉ chuyển thread sẽ không giải quyết được tổng lượng CPU cần thiết.

## 4. Thu thập bằng chứng trước khi thay đổi cấu hình

Ghi lại thời điểm bắt đầu, mức tải, số kết nối, tỷ lệ request lỗi, p50/p95/p99 latency, throughput và mức CPU của tiến trình. So sánh với khoảng thời gian bình thường và xác định CPU tăng trước hay sau khi độ trễ tăng. Nếu có thể, giữ một cửa sổ quan sát đủ dài để thấy xu hướng thay vì chỉ chụp một mẫu.

Trên Linux, có thể xem CPU theo thread bằng `top -H -p <pid>` hoặc `pidstat -t -p <pid> 1`. Trên Windows, dùng Performance Monitor hoặc công cụ giám sát thread/process tương ứng. Cần kiểm tra cả CPU user và system: user CPU cao thường gắn với tính toán trong ứng dụng; system CPU cao có thể liên quan syscall, network stack, context switch hoặc hoạt động kernel.

Lấy thread dump khi sự cố đang xảy ra, tốt nhất là vài lần cách nhau một khoảng ngắn. Với JVM, có thể dùng:

```bash
jcmd <pid> Thread.print -l > thread-1.txt
jcmd <pid> Thread.print -l > thread-2.txt
```

Thread dump cho biết thread đang ở đâu tại thời điểm lấy mẫu, nhưng một dump đơn lẻ không chứng minh thread nào tiêu thụ nhiều CPU. Đối chiếu thread ID dạng native ID (`nid`) trong dump với thread ID mà công cụ hệ điều hành hiển thị; chuyển đổi cơ số khi cần. Lấy nhiều mẫu giúp nhận ra stack trace lặp lại và phân biệt thread đang chạy với thread đang chờ.

Để tìm phương thức nóng, dùng Java Flight Recorder (JFR), async-profiler ở chế độ CPU hoặc profiler tương đương. JFR có thể cho thấy mẫu CPU, call stack, allocation và hoạt động GC trong cùng khoảng thời gian. Khi cần, dùng `perf top` hoặc `perf record` để xem cả mã native. Chỉ bật profiler theo cách phù hợp môi trường và quyền vận hành; so sánh overhead của công cụ với tải nền.

## 5. Đo độ trễ EventLoop

Một phép đo hữu ích là gửi một tác vụ rất nhỏ vào EventLoop theo chu kỳ và ghi lại chênh lệch giữa thời điểm dự kiến với thời điểm thực thi. Nếu tác vụ bị trễ kéo dài trong lúc CPU hoặc hàng đợi tăng, đó là dấu hiệu EventLoop không có đủ thời gian phục vụ công việc mới.

Ví dụ minh họa phép đo đơn giản:

```java
EventLoop loop = channel.eventLoop();
long intervalNanos = TimeUnit.MILLISECONDS.toNanos(100);

Runnable[] probe = new Runnable[1];
probe[0] = () -> {
    long now = System.nanoTime();
    long lagNanos = Math.max(0L, now - expectedRunNanos.get());
    eventLoopLag.record(lagNanos, TimeUnit.NANOSECONDS);
    expectedRunNanos.set(now + intervalNanos);
    loop.schedule(probe[0], 100, TimeUnit.MILLISECONDS);
};

expectedRunNanos.set(System.nanoTime() + intervalNanos);
loop.schedule(probe[0], 100, TimeUnit.MILLISECONDS);
```

Đây là khung minh họa; `expectedRunNanos` và `eventLoopLag` là thành phần đo đạc của ứng dụng. Trong triển khai thật, tạo probe có kiểm soát cho từng EventLoop cần quan sát, hủy tác vụ khi loop hoặc ứng dụng dừng, tránh ghi log đồng bộ trong probe và không tạo thêm một lịch chạy dày đặc khi hệ thống đã quá tải. Định nghĩa phép đo nhất quán: lag là độ trễ so với lịch dự kiến, không phải thời gian chạy của chính probe.

Không nên chỉ dùng số lượng pending task làm kết luận. Queue có thể tăng do burst ngắn nhưng nhanh chóng được xử lý; ngược lại, một handler đang chạy liên tục có thể làm loop bị nghẽn dù số task chờ không lớn. Hãy ghép lag với thời gian xử lý handler, CPU theo thread và số task hoàn tất mỗi giây.

## 6. Tìm handler hoặc callback chạy quá lâu

Các đoạn code sau cần được rà soát trong đường đi của `channelRead`, `channelReadComplete`, `userEventTriggered`, `write`, `flush`, `exceptionCaught`, callback của `ChannelFuture` và tác vụ được schedule:

- Phân tích JSON/XML, giải mã, nén/giải nén, mã hóa, regex hoặc xử lý ảnh/tệp lớn.
- Tính toán mật mã, chữ ký, checksum hoặc xử lý dữ liệu theo vòng lặp lớn.
- Duyệt cấu trúc dữ liệu không có giới hạn, sắp xếp tập dữ liệu lớn hoặc tạo bản sao nhiều lần.
- Gọi database, HTTP client, filesystem hoặc service khác bằng API đồng bộ.
- Chờ `Future`, semaphore, lock, latch hoặc gọi `Thread.sleep`.
- Ghi log đồng bộ với payload lớn, stack trace dày hoặc log trong vòng lặp.

Đặt phép đo thời gian quanh từng giai đoạn có ý nghĩa: decode, xác thực, xử lý nghiệp vụ, encode và ghi. Dùng histogram thay vì chỉ lấy trung bình; p99 có thể tăng mạnh dù thời gian trung bình vẫn thấp. Khi có nhiều loại request, phân loại theo operation hoặc route, nhưng tránh gắn nhãn metric bằng ID người dùng hay giá trị có cardinality không giới hạn.

Một handler nên thực hiện nhanh các bước cần thiết để kiểm tra trạng thái, xác định quyền sở hữu dữ liệu, áp dụng giới hạn đầu vào và chuyển công việc nặng sang nơi xử lý phù hợp. Nếu một thao tác CPU nhỏ, có giới hạn và có thời gian chạy ổn định, giữ nó trên EventLoop có thể đơn giản và nhanh hơn việc chuyển thread. Quyết định phải dựa trên phép đo.

## 7. Nhận diện vòng lặp nóng

Vòng lặp nóng thường có ít hoặc không có điểm chờ, không tiến triển trạng thái, hoặc tự lên lịch lại quá nhanh. Một số mẫu lỗi phổ biến:

```java
// Sai: không có điều kiện thoát và không có tiến triển.
while (channel.isActive()) {
    if (channel.isWritable()) {
        sendNextChunk();
    }
}
```

```java
// Sai: retry liên tục khi điều kiện chưa thay đổi.
while (!connectionReady()) {
    attemptConnect();
}
```

Vòng lặp đầu có thể chiếm CPU ngay cả khi socket không writable. Vòng lặp thứ hai có thể tạo một cơn bão kết nối và log lỗi. Cách sửa là chuyển mô hình sang sự kiện: chỉ gửi khi có tín hiệu writability, chỉ thử kết nối lại sau một khoảng backoff, và kết thúc vòng xử lý khi hết dữ liệu hoặc hết ngân sách công việc.

Đặc biệt kiểm tra các vòng lặp đọc `ByteBuf`. Nếu chỉ số đọc không tiến lên, điều kiện dừng không đúng hoặc dữ liệu đầu vào không hợp lệ mà code cứ lặp lại cùng vị trí, thread có thể quay vô hạn. Mỗi vòng cần chứng minh một trong các điều sau: đã tiêu thụ dữ liệu, đã giảm phần việc còn lại, đã chờ một sự kiện bên ngoài hoặc sẽ kết thúc bằng lỗi có kiểm soát.

## 8. Chuyển vòng gửi dữ liệu sang sự kiện writability

Netty phát sự kiện `channelWritabilityChanged` khi trạng thái writable của Channel thay đổi theo ngưỡng write buffer. Producer nên dừng hoặc giảm tốc độ khi `channel.isWritable()` là `false`, rồi tiếp tục khi nhận được tín hiệu thích hợp. Không nên quay vòng liên tục để hỏi `isWritable()`.

```java
final class OutboundProducer extends ChannelDuplexHandler {
    private final Queue<ByteBuf> pending = new ArrayDeque<>();

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) throws Exception {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    private void drain(ChannelHandlerContext ctx) {
        while (ctx.channel().isWritable() && !pending.isEmpty()) {
            ByteBuf next = pending.poll();
            ctx.write(next);
        }
        ctx.flush();
    }
}
```

Đoạn mã chỉ minh họa điều kiện tiếp tục gửi. Ứng dụng thực tế phải giới hạn kích thước `pending`, xác định ai sở hữu từng `ByteBuf`, giải phóng các buffer còn chờ khi Channel đóng, và từ chối hoặc tạm dừng producer khi queue chạm giới hạn. `isWritable()` không tự giới hạn queue do ứng dụng tạo ra. Nếu producer vẫn đưa dữ liệu vào `pending` vô hạn, bộ nhớ vẫn tăng dù vòng gửi không còn bận CPU.

Queue `pending` trong ví dụ phải chỉ được đọc/ghi trên EventLoop của Channel; nếu producer khác thread muốn thêm dữ liệu, hãy đưa thao tác đó về loop bằng `ctx.executor().execute(...)`. Khi queue có thể chứa nhiều buffer, giới hạn số buffer hoặc số byte gửi trong một lượt `drain`, rồi lên lịch lượt tiếp theo để EventLoop còn thời gian xử lý event khác. Một queue bounded nhưng được xả toàn bộ trong một callback vẫn có thể tạo tác vụ dài.

## 9. Phân biệt tải hợp lệ với quá tải

Nếu nhiều EventLoop và worker thread cùng sử dụng CPU cao, throughput chạm trần trong khi request đến vẫn tăng, hệ thống có thể đang nhận nhiều việc hơn khả năng hoàn tất. Dấu hiệu thường gặp gồm:

- Số request đang xử lý và thời gian chờ tăng dần.
- p95/p99 latency tăng trước hoặc cùng lúc với timeout.
- Queue của executor, số tác vụ chờ và số kết nối đang hoạt động tăng liên tục.
- CPU duy trì gần giới hạn quota hoặc số core được cấp.
- Khi giảm lưu lượng đầu vào, độ trễ và queue giảm theo; khi tăng lại, chúng tăng trở lại.

Đừng kết luận quá tải chỉ từ một đỉnh CPU ngắn. Một burst có thể được hấp thụ bởi buffer hữu hạn và hệ thống hồi phục nhanh. Quá tải kéo dài xảy ra khi tốc độ đến trung bình lớn hơn năng lực phục vụ, hoặc khi biến động tải làm queue vượt ngân sách độ trễ và bộ nhớ.

## 10. Dùng ngân sách CPU để ước lượng năng lực

Một phép ước lượng đơn giản là lấy số request hoàn tất mỗi giây nhân với CPU time trung bình cho mỗi request. Ví dụ, nếu mỗi request tiêu thụ 2 ms CPU và hệ thống cần xử lý 10.000 request/giây, nhu cầu lý tưởng đã là khoảng 20 CPU-second mỗi giây, chưa tính overhead, GC, TLS, I/O và phần dự phòng. Đây chỉ là ước lượng ban đầu; phân phối chi phí và contention có thể khiến năng lực thực tế thấp hơn.

Little’s Law (`L = λ × W`) liên hệ số công việc trung bình trong hệ thống (`L`), tốc độ hoàn tất (`λ`) và thời gian lưu lại (`W`). Khi tốc độ đến vượt năng lực xử lý, `L` và `W` có thể tăng nhanh nếu không có giới hạn admission. Tăng concurrency trong khi CPU đã bão hòa thường chỉ chuyển công việc sang hàng đợi dài hơn.

Hãy tính ngân sách theo CPU quota và core thực sự được cấp cho container hoặc máy ảo, không chỉ theo số core của host. Kiểm tra CPU throttling, cpuset và giới hạn của orchestrator. `Runtime.availableProcessors()` phản ánh số processor JVM nhận biết được, nhưng cấu hình container và phiên bản JVM có thể ảnh hưởng kết quả. Đo trên đúng môi trường triển khai.

## 11. Tách công việc CPU khỏi EventLoop bằng executor có giới hạn

Khi profiling xác nhận một giai đoạn CPU-bound đủ dài, có thể chuyển giai đoạn đó sang một executor chuyên dụng. Executor cần có số worker hữu hạn và hàng đợi hữu hạn. Khi hết năng lực, ứng dụng phải từ chối hoặc giảm nhận việc; không dùng hàng đợi không giới hạn để che giấu quá tải.

Ví dụ dưới đây minh họa một handler chỉ nhận một request đang xử lý trên mỗi Channel. Request là DTO bất biến, không giữ tham chiếu đến `ByteBuf` đã được `SimpleChannelInboundHandler` tự giải phóng. Handler này giả định nó là thành phần duy nhất điều khiển `AUTO_READ` của Channel; pipeline có nhiều cơ chế pause cần dùng một bộ điều phối trạng thái đọc chung.

```java
interface CpuExecutor {
    void execute(Runnable task);
}

final class BoundedCpuExecutor implements CpuExecutor {
    private final ThreadPoolExecutor pool;

    BoundedCpuExecutor(int workers, int queueCapacity, ThreadFactory threadFactory) {
        this.pool = new ThreadPoolExecutor(
            workers,
            workers,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(queueCapacity),
            threadFactory,
            new ThreadPoolExecutor.AbortPolicy()
        );
    }

    @Override
    public void execute(Runnable task) {
        pool.execute(task);
    }

    void shutdown() {
        pool.shutdown();
    }
}

final class CpuWorkHandler extends SimpleChannelInboundHandler<Request> {
    private final CpuExecutor cpuExecutor;

    CpuWorkHandler(CpuExecutor cpuExecutor) {
        this.cpuExecutor = cpuExecutor;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, Request request) {
        // Ví dụ này chỉ cho phép một request đang xử lý trên Channel.
        ctx.channel().config().setAutoRead(false);

        try {
            cpuExecutor.execute(() -> {
                final Response response;
                try {
                    response = calculateWithInputLimits(request);
                } catch (RuntimeException error) {
                    ctx.executor().execute(() -> writeAndResume(ctx, Response.failed()));
                    return;
                }

                ctx.executor().execute(() -> writeAndResume(ctx, response));
            });
        } catch (RejectedExecutionException overloaded) {
            // Queue CPU đã đầy: trả lỗi có kiểm soát và không nhận thêm ngay.
            writeAndResume(ctx, Response.overloaded());
        }
    }

    private void writeAndResume(ChannelHandlerContext ctx, Response response) {
        if (!ctx.channel().isActive()) {
            return;
        }

        ctx.writeAndFlush(response).addListener(future -> {
            if (ctx.channel().isActive()) {
                ctx.channel().config().setAutoRead(true);
            }
        });
    }
}
```

Đây là khung minh họa, cần điều chỉnh kiểu `Request`/`Response`, exception mapping, timeout và lifecycle theo ứng dụng. Nếu request chứa dữ liệu từ `ByteBuf`, hãy chuyển thành DTO/byte array đã copy trước khi handler trả về, hoặc `retain()` đúng cách và `release()` đúng một lần sau khi worker hoàn tất. Không truyền một buffer đã bị auto-release cho worker.

Trong code thật, phải xử lý trường hợp Channel đóng trước khi worker hoàn tất, executor đang shutdown, callback không còn được chấp nhận và request hết deadline. Không bật `AUTO_READ` vô điều kiện nếu một thành phần khác vẫn đang pause Channel do queue outbound, giới hạn concurrency hoặc trạng thái shutdown. Hãy dùng một bộ điều phối có các lý do pause riêng và chỉ resume khi tất cả điều kiện đã được gỡ.

## 12. Chọn kích thước worker và queue

Pool CPU-bound thường cần số worker gần với ngân sách core có thể cấp cho loại công việc đó. Không có một con số phù hợp mọi ứng dụng: EventLoop, GC, TLS, logging và các tiến trình khác cũng cần CPU. Bắt đầu với pool nhỏ, đo throughput, p99, CPU throttling và context switch, rồi tăng hoặc giảm từng bước.

Queue capacity phải được suy ra từ ngân sách thời gian chờ và bộ nhớ. Nếu một task có thời gian phục vụ điển hình 5 ms, queue vài chục nghìn task có thể khiến request chờ lâu hơn deadline dù pool vẫn đang hoạt động. Giới hạn queue theo số task, byte hoặc chi phí ước lượng; request lớn không nên được tính như request nhỏ.

Tránh dùng `CallerRunsPolicy` một cách máy móc cho executor được gọi từ EventLoop. Khi pool đầy, policy này có thể chạy tác vụ CPU ngay trên thread gọi `execute`, chính là EventLoop mà ta đang cố bảo vệ. `AbortPolicy` kết hợp phản hồi quá tải hoặc admission control thường dễ dự đoán hơn. Nếu dùng policy khác, phải chứng minh nó không đưa công việc dài trở lại EventLoop.

## 13. Dùng DefaultEventExecutorGroup khi phù hợp

Netty hỗ trợ gắn một handler vào `EventExecutorGroup` khi xây dựng pipeline. Cách này có thể tách handler khỏi EventLoop I/O mà vẫn giữ mô hình sự kiện của pipeline:

```java
DefaultEventExecutorGroup businessGroup =
    new DefaultEventExecutorGroup(cpuWorkers);

ChannelPipeline pipeline = channel.pipeline();
pipeline.addLast(businessGroup, "bounded-business-handler", businessHandler);
```

Đây là một lựa chọn cho handler cần chạy trên executor khác. Tuy nhiên, cần hiểu chính xác thứ tự event, executor được gán cho handler, mức độ chia sẻ executor giữa Channel và chi phí CPU của công việc. Một handler được chuyển sang group không tự động tạo ra admission control cho toàn hệ thống. Nếu tất cả worker bận, các sự kiện vẫn có thể xếp hàng trong executor. Cần đo queue, đặt giới hạn tải và quản lý shutdown.

Với logic CPU-bound cần queue capacity và từ chối tác vụ rõ ràng, một `ThreadPoolExecutor` chuyên dụng thường cho phép kiểm soát chính sách đầy đủ hơn. Chọn cơ chế dựa trên yêu cầu pipeline và cách cần quan sát tải.

## 14. Giảm lượng công việc trước khi tăng số thread

Sau khi xác định hotspot, xem có thể giảm chi phí trên mỗi request không:

- Giới hạn kích thước frame, số phần tử, độ sâu lồng nhau và kích thước payload trước khi decode hoặc parse sâu.
- Tránh parse hoặc serialize cùng dữ liệu nhiều lần; tái sử dụng kết quả bất biến khi an toàn.
- Dùng thuật toán có độ phức tạp phù hợp với kích thước đầu vào và tránh regex có thể gây backtracking quá mức.
- Chỉ tính checksum, hash hoặc chữ ký khi giao thức yêu cầu; chọn implementation đã được tối ưu và đo trên payload thật.
- Giảm log payload và stack trace lặp; dùng sampling hoặc rate limit cho lỗi lặp lại.
- Chia công việc lớn thành chunk có ngân sách CPU và deadline rõ ràng; nhường quyền điều khiển giữa các chunk khi phù hợp.

Giảm CPU mỗi request thường cải thiện đồng thời throughput, tail latency và khả năng chịu tải. Thêm thread trước khi hiểu hotspot có thể tăng context switch, cache miss và contention mà không tăng năng lực thực tế.

## 15. Kiểm soát admission và backpressure

Khi tải tiến gần giới hạn, quyết định nhận thêm công việc phải được thực hiện sớm. Một hệ thống Netty có thể kết hợp:

- Giới hạn số request đang xử lý trên mỗi Channel và toàn hệ thống.
- Hàng đợi bounded cho executor, outbound producer và công việc phụ.
- Tạm dừng đọc bằng `AUTO_READ` hoặc cơ chế `read()` theo nhu cầu khi đã đạt ngưỡng.
- Dừng tạo output khi `channel.isWritable()` trả về `false`; tiếp tục khi writability thay đổi.
- Rate limit theo client hoặc loại operation và từ chối sớm khi vượt ngân sách.
- Deadline end-to-end để không tiếp tục tiêu tốn CPU cho request đã hết thời gian hữu ích.

Nên dùng ngưỡng high/low để tránh bật tắt đọc liên tục quanh một điểm. Khi queue vượt ngưỡng high, pause; chỉ resume khi giảm xuống dưới ngưỡng low. Có hard cap để giới hạn bộ nhớ trong tình huống xấu nhất. Nếu nhiều thành phần cùng điều khiển đọc, một coordinator cần giữ tập hợp pause reason; một thành phần không được tự bật đọc trong khi thành phần khác vẫn yêu cầu pause.

Từ chối sớm thường tốt hơn để request nằm lâu trong queue rồi timeout. Phản hồi quá tải nên có ý nghĩa với giao thức, có thể retry hay không phải được xác định rõ. Client retry cần exponential backoff, jitter và giới hạn số lần thử để tránh tạo retry storm.

## 16. Kiểm tra số EventLoop thread và giới hạn CPU

Netty thường chọn số EventLoop thread mặc định dựa trên số processor JVM nhận biết được và thuộc tính `io.netty.eventLoopThreads`; giá trị mặc định phổ biến là khoảng hai lần số processor. Đây là giá trị khởi đầu, không phải công thức tối ưu cho mọi workload. Container có quota CPU, máy có SMT, số Channel, mức TLS và phần việc CPU trong handler đều ảnh hưởng kết quả.

Có thể cấu hình số thread tường minh khi khởi tạo `NioEventLoopGroup`, hoặc đặt thuộc tính hệ thống phù hợp trước khi Netty khởi tạo cấu hình mặc định. Không thay đổi cấu hình khi ứng dụng đang chạy mà chưa có phép đo. Sau mỗi thay đổi, so sánh CPU theo EventLoop, lag, throughput, p99 và context switch.

Nếu chỉ một EventLoop nóng, kiểm tra phân bố Channel, handler và tác vụ gắn với loop đó. Nếu mọi loop đều nóng, có thể là tải tổng thể, chi phí xử lý chung hoặc CPU quota. Nếu EventLoop nhàn nhưng CPU worker nóng, tập trung vào executor CPU-bound. Nếu CPU hệ thống cao, kiểm tra network stack, syscall, interrupt, context switching và giới hạn container.

## 17. Phân biệt CPU ứng dụng, GC và cấp phát bộ nhớ

Tần suất cấp phát object hoặc buffer cao có thể làm GC tiêu tốn CPU. Khi CPU tăng, hãy quan sát allocation rate, GC pause, số lần GC, thời gian GC và tỷ lệ CPU của GC thread. Nếu profiler chỉ ra nhiều thời gian trong allocation hoặc garbage collector, tối ưu vòng đời object và lượng dữ liệu trung gian có thể hiệu quả hơn tăng EventLoop.

Netty `ByteBuf` dùng reference counting. Rò rỉ buffer thường biểu hiện qua direct memory tăng và cảnh báo leak, không nhất thiết làm CPU tăng ngay. Ngược lại, retain/release sai, copy dữ liệu nhiều lần hoặc tạo buffer liên tục có thể làm tăng chi phí quản lý bộ nhớ. Kiểm tra quyền sở hữu và số lần copy trong pipeline, nhưng không giữ buffer sống lâu hơn cần thiết để tránh allocation.

Không tắt GC hoặc thay đổi collector chỉ vì CPU cao. Trước tiên xác định CPU có nằm trong GC hay không, sau đó kiểm tra allocation profile, heap pressure và mục tiêu latency.

## 18. Các nguyên nhân đặc thù cần rà soát trong pipeline

| Thành phần | Dấu hiệu hoặc rủi ro | Hướng kiểm tra |
|---|---|---|
| Decoder / encoder | Payload lớn, nhiều lần copy, vòng lặp decode kéo dài | Đo byte/frame, giới hạn kích thước, profile phương thức decode/encode |
| Compression | CPU tăng theo tỷ lệ dữ liệu nén hoặc số stream | Đo mức nén, kích thước đầu vào, concurrency và thuật toán |
| TLS | CPU tăng khi handshake hoặc mã hóa payload lớn | Tách handshake khỏi steady-state trong phép đo; xem profiler và cấu hình TLS |
| Logging | CPU và allocation tăng khi log payload hoặc lỗi lặp | Sampling, giới hạn payload, giảm format và stack trace |
| Timer / scheduled task | Nhiều task ngắn chạy quá dày hoặc task tự schedule ngay | Kiểm tra chu kỳ, số task, cancellation và điều kiện dừng |
| Retry / reconnect | Nhiều lần thử đồng thời, không backoff | Exponential backoff, jitter, giới hạn retry và circuit breaker |
| Business callback | JSON, regex, crypto hoặc tính toán trên EventLoop | Profile theo operation và offload có giới hạn khi cần |

TLS, compression hoặc encode có thể tiêu thụ CPU hợp lệ. Không nên loại bỏ tính năng bảo mật hay giảm chất lượng giao thức chỉ để hạ CPU trước khi đo chi phí, xác định bottleneck và đánh giá lựa chọn thay thế an toàn.

## 19. Không dùng các cách chữa làm sự cố nặng hơn

Các cách xử lý sau thường làm hệ thống khó kiểm soát hơn:

- **Tăng vô hạn số thread:** làm tăng context switch và contention, đồng thời không tạo thêm CPU quota.
- **Dùng queue không giới hạn:** trì hoãn việc từ chối nhưng làm tăng memory, latency và số request hết deadline.
- **Chạy CPU task bằng `CallerRunsPolicy` từ EventLoop:** có thể kéo tác vụ nặng trở lại I/O thread.
- **Poll bằng vòng `while` hoặc schedule mỗi mili giây:** tạo công việc vô ích và chiếm CPU ngay cả khi không có tiến triển.
- **Retry ngay khi thất bại:** khuếch đại sự cố của dependency và tạo thêm tải.
- **Tắt `AUTO_READ` rồi quên bật lại:** Channel có thể dừng đọc vĩnh viễn; cần quản lý pause reason và lifecycle.
- **Bật lại đọc ngay khi worker hoàn tất:** có thể bỏ qua queue outbound hoặc giới hạn toàn cục vẫn đang bị vượt.
- **Chỉ tăng write buffer watermark:** tăng ngưỡng bộ đệm không làm CPU xử lý nhanh hơn và có thể tăng memory.
- **Chỉ xem CPU trung bình:** bỏ sót một EventLoop nóng, p99 cao hoặc throttling theo quota.

## 20. Quy trình xử lý sự cố theo thứ tự

```mermaid
flowchart TD
    A[CPU cao hoặc latency tăng] --> B[Đo CPU theo process và thread]
    B --> C[Thu thread dump và profile CPU]
    C --> D{Thread nào nóng?}
    D -->|EventLoop| E[Tìm handler, callback, timer hoặc vòng lặp]
    D -->|CPU executor| F[Tìm hotspot và queue CPU]
    D -->|GC / native / system| G[Phân tích allocation, GC, syscall hoặc quota]
    E --> H[Sửa thuật toán, bỏ blocking hoặc offload bounded]
    F --> I[Giảm chi phí, giới hạn concurrency và queue]
    G --> J[Điều chỉnh nguồn cấp phát hoặc môi trường sau khi đo]
    H --> K[Load test và kiểm tra tail latency]
    I --> K
    J --> K
    K --> L[Đặt alert, ngưỡng admission và kế hoạch rollback]
```

Trình tự thực tế:

1. Xác nhận thời điểm, tải, throughput, latency, CPU quota và tỷ lệ lỗi.
2. Xác định CPU tập trung ở EventLoop, executor, GC, native code hay kernel.
3. Dùng profiler để tìm call stack tiêu thụ CPU; dùng thread dump để hiểu trạng thái và luồng gọi.
4. Đối chiếu stack trace với handler, callback, scheduled task và operation cụ thể.
5. Sửa nguyên nhân gốc: giới hạn vòng lặp, giảm chi phí, bỏ blocking, offload có bounded queue hoặc áp dụng admission control.
6. Kiểm tra ByteBuf ownership, Channel lifecycle, timeout, rejection và backpressure sau khi thay đổi luồng thực thi.
7. Chạy lại tải đại diện, tải vượt ngưỡng và tình huống dependency chậm; so sánh với baseline.
8. Đặt metric và alert để phát hiện sớm queue growth, event loop lag và CPU throttling.

## 21. Ví dụ điều tra: một EventLoop làm chậm nhiều kết nối

Giả sử một server TCP có nhiều Channel. Khi tải tăng, một nhóm client báo p99 tăng mạnh trong khi throughput tổng gần như không đổi. `top -H` cho thấy một thread Netty dùng CPU gần một lõi. Hai thread dump cách nhau vài giây đều cho thấy thread đó đang ở cùng phương thức `decodeAndValidate`; JFR xác nhận phần lớn CPU nằm trong một biểu thức regex xử lý payload do client gửi.

Kết luận phù hợp không phải là “thiếu EventLoop thread” ngay lập tức. Cần xác định payload nào khiến regex tốn thời gian, giới hạn độ dài đầu vào, thay regex bằng parser có độ phức tạp dự đoán được, và đặt deadline/giới hạn request. Nếu phần xác thực vẫn cần CPU đáng kể, chuyển phần đó sang executor bounded, có giới hạn số request đồng thời và phản hồi quá tải khi queue đầy.

Sau thay đổi, kiểm tra rằng EventLoop lag giảm, các Channel dùng chung loop không còn bị kéo chậm, queue CPU không tăng vô hạn và p99 cải thiện dưới cùng tải. Thử cả payload hợp lệ lớn, payload sai định dạng và burst request để xác nhận giới hạn đầu vào hoạt động.

## 22. Ví dụ điều tra: toàn bộ worker pool bão hòa

Một dịch vụ chuyển xử lý JSON sang fixed thread pool. Ban đầu EventLoop lag giảm, nhưng sau khi lưu lượng tăng, CPU worker duy trì 100%, queue tăng liên tục và request timeout. Đây là dấu hiệu cho thấy việc offload đã bảo vệ I/O thread nhưng chưa giới hạn admission.

Đo CPU time trên mỗi request, throughput tối đa, queue wait time và p99. Giảm công việc parse không cần thiết, giới hạn payload, đặt queue capacity theo deadline, giới hạn request in-flight và trả lỗi quá tải khi executor đầy. Nếu có thể, phân loại request theo chi phí để một loại payload nặng không chiếm hết năng lực phục vụ. Kiểm tra retry của client có backoff và jitter.

Không tăng queue để làm biểu đồ lỗi biến mất. Queue dài chỉ chuyển lỗi từ rejection sớm thành latency dài, timeout và memory tăng. Một hệ thống ổn định phải có giới hạn rõ ràng và hành vi khi đạt giới hạn.

## 23. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm tra logic handler, giới hạn đầu vào, trạng thái pause/resume và hành vi khi executor từ chối tác vụ mà không cần mở socket thật. Với code offload, hãy inject executor hoặc abstraction để test có thể điều khiển thời điểm task được chạy và kiểm tra trạng thái trước/sau khi hoàn tất.

Ví dụ kiểm thử khung cho nhánh từ chối:

```java
@Test
void rejectsWorkWhenCpuQueueIsFull() {
    CpuExecutor rejectingExecutor = task -> {
        throw new RejectedExecutionException("test queue full");
    };
    EmbeddedChannel channel = new EmbeddedChannel(
        new CpuWorkHandler(rejectingExecutor)
    );

    channel.writeInbound(new Request("small-input"));

    Response response = channel.readOutbound();
    assertEquals(Response.overloaded(), response);
    assertTrue(channel.config().isAutoRead());

    channel.finishAndReleaseAll();
}
```

Đây là ví dụ minh họa; trong code sản phẩm, `CpuExecutor` cần là interface hoặc constructor nhận abstraction để có thể inject executor giả. Kiểm thử thêm các trường hợp:

- Task hoàn tất thành công và response được ghi trên executor đúng.
- Worker ném exception, Channel đóng trước khi callback chạy hoặc executor shutdown.
- Request hết deadline trước khi CPU task hoàn tất.
- Queue đầy và policy từ chối không chạy task trên EventLoop.
- `AUTO_READ` chỉ được bật lại khi tất cả pause reason đã được gỡ.
- Buffer được copy hoặc retain/release đúng khi công việc chạy bất đồng bộ.
- Queue outbound đạt high watermark thì producer dừng; khi xuống low watermark thì tiếp tục.

`EmbeddedChannel` không mô phỏng chính xác CPU scheduling, CPU quota, socket buffer, network congestion hay tải đa luồng thực tế. Dùng integration/load test trên môi trường gần production để xác minh năng lực và độ trễ.

## 24. Kiểm thử tải và tiêu chí chấp nhận

Thiết kế ít nhất ba loại tải: steady load ở mức dự kiến, burst ngắn cao hơn mức dự kiến và overload kéo dài. Có thể bổ sung soak test để phát hiện queue hoặc memory tăng dần. Dùng payload phân bố thực tế, bao gồm payload lớn, dữ liệu lỗi và các operation có chi phí CPU khác nhau.

Theo dõi cùng lúc:

- Throughput và tỷ lệ request thành công, bị từ chối, timeout.
- p50/p95/p99 latency từ đầu đến cuối.
- CPU process, CPU theo thread, CPU throttling và context switch.
- EventLoop lag và thời gian xử lý handler.
- Worker active count, queue depth, queue wait time, rejection count.
- Số request in-flight, kích thước queue theo byte và trạng thái `isWritable()`.
- Allocation rate, GC CPU/pause và direct memory nếu pipeline dùng nhiều `ByteBuf`.

Đặt tiêu chí trước khi chạy: p99 không vượt SLO ở tải mục tiêu, queue có giới hạn và trở về baseline sau burst, overload được từ chối có kiểm soát, EventLoop không bị CPU task dài chiếm dụng, không tăng lỗi reference counting và không có memory tăng liên tục. Kết quả phải so sánh trên cùng cấu hình CPU quota, JVM, Netty, TLS và dữ liệu đầu vào.

## 25. Vận hành và cảnh báo

Nên có dashboard theo từng lớp xử lý: EventLoop, CPU executor, pipeline, outbound và runtime JVM. Alert dựa trên xu hướng kết hợp thay vì một ngưỡng CPU đơn lẻ. Ví dụ, cảnh báo khi CPU cao đồng thời EventLoop lag tăng hoặc queue CPU vượt ngưỡng trong một khoảng thời gian; cảnh báo riêng khi rejection tăng hoặc queue không giảm sau burst.

Metric nên có nhãn giới hạn như tên pool, loại operation hoặc transport. Tránh dùng channel ID, IP, user ID hoặc request ID làm nhãn metric vì cardinality có thể tăng không giới hạn. Nếu cần điều tra một kết nối cụ thể, dùng trace hoặc log có sampling và chính sách bảo vệ dữ liệu.

Mọi thay đổi số thread, queue capacity, `AUTO_READ`, watermark hoặc chính sách từ chối cần có baseline, ngưỡng rollback và phép đo sau triển khai. Theo dõi sau rollout để bảo đảm queue thực sự giảm, p99 tốt hơn và CPU không chỉ chuyển từ EventLoop sang một pool khác.

## 26. Checklist chẩn đoán nhanh

- [ ] Xác định CPU cao nằm ở process, EventLoop, worker, GC hay kernel.
- [ ] Đối chiếu thread ID với thread dump và lấy nhiều mẫu trong lúc sự cố.
- [ ] Dùng JFR hoặc profiler CPU để tìm call stack nóng.
- [ ] Đo EventLoop lag, handler duration, queue depth và tail latency.
- [ ] Tìm blocking call, vòng lặp không tiến triển, polling và retry không backoff.
- [ ] Kiểm tra kích thước payload, decode/encode, regex, compression, TLS và logging.
- [ ] Nếu offload, dùng pool bounded, queue bounded và rejection có chủ đích.
- [ ] Không để `CallerRunsPolicy` chạy CPU task dài trên EventLoop.
- [ ] Phối hợp `AUTO_READ`, `channel.isWritable()` và pause reason để tạo backpressure.
- [ ] Xác minh ByteBuf ownership, timeout, Channel close và executor shutdown.
- [ ] Chạy steady, burst và overload test; so sánh p99 và khả năng hồi phục.
- [ ] Đặt dashboard/alert cho EventLoop lag, queue, rejection và CPU throttling.

## 27. Bài tập tự đánh giá

1. Một EventLoop thread dùng CPU cao, các loop khác nhàn. Bạn sẽ thu thập bằng chứng nào để phân biệt một Channel nóng với một handler được chia sẻ gây nghẽn nhiều Channel?
2. Thread dump cho thấy EventLoop đang ở `Future.get()` nhưng CPU thread thấp. Vì sao đây vẫn là sự cố EventLoop và bạn sẽ thay đổi luồng xử lý ra sao?
3. Một vòng `while (channel.isWritable())` không có dữ liệu để gửi vẫn tiêu thụ CPU. Hãy chuyển logic đó sang mô hình event-driven và nêu cách giới hạn queue pending.
4. Worker pool có 8 thread, queue không giới hạn và CPU luôn 100%. Hãy giải thích vì sao tăng queue không làm tăng throughput, sau đó đề xuất chính sách bounded admission.
5. Khi một CPU task hoàn tất, vì sao handler không nên luôn gọi `setAutoRead(true)`? Hãy mô tả cách phối hợp nhiều pause reason.
6. Một lần profiling cho thấy GC thread chiếm phần lớn CPU. Những metric allocation và GC nào cần đối chiếu trước khi đổi collector?
7. Thiết kế bài load test chứng minh rằng hệ thống từ chối sớm khi quá tải, giữ p99 trong SLO ở tải mục tiêu và hồi phục sau burst.

## 28. Tài liệu tham khảo

- Netty 4.1 User Guide: https://netty.io/wiki/user-guide-for-4.x.html
- Netty API, `EventLoop`: https://netty.io/4.1/api/io/netty/channel/EventLoop.html
- Netty API, `EventLoopGroup`: https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html
- Netty API, `ChannelConfig`: https://netty.io/4.1/api/io/netty/channel/ChannelConfig.html
- Netty API, `ChannelOutboundBuffer`: https://netty.io/4.1/api/io/netty/channel/ChannelOutboundBuffer.html
- Java Flight Recorder documentation: https://docs.oracle.com/en/java/javase/17/jfapi/flight-recorder-api.html
- Java `ThreadPoolExecutor` API: https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html

Khi đọc tài liệu API, đối chiếu với phiên bản Netty và JDK thực tế của dự án. Các ví dụ trong bài giải thích cách tổ chức xử lý và kiểm soát tải; cần tích hợp exception handling, lifecycle, metrics và chính sách bảo mật theo giao thức của ứng dụng.
