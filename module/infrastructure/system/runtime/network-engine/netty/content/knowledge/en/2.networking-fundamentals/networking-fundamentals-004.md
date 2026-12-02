# Kết nối TCP, đóng một chiều và đóng toàn bộ

TCP tạo một kết nối **hai chiều** giữa hai đầu socket, thường được nhận diện bởi cặp địa chỉ IP và cổng ở mỗi phía. Sau khi kết nối được thiết lập, cả client lẫn server đều có thể **gửi và nhận đồng thời** trên cùng kết nối. Hiểu rõ việc mở kết nối, kết thúc một chiều bằng FIN và đóng toàn bộ kết nối giúp lập trình viên Netty thiết kế đúng vòng đời `Channel`, xử lý EOF, tránh mất phản hồi và không giữ socket ở trạng thái chờ vô hạn.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, nội dung này là nền tảng để xây dựng client/server bất đồng bộ với `EventLoop`, `Channel` và pipeline handler; nó cũng liên quan trực tiếp tới quản lý `ByteBuf`, backpressure, TLS và cách kiểm thử bằng `EmbeddedChannel`.

## 1. Kết nối TCP bắt đầu như thế nào?

TCP là giao thức **hướng kết nối**. Thông thường, quá trình bắt tay ba bước (three-way handshake) diễn ra trước khi ứng dụng trao đổi dữ liệu:

~~~text
Client                                   Server
CLOSED                                   LISTEN
   |                                        |
   |  SYN, seq=x                            |
   |--------------------------------------->|
   |                         SYN+ACK, seq=y, ack=x+1
   |<---------------------------------------|
   |  ACK, ack=y+1                          |
   |--------------------------------------->|
ESTABLISHED                             ESTABLISHED
   |                                        |
   |<------ Luồng byte hai chiều ---------->|
~~~

- **Server** tạo socket lắng nghe qua `bind`/`listen`; kết nối mới được `accept` thành một socket riêng.
- **Client** gọi `connect` đến địa chỉ/cổng của server; khi bắt tay TCP hoàn thành, kết nối bước vào trạng thái `ESTABLISHED`.
- **TCP giữ thứ tự byte theo từng chiều**, nhưng không giữ ranh giới giữa các lần `write` của ứng dụng. Mỗi chiều là một luồng byte độc lập.

Với Netty, `ServerBootstrap.bind(...)` khởi động đầu lắng nghe, còn `Bootstrap.connect(...)` tạo kết nối phía client. Các thao tác này trả về `ChannelFuture`; nên đăng ký listener để biết thành công hoặc thất bại. **Kết nối TCP thành công không đồng nghĩa ứng dụng đã xác thực, hoàn tất TLS handshake hoặc sẵn sàng xử lý nghiệp vụ.** Những bước đó cần được theo dõi riêng.

## 2. Một kết nối TCP có hai chiều độc lập

Hình dung kết nối TCP như **hai luồng byte** chạy song song:

~~~text
                     KẾT NỐI TCP
                 ┌────────────────────┐
Client           │                    │           Server
  write() ───────┼──── byte A → B ────┼───────> read()
  read()  <──────┼──── byte B → A ────┼──────── write()
                 │                    │
                 └────────────────────┘
~~~

Client có thể ngừng gửi mà vẫn đợi server phản hồi. Server có thể nhận hết request trước khi gửi một response dài. Vì hai chiều độc lập, phải phân biệt rõ **dừng ghi ở một phía** với **đóng toàn bộ kết nối**.

| Hành động | Chiều client → server | Chiều server → client | Ý nghĩa |
| --- | --- | --- | --- |
| Kết nối đang mở | Gửi được | Gửi được | Trạng thái full-duplex thông thường |
| Client `shutdownOutput()` | Client đã kết thúc gửi | Server vẫn gửi được | Client đóng **một chiều ghi**; phía server nhận EOF sau khi đọc hết byte trước FIN |
| Server cũng kết thúc ghi | Không gửi thêm | Không gửi thêm | Hai chiều đều kết thúc theo cách có thứ tự |
| Một bên đóng `Channel` hoàn toàn | Ứng dụng phía đó ngừng gửi | Ứng dụng phía đó ngừng nhận | Socket/transport phía đó bị đóng; hành vi truyền dữ liệu tồn đọng còn tùy cách đóng và trạng thái hệ điều hành |
| RST từ TCP | Trao đổi bị gián đoạn | Trao đổi bị gián đoạn | Kết nối bị hủy đột ngột, không có chuỗi kết thúc FIN thông thường |

