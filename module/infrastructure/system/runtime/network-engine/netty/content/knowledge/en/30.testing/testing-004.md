# Kiểm thử từng byte, khung bị chia và nhiều khung ghép lại

Trong mô-đun **RUNTIME_NETWORK_ENGINE_NETTY**, server/client dùng Netty để đọc và ghi dữ liệu bất đồng bộ qua TCP/UDP, xử lý bằng `Channel`, `EventLoop`, pipeline handler và codec. Một lỗi framing có thể khiến server parse sai request, ghép hai message thành một, hoặc chờ vô hạn một frame chưa hoàn chỉnh. Vì TCP cung cấp **luồng byte**, ranh giới của một lần `channelRead` không phải ranh giới của message ứng dụng.

Bài học này tập trung vào cách kiểm thử codec và pipeline khi dữ liệu đến theo những cách khác nhau: **từng byte một**, **một frame bị chia thành nhiều mảnh**, **nhiều frame đến gộp trong một lần đọc**, và **một frame hoàn chỉnh đi kèm phần đầu của frame kế tiếp**. Công cụ chính là `EmbeddedChannel` cùng các `ByteBuf` có thể kiểm soát chính xác.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao TCP không bảo toàn ranh giới message và vì sao một lần `channelRead` có thể chứa ít hơn, bằng hoặc nhiều hơn một frame.
- Thiết kế framing dựa trên length field, delimiter hoặc cấu trúc protocol có độ dài cố định.
- Viết kiểm thử cho trường hợp header/body bị chia ở mọi vị trí, byte-by-byte, nhiều frame coalesced và phần dư chưa đủ frame.
- Dùng `EmbeddedChannel` để kiểm tra `ByteToMessageDecoder`, `LengthFieldBasedFrameDecoder` và handler mà không cần mở socket thật.
- Quản lý ownership và reference counting của `ByteBuf` trong test; phân biệt buffer đầu vào, buffer decoder phát ra và buffer còn nằm trong pipeline.
- Bổ sung kiểm thử malformed frame, quá giới hạn, EOF giữa frame, thứ tự, backpressure và integration test trên transport thực.

## 2. TCP là byte stream, không phải message stream

Giả sử ứng dụng gửi hai frame:

~~~text
Frame A: [length=3][cat]
Frame B: [length=4][bird]
Wire:    [length=3][cat][length=4][bird]
~~~

TCP đảm bảo thứ tự byte trong một kết nối tin cậy, nhưng không hứa mỗi lần ghi ở sender tương ứng một lần đọc ở receiver. Hệ điều hành, buffering, packetization và thời điểm scheduler có thể làm thay đổi cách byte được giao cho ứng dụng.

~~~mermaid
flowchart TD
    A[Sender ghi Frame A] --> W[Byte stream trên TCP]
    B[Sender ghi Frame B] --> W
    W --> X{Cách byte đến receiver}
    X --> Y[Read 1: nửa header]
    X --> Z[Read 1: A + B cùng lúc]
    X --> Q[Read 1: một byte]
    Y --> R[Decoder tích lũy đến đủ frame]
    Z --> S[Decoder tách hai frame]
    Q --> R
~~~

Các trường hợp cần hỗ trợ:

| Dữ liệu đến tại `channelRead` | Ví dụ | Decoder đúng phải làm gì? |
| --- | --- | --- |
| Chưa đủ header | 1 byte của length field 2 byte | Giữ lại, chưa phát frame |
| Đủ header nhưng thiếu body | Header báo 10 byte, mới có 4 byte body | Giữ lại, chờ thêm |
| Đúng một frame | Header + body đầy đủ | Phát đúng một message |
| Nhiều frame nối tiếp | Frame A + Frame B | Phát A và B riêng biệt theo đúng thứ tự |
| Frame hoàn chỉnh + đầu frame sau | A + một phần B | Phát A, giữ phần B còn thiếu |
| Frame bị chia ở mọi vị trí | Header và body thành nhiều chunk bất kỳ | Kết quả decode không phụ thuộc cách chia |
| Frame lỗi | Length âm/không hợp lệ/quá lớn theo protocol | Từ chối theo chính sách, không cấp phát vô hạn |

