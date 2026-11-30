# Độ trễ, thông lượng và số kết nối đồng thời

## 1. Vì sao phải nhìn cả ba chỉ số?

Khi xây dựng **client/server mạng bất đồng bộ bằng Netty**, một hệ thống có thể mở hàng chục nghìn kết nối mà vẫn trả lời chậm; hoặc phản hồi rất nhanh khi ít tải nhưng sụp hiệu năng khi số yêu cầu tăng. Ba đại lượng **độ trễ (latency)**, **thông lượng (throughput)** và **số kết nối đồng thời (concurrent connections)** mô tả những khía cạnh khác nhau của cùng hệ thống.

Trong chương **Nền tảng mạng** của module `RUNTIME_NETWORK_ENGINE_NETTY`, mục tiêu là hiểu các đại lượng từ tầng mạng đến tầng ứng dụng, rồi dùng chúng để thiết kế và đo lường `EventLoop`, `Channel`, `ChannelPipeline`, codec, TCP/UDP, quản lý `ByteBuf`, backpressure và TLS. Điểm cốt lõi: kiến trúc bất đồng bộ giúp tiết kiệm luồng chờ I/O, nhưng **không tự động làm biến mất giới hạn CPU, băng thông, bộ nhớ hoặc thời gian xử lý nghiệp vụ**.

| Chỉ số | Đo điều gì? | Đơn vị thường dùng | Câu hỏi cần trả lời |
| --- | --- | --- | --- |
| Độ trễ | Thời gian từ một mốc bắt đầu đến mốc kết thúc **được xác định rõ** | ms, µs; p50/p95/p99 | Một request mất bao lâu để nhận kết quả? |
| Thông lượng | Số đơn vị công việc hoàn thành trong một đơn vị thời gian | request/s, message/s, byte/s, bit/s | Hệ thống phục vụ được bao nhiêu công việc mỗi giây? |
| Số kết nối đồng thời | Số phiên/kết nối còn mở trong cùng thời điểm | connections | Hiện có bao nhiêu socket/`Channel` đang tồn tại? |
| Số yêu cầu đang xử lý | Số yêu cầu đã vào hệ thống nhưng chưa có kết quả cuối cùng | in-flight requests | Có bao nhiêu công việc thực sự chiếm năng lực xử lý? |
| Tỷ lệ lỗi | Phần trăm yêu cầu lỗi, timeout hoặc bị từ chối | % | Thông lượng hiển thị có đang che giấu lỗi không? |

**Phân biệt quan trọng:** 20.000 TCP connections đang mở không có nghĩa cùng lúc có 20.000 request. Một kết nối nhàn rỗi chiếm một số tài nguyên nhưng gần như không tiêu thụ CPU xử lý message; ngược lại, một kết nối HTTP/2 có thể mang nhiều stream/request đang xử lý.

## 2. Độ trễ: phải xác định điểm bắt đầu và kết thúc

### 2.1. Các kiểu độ trễ

- **One-way latency:** thời gian dữ liệu đi từ A đến B. Đo chính xác trên hai máy thường cần đồng bộ đồng hồ phù hợp.
- **Round-trip time (RTT):** thời gian cho một lượt đi và một lượt phản hồi; có thể đo từ một phía, không cần đồng bộ đồng hồ hai máy.
- **Connection establishment latency:** thời gian hoàn tất kết nối TCP; thêm bắt tay TLS nếu có. DNS và kết nối có thể được tính hoặc loại trừ tùy định nghĩa.
- **Request/response latency:** thời gian client bắt đầu gửi yêu cầu đến khi nhận đủ phản hồi theo giao thức ứng dụng.
- **Server processing latency:** khoảng thời gian server xử lý theo mốc đo đã chọn; không đồng nghĩa với latency đầu cuối mà client cảm nhận.
- **Queueing latency:** thời gian phải chờ tài nguyên, như chờ worker executor, hàng đợi ứng dụng, pool kết nối hoặc khả năng ghi ra socket.

Một cách mô tả hữu ích cho request đầu cuối là:

```text
T_client_observed
  ≈ T_dns_connect_tls (nếu cần tạo kết nối)
  + T_network_request
  + T_server_queue
  + T_server_processing
  + T_response_encode_write
  + T_network_response
  + T_client_decode
```

Đây là **mô hình thành phần**, không phải công thức áp dụng máy móc: một số giai đoạn có thể chồng lấn do streaming/pipelining, và ranh giới đo có thể khác nhau. Đối với kết nối đã được tái sử dụng, phần DNS/TCP/TLS handshake thường không nằm trong độ trễ của từng request.

