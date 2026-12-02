# Đóng nửa kết nối và xử lý đầu vào đã kết thúc

Trong chương **Channel và vòng đời** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, một kết nối TCP có thể **ngừng truyền dữ liệu theo một chiều nhưng vẫn tiếp tục truyền ở chiều còn lại**. Hiện tượng đó gọi là **đóng nửa kết nối** (*TCP half-close*, *half-closure*). Khi viết client/server bất đồng bộ với Netty, cần phân biệt việc **đầu vào đã kết thúc** với việc **toàn bộ Channel đã đóng**: hai tình huống này không có cùng ý nghĩa và không nên được xử lý bằng cùng một callback.

Ví dụ, client gửi hết một tập dữ liệu, thông báo rằng sẽ không gửi byte nào thêm, nhưng **vẫn muốn chờ server tính toán và trả kết quả**. TCP hỗ trợ quy trình này thông qua việc đóng riêng chiều gửi. Phía server có thể tiếp nhận thông báo đầu vào đã kết thúc, hoàn tất xử lý dữ liệu đã đọc, ghi phản hồi và chỉ đóng hẳn kết nối sau khi gửi xong.

Bài học tập trung vào `ChannelOption.ALLOW_HALF_CLOSURE`, `ChannelInputShutdownEvent`, TCP FIN, thứ tự xử lý inbound/outbound, ví dụ Java/Netty 4.x, quản lý thời hạn và tài nguyên. Những nguyên tắc về `EventLoop`, `ChannelPipeline`, codec, `ByteBuf`, reference counting, backpressure, TLS và `EmbeddedChannel` vẫn áp dụng khi sử dụng half-close.

## 1. Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích sự khác nhau giữa **đóng chiều gửi**, **đóng chiều nhận** và **đóng toàn bộ kết nối TCP**.
2. Mô tả quan hệ giữa TCP FIN, EOF ở Java và sự kiện `ChannelInputShutdownEvent` trong Netty.
3. Biết vì sao Netty thường đóng Channel khi gặp EOF nếu **chưa bật** half-closure.
4. Cấu hình `ALLOW_HALF_CLOSURE` đúng cho accepted child Channel, theo dõi sự kiện đầu vào kết thúc và gửi phản hồi sau khi đã nhận FIN.
5. Phân biệt `channelReadComplete`, `channelInactive`, `isActive` và sự kiện input shutdown.
6. Thiết kế framing, timeout, quota, backpressure và giải phóng `ByteBuf` cho phiên truyền dữ liệu kết thúc bằng EOF.
7. Kiểm thử half-close bằng TCP socket thật; hiểu giới hạn của kiểm thử handler bằng `EmbeddedChannel`.

## 2. TCP có hai chiều dữ liệu độc lập

TCP là kết nối **full-duplex**: hai phía có thể gửi và nhận dữ liệu đồng thời. Một bên có thể ngừng **gửi** mà không cần ngừng **nhận**. Trong Java cổ điển, `Socket.shutdownOutput()` đóng chiều gửi; `Socket.shutdownInput()` đóng chiều nhận; còn `Socket.close()` đóng toàn bộ socket.

Giả sử client đã gửi đầy đủ request:

```mermaid
sequenceDiagram
    participant C as TCP Client
    participant S as Netty TCP Server
    C->>S: Dữ liệu request (nhiều phần)
    C->>S: TCP FIN (không gửi thêm)
    Note over C: Chiều gửi của client đã đóng
    Note over S: Đầu vào từ client tới server kết thúc
    S->>S: Xử lý dữ liệu đã nhận
    S-->>C: Response
    S-->>C: FIN / đóng chiều gửi
    Note over C: Client đọc response rồi gặp EOF
```

**FIN chỉ thông báo kết thúc dòng byte theo một hướng.** Nếu client gửi FIN cho server, chiều **client → server** kết thúc; chiều **server → client** vẫn có thể truyền dữ liệu. FIN được sắp theo thứ tự trong dòng byte TCP, nên sau khi đọc hết những byte đã gửi trước FIN, phía nhận mới thấy kết thúc dòng dữ liệu.

| Thao tác ở client | Chiều client → server | Chiều server → client | Kết quả điển hình |
| --- | --- | --- | --- |
| Client tiếp tục kết nối bình thường | Có thể gửi | Có thể nhận | Giao tiếp hai chiều |
| Client gọi `shutdownOutput()` | Không gửi thêm byte ứng dụng | Vẫn có thể nhận | Server nhận EOF ở chiều đọc, có thể tiếp tục trả lời |
| Client gọi `shutdownInput()` | Vẫn có thể gửi | Client ngừng đọc ở phía ứng dụng | Không phải tín hiệu thông báo server rằng client đã gửi xong |
| Client gọi `close()` | Kết thúc | Kết thúc | Toàn bộ socket của client được đóng; không còn dùng để đợi response |
| Đường truyền bị reset/lỗi | Không đáng tin cậy | Không đáng tin cậy | Có thể nhận ngoại lệ/reset thay vì EOF bình thường |

**Phân biệt FIN với RST:** FIN biểu đạt một kết thúc có trật tự của dòng byte theo hướng gửi; TCP RST báo tình trạng kết nối bị reset. Ở Java, đọc sau FIN thường trả về `-1` khi đã đọc hết dữ liệu; reset có thể tạo `IOException`/`SocketException`. Không được xem mọi IOException là “client đã gửi xong request một cách hợp lệ”.

