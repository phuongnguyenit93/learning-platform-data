# Bộ đệm gửi nhận của hệ điều hành

> **Chương:** Nền tảng mạng  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — xây dựng client/server mạng bất đồng bộ với Netty, hiểu Channel, EventLoop, pipeline/handler, codec, TCP/UDP; quản lý ByteBuf, reference counting, backpressure, TLS, kiểm thử EmbeddedChannel và tránh chặn EventLoop.

Khi triển khai Netty, một câu hỏi thường gặp là: **“Tôi đã gọi `writeAndFlush()` rồi, vì sao client vẫn nhận chậm, và dữ liệu đang nằm ở đâu?”** Để trả lời chính xác, cần phân biệt **bộ đệm socket của hệ điều hành**, **bộ đệm/hàng đợi của Netty** và **bộ đệm của chính ứng dụng**. Chúng liên quan với nhau nhưng thuộc các tầng khác nhau, có cơ chế giới hạn và tín hiệu áp lực khác nhau.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích chức năng của **TCP send buffer** và **TCP receive buffer** ở cả hai đầu kết nối.
2. Theo dõi đường đi của byte từ `ByteBuf` của ứng dụng qua Netty đến bộ đệm kernel, mạng và ứng dụng nhận.
3. Phân biệt `SO_SNDBUF`, `SO_RCVBUF` với `WRITE_BUFFER_WATER_MARK` và `Channel.isWritable()` trong Netty.
4. Giải thích vì sao TCP cần **flow control**, **congestion control** và vì sao `writeAndFlush()` thành công chưa có nghĩa bên nhận đã xử lý dữ liệu.
5. Nhận diện dấu hiệu **slow consumer**, **backpressure** và chọn cách quan sát/tuning có căn cứ.
6. Nắm giới hạn của mô hình khi chuyển sang UDP, TLS hoặc dùng `EmbeddedChannel` để kiểm thử.

## 2. Bộ đệm gửi và nhận nằm ở đâu?

Với một kết nối TCP giữa tiến trình A và B, **mỗi phía có bộ đệm gửi và bộ đệm nhận riêng**. Hãy xét A gửi dữ liệu đến B:

```mermaid
flowchart LR
    subgraph A["Máy A — bên gửi"]
        A1["Ứng dụng / Netty ByteBuf"]
        A2["Netty outbound queue"]
        A3["Kernel TCP send buffer"]
        A1 --> A2 --> A3
    end
    A3 --> N["Mạng TCP"]
    subgraph B["Máy B — bên nhận"]
        B1["Kernel TCP receive buffer"]
        B2["Netty inbound ByteBuf"]
        B3["Pipeline / ứng dụng"]
        B1 --> B2 --> B3
    end
    N --> B1
```

Mũi tên trên mô tả **luồng dữ liệu ứng dụng**. TCP còn truyền thông tin xác nhận (ACK), cửa sổ nhận và các thông tin điều khiển theo chiều ngược lại. Nếu B gửi phản hồi cho A, hướng dữ liệu đảo lại: **send buffer của B** → mạng → **receive buffer của A**.

Cần ghi nhớ hai điều:

- TCP là **luồng byte có thứ tự**, không bảo toàn ranh giới giữa những lần gọi `write`, gói mạng, lần gọi `read` hay lần kích hoạt `channelRead`.
- Bộ đệm socket nằm trong **kernel/hệ điều hành**; `ByteBuf` và hàng đợi outbound của Netty chủ yếu thuộc **bộ nhớ tiến trình/JVM**. Chúng không phải cùng một vùng nhớ.

### Hai loại bộ đệm socket

| Bộ đệm | Nằm ở đâu | Giữ dữ liệu nào | Khi ứng dụng chậm |
| --- | --- | --- | --- |
| **Send buffer** (`SO_SNDBUF`) | Kernel của máy gửi, theo socket | Dữ liệu TCP đang chờ gửi và/hoặc cần giữ để phục vụ xác nhận, truyền lại; cách hạch toán tùy hệ điều hành | Không còn đủ chỗ tiếp nhận dữ liệu mới; ghi non-blocking có thể phải chờ khả năng ghi |
| **Receive buffer** (`SO_RCVBUF`) | Kernel của máy nhận, theo socket | Dữ liệu đã nhận/chờ ứng dụng đọc, cùng phần đệm phục vụ xử lý TCP; chi tiết tùy kernel | Cửa sổ nhận có thể thu hẹp; bên gửi bị hạn chế tốc độ |

**Không nhầm với bộ đệm NIC:** Card mạng, driver, hàng đợi gói ở kernel và socket buffer là những tầng khác nhau. Bài này tập trung vào TCP socket send/receive buffers mà ứng dụng Netty thường liên hệ qua socket options.

### Một ví dụ hai chiều

