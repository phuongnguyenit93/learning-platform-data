# LineBasedFrameDecoder và giao thức theo dòng

## 1. TCP không gửi từng dòng như một message hoàn chỉnh

Một TCP client gửi lần lượt ba lệnh:

```text
PING\r\n
ECHO hello\r\n
QUIT\r\n
```

Ở phía server, Netty có thể nhận dữ liệu theo bất kỳ cách chia nào. Một lần đọc có thể chỉ chứa `PI`, lần sau chứa `NG\r`, lần tiếp theo mới có `\nECHO hello\r\nQUIT\r\n`. Hoặc cả ba dòng có thể đến trong cùng một lần đọc.

Nếu handler coi mỗi `channelRead()` là một dòng, chương trình sẽ có lúc xử lý thiếu lệnh, có lúc gộp nhiều lệnh thành một. Đây là lỗi framing: TCP cung cấp **byte stream có thứ tự**, không bảo toàn ranh giới của lời gọi `write()` ở phía gửi.

`LineBasedFrameDecoder` giải quyết một dạng framing phổ biến: mỗi message kết thúc bằng ký tự LF (`\n`), có thể có CR trước LF (`\r\n`). Decoder tích lũy các byte chưa đủ dòng, phát từng frame khi tìm thấy delimiter và kiểm soát độ dài tối đa.

Bài **“LineBasedFrameDecoder và giao thức theo dòng”** thuộc chương **Codec và định khung** của mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`. Nội dung gắn với mục tiêu xây dựng client/server bất đồng bộ bằng Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec, TCP/UDP, quản lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

**Nguyên tắc:** hãy tách ranh giới message khỏi ranh giới TCP read. Framing decoder nhận byte stream; handler nghiệp vụ chỉ xử lý frame đã hoàn chỉnh.

## 2. Giao thức theo dòng hoạt động như thế nào?

Một giao thức theo dòng định nghĩa delimiter đánh dấu kết thúc mỗi message. Với `LineBasedFrameDecoder`, delimiter là LF hoặc CRLF.

```text
Byte stream nhận được:
  P I N G \r \n E C H O   h e l l o \n Q U I T \r \n

Các frame logic:
  [P I N G] [E C H O   h e l l o] [Q U I T]

Delimiter:
  [\r\n]    [\n]                 [\r\n]
```

Decoder tìm LF. Nếu byte ngay trước LF là CR, cặp CRLF được xem là delimiter của dòng. Tùy cấu hình, delimiter được loại bỏ khỏi frame hoặc giữ lại.

### 2.1. Một read có thể tạo nhiều frame

```mermaid
flowchart LR
    A["Một TCP read<br/>PING\\nECHO hi\\nQUIT\\n"]
    B["LineBasedFrameDecoder"]
    C["Frame 1<br/>PING"]
    D["Frame 2<br/>ECHO hi"]
    E["Frame 3<br/>QUIT"]
    A --> B
    B --> C
    B --> D
    B --> E
```

Decoder có thể phát inbound nhiều lần trong cùng quá trình decode. Business handler nhận từng frame riêng theo thứ tự.

### 2.2. Một frame có thể trải qua nhiều read

```mermaid
flowchart TB
    A["TCP read #1: PI"]
    B["TCP read #2: NG\\r"]
    C["TCP read #3: \\n"]
    D["ByteToMessageDecoder cumulation"]
    E["Frame hoàn chỉnh: PING"]
    A --> D
    B --> D
    C --> D
    D --> E
```

Khi chưa thấy LF, `LineBasedFrameDecoder` chưa phát frame. Byte chưa đủ được giữ trong cumulation do `ByteToMessageDecoder` quản lý. Khi delimiter tới, decoder phát phần dữ liệu của dòng.

### 2.3. Không có quan hệ một-một giữa write, read và frame

| Phía gửi | Phía nhận có thể thấy |
| --- | --- |
| Một lần write chứa ba dòng | Một lần read chứa ba dòng |
| Một lần write chứa ba dòng | Nhiều lần read, mỗi lần một phần |
| Ba lần write, mỗi lần một dòng | Một lần read chứa cả ba dòng |
| Một lần write chứa nửa dòng | Một lần read chưa tạo frame nào |

Không được dựa vào kích thước buffer nhận hoặc số lần `channelRead()` để xác định số message ứng dụng.

## 3. Cấu hình LineBasedFrameDecoder

Lớp thuộc package `io.netty.handler.codec`:

```java
import io.netty.handler.codec.LineBasedFrameDecoder;

LineBasedFrameDecoder decoder =
    new LineBasedFrameDecoder(4096);
