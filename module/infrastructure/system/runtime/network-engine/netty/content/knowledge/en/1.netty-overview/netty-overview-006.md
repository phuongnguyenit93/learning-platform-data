# Từ socket đến Channel, EventLoop, Pipeline và Handler

> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty. Bài này đi từ socket TCP đến các trừu tượng cốt lõi của Netty: `Channel`, `EventLoop`, `ChannelPipeline` và `ChannelHandler`. Các bài chuyên sâu có thể tiếp tục với codec, ByteBuf, TLS, backpressure, TCP/UDP và kiểm thử.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa socket hệ điều hành, Java NIO `SocketChannel` và Netty `Channel`.
2. Mô tả cách `EventLoop` phục vụ nhiều kết nối mà không cần tạo một thread cho mỗi socket.
3. Theo dõi đường đi của dữ liệu qua các handler inbound và outbound trong `ChannelPipeline`.
4. Viết một TCP server Netty nhỏ, dùng codec để xử lý ranh giới thông điệp và phản hồi cho client.
5. Nhận diện các lỗi cơ bản: chặn EventLoop, hiểu sai tính chất luồng byte của TCP, giữ `ByteBuf` sau khi release và ghi quá khả năng tiêu thụ của phía nhận.

## 1. Từ socket truyền thống đến Netty

Giả sử một server cần nhận dòng lệnh `PING\n` từ hàng nghìn client TCP và trả lại `ACK: PING\n`. Ở tầng hệ điều hành, **socket** biểu diễn một điểm cuối truyền thông. Một kết nối TCP có địa chỉ IP và cổng của hai phía, có thể đọc/ghi byte qua socket sau khi kết nối được thiết lập.

Với kiểu lập trình socket blocking đơn giản, server thường `accept()` một kết nối rồi dùng một thread để `read()` và `write()` cho client ấy. Khi `read()` đang đợi dữ liệu, thread có thể bị chặn. Điều này dễ hiểu nhưng khi số kết nối tăng, việc duy trì nhiều thread có chi phí bộ nhớ, chuyển ngữ cảnh và vận hành.

Java NIO cung cấp các channel không chặn và `Selector` để một thread theo dõi khả năng sẵn sàng đọc/ghi của nhiều socket. Netty xây dựng lên các cơ chế I/O như Java NIO và transport gốc của hệ điều hành, cung cấp mô hình xử lý sự kiện, pipeline, bộ đệm và quản lý vòng đời kết nối nhất quán hơn.

| Khái niệm | Vai trò | Điều cần nhớ |
| --- | --- | --- |
| Socket TCP | Đầu cuối giao tiếp qua mạng do hệ điều hành quản lý | TCP chuyển **luồng byte**, không tự chia thành message |
| Java NIO `SocketChannel` | API Java cho thao tác socket có thể ở chế độ non-blocking | Phải tự tổ chức vòng chọn sự kiện và xử lý buffer nếu dùng trực tiếp |
| Netty `Channel` | Trừu tượng Netty của một thực thể I/O | Có pipeline, cấu hình, trạng thái, `EventLoop` và các thao tác bất đồng bộ |
| `EventLoop` | Vòng lặp chạy các tác vụ/sự kiện I/O | Một EventLoop thường xử lý nhiều Channel |
| `ChannelPipeline` | Chuỗi handler gắn với từng Channel | Định nghĩa luồng xử lý inbound và outbound |
| `ChannelHandler` | Thành phần xử lý sự kiện hoặc biến đổi dữ liệu | Có thể xử lý giao thức, kiểm tra, ghi log, nghiệp vụ và lỗi |

**Netty không thay thế giao thức TCP.** Nó giúp lập trình viên tổ chức và vận hành giao tiếp TCP/UDP bất đồng bộ. Các khái niệm `Channel` và `Handler` là khái niệm của Netty, không phải lời cam kết rằng mỗi thao tác sẽ trở thành một gói TCP riêng.

### Tại sao cần thêm tầng trừu tượng?

Hãy hình dung TCP gửi tới server hai lần đọc byte: lần đầu `"PI"`, lần sau `"NG\n"`. Nếu nghiệp vụ nhận `channelRead` và lập tức xem từng lần đọc là một lệnh, nó sẽ xử lý sai. Netty cho phép đặt một handler giải mã khung thông điệp (**framing**) trước handler nghiệp vụ. Handler framing sẽ chờ cho đến khi có `\n`, rồi chỉ chuyển `"PING"` thành một thông điệp hoàn chỉnh.

