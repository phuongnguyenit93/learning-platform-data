# Đọc theo yêu cầu và chế độ autoRead

> **Chương:** Channel và vòng đời  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, socket có thể **đã nhận byte ở kernel** nhưng ứng dụng chưa muốn đưa dữ liệu đó vào pipeline. Ví dụ server cần xử lý từng đợt request, giới hạn số việc gửi sang database hoặc tạm giảm đọc khi nơi tiêu thụ phản hồi quá chậm. Netty cho phép lựa chọn giữa **đọc tự động (`AUTO_READ = true`)** và **đọc theo yêu cầu (`AUTO_READ = false` kết hợp `read()`)**.

Điểm dễ nhầm là: **`read()` trong Netty là yêu cầu thực hiện một *đợt đọc I/O bất đồng bộ*, không phải lời gọi chặn để trả về một message**, cũng không bảo đảm “một lần gọi `read()` tương ứng đúng một lần `channelRead()`”. Bài này giải thích chính xác mô hình đó và cách áp dụng mà không làm tắc kết nối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò của `ChannelOption.AUTO_READ` và cấu hình `channel.config().setAutoRead(...)`.
2. Phân biệt `Channel.read()`, `ChannelHandlerContext.read()` và callback inbound `channelRead(...)`.
3. Mô tả luồng sự kiện từ `channelActive`, `channelRead`, `channelReadComplete` đến `channelInactive` khi bật/tắt autoRead.
4. Viết TCP server Netty 4.x dùng `childOption(AUTO_READ, false)`, tự khởi động đọc bằng `ctx.read()` và yêu cầu đợt tiếp theo ở `channelReadComplete`.
5. Hiểu vì sao một đợt đọc có thể tạo nhiều `ByteBuf` hoặc nhiều message sau decoder, và vì sao `AUTO_READ=false` không tương đương “mỗi request chỉ một message”.
6. Thiết kế điều tiết inbound bằng số request đang xử lý, hạn mức queue, outbound writability và TCP flow control.
7. Xử lý đúng thread ownership, `ByteBuf` reference counting, shutdown, TLS và đặc điểm UDP.
8. Kiểm thử pipeline với `EmbeddedChannel` và xác định điều gì bắt buộc kiểm tra bằng kết nối TCP thật.

## 2. Cơ chế nền tảng: ai quyết định lúc nào đọc?

Một Netty `Channel` đại diện cho một đầu cuối I/O, chẳng hạn TCP `NioSocketChannel`. `EventLoop` của Channel theo dõi sự kiện liên quan socket và điều phối việc đọc/ghi không chặn. Khi kernel cho biết socket có thể đọc, Netty transport có thể đưa bytes vào `ByteBuf` rồi chuyển chúng qua `ChannelPipeline`:

```mermaid
flowchart LR
    K["Kernel TCP receive buffer"] --> T["Netty transport / EventLoop"]
    T --> D["Frame decoder / message decoder"]
    D --> H["Business handler"]
    H --> R["Outbound response"]
```

Tuy nhiên, không phải lúc nào ứng dụng cũng muốn Netty tiếp tục lấy thêm byte từ socket:

- **Chế độ tự động:** Netty chủ động duy trì việc đọc sau các đợt I/O theo chính sách `AUTO_READ`; ứng dụng tập trung xử lý message.
- **Chế độ thủ công:** Ứng dụng phát yêu cầu `read()` khi sẵn sàng nhận thêm công việc. Sau đợt đọc, ứng dụng quyết định có yêu cầu đợt tiếp theo hay không.

Khi dừng đọc ở Netty, dữ liệu phía mạng **không biến mất**: kernel còn có thể tiếp nhận các byte đang đến vào TCP receive buffer; dần dần TCP receive window có thể giảm, khiến bên gửi bị flow control giới hạn. Đây là một phần của cơ chế backpressure, nhưng không phải công tắc “dừng client ngay lập tức”.

## 3. `AUTO_READ`: mặc định và hai chế độ

`ChannelOption.AUTO_READ` là tùy chọn cấu hình `Channel`. Trong các cấu hình Netty 4.x thông thường, giá trị mặc định là **`true`**.

| Khía cạnh | `AUTO_READ = true` | `AUTO_READ = false` |
| --- | --- | --- |
| Quyết định đọc | Netty tiếp tục yêu cầu đọc theo chính sách transport | Ứng dụng cần chủ động gọi `read()` để tiếp tục |
| Khi Channel active | Có thể tự đọc khi dữ liệu sẵn sàng | Cần có yêu cầu đọc đầu tiên nếu muốn nhận dữ liệu |
| Sau `channelReadComplete` | Netty có thể tự khởi động đợt đọc tiếp | Thường lập lịch `ctx.read()` khi ứng dụng sẵn sàng |
| Dữ liệu TCP tại kernel | Kernel vẫn hoạt động bình thường | Kernel vẫn có thể đệm bytes dù Netty tạm ngừng đọc |
| Phù hợp | Protocol tương tác thông thường, xử lý nhanh | Backpressure inbound, giới hạn in-flight, phối hợp downstream |
| Sai lầm phổ biến | Tưởng handler có thể xử lý blocking không giới hạn | Quên gọi `read()` khiến kết nối “đứng yên” |

**Không được nhầm:** bật `AUTO_READ` không có nghĩa “đọc vô hạn trong một callback”. Netty có cơ chế điều phối I/O, giới hạn mỗi vòng đọc qua receive allocator và xử lý các task EventLoop khác. Tắt `AUTO_READ` cũng **không** bảo đảm không có inbound callback nào khác đã được lên lịch hoặc nằm trong pipeline.

### Cấu hình ban đầu

Với TCP server, thường thiết lập trên **các child SocketChannel**, không phải listening parent:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.AUTO_READ, false)
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline().addLast(new ManualReadHandler());
        }
    });
```

`bossGroup`, `workerGroup` và `ManualReadHandler` được khai báo ở ứng dụng; ví dụ server hoàn chỉnh nằm ở mục 8.

Vì sao dùng `childOption`? Parent `NioServerSocketChannel` cần tiếp tục đọc sự kiện **accept** để nhận client mới. Đặt `option(AUTO_READ, false)` lên listening parent mà không có logic yêu cầu accept tiếp có thể khiến server không tiếp nhận kết nối như mong đợi. Đối với TCP client sử dụng `Bootstrap`, chọn `option(ChannelOption.AUTO_READ, false)` cho chính client Channel.

### Chuyển chế độ khi đang chạy

```java
ChannelConfig config = ctx.channel().config();

