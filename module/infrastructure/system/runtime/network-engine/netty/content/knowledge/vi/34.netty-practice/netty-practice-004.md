# Viết codec với kiểm thử phân mảnh và ghép khung

Trong Netty, một lần đọc từ socket không tương ứng với một thông điệp ứng dụng. TCP cung cấp một luồng byte liên tục: một khung có thể đến qua nhiều lần đọc, và nhiều khung có thể cùng xuất hiện trong một lần đọc. Codec phải khôi phục đúng ranh giới thông điệp trước khi chuyển dữ liệu cho handler.

Bài thực hành này xây dựng một codec nhị phân có header chứa độ dài payload, sau đó dùng **EmbeddedChannel** để kiểm tra hai tình huống quan trọng: một khung bị chia thành nhiều mảnh và nhiều khung được ghép trong cùng một luồng đầu vào. Ví dụ thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**, tập trung vào việc xây dựng client/server bất đồng bộ bằng Netty, xử lý Channel pipeline và quản lý ByteBuf an toàn.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích vì sao TCP không bảo toàn ranh giới thông điệp.
- Thiết kế một định dạng khung có trường độ dài và giới hạn kích thước.
- Viết decoder dùng ByteToMessageDecoder để tích lũy byte, chờ dữ liệu chưa đủ và phát ra nhiều thông điệp khi cần.
- Viết encoder dùng MessageToByteEncoder.
- Kiểm thử codec độc lập với socket thật bằng EmbeddedChannel.
- Quản lý quyền sở hữu ByteBuf và tránh chặn EventLoop trong quá trình giải mã.

## 1. Vấn đề phân mảnh và ghép khung

Giả sử ứng dụng gửi thông điệp `HELLO` trên TCP. Phía gửi có thể gọi write một lần, nhưng phía nhận có thể quan sát dữ liệu theo bất kỳ cách nào sau đây:

- **Phân mảnh (fragmentation):** header đến trước, payload đến sau; hoặc một khung bị chia thành nhiều lần đọc.
- **Ghép khung (coalescing):** một lần đọc chứa toàn bộ khung A và một phần hay toàn bộ khung B.
- **Kết hợp cả hai:** một lần đọc kết thúc giữa khung A, lần tiếp theo chứa phần còn lại của A cùng khung B và C.

TCP chỉ bảo đảm thứ tự byte. Nó không bảo đảm mỗi lần ghi tương ứng với một lần đọc. Vì vậy, logic kiểu “mỗi lần channelRead là một message” sẽ lỗi khi tải mạng, kích thước gói hoặc lịch thực thi thay đổi.

Codec cần biến luồng byte thành chuỗi thông điệp hoàn chỉnh:

1. Tích lũy byte nhận được.
2. Kiểm tra xem đã có đủ header chưa.
3. Đọc độ dài payload từ header.
4. Nếu payload chưa đủ, giữ nguyên dữ liệu và chờ lần đọc tiếp theo.
5. Khi có đủ một khung, phát ra một message.
6. Tiếp tục xử lý nếu buffer còn chứa khung tiếp theo.

Netty đã hỗ trợ cơ chế tích lũy này trong ByteToMessageDecoder. Ta chỉ cần triển khai cách nhận diện một khung.

## 2. Thiết kế định dạng khung

Ta sử dụng một giao thức minh họa có header 8 byte:

| Offset | Kích thước | Trường | Ý nghĩa |
|---:|---:|---|---|
| 0 | 2 byte | Magic | Giá trị cố định `0xCAFE`, giúp phát hiện dữ liệu sai định dạng |
| 2 | 1 byte | Version | Phiên bản giao thức, ví dụ `1` |
| 3 | 1 byte | Type | Loại thông điệp |
| 4 | 4 byte | Payload length | Số byte payload, số nguyên không dấu, big-endian |
| 8 | N byte | Payload | Nội dung thông điệp |

Trong ví dụ này, payload tối đa là 1 MiB. Tổng độ dài khung bằng `8 + payload length`.

Quy ước cần thống nhất giữa encoder và decoder:

- Các số nguyên nhiều byte dùng big-endian. Các phương thức `writeShort`, `writeInt`, `readUnsignedShort` và `readUnsignedInt` của ByteBuf mặc định dùng thứ tự byte này.
- Trường độ dài chỉ tính payload, không tính 8 byte header.
- Decoder từ chối magic hoặc version không hợp lệ.
- Decoder từ chối payload lớn hơn giới hạn trước khi chờ hoặc tạo slice cho payload.
- Type là một byte không dấu; ứng dụng có thể kiểm tra danh sách type được hỗ trợ ở tầng xử lý thông điệp.

Giới hạn kích thước là một phần của giao thức. Nếu không giới hạn, một header lỗi hoặc có chủ đích độc hại có thể khiến decoder giữ lại lượng dữ liệu quá lớn.

## 3. Mô hình message

Message giữ phần payload trong một ByteBuf. Ta kế thừa DefaultByteBufHolder để đối tượng message cũng có reference count và tuân theo vòng đời của buffer.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.DefaultByteBufHolder;

public final class WireMessage extends DefaultByteBufHolder {
    private final int version;
    private final int type;

    public WireMessage(int version, int type, ByteBuf content) {
        super(content);
        this.version = version;
        this.type = type;
    }

    public int version() {
        return version;
    }

    public int type() {
        return type;
    }
}
~~~

Payload được truyền vào constructor là tài nguyên mà WireMessage sở hữu. Khi message được giải phóng, ByteBuf bên trong cũng được giảm reference count tương ứng.

Cách biểu diễn này tránh phải sao chép payload sang byte array trong mỗi lần decode. Đổi lại, mọi nơi giữ message sau callback phải tuân thủ quy tắc retain/release của Netty.

## 4. Viết decoder xử lý dữ liệu chưa đủ

ByteToMessageDecoder quản lý cumulation buffer: dữ liệu từ nhiều lần đọc được tích lũy để decoder có thể nhìn thấy một khung hoàn chỉnh. Decoder không cần tự tạo danh sách các mảnh TCP.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class WireMessageDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0xCAFE;
    static final int VERSION = 1;
    static final int HEADER_LENGTH = 8;
    static final int MAX_PAYLOAD = 1024 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        // Chưa có đủ header: giữ nguyên readerIndex và chờ thêm byte.
        if (in.readableBytes() < HEADER_LENGTH) {
            return;
        }

        in.markReaderIndex();

        int magic = in.readUnsignedShort();
        int version = in.readUnsignedByte();
        int type = in.readUnsignedByte();
        long payloadLength = in.readUnsignedInt();

        if (magic != MAGIC) {
            throw new CorruptedFrameException(
                    "Invalid magic: " + Integer.toHexString(magic));
        }

        if (version != VERSION) {
            throw new CorruptedFrameException(
                    "Unsupported protocol version: " + version);
        }

        // Đọc độ dài dưới dạng long vì trường trên wire là uint32.
        // Kiểm tra giới hạn trước khi ép kiểu sang int.
        if (payloadLength > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                    "Payload exceeds limit: " + payloadLength);
        }

        // Header đã được đọc nhưng payload chưa đến đủ.
        // Quay lại đầu khung để lần decode sau đọc lại header.
        if (in.readableBytes() < payloadLength) {
            in.resetReaderIndex();
            return;
        }

        // Slice có retain: message mới sở hữu một reference đến payload.
        ByteBuf payload = in.readRetainedSlice((int) payloadLength);
        out.add(new WireMessage(version, type, payload));
    }
}
~~~

Có ba điểm quyết định tính đúng đắn của decoder:

**Kiểm tra đủ header trước khi đọc.** Nếu chưa đủ 8 byte, decoder trả về mà không thay đổi readerIndex. Khi có dữ liệu mới, Netty gọi decode lại trên cumulation buffer.

**Đánh dấu và khôi phục readerIndex khi payload chưa đủ.** Decoder cần đọc trường độ dài để biết phải chờ bao nhiêu byte. Nếu payload chưa hoàn chỉnh, `resetReaderIndex()` đưa buffer về đầu khung. Nếu không khôi phục, lần decode sau sẽ coi byte payload là magic hoặc version và làm lệch toàn bộ luồng.

