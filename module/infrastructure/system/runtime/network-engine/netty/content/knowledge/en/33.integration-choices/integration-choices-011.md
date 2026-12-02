# Khi chọn Netty trực tiếp hoặc HTTP client/server cấp cao hơn

Khi xây dựng một thành phần giao tiếp mạng trong Java, quyết định quan trọng đầu tiên là chọn mức trừu tượng phù hợp với giao thức và trách nhiệm của ứng dụng. Netty cung cấp các khối xây dựng ở mức mạng: event loop, channel, pipeline, codec và buffer. Một HTTP client hoặc server cấp cao hơn thường cung cấp sẵn mô hình request/response, quản lý kết nối, API xử lý nội dung và những quy ước phù hợp với ứng dụng.

Hai hướng này không phải lúc nào cũng loại trừ nhau. Nhiều thư viện cấp cao sử dụng Netty làm transport ở bên dưới. Chẳng hạn, Reactor Netty cung cấp API HTTP dựa trên Netty; Spring WebFlux có thể dùng Reactor Netty làm máy chủ mặc định khi cấu hình dependency tương ứng; gRPC Java có transport dựa trên Netty. Khi dùng các API đó, ứng dụng làm việc ở mức HTTP hoặc RPC và thường không cần tự quản lý Channel, ByteBuf hay pipeline.

Vì vậy, câu hỏi thực tế là: ứng dụng cần kiểm soát đến tầng nào, và nhóm phát triển có muốn sở hữu những trách nhiệm ở tầng đó hay không?

## 1. Phân biệt các mức trừu tượng

Một kết nối mạng có thể được nhìn qua nhiều lớp. Mỗi lớp giải quyết một nhóm vấn đề khác nhau:

| Mức | Trách nhiệm chính | Ví dụ |
|---|---|---|
| Transport và I/O | Mở kết nối, nhận và gửi byte, xử lý socket và sự kiện I/O | TCP, UDP, Java NIO |
| Networking toolkit | Quản lý channel, event loop, pipeline, codec và buffer | Netty |
| Protocol client/server | Thực hiện giao thức và cung cấp API phù hợp với giao thức | Java HttpClient, OkHttp, Apache HttpClient, gRPC Java |
| Application framework | Định tuyến, binding dữ liệu, middleware, dependency injection và tích hợp nghiệp vụ | Spring MVC, Spring WebFlux, Vert.x |

Netty không tự biến một socket thành một REST API hoàn chỉnh. Khi dùng Netty trực tiếp, lập trình viên thường phải ghép các handler và codec để xử lý framing, xác thực thông điệp, trạng thái kết nối và phản hồi. Netty cung cấp công cụ để xây dựng những thành phần này một cách bất đồng bộ.

Một thư viện HTTP cấp cao thường đã giải quyết nhiều chi tiết của HTTP như phân tích request/response, header, trạng thái, body, kết nối keep-alive và một phần quản lý pool. Framework server còn có thể cung cấp routing, filter, validation và tích hợp với tầng nghiệp vụ. Phạm vi cụ thể phụ thuộc thư viện; timeout, retry, giới hạn body và quản lý pool vẫn cần được cấu hình có chủ đích.

Điểm cần nhớ là API cấp cao không đồng nghĩa với blocking. Java HttpClient có API bất đồng bộ; Spring WebClient và nhiều thư viện khác cũng hỗ trợ mô hình reactive hoặc asynchronous. Ngược lại, dùng Netty không tự động làm cho toàn bộ ứng dụng bất đồng bộ nếu handler gọi JDBC hoặc API blocking ngay trên event loop.

## 2. Khi nào nên dùng Netty trực tiếp?

Netty trực tiếp phù hợp khi yêu cầu của ứng dụng nằm gần tầng transport hoặc protocol và các abstraction HTTP thông thường không biểu đạt đủ yêu cầu.

### 2.1. Giao thức riêng hoặc giao thức không phải HTTP

Hãy cân nhắc Netty khi cần xây dựng hoặc tích hợp:

