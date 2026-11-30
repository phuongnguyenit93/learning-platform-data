# Handler xử lý hết sự kiện và handler chỉ quan sát

> **Chương:** Pipeline  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, hiểu EventLoop, Channel, pipeline handler, codec và transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Trong Netty, nhiều handler có thể cùng tham gia xử lý một sự kiện trên một `Channel`. Nhưng **được gọi trước không đồng nghĩa phải chặn sự kiện lại**. Có handler chỉ ghi nhận thông tin rồi **chuyển tiếp**; có handler tiêu thụ message, tạo phản hồi và **chủ ý dừng lan truyền sự kiện đó**; cũng có handler biến đổi message thành dạng khác rồi chuyển message mới đi tiếp.

Khác biệt nằm ở **quyết định có gọi phương thức chuyển tiếp sự kiện hay không**, không nằm ở tên class hay số lượng callback được override. Với inbound `channelRead`, lời gọi quan trọng nhất là `ctx.fireChannelRead(msg)`. Thiếu nó ở một handler quan sát có thể khiến handler nghiệp vụ phía sau không bao giờ thấy request. Nhưng chuyển tiếp một `ByteBuf` đã release cũng có thể gây lỗi nghiêm trọng.

Bài này hướng dẫn thiết kế hai kiểu handler, cách lan truyền các loại sự kiện trong `ChannelPipeline`, quyền sở hữu dữ liệu và cách kiểm thử từng hợp đồng xử lý.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **handler tiêu thụ/chặn lan truyền** (*consuming/terminal handler*) và **handler quan sát/chuyển tiếp** (*observing/pass-through handler*).
2. Giải thích hướng đi của sự kiện **inbound**, thao tác **outbound** và exception trong `ChannelPipeline`.
3. Dùng đúng `ctx.fireChannelRead(msg)`, `ctx.fireChannelActive()`, `ctx.fireChannelReadComplete()`, `ctx.fireExceptionCaught(cause)` và những phương thức chuyển tiếp tương ứng.
4. Biết khi nào **không nên** gọi `fireChannelRead` vì message đã được handler tiêu thụ hoặc giải phóng.
5. Quản lý reference counting của `ByteBuf` khi quan sát, forward, chuyển đổi, giữ lại hoặc tiêu thụ.
6. Hiểu vì sao `SimpleChannelInboundHandler<T>` có hành vi auto-release khác với `ChannelInboundHandlerAdapter`.
7. Viết server Netty 4.x có observer, decoder/encoder và handler xử lý cuối; viết kiểm thử `EmbeddedChannel` để chứng minh quan sát không nuốt message.
8. Nhận diện các vấn đề thiết kế khi handler chặn lifecycle event, exception, user event hoặc dùng logger blocking trên EventLoop.

## 2. ChannelPipeline: chuỗi các điểm xử lý sự kiện

Một `Channel` có một `ChannelPipeline`. Pipeline chứa các `ChannelHandlerContext` liên kết với các handler được thêm bởi `addFirst`, `addLast`, `addBefore`, `addAfter`, `replace`... Các context giúp Netty xác định vị trí khi lan truyền sự kiện.

Ví dụ:

```text
                           INBOUND (HEAD → TAIL)
HEAD ─→ [Raw observer] ─→ [Frame decoder] ─→ [String decoder]
                                              │
                                      [Audit observer]
                                              │
                                      [Business consumer] ─→ TAIL

                            OUTBOUND (TAIL → HEAD)
HEAD ←─ [Raw observer] ←─ [Frame decoder] ←─ [String encoder]
                                              ↑
                                      [Audit observer]
                                              ↑
                                      [Business consumer]
```

Đây là sơ đồ khái niệm: **handler chỉ nhận các callback cho hướng mà nó hỗ trợ**. Ví dụ `StringDecoder` xử lý inbound, `StringEncoder` xử lý outbound; một inbound-only handler sẽ bị bỏ qua khi tìm outbound handler tiếp theo.

### Ba việc khác nhau mà handler có thể làm

| Vai trò | Khi nhận sự kiện | Điều đi tiếp | Ví dụ |
| --- | --- | --- | --- |
| **Quan sát** | Đọc metadata, đếm số request, đo metrics | **Chính sự kiện/message đó** | Audit, telemetry, tracing, log gọn nhẹ |
| **Biến đổi** | Decode/encode/chuẩn hóa | **Message đã chuyển đổi**, có thể thành nhiều message | `LineBasedFrameDecoder`, `StringDecoder` |
| **Tiêu thụ/đầu cuối** | Xử lý hoàn chỉnh; lưu, phản hồi hoặc bỏ theo chính sách | **Không forward message đã tiêu thụ** | Protocol business handler, message sink |

Một handler có thể quan sát một loại event nhưng tiêu thụ loại event khác. “Consumer” và “observer” ở đây là **vai trò thiết kế cho một sự kiện cụ thể**, không phải hai interface bắt buộc hay nhãn cố định của Netty.

**Đặc biệt:** Chặn một lần `channelRead` không có nghĩa tự động chặn mọi `channelReadComplete`, `channelInactive` hoặc `exceptionCaught`. Mỗi loại sự kiện có đường lan truyền và quyết định chuyển tiếp riêng.

## 3. Inbound: nhận được message và chuyển tiếp bằng fire

Inbound bao gồm các sự kiện như:

- `channelRegistered` / `channelUnregistered`: Channel được đăng ký hoặc gỡ khỏi EventLoop.
- `channelActive` / `channelInactive`: Channel chuyển trạng thái hoạt động.
- `channelRead`: Một message inbound được chuyển tới handler.
- `channelReadComplete`: Kết thúc một đợt xử lý đọc.
- `userEventTriggered`: Sự kiện do ứng dụng hoặc handler phát sinh, chẳng hạn idle hoặc TLS handshake event.
- `channelWritabilityChanged`: Trạng thái khả năng ghi thay đổi; dù tên nói về writable, callback này thuộc đường **inbound event**.
- `exceptionCaught`: Ngoại lệ được lan truyền qua pipeline để handler xử lý.

Đối với `channelRead`:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    // Chỉ quan sát, không tiêu thụ msg:
    inspectWithoutModifying(msg);
    ctx.fireChannelRead(msg);
}
```

`ctx.fireChannelRead(msg)` chuyển message tới **inbound handler phù hợp tiếp theo** sau context hiện tại. Nó không “gọi lại handler hiện tại”, không nhất thiết tạo thread mới và không yêu cầu transport đọc thêm.

### 3.1. Khi nào nên forward?

Nếu handler được thiết kế là **observer thuần**, nó thường phải forward message sau quan sát. Nếu handler chỉ làm telemetry thì dừng message sẽ phá luồng xử lý nghiệp vụ.

Nếu handler là **terminal consumer**, nó có thể không forward vì đã hoàn thành việc xử lý message:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        processAndConsume(msg); // Không chuyển message sang handler sau.
    } finally {
        ReferenceCountUtil.release(msg); // Chỉ nếu handler sở hữu msg.
    }
}
```

