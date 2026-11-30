# Chi phí chuyển ngữ cảnh, lời gọi hệ thống và khả năng tối ưu

> **Chương:** Transport  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ bằng Netty, sử dụng EventLoop, Channel, pipeline, codec và các transport TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Một server Netty có thể nhận hàng chục nghìn kết nối nhưng vẫn chậm khi gửi những phản hồi nhỏ, liên tục flush, xử lý nghiệp vụ chặn EventLoop hoặc chuyển công việc qua lại giữa quá nhiều thread. Để tối ưu đúng, cần hiểu hai chi phí thường được nhắc chung nhưng **không phải một**: **lời gọi hệ thống (system call, syscall)** và **chuyển ngữ cảnh thực thi (context switch)**.

Bài học đi từ cơ chế hệ điều hành tới transport của Netty, làm rõ điều gì thực sự gây chi phí, cách quan sát và các phương án tối ưu có thể kiểm chứng bằng số liệu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **chuyển từ user mode sang kernel mode** khi thực hiện syscall và **chuyển ngữ cảnh giữa các thread/task** do bộ lập lịch hệ điều hành.
2. Giải thích vì sao blocking socket, Java NIO `Selector` và Netty `EventLoop` có đặc điểm sử dụng thread khác nhau.
3. Nêu các syscall thường xuất hiện trong đường I/O TCP: `accept`, `read/recv`, `write/send`, `epoll_wait` hoặc các cơ chế poll tương đương.
4. Hiểu vì sao một lần gọi `ctx.writeAndFlush()` **không tương ứng chắc chắn với một syscall hay một packet TCP**.
5. Áp dụng các tối ưu có điều kiện: giảm blocking, gom ghi/flush, điều tiết producer, quản lý buffer, cân nhắc native transport và truyền file.
6. Viết server Netty minh họa **gom `write` rồi `flush` theo đợt đọc**, kèm kiểm thử `EmbeddedChannel`.
7. Thiết kế phép đo để đánh giá throughput, p95/p99 latency, CPU, số context switches, syscall, bộ nhớ và backlog mà không suy kết quả chỉ từ một chỉ số.

## 2. Đường đi của một yêu cầu mạng

Giả sử client TCP gửi lệnh `PING\n` và server trả `PONG\n`. Ở mức tổng quát:

```mermaid
flowchart TD
    A["Client gửi bytes TCP"] --> B["Kernel receive buffer của server"]
    B --> C["Kernel báo I/O ready"]
    C --> D["Netty EventLoop xử lý readiness"]
    D --> E["Transport đọc bytes vào ByteBuf"]
    E --> F["Pipeline: frame decoder → business handler"]
    F --> G["Pipeline: encoder → outbound buffer"]
    G --> H["Transport thử ghi xuống kernel"]
    H --> I["Kernel send buffer → mạng → client"]
```

Những mũi tên này là **các giai đoạn logic**; một số được thực hiện trong cùng thread, có thể lặp lại nhiều lần và có hàng đợi ở giữa. Không thể nhìn sơ đồ rồi kết luận mỗi mũi tên là một syscall hay một context switch.

Hai ranh giới quan trọng:

- **User space ↔ kernel space:** JVM/Netty yêu cầu kernel đọc/ghi socket hoặc chờ I/O, thông qua các API và syscall của nền tảng.
- **Thread A ↔ thread B:** Bộ lập lịch CPU ngừng chạy một thread và khôi phục một thread khác, có thể do chờ, hết quantum, ưu tiên hay contention.

Một request có thể dẫn tới nhiều syscall nhưng **không cần chuyển ngữ cảnh sang thread khác** trên CPU. Ngược lại, một thread có thể bị chuyển ngữ cảnh giữa hai lần tính toán **mà không gọi syscall mạng**.

## 3. Mode switch khác context switch như thế nào?

### 3.1. System call và chuyển chế độ thực thi

Một **system call** là cách tiến trình yêu cầu chức năng kernel, chẳng hạn thao tác trên socket. Trên hệ thống hiện đại, việc gọi syscall thường bao gồm chuyển từ **user mode** sang **kernel mode**, xử lý công việc kernel rồi trả về user mode. Có thêm chi phí vào/ra kernel, kiểm tra đối số, cập nhật trạng thái socket, thao tác với buffer, đồng bộ và các cơ chế khác.

**Chuyển user mode → kernel mode không nhất thiết là đổi thread.** Thread gọi `send` có thể tiếp tục chạy trên cùng CPU khi syscall trả về. Trong một số trường hợp nó bị chặn, được đánh thức hoặc bị preempt, lúc ấy mới có thể có context switch lập lịch.

Ví dụ:

```text
Thread Netty A ở user mode
    │ gọi write(...) → kernel mode
    ├─ kernel chấp nhận n byte vào send buffer
    └─ syscall trả về → user mode, vẫn Thread A
```

Trong một đường ghi socket non-blocking, nếu kernel tạm thời chưa nhận thêm byte, lệnh ghi có thể trả về kết quả “would block” mà không chờ lâu. Netty giữ phần byte chưa ghi hết và thử tiếp khi điều kiện writable phù hợp.

### 3.2. Context switch của thread

**Context switch** theo nghĩa lập lịch xảy ra khi CPU chuyển sang chạy một thread/task khác. Hệ điều hành phải lưu/khôi phục trạng thái cần thiết; hiệu ứng lên cache/TLB, khả năng định vị CPU, lock contention và scheduler cũng có thể góp phần tạo chi phí.

Có nhiều nguyên nhân:

- Thread blocking trên đọc socket, lock, đợi điều kiện hoặc I/O.
- Hết thời lượng chạy hoặc thread ưu tiên cao hơn được lập lịch.
- Nhiều thread cạnh tranh CPU hoặc bị đánh thức quá thường xuyên.
- Ứng dụng chuyển việc sang pool khác rồi chờ kết quả hoặc phải phối hợp qua queue.

**Không phải mọi context switch đều do syscall**, và số context switches thấp hơn chưa chắc hiệu năng tốt hơn: một chương trình có thể “giảm” context switch bằng cách busy spin và lãng phí CPU.