```

Constructor thông dụng trong Netty 4.x:

```java
new LineBasedFrameDecoder(maxLength);
new LineBasedFrameDecoder(maxLength, stripDelimiter, failFast);
```

| Tham số | Ý nghĩa |
| --- | --- |
| `maxLength` | Giới hạn độ dài frame theo byte mà decoder cho phép |
| `stripDelimiter` | `true` để bỏ LF/CRLF khỏi frame; `false` để giữ delimiter trong output |
| `failFast` | `true` để báo `TooLongFrameException` ngay khi phát hiện dòng vượt giới hạn; `false` để báo sau khi đã bỏ qua phần còn lại đến delimiter |

Constructor một tham số tương đương cấu hình mặc định thường dùng: loại bỏ delimiter và không fail-fast.

**Đơn vị là byte, không phải số ký tự Java.** Với UTF-8, một ký tự có thể chiếm nhiều byte. Giới hạn dòng phải được tính theo encoding thực tế.

### 3.1. Lưu ý về CRLF và cách tính maxLength

Decoder tìm vị trí LF. Trong implementation Netty 4.x phổ biến, phép so sánh độ dài được tính từ `readerIndex` tới vị trí LF; với CRLF, byte CR nằm trước LF và có thể được tính trong độ dài kiểm tra, trong khi LF không nằm trong phần đó. Sau đó decoder xác định độ dài delimiter để tạo frame.

Vì chi tiết biên này dễ gây lệch một byte giữa các giao thức, hãy:

- Chọn giới hạn có khoảng dự phòng phù hợp với delimiter.
- Viết test riêng cho dòng đúng ngưỡng với LF và CRLF.
- Đối chiếu tài liệu/source của đúng phiên bản Netty đang triển khai nếu protocol yêu cầu giới hạn chính xác tuyệt đối.

Đừng đặt `maxLength` bằng đúng số byte payload theo một giả định chưa được kiểm thử.

### 3.2. stripDelimiter=true

```java
new LineBasedFrameDecoder(4096, true, true);
```

Input:

```text
PING\r\n
```

Frame downstream nhận:

```text
PING
```

Đây thường là lựa chọn thuận tiện khi business handler muốn nhận nội dung lệnh mà không cần xử lý CRLF.

### 3.3. stripDelimiter=false

```java
new LineBasedFrameDecoder(4096, false, true);
```

Input:

```text
PING\r\n
```

Frame downstream giữ delimiter:

```text
PING\r\n
```

Ứng dụng cần nhất quán khi parse, tránh vô tình xử lý `\r` như một phần nội dung lệnh. Nếu dùng `StringDecoder`, String output cũng chứa delimiter.

## 4. Giới hạn dòng và xử lý TooLongFrameException

Giao thức theo dòng phải giới hạn độ dài. Nếu server chờ newline mà client gửi liên tục hàng trăm megabyte không có delimiter, decoder không được giữ toàn bộ dữ liệu vô hạn.

`LineBasedFrameDecoder` có `maxLength`. Khi dòng vượt giới hạn, decoder chuyển sang trạng thái discard để bỏ qua phần còn lại của dòng cho tới khi gặp delimiter. Exception được báo theo chính sách `failFast`.

### 4.1. failFast=true

```java
new LineBasedFrameDecoder(1024, true, true);
```

Khi decoder xác định dòng đã vượt giới hạn, nó báo `TooLongFrameException` sớm. Decoder vẫn phải bỏ phần còn lại của dòng quá dài tới LF để có thể đồng bộ lại nếu channel tiếp tục hoạt động.

### 4.2. failFast=false

```java
new LineBasedFrameDecoder(1024, true, false);
```

Decoder vẫn bỏ qua dữ liệu của dòng quá dài, nhưng chỉ báo exception khi tìm thấy delimiter kết thúc dòng đó. Nếu client không bao giờ gửi LF, ứng dụng có thể chưa nhận exception ngay, dù decoder đang discard dữ liệu.

### 4.3. Decoder không tự quyết định đóng channel

`TooLongFrameException` được phát qua đường `exceptionCaught` của pipeline. Ứng dụng quyết định:

- Đóng channel ngay.
- Gửi thông báo lỗi giới hạn rồi đóng.
- Ghi metric và tiếp tục nếu protocol cho phép đồng bộ lại sau dòng lỗi.

Với giao thức điều khiển hoặc command server, đóng kết nối sau dòng quá dài thường là chính sách dễ kiểm soát. Nếu tiếp tục, phải đảm bảo decoder đã bỏ hết phần dư của dòng sai trước khi nhận lệnh tiếp theo.

```java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof TooLongFrameException) {
        ctx.writeAndFlush("ERR line too long\r\n")
           .addListener(ChannelFutureListener.CLOSE);
        return;
    }

    ctx.fireExceptionCaught(cause);
}
```

Nếu handler này là nơi xử lý lỗi cuối cùng, có thể log rồi `ctx.close()`. Nếu forward exception, cần bảo đảm có handler phía sau chịu trách nhiệm cuối; không để exception bị nuốt âm thầm.

## 5. Dòng chưa có delimiter và kết thúc kết nối

Một dòng chỉ được xem là hoàn chỉnh khi delimiter xuất hiện. Ví dụ peer gửi:

```text
PING
```

nhưng đóng TCP mà không gửi LF. Theo semantics của line framing, phần byte đó chưa phải một frame kết thúc đúng quy ước. `LineBasedFrameDecoder` không nên bị xem như tự động thêm newline vào cuối stream.

Ứng dụng phải quyết định protocol có chấp nhận **EOF kết thúc dòng cuối** hay không. Nếu có yêu cầu đó, cần decoder tùy biến hoặc xử lý EOF có chủ đích; không dựa vào việc TCP đóng kết nối để mặc định coi mọi byte còn lại là một lệnh hợp lệ.

Các trường hợp cần test:

- Client gửi dòng rỗng có LF.
- Client gửi dữ liệu chưa có LF rồi đóng channel.
- Client gửi một dòng dài chưa có LF rồi đóng channel.
- Client gửi CR nhưng chưa có LF, sau đó tiếp tục hoặc đóng.
- Client gửi LF ngay sau CR để tạo CRLF.

Với giao thức cần tính toàn vẹn, chỉ xử lý message đã kết thúc bằng delimiter được quy định.

## 6. Thứ tự pipeline: framing trước StringDecoder

Pipeline cho giao thức dòng UTF-8 thường có dạng:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(4096, true, true),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new CommandHandler()
);
```

