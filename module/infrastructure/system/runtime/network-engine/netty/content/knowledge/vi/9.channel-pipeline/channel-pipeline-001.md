# Luồng sự kiện inbound từ đầu đến cuối Pipeline

## 1. Một byte đi vào Netty sẽ đi qua những đâu?

Giả sử một TCP client gửi chuỗi `PING\n` tới server Netty. Ở phía server, byte từ socket được transport đọc vào **ByteBuf**, sau đó đi vào **ChannelPipeline** của kết nối đó. Một bộ tách khung xác định điểm kết thúc dòng; bộ giải mã chuyển payload thành **String**; handler nghiệp vụ nhận thông điệp `PING` và quyết định cách phản hồi.

Luồng này gồm các trách nhiệm tách biệt:

1. **Transport và EventLoop** nhận tín hiệu socket có thể đọc, thực hiện các thao tác I/O không chặn.
2. **Channel** đại diện cho một kết nối TCP cụ thể; mỗi Channel có một **ChannelPipeline**.
3. **Inbound handlers** nhận sự kiện theo thứ tự trong pipeline, có thể biến đổi, chuyển tiếp, xử lý hoặc chủ động loại bỏ thông điệp.
4. **Business handler** xử lý thông điệp đã giải mã; nếu tạo phản hồi, nó thực hiện một thao tác **outbound** đi theo chiều ngược lại.

Đó là nội dung của bài **“Luồng sự kiện inbound từ đầu đến cuối Pipeline”** trong chương **Pipeline**, thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu **EventLoop, Channel, handler, codec, TCP/UDP**, đồng thời quản lý **ByteBuf, reference counting, backpressure, TLS**, kiểm thử bằng **EmbeddedChannel** và tránh chặn EventLoop.

### Mục tiêu sau bài học

Người học có thể:

- Mô tả chính xác đường đi **socket → Channel → HeadContext → inbound handlers → handler cuối**, bao gồm vị trí của **TailContext**.
- Phân biệt **channelRead** (dữ liệu/message), **channelReadComplete** (kết thúc một chu kỳ đọc), **channelActive**, **userEventTriggered** và **exceptionCaught**.
- Giải thích khi nào phải gọi **ctx.fireChannelRead(msg)**, khi nào một handler được quyền tiêu thụ message và ai chịu trách nhiệm giải phóng **ByteBuf**.
- Lắp một pipeline gồm **frame decoder, String decoder, validator, business handler và String encoder**, hiểu vì sao encoder outbound không xử lý sự kiện inbound.
- Viết và kiểm thử pipeline bằng **EmbeddedChannel**, bao gồm byte stream TCP bị chia đoạn, nhiều frame cùng lúc và dữ liệu bị từ chối.

## 2. ChannelPipeline thực chất là gì?

**ChannelPipeline** là một chuỗi các **ChannelHandlerContext**, mỗi context bao bọc một **ChannelHandler** và liên kết với các context khác. Pipeline thuộc về một **Channel**; hai TCP connection được accept sẽ có hai pipeline riêng, dù có thể dùng lại một số handler an toàn để chia sẻ.

Về mặt khái niệm, pipeline có **HeadContext** ở đầu và **TailContext** ở cuối:

~~~text
                      Một ChannelPipeline
            (theo thứ tự các handler được lắp)

Socket -> [HEAD] -> [RawProbe] -> [FrameDecoder] -> [StringDecoder]
                                                   |
              [TAIL] <- [CommandHandler] <- [Validator] <- [StringEncoder]

Inbound:  HEAD -----------------------------------------------> TAIL
          (chỉ những handler hỗ trợ sự kiện inbound được gọi)

Outbound: TAIL <----------------------------------------------- HEAD
          (đường tìm outbound phụ thuộc điểm bắt đầu write/flush)
~~~

Sơ đồ trình bày thứ tự danh sách, **không có nghĩa tất cả handler đều nhận mọi sự kiện**. Khi Netty tìm handler cho sự kiện inbound, nó chỉ gọi các context hỗ trợ **inbound** và bỏ qua các handler chỉ hỗ trợ **outbound**. Tương tự, thao tác outbound bỏ qua handler chỉ hỗ trợ inbound.

Ví dụ, một **StringEncoder** là outbound handler; dù nó nằm giữa **StringDecoder** và **Validator** trong danh sách, một sự kiện **channelRead** sẽ đi qua mà không gọi `StringEncoder.write(...)`. Khi business handler ghi `String` phản hồi, outbound path lại có thể đi qua StringEncoder để tạo ByteBuf.

### HeadContext và TailContext đảm nhiệm gì?

**HeadContext** là đầu mối liên kết pipeline với các thao tác I/O nền của Channel. Dữ liệu mà transport đọc được được phát vào pipeline từ đầu; các thao tác outbound cuối cùng cũng đi về đầu để thực hiện ghi qua Channel.

**TailContext** là điểm cuối dự phòng của các sự kiện inbound. Nếu một message đi qua hết pipeline mà không được handler nào tiêu thụ, Netty xử lý nó như **inbound message không được xử lý**; đường xử lý mặc định của TailContext thực hiện giải phóng message có reference counting và có thể ghi cảnh báo. Không nên dựa vào TailContext như business handler, cũng không được coi “đến tail” là kết quả xử lý thành công.

**Phân biệt ba khái niệm:**

| Khái niệm | Đối tượng | Trách nhiệm |
| --- | --- | --- |
| **Channel** | Một socket/kết nối hoặc thực thể I/O | Read/write, trạng thái kết nối, EventLoop, địa chỉ |
| **ChannelPipeline** | Chuỗi context gắn với Channel | Điều phối luồng sự kiện inbound/outbound |
| **ChannelHandlerContext** | Vị trí của một handler trong pipeline | Gọi handler kế tiếp, truy cập Channel/executor, phát sự kiện |

