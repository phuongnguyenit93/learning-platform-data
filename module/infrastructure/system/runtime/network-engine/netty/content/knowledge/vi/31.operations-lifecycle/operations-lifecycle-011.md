# Truyền tín hiệu dừng từ dịch vụ hoặc container tới ứng dụng

Một tiến trình Netty thường chạy bên trong một dịch vụ hệ điều hành hoặc container. Khi người vận hành triển khai phiên bản mới, xóa container hay dừng dịch vụ, nền tảng gửi tín hiệu yêu cầu tiến trình kết thúc. Ứng dụng cần nhận tín hiệu đó, ngừng nhận công việc mới, hoàn tất những yêu cầu đang xử lý trong một khoảng thời gian giới hạn, đóng các kết nối và giải phóng tài nguyên Netty.

Quá trình này được gọi là *graceful shutdown*. Nếu chỉ kết thúc JVM ngay khi nhận tín hiệu, các phản hồi đang ghi có thể bị mất, giao dịch có thể dở dang và những tài nguyên như `EventLoopGroup` hoặc kết nối tới dịch vụ khác có thể không được đóng đúng cách. Ngược lại, nếu chờ vô hạn một yêu cầu bị treo, container có thể bị buộc kết thúc và toàn bộ thời gian chờ trở nên vô ích.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, cần hiểu đầy đủ đường đi từ tín hiệu của hệ điều hành hoặc container tới vòng đời ứng dụng, sau đó phối hợp vòng đời đó với `Channel`, các kết nối đang hoạt động và `EventLoopGroup`.

## 1. Tín hiệu dừng đi vào tiến trình như thế nào?

Trên Linux, trình quản lý dịch vụ hoặc container runtime thường gửi `SIGTERM` tới tiến trình chính để yêu cầu tiến trình dừng. Khi người dùng nhấn Ctrl+C trong terminal, tiến trình thường nhận `SIGINT`. Với JVM, hai tín hiệu này khởi động quy trình shutdown của Java và làm các shutdown hook đã đăng ký được chạy.

Một shutdown hook là một thread được đăng ký bằng `Runtime.getRuntime().addShutdownHook(...)`. JVM bắt đầu chạy các hook khi quá trình kết thúc bình thường được khởi tạo, chẳng hạn do `SIGTERM`, `SIGINT` hoặc `System.exit(...)`. Các hook có thể chạy đồng thời; thứ tự giữa nhiều hook không được bảo đảm. Vì vậy, ứng dụng nên có một bộ điều phối shutdown duy nhất để kiểm soát thứ tự đóng tài nguyên.

`SIGKILL` có hành vi khác. Hệ điều hành kết thúc tiến trình ngay lập tức và JVM không có cơ hội chạy shutdown hook. Lỗi máy, việc bị hệ điều hành OOM killer kết thúc hoặc gọi `Runtime.halt(...)` cũng có thể khiến quy trình dọn dẹp không chạy. Do đó, shutdown hook giúp kết thúc có trật tự trong trường hợp bình thường; nó không thay thế cơ chế lưu trạng thái bền vững, xác nhận giao dịch hoặc xử lý lại công việc sau sự cố.

### Tín hiệu thường gặp

| Sự kiện | Ý nghĩa với ứng dụng | Có thể chạy shutdown hook? |
|---|---|---|
| `SIGTERM` | Nền tảng yêu cầu tiến trình kết thúc có trật tự | Có |
| `SIGINT` | Người dùng yêu cầu dừng, thường qua Ctrl+C | Có |
| `SIGKILL` | Hệ điều hành buộc kết thúc tiến trình | Không |
| Hết thời gian graceful termination của container | Runtime buộc kết thúc tiến trình còn chạy | Không, nếu bước cuối là `SIGKILL` |

### Vai trò của PID 1 trong container

Trong container, tín hiệu dừng thường được gửi tới tiến trình PID 1. Nếu Java là tiến trình chính, JVM nhận tín hiệu trực tiếp. Nếu một shell script hoặc shell form của lệnh khởi chạy đứng ở PID 1 và chạy Java như tiến trình con, shell có thể không chuyển tiếp tín hiệu như ứng dụng mong đợi. Khi đó container runtime đã gửi `SIGTERM`, nhưng JVM có thể không nhận được tín hiệu để chạy shutdown hook.

