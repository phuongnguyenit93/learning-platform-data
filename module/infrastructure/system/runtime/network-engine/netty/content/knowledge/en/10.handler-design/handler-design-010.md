# Xử lý exceptionCaught và quyết định giữ hay đóng kết nối

Trong chương **Thiết kế Handler** của mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, `exceptionCaught(ChannelHandlerContext ctx, Throwable cause)` là điểm xử lý **ngoại lệ được chuyển qua `ChannelPipeline`**. Viết handler nhận callback này không chỉ để ghi log: ứng dụng còn phải quyết định có thể **giữ kết nối**, trả lỗi có kiểm soát và tiếp tục phục vụ request tiếp theo, hay phải **đóng kết nối** để bảo vệ tính toàn vẹn giao thức, tài nguyên và an toàn hệ thống.

Một quy tắc quan trọng:

> **Chỉ giữ kết nối khi chắc chắn ranh giới thông điệp vẫn nguyên vẹn, trạng thái phiên còn nhất quán, lỗi được cô lập và tài nguyên đã được xử lý đúng.** Khi không thể chứng minh những điều đó, ưu tiên đóng Channel thay vì cố đọc tiếp trên một luồng dữ liệu có thể đã mất đồng bộ.

Netty xây dựng client/server bất đồng bộ trên `EventLoop`, `Channel`, `ChannelPipeline`, codec và transport TCP/UDP. Trong thiết kế này, ngoại lệ có thể đến từ việc giải mã frame, xử lý nghiệp vụ, thao tác outbound, TLS hoặc tình trạng mạng. Các loại lỗi **không có chung chính sách xử lý**. Đặc biệt, ngoại lệ trong một callback `channelRead()` khác với kết quả `ChannelFuture` thất bại và cũng khác một `CompletableFuture` hoàn tất lỗi trên thread nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích `exceptionCaught(...)` thuộc đường truyền sự kiện nào và cách nó lan qua pipeline.
2. Phân biệt `ctx.fireExceptionCaught(cause)` với xử lý tiêu thụ ngoại lệ tại handler hiện tại.
3. Xác định các điều kiện để **trả lỗi rồi giữ Channel** so với **đóng Channel**.
4. Phân loại lỗi đầu vào không hợp lệ, frame quá dài, decoder mất đồng bộ, lỗi I/O, timeout, TLS handshake và lỗi lập trình.
5. Theo dõi các lỗi ghi bằng `ChannelFuture.addListener(...)`, không chờ đồng bộ trên EventLoop.
6. Giải phóng `ByteBuf` và tài nguyên phiên theo ownership, kể cả khi callback ném ngoại lệ.
7. Xây một server TCP minh họa lỗi recoverable và lỗi fatal, rồi kiểm thử bằng `EmbeddedChannel`.
8. Tổ chức logging/metrics đủ chẩn đoán nhưng không lộ dữ liệu nhạy cảm hoặc lặp log tràn ngập.

## 2. `exceptionCaught` nằm ở đâu trong ChannelPipeline?

Một `ChannelPipeline` gồm nhiều handler theo thứ tự. Dữ liệu inbound đi theo hướng từ **head đến tail** qua những handler xử lý inbound. Khi một handler phát sinh hoặc chuyển tiếp ngoại lệ, Netty thông báo qua `exceptionCaught(...)` cho context phù hợp; handler có thể xử lý và **dừng lan truyền**, hoặc gọi `ctx.fireExceptionCaught(cause)` để cho handler phía sau tiếp tục quan sát.

```mermaid
flowchart LR
    H["HEAD"] --> F["Frame decoder"]
    F --> D["String decoder"]
    D --> B["Business handler"]
    B --> E["Error policy handler"]
    E --> T["TAIL"]
    F -. "Decode exception" .-> E
    B -. "ctx.fireExceptionCaught(error)" .-> E
    E -->|"Recoverable"| K["Trả ERR, giữ Channel"]
    E -->|"Fatal"| C["Đóng Channel"]
```

Sơ đồ minh họa mục đích của **handler chính sách lỗi ở cuối pipeline**. Trong triển khai, exception được chuyển qua các context phía sau, và những handler trung gian có thể nhận/forward nó. Không phải mọi lỗi đều tự chạy thẳng đến handler cuối; một handler trước đó hoàn toàn có thể tiêu thụ ngoại lệ.

