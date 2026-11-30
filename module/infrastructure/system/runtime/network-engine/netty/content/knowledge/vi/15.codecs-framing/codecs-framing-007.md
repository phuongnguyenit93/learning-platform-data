# FixedLengthFrameDecoder và kích thước khung cố định

## 1. Vì sao TCP cần định khung message?

TCP cung cấp một **luồng byte liên tục**, không giữ ranh giới giữa các lần ứng dụng gọi `write()` hoặc `writeAndFlush()`. Một server có thể gửi hai message trong hai lần write, nhưng client nhận chúng trong một lần đọc; ngược lại, một message có thể bị chia thành nhiều lần đọc.

Giả sử protocol quy định mỗi record có đúng **8 byte**:

```text
Record A: 01 02 03 04 05 06 07 08
Record B: 11 12 13 14 15 16 17 18

Một lần socket read có thể nhận:
  lần 1: 01 02 03
  lần 2: 04 05 06 07 08 11 12
  lần 3: 13 14 15 16 17 18

Hoặc:
  lần 1: 01 02 03 04 05 06 07 08 11 12 13 14 15 16 17 18
```

Nếu handler coi mỗi lần `channelRead()` là một message, logic sẽ sai ngay khi TCP chia nhỏ hoặc gộp byte. `FixedLengthFrameDecoder` giải quyết trường hợp protocol có **kích thước frame cố định**: nó tích lũy các byte inbound và chỉ phát một frame khi đã có đủ đúng số byte cấu hình.

Bài học thuộc chương **Codec và định khung** của module **RUNTIME_NETWORK_ENGINE_NETTY**. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, `ChannelPipeline`, handler, codec, transport TCP/UDP, `ByteBuf`, reference counting, backpressure, TLS và kiểm thử `EmbeddedChannel`.

Sau bài này, bạn có thể:

- Giải thích vì sao TCP không bảo toàn ranh giới message.
- Cấu hình `FixedLengthFrameDecoder` với độ dài tính bằng **byte**.
- Phân biệt một frame bị chia nhỏ, nhiều frame được gộp và một frame chưa hoàn chỉnh.
- Xây dựng decoder/encoder cho record nhị phân có kích thước cố định.
- Bố trí pipeline inbound/outbound đúng thứ tự, kể cả khi có TLS.
- Kiểm tra frame bằng `EmbeddedChannel` và quản lý ownership của `ByteBuf`.
- Nhận biết khi nào protocol fixed-size phù hợp và khi nào nên dùng length-field hoặc delimiter framing.

## 2. Fixed-length framing là gì?

### 2.1. Định nghĩa

Một protocol fixed-length quy định mỗi message có kích thước byte giống nhau. Ví dụ:

```text
FRAME_SIZE = 16 bytes

[ magic: 2 ][ version: 1 ][ type: 1 ]
[ requestId: 4 ][ payload: 8 ]
      2          1       1        4          8
  ---------------------------------------------
                  16 bytes
```

Khi đã biết kích thước frame là 16 byte, decoder có thể cắt luồng thành các khối:

- 0–15: frame thứ nhất.
- 16–31: frame thứ hai.
- 32–47: frame thứ ba.

Các offset trên là tương đối với đầu luồng protocol; trong một `ByteBuf` thực tế, vị trí còn phụ thuộc `readerIndex()` hiện tại.

### 2.2. Decoder không cần đọc trường length

Khác với length-prefix framing, fixed-length framing **không cần trường payload length để tìm điểm kết thúc**. Kích thước đã được hai phía thống nhất trước qua protocol/configuration.

Ví dụ một frame 16 byte:

| Offset | Kích thước | Trường | Ý nghĩa |
| ---: | ---: | --- | --- |
| 0 | 2 byte | Magic | Nhận diện protocol. |
| 2 | 1 byte | Version | Phiên bản record. |
| 3 | 1 byte | Type | Loại message. |
| 4 | 4 byte | Request ID | Correlation ID. |
| 8 | 8 byte | Payload | Dữ liệu có độ dài cố định. |
| | **16 byte** | **Tổng** | Kích thước frame. |

Nếu payload thực tế ngắn hơn 8 byte, protocol phải quy định rõ padding hoặc cách biểu diễn độ dài nội dung trong chính 8 byte đó. Decoder fixed-length không tự biết phần nào là padding.

### 2.3. Kích thước là byte, không phải ký tự

Độ dài frame luôn tính theo **byte**. Với UTF-8, một ký tự có thể chiếm từ 1 tới nhiều byte; `String.length()` trả số UTF-16 code units của Java String, không phải số byte UTF-8.

Ví dụ:

```java
import java.nio.charset.StandardCharsets;

String text = "Netty";
int javaLength = text.length(); // 5
int wireLength = text.getBytes(StandardCharsets.UTF_8).length; // 5

String vietnamese = "mạng";
int charUnits = vietnamese.length();
int utf8Bytes = vietnamese.getBytes(StandardCharsets.UTF_8).length;
// Hai giá trị không nhất thiết bằng nhau.
```

Không tính frame size bằng số ký tự Java. Phải xác định charset và đếm byte sau encode.

## 3. TCP segmentation và coalescing

### 3.1. Một frame có thể đến qua nhiều lần read