**Quy tắc:** codec phải cho cùng một chuỗi message đã decode với mọi cách phân đoạn hợp lệ của cùng một byte stream. Đây là tính chất quan trọng hơn việc kiểm thử một vài lần đọc “đẹp”.

UDP có ngữ nghĩa khác: mỗi datagram giữ ranh giới message ở tầng transport. IP fragmentation được xử lý bên dưới UDP; ứng dụng Netty nhận datagram, không nhận từng mảnh IP như các lần đọc TCP. Không áp dụng kiểm thử TCP byte-stream cho UDP một cách máy móc. Tuy nhiên, UDP vẫn cần kiểm thử datagram quá lớn, mất gói, trùng gói, sai thứ tự và payload không hợp lệ.

## 3. Ví dụ protocol length-prefixed

Ta dùng một protocol minh họa:

- Header dài 2 byte, số nguyên unsigned big-endian.
- Giá trị header là số byte của payload, không tính 2 byte header.
- Payload có thể chứa bất kỳ byte nào; không dùng delimiter để tìm điểm kết thúc.
- Frame tổng có kích thước tối đa 1.024 byte, do đó payload tối đa 1.022 byte.
- Mỗi frame hoàn chỉnh tương ứng một message ứng dụng.

Ví dụ:

~~~text
Payload "cat" = 63 61 74 (hex)
Length        = 00 03
Frame         = 00 03 63 61 74

Payload "bird" = 62 69 72 64 (hex)
Length         = 00 04
Frame          = 00 04 62 69 72 64
~~~

Với Netty, có thể dùng `LengthFieldBasedFrameDecoder`:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

static LengthFieldBasedFrameDecoder newFrameDecoder() {
    int maxFrameLength = 1024; // tính cả 2 byte length field
    int lengthFieldOffset = 0;
    int lengthFieldLength = 2;
    int lengthAdjustment = 0;
    int initialBytesToStrip = 2; // bỏ header, chỉ phát payload
    return new LengthFieldBasedFrameDecoder(
        maxFrameLength,
        lengthFieldOffset,
        lengthFieldLength,
        lengthAdjustment,
        initialBytesToStrip
    );
}
~~~

Ý nghĩa các tham số:

| Tham số | Giá trị | Giải thích |
| --- | ---: | --- |
| `maxFrameLength` | 1.024 | Tổng số byte tối đa của frame, gồm length field |
| `lengthFieldOffset` | 0 | Header bắt đầu ngay đầu frame |
| `lengthFieldLength` | 2 | Header chiếm 2 byte |
| `lengthAdjustment` | 0 | Giá trị length chỉ tính payload, không cần cộng/trừ thêm |
| `initialBytesToStrip` | 2 | Bỏ header khi phát frame cho handler sau |

Nếu protocol cần handler sau nhận cả header, đặt `initialBytesToStrip` bằng 0 và kiểm thử đúng định dạng đầu ra. Tham số phải phản ánh chính xác hợp đồng wire protocol; nhầm giữa “length gồm header” và “length chỉ gồm payload” là nguyên nhân phổ biến gây lệch frame.

## 4. Decoder tự viết: chỉ tiêu thụ khi đã đủ frame

