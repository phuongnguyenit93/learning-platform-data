# Kiểm thử kết quả Future, lỗi ghi và đóng Channel

Trong Netty, các thao tác mạng như kết nối, ghi dữ liệu và đóng kết nối thường hoàn tất bất đồng bộ. Lệnh gọi trả về một ChannelFuture để ứng dụng biết thao tác đã hoàn tất hay chưa, thành công hay thất bại, và nguyên nhân lỗi là gì. Nếu chỉ gọi `writeAndFlush()` rồi bỏ qua Future, chương trình có thể âm thầm bỏ lỡ lỗi ghi, tiếp tục gửi dữ liệu trên một kết nối đã hỏng hoặc giải phóng tài nguyên sai thời điểm.

Bài học này tập trung vào ba việc: quan sát kết quả của thao tác ghi, kiểm thử nhánh lỗi và xác nhận vòng đời đóng Channel. Các ví dụ dùng Java, Netty và JUnit 5; phần kiểm thử pipeline dùng EmbeddedChannel để không cần mở socket thật.

## 1. Mục tiêu và phạm vi

Sau bài học, bạn có thể:

- Phân biệt ChannelFuture, ChannelPromise, thao tác ghi và sự kiện đóng Channel.
- Đăng ký listener để xử lý kết quả ghi thành công hoặc thất bại.
- Đọc nguyên nhân lỗi qua `cause()` và chọn chính sách xử lý phù hợp.
- Phân biệt Future của lệnh `close()` với `closeFuture()` theo dõi thời điểm Channel đóng.
- Dùng EmbeddedChannel để kiểm thử ghi thành công, ghi thất bại và đóng Channel.
- Tránh chặn EventLoop khi chờ Future, đồng thời kiểm tra việc giải phóng ByteBuf đúng cách.

Chủ đề này nằm trong phần kiểm thử của module Netty. Nó bổ sung cho việc xây dựng client/server bất đồng bộ, tổ chức ChannelPipeline, xử lý ByteBuf và kiểm soát luồng ghi khi Channel không còn khả năng nhận thêm dữ liệu.

## 2. ChannelFuture biểu diễn điều gì?

Một lời gọi như `connect()`, `writeAndFlush()` hoặc `close()` không nhất thiết hoàn tất ngay tại thời điểm phương thức trả về. Netty trả về ChannelFuture gắn với Channel để thông báo kết quả sau đó.

Các trạng thái thường cần kiểm tra:

| Thành phần | Ý nghĩa |
|---|---|
| `isDone()` | Thao tác đã kết thúc, dù thành công hay thất bại |
| `isSuccess()` | Thao tác đã kết thúc thành công |
| `cause()` | Nguyên nhân nếu thao tác thất bại; thường là `null` khi thành công hoặc chưa hoàn tất |
| `addListener(...)` | Đăng ký callback để xử lý khi Future hoàn tất |
| `await(...)` | Chờ có giới hạn thời gian; không tự ném nguyên nhân lỗi của Future |
| `sync()` | Chờ hoàn tất và ném lại nguyên nhân nếu thao tác thất bại |

Không nên suy luận thành công chỉ từ `isDone()`: một Future thất bại cũng đã hoàn tất. Mẫu kiểm tra cơ bản là chờ Future hoàn tất, sau đó phân nhánh theo `isSuccess()` và đọc `cause()` nếu cần.

### 2.1. ChannelFuture và ChannelPromise

**ChannelFuture** là giao diện quan sát kết quả của một thao tác bất đồng bộ. Phần lớn mã ứng dụng nhận Future từ các phương thức của Channel rồi đăng ký listener.

**ChannelPromise** là dạng Future có thể được hoàn tất bởi thành phần thực hiện thao tác. Nó thường xuất hiện trong các phương thức của handler, chẳng hạn phương thức `write(...)` của một ChannelOutboundHandler. Handler chuyển thông điệp tiếp xuống pipeline và chuyển tiếp Promise; hoặc nếu tự xử lý thông điệp, handler phải hoàn tất Promise thành công hay thất bại.

Ví dụ một outbound handler chuyển tiếp thao tác:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    ctx.write(msg, promise);
}
~~~

