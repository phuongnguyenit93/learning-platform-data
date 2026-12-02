# Timeout, lỗi kết nối và trạng thái kết quả chưa xác định

> **Chương:** Nền tảng mạng  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Bối cảnh:** Client/server bất đồng bộ dùng Netty, đặc biệt là TCP, EventLoop, Channel, pipeline, ChannelFuture và chính sách xử lý lỗi.

Một ứng dụng mạng có thể gửi yêu cầu thành công nhưng không nhận được phản hồi. Điều đó **không đủ để khẳng định yêu cầu đã thất bại**: server có thể chưa thấy yêu cầu, đang xử lý, đã xử lý xong nhưng mất phản hồi, hoặc kết nối bị ngắt giữa chừng. Đây là vấn đề cơ bản khi thiết kế hệ thống phân tán, và xuất hiện trực tiếp trong các ứng dụng Netty.

Bài này giải thích cách đặt timeout đúng phạm vi, quan sát lỗi kết nối và phân biệt **kết quả được xác nhận** với **kết quả chưa xác định** (*unknown outcome*). Kiến thức này hỗ trợ việc xây dựng client/server Netty dùng EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; đồng thời liên hệ đến ByteBuf, backpressure, TLS, EmbeddedChannel và yêu cầu không chặn EventLoop.

## 1. Timeout là giới hạn thời gian chờ, không phải kết luận nghiệp vụ

Timeout diễn đạt rằng **một điều kiện mong đợi đã không được quan sát trước hạn**. Nó không tự chứng minh đối tác chưa thực hiện thao tác.

Ví dụ: client gửi lệnh chuyển 1.000.000 đồng, server ghi nhận giao dịch thành công rồi gửi phản hồi. Phản hồi bị mất do đường truyền ngắt ngay sau khi server commit. Client hết thời hạn chờ và báo timeout. Nếu client lập tức gửi lại lệnh như một giao dịch mới, người dùng có thể bị chuyển tiền hai lần.

Phân biệt ba nhóm trạng thái:

| Trạng thái | Có bằng chứng gì? | Hành động điển hình |
| --- | --- | --- |
| **SUCCESS đã xác nhận** | Nhận được phản hồi thành công hợp lệ, khớp mã yêu cầu | Trả kết quả, lưu dấu xác nhận |
| **FAILURE đã xác nhận** | Nhận được phản hồi thất bại có ý nghĩa từ phía xử lý, hoặc biết chắc yêu cầu chưa được gửi trong lần thử này | Phân loại lỗi và quyết định có thử lại không |
| **UNKNOWN / chưa xác định** | Không có xác nhận cuối cùng; yêu cầu có thể đã đi tới hoặc đã được xử lý | Tra cứu trạng thái bằng mã yêu cầu, hoặc retry an toàn bằng idempotency key |

Không được gom cả ba vào một kiểu ngoại lệ chung rồi tự động retry. Cần lưu riêng **lỗi truyền thông**, **trạng thái tiến độ**, **trạng thái nghiệp vụ cuối cùng** và **mức độ chắc chắn** của kết luận.

## 2. Có nhiều loại timeout trong cùng một kết nối

Một lời gọi API có thể trải qua tra cứu DNS, bắt tay TCP, bắt tay TLS, ghi yêu cầu, chờ phản hồi và giải mã thông điệp. Mỗi giai đoạn có giới hạn thời gian và cơ chế quan sát khác nhau.

| Loại timeout | Mục tiêu giới hạn | Cách tiếp cận trong Netty | Không được suy ra |
| --- | --- | --- | --- |
| **DNS/resolve timeout** | Thời gian phân giải hostname, nếu có | Đặt trong tổng deadline, quản lý resolver tùy triển khai | TCP đã kết nối |
| **Connect timeout** | Thời gian hoàn thành kết nối TCP | **ChannelOption.CONNECT_TIMEOUT_MILLIS** và kết quả **connectFuture** | Server ứng dụng đã nhận hoặc xử lý một request |
| **TLS handshake timeout** | Thời gian hoàn tất bắt tay TLS | **SslHandler** có cấu hình handshake timeout và handshake future | Giao thức ứng dụng đã xác thực/hoàn tất nghiệp vụ |
| **Write timeout** | Thời gian thao tác ghi outbound của Netty chưa hoàn tất | **WriteTimeoutHandler** khi chính sách cần | Peer đã đọc hoặc commit dữ liệu |
| **Read timeout** | Khoảng thời gian không quan sát dữ liệu inbound | **ReadTimeoutHandler** | Một yêu cầu cụ thể đã thất bại; lưu lượng khác có thể làm bộ đếm đọc được đặt lại |
| **Idle timeout** | Thời gian Channel không có đọc/ghi/hoặc cả hai | **IdleStateHandler**, xử lý **IdleStateEvent** theo chính sách | Kết nối chắc chắn đã chết |
| **Request/response deadline** | Tổng thời gian một yêu cầu được phép chờ phản hồi cuối | Lập lịch timeout cho từng request bằng **EventLoop.schedule** | Yêu cầu chưa được xử lý nếu quá hạn |
| **TCP keepalive / retransmission** | Phát hiện một số kiểu mất kết nối ở tầng TCP | Socket option và cơ chế hệ điều hành | Có SLA phản hồi ở tầng ứng dụng |