Ưu tiên dùng exec form trong Dockerfile:

~~~dockerfile
ENTRYPOINT ["java", "-jar", "app.jar"]
~~~

Nếu cần script khởi chạy, dùng `exec` để thay thế shell bằng JVM:

~~~sh
#!/bin/sh
exec java -jar app.jar
~~~

Khi container có nhiều tiến trình con cần quản lý, một init process nhỏ như `tini` có thể đảm nhiệm việc chuyển tiếp tín hiệu và thu gom tiến trình con. Dù dùng cách nào, cần xác minh PID 1 thực tế và kiểm tra rằng JVM nhận được `SIGTERM`.

### Thời hạn kết thúc của container

Các nền tảng điều phối container thường cấp một khoảng thời gian graceful termination. Trong thời gian đó ứng dụng được phép dừng có trật tự. Khi hết thời hạn, runtime có thể gửi `SIGKILL`. Với Kubernetes, `terminationGracePeriodSeconds` xác định thời gian cho quá trình kết thúc Pod; hook `preStop`, nếu được cấu hình, cũng tiêu thụ thời gian trong khoảng này. Ứng dụng phải hoàn tất drain và đóng tài nguyên trước khi thời hạn kết thúc.

Khi Pod bị xóa, trạng thái endpoint và readiness cũng được cập nhật để bộ cân bằng tải ngừng đưa lưu lượng mới tới Pod. Việc cập nhật này cần thời gian lan truyền. Ứng dụng vẫn nên chủ động chuyển readiness sang trạng thái không sẵn sàng ngay khi bắt đầu shutdown, thay vì giả định mọi bộ cân bằng tải sẽ ngừng gửi lưu lượng tức thì.

## 2. Mô hình vòng đời shutdown trong ứng dụng Netty

Một luồng shutdown dễ kiểm soát có thể mô hình hóa bằng bốn trạng thái:

~~~text
RUNNING -> DRAINING -> STOPPING -> TERMINATED
~~~

- **RUNNING:** nhận kết nối và xử lý yêu cầu bình thường.
- **DRAINING:** readiness chuyển sang không sẵn sàng; ứng dụng ngừng nhận công việc mới và chờ công việc đã nhận hoàn tất.
- **STOPPING:** đóng các channel còn lại, dừng executor và giải phóng tài nguyên.
- **TERMINATED:** các tài nguyên do ứng dụng quản lý đã được đóng hoặc đã hết thời hạn chờ.

Chuyển trạng thái phải có tính idempotent. Một ứng dụng có thể nhận yêu cầu dừng từ shutdown hook, framework lifecycle callback hoặc endpoint quản trị. Nếu các nguồn này cùng gọi một quy trình đóng tài nguyên, ứng dụng không được đóng cùng một nhóm tài nguyên nhiều lần theo các luồng độc lập. Dùng một bộ điều phối chung và một cờ trạng thái nguyên tử để chỉ khởi động quy trình một lần. Nếu nhiều caller cần chờ cùng kết quả, bộ điều phối nên chia sẻ một completion future cho tất cả caller.

Một trình tự phù hợp với máy chủ Netty gồm các bước sau:

1. Chuyển ứng dụng sang `DRAINING` và đánh dấu readiness là không sẵn sàng.
2. Dừng scheduler, producer hoặc consumer có thể tạo thêm công việc mới.
3. Đóng server listening channel để ngừng nhận kết nối TCP mới.
4. Từ chối yêu cầu mới trên các kết nối đã tồn tại, đồng thời chờ yêu cầu đang chạy hoàn tất trong giới hạn thời gian.
5. Đóng các child channel và các client channel do ứng dụng quản lý.
6. Gọi `shutdownGracefully(...)` cho các `EventLoopGroup` và chờ future kết thúc.
7. Đóng các executor, timer, pool và exporter còn lại theo thứ tự phụ thuộc của ứng dụng.

Các bước có thể được điều chỉnh theo kiến trúc cụ thể, nhưng phải giữ được nguyên tắc: ngừng tạo công việc mới, hoàn tất hoặc giới hạn công việc đang chạy, đóng channel, rồi mới dừng event loop phục vụ các channel đó.

