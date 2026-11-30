# Dọn executor, bộ hẹn giờ và tài nguyên native

Một ứng dụng Netty thường tạo nhiều tài nguyên sống lâu hơn một request: **EventLoopGroup**, nhóm executor cho handler, executor chạy tác vụ blocking, bộ hẹn giờ, channel đang mở và các đối tượng dùng bộ nhớ native. Nếu chỉ đóng socket mà bỏ quên những tài nguyên này, tiến trình vẫn có thể giữ thread, giữ direct memory hoặc tiếp tục chạy tác vụ nền sau khi dịch vụ đã ngừng nhận kết nối.

Quản lý vòng đời tốt bắt đầu từ một nguyên tắc: **mỗi tài nguyên phải có chủ sở hữu rõ ràng, thời điểm ngừng nhận việc mới và một bước kết thúc có thể quan sát được**. Thành phần tạo tài nguyên thường chịu trách nhiệm đóng nó; thành phần dùng chung chỉ đóng tài nguyên tại ranh giới vòng đời mà nó sở hữu.

Sau bài học này, bạn có thể:

- Phân biệt tài nguyên thuộc về một **Channel**, một dịch vụ hay toàn bộ tiến trình.
- Dừng server theo thứ tự để không tạo thêm công việc trong lúc đang thu hồi tài nguyên.
- Hủy scheduled task và dừng timer đúng cách.
- Kết thúc **EventLoopGroup**, **EventExecutorGroup** và executor bên ngoài.
- Quản lý **ByteBuf**, direct memory và tài nguyên native theo hợp đồng ownership.
- Kiểm tra việc shutdown bằng log, metric và bài kiểm thử vòng đời.

## 1. Xác định chủ sở hữu của từng tài nguyên

Không phải mọi đối tượng Netty đều cần gọi **close()** hoặc **shutdown()**. Trước khi viết mã dọn dẹp, hãy xác định ai tạo đối tượng, ai dùng nó và phạm vi tồn tại của nó.

| Tài nguyên | Phạm vi thường gặp | Cách kết thúc |
|---|---|---|
| Server **Channel** | Một listener của dịch vụ | Gọi **close()** để ngừng accept |
| Child **Channel** | Một kết nối client | Đóng khi kết nối kết thúc hoặc dịch vụ dừng |
| **EventLoopGroup** | Một server hoặc một runtime | Đóng các channel trước, sau đó gọi **shutdownGracefully()** |
| **EventExecutorGroup** gắn với pipeline | Một dịch vụ hoặc một nhóm handler | Dừng sau khi channel không còn phát sinh công việc cho handler |
| **ExecutorService** chạy tác vụ blocking | Một dịch vụ | **shutdown()**, chờ có giới hạn, rồi mới cân nhắc **shutdownNow()** |
| **ScheduledFuture** của EventLoop | Một channel hoặc một tác vụ | Gọi **cancel()** khi tác vụ hết nhu cầu |
| **HashedWheelTimer** | Thường là một dịch vụ | Gọi **stop()** đúng một lần từ thread điều phối vòng đời |
| **ByteBuf** | Một thông điệp hoặc một tác vụ xử lý | Chuyển giao hoặc **release()** đúng một lần |
| Native transport và file descriptor | Channel và EventLoop sở hữu chúng | Đóng channel và kết thúc EventLoopGroup |
| TLS context dùng OpenSSL | Một dịch vụ hoặc cấu hình TLS | Tuân theo API reference-count của implementation nếu có |

Một **EventLoopGroup** thường phục vụ nhiều channel. Không tạo một group cho mỗi kết nối và cũng không shutdown group khi một channel riêng lẻ đóng. Ngược lại, một **ByteBuf** thường có vòng đời ngắn và phải được giải phóng ngay khi bên sở hữu cuối cùng hoàn tất công việc.

Nên gom các tài nguyên cấp dịch vụ vào một đối tượng runtime hoặc thành phần lifecycle. Đối tượng đó lưu lại những tài nguyên đã tạo, biết trạng thái đang chạy hay đang dừng, và cung cấp một điểm dừng có thể gọi an toàn nhiều lần. Các tài nguyên dùng chung như **GlobalEventExecutor.INSTANCE** là singleton của Netty; ứng dụng không sở hữu chúng và không tự shutdown chúng.