Đây là lý do Netty cần cả **Channel để giao tiếp**, **EventLoop để chạy sự kiện**, **Pipeline để sắp thứ tự xử lý** và **Handler để thực hiện từng bước**.

## 2. Bức tranh toàn cảnh của một TCP server Netty

```mermaid
flowchart TB
    C["TCP client"] --> OS["Socket / TCP stack của hệ điều hành"]
    OS --> P["Server Channel: nhận kết nối"]
    P --> B["Boss EventLoopGroup: accept"]
    B --> S["Child SocketChannel của client"]
    S --> W["Worker EventLoop: đọc/ghi và chạy tác vụ của Channel"]
    W --> L["ChannelPipeline riêng của Channel"]
    L --> F["Frame decoder"]
    F --> D["Message decoder"]
    D --> H["Business handler"]
    H --> E["Outbound encoder"]
    E --> OS
```

Sơ đồ thể hiện ý nghĩa logic. Trên thực tế, pipeline thuộc `SocketChannel` và handler được EventLoop kích hoạt khi có sự kiện; EventLoop không phải một tầng biến đổi byte độc lập giữa Channel và Pipeline.

Các thành phần thường gặp:

- `ServerBootstrap` cấu hình TCP server, gắn `EventLoopGroup`, loại server channel và `ChannelInitializer` cho các kết nối được chấp nhận.
- `NioServerSocketChannel` là Netty Channel đại diện cho socket lắng nghe; nó nhận kết nối mới.
- `NioSocketChannel` là Netty Channel đại diện cho từng kết nối TCP của client; mỗi kết nối có `ChannelPipeline` riêng.
- `NioEventLoopGroup` quản lý nhiều EventLoop, các EventLoop thực hiện xử lý I/O và tác vụ được giao.
- `ChannelInitializer<SocketChannel>` xây dựng pipeline khi Netty khởi tạo một child Channel mới.
- `ChannelHandlerContext` gắn một handler với pipeline, Channel và cơ chế truyền tiếp sự kiện.

### Boss và worker khác nhau thế nào?

Với cấu hình phổ biến `group(bossGroup, workerGroup)`, **boss** quản lý việc chấp nhận kết nối mới ở server channel; **worker** quản lý các child channel đã được chấp nhận, gồm sự kiện đọc/ghi và callback handler. Một EventLoop worker có thể phục vụ nhiều kết nối, nên mô hình này không tương đương “mỗi client một thread”.

Trong cấu hình I/O thông thường, khi một Channel được đăng ký với một EventLoop, các callback I/O của Channel đó được thực thi tuần tự trên EventLoop đã gắn với nó trong suốt vòng đời đăng ký. Điều này làm việc thao tác trạng thái riêng của Channel đơn giản hơn, nhưng **không biến mọi handler thành thread-safe**: có thể có trạng thái dùng chung giữa nhiều Channel, task ở executor khác hoặc callback bất đồng bộ.

> **Phân biệt:** Server Channel đang lắng nghe cổng 8080 không phải là child SocketChannel đang trao đổi dữ liệu với một client. Mỗi child SocketChannel có pipeline và phiên giao tiếp riêng.

## 3. Channel: nơi diễn ra I/O và vòng đời kết nối

Netty `Channel` cung cấp các thao tác như `bind()`, `connect()`, `read()`, `write()`, `flush()` và `close()`. Các thao tác I/O bất đồng bộ thường trả về `ChannelFuture`: đối tượng theo dõi kết quả hoàn thành của thao tác, có thể đăng ký listener thay vì chặn chờ.

Ví dụ:

```java
ChannelFuture future = channel.writeAndFlush(message);
future.addListener((ChannelFutureListener) completed -> {
    if (!completed.isSuccess()) {
        completed.cause().printStackTrace();
    }
});
```

`writeAndFlush` xếp dữ liệu để ghi và yêu cầu flush. Việc future thành công thường có nghĩa thao tác ghi của Netty đã hoàn tất theo cơ chế transport, **không chứng minh phía client đã nhận, giải mã hoặc xử lý thông điệp**. Nếu cần xác nhận nghiệp vụ, giao thức phải có ACK hoặc thông điệp phản hồi riêng.

### Một số sự kiện quan trọng

