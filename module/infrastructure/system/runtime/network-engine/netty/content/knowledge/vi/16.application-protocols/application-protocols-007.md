# Checksum, phát hiện dữ liệu hỏng và giới hạn vai trò

Một giao thức mạng cần biết dữ liệu nhận được có còn khớp với dữ liệu đã gửi hay không. **Checksum** cung cấp một giá trị kiểm tra được tính từ bytes của message; phía nhận tính lại và so sánh để phát hiện nhiều dạng lỗi dữ liệu ngoài ý muốn. Với Netty, ứng dụng có thể kiểm tra checksum ngay trong codec, trước khi phát payload cho business handler. Tuy nhiên, checksum có giới hạn rõ ràng: **nó không sửa dữ liệu hỏng, không xác thực danh tính người gửi, không mã hóa nội dung và không ngăn được kẻ tấn công chủ động sửa dữ liệu rồi tính lại checksum**.

Bài thuộc chương **Giao thức ứng dụng** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Module tập trung xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; rèn kỹ năng quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trọng tâm bài là **checksum, phát hiện dữ liệu hỏng và giới hạn vai trò của checksum** trong thiết kế application protocol.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích checksum dùng để phát hiện những thay đổi ngoài ý muốn trong bytes và những gì checksum không bảo đảm.
2. Phân biệt checksum cộng đơn giản, CRC, cryptographic hash, MAC/HMAC và authenticated encryption.
3. Thiết kế wire format có checksum với quy định rõ bytes được bảo vệ, thuật toán, byte order và phiên bản.
4. Tích hợp CRC32C vào Netty encoder/decoder, xác thực frame trước khi chuyển payload cho business handler.
5. Phân biệt checksum sai với frame quá dài, frame bị cắt cụt và lỗi nghiệp vụ.
6. Xử lý checksum mismatch theo policy rõ ràng: ghi metric, bỏ message hoặc đóng Channel; không âm thầm dùng dữ liệu sai.
7. Kiểm thử frame hợp lệ, bit flip, checksum sai, dữ liệu phân mảnh và nhiều frame gộp bằng `EmbeddedChannel`.
8. Hiểu mối quan hệ giữa application checksum, TCP/UDP checksum và TLS.
9. Tránh biến checksum thành cơ chế xác thực hoặc bảo mật mà nó không được thiết kế để cung cấp.

**Tiền đề:** Java căn bản, `ByteBuf`, `ByteToMessageDecoder`, `MessageToByteEncoder`, framing TCP và `ChannelPipeline`. Ví dụ dùng Netty 4.x; phần CRC32C Java sử dụng JDK 9 trở lên.

## 2. Checksum giải quyết vấn đề gì?

Checksum là một giá trị ngắn được tính từ dữ liệu. Bên gửi tính checksum và đính kèm vào message. Bên nhận lấy bytes theo đúng phạm vi đã quy định, tính lại và so sánh với giá trị nhận được.

~~~text
Sender:
  payload bytes
       |
       v
  checksum algorithm
       |
       +------> checksum field
       |
  frame = [header][payload][checksum]

Receiver:
  nhận frame
       |
       v
  tính lại checksum trên cùng phạm vi bytes
       |
       v
  so sánh expected và calculated
       |
       +---- bằng nhau ----> có thể tiếp tục xử lý
       |
       +---- khác nhau ----> dữ liệu không hợp lệ
~~~

Checksum hữu ích khi dữ liệu có thể bị hỏng ngoài ý muốn trong bộ nhớ, file, thiết bị, đường truyền hoặc lúc chuyển qua nhiều tầng hệ thống. Ví dụ:

- Một block dữ liệu lưu trên đĩa bị thay đổi do lỗi phần cứng.
- Một packet hoặc record bị lỗi do lỗi truyền dẫn.
- Một message được chuyển qua queue, gateway hoặc proxy có bug.
- Một payload được chia thành nhiều mảnh và ghép lại sai.
- Một file tải về cần kiểm tra có khớp với checksum được công bố qua kênh đáng tin cậy hay không.

**Checksum không cho biết byte nào sai và không khôi phục byte gốc.** Nó chỉ cho biết giá trị kiểm tra tính lại không khớp, với xác suất phát hiện phụ thuộc thuật toán và kiểu lỗi.

## 3. Checksum, CRC, hash và MAC khác nhau thế nào?

Những thuật ngữ này thường bị gọi chung là “checksum”, nhưng vai trò khác nhau.

| Cơ chế | Có khóa bí mật? | Mục đích chính | Chống sửa dữ liệu chủ động? |
| --- | --- | --- | --- |
| Additive checksum | Không | Phát hiện một số lỗi byte đơn giản | Không |
| CRC-16/CRC-32/CRC32C | Không | Phát hiện lỗi bit/burst theo đặc tính polynomial | Không |
| Cryptographic hash (SHA-256) | Không | Dấu vân tay nội dung, so sánh dữ liệu | Không nếu attacker thay cả data và hash |
| MAC/HMAC | Có khóa chung | Integrity và xác thực bên có khóa | Có, nếu khóa và thuật toán được bảo vệ |
| AEAD (ví dụ AES-GCM, ChaCha20-Poly1305) | Có khóa | Mã hóa và xác thực ciphertext/AAD | Có, theo security properties của thuật toán |
| TLS | Quản lý khóa và giao thức bảo mật | Bảo vệ kênh, xác thực peer theo cấu hình và bảo vệ record | Có, khi cấu hình/certificate/keys được xác minh đúng |

