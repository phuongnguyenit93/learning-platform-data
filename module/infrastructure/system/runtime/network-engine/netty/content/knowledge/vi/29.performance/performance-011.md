# Độ trễ đuôi, bên nhận chậm và hàng đợi tích tụ

> **Chương:** Hiệu năng  
> **Phạm vi:** Netty trong hệ thống client/server bất đồng bộ, đặc biệt là luồng gửi dữ liệu qua TCP, `Channel`, `EventLoop`, `ByteBuf`, cơ chế backpressure và khả năng vận hành ổn định khi có kết nối đọc chậm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt độ trễ trung bình với độ trễ đuôi (*tail latency*) và giải thích vì sao p99 có thể tăng mạnh khi throughput nhìn chung vẫn tốt.
2. Mô tả chuỗi tích tụ dữ liệu khi một bên nhận chậm: nguồn sinh dữ liệu, hàng đợi ứng dụng, `ChannelOutboundBuffer`, bộ đệm socket của hệ điều hành và bộ đệm phía nhận.
3. Sử dụng `Channel.isWritable()`, `WriteBufferWaterMark` và tín hiệu `channelWritabilityChanged` để truyền backpressure tới nguồn phát.
4. Chọn chính sách giới hạn bộ nhớ, trì hoãn, từ chối hoặc bỏ dữ liệu phù hợp với yêu cầu nghiệp vụ; xử lý ownership của `ByteBuf` đúng cách.
5. Thiết kế phép đo và thử nghiệm để chứng minh hệ thống vẫn bảo đảm độ trễ và bộ nhớ khi có client đọc chậm hoặc lưu lượng tăng đột biến.

## 2. Bài toán thực tế: một client chậm ảnh hưởng cả hệ thống

Giả sử một máy chủ Netty phát cập nhật trạng thái thiết bị đến hàng nghìn client TCP. Phần lớn client đọc dữ liệu ngay, nhưng một client chạy trên mạng yếu hoặc bị treo tiến trình xử lý. Máy chủ vẫn nhận cập nhật mới rồi liên tục gọi `writeAndFlush` đến client đó.

Lúc đầu, lời gọi ghi trả về nhanh vì Netty chưa cần chờ client xử lý. Sau đó, dữ liệu tích tụ; server tiêu tốn bộ nhớ để giữ các thông điệp chưa đẩy hết ra socket. Khi số client chậm tăng lên, hệ thống có thể xuất hiện:

- p50 tương đối ổn định nhưng p99/p99.9 tăng vọt;
- lượng dữ liệu chờ gửi, heap/direct memory và thời gian GC tăng;
- `EventLoop` bận xử lý rất nhiều thao tác ghi và callback, làm các kết nối khỏe mạnh cũng bị ảnh hưởng;
- độ trễ thông điệp ở client chậm tiếp tục tăng, dù server vẫn báo nhiều lệnh ghi thành công.

Đây là bài toán **không tương xứng giữa tốc độ sinh dữ liệu và tốc độ tiêu thụ**. Tính bất đồng bộ của Netty giúp thread không phải đứng chờ socket, nhưng không tự tạo ra bộ nhớ vô hạn hay bảo đảm nguồn phát sẽ tự giảm tốc.

## 3. Độ trễ đuôi là gì?

**Latency** cần được định nghĩa bằng điểm bắt đầu và kết thúc cụ thể, chẳng hạn: từ lúc server nhận đủ request đến lúc ghi xong response vào transport; hoặc từ lúc client gửi request đến lúc nhận đầy đủ response. Hai cách đo này trả lời hai câu hỏi khác nhau.

Khi thu thập nhiều phép đo trong cùng một khoảng thời gian:

| Chỉ số | Cách hiểu | Điều dễ bỏ sót |
| --- | --- | --- |
| Trung bình | Tổng độ trễ chia số quan sát | Một số request rất chậm có thể bị số lượng request nhanh che khuất. |
| p50 | Khoảng 50% quan sát có độ trễ không vượt giá trị này | Phản ánh trải nghiệm điển hình, không mô tả ca xấu. |
| p95 | Khoảng 95% quan sát không vượt giá trị này | Cho thấy một phần tải chậm nhưng chưa chắc thấy được vấn đề hiếm. |
| p99 | Khoảng 99% quan sát không vượt giá trị này | Một phần trăm giao dịch chậm nhất có thể quyết định SLO. |
| p99.9 | Khoảng 99,9% quan sát không vượt giá trị này | Đặc biệt nhạy với nghẽn ngắn, jitter và hàng đợi dài; đòi hỏi đủ số mẫu. |

Ví dụ **minh họa**: trong 10.000 request, 9.900 request hoàn thành trong khoảng 10 ms, còn 100 request mất 900 ms. Trung bình xấp xỉ 18,9 ms, nghe có vẻ tốt, trong khi một nhóm người dùng vẫn gặp độ trễ gần một giây. Với dữ liệu có nhiều giá trị trùng nhau, giá trị p99 phụ thuộc quy ước tính percentile của công cụ; vì vậy cần thống nhất phương pháp và xem cả phân bố, thay vì đọc riêng một con số.

Với một thao tác cần gọi nhiều dịch vụ tuần tự, thời gian chậm ở từng chặng có thể cộng dồn. Với thao tác fan-out song song, tổng thời gian thường bị chi phối bởi nhánh chậm nhất. Do đó, p99 ở hệ thống đầu cuối có thể nghiêm trọng hơn con số p99 của từng thành phần.

### 3.1. Độ trễ xử lý và độ trễ chờ

Mô hình đơn giản:

```text
T_total = T_queue_in + T_compute + T_queue_out + T_transport + T_client
          |<----- server ------>|<------ mạng và bên nhận ------>|
```

- `T_queue_in`: thời gian request chờ được xử lý, gồm cả việc chờ `EventLoop` được chạy.
- `T_compute`: thời gian giải mã, xác thực, thực thi logic, mã hóa kết quả.
- `T_queue_out`: thời gian kết quả nằm trong hàng đợi ứng dụng hoặc hàng đợi ghi của Netty.
- `T_transport`: thời gian truyền dữ liệu và các lần chờ do giới hạn của TCP, hệ điều hành, hoặc mạng.
- `T_client`: thời gian client đọc và xử lý, chỉ thuộc phép đo end-to-end nếu điểm kết thúc nằm tại client.

Không thể kết luận `T_transport` hay `T_client` chỉ từ thời gian hoàn thành một `ChannelFuture` ghi. `ChannelFuture` phản ánh kết quả thao tác ghi ở phía Netty/transport; **không phải** xác nhận rằng ứng dụng ở đầu kia đã nhận hoặc xử lý xong thông điệp.

### 3.2. Vì sao hàng đợi làm p99 tăng bất ngờ?

Khi tốc độ đến gần khả năng xử lý, một biến động nhỏ về CPU, thời gian GC, kích thước message hoặc tốc độ mạng có thể khiến nhiều công việc phải chờ. Dù CPU trung bình chưa đạt 100%, một `EventLoop`, một connection hoặc một hàng đợi riêng vẫn có thể bão hòa.

Định luật Little mô tả một hệ thống **ổn định** bằng `L = λ × W`, với `L` là số phần tử trung bình trong hệ thống, `λ` là tốc độ hoàn thành/đến trung bình và `W` là thời gian lưu lại trung bình. Khi tốc độ đến **lớn hơn** tốc độ phục vụ trong thời gian dài, hệ thống chưa ổn định; lúc đó hữu ích hơn là tính trực tiếp tốc độ tăng của backlog.

Giả sử nguồn gửi 2.000 bản tin/giây, client chỉ tiêu thụ 1.700 bản tin/giây, mỗi bản tin trung bình 4 KiB. Nếu không hạn chế nguồn hoặc bỏ bản tin, sau 5 phút:

```text
Tốc độ tăng backlog = 2.000 - 1.700 = 300 bản tin/giây
Backlog sau 300 giây = 300 × 300 = 90.000 bản tin
Dung lượng payload    = 90.000 × 4 KiB ≈ 352 MiB
```

352 MiB mới là **payload minh họa của một luồng**, chưa tính overhead đối tượng, cấu trúc hàng đợi, allocator, TLS và nhiều kết nối khác. Với các bản tin đã xếp hàng trước đó, riêng 90.000 bản tin cần khoảng 53 giây để phát ở tốc độ 1.700 bản tin/giây nếu không có dữ liệu mới đến. Đây không phải phép tính p99 trực tiếp, mà là tín hiệu rõ ràng rằng độ trễ chờ đang trở nên không chấp nhận được.

## 4. Backlog hình thành ở những đâu?

```mermaid
flowchart LR
    A[Producer / nguồn dữ liệu] --> B[Hàng đợi ứng dụng]
    B --> C[Netty outbound buffer]
    C --> D[Socket send buffer của OS]
    D --> E[Mạng / TCP flow control]
    E --> F[Socket receive buffer]
    F --> G[Client xử lý dữ liệu]
    G -. Đọc chậm .-> F
    F -. Giảm tốc lan ngược .-> E
    E -. Socket ghi khó hơn .-> D
    D -. Dữ liệu chờ .-> C
    C -. Cần backpressure .-> A
```

### 4.1. Hàng đợi ứng dụng

Một `ArrayDeque`, queue cho worker, queue cho mỗi client, luồng Reactive Streams hoặc danh sách kết quả đang đợi `write` có thể tăng **trước khi** Netty nhận dữ liệu. Giới hạn `WriteBufferWaterMark` không nhìn thấy trực tiếp tất cả các queue này. Mỗi tầng phải có giới hạn kích thước, byte budget hoặc cơ chế demand riêng.

### 4.2. `ChannelOutboundBuffer` của Netty

`write(msg)` đưa dữ liệu vào luồng ghi outbound; `flush()` yêu cầu đẩy các ghi đang giữ về phía transport. `writeAndFlush(msg)` kết hợp cả hai bước. Khi socket không theo kịp, dữ liệu chờ trong đường ghi có thể tăng. `Channel.isWritable()` cung cấp tín hiệu tổng hợp để nhà sản xuất biết kênh còn phù hợp để tiếp tục phát hay không.

Netty cung cấp `WriteBufferWaterMark` với hai ngưỡng **low** và **high**. Khi số byte outbound pending vượt ngưỡng high, kênh có thể chuyển sang `isWritable() == false`; khi giảm xuống dưới low, kênh có thể writable trở lại. Hai ngưỡng giúp tránh việc pause/resume liên tục khi kích thước hàng đợi dao động quanh một điểm.

**Cần phân biệt:** watermarks là tín hiệu backpressure, **không phải hạn mức bộ nhớ cứng**. Nếu ứng dụng tiếp tục ghi bất kể `isWritable()`, queue vẫn có thể phình to. Ngưỡng tính theo byte pending mà Netty quản lý, không đại diện cho toàn bộ byte đang nằm trong kernel, mạng, TLS hoặc bộ nhớ ứng dụng.

### 4.3. Buffer hệ điều hành, TCP và bên nhận

Khi client không đọc đủ nhanh, receive buffer có thể đầy, làm cửa sổ nhận TCP thu hẹp. Hệ thống gửi về sau bị giới hạn khả năng đẩy thêm byte; send buffer và Netty outbound buffer có thể tích tụ. Không phải mọi nguyên nhân đọc chậm đều do mạng: client có thể nghẽn thread, GC, giải mã chậm hoặc cố ý đọc ít.