Inbound đi từ HEAD tới TAIL:

1. `LineBasedFrameDecoder` nhận `ByteBuf` từ TCP và tách từng dòng.
2. `StringDecoder` chuyển frame `ByteBuf` thành `String`.
3. `CommandHandler` xử lý lệnh.

**Đặt `StringDecoder` trước `LineBasedFrameDecoder` là sai** vì line decoder cần `ByteBuf` để tìm delimiter. Khi đã chuyển thành String, decoder framing không còn nhận đúng kiểu đầu vào.

### 6.1. Vì sao StringEncoder nằm trước business handler?

Outbound từ `ctx.writeAndFlush(...)` bắt đầu tại context hiện tại và đi ngược về HEAD. Vì thế, encoder cần nằm trước business handler để chuyển `String` thành byte trước khi transport ghi.

Sơ đồ:

```mermaid
flowchart LR
    H["HEAD / TCP"]
    F["LineBasedFrameDecoder<br/>inbound"]
    D["StringDecoder<br/>inbound"]
    E["StringEncoder<br/>outbound"]
    B["CommandHandler"]
    T["TAIL"]
    H --> F --> D --> E --> B --> T
    T -. "outbound" .-> B
    B -.-> E
    E -.-> H
```

`LineBasedFrameDecoder` và `StringDecoder` xử lý inbound. `StringEncoder` xử lý outbound. Khi business handler gọi `ctx.writeAndFlush(String)`, outbound đi từ handler đó về HEAD và gặp `StringEncoder`.

Nếu dùng `channel.writeAndFlush(...)`, điểm bắt đầu outbound khác, thường từ tail. Dù vậy, nên hiểu hướng pipeline thay vì phụ thuộc vào một cách ghi để che cấu hình sai.

### 6.2. StringEncoder không tự thêm newline

Đây là lỗi rất phổ biến:

```java
ctx.writeAndFlush("PONG");
```

`StringEncoder` chỉ mã hóa chuỗi thành byte theo charset. Nó không tự thêm LF hoặc CRLF. Nếu protocol yêu cầu CRLF, phải gửi:

```java
ctx.writeAndFlush("PONG\r\n");
```

Hoặc xây dựng encoder riêng chịu trách nhiệm thêm delimiter. Chỉ chọn một nơi chịu trách nhiệm delimiter để tránh gửi hai newline.

## 7. Ví dụ TCP server theo dòng hoàn chỉnh

Ví dụ dưới đây triển khai command server nhỏ:

- `PING` → `PONG`
- `ECHO <text>` → trả lại nội dung
- `QUIT` → trả `BYE`, sau đó đóng channel
- Dòng rỗng → trả lỗi đơn giản
- Dòng vượt giới hạn → gửi lỗi và đóng kết nối

Protocol dùng UTF-8, mỗi lệnh kết thúc bằng LF hoặc CRLF. Decoder bỏ delimiter trước khi business handler nhận chuỗi.

### 7.1. CommandHandler

```java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.TooLongFrameException;

public final class CommandHandler
        extends SimpleChannelInboundHandler<String> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (line.isEmpty()) {
            ctx.writeAndFlush("ERR empty command\r\n");
            return;
        }

        if ("PING".equals(line)) {
            ctx.writeAndFlush("PONG\r\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if (line.startsWith("ECHO ")) {
            String value = line.substring(5);

            // Production cần policy chống newline injection
            // và giới hạn kích thước response.
            ctx.writeAndFlush("ECHO " + value + "\r\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
            return;
        }

        if ("QUIT".equals(line)) {
            ctx.writeAndFlush("BYE\r\n")
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        ctx.writeAndFlush("ERR unknown command\r\n")
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        if (cause instanceof TooLongFrameException) {
            ctx.writeAndFlush("ERR line too long\r\n")
               .addListener(ChannelFutureListener.CLOSE);
            return;
        }

        // Đây là handler cuối chịu trách nhiệm lỗi trong ví dụ.
        System.err.println("Connection error: " + cause);
        ctx.close();
    }
}
```

`SimpleChannelInboundHandler<String>` phù hợp vì `String` không phải `ReferenceCounted`; không cần release chuỗi. Nếu handler nhận `ByteBuf` trực tiếp và tiêu thụ nó, phải áp dụng đúng hợp đồng reference counting.

### 7.2. Khởi tạo pipeline riêng cho từng channel

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LineServerInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int MAX_LINE_BYTES = 4096;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            "lineFrameDecoder",
            new LineBasedFrameDecoder(
                MAX_LINE_BYTES,
                true,  // stripDelimiter
                true   // failFast
            )
        );

        ch.pipeline().addLast(
            "stringDecoder",
            new StringDecoder(StandardCharsets.UTF_8)
        );

        ch.pipeline().addLast(
            "stringEncoder",
            new StringEncoder(StandardCharsets.UTF_8)
        );

        ch.pipeline().addLast(
            "commandHandler",
            new CommandHandler()
        );
    }
}
```

Tạo một `LineBasedFrameDecoder` mới cho mỗi child channel. Đây là decoder có state cumulation/discarding của từng kết nối, không dùng chung một instance cho nhiều pipeline.

### 7.3. ServerBootstrap

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.nio.NioServerSocketChannel;

public final class LineProtocolServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new LineServerInitializer());

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Line server listening on port 9000");

            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

`sync()` trong ví dụ nằm ở `main` thread để chờ bind và chờ server đóng. Không sao chép cách chờ này vào `channelRead()` hoặc callback của EventLoop; handler phải xử lý Future bằng listener nếu cần.

### 7.4. Thử bằng client dòng lệnh

Ví dụ gửi:

```text
PING\r\n
ECHO hello netty\n
QUIT\r\n
```

Phản hồi dự kiến:

```text
PONG\r\n
ECHO hello netty\r\n
BYE\r\n
```

Một lần gửi nhiều dòng vẫn tạo ba message logic. Nếu client gửi `PING` nhưng không có delimiter, server chưa xử lý lệnh đó.

## 8. UTF-8: maxLength tính byte chứ không tính ký tự

Một String Java có thể có số ký tự khác số byte UTF-8. Ví dụ `é` thường chiếm hai byte UTF-8, còn một số ký tự khác chiếm ba hoặc bốn byte.

```java
String text = "ééé";

