# Kiểm thử tải và so sánh cấu hình có kiểm soát

Một phép thử tải chỉ hữu ích khi trả lời được một câu hỏi cụ thể. Với Netty, câu hỏi có thể là: tăng số luồng `EventLoop` có giúp đạt mục tiêu độ trễ ở cùng tải hay không; bật `TCP_NODELAY` có cải thiện phản hồi nhỏ trong điều kiện mạng đang xét hay không; hoặc thay ngưỡng ghi có giảm lượng dữ liệu chờ gửi mà vẫn giữ thông lượng yêu cầu hay không.

Chạy hai lần với hai cấu hình rồi so sánh số request mỗi giây chưa đủ. JIT, GC, số kết nối, hành vi máy phát tải, độ trễ mạng và cách đếm lỗi đều có thể làm kết quả thay đổi. Bài thực hành này xây dựng quy trình đo có thể lặp lại cho client/server Netty bất đồng bộ, từ xác định workload đến kết luận dựa trên dữ liệu.

## 1. Mục tiêu và phạm vi

Sau bài này, người học cần có thể:

- Định nghĩa tải vào và điều kiện thành công trước khi chạy.
- Giữ ổn định workload khi thay một cấu hình Netty.
- Đo thông lượng, phân phối độ trễ, lỗi và tài nguyên cùng lúc.
- Phát hiện trường hợp máy phát tải, hàng đợi hoặc cách đo làm kết quả sai lệch.
- Giải thích kết quả trong phạm vi đã kiểm thử và lưu đủ thông tin để chạy lại.

Phép thử chính dùng TCP với thông điệp có tiền tố độ dài và server phản hồi nguyên payload. Đây là workload nhỏ để quan sát transport, `Channel`, pipeline, codec, `ByteBuf` và event loop. Nó không đại diện đầy đủ cho HTTP, truy vấn cơ sở dữ liệu, xử lý nghiệp vụ hoặc UDP.

Với ứng dụng thực tế, hãy thay phần xử lý echo bằng đường đi cần đánh giá và giữ phương pháp đo. Không dùng kết quả echo để suy ra trực tiếp khả năng phục vụ của một API có mã hóa JSON, TLS và gọi dịch vụ bên ngoài.

> Mục tiêu là tìm cấu hình đáp ứng yêu cầu trong điều kiện đã mô tả. Một cấu hình không tự động tốt hơn trên mọi máy, mọi payload và mọi kiểu kết nối.

## 2. Viết giả thuyết trước khi thay cấu hình

Giả thuyết tốt nêu rõ biến thay đổi, tải áp dụng và tiêu chí đánh giá.

Ví dụ:

> Với 128 kết nối TCP giữ lâu, payload ứng dụng 256 byte và tải dự kiến 20.000 request/giây, tăng worker event loop từ 4 lên 8 giúp giảm p99 từ lúc định gửi đến khi nhận đủ phản hồi, trong khi tỷ lệ hoàn tất đúng hạn vẫn đạt ít nhất 99,9% và bộ nhớ trực tiếp không vượt ngân sách đã đặt.

Các con số này là mục tiêu của ví dụ, cần thay bằng yêu cầu hệ thống. Trước khi chạy, cần chốt:

| Thành phần | Cần xác định |
|---|---|
| Biến độc lập | Chẳng hạn số worker event loop: 4 hoặc 8 |
| Biến giữ nguyên | JDK, Netty, máy, payload, số kết nối, TLS, codec, allocator, chính sách flush |
| Tải đưa vào | Tốc độ dự kiến, mô hình phát tải, phân phối kích thước và giới hạn đang xử lý |
| Thành công | Phản hồi đúng nội dung, đủ frame, trước deadline |
| Chỉ số chính | Chẳng hạn p99 độ trễ tính từ thời điểm định gửi |
| Ràng buộc | Tỷ lệ thành công, CPU, bộ nhớ, số kết nối và giới hạn hàng đợi |
| Quy tắc dừng | Vượt giới hạn tài nguyên, quá nhiều timeout hoặc máy phát tải bị bão hòa |

Không đổi tiêu chí chiến thắng sau khi nhìn thấy số liệu. Nếu phát hiện chỉ số mới đáng quan tâm, ghi đó là giả thuyết cho lượt thử tiếp theo.

## 3. Xác định ranh giới hệ thống được đo

Một request đi qua nhiều nơi trước khi ứng dụng nhận phản hồi:

```mermaid
flowchart LR
    S[Lịch phát tải] --> Q[Hàng đợi phía client]
    Q --> C[Client Netty]
    C --> N[Socket và mạng]
    N --> D[Codec phía server]
    D --> H[Handler nghiệp vụ]
    H --> O[Hàng đợi ghi và flush]
    O --> R[Client nhận đủ frame]
    R --> M[Kiểm tra và ghi số liệu]
```

Đo ở từng ranh giới trả lời các câu hỏi khác nhau:

- Thời gian chạy handler chủ yếu phản ánh phần xử lý bên trong handler.
- Thời gian từ lúc client đưa request vào pipeline đến lúc nhận đủ phản hồi bao gồm nhiều chi phí transport hơn.
- Thời gian từ thời điểm request được lên lịch gửi còn tính cả thời gian request phải chờ ở máy phát tải.

Với phép thử end-to-end, chỉ số chính nên xuất phát từ client và có định nghĩa nhất quán. Handler chạy nhanh không chứng minh độ trễ người dùng thấp nếu phần lớn thời gian nằm trong hàng đợi ghi.

Chạy client và server trên cùng máy phù hợp cho vòng học và kiểm tra chức năng nhanh. Tuy nhiên, CPU, cache, băng thông bộ nhớ và scheduler bị dùng chung; loopback cũng không đại diện cho mạng giữa hai máy.

Khi cần kết luận về khả năng phục vụ qua mạng, dùng máy phát tải riêng và ghi topology. Không so sánh A chạy loopback với B chạy qua mạng rồi quy chênh lệch cho Netty.

Nếu chạy trong container, ghi CPU quota, giới hạn bộ nhớ và CPU throttling. Số CPU nhìn thấy hoặc số luồng cấu hình không bảo đảm process có đủ ngân sách CPU thực tế.

## 4. Thiết kế workload có thể lặp lại

### 4.1. Đơn vị thông điệp

TCP là luồng byte, không bảo toàn ranh giới một lần `write`. Cần dùng cùng framing ở cả hai phía và chỉ đánh dấu hoàn tất khi decoder nhận được phản hồi đầy đủ.

Trong bài này, mỗi frame gồm:

```text
[length: 4 byte, big-endian][payload: length byte]
```

Bốn byte độ dài không thuộc kích thước payload ứng dụng. Khi báo thông lượng byte, phải nói rõ đang tính payload, frame hay lưu lượng mạng. Lưu lượng trên NIC còn gồm overhead của TCP/IP và các lớp khác.

Trong payload nên có `requestId`, số thứ tự và phần dữ liệu xác định trước. Khi một kết nối cho phép nhiều request đang chờ, client phải ghép đúng phản hồi với request tương ứng. Không coi mỗi lần nhận một `ByteBuf` là một phản hồi hoàn chỉnh.

### 4.2. Các chiều cần cố định

| Chiều workload | Ví dụ phải ghi lại |
|---|---|
| Payload | 256 byte cố định; hoặc phân phối với tỷ lệ cụ thể |
| Kết nối | 128 kết nối giữ lâu, thiết lập trước pha đo |
| Độ song song | Tối đa 16 request đang chờ trên mỗi kết nối |
| Tốc độ | Lịch dự kiến 20.000 request/giây cho toàn bộ client |
| Thứ tự | Cách phân phối request giữa kết nối và ghép phản hồi |
| Dữ liệu | Nội dung cố định hoặc seed và thuật toán sinh dữ liệu |
| Timeout | Deadline và mốc bắt đầu tính deadline |
| Reconnect | Có hay không; giới hạn và thời gian chờ giữa các lần |
| Flush | Mỗi request, theo lô hay theo lịch xác định |
| TLS | Có hay không, tham số và cách thiết lập phiên |

Không tăng số kết nối giữa A và B để bù cho cấu hình đang chậm. Đó là workload mới và phải được báo cáo riêng.

### 4.3. Tách các loại phép thử

1. **Kết nối giữ lâu:** đo trạng thái ổn định sau khi kết nối đã thiết lập.
2. **Tạo kết nối:** đo tốc độ thiết lập, lỗi kết nối, chi phí accept và handshake nếu có.
3. **Khách chậm hoặc quá tải:** đo cách server kiểm soát hàng đợi, phản ứng khi client đọc chậm và thời gian phục hồi.

Gộp các kịch bản vào cùng một số request/giây làm khó xác định nguyên nhân thay đổi. Benchmark TLS có và không có handshake trong pha đo là hai phép đo khác nhau.

## 5. Open-loop, closed-loop và tải thực sự đưa vào

### Closed-loop

Client closed-loop thường gửi request mới sau khi request trước hoàn tất, hoặc duy trì số request đang chờ cố định. Khi server chậm, tốc độ gửi tự giảm.

Mô hình này hữu ích để khảo sát mức song song hoặc năng suất với số request đang xử lý cố định. Tuy nhiên, nó không duy trì tốc độ đến độc lập với tốc độ phục vụ.

Trong trạng thái ổn định, định luật Little liên hệ số request trung bình trong hệ thống, thông lượng hoàn tất và thời gian lưu trung bình:

```text
L = λ × W
```

Nếu trung bình có 100 request đang xử lý và thời gian lưu trung bình là 10 ms, thông lượng tương ứng xấp xỉ 10.000 request/giây. Đây là quan hệ trung bình trong trạng thái ổn định, không phải công thức suy ra p99 hay dự đoán lúc hàng đợi tăng liên tục.

### Open-loop