## 2. Dừng dịch vụ theo một trình tự nhất quán

Shutdown là một quá trình có thứ tự. Nếu dừng EventLoop trước khi đóng channel, channel có thể không còn thread để xử lý việc đóng. Nếu dừng executor trước khi ngừng nhận request, handler vẫn có thể gửi tác vụ vào một executor đã từ chối công việc.

Một trình tự phù hợp cho server thường gồm các bước sau:

1. **Chuyển dịch vụ sang trạng thái stopping.** Dùng một cờ trạng thái nguyên tử để chỉ một luồng điều phối thực hiện shutdown. Từ thời điểm này, API nội bộ từ chối request mới và không tạo thêm timer hoặc scheduled task.
2. **Ngừng nhận kết nối mới.** Đóng server listening channel và chờ thao tác đóng hoàn tất trong một khoảng thời gian hữu hạn. Việc này ngăn listener tiếp tục accept kết nối.
3. **Dừng nguồn phát sinh tác vụ theo lịch.** Hủy các **ScheduledFuture** còn hoạt động và dừng timer dùng chung. Nếu callback đang chạy, callback cần kiểm tra trạng thái stopping trước khi tạo thêm công việc.
4. **Đóng các child channel.** Theo dõi những kết nối đã accept bằng **ChannelGroup** hoặc một registry có vòng đời tương đương. Đóng nhóm channel và quan sát future tổng hợp kết quả.
5. **Kết thúc executor xử lý công việc ngoài EventLoop.** Ngừng nhận task mới, cho task đang chạy một khoảng thời gian để hoàn tất và xử lý các task bị từ chối hoặc bị hủy.
6. **Shutdown các executor của handler và EventLoopGroup.** Chỉ thực hiện sau khi channel đã được yêu cầu đóng và các nguồn tạo công việc mới đã dừng. Chờ future kết thúc với timeout có giới hạn.
7. **Giải phóng tài nguyên dùng chung còn lại.** Ví dụ, release TLS context có reference count sau khi channel và engine sử dụng nó đã kết thúc.

Thứ tự cụ thể có thể thay đổi nếu ứng dụng có dependency riêng. Điều quan trọng là phải bảo đảm một tài nguyên không bị đóng khi tài nguyên khác vẫn cần nó. Ví dụ, nếu tác vụ trong blocking executor còn gửi kết quả về EventLoop, hãy giữ EventLoop hoạt động cho đến khi executor đó đã drain hoặc đã bị buộc dừng.

### Graceful shutdown của Netty

**EventLoopGroup.shutdownGracefully(quietPeriod, timeout, unit)** trả về một Netty **Future**. Netty cho các task đã được lên lịch cơ hội kết thúc trong giai đoạn shutdown. Trong quiet period, việc có thêm task có thể làm thời gian chờ yên lặng bắt đầu lại; timeout đặt giới hạn tổng thể cho quá trình này. Vì vậy, ứng dụng nên dừng nguồn tạo task trước khi gọi phương thức shutdown.

Không nên dựa vào shutdown của group để thay thế việc đóng channel. Hãy chủ động đóng listener và các channel đang hoạt động, sau đó mới shutdown group. Theo dõi future trả về hoặc **terminationFuture()** để biết group đã kết thúc. Nếu hết timeout mà group chưa dừng, ghi log rõ tên group và số thời gian đã chờ để đội vận hành điều tra.

Không gọi **sync()**, **await()** hoặc một thao tác chờ blocking trên chính EventLoop đang xử lý callback đó. Việc này có thể chặn thread duy nhất xử lý I/O và gây deadlock hoặc **BlockingOperationException**. Hãy thực hiện shutdown trên thread điều phối lifecycle, thread quản lý ứng dụng hoặc một executor riêng.

## 3. Quản lý scheduled task và timer

Netty cung cấp lịch chạy tác vụ trực tiếp trên EventLoop:

~~~java
ScheduledFuture<?> heartbeat = channel.eventLoop().scheduleAtFixedRate(
    () -> sendHeartbeat(channel),
    0,
    30,
    TimeUnit.SECONDS
);

channel.closeFuture().addListener(future -> heartbeat.cancel(false));
~~~

Tác vụ gắn với một channel nên kết thúc khi channel đóng. Listener trên **closeFuture()** giúp hủy lịch ngay cả khi channel bị đóng do lỗi mạng hoặc peer ngắt kết nối. Nếu tác vụ có thể được hủy từ nhiều nơi, lưu future trong một registry an toàn luồng và xóa nó khi đã hủy.

**scheduleAtFixedRate** giữ nhịp theo mốc thời gian định kỳ; **scheduleWithFixedDelay** tính khoảng trễ sau khi lần chạy trước kết thúc. Cả hai đều chạy trên EventLoop được chọn. Một tác vụ nặng hoặc blocking sẽ làm chậm I/O của các channel dùng chung EventLoop. Hãy chỉ để callback ngắn, không blocking; chuyển xử lý nặng sang executor phù hợp và đưa kết quả trở lại EventLoop khi cần cập nhật channel.

Callback định kỳ cần tự xử lý exception. Một exception thoát khỏi task định kỳ có thể làm lịch không tiếp tục chạy theo cách ứng dụng mong đợi. Hãy bắt lỗi tại ranh giới task, ghi log có ngữ cảnh và quyết định rõ có tiếp tục lịch hay chuyển dịch vụ sang trạng thái lỗi.

### Khi dùng HashedWheelTimer

**HashedWheelTimer** hữu ích cho số lượng lớn timeout có độ chính xác phù hợp với cơ chế bánh xe thời gian. Nó tạo worker thread riêng, vì vậy cần được chia sẻ ở phạm vi dịch vụ thay vì tạo mới cho từng request hoặc từng channel.

~~~java
Timeout idleTimeout = timer.newTimeout(timeout -> {
    if (channel.isActive() && !stopping.get()) {
        channel.close();
    }
}, 60, TimeUnit.SECONDS);

channel.closeFuture().addListener(future -> idleTimeout.cancel());
~~~

Khi dịch vụ dừng, gọi **timer.stop()** một lần từ thread điều phối lifecycle. Phương thức này trả về tập các timeout chưa được xử lý; có thể ghi nhận số lượng đó để điều tra nếu chúng đại diện cho công việc bị bỏ dở. Không gọi **stop()** từ chính timer worker thread. Nếu timer được dùng chung, một channel đóng chỉ nên hủy timeout của channel đó, không dừng toàn bộ timer.

Đừng dùng timer để che giấu một vòng đời không rõ ràng. Mỗi timeout cần có chủ sở hữu, điều kiện hủy và hành vi xác định khi channel hoặc dịch vụ đã dừng.

## 4. Kết thúc executor chạy tác vụ ngoài EventLoop

Một số handler cần gọi thư viện blocking, truy cập hệ thống file hoặc thực hiện phép tính tốn CPU. Những việc này nên chạy trên executor riêng với giới hạn thread và hàng đợi phù hợp. Executor cần được quản lý như một tài nguyên của dịch vụ.

Trình tự cơ bản với **ExecutorService**:

~~~java
private static void stopExecutor(ExecutorService executor) {
    executor.shutdown(); // Từ chối task mới, cho task đã nhận cơ hội hoàn tất.
    try {
        if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
            executor.shutdownNow(); // Yêu cầu hủy task đang chạy và trả task chưa bắt đầu.
            if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                log.warn("Executor vẫn chưa kết thúc sau thời gian chờ");
            }
        }
    } catch (InterruptedException e) {
        executor.shutdownNow();
        Thread.currentThread().interrupt();
    }
}
~~~

**shutdownNow()** chỉ gửi yêu cầu ngắt; nó không thể bảo đảm dừng một task đang bỏ qua interrupt hoặc đang mắc trong lời gọi native không có timeout. Các task blocking cần timeout, kiểm tra interrupt và cơ chế hủy riêng khi phù hợp. Hãy ghi nhận task nào chưa kết thúc thay vì giả định thread đã biến mất.