int javaChars = text.length();
int utf8Bytes = text.getBytes(StandardCharsets.UTF_8).length;

System.out.println(javaChars); // 3
System.out.println(utf8Bytes); // 6
```

Nếu `maxLength` là 5, dòng chứa ba ký tự `é` có thể vượt giới hạn dù `String.length()` chỉ là 3.

**Đặt giới hạn ở tầng byte trước khi decode String.** Đây là một lợi ích quan trọng của việc đặt `LineBasedFrameDecoder` trước `StringDecoder`.

### 8.1. Ký tự UTF-8 bị chia qua TCP read

Một ký tự đa byte có thể bị chia giữa hai lần đọc socket. Khi line decoder chờ đủ LF rồi phát cả frame, `StringDecoder` nhận đủ byte của dòng để giải mã. Không chuyển từng chunk TCP thành String trước framing vì chunk có thể kết thúc giữa một chuỗi byte UTF-8.

### 8.2. UTF-8 không hợp lệ

`StringDecoder` là tiện ích chuyển byte thành String theo charset; không nên mặc định nó thực hiện mọi chính sách validation nghiêm ngặt mà protocol yêu cầu. Nếu giao thức cần từ chối chuỗi UTF-8 sai định dạng, dùng decoder charset có cấu hình báo lỗi (`CodingErrorAction.REPORT`) hoặc bước validation riêng.

Không âm thầm thay thế byte sai bằng ký tự thay thế rồi dùng chuỗi đó làm username, command hoặc dữ liệu định danh nếu tính chính xác byte là yêu cầu bảo mật.

## 9. Giao thức theo dòng và newline injection

Vì LF kết thúc message, payload chứa newline có thể tạo thêm lệnh ngoài ý muốn.

Ví dụ ứng dụng nhận dữ liệu người dùng:

```text
ECHO hello
QUIT
```

Nếu ghép trực tiếp vào một response theo dòng mà không escape, một chuỗi có newline có thể làm peer hiểu thành nhiều response/command.

Các lựa chọn thiết kế:

- Cấm LF/CR trong trường dữ liệu đơn giản.
- Escape newline theo một quy tắc protocol rõ ràng.
- Dùng Base64 hoặc encoding an toàn cho payload nhị phân.
- Chuyển sang length-prefix framing nếu payload tự do có thể chứa mọi byte.
- Tách header và payload có chiều dài được xác định rõ.

**Không chỉ xóa mọi CR/LF một cách tùy tiện** nếu protocol cần bảo toàn nội dung. Sender và receiver phải thống nhất quy tắc escape/unescape.

### 9.1. Dòng rỗng

Với input:

```text
\n
```

decoder có thể phát một frame có độ dài bằng 0. Ứng dụng cần quy định dòng rỗng là:

- Lệnh không hợp lệ.
- Keepalive/no-op.
- Dữ liệu rỗng có ý nghĩa.
- Dấu phân cách bị gửi dư do client lỗi.

Không để behavior phụ thuộc vào việc handler tình cờ bỏ qua chuỗi rỗng.

## 10. Giao thức dòng có thể nhận nhiều request liên tiếp

Một client có thể gửi:

```text
PING\nPING\nPING\n
```

Server nhận ba frame và business handler được gọi ba lần. Đây là pipelining đơn giản. Nếu xử lý đồng bộ, response thường được phát theo thứ tự xử lý callback. Nhưng nếu mỗi lệnh được offload sang worker pool và hoàn tất bất đồng bộ, response có thể về sai thứ tự.

Ví dụ:

```text
Request #1: tra cứu chậm
Request #2: tra cứu nhanh

Response #2 có thể hoàn tất trước response #1.
```

Nếu protocol yêu cầu thứ tự, cần:

- Xử lý tuần tự theo channel.
- Gắn request ID và cho phép response out-of-order theo hợp đồng.
- Giữ sequence number và reorder response trước khi ghi.
- Giới hạn số request pending trên mỗi channel.

`LineBasedFrameDecoder` chỉ đảm bảo tách frame theo thứ tự byte stream. Nó **không đảm bảo** business async hoàn tất theo thứ tự ban đầu.

## 11. Khi nào dùng DelimiterBasedFrameDecoder thay cho LineBasedFrameDecoder?

`LineBasedFrameDecoder` phù hợp khi delimiter là LF hoặc CRLF. Nếu protocol dùng delimiter khác, có nhiều delimiter, hoặc cần cấu hình delimiter tùy biến, hãy cân nhắc `DelimiterBasedFrameDecoder`.

Ví dụ giao thức kết thúc bằng `;`:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;

ByteBuf delimiter = Unpooled.wrappedBuffer(
    new byte[] {';'});

ch.pipeline().addLast(
    new DelimiterBasedFrameDecoder(
        4096,
        true,
        delimiter
    )
);
```

