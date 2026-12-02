# Heartbeat khác TCP keepalive ở tầng giao thức

## 1. Vì sao kết nối TCP còn mở không đồng nghĩa ứng dụng còn sống?

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, ta xây dựng client/server mạng bất đồng bộ với Netty, xử lý EventLoop, Channel, pipeline, codec và vận hành kết nối an toàn. Một vấn đề đặc biệt quan trọng khi triển khai hệ thống chạy lâu là **phát hiện kết nối đã mất khả năng phục vụ để phục hồi đúng lúc**.

Hãy hình dung client giữ một kết nối TCP tới server để nhận cập nhật đơn hàng. Cáp mạng bị rút, thiết bị chuyển mạng hoặc firewall âm thầm xóa trạng thái kết nối. Client có thể vẫn thấy `channel.isActive() == true` trong một khoảng thời gian. Trường hợp khác, máy chủ vẫn trả TCP ACK nhưng worker nghiệp vụ đang kẹt, khiến ứng dụng không trả lời yêu cầu. Không có một tín hiệu duy nhất nào ở tầng TCP bảo đảm dịch vụ phía bên kia đang xử lý đúng.

Hai cơ chế thường được nhắc đến để phát hiện sự cố là:

- **TCP keepalive:** hệ điều hành gửi các probe ở tầng TCP và xử lý ACK để đánh giá khả năng liên lạc của **kết nối vận chuyển** khi rảnh.
- **Application heartbeat:** giao thức ứng dụng quy định thông điệp kiểm tra, ví dụ `PING 42` và `PONG 42`, để xác nhận phía bên kia **đã xử lý thông điệp ở tầng ứng dụng**.

Chúng bổ sung cho nhau và cần được lựa chọn theo yêu cầu phát hiện lỗi, chi phí lưu lượng, môi trường NAT/proxy và đặc điểm nghiệp vụ.

## 2. TCP keepalive hoạt động ở đâu?

TCP keepalive là tính năng của **TCP stack trong kernel**. Khi tùy chọn socket `SO_KEEPALIVE` được bật, hệ điều hành có thể gửi một số probe sau khoảng thời gian kết nối không có hoạt động TCP phù hợp. Nếu không nhận được phản hồi sau các lần thử theo cấu hình, hệ điều hành coi đường truyền không còn khả dụng và thông báo lỗi/đóng kết nối theo cơ chế của nó.

Trong Netty, cấu hình socket TCP thường dùng:

~~~java
// Client TCP:
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.SO_KEEPALIVE, true);

// Server TCP: cấu hình trên các socket Channel được accept.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.SO_KEEPALIVE, true);
~~~

Đây là **đoạn cấu hình minh họa**, giả định các EventLoopGroup đã được khởi tạo và các handler/bootstrap khác sẽ được bổ sung. `SO_KEEPALIVE` không có ý nghĩa với UDP vì UDP không có kết nối TCP để probe.

Điểm cần hiểu:

1. Netty chỉ yêu cầu bật tính năng trên socket; **kernel** quyết định thời gian chờ, khoảng cách probe và số lần thử. Thông số mặc định thay đổi theo hệ điều hành, thường có thể dài tới hàng giờ, nên không được mặc định rằng bật `SO_KEEPALIVE` sẽ phát hiện lỗi trong vài giây.
2. Có thể điều chỉnh một số tham số TCP keepalive ở mức hệ điều hành hoặc thông qua socket option đặc thù transport/OS. Không phải mọi option ấy đều có API portable giống nhau trong Netty.
3. TCP ACK cho probe được phía TCP stack trả lời; **application server không nhất thiết đọc request hay chạy business handler**. Một tiến trình còn socket nhưng EventLoop hoặc nghiệp vụ bị kẹt vẫn có thể chưa bị TCP keepalive đánh dấu lỗi.
4. TCP keepalive không thay thế việc theo dõi request/response timeout và không chứng minh dữ liệu nghiệp vụ đã được commit.
5. Khi có lưu lượng TCP đều đặn, keepalive thường không phát probe vì kết nối không đủ “idle”; điều này có thể không đúng với nhu cầu kiểm tra tiến độ xử lý nghiệp vụ.