Ví dụ handler ghi nhận lỗi rồi chuyển tiếp:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    // Chỉ bổ sung metadata; không log nhiều lần cùng một lỗi.
    observeFailure(ctx.channel().id().asShortText(), cause);
    ctx.fireExceptionCaught(cause);
}
```

Đoạn trích này giả định `observeFailure(...)` là phương thức quan sát do ứng dụng định nghĩa. Nếu không có handler nào xử lý có chủ đích, ngoại lệ có thể tới tail và bị framework ghi nhận như một event không được xử lý, tùy implementation/logging. **Không nên dựa vào tail như chính sách lỗi cuối cùng của ứng dụng.**

### 2.1. `ctx.fireExceptionCaught` khác với `pipeline.fireExceptionCaught`

| API | Điểm bắt đầu lan truyền | Dùng khi nào? |
| --- | --- | --- |
| `ctx.fireExceptionCaught(cause)` | Từ **context sau handler hiện tại** | Handler đã quan sát lỗi và muốn chuyển tiếp cho handler phía sau |
| `ctx.pipeline().fireExceptionCaught(cause)` | Từ **đầu pipeline** | Một thành phần bên ngoài cần đưa sự kiện lỗi vào pipeline từ head |
| `ctx.close()` | Bắt đầu đóng Channel bất đồng bộ | Chính sách quyết định không tiếp tục kết nối |
| `ctx.writeAndFlush(message)` | Tạo thao tác ghi outbound | Trả thông điệp lỗi theo giao thức khi việc ghi vẫn hợp lệ |
| `future.addListener(...)` | Theo dõi completion của thao tác I/O | Quyết định phản ứng khi write/connect/close thất bại |

**Đừng dùng `pipeline.fireExceptionCaught(cause)` để “forward” từ giữa pipeline.** Nếu lỗi được phát lại từ head, các handler trước đó có thể nhận lỗi lần nữa; trường hợp code tự phát lại theo chu trình có thể dẫn đến lặp không mong muốn. Trong một handler, dùng `ctx.fireExceptionCaught(cause)` để tiếp tục **sau context hiện tại**.

Với `ChannelInboundHandlerAdapter`, phương thức mặc định `exceptionCaught` chuyển tiếp ngoại lệ. Khi bạn override nó để ghi log, đừng quên forward **nếu handler chưa chịu trách nhiệm xử lý cuối cùng**. Ngược lại, nếu đã quyết định trả một lỗi hợp lệ và giữ Channel hoặc đóng Channel, bạn có thể **tiêu thụ event có chủ ý**, tránh phát cùng lỗi nhiều lần.

### 2.2. Ngoại lệ và dữ liệu là hai luồng xử lý khác nhau

`exceptionCaught` không tương đương `channelRead`: một `Throwable` không phải là message của giao thức. Tương tự, `ctx.fireExceptionCaught(cause)` không gửi stack trace cho client. Nếu muốn peer nhận thông báo lỗi, ứng dụng phải **mã hóa một response hợp lệ** bằng pipeline outbound:

```java
ctx.writeAndFlush("ERR invalid command\n");
```

Lệnh trên chỉ phù hợp khi pipeline có encoder xử lý `String`, giao thức là line-based text và Channel còn ở trạng thái cho phép phản hồi. Ở giao thức binary, phải tạo response binary đúng framing. **Không bao giờ gửi nguyên `cause.toString()` hoặc stack trace ra mạng** khi chưa có chính sách bảo vệ thông tin.

## 3. Những nguồn lỗi thường gặp

| Nguồn | Ví dụ | Đường quan sát thường gặp |
| --- | --- | --- |
| **Framing/decoder** | Frame vượt giới hạn, header độ dài sai, dữ liệu UTF-8 không hợp lệ theo policy | `DecoderException`, `TooLongFrameException` hoặc ngoại lệ decoder được chuyển qua pipeline |
| **Business handler** | Lệnh không hỗ trợ, parse nội dung một frame, bất biến nghiệp vụ không thỏa | Xử lý ngay trong `channelRead` hoặc chuyển lỗi tới `exceptionCaught` theo thiết kế |
| **Transport/I/O** | Connection reset, socket lỗi, thao tác I/O thất bại | `exceptionCaught`, `channelInactive` và/hoặc Future của thao tác |
| **Outbound** | `writeAndFlush` thất bại, Channel đóng trong lúc ghi | `ChannelFuture.addListener(...)`; một số lỗi cũng có thể xuất hiện qua pipeline |
| **TLS** | Handshake thất bại, dữ liệu bảo mật lỗi, peer đóng sai quy trình TLS | `SslHandshakeCompletionEvent`, Future và/hoặc ngoại lệ trong pipeline |
| **Timeout/idle** | Không đọc trong khoảng thời gian đã cấu hình | `IdleStateEvent` hoặc ngoại lệ timeout từ handler tương ứng |
| **Thread/executor** | Pool nghiệp vụ đầy, task bị từ chối, callback ngoài Netty lỗi | `RejectedExecutionException` hoặc completion của executor/`CompletableFuture` |
| **Lập trình/bộ nhớ** | `NullPointerException`, dùng `ByteBuf` sau release, race trên state | Ngoại lệ tại handler, lỗi async hoặc process failure tùy vị trí |

**Không mặc định mọi lỗi đều gọi `exceptionCaught`.** Một Future hoàn tất thất bại có thể chỉ được báo tại listener; `IdleStateHandler` thường phát user event chứ không nhất thiết ném exception; một `CompletableFuture` ở thread ngoài EventLoop có thể chứa lỗi mà không tự thông báo cho pipeline.

## 4. Tiêu chí quyết định: giữ hay đóng kết nối?

Quyết định đúng không chỉ dựa vào tên exception. Cùng một `IllegalArgumentException` có thể là input sai đã được cô lập trong một frame, hoặc dấu hiệu bug làm trạng thái phiên không đáng tin cậy. Chính sách phải xét **nguồn lỗi và trạng thái giao thức**.

```mermaid
flowchart TD
    A["Nhận lỗi"] --> B{"Channel còn có thể phục vụ<br/>và lỗi đã được cô lập?"}
    B -->|Không| CLOSE["Đóng Channel, dọn tài nguyên"]
    B -->|Có| C{"Frame boundary và decoder state<br/>còn nhất quán?"}
    C -->|Không| CLOSE
    C -->|Có| D{"Phiên nghiệp vụ còn hợp lệ,<br/>đã xác thực đúng?"}
    D -->|Không| CLOSE
    D -->|Có| E{"Có response lỗi hợp lệ<br/>và tải đã được giới hạn?"}
    E -->|Không| CLOSE
    E -->|Có| KEEP["Trả lỗi có kiểm soát,<br/>giữ Channel và tiếp tục"]
```

Để **giữ Channel**, hãy trả lời “có” cho các câu hỏi:

1. **Biết chính xác request nào lỗi?** Decoder vẫn xác định được ranh giới của request tiếp theo, không lẫn byte từ request lỗi sang request mới.
2. **State còn nhất quán?** Một thao tác cập nhật dở dang không làm phá session state hoặc thứ tự message.
3. **Lỗi được cô lập?** Không phải reset socket, TLS handshake thất bại, lỗi bảo mật nghiêm trọng hoặc vi phạm giới hạn tài nguyên.
4. **Có thể trả error frame đúng giao thức?** Client có cơ chế hiểu và tiếp tục sau lỗi, thay vì giao thức yêu cầu ngắt phiên.
5. **Có kiểm soát tần suất và tài nguyên?** Không giữ kết nối cho client gửi vô hạn lỗi, không xếp hàng response vô hạn.
6. **Dọn đúng ownership?** Message/`ByteBuf` liên quan request lỗi được giải phóng hoặc chuyển quyền sở hữu rõ ràng.

Nếu thiếu bằng chứng, **đóng là lựa chọn an toàn hơn**. “Thử đọc tiếp” trên decoder mất đồng bộ có thể khiến các byte sau lỗi bị hiểu sai thành request mới và dẫn đến response sai hoặc lỗi bảo mật.

### 4.1. Ma trận chính sách gợi ý

| Tình huống | Giữ hay đóng? | Điều kiện và hành động |
| --- | --- | --- |
| Lệnh không được hỗ trợ, đã đọc **đủ một frame** | **Có thể giữ** | Trả `ERR unknown command` đúng framing; giới hạn số lỗi |
| Một field nghiệp vụ sai nhưng frame đầy đủ | **Có thể giữ** | Không làm thay đổi state, trả lỗi có mã ổn định |
| Business rule từ chối request độc lập | **Có thể giữ** | Rollback/không commit partial state, response rõ ràng |
| Frame vượt giới hạn hoặc header độ dài không đáng tin | **Nên đóng** | Decoder có thể cần discard hoặc đã mất đồng bộ; dừng nguồn gây áp lực |
| Payload bị cắt cụt giữa frame khi EOF | **Thường đóng** | Không xử lý như request hợp lệ; dọn state/buffer |
| `IOException` cho kết nối bị reset | **Đóng/dọn** | Socket không còn đáng tin để phục vụ tiếp |
| TLS handshake thất bại | **Đóng** | Không cho xử lý dữ liệu bảo mật khi kênh chưa thiết lập |
| Lỗi xác thực nghiêm trọng, vi phạm giao thức bảo mật | **Thường đóng** | Tuân theo chính sách xác thực/giao thức, tránh lộ chi tiết |
| Read idle nhưng giao thức cho phép client im lặng | **Tùy policy** | `IdleStateEvent` có thể gửi heartbeat thay vì đóng |
| Deadline request vượt ngưỡng nhưng kết nối vẫn hợp lệ | **Tùy protocol** | Hủy request, trả timeout có kiểm soát nếu vẫn đồng bộ frame |
| Downstream service quá tải | **Tùy quota/backpressure** | Trả `BUSY`, tạm dừng đọc hoặc đóng có kiểm soát |
| `IllegalReferenceCountException` do handler sai ownership | **Đóng phiên + sửa bug** | Không che lỗi lập trình bằng tiếp tục phục vụ |
| Vi phạm bất biến session, state không xác định | **Đóng** | Ghi log/metric, dọn mọi request còn chờ |

Đây là **gợi ý thiết kế**, không phải bảng ánh xạ exception → hành động cứng cho tất cả phiên bản Netty và giao thức. Ví dụ `TooLongFrameException` với một decoder có thể đã có chiến lược discard đến ranh giới frame và về mặt kỹ thuật đồng bộ lại được; nhưng với nguồn không đáng tin, **đóng sau vi phạm kích thước** thường đơn giản và giảm rủi ro hơn. Chỉ giữ nếu có thiết kế giao thức, decoder và test chứng minh an toàn.

### 4.2. Lỗi dữ liệu dự kiến không nhất thiết phải ném exception

Nếu một request sai là **trường hợp nghiệp vụ bình thường**, nên xử lý nó như kết quả hợp lệ của protocol:

```java
if (!isSupported(command)) {
    ctx.writeAndFlush("ERR unsupported command\n");
    return;
}
```

Cách này giúp tránh dùng exception như control flow cho mọi request lỗi và giảm lượng stack trace. `exceptionCaught` thích hợp hơn làm **hàng rào lỗi** khi một thành phần thực sự phát sinh ngoại lệ hoặc khi muốn thống nhất chính sách xử lý tình huống bất thường.

Ở ví dụ sau, ta chủ động chuyển một lỗi lệnh thành exception event **để minh họa cơ chế chính sách tại handler cuối**; không khuyến nghị mọi lỗi validation đều phải làm như vậy trong production.

## 5. Tổ chức pipeline: business handler và error-policy handler

Một pipeline TCP line protocol có thể gồm:

```text
Inbound:
HEAD
  │
  ▼