- Giao thức TCP nhị phân riêng, giao thức thiết bị hoặc giao thức nội bộ có quy tắc framing đặc thù.
- Server nhận kết nối dài hạn, trao đổi thông điệp liên tục hoặc quản lý nhiều trạng thái theo từng kết nối.
- UDP cho telemetry, discovery, game hoặc dữ liệu thời gian thực, khi đặc tính mất gói và thứ tự gói được xử lý ở tầng ứng dụng.
- Proxy, gateway, tunnel hoặc broker cần quan sát và chuyển tiếp dữ liệu ở mức byte hay frame.
- WebSocket hoặc một giao thức streaming cần pipeline và codec tùy biến sâu.

Với TCP, một lần đọc từ socket không tương ứng với một thông điệp ứng dụng. Một thông điệp có thể đến thành nhiều lần đọc, hoặc nhiều thông điệp có thể đến trong cùng một lần đọc. Nếu giao thức dùng độ dài cố định, delimiter hoặc trường độ dài ở header, ứng dụng phải giải mã framing đúng cách. Các decoder của Netty giúp xử lý việc này trong pipeline.

### 2.2. Cần điều khiển pipeline và vòng đời kết nối

Netty cho phép tổ chức các bước xử lý thành ChannelPipeline. Một pipeline có thể gồm TLS handler, decoder, encoder, xác thực giao thức, kiểm tra thông điệp và handler nghiệp vụ. Thứ tự handler quyết định thứ tự xử lý inbound và outbound, vì vậy cần thiết kế và kiểm thử rõ ràng.

Netty trực tiếp hữu ích khi cần:

- Tùy biến codec hoặc thêm một bước xử lý ở giữa luồng dữ liệu.
- Quản lý trạng thái gắn với từng Channel.
- Điều chỉnh chiến lược đọc/ghi, giới hạn buffer và phản ứng với tình trạng channel không còn writable.
- Tích hợp một transport hoặc giao thức đặc thù.
- Kiểm soát chi tiết việc cấp phát, chia sẻ và giải phóng ByteBuf.

### 2.3. Có bằng chứng rằng cần tối ưu ở tầng thấp

Nếu profiling cho thấy chi phí trong transport, sao chép dữ liệu, cấp phát bộ nhớ hoặc xử lý giao thức là nút thắt chính, Netty có thể cung cấp mức kiểm soát cần thiết để cải thiện. Tuy nhiên, chỉ số kết nối đồng thời cao hoặc mong muốn giảm latency chưa đủ để kết luận cần dùng Netty trực tiếp.

Phải đo trên workload gần với thực tế: kích thước và phân bố thông điệp, số kết nối, tỷ lệ đọc/ghi, TLS, tải CPU, áp lực bộ nhớ, độ trễ p95/p99 và hành vi khi downstream chậm. Một HTTP client cấp cao được cấu hình đúng có thể đáp ứng tốt hơn một triển khai Netty tự viết nhưng thiếu pool, timeout hoặc quản lý backpressure.

### 2.4. Nhóm sẵn sàng sở hữu các chi tiết vận hành

Netty cung cấp primitive, nhưng nhóm ứng dụng phải thiết kế phần lớn hành vi ở phía trên. Những trách nhiệm thường phải tự giải quyết gồm:

- Framing, validation, giới hạn kích thước frame và xử lý dữ liệu không hợp lệ.
- Quản lý trạng thái kết nối, timeout, heartbeat, idle connection và graceful shutdown.
- Chiến lược reconnect, retry, giới hạn số kết nối và giới hạn hàng đợi.
- TLS, xác minh chứng thư, cấu hình cipher/protocol và vòng đời chứng thư.
- Quản lý ByteBuf và reference counting ở mọi nhánh xử lý.
- Backpressure khi producer gửi nhanh hơn khả năng xử lý hoặc ghi của consumer.
- Metrics, tracing, log, phân loại lỗi và chẩn đoán sự cố.

Nếu nhóm không có nhu cầu thực sự ở tầng này, chi phí xây dựng và duy trì thường lớn hơn lợi ích.

## 3. Khi nào nên chọn HTTP client/server cấp cao hơn?