**CRC không phải cryptographic hash.** CRC được tối ưu để phát hiện các lớp lỗi truyền dữ liệu nhất định và tính toán nhanh. Một attacker biết bytes có thể tính lại CRC sau khi chỉnh payload. SHA-256 cũng không xác thực người gửi nếu attacker có thể thay cả payload và hash. Muốn xác thực message bằng khóa, cần MAC/HMAC hoặc cơ chế authenticated encryption.

### 3.1. Ví dụ checksum cộng đơn giản

Một checksum 8-bit rất đơn giản có thể cộng tất cả bytes rồi lấy 8 bit thấp:

~~~java
static int additiveChecksum8(byte[] data) {
    int sum = 0;
    for (byte value : data) {
        sum = (sum + (value & 0xFF)) & 0xFF;
    }
    return sum;
}
~~~

Cách này rẻ nhưng yếu. Ví dụ đổi thứ tự hai byte có thể giữ nguyên tổng; một số lỗi nhiều byte triệt tiêu lẫn nhau. Nó không nên được coi là bảo vệ mạnh cho protocol public.

### 3.2. CRC phát hiện lỗi theo cấu trúc

CRC (Cyclic Redundancy Check) xem dãy bit như một đa thức nhị phân và tính phần dư theo một polynomial đã chọn. Đặc tính phát hiện lỗi phụ thuộc polynomial, độ dài message và cách định nghĩa CRC:

- CRC-16 dùng checksum 16 bit với một polynomial cụ thể.
- CRC-32 dùng polynomial CRC-32 chuẩn.
- CRC32C dùng polynomial Castagnoli, có đặc tính khác CRC-32 dù cả hai đều dài 32 bit.

**CRC32 và CRC32C không thể thay thế lẫn nhau.** Hai đầu phải thống nhất chính xác biến thể, initialization/finalization, phạm vi dữ liệu và byte order của checksum field.

## 4. Định nghĩa wire format trước khi viết codec

Trong bài, ta chọn protocol minh họa:

~~~text
+----------------------+-----------------------+----------------------+
| payloadLength (4 B)  | payload (N bytes)     | CRC32C (4 B)         |
| unsigned, big-endian | raw bytes              | unsigned, big-endian|
+----------------------+-----------------------+----------------------+

N = 0..65536
CRC32C tính trên: 4 byte payloadLength + N byte payload
CRC field không nằm trong phạm vi tính CRC
Tổng frame = 4 + N + 4 bytes
~~~

Quy định này cần được thống nhất ở cả client và server:

| Thuộc tính | Quy tắc của ví dụ |
| --- | --- |
| Length field | UInt32 big-endian |
| Length semantics | Chỉ đếm payload, không tính header/checksum |
| Payload maximum | 65.536 bytes |
| Checksum algorithm | CRC32C (Castagnoli) |
| CRC coverage | Header length + toàn bộ payload |
| CRC field width | 4 bytes |
| CRC field byte order | Big-endian |
| Checksum field | Không tự bao gồm chính nó trong phép tính |
| Invalid checksum | Từ chối frame, đóng Channel theo policy mẫu |
| Incomplete frame | Chờ bytes tiếp theo; nếu EOF giữa frame thì báo truncated |

Ví dụ payload `"CAT"` ở dạng ASCII:

~~~text
Length:       00 00 00 03
Payload:      43 41 54
CRC32C:       [4 bytes do thuật toán tính]

Wire frame:
              00 00 00 03 43 41 54 [CRC32C]
~~~

CRC không phải một con số có thể tự chọn để “cho qua” test. Client và server phải tính cùng thuật toán trên **đúng cùng dãy bytes theo đúng thứ tự**.

### 4.1. Tại sao checksum bao gồm length field?

Nếu checksum chỉ bao phủ payload, bit flip trong header length có thể làm receiver hiểu sai ranh giới frame mà không bị phát hiện bởi CRC payload. Ví dụ này tính CRC trên cả header và payload để bảo vệ cả hai phần. Nếu protocol có magic, version, flags, sequence number hoặc metadata ảnh hưởng cách parse, cần quyết định rõ chúng có nằm trong phạm vi checksum không.

Checksum không tự bảo vệ những trường nằm ngoài phạm vi được tính. Hãy ghi phạm vi này thành một phần của wire specification.

## 5. CRC32C trong Java

JDK 9+ cung cấp `java.util.zip.CRC32C`. Đây là implementation của CRC-32C (Castagnoli). `update(int)` thêm một byte thấp vào phép tính; `getValue()` trả giá trị 32-bit dưới dạng `long` không âm.

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] bytes, int offset, int length) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, offset, length);
    return crc.getValue();
}
~~~