Khi handler không chuyển tiếp thao tác mà tự quyết định thất bại, nó phải giải phóng thông điệp nếu đang sở hữu thông điệp đó và hoàn tất Promise:

~~~java
@Override
public void write(
        ChannelHandlerContext ctx,
        Object msg,
        ChannelPromise promise) {
    ReferenceCountUtil.release(msg);
    promise.tryFailure(new IOException("Không thể ghi thông điệp"));
}
~~~

`tryFailure(...)` hữu ích khi muốn thử hoàn tất Promise mà không ném lỗi nếu Promise đã được hoàn tất trước đó. Trong handler thực tế, cần bảo đảm mỗi đường xử lý đều chuyển tiếp hoặc kết thúc Promise, tránh để Future ở trạng thái chờ vô hạn.

### 2.2. Ghi và flush

`write(msg)` đưa thông điệp vào luồng ghi outbound. Thao tác này có thể chưa được đẩy đi cho tới khi pipeline gọi `flush()`. `writeAndFlush(msg)` kết hợp hai bước, nên thường phù hợp với ví dụ gửi một thông điệp độc lập.

~~~java
ChannelFuture future = channel.writeAndFlush(message);
~~~

Future được trả về là kết quả của thao tác ghi ở phía local. Khi Future thành công, điều đó không chứng minh ứng dụng ở đầu bên kia đã nhận, giải mã hoặc xử lý thông điệp. Với TCP, dữ liệu có thể mới được hệ điều hành chấp nhận vào bộ đệm gửi. Với UDP, kết quả gửi local cũng không xác nhận datagram đã đến đích.

Nếu nghiệp vụ cần biết đầu bên kia đã xử lý thông điệp, giao thức ứng dụng phải có xác nhận riêng, chẳng hạn ACK mang message ID hoặc một phản hồi tương ứng. Không dùng trạng thái thành công của write Future làm xác nhận nghiệp vụ.

## 3. Xử lý kết quả ghi trong ứng dụng

Listener là cách phù hợp để xử lý thao tác bất đồng bộ. Đăng ký listener ngay sau khi gọi thao tác để cả trường hợp Future hoàn tất rất nhanh cũng được xử lý.

~~~java
ChannelFuture future = channel.writeAndFlush(message);

future.addListener((ChannelFutureListener) result -> {
    if (result.isSuccess()) {
        log.debug("Ghi thành công trên channel {}", result.channel().id());
        return;
    }

    Throwable cause = result.cause();
    log.warn(
        "Ghi thất bại trên channel {}",
        result.channel().id(),
        cause
    );

    // Áp dụng chính sách lỗi của ứng dụng tại đây.
});
~~~

Đoạn mã giả định ứng dụng đã cấu hình logger. Trong listener, nên ghi lại thông tin đủ để truy vết như Channel ID, địa chỉ remote, message ID và nguyên nhân lỗi. Tránh ghi nội dung nhạy cảm của thông điệp vào log.

### 3.1. Các nguyên nhân ghi thất bại

Một số tình huống thường gặp:

- Channel đã đóng trước khi thao tác ghi được thực hiện.
- Kết nối TCP bị reset hoặc socket gặp lỗi I/O.
- Handler trong pipeline từ chối thông điệp hoặc ném exception.
- Lỗi mã hóa, kiểm tra dữ liệu hoặc chuyển đổi thông điệp trong outbound pipeline.
- Transport không thể tiếp tục ghi dữ liệu.

Ứng dụng cần dựa vào nguyên nhân và trạng thái phiên để chọn hành động. Có thể loại bỏ thông điệp, đánh dấu phiên lỗi, thử lại theo chính sách có giới hạn hoặc đóng Channel. Không nên tự động retry mọi lỗi: retry có thể gửi trùng dữ liệu nếu giao thức không có cơ chế idempotency hoặc message ID.

### 3.2. Khi nào nên đóng Channel?

Netty cung cấp listener dựng sẵn để đóng Channel khi một Future thất bại:

~~~java
channel.writeAndFlush(message)
       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
~~~

