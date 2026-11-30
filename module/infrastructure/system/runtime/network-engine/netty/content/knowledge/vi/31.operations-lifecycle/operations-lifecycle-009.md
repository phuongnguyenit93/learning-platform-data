# Readiness, liveness và thứ tự chuyển lưu lượng

Một dịch vụ Netty có thể đã mở cổng TCP nhưng vẫn chưa sẵn sàng xử lý yêu cầu. Nó cũng có thể tạm thời không nhận thêm lưu lượng trong lúc triển khai phiên bản mới, nhưng tiến trình vẫn khỏe và cần tiếp tục phục vụ các kết nối đang hoạt động. Vì vậy, vận hành dịch vụ cần phân biệt trạng thái sẵn sàng nhận việc, trạng thái sống của tiến trình và trạng thái đang rút khỏi hệ thống.

Trong phạm vi RUNTIME_NETWORK_ENGINE_NETTY, bài học áp dụng cho client/server bất đồng bộ dùng EventLoop, Channel, pipeline handler và codec trên TCP/UDP. Điều kiện readiness cần tính đến cấu hình transport, TLS context và pipeline đã dựng; quá trình drain cần phối hợp với backpressure và kết nối dài. Các handler vẫn phải tuân thủ quyền sở hữu ByteBuf và reference counting khi request hoàn tất hoặc channel đóng. Quyết định vòng đời không được làm nghẽn EventLoop.

Bài học này trình bày cách thiết kế readiness, liveness và startup probe; cách phối hợp với load balancer hoặc Kubernetes; và thứ tự chuyển lưu lượng khi khởi động, triển khai hoặc dừng một Netty server. Mục tiêu là tránh gửi yêu cầu đến instance chưa sẵn sàng, tránh khởi động lại instance chỉ vì một phụ thuộc tạm thời gặp sự cố, đồng thời hạn chế lỗi trong thời gian drain.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt readiness, liveness và startup theo hành động mà bộ điều phối thực hiện.
- Xác định các điều kiện thực tế để một Netty server được xem là sẵn sàng.
- Thiết kế health endpoint rẻ, ổn định và không chặn EventLoop.
- Giải thích vì sao cần rút instance khỏi endpoint routing trước khi đóng listener.
- Tổ chức graceful shutdown để yêu cầu đang chạy có thời gian hoàn tất.
- Kiểm thử các chuyển trạng thái và quan sát được quá trình drain.

## 1. Ba trạng thái phục vụ ba quyết định khác nhau

Readiness, liveness và startup thường được biểu diễn bằng các health probe. Chúng có thể cùng trả về HTTP status, nhưng ý nghĩa và hậu quả khi thất bại khác nhau.

| Probe | Câu hỏi cần trả lời | Khi thất bại |
|---|---|---|
| Readiness | Instance có thể nhận thêm yêu cầu mới ngay lúc này không? | Bộ điều phối ngừng đưa lưu lượng mới đến instance; tiến trình vẫn chạy |
| Liveness | Tiến trình còn khả năng tiến triển và tự phục hồi không? | Bộ điều phối có thể khởi động lại container hoặc tiến trình |
| Startup | Quá trình khởi tạo ban đầu đã hoàn tất chưa? | Liveness và readiness chưa được đánh giá; nếu startup thất bại quá ngưỡng thì instance bị khởi động lại |

Có thể xem ba probe là ba quyết định vận hành:

- **Startup** bảo vệ thời gian khởi tạo. Một ứng dụng cần tải cấu hình, dựng pipeline, nạp chứng thư TLS hoặc làm nóng cache có thể cần nhiều thời gian trước khi nhận yêu cầu.
- **Readiness** điều khiển phân phối lưu lượng. Instance chưa sẵn sàng hoặc đang drain phải rời khỏi tập endpoint nhận lưu lượng mới.
- **Liveness** phát hiện tình trạng tiến trình bị treo hoặc không còn khả năng phục vụ do lỗi nội bộ không thể tự hồi phục.

Một lỗi ở probe có thể gây tác động lớn. Nếu readiness luôn trả về thành công, load balancer có thể gửi yêu cầu đến server chưa bind cổng hoặc chưa nạp cấu hình. Nếu liveness phụ thuộc trực tiếp vào cơ sở dữ liệu dùng chung, một sự cố cơ sở dữ liệu có thể khiến mọi replica đồng loạt khởi động lại, dù tiến trình và EventLoop vẫn hoạt động.