**Connect timeout** thường chỉ bao phủ việc thiết lập TCP, không nhất thiết bao phủ toàn bộ DNS, TLS và thời gian queue. **ReadTimeoutHandler** giới hạn thời gian im lặng của Channel, còn **request deadline** giới hạn một yêu cầu cụ thể; hai loại này khác nhau đáng kể trên kết nối có nhiều yêu cầu đồng thời.

Trong Netty 4.1, **ReadTimeoutHandler** và **WriteTimeoutHandler** có hành vi mặc định báo ngoại lệ timeout và đóng Channel khi timeout. **IdleStateHandler** phát sự kiện nhàn rỗi cho handler phía sau tự quyết định gửi heartbeat, log, hoặc đóng kênh. Nếu bạn cần xử lý timeout mà vẫn duy trì kết nối, hãy chọn và cấu hình handler theo hành vi thực tế mong muốn.

### Ví dụ về budget thời gian

Một thao tác có deadline đầu-cuối 2.000 ms có thể dùng một phần ngân sách cho DNS, connect, TLS, ghi và chờ kết quả. Nếu DNS mất 400 ms và connect mất 600 ms thì chỉ còn tối đa 1.000 ms cho các giai đoạn còn lại; không nên **tự cấp lại** 2.000 ms cho từng chặng nếu hợp đồng nói toàn bộ thao tác chỉ được mất 2.000 ms.

Lưu *deadline tuyệt đối* theo đồng hồ đơn điệu (chẳng hạn dựa trên **System.nanoTime()** trong một tiến trình) giúp tránh cộng dồn timeout qua các lần retry. Khi chuyển deadline giữa các máy, cân nhắc sai lệch đồng hồ; thường chuyển **thời lượng còn lại** và chính sách giới hạn thay vì giả định đồng hồ các máy đồng bộ tuyệt đối. Timer chạy trên EventLoop có thể được thực thi muộn nếu EventLoop đang quá tải; mốc 2.000 ms là giới hạn kỳ vọng theo chính sách, không phải cam kết timer chạy chính xác tới mili giây.

## 3. Các điểm lỗi trong vòng đời một yêu cầu

Một request TCP đi qua nhiều vùng trạng thái, mỗi vùng cho phép mức kết luận khác nhau:

~~~mermaid
flowchart TD
    A[Chưa có kết nối] --> B{Connect thành công?}
    B -- Không --> C[Không gửi request trên kết nối này]
    B -- Có --> D[Đóng gói và yêu cầu writeAndFlush]
    D --> E{Nhận phản hồi cuối hợp lệ?}
    E -- Thành công --> F[SUCCESS đã xác nhận]
    E -- Thất bại nghiệp vụ --> G[FAILURE đã xác nhận]
    E -- Timeout / mất kết nối --> H[UNKNOWN: cần đối soát]
    D --> I{Write/Channel lỗi?}
    I -- Có, không chứng minh chưa nhận --> H
~~~

Mũi tên **writeAndFlush → phản hồi** biểu diễn một tiến trình kéo dài; lỗi write có thể xảy ra trong khi nhiều byte đã được hệ điều hành nhận hoặc đã lên mạng. Vì thế, đối với thao tác gây tác dụng phụ, hãy xử lý thất bại ghi sau khi bắt đầu gửi như **có thể chưa xác định** nếu không có bằng chứng mạnh hơn.

### Những tình huống cần phân biệt