## 3. Ngừng nhận công việc mới và drain yêu cầu đang chạy

Đóng listening channel chỉ ngăn kết nối mới tới server socket. Nó không tự động kết thúc mọi kết nối con đã được chấp nhận. Một kết nối HTTP keep-alive có thể tiếp tục gửi request; một kết nối HTTP/2 có thể mở thêm stream; một kết nối WebSocket hoặc giao thức riêng có thể tiếp tục trao đổi dữ liệu. Vì vậy, ứng dụng cần thêm một cơ chế admission control ở tầng xử lý yêu cầu.

Khi chuyển sang `DRAINING`, handler nên từ chối yêu cầu mới theo đúng giao thức. Với HTTP/1.1, ứng dụng có thể trả lỗi dịch vụ tạm thời và yêu cầu đóng kết nối sau phản hồi. Với HTTP/2, có thể gửi GOAWAY để báo peer không mở stream mới. Với WebSocket hoặc giao thức riêng, dùng thông điệp đóng hoặc trạng thái từ chối phù hợp. Những yêu cầu đã được nhận trước thời điểm chuyển trạng thái vẫn được phép hoàn tất trong thời hạn drain.

Để drain chính xác, cần đếm số yêu cầu đã được nhận nhưng chưa hoàn tất. Việc kiểm tra trạng thái và tăng bộ đếm phải là một thao tác nguyên tử về mặt logic. Nếu handler kiểm tra `accepting == true`, sau đó shutdown đổi trạng thái sang false, rồi handler mới tăng bộ đếm, luồng shutdown có thể nhìn thấy bộ đếm bằng không và đóng tài nguyên quá sớm. Một khóa ngắn bảo vệ cả bước kiểm tra lẫn tăng bộ đếm là cách đơn giản để tránh race condition.

Ví dụ về cổng nhận yêu cầu:

~~~java
final class RequestGate {
    private final Object monitor = new Object();
    private boolean accepting = true;
    private int inFlight;

    boolean tryEnter() {
        synchronized (monitor) {
            if (!accepting) {
                return false;
            }
            inFlight++;
            return true;
        }
    }

    void beginDrain() {
        synchronized (monitor) {
            accepting = false;
        }
    }

    void leave() {
        synchronized (monitor) {
            if (inFlight <= 0) {
                throw new IllegalStateException("Unbalanced request completion");
            }
            inFlight--;
            if (inFlight == 0) {
                monitor.notifyAll();
            }
        }
    }

    boolean awaitDrained(Duration timeout) throws InterruptedException {
        long deadline = System.nanoTime() + timeout.toNanos();
        synchronized (monitor) {
            while (inFlight > 0) {
                long remaining = deadline - System.nanoTime();
                if (remaining <= 0) {
                    return false;
                }
                TimeUnit.NANOSECONDS.timedWait(monitor, remaining);
            }
            return true;
        }
    }
}
~~~

Handler gọi `tryEnter()` trước khi bắt đầu xử lý. Nếu kết quả là false, handler trả phản hồi từ chối theo giao thức. Nếu kết quả là true, handler phải gọi `leave()` đúng một lần khi công việc kết thúc. Với xử lý bất đồng bộ, thời điểm hoàn tất nên bao gồm cả kết quả ghi phản hồi ra channel: gắn listener vào `ChannelFuture` trả về từ `writeAndFlush(...)` rồi giảm bộ đếm khi thao tác ghi hoàn thành. Mọi nhánh lỗi, timeout hoặc hủy request cũng phải giải phóng lượt đã nhận; nếu không, drain có thể chờ mãi tới timeout.

Không chờ drain bằng `Thread.sleep` lặp liên tục. Cơ chế monitor, condition hoặc future giúp thread điều phối được đánh thức khi bộ đếm thay đổi. Việc chờ này phải diễn ra trên shutdown thread hoặc lifecycle executor riêng, tuyệt đối không chặn Netty EventLoop.

## 4. Đóng channel và dừng EventLoopGroup

