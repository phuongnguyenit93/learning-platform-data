# Compression, serialization và thứ tự codec

Trong module **`RUNTIME_NETWORK_ENGINE_NETTY`**, chúng ta xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và các transport TCP/UDP; đồng thời rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Ở chương **Codec và định khung**, bài này kết hợp ba công việc: **serialization**, **compression** và **framing**.

Một ứng dụng biến object nghiệp vụ thành bytes, nén bytes để giảm dung lượng truyền, rồi đóng khung để receiver biết một message kết thúc ở đâu. Ba bước phải diễn ra **đúng thứ tự** ở cả hai chiều. Trong Netty, inbound event đi từ đầu pipeline về cuối, còn outbound write đi theo chiều ngược lại. Nếu đặt codec sai, hệ thống có thể giải nén trước khi nhận đủ frame, deserialize dữ liệu còn nén, thêm length header vào sai lớp hoặc vô tình bỏ qua TLS.

Bài dùng giao thức TCP minh họa: **length-prefixed frame → gzip-compressed payload → serialized message**. Phía gửi thực hiện serialization, compression rồi framing; phía nhận làm ngược lại. Ta xây dựng codec có giới hạn kích thước, kiểm soát expansion ratio, kiểm tra version/payload và kiểm thử round-trip bằng `EmbeddedChannel`.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt framing, serialization và compression.
2. Giải thích inbound/outbound traversal trong `ChannelPipeline` và lý do outbound codec được đặt theo thứ tự đảo ngược.
3. Dùng `LengthFieldBasedFrameDecoder` và `LengthFieldPrepender` cho length-prefixed framing.
4. Serialize message thành bytes có version, request ID và payload length.
5. Nén/giải nén từng frame bằng codec GZIP có giới hạn dữ liệu giải nén.
6. Phát hiện frame quá lớn, length không hợp lệ, version không hỗ trợ và dữ liệu dư.
7. Phân biệt nén độc lập từng message với nén stream liên tục.
8. Đặt codec đúng khi có `SslHandler`.
9. Quản lý ownership/reference count của ByteBuf qua encoder/decoder.
10. Kiểm thử thứ tự codec, partial TCP frames, malformed input và round-trip bằng `EmbeddedChannel`.
11. Đánh giá CPU, latency, memory và bandwidth trước khi bật compression.

## 2. Ba vấn đề khác nhau: framing, serialization, compression

Ba khái niệm thường bị gộp thành “codec”, nhưng chúng trả lời các câu hỏi khác nhau.

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| **Framing** | Một message bắt đầu/kết thúc ở đâu trong byte stream? | Length prefix, delimiter, fixed-length frame |
| **Serialization** | Object/field nghiệp vụ biểu diễn thành bytes thế nào? | Protobuf, JSON, CBOR, custom binary |
| **Compression** | Làm sao biểu diễn cùng nội dung với ít bytes hơn? | GZIP, zlib/DEFLATE, LZ4, Zstandard |

TCP cung cấp **byte stream**, không cung cấp ranh giới message. Một lần `writeAndFlush()` ở client có thể được nhận thành nhiều lần `channelRead()`, hoặc nhiều lần write có thể được gom vào một lần đọc. Vì vậy framing phải giải quyết ranh giới trước khi tầng nghiệp vụ xử lý message.

Serialization cần schema rõ ràng: version, field type, length, encoding và quy tắc tương thích. Compression là phép biến đổi bytes; receiver phải biết thuật toán/wrapper và có giới hạn tài nguyên khi giải nén.

### Thứ tự xử lý logic

```text
Chiều gửi:
Object -> Serialization -> Compression -> Framing -> TLS -> TCP

Chiều nhận:
TCP -> TLS -> Deframing -> Decompression -> Deserialization -> Object
```

Trong giao thức minh họa:

- Serialization tạo payload nhị phân có version, request ID và text.
- GZIP nén **toàn bộ payload đã serialize** của từng message.
- Length prefix ghi số byte của **payload sau nén**.
- TLS (nếu bật) mã hóa bytes đã framing.
- Receiver giải mã TLS, tách frame, giải nén rồi deserialize.

**Length prefix trong bài là độ dài compressed payload**, không phải độ dài text trước nén. Đây là một phần của protocol contract; cả hai phía phải thống nhất.

## 3. Hai chiều trong Netty ChannelPipeline

Các handler được xếp từ head đến tail. Inbound event đi từ head tới tail; outbound operation đi ngược về head, bắt đầu từ vị trí gọi write.

```mermaid
flowchart LR
    H["Head / transport"] --> S["SslHandler"] --> FD["Frame Decoder"] --> FE["Frame Encoder"] --> GD["GZIP Decoder"] --> GE["GZIP Encoder"] --> SD["Serializer Decoder"] --> SE["Serializer Encoder"] --> B["Business Handler"] --> T["Tail"]
    H -. "Inbound: trái -> phải" .-> B
    B -. "Outbound: phải -> trái" .-> H
```

Outbound business message:

1. `ChatMessageEncoder` biến object thành ByteBuf.
2. `GzipFrameEncoder` nén serialized bytes.
3. `LengthFieldPrepender` thêm length prefix cho compressed bytes.
4. `SslHandler` mã hóa nếu TLS bật.
5. Transport ghi ra socket.

Inbound:

1. `SslHandler` giải mã TLS record.
2. `LengthFieldBasedFrameDecoder` chờ đủ frame và bỏ header length.
3. `GzipFrameDecoder` giải nén compressed frame.
4. `ChatMessageDecoder` biến serialized bytes thành object.
5. Business handler xử lý object.

Một pipeline có thể được lắp theo thứ tự:

```java
pipeline.addLast("ssl", sslHandler);
pipeline.addLast("frameDecoder", frameDecoder);
pipeline.addLast("frameEncoder", frameEncoder);
pipeline.addLast("gzipDecoder", gzipDecoder);
pipeline.addLast("gzipEncoder", gzipEncoder);
pipeline.addLast("messageDecoder", messageDecoder);
pipeline.addLast("messageEncoder", messageEncoder);
pipeline.addLast("business", businessHandler);
```

Inbound-only handler bị bỏ qua trong outbound traversal và outbound-only handler bị bỏ qua trong inbound traversal. Vì vậy **đừng xếp pipeline chỉ theo thứ tự tên encoder/decoder**; hãy vẽ cả hai chiều và xác định kiểu dữ liệu tại từng điểm.

## 4. Ví dụ protocol: version + request ID + text

Payload đã serialize trước nén:

```text
+---------+----------------+------------------+----------------+
| version | requestId      | textLength       | UTF-8 text     |
| 1 byte  | 8 bytes        | 4 bytes          | N bytes        |
+---------+----------------+------------------+----------------+

Sau đó:
GZIP(serialized payload)

Trên TCP:
+----------------------+------------------------------+
| compressedLength     | GZIP(serialized payload)     |
| 4-byte big-endian    | compressedLength bytes       |
+----------------------+------------------------------+
```

