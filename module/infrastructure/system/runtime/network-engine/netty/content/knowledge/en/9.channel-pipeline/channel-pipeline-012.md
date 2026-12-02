# Theo dõi một thông điệp qua cả chiều đọc và chiều ghi

## 1. Từ request đến response: một hành trình, hai chiều sự kiện

Một TCP client gửi bản tin **PING** tới server Netty. Server phải nhận các byte, tách khung dữ liệu, giải mã thành thông điệp, xử lý yêu cầu và gửi phản hồi **ACK:PING**. Khi nhìn vào code, toàn bộ hành trình có vẻ chỉ gồm một lần **channelRead0(...)** và một lần **ctx.writeAndFlush(...)**. Thực tế, thông điệp đi qua **hai đường sự kiện khác nhau**:

- **Inbound (chiều đọc):** sự kiện đi từ phía **HeadContext** của ChannelPipeline đến các handler ở phía **TailContext**. Decoder biến byte thô thành message; handler nghiệp vụ có thể tiêu thụ message.
- **Outbound (chiều ghi):** thao tác ghi đi **ngược về HeadContext**, bắt đầu từ **ChannelHandlerContext** đang gọi write hoặc từ **TailContext** nếu dùng **channel.writeAndFlush(...)**. Encoder biến message ứng dụng thành ByteBuf; transport đưa byte ra socket.

Đây là chủ đề **“Theo dõi một thông điệp qua cả chiều đọc và chiều ghi”**, thuộc chương **Pipeline**, module **RUNTIME_NETWORK_ENGINE_NETTY**. Module đặt trọng tâm vào server/client mạng bất đồng bộ với **EventLoop**, **Channel**, **handler**, **codec**, transport **TCP/UDP**, quản lý **ByteBuf**, reference counting, backpressure, TLS, kiểm thử **EmbeddedChannel** và tránh chặn EventLoop.

> Một request được xử lý thành công tại handler không đồng nghĩa phản hồi đã tới ứng dụng phía client. Cần phân biệt **nhận message**, **tạo phản hồi**, **hoàn tất thao tác ghi của Netty** và **ACK ở tầng ứng dụng**.

### Mục tiêu của bài học

Sau khi học, bạn có thể:

1. Vẽ chính xác đường **inbound** và **outbound** trong cùng một pipeline, với điểm bắt đầu và điểm kết thúc của mỗi chiều.
2. Giải thích vai trò của **HeadContext**, **TailContext**, **ChannelHandlerContext**, decoder, encoder và handler nghiệp vụ.
3. Truy vết một frame TCP bị chia thành nhiều lần đọc và một thông điệp phản hồi được bổ sung length prefix.
4. Phân biệt **ctx.write(...)**, **ctx.writeAndFlush(...)** với **channel.write(...)**, **channel.writeAndFlush(...)**.
5. Đọc đúng kết quả **ChannelFuture**, bảo toàn quyền sở hữu **ByteBuf** và tránh chặn **EventLoop**.
6. Thiết lập trace có **message ID**, dùng **EmbeddedChannel** kiểm tra thứ tự các bước mà không cần socket thật.

## 2. Các thành phần tham gia hành trình

Một Netty **Channel** đại diện cho một thực thể I/O; với TCP đã accept, thường là một kết nối tới một client. Mỗi Channel có một **ChannelPipeline** riêng. Pipeline gồm các **ChannelHandlerContext** nối tiếp nhau, mỗi context chứa một handler và biết vị trí của mình trong pipeline.

~~~text
          Danh sách context trong một TCP child Channel

HEAD
  |
  v
WireTrace                (inbound + outbound)
  |
FrameDecoder             (inbound:   ByteBuf -> ByteBuf payload)
  |
FramePrepender           (outbound:  ByteBuf -> framed ByteBuf)
  |
StringDecoder            (inbound:   ByteBuf -> String)
  |
StringEncoder            (outbound:  String  -> ByteBuf)
  |
MessageTrace             (inbound + outbound)
  |
BusinessHandler          (inbound: request -> response)
  |
TAIL
~~~

Tuy các handler được liệt kê từ trên xuống, Netty **không gọi mọi handler trên cả hai chiều**. Handler chỉ nhận những loại sự kiện mà nó hỗ trợ. Một **StringEncoder** có thể đứng giữa hai inbound handler mà không hề nhận callback **channelRead(...)**.

| Thành phần | Quan sát hoặc biến đổi gì? | Đường đi |
| --- | --- | --- |
| **HeadContext** | Đầu nối giữa pipeline và thao tác I/O của Channel | Điểm phát sinh inbound, đích cuối của outbound |
| **WireTrace** | Kích thước ByteBuf gần transport | Cả inbound lẫn outbound |
| **LengthFieldBasedFrameDecoder** | Tách byte stream TCP theo trường độ dài | Inbound |
| **LengthFieldPrepender** | Gắn trường độ dài vào payload gửi ra | Outbound |
| **StringDecoder** | Chuyển payload UTF-8 ByteBuf thành String | Inbound |
| **StringEncoder** | Chuyển String response thành ByteBuf UTF-8 | Outbound |
| **MessageTrace** | Quan sát message ứng dụng trước/sau nghiệp vụ | Cả inbound lẫn outbound |
| **BusinessHandler** | Nhận request, sinh response | Tiêu thụ inbound và phát outbound |
| **TailContext** | Điểm kết thúc dự phòng cho inbound chưa được xử lý | Cuối inbound; điểm khởi đầu khi gọi API write trên Channel |

### Head và Tail là các điểm neo, không phải business handler

**HeadContext** giúp Netty thực hiện I/O thật ở cuối đường outbound. **TailContext** có hành vi dự phòng với các message inbound không được handler nào tiêu thụ; Netty có thể cảnh báo và giải phóng object reference-counted chưa được xử lý. Không nên xem việc request đi đến TailContext là xử lý nghiệp vụ thành công.

