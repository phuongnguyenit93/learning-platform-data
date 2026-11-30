# Không thay đổi readerIndex khi chưa có một khung hoàn chỉnh

## 1. Bài toán: TCP không giao từng thông điệp hoàn chỉnh

Giả sử client gửi một thông điệp có **header 4 byte chứa độ dài payload** và phần dữ liệu UTF-8. Client gọi `write()` một lần, nhưng server Netty có thể nhận các byte dưới nhiều đợt:

~~~text
Một frame trên dây:
+----------------------+----------------------+
| 00 00 00 04          | 50 49 4E 47          |
| length = 4           | "PING"               |
+----------------------+----------------------+

Những đợt byte server có thể đọc:
  channelRead #1: 00 00
  channelRead #2: 00 04 50
  channelRead #3: 49 4E 47
~~~

TCP là **byte stream**: nó bảo đảm thứ tự các byte trong một kết nối, nhưng **không bảo toàn ranh giới giữa các lần ứng dụng ghi**. Một đợt đọc có thể chứa một phần header, một phần payload, đúng một frame, hoặc nhiều frame nối tiếp.

Nếu decoder đã dịch `readerIndex` qua header khi payload chưa đến đủ, lần gọi decoder kế tiếp rất dễ đọc nhầm những byte payload thành một header mới. Một lỗi rất nhỏ ở chỉ số đọc có thể làm hỏng **toàn bộ các frame tiếp theo của kết nối**.

Trong chương **Codec và định khung** của module **RUNTIME_NETWORK_ENGINE_NETTY**, quy tắc cần ghi nhớ là:

> **Khi chưa đủ byte cho một frame hoàn chỉnh và hợp lệ, không tiêu thụ bất kỳ byte nào của frame đó: giữ nguyên readerIndex trước khi trả quyền điều khiển.**

Bài học tập trung vào bất biến này khi xây `ByteToMessageDecoder` trên Netty 4.x. Nó liên hệ với cách thiết kế `ChannelPipeline`, `EventLoop`, `ByteBuf`, reference counting, backpressure, TLS, TCP/UDP và kiểm thử `EmbeddedChannel`.

### Phạm vi của bất biến

Bất biến ở trên áp dụng cho tình huống **thiếu byte của một frame đang chờ** trong logic decoder được trình bày. Nó không có nghĩa `readerIndex` phải bất biến trong mọi trường hợp:

- **Frame đủ:** decoder có quyền tiêu thụ đúng header và payload của frame đó.
- **Frame không hợp lệ:** decoder có thể phát lỗi và đóng channel theo giao thức, hoặc chuyển sang trạng thái bỏ dữ liệu có kiểm soát.
- **Decoder cố ý lưu trạng thái:** một thiết kế có state machine có thể tiêu thụ từng phần và lưu trạng thái, nhưng đó là hợp đồng khác, cần chứng minh tính đúng đắn riêng.
- **ByteToMessageDecoder quản lý cumulation:** Netty có thể dồn hoặc bỏ các byte đã đọc; giá trị readerIndex tuyệt đối trên buffer nội bộ có thể thay đổi do compaction sau khi các frame trước đã được tiêu thụ.

Điểm cần kiểm tra trong bài này là **nếu method decode phát hiện chưa đủ byte cho frame đang xét, nó không được lỡ tiêu thụ một phần frame ấy**.

## 2. ByteBuf có hai chỉ số ảnh hưởng trực tiếp đến framing

Một `ByteBuf` duy trì hai vị trí:

~~~text
0                    readerIndex       writerIndex           capacity
|--------------------------|-----------------|------------------|
      dữ liệu đã đọc           readable bytes      vùng chưa ghi

readableBytes() = writerIndex - readerIndex
~~~

| API | Tác động đến readerIndex | Dùng khi nào |
| --- | --- | --- |
| `readableBytes()` | Không | Kiểm tra đủ byte chưa |
| `readerIndex()` | Không | Lấy vị trí bắt đầu frame |
| `writerIndex()` | Không | Xác định vị trí byte cuối hợp lệ |
| `getByte(index)` | Không | Xem trước byte mà chưa tiêu thụ |
| `getInt(index)` | Không | Xem trước length field 4 byte |
| `readByte()` | Có, tăng 1 | Đã quyết định tiêu thụ một byte |
| `readInt()` | Có, tăng 4 | Đã quyết định tiêu thụ length field |
| `skipBytes(n)` | Có, tăng n | Bỏ qua byte đã được xác định hợp lệ |
| `readRetainedSlice(n)` | Có, tăng n | Cắt payload đã đủ byte để phát downstream |
| `markReaderIndex()` | Không | Ghi dấu vị trí để có thể khôi phục |
| `resetReaderIndex()` | Có thể đặt lại | Hoàn tác các lần đọc thăm dò |

**Quy tắc:** dùng `get...()` để **quan sát** khi chưa biết frame có đủ hay không; chỉ dùng `read...()` hoặc `skipBytes()` khi đã xác minh tất cả byte của frame đều có sẵn.

### readerIndex không nhất thiết bằng 0

Đây là một lỗi kiểm tra rất thường gặp:

~~~java
int length = in.getInt(0); // SAI khi frame bắt đầu tại readerIndex != 0.
~~~

Decoder có thể đã tiêu thụ một hoặc nhiều frame ở đầu buffer. Frame kế tiếp bắt đầu tại `in.readerIndex()` hiện tại, không nhất thiết là offset 0.

Cách đúng:

~~~java
int start = in.readerIndex();
int length = in.getInt(start);
~~~

Tương tự, số byte chưa đọc là `in.readableBytes()`, **không phải** `in.capacity()` hay `in.writerIndex()`. Phần capacity chưa ghi không được coi là dữ liệu đến từ mạng.

## 3. Lỗi điển hình: đọc header trước khi biết có đủ payload

Ví dụ decoder sai:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out) {

    if (in.readableBytes() < 4) {
        return;
    }

    int length = in.readInt(); // Đã tiêu thụ header 4 byte!

    if (in.readableBytes() < length) {
        return; // SAI: header đã mất khỏi vùng readable.
    }

    out.add(in.readRetainedSlice(length));
}
~~~

Lần đầu nhận đủ 4 byte header nhưng chưa có payload:

~~~text
Trước decode:
readerIndex = 0
ByteBuf readable = [00 00 00 04]              length = 4

Gọi readInt():
readerIndex = 4
ByteBuf readable = []                         không đủ payload

Trả về và đợi thêm byte:
  channelRead kế tiếp ghép [50 49 4E 47]

Decoder đọc 4 byte tiếp theo thành length:
  0x50494E47 (byte "PING"), KHÔNG phải header thật.
~~~

Hệ thống có thể báo frame quá lớn, đóng connection hoặc làm sai đồng bộ giao thức. Đây không phải lỗi TCP hoặc Netty tự “làm mất byte”: decoder đã tự di chuyển con trỏ không đúng hợp đồng.