Đoạn này là **minh họa**, giả định `processAndConsume` do ứng dụng định nghĩa. Dùng nguyên tắc ownership: khi handler tiêu thụ message reference-counted, phải giải phóng sau khi xử lý; khi chuyển quyền sở hữu sang một thành phần khác thì thành phần đó chịu trách nhiệm. Không tự release một `String` vì nó không dùng reference counting.

### 3.2. Mặc định của ChannelInboundHandlerAdapter

`ChannelInboundHandlerAdapter` có các callback mặc định chuyển tiếp sự kiện tương ứng. Nhưng khi bạn **override `channelRead` mà quên gọi `ctx.fireChannelRead(msg)`**, hành vi chuyển tiếp mặc định của callback đó không còn được gọi:

```java
// SAI nếu mục tiêu chỉ là quan sát:
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    logMetadata(msg);
    // Thiếu ctx.fireChannelRead(msg) → handler sau không nhận message.
}
```

Đây không phải lỗi cú pháp hoặc lỗi bind. Server có thể vẫn nhận kết nối, decoder vẫn đọc được frame và observer vẫn log đầy đủ; chỉ **consumer ở phía sau bị đói message**. Đó là lý do cần test pipeline, không chỉ nhìn log của observer.

### 3.3. Đừng phát lại từ đầu pipeline

`ctx.fireChannelRead(msg)` tiếp tục **từ context hiện tại**. `ctx.pipeline().fireChannelRead(msg)` bắt đầu từ **đầu pipeline**, thường không phải điều một observer muốn. Dùng sai có thể làm một message bị xử lý lại, đếm lặp, gây vòng gọi hoặc sai ownership.

```text
Đúng:  observer.ctx.fireChannelRead(msg) → decoder/handler tiếp theo
Sai:   observer.ctx.pipeline().fireChannelRead(msg) → HEAD → observer lần nữa...
```

Chỉ chủ động phát lại sự kiện từ HEAD khi thực sự thiết kế một cơ chế đặc biệt và đã hiểu rõ reentrancy.

## 4. Handler chỉ quan sát: read-only, ít tác dụng phụ, luôn bảo toàn luồng

Một observer tốt thường có ba thuộc tính:

1. **Không thay đổi nội dung/readerIndex của dữ liệu**, trừ khi hợp đồng quan sát cho phép rõ ràng.
2. **Không nhận ownership của message để giữ lại**; nếu cần giữ dữ liệu cho xử lý async, phải copy hoặc retain/release đúng cách.
3. **Forward đúng sự kiện** đã nhận, trừ khi chính sách bảo mật hoặc kiểm soát truy cập chủ ý từ chối nó (lúc ấy handler không còn là observer thuần).

### 4.1. Quan sát message sau decoder

Handler quan sát chuỗi đã decode:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import java.util.concurrent.atomic.AtomicInteger;

public final class CountingObserver extends ChannelInboundHandlerAdapter {
    private final AtomicInteger seen;

    public CountingObserver(AtomicInteger seen) {
        this.seen = seen;
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof String) {
            seen.incrementAndGet();
        }
        // Forward chính msg, không tạo String/ByteBuf mới.
        ctx.fireChannelRead(msg);
    }
}
```

Ở đây `CountingObserver` không biết `PING` là yêu cầu gì; nó chỉ đếm số message dạng `String` rồi chuyển tiếp. `AtomicInteger` cho phép một metric dùng chung nhiều EventLoop an toàn về thao tác tăng đếm; vẫn phải cân nhắc contention nếu gọi ở tần suất rất cao.

Lưu ý **đếm message khác đếm bytes**. Đặt observer trước `LineBasedFrameDecoder` sẽ quan sát những mảnh TCP `ByteBuf`, không phải số câu lệnh hoàn chỉnh. Đặt nó sau `StringDecoder` sẽ đếm message đã có framing/được giải mã.

### 4.2. Quan sát ByteBuf mà không tiêu thụ bytes

`ByteBuf` có `readerIndex()` và `writerIndex()`. Các phương thức như `readByte()`, `readBytes(...)` **có thể thay đổi readerIndex**, làm decoder phía sau nhìn thấy dữ liệu thiếu.

Để quan sát không phá dữ liệu:

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    if (msg instanceof ByteBuf) {
        ByteBuf buf = (ByteBuf) msg;
        int start = buf.readerIndex();
        int count = Math.min(buf.readableBytes(), 8);

        for (int i = 0; i < count; i++) {
            int unsignedByte = buf.getUnsignedByte(start + i);
            sample(unsignedByte); // Thu thập số liệu có giới hạn.
        }
    }
    ctx.fireChannelRead(msg);
}
```

Đoạn này giả định các import `ByteBuf`, `ChannelHandlerContext` và hàm `sample(int)` do ứng dụng tự định nghĩa. `getUnsignedByte(index)` không thay đổi `readerIndex`, khác với `readUnsignedByte()`. Không log toàn bộ payload lớn hoặc đưa buffer có dữ liệu nhạy cảm vào telemetry.

### 4.3. Không dùng SimpleChannelInboundHandler như observer một cách ngây thơ

`SimpleChannelInboundHandler<I>` mặc định **auto-release** message mà nó nhận và chấp nhận xử lý. Vì vậy đoạn sau nguy hiểm với `ByteBuf`:

```java
// NGUY HIỂM: forwarding message mà autoRelease vẫn true.
new SimpleChannelInboundHandler<ByteBuf>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf msg) {
        ctx.fireChannelRead(msg);
        // Sau callback, SimpleChannelInboundHandler có thể release msg.
    }
};
```

Nếu handler sau cần đọc `msg`, buffer có thể đã bị release. Đối với observer, dùng `ChannelInboundHandlerAdapter` và forward mà **không release** thường rõ ràng hơn.

Có thể cấu hình `SimpleChannelInboundHandler` với `autoRelease=false` hoặc retain/copy theo hợp đồng, nhưng phải kiểm soát ownership xuyên suốt. Không tắt auto-release rồi quên giải phóng những message mà handler thật sự tiêu thụ.

## 5. Handler xử lý hết một sự kiện: khi nào dừng propagation?

