# Thiết kế header với magic, phiên bản, loại và độ dài

## 1. Vì sao protocol cần một header rõ ràng?

Một TCP server chỉ nhận được **luồng byte**. Nó không tự biết byte nào là đầu request, request thuộc phiên bản nào, message biểu diễn lệnh gì hoặc payload dài bao nhiêu. Nếu hai phía không thống nhất format, client có thể gửi byte hợp lệ ở mức TCP nhưng server vẫn giải mã sai hoặc diễn giải một trường thành kích thước cấp phát nguy hiểm.

Một application protocol thường đặt một **header** trước payload để trả lời những câu hỏi cơ bản:

- **Magic:** các byte đầu có nhận diện đúng protocol không?
- **Version:** hai phía đang nói cùng phiên bản wire format không?
- **Type:** đây là request, response, event hay control message nào?
- **Length:** payload có bao nhiêu byte?
- **Flags / Request ID:** có tùy chọn nào được bật và message thuộc giao dịch nào?

Bài học **“Thiết kế header với magic, phiên bản, loại và độ dài”** thuộc chương **Giao thức ứng dụng** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, codec, transport TCP/UDP, quản lý `ByteBuf` và reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Sau bài này, bạn có thể thiết kế wire header có quy tắc byte rõ ràng, validate header trước khi xử lý payload, phân biệt frame incomplete với frame malformed, xây dựng codec Netty theo pipeline, xử lý version/type evolution và kiểm thử protocol bằng dữ liệu nhị phân.

## 2. Một wire format mẫu có header 14 byte

Để các ví dụ nhất quán, ta thiết kế một protocol minh họa tên **NTP/1** (Netty Training Protocol, chỉ là tên trong bài học). Mọi số nhiều byte dùng **big-endian**.

### 2.1. Bố cục header

```text
Offset  Size  Field          Encoding
------  ----  -------------  --------------------------------
0       2     Magic          unsigned 16-bit, value 0xCAFE
2       1     Version        unsigned 8-bit, value 1
3       1     Type           unsigned 8-bit
4       2     Flags          unsigned 16-bit, v1 requires 0
6       4     PayloadLength  unsigned 32-bit, number of bytes
10      4     RequestId      32-bit opaque bit pattern
------  ----  -------------
        14    Header total

Frame = Header[14 bytes] + Payload[PayloadLength bytes]
```

Các loại message phiên bản 1:

| Type | Tên | Ý nghĩa minh họa |
| ---: | --- | --- |
| 1 | PING | Client kiểm tra server còn phản hồi. |
| 2 | DATA | Request mang dữ liệu. |
| 3 | ACK | Xác nhận ở tầng ứng dụng. |
| 4 | ERROR | Phản hồi lỗi protocol/nghiệp vụ. |

Trong v1, flags phải bằng 0. Quy tắc này làm rõ rằng bit chưa được định nghĩa không được tự ý bật. Request ID là 4 byte trên wire; trong Java ta lưu bit pattern đó bằng `int`, kể cả khi giá trị biểu diễn có dấu âm. Payload có thể rỗng, nhưng từng message type có thể đặt thêm ràng buộc nghiệp vụ riêng.

### 2.2. Ví dụ frame

Một PING có request ID `0x01020304` và payload rỗng:

```text
CA FE  01  01  00 00  00 00 00 00  01 02 03 04
|magic| ver type flags | payload len | request id |
  2     1    1    2          4             4
                         Header = 14 bytes
                         Payload = 0 bytes
```

Một DATA có payload ba byte `68 69 21` (`hi!`) và request ID 42:

```text
CA FE  01  02  00 00  00 00 00 03  00 00 00 2A  68 69 21
|magic| ver type flags | length=3   | requestId=42 | payload |
```

Header luôn dài 14 byte trong phiên bản này; tổng frame dài `14 + payloadLength` byte.

## 3. Ý nghĩa và trách nhiệm của từng trường

### 3.1. Magic: nhận diện protocol

Magic là một chuỗi byte cố định ở đầu frame, ví dụ `CA FE`. Nó giúp parser phát hiện:

- Client gửi nhầm protocol hoặc kết nối nhầm port.
- Hai bên không thống nhất framing.
- Byte stream bắt đầu tại một vị trí không mong đợi do lỗi upstream.
- Dữ liệu đầu vào không tuân theo format đã công bố.

Magic **không phải** cơ chế xác thực, mã hóa hoặc chống giả mạo. Một client bất kỳ có thể gửi đúng hai byte magic. Không dùng magic thay cho TLS, authentication, authorization hay integrity protection.

Nếu magic sai, policy an toàn mặc định thường là báo protocol error và đóng connection. Việc tìm kiếm magic tiếp theo để “tự đồng bộ lại” chỉ nên làm khi protocol có quy tắc resynchronization được thiết kế kỹ, có checksum/sequence và giới hạn quét. Tìm magic ngẫu nhiên trong payload có thể nhận nhầm dữ liệu người dùng thành header và tạo thêm bề mặt DoS.

### 3.2. Version: định nghĩa cách diễn giải các byte

Version cho biết receiver phải dùng schema nào để đọc header và payload. Trong ví dụ này:

- Version `1` được hỗ trợ.
- Version khác bị từ chối trước khi diễn giải payload.
- Không tự bỏ qua trường chưa hiểu hoặc đoán schema tương thích.

Versioning cần có chính sách cụ thể:

| Thay đổi | Có thể tương thích v1 không? | Gợi ý |
| --- | --- | --- |
| Thêm type mới | Chỉ khi receiver có policy unknown type rõ ràng. | Có thể reject hoặc ignore tùy semantics; không tự giả định. |
| Dùng một bit flags đang reserved | Không tương thích với v1 yêu cầu flags=0. | Tăng version hoặc định nghĩa extension được negotiation. |
| Đổi độ rộng length/request ID | Không tương thích. | Version mới hoặc một header format mới. |
| Thay endian | Không tương thích. | Version mới; không autodetect mơ hồ. |
| Thêm trường header | Không thể chèn tùy tiện vào fixed 14-byte layout. | Thiết kế version mới hoặc thêm headerLength/TLV ngay từ đầu. |

Không được tái sử dụng một giá trị version cho hai wire format khác nhau. Nếu cần extensibility mạnh, cân nhắc header có `headerLength` và TLV extensions; nhưng điều đó cũng cần validation và giới hạn kích thước riêng.

### 3.3. Type: chọn decoder/nghiệp vụ tương ứng

Type là mã số, không phải tên Java class. Receiver cần ánh xạ type sang semantics đã công bố. Ví dụ type 1 là PING, type 2 là DATA.

Không dùng type để thay thế validation payload. Một frame có type DATA vẫn có thể chứa payload sai schema, request ID không hợp lệ hoặc nội dung không được phép. Cần kiểm tra theo tầng:

1. Header framing và giới hạn.
2. Type có được protocol version hiện tại hỗ trợ không?
3. Payload có đúng schema/encoding của type không?
4. Authorization và business rules có cho phép request không?

Trong v1 của bài học, type không biết sẽ bị reject. Một protocol thực tế có thể chọn ignore một số event extension, nhưng phải quy định chính xác loại nào được bỏ qua và loại nào bắt buộc hiểu.

### 3.4. Length: số byte, không phải số ký tự

PayloadLength là unsigned 32-bit big-endian. Trên Java, `ByteBuf.readUnsignedInt()` / `getUnsignedInt()` trả về `long` để biểu diễn đủ dải `0..4,294,967,295`.

Tuy nhiên, ứng dụng **không được chấp nhận mọi giá trị trong dải unsigned 32-bit**. Ví dụ protocol NTP/1 giới hạn payload tối đa 1 MiB:

`MAX_PAYLOAD = 1_048_576`

Receiver phải kiểm tra giới hạn này trước khi:

- Cộng header size vào length.
- Ép `long` xuống `int`.
- Cấp phát buffer theo length.
- Chờ tích lũy toàn bộ payload.
- Đưa payload vào queue/worker.

Nếu protocol dùng UTF-8, length vẫn là số byte sau encode, không phải `String.length()`.

### 3.5. Flags và Request ID

Flags cho phép mở rộng các thuộc tính nhỏ, nhưng v1 quy định toàn bộ bit bằng 0. Nếu sau này thêm compression hoặc optional behavior, phải xác định bit nào được hỗ trợ, ảnh hưởng đến thứ tự decode nào và cách xử lý reserved bits.

Request ID giúp correlation request/response, nhưng không tự bảo đảm exactly-once. Nếu client timeout sau khi server đã commit, client cần idempotency key/deduplication ở tầng nghiệp vụ; request ID chỉ giúp nhận diện giao dịch trong phạm vi protocol.

## 4. Quy tắc byte order, unsigned và overflow

### 4.1. Chọn một byte order và ghi rõ trong spec

Ví dụ này sử dụng big-endian:

```text
Integer 0x01020304

Big-endian:
01 02 03 04

Little-endian:
04 03 02 01
```

Netty `ByteBuf` dùng big-endian cho các phương thức `readShort()`, `readInt()`, `writeShort()`, `writeInt()` mặc định trong API thông dụng. Nếu dùng `LE` methods, cả hai phía phải thống nhất. Không suy luận byte order từ CPU host.

### 4.2. Đọc unsigned length bằng long

```java
long payloadLength = in.getUnsignedInt(lengthOffset);
if (payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
```

Nếu đọc trường này thành `int` có dấu, giá trị wire có bit cao bật có thể trở thành số âm. Với độ dài unsigned 32-bit, đọc thành `long` rồi kiểm tra giới hạn trước khi cast.

### 4.3. Tránh integer overflow khi tính frame size

Không nên viết:

```java
int totalLength = HEADER_BYTES + (int) payloadLength;
```

trước khi validate `payloadLength`. Cách an toàn:

```java
if (payloadLength > MAX_PAYLOAD) {
    throw new CorruptedFrameException("Payload too large");
}
long totalLength = HEADER_BYTES + payloadLength;
// Sau khi đã biết totalLength <= HEADER_BYTES + MAX_PAYLOAD,
// mới cast về int nếu API cần int.
int frameBytes = (int) totalLength;
```

Giới hạn ứng dụng nhỏ hơn `Integer.MAX_VALUE` giúp phép cộng/cast có thể kiểm chứng được. Không dùng length do peer kiểm soát để cấp phát bộ nhớ trước khi validate.

## 5. Thứ tự validation của một header không tin cậy

Một decoder nên kiểm tra theo thứ tự giúp **không cấp phát theo dữ liệu chưa xác thực**:

1. Có đủ 14 byte header chưa? Nếu chưa, chờ thêm.
2. Magic có đúng không?
3. Version có được hỗ trợ không?
4. Type có hợp lệ trong version đó không?
5. Flags có chứa bit chưa hỗ trợ không?
6. PayloadLength có nằm trong giới hạn không?
7. Tổng frame size có an toàn trong kiểu số đang dùng không?
8. Đã có đủ payload chưa? Nếu chưa, giữ nguyên đầu frame và chờ thêm.
9. Khi frame đầy đủ, chuyển frame cho decoder message.
10. Decoder message kiểm tra schema/encoding/type-specific constraints.

**Malformed** và **incomplete** là hai trường hợp khác nhau:

- Header chưa đủ hoặc payload chưa đủ: input chưa hoàn chỉnh, decoder return mà không tiêu thụ frame dở dang.
- Magic/version/type/flags/length sai: protocol malformed, báo lỗi theo policy (thường đóng connection).

Không reset/return vô hạn với header sai; nếu không, cùng một byte lỗi sẽ được parse lại mãi.

```mermaid
flowchart TD
    A["TCP byte stream"] --> B{"Đủ 14 byte header?"}
    B -->|Không| C["Giữ cumulation, return"]
    C --> A
    B -->|Có| D["Peek magic/version/type/flags/length"]
    D --> E{"Header hợp lệ và length <= max?"}
    E -->|Không| X["Protocol error, close theo policy"]
    E -->|Có| F{"Đủ header + payload?"}
    F -->|Không| C
    F -->|Có| G["Emit retained frame ByteBuf"]
    G --> H["Decode message / validate payload"]
    H --> I["Business handler"]
```

## 6. Cài đặt ProtocolFrameDecoder bằng ByteToMessageDecoder

### 6.1. Hằng số wire format

```java
public final class ProtocolSpec {
    private ProtocolSpec() {}

    public static final int MAGIC = 0xCAFE;
    public static final int VERSION = 1;
    public static final int HEADER_BYTES = 14;
    public static final int MAX_PAYLOAD_BYTES = 1024 * 1024;

    public static final int TYPE_PING = 1;
    public static final int TYPE_DATA = 2;
    public static final int TYPE_ACK = 3;
    public static final int TYPE_ERROR = 4;

    public static boolean isKnownType(int type) {
        return type >= TYPE_PING && type <= TYPE_ERROR;
    }
}
```

Đây là class dùng chung cho các ví dụ tiếp theo. Trong dự án thật, wire constants nên được quản lý như một phần versioned protocol specification.

### 6.2. Frame decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Header chưa đủ; chưa tiêu thụ byte nào.
        }

        int start = in.readerIndex();

        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedShort(start + 4);
        long payloadLength = in.getUnsignedInt(start + 6);

        if (magic != ProtocolSpec.MAGIC) {
            throw new CorruptedFrameException("Invalid protocol magic");
        }
        if (version != ProtocolSpec.VERSION) {
            throw new CorruptedFrameException(
                "Unsupported protocol version: " + version);
        }
        if (!ProtocolSpec.isKnownType(type)) {
            throw new CorruptedFrameException(
                "Unknown message type: " + type);
        }
        if (flags != 0) {
            throw new CorruptedFrameException(
                "Unsupported flags: " + flags);
        }
        if (payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES) {
            throw new CorruptedFrameException(
                "Payload length exceeds limit: " + payloadLength);
        }

        // payloadLength đã được giới hạn ở 1 MiB nên phép cộng
        // không overflow và có thể chuyển sang int an toàn.
        int totalFrameBytes =
            ProtocolSpec.HEADER_BYTES + (int) payloadLength;

        if (in.readableBytes() < totalFrameBytes) {
            return; // Giữ readerIndex tại đầu frame, chờ payload.
        }

        // Header đã được kiểm tra và toàn bộ frame đã có.
        // Emit cả header + payload để tầng sau giải mã message.
        out.add(in.readRetainedSlice(totalFrameBytes));
    }
}
```

Các chi tiết quan trọng:

- `get*()` đọc thăm dò bằng absolute index, không thay đổi readerIndex.
- Length được đọc unsigned thành `long`.
- Magic/version/type/flags và max payload được validate **trước khi chờ/cấp phát payload**.
- Khi payload chưa đủ, decoder return mà không tiêu thụ header; lần decode tiếp theo sẽ đọc lại từ đầu frame.
- Khi đủ, `readRetainedSlice(totalFrameBytes)` chuyển một reference hợp lệ cho downstream.
- `RequestId` nằm ở offset 10–13 và được tầng message decoder đọc; frame decoder không cần dùng nó để xác định ranh giới.

Decoder này fail-fast khi magic sai. Nó không tìm magic tiếp theo trong stream; policy của server là báo protocol error và đóng channel. Đây là lựa chọn đơn giản, dễ kiểm chứng cho protocol trên TCP.

`ByteToMessageDecoder` giữ cumulation và trạng thái decode theo Channel, vì vậy không đánh dấu instance `ProtocolFrameDecoder` là `@Sharable` và không dùng chung một instance cho nhiều child channels. Hãy tạo decoder mới trong mỗi lần `ChannelInitializer.initChannel()` như ví dụ pipeline bên dưới.

### 6.3. Tại sao dùng get* thay vì read rồi reset?

Ở bước validate header, decoder chỉ cần **xem** giá trị trước khi biết frame có hợp lệ/đủ dữ liệu không. Dùng `getUnsignedInt(start + 6)` giúp giữ readerIndex tại đầu frame trong toàn bộ nhánh incomplete. Cách này tránh việc đọc header rồi quên reset khi payload chưa đủ.

## 7. Decode frame thành application message

### 7.1. Domain object immutable

```java
public final class ProtocolMessage {
    private final int version;
    private final int type;
    private final int flags;
    private final int requestId;
    private final byte[] payload;

    public ProtocolMessage(
            int version, int type, int flags,
            int requestId, byte[] payload) {
        this.version = version;
        this.type = type;
        this.flags = flags;
        this.requestId = requestId;
        this.payload = payload.clone();
    }