### 3.3. Bảng phân biệt

| Đặc điểm | Gọi syscall / user–kernel transition | Thread context switch |
| --- | --- | --- |
| Điều gì xảy ra? | Thread yêu cầu kernel thực hiện một thao tác | CPU tạm dừng một thread và chạy thread khác |
| Có đổi thread? | Không bắt buộc | Có |
| Ví dụ | `recv`, `send`, `epoll_wait` | Thread blocking, preempt, cạnh tranh CPU |
| Chi phí chủ yếu | Vào/ra kernel, kiểm tra và thao tác I/O, copy, bookkeeping | Scheduler, lưu/khôi phục trạng thái, mất locality/cache, contention |
| Có thể xảy ra đồng thời? | Có; syscall blocking thường dẫn đến thread ngủ/chuyển lịch | Có thể xảy ra độc lập với lời gọi socket |
| Cách giảm trong Netty | Gom các tác vụ I/O hợp lý; dùng buffer/transport phù hợp | Tránh blocking EventLoop, giới hạn pool và bàn giao thread không cần thiết |
| Cách đánh giá | Theo dõi syscall và thời gian I/O | Theo dõi voluntary/involuntary context switches, runnable/blocked time |

> Không có một con số cố định như “một context switch luôn mất X micro giây”. Độ trễ phụ thuộc CPU, kernel, tải, cache, tính năng bảo vệ, vị trí NUMA và kiểu chuyển ngữ cảnh. Benchmark một máy khác không thay được phép đo trên môi trường ứng dụng.

## 4. Ba cách tổ chức thread phục vụ kết nối

### 4.1. Blocking I/O: dễ hiểu nhưng có chi phí khi số kết nối lớn

Một server blocking đơn giản có thể cấp một thread cho mỗi socket và chờ `InputStream.read(...)`:

```java
while (true) {
    int n = input.read(buffer); // Có thể đợi đến khi có dữ liệu hoặc EOF.
    if (n == -1) {
        break;
    }
    handleBytes(buffer, n);
}
```

Ưu điểm là luồng điều khiển tuần tự, dễ viết. Với lượng kết nối lớn, nhiều thread bị chặn gây áp lực lên stack memory, lập lịch, cấu trúc kernel và wakeup. Tuy nhiên, **blocking I/O không mặc nhiên kém trong mọi trường hợp**: với số kết nối nhỏ, công việc CPU/DB nặng hoặc thread ảo ở các phiên bản Java phù hợp, đánh đổi có thể khác. Phải đo theo workload thực tế.

### 4.2. Java NIO Selector: một thread quan sát nhiều socket

`Selector` theo dõi nhiều channel non-blocking. Vòng lặp kiểu Reactor:

```java
while (running) {
    selector.select();               // Chờ readiness.
    for (SelectionKey key : selector.selectedKeys()) {
        if (key.isReadable()) {
            // Gọi SocketChannel.read(...) non-blocking.
        }
        if (key.isWritable()) {
            // Tiếp tục ghi dữ liệu còn pending.
        }
    }
    selector.selectedKeys().clear();  // Mã khung minh họa; thực tế chú ý remove từng key.
}
```

Đoạn trên là **pseudocode**, lược bỏ đăng ký, quản lý lỗi, accept, điều kiện key hợp lệ và buffering. Một thread có thể chờ nhiều socket thay vì mỗi socket phải giữ một thread blocking riêng.

Ở Linux, các cơ chế như `epoll` cho phép chờ sự kiện sẵn sàng; macOS/BSD có `kqueue`. Thư viện như Netty tổ chức polling, I/O và pipeline nhằm giảm công việc thủ công của lập trình viên.

### 4.3. Netty EventLoop: multiplex nhiều Channel

`Netty EventLoopGroup` quản lý các EventLoop. Với Netty 4.x trên NIO/epoll/kqueue, trong trường hợp thông thường:

- Server channel lắng nghe kết nối; các child `SocketChannel` được đăng ký với worker EventLoop.
- Một worker EventLoop có thể quản lý nhiều Channel.
- EventLoop xử lý readiness và những task thuộc Channel; khi cần, nó gọi read/write không chặn ở transport.
- Các callback của handler không được chặn lâu, vì các Channel khác trên cùng EventLoop sẽ chậm theo.
- `ChannelFuture` thông báo kết quả thao tác bất đồng bộ trong Netty; sự tồn tại của future không tự biến transport readiness thành Proactor.

```text
Worker EventLoop #1 (một thread)
    Channel A: đọc socket → decode → handle → xếp response
    Channel B: xử lý readiness ghi
    Channel C: chạy task lên lịch
    Channel A: thử ghi các byte còn pending
    ...

Worker EventLoop #2
    Channel D, E, F, ...
```

Một EventLoop **không bỏ được syscall**. Nó giúp chia sẻ thread và điều phối I/O, thường giảm nhu cầu thread-per-connection và việc block chờ trên nhiều thread. Hiệu quả thực tế còn phụ thuộc transport, luồng dữ liệu, nghiệp vụ và kích thước message.

## 5. Những lời gọi hệ thống liên quan đường TCP

Danh sách dưới mô tả một số lời gọi thường gặp, nhất là trên Linux. Ứng dụng Netty không gọi tất cả tên syscall trực tiếp từ Java; JDK/native transport sử dụng API và đường thực thi phù hợp với nền tảng.

| Thao tác | Ý nghĩa | Ví dụ ở Netty |
| --- | --- | --- |
| `socket`, `bind`, `listen` | Tạo và chuẩn bị server socket | Khởi động `ServerBootstrap` |
| `accept` / `accept4` | Chấp nhận kết nối mới | Sự kiện accept trên server channel |
| `epoll_ctl` / `kevent` / đăng ký NIO | Theo dõi/thay đổi quan tâm sự kiện | Đăng ký Channel; bật/tắt quan tâm writable |
| `epoll_wait` / `kevent` / chọn sự kiện | Chờ/thu thập readiness | EventLoop polling |
| `read`, `recv`, `recvmsg` | Đọc byte vào buffer từ socket | Transport đọc dữ liệu trước khi phát `channelRead` |
| `write`, `send`, `writev`, `sendmsg` | Chuyển byte tới socket/kernel | Transport thực hiện phần write/flush |
| `sendfile` (khi được hỗ trợ) | Truyền dữ liệu từ file tới socket qua đường kernel phù hợp | `FileRegion` / `DefaultFileRegion` trong trường hợp áp dụng |
| `close`, `shutdown` | Đóng kết nối/tài nguyên | `channel.close()`, shutdown nhóm EventLoop |

