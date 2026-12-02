# Netty trong quan hệ với JVM, hệ điều hành và ứng dụng

## 1. Đặt Netty vào đúng vị trí trong hệ thống

Một ứng dụng Java nhận dữ liệu qua mạng không tự điều khiển card mạng hay tự cài đặt TCP. Khi client gửi bản tin đến server, dữ liệu đi qua nhiều tầng: phần cứng và ngăn xếp mạng của hệ điều hành, giao diện socket/NIO, Netty, rồi mới đến code nghiệp vụ của ứng dụng.

**Netty là framework chạy trong tiến trình JVM**, nằm giữa API I/O của Java hoặc transport native và các thành phần xử lý giao thức/nghiệp vụ. Netty tổ chức vòng lặp sự kiện, quản lý kết nối, bộ đệm và pipeline. JVM cung cấp môi trường thực thi Java; hệ điều hành chịu trách nhiệm về socket và việc truyền dữ liệu trên mạng; ứng dụng quyết định bản tin có ý nghĩa gì.

Trong học phần `RUNTIME_NETWORK_ENGINE_NETTY`, hiểu ranh giới này là nền tảng để xây dựng client/server bất đồng bộ với `Channel`, `EventLoop`, pipeline handler, codec, TCP/UDP; đồng thời biết khi nào cần xử lý `ByteBuf`, reference counting, backpressure, TLS và kiểm thử bằng `EmbeddedChannel`.

```mermaid
flowchart TB
    A["Ứng dụng Java<br/>giao thức, xác thực, nghiệp vụ, dữ liệu"] 
    N["Netty (chạy trong JVM)<br/>Bootstrap · Channel · EventLoop · Pipeline · ByteBuf"]
    J["JVM và Java API<br/>threads · heap/direct memory · Java NIO · SSLEngine"]
    T["Giao diện transport<br/>Java NIO hoặc native transport của Netty"]
    K["Kernel hệ điều hành<br/>socket · TCP/UDP · send/receive buffers · mạng"]
    H["NIC và mạng vật lý/ảo<br/>client ↔ server"]
    A <--> N
    N <--> T
    T <--> J
    T <--> K
    K <--> H
```

Sơ đồ thể hiện **quan hệ trách nhiệm**, không phải một chuỗi lời gọi cố định. Với `NioSocketChannel`, Netty dùng Java NIO. Với transport native như epoll trên Linux hoặc kqueue trên hệ điều hành hỗ trợ, Netty có thể truy cập cơ chế I/O của hệ điều hành qua mã native. Cả hai cách vẫn chạy trong tiến trình JVM, cùng sử dụng socket do kernel quản lý.

## 2. Mỗi tầng làm gì và không làm gì?

| Tầng | Chịu trách nhiệm chính | Ví dụ cụ thể |
| --- | --- | --- |
| Ứng dụng | Định nghĩa giao thức, xử lý nghiệp vụ, xác thực, chính sách timeout và giới hạn | Bản tin `LOGIN`, `PING`, tính toán giá, lưu database |
| Netty | Đăng ký/xử lý kênh I/O, điều phối sự kiện, pipeline, codec, bộ đệm, callback khi ghi hoàn tất | `ServerBootstrap`, `ChannelHandler`, `ByteBuf`, `ChannelFuture` |
| JVM | Thực thi mã Java, cung cấp luồng, heap, GC, class loading, giao diện NIO và các thư viện bảo mật | `Thread`, `Selector`, `ByteBuffer`, `SSLEngine` |
| Kernel hệ điều hành | Cấp phát socket, định tuyến gói, quản lý TCP/UDP, bộ đệm socket, kiểm soát tắc nghẽn, tương tác NIC | `bind`, `listen`, `accept`, `recv`, `send`; TCP retransmission |
| Hạ tầng mạng | Chuyển gói qua card mạng, switch, router, firewall, đường truyền | Mất gói, trễ mạng, MTU, giới hạn băng thông |

Ba kết luận thực tế:

1. **Netty không thay thế hệ điều hành:** TCP, UDP, cổng mạng và socket vẫn thuộc phạm vi kernel. Netty cung cấp mô hình lập trình để dùng các chức năng đó.
2. **Netty không thay thế JVM:** handler và phần lớn framework thực thi bằng Java, chịu tác động từ GC, số lượng luồng, CPU và bộ nhớ tiến trình.
3. **Netty không thay thế thiết kế ứng dụng:** framework không biết đâu là một yêu cầu hợp lệ, khi nào nên từ chối tải, hay một ACK nghiệp vụ phải có ý nghĩa gì.

