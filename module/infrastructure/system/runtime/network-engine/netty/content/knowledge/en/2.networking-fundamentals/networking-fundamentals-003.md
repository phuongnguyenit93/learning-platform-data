# Phân mảnh, gộp dữ liệu và cách đọc không trùng với cách gửi

## 1. Tình huống mở đầu: gửi hai lần, nhận một lần hoặc nhiều lần

Giả sử một TCP client gửi hai thông điệp liên tiếp:

```text
Lần gửi 1: "HELLO\n"
Lần gửi 2: "WORLD\n"
```

Nhiều người mới lập trình mạng kỳ vọng server gọi hàm đọc hai lần và mỗi lần nhận đúng một chuỗi tương ứng. **TCP không cung cấp cam kết đó.** Server có thể quan sát một trong nhiều cách chia dữ liệu dưới đây:

| Cách server đọc được | Nội dung mỗi lần đọc | Thông điệp logic cần khôi phục |
| --- | --- | --- |
| Đúng theo trực giác | `"HELLO\n"`, rồi `"WORLD\n"` | `HELLO` và `WORLD` |
| Bị chia nhỏ | `"HE"`, `"LLO\nWOR"`, `"LD\n"` | `HELLO` và `WORLD` |
| Bị gộp | `"HELLO\nWORLD\n"` | `HELLO` và `WORLD` |
| Vừa chia vừa gộp | `"HELLO\nWO"`, `"RLD\n"` | `HELLO` và `WORLD` |

Nếu kết nối truyền thành công, **thứ tự các byte trong luồng TCP được giữ nguyên**. Thứ không được bảo toàn là ranh giới giữa các lần ứng dụng gửi dữ liệu. Vì vậy, một lượt gọi `read()` hoặc một sự kiện `channelRead()` chỉ cho biết có **một lượng byte hiện đang sẵn có**, không cho biết đã có trọn một thông điệp nghiệp vụ.

Hiện tượng này thường được gọi là **TCP packet fragmentation** hoặc **sticky packets** trong tài liệu thực hành. Cách gọi đó có thể gây hiểu nhầm: ở tầng ứng dụng, vấn đề cốt lõi là **một luồng byte không chứa ranh giới thông điệp**. Đây là đặc tính đúng của TCP, không phải lỗi của Netty hay hệ điều hành.

Bài học thuộc chương **Nền tảng mạng** của học phần `RUNTIME_NETWORK_ENGINE_NETTY`. Khi viết client/server bất đồng bộ, bạn cần giải quyết vấn đề này trước khi triển khai codec, pipeline handler, quản lý `ByteBuf`, backpressure, TLS hoặc kiểm thử bằng `EmbeddedChannel`.

## 2. Phân biệt byte stream, lần gửi, TCP segment và lần đọc

### 2.1. Năm đơn vị dễ bị đánh đồng

| Khái niệm | Thuộc tầng nào? | Ranh giới có ý nghĩa gì? |
| --- | --- | --- |
| **Message** | Giao thức ứng dụng | Đơn vị có ý nghĩa như một bản tin đặt hàng, frame chat hoặc lệnh `PING` |
| **Ứng dụng gọi write** | Java/Netty | Một lần yêu cầu gửi; có thể chứa nhiều message hoặc chỉ một phần message |
| **TCP byte stream** | Transport | Dãy byte có thứ tự; không mang ranh giới `write`/message |
| **TCP segment** | TCP/IP | Đơn vị vận chuyển theo cơ chế TCP; có thể bị chia/gộp độc lập với message |
| **Ứng dụng gọi read / nhận channelRead** | Java/Netty | Số byte được cung cấp cho lần xử lý hiện tại; có thể nằm giữa message |

```mermaid
flowchart TB
    A["Ứng dụng gửi<br/>write('HELLO\\n') rồi write('WORLD\\n')"]
    B["Luồng TCP có thứ tự<br/>H E L L O \\n W O R L D \\n"]
    C1["read #1: HE"]
    C2["read #2: LLO\\nWOR"]
    C3["read #3: LD\\n"]
    D["Framing decoder<br/>giữ byte chưa đủ, tách theo \\n"]
    E1["Message: HELLO"]
    E2["Message: WORLD"]
    A --> B
    B --> C1
    B --> C2
    B --> C3
    C1 --> D
    C2 --> D
    C3 --> D
    D --> E1
    D --> E2
```

