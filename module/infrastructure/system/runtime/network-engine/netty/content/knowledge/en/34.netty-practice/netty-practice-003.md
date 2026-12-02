# Thiết kế giao thức nhị phân có trường độ dài và phiên bản

## Bối cảnh và mục tiêu

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, chúng ta xây dựng client và server mạng bất đồng bộ với Netty, làm việc với `EventLoop`, `Channel`, pipeline, handler, codec và các transport TCP/UDP. Bài thực hành này tập trung vào một nhiệm vụ nền tảng của giao tiếp TCP: xác định ranh giới từng thông điệp khi dữ liệu đến dưới dạng một luồng byte liên tục.

Ta sẽ thiết kế một giao thức nhị phân có header cố định, trường độ dài payload và trường phiên bản; sau đó hiện thực decoder, encoder, quản lý vòng đời `ByteBuf` và kiểm thử bằng `EmbeddedChannel`. Thiết kế cần xử lý được dữ liệu đến từng phần, nhiều frame đến cùng lúc, payload lỗi định dạng và client dùng phiên bản giao thức không được hỗ trợ.

Sau bài học, bạn có thể:

- Giải thích vì sao một lần đọc từ TCP không tương ứng với một thông điệp ứng dụng.
- Thiết kế header có magic, version, message type, flags, request ID và payload length.
- Viết codec Netty an toàn với `ByteToMessageDecoder` và `MessageToByteEncoder`.
- Kiểm soát kích thước frame, byte order và quyền sở hữu bộ nhớ của payload.
- Đưa ra quy tắc tương thích phiên bản và cách xử lý thông điệp không hợp lệ.
- Kiểm thử frame bị chia nhỏ, nhiều frame gộp chung và các trường hợp biên bằng `EmbeddedChannel`.

## 1. TCP truyền luồng byte, không truyền thông điệp

TCP bảo đảm thứ tự byte và cơ chế truyền tin cậy, nhưng không giữ ranh giới của các lần `write()` ở phía gửi. Giả sử client gửi ba lần:

```text
write(frame A)
write(frame B)
write(frame C)
```

Server có thể nhận dữ liệu theo bất kỳ cách chia hợp lệ nào:

```text
Lần đọc 1: [một phần A]
Lần đọc 2: [phần còn lại A + toàn bộ B + một phần C]
Lần đọc 3: [phần còn lại C]
```

Một lần đọc cũng có thể chứa nhiều frame hoàn chỉnh. Vì vậy, các giả định sau đều sai:

- Mỗi lần `channelRead` tương ứng với một thông điệp.
- Một lần `writeAndFlush` ở client sẽ tạo ra đúng một lần đọc ở server.
- Nếu đã đọc được header thì payload chắc chắn cũng đã đến đủ.

Ứng dụng phải tự định nghĩa *framing*: cách xác định byte nào thuộc về một frame và khi nào frame đó đã hoàn chỉnh. Với giao thức này, header chứa độ dài payload. Decoder đọc header, kiểm tra độ dài, chờ đủ payload rồi mới phát một frame sang handler tiếp theo.

## 2. Định dạng frame

Ta dùng một header cố định 16 byte, theo thứ tự byte mạng (big-endian). Trường độ dài chỉ đếm payload, không bao gồm header.

| Offset | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 2 byte | Magic | Giá trị cố định `0x4E54` (ASCII `NT`) để nhận diện giao thức |
| 2 | 1 byte | Version | Phiên bản giao thức; bài này hỗ trợ version `1` |
| 3 | 1 byte | Message type | Loại thông điệp, ví dụ PING, DATA hoặc ERROR |
| 4 | 2 byte | Flags | Các cờ tùy chọn đã được định nghĩa |
| 6 | 2 byte | Reserved | Phải bằng 0 trong version 1 |
| 8 | 4 byte | Request ID | Mã tương quan yêu cầu/phản hồi, số nguyên không dấu |
| 12 | 4 byte | Payload length | Số byte payload, số nguyên không dấu |
| 16 | N byte | Payload | Nội dung của thông điệp |