### Phân biệt transport và giao thức ứng dụng

- **TCP** do hệ điều hành triển khai để cung cấp **dòng byte có thứ tự, đáng tin cậy trong phạm vi kết nối**. Netty đọc/ghi dòng byte đó thông qua channel; ứng dụng phải tự xác định ranh giới bản tin bằng codec, dấu phân cách hoặc trường độ dài.
- **UDP** vận chuyển các datagram, giữ ranh giới từng datagram nhưng không mặc định bảo đảm giao hàng, thứ tự hoặc chống trùng lặp. Với Netty, `DatagramChannel` và `DatagramPacket` phục vụ mô hình này; ứng dụng phải tự chọn chính sách bảo đảm cần thiết.
- **HTTP, WebSocket, MQTT hay giao thức nhị phân riêng** nằm cao hơn transport. Netty có các codec cho một số giao thức phổ biến, nhưng việc ứng dụng có hỗ trợ hay xử lý đúng giao thức nào phụ thuộc cấu hình pipeline và logic.

Ví dụ: server Netty chỉ có `StringDecoder` và handler echo sẽ không trở thành HTTP server dù cùng chạy trên TCP. Muốn xử lý HTTP phải dùng HTTP codec và handler phù hợp.

## 3. JVM: môi trường sống của Netty

### 3.1. Luồng Java và `EventLoop`

Khi dùng Netty với `NioEventLoopGroup`, các event loop được thực thi bằng những luồng Java. JVM tổ chức và thực thi các luồng đó trên tài nguyên CPU do hệ điều hành lập lịch. Một `EventLoop` có thể phục vụ nhiều `Channel`; mỗi channel đã đăng ký thường gắn với một event loop trong vòng đời của lần đăng ký ấy.

```text
JVM process
├── Boss EventLoop (ví dụ: nhận kết nối TCP)
├── Worker EventLoop #1 ── Channel A, Channel C, ...
├── Worker EventLoop #2 ── Channel B, Channel D, ...
└── Các luồng khác: GC, tác vụ ứng dụng, thread pool riêng, ...
```

Vì mỗi worker có thể xử lý nhiều kết nối, Netty không đòi hỏi một luồng riêng cho mỗi socket. Tuy nhiên, một handler chạy chậm trên worker #1 cũng có thể trì hoãn xử lý cho các channel khác do worker #1 quản lý. `EventLoop` là **đơn vị điều phối sự kiện I/O**, không phải một luồng chuyên dụng cho từng request.

**Ví dụ cần tránh trong handler:**

```java
@Override
protected void channelRead0(ChannelHandlerContext ctx, Request request) {
    // Ví dụ phản diện: truy vấn JDBC đồng bộ trong event loop.
    Order order = jdbcRepository.loadOrder(request.orderId());
    ctx.writeAndFlush(toResponse(order));
}
```

Nếu truy vấn mất 500 ms, các sự kiện I/O khác trên cùng event loop có thể bị trì hoãn trong khoảng thời gian đó. Với tác vụ chặn, có thể dùng executor riêng hoặc giải pháp bất đồng bộ; khi lấy được kết quả, phối hợp trở lại đúng luồng/ngữ cảnh của channel. Tác vụ nặng CPU cũng cần được giới hạn và phân bổ tài nguyên, tránh để event loop gánh toàn bộ công việc.

### 3.2. Heap, direct memory và `ByteBuf`

Netty chạy trong JVM nhưng dữ liệu mạng không nhất thiết luôn nằm trên Java heap. Có thể phân biệt ba vùng bộ nhớ:

| Vùng | Ai quản lý chính? | Ví dụ và tác động |
| --- | --- | --- |
| Java heap | JVM và garbage collector | Đối tượng nghiệp vụ, `String`, heap `ByteBuf` |
| Direct/native memory của tiến trình | JVM/native allocator và cơ chế quản lý của thư viện; Netty có allocator và reference counting | Direct `ByteBuf`, pooled buffers; không được đánh đồng với dung lượng heap |
| Kernel socket buffers | Hệ điều hành | Byte đang chờ đọc từ socket hoặc chờ được truyền qua TCP |

