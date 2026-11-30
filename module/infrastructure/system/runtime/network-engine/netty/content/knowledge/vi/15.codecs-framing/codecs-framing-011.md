# MessageToMessageDecoder và biến đổi đối tượng

## 1. Vì sao cần một tầng biến đổi message?

Một ứng dụng Netty thường nhận dữ liệu qua nhiều tầng. TCP chỉ cung cấp byte stream; decoder framing xác định ranh giới thông điệp; bước tiếp theo có thể chuyển frame thành chuỗi, command hoặc DTO để tầng nghiệp vụ không phải tự đọc từng byte.

Ví dụ một giao thức text:

~~~text
TCP byte stream
   |
   v
LineBasedFrameDecoder
   |  ByteBuf: "PING"
   v
StringDecoder
   |  String: "PING"
   v
MessageToMessageDecoder<String>
   |  Command(kind=PING)
   v
BusinessHandler
   |  xử lý nghiệp vụ, tạo response
   v
StringEncoder -> TCP
~~~

`MessageToMessageDecoder<I>` là một abstraction của Netty để **nhận một message kiểu I và tạo ra không, một hoặc nhiều message khác**. Nó giúp tách việc diễn giải message khỏi logic nghiệp vụ, đồng thời cung cấp cơ chế quản lý input reference-counted theo hợp đồng của decoder.

Trong module **RUNTIME_NETWORK_ENGINE_NETTY**, tầng này kết nối codec/framing với `ChannelPipeline`, `EventLoop`, `ByteBuf`, reference counting, TCP/UDP, TLS, backpressure và kiểm thử `EmbeddedChannel`. Mục tiêu là biến đổi dữ liệu rõ ràng, đúng ownership và không chặn `EventLoop`.

### Ba kết quả mà decode() có thể tạo

~~~text
Input message
     |
     v
decode(ctx, input, out)
     |
     +---- out không có phần tử ----> Consume / drop theo protocol
     |
     +---- out có một phần tử ------> Transform 1 -> 1
     |
     +---- out có nhiều phần tử ----> Transform 1 -> N
~~~

Ví dụ:

- `"PING"` → `Command(PING)`: biến đổi một message thành một object.
- `"BATCH"` → hai command: một message sinh nhiều object.
- `"NOOP"` → không có output: decoder tiêu thụ message mà không chuyển tiếp.
- Input không thuộc kiểu decoder nhận: framework chuyển tiếp message đó, không gọi `decode()`.

**Điểm cần phân biệt:** `MessageToMessageDecoder` biến đổi một *message đã được đưa tới handler*. Nó không tự ghép các mảnh TCP thành một frame hoàn chỉnh. Framing phải được xử lý trước, thường bởi `ByteToMessageDecoder` hoặc decoder có sẵn.

## 2. MessageToMessageDecoder hoạt động trong pipeline ra sao?

Một pipeline inbound đi từ HEAD đến TAIL:

~~~text
HEAD
  |
  v
[LineBasedFrameDecoder]
  |
  v
[StringDecoder]
  |
  v
[TextCommandDecoder: MessageToMessageDecoder<String>]
  |
  v
[BusinessHandler: ChannelInboundHandler]
  |
  v
TAIL
~~~

Mỗi handler nhận sự kiện từ context trước đó. Với `MessageToMessageDecoder`:

1. Netty kiểm tra message đầu vào có được decoder chấp nhận không.
2. Nếu không đúng kiểu, message được chuyển tiếp tới handler tiếp theo.
3. Nếu được chấp nhận, Netty gọi `decode(ctx, msg, out)`.
4. Decoder thêm các output vào `List<Object> out`.
5. Framework chuyển các output đó tiếp tục đi qua pipeline.
6. Với cấu hình mặc định, input được auto-release sau khi decoder xử lý xong.

**Không gọi `ctx.fireChannelRead(msg)` bên trong `decode()` để phát output thông thường.** Hãy dùng `out.add(...)`. Framework của `MessageToMessageDecoder` chịu trách nhiệm chuyển các phần tử output tới handler tiếp theo.

### Khác biệt với ChannelInboundHandlerAdapter

| Cách xử lý | `ChannelInboundHandlerAdapter` | `MessageToMessageDecoder<I>` |
| --- | --- | --- |
| Callback chính | `channelRead(ctx, msg)` | `decode(ctx, msg, out)` |
| Lọc kiểu input | Tự kiểm tra/cast | Có matcher theo kiểu I mặc định |
| Forward nguyên message | Gọi `ctx.fireChannelRead(msg)` | Có thể `out.add(msg.retain())` nếu cần phát lại input ref-counted |
| Transform | Tự tạo output và gọi fire | Thêm output vào `out` |
| Consume | Không forward; tự release nếu đang sở hữu | Không thêm output; input được auto-release mặc định |
| Số output | Do handler tự điều phối | 0..N phần tử trong out |
| Auto-release input | Không tự động theo hợp đồng Adapter | Mặc định bật với message được chấp nhận |

### MessageToMessageDecoder không phải ByteToMessageDecoder