Với TCP server, pipeline mô tả trong bài thuộc **accepted child SocketChannel**, cấu hình bằng **ServerBootstrap.childHandler(...)**. Pipeline của **parent ServerChannel** phục vụ accept kết nối mới, không phải nơi thông thường đặt decoder/handler xử lý byte TCP của từng client.

## 3. Inbound: từ socket đến business handler

Xét giao thức minh họa có frame:

~~~text
+-----------------------------+-------------------------+
| 4 byte độ dài (big-endian)   | N byte payload UTF-8   |
+-----------------------------+-------------------------+

Frame request: 00 00 00 04 | 50 49 4E 47
                          |  P  I  N  G
~~~

Trường độ dài là **số byte payload**, không tính chính bốn byte header. Client muốn gửi **PING** sẽ ghi **4 byte chiều dài = 4** rồi **4 byte UTF-8 của PING**. Tổng frame là **8 byte**.

### Bước 1 — EventLoop đọc dữ liệu từ TCP

Transport nhận tín hiệu read-ready, đọc byte từ socket vào một hoặc nhiều **ByteBuf** và phát sự kiện **channelRead(...)** vào child pipeline. Một lần đọc TCP **không phải** một application message: có thể chỉ chứa một phần frame, nhiều frame hoặc các đoạn bất kỳ.

Ví dụ byte đi vào pipeline thành hai đợt:

~~~text
Lần đưa vào pipeline #1: [00 00 00 04 50 49]    6 byte
Lần đưa vào pipeline #2: [4E 47]                2 byte

Cộng lại:                [00 00 00 04 50 49 4E 47]
                         length = 4  P  I  N  G
~~~

### Bước 2 — WireTrace thấy dữ liệu thô

Một observer ở gần HeadContext nhận **ByteBuf** và có thể đọc **readableBytes()** để ghi lại kích thước từng đoạn. Observer muốn chuyển tiếp cùng message sẽ gọi **ctx.fireChannelRead(msg)**.

Lời gọi này **không sao chép ByteBuf**, không tăng reference count và không “bắt đầu lại từ đầu pipeline”. Nó chuyển quyền xử lý sang **inbound context tiếp theo**.

### Bước 3 — FrameDecoder giữ byte chưa đủ khung

**LengthFieldBasedFrameDecoder(maxFrameLength, 0, 4, 0, 4)** đọc 4 byte chiều dài tại offset 0 và **bỏ 4 byte header** khỏi message tạo ra. Ở lần nhận sáu byte đầu, decoder có header đủ nhưng chỉ có hai byte payload; nó **chưa phát một message hoàn chỉnh**. Khi hai byte cuối đến, nó phát **một ByteBuf chứa PING** sang bước tiếp theo.

Một handler đứng trước decoder có thể thấy **hai lần channelRead**, trong khi handler đứng sau decoder chỉ thấy **một lần channelRead với frame hoàn chỉnh**. Đây là lý do **số callback inbound không đồng nghĩa số request ứng dụng**.

### Bước 4 — StringDecoder biến ByteBuf thành String

**StringDecoder** nhận frame ByteBuf của PING và tạo **String** mang giá trị **PING** theo UTF-8. Decoder đảm nhiệm ownership của ByteBuf đầu vào theo API của nó; business handler không cần tự giải phóng ByteBuf cũ vì nó chỉ nhận String.

Với giao thức nhị phân có nhiều trường, bước này có thể là Protobuf decoder hoặc custom decoder trả về một **request object**. Mục tiêu vẫn giống nhau: nghiệp vụ không cần quan tâm TCP đã chia byte thành bao nhiêu lần read.

### Bước 5 — MessageTrace và BusinessHandler xử lý

**MessageTrace** quan sát String PING rồi gọi **ctx.fireChannelRead(msg)**. **BusinessHandler** nhận request và tạo **ACK:PING**. Handler tiêu thụ message và **không cần fireChannelRead thêm**.

Nếu một handler không chuyển tiếp, cần xác định rõ rằng nó **có chủ ý tiêu thụ/loại bỏ** message. Với ByteBuf, handler đang sở hữu dữ liệu phải release đúng khi nuốt message; nếu không, có thể rò rỉ bộ nhớ.

~~~mermaid
flowchart LR
    A["TCP input: 8 byte frame"] --> H["HeadContext"]
    H --> W["WireTrace: ByteBuf"]
    W --> F["LengthFieldBasedFrameDecoder"]
    F --> D["StringDecoder"]
    D --> M["MessageTrace: PING"]
    M --> B["BusinessHandler: PING"]
    B --> R["Tạo ACK:PING"]
~~~

**Chú ý:** sơ đồ mô tả một request đã được ghép đủ. Trong thực tế FrameDecoder có thể nhận nhiều đoạn byte khác nhau trước khi phát ra một message như sơ đồ.

## 4. Outbound: từ response quay về socket

Sau khi business handler quyết định phản hồi, nó gọi:

~~~java
ChannelFuture future = ctx.writeAndFlush("ACK:PING");
~~~

Từ đây, Netty tìm các **outbound handler về phía HeadContext**, không quay lại business handler qua đường inbound. Với pipeline minh họa:

~~~text
BusinessHandler:
    ctx.writeAndFlush("ACK:PING")
          |
          v
MessageTrace:       thấy String "ACK:PING"
          |
          v
StringEncoder:      String -> ByteBuf (8 byte payload)
          |
          v
LengthFieldPrepender: phát header 4 byte và payload 8 byte
          |
          v
WireTrace:          thấy hai lần write: ByteBuf 4 byte và 8 byte
          |
          v