| Trường | Kích thước | Quy tắc |
|---|---:|---|
| `version` | 1 byte | Ví dụ hiện tại là 1; version khác cần reject hoặc xử lý theo schema |
| `requestId` | 8 byte | Tương quan request/response, không phải authentication |
| `textLength` | 4 byte | Số byte UTF-8, không phải số ký tự Java |
| `text` | Biến đổi | Giới hạn kích thước và kiểm tra encoding |
| `compressedLength` | 4 byte ngoài cùng | Độ dài GZIP payload trên wire |

Số nguyên trong ví dụ dùng big-endian mặc định của `writeInt/readInt` và `writeLong/readLong`. Nếu protocol chọn little-endian, hai phía phải dùng cùng API và cùng quy tắc.

## 5. Length-field framing trước khi giải nén

TCP có thể chia frame thành nhiều phần. Decoder phải tích lũy bytes cho đến khi có đủ length header và body.

```java
new LengthFieldBasedFrameDecoder(
    1_048_576, // maxFrameLength, gồm cả length header
    0,         // lengthFieldOffset
    4,         // lengthFieldLength
    0,         // lengthAdjustment
    4          // initialBytesToStrip
);

new LengthFieldPrepender(4);
```

Các tham số:

- `maxFrameLength`: tổng chiều dài frame tối đa, **bao gồm 4 byte header**.
- `lengthFieldOffset=0`: length field bắt đầu tại byte đầu.
- `lengthFieldLength=4`: field chứa chiều dài payload dài 4 byte.
- `lengthAdjustment=0`: giá trị length đúng bằng số byte payload.
- `initialBytesToStrip=4`: bỏ header trước khi chuyển compressed payload tới decoder tiếp theo.
- `LengthFieldPrepender(4)` thêm length 4 byte cho message outbound mà nó nhận.

**Framing phải xảy ra trước decompression ở inbound.** Nếu đưa compressed bytes vào decompressor trước khi biết một compressed frame hoàn chỉnh, decoder có thể nhầm ranh giới message hoặc giữ trạng thái không phù hợp protocol per-message.

Frame length là dữ liệu không tin cậy. Cần giới hạn max frame, read/idle timeout cho frame dang dở, quota connection/cumulation và policy đóng Channel khi protocol sai. Không cấp phát trực tiếp theo length do peer gửi trước khi validate.

## 6. Serialization: định dạng rõ ràng và có version

Serialization chuyển message nghiệp vụ thành bytes. Format cần được xem như **giao thức lâu dài**, không phải chi tiết nội bộ của một class Java.

| Định dạng | Ưu điểm | Cần chú ý |
|---|---|---|
| Custom binary | Compact, kiểm soát chính xác | Tự quản lý version, length, compatibility và validation |
| Protocol Buffers | Schema rõ, hỗ trợ evolution | Quản lý field numbers và compatibility |
| JSON | Dễ debug, tương thích rộng | Verbose; cần validate number/type |
| CBOR/MessagePack | Binary representation, hỗ trợ nhiều kiểu | Thống nhất schema và parser limits |
| Java native serialization | Có sẵn trong Java | Không nên dùng cho dữ liệu từ peer không tin cậy |

**Không dùng Java native serialization làm giao thức mặc định cho client không tin cậy.** Deserialization có thể kích hoạt logic của class và tạo rủi ro gadget. Nếu duy trì legacy protocol, cần allowlist/filter type, giới hạn kích thước và đánh giá bảo mật cụ thể. Ưu tiên schema explicit với parser có giới hạn.

Schema nên xác định version, field length, byte order, null/empty semantics, field optional, encoding và cách xử lý trailing bytes. Không dùng request ID làm bằng chứng xác thực. Số byte UTF-8 khác số ký tự Unicode.

## 7. Serializer/deserializer cho ChatMessage

Định nghĩa object bất biến:

```java
import java.util.Objects;

public final class ChatMessage {
    private final long requestId;
    private final String text;

    public ChatMessage(long requestId, String text) {
        this.requestId = requestId;
        this.text = Objects.requireNonNull(text, "text");
    }

    public long requestId() {
        return requestId;
    }

    public String text() {
        return text;
    }
}
```

Serializer ghi version, request ID, độ dài text và UTF-8 bytes:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.nio.charset.StandardCharsets;

public final class ChatMessageEncoder
        extends MessageToByteEncoder<ChatMessage> {

    static final int VERSION = 1;
    static final int MAX_TEXT_BYTES = 512 * 1024;

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ChatMessage message,
                          ByteBuf out) {
        byte[] text = message.text().getBytes(StandardCharsets.UTF_8);

        if (text.length > MAX_TEXT_BYTES) {
            throw new TooLongFrameException("Text field too large");
        }

        out.writeByte(VERSION);
        out.writeLong(message.requestId());
        out.writeInt(text.length);
        out.writeBytes(text);
    }
}
```

`MessageToByteEncoder` quản lý input message nếu đó là object reference-counted được encoder chấp nhận. `ChatMessage` ở đây là object thông thường. ByteBuf `out` do Netty cung cấp; không tự release nó.

Deserializer kiểm tra version và length:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

public final class ChatMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int HEADER_BYTES =
        1 + Long.BYTES + Integer.BYTES;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in,
                          List<Object> out) {
        if (in.readableBytes() < HEADER_BYTES) {
            throw new CorruptedFrameException(
                "Serialized message header is incomplete"
            );
        }

        int version = in.readUnsignedByte();
        if (version != ChatMessageEncoder.VERSION) {
            throw new CorruptedFrameException(
                "Unsupported version: " + version
            );
        }

        long requestId = in.readLong();
        int textLength = in.readInt();

        if (textLength < 0 ||
                textLength > ChatMessageEncoder.MAX_TEXT_BYTES ||
                in.readableBytes() != textLength) {
            throw new CorruptedFrameException(
                "Invalid text length: " + textLength
            );
        }

        String text = in.toString(
            in.readerIndex(), textLength, StandardCharsets.UTF_8
        );
        in.skipBytes(textLength);

        out.add(new ChatMessage(requestId, text));
    }
}
```

Trong pipeline của bài, `LengthFieldBasedFrameDecoder` đã bảo đảm frame hoàn chỉnh; `ChatMessageDecoder` xác minh cấu trúc serialized payload. Nếu protocol phải reject UTF-8 malformed thay vì thay bằng ký tự thay thế, dùng `CharsetDecoder` với `CodingErrorAction.REPORT`.

**Không đọc length rồi cấp phát mảng trước khi kiểm tra giới hạn.** Length từ network là untrusted input. Ví dụ chỉ tạo String sau khi đã xác minh độ dài còn lại đúng bằng field length.

## 8. Compression độc lập từng frame

Bài sử dụng **per-frame compression**: mỗi serialized message được nén thành một GZIP member riêng, sau đó mới thêm length prefix. Khi nhận, frame decoder tách đúng một compressed message rồi GZIP decoder giải nén message đó.

```text
Outbound:
ChatMessage
 -> ChatMessageEncoder
 -> serialized ByteBuf
 -> GzipFrameEncoder
 -> compressed ByteBuf (một GZIP member)
 -> LengthFieldPrepender
 -> TCP

Inbound:
TCP
 -> LengthFieldBasedFrameDecoder
 -> compressed ByteBuf của một frame
 -> GzipFrameDecoder
 -> serialized ByteBuf
 -> ChatMessageDecoder
 -> ChatMessage
```

