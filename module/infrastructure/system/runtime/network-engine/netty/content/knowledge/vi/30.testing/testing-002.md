# Đưa dữ liệu inbound và kiểm tra thông điệp đã giải mã

Khi kiểm thử một pipeline Netty, điều cần xác nhận là dữ liệu byte đi qua đúng các handler và tạo ra đúng thông điệp mà tầng ứng dụng mong đợi. Một lần đọc từ TCP có thể chỉ chứa một phần frame, cũng có thể chứa nhiều frame nối tiếp nhau. Vì vậy, kiểm thử chỉ với một buffer chứa trọn một thông điệp chưa đủ để chứng minh decoder hoạt động đúng.

Bài này sử dụng `EmbeddedChannel` để đưa dữ liệu inbound trực tiếp vào pipeline trong bộ nhớ. Ví dụ xây dựng một giao thức đơn giản có trường độ dài 4 byte ở đầu frame, sau đó giải mã phần nội dung UTF-8 thành đối tượng `Command`. Các bài kiểm thử xác nhận trường hợp frame đầy đủ, frame bị phân mảnh và nhiều frame được gộp trong cùng một buffer.

## 1. Dữ liệu inbound đi qua pipeline như thế nào?

Với một kết nối TCP, ứng dụng nhận được một luồng byte. TCP không giữ ranh giới thông điệp của tầng ứng dụng. Nếu phía gửi ghi một thông điệp thành một lần, phía nhận vẫn có thể đọc thành nhiều phần. Ngược lại, nhiều lần ghi ở phía gửi có thể được gom vào một lần đọc ở phía nhận.

Netty xử lý việc này bằng pipeline. Các handler inbound nhận sự kiện theo thứ tự chúng được thêm vào pipeline, từ đầu đến cuối:

```text
writeInbound(ByteBuf)
        |
        v
LengthFieldBasedFrameDecoder
        |
        v
CommandDecoder
        |
        v
inbound message queue
        |
        v
readInbound() -> Command
```

Trong ví dụ:

- Bốn byte đầu frame biểu diễn độ dài phần nội dung, theo thứ tự byte big-endian.
- Phần nội dung là chuỗi UTF-8, ví dụ `PING:42`.
- `LengthFieldBasedFrameDecoder` chờ đủ byte, tách frame và loại bỏ trường độ dài.
- `CommandDecoder` chuyển phần nội dung còn lại thành một đối tượng `Command`.

Một lần gọi `writeInbound()` có thể chưa tạo ra thông điệp nào nếu decoder mới nhận được một phần frame. Một lần gọi khác có thể làm decoder tạo ra một hoặc nhiều thông điệp.

## 2. Dùng EmbeddedChannel để kiểm thử inbound

`EmbeddedChannel` tạo một channel trong bộ nhớ với pipeline Netty thực. Nó cho phép kiểm thử handler và codec mà không cần mở socket hoặc khởi động server.

Các thao tác thường dùng:

| API | Mục đích |
|---|---|
| `new EmbeddedChannel(handler...)` | Tạo channel và cài các handler theo thứ tự inbound |
| `writeInbound(message...)` | Đưa message vào đầu inbound pipeline |
| `readInbound()` | Lấy message mà pipeline đã chuyển tới inbound queue |
| `finish()` | Kết thúc channel và xử lý các sự kiện đóng |
| `finishAndReleaseAll()` | Kết thúc channel và giải phóng message còn nằm trong queue |
| `checkException()` | Kiểm tra exception chưa được xử lý mà channel ghi nhận |
| `runPendingTasks()` | Chạy các task đang chờ trong event loop của channel |
| `runScheduledPendingTasks()` | Chạy các scheduled task đã đến hạn |

`writeInbound()` trả về `true` khi có message được chuyển tới inbound queue của `EmbeddedChannel`; trả về `false` thường có nghĩa pipeline chưa tạo ra message để đọc. Giá trị này hữu ích để kiểm tra decoder có đang chờ thêm dữ liệu hay không, nhưng bài kiểm thử vẫn cần đọc message và xác nhận nội dung thực tế.

Nếu một handler nghiệp vụ ở cuối pipeline đã tiêu thụ message, inbound queue có thể không còn message để đọc. Khi đó hãy kiểm tra kết quả quan sát được của handler, chẳng hạn danh sách message đã nhận, lời gọi collaborator hoặc trạng thái nghiệp vụ.

## 3. Xây dựng pipeline mẫu

Ví dụ dưới đây dùng giao thức có cấu trúc:

```text
+----------------------+--------------------------+
| Length (4 bytes)     | Payload (Length bytes)   |
+----------------------+--------------------------+
| 00 00 00 07          | P I N G : 4 2             |
+----------------------+--------------------------+
```

