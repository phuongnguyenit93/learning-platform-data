# Giới hạn tuổi kết nối và luân chuyển kết nối

## 1. Vì sao kết nối còn hoạt động vẫn có thể cần được thay mới?

Một server Netty có thể giữ hàng nghìn kết nối TCP trong nhiều giờ hoặc nhiều ngày. Việc `Channel.isActive()` trả về `true` chỉ cho biết Channel đang được xem là hoạt động ở tầng vận chuyển tại thời điểm kiểm tra; nó không bảo đảm phiên ứng dụng còn hợp lệ, cấu hình đã được cập nhật, hay kết nối đang phục vụ trên instance phù hợp sau một đợt triển khai.

Ví dụ: ứng dụng chat có 20.000 client WebSocket giữ kết nối lâu dài. Trong lúc triển khai phiên bản mới, load balancer bắt đầu chuyển kết nối mới sang cụm mới, nhưng các client cũ vẫn gắn với cụm trước. Nếu chỉ đợi chúng tự ngắt, cụm trước có thể không thoát được. Nếu đóng toàn bộ ngay lập tức, hàng loạt phiên bị ngắt giữa chừng và client cùng reconnect gây đột biến TLS handshake.

**Giới hạn tuổi kết nối** (*maximum connection lifetime*) là chính sách chủ động đưa kết nối đến giai đoạn ngừng nhận công việc mới sau một khoảng thời gian. **Luân chuyển kết nối** (*connection rotation*) là quá trình chuyển lưu lượng sang kết nối hoặc instance thay thế, cho phép công việc đang chạy hoàn tất, rồi đóng kết nối cũ có kiểm soát.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, nội dung này liên hệ trực tiếp đến EventLoop, Channel, pipeline, codec, backpressure, TLS và cơ chế phục hồi kết nối: các bước luân chuyển phải bất đồng bộ, không giữ EventLoop bằng các lệnh chờ, đồng thời bảo toàn ngữ nghĩa request/response của ứng dụng.

## 2. Phân biệt tuổi kết nối với các loại timeout

Các khái niệm dưới đây đo **những điều khác nhau**, dù thường cùng tồn tại trong một server:

| Chính sách | Bắt đầu đo từ đâu? | Điều kiện kích hoạt | Mục đích |
|---|---|---|---|
| **Maximum connection age** | Từ lúc TCP Channel active, hoặc từ khi handshake/xác thực hoàn tất theo quy ước | Đến một tuổi đã cấu hình dù kết nối còn traffic | Định kỳ thay mới kết nối |
| **Idle timeout** | Từ lần có hoạt động đọc/ghi hoặc hoạt động ứng dụng tương ứng | Không có hoạt động trong một khoảng thời gian | Giải phóng kết nối ít dùng |
| **Read/write idle** | Từ hoạt động inbound/outbound được handler quan sát | Thiếu đọc hoặc ghi quá ngưỡng | Phát hiện rảnh, có thể kích hoạt heartbeat |
| **Heartbeat timeout** | Từ khi gửi PING cần được phản hồi | Không có PONG hợp lệ trước deadline | Nghi ngờ mất liveness |
| **Request deadline** | Từ khi bắt đầu/nhận một request | Request chưa hoàn thành đúng hạn | Giới hạn thời gian nghiệp vụ |
| **Drain grace period** | Từ lúc bắt đầu ngừng nhận công việc mới | Đã hết thời gian chờ tác vụ cũ hoàn tất | Giới hạn thời gian nghỉ kết nối |
| **Session/token expiry** | Theo quy tắc xác thực/session | Phiên hoặc credential không còn hợp lệ | Bảo vệ trạng thái đăng nhập |

Ví dụ, một kết nối nhận dữ liệu mỗi giây sẽ không đạt điều kiện **read idle** trong 30 giây, nhưng vẫn có thể đạt **maximum age** sau 60 phút. Ngược lại, một kết nối mới tạo có thể bị đóng vì idle sau 5 phút dù chưa đạt tuổi tối đa.

Đừng nhầm `ChannelOption.SO_KEEPALIVE` của TCP với giới hạn tuổi: TCP keepalive là phép kiểm tra khả năng liên lạc của socket khi rảnh, không đặt tuổi tối đa cho Channel. `IdleStateHandler` cũng không tự đặt maximum age hay tự luân chuyển kết nối.

### Hai mốc soft/hard của vòng đời

Với hệ thống cần drain, tách rõ:

- **Soft retirement time:** bắt đầu ngừng nhận yêu cầu mới và thông báo cho các thành phần liên quan; kết nối cũ còn xử lý các yêu cầu được chấp nhận trước đó.
- **Hard close deadline:** đóng kết nối dù còn yêu cầu chưa xong sau thời gian chờ hữu hạn. Các yêu cầu bị ảnh hưởng phải được xử lý theo cơ chế retry/idempotency của ứng dụng.