Sơ đồ mô tả **một** cách đọc có thể xảy ra. Dữ liệu hoàn toàn có thể tới thành hai, ba, bốn hoặc một lượt đọc; giải mã đúng thì kết quả nghiệp vụ vẫn phải giống nhau.

### 2.2. Vì sao có chia nhỏ hoặc gộp?

Nhiều yếu tố quyết định lượng byte sẵn có khi chương trình đọc:

- Ứng dụng gửi thực hiện bao nhiêu lần `write`, mỗi lần gửi bao nhiêu byte và có thao tác `flush` khi nào.
- TCP và kernel quản lý send buffer/receive buffer, số byte có thể gửi, cửa sổ nhận và điều tiết tắc nghẽn.
- Đường truyền có MTU, độ trễ, mất gói, truyền lại; hệ điều hành/card mạng có thể hỗ trợ các cơ chế như segmentation/coalescing offload.
- Luồng nhận được hệ điều hành lập lịch khi nào, buffer đọc có kích thước bao nhiêu, event loop xử lý các lượt đọc ra sao.
- Nếu có TLS, các record TLS còn có thể được đọc thành những đoạn khác ranh giới lời gọi `read()` và khác ranh giới message ứng dụng.

**Không thể suy luận “client gọi write hai lần, nên server sẽ nhận hai lần”.** Cũng không thể dùng việc xem số TCP segment trong packet capture để chứng minh số lần callback của ứng dụng sẽ bằng số segment.

### 2.3. Phân mảnh TCP ở tầng ứng dụng khác phân mảnh IP

Có hai khái niệm khác nhau:

- **Dữ liệu ứng dụng bị chia qua nhiều lần đọc TCP:** vấn đề xuất hiện cả trên mạng bình thường, kể cả khi không có IP fragmentation. Chỉ cần server đọc khi một phần byte đang sẵn có là đủ.
- **IP fragmentation:** một gói IP phải chia thành nhiều mảnh để đi qua đường có giới hạn MTU; việc phân mảnh, lắp lại hoặc loại bỏ mảnh là trách nhiệm của ngăn xếp IP.

Ngay cả khi không có IP fragmentation, TCP vẫn là byte stream. Vì vậy không thể chữa lỗi đọc thiếu frame bằng cách chỉ điều chỉnh MTU.

## 3. Ba bất biến cần nắm khi lập trình TCP

**Bất biến 1 — TCP giữ thứ tự byte, không giữ thông điệp.** Nếu gửi thành công byte `A B C D` trên cùng một luồng, bên nhận nhìn thấy chúng theo thứ tự đó. Giao thức ứng dụng phải xác định đâu là điểm kết thúc một message.

**Bất biến 2 — Một lượt đọc có thể có 0, một phần, một hoặc nhiều message.** Với API non-blocking, có thời điểm chưa đọc được thêm byte. Trong Netty, một sự kiện `channelRead` có thể cung cấp các byte chưa đủ tạo một frame, hoặc đủ nhiều frame.

**Bất biến 3 — Một lần ghi không đồng nghĩa đã đến hoặc đã được xử lý.** `writeAndFlush()` đưa dữ liệu vào đường ghi bất đồng bộ và trả về `ChannelFuture`. Khi future thành công, không nên suy ra ứng dụng phía nhận đã giải mã hay xử lý message thành công. Nếu cần bằng chứng xử lý, giao thức phải có ACK nghiệp vụ và quy tắc timeout/retry.