config.setAutoRead(false); // Tạm không tự động yêu cầu các đợt đọc mới.
// ... xử lý áp lực / giới hạn công việc ...
config.setAutoRead(true);  // Khôi phục chế độ đọc tự động.
```

Khi chuyển từ `false` sang `true`, cơ chế cấu hình của Netty thường khởi phát yêu cầu đọc tương ứng. **Không cần mặc định gọi thêm `read()` ngay sau `setAutoRead(true)`**; đọc lặp hoặc sự kiện bổ sung có thể phát sinh tùy pipeline/transport.

Gọi `setAutoRead(false)` không hủy các message đã vào pipeline, không thu hồi một handler đang xử lý, và cũng không bảo đảm ngừng ngay đợt đọc đang diễn ra.

## 4. Ba API tên gần giống nhau nhưng khác trách nhiệm

### 4.1. `Channel.read()`: yêu cầu đọc từ đầu cuối Channel

```java
channel.read();
```

Đây là một **outbound operation** của Netty: nó gửi yêu cầu đọc qua outbound handlers trong pipeline, cuối cùng đến transport. Nó **không trả về `ByteBuf` hoặc số byte đã đọc** và không chặn giống `InputStream.read()`. Kết quả xuất hiện bất đồng bộ qua các sự kiện inbound như `channelRead` và `channelReadComplete`.

`Channel.read()` đi vào pipeline từ **TAIL**, nên có thể đi qua các `ChannelOutboundHandler` có phương thức `read(...)`.

### 4.2. `ChannelHandlerContext.read()`: yêu cầu đọc từ vị trí handler

```java
ctx.read();
```

`ctx.read()` cũng khởi phát outbound read, nhưng bắt đầu truyền sự kiện từ **phía trước context hiện tại** về HEAD của pipeline. Khi đang ở handler inbound cuối pipeline, đây thường là cách tự nhiên để yêu cầu đọc đợt tiếp.

Nếu một outbound handler nằm **sau** context hiện tại, `ctx.read()` sẽ không đi qua nó; trong khi `channel.read()` khởi phát từ TAIL. Chi tiết này quan trọng khi pipeline có handler điều khiển đọc hoặc metrics ở những vị trí khác nhau.

### 4.3. `channelRead(...)` là callback *nhận dữ liệu*

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Message inbound từ transport/decoder.
    ctx.fireChannelRead(msg);
}
```

`channelRead` là sự kiện **inbound** đã có dữ liệu/message để xử lý, không phải yêu cầu “hãy đọc thêm”. Nếu handler tiêu thụ `ByteBuf` mà không forward, phải tuân thủ ownership/release. Nếu chỉ quan sát, cần truyền tiếp bằng `fireChannelRead(msg)`.

| Tên | Hướng đi | Ý nghĩa |
| --- | --- | --- |
| `Channel.read()` | Outbound từ TAIL → HEAD | Đề nghị Channel thực hiện đọc bất đồng bộ |
| `ChannelHandlerContext.read()` | Outbound từ phía trước context → HEAD | Đề nghị đọc từ vị trí handler |
| `ChannelInboundHandler.channelRead(...)` | Inbound từ HEAD → TAIL | Xử lý message Netty đã nhận |
| `ChannelInboundHandler.channelReadComplete(...)` | Inbound từ HEAD → TAIL | Kết thúc một đợt đọc, thời điểm cân nhắc flush hoặc yêu cầu đọc tiếp |

## 5. Vòng đời đọc thủ công trên một Channel

Với `AUTO_READ = false`, một mô hình phổ biến là:

```mermaid
sequenceDiagram
    participant K as Kernel TCP socket
    participant E as Netty EventLoop
    participant H as Application handler

    K-->>E: Child Channel đăng ký / trở thành active
    E->>H: channelActive
    H->>E: ctx.read() yêu cầu đọc đầu tiên
    Note over E,K: Chờ readiness nếu chưa có byte
    K-->>E: Có dữ liệu có thể đọc
    E->>H: channelRead(msg1)
    E->>H: channelRead(msg2) nếu cùng đợt
    E->>H: channelReadComplete
    H->>H: Hoàn tất xử lý ngắn / flush
    H->>E: ctx.read() cho đợt tiếp theo
    Note over E,H: Khi pause, không gọi read tiếp cho tới khi sẵn sàng
```

Callback chính:

- `channelActive`: Channel chuyển sang active; với TCP child thường là lúc kết nối đã sẵn sàng trao đổi dữ liệu. Đây là nơi thuận tiện để yêu cầu đọc lần đầu khi autoRead tắt.
- `channelRead` hoặc `channelRead0`: Nhận message inbound. Trên pipeline có frame decoder, một message thường tương ứng một frame đã decode.
- `channelReadComplete`: Đợt đọc hiện tại kết thúc. Có thể flush những phản hồi đã `write` và quyết định lúc nào gọi `read()` tiếp.
- `channelInactive`: Kết nối không còn active. Không tiếp tục yêu cầu đọc; hủy task/timeout gắn với phiên, xử lý buffer còn thuộc ownership của ứng dụng.
- `exceptionCaught`: Lỗi pipeline được chuyển tới handler. Nên có chính sách log, release, đóng kết nối hoặc phản hồi lỗi tùy ngữ cảnh.

**Điểm quan trọng:** Một lần `ctx.read()` thường kích hoạt **một chu kỳ/đợt đọc do transport quản lý**, không phải “một ByteBuf”, “một message” hay “một request nghiệp vụ”. Số callback `channelRead` trong đợt tùy dữ liệu sẵn có, giới hạn của receive allocator, decoder và transport. Decoder có thể phát nhiều message từ **cùng một `ByteBuf`**.

### Tại sao nên cân nhắc đọc tiếp ở `channelReadComplete`?

