# Giải phóng đầu ra và finishAndReleaseAll trong kiểm thử

Khi kiểm thử pipeline Netty bằng `EmbeddedChannel`, thông điệp không đi qua socket thật nhưng quy tắc sở hữu bộ nhớ vẫn giống khi chạy ứng dụng. Đặc biệt, `ByteBuf` và các đối tượng triển khai `ReferenceCounted` phải được giải phóng đúng lúc. Nếu bài kiểm thử chỉ xác nhận nội dung mà bỏ quên vòng đời của thông điệp, nó có thể tạo rò rỉ bộ nhớ hoặc che giấu lỗi giải phóng hai lần.

Bài học này thuộc module `RUNTIME_NETWORK_ENGINE_NETTY`, tập trung vào cách lấy và giải phóng thông điệp trong kiểm thử, cũng như vai trò của `finish()` và `finishAndReleaseAll()` khi kết thúc `EmbeddedChannel`.

## 1. Thông điệp đi qua hai hàng đợi của EmbeddedChannel

`EmbeddedChannel` cung cấp một pipeline chạy trong bộ nhớ để kiểm thử handler, encoder và decoder. Hai hàng đợi của nó giữ các thông điệp chưa được bài kiểm thử lấy ra:

| API | Vai trò | Quyền sở hữu sau lời gọi |
|---|---|---|
| `writeInbound(msg)` | Đưa thông điệp vào đầu vào của pipeline | Pipeline nhận quyền sở hữu thông điệp; nếu thông điệp đi tới cuối inbound pipeline, `EmbeddedChannel` giữ nó trong inbound queue |
| `readInbound()` | Lấy thông điệp tiếp theo từ inbound queue | Quyền sở hữu chuyển sang mã kiểm thử |
| `writeOutbound(msg)` | Gửi thông điệp qua outbound pipeline | Pipeline nhận quyền sở hữu; đầu ra chưa được lấy sẽ nằm trong outbound queue |
| `readOutbound()` | Lấy thông điệp tiếp theo từ outbound queue | Quyền sở hữu chuyển sang mã kiểm thử |

Khi `readInbound()` hoặc `readOutbound()` trả về một `ByteBuf`, thông điệp đã rời khỏi hàng đợi. `finishAndReleaseAll()` không còn nhìn thấy đối tượng đó, vì vậy bài kiểm thử phải tự giải phóng nó sau khi hoàn tất assertion.

Các kiểu dữ liệu thông thường như `String`, `Integer` không dùng reference counting nên không cần gọi `release()`. Với `ByteBuf`, `ByteBufHolder` hoặc đối tượng `ReferenceCounted` khác, phải xác định rõ nơi giữ quyền sở hữu và nơi giải phóng.

## 2. Quy tắc sở hữu và reference counting

Một `ByteBuf` mới thường bắt đầu với `refCnt() == 1`. Mỗi quyền sở hữu được giữ thêm bằng `retain()` phải có một lần giải phóng tương ứng. Khi bộ đếm về 0, vùng nhớ có thể được thu hồi và không được tiếp tục đọc hoặc ghi qua buffer đó.

Các quy tắc quan trọng khi viết handler và bài kiểm thử:

- Khi handler chuyển thông điệp cho handler tiếp theo bằng `ctx.fireChannelRead(msg)` hoặc ghi thông điệp qua outbound pipeline, quyền sở hữu được chuyển tiếp. Handler hiện tại không được tùy tiện giải phóng thêm lần nữa sau khi đã chuyển.
- Khi handler tiêu thụ hoặc loại bỏ một thông điệp mà không chuyển tiếp, handler phải giải phóng thông điệp nếu nó đang giữ quyền sở hữu.
- Khi bài kiểm thử lấy một thông điệp bằng `readInbound()` hoặc `readOutbound()`, bài kiểm thử chịu trách nhiệm giải phóng thông điệp đó.
- Nếu cần giữ thêm một quyền sở hữu độc lập, gọi `retain()` hoặc dùng API retained tương ứng, rồi giải phóng từng quyền sở hữu đúng một lần.
- `duplicate()` và `slice()` thường chia sẻ bộ đếm tham chiếu với buffer gốc mà không tự tăng bộ đếm. `retainedDuplicate()` và `retainedSlice()` tăng bộ đếm; `copy()` tạo vùng nhớ độc lập.