| Callback / sự kiện | Ý nghĩa thường gặp | Ứng dụng |
| --- | --- | --- |
| `handlerAdded` | Handler được thêm vào pipeline | Khởi tạo tài nguyên gắn với handler |
| `channelRegistered` | Channel đã đăng ký với EventLoop | Theo dõi gắn kết EventLoop |
| `channelActive` | Channel chuyển sang trạng thái active | Gửi lời chào, khởi tạo phiên; ở TCP child thường là khi kết nối sẵn sàng |
| `channelRead` / `channelRead0` | Một thông điệp inbound được chuyển đến handler | Giải mã hoặc xử lý yêu cầu |
| `channelReadComplete` | Đợt đọc hiện tại kết thúc | Có thể flush các phản hồi đã xếp |
| `channelWritabilityChanged` | Trạng thái khả năng ghi của Channel thay đổi | Điều chỉnh lượng dữ liệu tạo/đẩy ra |
| `exceptionCaught` | Ngoại lệ được chuyển tới handler | Ghi nhận lỗi, quyết định đóng kết nối |
| `channelInactive` | Channel chuyển sang không active | Thu dọn trạng thái phiên |
| `channelUnregistered` | Channel rời EventLoop | Hoàn tất dọn dẹp liên quan tới đăng ký |

Không phải mọi Channel đều có diễn tiến giống một kết nối TCP. Chẳng hạn `DatagramChannel` phục vụ UDP, nơi dữ liệu được gửi/nhận theo datagram và không có bước bắt tay kết nối TCP.

### Thứ tự sự kiện tham khảo

Đối với một client TCP được server chấp nhận:

```text
ServerChannel accept()
    ↓
Child SocketChannel được tạo và đăng ký vào worker EventLoop
    ↓
handlerAdded / channelRegistered / channelActive (tùy giai đoạn khởi tạo)
    ↓
channelRead ... channelReadComplete (lặp lại nhiều lần)
    ↓
channelInactive → channelUnregistered (khi ngắt kết nối)
```

Sơ đồ chỉ mô tả tiến trình khái quát; không nên viết nghiệp vụ dựa vào một thứ tự tuyệt đối giữa mọi callback khởi tạo trong mọi kiểu transport. Một lần `channelRead` cũng không tương đương một lệnh của người dùng.

## 4. EventLoop: cơ chế thực thi bất đồng bộ

EventLoop liên tục xử lý sự kiện I/O và các task được lên lịch. Nó không tạo thread mới cho mỗi `channelRead`. Với một worker EventLoop, công việc có thể diễn ra như sau:

```text
EventLoop #2
  ├─ xử lý đọc cho Channel A
  ├─ chạy handler của Channel A
  ├─ xử lý ghi cho Channel B
  ├─ chạy task đã xếp cho Channel C
  └─ tiếp tục đợi/sử dụng sự kiện I/O mới
```

Điểm mạnh là một số lượng thread hữu hạn có thể phục vụ nhiều Channel khi handler không giữ thread quá lâu.

**Nguyên tắc:** Callback chạy trên EventLoop phải xử lý nhanh. Các thao tác như truy vấn database đồng bộ, gọi HTTP blocking, đọc file lớn theo cách chặn, `Thread.sleep()` hoặc mã hóa quá nặng có thể khiến **tất cả Channel dùng chung EventLoop đó** bị tăng độ trễ.

Khi cần công việc tốn thời gian, có thể:

1. Dùng API bất đồng bộ của dịch vụ khác, tiếp tục xử lý khi future hoàn thành.
2. Đưa tác vụ chặn sang executor chuyên biệt, giới hạn số tác vụ và hàng đợi.
3. Khi cần chạm lại trạng thái của Channel, chuyển callback về EventLoop bằng `ctx.executor().execute(...)` (hoặc cách phối hợp tương đương), đồng thời kiểm tra kết nối vẫn active.

Ví dụ phác họa việc chuyển xử lý nặng ra ngoài EventLoop:

```java
// applicationExecutor: executor riêng, được cấp và đóng bởi ứng dụng.
CompletableFuture
    .supplyAsync(() -> callBlockingService(request), applicationExecutor)
    .whenComplete((result, error) ->
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }
            if (error != null) {
                ctx.close();
            } else {
                ctx.writeAndFlush(result);
            }
        })
    );
```