LineBasedFrameDecoder(maxLength=4096)
  │
  ▼
StringDecoder(UTF-8)
  │
  ▼
CommandHandler (PING / ECHO / lỗi cú pháp)
  │
  ▼
ErrorPolicyHandler (phân loại/giữ/đóng)
  │
  ▼
TAIL

Outbound:
CommandHandler hoặc ErrorPolicyHandler
  │  ctx.writeAndFlush(String)
  ▼
StringEncoder(UTF-8) — nằm trước hai handler
  │
  ▼
Socket TCP
```

Với mỗi Channel, nên có instance riêng của handler có **mutable state** như bộ đếm số lỗi, cờ đang đóng hoặc danh sách request đang xử lý. Không thêm một handler có state dùng chung vào nhiều pipeline nếu chưa thiết kế thread-safe và đánh dấu đúng `@ChannelHandler.Sharable`.

**Handler lỗi cuối không nên chỉ gọi `cause.printStackTrace()` rồi bỏ mặc Channel.** Nó cần chính sách cụ thể theo loại lỗi, kết quả giao thức, cleanup và giới hạn khả năng tiếp tục.

## 6. Ví dụ đầy đủ: server TCP giữ kết nối khi lệnh sai, đóng khi lỗi nghiêm trọng

Ví dụ Java/Netty 4.x sau mở TCP server trên `127.0.0.1:9096`. Protocol thử nghiệm:

- `PING\n` → `PONG\n`.
- `ECHO <text>\n` → `ECHO <text>\n`.
- Lệnh khác → event `BadCommandException`; `ErrorPolicyHandler` gửi `ERR unknown command\n` và **giữ kết nối**.
- Frame quá dài vượt 4096 byte hoặc lỗi nghiêm trọng khác → **đóng kết nối**.
- Lỗi ghi bất đồng bộ được quan sát bằng listener; khi ghi thất bại thì chuyển đến error policy và đóng.

Mã dùng hai nhóm `NioEventLoopGroup`. Không đặt `sync()`/`await()` trong callback EventLoop; chỉ chờ ở main thread.

```java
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
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class ExceptionPolicyServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup(2);

        try {
            Channel server = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("command", new CommandHandler())
                            .addLast("error-policy", new ErrorPolicyHandler());
                    }
                })
                .bind("127.0.0.1", 9096)
                .sync() // Chỉ đợi trên main thread.
                .channel();

            System.out.println("Listening on 127.0.0.1:9096");
            server.closeFuture().sync();
        } finally {
            workers.shutdownGracefully().sync();
            boss.shutdownGracefully().sync();
        }
    }

    // Dùng để phân biệt lỗi lệnh có thể phục hồi.
    static final class BadCommandException extends RuntimeException {
        private static final long serialVersionUID = 1L;
        BadCommandException() {
            super("Unsupported command");
        }
    }

    // Handler được tạo mới cho mỗi child TCP Channel.
    static final class CommandHandler
            extends SimpleChannelInboundHandler<String> {

        @Override
        protected void channelRead0(
                ChannelHandlerContext ctx, String command) {
            if ("PING".equals(command)) {
                send(ctx, "PONG\n");
            } else if (command.startsWith("ECHO ")) {
                send(ctx, "ECHO " + command.substring(5) + "\n");
            } else {
                // Chỉ để minh họa propagation qua exceptionCaught.
                // Với lỗi validation thông thường, có thể trả ERR trực tiếp.
                ctx.fireExceptionCaught(new BadCommandException());
            }
        }

        private static void send(
                ChannelHandlerContext ctx, String response) {
            ctx.writeAndFlush(response).addListener(future -> {
                if (!future.isSuccess()) {
                    // Lỗi write Future không nhất thiết tự đi tới
                    // ErrorPolicyHandler: chuyển tiếp có chủ đích.
                    ctx.fireExceptionCaught(future.cause());
                }
            });
        }
    }

    static final class ErrorPolicyHandler
            extends ChannelInboundHandlerAdapter {
        private boolean closing;

        @Override
        public void exceptionCaught(
                ChannelHandlerContext ctx, Throwable cause) {
            if (cause instanceof BadCommandException
                    && !closing && ctx.channel().isActive()) {
                // Frame đã đầy đủ, không làm mất đồng bộ TCP stream.
                // Không gửi chi tiết exception nội bộ cho peer.
                ctx.writeAndFlush("ERR unknown command\n")
                    .addListener(future -> {
                        if (!future.isSuccess()) {
                            closing = true;
                            ctx.close();
                        }
                    });
                return; // Tiêu thụ exception có chủ đích.
            }

            // Decode error, transport error, lỗi lập trình,
            // write failure hoặc trạng thái không thể tin cậy.
            if (!closing) {
                closing = true;

                String category;
                if (hasCause(cause, TooLongFrameException.class)) {
                    category = "frame-too-long";
                } else if (hasCause(cause, DecoderException.class)) {
                    category = "decode-failure";
                } else {
                    category = "unexpected-or-io-failure";
                }

                // Metadata tối thiểu; không log request payload/secret.
                System.err.printf(
                    "Closing channel=%s category=%s type=%s%n",
                    ctx.channel().id().asShortText(),
                    category, cause.getClass().getSimpleName());

                ctx.close(); // Bất đồng bộ, không chờ bằng sync().
            }
        }

        private static boolean hasCause(
                Throwable error, Class<? extends Throwable> target) {
            Throwable cursor = error;
            int depth = 0;
            while (cursor != null && depth++ < 8) {
                if (target.isInstance(cursor)) {
                    return true;
                }
                cursor = cursor.getCause();
            }
            return false;
        }
    }
}
```

### 6.1. Vì sao đoạn code này xử lý đúng hai nhánh?

- `LineBasedFrameDecoder(4096)` xác định frame theo newline và áp giới hạn cho một frame. Nếu có frame quá dài, decoder có thể phát ngoại lệ theo cơ chế Netty. Error policy **đóng kết nối**, không cố “đọc phần còn lại rồi đoán”.
- `CommandHandler` chỉ nhận `String` đã decode, nên thông báo `BadCommandException` của nó tương ứng **một frame hoàn chỉnh**. Lỗi lệnh không làm decoder mất đồng bộ; error policy có thể giữ Channel, trả thông báo thống nhất rồi chờ frame tiếp theo.
- `ctx.fireExceptionCaught(new BadCommandException())` bắt đầu propagation **sau CommandHandler**; `ErrorPolicyHandler` nằm ngay sau đó và có thể xử lý.
- `ErrorPolicyHandler` có state `closing` theo **mỗi Channel**, tránh lặp log và lặp thao tác đóng khi nhiều lỗi tới gần nhau.
- Với lỗi fatal, ứng dụng không gửi stack trace hoặc thông báo dài ra mạng. Tùy giao thức, có thể gửi một mã lỗi ngắn rồi đóng **sau khi write future hoàn tất**, nhưng với trạng thái socket/decoder không đáng tin cậy, đóng ngay là lựa chọn an toàn.
- Listener của `writeAndFlush` xử lý failure của outbound Future. Không giả định write failure sẽ luôn đến `exceptionCaught` của handler mong muốn nếu không kiểm tra cách Netty truyền lỗi trong pipeline cụ thể.
- Handler có khả năng xử lý recoverable **tiêu thụ event** bằng `return`, còn các lỗi fatal được xử lý bằng đóng Channel. Với pipeline phức tạp có thể bổ sung metrics/logging/cleanup tại một điểm sở hữu rõ ràng.

### 6.2. Cách chạy và thử hai nhánh

Sau khi khai báo dependency Netty tương ứng cho project và chạy server, dùng TCP text client như `nc` nếu có:

```bash
nc 127.0.0.1 9096
PING
UNKNOWN
ECHO xin chao
PING
```

Kết quả kỳ vọng:

```text
PONG
ERR unknown command
ECHO xin chao
PONG
```

Sau `UNKNOWN`, kết nối vẫn còn sử dụng được vì frame hợp lệ và chỉ **lệnh** không được hỗ trợ. Hãy tiếp tục gửi `PING` trên **cùng kết nối** để kiểm tra thật sự được giữ, không phải client đã tự kết nối lại.

Để thử lỗi fatal, gửi một dòng vượt 4096 byte rồi newline trên môi trường thử nghiệm. Decoder có thể phát `TooLongFrameException`; error policy đóng Channel. Kết quả chính xác và thời điểm thông báo phụ thuộc tình trạng socket/codec và client. **Không** suy luận rằng lúc đóng lúc nào cũng trả một dòng `ERR`: chính sách của ví dụ đóng ngay ở nhánh fatal.

**Giới hạn của demo:** Chỉ lắng nghe loopback, chưa có TLS, xác thực, giới hạn tổng số lệnh sai, quota kết nối, read/write timeout, memory budgeting và graceful draining. Việc giữ kết nối sau `UNKNOWN` là lựa chọn được thiết kế cho giao thức đồ chơi, **không phải chính sách nên áp dụng cho mọi input không hợp lệ**.

## 7. Những trường hợp cần đặc biệt cân nhắc đóng kết nối

### 7.1. Decoder mất đồng bộ hoặc frame quá dài

TCP là **dòng byte**; một lỗi ở tầng framing có thể khiến decoder không còn biết byte nào thuộc request hiện tại và byte nào thuộc request tiếp theo. Ví dụ protocol dùng 4 byte chiều dài nhưng header nói `length=2_000_000_000`, trong khi server chỉ cho phép 64 KiB. Không thể an toàn “bỏ qua cho có” nếu không biết bao nhiêu byte còn lại hoặc nguồn gửi đã gửi đủ hay chưa.

Quy trình an toàn thường là:

1. Giới hạn `maxFrameLength` hoặc tổng byte có thể nhận.
2. Khi phát hiện kích thước vượt ngưỡng, không cấp phát buffer theo giá trị do client không tin cậy cung cấp.
3. Đánh dấu kết nối vi phạm policy, ghi metrics và đóng, hoặc nếu giao thức thực sự cho phép resynchronization thì chỉ tiếp tục khi có thuật toán và test chứng minh.
4. Giải phóng mọi fragment, buffer hoặc task ứng dụng còn giữ.

Với `LineBasedFrameDecoder`, có thể có chiến lược discard nội bộ cho dòng quá dài. Nhưng server không buộc phải tiếp tục sau lỗi: **đóng** còn tránh client lặp gửi những dòng khổng lồ để tiêu tốn CPU và băng thông.

### 7.2. TLS handshake và lỗi bảo mật

`SslHandler` quản lý TLS cho từng Channel. Handshake failure thường được thông báo bằng `SslHandshakeCompletionEvent`, và có thể kèm ngoại lệ TLS ở pipeline hoặc failure của handshake Future. **Một Channel TCP active không có nghĩa TLS đã hoàn tất.**

```java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) throws Exception {
    if (evt instanceof SslHandshakeCompletionEvent) {
        SslHandshakeCompletionEvent tls =
            (SslHandshakeCompletionEvent) evt;
        if (!tls.isSuccess()) {
            // Không chấp nhận request như kết nối TLS an toàn.
            ctx.close();
        }
    }
    ctx.fireUserEventTriggered(evt);
}
```

Tùy yêu cầu bảo mật, hãy đóng kết nối khi certificate/trust/hostname/handshake không hợp lệ; không tự động chuyển sang plaintext. Cần phân biệt lỗi transport security với lỗi authentication/authorization cấp ứng dụng, vốn có chính sách riêng.

**Không trả mô tả lỗi TLS chi tiết cho client.** Log/tracing phía server phải có giới hạn và lọc dữ liệu nhạy cảm.

### 7.3. Lỗi I/O và remote reset

`IOException` có thể do peer reset, socket bị đóng hoặc vấn đề network. Khi transport không còn hoạt động, **đóng/dọn kết nối** là phản ứng hợp lý. Ngay cả khi `channel.isActive()` chưa đổi tại lúc callback, không được xem nó là bằng chứng rằng tiếp tục ghi chắc chắn thành công.

Thường nên tránh in full stack trace hàng nghìn lần khi nhiều client chủ động disconnect; phân loại và giới hạn log nhưng **không bỏ qua metric lỗi thật**. Quyết định có retry hay không thuộc **kết nối mới/operation mới**, không phải “đọc tiếp” trên socket cũ không đáng tin cậy.

### 7.4. Timeout/idle và lỗi nghiệp vụ

`IdleStateHandler` thường phát `IdleStateEvent` qua `userEventTriggered`:

```java
@Override
public void userEventTriggered(
        ChannelHandlerContext ctx, Object evt) throws Exception {
    if (evt instanceof IdleStateEvent
            && ((IdleStateEvent) evt).state()
                 == IdleState.READER_IDLE) {
        // Đây là chính sách của ứng dụng; có thể heartbeat, đóng,
        // hoặc cảnh báo, không phải tự thân một DecoderException.
        ctx.close();
    }
    ctx.fireUserEventTriggered(evt);
}
```

Ngược lại, `ReadTimeoutHandler`/`WriteTimeoutHandler` có thể phát ngoại lệ timeout, nên phải hiểu **handler nào đang được dùng**. “Không có byte đọc trong 30 giây” khác với “một request đã vượt deadline tổng 5 giây”, bởi client có thể gửi từng byte để né reader-idle timeout.

Một lỗi request deadline có thể **không** đòi đóng toàn bộ kết nối nếu giao thức hỗ trợ multiplexing/hủy request và giữ trạng thái decoder nhất quán. Nếu một protocol tuần tự không có cách khôi phục trạng thái, đóng có thể an toàn hơn.

## 8. Outbound Future thất bại không được bỏ qua

Gọi `ctx.writeAndFlush(response)` trả về `ChannelFuture`, không đồng nghĩa việc ghi đã hoàn tất ngay. Một mẫu tốt là thêm listener:

```java
ctx.writeAndFlush(response).addListener(future -> {
    if (!future.isSuccess()) {
        Throwable writeFailure = future.cause();
        // Với response quan trọng, không âm thầm nuốt lỗi.
        ctx.fireExceptionCaught(writeFailure);
    }
});
```

Đoạn code giả định `response` đúng kiểu mà outbound pipeline chấp nhận. Listener được thông báo trong bối cảnh của Netty Future; với callback từ thư viện ngoài, phải kiểm tra executor thực tế trước khi đụng state của Channel.

Một lựa chọn gọn khi **luôn đóng nếu ghi thất bại**:

```java
ctx.writeAndFlush(response)
   .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
