# Điều tiết bridge hoặc proxy giữa hai Channel trong Netty

> **Chương:** Kiểm soát tải  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Phạm vi:** Netty client/server bất đồng bộ, `Channel`, `EventLoop`, inbound/outbound pipeline, `ByteBuf` và backpressure khi một kết nối nhận dữ liệu rồi chuyển tiếp tới kết nối khác. Ví dụ chính dùng **TCP byte stream**; các điểm khác biệt với TLS, HTTP/WebSocket và UDP được giải thích riêng.

## 1. Mục tiêu bài học

Sau bài này, bạn có thể:

1. Mô tả **bridge/proxy hai Channel** và xác định chiều nào là nguồn dữ liệu, chiều nào là đích ghi.
2. Giải thích cách một bên đọc nhanh hơn bên kia ghi gây tích tụ dữ liệu trong `ByteBuf`, outbound buffer và hàng đợi `EventLoop`.
3. Điều tiết **A → B** theo khả năng ghi của **B**, đồng thời điều tiết **B → A** theo khả năng ghi của **A**.
4. Phân biệt `Channel.isWritable()`, `channelWritabilityChanged()`, `ChannelConfig.setAutoRead(false)` và `ChannelFuture`.
5. Thiết kế quota theo byte/số message **trước khi** gửi write sang EventLoop khác; giữ reference count đúng khi chuyển `ByteBuf`.
6. Xử lý kết nối thất bại, ngắt giữa chừng, half-close, handshake và các chính sách đóng phù hợp.
7. Xây dựng kiểm thử cho peer chậm, hai chiều chậm, race bất đồng bộ, lỗi ghi và rò bộ nhớ.

## 2. Bridge/proxy là gì?

**Bridge** hoặc **TCP proxy** chấp nhận dữ liệu từ một `Channel` rồi chuyển sang một `Channel` khác. Ví dụ: gateway nhận kết nối từ client A, mở kết nối tới upstream server B và chuyển tiếp dữ liệu theo cả hai chiều.

```text
Client A                  Netty Proxy                         Server B
   |                   +----------------+                        |
   | ---- TCP bytes -->| Channel A      |--- TCP bytes -------->|
   |                   |      A → B     |                        |
   | <-- TCP bytes ----| Channel B      |<-- TCP bytes ---------|
   |                   |      B → A     |                        |
   |                   +----------------+                        |
```

**Hai hướng là hai luồng dữ liệu độc lập về điều tiết:**

- **A → B:** nhận từ Channel A, ghi vào Channel B. Nếu B ghi chậm, giảm/đình chỉ **đọc từ A**.
- **B → A:** nhận từ Channel B, ghi vào Channel A. Nếu A ghi chậm, giảm/đình chỉ **đọc từ B**.

Một kết nối TCP được gọi là *writable* theo bộ đệm outbound của Netty không có nghĩa ứng dụng đầu xa đã đọc hoặc xử lý byte đó.

Bridge khác với một server xử lý request bình thường: dữ liệu có thể đi qua proxy rất nhanh, nhưng proxy **không được dùng bộ nhớ vô hạn** để hấp thụ chênh lệch tốc độ giữa hai mạng.

### 2.1. Ví dụ thực tế

Giả sử A gửi dữ liệu lên proxy tốc độ 12 MiB/s, trong khi tuyến tới B chỉ truyền được 2 MiB/s.

```text
Dữ liệu vào hướng A → B:   12 MiB/s
Dữ liệu rời hướng A → B:    2 MiB/s
Tồn đọng tăng xấp xỉ:     10 MiB/s

Sau 30 giây, nếu không có điều tiết:
30 × 10 MiB ≈ 300 MiB dữ liệu chờ
```

Nếu proxy phục vụ 2.000 cặp kết nối cùng lúc, tác động còn lớn hơn nhiều. Bổ sung RAM chỉ kéo dài thời gian trước khi vấn đề xuất hiện. Cần **truyền áp lực ngược tới nguồn đọc A**.

## 3. Dữ liệu tích tụ ở đâu trên đường A → B?

```mermaid
flowchart LR
    A[OS receive buffer A] --> R[Channel A read]
    R --> I[Inbound ByteBuf / decoder]
    I --> T[Task chờ ở EventLoop B]
    T --> O[Channel B outbound buffer]
    O --> K[OS send buffer B]
    K --> S[Server B]
    W{B writable?} -. tín hiệu .-> P[Pause/resume đọc A]
    O --> W
    P -. điều tiết .-> R
```

Có thể xảy ra tồn đọng ở nhiều vị trí:

| Vị trí | Nguyên nhân | Biện pháp |
| --- | --- | --- |
| TCP receive buffer của A | Proxy ngừng đọc A | TCP flow control làm chậm sender A theo cơ chế transport |
| Decoder/cumulation phía A | Chưa có đủ byte tạo frame hoặc đang ghép message | Giới hạn frame/message, timeout, kiểm soát số kết nối |
| Task queue của EventLoop B | A schedule write nhanh hơn B xử lý | Đặt quota **trước** khi lập lịch chuyển tiếp |
| Netty outbound buffer của B | `write()` nhanh hơn socket B đẩy được byte ra | `WriteBufferWaterMark`, kiểm tra `B.isWritable()` |
| TLS/encoder và socket B | Mã hóa hoặc mạng chậm | Giới hạn in-flight, metric và chính sách timeout |
| Queue riêng do proxy tạo | A đọc tiếp khi B chưa sẵn sàng | Queue hữu hạn theo byte **và** số item |