Một lời gọi `writeAndFlush()` **không** mang nghĩa “đã gửi hết nội dung của cả kết nối”. Ngược lại, sự kiện `channelReadComplete()` chỉ cho biết một chu kỳ đọc của Netty đã kết thúc, **không** phải EOF.

## 3. Đóng một chiều (TCP half-close) bằng FIN

TCP hỗ trợ **half-close**: một đầu gửi FIN để thông báo “tôi sẽ không gửi byte nào thêm theo chiều này”. FIN được xếp theo thứ tự sau các byte đã gửi trong cùng luồng. Phía nhận đọc hết dữ liệu đứng trước FIN rồi quan sát **EOF** trên chiều nhận; phía đó vẫn có thể gửi dữ liệu về chiều ngược lại.

Ví dụ client gửi yêu cầu, thông báo hết request bằng half-close, sau đó tiếp tục nhận phản hồi:

~~~text
Client                                      Server
  |                                           |
  |-------- request bytes ------------------->|  đọc request
  |-------- FIN (shutdownOutput) ------------>|  nhận EOF chiều vào
  |                                           |  xử lý request
  |<---------------- response bytes ----------|  vẫn ghi được
  |<---------------- FIN ---------------------|  server kết thúc ghi
  |                                           |
Client đọc đến EOF, sau đó kết nối được giải phóng
~~~

Ở đây, **FIN không đồng nghĩa toàn bộ kết nối bị đóng ngay lập tức**. Client đã hết khả năng gửi byte ứng dụng theo chiều đi, nhưng vẫn có thể nhận response. Đây là mẫu hữu ích cho giao thức “**một request kết thúc bằng EOF, một response rồi đóng**”.

Các điểm cần nhớ:

1. Gửi FIN là thao tác lên **chiều ghi cục bộ**. `shutdownOutput()` phía client không đồng nghĩa `shutdownInput()` phía server đã xảy ra ngay tại thời điểm gọi; FIN cần được truyền đến peer và được TCP xử lý.
2. Khi đã `shutdownOutput()` thành công, **không ghi thêm** trên cùng chiều đó. Nếu cần trao đổi nhiều request/response trong một kết nối, phải chọn framing (length-prefix, delimiter, v.v.) thay vì lấy EOF làm ranh giới từng request.
3. FIN được gửi sau các byte đã được xếp hàng theo thứ tự; nhưng cần bảo đảm các thao tác ghi bất đồng bộ đã hoàn tất/flush trước khi chủ động half-close ở tầng ứng dụng.
4. Peer gửi FIN chỉ có nghĩa **peer đã hết dữ liệu gửi theo chiều đó**. Nó không chứng minh peer đã đọc toàn bộ response phía ngược lại.
5. Nếu một phía không bao giờ gửi FIN/đóng nốt chiều còn lại, tài nguyên có thể bị giữ lâu. Ứng dụng cần có chính sách kết thúc phiên và timeout phù hợp.

### Những trạng thái TCP liên quan đến FIN

Một lần đóng kết nối có thứ tự thông thường trải qua các trạng thái như sau (giả sử client chủ động đóng trước):

| Bên | Một số trạng thái | Giải thích |
| --- | --- | --- |
| Client | `FIN_WAIT_1` → `FIN_WAIT_2` | Đã gửi FIN; chờ ACK cho FIN rồi chờ FIN của server |
| Server | `CLOSE_WAIT` | Đã nhận FIN của client; hệ điều hành đợi ứng dụng đóng chiều ghi còn lại |
| Server | `LAST_ACK` | Server đã gửi FIN; chờ ACK cuối của client |
| Client | `TIME_WAIT` | Sau khi nhận FIN và ACK lại, giữ trạng thái một thời gian để xử lý các segment cũ/ACK lặp |