Trong trường hợp framing tùy chỉnh, `ByteToMessageDecoder` cung cấp cumulation để tích lũy byte qua nhiều lần đọc. Một decoder đơn giản cho header 2 byte có thể viết như sau:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class TwoByteLengthDecoder extends ByteToMessageDecoder {
    private static final int MAX_PAYLOAD = 1022;

    @Override
    protected void decode(
            ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {
        if (in.readableBytes() < 2) {
            return; // Chưa đủ header
        }

        in.markReaderIndex();
        int length = in.readUnsignedShort();

        if (length > MAX_PAYLOAD) {
            throw new TooLongFrameException(
                "Payload vượt giới hạn: " + length);
        }

        if (in.readableBytes() < length) {
            in.resetReaderIndex(); // Chưa đủ body, giữ nguyên cả header
            return;
        }

        // Tạo slice có retain để message đầu ra có ownership độc lập.
        out.add(in.readRetainedSlice(length));
    }
}
~~~

Ba điểm cần kiểm soát:

1. Chưa đủ header: không tiêu thụ byte nào.
2. Đã đọc header nhưng chưa đủ body: reset reader index về trước header, chờ phần còn lại.
3. Đủ frame: phát đúng một payload; `readRetainedSlice` giữ reference count để message đầu ra còn hợp lệ sau khi decoder quản lý cumulation.

`ByteToMessageDecoder` sẽ gọi `decode` lặp lại khi có tiến triển, vì vậy một lần đọc có thể tạo nhiều output. Không đánh dấu handler này `@Sharable`: decoder có trạng thái cumulation riêng cho từng Channel. Trong thực tế, ưu tiên decoder built-in nếu nó đáp ứng protocol; decoder tự viết cần test kỹ length, overflow, reset index, zero-length và lifecycle.

## 5. Vì sao dùng EmbeddedChannel?

`EmbeddedChannel` cung cấp một pipeline Netty chạy trong bộ nhớ. Test có thể chủ động đẩy từng `ByteBuf` vào inbound, đọc message đã decode, đẩy message outbound và kiểm tra event mà không cần mở TCP socket.

| Công cụ | Dùng để |
| --- | --- |
| `EmbeddedChannel` | Chạy pipeline/handler trong test đồng bộ, có thể điều khiển input |
| `writeInbound(...)` | Đẩy dữ liệu vào đầu inbound pipeline |
| `readInbound()` | Lấy message được handler/decoder phát ra |
| `writeOutbound(...)` / `readOutbound()` | Kiểm tra đường ghi outbound |
| `runPendingTasks()` | Chạy các task đã được EmbeddedEventLoop xếp lịch |
| `runScheduledPendingTasks()` | Chạy các scheduled task đến hạn theo đồng hồ embedded |
| `finish()` | Báo kết thúc channel và xử lý event cuối |
| `finishAndReleaseAll()` | Kết thúc channel và giải phóng message còn nằm trong queue |

Test framing cơ bản:

~~~java
EmbeddedChannel channel =
    new EmbeddedChannel(newFrameDecoder());

channel.writeInbound(Unpooled.wrappedBuffer(bytes));
ByteBuf payload = channel.readInbound();

try {
    // Kiểm tra nội dung payload
} finally {
    ReferenceCountUtil.release(payload);
    channel.finishAndReleaseAll();
}
~~~

Đoạn trên chỉ minh họa API. Khi test thật, cần kiểm tra null/đúng số message, bảo đảm cleanup trong `finally`, và không release cùng một buffer hai lần. `EmbeddedChannel` không mô phỏng đầy đủ kernel socket, packet loss, TCP congestion, TLS handshake trên socket hoặc timing của mạng thực; nó phù hợp nhất cho logic pipeline và codec có đầu vào xác định.

## 6. Chuẩn bị helper tạo frame trong test

Dùng JUnit 5 và Netty 4.x tương thích với dự án. Helper dưới tạo frame theo protocol ở phần 3:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.charset.StandardCharsets;

static byte[] frame(String text) {
    byte[] payload = text.getBytes(StandardCharsets.UTF_8);
    if (payload.length > 1022) {
        throw new IllegalArgumentException("Payload quá lớn");
    }

    return ByteBuffer.allocate(2 + payload.length)
        .order(ByteOrder.BIG_ENDIAN)
        .putShort((short) payload.length)
        .put(payload)
        .array();
}

static byte[] concat(byte[]... parts) {
    int total = 0;
    for (byte[] part : parts) {
        total += part.length;
    }

    ByteBuffer combined = ByteBuffer.allocate(total);
    for (byte[] part : parts) {
        combined.put(part);
    }
    return combined.array();
}
~~~

Helper `frame` chỉ dành cho dữ liệu test hợp lệ. Khi kiểm thử frame lỗi, tạo byte array thủ công để có thể mô tả length sai, length vượt max, header bị cắt hoặc body không đủ. Không dùng helper tự kiểm tra giới hạn để tạo dữ liệu mà chính helper sẽ từ chối.

## 7. Kiểm thử một frame đến từng byte một

Đây là tình huống cực đoan nhưng rất hữu ích: gửi mỗi byte thành một `ByteBuf` riêng. Decoder không được phát payload cho đến khi byte cuối cùng của frame đến.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.util.ReferenceCountUtil;
import java.nio.charset.StandardCharsets;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameFragmentationTest {
    private static LengthFieldBasedFrameDecoder decoder() {
        return new LengthFieldBasedFrameDecoder(1024, 0, 2, 0, 2);
    }

    @Test
    void decodesOnlyAfterTheLastByteArrives() {
        EmbeddedChannel channel = new EmbeddedChannel(decoder());
        byte[] wire = frame("netty");

        try {
            for (int i = 0; i < wire.length; i++) {
                channel.writeInbound(
                    Unpooled.wrappedBuffer(new byte[] { wire[i] }));

                if (i < wire.length - 1) {
                    assertNull(channel.readInbound(),
                        "Không được phát frame khi còn thiếu byte");
                }
            }

            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded);
            try {
                assertEquals("netty",
                    decoded.toString(StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(decoded);
            }

            assertNull(channel.readInbound(),
                "Một frame chỉ được phát đúng một lần");
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này kiểm tra cùng lúc việc header 2 byte bị chia, body bị chia, decoder tích lũy nhiều mảnh và chỉ phát một output khi đủ dữ liệu. Để test không phụ thuộc vào cách chia cụ thể, tiếp tục thử mọi điểm tách trong một frame.

### 7.1. Thử mọi vị trí chia thành hai chunk

Với frame có N byte, có N−1 cách chia thành hai chunk không rỗng. Mỗi lần tạo một channel mới, gửi phần đầu rồi phần còn lại:

~~~java
@Test
void decodesForEveryTwoChunkSplit() {
    byte[] wire = frame("fragmented-payload");

    for (int split = 1; split < wire.length; split++) {
        EmbeddedChannel channel = new EmbeddedChannel(decoder());
        try {
            byte[] first = Arrays.copyOfRange(wire, 0, split);
            byte[] second = Arrays.copyOfRange(wire, split, wire.length);

            channel.writeInbound(Unpooled.wrappedBuffer(first));
            assertNull(channel.readInbound(),
                "Split " + split + " không được phát frame sớm");

            channel.writeInbound(Unpooled.wrappedBuffer(second));
            ByteBuf decoded = channel.readInbound();
            assertNotNull(decoded, "Split " + split + " phải tạo frame");

            try {
                assertEquals("fragmented-payload",
                    decoded.toString(StandardCharsets.UTF_8));
            } finally {
                ReferenceCountUtil.release(decoded);
            }
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Đoạn test dùng `Arrays.copyOfRange`, nên cần import `java.util.Arrays`. Vòng lặp chỉ thử cách chia hai mảnh; bài test byte-by-byte ở phần trước thử cách chia thành nhiều mảnh một byte. Có thể bổ sung random chunk sizes với seed cố định để tái lập lỗi, nhưng không nên thay thế các trường hợp biên xác định.

## 8. Kiểm thử nhiều frame ghép trong một lần đọc

TCP có thể giao một chunk chứa nhiều frame. Decoder phải phát từng frame theo đúng thứ tự, không gộp payload thành một message duy nhất.

~~~java
@Test
void decodesSeveralCoalescedFramesInOrder() {
    EmbeddedChannel channel = new EmbeddedChannel(decoder());

    try {
        byte[] wire = concat(frame("one"), frame("two"), frame("three"));
        channel.writeInbound(Unpooled.wrappedBuffer(wire));

        assertFrame(channel, "one");
        assertFrame(channel, "two");
        assertFrame(channel, "three");
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

private static void assertFrame(EmbeddedChannel channel, String expected) {
    ByteBuf actual = channel.readInbound();
    assertNotNull(actual, "Thiếu frame: " + expected);
    try {
        assertEquals(expected, actual.toString(StandardCharsets.UTF_8));
    } finally {
        ReferenceCountUtil.release(actual);
    }
}
~~~

Một lỗi decoder phổ biến là chỉ phát một frame rồi chờ lần `channelRead` tiếp theo. `ByteToMessageDecoder` có thể gọi decode nhiều lần trên dữ liệu còn lại trong cumulation; decoder phải tiếp tục xử lý đến khi không còn đủ dữ liệu cho frame kế tiếp.

Không dựa vào số lần `channelRead` để đếm số request. Hãy đếm số **message đã decode** ở tầng protocol/application.

## 9. Frame hoàn chỉnh đi kèm một frame chưa hoàn chỉnh

Trường hợp thực tế thường gặp: một lần đọc chứa Frame A, Frame B và một phần đầu của Frame C. Decoder phải phát A/B, giữ phần đầu C và chỉ phát C khi phần còn thiếu đến.

~~~java
@Test
void keepsTrailingPartialFrameForTheNextRead() {
    EmbeddedChannel channel = new EmbeddedChannel(decoder());

    try {
        byte[] third = frame("tail");
        byte[] partialThird = Arrays.copyOfRange(third, 0, 3);
        byte[] firstRead = concat(
            frame("alpha"),
            frame("beta"),
            partialThird
        );

        channel.writeInbound(Unpooled.wrappedBuffer(firstRead));
        assertFrame(channel, "alpha");
        assertFrame(channel, "beta");
        assertNull(channel.readInbound(),
            "Frame thứ ba chưa đủ body nên chưa được phát");

        byte[] remainder = Arrays.copyOfRange(third, 3, third.length);
        channel.writeInbound(Unpooled.wrappedBuffer(remainder));
        assertFrame(channel, "tail");
        assertNull(channel.readInbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Test này phát hiện lỗi decoder làm mất phần dư sau khi phát frame đầu, hoặc tiêu thụ header của frame tiếp theo khi body chưa đến đủ. Đây là một trong những kiểm thử có giá trị cao nhất cho stream decoder.

## 10. Kiểm thử malformed, giới hạn kích thước và EOF

Kiểm thử fragmentation chỉ có ý nghĩa khi decoder cũng được bảo vệ trước dữ liệu lỗi. Tối thiểu cần có các trường hợp:

| Input | Điều cần xác minh |
| --- | --- |
| Header length = 0 | Cho phép hay từ chối phải theo protocol; nếu cho phép, phát frame rỗng đúng một lần |
| Payload đúng giới hạn | Decode thành công |
| Payload lớn hơn giới hạn | Phát lỗi protocol/đóng channel theo chính sách; không giữ buffer vô hạn |
| Header bị cắt còn 1 byte rồi channel đóng | Không tạo message giả; ghi nhận truncated frame nếu protocol yêu cầu |
| Header đầy đủ, body còn thiếu rồi channel đóng | Không coi phần body dở dang là request hợp lệ |
| Byte length field tạo giá trị bất thường | Không overflow khi tính tổng frame length |
| Nhiều frame, frame giữa bị lỗi | Hành vi đóng/từ chối phải rõ; không âm thầm tiếp tục với stream lệch |
| Payload có byte `0x00`, delimiter hoặc ký tự UTF-8 nhiều byte | Length framing không bị nhầm ranh giới theo nội dung |

`LengthFieldBasedFrameDecoder` có giới hạn `maxFrameLength` và phát sinh lỗi khi frame vượt giới hạn. Hãy cấu hình handler bắt exception ở pipeline để ghi nhận reason, đóng kết nối hoặc trả lỗi theo protocol. Không log payload tùy ý của attacker.

**EOF giữa frame:** TCP close khi decoder còn cumulation chưa đủ frame là một tình huống riêng. Đừng giả định mọi decoder built-in tự động chuyển mọi partial frame thành lỗi ứng dụng theo đúng hợp đồng của bạn. Cần xác định protocol có cho phép bỏ frame dở dang hay phải ghi nhận `TRUNCATED_FRAME`; nếu cần phát hiện rõ, dùng decoder/handler theo dõi trạng thái và kiểm tra lúc `channelInactive`/`decodeLast`.

Ví dụ policy ở mức ứng dụng:

~~~text
onChannelInactive:
    if decoder.hasIncompleteFrame():
        record(TRUNCATED_FRAME)
        failPendingRequestOrCloseSession()
    releaseChannelScopedResources()
~~~

Đây là pseudocode; trạng thái incomplete cần được expose bởi decoder tùy chỉnh hoặc theo dõi ở lớp framing. Không đọc trực tiếp internal cumulation của `ByteToMessageDecoder` vì đó là chi tiết implementation.

## 11. Kiểm thử ownership và reference counting

Một test codec có thể pass nội dung nhưng vẫn leak `ByteBuf`. Trong Netty, ownership chuyển theo luồng pipeline:

- `writeInbound(buffer)` chuyển buffer vào pipeline; caller không nên tiếp tục dùng hoặc release tùy tiện sau khi đã chuyển ownership.
- Decoder có thể giữ dữ liệu trong cumulation để chờ byte tiếp theo.
- Khi decoder phát output dạng `ByteBuf`, test nhận output qua `readInbound()` và phải release nếu test đã lấy quyền sở hữu.
- Message còn nằm trong queue của EmbeddedChannel cần được giải phóng bằng `finishAndReleaseAll()`.
- Khi handler từ chối message trong `ChannelInboundHandlerAdapter`, handler chịu trách nhiệm release message nếu không chuyển tiếp.
- `SimpleChannelInboundHandler` có thể auto-release message sau callback; không release lần nữa trừ khi đã `retain` để giữ lại.

Mẫu cleanup:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(decoder());
try {
    channel.writeInbound(inputBuffer); // Ownership chuyển vào pipeline
    ByteBuf output = channel.readInbound();
    if (output != null) {
        try {
            assertExpected(output);
        } finally {
            ReferenceCountUtil.release(output);
        }
    }
} finally {
    channel.finishAndReleaseAll(); // Dọn message chưa đọc và channel
}
~~~

Có thể bật `ResourceLeakDetector` ở mức phù hợp trong test hoặc dùng cấu hình paranoid trong một test suite nhỏ. Paranoid detector tốn chi phí đáng kể, vì vậy không nên bật mặc định cho toàn bộ production. Leak detector là công cụ hỗ trợ; assertion ref count và ownership rõ ràng vẫn cần thiết.

## 12. Kiểm thử pipeline nhiều handler

Một decoder không hoạt động một mình. Sau framing có thể còn authentication, command decoder, business handler và outbound encoder. Hãy kiểm tra:

1. Byte stream bị chia được decode thành các message hoàn chỉnh.
2. Mỗi message đi qua các handler sau đúng một lần và đúng thứ tự.
3. Một lần đọc chứa ba frame tạo ba lần xử lý, không tạo một lần.
4. Handler không làm thay đổi reader index hoặc release buffer thuộc handler khác.
5. Exception từ decoder đi đến `exceptionCaught` và đóng/từ chối đúng theo protocol.
6. Outbound response được encode thành đúng wire bytes; có thể kiểm tra bằng `writeOutbound` và `readOutbound`.
7. EventLoop task hoặc scheduled task trong handler được chạy bằng `runPendingTasks`/`runScheduledPendingTasks` khi test có sử dụng lịch.

Ví dụ pipeline:

~~~java
EmbeddedChannel channel = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(1024, 0, 2, 0, 2),
    new CommandDecoder(),
    new BusinessTestHandler()
);
~~~

`CommandDecoder` và `BusinessTestHandler` là các lớp của ứng dụng. Trong test, dùng handler quan sát số message và nội dung nhận được. Nếu handler giữ state, tạo instance riêng cho mỗi channel hoặc kiểm soát rõ phạm vi sharable. Không đánh dấu decoder có cumulation là `@Sharable`.

## 13. Tính bất biến: cùng byte stream phải cho cùng kết quả

Một chiến lược kiểm thử mạnh hơn là tạo một wire stream chứa nhiều frame rồi chia stream thành nhiều cách khác nhau. Kết quả decode luôn phải giống danh sách payload gốc.

Ví dụ với ba frame:

~~~text
Wire = F1 || F2 || F3
Expected = [payload(F1), payload(F2), payload(F3)]

Partition A: [F1 || F2 || F3]
Partition B: [1 byte] [1 byte] ... [1 byte]
Partition C: [2 bytes] [7 bytes] [3 bytes] [rest]
Partition D: [F1 + nửa F2] [nửa còn lại F2 + F3]
~~~

Có thể viết test sinh chunk theo seed cố định:

~~~java
static List<byte[]> splitWithSeed(byte[] wire, Random random) {
    List<byte[]> chunks = new ArrayList<>();
    int offset = 0;

    while (offset < wire.length) {
        int size = 1 + random.nextInt(Math.min(8, wire.length - offset));
        chunks.add(Arrays.copyOfRange(wire, offset, offset + size));
        offset += size;
    }
    return chunks;
}
~~~

Chạy cùng seed khi test fail để tái tạo đúng chuỗi phân đoạn. Để kiểm tra tính bất biến, với mỗi partition: tạo EmbeddedChannel mới, gửi lần lượt các chunk, thu tất cả message, so sánh với expected và giải phóng từng output. Thêm các partition được xác định trước ở phần 7–9 để luôn bao phủ các boundary quan trọng; random test bổ sung chứ không thay thế chúng.

Nếu dùng property-based testing, có thể sinh danh sách payload, encode thành wire bytes, chọn partition ngẫu nhiên rồi khẳng định `decode(partition(wire)) == originalPayloads`. Giữ giới hạn kích thước và seed để test không tạo input quá lớn hoặc khó tái hiện.

## 14. EmbeddedChannel và integration test khác nhau ở đâu?

| Khía cạnh | EmbeddedChannel | Integration test TCP thực |
| --- | --- | --- |
| Tách header/body theo chunk tùy ý | Điều khiển chính xác, lặp lại ổn định | Có thể xảy ra nhưng khó ép kernel tạo đúng chunk |
| Nhiều frame coalesced | Dễ tạo một ByteBuf chứa nhiều frame | Có thể xảy ra tùy buffering |
| Decoder và pipeline handler | Rất phù hợp | Phù hợp để xác nhận wiring và lifecycle |
| Socket accept/connect, FIN/RST | Không mô phỏng đầy đủ | Cần kiểm tra trên loopback/socket thật |
| TLS handshake, certificate | Không thay thế handshake thực | Cần integration test với TLS client/server |
| Backpressure và OS buffers | Chỉ kiểm tra logic handler ở mức mô phỏng | Cần tải và socket đọc chậm để xác minh end-to-end |
| Packet loss/reordering | Không phải mô hình của TCP stream | Dùng proxy/network fault injection nếu cần |

Một bộ kiểm thử cân bằng:

- **Unit/EmbeddedChannel:** mọi split point, byte-by-byte, coalesced, partial trailing frame, malformed length, output order và ownership.
- **Integration/loopback:** kết nối thật, client đóng giữa frame, server shutdown, TLS, timeout và nhiều request qua cùng socket.
- **Load/fault test:** nhiều connection, slow sender/reader, burst, backpressure, reconnect và quan sát memory/latency.

Không cần dựa vào việc `write()` phía client tạo một TCP packet riêng; đó không phải hợp đồng của socket. Nếu cần tạo tình huống ứng dụng nhận chunk khác nhau, kiểm soát ở tầng byte stream/decoder test; nếu cần kiểm tra hành vi mạng/kernel, dùng integration test và quan sát dữ liệu thực.

## 15. Checklist review decoder và test suite

1. Protocol định nghĩa rõ length field/delimiter, byte order, length tính payload hay tổng frame và giới hạn tối đa.
2. Decoder không phát message khi thiếu header/body; giữ nguyên byte chưa đủ và xử lý nhiều frame trong cùng input.
3. Test có byte-by-byte, mọi split point, coalesced frames và complete frame + partial next frame.
4. Test kiểm tra thứ tự, số lượng, nội dung và không phát trùng/làm mất byte.
5. Test malformed length, zero length, frame quá lớn và EOF giữa frame theo đúng protocol policy.
6. `ByteBuf` đầu vào/đầu ra có ownership rõ; output đã đọc được release, message chưa đọc được cleanup.
7. Decoder có cumulation không dùng chung giữa các Channel; handler sharable không giữ state riêng theo request.
8. Có integration test cho socket thật, TLS và shutdown; không coi EmbeddedChannel là mô phỏng kernel.
9. Test random partition dùng seed cố định, giới hạn dữ liệu và log seed khi thất bại.
10. Đánh giá hiệu năng cumulation, số lần copy, direct memory và giới hạn queue dưới tải.

**Tự kiểm tra:** sender gọi `writeAndFlush(frameA)` rồi `writeAndFlush(frameB)`. Receiver có thể nhận cả A và B trong cùng một lần `channelRead` không? **Có.** Receiver cũng có thể nhận A thành nhiều lần đọc và header của B tách khỏi body. Vì thế decoder phải tích lũy byte, phát tất cả frame hoàn chỉnh theo thứ tự và giữ phần dư chưa đủ. Test byte-by-byte và coalesced cùng kiểm tra hai phía của hợp đồng stream này.