Lợi ích:

- Mỗi message có ranh giới độc lập; decoder không giữ compression context qua request.
- Có thể đặt giới hạn compressed length, decompressed length và expansion ratio theo message.
- Dễ kiểm thử từng frame.
- Một frame lỗi có thể bị reject theo policy mà không nhất thiết làm hỏng state compression của frame khác.

Chi phí:

- Mỗi message có GZIP header/footer và chi phí khởi tạo stream.
- Với message nhỏ, compressed payload có thể lớn hơn dữ liệu gốc.
- Compression tiêu tốn CPU và có thể tăng latency.
- Không tận dụng dictionary/state xuyên nhiều message.

### Per-message khác stream compression

`JdkZlibEncoder`/`JdkZlibDecoder` và các codec compression Netty có thể duy trì state theo stream tùy cấu hình/cách dùng. Không được cắm stream compressor rồi mặc định nó tạo một compressed member độc lập cho mỗi frame.

Protocol phải xác định một trong hai kiểu:

- **Independent per-frame:** mỗi frame tự giải nén được, context reset theo frame.
- **Continuous stream:** một compression stream có state qua nhiều chunks/messages; cần quản lý flush, close, truncation và thứ tự.
- **Message-level compression:** application nén payload độc lập rồi gửi ByteBuf.

Sender và receiver phải thống nhất cùng mode. Nếu sender reset context mỗi message còn receiver giữ stream context, decode sẽ lỗi hoặc không hoàn tất.

## 9. Compression bomb và giới hạn giải nén

Compressed frame nhỏ có thể mở rộng thành dữ liệu rất lớn:

```text
Compressed input:      8 KiB
Decompressed output:   hàng trăm MiB
Wire frame:            vẫn chỉ 8 KiB + length header
```

Decoder an toàn cần:

1. Giới hạn compressed frame trước khi giải nén.
2. Giới hạn tuyệt đối số bytes giải nén cho mỗi message.
3. Có thể giới hạn expansion ratio để loại dữ liệu bất thường.
4. Có deadline/CPU budget hoặc quota theo connection và toàn server.
5. Không dùng `readAllBytes()` hoặc `transferTo()` vào vùng nhớ không giới hạn cho input từ peer.
6. Xử lý gzip bị cắt, CRC/footer sai và trailing bytes theo protocol.
7. Có policy đóng Channel khi payload lỗi.

**Expansion ratio không thay thế hard cap.** Ratio 1000:1 vẫn có thể tạo 1 GiB nếu compressed input đủ lớn; luôn có giới hạn tuyệt đối theo memory budget. Ratio quá thấp cũng có thể reject dữ liệu hợp lệ dễ nén, nên phải chọn theo use case.

## 10. Codec GZIP cho từng frame

Ta triển khai encoder nhận một serialized `ByteBuf` và phát một compressed `ByteBuf`. Decoder nhận **một frame đã được tách**, giải nén và phát một serialized `ByteBuf`.

### GzipFrameEncoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.handler.codec.TooLongFrameException;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.zip.GZIPOutputStream;

public final class GzipFrameEncoder
        extends MessageToMessageEncoder<ByteBuf> {

    static final int MAX_WIRE_FRAME_LENGTH = 1_048_576;
    static final int MAX_COMPRESSED_PAYLOAD =
        MAX_WIRE_FRAME_LENGTH - Integer.BYTES;

    @Override
    protected void encode(ChannelHandlerContext ctx,
                          ByteBuf msg,
                          List<Object> out) throws IOException {
        byte[] plain = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), plain);

        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        try (GZIPOutputStream gzip = new GZIPOutputStream(bytes)) {
            gzip.write(plain);
        }

        byte[] compressed = bytes.toByteArray();
        if (compressed.length > MAX_COMPRESSED_PAYLOAD) {
            throw new TooLongFrameException(
                "Compressed payload exceeds wire frame limit"
            );
        }

        ByteBuf result = ctx.alloc().buffer(compressed.length);
        boolean transferred = false;
        try {
            result.writeBytes(compressed);
            out.add(result);
            transferred = true;
        } finally {
            if (!transferred) {
                result.release();
            }
        }
    }
}
```

Encoder sao chép vùng readable vào mảng để minh họa API JDK GZIP đơn giản; không làm thay đổi reader index của input. Với throughput lớn, cần benchmark cách tích hợp stream/ByteBuf trực tiếp để giảm copy. `MessageToMessageEncoder` tự release input ByteBuf sau khi encode nếu message đã được chấp nhận; output được bàn giao cho pipeline.

### GzipFrameDecoder

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.util.List;
import java.util.zip.GZIPInputStream;

public final class GzipFrameDecoder
        extends MessageToMessageDecoder<ByteBuf> {

    private static final int MAX_DECOMPRESSED_BYTES = 1_048_576;
    private static final long MAX_EXPANSION_RATIO = 1_000L;
    private static final long RATIO_SLACK = 4_096L;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf msg,
                          List<Object> out) throws Exception {
        byte[] compressed = new byte[msg.readableBytes()];
        msg.getBytes(msg.readerIndex(), compressed);

        long ratioLimit =
            compressed.length * MAX_EXPANSION_RATIO + RATIO_SLACK;
        long maxAllowed = Math.min(
            MAX_DECOMPRESSED_BYTES, ratioLimit
        );

        byte[] plain;
        try (GZIPInputStream gzip = new GZIPInputStream(
                new ByteArrayInputStream(compressed));
             ByteArrayOutputStream bytes = new ByteArrayOutputStream()) {

            byte[] chunk = new byte[8192];
            long total = 0;
            int n;

            while ((n = gzip.read(chunk)) != -1) {
                total += n;
                if (total > maxAllowed) {
                    throw new IOException(
                        "Decompressed frame exceeds configured limit"
                    );
                }
                bytes.write(chunk, 0, n);
            }

            plain = bytes.toByteArray();
        } catch (IOException invalid) {
            throw new DecoderException(
                "Invalid or oversized GZIP frame", invalid
            );
        }

        ByteBuf result = ctx.alloc().buffer(plain.length);
        boolean transferred = false;
        try {
            result.writeBytes(plain);
            out.add(result);
            transferred = true;
        } finally {
            if (!transferred) {
                result.release();
            }
        }
    }
}
```

Decoder có hard cap 1 MiB và expansion ratio 1000:1 cộng slack 4 KiB. Các con số chỉ là **policy demo**, cần điều chỉnh theo schema, payload và memory budget. `GZIPInputStream` kiểm tra format gzip/CRC trong quá trình đọc; nếu protocol cấm trailing data hoặc chỉ chấp nhận đúng một member, cần kiểm tra chặt hơn theo parser và JDK version. Decoder copy qua byte array nên có overhead; benchmark sẽ cho biết khi nào cần implementation streaming ít copy hơn.
## 11. Lắp pipeline đúng thứ tự

Ta kết hợp các codec ở trên trong một hàm cài đặt:

```java
import io.netty.channel.ChannelHandler;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;
import io.netty.handler.ssl.SslContext;

static final int MAX_WIRE_FRAME_LENGTH = 1_048_576;

static void installCodecs(SocketChannel ch,
                          SslContext sslContext,
                          ChannelHandler businessHandler) {
    if (sslContext != null) {
        ch.pipeline().addLast(
            "ssl", sslContext.newHandler(ch.alloc())
        );
    }

    ch.pipeline()
        .addLast("frameDecoder",
            new LengthFieldBasedFrameDecoder(
                MAX_WIRE_FRAME_LENGTH, 0, 4, 0, 4
            ))
        .addLast("frameEncoder", new LengthFieldPrepender(4))
        .addLast("gzipDecoder", new GzipFrameDecoder())
        .addLast("gzipEncoder", new GzipFrameEncoder())
        .addLast("messageDecoder", new ChatMessageDecoder())
        .addLast("messageEncoder", new ChatMessageEncoder())
        .addLast("business", businessHandler);
}
```

`sslContext` có thể là null trong demo plain TCP. Với TLS, truyền `SslContext` đã cấu hình trust/certificate phù hợp; mỗi Channel tạo một `SslHandler` riêng qua `newHandler(ch.alloc())`.

### Kiểm tra thứ tự inbound

| Thứ tự | Handler | Input | Output |
|---:|---|---|---|
| 1 | `SslHandler` | TLS records | Plaintext bytes |
| 2 | `LengthFieldBasedFrameDecoder` | TCP byte stream | Một compressed frame |
| 3 | `GzipFrameDecoder` | GZIP member | Serialized payload |
| 4 | `ChatMessageDecoder` | Serialized payload | `ChatMessage` |
| 5 | Business handler | `ChatMessage` | Kết quả nghiệp vụ |

### Kiểm tra thứ tự outbound

Outbound đi ngược từ business:

| Thứ tự | Handler | Input | Output |
|---:|---|---|---|
| 1 | `ChatMessageEncoder` | `ChatMessage` | Serialized ByteBuf |
| 2 | `GzipFrameEncoder` | Serialized ByteBuf | Compressed ByteBuf |
| 3 | `LengthFieldPrepender` | Compressed ByteBuf | Length-prefixed frame |
| 4 | `SslHandler` | Plaintext frame | TLS records |
| 5 | Transport | TLS/plain bytes | Socket |

**Một encoder phải nhận đúng kiểu dữ liệu của bước trước.** Ví dụ `GzipFrameEncoder` nhận ByteBuf, nên nó phải đứng outbound sau `ChatMessageEncoder`. `LengthFieldPrepender` cũng nhận ByteBuf, nên nó đứng sau compression trong outbound traversal.

## 12. Tại sao thứ tự codec sai gây lỗi?

Một số lỗi thường gặp:

### Giải nén trước khi tách frame

Nếu inbound pipeline là `GzipFrameDecoder` trước `LengthFieldBasedFrameDecoder`, GZIP decoder có thể nhận một phần compressed stream chưa đủ hoặc nhận bytes của nhiều message liền nhau. Điều đó không còn khớp với contract **một GZIP member cho mỗi frame**.

### Deserialize trước khi decompress

`ChatMessageDecoder` đọc version byte ở đầu serialized payload. Nhưng nếu input vẫn là GZIP bytes, byte đầu là gzip header chứ không phải protocol version; parser sẽ báo unsupported version hoặc dữ liệu sai.

### Thêm length prefix trước compression

Nếu outbound traversal là serializer → frame encoder → compressor, length field có thể mô tả kích thước **trước nén**, trong khi body đã bị nén sau đó. Receiver sẽ chờ sai số byte hoặc tách frame lệch.

### Đặt TLS sai vị trí

Nếu outbound payload đi qua socket trước khi được `SslHandler` mã hóa, dữ liệu có thể bị gửi plaintext. Với pipeline ở mục trước, outbound đi ngược nên `SslHandler` phải nằm **gần head/transport hơn các encoder ứng dụng**; inbound TLS decode xảy ra trước frame decoder.

### Dùng cùng một handler instance không phù hợp

Các decoder có state (cumulation, compression context, parser state) thường phải có instance riêng theo Channel trừ khi class được thiết kế rõ ràng là sharable/stateless. Không gắn một `ByteToMessageDecoder` hoặc handler có mutable state vào nhiều Channel. Nếu dùng `@Sharable`, bảo đảm mọi state đều an toàn khi chia sẻ.

## 13. Compression per-frame và stream-level: chọn đúng contract

Per-frame GZIP trong bài là một cách dễ hiểu để kết hợp compression với framing, nhưng không phải lựa chọn duy nhất.

| Tiêu chí | Per-frame GZIP | Continuous compression stream |
|---|---|---|
| Compression context | Reset mỗi message | Duy trì qua nhiều chunks |
| Decode độc lập một frame | Có | Thường không |
| Khả năng random access/retry | Tốt hơn nếu mỗi frame độc lập | Phức tạp hơn |
| Overhead header/footer | Mỗi frame | Ít lần hơn |
| Tận dụng dictionary giữa message | Không | Có thể |
| Recovery sau corruption | Có thể giới hạn ở frame tùy protocol | Có thể mất đồng bộ đến khi reset stream |
| Phù hợp | RPC/message protocol có frame rõ | Stream dài, file streaming, kết nối liên tục |

Nếu dùng `JdkZlibEncoder`/`JdkZlibDecoder` hoặc codec compression có state, cần xác định chính xác:

- Khi nào compression stream bắt đầu.
- Mỗi lần write có flush hay không.
- Stream kết thúc ở đâu.
- Điều gì xảy ra khi Channel đóng giữa stream.
- Một frame có tương ứng một compression member hay không.
- Làm thế nào multiplex nhiều request trên cùng connection mà không trộn state.
- Có thể resume/replay từ giữa stream hay phải bắt đầu lại.

Không dùng thuật ngữ “GZIP frame” và “TCP frame” thay thế cho nhau. TCP frame trong bài là protocol frame do length prefix định nghĩa; GZIP member là đơn vị compression. Chúng được lồng nhau nhưng là hai lớp khác nhau.

## 14. Bật compression có luôn giảm traffic?

Không. Với message nhỏ hoặc dữ liệu vốn khó nén (ảnh JPEG, video đã nén, ZIP, encrypted blobs), GZIP có thể tăng kích thước vì header/footer và metadata.

Compression cũng tiêu tốn CPU, cấp phát mảng/ByteBuf trung gian và tăng thời gian xử lý. Một server CPU-bound có thể phục vụ ít request hơn sau khi bật compression, dù bytes trên wire giảm.

| Loại dữ liệu | Compression thường có ích? | Lưu ý |
|---|---|---|
| JSON/text/log | Thường có | Nhiều ký tự lặp và field name |
| Protobuf/message binary | Tùy | Serialization đã compact |
| Ảnh JPEG/PNG, video codec | Thường ít | Đã nén sẵn |
| ZIP/GZIP archive | Thường ít | Nén thêm có thể tăng bytes |
| TLS ciphertext | Không nên nén sau mã hóa | Nội dung đã được mã hóa |
| Dữ liệu nhỏ vài chục bytes | Thường không đáng | Header GZIP có thể lớn hơn payload |
| Payload lớn, nhiều pattern lặp | Có thể đáng kể | Đo CPU và expansion ratio |

