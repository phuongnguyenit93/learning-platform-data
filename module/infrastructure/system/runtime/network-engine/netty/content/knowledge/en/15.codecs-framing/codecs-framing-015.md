# Kiểm thử phân mảnh, ghép khung và dữ liệu không hợp lệ

> **Chương:** Codec và định khung  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Kiểm chứng decoder/encoder Netty trước dữ liệu TCP bị chia mảnh, nhiều frame đến liền nhau và các đầu vào sai định dạng hoặc vượt giới hạn.

TCP cung cấp một **luồng byte có thứ tự**, không cung cấp ranh giới message của ứng dụng. Một lần **write()** phía client có thể được nhận thành nhiều lần **channelRead()** ở server; ngược lại, nhiều lần ghi có thể được hệ điều hành và Netty gom thành một lần đọc. Vì vậy, decoder phải chịu được cả **fragmentation** (một frame bị chia qua nhiều lần đọc) và **coalescing** (nhiều frame nằm trong một lần đọc).

Một codec chỉ chạy với chuỗi “đẹp” được gửi bằng một lần write chưa được kiểm thử đầy đủ. Decoder thực tế còn phải xử lý header chưa đủ byte, length sai, frame quá lớn, payload lỗi, checksum không khớp, frame bị cắt khi kết nối đóng và nhiều frame nối tiếp nhau. Nếu xử lý sai, hệ thống có thể mất đồng bộ luồng byte, tạo allocation quá lớn, giữ cumulation vô hạn hoặc làm hỏng quyền sở hữu **ByteBuf**.

Bài học thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**: xây dựng client/server mạng bất đồng bộ với EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf/reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

**Mục tiêu học tập:**

1. Giải thích vì sao ranh giới **write()** không phải ranh giới frame TCP.
2. Dùng **EmbeddedChannel** để mô phỏng fragment, nhiều frame trong một lần đọc và các trường hợp biên.
3. Thiết kế decoder chỉ tiêu thụ byte khi đã đủ frame, không đọc vượt **readableBytes()**.
4. Phân biệt **CorruptedFrameException**, **TooLongFrameException**, lỗi payload và lỗi kết nối đóng giữa frame.
5. Kiểm tra giới hạn frame, checksum, version, magic, length field và khả năng phục hồi/đóng Channel.
6. Bảo đảm ByteBuf được release hoặc bàn giao đúng ownership trong cả test thành công và test lỗi.

## 1. TCP là byte stream: vì sao phải định khung?

Giả sử client gửi hai message:

~~~text
write #1: [HEADER A][PAYLOAD A]
write #2: [HEADER B][PAYLOAD B]
~~~

Server không nhất thiết nhận đúng hai callback tương ứng. Các cách phân mảnh/ghép hợp lệ gồm:

~~~text
Trường hợp 1 — một frame bị chia:
read #1: [HEADER A][PAY]
read #2: [LOAD A]

Trường hợp 2 — hai frame gộp chung:
read #1: [HEADER A][PAYLOAD A][HEADER B][PAYLOAD B]

Trường hợp 3 — chia ở ranh giới bất kỳ:
read #1: [HEAD]
read #2: [ER A][PAYLOAD A][HEADER B]
read #3: [PAYLOAD B]
~~~

**Không có bảo đảm** một **channelRead** tương ứng với một **write** ở phía peer. Đây là đặc tính của TCP stream, không phải bug của Netty hoặc NIC.

### UDP khác TCP ở điểm nào?

UDP giữ ranh giới datagram: một lần gửi datagram tương ứng một đơn vị datagram nhận được (nếu gói đến). Tuy nhiên, UDP có thể mất, trùng, đảo thứ tự datagram; kích thước datagram còn bị giới hạn bởi mạng/IP. Một **DatagramPacket** không cần ghép các datagram lại để khôi phục ranh giới TCP frame, nhưng payload vẫn cần validate protocol length, version và cấu trúc.

**Trong bài này, các test framing chính dùng TCP/ByteBuf.** Nếu dùng UDP, viết test riêng cho từng DatagramPacket và chính sách payload, không áp dụng máy móc mô hình cumulation của TCP.

## 2. Decoder cần giữ lại dữ liệu chưa đủ, phát hết frame đã đủ

Netty có **ByteToMessageDecoder** làm nền cho nhiều decoder. Nó quản lý cumulation buffer và gọi **decode(ctx, in, out)** khi có dữ liệu. Một decoder chuẩn cần tuân thủ hai nguyên tắc:

- Nếu chưa đủ header hoặc payload, **return mà không tiêu thụ phần byte của frame chưa hoàn chỉnh**.
- Nếu có đủ frame, tiêu thụ chính xác byte của frame đó, phát message ra **out**, rồi tiếp tục xử lý nếu còn frame khác trong cumulation.

~~~mermaid
flowchart TD
    A["ByteBuf mới từ socket"] --> B["Cumulate với bytes còn lại"]
    B --> C{"Đủ header?"}
    C -- "Chưa" --> W["Giữ lại và chờ lần read sau"]
    C -- "Đủ" --> D["Validate magic/version/length"]
    D --> E{"Đủ payload + trailer?"}
    E -- "Chưa" --> W
    E -- "Đủ" --> F["Tạo frame và tiêu thụ đúng số byte"]
    F --> G{"Còn byte trong cumulation?"}
    G -- "Có" --> C
    G -- "Không" --> H["Chờ lần read tiếp"]
    D --> X["Dữ liệu sai: reject/close theo policy"]
~~~

### Ví dụ frame length-prefix

Một giao thức đơn giản có dạng:

~~~text
+---------------------+--------------------------+
| Length (4 bytes)    | Payload (N bytes)        |
+---------------------+--------------------------+
~~~

Giả sử trường length chứa **tổng số byte của cả frame, gồm 4 byte header**. Khi dùng **LengthFieldBasedFrameDecoder**, cấu hình phải phản ánh đúng định nghĩa đó. Nếu length chỉ tính payload, **lengthAdjustment** và **maxFrameLength** phải đổi tương ứng.

~~~java
int maxPayload = 64 * 1024;
int headerBytes = 4;

pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    maxPayload + headerBytes, // max frame tính cả header
    0,                        // length field bắt đầu ở offset 0
    4,                        // length field dài 4 byte
    -4,                       // length đã gồm header, trừ 4 rồi cộng field end
    4                         // bỏ header trước khi phát payload
));
~~~

Netty tính frame length từ giá trị trường length, **lengthAdjustment** và vị trí kết thúc trường length. Thay đổi một tham số sai có thể làm decoder đợi quá lâu, cắt mất payload hoặc phát nhầm byte của frame tiếp theo.

### Các decoder framing thường dùng