Ở handler thông thường, có thể làm:

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    if (ctx.channel().isActive()) {
        ctx.read(); // Yêu cầu đợt đọc tiếp theo nếu muốn tiếp tục.
    }
    ctx.fireChannelReadComplete();
}
```

So với gọi `read()` mỗi khi nhận một message, cách này tránh tạo nhiều yêu cầu đọc trong cùng một đợt inbound và khớp trực tiếp với ranh giới đọc do transport quản lý.

Không có quy tắc rằng phải *luôn* gọi đọc tiếp tại đây: nếu đang chờ xử lý bất đồng bộ hoặc hết quota, đợi đến khi consumer sẵn sàng rồi mới đọc tiếp.

## 6. Điều gì xảy ra nếu quên yêu cầu đọc đầu tiên?

Giả sử:

```java
.childOption(ChannelOption.AUTO_READ, false)
.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new MyHandler());
    }
});
```

Và `MyHandler` chỉ override `channelRead` mà **không gọi `read()` ở đâu cả**.

Kết quả dễ gặp:

1. Server vẫn bind, accept và child có thể active bình thường.
2. Client kết nối và gửi dữ liệu TCP.
3. Bytes có thể đã nằm trong kernel receive buffer.
4. Netty child Channel **không tự yêu cầu đọc tiếp** vì `AUTO_READ` đang tắt.
5. Business handler không nhận message; client chờ phản hồi đến timeout.

Đây không nhất thiết là lỗi network hay codec. Kiểm tra trước tiên: **đã có ai gọi `channel.read()`/`ctx.read()` cho child chưa?**

Các điểm đặt đọc đầu tiên thường gồm:

- `channelActive` của child handler;
- sau khi TLS handshake đã hoàn tất hoặc sau bước kích hoạt một phiên theo giao thức (nếu pipeline/TLS vẫn được phép tiến triển);
- callback khôi phục quota/nhận quyền xử lý từ upstream;
- một controller chạy trên executor sở hữu Channel.

Nếu Channel chưa active, không nên giả định `read()` sẽ lập tức đọc được bytes. Với client `Bootstrap` dùng chế độ manual, chỉ bắt đầu khi đã kết nối theo vòng đời thích hợp.

## 7. Lý do `AUTO_READ=false` không phải “mỗi request đọc đúng một message”

Giả sử giao thức TCP dùng newline delimiter:

```text
Client gửi: "one\ntwo\nthree\n"
```

Khi một lần đọc của transport lấy được toàn bộ chuỗi, `LineBasedFrameDecoder` có thể tạo **ba message** `"one"`, `"two"`, `"three"`. Điều này vẫn đúng khi application đã gọi `read()` đúng một lần.

Trong chiều ngược lại, client chỉ gửi `"lo"` mà chưa có `\n`. Transport có thể đọc được hai byte nhưng **framing decoder chưa phát một message**. Nếu application chỉ nhận `String` sau decoder, `channelRead0` chưa chạy, dù đã có một đợt đọc ở transport.

| Sự kiện mạng | Netty transport có thể đọc gì? | Decoder theo dòng phát gì? |
| --- | --- | --- |
| Một đợt nhận `"a\nb\n"` | Một hoặc nhiều `ByteBuf` | Hai message: `a`, `b` |
| Hai đợt nhận `"HE"`, `"LLO\n"` | Các mảnh ByteBuf | Một message `HELLO` khi đủ dòng |
| Một đợt chỉ nhận header của length-prefix | ByteBuf chứa một phần header | Không phát message cho tới khi đủ frame |
| Một đợt hết dữ liệu lúc socket tạm chưa readable | Có thể không có message mới | Ứng dụng cần cơ chế đọc tiếp ở thời điểm phù hợp |

Do đó:

- `AUTO_READ=false` là **điều khiển yêu cầu I/O của Channel**, không phải cơ chế giới hạn số message sau decode.
- Muốn hạn chế số request đang xử lý, phải có **quota/in-flight counter** tại tầng ứng dụng.
- Có thể còn message đã decode, đang pending hoặc đang chạy trong cùng read loop khi bạn tắt autoRead.
- Một ứng dụng chỉ gọi `read()` sau khi request hoàn thành nhưng lại quên trường hợp frame chưa đủ có thể **tự gây deadlock**: decoder cần đọc thêm byte để hoàn thành request, trong khi ứng dụng chỉ đợi request mà chưa có.

**Ngoại lệ cần hiểu đúng:** Một số decoder có trạng thái của Netty, chẳng hạn các decoder kế thừa `ByteToMessageDecoder`, có thể tự yêu cầu đọc thêm trong một số trường hợp chưa decode được message khi `AUTO_READ=false`. Đây là hành vi phụ trợ của decoder cụ thể, **không phải** bảo đảm rằng mọi handler, codec hoặc giao thức nhiều pha đều tự tiến triển khi ứng dụng dừng read. Thiết kế backpressure vẫn phải có lối thoát cho trường hợp thiếu dữ liệu để hoàn thành frame.

Cách đúng là phân biệt **đọc đủ byte để tạo frame** với **đủ khả năng xử lý thêm frame**.

## 8. Ví dụ hoàn chỉnh: TCP echo server đọc theo yêu cầu

Mã Java sau sử dụng API **Netty 4.x** và triển khai một TCP server đọc bằng tay. Giao thức gồm các dòng UTF-8 kết thúc bằng `\n`; response là `ACK: <nội dung>\n`. Server lắp pipeline riêng cho mỗi child SocketChannel, không thay đổi chính sách accept của parent.

Đặt ví dụ trong `ManualReadEchoServer.java` ở một dự án đã khai báo dependency Netty tương ứng.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ManualReadEchoServer {
    private static final int PORT = 9000;
    private static final int MAX_FRAME_LENGTH = 8192;

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                // Parent vẫn auto-read để tiếp tục accept client.
                .option(ChannelOption.SO_BACKLOG, 128)
                // Chỉ child TCP Channel đọc theo yêu cầu.
                .childOption(ChannelOption.AUTO_READ, false)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        configureChildPipeline(ch);
                    }
                });

            Channel server = bootstrap.bind(PORT).sync().channel();
            System.out.println("Manual-read TCP server on :" + PORT);
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Tạo handler mới cho từng kết nối, không dùng chung decoder có state.
    static void configureChildPipeline(Channel channel) {
        channel.pipeline()
            .addLast("frame",
                new LineBasedFrameDecoder(MAX_FRAME_LENGTH))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("echo", new ManualReadHandler());
    }

    public static final class ManualReadHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Với AUTO_READ=false, tự yêu cầu đợt đọc đầu tiên.
            ctx.fireChannelActive();
            ctx.read();
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Một đợt đọc có thể sinh nhiều dòng; write từng response.
            ctx.write("ACK: " + line + "\n")
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            // Gom các response của đợt đọc để flush một lần.
            ctx.flush();

            // Echo xử lý nhanh, nên sẵn sàng yêu cầu đợt tiếp theo.
            if (ctx.channel().isActive()) {
                ctx.read();
            }

            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Phân tích vòng đời của ví dụ

1. `ServerBootstrap.bind(PORT)` tạo listening parent Channel; parent vẫn dùng chính sách đọc mặc định để nhận kết nối.
2. `childOption(ChannelOption.AUTO_READ, false)` áp dụng cho các accepted child SocketChannel.
3. `ChannelInitializer` gọi `configureChildPipeline` và tạo codec/handler riêng cho từng kết nối.
4. Khi một child active, `ManualReadHandler.channelActive` phát `ctx.read()` để yêu cầu **đợt đọc đầu tiên**.
5. Netty transport đọc bytes bất đồng bộ; `LineBasedFrameDecoder` có thể giữ lại byte chưa đủ dòng hoặc phát nhiều dòng trong một đợt.
6. `StringDecoder` đưa từng dòng hoàn chỉnh dưới dạng `String` vào `channelRead0`; handler gọi `ctx.write(...)` để xếp response.
7. `channelReadComplete` flush toàn bộ response đã xếp và gọi `ctx.read()` cho **đợt đọc tiếp theo**. Đây là quyết định điều tiết đơn giản của ví dụ, không hạn chế số request đang xử lý.
8. `StringEncoder` phải ở **trước** `ManualReadHandler` trong pipeline, vì outbound `ctx.write` tìm các handler outbound từ phía trước context hiện tại.
9. `bind(...).sync()` và `closeFuture().sync()` chỉ có ở `main`, không chặn EventLoop callback; sau khi server dừng, hai nhóm EventLoop được shutdown.

**Quan trọng:** Ví dụ này minh họa cách tự kích hoạt read, **không phải cách giới hạn đúng một request mỗi lần**. Vì handler xử lý rất nhanh nên nó lập tức yêu cầu chu kỳ tiếp theo. Để giảm lưu lượng khi downstream chậm, cần chính sách dừng/tiếp tục ở mục 9–11.

### Thử bằng một TCP client

Kết nối đến cổng 9000 bằng TCP client dạng dòng, ví dụ netcat:

```text
Client nhập: ping<newline>
Server trả:  ACK: ping<newline>