**Quy tắc của version 1:**

- Header luôn dài 16 byte.
- Mọi số nhiều byte đều dùng big-endian.
- Payload length không bao gồm 16 byte header.
- Payload tối đa là 1 MiB (`1_048_576` byte); do đó frame tối đa là 1 MiB + 16 byte.
- Request ID nằm trong khoảng từ 0 đến `4_294_967_295`.
- Reserved phải bằng 0. Flags chỉ được chứa các bit mà version 1 đã công bố.
- Magic, version hoặc header không hợp lệ là lỗi giao thức. Server có thể trả lỗi nếu còn đủ thông tin an toàn để làm vậy, sau đó đóng kết nối.

Ví dụ một frame có version 1, message type 2, flags 1, request ID 42 và payload gồm ba byte `01 02 03`:

```text
4E 54 | 01 | 02 | 00 01 | 00 00 | 00 00 00 2A | 00 00 00 03 | 01 02 03
magic  version type flags  reserved request ID     payload length  payload
```

Tổng chiều dài frame là 16 + 3 = 19 byte. Decoder chỉ phát frame khi đã có đủ 19 byte. Nếu hiện tại mới có 16 byte header và một byte payload, decoder phải giữ dữ liệu lại để chờ hai byte còn lại.

### Chọn kiểu dữ liệu và byte order

Trường payload length có 32 bit không dấu. Trong Java, `int` là số có dấu, vì vậy hãy đọc trường này bằng `readUnsignedInt()`, nhận kết quả kiểu `long`, kiểm tra giới hạn rồi mới ép kiểu về `int`. Không ép kiểu trước khi kiểm tra: một giá trị lớn có thể biến thành số âm hoặc số nhỏ ngoài ý muốn.

Netty dùng big-endian mặc định cho các thao tác `readShort()`, `readInt()`, `writeShort()` và `writeInt()`. Giao thức vẫn phải ghi rõ byte order để client viết bằng ngôn ngữ khác có thể triển khai giống nhau. Không để mỗi implementation tự chọn byte order.

### Quy ước message type và payload

Có thể bắt đầu với một tập loại thông điệp nhỏ:

| Message type | Tên | Payload |
|---:|---|---|
| `0x01` | PING | Rỗng |
| `0x02` | DATA | Dữ liệu ứng dụng theo schema đã thống nhất |
| `0x7F` | ERROR | Mã lỗi và thông tin lỗi theo schema |

Header chỉ cho biết loại và kích thước thông điệp. Nó không thay thế schema của payload. Ví dụ, nếu payload DATA chứa chuỗi UTF-8, schema phải quy định chuỗi được mã hóa ra sao, có trường độ dài riêng hay không, giới hạn số byte và cách xử lý chuỗi không hợp lệ. Không dùng độ dài ký tự của Java để thay cho độ dài byte UTF-8.

## 3. Biểu diễn frame và quyền sở hữu ByteBuf

Decoder sẽ tạo một slice của buffer đầu vào để tránh sao chép payload. Slice này cần giữ một tham chiếu độc lập đến vùng nhớ gốc, vì vậy ta dùng `readRetainedSlice()`. Đối tượng frame nên tham gia cơ chế reference counting của Netty.

```java
import io.netty.buffer.ByteBuf;
import io.netty.handler.codec.DefaultByteBufHolder;

public final class ProtocolFrame extends DefaultByteBufHolder {
    private final int version;
    private final int messageType;
    private final int flags;
    private final long requestId;

    public ProtocolFrame(
            int version,
            int messageType,
            int flags,
            long requestId,
            ByteBuf payload) {
        super(payload);
        this.version = version;
        this.messageType = messageType;
        this.flags = flags;
        this.requestId = requestId;
    }

    public int version() {
        return version;
    }

    public int messageType() {
        return messageType;
    }

    public int flags() {
        return flags;
    }

    public long requestId() {
        return requestId;
    }

    @Override
    public ProtocolFrame replace(ByteBuf content) {
        return new ProtocolFrame(
                version, messageType, flags, requestId, content);
    }
}
```

