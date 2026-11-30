# Kiểm thử retain/release trên mọi đường kết thúc

Trong Netty, `ByteBuf` và nhiều message khác có cơ chế đếm tham chiếu. Cơ chế này giúp Netty tái sử dụng bộ nhớ hiệu quả, nhưng cũng khiến quyền sở hữu bộ nhớ trở thành một phần của logic xử lý mạng. Một handler có thể chạy đúng trên đường thành công nhưng vẫn làm rò rỉ bộ nhớ khi channel đóng, tác vụ nền bị từ chối, promise thất bại hoặc xử lý phát sinh exception.

Trong module `RUNTIME_NETWORK_ENGINE_NETTY`, ta xây dựng client/server mạng bất đồng bộ với Netty, làm việc với `EventLoop`, `Channel`, pipeline handler, codec và transport TCP/UDP. Vì vậy, kiểm thử retain/release phải mô phỏng được các điểm chuyển quyền sở hữu trong pipeline và các đường kết thúc của công việc bất đồng bộ. Mục tiêu là chứng minh mỗi tham chiếu được giải phóng đúng một lần, sau khi thành phần cuối cùng ngừng sử dụng dữ liệu.

## 1. Mô hình tham chiếu và quyền sở hữu

Một đối tượng triển khai `ReferenceCounted` có bộ đếm tham chiếu. `ByteBuf` mới thường bắt đầu với `refCnt() == 1`.

- `retain()` tăng bộ đếm, thể hiện một phần công việc hoặc thành phần khác đang giữ quyền sử dụng đối tượng.
- `release()` giảm bộ đếm. Khi bộ đếm về `0`, Netty giải phóng tài nguyên nền. Giá trị trả về là `true` nếu lần gọi đó làm đối tượng được giải phóng.
- Gọi `release()` vượt quá số tham chiếu đang có sẽ gây `IllegalReferenceCountException`. Đây thường là dấu hiệu double release hoặc sử dụng đối tượng sau khi đã chuyển quyền sở hữu.
- `ReferenceCountUtil.release(msg)` áp dụng chung cho các message có đếm tham chiếu. `safeRelease` bỏ qua exception trong quá trình giải phóng; chỉ nên dùng khi đang dọn dẹp và không muốn lỗi cleanup che mất exception gốc.

Điều quan trọng hơn số lần gọi API là **ai đang sở hữu từng tham chiếu**. Khi một handler nhận message, handler cần quyết định một trong ba việc: tiêu thụ rồi giải phóng, chuyển quyền sở hữu cho handler tiếp theo, hoặc giữ thêm một tham chiếu để dùng sau.

| Thao tác | Quan hệ bộ nhớ | Nghĩa vụ cần kiểm thử |
|---|---|---|
| `buf.copy()` | Tạo vùng nhớ độc lập, bộ đếm riêng | Giải phóng bản copy riêng; bản gốc không bị ảnh hưởng |
| `buf.slice()` / `readSlice()` | Chia sẻ vùng nhớ và bộ đếm với buffer gốc, không tự tăng tham chiếu | Không dùng slice sau khi tham chiếu của buffer gốc đã hết |
| `buf.retainedSlice()` / `readRetainedSlice()` | Chia sẻ vùng nhớ, đồng thời tăng bộ đếm | Giải phóng tham chiếu bổ sung khi dùng xong slice |
| `buf.duplicate()` | Chia sẻ dữ liệu và bộ đếm, không tăng tham chiếu | Không coi duplicate là một bản sở hữu độc lập |
| `buf.retainedDuplicate()` | Chia sẻ dữ liệu và tăng bộ đếm | Giải phóng tham chiếu của duplicate |

`ByteBufHolder` cũng có thể giữ một `ByteBuf` bên trong và thường ủy quyền việc đếm tham chiếu cho nội dung đó. Khi làm việc với holder, hãy kiểm tra quyền sở hữu của cả message thay vì chỉ nhìn vào biến `content()`.

## 2. Quy tắc chuyển quyền trong pipeline