Netty phân biệt server channel và các child channel. Server channel đại diện cho socket lắng nghe; mỗi kết nối TCP được chấp nhận tạo ra một child channel. Gọi `serverChannel.close()` dừng nhận kết nối mới nhưng không đồng nghĩa mọi child channel đã đóng. Muốn theo dõi và đóng kết nối đang hoạt động, ứng dụng có thể quản lý chúng bằng `ChannelGroup`.

Ví dụ, thêm mỗi socket được chấp nhận vào một nhóm khi khởi tạo pipeline:

~~~java
private final ChannelGroup childChannels =
        new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Trong ChannelInitializer của server:
@Override
protected void initChannel(SocketChannel channel) {
    childChannels.add(channel);
    channel.pipeline().addLast(new ApplicationHandler(requestGate));
}
~~~

`ChannelGroup` cũng hữu ích để đóng các kết nối client đi ra nếu ứng dụng quản lý chúng trong một nhóm riêng. Khi drain hoàn tất hoặc hết thời hạn, gọi `childChannels.close()` và chờ `ChannelGroupFuture`. Các phản hồi đã xử lý nên được ghi xong trước khi đóng channel; nếu hết thời hạn, ứng dụng cần ghi nhận số yêu cầu bị buộc kết thúc để có thể điều tra.

Sau khi các channel đã được đóng, dừng những `EventLoopGroup` sở hữu chúng. `shutdownGracefully(quietPeriod, timeout, unit)` khởi tạo quá trình shutdown bất đồng bộ và trả về một future. Trong khoảng `quietPeriod`, Netty chờ không có task mới được đưa vào; nếu có task mới, thời gian yên lặng có thể được tính lại. `timeout` giới hạn thời gian shutdown. Hãy chọn các giá trị này theo ngân sách thời gian còn lại của container.

Ví dụ dưới đây minh họa thứ tự đóng tài nguyên trong một coordinator chạy trên thread riêng. Các trường `bossGroup`, `workerGroup`, `serverChannel`, `childChannels`, `requestGate` được khởi tạo trong server; phần khởi tạo pipeline được rút gọn để tập trung vào lifecycle:

~~~java
enum State {
    RUNNING, DRAINING, STOPPING, TERMINATED
}

private final AtomicReference<State> state =
        new AtomicReference<>(State.RUNNING);

void shutdown(Duration drainLimit) throws InterruptedException {
    if (!state.compareAndSet(State.RUNNING, State.DRAINING)) {
        return;
    }

    requestGate.beginDrain();
    try {
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close().syncUninterruptibly();
        }

        boolean drained = requestGate.awaitDrained(drainLimit);
        if (!drained) {
            log.warn("Drain deadline reached; closing remaining channels");
        }
    } finally {
        state.set(State.STOPPING);
        childChannels.close().awaitUninterruptibly();

        Future<?> bossStop =
                bossGroup.shutdownGracefully(1, 5, TimeUnit.SECONDS);
        Future<?> workerStop =
                workerGroup.shutdownGracefully(1, 5, TimeUnit.SECONDS);

        bossStop.syncUninterruptibly();
        workerStop.syncUninterruptibly();
        state.set(State.TERMINATED);
    }
}
~~~

Đoạn mã là khung điều phối; ứng dụng cần bổ sung cách ghi log, đóng client channel, dừng producer và xử lý lỗi phù hợp. `drainLimit`, quiet period và timeout của event loop phải được cấu hình theo ngân sách thực tế. `finally` bảo đảm các bước đóng channel và event loop vẫn được thực hiện nếu thread chờ drain bị interrupt. Cần gọi phương thức này từ shutdown hook hoặc lifecycle thread, không gọi từ một handler đang chạy trên EventLoop.

Không gọi `sync()`, `await()` hoặc chờ `CountDownLatch` trên EventLoop đang cần thực hiện các callback để hoàn tất thao tác đóng. Nếu EventLoop tự chờ một future mà chỉ chính EventLoop đó mới có thể hoàn tất, ứng dụng có thể deadlock hoặc gặp `BlockingOperationException`. Hãy để thread điều phối bên ngoài EventLoop chờ future.

## 5. Kết nối shutdown hook với lifecycle của ứng dụng

Với một ứng dụng Netty độc lập, có thể đăng ký shutdown hook sau khi tạo server:

~~~java
Runtime.getRuntime().addShutdownHook(new Thread(() -> {
    try {
        server.shutdown(Duration.ofSeconds(25));
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
    }
}, "netty-shutdown"));
~~~