    public int version() { return version; }
    public int type() { return type; }
    public int flags() { return flags; }
    public int requestId() { return requestId; }
    public byte[] payload() { return payload.clone(); }
}
```

Payload được clone ở constructor và getter để tránh caller mutate dữ liệu nội bộ. Với payload lớn, copy có thể tốn memory; một thiết kế streaming/retained payload cần một ownership contract riêng thay vì bỏ clone một cách vô thức.

### 7.2. Message decoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.util.List;

public final class ProtocolMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            throw new CorruptedFrameException("Truncated frame header");
        }

        int magic = frame.readUnsignedShort();
        int version = frame.readUnsignedByte();
        int type = frame.readUnsignedByte();
        int flags = frame.readUnsignedShort();
        long payloadLength = frame.readUnsignedInt();
        int requestId = frame.readInt();

        if (magic != ProtocolSpec.MAGIC
                || version != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(type)
                || flags != 0
                || payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES
                || payloadLength != frame.readableBytes()) {
            throw new CorruptedFrameException(
                "Frame fields do not match protocol contract");
        }

        byte[] payload = new byte[(int) payloadLength];
        frame.readBytes(payload);

        out.add(new ProtocolMessage(
            version, type, flags, requestId, payload));
    }
}
```

Tầng này kiểm tra lại contract của frame trước khi tạo object. Trong pipeline bình thường, `ProtocolFrameDecoder` đã xác minh framing/header; việc kiểm tra ở đây là phòng vệ nếu decoder message được dùng sai vị trí hoặc test độc lập.

`MessageToMessageDecoder<ByteBuf>` auto-release frame input sau callback. Vì payload được copy sang `byte[]`, `ProtocolMessage` không giữ view của ByteBuf đã bị release. Nếu đổi sang giữ `ByteBuf`, phải retain/chuyển ownership và thiết kế cách release rõ ràng.

### 7.3. Kiểm tra payload theo type

Header hợp lệ chưa có nghĩa payload hợp lệ. Ví dụ:

| Type | Payload policy minh họa |
| --- | --- |
| PING | Rỗng hoặc timestamp 8 byte theo schema được công bố. |
| DATA | Payload theo schema nghiệp vụ, có giới hạn riêng. |
| ACK | Có thể rỗng; semantics xác nhận được định nghĩa ở tầng ứng dụng. |
| ERROR | Mã lỗi + thông tin lỗi theo schema giới hạn. |

Không tự diễn giải payload của DATA thành UTF-8 nếu protocol không quy định. Nếu type có schema khác nhau, dispatch tới parser chuyên biệt và validate length/encoding của từng schema.

## 8. Encode message thành frame

### 8.1. Encoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class ProtocolMessageEncoder
        extends MessageToByteEncoder<ProtocolMessage> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ProtocolMessage message,
            ByteBuf out) {

        byte[] payload = message.payload();
        if (payload.length > ProtocolSpec.MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload too large");
        }
        if (message.version() != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(message.type())
                || message.flags() != 0) {
            throw new IllegalArgumentException("Unsupported message header");
        }

        out.writeShort(ProtocolSpec.MAGIC);
        out.writeByte(message.version());
        out.writeByte(message.type());
        out.writeShort(message.flags());
        out.writeInt(payload.length);
        out.writeInt(message.requestId());
        out.writeBytes(payload);
    }
}
```

`MessageToByteEncoder` quản lý output buffer do Netty cấp. Không tự release `out` trong `encode()`. Encoder cần xác thực lại message outbound vì object có thể được tạo bởi code nội bộ, plugin hoặc dữ liệu không đáng tin cậy.

### 8.2. Kiểm tra kích thước encode

Tổng frame byte:

\[
\text{frameBytes} = 14 + \text{payloadBytes}
\]

Với payload tối đa 1 MiB, tổng frame tối đa là 1.048.590 byte. Encoder dùng `writeInt(payload.length)` để ghi 32-bit big-endian; decoder đọc unsigned để xác minh. Vì `payload.length` đã là `int` không âm và bị giới hạn, không có overflow ở phép tính này.

### 8.3. Pipeline hai chiều

```text
HEAD
  SslHandler                    (nếu có TLS)
  ProtocolFrameDecoder          inbound: stream → full frame
  ProtocolMessageDecoder        inbound: frame → ProtocolMessage
  ProtocolMessageEncoder        outbound: ProtocolMessage → bytes
  BusinessHandler
TAIL
```

Inbound đi HEAD → TAIL: TLS decrypt → framing → parse header/payload → business handler.

Outbound từ business handler đi ngược về HEAD: message encoder → TLS encrypt → transport. `ProtocolFrameDecoder` và `ProtocolMessageDecoder` là inbound handlers nên không encode message outbound.

Nếu gọi `ctx.writeAndFlush(message)` từ business handler, encoder phải nằm **phía HEAD so với context đó** để được đi qua. Không dùng `channel.writeAndFlush()` và `ctx.writeAndFlush()` như hai điểm bắt đầu giống nhau: channel write bắt đầu từ TAIL, còn context write bắt đầu trước context hiện tại theo hướng HEAD.

## 9. Versioning và khả năng mở rộng protocol

### 9.1. Version 1 phải có contract bất biến

Một wire protocol cần công bố tối thiểu:

- Magic bytes và endian.
- Header length chính xác.
- Ý nghĩa và miền giá trị từng trường.
- Payload length tính theo byte.
- Max frame/payload size.
- Version được hỗ trợ và policy version không biết.
- Type registry và policy unknown type.
- Reserved flags và cách reject.
- Error handling, timeout, close behavior.

Không thay đổi ý nghĩa một type hoặc một bit flags trong cùng version mà không có quy tắc tương thích được công bố.

### 9.2. Khi cần thêm trường header

Header mẫu có độ dài cố định 14 byte. Nếu muốn thêm compression ID, trace ID hoặc extension metadata, không thể tự ý chèn byte vào giữa header v1 vì receiver sẽ đọc sai offset.

Một format v2 có thể thêm `headerLength`:

```text
magic | version | type | flags | headerLength | payloadLength | requestId
  ... optional TLV header extensions ...
  ... payload ...
