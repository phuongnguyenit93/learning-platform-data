# Xử lý client đóng kết nối trong lúc server đang ghi

> **Chương:** TCP server  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu EventLoop, Channel, pipeline handler, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Client có thể đóng socket bất kỳ lúc nào: trước khi server nhận request, trong lúc server đang tạo response, khi dữ liệu còn nằm trong outbound buffer, hoặc ngay sau khi một write Future báo thành công. Vì vậy, server không thể giả định rằng **Channel còn active lúc bắt đầu ghi thì sẽ còn active tới khi ghi xong**.

Trong Netty, cách xử lý đúng là phối hợp ba tín hiệu: **lifecycle event của Channel**, **kết quả `ChannelFuture` của từng lần ghi**, và **quyền sở hữu buffer đang nằm ở đâu**. `channelInactive()` cho biết Channel đã đóng; write Future cho biết thao tác ghi do Netty quản lý thành công hay thất bại; còn queue riêng của ứng dụng phải được chính ứng dụng dọn khi client rời đi.

Bài này đi từ FIN/RST và half-close của TCP tới race condition giữa kiểm tra `isActive()` và ghi dữ liệu, rồi xây dựng handler có queue bounded, tạm dừng theo backpressure và giải phóng buffer đúng cách khi client đóng kết nối.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt FIN, RST, half-close và trường hợp đường mạng mất kết nối nhưng chưa phát hiện được.
2. Giải thích vì sao `channel.isActive()` chỉ là ảnh chụp trạng thái, không bảo đảm write kế tiếp thành công.
3. Theo dõi `ChannelFuture` của `write()/writeAndFlush()` và xử lý write failure bất đồng bộ.
4. Phân biệt `channelInactive()`, `exceptionCaught()` và các sự kiện half-close.
5. Hiểu Netty xử lý các write đang pending khi Channel đóng.
6. Phân biệt `ByteBuf` đã chuyển cho outbound pipeline với buffer còn nằm trong queue do ứng dụng quản lý.
7. Dừng producer, hủy công việc còn pending và giải phóng queue khi client disconnect.
8. Kết hợp write watermark, `isWritable()` và `channelWritabilityChanged()` để hạn chế outbound backlog.
9. Kiểm thử cleanup bằng `EmbeddedChannel` và kiểm tra hành vi TCP thật bằng integration test.
10. Thiết kế metric/log đủ để phân biệt client disconnect thông thường với lỗi ghi và lỗi hệ thống.

## 2. Client đóng kết nối có thể xảy ra ở những thời điểm nào?

Một response có thể đi qua các bước:

~~~text
Server nhận request
    |
    v
Tạo response / đọc dữ liệu / sinh các chunk
    |
    v
Đưa ByteBuf vào outbound pipeline
    |
    v
Netty ghi xuống socket và kernel send buffer
    |
    v
TCP truyền dữ liệu qua mạng
    |
    v
Client nhận bytes và xử lý ở tầng ứng dụng
~~~

Client có thể đóng kết nối ở bất kỳ điểm nào trong chuỗi. Mỗi điểm tạo ra biểu hiện khác nhau:

| Thời điểm client đóng | Điều server có thể quan sát | Việc server cần làm |
| --- | --- | --- |
| Trước khi request tới | Có thể không có child Channel hoặc request chưa hoàn chỉnh. | Dọn state của connection khi Channel đóng. |
| Trong lúc server xử lý request | `channelInactive()` có thể đến trong khi worker còn chạy. | Yêu cầu dừng công việc, bỏ kết quả muộn. |
| Khi response còn trong queue ứng dụng | Channel inactive hoặc write không còn được phép. | Release các buffer chưa handoff. |
| Sau khi `writeAndFlush()` đã gọi | Write Future có thể thành công hoặc thất bại tùy thời điểm/kernel. | Theo dõi Future; không release lại buffer đã giao. |
| Sau khi write Future success | Client có thể đóng trước khi ứng dụng client đọc/xử lý response. | Không coi write success là ACK nghiệp vụ. |
| Đường mạng mất im lặng | Server có thể chưa biết client đã biến mất. | Dùng timeout, heartbeat hoặc TCP keepalive theo nhu cầu. |

**Không có một callback duy nhất báo mọi trường hợp client đóng ngay tại thời điểm vật lý socket phía client biến mất.** TCP và OS cần thời gian để phát hiện; khi đã được Netty thông báo, Channel lifecycle và write Future mới phản ánh trạng thái quan sát được tại server.

## 3. FIN, RST và half-close trong TCP

### FIN — peer đóng chiều gửi

FIN báo rằng peer không còn gửi thêm bytes theo chiều đó. TCP là full-duplex, nên đóng một chiều gửi không nhất thiết đồng nghĩa chiều còn lại đã bị đóng ngay lập tức.

Ví dụ client gọi `shutdownOutput()`:

~~~text
Client -- FIN --> Server
Client <-- response -- Server
~~~

Client đã báo không gửi request mới, nhưng vẫn có thể tiếp tục đọc response. Đây là **half-close** hợp lệ của TCP.

Nếu client gọi `Socket.close()` hoàn toàn, ứng dụng thường không còn tiếp tục đọc response; tuy nhiên cách TCP/OS biểu hiện và thời điểm server phát hiện còn phụ thuộc trạng thái socket và dữ liệu đang truyền.

### RST — reset kết nối

RST báo kết nối bị reset. Server có thể thấy lỗi như `Connection reset`, `Connection reset by peer` hoặc một nguyên nhân I/O tương ứng. RST thường khiến thao tác đọc/ghi đang diễn ra thất bại nhanh hơn FIN, nhưng chi tiết exception phụ thuộc OS, transport và thời điểm.

### Mất mạng không có FIN/RST

Nếu client mất nguồn, mạng bị blackhole hoặc route bị đứt, server có thể không nhận được FIN/RST. Channel có thể vẫn được xem là active trong một khoảng thời gian. Khi đó cần timeout đọc, heartbeat ở tầng ứng dụng hoặc TCP keepalive phù hợp.