### 2.1. Half-close là trạng thái ở tầng TCP, không phải quy tắc cho mọi giao thức

TCP hỗ trợ half-close, nhưng một số giao thức ứng dụng hoặc thư viện chọn đóng luôn kết nối khi thấy EOF. Chẳng hạn, HTTP/1.1 thường xác định ranh giới body bằng `Content-Length` hoặc chunked framing; WebSocket có quy trình đóng ở tầng giao thức; TLS dùng cơ chế đóng phiên bảo mật như `close_notify`. **Không tự động sử dụng TCP FIN làm dấu kết thúc mọi HTTP request hoặc phiên TLS.**

Half-close hữu ích khi thiết kế **giao thức TCP tùy biến** mà bên gửi có quyền thông báo “đã gửi xong toàn bộ input” và bên nhận chỉ trả kết quả sau đó. Tình huống này cần được quy định rõ trong protocol contract.

## 3. EOF, input shutdown và đóng toàn bộ Channel trong Netty

Khi đọc socket TCP, Netty có thể gặp **EOF** sau khi đối tác đã gửi FIN và mọi byte trước FIN đã được tiêu thụ. Cách Netty phản ứng tùy cấu hình của Channel.

### 3.1. Hành vi mặc định: đóng hẳn Channel

Với socket transport thông dụng của Netty 4.x, nếu **không bật** `ALLOW_HALF_CLOSURE`, khi nhận EOF từ phía đối tác, Netty thường đóng Channel. Pipeline có thể nhận `channelInactive()` và sau đó sự kiện deregistration tương ứng. Ứng dụng không nên phụ thuộc vào cơ hội ghi response mới **sau khi** đã xử lý EOF trong cấu hình này.

```text
Client gửi FIN
    ↓
Netty đọc đến EOF
    ↓
ALLOW_HALF_CLOSURE = false
    ↓
Netty đóng Channel
    ↓
channelInactive / dọn phiên
```

Hành vi này phù hợp với nhiều ứng dụng coi EOF là kết thúc toàn bộ phiên và không cần gửi thêm dữ liệu. Nhưng nếu giao thức yêu cầu “gửi xong request rồi chờ response”, đóng toàn bộ Channel quá sớm có thể làm mất cơ hội trả lời.

### 3.2. Bật half-close: chỉ ngừng đầu vào

Bật tùy chọn trên **accepted child TCP Channel**:

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childHandler(childInitializer);
```

Đây là đoạn cấu hình minh họa; `bossGroup`, `workerGroup` và `childInitializer` được tạo ở ví dụ hoàn chỉnh phía dưới.

Khi input của child socket bị shutdown, Netty có thể phát **`ChannelInputShutdownEvent.INSTANCE`** đến pipeline qua `userEventTriggered(...)`, thay vì lập tức đóng toàn bộ Channel. Đầu ra vẫn có thể sử dụng để trả dữ liệu. Ứng dụng phải chủ động xác định khi nào gửi phản hồi cuối, đóng chiều gửi hoặc đóng toàn bộ kết nối.

```mermaid
flowchart TD
    A["TCP child Channel đang active"] --> B{"Netty đọc tới EOF?"}
    B -->|Chưa| C["channelRead, codec, business handler"]
    C --> A
    B -->|Có| D{"ALLOW_HALF_CLOSURE?"}
    D -->|false| E["Đóng Channel<br/>channelInactive"]
    D -->|true| F["Input shutdown<br/>ChannelInputShutdownEvent"]
    F --> G["Không chờ input mới<br/>vẫn có thể gửi outbound"]
    G --> H["Hoàn tất xử lý và trả kết quả"]
    H --> I["Đóng output hoặc đóng hẳn Channel"]
```

**Lưu ý quan trọng:** `ALLOW_HALF_CLOSURE` là tùy chọn thuộc **socket Channel được accept**, vì vậy ở `ServerBootstrap` cần dùng `childOption(...)`, không chỉ `option(...)` cho parent `NioServerSocketChannel`. Trên TCP client dùng `Bootstrap`, option được áp dụng cho chính client Channel bằng `option(...)`.

Tùy transport, hệ điều hành và trạng thái lỗi, không phải mọi kiểu ngắt kết nối đều biến thành sự kiện input shutdown thành công. Nếu socket bị reset hoặc đóng vì lỗi, luồng xử lý có thể đi vào `exceptionCaught`/`channelInactive` thay vì đường half-close.

### 3.3. Sự kiện nào thể hiện điều gì?

| Tín hiệu | Ý nghĩa | Có phải input EOF? |
| --- | --- | --- |
| `channelRead(msg)` | Pipeline nhận message hoặc fragment đã được codec xử lý | **Không** |
| `channelReadComplete()` | Hoàn tất một đợt đọc của Channel | **Không**; peer có thể gửi tiếp |
| `ChannelInputShutdownEvent` | Netty báo chiều input của Channel đã shutdown | **Có thể là tín hiệu xử lý EOF** khi bật half-closure |
| `channelInactive()` | Channel không còn active | **Không đồng nghĩa** chỉ đóng nửa kết nối |
| `channelUnregistered()` | Channel không còn được đăng ký trên EventLoop | **Không** |
| `ChannelFuture` của `writeAndFlush` | Kết quả thao tác ghi bất đồng bộ | **Không**; không xác nhận peer đã xử lý |
| `SslHandshakeCompletionEvent` | Kết quả bắt tay TLS | **Không**; là sự kiện riêng ở tầng bảo mật |

Với half-closure, input đã ngừng nhưng Channel có thể vẫn `isOpen() == true` và `isActive() == true` tùy implementation. Do đó **không dùng riêng `isActive()` để quyết định “còn có thể đọc tiếp hay không”**. Nếu cần truy vấn trạng thái từng chiều trên một Channel hỗ trợ half-close, Netty có các API của `DuplexChannel` như `isInputShutdown()` và `isOutputShutdown()`. Trong logic nghiệp vụ, một cờ “đã nhận EOF” được cập nhật bởi đúng sự kiện cũng thường hữu ích.

## 4. Thiết kế giao thức kết thúc đầu vào bằng EOF

Có hai lớp ranh giới cần phân biệt:

1. **Ranh giới thông điệp**: một request hoặc frame kết thúc ở đâu? Có thể dùng length-prefix hoặc newline.
2. **Ranh giới toàn bộ đầu vào của phiên**: client còn gửi thêm thông điệp không? Có thể quy định FIN là dấu chấm hết của chuỗi request.

Ví dụ giao thức đơn giản:

```text
Client gửi:
  apple\n
  banana\n
  cherry\n
  TCP FIN