HeadContext:        ghi/flush qua transport TCP
~~~

Response ACK:PING có **8 byte ASCII**; LengthFieldPrepender thêm bốn byte header **00 00 00 08**. **Tổng frame ở tầng giao thức là 12 byte**, nhưng trong Netty 4.1, **LengthFieldPrepender phát ra hai ByteBuf outbound riêng**: một buffer chứa header 4 byte và một buffer chứa payload 8 byte (payload được retain theo hợp đồng encoder). Transport TCP có thể gửi hai buffer này qua một hoặc nhiều lần ghi; peer vẫn phải dựa trên framing, không dựa trên ranh giới lần ghi.

~~~text
00 00 00 08 | 41 43 4B 3A 50 49 4E 47
 length=8     A  C  K  :  P  I  N  G
~~~

Như vậy **cùng một lần xử lý request**, các observer nhìn thấy **các biểu diễn khác nhau của dữ liệu**:

| Vị trí trace | Thời điểm | Kiểu dữ liệu | Nội dung quan sát |
| --- | --- | --- | --- |
| WireTrace inbound | Trước frame decoder | ByteBuf | 6 byte rồi 2 byte |
| MessageTrace inbound | Sau decoder | String | PING |
| BusinessHandler | Sau decode và validate | String | PING |
| MessageTrace outbound | Trước encoder | String | ACK:PING |
| WireTrace outbound | Sau encoder và prepender | ByteBuf | Hai lần write: header 4 byte, payload 8 byte; tổng frame 12 byte |

Không có mâu thuẫn khi một observer báo **2 read events**, observer khác báo **1 request**, và outbound có **1 write event**: chúng quan sát **các tầng khác nhau**.

## 5. Điểm bắt đầu outbound: ctx khác channel

Quy tắc rất dễ gây lỗi là **điểm bắt đầu của thao tác outbound**:

| Cách gọi | Điểm bắt đầu duyệt outbound | Khi nào thường dùng |
| --- | --- | --- |
| **ctx.write(msg)** | Tìm từ context **trước context hiện tại** về phía Head | Handler muốn ghi qua các outbound handler nằm phía trước nó |
| **ctx.writeAndFlush(msg)** | Như trên, đồng thời yêu cầu flush | Trả phản hồi từ business handler |
| **channel.write(msg)** | Bắt đầu từ **TailContext**, tìm về Head | Caller ngoài một handler/context cụ thể |
| **channel.writeAndFlush(msg)** | Bắt đầu từ Tail, tìm về Head và flush | Gửi từ thành phần sở hữu Channel |
| **ctx.pipeline().writeAndFlush(msg)** | Cùng điểm xuất phát theo API pipeline, từ Tail | Gửi từ phạm vi toàn pipeline |

Giả sử pipeline theo thứ tự:

~~~text
HEAD -> EncoderA(out) -> Business(in) -> AuditB(out) -> TAIL
~~~

- Gọi **ctx.writeAndFlush(msg)** trong **Business**: outbound đi **EncoderA → Head**, **AuditB không thấy** sự kiện.
- Gọi **channel.writeAndFlush(msg)**: đường tìm bắt đầu từ Tail, nên **AuditB → EncoderA → Head** đều có thể xử lý.

**Không đủ chỉ để nói “outbound đi từ phải sang trái”**; phải biết thao tác bắt đầu **ở context nào**. Do đó, khi bổ sung tracing, compression, signing, metrics hoặc encoder, cần xác nhận vị trí của handler **so với nơi gọi write**.

### Vì sao lắp StringEncoder ở phía trước BusinessHandler?

Trong ví dụ, business gọi **ctx.writeAndFlush(String)**. Nếu StringEncoder chỉ nằm **phía sau** BusinessHandler, thao tác đó có thể bỏ qua encoder, dẫn đến thông điệp String không được transport xử lý đúng kiểu. Lắp encoder phía trước business trên đường outbound giúp String được chuyển thành ByteBuf trước khi ghi.

### Handler inbound có thể phát outbound

Một **SimpleChannelInboundHandler<String>** tuy là inbound handler vẫn có thể gọi **ctx.writeAndFlush(...)**. Handler không cần phải triển khai interface outbound để **khởi tạo** thao tác ghi; Netty sẽ tìm các outbound handler thích hợp trên phần pipeline phía trước context.

## 6. write, flush và ChannelFuture không cùng nghĩa

**write(...)** chuyển message vào outbound pipeline, có thể để dữ liệu chờ ở buffer; **flush()** yêu cầu đẩy các thao tác write đã xếp xuống transport khi có thể. **writeAndFlush(...)** kết hợp hai thao tác.

~~~java
ChannelFuture a = channel.write(firstMessage);
ChannelFuture b = channel.write(secondMessage);
channel.flush();

a.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("First write failed: " + done.cause());
    }
});
b.addListener((ChannelFutureListener) done -> {
    if (!done.isSuccess()) {
        System.err.println("Second write failed: " + done.cause());
    }
});
~~~

Trong code trên, giả định **firstMessage** và **secondMessage** đã ở dạng/kiểu được pipeline xử lý. Future của mỗi lần write cho biết kết quả thao tác riêng; **channel.flush()** không trả về một ChannelFuture cho toàn bộ batch.

### ChannelFuture hoàn tất đến đâu?

Một **ChannelFuture** của **writeAndFlush(...)** được hoàn tất khi thao tác ghi kết thúc theo **ngữ nghĩa Netty/transport**:

- **isSuccess()**: thao tác ghi ở phía Netty đã thành công.
- **cause()**: nguyên nhân nếu thao tác thất bại.
- **addListener(...)**: callback khi kết quả có sẵn; không cần chặn thread.

Nó **không phải** bằng chứng rằng:

- TCP peer đã đọc dữ liệu.
- Decoder phía client đã tạo xong response object.
- Client đã ghi dữ liệu vào database.
- Ứng dụng phía client đã xác nhận một giao dịch nghiệp vụ.

Đối với yêu cầu cần xác nhận, hãy bổ sung **request ID**, **response ID** hoặc ACK ở tầng giao thức ứng dụng. **TCP ACK** của transport cũng không thay thế ACK nghiệp vụ.

### Không đợi writeFuture trong EventLoop

~~~java
// SAI trong channelRead0 hoặc callback EventLoop:
ctx.writeAndFlush(response).sync();
~~~

Lời gọi **sync()/await()/get()** trên EventLoop có nguy cơ chặn hoặc deadlock: chính EventLoop đang chờ có thể cần chạy để thao tác ghi hoàn tất. Mẫu phù hợp:

~~~java
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Một **ChannelFutureListener** thường được thông báo trên executor của Future/Channel; listener cũng phải **ngắn, không blocking**. Trong ví dụ phía dưới dùng listener để đóng Channel nếu ghi lỗi; sản phẩm thật có thể cần chính sách khác.

## 7. Ví dụ end-to-end: TCP server có trace cả hai chiều

Ví dụ Java sử dụng **Netty 4.1.x**. Để chạy, dự án cần dependency các module Netty tương ứng; trong bài thực hành nhỏ có thể sử dụng **io.netty:netty-all** cùng một phiên bản Netty 4.1.x. Server bind **127.0.0.1:9000** để chỉ phục vụ local.

Các lựa chọn của ví dụ:

- Giao thức: **4 byte length field + UTF-8 payload**.
- Request: **PING**; response: **ACK:PING**.
- **WireTrace** quan sát ByteBuf gần transport (cả đọc lẫn ghi).
- **MessageTrace** quan sát String ở tầng ứng dụng (cả đọc lẫn ghi).
- **ReplyHandler** tiêu thụ String và trả response qua **ctx.writeAndFlush(...)**.
- **TraceSink** là callback dùng cho mục đích học: production cần log/metric có giới hạn và tránh ghi payload nhạy cảm.

### 7.1. Mã Java

**RoundTripTraceServer.java**

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.ChannelPromise;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.function.Consumer;

public final class RoundTripTraceServer {
    // maxFrameLength bao gồm 4 byte header.
    static final int MAX_FRAME_BYTES = 1024 + 4;

    static final class WireTrace extends ChannelDuplexHandler {
        private final Consumer<String> trace;

        WireTrace(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof ByteBuf) {
                trace.accept("wire.in:" + ((ByteBuf) msg).readableBytes());
            }
            // Chuyển tiếp cùng đối tượng, không release.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof ByteBuf) {
                trace.accept("wire.out:" + ((ByteBuf) msg).readableBytes());
            }
            // Tầng phía trước/transport hoàn tất promise gốc.
            ctx.write(msg, promise);
        }
    }

    static final class MessageTrace extends ChannelDuplexHandler {
        private final Consumer<String> trace;

        MessageTrace(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            if (msg instanceof String) {
                trace.accept("message.in:" + msg);
            }
            ctx.fireChannelRead(msg);
        }

        @Override
        public void write(ChannelHandlerContext ctx, Object msg,
                          ChannelPromise promise) {
            if (msg instanceof String) {
                trace.accept("message.out:" + msg);
            }
            ctx.write(msg, promise);
        }
    }

    static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        private final Consumer<String> trace;

        ReplyHandler(Consumer<String> trace) {
            this.trace = trace;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String request) {
            trace.accept("business.in:" + request);
            ctx.writeAndFlush("ACK:" + request)
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            trace.accept("pipeline.error:" +
                cause.getClass().getSimpleName());
            ctx.close();
        }
    }

    static void installPipeline(ChannelPipeline p,
                                Consumer<String> trace) {
        p.addLast("wireTrace", new WireTrace(trace));
        p.addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_FRAME_BYTES, 0, 4, 0, 4));
        p.addLast("framePrepender",
            new LengthFieldPrepender(4));
        p.addLast("stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8));
        p.addLast("stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8));
        p.addLast("messageTrace", new MessageTrace(trace));
        p.addLast("business", new ReplyHandler(trace));
    }

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        Consumer<String> sink = event ->
                            System.out.println(
                                ch.id().asShortText() + " " + event);
                        installPipeline(ch.pipeline(), sink);
                    }
                });

            Channel listening = server.bind(
                new InetSocketAddress("127.0.0.1", 9000))
                .sync() // Chờ trong main thread, không trong EventLoop.
                .channel();

            System.out.println("Listening: 127.0.0.1:9000");
            listening.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }
}
~~~

### 7.2. Vì sao thứ tự lắp handler này hoạt động?

Theo hướng danh sách **HEAD → TAIL**, ta cố ý lắp:

~~~text
wireTrace -> frameDecoder -> framePrepender
  -> stringDecoder -> stringEncoder -> messageTrace -> business
~~~

**Inbound** bỏ qua **framePrepender** và **stringEncoder**. Hai handler đó chỉ hỗ trợ outbound. Chuỗi inbound thực tế là:

~~~text
wireTrace (ByteBuf thô)
 -> frameDecoder (ByteBuf payload)
 -> stringDecoder (String)
 -> messageTrace (String)
 -> business (String)
~~~

**Outbound** bắt đầu ở context của **business**, đi ngược lại:

~~~text
messageTrace (String)
 -> stringEncoder (ByteBuf payload)
 -> framePrepender (ByteBuf có length header)
 -> wireTrace (ByteBuf frame)
 -> HEAD (transport)
~~~