| Tín hiệu | Ý nghĩa | Có bảo đảm phát hiện ngay không? |
| --- | --- | --- |
| FIN | Peer đóng chiều gửi. | Không; server phát hiện khi TCP nhận được FIN. |
| RST | Kết nối bị reset. | Không; cần RST tới được server. |
| `channelInactive()` | Netty đã chuyển Channel sang inactive/đóng. | Đây là lifecycle event ở phía server, không phải timestamp chính xác lúc client gọi close. |
| Write Future failure | Thao tác ghi do Netty quản lý thất bại. | Chỉ xuất hiện khi lỗi ghi được phát hiện. |
| Heartbeat/timeout | Ứng dụng suy ra peer không phản hồi đúng hạn. | Phụ thuộc deadline và chính sách heartbeat. |

### Half-close trong Netty

Với TCP socket Channel, `ChannelOption.ALLOW_HALF_CLOSURE` có thể cho phép Channel tiếp tục tồn tại sau khi peer đóng chiều gửi. Khi bật, pipeline có thể nhận `ChannelInputShutdownEvent`; sau khi đọc hết dữ liệu còn lại có thể nhận `ChannelInputShutdownReadComplete`.

Nếu không bật half-closure, remote input shutdown thường dẫn tới Channel đóng theo hành vi mặc định của transport. Nếu bật, ứng dụng phải tự quyết định liệu còn cho phép ghi response hay không, và khi nào đóng hẳn Channel. Không giữ kết nối half-closed vô thời hạn.

Ví dụ cấu hình child option:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true);
~~~

Chỉ bật khi protocol cần kiểu request/response mà client có thể kết thúc chiều gửi rồi vẫn chờ response. Với client đóng hoàn toàn và không còn đọc dữ liệu, half-close không làm cho response tự đến ứng dụng client.

## 4. Vì sao isActive() không bảo đảm write thành công?

Mẫu sau không an toàn:

~~~java
if (ctx.channel().isActive()) {
    ctx.writeAndFlush(response);
}
~~~

Giữa phép kiểm tra `isActive()` và thao tác write, peer có thể đóng kết nối; EventLoop cũng có thể xử lý close event trước khi write được flush. Ngược lại, Channel có thể vẫn active khi server chưa phát hiện peer đã biến mất.

`isActive()` hữu ích để **tránh công việc rõ ràng không cần thiết**, nhưng không phải một phép kiểm tra nguyên tử với write. Hãy gọi write theo luồng bình thường và quan sát `ChannelFuture`:

~~~java
ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener(future -> {
    if (future.isSuccess()) {
        // Netty hoàn tất thao tác ghi theo contract của transport.
    } else {
        Throwable cause = future.cause();
        // Ghi metric/log và áp dụng policy lỗi.
    }
});
~~~

Write Future là kết quả đáng tin cậy nhất cho **thao tác ghi cụ thể** mà Netty theo dõi. Nó không chứng minh peer đã đọc bytes, parse request hoặc commit dữ liệu nghiệp vụ.

## 5. Write success không phải application ACK

Khi `writeAndFlush()` báo success, Netty đã hoàn tất việc ghi theo contract của Channel/transport. Với TCP, điều này thường gắn với việc bytes đã được chấp nhận bởi đường gửi local/kernel, không phải xác nhận từ code phía client.

Ví dụ:

1. Server ghi `PAYMENT_OK\n`.
2. Write Future thành công vì dữ liệu đã được chuyển qua tầng gửi local.
3. Client reset connection trước khi ứng dụng client đọc dòng đó.
4. Server không thể kết luận client đã nhận và hiển thị `PAYMENT_OK`.

Nếu nghiệp vụ cần biết client đã xử lý response, protocol phải có ACK/correlation ID riêng:

~~~text
Server -> Client: RESULT requestId=42 status=OK
Client -> Server: ACK requestId=42
~~~

ACK cũng cần timeout, retry và idempotency policy. Không dùng `ChannelFuture.isSuccess()` thay cho ACK ở tầng nghiệp vụ.

## 6. Write Future thất bại: xử lý tại đúng thao tác ghi

Mỗi lần gọi `write()` hoặc `writeAndFlush()` trả về một `ChannelFuture`. Nếu Channel đóng khi message còn pending, Future tương ứng có thể thất bại với nguyên nhân như:

- `ClosedChannelException` khi Channel đã đóng.
- `IOException` hoặc exception transport cụ thể khi socket không thể ghi.
- `Connection reset` / `Broken pipe` tùy OS, trạng thái TCP và thời điểm phát hiện.

Không nên phụ thuộc vào đúng chuỗi message exception trên mọi hệ điều hành. Hãy dựa vào `future.isSuccess()` và `future.cause()`, ghi nhận loại lỗi cùng trạng thái Channel, rồi áp dụng chính sách.

`ChannelOption.AUTO_CLOSE` mặc định là `true` trong Netty 4.2: Channel được đóng tự động khi write failure xảy ra. Nếu ứng dụng chủ động tắt option này, nó phải tự quyết định Channel có thể tiếp tục dùng hay phải đóng sau lỗi ghi. Dù dùng mặc định nào, vẫn cần listener để ghi nhận Future failure và dọn state/queue do ứng dụng sở hữu.

~~~java
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener(future -> {
    if (!future.isSuccess()) {
        Throwable cause = future.cause();
        metrics.incrementWriteFailure();
        logger.debug("Write failed for {}: {}",
            future.channel().id(), cause.toString());
        future.channel().close();
    }
});
~~~

`metrics` và `logger` là thành phần ứng dụng. Ví dụ này chọn đóng Channel khi write thất bại; hệ thống thật có thể phân loại lỗi, giảm log cho disconnect bình thường và chỉ alert các lỗi bất thường. Không log toàn bộ stack trace ở mức ERROR cho mọi client đóng socket, vì disconnect có thể là hành vi bình thường.

**Một write Future cho một write:** nếu server gửi 10 chunk, theo dõi 10 Future hoặc gom logic completion theo response. Một Future thành công không thay thế kết quả của các write khác.

## 7. ByteBuf nào Netty sẽ dọn, ByteBuf nào ứng dụng phải dọn?

Đây là ranh giới ownership quan trọng nhất khi client đóng trong lúc ghi:

~~~text
Ứng dụng tạo ByteBuf
       |
       v
Queue riêng của ứng dụng
       |  ownership: ứng dụng
       |
       +-- client đóng / request bị hủy / queue drop
       |       |
       |       +--> ứng dụng release buffer chưa handoff
       |
       +-- ctx.writeAndFlush(buf)
               |
               v
         Outbound pipeline / ChannelOutboundBuffer
               |  ownership: Netty
               |
               +-- write thành công → Netty release theo lifecycle
               |
               +-- Channel đóng / write thất bại → Netty xử lý pending
                   message và hoàn tất Promise tương ứng