| Decoder | Định dạng | Lưu ý kiểm thử |
| --- | --- | --- |
| **FixedLengthFrameDecoder** | Mọi frame có cùng độ dài | Fragmentation và nhiều frame nối tiếp |
| **LineBasedFrameDecoder** | Dòng kết thúc CR/LF | Fragment ở giữa dòng, dòng quá dài, delimiter split |
| **DelimiterBasedFrameDecoder** | Frame kết thúc bởi delimiter tùy chọn | Nhiều delimiter, delimiter bị chia qua lần đọc, max length |
| **LengthFieldBasedFrameDecoder** | Header chứa độ dài frame/payload | Header fragment, length sai, boundary, oversize |
| **ByteToMessageDecoder** tự viết | Protocol tùy chỉnh | Header/body chưa đủ, malformed field, checksum, trailing bytes |

**Không tự viết decoder chỉ để tái tạo một decoder chuẩn đã có.** Dùng decoder có sẵn khi framing phù hợp; decoder tự viết cần thiết khi protocol có quy tắc riêng như magic, version, checksum, compression hoặc field validation phức tạp.

## 3. Bộ dữ liệu kiểm thử cần bao phủ điều gì?

Một bộ test tốt nên chia thành các nhóm:

| Nhóm | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Fragmentation | Header bị chia thành nhiều lần đọc | Không phát frame sớm, không lỗi |
| Fragmentation | Payload bị chia ở giữa | Cumulation giữ phần trước, phát khi đủ |
| Coalescing | Hai hoặc nhiều frame liền nhau | Phát đúng từng frame, không gộp sai |
| Boundary | Frame đúng kích thước tối đa | Chấp nhận |
| Boundary | Frame lớn hơn giới hạn một byte | Từ chối |
| Header invalid | Magic/version/length sai | Corrupted/validation failure |
| Payload invalid | Checksum, encoding hoặc field sai | Từ chối theo protocol |
| Truncated | Channel đóng khi header/body còn thiếu | Không âm thầm coi là frame hợp lệ |
| Trailing bytes | Frame hợp lệ nối với byte rác | Phát frame đúng rồi xử lý phần rác theo protocol |
| Empty payload | Frame có length bằng 0 nếu protocol cho phép | Xử lý rõ ràng |
| Burst | Nhiều frame trong một ByteBuf lớn | Không bỏ frame, không leak |
| Ownership | Decoder phát retained ByteBuf, test lấy message | Release đúng số lần |

### Đừng chỉ test một ví dụ mỗi nhóm

Một frame 100 byte có thể chia thành 100 lần đọc một byte, hoặc chia theo những ranh giới đặc biệt:

- Một byte cuối của length field.
- Byte cuối header và byte đầu payload.
- Byte cuối payload và checksum/trailer.
- Ranh giới giữa frame A và frame B.
- Một ByteBuf chứa frame A hoàn chỉnh cộng nửa frame B.

Các điểm này thường phát hiện lỗi **readerIndex**, phép tính length và điều kiện “đủ frame” tốt hơn một phép chia đôi ngẫu nhiên.

## 4. Thiết kế một protocol mẫu có header và checksum

Để test malformed data rõ ràng, bài thực hành dùng protocol minh họa:

~~~text
+--------+---------+----------------+-------------+----------+
| Magic  | Version | Payload length | Payload     | Checksum |
| 2 byte | 1 byte  | 2 byte         | N byte      | 1 byte   |
+--------+---------+----------------+-------------+----------+
~~~

Quy ước:

- **Magic**: **0xCAFE**, giúp nhận ra đúng protocol.
- **Version**: hiện chỉ chấp nhận **1**.
- **Payload length**: số byte payload, unsigned 16-bit big-endian.
- **Payload**: tối đa **4.096 byte**.
- **Checksum**: XOR 8-bit của tất cả byte payload, chỉ dùng minh họa phát hiện lỗi ngẫu nhiên.

Tổng kích thước frame:

\[
\text{frameBytes} = 2 + 1 + 2 + \text{payloadLength} + 1
= 6 + \text{payloadLength}
\]

**XOR không phải checksum mạnh hay cơ chế bảo mật.** Nó không chống được sửa đổi có chủ đích và có thể bỏ sót nhiều kiểu lỗi. Protocol thực tế nên dùng CRC phù hợp cho lỗi truyền hoặc MAC/chữ ký khi cần xác thực toàn vẹn trước đối thủ; đồng thời xác thực và giới hạn length trước khi cấp phát payload.

### Những trường hợp malformed

| Trường | Sai lệch | Lý do từ chối |
| --- | --- | --- |
| Magic | Khác **0xCAFE** | Không phải protocol mong đợi |
| Version | Khác **1** | Phiên bản không hỗ trợ |
| Length | Lớn hơn 4.096 | Có nguy cơ allocation/CPU/memory abuse |
| Payload | Checksum không khớp | Dữ liệu bị hỏng hoặc protocol sai |
| Frame | Channel đóng khi còn thiếu byte | Frame bị cắt giữa chừng |
| Sequence | Field/flag không hợp lệ (nếu mở rộng) | Không tuân thủ state machine protocol |

## 5. Decoder tùy chỉnh: chỉ phát frame khi đủ toàn bộ dữ liệu

Protocol mẫu có header 5 byte và checksum 1 byte ở cuối. Decoder phải:

1. Chờ đủ **5 byte header** trước khi đọc magic, version và length.
2. Validate header trước khi giữ/cấp phát payload lớn.
3. Từ chối length lớn hơn **MAX_PAYLOAD**.
4. Tính tổng frame length, gồm header + payload + checksum.
5. Nếu chưa đủ toàn frame, return mà **không dịch readerIndex**.
6. Khi đủ, đọc payload bằng **readRetainedSlice** để chuyển một frame ByteBuf có ownership cho downstream.
7. Kiểm tra checksum; nếu sai, release payload vừa retain trước khi ném lỗi.
8. Khi Channel đóng, từ chối phần byte còn sót nếu nó là frame bị cắt.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class ProtocolFrameDecoder extends ByteToMessageDecoder {
    static final int MAGIC = 0xCAFE;
    static final int VERSION = 1;
    static final int HEADER_BYTES = 5;
    static final int TRAILER_BYTES = 1;
    static final int MAX_PAYLOAD = 4096;

    @Override
    protected void decode(ChannelHandlerContext ctx,
                          ByteBuf in, List<Object> out) {
        // Không đọc header nếu chưa đủ 5 byte.
        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        int start = in.readerIndex();
        int magic = in.getUnsignedShort(start);
        int version = in.getUnsignedByte(start + 2);
        int length = in.getUnsignedShort(start + 3);

        if (magic != MAGIC) {
            throw new CorruptedFrameException("Invalid magic");
        }
        if (version != VERSION) {
            throw new CorruptedFrameException(
                "Unsupported protocol version: " + version);
        }
        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload length " + length + " exceeds " + MAX_PAYLOAD);
        }

        int totalFrameLength = HEADER_BYTES + length + TRAILER_BYTES;
        if (in.readableBytes() < totalFrameLength) {
            return; // Giữ nguyên readerIndex, chờ lần read tiếp.
        }

        in.skipBytes(HEADER_BYTES);
        ByteBuf payload = in.readRetainedSlice(length);
        int expectedChecksum = in.readUnsignedByte();

        int actualChecksum = 0;
        for (int i = payload.readerIndex();
             i < payload.writerIndex(); i++) {
            actualChecksum ^= payload.getUnsignedByte(i);
        }

        if (actualChecksum != expectedChecksum) {
            payload.release(); // Không chuyển ownership vì frame bị từ chối.
            throw new CorruptedFrameException("Checksum mismatch");
        }

        out.add(payload); // Downstream nhận ownership của retained frame.
    }

    @Override
    protected void decodeLast(ChannelHandlerContext ctx,
                              ByteBuf in, List<Object> out) throws Exception {
        // Khi đóng Channel, cho phép phát hết các frame hoàn chỉnh còn lại.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);

            if (in.readerIndex() == oldReaderIndex) {
                throw new CorruptedFrameException(
                    "Connection closed with an incomplete frame");
            }
        }
    }
}
~~~