Với UDP, không có backpressure TCP tương đương: datagram có thể bị drop tại các buffer hoặc ở mạng. Với HTTP/2, cần xét thêm flow control theo connection/stream và hàng đợi ở tầng giao thức; `Channel.isWritable()` cấp TCP không thay thế toàn bộ tín hiệu flow control của stream.

## 5. Ba nguyên tắc khi thiết kế chống tích tụ

**Nguyên tắc 1 — Dừng tại nguồn.** Khi downstream không theo kịp, truyền tín hiệu pause tới nơi tạo dữ liệu hoặc nơi đọc từ upstream. Tắt `AUTO_READ` ở một `Channel` nguồn có thể tạm ngưng nhận các sự kiện đọc tiếp theo của channel đó. Với TCP, áp lực sẽ dần lan ngược theo receive window; dữ liệu đã được đọc hoặc đang nằm trong pipeline vẫn cần xử lý.

**Nguyên tắc 2 — Giới hạn từng hàng đợi.** Có quota theo byte, số message, hoặc thời gian tối đa chờ. Phải có chính sách rõ khi chạm quota: chờ có giới hạn, từ chối, đóng kết nối, hoặc bỏ dữ liệu hợp lệ theo nghiệp vụ. Không dùng queue vô hạn để giữ mọi thông điệp khi bên nhận chậm mãi.

**Nguyên tắc 3 — Bảo vệ các kết nối khỏe mạnh.** Giới hạn tài nguyên theo connection/tenant, tránh để một client chậm chiếm hết direct memory hoặc hàng đợi `EventLoop`. Việc chia nhiều `EventLoop` hay thêm thread không giải quyết được backlog nếu tốc độ vào vẫn cao hơn tốc độ ra.

## 6. Thực hành Netty: phát hiện và truyền backpressure

### 6.1. Cấu hình watermark

Ví dụ cấu hình dành cho các channel con của TCP server:

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Ví dụ cấu hình riêng tùy chọn; cần bổ sung group/channel/childHandler trước khi bind.
ServerBootstrap bootstrap = new ServerBootstrap();
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
```

Ở đây high là 256 KiB, low là 64 KiB **cho mỗi channel**. Đây chỉ là ngưỡng minh họa: chọn theo kích thước payload, số kết nối đồng thời, giới hạn bộ nhớ và khả năng client tiêu thụ. Nếu 10.000 channel đều có 256 KiB outbound pending, riêng lượng byte đó đã xấp xỉ 2,44 GiB; cần dự trù tổng tài nguyên và cơ chế admission control.

### 6.2. Relay TCP: khi downstream chậm thì giảm đọc upstream

Giả sử ứng dụng có hai `Channel` đã kết nối: `upstream` nhận `ByteBuf`, `downstream` gửi các byte này tới client. Dưới đây là hai handler tối giản thể hiện **đường chuyển dữ liệu** và **đường phản hồi áp lực**:

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.SimpleChannelInboundHandler;

// Được gắn vào pipeline của upstream.
final class ForwardToDownstream extends SimpleChannelInboundHandler<ByteBuf> {
    private final Channel downstream;

    ForwardToDownstream(Channel downstream) {
        this.downstream = downstream;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf input) {
        if (!downstream.isActive()) {
            ctx.close();
            return;
        }

        // Handler tự release input sau channelRead0; retain một ownership
        // cho outbound write, và Netty sẽ giải phóng nó sau khi xử lý write.
        downstream.writeAndFlush(input.retain())
            .addListener((ChannelFutureListener) future -> {
                if (!future.isSuccess()) {
                    ctx.close();
                }
            });
    }
}

// Được gắn vào pipeline của downstream.
final class PauseUpstreamOnSlowReceiver extends ChannelInboundHandlerAdapter {
    private final Channel upstream;

    PauseUpstreamOnSlowReceiver(Channel upstream) {
        this.upstream = upstream;
    }

    private void syncReadDemand(ChannelHandlerContext ctx) {
        boolean allowRead = ctx.channel().isActive() && ctx.channel().isWritable();

        // Thay đổi cấu hình trên EventLoop sở hữu upstream.
        upstream.eventLoop().execute(() -> {
            if (upstream.isActive()) {
                upstream.config().setAutoRead(allowRead);
            }
        });
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelActive();
    }

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelWritabilityChanged();
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        syncReadDemand(ctx);
        ctx.fireChannelInactive();
    }
}
```