```

Khác với việc chuyển ngoại lệ vào error handler, `CLOSE_ON_FAILURE` thực hiện hành vi đóng khi Future thất bại. Chọn **một chính sách có chủ đích** để tránh vừa xử lý recovery, vừa đóng bởi listener khác trong cùng đường lỗi.

### 8.1. Khi muốn gửi thông báo lỗi rồi đóng

Nếu protocol cho phép và Channel còn có thể gửi dữ liệu, có thể trả error frame cuối rồi đóng:

```java
ctx.writeAndFlush("ERR fatal\n")
   .addListener(ChannelFutureListener.CLOSE);
```

`ChannelFutureListener.CLOSE` yêu cầu đóng Channel sau khi Future hoàn tất, dù thành công hay thất bại. Cách này hữu ích khi việc thông báo cho peer vẫn có giá trị. Nhưng khi transport đã reset, TLS handshake thất bại hoặc dữ liệu bị sai nghiêm trọng, đừng cố gửi error frame bằng một decoder/encoder không còn ở trạng thái đáng tin cậy.

**Không chặn EventLoop bằng `future.sync()`/`await()`.** Nó có thể tạo deadlock hoặc kích hoạt cơ chế phát hiện blocking của Netty. Dùng listener và state machine thay vì chờ đồng bộ.

### 8.2. Peer đã nhận và xử lý response chưa?

Future ghi thành công báo kết quả ở tầng Netty I/O, **không phải ACK của ứng dụng bên kia**. Nếu cần chắc chắn client đã nhận và chấp nhận một kết quả quan trọng, thiết kế acknowledgment theo giao thức, idempotency và cơ chế retry có kiểm soát.

## 9. Ngoại lệ ở executor ngoài EventLoop

Trong thực tế, handler có thể chuyển nghiệp vụ chậm sang executor có giới hạn để không chặn worker EventLoop:

```text
TCP bytes
   ↓