### 2.2. Tại sao p99 quan trọng?

Nếu đo 10.000 request, `p50 = 10 ms` nghĩa là khoảng một nửa request có độ trễ không vượt quá 10 ms; `p99 = 250 ms` nghĩa là khoảng 99% request không vượt quá 250 ms theo cách tính percentile được dùng. p99 **không có nghĩa mọi request chậm đều mất đúng 250 ms**. Một số request vẫn có thể kéo dài tới hàng giây.

Ví dụ: một API có p50 là 12 ms nhưng p99 là 900 ms. Trung bình có thể trông ổn, trong khi khoảng 1% request chịu trải nghiệm tệ. Với dịch vụ có lượng truy cập lớn, 1% vẫn là một số lượng rất đáng kể. Nên đo đồng thời **p50, p95, p99, số mẫu, timeout và lỗi**, phân nhóm theo endpoint, kích thước payload và loại client.

Khi tăng tải, latency thường tăng mạnh trước hoặc khi hệ thống chạm điểm bão hòa: hàng đợi kéo dài do tốc độ công việc đến gần/vượt tốc độ xử lý. Tải ổn định dưới năng lực xử lý vẫn có thể có các đỉnh latency do GC, retransmission, lịch CPU, khóa, I/O đồng bộ hoặc sự cố downstream.

### 2.3. Điều gì thường cộng vào latency trong Netty?

```mermaid
flowchart LR
    A["Client gửi request"] --> B["Mạng và TCP/TLS"]
    B --> C["EventLoop đọc Channel"]
    C --> D["Framing / Decode"]
    D --> E["Xử lý hoặc chờ worker"]
    E --> F["Encode / Queue outbound"]
    F --> G["Socket và mạng"]
    G --> H["Client nhận response"]
```

Ở mỗi đoạn, cần phân biệt **thời gian chạy thực tế** với **thời gian chờ**. Ví dụ `EventLoop` có thể chỉ mất 0,5 ms để decode nhưng message phải chờ 80 ms vì luồng event loop đang bị một handler khác block. Nếu chỉ đo từ đầu `channelRead0()` đến hết hàm, bạn sẽ bỏ sót thời gian chờ trước khi callback bắt đầu.

## 3. Thông lượng: công việc hữu ích hoàn thành mỗi giây

Thông lượng nên được mô tả bằng **loại đơn vị**. `10.000 request/s` khác `10.000 message/s` nếu mỗi request tạo nhiều message; `10 MB/s` ứng dụng khác băng thông thực tế trên dây mạng vì còn header, TLS, retransmission và các tầng giao thức.

- **Request throughput:** số request hoàn thành trong một giây, nên tính cả tỷ lệ thành công.
- **Message throughput:** số thông điệp xử lý/gửi trong một giây, hữu ích với TCP protocol tùy biến hoặc WebSocket.
- **Payload goodput:** số byte dữ liệu ứng dụng hữu ích được chuyển thành công mỗi giây.
- **Network throughput:** tổng số bit/byte truyền qua interface mạng mỗi giây, gồm cả overhead.
- **Sustainable throughput:** mức thông lượng duy trì được trong khoảng đo đủ dài **kèm ngưỡng latency và tỷ lệ lỗi chấp nhận được**.

**Ví dụ 1 — tải theo kích thước thông điệp:** server gửi 5.000 phản hồi/giây, mỗi phản hồi chứa 2 KiB payload:

```text
Payload mỗi giây = 5.000 × 2.048 byte
                 = 10.240.000 byte/s
                 = 10,24 MB/s
                 ≈ 81,92 Mbit/s
```

Đây mới là payload ở chiều gửi, **chưa cộng** header TCP/IP, TLS, Ethernet, ACK, retransmission và traffic chiều nhận. Link 100 Mbit/s sẽ có rất ít khoảng trống cho overhead/traffic khác; không thể coi toàn bộ 100 Mbit/s là goodput ứng dụng.

**Ví dụ 2 — cùng request/s, tải rất khác:** 2.000 request/s với response 1 KiB tạo khoảng 2,048 MB/s payload; nếu response tăng lên 100 KiB thì cần khoảng 204,8 MB/s, vượt quá khả năng đường truyền 1 Gbit/s ở một chiều (trần lý thuyết 125 MB/s, chưa trừ overhead). Do đó kết quả benchmark phải đi kèm kích thước request/response.