Không nên gộp cả ba ý nghĩa vào một endpoint duy nhất chỉ vì cách triển khai thuận tiện.

## 2. Xác định readiness cho dịch vụ Netty

Với Netty, việc gọi bind() thành công chỉ chứng minh socket lắng nghe đã được tạo. Nó không chứng minh ứng dụng có thể xử lý đúng một yêu cầu nghiệp vụ.

Một instance thường chỉ nên chuyển sang ready khi các điều kiện cần thiết đã hoàn tất:

1. Cấu hình bắt buộc đã được đọc và xác thực.
2. Các tài nguyên nền tảng đã khởi tạo, bao gồm EventLoopGroup, bộ giải mã, bộ mã hóa và handler.
3. Listener đã bind thành công trên địa chỉ và cổng dự kiến.
4. Các thành phần cục bộ cần cho xử lý yêu cầu đã sẵn sàng, chẳng hạn routing table, registry hoặc cache bắt buộc.
5. Các phụ thuộc bắt buộc theo chính sách phục vụ đã ở trạng thái có thể dùng, hoặc ứng dụng đã có phương án suy giảm được chấp nhận.
6. Instance chưa bước vào trạng thái draining và chưa vượt ngưỡng quá tải khiến nó không thể nhận thêm việc.

Không phải phụ thuộc nào cũng phải được kiểm tra đồng bộ trong mỗi lần probe. Một health endpoint gọi cơ sở dữ liệu, broker và mọi dịch vụ bên ngoài mỗi vài giây có thể tạo thêm tải đúng lúc hệ thống đang gặp sự cố. Thay vào đó, ứng dụng nên duy trì trạng thái phụ thuộc từ các lần kiểm tra nền, health signal hoặc circuit breaker, rồi để readiness đọc trạng thái đã được cập nhật.

Cần quyết định rõ phụ thuộc nào thực sự bắt buộc. Ví dụ, nếu dịch vụ có thể tiếp tục xử lý yêu cầu đọc khi hệ thống gửi email bị lỗi, lỗi email không nhất thiết làm readiness của toàn instance thất bại. Nếu mọi yêu cầu đều cần một kho dữ liệu đang mất kết nối, readiness có thể chuyển sang false để ngừng nhận thêm việc. Dù lựa chọn nào, liveness vẫn nên phản ánh sức khỏe nội tại của tiến trình, không phải tình trạng của mọi dịch vụ bên ngoài.

### Trạng thái nên được biểu diễn tường minh

Một mô hình trạng thái đơn giản có thể gồm:

- **STARTING**: đang khởi tạo, chưa nhận lưu lượng.
- **READY**: đã đáp ứng điều kiện nhận yêu cầu mới.
- **NOT_READY**: tạm thời không nhận thêm yêu cầu mới.
- **DRAINING**: đang rút khỏi hệ thống và chờ yêu cầu hiện tại kết thúc.
- **STOPPED**: đã đóng tài nguyên phục vụ.

Chuyển trạng thái cần có thứ tự và có thể quan sát được:

~~~text
STARTING -> READY -> NOT_READY -> READY
                    |
                    v
                 DRAINING -> STOPPED
~~~

NOT_READY có thể là trạng thái tạm thời, ví dụ khi cache bắt buộc đang khởi tạo lại. DRAINING thường là chuyển trạng thái một chiều trong vòng đời của một lần dừng instance. Không tự động đưa instance từ DRAINING về READY, vì listener và các tài nguyên có thể đã bắt đầu đóng.

Trong Java, một cờ nguyên tử có thể công bố trạng thái cho health handler và handler nghiệp vụ:

~~~java
enum ServiceState {
    STARTING,
    READY,
    NOT_READY,
    DRAINING,
    STOPPED
}

private final AtomicReference<ServiceState> state =
        new AtomicReference<>(ServiceState.STARTING);

boolean isReady() {
    return state.get() == ServiceState.READY;
}
~~~

Trong hệ thống thực tế, trạng thái readiness có thể được tính từ nhiều tín hiệu. Hãy cập nhật chúng tại các điểm chuyển vòng đời rõ ràng, thay vì để mỗi health request tự thực hiện một chuỗi thao tác I/O.