Client nhập: hello<newline>
Server trả:  ACK: hello<newline>
```

Cần nhập **ký tự xuống dòng thật**. Nếu client gửi `ping` nhưng không gửi newline, `LineBasedFrameDecoder` chưa tạo message, vì vậy server chưa có response; đây là kết quả đúng của framing chứ không phải lỗi `AUTO_READ`.

## 9. Đọc theo yêu cầu để giới hạn in-flight khi xử lý bất đồng bộ

Một tình huống thực tế hơn là server nhận request rồi gọi database/HTTP client hoặc business service chậm. Không thể giữ EventLoop chờ kết quả bằng `Future.get()` hoặc `Thread.sleep()`; thay vào đó:

1. Decode đủ frame để biết request.
2. Kiểm tra và **cấp permit/in-flight quota** trước khi gửi công việc xuống worker.
3. Không yêu cầu đợt đọc mới nếu quota đã hết.
4. Worker xử lý bên ngoài EventLoop, trả kết quả qua callback bất đồng bộ.
5. Callback gửi công việc về **executor sở hữu state của Channel/handler**; kiểm tra kết nối còn active, hoàn tất response, trả permit.
6. Khi đợt đọc trước đã kết thúc và còn quota, yêu cầu `ctx.read()` tiếp theo.

```mermaid
flowchart TB
    A["channelRead: decoder đã tạo request"] --> B["Tăng in-flight, submit task"]
    B --> C["channelReadComplete: xem quota"]
    C -->|Quota còn| D["ctx.read() cho đợt tiếp"]
    C -->|Quota hết| E["Không gọi read: tạm dừng inbound"]
    B --> W["Business executor xử lý bất đồng bộ"]
    W --> F["Post result về Channel owner executor"]
    F --> G["Giảm in-flight, kiểm tra kết nối"]
    G --> H{"Đợt trước kết thúc và có quota?"}
    H -->|Có| D
    H -->|Chưa| E
```

### 9.1. Quản lý trạng thái đúng executor

Với handler mặc định không gắn custom `EventExecutorGroup`, `ctx.executor()` thường là EventLoop của Channel. Nếu sử dụng custom group, executor của handler **có thể khác** `channel.eventLoop()`. Muốn bảo vệ state của handler theo nguyên tắc thread confinement, hãy tiếp tục trên executor **thực sự chạy callback handler** đó.

Ví dụ mô tả logic một handler theo kiểu **pseudocode**:

```java
// Các field per-Channel: int inFlight; boolean batchEnded;
// int maxInFlight;
// Biến và các hàm hỗ trợ cần định nghĩa, mọi field chỉ sửa trên owner executor.

@Override
protected void channelRead0(ChannelHandlerContext ctx, Request request) {
    inFlight++;

    try {
        workerPool.execute(() -> {
            Result result = processBlocking(request);

            ctx.executor().execute(() -> {
                try {
                    if (ctx.channel().isActive()) {
                        ctx.writeAndFlush(encode(result));
                    }
                } finally {
                    inFlight--;
                    resumeReadIfAllowed(ctx);
                }
            });
        });
    } catch (RejectedExecutionException e) {
        inFlight--;
        rejectOverloadedRequest(ctx);
    }
}

@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    batchEnded = true;
    resumeReadIfAllowed(ctx);
    ctx.fireChannelReadComplete();
}