Đây là **trình tự điển hình**, không phải sơ đồ duy nhất: TCP còn có đóng đồng thời và các nhánh khác. `TIME_WAIT` thường là hành vi bình thường của phía chủ động kết thúc; ngược lại, nhiều socket tồn tại lâu ở `CLOSE_WAIT` có thể gợi ý ứng dụng đã thấy peer đóng đầu vào nhưng chưa tự dọn kết nối phía mình.

## 4. Đóng toàn bộ kết nối và RST khác FIN ở đâu?

Về mặt TCP, hai chiều kết thúc có thứ tự khi **mỗi chiều đều có FIN**. Về mặt ứng dụng, lệnh “đóng socket” làm tài nguyên cục bộ không còn được phép đọc/ghi tiếp. Hai góc nhìn này liên quan nhau nhưng không thể đồng nhất từng bước máy trạng thái TCP với một callback của Netty.

- **Graceful close theo nghĩa ứng dụng:** Gửi phản hồi cuối cùng, đợi write/flush hoàn tất, rồi đóng `Channel`. Mẫu thường dùng là `ctx.writeAndFlush(response).addListener(ChannelFutureListener.CLOSE)`.
- **Half-close:** Chỉ gọi `shutdownOutput()` để thông báo hết byte gửi nhưng vẫn tiếp tục nhận.
- **Abrupt termination:** Một đầu hoặc mạng có thể hủy kết nối khiến peer nhận RST hoặc lỗi I/O. Không nên trông đợi response còn trong bộ đệm sẽ đến nơi trong tình huống này.

RST thường được xem như một dấu hiệu đóng đột ngột; không được dựa vào nó để phân định ranh giới thông điệp. Tương tự, `writeAndFlush()` thành công chỉ phản ánh kết quả thao tác ghi ở phía Netty/transport, **không** xác nhận peer đã xử lý nội dung nghiệp vụ. Muốn xác nhận nghiệp vụ đã xử lý, cần phản hồi/ACK ở **tầng ứng dụng**.

## 5. Ánh xạ sang API Netty

Trong Netty 4.x, `io.netty.channel.socket.SocketChannel` hỗ trợ các thao tác hai chiều thông qua giao diện `DuplexChannel`. Tập API liên quan:

| Netty API / event | Khi nào dùng | Điều cần lưu ý |
| --- | --- | --- |
| `channel.writeAndFlush(msg)` | Gửi dữ liệu và flush outbound | Trả về `ChannelFuture`; nên xử lý lỗi gửi |
| `socketChannel.shutdownOutput()` | Chủ động đóng chiều ghi bằng half-close | Không tiếp tục ghi; vẫn có thể nhận |
| `socketChannel.shutdownInput()` | Chủ động ngừng chiều đọc cục bộ | Khác với việc **peer** gửi FIN; không phải cách báo hết request cho peer |
| `channel.close()` | Đóng transport/Channel ở cả hai chiều | Từ thời điểm đóng, ứng dụng không thể đọc/ghi thêm |
| `channel.closeFuture()` | Theo dõi khi Channel đóng hẳn | Không phải tín hiệu riêng cho một chiều bị đóng |
| `ChannelOption.ALLOW_HALF_CLOSURE` | Cho phép xử lý EOF đầu vào mà chưa tự đóng toàn Channel | Cần bật ở socket nhận nếu muốn tiếp tục gửi sau khi peer FIN |
| `ChannelInputShutdownEvent` | Thông báo đầu vào đã shutdown khi half-closure được bật | Nhận qua `userEventTriggered(...)` |
| `channelInactive(...)` | Channel không còn hoạt động | Khác với event đầu vào half-closed |
| `exceptionCaught(...)` | Xử lý lỗi khi đọc/ghi, giải mã và các lỗi khác | Cần chính sách đóng và ghi log phù hợp |