**Điều không nên làm:** khi thiếu payload, chỉ `return` sau `readInt()` rồi hy vọng ByteToMessageDecoder tự khôi phục header. Netty không biết 4 byte mà ứng dụng vừa đọc là một phép thăm dò cần rollback.

## 4. Chiến lược A: nhìn trước bằng getInt() rồi mới tiêu thụ

Với frame **4-byte length prefix + payload**, quy trình an toàn là:

1. Kiểm tra đã có đủ **4 byte header** chưa.
2. Đọc thử độ dài bằng `getInt(in.readerIndex())`; không đổi readerIndex.
3. Xác minh độ dài hợp lệ và không vượt giới hạn.
4. Kiểm tra đã có đủ **4 + length** byte chưa.
5. **Chỉ khi đủ cả frame**, bỏ header bằng `skipBytes(4)` và lấy payload bằng `readRetainedSlice(length)`.
6. Phát payload xuống pipeline và chuyển quyền sở hữu reference cho downstream.

~~~text
Đầu một lần gọi decode
            |
            v
readableBytes >= 4 ?
   |               |
  No              Yes
   |               |
 return        getInt(readerIndex) -- chỉ thăm dò
   |               |
   |        length hợp lệ?
   |           |          |
   |          No         Yes
   |           |          |
   |         error    readableBytes >= 4 + length ?
   |                       |             |
   |                      No            Yes
   |                       |             |
   +---------------------return      skipBytes(4)
  readerIndex không đổi                  |
                                     readRetainedSlice(length)
                                          |
                                     out.add(payload)
~~~

### Code decoder đầy đủ cho Netty 4.x

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;

import java.util.List;

public final class SafeLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_SIZE = 4;
    private final int maxPayloadLength;

    public SafeLengthFrameDecoder(int maxPayloadLength) {
        if (maxPayloadLength < 0 ||
                maxPayloadLength > Integer.MAX_VALUE - HEADER_SIZE) {
            throw new IllegalArgumentException("Invalid maxPayloadLength");
        }
        this.maxPayloadLength = maxPayloadLength;
    }

    // Public trong ví dụ để unit test trực tiếp bất biến readerIndex.
    // Caller sở hữu ByteBuf được trả về và phải chuyển tiếp hoặc release.
    public static ByteBuf tryReadFrame(
            ByteBuf in, int maxPayloadLength) {

        if (in.readableBytes() < HEADER_SIZE) {
            return null; // Chưa đủ header: không tiêu thụ.
        }

        int start = in.readerIndex();
        int length = in.getInt(start); // Không đổi readerIndex.

        if (length < 0) {
            throw new CorruptedFrameException(
                "Negative payload length: " + length);
        }
        if (length > maxPayloadLength) {
            throw new TooLongFrameException(
                "Payload exceeds limit: " + length);
        }

        // Dùng long tránh cộng số lớn bị tràn khi thay đổi giới hạn.
        long required = (long) HEADER_SIZE + length;
        if ((long) in.readableBytes() < required) {
            return null; // Chưa đủ payload: readerIndex vẫn như cũ.
        }

        // Từ đây đã xác nhận đủ trọn một frame hợp lệ.
        in.skipBytes(HEADER_SIZE);
        return in.readRetainedSlice(length);
    }

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        ByteBuf payload = tryReadFrame(in, maxPayloadLength);
        if (payload != null) {
            // Chuyển ownership của retained payload cho downstream.
            out.add(payload);
        }
    }
}
~~~

Điểm quan trọng:

- `getInt(start)` chỉ chạy sau khi đã kiểm tra `readableBytes() >= 4`.
- `getInt` đọc **big-endian signed int** theo byte order mặc định của buffer. Hai đầu giao thức phải thống nhất byte order và semantics length.
- `length < 0` là frame sai; `length > maxPayloadLength` là frame vượt hạn mức.
- Số byte cần có là **header + payload**, không chỉ `length`.
- Trên mọi nhánh `return null` vì chưa đủ dữ liệu, `readerIndex` không đổi.
- Sau khi đủ dữ liệu, `skipBytes(4)` và `readRetainedSlice(length)` tiêu thụ đúng số byte của **một** frame, để byte của frame tiếp theo còn nguyên.
- `out.add(payload)` làm message tiếp tục đi qua pipeline; handler downstream có trách nhiệm consume/forward/release theo kiểu handler được dùng.
- Giá trị length = 0 được ví dụ cho phép như **một frame rỗng hợp lệ**, vì 4 byte header đầy đủ đã tạo một frame. Nếu giao thức cấm payload rỗng, kiểm tra và phát lỗi rõ ràng.

Lựa chọn `readRetainedSlice()` gắn với **reference counting**: output vẫn hợp lệ sau khi decoder tiếp tục xử lý, dồn lại hay giải phóng cumulation. Không thay bằng `readSlice()` rồi tùy ý phát downstream nếu không chứng minh được lifetime của vùng nhớ chia sẻ.

### Tại sao không cần while(true) trong decode?

`ByteToMessageDecoder` của Netty quản lý việc gọi `decode()` lặp khi buffer còn dữ liệu và decoder tạo tiến triển phù hợp. Mẫu trên cố tình xử lý **một frame mỗi lần gọi**. Nếu input chứa hai frame nối nhau, Netty có thể gọi lại để lấy frame tiếp theo.

Một vòng `while(true)` tự viết mà thiếu điều kiện tiến triển có thể làm treo I/O EventLoop. Đặc biệt, **không phát output mà không tiêu thụ byte** lặp đi lặp lại; Netty có cơ chế phát hiện một số trường hợp decoder không tiêu thụ input nhưng vẫn thêm output.

## 5. Chiến lược B: markReaderIndex() và resetReaderIndex()

Không phải lúc nào cũng thuận tiện dùng `get...()` ở các offset tuyệt đối. Khi header gồm nhiều trường thay đổi độ dài, bạn có thể **đọc thăm dò rồi rollback**:

~~~java
@Override
protected void decode(
        ChannelHandlerContext ctx,
        ByteBuf in,
        List<Object> out) {

    if (in.readableBytes() < 4) {
        return;
    }

    in.markReaderIndex(); // Đánh dấu đầu frame.
    int length = in.readInt();

    if (length < 0 || length > MAX_PAYLOAD) {
        throw new CorruptedFrameException(
            "Invalid payload length: " + length);
    }

    if (in.readableBytes() < length) {
        in.resetReaderIndex(); // Phục hồi 4 byte header đã đọc.
        return;
    }

    out.add(in.readRetainedSlice(length));
}
~~~

Đây là **khung code** với `MAX_PAYLOAD` do decoder định nghĩa. Khi header đã đủ nhưng payload chưa đủ, `resetReaderIndex()` khôi phục lại đúng đầu frame.

### So sánh hai cách