~~~

Khi gọi `ctx.writeAndFlush(buf)`, ứng dụng chuyển reference đó cho outbound pipeline. Sau handoff:

- Không gọi `buf.release()` trong write listener, kể cả khi Future thất bại.
- Không giữ hoặc mutate buffer đã giao cho Netty.
- Nếu cần một bản riêng để audit/retry, copy hoặc retain **trước** handoff và quản lý reference riêng.
- Buffer còn nằm trong queue do ứng dụng quản lý vẫn thuộc trách nhiệm ứng dụng; phải release khi client đóng, handler bị remove, queue overflow hoặc task bị hủy.

Netty quản lý các message đã được nhận vào outbound buffer, kể cả khi Channel đóng trước khi write hoàn tất. Ứng dụng không được release lại reference đã handoff chỉ vì nhận `channelInactive()` hoặc write failure; làm vậy có thể double-release.

`ChannelOutboundBuffer` là cấu trúc nội bộ của transport để giữ pending outbound writes. Ứng dụng nên dùng `ChannelFuture`, `Channel.isWritable()` và lifecycle handler; không truy cập trực tiếp cấu trúc nội bộ này.

## 8. channelInactive và exceptionCaught có vai trò khác nhau

`channelInactive()` là lifecycle event báo Channel đã chuyển sang inactive. Đây là nơi thích hợp để dọn **state gắn với connection**:

- Đánh dấu producer không được tạo thêm response.
- Hủy worker/task còn có thể dừng.
- Release các ByteBuf còn trong queue ứng dụng.
- Xóa request registry, timer và correlation state thuộc Channel.
- Ghi metric số connection đóng và số buffer/request bị bỏ.

`exceptionCaught()` nhận exception được pipeline chuyển tới handler. Exception có thể xảy ra trước khi Channel inactive; handler cần phân loại lỗi, đóng Channel theo policy và cleanup state. Không phải mọi disconnect đều nhất thiết đi qua cùng một exception callback có ích cho business logic.

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    stopProducing();
    releaseApplicationQueue();
    ctx.fireChannelInactive();
}

@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    recordFailure(cause);
    stopProducing();
    releaseApplicationQueue();
    ctx.close();
}
~~~

`stopProducing()`, `releaseApplicationQueue()` và `recordFailure()` là logic ứng dụng. Trong handler thật, cleanup nên idempotent vì nhiều đường kết thúc có thể cùng yêu cầu dừng. Với `SimpleChannelInboundHandler`, đừng nhầm auto-release của inbound message với queue ByteBuf do handler tự tạo và giữ.

## 9. Half-close event và quyết định có tiếp tục ghi hay không

Nếu cấu hình `ALLOW_HALF_CLOSURE=true`, peer có thể gửi FIN ở chiều gửi nhưng vẫn giữ chiều nhận để chờ response. Khi đó `channelInactive()` chưa nhất thiết xảy ra ngay tại input shutdown; pipeline có thể nhận sự kiện `ChannelInputShutdownEvent`.

Ví dụ xử lý event:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.socket.ChannelInputShutdownEvent;

@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event == ChannelInputShutdownEvent.INSTANCE) {
        // Peer đã đóng chiều gửi.
        // Có thể kết thúc việc parse request và hoàn tất response cuối.
        finishRequestSide(ctx);
        return;
    }
    ctx.fireUserEventTriggered(event);
}
~~~

`finishRequestSide(ctx)` là logic ứng dụng. Có thể hoàn tất response cuối nếu protocol cho phép; sau đó đóng Channel khi outbound response đã hoàn tất hoặc deadline kết thúc. Không tiếp tục chờ request mới từ peer đã gửi FIN.

Nếu half-closure không được bật, remote input shutdown thường làm Channel đóng và `channelInactive()` dọn connection. Với client đóng hoàn toàn, server không nên cố giữ socket mở chỉ để thử ghi tiếp.

## 10. Race condition: write, close và callback

Ba sự kiện có thể xảy ra gần nhau:

1. Producer chuẩn bị response.
2. Client đóng kết nối.
3. EventLoop nhận close/error event và gọi `channelInactive()`.
4. Producer vẫn cố gửi response.
5. Write Future thất bại hoặc có thể thành công nếu dữ liệu đã được chấp nhận trước khi close được phát hiện.

~~~mermaid
sequenceDiagram
    participant Worker as Response producer
    participant Loop as Netty EventLoop
    participant Client
    Worker->>Loop: submit response
    Client->>Loop: FIN/RST được OS báo
    Loop->>Loop: channelInactive / close
    Loop->>Loop: xử lý write nếu còn pending
    Loop-->>Worker: write Future complete/fail
    Note over Worker,Loop: Không dựa vào isActive() snapshot
~~~

### Quy tắc giảm race

- State của một Channel nên được thay đổi trên EventLoop của Channel đó nếu có thể.
- Worker chỉ tạo dữ liệu độc lập (ví dụ `byte[]`), rồi post kết quả về `ctx.executor()`.
- Trên EventLoop, kiểm tra state và Channel active trước khi **bắt đầu handoff**; vẫn phải xử lý write Future failure.
- `channelInactive()` đánh dấu dừng, hủy producer và release queue chưa handoff.
- Write listener không release message đã handoff; Netty quản lý reference đó.
- Không chờ worker bằng `sync()/get()` trong EventLoop.

`isActive()` là kiểm tra hữu ích để bỏ công việc muộn, nhưng **không thể khóa peer ở đầu bên kia**. Kết quả cuối vẫn phải được xác định bởi write Future và protocol ACK nếu nghiệp vụ cần xác nhận.

## 11. Ví dụ handler: queue bounded và dọn khi client đóng

Handler dưới đây minh họa một response gồm nhiều chunk. Queue ứng dụng giữ tối đa 8 buffer; handler chỉ chuyển buffer sang outbound khi Channel còn active và writable. Khi Channel đóng, nó release phần queue chưa handoff. Các buffer đã chuyển qua `writeAndFlush()` thuộc outbound pipeline và không được handler release lại.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.ChannelInputShutdownEvent;

import java.nio.charset.StandardCharsets;
import java.util.ArrayDeque;
import java.util.Queue;