Một policy thực tế có thể chỉ nén payload vượt ngưỡng, dựa trên loại content hoặc negotiated capability. Nếu bỏ qua compression cho message nhỏ, protocol cần một cờ/metadata cho biết frame này compressed hay raw; không được để receiver đoán từ bytes đầu.

### Không nén dữ liệu bí mật cạnh dữ liệu do attacker kiểm soát một cách tùy tiện

Trong một số giao thức bảo mật, compression có thể tạo side-channel dựa trên độ dài khi secret và attacker-controlled input cùng tham gia một compression context. Cần đánh giá nguy cơ kiểu CRIME/BREACH theo protocol, đặc biệt với HTTPS và dữ liệu có secret. Per-message isolation, không trộn secret với input không tin cậy và tắt compression ở luồng nhạy cảm có thể là các biện pháp phù hợp.

## 15. Serialization và compression có thể làm thay đổi giới hạn kích thước

Giới hạn của các lớp khác nhau không giống nhau:

```text
MAX_TEXT_BYTES              giới hạn field text sau decode
MAX_DECOMPRESSED_BYTES      giới hạn serialized payload sau giải nén
MAX_COMPRESSED_PAYLOAD      giới hạn GZIP bytes trước framing
MAX_WIRE_FRAME_LENGTH       giới hạn compressed payload + length header
MAX_PENDING_BYTES           giới hạn dữ liệu ứng dụng đang chờ gửi
```

Nếu đặt `MAX_WIRE_FRAME_LENGTH` quá lớn, attacker có thể gửi frame lớn và buộc server giữ memory. Nếu chỉ đặt giới hạn wire mà bỏ `MAX_DECOMPRESSED_BYTES`, compression bomb vẫn có thể xảy ra. Nếu chỉ giới hạn mỗi frame mà không giới hạn số frame/connection, tổng memory vẫn không bị chặn.

Nên có giới hạn cả:

- Mỗi field.
- Mỗi serialized message.
- Mỗi compressed frame.
- Tổng bytes pending của một connection.
- Tổng bytes pending của toàn server/tenant.
- Số message in-flight và số task đang decompress.
- Thời gian chờ một frame hoàn chỉnh.

## 16. TLS: đặt SslHandler trước framing ở inbound

Với TLS, `SslHandler` nhận bytes mã hóa từ socket và phát plaintext inbound; outbound nhận plaintext và phát TLS records. Do vậy pipeline ở mục 11 đặt `SslHandler` gần transport hơn các codec ứng dụng.

```text
Inbound:
socket -> SslHandler(decrypt) -> frame decoder
       -> gzip decoder -> serializer decoder -> business

Outbound:
business -> serializer encoder -> gzip encoder
         -> frame encoder -> SslHandler(encrypt) -> socket
```

Không đưa compression sau `SslHandler` theo chiều outbound vì lúc đó payload đã thành TLS ciphertext. Không bypass `SslHandler` chỉ để giữ một đường truyền ít copy. Nếu TLS đã bật, compression cần chạy trên plaintext **trước khi mã hóa**.

### Handshake phải hoàn tất trước khi gửi nghiệp vụ

`channelActive` không có nghĩa TLS handshake đã hoàn tất. Khi cần, quan sát `SslHandler.handshakeFuture()` hoặc sự kiện handshake, chỉ cho phép request nghiệp vụ khi handshake và certificate verification đã thành công.

Ví dụ minh họa:

```java
SslHandler ssl = sslContext.newHandler(ctx.alloc());

ssl.handshakeFuture().addListener(handshake -> {
    if (handshake.isSuccess()) {
        enableApplicationTraffic(ctx);
    } else {
        ctx.close();
    }
});
```

`sslContext` phải được cấu hình đúng; `enableApplicationTraffic` là hàm của ứng dụng. Không gọi `sync()` chờ handshake trong EventLoop. Cần timeout handshake, trust chain và hostname verification phù hợp.

## 17. Reference counting qua encoder/decoder

Các codec ByteBuf trong bài dùng base class Netty để quản lý ownership:

- `MessageToByteEncoder` nhận object và ghi vào ByteBuf do Netty cấp.
- `MessageToMessageEncoder<ByteBuf>` nhận ByteBuf, tạo output và release input đã được chấp nhận theo contract của base class.
- `MessageToMessageDecoder<ByteBuf>` xử lý input rồi auto-release input sau decode.
- Output đưa vào `out.add(...)` được chuyển quyền sở hữu cho pipeline.

Vì vậy không viết thêm `msg.release()` ở cuối `GzipFrameEncoder` hoặc `GzipFrameDecoder` nếu base class đã quản lý input. Với output do ứng dụng tự tạo, nếu exception xảy ra trước `out.add`, cần release output trong nhánh lỗi; ví dụ đã dùng cờ `transferred`.

### Handler business giữ ByteBuf qua callback

Nếu business handler là `SimpleChannelInboundHandler<ByteBuf>`, input mặc định auto-release sau callback. Muốn lưu cho worker async, phải copy hoặc retain trước khi callback kết thúc; task mới chịu trách nhiệm release phần giữ thêm.

Trong giao thức bài này, business handler nhận `ChatMessage` (object thường), nên không giữ ByteBuf từ các codec. Đây là một lợi ích của việc phân tách tầng serialization khỏi business logic.

### Không dùng chung ByteBuf mutable giữa nhiều Channel

Reference count đúng không làm ByteBuf thread-safe. Tránh để worker pool và EventLoop cùng sửa reader/writer index hoặc backing bytes. Nếu cần offload decompression/serialization, dùng executor bounded, snapshot/copy hoặc ownership transfer rõ ràng, rồi gửi kết quả về EventLoop bằng callback.

## 18. Business handler và TCP Echo

Một business handler đơn giản có thể echo message với cùng request ID:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