// Ý tưởng: chỉ yêu cầu một đợt mới khi không có đọc đang chờ,
// đợt cũ đã kết thúc, Channel còn active và chưa vượt quota.
private void resumeReadIfAllowed(ChannelHandlerContext ctx) {
    if (batchEnded && inFlight < maxInFlight
            && ctx.channel().isActive()) {
        batchEnded = false;
        ctx.read();
    }
}
```

Đây là **pseudocode**, không phải class hoàn chỉnh. Cờ `batchEnded` chỉ được đổi từ `false` sang `true` khi nhận `channelReadComplete` của chu kỳ đang xử lý; sau khi yêu cầu chu kỳ tiếp theo, nó được đặt lại thành `false`. Cần cài đặt đầy đủ nhánh worker ném exception (vẫn phải giảm `inFlight`), executor từ chối completion, timeout, đóng Channel và buffer ownership. Phần code chỉ minh họa ý tưởng **hạn mức in-flight**, không phải một state machine đầy đủ để sao chép vào production.

**Bẫy lớn:** Nếu một đợt transport phát nhiều request cùng lúc, `inFlight` có thể **vượt ngưỡng đã chọn trước khi bạn kịp dừng đọc**. Muốn có hard limit cần kiểm tra tại từng message và quyết định reject, giữ trong queue **có giới hạn** hoặc tạm ngắt truyền tiếp tại tầng decoder/ứng dụng. `AUTO_READ` chỉ là một thành phần của backpressure.

### 9.2. Lựa chọn “một request tại một thời điểm”

Nếu protocol yêu cầu tuần tự chặt chẽ, có thể xử lý mỗi request rồi mới nhận thêm, nhưng phải cân nhắc:

- TCP read vẫn có thể đưa **nhiều frame cùng lúc** vào pipeline.
- Không được bỏ các frame đã decode vì hết quota mà không có chính sách xử lý.
- Cần phân biệt byte đã tích lũy trong decoder với request đã chuyển cho business.
- Đợi đến khi “request xử lý xong” rồi mới đọc thêm có thể deadlock với protocol nhiều pha hoặc request chưa đủ bytes.
- Một request chậm có thể gây **head-of-line blocking** cho các request sau.

Trong trường hợp đó, một **serial request queue có giới hạn** hoặc sử dụng request ID/multiplexing đôi khi phù hợp hơn việc cố tạo “một `read()` = một request”.

## 10. `AUTO_READ` và backpressure: hai chiều cần phân biệt

**Inbound pressure** là dữ liệu/request vào nhanh hơn khả năng xử lý. **Outbound pressure** là ứng dụng tạo phản hồi nhanh hơn transport/peer gửi và nhận được. Hai thứ có liên quan nhưng đo ở **những hàng đợi khác nhau**.

| Tín hiệu/thiết lập | Tầng tác động | Ý nghĩa |
| --- | --- | --- |
| `ChannelOption.AUTO_READ` | Chính sách đọc inbound của Channel | Có tự yêu cầu đọc từ transport hay không |
| `channel.read()` / `ctx.read()` | Yêu cầu đọc bất đồng bộ | Cho phép thực hiện một đợt đọc khi ứng dụng muốn |
| `Channel.isWritable()` | Khả năng ghi outbound theo Netty | Tín hiệu producer có thể/không nên tiếp tục ghi |
| `WRITE_BUFFER_WATER_MARK` | Byte pending ở outbound Channel | High/low watermark của Netty, **không phải** socket send buffer |
| `SO_RCVBUF` | TCP kernel receive buffer | Kernel đệm byte chờ ứng dụng đọc |
| `SO_SNDBUF` | TCP kernel send buffer | Kernel đệm byte gửi và thông tin TCP liên quan |
| Giới hạn queue của business executor | Tầng ứng dụng | Số request đang chờ xử lý được kiểm soát |

Một thiết kế có thể tạm tắt `AUTO_READ` khi client/sink chậm, rồi bật lại khi outbound trở nên writable:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    boolean writable = ctx.channel().isWritable();

    if (writable) {
        ctx.channel().config().setAutoRead(true);
    } else {
        ctx.channel().config().setAutoRead(false);
    }

    ctx.fireChannelWritabilityChanged();
}
```

**Đây là mô hình minh họa dành cho Channel đang dùng chế độ đọc tự động**, không ghép máy móc vào handler **manual-read** ở mục 8. Trong manual-read, thường tiếp tục kiểm soát bằng **`read()` có điều kiện** thay vì liên tục đổi `setAutoRead(true/false)`.

### Những cảnh báo quan trọng

1. `isWritable()==false` cho biết **áp lực outbound của Netty**, không nhất thiết receive side cũng phải dừng. Đọc và ghi có thể phục vụ hai luồng nghiệp vụ độc lập.
2. Tắt đọc chỉ vì outbound bị nghẽn có thể **làm deadlock ở tầng giao thức** nếu bên kia cần gửi một thông điệp điều khiển/ACK mới để giải phóng trạng thái.
3. `channelWritabilityChanged` có thể xuất hiện không đúng tại thời điểm ứng dụng đang chờ một permit nghiệp vụ; cần phối hợp **nhiều điều kiện** (quota, in-flight, trạng thái Channel, writable) trước khi resume.
4. Watermark không tự giới hạn các queue khác. Nếu worker pool vẫn nhận vô hạn task, giảm đọc sau đó có thể quá muộn.
5. Nếu đang ở chế độ manual-read, không nên gọi `read()` liên tục khi `isWritable()==false`; nhưng cũng không nên bỏ quên tín hiệu phục hồi khi Channel trở lại writable.
6. Với protocol tương tác, **chậm lại có kiểm soát** thường tốt hơn đóng băng mọi đọc; một hạn mức nhỏ cho control messages có thể cần thiết.

## 11. Đọc ít hơn ảnh hưởng TCP flow control ra sao?

Đối với TCP, kernel của bên nhận thông báo **receive window** cho phía gửi. Khi ứng dụng Netty ngừng đọc:

```mermaid
flowchart TB
    A["Ứng dụng chậm / quota hết"] --> B["Netty không yêu cầu read tiếp"]
    B --> C["Kernel receive buffer còn giữ bytes mới đến"]
    C --> D["TCP advertised receive window có thể giảm"]
    D --> E["Peer bị giới hạn lượng byte gửi chưa được ACK"]
    E --> F["Send buffer / queue của peer có thể tích tụ"]
    F --> G["Backpressure truyền ngược về producer"]
```

Quá trình không xảy ra tức thời; kernel còn có thể đọc, ACK và đệm dữ liệu theo giới hạn hệ điều hành. Nếu client đã gửi nhiều byte, ứng dụng vẫn có thể nhận thêm một số message đã có trước khi dừng đọc hoàn toàn.

Cần phân biệt:

- **TCP flow control:** Bảo vệ khả năng tiếp nhận của kernel phía nhận.
- **TCP congestion control:** Bảo vệ đường mạng trước nghẽn, dựa trên các tín hiệu mạng.
- **Netty `AUTO_READ`:** Quyết định việc ứng dụng yêu cầu transport đọc tiếp.
- **Business backpressure:** Giới hạn số request/task/tài nguyên mà chương trình chấp nhận.

**Không coi `AUTO_READ=false` là công cụ chống DDoS đầy đủ.** Nó không thay thế max frame, rate limit, authentication, connection limits, socket timeouts hay kiểm soát bộ nhớ tổng thể.

## 12. Thread safety và quản lý ByteBuf khi resume đọc

### 12.1. Thao tác Channel từ thread khác

Các API Channel của Netty được thiết kế cho thao tác bất đồng bộ; khi cần bảo vệ trạng thái handler riêng của Channel, có thể đưa quyết định resume về executor phù hợp:

```java
void onBusinessCapacityAvailable(ChannelHandlerContext ctx) {
    ctx.executor().execute(() -> {
        if (!ctx.channel().isActive()) {
            return;
        }

        // Giả sử quota/flags đều do executor này sở hữu.
        if (hasCapacity() && shouldRequestAnotherBatch()) {
            ctx.read();
        }
    });
}
```

`hasCapacity()` và `shouldRequestAnotherBatch()` là hàm ứng dụng tự định nghĩa. **Không dùng `EventLoopGroup.next()` để tùy tiện chọn một EventLoop khác** cho state của Channel đang có owner.