```

Nhưng v2 cần decoder mới biết:

1. Header tối thiểu dài bao nhiêu.
2. `headerLength` có hợp lệ và nhỏ hơn max header không.
3. TLV có trùng type, length overflow hay unknown critical flag không.
4. Payload bắt đầu tại offset nào.
5. Các extension nào có thể bỏ qua, extension nào bắt buộc hiểu.

Không thêm TLV chỉ vì muốn “future proof”; complexity của parser và security validation tăng lên.

### 9.3. Unknown version và unknown type không giống nhau

- **Unknown version:** receiver không biết cách diễn giải layout; thường reject connection/frame.
- **Known version, unknown type:** header layout đã biết nhưng semantics message chưa biết; policy có thể reject, ignore một số event hoặc trả lỗi.
- **Known type, invalid payload:** framing hợp lệ nhưng schema/message body sai; xử lý như application protocol error.

Phân biệt ba trường hợp giúp observability và phản hồi client chính xác hơn.

## 10. Magic mismatch và resynchronization

### 10.1. Fail-fast là lựa chọn đơn giản

Trong ví dụ TCP này, magic sai dẫn tới `CorruptedFrameException`. `exceptionCaught` có thể log có giới hạn, cập nhật metric và đóng Channel. Không cố tìm magic kế tiếp trong mọi trường hợp.

Tại sao? Payload bất kỳ cũng có thể chứa `CA FE`. Một thuật toán scan không có checksum/sequence hoặc giới hạn byte có thể:

- Nhận nhầm chuỗi trong payload là đầu frame.
- Tiêu tốn CPU quét stream rất lớn.
- Tạo trạng thái parse mơ hồ.
- Bỏ qua một lỗi protocol cần phát hiện ngay.

### 10.2. Khi nào cần resynchronization?

Một số thiết bị/serial-like streams cần khôi phục sau byte noise. Khi đó protocol nên thiết kế đồng bộ từ đầu: magic đủ mạnh, length cap, checksum, sequence, scan limit và timeout. Đây là một decoder state machine riêng; `FixedLengthFrameDecoder` hay length-field decoder không tự làm việc đó.

Với TCP application protocol trên connection đã xác thực, đóng kết nối khi header sai thường đơn giản và an toàn hơn việc cố tiếp tục parse một stream không còn đồng bộ.

Một policy đóng kết nối tối thiểu có thể được đặt ở handler cuối pipeline:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ProtocolErrorHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Ghi metric/log có giới hạn; không log payload nhạy cảm.
        ctx.close();
    }
}
```

Trong hệ thống thực, có thể phân loại lỗi framing, lỗi TLS và lỗi nghiệp vụ để chọn response/close policy phù hợp. Không gửi stack trace nội bộ hoặc nội dung payload không tin cậy trực tiếp cho client.

## 11. TCP, UDP và TLS

### 11.1. TCP: header length giải quyết framing

TCP không bảo toàn message boundary. `ProtocolFrameDecoder` tích lũy các byte qua nhiều lần read và phát frame khi đủ header + payload. Nếu một lần read chứa nhiều frame, decoder có thể phát nhiều output. Nếu chỉ có header và một phần payload, nó giữ cumulation và return.

### 11.2. UDP: mỗi datagram là một đơn vị nhận

UDP đã giữ ranh giới datagram. Một handler UDP nhận `DatagramPacket`, kiểm tra trong từng packet rằng có đủ 14 byte header và payload length khớp với phần còn lại:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import io.netty.buffer.ByteBuf;

public final class UdpProtocolHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        ByteBuf in = packet.content();
        if (in.readableBytes() < ProtocolSpec.HEADER_BYTES) {
            return; // Drop packet ngắn; ghi metric nếu cần.
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int type = in.getUnsignedByte(start + 3);
        int flags = in.getUnsignedShort(start + 4);
        long payloadLength = in.getUnsignedInt(start + 6);

        if (magic != ProtocolSpec.MAGIC
                || version != ProtocolSpec.VERSION
                || !ProtocolSpec.isKnownType(type)
                || flags != 0
                || payloadLength > ProtocolSpec.MAX_PAYLOAD_BYTES
                || payloadLength != in.readableBytes()
                                      - ProtocolSpec.HEADER_BYTES) {
            return; // Packet không hợp lệ: drop và tăng metric.
        }

        in.skipBytes(ProtocolSpec.HEADER_BYTES);
        // Payload chỉ được dùng trong callback này; packet auto-release.
        // Không đợi datagram kế tiếp để nối thành TCP stream.
        processDatagramPayload(type, in);
    }

    private void processDatagramPayload(int type, io.netty.buffer.ByteBuf payload) {
        // Xử lý nhanh trong callback; offload thì copy/retain trước.
    }
}
```

UDP packet không bảo đảm đến nơi, đúng thứ tự hoặc không trùng. Payload thực tế còn bị giới hạn bởi kích thước datagram và path MTU; không bê nguyên mức 1 MiB của TCP vào một UDP datagram. Nếu protocol muốn fragmentation/reassembly ở tầng ứng dụng, cần fragment ID/index/count, timeout, per-peer quota và giới hạn tổng memory. Không dùng `ByteToMessageDecoder` như một cách ghép các datagram thành stream nếu protocol không định nghĩa rõ việc đó.

### 11.3. TLS: giải mã trước khi parse application header

Với TCP+TLS, `SslHandler` giải mã TLS records thành plaintext byte stream; sau đó application framing decoder đọc magic/version/type/length. TLS record boundaries không phải application message boundaries.

```text
HEAD
  SslHandler                    decrypt inbound / encrypt outbound
  ProtocolFrameDecoder          parse plaintext byte stream
  ProtocolMessageDecoder        parse fields
  ProtocolMessageEncoder        encode outbound
  BusinessHandler