Với `ChannelInboundHandlerAdapter`, khi handler nhận một message có đếm tham chiếu, handler phải thực hiện rõ một trong các lựa chọn sau:

1. **Chuyển tiếp:** gọi `ctx.fireChannelRead(msg)`. Quyền sở hữu tham chiếu hiện tại được chuyển cho handler tiếp theo; handler hiện tại không release tham chiếu đó.
2. **Tiêu thụ hoặc loại bỏ:** không chuyển tiếp message và phải release tham chiếu mà handler đang sở hữu.
3. **Giữ để xử lý sau:** gọi `retain()` trước khi chuyển tiếp hoặc trước khi trả quyền sở hữu hiện tại. Tham chiếu được giữ phải có một điểm release tương ứng khi công việc hoàn tất, thất bại, bị hủy hoặc bị loại bỏ.

Với outbound message, lời gọi `ctx.write(msg, promise)` hoặc `channel.writeAndFlush(msg)` chuyển quyền sở hữu message vào pipeline outbound. Sau khi đã chuyển, caller không được release lại message chỉ vì write future thất bại. Nếu ứng dụng đã `retain()` thêm một tham chiếu riêng, ứng dụng vẫn phải release chính tham chiếu bổ sung đó theo vòng đời của nó.

Một handler outbound chặn message và không gọi `ctx.write` phải release message bị loại bỏ, đồng thời hoàn tất promise bằng trạng thái phù hợp. Nếu handler chuyển tiếp message, nó chuyển quyền sở hữu cho handler outbound kế tiếp và không release tham chiếu đó.

### Handler có cơ chế tự release

`SimpleChannelInboundHandler` mặc định tự release message sau khi callback `channelRead0` kết thúc. Nếu cần giữ message sau callback, phải `retain()` trước. Khi chuyển tiếp cùng message từ `channelRead0`, cần tăng tham chiếu trước khi gọi `ctx.fireChannelRead(msg)` để tham chiếu tự release của handler không làm message bị giải phóng trước khi handler sau dùng nó.

Các decoder/encoder dạng `MessageToMessageDecoder` và `MessageToMessageEncoder` cũng có quy tắc quản lý message đầu vào riêng. Đọc hợp đồng của lớp cơ sở trước khi tự release message trong codec. Với `ByteToMessageDecoder`, Netty quản lý buffer tích lũy đầu vào; decoder không được tùy tiện release buffer đầu vào do framework quản lý. Nếu output giữ dữ liệu từ buffer tích lũy, hãy dùng cách tạo output có quyền sở hữu phù hợp, chẳng hạn retained slice, và kiểm thử vòng đời của output.

## 3. Liệt kê mọi đường kết thúc trước khi viết test

Một test chỉ chạy đường thành công không đủ chứng minh quản lý bộ nhớ an toàn. Với mỗi nơi gọi `retain()`, hãy lập danh sách tất cả đường đi có thể kết thúc vòng đời tham chiếu.

| Đường kết thúc | Tình huống thường gặp | Hành vi cần xác minh |
|---|---|---|
| Hoàn tất bình thường | Đã parse, ghi log hoặc xử lý xong | Release tham chiếu đang giữ trong `finally` hoặc tại điểm hoàn tất rõ ràng |
| Loại bỏ message | Sai định dạng, không đủ quyền, không còn nhu cầu | Release message nếu handler không chuyển tiếp |
| Chuyển tiếp | Handler sau tiếp tục xử lý | Handler hiện tại không release tham chiếu đã chuyển giao |
| Exception đồng bộ | Parse hoặc chuẩn bị tác vụ phát sinh lỗi | Tham chiếu chưa chuyển giao phải được release |
| Tác vụ bất đồng bộ bị từ chối | Executor/EventLoop không nhận tác vụ | Release tham chiếu đã retain cho tác vụ bị từ chối |
| Tác vụ bất đồng bộ hoàn tất hoặc lỗi | Callback chạy thành công hoặc ném exception | Release trong `finally` của callback |
| Hủy tác vụ hoặc timeout | Tác vụ bị hủy trước khi chạy hoặc hết hạn | Đường hủy phải giải phóng nếu tác vụ chắc chắn sẽ không còn sử dụng buffer |
| Channel đóng hoặc handler bị gỡ | Client disconnect, server shutdown, pipeline thay đổi | Dọn các buffer đang nằm trong queue hoặc trạng thái chờ |
| Outbound write thất bại | Channel đóng giữa lúc ghi, transport báo lỗi | Xác định rõ tham chiếu nào đã chuyển cho pipeline và tham chiếu bổ sung nào ứng dụng còn giữ |
| Nhiều consumer | Fan-out cùng payload cho nhiều nhánh | Mỗi nhánh có một tham chiếu riêng hoặc một bản copy độc lập |