Không có một bộ đếm duy nhất đo được toàn bộ bộ nhớ đang giữ. `B.isWritable()` là tín hiệu quan trọng nhưng không thay thế quota ở ứng dụng hoặc giới hạn tổng bộ nhớ của node.

## 4. Quy tắc vàng: kiểm tra Channel *đích*, điều tiết Channel *nguồn*

Với chiều **A → B**, câu hỏi là: “B còn khả năng nhận thêm write từ proxy không?”. Nếu không, hãy tạm dừng việc đọc thêm từ A.

| Điều kiện | Phản ứng đúng cho chiều A → B |
| --- | --- |
| `B.isWritable() == true`, quota còn | Cho phép đọc thêm từ A |
| `B.isWritable() == false` | Tạm dừng auto-read A |
| B writable trở lại và quota đã hạ | Tiếp tục đọc A |
| B đã đóng hoặc write vào B lỗi | Dọn dữ liệu đang sở hữu; đóng cặp hoặc xử lý half-close theo policy |
| Quota A → B vượt giới hạn | Từ chối/đóng theo chính sách, không tiếp tục tích lũy |

Đối với chiều **B → A**, đổi vai trò A và B tương ứng. Mỗi chiều có quota, điều kiện đọc và bộ đếm riêng.

**Không nhầm tín hiệu:** `A.isWritable() == false` liên quan đến **ghi ra A** (chiều B → A), không trực tiếp bảo bạn phải ngừng đọc A cho chiều A → B. Để điều tiết A → B, kiểm tra **B.isWritable()**.

### 4.1. Hai cơ chế bổ sung cho nhau

1. **`WriteBufferWaterMark`** trên B biểu thị khi pending outbound bytes cao hoặc đã giảm. Khi vượt high watermark, Netty có thể báo B không writable; khi giảm dưới low watermark, Netty có thể writable lại.
2. **`AUTO_READ`** trên A quyết định có tiếp tục chủ động đọc inbound từ A. Tắt auto-read giảm lượng dữ liệu tiếp tục đi vào handler; TCP bên ngoài vẫn có thể giữ dữ liệu trong receive buffer.

`setAutoRead(false)` **không xóa** dữ liệu đã được giải mã hoặc byte đã đọc vào bộ nhớ. `setAutoRead(true)` không cam kết đọc đúng một message mới; một lần read loop có thể sinh **nhiều lần `channelRead()`**, đặc biệt khi codec giải mã nhiều frame từ cùng một read.

Vì vậy cần hard limit ngoài việc bật/tắt auto-read.

## 5. Chọn chiến lược điều tiết

Có hai cách thường gặp, tùy mức độ kiểm soát mong muốn.

### 5.1. Auto-read theo writability

Dễ hiểu và phù hợp TCP relay:

```text
Khi B chuyển sang unwritable:
    A.config().setAutoRead(false)

Khi B writable lại:
    A.config().setAutoRead(true)
```

Nên đặt điều kiện bổ sung: chỉ đọc A nếu B đã kết nối, ứng dụng chưa đóng, và queue/in-flight bytes của chiều A → B vẫn trong ngưỡng.

### 5.2. Manual read theo tín hiệu hoàn tất

Có thể đặt `AUTO_READ=false` từ đầu, tự gọi `A.read()` khi muốn cấp thêm quyền đọc. Sau khi các write sang B hoàn tất, tiếp tục đọc A nếu B writable.

```text
A.read() -> A nhận byte -> B.writeAndFlush(...)
                               |
                        write future done
                               |
                     nếu B vẫn writable
                               |
                            A.read()
```

Cách này có thể giảm số write cùng lúc, nhưng **một `read()` không bảo đảm chỉ sinh ra một `channelRead()`**; decoder có thể phát nhiều message trong cùng một vòng đọc. Nếu cần giới hạn cứng, vẫn cần quota và đo kích thước từng message.

Bài này dùng **auto-read + quota in-flight** để minh họa đồng thời tín hiệu `isWritable` và ngân sách bộ nhớ.

## 6. Cấu hình nền: watermarks và cặp Channel

Ví dụ Netty 4.1: phía server dùng `ServerBootstrap` để nhận kết nối A; mỗi A tạo một outbound client channel B bằng `Bootstrap`. Khi B kết nối thành công mới liên kết hai phía và cho bắt đầu đọc lưu lượng nghiệp vụ.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

WriteBufferWaterMark marks =
    new WriteBufferWaterMark(64 * 1024, 256 * 1024);

// Với accepted Channel A:
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK, marks);

// Với outbound Channel B:
clientBootstrap.option(
    ChannelOption.WRITE_BUFFER_WATER_MARK, marks);
