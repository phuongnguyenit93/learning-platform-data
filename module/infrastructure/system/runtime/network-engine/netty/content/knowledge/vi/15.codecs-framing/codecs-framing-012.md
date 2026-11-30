# Giới hạn khung, dữ liệu sai và TooLongFrameException

TCP cung cấp **dòng byte**, không bảo đảm mỗi lần đọc tương ứng một request. Ứng dụng Netty cần một quy tắc framing để xác định ranh giới message. Frame decoder phải kiểm tra **kích thước tối đa**, xác thực length field, chờ khi dữ liệu chưa đủ và xử lý khi peer gửi frame quá lớn hoặc sai cấu trúc. Nếu tin trực tiếp length do client cung cấp, server có thể bị buộc giữ memory quá lớn hoặc giữ connection lâu để chờ payload không bao giờ đến.

`TooLongFrameException` là exception của Netty dùng khi frame vượt giới hạn mà decoder cho phép. Nó thường gặp với `LengthFieldBasedFrameDecoder`, `LineBasedFrameDecoder` và `DelimiterBasedFrameDecoder`. Cần phân biệt **frame quá lớn**, **frame sai cấu trúc**, **frame bị cắt cụt** và **lỗi nghiệp vụ**; mỗi loại có cách xử lý và ảnh hưởng đến khả năng đồng bộ stream khác nhau.

