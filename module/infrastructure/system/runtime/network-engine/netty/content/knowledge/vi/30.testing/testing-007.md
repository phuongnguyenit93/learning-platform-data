# Kiểm thử scheduled task, idle event và timeout trong Netty

## 1. Vì sao timer cần được kiểm thử như một phần của luồng mạng?

Một ứng dụng Netty không chỉ xử lý bytes khi có sự kiện đọc/ghi. Nó còn phải thực hiện công việc theo thời gian: gửi heartbeat định kỳ, phát hiện channel không còn hoạt động, hủy request quá hạn, đóng kết nối chậm phản hồi và dọn tài nguyên khi channel ngừng hoạt động.

Các công việc này thường được thực thi bằng scheduler của `EventLoop`. Nếu kiểm thử chỉ gửi message vào `EmbeddedChannel` rồi xác nhận output, nhiều lỗi thời gian vẫn có thể bị bỏ sót:

- Scheduled task không chạy vì đăng ký nhầm executor hoặc channel đã đóng.
- Timer vẫn chạy sau khi response đã đến, gây timeout giả.
- Nhiều request dùng chung một key khiến timer cũ hết hạn nhầm request mới.
- `IdleStateHandler` phát event nhưng handler không chuyển tiếp hoặc xử lý sai loại idle.
- Heartbeat được gửi nhưng không có logic kiểm tra pong.
- Timeout đóng channel quá sớm, hoặc không dọn task khi channel inactive.
- Tác vụ blocking trên `EventLoop` làm timer và callback bị trễ.

Bài học tập trung vào cách **kiểm thử scheduled task, idle event và timeout** trong module `RUNTIME_NETWORK_ENGINE_NETTY`. Ta kết hợp kiểm thử đơn vị cho chính sách thời gian, kiểm thử tích hợp pipeline bằng `EmbeddedChannel` và kiểm thử mạng thật cho những hành vi thuộc TCP/kernel.

### Kết quả cần đạt

Sau bài học, bạn có thể:

1. Phân biệt scheduled task, idle event, read/write timeout và deadline của request.
2. Đăng ký, hủy và quản lý timer bằng `EventLoop.schedule(...)`.
3. Kiểm thử `IdleStateHandler` và các handler liên quan bằng `EmbeddedChannel`.
4. Kiểm tra task bị hủy, channel đóng, response đến đúng hạn và response đến muộn.
5. Tránh flaky test do dùng thời gian thực không kiểm soát.
6. Nhận biết điều gì có thể xác minh bằng channel giả lập và điều gì cần socket thật.

## 2. Phân biệt các loại thời gian trong Netty

Các khái niệm dưới đây thường bị gọi chung là “timeout”, nhưng chúng có ý nghĩa khác nhau.

| Cơ chế | Điều kiện kích hoạt | Phạm vi | Ví dụ |
| --- | --- | --- | --- |
| Scheduled task | Đã đến thời điểm thực thi được lên lịch | Một task trên executor/event loop | Gửi heartbeat sau 10 giây |
| Reader idle | Không có inbound read trong khoảng cấu hình | Một channel | Peer không gửi dữ liệu |
| Writer idle | Không có outbound write trong khoảng cấu hình | Một channel | Kết nối không phát dữ liệu |
| All idle | Không có read hoặc write trong khoảng cấu hình | Một channel | Kết nối hoàn toàn im lặng |
| Read timeout | Không có inbound read trước deadline | Một channel/handler | Server không nhận dữ liệu |
| Write timeout | Một thao tác write không hoàn tất trong hạn định | Một lần ghi | Socket hoặc peer đọc quá chậm |
| Request timeout | Request cụ thể không có kết quả trước deadline | Một request/correlation ID | RPC không nhận response |
| Connect timeout | Kết nối TCP không thiết lập trước thời hạn | Một lần connect | Server đích không thể truy cập |

Một request có thể hết hạn trong khi channel vẫn đang đọc/ghi những request khác. Vì vậy request timeout thường cần được quản lý riêng theo correlation ID; `ReadTimeoutHandler` không thay thế được deadline cho từng request.

### 2.1. Scheduler của `EventLoop`

`EventLoop` là một `EventExecutor`, hỗ trợ các thao tác như:

- `execute(Runnable)`: xếp công việc chạy trên executor.
- `schedule(Runnable, delay, unit)`: lên lịch chạy một lần sau khoảng trễ.
- `scheduleAtFixedRate(...)`: chạy lặp theo lịch cố định.
- `scheduleWithFixedDelay(...)`: chạy lặp với khoảng nghỉ tính sau khi lần trước hoàn tất.

Ví dụ:

~~~java
ScheduledFuture<?> future = channel.eventLoop().schedule(
    () -> sendHeartbeat(channel),
    10,
    TimeUnit.SECONDS
);
~~~

Task được thực thi trên event loop của channel. Điều này hữu ích khi task cập nhật trạng thái pipeline hoặc channel vì tránh phải đồng bộ chéo luồng. Nhưng callback phải ngắn và không block: một task mất vài giây có thể trì hoãn I/O, task khác và cả timeout của nhiều channel cùng event loop.

`ScheduledFuture` cho phép hủy task bằng `cancel(false)` và kiểm tra trạng thái. Hủy task không chạy ngược lại nếu callback đã bắt đầu; logic vẫn phải xử lý race giữa response, timeout và channel close.

### 2.2. Lên lịch lặp: fixed rate và fixed delay

| Kiểu | Cách tính lịch | Khi callback chạy lâu |
| --- | --- | --- |
| Fixed rate | Mốc dự kiến dựa trên thời điểm bắt đầu và chu kỳ | Các lần chạy có thể đến sát nhau hoặc trễ lịch tùy executor |
| Fixed delay | Tính thời gian nghỉ sau khi lần chạy trước hoàn tất | Giữ khoảng nghỉ sau callback |

Với heartbeat hoặc công việc định kỳ, cần chọn chính sách rõ ràng. Không thực hiện công việc blocking trong scheduled callback. Nếu cần gọi API, đọc file hoặc truy vấn cơ sở dữ liệu, hãy chuyển công việc sang executor dành cho blocking I/O; callback event loop chỉ nên điều phối và xử lý kết quả bất đồng bộ.

Một task định kỳ có thể bị hủy khi channel đóng hoặc handler bị tháo khỏi pipeline. Lưu lại `ScheduledFuture` và thực hiện cleanup đúng vòng đời để tránh giữ tham chiếu tới channel/handler lâu hơn cần thiết.

## 3. `IdleStateHandler` và các loại idle event

`io.netty.handler.timeout.IdleStateHandler` theo dõi thời gian kể từ lần đọc hoặc ghi gần nhất và phát `IdleStateEvent` vào pipeline.

Ví dụ thêm handler:

~~~java
pipeline.addLast(
    "idle",
    new IdleStateHandler(
        45,  // reader idle: 45 giây không đọc
        15,  // writer idle: 15 giây không ghi
        0,   // all idle: tắt
        TimeUnit.SECONDS
    )
);
~~~

Giá trị 0 có nghĩa là tắt loại idle tương ứng. Khi handler phát event, handler phía sau có thể nhận trong `userEventTriggered(...)`.

### 3.1. Reader, writer và all idle

- `READER_IDLE`: không quan sát thấy inbound read trong thời gian cấu hình.
- `WRITER_IDLE`: không quan sát thấy outbound write trong thời gian cấu hình.
- `ALL_IDLE`: không có read hoặc write trong thời gian cấu hình.

`IdleStateHandler` có thể phát event đầu tiên với cờ `isFirst()` và tiếp tục phát event ở các chu kỳ sau khi channel vẫn idle. Không giả định chỉ có một event duy nhất.

Ví dụ handler xử lý heartbeat:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;

public final class HeartbeatHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {

        if (evt instanceof IdleStateEvent) {
            IdleStateEvent idle = (IdleStateEvent) evt;

            if (idle.state() == IdleState.WRITER_IDLE) {
                // PingMessage phải được encoder chuyển thành wire format.
                ctx.writeAndFlush(PingMessage.INSTANCE);
            } else if (idle.state() == IdleState.READER_IDLE) {
                // Không nhận dữ liệu trong ngưỡng cho phép.
                ctx.close();
            }
        }