`ByteBuf` là kiểu bộ đệm của Netty, có `readerIndex`/`writerIndex`, thao tác đọc ghi nhị phân và các dạng heap/direct. Dùng direct buffer có thể giảm một số lần sao chép giữa vùng nhớ Java heap và I/O native, nhưng **không có nghĩa mọi đường truyền là zero-copy**.

Nhiều `ByteBuf` được **reference-counted**. Đối tượng Java có thể còn tồn tại trong heap trong khi vùng nhớ native liên quan cần được trả lại allocator theo cơ chế `retain()`/`release()`. Nếu giữ buffer sau khi handler tự giải phóng nó, có thể gặp lỗi truy cập bộ nhớ đã giải phóng; nếu quên release buffer thuộc trách nhiệm của mình, bộ nhớ tiến trình có thể tăng dần. Quyền sở hữu buffer quan trọng hơn việc chỉ dựa vào GC.

### 3.3. Các giới hạn JVM vẫn ảnh hưởng đến Netty

Kích thước heap, direct memory, tốc độ cấp phát, GC pause, số luồng, CPU và mức sử dụng native memory có thể giới hạn thông lượng hoặc làm tăng độ trễ. Khi một server Netty chậm, cần xem cả **JVM metrics** lẫn **Netty metrics**; đổi số lượng event loop không thể tự chữa các vấn đề về GC, CPU bão hòa hoặc tác vụ chặn.

## 4. Hệ điều hành: socket, TCP/UDP và tín hiệu sẵn sàng I/O

### 4.1. Từ server socket tới kết nối TCP

Một TCP server điển hình thực hiện:

1. Tạo socket lắng nghe, `bind` vào địa chỉ/cổng và `listen` với giới hạn hàng đợi thích hợp.
2. Kernel xử lý các bước thiết lập kết nối TCP, lưu trạng thái kết nối và chuyển kết nối đã sẵn sàng cho chương trình chấp nhận.
3. Netty nhận kết nối mới qua server channel, tạo/đăng ký một channel cho socket phía client và giao nó cho một worker event loop.
4. Khi có dữ liệu sẵn sàng, worker đọc byte, chuyển sự kiện qua `ChannelPipeline` để decoder/handler xử lý.
5. Khi ứng dụng ghi phản hồi, Netty tạo tác vụ I/O; kernel tiếp tục chịu trách nhiệm truyền dữ liệu qua TCP.

Kernel quyết định các thao tác như TCP retransmission, congestion control, socket send/receive buffers và điều phối gói qua NIC. Netty không tự bảo đảm rằng gói đã đến peer chỉ vì một phương thức ghi trả về thành công.

### 4.2. “Non-blocking I/O” nghĩa là gì?

Trong mô hình NIO, `Selector` thông báo những kênh **có khả năng thực hiện thao tác I/O** mà không phải chờ dữ liệu như ở blocking `read()`. Trên hệ điều hành phù hợp, cơ chế bên dưới có thể dựa vào epoll, kqueue hoặc cơ chế polling tương đương.

- Chế độ **blocking**: một thao tác đọc có thể chờ đến khi dữ liệu tới.
- Chế độ **non-blocking**: đọc/ghi có thể xử lý ngay phần dữ liệu đang sẵn có; nếu chưa thể hoàn tất, chương trình tiếp tục khi có sự kiện phù hợp.
- **Bất đồng bộ theo API Netty**: các thao tác như `connect()`, `bind()`, `writeAndFlush()` trả về `ChannelFuture` hoặc gọi callback về sau thay vì bắt buộc chờ ngay.

Cần phân biệt ba điểm: `Selector.select()` **có thể chờ các sự kiện I/O một cách hợp lý** khi chưa có việc để làm; điều cần tránh là một handler chặn event loop bởi công việc ứng dụng. “Writable” báo khả năng tiến hành ghi, **không phải cam kết phía nhận đã đọc xong**. “Readable” cũng **không bảo đảm đã có đủ một bản tin ứng dụng**.

### 4.3. Java NIO transport và native transport