Giả sử kết nối được mở lúc 10:00, bắt đầu drain lúc 10:55, thời gian drain tối đa 30 giây. Mốc đóng cưỡng bức là 10:55:30, trừ khi đóng sớm do đã hết công việc. Nếu yêu cầu an toàn là **không có kết nối nào tồn tại quá 60 phút**, thời điểm bắt đầu drain phải đủ sớm để cả grace period nằm trong giới hạn ấy. Không nên ghi “max age 60 phút” rồi cho phép drain thêm vô hạn.

## 3. Những lý do thực tế để giới hạn tuổi kết nối

1. **Rolling deployment và cân bằng tải:** kết nối dài hạn có thể tiếp tục trỏ tới instance cũ, gây lệch tải hoặc cản trở shutdown có kiểm soát. Rotation giúp chúng chuyển dần sang hạ tầng hiện tại.
2. **Đồng bộ cấu hình và vòng đời xác thực:** một phiên lâu đời có thể giữ trạng thái từ thời điểm mở kết nối. Nếu giao thức yêu cầu handshake lại để nhận thay đổi cấu hình/chính sách, kết nối mới giúp thực hiện điều đó. Đổi certificate trên server không tự động khiến mọi TLS connection đã bắt tay từ trước dùng certificate mới.
3. **Giới hạn tài nguyên tích lũy trên một Channel:** buffer, subscription, state hoặc counter có thể phình theo tuổi phiên. Rotation có thể giảm thời gian giữ trạng thái đó, nhưng **không thay thế việc sửa memory leak hoặc lỗi reference counting**.
4. **Hạn chế tác động của kết nối bất thường:** cho phép reset có kế hoạch những phiên khó phục hồi sau thay đổi topology. Tuy nhiên, lỗi logic làm Channel kẹt cần timeout và giám sát riêng.
5. **Chính sách vận hành:** một số dịch vụ có giới hạn tuổi phiên, thời gian gắn với node hoặc nhu cầu điều phối bảo trì hạ tầng.

Rotation cũng có **chi phí**: TCP connect, TLS handshake, xác thực, tải lại metadata, đăng ký subscription, tăng CPU và có thể tăng độ trễ. Do đó không nên chọn tuổi rất ngắn theo cảm tính; phải đo chi phí tạo kết nối mới và ảnh hưởng đến SLA.

## 4. Mô hình trạng thái cho một Channel

~~~mermaid
stateDiagram-v2
    [*] --> CONNECTING
    CONNECTING --> READY: TCP / TLS / auth thành công
    CONNECTING --> CLOSED: lỗi hoặc timeout
    READY --> DRAINING: max age / deploy / rebalance
    READY --> CLOSED: lỗi hoặc peer đóng
    DRAINING --> CLOSED: hết in-flight và flush xong
    DRAINING --> CLOSED: tới hard deadline
    CLOSED --> [*]
~~~

Trong trạng thái `READY`, Channel được phép nhận yêu cầu mới. Khi sang `DRAINING`, ứng dụng đánh dấu phiên sắp nghỉ, điều hướng yêu cầu mới sang nơi khác hoặc từ chối theo giao thức, nhưng vẫn cần **đọc và ghi các frame cần thiết để hoàn thành công việc cũ**. Kết thúc drain khi không còn in-flight và dữ liệu cuối đã được xử lý theo chính sách của protocol, hoặc đóng tại hard deadline.

Một luồng hoạt động lý tưởng:

~~~text
Tạo Channel --> TCP/TLS/auth --> READY -------> DRAINING -------> CLOSED
                                 |                 |  ^
                         nhận request A/B      trả A/B |
                                 |                 |  |
                           tới mốc soft       không nhận request C
                                                      
Client pool: tạo Channel thay thế --> READY --> chuyển request mới sang nó
~~~

**Nguyên tắc quan trọng:** đóng socket ngay khi tới max age có thể làm mất phản hồi đang đi trên mạng. Để đúng về nghiệp vụ, bên nhận phải biết request nào được chấp nhận, request nào đã hoàn thành và liệu retry có an toàn không. TCP không bảo đảm “exactly once” cho thao tác ở tầng ứng dụng.

## 5. Đặt tuổi kết nối và phân tán thời điểm hết hạn bằng jitter

Giả sử 10.000 kết nối được mở trong cùng một đợt khởi động và đều có tuổi tối đa đúng 1 giờ. Nếu tất cả đóng cùng lúc, server/client có thể tạo **reconnect storm**: số TLS handshake, xác thực và truy vấn khôi phục phiên tăng đột biến.

Hãy phân tán thời điểm bắt đầu drain bằng một khoảng **jitter** độc lập cho từng Channel:

~~~text
softRetireDelay = baseAge + random(0, jitterWindow)
hardCloseDeadline = softRetireTime + maxDrainGrace

Ví dụ minh họa:
baseAge = 50 phút
jitterWindow = 5 phút
maxDrainGrace = 30 giây

=> Bắt đầu drain rải từ phút 50 đến phút 55.
=> Muộn nhất tới khoảng phút 55:30 thì buộc đóng.
~~~

Jitter cần được chọn cùng giới hạn cứng của chính sách. Nếu tuổi kết nối **tuyệt đối** không được vượt 60 phút, phải bảo đảm `baseAge + jitterWindow + maxDrainGrace <= 60 phút`. Trong hệ thống có nhiều node, client/server có thể cùng chạy chính sách rotation; nên xác định **phía điều phối chính** để không tạo hai đợt reconnect chồng lên nhau.

Một số yếu tố khi chọn tham số:

| Yếu tố | Ảnh hưởng đến lựa chọn |
|---|---|
| Số kết nối cùng tồn tại | Càng đông càng cần rải các lần reconnect |
| TCP/TLS handshake và chi phí authentication | Chi phí cao làm max age quá ngắn trở nên đắt |
| Độ dài request/stream thường gặp | Grace phải đủ để request bình thường hoàn thành |
| SLA về chuyển khỏi instance cũ | Max age/quãng drain quyết định tốc độ thu hồi |
| Idle timeout của LB, NAT, proxy | Cần hiểu đường kết nối thực tế và timeout từng đoạn |
| Mạng di động, thiết bị tiết kiệm pin | Rotation quá thường xuyên có thể làm tốn pin và tăng false failure |
| Rate limit của downstream | Reconnect hàng loạt có thể gây quá tải khôi phục session |

Không lấy thời gian hệ thống có thể bị chỉnh như `System.currentTimeMillis()` làm nguồn quyết định deadline chính. Netty `EventLoop.schedule(..., delay, ...)` dùng độ trễ tương đối, phù hợp để lập lịch; nếu tự đo tuổi thực tế, ưu tiên đồng hồ đơn điệu như `System.nanoTime()`.

## 6. Triển khai giới hạn tuổi Channel trong Netty

Ví dụ dưới đây là **handler quản lý tuổi TCP Channel**. Nó không phụ thuộc codec cụ thể và được tạo **một instance cho mỗi kết nối**. Handler chỉ thông báo sự kiện bắt đầu drain, đánh dấu trạng thái trên Channel, đặt hard deadline và dọn timer. Logic nghiệp vụ phía sau pipeline chịu trách nhiệm quyết định lúc nào từ chối yêu cầu mới và khi nào có thể đóng sớm.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.AttributeKey;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

final class ConnectionAgeHandler extends ChannelInboundHandlerAdapter {
    // Các handler khác trên cùng Channel đọc được cờ này.
    static final AttributeKey<Boolean> RETIRING =
        AttributeKey.valueOf("lesson.netty.connection.retiring");

    static final class RetireRequested {
        static final RetireRequested INSTANCE = new RetireRequested();
        private RetireRequested() {}
    }

    private final long baseAgeSeconds;
    private final long jitterSeconds;
    private final long drainGraceSeconds;
    private ScheduledFuture<?> ageTask;
    private ScheduledFuture<?> hardCloseTask;
    private boolean retiring;

    ConnectionAgeHandler(long baseAgeSeconds, long jitterSeconds,
                         long drainGraceSeconds) {
        if (baseAgeSeconds <= 0 || jitterSeconds < 0 ||
            drainGraceSeconds < 0) {
            throw new IllegalArgumentException("Invalid age policy");
        }
        this.baseAgeSeconds = baseAgeSeconds;
        this.jitterSeconds = jitterSeconds;
        this.drainGraceSeconds = drainGraceSeconds;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) throws Exception {
        ctx.channel().attr(RETIRING).set(Boolean.FALSE);
        long jitter = jitterSeconds == 0 ? 0
            : ThreadLocalRandom.current().nextLong(jitterSeconds + 1);
        long delay = baseAgeSeconds + jitter;
        ageTask = ctx.channel().eventLoop().schedule(
            () -> beginDrain(ctx), delay, TimeUnit.SECONDS);
        super.channelActive(ctx);
    }

    private void beginDrain(ChannelHandlerContext ctx) {
        if (retiring || !ctx.channel().isActive()) {
            return;
        }
        retiring = true;
        ctx.channel().attr(RETIRING).set(Boolean.TRUE);

        // Tầng giao thức phía sau handler quyết định thông báo DRAINING,
        // GOAWAY, từ chối yêu cầu mới và đóng sớm khi đã hết in-flight.
        ctx.fireUserEventTriggered(RetireRequested.INSTANCE);

        // Chặn trường hợp công việc cũ treo và Channel không chịu thoát.
        if (ctx.channel().isActive()) {
            hardCloseTask = ctx.channel().eventLoop().schedule(
                () -> ctx.close(), drainGraceSeconds, TimeUnit.SECONDS);
        }
    }