Nếu dùng **DefaultEventExecutorGroup** để chạy handler ngoài EventLoop I/O, group đó cũng có vòng đời riêng. Khởi tạo một group có kích thước được kiểm soát cho dịch vụ, truyền nó vào pipeline theo đúng mục đích, rồi shutdown khi các channel đã ngừng phát sinh event. Không tạo group mới trong mỗi lần **channelRead**.

Executor ngoài Netty có thể bị từ chối task khi đã shutdown hoặc khi hàng đợi đầy. Handler phải xử lý **RejectedExecutionException**: giải phóng mọi buffer đã retain, trả lỗi phù hợp hoặc đóng channel theo chính sách. Không được để đường đi lỗi làm rò rỉ **ByteBuf**.

Khi task chạy ngoài EventLoop cần gửi kết quả về channel, hãy quay lại executor của channel và kiểm tra channel còn hoạt động. Nếu channel đã đóng, giải phóng đối tượng ref-counted chứa kết quả thay vì gửi nó vào pipeline.

## 5. Quản lý ByteBuf và bộ nhớ native

Netty dùng reference counting để quản lý nhiều đối tượng có thể giữ bộ nhớ native. Một **ByteBuf** có reference count lớn hơn 0 vẫn đang được giữ. Khi bên sở hữu cuối cùng gọi **release()** và count về 0, vùng nhớ có thể được tái sử dụng hoặc giải phóng theo allocator.

Quy tắc quan trọng là xác định rõ điểm chuyển giao ownership:

- Handler nhận message phải biết framework hoặc handler nào chịu trách nhiệm release.
- **SimpleChannelInboundHandler** mặc định tự release message sau khi callback kết thúc; nếu giữ message để xử lý bất đồng bộ, phải retain trước khi trả về.
- **ChannelInboundHandlerAdapter** không tự động release message bị loại bỏ; handler phải release hoặc chuyển quyền sở hữu bằng cách forward message.
- Khi forward một message, bên gửi không tiếp tục release nếu quyền sở hữu đã được chuyển cho handler tiếp theo.
- Mỗi lần retain phải có một đường release tương ứng, kể cả khi task bị từ chối hoặc phát sinh exception.

Ví dụ chuyển một bản tham chiếu sang executor khác:

~~~java
ByteBuf retained = message.retainedDuplicate();
try {
    blockingExecutor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException e) {
    retained.release();
    ctx.fireExceptionCaught(e);
}
~~~

Trong ví dụ, handler phải bảo đảm **message** ban đầu được xử lý theo hợp đồng của superclass hoặc pipeline. Bản duplicate có reference count được giữ riêng cho task nền; task giải phóng nó trong **finally**, còn nhánh executor từ chối task giải phóng ngay. Nếu task cần giữ dữ liệu lâu hơn, hãy cân nhắc sao chép phần dữ liệu cần thiết sang đối tượng Java độc lập thay vì giữ một buffer pooled trong thời gian dài.

### Direct memory và allocator

**PooledByteBufAllocator** tái sử dụng vùng nhớ để giảm chi phí cấp phát. Vì vậy, việc tiến trình vẫn giữ một lượng direct memory sau khi tải giảm không tự động chứng minh có leak. Hãy phân biệt bộ nhớ được allocator giữ để tái sử dụng với buffer còn reference count chưa về 0.

Allocator dùng chung như **PooledByteBufAllocator.DEFAULT** không phải một executor mà ứng dụng cần shutdown trong mỗi lần dừng server. Trọng tâm là release buffer đúng ownership, tránh giữ buffer trong collection lâu dài và theo dõi metric allocator khi điều tra bộ nhớ. Với thread pool tồn tại lâu, xem xét chính sách thread-local cache và cách dọn cache phù hợp với phiên bản Netty đang dùng; không tự gọi API nội bộ để ép giải phóng bộ nhớ.

### Native transport và TLS