Client gửi lệnh `GET /items\n` và server trả dữ liệu:

1. Client tạo bytes trong bộ nhớ ứng dụng và gọi ghi.
2. Kernel client tiếp nhận bytes qua TCP send buffer.
3. Kernel server nhận và xếp byte vào TCP receive buffer.
4. Worker EventLoop của server đọc dữ liệu từ socket vào `ByteBuf`, chuyển qua pipeline/decoder.
5. Handler server tạo phản hồi, đưa dữ liệu vào outbound queue Netty và sau đó kernel send buffer của **server**.
6. Kernel client nhận phản hồi vào receive buffer của **client**; ứng dụng client đọc và xử lý.

Mỗi kết nối TCP thường có các bộ đệm socket tương ứng. Một server giữ 10.000 kết nối không có nghĩa mọi bộ đệm đều đã cấp phát đầy đủ đến kích thước tối đa; mức sử dụng bộ nhớ thực tế phụ thuộc kernel, trạng thái kết nối, kích thước đã điều chỉnh và mức dữ liệu đang tồn đọng.

## 3. Send buffer: gọi ghi xong thì byte đi đâu?

Giả sử handler Netty gọi:

```java
ChannelFuture future = ctx.writeAndFlush(response);
future.addListener((ChannelFutureListener) f -> {
    if (!f.isSuccess()) {
        // Ghi log và xử lý lỗi ghi ở đây.
        f.cause().printStackTrace();
    }
});
```

Quá trình có thể gồm nhiều giai đoạn:

1. **Netty outbound:** Thông điệp đi qua outbound handlers, có thể được encoder biến thành `ByteBuf`. Netty đưa các bytes đang chờ gửi vào cơ chế outbound buffer/queue của Channel.
2. **Giao cho kernel:** Transport non-blocking thử ghi dữ liệu vào socket. Kernel có thể tiếp nhận một phần, toàn bộ hoặc tạm thời không nhận thêm; phần chưa ghi phải được Netty duy trì để thử tiếp.
3. **Truyền qua mạng:** TCP quyết định thời điểm và lượng dữ liệu truyền, phụ thuộc cửa sổ nhận của peer, congestion window, trạng thái mạng và cơ chế điều khiển khác.
4. **ACK và truyền lại:** Dữ liệu có thể tiếp tục được kernel giữ để bảo đảm giao hàng theo TCP và truyền lại khi cần.
5. **Ứng dụng nhận:** Sau khi byte vào receive buffer của peer, ứng dụng peer vẫn cần đọc, giải mã và xử lý.

```text
ctx.writeAndFlush(...)
      │
      ▼
[Netty outbound bytes còn chờ]
      │ kernel cho phép ghi
      ▼
[TCP send buffer / dữ liệu TCP chưa được ACK]
      │ truyền các TCP segment
      ▼
[Đường mạng] → [TCP receive buffer phía nhận]
                     │ ứng dụng read
                     ▼
              [Netty pipeline phía nhận]
```

**Điểm mấu chốt:** `ChannelFuture` thành công của thao tác ghi **không phải** một ACK của giao thức ứng dụng. Thông thường, future hoàn tất khi Netty đã xử lý xong thao tác ghi ở phía transport của mình, không bảo đảm peer đã nhận, đọc hoặc lưu bền vững dữ liệu. Khi cần bảo đảm nghiệp vụ, hãy quy định ACK phản hồi ở tầng ứng dụng (ví dụ có request ID, xác nhận tiếp nhận/xử lý).

### `write` và `flush` không giống nhau

- `ctx.write(msg)` chuyển thông điệp qua outbound pipeline và xếp để ghi.
- `ctx.flush()` yêu cầu đẩy các thông điệp đã xếp ra transport.
- `ctx.writeAndFlush(msg)` kết hợp hai thao tác.

`flush` **không ép dữ liệu vượt qua giới hạn tốc độ mạng hoặc cửa sổ TCP**. Nó cũng không đồng nghĩa với “đẩy một gói TCP duy nhất”. Ở tải lớn, flush từng bản ghi nhỏ có thể làm tăng chi phí; gom ghi/flush cần dựa trên mục tiêu độ trễ và thông lượng của giao thức.

## 4. Receive buffer: đã vào máy nhận nhưng ứng dụng chưa đọc

TCP receive buffer cho phép kernel tiếp nhận và sắp xếp dữ liệu ngay cả khi ứng dụng chưa kịp gọi đọc. Netty sau đó nhận thông báo từ transport, đọc dữ liệu sang `ByteBuf` và chuyển vào pipeline.

Giả sử peer gửi 100 KiB trong thời gian ngắn, nhưng ứng dụng nhận chỉ có thể giải mã/xử lý 10 KiB mỗi khoảng thời gian tương ứng:

1. Một phần dữ liệu nằm trong receive buffer.
2. Khi phía nhận không đọc kịp, số byte đang chờ có thể tăng.
3. Khi không còn đủ chỗ, phía nhận thông báo **TCP receive window** nhỏ dần hoặc bằng 0 cho bên gửi.
4. Bên gửi phải giới hạn lượng byte đang truyền chưa được phép; các hàng đợi gửi cũng có thể bắt đầu tích tụ.
5. Khi ứng dụng nhận tiếp tục đọc và cửa sổ mở lại, truyền dữ liệu có thể tiếp tục.

TCP bảo đảm truyền có thứ tự và có cơ chế điều khiển luồng, nhưng **không tự bảo đảm ứng dụng tiêu thụ nhanh**, không biến `channelRead` thành message hoàn chỉnh và không giải quyết mọi hàng đợi phía ứng dụng.

### Vì sao một lần `channelRead` không tương đương một lần `write`?

Các tầng TCP có thể gộp/chia byte theo MSS, cửa sổ, NIC, lịch chạy EventLoop và kích thước vùng nhận. Ví dụ client ghi hai chuỗi `"HELLO"` rồi `"WORLD"`; server có thể đọc:

- `"HELLOWORLD"` trong một lần đọc;
- `"HEL"`, `"LOWO"`, `"RLD"` qua nhiều lần đọc;
- hoặc cách chia khác nhưng vẫn đúng thứ tự byte.

Vì vậy, giao thức ứng dụng phải có **framing** (ví dụ `LineBasedFrameDecoder`, `LengthFieldBasedFrameDecoder`) trước khi handler nghiệp vụ diễn giải dữ liệu.

## 5. Buffer của Netty khác buffer socket của kernel ra sao?

Đường truyền thực tế có thể có **nhiều nơi chứa dữ liệu**:

| Tầng | Ví dụ | Ai kiểm soát | Tín hiệu/giới hạn đáng chú ý |
| --- | --- | --- | --- |
| Ứng dụng | Hàng đợi job, cache, các message chưa phát | Logic nghiệp vụ | Số lượng task, độ dài queue, giới hạn bộ nhớ, timeout |
| Netty outbound | `ChannelOutboundBuffer` và các `ByteBuf` chưa được transport ghi xong | Netty và ứng dụng gửi | `Channel.isWritable()`, `WRITE_BUFFER_WATER_MARK`, lượng byte chờ |
| Kernel TCP send | Socket send buffer | Hệ điều hành/TCP | `SO_SNDBUF`, trạng thái writable của socket, số byte chưa gửi/chưa ACK |
| Kernel TCP receive | Socket receive buffer | Hệ điều hành/TCP | `SO_RCVBUF`, TCP advertised receive window, số byte chờ đọc |
| Netty inbound | `ByteBuf`, bộ đệm tích lũy trong decoder | Netty và handler | Kích thước frame tối đa, `AUTO_READ`, reference counting |
| Ứng dụng nhận | Message đã giải mã, hàng đợi xử lý | Logic nghiệp vụ | Tốc độ consumer, độ sâu queue, deadline |

**`WRITE_BUFFER_WATER_MARK` không phải `SO_SNDBUF`.** Watermark của Netty áp dụng cho số byte pending trong cơ chế outbound của Channel; socket send buffer là không gian kernel. Hai bộ đệm có thể cùng chịu áp lực, nhưng một giá trị `64 KiB` ở Netty không đồng nghĩa kernel chỉ được dùng `64 KiB`.

### `isWritable()` phản ánh điều gì?

Netty có hai ngưỡng outbound:

- **High watermark:** Khi số byte pending vượt ngưỡng cao, Channel có thể chuyển sang `isWritable() == false`.
- **Low watermark:** Khi byte pending giảm xuống dưới ngưỡng thấp, Channel có thể chuyển lại `isWritable() == true`.

Netty phát sự kiện `channelWritabilityChanged` khi trạng thái thay đổi. Đây là **tín hiệu backpressure để ứng dụng dừng/tiếp tục tạo thêm bytes**, không phải chứng chỉ rằng peer đã nhận dữ liệu hoặc đảm bảo kernel trống. Một Channel có thể tạm thời writable trong khi mạng đang chậm, vì tín hiệu phụ thuộc backlog đã hình thành và cơ chế tính toán của transport.

Các ngưỡng cao/thấp khác nhau giúp tránh bật/tắt liên tục khi số byte dao động sát một mốc.

## 6. Điều khiển luồng TCP và nghẽn mạng khác nhau ở điểm nào?

Dữ liệu TCP được gửi chịu ít nhất hai giới hạn quan trọng:

1. **Flow control (điều khiển luồng):** Bên nhận quảng bá **receive window (rwnd)**, phản ánh lượng dữ liệu bên nhận sẵn sàng tiếp nhận. Mục tiêu là không làm tràn phía nhận.
2. **Congestion control (điều khiển tắc nghẽn):** Bên gửi quản lý **congestion window (cwnd)** theo tín hiệu trạng thái mạng. Mục tiêu là không làm nghẽn đường truyền.

Có thể hiểu gần đúng giới hạn dữ liệu đang truyền/chờ ACK tại một thời điểm:

\[
\text{In-flight data} \;\lesssim\; \min(\mathrm{rwnd},\ \mathrm{cwnd})
\]

Đây là mô hình để tư duy, không phải công thức duy nhất quyết định tốc độ ngay lập tức. TCP còn chịu ràng buộc của pacing, RTT, retransmission, tốc độ ứng dụng, bộ đệm và cơ chế cụ thể của hệ điều hành.

Ví dụ:

- **Ứng dụng nhận chậm:** `rwnd` giảm dần, dù đường mạng rất ít lỗi.
- **Đường mạng nghẽn:** `cwnd` có thể giảm dù ứng dụng nhận còn nhiều chỗ.
- **Ứng dụng gửi không tạo đủ dữ liệu:** Không đạt thông lượng mong muốn dù `rwnd` và `cwnd` đều đủ lớn.

Khi phân tích Netty, hãy tách ba vấn đề: **nghẽn mạng**, **nghẽn phía nhận** và **tồn đọng ở ứng dụng/Netty**.

### RTT, bandwidth-delay product và kích thước cửa sổ

Giả sử một kết nối có:

- Băng thông mục tiêu: `100 Mbit/s`.
- RTT: `80 ms`.

Bandwidth-delay product (BDP) xấp xỉ:

\[
\mathrm{BDP} = \frac{100 \times 10^6\ \mathrm{bit/s} \times 0.08\ \mathrm{s}}{8}
= 1{,}000{,}000\ \mathrm{bytes} \approx 0.95\ \mathrm{MiB}.
\]

Để khai thác liên tục tốc độ này trong điều kiện lý tưởng, hệ thống cần khả năng duy trì khoảng **1 MB dữ liệu trên đường truyền**; các giới hạn TCP, cửa sổ nhận và tài nguyên có liên quan phải cho phép mức đó. **Không suy ra rằng cứ đặt `SO_SNDBUF = SO_RCVBUF = 1 MiB` thì đạt 100 Mbit/s**. TCP autotuning, window scaling, congestion control, tổn thất mạng và tốc độ đọc/ghi ứng dụng đều ảnh hưởng kết quả.

## 7. Cấu hình socket buffers trong Netty

Ở Netty TCP với NIO transport, các socket options quen thuộc là:

- `ChannelOption.SO_SNDBUF`: yêu cầu kích thước send buffer của socket.
- `ChannelOption.SO_RCVBUF`: yêu cầu kích thước receive buffer của socket.
- `ChannelOption.WRITE_BUFFER_WATER_MARK`: đặt low/high watermark **cho outbound buffer của Netty**, ở tầng ứng dụng.
- `ChannelOption.AUTO_READ`: quyết định Netty có tự yêu cầu/tiếp tục đọc dữ liệu từ transport hay cần điều khiển thủ công.

Đây là hai bộ tham số **khác tầng**. Với TCP server, nên phân biệt `option(...)` dành cho server/listening channel và `childOption(...)` dành cho các SocketChannel mới được chấp nhận.

### Ví dụ server Netty 4.x: cấu hình và quan sát

Mã dưới đây dùng Java và Netty 4.x, tạo TCP line echo server. Mục tiêu chính là minh họa cấu hình buffer và log trạng thái writable; giao thức vẫn dùng framing theo dòng để không nhầm byte stream thành message.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelDuplexHandler;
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