Server gửi:
  echo: apple\n
  echo: banana\n
  echo: cherry\n
  total=3\n
  (đóng kết nối)
```

Trong ví dụ, mỗi newline đánh dấu **kết thúc một frame**, còn FIN đánh dấu **không còn frame nào nữa**. Server có thể trả từng dòng echo khi nhận, sau đó gửi bản tổng kết `total=3` khi thấy EOF. Nếu client gửi một dòng dở dang không có newline rồi gửi FIN, server phải có chính sách rõ: từ chối frame thiếu dấu kết thúc, hoặc quy định dòng cuối có thể kết thúc bằng EOF với codec đặc biệt.

Không mặc định rằng `LineBasedFrameDecoder` sẽ tự đưa mọi phần còn lại trong buffer thành một frame hợp lệ khi gặp EOF. Nếu giao thức đòi xử lý phần dữ liệu dở dang, cần thiết kế decoder và cơ chế `decodeLast`/EOF thích hợp, hoặc chọn framing mà trạng thái cuối có thể kiểm tra chính xác.

### 4.1. Vì sao không dựa vào `channelReadComplete`?

Một lần đọc TCP có thể nhận một phần hoặc nhiều frame. `channelReadComplete()` chỉ phản ánh một **đợt đọc**, không phản ánh đầu kia đã đóng chiều gửi. Client có thể tiếp tục gửi dữ liệu sau hàng giây, nên việc tổng kết request trong `channelReadComplete` có nguy cơ xử lý thiếu đầu vào.

Ngược lại, một event EOF biểu thị đầu gửi đã thông báo kết thúc chiều dữ liệu tương ứng. Tuy nhiên, EOF **không thay** yêu cầu kiểm tra toàn vẹn của frame: server phải xác nhận không còn frame dở dang hoặc dữ liệu thừa trái giao thức.

## 5. Ví dụ Netty 4.x: echo rồi tổng kết sau input shutdown

Chương trình sau là **TCP server** dùng Java NIO, chỉ bind `127.0.0.1:9094`. Mỗi client có một pipeline gồm decoder theo dòng, decoder/encoder UTF-8 và handler giữ bộ đếm riêng cho phiên. Bật `ALLOW_HALF_CLOSURE` để khi client gửi FIN, server **không đóng Channel ngay**, mà gửi một dòng tổng kết rồi chủ động đóng sau khi lệnh ghi hoàn tất.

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
import io.netty.channel.socket.ChannelInputShutdownEvent;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class HalfCloseEchoServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                // Quan trọng: áp dụng cho các accepted TCP child sockets.
                .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(4096))
                            .addLast("decode", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encode", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("session", new SessionHandler());
                    }
                })
                .bind("127.0.0.1", 9094)
                .sync()      // Được gọi trên main thread, không phải EventLoop.
                .channel();

            System.out.println("Listening on 127.0.0.1:9094");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    private static final class SessionHandler
            extends SimpleChannelInboundHandler<String> {
        private int receivedLines;
        private boolean inputEnded;

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String line) {
            if (inputEnded) {
                // Bảo vệ logic khỏi dữ liệu không mong đợi sau EOF.
                return;
            }

            receivedLines++;
            ctx.writeAndFlush("echo: " + line + "\n")
                .addListener(
                    ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
        }

        @Override
        public void userEventTriggered(
                ChannelHandlerContext ctx, Object event)
                throws Exception {
            if (event == ChannelInputShutdownEvent.INSTANCE) {
                if (inputEnded) {
                    return; // Phòng ngừa xử lý sự kiện trùng.
                }

                inputEnded = true;
                System.out.println("Input ended for " + ctx.channel().id());

                // Đầu vào đã hết, nhưng chiều gửi phản hồi vẫn còn dùng được.
                ctx.writeAndFlush("total=" + receivedLines + "\n")
                    .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            super.userEventTriggered(ctx, event);
        }

        @Override
        public void channelInactive(ChannelHandlerContext ctx) {
            System.out.println("Fully inactive: " + ctx.channel().id());
            ctx.fireChannelInactive();
        }

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            System.err.println("Connection error: " + cause);
            ctx.close();
        }
    }
}
```

**Đọc code theo các điểm quan trọng:**