Đây là lựa chọn ngắn gọn khi chính sách của ứng dụng quy định rằng lỗi của thao tác này làm kết nối không còn sử dụng được. Nếu cần ghi log, cập nhật trạng thái phiên hoặc phân loại lỗi, hãy dùng listener riêng và thực hiện quyết định đóng Channel một cách tường minh.

Không phải mọi lỗi ghi đều bắt buộc phải đóng kết nối. Ví dụ, một handler có thể từ chối một thông điệp sai định dạng trước khi dữ liệu được đưa tới transport, trong khi Channel vẫn còn dùng được. Chính sách phải phù hợp với giao thức và vị trí phát sinh lỗi.

### 3.3. Listener chạy trên EventLoop

Listener của ChannelFuture thường được thực thi bởi EventExecutor gắn với Channel, thông thường là EventLoop của Channel đó. Vì vậy, callback cần ngắn và không chặn:

- Không gọi `sync()` hoặc `await()` để chờ một thao tác khác ngay trong EventLoop.
- Không thực hiện truy cập mạng đồng bộ, đọc file lớn hoặc xử lý CPU nặng trong callback.
- Không dùng `Thread.sleep()` để trì hoãn xử lý.
- Nếu cần xử lý nặng, chuyển công việc sang executor phù hợp; khi quay lại ghi Channel, vẫn giữ thứ tự thông điệp và trạng thái phiên một cách có chủ đích.

Việc chờ Future trên EventLoop có thể làm chính EventLoop không thể xử lý I/O cần thiết để Future hoàn tất. Kết quả có thể là deadlock hoặc làm chậm tất cả Channel đang dùng chung EventLoop.

## 4. Kiểm thử đóng Channel

Cần phân biệt hai API có tên gần giống nhau:

| API | Vai trò |
|---|---|
| `channel.close()` | Yêu cầu đóng Channel và trả về Future của thao tác đóng |
| `channel.closeFuture()` | Trả về Future được hoàn tất khi Channel thực sự đã đóng |

Có thể đăng ký listener trên `closeFuture()` ngay sau khi tạo Channel để theo dõi toàn bộ vòng đời của nó:

~~~java
channel.closeFuture().addListener(closed -> {
    log.info("Channel {} đã đóng", channel.id());
});
~~~

Để chủ động đóng và kiểm tra kết quả của lệnh đóng:

~~~java
ChannelFuture closeResult = channel.close();

closeResult.addListener(result -> {
    if (result.isSuccess()) {
        log.debug("Yêu cầu đóng Channel đã hoàn tất");
    } else {
        log.warn("Đóng Channel thất bại", result.cause());
    }
});
~~~

`closeFuture()` hữu ích khi nhiều thành phần cần biết thời điểm kết nối kết thúc, ví dụ để dọn trạng thái phiên hoặc hủy công việc gắn với Channel. Listener có thể được đăng ký trước hoặc sau khi Channel đóng; nếu Future đã hoàn tất, listener vẫn được thông báo theo cơ chế của Netty.

Không nên gọi `closeFuture().sync()` bên trong handler hoặc listener đang chạy trên EventLoop. Trong mã ứng dụng bất đồng bộ, hãy đăng ký listener. Trong test, chỉ chờ từ luồng test với thời hạn rõ ràng.

## 5. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` cung cấp một Channel chạy trong môi trường nhúng, cho phép đưa thông điệp qua pipeline và kiểm tra kết quả mà không cần dựng server hoặc mở cổng mạng thật. Nó phù hợp để kiểm thử logic handler, Future và quản lý tài nguyên ở mức pipeline.

EmbeddedChannel không mô phỏng đầy đủ lỗi của hệ điều hành, TCP, UDP hoặc mạng thực. Các tình huống như reset kết nối từ peer, timeout trên mạng và hành vi TLS ở transport thật cần kiểm thử tích hợp bổ sung.

### 5.1. Kiểm thử ghi thành công