| Lựa chọn | Cách Netty tiếp cận I/O | Khi nào cân nhắc |
| --- | --- | --- |
| Java NIO, ví dụ `NioSocketChannel` / `NioServerSocketChannel` | Qua API `java.nio.channels`, phù hợp nhiều hệ điều hành có JVM hỗ trợ | Mặc định dễ triển khai, dễ di chuyển giữa môi trường |
| Netty native epoll (Linux) | Transport native dùng khả năng epoll của Linux, yêu cầu thành phần native phù hợp | Khi triển khai Linux và cần tính năng/hiệu năng cụ thể |
| Netty native kqueue (hệ điều hành hỗ trợ) | Transport native sử dụng kqueue trên các nền tảng có hỗ trợ | Khi triển khai trên nền tảng tương ứng |

**Không phải cứ chọn epoll/kqueue là chắc chắn nhanh hơn.** Java NIO trên Linux cũng có thể được JDK triển khai bằng epoll ở tầng dưới. Native transport là một lựa chọn khác về API, tính năng và chi phí tích hợp; cần đo trên workload và môi trường thật. Mỗi transport phải dùng các loại `EventLoopGroup` và `Channel` tương thích với nhau.

## 5. Theo dõi một bản tin từ NIC đến handler rồi quay lại

Giả sử client gửi frame TCP chứa hai trường: độ dài và nội dung `PING`. Server giải mã rồi trả `PONG`.

```mermaid
sequenceDiagram
    participant C as Client
    participant K as Kernel server
    participant E as Netty EventLoop trong JVM
    participant P as ChannelPipeline / Decoder
    participant A as Handler ứng dụng
    C->>K: Gói TCP chứa byte dữ liệu
    K-->>E: Socket sẵn sàng đọc
    E->>K: Đọc các byte đang sẵn có
    K-->>E: Byte dữ liệu
    E->>P: channelRead(ByteBuf)
    Note over P: Decoder ghép/cắt thành frame
    P->>A: Message PING đã giải mã
    A->>P: writeAndFlush(PONG)
    P->>E: Dữ liệu đã được encode
    E->>K: Gửi byte tới socket
    K-->>C: Truyền TCP qua mạng
```

**Giải thích những điểm dễ nhầm:**

- Gói TCP không đồng nhất với bản tin ứng dụng. Có thể phải đọc nhiều lần mới đủ một frame; một lần đọc cũng có thể chứa nhiều frame. Decoder phải xử lý được cả hai tình huống.
- `ChannelPipeline` ở đây gồm phần decoder inbound và encoder outbound. Các sự kiện inbound/outbound đi theo hướng tương ứng trong pipeline; hình trên minh họa luồng logic, không biểu thị chính xác mọi bước dispatch nội bộ.
- `writeAndFlush()` có thể hoàn thành ở phía Netty/kernel trước khi ứng dụng client xử lý bản tin. Nếu giao thức cần xác nhận xử lý thành công, phải định nghĩa **ACK ở tầng ứng dụng** thay vì suy ra từ kết quả ghi socket.
- Khi kết nối đóng, ứng dụng cần hoàn tất việc dọn dẹp channel, task liên quan và những buffer mình đang sở hữu.

## 6. Ví dụ: một cấu hình Netty chạm tới cả ba tầng

Đây là server TCP trả về một dòng `ACK: ...` cho mỗi dòng client gửi. Nó dùng Java NIO, thiết lập một số tùy chọn socket của kernel và một ngưỡng quản lý hàng đợi ghi của Netty. Ví dụ sử dụng API Netty 4.x; dependency cần có các module Netty tương ứng.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.WriteBufferWaterMark;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;