Hook chỉ nên điều phối quy trình dừng đã được ứng dụng định nghĩa. Tránh đặt toàn bộ logic nghiệp vụ vào hook hoặc đăng ký nhiều hook độc lập cùng đóng một tài nguyên. Nếu ứng dụng dùng Spring Boot hoặc framework có lifecycle callback riêng, hãy tích hợp vào cơ chế dừng của framework và để shutdown hook của JVM là điểm kích hoạt cuối cùng theo vòng đời framework. Dù dùng cơ chế nào, logic dừng nên idempotent và có giới hạn thời gian.

Không gọi `System.exit(...)` bên trong shutdown hook để ép JVM thoát; JVM đang thực hiện shutdown và việc khởi động một lần shutdown khác có thể gây hành vi khó kiểm soát. Cũng không nên dựa vào thứ tự chạy giữa nhiều hook để bảo đảm một pool còn sống cho hook khác. Hãy đặt các bước cần thứ tự trong cùng một coordinator.

Với ứng dụng có nhiều tài nguyên, thứ tự đóng cần phản ánh quan hệ phụ thuộc. Ví dụ, dừng scheduler và producer trước để không tạo thêm công việc; chờ request và job đang chạy; đóng channel Netty; dừng executor xử lý nghiệp vụ; cuối cùng flush telemetry và đóng exporter trong thời gian giới hạn. Không đóng executor mà callback hoàn tất request còn cần dùng trước khi drain xong.

## 6. Ngân sách thời gian và hành vi khi hết hạn

Graceful shutdown chỉ có ích nếu thời gian chờ của ứng dụng nằm trong thời hạn mà nền tảng cấp. Có thể chia ngân sách tổng thành:

~~~text
Thời hạn container
  >= thời gian preStop (nếu có)
   + thời gian lan truyền readiness / ngừng định tuyến
   + thời gian drain request và job
   + thời gian đóng channel và EventLoopGroup
   + thời gian đóng tài nguyên còn lại
   + khoảng dự phòng
~~~

Các khoảng này có thể chồng lấp tùy nền tảng và kiến trúc, nhưng tổng thời gian thực tế vẫn phải nhỏ hơn termination grace period. Ví dụ, nếu container chỉ có 30 giây trước khi bị buộc kết thúc, không thể đặt drain timeout 30 giây rồi mới bắt đầu đóng event loop. Phải chừa thời gian cho đóng channel, shutdown group và các bước cuối cùng.

Khi hết drain timeout, ứng dụng nên chuyển sang pha đóng cưỡng bức có kiểm soát: ghi log số request còn lại, đóng channel liên quan, dừng event loop và để tiến trình kết thúc trước deadline của container. Không chờ vô hạn một backend hoặc một client không phản hồi. Nếu công việc cần bảo toàn qua lần khởi động sau, hãy dựa vào queue bền vững, acknowledgment, checkpoint hoặc cơ chế retry có tính idempotent; không dựa vào việc shutdown hook chắc chắn hoàn thành.

Trong Kubernetes, `preStop` chỉ nên dùng khi cần một hành động trước khi tiến trình nhận `SIGTERM`, chẳng hạn gọi endpoint quản trị để chuyển trạng thái drain. Thời gian thực thi hook này vẫn nằm trong termination grace period. Tránh thêm một khoảng sleep tùy tiện nếu readiness và quy trình drain của ứng dụng đã xử lý được việc ngừng nhận traffic.

Readiness và liveness cũng có mục đích khác nhau. Khi bắt đầu drain, readiness nên báo không sẵn sàng để ngừng nhận traffic mới. Liveness thường vẫn nên khỏe trong lúc ứng dụng đang hoàn tất công việc; làm liveness thất bại quá sớm có thể khiến nền tảng khởi động lại tiến trình giữa lúc drain. Nếu endpoint health dùng chung server listener, hãy tính tới việc đóng listener sẽ khiến endpoint đó không còn truy cập được.

## 7. Kiểm thử đường đi của tín hiệu dừng