Thông lượng thực tế bị chặn bởi **nút cổ chai**: băng thông mạng, CPU mã hóa/giải mã, TLS, xử lý nghiệp vụ, tốc độ DB, đĩa, queue, bộ nhớ hoặc bộ cân bằng tải. Tăng số luồng hay số kết nối không tự làm nút cổ chai biến mất.

## 4. Số kết nối đồng thời và số yêu cầu in-flight

### 4.1. Kết nối mở khác yêu cầu đang chạy

Một ứng dụng Netty có thể giữ hàng chục nghìn `Channel`. Mỗi TCP `Channel` gắn với một socket và thường được quản lý bởi **một `EventLoop`** trong thời gian hoạt động của channel. Nhiều channel có thể cùng chia sẻ một event loop thread: mô hình **không phải một thread cho mỗi connection**.

Cần thống kê riêng:

| Đại lượng | Ý nghĩa | Cách thường thu thập |
| --- | --- | --- |
| Open/active channels | Socket/channel còn hoạt động trong tiến trình | Theo dõi `channelActive`, `channelInactive` và trạng thái kết nối |
| Idle channels | Kết nối mở nhưng không gửi/nhận message trong cửa sổ thời gian | Timestamp hoạt động, `IdleStateHandler` |
| Active requests | Request đang xử lý, có thể nhiều request trên một channel | Bộ đếm tăng lúc nhận, giảm lúc hoàn tất/thất bại |
| Pending writes | Message/byte đã xếp hàng ở outbound, chưa thoát hết khỏi buffer tương ứng | Metrics queue và trạng thái writable |
| Connection churn | Số kết nối được mở/đóng theo giây | Connects/s, disconnects/s, TLS handshakes/s |

**Ví dụ:** 30.000 client giữ kết nối WebSocket lâu dài, nhưng tại một thời điểm chỉ 500 client đang gửi request cần xử lý. Kiến trúc bất đồng bộ có thể giúp quản lý nhiều kết nối idle hiệu quả; sức chịu tải nghiệp vụ phải đánh giá theo **request, byte, CPU và in-flight work**, không chỉ số lượng socket.

### 4.2. Định luật Little nối latency với concurrency

Trong một hệ thống ổn định, nếu xác định cùng một phạm vi đo, định luật Little cho biết:

\[
L = \lambda \times W
\]

Trong đó:

- `L`: số công việc trung bình đang nằm trong hệ thống, **bao gồm cả chờ và xử lý**.
- `λ`: tốc độ công việc hoàn thành trung bình, đơn vị request/s.
- `W`: thời gian trung bình một công việc lưu lại hệ thống, đơn vị giây/request.

**Ví dụ 3:** hệ thống ổn định hoàn thành 8.000 request/s, mỗi request có thời gian đầu cuối trung bình 150 ms = 0,15 s:

\[
L = 8\,000 \times 0{,}15 = 1\,200\ \text{request in-flight (trung bình)}
\]

Nếu cùng thông lượng 8.000 request/s nhưng thời gian lưu trong hệ thống tăng lên 600 ms, số request trung bình đang hiện diện tăng thành **4.800**. Điều này có thể khiến queue và bộ nhớ tăng mạnh dù bảng thống kê RPS chưa thay đổi.

**Điều kiện áp dụng:** hệ thống đang ở trạng thái tương đối ổn định; arrival/completion rate được xác định hợp lý; `W` là **trung bình**, không phải p99. Nếu tải vượt năng lực xử lý khiến queue tăng liên tục, không lấy công thức ổn định để suy ra giới hạn tối đa hoặc kết luận rằng hệ thống vẫn an toàn. Ngoài ra, `L` của request không phải số TCP connection.

### 4.3. Tài nguyên khi giữ nhiều kết nối

Chi phí của connection bao gồm cấu trúc `Channel`, socket/kernel state, file descriptor, buffer cấp phát theo nhu cầu, TLS state (nếu có), timeout, metrics và dữ liệu ứng dụng gắn với phiên. Mức tiêu thụ **không có một con số cố định cho mọi kết nối**; còn phụ thuộc OS, phiên bản Netty, TLS và traffic.

Ví dụ bài toán lập ngân sách: nếu đo được trung bình **16 KiB tài nguyên bổ sung cho mỗi connection** trong một workload cụ thể, 40.000 connection cần khoảng **625 MiB** cho thành phần đó (40.000 × 16 KiB). Đây là **giả định để tính**, không phải mức Netty mặc định; phải đo heap, direct memory và kernel memory thực tế.