Ngoài keepalive, TCP còn có cơ chế phát hiện một số lỗi thông qua kết quả gửi dữ liệu, timeout truyền lại, FIN/RST hoặc lỗi socket. Dù vậy, đường truyền bị “blackhole” lúc đang rảnh vẫn có thể lâu mới được phát hiện nếu không có hoạt động mạng hay cơ chế kiểm tra bổ sung.

## 3. Application heartbeat hoạt động ở đâu?

**Application heartbeat** là quy ước trong giao thức: hai phía trao đổi tín hiệu định kỳ hoặc khi rảnh. Ví dụ giao thức dòng đơn giản quy định:

~~~text
Client --> Server: PING 42
Server --> Client: PONG 42
~~~

Server cần **nhận, giải mã và xử lý** `PING` ở application pipeline rồi mới tạo `PONG`. Client chỉ chấp nhận `PONG` có mã `42` khớp với lần kiểm tra đang chờ. Với kết nối TLS, các bản tin heartbeat này thường được truyền bên trong luồng ứng dụng đã mã hóa.

~~~mermaid
sequenceDiagram
    participant CA as Client application
    participant CK as Client TCP stack
    participant SK as Server TCP stack
    participant SA as Server application
    CA->>SA: PING 42 (application payload)
    SA-->>CA: PONG 42 (application xử lý và trả lời)
    Note over CK,SK: TCP keepalive do kernel xử lý
    CK->>SK: TCP keepalive probe
    SK-->>CK: TCP ACK
    Note over SK,SA: TCP ACK không yêu cầu business handler chạy
~~~

Heartbeat có thể giúp:

- Phát hiện phía ứng dụng không đáp ứng giao thức, dù kết nối TCP chưa báo đóng.
- Chủ động phát sinh traffic qua các tuyến NAT hoặc load balancer có idle timeout, nếu **chính đường kết nối đó** đang được theo dõi. Không nên coi heartbeat là bảo đảm NAT sẽ không bao giờ xóa kết nối.
- Thu thập RTT ở tầng ứng dụng, xác định thời điểm mất tín hiệu và kích hoạt reconnect/health state theo chính sách.
- Bổ sung khả năng kiểm tra liveness khi TCP keepalive của hệ điều hành có chu kỳ quá dài.

Tuy nhiên, `PONG` chỉ chứng minh thành phần đáp ứng heartbeat đã hoạt động đến mức gửi được phản hồi vào thời điểm đó; nó **không chứng minh** database khỏe, một đơn hàng đã xử lý xong, hay toàn bộ nghiệp vụ phía sau sẵn sàng. Nếu cần readiness hoặc tính đúng đắn nghiệp vụ, hãy thiết kế riêng health check hoặc request có xác nhận nghiệp vụ.

## 4. Bảng đối chiếu hai cơ chế

| Tiêu chí | TCP keepalive | Application heartbeat |
|---|---|---|
| Tầng hoạt động | TCP transport, do kernel xử lý | Tầng ứng dụng/giao thức |
| Cách bật | Socket option `SO_KEEPALIVE`, tham số OS | Định nghĩa PING/PONG, timer, timeout, trạng thái |
| Ai tạo phản hồi | TCP stack phía đối diện gửi ACK | Logic giao thức của ứng dụng gửi PONG/ACK |
| Phát hiện ứng dụng treo nhưng kernel vẫn ACK | Không đáng tin cậy | Có thể, nếu đường xử lý heartbeat cũng bị ảnh hưởng |
| Tốc độ phát hiện | Phụ thuộc cấu hình OS; có thể rất lâu | Điều chỉnh theo SLA và đặc tính tải |
| Chi phí | Probe nhỏ ở tầng TCP khi idle | Có frame, decode/encode, xử lý handler, timer |
| Phụ thuộc loại giao thức ứng dụng | Không cần biết payload | Phải dành chỗ trong protocol và xử lý hai đầu |
| Có đo RTT ứng dụng không? | Không trực tiếp cung cấp phép đo PING/PONG ứng dụng | Có thể tính từ lúc gửi PING đến PONG hợp lệ |
| Đi qua proxy/termination | Chỉ kiểm tra từng kết nối TCP thực tế | Có thể kiểm tra đường ứng dụng tương ứng; cần biết proxy có tự trả heartbeat không |
| Áp dụng cho UDP | Không | Có thể định nghĩa heartbeat riêng trên UDP, kết hợp timeout và xử lý mất gói |