### Vì sao decode không được skip header trước khi đủ payload?

Một lỗi phổ biến là:

~~~java
// SAI: đã tiêu thụ header dù payload còn thiếu.
int length = in.readUnsignedShort();
if (in.readableBytes() < length) {
    return;
}
~~~

Khi lần đọc sau đến, decoder có thể bắt đầu từ giữa payload nhưng lại hiểu byte đầu payload thành header mới. Luồng byte mất đồng bộ và những frame sau có thể bị parse sai.

Decoder mẫu ở trên dùng **getUnsigned...** để quan sát header mà không dịch chỉ số. Chỉ khi đã có toàn bộ frame mới **skipBytes/readRetainedSlice/readUnsignedByte** để tiêu thụ đúng số byte.

### Về decodeLast

Mặc định **ByteToMessageDecoder** gọi logic decode khi Channel inactive, nhưng một protocol cần phát hiện frame bị cắt nên định nghĩa rõ hành vi ở **decodeLast**. Vòng lặp ở đây cho phép phát nhiều frame hoàn chỉnh đang nằm trong cumulation; nếu còn byte mà decode không tiến triển, đó là frame cuối chưa hoàn chỉnh và bị từ chối.

Nếu protocol cho phép đóng kết nối với một trailer tùy chọn hoặc bỏ qua padding, hãy thay chính sách decodeLast theo spec. Không được tự động coi mọi byte còn lại là hợp lệ.

### Lưu ý về checksum và ByteBuf ownership

- **readRetainedSlice(length)** tạo view giữ được quyền sống khi cumulation được decoder giải phóng.
- Nếu checksum sai, decoder đã tạo retained payload nhưng chưa đưa vào out, nên phải **payload.release()** trước khi ném lỗi.
- Nếu checksum đúng, **out.add(payload)** chuyển ownership cho downstream; decoder không release payload nữa.
- Downstream tiêu thụ frame thì release, hoặc forward theo hợp đồng.
- Không gọi **in.release()** trong decode; cumulation do ByteToMessageDecoder quản lý.

## 6. Xây dựng helper tạo frame để test

Helper dưới đây tạo frame đúng định dạng mẫu. Nó dùng ByteBuf mới, ghi header, payload và XOR checksum. Trong test, mỗi buffer trả về sẽ được **writeInbound** bàn giao cho EmbeddedChannel hoặc release nếu chưa bàn giao.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

static ByteBuf encodeFrame(byte[] payload) {
    if (payload.length > ProtocolFrameDecoder.MAX_PAYLOAD) {
        throw new IllegalArgumentException("Payload quá lớn");
    }

    int checksum = 0;
    for (byte value : payload) {
        checksum ^= value & 0xff;
    }

    ByteBuf frame = Unpooled.buffer(
        ProtocolFrameDecoder.HEADER_BYTES
            + payload.length + ProtocolFrameDecoder.TRAILER_BYTES);

    frame.writeShort(ProtocolFrameDecoder.MAGIC);
    frame.writeByte(ProtocolFrameDecoder.VERSION);
    frame.writeShort(payload.length);
    frame.writeBytes(payload);
    frame.writeByte(checksum);
    return frame;
}
~~~

Đây là helper dành cho test/demo; encoder production nên có contract riêng về việc **caller hay pipeline sở hữu output ByteBuf**, và cần giới hạn tổng lượng output được tạo đồng thời.

## 7. Kiểm thử fragmentation: chia header và payload qua nhiều lần read