Trong mô hình request/response, handler cuối pipeline có thể nhận command đã decode, xử lý và ghi response. Vì message inbound đã được tiêu thụ, nó **không cần gọi `fireChannelRead`**:

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, String command) {
    final String response;
    if ("PING".equals(command)) {
        response = "PONG";
    } else if (command.startsWith("ECHO ")) {
        response = command.substring(5);
    } else {
        response = "ERR unknown_command";
    }

    ctx.writeAndFlush(response + "\n");
    // Không gọi ctx.fireChannelRead(command): command đã được xử lý.
}
```

Đây là handler tiêu thụ message đã có framing. Nó **không chặn outbound**: `ctx.writeAndFlush` vẫn là một thao tác outbound, đi về phía HEAD qua các encoder.

### “Xử lý hết” không có nghĩa nuốt mọi loại sự kiện

Nếu chỉ tiêu thụ `channelRead`, các sự kiện khác vẫn có ý nghĩa:

- `channelActive`: handler sau có thể cần nhận để bắt đầu session hoặc metric.
- `channelReadComplete`: handler sau có thể cần flush, đo duration hoặc yêu cầu đọc tiếp khi `AUTO_READ=false`.
- `channelInactive`: handler phía sau có thể cần dọn tài nguyên.
- `channelWritabilityChanged`: downstream có thể dựa vào nó để khôi phục producer.
- `userEventTriggered`: các handler phía sau có thể dùng sự kiện idle, handshake hoặc cảnh báo giao thức.
- `exceptionCaught`: có thể cần handler xử lý lỗi tập trung ở phía sau.

Khi override các callback đó, hãy quyết định **forward hay xử lý cuối một cách có chủ ý**. Dừng message không đồng nghĩa dừng các lifecycle events.

### Không forward message không thuộc trách nhiệm của handler?

Nếu một handler nhận `Object` và chỉ hỗ trợ `String`, nó không nên im lặng bỏ `ByteBuf` lạ mà chưa có chính sách. Có thể:

- Forward tới handler tương ứng (`ctx.fireChannelRead(msg)`);
- Từ chối theo protocol, release dữ liệu được tiêu thụ và đóng Channel nếu cần;
- Chuyển đổi thành kiểu message thích hợp rồi forward message mới.

Nếu dùng `SimpleChannelInboundHandler<String>`, những message **không khớp type** thường được chuyển tiếp theo logic của base class. Những message `String` mà handler chấp nhận sẽ đi vào `channelRead0`, và không tự forward trừ khi bạn thực hiện việc đó.

## 6. Biến đổi message: trường hợp nằm giữa observer và consumer

Một decoder không chỉ quan sát, nhưng cũng không đơn thuần dừng mọi message. Nó **tiêu thụ input representation** và **phát output representation**.

Ví dụ:

```text
Transport → ByteBuf("PI")
          → ByteBuf("NG\n")
          → LineBasedFrameDecoder
          → ByteBuf("PING")
          → StringDecoder
          → String("PING")
          → Business handler xử lý và dừng String inbound
```

Ở đây:

1. `LineBasedFrameDecoder` tích lũy byte đến khi đủ một dòng, rồi phát frame.
2. `StringDecoder` tạo `String` từ frame; nó không forward cùng đối tượng `ByteBuf` mà chưa giải mã.
3. Handler nghiệp vụ nhận `String` và tiêu thụ lệnh, có thể tạo response outbound.

Một transformer phải có **hợp đồng ownership đầu vào/đầu ra** rõ ràng. `ByteToMessageDecoder` tự quản lý vùng tích lũy và vòng đời nội bộ theo API của nó; nếu viết decoder tùy chỉnh, đừng release vùng mà Netty vẫn còn sử dụng hoặc forward cùng buffer rồi lại giải phóng sai.

**Không áp dụng máy móc quy tắc “handler nào cũng phải fireChannelRead(msg)”**: với decoder/transformer, việc phát **message mới** thông qua cơ chế decoder là đúng, không phải forward mọi fragment byte thô.

## 7. Bảng quyết định cho từng callback inbound

| Callback | Observer thường làm | Consumer/handler nghiệp vụ thường làm |
| --- | --- | --- |
| `channelRegistered` | Đếm/gắn trace rồi `fireChannelRegistered()` | Chỉ dừng nếu cố ý thay đổi vòng đời event |
| `channelActive` | Quan sát rồi `fireChannelActive()` | Khởi tạo session; thường forward để handler khác biết |
| `channelRead(msg)` | Quan sát read-only rồi `fireChannelRead(msg)` | Xử lý/biến đổi hoặc từ chối; **không forward message đã tiêu thụ** |
| `channelReadComplete` | Quan sát rồi `fireChannelReadComplete()` | Có thể flush/resume read; thường forward |
| `channelWritabilityChanged` | Ghi metric rồi `fireChannelWritabilityChanged()` | Điều tiết producer; forward nếu downstream còn cần |
| `userEventTriggered(evt)` | Quan sát rồi `fireUserEventTriggered(evt)` | Xử lý event biết trước, forward event còn lại theo chính sách |
| `exceptionCaught(cause)` | Ghi nhận, `fireExceptionCaught(cause)` | Xử lý tập trung: log/đóng Channel hoặc forward để nơi khác quyết định |
| `channelInactive` | Đếm connections rồi `fireChannelInactive()` | Cleanup per-Channel; forward để handler khác cleanup |

Khi override một sự kiện như `channelActive` trong `ChannelInboundHandlerAdapter`, có thể gọi `super.channelActive(ctx)` để dùng hành vi default forwarding. Tuy nhiên dùng `ctx.fireChannelActive()` rõ ràng hơn khi muốn minh họa quy tắc propagation; đừng vừa gọi super vừa gọi fire lần nữa, vì có thể phát sự kiện hai lần.

**Quan sát exception không có nghĩa “đã xử lý exception”.** Nếu observer chỉ log mà không forward, handler lỗi tập trung phía sau không còn cơ hội quyết định đóng Channel. Ngược lại, nếu đã xử lý triệt để và đóng kết nối, không nhất thiết phải forward cùng exception thêm lần nữa; cần tránh log trùng lặp.

## 8. Outbound: observer cũng phải chuyển tiếp write, flush và read đúng cách

Inbound và outbound có chiều đi ngược nhau. Khi handler gọi `ctx.writeAndFlush(response)`, Netty tìm các **outbound handlers nằm trước context đó**. Nếu gọi `ctx.channel().writeAndFlush(response)`, đường tìm kiếm bắt đầu từ **TAIL** của pipeline.

Các outbound operations bao gồm `bind`, `connect`, `disconnect`, `close`, `deregister`, `read`, `write`, `flush`. Những phương thức này không phải các inbound events chỉ vì có từ “read” hoặc “write” trong tên.

### Observer dùng ChannelDuplexHandler

Nếu cần theo dõi cả chiều inbound và outbound, có thể dùng `ChannelDuplexHandler`:

```java
import io.netty.channel.ChannelDuplexHandler;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;