1. **Connect thất bại trước khi gửi request.** Ví dụ host từ chối cổng TCP hoặc connect timeout. Nếu đây là kênh mới và ứng dụng chưa gọi write cho request, request đó **chưa được gửi trên kênh này**. Có thể thử kết nối lại theo chính sách.
2. **WriteFuture báo thành công.** Thao tác outbound của Netty hoàn tất theo ngữ nghĩa của transport; đây **không phải** xác nhận server đã đọc byte, giải mã thông điệp hay commit giao dịch.
3. **WriteFuture báo lỗi sau khi đã yêu cầu ghi.** Có thể xảy ra lỗi khi đang đẩy dữ liệu ra mạng. Không mặc định suy ra server chưa từng nhìn thấy yêu cầu.
4. **Read timeout sau khi gửi.** Không có phản hồi trong thời hạn; có thể do server chậm, mạng mất gói, phản hồi bị thất lạc hoặc chính client không kịp xử lý.
5. **Channel đóng bất ngờ.** Client có thể nhận **channelInactive** hoặc ngoại lệ I/O. TCP FIN/RST không cho biết lệnh nghiệp vụ đã được xử lý hay chưa.
6. **Nhận phản hồi hợp lệ có correlation ID.** Đây là chứng cứ mạnh nhất ở phía client cho một kết quả ứng dụng; mức tin cậy còn phụ thuộc định nghĩa phản hồi của giao thức (ví dụ ACK “đã nhận vào hàng đợi” khác ACK “đã commit”).

Một lỗi TCP là thông tin về **đường truyền**. Kết quả của một thao tác như “trừ tiền”, “ghi đơn hàng”, “phát sự kiện” là thông tin về **nghiệp vụ**. Hai loại thông tin phải được mô hình hóa riêng.

## 4. Netty cung cấp tín hiệu nào?

### 4.1. ChannelFuture là kết quả thao tác I/O cục bộ

Các thao tác như **connect**, **bind**, **writeAndFlush** và **close** thường trả về **ChannelFuture**. Có thể đăng ký listener để xử lý khi thao tác hoàn tất:

~~~java
ChannelFuture connectFuture = bootstrap.connect("127.0.0.1", 9000);
connectFuture.addListener((ChannelFutureListener) future -> {
    if (future.isSuccess()) {
        Channel channel = future.channel();
        // Kết nối sẵn sàng; tiếp tục giao thức ứng dụng.
    } else {
        Throwable cause = future.cause();
        // Phân loại lỗi connect; request chưa được gửi trên Channel này.
    }
});
~~~

**future.isSuccess()** trong ví dụ trên nghĩa là thao tác kết nối hoàn tất thành công; nó không nói server đã sẵn sàng xử lý yêu cầu nghiệp vụ. Với write, future thành công cũng không phải ACK của ứng dụng. Muốn biết kết quả xử lý, cần **phản hồi ở tầng ứng dụng**, có thể gắn với mã request.

### 4.2. Handler theo dõi trạng thái kênh

- **channelActive**: kết nối/Channel active; bắt đầu trao đổi giao thức khi phù hợp.
- **channelInactive**: kênh không còn active; xử lý mọi yêu cầu còn pending theo mức chắc chắn hiện có.
- **exceptionCaught**: nơi quan sát các ngoại lệ được chuyển qua pipeline; cần log nguyên nhân và thực hiện chính sách dọn dẹp/đóng kênh.
- **userEventTriggered**: có thể nhận **IdleStateEvent**; timeout request riêng thường đi bằng timer riêng.
- **channelWritabilityChanged**: quan sát backpressure; kênh chưa writable cảnh báo nguy cơ tích tụ hàng đợi outbound.

Không phải mọi lỗi đều đến qua **exceptionCaught**. Lỗi **connect** còn nằm trên connect future; lỗi **write** phải được kiểm tra trên write future; timer tự lập lịch cần có đường xử lý riêng. Mỗi loại lỗi phải có đúng vị trí quan sát để tránh bỏ sót.

### 4.3. Dòng byte TCP và khung thông điệp

TCP là một **dòng byte**, không giữ ranh giới từng request. Client có thể gửi một thông điệp bằng nhiều write và server nhận trong nhiều read, hoặc nhiều thông điệp bị gộp trong một lượt đọc. Dùng codec có đóng khung, ví dụ **LineBasedFrameDecoder** hoặc **LengthFieldBasedFrameDecoder**, trước khi cố gắng gắn response với request.