Với phần lớn ứng dụng trao đổi dữ liệu qua HTTP/JSON hoặc gọi API của hệ thống khác, thư viện HTTP cấp cao là lựa chọn tự nhiên. Nó giúp nhóm tập trung vào hợp đồng API, xác thực, dữ liệu và logic nghiệp vụ.

### 3.1. HTTP client cho lời gọi API thông thường

Một số lựa chọn phổ biến:

| Lựa chọn | Phù hợp khi |
|---|---|
| Java HttpClient | Muốn dùng API chuẩn của JDK hiện đại, hỗ trợ HTTP/1.1 và HTTP/2, có cả send đồng bộ và sendAsync bất đồng bộ |
| OkHttp | Cần HTTP client gọn, API dễ dùng và khả năng quản lý kết nối phù hợp cho ứng dụng Java/Kotlin |
| Apache HttpClient 5 | Cần nhiều tùy chọn cấu hình HTTP client, connection manager và tích hợp trong hệ sinh thái Apache |
| Spring WebClient | Ứng dụng Spring cần API HTTP linh hoạt, hỗ trợ reactive và tích hợp với kiểu dữ liệu của Spring |

Chọn thư viện theo yêu cầu xác thực, proxy, cookie, HTTP/2, streaming body, connection pooling, timeout, observability và cách tích hợp với framework hiện tại. Không giả định rằng mọi tính năng đều bật sẵn hoặc có hành vi giống nhau giữa các thư viện.

### 3.2. HTTP server cho API nghiệp vụ

Với REST API thông thường, framework server giúp giảm lượng mã phải tự quản lý:

- Spring MVC phù hợp với mô hình Servlet phổ biến, controller và xử lý request theo kiểu imperative. Ứng dụng thường chạy trên một Servlet container như Tomcat.
- Spring WebFlux phù hợp khi cần mô hình reactive/non-blocking và tích hợp với các API reactive. Reactor Netty là một lựa chọn server phổ biến trong cấu hình WebFlux.
- Vert.x cung cấp mô hình event-driven và API bất đồng bộ cho ứng dụng cần xử lý nhiều kết nối.

Chọn framework theo mô hình lập trình, thư viện phụ thuộc và cách hệ thống xử lý I/O. Nếu phần lớn tầng nghiệp vụ vẫn dùng JDBC blocking, chuyển sang reactive chỉ để có API bất đồng bộ có thể làm tăng độ phức tạp mà không cải thiện thông lượng.

### 3.3. Dùng giao thức chuyên biệt qua API cấp cao

Nếu hợp đồng hệ thống là RPC với protobuf, deadline và status rõ ràng, hãy cân nhắc gRPC Java. Ứng dụng thường làm việc với stub và service API; transport Netty có thể nằm bên dưới mà không yêu cầu nhóm tự xây dựng pipeline Netty.

Tương tự, nếu yêu cầu là WebSocket ở mức ứng dụng, một framework có hỗ trợ WebSocket có thể đáp ứng đủ. Chỉ đi xuống Netty trực tiếp khi cần tùy biến sâu về transport, codec hoặc vòng đời kết nối.

## 4. Bảng lựa chọn theo tình huống

| Tình huống | Hướng khởi đầu nên cân nhắc | Lý do và điểm cần kiểm tra |
|---|---|---|
| Gọi REST API từ service Java | Java HttpClient, OkHttp, Apache HttpClient hoặc Spring WebClient | HTTP client đã xử lý giao thức; cấu hình pool, timeout, TLS, body limit và retry |
| Xây dựng REST API nghiệp vụ | Spring MVC hoặc Spring WebFlux | Có routing và tích hợp tầng ứng dụng; chọn mô hình blocking/reactive theo toàn bộ stack |
| Giao tiếp RPC bằng protobuf | gRPC Java | API RPC và sinh mã từ schema; kiểm tra deadline, giới hạn message và chiến lược retry |
| TCP với giao thức nhị phân riêng | Netty trực tiếp | Cần framing, codec, trạng thái kết nối và điều khiển pipeline |
| UDP hoặc xử lý datagram đặc thù | Netty trực tiếp hoặc thư viện chuyên biệt | Cần hiểu giới hạn datagram, mất gói, thứ tự và cơ chế xử lý ở tầng ứng dụng |
| WebSocket thông thường | Framework hoặc thư viện WebSocket cấp cao | Đủ abstraction cho session và message; không cần tự quản lý toàn bộ pipeline |
| Proxy hoặc gateway cần biến đổi frame/byte | Netty trực tiếp hoặc một proxy chuyên dụng | Cần kiểm soát luồng dữ liệu, backpressure, timeout và giới hạn tài nguyên |
| Chỉ cần tăng số kết nối đồng thời | Đo và tối ưu giải pháp hiện có trước | Concurrency đơn lẻ không chứng minh Netty trực tiếp là cần thiết |