| Tiêu chí | Dùng getInt() | Dùng mark/reset |
| --- | --- | --- |
| Chưa đủ frame | Không di chuyển readerIndex | Đọc thử rồi đưa readerIndex về mốc cũ |
| Header đơn giản, cố định | Rất dễ nhìn ra tính đúng | Hợp lệ nhưng nhiều bước hơn |
| Header nhiều trường | Có thể dùng getUnsignedByte/getShort/getInt theo offset | Thuận tiện khi đọc nhiều trường liên tiếp |
| Dễ quên rollback | Thấp hơn | Cao nếu có nhiều nhánh return |
| Ngoại lệ khi header sai | Không cần tiêu thụ | Có thể đã tiêu thụ một phần trước khi ném lỗi |
| Kiểm thử bất biến | So sánh readerIndex trước/sau | Phải bao phủ mọi nhánh return thiếu byte |

**Lựa chọn ưu tiên trong bài:** với header length-prefix đơn giản, `getInt(readerIndex)` dễ bảo đảm bất biến hơn. Với header phức tạp, `markReaderIndex()/resetReaderIndex()` phù hợp nếu có kỷ luật kiểm tra toàn bộ đường thoát.

Không nên đánh dấu lại reader index ở giữa phép đọc thăm dò rồi `resetReaderIndex()` về một vị trí khác đầu frame. Nếu đã có nhiều dấu mốc, hãy lưu biến `int start = in.readerIndex()` rồi `in.readerIndex(start)` khi thiếu dữ liệu, theo hợp đồng của buffer.

## 6. Những điều kiện không được bỏ qua khi đọc length field

### 6.1. Kiểm tra header trước khi getInt

~~~java
if (in.readableBytes() < 4) {
    return;
}
int length = in.getInt(in.readerIndex());
~~~

Nếu `getInt()` khi chỉ còn 1–3 byte, có thể phát `IndexOutOfBoundsException`. Decoder cần **đợi thêm byte**, không coi thiếu dữ liệu bình thường thành lỗi giao thức.

### 6.2. Dùng readableBytes thay cho capacity

~~~java
// Sai: capacity có thể lớn hơn số byte đã nhận.
if (in.capacity() >= 4 + length) {
    // Chưa có bằng chứng payload thật sự đã tới.
}

// Đúng:
if ((long) in.readableBytes() >= 4L + length) {
    // Tất cả byte frame đã có trong vùng đọc được.
}
~~~

Một buffer direct 16 KiB không có nghĩa đã nhận đủ frame dài 16 KiB. `writerIndex` phản ánh giới hạn dữ liệu hợp lệ; `readableBytes()` mới phản ánh phần chưa tiêu thụ.

### 6.3. Tránh tràn số nguyên

~~~java
// Không nên cộng int không giới hạn từ dữ liệu không tin cậy.
int total = 4 + length;

// An toàn hơn:
long required = 4L + (long) length;
~~~

Với length-prefix 4-byte signed, length âm phải bị từ chối, length quá lớn phải bị từ chối **trước khi** tính/cấp phát. Nếu protocol dùng length **unsigned 32-bit**, `getUnsignedInt()` trả về `long`; cần kiểm tra hạn mức thực tế trước khi chuyển về `int`.

### 6.4. Max frame length có tính header không?

Nếu một decoder kiểm tra `maxPayloadLength = 1024`, frame tổng có thể lên tới **1028 byte** vì còn header 4 byte. Nếu yêu cầu an toàn giới hạn **toàn frame** là 1024 byte, hãy đặt max payload = 1020 hoặc dùng logic tổng frame tương ứng.

Đừng dùng các tên `maxFrameLength` và `maxPayloadLength` thay thế nhau nếu chúng mang nghĩa khác nhau.

### 6.5. Độ dài payload phải thống nhất kiểu mã hóa

Nếu chuỗi có ký tự Unicode, độ dài frame phải tính theo **số byte sau khi encode**, không phải số ký tự Java:

~~~java
byte[] utf8 = text.getBytes(StandardCharsets.UTF_8);
int payloadLength = utf8.length;

// Không thay bằng text.length() vì UTF-8 có ký tự nhiều byte.
~~~

Nếu trường length dùng endian khác, sender và decoder phải cùng cấu hình `ByteOrder`/kiểu đọc phù hợp. Sai endian có thể làm decoder tưởng một frame rất nhỏ hoặc rất lớn và chờ vô hạn hay từ chối nhầm.

## 7. Tại sao một lần nhận byte có thể chứa nhiều frame?

Giả sử client gửi liền hai frame:

~~~text
Frame A: [00 00 00 04][P I N G]
Frame B: [00 00 00 02][O K]

Một lần channelRead từ socket có thể nhận:
  [00 00 00 04 P I N G 00 00 00 02 O K]
~~~

Decoder phải tiêu thụ chính xác **4 + 4 = 8 byte** cho frame A. `readerIndex` sau đó trỏ vào byte đầu tiên của header B. Netty gọi `decode()` tiếp để tách frame B, không phụ thuộc client đã gọi write một lần hay hai lần.

Ngược lại, nếu chỉ nhận:

~~~text
[00 00 00 04 P I]
~~~

thì decoder **chưa được tiêu thụ 4 byte header** vì frame còn thiếu hai byte payload. Khi `N G` đến sau, tổng buffer mới đủ, decoder tiêu thụ toàn frame.

### Bảng diễn biến readerIndex ở decoder

| Lần có dữ liệu | Byte chưa đọc | Quyết định | readerIndex tại lúc return do thiếu |
| --- | --- | --- | --- |
| 1 | `00 00` | Chưa đủ 4 byte header | Giữ nguyên |
| 2 | `00 00 00 04 P I` | Header đủ nhưng payload thiếu 2 | Giữ nguyên |
| 3 | `00 00 00 04 P I N G` | Đủ frame PING | Tiêu thụ 8 byte |
| 4 | `00 00 00 02 O K` | Đủ frame OK | Tiêu thụ 6 byte |

Trong thực tế Netty có thể thay đổi cách biểu diễn cumulation và offset tuyệt đối giữa các lần đọc. Bảng mô tả **tiến trình logic**: không mất byte của frame còn thiếu, và không tiêu thụ byte của frame kế tiếp.

## 8. Unit test trực tiếp bất biến readerIndex

Để kiểm chứng **chính xác điều kiện của đề bài**, không nên chỉ thử có/không có response. Có thể gọi helper `tryReadFrame()` ở phần 4 với một `ByteBuf` chưa đủ payload và so sánh reader index trước/sau:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;

public final class ReaderIndexInvariantCheck {

    public static void main(String[] args) {
        // Header báo payload dài 5 byte, nhưng thực tế chỉ có 2 byte.
        ByteBuf input = Unpooled.buffer();
        input.writeInt(5);
        input.writeByte('A');
        input.writeByte('B');

        try {
            int start = input.readerIndex();

            ByteBuf frame = SafeLengthFrameDecoder.tryReadFrame(
                input, 1024);

            if (frame != null) {
                frame.release();
                throw new AssertionError(
                    "Decoder emitted incomplete frame");
            }
            if (input.readerIndex() != start) {
                throw new AssertionError(
                    "readerIndex changed for incomplete frame");
            }

            // Mô phỏng việc các byte còn thiếu đã tới.
            input.writeByte('C');
            input.writeByte('D');
            input.writeByte('E');

            frame = SafeLengthFrameDecoder.tryReadFrame(input, 1024);
            if (frame == null) {
                throw new AssertionError("Complete frame not decoded");
            }
            try {
                if (frame.readableBytes() != 5) {
                    throw new AssertionError("Wrong payload size");
                }
            } finally {
                frame.release();
            }

            if (input.readableBytes() != 0) {
                throw new AssertionError("Frame bytes not fully consumed");
            }
        } finally {
            input.release();
        }
    }
}
~~~