`DefaultByteBufHolder` chuyển các thao tác reference counting sang payload. Khi frame được giữ lại, giải phóng hoặc sao chép, vòng đời của nội dung được quản lý cùng frame. Đây là cách phù hợp hơn việc bọc một `ByteBuf` trong POJO không có cơ chế giải phóng rõ ràng.

## 4. Viết decoder với ByteToMessageDecoder

`ByteToMessageDecoder` quản lý buffer tích lũy (cumulation) khi dữ liệu đến qua nhiều lần đọc. Decoder chỉ cần mô tả cách chuyển các byte đã tích lũy thành frame hoàn chỉnh.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0x4E54;
    static final int VERSION_1 = 1;
    static final int HEADER_SIZE = 16;
    static final long MAX_PAYLOAD_LENGTH = 1_048_576L;
    static final int KNOWN_FLAGS = 0x0003;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Chưa có đủ header: chờ lần đọc tiếp theo.
        if (in.readableBytes() < HEADER_SIZE) {
            return;
        }

        in.markReaderIndex();

        int magic = in.readUnsignedShort();
        int version = in.readUnsignedByte();
        int messageType = in.readUnsignedByte();
        int flags = in.readUnsignedShort();
        int reserved = in.readUnsignedShort();
        long requestId = in.readUnsignedInt();
        long payloadLength = in.readUnsignedInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid protocol magic");
        }
        if (version != VERSION_1) {
            throw new CorruptedFrameException(
                    "Unsupported protocol version: " + version);
        }
        if ((flags & ~KNOWN_FLAGS) != 0) {
            throw new CorruptedFrameException("Unknown flag bits");
        }
        if (reserved != 0) {
            throw new CorruptedFrameException("Reserved field must be zero");
        }
        if (payloadLength > MAX_PAYLOAD_LENGTH) {
            throw new CorruptedFrameException("Payload is too large");
        }

        // Sau khi đọc header, readableBytes() chỉ còn phần payload.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Slice được retain để frame sở hữu một reference riêng.
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);
        out.add(new ProtocolFrame(
                version, messageType, flags, requestId, payload));
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        // Khi kết nối đóng, xử lý hết frame hoàn chỉnh còn lại.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            // Còn byte nhưng không thể tạo thêm frame: dữ liệu cuối luồng
            // là một header hoặc payload bị cắt cụt.
            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                        "Connection closed with an incomplete frame");
            }
        }
    }
}
```

Có bốn điểm cần chú ý:

1. **Chưa đủ header thì không đọc gì.** Decoder trả về để Netty tích lũy thêm byte.
2. **Đánh dấu reader index trước khi đọc header.** Nếu header hợp lệ nhưng payload chưa đến đủ, `resetReaderIndex()` đưa con trỏ về đầu frame. Lần decode tiếp theo sẽ đọc lại cùng header và kiểm tra payload.
3. **Kiểm tra độ dài trước khi ép kiểu hoặc tạo slice.** Giá trị được đọc thành `long`, so với giới hạn 1 MiB, rồi mới ép về `int`. Decoder không cấp phát một mảng theo độ dài do client tùy ý gửi.
4. **Phát frame bằng retained slice.** Frame mới sở hữu reference của payload. Handler phía sau phải giải phóng frame đúng cách.

`ByteToMessageDecoder` tiếp tục gọi `decode()` khi còn dữ liệu và lần gọi trước đã tạo tiến triển. Vì thế, một buffer chứa hai frame hoàn chỉnh có thể tạo ra hai message trong cùng một lượt xử lý. Nếu frame thứ hai mới đến một phần, decoder phát frame thứ nhất rồi giữ phần còn lại để chờ.

Trong ví dụ này, magic hoặc version sai sẽ làm decoder ném lỗi. Với TCP, sau một header không hợp lệ, việc quét byte để tìm magic tiếp theo có thể tạo ra cách diễn giải mơ hồ và mở thêm bề mặt tấn công. Chính sách đơn giản, dễ kiểm soát là ghi nhận lỗi giao thức và đóng kết nối.

## 5. Viết encoder với MessageToByteEncoder

Encoder tạo header theo đúng thứ tự trường đã công bố, sau đó ghi payload. Cần kiểm tra dữ liệu đầu vào trước khi ghi để server không phát ra frame mà peer không thể xử lý.

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolFrameEncoder
        extends MessageToByteEncoder<ProtocolFrame> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ProtocolFrame frame,
            ByteBuf out) {

        int payloadLength = frame.content().readableBytes();

        if (frame.version() != ProtocolFrameDecoder.VERSION_1) {
            throw new EncoderException("Unsupported protocol version");
        }
        if (frame.messageType() < 0 || frame.messageType() > 0xFF) {
            throw new EncoderException("Invalid message type");
        }
        if (frame.flags() < 0
                || (frame.flags() & ~ProtocolFrameDecoder.KNOWN_FLAGS) != 0) {
            throw new EncoderException("Invalid flags");
        }
        if (frame.requestId() < 0 || frame.requestId() > 0xFFFF_FFFFL) {
            throw new EncoderException("Request ID is out of range");
        }
        if (payloadLength > ProtocolFrameDecoder.MAX_PAYLOAD_LENGTH) {
            throw new EncoderException("Payload is too large");
        }

        out.writeShort(ProtocolFrameDecoder.MAGIC);
        out.writeByte(frame.version());
        out.writeByte(frame.messageType());
        out.writeShort(frame.flags());
        out.writeShort(0); // Reserved phải bằng 0 trong version 1.
        out.writeInt((int) frame.requestId());
        out.writeInt(payloadLength);
        out.writeBytes(
                frame.content(),
                frame.content().readerIndex(),
                payloadLength);
    }
}
```