Giả sử frame có 8 byte, nhưng lần đầu Netty nhận 3 byte:

```text
Expected frame:  [01 02 03 04 05 06 07 08]

Inbound chunk #1:
                  [01 02 03]
                  readableBytes = 3
                  chưa đủ 8 → chưa phát frame

Inbound chunk #2:
                  [04 05 06 07 08]
                  cumulation có đủ 8 → phát frame
```

Không có lỗi chỉ vì một lần read nhận ít byte hơn frame size. Decoder cần **giữ phần chưa đủ** để kết hợp với chunk tiếp theo.

### 3.2. Nhiều frame có thể đến trong cùng một chunk

```text
Một inbound chunk:
[01 02 03 04 05 06 07 08 11 12 13 14 15 16 17 18]
 \---------------/ \---------------/
    frame A             frame B

FixedLengthFrameDecoder(8):
  output #1: [01 02 03 04 05 06 07 08]
  output #2: [11 12 13 14 15 16 17 18]
```

Decoder không được giả định một lần `channelRead()` tương ứng đúng một frame. Khi đã có nhiều frame hoàn chỉnh, `ByteToMessageDecoder` có thể gọi logic decode tiếp để phát từng frame còn lại.

### 3.3. Mô hình xử lý

```mermaid
flowchart TD
    A["TCP inbound ByteBuf"] --> B["ByteToMessageDecoder cumulation"]
    B --> C{"readableBytes >= frameLength?"}
    C -->|Không| D["Giữ byte chưa đủ<br/>return, chờ chunk tiếp"]
    D --> B
    C -->|Có| E["Tách đúng frameLength bytes"]
    E --> F["Phát một ByteBuf frame"]
    F --> G{"Còn đủ một frame nữa?"}
    G -->|Có| E
    G -->|Không| H["Giữ phần dư nếu có"]
```

Cơ chế tích lũy và gọi decode lặp là lý do nên dùng decoder Netty có sẵn thay vì tự nối từng chunk trong handler nghiệp vụ.

## 4. FixedLengthFrameDecoder trong Netty

### 4.1. API và hành vi chính

`FixedLengthFrameDecoder` nằm trong package:

```java
io.netty.handler.codec.FixedLengthFrameDecoder
```

Cách dùng cơ bản:

```java
import io.netty.handler.codec.FixedLengthFrameDecoder;

int frameLength = 16;
ch.pipeline().addLast(new FixedLengthFrameDecoder(frameLength));
```

Các điểm cần nhớ:

- `frameLength` là số **byte** của mỗi frame.
- Giá trị phải là số nguyên dương; cấu hình 0 hoặc âm không hợp lệ.
- Decoder là inbound decoder, kế thừa cơ chế tích lũy của `ByteToMessageDecoder`.
- Khi chưa đủ byte, nó chưa phát frame hoàn chỉnh.
- Khi đủ, nó phát một frame đúng kích thước.
- Nó không tự parse magic, version, type, checksum hoặc business payload.
- Nó không tự tạo outbound fixed-length record; muốn encode phải có encoder tương ứng.

### 4.2. Ví dụ tối thiểu

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;

public final class FixedFrameInitializer
        extends ChannelInitializer<SocketChannel> {

    private static final int FRAME_BYTES = 16;

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(
            new FixedLengthFrameDecoder(FRAME_BYTES)
        );
    }
}
```

Sau decoder này, handler tiếp theo nhận từng `ByteBuf` có `readableBytes()` bằng 16 (với điều kiện frame size được cấu hình là 16). Decoder chỉ cắt frame; nội dung vẫn là byte thô.

### 4.3. Không nhầm decoder với message parser

Pipeline có thể tiếp tục như sau:

```text
HEAD
  FixedLengthFrameDecoder(16)  ByteBuf stream → ByteBuf[16]
  FixedRecordDecoder           ByteBuf[16] → FixedRecord
  BusinessHandler              xử lý FixedRecord
TAIL
```

`FixedLengthFrameDecoder` chỉ giải quyết **ranh giới frame**. `FixedRecordDecoder` giải mã các trường protocol; `BusinessHandler` thực hiện nghiệp vụ. Tách ba trách nhiệm này giúp test từng lớp và xử lý lỗi rõ ràng.

## 5. Xây dựng protocol record 16 byte

### 5.1. Định nghĩa wire format

Ta dùng ví dụ một record cố định:

| Offset | Field | Kiểu wire | Giá trị/kích thước |
| ---: | --- | --- | --- |
| 0 | Magic | unsigned 16-bit, big-endian | `0xCAFE` |
| 2 | Version | unsigned 8-bit | `1` |
| 3 | Type | unsigned 8-bit | Theo protocol |
| 4 | Request ID | signed 32-bit big-endian trong ví dụ | 4 byte |
| 8 | Payload | byte array | Đúng 8 byte |
| | **Tổng** | | **16 byte** |

`FixedLengthFrameDecoder(16)` đảm bảo frame có 16 byte trước khi parser đọc. Decoder nghiệp vụ vẫn phải validate magic/version/type và mọi quy tắc payload.

### 5.2. Immutable domain object

```java
public final class FixedRecord {
    public static final int PAYLOAD_BYTES = 8;