Đây là hướng khởi đầu, không phải quy tắc cứng. Một hệ thống có thể dùng nhiều mức abstraction: HTTP API dùng framework cấp cao, còn một connector TCP riêng dùng Netty.

## 5. Quy trình ra quyết định

### Bước 1: Chốt giao thức và hợp đồng dữ liệu

Trả lời các câu hỏi:

1. Hệ thống dùng HTTP/1.1, HTTP/2, gRPC, WebSocket, TCP, UDP hay giao thức riêng?
2. Message có cấu trúc chuẩn hay framing do ứng dụng định nghĩa?
3. Kết nối ngắn hạn hay dài hạn? Có cần multiplexing, streaming hoặc broadcast không?
4. Có yêu cầu tương thích với client/server bên ngoài hoặc tiêu chuẩn đã có không?

Nếu hợp đồng là HTTP hoặc gRPC tiêu chuẩn, bắt đầu từ API giao thức cấp cao. Nếu cần định nghĩa cách đóng khung byte hoặc điều khiển socket riêng, đánh giá Netty trực tiếp.

### Bước 2: Viết rõ yêu cầu phi chức năng

Định lượng số kết nối đồng thời, request/second, thông lượng byte, kích thước message, latency p95/p99, ngân sách CPU/bộ nhớ, thời gian phục hồi và hành vi khi downstream chậm. Ghi rõ yêu cầu TLS, xác thực, proxy, giới hạn payload và thời gian chờ.

Các con số này giúp xác định vấn đề cần giải quyết. Ví dụ, nếu latency chủ yếu đến từ truy vấn cơ sở dữ liệu, thay HTTP client bằng Netty sẽ không xử lý được nút thắt đó.

### Bước 3: So sánh phần abstraction đã có với phần phải tự xây

Lập danh sách các khả năng bắt buộc: connection pool, timeout kết nối và request, cancellation, retry có điều kiện, TLS, DNS, giới hạn body/frame, streaming, backpressure, metrics, tracing và graceful shutdown. Kiểm tra cách thư viện đáp ứng từng yêu cầu và phần cấu hình còn thiếu.

Với Netty trực tiếp, đánh giá thêm framing, codec, reference counting, quản lý event loop, giới hạn write buffer và xử lý lỗi protocol. Đây là chi phí thực tế của lựa chọn.

### Bước 4: Đánh giá năng lực duy trì

Xem xét kinh nghiệm của nhóm với asynchronous programming, concurrency, memory management và vận hành production. Cần có người chịu trách nhiệm khi xuất hiện memory leak, event loop bị block, connection churn hoặc backpressure không được xử lý đúng.

Một abstraction cấp cao thường giảm số khái niệm mà phần lớn thành viên phải thao tác mỗi ngày. Netty trực tiếp phù hợp khi quyền kiểm soát bổ sung có giá trị đủ lớn để biện minh cho kỹ năng và quy trình vận hành cần thiết.

### Bước 5: Làm prototype và benchmark công bằng

Tạo hai prototype cho cùng hợp đồng và cùng workload nếu hiệu năng là lý do lựa chọn. Dùng cùng payload, TLS, số kết nối, thời gian chạy, giới hạn tài nguyên và cách đo. Đo throughput, latency p50/p95/p99, CPU, heap, direct memory, số lần GC, lỗi timeout và hành vi khi downstream chậm.

Không chỉ benchmark đường đi thành công. Hãy thử payload quá lớn, kết nối bị ngắt, server phản hồi chậm, burst traffic và shutdown khi còn request. Chọn giải pháp đạt yêu cầu với chi phí vận hành và độ phức tạp thấp hơn.