Request ID được kiểm tra nằm trong miền số nguyên không dấu 32 bit trước khi chuyển thành `int`. Payload length lấy từ số byte đang đọc được của payload, không lấy từ một giá trị độ dài do caller truyền riêng. Cách này tránh tình trạng header khai báo một kích thước nhưng encoder lại ghi số byte khác.

`MessageToByteEncoder` quản lý message đầu vào theo cơ chế reference counting của Netty và giải phóng frame sau khi encode. Vì vậy, sau khi gọi `writeAndFlush(frame)`, caller không được tiếp tục sử dụng payload như thể mình vẫn sở hữu reference đó. Nếu cần dùng tiếp, phải giữ thêm reference trước khi chuyển quyền sở hữu.

## 6. Ghép codec vào pipeline và xử lý ownership

Có thể đăng ký codec cùng handler nghiệp vụ như sau:

```java
channel.pipeline()
        .addLast("frameDecoder", new ProtocolFrameDecoder())
        .addLast("frameEncoder", new ProtocolFrameEncoder())
        .addLast("commandHandler", new CommandHandler());
```

Với inbound event, handler chạy theo thứ tự từ đầu pipeline đến cuối: decoder chuyển byte thành `ProtocolFrame`, rồi handler nghiệp vụ xử lý frame. Với outbound write, Netty đi ngược từ handler gọi write về phía đầu pipeline, vì vậy encoder nằm trước handler nghiệp vụ vẫn nhận được frame để chuyển thành byte.