Client open-loop lên lịch request theo tốc độ đến đã chọn, độc lập hơn với thời điểm request trước hoàn tất. Nó phù hợp khi câu hỏi là hệ thống phản ứng ra sao trước lượng công việc đến cho trước.

Cần phân biệt:

- Số request dự kiến theo lịch.
- Số request thực sự được chấp nhận để gửi.
- Số request hoàn tất đúng và trước deadline.
- Số request bị bỏ tại client, bị từ chối hoặc hết hạn.

Khi chạm giới hạn request đang chờ, client cần chính sách rõ ràng: từ chối phát thêm và đếm, hoặc xếp vào hàng đợi có giới hạn với thời gian chờ được đo. Không âm thầm bỏ request rồi chỉ báo những request đã gửi thành công.

### Coordinated omission

Sai lệch này xuất hiện khi cơ chế phát tải bỏ qua những lần gửi đáng lẽ xảy ra trong lúc hệ thống chậm. Chẳng hạn, client gửi một request rồi chờ; server treo 500 ms; client chỉ ghi một request chậm và không mô phỏng các request đáng lẽ đến trong 500 ms đó.

Để giảm sai lệch:

- Chọn mô hình phát tải phù hợp với hành vi đến cần mô phỏng.
- Ghi thời điểm định gửi và thực gửi.
- Đo từ thời điểm định gửi nếu đang đánh giá tác động của việc không theo kịp lịch.
- Báo số request không được phát, không che chúng khỏi mẫu số thành công.

Một số công cụ hiệu chỉnh histogram cho kiểu lấy mẫu nhất định. Cách này cần giả định cụ thể; nó không thay thế việc công bố lịch phát tải, backlog và các request bị mất khỏi phép đo.

## 6. Server Netty tối giản làm nền cho phép thử

Ví dụ giả định dự án đã có dependency Netty 4.1 tương thích với JDK. Mục đích là cố định đường đi xử lý TCP: giải mã frame, echo payload rồi đóng gói lại. Hai system property minh họa cấu hình worker và `TCP_NODELAY`.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.ByteBuf;
import io.netty.buffer.PooledByteBufAllocator;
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
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.LengthFieldPrepender;

public final class ControlledEchoServer {
    private static final int MAX_PAYLOAD = 64 * 1024;