**EmbeddedChannel.writeInbound(...)** đẩy dữ liệu vào pipeline như dữ liệu inbound. Nếu decoder chưa phát frame, hàng đợi inbound không có message và lời gọi thường trả về **false**. Khi fragment cuối làm frame hoàn chỉnh, decoder phát ByteBuf ra inbound queue.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolFragmentationTest {
    @Test
    void headerAndPayloadCanArriveInThreeFragments() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf encoded = encodeFrame(
            "HELLO".getBytes(StandardCharsets.UTF_8));
        byte[] bytes = new byte[encoded.readableBytes()];
        encoded.getBytes(encoded.readerIndex(), bytes);
        encoded.release();

        try {
            // Fragment 1: mới có 2 byte magic.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 0, 2))));

            // Fragment 2: header đã đủ nhưng payload/checksum chưa đủ.
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 2, 7))));

            // Fragment 3: phần payload còn lại + checksum.
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(Arrays.copyOfRange(bytes, 7, bytes.length))));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("HELLO",
                    payload.toString(StandardCharsets.UTF_8));
            } finally {
                payload.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test chia frame ở các ranh giới có chủ đích: giữa magic, sau header và trong payload. Nếu decoder đọc header trước khi đủ, hoặc dịch readerIndex trước khi đủ payload, test này có thể làm lộ lỗi.

**Lưu ý:** Mỗi buffer đưa vào **writeInbound** đã được bàn giao cho pipeline; không release lại các fragment đó ở test. ByteBuf output lấy ra bằng **readInbound()** trở thành trách nhiệm của test và phải release sau assertion.

## 8. Kiểm thử coalescing: nhiều frame trong cùng một ByteBuf

Decoder không được dừng sau khi phát frame đầu tiên nếu cumulation vẫn còn một frame khác hoàn chỉnh. ByteToMessageDecoder tiếp tục gọi decode cho tới khi hết frame có thể xử lý hoặc decoder không còn tiến triển.

~~~java
class ProtocolCoalescingTest {
    @Test
    void twoFramesInOneInboundBufferProduceTwoMessages() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());

        ByteBuf first = encodeFrame(
            "ONE".getBytes(StandardCharsets.UTF_8));
        ByteBuf second = encodeFrame(
            "TWO".getBytes(StandardCharsets.UTF_8));
        ByteBuf combined = Unpooled.buffer(
            first.readableBytes() + second.readableBytes());

        try {
            combined.writeBytes(first);
            combined.writeBytes(second);

            first.release();
            second.release();

            assertTrue(channel.writeInbound(combined));

            ByteBuf decodedOne = channel.readInbound();
            ByteBuf decodedTwo = channel.readInbound();
            assertNotNull(decodedOne);
            assertNotNull(decodedTwo);
            try {
                assertEquals("ONE",
                    decodedOne.toString(StandardCharsets.UTF_8));
                assertEquals("TWO",
                    decodedTwo.toString(StandardCharsets.UTF_8));
            } finally {
                decodedOne.release();
                decodedTwo.release();
            }
            assertNull(channel.readInbound());
        } finally {
            // Nếu buffer chưa được bàn giao do test fail trước writeInbound.
            // Sau writeInbound thành công, pipeline sở hữu combined.
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Trong test này **first** và **second** được đọc vào buffer combined; sau khi copy byte xong, hai buffer gốc được release. **combined** được bàn giao cho channel ở lệnh writeInbound. Để test chịu được cả lỗi assertion trước thời điểm bàn giao, có thể quản lý một cờ **transferred** và chỉ release combined tại finally khi cờ còn false; cách đó tránh leak nếu một assertion xảy ra trước writeInbound.

## 9. Kiểm thử boundary, malformed header và checksum

Một decoder không chỉ cần hoạt động với dữ liệu hợp lệ. Nó phải từ chối các trường sai **trước khi** cấp phát hoặc giữ một lượng payload lớn. Với protocol mẫu:

- Payload dài đúng **4.096 byte** phải được chấp nhận.
- Payload dài **4.097 byte** phải bị từ chối ngay khi header đã đủ, không cần đợi payload.
- Magic khác **0xCAFE** phải bị từ chối.
- Version không hỗ trợ phải bị từ chối.
- Checksum không khớp phải release retained payload trước khi báo lỗi.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.Arrays;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolInvalidDataTest {

    private static void assertRejected(ByteBuf malformed) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformed));
        } finally {
            // Decoder/channel dọn cumulation sau lỗi.
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void acceptsPayloadAtExactMaximum() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        byte[] payload = new byte[ProtocolFrameDecoder.MAX_PAYLOAD];
        Arrays.fill(payload, (byte) 'A');

        try {
            assertTrue(channel.writeInbound(encodeFrame(payload)));
            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals(ProtocolFrameDecoder.MAX_PAYLOAD,
                    decoded.readableBytes());
            } finally {
                decoded.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsPayloadOneByteAboveMaximumFromHeaderAlone() {
        ByteBuf header = Unpooled.buffer(ProtocolFrameDecoder.HEADER_BYTES);
        header.writeShort(ProtocolFrameDecoder.MAGIC);
        header.writeByte(ProtocolFrameDecoder.VERSION);
        header.writeShort(ProtocolFrameDecoder.MAX_PAYLOAD + 1);

        // Không gửi payload: decoder đã đủ thông tin để từ chối.
        assertRejected(header);
    }

    @Test
    void rejectsWrongMagic() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        malformed.setShort(malformed.readerIndex(), 0x1234);
        assertRejected(malformed);
    }

    @Test
    void rejectsUnsupportedVersion() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        malformed.setByte(malformed.readerIndex() + 2, 99);
        assertRejected(malformed);
    }

    @Test
    void rejectsChecksumMismatch() {
        ByteBuf malformed = encodeFrame(
            "DATA".getBytes(StandardCharsets.UTF_8));
        int checksumIndex = malformed.writerIndex() - 1;
        malformed.setByte(checksumIndex,
            malformed.getUnsignedByte(checksumIndex) ^ 0xff);
        assertRejected(malformed);
    }
}
~~~

Các test trên giả định helper **encodeFrame(...)** từ mục 6 nằm trong cùng test fixture hoặc được đưa vào một lớp test utility. Trong codebase thật, nên gom helper vào một class package-private để không lặp logic encode giữa test.

**Vì sao oversize test chỉ gửi header?** Decoder biết length vượt giới hạn ngay sau khi nhận đủ header. Nếu nó vẫn đợi 4.097 byte payload mới từ chối, attacker có thể giữ nhiều kết nối và buộc server tích lũy dữ liệu không cần thiết.

## 10. Kiểm thử frame bị cắt khi Channel đóng

Fragment chưa đủ frame không phải lúc nào cũng sai ngay: có thể phần còn lại đang trên đường tới. Nó trở thành **truncated frame** khi Channel đóng mà protocol yêu cầu frame phải hoàn chỉnh.

Decoder mẫu override **decodeLast** để phát hiện byte còn lại mà không tạo thành frame hợp lệ:

~~~java
@Test
void closingChannelWithIncompleteFrameIsReported() {
    // Imports cần có: EmbeddedChannel, DecoderException, Test,
    // ByteBuf, Unpooled, StandardCharsets và Arrays.
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf complete = encodeFrame(
        "HELLO".getBytes(StandardCharsets.UTF_8));
    byte[] bytes = new byte[complete.readableBytes()];
    complete.getBytes(complete.readerIndex(), bytes);
    complete.release();

    // Gửi header + một phần payload nhưng bỏ checksum và byte cuối.
    int partialLength = bytes.length - 2;
    assertFalse(channel.writeInbound(
        Unpooled.wrappedBuffer(Arrays.copyOfRange(
            bytes, 0, partialLength))));

    try {
        assertThrows(DecoderException.class, channel::finish);
    } finally {
        // finish đã đóng Channel; release mọi inbound/outbound còn lại.
        channel.finishAndReleaseAll();
    }
}
~~~

Tùy cách EmbeddedChannel/exception propagation của phiên bản Netty đang dùng, exception có thể được lưu và ném ra khi thao tác test kiểm tra trạng thái Channel. Nếu test harness bắt exception ở một **exception handler** riêng, hãy assert handler ghi nhận **CorruptedFrameException** thay vì yêu cầu exception thoát trực tiếp khỏi close.

### Một chính sách khác: bỏ qua phần cuối không đầy đủ

Không phải protocol nào cũng cần báo lỗi ứng dụng khi socket đóng giữa frame; một số hệ thống coi đó là disconnect bình thường và bỏ phần frame chưa hoàn chỉnh. Nhưng lựa chọn này phải có chủ đích:
- Không phát phần frame dở dang như một message hợp lệ.
- Cumulation vẫn phải được giải phóng.
- Ghi metric về truncated input nếu đó là tín hiệu abuse hoặc lỗi client.
- Không giữ state của Channel sau khi đóng.

Nếu cần strict protocol, từ chối frame dở dang là phù hợp. Nếu disconnect thường xuyên là bình thường, có thể chọn policy khác nhưng vẫn cleanup đầy đủ.

## 11. Kiểm thử nhiều frame và fragment ở ranh giới liên tiếp