Nếu handler kế thừa `SimpleChannelInboundHandler<ProtocolFrame>`, Netty tự giải phóng message sau khi `channelRead0()` kết thúc. Nếu handler kế thừa `ChannelInboundHandlerAdapter`, handler phải tự giải phóng message, thường bằng `ReferenceCountUtil.release(msg)` trong khối `finally` khi không chuyển quyền sở hữu cho handler khác.

Ví dụ echo lại chính frame nhận được trong `SimpleChannelInboundHandler`:

```java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx,
        ProtocolFrame frame) {

    // retain() tạo thêm một reference cho thao tác outbound.
    // Handler hiện tại vẫn tự giải phóng reference inbound khi method kết thúc.
    ctx.writeAndFlush(frame.retain());
}
```

Nếu bỏ `retain()`, reference inbound có thể bị handler giải phóng trước khi thao tác outbound hoàn tất. Ngược lại, nếu gọi `retain()` nhưng không chuyển frame cho nơi khác hoặc không giải phóng reference mới, ứng dụng sẽ rò rỉ bộ nhớ. Hãy xác định rõ mỗi nhánh xử lý đang giữ, chuyển hay giải phóng reference nào.

Không giữ `ByteBuf` lâu trong object dùng chung giữa nhiều EventLoop. Nếu cần chuyển payload sang tác vụ chạy ở executor khác, hãy xác định quyền sở hữu trước khi submit và bảo đảm tác vụ luôn giải phóng reference, kể cả khi bị hủy hoặc ném exception. Công việc parse nặng có thể được offload sang executor có giới hạn; không chặn EventLoop bằng I/O đồng bộ, truy vấn cơ sở dữ liệu hoặc thao tác CPU kéo dài.

## 7. Thiết kế versioning để giao thức có thể tiến hóa

Trường version chỉ hữu ích khi có chính sách tương thích rõ ràng. Trong thiết kế này, header 16 byte là envelope ổn định; version xác định cách diễn giải message type, flags và payload. Version 1 hiện được decoder hỗ trợ.

Một số nguyên tắc thực tế:

- **Giữ ổn định envelope.** Nếu các version tiếp theo vẫn dùng cùng header 16 byte, decoder có thể đọc độ dài frame trước khi chuyển payload cho parser tương ứng. Nếu thay đổi cấu trúc envelope, cần một cơ chế nhận diện phiên bản/header mới được thiết kế từ đầu; không tự ý đổi offset của trường length.
- **Không đổi nghĩa trường đã công bố.** Không tái sử dụng message type hoặc flag cũ cho ý nghĩa khác. Một client cũ có thể hiểu nhầm dữ liệu mới là lệnh cũ.
- **Ưu tiên mở rộng có thể bỏ qua.** Nếu payload dùng cấu trúc TLV (type, length, value), parser có thể bỏ qua trường tùy chọn chưa biết bằng cách kiểm tra length rồi nhảy qua đúng số byte. Trường bắt buộc chưa biết phải khiến thông điệp bị từ chối.
- **Giữ reserved bằng 0 trong version 1.** Chỉ gán ý nghĩa cho các bit hoặc trường reserved trong một version mới đã được công bố. Không tự diễn giải giá trị khác 0 theo phỏng đoán.
- **Quy định hành vi với version chưa hỗ trợ.** Server có thể trả thông điệp ERROR nếu envelope đủ tin cậy để tạo phản hồi; nếu không, đóng kết nối. Không âm thầm diễn giải payload của version lạ bằng parser version 1.
- **Có kế hoạch triển khai hai chiều.** Trước khi phát hành version mới, kiểm tra ma trận client/server cũ và mới. Một thông điệp handshake có thể trao đổi danh sách version hỗ trợ; quy tắc chọn version phải xác định và tránh hạ cấp âm thầm.

Một cách triển khai gọn là giữ decoder envelope chung, sau đó chuyển frame đến parser theo version:

```java
switch (frame.version()) {
    case 1 -> version1Handler.handle(frame);
    // Chỉ thêm case khi đã có parser và chính sách tương thích tương ứng.
    default -> rejectUnsupportedVersion(frame);
}
```