1. `.childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)` bật half-close trên accepted TCP socket. Parent ServerChannel chỉ làm nhiệm vụ lắng nghe/accept.
2. `LineBasedFrameDecoder(4096)` giới hạn độ dài dòng logic; `StringDecoder`/`StringEncoder` chuyển đổi UTF-8. Phần business handler nhận `String`, không thao tác trực tiếp trên inbound `ByteBuf`.
3. `channelRead0` chạy khi đã có một frame hợp lệ, tăng bộ đếm và trả echo.
4. `userEventTriggered` nhận `ChannelInputShutdownEvent.INSTANCE` khi Netty thông báo input đã shutdown. Đây là thời điểm **tổng kết toàn bộ input**, khác với `channelReadComplete`.
5. `ctx.writeAndFlush("total=...")` gửi phản hồi cuối. `ChannelFutureListener.CLOSE` yêu cầu đóng Channel **sau khi future của thao tác ghi này hoàn tất**. Nhờ các lệnh ghi đã đưa vào outbound theo thứ tự trong cùng EventLoop, ta không đóng quá sớm ngay trong callback EOF.
6. `channelInactive` xảy ra khi kết nối không còn active, còn input shutdown trước đó chỉ kết thúc một chiều của TCP. Hai tình huống có logic cleanup khác nhau.

**Phạm vi ví dụ:** Giao thức là line-based TCP và giả định client gửi các dòng **đầy đủ, kết thúc bằng newline** trước FIN. Mã chưa có giới hạn tổng số dòng/byte cho một phiên, timeout, xác thực, TLS, retry, điều tiết outbound khi client đọc chậm hay chính sách dành cho frame cuối không hoàn chỉnh. Một triển khai sản xuất phải bổ sung các bảo vệ đó.

**Không hiểu nhầm completion:** Listener của `writeAndFlush` báo trạng thái ghi ở tầng Netty; nó không chứng minh ứng dụng bên kia đã đọc hay ghi nhận `total=...`. Nếu cần xác nhận nghiệp vụ, phải định nghĩa ACK ở giao thức ứng dụng trước khi kết thúc phiên.

## 6. Java client: ngừng gửi nhưng tiếp tục đọc

Để thử **half-close thực sự**, không chỉ dùng `socket.close()` sau khi gửi request: đóng toàn bộ socket có thể khiến client không còn đọc được phản hồi. Hãy dùng `shutdownOutput()` để chấm dứt chiều gửi, rồi giữ chiều nhận hoạt động.

Client dùng Java tiêu chuẩn, không cần Netty:

```java
import java.io.ByteArrayOutputStream;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.Socket;
import java.nio.charset.StandardCharsets;

public final class HalfCloseClient {
    public static void main(String[] args) throws Exception {
        try (Socket socket = new Socket("127.0.0.1", 9094)) {
            socket.setSoTimeout(5_000);

            OutputStream out = socket.getOutputStream();
            byte[] request = ("apple\n" + "banana\n" + "cherry\n")
                .getBytes(StandardCharsets.UTF_8);

            out.write(request);
            out.flush();

            // Gửi FIN ở chiều client -> server sau dữ liệu đã gửi.
            socket.shutdownOutput();

            // Chiều server -> client vẫn có thể nhận dữ liệu.
            InputStream in = socket.getInputStream();
            ByteArrayOutputStream response = new ByteArrayOutputStream();
            byte[] buffer = new byte[1024];

            int n;
            while ((n = in.read(buffer)) != -1) {
                response.write(buffer, 0, n);
            }

            System.out.print(response.toString(
                StandardCharsets.UTF_8.name()));
        }
    }
}
```

Khi server và client hoạt động bình thường, output có thể là:

```text
echo: apple
echo: banana
echo: cherry
total=3
```

Các phản hồi echo có thể đã được server ghi trước khi client gửi FIN; `shutdownOutput()` chỉ thông báo không còn dữ liệu ở chiều gửi. `read()` trên client kết thúc bằng `-1` khi server đóng chiều gửi và mọi dữ liệu trước FIN đã được đọc.

`socket.setSoTimeout(5_000)` chỉ giới hạn thời gian chờ của **các thao tác đọc** trên socket. Nó không phải deadline tổng cho phiên, timeout cho mọi lần ghi hoặc bảo đảm server phải hoàn tất trong 5 giây kể từ lúc bắt đầu. Nếu server treo hoặc không kết thúc response, client có thể bị `SocketTimeoutException` thay vì EOF.

### 6.1. Vì sao dùng client thật thay vì chỉ gọi handler trực tiếp?

Half-close là hành vi của **socket TCP và kernel**. `EmbeddedChannel` có thể kiểm tra logic khi nhận một user event, nhưng không chứng minh rằng OS đã gửi FIN hay Netty transport đã chuyển nó thành event đúng cách. Test integration với `Socket.shutdownOutput()` kiểm chứng **đường đi từ FIN → Netty input shutdown → outbound response**.

Trong bài thực hành, có thể quan sát bằng một TCP text client hỗ trợ gửi EOF theo **chiều gửi** mà vẫn giữ socket nhận phản hồi. Không nên giả định mọi chương trình `nc` hoạt động giống nhau khi gõ Ctrl+D: hành vi phụ thuộc phiên bản `nc` và chế độ stdin, nên Java client ở trên là cách thử có kiểm soát hơn.

## 7. Server cũng có thể chủ động đóng riêng chiều gửi

Half-close không chỉ dành cho client. Nếu server muốn thông báo **không còn gửi response** nhưng vẫn cho client gửi dữ liệu, server cũng có thể đóng riêng chiều outbound với API tương ứng trên loại Channel hỗ trợ song công (`DuplexChannel`).