public final class ChatEchoHandler
        extends SimpleChannelInboundHandler<ChatMessage> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                ChatMessage message) {
        ChatMessage reply = new ChatMessage(
            message.requestId(),
            "echo: " + message.text()
        );

        // Outbound sẽ đi ngược pipeline:
        // serializer -> gzip -> length prefix -> TLS (nếu có).
        ctx.writeAndFlush(reply);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        System.err.println("Protocol/handler error: " + cause);
        ctx.close();
    }
}
```

Vì `ChatMessage` không reference-counted, không cần retain/release object. Các ByteBuf trung gian do codec tạo/nhận được base class quản lý theo contract.

## 19. TCP integration demo với pipeline compression + serialization

Demo sau dùng plain TCP loopback để minh họa toàn bộ thứ tự codec. Nó tạo server echo và client gửi một message; server trả về một `ChatMessage` khác, client kiểm tra request ID và text.

Các class `ChatMessage`, `ChatMessageEncoder`, `ChatMessageDecoder`, `GzipFrameEncoder`, `GzipFrameDecoder` và hàm `installCodecs` là những thành phần đã trình bày ở các mục trước. Lưu chúng trong cùng package hoặc tách file public class đúng quy tắc Java.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.util.concurrent.Future;

import java.net.InetSocketAddress;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

public final class CompressionSerializationTcpDemo {
    private CompressionSerializationTcpDemo() {}

    public static void main(String[] args) throws Exception {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup serverWorkers = new NioEventLoopGroup(1);
        EventLoopGroup clients = new NioEventLoopGroup(1);

        CountDownLatch replyReceived = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        Channel listener = null;
        Channel client = null;

        try {
            ServerBootstrap server = new ServerBootstrap()
                .group(boss, serverWorkers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installCodecs(ch, null, new ChatEchoHandler());
                    }
                });

            listener = server.bind("127.0.0.1", 0)
                .sync() // Chỉ main chờ.
                .channel();

            int port = ((InetSocketAddress)
                listener.localAddress()).getPort();

            Bootstrap bootstrap = new Bootstrap()
                .group(clients)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        installCodecs(ch, null,
                            new SimpleChannelInboundHandler<ChatMessage>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx,
                                        ChatMessage reply) {
                                    if (reply.requestId() != 7L ||
                                            !"echo: hello netty".equals(
                                                reply.text())) {
                                        failure.compareAndSet(null,
                                            new IllegalStateException(
                                                "Unexpected reply"
                                            ));
                                    }
                                    replyReceived.countDown();
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx,
                                        Throwable cause) {
                                    failure.compareAndSet(null, cause);
                                    replyReceived.countDown();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            client = bootstrap.connect("127.0.0.1", port)
                .sync()
                .channel();

            client.writeAndFlush(
                new ChatMessage(7L, "hello netty")
            );

            if (!replyReceived.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Echo timed out");
            }

            if (failure.get() != null) {
                throw new IllegalStateException(
                    "Echo failed", failure.get()
                );
            }

            System.out.println("Compression/serialization round-trip OK");
        } finally {
            if (client != null) {
                client.close().syncUninterruptibly();
            }
            if (listener != null) {
                listener.close().syncUninterruptibly();
            }

            clients.shutdownGracefully().syncUninterruptibly();
            serverWorkers.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Trong ví dụ, `installCodecs(ch,null,...)` không thêm `SslHandler` nên đây là plain TCP. Nếu bật TLS, truyền `SslContext` phía server/client đã cấu hình đúng và chờ handshake thành công trước khi gửi message.

**Các lệnh `sync()` và `CountDownLatch.await` chỉ chạy trong `main`.** Không chuyển chúng vào `channelRead0` hoặc listener của EventLoop.

## 20. EmbeddedChannel: kiểm thử round-trip và partial TCP frame

`EmbeddedChannel` kiểm tra pipeline trong bộ nhớ, rất phù hợp để xác minh thứ tự codec và ownership. Nó không mô phỏng đầy đủ TCP socket, TLS handshake, OS packetization hoặc hiệu năng mạng thật.

Ta tách hai nửa pipeline để kiểm thử:

- Outbound: `ChatMessageEncoder → GzipFrameEncoder → LengthFieldPrepender`.
- Inbound: `LengthFieldBasedFrameDecoder → GzipFrameDecoder → ChatMessageDecoder`.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

import java.util.Arrays;

public final class CodecRoundTripCheck {
    private CodecRoundTripCheck() {}

    public static void main(String[] args) {
        EmbeddedChannel outbound = new EmbeddedChannel(
            new ChatMessageEncoder(),
            new GzipFrameEncoder(),
            new LengthFieldPrepender(4)
        );

        EmbeddedChannel inbound = new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                GzipFrameEncoder.MAX_WIRE_FRAME_LENGTH,
                0, 4, 0, 4
            ),
            new GzipFrameDecoder(),
            new ChatMessageDecoder()
        );

        try {
            ChatMessage original =
                new ChatMessage(99L, "embedded channel says hello");

            outbound.writeOutbound(original);

            ByteBuf wire = outbound.readOutbound();
            if (wire == null) {
                throw new AssertionError("No outbound frame");
            }

            byte[] bytes = new byte[wire.readableBytes()];
            wire.getBytes(wire.readerIndex(), bytes);
            wire.release(); // Test đã lấy ownership từ readOutbound().

            // Chia frame thành hai lần nhận để mô phỏng TCP fragmentation.
            int split = Math.max(1, bytes.length / 2);
            ByteBuf first = Unpooled.wrappedBuffer(
                Arrays.copyOfRange(bytes, 0, split)
            );
            ByteBuf second = Unpooled.wrappedBuffer(
                Arrays.copyOfRange(bytes, split, bytes.length)
            );

            inbound.writeInbound(first);
            if (inbound.readInbound() != null) {
                throw new AssertionError(
                    "Decoder emitted a partial frame"
                );
            }

            inbound.writeInbound(second);

            ChatMessage decoded = inbound.readInbound();
            if (decoded == null ||
                    decoded.requestId() != original.requestId() ||
                    !decoded.text().equals(original.text())) {
                throw new AssertionError("Round-trip mismatch");
            }

            if (inbound.readInbound() != null) {
                throw new AssertionError("Unexpected extra message");
            }

            System.out.println("EmbeddedChannel round-trip OK");
        } finally {
            outbound.finishAndReleaseAll();
            inbound.finishAndReleaseAll();
        }
    }
}
```

Ownership trong test:

- `outbound.writeOutbound` bàn giao object vào outbound pipeline.
- `outbound.readOutbound()` trả ByteBuf cho test; test copy bytes rồi release.
- `inbound.writeInbound(first/second)` chuyển ownership của hai ByteBuf cho inbound pipeline.
- Decoder cumulation giữ phần đầu chưa đủ frame; chỉ khi phần còn lại tới mới phát ChatMessage.
- `ChatMessage` không reference-counted; ByteBuf trung gian được codec base class quản lý.
- `finishAndReleaseAll()` dọn message còn nằm trong queue; không thay thế release cho message mà test đã lấy ra.

### Kiểm thử lỗi cần bổ sung

1. Gửi length prefix lớn hơn `MAX_WIRE_FRAME_LENGTH` và xác nhận frame decoder reject.
2. Gửi compressed frame không phải GZIP hợp lệ.
3. Gửi GZIP payload giải nén vượt `MAX_DECOMPRESSED_BYTES`.
4. Gửi payload có version không hỗ trợ.
5. Gửi text length âm, lớn hơn giới hạn hoặc không bằng bytes còn lại.
6. Gửi một frame có trailing bytes ngoài schema.
7. Gửi nhiều frame liên tiếp trong cùng một ByteBuf.
8. Đóng Channel khi frame mới nhận một phần; xác nhận cumulation được cleanup.
9. Kiểm tra exception handler đóng connection theo policy.
10. Kiểm tra không leak ByteBuf khi encoder/decoder ném exception.

## 21. Định dạng lỗi và chiến lược xử lý

Khi input không hợp lệ, không cố “sửa” frame một cách tùy tiện. Hãy xác định lỗi thuộc lớp nào:

| Lớp | Ví dụ lỗi | Phản ứng phù hợp |
|---|---|---|
| Transport/TLS | Handshake thất bại, socket reset | Đóng Channel, log cause đã lọc |
| Framing | Length âm/quá lớn, frame thiếu quá timeout | Reject/close theo protocol |
| Compression | GZIP header/CRC sai, output vượt cap | Reject message và thường đóng connection |
| Serialization | Version lạ, field length sai, encoding sai | Protocol error, không dispatch business |
| Business | Request ID không hợp lệ, quyền truy cập sai | Trả lỗi nghiệp vụ hoặc từ chối |
| Resource policy | Quá nhiều pending messages, CPU quota hết | Backpressure, rate limit hoặc close |

Nếu decoder ném exception, Netty sẽ phát exception qua pipeline. Business handler nên có `exceptionCaught` phù hợp; không để lỗi parser bị nuốt rồi tiếp tục đọc stream trong trạng thái không đồng bộ.

### Có nên tiếp tục connection sau một frame lỗi?

Tùy protocol. Nếu framing length đã bị sai, decoder có thể không biết ranh giới message kế tiếp; tiếp tục parse có nguy cơ mất đồng bộ. Với gzip/serialization lỗi trong một frame đã tách, protocol có thể quy định reject frame và tiếp tục, nhưng chỉ khi parser đã tiêu thụ chính xác toàn frame và state không bị ảnh hưởng. Với protocol đơn giản trong bài, **đóng connection khi malformed frame** là policy dễ kiểm soát.

## 22. Backpressure và CPU budget cho compression

Compression có thể trở thành nút thắt CPU. Nếu EventLoop thực hiện nén/giải nén các payload lớn, một handler có thể giữ thread quá lâu và làm chậm nhiều Channel cùng EventLoop.

Các biện pháp:

- Giới hạn kích thước compressed và decompressed frame.
- Giới hạn số message đang chờ xử lý và tổng bytes trong queue.
- Chỉ nén message đủ lớn/đáng nén.
- Dùng codec/level phù hợp với mục tiêu CPU vs bandwidth.
- Đo p95/p99 latency và EventLoop lag.
- Offload CPU-heavy transform sang executor bounded nếu cần, rồi đưa kết quả về đúng owner executor.
- Không dùng unbounded worker queue; task reject/cancel phải giải phóng ByteBuf đã retain.
- Dùng `channel.isWritable()`, `channelWritabilityChanged` và `WRITE_BUFFER_WATER_MARK` để điều tiết outbound.

**Không dùng `sync()`/`await()` trong EventLoop để chờ worker.** Async handoff phải có ownership rõ ràng và timeout/cancellation policy. Reference count đúng không tự giới hạn memory nếu queue giữ quá nhiều buffer hợp lệ.

## 23. Compression, TLS và bảo mật giao thức

Compression không phải mã hóa. Nội dung sau giải nén vẫn là plaintext; nếu dữ liệu cần bảo vệ trên mạng, dùng TLS với certificate/trust/hostname verification phù hợp.

Các nguyên tắc:

1. TLS nằm ngoài framing/compression theo đường xử lý logic: outbound compress/frame rồi encrypt; inbound decrypt rồi deframe/decompress.
2. Không bypass `SslHandler` để đạt sendfile/zero-copy.
3. Giới hạn compressed size, decompressed size, expansion ratio, message rate và CPU time.
4. Tránh trộn secret với attacker-controlled data trong cùng compression context khi độ dài có thể tạo side-channel.
5. Validate schema/version/field length trước khi dispatch business.
6. Không dùng Java native serialization với peer không tin cậy.
7. Không log payload nhạy cảm hoặc bytes plaintext đầy đủ.
8. Chỉ cho phép thuật toán compression đã thống nhất; không để peer tự chọn tùy ý một codec không hỗ trợ.
9. Xác thực peer và authorize request độc lập với compression/request ID.
10. Khi lỗi protocol, cleanup buffer và đóng connection theo state machine.

## 24. Đo hiệu năng và quyết định có compression hay không

Đừng đánh giá compression chỉ bằng tỷ lệ nén. Đo cả chi phí CPU và độ trễ.

| Metric | Câu hỏi |
|---|---|
| Bytes trước/sau nén | Tiết kiệm bandwidth bao nhiêu? |
| Compression ratio | Dữ liệu thực tế dễ nén đến đâu? |
| CPU time encode/decode | Chi phí CPU trên mỗi message? |
| p50/p95/p99 latency | Compression có làm chậm request tail không? |
| Throughput | Số message/bytes mỗi giây thay đổi thế nào? |
| Heap/direct allocation | Có tạo nhiều mảng/ByteBuf trung gian không? |
| EventLoop lag | Codec có giữ EventLoop quá lâu không? |
| Rejected tasks/queue depth | Worker offload có quá tải không? |
| Invalid/oversized frame count | Có abuse hoặc protocol mismatch không? |
| TLS on/off | Mã hóa làm thay đổi chi phí tổng ra sao? |

Benchmark nên có message nhỏ, vừa, lớn; payload text/JSON, binary và dữ liệu đã nén; plain TCP và TLS; số client đồng thời khác nhau; warm-up và thời gian chạy đủ dài. So sánh baseline không compression, per-frame GZIP và thuật toán khác nếu hệ thống hỗ trợ.

**Không nén payload đã nén sẵn theo mặc định.** Một heuristic theo content type hoặc ngưỡng kích thước có thể tốt hơn nén mọi message. Nếu protocol hỗ trợ frame không nén, thêm cờ compression rõ ràng vào header và kiểm thử cả hai đường.

## 25. Anti-pattern thường gặp

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Deserialize trước decompress | Parser đọc gzip header như schema | Frame → decompress → deserialize |
| Decompress trước deframe với per-frame protocol | Mất ranh giới, decoder state sai | Frame decoder đứng trước |
| Outbound thêm length trước compression | Length không khớp bytes trên wire | Serialize → compress → frame |
| Nghĩ inbound/outbound cùng chiều | Encoder/decoder chạy sai thứ tự | Vẽ hai traversal riêng |
| Không giới hạn compressed frame | Memory/cumulation tăng | Max frame length |
| Chỉ giới hạn compressed bytes | Compression bomb | Hard cap decompressed bytes và ratio |
| Chỉ dùng expansion ratio | Payload lớn vẫn có thể tiêu thụ RAM lớn | Hard cap tuyệt đối |
| Nén message nhỏ | Overhead lớn hơn payload | Ngưỡng/heuristic theo kích thước |
| Nén JPEG/ZIP/ciphertext | CPU tốn mà ít giảm bytes | Bỏ qua hoặc đo trước |
| Dùng stream codec như per-message codec | State compression không đồng bộ | Xác định stream/per-frame contract |
| Dùng Java native serialization cho client tùy ý | Deserialization attack | Schema explicit và parser giới hạn |
| Không có schema version | Upgrade client/server không tương thích | Version/compatibility policy |
| Tin UTF-8 length là số ký tự | Sai framing field | Length theo byte |
| Chấp nhận trailing bytes không định nghĩa | Parser ambiguity | Validate chính xác frame/schema |
| Chạy compression nặng trên EventLoop | Starvation và latency | Giới hạn payload hoặc bounded offload |
| Dùng worker queue vô hạn | Memory tăng | Bounded queue và backpressure |
| Giải phóng ByteBuf hai lần | IllegalReferenceCountException | Theo ownership của codec base class |
| Quên release output khi encode lỗi | Leak | try/finally trước khi out.add |
| Bỏ qua lỗi decoder | Stream mất đồng bộ | exceptionCaught và protocol close |
| Bật compression mà không xét TLS side-channel | Có thể lộ thông tin qua độ dài | Đánh giá secret/attacker input |
| Nghĩ EmbeddedChannel kiểm tra TLS/socket thật | Test không bao phủ transport | Integration test TCP/TLS |