Các giới hạn liên quan gồm số file descriptor/socket, port và NAT khi client mở quá nhiều kết nối ra ngoài, backlog chấp nhận kết nối, hạn mức bộ nhớ, TLS handshake rate, giới hạn của load balancer và thời gian giữ kết nối nhàn rỗi. `SO_BACKLOG` chủ yếu ảnh hưởng hàng đợi kết nối chờ accept, **không phải giới hạn tổng số connection đang mở**.

## 5. Mạng TCP/UDP tác động đến ba đại lượng như thế nào?

### 5.1. RTT, băng thông và bandwidth-delay product

Truyền dữ liệu qua TCP chịu tác động của RTT, cửa sổ truyền/nhận, congestion control và khả năng giữ đủ dữ liệu đang bay trên đường truyền. **Bandwidth-delay product (BDP)** là lượng dữ liệu tương ứng với băng thông nhân RTT:

\[
\text{BDP (byte)} = \frac{\text{bandwidth (bit/s)} \times \text{RTT (s)}}{8}
\]

Ví dụ đường truyền **100 Mbit/s** với RTT **40 ms**:

\[
\text{BDP}=\frac{100\,000\,000\times0{,}04}{8}
=500\,000\ \text{byte}\approx 500\ \text{kB}
\]

Để sử dụng hiệu quả đường truyền trong điều kiện lý tưởng, lượng dữ liệu được phép đang bay trên đường truyền phải đủ lớn, và các yếu tố như receiver window, congestion window và OS socket buffers cần phù hợp. BDP **không phải** giá trị `WriteBufferWaterMark` nên đặt trực tiếp trong Netty.

### 5.2. Đặc trưng TCP

TCP cung cấp **luồng byte có thứ tự và cơ chế truyền lại**, nhưng không bảo toàn ranh giới message. Vì vậy phải dùng framing như `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` trước khi đo message/s hay xử lý payload.

- **RTT và packet loss:** gói bị mất có thể gây retransmission và tăng tail latency; luồng byte TCP phải đợi dữ liệu thiếu để trả về dữ liệu theo thứ tự.
- **Kết nối mới:** TCP handshake, và TLS handshake nếu có, tăng chi phí so với tái sử dụng kết nối; nếu client liên tục mở/đóng, throughput có thể bị chi phối bởi handshake và tài nguyên socket.
- **`TCP_NODELAY`:** tắt Nagle cho workload message nhỏ, nhạy độ trễ; có thể làm tăng số gói và overhead. Phải benchmark trước khi áp dụng rộng.
- **Ghi nhỏ liên tục:** `writeAndFlush()` cho từng message có thể tốn syscall/flush; batching hợp lý giúp tăng throughput nhưng thêm latency do chờ batch.
- **Connection pooling/keep-alive:** tái sử dụng kết nối giúp giảm handshake, song cần giới hạn idle timeout, số request đồng thời và phản ứng với server đóng connection.

### 5.3. Đặc trưng UDP

UDP gửi/nhận datagram, không bảo đảm delivery, thứ tự, không trùng lặp hay flow control ở tầng transport. Một `NioDatagramChannel` có thể nhận packet từ nhiều peer và không phát sinh một TCP connection cho mỗi peer.

UDP phù hợp khi ứng dụng chấp nhận một phần packet loss hoặc chủ động xây dựng giao thức điều tiết/khôi phục. Khi đo độ trễ UDP, cần tính cả **tỷ lệ packet thất lạc**; chỉ lấy latency của gói nhận được sẽ làm sai lệch trải nghiệm nếu nhiều gói không tới. Giữ datagram dưới kích thước phù hợp với path MTU giúp giảm nguy cơ IP fragmentation. Nếu tự triển khai retransmission trên UDP, throughput và latency phải tính thêm các lần gửi lại.

## 6. Netty tác động đến latency và throughput ở đâu?

### 6.1. `EventLoop`: bất đồng bộ không đồng nghĩa với CPU vô hạn

`NioEventLoopGroup` gồm các event loop thread xử lý I/O và tác vụ được giao. Thông thường một `Channel` thuộc một `EventLoop`, trong khi một event loop quản lý **nhiều** channel. Thiết kế này giúp tránh chi phí một thread chờ mỗi socket.

Tuy nhiên, handler chạy trên event loop mà gọi `Thread.sleep()`, JDBC đồng bộ, HTTP client blocking, đọc file lớn hoặc tính toán CPU dài sẽ làm chậm **các channel khác trên cùng loop**. Tăng tổng số thread event loop thiếu căn cứ có thể làm tăng scheduling overhead mà không xử lý được nút cổ chai.