    public static void main(String[] args) throws Exception {
        int port = Integer.getInteger("bench.port", 9000);
        int workers = Integer.getInteger("bench.workers", 4);
        boolean noDelay = Boolean.parseBoolean(
                System.getProperty("bench.tcpNoDelay", "true"));
        if (workers < 1) {
            throw new IllegalArgumentException("bench.workers must be positive");
        }

        EventLoopGroup acceptors = new NioEventLoopGroup(1);
        EventLoopGroup ioWorkers = new NioEventLoopGroup(workers);
        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                    .group(acceptors, ioWorkers)
                    .channel(NioServerSocketChannel.class)
                    .childOption(ChannelOption.TCP_NODELAY, noDelay)
                    .childOption(ChannelOption.ALLOCATOR,
                            PooledByteBufAllocator.DEFAULT)
                    .childOption(ChannelOption.WRITE_BUFFER_WATER_MARK,
                            new WriteBufferWaterMark(32 * 1024, 64 * 1024))
                    .childHandler(new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel channel) {
                            channel.pipeline().addLast(
                                    "frameDecoder",
                                    new LengthFieldBasedFrameDecoder(
                                            MAX_PAYLOAD + 4, 0, 4, 0, 4));
                            channel.pipeline().addLast(
                                    "frameEncoder", new LengthFieldPrepender(4));
                            channel.pipeline().addLast(
                                    "echo",
                                    new SimpleChannelInboundHandler<ByteBuf>() {
                                        @Override
                                        protected void channelRead0(
                                                ChannelHandlerContext ctx,
                                                ByteBuf payload) {
                                            ctx.writeAndFlush(
                                                    payload.retainedDuplicate())
                                                    .addListener(
                                                        ChannelFutureListener
                                                            .CLOSE_ON_FAILURE);
                                        }

                                        @Override
                                        public void exceptionCaught(
                                                ChannelHandlerContext ctx,
                                                Throwable cause) {
                                            ctx.close();
                                        }
                                    });
                        }
                    });

            Channel server = bootstrap.bind(port).sync().channel();
            System.out.printf("port=%d workers=%d tcpNoDelay=%s%n",
                    port, workers, noDelay);
            server.closeFuture().sync();
        } finally {
            ioWorkers.shutdownGracefully().syncUninterruptibly();
            acceptors.shutdownGracefully().syncUninterruptibly();
        }
    }
}
```

Các lệnh `.sync()` nằm ở luồng `main`, không trong callback event loop. Không đưa thao tác chờ đồng bộ, ngủ, ghi file chậm hoặc gọi dịch vụ chặn vào `channelRead0`.

`SimpleChannelInboundHandler<ByteBuf>` tự giải phóng thông điệp sau callback. `retainedDuplicate()` giữ thêm một tham chiếu cho đường ghi bất đồng bộ; outbound pipeline xử lý vòng đời tham chiếu được gửi đi. Nếu chỉ ghi `payload` rồi để callback tự release, quyền sở hữu buffer có thể sai khi thao tác ghi chưa hoàn tất. Không thêm `release()` cho buffer đã chuyển quyền sở hữu cho pipeline.

Thành công của write future mô tả kết quả thao tác ghi tại phía Netty tương ứng. Nó không chứng minh ứng dụng đầu kia đã đọc, kiểm tra hoặc xử lý phản hồi. Điểm kết thúc phép đo vẫn phải ở client sau khi nhận đủ và xác minh frame.

Ví dụ dùng chính sách flush cố định. Không suy ra rằng `writeAndFlush` cho từng request luôn tối ưu. Nếu khảo sát batching, hãy tạo biến thử riêng và mô tả lúc nào flush xảy ra.

Server này chưa triển khai đầy đủ chính sách chống khách đọc chậm. Watermark là tín hiệu, không tự giới hạn toàn bộ bộ nhớ chờ ghi. Trước kịch bản slow-reader hoặc vượt năng lực, cần bổ sung backpressure và các giới hạn tương ứng ở ứng dụng.

## 7. Các cấu hình có thể khảo sát

### Số worker event loop

Một `EventLoop` có thể phục vụ nhiều `Channel`. Tăng worker không đồng nghĩa mỗi kết nối được xử lý đồng thời trên nhiều event loop, và không làm một handler chặn trở nên an toàn.

Nhiều luồng hơn có thể tận dụng CPU khi còn dư năng lực, nhưng cũng có thể tăng tranh chấp, chuyển ngữ cảnh và áp lực tài nguyên. Hãy chọn tập giá trị có căn cứ từ CPU/quota thực tế rồi đo; không mặc định gấp đôi luồng sẽ tăng gấp đôi thông lượng.

Giữ số kết nối ổn định để việc phân phối channel giữa event loop không trở thành thay đổi ngoài ý muốn. Nếu chỉ có một kết nối, tăng worker thường không làm phần xử lý của channel đó tự chạy trên nhiều luồng.

### `TCP_NODELAY`

Tùy chọn này liên quan đến hành vi gom các lần gửi nhỏ của TCP. Tác động phụ thuộc kích thước ghi, mẫu request/response, thời điểm flush, RTT và TCP stack.

So sánh ở cùng payload và chính sách flush. Ghi cả độ trễ lẫn lưu lượng hoặc số packet nếu cần phân tích chi phí mạng. Không suy từ echo qua loopback rằng cấu hình có cùng tác động qua mạng thực.

### Allocator và `ByteBuf`

So sánh allocator cần giữ payload, codec và số kết nối ổn định. Cùng đo allocation rate, GC, bộ nhớ trực tiếp và RSS, thay vì chỉ heap.

Pool có thể giữ vùng nhớ để tái sử dụng; bộ nhớ chưa trả ngay về hệ điều hành không đủ để kết luận rò rỉ. Ngược lại, heap ổn định không chứng minh direct memory không tăng. Cần theo dõi xu hướng và đối chiếu với trạng thái kết nối, mức tải và cơ chế quản lý buffer.

Cấu hình phát hiện rò rỉ, mức log và công cụ profiling phải giống nhau giữa A và B. Kiểm tra leak với cấu hình chẩn đoán mạnh có ích, nhưng overhead của nó cần được tách khỏi phép đo hiệu năng đại diện.

### Watermark và backpressure

`WRITE_BUFFER_WATER_MARK` tác động đến trạng thái writable của channel khi lượng ghi chờ vượt hoặc xuống qua các ngưỡng tương ứng. Đây không phải giới hạn cứng ngăn mọi lệnh ghi tiếp theo.

Ứng dụng cần quan sát `channelWritabilityChanged`, giới hạn hàng đợi và quyết định trì hoãn, giảm tốc hoặc từ chối công việc. Đổi watermark mà producer vẫn ghi vô hạn có thể chỉ làm tín hiệu xuất hiện sớm hơn, không giải quyết tích lũy bộ nhớ.

`AUTO_READ` điều khiển việc đọc tự động phía inbound. Nó không trực tiếp giới hạn bộ đệm outbound. Trong một số mô hình phản hồi có thể tạm dừng đọc khi phía ghi bị nghẽn, nhưng cần thiết kế việc bật lại, giới hạn thông điệp đang xử lý và kiểm tra nguy cơ làm giao thức không tiến triển.

### TLS và transport

Nếu kiểm thử TLS, giữ nguyên provider, phiên bản giao thức, cipher, chứng chỉ và chính sách tái sử dụng phiên. Đánh giá riêng chi phí handshake và chi phí truyền dữ liệu trên kết nối đã thiết lập.

Nếu chuyển NIO sang transport native, đó là biến thử riêng với điều kiện hệ điều hành, thư viện và cấu hình tương thích. Không đổi đồng thời transport, TLS provider và worker rồi gán toàn bộ khác biệt cho một lựa chọn.

## 8. Thiết kế đo độ trễ và bộ đếm phía client

Không dùng thời gian đồng hồ lịch để trừ hai mốc trong cùng JVM. Dùng nguồn thời gian đơn điệu như `System.nanoTime()` để đo khoảng thời gian. Không trừ `nanoTime()` giữa hai JVM hoặc hai máy; chúng không có cùng mốc tham chiếu.

Mô hình dữ liệu request có thể gồm:

```text
requestId
scheduledAtNanos     // thời điểm dự kiến phát theo lịch phía client
submittedAtNanos     // thời điểm client thực sự đưa request vào đường gửi
deadlineNanos
completedAtNanos     // sau khi nhận đủ và kiểm tra đúng phản hồi
state                // pending, success, timeout, rejected, failed
```

Tách được:

```text
đợi trước khi gửi = submittedAtNanos - scheduledAtNanos
độ trễ từ lúc gửi = completedAtNanos - submittedAtNanos
độ trễ theo lịch  = completedAtNanos - scheduledAtNanos
```

Chọn mốc chính và giữ nó qua mọi cấu hình. Nếu deadline tính từ lúc định gửi, request chờ quá lâu ở client có thể hết hạn trước lúc thực gửi; phải ghi đúng loại thất bại này.

### Tránh đếm hai lần

Timeout và phản hồi có thể đến sát nhau. Mỗi request chỉ được chuyển sang một trạng thái kết thúc. Nếu mọi cập nhật diễn ra trên event loop của channel, giữ quy tắc đó nhất quán; nếu cập nhật từ nhiều luồng, cần cơ chế đồng bộ phù hợp.

Phản hồi đến sau timeout cần được đếm là phản hồi muộn và giải phóng buffer đúng cách. Không cộng lại vào số request thành công, cũng không để request treo trong bản đồ theo dõi vô hạn.

Khi kết thúc pha phát tải, chờ một khoảng drain có giới hạn để phân loại các request còn chờ theo deadline. Báo riêng thời gian phát tải và thời gian drain; không tự kéo dài mẫu số thông lượng đến khi số liệu trông đẹp hơn.

Có thể báo cả số thành công của nhóm request được phát trong pha đo, sau khi drain, và chuỗi thông lượng hoàn tất trong từng khoảng thời gian. Hai cách này có ranh giới khác nhau; đặt tên rõ, không trộn số hoàn tất của request warm-up vào nhóm request của pha đo.

### Histogram và percentile

Báo ít nhất p50, p95, p99 và số mẫu; dùng p99.9 khi đủ số lượng mẫu để phần đuôi có ý nghĩa. Giá trị tối đa có thể giúp điều tra nhưng không ổn định để dùng đơn độc làm tiêu chí.

Không lấy trung bình p99 của nhiều client rồi gọi là p99 toàn hệ thống. Nếu muốn phân phối chung, hợp nhất histogram tương thích hoặc tổng hợp mẫu theo phương pháp đúng. Histogram cần cùng đơn vị, độ chính xác và miền giá trị đủ rộng; không cắt mẫu vượt miền mà không báo.

Histogram chỉ chứa request thành công sẽ không phản ánh trực tiếp các request timeout. Khi báo percentile dạng này, ghi rõ tập mẫu và đặt tỷ lệ timeout cạnh nó. p99 thấp đi trong khi nhiều request chậm bị timeout có thể là kết quả của việc loại phần đuôi khỏi tập mẫu.

## 9. Bộ chỉ số tối thiểu

| Nhóm | Chỉ số và lý do |
|---|---|
| Tải | Tốc độ dự kiến, tốc độ thực phát, request bị bỏ hoặc từ chối ở client |
| Kết quả | Thành công đúng hạn, timeout, phản hồi sai, lỗi kết nối, phản hồi muộn |
| Thông lượng | Request đúng hạn/giây, payload byte/giây và thời gian đo |
| Độ trễ | Histogram, p50/p95/p99, số mẫu, định nghĩa điểm đầu và cuối |
| CPU | CPU client/server, quota, throttling, độ bận theo luồng nếu có |
| Bộ nhớ | Heap, direct buffer/allocator theo công cụ đang dùng, RSS, GC và allocation |
| Event loop | Độ trễ chạy tác vụ, tác vụ chờ khi có cách quan sát thích hợp |
| Kênh ghi | Số lần và thời gian không writable, dữ liệu chờ ghi theo cách đo đã chọn |
| Mạng | Băng thông, packet, retransmission, lỗi socket hoặc NIC |
| Kết nối | Kết nối đang mở, tạo mới, đóng bất thường và reconnect |

Tên và khả năng truy cập metric phụ thuộc công cụ, phiên bản và transport. Đừng ghi một số là “pending outbound bytes toàn hệ thống” nếu thực tế chỉ quan sát bộ đếm của một channel.

### Đo độ trễ event loop

Có thể lên lịch tác vụ nhẹ theo chu kỳ và đo chênh lệch giữa thời điểm dự kiến với thời điểm thực thi. Chỉ số giúp nhận biết event loop bị chậm phục vụ, nhưng cũng chịu ảnh hưởng GC, scheduler và quá tải CPU.

Tác vụ đo cần ngắn và không ghi log đồng bộ. Giữ cùng chu kỳ quan sát giữa các lượt. Không tạo lượng lớn timer cho từng request chỉ để đo event loop nếu điều đó làm thay đổi đáng kể workload.

### Kiểm tra máy phát tải

Nếu client đạt hết ngân sách CPU, không theo kịp lịch phát hoặc nghẽn mạng trước server, kết quả có thể đang mô tả giới hạn client. Cần xử lý giới hạn này trước khi kết luận server không phục vụ được tải mục tiêu.

Không tăng máy phát tải chỉ cho cấu hình đang muốn thắng. Thay đổi năng lực client cần áp dụng cho toàn bộ nhóm cấu hình so sánh trong vòng thử mới.

## 10. Quy trình chạy từng lượt

### Bước 1: Chốt cấu hình và phiên bản

Lưu phiên bản ứng dụng hoặc mã commit, JDK, Netty, OS/kernel, transport, flags JVM, heap/direct memory limit, CPU/quota và mạng. Lưu cấu hình đã áp dụng, không chỉ giá trị dự kiến truyền vào.

Với socket option quan trọng, đọc giá trị hiệu lực khi API hỗ trợ. Với worker, ghi giá trị dùng để tạo group. Giữ cấu hình log, metric exporter và sampling giống nhau giữa các lượt.

### Bước 2: Kiểm tra chức năng với tải nhỏ

Xác minh framing, payload, request ID, timeout, xử lý ngắt kết nối và vòng đời buffer trước khi tăng tải. `EmbeddedChannel` hữu ích để kiểm tra codec và handler mà không cần socket thật.

Tuy nhiên, `EmbeddedChannel` không đo chi phí TCP, kernel, NIC hay phân phối công việc của event loop thực. Kiểm thử chức năng của nó không thay thế benchmark end-to-end.

### Bước 3: Khởi động và warm-up

Khởi động server/client theo cùng quy tắc. Tạo đủ kết nối, gửi workload warm-up và loại dữ liệu warm-up khỏi báo cáo pha đo.

Warm-up giúp JIT, class loading, pool và cấu trúc ban đầu đạt trạng thái đại diện hơn. Không chọn thời gian chỉ theo cảm giác; quan sát xem thông lượng, độ trễ và tài nguyên đã tương đối ổn định chưa. Nếu thời gian ổn định khác nhau giữa cấu hình, ghi rõ quy tắc bắt đầu pha đo.

### Bước 4: Đo ở mức tải đã định

Có thể dùng 30 giây warm-up và 120 giây đo làm điểm khởi đầu cho bài thực hành. Đây không phải bảo đảm thống kê; workload thực có thể cần dài hơn để quan sát GC, sự kiện định kỳ hoặc đuôi độ trễ.

Đánh dấu rõ lúc bắt đầu/kết thúc trên metric client và server. Thu thập các khoảng thời gian con để thấy xu hướng, thay vì chỉ một số tổng hợp che mất giai đoạn suy giảm.

### Bước 5: Drain, phân loại và kiểm tra tính hợp lệ

Ngừng phát theo lịch, xử lý request còn chờ theo quy tắc đã chốt và đối soát bộ đếm. Mô hình kế toán đơn giản ở cuối lượt:

```text
request dự kiến
    = request được nhận vào phép thử + request không được nhận ở client

