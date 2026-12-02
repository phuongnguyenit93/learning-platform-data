# Quản lý vòng đời Netty trong Spring Boot

Netty cung cấp mô hình I/O bất đồng bộ dựa trên EventLoop, Channel và pipeline handler. Spring Boot cung cấp vòng đời ứng dụng, dependency injection, cấu hình, health indicator và cơ chế dừng ứng dụng. Khi ghép hai nền tảng, ứng dụng phải xác định rõ ai tạo, ai sử dụng và ai đóng từng tài nguyên Netty. Nếu không, ứng dụng có thể bind cổng thành công nhưng không giải phóng cổng khi tắt, giữ thread sau khi context đã đóng, tạo nhiều EventLoopGroup ngoài ý muốn hoặc tiếp tục nhận kết nối trong lúc các dependency đã ngừng hoạt động.

Bài học này xây dựng một cách tích hợp có thể vận hành lâu dài: Spring quản lý một thành phần lifecycle làm chủ Netty server; thành phần đó tạo và đóng EventLoopGroup, listener Channel và các kết nối con theo thứ tự. Cùng mô hình đó có thể mở rộng cho Netty client, nhiều listener, TLS, readiness và kiểm thử tích hợp.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa ApplicationContext, Spring bean lifecycle và vòng đời Channel/EventLoopGroup.
- Chọn đúng nơi khởi tạo Netty server hoặc client trong một ứng dụng Spring Boot.
- Quản lý bind, connect, lỗi khởi động và shutdown bất đồng bộ.
- Đóng listener, kết nối đang hoạt động, timer và EventLoopGroup theo đúng thứ tự.
- Tổ chức handler có dependency Spring mà vẫn tuân thủ thread-safety và reference counting.
- Phân biệt tài nguyên Netty do ứng dụng sở hữu với tài nguyên do WebFlux/Reactor Netty sở hữu.
- Viết kiểm thử cho cấu hình Spring, bind thật, đóng context và giải phóng cổng.
- Quan sát trạng thái hoạt động, lỗi và mức sử dụng tài nguyên trong môi trường triển khai.

Phạm vi ví dụ dùng Java 17 trở lên, Spring Boot 3.x và Netty 4.1.x. API cụ thể có thể khác giữa các phiên bản; hãy dùng phiên bản Netty được dependency management của Spring Boot hoặc BOM của dự án quản lý, trừ khi có lý do tương thích đã được kiểm chứng để ghi đè.

## 2. Ba vòng đời cần phân biệt

Một ứng dụng Netty tích hợp Spring thường có ít nhất ba lớp vòng đời:

1. **Vòng đời ứng dụng:** Spring tạo ApplicationContext, khởi tạo bean, chạy các thành phần lifecycle, phát sự kiện sẵn sàng và đóng context.
2. **Vòng đời hạ tầng Netty:** EventLoopGroup, Bootstrap, server listener, client connection pool, scheduler và executor.
3. **Vòng đời kết nối:** mỗi Channel, pipeline, handler có trạng thái riêng, tác vụ được lên lịch và dữ liệu ByteBuf đang được giữ.

Các lớp này có liên hệ nhưng không tự động đồng nhất. Đóng ApplicationContext không tự tìm thấy mọi EventLoopGroup được tạo bằng từ khóa new. Ngược lại, gọi shutdownGracefully trên một group không tự bảo đảm listener đã ngừng nhận kết nối hoặc request đang xử lý đã hoàn tất.

| Tài nguyên | Thời điểm tạo phù hợp | Ai sở hữu | Thời điểm đóng |
|---|---|---|---|
| ApplicationContext | Khi Spring Boot khởi động | Spring Boot | Khi ứng dụng dừng |
| EventLoopGroup | Khi Netty lifecycle bean bắt đầu | Một lifecycle manager hoặc bean factory được chỉ định | Sau khi Channel và tác vụ phụ thuộc đã dừng |
| Server listener Channel | Khi bind thành công | Server lifecycle manager | Đầu quy trình shutdown |
| Accepted child Channel | Khi client kết nối | Channel registry / ChannelGroup | Sau giai đoạn drain hoặc khi buộc phải đóng |
| Client Channel | Khi connect thành công | Client manager hoặc connection pool | Khi pool dừng hoặc kết nối hết hạn |
| ScheduledFuture | Khi đăng ký tác vụ định kỳ | Thành phần tạo tác vụ | Khi Channel hoặc ứng dụng dừng |
| ByteBuf | Khi decode, encode hoặc tạo payload | Handler đang nắm quyền sở hữu | Sau khi xử lý hoặc chuyển quyền sở hữu |
| Executor ngoài EventLoop | Khi cấu hình worker pool | Thành phần quản lý executor | Sau khi ngừng nhận công việc mới và xử lý phần còn lại |

Một quy tắc dễ kiểm tra là: **mỗi tài nguyên có một chủ sở hữu chịu trách nhiệm đóng nó**. Các bean khác có thể sử dụng tài nguyên qua constructor injection, nhưng không tự ý gọi shutdown hoặc close nếu không sở hữu nó.

## 3. Spring quản lý vòng đời như thế nào?

Spring tạo singleton bean trong giai đoạn refresh ApplicationContext. Sau khi các singleton cần thiết đã được khởi tạo, Spring gọi các bean triển khai Lifecycle và SmartLifecycle theo phase. Khi context đóng, Spring dừng các thành phần lifecycle theo thứ tự phase ngược lại, sau đó thực hiện các callback hủy bean.

Các callback thường gặp:

| Cơ chế | Dùng khi nào | Đặc điểm |
|---|---|---|
| @PostConstruct | Kiểm tra hoặc chuẩn bị trạng thái bean đơn giản | Không phù hợp để điều phối shutdown bất đồng bộ |
| @PreDestroy | Dọn dẹp tài nguyên đơn giản, đồng bộ | Không có callback completion để Spring chờ một chuỗi Netty bất đồng bộ |
| DisposableBean.destroy | Tương tự @PreDestroy, khi cần API Spring | Vẫn cần tránh block lâu hoặc đóng sai thứ tự |
| Bean destroyMethod | Khai báo phương thức hủy của bean | Hữu ích với tài nguyên có một phương thức đóng đơn giản |
| Lifecycle | Thành phần có start/stop | Phù hợp với thành phần có trạng thái chạy |
| SmartLifecycle | Thành phần cần phase, auto-start và callback stop bất đồng bộ | Thường là lựa chọn phù hợp cho Netty server/client |

Với Netty, việc đóng Channel và EventLoopGroup trả về các Future. SmartLifecycle có phương thức stop nhận callback để Spring biết khi nào quá trình dừng hoàn tất. Điều này cho phép manager bắt đầu chuỗi đóng tài nguyên, rồi gọi callback khi các bước cần thiết đã hoàn thành.

Không nên đặt toàn bộ quá trình bind server vào @PostConstruct. Cách đó khiến lỗi bind xảy ra trong giai đoạn khởi tạo bean, khó diễn đạt thứ tự phụ thuộc giữa nhiều thành phần lifecycle và không cung cấp cơ chế stop bất đồng bộ tương ứng. Cũng không nên tạo EventLoopGroup trong mỗi lần xử lý request hoặc mỗi lần client kết nối.

### 3.1. Phase và thứ tự khởi động