Quy tắc thực hành:

1. Giữ framing, decode/encode và handler I/O ngắn gọn; đo CPU và thời gian callback.
2. Chuyển xử lý có thể block sang executor riêng **có queue giới hạn** hoặc API thực sự bất đồng bộ.
3. Khi đưa kết quả xử lý trở lại `Channel`, xử lý khả năng channel đã đóng, request hết hạn và thứ tự message cần bảo đảm.
4. Không gọi `sync()`/`await()` trên future mạng từ event loop; chúng có thể block hoặc dẫn tới lỗi bảo vệ deadlock.
5. Theo dõi event loop lag, thời gian chạy handler, queue depth và CPU để nhận biết overload.

### 6.2. `ChannelPipeline`, codec và kích thước frame

Mỗi message inbound có thể đi qua framing decoder, codec và handler nghiệp vụ. Mỗi tầng bổ sung cấp phát, copy hoặc tính toán có thể tăng CPU và latency.

Một protocol TCP định dạng `[length][payload]` nên xác định kích thước tối đa trước khi cấp phát bộ nhớ. `LengthFieldBasedFrameDecoder` giúp chống frame vượt giới hạn. Với HTTP, `HttpObjectAggregator` thuận tiện cho request nhỏ nhưng việc gom toàn bộ body có thể làm tăng bộ nhớ và latency khi upload lớn; cân nhắc streaming/chunk processing.

`ByteBuf` giúp xử lý byte hiệu quả, song buffer reference-counted cần quản lý đúng: release sớm gây lỗi truy cập sau giải phóng; quên release gây memory leak. Với `SimpleChannelInboundHandler` mặc định tự release inbound message sau callback; giữ buffer để xử lý bất đồng bộ phải copy hoặc `retain()` kèm quy tắc `release()` rõ ràng.

### 6.3. TLS và chi phí bảo mật

TLS cung cấp mã hóa và xác thực peer theo cấu hình. `SslHandler` đặt phù hợp trong pipeline để mã hóa/giải mã trước protocol ứng dụng. TLS làm tăng chi phí bắt tay, bộ nhớ trạng thái kết nối và CPU cho mã hóa/giải mã. **TLS session resumption** và giữ connection có thể giảm chi phí bắt tay khi được cấu hình an toàn, nhưng không làm chi phí per-byte bằng không. Không tắt xác thực certificate/hostname để tối ưu latency.

## 7. Backpressure: khi tốc độ nhận vượt tốc độ gửi hoặc xử lý

Hình dung một Netty server nhận 20.000 message/s nhưng downstream chỉ xử lý được 10.000 message/s. Nếu để toàn bộ message vào một queue không giới hạn, queue tăng xấp xỉ 10.000 message mỗi giây và latency cũng tăng. Sau 60 giây, backlog lý tưởng hóa có thể lên tới **600.000 message**, chưa kể request mới và các cơ chế giới hạn khác. Tăng bộ nhớ chỉ trì hoãn sự cố.

```mermaid
flowchart LR
    P["Client / producer"] --> I["Channel inbound"]
    I --> Q["Hàng đợi bounded"]
    Q --> D["Worker / downstream"]
    D --> O["Outbound buffer"]
    O --> N["Socket"]
    Q -. "Queue gần đầy" .-> C["Giảm tốc / tạm đọc / từ chối"]
    O -. "isWritable = false" .-> C
```

**Backpressure** là cơ chế cho phía tạo dữ liệu biết cần giảm tốc hoặc dừng; với TCP, điều tiết có thể lan qua khả năng đọc từ socket, cửa sổ nhận và tầng ứng dụng. Với UDP, không có backpressure tin cậy ở tầng transport nên phải xác định chính sách drop, rate limiting hoặc protocol feedback riêng.

Trong Netty, `Channel.isWritable()` và sự kiện `channelWritabilityChanged()` có thể báo outbound buffer vượt qua các ngưỡng cấu hình. Ví dụ cấu hình trên TCP server:

~~~java
import io.netty.channel.ChannelOption;
import io.netty.channel.WriteBufferWaterMark;

// Trong cấu hình ServerBootstrap cho các accepted child Channel:
serverBootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(64 * 1024, 256 * 1024)
);
~~~

Ở đây watermark thấp là **64 KiB**, watermark cao là **256 KiB**. Khi lượng byte pending ở outbound buffer đi vượt ngưỡng cao, channel thường chuyển sang `isWritable() == false`; sau khi giảm xuống dưới ngưỡng thấp, có thể trở lại writable. Ngưỡng này là **tín hiệu điều tiết**, không phải giới hạn bộ nhớ cứng và không bao gồm mọi queue của ứng dụng, TLS hay kernel.