Ví dụ ý tưởng:

```java
// Đây là một đoạn minh họa bên trong handler TCP.
// Chỉ dùng khi Channel triển khai DuplexChannel và giao thức cho phép.
DuplexChannel duplex = (DuplexChannel) ctx.channel();

ctx.writeAndFlush("last response\n").addListener(future -> {
    if (future.isSuccess()) {
        duplex.shutdownOutput().addListener(shutdown -> {
            if (!shutdown.isSuccess()) {
                ctx.close();
            }
        });
    } else {
        ctx.close();
    }
});
```

Cần import `io.netty.channel.socket.DuplexChannel` và xây dựng chính sách xử lý lifecycle đầy đủ. `shutdownOutput()` là thao tác bất đồng bộ ở Netty, khác với `Channel.close()` vốn đóng toàn bộ Channel. Sau khi server đóng chiều gửi, phía client đọc đến EOF nhưng server **vẫn có thể còn nhận** dữ liệu theo thiết kế giao thức và trạng thái socket.

Tuy nhiên, không nên áp dụng half-close một cách tùy ý khi giao thức đã quy định đóng toàn phiên, đặc biệt trên TLS hoặc HTTP/WebSocket. Việc tiếp tục đọc sau khi đã đóng chiều gửi cũng cần deadline và quota để ngăn giữ tài nguyên vô hạn.

## 8. Các trạng thái Channel trong lúc half-close

Bốn trạng thái `open`, `registered`, `active` và `writable` phản ánh những khía cạnh khác nhau của Channel. **Không có cờ nào trong số đó một mình nói chính xác input đã kết thúc hay chưa.**

| Thời điểm | `isOpen()` | `isRegistered()` | `isActive()` | Input / Output |
| --- | --- | --- | --- | --- |
| Child TCP vừa active | Thường true | Thường true | Thường true | Hai chiều đang hoạt động |
| Sau khi nhận FIN và được phép half-close | Có thể vẫn true | Thường true | Có thể vẫn true | Input đã shutdown; output còn hoạt động |
| Trong lúc gửi phản hồi cuối | Có thể true | Thường true | Có thể true | Không đọc thêm input; outbound vẫn đang ghi |
| Sau khi đóng hoàn toàn | False | Thường false | False | Không còn sử dụng Channel |

Các giá trị là mô tả **tình huống điển hình** của TCP Channel, không phải cam kết snapshot cố định cho mọi transport, mọi thread và mọi thời điểm. `isWritable()` không được đưa vào bảng vì nó còn tùy **write buffer, watermark và flow control**: input đã shutdown không tự biến outbound thành `unwritable`, và outbound writable không bảo đảm có thể ghi vô hạn.

### 8.1. Không nhầm input shutdown với inactive

Khi `ALLOW_HALF_CLOSURE=true`, có thể xảy ra:

```text
channelActive
    │
    ├── channelRead(frame 1)
    ├── channelRead(frame 2)
    │
    ├── userEventTriggered(ChannelInputShutdownEvent)
    │        │
    │        └── hoàn tất logic, writeAndFlush(response)
    │
    ├── close sau phản hồi cuối
    │
    ├── channelInactive
    └── channelUnregistered
```

Đây là **luồng dễ gặp**, không phải thứ tự callback bất biến của tất cả transport/phiên bản. Nếu có exception, reset, close sớm hoặc handler riêng làm thay đổi pipeline, các callback có thể khác.

`channelReadComplete` có thể xuất hiện giữa các sự kiện đọc; đừng dùng nó để thay cho `ChannelInputShutdownEvent`. Cũng đừng viết handler chỉ cleanup ở `channelInactive` nếu giao thức còn cần thực hiện **tổng kết sau EOF**.

### 8.2. Handler có executor riêng cần lưu ý gì?

Trong pipeline mặc định, `userEventTriggered` và `channelRead` của cùng child Channel thường chạy trên EventLoop của Channel, nên biến `inputEnded` và `receivedLines` trong handler theo kết nối có thể cập nhật tuần tự.

Nếu handler được đăng ký với `EventExecutorGroup` khác, callback có thể chạy trên `ctx.executor()` thay vì I/O EventLoop. Nếu còn có các thread nghiệp vụ bên ngoài truy cập cùng state, cần chọn một **executor sở hữu state** hoặc có cơ chế đồng bộ hóa. Đừng giả định “state của Channel” tự động thread-safe với mọi đường truy cập.

## 9. Framing: EOF không cứu được frame dở dang

TCP không giữ ranh giới message; đây là nguyên nhân gây lỗi phổ biến trong giao thức half-close.

### 9.1. Ví dụ length-prefix

Một giao thức có thể dùng **4 byte độ dài + N byte payload**, lặp lại nhiều lần rồi FIN:

```text
[Length=5][hello][Length=5][world][FIN]
```

Khi nhận FIN, server phải xác định:

- Đã đọc hết header chưa?
- Nếu header báo N byte, đã nhận đủ N byte chưa?
- Có byte thừa không thuộc frame hợp lệ không?
- Tổng số frame/byte có vượt quota không?

Nếu FIN đến giữa một frame, đó là **request bị cắt cụt**, không được coi là một frame hoàn chỉnh chỉ vì stream đã hết. Decoder có thể cần xử lý EOF bằng `decodeLast`, trạng thái còn thiếu byte và policy tương ứng. Một số decoder có sẵn sẽ báo lỗi; một số logic do ứng dụng tự viết phải chủ động kiểm tra. Không khẳng định chỉ cần `channelInactive` là đủ để phát hiện mọi frame lỗi.