Do đó, cách viết sau **không an toàn** nếu kỳ vọng mỗi `ByteBuf` nhận được là một bản tin:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ByteBuf bytes = (ByteBuf) msg;
    try {
        // Sai nếu giao thức không định nghĩa ranh giới trùng
        // với mỗi lần channelRead().
        processMessage(bytes.toString(StandardCharsets.UTF_8));
    } finally {
        bytes.release();
    }
}
```

Nếu client gửi `"LOGIN\n"` mà Netty nhận `"LOG"` và `"IN\n"` riêng biệt, hàm `processMessage` bị gọi với dữ liệu chưa hoàn chỉnh. Nếu Netty nhận `"LOGIN\nPING\n"` cùng lúc, hàm lại nhận hai lệnh bị nối liền. Giải pháp là **đóng khung thông điệp (framing)** trước khi giải mã và xử lý nghiệp vụ.

## 4. Framing: biến luồng byte thành các message có ranh giới

Giao thức ứng dụng phải xác định quy tắc để một decoder biết khi nào đã nhận đủ message và bắt đầu message tiếp theo.

| Kỹ thuật | Quy tắc | Phù hợp | Giới hạn cần lưu ý |
| --- | --- | --- | --- |
| Độ dài cố định | Mỗi message chính xác `N` byte | Bản ghi nhị phân có cấu trúc cố định | Lãng phí chỗ khi dữ liệu có độ dài biến đổi |
| Ký tự phân cách | Kết thúc bằng byte/chuỗi phân cách như `\n` | Lệnh dòng, giao thức văn bản đơn giản | Cần escape nếu delimiter có thể xuất hiện trong payload; đặt giới hạn độ dài |
| Tiền tố độ dài | Header chứa số byte của payload, sau đó là payload | Giao thức nhị phân, bản tin có độ dài biến đổi | Phải thống nhất endianness, ý nghĩa length và giới hạn tối đa |
| Cấu trúc giao thức tự mô tả | Parser dựa vào header, trường/độ dài, chunking, trạng thái | HTTP và các giao thức phức tạp | Parser cần xử lý trạng thái, dữ liệu chưa đầy đủ và đầu vào sai |

Đặt quy tắc framing ở **cả client lẫn server**. Nếu hai đầu hiểu trường `length` khác nhau, một bên sẽ đọc thiếu byte, còn bên kia có thể đợi mãi hoặc trộn nhiều message.

### 4.1. Ví dụ dùng delimiter

Quy ước: mỗi lệnh là văn bản UTF-8 kết thúc bằng byte LF (`0A`); delimiter không nằm trong nội dung thông điệp. Dữ liệu:

```text
50 49 4E 47 0A 50 4F 4E 47 0A
 P  I  N  G \n  P  O  N  G \n
```

Bất kể TCP chia byte theo cách nào, decoder phải phát ra hai message `PING` và `PONG` khi có đủ delimiter. Nếu chưa thấy `0A`, nó phải giữ dữ liệu tạm. Nếu có hai `0A` trong cùng một lần đọc, nó phải có khả năng phát ra hai message.

Với Netty:

```java
ch.pipeline().addLast(
    new LineBasedFrameDecoder(8192), // Tách dòng, giới hạn độ dài
    new StringDecoder(StandardCharsets.UTF_8),
    new StringEncoder(StandardCharsets.UTF_8),
    new MyLineHandler()              // Nhận String đã đủ một dòng
);
```

`LineBasedFrameDecoder` xử lý LF hoặc CRLF theo quy tắc của decoder và bỏ dấu kết thúc dòng trong frame đầu ra mặc định. Vì vậy, nếu gửi dòng phản hồi thì handler phải chủ động thêm `"\n"` ở cuối trước khi `StringEncoder` mã hóa. Tách frame **trước** khi giải mã UTF-8 còn tránh xử lý sai ký tự đa byte bị chia qua nhiều lượt đọc.

### 4.2. Ví dụ dùng length prefix

Quy ước nhị phân: **4 byte unsigned/signed integer ở dạng big-endian, biểu diễn số byte payload** (trong ứng dụng Java dùng `int` dương và giới hạn độ dài); kế tiếp là đúng số byte payload.

Ví dụ hai message:

```text
Message 1: length = 3, payload = "cat"
00 00 00 03 | 63 61 74

Message 2: length = 2, payload = "OK"
00 00 00 02 | 4F 4B