Kiểm thử handler bằng `EmbeddedChannel` có thể xác minh logic từ chối request mới, xử lý response và đóng channel. Tuy nhiên, `EmbeddedChannel` không mô phỏng tín hiệu hệ điều hành, PID 1 hoặc hành vi của container runtime. Cần kết hợp kiểm thử đơn vị với một bài kiểm thử tích hợp chạy JVM trong container.

Các trường hợp nên kiểm tra:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Dừng khi không có request | Listener đóng, channel group rỗng và event loop kết thúc |
| Dừng khi request đang chạy | Request được phép hoàn tất trong drain deadline |
| Request mới đến trên keep-alive channel | Handler từ chối theo giao thức sau khi chuyển sang `DRAINING` |
| Nhiều request hoàn tất đồng thời | Bộ đếm in-flight về đúng 0, không âm và không bị kẹt |
| Backend phản hồi chậm | Drain kết thúc theo timeout và ghi nhận request còn lại |
| Gọi shutdown nhiều lần | Tài nguyên chỉ được điều phối đóng một lần |
| Gửi `SIGTERM` vào container | JVM nhận tín hiệu, chạy lifecycle coordinator và thoát trước grace period |
| Shell hoặc wrapper làm PID 1 | Xác minh tín hiệu được chuyển tiếp tới JVM |
| Hết grace period | Container bị kết thúc; ứng dụng không giả định hook vẫn có thể chạy |

Trong kiểm thử tích hợp, có thể chạy một request có thời gian xử lý xác định, gửi `SIGTERM` trong lúc request đó đang chạy, rồi quan sát log chuyển trạng thái. Xác minh server ngừng nhận kết nối mới, request đang chạy được hoàn tất nếu còn trong deadline, tiến trình thoát với trạng thái phù hợp và không còn thread Netty do ứng dụng sở hữu. Lặp lại với một request cố tình bị treo để kiểm tra timeout.

Nên ghi nhận các mốc `shutdown.started`, `readiness.disabled`, `listener.closed`, `drain.completed`, `channels.closed`, `eventloops.terminated` cùng thời lượng từng pha. Các số liệu như số request còn in-flight, số channel bị đóng khi hết hạn và tổng shutdown duration giúp phân biệt lỗi do tín hiệu không tới JVM, drain bị kẹt hay executor không kết thúc.

## 8. Những lỗi thường gặp

- **Java không nhận được tín hiệu:** kiểm tra PID 1, exec form của Dockerfile và cách shell script khởi chạy JVM.
- **Đóng listener nhưng request cũ vẫn tiếp tục:** đây là hành vi bình thường vì child channel đã được chấp nhận vẫn tồn tại; cần gate ở tầng request và quản lý child channel.
- **Đóng EventLoopGroup quá sớm:** callback ghi response hoặc thao tác đóng channel có thể chưa hoàn tất; hãy chờ drain và đóng channel trước.
- **Chờ future trên EventLoop:** có thể chặn chính thread cần hoàn tất future; chuyển việc chờ sang shutdown coordinator.
- **Bộ đếm in-flight không về 0:** kiểm tra mọi nhánh thành công, lỗi, timeout và hủy request có gọi `leave()` đúng một lần hay không.
- **Shutdown hook chờ vô hạn:** đặt deadline cho drain và từng pha đóng tài nguyên; deadline ứng dụng phải nằm trong grace period của nền tảng.
- **Nhiều hook đóng cùng tài nguyên:** gom logic vào một coordinator idempotent và chia sẻ trạng thái hoàn tất.
- **Dùng hook để lưu dữ liệu quan trọng duy nhất:** `SIGKILL` và sự cố tiến trình có thể bỏ qua hook; dữ liệu quan trọng cần được ghi bền vững trong lúc xử lý bình thường.

Khi triển khai Netty trong dịch vụ hoặc container, hãy kiểm tra toàn bộ chuỗi: nền tảng gửi tín hiệu tới đúng tiến trình, JVM kích hoạt lifecycle callback, ứng dụng chuyển readiness và admission gate, server ngừng nhận kết nối mới, request đang chạy được drain có giới hạn, channel được đóng và `EventLoopGroup` kết thúc trước deadline. Chuỗi này giúp tiến trình dừng có trật tự và làm cho việc triển khai, scale hoặc thay thế container ít gây gián đoạn kết nối hơn.