TAIL
```

TLS handshake success không thay thế application authentication/authorization và không tự xác nhận request đã được xử lý. Cần certificate validation/hostname verification phù hợp, handshake timeout và policy cho dữ liệu chỉ được gửi sau khi handshake hoàn tất.

## 12. Resource limits, backpressure và EventLoop

### 12.1. Max payload là hàng rào đầu tiên

Một peer có thể gửi `PayloadLength = 0xFFFFFFFF`. Dù header chỉ 14 byte, server không được cố cấp phát gần 4 GiB. Decoder ví dụ giới hạn 1 MiB **trước** khi đợi payload.

Còn cần giới hạn:

- Số connections và request in-flight.
- Số bytes cumulation trên mỗi connection.
- Thời gian nhận đủ một frame.
- Worker executor queue và số tác vụ blocking.
- Outbound pending bytes và response size.
- TLS handshakes đồng thời.

Một length hợp lệ nhưng peer gửi payload rất chậm vẫn có thể giữ buffer/cumulation lâu; cần timeout và connection quota.

### 12.2. Backpressure outbound

Khi peer đọc chậm, outbound buffer có thể tăng. Netty có thể báo Channel không writable theo `WriteBufferWaterMark`:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Watermark là tín hiệu, **không tự chặn** mọi write. Producer cần phản ứng với `isWritable()` / `channelWritabilityChanged()`, dùng bounded queues, in-flight caps và deadline. Không giữ payload trong một queue vô hạn khi peer ngừng đọc.

### 12.3. Không block EventLoop để chờ payload

Khi decoder thiếu payload, nó phải return để Netty tiếp tục xử lý các Channel khác. Không dùng vòng lặp chờ, `Thread.sleep()`, `Future.get()` hay `ChannelFuture.sync()` trong callback EventLoop. Khi bytes tiếp theo đến, Netty gọi decoder lại với cumulation mới.

## 13. ByteBuf ownership và decoder output

`ProtocolFrameDecoder` dùng `readRetainedSlice(totalFrameBytes)`. Frame output chia sẻ backing memory với cumulation nhưng giữ một reference bổ sung; downstream phải tiêu thụ/release theo ownership.

`ProtocolMessageDecoder` là `MessageToMessageDecoder<ByteBuf>`; nó copy payload sang `byte[]` và lớp cơ sở auto-release frame input sau callback. Domain object không còn phụ thuộc lifetime của cumulation.

Nếu thay payload `byte[]` bằng `ByteBuf` để tránh copy, cần một trong các thiết kế:

- Domain message implement `ReferenceCounted`/`ByteBufHolder` với contract retain/release rõ.
- Chuyển một retained slice tới consumer và xác định ai release.
- Dùng streaming payload và giới hạn thời gian giữ reference.

Không lưu ByteBuf inbound vào field rồi sử dụng sau callback mà không retain/copy. Không release frame hai lần khi `MessageToMessageDecoder` đã auto-release.

## 14. Kiểm thử protocol với EmbeddedChannel

Các test sau dùng JUnit 5, Netty 4.1.x. Chúng xác minh framing và codec logic trong memory; chúng không thay thế socket integration tests, TLS handshake thật hay kiểm thử packet loss.

### 14.1. Hàm tạo frame cho test

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

static byte[] wireFrame(int type, int requestId, byte[] payload) {
    ByteBuf buf = Unpooled.buffer(
        ProtocolSpec.HEADER_BYTES + payload.length);
    try {
        buf.writeShort(ProtocolSpec.MAGIC);
        buf.writeByte(ProtocolSpec.VERSION);
        buf.writeByte(type);
        buf.writeShort(0); // flags
        buf.writeInt(payload.length);
        buf.writeInt(requestId);
        buf.writeBytes(payload);

        byte[] bytes = new byte[buf.readableBytes()];
        buf.getBytes(buf.readerIndex(), bytes);
        return bytes;
    } finally {
        buf.release();
    }
}
```

### 14.2. Test 1 — header và payload bị chia qua nhiều chunk

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void waitsForCompleteHeaderAndPayload() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new ProtocolFrameDecoder(),
            new ProtocolMessageDecoder()
        );

        byte[] wire = wireFrame(
            ProtocolSpec.TYPE_DATA, 42,
            new byte[] { 'h', 'i', '!' });

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 0, 5)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 5, 16)));
            assertNull(ch.readInbound());

            ch.writeInbound(Unpooled.wrappedBuffer(
                java.util.Arrays.copyOfRange(wire, 16, wire.length)));

            ProtocolMessage message = ch.readInbound();
            assertNotNull(message);
            assertEquals(ProtocolSpec.TYPE_DATA, message.type());
            assertEquals(42, message.requestId());
            assertArrayEquals(new byte[] {'h', 'i', '!'}, message.payload());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test xác nhận decoder giữ header chưa đủ, sau đó giữ payload chưa đủ, và chỉ phát `ProtocolMessage` khi đã nhận đủ toàn frame.

### 14.3. Test 2 — nhiều frame trong cùng một chunk