    private final int type;
    private final int requestId;
    private final byte[] payload;

    public FixedRecord(int type, int requestId, byte[] payload) {
        if (type < 0 || type > 255) {
            throw new IllegalArgumentException("type must fit in one byte");
        }
        if (payload == null || payload.length != PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload must be exactly 8 bytes");
        }
        this.type = type;
        this.requestId = requestId;
        this.payload = payload.clone();
    }

    public int type() {
        return type;
    }

    public int requestId() {
        return requestId;
    }

    public byte[] payload() {
        return payload.clone();
    }
}
```

Bản sao trong constructor/getter tránh việc caller mutate payload sau khi object được tạo. Với payload lớn, cần cân nhắc chi phí copy; trong ví dụ này 8 byte là nhỏ và immutable state giúp ownership đơn giản.

### 5.3. Decode một frame thành FixedRecord

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;
import java.util.List;

public final class FixedRecordDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int FRAME_BYTES = 16;
    private static final int MAGIC = 0xCAFE;
    private static final int VERSION = 1;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        if (frame.readableBytes() != FRAME_BYTES) {
            throw new CorruptedFrameException(
                "Expected 16 bytes, got " + frame.readableBytes());
        }

        int magic = frame.readUnsignedShort();
        int version = frame.readUnsignedByte();
        int type = frame.readUnsignedByte();
        int requestId = frame.readInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid magic");
        }
        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version);
        }

        byte[] payload = new byte[FixedRecord.PAYLOAD_BYTES];
        frame.readBytes(payload);

        out.add(new FixedRecord(type, requestId, payload));
    }
}
```

`MessageToMessageDecoder` mặc định auto-release input được chấp nhận sau khi decode. Ở đây parser copy 8 byte payload sang `byte[]` của `FixedRecord`, nên domain object không giữ reference tới frame đầu vào. Nếu domain object giữ trực tiếp một `ByteBuf` hoặc view của nó, phải thiết kế ownership riêng; không được để object trỏ vào input đã auto-release.

### 5.4. Encoder tạo đúng 16 byte

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;

public final class FixedRecordEncoder
        extends MessageToByteEncoder<FixedRecord> {

    private static final int MAGIC = 0xCAFE;
    private static final int VERSION = 1;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            FixedRecord record,
            ByteBuf out) {

        byte[] payload = record.payload();
        if (payload.length != FixedRecord.PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Invalid payload size");
        }

        out.writeShort(MAGIC);
        out.writeByte(VERSION);
        out.writeByte(record.type());
        out.writeInt(record.requestId());
        out.writeBytes(payload);

        if (out.readableBytes() != 16) {
            throw new IllegalStateException("Encoder did not write 16 bytes");
        }
    }
}
```

`MessageToByteEncoder` cấp output buffer và quản lý nó theo contract encoder. Ứng dụng không tự release `out` trong method này. Nếu encode thất bại, exception được truyền theo pipeline; cần có policy xử lý write failure/connection.

### 5.5. Lắp pipeline hai chiều

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;

public final class FixedRecordInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline().addLast(new FixedLengthFrameDecoder(16));
        ch.pipeline().addLast(new FixedRecordDecoder());
        ch.pipeline().addLast(new FixedRecordEncoder());

        ch.pipeline().addLast(
            new SimpleChannelInboundHandler<FixedRecord>() {
                @Override
                protected void channelRead0(
                        ChannelHandlerContext ctx, FixedRecord record) {
                    // Business logic nhận object đã decode.
                    // Response phải được tạo thành FixedRecord hợp lệ.
                }
            }
        );
    }
}
```

Inbound đi từ HEAD đến TAIL: frame decoder → record decoder → business handler. Outbound từ business handler đi ngược về HEAD: record encoder xử lý `FixedRecord` rồi transport ghi bytes. Hai decoder inbound phía trước không phải encoder; chúng không biến message outbound thành frame.

Không gọi `channel.writeAndFlush()` hay `ctx.writeAndFlush()` với một kiểu object mà outbound pipeline không có encoder tương ứng. Nếu dùng `ctx.writeAndFlush`, encoder phải nằm **phía HEAD so với context gọi write** để được đi qua.

## 6. Padding và trường văn bản có kích thước byte cố định

### 6.1. Khi payload ngắn hơn field

Một protocol fixed-size có thể dành 32 byte cho tên thiết bị. Nếu tên ngắn hơn, sender ghi byte UTF-8 rồi padding bằng `0x00`:

```text
Field 8 byte minh họa:
"AB" UTF-8 = 41 42
padding     = 00 00 00 00 00 00
wire field  = 41 42 00 00 00 00 00 00
```

Phải định nghĩa chính xác padding byte, quy tắc cắt/overflow, charset, có cho phép byte zero trong nội dung hay không và cách validate dữ liệu nhận.

### 6.2. Encode UTF-8 theo byte length

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;