**Tình huống minh họa:** client gửi heartbeat mỗi 20 giây, timeout chờ `PONG` 10 giây; khi không nhận phản hồi, client coi phiên không còn khỏe và đóng kết nối để khởi động phục hồi. Đây là chính sách ví dụ, không phải thông số phổ quát. Với mạng di động, thiết bị tiết kiệm pin hoặc hệ thống có pause dài, ngưỡng này có thể tạo nhiều phát hiện sai.

## 5. Netty IdleStateHandler: phát hiện rảnh, không tự ping

`IdleStateHandler` là handler của Netty để phát hiện một Channel đã không có hoạt động **đọc**, **ghi** hoặc cả hai trong một khoảng thời gian. Nó phát `IdleStateEvent` thông qua `userEventTriggered`.

~~~java
pipeline.addLast("idle", new IdleStateHandler(
    45,  // reader idle: 45 giây không có inbound read
    20,  // writer idle: 20 giây không có outbound write
    0,   // tắt all-idle
    TimeUnit.SECONDS
));
pipeline.addLast("heartbeat", new HeartbeatHandler());
~~~

`IdleStateHandler` **không tự tạo PING, không tự đánh dấu PONG hợp lệ và không tự tái kết nối**. Ứng dụng phải quyết định hành động khi `IdleStateEvent` đến. Ví dụ minh họa ngắn:

~~~java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
        throws Exception {
    if (evt instanceof IdleStateEvent) {
        IdleState state = ((IdleStateEvent) evt).state();
        if (state == IdleState.WRITER_IDLE) {
            // Ứng dụng có thể khởi động một lần kiểm tra PING ở đây.
            // Chỉ gửi nếu không có heartbeat đang chờ.
        } else if (state == IdleState.READER_IDLE) {
            // Không có inbound read; cần kiểm tra trạng thái heartbeat
            // và chính sách timeout trước khi quyết định đóng.
        }
    }
    super.userEventTriggered(ctx, evt);
}
~~~

Đọc inbound frame không đồng nghĩa nhận PONG: server có thể liên tục gửi dữ liệu không liên quan, khiến `READER_IDLE` không xảy ra dù luồng xử lý PING bị lỗi. Ngược lại, một kết nối chỉ gửi data theo một chiều có thể `READER_IDLE` đúng ngưỡng dù chiều gửi vẫn hoạt động. `WRITER_IDLE` cũng không được kích hoạt khi có outbound write đều đặn. Vì vậy, **nếu cần xác nhận riêng một lượt PING đã được trả lời, hãy dùng correlation ID và deadline của chính lượt ấy**.

Vị trí đặt `IdleStateHandler` trong pipeline quyết định nó quan sát các hoạt động đi qua context nào. Khi codec, TLS và các handler khác cùng tồn tại, cần lựa chọn vị trí hợp lý và kiểm thử các loại frame có thực sự đi qua điểm quan sát hay không.

## 6. Ví dụ triển khai heartbeat ở tầng ứng dụng với Netty

Ví dụ dưới dùng giao thức TCP dạng một dòng, trong đó `PING <id>\n` và `PONG <id>\n` là **frame ứng dụng**. Trong hệ thống thật, dùng codec tương ứng với giao thức của bạn (frame nhị phân, WebSocket, HTTP/2, v.v.). Ví dụ không giả định cứ có lưu lượng outbound là server đã xử lý request, nên sử dụng **lịch PING định kỳ** và **timeout riêng cho mỗi PING**, độc lập với `WRITER_IDLE`.

Quy tắc:

1. Mỗi Channel có **một** `HeartbeatHandler` và trạng thái `pendingId` riêng; handler không đánh dấu `@Sharable`.
2. Cứ 20 giây thử gửi PING; nếu PING trước chưa có PONG, không tạo PING mới.
3. Sau khi write của PING thành công ở phía Netty, bắt đầu deadline PONG 10 giây.
4. Khi nhận PONG trùng ID, hủy timeout. PONG cũ hoặc không khớp không được “hồi sinh” phiên.
5. Timer chạy trên EventLoop của Channel, không dùng `Thread.sleep`, `Future.get` hoặc blocking I/O.
6. Khi Channel inactive, hủy các nhiệm vụ còn lại để tránh rò rỉ và callback muộn.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