## 3. Thiết kế health endpoint không làm nghẽn EventLoop

Netty xử lý I/O bằng các EventLoop. Một handler chạy trên EventLoop không nên chờ cơ sở dữ liệu, gọi HTTP đồng bộ, đọc file lớn hoặc thực hiện phép tính kéo dài. Health endpoint cũng phải tuân thủ nguyên tắc đó.

Một health handler phù hợp thường chỉ đọc trạng thái trong bộ nhớ và trả kết quả:

~~~java
final class ReadinessHandler extends SimpleChannelInboundHandler<FullHttpRequest> {
    private final Supplier<Boolean> ready;

    ReadinessHandler(Supplier<Boolean> ready) {
        this.ready = ready;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            FullHttpRequest request) {

        boolean available = ready.get();
        HttpResponseStatus status = available
                ? HttpResponseStatus.OK
                : HttpResponseStatus.SERVICE_UNAVAILABLE;

        FullHttpResponse response = new DefaultFullHttpResponse(
                HttpVersion.HTTP_1_1,
                status,
                Unpooled.EMPTY_BUFFER);

        response.headers().set(
                HttpHeaderNames.CONTENT_LENGTH, 0);
        ctx.writeAndFlush(response);
    }
}
~~~

Đây là phần minh họa cho cách trả kết quả dựa trên trạng thái cục bộ. Trong ứng dụng có nhiều route, cần kiểm tra method và path, quản lý keep-alive, giới hạn kích thước request và dùng đúng chính sách ghi response của server.

Một số nguyên tắc thiết kế:

- Readiness và liveness nên có đường xử lý riêng để mỗi endpoint thể hiện đúng ý nghĩa.
- Probe nên có thời gian phản hồi ngắn, không thực hiện truy vấn sâu đến toàn bộ hệ thống phụ thuộc.
- Không để health handler chạy cùng một hàng đợi tác vụ có thể bị chiếm hết bởi công việc nghiệp vụ dài.
- Nếu dùng cổng quản trị riêng, vẫn cần một tín hiệu cho biết các EventLoop phục vụ nghiệp vụ còn tiến triển. Cổng quản trị phản hồi được không đồng nghĩa server nghiệp vụ không bị treo.
- Trạng thái quá tải cần có ngưỡng và chính sách rõ ràng. Nếu readiness dao động theo từng đợt tải ngắn, endpoint routing có thể liên tục thêm và loại instance, làm hệ thống mất ổn định.

Một cách phát hiện EventLoop bị kẹt là lên lịch tác vụ heartbeat trên từng nhóm EventLoop và ghi nhận thời điểm tác vụ thực sự chạy. Liveness có thể dựa vào độ trễ heartbeat cùng các dấu hiệu nội bộ khác. Cần đặt ngưỡng đủ rộng để tránh khởi động lại do một đợt GC hoặc tải tăng ngắn hạn.

Health probe nên trả trạng thái nhanh và ổn định. Các chẩn đoán sâu như kiểm tra từng dependency, số kết nối, độ trễ EventLoop và dung lượng hàng đợi phù hợp hơn với metrics hoặc endpoint diagnostics được bảo vệ.

## 4. Phối hợp readiness với load balancer và Kubernetes

Khi readiness chuyển từ thành công sang thất bại, bộ điều phối thường cần thời gian để cập nhật danh sách endpoint và truyền thay đổi đến các lớp routing. Vì vậy, thay đổi cờ trong tiến trình không đồng nghĩa mọi load balancer đã ngừng gửi lưu lượng ngay lập tức.

Trong Kubernetes, readiness probe thất bại làm Pod không còn được xem là endpoint sẵn sàng của Service. Điều này ngăn các kết nối mới được phân phối qua Service sau khi thay đổi endpoint đã lan truyền. Nó không tự đóng những kết nối TCP đã được thiết lập trước đó. Kết nối keep-alive, WebSocket hoặc HTTP/2 có thể tiếp tục tồn tại nếu ứng dụng và các lớp proxy cho phép.

Startup probe hữu ích khi thời gian khởi tạo dài hoặc thay đổi theo môi trường. Khi startup probe được cấu hình, Kubernetes trì hoãn việc thực hiện liveness và readiness cho đến khi startup probe thành công. Hãy đặt ngưỡng startup dựa trên thời gian khởi tạo có thể xảy ra trong điều kiện triển khai thực tế.