Ví dụ handler điều tiết **đọc inbound dựa theo trạng thái outbound** trong một giao thức request-response đơn giản:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class ReadBackpressureHandler
        extends ChannelInboundHandlerAdapter {

    @Override
    public void channelWritabilityChanged(ChannelHandlerContext ctx) {
        boolean canWrite = ctx.channel().isWritable();
        ctx.channel().config().setAutoRead(canWrite);
        ctx.fireChannelWritabilityChanged();
    }
}
~~~

Khi outbound bị dồn, handler tạm ngừng đọc thêm từ socket qua `AUTO_READ`; khi writable trở lại thì cho phép đọc. **Đây là ví dụ minh họa**, không phải chính sách hoàn chỉnh: ứng dụng thật phải phối hợp trạng thái tạm dừng vì lý do khác, giới hạn queue nội bộ, timeout, ưu tiên thông điệp điều khiển và bảo đảm việc ngừng đọc không tạo deadlock giao thức. Không được hiểu `isWritable() == true` là có thể ghi vô hạn.

Chiến lược thường kết hợp: queue có dung lượng tối đa, giới hạn request in-flight, kiểm tra writable trước khi sinh thêm response, giảm tốc producer, trả lỗi overload rõ ràng (nếu protocol cho phép), timeout và circuit breaker cho downstream. Mỗi `writeAndFlush()` trả về `ChannelFuture` để biết thao tác ghi thành công hay thất bại ở lớp Netty; **future thành công không xác nhận peer đã xử lý nghiệp vụ**.

## 8. Đo và kiểm chứng bằng thí nghiệm tải

### 8.1. Xác định SLO và phạm vi đo trước

Ví dụ tiêu chí cho một dịch vụ TCP request/response nội bộ:

- **Tải mục tiêu:** 5.000 request/s, payload 1 KiB/request và 2 KiB/response.
- **Độ trễ client:** p99 dưới 200 ms ở tải mục tiêu, sau warm-up.
- **Độ tin cậy:** timeout/lỗi dưới 0,1% trong cùng giai đoạn đo.
- **Kết nối:** 20.000 connection mở, trong đó tối đa 2.000 request in-flight.
- **Giới hạn tài nguyên:** không vượt mức CPU, heap/direct memory, descriptor và queue đã đặt cho môi trường thử nghiệm.

Đây là **SLO minh họa**. Từng hệ thống phải chọn ngưỡng dựa vào nghiệp vụ, topology và máy chủ thực tế.

Các metric nên quan sát song song:

| Phạm vi | Metric | Gợi ý diễn giải |
| --- | --- | --- |
| Client | Request rate, success RPS, latency p50/p95/p99, error/timeout | Trải nghiệm thực tế và mức tải được phục vụ |
| Kết nối | Open connections, opens/s, closes/s, TLS handshakes/s | Kết nối lâu dài hay churn bất thường |
| Netty I/O | Event loop lag, thời gian callback, pending outbound bytes, số lần không writable | Có nghẽn xử lý I/O hoặc tốc độ ghi không? |
| Ứng dụng | In-flight requests, queue depth, thời gian chờ executor, downstream latency | Nơi nào tạo queue và tail latency? |
| Bộ nhớ | Heap, direct memory, GC pauses, leak reports | ByteBuf/pipeline có tạo áp lực bộ nhớ không? |
| OS/mạng | CPU, RSS, socket/FD, NIC traffic, TCP retransmissions, drops | Nghẽn nằm ở transport/hạ tầng hay JVM? |

### 8.2. Thiết kế bài thử tách biệt các nguyên nhân

1. **Giữ nguyên số kết nối, tăng request rate:** ví dụ 2.000 → 5.000 → 8.000 request/s để tìm điểm bão hòa và bước nhảy p99.
2. **Giữ nguyên RPS, tăng connections:** ví dụ 1.000 → 10.000 → 30.000 để tách chi phí giữ socket/idle/TLS khỏi chi phí xử lý request.
3. **Giữ nguyên request/s, tăng payload:** 1 KiB → 16 KiB → 128 KiB để tìm băng thông, encode và copy overhead.
4. **Tạo connection churn:** giữ cùng số active connections nhưng đóng/mở nhiều kết nối mỗi giây; đo TCP/TLS handshake và file descriptor.
5. **Mô phỏng mạng và downstream chậm:** thêm RTT, packet loss, bandwidth limit hoặc làm chậm DB; quan sát queue và `isWritable()`.
6. **So sánh TCP, UDP theo yêu cầu thực tế:** với UDP phải báo tỷ lệ packet nhận được và mất gói, không chỉ latency của packet nhận thành công.