// Mỗi kết nối tạo một instance HeartbeatHandler.
final class HeartbeatHandler extends SimpleChannelInboundHandler<String> {
    private static final int PERIOD_SECONDS = 20;
    private static final int PONG_TIMEOUT_SECONDS = 10;

    private long sequence = 0;
    private long pendingId = -1;
    private ScheduledFuture<?> periodicTask;
    private ScheduledFuture<?> deadlineTask;

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        periodicTask = ctx.executor().scheduleWithFixedDelay(
            () -> sendPingIfReady(ctx),
            PERIOD_SECONDS,
            PERIOD_SECONDS,
            TimeUnit.SECONDS
        );
        super.channelActive(ctx);
    }

    private void sendPingIfReady(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive() || pendingId != -1) {
            return;
        }

        final long id = ++sequence;
        pendingId = id;

        ctx.writeAndFlush("PING " + id + "\n")
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                    return;
                }
                // Write hoàn tất tại transport của Netty; điều này
                // không bảo đảm peer đã đọc frame.
                if (pendingId == id && ctx.channel().isActive()) {
                    deadlineTask = ctx.executor().schedule(() -> {
                        if (pendingId == id && ctx.channel().isActive()) {
                            // Hết thời gian không có PONG đúng ID.
                            ctx.close();
                        }
                    }, PONG_TIMEOUT_SECONDS, TimeUnit.SECONDS);
                }
            });
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String frame) {
        if (frame.startsWith("PING ")) {
            long id = parsePositiveId(frame.substring(5));
            if (id <= 0) {
                ctx.close(); // Frame heartbeat sai định dạng.
                return;
            }
            ctx.writeAndFlush("PONG " + id + "\n");
            return;
        }

        if (frame.startsWith("PONG ")) {
            long id = parsePositiveId(frame.substring(5));
            if (id <= 0) {
                ctx.close();
                return;
            }
            if (id == pendingId) {
                pendingId = -1;
                if (deadlineTask != null) {
                    deadlineTask.cancel(false);
                    deadlineTask = null;
                }
            }
            // PONG lạc nhịp/không trùng ID bị bỏ qua.
            return;
        }

        // Frame nghiệp vụ: chuyển tiếp cho handler phía sau.
        // String bất biến, không phải ByteBuf reference-counted.
        ctx.fireChannelRead(frame);
    }

    private static long parsePositiveId(String raw) {
        try {
            return Long.parseLong(raw);
        } catch (NumberFormatException invalid) {
            return -1;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        if (periodicTask != null) {
            periodicTask.cancel(false);
            periodicTask = null;
        }
        if (deadlineTask != null) {
            deadlineTask.cancel(false);
            deadlineTask = null;
        }
        pendingId = -1;
        super.channelInactive(ctx);
    }
}
~~~

Đoạn cấu hình pipeline TCP đơn giản để đọc các dòng UTF-8 tương ứng:

~~~java
pipeline.addLast(new LineBasedFrameDecoder(256));
pipeline.addLast(new StringDecoder(StandardCharsets.UTF_8));
pipeline.addLast(new StringEncoder(StandardCharsets.UTF_8));
pipeline.addLast(new HeartbeatHandler());
// Thêm handler xử lý các frame nghiệp vụ ở phía sau HeartbeatHandler.
~~~

Với cấu hình này, `LineBasedFrameDecoder` giới hạn frame ở 256 byte và bỏ dấu xuống dòng, nên handler nhận `"PING 42"` thay vì `"PING 42\n"`. `StringEncoder` mã hóa chuỗi phản hồi bao gồm ký tự kết thúc dòng. Có thể giữ `SO_KEEPALIVE=true` đồng thời; đó là lớp kiểm tra transport bổ sung.

**Giới hạn cần hoàn thiện trước production:** ví dụ đóng kết nối ngay sau một timeout PONG, chưa xử lý dung sai cho nhiều lần mất heartbeat, clock stall, mạng di động, trùng thông điệp hay thay đổi kết nối sau reconnect. Giá trị 20/10 giây chỉ minh họa. Gửi định kỳ dù có traffic làm phát sinh thêm chi phí; nếu dùng writer-idle để tiết kiệm, phải chấp nhận hoặc bù lại hạn chế kiểm tra khi outbound đang liên tục. Khi `channel.isWritable() == false` kéo dài, cần chính sách riêng về backpressure và timeout write, vì PING có thể nằm chờ trong hàng đợi outbound. Không dùng `isActive()` hay “write future thành công” làm bằng chứng peer đã trả lời.