request được nhận vào phép thử
    = thành công + timeout + thất bại khác + request chưa được phân loại
```

Các nhóm kết thúc phải loại trừ nhau. Sau drain và phân loại cuối cùng, nhóm chưa phân loại nên bằng 0; nếu khác 0, giải thích rõ lý do. Phản hồi muộn là bộ đếm bổ sung gắn với request đã timeout, không phải nhóm kết thúc mới để cộng thêm vào tổng request.

Nếu client không theo kịp lịch, cấu hình sai hoặc metric thiếu, đánh dấu lượt không hợp lệ theo tiêu chí có trước. Không xóa âm thầm lượt đó; giữ kết quả và lý do loại để người khác đánh giá.

### Bước 6: Khởi động lại và lặp có kiểm soát

Lặp bằng các lần chạy process độc lập để thấy biến thiên giữa lượt. Bắt đầu với ít nhất vài lần cho mỗi cấu hình; tăng số lần nếu chênh lệch gần độ dao động hoặc cần độ tin cậy cao hơn.

Thay thứ tự chạy theo lịch xác định hoặc ngẫu nhiên có seed. Nếu luôn chạy A lúc máy mát và B sau khi máy nóng, thứ tự có thể thành biến gây nhiễu. Khi nghi hiệu ứng tồn lưu như pool, kết nối hay trạng thái hệ điều hành, dùng cùng quy tắc reset và thời gian ổn định cho mọi lượt.

## 11. Ma trận thử: thay một yếu tố mỗi vòng

Vòng khảo sát worker có thể tổ chức như sau:

| Cấu hình | Worker | Kết nối | Payload | Flush | TLS |
|---|---:|---:|---:|---|---|
| A | 4 | 128 | 256 byte | Mỗi request | Tắt |
| B | 8 | 128 | 256 byte | Mỗi request | Tắt |

Mỗi cấu hình cùng chạy ở các mức tải dự kiến, ví dụ 5.000, 10.000, 15.000 và 20.000 request/giây. Cần chọn các mức sau thăm dò để bao phủ vùng nhẹ tải, gần giới hạn và điều kiện muốn đánh giá.

So sánh A và B tại **cùng tải đưa vào** trước khi so sánh thông lượng tối đa. Cấu hình có thông lượng đỉnh cao hơn vẫn có thể vượt ngưỡng p99 ở tải vận hành.

Không chỉ lấy một điểm “max throughput”. Nên vẽ đường tải vào theo p99, tỷ lệ thành công và tài nguyên để thấy điểm bắt đầu tích lũy hàng đợi.

Sau khi chọn worker phù hợp, mở vòng riêng cho `TCP_NODELAY` hoặc batching. Nếu nghi tương tác giữa hai yếu tố, dùng ma trận đủ các tổ hợp liên quan. Khi đó kết luận dựa trên tổ hợp đã đo, không quy mọi hiệu ứng về một yếu tố đơn lẻ.

### Dấu hiệu gần hoặc vượt giới hạn

- Thông lượng hoàn tất tăng chậm hơn tải dự kiến.
- Độ trễ, số request chờ hoặc thời gian không writable tăng theo thời gian.
- Timeout bắt đầu xuất hiện và drain kéo dài.
- CPU/quota, mạng hoặc tài nguyên khác gần giới hạn.
- Tài nguyên không quay về trạng thái ổn định sau khi hạ tải.

CPU thấp không bảo đảm còn nhiều năng lực: một event loop, một khóa, NIC hoặc phụ thuộc bên ngoài có thể là nút thắt. CPU cao cũng không tự chứng minh đã tìm được nút thắt chính; cần đối chiếu các dấu hiệu.

## 12. Đọc kết quả mà không chọn lọc số đẹp

Bảng sau là **dữ liệu giả lập để luyện cách đọc**, không phải kết quả đã đo và không phải khuyến nghị số worker cho Netty. Tất cả lượt có mục tiêu 20.000 request/giây; p99 tính từ thời điểm định gửi trên phản hồi thành công.

| Lượt | Cấu hình | p99 | Hoàn tất đúng hạn trên request dự kiến | CPU server trung bình |
|---|---|---:|---:|---:|
| 1 | A, 4 worker | 8,8 ms | 99,98% | 64% |
| 2 | B, 8 worker | 6,4 ms | 99,98% | 79% |
| 3 | B, 8 worker | 6,7 ms | 99,97% | 80% |
| 4 | A, 4 worker | 9,0 ms | 99,98% | 65% |
| 5 | A, 4 worker | 8,6 ms | 99,97% | 64% |
| 6 | B, 8 worker | 6,5 ms | 99,98% | 79% |

Chỉ với các cột này, có thể nói B có p99 thấp hơn trong các lượt giả lập và dùng CPU cao hơn. Chưa thể xác nhận B đáp ứng toàn bộ tiêu chí vì thiếu bộ nhớ, kết quả kiểm tra client, lỗi chi tiết và các mức tải khác.

Cần ghi cách chuẩn hóa CPU. “80% của toàn máy 8 CPU” khác “80% của một CPU”. Nếu không thống nhất cách tính, bảng CPU không thể so sánh đáng tin cậy.

Một kết luận tốt có dạng:

> Trong môi trường E, tại workload W và mức tải R, cấu hình B đạt điều kiện độ trễ và tỷ lệ hoàn tất đã đặt, với chi phí CPU cao hơn A. Các lượt lặp cho thấy hướng chênh lệch nhất quán. Kết luận chưa bao gồm tải tạo kết nối, TLS và payload lớn.

Nếu chênh lệch cấu hình gần hoặc nhỏ hơn biến thiên giữa các lượt, kết luận phù hợp là chưa đủ bằng chứng để phân biệt. Không chọn lượt nhanh nhất của B rồi so với lượt chậm nhất của A.

Nếu dùng khoảng tin cậy hoặc kiểm định thống kê, cần chọn phương pháp phù hợp với dữ liệu tương quan theo thời gian. Hàng triệu request trong một process không tự động tương đương hàng triệu quan sát độc lập về khác biệt giữa hai cấu hình.

## 13. Lỗi thiết kế thường gặp

| Cách làm | Vì sao gây hiểu sai | Cách sửa |
|---|---|---|
| Chỉ báo request/giây | Có thể tăng thông lượng bằng cách chấp nhận đuôi độ trễ hoặc nhiều lỗi | Đặt cạnh histogram, tỷ lệ hoàn tất và tải dự kiến |
| Ghi log từng request | I/O và format log làm thay đổi đường xử lý | Dùng bộ đếm, histogram và sampling ổn định |
| Thay worker, allocator và payload cùng lúc | Không biết yếu tố tạo khác biệt | Tách vòng thử hoặc thiết kế đủ tổ hợp |
| Đếm mỗi `channelRead` là request | TCP có thể chia/gộp dữ liệu | Đếm frame hoàn chỉnh sau decoder |
| Lấy write future làm điểm hoàn tất | Chưa chứng minh ứng dụng đích nhận và xử lý | Đo sau khi client kiểm tra phản hồi |
| Chỉ nhìn heap | Direct buffer hoặc native memory có thể tăng | Thu thập direct memory, RSS và allocator metric phù hợp |
| Bỏ timeout khỏi mọi báo cáo | Histogram đẹp lên khi request chậm bị loại | Báo timeout và công bố tập mẫu percentile |
| Đặt watermark rồi ghi vô hạn | Watermark chỉ phát tín hiệu | Thực thi giới hạn và phản ứng backpressure |
| Chạy client cùng máy mà không theo dõi client | Tranh chấp tài nguyên làm sai nguyên nhân | Theo dõi cả hai phía, tách máy khi cần |
| Chỉ chạy một lần sau khởi động | Dễ lẫn warm-up và biến thiên môi trường | Warm-up và lặp process độc lập |
| Tăng hàng đợi để giảm từ chối | Đổi lỗi sớm thành chờ lâu, có thể tăng bộ nhớ | Giữ giới hạn, đo thời gian chờ và deadline |
| Profiling nặng ở một cấu hình duy nhất | Overhead quan sát trở thành biến thay đổi | Tách lượt chẩn đoán hoặc áp dụng giống nhau |

Microbenchmark như JMH có thể hữu ích cho một codec hoặc thuật toán nhỏ trong JVM. Nó không tự thay thế phép thử client/server qua socket thật. Cần phân biệt câu hỏi “mỗi lần encode tốn bao nhiêu” với “hệ thống giữ được p99 nào dưới tốc độ đến xác định”.

## 14. Điều chỉnh cho UDP

Nếu chuyển sang UDP, cần thiết kế lại đơn vị công việc và điều kiện thành công. Datagram không tạo bảo đảm giao nhận, thứ tự hoặc chống trùng lặp cho ứng dụng.

Gắn sequence/request ID, đo số datagram phát, nhận, trùng lặp, sai thứ tự và mất. Nếu có phản hồi, ghi timeout và cách ghép request/response. Không coi số lần `send` thành công tại máy gửi là số thông điệp server xử lý thành công.

Giữ kích thước datagram và đặc điểm đường mạng ổn định. Kích thước liên quan MTU và phân mảnh có thể làm kết quả thay đổi lớn; không trộn với thay đổi worker. Metric TCP như retransmission của TCP không áp dụng trực tiếp cho UDP.

Với TCP và UDP, kiểm thử mạng có độ trễ, giới hạn băng thông hoặc mất gói được kiểm soát cần thành kịch bản riêng. Lưu cấu hình mô phỏng mạng cùng kết quả và áp dụng giống nhau cho A/B.

## 15. Hồ sơ kết quả và bài tập hoàn thành

Hồ sơ kết quả nên đủ rõ để người khác chạy lại:

```text
experiment-id
  question-and-acceptance-criteria
  environment-and-versions
  application-revision
  effective-client-and-server-config
  workload-and-seed
  run-order-and-reset-policy
  per-run-counters
  latency-histograms
  time-series-metrics
  invalid-runs-and-reasons
  observations-and-decision