public final class DuplexObserver extends ChannelDuplexHandler {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        recordInbound(msg);
        ctx.fireChannelRead(msg); // Inbound: tới handler phía sau.
    }

    @Override
    public void write(ChannelHandlerContext ctx,
                      Object msg, ChannelPromise promise) {
        recordOutbound(msg);
        ctx.write(msg, promise); // Outbound: tới handler phía trước.
    }

    @Override
    public void flush(ChannelHandlerContext ctx) {
        ctx.flush(); // Quan sát không được nuốt flush.
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx,
                                Throwable cause) {
        recordFailure(cause);
        ctx.fireExceptionCaught(cause);
    }
}
```

Các hàm `recordInbound`, `recordOutbound`, `recordFailure` là hook minh họa, cần được định nghĩa theo hệ thống metrics thực tế. Không giữ `msg` để sử dụng sau callback nếu chưa thiết kế ownership.

**Vì sao phải giữ `ChannelPromise`?** `write(ctx, msg, promise)` gắn thao tác ghi với promise Netty sẽ hoàn tất hoặc báo lỗi. Một observer chỉ theo dõi cần gọi `ctx.write(msg, promise)` với **cùng message và promise**, không tạo một promise mới tùy tiện và không bỏ message vào hư không.

**Bẫy flush:** Nếu observer override `flush` nhưng không gọi `ctx.flush()`, dữ liệu outbound có thể nằm chờ mãi trong buffer. Nếu override `read` mà không chuyển tiếp `ctx.read()`, manual-read có thể không hoạt động dù ứng dụng đã yêu cầu đọc.

### Vị trí của encoder rất quan trọng

Giả sử pipeline có thứ tự:

```text
HEAD → [OutboundWireObserver] → [StringEncoder]
     → [ReadObserver] → [CommandConsumer] → TAIL
```

Khi `CommandConsumer` gọi `ctx.writeAndFlush("PONG\n")`:

```text
CommandConsumer
    ← ReadObserver (inbound-only, bỏ qua ở outbound)
    ← StringEncoder (String thành UTF-8 ByteBuf)
    ← OutboundWireObserver (quan sát bytes)
    ← Transport
```

Nếu `StringEncoder` lại đứng **sau** `CommandConsumer`, outbound từ `ctx` có thể bỏ qua encoder. Đây là lỗi pipeline placement, không phải lỗi message propagation inbound.

## 9. Ví dụ TCP server Netty 4.x: observer và consumer đúng trách nhiệm

Bài toán: client gửi một dòng TCP UTF-8; server trả:

- `PING` → `PONG\n`;
- `ECHO hello` → `hello\n`;
- lệnh khác → `ERR unknown_command\n`.

Server gắn một observer để đếm **message sau codec**, và một handler nghiệp vụ để **tiêu thụ message**. Server không chia sẻ decoder có trạng thái giữa các kết nối.

Có thể đặt đoạn sau trong file `PipelineObserverConsumerServer.java` của dự án Java dùng Netty 4.x.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

public final class PipelineObserverConsumerServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        // Counters dùng chung, thread-safe cho nhiều Channel/EventLoop.
        AtomicInteger observed = new AtomicInteger();
        AtomicInteger handled = new AtomicInteger();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        configureChildPipeline(
                            channel.pipeline(), observed, handled);
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on TCP port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    // Mỗi child Channel có các codec stateful/handler instance riêng.
    // Hàm này còn dùng được cho EmbeddedChannel test.
    static void configureChildPipeline(ChannelPipeline pipeline,
                                       AtomicInteger observed,
                                       AtomicInteger handled) {
        pipeline
            .addLast("frame", new LineBasedFrameDecoder(8192))
            .addLast("decode",
                new StringDecoder(StandardCharsets.UTF_8))
            .addLast("encode",
                new StringEncoder(StandardCharsets.UTF_8))
            .addLast("observer", new MessageObserver(observed))
            .addLast("consumer", new CommandConsumer(handled));
    }

    static final class MessageObserver
            extends ChannelInboundHandlerAdapter {
        private final AtomicInteger seen;

        MessageObserver(AtomicInteger seen) {
            this.seen = seen;
        }

        @Override
        public void channelRead(ChannelHandlerContext ctx, Object msg) {
            // Observer không quyết định business semantics.
            if (msg instanceof String) {
                seen.incrementAndGet();
            }

            // Bắt buộc chuyển tiếp message để consumer nhận được.
            ctx.fireChannelRead(msg);
        }

        @Override
        public void channelActive(ChannelHandlerContext ctx) {
            // Nếu chỉ quan sát lifecycle, phải forward.
            ctx.fireChannelActive();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Observer không quyết định xử lý lỗi cuối.
            ctx.fireExceptionCaught(cause);
        }
    }

    static final class CommandConsumer
            extends SimpleChannelInboundHandler<String> {
        private final AtomicInteger handled;

        CommandConsumer(AtomicInteger handled) {
            this.handled = handled;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    String command) {
            handled.incrementAndGet();

            final String reply;
            if ("PING".equals(command)) {
                reply = "PONG";
            } else if (command.startsWith("ECHO ")) {
                reply = command.substring("ECHO ".length());
            } else {
                reply = "ERR unknown_command";
            }

            // Message inbound đã được tiêu thụ: KHÔNG fireChannelRead.
            // Response là outbound, phải đi qua StringEncoder.
            ctx.writeAndFlush(reply + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Terminal error handler: không forward exception thêm lần nữa.
            // Ở production: phân loại lỗi, metrics/log có kiểm soát.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### 9.1. Dòng sự kiện cho một request

Khi client gửi bytes `PING\n`:

```mermaid
flowchart TD
    T["Transport: ByteBuf PING + newline"] --> F["LineBasedFrameDecoder"]
    F --> S["StringDecoder: String PING"]
    S --> O["MessageObserver: observed++"]
    O -->|fireChannelRead| B["CommandConsumer: handled++"]
    B --> C["Tạo response PONG; không forward inbound PING"]
    C --> E["StringEncoder: PONG + newline thành ByteBuf"]
    E --> N["Transport ghi response"]