## 6. Ví dụ: gọi HTTP bằng API cấp cao

Với một lời gọi HTTP thông thường, Java HttpClient cho phép gửi request bất đồng bộ mà không cần tự tạo Channel hay quản lý ByteBuf:

~~~java
HttpClient client = HttpClient.newBuilder()
    .connectTimeout(Duration.ofSeconds(3))
    .version(HttpClient.Version.HTTP_2)
    .build();

HttpRequest request = HttpRequest.newBuilder()
    .uri(URI.create("https://api.example.com/orders/42"))
    .timeout(Duration.ofSeconds(5))
    .header("Accept", "application/json")
    .GET()
    .build();

CompletableFuture<HttpResponse<String>> responseFuture =
    client.sendAsync(request, HttpResponse.BodyHandlers.ofString());

responseFuture.thenApply(response -> {
    if (response.statusCode() / 100 != 2) {
        throw new CompletionException(
            new IllegalStateException("HTTP status: " + response.statusCode()));
    }
    return response.body();
}).thenAccept(this::processResponse)
  .exceptionally(error -> {
      log.error("HTTP request failed", error);
      return null;
  });
~~~

Ví dụ giả định các import, logger và phương thức processResponse đã được khai báo. Java HttpClient có từ JDK 11. Cấu hình HTTP/2 là lựa chọn phiên bản mong muốn; phiên bản thực tế còn phụ thuộc khả năng thương lượng với server. Hãy tái sử dụng một HttpClient phù hợp thay vì tạo client mới cho mỗi request để tận dụng quản lý kết nối.

connectTimeout giới hạn thời gian thiết lập kết nối; timeout trên HttpRequest giới hạn thời gian cho request. BodyHandlers.ofString đọc toàn bộ body vào bộ nhớ, do đó cần chọn body handler dạng streaming khi xử lý nội dung lớn. Callback hoàn tất future cũng không nên thực hiện tác vụ blocking kéo dài; hãy chuyển công việc blocking sang executor có giới hạn.

Ở đây ứng dụng vẫn phải quyết định cách xử lý status code, lỗi, xác thực, retry và timeout nghiệp vụ. Tuy vậy, nó không phải tự phân tích HTTP frame hoặc quản lý reference count của buffer.

## 7. Ví dụ: TCP server dùng Netty trực tiếp

Khi giao thức là TCP riêng với message kết thúc bằng newline, Netty cho phép lắp decoder, encoder và handler theo pipeline:

~~~java
EventLoopGroup boss = new NioEventLoopGroup(1);
EventLoopGroup workers = new NioEventLoopGroup();

try {
    ServerBootstrap bootstrap = new ServerBootstrap();
    bootstrap.group(boss, workers)
        .channel(NioServerSocketChannel.class)
        .childHandler(new ChannelInitializer<SocketChannel>() {
            @Override
            protected void initChannel(SocketChannel channel) {
                channel.pipeline()
                    .addLast(new DelimiterBasedFrameDecoder(
                        8 * 1024, Delimiters.lineDelimiter()))
                    .addLast(new StringDecoder(StandardCharsets.UTF_8))
                    .addLast(new StringEncoder(StandardCharsets.UTF_8))
                    .addLast(new SimpleChannelInboundHandler<String>() {
                        @Override
                        protected void channelRead0(
                                ChannelHandlerContext context, String message) {
                            context.writeAndFlush("OK " + message + "\r\n");
                        }
                    });
            }
        });

    Channel serverChannel = bootstrap.bind(9000).sync().channel();
    serverChannel.closeFuture().sync();
} finally {
    workers.shutdownGracefully().sync();
    boss.shutdownGracefully().sync();
}
~~~

Đây là ví dụ minh họa; các import và xử lý lỗi ở cấp ứng dụng được lược bỏ. Decoder tách frame theo delimiter nên ứng dụng không giả định mỗi lần socket đọc được đúng một message. Giới hạn 8 KiB giúp chặn frame quá lớn trước khi chuyển thành String. Trong production, cần xác định rõ encoding, quy tắc escape, xác thực message, phản hồi lỗi và chính sách đóng kết nối.