`ctx.executor()` thường bằng `channel.eventLoop()` với handler thông thường, nhưng có thể khác nếu pipeline gắn handler vào `EventExecutorGroup` riêng. Lựa chọn theo nơi thực sự sở hữu mutable state.

### 12.2. Quản lý vòng đời ByteBuf

Netty thường sử dụng `ByteBuf` có **reference counting**. Tắt/bật autoRead không tự giải phóng các buffer đã thuộc ownership của ứng dụng:

- Handler nhận và **tiêu thụ** `ByteBuf` mà không forward: phải release khi xong.
- Handler forward bằng `ctx.fireChannelRead(msg)`: chuyển ownership cho handler sau; không release sớm.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định auto-release message mà nó tiêu thụ sau `channelRead0`; không giữ buffer cho worker sau callback nếu chưa copy hoặc `retain` đúng cách.
- Decoder như `ByteToMessageDecoder` có thể tích lũy byte chưa thành frame. Dừng đọc khiến partial frame **vẫn chưa hoàn tất**, cần quyết định giới hạn kích thước và timeout.
- Khi Channel đóng hoặc worker bị cancel, cần release những ByteBuf còn do ứng dụng sở hữu; không “chờ đọc tiếp” để giải phóng tài nguyên đã tồn đọng.

Ví dụ sao chép dữ liệu trước khi chuyển sang worker:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
    byte[] payload = new byte[msg.readableBytes()];
    msg.getBytes(msg.readerIndex(), payload);

    // Dữ liệu độc lập với ByteBuf sẽ được auto-release sau callback.
    try {
        businessExecutor.execute(() -> process(payload));
    } catch (RejectedExecutionException overloaded) {
        rejectRequest(ctx);
    }
}
```

Đoạn trên là snippet, giả định `businessExecutor`, `process` và `rejectRequest` do ứng dụng định nghĩa. Nếu dùng `byte[]` mutable, cũng phải có quy tắc không thay đổi đồng thời từ nhiều thread.

**Không gọi các API blocking như `Future.get()`, `Thread.sleep()`, JDBC đồng bộ hoặc `sync()` của ChannelFuture trên EventLoop.** Chúng giữ EventLoop thay vì tăng khả năng xử lý khi có nhiều kết nối.

## 13. TLS, UDP và những điều kiện đặc biệt

### TLS handshake và `SslHandler`

Nếu child pipeline dùng TLS, `SslHandler` thường đứng trước application frame decoder. Handshake cần các lượt đọc/ghi và có thể xảy ra trước khi logic ứng dụng được phép xử lý dữ liệu:

```text
TCP bytes → SslHandler → application frame decoder → business handler
business response → encoder → SslHandler → TCP transport
```

Bật `AUTO_READ=false` và chỉ yêu cầu đọc sau “đã có application message” là một thiết kế nguy hiểm: handshake có thể chưa hoàn thành nên **không thể có message** để kích hoạt đọc tiếp.

Khi dùng TLS:

- Cho phép đọc cần thiết để handshake tiến triển, hoặc tổ chức resume theo các sự kiện trạng thái TLS phù hợp.
- Sử dụng sự kiện như `SslHandshakeCompletionEvent` để biết handshake thành công/thất bại trước khi cho phép xử lý lệnh yêu cầu phiên bảo mật.
- Biết rằng `SslHandler`/transport có thể cần chủ động đọc thêm nội bộ; đừng giả định một manual read tương ứng một TLS record.
- Thiết lập timeout handshake, chính sách chứng chỉ/cipher và dọn dẹp khi handshake thất bại.
- Không xem `channelActive` của TCP đồng nghĩa TLS handshake đã thành công.

### UDP và DatagramChannel

UDP cũng có socket receive buffer và chính sách yêu cầu đọc, nhưng dữ liệu đến theo **datagram** thay vì TCP byte stream. Netty thường dùng `DatagramChannel` và `DatagramPacket` chứa nội dung cùng địa chỉ gửi/nhận.

Khác biệt cần nhớ:

- Một datagram có ranh giới riêng; không dùng giả định “một TCP read = một message”.
- UDP không có advertised TCP receive window, retransmission và flow control kiểu TCP.
- Nếu Netty ngừng đọc mà datagram tiếp tục đến và kernel receive buffer đầy, **packet có thể bị drop**, chứ không được TCP tự giữ rồi gửi lại.
- Cần đo packet loss/drop và xây pacing, retransmission hoặc cơ chế tin cậy ở tầng ứng dụng nếu yêu cầu.

### Half-close và lifecycle

TCP có thể đóng **một chiều** (half-close) trong một số tình huống. `ALLOW_HALF_CLOSURE` và `ChannelInputShutdownEvent` liên quan những trường hợp này, tùy Channel/transport. Không tự coi mọi sự kiện “hết input” là kết nối đã hoàn toàn ngừng mọi hoạt động outbound.

Chính sách đọc thủ công phải xử lý EOF, timeout, `channelInactive` và lỗi protocol rõ ràng; không để các task đang chờ năng lực xử lý tồn tại mãi sau khi kết nối đã kết thúc.

## 14. Kiểm thử logic bằng EmbeddedChannel

`EmbeddedChannel` hữu ích để xác minh decoder/handler và việc handler phát outbound `read()` theo thiết kế, **không có TCP socket thật**. Ví dụ dùng chính `ManualReadHandler` của mục 8, thêm một outbound handler ghi nhận số yêu cầu đọc.

Netty 4.x + JUnit Jupiter:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class ManualReadEchoServerTest {
    @Test
    void fragmentsAreDecodedAndHandlerRequestsFurtherRead() {
        AtomicInteger readRequests = new AtomicInteger();

        // Đặt spy phía trước handler gọi ctx.read().
        ChannelDuplexHandler readSpy = new ChannelDuplexHandler() {
            @Override
            public void read(ChannelHandlerContext ctx) {
                readRequests.incrementAndGet();
                ctx.read(); // Chuyển tiếp outbound read.
            }
        };

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            readSpy,
            new ManualReadEchoServer.ManualReadHandler()
        );

        try {
            ch.config().setAutoRead(false);
            int before = readRequests.get();

            // Fragment chưa đủ newline nên chưa tạo response.
            ch.writeInbound(Unpooled.copiedBuffer(
                "he", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            // Đủ newline, frame decoder phát String cho business handler.
            ch.writeInbound(Unpooled.copiedBuffer(
                "llo\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            try {
                assertNotNull(response);
                assertEquals("ACK: hello\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                if (response != null) {
                    response.release();
                }
            }

            // Verify handler có yêu cầu đọc tiếp qua outbound pipeline.
            assertTrue(readRequests.get() > before);
            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

### Điều test này xác minh

1. Decoder tích lũy `"he"` rồi `"llo\n"` thành một dòng `"hello"`.
2. Handler phản hồi đúng thông qua `StringEncoder`.
3. Handler phát ít nhất một outbound `read()` trong quá trình xử lý; `readSpy` ghi nhận việc gọi.
4. Test release `ByteBuf` lấy từ `readOutbound()` và dọn pipeline.

### Điều test **không** chứng minh

- Không chứng minh kernel chỉ đọc khi `AUTO_READ=false` vì `EmbeddedChannel.writeInbound(...)` **bơm sự kiện trực tiếp** vào pipeline.
- Không mô phỏng đầy đủ NIO `Selector`, epoll/kqueue, receive window, TCP send/receive buffers hoặc tốc độ client thực.
- Không đo tự động số syscall, số byte mỗi read loop hoặc độ trễ thật của EventLoop.
- Không xác nhận TLS handshake hoặc backpressure end-to-end của socket thật.

Để kiểm tra manual read thực sự trì hoãn socket receive, cần **integration test** với server/client TCP thật.

## 15. Kiểm thử tích hợp: xác nhận có và không có yêu cầu đọc

Một kiểm thử có giá trị nên dùng Netty server với child `AUTO_READ=false` và một handler có thể **bật/tắt yêu cầu đọc theo tín hiệu**. Lập kế hoạch:

1. Bind TCP server vào cổng `0` để kernel chọn cổng khả dụng, lấy địa chỉ thực tế từ `serverChannel.localAddress()`.
2. Accept client nhưng **chưa gọi `read()`** cho child; dùng synchronization primitive ở test để biết child đã active.
3. Client gửi `"first\n"`.
4. Xác nhận application handler **chưa nhận** message trong một khoảng kiểm tra có timeout hợp lý. Đây là kiểm tra bất đồng bộ có kiểm soát, không dùng `Thread.sleep` trên EventLoop.
5. Từ control path, gửi yêu cầu `child.eventLoop().execute(child::read)`. Sau đó xác nhận handler nhận `first`.
6. Gửi tiếp `"second\n"` mà không cấp thêm read request; xác nhận không có callback inbound mới ngoài những dữ liệu đã thuộc đợt đọc trước.
7. Gửi read request thứ hai, xác nhận handler nhận `second`; phải xem xét khả năng kernel đã đệm cả dữ liệu và batching của transport.
8. Đóng client/child/parent, shutdown EventLoopGroups, dọn timeout và tránh để test treo.

**Không viết assertion cứng “đúng một `channelRead` cho mỗi `read()`”**. Một read có thể tạo nhiều lần callback và nhiều message. Kiểm thử nên xác nhận **quyền điều khiển tiến trình đọc** hơn là quy đổi 1:1.

Đối với ứng dụng production, nên có metric độc lập cho **yêu cầu đọc, message hoàn chỉnh, request đang xử lý, queue của worker, pending outbound bytes và thời gian handler**. Quan sát đồng thời những chỉ số đó khi điều chỉnh autoRead.

## 16. Chẩn đoán khi kết nối bị “đứng” hoặc bộ nhớ tăng

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm tra/giải pháp |
| --- | --- | --- |
| Child active nhưng không có message | `AUTO_READ=false` và chưa ai gọi `read()` | Ghi nhận/read request trong `channelActive` hoặc control path |
| Có bytes nhưng decoder chưa phát message | Frame chưa đủ delimiter/length | Gửi đủ frame, quan sát decoder, không dừng đọc vì chờ message chưa hoàn chỉnh |
| Một `read()` tạo nhiều request | Một đợt có nhiều ByteBuf/frame | Áp giới hạn in-flight/message; không suy 1:1 |
| Sau xử lý request đầu tiên không nhận request thứ hai | Quên resume sau `channelReadComplete` hoặc completion | Thiết lập đường kích hoạt read tiếp với state phù hợp |
| Pause nhưng vẫn nhận vài message | Inbound đã vào pipeline hoặc đợt đọc đang chạy | Thiết kế kiểm soát quota tại message boundary |
| Bật `setAutoRead(true)` nhưng throughput vẫn thấp | Nút thắt ở downstream, kernel, network hoặc worker pool | Quan sát queue, RTT, `isWritable()`, CPU và GC |
| Nhiều kết nối cùng chậm | Blocking EventLoop hay executor bị bão hòa | Offload có giới hạn; loại bỏ blocking callback |
| Direct memory tăng | ByteBuf leak hoặc decoder tích lũy/queue giữ buffer | Frame limit, leak detection, reference-count audit |
| TLS handshake không tiến triển | Ngừng đọc khi handshake còn cần bytes | Đảm bảo cơ chế đọc cho TLS/handshake |
| UDP bị mất gói khi pause | UDP receive buffer đầy, không có flow control TCP | Giảm tốc producer, tăng xử lý, đo drops |
| Bị deadlock khi ngừng đọc theo `isWritable` | Protocol cần inbound control message để tiến triển | Tách control/data plane hoặc dự trữ khả năng đọc |
| Gọi `read()` từ worker rồi thay đổi handler state đồng thời | Thread confinement bị phá vỡ | Post logic trạng thái về đúng executor |

### Các phép đo hữu ích

- **Inbound:** bytes/s, số frame/message/s, max frame, decoder exceptions, số read requests, số connection paused.
- **Business:** request in-flight theo Channel, queue length và time-in-queue, số rejected tasks, p95/p99 processing latency.
- **Outbound:** `channel.isWritable()`, thay đổi writable, pending bytes, write failure, peer read rate.
- **Kernel TCP:** receive/send queues, receive window, retransmissions và RTT nếu OS hỗ trợ quan sát.
- **Memory:** heap, direct memory, pooled allocator usage, `ByteBuf` leak; phân biệt vùng decoder tích lũy với queue nghiệp vụ.
- **Lifecycle:** connection active/inactive, timeout, TLS handshake status, resume reason và số lần chuyển chế độ autoRead.

Không log từng byte hoặc từng lần `read()` qua I/O đồng bộ trong EventLoop tại tải lớn; instrumentation chi phí thấp và tổng hợp số liệu phù hợp hơn.

## 17. Những sai lầm cần tránh

1. **“`AUTO_READ=false` là tắt toàn bộ network.”** Không: kernel vẫn có thể nhận/đệm bytes; những message đã lên pipeline vẫn tồn tại.
2. **“Gọi `read()` sẽ trả dữ liệu ngay.”** Không: đó là yêu cầu I/O bất đồng bộ, không trả `ByteBuf`/số byte.
3. **“Một `read()` tạo đúng một `channelRead`.”** Không: transport và decoder có thể phát nhiều callback/message.
4. **“Một `channelRead` nghĩa là một request TCP.”** Không: TCP là byte stream; phải có framing đúng.
5. **“Tắt autoRead xong không cần gọi đọc lần đầu.”** Không: ứng dụng có thể bị đứng dù socket đã nhận bytes.
6. **“`ctx.read()` và `channel.read()` luôn đi qua cùng outbound handlers.”** Không: khác điểm bắt đầu trong pipeline.
7. **“Dừng đọc sau mỗi request sẽ giới hạn cứng một request in-flight.”** Không: cần quota tại tầng message và xử lý các message đã được decoder phát.
8. **“Cứ chờ business request hoàn thành rồi mới đọc thêm, kể cả frame chưa đủ.”** Có thể deadlock vì chưa có đủ bytes để tạo request.
9. **“`isWritable()` tương đương `AUTO_READ`.”** Không: một bên báo áp lực ghi, bên kia điều khiển đọc.
10. **“Tắt đọc khi outbound nghẽn luôn an toàn.”** Có thể phá tiến trình giao thức nếu inbound cần thiết để tiến triển.
11. **“Tự giữ `ByteBuf` sau callback cũng được vì tạm không đọc.”** Không: reference counting/ownership độc lập với chế độ autoRead.
12. **“EmbeddedChannel test chứng minh TCP flow control đã hoạt động.”** Không: cần socket integration test.
13. **“Bật/tắt autoRead xử lý được queue business vô hạn.”** Không: phải giới hạn queue/in-flight/rate ở lớp ứng dụng.
14. **“Có TLS thì điều khiển đọc thủ công y hệt TCP plaintext.”** Không: handshake và nội bộ `SslHandler` cần chính sách đọc phù hợp.

## 18. Bài tập thực hành và câu hỏi tự đánh giá

### Bài A — Điền timeline cho manual read

Vẽ timeline khi client gửi `"PING\n"` tới `ManualReadEchoServer`, gồm ít nhất:

- `channelActive`;
- lần `ctx.read()` đầu;
- `LineBasedFrameDecoder` tạo frame;
- `channelRead0("PING")`;
- `ctx.write("ACK: PING\n")`;
- `channelReadComplete`, `ctx.flush()` và yêu cầu read tiếp.

Giải thích vì sao cùng quy trình vẫn đúng nếu client chia `"PI"` và `"NG\n"` thành hai lần ghi TCP.

### Bài B — Thử nghiệm chế độ auto và manual

Tạo hai phiên bản echo server: một với `AUTO_READ=true`, một với `false` và `ctx.read()` trong `channelReadComplete`. Chạy nhiều TCP client trong môi trường test; quan sát:

- Số message hoàn chỉnh, throughput và latency.
- Số lần yêu cầu read theo logic ứng dụng.
- CPU/EventLoop delay và footprint bộ nhớ.
- Sự khác biệt khi client gửi nhiều dòng trong cùng một TCP write.

Không kết luận manual luôn nhanh hơn auto; chúng giải quyết các chính sách điều tiết khác nhau.

### Bài C — Giới hạn business in-flight

Mô phỏng service xử lý chậm bằng bounded executor. Quy định mỗi Channel có tối đa `N` request đang xử lý. Khi hết permit, ngừng yêu cầu thêm đợt đọc. Thêm kiểm tra trực tiếp tại `channelRead0` để chống trường hợp một đợt có hơn `N` message. Khi job hoàn thành, post completion về executor sở hữu state rồi tiếp tục đọc.

Mở rộng test để bảo đảm permit/ByteBuf được trả lại khi worker reject, timeout hoặc client đóng.

### Bài D — Ghép manual read với TLS

Đặt `SslHandler` trước decoder. Chỉ cho handler nghiệp vụ xử lý message sau handshake thành công; vẫn bảo đảm inbound bytes cần thiết cho handshake được đọc. Kiểm tra kết nối TLS bình thường, client gửi sai handshake và timeout. Nêu vì sao chỉ chờ application frame rồi mới `read()` có thể gây treo.

### Bài E — Kiểm thử UDP

Dùng UDP `DatagramChannel` với chính sách đọc có chủ đích. Tạo tải datagram trong môi trường thử nghiệm và quan sát packet drops khi consumer không đọc kịp. Giải thích vì sao kết quả khác TCP khi kernel receive buffer đầy.

### Câu hỏi ôn tập

1. `ChannelOption.AUTO_READ` mặc định có ý nghĩa gì đối với Netty TCP child?
2. `Channel.read()` có trả về bytes không? Tại sao được xem là outbound event?
3. `ctx.read()` bắt đầu xử lý từ đâu so với `channel.read()`?
4. Nếu `AUTO_READ=false`, thường đặt yêu cầu đọc đầu tiên ở callback nào?
5. Vì sao `channelReadComplete` phù hợp để quyết định đợt đọc tiếp theo?
6. Có thể nhận nhiều frame từ một lần yêu cầu read không? Cần giới hạn in-flight như thế nào?
7. Tại sao kernel còn đệm byte khi Netty tạm dừng đọc?
8. `isWritable` và `AUTO_READ` khác nhau ở chiều lưu lượng nào?
9. Vì sao không thể bảo đảm one-request-at-a-time chỉ bằng autoRead?
10. Vì sao callback từ business worker nên đưa quyết định resume về executor sở hữu Channel/handler state?
11. Vì sao handler phải quản lý `ByteBuf` ownership dù đang dừng đọc?
12. Dùng `EmbeddedChannel` kiểm thử được phần nào và không kiểm tra được TCP readiness/flow control ở đâu?

## 19. Ghi nhớ

**`AUTO_READ=true`** để Netty tự duy trì việc đọc theo cơ chế transport; **`AUTO_READ=false`** để ứng dụng quyết định thời điểm yêu cầu đọc bằng `Channel.read()` hoặc `ctx.read()`. Đây là **điều khiển đọc bất đồng bộ theo đợt**, không phải đọc chặn, không tương ứng một lần với một message và không dừng kernel nhận dữ liệu tức thì. Khi dùng manual read, hãy yêu cầu đợt đầu đúng vòng đời Channel, quyết định đợt tiếp theo ở thời điểm phù hợp như `channelReadComplete` hoặc khi business có năng lực, đồng thời kiểm soát frame size, in-flight quota, queue, ownership của `ByteBuf` và outbound backpressure. Đặc biệt chú ý TLS handshake, TCP flow control, UDP packet drops và kiểm thử tích hợp bằng socket thật.