Khi ghi thành công, Future phải hoàn tất với `isSuccess() == true`. Thông điệp outbound có thể được lấy ra khỏi EmbeddedChannel để xác nhận nội dung.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ChannelFutureTest {

    @Test
    void writeAndFlushCompletesSuccessfully() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            ByteBuf message =
                Unpooled.copiedBuffer("ping", CharsetUtil.UTF_8);

            ChannelFuture future = channel.writeAndFlush(message);
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertTrue(future.isSuccess());

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("ping", outbound.toString(CharsetUtil.UTF_8));
            } finally {
                outbound.release();
            }
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test lấy ByteBuf ra khỏi outbound queue nên test chịu trách nhiệm giải phóng buffer đó. `finishAndReleaseAll()` dọn các thông điệp còn lại trong EmbeddedChannel và kết thúc Channel, giúp test không để sót tài nguyên tham chiếu.

### 5.2. Tạo outbound handler để mô phỏng lỗi ghi

Muốn kiểm thử nhánh thất bại một cách ổn định, có thể đặt một outbound handler chủ động thất bại Promise. Handler dưới đây tiêu thụ thông điệp, giải phóng nó và đánh dấu Promise thất bại.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;

import java.io.IOException;

final class FailingOutboundHandler extends ChannelOutboundHandlerAdapter {

    @Override
    public void write(
            ChannelHandlerContext ctx,
            Object msg,
            ChannelPromise promise) {
        ReferenceCountUtil.release(msg);
        promise.tryFailure(new IOException("Lỗi ghi được mô phỏng"));
    }
}
~~~

Handler này không gọi `ctx.write(...)`, vì nó chủ động kết thúc thao tác. Do đó, nó phải giải phóng thông điệp mà nó đã nhận quyền sở hữu. Nếu handler chuyển tiếp thông điệp bằng `ctx.write(msg, promise)`, nó không được giải phóng thông điệp đó tại chỗ.