### 9.2. Định nghĩa “kết thúc input” trong giao thức

Không phải giao thức nào cũng nên dùng EOF làm dấu kết thúc request:

| Giao thức/tình huống | Ranh giới message | Vai trò của half-close |
| --- | --- | --- |
| TCP line protocol đơn giản | Newline | FIN có thể đánh dấu hết chuỗi dòng |
| Length-prefixed TCP | Trường độ dài | FIN chỉ hợp lệ khi không còn frame dở dang |
| Upload một dòng byte tới EOF | EOF theo hợp đồng ứng dụng | Có thể dùng client `shutdownOutput` rồi chờ kết quả |
| HTTP/1.1 | `Content-Length`/chunked hoặc quy tắc RFC tương ứng | Không dùng FIN tùy tiện như dấu hoàn tất body |
| WebSocket | Frame và control frame Close | Không thay thế handshake đóng giao thức bằng TCP half-close |
| TLS | Các bản ghi TLS và `close_notify` | Cần quy tắc đóng riêng của lớp bảo mật |

Việc phụ thuộc vào EOF để xác định request hoàn tất còn kéo theo rủi ro client không bao giờ gửi FIN. Vì vậy protocol phải có **deadline** và có thể yêu cầu giới hạn tổng thời gian upload.

## 10. Timeout, backpressure và giới hạn tài nguyên

Một server bật half-close có thể gặp hai dạng giữ tài nguyên:

1. **Client không bao giờ kết thúc input:** gửi một ít dữ liệu rồi im lặng, hoặc gửi nhỏ giọt để né read-idle timeout.
2. **Server đã nhận FIN nhưng peer đọc response rất chậm:** dữ liệu outbound dồn vào write buffer, trong khi Channel vẫn được giữ để chờ gửi xong.

Các giới hạn nên có:

| Giai đoạn | Rủi ro | Biện pháp |
| --- | --- | --- |
| Trước FIN | Client gửi dữ liệu vô hạn | Tổng byte/frame quota, maximum frame size, rate limit |
| Trước FIN | Client idle hoặc gửi “nhỏ giọt” | Read idle timeout **và** deadline tổng phiên |
| Nhận input shutdown | Request bị dở dang hoặc dư dữ liệu | Kiểm tra trạng thái decoder và ràng buộc giao thức |
| Sau FIN, đang tính kết quả | Business task chậm | Deadline xử lý, bounded executor, cancellation |
| Sau FIN, đang ghi | Client đọc chậm, write buffer tăng | `isWritable`, watermarks, giới hạn outbound và write timeout |
| Khi lỗi/đóng | Task, timer, `ByteBuf` còn giữ ngoài pipeline | Hủy có kiểm soát, cleanup, `retain()/release()` cân bằng |

**Không chặn EventLoop chờ FIN:** Tránh các vòng `while (!inputEnded) Thread.sleep(...)` hoặc `future.sync()` trong handler. Kết thúc input phải được xử lý theo event; nếu việc xử lý sau FIN là blocking/CPU nặng, offload sang executor nghiệp vụ có giới hạn và quay lại EventLoop khi cần cập nhật state/ghi phản hồi.

### 10.1. Writability chỉ nói về outbound

Trong lúc chờ gửi response, `ctx.channel().isWritable()` phản ánh khả năng nhận thêm message theo cơ chế Netty, bao gồm write-buffer watermarks. Nếu false, ứng dụng nên **giảm hoặc tạm ngừng sản xuất outbound**, không xếp hàng response vô hạn.

`channelWritabilityChanged` có thể giúp resume producer khi buffer hạ áp lực. `setAutoRead(false)` chỉ điều khiển đọc tự động inbound; **sau khi input đã shutdown**, thao tác tắt đọc không giải quyết tình trạng peer đọc response quá chậm. Đặt write timeout và quota outbound phù hợp sẽ liên quan hơn.

### 10.2. ByteBuf và reference counting

Trong ví dụ `SessionHandler` dùng `String` nên không cần tự release inbound ByteBuf đã qua codec. Nhưng với handler nhận trực tiếp `ByteBuf`, ownership quan trọng:

- `SimpleChannelInboundHandler<ByteBuf>` thường tự release inbound reference khi `channelRead0` kết thúc.
- Nếu muốn dùng buffer **sau** khi input shutdown và sau callback trước đó, phải sao chép dữ liệu hoặc `retain()`/`release()` đúng một lần cho reference giữ thêm.
- Khi gửi buffer outbound, xác định quyền sở hữu đã chuyển cho pipeline hay chưa; không giải phóng sớm buffer mà Netty vẫn cần ghi.
- Khi Channel đóng, timer bị hủy, business task thất bại hoặc future không còn hợp lệ, vẫn phải dọn tất cả buffer do ứng dụng giữ.

**Half-close không tự động quản lý tài nguyên ngoài pipeline.** Nó chỉ cho phép giữ một chiều truyền còn hoạt động; mọi queue, scheduled task và buffer ứng dụng vẫn cần lifecycle rõ ràng.

## 11. TLS và đóng phiên bảo mật

Half-closure ở TCP **không đồng nghĩa** TLS đã kết thúc đúng giao thức. Với TLS, tầng bảo mật sử dụng `close_notify` và có các yêu cầu riêng về dữ liệu cuối, thứ tự đóng và xác thực việc chấm dứt dòng dữ liệu. Đóng chiều TCP một cách bất ngờ mà không tuân thủ quy tắc TLS có thể khiến phía nhận coi dữ liệu là bị cắt cụt.