### Vì sao phải xử lý callback trên đúng EventLoop?

`periodicTask`, `deadlineTask` và inbound callback trong ví dụ cùng đi qua `ctx.executor()`, giúp trạng thái `pendingId` được thay đổi tuần tự theo event executor của Channel. Nếu người lập trình dùng thread pool ngoài để tạo PING hoặc xử lý PONG, phải bàn giao việc cập nhật trạng thái về EventLoop để tránh race condition và kết quả muộn từ Channel cũ.

Với ByteBuf thay cho String, cần tuân thủ **reference counting**: `SimpleChannelInboundHandler<ByteBuf>` mặc định tự release sau `channelRead0`. Nếu dữ liệu được chuyển sang worker async, phải copy hoặc quản lý `retain()/release()` đúng chủ sở hữu. Không giữ ByteBuf đã được release để gửi heartbeat sau.

## 7. Phối hợp heartbeat với phục hồi kết nối

Heartbeat chỉ làm nhiệm vụ **phát hiện nghi ngờ lỗi** và đưa ra tín hiệu cho tầng quản lý kết nối. Một quy trình phục hồi an toàn ở client:

~~~mermaid
flowchart TD
    A[Channel hoạt động] --> B[Gửi PING với request ID]
    B --> C{Nhận PONG hợp lệ trước deadline?}
    C -->|Có| A
    C -->|Không| D[Đánh dấu kết nối không khỏe]
    D --> E[Đóng Channel / phát channelInactive]
    E --> F[Reconnect với backoff và jitter]
    F --> G{TCP và handshake thành công?}
    G -->|Không| F
    G -->|Có| H[Khôi phục xác thực / đăng ký / trạng thái phiên]
    H --> A
~~~

Tầng reconnect thường cần:

- **Một người điều phối cho mỗi logical client:** tránh `channelInactive`, timeout heartbeat và lỗi write cùng tạo ba lượt reconnect song song.
- **Exponential backoff + jitter:** ví dụ thời gian chờ tăng 1, 2, 4, 8 giây đến một trần, thêm ngẫu nhiên để nhiều client không kết nối lại cùng lúc. Dùng `EventLoop.schedule`, không `Thread.sleep`.
- **Xử lý vòng đời đúng:** hủy timer của Channel cũ; khi kết nối mới được thiết lập, tạo state và heartbeat mới. Callback từ Channel cũ không được đóng nhầm Channel mới.
- **Khôi phục ngữ nghĩa ứng dụng:** sau TCP/TLS handshake có thể cần xác thực, đăng ký lại topic, tải snapshot và đồng bộ offset. Các tác vụ có tác dụng phụ nên có request ID hoặc cơ chế idempotency để tránh thực hiện hai lần.
- **Quản lý in-flight:** khi mất kết nối, phân biệt request chưa được gửi, đã gửi nhưng chưa có phản hồi và đã xác nhận. Không tự động replay tất cả lệnh ghi; phía server có thể đã xử lý trước khi kết nối mất.

Đối với server, khi heartbeat timeout không có nghĩa ngay lập tức nên mở kết nối mới; thường server đóng Channel không khỏe, dọn subscription, buffer và state liên quan. Client là phía khởi tạo reconnect nếu giao thức yêu cầu.

## 8. Tình huống đặc biệt và giới hạn của tín hiệu sống

### 8.1. Half-open, NAT và proxy

- **Half-open:** một đầu mất trạng thái TCP hoặc đường truyền đứt mà đầu còn lại chưa hay biết. Heartbeat hoặc TCP keepalive có thể phát hiện sau timeout.
- **NAT/firewall idle timeout:** một số thiết bị xóa ánh xạ sau thời gian rảnh. Traffic heartbeat đúng tuyến có thể duy trì hoạt động, nhưng thời gian idle thực tế và chính sách mạng thay đổi.
- **Proxy/LB terminate TCP:** mỗi đoạn kết nối có TCP keepalive riêng. Một proxy có thể vẫn duy trì kết nối với client dù upstream đang lỗi. Cần biết endpoint nào nhận và trả PONG: proxy, gateway hay backend để hiểu tín hiệu.
- **Ứng dụng bị treo một phần:** handler heartbeat vẫn hoạt động nhưng business worker pool bị nghẽn. PONG vẫn về; cần giám sát queue, timeout nghiệp vụ, readiness và end-to-end latency độc lập.