static void writeFixedUtf8(ByteBuf out, String value, int fieldBytes) {
    byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
    if (encoded.length > fieldBytes) {
        throw new IllegalArgumentException("UTF-8 value is too long");
    }

    out.writeBytes(encoded);
    for (int i = encoded.length; i < fieldBytes; i++) {
        out.writeByte(0);
    }
}
```

Không cắt `String` bằng `substring(0, fieldBytes)` để vừa field: thao tác đó tính theo UTF-16 code units, có thể cắt giữa surrogate pair hoặc tạo byte UTF-8 vượt giới hạn sau encode.

### 6.3. Decode trường zero-padded

```java
import io.netty.buffer.ByteBuf;
import java.nio.charset.StandardCharsets;

static String readFixedUtf8(ByteBuf frame, int fieldBytes) {
    byte[] raw = new byte[fieldBytes];
    frame.readBytes(raw);

    int contentLength = raw.length;
    while (contentLength > 0 && raw[contentLength - 1] == 0) {
        contentLength--;
    }

    // Nếu protocol quy định zero-padding, byte 0 trước vùng padding
    // cần được xem là dữ liệu không hợp lệ.
    for (int i = 0; i < contentLength; i++) {
        if (raw[i] == 0) {
            throw new IllegalArgumentException("Embedded NUL is not allowed");
        }
    }

    return new String(raw, 0, contentLength, StandardCharsets.UTF_8);
}
```

Đây là ví dụ cho protocol **cấm NUL trong nội dung** và dùng zero-padding ở cuối. Nếu protocol dùng space padding hoặc length byte riêng, hãy viết decoder tương ứng; không gọi `trim()` một cách mù quáng nếu khoảng trắng cuối có ý nghĩa.

### 6.4. Fixed-size không đồng nghĩa mọi record đều phải padding

Nếu payload có độ dài biến thiên, ép mọi message lên kích thước lớn nhất có thể lãng phí bandwidth và memory. Có thể dùng header cố định chứa payload length rồi dùng `LengthFieldBasedFrameDecoder`, hoặc delimiter framing cho text protocol. Chọn framing dựa trên hợp đồng protocol, không chỉ vì decoder nào dễ viết hơn.

## 7. Đặt FixedLengthFrameDecoder trong pipeline TLS

### 7.1. Thứ tự inbound và outbound

Với TCP+TLS, TLS giải mã ciphertext thành plaintext byte stream trước khi decoder ứng dụng định khung. Một pipeline khái quát:

```text
HEAD
  SslHandler                      TLS decrypt/encrypt
  FixedLengthFrameDecoder(16)     plaintext stream → 16-byte frame
  FixedRecordDecoder              frame → FixedRecord
  FixedRecordEncoder              FixedRecord → 16-byte bytes
  BusinessHandler
TAIL
```

Inbound đi HEAD → TAIL: `SslHandler` giải mã, sau đó `FixedLengthFrameDecoder` tách frame. Outbound từ `BusinessHandler` đi ngược về HEAD: encoder tạo record bytes, rồi `SslHandler` mã hóa trước khi ghi socket.

Nếu đặt frame decoder trước `SslHandler` trên inbound, nó sẽ nhìn ciphertext thay vì plaintext protocol; việc chia frame sẽ sai vì TLS record boundary không đồng nghĩa application frame boundary.

### 7.2. TLS handshake không phải application readiness

`SslHandler.handshakeFuture()` báo kết quả TLS handshake. Một Channel active không nhất thiết TLS handshake đã hoàn tất. Nếu ứng dụng chỉ được phép gửi business record sau khi TLS sẵn sàng, hãy gate request theo handshake completion và xử lý handshake failure/timeout. Fixed-length framing không thay thế certificate validation, hostname verification hoặc xác thực peer.

## 8. UDP: datagram boundary khác fixed-length TCP stream

UDP đã giữ ranh giới từng datagram. Mỗi `DatagramPacket` là một packet riêng; không cần decoder tích lũy các lần read để ghép một datagram thành stream frame như TCP.

Có thể dùng một handler kiểm tra packet phải đúng kích thước:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

public final class FixedDatagramHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    private static final int PACKET_BYTES = 16;

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        int size = packet.content().readableBytes();
        if (size != PACKET_BYTES) {
            // Drop packet sai định dạng và ghi metric có giới hạn.
            return;
        }

        // Parse packet.content() trong callback.
        // Wrapper DatagramPacket sẽ được auto-release sau callback.
    }
}
```

Không dùng `FixedLengthFrameDecoder` như thể UDP là TCP stream. Nếu protocol UDP có fragmentation/reassembly ở tầng ứng dụng, đó là một cơ chế riêng với packet ID, fragment index, timeout và giới hạn memory. UDP cũng không bảo đảm packet delivery, thứ tự hay không trùng lặp.

## 9. Giới hạn và bảo mật của fixed-size framing

### 9.1. Kích thước cố định là một giới hạn tốt, nhưng phải chọn hợp lý

Frame size cố định giúp biết trước kích thước mỗi record và đơn giản hóa parser. Tuy vậy, nếu chọn 1 MiB cho mọi frame trong khi phần lớn message chỉ cần 100 byte, hệ thống sẽ lãng phí bandwidth và buffer capacity.

Khi chọn frame size, cần xét:

- Payload lớn nhất thực sự cần thiết.
- Số connections đồng thời và số frame in-flight.
- Chi phí padding/bandwidth.
- TLS overhead và batch size.
- Outbound queue/backpressure.
- Thời gian nhận đủ một frame từ client chậm.