Luồng TCP:
00 00 00 03 63 61 74 00 00 00 02 4F 4B
```

Decoder thực hiện:

1. Chưa đủ 4 byte header: giữ nguyên dữ liệu, chờ lần đọc tiếp theo.
2. Đủ 4 byte: đọc số byte payload; kiểm tra số không âm/dương theo hợp đồng và ngưỡng tối đa.
3. Chưa đủ `length` byte payload: tiếp tục chờ, không phát message nửa chừng.
4. Đủ payload: phát **đúng một** message, rồi tiếp tục phân tích byte còn lại để lấy message tiếp theo nếu có.
5. Header sai hoặc message quá lớn: từ chối frame theo chính sách lỗi; không tiếp tục cấp phát vô hạn.

Chú ý: số byte UTF-8 **khác** số ký tự Unicode. Ví dụ `"đ"` có hai byte UTF-8 (`C4 91`), dù Java `String.length()` cho biết độ dài theo UTF-16 code unit. Trường `length` phải đếm byte payload thực tế.

## 5. Cơ chế Netty: tích lũy byte, rồi mới phát frame

Netty cung cấp `ByteToMessageDecoder` làm nền tảng cho nhiều framing decoder. Thay vì yêu cầu mỗi `channelRead` có một message hoàn chỉnh, decoder **tích lũy các byte chưa đủ**, cố gắng trích ra nhiều message nếu đã có đủ dữ liệu, và giữ phần dư cho sự kiện tiếp theo.

```mermaid
sequenceDiagram
    participant C as TCP client
    participant N as Netty inbound ByteBuf
    participant D as Framing decoder
    participant H as Handler nghiệp vụ
    C->>N: 00 00
    N->>D: 2 byte đầu header
    Note over D: Chưa đủ 4 byte, chưa phát message
    C->>N: 00 03 63
    N->>D: 2 byte cuối header + "c"
    Note over D: Length = 3, payload mới có 1 byte
    C->>N: 61 74 00 00 00 02 4F 4B
    N->>D: "at" + toàn bộ frame "OK"
    D->>H: Message "cat"
    D->>H: Message "OK"