**Mấu chốt khi dùng Netty:** Ở nhiều TCP transport của Netty, `ALLOW_HALF_CLOSURE` mặc định tắt. Khi peer gửi FIN, Netty có thể đóng cả `Channel` thay vì giữ chiều ghi còn hoạt động. Nếu giao thức của bạn dùng FIN để kết thúc request nhưng server vẫn phải gửi response, hãy bật `ChannelOption.ALLOW_HALF_CLOSURE` trên **child channel** ở phía server.

### Nhận FIN từ peer bằng `userEventTriggered`

Ví dụ server áp dụng giao thức đơn giản: **client gửi tối đa 64 KiB UTF-8, half-close chiều gửi, server đáp lại `ACK: ...` rồi đóng kết nối**. Server gom byte cho đến khi nhận EOF. Điều này có ý nghĩa chỉ khi giao thức cho phép đúng **một request trên mỗi kết nối** và dùng EOF làm dấu kết thúc.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.ChannelInputShutdownEvent;

import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;

public final class EofRequestHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    private static final int MAX_REQUEST_BYTES = 64 * 1024;
    private final ByteArrayOutputStream request = new ByteArrayOutputStream();
    private boolean responded;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf chunk) {
        int bytes = chunk.readableBytes();

        // Kiểm tra trước khi cấp phát/copy để chặn request không giới hạn.
        if (bytes > MAX_REQUEST_BYTES - request.size()) {
            ctx.close();
            return;
        }

        byte[] part = new byte[bytes];
        chunk.readBytes(part);
        request.write(part, 0, part.length);
        // SimpleChannelInboundHandler tự release ByteBuf đầu vào.
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt)
            throws Exception {
        if (evt == ChannelInputShutdownEvent.INSTANCE && !responded) {
            responded = true;
            String input = new String(request.toByteArray(),
                    StandardCharsets.UTF_8);
            ByteBuf reply = Unpooled.copiedBuffer(
                    "ACK: " + input, StandardCharsets.UTF_8);

            // Flush reply trước khi đóng cả kết nối ở server.
            ctx.writeAndFlush(reply).addListener(ChannelFutureListener.CLOSE);
            return;
        }
        super.userEventTriggered(ctx, evt);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Dự án thực tế cần ghi log có kiểm soát.
        ctx.close();
    }
}
~~~

Cấu hình server dưới đây thuộc phương thức khởi tạo server, với các biến `bossGroup`, `workerGroup` và `port` đã được cấp phát ở phạm vi tương ứng:

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;

// Trong cấu hình ServerBootstrap của server:
// bossGroup và workerGroup đã được tạo, quản lý ở vòng đời server.
ServerBootstrap server = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new EofRequestHandler());
        }
    });
// server.bind(port).addListener(...);
~~~

Lớp `EofRequestHandler` được đặt trong file Java riêng; đoạn `ServerBootstrap` minh họa vị trí bật half-closure cho mỗi kết nối được chấp nhận.

**Giải thích vòng đời:** Netty gửi `ByteBuf` nhận được vào `channelRead0`; handler giữ nội dung trong bộ đệm giới hạn kích thước. Khi client half-close chiều ghi, sự kiện `ChannelInputShutdownEvent` báo rằng byte đầu vào đã kết thúc. Server mới sinh phản hồi, sau đó đóng `Channel` khi write/flush hoàn thành. Nếu `ALLOW_HALF_CLOSURE` không bật, server có thể đóng sớm nên không đi qua luồng phản hồi như dự định.

Đây là ví dụ dạy về **EOF framing**, vì vậy không được áp dụng trực tiếp cho protocol có nhiều yêu cầu trên một socket hoặc dữ liệu không có giới hạn. Với hệ thống thực tế, ưu tiên frame decoder cho length-prefix/delimiter, áp dụng timeout đọc và có chính sách cho những kết nối chưa bao giờ gửi FIN.

### Client gửi request rồi half-close chiều ghi

Sau khi kết nối thành công và có một `SocketChannel` đã hoạt động, client có thể ghi request, đợi write/flush xong rồi gọi `shutdownOutput()`. Lệnh này **không chặn EventLoop**:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.socket.SocketChannel;