Frame/decoder (EventLoop)
   ↓
Business request (EventLoop, ngắn)
   ↓
Bounded executor
   ↓
Kết quả hoặc Throwable ở thread nghiệp vụ
   ↓
Đưa về executor sở hữu Channel/session state
   ↓
Trả response hoặc quyết định close
```

Ngoại lệ ném trong một task `CompletableFuture`/pool **không tự động gọi** `exceptionCaught` của một Channel bất kỳ. Ứng dụng cần nối completion về đúng Channel/context và xử lý lỗi có chủ đích:

```java
// Mẫu trích: giả định businessPool là bounded Executor,
// request là dữ liệu bất biến và service là API blocking.
try {
    CompletableFuture
        .supplyAsync(() -> service.handle(request), businessPool)
        .whenComplete((result, error) -> {
            // Completion có thể chạy trên thread của pool.
            ctx.executor().execute(() -> {
                if (!ctx.channel().isActive()) {
                    // Không viết response lên kết nối đã đóng.
                    // Nếu result giữ ByteBuf, phải release tại đây.
                    return;
                }

                if (error != null) {
                    ctx.fireExceptionCaught(error);
                } else {
                    ctx.writeAndFlush(encode(result));
                }
            });
        });
} catch (RejectedExecutionException rejected) {
    // Áp dụng quota/backpressure; có thể trả BUSY hoặc đóng.
}
```

Đây là **mẫu thiết kế chưa đầy đủ để chạy độc lập**. Cần xử lý timeout, cancellation, xử lý exception bao bọc bởi `CompletionException`, thứ tự response giữa nhiều request đồng thời, `RejectedExecutionException` khi EventLoop đang dừng và ownership dữ liệu. Nếu handler chạy trên `DefaultEventExecutorGroup` riêng thì `ctx.executor()` có thể khác `channel.eventLoop()`; chọn executor sở hữu state nhất quán.

**Đừng biến mọi exception async thành lệnh đóng ngay.** Một request có thể bị từ chối bởi downstream trong khi Channel còn khỏe, frame và state nguyên vẹn. Tuy nhiên, nếu lỗi làm cho transaction hoặc thứ tự kết quả không thể phục hồi, đóng có thể cần thiết. Quyết định vẫn dựa trên điều kiện ở phần 4.

## 10. ByteBuf, reference counting và dọn dẹp khi có ngoại lệ

Việc đóng Channel **không tự dọn mọi `ByteBuf` mà ứng dụng giữ ngoài pipeline**. Một handler có thể đã gọi `retain()` để dùng buffer sau callback; khi lỗi, buffer đó vẫn cần được `release()` tương ứng.

### 10.1. SimpleChannelInboundHandler và auto-release

`SimpleChannelInboundHandler<ByteBuf>` mặc định giải phóng inbound reference sau `channelRead0` với thông điệp mà nó nhận đúng kiểu, kể cả khi logic trong callback gặp exception theo vòng đời xử lý thông thường.

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {
    int type = input.readUnsignedByte();
    if (type != 1) {
        throw new IllegalArgumentException("Unsupported type");
    }

    // Không release input thủ công nếu handler sở hữu auto-release.
}
```