```

`ServerBootstrap.childOption(...)` áp dụng cho các accepted channels; `Bootstrap.option(...)` áp dụng cho outbound channels. Hai channel cần watermark vì **mỗi channel vừa là nguồn của một chiều vừa là đích của chiều còn lại**.

Một TCP proxy dùng manual read trước khi liên kết nên tắt auto-read của các channel **từ lúc khởi tạo**, chẳng hạn:

```java
serverBootstrap.childOption(ChannelOption.AUTO_READ, false);
clientBootstrap.option(ChannelOption.AUTO_READ, false);
```

Nếu proxy **kết thúc TLS** ở một hoặc cả hai phía, việc tắt đọc trước TLS handshake có thể khiến handshake không tiến triển. Khi đó phải quản lý giai đoạn handshake riêng, chỉ chuyển sang chế độ điều tiết relay sau khi những phiên bắt tay cần thiết thành công.

**Quy trình ghép cặp an toàn:**

1. Server nhận A, thiết lập pipeline/handler cho A và chưa cấp quyền đọc payload.
2. Proxy khởi tạo kết nối TCP tới B bằng `Bootstrap.connect(...)` bất đồng bộ. Không chặn `EventLoop` bằng `sync()`.
3. Khi B active, gắn handler relay lên cả A và B; liên kết A ↔ B trên EventLoop tương ứng.
4. Sau khi cả hai phía đã sẵn sàng, bật đọc có điều kiện theo writability/quota.
5. Nếu connect B lỗi hoặc A ngắt trong lúc kết nối, đóng/dọn nửa còn lại.

## 7. Ví dụ Java: relay hai chiều có quota theo byte và số message

Đoạn sau minh họa một **handler chuyển tiếp byte TCP**. Mỗi Channel có **một instance `RelayHandler`**, được liên kết với peer tương ứng. Giả sử các handler này nằm sau những codec cần thiết và nhận `ByteBuf` của luồng cần relay.

Chính sách sử dụng trong ví dụ:

- Khi pending đạt **256 KiB hoặc 64 item**, tạm ngừng đọc nguồn.
- Chỉ resume sau khi pending giảm còn **64 KiB và 16 item** trở xuống, đồng thời peer writable.
- Giới hạn cứng mỗi chiều: **512 KiB và 128 item**. Nếu vượt, đóng cặp để bảo vệ bộ nhớ.
- Tất cả state `pendingBytes`, `pendingItems` và `pausedForQuota` của mỗi handler chỉ được cập nhật trên **EventLoop của channel nguồn**.
- Buffer inbound được giao quyền sở hữu cho `peer.writeAndFlush(...)`. Khi không thể chuyển, phải `ReferenceCountUtil.release(...)`.

### 7.1. Handler relay

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class RelayHandler extends ChannelInboundHandlerAdapter {

    private static final long MAX_PENDING_BYTES = 512L * 1024;
    private static final int MAX_PENDING_ITEMS = 128;

    private static final long PAUSE_BYTES = 256L * 1024;
    private static final int PAUSE_ITEMS = 64;

    private static final long RESUME_BYTES = 64L * 1024;
    private static final int RESUME_ITEMS = 16;

    private volatile ChannelHandlerContext localCtx;

    // Chỉ đọc/ghi các field bên dưới trên EventLoop của channel nguồn.
    private Channel peer;
    private RelayHandler reverseRelay;
    private long pendingBytes;
    private int pendingItems;
    private boolean pausedForQuota;
    private boolean closed;

    @Override
    public void handlerAdded(ChannelHandlerContext ctx) {
        localCtx = ctx;
        // Chưa biết đích cho tới khi TCP connect và bind() xong.
        ctx.channel().config().setAutoRead(false);
    }

    // Gọi khi đã có Channel đích. Có thể gọi từ EventLoop khác.
    void bind(Channel target, RelayHandler reverse) {
        ChannelHandlerContext ctx = localCtx;
        if (ctx == null) {
            throw new IllegalStateException("Handler not added");
        }
        ctx.executor().execute(() -> {
            if (closed) return;
            this.peer = target;
            this.reverseRelay = reverse;
            refreshReadPermission();
        });
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        // Ví dụ này chỉ chuyển tiếp ByteBuf.
        if (!(msg instanceof ByteBuf)) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        Channel target = peer;
        if (closed || target == null || !target.isActive()) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        int bytes = ((ByteBuf) msg).readableBytes();

        // Hard cap được kiểm tra TRƯỚC khi schedule write
        // trên EventLoop của target, kể cả target dùng thread khác.
        if (pendingItems >= MAX_PENDING_ITEMS
                || bytes > MAX_PENDING_BYTES - pendingBytes) {
            ReferenceCountUtil.release(msg);
            closePair();
            return;
        }

        pendingItems++;
        pendingBytes += bytes;

        if (pendingBytes >= PAUSE_BYTES
                || pendingItems >= PAUSE_ITEMS) {
            pausedForQuota = true;
        }
        refreshReadPermission();

        // Chuyển quyền sở hữu msg cho Netty outbound pipeline của target.
        target.writeAndFlush(msg).addListener((ChannelFutureListener) f -> {
            Runnable completedOnSource = () -> {
                pendingItems--;
                pendingBytes -= bytes;

                if (!f.isSuccess()) {
                    closePair();
                    return;
                }
                refreshReadPermission();
            };

            // Write future có thể hoàn tất trên EventLoop của target.
            // Counters thuộc về EventLoop của source.
            if (ctx.executor().inEventLoop()) {
                completedOnSource.run();
            } else {
                ctx.executor().execute(completedOnSource);
            }
        });
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx)
            throws Exception {
        // Writability của chính channel này ảnh hưởng đến
        // việc đọc ở channel NGƯỢC LẠI, nơi nó là đích ghi.
        if (reverseRelay != null) {
            reverseRelay.scheduleReadRefresh();
        }
        ctx.fireChannelWritabilityChanged();
    }

    // Hàm này được gọi cả khi hai Channel khác EventLoop.
    private void scheduleReadRefresh() {
        ChannelHandlerContext ctx = localCtx;
        if (ctx == null) return;
        if (ctx.executor().inEventLoop()) {
            refreshReadPermission();
        } else {
            ctx.executor().execute(this::refreshReadPermission);
        }
    }

    // Chỉ gọi trên EventLoop của channel nguồn.
    private void refreshReadPermission() {
        if (pausedForQuota
                && pendingBytes <= RESUME_BYTES
                && pendingItems <= RESUME_ITEMS) {
            pausedForQuota = false;
        }

        Channel target = peer;
        boolean canRead = !closed
            && target != null
            && target.isActive()
            && target.isWritable()
            && !pausedForQuota;

        localCtx.channel().config().setAutoRead(canRead);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx)
            throws Exception {
        closePair();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx)
            throws Exception {
        closePair();
    }

    private void closePair() {
        if (closed) return;
        closed = true;
        ChannelHandlerContext ctx = localCtx;
        if (ctx != null) {
            ctx.channel().config().setAutoRead(false);
            ctx.close();
        }
        Channel target = peer;
        if (target != null) target.close();
    }
}
```