Cách map từ mỗi API Netty đến syscall có thể khác giữa transport NIO, epoll, kqueue, nền tảng và phiên bản. Không thể lấy số lần `ctx.write(...)` rồi coi đó là số syscall `send`.

### 5.1. Ghi một phần không có nghĩa có lỗi

TCP socket non-blocking có thể chỉ tiếp nhận **một phần** buffer vì kernel send buffer hoặc giới hạn I/O. Nếu cần ghi 16 KiB mà transport chỉ chuyển được 4 KiB, Netty phải giữ 12 KiB còn pending để tiếp tục ở thời điểm thích hợp.

Ứng dụng:

- Không tự gọi `writeAndFlush` lần nữa cho **cùng một message** chỉ vì thấy transport chưa gửi hết; Netty quản lý pending write khi nó đã nhận ownership.
- Theo dõi `ChannelFuture` để biết thao tác Netty hoàn tất/thất bại.
- Không kết luận future thành công nghĩa bên nhận đã đọc hoặc xử lý. Muốn bảo đảm nghiệp vụ, giao thức cần ACK/response.

### 5.2. “Có byte để đọc” khác “đã có message”

`channelRead` có thể nhận byte theo bất kỳ phân mảnh/gộp nào của TCP. Không được giả định mỗi lần `recv` hay `channelRead` là một request. `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder` hoặc codec có trạng thái cần biến byte stream thành message hoàn chỉnh trước handler nghiệp vụ.

### 5.3. Không giữ `OP_WRITE` hoạt động vô điều kiện

Socket thường writable khi send buffer còn chỗ. Nếu cứ theo dõi writable dù không có dữ liệu pending, event loop dựa readiness có thể nhận sự kiện liên tục và chạy nóng. Netty transport quản lý việc quan tâm writable trong cơ chế ghi của Channel; code ứng dụng thông thường chỉ cần dùng API Netty, không trực tiếp thao tác `SelectionKey`.

## 6. Điều gì thực sự tốn chi phí trên đường gửi/nhận?

Chi phí của một request mạng không chỉ là syscall hoặc scheduler:

```text
Tổng thời gian quan sát bởi client
≈ thời gian mạng + queue kernel + queue Netty
  + chờ CPU/EventLoop + decode/encode + nghiệp vụ
  + chờ dịch vụ phụ thuộc + thời gian phản hồi
```

Đây là **cách phân tích theo thành phần**, không phải phép cộng các đại lượng độc lập tuyệt đối: các pha có thể overlap, và một số thời gian chờ lồng vào nhau.

| Nguồn chi phí | Cơ chế | Dấu hiệu đáng tìm |
| --- | --- | --- |
| Tần suất syscall cao | Nhiều message nhỏ, ghi/flush quá thường xuyên | CPU kernel tăng; nhiều thao tác send/write |
| Nhiều thread chuyển lịch | Blocking I/O, offload không hợp lý, contention | Context switches tăng; tail latency dao động |
| Copy dữ liệu | Giữa heap/direct buffer, encoder, TLS hoặc kernel | CPU/memory bandwidth, allocations tăng |
| Allocation và GC | Tạo buffer/object quá nhiều, giữ message dài | GC pause, heap pressure, direct memory |
| Lock và queue contention | Producer/consumer chạy nhiều pool, đồng bộ quá mức | CPU contention, queue time cao |
| Quá tải outbound | Peer đọc chậm, producer tạo nhanh | `isWritable()` false, pending bytes tăng |
| Decoder xử lý nặng | Parse lớn, nén/giải nén, định dạng phức tạp | EventLoop latency, CPU handler |
| Network/peer | RTT, packet loss, cửa sổ TCP nhỏ, receiver chậm | Retransmits, Send-Q/Recv-Q, throughput thấp |

Tối ưu nên xử lý **nút thắt được đo**. Ví dụ tiết kiệm vài syscall ít có tác dụng nếu 90% thời gian đang chờ database.

## 7. Tối ưu thứ nhất: giữ EventLoop không bị chặn

Đây thường là quyết định quan trọng hơn các tối ưu vi mô. Handler không nên thực hiện `Thread.sleep()`, gọi database đồng bộ, file I/O chặn hoặc chờ `future.sync()` trên chính EventLoop.

Nếu một EventLoop đang phục vụ 2.000 Channel, chỉ một handler chặn 100 ms cũng có thể làm nhiều Channel chờ 100 ms hoặc hơn tùy queue/tải. Tăng số EventLoop để che giấu blocking có thể tăng số thread, contention mà chưa giải quyết nguyên nhân.

Thứ tự giải pháp:

1. Ưu tiên client I/O bất đồng bộ cho database/HTTP/service nếu phù hợp.
2. Dùng executor riêng **có giới hạn** cho công việc blocking, kèm giới hạn số task và queue.
3. Đối với trạng thái gắn với Channel, đưa kết quả trở lại `ctx.executor().execute(...)` khi cần bảo toàn quy ước EventLoop.
4. Giữ `ByteBuf` an toàn: chuyển sang dữ liệu độc lập hoặc `retain()/release()` có kiểm soát nếu giao việc cho thread khác.
5. Đo thời gian chờ executor/queue và xử lý timeout; không tạo queue vô hạn.

Ví dụ ý tưởng (các biến và service do ứng dụng cung cấp):

```java
CompletableFuture
    .supplyAsync(() -> blockingService.process(request), businessExecutor)
    .whenComplete((response, failure) ->
        ctx.executor().execute(() -> {
            if (!ctx.channel().isActive()) {
                return;
            }

            if (failure != null) {
                ctx.close();
            } else {
                ctx.writeAndFlush(response);
            }
        })
    );
```