    private void cancelTimers() {
        if (ageTask != null) {
            ageTask.cancel(false);
            ageTask = null;
        }
        if (hardCloseTask != null) {
            hardCloseTask.cancel(false);
            hardCloseTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelTimers();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelTimers();
        super.handlerRemoved(ctx);
    }
}
~~~

Cách gắn trong pipeline, ví dụ:

~~~java
pipeline.addLast("age", new ConnectionAgeHandler(
    50 * 60,  // bắt đầu xét nghỉ sau 50 phút
    5 * 60,   // thêm jitter từ 0 đến 5 phút
    30        // thời gian drain tối đa 30 giây
));
pipeline.addLast("decoder", protocolDecoder);
pipeline.addLast("encoder", protocolEncoder);
pipeline.addLast("business", businessHandler);
~~~

Các tên `protocolDecoder`, `protocolEncoder` và `businessHandler` đại diện cho các handler của ứng dụng; cần khởi tạo và chọn thứ tự phù hợp với protocol thật. Ví dụ trên bắt đầu đếm tuổi từ sự kiện **TCP `channelActive`**. Nếu chính sách chỉ tính từ lúc **TLS handshake và authentication thành công**, hãy chuyển thời điểm lập lịch sang sự kiện “session ready” do ứng dụng định nghĩa. `channelActive` không mặc nhiên có nghĩa TLS đã được thiết lập.

### Phối hợp handler nghiệp vụ để drain đúng nghĩa

Tại handler nghiệp vụ, hãy quản lý số yêu cầu đã được nhận và chưa xác nhận hoàn thành, ví dụ `inFlight` theo Channel. Mọi thay đổi state liên quan được thực hiện trên `Channel.eventLoop()`. Đường xử lý thường có logic tương đương:

~~~text
Khi nhận request:
    nếu RETIRING = true:
        từ chối/điều hướng theo protocol (không nhận thêm công việc)
    ngược lại:
        inFlight++
        bắt đầu xử lý bất đồng bộ

Khi kết quả xử lý hoàn tất:
    chuyển callback về channel.eventLoop()
    ghi phản hồi qua ctx.writeAndFlush(...)
    khi ChannelFuture phản hồi hoàn tất:
        inFlight--
        nếu RETIRING và inFlight == 0: đóng Channel theo protocol

Khi nhận userEvent RetireRequested:
    phát tín hiệu graceful drain của protocol nếu có
    nếu inFlight == 0: đóng Channel sau khi tín hiệu đã được flush

Khi tới hard deadline:
    đóng Channel dù inFlight vẫn > 0
    tầng nghiệp vụ xử lý job còn dở và kết quả chưa xác nhận
~~~

Không nên coi `writeAndFlush` trả về là phản hồi đã tới peer. `ChannelFuture` thành công chỉ thể hiện ghi/flush ở phía Netty đã hoàn tất theo transport và pipeline, **không chứng minh ứng dụng đối diện đã xử lý hoặc commit nghiệp vụ**. Nếu giao thức cần xác nhận từ peer, `inFlight` phải giữ trạng thái cho đến ACK phù hợp.

Trong ví dụ, handler tuổi không tự gọi `setAutoRead(false)`: tắt đọc bừa bãi có thể ngăn nhận ACK, PONG hoặc các frame cần thiết để kết thúc request cũ. Quyết định nhận/từ chối request mới phải nằm ở **tầng giao thức**, đồng thời áp dụng giới hạn queue và backpressure. Việc lưu `Boolean` vào `AttributeKey` chỉ là cách chia sẻ trạng thái minh họa, không phải giao thức luân chuyển hoàn chỉnh.

**Giới hạn mẫu code:** không bao gồm timeout riêng cho request, bảo vệ trường hợp `baseAgeSeconds + jitterSeconds` tràn số do cấu hình bất hợp lý, ngữ nghĩa ACK của protocol và scheduler reconnect. Trước khi triển khai thực tế, cần validate cấu hình, chọn deadline theo SLA và thiết kế failure handling. Nếu kết nối bị đóng vì lỗi trước tuổi, handler hủy timer bằng `channelInactive`. Nếu bị gỡ khỏi pipeline khi kết nối còn hoạt động, `handlerRemoved` cũng hủy timer.

## 7. Server-side draining và luân chuyển ở client pool

### 7.1. Server chủ động nghỉ Channel

Một server thường cần:

1. Đánh dấu Channel **DRAINING** và phát tín hiệu sắp đóng nếu protocol hỗ trợ.
2. Không nhận công việc mới trên Channel đang drain; yêu cầu đã nhận vẫn được xử lý.
3. Cho phép các response, ACK hoặc control frame cần thiết đi qua pipeline.
4. Khi hết in-flight và flush hoàn tất, đóng theo handshake của protocol.
5. Đến hard deadline, đóng dứt điểm và ghi metric về các tác vụ bị cắt ngang.

Để hỗ trợ rolling deployment, instance cũng cần ngừng nhận **kết nối mới** tại listener hoặc ở load balancer, điều chỉnh readiness/endpoint routing, rồi drain những kết nối hiện có. Giới hạn tuổi từng Channel và **graceful shutdown toàn instance** có mục đích gần nhau nhưng không phải cùng một cơ chế.

### 7.2. Client duy trì pool kết nối

Với client dùng pool, cách giảm gián đoạn là **tạo kết nối thay thế trước khi nghỉ kết nối cũ**, miễn là ngân sách kết nối cho phép:

~~~mermaid
sequenceDiagram
    participant App as Client business
    participant Pool as Connection pool
    participant Old as Old Channel
    participant New as New Channel
    App->>Pool: Request A
    Pool->>Old: Gửi A
    Note over Pool,Old: Old đạt tuổi soft retirement
    Pool->>New: TCP connect + TLS + auth
    New-->>Pool: READY
    Pool->>Old: Mark DRAINING
    App->>Pool: Request B
    Pool->>New: Gửi B
    Old-->>Pool: Response A / ACK
    Pool->>Old: Close sau khi drain
~~~

Trong khoảng chuyển đổi, pool có thể có `N + 1` kết nối tạm thời, nên cần **giới hạn tổng số kết nối đang mở** và số handshake đồng thời. Nếu chỉ có một kết nối và không thể mở mới ngay, phải định nghĩa chính sách tạm ngừng nhận request, chờ tối đa bao lâu và phản hồi gì khi việc thay mới thất bại.

Các điểm cần đúng trong pool:

- Chỉ đưa kết nối mới vào trạng thái **READY** sau khi hoàn tất handshake và xác thực cần thiết. `connect()` thành công không có nghĩa service đã sẵn sàng xử lý.
- Không phân phối request mới vào Channel đã đánh dấu DRAINING, kể cả `isActive()` vẫn là true.
- Chỉ đóng Channel cũ sau khi in-flight an toàn, hoặc khi deadline buộc phải cắt. Không để request mới mắc kẹt trên Channel đã nghỉ.
- Sau khi close, giải phóng cache trạng thái, timeout task, subscription, buffer và các tài nguyên gắn với Channel.
- Backoff/jitter khi connect thất bại; tránh reconnect vòng lặp ngay lập tức gây quá tải.

Nếu client vừa nhận tín hiệu server sắp nghỉ vừa có timer max age cục bộ, cả hai phải đi qua cùng một **connection manager** để tránh luân chuyển hai lần hoặc chạy nhiều reconnect đồng thời.

## 8. Luân chuyển phụ thuộc giao thức

Không thể áp dụng một kiểu “gửi CLOSE rồi đóng TCP” cho mọi protocol. Mỗi giao thức có cơ chế nhận và hoàn tất công việc riêng:

| Protocol | Cách drain thích hợp | Điều cần tránh |
|---|---|---|
| TCP request/response tự thiết kế | Định nghĩa thông điệp `DRAINING` / `GOAWAY`, request ID, ACK và mốc ngừng nhận yêu cầu mới | Đóng khi chưa biết request nào đã được server nhận |
| HTTP/1.1 keep-alive | Chọn cách ngừng tái sử dụng kết nối; phía server có thể trả `Connection: close` cho response cuối rồi đóng sau khi gửi | Đóng giữa response đang truyền; ngắt request pipelined mà không có chính sách |
| HTTP/2 hoặc gRPC trên HTTP/2 | Dùng `GOAWAY` và ngữ nghĩa stream ID để ngăn stream mới trong lúc cho stream đã chấp nhận hoàn thành | Coi `GOAWAY` là tương đương đóng TCP tức thì |
| WebSocket | Thông báo ứng dụng nếu cần, gửi WebSocket Close frame và chờ handshake đóng trong thời hạn hợp lý | Đột ngột đóng socket khi chưa chuyển trạng thái phiên cần phục hồi |
| TCP/TLS | Đóng thông qua pipeline TLS đúng vòng đời, có thể có `close_notify` theo cơ chế hỗ trợ | Bỏ qua thời gian flush, tưởng TCP close bảo đảm peer nhận mọi phản hồi |
| UDP | UDP không có TCP connection; tuổi phiên logic do ứng dụng quản lý | Áp dụng trực tiếp `SO_KEEPALIVE` hoặc TCP Channel lifecycle |

Với Netty, ứng dụng cần dùng handler/codec tương ứng: `HttpServerCodec`, các HTTP/2 frame handler, `WebSocketServerProtocolHandler`, `SslHandler` hoặc bộ codec riêng. Việc gửi dữ liệu điều khiển phải tuân thủ giao thức; một chuỗi chữ “GOAWAY” tùy ý không trở thành HTTP/2 GOAWAY frame hợp lệ.

Đặc biệt, HTTP/2 multiplex nhiều stream trên một kết nối; có thể cho stream cũ hoàn thành dù không nhận stream mới. WebSocket cũng có thể có trạng thái ứng dụng tồn tại lâu hơn socket; sau khi reconnect, client phải khôi phục authentication, subscription và thứ tự sự kiện cần thiết.

## 9. Rotation, TLS và tính đúng đắn của nghiệp vụ

### Kết nối mới có thể có trạng thái bảo mật mới

Luân chuyển kết nối là cơ hội thực hiện TCP/TLS handshake và xác thực lại, qua đó áp dụng certificate/cấu hình mới theo đường đi triển khai. Tuy nhiên:

- Rotation không đồng nghĩa tự động làm mới token nếu ứng dụng không kiểm tra hoặc cấp lại token.
- TLS session resumption có thể có ngữ nghĩa và cấu hình khác handshake đầy đủ; phải hiểu yêu cầu chính sách bảo mật thực tế.
- TLS 1.3 có cơ chế key update; việc quay vòng TCP connection không phải lựa chọn duy nhất để thay key.
- Mở quá nhiều kết nối mới cùng lúc có thể tăng chi phí crypto và làm EventLoop hoặc worker xử lý TLS quá tải.

### In-flight, retry và idempotency

Giả sử client gửi lệnh “chuyển tiền” ngay trước khi Channel cũ bị đóng. Server có thể đã ghi giao dịch thành công nhưng response chưa tới client. Sau reconnect, client **không được mặc định gửi lại lệnh như một tác vụ mới**, vì có thể tạo chuyển tiền trùng.

Phải phân biệt:

| Trạng thái request | Có thể hành động thế nào? |
|---|---|
| Chưa gửi và chưa được server nhận | Có thể điều phối lại, nếu chắc chắn chưa phát đi |
| Đã gửi nhưng chưa có ACK nghiệp vụ | Trạng thái **không chắc chắn**; tra cứu kết quả hoặc retry bằng idempotency key nếu protocol hỗ trợ |
| Đã có ACK nghiệp vụ cuối cùng | Ghi nhận kết quả; tránh thực hiện lại |
| Streaming đang dở | Khôi phục theo offset/checkpoint/resume token do giao thức hỗ trợ |

Nếu ứng dụng không hỗ trợ idempotency, sequence/ACK hoặc truy vấn trạng thái, **không có cách tổng quát** để rotation bảo đảm exactly-once trên mạng có lỗi. Cần thiết kế ngữ nghĩa nghiệp vụ trước khi tự động replay request.

## 10. Hạn chế tải khi nhiều kết nối đến tuổi nghỉ cùng lúc

Ngoài jitter, vận hành thực tế còn cần:

1. **Giới hạn số Channel đồng thời ở DRAINING:** tránh hàng nghìn request còn dở phải dùng chung tài nguyên khi migration.
2. **Giới hạn tốc độ connect/handshake:** một đợt rotation không được tiêu thụ hết CPU, connection pool của database hoặc quota upstream.
3. **Backpressure khi kết nối mới chưa READY:** xếp hàng nhỏ có giới hạn, trả lỗi có thể retry hoặc tạm ngừng nhận yêu cầu. Không đẩy vô hạn vào RAM.
4. **Hạn chế outbound buffer:** theo dõi `channel.isWritable()` và watermark, tránh tạo thêm phản hồi trên Channel đang nghẽn.
5. **Quản lý TLS và ByteBuf:** không giữ `ByteBuf` cũ sau khi Channel đóng; `retain()/release()` rõ ràng khi xử lý bất đồng bộ. Đóng nhiều Channel mà buffer không được giải phóng sẽ làm rò bộ nhớ trực tiếp.
6. **Một nguồn điều phối reconnect:** timeout heartbeat, age limit, peer close và lỗi I/O có thể xảy ra cùng lúc; dùng state machine để chỉ một đường xử lý thay mới.

**Không được chặn EventLoop** bằng `Thread.sleep`, `Future.get`, `ChannelFuture.sync()` hay phép chờ cho đến khi `inFlight == 0`. Sử dụng scheduled task, listener và callback trên `Channel.eventLoop()` để tiến qua trạng thái. Nếu drain cần chờ database hoặc external API, offload phần blocking sang executor có giới hạn hoặc client bất đồng bộ; EventLoop chỉ điều phối và phát/nhận I/O.

## 11. Giám sát và xác định ngưỡng phù hợp

Theo dõi riêng hiệu quả của rotation và mức độ ảnh hưởng đến client:

| Metric | Cách đọc |
|---|---|
| Phân phối tuổi kết nối tại thời điểm đóng | Xác minh chính sách tuổi và jitter thực tế |
| Số READY / DRAINING / CONNECTING | Nhận ra kết nối cũ bị kẹt hoặc thiếu kết nối sẵn sàng |
| Drain duration p50/p95/p99 và số hard close | Xác định grace quá ngắn hoặc tác vụ bị treo |
| In-flight lúc bắt đầu và kết thúc drain | Đo nguy cơ cắt ngang request |
| Reconnect rate, TLS handshake latency và lỗi auth | Phát hiện reconnect storm hoặc sai cấu hình |
| Kết nối mới thất bại và thời gian chuyển pool | Đánh giá chất lượng replacement trước cutover |
| Retry, duplicate rejection, request không rõ kết quả | Theo dõi rủi ro nghiệp vụ do mất phản hồi |
| EventLoop lag, queue executor, direct memory, writability | Phát hiện nghẽn tài nguyên khi migration |

Ví dụ cách phân tích: nếu `hard_close_count` cao, `in_flight_at_retire` lớn và response p99 gần vượt grace, cần điều chỉnh tuổi nghỉ sớm hơn, tăng grace hợp lý, giảm request dài hoặc hỗ trợ resume. Nếu hard close thấp nhưng TLS CPU tăng vọt theo chu kỳ, cần mở rộng jitter hoặc giới hạn handshake concurrency.

Nên phân biệt lý do đóng: `AGE_LIMIT`, `IDLE_TIMEOUT`, `HEARTBEAT_TIMEOUT`, `PEER_CLOSE`, `SERVER_SHUTDOWN`, `IO_ERROR`. Nếu gom mọi trường hợp thành “connection closed”, rất khó biết rotation đang hoạt động tốt hay đang tạo lỗi.

## 12. Chiến lược kiểm thử

### Unit test với EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra logic handler theo các mốc sự kiện mà không phải mở socket thật. Những tình huống quan trọng:

1. Tạo Channel, xác minh handler lập một age timer khi `channelActive`, ban đầu cờ `RETIRING` là false.
2. Kích hoạt scheduled task của mốc soft bằng môi trường kiểm soát thời gian hoặc thời hạn test đủ ngắn; xác minh chỉ có một `RetireRequested`, cờ `RETIRING` chuyển true.
3. Khi `inFlight == 0`, business handler đóng Channel sau khi hoàn tất frame điều khiển; timer hard close được hủy.
4. Khi còn request đang xử lý, Channel không đóng ngay ở soft retirement nhưng sẽ đóng ở hard deadline.
5. Gửi request mới sau khi DRAINING và xác minh protocol phản hồi đúng chính sách, không tăng số in-flight.
6. Cho Channel đóng trước hạn hoặc remove handler; xác minh timer được hủy và callback không tác động Channel đã nghỉ.
7. Kiểm tra nhiều Channel có jitter khác nhau và handler giữ state riêng, không bị rò trạng thái giữa kết nối.

Với bộ lập lịch của `EmbeddedChannel`, chọn API chạy pending/scheduled task đúng với phiên bản Netty và cách kiểm soát thời gian của test. Không dùng `Thread.sleep` để chờ phút thật trong unit test. Ví dụ mẫu chưa được chạy như một chương trình hoàn chỉnh trong bài học này; phần test phải bổ sung codec, business handler và state machine giao thức thực tế.

### Integration/load test

Kiểm thử có socket thực khi:

- Giả lập 1.000–10.000 client kết nối gần cùng lúc, xem jitter phân tán reconnect và mức handshake throughput.
- Triển khai rolling restart với LB/draining, xác minh instance cũ giải phóng kết nối đúng hạn.
- Để một request dài vượt `drainGrace`, quan sát hard close, retry và tính đúng đắn dữ liệu.
- Đưa client qua TLS, proxy, NAT và packet loss; quan sát event thực tế từ `channelInactive` và thời gian khôi phục.
- Tiêm lỗi kết nối mới không thể xác thực hoặc upstream hết quota, xác minh pool không đẩy traffic vào Channel chưa READY.
- Thử peer đóng bất ngờ khi đang drain, kiểm tra giải phóng buffer, timer và subscription.

Unit test có thể chứng minh logic state machine; chỉ integration test mới xác nhận đầy đủ timing TCP/TLS, hành vi LB và khả năng chịu tải trong môi trường thật.

## 13. Lỗi thường gặp khi triển khai

| Sai lầm | Hệ quả | Hướng sửa |
|---|---|---|
| Đặt `IdleStateHandler(60m, ...)` rồi gọi đó là max age | Channel có traffic không bao giờ bị luân chuyển | Dùng timer tính từ lúc active/ready |
| Mọi Channel hết hạn đúng một thời điểm | Reconnect và TLS spike | Thêm jitter, hạn chế handshake đồng thời |
| Đến max age thì `ctx.close()` ngay | Có thể làm rơi response còn đang xử lý | Soft drain + hard deadline |
| Đánh dấu DRAINING nhưng vẫn phân phối request mới | Old Channel không bao giờ cạn in-flight | Chặn request mới tại pool/protocol |
| Tắt `autoRead` trên mọi Channel đang drain | Có thể không nhận được ACK/PONG cần thiết | Phân loại frame và ngừng admission ở tầng ứng dụng |
| Chỉ kiểm tra `isActive()` để chọn pool connection | Chọn nhầm Channel già đang nghỉ | Kiểm tra state READY, health và capacity |
| Không hủy `ScheduledFuture` khi Channel đóng | Task giữ reference và callback muộn | Hủy ở `channelInactive` và `handlerRemoved` |
| Retry mọi request bị cắt | Lặp thao tác có side effect | Request ID, idempotency, truy vấn trạng thái |
| Quay vòng liên tục để chữa leak | Che dấu lỗi ByteBuf/tài nguyên | Đo memory và sửa retain/release gốc |
| Chờ drain bằng `Future.get()` trên EventLoop | EventLoop bị nghẽn, nhiều Channel cùng trễ | Dùng callback/listener và deadline bất đồng bộ |

## 14. Bài tập tình huống

Một gateway Netty phục vụ 8.000 thiết bị qua TCP/TLS, mỗi thiết bị giữ một Channel 24 giờ, nhận yêu cầu điều khiển và gửi telemetry. Gateway phải rolling deploy trong 15 phút mà không cắt các thao tác điều khiển đã được chấp nhận. Một số thao tác điều khiển có thể hoàn thành sau 90 giây.

Thiết kế chính sách rotation với các câu hỏi:

1. Bạn sẽ chọn tuổi soft, jitter và hard deadline thế nào để phân bố reconnect đủ đều nhưng vẫn hoàn tất việc chuyển khỏi instance cũ?
2. Khi gateway bắt đầu drain, làm sao cho phép telemetry/ACK của lệnh cũ tiếp tục đi qua mà không tiếp nhận lệnh điều khiển mới?
3. Nếu Channel mới đã TLS handshake nhưng chưa đăng ký lại subscription, có thể coi là READY và gửi request mới chưa?
4. Nếu client không nhận ACK của lệnh cũ trước hard close, có thể replay lệnh sau reconnect trong điều kiện nào?
5. Cần metric và bài kiểm thử nào để chứng minh kế hoạch không gây reconnect storm và không làm tăng duplicate command?

**Gợi ý:** thiết kế theo state machine; ngừng phân phối request mới trước khi đóng; chọn grace dựa trên thời gian xử lý dài nhất cho phép hoặc chuyển tác vụ sang cơ chế có thể resume; phát tín hiệu drain theo protocol; đặt quota kết nối/handshake; bảo vệ các lệnh có tác dụng phụ bằng idempotency key; không coi TLS connect xong là khôi phục xong session nghiệp vụ. Riêng rolling shutdown 15 phút cần kết hợp điều phối LB/readiness với draining ở mức Channel, chứ chỉ đặt một max age dài hàng giờ là chưa đủ.

## 15. Tổng kết kiến thức

Giới hạn tuổi kết nối giúp chủ động thay mới những Channel tồn tại lâu, còn luân chuyển kết nối giúp chuyển tải từ Channel cũ sang Channel mới theo thứ tự có kiểm soát. Trong Netty, cần lập lịch **soft retirement**, đánh dấu trạng thái **DRAINING**, ngừng nhận việc mới, theo dõi **in-flight**, đóng sớm khi đã hoàn tất hoặc đóng cưỡng bức tại **hard deadline**. Kết hợp jitter, backoff, backpressure, TLS/session recovery và các chỉ số quan sát để tránh reconnect storm.

Điều quyết định thành công không chỉ là đóng được socket đúng giờ, mà là **không làm gián đoạn sai ngữ nghĩa request/response và không khuếch đại lỗi khi kết nối mới thay thế kết nối cũ**. Vì vậy mọi bước chờ đợi phải bất đồng bộ trên EventLoop, còn việc retry, xác nhận và khôi phục phiên phải được xác định rõ ở tầng giao thức và nghiệp vụ.