Đoạn code chuyển message trực tiếp cho outbound pipeline nên không tạo queue payload thứ ba do ứng dụng quản lý. Các `ByteBuf` đã được `writeAndFlush` tiếp nhận nằm trong vòng đời ghi của Netty, còn các bộ đếm pending theo dõi phần dữ liệu **đã giao đi nhưng chưa hoàn thành write future**. Khi queue write trên target EventLoop đang chậm, quota đã được đặt ở EventLoop nguồn **trước khi** tác vụ cross-thread được thêm vào.

**Giới hạn cần biết về ví dụ:** đây là skeleton dành cho giáo dục, không phải proxy production đầy đủ. Nó áp dụng chính sách đóng cả cặp khi quá tải/lỗi; chưa có connect timeout, half-close tinh vi, retry, metrics thực tế, giới hạn tổng node hoặc cấu hình TLS. Nếu ứng dụng có logic chuyển đổi dữ liệu hoặc queue riêng, phải tính cả lượng dữ liệu giữ ở các thành phần đó.

### 7.2. Liên kết hai handler sau khi kết nối thành công

Giả sử `front` là Channel của client đã accept, `back` là Channel outbound vừa connect thành công và mỗi pipeline đã thêm một `RelayHandler`:

```java
RelayHandler fromFront =
    front.pipeline().get(RelayHandler.class);
RelayHandler fromBack =
    back.pipeline().get(RelayHandler.class);

if (fromFront == null || fromBack == null) {
    front.close();
    back.close();
} else {
    fromFront.bind(back, fromBack);
    fromBack.bind(front, fromFront);
}
```

Lời gọi `bind` đưa việc thay đổi state tới EventLoop riêng của từng channel. Hai phía sẽ tự kiểm tra trạng thái đích và cấp quyền đọc khi sẵn sàng.

Để giảm race ở quá trình khởi tạo, nên **đưa trạng thái “both ready” vào cơ chế ghép cặp** rồi mới cấp quyền đọc cho cả hai chiều; hoặc dùng cùng một EventLoop cho cặp Channel khi kiến trúc cho phép. Dù dùng cùng một EventLoop, vẫn cần quota vì tốc độ producer có thể lớn hơn khả năng ghi thực tế.

Khi triển khai proxy đầy đủ, mã kết nối cần kiểm tra trường hợp A đóng **trong lúc** B đang connect và đóng B ngay nếu nó kết nối xong sau đó.

## 8. Vì sao quota cần đặt trước khi chuyển EventLoop?

Một lỗi tinh vi khi A và B dùng hai EventLoop:

```java
// Dễ gây backlog nếu A phát nhanh:
// Gửi tác vụ sang B trước rồi mới tính quota bên B.
target.eventLoop().execute(() -> {
    if (target.isWritable()) {
        target.writeAndFlush(msg);
    }
});
```

Giả sử EventLoop A nhận 10.000 `ByteBuf` mỗi giây, nhưng EventLoop B đang bận. A có thể đẩy hàng nghìn tác vụ chứa reference `ByteBuf` sang queue của B **trước khi** B xử lý và báo `isWritable=false`. Watermark outbound của B không nhất thiết phản ánh các tác vụ chưa chạy.

Quy tắc đúng:

1. Trên nguồn A, kiểm tra quota tính bằng **byte và item**.
2. Chỉ khi còn quota mới chuyển quyền sở hữu `ByteBuf` sang một write bất đồng bộ cho B.
3. Khi write future hoàn tất, cập nhật quota trở lại trên EventLoop A.
4. Nếu đạt ngưỡng pause, tạm dừng auto-read A.
5. Nếu vượt hard cap do các lần đọc/giải mã đã có sẵn, từ chối và đóng theo chính sách.

Trong thực tế, quota per-direction không bao gồm mọi buffer của kernel/TLS. Hãy thêm hạn mức **toàn proxy node** và giới hạn kích thước message/frame từ các decoder.

### 8.1. Tại sao phải đếm cả item?

Nếu mỗi message chỉ có vài byte hoặc thậm chí rỗng, giới hạn 512 KiB vẫn có thể chứa hàng trăm nghìn task/object. Trên chiều ngược lại, một message rất lớn có thể chiếm phần lớn budget chỉ trong một lần đọc.

Vì thế mỗi chiều cần ít nhất:

- `pendingBytes`: byte của payload đang chờ write future.
- `pendingItems`: số message/frame đang chờ.
- Watermark pause/resume có **hysteresis**.
- Hard cap để tránh một đợt decode lớn vượt ngưỡng tạm dừng.

## 9. Vòng đời ByteBuf và quy tắc sở hữu

Trong Netty, inbound `ByteBuf` thường thuộc quyền sở hữu của pipeline. Nếu nhận bằng `ChannelInboundHandlerAdapter`, handler phải chuyển tiếp hoặc release đúng cách.

| Tình huống | Ai chịu trách nhiệm? |
| --- | --- |
| A nhận `ByteBuf` rồi gọi `B.writeAndFlush(buf)` thành công về mặt enqueue | Quyền sở hữu được chuyển sang outbound của B; handler A **không** release thêm |
| B không còn active trước khi gọi write | Handler A gọi `ReferenceCountUtil.release(buf)` |
| Bộ giới hạn từ chối trước khi gọi write | Handler A release buffer vừa nhận |
| Handler cần lưu buffer sau callback | Cần `retain()` hoặc sao chép rồi release đúng một lần |
| Chuyển qua queue ứng dụng | Queue phải có owner, quota, logic dọn khi hủy/đóng |
| Cả cặp đóng khi vẫn có write pending | Netty xử lý/release các message đã nhận vào outbound; ứng dụng dọn buffer còn tự sở hữu |

Đoạn code chính **không** gọi `retain()` trước khi `writeAndFlush` vì nó chuyển quyền sở hữu **nguyên ByteBuf** tới outbound Netty. Chỉ được dùng cách này khi buffer **không còn bị handler nguồn sử dụng** sau lời gọi write.

**Đừng gửi cùng một instance `ByteBuf` tới nhiều Channel** mà không thiết kế reference count riêng. Trong trường hợp fanout tới nhiều đích, cần tạo bản sao hoặc `retainedDuplicate()` theo đúng quyền sở hữu cho mỗi outbound frame.

### 9.1. Failure path quan trọng

Netty thông thường trả `ChannelFuture` khi `writeAndFlush` được gọi và sẽ xử lý thất bại bất đồng bộ. Một lớp adapter tự viết có thể phát sinh ngoại lệ *trước khi* nhận ownership. Nếu thêm wrapper tùy biến, hãy xác định rõ tại điểm nào trách nhiệm release được chuyển; không viết `catch` rồi release mù quáng một `ByteBuf` đã được đưa vào outbound, vì điều đó có thể làm **double release**.

## 10. Đóng kết nối, half-close và lỗi ghi

Ví dụ relay ở trên dùng chính sách đơn giản: một phía đóng/lỗi thì đóng cả cặp.

Nhưng TCP có thể có **half-close**: A gửi FIN (ngừng gửi) nhưng vẫn muốn nhận dữ liệu từ B. Trong proxy hỗ trợ half-close, cần:

1. Phân biệt **input shutdown** với channel đóng hoàn toàn, nếu transport hỗ trợ.
2. Sau khi **toàn bộ write của chiều A → B đã hoàn tất**, chuyển sang shutdown output của B thay vì đóng toàn bộ socket ngay.
3. Vẫn giữ chiều B → A hoạt động để nhận phản hồi.
4. Đóng hẳn hai phía khi cả hai chiều hoàn tất hoặc gặp lỗi/timeout.

Netty có các API liên quan như `ChannelInputShutdownEvent`, `ChannelOption.ALLOW_HALF_CLOSURE` và `DuplexChannel.shutdownOutput()` cho transport hỗ trợ. Không nên bật half-close tùy tiện cho tất cả protocol: HTTP request/response, WebSocket close handshake và các protocol ứng dụng có quy tắc đóng riêng.

### 10.1. Khi đích B đang lỗi

| Sự kiện | Hành động |
| --- | --- |
| `Bootstrap.connect(B)` thất bại | Đóng A; ghi metric kết nối upstream lỗi |
| `B.write(...)` future thất bại | Đóng cặp hoặc quyết định retry khi giao thức hỗ trợ |
| B không writable trong thời gian dài | Có hạn timeout và chính sách slow-peer |
| A đóng trước khi B connect xong | Hủy/đóng B khi kết nối hoàn tất hoặc thất bại |
| Cặp relay bị đóng giữa nhiều write | Giải phóng quota/reference, không tạo task mới vô hạn |
| TLS handshake hoặc xác minh chứng chỉ thất bại | Không bắt đầu chuyển tiếp application data; đóng và ghi nhận lỗi |