| | `ByteToMessageDecoder` | `MessageToMessageDecoder<I>` |
| --- | --- | --- |
| Đầu vào | Byte stream trong `ByteBuf` | Một message đã được pipeline đưa tới |
| Tích lũy fragment TCP | Có cumulation | Không tự tích lũy byte stream |
| Mục đích chính | Tách frame/giải mã luồng byte | Biến đổi message thành object/message khác |
| State theo channel | Có cumulation nội bộ | Tùy state của subclass |
| Ví dụ | Length-prefix, delimiter framing | String → Command, ByteBuf frame → DTO |

Một `MessageToMessageDecoder<ByteBuf>` vẫn có thể nhận một `ByteBuf` chứa **frame chưa hoàn chỉnh** nếu pipeline trước đó không framing. Kiểu generic không chứng minh nội dung đã đủ. Thiết kế đúng là đặt decoder sau bước framing phù hợp.

## 3. Cấu trúc lớp và các API quan trọng

Một decoder cơ bản:

~~~java
public final class MyDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String message,
            List<Object> out) throws Exception {

        // Phân tích message và thêm output vào out.
    }
}
~~~

| API | Vai trò |
| --- | --- |
| `MessageToMessageDecoder<I>` | Lớp cha cho decoder nhận kiểu I |
| `decode(ctx, msg, out)` | Hàm con định nghĩa cách biến đổi input |
| `acceptInboundMessage(msg)` | Quyết định decoder có nhận message này không |
| `out.add(value)` | Thêm một message đầu ra |
| `out.addAll(values)` | Thêm nhiều message đầu ra |
| `super(false)` | Tắt auto-release input; chỉ dùng khi tự quản lý ownership |
| `ReferenceCountUtil.release(msg)` | Giảm reference khi code đang sở hữu message |
| `CorruptedFrameException` | Báo lỗi dữ liệu/frame sai định dạng |
| `DecoderException` | Bao lỗi decode theo cơ chế codec Netty |

### Generic I được kiểm tra lúc chạy như thế nào?

Java generic bị type erasure, nhưng Netty sử dụng cơ chế matcher để xác định kiểu I mà subclass khai báo. Ví dụ:

~~~java
final class TextDecoder
        extends MessageToMessageDecoder<String> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String msg,
            List<Object> out) {
        out.add(new Command(msg));
    }
}
~~~

Decoder này mặc định chỉ nhận message phù hợp với `String`. Một `ByteBuf` đi vào vị trí đó sẽ không được truyền vào `decode()`; nó được chuyển tiếp nguyên vẹn xuống handler tiếp theo.

Nếu cần quy tắc lọc chi tiết hơn, có thể override `acceptInboundMessage(Object)`. Phải đảm bảo mọi message bị từ chối đều được downstream mong đợi xử lý; nếu pipeline sau không có handler phù hợp, message có thể đi tới TAIL mà không có consumer nghiệp vụ.

## 4. Chuyển String thành DTO: ví dụ cơ bản

Giả sử protocol theo dòng nhận các lệnh:

~~~text
PING
ECHO hello
NOOP
~~~

Tầng nghiệp vụ không cần tự so sánh chuỗi. Ta biến mỗi dòng thành một command:

~~~java
import java.util.Objects;

public final class Command {
    public enum Type {
        PING, ECHO
    }

    private final Type type;
    private final String argument;

    public Command(Type type, String argument) {
        this.type = Objects.requireNonNull(type);
        this.argument = argument == null ? "" : argument;
    }

    public Type type() {
        return type;
    }

    public String argument() {
        return argument;
    }
}
~~~

Decoder:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class TextCommandDecoder
        extends MessageToMessageDecoder<String> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            String line,
            List<Object> out) {

        if ("NOOP".equals(line)) {
            return; // Consume: không tạo output.
        }

        if ("PING".equals(line)) {
            out.add(new Command(Command.Type.PING, ""));
            return;
        }

        if (line.startsWith("ECHO ")) {
            String argument = line.substring(5);
            out.add(new Command(Command.Type.ECHO, argument));
            return;
        }

        throw new CorruptedFrameException(
            "Unsupported command: " + line);
    }
}
~~~

Ở đây:

- `PING` tạo một DTO `Command`.
- `ECHO hello` tạo một DTO có argument là `hello`.
- `NOOP` được decoder tiêu thụ mà không phát output.
- Command không hợp lệ tạo lỗi decode; chính sách đóng/trả lỗi được xử lý ở handler phù hợp.

`Command` là object Java bình thường, không reference-counted. Vì vậy, output này không cần `release()`.

### Vì sao DTO nên bất biến?

DTO bất biến giúp giảm rủi ro khi message được chuyển qua nhiều handler hoặc đưa sang worker executor:

- Handler sau không vô tình sửa dữ liệu mà handler trước đang dùng.
- Không phải đồng bộ hóa các field mutable khi callback chạy trên executor khác.
- Có thể ghi log/trace có kiểm soát mà không giữ `ByteBuf` gốc.
- Vòng đời của DTO không phụ thuộc pooled direct memory.

Không phải mọi payload đều nên chuyển thành String; dữ liệu lớn/binary có thể cần DTO giữ metadata cùng một view/copy được quản lý ownership rõ.

## 5. Một input tạo nhiều output: decode 1 → N

Một message envelope có thể chứa nhiều lệnh con. Ví dụ `BATCH` trong protocol demo biểu diễn hai command:

~~~text
Input frame: "BATCH"
       |
       v
MessageToMessageDecoder<String>
       |
       +--> Command(PING)
       |
       +--> Command(ECHO, "batch")