Nếu dùng JDK 8, `java.util.zip.CRC32C` không có sẵn trong JDK chuẩn. Hãy dùng thư viện tương thích hoặc implementation CRC32C đã được kiểm chứng; **không âm thầm đổi sang `CRC32`** vì kết quả wire bytes sẽ khác.

### 5.1. Tính CRC trên ByteBuf mà không thay đổi readerIndex

Với ByteBuf có thể là heap, direct hoặc composite, có thể đọc từng byte bằng truy cập tuyệt đối:

~~~java
import io.netty.buffer.ByteBuf;
import java.util.zip.CRC32C;

static long crc32c(ByteBuf buffer, int index, int length) {
    CRC32C crc = new CRC32C();

    for (int i = 0; i < length; i++) {
        crc.update(buffer.getUnsignedByte(index + i));
    }

    return crc.getValue();
}
~~~

`getUnsignedByte(index)` không tiến `readerIndex`. Hàm trên chỉ đọc bytes trong vùng index đã chỉ định, không release buffer và không tạo ownership mới.

Đối với buffer rất lớn, có thể tối ưu bằng cách lấy array/NIO view phù hợp hoặc dùng API update theo byte array khi backing storage cho phép. Nhưng không được giả định mọi ByteBuf có `array()` hoặc `nioBuffer()` zero-copy. Hãy tối ưu sau khi profiling và giữ nguyên checksum semantics.

## 6. CRC32C encoder cho Netty

Encoder dưới đây nhận `ByteBuf` payload, tạo frame mới với cấu trúc `[length][payload][CRC32C]`. CRC được tính trên phần header + payload vừa ghi vào output.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import java.util.zip.CRC32C;

public final class Crc32cFrameEncoder
        extends MessageToByteEncoder<ByteBuf> {

    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;
    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            ByteBuf payload,
            ByteBuf out) {

        int length = payload.readableBytes();
        if (length > MAX_PAYLOAD_BYTES) {
            throw new EncoderException(
                "Payload too large: " + length);
        }

        int frameStart = out.writerIndex();

        // Length là số byte payload, big-endian.
        out.writeInt(length);

        // Copy đúng vùng readable của input, không thay input readerIndex.
        out.writeBytes(
            payload, payload.readerIndex(), length);

        int coveredBytes = HEADER_BYTES + length;
        long checksum = crc32c(out, frameStart, coveredBytes);

        // Ghi 32 bit thấp theo big-endian.
        out.writeInt((int) checksum);
    }

    private static long crc32c(
            ByteBuf buffer, int index, int length) {
        CRC32C crc = new CRC32C();
        for (int i = 0; i < length; i++) {
            crc.update(buffer.getUnsignedByte(index + i));
        }
        return crc.getValue();
    }
}
~~~

`MessageToByteEncoder` quản lý input message theo hợp đồng của encoder; trong ví dụ này payload input là một ByteBuf được chuyển cho encoder. Không tiếp tục dùng cùng ownership input sau khi đã bàn giao outbound. Encoder tạo một output frame mới, nên ví dụ **có copy payload** vào output. Đây là lựa chọn rõ ràng, dễ kiểm tra; checksum không tự biến encoder thành zero-copy.

### 6.1. Vì sao encoder ghi CRC sau khi đã ghi payload?

CRC cần nhìn thấy toàn bộ bytes thuộc phạm vi bảo vệ. Thứ tự đúng:

1. Ghi length field.
2. Ghi payload.
3. Tính CRC trên length + payload.
4. Ghi checksum field.

Không tính CRC trên checksum field vừa ghi; nếu muốn checksum bao phủ field khác, đặc tả phải nêu rõ cách tính.

## 7. CRC32C decoder: xác minh trước khi phát payload

Decoder nhận fixed-width length, kiểm tra giới hạn, đợi đủ header + payload + checksum, tính lại CRC và chỉ phát payload khi checksum khớp.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;
import java.util.zip.CRC32C;

public final class Crc32cFrameDecoder extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int CHECKSUM_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        long payloadLength = in.getUnsignedInt(start);

        if (payloadLength > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Payload exceeds limit: " + payloadLength);
        }

        int bodyLength = (int) payloadLength;
        int coveredBytes = HEADER_BYTES + bodyLength;
        int totalFrameBytes = coveredBytes + CHECKSUM_BYTES;

        if (in.readableBytes() < totalFrameBytes) {
            return; // Chưa đủ frame; không tiêu thụ bytes.
        }

        long calculated = crc32c(in, start, coveredBytes);
        long received = in.getUnsignedInt(start + coveredBytes);

        if (calculated != received) {
            throw new CorruptedFrameException(
                "CRC32C mismatch: calculated=0x"
                    + Long.toHexString(calculated)
                    + ", received=0x"
                    + Long.toHexString(received));
        }

        // Chỉ commit indices sau khi checksum đã hợp lệ.
        in.skipBytes(HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice(bodyLength);
        in.skipBytes(CHECKSUM_BYTES);

        out.add(payload); // Downstream nhận ownership của payload.
    }

    private static long crc32c(
            ByteBuf buffer, int index, int length) {
        CRC32C crc = new CRC32C();
        for (int i = 0; i < length; i++) {
            crc.update(buffer.getUnsignedByte(index + i));
        }
        return crc.getValue();
    }
}
~~~