**Không retry mù quáng payload TCP đã gửi một phần.** Write future không cung cấp một ranh giới giao dịch nghiệp vụ hay bảo đảm receiver chưa xử lý dữ liệu. Với dữ liệu cần retry/replay, phải có framing, sequence và semantics ở tầng ứng dụng.

## 11. TLS, HTTP, WebSocket: bridge ở tầng nào?

Bridge có thể hoạt động ở nhiều tầng:

| Kiểu proxy | Dữ liệu mà handler chuyển tiếp | Vấn đề riêng |
| --- | --- | --- |
| **TCP passthrough** | Byte từ TCP A sang TCP B, không giải mã giao thức ứng dụng | Điều tiết theo byte, half-close, timeout |
| **TLS passthrough** | Byte TLS đã mã hóa; TLS được kết thúc ở hệ thống bên ngoài | Không tự tạo `SslHandler` để “giải mã” lưu lượng passthrough |
| **TLS termination + re-encryption** | Byte ứng dụng sau `SslHandler` phía A, rồi mã hóa lại qua `SslHandler` phía B | Hai TLS handshake độc lập, chứng chỉ, timeout, extra buffer |
| **HTTP reverse proxy** | HTTP request/response, body/chunk | Framing, request multiplexing, body size, timeout, cancellation |
| **WebSocket proxy** | WebSocket frames hoặc application messages | Fragmentation, control frame, Ping/Pong, Close, kích thước message |
| **HTTP/2 proxy** | Streams và frames multiplexed | Flow control theo stream/connection, WINDOW_UPDATE, priority |

Ví dụ `RelayHandler` ở mục 7 chỉ chuyển **`ByteBuf`**, phù hợp raw TCP. Với HTTP/2 và WebSocket, phải giữ đúng ranh giới, lifecycle, thứ tự frame/control và các chính sách riêng. Không mặc nhiên áp `setAutoRead(false)` của cả TCP channel như giải pháp duy nhất cho một stream HTTP/2, vì điều đó có thể làm các stream khác và control frames bị chặn chung.

Khi TLS termination, việc điều tiết read cần tránh chặn handshake hoặc TLS control record cần thiết. Tách giai đoạn handshake với relay và đo thêm overhead của TLS, thay vì áp cùng ngưỡng như raw TCP mà không kiểm chứng.

### 11.1. Không làm nghẽn cả proxy vì một client chậm

Một node có thể có hàng nghìn cặp Channel. Không dùng một biến `paused` toàn cục cho mọi cặp, và không chờ `future.sync()` hoặc `Thread.sleep()` trên EventLoop.

Mỗi cặp cần giới hạn và trạng thái riêng. Nếu nhiều cặp cùng chậm, quota toàn node hoặc admission ở đầu kết nối phải ngăn tổng lượng bộ nhớ được cấp vượt khả năng phục vụ.

## 12. Những deadlock logic có thể xảy ra

Điều tiết hai chiều có thể gây “treo” nếu sử dụng tín hiệu sai hoặc không resume.

### 12.1. Pause nhầm channel

Sai:

```java
// B đang unwritable, nhưng lại tắt đọc B.
// Đoạn này điều tiết sai chiều A → B:
if (!back.isWritable()) {
    back.config().setAutoRead(false);
}
```

Đúng về mặt hướng dữ liệu: **B unwritable ⇒ giảm đọc A**. Nếu A unwritable ⇒ giảm đọc B.

### 12.2. Quên sự kiện writable trở lại

Nếu A ngừng đọc vì B unwritable mà không lắng nghe `channelWritabilityChanged()` của B, A có thể bị pause mãi ngay cả khi B hồi phục.

Handler ở B phải thông báo cho state điều tiết **A → B**. Khi hai Channel khác EventLoop, đưa cập nhật trạng thái về EventLoop của A.

### 12.3. Đòi hai chiều đều writable mới đọc

Một quy tắc kiểu “chỉ cho A và B đọc khi **cả A.isWritable và B.isWritable**” là quá bảo thủ. Nó có thể làm luồng B → A ngừng tiến độ dù bottleneck chỉ nằm ở chiều A → B.

Đánh giá từng hướng riêng. Nếu giao thức thực sự có quan hệ nhân quả giữa hai chiều (request/response hoặc command protocol), có thể cần bộ điều phối tầng ứng dụng, nhưng đó là quyết định độc lập với writability thuần TCP.

### 12.4. Quên dữ liệu đang bay

`setAutoRead(false)` không thu hồi các message đã đọc, các task đã schedule và các `ByteBuf` nằm ở outbound. Nếu chỉ tắt đọc mà không có hard limit/quota, vẫn có thể bị memory spike khi decoder phát nhiều message trong một đợt.

## 13. Tối ưu relay khi tải lớn

### 13.1. Gom write và flush

`writeAndFlush` cho từng `ByteBuf` dễ đọc và phù hợp ví dụ. Với thông lượng cao, có thể chuyển sang nhiều `write(...)` rồi một `flush()` ở `channelReadComplete`, tránh flush quá thường xuyên.