Nếu đặt **messageTrace trước stringEncoder** trong danh sách, outbound messageTrace có thể thấy ByteBuf thay vì String, tùy vị trí ghi. Nếu đặt **wireTrace sau frameDecoder**, observer không còn thấy dữ liệu thô ngay trước decoding. Vị trí của tracing handler quyết định **ý nghĩa của số liệu đo được**.

### 7.3. Phân biệt trace minh họa và logging production

Đoạn code dùng **System.out.println** và ghi nguyên payload vì dữ liệu là **PING/ACK:PING** trên loopback. Đây không phải cách log production cho dịch vụ có payload lớn hoặc nhạy cảm:

- Không log trực tiếp token, mật khẩu, dữ liệu cá nhân hoặc nội dung request không kiểm soát.
- Ưu tiên **Channel ID, message ID, loại message, byte count, timestamp, error code và latency**.
- Dùng logging/metrics bất đồng bộ có giới hạn, sampling, rate limit và retention policy.
- Đừng biến trace thành công việc blocking lâu trong EventLoop; một EventLoop phục vụ nhiều Channel.

## 8. Kiểm thử đường inbound–outbound bằng EmbeddedChannel

**EmbeddedChannel** cho phép đưa ByteBuf vào pipeline, nhận ByteBuf outbound và kiểm tra **thứ tự các sự kiện ở handler**. Không cần mở socket thật; nhờ đó test không phụ thuộc cổng 9000.

Test JUnit 5 dưới đây được đặt cùng package với **RoundTripTraceServer**, để truy cập phương thức **installPipeline(...)**.