### 7.1. Các bất biến quan trọng

- `getUnsignedInt` đọc length vào `long`, tránh hiểu UInt32 có bit cao thành số âm.
- So sánh length với max trước khi tính total frame hoặc giữ payload.
- `totalFrameBytes` an toàn vì payload đã bị giới hạn ở 65.536 byte.
- Khi thiếu dữ liệu, decoder return mà không tiến `readerIndex`.
- Khi checksum sai, decoder ném `CorruptedFrameException` và không phát payload cho business.
- Khi checksum đúng, `readRetainedSlice` tạo payload view có ownership cho downstream; handler sau phải release hoặc forward đúng hợp đồng.
- Không release `in` vì `ByteToMessageDecoder` quản lý cumulation.

### 7.2. Vì sao xác minh trước khi phát message?

Nếu phát payload cho business rồi mới kiểm tra checksum, handler nghiệp vụ có thể đã thực hiện side effect trên dữ liệu hỏng: ghi DB, cập nhật trạng thái, kích hoạt lệnh hoặc gửi phản hồi. **Checksum phải được xác minh trước ranh giới tin cậy của ứng dụng**. Nếu cần stream xử lý từng chunk cho payload rất lớn, thiết kế checksum streaming và transaction/commit semantics riêng; không được commit dữ liệu một phần trước khi biết checksum cuối cùng hợp lệ.

## 8. Xử lý checksum mismatch trong pipeline

Một handler có thể phân loại frame lỗi:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

public final class ProtocolFailureHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        if (cause instanceof TooLongFrameException) {
            // metric: protocol_frame_too_large
            ctx.close();
            return;
        }

        if (cause instanceof CorruptedFrameException) {
            // metric: protocol_frame_corrupted
            // Không log payload hoặc dữ liệu xác thực.
            ctx.close();
            return;
        }

        ctx.close();
    }
}
~~~

Đây là policy đơn giản cho một TCP server không tin cậy client. Có thể chọn bỏ message và tiếp tục nếu protocol có ranh giới frame độc lập, checksum sai không làm mất đồng bộ và đặc tả cho phép. Nhưng với protocol thông thường, đóng Channel sau checksum mismatch giúp tránh parse tiếp một stream có thể đã hỏng.

**Không gửi lại toàn bộ payload lỗi trong error response.** Điều này có thể khuếch đại băng thông, memory và log. Thường chỉ cần metric, mã lỗi chung hoặc đóng kết nối.

### 8.1. Phân biệt lỗi

| Tình huống | Loại lỗi | Hướng xử lý |
| --- | --- | --- |
| Payload/length có CRC khác giá trị tính lại | Checksum mismatch | Corrupted frame, reject/close |
| Length lớn hơn max | Oversized frame | TooLongFrameException |
| Header/payload/checksum chưa đủ | Incomplete frame | Chờ thêm bytes |
| Connection đóng giữa frame | Truncated frame | EOF policy, cleanup |
| Checksum đúng nhưng field nghiệp vụ sai | Business validation | Response nghiệp vụ nếu protocol cho phép |
| Checksum đúng nhưng sender giả mạo | Không phát hiện bằng CRC | Cần MAC/TLS authentication |

## 9. CRC không phải cơ chế xác thực hay bảo mật

Đây là giới hạn quan trọng nhất của bài.

### 9.1. Attacker có thể tính lại CRC

Giả sử frame chứa:

~~~text
[length][amount = 100][CRC32C]
~~~

Một attacker chủ động đổi amount từ 100 thành 9000 và tính lại CRC32C cho bytes mới. Phía nhận thấy checksum khớp và không biết dữ liệu đã bị thay đổi có chủ đích.

CRC không có khóa bí mật. Nó giúp phát hiện lỗi ngoài ý muốn, không xác thực nguồn gốc dữ liệu.

### 9.2. CRC không mã hóa

Checksum không che giấu payload. Bất kỳ bên nào quan sát được frame đều có thể đọc nội dung, trừ khi có một tầng mã hóa như TLS hoặc một cơ chế encryption riêng.

### 9.3. CRC không sửa dữ liệu

CRC báo mismatch nhưng không xác định byte đúng để khôi phục. Phục hồi cần retransmission, redundancy/error-correcting code hoặc cơ chế ứng dụng khác.

### 9.4. CRC có collision

Checksum có độ rộng hữu hạn. Nhiều payload khác nhau chắc chắn có thể tạo cùng giá trị CRC. CRC32C có đặc tính phát hiện lỗi tốt cho nhiều lớp lỗi truyền dữ liệu, nhưng không phải một xác suất chống tấn công hay bảo đảm tuyệt đối cho mọi trường hợp.

## 10. Checksum so với TCP/UDP checksum và TLS

Các tầng mạng đã có cơ chế kiểm tra dữ liệu, nhưng phạm vi và mục tiêu khác nhau:

| Cơ chế | Phạm vi | Vai trò và giới hạn |
| --- | --- | --- |
| Ethernet FCS | Ethernet frame trên một link | Phát hiện lỗi ở link; thường được NIC xử lý và không đi xuyên suốt mọi tầng ứng dụng |
| IP header checksum (IPv4) | IPv4 header | Chỉ bảo vệ header IPv4, không bảo vệ payload end-to-end |
| TCP checksum | TCP pseudo-header, header và payload segment | Phát hiện lỗi truyền dẫn ở TCP; không phải xác thực mật mã |
| UDP checksum | UDP pseudo-header, header và payload datagram | Kiểm tra lỗi datagram; không cung cấp authenticity |
| Application CRC | Phạm vi bytes do protocol ứng dụng chọn | Kiểm tra record/message qua ranh giới ứng dụng, lưu trữ hoặc trung gian |
| TLS AEAD record protection | TLS record và associated data theo protocol | Bảo vệ integrity/authentication của kênh và mã hóa khi cấu hình đúng |

TCP checksum là checksum 16-bit, hữu ích cho phát hiện lỗi nhưng không thay thế bảo vệ mật mã. UDP checksum cũng không phải MAC. IPv4 header checksum chỉ áp dụng header; IPv6 không có header checksum như IPv4.

### 10.1. Khi nào cần application checksum nếu đã dùng TCP?

Có thể không cần nếu TCP/TLS đã đáp ứng yêu cầu của ứng dụng và dữ liệu không đi qua một ranh giới lưu trữ/trung gian khác. Application checksum vẫn có thể hữu ích khi:

- Ghi một message vào file/object storage rồi kiểm tra lại khi đọc.
- Message đi qua nhiều broker, queue, process hoặc thiết bị.
- Protocol cần checksum độc lập với transport.
- Dữ liệu được truyền trên UDP hoặc một transport không cung cấp cùng guarantees.
- Cần kiểm tra record tại tầng ứng dụng sau khi reassembly.

Không thêm checksum chỉ theo thói quen. Hãy xác định **lỗi nào cần phát hiện, ở ranh giới nào, ai kiểm tra và hành động khi mismatch**.

### 10.2. TLS không làm CRC trở thành HMAC

Nếu frame ứng dụng chứa CRC rồi được gửi qua TLS, `SslHandler` mã hóa và bảo vệ record theo TLS. CRC vẫn là trường của protocol ứng dụng, nhưng nó không có khóa và không tự xác thực message. Nếu cần end-to-end authentication ngoài TLS channel hoặc dữ liệu được lưu/truyền qua trung gian, cân nhắc HMAC/AEAD ở đúng tầng và quản lý khóa đúng cách.

## 11. Compression, checksum và thứ tự xử lý

Nếu protocol nén payload, phải quy định checksum tính trên **compressed bytes** hay **uncompressed bytes**. Hai lựa chọn có mục đích khác nhau:

~~~text
Option A:
  original payload
      -> compress
      -> CRC(compressed bytes)
      -> frame

Receiver:
  verify CRC
      -> decompress
      -> application
~~~

~~~text
Option B:
  original payload
      -> CRC(original bytes)
      -> compress payload + carry checksum
      -> frame

Receiver:
  decompress
      -> verify CRC(original bytes)
      -> application
~~~

Option A cho phép kiểm tra compressed representation trước khi giải nén. Option B kiểm tra nội dung sau giải nén, nhưng receiver phải giải nén trước khi xác minh. Cả hai đều cần giới hạn kích thước compressed và decompressed, tỉ lệ nén và CPU. **Checksum đúng không chứng minh payload an toàn để giải nén**; dữ liệu vẫn có thể được tạo có chủ ý để gây decompression bomb.

Với TLS, application frame thường được mã hóa ở tầng TLS sau khi encoder tạo frame. Inbound TLS giải mã trước khi application decoder kiểm tra CRC. Đừng cố kiểm tra CRC của ciphertext bằng checksum quy định trên plaintext frame.

## 12. UDP: checksum ứng dụng và ranh giới datagram

UDP giữ ranh giới datagram nhưng không cung cấp cùng cơ chế retransmission/ordering như TCP. Transport checksum kiểm tra datagram theo quy định UDP, còn ứng dụng có thể thêm checksum/sequence number nếu protocol cần phát hiện lỗi hoặc mất/gửi lặp ở mức message.

Với Netty, pipeline UDP thường nhận `DatagramPacket`, trong đó payload là `ByteBuf`:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;

final class UdpPacketHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        // packet.content() là ByteBuf payload.
        // Kiểm tra header, length và checksum theo protocol.
        // Không giả định đây là TCP stream cumulation.
    }
}
~~~

Nếu một datagram chứa một frame, xác minh checksum trong datagram đó. Nếu một datagram chứa nhiều record, protocol cần định nghĩa cách chia record và giới hạn tổng số bytes. Không đưa `ByteToMessageDecoder` của TCP vào pipeline UDP rồi kỳ vọng nó tự xử lý `DatagramPacket`.

## 13. Kiểm thử CRC32C bằng EmbeddedChannel

Test cần tạo frame theo đúng wire format, sau đó kiểm tra:

- Frame hợp lệ được phát thành payload.
- Bit flip trong payload làm checksum mismatch.
- Checksum field bị thay đổi cũng làm mismatch.
- Header/payload/checksum bị chia thành nhiều lần inbound vẫn được tích lũy.
- Nhiều frame gộp trong một ByteBuf vẫn phát đúng thứ tự.
- Length vượt giới hạn bị từ chối trước khi chờ payload lớn.

### 13.1. Helper tạo frame cho test

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import java.util.zip.CRC32C;

final class Crc32cTestFrames {
    static ByteBuf makeFrame(byte[] payload) {
        ByteBuf frame = Unpooled.buffer(
            Integer.BYTES + payload.length + Integer.BYTES);

        int start = frame.writerIndex();
        frame.writeInt(payload.length);
        frame.writeBytes(payload);

        CRC32C crc = new CRC32C();
        for (int i = start; i < frame.writerIndex(); i++) {
            crc.update(frame.getUnsignedByte(i));
        }

        frame.writeInt((int) crc.getValue());
        return frame;
    }
}
~~~

Helper này chỉ dùng trong test; caller sở hữu ByteBuf trả về và phải release nếu không chuyển ownership vào EmbeddedChannel.

### 13.2. JUnit 5 tests

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Crc32cFrameCodecTest {

    private static EmbeddedChannel decoderChannel(
            AtomicReference<Throwable> error) {
        return new EmbeddedChannel(
            new Crc32cFrameDecoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    error.set(cause);
                }
            });
    }

    @Test
    void validFrameProducesPayload() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(
                "CAT".getBytes(StandardCharsets.US_ASCII));

            assertTrue(ch.writeInbound(frame));

            ByteBuf payload = ch.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("CAT",
                    payload.toString(StandardCharsets.US_ASCII));
            } finally {
                payload.release();
            }
            assertNull(error.get());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void bitFlipInPayloadIsRejected() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(new byte[]{10, 20, 30});
            frame.setByte(5, frame.getByte(5) ^ 0x01);

            ch.writeInbound(frame);

            assertNotNull(error.get());
            assertTrue(error.get() instanceof CorruptedFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void corruptedChecksumFieldIsRejected() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf frame = Crc32cTestFrames.makeFrame(new byte[]{1, 2, 3});
            int checksumIndex = frame.writerIndex() - 1;
            frame.setByte(checksumIndex,
                frame.getByte(checksumIndex) ^ 0x80);

            ch.writeInbound(frame);

            assertNotNull(error.get());
            assertTrue(error.get() instanceof CorruptedFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void fragmentedFrameIsNotEmittedUntilChecksumArrives() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            ByteBuf complete = Crc32cTestFrames.makeFrame(
                "HELLO".getBytes(StandardCharsets.US_ASCII));
            int size = complete.readableBytes();
            byte[] all = new byte[size];
            complete.getBytes(complete.readerIndex(), all);
            complete.release();

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{all[0], all[1]})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(Unpooled.wrappedBuffer(
                new byte[]{all[2], all[3], all[4], all[5]})));
            assertNull(ch.readInbound());

            byte[] rest = new byte[all.length - 6];
            System.arraycopy(all, 6, rest, 0, rest.length);
            assertTrue(ch.writeInbound(Unpooled.wrappedBuffer(rest)));

            ByteBuf payload = ch.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("HELLO",
                    payload.toString(StandardCharsets.US_ASCII));
            } finally {
                payload.release();
            }
            assertNull(error.get());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void oversizedLengthIsRejectedBeforeBodyArrives() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        try {
            // Chỉ gửi length = MAX_PAYLOAD_BYTES + 1.
            ch.writeInbound(Unpooled.buffer(4).writeInt(65537));

            assertNotNull(error.get());
            assertTrue(error.get() instanceof TooLongFrameException);
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void coalescedFramesProducePayloadsInOrder() {
        AtomicReference<Throwable> error = new AtomicReference<>();
        EmbeddedChannel ch = decoderChannel(error);

        ByteBuf first = Crc32cTestFrames.makeFrame(
            "ONE".getBytes(StandardCharsets.US_ASCII));
        ByteBuf second = Crc32cTestFrames.makeFrame(
            "TWO".getBytes(StandardCharsets.US_ASCII));
        ByteBuf combined = Unpooled.buffer();
        try {
            combined.writeBytes(
                first, first.readerIndex(), first.readableBytes());
            combined.writeBytes(
                second, second.readerIndex(), second.readableBytes());
        } finally {
            first.release();
            second.release();
        }

        try {
            assertTrue(ch.writeInbound(combined));
            ByteBuf one = ch.readInbound();
            ByteBuf two = ch.readInbound();
            assertNotNull(one);
            assertNotNull(two);
            try {
                assertEquals("ONE",
                    one.toString(StandardCharsets.US_ASCII));
                assertEquals("TWO",
                    two.toString(StandardCharsets.US_ASCII));
            } finally {
                one.release();
                two.release();
            }
            assertNull(error.get());
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

### 13.3. Giải thích ownership và test

- Input ByteBuf được chuyển cho `writeInbound`; test không release thêm sau khi đã bàn giao.
- Output payload lấy qua `readInbound` thuộc ownership của test và được release trong `finally`.
- `finishAndReleaseAll()` giải phóng các message còn trong queue, không thay thế release buffer đã lấy ra.
- Exception handler đặt sau decoder để quan sát lỗi. Test không đóng Channel để có thể assert; production policy thường đóng connection khi checksum mismatch.
- Test phân mảnh chứng minh decoder không phát payload trước khi checksum đến và được xác minh.
- Test oversized chứng minh length bị từ chối khi header đủ, không cần chờ body.
- Các test này xác minh codec và ownership, không chứng minh xác suất phát hiện mọi dạng lỗi hay hiệu năng trên socket thật.

## 14. Những lỗi thường gặp khi triển khai checksum

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Client và server luôn báo mismatch | CRC32 khác CRC32C hoặc khác polynomial | Thống nhất thuật toán cụ thể |
| Chỉ mismatch với payload dài | Phạm vi bytes hoặc offset sai | Ghi rõ header/body coverage và test boundary |
| Mismatch trên một số máy | Checksum field endian không thống nhất | Định nghĩa byte order của checksum |
| Checksum đúng nhưng header sai | Header không nằm trong coverage | Bao gồm length/magic/version theo protocol |
| Payload được business xử lý rồi mới báo lỗi | Verify sau khi phát message | Xác minh trước khi out.add/forward |
| Frame dở bị báo checksum sai | Tính CRC trước khi đủ frame | Chờ đủ header + payload + checksum |
| Frame rỗng bị từ chối sai | Xử lý body length 0 không nhất quán | Định nghĩa rõ empty payload và test |
| Attacker thay payload và CRC vẫn hợp lệ | Dùng CRC như authentication | HMAC/AEAD/TLS đúng mục tiêu |
| Memory tăng khi nhận frame lớn | Không giới hạn length trước khi giữ payload | Max length và timeout |
| UDP packet bị xử lý như TCP stream | Sai message type/pipeline | Xử lý DatagramPacket và datagram boundaries |
| Compression bomb vẫn qua CRC | Checksum chỉ kiểm tra bytes | Giới hạn decompressed size và ratio |
| Test leak ByteBuf | Không release output | Ownership rõ và release trong finally |

## 15. Chính sách ứng dụng khi checksum không khớp

Checksum mismatch phải dẫn đến một hành động được đặc tả, không phải chỉ log rồi tiếp tục như thể dữ liệu hợp lệ.

Một policy cho TCP server public:

1. Không phát payload sai cho business handler.
2. Tăng metric `application_checksum_mismatch` theo protocol/version.
3. Ghi log giới hạn gồm loại lỗi, Channel ID dạng phù hợp và correlation ID không nhạy cảm; không ghi payload.
4. Đóng Channel nếu protocol không định nghĩa cơ chế bỏ frame và tiếp tục.
5. Release các buffer thuộc ownership ứng dụng và để Netty quản lý cumulation theo hợp đồng.
6. Nếu cần retry, để client gửi lại request theo request ID/idempotency policy; checksum không tự retransmit.

Với file/object storage, mismatch có thể làm thao tác đọc thất bại và yêu cầu tải lại/đọc replica khác. Với UDP, ứng dụng có thể bỏ datagram lỗi; nếu cần reliable delivery, phải có sequence/retransmission ở tầng protocol. **Checksum không phải cơ chế phục hồi.**

## 16. TLS, MAC và checksum: chọn đúng công cụ

| Nhu cầu | Cơ chế nên xem xét | Vì sao |
| --- | --- | --- |
| Phát hiện lỗi ngẫu nhiên ở record | CRC/CRC32C | Nhanh, có đặc tính phát hiện lỗi truyền dữ liệu |
| So sánh nội dung file với hash được tin cậy | SHA-256 | Fingerprint mạnh, nhưng hash phải đến từ nguồn đáng tin |
| Xác thực message giữa hai bên có khóa chung | HMAC-SHA-256 | Người không có khóa không thể tạo MAC hợp lệ theo giả định an toàn |
| Mã hóa và xác thực payload | AEAD như AES-GCM/ChaCha20-Poly1305 | Confidentiality + integrity/authentication |
| Bảo vệ client-server trên mạng | TLS với certificate/hostname validation phù hợp | Bảo vệ channel và xác thực peer theo cấu hình |

**Không tự phát minh MAC hoặc encryption** bằng cách nối hash, XOR với secret hoặc thêm CRC. Dùng thư viện/chuẩn đã được kiểm chứng, quản lý key rotation, nonce/IV, replay protection và identity validation theo yêu cầu hệ thống.

CRC có thể hữu ích cùng TLS nếu cần kiểm tra data sau khi đi qua storage hoặc broker, nhưng thêm một field không tự động tăng security của TLS channel. Hãy tránh redundancy nếu không có yêu cầu cụ thể.

## 17. Bài tập thực hành

**Bài A — checksum coverage.** Protocol có `[magic][version][length][payload][CRC]`. Chọn chính xác các bytes được CRC bao phủ và giải thích vì sao. Nếu không bao gồm version, chuyện gì xảy ra khi version bit bị lật?

**Bài B — endian.** Tạo frame CRC32C, ghi checksum bằng big-endian và cố tình đọc little-endian. Quan sát mismatch. Đặc tả checksum field phải nêu điều gì?

**Bài C — corruption.** Dùng `EmbeddedChannel`, lật một bit ở payload và một bit ở checksum field. Xác nhận decoder không phát payload và tăng metric lỗi.

**Bài D — frame phân mảnh.** Chia header, payload và checksum thành nhiều lần `writeInbound`. Decoder chỉ phát sau khi đủ tất cả bytes.

**Bài E — nhiều frame.** Nối ba frame hợp lệ vào một ByteBuf và kiểm tra decoder phát ba payload đúng thứ tự. Sau đó làm hỏng checksum frame thứ hai; thiết kế policy cho frame thứ nhất và frame thứ ba.

**Bài F — giới hạn vai trò.** Một attacker thay payload rồi tính lại CRC32C. Vì sao decoder chấp nhận? Viết lại threat model nếu chuyển sang HMAC.

**Bài G — TLS.** Vẽ pipeline `SslHandler` và application CRC decoder/encoder. Xác định CRC được kiểm tra trên plaintext hay ciphertext và tại sao.

**Bài H — compression.** Thiết kế protocol nén payload và checksum. Chọn checksum trên compressed hay uncompressed bytes; bổ sung giới hạn kích thước sau giải nén và giải thích trade-off.

**Bài I — UDP.** Một DatagramPacket có checksum mismatch. Xác định message bị drop ở đâu, có cần sequence number/retry không và vì sao transport checksum không thay thế application authentication.

## 18. Checklist review checksum

- [ ] Mục tiêu checksum được xác định: lỗi ngẫu nhiên, kiểm tra lưu trữ hay yêu cầu khác.
- [ ] Thuật toán được ghi chính xác: CRC16, CRC32, CRC32C hay thuật toán khác.
- [ ] Không thay CRC32 bằng CRC32C giữa hai phía.
- [ ] Phạm vi checksum bao gồm đúng các field cần bảo vệ.
- [ ] Định nghĩa byte order, width và vị trí checksum field.
- [ ] Length được xác thực và giới hạn trước khi chờ/giữ payload.
- [ ] Decoder đợi đủ header + payload + checksum trước khi tính.
- [ ] Không phát payload cho business trước khi checksum hợp lệ.
- [ ] Mismatch được phân loại, metric và xử lý theo policy.
- [ ] Không coi CRC/hash không khóa là authentication.
- [ ] Nếu cần authenticity/confidentiality, dùng MAC/HMAC, AEAD hoặc TLS phù hợp.
- [ ] Với compression, giới hạn compressed/decompressed sizes và ratio.
- [ ] Với TCP, hiểu checksum tầng ứng dụng và transport có phạm vi khác nhau.
- [ ] Với UDP, xử lý DatagramPacket và datagram boundaries đúng.
- [ ] Reference-counted input/output được release theo ownership.
- [ ] Test valid, bit flip, checksum field, boundary, fragmented và coalesced frames.
- [ ] Không log payload/secret để chẩn đoán checksum mismatch.
- [ ] Không chặn EventLoop khi tính checksum hoặc chờ thêm bytes; với payload lớn, đo CPU và cân nhắc offload có giới hạn.

## 19. Tài liệu tham khảo

- [Java CRC32C API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/CRC32C.html) — CRC-32C trong JDK.
- [Java Checksum API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/zip/Checksum.html) — hợp đồng tính checksum.
- [Netty ByteBuf API](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html) — truy cập tuyệt đối, readable bytes và reference counting.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation và frame decoding.
- [Netty MessageToByteEncoder API](https://netty.io/4.1/api/io/netty/handler/codec/MessageToByteEncoder.html) — encode outbound messages.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử codec và pipeline.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ownership và lifecycle của ByteBuf.
- [RFC 4960, Appendix B](https://www.rfc-editor.org/rfc/rfc4960#appendix-B) — CRC32C checksum algorithm và test vectors trong SCTP.
- [NIST FIPS 198-1](https://csrc.nist.gov/pubs/fips/198-1/final) — HMAC.
- [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final) — GCM và authenticated encryption.
- [RFC 8446](https://www.rfc-editor.org/rfc/rfc8446) — TLS 1.3 record protection và protocol security.

**Kết luận:** Checksum là công cụ **phát hiện nhiều dạng dữ liệu bị hỏng**, không phải công cụ sửa dữ liệu hay xác thực người gửi. Trong Netty, hãy xác định chính xác bytes được bảo vệ, giới hạn frame, đợi đủ dữ liệu, xác minh trước khi phát payload và quản lý ByteBuf theo ownership. Khi threat model yêu cầu chống sửa đổi có chủ đích, dùng HMAC/AEAD/TLS thay vì kỳ vọng CRC32C cung cấp bảo mật. Các ví dụ minh họa Netty 4.x và JDK 9+; Content QA chuyên môn và kiểm thử tích hợp thực tế thuộc các bước tiếp theo của quy trình.