Nếu cần giao thức upload rồi response qua TLS, ưu tiên **dấu kết thúc ở tầng ứng dụng** (độ dài, frame kết thúc, command `END`...) và quy trình đóng TLS đúng theo `SslHandler`/runtime, thay vì áp dụng mù quáng `shutdownOutput()` của TCP socket.

Các yếu tố cần kiểm tra gồm: TLS handshake đã hoàn tất trước khi xử lý request chưa, tín hiệu kết thúc body ở tầng application là gì, `SslHandler` có được bố trí đúng trong child pipeline không, và khi hủy phiên có cleanup/timeout thích hợp không.

## 12. Kiểm thử: EmbeddedChannel và TCP thật

### 12.1. Kiểm thử đơn vị logic EOF với EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm thử handler khi **một input-shutdown user event được phát**. Nó không cần mở cổng TCP, nên nhanh và có thể kiểm tra deterministic các nội dung như:

1. Gửi hai inbound message vào `SessionHandler` và xác nhận hai echo.
2. Phát `ChannelInputShutdownEvent.INSTANCE` vào pipeline.
3. Xác nhận handler gửi dòng `total=2` và yêu cầu đóng Channel sau thao tác ghi cuối.
4. Kiểm tra event không làm tăng bộ đếm một lần nữa, và toàn bộ outbound `ByteBuf` được giải phóng.

Ví dụ khung test:

```java
EmbeddedChannel ch = new EmbeddedChannel(
    new StringEncoder(StandardCharsets.UTF_8),
    new SessionHandler()
);

try {
    ch.writeInbound("one");
    ch.writeInbound("two");

    // Mô phỏng event đã được transport phát sau EOF.
    ch.pipeline().fireUserEventTriggered(
        ChannelInputShutdownEvent.INSTANCE);

    ch.runPendingTasks();

    // Đọc outbound ByteBuf, giải mã/assert "echo: one", "echo: two",
    // "total=2"; giải phóng từng ByteBuf đã readOutbound().
} finally {
    ch.finishAndReleaseAll();
}
```

Đây là **khung minh họa**, giả định `SessionHandler` từ ví dụ server có thể được truy cập trong test, cần import các Netty classes và bổ sung assertion cũng như code release các `ByteBuf` đã lấy ra. Kiểm thử unit này không xác nhận FIN thực sự trên socket, timing của transport, hay hành vi reset.

### 12.2. Integration test TCP half-close

Dùng server thật trên loopback và client gọi `shutdownOutput()`. Các trường hợp nên có:

| Ca kiểm thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Client gửi đủ dòng và FIN | Gửi `a\nb\n`, `shutdownOutput()`, tiếp tục đọc | Server echo hai dòng, gửi `total=2` rồi đóng |
| Client đóng socket toàn bộ | Gửi request rồi gọi `close()` | Không giả định client còn đọc được response; server dọn phiên |
| Không bật `ALLOW_HALF_CLOSURE` | Giữ server theo mặc định | Không kỳ vọng response sau EOF từ cùng pipeline như chế độ half-close |
| Client không gửi FIN | Gửi một phần rồi im lặng | Chính sách idle/deadline kết thúc phiên, không treo mãi |
| Frame thiếu newline | Gửi `abc` rồi FIN | Phát hiện/áp dụng policy cho frame chưa đủ, không tự nhận thành công |
| Client đọc phản hồi rất chậm | Gửi nhiều dữ liệu hợp lệ, half-close rồi không đọc | Kiểm soát write buffer, quota và write timeout |
| Reset giữa chừng | Client reset connection | Xử lý lỗi/cleanup; không mặc định nhận input-shutdown event |
| TLS | Chạy đúng giao thức bảo mật | Không dựa riêng FIN làm bằng chứng TLS đóng hợp lệ |

Trong integration test tự động, bind cổng `0` và lấy local address thực tế để tránh xung đột cổng; đóng hết Channel/EventLoopGroup ở `finally` và dùng timeout để test không treo.

**Phân biệt bằng chứng:** unit test `EmbeddedChannel` chứng minh handler phản ứng đúng khi có event; integration test socket thật mới chứng minh transport/OS và Netty phát event như kỳ vọng.

## 13. Những lỗi thường gặp