Khi `downstream.isWritable()` chuyển thành `false`, handler của downstream yêu cầu ngừng tự động đọc ở upstream. Khi số byte chờ gửi giảm qua ngưỡng low, nó bật lại `AUTO_READ`. Việc đưa thao tác về `upstream.eventLoop()` giữ thay đổi trạng thái đúng ngữ cảnh event loop của nguồn; cả hai channel có thể được gán cho các loop khác nhau.

Đây là **mẫu cơ chế**, chưa phải TCP proxy hoàn chỉnh: một proxy thực tế còn cần quản lý vòng đời của hai channel, nửa đóng kết nối, deadline, lỗi, giới hạn hàng đợi, kích thước bản tin và thứ tự shutdown. Mẫu chuyển tiếp dùng `writeAndFlush` mỗi bản tin để dễ đọc; ở tải cao nên xem xét batch `write` và `flush` có chủ đích nhằm giảm syscall, đồng thời bảo đảm các bản tin không bị giữ quá lâu.

**Lưu ý về `ByteBuf`:** `SimpleChannelInboundHandler<ByteBuf>` tự release thông điệp inbound sau `channelRead0` theo mặc định. Vì ta giao cùng buffer cho outbound write, cần `retain()` trước khi chuyển ownership; Netty sẽ xử lý release cho phần outbound khi ghi hoàn tất hoặc thất bại. Nếu dùng `ChannelInboundHandlerAdapter` và tự quản lý message, phải áp dụng hợp đồng ownership tương ứng, tránh vừa leak vừa double release.

### 6.3. Những điều tín hiệu `isWritable()` không làm hộ

- Không tự chặn phương thức `writeAndFlush`. Producer vẫn có thể tiếp tục phát dữ liệu khi channel không writable.
- Không hạn chế queue nằm **trước** pipeline Netty, chẳng hạn `BlockingQueue` hay cache sự kiện của ứng dụng.
- Không bảo đảm client đã đọc dữ liệu ứng dụng; write future thành công không phải application ACK.
- Không bảo đảm pause có hiệu lực tức thì: dữ liệu đã đến kernel, đã vào pipeline hoặc đã được lên lịch vẫn có thể tiếp tục được xử lý.
- Không phản ánh đầy đủ áp lực ở tầng HTTP/2 stream, TLS nội bộ hoặc hệ thống phía sau; mỗi tầng cần quan sát thích hợp.

## 7. Khi không thể tạm dừng nguồn phát

Một số nguồn không hỗ trợ pause, ví dụ luồng sự kiện realtime từ dịch vụ ngoài hoặc kết quả phát rộng đến nhiều subscriber. Khi đó phải ra quyết định tại **ranh giới nhận dữ liệu vào queue**.

| Loại dữ liệu | Hành vi có thể phù hợp | Điều phải cam kết |
| --- | --- | --- |
| Cập nhật trạng thái mới nhất, ví dụ vị trí thiết bị | Gộp/coalesce, giữ phiên bản mới nhất theo key | Cho phép bỏ qua trạng thái trung gian; đánh dấu sequence/version. |
| Telemetry có thể chấp nhận mất mẫu | Sampling hoặc drop có đếm số lượng | Phân biệt dữ liệu mất và dữ liệu không phát sinh. |
| RPC có deadline | Chặn admission, trả lỗi quá tải hoặc timeout rõ ràng | Không đợi vô hạn đến khi kết quả hết giá trị. |
| Sự kiện nghiệp vụ phải giao đủ | Đưa vào hàng đợi bền vững có quota, retry và offset/ack | Thiết kế idempotency, xử lý trùng và giới hạn lưu trữ. |
| Video/stream realtime | Bỏ frame cũ hoặc hạ bitrate theo chính sách | Ưu tiên độ mới so với phát lại mọi frame. |