Đoạn này là một bài test chạy bằng Java và Netty 4.x, không cần network socket. Nó kiểm tra:

- Helper **không phát frame** khi chỉ có một phần payload.
- `readerIndex` **không đổi** trên nhánh thiếu byte.
- Khi đủ dữ liệu, helper phát đúng một payload và tiêu thụ trọn frame.
- Test giải phóng buffer gốc và retained slice mà nó nhận quyền sở hữu.

### Vì sao không đọc payload từ input sau khi đã release frame?

`readRetainedSlice()` tạo view chia sẻ vùng nhớ với input và một reference hợp lệ theo mô hình Netty. Test phải release cả phần mình sở hữu. **Không xem việc một object Java vẫn còn biến tham chiếu là bằng chứng buffer còn sống**. Nếu input đã được chuyển cho pipeline, test không được tự tiện release nó thêm lần nữa.

## 9. EmbeddedChannel kiểm tra TCP bị chia và gộp

`EmbeddedChannel` mô phỏng luồng sự kiện qua pipeline trong bộ nhớ. Nó đặc biệt phù hợp để kiểm tra trường hợp đầu vào bị chia mảnh theo nhiều lần `writeInbound()` và nhiều frame nối nhau.

Ví dụ dưới sử dụng `SafeLengthFrameDecoder` ở phần 4. Thứ tự dữ liệu:

~~~text
Lần 1: [00 00]
Lần 2: [00 04][P I]
Lần 3: [N G][00 00 00 02][O K]

Sau lần 1: không có frame.
Sau lần 2: vẫn không có frame.
Sau lần 3: nhận lần lượt "PING" và "OK".
~~~

### Test có kiểm tra ownership của ByteBuf output

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;

import java.nio.charset.StandardCharsets;

public final class FragmentedFramesCheck {

    private static void assertPayload(
            EmbeddedChannel ch, String expected) {

        ByteBuf payload = ch.readInbound();
        if (payload == null) {
            throw new AssertionError("Missing frame: " + expected);
        }

        try {
            String actual =
                payload.toString(StandardCharsets.US_ASCII);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
            }
        } finally {
            // readInbound() chuyển ownership output cho test.
            payload.release();
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ch = new EmbeddedChannel(
            new SafeLengthFrameDecoder(1024));

        try {
            boolean emitted = ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {0, 0}));

            if (emitted || ch.readInbound() != null) {
                throw new AssertionError("Incomplete header decoded");
            }

            emitted = ch.writeInbound(
                Unpooled.wrappedBuffer(
                    new byte[] {0, 4, 'P', 'I'}));

            if (emitted || ch.readInbound() != null) {
                throw new AssertionError("Incomplete payload decoded");
            }

            // Đủ PING và toàn bộ frame thứ hai cùng một lần inbound.
            ch.writeInbound(Unpooled.wrappedBuffer(new byte[] {
                'N', 'G', 0, 0, 0, 2, 'O', 'K'
            }));

            assertPayload(ch, "PING");
            assertPayload(ch, "OK");

            if (ch.readInbound() != null) {
                throw new AssertionError("Unexpected extra frame");
            }