| Lỗi | Tác động | Cách sửa |
| --- | --- | --- |
| Dùng `close()` thay `shutdownOutput()` ở client | Client mất khả năng tiếp tục đọc response | Đóng riêng chiều gửi và giữ input stream |
| Chờ `channelInactive()` mới tổng kết request sau FIN | Với half-close, Channel có thể vẫn active; tổng kết bị muộn hoặc không chạy | Xử lý `ChannelInputShutdownEvent` |
| Dùng `channelReadComplete()` như EOF | Tổng kết quá sớm khi client vẫn còn gửi | Phân biệt read batch với shutdown input |
| Không bật `ALLOW_HALF_CLOSURE` trên child Channel | Netty có thể đóng hẳn khi gặp EOF | Dùng `childOption(...)` đúng cấp |
| Coi EOF là chứng nhận frame cuối hoàn chỉnh | Chấp nhận dữ liệu bị cắt cụt | Kiểm tra framing/decoder state và policy |
| Chỉ kiểm tra `isActive()` trước khi đọc | Không biết riêng đầu vào đã shutdown | Theo dõi sự kiện/cờ input shutdown |
| Đóng Channel ngay sau `writeAndFlush` mà không chờ kết quả | Có thể đóng trước khi ghi hoàn tất | Dùng `ChannelFutureListener` phù hợp |
| Cho phép client im lặng hoặc nhỏ giọt vô hạn | Giữ socket, task, memory | Idle timeout, deadline tổng, byte/frame quota |
| Không kiểm soát peer đọc response chậm | Write buffer tăng, memory pressure | Watermark, `isWritable`, write timeout, giới hạn dữ liệu |
| Giữ `ByteBuf` inbound sau callback mà không retain | Use-after-release / `IllegalReferenceCountException` | Copy hoặc retain/release đúng ownership |
| Tự áp dụng TCP half-close dưới TLS | Có thể vi phạm quy trình đóng bảo mật | Dùng framing application + quy trình TLS closure |
| Đưa công việc sau FIN thành blocking trên EventLoop | Nhiều kết nối cùng trễ | Offload có giới hạn, callback bất đồng bộ |

## 14. Bài tập thực hành

**Bài 1 — So sánh hai cách kết thúc.** Chạy `HalfCloseEchoServer` và `HalfCloseClient`. Ghi log `channelRead0`, `ChannelInputShutdownEvent` và `channelInactive`. Thay `shutdownOutput()` bằng `close()` ở client và giải thích sự khác nhau về khả năng nhận `total=3`.

**Bài 2 — Bật/tắt half-close.** Bỏ `childOption(ALLOW_HALF_CLOSURE, true)` khỏi server trong bản thử nghiệm. Ghi nhận điều gì xảy ra khi client gửi FIN. Vì sao không thể dựa vào `channelInactive` để thay cho “đầu vào đã hoàn tất nhưng còn phải gửi response”?

**Bài 3 — Frame dở dang.** Sửa client gửi `hello` **không có newline**, rồi FIN. Quan sát xem `LineBasedFrameDecoder` có phát một dòng ứng dụng hoàn chỉnh không. Xây decoder hoặc policy để phản hồi “incomplete frame”, không gán thành công cho dữ liệu thiếu.

**Bài 4 — Deadline.** Bổ sung giới hạn tổng số byte và thời gian tối đa từ khi kết nối tới khi input shutdown. Thử client cứ vài giây gửi một byte để né idle timeout. Vì sao cần deadline tổng phiên bên cạnh read-idle timeout?

**Bài 5 — Response lớn.** Sau EOF, cho server tạo phản hồi đủ lớn để làm peer đọc chậm. Theo dõi `isWritable()`, watermark, số message chờ. Thiết kế producer giới hạn thay vì đẩy toàn bộ kết quả vào write buffer.

**Bài 6 — Đóng riêng chiều server.** Với giao thức cho phép, gửi response cuối rồi gọi `DuplexChannel.shutdownOutput()` thay vì đóng toàn bộ. Xây test xác nhận client nhận EOF nhưng server vẫn có thể xử lý chiều input còn mở theo chính sách.

**Bài 7 — Quản lý tài nguyên.** Chuyển đoạn xử lý sau FIN sang executor nghiệp vụ có giới hạn. Mô tả quyền sở hữu `ByteBuf`, timeout, huỷ khi Channel đóng, xử lý result đến muộn và hoàn tất outbound bằng listener.

### Câu hỏi tự kiểm tra

1. Khi client gọi `shutdownOutput()`, client còn có thể đọc response không?
2. TCP FIN đóng một chiều hay toàn bộ kết nối?
3. Trong Netty, callback nào giúp handler phân biệt “input đã kết thúc” với “Channel đã inactive” khi bật half-closure?
4. Vì sao `channelReadComplete()` không phải tín hiệu EOF?
5. Vì sao `ALLOW_HALF_CLOSURE` ở TCP server phải áp dụng bằng `childOption(...)`?
6. `isActive() == true` có bảo đảm input Channel vẫn còn mở không?
7. Tại sao EOF không đủ để khẳng định một length-prefixed frame đã hợp lệ?
8. Vì sao `writeAndFlush` có Future nhưng Future không thể thay thế ACK nghiệp vụ?
9. Khi client không bao giờ gửi FIN, cần những giới hạn gì?
10. Có thể áp dụng trực tiếp TCP half-close cho TLS/WebSocket/HTTP mà không xem xét protocol framing không?

**Kết luận:** Trong Netty, **đầu vào đã kết thúc** và **kết nối đã đóng hoàn toàn** là hai mốc khác nhau. Với TCP half-close được cho phép, server có thể nhận `ChannelInputShutdownEvent`, hoàn tất xử lý và **tiếp tục gửi phản hồi trên chiều outbound**. Thiết kế đúng đòi hỏi framing hợp lệ, timeout/quota, không chặn EventLoop, giữ đúng vòng đời `ByteBuf` và chỉ đóng Channel sau khi xử lý outbound theo chính sách giao thức.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelOption](https://netty.io/4.1/api/io/netty/channel/ChannelOption.html)
- [Netty 4.1 API — ChannelInputShutdownEvent](https://netty.io/4.1/api/io/netty/channel/socket/ChannelInputShutdownEvent.html)
- [Netty 4.1 API — DuplexChannel](https://netty.io/4.1/api/io/netty/channel/socket/DuplexChannel.html)
- [Netty 4.1 API — ChannelFutureListener](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
- [Java SE 21 — Socket](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/Socket.html)