Với queue tự quản lý, có thể dùng logic sau:

```text
Khi có message mới:
    nếu quá hạn sử dụng -> drop/reject theo hợp đồng
    nếu quota của client/tenant sắp đầy -> áp dụng chính sách overflow
    nếu channel writable và chưa có backlog -> gửi
    ngược lại -> xếp vào bounded queue (nếu còn quota)

Khi channel chuyển sang writable:
    gửi dần từ bounded queue, giữ thứ tự cần thiết
    ngừng drain khi channel lại không writable hoặc hết quota của lượt

Khi drop/hủy một ByteBuf chưa giao cho Netty:
    release buffer theo ownership hiện tại
```

Nếu triển khai queue ở ứng dụng, phải bảo đảm thao tác enqueue/drain tuần tự theo một executor hoặc có đồng bộ đúng; áp dụng giới hạn theo **số byte** bên cạnh số message để tránh bản tin lớn phá vỡ quota. Cũng cần giới hạn lượng xử lý trong mỗi lần drain để một channel không giữ `EventLoop` quá lâu.

## 8. Quan sát đúng nguyên nhân, không chỉ nhìn CPU

Độ trễ đuôi thường là kết quả của nhiều khoảng chờ cộng lại. Một dashboard có giá trị nên liên kết latency với hàng đợi, tốc độ gửi và sức khỏe event loop:

| Nhóm đo lường | Tín hiệu đề xuất | Ý nghĩa khi xảy ra sự cố |
| --- | --- | --- |
| End-to-end latency | Histogram p50, p95, p99, p99.9 theo loại request, cửa sổ thời gian | Xác nhận người dùng bị chậm ở mức nào; tránh chỉ báo cáo trung bình. |
| Latency theo chặng | Thời gian chờ queue, xử lý, từ lúc enqueue đến write-complete | Xác định độ trễ tăng ở chặng nào. |
| Backpressure | Số channel không writable, thời gian ở trạng thái không writable, số lần pause/resume | Nhận biết tốc độ ra thấp hơn tốc độ vào. |
| Hàng đợi | Byte/message trong queue ứng dụng, tuổi message già nhất, tốc độ enqueue/dequeue | Phát hiện tích tụ trước khi hết RAM. |
| Bảo vệ quá tải | Số lần reject/drop/coalesce, số lần đóng kết nối chậm | Đánh giá tác dụng và chi phí của chính sách giới hạn. |
| Tài nguyên | Heap/direct memory, GC pause, event loop lag, CPU theo thread | Phân biệt memory pressure, blocking event loop và nghẽn mạng. |
| Socket/OS | Send queue, retransmission, RTT, receive window khi công cụ OS hỗ trợ | Kiểm chứng giả thuyết client/mạng tiêu thụ chậm. |

Nên sử dụng histogram có thể tổng hợp chính xác theo bucket/định dạng phù hợp và cửa sổ đo thống nhất; **không lấy trung bình các giá trị p99 của từng instance** để tính p99 toàn dịch vụ. Khi load test dùng cơ chế gửi request tiếp theo chỉ sau khi request trước hoàn thành, hệ thống có thể gặp *coordinated omission*: thời gian dừng phát trong lúc nghẽn làm phép đo bỏ sót những request lẽ ra đã đến. Để đánh giá SLO dưới tải, dùng bộ phát có lịch đến độc lập hoặc công cụ có hỗ trợ hiệu chỉnh phù hợp, đồng thời ghi nhận cả request bị từ chối/timeout.