Một ước lượng sơ bộ cho payload đang chờ: `connectionCount × bytes giữ trung bình mỗi connection`. Đây không phải công thức chính xác cho RSS vì allocator có capacity/fragmentation và nhiều connection có thể không cùng giữ một frame hoàn chỉnh, nhưng giúp nhận ra tác động của frame size lớn.

### 9.2. Slow sender và incomplete frame

Một peer có thể kết nối rồi gửi 1 byte trong frame 16 KiB, sau đó dừng. Decoder cần giữ các byte đã nhận cho tới khi frame hoàn chỉnh hoặc Channel đóng. Với nhiều peers, incomplete cumulation có thể tiêu thụ memory và connection slots.

Dùng:

- Read/idle timeout và deadline nhận đủ frame.
- Giới hạn số connections và request in-flight.
- Frame size vừa đủ, không đặt quá lớn.
- Metrics incomplete frame và thời gian chờ.
- Admission control và chính sách close cho slow/malicious peer.

`FixedLengthFrameDecoder` không tự tạo deadline nghiệp vụ cho một frame thiếu byte. Cần handler timeout hoặc cơ chế quản lý lifecycle phù hợp.

### 9.3. Fixed decoder không xác thực nội dung

Decoder cắt mỗi N byte bất kể nội dung có hợp lệ không. Một frame 16 byte có magic sai vẫn được phát như frame 16 byte; decoder nghiệp vụ phải kiểm tra magic, version, flags, type, reserved bytes và checksum nếu protocol quy định.

Nếu stream bắt đầu lệch một byte do sender/receiver không thống nhất format hoặc parser upstream sai, fixed-length decoder tiếp tục chia theo các nhóm N byte và có thể **mất đồng bộ lâu dài**. TCP không tự chèn/xóa byte; lỗi thường đến từ framing/configuration/protocol mismatch hoặc dữ liệu đầu vào không hợp lệ.

Protocol cần khả năng phục hồi có thể dùng magic marker, checksum, sequence number và custom resynchronization policy. Không thể mong `FixedLengthFrameDecoder` tự tìm lại ranh giới sau một frame bị hỏng.

### 9.4. Frame incomplete khi Channel đóng

Nếu peer đóng connection trước khi gửi đủ frame, decoder không có đủ byte để phát một frame hoàn chỉnh. Ứng dụng cần định nghĩa chính sách: ghi metric, coi là request dở dang, hủy session hoặc báo lỗi protocol tùy yêu cầu.

Không được giả định decoder sẽ tự phát frame cuối với byte padding; cũng không được xử lý phần byte dở dang như một record hoàn chỉnh. Nếu protocol cần báo lỗi cụ thể khi đóng giữa frame, hãy bổ sung lifecycle/error handling và integration test cho close giữa frame.

## 10. ByteBuf ownership và reference counting

### 10.1. Frame output là một ByteBuf mới theo contract decoder

`FixedLengthFrameDecoder` phát các frame `ByteBuf` qua pipeline. Trong implementation Netty 4.1.x thông dụng, frame được tạo từ vùng cumulation bằng một retained slice có đúng `frameLength` byte; vì vậy output giữ reference hợp lệ độc lập với reference mà decoder dùng để quản lý cumulation. Downstream phải xử lý đúng ownership. Với handler:

```java
public final class FixedFrameConsumer
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf frame) {
        int type = frame.getUnsignedByte(0);
        // Parse nhanh trong callback.
        // SimpleChannelInboundHandler mặc định auto-release frame.
    }
}
```

Không cần release thủ công trong callback trên. Nếu lưu frame cho worker, phải copy hoặc retain đúng lifetime.

Vòng đời khái quát:

```mermaid
sequenceDiagram
    participant D as FixedLengthFrameDecoder
    participant B as Cumulation ByteBuf
    participant H as Downstream handler
    D->>B: readRetainedSlice(frameLength)
    Note over B: Một reference bổ sung cho frame output
    D->>H: Phát frame ByteBuf
    H->>H: Đọc trong callback
    H->>H: autoRelease frame sau callback
    Note over B: Reference của cumulation được quản lý riêng
```

### 10.2. Forward frame sang handler khác

Nếu `SimpleChannelInboundHandler<ByteBuf>` chấp nhận frame và muốn forward cùng object:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
    ctx.fireChannelRead(frame.retain());
}
```

Reference mới được chuyển cho handler kế tiếp; reference inbound ban đầu được auto-release khi callback kết thúc. Nếu dùng `ChannelInboundHandlerAdapter` và chuyển nguyên ownership bằng `ctx.fireChannelRead(frame)`, không release cùng reference sau khi forward.

### 10.3. Echo frame

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
    // Encoder outbound (nếu cần) phải nằm đúng phía HEAD.
    ctx.writeAndFlush(frame.retain());
}
```

Nếu protocol yêu cầu gửi lại 16 byte nguyên vẹn, outbound path cần đảm bảo frame được gửi đúng kích thước và qua TLS nếu đang bật. Nếu encoder tạo một record mới từ domain object, hãy tạo output buffer mới; không dùng cùng input buffer sau auto-release mà thiếu retain.

## 11. Kiểm thử FixedLengthFrameDecoder bằng EmbeddedChannel