SmartLifecycle hỗ trợ getPhase. Khi khởi động, phase thấp chạy trước; khi dừng, phase cao chạy trước. Vì vậy, một listener cần các dịch vụ nền đã sẵn sàng có thể dùng phase cao hơn những dịch vụ đó. Khi dừng, listener sẽ được dừng trước các dependency có phase thấp hơn.

Không nên tùy tiện dùng Integer.MAX_VALUE cho mọi bean. Hãy chọn phase có chủ đích và ghi lại quan hệ cần thiết. Nếu một thành phần chỉ cần khởi động sau khi Spring đã phát ApplicationReadyEvent, hãy cân nhắc ApplicationListener hoặc ApplicationRunner; đừng dùng phase để mô phỏng một mốc sự kiện khác.

### 3.2. SmartLifecycle không thay thế readiness

SmartLifecycle.start thường chạy trong quá trình refresh context, trước ApplicationReadyEvent. Bind thành công chỉ cho biết socket đã mở; nó không chứng minh database, cache, cấu hình nghiệp vụ hay các dependency khác đã sẵn sàng.

Readiness là tín hiệu cho bộ điều phối hoặc load balancer biết ứng dụng có nên nhận traffic hay không. Với hệ thống nhiều thành phần, cần định nghĩa rõ lúc nào Netty listener được phép nhận request nghiệp vụ và lúc nào readiness chuyển sang ACCEPTING_TRAFFIC.

## 4. Chọn mô hình tích hợp

Có ba mô hình thường gặp.

### 4.1. Một manager sở hữu toàn bộ Netty server

Một bean triển khai SmartLifecycle tự tạo EventLoopGroup, cấu hình ServerBootstrap, bind listener, theo dõi child Channel và đóng tất cả khi Spring dừng.

Ưu điểm:

- Ranh giới sở hữu rõ ràng.
- Dễ bảo đảm thứ tự đóng listener, child Channel và EventLoopGroup.
- Lỗi bind có thể làm quá trình khởi động thất bại rõ ràng.
- Dễ kiểm thử bằng cách tạo và đóng ApplicationContext.

Đây là mô hình mặc định tốt cho một server Netty độc lập trong ứng dụng Spring Boot.

### 4.2. EventLoopGroup là bean riêng

Một hoặc nhiều bean EventLoopGroup được tạo trong @Configuration. Server manager nhận group qua constructor injection và chỉ đóng listener cùng kết nối; bean group chịu trách nhiệm shutdown.

Mô hình này hữu ích khi nhiều listener hoặc client thực sự cần dùng chung một group. Tuy nhiên, phải xác định rõ:

- Bean nào là chủ sở hữu group.
- Tất cả listener/client dùng group phải dừng trước khi group shutdown.
- Không có bean nào khác gọi shutdownGracefully.
- Spring biết quan hệ phụ thuộc để hủy các bean sử dụng group trước bean group.

Nếu thứ tự phụ thuộc không được thể hiện trong bean graph, chỉ dựa vào thứ tự khai báo @Bean là không đủ.

### 4.3. Dùng tài nguyên do framework khác quản lý

Spring WebFlux thường chạy trên Reactor Netty. Nếu ứng dụng chỉ xây dựng HTTP API bằng WebFlux, hãy để Spring Boot và Reactor quản lý tài nguyên server của chúng. Không tự tạo một bộ EventLoopGroup khác chỉ để thay thế cơ chế nội bộ khi chưa có nhu cầu.

Nếu ứng dụng cần một giao thức TCP riêng bên cạnh WebFlux, hãy coi Netty server riêng là một hệ thống tài nguyên riêng. Chỉ chia sẻ event loop khi API và mô hình sở hữu của framework cho phép, và bạn đã xác minh điều đó trên phiên bản đang dùng. Không đóng tài nguyên global hoặc shared resource mà ứng dụng không sở hữu.

## 5. Cấu hình và dependency

Dùng dependency management của Spring Boot để tránh vô tình trộn các phiên bản Netty không tương thích. Nếu ứng dụng dùng Netty trực tiếp, khai báo đúng artifact cần thiết. Ví dụ Maven dưới đây minh họa dependency; phiên bản được BOM của dự án quản lý.

~~~xml
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-transport</artifactId>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-codec</artifactId>
</dependency>
<dependency>
    <groupId>io.netty</groupId>
    <artifactId>netty-handler</artifactId>
</dependency>
~~~

Không thêm một phiên bản Netty riêng vào từng dependency nếu dự án đã import Spring Boot dependency BOM. Nếu cần nâng Netty vì bản vá bảo mật hoặc yêu cầu tính năng, hãy dùng cơ chế override tập trung và chạy bộ kiểm thử tương thích của ứng dụng.

### 5.1. Đưa cấu hình ra ngoài mã nguồn

Cổng, địa chỉ bind, số thread và thời gian shutdown nên là cấu hình bên ngoài. Ví dụ:

~~~yaml
app:
  netty:
    host: 0.0.0.0
    port: 9000
    boss-threads: 1
    worker-threads: 0
    quiet-period: 2s
    shutdown-timeout: 10s

spring:
  lifecycle:
    timeout-per-shutdown-phase: 20s
~~~

Trong ví dụ này, worker-threads bằng 0 yêu cầu Netty chọn số thread mặc định theo cấu hình runtime. Đây là điểm khởi đầu, không phải giá trị tối ưu cho mọi workload. Hãy đo tải CPU, số Channel, mức chờ I/O và thời gian xử lý handler trước khi thay đổi.

spring.lifecycle.timeout-per-shutdown-phase giới hạn thời gian Spring chờ một phase shutdown. Giá trị này cần lớn hơn hoặc tương thích với ngân sách dừng của các thành phần trong phase. Nó không tự làm cho một quy trình shutdown bị treo trở nên an toàn; manager vẫn phải có giới hạn thời gian và xử lý lỗi.

### 5.2. Bind địa chỉ rõ ràng

Bind vào 0.0.0.0 khi server cần lắng nghe trên các interface IPv4. Bind vào loopback khi chỉ cho phép truy cập nội bộ máy. Với môi trường có nhiều network interface hoặc IPv6, hãy cấu hình địa chỉ cụ thể và kiểm thử trong container/VM thật.

Không mặc định bind vào địa chỉ do DNS phân giải nếu ứng dụng cần ổn định theo interface. Không dùng cổng production cố định trong kiểm thử; dùng cổng 0 rồi đọc cổng thực từ server Channel.

## 6. Tạo cấu hình Spring cho Netty

Có thể ánh xạ cấu hình YAML thành một record:

~~~java
@ConfigurationProperties(prefix = "app.netty")
public record NettyServerProperties(
        String host,
        int port,
        int bossThreads,
        int workerThreads,
        Duration quietPeriod,
        Duration shutdownTimeout) {
}
~~~

Đăng ký record bằng @ConfigurationPropertiesScan trên lớp ứng dụng hoặc @EnableConfigurationProperties(NettyServerProperties.class) trong cấu hình Netty.

Ví dụ cấu hình:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(NettyServerProperties.class)
public class NettyConfiguration {
}
~~~

Không đọc System.getenv hoặc application.yml thủ công trong handler. Spring đã cung cấp cơ chế binding, validation và profile. Có thể bổ sung Jakarta Bean Validation để từ chối cổng ngoài khoảng hợp lệ, số thread âm hoặc timeout không hợp lệ trước khi tạo tài nguyên.