`ReferenceCountUtil.release(msg)` hữu ích khi kiểu thông điệp chỉ được biết ở dạng `Object`: hàm này giải phóng đối tượng có reference counting và không làm gì với đối tượng thông thường. Trong kiểm thử, ưu tiên `release()` để lỗi ownership được phát hiện. `safeRelease()` chỉ nên dùng cho cleanup best-effort khi có lý do cụ thể, vì nó có thể che khuất lỗi giải phóng.

Một số handler có quy tắc riêng. Ví dụ, `SimpleChannelInboundHandler` mặc định tự giải phóng thông điệp được chấp nhận sau khi `channelRead0` kết thúc. Nếu handler muốn lưu thông điệp hoặc chuyển nó cho nơi khác sau callback, cần giữ thêm tham chiếu trước khi quyền sở hữu tự động bị giải phóng. Tương tự, các codec của Netty có thể quản lý việc giải phóng đầu vào theo hợp đồng của lớp codec; không thêm một lần `release()` thủ công nếu handler đã làm việc đó.

## 3. Phân biệt finish() và finishAndReleaseAll()

Hai phương thức đều kết thúc `EmbeddedChannel` bằng cách đóng channel. Điểm khác nhau là cách xử lý các thông điệp còn nằm trong hai hàng đợi:

| Phương thức | Đóng channel | Xử lý thông điệp còn trong queue | Mục đích |
|---|---|---|---|
| `finish()` | Có | Giữ nguyên để bài kiểm thử có thể đọc và kiểm tra | Phát hiện hoặc kiểm tra thông điệp còn chờ sau khi pipeline kết thúc |
| `finishAndReleaseAll()` | Có | Giải phóng mọi thông điệp còn trong inbound và outbound queue | Dọn dẹp channel sau bài kiểm thử |

`finish()` trả về `true` nếu vẫn còn thông điệp chưa được đọc trong inbound hoặc outbound queue. Nó không tự giải phóng các thông điệp đó. Sau khi gọi `finish()`, bài kiểm thử vẫn có thể lấy các thông điệp còn chờ bằng `readInbound()` và `readOutbound()` để xác minh.

`finishAndReleaseAll()` đóng channel rồi giải phóng các thông điệp vẫn còn nằm trong hai queue. Đây là lựa chọn phù hợp trong `finally` hoặc `@AfterEach` để tránh để sót buffer khi assertion thất bại. Không dùng nó trước khi đọc các đầu ra cần kiểm tra, vì những thông điệp còn trong queue sẽ bị giải phóng và không thể dùng để assertion nữa.

Cần nhớ giới hạn quan trọng: `finishAndReleaseAll()` chỉ dọn các thông điệp mà `EmbeddedChannel` vẫn đang giữ trong queue. Nó không giải phóng đối tượng mà bài kiểm thử đã lấy ra, buffer được lưu trong biến hoặc collection khác, hay một tham chiếu bổ sung do handler gọi `retain()`. Mỗi nơi giữ quyền sở hữu vẫn phải giải phóng phần tham chiếu của mình.

## 4. Ví dụ: kiểm tra và giải phóng đầu ra của encoder

Ví dụ dưới đây dùng `MessageToMessageEncoder` để biến chuỗi thành `ByteBuf`. Bài kiểm thử lấy buffer từ outbound queue, kiểm tra nội dung, rồi giải phóng buffer trong `finally`. Lời gọi `finishAndReleaseAll()` là lớp dọn dẹp cuối cùng cho mọi thông điệp khác còn trong queue.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.MessageToMessageEncoder;
import io.netty.util.CharsetUtil;
import io.netty.util.ReferenceCountUtil;
import org.junit.jupiter.api.Test;

import java.util.List;

import static org.junit.jupiter.api.Assertions.*;

class EncoderTest {