Trong bài thực hành, decoder từ chối version khác 1 ngay ở lớp framing. Khi hệ thống cần hỗ trợ nhiều version đồng thời, có thể chuyển việc kiểm tra version sang bước dispatch sau khi đã đọc được header chung và xác định frame đầy đủ. Dù chọn cách nào, giới hạn độ dài và tính hợp lệ của header vẫn phải được kiểm tra trước khi xử lý payload.

## 8. Giới hạn tài nguyên và xử lý lỗi

Trường length do peer gửi là dữ liệu không đáng tin cậy. Một decoder thiếu giới hạn có thể bị buộc tích lũy lượng dữ liệu rất lớn, giữ bộ nhớ trên nhiều kết nối hoặc thực hiện phép tính tràn số. Hãy áp dụng các nguyên tắc sau:

- **Giới hạn payload ở lớp framing.** Giới hạn 1 MiB trong ví dụ là quyết định của giao thức; chọn giá trị thực tế theo loại dữ liệu và ngân sách bộ nhớ của dịch vụ.
- **Dùng phép tính đủ rộng.** Tính tổng độ dài bằng `long` nếu cần cộng header và payload. Chỉ ép về `int` sau khi đã chứng minh giá trị nằm trong miền hợp lệ.
- **Không cấp phát trước theo length chưa kiểm tra.** Chờ dữ liệu đến trong cumulation của Netty; chỉ tạo retained slice sau khi frame hoàn chỉnh và độ dài đã được xác thực.
- **Xử lý frame bị cắt cụt.** Nếu peer đóng kết nối giữa header hoặc payload, coi đó là frame không hoàn chỉnh. Không chuyển phần byte còn lại cho handler nghiệp vụ.
- **Đặt timeout phù hợp.** Giới hạn thời gian một frame được gửi dở dang và thời gian kết nối không hoạt động để tránh peer giữ tài nguyên vô thời hạn.
- **Giới hạn tải ở các lớp khác.** Giới hạn số kết nối, tốc độ gửi thông điệp, số tác vụ đang chờ và kích thước dữ liệu sau giải nén. Giới hạn frame không tự bảo vệ các lớp này.
- **Kiểm tra payload theo schema.** Với trường con có length, xác nhận số byte còn lại trước mỗi lần đọc. Nếu có nén, phải giới hạn cả kích thước sau giải nén và tỷ lệ nén.
- **Dùng TLS khi cần bảo mật đường truyền.** Framing không cung cấp mã hóa, xác thực peer hay tính toàn vẹn mật mã. TLS nên được cấu hình ở pipeline phù hợp với mô hình kết nối.
- **Ghi log có chọn lọc.** Ghi loại lỗi, version, message type, kích thước và request ID khi có thể; tránh ghi payload nhạy cảm. Theo dõi số frame sai, frame quá lớn, version không hỗ trợ, kích thước frame và số lần đóng kết nối do lỗi giao thức.

Một lỗi header thường không thể phục hồi an toàn vì decoder không còn biết ranh giới frame. Chính sách đóng kết nối giúp tránh tiếp tục diễn giải các byte sai lệch. Với lỗi ở payload mà ranh giới frame vẫn đáng tin cậy, ứng dụng có thể trả lỗi cho request tương ứng và tiếp tục kết nối nếu schema quy định rõ hành vi đó.

## 9. Kiểm thử bằng EmbeddedChannel

`EmbeddedChannel` cho phép chạy pipeline Netty trong bộ nhớ, không cần mở socket. Đây là cách kiểm tra codec nhanh và xác định được hành vi với từng chuỗi byte.

### Kiểm thử payload đến thành nhiều phần