```

Điểm quan trọng: **decoder phân tích trên dòng byte đã tích lũy**, không phân tích riêng rẽ từng `ByteBuf` như một thông điệp độc lập.

### 5.1. Chọn decoder sẵn có

| Netty decoder | Kiểu giao thức | Cần cấu hình |
| --- | --- | --- |
| `FixedLengthFrameDecoder` | Frame có độ dài không đổi | Độ dài cố định |
| `LineBasedFrameDecoder` | Frame kết thúc dòng | Giới hạn frame, chính sách bỏ delimiter |
| `DelimiterBasedFrameDecoder` | Frame có một hoặc nhiều delimiter | Delimiter và giới hạn frame |
| `LengthFieldBasedFrameDecoder` | Header có trường độ dài | Offset, kích thước trường length, length adjustment, số byte header bỏ đi và giới hạn frame |
| `ByteToMessageDecoder` tự viết | Giao thức phức tạp hoặc đặc biệt | Parser trạng thái, kiểm tra đầu vào, quyền sở hữu buffer |

Không cần tự viết decoder mới nếu decoder sẵn có đã diễn đạt chính xác framing của giao thức.

### 5.2. Cấu hình `LengthFieldBasedFrameDecoder`

Với quy ước `[4 byte length big-endian][payload]` ở trên:

```java
new LengthFieldBasedFrameDecoder(
    4096, // maxFrameLength: tối đa 4096 byte, tính cả header
    0,    // lengthFieldOffset: trường length bắt đầu ở byte số 0
    4,    // lengthFieldLength: trường length dài 4 byte
    0,    // lengthAdjustment: length đã biểu diễn đúng số byte payload
    4     // initialBytesToStrip: bỏ 4 byte header trước khi giao lên trên
);
```

Với các tham số này, decoder đầu ra là `ByteBuf` chứa **payload**, không còn 4 byte header. Giới hạn 4096 byte là giới hạn **toàn frame**; vì header chiếm 4 byte, payload lớn nhất có thể xử lý là **4092 byte**.

**Đừng nhầm ý nghĩa trường length:** có giao thức quy định length là kích thước toàn bộ frame gồm cả header. Khi ấy cần điều chỉnh `lengthAdjustment` và `initialBytesToStrip` tương ứng. Cách gửi và cách decode phải dùng cùng hợp đồng; không đoán từ tên trường.

## 6. Pipeline mẫu: đọc và ghi nhất quán theo một giao thức

Ví dụ sau minh họa cả hai chiều. Inbound: cắt frame theo trường dài 4 byte, chuyển payload UTF-8 thành `String` và xử lý. Outbound: mã hóa `String` thành payload UTF-8, thêm 4 byte length big-endian ở đầu rồi gửi.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.string.StringDecoder;

import java.nio.charset.StandardCharsets;

public final class LengthPrefixedPipeline {
    private static final int MAX_FRAME_BYTES = 4096;
    private static final int HEADER_BYTES = 4;
    private static final int MAX_PAYLOAD_BYTES = MAX_FRAME_BYTES - HEADER_BYTES;

    public static ChannelInitializer<SocketChannel> initializer() {
        return new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                channel.pipeline().addLast(
                    new LengthFieldBasedFrameDecoder(
                        MAX_FRAME_BYTES, 0, HEADER_BYTES, 0, HEADER_BYTES
                    ),
                    new StringDecoder(StandardCharsets.UTF_8),
                    new LengthPrefixedStringEncoder(),
                    new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext ctx, String message) {
                            // Handler chỉ nhận message hoàn chỉnh.
                            ctx.writeAndFlush("ACK:" + message);
                        }

                        @Override
                        public void exceptionCaught(
                                ChannelHandlerContext ctx, Throwable cause) {
                            cause.printStackTrace();
                            ctx.close();
                        }
                    }
                );
            }
        };
    }

    private static final class LengthPrefixedStringEncoder
            extends MessageToByteEncoder<String> {
        @Override
        protected void encode(
                ChannelHandlerContext ctx, String message, ByteBuf out) {
            byte[] payload = message.getBytes(StandardCharsets.UTF_8);
            if (payload.length > MAX_PAYLOAD_BYTES) {
                throw new EncoderException("Payload vuot gioi han");
            }
            out.writeInt(payload.length); // 4 byte big-endian
            out.writeBytes(payload);
        }
    }
}
```

Ở tầng bootstrap server, có thể gán `.childHandler(LengthPrefixedPipeline.initializer())` vào `ServerBootstrap` dùng `NioServerSocketChannel`. Phía client phải dùng encoder và decoder có cùng quy ước, hoặc tự đóng khung byte tương ứng.

Trong ví dụ:

- `LengthFieldBasedFrameDecoder` có thể giữ byte chưa đủ qua nhiều lượt đọc và tách nhiều frame trong một lượt đọc.
- `StringDecoder` chỉ chạy **sau** framing, khi đã có toàn payload của một message.
- `LengthPrefixedStringEncoder` tính số byte UTF-8 thực tế rồi ghi header. Nó cần có mặt trong đường outbound, vì `StringDecoder` không tự tạo length prefix khi ghi.
- Handler xử lý `String` thay vì tự nối `ByteBuf`. `SimpleChannelInboundHandler<String>` hỗ trợ vòng đời message tương ứng; khi làm với `ByteBuf`, cần chú ý thêm reference counting.

Đoạn mã là minh họa pipeline, cần được tích hợp với bootstrap, quản lý vòng đời nhóm event loop và kiểm thử kết nối trong ứng dụng cụ thể.

## 7. Nếu tự viết decoder: cách xử lý dữ liệu chưa đầy đủ