public final class SocketBufferServer {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                // Các socket TCP con, mỗi kết nối có bộ đệm riêng:
                .childOption(ChannelOption.SO_SNDBUF, 256 * 1024)
                .childOption(ChannelOption.SO_RCVBUF, 256 * 1024)
                // Đây là ngưỡng pending bytes của Netty, không phải kernel:
                .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                    new WriteBufferWaterMark(64 * 1024, 128 * 1024))
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                            .addLast("writability", new WritabilityLogger())
                            .addLast("frame", new LineBasedFrameDecoder(8192))
                            .addLast("decode", new StringDecoder(
                                StandardCharsets.UTF_8))
                            .addLast("encode", new StringEncoder(
                                StandardCharsets.UTF_8))
                            .addLast("echo", new EchoHandler());
                    }
                });

            Channel server = bootstrap.bind(8080).sync().channel();
            System.out.println("Listening on :8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            workers.shutdownGracefully().sync();
        }
    }

    private static final class WritabilityLogger
            extends ChannelDuplexHandler {
        @Override
        public void channelWritabilityChanged(ChannelHandlerContext ctx) {
            Channel ch = ctx.channel();
            System.out.println("writable=" + ch.isWritable()
                + ", bytesBeforeUnwritable=" + ch.bytesBeforeUnwritable()
                + ", bytesBeforeWritable=" + ch.bytesBeforeWritable());
            ctx.fireChannelWritabilityChanged();
        }
    }

    private static final class EchoHandler
            extends SimpleChannelInboundHandler<String> {
        @Override
        protected void channelRead0(ChannelHandlerContext ctx, String line) {
            ctx.writeAndFlush("ACK: " + line + "\n")
               .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

Giải thích:

1. `SO_SNDBUF` và `SO_RCVBUF` trên `childOption` được áp dụng cho các socket kết nối đến server; số thực tế kernel sử dụng/công bố có thể khác số yêu cầu.
2. `WriteBufferWaterMark(64 KiB, 128 KiB)` thiết lập ngưỡng thấp và cao của lượng byte pending **trong Netty**.
3. `WritabilityLogger` nhận `channelWritabilityChanged`, đọc trạng thái và truyền tiếp event bằng `fireChannelWritabilityChanged()`.
4. `EchoHandler` đọc chuỗi đã có ranh giới dòng và ghi phản hồi; việc `writeAndFlush` thành công không nói lên client đã xử lý phản hồi.
5. `bind(...).sync()` và `closeFuture().sync()` ở thread `main`, không nằm trong handler/EventLoop callback. Trong handler không sử dụng `sync()` để chờ I/O.
6. Ứng dụng chỉ phản hồi những dòng ngắn nên **chưa chắc làm vượt watermark**. Muốn quan sát backpressure, cần tạo tải outbound lớn một cách có kiểm soát và giới hạn, đồng thời làm phía nhận đọc chậm.

**Lưu ý vận hành:** Không nên ghi log cho từng biến động ở tải sản xuất nếu việc in log làm chặn EventLoop. Dùng telemetry và tổng hợp số liệu với chi phí thấp; tránh gọi `System.out.println` liên tục trong callback ở môi trường tải cao. Đoạn code trên nhằm mục đích quan sát lúc học.

### Giá trị `SO_SNDBUF`/`SO_RCVBUF` có tuyệt đối không?

Không. Các socket options thường là **giá trị yêu cầu**:

- Kernel có thể áp dụng giới hạn tối thiểu/tối đa hoặc cơ chế TCP buffer autotuning.
- Một số hệ điều hành hạch toán overhead socket khác nhau; trên Linux, giá trị socket buffer đọc lại có thể lớn hơn yêu cầu (thường thấy việc nhân đôi để hạch toán nội bộ).
- Thay đổi hệ thống như giới hạn bộ nhớ mạng, phiên bản kernel hoặc cấu hình TCP có thể thay đổi kết quả.
- Cửa sổ nhận được quảng bá trên TCP không nhất thiết bằng nguyên số byte đã đặt trong `SO_RCVBUF`; còn có phần dành cho overhead và thuật toán điều chỉnh.

Vì vậy, **đọc lại socket option, xem số liệu kernel và đo tải thực tế** trước khi quyết định tăng/giảm buffer. Không có một kích thước tối ưu cho tất cả ứng dụng.

## 8. Backpressure từ kernel lên Netty và nghiệp vụ

Hãy tưởng tượng server gửi báo cáo 50 MB, nhưng client chỉ đọc vài KiB mỗi giây. Có thể xảy ra chuỗi nguyên nhân:

```mermaid
flowchart TB
    A["Client đọc dữ liệu chậm"] --> B["TCP receive buffer của client tích tụ"]
    B --> C["TCP receive window thu nhỏ"]
    C --> D["Server bị giới hạn lượng TCP có thể gửi"]
    D --> E["Kernel send buffer của server chịu áp lực"]
    E --> F["Netty outbound pending bytes tăng"]
    F --> G["Channel.isWritable() chuyển false"]
    G --> H["Ứng dụng phải giảm hoặc dừng nguồn tạo dữ liệu"]
    H --> I["Chờ writable trở lại rồi cấp dữ liệu tiếp"]
```

Đây là **một kịch bản thường gặp**, không phải cam kết rằng các tín hiệu sẽ xuất hiện theo cùng một thời điểm trên mọi OS/transport. Quan trọng là **phải thực sự làm chậm producer khi backpressure xuất hiện**.

### Một chiến lược điều tiết hợp lý

Một producer như file streamer, bộ tạo báo cáo hoặc client nhận dữ liệu từ upstream nên:

1. **Chia dữ liệu thành các chunk có giới hạn**, không tạo trước hàng nghìn `ByteBuf` rồi ghi tất cả.
2. **Kiểm tra `channel.isWritable()` trước khi sản xuất đợt tiếp theo**; khi chuyển sang `false`, tạm dừng nguồn dữ liệu.
3. **Lắng nghe `channelWritabilityChanged`** để tiếp tục khi Channel writable. Khi tiếp tục, phát theo đợt giới hạn để không giữ EventLoop trong vòng lặp dài.
4. **Giới hạn cả queue do ứng dụng tự quản lý**. Watermark của Netty không tự giới hạn bất kỳ `Queue` nào khác.
5. **Xử lý client đóng/ghi thất bại, timeout và hủy tác vụ** để release các buffer còn thuộc quyền sở hữu ứng dụng.

Ý tưởng ở dạng mã giả (giả định `producer` hỗ trợ `pause()`/`resumeBoundedBatch()`):

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        producer.resumeBoundedBatch(); // Ghi một đợt hữu hạn, rồi nhường EventLoop
    } else {
        producer.pause();
    }
    ctx.fireChannelWritabilityChanged();
}
```

Khi khởi động producer phải xét trạng thái writable hiện tại, vì không có nghĩa lúc nào cũng có một event chuyển trạng thái ban đầu. Callback khôi phục không được tạo vòng gọi đệ quy không kiểm soát; cần lập lịch đợt tiếp theo phù hợp và giữ giới hạn số byte phát một lần.

### `AUTO_READ` có giúp giải quyết receive pressure?

`AUTO_READ` điều khiển Netty có tiếp tục đọc dữ liệu từ transport và đưa vào pipeline hay không. Nếu chủ động đặt `AUTO_READ = false`, byte từ mạng **vẫn có thể tiếp tục tới receive buffer của kernel** cho đến khi cửa sổ TCP hạn chế bên gửi; dữ liệu đã nằm trong pipeline cũng không tự biến mất.

Giảm đọc đôi khi là cách chuyển áp lực từ queue ứng dụng về cơ chế flow control của TCP. Tuy nhiên:

- Nếu bên nhận đang giữ các tài nguyên cần một thông điệp khác để giải phóng, dừng đọc có thể dẫn đến **bế tắc ở tầng ứng dụng**.
- Dừng đọc không giải quyết lỗi giữ quá nhiều `ByteBuf` của ứng dụng.
- Cần có cơ chế bật lại `AUTO_READ` hoặc gọi `channel.read()` khi consumer sẵn sàng.

Không được bật/tắt `AUTO_READ` hoặc dùng `isWritable()` máy móc mà không hiểu quan hệ request/response của giao thức.

## 9. Quan sát bộ đệm trên máy thật

Để tìm nguyên nhân của độ trễ, chỉ xem tổng bộ nhớ JVM là chưa đủ. Các tín hiệu cần kết hợp gồm:

| Nguồn đo | Chỉ số | Câu hỏi cần trả lời |
| --- | --- | --- |
| Ứng dụng Netty | `isWritable()`, `bytesBeforeUnwritable()`, `bytesBeforeWritable()` | Có tích tụ dữ liệu đang chờ gửi trong Netty không? |
| Ứng dụng Netty | Số message/byte chờ xử lý, thời gian handler, số lượng write thất bại | Producer có tạo quá nhanh hoặc handler bị block không? |
| Kernel TCP | `Recv-Q`, `Send-Q` của socket | Byte bị chờ đọc ở peer hay chờ xử lý gửi/ACK? |
| Kernel TCP | RTT, retransmissions, receive window, throughput | Có dấu hiệu RTT cao, mất gói, giới hạn cửa sổ không? |
| JVM/process | Heap, direct memory, số `ByteBuf`, GC | Có tồn đọng ở Netty hoặc leak/reference counting không? |
| Client | Tốc độ đọc/parse, queue ứng dụng, thời gian xử lý | Client có đang là slow consumer không? |

### Ví dụ quan sát trên Linux

Trên Linux có thể dùng công cụ `ss` (nếu được cài trong môi trường):

```bash
ss -tinm
```

Lệnh liệt kê socket TCP và thông tin mở rộng; có thể lọc theo cổng/kết nối tương ứng khi phân tích thực tế. Trong kết quả:

- `Recv-Q` của TCP socket đã kết nối thường phản ánh dữ liệu kernel đã nhận nhưng ứng dụng chưa lấy ra.
- `Send-Q` thường phản ánh dữ liệu gửi còn chờ được peer xác nhận; cách trình bày phụ thuộc trạng thái socket và phiên bản công cụ.
- `-i` hiển thị thông tin TCP nội bộ như RTT, retransmission hoặc tình trạng đường truyền tùy kernel.
- `-m` hiển thị thông tin bộ nhớ socket khi được hệ thống hỗ trợ.

**Không đánh đồng `Send-Q` với lượng byte pending của Netty.** Kernel có thể đã nhận byte để gửi trong khi Netty giảm queue; hoặc Netty có byte chưa chuyển hết xuống kernel. Cần xem cả hai phía cùng thời gian.

Trên hệ điều hành khác, công cụ và ý nghĩa trường hiển thị có thể khác. Một phép đo đáng tin cậy phải ghi rõ loại kết nối, chiều dữ liệu, thời điểm, tốc độ đọc/ghi và đặc điểm môi trường.

### Quy trình chẩn đoán một trường hợp “server gửi chậm”

1. Xác nhận **handler có bị block EventLoop** hoặc nghẽn queue ứng dụng hay không.
2. Quan sát **Netty outbound pending/writability**. Nếu thường xuyên `false`, giảm nguồn phát và kiểm tra backpressure.
3. Quan sát **send buffer phía server** và **receive buffer phía client**. Nếu phía client đọc chậm, tăng buffer chỉ trì hoãn thời điểm xảy ra áp lực.
4. Kiểm tra **RTT, retransmission và cửa sổ TCP** để phân biệt mạng nghẽn với consumer chậm.
5. Tạo tải kiểm chứng có giới hạn, đổi **một biến mỗi lần** (ví dụ batch/flush, watermark, giới hạn producer hoặc socket option), rồi so sánh thông lượng, độ trễ, bộ nhớ và lỗi.

### Tính toán ngân sách bộ nhớ

Một phép tính thô minh họa rủi ro: nếu 10.000 kết nối đều sử dụng 256 KiB dữ liệu ở **mỗi** hướng buffer, tổng lượng dữ liệu có thể tồn đọng đạt:

\[
10{,}000 \times (256 + 256)\ \mathrm{KiB}
= 5{,}120{,}000\ \mathrm{KiB}
\approx 4.88\ \mathrm{GiB}.
\]

Đây **không phải** lời khẳng định kernel sẽ cấp phát ngay 4,88 GiB khi mở kết nối; bộ nhớ thực còn phụ thuộc kernel, autotuning, mức chiếm dụng, overhead và từng transport. Phép tính giúp thấy vì sao tăng buffer hàng loạt trên server nhiều kết nối cần được đo và giới hạn thận trọng.

## 10. UDP, TLS và các lớp buffering bổ sung

### Với UDP

UDP có **ranh giới datagram** và không có cơ chế ACK/flow control kiểu TCP. UDP socket vẫn có receive/send buffering (`SO_RCVBUF` và `SO_SNDBUF` có thể áp dụng tùy transport và OS). Khi dữ liệu đến nhanh hơn mức xử lý, datagram có thể **bị drop**; không có advertised TCP receive window để tự giảm tốc độ bên gửi.

Trong Netty, `DatagramChannel`/`DatagramPacket` phù hợp cho UDP. Nếu cần độ tin cậy hoặc điều tiết lưu lượng, ứng dụng phải thiết kế cơ chế tương ứng. Không áp dụng nguyên vẹn giả định “dữ liệu sẽ chờ rồi gửi lại nhờ TCP” cho UDP.

### Với TLS

`SslHandler` chuyển dữ liệu application plaintext thành encrypted records và ngược lại. Ngoài buffer ứng dụng, buffer Netty và buffer kernel, TLS có thể cần bộ đệm cho record, handshake và trạng thái giải mã. Vì vậy:

- Số byte ứng dụng ghi **không nhất thiết bằng** số byte thực tế kernel nhận để gửi (do record headers, mã hóa và overhead).
- Handshake chưa hoàn tất có thể khiến dữ liệu ứng dụng còn chờ tại tầng TLS/Netty.
- Khi đo tồn đọng, cần xét nơi đặt `SslHandler` và quá trình chuyển đổi dữ liệu trong pipeline.

Thêm TLS không thay thế yêu cầu backpressure, quản lý `ByteBuf` và tránh block EventLoop.

## 11. Những nhầm lẫn thường gặp

| Hiểu nhầm | Thực tế | Cách làm phù hợp |
| --- | --- | --- |
| `writeAndFlush` hoàn tất nghĩa là client xử lý xong | Future ghi không phải application ACK | Thiết kế thông điệp xác nhận ở protocol khi cần |
| `SO_SNDBUF` và `WRITE_BUFFER_WATER_MARK` là một | Một thuộc kernel, một thuộc outbound Netty | Đo và cấu hình độc lập theo từng tầng |
| Tăng send/receive buffer luôn tăng tốc | Có thể chỉ tăng độ trễ hàng đợi và bộ nhớ | Dựa vào RTT, BDP, số kết nối và thí nghiệm tải |
| TCP gửi một lần thì Netty đọc một message | TCP là luồng byte | Dùng framing/codec đúng giao thức |
| `Channel.isWritable() == true` nghĩa là peer còn chỗ và đã nhận | Đây là tín hiệu khả năng ghi phía Netty | Dùng như backpressure, kết hợp số liệu TCP |
| Đặt `AUTO_READ = false` thì dữ liệu mạng dừng tức thì | Kernel còn có thể nhận bytes đang trên đường | Thiết kế điều tiết và bật đọc lại rõ ràng |
| TCP congestion và receiver flow control giống nhau | `cwnd` và `rwnd` bảo vệ hai vấn đề khác nhau | Đo cả tín hiệu mạng và tốc độ consumer |
| Chỉ cần tăng buffer để xử lý client chậm | Client vẫn chậm; queue chỉ được đẩy sang tầng khác | Pause/resume nguồn dữ liệu, hạn chế queue và timeout |
| UDP có flow control như TCP | UDP không cung cấp cơ chế đó | Xây dựng pacing, thống kê drop nếu cần |

## 12. Thực hành và tự đánh giá

### Bài thực hành A — Quan sát khi client đọc chậm

Sử dụng TCP server Netty ở trên hoặc server có tính năng xuất nhiều dữ liệu. Tạo client thử nghiệm có chủ đích **đọc chậm** và giới hạn tổng lượng dữ liệu phát ra. Ghi nhận qua thời gian:

- Trạng thái `isWritable()` và số lần `channelWritabilityChanged`.
- `Send-Q` phía server và `Recv-Q` phía client (nếu OS hỗ trợ quan sát).
- Số byte mà ứng dụng server đang xếp chờ phát và tốc độ byte client thực đọc.
- Độ trễ phản hồi, tổng direct memory/heap và các lỗi ghi.

Giải thích vì sao `Send-Q` có thể tăng trong khi `isWritable()` vẫn đúng, và vì sao tăng `SO_SNDBUF` chưa chắc cải thiện thời gian client xử lý.

### Bài thực hành B — So sánh cấu hình

Giữ cố định tải và RTT, thử thay đổi **từng tham số**:

1. Không chỉnh socket buffer (để mặc định kernel).
2. Yêu cầu `SO_SNDBUF` và `SO_RCVBUF` lớn hơn.
3. Giữ socket buffer mặc định nhưng thay đổi watermark và batch ghi.
4. Thêm giới hạn queue của producer.

Đo thông lượng, p95/p99 latency, số byte backlog và memory footprint. Kết luận bằng số liệu thực nghiệm; không mặc định cấu hình lớn hơn là tốt hơn.

### Bài thực hành C — Giới hạn kiểm thử EmbeddedChannel

Viết `EmbeddedChannel` test cho handler/codec ở trong ví dụ để kiểm chứng ranh giới dòng và ownership của `ByteBuf`. Sau đó trả lời: **Vì sao test này không chứng minh `SO_RCVBUF` hoặc `SO_SNDBUF` hoạt động như dự kiến?**

Trả lời kỳ vọng: `EmbeddedChannel` là mô hình pipeline trong bộ nhớ, không sở hữu một TCP socket thực với kernel send/receive queues và hành vi TCP/window/ACK thực tế. Muốn xác nhận hành vi socket buffer phải chạy tích hợp với kết nối mạng thật.

### Câu hỏi ôn tập

1. Trên một kết nối TCP, A gửi dữ liệu tới B. Send buffer và receive buffer liên quan nằm ở máy nào?
2. Khi application B không đọc, điều gì có thể xảy ra với `rwnd` và tốc độ gửi của A?
3. `isWritable()` của Netty được thiết kế để bảo vệ phần hàng đợi nào?
4. Hai kết nối cùng thông lượng mục tiêu nhưng RTT khác nhau có yêu cầu về số byte in-flight như nhau không? Vì sao?
5. `AUTO_READ` tác động ở tầng nào; dữ liệu đã vào kernel receive buffer có tự bị xóa không?
6. Nếu kiểm thử qua `EmbeddedChannel` đều PASS, còn những hành vi nào phải kiểm tra ở TCP integration test?

## 13. Ghi nhớ

**Bộ đệm gửi/nhận của hệ điều hành** là những vùng đệm TCP theo socket, giúp kernel tiếp nhận, xếp hàng, truyền và cung cấp byte cho ứng dụng. **Netty `ByteBuf` và outbound queue** ở lớp ứng dụng là những cấu trúc khác. Cửa sổ nhận `rwnd`, giới hạn nghẽn `cwnd`, tốc độ consumer và trạng thái `Channel.isWritable()` quyết định áp lực xuất hiện ở đâu. Để xây dựng hệ thống Netty ổn định, phải hiểu đường đi của dữ liệu, kiểm soát các hàng đợi bằng backpressure, quản lý bộ nhớ của `ByteBuf` và đo thực nghiệm trước khi tuning socket buffers.