Đoạn minh họa cần đảm bảo còn ít nhất một byte trước `readUnsignedByte()`; production phải validate frame size. Nếu trước khi ném lỗi đã giữ thêm reference hoặc tạo output buffer, những reference bổ sung ấy **không tự được giải phóng** chỉ nhờ auto-release của inbound gốc.

### 10.2. Khi tự sở hữu ByteBuf: finally để release

```java
ByteBuf retained = input.retainedDuplicate();

try {
    processRetained(retained);
} finally {
    retained.release();
}
```

Đoạn này giả định `processRetained(...)` chỉ **mượn** buffer, không chuyển ownership sang thành phần khác và không tự release. `retainedDuplicate()` giữ thêm reference trên cùng vùng nhớ, **không copy dữ liệu**, nên không được truy cập đồng thời tùy ý ở nhiều thread.

Nếu xử lý bất đồng bộ, try/finally phải nằm trong **task thật sự sử dụng retained buffer**, đồng thời có đường release khi task bị từ chối hoặc bị hủy trước khi chạy. Nếu chuyển `ByteBuf` vào outbound pipeline, phải xác định thời điểm chuyển ownership và không release buffer hai lần.

### 10.3. Những nhánh cleanup thường bị quên

| Tình huống | Tài nguyên có nguy cơ bị giữ | Hành động cần thiết |
| --- | --- | --- |
| Handler ném exception khi đang decode | Fragment `ByteBuf`, state aggregation | Decoder/handler cleanup theo ownership |
| Request lỗi sau khi `retain()` | Reference giữ thêm | `release()` ở đường lỗi |
| Future write thất bại | Request context, timer, pending response | Listener hoàn tất policy và dọn state |
| Channel inactive trong lúc business đang chạy | Task, result, buffer, reservation | Hủy/bỏ kết quả muộn, giảm inflight, release |
| Timer retry còn sống khi Channel đóng | Closure và Channel reference | `ScheduledFuture.cancel(false)` |
| Pool executor từ chối task | Payload mới tạo để gửi vào task | Release ngay nếu ownership chưa chuyển |
| Đóng vì quá tải | Queue outbound/inflight | Chặn thêm producer, hoàn tất cleanup có giới hạn |

Không dùng exception như cách “nhảy qua cleanup”. Quy tắc quan trọng là **đúng một owner cho mỗi reference** hoặc một hợp đồng chuyển quyền rõ ràng, và mọi đường success/error/cancel đều kết thúc được ownership.

## 11. Giữ kết nối không có nghĩa chấp nhận lỗi vô hạn

Ngay cả khi decoder có thể phục hồi, một client liên tục gửi lệnh sai có thể gây tốn CPU, log, băng thông và memory. Vì vậy cần bổ sung **error budget** theo phiên:

- Đếm số lần validation error trong một khoảng thời gian hoặc trong toàn bộ session.
- Trả lỗi ngắn, không phản chiếu input không đáng tin cậy hoặc stack trace.
- Giới hạn tốc độ lỗi; sau ngưỡng có thể đóng Channel hoặc áp chính sách rate limit.
- Không biến lỗi user dự kiến thành stack trace WARN/ERROR cho từng request trong môi trường tải lớn.
- Với request đúng nhưng downstream quá tải, cân nhắc **load shedding** hoặc tạm ngừng đọc `autoRead` có điều phối, thay vì xếp hàng vô hạn.

Ví dụ logic policy cấp session:

```java
// Mẫu rút gọn, giả định mọi cập nhật count chạy trên một executor
// và handler được tạo riêng cho mỗi Channel.
private int badCommands;

private void handleBadCommand(ChannelHandlerContext ctx) {
    badCommands++;
    if (badCommands > 3) {
        ctx.writeAndFlush("ERR too many invalid requests\n")
           .addListener(ChannelFutureListener.CLOSE);
    } else {
        ctx.writeAndFlush("ERR invalid request\n");
    }
}
```

Đoạn trên là một phần handler minh họa, không thể đặt trực tiếp ở top level Java. Trong hệ thống thực tế nên có chính sách phù hợp theo số lượng, khoảng thời gian và rủi ro ứng dụng. Với nhiều executor hoặc shared handler, biến đếm cần thread confinement/đồng bộ hóa.

## 12. Đóng kết nối đúng cách và tránh vòng lặp exception

### 12.1. Không viết response vô hạn khi error writer cũng lỗi