Đoạn này chỉ minh họa **hướng điều phối**. Cần giới hạn queue, giữ đúng ordering nếu protocol yêu cầu và xử lý trường hợp executor từ chối task. Offload cũng có chi phí: queue, wakeup, đồng bộ và có thể tăng context switches. Chỉ offload khi tổng thể mang lại lợi ích.

## 8. Tối ưu thứ hai: gom `write` và `flush` hợp lý

### 8.1. Vì sao flush từng message có thể đắt?

`ctx.write(msg)` chuyển message qua outbound pipeline và chuẩn bị gửi; `ctx.flush()` yêu cầu transport đẩy dữ liệu đang chờ. `ctx.writeAndFlush(msg)` kết hợp cả hai.

Gọi `writeAndFlush` cho từng message nhỏ có thể tạo nhiều hoạt động outbound và nhiều lần thử ghi khi tải lớn. Tuy vậy:

- Một lần `writeAndFlush` **không bảo đảm** một syscall.
- Nhiều lần `writeAndFlush` không bảo đảm tạo đúng từng ấy packet TCP.
- Netty, kernel, TCP stack, khả năng ghi và các encoder đều có thể ảnh hưởng cách gộp dữ liệu.
- Gom quá nhiều làm tăng **thời gian chờ trước khi phát** và nhu cầu bộ nhớ.

Một cách cân bằng là gom một đợt message rồi flush ở mốc rõ ràng, ví dụ tại `channelReadComplete` hoặc theo ngưỡng số byte/thời gian.

### 8.2. Timeline so sánh

```text
Phương án A: flush từng response
  read msg1 → writeAndFlush(response1)
  read msg2 → writeAndFlush(response2)
  read msg3 → writeAndFlush(response3)

Phương án B: gom response theo đợt đọc
  read msg1 → write(response1)
  read msg2 → write(response2)
  read msg3 → write(response3)
  channelReadComplete → flush()
```

Phương án B có thể giảm số đợt flush và cho phép transport tận dụng thao tác ghi gộp, nhưng không phải luôn tốt: với request/response cực nhạy độ trễ, chờ tới cuối đợt có thể tăng latency. Cần đo p95/p99 cùng throughput, không chỉ đếm số flush.

### 8.3. Netty có thể gom nhiều ByteBuf khi ghi

Tùy transport và loại buffer, Netty có thể dùng cơ chế **gathering write** (ví dụ `writev`/vector I/O) để chuyển nhiều vùng bộ nhớ trong một thao tác kernel. Đây là tối ưu cho **đường ghi bytes**, không gộp ngữ nghĩa message. Chỉ nên kỳ vọng kết quả sau khi quan sát cùng workload và transport cụ thể.

### 8.4. Ví dụ TCP server: gom write theo lần đọc