Khi không dùng được decoder có sẵn, có thể kế thừa `ByteToMessageDecoder`. Với giao thức length prefix, quy tắc quan trọng nhất là: **chưa đủ frame thì không tiêu thụ vĩnh viễn header**, hoặc phải giữ trạng thái để tiếp tục parse ở lần sau.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class FourByteLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD_BYTES = 4092;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 4) {
            return; // Chưa đủ header
        }

        in.markReaderIndex();
        int payloadLength = in.readInt();

        if (payloadLength < 0 || payloadLength > MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException("Invalid payload length");
        }

        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex(); // Quay lại trước header để đọc lại sau
            return;
        }

        // Sở hữu một reference đến phần payload đã tách.
        // Handler ở phía sau phải release đúng quy tắc.
        out.add(in.readRetainedSlice(payloadLength));
    }
}
```

Lưu ý kỹ thuật:

- Không đánh dấu `@Sharable` cho `ByteToMessageDecoder`: mỗi channel cần decoder có trạng thái tích lũy riêng.
- `markReaderIndex()`/`resetReaderIndex()` tránh làm mất 4 byte header khi payload chưa đủ.
- `readRetainedSlice()` tạo view có giữ reference tới vùng nhớ; **người nhận ở pipeline phía sau phải quản lý `release()`**. Nếu đổi sang `readBytes(...)` hay cách copy khác, mô hình sở hữu bộ nhớ cũng thay đổi.
- Luôn kiểm tra độ dài trước khi đợi/cấp phát; trong production còn cần quy tắc timeout cho client gửi dở frame, tránh giữ kết nối và buffer vô hạn.
- Phân tích mọi frame có thể có và xử lý byte còn dư. `ByteToMessageDecoder` hỗ trợ gọi `decode` lặp khi có thể tạo thêm message; decoder của ứng dụng phải bảo đảm mỗi lần tiến triển đều tiêu thụ dữ liệu hoặc phát ra kết quả hợp lệ.

## 8. Kiểm thử bằng EmbeddedChannel: cố tình chia và gộp byte

Đừng chỉ kiểm tra trường hợp client gửi đúng nguyên frame trong một lượt. Với Netty, `EmbeddedChannel` giúp đưa byte từng phần vào pipeline và xác nhận decoder cho ra đúng số message.

Ví dụ JUnit 5 kiểm tra **hai frame, nhưng dữ liệu đầu vào được chia làm ba lượt**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthFramingTest {
    @Test
    void decodesPartialAndCoalescedFrames() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(4096, 0, 4, 0, 4)
        );

        try {
            // Header 4 byte của frame "cat" bị tách làm hai lượt.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})
            ));
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 3, 0x63})
            ));

            // Phần cuối "cat" và toàn bộ frame "OK" cùng một lượt.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {
                    0x61, 0x74,
                    0, 0, 0, 2, 0x4f, 0x4b
                })
            ));

            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("cat", first.toString(StandardCharsets.UTF_8));
                assertEquals("OK", second.toString(StandardCharsets.UTF_8));
                assertNull(channel.readInbound());
            } finally {
                if (first != null) first.release();
                if (second != null) second.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

**Điều test chứng minh:** số lượt đưa byte vào (ba) không liên quan trực tiếp tới số message đầu ra (hai). Decoder vẫn khôi phục đúng dữ liệu bất kể chia nhỏ hay gộp.

Các tình huống cần bổ sung khi phát triển hệ thống thật:

| Trường hợp | Mong đợi |
| --- | --- |
| Chỉ nhận 1–3 byte của header 4 byte | Chưa phát message, giữ byte chờ tiếp |
| Header đủ nhưng payload thiếu một byte | Chưa phát message, không làm mất header |
| Hai frame hoàn chỉnh trong một lần `writeInbound` | Phát đúng hai message, giữ thứ tự |
| Một frame kết thúc và header frame sau mới có một phần | Phát frame đầu; giữ header dở cho lần tiếp theo |
| Length âm, quá lớn hoặc frame vượt giới hạn | Báo lỗi/đóng kết nối theo chính sách; không cấp phát vô hạn |
| Dữ liệu UTF-8 nhiều byte bị chia ở ranh giới đọc | Chỉ giải mã `String` sau khi đủ payload |
| Client gửi dở frame rồi đóng kết nối | Xử lý frame thiếu; không gọi nghiệp vụ với message nửa chừng |
| Encoder gửi payload quá giới hạn | Từ chối gửi frame không hợp lệ |
| Pipeline chứa handler tự giữ `ByteBuf` lâu hơn callback | Ownership và `retain`/`release` phải cân bằng |

`EmbeddedChannel` kiểm thử logic decoder trong JVM mà không mở socket thật. Nó không chứng minh hành vi về băng thông, TCP retransmission, MTU hay packet loss của hệ thống mạng; cần thêm kiểm thử tích hợp qua TCP thật.

## 9. Những cách sửa sai thường gặp

### 9.1. “Gọi `read()` đến khi nhận đủ số byte vừa gửi”

Bên nhận **không biết số byte của từng lần `write` bên gửi**, trừ khi giao thức tự cung cấp thông tin. Nếu cố chờ dựa trên giả định sai, có thể treo, ăn nhầm byte của message tiếp theo hoặc đọc quá giới hạn. Hãy đọc đến khi **đủ một frame theo giao thức**, không dựa trên số lượt gửi.

### 9.2. “Bật `TCP_NODELAY` là hết sticky packet”

`TCP_NODELAY` tác động đến thuật toán Nagle và quyết định gửi segment ở tầng TCP. Nó không biến TCP thành message transport và không ràng buộc `read()` theo `write()`. Bật hoặc tắt `TCP_NODELAY` tùy nhu cầu độ trễ và thông lượng; **framing vẫn bắt buộc**.

Tương tự, gọi `flush()` nhiều hơn không tạo ranh giới message ở bên nhận.

### 9.3. “Cứ chuyển mỗi `ByteBuf` thành String rồi nối lại khi thiếu”

Nếu chuyển sang `String` trước khi biết ranh giới byte, dễ giải mã sai ký tự UTF-8 bị tách ở giữa. Nếu dùng một `StringBuilder` tự nối vô hạn và chỉ chờ `\n`, client độc hại có thể gửi hàng gigabyte mà không kết thúc dòng. Hãy giới hạn kích thước frame, giải mã đúng sau framing và đóng kết nối khi quá giới hạn.

### 9.4. “Không thấy message thì gọi `sync()` hoặc `Thread.sleep()` trong handler”

Handler chạy trên `EventLoop`, nơi một luồng có thể phục vụ nhiều channel. Chờ chặn tại đó khiến các kết nối khác bị trì hoãn, trong khi byte tiếp theo có thể chỉ được xử lý khi event loop có cơ hội chạy. Framing decoder cần **trả quyền điều khiển** khi thiếu byte và tiếp tục khi có sự kiện đọc mới.

### 9.5. “Một lần `channelReadComplete` là một message hoàn tất”

`channelReadComplete` báo một đợt xử lý đọc của channel hoàn tất theo cơ chế của Netty; nó **không phải dấu kết thúc message**. Chỉ codec/framing ở tầng ứng dụng có thể quyết định message đã đầy đủ.

### 9.6. “Chỉ cần giới hạn byte trong một lần đọc”

Một frame có thể tích lũy qua rất nhiều lượt đọc. Giới hạn kích thước `ByteBuf` ở từng lần đọc không thay thế **giới hạn tổng frame**. Cần thêm chính sách timeout, buffer quota, giới hạn kết nối và backpressure để tránh giữ byte dở dang quá lâu.

## 10. So sánh với UDP và TLS

### UDP giữ ranh giới datagram

Khác TCP, UDP là giao thức **hướng datagram**. Một lời gọi gửi datagram tương ứng một đơn vị datagram ở phía nhận nếu datagram được giao đến; không có hiện tượng ghép hai datagram thành một stream liên tục như TCP. Với Netty, `DatagramChannel` nhận các `DatagramPacket` chứa nội dung và thông tin địa chỉ nguồn/đích.

Tuy nhiên, UDP có thể mất, trùng, sai thứ tự; datagram có thể bị cắt nếu buffer phía nhận quá nhỏ tùy API và hệ điều hành; còn phân mảnh IP có thể khiến datagram không đến được nếu một mảnh mất. Nếu ứng dụng cần truyền payload lớn và bảo đảm giao hàng, phải lựa chọn cơ chế riêng.

### TLS không tạo ranh giới message ứng dụng

Khi chạy Netty TCP qua TLS với `SslHandler`, TLS xác thực/bảo vệ dữ liệu đường truyền theo cấu hình và giải mã record thành byte cho pipeline ứng dụng. **Ranh giới TLS record không thay thế ranh giới message nghiệp vụ.** Framing decoder vẫn phải có mặt sau tầng giải mã TLS để khôi phục message đúng quy tắc.

## 11. Cách tư duy khi thiết kế và xử lý sự cố

Hãy kiểm tra tuần tự:

1. **Giao thức:** một message bắt đầu/kết thúc ở đâu? Định nghĩa length là số byte hay số ký tự? Bao gồm header không? Endianness nào?
2. **Decoder:** đã tích lũy byte chưa đủ, tách nhiều frame trong một buffer, kiểm tra frame quá dài và xử lý ngắt kết nối giữa chừng chưa?
3. **Pipeline:** framing có đứng trước decode nội dung (UTF-8, JSON, protobuf...) không? Outbound encoder có tạo đúng header mà inbound decoder mong đợi không?
4. **Bộ nhớ:** `ByteBuf` chuyển cho handler nào? Ai chịu trách nhiệm `release()`? Có giữ slice/retained buffer trong queue mà không giới hạn không?
5. **Bất đồng bộ:** handler có làm việc chặn `EventLoop` không? Khi tốc độ đọc/ghi không cân bằng, có điều tiết theo `isWritable()`, giới hạn pending writes và queue ứng dụng không?
6. **Kiểm thử:** đã cố ý chia header, chia payload, gộp hai frame, dùng UTF-8 nhiều byte, gửi header sai và đóng giữa frame chưa?

Trong thực tế, log theo `channelId`, số byte tích lũy, length đọc từ header, số frame giải mã, lỗi frame và độ trễ xử lý giúp xác định tầng gây sự cố. Với dữ liệu nhạy cảm, nên log kích thước, metadata và mã lỗi thay vì ghi nguyên payload.

## 12. Câu hỏi vận dụng

1. Client gọi `writeAndFlush()` ba lần, mỗi lần một message. Server có thể nhận một `channelRead` chứa cả ba không? Vì sao?
2. Server nhận `00 00 00 05 48 45` với giao thức `[4-byte length][payload]`. Decoder đã được phép phát message chưa? Còn thiếu bao nhiêu byte?
3. Tại sao decoder length prefix phải gọi `resetReaderIndex()` nếu đã đọc header nhưng payload chưa đủ?
4. Khi một frame UTF-8 có emoji bị chia thành nhiều lần TCP đọc, nên giải mã UTF-8 trước hay sau khi framing? Giải thích.
5. Vì sao `TCP_NODELAY` và tăng `SO_RCVBUF` không thể thay thế quy tắc framing?
6. Sự khác nhau giữa một TCP segment, một IP fragment và một message ứng dụng là gì?
7. Một thiết bị gửi trường `length = 2_000_000_000` rồi ngừng gửi. Server nên có những rào chắn nào?
8. Có thể kết luận client đã xử lý một lệnh ngay khi `ChannelFuture` của lệnh ghi thành công không? Cần cơ chế nào nếu nghiệp vụ yêu cầu xác nhận?

**Bài tập thực hành:** xây dựng pipeline `[4-byte length][UTF-8 payload]`, kiểm thử bằng `EmbeddedChannel` với ít nhất sáu trường hợp: header thiếu, payload thiếu, hai frame gộp, frame sau bị chia, UTF-8 đa byte, frame vượt giới hạn. Sau đó dùng TCP client thật gửi từng byte của một frame theo nhiều lần và xác minh server chỉ xử lý nghiệp vụ đúng một lần khi message hoàn chỉnh.

## 13. Ghi nhớ

**TCP cung cấp dòng byte, không cung cấp message.** Ranh giới của `write`, TCP segment, `read` và `channelRead` có thể khác hoàn toàn ranh giới message ứng dụng. Phải thiết kế **framing** rõ ràng và cho decoder tích lũy byte chưa đủ, trích nhiều frame khi đủ, kiểm tra kích thước và xử lý lỗi. Netty giúp làm việc đó bằng `ByteToMessageDecoder` và các decoder có sẵn; `EmbeddedChannel` giúp kiểm tra các cách chia/gộp bất lợi mà không cần phụ thuộc vào cách mạng tình cờ phân phối dữ liệu.