Bài thuộc chương **Codec và định khung** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Module hướng tới xây dựng client/server mạng bất đồng bộ với Netty, hiểu `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP; quản lý `ByteBuf`, reference counting, backpressure, TLS, kiểm thử `EmbeddedChannel` và tránh chặn event loop. Trọng tâm bài này là **giới hạn khung, dữ liệu sai và TooLongFrameException**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao TCP cần framing và vì sao một lần `channelRead` không đồng nghĩa một frame.
2. Phân biệt giới hạn **payload length** với `maxFrameLength` tính trên toàn frame.
3. Cấu hình `LengthFieldBasedFrameDecoder` đúng với offset, length-field width, adjustment và bytes cần strip.
4. Hiểu khác biệt giữa `failFast=true` và `failFast=false` khi frame vượt giới hạn.
5. Phân biệt `TooLongFrameException`, `CorruptedFrameException` và truncated frame.
6. Thiết kế chính sách khi dữ liệu sai: đóng Channel, ghi metric, giới hạn log và tránh parse tiếp stream đã mất đồng bộ.
7. Dùng `LineBasedFrameDecoder`/`DelimiterBasedFrameDecoder` an toàn với giới hạn chiều dài.
8. Viết decoder tùy chỉnh có kiểm tra unsigned length, overflow và EOF.
9. Kiểm thử boundary, oversized frame, header sai, payload dở và nhiều frame gộp bằng `EmbeddedChannel`.
10. Kết hợp frame limits với timeout, bounded queue, backpressure và TLS.

**Tiền đề:** `ByteBuf`, `readerIndex/writerIndex`, `ChannelPipeline`, `ByteToMessageDecoder` và TCP stream. Ví dụ dùng API Netty 4.x và JUnit 5.

## 2. TCP là byte stream, không phải message transport

Giả sử client gọi `write()` ba lần:

~~~text
write #1: [HEADER]
write #2: [PAYLOAD-A]
write #3: [PAYLOAD-B]
~~~

Server có thể nhận dữ liệu theo nhiều cách:

~~~text
channelRead #1: [HE]
channelRead #2: [ADER][PAY]
channelRead #3: [LOAD-A][PAYLOAD-B]
~~~

Hoặc cả ba lần ghi có thể được đọc cùng lúc:

~~~text
channelRead #1: [HEADER][PAYLOAD-A][PAYLOAD-B]
~~~

Không dùng số lần `channelRead` làm số request. Framing decoder phải dựa vào nội dung protocol: length prefix, delimiter, fixed-length record hoặc state machine cụ thể.

~~~mermaid
flowchart LR
    TCP["TCP byte stream"] --> Read["Các lần channelRead"]
    Read --> Acc["ByteToMessageDecoder cumulation"]
    Acc --> Frame["Frame boundary"]
    Frame --> App["Một hoặc nhiều message hoàn chỉnh"]
~~~

Một frame decoder phải chờ khi header/payload chưa đủ, xác thực length trước khi phát message, không tích lũy vô hạn dữ liệu do peer điều khiển và quyết định có thể bỏ frame hay phải đóng connection khi phát hiện lỗi.

## 3. Payload limit khác total frame limit

Một frame length-prefixed thường có dạng:

~~~text
[4-byte bodyLength][body bytes]
~~~

Giả sử payload tối đa là 64 KiB:

~~~text
MAX_PAYLOAD_BYTES = 65,536
HEADER_BYTES      = 4
MAX_FRAME_LENGTH  = 65,540
~~~

**`maxFrameLength` của `LengthFieldBasedFrameDecoder` tính toàn bộ frame**, bao gồm length field và những bytes nằm trước length field nếu có. Nó không mặc định chỉ tính payload.

| Khái niệm | Giá trị ví dụ | Ý nghĩa |
| --- | ---: | --- |
| `MAX_PAYLOAD_BYTES` | 65.536 | Payload body được phép |
| `HEADER_BYTES` | 4 | Length field |
| `MAX_FRAME_LENGTH` | 65.540 | Tổng header + payload |
| `initialBytesToStrip` | 4 | Bỏ header khỏi output |
| `readableBytes()` | Thay đổi | Bytes đã nhận và chưa tiêu thụ |

Nếu đặt `maxFrameLength=65536` trong ví dụ này, payload tối đa thực tế chỉ còn 65.532 byte vì header 4 byte cũng được tính. Điều đó có thể là chủ ý, nhưng phải được ghi rõ trong protocol.

### 3.1. Công thức LengthFieldBasedFrameDecoder

Các tham số chính:

- `lengthFieldOffset`: vị trí bắt đầu length field tính từ đầu frame.
- `lengthFieldLength`: số byte của length field.
- `lengthAdjustment`: điều chỉnh giá trị length đọc được để ra tổng chiều dài frame.
- `initialBytesToStrip`: số byte bỏ khỏi đầu frame khi phát output.
- `maxFrameLength`: giới hạn tổng frame.
- `failFast`: thời điểm báo `TooLongFrameException`.

Công thức tính tổng frame:

~~~text
lengthFieldEndOffset = lengthFieldOffset + lengthFieldLength

frameLength =
    lengthFieldValue
    + lengthAdjustment
    + lengthFieldEndOffset
~~~

Với `[4-byte bodyLength][body]`:

~~~text
lengthFieldOffset = 0
lengthFieldLength = 4
lengthAdjustment = 0
lengthFieldEndOffset = 4
frameLength = bodyLength + 4
initialBytesToStrip = 4
~~~

Với `[2-byte magic][4-byte bodyLength][body]`, nếu length chỉ đếm body:

~~~text
lengthFieldOffset = 2
lengthFieldLength = 4
lengthAdjustment = 0
lengthFieldEndOffset = 6
frameLength = bodyLength + 6
initialBytesToStrip = 6
~~~

Nếu length field đếm cả một phần header hoặc tính bytes theo sau field, phải điều chỉnh `lengthAdjustment` đúng theo wire format. Hãy vẽ byte layout và tính tổng frame trước khi chọn constructor.

## 4. Cấu hình LengthFieldBasedFrameDecoder

Protocol minh họa:

~~~text
+----------------------+-------------------------+
| 4-byte body length   | body (0..65536 bytes)    |
| big-endian unsigned  | raw payload              |
+----------------------+-------------------------+
~~~

Cấu hình:

~~~java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import java.nio.ByteOrder;

final int MAX_PAYLOAD_BYTES = 64 * 1024;
final int HEADER_BYTES = Integer.BYTES;
final int MAX_FRAME_LENGTH = HEADER_BYTES + MAX_PAYLOAD_BYTES;

LengthFieldBasedFrameDecoder frameDecoder =
    new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        MAX_FRAME_LENGTH,
        0,                  // lengthFieldOffset
        HEADER_BYTES,       // lengthFieldLength
        0,                  // lengthAdjustment
        HEADER_BYTES,       // initialBytesToStrip
        true                // failFast
    );
~~~

`maxFrameLength` bằng 65.540 byte. `initialBytesToStrip=4` khiến handler tiếp theo nhận **body בלבד**, không có length header. Nếu downstream cần header để audit hoặc xác minh, chọn strip phù hợp hoặc viết decoder riêng.

### 4.1. Thứ tự pipeline

~~~java
ch.pipeline()
    .addLast("frame", new LengthFieldBasedFrameDecoder(
        ByteOrder.BIG_ENDIAN,
        4 + 64 * 1024,
        0,
        4,
        0,
        4,
        true
    ))
    .addLast("decode", new StringDecoder(StandardCharsets.UTF_8))
    .addLast("business", new RequestHandler());
~~~

Inbound đi từ HEAD về TAIL: transport nhận bytes, frame decoder xác định message, payload decoder chuyển đổi nội dung, business handler xử lý message hoàn chỉnh.

Nếu protocol yêu cầu UTF-8 strict, không mặc định mọi decoder tiện ích đều có đúng malformed-input policy ứng dụng cần; có thể cần decoder riêng dùng `CharsetDecoder` với `CodingErrorAction.REPORT`.

### 4.2. Length field có thể mang ý nghĩa khác nhau

| Wire layout | Ý nghĩa length | Điều cần tính |
| --- | --- | --- |
| `[len][body]` | Chỉ body | Adjustment thường bằng 0 |
| `[len][body][crc]` | Body, CRC nằm ngoài length | Cộng độ dài CRC vào tổng frame |
| `[magic][len][body]` | Chỉ body | Offset và header end bao gồm magic |
| `[len includes header][body]` | Tổng frame | Điều chỉnh để không cộng header hai lần |
| `[fixed header][extension][body]` | Quy tắc riêng | Có thể cần custom decoder |

`initialBytesToStrip` chỉ thay đổi bytes output, **không sửa phép tính tổng frame**.

## 5. TooLongFrameException là gì?

`TooLongFrameException` báo rằng frame được khai báo hoặc phát hiện dài hơn giới hạn decoder cho phép. Với length-prefix, Netty có thể biết frame quá lớn ngay khi nhận đủ header, trước khi payload đến hết.

~~~text
MAX_FRAME_LENGTH = 8 bytes

Input:
  [00 00 00 05][A B C D E]
   4-byte length  5-byte body

Total frame = 9 bytes > 8
=> TooLongFrameException
~~~

Exception này khác lỗi cấu trúc và lỗi EOF:

| Loại lỗi | Ví dụ | Cách phân loại |
| --- | --- | --- |
| Frame vượt giới hạn | Body khai báo 1 MiB, giới hạn 64 KiB | `TooLongFrameException` |
| Length không hợp lệ theo cấu trúc | Adjusted frame length nhỏ hơn header tối thiểu | `CorruptedFrameException` |
| Header/payload bị cắt khi connection đóng | Nhận 2/4 byte header hoặc thiếu body | Truncated-frame policy |
| UTF-8 malformed | Payload có byte sequence sai | Decoder/codec exception |
| Business validation thất bại | Frame đúng nhưng sai quyền/trạng thái | Lỗi nghiệp vụ riêng |

**Không dùng `TooLongFrameException` cho mọi loại dữ liệu sai.** Phân loại đúng giúp metrics và chính sách đóng connection có ý nghĩa.

### 5.1. Có thể phát hiện oversized frame chỉ từ header

~~~text
t = 1: nhận [00 00 10 00]  // khai báo body 4096 byte
t = 2: decoder tính tổng frame
t = 3: tổng frame vượt maxFrameLength
t = 4: báo TooLongFrameException theo failFast policy
~~~

Server không cần đợi đủ payload để kết luận frame quá lớn. Cách decoder xử lý phần bytes còn lại phụ thuộc `failFast` và discard state.

## 6. failFast=true và failFast=false

`LengthFieldBasedFrameDecoder` hỗ trợ hai thời điểm báo lỗi:

| Cấu hình | Khi nào ném exception? | Xử lý oversized frame |
| --- | --- | --- |
| `failFast=true` | Ngay khi xác định frame vượt `maxFrameLength` | Báo lỗi sớm; decoder chuyển sang discard phần còn lại của frame |
| `failFast=false` | Sau khi bỏ qua toàn bộ oversized frame | Báo lỗi muộn hơn, sau khi discard hoàn tất |

### 6.1. failFast=true

Ưu điểm là server phát hiện vi phạm sớm và có thể đóng Channel ngay. Phù hợp khi protocol quy định **một frame quá lớn là lỗi nghiêm trọng và connection phải đóng**.

Exception sớm không có nghĩa toàn bộ frame đã bị đọc/loại khỏi stream. Nếu ứng dụng bắt exception nhưng tiếp tục sử dụng connection, cần hiểu decoder vẫn có thể đang discard phần còn lại của frame đó.

### 6.2. failFast=false

Decoder bỏ qua phần còn lại của oversized frame rồi mới báo lỗi. Điều này có thể giúp căn lại boundary cho frame tiếp theo nếu ứng dụng có chủ đích phục hồi.

Nhưng peer vẫn có thể khai báo frame rất lớn rồi gửi từng byte chậm. Decoder phải tiếp tục dành connection để discard. Vì vậy cần timeout, giới hạn connection và policy đóng phù hợp. **failFast=false không biến oversized frame thành an toàn**.

### 6.3. Chọn policy

- Protocol public và oversized frame là vi phạm: dùng `failFast=true`, ghi metric rồi đóng Channel.
- Protocol có cơ chế bỏ frame và tiếp tục: cân nhắc `failFast=false`, nhưng phải có timeout và kiểm thử resynchronization.
- Không bắt `TooLongFrameException` rồi bỏ qua chung chung.
- Không phản hồi lại toàn bộ payload lỗi; điều đó có thể gây amplification.
- Giới hạn log để tránh attacker tạo log flood.

## 7. Discard state và khả năng tiếp tục đọc

Giả sử max frame 8 byte, header 4 byte và body tối đa 4 byte. Client gửi frame body 5 byte rồi nối frame kế tiếp:

~~~text
[00 00 00 05][A B C D E][NEXT FRAME...]
~~~

Với `failFast=true`, exception có thể xuất hiện ngay sau header. Decoder còn phải discard phần body của frame quá lớn nếu connection tiếp tục hoạt động. Với `failFast=false`, exception được phát sau khi body đã bị bỏ qua.

Nếu exception handler đóng Channel, frame kế tiếp không được xử lý. Đây thường là policy đơn giản cho server public.

Nếu muốn giữ Channel mở, phải kiểm chứng:

1. Decoder đã discard chính xác bao nhiêu bytes?
2. Oversized frame đã được bỏ hoàn toàn chưa?
3. Exception xuất hiện trước hay sau discard?
4. Frame kế tiếp có nằm trong cùng ByteBuf input không?
5. Connection đóng giữa discard state thì cumulation được cleanup thế nào?

Không tự tìm một byte magic ngẫu nhiên trong payload để resync nếu protocol không định nghĩa cơ chế đó.

## 8. Delimiter-based framing cũng cần giới hạn

Với line protocol, delimiter có thể là `LF` hoặc `CRLF`. Nếu peer gửi dòng rất dài mà không bao giờ gửi delimiter, decoder phải tránh tích lũy vô hạn.

~~~java
import io.netty.handler.codec.LineBasedFrameDecoder;

LineBasedFrameDecoder lineDecoder =
    new LineBasedFrameDecoder(
        8 * 1024, // maxLength
        true,     // stripDelimiter
        true      // failFast
    );
~~~

- `maxLength` giới hạn độ dài line frame.
- `stripDelimiter` quyết định có bỏ delimiter khỏi output không.
- `failFast` quyết định báo lỗi ngay khi vượt giới hạn hay sau khi discard hết line.

Với delimiter tùy chỉnh:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.handler.codec.DelimiterBasedFrameDecoder;

DelimiterBasedFrameDecoder decoder =
    new DelimiterBasedFrameDecoder(
        8 * 1024,
        true,
        true,
        Unpooled.wrappedBuffer(new byte[]{'\r', '\n'}),
        Unpooled.wrappedBuffer(new byte[]{'\n'})
    );
~~~

Ví dụ minh họa nhiều delimiter; production phải chọn đúng delimiter protocol cho phép. Nếu chỉ chấp nhận `CRLF`, không tự thêm `LF` như một delimiter hợp lệ vì có thể làm thay đổi grammar. Quản lý delimiter buffers theo hợp đồng API và không tạo lại chúng ở mỗi request.

### 8.1. Delimiter không bao giờ xuất hiện

~~~text
Client gửi:
  "GET /path/..." + nhiều MB dữ liệu không có LF

Nếu không có maxLength:
  decoder tiếp tục giữ bytes chờ delimiter.

Nếu có maxLength:
  decoder nhận diện line quá dài
  -> TooLongFrameException theo failFast policy
~~~

Một line chưa kết thúc khi connection đóng là trường hợp truncated input. Ứng dụng cần quyết định có chấp nhận trailing line cuối không hay yêu cầu delimiter kết thúc rõ ràng.

## 9. Phân biệt dữ liệu sai và frame quá dài

### 9.1. TooLongFrameException

Dùng khi frame length vượt ngưỡng. Đây có thể là client lỗi, client dùng sai protocol version hoặc một hành vi cố tình tiêu thụ tài nguyên.

### 9.2. CorruptedFrameException

Dùng khi framing không thể được hiểu hợp lệ, ví dụ:

- Length field quá nhỏ so với header tối thiểu.
- Length adjustment làm tổng frame nhỏ hơn length-field end offset.
- `initialBytesToStrip` lớn hơn frame length.
- Magic/version/flags không hợp lệ trong custom decoder.
- Một trường length dùng encoding không đúng quy định.

### 9.3. Truncated frame

Ví dụ server cần `[4-byte length][5-byte body]` nhưng chỉ nhận:

~~~text
[00 00 00 05][A B]
channelInactive
~~~

Đây không phải frame vượt max. Nếu ứng dụng cần báo lỗi truncated tường minh, custom decoder có thể kiểm tra bytes còn lại ở `decodeLast`. Không mặc định mọi built-in decoder đều tạo exception riêng cho mọi kiểu EOF; kiểm tra semantics của Netty version và bổ sung policy khi cần.

## 10. Custom decoder: giới hạn length và phát hiện EOF

Ví dụ dùng fixed 4-byte unsigned length, payload tối đa 64 KiB. Decoder không tiến readerIndex khi thiếu dữ liệu, phát `readRetainedSlice` khi đủ và kiểm tra phần còn lại khi Channel kết thúc.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.ByteToMessageDecoder;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.TooLongFrameException;
import java.util.List;

public final class StrictLengthFrameDecoder
        extends ByteToMessageDecoder {

    private static final int HEADER_BYTES = Integer.BYTES;
    private static final int MAX_PAYLOAD_BYTES = 64 * 1024;

    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) {

        if (in.readableBytes() < HEADER_BYTES) {
            return;
        }

        long payloadLength = in.getUnsignedInt(in.readerIndex());
        if (payloadLength > MAX_PAYLOAD_BYTES) {
            throw new TooLongFrameException(
                "Payload exceeds " + MAX_PAYLOAD_BYTES
                    + ": " + payloadLength);
        }

        int bodyLength = (int) payloadLength;
        if (in.readableBytes() < HEADER_BYTES + bodyLength) {
            return;
        }

        in.skipBytes(HEADER_BYTES);
        ByteBuf frame = in.readRetainedSlice(bodyLength);
        out.add(frame);
    }

    @Override
    protected void decodeLast(
            ChannelHandlerContext ctx,
            ByteBuf in,
            List<Object> out) throws Exception {

        // Xử lý mọi frame hoàn chỉnh còn trong cumulation.
        while (in.isReadable()) {
            int oldReaderIndex = in.readerIndex();
            decode(ctx, in, out);
            if (in.readerIndex() == oldReaderIndex) {
                break; // Còn partial frame.
            }
        }

        if (in.isReadable()) {
            throw new CorruptedFrameException(
                "Connection closed with a truncated frame: "
                    + in.readableBytes() + " trailing bytes");
        }
    }
}
~~~

### 10.1. Vì sao đọc unsigned vào long?

`getInt` có thể diễn giải bit cao thành số âm Java. Protocol ở đây định nghĩa UInt32, nên `getUnsignedInt` trả về `long`. Decoder so sánh với max trước khi ép sang int hoặc tính kích thước body.

### 10.2. Vì sao decodeLast lặp decode?

Một lần nhận cuối có thể chứa frame hoàn chỉnh và một phần frame cuối. `decodeLast` gọi decode trong khi readerIndex còn tiến; khi không tiến thêm, bytes còn lại là partial frame và bị báo truncated.

Đây là policy minh họa: **đóng connection mà còn bytes chưa thành frame thì xem là truncated**. Nếu protocol cho phép trailer hoặc EOF marker, phải điều chỉnh theo grammar thực tế.

### 10.3. Không release cumulation

`in` trong `decode`/`decodeLast` do `ByteToMessageDecoder` quản lý. Không gọi `in.release()`. Frame được phát bằng `readRetainedSlice` có ownership riêng; handler downstream phải release hoặc forward đúng hợp đồng.

## 11. Xử lý exception trong pipeline

Một handler cuối pipeline có thể phân loại lỗi, ghi metric và đóng Channel:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.codec.TooLongFrameException;
import io.netty.handler.codec.CorruptedFrameException;

public final class ProtocolErrorHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {

        if (cause instanceof TooLongFrameException) {
            // Tăng metric protocol_frame_too_long.
            // Không log toàn bộ payload.
            ctx.close();
            return;
        }

        if (cause instanceof CorruptedFrameException) {
            // Tăng metric protocol_frame_corrupted.
            ctx.close();
            return;
        }

        ctx.close();
    }
}
~~~

Đây là policy đơn giản cho server public. Với protocol có phục hồi, phải định nghĩa loại lỗi nào có thể bỏ frame và tiếp tục. Không nuốt exception rồi parse tiếp stream khi boundary chưa chắc chắn.

### 11.1. Đóng Channel có giải phóng mọi ByteBuf không?

Netty quản lý các buffer nội bộ theo lifecycle của transport/pipeline. Tuy nhiên, buffer do ứng dụng retain hoặc giữ trong queue/task riêng vẫn cần cleanup:

- Retained views phải được release bởi owner.
- Async tasks phải được cancel/drain hoặc release khi không chạy.
- Outbound writes cần theo dõi future và ownership.
- Composite do ứng dụng tạo phải release đúng owner.
- Không tự release cumulation buffer của decoder.

## 12. Max frame length cần đi cùng timeout và backpressure

Max frame length chỉ giới hạn **một frame**, không giới hạn mọi tài nguyên:

| Cơ chế | Bảo vệ | Ví dụ |
| --- | --- | --- |
| Max frame length | Kích thước một frame | 64 KiB |
| Read/idle timeout | Client gửi frame dở quá lâu | Header có nhưng body không đến |
| Connection limit | Tổng connection giữ state | Concurrent channels |
| In-flight limit | Request đang xử lý | 100 request/Channel |
| Bounded executor queue | Công việc đang chờ | Queue có capacity |
| Outbound watermarks | Bytes chờ ghi | `WriteBufferWaterMark` |
| Rate limit | Tần suất request | Requests/second/client |

### 12.1. Partial-frame client

Một client có thể khai báo frame hợp lệ 64 KiB rồi gửi một byte mỗi vài giây. Nó không vượt max length nhưng giữ connection và cumulation lâu. Cần timeout phù hợp với kích thước/tốc độ hợp lệ, quota theo client và cleanup khi hết hạn.

### 12.2. Slow consumer outbound

Server nhận frame nhỏ hợp lệ nhưng tạo response nhanh hơn client tiêu thụ. Theo dõi `Channel.isWritable()`, `channelWritabilityChanged()` và `WriteBufferWaterMark`. Khi Channel không writable, giảm hoặc tạm dừng producer; không spin-wait hoặc chặn EventLoop.

### 12.3. AUTO_READ

Có thể dùng `AUTO_READ=false` để điều tiết inbound, nhưng phải có đường resume gọi `read()` khi queue giảm. Nếu chỉ dừng đọc mà không resume, một frame dở có thể khiến ứng dụng đứng. Max frame length và backpressure là hai lớp kiểm soát bổ sung.

## 13. TLS và UDP không xóa bỏ frame limits

Với TCP/TLS, `SslHandler` giải mã ciphertext thành plaintext trước frame decoder:

~~~text
Inbound:
socket ciphertext
  -> SslHandler
  -> LengthFieldBasedFrameDecoder
  -> payload decoder
  -> business

Outbound:
business
  -> payload encoder
  -> frame encoder
  -> SslHandler
  -> socket ciphertext
~~~

TLS bảo vệ tính bí mật/toàn vẹn nhưng không ngăn client được xác thực gửi frame cực lớn hoặc frame dở. Giới hạn frame ứng dụng phải áp dụng **sau TLS decryption**; TLS handshake/record cũng cần timeout và giới hạn phù hợp.

Với UDP, message thường là `DatagramPacket` có ranh giới datagram riêng. Một datagram quá lớn hoặc payload sai vẫn phải được kiểm tra, nhưng không áp dụng máy móc `ByteToMessageDecoder` dành cho TCP stream vào pipeline nhận `DatagramPacket`. Nếu một datagram chứa nhiều record, decoder phải hiểu cấu trúc bên trong và giới hạn tổng bytes/số record.

## 14. Kiểm thử bằng EmbeddedChannel

Test nên bao phủ boundary, oversized frame, header phân mảnh, body phân mảnh, nhiều frame gộp và EOF giữa frame.

### 14.1. Test LengthFieldBasedFrameDecoder

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.TooLongFrameException;
import java.nio.ByteOrder;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class FrameLimitTest {

    private static final int MAX_FRAME = 8;

    private static LengthFieldBasedFrameDecoder decoder() {
        return new LengthFieldBasedFrameDecoder(
            ByteOrder.BIG_ENDIAN, MAX_FRAME,
            0, 4, 0, 4, true);
    }

    @Test
    void acceptsFrameExactlyAtLimit() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            ByteBuf input = Unpooled.buffer()
                .writeInt(4)
                .writeBytes(new byte[]{1, 2, 3, 4});

            assertTrue(ch.writeInbound(input));
            ByteBuf body = ch.readInbound();
            assertNotNull(body);
            try {
                assertEquals(4, body.readableBytes());
                assertEquals(1, body.getUnsignedByte(0));
                assertEquals(4, body.getUnsignedByte(3));
            } finally {
                body.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void reportsTooLongAsSoonAsLengthIsKnown() {
        AtomicReference<Throwable> observed = new AtomicReference<>();
        EmbeddedChannel ch = new EmbeddedChannel(
            decoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    observed.set(cause);
                }
            });

        try {
            // 4-byte header + declared 5-byte body = 9 > 8.
            ch.writeInbound(Unpooled.buffer(4).writeInt(5));
            assertNotNull(observed.get());
            assertTrue(observed.get() instanceof TooLongFrameException);
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void accumulatesFragmentedHeaderAndBody() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 0})));
            assertNull(ch.readInbound());

            assertFalse(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{0, 3, 10})));
            assertNull(ch.readInbound());

            assertTrue(ch.writeInbound(
                Unpooled.wrappedBuffer(new byte[]{20, 30})));

            ByteBuf body = ch.readInbound();
            assertNotNull(body);
            try {
                assertEquals(10, body.readUnsignedByte());
                assertEquals(20, body.readUnsignedByte());
                assertEquals(30, body.readUnsignedByte());
            } finally {
                body.release();
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }

    @Test
    void multipleFramesInOneInputProduceMultipleBodies() {
        EmbeddedChannel ch = new EmbeddedChannel(decoder());
        try {
            ByteBuf input = Unpooled.buffer()
                .writeInt(2).writeBytes(new byte[]{1, 2})
                .writeInt(1).writeByte(9);

            assertTrue(ch.writeInbound(input));
            ByteBuf first = ch.readInbound();
            ByteBuf second = ch.readInbound();
            assertNotNull(first);
            assertNotNull(second);

            try {
                assertEquals(1, first.readUnsignedByte());
                assertEquals(2, first.readUnsignedByte());
                assertEquals(9, second.readUnsignedByte());
            } finally {
                first.release();
                second.release();
            }
            assertNull(ch.readInbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
~~~

Exception handler đặt sau decoder để bắt exception được pipeline truyền tới. Handler test không đóng Channel nhằm quan sát lỗi; production thường đóng Channel khi frame violation.

### 14.2. Test failFast=false

Có thể bổ sung test để chứng minh decoder chỉ báo lỗi sau khi discard hết oversized frame:

1. Dùng cùng max frame và `failFast=false`.
2. Gửi header khai báo body quá giới hạn.
3. Gửi một phần body; xác nhận exception chưa xuất hiện.
4. Gửi phần body còn lại; xác nhận `TooLongFrameException` xuất hiện.
5. Nếu policy cho phép tiếp tục, gửi frame hợp lệ tiếp theo và xác minh boundary đã được khôi phục.

Hành vi cần được kiểm tra trên đúng Netty version và cấu hình. Nếu production policy đóng Channel ngay khi exception, không cần phục hồi frame tiếp theo.

### 14.3. Test truncated frame với custom decoder

Với `StrictLengthFrameDecoder` ở mục 10:

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.CorruptedFrameException;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class TruncatedFrameTest {
    @Test
    void reportsPartialBodyWhenChannelFinishes() {
        AtomicReference<Throwable> observed = new AtomicReference<>();
        EmbeddedChannel ch = new EmbeddedChannel(
            new StrictLengthFrameDecoder(),
            new ChannelInboundHandlerAdapter() {
                @Override
                public void exceptionCaught(
                        ChannelHandlerContext ctx, Throwable cause) {
                    observed.set(cause);
                }
            });

        ch.writeInbound(Unpooled.buffer()
            .writeInt(5)
            .writeBytes(new byte[]{1, 2}));

        assertNull(ch.readInbound());
        ch.finish();

        assertNotNull(observed.get());
        assertTrue(observed.get() instanceof CorruptedFrameException);
    }
}
~~~

Test này xác minh policy EOF của **custom decoder**. Với decoder built-in, kiểm tra semantics cụ thể và bổ sung logic riêng nếu ứng dụng cần phân biệt truncated frame.

### 14.4. Ownership trong test

- Input ByteBuf đã chuyển cho `writeInbound` không được test release lần nữa.
- Output ByteBuf lấy qua `readInbound` thuộc trách nhiệm test; release trong `finally`.
- `finishAndReleaseAll()` dọn message còn trong queue, không thay thế release output đã lấy ra.
- Không assert leak detector log bằng `System.gc()`/`Thread.sleep()`; assert refCnt/ownership trực tiếp.
- Exception handler trong test chỉ thu lỗi để assertion, không nhất thiết phản ánh policy production.

## 15. Các lỗi triển khai phổ biến

| Triệu chứng | Nguyên nhân | Cách khắc phục |
| --- | --- | --- |
| Payload đúng giới hạn nhưng bị TooLongFrameException | `maxFrameLength` quên cộng header | Tính tổng frame theo công thức |
| Server chờ body rất lớn | Không giới hạn length hoặc kiểm tra sau cấp phát | Kiểm tra max ngay khi header đủ |
| Output vẫn chứa header | `initialBytesToStrip` sai | Xác định bytes output cần giữ |
| Frame bị cắt mất CRC | `lengthAdjustment` không tính trailer | Đặc tả tổng frame và adjustment |
| Exception đến ngay sau header | `failFast=true` | Hành vi dự kiến |
| Exception chỉ đến sau discard | `failFast=false` | Hiểu discard state và timeout |
| Dòng không delimiter làm memory tăng | Thiếu maxLength | Dùng line/delimiter decoder có giới hạn |
| UInt32 bị thành int âm | Ép kiểu signed quá sớm | Đọc unsigned vào long và giới hạn |
| EOF giữa frame bị bỏ qua | Thiếu truncated policy | Kiểm tra decodeLast nếu cần |
| Parse tiếp sau malformed frame và lệch stream | Bỏ qua lỗi không có resync contract | Đóng Channel hoặc định nghĩa resync |
| Log flood từ client lỗi | Log mọi exception/payload | Metric và rate-limited log |
| Connection giữ partial body lâu | Chỉ có max size, thiếu timeout | Read/idle timeout và quota |
| Queue đầy dù frame nhỏ | Chỉ giới hạn từng frame | In-flight limit, bounded queue, backpressure |
| Double-release trong test | Không rõ owner output ByteBuf | Release output trong finally |

## 16. Chính sách lỗi cho server production

Một policy thực dụng:

1. **TooLongFrameException:** tăng metric, log metadata tối thiểu và đóng Channel.
2. **CorruptedFrameException:** tăng metric riêng và đóng Channel vì stream có thể mất đồng bộ.
3. **Truncated frame:** ghi nhận client disconnect/truncated input và cleanup tài nguyên liên quan.
4. **Business validation error:** nếu framing còn nguyên, trả response nghiệp vụ và giữ Channel nếu protocol cho phép.
5. **Transport exception:** xử lý theo nguyên nhân reset, timeout, TLS failure và dọn request/task in-flight.

Không gửi stack trace đầy đủ cho mọi client vi phạm. Không ghi payload, credential hoặc PII. Dùng metric phân loại và log có sampling để giảm nguy cơ log flood.

### 16.1. Khi nào có thể tiếp tục connection?

Chỉ tiếp tục khi decoder có thể chứng minh **frame boundary đã được khôi phục** và protocol định nghĩa cách bỏ frame. Với `failFast=false`, decoder có thể discard oversized frame rồi mới báo lỗi; policy ứng dụng vẫn phải quyết định tiếp tục hay đóng. Với header hỏng khiến không biết frame tiếp theo bắt đầu ở đâu, đóng Channel thường an toàn hơn.

## 17. Checklist review frame decoder

- [ ] Protocol định nghĩa frame header, payload, trailer/checksum và length semantics.
- [ ] `maxFrameLength` tính toàn frame, không nhầm với payload limit.
- [ ] `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment` và `initialBytesToStrip` được tính từ byte layout.
- [ ] Length unsigned được đọc bằng kiểu đủ rộng và kiểm tra trước khi ép/cấp phát.
- [ ] Có max length cho line/delimiter-based frames.
- [ ] `failFast` được chọn theo policy discard/close có chủ ý.
- [ ] TooLongFrameException và CorruptedFrameException được phân loại.
- [ ] Có policy truncated frame/EOF nếu protocol yêu cầu.
- [ ] Dữ liệu chưa đủ không làm readerIndex tiến sai và không block EventLoop.
- [ ] Exception handler đóng Channel khi stream không thể phục hồi.
- [ ] Không log payload hoặc tạo log flood từ client lỗi.
- [ ] Có timeout cho client giữ partial frame quá lâu.
- [ ] Có giới hạn connection, in-flight request và bounded queue.
- [ ] Input/output ByteBuf được release đúng ownership.
- [ ] Test boundary, oversized, split/coalesce, EOF và failFast behavior.
- [ ] Với TLS/UDP, decoder nằm đúng tầng và nhận đúng message type.

## 18. Bài tập thực hành

**Bài A — tính maxFrameLength.** Protocol có 2 byte magic, 4 byte length chỉ đếm body, body tối đa 32 KiB và 4 byte CRC. Tính `lengthFieldOffset`, `lengthFieldLength`, `lengthAdjustment`, `initialBytesToStrip` và `maxFrameLength`. Vẽ frame trước khi chọn constructor.

**Bài B — failFast.** Với max frame 8 byte, header 4 byte và body khai báo 5 byte, mô tả chuỗi sự kiện của failFast=true và false. Khi nào server có thể bỏ frame rồi tiếp tục? Cần timeout nào?

**Bài C — EOF.** Client gửi length=10 và 3 byte body rồi đóng socket. Giải thích vì sao đây là truncated frame chứ không phải TooLongFrameException. Viết custom `decodeLast` để báo lỗi.

**Bài D — delimiter.** Dùng `LineBasedFrameDecoder` với max 1024 bytes và stripDelimiter=true. Kiểm tra dòng đúng giới hạn, dòng dài hơn và dòng không gửi LF.

**Bài E — overflow.** Gửi UInt32 header có bit cao khiến Java signed int âm. So sánh `getInt` và `getUnsignedInt`; vì sao phải giới hạn trước khi ép kiểu?

**Bài F — pipeline.** Lắp frame decoder, strict UTF-8 decoder và business handler. Payload UTF-8 malformed nhưng length hợp lệ nên được phân loại thế nào? Channel có tiếp tục được không?

**Bài G — backpressure.** Server nhận frame tối đa 64 KiB nhưng client gửi hàng nghìn frame nhỏ khi backend chậm. Thiết kế giới hạn in-flight, queue, read pause/resume và outbound watermarks.

**Bài H — kiểm thử.** Viết EmbeddedChannel tests cho boundary, oversized, header/body phân mảnh, hai frame gộp, truncated EOF và failFast=false. Release mọi ByteBuf output.

## 19. Tài liệu tham khảo

- [Netty LengthFieldBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html) — offset, length, adjustment, strip, max frame và failFast.
- [Netty TooLongFrameException API](https://netty.io/4.1/api/io/netty/handler/codec/TooLongFrameException.html) — frame vượt giới hạn.
- [Netty CorruptedFrameException API](https://netty.io/4.1/api/io/netty/handler/codec/CorruptedFrameException.html) — frame sai cấu trúc.
- [Netty LineBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html) — giới hạn line frame.
- [Netty DelimiterBasedFrameDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/DelimiterBasedFrameDecoder.html) — delimiter framing và max length.
- [Netty ByteToMessageDecoder API](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html) — cumulation, decode và decodeLast.
- [Netty EmbeddedChannel API](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html) — kiểm thử codec/handler.
- [Netty Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html) — ownership ByteBuf.
- [Java ByteBuffer API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/nio/ByteBuffer.html) — đọc/ghi bytes và giới hạn buffer.

**Kết luận:** Frame decoder phải **giới hạn tổng frame, xác thực length trước khi giữ payload, chờ dữ liệu chưa đủ và phân loại đúng lỗi**. `TooLongFrameException` báo frame vượt ngưỡng; `CorruptedFrameException` báo cấu trúc không hợp lệ; truncated frame cần policy EOF rõ ràng. Kết hợp frame limits với timeout, connection quota, backpressure và test boundary bằng `EmbeddedChannel` để bảo vệ server trước cả client lỗi lẫn client cố tình tiêu thụ tài nguyên. Ví dụ minh họa API Netty 4.x; Content QA chuyên môn và kiểm thử tích hợp thực tế thuộc các bước tiếp theo của quy trình.