**RoundTripTraceServerTest.java**

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class RoundTripTraceServerTest {
    @Test
    void splitRequestTraversesInboundAndOutboundInExpectedOrder() {
        List<String> events = new ArrayList<>();
        EmbeddedChannel channel = new EmbeddedChannel();
        RoundTripTraceServer.installPipeline(
            channel.pipeline(), events::add);

        ByteBuf responseHeader = null;
        ByteBuf responsePayload = null;
        try {
            // Header length=4 và hai byte đầu của PING.
            ByteBuf part1 = Unpooled.buffer()
                .writeInt(4)
                .writeBytes(new byte[] {'P', 'I'});
            channel.writeInbound(part1);
            assertNull(channel.readOutbound());

            // Hai byte còn lại khiến decoder phát một frame hoàn chỉnh.
            channel.writeInbound(
                Unpooled.copiedBuffer(
                    "NG", StandardCharsets.UTF_8));

            // LengthFieldPrepender phát header và payload riêng.
            responseHeader = channel.readOutbound();
            responsePayload = channel.readOutbound();
            assertNotNull(responseHeader);
            assertNotNull(responsePayload);
            assertEquals(8, responseHeader.readInt());
            assertEquals("ACK:PING",
                responsePayload.toString(StandardCharsets.UTF_8));
            assertNull(channel.readOutbound());

            assertEquals(Arrays.asList(
                "wire.in:6",
                "wire.in:2",
                "message.in:PING",
                "business.in:PING",
                "message.out:ACK:PING",
                "wire.out:4",
                "wire.out:8"
            ), events);
        } finally {
            if (responseHeader != null) {
                // readOutbound chuyển ownership cho test.
                responseHeader.release();
            }
            if (responsePayload != null) {
                responsePayload.release();
            }
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Ý nghĩa của assertion

Test xác nhận tất cả các điểm:

1. **WireTrace** nhận hai đoạn raw TCP dài **6** và **2 byte**.
2. **FrameDecoder** chưa chuyển request cho business sau đoạn đầu.
3. Khi đủ byte, **MessageTrace** chỉ nhìn thấy một String PING.
4. **BusinessHandler** nhận PING **một lần**.
5. Phản hồi đi qua **MessageTrace outbound** khi vẫn là String.
6. **StringEncoder + LengthFieldPrepender** tạo frame logic **12 byte**; **WireTrace outbound** quan sát riêng header 4 byte và payload 8 byte do prepender phát ra.
7. Test đọc **hai ByteBuf outbound** rồi **release() cả hai** để tránh rò rỉ.

Test **không chứng minh** kernel đã ghi dữ liệu ra mạng, peer nhận được phản hồi, hoặc Netty EventLoopGroup với hàng nghìn kết nối vận hành hiệu quả. Đó là việc của integration/load test với socket thật.

### Bài kiểm thử bổ sung nên có

Tạo một input gồm **hai frame liên tiếp trong một ByteBuf**, ví dụ PING và PONG. Xác minh có **hai lần message.in**, **hai lần business.in** và **hai frame logic outbound** (trong ví dụ với LengthFieldPrepender, thông thường là **bốn ByteBuf outbound**: hai header và hai payload). Thêm trường hợp **frame length vượt MAX_FRAME_BYTES**; kiểm tra decoder phát lỗi, Channel được đóng theo policy và **ByteBuf không bị giữ lại**.

Đối với test lỗi encoder, đưa vào một outbound handler chủ động **promise.tryFailure(cause)** trước khi chuyển xuống transport, xác minh ChannelFutureListener thấy failure. Đừng tự gọi **setSuccess()** sớm khi handler còn chuyển tiếp **ctx.write(msg, promise)**.

## 9. Có nên gắn message ID để theo dõi toàn bộ round trip?

**Channel ID** xác định một kết nối, **không xác định riêng mỗi request**. Nếu cùng một Channel xử lý nhiều request chồng lấp, chỉ log Channel ID sẽ không đủ để ghép inbound request và outbound response.

Một giao thức thực tế có thể đưa **request ID** vào message hoặc metadata sau decode:

~~~text
Request  {id=41, command="PING"}
Response {id=41, result="ACK:PING"}

Request  {id=42, command="FETCH"}
Response {id=42, result="..." }
~~~

Khi request và response đều mang ID, có thể đo các mốc:

| Mốc | Sự kiện quan sát | Ý nghĩa |
| --- | --- | --- |
| T1 | Frame inbound được decoder phát | Đã nhận đủ message từ byte stream |
| T2 | Business handler bắt đầu xử lý | Thời điểm thực thi nghiệp vụ |
| T3 | Business handler tạo response và gọi write | Đã có kết quả để gửi |
| T4 | ChannelFuture ghi hoàn tất | Kết quả thao tác ghi theo Netty/transport |
| T5 | Client xác nhận đã xử lý (nếu có) | ACK nghiệp vụ riêng |

**T1 đến T4** có thể được đo trong server; **T5** cần định nghĩa giao thức phản hồi/ack. Không tính “network round-trip latency” chỉ bằng hiệu số giữa **T1 và T4**; đó là một phần độ trễ phía server.

### Lưu ý với nhiều request bất đồng bộ

Nếu business handler chuyển việc sang **executor có giới hạn**, request 42 có thể hoàn tất trước request 41. Mặc dù inbound được đọc tuần tự, **thứ tự business completion và outbound response không mặc nhiên còn giống thứ tự inbound** sau khi offload. Giao thức cần một trong hai cách:

- Có **request ID** để client correlate response, cho phép trả lời ngoài thứ tự.
- Duy trì **response ordering** bằng bộ điều phối theo Channel khi protocol yêu cầu, nhưng phải giới hạn queue và timeout.

Không dùng biến trạng thái mutable duy nhất trong handler để lưu “ID của request gần nhất” nếu một Channel có nhiều request đang chạy; response có thể bị gắn nhầm ID.

## 10. Quan sát lỗi và lifecycle trên cả hai chiều

Một request không đi qua toàn bộ hành trình khi gặp một trong các tình huống:

| Điểm thất bại | Điều bạn nhìn thấy | Cách xử lý |
| --- | --- | --- |
| Socket đóng trước khi đủ frame | WireTrace có byte nhưng không có message.in | Decoder/close policy cần giải quyết frame dở dang |
| Frame length vượt giới hạn | Decoder báo lỗi | Log mã lỗi, đóng hoặc resync theo giao thức |
| Decoder nhận dữ liệu không hợp lệ | Chưa tạo được request object | Xử lý exception, không đẩy dữ liệu hỏng sang nghiệp vụ |
| Validation từ chối | MessageTrace có thể thấy request; business không thấy | Quy định response lỗi hoặc drop, release đúng |
| Business handler throw exception | Không có message.out hợp lệ | exceptionCaught, xử lý failure và đóng nếu cần |
| Encoder/outbound handler từ chối | Có message.out nhưng chưa có wire.out | Quan sát promise/ChannelFuture failure |
| Transport ghi thất bại | Có wire.out nhưng writeFuture failure | Đóng/retry theo chính sách; không giả định peer chưa nhận gì |
| Client đọc chậm | Pending outbound tăng, writable=false | Backpressure, giới hạn queue/byte, timeout |

### channelReadComplete không phải response complete

**channelReadComplete()** đánh dấu kết thúc một chu kỳ đọc mà Netty/transport vừa thực hiện. Nó không xác nhận frame đã đủ, business xử lý xong hay phản hồi đã được flush đến peer.

Tương tự, **channelInactive()** thể hiện Channel không còn active, không phải event “transaction complete”. Nếu một request cần semantics chắc chắn, thiết kế trạng thái giao dịch và ACK ở tầng ứng dụng.

### Dùng exceptionCaught đúng phạm vi

Một inbound handler có thể chuyển lỗi bằng **ctx.fireExceptionCaught(cause)**. Handler cuối chịu trách nhiệm policy cuối cùng: ghi metric, trả thông báo lỗi phù hợp, release tài nguyên hoặc đóng Channel. Không được nuốt exception chỉ để trace vẫn tiếp tục khi decoder đã mất đồng bộ với framing.

## 11. ByteBuf ownership xuyên suốt pipeline

Chữ “thông điệp” che giấu một chi tiết quan trọng: tại các vị trí khác nhau, dữ liệu có thể là **ByteBuf**, **String**, **POJO**, **DatagramPacket** hoặc một object khác. Mỗi kiểu có hợp đồng ownership riêng.

| Tình huống | Quy tắc |
| --- | --- |
| Observer **chỉ nhìn** ByteBuf và gọi **ctx.fireChannelRead(msg)** | **Không release** hoặc retain vô cớ; chuyển tiếp cùng quyền sở hữu |
| Outbound handler **chỉ trace** rồi gọi **ctx.write(msg, promise)** | Không hoàn tất promise sớm, không release message sau khi chuyển |
| Handler **nuốt** ByteBuf | Release ownership đang giữ, thường qua **ReferenceCountUtil.release(msg)** |
| **SimpleChannelInboundHandler<ByteBuf>** nhận dữ liệu | Theo mặc định, nó tự release inbound sau **channelRead0** |
| Handler auto-release muốn echo lại cùng ByteBuf | **retain()** trước khi gửi để outbound có reference count phù hợp |
| Test **readOutbound()** nhận ByteBuf | Test phải release buffer sau khi assert |
| Decoder biến ByteBuf thành String | Decoder quản lý ByteBuf nguồn; String không có Netty reference count |

### Ví dụ nhỏ: echo ByteBuf trực tiếp

~~~java
final class RawEchoHandler
        extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        // SimpleChannelInboundHandler mặc định sẽ release inbound msg.
        // retain() tạo quyền sở hữu cho outbound pipeline.
        ctx.writeAndFlush(msg.retain())
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

Không áp dụng **retain()** máy móc cho mọi handler. Nếu một **ChannelInboundHandlerAdapter** đang chuyển ByteBuf sang outbound và không tự release inbound, việc retain thêm mà không có nơi release cân bằng có thể gây leak. Luôn vẽ rõ **ai đang sở hữu reference count** ở từng bước chuyển.

### Cảnh báo về tracing ByteBuf

**ByteBuf.toString(...)**, **readBytes(...)** hoặc **readByte()** có các hậu quả khác nhau. Đặc biệt, các thao tác **read*** có thể dịch chuyển **readerIndex** và khiến decoder tiếp theo nhìn thấy payload bị thiếu. Tracing không được vô tình làm thay đổi nội dung hoặc trạng thái đọc của message.

Nếu cần lấy snapshot phục vụ debug, dùng cách đọc **không thay đổi readerIndex** và đặt giới hạn kích thước; tuyệt đối tránh dump toàn bộ ByteBuf nhạy cảm hoặc lớn trong hot path. Với mã ví dụ, **WireTrace** chỉ đọc **readableBytes()** để không ảnh hưởng nội dung.

## 12. Backpressure và TLS làm đường round trip phức tạp hơn

### 12.1. Backpressure

Một server có thể nhận request nhanh hơn khả năng xử lý, hoặc tạo response nhanh hơn tốc độ client đọc. Điều này khiến inbound task queue, outbound buffer và memory tăng, dù mỗi callback đều được viết bất đồng bộ.

- **Line/length frame limits** bảo vệ decoder khỏi payload không giới hạn.
- **Bounded executor queue** giới hạn công việc offload từ EventLoop.
- **Channel.isWritable()** và **WriteBufferWaterMark** phản ánh điều kiện writability ở tầng Netty, là tín hiệu giảm nguồn sinh outbound message.
- **channelWritabilityChanged(...)** cho phép xem xét khi nào tiếp tục sinh dữ liệu từ hàng đợi **có giới hạn**.
- **AUTO_READ=false** có thể giảm inbound pressure nếu có chính sách **bật đọc lại rõ ràng**; không được tắt rồi bỏ quên.

**Không gọi sync()/await(), Thread.sleep(...) hoặc busy-wait để “chờ socket rảnh” trên EventLoop**. Một EventLoop thường phục vụ nhiều Channel; chặn một callback làm tăng latency cho các Channel khác.

### 12.2. TLS

Nếu server dùng TLS, **SslHandler** thường nằm gần đầu child pipeline, **trước frame decoder**:

~~~text
Inbound:
socket ciphertext -> WireTrace -> SslHandler (decrypt)
  -> FrameDecoder -> StringDecoder -> MessageTrace -> business

Outbound:
business -> MessageTrace -> StringEncoder -> FramePrepender
  -> SslHandler (encrypt) -> WireTrace -> socket ciphertext
~~~

Khi đó, WireTrace nằm **trước SslHandler theo chiều inbound**, nên nó thấy **ciphertext**, không phải payload plaintext PING. Outbound tương ứng nhìn thấy dữ liệu **đã mã hóa**. Kích thước TLS record/handshake khiến số byte wire khác chiều dài frame ứng dụng.

**TCP connect/accept thành công không có nghĩa TLS handshake đã hoàn tất**; với SslHandler, cần theo dõi handshake future và policy timeout riêng. Đừng suy từ trace outbound rằng peer đã xác thực chứng chỉ hay hoàn thành nghiệp vụ.

### 12.3. UDP

Với UDP, Netty thường nhận **DatagramPacket** chứa **content()**, **sender()** và **recipient()**. Một datagram có ranh giới độc lập, không cần TCP length-field decoder chỉ để tách hai datagram khác nhau.

~~~text
Inbound UDP: DatagramChannel -> PacketTrace -> DatagramHandler
Outbound UDP: DatagramHandler -> PacketTrace -> DatagramChannel
~~~

Trace cần giữ địa chỉ gửi/nhận của từng packet, không giả định có một accepted child Channel cho mỗi client như TCP. Datagram có thể mất, đảo thứ tự hoặc bị loại bỏ khi buffer nhận không đủ; **ChannelFuture của UDP write thành công không phải chứng nhận datagram đã đến nơi**. Quy tắc reference counting của **DatagramPacket/ByteBufHolder** vẫn phải tuân thủ.

## 13. Những sai lầm thường gặp khi truy vết

**Sai lầm 1 — Cho rằng inbound luôn chạy đến TailContext.** Business handler thường tiêu thụ message; khi đã xử lý, nó không nhất thiết gọi fireChannelRead tiếp.

**Sai lầm 2 — Đếm channelRead ở mọi vị trí bằng nhau.** Frame decoder có thể giữ nhiều raw reads rồi phát một message, hoặc phát nhiều message từ một raw read.

**Sai lầm 3 — Đọc data trong trace làm dịch readerIndex.** Trace có thể khiến frame decoder hoạt động sai. Quan sát không được làm thay đổi message nếu không có chủ ý.

**Sai lầm 4 — Đặt outbound observer ở phía sau business rồi gọi ctx.writeAndFlush.** Observer không nằm trên đường tìm outbound bắt đầu từ context business; hãy xác định lại vị trí hoặc dùng channel.writeAndFlush nếu semantics phù hợp.

**Sai lầm 5 — Coi writeFuture success là ACK của client.** Nó chỉ phản ánh trạng thái thao tác Netty/transport; application ACK cần message và correlation ID riêng.

**Sai lầm 6 — Tự setSuccess cho ChannelPromise ngay khi forward.** Khi handler gọi **ctx.write(msg, promise)**, cần để tầng tiếp theo/transport hoàn tất promise. SetSuccess sớm có thể che giấu lỗi thật.

**Sai lầm 7 — Trace ByteBuf mà quên ownership.** Forward rồi release có thể dùng buffer đã giải phóng; giữ reference không release gây direct memory leak.

**Sai lầm 8 — Gắn một mutable trace list vào handler chia sẻ giữa nhiều Channel.** Hai Channel có thể xử lý song song trên các EventLoop khác nhau. Tách trace theo Channel/request hoặc dùng sink thread-safe có giới hạn.

**Sai lầm 9 — Ghi log payload không giới hạn trong EventLoop.** Có thể lộ dữ liệu nhạy cảm và tạo blocking I/O/lượng log khổng lồ. Log metadata hoặc sample có kiểm soát.

**Sai lầm 10 — Tưởng EmbeddedChannel mô phỏng mạng thật.** Nó kiểm tra pipeline; socket kernel, TLS handshake, packet loss và throughput cần kiểm thử tích hợp/tải.

## 14. Bài tập thực hành

### Bài tập A — Vẽ lại đường đi

Cho pipeline:

~~~text
HEAD -> RawTrace -> FrameDecoder -> FrameEncoder
  -> MessageDecoder -> MessageEncoder -> BizTrace -> BizHandler -> TAIL
~~~

1. Vẽ đường inbound khi nhận một TCP frame hợp lệ.
2. Vẽ đường outbound khi **BizHandler** gọi **ctx.writeAndFlush(response)**.
3. Chỉ ra outbound handler nào không chạy nếu nó được đặt **sau BizHandler**.
4. Chỉ ra mỗi trace nhìn thấy kiểu **ByteBuf/String** nào.

### Bài tập B — Một frame chia thành ba lần đọc

Thay input ở test bằng ba lần:

~~~text
Read #1: 00 00
Read #2: 00 04 50
Read #3: 49 4E 47
~~~

Dự đoán có bao nhiêu **wire.in**, **message.in**, **business.in** và **wire.out** events. Chạy test và giải thích khi nào decoder phát message hoàn chỉnh.

### Bài tập C — Hai request trong một ByteBuf

Ghép hai frame PING và PONG thành một ByteBuf rồi đưa vào **writeInbound(...)**. Kiểm tra hai response ACK:PING và ACK:PONG có length prefix đúng. Phân biệt số lượng **raw read events** với số lượng **decoded request events**.

### Bài tập D — Thay vị trí MessageTrace

Chuyển **MessageTrace** lên trước **StringDecoder** và **StringEncoder**. Trình bày kiểu message mà handler có thể quan sát ở inbound/outbound, sau đó sửa code để chỉ ghi **loại dữ liệu và kích thước** thay vì giả định luôn là String.

### Bài tập E — Bổ sung request ID

Thay String request đơn giản bằng đối tượng **Request(id, command)** và response **Response(id, result)**. Mô tả cách thêm decoder/encoder, log ID ở hai chiều, đo thời gian **T1→T4** và phân biệt nó với application ACK tại client.

### Bài tập F — Giả lập write failure

Thêm một outbound handler từ chối message chứa một dấu hiệu đặc biệt, **release object nếu đang sở hữu và nuốt message**, rồi gọi **promise.tryFailure(...)**. Kiểm tra listener nhận failure, không có ByteBuf outbound, Channel xử lý đúng policy lỗi và không còn reference leak.

### Bài tập G — Truy vết dưới backpressure

Giả sử client ngừng đọc; server tiếp tục tạo 10.000 response. Thiết kế chỉ số trace/metric gồm **pending outbound bytes**, **isWritable()**, **write completion failures**, độ dài business queue và latency. Giải thích cách dừng nguồn phát có giới hạn mà không chặn EventLoop.

### Câu hỏi tự đánh giá

1. Sự kiện inbound bắt đầu từ đâu trong ChannelPipeline?
2. Tại sao outbound thường duyệt theo chiều ngược inbound?
3. **ctx.writeAndFlush(...)** khác **channel.writeAndFlush(...)** ở điểm bắt đầu nào?
4. Tại sao hai lần raw read có thể chỉ tạo một callback ở business handler?
5. Vì sao FrameDecoder cần giữ dữ liệu khi chưa có đủ 4 byte length và toàn bộ payload?
6. StringEncoder đứng ở đâu để phản hồi từ business context được chuyển thành ByteBuf?
7. Khi một outbound handler chuyển tiếp **ctx.write(msg, promise)**, ai nên hoàn tất promise?
8. **channelReadComplete** có đảm bảo đã tạo đủ một application request không?
9. Vì sao **readOutbound()** của EmbeddedChannel đòi test quản lý reference count?
10. Tại sao không nên coi writeFuture thành công là giao dịch của peer đã thành công?
11. Khi có TLS, observer phía nào sẽ nhìn thấy ciphertext, phía nào nhìn thấy plaintext?
12. Request ID cần thiết thế nào khi một Channel có nhiều request chưa hoàn tất?

**Tiêu chí hoàn thành:** Người học có thể theo dõi một request **từ raw ByteBuf qua decoder đến business**, quan sát response **từ String qua encoder và framing về transport**, kiểm tra đường đi bằng **EmbeddedChannel**, giải thích kết quả **ChannelFuture**, và tránh làm sai **ownership, thứ tự handler, bảo mật log hoặc EventLoop**.

## 15. Tài liệu để tra cứu

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — thứ tự inbound/outbound và thay đổi pipeline.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — điểm bắt đầu write/fire event.
- **Netty 4.1 — ChannelDuplexHandler:** https://netty.io/4.1/api/io/netty/channel/ChannelDuplexHandler.html — quan sát cả hai chiều.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — tách TCP frame.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — thêm length prefix outbound.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — kết quả thao tác mạng bất đồng bộ.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — kiểm thử luồng handler không cần socket.
- **Netty 4.1 — ByteBuf:** https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html — chỉ số đọc/ghi, refCnt và bộ nhớ.