            System.out.println("PASS: fragmented and coalesced TCP frames");
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

**Quan trọng:** `EmbeddedChannel` không mở TCP socket; việc chủ động chia input ở ba lần gọi chỉ chứng minh decoder hoạt động với những **kiểu phân mảnh đầu vào có thể xảy ra**. Nó không chứng minh hệ điều hành sẽ chia dữ liệu thành đúng ba lần đọc như trên.

Khi tích hợp vào server thật, `ByteToMessageDecoder` được gắn riêng cho **mỗi child Channel** trong `ChannelInitializer`. Nó tích lũy byte và có state nội bộ, nên **không chia sẻ cùng một instance decoder** giữa các kết nối.

## 10. Dùng decoder có sẵn thay vì tự viết khi giao thức phổ biến

Netty đã cung cấp nhiều decoder framing thông dụng. Với wire format `[4-byte payload length][payload]`, có thể sử dụng `LengthFieldBasedFrameDecoder`:

~~~java
pipeline.addLast("frame", new LengthFieldBasedFrameDecoder(
    1028, // maxFrameLength tính cả header 4 byte
    0,    // lengthFieldOffset
    4,    // lengthFieldLength
    0,    // lengthAdjustment
    4     // initialBytesToStrip: bỏ 4 byte header
));
~~~

Trong cách cấu hình trên:

- Byte order mặc định của codec Netty cần khớp sender.
- `lengthFieldOffset = 0`: trường độ dài bắt đầu ở byte đầu frame.
- `lengthFieldLength = 4`: 4 byte dùng để chứa length.
- `lengthAdjustment = 0`: length chỉ phần payload sau header.
- `initialBytesToStrip = 4`: output không chứa header.
- `maxFrameLength = 1028`: giới hạn **toàn frame**, tương đương payload tối đa 1024 byte nếu không có trường bổ sung.

Một pipeline TCP thường dùng:

~~~java
ch.pipeline()
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        1028, 0, 4, 0, 4))
    .addLast("string",
        new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business", new BusinessHandler());
~~~

`BusinessHandler` do ứng dụng định nghĩa. `LengthFieldBasedFrameDecoder` đã xử lý nhu cầu chờ đủ frame; không cần tự `readInt()` trong handler nghiệp vụ để tìm length nữa.

**Lưu ý:** chính sách khi gặp frame quá dài của decoder có sẵn có thể bao gồm trạng thái bỏ qua dữ liệu và ném `TooLongFrameException`. Vì vậy không áp đặt bất biến “readerIndex luôn không đổi” cho **mọi trường hợp frame không hợp lệ**. Bất biến bài học là **không vô tình tiêu thụ một frame hợp lệ chỉ vì chưa đủ byte**.

## 11. Delimiter-based framing: tìm dấu kết thúc mà không tiêu thụ sớm

Không phải giao thức nào cũng có length prefix. Một protocol text có thể dùng newline:

~~~text
"PING\n"           một frame
"GET key\n"        một frame
"LINE 1\nLINE 2\n" hai frame
~~~

Nếu input mới chỉ có `"PI"`, không thể coi đó là một frame hoàn chỉnh. Cách đơn giản là **tìm delimiter bằng getByte()** trong cửa sổ readable mà không thay đổi readerIndex:

~~~java
int start = in.readerIndex();
int end = in.writerIndex();
int delimiterIndex = -1;

for (int i = start; i < end; i++) {
    if (in.getByte(i) == (byte) '\n') {
        delimiterIndex = i;
        break;
    }
}

if (delimiterIndex < 0) {
    // Chưa có newline: chưa tiêu thụ một byte nào.
    // Cũng phải kiểm tra max line length để chống giữ byte vô hạn.
    return;
}

// Đã tìm được frame hoàn chỉnh.
int payloadLength = delimiterIndex - start;
ByteBuf line = in.readRetainedSlice(payloadLength);
in.skipBytes(1); // Bỏ dấu '\n'.
out.add(line);
~~~

Đây là **mẫu minh họa**, chưa bao gồm kiểm tra line length, xử lý CRLF, discard oversize và đường lỗi. Nếu input rất phân mảnh, cứ quét lại từ đầu mỗi lần có thể làm tăng công việc lặp, nên decoder tối ưu thường duy trì trạng thái quét hoặc dùng lớp có sẵn.

Ưu tiên các codec Netty:

| Giao thức | Decoder thường phù hợp |
| --- | --- |
| Dòng kết thúc bằng LF/CRLF | `LineBasedFrameDecoder` |
| Dấu phân cách bất kỳ, ví dụ `\0` | `DelimiterBasedFrameDecoder` |
| Header chứa length cố định | `LengthFieldBasedFrameDecoder` |
| Frame có kích thước cố định | `FixedLengthFrameDecoder` |
| Định dạng riêng, biến độ dài nhiều giai đoạn | `ByteToMessageDecoder` tùy biến |

Dù sử dụng codec nào, phải đặt **giới hạn kích thước**. Client có thể cố tình không gửi delimiter hoặc khai báo payload rất lớn để giữ nhiều byte trong cumulation.

### Khi nào được dùng mark/reset cho delimiter?

Có thể đánh dấu đầu frame rồi đọc thử tới khi thấy newline; nếu chưa thấy, reset. Nhưng quét bằng `getByte()` rõ nghĩa hơn ở trường hợp tìm delimiter. Không quên xử lý trường hợp tìm thấy CRLF nếu giao thức xem `\r\n` là một delimiter duy nhất.

## 12. Header nhiều giai đoạn: cẩn thận với con trỏ ở mỗi nhánh

Giao thức có thể bao gồm:

~~~text
[magic 2B][version 1B][flags 1B][length 4B][payload N bytes]
       2 + 1 + 1 + 4 = 8-byte fixed header
~~~

Một decoder có thể kiểm tra header cố định trước:

~~~java
final int headerSize = 8;

if (in.readableBytes() < headerSize) {
    return;
}

int start = in.readerIndex();
int magic = in.getUnsignedShort(start);
short version = in.getUnsignedByte(start + 2);
short flags = in.getUnsignedByte(start + 3);
int length = in.getInt(start + 4);

if (magic != EXPECTED_MAGIC || version != SUPPORTED_VERSION) {
    throw new CorruptedFrameException("Invalid protocol header");
}
if (length < 0 || length > MAX_PAYLOAD) {
    throw new TooLongFrameException("Invalid payload length");
}
if ((long) in.readableBytes() < headerSize + (long) length) {
    return; // Giữ nguyên readerIndex đầu frame.
}

in.skipBytes(headerSize);
out.add(in.readRetainedSlice(length));
~~~

Đây là khung mã; các hằng số thuộc giao thức do ứng dụng xác định. `getUnsignedShort/getUnsignedByte/getInt` xem trước header mà không làm thay đổi readerIndex. Nếu payload chưa đủ, toàn bộ header **vẫn có mặt** để decoder đọc lại lúc có byte mới.

Nếu header gồm trường có độ dài biến thiên (ví dụ varint), thường cần một parser có thể **thăm dò và rollback toàn bộ frame** hoặc một state machine chính thức. Đừng chỉ reset 4 byte cuối mà làm mất magic/version/flags ở đầu.

## 13. ByteToMessageDecoder lưu byte chưa đủ bằng cách nào?

`ByteToMessageDecoder` không yêu cầu handler tự nối các byte qua mỗi `channelRead`. Nó duy trì một **cumulation ByteBuf** cho các byte đã nhận nhưng chưa giải mã trọn.

~~~text
Network delivers:
  read #1: [00 00]
  read #2: [00 04 P I]
  read #3: [N G]

ByteToMessageDecoder cumulation:
  after #1: [00 00]                  -> decode: return, no consume
  after #2: [00 00 00 04 P I]        -> decode: return, no consume
  after #3: [00 00 00 04 P I N G]    -> decode: emit "PING"
~~~

Netty có các chiến lược cumulation như:

- `MERGE_CUMULATOR`: ghép các byte mới bằng cách ghi vào vùng nhớ đang tích lũy, có thể phát sinh copy/cấp phát.
- `COMPOSITE_CUMULATOR`: có thể dùng `CompositeByteBuf` để ghép logic nhiều vùng nhớ, giảm một số copy nhưng tăng số component.

**Cả hai chiến lược đều không tự biết giao thức ứng dụng của bạn.** Decoder vẫn phải quyết định bao nhiêu byte tạo thành một frame, và chỉ tiêu thụ khi điều kiện hợp lệ.

### Decoder không nên @Sharable

`ByteToMessageDecoder` có cumulation và state theo luồng dữ liệu một kết nối. **Không dùng chung một instance cho nhiều channel** như handler stateless sharable.

Ví dụ đúng cho TCP server:

~~~java
bootstrap.childHandler(new ChannelInitializer<SocketChannel>() {
    @Override
    protected void initChannel(SocketChannel ch) {
        ch.pipeline()
            .addLast("framing", new SafeLengthFrameDecoder(1024))
            .addLast("business", new BusinessHandler());
    }
});
~~~

Mỗi lần `initChannel()` tạo một decoder mới. Nếu nhiều client dùng chung một `EventLoop`, chúng vẫn có **cumulation riêng**, không trộn bytes của kết nối A và B.

## 14. Đóng kết nối khi frame còn thiếu: giải quyết thế nào?

Giả sử client khai báo payload dài 1.000 byte nhưng mới gửi 200 byte rồi đóng kết nối. Có hai câu hỏi khác nhau:

1. **Có nên phát payload chưa đủ cho business handler?** Với protocol yêu cầu frame nguyên vẹn, **không**.
2. **Có cần báo lỗi frame bị cắt cụt?** Tùy đặc tả giao thức và chính sách logging/metric. Với request/response có length prefix, đây thường là một lỗi framing.

Khi channel inactive, `ByteToMessageDecoder` có cơ chế kết thúc giải mã; subclass có thể override `decodeLast()` để xác minh còn byte dở hay không.

Một chính sách minh họa:

~~~java
@Override
protected void decodeLast(
        ChannelHandlerContext ctx, ByteBuf in, List<Object> out)
        throws Exception {

    // Cố xử lý nếu bytes còn lại tạo được frame hợp lệ.
    decode(ctx, in, out);

    if (in.isReadable()) {
        // Nếu còn byte chưa giải mã trọn, xem là truncated frame.
        throw new CorruptedFrameException(
            "Connection closed with an incomplete frame");
    }
}
~~~

Đây là tùy chọn cho `SafeLengthFrameDecoder` ở phần 4, không phải quy tắc chung cho mọi protocol. Khi có nhiều frame hoàn chỉnh đang nối tiếp tại thời điểm close, implementation có thể cần lặp giải mã với điều kiện tiến triển hoặc dựa vào cơ chế gọi `decodeLast` thích hợp; không dùng vòng lặp vô hạn và phải tuân thủ cách `ByteToMessageDecoder` quản lý cleanup/cumulation.

**Quan trọng:** không cố giải phóng thủ công `in` do `ByteToMessageDecoder` đang quản lý; framework sẽ quản lý buffer cumulation theo hợp đồng của nó. Nếu decoder giữ `ByteBuf` riêng ngoài cumulation (ví dụ retained view trong field), nó phải dọn reference đó khi handler bị gỡ hoặc channel đóng.

### Half-close của TCP

Một đầu TCP có thể ngừng gửi nhưng vẫn còn chiều nhận. Nếu server cho phép half-closure, phải xác định việc đóng **chiều đọc** có đồng nghĩa kết thúc frame chưa hay không. Không phát frame dở chỉ vì có FIN khi payload chưa đủ; quyết định lỗi/hủy/đóng phụ thuộc protocol.

## 15. Nhánh lỗi và dữ liệu không hợp lệ: khác với chưa đủ byte

Cần phân biệt ba tình huống:

| Tình trạng | Cách xử lý hợp lý |
| --- | --- |
| Header/payload chưa đủ, nhưng các byte đã nhận hợp lệ | Không tiêu thụ; chờ thêm byte |
| Length âm, header magic sai, phiên bản không hỗ trợ | Phát lỗi giao thức; thường đóng kết nối |
| Length vượt giới hạn an toàn | Từ chối/bỏ frame có kiểm soát; tránh giữ hoặc cấp phát vô hạn |

Một frame có length = 1 GiB không nên khiến server giữ socket im lặng và chờ đủ 1 GiB chỉ vì “chưa có frame hoàn chỉnh”. Phải xác minh **length có hợp lệ và được cho phép không** ngay sau khi header đầy đủ.

Với các frame invalid, ứng dụng phải chọn chính sách:

- **Fail-fast và đóng channel:** đơn giản, thường phù hợp khi không thể tin cậy ranh giới frame sau lỗi.
- **Discard oversize frame:** chỉ khi decoder/giao thức có state rõ ràng để xác định số byte cần bỏ; có thể cần tiêu thụ byte dù chưa có payload đầy đủ.
- **Báo lỗi và tiếp tục:** chỉ khi giao thức cho phép tái đồng bộ một cách chắc chắn.

Bất biến “không đổi readerIndex khi frame hợp lệ còn thiếu” **không cấm** decoder bỏ byte có chủ đích theo chính sách phòng vệ của giao thức.

### exceptionCaught phải có chính sách rõ

~~~java
@Override
public void exceptionCaught(
        ChannelHandlerContext ctx, Throwable cause) {
    // Ví dụ: đóng khi lỗi framing. Log nhẹ, tránh ghi payload nhạy cảm.
    ctx.close();
}
~~~

Code này đặt trong handler phù hợp ở pipeline. Tùy Netty và loại decoder, lỗi có thể được bọc trong `DecoderException`; không nên bắt mọi exception rồi lặng lẽ bỏ qua, vì như thế client có thể tiếp tục gửi dữ liệu sau khi framing đã mất đồng bộ.

## 16. Reference counting khi phát một frame đã đủ

Trong ví dụ decoder dùng:

~~~java
in.skipBytes(4);
ByteBuf payload = in.readRetainedSlice(length);
out.add(payload);
~~~

Quyền sở hữu:

~~~text
ByteToMessageDecoder giữ cumulation ByteBuf
          |
          +-- readRetainedSlice(payloadLength)
          |          |
          |          v
          |     retained output view
          |          |
          +-- out.add(payload)  --> downstream sở hữu reference
          |
          +-- Netty tiếp tục quản lý/release cumulation của decoder
~~~

Nếu thay bằng `readSlice(length)` mà không retain khi phát output, downstream có thể sử dụng buffer đã được giải phóng sau khi cumulation bị dọn.

### Trong handler downstream

Một handler:

~~~java
final class PayloadHandler extends SimpleChannelInboundHandler<ByteBuf> {
    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, ByteBuf payload) {

        String request = payload.toString(StandardCharsets.UTF_8);
        handleRequest(ctx, request);

        // SimpleChannelInboundHandler mặc định autoRelease
        // input ByteBuf sau khi callback kết thúc.
    }
}
~~~