## 26. Bài tập thực hành

### Bài A — Vẽ hai chiều pipeline

Với pipeline `ssl → frameDecoder → frameEncoder → gzipDecoder → gzipEncoder → messageDecoder → messageEncoder → business`, hãy liệt kê inbound và outbound traversal. Xác định kiểu dữ liệu tại mỗi bước và giải thích vì sao frame decoder đứng trước gzip decoder.

### Bài B — Đổi serialization

Thay custom `ChatMessage` binary format bằng Protocol Buffers hoặc JSON. Giữ nguyên framing và compression. So sánh wire size, parse cost, schema evolution và cách validate field length.

### Bài C — Per-frame vs stream compression

Tạo hai client/server test: một dùng GZIP member độc lập mỗi frame, một dùng compression stream liên tục. Gửi nhiều message liên tiếp và đóng Channel ở giữa. Quan sát sự khác nhau về reset, flush, truncation và khả năng resume.

### Bài D — Compression bomb

Tạo payload có thể nén rất mạnh, xác minh decoder reject khi decompressed bytes vượt cap. Thử thay đổi expansion ratio nhưng giữ hard cap. Đo CPU và memory; không dùng payload cực lớn trên máy production.

### Bài E — Partial frame

Dùng `EmbeddedChannel` chia length header thành 1+3 bytes, sau đó body thành nhiều phần. Xác nhận decoder chỉ phát message khi đủ compressed frame.

### Bài F — Malformed serialization

Gửi version không hỗ trợ, text length âm, length lớn hơn số bytes còn lại và trailing bytes. Xác định exception, policy đóng connection và cleanup ByteBuf.

### Bài G — TLS pipeline

Bật `SslHandler` với certificate test và client trust đúng. Xác minh handshake trước khi gửi ChatMessage. Chứng minh inbound decrypt xảy ra trước frame decoder và outbound encrypt sau frame encoder.

### Bài H — Backpressure

Tạo client đọc chậm, server gửi nhiều message nén lớn. Theo dõi `channel.isWritable()`, outbound pending, worker queue, EventLoop lag và memory. Thêm bounded queue và pause/resume producer.

### Bài I — Compression threshold

Thử threshold 128 B, 512 B, 2 KiB và 8 KiB. Với text, JSON, PNG/JPEG và payload random, đo ratio/CPU/latency. Chọn heuristic phù hợp và thêm cờ compression vào protocol nếu cần.

### Câu hỏi tự kiểm tra

1. **Framing giải quyết vấn đề gì?** Ranh giới message trong TCP byte stream.
2. **Serialization giải quyết vấn đề gì?** Biểu diễn object/field thành bytes theo schema.
3. **Compression làm gì?** Giảm bytes bằng cách mã hóa lại nội dung.
4. **Outbound traversal đi theo chiều nào?** Từ vị trí write ngược về head.
5. **Inbound nên làm gì trước decompress?** Tách frame hoàn chỉnh.
6. **Length prefix trong bài đo gì?** Số bytes compressed payload.
7. **Vì sao serialize trước compression?** Compression cần bytes đầu vào.
8. **Vì sao frame sau compression?** Length field mô tả chính xác compressed payload.
9. **TLS nằm ở đâu?** Outbound sau frame encoder; inbound trước frame decoder.
10. **Compression ratio có thay hard cap?** Không.
11. **GZIP per-frame có giống stream compression?** Không, state/lifecycle khác nhau.
12. **Một lần TCP read có tương ứng một message?** Không.
13. **Text length là số ký tự?** Không, là số bytes theo encoding.
14. **Java native serialization có nên dùng cho peer không tin cậy?** Không.
15. **MessageToMessageDecoder xử lý input ByteBuf thế nào?** Base class quản lý release input đã chấp nhận; output bàn giao cho pipeline.
16. **Business handler có nên chờ compression Future bằng sync?** Không trong EventLoop.
17. **Compression luôn giảm bandwidth?** Không.
18. **EmbeddedChannel chứng minh TLS/socket hoạt động?** Không, cần integration test.
19. **Request ID có xác thực người gửi?** Không.
20. **Khi frame lỗi, có luôn tiếp tục connection?** Không; phụ thuộc khả năng đồng bộ lại protocol.

## 27. Checklist review codec

- [ ] Đã định nghĩa framing, serialization và compression thành các lớp riêng.
- [ ] Protocol có version, byte order, length field và encoding rõ ràng.
- [ ] Length prefix mô tả đúng compressed hay uncompressed payload theo contract.
- [ ] Inbound pipeline: TLS decrypt → frame decode → decompress → deserialize.
- [ ] Outbound pipeline: serialize → compress → frame encode → TLS encrypt.
- [ ] `LengthFieldBasedFrameDecoder` có max frame length hợp lý.
- [ ] Decompressed output có hard cap và policy expansion ratio.
- [ ] Field lengths được validate trước khi đọc/cấp phát.
- [ ] Compression mode (per-frame hay stream) được thống nhất hai phía.
- [ ] Không dùng Java native serialization với peer không tin cậy.
- [ ] UTF-8 length được tính theo byte; malformed input có policy.
- [ ] ByteBuf input/output ownership đúng theo base encoder/decoder.
- [ ] Exception path giải phóng buffer chưa bàn giao.
- [ ] Codec có state không bị chia sẻ giữa các Channel nếu không thread-safe.
- [ ] TLS handshake được xác minh trước traffic nghiệp vụ.
- [ ] Có quota message, bytes pending, worker queue và CPU.
- [ ] Có backpressure cho client đọc chậm.
- [ ] EmbeddedChannel test round-trip, partial frame, invalid length và malformed compression.
- [ ] Integration test TCP/TLS kiểm tra transport thật.
- [ ] Benchmark đo CPU, bandwidth, p95/p99 latency, heap/direct memory và EventLoop lag.

## 28. Tổng kết

**Serialization biến object thành bytes; compression biến đổi bytes để giảm dung lượng; framing xác định ranh giới message trong TCP stream.** Ba lớp phải được sắp xếp theo contract nhất quán: outbound **serialize → compress → frame → TLS**, inbound **TLS → deframe → decompress → deserialize**.

Với per-frame GZIP, length prefix phải mô tả compressed payload, frame decoder phải chạy trước decompressor, và decompressor phải có hard cap chống compression bomb. Schema cần version/length rõ ràng; ByteBuf phải được quản lý ownership đúng; TLS không được bypass; worker queue và outbound pending cần giới hạn. Kết hợp sơ đồ pipeline, custom codec, `EmbeddedChannel` và integration test TCP/TLS giúp phát hiện sai thứ tự sớm và xây dựng giao thức Netty dễ vận hành, an toàn hơn.