~~~

Code:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        String message,
        List<Object> out) {

    if ("BATCH".equals(message)) {
        out.add(new Command(Command.Type.PING, ""));
        out.add(new Command(Command.Type.ECHO, "batch"));
        return;
    }

    // Các nhánh xử lý khác...
}
~~~

Framework chuyển từng output tới handler tiếp theo theo thứ tự trong `out`. Đây là một lợi ích lớn của `MessageToMessageDecoder`: parser có thể biến một message cấp transport thành nhiều event/command cấp ứng dụng.

**Cần đặt giới hạn số output.** Nếu một frame nhỏ có thể tạo hàng triệu DTO, decoder có thể chiếm CPU và heap của EventLoop. Hãy giới hạn số lệnh con, kích thước batch và tổng công việc được phép phát sinh từ một input.

### 0 output khác với input không được chấp nhận

Hai trường hợp dễ nhầm:

- Decoder **chấp nhận** input và `decode()` không thêm output: input được tiêu thụ, auto-release theo mặc định.
- Decoder **không chấp nhận** input qua `acceptInboundMessage()`: framework chuyển tiếp chính message đó, không gọi `decode()`.

Nếu muốn drop message không hợp lệ, hãy chấp nhận đúng kiểu rồi chủ động không thêm output hoặc phát lỗi theo protocol. Đừng từ chối kiểu input với kỳ vọng Netty tự loại bỏ nó.

## 6. acceptInboundMessage(): lọc theo nội dung hoặc kiểu

Mặc định, matcher được tạo từ generic I. Có thể override để chỉ nhận các chuỗi thuộc một namespace:

~~~java
@Override
public boolean acceptInboundMessage(Object msg) {
    return msg instanceof String
        && ((String) msg).startsWith("CMD:");
}
~~~

Nếu input là `"METRIC:..."`, decoder này không gọi `decode()` mà chuyển tiếp input tới handler tiếp theo. Vì vậy, pipeline cần có handler xử lý message không khớp.

**Không đặt logic nghiệp vụ quá phức tạp trong acceptInboundMessage().** Hàm này nên nhanh, không blocking, không sửa message và không giữ buffer. Nó được gọi để quyết định decoder có nhận input hay không.

### Tách lọc kiểu và kiểm tra tính hợp lệ

- `acceptInboundMessage()`: message có thuộc loại mà decoder này chịu trách nhiệm không?
- `decode()`: nếu đã nhận, nội dung có hợp lệ và biến đổi ra sao?

Ví dụ một decoder nhận `String` nhưng chỉ hiểu command bắt đầu bằng `CMD:`. Một chuỗi không có prefix có thể thuộc handler khác; còn `CMD:???` có prefix đúng nhưng cú pháp command sai thì nên báo lỗi trong `decode()`.

## 7. MessageToMessageDecoder và auto-release input

Đây là phần quan trọng nhất khi input là `ByteBuf` hoặc một holder reference-counted.

Mặc định, `MessageToMessageDecoder<I>` có auto-release bật. Với message được chấp nhận, Netty gọi `decode()` rồi giải phóng reference input theo hợp đồng của lớp.

~~~text
Input ByteBuf (refCnt = 1)
          |
          v
MessageToMessageDecoder.decode(input, out)
          |
          +-- tạo output DTO mới
          |
          +-- framework auto-release input
          |
          v
Output được forward downstream
~~~

Nếu decoder biến `ByteBuf` thành `String` hoặc DTO copy dữ liệu, input có thể được auto-release sau khi decode kết thúc mà output vẫn độc lập.

Ví dụ:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {

    byte[] bytes = new byte[input.readableBytes()];
    input.getBytes(input.readerIndex(), bytes);

    String text = new String(bytes, StandardCharsets.UTF_8);
    out.add(new TextMessage(text));
    // Output không chia sẻ vùng nhớ với input.
}
~~~

`TextMessage` là DTO do ứng dụng định nghĩa. Vì byte đã được copy sang mảng mới, input có thể được auto-release sau callback.

### Không release input lần nữa trong decode()

Ví dụ sai:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    out.add(parse(input));
    input.release(); // SAI nếu autoRelease mặc định vẫn bật.
}
~~~

Framework sẽ auto-release input sau callback. Gọi `release()` thêm có thể khiến refcount về 0 quá sớm hoặc gây double release. Với decoder mặc định, **không tự release input đã được framework nhận**.

## 8. Khi output chia sẻ vùng nhớ với input

Nếu muốn tránh copy payload, output có thể là view của input. Nhưng input sẽ được auto-release sau `decode()`; vì vậy output phải có reference hợp lệ độc lập.

Sai:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    ByteBuf payload = input.readSlice(input.readableBytes());
    out.add(payload); // Nguy hiểm: view không retain, input sắp bị release.
}
~~~

Đúng:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf input,
        List<Object> out) {
    int index = input.readerIndex();
    int length = input.readableBytes();

    ByteBuf payload = input.retainedSlice(index, length);
    out.add(payload);
    // Framework release input; retained output còn reference của nó.
}
~~~

Output retained được chuyển cho downstream; handler downstream phải consume/forward/release theo ownership của nó. Nếu downstream là `SimpleChannelInboundHandler<ByteBuf>` mặc định, nó có thể auto-release output sau callback.