Giá trị độ dài là số byte của payload, không bao gồm bốn byte trường độ dài. Với payload `PING:42`, độ dài là 7.

Cấu hình `LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4)` có ý nghĩa:

- `maxFrameLength = 1024`: giới hạn tổng độ dài frame, gồm cả trường độ dài.
- `lengthFieldOffset = 0`: trường độ dài bắt đầu tại byte đầu tiên.
- `lengthFieldLength = 4`: trường độ dài chiếm bốn byte.
- `lengthAdjustment = 0`: không cần điều chỉnh thêm vào giá trị độ dài.
- `initialBytesToStrip = 4`: bỏ bốn byte header trước khi chuyển frame cho handler tiếp theo.

Handler thứ hai chuyển payload thành đối tượng miền:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelHandlerContext;
import io.netty.handler.codec.CorruptedFrameException;
import io.netty.handler.codec.MessageToMessageDecoder;

import java.nio.charset.StandardCharsets;
import java.util.List;

final class Command {
    private final String operation;
    private final String requestId;

    Command(String operation, String requestId) {
        this.operation = operation;
        this.requestId = requestId;
    }

    String operation() {
        return operation;
    }

    String requestId() {
        return requestId;
    }
}

final class CommandDecoder extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(
            ChannelHandlerContext ctx,
            ByteBuf frame,
            List<Object> out) {

        String body = frame.toString(StandardCharsets.UTF_8);
        int separator = body.indexOf(':');

        if (separator <= 0 || separator == body.length() - 1) {
            throw new CorruptedFrameException(
                    "Command payload must contain an operation and request id");
        }

        String operation = body.substring(0, separator);
        String requestId = body.substring(separator + 1);
        out.add(new Command(operation, requestId));
    }
}
```

`MessageToMessageDecoder` phù hợp khi một message đầu vào được chuyển thành một hoặc nhiều message đầu ra. Với kiểu decoder này, Netty tự giải phóng message đầu vào sau khi `decode()` hoàn tất. Đối tượng `Command` đầu ra là POJO thông thường nên không có reference count.

Trong ứng dụng thực tế, hãy đặt hai handler vào đúng thứ tự: frame decoder trước, message decoder sau. Nếu đảo thứ tự, `CommandDecoder` sẽ nhận cả header độ dài và có thể diễn giải sai payload.

## 4. Viết kiểm thử với JUnit 5

Các bài kiểm thử sau có thể đặt trong source set test. Hai handler mẫu có thể nằm trong cùng file kiểm thử để minh họa; trong ứng dụng, hãy đặt chúng ở package production phù hợp.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class CommandDecoderTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
                new CommandDecoder()
        );
    }

    private static ByteBuf frame(String body) {
        ByteBuf buffer = Unpooled.buffer();
        appendFrame(buffer, body);
        return buffer;
    }

    private static void appendFrame(ByteBuf target, String body) {
        byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        target.writeInt(payload.length);
        target.writeBytes(payload);
    }

    @Test
    void decodesOneCompleteFrame() {
        EmbeddedChannel channel = newChannel();

        try {
            assertTrue(channel.writeInbound(frame("PING:42")));

            Command command = channel.readInbound();
            assertNotNull(command);
            assertEquals("PING", command.operation());
            assertEquals("42", command.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void waitsUntilFragmentedFrameIsComplete() {
        EmbeddedChannel channel = newChannel();

        try {
            // Header khai báo payload dài 7 byte, nhưng hiện mới có "PI".
            ByteBuf firstPart = Unpooled.buffer();
            firstPart.writeInt(7);
            firstPart.writeBytes("PI".getBytes(StandardCharsets.UTF_8));

            assertFalse(channel.writeInbound(firstPart));
            assertNull(channel.readInbound());

            // Phần còn lại hoàn tất payload "PING:42".
            ByteBuf secondPart = Unpooled.wrappedBuffer(
                    "NG:42".getBytes(StandardCharsets.UTF_8)
            );

            assertTrue(channel.writeInbound(secondPart));

            Command command = channel.readInbound();
            assertNotNull(command);
            assertEquals("PING", command.operation());
            assertEquals("42", command.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void decodesMultipleFramesFromOneInboundBuffer() {
        EmbeddedChannel channel = newChannel();

        try {
            ByteBuf combined = Unpooled.buffer();
            appendFrame(combined, "PING:1");
            appendFrame(combined, "PONG:2");

            assertTrue(channel.writeInbound(combined));

            Command first = channel.readInbound();
            Command second = channel.readInbound();

            assertNotNull(first);
            assertNotNull(second);
            assertEquals("PING", first.operation());
            assertEquals("1", first.requestId());
            assertEquals("PONG", second.operation());
            assertEquals("2", second.requestId());
            assertNull(channel.readInbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Ba kiểm thử trên xác nhận ba hành vi quan trọng:

1. **Frame đầy đủ:** pipeline phát ra đúng một `Command` với các trường chính xác.
2. **Frame phân mảnh:** decoder giữ phần dữ liệu chưa đủ, không phát message sớm; khi nhận phần còn lại, decoder mới phát ra `Command`.
3. **Nhiều frame trong một buffer:** decoder tách từng frame và phát ra hai message theo đúng thứ tự.

Trong kiểm thử phân mảnh, payload có bảy byte. Phần đầu chứa header và hai byte `PI`; phần sau chứa năm byte còn lại `NG:42`. Đây là cách mô phỏng việc ranh giới lần đọc TCP không trùng với ranh giới frame của giao thức.

## 5. Mở rộng bộ trường hợp kiểm thử

Một bộ kiểm thử decoder đáng tin cậy nên bao phủ các tình huống biên của giao thức. Có thể bổ sung các trường hợp sau vào cùng pipeline:

| Trường hợp | Dữ liệu đưa vào | Điều cần xác nhận |
|---|---|---|
| Header bị phân mảnh | Gửi lần lượt từng phần của bốn byte độ dài | Decoder không đọc độ dài khi header chưa đủ |
| Payload bị phân mảnh | Header đầy đủ, payload đến thành nhiều phần | Không phát message trước khi đủ payload |
| Hai frame liền nhau | Một buffer chứa hai frame hoàn chỉnh | Nhận đủ hai message và đúng thứ tự |
| Frame quá lớn | Trường độ dài vượt giới hạn cấu hình | Decoder từ chối frame, thường bằng `TooLongFrameException` |
| Payload sai định dạng | Frame hợp lệ nhưng payload thiếu dấu phân cách hoặc sai cấu trúc | Decoder phát lỗi giao thức phù hợp |
| Frame rỗng | Độ dài payload bằng 0 | Hành vi tuân theo quy ước giao thức đã định nghĩa |
| Dữ liệu thừa cuối buffer | Một frame hoàn chỉnh theo sau bởi một phần frame khác | Phát frame hoàn chỉnh và giữ phần còn lại để chờ |
| Đóng channel khi còn dữ liệu dở dang | Đưa vào một phần frame rồi kết thúc channel | Hành vi khi đóng được xác định rõ, không làm rò rỉ buffer |

Với frame quá lớn, hãy kiểm tra giới hạn ở tầng framing trước khi cấp phát hoặc tích lũy payload lớn. Với payload sai định dạng, nên phân biệt lỗi cấu trúc frame với lỗi nội dung ứng dụng: frame decoder chịu trách nhiệm ranh giới và độ dài; message decoder chịu trách nhiệm cú pháp thông điệp.

Nếu handler có xử lý `exceptionCaught()`, hãy kiểm tra cả đường đi của lỗi. Một handler có thể ghi nhận lỗi và không truyền tiếp exception; trong trường hợp đó, bài kiểm thử cần xác nhận trạng thái lỗi mà handler công bố. Nếu exception không được xử lý, dùng `assertThrows` quanh `writeInbound()` hoặc gọi `checkException()` để xác nhận lỗi được EmbeddedChannel ghi nhận.

## 6. Kiểm tra handler nghiệp vụ nhận đúng message

Khi pipeline có handler nghiệp vụ ở cuối, handler đó thường tiêu thụ message nên message không còn xuất hiện trong kết quả `readInbound()`. Hãy gắn một handler quan sát trong kiểm thử để thu thập các message đã nhận:

```java
import io.netty.channel.ChannelHandlerContext;