Một **ChannelHandler** là mã xử lý; một **ChannelHandlerContext** là vị trí mà handler đó được gắn vào pipeline. Với các handler có thể chia sẻ, cùng một instance handler có thể nằm trong nhiều pipeline, nhưng mỗi lần gắn có context riêng.

## 3. Dòng chảy inbound theo từng giai đoạn

~~~mermaid
flowchart TD
    A["TCP socket nhận một đoạn byte"] --> B["EventLoop / transport đọc ByteBuf"]
    B --> C["HeadContext phát channelRead"]
    C --> D["RawProbe: quan sát, fireChannelRead"]
    D --> E["LineBasedFrameDecoder: tích lũy và tách dòng"]
    E --> F["StringDecoder: ByteBuf → String"]
    F --> G["Validator: chuyển tiếp hoặc từ chối"]
    G -->|Hợp lệ| H["CommandHandler: xử lý message"]
    G -->|Không hợp lệ| I["Phản hồi lỗi / drop theo policy"]
    H --> J["writeAndFlush: outbound về phía Head"]
    H -.-> K["Message đã được tiêu thụ, không cần đi đến Tail"]
~~~

### Giai đoạn A — Transport nhận dữ liệu

Khi một TCP socket có dữ liệu đọc được, EventLoop của Channel có thể đọc một hoặc nhiều đoạn byte vào **ByteBuf**. Netty chuyển các đoạn đã đọc thành sự kiện **channelRead(ctx, msg)** tại pipeline.

Một lần **channelRead** có thể chứa:

- Chỉ một phần của thông điệp ứng dụng.
- Đúng một thông điệp.
- Nhiều thông điệp nối liền trong cùng ByteBuf.

Điều này là bình thường vì **TCP là byte stream**, không bảo toàn ranh giới mỗi lần client gọi `send`. **Đừng coi mỗi callback channelRead là một request TCP hoàn chỉnh.**

### Giai đoạn B — HeadContext bắt đầu luồng inbound

Pipeline tìm inbound handler đầu tiên. Nếu handler đầu tiên là **RawProbe**, nó nhận **ByteBuf** thô. Nó có thể đo `readableBytes()`, ghi metric hoặc chẩn đoán, rồi gọi:

~~~java
ctx.fireChannelRead(msg);
~~~

Lời gọi này phát cùng một sự kiện **từ context hiện tại tới inbound handler tiếp theo**; nó không tạo thêm bản sao ByteBuf và không tự tăng reference count.

### Giai đoạn C — Framing decoder tạo message boundary

Một **LineBasedFrameDecoder** tích lũy byte qua nhiều lần đọc cho đến khi gặp ký tự xuống dòng; khi có frame hoàn chỉnh, nó phát **ByteBuf** của từng dòng sang handler tiếp theo. Một lần `channelRead` đi vào decoder có thể tạo **0, 1 hoặc nhiều** sự kiện `channelRead` đi ra.

Ví dụ:

~~~text
TCP read #1: "HE"
    |
LineBasedFrameDecoder: chưa có newline -> chưa phát frame

TCP read #2: "LLO\nPING\n"
    |
LineBasedFrameDecoder:
    +--> ByteBuf("HELLO")
    +--> ByteBuf("PING")
~~~

**LineBasedFrameDecoder** có giới hạn độ dài để tránh giữ một dòng quá lớn hoặc không bao giờ kết thúc. Với giao thức nhị phân, có thể dùng **LengthFieldBasedFrameDecoder** hoặc decoder khác. Cấu trúc của frame là quy ước của giao thức, độc lập với cách kernel chia các lần đọc.

### Giai đoạn D — Message decoder đổi biểu diễn

**StringDecoder** nhận ByteBuf của một dòng và chuyển sang **String UTF-8**. Handler phía sau có thể làm việc với `"HELLO"` thay vì tự thao tác trên `readerIndex`, `writerIndex` và vùng nhớ ByteBuf.

Việc biến đổi **ByteBuf → String** đồng thời thay đổi vấn đề ownership: decoder chịu trách nhiệm quản lý buffer đầu vào theo hợp đồng của nó, còn String thông thường không có reference counting.

### Giai đoạn E — Validation và business handler

**Validator** kiểm tra message hợp lệ. Với message hợp lệ, nó gọi **ctx.fireChannelRead(msg)** để gửi String tới business handler. Với message không hợp lệ, nó có thể **tiêu thụ** dữ liệu và trả lỗi; khi tự tiêu thụ một object có reference counting, nó phải đảm bảo đối tượng được release phù hợp.

**CommandHandler** thường là handler cuối tiêu thụ một request đã decode. Nếu nó mở rộng **SimpleChannelInboundHandler<String>**, callback **channelRead0(ctx, line)** nhận String; theo mặc định class này tự release inbound message sau callback. Với String thì việc release là no-op, nhưng với ByteBuf/DatagramPacket điều này rất quan trọng.

Một handler **đã xử lý xong request** không bắt buộc gọi `fireChannelRead`. “Luồng inbound đi từ đầu đến cuối” có nghĩa mỗi sự kiện **có thể được chuyển qua chuỗi inbound handlers**, chứ không phải bắt buộc phải đi tới TailContext.

## 4. Sự kiện được chuyển tiếp như thế nào?

### 4.1. ctx.fireChannelRead bắt đầu từ vị trí hiện tại

Xét pipeline:

~~~text
Head -> A(inbound) -> B(inbound) -> C(inbound) -> Tail
~~~

Handler A nhận một message, gọi `ctx.fireChannelRead(msg)`; Netty tìm **inbound handler kế tiếp sau A**, tức B. Nếu B lại gọi `ctx.fireChannelRead(msg)`, sự kiện tiếp tục tới C. Nếu B tiêu thụ message, C không nhận được sự kiện đó.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class PassThroughHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Chỉ quan sát message; không giải phóng nó khi chuyển tiếp.
        ctx.fireChannelRead(msg);
    }
}
~~~

### 4.2. pipeline.fireChannelRead bắt đầu từ đầu pipeline