Ví dụ các bất biến cần kiểm tra:

- Port nằm trong khoảng 0 đến 65535; production thường dùng cổng cố định, test có thể dùng 0.
- Boss thread lớn hơn hoặc bằng 1.
- Worker thread không âm; 0 mang nghĩa dùng mặc định Netty trong cấu hình ví dụ.
- Quiet period không âm và nhỏ hơn hoặc bằng shutdown timeout.
- Host không rỗng.

## 7. Xây dựng Netty server lifecycle manager

Manager dưới đây minh họa một server TCP có một chủ sở hữu cho EventLoopGroup, listener và child Channel. Ví dụ dùng length-prefixed frame decoder để minh họa pipeline; giao thức thực tế cần decoder/encoder đúng với wire format của hệ thống.

### 7.1. Factory tạo handler theo kết nối

~~~java
@FunctionalInterface
public interface RequestHandlerFactory {
    ChannelHandler create();
}
~~~

Factory cho phép mỗi kết nối có handler riêng nếu handler giữ trạng thái theo Channel. Nếu handler hoàn toàn stateless và thread-safe, factory có thể trả về một instance dùng chung được đánh dấu @ChannelHandler.Sharable.

Không tạo một handler stateful singleton rồi thêm instance đó vào nhiều pipeline. Netty sẽ từ chối một số trường hợp handler không sharable được thêm vào nhiều pipeline; ngay cả khi có thể chia sẻ, trạng thái mutable dùng chung vẫn có thể gây lỗi dữ liệu giữa các kết nối.

### 7.2. Lifecycle manager

~~~java
@Component
public final class NettyServerLifecycle implements SmartLifecycle {

    private static final Logger log =
            LoggerFactory.getLogger(NettyServerLifecycle.class);

    private final NettyServerProperties properties;
    private final RequestHandlerFactory handlerFactory;

    private final ChannelGroup childChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE, true);

    private final AtomicBoolean running = new AtomicBoolean();

    private volatile EventLoopGroup bossGroup;
    private volatile EventLoopGroup workerGroup;
    private volatile Channel serverChannel;

    public NettyServerLifecycle(
            NettyServerProperties properties,
            RequestHandlerFactory handlerFactory) {
        this.properties = properties;
        this.handlerFactory = handlerFactory;
    }

    @Override
    public synchronized void start() {
        if (running.get()) {
            return;
        }

        ChannelFuture bindFuture = null;

        try {
            EventLoopGroup boss = new NioEventLoopGroup(properties.bossThreads());
            bossGroup = boss;

            EventLoopGroup workers = new NioEventLoopGroup(properties.workerThreads());
            workerGroup = workers;

            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(boss, workers)
                    .channel(NioServerSocketChannel.class)
                    .option(ChannelOption.SO_BACKLOG, 256)
                    .childOption(ChannelOption.TCP_NODELAY, true)
                    .childOption(ChannelOption.SO_KEEPALIVE, true)
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            childChannels.add(channel);

                            channel.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            1_048_576, 0, 4, 0, 4));

                            channel.pipeline().addLast(
                                    "requestHandler",
                                    handlerFactory.create());
                        }
                    });

            InetSocketAddress address =
                    new InetSocketAddress(properties.host(), properties.port());

            bindFuture = bootstrap.bind(address);
            bindFuture.sync();

            serverChannel = bindFuture.channel();
            running.set(true);

            log.info("Netty server bound to {}",
                    serverChannel.localAddress());

        } catch (InterruptedException e) {
            if (bindFuture != null) {
                bindFuture.channel().close().syncUninterruptibly();
            }
            Thread.currentThread().interrupt();
            shutdownGroupsAfterFailedStart();
            throw new IllegalStateException(
                    "Interrupted while binding Netty server", e);

        } catch (RuntimeException e) {
            if (bindFuture != null) {
                bindFuture.channel().close().syncUninterruptibly();
            }
            shutdownGroupsAfterFailedStart();
            throw e;
        }
    }

    @Override
    public void stop() {
        closeResourcesAsync().join();
        running.set(false);
    }

    @Override
    public void stop(Runnable callback) {
        closeResourcesAsync().whenComplete((ignored, error) -> {
            running.set(false);

            if (error != null) {
                log.error("Error while stopping Netty server", error);
            }

            callback.run();
        });
    }

    private CompletableFuture<Void> closeResourcesAsync() {
        Channel listener = serverChannel;

        CompletableFuture<Void> listenerClosed =
                listener == null
                        ? CompletableFuture.completedFuture(null)
                        : toCompletableFuture(listener.close());

        return listenerClosed
                .handle((ignored, error) -> null)
                .thenCompose(ignored ->
                        toCompletableFuture(childChannels.close())
                                .handle((value, error) -> null))
                .thenCompose(ignored -> shutdownGroupsAsync());
    }

    private CompletableFuture<Void> shutdownGroupsAsync() {
        List<CompletableFuture<Void>> shutdowns = new ArrayList<>();

        EventLoopGroup workers = workerGroup;
        EventLoopGroup boss = bossGroup;

        if (workers != null) {
            shutdowns.add(toCompletableFuture(
                    workers.shutdownGracefully(
                            properties.quietPeriod().toMillis(),
                            properties.shutdownTimeout().toMillis(),
                            TimeUnit.MILLISECONDS)));
        }

        if (boss != null) {
            shutdowns.add(toCompletableFuture(
                    boss.shutdownGracefully(
                            properties.quietPeriod().toMillis(),
                            properties.shutdownTimeout().toMillis(),
                            TimeUnit.MILLISECONDS)));
        }

        return CompletableFuture.allOf(
                shutdowns.toArray(new CompletableFuture[0]));
    }

    private void shutdownGroupsAfterFailedStart() {
        shutdownGroupsAsync().join();
        running.set(false);
    }

    private static CompletableFuture<Void> toCompletableFuture(
            io.netty.util.concurrent.Future<?> nettyFuture) {

        CompletableFuture<Void> result = new CompletableFuture<>();

        nettyFuture.addListener(future -> {
            if (future.isSuccess()) {
                result.complete(null);
            } else {
                result.completeExceptionally(future.cause());
            }
        });

        return result;
    }

    @Override
    public boolean isRunning() {
        return running.get();
    }

    @Override
    public boolean isAutoStartup() {
        return true;
    }

    @Override
    public int getPhase() {
        return 100;
    }
}
~~~

Đây là khung tích hợp minh họa; dự án cần bổ sung import, logging convention, validation và chính sách xử lý lỗi theo chuẩn nội bộ. Một số quyết định quan trọng trong ví dụ:

- EventLoopGroup được tạo trong start và chỉ manager này shutdown chúng.
- bind được chờ hoàn tất trên thread khởi động của Spring, không phải EventLoop. Điều này khiến lỗi chiếm cổng xuất hiện ngay trong quá trình khởi động.
- Listener được đóng trước child Channel để ngừng nhận kết nối mới.
- Child Channel được đóng trước EventLoopGroup vì chúng phụ thuộc vào group để xử lý I/O và callback.
- stop(Runnable) chỉ gọi callback sau khi chuỗi đóng tài nguyên hoàn tất.
- Lỗi đóng listener/child được xử lý để quy trình vẫn tiếp tục shutdown group; trong production nên ghi nhận chi tiết từng lỗi thay vì bỏ qua hoàn toàn.
- stop() đồng bộ chờ kết thúc, vì vậy chỉ gọi nó từ lifecycle thread thông thường. Không gọi stop() từ EventLoop của chính server.