Các transport như epoll hoặc kqueue quản lý tài nguyên hệ điều hành thông qua channel và EventLoop. Đóng channel giải phóng tài nguyên gắn với kết nối; shutdown group kết thúc các EventLoop và worker tương ứng. Không tự đóng file descriptor mà Netty đang sở hữu.

Nếu dùng TLS với OpenSSL provider, kiểm tra loại context cụ thể và hợp đồng reference-count của nó. Một số implementation có tài nguyên native được quản lý bằng reference count. Chỉ release context sau khi các channel hoặc engine còn sử dụng nó đã kết thúc. Không giả định mọi implementation của **SslContext** đều có cùng yêu cầu cleanup.

Không dùng **System.gc()** như một bước shutdown. Garbage collection không thay thế **release()** và cũng không chứng minh native resource đã được thu hồi.

## 6. Ví dụ điều phối shutdown ở cấp dịch vụ

Ví dụ sau minh họa một server có listener, child channel, handler executor, blocking executor và timer dùng chung. Phương thức **stop()** phải được gọi từ thread điều phối lifecycle, không gọi từ EventLoop hoặc timer worker.

~~~java
final class NettyRuntime implements AutoCloseable {
    private final EventLoopGroup boss = new NioEventLoopGroup(1);
    private final EventLoopGroup workers = new NioEventLoopGroup();
    private final EventExecutorGroup handlerExecutors =
        new DefaultEventExecutorGroup(4);
    private final ExecutorService blockingExecutor =
        Executors.newFixedThreadPool(8);
    private final HashedWheelTimer timer = new HashedWheelTimer();
    private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);
    private final AtomicBoolean stopping = new AtomicBoolean();

    private volatile Channel serverChannel;

    // Gọi trong ChannelInitializer khi một child channel được tạo.
    private void trackChild(Channel channel) {
        childChannels.add(channel);
    }

    @Override
    public void close() {
        if (!stopping.compareAndSet(false, true)) {
            return;
        }

        // 1. Ngừng accept trước khi đóng các kết nối đã được accept.
        Channel listener = serverChannel;
        if (listener != null
                && !listener.close().awaitUninterruptibly(5, TimeUnit.SECONDS)) {
            log.warn("Listener chưa đóng trong thời gian chờ");
        }

        // 2. Dừng nguồn tạo timeout mới.
        Set<Timeout> pendingTimeouts = timer.stop();
        if (!pendingTimeouts.isEmpty()) {
            log.warn("Còn {} timeout chưa được xử lý", pendingTimeouts.size());
        }

        // 3. Đóng tất cả child channel đã đăng ký.
        if (!childChannels.close().awaitUninterruptibly(5, TimeUnit.SECONDS)) {
            log.warn("Một số child channel chưa đóng trong thời gian chờ");
        }

        // 4. Drain task nền khi EventLoop vẫn còn khả năng nhận callback.
        stopExecutor(blockingExecutor);

        // 5. Kết thúc executor của handler rồi đến các EventLoop.
        awaitShutdown(
            handlerExecutors.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "handler-executors"
        );
        awaitShutdown(
            workers.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "worker-event-loops"
        );
        awaitShutdown(
            boss.shutdownGracefully(0, 10, TimeUnit.SECONDS),
            "boss-event-loop"
        );

        // 6. Release TLS context hoặc tài nguyên ref-counted cấp dịch vụ
        // tại đây, sau khi channel/engine sử dụng chúng đã kết thúc.
    }

    private static void awaitShutdown(
            io.netty.util.concurrent.Future<?> future, String name) {
        if (!future.awaitUninterruptibly(12, TimeUnit.SECONDS)) {
            log.warn("{} chưa kết thúc trong thời gian chờ", name);
        }
    }

    private static void stopExecutor(ExecutorService executor) {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    log.warn("Blocking executor chưa kết thúc");
                }
            }
        } catch (InterruptedException e) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