Netty tạo một nhóm event loop nhận kết nối và một nhóm xử lý các channel con. Các handler được gọi trên event loop gắn với channel. Vì vậy, channelRead0 phải hoàn tất nhanh và không gọi trực tiếp JDBC, thao tác file blocking hoặc chờ một future bằng cách block. Nếu cần công việc blocking, chuyển nó sang executor có giới hạn rồi đưa kết quả trở lại đúng event loop khi cập nhật channel.

Ví dụ này cho thấy quyền kiểm soát của Netty đi kèm trách nhiệm. Ứng dụng phải định nghĩa giao thức, giới hạn tài nguyên, vòng đời server và cách phản ứng khi client gửi dữ liệu chậm hoặc không hợp lệ.

## 8. Các rủi ro cần kiểm soát

### 8.1. Chặn event loop

Một event loop thường phục vụ nhiều channel. Nếu một handler gọi API blocking hoặc thực hiện phép tính kéo dài, các channel khác trên event loop đó cũng bị trì hoãn. Dấu hiệu có thể là latency tăng đột ngột dù CPU tổng thể chưa đạt mức tối đa.

Giữ handler ngắn, tránh chờ đồng bộ và dùng executor có giới hạn cho tác vụ blocking. Không tạo một thread mới cho mỗi message như cách khắc phục mặc định; cách đó có thể chuyển vấn đề sang thread exhaustion và context switching.

### 8.2. Quản lý ByteBuf và reference counting

ByteBuf có thể dùng bộ nhớ heap hoặc direct và thường được quản lý bằng reference counting. Handler phải tuân theo quy tắc sở hữu: release khi không còn dùng, retain khi chuyển quyền sử dụng sang một luồng xử lý khác cần giữ buffer lâu hơn. Không giữ tham chiếu tới buffer đã được release.

SimpleChannelInboundHandler thường tự release message reference-counted sau khi callback kết thúc. Với ChannelInboundHandlerAdapter hoặc khi chuyển message sang nơi khác, cần kiểm tra rõ ai chịu trách nhiệm release. Kiểm thử leak detection trong môi trường phù hợp và quan sát direct memory khi chạy tải.

### 8.3. Backpressure và giới hạn bộ nhớ

Nếu tốc độ tạo dữ liệu lớn hơn tốc độ ghi ra socket, hàng đợi outbound có thể tăng và tiêu thụ bộ nhớ. Kiểm tra trạng thái Channel.isWritable(), xử lý sự kiện channelWritabilityChanged và cấu hình write buffer watermarks phù hợp. Ở tầng ứng dụng, cần giới hạn hàng đợi và có chính sách giảm tải, từ chối hoặc tạm dừng đọc.

Đối với HTTP client cấp cao, cũng cần giới hạn số request đồng thời, kích thước body và số kết nối trong pool. Dùng API bất đồng bộ không có nghĩa là có thể tạo số lượng request không giới hạn.

### 8.4. Retry, timeout và vòng đời kết nối

Timeout phải phản ánh deadline của nghiệp vụ và được áp dụng ở đúng tầng: DNS, connect, TLS handshake, response hoặc toàn bộ request. Retry chỉ phù hợp khi lỗi có thể phục hồi và thao tác an toàn để thử lại. Với thao tác ghi, cần idempotency key hoặc cơ chế chống thực thi lặp.

Với kết nối dài hạn, cần có chính sách idle timeout, heartbeat, phát hiện peer đã ngắt kết nối, reconnect có backoff và jitter, giới hạn reconnect đồng thời và graceful shutdown. Không để các vòng reconnect tạo tải đột biến khi một dependency ngừng hoạt động.

### 8.5. TLS và quan sát hệ thống

TLS cần xác minh chứng thư và hostname đúng cách, quản lý trust store, thời hạn chứng thư và quy trình cập nhật cấu hình. Không tắt xác minh chứng thư để xử lý lỗi môi trường.

Ở cả hai mức abstraction, cần ghi nhận latency, timeout, số kết nối, pool saturation, lỗi handshake, tỷ lệ response theo status và lượng dữ liệu. Tránh ghi token, dữ liệu cá nhân hoặc toàn bộ payload nhạy cảm vào log. Với Netty trực tiếp, bổ sung metrics về event loop, pending tasks, channel writability và direct memory khi phù hợp.