Đây là minh họa cơ chế; `request`, `result` và `callBlockingService` phải được định nghĩa trong ứng dụng. Nếu `request` chứa `ByteBuf`, cần quản lý ownership và reference count trước khi chuyển qua thread khác. Ví dụ an toàn hơn là chuyển dữ liệu đã giải mã thành đối tượng Java độc lập.

## 5. ChannelPipeline và Handler: dữ liệu đi hướng nào?

Mỗi Channel có một `ChannelPipeline`, gồm các handler được thêm theo thứ tự. Một handler có thể nhận và truyền tiếp:

- **Inbound:** dữ liệu/sự kiện đi từ transport vào ứng dụng, như `channelRead`, `channelActive`.
- **Outbound:** thao tác từ ứng dụng hướng về transport, như `write`, `flush`, `connect`, `close`.

Các loại handler chính:

| Loại | Sử dụng cho | Ví dụ |
| --- | --- | --- |
| `ChannelInboundHandler` | Nhận và chuyển tiếp sự kiện inbound | Xác thực, kiểm tra gói tin, handler nghiệp vụ |
| `ChannelOutboundHandler` | Can thiệp thao tác outbound | Encoder, kiểm soát ghi, ghi log |
| `ChannelDuplexHandler` | Xử lý cả inbound và outbound | Theo dõi hai chiều |
| `ChannelInitializer` | Lắp pipeline ban đầu cho Channel | Khởi tạo codec và business handler |
| `ByteToMessageDecoder` | Ghép/giải mã byte thành message | `LineBasedFrameDecoder` |
| `MessageToMessageDecoder` / `Encoder` | Biến đổi kiểu message | `StringDecoder` / `StringEncoder` |
| `SimpleChannelInboundHandler<T>` | Xử lý message inbound kiểu `T` | Business handler với quản lý release tự động cho input phù hợp |

### Hướng đi cần nhớ

Giả sử pipeline được khai báo theo thứ tự:

```text
HEAD → [LineBasedFrameDecoder] → [StringDecoder]
     → [StringEncoder] → [EchoHandler] → TAIL
```

Khi client gửi `"ping\n"`:

```mermaid
flowchart LR
    R["TCP bytes"] --> F["LineBasedFrameDecoder"]
    F --> D["StringDecoder"]
    D --> H["EchoHandler: String 'ping'"]
    H -->|writeAndFlush String| E["StringEncoder"]
    E --> T["TCP bytes 'ACK: ping\n'"]
```

**Inbound** tiến từ `HEAD` tới `TAIL` và chỉ gọi các handler có chức năng inbound. **Outbound** tiến ngược từ `TAIL` về `HEAD` và chỉ gọi các handler có chức năng outbound.

Có một chi tiết dễ nhầm: gọi `ctx.writeAndFlush(...)` bắt đầu tìm handler outbound **phía trước vị trí handler hiện tại** trong pipeline; còn `channel.writeAndFlush(...)` bắt đầu từ phía đuôi pipeline. Vì vậy, khi dùng `ctx.writeAndFlush` trong `EchoHandler` ở cuối chuỗi, `StringEncoder` đặt trước `EchoHandler` sẽ mã hóa phản hồi đúng cách.

Một handler inbound muốn cho handler phía sau nhận cùng sự kiện có thể gọi `ctx.fireChannelRead(msg)`. Nếu đã tiêu thụ xong message, không cần tự chuyển tiếp. Việc chuyển tiếp có liên quan đến **quyền sở hữu buffer**: không được vừa release rồi vừa forward một `ByteBuf` đã hết hiệu lực.

### Pipeline không phải “một handler chạy trong một thread riêng”

Các handler trong cùng pipeline thường chạy trên EventLoop của Channel; thêm nhiều handler **không đồng nghĩa tăng số thread**. Nếu muốn gán handler cho `EventExecutorGroup` riêng, Netty hỗ trợ cấu hình đó, nhưng phải kiểm soát đồng bộ, thứ tự xử lý và chi phí hàng đợi.

Chỉ đánh dấu `@Sharable` khi handler thực sự an toàn để dùng chung giữa nhiều Channel. Một handler có bộ đếm hoặc trạng thái phiên được giữ trong field thường nên tạo **instance riêng cho từng Channel**, hoặc thiết kế lại trạng thái dùng chung có đồng bộ phù hợp.

## 6. Ví dụ hoàn chỉnh: TCP echo server có framing