Một anti-pattern là:

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    ctx.writeAndFlush("ERR\n")
       .addListener(ChannelFutureListener.FIRE_EXCEPTION_ON_FAILURE);
}
```

Nếu outbound đã hỏng, listener phát thêm exception; error handler lại ghi `ERR` và có thể tạo **vòng lặp ghi thất bại → exception → ghi thất bại**. Vì vậy nhánh fatal phải có cờ `closing` hoặc state machine; nhánh recoverable chỉ trả lỗi khi Channel còn có thể phục vụ và response write failure phải **đóng**, không lặp recovery.

### 12.2. Đóng Channel, không dừng EventLoopGroup của server

`ctx.close()` hoặc `ctx.channel().close()` đóng **một Channel**. Nó không đồng nghĩa `workerGroup.shutdownGracefully()`. Khi một client gửi frame sai, ta thường muốn đóng client đó nhưng **server vẫn chấp nhận các client khác**.

Ngược lại, khi shutdown cả ứng dụng, cần điều phối parent ServerChannel, active child Channels, bounded business executors và boss/worker EventLoopGroup. Không đặt `shutdownGracefully().sync()` vào `exceptionCaught` của một child Channel.

### 12.3. Bẫy `isActive()` và trạng thái chuyển tiếp

`channel.isActive()` là **ảnh chụp** của trạng thái Channel tại một thời điểm. Nó không bảo đảm Future write sẽ thành công, cũng không nói chắc request còn hợp lệ. Nếu response quan trọng, vẫn gắn listener. Nếu connection đóng trước completion của business pool, không viết reply và dọn kết quả.

Đối với TCP half-close, input có thể đã kết thúc mà output còn dùng được nếu `ALLOW_HALF_CLOSURE` bật. Vì thế không gom mọi event `ChannelInputShutdownEvent` thành lỗi fatal: việc giữ hay đóng tùy giao thức ứng dụng, có cần trả response sau FIN hay không và trạng thái decoder có hợp lệ không.

## 13. Kiểm thử handler lỗi bằng EmbeddedChannel

`EmbeddedChannel` cho phép dựng pipeline và kiểm tra chính sách giữ/đóng mà không mở TCP socket. Ta có thể thử hai đường:

1. **Recoverable:** gửi một message `UNKNOWN` đã decode; handler gửi lỗi và Channel vẫn active; tiếp tục gửi `PING` trên cùng Channel.
2. **Fatal:** phát một ngoại lệ I/O vào pipeline; policy đóng Channel.

Mã test đơn giản dùng các inner classes trong ví dụ server phần 6. Khi đặt trong cùng top-level class/test phù hợp, có thể dùng tên như dưới đây:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class ExceptionPolicyEmbeddedTest {
    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new ExceptionPolicyServer.CommandHandler(),
            new ExceptionPolicyServer.ErrorPolicyHandler()
        );

        try {
            // Đây là message đã decode: test trực tiếp business + policy.
            ch.writeInbound("UNKNOWN");
            ch.runPendingTasks();
            expectOutbound(ch, "ERR unknown command\n");

            if (!ch.isActive()) {
                throw new AssertionError("Recoverable error closed Channel");
            }

            ch.writeInbound("PING");
            ch.runPendingTasks();
            expectOutbound(ch, "PONG\n");

            // Fatal event xuất hiện: policy phải đóng Channel.
            ch.pipeline().fireExceptionCaught(
                new IOException("simulated transport failure"));
            ch.runPendingTasks();
            if (ch.isOpen()) {
                throw new AssertionError("Fatal error must close Channel");
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    private static void expectOutbound(
            EmbeddedChannel channel, String expected) {
        ByteBuf outbound = channel.readOutbound();
        if (outbound == null) {
            throw new AssertionError("Missing outbound response");
        }
        try {
            String actual = outbound.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected: " + expected + ", actual: " + actual);
            }
        } finally {
            outbound.release();
        }
    }
}
```

Vì `StringEncoder` biến outbound `String` thành `ByteBuf`, test phải `release()` buffer sau khi đọc, kể cả khi assertion thất bại. `EmbeddedChannel.finishAndReleaseAll()` giải phóng các message còn lại trong Channel; nó không tự giải phóng object đã được test lấy ra và giữ bên ngoài.

**Giới hạn của test này:** Nó kiểm tra logic policy khi exception event đã được phát, **không chứng minh** socket sẽ thật sự trả `IOException` nào, decoder tạo exception theo thứ tự nào hoặc peer nhận được error frame. Những thứ đó cần integration test riêng.

### 13.1. Test decoder và write failure

Các test nên bổ sung:

| Test | Setup | Điều cần assert |
| --- | --- | --- |
| Invalid command giữ kết nối | `EmbeddedChannel` với business + policy | Trả `ERR`, sau đó `PING` vẫn thành công |
| Decoder quá dài | Pipeline có `LineBasedFrameDecoder(maxLength)`, inbound bytes vượt ngưỡng | Policy nhận lỗi/đóng; buffer được giải phóng |
| Handler ném exception | Handler test cố ý throw | Lỗi được forward/đóng theo policy, không bị nuốt |
| Outbound Future thất bại | Fake/outbound handler báo failure hoặc Channel đã đóng | Listener thực thi đường lỗi, không tạo loop ghi `ERR` |
| Lỗi đến hai lần | Phát hai fatal events liên tiếp | Không log/close lặp ngoài ý muốn |
| Buffer retained khi exception | Handler test giữ reference rồi ném lỗi | Không use-after-release/leak/double-release |
| Channel inactive lúc async completion | Hủy/đóng Channel trước kết quả business | Không write reply, tài nguyên kết quả được dọn |
| TLS handshake thất bại | Tạo sự kiện `SslHandshakeCompletionEvent` phù hợp hoặc integration test TLS | Không cấp quyền xử lý request trước khi TLS hoàn tất |

Đối với integration test, khởi động server trên loopback, có thể bind port `0` để OS cấp cổng tự do, gửi input thực qua socket, kiểm tra timeout và đóng đúng cách. Nếu muốn khẳng định policy với frame quá dài thật sự hoạt động, cần test **đường từ bytes → codec → exceptionCaught → close**, không chỉ tự phát ngoại lệ vào pipeline.

## 14. Logging, metrics và xử lý nhiều lỗi cùng lúc

### 14.1. Log có ngữ cảnh, không tràn hoặc rò thông tin

Những trường có thể hữu ích:

- Channel ID, endpoint/transport liên quan khi được phép.
- Error category: `validation`, `frame-too-long`, `tls-handshake`, `io-reset`, `timeout`, `internal-bug`.
- Trạng thái phase: `HANDSHAKE`, `READY`, `DRAINING`, `CLOSING`.
- Tên handler và thao tác đang xử lý, correlation/request ID nếu có.
- Quyết định cuối: `KEEP`, `REPLY_AND_CLOSE` hoặc `CLOSE`; thời gian xử lý và số lỗi trong phiên.

Tránh đưa password, access token, session secret, dữ liệu cá nhân, toàn bộ binary payload, TLS key material hay stack trace chi tiết ra client. Log server cần giới hạn khối lượng, sampling và policy lưu trữ phù hợp. Một kết nối bị reset thường xuyên không nên biến thành hàng chục dòng stack trace từ nhiều handler cho cùng sự kiện.

### 14.2. Metric nên theo dõi

| Metric/điểm đo | Ý nghĩa |
| --- | --- |
| `errors_total{category,action}` | Tần suất lỗi và quyết định giữ/đóng |
| `connections_closed_due_to_error` | Mức độ lỗi nghiêm trọng ảnh hưởng kết nối |
| `decoder_rejections_total` | Lỗi framing/kích thước; phát hiện abusive clients |
| `tls_handshake_failures_total` | Lỗi thiết lập bảo mật |
| `write_failures_total` | Outbound completion thất bại |
| `active_connections` | Quan sát tác động của policy đến capacity |
| `event_loop_lag` | Phát hiện handler lỗi hoặc logging đang chặn EventLoop |
| `pending_outbound_bytes` / trạng thái writability | Phát hiện peer chậm và nguy cơ buffer tăng |
| `error_response_latency` | Độ trễ phản hồi lỗi dự kiến có thể phục hồi |

Giữ cardinality thấp: **không** gắn nguyên chuỗi exception message, request body hay Channel ID vào label metrics, vì mỗi lỗi/Channel có thể tạo một chuỗi label mới dẫn đến bùng nổ bộ nhớ metrics. Channel ID nên có trong log/tracing khi phù hợp hơn.