Tránh đo `ChannelOutboundBuffer` bằng cách phụ thuộc trực tiếp vào các API nội bộ không ổn định. Có thể đo queue ứng dụng do mình sở hữu và dùng `isWritable()` cùng các sự kiện thay đổi trạng thái; nếu cần ước lượng byte đang xử lý, instrument nơi enqueue/write và hoàn tất future một cách nhất quán, ghi rõ phạm vi con số đó.

## 9. Kịch bản kiểm thử có ý nghĩa

Không cần kỳ vọng `EmbeddedChannel` mô phỏng đầy đủ socket TCP và bộ đệm hệ điều hành. Nó phù hợp để kiểm thử logic handler, chuyển trạng thái và quản lý `ByteBuf`; để đánh giá slow receiver thật, cần thử nghiệm tích hợp qua socket thật.

1. **Baseline:** nhiều client đọc bình thường, tải ổn định. Ghi p50/p95/p99, throughput, byte pending, RSS/direct memory và số connection đang hoạt động.
2. **Một client đọc chậm:** client đọc rất ít hoặc ngừng đọc trong một khoảng có kiểm soát. Xác minh upstream bị pause, queue có giới hạn và client khỏe mạnh không chịu p99 tăng không kiểm soát.
3. **Nhiều client chậm:** tăng dần tỷ lệ client chậm. Xác minh quota theo connection và tổng bộ nhớ, số lần reject/drop, hành vi khôi phục.
4. **Burst traffic:** phát tải đột biến cao hơn tốc độ phục vụ, rồi trở về mức bình thường. Kiểm tra độ dài và thời gian xả backlog; một hệ thống ổn định phải quay lại mức queue bình thường.
5. **Khôi phục sau nghẽn:** cho client đọc lại; xác minh `channelWritabilityChanged` dẫn tới resume, các thông điệp còn hợp lệ vẫn giữ thứ tự, và không rò rỉ `ByteBuf`.
6. **Nhiễu xử lý:** thử cả tải CPU, GC, payload lớn, TLS và cấu hình event loop có tác vụ chậm. So sánh nghẽn tại server với nghẽn phía mạng/client.

Ví dụ ngân sách kiểm thử **giả định**: hệ thống yêu cầu p99 dưới 200 ms cho client khỏe mạnh tại mức tải mục tiêu, tối đa 1 MiB queue ứng dụng trên mỗi client và tỷ lệ drop bằng 0 với dữ liệu bắt buộc giao đủ. Đây là **tiêu chí do sản phẩm tự đặt**, không phải ngưỡng mặc định Netty. Nếu không thể đạt đồng thời, cần sửa giao thức/kiến trúc hoặc điều chỉnh SLO công khai, không âm thầm tăng giới hạn RAM.

## 10. Lỗi triển khai thường gặp

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ gọi `writeAndFlush` và bỏ qua `isWritable()` | Tăng byte chờ gửi tới client chậm | Truyền backpressure, giới hạn nguồn và queue. |
| Dùng `Thread.sleep`, `Future.get()` hoặc blocking I/O trong `EventLoop` | Nhiều channel dùng chung loop đều bị tăng độ trễ | Dùng API async; đưa tác vụ blocking sang executor riêng có giới hạn. |
| Dùng queue không giới hạn để “đệm cho an toàn” | Hết heap/direct memory, GC và p99 tăng | Byte budget, TTL, admission control và chính sách overflow. |
| Xem write future thành công là client đã xử lý | Báo cáo giao đủ sai, mất dữ liệu nghiệp vụ | Dùng ACK/sequence ở tầng ứng dụng nếu cần delivery guarantee. |
| Chỉ theo dõi p50 hoặc trung bình | Không thấy một nhóm request rất chậm | Theo dõi histogram p95/p99/p99.9 và deadline/timeout. |
| Quên `retain` hoặc `release` khi chuyển `ByteBuf` qua queue/handler | Memory leak hoặc lỗi reference count | Xác lập owner ở từng bước, release khi discard, transfer ownership đúng lúc. |
| Pause tất cả client vì một client chậm | Giảm throughput không cần thiết, gây lan truyền sự cố | Cách ly tài nguyên và điều tiết theo connection/tenant. |
| Dùng `flush()` sau mỗi thông điệp nhỏ trong mọi tình huống | Tăng overhead khi tải cao | Batch ghi/flush có giới hạn độ trễ và kích thước. |