Ngoài test “hai frame trong một lần read”, cần kiểm tra trường hợp **một frame đầy đủ + một frame dở dang**. Decoder phải phát frame đầu, giữ phần đầu frame thứ hai, rồi hoàn tất nó khi bytes tiếp theo tới.

~~~java
@Test
void emitsCompleteFrameAndKeepsNextPartialFrame() {
    // Imports cần có: ByteBuf, Unpooled, EmbeddedChannel, Test,
    // StandardCharsets và Arrays.
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    ByteBuf first = encodeFrame(
        "ONE".getBytes(StandardCharsets.UTF_8));
    ByteBuf secondEncoded = encodeFrame(
        "SECOND".getBytes(StandardCharsets.UTF_8));
    byte[] secondBytes = new byte[secondEncoded.readableBytes()];
    secondEncoded.getBytes(secondEncoded.readerIndex(), secondBytes);
    secondEncoded.release();
    ByteBuf combined = Unpooled.buffer(first.readableBytes() + 7);

    try {
        combined.writeBytes(first);
        combined.writeBytes(secondBytes, 0, 7); // Header + 2 byte payload.

        first.release();

        assertTrue(channel.writeInbound(combined));

        ByteBuf decodedFirst = channel.readInbound();
        assertNotNull(decodedFirst);
        try {
            assertEquals("ONE",
                decodedFirst.toString(StandardCharsets.UTF_8));
        } finally {
            decodedFirst.release();
        }

        assertNull(channel.readInbound());

        // Phần còn lại của frame thứ hai đến sau.
        ByteBuf rest = Unpooled.wrappedBuffer(
            Arrays.copyOfRange(secondBytes, 7, secondBytes.length));
        assertTrue(channel.writeInbound(rest));

        ByteBuf decodedSecond = channel.readInbound();
        assertNotNull(decodedSecond);
        try {
            assertEquals("SECOND",
                decodedSecond.toString(StandardCharsets.UTF_8));
        } finally {
            decodedSecond.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đoạn test giữ bản **byte[]** đã encode của frame thứ hai để chia đúng ranh giới. Lần đọc đầu chứa một frame đầy đủ và bảy byte đầu của frame tiếp theo; decoder phát frame thứ nhất nhưng giữ phần thứ hai. Lần đọc sau cung cấp phần còn lại và decoder phát đúng message thứ hai.

## 12. Kiểm thử decoder chuẩn LengthFieldBasedFrameDecoder

Decoder tự viết ở trên giúp kiểm soát protocol mẫu, nhưng khi giao thức chỉ có length prefix, nên ưu tiên **LengthFieldBasedFrameDecoder**. Test dưới đây xác minh ba hành vi quan trọng:

- Header và payload có thể bị chia qua nhiều lần inbound.
- Một lần inbound có thể chứa nhiều frame.
- Length nhỏ hơn header hoặc vượt max bị từ chối.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.DecoderException;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class LengthFieldDecoderTest {
    private static EmbeddedChannel newChannel() {
        // length field chứa tổng frame, gồm chính 4 byte length.
        return new EmbeddedChannel(
            new LengthFieldBasedFrameDecoder(
                64, 0, 4, -4, 4, true));
    }

    private static ByteBuf frame(String payload) {
        byte[] bytes = payload.getBytes(StandardCharsets.UTF_8);
        ByteBuf result = Unpooled.buffer(4 + bytes.length);
        result.writeInt(4 + bytes.length);
        result.writeBytes(bytes);
        return result;
    }

    @Test
    void acceptsFragmentedLengthAndPayload() {
        EmbeddedChannel channel = newChannel();
        try {
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0})));
            assertFalse(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 8, 'A'})));
            assertTrue(channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'B', 'C', 'D'})));

            ByteBuf payload = channel.readInbound();
            assertNotNull(payload);
            try {
                assertEquals("ABCD",
                    payload.toString(StandardCharsets.UTF_8));
            } finally {
                payload.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decodesSeveralFramesFromOneRead() {
        EmbeddedChannel channel = newChannel();
        ByteBuf one = frame("A");
        ByteBuf two = frame("BC");
        ByteBuf all = Unpooled.buffer(one.readableBytes() + two.readableBytes());

        try {
            all.writeBytes(one);
            all.writeBytes(two);
            one.release();
            two.release();

            assertTrue(channel.writeInbound(all));
            ByteBuf first = channel.readInbound();
            ByteBuf second = channel.readInbound();
            assertNotNull(first);
            assertNotNull(second);
            try {
                assertEquals("A",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("BC",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                first.release();
                second.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsLengthSmallerThanLengthFieldEnd() {
        EmbeddedChannel channel = newChannel();
        ByteBuf malformed = Unpooled.buffer(4).writeInt(3);
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(malformed));
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsFrameAboveMaximum() {
        EmbeddedChannel channel = newChannel();
        ByteBuf headerOnly = Unpooled.buffer(4).writeInt(65);
        try {
            assertThrows(DecoderException.class,
                () -> channel.writeInbound(headerOnly));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Trong cấu hình này:
- **maxFrameLength = 64** tính cả 4 byte length.
- **lengthFieldOffset = 0**, **lengthFieldLength = 4**.
- Trường length đã gồm header nên **lengthAdjustment = -4**.
- **initialBytesToStrip = 4** bỏ header trước khi phát payload.
- **failFast = true** yêu cầu decoder báo oversize ngay khi phát hiện length vượt giới hạn.

Nếu protocol ghi length chỉ là **payload bytes**, cấu hình thường sẽ dùng **maxFrameLength = maxPayload + 4**, **lengthAdjustment = 0** và vẫn strip 4 byte header. Luôn xác minh định nghĩa trường length của protocol trước khi chọn tham số.

### failFast của LengthFieldBasedFrameDecoder

Khi frame khai báo vượt **maxFrameLength**:
- **failFast = true**: báo TooLongFrameException sớm khi phát hiện frame vượt giới hạn.
- **failFast = false**: decoder có thể bỏ qua phần còn lại của frame quá dài rồi mới báo lỗi khi đã discard xong.

Chế độ discard có thể hữu ích khi protocol cho phép tiếp tục đọc frame tiếp theo sau một frame quá dài. Nhưng với dữ liệu không tin cậy, cần cân nhắc client có thể khai báo frame rất lớn rồi gửi nhỏ giọt để giữ Channel ở trạng thái discard. Timeout, rate limit và chính sách đóng kết nối vẫn cần thiết.

## 13. Kiểm thử mọi điểm chia của một frame

Một cách kiểm thử deterministic rất hiệu quả là chạy **mỗi điểm chia có thể có** của cùng một frame. Nếu frame có 30 byte, test sẽ thử 29 cách chia thành hai fragment:

~~~java
@Test
void everyTwoFragmentSplitProducesTheSamePayload() {
    // Cần import ByteBufUtil và Arrays.
    byte[] payload = "fragment-boundaries".getBytes(StandardCharsets.UTF_8);
    ByteBuf encoded = encodeFrame(payload);
    byte[] wire = new byte[encoded.readableBytes()];
    encoded.getBytes(encoded.readerIndex(), wire);
    encoded.release();

    for (int split = 1; split < wire.length; split++) {
        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            boolean firstProduced = channel.writeInbound(
                Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(wire, 0, split)));
            assertFalse(firstProduced, "split=" + split);

            boolean secondProduced = channel.writeInbound(
                Unpooled.wrappedBuffer(
                    Arrays.copyOfRange(wire, split, wire.length)));
            assertTrue(secondProduced, "split=" + split);

            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertArrayEquals(payload,
                    ByteBufUtil.getBytes(decoded));
            } finally {
                decoded.release();
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Đoạn test cần import **io.netty.buffer.ByteBufUtil** và **java.util.Arrays**. Nó kiểm tra mọi ranh giới chia thành đúng hai mảnh, bao gồm cắt ngay giữa từng field. Bổ sung thêm test chia thành 3–5 fragment hoặc mỗi lần một byte để kiểm tra decoder với lịch nhận dữ liệu phức tạp hơn.

**Không nên tạo một assertion cho từng lần channelRead callback**. Một lần writeInbound có thể không tạo output, hoặc tạo nhiều output. Điều cần assert là **message cuối cùng**, thứ tự và dữ liệu được phát ra.

## 14. Kiểm thử LineBasedFrameDecoder và delimiter bị phân mảnh

Giao thức dòng vẫn cần framing test. Dấu xuống dòng có thể nằm ở fragment khác với phần text; một dòng không có delimiter có thể vượt max length.

~~~java
@Test
void lineDelimiterCanBeSplitAcrossReads() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(16, true, true),
        new StringDecoder(StandardCharsets.UTF_8)
    );

    try {
        assertFalse(channel.writeInbound(
            Unpooled.copiedBuffer("HELLO\r", StandardCharsets.UTF_8)));
        assertTrue(channel.writeInbound(
            Unpooled.copiedBuffer("\n", StandardCharsets.UTF_8)));

        String line = channel.readInbound();
        assertEquals("HELLO", line);
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Với **LineBasedFrameDecoder(16, true, true)**:
- Giới hạn frame là 16 byte theo cách decoder đo frame.
- **stripDelimiter = true** loại CR/LF khỏi message phát ra.
- **failFast = true** báo lỗi khi dòng vượt giới hạn thay vì chờ tới delimiter.

Với UTF-8, giới hạn byte và số ký tự Unicode không giống nhau. Một ký tự có thể chiếm nhiều byte; giới hạn frame phải được hiểu theo **wire bytes** để bảo vệ memory và framing.

Test dòng quá dài:

~~~java
@Test
void rejectsLineLongerThanConfiguredMaximum() {
    EmbeddedChannel channel = new EmbeddedChannel(
        new LineBasedFrameDecoder(4, true, true));

    try {
        assertThrows(DecoderException.class, () ->
            channel.writeInbound(
                Unpooled.copiedBuffer("ABCDE", StandardCharsets.US_ASCII)));
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Khi decoder đã phát hiện một frame quá dài và chuyển sang trạng thái discard, test tiếp theo cần xác minh chính sách của ứng dụng: đóng Channel hay chờ delimiter rồi tiếp tục. Đừng giả định decoder tự quyết định chính sách session của bạn.

## 15. Kiểm tra encoder và round-trip protocol

Decoder test không chứng minh encoder tạo đúng wire format. Nên test cả hai hướng:
- **Encoder** tạo header/length/checksum đúng.
- **Decoder** đọc lại được output encoder.
- Encoder không mutate input ngoài contract.
- Output ByteBuf được release đúng ownership.
- Nhiều message encode nối tiếp tạo một luồng byte hợp lệ.

Với protocol mẫu, helper **encodeFrame(...)** ở mục 6 đóng vai trò encoder đơn giản. Test round-trip có thể tạo frame bằng helper, đưa qua decoder và so sánh payload gốc:

~~~java
@Test
void encodedFrameCanBeDecodedBackToOriginalPayload() {
    // Cần import ByteBufUtil.
    byte[] original = "round-trip".getBytes(StandardCharsets.UTF_8);
    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());

    try {
        assertTrue(channel.writeInbound(encodeFrame(original)));
        ByteBuf decoded = channel.readInbound();
        assertNotNull(decoded);
        try {
            assertArrayEquals(original, ByteBufUtil.getBytes(decoded));
        } finally {
            decoded.release();
        }
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Đây là round-trip **helper encoder + decoder**. Khi ứng dụng có class **MessageToByteEncoder** hoặc **MessageToMessageEncoder** thật, hãy cài chính encoder đó vào **EmbeddedChannel** để test wire bytes thực tế, thay vì chỉ test helper mô phỏng.

### Test outbound encoder

Với **EmbeddedChannel(new MyEncoder())**, có thể gọi **writeOutbound(message)** rồi đọc **readOutbound()**. Nếu encoder phát ByteBuf, test phải release ByteBuf đã lấy ra. Nếu encoder không nhận kiểu message, kiểm tra exception hoặc message được forward theo contract mong đợi.

**Không kiểm tra duy nhất rằng writeOutbound trả true.** Hãy xác minh byte-by-byte: magic, version, length, payload, checksum, thứ tự frame và không có byte thừa.

## 16. Khi dữ liệu sai: đóng kết nối, discard hay resynchronize?

Sau khi phát hiện malformed frame, ứng dụng cần chọn một chính sách nhất quán:

| Lỗi | Chính sách thường dùng | Lý do |
| --- | --- | --- |
| Magic sai ở đầu stream | Đóng Channel | Không biết vị trí frame tiếp theo đáng tin cậy |
| Version không hỗ trợ | Trả lỗi protocol nếu framing đủ tin cậy, rồi đóng hoặc chuyển version negotiation | Tránh parse bằng schema không tương thích |
| Length âm/nhỏ hơn header | Đóng Channel | Không có frame length hợp lệ |
| Length vượt max | Fail-fast và đóng, hoặc discard có giới hạn rõ | Bảo vệ memory/CPU |
| Checksum sai | Thường đóng hoặc từ chối frame theo protocol | Payload không đáng tin cậy |
| Payload parse sai nhưng frame length vẫn tin cậy | Có thể từ chối message và tiếp tục frame kế tiếp | Ranh giới frame kế tiếp vẫn xác định được |
| Frame bị cắt khi EOF | Ghi nhận truncated input và kết thúc session | Không có byte còn lại để hoàn thành |
| Dữ liệu không hợp lệ ở giữa stream | Chỉ resynchronize nếu protocol có marker/escaping và thuật toán scan an toàn | Quét magic ngây thơ có thể đồng bộ nhầm payload |

### Vì sao không nên tìm magic tiếp theo một cách tùy tiện?

Nếu payload hợp lệ có thể chứa byte **0xCAFE**, decoder tìm chuỗi magic trong dữ liệu còn lại có thể nhầm payload thành frame mới. Resynchronization chỉ an toàn khi protocol định nghĩa marker, escaping, checksum/length và quy tắc xác nhận candidate đủ mạnh. Với nhiều giao thức TCP, lựa chọn dễ kiểm soát nhất khi header bị hỏng là **đóng Channel**.

### exceptionCaught cần chính sách rõ

~~~java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    if (cause instanceof CorruptedFrameException
            || cause instanceof TooLongFrameException) {
        // Dữ liệu protocol không hợp lệ: kết thúc session.
        ctx.close();
        return;
    }

    // Lỗi khác cần được ghi nhận/phân loại theo policy ứng dụng.
    ctx.close();
}
~~~

Đây là ví dụ handler; **TooLongFrameException** và **CorruptedFrameException** đều là các loại **DecoderException**. Chúng là những loại lỗi khác nhau nên có thể phân loại riêng trước khi áp dụng policy chung. Tránh log toàn bộ payload thô của dữ liệu không tin cậy; log loại lỗi, độ dài, Channel ID và correlation metadata an toàn.

## 17. Kiểm thử phân mảnh ngẫu nhiên và dữ liệu fuzz

Test mọi điểm chia thành hai mảnh rất hữu ích, nhưng một decoder còn có thể gặp hàng trăm kiểu phân mảnh. Có thể tạo một test deterministic với seed cố định để chia cùng frame thành các chunk có độ dài khác nhau:

~~~java
@Test
void randomChunkBoundariesStillDecodeTheSameFrame() {
    byte[] payload = new byte[512];
    new Random(12345L).nextBytes(payload);

    ByteBuf encoded = encodeFrame(payload);
    byte[] wire = new byte[encoded.readableBytes()];
    encoded.getBytes(encoded.readerIndex(), wire);
    encoded.release();

    EmbeddedChannel channel =
        new EmbeddedChannel(new ProtocolFrameDecoder());
    Random random = new Random(9876L);
    int offset = 0;

    try {
        while (offset < wire.length) {
            int chunkLength = Math.min(
                1 + random.nextInt(11), wire.length - offset);
            byte[] chunk = Arrays.copyOfRange(
                wire, offset, offset + chunkLength);

            channel.writeInbound(Unpooled.wrappedBuffer(chunk));
            offset += chunkLength;
        }

        ByteBuf decoded = channel.readInbound();
        assertNotNull(decoded);
        try {
            assertArrayEquals(payload, ByteBufUtil.getBytes(decoded));
        } finally {
            decoded.release();
        }
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Cần import **java.util.Random**, **java.util.Arrays**, **io.netty.buffer.ByteBufUtil** và các kiểu EmbeddedChannel/JUnit đã dùng. Seed cố định giúp lỗi có thể tái hiện khi test thất bại. Có thể mở rộng bằng nhiều seed trong property-based testing, nhưng khi một seed fail phải in lại seed và chunk boundaries để tái hiện chính xác.

### Fuzz malformed input

Fuzz test không nên yêu cầu mọi dữ liệu ngẫu nhiên đều trả cùng một exception cụ thể. Mục tiêu chính là bảo đảm decoder:

- Không ném lỗi ngoài dự kiến như **IndexOutOfBoundsException** do đọc vượt buffer.
- Không treo vòng lặp decode khi không tiến triển.
- Không phát message có kích thước vượt giới hạn.
- Không làm leak các retained frame đã phát hoặc frame bị từ chối.
- Có hành vi kết thúc xác định khi Channel đóng với dữ liệu dở dang.

~~~java
@Test
void randomWireBytesNeverProduceOversizedMessages() {
    Random random = new Random(42L);

    for (int run = 0; run < 500; run++) {
        byte[] bytes = new byte[random.nextInt(128)];
        random.nextBytes(bytes);

        EmbeddedChannel channel =
            new EmbeddedChannel(new ProtocolFrameDecoder());
        try {
            try {
                channel.writeInbound(Unpooled.wrappedBuffer(bytes));
            } catch (DecoderException malformed) {
                // Dữ liệu ngẫu nhiên thường không có magic/header hợp lệ.
            }

            Object message;
            while ((message = channel.readInbound()) != null) {
                ByteBuf frame = (ByteBuf) message;
                try {
                    assertTrue(frame.readableBytes()
                        <= ProtocolFrameDecoder.MAX_PAYLOAD);
                } finally {
                    frame.release();
                }
            }
        } finally {
            try {
                channel.finishAndReleaseAll();
            } catch (DecoderException truncated) {
                // Frame dở dang ở EOF là malformed theo policy của decoder.
            }
        }
    }
}
~~~

Đây là fuzz smoke test cơ bản, chưa phải fuzz harness hoàn chỉnh. Khi mở rộng, cần phân biệt exception protocol được dự đoán với lỗi lập trình; **không bắt Throwable rồi bỏ qua tất cả**, vì như vậy sẽ che bug trong decoder. Nên thêm corpus các header hợp lệ, length ở boundary, checksum sai và frame lồng/ghép theo protocol.

## 18. Mỗi Channel cần decoder state riêng

**ByteToMessageDecoder không được đánh dấu @Sharable** và không nên dùng chung một instance cho nhiều Channel. Nó quản lý cumulation và state đọc của từng luồng byte; nếu hai Channel dùng chung một decoder instance, dữ liệu của hai client có thể bị trộn hoặc state nội bộ bị tranh chấp.

~~~java
// ĐÚNG: tạo decoder mới cho mỗi Channel.
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline()
            .addLast("frame", new ProtocolFrameDecoder());
    }
});
~~~

Không làm như sau:

~~~java
// SAI: dùng chung một ByteToMessageDecoder cho nhiều Channel.
ProtocolFrameDecoder shared = new ProtocolFrameDecoder();

bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel channel) {
        channel.pipeline().addLast("frame", shared);
    }
});
~~~

**ChannelInitializer** được Netty thiết kế để khởi tạo pipeline cho từng Channel; hãy tạo instance decoder có state trong **initChannel**. Một handler chỉ có thể chia sẻ nếu được thiết kế đúng contract **@Sharable**, không giữ state riêng per-Channel và an toàn đa luồng. Không tự gắn @Sharable lên decoder có cumulation.

## 19. Kiểm thử ở cấp socket thật và tải thực tế

**EmbeddedChannel** cho phép quyết định chính xác fragment boundaries, điều này rất hữu ích cho unit test. Nhưng nó không kiểm tra đầy đủ:
- NIO/epoll/kqueue transport và cách EventLoop dispatch read.
- Socket receive buffer, kernel coalescing, packet retransmission.
- TLS handshake, encrypted records và lỗi chứng chỉ.
- Client đọc chậm, write buffer watermarks và áp lực outbound.
- Shutdown khi đang có I/O hoặc native ByteBuf allocation.

Integration test nên mở server/client TCP thật và gửi:
1. Header và payload bằng nhiều lần write/flush riêng.
2. Nhiều frame liên tiếp trước khi đọc phản hồi.
3. Header hợp lệ nhưng body không bao giờ đủ.
4. Frame quá lớn và magic/version sai.
5. Kết nối bị đóng giữa header hoặc giữa payload.
6. Nhiều client cùng gửi burst, trong khi server xử lý chậm.

**Không thể ép OS phải tạo đúng một callback channelRead cho mỗi lần write/flush.** TCP stack có thể gom các lần gửi hoặc chia nhỏ tùy tình trạng mạng. Vì vậy, kiểm tra chính xác từng split dùng EmbeddedChannel; integration test xác nhận giao thức vẫn đúng qua socket thật, không assert số lần callback phải bằng số lần write.

### Kiểm thử client đọc chậm

Tạo client không đọc response hoặc giới hạn tốc độ đọc. Server cần chứng minh:
- **Channel.isWritable()** chuyển trạng thái theo watermarks khi outbound buffer tăng.
- Ứng dụng dừng hoặc giảm nguồn sinh response.
- Queue riêng có giới hạn; không giữ vô hạn các ByteBuf outbound.
- Write Future được quan sát và timeout/close giải phóng pending state.
- Khi client đọc trở lại hoặc kết nối đóng, tài nguyên được thu hồi theo ownership.

## 20. Charset, compression và payload validation

Frame decoder chỉ khôi phục ranh giới message. Nó chưa chứng minh nội dung bên trong là hợp lệ.

### UTF-8 không hợp lệ

**StringDecoder(StandardCharsets.UTF_8)** tiện cho protocol text, nhưng decoder charset mặc định có thể thay thế một số chuỗi byte sai bằng ký tự replacement thay vì từ chối theo chính sách ứng dụng. Nếu protocol yêu cầu UTF-8 nghiêm ngặt, dùng **CharsetDecoder** với **CodingErrorAction.REPORT** và test các chuỗi:
- Byte continuation đứng riêng.
- Multi-byte sequence bị cắt ở cuối frame.
- Overlong/sequence không hợp lệ theo UTF-8.
- Ký tự hợp lệ bị chia qua các TCP read nhưng nằm đầy đủ trong cùng frame.

Ranh giới charset phải áp dụng **sau framing**: không decode từng mảnh TCP độc lập thành String, vì một ký tự UTF-8 nhiều byte có thể bị chia giữa hai lần read.

### Compression bomb

Nếu payload là dữ liệu nén, giới hạn **compressed frame length** không đủ. Decoder giải nén có thể tạo ra lượng dữ liệu lớn hơn nhiều lần. Hãy giới hạn:
- Số byte output sau giải nén.
- Tỷ lệ nở nếu protocol cần giới hạn.
- Thời gian/CPU cho một message.
- Số message giải nén đồng thời.
- Tổng bytes giữ trong worker/outbound queue.

### Validate trước khi tạo object graph lớn

Sau khi frame hoàn chỉnh:
1. Validate magic/version/length/checksum.
2. Validate field count, nesting depth và tổng kích thước string/binary.
3. Chỉ sau đó mới parse JSON/Protobuf/format phức tạp.
4. Không để một payload hợp lệ ở wire nhưng có object graph khổng lồ làm cạn heap.

## 21. Checklist review codec và framing

Trước khi đưa codec vào pipeline production, kiểm tra:

1. Định nghĩa frame có nêu rõ byte order, length bao gồm hay không bao gồm header, delimiter và checksum không?
2. Decoder có chờ đủ header trước khi đọc field không?
3. Nếu payload chưa đủ, decoder có giữ nguyên readerIndex và không phát frame dở dang không?
4. Nếu có nhiều frame trong một cumulation, decoder có phát hết theo đúng thứ tự không?
5. Frame đúng max length có được chấp nhận, frame vượt max bị từ chối ngay đúng thời điểm không?
6. Length âm, nhỏ hơn header, overflow và giá trị không hợp lệ có bị từ chối trước allocation không?
7. Channel đóng giữa frame có policy truncated rõ ràng không?
8. Decoder có xử lý magic/version/checksum/payload invalid và close/discard/resync theo spec không?
9. ByteBuf phát ra có ownership rõ ràng, retained buffer được release đúng, không double release không?
10. Mỗi Channel có instance decoder riêng, không chia sẻ ByteToMessageDecoder stateful không?
11. Có test fragmentation, coalescing, mọi điểm chia, exact boundary, malformed và random input không?
12. Có integration test socket thật, slow peer, TLS và shutdown giữa I/O không?
13. Có giới hạn memory/CPU cho compression, string parsing và object graph không?
14. Có log/metric đủ để điều tra lỗi nhưng không ghi payload nhạy cảm hoặc blocking EventLoop không?

## 22. Tài liệu tham khảo

- [Netty 4.1 — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html): cumulation, decode, decodeLast và vòng đời decoder.
- [Netty 4.1 — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html): cấu hình length field, max frame length, failFast và discard.
- [Netty 4.1 — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html): framing theo CR/LF và giới hạn dòng.
- [Netty 4.1 — DelimiterBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html): framing theo delimiter.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): test inbound/outbound pipeline trong bộ nhớ.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): ownership, retain/release và derived ByteBuf.
- [Netty 4.1 — CorruptedFrameException](https://netty.io/4.1/api/io/netty/handler/codec/CorruptedFrameException.html) và [TooLongFrameException](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html): phân loại lỗi framing.

Các ví dụ dựa trên API Netty **4.1.x**. Khi áp dụng, hãy kiểm tra đúng phiên bản dependency và hợp đồng protocol đang chạy. Các test minh họa tập trung vào framing và ownership; Content QA chuyên môn, kiểm thử tải và đánh giá bảo mật vẫn là những bước riêng.

**Ghi nhớ:** TCP là **byte stream**, không giữ ranh giới message của ứng dụng. Decoder phải giữ nguyên byte khi header/body chưa đủ, phát hết frame hoàn chỉnh theo đúng thứ tự, validate length trước allocation và xử lý rõ frame quá dài, malformed hoặc bị cắt. **EmbeddedChannel** cho phép kiểm soát chính xác fragment/coalescing và kiểm tra từng điểm chia; integration test socket thật xác minh hành vi end-to-end mà không giả định số lần write bằng số lần channelRead. Mỗi ByteBuf phát ra cần ownership rõ ràng: release khi consume, bàn giao khi forward, và release mọi retained buffer ở nhánh lỗi. Một codec chỉ đáng tin khi nó hoạt động với **mọi ranh giới byte hợp lệ**, từ chối dữ liệu sai có kiểm soát và không làm leak bộ nhớ dưới tải.