```

**Kết quả mong đợi:**

- Bộ đếm `observed` tăng 1.
- Bộ đếm `handled` tăng 1.
- Consumer chỉ nhận `"PING"` đã decode.
- Consumer không `fireChannelRead("PING")`, nhưng outbound `ctx.writeAndFlush("PONG\n")` vẫn chạy.
- Client nhận dòng `PONG` kết thúc bằng newline.

Với `ECHO hello`, phản hồi là `hello\n`. Nếu client gửi hai dòng trong một TCP write, decoder có thể phát **hai** message và observer phải forward cả hai.

### 9.2. Vì sao StringEncoder ở trước observer và consumer?

`StringEncoder` thuộc chiều outbound, được đặt trước context của consumer để `ctx.writeAndFlush(String)` đi ngược qua nó. Đường inbound qua `StringEncoder` được bỏ qua và tiếp tục tới `MessageObserver`/`CommandConsumer`.

Đặt encoder “gần business” không quan trọng bằng **đúng hướng đi**. Khi thay đổi pipeline bằng `addBefore`/`addAfter`, hãy vẽ lại đường inbound/outbound và kiểm tra từ **context nào** đang phát `write`.

### 9.3. Vì sao không dùng MessageObserver làm CommandConsumer?

Observer không nên phản hồi hoặc sửa trạng thái giao thức nếu mục đích là đo lường độc lập. Tách riêng giúp:

- Test được thông điệp vẫn đi qua observer.
- Thay logger/metrics mà không sửa logic xử lý PING.
- Giới hạn tác dụng phụ và overhead quan sát trên EventLoop.
- Kiểm soát rõ nơi tiêu thụ message và nơi kết thúc exception.

## 10. EmbeddedChannel: chứng minh observer không nuốt sự kiện

`EmbeddedChannel` có thể chạy pipeline trong bộ nhớ, tách kiểm thử logic propagation khỏi socket TCP thực. Ví dụ JUnit Jupiter dưới đây dùng lại đúng `configureChildPipeline(...)` ở server, kiểm tra hai dòng trong cùng inbound buffer.

Đặt test cùng package với class server để gọi phương thức cấu hình package-private.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.*;

class PipelineObserverConsumerServerTest {
    @Test
    void observerForwardsBothMessagesToConsumer() {
        AtomicInteger observed = new AtomicInteger();
        AtomicInteger handled = new AtomicInteger();

        EmbeddedChannel ch = new EmbeddedChannel();
        PipelineObserverConsumerServer.configureChildPipeline(
            ch.pipeline(), observed, handled);

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "PING\nECHO hello\n", StandardCharsets.UTF_8));

            // Không còn String inbound ở cuối pipeline: consumer đã xử lý.
            assertNull(ch.readInbound());
            assertEquals(2, observed.get());
            assertEquals(2, handled.get());

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("PONG\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("hello\n",
                    second.toString(StandardCharsets.UTF_8));
            } finally {
                if (first != null) {
                    first.release();
                }
                if (second != null) {
                    second.release();
                }
            }

            assertNull(ch.readOutbound());
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Điểm mà test chứng minh:

1. `LineBasedFrameDecoder` tách hai frame, `StringDecoder` tạo hai chuỗi.
2. Observer được gọi hai lần nhưng **không làm mất message**.
3. Consumer nhận hai message, tạo hai response outbound.
4. Consumer dừng inbound propagation sau khi xử lý, nên không có `String` thừa ở inbound queue của `EmbeddedChannel`.
5. Test release những `ByteBuf` do `readOutbound` chuyển quyền sở hữu cho test.

Nếu vô tình xóa `ctx.fireChannelRead(msg)` khỏi `MessageObserver`, kết quả dự kiến là `observed == 2` nhưng `handled == 0`, và không có response outbound. Đây là ví dụ cụ thể về lỗi “log có dữ liệu nhưng business không chạy”.

### 10.1. Kiểm tra observer giữ nguyên ByteBuf

Một test khác dùng `ChannelInboundHandlerAdapter` để xác minh **cùng buffer** đi qua handler mà không bị thay đổi readerIndex.

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class ReadOnlyByteBufObserverTest {
    @Test
    void passThroughDoesNotConsumeOrReleaseBuffer() {
        ChannelInboundHandlerAdapter observer =
            new ChannelInboundHandlerAdapter() {
                @Override
                public void channelRead(ChannelHandlerContext ctx,
                                        Object msg) {
                    ByteBuf b = (ByteBuf) msg;
                    assertEquals(65, b.getUnsignedByte(b.readerIndex()));
                    // getUnsignedByte không thay đổi readerIndex.
                    ctx.fireChannelRead(msg);
                }
            };

        EmbeddedChannel ch = new EmbeddedChannel(observer);
        ByteBuf input = Unpooled.copiedBuffer(
            "ABC", StandardCharsets.UTF_8);

        try {
            ch.writeInbound(input);
            ByteBuf passed = ch.readInbound();

            try {
                assertNotNull(passed);
                assertSame(input, passed);
                assertEquals(0, passed.readerIndex());
                assertEquals(1, passed.refCnt());
                assertEquals("ABC",
                    passed.toString(StandardCharsets.UTF_8));
            } finally {
                if (passed != null) {
                    passed.release();
                }
            }
        } finally {
            ch.finishAndReleaseAll();
        }
    }
}
```

Test này xác minh **không chạm readerIndex** và **không giải phóng buffer trước khi chuyển tiếp**. Nếu test cần xử lý nhánh lỗi trước khi nhận lại `input`, phải bảo đảm buffer chưa được bàn giao hoặc đang nằm trong queue được release đúng một lần; không gọi `input.release()` vô điều kiện sau khi đã chuyển ownership cho pipeline.

### 10.2. Một test riêng cho terminal consumer

Ví dụ một handler chỉ làm sink, không tạo response:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.util.ReferenceCountUtil;