public final class LayeredNettyServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)

                // Tùy chọn cho socket lắng nghe: liên quan kernel.
                .option(ChannelOption.SO_BACKLOG, 256)

                // Tùy chọn cho socket của từng client: liên quan kernel.
                .childOption(ChannelOption.SO_KEEPALIVE, true)
                .childOption(ChannelOption.TCP_NODELAY, true)

                // Ngưỡng queue ghi phía Netty, KHÔNG phải SO_SNDBUF của kernel.
                .childOption(
                    ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
                )
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline().addLast(
                            new LineBasedFrameDecoder(4096),
                            new StringDecoder(StandardCharsets.UTF_8),
                            new StringEncoder(StandardCharsets.UTF_8),
                            new SimpleChannelInboundHandler<String>() {
                                @Override
                                protected void channelRead0(
                                        ChannelHandlerContext ctx, String line) {
                                    ctx.writeAndFlush("ACK: " + line + "\n")
                                       .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                                }

                                @Override
                                public void exceptionCaught(
                                        ChannelHandlerContext ctx, Throwable cause) {
                                    cause.printStackTrace();
                                    ctx.close();
                                }
                            }
                        );
                    }
                });

            Channel server = bootstrap.bind(9000).sync().channel();
            System.out.println("Listening on 9000");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully();
            workers.shutdownGracefully();
        }
    }
}
```

Những dòng trong ví dụ tương ứng với các tầng:

| Cấu hình | Tầng chịu tác động | Ý nghĩa |
| --- | --- | --- |
| `new NioEventLoopGroup(...)` | Netty + JVM | Tạo các event loop được thực thi bằng luồng Java |
| `NioServerSocketChannel.class` | Netty + Java NIO + kernel | Chọn cách mở và quản lý TCP server socket |
| `.option(SO_BACKLOG, 256)` | Kernel, trên socket lắng nghe | Gợi ý giới hạn hàng đợi kết nối chờ được accept; hệ điều hành có thể giới hạn hoặc điều chỉnh giá trị |
| `.childOption(SO_KEEPALIVE, true)` | Kernel, trên socket client | Bật TCP keepalive theo chính sách/timing hệ điều hành; không thay thế heartbeat của ứng dụng |
| `.childOption(TCP_NODELAY, true)` | Kernel, trên socket client | Tắt thuật toán Nagle cho TCP; cân nhắc tác động đến số gói và độ trễ |
| `WRITE_BUFFER_WATER_MARK` | Netty | Xác định ngưỡng khả năng ghi của channel dựa trên dữ liệu ghi đang chờ phía Netty |
| `LineBasedFrameDecoder` | Netty + giao thức ứng dụng | Tách dòng byte TCP thành các bản tin có giới hạn độ dài |
| `SimpleChannelInboundHandler<String>` | Ứng dụng | Quy định nghiệp vụ phản hồi `ACK: ...` |

**Lưu ý về thực thi:** hai lời gọi `.sync()` nằm trong `main` để điều khiển vòng đời server, không nằm trong handler xử lý I/O. Không đưa `sync()`, `await()`, `Thread.sleep()` hay JDBC đồng bộ vào handler event loop.

Có thể mở kết nối TCP tới `127.0.0.1:9000` bằng một client gửi dòng (ví dụ `nc 127.0.0.1 9000` nếu đã cài `netcat`), nhập `hello` và Enter; phản hồi dự kiến là `ACK: hello`. `LineBasedFrameDecoder` giúp không phụ thuộc vào số lần TCP chia/gom byte khi đọc.

## 7. Backpressure: nơi hàng đợi Netty gặp hàng đợi kernel

Khi ứng dụng tạo dữ liệu nhanh hơn tốc độ client nhận, byte có thể tích tụ ở nhiều vị trí:

```text
Ứng dụng tạo response
   │
   ▼
Queue / task do ứng dụng tự giữ
   │
   ▼
Pending outbound bytes của Netty ── isWritable(), watermarks
   │
   ▼
Socket send buffer của kernel ────── SO_SNDBUF, TCP flow/congestion control
   │
   ▼
Mạng ──────────────────────────────── băng thông, RTT, mất gói
   │
   ▼
Client và tốc độ xử lý phía nhận
```

Nếu gọi `writeAndFlush()` liên tục mà client đọc chậm, Netty có thể giữ nhiều dữ liệu đang chờ ghi. Khi số byte ghi chờ vượt ngưỡng cao, `channel.isWritable()` có thể trở thành `false`; khi giảm xuống dưới ngưỡng thấp, channel có thể trở lại writable. Tín hiệu này **không tự động làm ứng dụng ngừng sinh dữ liệu**. Handler hoặc hệ thống ở phía trước phải quyết định tạm dừng sản xuất, giới hạn queue, hạ tốc độ hoặc từ chối công việc.

Các giới hạn có phạm vi khác nhau:

- `SO_SNDBUF` / `SO_RCVBUF` là cấu hình **socket buffers của kernel**; kích thước hiệu dụng có thể chịu chính sách hệ điều hành.
- `WRITE_BUFFER_WATER_MARK` là ngưỡng cho **dữ liệu ghi đang chờ phía Netty**, không phải kích thước TCP send buffer.
- `AUTO_READ` (nếu được ứng dụng điều khiển) ảnh hưởng việc Netty tự tiếp tục đọc, nhưng không xóa byte đã nhận trong kernel và không thay thế điều tiết ở phía tạo dữ liệu.
- **TCP flow control/congestion control** giúp điều tiết truyền ở tầng transport, nhưng không biết giới hạn hàng đợi hoặc chi phí xử lý ở tầng nghiệp vụ.

Một hệ thống cần backpressure từ đầu vào tới đầu ra. Ví dụ gateway nhận log từ thiết bị, đưa vào hàng đợi xử lý và trả ACK: nếu dịch vụ lưu log chậm, không thể chỉ quan sát `SO_SNDBUF`; phải giới hạn lượng message đang chờ lưu và xác định rõ ACK được gửi khi **nhận byte**, khi **ghi queue** hay khi **lưu bền vững**.

## 8. TLS: mã hóa nằm ở đâu?

Đối với một Netty TCP server dùng TLS, thông thường `SslHandler` nằm gần phía đầu của pipeline, nhận các byte mã hóa từ socket và giải mã trước khi handler giao thức ứng dụng xử lý. Khi gửi, dữ liệu ứng dụng được mã hóa trước khi chuyển tới tầng socket.

```text
Ứng dụng:    [Request/Response, xác thực, nghiệp vụ]
                        ↕