```

Đây là cấu trúc logic của hồ sơ, không bắt buộc tên file hay công cụ lưu. Giữ dữ liệu thô, bộ đếm và histogram bên cạnh diễn giải; chỉ ảnh dashboard thường không đủ để kiểm tra lại cách tổng hợp.

Bài thực hành hoàn thành khi có:

1. Giả thuyết về đúng một cấu hình Netty và tiêu chí thành công định trước.
2. Workload mô tả giao thức, framing, payload, số kết nối, tốc độ, concurrency và deadline.
3. Hai cấu hình A/B cùng môi trường với giá trị hiệu lực được ghi lại.
4. Các lượt lặp có warm-up, pha đo, drain và thứ tự chạy được kiểm soát.
5. Báo cáo tải dự kiến, tải thực phát, tỷ lệ hoàn tất, histogram độ trễ và tài nguyên cả client/server.
6. Kết luận nêu lợi ích, chi phí, độ dao động và phạm vi chưa được đo.

Để mở rộng, thử client đọc chậm với hàng đợi có giới hạn, rồi quan sát writable, bộ nhớ và thời gian phục hồi. Cấu hình nhanh ở tải thuận lợi nhưng tích lũy bộ nhớ không kiểm soát khi nghẽn chưa đáp ứng yêu cầu vận hành ổn định.