Ví dụ cấu hình minh họa:

~~~yaml
startupProbe:
  httpGet:
    path: /health/startup
    port: 8081
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36

readinessProbe:
  httpGet:
    path: /health/ready
    port: 8081
  periodSeconds: 3
  timeoutSeconds: 1
  failureThreshold: 2

livenessProbe:
  httpGet:
    path: /health/live
    port: 8081
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

Các con số trên chỉ là điểm bắt đầu. Cần điều chỉnh theo thời gian khởi tạo, thời gian lan truyền endpoint, tải, timeout và mục tiêu phục hồi của hệ thống. Probe quá nhạy có thể tạo dao động; probe quá chậm có thể kéo dài thời gian phát hiện lỗi.

Khi triển khai, hãy tính cả thời gian deregistration của load balancer, service mesh hoặc ingress controller. Nếu có sidecar proxy, thứ tự kết thúc của proxy và ứng dụng cũng cần được phối hợp. Một khoảng chờ cố định trong preStop có thể hỗ trợ quá trình lan truyền, nhưng không thay thế việc đo và cấu hình thời gian drain phù hợp.

## 5. Thứ tự chuyển lưu lượng khi dừng một instance

Đây là phần quan trọng nhất của graceful shutdown. Mục tiêu là ngừng nhận việc mới, cho phép công việc hiện tại hoàn tất trong giới hạn thời gian, rồi mới đóng tài nguyên Netty.

Trình tự tham khảo:

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant S as Netty service
    participant LB as Load balancer
    participant C as Existing clients

    O->>S: Gửi tín hiệu dừng
    S->>S: Chuyển readiness sang false
    S-->>LB: Health probe báo NOT_READY
    LB->>LB: Cập nhật endpoint và ngừng route kết nối mới
    S->>S: Chờ thời gian lan truyền
    S->>S: Đóng ServerChannel
    C->>S: Hoàn tất request trên kết nối hiện tại
    S->>S: Chờ in-flight đến hết hạn drain
    S->>S: Đóng các child Channel còn lại
    S->>S: Shutdown EventLoopGroup
    S-->>O: Hoàn tất dừng
~~~

### Bước 1: Chuyển readiness sang false

Ngay khi nhận tín hiệu dừng, chuyển trạng thái sang DRAINING hoặc đặt cờ readiness thành false. Health endpoint phải phản ánh thay đổi này ngay cả khi listener nghiệp vụ vẫn đang mở.

Thao tác này báo cho bộ điều phối bắt đầu loại instance khỏi endpoint routing. Đây là tín hiệu mở đầu cho drain, không phải bước đóng socket.

### Bước 2: Chờ thay đổi routing lan truyền

Chờ đủ thời gian để Service, ingress, load balancer hoặc service mesh cập nhật endpoint. Khoảng chờ phải dựa trên cơ chế của hạ tầng và được cấu hình theo môi trường.

Trong thời gian này, listener vẫn có thể nhận kết nối đến từ các thành phần chưa cập nhật. Ứng dụng nên kiểm tra cờ draining tại tầng admission để hạn chế nhận thêm yêu cầu nghiệp vụ trên những kết nối đang tồn tại.

### Bước 3: Ngừng nhận kết nối mới

Sau khi endpoint đã được rút khỏi routing, đóng ServerChannel đang lắng nghe:

~~~java
ChannelFuture closeListener = serverChannel.close();
~~~

Đóng server listener ngừng nhận kết nối TCP mới qua socket đó. Các child channel đã được chấp nhận trước đó là những channel riêng; chúng không tự động biến mất chỉ vì listener đóng. Đây là điều kiện cần để tiếp tục drain các kết nối hiện có.

### Bước 4: Ngừng nhận yêu cầu mới trên kết nối còn mở

Đóng listener chưa đủ đối với giao thức có kết nối dài. Một client có thể gửi request tiếp theo qua keep-alive connection, hoặc tiếp tục stream trên HTTP/2 hay WebSocket.

Tầng ứng dụng nên kiểm tra trạng thái draining trước khi nhận công việc mới. Tùy giao thức, ứng dụng có thể:

- Trả lỗi có thể retry cho request mới và đóng kết nối theo chính sách.
- Gửi HTTP/2 GOAWAY để báo client không mở thêm stream mới trên connection đó.
- Gửi thông điệp close handshake cho WebSocket.
- Phát tín hiệu drain theo giao thức riêng đối với TCP lâu dài.
- Giữ các request đã được chấp nhận tiếp tục chạy đến khi hoàn tất hoặc hết hạn.

Không nên trả một phản hồi thành công giả cho công việc chưa được thực hiện. Với thao tác có side effect, retry cần có idempotency key hoặc cơ chế chống thực thi trùng.

### Bước 5: Chờ yêu cầu đang xử lý hoàn tất

Theo dõi số request đang xử lý, số stream hoạt động hoặc số tác vụ nghiệp vụ còn gắn với instance. Chờ đến khi bộ đếm về 0 hoặc đạt deadline drain.

Đặt giới hạn thời gian rõ ràng. Một kết nối WebSocket có thể sống hàng giờ; nếu chờ tất cả kết nối đóng tự nhiên, quá trình triển khai có thể không bao giờ kết thúc. Khi hết hạn, đóng các kết nối còn lại và để client kết nối lại tới instance khác.

### Bước 6: Đóng child channel và tài nguyên Netty

Sau thời gian drain, đóng các child channel còn hoạt động, sau đó mới shutdown EventLoopGroup:

~~~java
childChannels.close().awaitUninterruptibly();

Future<?> bossShutdown = bossGroup.shutdownGracefully();
Future<?> workerShutdown = workerGroup.shutdownGracefully();
~~~

Các thao tác chờ hoàn tất phải chạy trên lifecycle/control thread, không chạy bên trong EventLoop đang cần thực hiện các tác vụ đóng channel. Không gọi sync() hoặc chờ một Future trên chính EventLoop có trách nhiệm hoàn thành Future đó.

Nếu shutdown vượt quá deadline của orchestrator, cần có bước force-close cuối cùng. Thời gian drain tối đa của ứng dụng phải nhỏ hơn thời gian kết thúc Pod/container mà hạ tầng cấp, đồng thời chừa thời gian cho việc đóng tài nguyên và ghi log cuối.

## 6. Ví dụ tổ chức lifecycle trong Netty

Đoạn mã sau minh họa các thành phần cần phối hợp. Đây là khung triển khai; phần đếm request đang xử lý, health route và lịch chờ deregistration cần được nối với giao thức và hạ tầng thực tế của ứng dụng.

~~~java
final class NettyLifecycle {
    private final AtomicReference<ServiceState> state =
            new AtomicReference<>(ServiceState.STARTING);

    private final EventLoopGroup bossGroup;
    private final EventLoopGroup workerGroup;
    private final ChannelGroup childChannels =
            new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

    private volatile Channel serverChannel;

    NettyLifecycle(
            EventLoopGroup bossGroup,
            EventLoopGroup workerGroup) {
        this.bossGroup = bossGroup;
        this.workerGroup = workerGroup;
    }

    boolean isReady() {
        return state.get() == ServiceState.READY;
    }

    void markReadyAfterStartup(Channel listener, boolean dependenciesReady) {
        this.serverChannel = listener;

        if (listener.isActive() && dependenciesReady) {
            state.compareAndSet(
                    ServiceState.STARTING,
                    ServiceState.READY);
        }
    }

    void registerChild(Channel channel) {
        childChannels.add(channel);
    }

    void beginDraining() {
        state.compareAndSet(ServiceState.READY, ServiceState.DRAINING);
        state.compareAndSet(ServiceState.NOT_READY, ServiceState.DRAINING);
    }

    void stopAcceptingConnections() {
        Channel listener = serverChannel;
        if (listener != null) {
            listener.close();
        }
    }

    void closeRemainingConnections() {
        childChannels.close();
    }

    void shutdownEventLoops() {
        state.set(ServiceState.STOPPED);
        bossGroup.shutdownGracefully();
        workerGroup.shutdownGracefully();
    }
}
~~~

Trong ChannelInitializer, đăng ký mỗi child channel sau khi channel được tạo:

~~~java
@Override
protected void initChannel(SocketChannel channel) {
    lifecycle.registerChild(channel);

    channel.pipeline()
            .addLast(new HttpServerCodec())
            .addLast(new HttpObjectAggregator(16 * 1024))
            .addLast(applicationHandler);
}
~~~