Mỗi trường hợp phải có warm-up, khoảng đo ổn định và lặp lại được. Tách máy phát tải hoặc giám sát để client không trở thành nút cổ chai. Công bố hardware, phiên bản JVM/Netty, cấu hình Netty/OS, payload, TLS, tần suất request, số kết nối và phần trăm lỗi cùng với kết quả.

**Lưu ý về cách phát tải:** test closed-loop (mỗi client đợi response rồi mới gửi request tiếp) có thể giảm tốc độ phát khi server chậm, làm thiếu mẫu trong lúc nghẽn và tạo hiện tượng **coordinated omission**. Với mục tiêu đo tail latency ở arrival rate định sẵn, nên có kịch bản phát tải open-loop hoặc công cụ có cơ chế hiệu chỉnh thích hợp, đồng thời tính cả timeout và request bị từ chối.

### 8.3. Bảng kết quả giả định và cách đọc

Bảng sau hoàn toàn **minh họa**, không phải số liệu đo Netty:

| RPS mục tiêu | RPS thành công | p50 | p99 | Lỗi/timeout | Nhận xét |
| ---: | ---: | ---: | ---: | ---: | --- |
| 2.000 | 2.000 | 9 ms | 30 ms | 0% | Còn dư năng lực xử lý |
| 6.000 | 5.995 | 16 ms | 105 ms | 0,08% | Tail latency bắt đầu tăng |
| 10.000 | 8.100 | 85 ms | 1.100 ms | 19% | Đã bão hòa; không đạt tải mục tiêu |

Ở hàng cuối, không thể tuyên bố “throughput đạt 10.000 RPS” vì chỉ có 8.100 RPS hoàn thành thành công. Khi latency và lỗi cùng tăng, cần điều tra nút cổ chai trước khi chỉnh số thread hoặc nâng cấu hình.

## 9. Kiểm thử codec/handler và kiểm chứng hiệu năng

`EmbeddedChannel` rất hữu ích để kiểm tra logic framing, handler và vòng đời `ByteBuf` mà không cần socket thật. Chẳng hạn, một dòng TCP có thể bị chia thành hai lần đọc:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;

// Đặt trong một phương thức test JUnit 5.
EmbeddedChannel channel =
    new EmbeddedChannel(new LineBasedFrameDecoder(64));

channel.writeInbound(
    Unpooled.copiedBuffer("hello ", StandardCharsets.UTF_8)
);
assertNull(channel.readInbound()); // Chưa đủ một frame.

channel.writeInbound(
    Unpooled.copiedBuffer("Netty\n", StandardCharsets.UTF_8)
);

ByteBuf frame = channel.readInbound();
try {
    assertEquals(
        "hello Netty", frame.toString(StandardCharsets.UTF_8)
    );
} finally {
    frame.release(); // Test nhận quyền sở hữu ByteBuf.
    channel.finishAndReleaseAll();
}
~~~

Thử nghiệm xác nhận decoder ghép đúng message và bộ nhớ được giải phóng. Có thể bổ sung ca thử frame vượt giới hạn, packet bị cắt, đóng kênh giữa chừng, lỗi codec, auto-release của `SimpleChannelInboundHandler` và trạng thái queue. **`EmbeddedChannel` không mô phỏng đầy đủ NIC, TCP congestion, TLS handshake thật, OS scheduler hoặc độ trễ mạng**; kết quả test logic không thay thế benchmark client/server trên socket thật.

Với benchmark hiệu năng, lập timeline bằng đồng hồ monotonic như `System.nanoTime()` trong **cùng tiến trình** để tính thời gian trôi qua. Khi so timestamp giữa nhiều máy cần xét đồng bộ đồng hồ và sai số. Thời gian hoàn thành của `writeAndFlush()` ở Netty đo tiến độ thao tác ghi, **không phải RTT hay thời gian client xử lý response**.

## 10. Nhận diện nút cổ chai và chọn hành động đúng