Nếu cần manager có thể restart trong cùng ApplicationContext, hãy thiết kế rõ trạng thái NEW/STARTING/RUNNING/STOPPING/STOPPED và tạo lại group sau mỗi lần stop. Ví dụ trên nhắm đến một lần start/stop theo vòng đời một Spring ApplicationContext.

### 7.3. Vì sao cần ChannelGroup?

Server listener là Channel đại diện cho socket accept. Mỗi client được chấp nhận tạo một child Channel riêng. Đóng listener chỉ ngừng nhận kết nối mới; nó không tự đóng các kết nối đã được chấp nhận.

ChannelGroup giúp theo dõi tập child Channel và thực hiện thao tác hàng loạt. DefaultChannelGroup tự loại Channel đã đóng khỏi group. Có thể dùng group tương tự để theo dõi client connection, nhưng nên tách group theo vai trò nếu chính sách đóng khác nhau.

Tham số stayClosed được bật trong ví dụ để Channel được thêm vào group sau khi shutdown đã bắt đầu cũng bị đóng ngay. Điều này bảo vệ trường hợp một kết nối đã được accept đúng lúc listener đang dừng và ChannelInitializer hoàn tất muộn hơn thao tác close group.

GlobalEventExecutor.INSTANCE trong ví dụ là executor dùng chung của Netty để quản lý thao tác ChannelGroup. Ứng dụng không sở hữu executor global này và không được tự ý shutdown nó. Nếu dự án truyền executor riêng vào ChannelGroup, executor đó phải có chủ sở hữu và vòng đời riêng.

## 8. Bind và lỗi khởi động

Bind là một thao tác bất đồng bộ. Trong start của SmartLifecycle, chờ bind hoàn tất có ích vì:

- Spring chỉ xem quá trình start thành công khi listener đã bind.
- Port conflict được báo sớm.
- Readiness không thể bị đánh dấu thành công khi server chưa lắng nghe.
- Có thể log địa chỉ thực tế mà hệ điều hành cấp.

Không nên gọi sync hoặc await từ một handler đang chạy trên EventLoop. Một EventLoop không thể vừa chờ Future cần chính EventLoop đó xử lý vừa tiếp tục xử lý I/O; đây là nguyên nhân phổ biến của deadlock hoặc cảnh báo blocking operation.

Khi bind thất bại:

1. Ghi log địa chỉ và nguyên nhân gốc.
2. Shutdown mọi EventLoopGroup đã tạo.
3. Không đánh dấu manager là running.
4. Ném lỗi khởi động để Spring không tiếp tục coi ứng dụng là đã khởi tạo thành công.
5. Để hệ thống giám sát nhận trạng thái process thất bại và áp dụng chính sách restart phù hợp.

Không nên bắt lỗi bind rồi chỉ log warning và để Spring Boot tiếp tục phục vụ HTTP API trong khi một giao thức bắt buộc khác đã chết. Nếu Netty listener là thành phần tùy chọn, hãy biểu diễn rõ trạng thái degraded và readiness phù hợp.

## 9. Quản lý pipeline và handler Spring

Pipeline được tạo cho mỗi Channel. Các handler trong pipeline có thể là singleton Spring bean, prototype bean hoặc đối tượng do factory tạo ra. Chọn scope dựa trên trạng thái mà handler giữ.

| Loại handler | Cách đăng ký phù hợp | Điều kiện |
|---|---|---|
| Handler stateless, thread-safe | Có thể dùng singleton và @Sharable | Không giữ state theo Channel; mọi dependency cũng thread-safe |
| Handler có state theo kết nối | Tạo instance riêng cho mỗi Channel | Không chia sẻ mutable state giữa các Channel |
| Handler cần dependency Spring | Dùng factory/ObjectProvider hoặc constructor của manager | Xác định rõ scope và ai tạo instance |
| Handler có timer hoặc buffer riêng | Instance theo Channel, cleanup trong channelInactive/handlerRemoved | Hủy timer và release buffer khi kết nối kết thúc |

Ví dụ dùng ObjectProvider để tạo handler prototype:

~~~java
@Component
public final class SpringRequestHandlerFactory
        implements RequestHandlerFactory {

    private final ObjectProvider<RequestHandler> provider;

    public SpringRequestHandlerFactory(
            ObjectProvider<RequestHandler> provider) {
        this.provider = provider;
    }

    @Override
    public ChannelHandler create() {
        return provider.getObject();
    }
}
~~~

Bean RequestHandler có thể được khai báo prototype nếu nó giữ state theo Channel:

~~~java
@Component
@Scope(ConfigurableBeanFactory.SCOPE_PROTOTYPE)
public class RequestHandler extends SimpleChannelInboundHandler<ByteBuf> {

    private final RequestService requestService;

    public RequestHandler(RequestService requestService) {
        this.requestService = requestService;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context,
            ByteBuf message) {
        // Decode nhanh, xác thực kích thước và chuyển yêu cầu hợp lệ
        // sang lớp xử lý nghiệp vụ phù hợp.
    }
}
~~~

Không giữ một ByteBuf inbound trong field rồi sử dụng sau khi channelRead0 kết thúc nếu chưa retain hoặc sao chép dữ liệu theo đúng quy tắc ownership. SimpleChannelInboundHandler mặc định tự release message sau khi callback kết thúc.

## 10. Client Netty cũng cần lifecycle manager

Client Netty có EventLoopGroup, Bootstrap, Channel đang kết nối, reconnect task và có thể có connection pool. Không tạo một NioEventLoopGroup cho mỗi request outbound. Thông thường một client manager sở hữu một group dùng chung cho nhiều Channel.

Quy trình khởi động client thường gồm:

1. Tạo EventLoopGroup.
2. Cấu hình Bootstrap, channel type, option và pipeline.
3. Kết nối đến endpoint cần thiết hoặc chờ nhu cầu kết nối đầu tiên.
4. Đưa Channel thành công vào registry/ChannelGroup.
5. Cập nhật trạng thái kết nối và readiness của dependency nếu giao thức yêu cầu.

Quy trình dừng:

1. Ngừng nhận yêu cầu kết nối mới.
2. Hủy reconnect task và scheduled task.
3. Đóng các Channel hiện tại.
4. Xử lý hoặc fail các request đang chờ.
5. Shutdown EventLoopGroup.
6. Hoàn tất callback của SmartLifecycle.

Mẫu kết nối bất đồng bộ:

~~~java
public CompletableFuture<Channel> connect(
        Bootstrap bootstrap,
        SocketAddress address) {

    CompletableFuture<Channel> result = new CompletableFuture<>();

    bootstrap.connect(address).addListener(future -> {
        if (future.isSuccess()) {
            Channel channel = ((ChannelFuture) future).channel();
            connections.add(channel);
            result.complete(channel);
        } else {
            result.completeExceptionally(future.cause());
        }
    });

    return result;
}
~~~

Trong client manager thật, cần đồng bộ thao tác connect với trạng thái shutdown. Nếu stop bắt đầu trong lúc connect đang diễn ra, Channel vừa connect thành công phải được đóng hoặc bị từ chối đưa vào registry. Không để kết nối hoàn thành muộn sau khi group đã bắt đầu shutdown.

### 10.1. Reconnect có giới hạn