## 11. Quy trình xử lý khi p99 tăng trong production

1. **Xác nhận phép đo:** định nghĩa latency, khoảng thời gian, phiên bản triển khai và số mẫu. Đối chiếu timeout/reject với histogram.
2. **Khoanh vùng:** p99 tăng ở mọi connection hay một nhóm? Chỉ outbound hay cả inbound? Chỉ khi payload lớn, TLS bật hoặc số client tăng?
3. **Kiểm tra chênh lệch tốc độ:** so sánh enqueue/dequeue, byte chờ, thời gian `isWritable() == false`, tuổi message và socket send queue.
4. **Kiểm tra `EventLoop`:** tìm blocking callback, xử lý nặng, vòng drain queue kéo dài, số write/flush quá dày; đối chiếu GC và direct memory.
5. **Chặn tăng trưởng backlog:** pause nguồn khi có thể, đặt quota/admission phù hợp, chọn chính sách overflow đúng hợp đồng nghiệp vụ.
6. **Thử lại với client chậm:** chứng minh queue không tăng vô hạn, p99 của client khỏe mạnh nằm trong SLO và việc resume không phá thứ tự/ownership.

## 12. Tự kiểm tra kiến thức

**Câu 1.** Vì sao p50 vẫn thấp trong khi p99 tăng lên hàng giây?  
**Gợi ý:** một nhóm nhỏ request bị giữ lâu trong queue, gặp socket chậm hoặc bị chặn bởi công việc trên `EventLoop`; trung vị không đại diện cho nhóm này.

**Câu 2.** Đặt high watermark 256 KiB có bảo đảm mỗi channel dùng tối đa 256 KiB RAM không?  
**Gợi ý:** không; watermark điều khiển trạng thái writable cho byte pending do Netty theo dõi, không cắt mọi queue hoặc bộ đệm khác và không tự ngăn ứng dụng tiếp tục ghi.

**Câu 3.** Vì sao dừng `AUTO_READ` ở upstream có thể hỗ trợ giảm backlog phía downstream?  
**Gợi ý:** làm chậm tốc độ đưa dữ liệu mới vào pipeline, cho phép áp lực lan ngược đến producer/peer; không xóa ngay dữ liệu đã nằm trong hệ thống.

**Câu 4.** Với cập nhật vị trí thời gian thực và với giao dịch tài chính phải giao đủ, bạn sẽ dùng cùng chính sách drop không?  
**Gợi ý:** không; cập nhật trạng thái có thể coalesce, còn dữ liệu bắt buộc cần lưu trữ có quota, xác nhận và xử lý retry/trùng phù hợp.

**Câu 5.** `ChannelFuture` hoàn thành thành công có chứng minh rằng client đã xử lý xong bản tin không?  
**Gợi ý:** không; nếu cần bằng chứng xử lý thành công phải thiết kế ACK ở tầng ứng dụng.

## 13. Ghi nhớ

Độ trễ đuôi là tín hiệu của **công việc phải chờ** ở một hoặc nhiều tầng, thường bộc lộ khi tốc độ đưa vào cao hơn khả năng phục vụ hoặc khi có client đọc chậm. Netty cung cấp sự kiện writability để nguồn phát điều tiết tốc độ, nhưng ứng dụng vẫn phải giới hạn hàng đợi, lựa chọn chính sách overflow, quản lý `ByteBuf` và bảo vệ các kết nối khỏe mạnh. Chỉ đánh giá giải pháp là hiệu quả khi phép thử có slow receiver cho thấy cả **p99** lẫn **bộ nhớ/backlog** được kiểm soát.