final class DiscardingConsumer extends ChannelInboundHandlerAdapter {
    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        try {
            // Mặc định chủ ý bỏ message, ví dụ protocol đã từ chối.
        } finally {
            ReferenceCountUtil.release(msg);
        }
        // Không fireChannelRead: sự kiện đã được tiêu thụ.
    }
}
```

Đoạn này minh họa việc **discard có chủ ý** và release tài nguyên, không phải khuyến nghị âm thầm bỏ request trong hệ thống thật. Với giao thức sản phẩm, cần xác định có trả lỗi, ghi metric hay đóng kết nối không. Nếu `msg` là `String`, `ReferenceCountUtil.release(msg)` không gây tác động đến reference count vì String không phải `ReferenceCounted`.

### Giới hạn của EmbeddedChannel

`EmbeddedChannel` không kiểm chứng thật việc TCP chia/gộp các packet, event từ `Selector`/epoll/kqueue, kernel send/receive buffers hoặc TLS handshake qua mạng. Nó cũng không chứng minh observer không làm chậm EventLoop ở tải production. Cần integration test với client/server TCP thật và phép đo hiệu năng.

## 11. Propagation của lifecycle, readComplete và exception

Một pipeline là chuỗi các handler, vì vậy chỉ chăm chăm `channelRead` là chưa đủ.

### 11.1. `channelActive`

Observer:

```java
@Override
public void channelActive(ChannelHandlerContext ctx) {
    activeConnections.incrementAndGet();
    ctx.fireChannelActive();
}
```

Nếu quên `fireChannelActive()`, các handler phía sau có thể không biết Channel đã active để thiết lập session hoặc kích hoạt `read()` khi `AUTO_READ=false`. `activeConnections` là counter thread-safe do ứng dụng định nghĩa; nên giảm tương ứng ở `channelInactive` khi có vòng đời phù hợp.

### 11.2. `channelReadComplete`

Một đợt đọc của transport có thể phát nhiều `channelRead` và sau đó một `channelReadComplete`. Handler downstream có thể dùng readComplete để flush các response đã `write` hoặc yêu cầu `ctx.read()` nếu dùng manual-read.

```java
@Override
public void channelReadComplete(ChannelHandlerContext ctx) {
    recordBatchEnd();
    ctx.fireChannelReadComplete();
}
```

`recordBatchEnd` là hook minh họa. Nếu chỉ quan sát, forward callback này. Việc một terminal consumer chặn **message** không bắt buộc chặn **readComplete**.

### 11.3. `exceptionCaught`

Một observer có thể ghi metrics rồi forward exception:

```java
@Override
public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
    failureCounter.increment();
    ctx.fireExceptionCaught(cause);
}
```

Một handler lỗi cuối có thể quyết định **đóng Channel**, **phản hồi lỗi giao thức** hoặc **dọn session**. Khi đã xử lý exception triệt để, nó có thể không forward. Không tự log nhiều lần trong toàn pipeline làm trùng cảnh báo.

### 11.4. `userEventTriggered` và các sự kiện đặc biệt

Các handler Netty có thể phát user event như idle timeouts hoặc TLS handshake completion; observer nên forward trừ khi đã xử lý có chủ ý. Một handler xử lý `SslHandshakeCompletionEvent` có thể kiểm tra thành công/thất bại rồi tiếp tục hoặc đóng child Channel theo chính sách; không mặc nhiên nuốt mọi user event khác.

```java
@Override
public void userEventTriggered(ChannelHandlerContext ctx, Object event) {
    if (event instanceof IdleStateEvent) {
        recordIdle((IdleStateEvent) event);
    }
    ctx.fireUserEventTriggered(event);
}
```

Import `io.netty.handler.timeout.IdleStateEvent` và định nghĩa `recordIdle(...)` trong ứng dụng thực. Quan sát không biến một event thành timeout policy nếu chưa có quyết định nghiệp vụ.

## 12. Pipeline và quyền sở hữu ByteBuf

Phần khó nhất khi phân biệt consumer/observer thường nằm ở **reference counting**. `ByteBuf` của Netty thường triển khai `ReferenceCounted`.

### Quy tắc ownership

| Hành động | Ownership đúng |
| --- | --- |
| Observer xem metadata rồi `fireChannelRead(msg)` | **Không release**; chuyển tiếp cùng message |
| Consumer xử lý xong `ByteBuf` và không forward | Release khi không còn dùng; hoặc dùng handler auto-release |
| Handler tạo buffer mới rồi forward | Xác định rõ có release input và ai sở hữu output |
| Handler giữ buffer qua callback bất đồng bộ | `retain()`/`retainedDuplicate()` hoặc copy, release cuối đường dùng |
| Handler gọi `ctx.writeAndFlush(ByteBuf)` | Ownership outbound chuyển theo hợp đồng Netty; không release thêm sau khi bàn giao thành công |
| Handler phải bỏ message ở nhánh lỗi | `ReferenceCountUtil.release(msg)` nếu còn sở hữu |
| Handler đã forward mà sau đó gọi `release` | Có thể gây **use-after-release** ở handler phía sau |

### Ví dụ sai và đúng

**Sai — observer tự release sau khi forward:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    ctx.fireChannelRead(msg);
    ReferenceCountUtil.release(msg); // SAI: ownership đã chuyển.
}
```

**Đúng — observer chuyển tiếp:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    recordMetadata(msg);
    ctx.fireChannelRead(msg);
}
```

**Đúng — consumer nhận ByteBuf và không forward:**

```java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    try {
        if (msg instanceof ByteBuf) {
            ByteBuf buf = (ByteBuf) msg;
            consumeSynchronously(buf);
        }
    } finally {
        ReferenceCountUtil.release(msg);
    }
}
```

`consumeSynchronously`/`recordMetadata` do ứng dụng định nghĩa. Nếu consumer không xử lý các message khác kiểu, cần quyết định **forward** hoặc báo lỗi thay vì âm thầm bỏ chúng.

### Async observer khó hơn observer đồng bộ

Một observer không nên chuyển `ByteBuf` sang một worker khác để đọc sau callback mà không giữ ownership:

```java
// Dữ liệu phải độc lập trước khi giao cho worker.
ByteBuf bytes = (ByteBuf) msg;
byte[] snapshot = new byte[Math.min(bytes.readableBytes(), 64)];
bytes.getBytes(bytes.readerIndex(), snapshot);

auditExecutor.execute(() -> audit(snapshot));
ctx.fireChannelRead(msg);
```

Đây là snippet, chưa xử lý `RejectedExecutionException`. Một observer production cần **bounded audit queue**, giới hạn dữ liệu thu thập, xử lý lỗi submit và tránh ghi log chứa bí mật; không để audit làm backlog request vô hạn.

Nếu cần zero-copy, có thể retain buffer theo cách đúng nhưng phải release kể cả khi enqueue bị từ chối hoặc Channel đóng. Quan sát không nên tự ý kéo dài vòng đời của mọi buffer vô thời hạn.

## 13. Khi nào được chủ ý chặn sự kiện?

Không forward **có thể là quyết định đúng**, không phải lúc nào cũng là bug.

Ví dụ:

1. **Business terminal handler:** Đã xử lý request và không còn handler inbound nào cần message đó.
2. **Access control / protocol validation:** Request bị từ chối; handler release message, gửi lỗi hoặc đóng Channel theo chính sách.
3. **Protocol decoder:** Tiêu thụ dữ liệu thô, chỉ phát message hợp lệ đã decode.
4. **Rate limiter:** Có thể tạm giữ message trong **queue có giới hạn**, chuyển quyền sở hữu sang bộ điều tiết rồi forward vào thời điểm phù hợp.
5. **Application sink:** Một endpoint chỉ nhận telemetry/fire-and-forget có thể lưu message rồi không forward.

Với các trường hợp này cần ghi rõ:

- **Sự kiện nào** bị chặn: `channelRead`, `userEventTriggered`, `write` hay một event cụ thể?
- **Dữ liệu được xử lý ra sao**: consume, reject, queue, transform, release?
- **Có phải trả phản hồi/lỗi** theo giao thức không?
- **Ai sở hữu reference count sau khi dừng propagation?**
- **Có ảnh hưởng đến các event khác** như `channelReadComplete`, `channelWritabilityChanged`, `channelInactive` không?

Nếu không trả lời được, hãy nghi ngờ việc bỏ `fireChannelRead` chỉ là lỗi do quên.

## 14. Quan sát có thể làm chậm hệ thống dù vẫn forward

Một observer không nhất thiết “miễn phí”. Nếu nó serialize toàn bộ payload, regex phức tạp, cấp phát String lớn hoặc ghi log đồng bộ, nó vẫn chạy trên đường nóng của EventLoop và ảnh hưởng các Channel dùng chung EventLoop.

Nên:

- Thu thập metric/counter đơn giản và hạn chế cấp phát trên đường nóng.
- Lấy mẫu (sampling) payload thay vì log toàn bộ bytes; không ghi dữ liệu nhạy cảm.
- Dùng queue telemetry có giới hạn nếu cần xử lý ngoài EventLoop; có chiến lược drop metric/audit hợp lệ khi queue đầy, tùy yêu cầu nghiệp vụ và tuân thủ.
- Không giữ `ByteBuf` gốc trong callback async nếu chưa copy/retain.
- Không gọi `Thread.sleep()`, JDBC blocking hoặc `Future.get()` trong observer.
- Đo thêm p95/p99 latency, CPU và lượng allocation trước/sau khi bật observer.

`LoggingHandler` của Netty có thể giúp debug pipeline, nhưng cần cấu hình mức log và giới hạn phạm vi sử dụng trong môi trường tải cao. **Log hiển thị dữ liệu không chứng minh message đã tới consumer**; phải kiểm tra đúng propagation và counters.

## 15. TCP/UDP, TLS và backpressure trong propagation

### TCP và decoder

TCP là byte stream, không giữ ranh giới message. Observer trước decoder sẽ thấy mảnh byte, còn observer sau decoder sẽ thấy frame/message đã được tách. Không suy rằng một `channelRead` đại diện một request TCP; dùng framing decoder phù hợp trước business.

### TLS

Với `SslHandler` ở đầu child pipeline:

```text
TCP encrypted bytes
    → SslHandler (giải mã)
    → Frame decoder
    → Message decoder
    → Observer plaintext / business consumer