## 15. Các ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “Có `exceptionCaught` thì Netty tự đóng Channel” | Handler phải quyết định xử lý/forward/close; không có một chính sách ứng dụng mặc định chung |
| “Bất kỳ exception nào cũng phải đóng ngay” | Lỗi request độc lập đã có framing hợp lệ có thể trả lỗi và giữ Channel |
| “Bất kỳ lỗi nào cũng có thể trả `ERR` rồi giữ” | Decode mất đồng bộ, I/O reset, TLS failure hoặc state hỏng thường phải đóng |
| “Một decoder error và một business validation error giống nhau” | Khả năng phục hồi phụ thuộc framing, state và giao thức |
| “Log exception ở tất cả handler giúp chẩn đoán hơn” | Có thể log trùng, tràn log và làm chậm EventLoop |
| “`ctx.fireExceptionCaught` trả stack trace cho client” | Nó chỉ lan truyền một event lỗi trong pipeline |
| “`pipeline.fireExceptionCaught` dùng để forward từ giữa pipeline” | Nó bắt đầu ở head, có thể gây xử lý lặp |
| “`writeAndFlush` thất bại chắc chắn vào `exceptionCaught` của handler cuối” | Phải kiểm tra/quan sát ChannelFuture và đường lỗi cụ thể |
| “Đóng Channel cũng shutdown toàn server” | `ctx.close()` đóng một Channel; EventLoopGroup của server vẫn phục vụ Channel khác |
| “`isActive()` true thì mọi future ghi chắc chắn thành công” | Trạng thái có thể thay đổi; Future vẫn có thể thất bại |
| “Channel đóng thì mọi ByteBuf của ứng dụng được tự dọn” | Reference đã giữ ngoài pipeline phải release theo ownership |
| “Dùng `future.sync()` trong handler để chắc chắn lỗi được xử lý” | Có thể deadlock/chặn EventLoop; dùng listener |
| “Lỗi task bất đồng bộ tự đi vào `exceptionCaught`” | Phải nối completion về đúng context/executor và quyết định policy |
| “Lỗi nhập sai dự kiến luôn phải ném exception” | Nên ưu tiên response validation thông thường cho đường dữ liệu dự kiến |

## 16. Bài tập thực hành

1. **Hai nhánh trên cùng TCP connection.** Chạy `ExceptionPolicyServer`. Gửi `PING`, `UNKNOWN`, `ECHO abc`. Giải thích vì sao sau lệnh sai server vẫn đáp ứng lệnh kế tiếp. Kiểm tra bằng Channel ID, không dựa trên việc client có thể tự reconnect.
2. **Lỗi vượt kích thước frame.** Gửi một dòng dài hơn 4096 byte. Theo dõi callback lỗi, loại exception/chuỗi cause, trạng thái Channel và sự kiện `channelInactive`. Vì sao policy đóng thay vì cố tiếp tục?
3. **Error budget.** Sửa `ErrorPolicyHandler` để đếm lệnh sai: giữ kết nối với ba lỗi đầu, trả `ERR too many` rồi đóng từ lần thứ tư. Bảo đảm không log stack trace đầy đủ cho lỗi dự kiến.
4. **Tránh vòng lặp khi ghi lỗi.** Tạo một outbound handler test cố ý làm failure của việc ghi error response. Chứng minh policy không gọi `writeAndFlush("ERR")` vô hạn.
5. **Decoder state.** Thiết kế giao thức length-prefix; mô phỏng header length quá lớn hoặc body thiếu byte khi EOF. Ghi rõ trường hợp nào decoder có thể resynchronize, khi nào buộc đóng.
6. **Future và deadline.** Gắn listener vào `writeAndFlush`, thực hiện read timeout và total request deadline. So sánh việc handler nhận `IdleStateEvent` với `ReadTimeoutException`.
7. **Tác vụ blocking.** Chuyển một thao tác DB mô phỏng sang bounded executor. Khi completion thất bại, đưa lỗi về đúng handler context mà không chặn EventLoop và không giữ buffer đã release.
8. **ByteBuf ownership.** Viết handler nhận `ByteBuf`, có nhánh throw sau khi `retain()` và nhánh reject task. Vẽ ai sở hữu reference ở mỗi bước; dùng `EmbeddedChannel` để kiểm tra không leak/double-release.
9. **TLS failure.** Tạo môi trường thử nghiệm TLS có certificate không được tin cậy. Xác minh server/client không tiếp tục xử lý giao thức được bảo vệ sau handshake failure; tránh log bí mật.
10. **Observability.** Thêm metrics `errors_total` phân loại recoverable/fatal; đo event-loop lag khi phát nhiều request không hợp lệ. Điều chỉnh logging để không nghẽn EventLoop.

### Câu hỏi tự kiểm tra

1. `exceptionCaught` khác `channelRead` và `userEventTriggered` thế nào?
2. Gọi `ctx.fireExceptionCaught(cause)` sẽ chuyển lỗi tới đâu trong pipeline?
3. Vì sao không nên dùng `pipeline.fireExceptionCaught(cause)` để forward từ giữa pipeline?
4. Một unknown command trong frame hợp lệ có thể giữ Channel không? Cần điều kiện nào?
5. Vì sao frame quá dài hoặc decoder mất đồng bộ thường dẫn đến đóng kết nối?
6. `channel.isActive()` có bảo đảm thao tác write sẽ thành công không?
7. Làm sao phát hiện lỗi từ `writeAndFlush` một cách bất đồng bộ?
8. Một `CompletableFuture` thất bại trên business pool có tự gọi `exceptionCaught` không?
9. Khi Channel bị đóng do exception, `ByteBuf` mà ứng dụng đã `retain()` có tự được giải phóng không?
10. Có nên log request payload và stack trace ra client khi có lỗi không?
11. Lỗi TLS handshake và lỗi validation của một command khác nhau ở điểm nào?
12. Vì sao một handler lỗi cần tránh tự gửi error response vô hạn khi socket đã hỏng?
13. Dùng `EmbeddedChannel` có kiểm chứng được socket reset trên OS thật không?
14. Giữ Channel sau lỗi có những giới hạn nào để tránh bị lạm dụng?

**Kết luận:** `exceptionCaught` là **điểm đưa ra và phối hợp quyết định xử lý ngoại lệ trong ChannelPipeline**, nhưng không thay thế việc theo dõi Future, user event và completion ở executor ngoài Netty. Lỗi đã được cô lập trong một frame hợp lệ có thể cho phép trả response lỗi rồi **giữ kết nối**; lỗi làm mất đồng bộ decoder, hỏng trạng thái bảo mật/kết nối, hoặc vi phạm tài nguyên thường cần **đóng Channel**. Luôn xử lý bất đồng bộ, giới hạn tải, cleanup `ByteBuf` và quan sát được quyết định cuối cùng.

## Tài liệu tham khảo

- [Netty 4.x — User Guide](https://netty.io/wiki/user-guide-for-4.x.html)
- [Netty 4.1 API — ChannelHandler](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html)
- [Netty 4.1 API — ChannelHandlerContext](https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html)
- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html)
- [Netty 4.1 API — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html)
- [Netty 4.1 API — ChannelFutureListener](https://netty.io/4.1/api/io/netty/channel/ChannelFutureListener.html)
- [Netty 4.1 API — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html)
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty — Reference Counted Objects](https://netty.io/wiki/reference-counted-objects.html)