Cần quản lý delimiter buffer đúng theo API/phiên bản đang dùng và không chia sẻ một buffer có ownership mutable sai cách. Có thể sử dụng delimiter constant được Netty cung cấp nếu phù hợp.

Không nên cố dùng `LineBasedFrameDecoder` cho protocol delimiter tùy ý bằng cách tự thay đổi nội dung byte hoặc coi CR đơn lẻ là newline. Chọn decoder phù hợp với wire format.

### So sánh nhanh

| Decoder | Khi nên dùng |
| --- | --- |
| `LineBasedFrameDecoder` | Dòng kết thúc bằng LF hoặc CRLF |
| `DelimiterBasedFrameDecoder` | Delimiter tùy chỉnh hoặc nhiều delimiter |
| `LengthFieldBasedFrameDecoder` | Frame có trường length prefix |
| `FixedLengthFrameDecoder` | Mọi frame có cùng độ dài |
| `ByteToMessageDecoder` tự viết | Protocol đặc thù không được decoder có sẵn đáp ứng |

## 12. LineBasedFrameDecoder là ByteToMessageDecoder có state

`LineBasedFrameDecoder` dựa trên `ByteToMessageDecoder`. Decoder kiểu này có thể giữ cumulation qua nhiều lần inbound read để chờ frame đầy đủ.

Vì thế:

- Không đánh dấu instance decoder là `@Sharable`.
- Tạo instance mới cho mỗi channel pipeline.
- Không dùng chung một decoder cho nhiều kết nối.
- Không tự release cumulation mà framework quản lý.
- Khi frame được phát ra, downstream nhận ownership của output theo contract decoder.

Một cấu hình sai:

```java
private static final LineBasedFrameDecoder SHARED =
    new LineBasedFrameDecoder(4096);

// Dùng cùng instance cho nhiều child channel: SAI.
```

State của decoder có thể chứa byte dở dang từ một kết nối. Dùng chung có thể gây xung đột registration hoặc vi phạm cách ly dữ liệu giữa các channel.

Cấu hình đúng là khởi tạo trong `ChannelInitializer.initChannel(...)`, như ví dụ ở trên.

## 13. ByteBuf ownership khi frame đi qua StringDecoder

Khi `LineBasedFrameDecoder` phát frame kiểu `ByteBuf`, `StringDecoder` tiếp tục biến nó thành `String`.

Luồng ownership thông thường:

```text
TCP inbound bytes
  → LineBasedFrameDecoder
      giữ cumulation khi chưa đủ delimiter
      phát ByteBuf frame hoàn chỉnh
  → StringDecoder
      nhận ByteBuf
      tạo String
      auto-release ByteBuf input được chấp nhận
  → BusinessHandler
      nhận String, không cần release
```

Không gọi `frame.release()` thủ công ở business handler sau khi đã đi qua `StringDecoder`; business handler không còn nhận ByteBuf. Cũng không tự release input trong `StringDecoder` tùy biến nếu đang kế thừa `MessageToMessageDecoder` và lớp cơ sở đã auto-release input.

Nếu bỏ `StringDecoder` và để business handler nhận trực tiếp `ByteBuf`, handler phải quản lý reference counting theo cách của nó:

- `ChannelInboundHandlerAdapter`: forward thì chuyển ownership; consume thì release.
- `SimpleChannelInboundHandler<ByteBuf>` mặc định: auto-release input được chấp nhận; muốn forward/giữ qua callback cần retain/copy phù hợp.

### 13.1. Không giữ ByteBuf sau callback nếu không retain/copy

Nếu một handler nhận `ByteBuf` frame rồi đẩy sang worker queue, cần ownership rõ ràng. Với `SimpleChannelInboundHandler`, callback kết thúc có thể auto-release frame. Chuyển `String`/object immutable sang worker thường dễ quản lý hơn; nếu cần giữ byte, dùng retained view hoặc copy và release ở worker trong mọi nhánh.

## 14. Backpressure và bảo vệ server trước client gửi dòng vô hạn

Giới hạn `maxLength` là lớp bảo vệ quan trọng nhưng không phải toàn bộ chính sách chống quá tải.

Một client có thể gửi nhiều dòng ngắn với tốc độ rất cao. Một client khác gửi một dòng dài nhưng không bao giờ kết thúc. Một client khác đọc response rất chậm khiến outbound queue tăng.

Các biện pháp:

1. **Max line length:** giới hạn bytes mỗi frame.
2. **Read/idle timeout:** phát hiện peer giữ kết nối nhưng không hoàn tất message.
3. **Rate limit:** giới hạn số dòng/giây theo channel hoặc principal.
4. **Pending request quota:** giới hạn request đang xử lý đồng thời.
5. **Outbound watermark:** quan sát `channel.isWritable()` và `channelWritabilityChanged`.
6. **Bounded worker queue:** không xếp công việc không giới hạn từ handler.
7. **Connection limit:** hạn chế tổng số kết nối và tài nguyên giữ cho mỗi client.