Với UDP, datagram có ranh giới gói nhưng gói có thể mất, trùng hoặc đến sai thứ tự. Timeout chờ phản hồi UDP cũng tạo trạng thái UNKNOWN nếu giao thức chưa có ACK và quy tắc chống trùng tương ứng.

## 5. Ví dụ Netty: một request có deadline và kết quả UNKNOWN

Giả sử server giao tiếp qua TCP bằng giao thức dòng minh họa:

~~~text
Client -> REQ|<requestId>|<operation>\n
Server -> RESP|<requestId>|<result>\n
~~~

**requestId** dùng để ghép phản hồi với yêu cầu; với lệnh có tác dụng phụ, phía server cần dùng chính requestId (hoặc idempotency key riêng) để chống thực thi lặp. Ví dụ này minh họa **client Netty 4.1.x**; server cần thực sự hỗ trợ định dạng trên. Vì payload có dấu phân cách, mã minh họa chỉ phù hợp với các trường đầu vào đã được kiểm soát; hệ thống thực tế nên có schema rõ ràng, escape hoặc codec nhị phân.

Trong hệ thống có retry và multiplexing, nên phân biệt **correlation ID** dành cho từng lần gửi với **idempotency key** ổn định của cùng một ý định nghiệp vụ. Mẫu tối giản bên dưới dùng một requestId để minh họa; không tái sử dụng mã này trên cùng Channel sau khi đã timeout vì response cũ có thể đến muộn và bị ghép nhầm với lần gửi mới.

Client lưu các request đang chờ trong handler của **một Channel**. Mọi thao tác trên map pending được đưa về **cùng EventLoop** để tránh tranh chấp trạng thái. Không gọi **sync()**, **await()**, hay **Thread.sleep()** trong callback.

~~~java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.*;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;
import io.netty.handler.timeout.IdleStateHandler;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;

public final class TimeoutAwareNettyClient {
    static final class UnknownOutcomeException extends RuntimeException {
        UnknownOutcomeException(String message) {
            super(message);
        }
    }

    // Mỗi ClientHandler thuộc về đúng một Channel.
    static final class ClientHandler extends SimpleChannelInboundHandler<String> {
        private static final class Pending {
            final CompletableFuture<String> result;
            ScheduledFuture<?> timer;

            Pending(CompletableFuture<String> result) {
                this.result = result;
            }
        }

        private final Map<String, Pending> pending = new HashMap<>();

        CompletableFuture<String> send(
                Channel channel, String requestId, String operation,
                long timeoutMillis) {

            CompletableFuture<String> result = new CompletableFuture<>();
            if (timeoutMillis <= 0) {
                result.completeExceptionally(
                    new IllegalArgumentException("timeoutMillis phải > 0"));
                return result;
            }

            channel.eventLoop().execute(() -> {
                if (!channel.isActive()) {
                    // Chưa ghi request trên kênh này.
                    result.completeExceptionally(
                        new IllegalStateException("Channel chưa active"));
                    return;
                }
                if (pending.containsKey(requestId)) {
                    result.completeExceptionally(
                        new IllegalArgumentException("requestId đang được dùng"));
                    return;
                }

                Pending entry = new Pending(result);
                pending.put(requestId, entry);

                entry.timer = channel.eventLoop().schedule(
                    () -> finishUnknown(requestId, "Quá deadline phản hồi"),
                    timeoutMillis, TimeUnit.MILLISECONDS);

                channel.writeAndFlush(
                    "REQ|" + requestId + "|" + operation + "\n"
                ).addListener((ChannelFutureListener) future -> {
                    if (!future.isSuccess()) {
                        // Lỗi ghi KHÔNG đủ chứng minh server chưa xử lý.
                        finishUnknown(requestId, "WriteFuture thất bại: "
                            + future.cause());
                    }
                });
            });
            return result;
        }

        private void finishUnknown(String requestId, String reason) {
            Pending entry = pending.remove(requestId);
            if (entry != null) {
                entry.timer.cancel(false);
                entry.result.completeExceptionally(
                    new UnknownOutcomeException(reason));
            }
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String frame) {
            // Phản hồi dạng RESP|id|result, decoder đã bỏ ký tự xuống dòng.
            if (!frame.startsWith("RESP|")) {
                return; // Sản phẩm thực tế cần policy cho frame không hợp lệ.
            }
            int separator = frame.indexOf('|', 5);
            if (separator < 0) {
                return;
            }
            String requestId = frame.substring(5, separator);
            String value = frame.substring(separator + 1);

            Pending entry = pending.remove(requestId);
            if (entry != null) {
                entry.timer.cancel(false);
                entry.result.complete(value);
            }
            // Phản hồi đến muộn hoặc không còn pending: bỏ qua/ghi metric.
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            for (String id : new ArrayList<>(pending.keySet())) {
                finishUnknown(id, "Kết nối đóng trước khi có phản hồi");
            }
            ctx.fireChannelInactive();
        }