Cần giữ **thứ tự write và flush trên EventLoop của đích**, đặc biệt khi nguồn và đích khác EventLoop. Đừng giả định mọi thao tác cross-thread diễn ra đồng thời hoặc không có queue; kiểm tra việc định lịch để không tăng backlog không kiểm soát.

### 13.2. Dùng manual read khi cần mức độ kiểm soát chặt

Với protocol có message boundaries rõ và nhu cầu serial hóa write, manual `read()` theo write completion có thể đơn giản hơn. Tuy nhiên, nếu decoder phát nhiều message từ một read, vẫn phải có giới hạn in-flight. Khi dùng TLS hoặc HTTP/2, manual read cần phối hợp với control traffic để tránh dừng toàn phiên quá lâu.

### 13.3. Cân đối giới hạn với quy mô node

Ví dụ nếu mỗi hướng được giữ tối đa 512 KiB và node có 5.000 cặp:

```text
5.000 cặp × 2 chiều × 512 KiB
= 5.120.000 KiB
≈ 4,88 GiB
```

Đây chỉ là mức quota lý thuyết cho phần pending do ứng dụng đo, **không phải upper bound của RSS**. Outbound watermarks không phải hard caps; chưa tính TCP socket buffers, TLS, ByteBuf allocator và object overhead.

Trong production, đặt cả giới hạn **theo connection**, **theo node** và **theo upstream/tenant** để một nhóm client không chiếm hết tài nguyên của những nhóm khác.

## 14. Kiểm thử bridge hai chiều

`EmbeddedChannel` giúp kiểm tra logic pipeline, reference count và sự kiện writability nhân tạo. Để kiểm tra TCP flow control, EventLoop scheduling cross-thread, backlog socket và TLS thật, cần integration/load test qua kết nối mạng thật.

### 14.1. Ma trận tình huống

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| A gửi khi B writable và còn quota | Byte được chuyển tới B theo đúng thứ tự |
| B chậm, outbound vượt high watermark | Đọc A bị pause; B → A vẫn có thể tiến triển |
| B writable lại dưới low watermark | A resume khi pending quota đã giảm đủ |
| A chậm ở chiều B → A | Đọc B bị pause, chiều A → B không bị pause nhầm |
| A và B đều chậm | Hai chiều áp quota độc lập, không có queue tăng vô hạn |
| Một lần read giải mã nhiều message | Hard cap chặn vượt ngân sách, không phụ thuộc giả định một read = một message |
| A và B dùng hai EventLoop khác nhau | Bộ đếm và quyết định đọc cập nhật trên EventLoop đúng |
| B đóng ngay sau khi A đọc payload | ByteBuf được chuyển giao hoặc release đúng, cặp được dọn |
| Write future báo lỗi | Đóng theo policy, không retry byte tùy tiện |
| Accepted A đóng khi B vẫn đang connect | B được hủy/đóng sau khi kết nối hoàn tất |
| Quá giới hạn byte hoặc item | Từ chối/đóng, không tiếp tục schedule vô hạn |
| Chạy tải kéo dài với peer không đọc | RAM và số task đang chờ được kiểm soát |
| TLS handshake chưa hoàn thành | Không bắt đầu relay application data sớm |
| Half-close được bật | Chỉ đóng chiều write phù hợp sau khi flush hết dữ liệu liên quan |

### 14.2. Kiểm tra reference count

Nếu một inbound `ByteBuf` không được chuyển tiếp do peer inactive, phải trả reference. Nếu đã giao cho outbound, không release lần hai. Với `EmbeddedChannel`, có thể đưa `ByteBuf` vào pipeline, đọc outbound của peer và release buffer ở test; khi kết thúc dùng `finishAndReleaseAll()` để tránh giữ buffer test.

Không viết test chỉ khẳng định một biến `paused` được đặt: cần xác minh rằng **source ngừng đọc**, sau đó **resume khi peer khôi phục**, và payload không bị lặp/sai thứ tự.

### 14.3. Đo các chỉ số thực tế

| Metric | Mục đích |
| --- | --- |
| Số cặp proxy active | Quy mô |
| Số kết nối A/B unwritable | Sức ép outbound |
| Thời gian mỗi chiều bị pause | Độ dài nghẽn |
| Pending bytes/items mỗi chiều, p95/p99 | Dữ liệu đang bay |
| Tuổi write pending lớn nhất | Phát hiện peer “treo” |
| Số lần đóng do quota | Tỷ lệ slow-peer |
| Connect failure, timeout, reset | Sức khỏe upstream |
| EventLoop task latency | Tắc do lịch tác vụ |
| Heap, direct memory, RSS, GC | Nguy cơ cạn bộ nhớ |
| Throughput và RTT hai chiều | Tìm bottleneck mạng/đích |

Kết hợp throughput vào/ra và pending bytes để biết nghẽn là do mạng, ứng dụng xử lý hay EventLoop. Đừng chỉ nhìn một lần `isWritable=false` rồi kết luận upstream hỏng.

## 15. Lỗi thường gặp khi viết Netty proxy