`EmbeddedChannel` cho phép đưa nhiều chunk inbound vào pipeline trong bộ nhớ và đọc từng frame ở cuối pipeline. Test cần release mọi `ByteBuf` đã lấy ra vì test là consumer sở hữu các frame đó.

### 11.1. Test 1 — một frame bị chia thành hai chunk

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FixedLengthFrameDecoderTest {

    @Test
    void emitsFrameOnlyAfterAllBytesArrive() {
        EmbeddedChannel ch =
            new EmbeddedChannel(new FixedLengthFrameDecoder(8));

        try {
            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {1, 2, 3}));
            assertNull(ch.readInbound()); // Mới có 3/8 byte.

            ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[] {4, 5, 6, 7, 8}));

            ByteBuf frame = ch.readInbound();
            assertNotNull(frame);
            try {
                assertEquals(8, frame.readableBytes());
                assertEquals(1, frame.getUnsignedByte(0));
                assertEquals(8, frame.getUnsignedByte(7));
            } finally {
                frame.release();
            }

            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test chứng minh decoder không phát một frame khi mới có 3 byte; sau chunk thứ hai, tổng cộng 8 byte thì frame được phát.

### 11.2. Test 2 — hai frame trong một inbound chunk

```java
@Test
void emitsMultipleFramesFromOneChunk() {
    EmbeddedChannel ch =
        new EmbeddedChannel(new FixedLengthFrameDecoder(4));

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
            1, 2, 3, 4,
            5, 6, 7, 8
        }));

        ByteBuf first = ch.readInbound();
        ByteBuf second = ch.readInbound();
        try {
            assertNotNull(first);
            assertNotNull(second);
            assertEquals(4, first.readableBytes());
            assertEquals(4, second.readableBytes());
            assertEquals(1, first.getUnsignedByte(0));
            assertEquals(5, second.getUnsignedByte(0));
        } finally {
            if (first != null) first.release();
            if (second != null) second.release();
        }

        assertNull(ch.readInbound());
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Đây là phương thức test thứ hai đặt cùng class ở trên. Nó xác nhận ranh giới frame do decoder quy định, không phụ thuộc số lần write inbound.

### 11.3. Test 3 — frame còn dư qua nhiều chunk và phần dư bắt đầu frame tiếp theo

```java
@Test
void preservesRemainderForNextFrame() {
    EmbeddedChannel ch =
        new EmbeddedChannel(new FixedLengthFrameDecoder(4));

    try {
        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
            10, 11, 12, 13, 20, 21
        }));

        ByteBuf first = ch.readInbound();
        assertNotNull(first);
        try {
            assertEquals(10, first.getUnsignedByte(0));
            assertEquals(4, first.readableBytes());
        } finally {
            first.release();
        }

        assertNull(ch.readInbound()); // Hai byte đầu frame thứ hai còn thiếu.

        ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {22, 23}));
        ByteBuf second = ch.readInbound();
        assertNotNull(second);
        try {
            assertEquals(20, second.getUnsignedByte(0));
            assertEquals(23, second.getUnsignedByte(3));
        } finally {
            second.release();
        }
    } finally {
        ch.finishAndReleaseAll();
    }
}
```

Test này cho thấy một chunk có thể chứa một frame hoàn chỉnh cộng một phần frame tiếp theo. Phần dư không bị mất khi decoder phát frame đầu.

### 11.4. Test 4 — cấu hình frame length không hợp lệ

```java
import io.netty.handler.codec.FixedLengthFrameDecoder;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FixedLengthConfigurationTest {
    @Test
    void frameLengthMustBePositive() {
        assertThrows(
            IllegalArgumentException.class,
            () -> new FixedLengthFrameDecoder(0)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> new FixedLengthFrameDecoder(-1)
        );
    }
}
```

Một frame length bằng 0 không tạo được ranh giới tiến triển; giá trị âm cũng không hợp lệ. Test này kiểm tra cấu hình decoder, không phải protocol semantic validation.

### 11.5. Test 5 — decoder nghiệp vụ phát hiện magic sai

Với `FixedRecordDecoder` ở mục 5, tạo một frame 16 byte nhưng magic khác `0xCAFE`. Dùng `EmbeddedChannel(new FixedRecordDecoder())`, gửi frame, chạy pending tasks và xác nhận pipeline báo lỗi theo contract exception handler/version Netty đang dùng. Nếu test bắt exception trực tiếp, hãy kiểm tra đúng behavior của `EmbeddedChannel` và exception propagation ở phiên bản dự án; trong production, `exceptionCaught` nên có policy close và metric.

### 11.6. Test 6 — Channel đóng khi frame chưa đủ

Gửi 5 byte vào decoder 8 byte rồi đóng Channel. Không có frame hoàn chỉnh được phát. Kiểm tra cumulation/buffer được dọn theo lifecycle của decoder và ứng dụng ghi nhận request dở dang nếu protocol yêu cầu. Đây là test tốt để phát hiện ứng dụng vô tình giữ một buffer bên ngoài pipeline; không giả định `FixedLengthFrameDecoder` sẽ tự tạo exception nghiệp vụ cho mọi incomplete frame khi close.

### 11.7. Test giới hạn của EmbeddedChannel

`EmbeddedChannel` kiểm tra logic cumulation/segmentation ở pipeline. Nó không mô phỏng đầy đủ TCP packetization của kernel, retransmission, congestion control, TLS handshake thật, network latency hoặc slow-reader pressure. Cần bổ sung loopback/integration/load test cho các hành vi phụ thuộc socket và OS.

## 12. So sánh các chiến lược framing

| Chiến lược | Ranh giới message | Ưu điểm | Hạn chế | Netty codec thường dùng |
| --- | --- | --- | --- | --- |
| **Fixed length** | Mọi frame có đúng N byte. | Parser đơn giản, size dự đoán được. | Padding/lãng phí; không linh hoạt; sai offset có thể desync. | `FixedLengthFrameDecoder`. |
| **Length field** | Header mang độ dài payload/frame. | Payload biến thiên, hiệu quả bandwidth. | Phải validate length và giới hạn frame. | `LengthFieldBasedFrameDecoder` / prepender. |
| **Delimiter** | Kết thúc bằng byte/chuỗi phân cách. | Hợp với text protocol, dễ đọc. | Escape delimiter, frame dài, charset. | `DelimiterBasedFrameDecoder`, `LineBasedFrameDecoder`. |
| **Custom state machine** | Quy tắc protocol riêng. | Hỗ trợ magic, version, checksum, optional fields. | Nhiều code và test hơn. | `ByteToMessageDecoder`. |
| **UDP datagram** | Một datagram là một packet. | Boundary đã có ở transport. | Loss/reorder/duplicate; giới hạn packet size. | `DatagramPacket` handler. |

### 12.1. Khi nào fixed length phù hợp?

- Binary record có cấu trúc cố định theo thiết kế thiết bị/protocol.
- Telemetry hoặc message có schema kích thước cố định.
- Protocol cũ yêu cầu record width không đổi.
- Một số message control nhỏ có layout xác định trước.

### 12.2. Khi nào không nên ép fixed length?

- Payload có kích thước biến thiên đáng kể.
- Text protocol không có padding semantics.
- Message lớn với phần lớn payload rất nhỏ.
- Protocol cần forward compatibility qua optional fields.
- Cần truyền streaming content không biết trước độ dài.

Với các trường hợp đó, length-field framing, delimiter framing hoặc custom decoder có thể phù hợp hơn.

## 13. Lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Handler nhận frame nhỏ hơn N | Handler chạy trước frame decoder hoặc code đọc một chunk thô. | Đặt decoder trước business handler. |
| Một frame bị xử lý nhiều lần/ghép sai | Giả định một read = một message hoặc tự giữ chunk sai cách. | Dùng decoder tích lũy chuẩn và test fragmentation. |
| Hai frame bị gộp thành một | Không dùng frame decoder hoặc frame size sai. | Xác minh protocol size theo byte. |
| Frame bị cắt sai khi có UTF-8 | Dùng số ký tự thay số byte. | Encode đúng charset rồi tính byte length. |
| Tất cả frame sau một vị trí đều sai | Hai phía cấu hình N khác nhau hoặc stream bắt đầu lệch. | Kiểm tra version/config/magic; thiết kế resync nếu cần. |
| Frame có đúng N byte nhưng dữ liệu sai | Decoder framing không validate field. | Thêm typed decoder validate magic/version/type/checksum. |
| Memory tăng khi client gửi dở frame | Cumulation bị giữ bởi slow sender. | Timeout, frame size, connection cap. |
| Direct memory tăng khi client đọc chậm | Outbound pending queue và response buffers. | Watermark, isWritable, producer throttling. |
| Frame echo không có header | Thiếu outbound encoder/LengthFieldPrepender. | Bố trí encoder trên đường outbound. |
| TLS client không parse được frame | Frame decoder đặt trước TLS decrypt hoặc encoder bypass SslHandler. | Đặt SslHandler gần HEAD đúng thứ tự. |
| ByteBuf leak sau test | Không release frame đọc từ readInbound/readOutbound. | Test consumer release đúng reference. |
| Packet UDP bị chờ để ghép frame | Dùng sai giả định TCP stream cho datagram. | Validate từng DatagramPacket riêng. |

## 14. Hiệu năng, memory và backpressure

### 14.1. Frame size ảnh hưởng trực tiếp tới capacity

Fixed frame đơn giản hóa kích thước message, nhưng frame càng lớn thì phần dữ liệu chưa hoàn chỉnh cần tích lũy có thể càng lớn. Với nhiều Channel, memory pressure phụ thuộc số connections, bytes đã nhận, allocator capacity và số frame đang chờ consumer.

Đừng chỉ tính `frameLength × connectionCount` rồi xem đó là RSS chính xác: Netty allocator có chunk/size classes, nhiều Channel có thể không giữ đủ frame, và các buffers khác cũng tồn tại. Tuy vậy, công thức thô này hữu ích để thấy vì sao frame 1 MiB trên hàng chục nghìn connections cần cân nhắc kỹ.

### 14.2. Outbound backpressure

Nếu peer đọc chậm, response frame có thể nằm trong outbound buffer. Cấu hình `WriteBufferWaterMark` tạo tín hiệu writable/non-writable:

```java
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Watermark **không tự chặn** ứng dụng gọi write vô hạn. Business producer phải kiểm tra `channel.isWritable()` hoặc phản ứng trong `channelWritabilityChanged()`, giới hạn queue và deadline. Không dùng `Thread.sleep()` hoặc `Future.get()` trong EventLoop để đợi channel writable.