`ctx.pipeline().fireChannelRead(msg)` phát sự kiện từ **đầu pipeline**, thay vì từ context của handler hiện tại. Nếu gọi nó bên trong một handler đang xử lý message mà không có điều kiện dừng, dễ tạo **xử lý lặp hoặc đệ quy vô hạn**:

~~~java
// SAI khi muốn chuyển tới handler ngay sau mình:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.pipeline().fireChannelRead(msg); // Bắt đầu lại từ đầu.
}
~~~

Để chuyển message sang bước tiếp theo, dùng **ctx.fireChannelRead(msg)**. Chỉ phát từ đầu pipeline khi chủ động thiết kế một sự kiện mới hoặc cần bắt đầu lại và đã bảo đảm không tạo vòng lặp.

### 4.3. Không chuyển tiếp cũng là một quyết định

Ví dụ một handler xử lý lệnh **PING** và không muốn handler khác nhận lệnh đó, nó có thể dừng propagation. Nhưng nếu message là ByteBuf, dừng mà không giải phóng sẽ rò rỉ:

~~~java
import io.netty.util.ReferenceCountUtil;

@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (shouldDrop(msg)) {
        ReferenceCountUtil.release(msg); // Bỏ message mà handler sở hữu.
        return;
    }
    ctx.fireChannelRead(msg); // Giao quyền xử lý tiếp, không release tại đây.
}
~~~

Đoạn trên minh họa **quy tắc ownership**. `shouldDrop` là hàm chính sách giả định, không phải method có sẵn của Netty. Trong hệ thống thực, lỗi logic có thể cần phản hồi, metric và giới hạn tốc độ thay vì silently drop.

### 4.4. Không phải sự kiện nào cũng dùng fireChannelRead

| Callback inbound | Khi nào thường phát sinh | Cách chuyển tiếp tương ứng |
| --- | --- | --- |
| **channelRegistered** | Channel đăng ký với EventLoop | `ctx.fireChannelRegistered()` |
| **channelActive** | Channel trở thành active | `ctx.fireChannelActive()` |
| **channelRead** | Nhận một object inbound | `ctx.fireChannelRead(msg)` |
| **channelReadComplete** | Kết thúc một chu kỳ đọc theo transport | `ctx.fireChannelReadComplete()` |
| **userEventTriggered** | Sự kiện do handler/framework phát, ví dụ idle | `ctx.fireUserEventTriggered(evt)` |
| **channelWritabilityChanged** | Trạng thái writable của Channel thay đổi | `ctx.fireChannelWritabilityChanged()` |
| **channelInactive** | Channel không còn active | `ctx.fireChannelInactive()` |
| **channelUnregistered** | Channel không còn đăng ký với EventLoop | `ctx.fireChannelUnregistered()` |
| **exceptionCaught** | Lỗi được truyền qua pipeline | `ctx.fireExceptionCaught(cause)` nếu muốn chuyển tiếp |

**ChannelInboundHandlerAdapter** có các triển khai mặc định chuyển tiếp nhiều sự kiện inbound. Nếu **override** một callback, phải cân nhắc rõ có tiếp tục truyền sự kiện đó hay không. Không tự viết `fireChannelRead(...)` trong **channelReadComplete**: hai callback mang ngữ nghĩa khác nhau.

## 5. channelReadComplete không có nghĩa hoàn tất message

Đây là một trong các nhầm lẫn phổ biến nhất khi mới học Netty.

Giả sử client gửi một dòng dài, kernel chia dữ liệu làm hai lần đọc. EventLoop có thể phát **channelReadComplete** sau khi kết thúc một chu kỳ đọc, dù decoder vẫn chưa nhận đủ newline. Ngược lại, một chu kỳ đọc có thể tạo nhiều frame đã hoàn chỉnh.

~~~text
Chu kỳ I/O #1:
  channelRead(ByteBuf("HEL"))
  channelReadComplete()

Chu kỳ I/O #2:
  channelRead(ByteBuf("LO\nPING\n"))
    FrameDecoder -> channelRead("HELLO") -> business
                 -> channelRead("PING")  -> business
  channelReadComplete()
~~~

**channelReadComplete** là tín hiệu liên quan đến chu kỳ đọc và việc kết thúc một đợt read ở tầng I/O. Nó **không** xác nhận client đã đóng kết nối, không thay thế frame decoder và không mang ý nghĩa “đã đủ một request”.

Một observer muốn đo sự kiện mà không làm đứt luồng có thể viết:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class RawReadProbe extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            int bytes = ((ByteBuf) msg).readableBytes();
            System.out.println("Raw read bytes = " + bytes);
        }
        ctx.fireChannelRead(msg); // Không release ByteBuf đã chuyển đi.
    }

    @Override
    public void channelReadComplete(ChannelHandlerContext ctx) {
        System.out.println("Kết thúc một chu kỳ đọc của Channel");
        ctx.fireChannelReadComplete();
    }
}
~~~

`System.out.println` được dùng để thấy rõ hành vi trong bài thực hành; trong production, logging đồng bộ quá nhiều trên EventLoop có thể ảnh hưởng throughput và p99 latency. Nên thay bằng metric/logging có kiểm soát.

## 6. Ví dụ đầy đủ: TCP inbound pipeline có validate và phản hồi

Chương trình dùng **Netty 4.1.x** trên Java tương thích. Thêm dependency Netty thích hợp vào project; một bài thực hành nhỏ có thể dùng artifact `io.netty:netty-all` theo phiên bản 4.1.x nhất quán. Server lắng nghe **127.0.0.1:9000**, xử lý mỗi dòng text UTF-8 như một command.

Quy tắc:

- Dòng **không rỗng** → trả về `OK <nội dung dòng>\n`.
- Dòng **rỗng hoặc chỉ chứa whitespace** → trả về `ERR empty\n`.
- Dòng vượt giới hạn hoặc gặp lỗi decoder → handler lỗi đóng kết nối, không tiếp tục xử lý message hỏng.