Reconnect nên có exponential backoff, jitter, giới hạn số lần hoặc giới hạn theo thời gian, và khả năng hủy. Dùng EventLoop.schedule hoặc scheduler được quản lý để lên lịch; không dùng Thread.sleep trong handler.

Một reconnect loop cần kiểm tra:

- Ứng dụng còn ở trạng thái RUNNING.
- Endpoint chưa bị vô hiệu hóa bởi cấu hình.
- Không có kết nối khác vừa thành công.
- Backoff chưa vượt giới hạn.
- ScheduledFuture cũ đã được hủy khi có kết nối thành công hoặc manager dừng.

Nếu dùng scheduler riêng, scheduler đó cũng là tài nguyên cần shutdown. Nếu dùng EventLoop để schedule, hãy hủy các task trước khi group shutdown.

## 11. Shutdown có trật tự

Shutdown là phần dễ bị bỏ sót nhất. Một quy trình thực tế thường có các bước:

| Bước | Hành động | Mục tiêu |
|---|---|---|
| 1 | Chuyển readiness sang REFUSING_TRAFFIC | Load balancer ngừng gửi traffic mới |
| 2 | Ngừng nhận request nghiệp vụ mới | Tránh tạo thêm công việc trong lúc drain |
| 3 | Đóng server listener | Ngừng accept kết nối TCP mới |
| 4 | Drain request đang xử lý trong thời hạn cho phép | Hoàn tất response có thể hoàn tất an toàn |
| 5 | Đóng child Channel còn lại | Giải phóng kết nối còn mở |
| 6 | Hủy timer, reconnect và task định kỳ | Ngăn task mới xuất hiện trong lúc shutdown |
| 7 | Shutdown executor phụ trợ | Thu hồi worker thread |
| 8 | shutdownGracefully EventLoopGroup | Dừng các event loop sau khi Channel đã được đóng |
| 9 | Hoàn tất SmartLifecycle callback | Cho Spring biết phase đã dừng |

Ví dụ lifecycle manager ở phần trước chọn cách đóng child Channel ngay sau listener. Đây là chính sách dừng nhanh, phù hợp với protocol không có cơ chế drain ở tầng ứng dụng hoặc khi thời gian shutdown rất ngắn. Với hệ thống xử lý giao dịch, cần thêm một lớp drain trước khi đóng child Channel.

### 11.1. Drain request đang xử lý

Đóng listener không làm request đang chạy tự hoàn tất. Để drain, ứng dụng cần theo dõi số request đang hoạt động hoặc trạng thái công việc theo Channel.

Một thiết kế đơn giản:

- Khi request hợp lệ bắt đầu xử lý, tăng bộ đếm in-flight.
- Khi response đã được ghi hoặc request kết thúc, giảm bộ đếm.
- Khi shutdown bắt đầu, từ chối request mới.
- Chờ bộ đếm về 0 hoặc hết deadline.
- Sau deadline, hủy công việc còn lại theo chính sách của giao thức.
- Đóng Channel và shutdown group.

Bộ đếm phải xử lý đúng mọi nhánh lỗi, timeout và cancel; nếu một nhánh không giảm bộ đếm, shutdown sẽ chờ mãi. Có thể dùng request tracker theo Channel hoặc toàn server tùy semantics.

Không dùng Thread.sleep để chờ drain. Dùng CompletableFuture, condition/asynchronous signal hoặc scheduler có deadline. Không chờ drain trên EventLoop. Nếu nghiệp vụ cần transaction rollback hoặc idempotency khi bị ngắt, hãy định nghĩa rõ hành vi đó trong service layer.

### 11.2. Quiet period và timeout

shutdownGracefully có quiet period và timeout. Quiet period cho phép các task đã được gửi tiếp tục hoàn tất khi không còn task mới. Timeout giới hạn thời gian chờ trước khi Netty buộc kết thúc quá trình shutdown.

Hai giá trị này không thay thế drain ở tầng ứng dụng. Nếu handler liên tục lên lịch task mới, quiet period có thể bị kéo dài. Vì vậy, hãy ngừng nguồn tạo task và hủy scheduled task trước khi shutdown group.

Ngân sách shutdown cần được chia giữa:

- Thời gian ngừng nhận traffic và drain.
- Thời gian đóng Channel.
- Thời gian shutdown EventLoopGroup.
- Thời gian các bean khác cần để dừng.
- Thời gian orchestrator cho phép process thoát.

Ví dụ Kubernetes có thể gửi SIGTERM rồi chờ terminationGracePeriodSeconds. Tổng thời gian Spring cần để đóng các phase phải nằm trong ngân sách đó, có khoảng dự phòng cho log flush và process exit.

### 11.3. Tránh shutdown hai lần

Không để lifecycle manager và bean destroyMethod cùng shutdown một EventLoopGroup mà cả hai đều nghĩ mình là chủ sở hữu. Chọn một nơi đóng group.

Các thao tác close/shutdown của Netty thường có tính idempotent ở mức API nhất định, nhưng dựa vào điều đó để che giấu ownership không rõ ràng sẽ làm khó việc chẩn đoán race condition. Ghi rõ ownership trong constructor, tên bean và tài liệu vận hành.

## 12. Readiness, liveness và trạng thái server

Ba khái niệm này trả lời ba câu hỏi khác nhau:

- **Liveness:** process còn sống và có khả năng tiếp tục chạy không?
- **Readiness:** instance có thể nhận traffic mới không?
- **Netty listener state:** socket đã bind và đang lắng nghe không?

Một listener có thể bind thành công nhưng ứng dụng chưa readiness vì database chưa sẵn sàng. Ngược lại, HTTP health endpoint có thể vẫn trả lời trong khi custom Netty listener đã dừng. Vì vậy, không dùng một tín hiệu duy nhất để đại diện cho mọi thành phần.

Một số nguyên tắc:

- Liveness không nên thất bại chỉ vì một dependency tạm thời mất kết nối nếu restart process không giúp khắc phục.
- Readiness nên phản ánh các dependency thật sự cần cho request.
- Health indicator của Netty cần kiểm tra trạng thái manager và listener, không chỉ kiểm tra bean tồn tại.
- Khi shutdown bắt đầu, chuyển readiness sang REFUSING_TRAFFIC trước khi drain.
- Chỉ chuyển sang ACCEPTING_TRAFFIC sau khi các dependency bắt buộc và listener đều sẵn sàng.

Spring Boot có ApplicationAvailability và AvailabilityChangeEvent để quản lý trạng thái readiness/liveness. Có thể phát sự kiện trong lifecycle manager hoặc một coordinator cấp ứng dụng. Tránh để nhiều bean tự phát các trạng thái mâu thuẫn mà không có một nguồn quyết định.

Đối với server TCP riêng, load balancer hoặc orchestrator cần một health probe phù hợp. Nếu probe chỉ kiểm tra HTTP management endpoint, nó chưa chứng minh TCP listener đang hoạt động.

## 13. EventLoop và thread của Spring

EventLoop thường phục vụ nhiều Channel. Handler chạy trên EventLoop phải kết thúc nhanh và không chặn.

Không thực hiện các thao tác sau trực tiếp trong handler:

- Gọi JDBC hoặc truy cập filesystem đồng bộ.
- Gọi HTTP client blocking.
- Dùng Future.get, sync, await hoặc CompletableFuture.join khi kết quả phụ thuộc vào cùng EventLoop.
- Thread.sleep.
- Chờ semaphore hoặc lock có thể bị giữ bởi thread khác.
- Serialize payload lớn hoặc thực hiện CPU-intensive work không có giới hạn.

Nếu cần xử lý blocking, chuyển sang executor có giới hạn. Executor cần giới hạn cả số thread và hàng đợi; nếu hàng đợi không giới hạn, overload sẽ biến thành tăng bộ nhớ và latency.

Ví dụ mô hình:

~~~java
public final class RequestHandler extends SimpleChannelInboundHandler<ByteBuf> {

    private final ExecutorService businessExecutor;

    public RequestHandler(ExecutorService businessExecutor) {
        this.businessExecutor = businessExecutor;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext context,
            ByteBuf message) {

        byte[] requestBytes = new byte[message.readableBytes()];
        message.readBytes(requestBytes);

        businessExecutor.execute(() -> {
            byte[] responseBytes = processBlockingRequest(requestBytes);

            context.executor().execute(() -> {
                if (context.channel().isActive()) {
                    context.writeAndFlush(
                            Unpooled.wrappedBuffer(responseBytes));
                }
            });
        });
    }
}
~~~

Ví dụ này sao chép payload sang byte array trước khi trả khỏi channelRead0 vì SimpleChannelInboundHandler sẽ release ByteBuf sau callback. Nếu muốn chuyển ByteBuf sang executor khác, phải retain đúng cách và release ở mọi nhánh kết thúc. Sao chép cũng có chi phí bộ nhớ; hãy đặt giới hạn kích thước frame và concurrency.

Executor phải có chính sách từ chối công việc. Khi queue đầy, handler cần phản hồi overload, pause đọc hoặc đóng kết nối theo protocol. Không âm thầm tạo thread mới không giới hạn.

## 14. ByteBuf và tài nguyên theo kết nối

Vòng đời ByteBuf độc lập với Spring bean lifecycle. Một manager có thể shutdown đúng nhưng vẫn có memory leak nếu handler giữ buffer sau khi Channel đóng.

Các quy tắc cần duy trì:

- ByteBuf có reference count; nơi nhận phải biết mình đang mượn hay sở hữu.
- SimpleChannelInboundHandler thường tự release message sau callback.
- ChannelInboundHandlerAdapter không tự động release mọi message; handler cần forward hoặc release theo ownership.
- Nếu chuyển message sang executor khác, retain trước khi chuyển và release sau khi xử lý.
- Khi ghi outbound, xác định API nào chuyển quyền sở hữu buffer cho pipeline.
- Dọn buffer tích lũy trong channelInactive, handlerRemoved và exceptionCaught.
- Không lưu ByteBuf trong cache hoặc singleton Spring bean mà không có chính sách retain/release rõ ràng.

Ví dụ chuyển buffer qua executor:

~~~java
@Override
public void channelRead(
        ChannelHandlerContext context,
        Object message) {

    ByteBuf retained = ((ByteBuf) message).retain();
    // Handler tiêu thụ quyền sở hữu ban đầu; task nền giữ phần reference đã retain.
    ReferenceCountUtil.release(message);

    try {
        businessExecutor.execute(() -> {
            try {
                process(retained);
            } finally {
                retained.release();
            }
        });
    } catch (RejectedExecutionException rejected) {
        retained.release();
        context.close();
    }
}
~~~

Đoạn code này minh họa ownership khi chuyển task. Trong pipeline thực tế, cần quyết định có forward message đến handler tiếp theo hay tiêu thụ nó tại đây; không được vừa forward vừa release cùng một quyền sở hữu. Nếu executor từ chối task, buffer vẫn phải được release.

Có thể bật ResourceLeakDetector ở mức phù hợp trong test hoặc môi trường debug. Mức PARANOID có chi phí cao; không nên bật tùy tiện trong production có tải lớn. Log leak là bằng chứng cần điều tra, không phải cơ chế dọn dẹp thay thế.

## 15. TLS và vòng đời chứng thư

Nếu Netty server dùng TLS, SslContext thường được xây dựng từ certificate/key hoặc trust material. Cần xác định ai tạo SslContext, nơi lưu trữ secret, cách xoay vòng chứng thư và chính sách áp dụng cho kết nối hiện có.

Một số lựa chọn:

- Tạo SslContext khi ứng dụng khởi động và dùng chung nếu nó immutable/thread-safe theo API.
- Khi chứng thư đổi, tạo context mới rồi áp dụng cho kết nối mới.
- Nếu cần thay TLS handler trên kết nối đang hoạt động, phải thiết kế giao thức renegotiation/re-authentication rõ ràng; không tự ý thay handler giữa chừng.
- Không log private key, password hoặc nội dung secret.
- Không đọc file chứng thư đồng bộ trên EventLoop.
- Dừng các watcher hoặc scheduled reload task khi context đóng.

Với Netty, SslContext thường được dùng để tạo SslHandler cho mỗi Channel. Handler TLS có trạng thái riêng theo kết nối, vì vậy không chia sẻ cùng một SslHandler instance giữa nhiều Channel.

TLS handshake bất đồng bộ có thể thất bại sau khi TCP connect thành công. Readiness của client phụ thuộc vào trạng thái TLS/handshake và xác thực peer nếu đó là dependency bắt buộc; chỉ kiểm tra Channel.isActive là chưa đủ.

## 16. Cấu hình transport và giới hạn tài nguyên

Cấu hình transport phải phản ánh môi trường chạy. Một số ChannelOption phổ biến:

| Option | Ý nghĩa | Lưu ý |
|---|---|---|
| SO_BACKLOG | Hàng đợi kết nối đang chờ accept | Giá trị hiệu quả còn phụ thuộc hệ điều hành |
| TCP_NODELAY | Tắt Nagle để giảm độ trễ gói nhỏ | Có thể tăng số packet; đo theo workload |
| SO_KEEPALIVE | Bật TCP keepalive của hệ điều hành | Thời gian phát hiện peer chết phụ thuộc OS |
| CONNECT_TIMEOUT_MILLIS | Giới hạn thời gian connect | Đặt theo latency và topology |
| SO_RCVBUF / SO_SNDBUF | Kích thước socket buffer | Điều chỉnh cần đo thực tế |
| WRITE_BUFFER_WATER_MARK | Ngưỡng writability outbound | Cần phối hợp backpressure ở tầng ứng dụng |

Không nhầm TCP keepalive với heartbeat nghiệp vụ. Keepalive của hệ điều hành có thể mất thời gian dài mới phát hiện peer chết; heartbeat ở tầng ứng dụng có thể phản ánh trạng thái giao thức nhanh hơn nhưng cần timeout và xử lý false positive.

Giới hạn tài nguyên nên có ở nhiều tầng:

- Giới hạn chiều dài frame.
- Giới hạn số kết nối đồng thời.
- Giới hạn số request in-flight trên mỗi kết nối.
- Giới hạn worker concurrency và queue.
- Giới hạn số lần reconnect.
- Giới hạn timeout cho handshake, request và idle.
- Giới hạn outbound buffer và phản ứng khi Channel không writable.

Không coi việc tăng số EventLoop thread là cách xử lý mọi vấn đề hiệu năng. Nếu handler blocking, thêm EventLoop có thể chỉ làm tăng số thread bị chiếm.

## 17. Backpressure và trạng thái writable