Ví dụ phản ứng khi channel không writable:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumeProducer(ctx.channel());
    } else {
        pauseProducer(ctx.channel());
    }

    ctx.fireChannelWritabilityChanged();
}
```

`resumeProducer` và `pauseProducer` là hàm ứng dụng tự định nghĩa. `isWritable()` là tín hiệu trạng thái, không thay thế quota pending bytes.

**Không chặn EventLoop bằng cách đợi channel writable trong vòng lặp.** Hãy dừng producer và tiếp tục khi nhận event.

### 14.1. AUTO_READ và đọc có kiểm soát

Với downstream chậm, ứng dụng có thể cân nhắc `ChannelConfig.setAutoRead(false)` và chủ động gọi `read()` khi sẵn sàng. Đây là thiết kế flow-control cần được kiểm thử kỹ, vì nếu quên yêu cầu đọc tiếp, kết nối có thể đứng. Đừng tắt `AUTO_READ` chỉ để che một queue không giới hạn.

## 15. TLS: giải mã trước khi định khung dòng

Nếu line protocol chạy trên TLS, inbound pipeline cần để `SslHandler` giải mã ciphertext trước khi `LineBasedFrameDecoder` tìm LF.

```java
ch.pipeline().addLast(
    sslContext.newHandler(ch.alloc()),
    new LineBasedFrameDecoder(4096, true, true),
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new CommandHandler()
);
```

Inbound:

```text
TCP ciphertext
  → SslHandler giải mã
  → plaintext byte stream
  → LineBasedFrameDecoder
  → StringDecoder
  → business
```

Outbound đi ngược:

```text
business String + CRLF
  → StringEncoder
  → SslHandler mã hóa TLS record
  → TCP
```

TLS record boundary không phải line boundary. Một dòng có thể trải qua nhiều TLS records; nhiều dòng có thể nằm trong cùng một đoạn plaintext. Framing vẫn cần thiết sau TLS.

Không gọi `handshakeFuture().sync()` trong EventLoop. Dùng listener để chỉ xử lý lệnh ứng dụng sau khi handshake thành công; kiểm tra chứng chỉ và hostname theo chính sách client.

## 16. UDP có cần LineBasedFrameDecoder không?

UDP đã bảo toàn ranh giới datagram ở tầng transport: mỗi `DatagramPacket` là một datagram. Thông thường không cần `LineBasedFrameDecoder` để tái lắp TCP-style stream.

Tuy vậy, một protocol UDP vẫn có thể định nghĩa nội dung datagram là một dòng văn bản. Khi đó, ứng dụng có thể decode từng datagram theo quy tắc riêng, nhưng cần nhớ:

- Một datagram không tự chia thành nhiều lần `channelRead` như TCP stream.
- UDP có thể mất, trùng hoặc đảo thứ tự datagram.
- Datagram payload có giới hạn kích thước thực tế của mạng/path MTU.
- Nếu datagram chứa nhiều dòng, cần quy định rõ có chấp nhận nhiều message trong một packet hay không.
- `DatagramPacket`/content vẫn có ownership và reference counting cần quản lý.

Đừng dùng line decoder TCP như một cơ chế bảo đảm độ tin cậy hoặc thứ tự cho UDP.

## 17. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép kiểm tra framing mà không cần socket thật. Những test quan trọng nhất là fragmentation, coalescing, CRLF/LF, delimiter stripping, dòng rỗng và dòng quá dài.

### 17.1. Một dòng bị chia qua nhiều lần writeInbound

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LineFragmentationTest {
    @Test
    void emitsOnlyAfterLfArrives() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(32, true, true),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.copiedBuffer("NG\r", StandardCharsets.UTF_8)));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8)));

            assertEquals("PING", ch.readInbound());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Hai lần đầu chưa có LF nên không có frame. Khi byte LF đến, decoder phát đúng một frame `PING`, bỏ CRLF theo cấu hình.

### 17.2. Nhiều dòng trong một lần inbound

```java
@Test
void splitsCoalescedLinesAndPreservesOrder() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new LineBasedFrameDecoder(64, true, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer(
                "A\nB\r\n\n",
                StandardCharsets.UTF_8
            )
        ));

        assertEquals("A", ch.readInbound());
        assertEquals("B", ch.readInbound());
        assertEquals("", ch.readInbound());
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Test xác minh ba frame: `A`, `B` và dòng rỗng. Dòng `B` dùng CRLF, còn `A` dùng LF.

### 17.3. Giữ delimiter khi stripDelimiter=false