        // Cho phép handler phía sau quan sát event nếu cần.
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

`PingMessage` trong ví dụ là message của ứng dụng; cần có encoder tương ứng trong pipeline. Đóng channel ngay khi reader idle là chính sách minh họa. Hệ thống thực tế có thể gửi ping trước, chờ pong trong một deadline ngắn, rồi mới đóng.

Một pipeline minh họa:

~~~text
HEAD
  |
IdleStateHandler
  |
FrameDecoder
  |
FrameEncoder
  |
HeartbeatHandler
  |
BusinessHandler
  |
TAIL
~~~

Inbound event đi từ đầu đến cuối pipeline. Outbound write từ `HeartbeatHandler` đi ngược về phía đầu, nên có thể qua `FrameEncoder` và `IdleStateHandler`. Thứ tự thực tế phải phù hợp codec và loại message ứng dụng.

### 3.2. Idle không đồng nghĩa peer đã chết

Idle chỉ nói rằng handler không quan sát được hoạt động phù hợp trong khoảng thời gian đã đặt. Nó không khẳng định:

- Socket đã bị reset hoặc đóng.
- Peer không còn tồn tại.
- Ứng dụng phía kia đã dừng xử lý.
- Request cụ thể đã timeout.

Một kết nối có thể idle hợp lệ trong thời gian dài. Ngược lại, một peer có thể gửi bytes định kỳ nhưng business handler vẫn bị kẹt. Nếu cần xác minh application liveness, hãy dùng ping/pong của protocol và xác nhận pong trong deadline.

### 3.3. `observeOutput` và ý nghĩa writer idle

Một constructor của `IdleStateHandler` có tham số `observeOutput` để xét thay đổi của outbound buffer khi xác định writer idle. Nó hữu ích trong tình huống dữ liệu đã được ghi vào outbound buffer nhưng chưa tiến triển ra transport.

Không bật tham số này theo thói quen. Hãy xác định điều muốn phát hiện: không có lời gọi write mới, hay output đang bị kẹt và không tiến triển. Hai tình huống có ý nghĩa vận hành khác nhau.

## 4. Read timeout, write timeout và request deadline

Netty cung cấp các handler trong package `io.netty.handler.timeout`:

| Handler/cấu hình | Phát hiện | Hành vi cần biết |
| --- | --- | --- |
| `ReadTimeoutHandler` | Không có inbound read trong thời gian quy định | Phát `ReadTimeoutException` và đóng channel |
| `WriteTimeoutHandler` | Một write không hoàn tất trong thời gian quy định | Phát `WriteTimeoutException` và đóng channel khi write vượt hạn |
| `IdleStateHandler` | Read/write/all idle | Phát `IdleStateEvent`; ứng dụng quyết định hành động |
| `CONNECT_TIMEOUT_MILLIS` | Kết nối không thiết lập trong hạn định | Connect future thất bại theo timeout |

Ví dụ cấu hình:

~~~java
pipeline.addLast("read-timeout",
    new ReadTimeoutHandler(30, TimeUnit.SECONDS));

pipeline.addLast("write-timeout",
    new WriteTimeoutHandler(10, TimeUnit.SECONDS));
~~~

Đặt các handler ở vị trí có thể quan sát đúng các thao tác đọc/ghi cần đo. `ReadTimeoutHandler` thường phù hợp khi một channel phải tiếp tục nhận dữ liệu theo một quy tắc rõ ràng. Với WebSocket, streaming hoặc protocol có khoảng im lặng hợp lệ, cần thiết kế timeout tương ứng để không đóng channel đang hoạt động bình thường.

`WriteTimeoutHandler` quan sát thời gian hoàn tất write future. Một write hoàn tất không có nghĩa ứng dụng từ xa đã xử lý message. Nếu cần xác nhận response nghiệp vụ, dùng request ID và deadline riêng.

### 4.1. Timeout theo request

Một RPC client có thể có hàng trăm request đang chờ trên cùng channel. Một timeout toàn channel không thể thay thế timeout riêng cho từng request. Mỗi request cần:

1. Tạo correlation ID duy nhất trong phạm vi phù hợp.
2. Đăng ký pending state và scheduled deadline.
3. Khi response đến, tìm pending state và hủy timer.
4. Khi timer hết hạn, chỉ timeout request tương ứng nếu nó vẫn pending.
5. Khi channel đóng, hủy tất cả timer và hoàn tất pending request theo chính sách lỗi.

Nếu response và timer đến gần nhau, cả hai callback được xử lý tuần tự trên event loop của channel. Dùng thao tác remove pending state làm điểm quyết định: chỉ callback nào lấy được entry pending mới được quyền hoàn tất request.

Ví dụ minh họa cấu trúc tracker (các lớp `Response`, `RequestTimedOut` và cách trích correlation ID là kiểu ứng dụng):

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.concurrent.ScheduledFuture;

import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

public final class RequestDeadlineTracker extends ChannelInboundHandlerAdapter {
    private static final class Pending {
        ScheduledFuture<?> timeout;
    }

    private final Map<Long, Pending> pending = new HashMap<>();
    private final long timeoutMillis;

    public RequestDeadlineTracker(long timeoutMillis) {
        if (timeoutMillis <= 0) {
            throw new IllegalArgumentException("timeoutMillis must be positive");
        }
        this.timeoutMillis = timeoutMillis;
    }