| Lỗi | Hậu quả | Sửa thế nào? |
| --- | --- | --- |
| Điều tiết nguồn dựa trên `source.isWritable()` | Pause/resume sai chiều | Dựa trên **destination.isWritable()** |
| Bị unwritable nhưng vẫn `writeAndFlush()` vô hạn | Buffer tăng, OOM | Pause nguồn, quota trước khi enqueue |
| Chỉ đặt watermark, không hard cap | Cross-EventLoop task queue tích tụ | Count byte/item trước khi schedule |
| Quên lắng nghe `channelWritabilityChanged` | Kết nối bị pause mãi | Peer báo sự kiện để resume nguồn |
| Dùng một `RelayHandler` cho nhiều Channel | Trạng thái cặp bị trộn | Một instance cho mỗi Channel, không `@Sharable` |
| `sync()/await()` trong EventLoop | Chặn nhiều kết nối, có thể deadlock | Listener bất đồng bộ |
| Forward `ByteBuf` rồi release tiếp | Double release | Chuyển ownership một lần |
| Không release khi peer không active | Leak direct memory | Release trong đường từ chối |
| Tắt auto-read ngay trước TLS handshake | Handshake không tiến triển | Tách giai đoạn handshake |
| Đóng cả cặp cho mọi TCP FIN | Mất half-close nếu protocol cần | Thiết kế input/output shutdown riêng |
| Retry mù quáng khi ghi lỗi | Duplicate/không rõ đã gửi bao nhiêu byte | Chỉ retry với semantics ở tầng ứng dụng |
| Không đặt quota toàn node | Nhiều cặp “nhỏ” vẫn chiếm nhiều GiB | Quota tổng và admission per-tenant |

## 16. Quy trình triển khai đáng tin cậy

1. Xác định bridge thuộc tầng nào: TCP passthrough, TLS termination hay proxy protocol ứng dụng.
2. Vẽ **hai chiều A → B và B → A**, liệt kê tất cả điểm có thể tích tụ dữ liệu.
3. Cấu hình `WriteBufferWaterMark` cho mỗi Channel và chọn quota byte/item phù hợp burst, RTT, tổng connection.
4. Khởi tạo cả hai handler/cặp, chỉ bắt đầu đọc payload khi upstream đã active và các handshake cần thiết thành công.
5. Gắn tín hiệu `destination.isWritable()` với quyết định đọc của **source**, bảo đảm có cơ chế resume.
6. Đặt quota **trước** mọi chuyển giao sang EventLoop khác; giữ ownership của `ByteBuf` rõ ràng.
7. Quy định khi peer chậm/lỗi, kết nối nửa đóng, timeout, quota vượt mức và cách dọn tài nguyên.
8. Kiểm thử burst, nghẽn kéo dài, khác EventLoop, disconnect và kiểm chứng không tăng RAM vô hạn.

## 17. Câu hỏi tự kiểm tra

1. Khi B unwritable trong chiều A → B, nên tắt đọc ở A hay B? Vì sao?
2. Tại sao `isWritable()` của A không đủ để điều tiết dữ liệu từ A sang B?
3. Khi A và B dùng EventLoop khác nhau, vì sao việc đếm pending **sau** khi đặt task lên EventLoop B dễ dẫn đến backlog?
4. Vì sao `AUTO_READ=false` chưa bảo đảm không có thêm `channelRead()` hoặc không vượt ngưỡng trong cùng đợt read?
5. Một `ByteBuf` đã được `B.writeAndFlush(buf)` nhận quyền sở hữu có cần `release()` ở handler A không?
6. Bridge có thể hỗ trợ TCP half-close thế nào mà vẫn bảo toàn dữ liệu đã nhận?
7. Nếu proxy dùng TLS termination, tại sao không nên áp ngay chế độ “pause tất cả read” trước khi handshake xong?
8. Nếu cả hai chiều đều chậm, có nhất thiết phải dừng cả hai chiều cùng lúc không?
9. Vì sao nên đo pending count và pending bytes đồng thời?
10. Điều gì cần bổ sung để bộ relay minh họa trở thành một proxy production đáng tin cậy?

## 18. Tài liệu tham khảo

- **Netty 4.1 API:** `Channel`, `ChannelConfig`, `ChannelOption.AUTO_READ`, `WriteBufferWaterMark`, `ChannelInboundHandler.channelWritabilityChanged`, `ChannelFuture`.
- **Netty 4.1 API:** `ChannelInboundHandlerAdapter`, `ByteBuf`, `ReferenceCountUtil`, `Bootstrap`, `ServerBootstrap`, `EmbeddedChannel`.
- **Netty 4.1 API:** `ChannelInputShutdownEvent`, `DuplexChannel` và `SslHandler` cho half-close và TLS.
- **TCP flow control:** nhận thức về receive window, send buffer, read/write progression và ảnh hưởng của peer đọc chậm.

> **Ghi nhớ:** Với bridge A ↔ B, *đích ghi chậm* phải tạo tín hiệu điều tiết *nguồn đọc tương ứng*. Bảo vệ bộ nhớ bằng quota trước khi lên lịch tác vụ, quản lý vòng đời `ByteBuf` và giữ tiến độ hai chiều độc lập.