Đặc biệt chú ý queue chứa `ByteBuf`, retry buffer, batch đang chờ, callback đăng ký trên future và tác vụ đã lên lịch. Các đường này thường không chạy qua callback xử lý thông thường khi channel đóng hoặc executor dừng.

## 4. Mẫu giữ buffer cho công việc bất đồng bộ

Ví dụ sau minh họa một handler giữ thêm tham chiếu để công việc nền đọc buffer, đồng thời chuyển tham chiếu ban đầu cho handler kế tiếp. Executor được giả định tuân theo hợp đồng thông thường: nếu ném `RejectedExecutionException`, tác vụ chưa được nhận.

```java
final class AsyncInspectHandler extends ChannelInboundHandlerAdapter {
    private final Executor executor;

    AsyncInspectHandler(Executor executor) {
        this.executor = executor;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (!(msg instanceof ByteBuf buf)) {
            ctx.fireChannelRead(msg);
            return;
        }

        ByteBuf retained = buf.retain();
        try {
            executor.execute(() -> {
                try {
                    inspect(retained);
                } finally {
                    retained.release();
                }
            });
        } catch (RejectedExecutionException rejected) {
            // Executor chưa nhận tác vụ: giải phóng tham chiếu dành cho tác vụ.
            retained.release();
            // Handler này không chuyển tiếp message trên nhánh bị từ chối.
            ReferenceCountUtil.release(msg);
            ctx.fireExceptionCaught(rejected);
            return;
        }

        // Tham chiếu ban đầu được chuyển cho handler tiếp theo.
        ctx.fireChannelRead(msg);
    }

    private void inspect(ByteBuf buf) {
        // Chỉ đọc dữ liệu trong thời gian tham chiếu retained còn hiệu lực.
    }
}
```

Trong ví dụ, hai tham chiếu có hai chủ sở hữu khác nhau. Nhánh được executor nhận sẽ release tham chiếu của nó trong `finally`; pipeline nhận tham chiếu ban đầu. Nếu executor từ chối, handler release cả tham chiếu bổ sung lẫn message ban đầu vì message không được chuyển tiếp.

Nếu hệ thống có cơ chế hủy tác vụ sau khi đã xếp hàng, cần xác định trạng thái tác vụ để bảo đảm chỉ một nhánh cuối cùng release tham chiếu. Chỉ release khi hủy đã bảo đảm callback không còn chạy hoặc không còn truy cập buffer. Nếu callback vẫn có thể chạy đồng thời, release từ nhánh hủy có thể tạo use-after-release. Với queue do handler quản lý, nên giới hạn thao tác thêm/xóa và cleanup trên cùng `EventLoop` để tránh tranh chấp quyền sở hữu.

## 5. Kiểm thử với EmbeddedChannel

`EmbeddedChannel` cho phép chạy pipeline trong bộ nhớ, gửi inbound/outbound message và kiểm tra kết quả mà không cần mở socket thật. Đây là công cụ phù hợp để kiểm tra quyền sở hữu ở cấp handler.

Một test nên kiểm tra cả hai phía của chuyển giao:

- Trước khi message được chuyển tiếp, xác minh handler đã retain hoặc release đúng theo nhánh.
- Sau khi đọc message từ `readInbound()` hoặc `readOutbound()`, test đang sở hữu message lấy ra và phải release nó.
- Gọi `finishAndReleaseAll()` trong cleanup để giải phóng message còn nằm trong queue của channel.

### 5.1. Nhánh loại bỏ phải release message

```java
final class RejectInboundHandler extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        ReferenceCountUtil.release(msg);
    }
}

class RejectInboundHandlerTest {
    @Test
    void releasesRejectedBuffer() {
        EmbeddedChannel channel = new EmbeddedChannel(new RejectInboundHandler());
        ByteBuf input = Unpooled.buffer().writeByte(7);

        try {
            assertFalse(channel.writeInbound(input));
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Handler không chuyển tiếp message, do đó nó phải release tham chiếu đầu vào. Test xác minh bộ đếm về `0` ngay sau khi xử lý. Nếu handler quên release, test sẽ phát hiện mà không cần chờ leak detector.

### 5.2. Nhánh chuyển tiếp chuyển quyền sở hữu cho consumer

```java
class ForwardInboundTest {
    @Test
    void forwardedBufferIsReleasedByNextOwner() {
        EmbeddedChannel channel = new EmbeddedChannel(
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx, Object msg) {
                    ctx.fireChannelRead(msg);
                }
            }
        );
        ByteBuf input = Unpooled.buffer().writeByte(9);

        try {
            assertTrue(channel.writeInbound(input));
            ByteBuf received = channel.readInbound();
            assertSame(input, received);
            assertEquals(1, received.refCnt());

            received.release();
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Handler chuyển tiếp nên không release message. Sau `readInbound()`, test nhận quyền sở hữu message và release nó. Nếu handler vừa chuyển tiếp vừa release, test sẽ gặp lỗi tham chiếu đã hết hoặc bộ đếm không còn đúng.

### 5.3. Tham chiếu giữ lại phải được dọn khi channel đóng

Handler sau giữ một tham chiếu trong queue và chuyển tham chiếu ban đầu cho pipeline. Khi channel ngừng hoạt động hoặc handler bị gỡ, queue phải được dọn.

```java
final class HoldingHandler extends ChannelInboundHandlerAdapter {
    private final Queue<ByteBuf> held = new ArrayDeque<>();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf buf) {
            held.add(buf.retain());
        }
        ctx.fireChannelRead(msg);
    }

    private void releaseHeld() {
        ByteBuf buf;
        while ((buf = held.poll()) != null) {
            buf.release();
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        releaseHeld();
        super.channelInactive(ctx);
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) throws Exception {
        releaseHeld();
        super.handlerRemoved(ctx);
    }
}

class HoldingHandlerTest {
    @Test
    void releasesPendingReferenceWhenChannelCloses() {
        HoldingHandler handler = new HoldingHandler();
        EmbeddedChannel channel = new EmbeddedChannel(handler);
        ByteBuf input = Unpooled.buffer().writeByte(11);

        try {
            assertTrue(channel.writeInbound(input));
            ByteBuf forwarded = channel.readInbound();
            assertSame(input, forwarded);
            assertEquals(2, input.refCnt());

            // Test đang sở hữu tham chiếu ban đầu lấy từ inbound queue.
            forwarded.release();
            assertEquals(1, input.refCnt());

            channel.close();
            channel.runPendingTasks();
            assertEquals(0, input.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Sau `retain()`, bộ đếm là `2`: một tham chiếu được chuyển tiếp, một tham chiếu nằm trong queue của handler. Test release tham chiếu đã đọc khỏi inbound queue; khi channel đóng, `channelInactive` release tham chiếu còn lại. `releaseHeld()` cũng được gọi khi handler bị gỡ để tránh rò rỉ nếu pipeline thay đổi trước khi channel đóng. Trong ứng dụng thật, queue này phải được truy cập theo quy tắc đồng bộ rõ ràng, thường là trên EventLoop của channel.

### 5.4. Outbound handler loại bỏ message phải hoàn tất promise

```java
final class RejectOutboundHandler extends ChannelOutboundHandlerAdapter {
    @Override
    public void write(ChannelHandlerContext ctx, Object msg, ChannelPromise promise) {
        ReferenceCountUtil.release(msg);
        promise.setFailure(new IllegalStateException("outbound message rejected"));
    }
}

class RejectOutboundHandlerTest {
    @Test
    void releasesRejectedOutboundBufferAndFailsPromise() {
        EmbeddedChannel channel = new EmbeddedChannel(new RejectOutboundHandler());
        ByteBuf output = Unpooled.buffer().writeByte(13);

        try {
            ChannelFuture future = channel.writeAndFlush(output);
            assertFalse(future.isSuccess());
            assertEquals(0, output.refCnt());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
```

Handler outbound đã nhận message nhưng quyết định không chuyển tiếp, vì vậy handler release message và đánh dấu promise thất bại. Với handler chuyển tiếp bằng `ctx.write(msg, promise)`, quyền sở hữu được chuyển xuống pipeline; không release lại message sau khi future hoàn tất, kể cả khi future thất bại.

## 6. Kiểm thử slice, duplicate và copy

Các view dùng chung vùng nhớ thường gây lỗi vì nhìn giống một buffer độc lập. Hãy có test riêng cho API mà codec hoặc handler thực sự sử dụng.

```java
@Test
void retainedSliceOwnsAnAdditionalReference() {
    ByteBuf parent = Unpooled.buffer().writeBytes(new byte[] {1, 2, 3, 4});
    ByteBuf slice = parent.readRetainedSlice(2);

    assertEquals(2, parent.refCnt());
    slice.release();
    assertEquals(1, parent.refCnt());

    parent.release();
    assertEquals(0, parent.refCnt());
}

@Test
void copyHasAnIndependentReferenceCount() {
    ByteBuf original = Unpooled.buffer().writeByte(5);
    ByteBuf copy = original.copy();

    assertEquals(1, original.refCnt());
    assertEquals(1, copy.refCnt());

    copy.release();
    assertEquals(1, original.refCnt());
    original.release();
}
```

Với `slice()` hoặc `duplicate()` không retained, không được suy luận rằng có thể release view như một tham chiếu mới. Chúng chia sẻ vòng đời với buffer gốc. Ngược lại, `retainedSlice()` và `retainedDuplicate()` tạo thêm một tham chiếu cần được release. `copy()` tạo vùng nhớ độc lập nên hai buffer có thể được giải phóng riêng.

## 7. Kiểm thử exception và từ chối tác vụ

Với mỗi đoạn code có `retain()`, hãy đặt phần sử dụng sau đó trong cấu trúc bảo đảm cleanup. Ví dụ, khi callback xử lý có thể ném exception:

```java
ByteBuf retained = input.retain();
try {
    process(retained);
} finally {
    retained.release();
}
```

Khi xếp công việc vào executor, cần xử lý trường hợp executor từ chối trước khi nhận tác vụ:

```java
ByteBuf retained = input.retain();
try {
    executor.execute(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException rejected) {
    retained.release();
    throw rejected;
}
```

Test nên dùng executor giả lập có hai hành vi: nhận và chạy tác vụ, hoặc ném `RejectedExecutionException` ngay khi submit. Với nhánh nhận tác vụ, xác minh tham chiếu vẫn hợp lệ trong lúc callback chạy và về đúng bộ đếm sau callback, kể cả khi `process` ném exception. Với nhánh từ chối, xác minh tham chiếu bổ sung được release và tham chiếu gốc vẫn thuộc caller. Sau đó caller phải release hoặc chuyển giao tham chiếu gốc theo hợp đồng của nó.

Đoạn mẫu giả định executor chỉ ném `RejectedExecutionException` khi chưa nhận tác vụ. Nếu dùng executor tùy biến có thể chạy callback ngay trong `execute`, hãy bảo đảm exception từ callback không bị nhầm với lỗi từ chối submit; thiết kế trạng thái tác vụ và điểm cleanup theo đúng hợp đồng executor đang dùng. Với tác vụ có thể bị hủy sau khi xếp hàng, test thêm cả hủy trước khi chạy, timeout và shutdown. Đường hủy chỉ được release khi đã chắc chắn callback không còn truy cập buffer.

## 8. Kiểm thử write future và disconnect

Outbound write thường có hai mốc khác nhau: thời điểm ứng dụng chuyển message vào pipeline và thời điểm future báo kết quả ghi. Khi gọi `writeAndFlush`, ứng dụng đã chuyển quyền sở hữu tham chiếu đó. Future thất bại không tự động trao lại quyền sở hữu cho caller.

Nếu ứng dụng cần giữ dữ liệu để retry hoặc audit sau write, hãy tạo một bản copy hoặc `retain()` trước khi chuyển message vào pipeline. Gắn vòng đời của tham chiếu bổ sung với callback hoàn tất future, rồi release nó trên cả success lẫn failure. Khi retry, mỗi lần chuyển một message vào pipeline phải có quy tắc sở hữu riêng; không dùng lại một buffer đã được transport giải phóng.

Kiểm thử ít nhất các trường hợp: write thành công; write thất bại do channel đóng; channel đóng trước khi flush; retry được lên lịch; retry bị từ chối; và cleanup khi client disconnect. Với mỗi trường hợp, phân biệt rõ message đã chuyển cho pipeline với bản sao hoặc tham chiếu ứng dụng còn giữ. Không release cùng một tham chiếu ở cả callback future và callback `channelInactive`.

## 9. Kiểm thử fan-out và nhiều consumer

Khi một payload được gửi tới nhiều consumer, một tham chiếu không thể được release độc lập bởi tất cả consumer. Có hai lựa chọn phổ biến:

- Tạo `copy()` cho từng nhánh nếu mỗi consumer cần vòng đời và vùng nhớ độc lập.
- Tạo một tham chiếu bổ sung cho mỗi nhánh bằng `retainedDuplicate()` hoặc `retain()` nếu các nhánh chỉ cần đọc cùng vùng dữ liệu và có thể tuân theo cùng vòng đời nền.

Test nên cho các consumer hoàn tất theo thứ tự khác nhau, bao gồm một consumer lỗi hoặc bị hủy. Bộ đếm chỉ được về `0` sau khi consumer cuối cùng release tham chiếu của mình. Nếu một consumer bị bỏ qua do lỗi định tuyến, nhánh điều phối vẫn phải release tham chiếu đã cấp cho consumer đó.

## 10. Leak detector và công cụ hỗ trợ

Netty có `ResourceLeakDetector` để phát hiện một số trường hợp đối tượng được cấp phát nhưng không được release. Khi chạy bộ test chuyên biệt, có thể bật mức kiểm tra cao bằng JVM argument:

```text
-Dio.netty.leakDetection.level=paranoid
```

Các mức thường dùng gồm `DISABLED`, `SIMPLE`, `ADVANCED` và `PARANOID`. Mức cao giúp phát hiện leak trong test nhưng tăng chi phí theo dõi; không nên mặc định bật cho mọi workload production. Nếu cấu hình bằng `ResourceLeakDetector.setLevel(...)`, hãy lưu ý đây là cấu hình toàn cục và có thể ảnh hưởng các test chạy song song.

`ByteBuf.touch("processing request X")` có thể thêm gợi ý vào dấu vết leak để xác định nơi buffer được chuyển qua. Leak detector là lớp bảo vệ bổ sung, không thay thế assertion `refCnt()` trong test. Một test có thể kết thúc trước khi detector phát hiện leak hoặc không tái hiện được đúng thời điểm cấp phát; vì vậy hãy kiểm tra trực tiếp bộ đếm ở từng nhánh.

## 11. Checklist thiết kế bộ test

Với từng handler, decoder, encoder hoặc thành phần giữ buffer, hãy kiểm tra:

- [ ] Xác định ai sở hữu tham chiếu khi message đi vào và đi ra khỏi thành phần.
- [ ] Test nhánh chuyển tiếp, nhánh tiêu thụ và nhánh loại bỏ.
- [ ] Test exception trước và sau khi retain.
- [ ] Test tác vụ được nhận, hoàn tất, thất bại, bị từ chối và bị hủy.
- [ ] Test channel đóng, handler bị gỡ, timeout và executor shutdown khi có trạng thái chờ.
- [ ] Test write future thành công và thất bại; không release lại message đã chuyển vào outbound pipeline.
- [ ] Test slice/duplicate/copy theo đúng loại API đang dùng.
- [ ] Test nhiều consumer hoàn tất theo thứ tự khác nhau.
- [ ] Release mọi message test lấy ra từ `readInbound()` hoặc `readOutbound()`.
- [ ] Gọi `finishAndReleaseAll()` trong cleanup của `EmbeddedChannel`.
- [ ] Bật leak detector trong một nhóm test phù hợp và giữ assertion `refCnt()` làm kiểm tra chính.

Không nên chỉ assert `refCnt() == 0` ở cuối một test lớn. Hãy assert sau từng mốc chuyển quyền sở hữu quan trọng để xác định chính xác handler hoặc nhánh nào làm sai bộ đếm. Khi test có nhiều tham chiếu, ghi rõ số tham chiếu dự kiến sau mỗi thao tác `retain`, chuyển tiếp và `release`.

## 12. Lỗi thường gặp và cách nhận biết

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
|---|---|---|
| `IllegalReferenceCountException` khi đọc buffer | Handler trước đã release sau khi chuyển tiếp, hoặc consumer dùng buffer sau callback tự release | Rà soát điểm chuyển giao; kiểm tra `SimpleChannelInboundHandler` và decoder tự release |
| Leak chỉ xuất hiện khi disconnect | Buffer còn nằm trong queue hoặc callback chờ không được dọn khi channel đóng | Kiểm tra `channelInactive`, `handlerRemoved`, timeout và shutdown |
| Leak khi executor bận | Tác vụ bị từ chối nhưng tham chiếu đã retain không được release | Test `RejectedExecutionException` và đường dừng executor |
| Double release sau write failure | Caller release lại message đã chuyển vào outbound pipeline | Tách tham chiếu của pipeline khỏi tham chiếu ứng dụng giữ thêm |
| Test pass riêng lẻ nhưng thất bại khi chạy song song | Dùng cấu hình leak detector toàn cục hoặc chia sẻ buffer/handler giữa test | Cô lập fixture, tránh chia sẻ đối tượng ref-counted và cấu hình global trong test suite |
| Leak không ổn định, khó tìm nguồn | Chỉ dựa vào log leak detector hoặc không gắn dấu vết ownership | Thêm assertion refCnt theo từng bước và dùng `touch()` tại điểm chuyển giao |

Khi phát hiện lỗi, đừng thêm `release()` theo cảm tính tại nơi đầu tiên thấy exception. Trước tiên xác định tham chiếu nào còn thuộc thành phần hiện tại, tham chiếu nào đã chuyển sang pipeline và có bao nhiêu consumer đang giữ. Sau đó sửa đúng nhánh kết thúc còn thiếu hoặc nhánh đang release trùng.

## 13. Kết luận thực hành

Một bộ test retain/release tốt mô tả được vòng đời của từng tham chiếu từ lúc nhận message đến khi consumer cuối cùng hoàn tất. `EmbeddedChannel` giúp kiểm tra hành vi pipeline, assertion `refCnt()` xác minh kết quả ngay tại từng điểm chuyển giao, còn `ResourceLeakDetector` hỗ trợ tìm leak khó tái hiện. Khi kết hợp kiểm thử success, exception, rejection, cancellation, write failure và disconnect, ta có thể phát hiện sớm lỗi quản lý bộ nhớ trong client/server Netty bất đồng bộ trước khi chúng trở thành leak kéo dài hoặc lỗi use-after-release trong môi trường vận hành.