Đây là khung điều phối; phần khởi tạo server cần đăng ký child channel trong **ChannelInitializer**, lưu listener channel sau khi bind thành công và xử lý cleanup nếu startup thất bại giữa chừng. **GlobalEventExecutor.INSTANCE** là executor dùng chung của Netty nên ví dụ không shutdown nó. Trong ứng dụng thực tế, các thao tác chờ có giới hạn phải đi kèm log và metric để biết tài nguyên nào chưa kết thúc.

Nếu **stop()** được gọi đồng thời từ nhiều luồng, cờ **AtomicBoolean** bảo đảm chỉ một luồng đi qua trình tự cleanup. Nếu startup và shutdown có thể chạy đồng thời, cần thêm đồng bộ hóa để không bỏ sót channel được tạo sau khi registry đã được đóng.

## 7. Xử lý lỗi trong quá trình cleanup

Cleanup cũng có thể gặp lỗi. Một channel có thể đã đóng trước khi dịch vụ bắt đầu dừng; timer có thể đã được dừng bởi một đường lifecycle khác; executor có thể không phản hồi interrupt. Thiết kế cleanup nên có tính idempotent ở cấp dịch vụ và ghi nhận từng bước thất bại.

Một số nguyên tắc thực tế:

- Đặt trạng thái stopping trước khi dừng tài nguyên để handler không tạo thêm công việc.
- Dùng **compareAndSet** hoặc một cơ chế khóa phù hợp để tránh hai luồng cùng shutdown một runtime.
- Chờ có giới hạn và log rõ tài nguyên, thời gian chờ, nguyên nhân nếu có.
- Giữ lại interrupt khi bắt **InterruptedException**; không nuốt tín hiệu dừng của thread điều phối.
- Dùng **finally** để release đối tượng ref-counted ngay cả khi xử lý thất bại.
- Xử lý **RejectedExecutionException** tại nơi submit task và dọn mọi tài nguyên đã retain.
- Khi startup thất bại một phần, đóng các tài nguyên đã tạo theo thứ tự ngược với dependency của chúng.

Không nên bắt mọi exception rồi bỏ qua. Nếu một bước cleanup thất bại, vẫn nên tiếp tục đóng các tài nguyên độc lập khác, nhưng phải ghi nhận lỗi và báo trạng thái shutdown không hoàn chỉnh. Có thể gom lỗi vào kết quả shutdown để hệ thống quản lý quyết định có cho phép tiến trình kết thúc hay cần cảnh báo.

## 8. Quan sát và kiểm chứng vòng đời

Một shutdown được xem là hoàn tất khi tài nguyên đã kết thúc và điều đó được xác nhận bằng tín hiệu quan sát được. Chỉ thấy log “server stopped” sau khi gọi **close()** là chưa đủ.

Nên theo dõi:

- Số listener và child channel đang hoạt động trước và sau shutdown.
- Thời gian đóng channel, thời gian kết thúc từng EventLoopGroup và executor.
- Số task bị từ chối, task định kỳ còn tồn tại và timeout chưa xử lý.
- Số thread còn sống theo tên prefix của Netty, timer và executor ứng dụng.
- Metric heap/direct memory và metric allocator khi nghi ngờ buffer bị giữ.
- Log leak detector có thông tin allocation trace khi bật mức kiểm tra phù hợp.

Trong môi trường kiểm thử, có thể bật leak detection ở mức **ADVANCED** hoặc **PARANOID** cho các test liên quan đến ownership. Mức kiểm tra cao có chi phí đáng kể, vì vậy cần cân nhắc khi bật trong production. **ByteBuf.touch(hint)** có thể bổ sung dấu vết gợi ý nơi buffer được chuyển giao, giúp đọc log leak dễ hơn.

Một bộ kiểm thử lifecycle nên bao gồm:

1. Mở nhiều client connection, bắt đầu shutdown và xác nhận listener ngừng accept kết nối mới.
2. Xác nhận child channel được đóng và **closeFuture()** hoàn tất.
3. Lên lịch heartbeat hoặc idle timeout, đóng channel rồi xác nhận task không tiếp tục tác động lên channel.
4. Gửi task vào blocking executor, shutdown trong lúc task đang chạy và kiểm tra cả đường hoàn tất lẫn đường bị interrupt hoặc timeout.
5. Giữ và chuyển giao **ByteBuf** qua handler bất đồng bộ, kiểm tra mọi nhánh thành công, exception và rejected task đều release đúng một lần.
6. Chờ các group kết thúc và kiểm tra thread của timer/executor không còn hoạt động sau khoảng thời gian hợp lý.
7. Mô phỏng lỗi startup sau khi một phần tài nguyên đã được tạo và xác nhận cleanup vẫn đóng được các phần đó.

**EmbeddedChannel** phù hợp để kiểm thử logic pipeline, handler và việc giải phóng message trong phạm vi nhỏ. Nó không thay thế integration test cho socket thật, native transport, TLS provider hoặc shutdown của toàn bộ EventLoopGroup. Những phần đó cần test ở cấp runtime trên môi trường hỗ trợ transport tương ứng.

## 9. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Chỉ đóng listener | Child channel vẫn giữ kết nối và tài nguyên | Theo dõi và đóng toàn bộ child channel |
| Shutdown EventLoop trước khi đóng channel | Channel và callback có thể không hoàn tất đúng cách | Đóng channel trước, shutdown group sau |
| Tạo **HashedWheelTimer** theo từng request | Tăng worker thread và khó quản lý vòng đời | Dùng timer chia sẻ theo dịch vụ |
| Quên hủy scheduled task | Task giữ tham chiếu channel hoặc tiếp tục chạy | Hủy theo **closeFuture()** hoặc trạng thái chủ sở hữu |
| Block trong EventLoop khi chờ shutdown | I/O bị đình trệ hoặc deadlock | Chạy điều phối shutdown trên thread khác |
| Gọi **shutdownNow()** ngay lập tức | Task đang chạy có thể bị ngắt giữa thao tác | Drain có timeout, sau đó mới yêu cầu dừng cưỡng bức |
| Retain buffer rồi submit task thất bại mà không release | Direct memory bị giữ | Release trong nhánh rejected và mọi nhánh lỗi |
| Release buffer sau khi đã chuyển ownership | Double release hoặc lỗi reference count | Viết rõ hợp đồng chuyển giao giữa handler |
| Cho rằng direct memory còn được allocator giữ là leak | Chẩn đoán sai nguyên nhân | Đối chiếu allocator metric, reference count và leak detector |
| Shutdown tài nguyên dùng chung của Netty | Ảnh hưởng thành phần khác trong cùng tiến trình | Chỉ đóng tài nguyên mà runtime thực sự sở hữu |

## 10. Checklist khi đưa vào vận hành

- [ ] Mỗi group, timer và executor có một chủ sở hữu vòng đời rõ ràng.
- [ ] Dịch vụ có trạng thái stopping và từ chối công việc mới sau khi bắt đầu dừng.
- [ ] Listener được đóng trước khi dọn child channel.
- [ ] Scheduled task được hủy khi channel hoặc chủ sở hữu kết thúc.
- [ ] Timer dùng chung được stop đúng một lần từ thread điều phối.
- [ ] Child channel được theo dõi và đóng có kiểm soát.
- [ ] Executor ngoài Netty được drain với timeout và có phương án khi task không kết thúc.
- [ ] **EventExecutorGroup** và **EventLoopGroup** được shutdown sau khi channel đã đóng.
- [ ] Mọi **ByteBuf** retain đều có release tương ứng trên cả đường lỗi.
- [ ] Native transport và TLS context được cleanup theo đúng ownership/API của chúng.
- [ ] Shutdown có log, metric và kiểm thử cho trường hợp timeout hoặc lỗi một phần.

Khi thiết kế vòng đời từ lúc tạo tài nguyên, việc dừng Netty trở thành một quy trình có thể dự đoán: ngừng nhận việc, kết thúc các công việc đang sở hữu, đóng channel, shutdown executor và giải phóng tài nguyên native. Điều này giúp tránh thread nền tồn tại ngoài ý muốn, buffer bị giữ và lỗi chỉ xuất hiện khi triển khai hoặc restart dịch vụ.