Ví dụ sau tạo một frame có payload hai byte rồi chia buffer ngay sau byte payload đầu tiên:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFrameDecoderTest {
    @Test
    void waitsUntilTheWholePayloadArrives() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf wire = Unpooled.buffer();
        wire.writeShort(ProtocolFrameDecoder.MAGIC);
        wire.writeByte(1);       // version
        wire.writeByte(2);       // message type DATA
        wire.writeShort(0);      // flags
        wire.writeShort(0);      // reserved
        wire.writeInt(42);       // request ID
        wire.writeInt(2);        // payload length
        wire.writeByte(0x11);
        wire.writeByte(0x22);

        ByteBuf firstPart =
                wire.readRetainedSlice(ProtocolFrameDecoder.HEADER_SIZE + 1);
        ByteBuf secondPart = wire.readRetainedSlice(wire.readableBytes());
        wire.release();

        try {
            assertFalse(channel.writeInbound(firstPart));
            assertNull(channel.readInbound());

            assertTrue(channel.writeInbound(secondPart));
            ProtocolFrame decoded = channel.readInbound();

            assertNotNull(decoded);
            try {
                assertEquals(1, decoded.version());
                assertEquals(2, decoded.messageType());
                assertEquals(42L, decoded.requestId());
                assertEquals(0x11, decoded.content().readUnsignedByte());
                assertEquals(0x22, decoded.content().readUnsignedByte());
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Lần ghi đầu chỉ có header và một byte payload nên không được phát frame. Sau lần ghi thứ hai, decoder có đủ dữ liệu và phát đúng một `ProtocolFrame`. Test này kiểm tra cả việc reset reader index lẫn khả năng tích lũy dữ liệu.

### Các trường hợp cần có trong bộ test

| Trường hợp | Dữ liệu đầu vào | Kết quả mong đợi |
|---|---|---|
| Header bị chia nhỏ | Gửi ít hơn 16 byte, rồi gửi phần còn lại | Chưa phát frame ở lần đầu; phát khi đủ header và payload |
| Payload bị chia nhỏ | Header đầy đủ nhưng payload mới đến một phần | Chờ dữ liệu tiếp theo, không phát frame sớm |
| Nhiều frame liền nhau | Hai hoặc nhiều frame hoàn chỉnh trong cùng buffer | Phát đúng số frame, đúng thứ tự |
| Payload rỗng | Payload length bằng 0 | Phát frame ngay sau khi có đủ header |
| Magic sai | Magic khác `0x4E54` | Báo lỗi giao thức |
| Version không hỗ trợ | Version khác 1 | Từ chối theo chính sách version |
| Payload quá lớn | Length lớn hơn 1 MiB | Từ chối ngay sau khi đọc header |
| Flags/reserved sai | Có bit chưa biết hoặc reserved khác 0 | Từ chối frame version 1 |
| EOF giữa frame | Đóng channel khi header hoặc payload chưa đủ | Báo frame bị cắt cụt |
| Encode rồi decode | Encode frame hợp lệ, đưa byte qua decoder | Các trường header và payload giữ nguyên |

Ngoài decoder test, hãy kiểm thử encoder độc lập: tạo `ProtocolFrame`, gọi `writeOutbound()`, lấy `ByteBuf` từ `readOutbound()`, rồi kiểm tra magic, version, request ID, payload length và payload. Sau đó đưa buffer đã encode vào một `EmbeddedChannel` có decoder để kiểm tra round-trip.

Khi đọc message từ `EmbeddedChannel`, test phải giải phóng các frame và buffer đã lấy ra. Cuối test, gọi `finishAndReleaseAll()` để giải phóng message còn nằm trong channel. Nếu test mong đợi decoder ném lỗi, vẫn phải hoàn tất việc dọn dẹp channel trong `finally`.

## 10. Khi nào dùng LengthFieldBasedFrameDecoder

Netty có sẵn `LengthFieldBasedFrameDecoder` cho giao thức có trường độ dài ở vị trí cố định. Với header 16 byte ở trên, length field bắt đầu tại offset 12 và dài 4 byte. Vì trường này chỉ đếm payload, tổng frame bằng 16 + payload length:

```java
int maxFrameLength =
        ProtocolFrameDecoder.HEADER_SIZE
        + (int) ProtocolFrameDecoder.MAX_PAYLOAD_LENGTH;

LengthFieldBasedFrameDecoder frameDecoder =
        new LengthFieldBasedFrameDecoder(
                maxFrameLength,
                12,  // lengthFieldOffset
                4,   // lengthFieldLength
                0,   // lengthAdjustment
                0    // initialBytesToStrip
        );
```

Công thức của decoder là:

```text
frameLength = lengthFieldValue + lengthAdjustment + lengthFieldEndOffset
```

Ở đây `lengthFieldEndOffset = 12 + 4 = 16`, nên `lengthAdjustment = 0` cho kết quả 16 + payload length. Đặt `initialBytesToStrip = 0` để handler kế tiếp nhận toàn bộ frame, bao gồm header.

Decoder có sẵn giúp giảm lượng code framing, nhưng handler tiếp theo vẫn phải kiểm tra magic, version, flags, reserved và schema payload. Nó cũng chỉ có thể đánh giá các trường header khác sau khi đã tích lũy đủ frame. Custom `ByteToMessageDecoder` phù hợp khi cần kiểm tra header sớm, quy tắc lỗi riêng hoặc logic framing phức tạp. Chọn một cơ chế framing làm chủ quyền đọc byte; không đặt hai decoder cùng cố đọc và diễn giải một header.

## 11. Quy trình triển khai trong một dịch vụ thực tế

Khi đưa giao thức vào client/server, triển khai theo thứ tự có thể kiểm chứng:

1. Viết đặc tả wire format: offset, kích thước, byte order, miền giá trị, giới hạn payload, message type và schema payload.
2. Viết encoder và decoder độc lập; dùng cùng bộ hằng số và kiểm tra biên.
3. Thêm test cho frame phân mảnh, frame gộp, payload rỗng, length sai, version lạ và EOF giữa frame.
4. Đăng ký codec vào pipeline TCP; xác định rõ handler nào sở hữu và giải phóng từng message.
5. Thêm timeout, giới hạn kết nối, giới hạn tốc độ và metric cho lỗi framing.
6. Kiểm tra client/server theo ma trận phiên bản trước khi phát hành thay đổi schema.
7. Chạy thử với dữ liệu thực tế có kích thước nhỏ, sát giới hạn và gần giới hạn tối đa; quan sát bộ nhớ và độ trễ EventLoop.

Khi debug, log request ID và metadata của frame giúp nối sự kiện giữa client và server. Nếu cần xem payload, dùng dữ liệu thử không nhạy cảm và giới hạn kích thước log. Không dump toàn bộ buffer của mọi kết nối trong môi trường production vì việc đó vừa tốn tài nguyên vừa có thể làm lộ dữ liệu.

## 12. Tổng kết kiến thức cần nắm

Một giao thức TCP có trường độ dài phải giải quyết đồng thời ba việc: xác định ranh giới frame, kiểm soát dữ liệu không đáng tin cậy và quản lý vòng đời bộ nhớ. Header cố định giúp decoder tìm được payload length tại một offset đã biết; version và message type giúp diễn giải payload theo hợp đồng rõ ràng; giới hạn kích thước ngăn peer yêu cầu tích lũy tài nguyên vô hạn.

Trong Netty, `ByteToMessageDecoder` xử lý dữ liệu phân mảnh và nhiều frame trong một buffer, còn `MessageToByteEncoder` chuyển frame thành byte theo đúng wire format. Dùng retained slice để tránh sao chép payload đồng thời phải quản lý reference count chính xác. Cuối cùng, `EmbeddedChannel` cung cấp môi trường kiểm thử cho các tình huống framing mà kiểm thử bằng một kết nối bình thường rất dễ bỏ sót.