### 14.3. Metrics nên theo dõi

- Frame size distribution (nếu protocol có nhiều profile).
- Incomplete frame count và thời gian chờ frame.
- Decoder errors: invalid magic/version/type.
- Active connections và connections idle/slow.
- Pending outbound bytes, số lần channel non-writable.
- Heap/direct allocator metrics, RSS và cgroup memory.
- Requests in-flight, queue depth, timeout, throughput và p95/p99 latency.

FixedLengthFrameDecoder giảm độ phức tạp cắt frame, nhưng không thay thế admission control, timeout hay resource quotas.

## 15. Bài thực hành và câu hỏi tự kiểm tra

### 15.1. Bài tập A — fixed record 16 byte

Tạo protocol 16 byte gồm magic 2 byte, version 1 byte, type 1 byte, request ID 4 byte và payload 8 byte. Viết `FixedLengthFrameDecoder(16)`, `FixedRecordDecoder` và `FixedRecordEncoder`. Kiểm tra round-trip bằng `EmbeddedChannel` và xác minh encoder luôn tạo đúng 16 byte.

### 15.2. Bài tập B — fragmentation/coalescing

Viết test gửi một frame qua 4 chunk khác nhau, rồi test gửi 10 frame trong cùng một chunk. Kiểm tra số lượng output và byte của từng frame. Không giả định số lần `writeInbound` bằng số frame.