    @Test
    void encodesAndReleasesOutboundBuffer() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new MessageToMessageEncoder<String>() {
                @Override
                protected void encode(
                    ChannelHandlerContext ctx,
                    String message,
                    List<Object> out
                ) {
                    out.add(Unpooled.copiedBuffer(message, CharsetUtil.UTF_8));
                }
            }
        );

        ByteBuf actual = null;
        try {
            assertTrue(channel.writeOutbound("netty"));

            actual = channel.readOutbound();
            assertNotNull(actual);
            assertEquals("netty", actual.toString(CharsetUtil.UTF_8));
            assertEquals(1, actual.refCnt());
            assertNull(channel.readOutbound());
        } finally {
            ReferenceCountUtil.release(actual);
            channel.finishAndReleaseAll();
        }
    }
}
```

Trong ví dụ này, `readOutbound()` chuyển quyền sở hữu buffer từ outbound queue sang biến `actual`. Vì vậy, `finishAndReleaseAll()` không thể giải phóng `actual`; lệnh `ReferenceCountUtil.release(actual)` mới là phần giải phóng tương ứng. Nếu encoder tạo thêm đầu ra nhưng bài kiểm thử chưa đọc, `finishAndReleaseAll()` sẽ dọn các thông điệp còn lại trong queue.

`MessageToMessageEncoder` quản lý vòng đời đầu vào được encoder chấp nhận theo hợp đồng của codec. Ví dụ dùng `String` làm đầu vào nên không có bộ đếm tham chiếu cần giải phóng. Với đầu vào là `ByteBuf`, không được giải phóng thủ công lần nữa nếu encoder đã chịu trách nhiệm giải phóng nó.

## 5. Ví dụ: finish() giữ thông điệp để kiểm tra

Có lúc bài kiểm thử cần chứng minh rằng channel còn thông điệp chưa được đọc sau khi đóng. `finish()` cho phép xác nhận điều đó rồi lấy thông điệp ra kiểm tra:

```java
@Test
void finishKeepsPendingInboundMessageAvailable() {
    EmbeddedChannel channel = new EmbeddedChannel();
    ByteBuf input = Unpooled.buffer(1).writeByte(7);
    ByteBuf received = null;

    try {
        assertTrue(channel.writeInbound(input));
        assertEquals(1, input.refCnt());

        // true nghĩa là còn thông điệp chưa được đọc trong các queue.
        assertTrue(channel.finish());
        assertEquals(1, input.refCnt()); // finish() không giải phóng queue.

        received = channel.readInbound();
        assertNotNull(received);
        assertEquals(7, received.readUnsignedByte());
        assertNull(channel.readInbound());
    } finally {
        // readInbound() đã chuyển quyền sở hữu sang bài kiểm thử.
        ReferenceCountUtil.release(received);
        channel.finishAndReleaseAll();
    }
}
```

Ở đây không có handler nên `input` được giữ nguyên trong inbound queue và `received` trỏ tới cùng thông điệp sau khi đọc. `finish()` đóng channel nhưng giữ buffer để bài kiểm thử xác minh. Khi đã đọc, bài kiểm thử giải phóng buffer; phần cleanup cuối cùng xử lý các thông điệp khác nếu có.

Nếu mục tiêu là bảo đảm pipeline không để sót đầu ra ngoài dự kiến, hãy đọc hết các queue rồi kiểm tra kết quả của `finish()`:

```java
assertNull(channel.readInbound());
assertNull(channel.readOutbound());
assertFalse(channel.finish(), "EmbeddedChannel vẫn còn thông điệp chưa được đọc");
```

Đặt các assertion này trước bước cleanup. Nếu assertion thất bại, `finally` vẫn nên gọi `finishAndReleaseAll()` để giải phóng các thông điệp còn lại.

## 6. Ví dụ: giải phóng thông điệp chưa được đọc

Khi bài kiểm thử không cần kiểm tra một thông điệp còn trong queue, `finishAndReleaseAll()` có thể giải phóng nó trong bước dọn dẹp:

```java
@Test
void finishAndReleaseAllReleasesQueuedInboundMessage() {
    EmbeddedChannel channel = new EmbeddedChannel();
    ByteBuf queued = Unpooled.buffer(1).writeByte(1);

    try {
        assertTrue(channel.writeInbound(queued));
        assertEquals(1, queued.refCnt());
    } finally {
        channel.finishAndReleaseAll();
    }

    assertEquals(0, queued.refCnt());
}
```

Sau cleanup, `refCnt()` của buffer trong ví dụ là 0 vì queue là nơi giữ quyền sở hữu duy nhất. Nếu một handler đã gọi `retain()` hoặc tạo một retained view, bộ đếm có thể vẫn lớn hơn 0; phần tham chiếu bổ sung đó phải được chủ sở hữu tương ứng giải phóng.

## 7. Mẫu cleanup cho bài kiểm thử

Với channel được tạo riêng trong từng test, đặt cleanup trong `finally` để nó luôn chạy kể cả khi assertion hoặc thao tác pipeline ném exception:

```java
EmbeddedChannel channel = new EmbeddedChannel(handler);
ByteBuf output = null;
try {
    // Gửi dữ liệu, đọc kết quả và thực hiện assertion.
    output = channel.readOutbound();
    // ... assertions ...
} finally {
    ReferenceCountUtil.release(output);
    channel.finishAndReleaseAll();
}
```

Nếu channel là field dùng trong một test instance, có thể đặt `finishAndReleaseAll()` trong `@AfterEach`. Dù chọn cách nào, những buffer đã được lấy ra khỏi queue phải được giải phóng riêng. Với nhiều đầu ra, hãy đọc và giải phóng từng phần tử; không giữ các buffer đó trong danh sách sau khi đã giải phóng.

Một quy trình kiểm thử dễ rà soát thường có thứ tự sau:

1. Tạo `EmbeddedChannel` cùng handler cần kiểm thử.
2. Gửi dữ liệu bằng `writeInbound()` hoặc `writeOutbound()`.
3. Lấy đầu ra bằng `readInbound()` hoặc `readOutbound()` và kiểm tra nội dung.
4. Giải phóng từng thông điệp mà bài kiểm thử đã lấy ra.
5. Nếu cần xác nhận không còn thông điệp thừa, dùng `finish()` và kiểm tra giá trị trả về.
6. Trong mọi trường hợp, gọi `finishAndReleaseAll()` để dọn các thông điệp còn nằm trong queue.

## 8. Lỗi thường gặp và cách chẩn đoán

| Biểu hiện | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| Netty báo `LEAK: ByteBuf.release() was not called` | Buffer đã được đọc khỏi queue nhưng không được giải phóng, hoặc queue còn thông điệp khi test kết thúc | Giải phóng mọi kết quả đã đọc và gọi `finishAndReleaseAll()` trong cleanup |
| `IllegalReferenceCountException` với `refCnt: 0` | Dùng buffer sau khi giải phóng hoặc giải phóng cùng một quyền sở hữu nhiều lần | Lần theo nơi tạo, nơi chuyển giao, nơi `retain()` và nơi `release()` |
| Bộ đếm vẫn lớn hơn 0 sau `finishAndReleaseAll()` | Có tham chiếu bổ sung được giữ bởi handler, retained slice/duplicate hoặc mã kiểm thử | Xác định chủ sở hữu của từng lần retain và giải phóng tương ứng |
| Test không phát hiện đầu ra thừa | Cleanup giải phóng queue trước khi test kiểm tra queue | Đọc và assertion đầu ra trước; dùng `finish()` để phát hiện thông điệp còn chờ |
| Test giải phóng cùng buffer hai lần | Vừa release thủ công vừa giả định queue hoặc handler vẫn sở hữu buffer đó | Ghi rõ điểm chuyển quyền sở hữu; mỗi quyền sở hữu chỉ được release một lần |

Không dùng `finishAndReleaseAll()` như một cách thay thế cho assertion. Nếu luôn gọi nó ngay sau khi gửi dữ liệu, bài kiểm thử có thể âm thầm loại bỏ đầu ra sai hoặc đầu ra thừa. Hãy đọc và xác minh những gì cần kiểm tra trước khi cleanup.

## 9. Tự kiểm tra trước khi hoàn tất test

- Mỗi `ByteBuf` được tạo hoặc nhận có một chủ sở hữu rõ ràng.
- Mỗi buffer đã lấy khỏi inbound/outbound queue được giải phóng trong `finally` hoặc cleanup tương đương.
- Handler chuyển tiếp, tiêu thụ hoặc giữ lại thông điệp theo đúng quy tắc ownership của handler đó.
- `finish()` chỉ được dùng khi cần kiểm tra trạng thái queue sau khi channel đóng.
- `finishAndReleaseAll()` được gọi khi kết thúc để dọn các thông điệp chưa được đọc.
- Không trông chờ `finishAndReleaseAll()` giải phóng các buffer đã được đọc khỏi queue hoặc các tham chiếu đã `retain()` ở nơi khác.

## Tài liệu API tham khảo

- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html)
- [Netty 4.1 — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html)
- [Netty 4.1 — ByteBuf](https://netty.io/4.1/api/io/netty/buffer/ByteBuf.html)