        @Override
        public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
            if (event instanceof IdleStateEvent) {
                IdleStateEvent idle = (IdleStateEvent) event;
                if (idle.state() == IdleState.READER_IDLE) {
                    System.err.println("Không có dữ liệu inbound gần đây");
                    // Ứng dụng có thể gửi heartbeat hoặc chủ động đóng.
                }
            }
            ctx.fireUserEventTriggered(event);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
            cause.printStackTrace();
            ctx.close(); // channelInactive sẽ kết thúc các pending request.
        }
    }

    public static void main(String[] args) {
        EventLoopGroup group = new NioEventLoopGroup(1);
        ClientHandler handler = new ClientHandler();

        Bootstrap client = new Bootstrap()
            .group(group)
            .channel(NioSocketChannel.class)
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
            .handler(new ChannelInitializer<SocketChannel>() {
                @Override
                protected void initChannel(SocketChannel ch) {
                    ch.pipeline()
                        .addLast(new LineBasedFrameDecoder(8192))
                        .addLast(new StringDecoder(StandardCharsets.UTF_8))
                        .addLast(new StringEncoder(StandardCharsets.UTF_8))
                        .addLast(new IdleStateHandler(
                            15, 0, 0, TimeUnit.SECONDS))
                        .addLast(handler);
                }
            });

        client.connect("127.0.0.1", 9000)
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    System.err.println("Không kết nối được: " + future.cause());
                    group.shutdownGracefully();
                    return;
                }

                Channel ch = future.channel();
                String id = UUID.randomUUID().toString();
                handler.send(ch, id, "GET_ACCOUNT", 2000)
                    .whenComplete((reply, error) -> {
                        if (error instanceof UnknownOutcomeException) {
                            System.err.println("UNKNOWN, cần đối soát: " + error);
                        } else if (error != null) {
                            System.err.println("Lỗi cục bộ trước gửi: " + error);
                        } else {
                            System.out.println("Phản hồi: " + reply);
                        }
                        ch.close();
                        group.shutdownGracefully();
                    });
            });
    }
}
~~~

### Phân tích các quyết định trong mã

1. **CONNECT_TIMEOUT_MILLIS** bảo vệ giai đoạn thiết lập TCP. Connect future được kiểm tra riêng; lỗi trước khi gửi request trên kênh này không đồng nghĩa với một request trước đó đã thất bại.
2. **LineBasedFrameDecoder** đảm bảo handler nhìn thấy một response nguyên vẹn theo dòng thay vì các mảnh byte tùy ý. Giới hạn 8.192 byte bảo vệ khỏi frame quá dài.
3. **IdleStateHandler** chỉ thông báo không có inbound trong khoảng 15 giây; **deadline 2 giây** trong **send** mới quyết định request này đã quá thời gian chờ.
4. **EventLoop.schedule** cùng với map **pending** gắn requestId với timer và future kết quả. Nếu response đến trước hạn, hủy timer và hoàn thành future; nếu timeout xảy ra trước, đánh dấu UNKNOWN.
5. **channelInactive** xử lý mọi request còn chờ; một lần reconnect sau đó phải có logic khôi phục/đối soát riêng.
6. **WriteFuture** được quan sát qua listener, không chặn EventLoop. Khi thất bại, mã dùng UNKNOWN vì thời điểm thực tế phía server nhìn thấy dữ liệu không được chứng minh.
7. Response đến sau deadline không tự ý hoàn thành request đã báo timeout. Hệ thống thực tế có thể ghi nhận response muộn để đối soát, nhưng cần hợp đồng rõ với caller.

Trong mã, mốc 2 giây bắt đầu khi request được đăng ký vào EventLoop, sau bước connect. Nếu yêu cầu SLA đầu-cuối (gồm cả DNS, TCP connect và TLS), caller cần tính deadline từ trước khi kết nối và truyền phần thời gian còn lại cho từng bước.