### 15.3. Bài tập C — UTF-8 padding

Tạo field 32 byte zero-padded. Encode tiếng Việt có dấu; xác minh độ dài byte sau UTF-8, không dùng `String.length()`. Thử chuỗi vượt 32 byte và byte NUL trong nội dung; định nghĩa policy reject rõ ràng.

### 15.4. Bài tập D — TLS và outbound

Lắp `SslHandler`, frame decoder, typed decoder, encoder và business handler theo đúng chiều. Dùng TLS integration test xác minh handshake trước khi gửi business message; quan sát frame plaintext sau decrypt và bytes được mã hóa outbound.

### 15.5. Bài tập E — slow sender và memory

Cho client gửi một frame 16 KiB rất chậm. Đo số incomplete frames, thời gian chờ và memory. Thêm read timeout, connection cap và metric. Giải thích tại sao fixed-size frame vẫn có thể gây resource exhaustion nếu giữ nhiều incomplete cumulations.

### 15.6. Câu hỏi tự kiểm tra

1. Vì sao TCP không bảo toàn ranh giới giữa các lần write?
2. `FixedLengthFrameDecoder(16)` tính 16 theo byte hay ký tự?
3. Một frame có thể bị chia qua bao nhiêu lần socket read?
4. Một lần read có thể chứa bao nhiêu frame?
5. Decoder làm gì khi readableBytes nhỏ hơn frameLength?
6. `FixedLengthFrameDecoder` có validate magic, version hay checksum không?
7. Vì sao hai phía dùng frame size khác nhau có thể làm toàn bộ stream lệch?
8. Khi field là UTF-8 fixed-width, vì sao không dùng `String.length()`?
9. Padding zero phải có contract nào để decode không làm mất dữ liệu?
10. `FixedLengthFrameDecoder` có phải outbound encoder không?
11. Encoder nên nằm ở đâu so với business handler khi dùng `ctx.writeAndFlush()`?
12. TLS handler nên đứng ở đâu để framing xử lý plaintext?
13. UDP có cần FixedLengthFrameDecoder để ghép packet không?
14. Khi Channel đóng giữa frame, ứng dụng nên xử lý incomplete record thế nào?
15. Vì sao fixed frame size lớn có thể tăng memory pressure ở nhiều connections?
16. `WriteBufferWaterMark` có tự ngăn mọi outbound write không?
17. Downstream `SimpleChannelInboundHandler<ByteBuf>` phải làm gì nếu muốn giữ frame sau callback?
18. Những trường hợp nào nên chọn length-field hoặc delimiter framing thay fixed-length?
19. EmbeddedChannel xác minh được segmentation/cumulation logic nào và không mô phỏng được điều gì của TCP thật?
20. Vì sao cần kiểm thử slow sender/slow reader cùng với frame decoder?

**Kết luận:** `FixedLengthFrameDecoder` là lựa chọn rõ ràng khi protocol quy định mỗi message có **đúng N byte**. Nó xử lý việc TCP chia nhỏ hoặc gộp byte bằng cơ chế tích lũy và phát từng frame hoàn chỉnh. Tuy nhiên, nó chỉ tạo ranh giới; typed decoder vẫn phải validate nội dung, encoder phải tạo đúng số byte, TLS phải nằm đúng thứ tự và ứng dụng phải quản lý ByteBuf ownership, timeout, backpressure cùng giới hạn tài nguyên. Chọn fixed-size khi record thực sự cố định; với payload biến thiên, dùng chiến lược framing phù hợp hơn.