### 8.2. Heartbeat “giả chết” và false positive

Các nguyên nhân gây trễ PONG gồm pause GC, EventLoop bị blocking, scheduler quá tải, nghẽn outbound write buffer, mất gói tạm thời, mobile radio sleep hoặc mạng chập chờn. Đóng kết nối ở lần chậm đầu tiên có thể tạo reconnect storm.

Để giảm phát hiện sai, tùy môi trường có thể yêu cầu 2–3 lần heartbeat thất bại, dùng deadline có dung sai, giãn lịch theo số liệu RTT p99 và theo dõi cả số lần timeout/reconnect. Dù vậy, tăng dung sai cũng **làm chậm phát hiện lỗi thực**. Lựa chọn là đánh đổi theo SLA, không có số giây luôn đúng.

### 8.3. Cơ chế heartbeat có sẵn của giao thức

| Giao thức | Cơ chế cần chú ý |
|---|---|
| TCP tùy biến | Tự định nghĩa PING/PONG/ACK và framing; dùng codec phù hợp |
| WebSocket | Có frame điều khiển Ping/Pong riêng; không nên nhầm với chuỗi text `"PING"` |
| HTTP/2 | Có PING frame và ACK ở tầng HTTP/2; việc nhận ACK không chứng minh nghiệp vụ phía sau xử lý thành công |
| UDP | Không có TCP keepalive; có thể dùng heartbeat/timeout ứng dụng nhưng phải xét packet loss và reorder |

Với WebSocket hoặc HTTP/2, ưu tiên dùng handler/frame của giao thức trong Netty và kiểm thử tương tác giữa TLS, codec, idle timeout. Tránh tự chèn heartbeat text trái định dạng, làm peer coi là dữ liệu nghiệp vụ hoặc vi phạm protocol.

### 8.4. Bảo mật của heartbeat

PING/PONG cũng là input không tin cậy: giới hạn kích thước frame, kiểm tra cú pháp ID, tránh phân bổ hoặc log vô hạn theo yêu cầu, rate limit nếu peer gửi PING quá nhiều, và ràng buộc heartbeat với đúng Channel/phiên. TLS bảo vệ nội dung và tính toàn vẹn trên từng kết nối TLS, nhưng không thay thế xác thực nghiệp vụ khi cần. Một PONG cũ từ phiên khác không được tính là phản hồi cho lần kiểm tra hiện tại.

## 9. Kiểm thử bằng EmbeddedChannel và thử nghiệm lỗi mạng

`EmbeddedChannel` hữu ích để kiểm tra hành vi handler mà không cần socket thật:

1. Đưa frame `"PING 7"` vào inbound và kiểm tra handler tạo `"PONG 7\n"` ở outbound sau codec thích hợp.
2. Cho timer phát một PING; đưa PONG có ID khác và xác nhận lượt kiểm tra vẫn đang chờ.
3. Đưa PONG đúng ID rồi tiến thời gian để xác nhận timeout cũ đã được hủy.
4. Không trả PONG, điều khiển scheduled task đến deadline để xác nhận Channel bị đóng.
5. Đóng Channel trước deadline, xác nhận task định kỳ và task timeout được hủy.
6. Thử frame sai định dạng và kích thước vượt giới hạn để xác nhận lỗi được xử lý mà không treo EventLoop.

Trong kiểm thử thời gian với EmbeddedChannel, cần dùng các API chạy scheduled/pending tasks phù hợp với phiên bản Netty và cơ chế thời gian thử nghiệm; không dùng `Thread.sleep` để thay thế việc kiểm soát lịch trong unit test.