Mẫu này tập trung vào **phân loại timeout và tính bất đồng bộ**. Nó chưa xử lý đầy đủ hủy thao tác từ caller, hàng đợi giới hạn, reconnect, yêu cầu trên nhiều Channel, phân quyền, chống message giả, TLS, hoặc đóng bộ tài nguyên khi event executor đã bị shutdown. **Không dùng nguyên mã để gửi giao dịch tài chính**; phải kết hợp server idempotency và protocol xác nhận bền vững.

## 6. Retry thế nào để không gây tác dụng phụ hai lần?

Khi một request chuyển sang UNKNOWN, retry không tự động an toàn. Cần xác định loại thao tác:

| Ví dụ thao tác | Tính chất | Chiến lược thường phù hợp |
| --- | --- | --- |
| Đọc số dư hoặc lấy cấu hình | Thường là truy vấn không có tác dụng phụ | Có thể retry có giới hạn khi lỗi tạm thời; cân nhắc độ nhất quán |
| Ghi cùng một giá trị tuyệt đối | Có thể thiết kế idempotent theo trạng thái đích | Retry với cùng điều kiện/version hoặc mã yêu cầu |
| Tăng bộ đếm một đơn vị | Không idempotent nếu phát lại nguyên lệnh | Dùng operation ID và chống trùng tại server |
| Tạo đơn hàng, chuyển tiền, gửi email | Có tác dụng phụ; retry ngây thơ dễ tạo bản sao | Idempotency key bền vững + truy vấn trạng thái/đối soát |
| Xử lý bản tin trong hệ thống có thứ tự nghiêm ngặt | Có thể phụ thuộc các thao tác trước | Phục hồi thứ tự, sequence number và trạng thái phiên |

**Idempotency** nghĩa là lặp lại cùng một yêu cầu có cùng khóa không làm phát sinh thêm tác dụng phụ vượt quá một lần theo hợp đồng. Một idempotency key chỉ hiệu quả khi server thực sự thực thi quy tắc chống trùng. Một thiết kế thường gặp:

1. Client tạo **requestId** duy nhất cho *ý định nghiệp vụ*, lưu bền vững khi cần; giữ nguyên key cho các lần retry của cùng ý định.
2. Server kiểm tra key trong kho dữ liệu có ràng buộc duy nhất; nếu đã hoàn tất, trả lại kết quả đã lưu thay vì thực hiện lại.
3. Nếu key đang được xử lý, server trả trạng thái đang chạy hoặc cho client tra cứu sau; cần định nghĩa hành vi khi request trùng đến đồng thời.
4. Việc ghi dấu key, trạng thái kết quả và tác dụng phụ phải được điều phối nguyên tử khi có thể (ví dụ trong cùng transaction), hoặc dùng quy trình phục hồi bền vững khi thao tác đi qua hệ thống ngoài.
5. Kho lưu idempotency phải có **TTL/retention** đủ dài so với thời gian retry; hết hạn khóa sớm có thể làm thao tác cũ bị thực hiện lần hai.

~~~mermaid
sequenceDiagram
    participant C as Client Netty
    participant S as Server
    participant D as Kho trạng thái
    C->>S: REQ(id=abc, tạo đơn)
    S->>D: Lưu abc và đơn hàng (transaction)
    D-->>S: Commit thành công
    S--xC: RESP(id=abc, đơn đã tạo) bị mất
    Note over C: Hết deadline: UNKNOWN
    C->>S: Truy vấn trạng thái abc / retry với abc
    S->>D: Tra cứu abc
    D-->>S: Đã hoàn tất; orderId=42
    S-->>C: Kết quả cũ; orderId=42
~~~

Ví dụ minh họa một triển khai có khả năng tra cứu kết quả bền vững. Giao thức ở mục trước chỉ có dạng REQ/RESP; để hỗ trợ đối soát thực tế, cần **định nghĩa thêm thao tác GET_STATUS** hoặc API trạng thái phù hợp. “Exactly once” ở tầng nghiệp vụ không xuất hiện chỉ vì Netty gửi thành công hoặc TCP giao byte có thứ tự.

### Backoff, giới hạn lần thử và circuit breaker

Với lỗi có thể retry, đặt **số lần thử tối đa**, **deadline tổng**, **exponential backoff kèm jitter** và khả năng **ngừng thử** khi downstream quá tải. Ví dụ các khoảng đợi 100 ms, 200 ms, 400 ms được làm ngẫu nhiên trong biên thích hợp sẽ giảm nguy cơ nhiều client cùng gửi lại một lúc.