Ví dụ sau dùng Netty 4.x, Java, giao thức một dòng UTF-8 kết thúc bằng `\n`. Server phản hồi `ACK: <line>\n`. Phần `ReplyHandler` gọi `write` cho từng dòng và `flush` ở `channelReadComplete`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class BatchedFlushServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("frame", new LineBasedFrameDecoder(8192))
                            .addLast("decoder",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encoder",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("reply", new ReplyHandler());
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on port 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    public static final class ReplyHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            // Đưa response qua StringEncoder; chưa yêu cầu flush ngay.
            ctx.write("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void channelReadComplete(ChannelHandlerContext ctx) {
            // Một lần flush cho các response đã xếp trong đợt đọc.
            ctx.flush();
            ctx.fireChannelReadComplete();
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Xử lý lỗi ví dụ: đóng Channel và hủy pending writes khi phù hợp.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

**Giải thích những lựa chọn quan trọng:**

- `LineBasedFrameDecoder` giữ lại byte chưa đủ dòng và tách message khi có newline; nó cũng giới hạn frame ở 8192 byte.
- `StringDecoder` biến payload thành `String`, `StringEncoder` biến response thành byte UTF-8.
- `StringEncoder` phải nằm trước `ReplyHandler` vì `ctx.write(...)` bắt đầu tìm outbound handler từ **phía trước context hiện tại**.
- `channelReadComplete` đánh dấu kết thúc **đợt đọc inbound hiện tại**, không phải “client gửi xong toàn bộ request mãi mãi” và không phải ACK mạng. Listener `CLOSE_ON_FAILURE` đóng Channel nếu thao tác write thất bại sau khi được flush.
- `bind().sync()` và `closeFuture().sync()` chạy ở `main`; code này không gọi `sync()` trong EventLoop callback.
- Nếu ứng dụng chỉ xử lý request bằng task async và kết quả đến **sau `channelReadComplete`**, không thể chờ tới sự kiện đọc tiếp theo để flush: khi kết quả async sẵn sàng, phải có flush riêng hoặc bộ lập lịch flush rõ ràng.
- Nếu gửi unsolicited push/stream data mà không có inbound read, cũng phải flush theo timer, kích thước đợt hoặc logic thích hợp. Không được để message chờ vô hạn.

Trong server demo, ghi log tại `main` là đủ; tránh log đồng bộ cho mỗi message trong callback EventLoop ở bài đo hiệu năng.

### 8.5. Test đường đi qua codec và gom flush

Dùng `EmbeddedChannel` để kiểm chứng logic handler/pipeline mà không mở socket TCP:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class BatchedFlushServerTest {
    @Test
    void repliesForTwoLinesInOneReadBatch() {
        EmbeddedChannel ch = new EmbeddedChannel(
            new LineBasedFrameDecoder(8192),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new BatchedFlushServer.ReplyHandler()
        );

        try {
            ch.writeInbound(Unpooled.copiedBuffer(
                "ping\nhello\n", StandardCharsets.UTF_8));

            ByteBuf first = ch.readOutbound();
            ByteBuf second = ch.readOutbound();

            try {
                assertNotNull(first);
                assertNotNull(second);
                assertEquals("ACK: ping\n",
                    first.toString(StandardCharsets.UTF_8));
                assertEquals("ACK: hello\n",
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

`EmbeddedChannel` kiểm tra rằng decoder tách hai dòng và handler trả hai phản hồi đúng sau đợt đọc. Nó **không xác nhận** transport thật đã thực hiện bao nhiêu syscall, có dùng `writev` hay client nhận bao nhiêu TCP packet. Những điều đó phải đo với một server/client TCP thật và công cụ hệ điều hành.

## 9. Tối ưu thứ ba: phân bổ và sao chép ByteBuf

`ByteBuf` của Netty là bộ đệm nhị phân có các đặc điểm quan trọng: chỉ số đọc/ghi, khả năng dùng direct memory, pooling và **reference counting**.

### 9.1. Heap buffer và direct buffer

- **Heap ByteBuf** lưu dữ liệu trong Java heap, gần với object JVM và được GC quản lý.
- **Direct ByteBuf** dùng bộ nhớ ngoài heap; trong những đường I/O nhất định có thể giảm việc copy từ heap sang vùng bộ nhớ thích hợp cho native I/O.
- **Pooled ByteBuf** tái sử dụng vùng nhớ, giúp giảm số allocation/frees khi tải lớn, đổi lại cần quản lý vòng đời chặt chẽ và có thể giữ một lượng bộ nhớ được dành sẵn.

Direct/pooling **không mặc nhiên nhanh hơn** với mọi message. Có thêm chi phí khi access, chuyển đổi, dữ liệu nhỏ, bộ nhớ phân mảnh, GC hoặc áp lực native memory; hiệu quả còn tùy transport và codec.

### 9.2. Ownership và reference count

Một số decoder/handler của Netty sẽ release buffer theo hợp đồng khi message đã được tiêu thụ. Nếu tự xây handler:

| Tình huống | Cách xử lý |
| --- | --- |
| Nhận `ByteBuf`, xử lý hết, không forward | Release đúng một lần khi đã sở hữu và xử lý xong |
| Forward bằng `ctx.fireChannelRead(msg)` | Chuyển quyền sở hữu cho handler phía sau, không release sớm |
| Dùng `SimpleChannelInboundHandler<ByteBuf>` mặc định | Message được auto-release sau `channelRead0`; đừng tự release lần nữa |
| Đưa buffer tới worker ngoài EventLoop | Copy dữ liệu độc lập hoặc `retain()` rồi release tương ứng |
| Dùng `slice()/duplicate()` | Thường chia sẻ backing memory/reference count, không mặc nhiên có ownership độc lập |
| Tạo outbound ByteBuf và bàn giao thành công cho Netty write | Netty tiếp quản vòng đời; không tự release thêm cùng buffer |

Một buffer bị leak có thể làm tăng direct memory; một buffer bị release quá sớm gây lỗi sử dụng dữ liệu đã giải phóng. Tối ưu allocation nhưng làm sai reference counting sẽ gây hậu quả nghiêm trọng hơn lợi ích đạt được.

### 9.3. “Zero-copy” có giới hạn

**Zero-copy** là tên nhóm kỹ thuật giảm những lần copy dữ liệu nhất định, không khẳng định toàn bộ đường truyền không có copy. Truyền file qua `sendfile` có thể tránh đọc file vào buffer JVM rồi sao chép thủ công ra socket, khi hệ điều hành và transport phù hợp.

Trong Netty, `FileRegion`/`DefaultFileRegion` phục vụ các đường truyền file thích hợp. Tuy nhiên:

- Với **TLS ở tầng ứng dụng** (ví dụ `SslHandler`), dữ liệu phải được mã hóa thành TLS records; đường truyền file trực tiếp kiểu plaintext `sendfile` thường không còn áp dụng nguyên vẹn.
- Khi phải sửa đổi/encode nội dung từng chunk, truyền qua `ByteBuf` và `ChunkedWriteHandler` có thể phù hợp hơn.
- Cần quản lý vòng đời file descriptor/channel tới khi thao tác ghi bất đồng bộ hoàn tất; **không đóng file ngay sau khi gọi write**.
- Với payload nhỏ, overhead chuẩn bị và các giới hạn nền tảng có thể làm lợi ích không đáng kể.

Chọn kỹ thuật theo loại dữ liệu: **file lớn, plaintext, ít biến đổi** khác hoàn toàn **message JSON nhỏ có TLS và validation**.

## 10. Tối ưu thứ tư: backpressure và hàng đợi

Một ứng dụng có thể tạo response nhanh hơn kernel/peer nhận. Khi đó queue của Netty và của ứng dụng tăng dù EventLoop không bị chặn. Đây là vấn đề **backpressure**, không giải quyết được chỉ bằng giảm số syscall.

Tại Netty:

- `ChannelOption.WRITE_BUFFER_WATER_MARK` thiết lập ngưỡng cao/thấp cho lượng byte pending outbound.
- `Channel.isWritable()` cung cấp tín hiệu khả năng ghi, liên quan đến watermark và những yếu tố writability khác.
- `channelWritabilityChanged` cho biết trạng thái writable đã thay đổi.
- `ChannelFuture` của ghi báo kết quả thao tác; không đồng nghĩa ACK của peer.

Ví dụ ý tưởng điều tiết producer:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeBoundedBatch();
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

`producer` là thành phần ứng dụng phải định nghĩa. Phải kiểm tra `isWritable()` khi khởi động producer, giới hạn cả queue riêng, không tạo vô hạn công việc trong một callback và có cách hủy khi client đóng.

### Không nhầm `SO_SNDBUF` với watermark của Netty

`SO_SNDBUF` là yêu cầu kích thước **TCP send buffer trong kernel**. `WRITE_BUFFER_WATER_MARK` là ngưỡng **pending outbound bytes ở Netty**. Chúng thuộc hai tầng khác nhau. Nếu peer đọc chậm, tăng `SO_SNDBUF` có thể chỉ khiến nhiều bytes chờ hơn trước khi backpressure xuất hiện, làm tăng footprint và độ trễ queue.

`AUTO_READ=false` có thể khiến Netty tạm ngưng đọc từ transport theo chính sách, nhưng byte vẫn có thể vào kernel receive buffer và TCP flow control mới dần hạn chế sender; ứng dụng phải biết lúc nào bật đọc lại để tránh bế tắc.

## 11. Tối ưu thứ năm: chọn transport và tùy chọn TCP

### 11.1. NIO, epoll, kqueue

Netty cung cấp nhiều transport tùy hệ điều hành và dependency:

| Transport | Nền tảng thường gặp | Cơ chế chính | Ghi chú lựa chọn |
| --- | --- | --- | --- |
| `NioEventLoopGroup` + `NioSocketChannel` | Java đa nền tảng | Java NIO selector / readiness | Lựa chọn khởi đầu, dễ triển khai |
| `EpollEventLoopGroup` + `EpollSocketChannel` | Linux với native library phù hợp | Linux epoll native transport | Có thể giúp một số workload, cần đo thực tế |
| `KQueueEventLoopGroup` + `KQueueSocketChannel` | macOS/BSD khi native transport hỗ trợ | Kqueue native transport | Yêu cầu đúng thư viện, nền tảng |

Không thể tráo `EventLoopGroup` của một transport với loại `Channel` không tương thích. `Epoll.isAvailable()` / `KQueue.isAvailable()` là cách kiểm tra khả dụng khi ứng dụng có các dependency native tương ứng.

**Native transport không tự bảo đảm nhanh hơn NIO.** Số connection, tần suất event, kiến trúc ứng dụng, GC, kernel và cách cấu hình là các biến quan trọng. So sánh phải giữ workload, máy và tham số đo tương đương.

### 11.2. TCP_NODELAY, Nagle và coalescing

`ChannelOption.TCP_NODELAY` liên quan đến thuật toán Nagle của TCP. Bật `TCP_NODELAY` (thường nghĩa là tắt Nagle) có thể giảm độ trễ cho những lần gửi nhỏ trong một số trường hợp, nhưng có thể làm tăng số TCP segments và overhead mạng.

Điểm cần phân biệt:

- **Gom `write`/`flush` ở Netty** là quyết định của ứng dụng/transport.
- **Nagle/TCP_NODELAY** là cơ chế của TCP kernel.
- **Ranh giới message ứng dụng** do codec quy định.

Không được kỳ vọng `TCP_NODELAY` sửa được codec framing, và cũng không kết luận bật nó luôn nhanh hơn. Đo song song latency, throughput và packet/CPU overhead.

### 11.3. UDP có đặc điểm khác

Với UDP, dữ liệu được gửi/nhận theo **datagram**, không có byte stream TCP, cửa sổ nhận TCP hay retransmission mặc định. Một lần gửi datagram khác với việc chia TCP message; tuy vậy vẫn có syscall, bộ đệm socket, batch I/O theo nền tảng và chi phí xử lý gói.

- Thiết kế payload giới hạn để tránh phân mảnh IP không cần thiết.
- Không coi mỗi datagram là đáng tin cậy, đúng thứ tự hoặc không trùng.
- Nếu cần pacing, retry, acknowledgment hay giới hạn tốc độ, ứng dụng/protocol phải tự thiết kế.
- Các kỹ thuật batch datagram cụ thể có hỗ trợ hay không phụ thuộc OS và transport; không giả định API Netty NIO tự dùng mọi tối ưu native có sẵn.

## 12. TLS, codec và business logic làm thay đổi bức tranh

### TLS

Khi dùng `SslHandler`, dữ liệu được mã hóa/giải mã theo TLS records trước/sau các codec giao thức ứng dụng. Điều này thêm CPU, bộ đệm, handshake và các bước copy/serialize có thể có; số byte plaintext không bằng số byte TLS ciphertext.

Tối ưu `sendfile` hay gom buffer phải xét TLS. Với đường truyền có TLS, “zero-copy file → socket” trong mô hình plaintext thường không áp dụng trực tiếp. TLS còn có thể gom/chia record khác với chunk ứng dụng.

### Codec

Số callback và syscall thấp cũng chưa chắc ứng dụng nhanh nếu parser/decoder chiếm CPU. Ví dụ:

- JSON lớn, regular expression phức tạp hoặc nén/giải nén trên EventLoop làm tăng thời gian xử lý mỗi Channel.
- Framing sai có thể dẫn đến giữ buffer quá lâu hoặc cấp phát dữ liệu quá giới hạn.
- Một lần `channelRead` có thể chứa nhiều message, cần decoder tách ra; không tự tạo task/thread cho mỗi mảnh byte.

Dùng decoder có giới hạn kích thước frame, phát message typed rồi xử lý nghiệp vụ có kiểm soát.

### Business logic

Nếu mỗi message cần truy vấn database chậm, tối ưu vài syscall `send` thường không làm giảm đáng kể tail latency. Với downstream async, vẫn cần backpressure để không phát vô hạn số yêu cầu đang chờ. Với downstream blocking, executor riêng có giới hạn cần được cân bằng với khả năng xử lý của database.

## 13. Đo lường trước và sau tối ưu

Một thử nghiệm có ý nghĩa phải mô tả rõ **workload và điều kiện môi trường**, không chỉ công bố “nhanh hơn 30%”.

### 13.1. Các chỉ số cần quan sát

| Chỉ số | Ý nghĩa | Ví dụ cách quan sát |
| --- | --- | --- |
| Throughput | Requests hoặc bytes trên giây | Client load generator, server metrics |
| p50/p95/p99 latency | Độ trễ trung vị và đuôi phân phối | Histogram đo từ client, phân biệt server/RTT |
| CPU user/system | Thời gian CPU trong ứng dụng và kernel | Hệ điều hành, profiler |
| Syscall rate | Số lời gọi I/O hoặc tổng syscall | Tracing có kiểm soát; Linux `strace -c` trên run thử |
| Voluntary/involuntary context switches | Chuyển lịch do chờ hoặc bị preempt | Linux `pidstat -w`, `perf stat` hoặc số liệu hệ điều hành |
| EventLoop task/processing time | Handler có giữ EventLoop quá lâu không? | Instrumentation/JFR và metric ứng dụng |
| Allocations, GC, direct memory | Áp lực bộ nhớ/ByteBuf | Java Flight Recorder, Netty allocator metrics |
| Pending writes/writability | Có bottleneck outbound không? | `isWritable()`, bytes pending, write future |
| Socket queue, retransmits, RTT | Áp lực kernel/peer/network | Linux `ss -tinm`, TCP metrics |

### 13.2. Một số công cụ trên Linux

Ví dụ các lệnh dưới đây mang tính **tham khảo cách thu thập dữ liệu trên máy được phép đo**, không cần chạy khi viết bài:

```bash
# Quan sát các socket TCP và thông tin bộ nhớ/truyền nhận:
ss -tinm

# Xem context switches của tiến trình (PID ví dụ 12345):
pidstat -w -p 12345 1

# Đo counter chuyển ngữ cảnh trong một khoảng của tiến trình:
perf stat -e context-switches -p 12345 -- sleep 15

# Chỉ dùng trên môi trường thử nghiệm, vì tracing có thể ảnh hưởng tải:
strace -c -p 12345
```

Lưu ý:

- `perf`, `strace` và một số nguồn thông tin kernel có thể yêu cầu quyền phù hợp.
- `strace` thường có **overhead đáng kể**, nhất là ở hệ thống có syscall rate cao; không coi số đo latency trong khi tracing là latency production.
- `strace -c -p ...` chờ tới khi được dừng phù hợp và đo các syscall nhìn thấy trong khoảng attach; kết quả phụ thuộc thread được theo dõi và phiên bản công cụ.
- `perf stat` đo event/counter trong giới hạn quyền và độ bao phủ của lần đo; một counter không nói lên nguyên nhân.
- Các công cụ và chi tiết trường hiển thị khác nhau giữa Linux, macOS và Windows. Trên JVM, JFR/JMC hữu ích để xác định CPU, allocation, blocking, lock và thời gian ứng dụng thay vì chỉ suy từ syscall.

### 13.3. Quy trình benchmark có kiểm soát

1. **Xác định mục tiêu:** ví dụ tăng throughput ở cùng p99 dưới 20 ms, hoặc giảm system CPU mà giữ throughput.
2. **Tạo workload đại diện:** số client, connections sống lâu/ngắn, payload size, rate, RTT, TLS có/không, tỷ lệ read/write và nghiệp vụ.
3. **Đo baseline:** khởi động ổn định JVM, làm nóng code/JIT và thu chỉ số trong nhiều lần chạy. Giữ cấu hình server/client, CPU cores, network path và kernel nhất quán.
4. **Chỉ thay một nhóm yếu tố:** ví dụ `writeAndFlush` từng message → `write` + `flush` cuối đợt.
5. **Đo cả lợi ích và tác dụng phụ:** syscall/CPU, throughput, p50/p95/p99, direct memory, queue, retransmissions và lỗi.
6. **Lặp lại và so sánh phân bố:** tránh kết luận từ một lần chạy hoặc từ benchmark ở tải chưa bão hòa.
7. **Kiểm tra tính đúng:** giao thức, ordering, memory ownership, backpressure, timeout, khả năng phục hồi và TLS nếu sử dụng.

### 13.4. Ví dụ tính toán số lần yêu cầu flush

Giả sử ứng dụng tạo **120.000 response/s** với payload rất nhỏ:

- Mỗi response gọi `writeAndFlush`: có **120.000 yêu cầu flush/s** ở API ứng dụng.
- Gom 10 response cho mỗi đợt: có thể giảm còn khoảng **12.000 yêu cầu flush/s** nếu workload và cơ chế gom thực sự cho phép như vậy.

Đây là **mô hình tính tần suất gọi flush**, **không phải số syscall `send` hoặc số TCP packets**. Trong thực tế, số lượng response mỗi đợt khác nhau, các đợt I/O không nhất thiết khớp 10 message, và transport/kernel có thể gộp hoặc chia nhiều thao tác. Benchmark mới trả lời lợi ích thực sự.

Đánh đổi: giảm số flush có thể giảm overhead nhưng tăng thời gian chờ đợt. Một hệ thống transaction nhạy thời gian có thể chọn batch nhỏ hơn hệ thống streaming throughput cao.

## 14. Một bảng ra quyết định nhanh

| Triệu chứng | Giả thuyết nên kiểm tra | Hành động sau khi đo |
| --- | --- | --- |
| Nhiều context switches, CPU scheduler cao | Pool quá nhiều thread, blocking hoặc chuyển executor lặp đi lặp lại | Giảm block, giới hạn pool, giảm handoff không cần thiết |
| System CPU cao và nhiều write/send | Flush quá nhiều message nhỏ | Gom write/flush có giới hạn, so sánh latency |
| EventLoop chậm đồng loạt | Handler block hoặc chiếm CPU quá lâu | Async/offload có giới hạn, tách công việc nặng |
| Direct memory tăng liên tục | ByteBuf leak hoặc queue tồn đọng | Kiểm tra ownership và backpressure |
| `isWritable()` thường false | Peer chậm, kernel send buffer hoặc transport nghẽn | Pause producer, giới hạn pending bytes, đo peer |
| Nhiều context switches nhưng throughput tốt | Có thể là hành vi lập lịch bình thường dưới tải | Đánh giá thêm latency/CPU trước khi thay đổi |
| NIO chậm trong workload cụ thể | Selector/transport overhead, cấu hình hoặc logic khác | So sánh NIO với epoll/kqueue đúng nền tảng |
| Gửi file lớn tốn CPU/copy | Truyền file qua user-space buffers | Thử `FileRegion`/sendfile khi không vướng TLS/transform |
| Bật `TCP_NODELAY` nhưng không cải thiện | Nút thắt không nằm ở Nagle/packetization | Kiểm tra handler, mạng, RTT, queue và codec |

## 15. Sai lầm thường gặp

1. **“Mỗi syscall đều là một context switch.”** Sai: kernel entry/exit khác thread scheduling; một syscall có thể quay về cùng thread mà không đổi thread.
2. **“Ít context switch luôn tốt hơn.”** Sai: busy spin làm ít switch nhưng CPU cao; hiệu năng cần đo với latency/throughput và mức sử dụng CPU.
3. **“Netty không dùng syscall vì bất đồng bộ.”** Sai: transport vẫn phải tương tác kernel và socket; Netty tổ chức multiplexing và buffering.
4. **“`writeAndFlush` là một packet TCP.”** Sai: TCP là byte stream; kernel có thể chia/gộp bytes và hoàn thành ghi ở nhiều thời điểm.
5. **“Tăng số EventLoop luôn giải quyết độ trễ.”** Sai: nếu handler blocking, downstream chậm hoặc lock contention, tăng thread có thể làm tình hình tệ hơn.
6. **“Gom càng nhiều message càng tốt.”** Sai: batching cần cân bằng throughput, độ trễ, bộ nhớ và SLA.
7. **“Tăng `SO_SNDBUF`/watermark sẽ tự xử lý slow consumer.”** Sai: ứng dụng cần điều tiết producer và giới hạn mọi queue liên quan.
8. **“Direct/pooled ByteBuf luôn nhanh hơn heap buffer.”** Sai: hiệu quả phụ thuộc workload và có trách nhiệm quản lý reference count.
9. **“Native epoll/kqueue chắc chắn nhanh hơn NIO.”** Sai: cần đúng nền tảng, dependency và benchmark.
10. **“Gửi file zero-copy hoạt động nguyên trạng sau `SslHandler`.”** Sai: mã hóa TLS thay đổi đường truyền dữ liệu.
11. **“EmbeddedChannel PASS nghĩa là số syscall đã giảm.”** Sai: nó kiểm thử logic pipeline trong bộ nhớ, không đo transport kernel.
12. **“Future ghi thành công nghĩa client đã xử lý message.”** Sai: cần ACK ở tầng giao thức ứng dụng khi cần xác nhận nghiệp vụ.

## 16. Bài tập thực hành

### Bài A — Phân loại các sự kiện

Cho các tình huống:

1. Thread A gọi `send`, kernel nhận byte rồi trả về cùng Thread A.
2. Thread B chờ kết quả database bằng phương thức blocking và CPU chuyển sang Thread C.
3. Thread Netty được đánh thức khi socket readable, gọi `recv` không chặn.
4. Handler thực hiện `Thread.sleep(50)` trên EventLoop.
5. Handler gửi công việc sang executor và callback chạy lại ở EventLoop.

Với mỗi trường hợp, hãy chỉ ra đâu là **syscall/mode transition**, đâu có thể có **thread context switch**, và việc đó có chắc chắn xảy ra hay không. Giải thích vì sao gửi việc qua executor cũng có chi phí.

### Bài B — So sánh flush policies

Dùng `BatchedFlushServer` và một phiên bản gọi `writeAndFlush` cho mỗi dòng. Với client thử nghiệm tải có giới hạn, đo ở ít nhất hai kiểu workload:

- Nhiều message nhỏ nối tiếp trên kết nối sống lâu.
- Request/response thưa, đòi hỏi độ trễ thấp.

So sánh throughput, p99 latency, CPU, lỗi và lượng pending data. Không kết luận số syscall chỉ từ số lần gọi `flush()`.

### Bài C — Phát hiện blocking EventLoop

Trong môi trường thử nghiệm, tạm thêm tác vụ CPU nặng hoặc blocking sleep vào handler của một Channel. Quan sát độ trễ của **các Channel khác cùng EventLoop**. Sau đó chuyển công việc nặng sang executor có giới hạn và đo:

- EventLoop latency trước/sau.
- Số thread, context switches và độ sâu queue của executor.
- Tail latency end-to-end, nhất là khi số request vượt khả năng xử lý.

Loại bỏ việc block ở callback khỏi phiên bản ứng dụng vận hành.

### Bài D — Test codec và phân biệt I/O thật

Viết `EmbeddedChannel` test gửi `"pi"` rồi `"ng\n"` thành một lệnh `"ping"` và xác minh phản hồi. Nêu vì sao test này **không** thể chứng minh tác dụng của `TCP_NODELAY`, `sendfile` hay số lần gọi `epoll_wait`. Đề xuất integration test có TCP socket thật để quan sát các biến đó.

### Câu hỏi tự đánh giá

1. User–kernel mode switch và thread context switch khác nhau như thế nào?
2. Tại sao `NioEventLoopGroup` có thể phục vụ nhiều kết nối với số thread hữu hạn?
3. `writeAndFlush` ảnh hưởng bước nào trong Netty, và vì sao không có quan hệ 1–1 với TCP packet?
4. Khi nào gom ghi/flush có thể làm **tăng** độ trễ?
5. Tại sao không giữ `OP_WRITE` được quan tâm khi không còn byte pending?
6. `SO_SNDBUF` và `WRITE_BUFFER_WATER_MARK` khác nhau ở tầng nào?
7. Zero-copy truyền file bị ảnh hưởng như thế nào nếu bật `SslHandler`?
8. Những chỉ số nào cần thu cùng số lượng context switches để đánh giá hệ thống?
9. Làm sao phân biệt nút thắt tại EventLoop, kernel send buffer và client đọc chậm?
10. `EmbeddedChannel` kiểm thử được những gì và còn cần integration test gì?

## 17. Ghi nhớ

**Syscall** là giao tiếp của thread với kernel; **thread context switch** là việc CPU chuyển lịch sang thread khác. Chúng liên quan nhưng không đồng nhất. Netty dựa trên `EventLoop` và non-blocking transport để quản lý nhiều `Channel` với số thread hữu hạn, nhưng vẫn thực hiện I/O với kernel. Tối ưu hiệu quả thường bắt đầu từ giữ EventLoop không chặn, gom `write/flush` có kiểm soát, bảo vệ `ByteBuf`, giới hạn hàng đợi bằng backpressure và đo workload thật. Native transport, direct buffer, gathering write hay sendfile là những công cụ hữu ích **khi điều kiện phù hợp và số liệu chứng minh lợi ích**.