final class RecordingCommandHandler
        extends io.netty.channel.SimpleChannelInboundHandler<Command> {

    private final java.util.List<Command> received =
            new java.util.ArrayList<>();

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Command command) {
        received.add(command);
    }

    java.util.List<Command> received() {
        return received;
    }
}
```

Tạo channel với thứ tự `LengthFieldBasedFrameDecoder`, `CommandDecoder`, rồi `RecordingCommandHandler`. Sau khi gọi `writeInbound(frame("PING:42"))`, kiểm tra danh sách `received()` có đúng một phần tử và các trường của phần tử đó chính xác. Cách này kiểm tra cả đường đi từ byte đầu vào tới handler nghiệp vụ.

Handler ghi nhận trong ví dụ chỉ phục vụ kiểm thử. Không dùng một instance handler có trạng thái dùng chung cho nhiều channel trong ứng dụng nếu handler đó không được thiết kế để chia sẻ. Mỗi channel nên có state riêng hoặc dùng handler stateless có chủ đích.

## 7. Quản lý ByteBuf và vòng đời EmbeddedChannel

Kiểm thử pipeline cũng phải tuân thủ quy tắc sở hữu message của Netty.

- Khi truyền một `ByteBuf` vào `writeInbound()`, hãy xem quyền sở hữu đã được chuyển cho pipeline. Không gọi `release()` lần nữa trên cùng buffer sau khi đã chuyển vào channel.
- `ByteToMessageDecoder` quản lý buffer tích lũy khi nhận dữ liệu phân mảnh. Không tự giải phóng buffer đầu vào trong handler kế thừa decoder trừ khi hợp đồng API yêu cầu rõ điều đó.
- `MessageToMessageDecoder` giải phóng message đầu vào sau khi decode. Message được thêm vào danh sách đầu ra được chuyển tiếp cho handler kế tiếp.
- Nếu `readInbound()` trả về một `ByteBuf` hoặc một đối tượng có reference count, quyền sở hữu message đó chuyển sang mã kiểm thử. Hãy giải phóng nó bằng `ReferenceCountUtil.release(message)` trong khối `finally`.
- `finishAndReleaseAll()` giải phóng message còn nằm trong queue của channel. Nó không thể giải phóng một message mà bài kiểm thử đã lấy ra bằng `readInbound()` và đang giữ.

Các ví dụ ở trên đọc ra đối tượng `Command` không có reference count, nhưng vẫn gọi `finishAndReleaseAll()` trong `finally` để dọn dẹp channel và mọi message còn sót lại nếu assertion thất bại.

Không nên kiểm thử bằng cách đọc `refCnt()` của mọi buffer nội bộ decoder. Hãy kiểm tra quyền sở hữu tại ranh giới mà mã của bạn kiểm soát: buffer được chuyển vào channel, message được đọc ra, và tài nguyên được giải phóng khi test kết thúc. Chỉ viết assertion về reference count khi nó là một phần rõ ràng của hợp đồng mà handler cần bảo đảm.

## 8. Task trong event loop và giới hạn của EmbeddedChannel

`EmbeddedChannel` phù hợp để kiểm thử logic đồng bộ của handler và codec. Nếu handler lên lịch công việc trong event loop, gọi `runPendingTasks()` sau khi đưa dữ liệu vào để thực thi các task đang chờ. Với tác vụ có lịch, dùng `runScheduledPendingTasks()` khi thời điểm thực thi đã đến theo đồng hồ của EmbeddedChannel. Tránh dùng `Thread.sleep()` để chờ trong kiểm thử; cách đó làm test chậm và dễ dao động.

EmbeddedChannel không mở kết nối TCP/UDP thật, không mô phỏng đầy đủ hành vi của hệ điều hành, áp lực ghi trên socket, TLS handshake hay tranh chấp giữa nhiều event loop. Các bài kiểm thử này chứng minh logic pipeline và codec với chuỗi message được cấp vào. Hãy bổ sung kiểm thử tích hợp bằng socket khi cần xác nhận tương tác transport, TLS hoặc hành vi vận hành thực tế.

Với UDP, message inbound thường là `DatagramPacket` mang một datagram có ranh giới riêng. Hãy đưa đúng kiểu message mà handler UDP mong đợi vào EmbeddedChannel; không áp dụng giả định phân mảnh luồng byte TCP cho ranh giới datagram.

## 9. Quy trình đọc kết quả khi test thất bại

Khi một assertion không đạt, lần lượt kiểm tra:

1. **Không có message sau `writeInbound()`:** xác nhận dữ liệu đã đủ header và payload chưa; kiểm tra giá trị độ dài có tính đúng số byte hay không.
2. **Message có nhưng sai nội dung:** kiểm tra thứ tự handler, số byte header bị loại bỏ, charset và cách parse payload.
3. **Nhận ít hoặc nhiều message hơn dự kiến:** kiểm tra trường hợp nhiều frame trong một buffer, phần frame còn dang dở và việc handler có tiêu thụ message hay không.
4. **Xuất hiện `TooLongFrameException` hoặc `CorruptedFrameException`:** kiểm tra giới hạn frame và hợp đồng định dạng của payload.
5. **Xuất hiện `IllegalReferenceCountException`:** rà soát nơi chuyển quyền sở hữu, nơi gọi `release()`, và message đã được đọc khỏi inbound queue.
6. **Test phụ thuộc thứ tự hoặc thời gian:** kiểm tra task đã được chạy bằng `runPendingTasks()` chưa; tránh chờ bằng sleep hoặc dùng chung handler có state giữa nhiều test.

Một bài kiểm thử inbound tốt luôn xác nhận cả hai điều: pipeline chỉ phát message khi đã có đủ dữ liệu theo giao thức, và message được phát ra chứa đúng thông tin mà tầng ứng dụng cần. Khi kết hợp frame hoàn chỉnh, frame phân mảnh, nhiều frame liền nhau, dữ liệu sai định dạng và kiểm tra vòng đời buffer, bạn có thể phát hiện phần lớn lỗi thường gặp trong quá trình xây dựng codec và handler Netty.