```

Một observer **trước** `SslHandler` có thể nhìn encrypted bytes; observer **sau** `SslHandler` có thể tiếp cận dữ liệu đã giải mã. Điều này ảnh hưởng cả ý nghĩa metric lẫn bảo mật. **Không log plaintext chứa token/mật khẩu** chỉ vì handler có quyền quan sát.

`SslHandler` biến đổi dữ liệu, không chỉ theo dõi. Không để observer nuốt user events liên quan TLS handshake nếu các handler sau cần biết handshake đã hoàn tất.

### UDP

Với `DatagramChannel` và `DatagramPacket`, inbound event chứa một datagram có ranh giới và địa chỉ nguồn/đích. Observer có thể đo kích thước/sender rồi forward cùng `DatagramPacket`. Consumer xử lý một datagram phải release payload/reference count đúng quy tắc. Không áp dụng nhầm framing TCP hay ACK TCP cho UDP.

### Backpressure

`channelWritabilityChanged` là một inbound callback báo trạng thái khả năng ghi của Channel. Nếu observer ghi metric nhưng **không forward**, một producer handler phía sau có thể không nhận tín hiệu `isWritable()` chuyển về true và ngừng phát mãi. Nếu đã có handler điều tiết ở phía trước và cố ý tiêu thụ event này, cần thiết kế rõ ràng.

Tương tự, trong chế độ `AUTO_READ=false`, nếu observer quên forward `channelActive` hoặc `channelReadComplete` tới handler phía sau đang quản lý `ctx.read()`, việc đọc theo yêu cầu có thể đứng yên.

## 16. Quy trình debug khi message biến mất giữa pipeline

Khi server có log inbound nhưng handler cuối không phản hồi, làm theo trình tự:

1. **Xác định đúng Channel:** parent listening Channel hay child SocketChannel? Message TCP ứng dụng đi trong child pipeline.
2. **Vẽ thứ tự handler** bằng cấu hình `addLast`, `addBefore`, `addAfter`; xác định inbound hướng HEAD→TAIL.
3. **Kiểm tra framing:** Có đủ newline/length-prefix chưa? Decoder có phát message chưa?
4. **Chèn observer nhẹ ở hai vị trí**: trước và sau handler bị nghi ngờ; đếm message, không sửa readerIndex.
5. **Kiểm tra mọi override `channelRead`:** Nếu chỉ quan sát, có gọi `ctx.fireChannelRead(msg)` đúng không?
6. **Kiểm tra kiểu message:** `SimpleChannelInboundHandler<String>` có nhận đúng `String` sau decoder không?
7. **Kiểm tra ownership:** Có release sau khi forward? Có một handler tự động release message mà vẫn chuyển tiếp nó không?
8. **Kiểm tra lỗi/lifecycle:** Exception hoặc user event bị nuốt? Channel bị đóng? `AUTO_READ` có bị tắt mà không resume?
9. **Kiểm tra outbound:** Consumer có gọi `ctx.writeAndFlush` không? Encoder có ở trước context đó không? Flush có bị nuốt?
10. **Kiểm thử với `EmbeddedChannel`:** Xác nhận observer và consumer counts, các message inbound còn trong queue và response outbound.

### Bảng triệu chứng

| Triệu chứng | Nguyên nhân khả dĩ | Hướng xử lý |
| --- | --- | --- |
| Observer log thấy PING, consumer không chạy | Thiếu `fireChannelRead` | Forward nếu observer thuần |
| Decoder phát String nhưng handler chờ ByteBuf | Sai kiểu/handler order | Sắp pipeline và type đúng |
| Consumer chạy nhưng client không có bytes | Encoder sau context, thiếu flush, write lỗi | Kiểm tra outbound direction/promise |
| `IllegalReferenceCountException` | Forward rồi release hoặc auto-release sai | Audit ownership |
| Direct memory tăng | Consumer không release hoặc observer giữ buffer async | Release/copy/retain và giới hạn queue |
| Lỗi decoder bị mất không log/close | Observer nuốt `exceptionCaught` | Forward tới error handler |
| Manual read ngừng sau một đợt | Observer nuốt readComplete hoặc active | Forward lifecycle event |
| Producer không resume khi writable | Nuốt `channelWritabilityChanged` | Forward event hoặc điều tiết tập trung |
| Chậm khi bật logging | Observer block EventLoop/allocate nhiều | Sampling, bounded async audit, profiler |
| Hai client lẫn trạng thái | Chia sẻ handler mutable không thread-safe | Per-Channel state hoặc synchronized design |

## 17. Lỗi thường gặp và cách phòng tránh

1. **“Handler nào cũng phải gọi `fireChannelRead`.”** Sai: consumer đã xử lý xong có thể dừng; transformer phát output tương ứng.
2. **“Observer chỉ log, không fire cũng được.”** Sai: handler phía sau không được gọi cho message đó.
3. **“`ctx.fireChannelRead(msg)` và `ctx.pipeline().fireChannelRead(msg)` giống nhau.”** Sai: một tiếp tục sau context, một khởi phát từ HEAD.
4. **“Nếu đã nuốt `channelRead` thì mọi event khác tự ngừng.”** Sai: lifecycle, completion, exception có propagation độc lập.
5. **“`SimpleChannelInboundHandler<ByteBuf>` forward xong sẽ không release.”** Sai trong cấu hình auto-release mặc định.
6. **“Forward rồi gọi `ReferenceCountUtil.release(msg)` cho chắc.”** Sai: có thể làm handler sau dùng message đã release.
7. **“Observer dùng `readByte()` không thay đổi dữ liệu.”** Sai: `readerIndex` thay đổi, decoder sau có thể mất byte.
8. **“Có StringEncoder trong pipeline là đủ.”** Sai: phải nằm trên đường outbound bắt đầu tại context phát write.
9. **“Nuốt `flush` không sao vì write đã chạy.”** Sai: byte có thể vẫn đang chờ flush.
10. **“Nuốt `exceptionCaught` chỉ là mất log.”** Có thể làm thiếu cleanup hoặc chính sách đóng kết nối.
11. **“Observer không tiêu thụ CPU.”** Sai: tracing/logging/copy payload vẫn ảnh hưởng EventLoop và bộ nhớ.
12. **“Một read TCP là một lệnh.”** Sai: cần framing, một lần đọc có thể gồm nhiều hoặc một phần frame.
13. **“EmbeddedChannel pass là đủ để bảo đảm socket thật đúng.”** Sai: vẫn cần integration test I/O, TLS và backpressure.
14. **“Đánh dấu handler nào cũng `@Sharable` để tiết kiệm object.”** Sai: stateful handler không được chia sẻ nếu không thread-safe hoặc không thỏa hợp đồng của nó.

## 18. Bài tập thực hành

### Bài A — Đọc pipeline và dự đoán luồng sự kiện

Cho pipeline:

```text
HEAD → RawObserver → LineBasedFrameDecoder
     → StringDecoder → MessageObserver → CommandConsumer → TAIL