| Dấu hiệu quan sát | Khả năng thường gặp | Cách kiểm chứng/điều chỉnh |
| --- | --- | --- |
| p99 tăng, event loop lag cao | Handler block, CPU-bound, GC hoặc event loop bị quá tải | Profile callback, thread dump, đo GC; chuyển blocking work sang executor có giới hạn |
| RPS không tăng dù tăng connection, NIC gần bão hòa | Giới hạn băng thông/goodput | Đo byte/s hai chiều, payload, retransmission; giảm payload hoặc tăng năng lực mạng |
| RPS giảm, queue/in-flight tiếp tục tăng | Arrival rate vượt service rate | Bounded queue, backpressure, rate limit, giảm tải, mở rộng downstream |
| Direct memory/RSS tăng theo số connection | Buffer hoặc TLS state lớn; có thể leak reference count | Đo memory/channel và leak detector; kiểm tra release/retain |
| Chậm chủ yếu ở kết nối mới | DNS/TCP/TLS handshake, connection churn | Đo connect/TLS latency riêng, tái sử dụng connection, kiểm tra certificate và load balancer |
| `isWritable()` thường xuyên false, pending write tăng | Peer chậm đọc hoặc tốc độ outbound quá cao | Giảm tốc producer, giới hạn queue, kiểm tra bandwidth và tốc độ peer |
| UDP p99 tốt nhưng mất nhiều gói | Chỉ đo gói nhận thành công, drop/fragmentation | Báo delivery rate, datagram size, packet loss; xác định retry/bù gói nếu cần |

Không tối ưu dựa duy nhất vào “số connection cao”. Kiểm chứng nên bắt đầu bằng **SLO, metric và bottleneck thực tế**, sau đó thay đổi một biến mỗi lần để biết chính xác tác động.

## 11. Bài tập thực hành và câu hỏi tự kiểm tra

**Bài tập A — tính concurrency:** dịch vụ ổn định hoàn thành 4.000 request/s, thời gian trong hệ thống trung bình 75 ms. Dùng Little's Law:

\[
L = 4\,000 \times 0{,}075 = 300\ \text{request in-flight trung bình}
\]

Nếu chỉ có 3.000 TCP connection mở, kết luận gì? **Đáp án:** không suy ra được số channel đang xử lý chỉ từ Little's Law; 300 là số **request** trung bình đang hiện diện, còn 3.000 là số connection. Một channel có thể idle hoặc có nhiều request tùy giao thức.

**Bài tập B — tính payload throughput:** 12.000 message/s × 512 byte = **6.144.000 byte/s**, tương đương **6,144 MB/s** hay **49,152 Mbit/s** payload một chiều; phải cộng overhead và traffic chiều ngược khi ước lượng NIC.

**Bài tập C — thí nghiệm Netty:** xây một TCP server có length-prefixed frame, echo payload nhỏ và giữ 5.000 connection. Giữ nguyên connection, tăng tốc độ gửi cho đến khi `isWritable()` bắt đầu chuyển false. Ghi lại success RPS, p50/p99, pending writes, queue depth, event loop lag, heap/direct memory và CPU. Sau đó thử lần lượt watermark, giới hạn queue, batching/flush và executor riêng cho blocking task; nêu trade-off về độ trễ và thông lượng. Dùng `EmbeddedChannel` để kiểm thử framing và reference counting; dùng socket thật để đo network latency.

Tự trả lời các câu hỏi:

1. Vì sao 50.000 connection TCP đang mở không đồng nghĩa với 50.000 request in-flight?
2. Tại sao chỉ báo cáo RPS mà không báo p99 và tỷ lệ lỗi có thể gây hiểu nhầm?
3. Vì sao tăng tải có thể làm queue và p99 tăng mạnh dù CPU chưa chắc đã đạt 100%?
4. Khi nào `TCP_NODELAY` có thể giảm latency và khi nào có thể tăng overhead?
5. Vì sao `WriteBufferWaterMark` không phải giới hạn bộ nhớ cứng?
6. Tại sao đo latency của gói UDP nhận thành công mà bỏ qua packet loss là chưa đủ?
7. Khi nào nên tách thời gian TLS handshake khỏi latency request?
8. Vì sao cần bảo vệ `EventLoop` khỏi thao tác blocking khi xây dựng client/server Netty?

**Điều cần nắm vững:** hiệu năng của hệ thống Netty phải được đánh giá theo **thời gian hoàn thành, lượng công việc hoàn thành thành công và lượng công việc/kết nối cùng tồn tại**, trong cùng điều kiện tải. Kiến trúc event-driven là nền tảng mở rộng số kết nối; giới hạn thực tế được quyết định bởi toàn bộ đường đi của dữ liệu, từ transport và `ByteBuf` đến hàng đợi, nghiệp vụ và downstream.