## 9. Những lựa chọn dễ gây tốn kém

- Chọn Netty chỉ vì nghe nói nhanh hơn. Nếu chưa đo và xác định bottleneck, nhóm có thể nhận thêm chi phí quản lý protocol mà không cải thiện SLA.
- Tự viết HTTP server bằng Netty cho một CRUD API thông thường dù framework hiện tại đã đáp ứng yêu cầu. Khi đó nhóm phải tự xây routing, body handling, validation, error mapping và nhiều chính sách vận hành.
- Dùng WebClient hoặc API reactive nhưng gọi JDBC blocking ngay trên luồng xử lý event loop. Cần chọn stack I/O nhất quán hoặc cô lập tác vụ blocking.
- Bỏ qua giới hạn frame, body, kết nối và hàng đợi. Một client gửi dữ liệu chậm hoặc payload quá lớn có thể chiếm tài nguyên trong thời gian dài.
- Retry đồng thời ở nhiều tầng mà không có ngân sách retry chung. Điều này có thể khuếch đại sự cố của dependency.
- Tạo abstraction nội bộ quá sớm để che Netty nhưng vẫn để mọi thành phần phải hiểu Channel, ByteBuf và lifecycle. Abstraction chỉ có ích khi nó giảm được khái niệm và trách nhiệm mà người dùng API phải nắm.

## 10. Sơ đồ quyết định

~~~mermaid
flowchart TD
    A["Xác định giao thức và yêu cầu"] --> B{"HTTP hoặc gRPC tiêu chuẩn?"}
    B -- "Có" --> C{"API cấp cao đáp ứng yêu cầu?"}
    C -- "Có" --> D["Chọn HTTP client/server hoặc gRPC API"]
    C -- "Không" --> E{"Cần kiểm soát transport, frame hoặc pipeline?"}
    B -- "Không" --> E
    E -- "Có" --> F["Đánh giá Netty trực tiếp"]
    E -- "Không" --> G["Tìm thư viện chuyên biệt phù hợp"]
    D --> H["Prototype, cấu hình vận hành và đo tải"]
    F --> H
    G --> H
    H --> I{"Đạt SLA và vận hành được?"}
    I -- "Có" --> J["Chốt lựa chọn và tài liệu hóa"]
    I -- "Không" --> K["Xác định bottleneck và thử lại"]
    K --> H
~~~

Sơ đồ là cách thu hẹp lựa chọn, không thay thế việc kiểm tra yêu cầu cụ thể. Nếu API cấp cao đáp ứng giao thức và SLA, hãy giữ ứng dụng ở mức abstraction đó. Nếu cần điều khiển byte, frame, transport hoặc pipeline, Netty trực tiếp là một lựa chọn đáng đánh giá.

## 11. Nguyên tắc lựa chọn

Với lời gọi REST, API nghiệp vụ và giao tiếp HTTP tiêu chuẩn, hãy bắt đầu bằng HTTP client/server cấp cao. Chọn thư viện theo mô hình đồng bộ hay bất đồng bộ, khả năng streaming, pool, TLS, timeout, observability và mức độ phù hợp với framework hiện tại.

Chọn Netty trực tiếp khi sản phẩm thực sự cần giao thức riêng, TCP/UDP, pipeline tùy biến hoặc quyền kiểm soát transport và bộ nhớ ở mức thấp. Trước khi đưa vào production, nhóm phải có thiết kế cho framing, ByteBuf ownership, event loop, backpressure, timeout, TLS, graceful shutdown và metrics.

Đừng xem việc dùng Netty là mục tiêu hiệu năng tự thân. Hãy chọn mức abstraction nhỏ nhất có thể đáp ứng giao thức, SLA và yêu cầu vận hành; dùng benchmark đại diện để chứng minh khi cần đi xuống tầng thấp hơn. Cũng cần nhớ rằng một API cấp cao có thể đang chạy trên Netty bên dưới, nên lựa chọn thường là lựa chọn cách ứng dụng tương tác với networking stack.