```

Client gửi `"PING\nECHO hi\n"` trong một TCP write. Hãy trả lời:

1. RawObserver nhìn thấy `ByteBuf` hay `String`?
2. MessageObserver nhận bao nhiêu message khi decoder tách đủ hai frame?
3. CommandConsumer có cần `fireChannelRead` sau xử lý không?
4. Nếu MessageObserver bỏ `fireChannelRead` thì counter ở mỗi handler thay đổi thế nào?
5. Nếu RawObserver dùng `readByte()` để log rồi forward, decoder có thể hỏng vì sao?

### Bài B — Thiết kế observer theo thông điệp typed

Thay `String` bằng `Request` object do decoder tạo. Viết observer ghi metric theo loại request nhưng không giữ mutable `Request` ngoài callback, sau đó forward đúng message. Viết test để đảm bảo handler nghiệp vụ nhận nguyên đối tượng cần thiết và số lần xử lý không bị nhân đôi.

### Bài C — Terminal consumer và memory ownership

Dùng `EmbeddedChannel` chứa một terminal handler nhận `ByteBuf`. Hãy thử:

- Consumer xử lý rồi release, không forward.
- Observer trước consumer forward nguyên `ByteBuf`.
- Một lỗi giả lập: observer release sau forward. Quan sát vì sao ownership bị phá vỡ.
- Đường lỗi khi consumer ném exception: dùng `try/finally` hoặc cơ chế auto-release thích hợp để không leak.

Chỉ chạy thử lỗi release trong môi trường kiểm thử; sửa lại code đúng trước khi triển khai.

### Bài D — Quan sát lỗi và sự kiện vòng đời

Thêm một `LifecycleObserver` ghi metrics cho `channelActive`, `channelInactive`, `channelWritabilityChanged`, `exceptionCaught`. Đặt handler sau có đếm callback nhận được. Xóa từng lời gọi `ctx.fire...` trong môi trường test và xem ảnh hưởng; phục hồi propagation đúng.

### Bài E — Tracing inbound và outbound có TLS

Thiết kế pipeline `SslHandler → frame decoder → message decoder → observer → business`. Thêm một observer raw bytes trước `SslHandler` và một observer plaintext sau decoder. Nêu dữ liệu nào được phép đưa vào log trong môi trường production, cách sampling và vì sao cần tránh ghi token/secret.

### Câu hỏi ôn tập

1. Observer và consumer khác nhau ở đâu nếu cả hai đều override `channelRead`?
2. `ChannelInboundHandlerAdapter` mặc định chuyển tiếp event thế nào? Khi override `channelRead`, cần làm gì nếu muốn tiếp tục?
3. `ctx.fireChannelRead(msg)` có gọi lại chính context hiện tại không?
4. Vì sao `SimpleChannelInboundHandler<ByteBuf>` có thể nguy hiểm khi dùng như observer?
5. Có phải consumer không forward message thì `channelReadComplete` cũng dừng?
6. Nếu observer gặp exception, khi nào nên `fireExceptionCaught` và khi nào nên xử lý cuối?
7. Khi nào decoder được quyền tiêu thụ input mà không forward nguyên input?
8. Trong outbound, `ctx.write(msg,promise)` khác `ctx.fireChannelRead(msg)` về hướng nào?
9. Vì sao `flush` trong `ChannelDuplexHandler` phải được chuyển tiếp nếu chỉ quan sát?
10. Làm sao biết observer đang đếm byte stream fragments hay application messages?
11. Cần điều kiện gì để dùng `@Sharable` trên observer có counter dùng chung?
12. Kiểm thử nào chứng minh MessageObserver không nuốt hai request trong cùng inbound buffer?
13. Vì sao một observer có thể làm tăng p99 latency dù nó luôn forward?
14. Netty `ByteBuf` sau khi forward thuộc quyền release của ai?

## 19. Ghi nhớ

**Handler chỉ quan sát** phải giữ nguyên dữ liệu/sự kiện và **chuyển tiếp** đến handler phù hợp tiếp theo, thường bằng `ctx.fireChannelRead(msg)` với inbound hoặc `ctx.write(msg, promise)` với outbound. **Handler xử lý hết một sự kiện** có thể chủ động **không chuyển tiếp** message đã tiêu thụ, nhưng phải tuân thủ hợp đồng giao thức, lifecycle và **giải phóng tài nguyên** do mình sở hữu. **Handler biến đổi** tiêu thụ biểu diễn đầu vào để phát biểu diễn đầu ra; không nên forward nguyên byte thô nếu đã decode thành message khác. Phân biệt đúng ba vai trò, cùng việc kiểm soát thứ tự pipeline, hướng event, `ByteBuf` reference counting và giới hạn quan sát trên EventLoop, giúp hệ thống Netty hoạt động đúng, dễ debug và an toàn khi mở rộng.