`retainedDuplicate()` cũng có thể dùng khi cần một view bao trùm buffer với `readerIndex`/`writerIndex` riêng. Nó chia sẻ vùng byte với input nhưng giữ thêm reference; việc có indices riêng **không** làm nội dung byte trở thành bản sao hoặc tự thread-safe.

### Nhiều output cùng chia sẻ một input

Nếu một input được tách thành hai vùng:

~~~java
int start = input.readerIndex();
int firstLength = 4;
int secondLength = input.readableBytes() - firstLength;

out.add(input.retainedSlice(start, firstLength));
out.add(input.retainedSlice(start + firstLength, secondLength));
~~~

Mỗi retained slice tạo một reference hợp lệ cho output tương ứng. Downstream phải release từng output. Đừng chỉ retain một lần rồi phát hai view độc lập mà không kiểm tra semantics reference counting của từng view.

### Dùng copy khi vòng đời dễ phức tạp

`copy()` tạo vùng dữ liệu độc lập, đơn giản hóa quyền sở hữu và truy cập từ nhiều thread, đổi lại chi phí cấp phát/copy. Nếu payload nhỏ hoặc cần giữ lâu trong cache, copy phần cần thiết đôi khi an toàn và rẻ hơn việc giữ sống một allocation direct lớn.

## 9. Tạo output mới và xử lý lỗi giữa chừng

Nếu decoder tạo một `ByteBuf` mới, nó phải xác định ai sở hữu buffer trước khi đưa vào `out`.

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        String input,
        List<Object> out) {

    ByteBuf encoded = ctx.alloc().buffer();
    boolean transferred = false;

    try {
        encoded.writeCharSequence(
            input, StandardCharsets.UTF_8);

        out.add(encoded);
        transferred = true; // Output đã được đưa vào danh sách giao cho pipeline.
    } finally {
        if (!transferred) {
            encoded.release(); // Lỗi trước khi bàn giao.
        }
    }
}
~~~

Đây là khung minh họa. Nếu thao tác thêm output hoặc logic trước đó ném exception, buffer chưa bàn giao phải được giải phóng. Sau khi đã đưa vào output list theo hợp đồng codec, không release cùng reference thêm lần nữa.

**Một output mới không tự động được bảo vệ chỉ vì nó được tạo trong decode.** Ownership vẫn phải có điểm chuyển rõ ràng.

### Trường hợp nhiều output và lỗi ở output thứ hai

Nếu decoder tạo output A, thêm vào `out`, sau đó tạo output B nhưng lỗi trước khi thêm B, cần cleanup B chưa bàn giao. Output A đã được giao cho cơ chế phát output của decoder. Thiết kế tốt là tạo và bàn giao từng output với trạng thái ownership rõ, hoặc gom logic tạo DTO không reference-counted trước khi thêm.

Đối với DTO không reference-counted, cleanup thường chỉ là bỏ tham chiếu; với `ByteBuf`/holder, phải release đúng reference.

## 10. Tắt auto-release: chỉ khi thực sự cần quyền quản lý thủ công

Có thể gọi constructor `super(false)` để tắt auto-release:

~~~java
public final class ManualOwnershipDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    public ManualOwnershipDecoder() {
        super(false);
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf input,
            List<Object> out) {
        try {
            // Parse và tạo output.
        } finally {
            ReferenceCountUtil.release(input);
        }
    }
}
~~~

Đây là ví dụ khung: khi tắt auto-release, decoder chịu trách nhiệm release input đã được chấp nhận trên **mọi nhánh**, kể cả exception. Không release input nếu đã chuyển chính reference đó sang nơi khác; khi ấy quyền sở hữu đã đổi.

Nếu không có yêu cầu đặc biệt, nên giữ mặc định `autoRelease=true`. Tự quản lý thủ công làm tăng số đường lỗi cần kiểm thử.

## 11. Pipeline đúng thứ tự: framing trước rồi mới biến đổi object

Với TCP protocol theo dòng, pipeline ví dụ:

~~~java
ch.pipeline()
    .addLast("frame", new LineBasedFrameDecoder(1024))
    .addLast("string", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("command", new TextCommandDecoder())
    .addLast("business", new CommandHandler());
~~~

Luồng dữ liệu:

1. `LineBasedFrameDecoder` nhận byte stream, chờ newline và phát một frame hoàn chỉnh.
2. `StringDecoder` chuyển frame `ByteBuf` thành `String`.
3. `TextCommandDecoder` chuyển String thành `Command`.
4. `CommandHandler` chỉ xử lý DTO và không cần biết byte framing.

Nếu đặt `TextCommandDecoder` trước `StringDecoder`, nó sẽ không nhận String; tùy matcher, input có thể đi tiếp mà không được chuyển đổi. Nếu bỏ frame decoder, một lần TCP read có thể chứa nửa dòng hoặc nhiều dòng gộp; decoder String không tự tạo message boundary.

### Outbound đi ngược chiều

Nếu business handler trả `String`:

~~~text
Inbound:
HEAD -> frame -> StringDecoder -> CommandDecoder -> Business

Outbound:
Business -> StringEncoder -> transport
~~~

`StringEncoder` phải nằm về phía HEAD so với context phát write. `MessageToMessageDecoder` là decoder **inbound**; nếu muốn biến DTO thành ByteBuf ở chiều outbound, dùng `MessageToMessageEncoder` hoặc encoder phù hợp.

## 12. Ví dụ kiểm thử đầy đủ bằng EmbeddedChannel

Bộ test sau minh họa:

- Một dòng PING tạo một Command.
- ECHO tạo một Command có payload.
- BATCH tạo hai Command.
- NOOP tạo zero output.
- TCP input bị chia mảnh vẫn không phát command trước newline.

Các lớp `Command` và `TextCommandDecoder` lấy từ phần 4.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class MessageToMessageDecoderCheck {

    private static void expectCommand(
            EmbeddedChannel channel,
            Command.Type type,
            String argument) {

        Command command = channel.readInbound();
        if (command == null) {
            throw new AssertionError("Missing command " + type);
        }
        if (command.type() != type ||
                !command.argument().equals(argument)) {
            throw new AssertionError("Unexpected command output");
        }
    }

    private static void expectNoCommand(EmbeddedChannel channel) {
        Object extra = channel.readInbound();
        if (extra != null) {
            throw new AssertionError("Unexpected output: " + extra);
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(1024),
            new StringDecoder(StandardCharsets.UTF_8),
            new TextCommandDecoder()
        );

        try {
            // Chưa đủ một dòng; framing chưa được phát.
            boolean emitted = channel.writeInbound(
                Unpooled.copiedBuffer("PI", StandardCharsets.UTF_8));

            if (emitted) {
                throw new AssertionError("Incomplete line emitted output");
            }
            expectNoCommand(channel);

            // Hoàn tất PING, rồi thêm các dòng khác.
            channel.writeInbound(Unpooled.copiedBuffer(
                "NG\nECHO hello\nBATCH\nNOOP\n",
                StandardCharsets.UTF_8));

            expectCommand(channel, Command.Type.PING, "");
            expectCommand(channel, Command.Type.ECHO, "hello");
            expectCommand(channel, Command.Type.PING, "");
            expectCommand(channel, Command.Type.ECHO, "batch");
            expectNoCommand(channel);

            System.out.println("PASS: 0..N object transformation");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

`Command` là object Java thường nên test không cần release từng Command. `finishAndReleaseAll()` dọn các message reference-counted còn nằm trong EmbeddedChannel. Nếu test đọc một `ByteBuf` bằng `readInbound()`, test đã nhận ownership và phải release nó.

### Test riêng cho output retained ByteBuf

Với decoder tạo `retainedSlice()`, phải xác minh downstream đọc được output sau khi input được auto-release:

~~~java
ByteBuf frame = Unpooled.copiedBuffer(
    "DATA", StandardCharsets.US_ASCII);

EmbeddedChannel ch = new EmbeddedChannel(
    new MessageToMessageDecoder<ByteBuf>() {
        @Override
        protected void decode(
                ChannelHandlerContext ctx,
                ByteBuf input,
                List<Object> out) {
            out.add(input.retainedSlice(
                input.readerIndex(), input.readableBytes()));
        }
    });

try {
    ch.writeInbound(frame);

    ByteBuf output = ch.readInbound();
    if (output == null) {
        throw new AssertionError("Missing retained output");
    }
    try {
        if (!"DATA".equals(
                output.toString(StandardCharsets.US_ASCII))) {
            throw new AssertionError("Wrong payload");
        }
    } finally {
        output.release();
    }
} finally {
    ch.finishAndReleaseAll();
}
~~~

Đây là test minh họa cần import `ByteBuf`, `ChannelHandlerContext`, `MessageToMessageDecoder` và `List`. Sau khi `writeInbound()` hoàn tất, input đã được auto-release; retained output vẫn sống đến khi test release.

## 13. Lỗi decode và cách xử lý

Các lỗi thường gặp trong `decode()`:

- Prefix hoặc cú pháp không đúng.
- Giá trị enum/command không hỗ trợ.
- Payload vượt kích thước hoặc vi phạm schema.
- Charset không hợp lệ theo protocol.
- Một trường bắt buộc bị thiếu.
- Input đã bị handler trước biến đổi sai kiểu hoặc sai vị trí pipeline.

Ví dụ:

~~~java
if (!message.startsWith("CMD:")) {
    throw new CorruptedFrameException("Missing CMD prefix");
}
~~~

Exception từ decoder có thể được Netty bọc trong `DecoderException` theo cơ chế codec. Handler ở phía sau hoặc `exceptionCaught()` của pipeline cần quyết định:

- Gửi lỗi protocol rồi giữ kết nối nếu có thể tiếp tục đồng bộ.
- Đóng channel khi không còn tin cậy ranh giới/định dạng.
- Ghi metric và log metadata có kiểm soát.
- Không ghi token, thông tin cá nhân hoặc payload nhạy cảm vào log.

**Không biến mọi lỗi thành zero output.** Nếu decoder lặng lẽ bỏ message sai định dạng, client có thể không biết request đã bị từ chối và tiếp tục chờ response. Chỉ dùng zero output khi protocol định nghĩa message đó là loại được bỏ qua, như `NOOP` trong ví dụ.

## 14. MessageToMessageDecoder với binary protocol

Đầu vào `ByteBuf` có thể được biến đổi thành DTO binary. Ví dụ frame sau khi framing đã có:

~~~text
+-------------+---------------------+
| type: 1 byte| payload: remaining  |
+-------------+---------------------+
  0x01 = TEXT
  0x02 = HEARTBEAT
~~~

Decoder có thể tạo DTO độc lập bằng cách copy:

~~~java
public final class BinaryMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (!frame.isReadable()) {
            throw new CorruptedFrameException("Missing message type");
        }

        int start = frame.readerIndex();
        int type = frame.getUnsignedByte(start);
        int payloadLength = frame.readableBytes() - 1;

        if (type == 1) {
            byte[] payload = new byte[payloadLength];
            frame.getBytes(start + 1, payload);
            out.add(new TextMessage(
                new String(payload, StandardCharsets.UTF_8)));
            return;
        }

        if (type == 2) {
            if (payloadLength != 0) {
                throw new CorruptedFrameException(
                    "Heartbeat must not contain payload");
            }
            out.add(new HeartbeatMessage());
            return;
        }

        throw new CorruptedFrameException(
            "Unknown message type: " + type);
    }
}
~~~

`TextMessage` và `HeartbeatMessage` là DTO của ứng dụng. Decoder dùng `getUnsignedByte/getBytes` nên không cần thay đổi reader index input; input được auto-release sau decode. Nếu protocol có checksum hoặc field độ dài riêng, phải xác minh chúng trước khi tạo DTO.

### Nếu payload lớn cần tránh copy

Có thể phát retained slice thay vì copy, nhưng DTO khi ấy phải có hợp đồng sở hữu buffer rõ ràng. Ví dụ:

~~~java
public final class BinaryPayload implements ReferenceCounted {
    private final int type;
    private final ByteBuf content;

    // Các phương thức retain/release/refCnt được ủy quyền
    // tới content hoặc dùng một holder phù hợp của Netty.
}
~~~

Đây là ý tưởng thiết kế, không phải implementation đầy đủ. Khi tự tạo holder reference-counted, phải triển khai đúng toàn bộ hợp đồng `ReferenceCounted`, bao gồm retain/release/touch và xử lý deallocation. Nếu không muốn mang ownership vào tầng nghiệp vụ, chuyển thành DTO copy thường đơn giản hơn.

## 15. Một input không đúng kiểu được chuyển tiếp thế nào?

Giả sử pipeline:

~~~text
HEAD -> StringToCommandDecoder -> MetricsHandler -> TAIL
~~~

Decoder có generic I là String. Khi input là `ByteBuf`, matcher không chấp nhận, nên framework chuyển tiếp nguyên message tới `MetricsHandler`. `decode()` không được gọi và input không bị auto-release bởi decoder đó.

Điều này có hệ quả:

- Đừng cho rằng decoder nhận mọi loại inbound message.
- Đừng viết code cleanup cho input bị từ chối như thể decoder đã nhận ownership.
- Đặt handler xử lý message ngoài kiểu ở vị trí phù hợp.
- Nếu pipeline kết thúc mà không handler nào consume, cần xác định nơi drop/release để tránh leak đối với message reference-counted.

### Custom acceptInboundMessage

Có thể nhận nhiều kiểu message hoặc lọc theo điều kiện:

~~~java
@Override
public boolean acceptInboundMessage(Object msg) {
    return msg instanceof String
        && ((String) msg).startsWith("CMD:");
}
~~~

Nếu chuỗi không bắt đầu bằng `CMD:`, nó được forward nguyên vẹn. Đây là cơ chế dispatch theo kiểu/prefix, nhưng không nên dùng để thay thế router nghiệp vụ quá phức tạp. Tách nhiều decoder theo loại message có thể dễ kiểm thử hơn.

## 16. Quan hệ với MessageToMessageEncoder

Decoder xử lý inbound, encoder xử lý outbound:

| | Decoder | Encoder |
| --- | --- | --- |
| Lớp | `MessageToMessageDecoder<I>` | `MessageToMessageEncoder<I>` |
| Hướng | Inbound HEAD → TAIL | Outbound TAIL → HEAD |
| Hàm chính | `decode(ctx, msg, out)` | `encode(ctx, msg, out)` |
| Ví dụ | String → Command | Command → ByteBuf |
| Auto-release input mặc định | Có với message được chấp nhận | Có với message được chấp nhận |
| Output | Các inbound message tiếp theo | Các outbound message tiếp theo |

Một encoder có thể nhận `Command` và tạo frame `ByteBuf` gồm header + payload. Khi tạo output reference-counted, cần bàn giao đúng vào output list và cleanup nếu lỗi trước khi bàn giao. Nếu output chia sẻ vùng nhớ input, phải retain/copy tương ứng với hợp đồng auto-release.

**Không gọi `ctx.writeAndFlush()` bên trong `encode()` để thay thế output list.** Giống decoder, encoder có cơ chế chuyển output do framework quản lý; hãy thêm kết quả vào `out`.

## 17. Hiệu năng, allocation và EventLoop

Mỗi lần decode String → DTO có thể tạo object mới. Đây là chi phí có chủ đích để tách tầng, nhưng cần kiểm soát:

- **Độ lớn input:** giới hạn frame trước khi decode.
- **Số output:** giới hạn batch/command được tạo từ một message.
- **String allocation:** tránh decode lặp cùng payload ở nhiều handler.
- **Parsing CPU:** không thực hiện công việc quá nặng trên I/O EventLoop.
- **Worker queue:** nếu offload, dùng queue hữu hạn và xử lý reject.
- **Reference counting:** không retain buffer lớn khi DTO chỉ cần vài trường nhỏ.
- **Backpressure:** kiểm soát inbound, in-flight request và outbound writability.

`MessageToMessageDecoder` thường chạy trên executor của handler/channel. Nếu `decode()` làm regex nặng, giải nén lớn hoặc parse dữ liệu có độ phức tạp cao, EventLoop có thể bị chiếm. Hãy giới hạn độ dài/độ sâu, đo latency và offload tác vụ phù hợp sau khi đã tạo dữ liệu có ownership rõ.

### Chuyển input sang worker và xử lý queue bị từ chối

Nếu decoder cần chuyển việc sang worker, retained view phải có chủ sở hữu cụ thể. Ví dụ sau minh họa decoder tiêu thụ input, giữ một reference riêng cho worker rồi để worker giải phóng trong `finally`:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;

public final class AsyncInspectDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    private final Executor workerPool;

    public AsyncInspectDecoder(Executor workerPool) {
        this.workerPool = workerPool;
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf input,
            List<Object> out) {

        ByteBuf retained = input.retainedDuplicate();
        try {
            workerPool.execute(() -> {
                try {
                    inspectPayload(retained);
                } finally {
                    retained.release();
                }
            });
            // Không thêm output: input được tiêu thụ bởi công việc async.
            // Framework vẫn auto-release reference input ban đầu.
        } catch (RejectedExecutionException rejected) {
            // Task chưa nhận ownership, decoder vẫn chịu trách nhiệm.
            retained.release();
            throw rejected;
        }
    }

    private static void inspectPayload(ByteBuf payload) {
        // Chỉ đọc payload trong thời gian worker sở hữu retained view.
    }
}
~~~

Đây là ví dụ khung; executor cần có queue hữu hạn và chính sách từ chối rõ ràng. Tránh `CallerRunsPolicy` nếu task có thể chạy trên I/O EventLoop, vì worker bị quá tải có thể khiến chính thread gọi `execute()` phải chạy việc nặng. Nếu worker cần tạo response, đưa thao tác ghi ngắn về executor của channel và kiểm tra channel còn active; không giữ retained view sau khi worker đã release.

### Handler có state có thể được chia sẻ không?

Một decoder chỉ dùng hằng số và không giữ trạng thái per-channel có thể được thiết kế thread-safe. Tuy nhiên, không đánh dấu `@Sharable` chỉ vì lớp kế thừa `MessageToMessageDecoder`. Nếu lưu bộ đếm mutable, cache tạm, parser state hoặc pending message trong field, cần phân tích concurrency. Decoder giữ state theo connection nên thường được tạo riêng trong `ChannelInitializer`.

## 18. Kiểm thử và chẩn đoán

Ngoài test happy path, nên kiểm tra:

| Tình huống | Điều cần xác minh |
| --- | --- |
| Input đúng kiểu, hợp lệ | Decoder tạo DTO mong đợi |
| Input đúng kiểu, NOOP | Không tạo output, input được auto-release |
| Input đúng kiểu, sai cú pháp | Exception/policy rõ ràng |
| Input không đúng kiểu | Được forward nguyên vẹn |
| Một input tạo nhiều output | Đúng số lượng và thứ tự |
| Output là retained ByteBuf | Còn sống sau input auto-release |
| Decoder tạo output rồi lỗi | Không leak output chưa bàn giao |
| Worker executor từ chối task | Buffer retained được release |
| Frame TCP bị chia | Chỉ framing decoder chờ đủ; object decoder không thấy fragment |
| Nhiều frame gộp | Mỗi frame biến thành đúng số object |
| Channel đóng trong xử lý async | Không ghi response muộn; cleanup ownership |
| Payload quá lớn | Bị chặn trước khi tạo nhiều object |

### Dùng EmbeddedChannel

`EmbeddedChannel` phù hợp kiểm tra pipeline, loại output, số lượng output và refcount. Khi đọc `ByteBuf` bằng `readInbound()` hoặc `readOutbound()`, test nhận ownership và phải release. DTO thường không cần release.

Đối với lỗi protocol, cần kiểm tra exception phát sinh hoặc được chuyển tới `exceptionCaught()` theo cách test cấu hình; đừng chỉ khẳng định `writeInbound()` trả true/false vì cờ đó chủ yếu phản ánh có inbound message được thêm vào queue, không phải toàn bộ semantics của decoder.

### Leak detector

Netty có ResourceLeakDetector để hỗ trợ tìm một số buffer không được release. Có thể bật mức phù hợp trong môi trường test và dùng `touch("decoder output")` để thêm gợi ý. Không có cảnh báo leak không chứng minh mọi đường ownership đều đúng; cần test failure/cancel/close và đối chiếu refcount.

## 19. Những lỗi thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
| --- | --- | --- |
| Dùng `MessageToMessageDecoder` để tự tích lũy TCP fragment | Parser nhận dữ liệu chưa đủ frame | Đặt ByteToMessageDecoder/framing trước |
| Gọi `ctx.fireChannelRead()` trong decode thay vì `out.add()` | Sai luồng output hoặc xử lý trùng | Đưa output vào danh sách |
| Release input thủ công khi autoRelease bật | Double release | Để framework release input |
| Thêm input ByteBuf vào out không retain | Output có thể chết sau callback | Retained slice/duplicate hoặc copy |
| Không release output mới khi lỗi trước bàn giao | Leak | Theo dõi ownership của output tạm |
| Nghĩ input không đúng kiểu sẽ bị drop | Message đi tiếp và có thể không ai xử lý | Hiểu acceptInboundMessage và pipeline downstream |
| Trả zero output cho message sai mà không phản hồi | Client chờ vô hạn | Chọn lỗi protocol hoặc drop có chủ đích |
| Tạo vô hạn DTO từ một batch | EventLoop/heap bị quá tải | Giới hạn output count và batch size |
| Parse JSON/XML lớn trên EventLoop | Tăng latency các channel khác | Giới hạn input, offload CPU-heavy work |
| Chia sẻ decoder có state mutable | Race giữa kết nối | Per-channel instance hoặc thiết kế sharable thread-safe |
| Coi StringDecoder là framing decoder | TCP fragment bị hiểu sai | Framing trước rồi mới decode String |
| Giữ ByteBuf trong DTO mà không có ownership contract | Leak hoặc use-after-release | Copy hoặc holder reference-counted đúng chuẩn |
| Chỉ test một output | Bỏ sót 0..N behavior | Test zero, one, multiple outputs |
| Không kiểm thử input bị từ chối | Message reference-counted có thể đi tới TAIL | Kiểm tra downstream xử lý/drop đúng |

## 20. Bài tập vận dụng

**Tình huống:** một TCP server nhận dòng UTF-8 qua `LineBasedFrameDecoder`, đổi thành String, sau đó dùng `MessageToMessageDecoder<String>` để tạo command. Một dòng `"BATCH"` có thể tạo tối đa 10 command; `"NOOP"` không tạo output.

1. **Nếu client gửi nửa dòng, MessageToMessageDecoder có nên tự giữ String tạm không?** Không. Framing decoder phải tích lũy byte cho tới delimiter; tầng String/object chỉ nhận frame hoàn chỉnh.
2. **Một input tạo hai command cần làm gì?** Thêm cả hai vào `out` theo đúng thứ tự; framework chuyển tiếp từng output.
3. **Vì sao không gọi `ctx.fireChannelRead(command)` trong decode?** Dùng `out.add(command)` để framework quản lý output list và ownership.
4. **Nếu decoder nhận ByteBuf rồi tạo retainedSlice, ai release?** Decoder auto-release input; downstream nhận retained output và phải release theo handler contract.
5. **Nếu decoder nhận một ByteBuf không đúng kiểu generic I thì sao?** Matcher không gọi decode; message được chuyển tiếp nguyên vẹn.
6. **Nếu NOOP không tạo output, có phải tự release String không?** Không cần; String không reference-counted. Nếu input là ByteBuf, framework auto-release theo mặc định.
7. **Nếu parser tạo output ByteBuf rồi phát sinh exception trước khi thêm vào out, cần làm gì?** Release output tạm do decoder vẫn sở hữu.
8. **Nếu batch 100.000 command, điều gì có thể xảy ra?** Allocation và CPU bùng nổ trên EventLoop; phải giới hạn batch/output count và áp dụng backpressure.
9. **Có thể đánh dấu @Sharable cho decoder chỉ vì nó extends MessageToMessageDecoder không?** Không. Phải chứng minh subclass stateless/thread-safe và không giữ dữ liệu per-channel.
10. **MessageToMessageDecoder có thay ByteToMessageDecoder trong TCP stream được không?** Không khi cần cumulate và xác định frame từ byte stream; cần framing decoder trước.

### Checklist thiết kế MessageToMessageDecoder

- [ ] Xác định rõ kiểu input I và vị trí decoder trong pipeline.
- [ ] Có framing phù hợp trước decoder nếu transport là TCP.
- [ ] Phân biệt input được chấp nhận với input bị forward vì không đúng kiểu.
- [ ] Trong decode, phát 0..N output bằng `out.add()`/`out.addAll()`.
- [ ] Không tự gọi `ctx.fireChannelRead()` cho output thông thường bên trong decode.
- [ ] Hiểu auto-release mặc định của input được chấp nhận.
- [ ] Nếu output chia sẻ ByteBuf input, dùng retained view hoặc copy.
- [ ] Release output reference-counted tạm nếu lỗi trước điểm bàn giao.
- [ ] Giới hạn kích thước input và số output mỗi message.
- [ ] Không blocking hoặc làm CPU-heavy work không giới hạn trên EventLoop.
- [ ] Có test zero/one/many outputs, invalid input, rejected type và refcount.
- [ ] Với handler có state, chỉ chia sẻ khi thread-safe đã được chứng minh.

**Ghi nhớ:** `MessageToMessageDecoder<I>` biến đổi **một message đầu vào đã được pipeline chuyển tới** thành **0..N message đầu ra**. Hãy dùng `out.add()` để chuyển output, hiểu input auto-release mặc định và giữ reference hợp lệ nếu output chia sẻ vùng nhớ. Đặt framing TCP ở tầng trước, giới hạn công việc mỗi message và kiểm thử cả đường zero-output, nhiều output, lỗi cùng ownership để pipeline Netty hoạt động ổn định.