Channel.isWritable phản ánh trạng thái outbound buffer theo WriteBufferWaterMark. Khi Channel không writable, ứng dụng nên giảm hoặc tạm ngừng sinh thêm dữ liệu outbound. Nếu tiếp tục ghi không giới hạn, bộ nhớ có thể tăng nhanh dù network peer đọc chậm.

Có thể dùng ChannelWritabilityChanged event để cập nhật trạng thái producer. Với inbound traffic, có thể kết hợp AUTO_READ hoặc read theo nhu cầu để giới hạn tốc độ nhận.

Khi shutdown:

- Ngừng tạo response mới ngoài các response cần hoàn tất trong drain window.
- Không tiếp tục enqueue payload lớn vào Channel đã không writable.
- Hủy producer và timer tạo dữ liệu.
- Đóng Channel còn lại khi hết deadline.

Backpressure phải lan ngược về nơi tạo dữ liệu. Chỉ kiểm tra isWritable rồi log warning không đủ nếu upstream vẫn tiếp tục tạo payload.

## 18. Nhiều server hoặc nhiều client trong cùng ứng dụng

Nếu một ứng dụng có nhiều listener, hãy quyết định chia sẻ hay tách EventLoopGroup dựa trên tải và miền lỗi.

**Chia sẻ group** có thể giảm số thread và bộ nhớ, nhưng một listener bị overload hoặc có handler blocking có thể ảnh hưởng các Channel khác cùng group.

**Tách group** tăng mức cô lập và cho phép cấu hình khác nhau, nhưng làm tăng số thread và chi phí vận hành.

Một kiến trúc dễ kiểm soát:

- Một NettyRuntime bean sở hữu một hoặc nhiều EventLoopGroup.
- Mỗi listener manager sở hữu server Channel và child ChannelGroup của listener đó.
- Runtime chỉ shutdown group sau khi mọi listener/client đã xác nhận dừng.
- Mỗi client manager sở hữu connection registry và reconnect policy.
- Một coordinator điều phối shutdown nếu các thành phần có quan hệ phụ thuộc phức tạp.

Nếu dùng group chung, hãy biểu diễn dependency bằng constructor injection để Spring biết manager nào phụ thuộc vào runtime. Không dùng static singleton tự tạo group, vì static resource khó gắn với ApplicationContext và dễ rò rỉ giữa các test context.

## 19. Tích hợp với Spring WebFlux và Spring MVC

Ứng dụng Spring MVC thường chạy trên servlet container như Tomcat hoặc Jetty, trong khi Netty server custom mở socket riêng. Hai server có thể cùng chạy trong một process nhưng có port, thread pool, health check và shutdown riêng.

Ứng dụng Spring WebFlux có thể chạy trên Reactor Netty. Cần phân biệt:

- WebFlux HTTP server do Spring Boot cấu hình.
- Custom Netty TCP/UDP server do ứng dụng tạo.
- Netty client hoặc Reactor Netty client được framework quản lý.
- EventLoopGroup do ứng dụng sở hữu.

Không giả định server HTTP của WebFlux và custom TCP server dùng cùng EventLoopGroup. Không đóng Reactor global resources nếu ứng dụng không sở hữu chúng. Nếu cần tùy chỉnh tài nguyên WebFlux, dùng cơ chế tích hợp được hỗ trợ bởi phiên bản Spring Boot/Reactor Netty đang chạy.

Thuộc tính server.shutdown=graceful của Spring Boot áp dụng cho embedded web server được Boot quản lý. Nó không tự động drain một ServerBootstrap TCP tùy chỉnh. Custom server vẫn cần lifecycle manager và chính sách shutdown riêng.

## 20. Kiểm thử vòng đời

Một bộ kiểm thử nên bao phủ cả handler lẫn tích hợp Spring. EmbeddedChannel rất phù hợp để kiểm tra pipeline, nhưng nó không kiểm chứng socket bind thật hoặc Spring context shutdown.

| Lớp kiểm thử | Công cụ | Điều cần chứng minh |
|---|---|---|
| Handler | EmbeddedChannel | Decode/encode, exception, state và release buffer |
| Cấu hình Spring | ApplicationContextRunner hoặc context test | Properties được bind, bean được tạo đúng |
| Bind thật | NioServerSocketChannel với port 0 | Listener bind thành công và địa chỉ thực được ghi nhận |
| Kết nối thật | Socket client hoặc Netty Bootstrap | Accept, xử lý request và close |
| Shutdown | Đóng ApplicationContext | Listener và child Channel đóng, EventLoopGroup kết thúc |
| Lỗi startup | Cố tình dùng port đã chiếm | Context không báo startup thành công và group được dọn |
| Readiness | ApplicationAvailability/health test | Trạng thái đổi đúng theo startup và shutdown |

### 20.1. Kiểm thử bind và giải phóng cổng

Cho phép cấu hình port bằng 0 trong test. Sau khi context refresh, lấy địa chỉ từ lifecycle manager hoặc một accessor chỉ dùng cho test. Kết nối tới cổng thực, gửi frame hợp lệ và xác nhận response.

Sau khi context đóng, kiểm tra:

- Channel listener đã inactive.
- Child Channel đã đóng.
- EventLoopGroup termination future đã hoàn tất.
- Có thể bind lại cùng cổng bằng một server mới.
- Không còn thread Netty do test context tạo ra.

Không dùng sleep cố định để chờ server. Chờ Future, latch hoặc điều kiện có timeout.

### 20.2. Kiểm thử lỗi bind

Chiếm trước một cổng bằng ServerSocket hoặc server test khác, rồi cấu hình Netty bind vào cổng đó. Xác nhận context refresh thất bại và các EventLoopGroup được tạo trước đó đã được shutdown.

Kiểm thử này phát hiện lỗi phổ biến: bind thất bại nhưng group vẫn sống, khiến JVM không thoát hoặc làm các test tiếp theo bị nhiễu.

### 20.3. Kiểm thử shutdown bất đồng bộ

Đóng context và chờ lifecycle stop callback hoàn tất. Không chỉ kiểm tra isRunning chuyển false; cần xác nhận Future shutdown của group đã hoàn tất. Nếu có drain, thêm test cho trường hợp request hoàn tất trước deadline và trường hợp deadline buộc phải đóng.

Test không nên phụ thuộc vào thứ tự ngẫu nhiên của thread. Dùng latch hoặc CompletableFuture với timeout rõ ràng.

## 21. Quan sát và vận hành

Một server Netty cần metric và log đủ để trả lời: server đã bind chưa, bao nhiêu kết nối đang mở, EventLoop có bị nghẽn không, outbound queue có tăng không, request đang xử lý có bị treo không và shutdown có hoàn tất trong ngân sách không.

Các metric hữu ích:

- Trạng thái listener và thời điểm bind.
- Số child Channel đang hoạt động.
- Số kết nối được chấp nhận, đóng, timeout và bị từ chối.
- Số request in-flight và thời gian xử lý.
- Số lần connect/reconnect và tỷ lệ thất bại.
- Số Channel không writable và thời gian ở trạng thái đó.
- Queue depth và số task bị từ chối ở executor nghiệp vụ.
- Thời gian shutdown từng phase.
- Số lỗi TLS handshake và lỗi protocol.
- Số ByteBuf leak được phát hiện trong môi trường kiểm thử.