Netty:       [Codec và handler ứng dụng]
                        ↕
Netty/TLS:   [SslHandler + TLS engine]
                        ↕
Kernel:      [TCP socket, truyền ciphertext]
                        ↕
Mạng:        [Dữ liệu TLS đã mã hóa]
```

TLS engine có thể dựa trên `SSLEngine` của JDK hoặc provider native tương thích theo cấu hình và dependency. Điều này cho thấy không phải toàn bộ mã hóa do kernel TCP thực hiện. TLS bảo vệ đường truyền theo cấu hình và cơ chế xác thực tương ứng; **phân quyền người dùng, giới hạn thông điệp và kiểm tra nghiệp vụ vẫn là trách nhiệm ứng dụng**.

Với UDP, không mặc nhiên áp dụng `SslHandler` cho TLS qua TCP; bảo vệ datagram cần giao thức và giải pháp tương ứng, chẳng hạn DTLS nếu hệ thống chọn sử dụng.

## 9. Sự cố ở tầng nào thì quan sát ở tầng đó

| Triệu chứng | Kiểm tra ở đâu trước | Dấu hiệu cần phân tích |
| --- | --- | --- |
| Kết nối mới thường xuyên timeout | Mạng, firewall, kernel socket, backlog, tài nguyên server | SYN/connect latency, lỗi bind/accept, giới hạn socket/file descriptor |
| Server có kết nối nhưng xử lý phản hồi chậm | Event loop, CPU, code handler | Tác vụ chặn event loop, xử lý CPU nặng, hàng đợi task |
| JVM tăng bộ nhớ ngoài heap | Allocator/ByteBuf, direct memory, kernel buffers | Retained buffer không release, pooled memory, nhiều kết nối |
| Ghi ngày càng chậm khi client yếu | Netty outbound queue, kernel TCP send queue, tốc độ client | `isWritable=false`, lượng byte pending, số message chờ |
| Đọc sai hoặc dính nhiều message TCP | Codec/framing ứng dụng | Decoder giả định mỗi lần đọc là một message |
| Client báo đã gửi nhưng nghiệp vụ không cập nhật | Ứng dụng, queue, lưu trữ, protocol ACK | ACK được gửi ở thời điểm nào, retry/dedup, lỗi database |
| Chỉ lỗi trên một hệ điều hành | Transport/JDK/native dependency | Mismatch event loop/channel, version/architecture native, cấu hình socket |

**Phân biệt cách kiểm thử:**

- `EmbeddedChannel` phù hợp kiểm tra hành vi handler, encoder/decoder, reference counting và logic của pipeline trong bộ nhớ JVM; nó **không** mô phỏng đầy đủ kernel socket hay mạng thật.
- Kiểm thử tích hợp qua TCP/UDP thật giúp xác nhận bind/connect, timeout, framing khi byte đến từng phần, TLS và đóng kết nối.
- Kiểm thử tải cùng quan sát CPU, GC, direct memory, event loop latency, số kết nối và hàng đợi cho thấy giới hạn hệ thống ở đâu.

Khi điều tra, nên nối dấu vết xuyên tầng bằng connection ID, request ID, timestamp và chỉ số latency; đừng kết luận “Netty chậm” trước khi biết thời gian đang tiêu ở JVM, event loop, kernel, mạng hay dịch vụ nghiệp vụ.

## 10. Hai tình huống để áp dụng tư duy theo tầng

### Tình huống A: 20.000 thiết bị duy trì TCP lâu dài

Nhiều thiết bị giữ kết nối mở nhưng ít gửi dữ liệu. Netty cho phép dùng một số event loop để theo dõi các channel mà không phải cấp một luồng chặn cho từng thiết bị. Dù vậy, **kernel** vẫn phải giữ trạng thái socket và bộ đệm, **JVM/Netty** vẫn giữ các đối tượng channel/pipeline và có chi phí bộ nhớ, còn **ứng dụng** phải quy định thời gian idle, heartbeat, thông điệp tối đa và quy trình reconnect.

Nếu tất cả thiết bị đồng thời gửi bản tin sau khi kết nối lại, điểm nghẽn có thể chuyển từ số socket sang CPU giải mã, database hoặc queue nghiệp vụ. Khi đó, tăng số worker event loop chưa chắc tăng thông lượng cuối cùng.

### Tình huống B: gửi phản hồi nhanh nhưng client vẫn nhận trễ

Server gọi `ctx.writeAndFlush(response)` nhanh; client ở đường mạng chậm hoặc đang xử lý nặng. Khi ấy cần phân biệt:

- `ChannelFuture` cho biết tiến trình ghi phía Netty hoàn thành hay gặp lỗi, **không xác nhận ứng dụng client đã xử lý response**.
- Netty outbound buffer có thể tích tụ khi socket không ghi kịp.
- Kernel còn quản lý TCP buffers, cửa sổ nhận và truyền lại nếu mất gói.
- Nếu nghiệp vụ yêu cầu “đã thực sự xử lý”, giao thức phải có ACK riêng từ client.

Giải pháp thường phải phối hợp giới hạn pending messages, cơ chế retry/idempotency, watermark, timeout và đo lường toàn tuyến.

## 11. Câu hỏi ôn tập và bài thực hành

1. Vì sao `EventLoop` thuộc Netty nhưng vẫn bị ảnh hưởng bởi GC và CPU của JVM?
2. Khi `ChannelFuture` của `writeAndFlush()` thành công, những điều gì **chưa thể** kết luận về client?
3. Sự khác biệt giữa `WRITE_BUFFER_WATER_MARK` và `SO_SNDBUF` nằm ở đâu?
4. Vì sao `EmbeddedChannel` có thể kiểm thử decoder tốt nhưng chưa đủ để xác nhận vấn đề backlog TCP?
5. Trong một hệ thống có nhiều socket idle, bộ nhớ của kernel, JVM heap và direct memory được dùng vào các mục đích khác nhau như thế nào?
6. Vì sao việc tắt Nagle bằng `TCP_NODELAY` không thể giải quyết lỗi logic ghép/tách frame TCP?

**Bài thực hành gợi ý:** chạy server ví dụ, gửi nhiều dòng liên tiếp và xác nhận từng dòng nhận một `ACK`. Sau đó viết `EmbeddedChannel` test cho `LineBasedFrameDecoder` với input bị chia nhỏ thành nhiều lần ghi. Cuối cùng, mô phỏng client đọc chậm và quan sát `channel.isWritable()`/outbound pending bytes; phân biệt hiện tượng đó với queue trong ứng dụng và socket send buffer của kernel.

## 12. Các nguyên tắc cần ghi nhớ

Netty ở **giữa ứng dụng và I/O của hệ thống**, cung cấp kiến trúc sự kiện, pipeline, codec và bộ đệm cho client/server Java bất đồng bộ. JVM chịu trách nhiệm môi trường thực thi, luồng và bộ nhớ; kernel chịu trách nhiệm socket, TCP/UDP và truyền dữ liệu; ứng dụng chịu trách nhiệm định nghĩa giao thức và xử lý nghiệp vụ.

Hiểu ranh giới này giúp chọn đúng công cụ xử lý sự cố: dùng codec để khắc phục framing, offload tác vụ blocking để bảo vệ `EventLoop`, quản lý `ByteBuf` đúng quyền sở hữu, dùng backpressure để giới hạn hàng đợi, cấu hình TLS ở vị trí phù hợp, và kiểm thử cả pipeline lẫn kết nối thật trước khi vận hành ở tải lớn.