final class BoundedChunkWriter extends SimpleChannelInboundHandler<String> {
    private static final int MAX_CHUNKS = 8;

    // Chỉ truy cập queue/state này trên EventLoop của Channel.
    private final Queue<ByteBuf> pending = new ArrayDeque<>();
    private boolean closed;
    private boolean responseInProgress;
    private boolean inputShutdown;
    private int writesInFlight;

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed || inputShutdown || !ctx.channel().isActive()) {
            return;
        }
        // Demo chỉ cho phép một response tại một thời điểm trên connection.
        if (responseInProgress) {
            ctx.close();
            return;
        }

        responseInProgress = true;
        for (int i = 0; i < MAX_CHUNKS; i++) {
            ByteBuf chunk = ctx.alloc().buffer();
            try {
                chunk.writeCharSequence(
                    request + ":chunk-" + i + "\n",
                    StandardCharsets.UTF_8);
                pending.add(chunk); // App còn sở hữu cho tới khi write.
            } catch (RuntimeException | Error failure) {
                chunk.release();
                releasePending();
                responseInProgress = false;
                throw failure;
            }
        }
        drain(ctx);
    }

    private void drain(ChannelHandlerContext ctx) {
        if (closed) {
            return;
        }
        if (!ctx.channel().isActive()) {
            stopAndReleasePending();
            return;
        }

        while (!closed && ctx.channel().isActive()
                && ctx.channel().isWritable()) {
            ByteBuf next = pending.poll();
            if (next == null) {
                finishResponseIfDrained(ctx);
                return;
            }

            writesInFlight++;
            ChannelFuture write = ctx.writeAndFlush(next);
            write.addListener(future -> {
                writesInFlight--;
                if (!future.isSuccess()) {
                    // next đã handoff; không release next tại đây.
                    stopAndReleasePending();
                    ctx.close();
                    return;
                }
                finishResponseIfDrained(ctx);
            });
        }
        // Channel đã unwritable: giữ phần còn lại trong bounded app queue.
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        if (ctx.channel().isWritable()) {
            drain(ctx);
        }
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopAndReleasePending();
        ctx.fireChannelInactive();
    }

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
        if (event == ChannelInputShutdownEvent.INSTANCE) {
            inputShutdown = true;
            finishResponseIfDrained(ctx);
            return;
        }
        ctx.fireUserEventTriggered(event);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stopAndReleasePending();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        stopAndReleasePending();
        ctx.close();
    }

    private void stopAndReleasePending() {
        closed = true;
        responseInProgress = false;
        releasePending();
    }

    private void finishResponseIfDrained(ChannelHandlerContext ctx) {
        if (pending.isEmpty() && writesInFlight == 0) {
            responseInProgress = false;
            if (inputShutdown && ctx.channel().isActive()) {
                ctx.close(); // Đã gửi response cuối sau half-close.
            }
        }
    }

    private void releasePending() {
        ByteBuf buffer;
        while ((buffer = pending.poll()) != null) {
            buffer.release(); // Chỉ release buffer chưa handoff.
        }
    }

    int pendingChunkCount() {
        return pending.size();
    }
}
~~~

### Vì sao handler này xử lý disconnect đúng?

1. `pending` chỉ chứa buffer mà handler còn sở hữu. Khi lấy buffer ra khỏi queue và gọi `ctx.writeAndFlush(next)`, ownership được chuyển cho Netty.
2. Nếu Channel trở nên unwritable, vòng `drain` dừng và giữ các buffer còn lại trong queue có giới hạn.
3. Khi client đóng, `channelInactive()` gọi `stopAndReleasePending()` để release phần queue chưa gửi.
4. Nếu một write Future thất bại, handler dừng producer, dọn queue còn lại và đóng Channel.
5. Write listener **không release `next`** vì buffer đó đã handoff. Netty quản lý buffer đã nhận, kể cả khi Channel đóng lúc write còn pending.
6. `writesInFlight` ngăn handler coi response đã hoàn tất chỉ vì queue rỗng trong khi write Future cuối còn pending.

Đây là handler demo cho **một response đơn giản, một request tại một thời điểm**. Nếu client gửi request thứ hai khi response trước chưa hoàn tất, handler đóng connection để giữ giới hạn rõ ràng. Production có thể dùng request ID và queue theo từng response, nhưng phải đặt giới hạn tổng số bytes đang chờ.

**Giới hạn quan trọng:** queue chỉ giới hạn các buffer còn ở phía ứng dụng. Khi handler handoff nhiều buffer, outbound pending bytes vẫn có thể tăng tới write watermark; vì vậy cần giới hạn kích thước chunk, tổng response và số response đồng thời.

## 12. Cấu hình write watermark và phản ứng với backpressure

Netty theo dõi pending outbound bytes của Channel. Khi vượt high watermark, Channel có thể chuyển sang `isWritable()==false`; khi giảm xuống dưới low watermark, Channel có thể trở lại writable và phát `channelWritabilityChanged()`.

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(
        ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(16 * 1024, 32 * 1024));
~~~

Ví dụ đặt low watermark 16 KiB và high watermark 32 KiB. Đây chỉ là giá trị minh họa; cần đo theo throughput, chunk size, số kết nối và memory budget.

Ghép cấu hình này với pipeline handler:

~~~java
ServerBootstrap bootstrap = new ServerBootstrap()
    .childOption(ChannelOption.ALLOW_HALF_CLOSURE, true)
    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
        new WriteBufferWaterMark(16 * 1024, 32 * 1024))
    .childHandler(new ChannelInitializer<SocketChannel>() {
        @Override
        protected void initChannel(SocketChannel ch) {
            ch.pipeline()
                .addLast(new LineBasedFrameDecoder(8192))
                .addLast(new StringDecoder(StandardCharsets.UTF_8))
                .addLast(new BoundedChunkWriter());
        }
    });
~~~

Đây là phần cấu hình child pipeline; server vẫn cần cấu hình boss/worker group, Channel class và bind như bài TCP server cơ bản. Khi bật half-close, `BoundedChunkWriter` nhận `ChannelInputShutdownEvent`, ngừng nhận request mới và đóng Channel sau khi response cuối đã drain hết write Future. Nếu protocol không cần half-close, bỏ child option và xử lý remote input shutdown theo chính sách đóng Channel mặc định.