Dưới đây là ví dụ theo API Netty 4.x, dùng Java. Mỗi dòng được kết thúc bằng `\n`. Server đọc một dòng UTF-8 và gửi `ACK: <nội dung>\n`. Ứng dụng cần có dependency Netty tương ứng trong dự án; file Java có thể đặt tên `NettyEchoServer.java`.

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

public final class NettyEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup bossGroup = new NioEventLoopGroup(1);
        EventLoopGroup workerGroup = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(bossGroup, workerGroup)
                .channel(NioServerSocketChannel.class)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast(new LineBasedFrameDecoder(8192))
                            .addLast(new StringDecoder(StandardCharsets.UTF_8))
                            .addLast(new StringEncoder(StandardCharsets.UTF_8))
                            .addLast(new EchoHandler());
                    }
                });

            Channel serverChannel = bootstrap.bind(8080).sync().channel();
            System.out.println("Netty server listening on port 8080");
            serverChannel.closeFuture().sync();
        } finally {
            bossGroup.shutdownGracefully().sync();
            workerGroup.shutdownGracefully().sync();
        }
    }

    public static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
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

**Phân tích lần lượt:**

1. `new NioEventLoopGroup(1)` tạo nhóm boss với một EventLoop; nhóm worker mặc định chọn số EventLoop theo cấu hình Netty.
2. `bootstrap.bind(8080).sync()` mở server socket, hoàn thành việc bind trước khi chương trình chờ đóng server. `sync()` ở `main` là chờ lúc khởi động, **không phải** thao tác bên trong callback EventLoop.
3. `ChannelInitializer` chạy cho child Channel để lắp pipeline riêng cho từng kết nối.
4. `LineBasedFrameDecoder(8192)` tách các dòng, giới hạn chiều dài frame ở 8192 byte; nếu không có dấu kết thúc, decoder có thể giữ lại byte chờ thêm dữ liệu. Giới hạn nhằm tránh để client gửi một dòng vô hạn; vượt giới hạn sẽ dẫn đến lỗi giải mã.
5. `StringDecoder` chuyển `ByteBuf` đã được tách dòng thành `String` UTF-8. `StringEncoder` xử lý chiều ngược lại.
6. `EchoHandler` nhận mỗi `String` đã hoàn chỉnh qua `channelRead0`, không cần tự quản lý bộ đệm đọc TCP.
7. `ChannelFutureListener.CLOSE_ON_FAILURE` yêu cầu đóng Channel khi ghi phản hồi thất bại.
8. Khối `finally` giải phóng hai nhóm EventLoop khi server dừng.

Có thể dùng một TCP client dạng dòng (chẳng hạn netcat) kết nối cổng 8080 và nhập:

```text
Client gửi:   ping\n
Server trả:   ACK: ping\n

Client gửi:   hello\n
Server trả:   ACK: hello\n
```

Đây là cách **biểu diễn ký hiệu xuống dòng** trong ví dụ; khi gửi thực tế, client phải phát ký tự newline, không gửi hai ký tự dấu gạch chéo và chữ `n`.

### Hai tình huống TCP mà framing giải quyết

| Dữ liệu Netty nhận từ transport | Kết quả sau `LineBasedFrameDecoder` |
| --- | --- |
| Lần 1: `"pi"`, lần 2: `"ng\n"` | Một frame `"ping"` |
| Một lần đọc: `"a\nb\n"` | Hai frame `"a"` và `"b"` |

Ranh giới giữa các lần đọc phụ thuộc vào mạng, kernel và bộ đệm; không được dựa vào ranh giới đó để chia message. Những giao thức khác có thể dùng frame theo chiều dài, như `LengthFieldBasedFrameDecoder`, thay vì ký tự `\n`.

## 7. Quản lý ByteBuf và quyền sở hữu thông điệp

Netty thường mang dữ liệu nhị phân trong `ByteBuf`. Khác với một mảng `byte[]` thông thường, nhiều `ByteBuf` sử dụng **reference counting** để quản lý tài nguyên, nhất là bộ nhớ direct/off-heap.

Những quy tắc cơ bản:

- Nếu một handler **nhận và giữ quyền sở hữu** `ByteBuf` nhưng không truyền tiếp, cần release khi xử lý xong.
- Nếu chuyển tiếp inbound message bằng `ctx.fireChannelRead(msg)`, quyền xử lý/release được chuyển cho thành phần phía sau; đừng release sớm.
- `SimpleChannelInboundHandler<T>` mặc định tự release message mà nó tiêu thụ sau `channelRead0` (đối với message hỗ trợ reference counting). Không giữ một `ByteBuf` đó để dùng bất đồng bộ sau callback mà không tăng reference count hoặc sao chép dữ liệu.
- `retain()`/`retainedDuplicate()` làm tăng reference count và kéo theo trách nhiệm release tương ứng. `slice()`/`duplicate()` thông thường chia sẻ vùng dữ liệu và không tự tạo ownership độc lập.
- Khi cần chuyển qua worker ngoài EventLoop, cách dễ kiểm soát là giải mã/copy sang đối tượng bất biến hoặc dữ liệu không reference-counted trước.

Ví dụ đơn giản khi tự tiêu thụ một `ByteBuf` trong `ChannelInboundHandlerAdapter`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        ByteBuf buf = (ByteBuf) msg;
        // Đọc và xử lý buf ngay trong callback.
        processBytes(buf);
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

Đoạn minh họa giả định handler chỉ nhận `ByteBuf` và `processBytes` không giữ buffer lại. Nếu có nhiều loại message, cần kiểm tra kiểu trước khi ép. Với `SimpleChannelInboundHandler<ByteBuf>`, thường không tự release thêm trong `channelRead0`, vì handler này đã có cơ chế auto-release.

## 8. Backpressure, TLS và khác biệt TCP/UDP

Ở phía ghi, `ctx.write(...)` đưa thông điệp vào đường xử lý outbound; `flush()` thúc đẩy việc chuyển dữ liệu đang chờ xuống transport. Gọi `writeAndFlush(...)` cho mỗi message ngắn rất dễ dùng, nhưng ở tải cao có thể tạo nhiều lần flush. Có thể gom các lần `write` và thực hiện `flush` ở thời điểm thích hợp, miễn vẫn bảo đảm độ trễ và giao thức.

**Backpressure** xuất hiện khi ứng dụng tạo dữ liệu nhanh hơn kênh mạng/phía nhận có thể tiêu thụ. `channel.isWritable()` và `channelWritabilityChanged(...)` giúp nhận biết thay đổi khả năng ghi dựa trên ngưỡng bộ đệm outbound (ví dụ cấu hình `WRITE_BUFFER_WATER_MARK`). Chúng là tín hiệu để tạm dừng/giảm tốc độ nhà sản xuất dữ liệu, không phải giới hạn tuyệt đối bộ nhớ hoặc bảo đảm rằng client đã xử lý dữ liệu. Cơ chế đọc `AUTO_READ` cũng có thể được điều chỉnh có chủ đích khi thiết kế lưu lượng hai chiều.

Với TLS, `SslHandler` thường được đặt ở đầu pipeline để dữ liệu inbound được giải mã TLS trước các decoder ứng dụng, và dữ liệu outbound được mã hóa trước khi ra socket. Handshake, lỗi chứng chỉ và đóng TLS là những trạng thái bất đồng bộ cần xử lý riêng.

Với UDP, Netty vẫn có Channel, EventLoop và Pipeline nhưng dữ liệu đến dưới dạng datagram, thường dùng `DatagramChannel` và `DatagramPacket` chứa cả payload lẫn địa chỉ gửi/nhận. Không nên lấy mô hình TCP child SocketChannel hoặc framing của **luồng byte** áp dụng nguyên xi cho UDP: mỗi UDP datagram vốn đã có ranh giới gói, nhưng có thể bị mất, trùng hoặc đến sai thứ tự.