Sau unit test, cần integration test với proxy hoặc mạng giả lỗi để mô phỏng **mất gói, trễ, TCP blackhole, reset, NAT timeout, server ứng dụng ngừng xử lý**. Đo thời gian phát hiện thực tế, số lượng reconnect, số false positive, độ trễ PING/PONG và tác động đến CPU của EventLoop. EmbeddedChannel không thay thế được kiểm thử hành vi TCP keepalive của kernel.

## 10. Những sai lầm thường gặp

| Nhận định hoặc cách triển khai sai | Hệ quả | Cách xử lý |
|---|---|---|
| Bật `SO_KEEPALIVE` thì server sẽ trả PONG mỗi 5 giây | Nhầm cơ chế kernel với protocol | Cấu hình heartbeat ở tầng ứng dụng và đo deadline |
| `channel.isActive()` là bằng chứng peer khỏe | Có thể gặp half-open hoặc mạng blackhole | Kiểm tra heartbeat/request timeout |
| Cứ có inbound message là PONG hợp lệ | Bỏ sót lỗi của cơ chế heartbeat | Ghép PONG với request ID cụ thể |
| Dùng `IdleStateHandler` là tự đóng socket và reconnect | Bỏ thiếu xử lý `IdleStateEvent` | Viết handler, timer và quản lý lifecycle |
| Gửi PING liên tiếp dù chưa có PONG | Queue, traffic và memory tăng không kiểm soát | Giới hạn 1 hoặc vài PING in-flight |
| Reconnect ngay lập tức từ mọi callback lỗi | Gây storm và kết nối trùng | Một scheduler quản lý backoff, jitter |
| Gửi PONG trực tiếp sau khi nhận byte bất kỳ | Chưa xác nhận frame, thứ tự, ID | Decode frame và validate protocol |
| Cho rằng heartbeat chứng minh database đã commit | Đánh đồng liveness với nghiệp vụ | Dùng ACK nghiệp vụ/idempotency và health check riêng |

## 11. Bài tập vận dụng

**Bối cảnh:** 5.000 thiết bị IoT dùng TCP/TLS duy trì kết nối đến server Netty. Thiết bị có thể mất sóng vài chục giây; LB cắt kết nối rảnh sau một khoảng thời gian được cấu hình; server yêu cầu phát hiện thiết bị mất liên lạc trong khoảng thời gian đủ ngắn để cảnh báo.

Hãy thiết kế và giải thích:

1. `SO_KEEPALIVE` nên bật hay không, và vì sao vẫn cần kiểm tra heartbeat application?
2. Khoảng gửi PING, deadline PONG và số lần sai được chấp nhận dựa trên SLA cảnh báo, idle timeout của LB, độ trễ p99 và chi phí pin/lưu lượng như thế nào?
3. Khi nhận `PONG 102` nhưng đang chờ `PONG 103`, server có nên đánh dấu kết nối khỏe không?
4. Khi client reconnect sau timeout nhưng tác vụ điều khiển thiết bị trước đó chưa có ACK nghiệp vụ, có được gửi lại lệnh ngay không?
5. Những chỉ số nào cần đưa vào dashboard để phân biệt hỏng mạng, EventLoop quá tải và worker nghiệp vụ đang nghẽn?

**Gợi ý:** bật TCP keepalive nếu phù hợp hệ điều hành để bổ sung kiểm tra transport, nhưng yêu cầu quan sát application liveness cần PING/PONG có ID và deadline. PONG cũ không xác nhận lần hiện tại. Chỉ retry lệnh có side effect khi đã xác định được cơ chế idempotency/khôi phục trạng thái. Kết hợp metric heartbeat RTT, timeout, reconnect, queue worker, EventLoop lag, channel writability và request latency để chẩn đoán.

## 12. Ghi nhớ khi thiết kế phục hồi kết nối

**TCP keepalive trả lời câu hỏi đường TCP có còn đáp ứng probe ở tầng kernel không; application heartbeat trả lời câu hỏi thành phần nhận PING có còn xử lý được bước giao thức ấy không.** Cả hai đều không thay thế được xác nhận thành công của nghiệp vụ. Khi triển khai Netty, hãy định nghĩa frame và ID, đặt timer không blocking trên EventLoop, kiểm soát queue/ByteBuf, phân biệt idle với timeout PONG, và gắn tín hiệu mất kết nối với quy trình reconnect có backoff, khôi phục state và xử lý request chưa xác nhận.