### 5.3. Kiểm thử Future thất bại và nguyên nhân

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import java.io.IOException;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class FailedWriteTest {

    @Test
    void failedWriteCompletesFutureWithCause() {
        EmbeddedChannel channel =
            new EmbeddedChannel(new FailingOutboundHandler());

        try {
            ChannelFuture future = channel.writeAndFlush(
                Unpooled.copiedBuffer("payload", CharsetUtil.UTF_8)
            );
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertNotNull(future.cause());
            assertTrue(future.cause() instanceof IOException);
            assertEquals(
                "Lỗi ghi được mô phỏng",
                future.cause().getMessage()
            );
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test này xác nhận ba điều riêng biệt: thao tác đã hoàn tất, thao tác thất bại và Future giữ nguyên nhân lỗi. Chỉ kiểm tra `isDone()` sẽ không phát hiện được khác biệt giữa thành công và thất bại.

### 5.4. Kiểm thử đóng Channel

Có thể theo dõi `closeFuture()` và kiểm tra Future của lệnh `close()`:

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.util.concurrent.atomic.AtomicBoolean;

import static org.junit.jupiter.api.Assertions.*;

class ChannelCloseTest {

    @Test
    void closeCompletesCloseFuture() {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicBoolean closeNotified = new AtomicBoolean(false);

        try {
            channel.closeFuture().addListener(
                future -> closeNotified.set(true)
            );

            ChannelFuture closeResult = channel.close();
            channel.runPendingTasks();

            assertTrue(closeResult.isDone());
            assertTrue(closeResult.isSuccess());
            assertTrue(channel.closeFuture().isDone());
            assertTrue(closeNotified.get());
            assertFalse(channel.isOpen());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test xác nhận yêu cầu đóng đã hoàn tất, `closeFuture()` đã được thông báo và Channel không còn mở. Trong ứng dụng thật, có thể dùng listener trên `closeFuture()` để dọn tài nguyên phiên; test nhúng giúp xác minh logic đăng ký listener và phản ứng khi Channel kết thúc.

### 5.5. Kiểm thử ghi sau khi Channel đã đóng

Một trường hợp cần kiểm tra khác là ứng dụng cố ghi sau khi Channel đóng. Future phải báo thất bại và thông điệp cần được giải phóng theo quy tắc sở hữu của Netty.

~~~java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.CharsetUtil;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class WriteAfterCloseTest {

    @Test
    void writeAfterCloseFails() {
        EmbeddedChannel channel = new EmbeddedChannel();

        try {
            channel.close();
            channel.runPendingTasks();

            ChannelFuture future = channel.writeAndFlush(
                Unpooled.copiedBuffer("late", CharsetUtil.UTF_8)
            );
            channel.runPendingTasks();

            assertTrue(future.isDone());
            assertFalse(future.isSuccess());
            assertNotNull(future.cause());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Không nên ràng buộc test này vào một chuỗi thông báo lỗi cụ thể nếu test không cần xác minh loại exception. Điều quan trọng là thao tác ghi sau khi đóng không được báo thành công. Nếu ứng dụng phụ thuộc vào một loại lỗi cụ thể như `ClosedChannelException`, hãy kiểm tra loại đó trong một test riêng và cố định phiên bản Netty dùng trong dự án.

## 6. Chờ Future trong kiểm thử tích hợp

Trong test với Bootstrap và socket thật, Future có thể chưa hoàn tất ngay khi phương thức trả về. Không đọc `isSuccess()` ngay lập tức rồi kết luận thao tác thất bại. Hãy chờ với timeout từ luồng test:

~~~java
import java.util.concurrent.TimeUnit;

boolean completed = future.await(3, TimeUnit.SECONDS);

assertTrue(completed, "Future không hoàn tất trong thời hạn kiểm thử");
assertTrue(
    future.isSuccess(),
    () -> "Thao tác thất bại: " + future.cause()
);
~~~

`await(timeout, unit)` trả về giá trị cho biết Future đã hoàn tất trong thời hạn hay chưa. Nó không ném nguyên nhân lỗi của Future. Nếu dùng `sync()` trong test, hãy chuẩn bị xử lý exception được ném ra khi Future thất bại.

Chỉ chờ từ luồng test hoặc một luồng điều phối không phải EventLoop của Channel. Không đưa cách chờ này vào `channelRead()`, `write()` hay listener chạy trên EventLoop. Với test dựa trên callback, có thể dùng `CountDownLatch` hoặc một cơ chế đồng bộ của test framework, nhưng luôn đặt timeout để test không treo vô hạn.

## 7. Future ghi và backpressure

Future của từng lần ghi trả lời câu hỏi: thao tác ghi đó đã hoàn tất với kết quả nào? Nó không thay thế cơ chế backpressure của Netty.

Khi lượng dữ liệu outbound tăng, Channel có thể trở nên không writable do vượt ngưỡng của `WriteBufferWaterMark`. Ứng dụng cần quan sát `channel.isWritable()` hoặc xử lý sự kiện `channelWritabilityChanged()` để tạm dừng và tiếp tục producer:

~~~java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (!ctx.channel().isWritable()) {
        pauseProducingMessages();
    } else {
        resumeProducingMessages();
    }

    ctx.fireChannelWritabilityChanged();
}
~~~

Tên hai phương thức điều khiển producer trong ví dụ là logic của ứng dụng. Khi producer được tiếp tục, ứng dụng vẫn phải xử lý kết quả Future của các lần ghi và duy trì giới hạn hàng đợi. Nếu chỉ đăng ký listener cho mọi thông điệp nhưng tiếp tục tạo dữ liệu không giới hạn, bộ nhớ vẫn có thể tăng quá mức.

## 8. Các lỗi thiết kế thường gặp

| Cách làm sai | Hệ quả | Cách xử lý |
|---|---|---|
| Gọi `writeAndFlush()` nhưng bỏ qua Future | Lỗi ghi không được xử lý hoặc ghi log | Đăng ký listener và đọc `cause()` |
| Chỉ kiểm tra `isDone()` | Nhầm thao tác thất bại thành thành công | Kiểm tra `isSuccess()` sau khi hoàn tất |
| Gọi `sync()` trong EventLoop | Chặn xử lý I/O, có thể deadlock | Dùng listener bất đồng bộ |
| Cho rằng write thành công nghĩa là peer đã xử lý | Mất xác nhận ở mức nghiệp vụ | Dùng ACK hoặc phản hồi của giao thức |
| Đóng Channel với mọi lỗi ghi | Có thể loại bỏ một kết nối vẫn còn dùng được | Phân loại nguyên nhân và áp dụng chính sách phù hợp |
| Handler tiêu thụ ByteBuf nhưng không release | Rò rỉ bộ nhớ tham chiếu | Release khi handler kết thúc quyền sở hữu |
| Release ByteBuf sau khi đã chuyển quyền cho pipeline | Có thể gây lỗi reference count | Tuân thủ quy tắc chuyển quyền sở hữu |
| Dùng `Thread.sleep()` để chờ I/O trong test | Test chậm và dễ chập chờn | Chờ Future hoặc callback với timeout |
| Chỉ dùng EmbeddedChannel để kết luận về mạng thật | Bỏ sót lỗi ở transport và hệ điều hành | Bổ sung kiểm thử tích hợp |

### 8.1. Quy tắc sở hữu ByteBuf khi ghi

Khi truyền một thông điệp vào outbound pipeline, ứng dụng chuyển quyền xử lý thông điệp cho pipeline theo hợp đồng của Netty. Sau khi chuyển giao, không tự ý release cùng một tham chiếu ở phía gọi. Nếu một custom handler nhận thông điệp nhưng không chuyển tiếp, handler đó phải giải phóng thông điệp khi kết thúc xử lý.

Trong test, các thông điệp lấy ra từ `readOutbound()` hoặc `readInbound()` trở thành tài nguyên mà test cần quản lý. Giải phóng chúng sau khi kiểm tra, hoặc dùng `finishAndReleaseAll()` để dọn các thông điệp còn nằm trong EmbeddedChannel.

## 9. Luồng xử lý tổng quát

~~~mermaid
flowchart TD
    A["Gọi writeAndFlush(message)"] --> B["Nhận ChannelFuture"]
    B --> C["Đăng ký listener"]
    C --> D{"Future hoàn tất thành công?"}
    D -->|Có| E["Ghi nhận thao tác local hoàn tất"]
    D -->|Không| F["Đọc cause() và ghi log"]
    F --> G{"Chính sách phiên"}
    G -->|Có thể tiếp tục| H["Xử lý hoặc retry có kiểm soát"]
    G -->|Kết nối không còn dùng được| I["Đóng Channel"]
    I --> J["closeFuture() thông báo Channel đã đóng"]
    E --> K["Chờ ACK nếu nghiệp vụ yêu cầu"]
~~~

Luồng này tách ba mức kết quả: Future của thao tác ghi, quyết định duy trì hay đóng kết nối, và xác nhận ở tầng giao thức ứng dụng. Nhờ vậy, code không nhầm việc ghi local hoàn tất với việc xử lý nghiệp vụ ở peer.

## 10. Checklist khi review và viết test

Trước khi hoàn tất phần xử lý Future, hãy xác nhận:

- [ ] Mỗi thao tác ghi quan trọng đều có đường xử lý khi thất bại.
- [ ] Callback kiểm tra `isSuccess()` và đọc `cause()` khi cần.
- [ ] Chính sách retry có giới hạn và không tạo thông điệp trùng ngoài ý muốn.
- [ ] Việc đóng Channel phù hợp với loại lỗi và trạng thái phiên.
- [ ] `closeFuture()` được dùng để theo dõi thời điểm Channel thực sự đóng.
- [ ] Không chờ đồng bộ trên EventLoop.
- [ ] Handler tuân thủ quyền sở hữu và reference counting của ByteBuf.
- [ ] Test bao gồm ghi thành công, ghi thất bại, đóng Channel và ghi sau khi đóng.
- [ ] Test bất đồng bộ có timeout và luôn dọn EmbeddedChannel.
- [ ] Kiểm thử tích hợp xác minh các hành vi phụ thuộc transport thật.
- [ ] Nếu nghiệp vụ cần xác nhận peer đã xử lý dữ liệu, giao thức có ACK hoặc phản hồi riêng.

## 11. Kết luận

ChannelFuture là điểm quan sát kết quả của các thao tác bất đồng bộ trong Netty. Xử lý đầy đủ Future giúp ứng dụng phát hiện lỗi ghi, chọn chính sách retry hoặc đóng kết nối và dọn tài nguyên đúng lúc. Kết hợp listener không chặn, `closeFuture()` và EmbeddedChannel cho phép kiểm thử các nhánh quan trọng một cách rõ ràng. Với hành vi phụ thuộc mạng thật, hãy bổ sung kiểm thử tích hợp và xác nhận ở tầng giao thức ứng dụng.