Khi khởi động, chỉ gọi markReadyAfterStartup sau khi listener bind thành công và các bước warm-up cần thiết đã hoàn tất. Trong ứng dụng bất đồng bộ, có thể kết hợp các ChannelFuture và CompletionStage để xác định thời điểm này mà không chặn EventLoop.

Khi dừng, một lifecycle executor hoặc shutdown coordinator riêng thực hiện thứ tự sau:

~~~text
beginDraining();

awaitEndpointRemovalPropagation();

stopAcceptingConnections();

awaitInflightRequestsUntil(drainDeadline);

closeRemainingConnections();

awaitChannelClosureUntil(shutdownDeadline);

shutdownEventLoops();

awaitEventLoopTerminationUntil(shutdownDeadline);
~~~

Các hàm await... là điểm tích hợp với bộ điều phối và bộ đếm in-flight của ứng dụng. Chúng phải có deadline, xử lý interruption và chạy ngoài EventLoop. Không dùng Thread.sleep, chờ Future hoặc thao tác I/O đồng bộ trong handler Netty.

Cần làm cho quá trình dừng có tính idempotent. Nhiều nguồn có thể cùng kích hoạt shutdown, chẳng hạn tín hiệu hệ điều hành, lệnh quản trị hoặc lỗi nghiêm trọng. Chỉ một lần chuyển trạng thái được phép khởi chạy quy trình drain; những lần gọi tiếp theo nên nhận lại cùng kết quả shutdown đang diễn ra.

## 7. Các lỗi thiết kế thường gặp

| Cách làm | Hậu quả | Cách xử lý |
|---|---|---|
| Readiness luôn trả thành công sau khi process start | Traffic đến instance chưa bind hoặc chưa warm-up xong | Chỉ ready khi các điều kiện phục vụ đã đạt |
| Liveness kiểm tra trực tiếp mọi dependency | Sự cố dependency gây restart hàng loạt | Giữ liveness tập trung vào tiến trình và khả năng tiến triển nội bộ |
| Đóng listener ngay khi nhận SIGTERM | Routing chưa cập nhật có thể tiếp tục gửi kết nối đến instance | Hạ readiness, chờ deregistration, rồi đóng listener |
| Shutdown EventLoop trước khi drain | Request và callback đang chạy bị gián đoạn | Hoàn tất drain và đóng channel trước khi shutdown EventLoop |
| Chờ mọi connection tự đóng vô hạn | Deployment hoặc scale-in bị treo | Dùng deadline và chính sách đóng kết nối dài hạn |
| Health handler chờ DB hoặc HTTP đồng bộ | EventLoop bị chặn, probe timeout và tạo thêm lỗi | Đọc trạng thái đã được cập nhật bất đồng bộ |
| Chỉ đóng ServerChannel | Child channel vẫn còn mở và giữ tài nguyên | Theo dõi child channel bằng ChannelGroup hoặc registry tương đương |
| Readiness dao động theo tải tức thời | Endpoint routing liên tục thay đổi | Dùng ngưỡng, hysteresis và thời gian ổn định trước khi đổi trạng thái |

Một lỗi đáng chú ý là đánh đồng “không nhận request mới” với “không còn request nào đang chạy”. Hai điều kiện này khác nhau. Readiness điều khiển routing; bộ đếm in-flight và trạng thái drain điều khiển thời điểm tài nguyên có thể đóng an toàn.

## 8. Kiểm thử vòng đời và thứ tự chuyển lưu lượng

Không chỉ kiểm tra health endpoint trả đúng status. Cần kiểm thử tác động của từng chuyển trạng thái lên kết nối và yêu cầu.

Một kịch bản tích hợp có thể thực hiện như sau:

1. Khởi động Netty server và xác nhận startup probe thành công.
2. Xác nhận readiness chuyển sang thành công sau khi listener bind và warm-up hoàn tất.
3. Mở một kết nối keep-alive, gửi request đang xử lý chậm và giữ request đó chưa hoàn tất.
4. Kích hoạt draining; xác nhận readiness thất bại ngay.
5. Xác nhận load balancer hoặc test router ngừng chọn instance cho kết nối mới sau thời gian cập nhật.
6. Xác nhận listener ngừng nhận kết nối mới sau bước deregistration.
7. Xác nhận request đã được chấp nhận vẫn hoàn tất trong giới hạn drain.
8. Xác nhận các kết nối còn lại bị đóng khi deadline hết.
9. Xác nhận child channel và EventLoopGroup kết thúc, không còn thread hoặc socket bị rò rỉ.