```java
@Test
void keepsDelimiterWhenConfigured() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new LineBasedFrameDecoder(64, false, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertTrue(ch.writeInbound(
            Unpooled.copiedBuffer("A\nB\r\n", StandardCharsets.UTF_8)));

        assertEquals("A\n", ch.readInbound());
        assertEquals("B\r\n", ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Đây là method test bổ sung trong cùng test class; cần import các lớp từ ví dụ trước.

### 17.4. Kiểm tra failFast bằng exception handler

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class LineLengthTest {
    @Test
    void failFastReportsTooLongBeforeDelimiter() {
        AtomicReference<Throwable> failure = new AtomicReference<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4, true, true),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    failure.set(cause);
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("12345", StandardCharsets.UTF_8));

            assertTrue(failure.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Handler cuối trong test bắt exception để `EmbeddedChannel` không phải ném lại exception chưa xử lý ra caller. Test tập trung vào việc decoder phát `TooLongFrameException` khi vượt ngưỡng với `failFast=true`.

### 17.5. failFast=false chờ delimiter mới báo

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

import static org.junit.jupiter.api.Assertions.*;

class NonFailFastLineLengthTest {
    @Test
    void reportsAfterDiscardedLineEnds() {
        AtomicReference<Throwable> failure = new AtomicReference<>();

        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(4, true, false),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    failure.set(cause);
                }
            }
        );

        try {
            ch.writeInbound(
                Unpooled.copiedBuffer("12345", StandardCharsets.UTF_8));
            assertNull(failure.get());

            ch.writeInbound(
                Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8));
            assertTrue(failure.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

`failFast=false` không có nghĩa decoder chấp nhận dòng quá dài; nó trì hoãn thời điểm báo lỗi tới khi kết thúc dòng đã discard.

### 17.6. Kiểm tra server response qua encoder

Có thể ghép framing, string decoder/encoder và handler vào một `EmbeddedChannel`:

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

class CommandHandlerIntegrationTest {
    @Test
    void commandHandlerWritesTerminatedResponse() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(64, true, true),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new CommandHandler()
        );

        try {
            // Handler tiêu thụ inbound String, vì vậy writeInbound trả false.
            ch.writeInbound(
                Unpooled.copiedBuffer("PING\r\n", StandardCharsets.UTF_8));

            ByteBuf response = ch.readOutbound();
            assertNotNull(response);
            try {
                assertEquals("PONG\r\n",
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

Test này xác minh cả inbound framing và outbound encoding. `CommandHandler` phải là class ở ví dụ server phía trên. Khi lấy `ByteBuf` khỏi outbound queue, test là consumer và phải release nó.

### 17.7. Ma trận kiểm thử cần có

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Một dòng chia thành nhiều TCP chunks | Chỉ phát sau LF |
| Nhiều dòng trong một chunk | Phát từng frame theo đúng thứ tự |
| LF | Frame được tách đúng |
| CRLF | CRLF được nhận diện là delimiter |
| `stripDelimiter=true` | Output không chứa delimiter |
| `stripDelimiter=false` | Output chứa delimiter |
| Dòng rỗng | Phát frame rỗng theo protocol |
| Dòng đúng ngưỡng | Được chấp nhận theo semantics đã test |
| Dòng vượt maxLength | `TooLongFrameException` |
| `failFast=true` | Báo lỗi khi phát hiện vượt ngưỡng |
| `failFast=false` | Báo lỗi sau khi discard tới delimiter |
| Dòng quá dài rồi tới dòng hợp lệ | Decoder đồng bộ lại nếu policy tiếp tục |
| EOF trước LF | Không tự coi partial line là frame hoàn chỉnh |
| UTF-8 đa byte chia qua reads | Decode đúng khi frame đủ |
| Payload có newline | Escape/reject theo protocol |
| Outbound response | Có đúng một delimiter |
| Client đọc chậm | Có quota và backpressure |

`EmbeddedChannel` xác minh logic codec/pipeline. Nó không mô phỏng chính xác cách kernel chia TCP packets, TLS handshake qua mạng hoặc độ trễ client thật; các trường hợp đó cần integration/load test.

## 18. Những lỗi thường gặp

**Lỗi 1 — Coi mỗi channelRead là một dòng.** TCP không giữ message boundary. Đặt `LineBasedFrameDecoder` trước business handler.

**Lỗi 2 — Decode String trước framing.** Một ký tự UTF-8 hoặc delimiter có thể bị chia giữa các lần read. Tách frame ở byte level trước.

**Lỗi 3 — Không đặt maxLength.** Client có thể gửi dòng vô hạn. Luôn chọn giới hạn theo protocol và kiểm tra hành vi discard.

**Lỗi 4 — Nghĩ failFast=false là không có giới hạn.** Decoder vẫn discard dòng quá dài và báo lỗi khi gặp delimiter; nó chỉ trì hoãn thông báo.

**Lỗi 5 — Nghĩ decoder tự đóng channel.** `TooLongFrameException` đi qua exception pipeline; application cần quyết định close hoặc recovery.

**Lỗi 6 — Quên StringEncoder không thêm newline.** Tự thêm `\n` hoặc `\r\n` đúng một lần.

**Lỗi 7 — Dùng String.length() để giới hạn UTF-8.** `maxLength` tính byte; đo `getBytes(UTF_8).length` ở phía tạo message.

**Lỗi 8 — Chia sẻ một LineBasedFrameDecoder instance giữa các channel.** Decoder giữ cumulation/discarding state; tạo instance riêng trong `ChannelInitializer`.

**Lỗi 9 — Giữ partial line không giới hạn thời gian.** Dùng maxLength, idle/read timeout và giới hạn connection.

**Lỗi 10 — Không định nghĩa EOF.** Nếu peer đóng trước LF, quyết định rõ partial line có hợp lệ hay bị loại.

**Lỗi 11 — Cho phép newline trong payload mà không escape.** Có thể gây command/response injection.

**Lỗi 12 — Offload lệnh rồi response đảo thứ tự.** Thiết kế request ID, per-channel serialization hoặc reorder policy.

**Lỗi 13 — Chặn EventLoop để đợi dữ liệu đủ dòng.** Decoder đã tích lũy và gọi lại khi có dữ liệu; không dùng vòng lặp, sleep hoặc blocking wait.

**Lỗi 14 — Release ByteBuf ở business handler sau StringDecoder.** Business nhận String; frame input đã được codec xử lý ownership.

**Lỗi 15 — Dùng line protocol cho payload nhị phân tùy ý.** Chọn length-prefix hoặc một framing phù hợp nếu mọi byte đều có thể xuất hiện trong payload.

## 19. Thiết kế protocol theo dòng trong production

Một line protocol tốt cần đặc tả rõ:

| Thành phần | Câu hỏi cần quyết định |
| --- | --- |
| Charset | UTF-8 hay charset khác? Byte sai được reject hay thay thế? |
| Delimiter | LF hay CRLF? Có chấp nhận cả hai? |
| Max length | Tối đa bao nhiêu byte, delimiter tính ra sao? |
| Empty line | Hợp lệ, no-op hay protocol error? |
| EOF | Partial line trước close được xử lý thế nào? |
| Escaping | CR/LF bên trong payload được biểu diễn ra sao? |
| Pipelining | Có cho gửi nhiều lệnh mà không đợi response không? |
| Ordering | Response bắt buộc theo request order hay có request ID? |
| Error policy | Frame quá dài/UTF-8 sai/command sai thì close hay trả lỗi? |
| Timeout | Bao lâu không hoàn tất một dòng thì đóng? |
| Security | TLS, authentication, authorization, rate limit ra sao? |
| Backpressure | Giới hạn pending request, queue và outbound bytes thế nào? |

### 19.1. Khi line protocol không còn phù hợp

Line protocol dễ đọc và tiện debug, nhưng không phù hợp với mọi loại dữ liệu:

- Payload chứa newline tự do cần escaping phức tạp.
- Binary data có thể chứa mọi byte.
- Message có kích thước lớn hoặc stream nhiều phần.
- Cần metadata length rõ ràng để cấp phát/kiểm soát trước.
- Cần tương thích với protocol có schema hoặc multiplex nhiều stream.

Trong các trường hợp đó, length-prefix framing, TLV hoặc codec chuyên biệt có thể phù hợp hơn.

### 19.2. Tách parser khỏi nghiệp vụ

Business handler nên nhận một frame/command hoàn chỉnh và xử lý ngữ nghĩa. Nó không nên tự scan newline, ghép byte hoặc sửa reader index của cumulation. Tách rõ:

- **Transport:** TCP/UDP và channel lifecycle.
- **Framing:** xác định ranh giới message.
- **Decoding:** chuyển bytes thành object.
- **Validation:** kiểm tra format, size, charset và command.
- **Business:** xử lý nghiệp vụ.
- **Encoding/framing outbound:** tạo byte message đúng protocol.

Cách tách này giúp kiểm thử từng lớp, thay đổi transport và xử lý lỗi chính xác hơn.

## 20. Câu hỏi tự kiểm tra và bài tập

1. Vì sao một TCP `write("PING\n")` không bảo đảm server nhận một lần `channelRead()` chứa cả dòng?
2. `LineBasedFrameDecoder` nhận biết delimiter nào? CRLF được xử lý ra sao?
3. `stripDelimiter=true` và `false` khác nhau thế nào đối với output frame?
4. `maxLength` được tính theo byte hay ký tự? Vì sao UTF-8 quan trọng?
5. `failFast=true` khác `failFast=false` về thời điểm báo `TooLongFrameException` như thế nào?
6. Khi một dòng quá dài, vì sao decoder cần discard tới delimiter trước khi tiếp tục xử lý dòng tiếp theo?
7. Decoder có tự đóng channel khi dòng quá dài không? Handler nên xử lý exception ra sao?
8. Nếu client đóng kết nối khi chưa gửi LF, có nên tự coi phần byte còn lại là một dòng hoàn chỉnh không?
9. Vì sao `StringDecoder` phải đứng sau `LineBasedFrameDecoder`?
10. Vì sao `StringEncoder` không tự thêm newline?
11. Nếu payload chứa `\n`, những rủi ro protocol injection nào có thể xuất hiện?
12. Vì sao không nên chia sẻ một `LineBasedFrameDecoder` instance cho nhiều channel?
13. `LineBasedFrameDecoder` có thay thế timeout và rate limit không?
14. Khi business handler offload command sang worker pool, làm sao bảo đảm response đúng thứ tự?
15. Khi nào nên dùng `DelimiterBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` thay cho line decoder?
16. TLS record boundary có phải line boundary không? Pipeline nên đặt `SslHandler` ở đâu?
17. Vì sao UDP datagram thường không cần TCP-style line cumulation?
18. `EmbeddedChannel` có thể xác minh fragmentation/coalescing và giới hạn dòng đến đâu? Phần nào cần socket integration test?

**Bài tập thực hành:** tạo `EmbeddedChannel` gồm `LineBasedFrameDecoder`, `StringDecoder`, `StringEncoder` và command handler. Kiểm thử dòng `PING\r\n` bị chia thành ba chunk; kiểm thử ba dòng LF/CRLF đến trong cùng một buffer; thử `stripDelimiter=false`; viết hai test `failFast=true/false` cho dòng vượt ngưỡng. Sau đó chạy TCP server thật, gửi nhiều lệnh liên tiếp, thử dòng không có LF, dòng quá dài, UTF-8 đa byte, client đọc chậm và đóng channel giữa dòng. Ghi nhận cách decoder discard, exception handler đóng kết nối, response giữ delimiter đúng một lần và EventLoop không bị chặn.

## 21. Ghi nhớ

**`LineBasedFrameDecoder` chuyển TCP byte stream thành các frame kết thúc bằng LF hoặc CRLF.** Nó xử lý được một dòng bị chia qua nhiều lần đọc và nhiều dòng gộp trong một lần đọc; business handler vì thế nhận từng frame hoàn chỉnh. Đặt framing decoder trước `StringDecoder`, đặt `StringEncoder` trên đường outbound trước business handler và tự thêm delimiter vào response. Luôn giới hạn `maxLength`, hiểu chính sách `failFast`, xử lý `TooLongFrameException`, định nghĩa hành vi EOF, UTF-8 và newline injection. Decoder giữ cumulation/discard state nên phải tạo riêng cho từng channel; không chặn EventLoop để đợi newline. Dùng `EmbeddedChannel` kiểm tra fragmentation, coalescing, CRLF, dòng quá dài và ownership, rồi xác minh thêm bằng TCP/TLS integration test và backpressure dưới tải.