import java.nio.charset.StandardCharsets;

public final class HalfCloseClient {
    public static void sendOneRequest(SocketChannel channel, String request) {
        ByteBuf payload = Unpooled.copiedBuffer(
                request, StandardCharsets.UTF_8);

        channel.writeAndFlush(payload)
            .addListener((ChannelFutureListener) writeFuture -> {
                if (!writeFuture.isSuccess()) {
                    channel.close();
                    return;
                }

                // Không gửi thêm byte, nhưng vẫn đọc response từ server.
                channel.shutdownOutput().addListener(
                    (ChannelFutureListener) halfCloseFuture -> {
                        if (!halfCloseFuture.isSuccess()) {
                            channel.close();
                        }
                    });
            });
    }
}
~~~

Client phải **tiếp tục đọc** phản hồi (ví dụ bằng inbound handler riêng). Vì server ở ví dụ trước đóng toàn bộ kết nối sau khi gửi phản hồi, client có thể thu thập response cho đến khi nhận EOF. Nếu protocol dùng length-prefix thì nên chờ **đủ frame response** thay vì chờ đóng socket.

Thứ tự “`writeAndFlush` hoàn thành → `shutdownOutput`” bảo đảm logic không chủ động gửi FIN trước khi kết thúc phần ghi dự định. Không cần gọi `sync()` hay `await()` trong callback/EventLoop.

## 6. Kiểm thử sự kiện half-close với `EmbeddedChannel`