Không gắn metric label bằng connection ID, remote port hoặc giá trị có cardinality không giới hạn. Dùng label hữu hạn như listener name, protocol, outcome và error category.

Log lifecycle nên có các mốc:

- Bắt đầu tạo EventLoopGroup.
- Bắt đầu bind và địa chỉ đích.
- Bind thành công với địa chỉ thực.
- Bắt đầu từ chối traffic.
- Đóng listener.
- Bắt đầu drain và số request đang hoạt động.
- Đóng child Channel.
- EventLoopGroup terminated.
- Tổng thời gian shutdown và lỗi nếu có.

Không log payload, token, private key hoặc dữ liệu cá nhân trong các log này.

## 22. Các lỗi thiết kế thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| JVM không thoát sau khi context đóng | EventLoopGroup hoặc executor chưa shutdown | Xác định owner, đóng Channel trước rồi shutdown group |
| Cổng vẫn bị chiếm | Listener Channel chưa close hoặc shutdown không được chờ | Theo dõi ChannelFuture close và kiểm thử bind lại |
| Request bị treo khi shutdown | Chờ Future trên EventLoop hoặc drain không có deadline | Chờ ở lifecycle thread, đặt deadline và không block EventLoop |
| CPU cao sau khi mất kết nối | Reconnect loop không có backoff/jitter | Dùng backoff có giới hạn và hủy task khi stop |
| Handler nhận state của kết nối khác | Chia sẻ handler mutable giữa nhiều Channel | Dùng handler instance theo Channel hoặc @Sharable stateless |
| Memory tăng khi peer đọc chậm | Outbound write không có backpressure | Theo dõi isWritable và giới hạn queue |
| Leak ByteBuf | retain/release sai hoặc giữ buffer qua callback | Xác định ownership ở từng nhánh và test leak |
| Ứng dụng báo healthy dù TCP listener chết | Health chỉ kiểm tra HTTP hoặc bean tồn tại | Health indicator kiểm tra trạng thái listener thật |
| Test chạy độc lập nhưng suite bị treo | Context test không đóng group hoặc task | Đóng context, chờ termination và dùng port 0 |
| Shutdown vượt ngân sách orchestrator | Quiet period, drain và phase timeout không tương thích | Phân bổ ngân sách và đo shutdown thực tế |

## 23. Checklist trước khi triển khai

**Sở hữu tài nguyên**

- Mỗi EventLoopGroup có đúng một chủ sở hữu.
- Listener Channel và child Channel được quản lý riêng.
- Client Channel và reconnect task có registry.
- Executor phụ trợ có giới hạn và lifecycle.
- Không shutdown resource global mà ứng dụng không sở hữu.

**Khởi động**

- Cấu hình bind được validate.
- Bind thất bại làm startup thất bại nếu listener là bắt buộc.
- EventLoopGroup được dọn nếu start lỗi giữa chừng.
- Readiness chỉ chuyển sang trạng thái nhận traffic khi dependency cần thiết đã sẵn sàng.
- Không block EventLoop trong handler.

**Shutdown**

- Readiness chuyển sang REFUSING_TRAFFIC.
- Ngừng accept kết nối mới.
- Có chính sách drain và deadline.
- Scheduled task/reconnect bị hủy.
- Child Channel đóng trước EventLoopGroup.
- stop callback chỉ hoàn tất sau khi shutdown kết thúc.
- Thời gian dừng nằm trong ngân sách của Spring và orchestrator.

**Pipeline và dữ liệu**

- Handler stateful không bị chia sẻ giữa Channel.
- Handler sharable thực sự stateless và thread-safe.
- Mọi ByteBuf có ownership rõ ràng.
- Frame size và request concurrency có giới hạn.
- Backpressure được truyền tới nơi tạo dữ liệu.

**Kiểm thử và quan sát**

- Có test EmbeddedChannel cho pipeline.
- Có test bind/connect thật.
- Có test port conflict và cleanup.
- Có test đóng context và termination.
- Có metric connection, in-flight, writability và shutdown.
- Log không chứa secret hoặc payload nhạy cảm.

## 24. Bài tập thực hành

1. Tạo một Spring Boot application có Netty TCP server bind vào cổng cấu hình. Dùng port 0 trong test và xác nhận cổng thực được cấp.
2. Chuyển server sang SmartLifecycle. Khi đóng ApplicationContext, chứng minh listener, child Channel và EventLoopGroup đều kết thúc.
3. Cố tình chiếm cổng trước khi context khởi động. Xác nhận startup thất bại và không còn thread Netty bị bỏ lại.
4. Thêm handler có state theo kết nối. Mở hai client đồng thời và chứng minh state không rò rỉ giữa hai Channel.
5. Thêm một executor xử lý nghiệp vụ có queue hữu hạn. Khi queue đầy, xác định phản hồi protocol hoặc hành vi đóng kết nối.
6. Thêm readiness state. Khi shutdown bắt đầu, kiểm tra ứng dụng ngừng nhận traffic mới trước khi đóng kết nối đang hoạt động.
7. Thêm drain counter với deadline. Kiểm thử cả request hoàn tất đúng hạn và request bị hủy sau deadline.
8. Thêm TLS bằng SslContext và SslHandler. Kiểm thử handshake thành công, certificate không hợp lệ và shutdown trong lúc handshake đang diễn ra.
9. Thêm metric cho số kết nối, số request in-flight và thời gian shutdown. Tạo tải để quan sát metric thay đổi.
10. Viết một test xác nhận server có thể bind lại cùng cổng sau khi context cũ đã đóng.

## 25. Tiêu chí đánh giá

Một triển khai đạt yêu cầu khi:

- Spring khởi động và dừng Netty theo một lifecycle manager có ownership rõ ràng.
- Lỗi bind được phát hiện trong startup và tài nguyên đã tạo được dọn sạch.
- Listener dừng nhận kết nối mới trước khi child Channel và EventLoopGroup bị đóng.
- Không có thao tác blocking trên EventLoop.
- Handler và ByteBuf tuân thủ quy tắc thread-safety/reference counting.
- Shutdown có deadline, có log và nằm trong ngân sách process.
- Readiness phản ánh trạng thái phục vụ thực tế.
- Test chứng minh được bind thật, lỗi bind, close context và giải phóng tài nguyên.

Một server Netty được tích hợp tốt không chỉ chạy được sau khi Spring Boot khởi động. Nó còn phải dừng được có trật tự, giải phóng mọi tài nguyên do ứng dụng sở hữu và cung cấp đủ tín hiệu để vận hành viên biết server đang ở trạng thái nào.

## 26. Tài liệu tham khảo

- Spring Framework — Bean lifecycle và callback: https://docs.spring.io/spring-framework/reference/core/beans/factory-nature.html
- Spring Framework — Lifecycle và SmartLifecycle: https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/context/SmartLifecycle.html
- Spring Boot — Graceful shutdown: https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html
- Spring Boot — Application availability: https://docs.spring.io/spring-boot/reference/features/spring-application.html
- Netty — EventLoopGroup API: https://netty.io/4.1/api/io/netty/channel/EventLoopGroup.html
- Netty — Channel API: https://netty.io/4.1/api/io/netty/channel/Channel.html
- Netty — ChannelGroup API: https://netty.io/4.1/api/io/netty/channel/group/ChannelGroup.html
- Netty — Reference counted objects: https://netty.io/wiki/reference-counted-objects.html