**Chỉ phát message khi đã có trọn payload.** `readRetainedSlice` tạo view trên vùng nhớ hiện có và tăng reference count. Message giữ quyền sở hữu reference đó. Decoder không cần sao chép payload, nhưng người nhận message phải giải phóng đúng lúc.

Sau khi phát một message, ByteToMessageDecoder tiếp tục gọi decode nếu buffer còn byte. Nhờ vậy, một lần đọc chứa hai hoặc nhiều khung vẫn tạo ra đủ các message tương ứng.

## 5. Viết encoder tạo khung

Encoder ghi header và payload theo đúng thứ tự đã định nghĩa. Nó chỉ đọc vùng byte hiện có của payload, không thay đổi readerIndex của buffer nguồn.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.EncoderException;
import io.netty.handler.codec.MessageToByteEncoder;
import io.netty.handler.codec.TooLongFrameException;

public final class WireMessageEncoder
        extends MessageToByteEncoder<WireMessage> {

    @Override
    protected void encode(
            ChannelHandlerContext ctx,
            WireMessage msg,
            ByteBuf out) {

        if (msg.version() != WireMessageDecoder.VERSION) {
            throw new EncoderException(
                    "Unsupported protocol version: " + msg.version());
        }

        if (msg.type() < 0 || msg.type() > 255) {
            throw new EncoderException("Type must fit in one unsigned byte");
        }

        ByteBuf payload = msg.content();
        int payloadLength = payload.readableBytes();

        if (payloadLength > WireMessageDecoder.MAX_PAYLOAD) {
            throw new TooLongFrameException(
                    "Payload exceeds limit: " + payloadLength);
        }

        out.writeShort(WireMessageDecoder.MAGIC);
        out.writeByte(msg.version());
        out.writeByte(msg.type());
        out.writeInt(payloadLength);
        out.writeBytes(payload, payload.readerIndex(), payloadLength);
    }
}
~~~

MessageToByteEncoder quản lý message đầu vào theo cơ chế reference counting của Netty và giải phóng message sau khi encode thành công hoặc thất bại. Vì vậy, khi chuyển message vào outbound pipeline, caller phải coi đó là thao tác chuyển quyền sở hữu theo quy ước của pipeline; không tự release thêm cùng reference sau khi đã chuyển.

## 6. Lắp codec vào Channel pipeline

Decoder xử lý inbound data; encoder xử lý outbound message. Có thể đăng ký chúng trong ChannelInitializer như sau:

~~~java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;

public final class ClientChannelInitializer
        extends ChannelInitializer<SocketChannel> {

    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline()
                .addLast("decoder", new WireMessageDecoder())
                .addLast("encoder", new WireMessageEncoder())
                .addLast("application", new MessageHandler());
    }
}
~~~

MessageHandler là handler nghiệp vụ nhận WireMessage. Nếu handler kế thừa SimpleChannelInboundHandler<WireMessage>, Netty tự giải phóng message sau khi callback `channelRead0` kết thúc. Nếu cần chuyển message sang một tác vụ bất đồng bộ chạy sau callback, hãy retain trước khi chuyển và release trong `finally` của tác vụ đó.

Không thực hiện truy vấn cơ sở dữ liệu, gọi HTTP đồng bộ, chờ khóa lâu hoặc xử lý CPU nặng trong decoder. Decode chạy trên EventLoop của Channel; một thao tác chặn có thể làm chậm cả những Channel khác đang dùng cùng EventLoop. Decoder nên tập trung vào kiểm tra header, giới hạn kích thước và tách payload.

Mỗi Channel cần một instance decoder riêng. ByteToMessageDecoder giữ trạng thái cumulation nên không được đánh dấu `@Sharable` hoặc dùng chung một instance cho nhiều Channel.

## 7. Kiểm thử phân mảnh và ghép khung bằng EmbeddedChannel

EmbeddedChannel chạy pipeline Netty ngay trong tiến trình kiểm thử. Ta có thể chủ động đưa từng đoạn ByteBuf vào pipeline để mô phỏng cách TCP chia hoặc ghép byte mà không cần mở socket.