`EmbeddedChannel` phù hợp để kiểm tra **logic pipeline** mà không cần dựng server TCP thật. Ta có thể mô phỏng việc dữ liệu request đến thành nhiều đợt, sau đó phát sự kiện input shutdown:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.channel.socket.ChannelInputShutdownEvent;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class EofRequestHandlerTest {
    @Test
    void chiTraLoiSauKhiNhanHetByteVaInputShutdown() {
        EmbeddedChannel channel = new EmbeddedChannel(new EofRequestHandler());
        try {
            assertFalse(channel.writeInbound(
                    Unpooled.copiedBuffer("xin ", StandardCharsets.UTF_8)));
            assertFalse(channel.writeInbound(
                    Unpooled.copiedBuffer("chào", StandardCharsets.UTF_8)));
            assertNull(channel.readOutbound());

            channel.pipeline().fireUserEventTriggered(
                    ChannelInputShutdownEvent.INSTANCE);

            ByteBuf reply = channel.readOutbound();
            assertNotNull(reply);
            try {
                assertEquals("ACK: xin chào",
                        reply.toString(StandardCharsets.UTF_8));
            } finally {
                reply.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này chỉ chứng minh **handler phản ứng đúng khi được phát event**. Nó không mô phỏng trọn TCP state machine hay xác nhận rằng `ALLOW_HALF_CLOSURE` trên socket thật đã được cấu hình đúng. Vì vậy, để xác thực hành vi end-to-end, nên có kiểm thử tích hợp bằng cặp client/server Netty: client ghi request, `shutdownOutput()`, nhận response, rồi quan sát `closeFuture()` hoàn thành.

Các tình huống bổ sung cần kiểm thử: request vượt giới hạn; peer ngắt kết nối trước khi gửi đủ dữ liệu; client chờ phản hồi nhưng server không kết thúc; lỗi ghi trả về future thất bại; dữ liệu UTF-8 bị chia ở giữa ký tự đa byte; hai phía chủ động đóng gần như đồng thời.

## 7. Những nhầm lẫn và rủi ro thường gặp

1. **Nhầm EOF với hết một lượt đọc.** `channelReadComplete()` không phải FIN; chỉ event input shutdown (hoặc trạng thái đọc EOF tại API socket) mới biểu đạt kết thúc chiều nhận.
2. **Đóng server ngay khi thấy FIN của client.** Với giao thức client half-close để kết thúc request, server vẫn cần gửi response; thiết lập `ALLOW_HALF_CLOSURE` và xử lý `ChannelInputShutdownEvent`.
3. **Gọi `close()` trước khi flush xong response.** Dùng `writeAndFlush(...).addListener(ChannelFutureListener.CLOSE)` để liên kết thứ tự gửi rồi đóng.
4. **Đợi EOF cho giao thức nhiều request trên một kết nối.** EOF chỉ xuất hiện khi bên gửi ngừng gửi vĩnh viễn theo chiều đó. Protocol dài hạn phải có framing riêng.
5. **Không có giới hạn và timeout.** Peer có thể giữ kết nối mở và gửi rất chậm, hoặc nạp lượng dữ liệu lớn vào bộ đệm. Cần giới hạn kích thước, timeout đọc/idle và kiểm soát backpressure.
6. **Chặn EventLoop khi đợi FIN/đợi ghi.** Không gọi `Thread.sleep()`, `Future.sync()`, truy vấn đồng bộ lâu hoặc vòng lặp chờ trong handler. Dùng event và listener, chuyển xử lý chậm sang executor phù hợp.
7. **Đọc sai tín hiệu `ChannelFuture`.** Một write thành công không chứng minh peer đã nhận và xử lý đúng. Muốn xác nhận phải định nghĩa ACK ở tầng ứng dụng.
8. **Bỏ qua ByteBuf ownership.** `SimpleChannelInboundHandler` tự giải phóng buffer đầu vào; nếu phải lưu `ByteBuf` cho tác vụ bất đồng bộ, cần quản lý `retain()/release()` cân bằng. Đoạn ví dụ đã copy dữ liệu vào `byte[]` có giới hạn.
9. **Đồng nhất TCP FIN với TLS đóng phiên.** Khi có `SslHandler`, quy trình đóng an toàn của TLS còn có `close_notify`. Không tự coi TCP FIN là sự thay thế hoàn chỉnh cho thủ tục đóng ở tầng TLS.
10. **Nhầm TIME_WAIT với lỗi tài nguyên.** TIME_WAIT là một phần bình thường của TCP. Ngược lại, CLOSE_WAIT kéo dài có thể chỉ ra ứng dụng chưa kết thúc socket sau khi nhận FIN.

## 8. Lựa chọn cách kết thúc phù hợp từng giao thức

| Tình huống | Cách xử lý phù hợp |
| --- | --- |
| Gửi tệp một lần, người nhận đọc đến hết | Có thể dùng EOF/half-close để đánh dấu hết nội dung; cần thống nhất về chiều phản hồi |
| Request/response một lần trên kết nối ngắn | Có thể dùng half-close để báo hết request, server trả response rồi đóng |
| Nhiều request/response trên một kết nối TCP | Dùng length-prefix/delimiter/framing rõ ràng; không dựa vào EOF của từng request |
| Giao thức có phiên dài hạn và thông báo chủ động hai chiều | Giữ full-duplex, có heartbeat/idle timeout, điều khiển backpressure và quy tắc đóng phiên |
| Kết nối bảo mật bằng TLS | Phân biệt đóng luồng TCP và quy trình đóng TLS, để `SslHandler` điều phối thích hợp |
| UDP | Không có kết nối byte stream hay FIN/TCP half-close; nhận dữ liệu theo datagram |

**Bài tập tư duy:** Client gửi lệnh `REPORT` rồi gọi `shutdownOutput()`. Server nhận được các byte và FIN, mất 500 ms để tính báo cáo, sau đó ghi dữ liệu về client. Liệu server có được ghi tiếp không? **Có**, vì FIN chỉ kết thúc chiều client → server. Điều kiện là server giữ chiều ghi còn hoạt động, Netty được cấu hình half-closure đúng, và server không tự đóng toàn bộ `Channel` trước khi trả lời.

**Ghi nhớ:** TCP là kết nối full-duplex. `shutdownOutput()` kết thúc **một chiều**, `Channel.close()` kết thúc hoạt động của **cả hai chiều phía ứng dụng**, còn FIN và RST là các tín hiệu ở tầng TCP với ngữ nghĩa khác nhau. Khi viết ứng dụng Netty, hãy chọn rõ thời điểm gửi response cuối cùng, lúc half-close, lúc full-close và cách xử lý EOF trong pipeline.