## 9. Kiểm thử pipeline bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra logic codec/handler trong bộ nhớ, không cần mở cổng TCP. Ví dụ dưới đây kiểm tra rằng dữ liệu đến từng phần chỉ tạo phản hồi khi có newline. Đặt lớp test ở môi trường có Netty và JUnit Jupiter; `EchoHandler` là lớp `public static` từ ví dụ server phía trên.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class NettyEchoServerTest {
    @Test
    void repliesOnlyAfterCompleteLine() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new NettyEchoServer.EchoHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "pi", StandardCharsets.UTF_8));
            assertNull(ch.readOutbound());

            ch.writeInbound(Unpooled.copiedBuffer(
                "ng\n", StandardCharsets.UTF_8));
            ByteBuf response = ch.readOutbound();

            assertNotNull(response);
            try {
                assertEquals("ACK: ping\n",
                    response.toString(StandardCharsets.UTF_8));
            } finally {
                response.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này chủ yếu kiểm tra **framing + decoder + handler + encoder**. Nó không xác nhận hiệu năng mạng, cách TCP phân mảnh thực tế, hành vi hệ điều hành hay TLS handshake khi chạy ngoài mạng. Các tình huống cần kiểm thử bổ sung gồm frame quá dài, nhiều frame trong một lần nhận, client đóng sớm, ghi thất bại và rò rỉ ByteBuf.

## 10. Những nhầm lẫn thường gặp

| Nhầm lẫn | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Một `channelRead` luôn là một message | Parse thiếu hoặc gộp nhầm dữ liệu | Dùng framing theo giao thức: delimiter, length field hoặc decoder riêng |
| Một EventLoop chỉ phục vụ một Channel | Lãng phí thread, hiểu sai khả năng mở rộng | Hiểu mapping nhiều Channel → một EventLoop |
| Handler nào cũng có thread riêng | Thiết kế blocking hoặc chia sẻ trạng thái sai | Xác định executor thực thi callback và giới hạn công việc trên EventLoop |
| Gọi API blocking trong handler | Các kết nối khác trên cùng EventLoop bị chậm | Offload hoặc dùng API bất đồng bộ |
| `writeAndFlush` thành công nghĩa là peer xử lý thành công | Báo hoàn thành nghiệp vụ quá sớm | Dùng phản hồi/ACK của giao thức ứng dụng |
| Giữ `ByteBuf` sau khi handler tự release | Truy cập dữ liệu đã giải phóng | Copy dữ liệu hoặc `retain`/`release` có kiểm soát |
| Dùng chung handler có field trạng thái mà không đồng bộ | Dữ liệu giữa các kết nối lẫn nhau | Handler riêng cho Channel hoặc quản lý trạng thái an toàn |
| Không theo dõi khả năng ghi | Hàng đợi outbound và sử dụng bộ nhớ tăng | Áp dụng giới hạn, backpressure, quan sát `isWritable()` |
| Chỉ viết handler mà quên exception path | Lỗi bị bỏ qua, kết nối không được thu dọn | Xây dựng chính sách xử lý `exceptionCaught` và đóng kết nối phù hợp |

## 11. Tự kiểm tra kiến thức

1. Một kết nối TCP gửi `"GET"` ở lần đọc thứ nhất và `" /home\n"` ở lần đọc thứ hai. Vì sao không nên phân tích lệnh ngay trên từng sự kiện `channelRead`?
2. Một server có 5.000 client nhưng chỉ có một số lượng giới hạn worker EventLoop. Điều gì cho phép nó phục vụ được nhiều client và điều gì có thể làm tất cả cùng chậm?
3. Trong pipeline `FrameDecoder → StringDecoder → StringEncoder → BusinessHandler`, vì sao `ctx.writeAndFlush(String)` tại BusinessHandler vẫn chạy qua StringEncoder?
4. Khi handler giữ `ByteBuf` để đưa vào tác vụ xử lý ngoài EventLoop, cần làm gì để tránh lỗi vòng đời bộ nhớ?
5. `ChannelFuture` ghi thành công và ACK từ ứng dụng client khác nhau ở điểm nào?
6. Nếu cần nhận UDP datagram, cấu trúc Channel/Pipeline nào có thể tái sử dụng, và điều gì khác biệt với TCP?

**Bài tập thực hành:** Mở rộng echo server thành dịch vụ `UPPERCASE`: mỗi dòng UTF-8 trả về chữ in hoa theo quy tắc ứng dụng. Sau đó tạo `EmbeddedChannel` test cho (a) một dòng bị chia thành hai `ByteBuf`, (b) hai dòng đến cùng lúc, (c) dòng vượt giới hạn 8192 byte. Cuối cùng quan sát `channelWritabilityChanged` khi chủ động tạo tải outbound lớn trong môi trường thử nghiệm.

## Ghi nhớ

Một **socket TCP** chuyển luồng byte. Netty dùng **Channel** để biểu diễn đầu cuối I/O, **EventLoop** để điều phối sự kiện bất đồng bộ, **Pipeline** để định tuyến xử lý hai chiều và **Handler** để thực hiện từng bước của giao thức. Muốn ứng dụng đúng và ổn định, cần xác định ranh giới thông điệp, giữ callback EventLoop ngắn, quản lý ownership của `ByteBuf` và theo dõi khả năng ghi khi tải tăng.