    // Gọi trên EventLoop của channel.
    public void track(ChannelHandlerContext ctx, long requestId) {
        Pending state = new Pending();
        Pending old = pending.put(requestId, state);
        if (old != null && old.timeout != null) {
            old.timeout.cancel(false);
        }

        state.timeout = ctx.executor().schedule(() -> {
            // Chỉ timeout nếu entry vẫn là request mà timer này quản lý.
            if (pending.remove(requestId, state)) {
                ctx.fireUserEventTriggered(
                    new RequestTimedOut(requestId)
                );
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);
    }

    // Gọi khi response tương ứng được decode.
    public void complete(long requestId) {
        Pending state = pending.remove(requestId);
        if (state != null && state.timeout != null) {
            state.timeout.cancel(false);
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        cancelAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        cancelAll();
    }

    private void cancelAll() {
        for (Pending state : pending.values()) {
            if (state.timeout != null) {
                state.timeout.cancel(false);
            }
        }
        pending.clear();
    }
}
~~~

Các lưu ý khi đưa mẫu này vào ứng dụng:

- `track` và `complete` phải chạy trên cùng event loop để `HashMap` không bị truy cập đồng thời. Nếu được gọi từ thread khác, hãy chuyển thao tác qua `ctx.executor().execute(...)`.
- Khi nhận response, business/response handler phải gọi `complete(requestId)` trước khi chuyển tiếp hoặc hoàn tất request.
- Event `RequestTimedOut` cần handler phía sau xử lý: hoàn tất promise/request tương ứng, ghi metric hoặc áp dụng retry policy.
- Không tự retry mọi timeout. Retry chỉ an toàn khi thao tác có semantics idempotent hoặc có cơ chế chống thực thi trùng.
- Nếu cùng một ID được tái sử dụng, entry object `state` ngăn timer cũ timeout nhầm request mới. Tốt nhất correlation ID vẫn phải duy nhất trong vòng đời pending.
- Khi channel inactive, pending requests cũng phải được fail/cancel; chỉ hủy timer mà quên hoàn tất promise có thể làm caller chờ vô hạn.

## 5. Thiết kế kiểm thử theo ba lớp

Không nên dùng một loại test để chứng minh mọi hành vi thời gian. Chia kiểm thử thành ba lớp:

| Lớp | Công cụ | Xác minh tốt | Không xác minh đầy đủ |
| --- | --- | --- | --- |
| Unit test logic deadline | Fake clock/scheduler hoặc scheduler abstraction | Chính sách hết hạn, cancel, race, retry decision | Event pipeline và socket OS |
| Pipeline test | `EmbeddedChannel`, `runScheduledPendingTasks()` | Event handler, propagation, task được schedule/cancel trong channel | TCP keepalive, kernel buffer, packet timing thật |
| Integration test | Client/server socket thật, môi trường mạng kiểm soát | Connect/read/write timeout, đóng kết nối, transport behavior | Tính xác định tuyệt đối trên mọi máy |

Một kiểm thử tốt cần xác định **đồng hồ nào đang được kiểm soát**. Clock của ứng dụng, timer của Netty và thời gian kernel không nhất thiết là một nguồn thời gian có thể giả lập bằng cùng một công cụ.

## 6. Dùng `EmbeddedChannel` kiểm thử scheduled task

`EmbeddedChannel` chạy pipeline trong bộ nhớ và cung cấp các phương thức hữu ích:

- `runPendingTasks()` chạy các task đang chờ trong embedded event loop.
- `runScheduledPendingTasks()` chạy scheduled task đã đến hạn.
- `writeInbound(...)` đưa message vào inbound pipeline.
- `writeOutbound(...)` đưa message qua outbound pipeline.
- `readInbound()` / `readOutbound()` lấy message đã được chuyển tiếp.
- `finishAndReleaseAll()` kết thúc channel và giải phóng message còn nằm trong hàng đợi.

**Quan trọng:** `runScheduledPendingTasks()` không phải đồng hồ ảo và không tự tiến thời gian. Nó chạy task đã đến hạn theo clock mà embedded event loop sử dụng. Nếu task có delay 100 ms, test phải chờ thời gian thực tương ứng hoặc dùng abstraction clock/scheduler riêng cho logic nghiệp vụ.

### 6.1. Kiểm thử task chạy và task bị hủy

Ví dụ JUnit 5:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.util.concurrent.ScheduledFuture;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.BooleanSupplier;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

class ScheduledTaskTest {
    @Test
    void scheduledTaskRunsAfterDeadline() throws Exception {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger calls = new AtomicInteger();

        try {
            channel.eventLoop().schedule(
                calls::incrementAndGet, 20, TimeUnit.MILLISECONDS);

            waitAndRunScheduled(channel, () -> calls.get() == 1, 1000);

            assertEquals(1, calls.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void cancelledTaskDoesNotRun() throws Exception {
        EmbeddedChannel channel = new EmbeddedChannel();
        AtomicInteger calls = new AtomicInteger();

        try {
            ScheduledFuture<?> future = channel.eventLoop().schedule(
                calls::incrementAndGet, 40, TimeUnit.MILLISECONDS);

            assertTrue(future.cancel(false));

            Thread.sleep(60);
            channel.runScheduledPendingTasks();
            channel.runPendingTasks();

            assertEquals(0, calls.get());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    private static void waitAndRunScheduled(
            EmbeddedChannel channel, BooleanSupplier done,
            long timeoutMillis) throws Exception {
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

        while (!done.getAsBoolean() && System.nanoTime() < deadline) {
            channel.runScheduledPendingTasks();
            channel.runPendingTasks();
            channel.checkException();

            // Ví dụ ngắn cho integration test; không dùng trong EventLoop.
            Thread.sleep(2);
        }

        channel.runScheduledPendingTasks();
        channel.runPendingTasks();
        channel.checkException();
    }
}
~~~

Đây là mẫu minh họa nguyên tắc. Trong test đầu tiên, helper nên dừng sớm khi điều kiện đã đạt thay vì luôn đợi hết timeout; có thể truyền thêm predicate hoàn tất để giảm thời gian chạy suite. Test thứ hai chờ qua deadline rồi kiểm tra task không chạy.

Với suite lớn, không tạo delay dài hàng giây cho mỗi case. Hãy tách logic tính deadline thành thành phần nhận scheduler/clock có thể thay thế, test phần logic bằng thời gian giả lập, và chỉ giữ một số ít test tích hợp dùng timer thật để xác nhận wiring với Netty.

## 7. Kiểm thử idle event với `EmbeddedChannel`

Một probe nhỏ giúp quan sát event:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateEvent;

import java.util.ArrayList;
import java.util.List;

final class IdleEventProbe extends ChannelInboundHandlerAdapter {
    final List<IdleState> events = new ArrayList<>();

    @Override
    public void userEventTriggered(
            ChannelHandlerContext ctx, Object evt) throws Exception {
        if (evt instanceof IdleStateEvent) {
            events.add(((IdleStateEvent) evt).state());
        }
        ctx.fireUserEventTriggered(evt);
    }
}
~~~

Test reader idle:

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.timeout.IdleState;
import io.netty.handler.timeout.IdleStateHandler;
import org.junit.jupiter.api.Test;

import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.assertTrue;

class IdleStateHandlerTest {
    @Test
    void emitsReaderIdleEvent() throws Exception {
        IdleEventProbe probe = new IdleEventProbe();
        EmbeddedChannel channel = new EmbeddedChannel(
            new IdleStateHandler(30, 0, 0, TimeUnit.MILLISECONDS),
            probe
        );

        try {
            long deadline = System.nanoTime()
                + TimeUnit.SECONDS.toNanos(1);

            while (!probe.events.contains(IdleState.READER_IDLE)
                    && System.nanoTime() < deadline) {
                channel.runScheduledPendingTasks();
                channel.runPendingTasks();
                channel.checkException();
                Thread.sleep(2);
            }

            channel.runScheduledPendingTasks();
            channel.runPendingTasks();

            assertTrue(probe.events.contains(IdleState.READER_IDLE));
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

Test trên kiểm tra event thực sự đi qua pipeline. Nó dùng thời gian thực với một idle interval ngắn; không dùng cách này để kiểm thử hàng trăm chu kỳ hoặc deadline dài vì test có thể chậm và phụ thuộc scheduler của máy chạy CI.

### 7.1. Kiểm thử reader activity reset idle

Để kiểm tra read reset bộ đếm, có thể:

1. Chờ event `READER_IDLE` đầu tiên.
2. Ghi nhận thời điểm và gửi một inbound `ByteBuf` qua `writeInbound`.
3. Đọc message khỏi inbound queue và release đúng reference count.
4. Xác nhận event tiếp theo chỉ xuất hiện sau khoảng idle mới tính từ lần đọc.

Ví dụ thao tác với buffer:

~~~java
ByteBuf inbound = Unpooled.buffer(1).writeByte(0x01);
channel.writeInbound(inbound);

ByteBuf received = channel.readInbound();
ReferenceCountUtil.release(received);
~~~

Không bỏ qua bước release message trong test. `EmbeddedChannel` giữ message trong queue cho đến khi test đọc ra hoặc gọi `finishAndReleaseAll()`; quên giải phóng buffer có thể làm test suite rò rỉ reference-counted object và tạo nhiễu cho các test sau.

Khi kiểm tra thời điểm event thứ hai, hãy dùng deadline có biên độ hợp lý thay vì assert chính xác bằng số millisecond. Timer của hệ điều hành và CI có jitter; điều cần chứng minh là lần đọc reset idle, không phải độ chính xác microsecond.

## 8. Kiểm thử read timeout và request timeout

### 8.1. Read timeout

`ReadTimeoutHandler` có thể kiểm tra bằng `EmbeddedChannel` và một handler cuối pipeline thu exception:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

final class ExceptionProbe extends ChannelInboundHandlerAdapter {
    Throwable cause;

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        this.cause = cause;
        // Giữ lại trong probe để test assert; không phát tán tiếp.
    }
}
~~~

Test có thể thêm `new ReadTimeoutHandler(30, MILLISECONDS)` trước probe, chờ scheduled task hết hạn, chạy các task đến hạn và xác nhận exception là `ReadTimeoutException`. Cũng cần xác nhận channel đã đóng theo contract của handler. Khi viết test, không gọi `channel.checkException()` trước khi probe nhận exception nếu mục tiêu là giữ exception để assert.

### 8.2. Request timeout: kiểm tra cả hai nhánh

Một bộ test cho `RequestDeadlineTracker` nên bao phủ ít nhất:

| Trường hợp | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Response đến trước deadline | `track(id)` rồi `complete(id)` | Timer bị cancel, không phát timeout |
| Không có response | `track(id)` rồi chờ deadline | Timeout đúng ID |
| Response đến sát deadline | Chạy cả response và timer theo thứ tự khác nhau | Request chỉ hoàn tất một lần |
| Cùng ID được đăng ký lại | Tạo timer mới sau timer cũ | Timer cũ không timeout entry mới |
| Channel inactive | Đóng channel khi còn pending | Tất cả timer được cancel, pending được xử lý |
| Handler bị remove | Gỡ tracker khỏi pipeline | Không còn task giữ handler/channel |

Với race response/timeout, test cần khẳng định **at-most-once completion**. Không nên assert callback nào luôn thắng khi hai sự kiện có thời điểm gần nhau; điều cần bảo đảm là kết quả chỉ được phát một lần và pending map cuối cùng không còn entry.

### 8.3. Tránh response muộn làm hoàn tất request mới

Nếu request ID được tái sử dụng quá sớm, response cũ có thể ghép nhầm với request mới. Đây là lỗi correlation ở tầng protocol, không thể sửa chỉ bằng hủy timer. Dùng ID duy nhất đủ rộng, kiểm soát generation/version và xác thực trạng thái pending khi response đến.

## 9. Kiểm thử timeout của write và connect

### 9.1. Write timeout

Write timeout không đồng nghĩa với “peer không xử lý request”. Nó kiểm tra thời gian hoàn tất thao tác write ở tầng Netty/transport. Một số nguyên nhân write không hoàn tất:

- Socket send buffer bị đầy vì peer đọc chậm.
- Network hoặc transport bị nghẽn.
- Outbound queue của ứng dụng tăng liên tục.
- Write promise không được hoàn tất do handler tùy biến làm sai pipeline.

Dùng `WriteTimeoutHandler` để kiểm thử đường xử lý timeout, nhưng integration test với socket thật và peer đọc chậm mới giúp xác minh hành vi transport. Cần theo dõi `Channel.isWritable()`, pending outbound bytes và completion của `ChannelPromise` để hiểu backpressure.

### 9.2. Connect timeout

Client cấu hình:

~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(group)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 3000)
    .handler(clientInitializer);
~~~

Kết quả connect được biểu diễn bằng `ChannelFuture`. Test phải phân biệt:

- Connect thành công: channel active.
- Connect bị từ chối ngay: future thất bại sớm.
- Connect không thể hoàn tất trong deadline: future thất bại do timeout.
- DNS resolution timeout (nếu dùng hostname): có thể là giai đoạn khác với TCP connect, tùy resolver.

`EmbeddedChannel` không thiết lập TCP socket nên không thể chứng minh `CONNECT_TIMEOUT_MILLIS` thực sự hoạt động với kernel. Hãy dùng server thử nghiệm, địa chỉ/route được kiểm soát hoặc network fault injection trong integration test.

## 10. Vòng đời và cleanup của timer

Timer có thể giữ tham chiếu tới channel, handler, request hoặc payload. Nếu không hủy đúng lúc, hệ thống có thể giữ bộ nhớ lâu hơn cần thiết hoặc chạy callback sau khi nghiệp vụ đã kết thúc.

Các điểm cần rà soát:

- **Response đến:** cancel deadline của request.
- **Request bị cancel:** cancel timer và hoàn tất pending state theo contract.
- **Channel inactive:** fail/cancel mọi request còn chờ, hủy heartbeat và timer của channel.
- **Handler removed:** hủy task do handler sở hữu.
- **Reconnect:** không để task của channel cũ tác động channel mới.
- **Scheduled task định kỳ:** giữ future và cancel khi dừng; nếu callback ném exception, xác định chính sách dừng hay tiếp tục.
- **Payload:** timer thường chỉ cần giữ ID/state tối thiểu; tránh capture cả message lớn trong lambda nếu không cần.

Không gọi `cancel(false)` rồi mặc định callback không thể chạy. Nếu callback đã bắt đầu, cancellation không thể thu hồi công việc đang chạy. Dùng trạng thái pending/generation để callback xác minh nó còn quyền tác động trước khi hoàn tất request hoặc đóng channel.

## 11. Tránh test flaky và lỗi do EventLoop bị block

### 11.1. Vì sao test thời gian dễ flaky?

- CI runner có tải CPU cao, khiến task chạy muộn.
- Dùng deadline quá ngắn, sát độ phân giải timer.
- Test ngủ đúng bằng timeout rồi assert ngay, trong khi scheduler chưa được chạy.
- Task chưa được bơm bằng `runScheduledPendingTasks()`/`runPendingTasks()`.
- Một test trước đó để lại task hoặc channel chưa đóng.
- Dùng chung một handler có state giữa nhiều `EmbeddedChannel`.
- Thứ tự callback được giả định cố định dù response và timeout cạnh tranh.

Cách cải thiện:

1. Dùng fake clock/scheduler cho logic deadline thuần.
2. Giữ test timer Netty thật ngắn nhưng có khoảng chờ và deadline rộng hơn nhiều lần chu kỳ.
3. Poll theo điều kiện hoàn tất, không sleep một khoảng cố định rồi giả định callback đã chạy.
4. Gọi `checkException()` để phát hiện lỗi pipeline.
5. Đóng channel và giải phóng message trong `finally`.
6. Không dùng chung handler có state; tạo instance mới cho từng channel.
7. Tránh assert timestamp chính xác; assert quan hệ thứ tự và giới hạn hợp lý.

### 11.2. Timer bị trễ do block event loop

Nếu một handler gọi `Thread.sleep`, `Future.get()`, truy vấn DB đồng bộ hoặc xử lý CPU nặng trên event loop, scheduler không thể thực thi đúng thời điểm dự kiến. Khi đó read idle, write idle và request timeout có thể cùng bị trễ.

Một test hữu ích là cố ý tạo một handler chậm trong môi trường kiểm thử, quan sát event loop lag và xác nhận timer không được xem là đồng hồ realtime tuyệt đối. Sau đó chuyển tác vụ blocking sang executor khác và đưa kết quả trở lại event loop qua `ctx.executor().execute(...)`.

Không “sửa” timer bị trễ bằng cách giảm timeout liên tục. Cần tìm nguyên nhân scheduler không được chạy: event loop bị block, CPU saturation, task queue quá dài hay host quá tải.

## 12. Ma trận kiểm thử đề xuất

| Thành phần | Test tối thiểu | Bằng chứng cần lưu |
| --- | --- | --- |
| Scheduled task | Task chạy sau deadline; task bị cancel không chạy | Số lần callback, trạng thái future |
| Periodic task | Chạy nhiều chu kỳ; cancel dừng chu kỳ sau | Số lần chạy, trạng thái channel |
| IdleStateHandler | Reader/writer/all idle phát đúng event | Loại event, thứ tự, first/subsequent |
| Idle reset | Read/write activity cập nhật thời gian idle | Khoảng thời gian giữa các event |
| ReadTimeoutHandler | Không read thì timeout; có read thì deadline reset | Exception, trạng thái channel |
| WriteTimeoutHandler | Write không hoàn tất trong hạn định | Promise, exception, trạng thái channel |
| Request deadline | Response cancel timer; timeout đúng ID | Pending count, callback count |
| Channel cleanup | Close/remove hủy task | Không callback sau cleanup |
| Connect timeout | Kết nối chậm thất bại trong deadline | Connect future và elapsed time |
| EventLoop responsiveness | Callback ngắn không làm trễ task khác | Event loop lag, task delay |

Khi chạy trên CI, nhóm test dùng timer thực nên được đánh dấu và theo dõi thời gian chạy riêng. Test logic deadline bằng clock giả có thể chạy nhanh và ổn định hơn nhiều.

## 13. Ví dụ lỗi thường gặp và cách sửa

| Lỗi | Nguyên nhân | Cách sửa |
| --- | --- | --- |
| Timeout vẫn xảy ra sau khi response về | Quên cancel future hoặc response không tìm đúng correlation ID | Remove pending entry và cancel timer khi response được ghép |
| Timer cũ timeout request mới | Tái sử dụng ID và callback chỉ kiểm tra key | Captured pending state/generation, chỉ remove đúng entry |
| Idle event không tới handler | Sai thứ tự pipeline hoặc handler không propagate user event | Đặt handler đúng vị trí, gọi `fireUserEventTriggered` |
| Test idle không ổn định | Dùng timeout quá ngắn, không chạy scheduled tasks | Tăng khoảng chờ, poll condition, cleanup channel |
| Timer bị trễ hàng loạt | EventLoop bị block hoặc quá tải | Chuyển blocking work khỏi event loop, đo event loop lag |
| Channel đóng nhưng task còn giữ object | Không cancel future trong channelInactive/handlerRemoved | Cleanup mọi future do handler sở hữu |
| Dùng ReadTimeoutHandler cho RPC deadline | Read timeout theo channel, không theo request | Timer riêng cho từng correlation ID |
| Dùng EmbeddedChannel để test TCP keepalive | EmbeddedChannel không tạo socket OS | Integration test trên socket thật và OS phù hợp |

## 14. Bài tập thực hành

### Bài tập 1 — Scheduled task và cancellation

Tạo `EmbeddedChannel`, schedule một task tăng counter sau 50 ms. Viết test chờ task chạy rồi xác nhận counter bằng 1. Tạo task thứ hai và cancel trước deadline; sau khi chạy scheduled tasks, xác nhận counter không tăng. Đảm bảo channel được cleanup trong `finally`.

### Bài tập 2 — Reader idle và reset

Gắn `IdleStateHandler` với reader idle 100 ms và `IdleEventProbe`. Chờ event đầu tiên, gửi một inbound buffer giả lập, release buffer sau khi lấy khỏi inbound queue. Xác nhận event tiếp theo được tính từ lần đọc mới. Thực hiện test nhiều lần để đánh giá độ ổn định trên CI.

### Bài tập 3 — Heartbeat ping/pong

Xây dựng handler phát ping khi writer idle. Tạo test inbound pong để cập nhật trạng thái liveness. Thử ba trường hợp: pong đúng hạn, pong đến muộn và không có pong. Xác nhận chỉ trường hợp hết deadline mới đóng channel; event được propagate đúng nếu pipeline cần quan sát.

### Bài tập 4 — Request timeout race

Tạo tracker cho hai request có ID khác nhau. Cho request thứ nhất nhận response trước hạn, request thứ hai hết hạn. Đăng ký lại một ID trong test riêng và chứng minh callback timer cũ không thể timeout entry mới. Xác nhận mỗi request chỉ được hoàn tất một lần.

### Bài tập 5 — EventLoop bị block

Trong test cô lập, tạo một callback chậm có chủ ý và đo độ trễ của scheduled task khác trên cùng event loop. Chuyển tác vụ chậm sang executor riêng rồi so sánh. Không dùng phép thử block này trong test suite chạy song song thông thường nếu nó gây nhiễu các test khác.

## 15. Ghi nhớ

- Scheduled task chạy trên executor/event loop đã đăng ký; callback cần ngắn, không blocking.
- `IdleStateHandler` phát event reader, writer hoặc all idle; event chỉ phản ánh hoạt động quan sát được tại pipeline.
- `ReadTimeoutHandler` là timeout đọc của channel; request deadline cần timer riêng theo correlation ID.
- Response, timeout, cancel, channel inactive và handler removal đều phải có quy tắc cleanup.
- `EmbeddedChannel` kiểm tra pipeline và scheduled task đã đến hạn; nó không thay thế test TCP/kernel trên socket thật.
- `runScheduledPendingTasks()` không tiến thời gian giả lập; test timer thật cần chờ và có deadline bao dung.
- Race giữa response và timeout phải bảo đảm mỗi request chỉ hoàn tất một lần.
- EventLoop bị block làm trễ timer; hãy đo và xử lý nguyên nhân ở callback, queue và executor.

## Tài liệu tham khảo

- Netty 4.1 API — `EventLoop`: https://netty.io/4.1/api/io/netty/channel/EventLoop.html
- Netty 4.1 API — `EmbeddedChannel`: https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html
- Netty 4.1 API — `IdleStateHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html
- Netty 4.1 API — `IdleStateEvent`: https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateEvent.html
- Netty 4.1 API — `ReadTimeoutHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html
- Netty 4.1 API — `WriteTimeoutHandler`: https://netty.io/4.1/api/io/netty/handler/timeout/WriteTimeoutHandler.html