`handleRequest(...)` là hàm ứng dụng. Nếu dùng `SimpleChannelInboundHandler<ByteBuf>` mặc định, không release thêm `payload` bên trong callback trừ khi có lý do rõ về reference riêng.

Nếu đưa payload sang worker bất đồng bộ, phải `retain()`/copy theo ownership:

~~~java
ByteBuf retained = payload.retainedDuplicate();

try {
    businessExecutor.execute(() -> {
        try {
            processRetainedPayload(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    ctx.close();
}
~~~

Đây là khung code; `businessExecutor` và `processRetainedPayload()` thuộc ứng dụng. Nhánh executor từ chối phải release reference chưa bàn giao. Nếu client đóng trước khi worker xong, worker vẫn chịu trách nhiệm release reference của chính nó.

## 17. Không chặn EventLoop khi đợi byte mới

Một số cách xử lý không đúng khi frame thiếu:

~~~java
// SAI: đợi dữ liệu bằng blocking sleep trong decode().
while (in.readableBytes() < expectedBytes) {
    Thread.sleep(10);
}
~~~

Làm vậy có nhiều vấn đề:

- `ByteToMessageDecoder.decode()` thường chạy trên I/O `EventLoop`. Thread bị giữ không thể xử lý những kết nối khác.
- Byte mới cần event loop tiếp tục xử lý socket để đi vào cumulation; chờ trong decoder có thể làm dữ liệu **không bao giờ được thêm**.
- CPU và độ trễ tăng; các callback timer, write completion hay TLS handshake cũng bị chậm.

**Cách đúng:** khi chưa đủ dữ liệu, **return ngay**. Netty sẽ gọi lại decoder khi có inbound bytes mới. Không tự tạo timer để “thử lại decode” liên tục nếu chỉ đang chờ một phần frame.

### Nếu peer cố tình gửi cực chậm thì sao?

Không blocking để đợi, nhưng cũng không để client giữ cumulation vô hạn. Cần:

- Giới hạn length/max frame bytes.
- Idle/read timeout hoặc deadline riêng cho một frame đang được nhận.
- Giới hạn số connection và tổng memory budget.
- Backpressure/admission control khi backend quá tải.
- Metric cho số connection đang chờ frame, kích thước tích lũy, timeout và frame invalid.

`IdleStateHandler` có thể phát hiện một kết nối không có hoạt động đọc, nhưng **một client gửi 1 byte đều đặn** có thể né reader idle timeout. Nếu cần giới hạn **tổng thời gian hoàn tất một frame**, phải thiết kế deadline theo frame, không chỉ chờ idle.

## 18. TLS, UDP và transport có làm thay đổi bất biến không?

### TLS

Với TCP có TLS, pipeline thường:

~~~text
TCP ciphertext
    -> SslHandler (giải mã TLS)
    -> LengthFieldBasedFrameDecoder / custom decoder
    -> PayloadHandler

Outbound:
PayloadEncoder
    -> SslHandler (mã hóa TLS)
    -> TCP ciphertext
~~~

Bên dưới TLS, dữ liệu có thể phân mảnh thành nhiều record. Phía sau `SslHandler`, framing ứng dụng vẫn cần chờ đủ **plaintext frame**. Không lấy ranh giới TLS record làm ranh giới message ứng dụng nếu protocol không quy định như vậy.

Nếu TLS handshake đang diễn ra, `Channel.isActive()` của TCP không có nghĩa đã có một stream ứng dụng hợp lệ. Theo dõi `SslHandler.handshakeFuture()` và xử lý lỗi handshake.

### UDP

UDP truyền **datagram**, không phải byte stream như TCP. Một `DatagramPacket` biểu diễn một datagram do transport giao cho ứng dụng, nhưng datagram đó vẫn có thể có cấu trúc nội bộ với header/payload cần kiểm tra.

Với UDP:

- Nếu một datagram chỉ chứa một phần message theo giao thức ứng dụng, **không thể chỉ return để đợi bytes tiếp theo trên cùng ByteBuf như TCP**; phải có thiết kế phân mảnh/tái lắp ghép ở tầng ứng dụng (message ID, fragment index, timeout, memory limit, chống trùng).
- DatagramPacket/content có reference counting và phải được release hoặc chuyển quyền đúng.
- Trường length trong datagram phải được so sánh với độ dài bytes **trong datagram đó**, trừ khi giao thức định nghĩa fragmentation ứng dụng.

### NIO, epoll, kqueue

Các transport khác nhau có thể tạo các lần đọc với kích thước khác nhau, nhưng **TCP vẫn là byte stream**. Một decoder đúng không được phụ thuộc vào việc một transport thường trả một frame trọn trong mỗi lần read.

## 19. Backpressure và tác động tới bộ nhớ khi frame đang thiếu

Bất biến giữ nguyên `readerIndex` khi frame chưa đủ giúp tránh mất dữ liệu, nhưng đồng thời có nghĩa cumulation **phải giữ lại các byte đã nhận**. Với hàng nghìn connection bị chặn ở giữa frame, bộ nhớ giữ lại có thể lớn.

Ví dụ: 10.000 connection, mỗi connection đang chờ một frame tối đa 64 KiB và đã nhận 32 KiB:

\[
10.000 \times 32 \,\text{KiB} \approx 312{,}5 \,\text{MiB}
\]

Đây mới là dung lượng payload đang chờ, chưa tính header, metadata, buffer allocator, TLS, worker queue hay outbound responses.

Do đó cần thiết kế:

| Cơ chế | Mục tiêu |
| --- | --- |
| `maxFrameLength` / max payload length | Giới hạn byte của một frame |
| Frame assembly deadline | Không để một client giữ byte chưa hoàn tất quá lâu |
| Giới hạn connections/in-flight | Giới hạn tổng số trạng thái đang chờ |
| `Channel.isWritable()` và outbound watermarks | Quan sát áp lực dữ liệu ghi đang chờ |
| `setAutoRead(false)` có điều kiện | Tạm ngừng nhận thêm byte khi hệ thống quá tải |
| Metrics cumulation/timeout/memory | Phát hiện xu hướng giữ dữ liệu bất thường |

`Channel.isWritable()` là tín hiệu outbound, **không phản ánh trực tiếp** độ dài cumulation inbound. Cần metric khác để thấy việc một lượng lớn client đang gửi frame dở.

Đừng áp dụng `setAutoRead(false)` rồi quên bật lại; điều đó có thể khiến frame đang dở mãi không hoàn tất. Backpressure cần có logic khôi phục đọc và deadline riêng.

## 20. Ma trận kiểm thử cần có

| Đầu vào/tình huống | Kết quả mong đợi |
| --- | --- |
| 0–3 byte đầu của header 4 byte | Không phát frame; readerIndex không đổi |
| Header đủ, payload thiếu 1 byte | Không phát frame; readerIndex không đổi |
| Header + payload vừa đủ | Phát chính xác một frame, tiêu thụ đúng byte |
| Hai frame nối tiếp cùng một lần inbound | Phát hai frame đúng thứ tự |
| Header chia thành 1 + 1 + 2 byte | Không phát sớm; cuối cùng decode đúng |
| Payload chia thành rất nhiều mảnh nhỏ | Không nhầm fragment với message |
| length = 0 (nếu protocol cho phép) | Phát frame rỗng mà không kẹt decoder |
| length âm | Lỗi giao thức, không sử dụng length để cấp phát |
| length lớn hơn giới hạn | Từ chối trước khi giữ lượng dữ liệu lớn |
| length gần Integer.MAX_VALUE | Không tràn phép cộng header + length |
| Header endian không khớp | Bị phát hiện theo validation/limit |
| Unicode UTF-8 nhiều byte | Header theo byte length, không theo số ký tự |
| Frame chưa đủ rồi client đóng | Không phát payload dở; cleanup và lỗi theo policy |
| `readRetainedSlice()` output | Downstream dùng được và release đúng |
| Handler nghiệp vụ chuyển worker | Retain/copy; release khi success/failure/reject/close |
| 10.000 connection gửi frame chậm | Có deadline, limit memory và backpressure |
| TLS trước framing | Decoder chỉ nhận plaintext ứng dụng |
| UDP datagram thiếu payload | Reject hoặc reassembly cấp ứng dụng, không chờ như TCP |

### Đo chất lượng decoder trên socket thật

Sau khi unit test bằng `EmbeddedChannel`, integration test với server Netty thật nên:

1. Bind TCP server ở địa chỉ loopback và cổng tạm do hệ điều hành cấp (ví dụ `127.0.0.1:0`).
2. Dùng client gửi từng byte của header/payload, có pause điều khiển được giữa các lần gửi.
3. Gửi hai frame gộp và kiểm tra thứ tự response.
4. Đóng kết nối giữa frame, xác minh cleanup theo policy.
5. Tạo nhiều connection với payload lớn/chậm để kiểm tra memory budget và timeout.
6. Thử với TLS/transport thực tế nếu production dùng chúng.

**Không thiết kế test dựa trên giả định** “client gọi write ba lần thì server chắc chắn nhận đúng ba lần channelRead”. TCP và hệ điều hành có thể gộp/chia tùy thời điểm; test phải xác nhận **kết quả giải mã**, không xác nhận ranh giới socket read ngẫu nhiên.

## 21. Các lỗi thường gặp và cách sửa

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| `readInt()` trước khi xác nhận đủ payload | ReaderIndex qua header rồi return, mất đồng bộ | Dùng `getInt(readerIndex)` hoặc mark/reset |
| Check `capacity()` thay vì `readableBytes()` | Coi vùng chưa nhận là payload | Kiểm tra readable window |
| Check `readableBytes() >= length` quên header | Đọc payload sớm/nhầm byte | Tính header + payload trước khi consume |
| Dùng `getInt(0)` cho mọi frame | Đọc lại length của frame cũ | Luôn bắt đầu tại `readerIndex()` |
| Header length không giới hạn | Giữ byte vô hạn hoặc OOM | Validate min/max và overflow |
| Không kiểm tra length âm | Lỗi chỉ số, dùng kích thước bất hợp lệ | Reject frame invalid |
| Nhầm số ký tự với UTF-8 byte length | Message lệch ranh giới | Tính byte length sau encode |
| Dùng `readSlice()` phát xuống handler khác không retain | Output mất hiệu lực khi cumulation được release | `readRetainedSlice()` hoặc copy |
| Release thủ công buffer `in` của decoder | Double release hoặc corrupt cumulation | Để ByteToMessageDecoder quản lý |
| Dùng một decoder instance cho nhiều channel | Trộn state/cumulation | Tạo per-channel trong initializer |
| Dùng while chờ socket có thêm byte trong decode | Chặn EventLoop; có thể deadlock | Return ngay, đợi inbound event tiếp |
| Phát output mà không tiêu thụ byte | Lặp vô hạn/DecoderException | Mỗi frame xuất ra cần có tiến triển |
| Gắn `SslHandler` sai thứ tự | Decoder thấy ciphertext thay vì plaintext | SSL trước framing inbound |
| Xem ReaderIdle là frame deadline | Client gửi byte nhỏ có thể né idle | Thêm tổng deadline cho frame |
| Bỏ qua `channelInactive()` khi đang giữ buffer riêng | Leak retained view | Dọn đúng ownership khi close/handlerRemoved |
| Test chỉ một frame hoàn chỉnh | Không phát hiện lỗi phân mảnh | Test thiếu header/payload, multi-frame, malformed |
| Coi UDP giống TCP byte stream | Reassembly sai | Thiết kế theo datagram/fragment protocol |

## 22. Bài tập suy luận

**Tình huống:** server Netty dùng header 4 byte little-endian, payload UTF-8, tối đa 4096 byte. Một client gửi header chia làm hai đợt, sau đó payload mới đến một nửa rồi im lặng. Đồng thời, server đang xử lý hàng nghìn kết nối khác trên cùng `EventLoopGroup`.

1. **Khi chỉ có hai byte đầu header, `readerIndex` phải ra sao?** Giữ nguyên. Chưa đủ dữ liệu để đọc length.
2. **Khi đã đọc được header nhưng payload thiếu, có được gọi `readInt()` rồi return không?** Không, trừ khi đã `markReaderIndex()` và reset chính xác về đầu frame. Dùng `getInt(readerIndex)` theo byte order được thống nhất dễ an toàn hơn.
3. **Header là little-endian, nhưng decoder dùng mặc định big-endian, có thể xảy ra gì?** Độ dài bị hiểu sai, có thể bị từ chối nhầm hoặc chờ quá nhiều byte. Phải cấu hình byte order cho đồng nhất.
4. **Khi length = 4096, số byte cần có trước khi tiêu thụ là bao nhiêu?** Ít nhất 4100 byte: header 4 + payload 4096, nếu giao thức không có trailer.
5. **Có nên `Thread.sleep()` trong decode để đợi nửa payload còn lại?** Không. Trả quyền cho EventLoop; Netty gọi lại khi có bytes mới.
6. **Nếu client chỉ gửi 1 byte mỗi vài giây để né idle timeout, biện pháp nào hữu ích?** Deadline tổng cho một frame, giới hạn dung lượng, connection quota; không chỉ reader-idle timer.
7. **Nếu input đã chứa hai frame, decoder tự viết nên lấy một frame hay vòng lặp lấy tất cả?** Có thể xử lý một frame mỗi lời gọi và để ByteToMessageDecoder lặp khi có tiến triển; hoặc dùng vòng lặp có điều kiện chặt, tránh không tiến triển.
8. **Nếu payload được phát bằng `readSlice()` không retain, lỗi nào có thể xảy ra?** Downstream dùng vùng nhớ đã hết reference khi cumulation được dọn. Dùng retained slice/copy khi chuyển quyền.
9. **Nếu một frame được gửi qua TLS, có được lấy TLS record boundary làm frame ứng dụng không?** Không, trừ khi protocol ứng dụng quy định tương ứng. Decoder phải nhận plaintext qua SSL và tự framing.
10. **Khi đóng TCP connection với frame chưa hoàn tất, có nên phát phần byte còn lại như một request?** Thông thường không đối với length-prefix protocol; xử lý truncated frame và dọn tài nguyên theo policy.
11. **Nếu hai channel cùng dùng một EventLoop, có thể dùng chung một instance ByteToMessageDecoder không?** Không. Cumulation và state phải riêng theo channel.
12. **Một unit test chỉ kiểm tra decoder trả null khi thiếu byte đã đủ chưa?** Chưa. Phải kiểm tra readerIndex không đổi, sau khi thêm byte frame được decode đúng, và những frame kế tiếp không bị lệch.

### Checklist khi viết decoder mới

- [ ] Biết rõ wire format, length field, endian và payload length tính theo byte.
- [ ] Kiểm tra đủ header trước khi xem length.
- [ ] Validate length âm/quá lớn/tràn số trước khi chờ payload.
- [ ] Với frame hợp lệ còn thiếu, giữ nguyên `readerIndex` trước khi return.
- [ ] Chỉ tiêu thụ header và payload sau khi đã xác minh đủ cả frame.
- [ ] Không tiêu thụ byte của frame kế tiếp, kể cả hai frame đến cùng một lần read.
- [ ] Phát retained output và quản lý ownership, không release cumulation thủ công.
- [ ] Không block I/O EventLoop, không polling đợi socket có thêm byte.
- [ ] Giới hạn frame/connection/memory; có deadline khi client gửi cực chậm.
- [ ] Tạo decoder instance riêng cho từng channel.
- [ ] Chọn `LengthFieldBasedFrameDecoder` hoặc decoder có sẵn khi phù hợp.
- [ ] Kiểm thử incomplete header/payload, multi-frame, malformed length, close giữa frame.
- [ ] Bổ sung test socket/TLS thực cho behavior ngoài môi trường EmbeddedChannel.

**Ghi nhớ:** đối với decoder TCP kiểu length prefix, **chưa đủ byte thì chưa được tiêu thụ một phần frame**. Hãy *nhìn trước* bằng `getInt(readerIndex)`, hoặc đọc thăm dò và `resetReaderIndex()`, kiểm tra đủ **header + payload**, rồi mới `skipBytes()` và `readRetainedSlice()`. Bất biến nhỏ này giữ decoder đồng bộ khi TCP chia/gộp dữ liệu, giúp tránh mất frame, parse sai, leak ByteBuf và nghẽn EventLoop.