Nên có thêm các trường hợp lỗi:

- Listener bind thất bại: instance không bao giờ trở thành ready.
- Warm-up thất bại: readiness giữ false; liveness không tự động thất bại nếu tiến trình vẫn khỏe.
- Một dependency không bắt buộc bị lỗi: readiness vẫn phản ánh đúng khả năng phục vụ theo chính sách.
- EventLoop bị chặn: heartbeat trễ và hệ thống phát hiện được tình trạng mất tiến triển.
- Shutdown được gọi nhiều lần: chỉ có một quy trình drain thực sự chạy.
- Drain hết deadline: server đóng phần còn lại và báo rõ số request hoặc channel bị buộc kết thúc.

Với handler thuần logic, có thể dùng EmbeddedChannel để kiểm tra cách handler phản hồi khi trạng thái chuyển từ ready sang draining. Với hành vi bind socket, đóng listener và nhiều kết nối đồng thời, cần integration test sử dụng channel thật hoặc môi trường test gần với triển khai.

## 9. Quan sát quá trình drain trong production

Các metrics và log nên giúp trả lời ba câu hỏi: instance đã rút khỏi routing chưa, còn bao nhiêu công việc đang chạy, và bước đóng tài nguyên có hoàn tất đúng hạn không.

Nên theo dõi tối thiểu:

- Trạng thái lifecycle hiện tại và thời điểm chuyển trạng thái.
- Readiness probe success/failure và thời gian từ lúc false đến khi endpoint bị loại.
- Số child channel đang mở, phân biệt theo giao thức nếu cần.
- Số request, stream hoặc tác vụ đang in-flight.
- Thời gian drain thực tế và số lần drain vượt deadline.
- Số request mới bị từ chối trong giai đoạn draining.
- Số channel bị đóng cưỡng bức và nguyên nhân đóng.
- Thời gian shutdown của từng EventLoopGroup.

Log chuyển trạng thái nên có instance ID, lý do dừng, deadline và số lượng công việc còn lại. Tránh ghi dữ liệu nhạy cảm hoặc nội dung request vào log health. Khi có cảnh báo, phân biệt rõ lỗi readiness, lỗi liveness và shutdown drain timeout vì chúng cần cách xử lý khác nhau.

## 10. Checklist trước khi triển khai

- [ ] Startup chỉ thành công sau khi khởi tạo và bind listener hoàn tất.
- [ ] Readiness phản ánh khả năng nhận thêm workload theo chính sách đã chọn.
- [ ] Liveness phát hiện được tình trạng tiến trình hoặc EventLoop mất khả năng tiến triển.
- [ ] Health endpoint không thực hiện I/O đồng bộ hoặc truy vấn sâu trên EventLoop.
- [ ] Readiness chuyển false trước khi listener bị đóng.
- [ ] Có thời gian cho load balancer, ingress hoặc service mesh cập nhật endpoint.
- [ ] Ứng dụng ngừng nhận request mới trên cả các kết nối đã tồn tại.
- [ ] Request đang chạy có deadline drain và chính sách xử lý khi hết hạn.
- [ ] Child channel được theo dõi và đóng trước khi EventLoopGroup kết thúc.
- [ ] Shutdown chạy ngoài EventLoop, có tính idempotent và có deadline.
- [ ] Thời gian drain nằm trong giới hạn termination grace period của môi trường.
- [ ] Metrics và log đủ để xác định instance đã rút khỏi routing và dừng hoàn tất hay chưa.

Readiness, liveness và shutdown là các phần của cùng một vòng đời phục vụ. Readiness kiểm soát thời điểm instance nhận thêm việc; liveness bảo vệ tiến trình khỏi trạng thái không thể tiến triển; drain bảo đảm instance rời khỏi hệ thống theo thứ tự. Khi phối hợp đúng ba phần này, một dịch vụ Netty có thể khởi động, triển khai và dừng mà giảm đáng kể lỗi kết nối cũng như request bị bỏ dở.