### 6.1. Code server

**InboundPipelineServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;

public final class InboundPipelineServer {
    static final int MAX_LINE_BYTES = 1024;

    // Có thể phát inbound message tiếp theo hoặc chủ động tiêu thụ.
    static final class NonEmptyValidator
            extends ChannelInboundHandlerAdapter {
        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (!(msg instanceof String)) {
                // Nếu loại bỏ một reference-counted message,
                // handler hiện tại phải release nó.
                ReferenceCountUtil.release(msg);
                ctx.fireExceptionCaught(new IllegalArgumentException(
                    "Expected String after StringDecoder"));
                return;
            }

            String text = (String) msg;
            if (text.trim().isEmpty()) {
                // Đã tiêu thụ message; không fireChannelRead tiếp.
                ctx.writeAndFlush("ERR empty\n")
                   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                return;
            }

            ctx.fireChannelRead(msg);
        }
    }

    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            // Mặc định SimpleChannelInboundHandler tiêu thụ message.
            // Không sync/await, sleep hay gọi database đồng bộ.
            ctx.writeAndFlush("OK " + command + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Pipeline failed: " + cause);
            ctx.close();
        }
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel child) {
                        child.pipeline()
                            // Inbound: raw ByteBuf từ transport.
                            .addLast("rawProbe", new RawReadProbe())
                            // Inbound: TCP byte stream thành từng dòng.
                            .addLast("frame",
                                new LineBasedFrameDecoder(
                                    MAX_LINE_BYTES, true, true))
                            // Inbound: ByteBuf từng dòng -> String.
                            .addLast("stringDecode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            // Outbound: String phản hồi -> ByteBuf.
                            .addLast("stringEncode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            // Inbound: tiếp tục hoặc từ chối.
                            .addLast("validate", new NonEmptyValidator())
                            // Inbound: tiêu thụ command, tạo response.
                            .addLast("business", new CommandHandler());
                    }
                });

            Channel listening = bootstrap.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Main thread được phép chờ bind thành công.
                .channel();

            System.out.println("Server đang nghe 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

**Lưu ý:** `RawReadProbe` là class được định nghĩa ở mục 5; hãy đặt trong cùng package với class server hoặc ghép các class vào source theo quy tắc Java. Ví dụ phục vụ bài học, chưa cấu hình TLS, xác thực, giới hạn số connection, rate limiting hoặc timeout đầy đủ cho môi trường công khai.

### 6.2. Phân tích pipeline theo đúng thứ tự

| Bước | Handler | Input | Output/hành động |
| --- | --- | --- | --- |
| 1 | **RawReadProbe** | ByteBuf thô từ transport | Ghi số byte, `fireChannelRead(msg)` |
| 2 | **LineBasedFrameDecoder** | Một hoặc nhiều đoạn ByteBuf | 0, 1 hoặc nhiều ByteBuf **đã tách dòng** |
| 3 | **StringDecoder** | ByteBuf frame | String UTF-8 |
| 4 | **StringEncoder** | Không tham gia inbound | Bỏ qua sự kiện inbound; phục vụ outbound |
| 5 | **NonEmptyValidator** | String | Chuyển tiếp hoặc phản hồi lỗi và tiêu thụ |
| 6 | **CommandHandler** | String hợp lệ | Xử lý và tiêu thụ message, ghi response |
| 7 | **TailContext** | Chỉ các sự kiện còn được chuyển tiếp tới cuối | Fallback cho inbound chưa được xử lý |

Với `HELLO\n`, đường inbound là:

~~~text
RawReadProbe(ByteBuf) -> LineBasedFrameDecoder(ByteBuf)
 -> StringDecoder("HELLO") -> NonEmptyValidator("HELLO")
 -> CommandHandler("HELLO")
~~~

Với `\n`, validator nhận `""`, gửi `ERR empty\n` và **không phát channelRead tiếp**. CommandHandler không bao giờ thấy request rỗng đó.

Với byte thô `HE` chưa có newline, decoder **chưa phát message**; RawReadProbe vẫn đã quan sát byte đến. Khi byte còn lại `LLO\n` đến, decoder phát một frame `HELLO`.

### 6.3. Outbound đi theo hướng khác

Trong code, `CommandHandler` gọi:

~~~java
ctx.writeAndFlush("OK " + command + "\n");
~~~

Đường outbound từ **context của CommandHandler** đi **ngược về đầu pipeline**, tìm outbound handler có khả năng xử lý String. `StringEncoder` chuyển String thành ByteBuf, sau đó transport gửi byte ra socket.

~~~text
CommandHandler
   |
   v (outbound, tìm về phía Head)
StringEncoder -> ByteBuf UTF-8 -> HeadContext -> socket
~~~

Nếu dùng `channel.writeAndFlush(...)`, điểm bắt đầu outbound là **đuôi pipeline**; nếu dùng `ctx.writeAndFlush(...)`, điểm bắt đầu là **context hiện tại**. Điều này quyết định outbound handler nào có cơ hội xử lý message. **Không lắp StringEncoder phía sau CommandHandler rồi mặc nhiên chờ nó xử lý lệnh ghi xuất phát từ ctx của CommandHandler.**

### 6.4. Child pipeline khác parent pipeline

Netty TCP server có **NioServerSocketChannel** lắng nghe trên boss EventLoop và mỗi accepted **SocketChannel** được đăng ký lên worker EventLoop. Pipeline ở ví dụ được lắp trong `childHandler`, tức dành cho **mỗi kết nối TCP đã được chấp nhận**.

**Parent pipeline** của ServerChannel tiếp nhận sự kiện accept và có thể thấy **đối tượng child Channel**, không phải ByteBuf payload TCP của client. Bộ tách frame, StringDecoder và business handler phải ở **child pipeline**. Một Channel có pipeline riêng; cùng một decoder giữ trạng thái tích lũy byte của kết nối đó, không trộn byte từ hai client.

## 7. Kiểm thử toàn bộ đường inbound bằng EmbeddedChannel

**EmbeddedChannel** cho phép đưa dữ liệu trực tiếp vào pipeline mà không mở socket thật. Nó giúp kiểm tra các quan hệ nhân quả quan trọng:

1. Có byte nhưng chưa đủ frame → business handler chưa chạy.
2. Một lần đưa byte vào pipeline chứa nhiều frame → mỗi frame thành một message riêng.
3. Validator tiêu thụ message không hợp lệ → business handler không nhận nó.
4. Encoder tạo ByteBuf phản hồi; **test phải release ByteBuf outbound** do `readOutbound()` trả về.

### 7.1. Test đoạn TCP bị chia và nhiều frame cùng lúc

Đặt JUnit 5 test bên dưới cùng package với `InboundPipelineServer` và `RawReadProbe`.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class InboundPipelineServerTest {
    private static EmbeddedChannel newPipeline() {
        return new EmbeddedChannel(
            new RawReadProbe(),
            new LineBasedFrameDecoder(
                InboundPipelineServer.MAX_LINE_BYTES, true, true),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new InboundPipelineServer.NonEmptyValidator(),
            new InboundPipelineServer.CommandHandler()
        );
    }

    @Test
    void partialReadThenTwoMessagesProducesTwoResponses() {
        EmbeddedChannel channel = newPipeline();
        ByteBuf first = null;
        ByteBuf second = null;

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "HE", StandardCharsets.UTF_8));
            assertNull(channel.readOutbound()); // Decoder chờ newline.

            channel.writeInbound(Unpooled.copiedBuffer(
                "LLO\nPING\n", StandardCharsets.UTF_8));
            first = channel.readOutbound();
            second = channel.readOutbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("OK HELLO\n",
                first.toString(StandardCharsets.UTF_8));
            assertEquals("OK PING\n",
                second.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void blankLineIsConsumedByValidator() {
        EmbeddedChannel channel = newPipeline();
        ByteBuf response = null;

        try {
            channel.writeInbound(Unpooled.copiedBuffer(
                "\n", StandardCharsets.UTF_8));
            response = channel.readOutbound();

            assertNotNull(response);
            assertEquals("ERR empty\n",
                response.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());
        } finally {
            if (response != null) response.release();
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Giới hạn của kiểm thử:** EmbeddedChannel không chạy Java NIO Selector hay chứng minh socket thật đã accept, flush qua kernel, TLS handshake hoặc hành vi khi client đọc chậm. Cần thêm **integration test** với client TCP thật, giới hạn kích thước frame, lỗi kết nối, timeout và test dưới tải nếu triển khai hệ thống.

### 7.2. Kiểm tra chính xác handler nào nhận sự kiện

Khi muốn quan sát thứ tự, có thể chèn handler ghi dấu trước và sau decoder:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.List;

final class TraceInbound extends ChannelInboundHandlerAdapter {
    private final String label;
    private final List<String> events;

    TraceInbound(String label, List<String> events) {
        this.label = label;
        this.events = events;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        events.add(label + ":" + msg.getClass().getSimpleName());
        ctx.fireChannelRead(msg);
    }
}
~~~

Với pipeline `TraceInbound("raw") → LineBasedFrameDecoder → StringDecoder → TraceInbound("decoded") → CommandHandler`, một frame hợp lệ có thể tạo chuỗi dấu **raw:ByteBuf → decoded:String → business xử lý**. Số lần ghi dấu raw phụ thuộc số lần byte đi vào pipeline; số lần decoded phụ thuộc **số message mà decoder đã tạo**, nên hai số không nhất thiết bằng nhau.

## 8. Reference counting: ai sở hữu message trên từng chặng?

**ByteBuf** hỗ trợ **readerIndex**, **writerIndex**, vùng heap hoặc direct memory và cơ chế reference counting tùy loại. Một object có `refCnt() == 0` không được tiếp tục truy cập. Trong inbound pipeline, những quyết định sau mang tính sống còn:

| Hành vi của handler | Trách nhiệm với message |
| --- | --- |
| Chỉ quan sát rồi gọi **ctx.fireChannelRead(msg)** | Chuyển tiếp cùng object và quyền xử lý; **không release** message tại đây |
| Chặn và loại bỏ ByteBuf/ByteBufHolder | **Release** đúng một lần cho ownership hiện có |
| Tiêu thụ ByteBuf bằng **SimpleChannelInboundHandler<ByteBuf>** mặc định | Class sẽ auto-release sau `channelRead0`; **không release thủ công lần nữa** |
| Muốn giữ ByteBuf sau callback auto-release | Giữ một ownership hợp lệ bằng **retain()**, retainedDuplicate hoặc copy theo trường hợp; release sau khi dùng |
| Muốn gửi lại ByteBuf nhận được qua outbound | Đảm bảo outbound có ownership riêng, ví dụ `msg.retain()` khi inbound handler còn auto-release |
| Handler đang làm việc với String | String không sử dụng Netty reference count; không cần release bộ nhớ ByteBuf đã được decoder xử lý |

### Ví dụ echo trực tiếp ByteBuf

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

final class ByteBufEcho extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // Handler mặc định sẽ release inbound msg sau callback.
        // retain() chuyển thêm một tham chiếu cho outbound.
        ctx.writeAndFlush(msg.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

**Không tự động thêm retain vào mọi handler.** Nếu một `ChannelInboundHandlerAdapter` đang **chuyển ownership** của ByteBuf sang outbound và không tự auto-release, thêm retain một cách thiếu kiểm soát cũng có thể gây leak. Cần xác định rõ **ai đang sở hữu**, **ai sẽ release**, và khi nào message được chuyển giao.

### Framing decoder không giống một handler chỉ giữ tham chiếu

Những decoder như **ByteToMessageDecoder** có thể tích lũy nhiều lần read vào một buffer trung gian trước khi phát message. Đừng tự release ByteBuf mà decoder đang sở hữu, hoặc tự `fireChannelRead` một slice chưa được retain phù hợp. Dùng API decoder và các helper có hợp đồng ownership rõ ràng; nếu tự triển khai decoder, phải kiểm soát `readerIndex`, kích thước frame, trường hợp partial input và lifetime của buffer.

Khi message bị decoder từ chối vì quá dài, đó là lỗi giao thức/giới hạn. Handler lỗi nên đóng kết nối hoặc thực hiện policy rõ ràng, không tiếp tục coi những byte còn lại là frame hợp lệ nếu không có cơ chế resynchronization.

## 9. Xử lý exception và các sự kiện khác trong pipeline

### 9.1. exceptionCaught đi qua những handler nào?

Một handler có thể gọi `ctx.fireExceptionCaught(cause)` để chuyển lỗi cho **handler kế tiếp** trong pipeline. Những handler triển khai `exceptionCaught` có thể log, đóng Channel, trả response hoặc tiếp tục chuyển lỗi tùy loại lỗi.

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    System.err.println("Inbound failure: " + cause);
    ctx.close(); // Policy ví dụ: lỗi giao thức thì đóng connection.
}
~~~

Lỗi không được xử lý tới cuối pipeline có thể bị log tại TailContext. **Không nên chỉ nuốt exception rồi giữ Channel ở trạng thái hỏng**, đặc biệt khi decoder không còn khả năng xác định ranh giới frame.

Tại ví dụ server, **CommandHandler.exceptionCaught** là chốt xử lý lỗi inbound. Khi một handler trước đó phát `fireExceptionCaught`, lỗi đến handler này và kết nối được đóng. Lỗi nào được trả cho client trước khi đóng cần thiết kế theo giao thức, đồng thời cân nhắc giới hạn số byte và khả năng client chậm.

### 9.2. channelActive và channelInactive không phải channelRead

**channelRegistered** thường xuất hiện khi Channel gắn với EventLoop; **channelActive** khi kết nối hoạt động; **channelInactive** khi không còn active; **channelUnregistered** khi bỏ đăng ký. Với TCP server, parent **ServerChannel** phục vụ accept, còn child **SocketChannel** mang inbound data của từng client.

Ví dụ một handler đếm số child đang active phải đặt ở **child pipeline**, không đặt ở pipeline của listening ServerChannel với kỳ vọng nó tự đếm client. Những callback lifecycle cũng cần được **fire tiếp** khi ghi đè, trừ khi chủ động dừng propagation.

### 9.3. userEventTriggered dành cho sự kiện nội bộ, không phải payload

**IdleStateHandler** có thể phát **IdleStateEvent** qua `userEventTriggered` khi phát hiện khoảng thời gian không đọc/ghi phù hợp. Business handler có thể đóng kết nối idle hoặc gửi heartbeat theo protocol.

~~~java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) {
    if (evt instanceof io.netty.handler.timeout.IdleStateEvent) {
        System.out.println("Idle event on " + ctx.channel().id());
    }
    ctx.fireUserEventTriggered(evt);
}
~~~

Không chuyển một IdleStateEvent thành `channelRead(evt)` chỉ để dùng cùng handler dữ liệu. Event loại nào thì dùng **đúng đường propagation** của loại đó.

### 9.4. Đừng chặn EventLoop

Inbound callbacks thường được thực thi theo lịch **EventLoop của Channel**. Một worker EventLoop có thể phục vụ nhiều Channel; gọi **JDBC đồng bộ, HTTP blocking, Thread.sleep, future.sync/await** hoặc xử lý CPU quá lâu trong `channelRead0` sẽ trì hoãn các Channel khác.

Khi phải offload, dùng executor có số thread/queue giới hạn; nếu tác vụ nhận **ByteBuf**, phải giữ/release ownership rõ ràng. Khi kết quả quay lại, tương tác với Channel qua API bất đồng bộ, lưu ý thứ tự các response của cùng một kết nối có thể đảo khi business tasks hoàn thành khác nhau.

## 10. Backpressure và chiều đọc của pipeline

Một inbound pipeline chạy đúng **không có nghĩa hệ thống chịu tải vô hạn**. Nếu một Channel nhận dữ liệu nhanh hơn tốc độ business handler có thể xử lý, các buffer và hàng đợi có thể tích tụ.

Các mức giới hạn có thể áp dụng:

- **Giới hạn frame** tại decoder, ví dụ `LineBasedFrameDecoder(MAX_LINE_BYTES)`.
- **Giới hạn số request đang xử lý** và queue trong business executor.
- **Điều tiết đọc** bằng `AUTO_READ=false` hoặc `ctx.read()` có chính sách kích hoạt lại khi hệ thống hồi phục.
- **Giới hạn outbound** và quan sát `Channel.isWritable()`, `channelWritabilityChanged`, `WriteBufferWaterMark` để không ghi phản hồi vô hạn cho client chậm.
- **Timeout và đóng kết nối quá tải** có thông điệp/chính sách phù hợp.

### channelReadComplete có phải thời điểm bật đọc lại?

Nó có thể là thời điểm phù hợp cho một chính sách đọc thủ công, nhưng **không có công thức “mỗi channelReadComplete bắt buộc gọi ctx.read()”**. Ví dụ, khi `AUTO_READ=false`, ứng dụng có thể cho phép một đợt đọc và chỉ tiếp tục sau khi công việc trước đã được xử lý đủ hoặc hàng đợi có chỗ.

Một cấu hình backpressure phải vừa **dừng được nguồn áp lực**, vừa có **cơ chế khôi phục rõ ràng**. Tắt `AUTO_READ` rồi quên bật lại khiến Channel có thể dừng nhận dữ liệu mãi.

**WriteBufferWaterMark** liên quan đến hàng đợi ghi outbound; nó không phải giới hạn inbound frame. TCP có flow control ở tầng transport, nhưng ứng dụng vẫn cần quản lý việc tạo message và các queue riêng của mình.

## 11. TLS và UDP ảnh hưởng tới đường inbound thế nào?

### 11.1. TLS thay đổi các byte mà decoder nhìn thấy

Khi server nhận kết nối TLS, thường đặt **SslHandler** gần đầu **child pipeline** để giải mã ciphertext trước khi frame decoder và business handler nhìn thấy payload.

~~~text
TCP encrypted bytes
  -> Head
  -> SslHandler (decrypt / TLS events)
  -> FrameDecoder
  -> MessageDecoder
  -> Authentication / Business handler
~~~

**SslHandler** còn tạo sự kiện và future liên quan handshake TLS; **TCP accept thành công chưa đồng nghĩa TLS handshake thành công**. Đưa frame decoder text lên trước SslHandler sẽ khiến nó cố đọc ciphertext như plaintext và thường dẫn đến lỗi giao thức. Tùy giao thức, có thể cần cơ chế nâng cấp TLS có chủ đích; khi đó thứ tự và thời điểm thay đổi pipeline phải được kiểm soát cẩn thận.

### 11.2. UDP khác TCP ở đơn vị inbound

Một UDP server thường dùng **Bootstrap + NioDatagramChannel** thay vì **ServerBootstrap + accepted child SocketChannel**. Đối tượng inbound thường là **DatagramPacket**, trong đó `content()` là ByteBuf và `sender()` là địa chỉ nguồn.

UDP **giữ ranh giới mỗi datagram đã nhận đầy đủ**, nên không cần dùng TCP line framing chỉ để phân biệt hai datagram khác nhau. Vẫn phải validate kích thước/payload, xử lý mất gói, đảo thứ tự, khả năng buffer bị cắt và quản lý reference counting của DatagramPacket.

Pipeline UDP có thể là:

~~~text
DatagramChannel -> Head -> DatagramValidator -> DatagramHandler -> Tail
~~~

Một DatagramChannel có thể nhận từ nhiều sender; không có một child Channel riêng cho từng UDP datagram như trong TCP accept.

## 12. Thay đổi pipeline khi đang chạy

Pipeline có thể được xây dựng bằng `addFirst`, `addLast`, `addBefore`, `addAfter`, `remove` hoặc `replace`. Tình huống thường gặp là thêm decoder sau khi một giao thức thương lượng phiên bản hoặc thay handler khi kết nối chuyển trạng thái.

~~~java
// Ví dụ minh họa khi code đang chạy trong EventLoop của Channel.
ctx.pipeline().addAfter(
    "stringDecode", "audit", new AuditInboundHandler());
~~~

Đoạn này giả định `AuditInboundHandler` đã được định nghĩa ở nơi khác và pipeline có context tên `stringDecode`. Khi thêm/loại bỏ handler:

1. Xác định handler được đặt **trước hay sau bước biến đổi dữ liệu**. Đặt trước StringDecoder sẽ thấy ByteBuf; đặt sau có thể thấy String.
2. Chú ý callback **handlerAdded/handlerRemoved** và việc handler mới nhận những event nào.
3. Không dựa vào việc thay pipeline đang chạy để hồi tố sự kiện đã đi qua handler trước đó.
4. Khi thêm/bỏ handler từ thread khác, dùng cơ chế an toàn theo Netty/EventLoop thay vì đồng thời sửa mutable state của handler không đồng bộ hóa.
5. Đối với TLS, framing hoặc protocol upgrade, cần một **ranh giới chuyển trạng thái rõ ràng**; thay decoder giữa chừng khi còn byte dở dang có thể làm hỏng message.

### @Sharable và trạng thái theo Channel

Handler có biến trạng thái tích lũy message, đếm request riêng của kết nối hoặc quản lý phiên TLS **không nên tùy tiện chia một instance giữa nhiều Channel**. Netty có annotation **@ChannelHandler.Sharable** cho handler được thiết kế có thể gắn ở nhiều pipeline.

**@Sharable không tự làm mã thread-safe**: nhiều Channel có thể chạy trên nhiều EventLoop, nên mutable shared state vẫn cần đồng bộ và ownership phù hợp. Những decoder có trạng thái như **ByteToMessageDecoder** thường được tạo **mới theo từng Channel**, đúng như cấu hình `childHandler` trong ví dụ.

## 13. Chẩn đoán lỗi thường gặp

| Biểu hiện | Nguyên nhân thường gặp | Cách sửa |
| --- | --- | --- |
| Handler cuối không nhận dữ liệu | Handler trước không gọi **ctx.fireChannelRead(msg)** | Xác định nơi message được tiêu thụ; thêm trace trước/sau từng bước |
| Server nhận byte nhưng không trả response | Decoder đang chờ frame đầy đủ | Kiểm tra delimiter/length field, kích thước frame và read boundary |
| Handler nhận ByteBuf thay vì String | StringDecoder đặt sai vị trí hoặc không có | Lắp decoder trước business handler |
| Ghi String báo unsupported message type | StringEncoder không nằm trên outbound path | Kiểm tra vị trí encoder so với context phát write |
| **channelReadComplete** xảy ra nhưng chưa có request | Nhầm chu kỳ đọc với message boundary | Đưa framing vào decoder, không xử lý request dựa riêng vào readComplete |
| Rò rỉ direct memory | Handler nuốt ByteBuf mà quên release | Xem ownership và `ReferenceCountUtil.release` |
| **IllegalReferenceCountException** | Handler vừa forward vừa release, hoặc giữ buffer quá callback | Chuyển tiếp quyền sở hữu đúng cách, retain/copy khi cần |
| Một kết nối lỗi làm cả nhóm client chậm | Handler blocking trên worker EventLoop | Offload có giới hạn, đo event-loop lag và p99 |
| Decoder lỗi liên tục | Giao thức sai hoặc frame vượt giới hạn | Validate input, bắt exception và đóng/reset theo policy |
| TLS byte không giải mã được | SslHandler đặt sau text decoder | TLS phải xử lý ciphertext trước decoder plaintext |
| Unit test PASS nhưng socket thật không hoạt động | EmbeddedChannel không mở network socket | Thêm integration test TCP/UDP và timeout |
| Thông điệp đã xử lý vẫn chạy vào Tail | Handler vô tình `fireChannelRead` sau khi consume | Chọn rõ consume hay forward; tránh xử lý lặp |

### Quy trình debug một message

Khi gặp lỗi, xác định **Channel id**, đường transport (TCP hay UDP), số byte raw đã đọc, trạng thái decoder, kiểu message tại từng context, vị trí mà propagation dừng và kết quả outbound. Giữ trace ở mức đủ ngắn để không biến logging thành nút thắt EventLoop. Với data nhạy cảm, log **độ dài/type/message ID** thay vì dump nội dung payload.

## 14. Bài tập thực hành

### Bài tập A — Mô phỏng propagation

Cho pipeline:

~~~text
Head -> A(inbound) -> B(outbound) -> C(inbound) -> D(inbound) -> Tail
~~~

A gọi `ctx.fireChannelRead(msg)`; C kiểm tra message rồi **không forward**; D có nhận message không? Nếu C nhận **ByteBuf** và chỉ `return`, xảy ra điều gì? Sửa C để một nhánh chuyển tiếp, một nhánh drop và giải phóng message đúng.

### Bài tập B — TCP stream chia đoạn

Sử dụng pipeline từ ví dụ server. Gửi lần lượt hai lần:

~~~text
Read 1: "PING\nHEL"
Read 2: "LO\n"
~~~

Dự đoán số lần RawReadProbe chạy và số command handler nhận được, giả sử transport phát đúng hai sự kiện channelRead. Kiểm tra kết quả qua EmbeddedChannel và giải thích vì sao kết quả handler phụ thuộc decoder chứ không phụ thuộc số lần socket read.

### Bài tập C — So sánh ctx.fire và pipeline.fire

Viết ba inbound handler A, B, C có log mỗi lần chạy. Trong B, đổi `ctx.fireChannelRead(msg)` thành `ctx.pipeline().fireChannelRead(msg)`. Giải thích tại sao có thể tạo vòng lặp xử lý. Sửa code dùng đúng cơ chế forward.

### Bài tập D — Xử lý message lỗi

Mở rộng **NonEmptyValidator** để từ chối dòng dài hơn giới hạn ứng dụng, ví dụ 128 ký tự Unicode; phân biệt **giới hạn ký tự** với **giới hạn byte UTF-8** của frame decoder. Thiết kế response `ERR` và ghi metric mà không giữ ByteBuf quá callback.

### Bài tập E — TLS và backpressure

Thêm `SslHandler` ở đầu child pipeline, giải thích thay đổi đối với raw probe và decoder khi dữ liệu vào là ciphertext. Đặt giới hạn số command chờ xử lý, tạm ngừng đọc khi vượt ngưỡng và nêu chính xác điều kiện khôi phục đọc. Không dùng `Thread.sleep` trong handler.

### Bài tập F — Kiểm thử lifecycle

Thêm observer cho **channelRegistered, channelActive, channelRead, channelReadComplete, channelInactive**; mở một TCP client thật, gửi hai dòng, đóng kết nối. Ghi lại loại event và giải thích vì sao số `channelReadComplete` không thể dùng để đếm request. Phân biệt log từ parent ServerChannel với log của accepted child Channel.

### Câu hỏi tự đánh giá

1. Vì sao inbound handler trong pipeline được gọi theo thứ tự **Head → Tail**, nhưng outbound handler đi về phía Head?
2. `ctx.fireChannelRead(msg)` và `ctx.pipeline().fireChannelRead(msg)` khác nhau ở điểm bắt đầu nào?
3. Handler nào chịu trách nhiệm tách frame TCP: transport, LineBasedFrameDecoder hay CommandHandler?
4. Một sự kiện ByteBuf inbound có thể sinh ra bao nhiêu sự kiện String inbound sau decoder?
5. Vì sao **channelReadComplete** không có nghĩa một application message đã hoàn chỉnh?
6. Một handler **ChannelInboundHandlerAdapter** nuốt ByteBuf phải làm gì để tránh leak?
7. **SimpleChannelInboundHandler<ByteBuf>** mặc định quản lý release ra sao?
8. Khi CommandHandler gọi `ctx.writeAndFlush(String)`, StringEncoder phải nằm ở đâu?
9. Vì sao parent ServerChannel pipeline không phải nơi thông thường đặt business handler xử lý TCP payload?
10. EmbeddedChannel kiểm tra được những gì và chưa thể chứng minh điều gì về socket thật?
11. Điều gì thay đổi trên inbound path nếu có **SslHandler** ở đầu pipeline?
12. Khi business executor quá tải, cần kết hợp những cơ chế nào ngoài việc viết handler bất đồng bộ?

**Tiêu chí hoàn thành:** Người học mô tả được toàn bộ đường inbound, biết rõ mỗi handler **forward, transform, consume hay reject** message như thế nào, kiểm thử sự kiện từ ByteBuf đến business handler bằng EmbeddedChannel, giữ đúng ownership ByteBuf và tránh chặn EventLoop khi xử lý thông điệp.

## 15. Tài liệu tra cứu

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — hướng inbound/outbound, Head/Tail và thao tác thay đổi handler.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — phát sự kiện, ghi và vị trí context.
- **Netty 4.1 — ChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html — callback và quy tắc propagation.
- **Netty 4.1 — ChannelInboundHandlerAdapter:** https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandlerAdapter.html — cơ chế forward mặc định.
- **Netty 4.1 — SimpleChannelInboundHandler:** https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html — auto-release.
- **Netty 4.1 — ByteToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html — framing với byte stream và cumulation.
- **Netty 4.1 — LineBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html — tách dòng và giới hạn frame.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử handlers không cần socket.