| Trạng thái | Hành động producer |
| --- | --- |
| `channel.isWritable()==true` | Có thể drain thêm từ queue trong giới hạn. |
| `channel.isWritable()==false` | Tạm dừng đẩy buffer mới; giữ queue bounded hoặc dừng tạo response. |
| `channelWritabilityChanged()` báo writable | Tiếp tục drain phần còn chờ. |
| Channel inactive | Dừng producer và release queue chưa handoff. |
| `ChannelInputShutdownEvent` | Peer đã đóng chiều gửi; hoàn tất response cuối nếu half-close được bật. |
| Queue ứng dụng đạt giới hạn | Từ chối request, giảm tốc producer hoặc đóng Channel theo protocol; release buffer bị drop. |

**Watermark không phải hard memory cap.** Một vòng drain có thể đã handoff nhiều write trước khi trạng thái unwritable được quan sát; queue riêng, TLS buffers, decoder cumulation và các worker payload cũng nằm ngoài con số outbound watermark. Hãy giới hạn cả ứng dụng queue và số response đồng thời.

## 13. Worker bất đồng bộ: dừng tính toán và bỏ kết quả muộn

Nếu tạo response cần truy vấn database, đọc file hoặc tính toán nặng, không chạy công việc đó trên EventLoop. Khi client đóng giữa chừng:

1. `channelInactive()` đánh dấu connection đã dừng.
2. Hủy worker Future nếu task còn có thể hủy.
3. Worker cần kiểm tra interruption/cancellation token tại các điểm an toàn.
4. Nếu worker vẫn hoàn tất, nó chỉ gửi dữ liệu về EventLoop; EventLoop kiểm tra Channel còn active trước khi cấp phát và handoff `ByteBuf`.
5. Nếu EventLoop đã shutdown và không nhận được callback, dữ liệu trung gian nên là object Java không reference-counted để không cần cleanup ByteBuf.

Mẫu điều phối rút gọn:

~~~java
final class AsyncResponseHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService workers; // Bounded executor do service sở hữu.
    private Future<?> currentTask;
    private boolean closed; // Chỉ đọc/ghi trên EventLoop của Channel.
    private boolean taskInProgress;

    AsyncResponseHandler(ExecutorService workers) {
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (closed) return;
        if (taskInProgress) {
            ctx.close(); // Demo chỉ xử lý một request tại một thời điểm.
            return;
        }
        taskInProgress = true;
        try {
            currentTask = workers.submit(() -> {
                byte[] result;
                try {
                    result = computeResponse(request); // Worker code.
                } catch (RuntimeException failure) {
                    postFailure(ctx, failure);
                    return;
                }

                try {
                    ctx.executor().execute(() -> {
                        taskInProgress = false;
                        if (closed || !ctx.channel().isActive()) {
                            return; // Kết quả đến muộn: không tạo ByteBuf.
                        }
                        ByteBuf response = ctx.alloc().buffer(result.length);
                        try {
                            response.writeBytes(result);
                        } catch (RuntimeException | Error prepareFailure) {
                            response.release(); // Chưa handoff cho outbound.
                            throw prepareFailure;
                        }
                        ctx.writeAndFlush(response).addListener(f -> {
                            if (!f.isSuccess()) ctx.close();
                        });
                    });
                } catch (RejectedExecutionException shuttingDown) {
                    // result là byte[]; không có ByteBuf reference cần release.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            taskInProgress = false;
            ctx.close(); // Hoặc trả BUSY theo protocol.
        }
    }

    private void postFailure(ChannelHandlerContext ctx, RuntimeException failure) {
        try {
            ctx.executor().execute(() -> {
                taskInProgress = false;
                if (!closed && ctx.channel().isActive()) {
                    ctx.fireExceptionCaught(failure);
                }
            });
        } catch (RejectedExecutionException shuttingDown) {
            // EventLoop đã dừng.
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        closed = true;
        taskInProgress = false;
        Future<?> task = currentTask;
        if (task != null) task.cancel(true);
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        closed = true;
        taskInProgress = false;
        Future<?> task = currentTask;
        if (task != null) task.cancel(true);
    }

    private static byte[] computeResponse(String request) {
        // Placeholder cho công việc CPU/I/O của ứng dụng.
        return ("OK:" + request + "\n").getBytes(StandardCharsets.UTF_8);
    }
}
~~~

Ví dụ là khung điều phối: cần thêm import `ByteBuf`, `ChannelHandlerContext`, `SimpleChannelInboundHandler`, `ExecutorService`, `Future`, `RejectedExecutionException` và `StandardCharsets` khi tích hợp. `computeResponse()` phải có timeout cho API blocking và hợp tác với interruption nếu muốn dừng sớm.

**Không có bảo đảm `cancel(true)` dừng được công việc ngay.** Task có thể đang chạy trong thư viện không hỗ trợ interrupt hoặc đã commit side effect. Nếu cần retry an toàn, dùng idempotency key/correlation ID. Mẫu này cố ý để worker giữ `byte[]`, không giữ `ByteBuf`; nếu worker cần giữ buffer reference-counted, phải có cleanup riêng cả khi task bị cancel trước khi bắt đầu.

`handlerRemoved()` cũng hủy task vì handler có thể bị gỡ khỏi pipeline khi Channel vẫn còn active. Sau khi remove, callback worker không được tiếp tục ghi bằng context của handler cũ.

## 14. Cleanup queue: không release buffer đã handoff

Hai danh sách thường bị nhầm:

| Buffer ở đâu? | Owner | Xử lý khi client đóng |
| --- | --- | --- |
| `ArrayDeque<ByteBuf>` của handler, chưa gọi write | Handler/application | Poll từng buffer và `release()`. |
| Queue của worker/application chưa submit vào Channel | Application/task owner | Hủy task và release từng buffer còn giữ. |
| Đã gọi `ctx.writeAndFlush(buf)` | Outbound pipeline/Netty | Không release lại; theo dõi Future. |
| `ByteBuf` retained thêm cho audit hoặc retry | Application có reference bổ sung | Release reference riêng theo lifecycle audit/retry. |
| `ByteBuf` trong decoder cumulation | Decoder/framework | Không tự ý release buffer nội bộ của decoder. |

Một lỗi phổ biến là viết:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    for (ByteBuf buf : allResponses) {
        buf.release(); // SAI nếu danh sách còn chứa cả buffer đã write.
    }
}
~~~

Nếu `allResponses` vẫn giữ reference Java tới buffer đã giao cho Netty, vòng lặp này có thể release reference mà handler không còn sở hữu. Hãy xóa buffer khỏi application queue **ngay tại điểm handoff**; chỉ queue chưa gửi mới được cleanup tại `channelInactive()`.

Nếu muốn theo dõi write đang pending, lưu Future/metadata riêng, không lưu cùng ByteBuf như thể ứng dụng còn quyền sở hữu. Future listener có thể cập nhật metric/trạng thái request, nhưng không release message outbound đã giao.

## 15. Write failure có tự gọi exceptionCaught không?

Không nên dựa vào `exceptionCaught()` để quan sát mọi lỗi ghi. Một write Future có thể hoàn tất thất bại và cung cấp `cause()` cho listener mà không phải theo cùng đường propagation như exception phát sinh trong `channelRead()`.

Vì vậy, với mỗi write quan trọng:

- Gắn listener để quan sát `isSuccess()`/`cause()`.
- Ghi metric write failure và phân loại disconnect.
- Đóng Channel nếu protocol không thể tiếp tục.
- Dọn application queue riêng.
- Không chờ Future đồng bộ trên EventLoop.

`exceptionCaught()` vẫn cần thiết cho lỗi pipeline/read/decode hoặc exception được handler ném ra. Hai cơ chế bổ sung cho nhau, không thay thế nhau.

## 16. EmbeddedChannel: kiểm thử queue còn lại được release khi đóng

Ta có thể ép Channel trở nên unwritable bằng write watermark thấp, khiến handler giữ lại một số chunk trong application queue. Sau đó đóng Channel và xác nhận queue được dọn:

~~~java
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.embedded.EmbeddedChannel;

public final class DisconnectQueueTest {
    public static void main(String[] args) {
        BoundedChunkWriter handler = new BoundedChunkWriter();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        try {
            // Watermark rất thấp để drain dừng sau một số write đầu.
            channel.config().setWriteBufferWaterMark(
                new WriteBufferWaterMark(0, 1));

            channel.writeInbound("REPORT");
            if (handler.pendingChunkCount() == 0) {
                throw new AssertionError(
                    "Test cần có chunk còn trong application queue");
            }

            channel.close(); // Kích hoạt channelInactive.
            if (handler.pendingChunkCount() != 0) {
                throw new AssertionError(
                    "Queue ứng dụng phải được release khi Channel đóng");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Disconnect queue cleanup: PASS");
    }
}
~~~

`finishAndReleaseAll()` dọn các outbound message còn nằm trong queue nội bộ của EmbeddedChannel. Các buffer đã được handler chuyển vào outbound pipeline thuộc Netty; các buffer còn trong queue `pending` được handler dọn khi `channelInactive()`.

**Giới hạn:** test này kiểm tra lifecycle và ownership của handler. Nó không mô phỏng TCP FIN/RST thật, kernel send buffer, retransmission hoặc lỗi `Broken pipe` trên một OS cụ thể.

## 17. EmbeddedChannel: mô phỏng write bị từ chối

Có thể thêm outbound handler test-only từ chối write để xác nhận handler nhận write Future failure và dọn phần queue còn lại:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;

final class RejectWrites extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        ReferenceCountUtil.release(msg); // Handler này từ chối và tự dọn.
        promise.tryFailure(new IOException("Simulated peer disconnect"));
    }
}
~~~

Đặt `RejectWrites` **trước** `BoundedChunkWriter` trong pipeline để outbound event từ writer đi qua handler từ chối trên đường về HEAD. Handler từ chối sở hữu message vì không forward; nó phải release và fail Promise. Listener của `BoundedChunkWriter` sẽ nhận failure, dọn queue còn lại và close Channel.

Test này kiểm tra phản ứng với write failure ở tầng pipeline. Nó không chứng minh Netty transport thật sẽ phát đúng exception class hoặc cùng thời điểm khi remote peer đóng.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;

public final class RejectedWriteCleanupTest {
    public static void main(String[] args) {
        BoundedChunkWriter writer = new BoundedChunkWriter();
        EmbeddedChannel channel = new EmbeddedChannel(
            new RejectWrites(), writer);
        try {
            channel.writeInbound("REPORT");
            channel.runPendingTasks();
            if (writer.pendingChunkCount() != 0) {
                throw new AssertionError(
                    "Write failure phải dọn queue còn lại");
            }
            if (channel.isActive()) {
                throw new AssertionError(
                    "Policy của handler phải đóng Channel sau write failure");
            }
        } finally {
            channel.finishAndReleaseAll();
        }
        System.out.println("Rejected write cleanup: PASS");
    }
}
~~~

## 18. Integration test với TCP socket thật

`EmbeddedChannel` kiểm tra logic pipeline, nhưng chỉ một TCP integration test mới quan sát được FIN/RST và lỗi socket của OS. Hai kịch bản hữu ích:

### Kịch bản A — half-close có chủ đích

Client gửi request, gọi `shutdownOutput()` để gửi FIN ở chiều gửi, rồi vẫn đọc response:

~~~java
try (Socket client = new Socket("127.0.0.1", port)) {
    client.setSoTimeout(3000);
    client.getOutputStream().write("REPORT\n".getBytes(StandardCharsets.UTF_8));
    client.getOutputStream().flush();
    client.shutdownOutput();

    // Vẫn có thể đọc chiều server -> client sau half-close.
    byte[] response = client.getInputStream().readAllBytes();
    System.out.println(new String(response, StandardCharsets.UTF_8));
}
~~~

Kịch bản này chỉ hoạt động theo thiết kế nếu server bật half-closure và hoàn tất response sau khi nhận input shutdown; nếu server dùng hành vi mặc định đóng Channel khi remote input shutdown, client sẽ không nhận được response. Trong test thực tế, giới hạn thời gian đọc để tránh treo.

### Kịch bản B — client đóng hoàn toàn hoặc reset

Client gửi request kích hoạt response lớn rồi đóng socket ngay:

~~~java
Socket client = new Socket("127.0.0.1", port);
client.getOutputStream().write("LARGE_REPORT\n".getBytes(StandardCharsets.UTF_8));
client.getOutputStream().flush();
client.setSoLinger(true, 0); // Yêu cầu RST khi close; phụ thuộc OS.
client.close();
~~~

`SO_LINGER(true, 0)` thường yêu cầu TCP reset thay cho close graceful, nhưng kết quả cụ thể phụ thuộc OS và trạng thái socket. Đây là cách tạo tình huống test best-effort, không phải một bảo đảm rằng server luôn nhận cùng một exception.

Trong integration test, hãy:

1. Bật metric số write success/failure và số lần `channelInactive`.
2. Tạo response đủ lớn hoặc gửi nhiều chunk để tăng khả năng write còn pending.
3. Đóng client trước khi đọc hết response.
4. Chờ server quan sát disconnect/write failure với deadline.
5. Xác nhận application queue về 0, worker/task được dừng hoặc hoàn tất, và không có ByteBuf leak.
6. Lặp nhiều lần dưới tải để bắt race; một lần test thành công không chứng minh mọi timing đều được bao phủ.

Không khẳng định test RST phải luôn ném `Broken pipe`. Linux, Windows, macOS và các phiên bản kernel có thể báo lỗi khác nhau hoặc phát hiện ở write kế tiếp.

## 19. Logging và metric khi client ngắt giữa lúc ghi

Client đóng kết nối thường là sự kiện bình thường trong hệ thống mạng. Nếu log mỗi disconnect thành ERROR với stack trace đầy đủ, log volume có thể tăng mạnh mà không giúp chẩn đoán.

Các metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| Active child Channels | Số connection hiện đang được server phục vụ. |
| Channel inactive count | Số connection đã đóng theo thời gian. |
| Write success/failure count | Kết quả các thao tác outbound do Netty quản lý. |
| Write failure cause class | Nhóm nguyên nhân như closed channel hoặc I/O error. |
| Pending application queue bytes/chunks | Dữ liệu còn do ứng dụng sở hữu, chưa handoff. |
| Outbound pending bytes / writable state | Áp lực ghi ở Channel outbound buffer. |
| Worker tasks cancelled / still running after close | Công việc còn chạy sau khi peer rời đi. |
| Response abandoned bytes | Dung lượng response bị bỏ do disconnect. |
| Disconnect-to-cleanup duration | Thời gian từ khi Channel inactive tới khi state/queue được dọn. |

### Phân loại log

- **DEBUG/INFO:** client đóng bình thường, peer reset, client timeout hoặc user cancel theo hành vi thường gặp.
- **WARN:** write failure tăng bất thường, nhiều client reset cùng thời điểm, queue bị drop liên tục.
- **ERROR:** lỗi hệ thống như allocator failure, invariant ownership bị vi phạm, lỗi cấu hình hoặc exception không mong đợi.

Không đưa payload nhạy cảm, token hoặc dữ liệu cá nhân vào log chỉ để xác định client disconnect. Dùng Channel ID, remote address theo chính sách privacy, request ID và exception class là đủ cho nhiều tình huống.

## 20. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| `isActive()==true` nhưng write vẫn fail | Peer đóng sau khi kiểm tra hoặc OS chưa báo trạng thái. | Xử lý write Future; không coi `isActive` là bảo đảm. |
| `writeFuture.isSuccess()` nhưng client không xử lý response | Write success không phải application ACK. | Thêm ACK/correlation ID khi nghiệp vụ cần xác nhận. |
| `ClosedChannelException` khi ghi | Channel đã đóng trước hoặc trong lúc write. | Dừng producer, dọn queue chưa handoff. |
| `Connection reset` hoặc `Broken pipe` | Peer reset/đóng và lỗi được phát hiện ở tầng socket. | Phân loại disconnect; không phụ thuộc chính xác exception string. |
| ByteBuf leak sau disconnect | Buffer vẫn nằm trong application queue hoặc worker closure. | Dọn queue trong `channelInactive`, `handlerRemoved`, cancel và rejection path. |
| Double-release sau write failure | Listener release buffer đã handoff cho Netty. | Không release message trong write listener; outbound pipeline sở hữu. |
| Queue vẫn tăng khi client đọc chậm | Producer không tôn trọng writability hoặc queue không bounded. | Dừng drain khi unwritable, giới hạn queue và số response. |
| Worker tiếp tục xử lý sau client close | Chưa cancel task hoặc task không hợp tác. | `cancel(true)`, token, timeout và kiểm tra interruption. |
| Worker post kết quả sau Channel close | Callback đã được xếp hàng trước/sau close. | Kiểm tra state và `isActive()` trên EventLoop trước khi tạo/write buffer. |
| Half-close bị xử lý như disconnect hoàn toàn | Không bật `ALLOW_HALF_CLOSURE` hoặc không xử lý input shutdown event. | Chọn semantics rõ ràng; chỉ bật half-close nếu protocol cần. |
| Đóng Channel làm response cuối bị mất | Close trước khi write hoàn tất hoặc client đã đóng chiều nhận. | Dùng response completion/deadline policy; không kỳ vọng gửi sau full close. |
| `channelInactive` không xuất hiện ngay khi cáp mạng rút | TCP chưa phát hiện đường mạng mất im lặng. | Timeout, heartbeat hoặc keepalive theo yêu cầu. |
| Log ERROR tăng khi người dùng đóng tab | Disconnect bình thường bị coi là lỗi hệ thống. | Hạ log level và theo dõi metric theo cause. |
| Queue cleanup chỉ chạy trong task `finally` | Task bị cancel trước khi bắt đầu nên `finally` không chạy. | Cleanup queued task tại nơi quản lý queue; đừng chỉ dựa vào task body. |

## 21. Bài tập thực hành

1. **Write sau close:** tạo `EmbeddedChannel`, đóng Channel rồi gọi write. Quan sát Future và `cause()`; không giả định cùng một exception trên mọi transport.
2. **Queue cleanup:** chạy `DisconnectQueueTest`, xác nhận `pendingChunkCount()` về 0 sau `channelInactive()`.
3. **Write rejection:** chạy `RejectedWriteCleanupTest`, xác nhận handler nhận Future failure, dọn queue và đóng Channel.
4. **Ownership:** sửa code để cố tình release buffer trong write listener; quan sát double-release/leak detector rồi khôi phục đúng contract.
5. **Backpressure:** giảm `WRITE_BUFFER_WATER_MARK`, gửi nhiều chunk và xác nhận drain dừng khi Channel unwritable, tiếp tục khi writable.
6. **FIN half-close:** viết client gửi request rồi `shutdownOutput()`, đọc response; thử với `ALLOW_HALF_CLOSURE` bật và tắt.
7. **RST:** thử `setSoLinger(true,0)` sau khi gửi request lớn; quan sát write Future, `channelInactive` và exception cause trên OS đang dùng.
8. **Worker cancel:** offload công việc nhiều bước, đóng client giữa chừng, xác nhận token/interruption được quan sát và không tạo response ByteBuf muộn.
9. **Late result:** làm worker hoàn tất gần thời điểm close event; xác nhận callback về EventLoop bỏ qua kết quả nếu Channel đã inactive.
10. **Queue limit:** gửi nhiều request nhanh hơn khả năng ghi; đặt giới hạn tổng pending bytes và kiểm tra policy BUSY/drop/close.
11. **Metric:** ghi số write failure, disconnect, queue bytes và thời gian cleanup; phân biệt client reset bình thường với lỗi server.
12. **TLS:** đóng client trong TLS response lớn; theo dõi write Future và cleanup cả application queue lẫn TLS pending writes.

## 22. Câu hỏi tự đánh giá

1. **`channel.isActive()` có bảo đảm write kế tiếp thành công không?** Không; trạng thái có thể đổi ngay sau phép kiểm tra.
2. **Write Future success chứng minh client đã đọc response không?** Không; cần application ACK nếu cần xác nhận nghiệp vụ.
3. **FIN có luôn đóng cả hai chiều TCP ngay không?** Không; FIN đóng chiều gửi của peer, TCP hỗ trợ half-close.
4. **RST thường biểu hiện thế nào?** Một lỗi reset/I/O ở read hoặc write; exception cụ thể phụ thuộc OS và thời điểm.
5. **`channelInactive()` nên dọn những gì?** State connection, producer/task và buffer còn trong queue do ứng dụng sở hữu.
6. **Sau `ctx.writeAndFlush(buf)`, có release `buf` trong `channelInactive()` không?** Không; reference đã handoff thuộc outbound pipeline.
7. **Netty xử lý pending outbound messages khi Channel đóng thế nào?** Outbound buffer hoàn tất/fail Promise tương ứng và cleanup các message mà nó sở hữu.
8. **Nếu buffer còn trong queue ứng dụng khi Channel đóng, ai release?** Ứng dụng/handler đang sở hữu queue.
9. **Write failure có luôn gọi `exceptionCaught()` không?** Không nên dựa vào điều đó; quan sát Future listener riêng.
10. **Watermark có phải hard cap cho toàn bộ memory connection không?** Không; queue ứng dụng, TLS, decoder và worker payload nằm ngoài watermark.
11. **Khi nào dùng `ALLOW_HALF_CLOSURE`?** Khi protocol cần peer đóng chiều gửi nhưng vẫn đọc response từ server.
12. **`cancel(true)` có dừng worker ngay không?** Không; task và thư viện phải hợp tác với interruption/cancellation.
13. **Vì sao worker nên tạo `byte[]` rồi post về EventLoop?** Tránh giữ ByteBuf qua cancellation/queue và chỉ tạo buffer khi Channel còn dùng được.
14. **Vì sao cần bounded queue?** Client đọc chậm hoặc disconnect có thể làm response tích lũy và tiêu thụ memory không giới hạn.
15. **Làm sao biết client đã xử lý response?** Protocol ACK/correlation ID, không phải write Future.

**Tiêu chí hoàn thành:** Bạn xử lý được disconnect ở giữa quá trình ghi, theo dõi write Future, phân biệt FIN/RST/half-close, dọn queue ứng dụng mà không double-release buffer đã handoff, dừng worker, tôn trọng backpressure và có test chứng minh cleanup khi Channel đóng hoặc write bị từ chối.

## 23. Tài liệu tham khảo chính thức

- [Netty 4.2 — `Channel`](https://netty.io/4.2/api/io/netty/channel/Channel.html): trạng thái active, writable, close và lifecycle.
- [Netty 4.2 — `ChannelFuture`](https://netty.io/4.2/api/io/netty/channel/ChannelFuture.html): kết quả bất đồng bộ của bind, write và close.
- [Netty 4.2 — `ChannelOutboundBuffer`](https://netty.io/4.2/api/io/netty/channel/ChannelOutboundBuffer.html): quản lý outbound pending messages và write state.
- [Netty 4.2 — `ChannelOption`](https://netty.io/4.2/api/io/netty/channel/ChannelOption.html): `ALLOW_HALF_CLOSURE`, write buffer watermarks và socket options.
- [Netty 4.2 — `DuplexChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/DuplexChannelConfig.html): semantics của half-closure và `AUTO_CLOSE` khi write failure.
- [Netty 4.2 — `SocketChannelConfig`](https://netty.io/4.2/api/io/netty/channel/socket/SocketChannelConfig.html): cấu hình TCP socket cho từng child Channel.
- [Netty 4.2 — `ChannelInputShutdownEvent`](https://netty.io/4.2/api/io/netty/channel/socket/ChannelInputShutdownEvent.html): sự kiện input side shutdown khi dùng half-closure.
- [Netty 4.2 — `ChannelInputShutdownReadComplete`](https://netty.io/4.2/api/io/netty/channel/socket/ChannelInputShutdownReadComplete.html): thông báo đọc xong dữ liệu inbound sau input shutdown.
- [Netty 4.2 — `ChannelHandler`](https://netty.io/4.2/api/io/netty/channel/ChannelHandler.html) và [`ChannelHandlerContext`](https://netty.io/4.2/api/io/netty/channel/ChannelHandlerContext.html): callback lifecycle, write và event propagation.
- [Netty 4.2 — `ByteBuf`](https://netty.io/4.2/api/io/netty/buffer/ByteBuf.html) và [`ReferenceCounted`](https://netty.io/4.2/api/io/netty/util/ReferenceCounted.html): ownership, retain và release.
- [Netty 4.2 — `EmbeddedChannel`](https://netty.io/4.2/api/io/netty/channel/embedded/EmbeddedChannel.html): kiểm thử pipeline và cleanup trong bộ nhớ.

> **Ghi nhớ:** Khi client đóng giữa lúc server ghi, hãy để **write Future** báo kết quả thao tác ghi, dùng **`channelInactive()`** để dọn state connection, và release **chỉ những ByteBuf ứng dụng vẫn còn sở hữu**. Buffer đã handoff cho outbound pipeline thuộc Netty; write success cũng chưa phải ACK nghiệp vụ.