Tránh retry ngay trong **exceptionCaught** bằng một vòng lặp bận. Dùng scheduler hoặc thành phần retry chuyên dụng; kiểm tra deadline tổng trước mỗi lần thử. Nếu có hàng đợi outbound tồn đọng và **Channel.isWritable()** đang false, phát thêm bản sao yêu cầu có thể làm tăng áp lực bộ nhớ và gia tăng timeout dây chuyền. Không nên tự retry lệnh gây tác dụng phụ khi chưa có cơ chế chống trùng hoặc hướng dẫn người dùng kiểm tra trạng thái.

## 7. Lỗi kết nối và quản lý vòng đời Channel

### TCP FIN, RST và kết nối nửa mở

- **FIN** thể hiện một chiều truyền dữ liệu TCP đang được đóng bình thường; ứng dụng cần quản lý vòng đời Channel và hoàn tất/dọn dẹp yêu cầu pending.
- **RST** biểu thị kết nối bị reset; có thể gặp ngoại lệ đọc/ghi hoặc đóng Channel, nhưng không khẳng định ứng dụng phía xa đã xử lý gì.
- **Half-open connection** xảy ra khi một phía mất kết nối mà phía kia chưa phát hiện (ví dụ mất điện hoặc đứt mạng). **SO_KEEPALIVE** của TCP có thể hỗ trợ phát hiện trong một số điều kiện, nhưng thời gian mặc định của hệ điều hành thường không phù hợp SLA API ngắn.
- **Heartbeat ứng dụng** giúp kiểm tra tiến độ của phiên, song việc trả lời heartbeat không chứng minh request nghiệp vụ cụ thể đã commit.

Với TLS, handshake thất bại cần được phân loại trước khi gửi dữ liệu ứng dụng, và các lỗi SSL/TLS khi phiên đã hoạt động cũng có thể làm các request đang chờ rơi vào UNKNOWN. Đặt **SslHandler** đúng thứ tự trong pipeline để mã hóa/giải mã, quản lý handshake deadline và không thực hiện I/O chặn trong callback.

### Bảng xử lý các tín hiệu điển hình

| Tín hiệu | Quan sát ở đâu? | Cách diễn giải an toàn |
| --- | --- | --- |
| Connect refused hoặc connect timeout | Listener của connect future | Không gửi request qua lần kết nối chưa thành công này |
| Write future thất bại | Listener của write future | Kiểm tra lỗi transport; nếu đã yêu cầu ghi một lệnh gây side effect thì cần coi có thể UNKNOWN |
| ReadTimeoutException | Pipeline nếu dùng ReadTimeoutHandler | Channel im lặng quá giới hạn; không đủ xác định kết quả request |
| WriteTimeoutException | Pipeline nếu dùng WriteTimeoutHandler | Write chưa hoàn tất đúng hạn; không đủ xác định peer có nhận phần dữ liệu hay không |
| IdleStateEvent | userEventTriggered | Kênh nhàn rỗi theo điều kiện theo dõi; ứng dụng quyết định heartbeat/đóng |
| channelInactive | Handler inbound | Dọn dẹp trạng thái Channel; phân loại lại toàn bộ request pending |
| Response hợp lệ khớp requestId | Handler inbound sau codec | Hoàn thành request theo ngữ nghĩa phản hồi của ứng dụng |

Luôn kiểm tra **cause** thực tế khi có lỗi: mất kết nối, từ chối kết nối, đóng cục bộ, decoder lỗi, timeout hay handshake lỗi cần cách điều tra khác nhau. Tuy nhiên, **thông báo ngoại lệ không thay thế được bằng chứng về commit ở server**.

## 8. Quản lý bộ nhớ và độ trễ dưới tải cao

Tình trạng timeout hàng loạt có thể đến từ chính client: EventLoop bị chặn, hàng đợi xử lý dài, bộ đệm outbound đầy hoặc GC pause lớn. Vì vậy, tăng timeout vô hạn có thể che khuất lỗi gốc.

Với Netty:

- Không gọi **Future.sync()/await()**, truy vấn database đồng bộ, **Thread.sleep()** hay tác vụ CPU nặng trên EventLoop; chuyển công việc chặn sang executor có giới hạn và trả kết quả bất đồng bộ.
- Với **ByteBuf** có reference counting, xác định ai sở hữu buffer sau khi gửi hoặc chuyển tiếp. Tránh giữ ByteBuf sau khi đã **release()**; nếu cần dùng sau callback của **SimpleChannelInboundHandler**, phải quản lý **retain()/release()** hoặc sao chép dữ liệu phù hợp.
- Dùng **WriteBufferWaterMark**, **channelWritabilityChanged** và **Channel.isWritable()** để điều tiết nguồn tạo bản tin. Deadline cho request phải tính cả thời gian chờ trong queue, nếu SLA quy định đầu-cuối.
- Giới hạn số pending request, kích thước frame và số lượng kết nối. Nếu map pending hoặc hàng đợi tăng vô hạn, sự cố client chậm có thể biến thành cạn bộ nhớ.
- Gắn correlation ID trên log client/server, phân biệt **connect latency**, **write latency**, **response latency**, **timeout count**, **in-flight count**, **late response count**, **retry count** và **unknown outcome count**.

Khả năng xử lý nhiều kết nối nhờ EventLoop chỉ có ý nghĩa khi callback ngắn và hệ thống kiểm soát lượng công việc đang chờ.

## 9. Kiểm thử lỗi và kết quả chưa xác định

Không chỉ kiểm thử “kết nối thành công và nhận phản hồi”, hãy chủ động tạo các trường hợp thất bại:

| Kịch bản kiểm thử | Kết quả client mong đợi | Điều cần khẳng định |
| --- | --- | --- |
| Server không lắng nghe trước connect | Connect future thất bại | Không tạo pending request hoặc thực hiện business retry ngoài ý muốn |
| Server lắng nghe nhưng không trả lời | Request deadline hết hạn → UNKNOWN | Timer giải phóng pending; EventLoop vẫn xử lý các Channel khác |
| Server xử lý xong nhưng bỏ phản hồi | UNKNOWN rồi tra cứu được kết quả | Retry cùng idempotency key không tạo tác dụng phụ mới |
| Response đến sau deadline | Vẫn giữ trạng thái timeout đã trả cho caller | Không hoàn thành future hai lần; có metric response muộn |
| Server đóng socket trong lúc có pending | channelInactive → UNKNOWN | Mọi pending được kết thúc/dọn dẹp |
| Nhiều request trên cùng kết nối, response đảo thứ tự | Mỗi request được khớp đúng response | Không dựa vào thứ tự gửi khi giao thức cho phép multiplexing |
| Client gửi nhanh, server đọc chậm | Hàng đợi outbound tăng và writable thay đổi | Có chính sách backpressure và giới hạn bộ nhớ |
| Tác vụ handler chặn EventLoop | Deadline/độ trễ tăng bất thường | Phát hiện và chuyển phần blocking ra executor |

**EmbeddedChannel** thích hợp kiểm tra handler, codec, việc giải phóng ByteBuf và cách phản ứng với sự kiện inbound/outbound trong bộ nhớ. Với timer, cần kiểm soát thời gian mô phỏng và các tác vụ đã lập lịch theo API test đang dùng. Để kiểm tra kết nối TCP, mất kết nối, TLS và backpressure end-to-end, cần bổ sung integration test với server thật hoặc môi trường có khả năng tiêm lỗi mạng.

### Câu hỏi tự đánh giá

1. **connectFuture.isSuccess()** và **writeFuture.isSuccess()** xác nhận điều gì? Chúng chưa xác nhận điều gì?
2. Server đã commit một giao dịch nhưng phản hồi bị mất. Vì sao lỗi phía client phải được gắn nhãn UNKNOWN?
3. Trên một kết nối có nhiều request đang chạy, vì sao chỉ dùng **ReadTimeoutHandler** không thay thế được deadline theo requestId?
4. Khi client retry cùng idempotency key, server cần những quy tắc lưu trữ và đồng bộ nào để hạn chế thực thi trùng?
5. Nếu EventLoop bị block 5 giây, timer 2 giây có còn chạy đúng lúc không? Cần theo dõi metric nào?
6. Với giao thức UDP, điều gì thay đổi về khả năng phát hiện gói mất, trùng và đảo thứ tự?

**Điểm cần ghi nhớ:** Timeout chỉ cho biết **thiếu xác nhận trong thời gian cho phép**. Lỗi TCP, ChannelFuture và các handler timeout hỗ trợ quan sát đường truyền, còn kết quả nghiệp vụ cần được chứng minh bằng protocol phản hồi, correlation ID, idempotency và cơ chế đối soát. Khi không có chứng cứ đầy đủ, hãy duy trì trạng thái **UNKNOWN** và phục hồi theo chính sách an toàn.