Ví dụ dưới đây dùng JUnit 5. Tạo lớp trợ giúp để sinh một khung theo đúng định dạng đã thiết kế:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

final class WireCodecTestSupport {
    private WireCodecTestSupport() {
    }

    static byte[] frame(int type, byte[] payload) {
        ByteBuf buffer = Unpooled.buffer(8 + payload.length);
        try {
            buffer.writeShort(0xCAFE);
            buffer.writeByte(1);
            buffer.writeByte(type);
            buffer.writeInt(payload.length);
            buffer.writeBytes(payload);

            byte[] result = new byte[buffer.readableBytes()];
            buffer.readBytes(result);
            return result;
        } finally {
            buffer.release();
        }
    }
}
~~~

### 7.1. Một khung đến qua nhiều lần đọc

Ta chia khung thành ba phần ghi liên tiếp. Phần đầu chứa 5 byte nên header chưa đủ; phần thứ hai hoàn tất header nhưng mới mang thêm 2 byte payload; phần cuối mới hoàn tất payload. Cách chia này kiểm tra cả hai nhánh chờ dữ liệu của decoder.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageDecoderFragmentationTest {

    @Test
    void decodesFrameSplitAcrossReads() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageDecoder());

        byte[] payload = "xin chao".getBytes(StandardCharsets.UTF_8);
        byte[] wire = WireCodecTestSupport.frame(7, payload);
        int headerSplitAt = 5;
        int payloadSplitAt = WireMessageDecoder.HEADER_LENGTH + 2;

        try {
            boolean producedAfterPartialHeader = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(wire, 0, headerSplitAt)));

            assertFalse(producedAfterPartialHeader);
            assertNull(channel.readInbound());

            boolean producedAfterPartialPayload = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(
                                    wire, headerSplitAt, payloadSplitAt)));

            assertFalse(producedAfterPartialPayload);
            assertNull(channel.readInbound());

            boolean producedAfterFinalPart = channel.writeInbound(
                    Unpooled.wrappedBuffer(
                            Arrays.copyOfRange(
                                    wire, payloadSplitAt, wire.length)));

            assertTrue(producedAfterFinalPart);

            WireMessage decoded = channel.readInbound();
            assertNotNull(decoded);

            try {
                assertEquals(1, decoded.version());
                assertEquals(7, decoded.type());

                byte[] actualPayload =
                        new byte[decoded.content().readableBytes()];
                decoded.content().getBytes(
                        decoded.content().readerIndex(), actualPayload);

                assertArrayEquals(payload, actualPayload);
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Kiểm thử này xác nhận decoder giữ lại phần đầu khi header chưa đủ, sau đó khôi phục readerIndex khi header đã đủ nhưng payload còn thiếu. Hai lần ghi đầu không tạo message; lần ghi cuối hoàn tất khung và đưa message vào inbound queue.

### 7.2. Nhiều khung đến trong cùng một lần đọc

Tiếp theo, ta nối byte của hai khung thành một buffer rồi ghi vào EmbeddedChannel một lần. Decoder phải phát hai WireMessage theo đúng thứ tự.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageDecoderCoalescingTest {

    @Test
    void decodesMultipleFramesFromOneRead() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageDecoder());

        byte[] firstPayload = "first".getBytes(StandardCharsets.UTF_8);
        byte[] secondPayload = "second".getBytes(StandardCharsets.UTF_8);
        byte[] firstFrame = WireCodecTestSupport.frame(1, firstPayload);
        byte[] secondFrame = WireCodecTestSupport.frame(2, secondPayload);

        byte[] combined = new byte[firstFrame.length + secondFrame.length];
        System.arraycopy(firstFrame, 0, combined, 0, firstFrame.length);
        System.arraycopy(
                secondFrame, 0, combined,
                firstFrame.length, secondFrame.length);

        WireMessage first = null;
        WireMessage second = null;

        try {
            assertTrue(channel.writeInbound(
                    Unpooled.wrappedBuffer(combined)));

            first = channel.readInbound();
            second = channel.readInbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals(1, first.type());
            assertEquals(2, second.type());
            assertNull(channel.readInbound());

            assertPayload(first, firstPayload);
            assertPayload(second, secondPayload);
        } finally {
            if (first != null) {
                first.release();
            }
            if (second != null) {
                second.release();
            }
            channel.finishAndReleaseAll();
        }
    }

    private static void assertPayload(WireMessage message, byte[] expected) {
        byte[] actual = new byte[message.content().readableBytes()];
        message.content().getBytes(message.content().readerIndex(), actual);
        assertArrayEquals(expected, actual);
    }
}
~~~