```java
@Test
void decodesMultipleFramesFromOneInboundChunk() {
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ProtocolMessageDecoder()
    );

    byte[] first = wireFrame(ProtocolSpec.TYPE_PING, 1, new byte[0]);
    byte[] second = wireFrame(
        ProtocolSpec.TYPE_DATA, 2, new byte[] {9, 8});

    byte[] combined = new byte[first.length + second.length];
    System.arraycopy(first, 0, combined, 0, first.length);
    System.arraycopy(second, 0, combined, first.length, second.length);

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(combined));

        ProtocolMessage a = ch.readInbound();
        ProtocolMessage b = ch.readInbound();

        assertNotNull(a);
        assertNotNull(b);
        assertEquals(1, a.requestId());
        assertEquals(2, b.requestId());
        assertEquals(0, a.payload().length);
        assertArrayEquals(new byte[] {9, 8}, b.payload());
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

### 14.4. Test 3 — encoder và decoder round-trip

```java
@Test
void encodesAndDecodesSameMessage() {
    EmbeddedChannel outbound = new EmbeddedChannel(
        new ProtocolMessageEncoder());

    ProtocolMessage original = new ProtocolMessage(
        ProtocolSpec.VERSION,
        ProtocolSpec.TYPE_DATA,
        0,
        77,
        new byte[] {1, 2, 3, 4});
    byte[] bytes;

    try {
        outbound.writeOutbound(original);
        ByteBuf wire = outbound.readOutbound();
        assertNotNull(wire);
        try {
            assertEquals(
                ProtocolSpec.HEADER_BYTES + 4,
                wire.readableBytes());
            assertEquals(ProtocolSpec.MAGIC, wire.getUnsignedShort(0));
            assertEquals(ProtocolSpec.VERSION, wire.getUnsignedByte(2));
            bytes = new byte[wire.readableBytes()];
            wire.getBytes(wire.readerIndex(), bytes);
        } finally {
            wire.release();
        }
    } finally {
        outbound.finishAndReleaseAll();
    }

    EmbeddedChannel inbound = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ProtocolMessageDecoder());

    try {
        inbound.writeInbound(Unpooled.wrappedBuffer(bytes));
        ProtocolMessage decoded = inbound.readInbound();
        assertNotNull(decoded);
        assertEquals(original.type(), decoded.type());
        assertEquals(original.requestId(), decoded.requestId());
        assertArrayEquals(original.payload(), decoded.payload());
    } finally {
        inbound.finishAndReleaseAll();
    }
}
```

Test chia thành outbound và inbound EmbeddedChannel để tránh nhầm rằng một lần write tự động chạy vòng network loopback. Nếu muốn test một pipeline hai chiều, cần chủ động chuyển outbound bytes trở lại inbound như một bước test riêng.

### 14.5. Test 4 — magic/version/type/flags sai

Dùng một frame có header hợp lệ rồi sửa một byte magic, version, type hoặc flags. Đưa vào `EmbeddedChannel` có `exceptionCaught` handler để capture lỗi, xác nhận decoder báo `CorruptedFrameException` và không phát application message. Không nên assert message cụ thể của exception nếu phiên bản Netty bọc exception khác nhau; hãy assert loại/caused-by theo behavior dự án.

Ví dụ kiểm tra magic sai:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.concurrent.atomic.AtomicReference;

@Test
void rejectsInvalidMagic() {
    AtomicReference<Throwable> failure = new AtomicReference<>();
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ChannelInboundHandlerAdapter() {
            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                failure.set(cause);
            }
        }
    );

    byte[] wire = wireFrame(ProtocolSpec.TYPE_PING, 9, new byte[0]);
    wire[0] = 0; // Phá magic CA FE.
    try {
        ch.writeInbound(Unpooled.wrappedBuffer(wire));
        assertNotNull(failure.get());
        Throwable cause = failure.get();
        while (cause != null && !(cause instanceof CorruptedFrameException)) {
            cause = cause.getCause();
        }
        assertNotNull(cause);
        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

### 14.6. Test 5 — length vượt giới hạn trước khi payload đến

Tạo đúng 14 byte header với payloadLength = `MAX_PAYLOAD_BYTES + 1`, không gửi payload. Decoder phải reject ngay từ header, không chờ và không cấp phát payload lớn. Đây là test bảo mật quan trọng cho peer không tin cậy.

Có thể tạo header độc lập để xác minh decoder reject ngay khi mới nhận header:

```java
@Test
void rejectsLengthAboveLimitWithoutWaitingForPayload() {
    AtomicReference<Throwable> failure = new AtomicReference<>();
    EmbeddedChannel ch = new EmbeddedChannel(
        new ProtocolFrameDecoder(),
        new ChannelInboundHandlerAdapter() {
            @Override
            public void exceptionCaught(
                    ChannelHandlerContext ctx, Throwable cause) {
                failure.set(cause);
            }
        }
    );

    ByteBuf header = Unpooled.buffer(ProtocolSpec.HEADER_BYTES);
    try {
        header.writeShort(ProtocolSpec.MAGIC);
        header.writeByte(ProtocolSpec.VERSION);
        header.writeByte(ProtocolSpec.TYPE_DATA);
        header.writeShort(0);
        header.writeInt(ProtocolSpec.MAX_PAYLOAD_BYTES + 1);
        header.writeInt(10);
        byte[] bytes = new byte[header.readableBytes()];
        header.getBytes(header.readerIndex(), bytes);

        ch.writeInbound(Unpooled.wrappedBuffer(bytes));
        assertNotNull(failure.get());
        assertNull(ch.readInbound());
    } finally {
        header.release();
        ch.finishAndReleaseAll();
    }
}
```

### 14.7. Test 6 — partial frame rồi Channel đóng

Gửi một phần header hoặc header + một phần payload, sau đó đóng EmbeddedChannel. Không có application message hoàn chỉnh được phát. Kiểm tra các reference được pipeline quản lý không bị ứng dụng giữ lại ngoài ý muốn. Với production, cần integration test timeout/close policy và quan sát incomplete frame metrics.

## 15. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Server đọc payload length thành số âm | Dùng `readInt()` cho unsigned length. | Dùng `readUnsignedInt()`/`getUnsignedInt()` trả `long`. |
| Server cấp phát quá lớn | Không giới hạn length trước cast/cấp phát. | Validate max payload và tổng frame trước. |
| Header sai sau một lần read nhỏ | Giả định một TCP read chứa trọn header. | Dùng `ByteToMessageDecoder` cumulation. |
| Một lần read chứa hai request nhưng chỉ xử lý một | Decoder/handler giả định one read = one message. | Decode lặp đến khi không còn frame hoàn chỉnh. |
| Version mới bị parse như version cũ | Không validate version trước schema. | Reject/negotiation rõ ràng. |
| Type lạ gây dispatch sai | Không có type registry/policy unknown type. | Validate type và version. |
| Reserved flags bị bỏ qua | Không validate bit chưa hỗ trợ. | Reject reserved bits theo spec. |
| Magic mismatch rồi parser scan vô hạn | Resynchronization không giới hạn. | Fail-fast hoặc thiết kế bounded resync có checksum. |
| Frame hợp lệ nhưng payload sai schema | Chỉ validate header/framing. | Thêm type-specific payload validation. |
| TCP frame incomplete giữ memory lâu | Slow sender/không có deadline. | Read timeout, frame cap, connection quota. |
| UDP handler đợi packet tiếp theo để ghép stream | Nhầm datagram với TCP stream. | Validate từng datagram hoặc định nghĩa reassembly riêng. |
| TLS decoder thấy magic sai | Parse ciphertext trước `SslHandler` decrypt. | Đặt TLS handler trước application decoder trên inbound. |
| ByteBuf leak | Giữ retained slice mà không release. | Ownership rõ, `finally`, EmbeddedChannel tests. |

## 16. Bài thực hành và câu hỏi tự kiểm tra

### 16.1. Bài tập A — hoàn thiện protocol spec

Dùng header 14 byte của bài học. Viết tài liệu wire format cho từng offset, endian, unsigned range, version, type, flags, request ID, payload schema, maximum payload và error behavior. Một developer khác phải có thể viết client bằng ngôn ngữ khác mà không hỏi thêm về byte layout.

### 16.2. Bài tập B — thêm message type mới

Thêm type `5 = HEARTBEAT`. Quy định payload rỗng hay timestamp, version 1 có cho phép type mới không, receiver cũ phản ứng thế nào. Viết test unknown type và test compatibility. Nếu type mới làm đổi semantics header, hãy tạo version mới thay vì sửa ngầm v1.

### 16.3. Bài tập C — thiết kế version 2

Đề xuất header v2 có `headerLength` và TLV extensions. Quy định max header length, unknown critical/non-critical extension, duplicate TLV và overflow. Viết decoder không cấp phát theo headerLength chưa validate.

### 16.4. Bài tập D — kiểm thử malformed input

Tạo test cho magic sai, version không hỗ trợ, flags reserved, type không biết, length unsigned vượt max, payload incomplete, nhiều frame trong một chunk và channel close giữa frame. Mỗi trường hợp ghi rõ reject ngay, chờ thêm hay phát message.

### 16.5. Bài tập E — đo backpressure

Cho client đọc chậm, gửi nhiều DATA response. Đo pending outbound bytes, channel writability, memory, request in-flight và p99. Bổ sung bounded queues và policy reject/defer. Giải thích vì sao một header length hợp lệ vẫn có thể gây resource exhaustion nếu hệ thống không giới hạn backlog.

### 16.6. Câu hỏi tự kiểm tra

1. TCP có bảo toàn ranh giới giữa các lần `write()` không?
2. Magic giúp phát hiện điều gì và không bảo đảm điều gì?
3. Version phải được validate ở thời điểm nào trước khi parse payload?
4. Type và version khác nhau ở trách nhiệm nào?
5. PayloadLength trong ví dụ được tính bằng byte hay ký tự?
6. Vì sao unsigned 32-bit length phải đọc thành `long` trong Java?
7. Tại sao cần kiểm tra max payload trước cast/cộng/cấp phát?
8. Reserved flags có nên âm thầm bỏ qua trong v1 không?
9. Request ID có tự bảo đảm exactly-once không?
10. Unknown version khác unknown type như thế nào?
11. Magic mismatch có nên tự động scan tới magic tiếp theo không?
12. Vì sao `ByteToMessageDecoder` phù hợp với TCP stream?
13. Khi payload chưa đủ, decoder cần làm gì với readerIndex?
14. Tại sao decoder output dùng `readRetainedSlice()` phải có downstream release?
15. `MessageToMessageDecoder` auto-release input ảnh hưởng payload `ByteBuf` ra sao?
16. Encoder phải nằm ở đâu để `ctx.writeAndFlush()` từ business handler đi qua?
17. TLS handler cần đứng ở đâu so với application framing decoder?
18. UDP datagram có cần cumulation như TCP không?
19. Làm thế nào ngăn một length field hợp lệ nhưng quá lớn gây DoS?
20. Vì sao `EmbeddedChannel` không thay thế TLS/socket/load integration test?

**Kết luận:** Một application header tốt công bố rõ **magic, version, type, flags, payload length và request ID** cùng byte order, giới hạn và error policy. Decoder phải kiểm tra header theo thứ tự an toàn, dùng unsigned length đúng kiểu, phân biệt incomplete với malformed và chỉ phát frame khi đủ byte. Khi triển khai Netty, hãy tách framing khỏi message parsing và business logic, đặt codec/TLS đúng thứ tự, quản lý `ByteBuf` ownership và backpressure, rồi kiểm chứng protocol bằng `EmbeddedChannel` cùng integration tests. Header là hợp đồng giữa hai phía; nó chỉ an toàn khi cả hai phía thực thi cùng một hợp đồng.