Điểm quan trọng là decoder không dừng sau message đầu tiên. ByteToMessageDecoder tiếp tục gọi decode khi vẫn còn dữ liệu trong cumulation buffer. Vì vậy, hai khung liên tiếp được phát ra trong cùng một lần `writeInbound`.

### 7.3. Kiểm tra encoder ghi đúng wire format

Kiểm thử encoder giúp phát hiện lỗi lệch offset, sai thứ tự trường hoặc ghi độ dài theo tổng khung thay vì độ dài payload.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class WireMessageEncoderTest {

    @Test
    void writesHeaderAndPayload() {
        EmbeddedChannel channel =
                new EmbeddedChannel(new WireMessageEncoder());

        byte[] payload = "ok".getBytes(StandardCharsets.UTF_8);
        WireMessage message = new WireMessage(
                1, 9, Unpooled.wrappedBuffer(payload));

        try {
            assertTrue(channel.writeOutbound(message));

            ByteBuf encoded = channel.readOutbound();
            assertNotNull(encoded);

            try {
                assertEquals(0xCAFE, encoded.readUnsignedShort());
                assertEquals(1, encoded.readUnsignedByte());
                assertEquals(9, encoded.readUnsignedByte());
                assertEquals((long) payload.length, encoded.readUnsignedInt());

                byte[] actualPayload = new byte[encoded.readableBytes()];
                encoded.readBytes(actualPayload);
                assertArrayEquals(payload, actualPayload);
            } finally {
                encoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Ba kiểm thử trên bao phủ các hành vi cốt lõi: encoder tạo đúng khung, decoder chờ khi khung chưa đủ và decoder tách được nhiều khung trong một lần đọc. Trong dự án thực tế, nên bổ sung kiểm thử cho magic sai, version không hỗ trợ, payload vượt giới hạn, payload rỗng và các ranh giới kích thước như 1 byte hoặc đúng giới hạn tối đa.

## 8. Dùng LengthFieldBasedFrameDecoder khi phù hợp

Với giao thức có trường độ dài đơn giản, Netty cung cấp LengthFieldBasedFrameDecoder để xử lý việc tích lũy và tách khung. Với định dạng của bài này:

- Header dài 8 byte.
- Trường độ dài bắt đầu tại offset 4.
- Trường độ dài chiếm 4 byte.
- Giá trị độ dài chỉ tính payload.
- Không bỏ byte nào khỏi khung trước khi parser đọc header.

Có thể cấu hình frame decoder như sau:

~~~java
pipeline.addLast(
        "frameDecoder",
        new LengthFieldBasedFrameDecoder(
                WireMessageDecoder.HEADER_LENGTH
                        + WireMessageDecoder.MAX_PAYLOAD,
                4,
                4,
                0,
                0));
pipeline.addLast("messageParser", new WireMessageFrameParser());
~~~

WireMessageFrameParser trong cấu hình này là một MessageToMessageDecoder<ByteBuf> đọc một khung đã hoàn chỉnh, xác minh magic/version rồi tạo WireMessage. Không đặt WireMessageDecoder ở sau LengthFieldBasedFrameDecoder vì cả hai đều đang đảm nhiệm việc tích lũy và xác định ranh giới khung. Hãy chọn một trong hai cách:

- Dùng WireMessageDecoder tự viết khi cần kiểm soát toàn bộ quy trình đọc header, kiểm tra độ dài và tách payload trong một lớp.
- Dùng LengthFieldBasedFrameDecoder khi giao thức phù hợp với cấu hình trường độ dài, sau đó đặt một parser chuyên đọc nội dung của khung.

Dù chọn cách nào, vẫn phải kiểm tra magic, version, type và giới hạn payload ở tầng thích hợp.

## 9. Các lỗi thường gặp và cách xử lý

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Giả định một lần đọc là một message | Mất hoặc ghép sai ranh giới thông điệp | Dùng ByteToMessageDecoder hoặc frame decoder phù hợp |
| Đọc header khi chưa đủ byte | Đọc thiếu dữ liệu hoặc phát sinh lỗi index | Kiểm tra `readableBytes()` trước khi đọc |
| Không reset readerIndex khi payload chưa đủ | Lần decode sau bắt đầu ở giữa khung | Mark trước khi đọc header và reset nếu phải chờ |
| Dùng signed int cho uint32 mà không kiểm tra | Giá trị độ dài lớn có thể thành số âm | Đọc bằng `readUnsignedInt()` vào long, kiểm tra giới hạn rồi mới ép kiểu |
| Không giới hạn payload | Buffer tích lũy có thể tăng quá lớn | Đặt MAX_PAYLOAD và từ chối khung vượt giới hạn |
| Dùng `readSlice()` rồi giữ payload sau callback | Payload có thể bị giải phóng cùng buffer gốc | Dùng `readRetainedSlice()` hoặc copy có chủ đích |
| Quên release message trong handler thường | Rò rỉ bộ nhớ tham chiếu | Chuyển ownership rõ ràng, dùng retain/release đúng cặp |
| Release message hai lần sau khi encoder đã nhận | Reference count có thể xuống dưới 0 | Tuân theo quy ước chuyển ownership của outbound pipeline |
| Chặn EventLoop trong decode | Các Channel dùng EventLoop đó bị chậm | Chỉ parse nhanh trong decoder; chuyển công việc chặn sang executor phù hợp |

Khi một message được phát từ decoder, quyền sở hữu reference của payload được chuyển vào WireMessage. Nếu handler dùng SimpleChannelInboundHandler, message thường được tự giải phóng sau callback. Nếu handler giữ message để xử lý sau, hãy retain trước khi callback kết thúc và bảo đảm release trong mọi nhánh, kể cả khi tác vụ thất bại.

Với lỗi cấu trúc như magic sai hoặc độ dài vượt giới hạn, ví dụ này chọn fail fast bằng exception. Ứng dụng nên quyết định chính sách ở tầng Channel: ghi log có giới hạn, đóng kết nối không hợp lệ và tránh log toàn bộ payload nhạy cảm. Nếu giao thức yêu cầu tự đồng bộ lại sau byte rác, cần thiết kế thuật toán tìm magic có giới hạn và kiểm thử riêng; không nên âm thầm bỏ byte tùy tiện.

## 10. Quy trình tự kiểm tra

Trước khi đưa codec vào client/server, hãy xác nhận:

- Encoder và decoder dùng cùng thứ tự byte, offset và định nghĩa độ dài.
- Decoder không phát message khi mới có một phần header hoặc payload.
- Decoder phát đủ số message khi một buffer chứa nhiều khung.
- Payload rỗng và payload đúng giới hạn được xử lý nhất quán.
- Payload vượt giới hạn bị từ chối trước khi tạo retained slice.
- Mọi message được giữ lại ngoài callback đều có retain/release cân bằng.
- Decoder là instance riêng cho từng Channel.
- Công việc trong EventLoop có thời gian thực thi ngắn và không chờ I/O đồng bộ.

Có thể mở rộng bài thực hành bằng các nhiệm vụ sau:

1. Viết test gửi một khung theo từng byte, thay vì chỉ chia thành hai phần.
2. Viết test gửi ba khung liên tiếp, trong đó lần đọc đầu kết thúc giữa khung thứ hai.
3. Thêm checksum vào cuối payload và chỉ phát message sau khi checksum hợp lệ.
4. Thêm type cụ thể cho thông điệp đăng nhập và heartbeat, rồi kiểm tra type không được hỗ trợ.
5. Viết cùng giao thức bằng LengthFieldBasedFrameDecoder và so sánh độ phức tạp của parser.

Khi các kiểm thử phân mảnh, ghép khung và vòng đời ByteBuf đều đạt, codec đã có nền tảng đáng tin cậy để tích hợp vào pipeline Netty.
