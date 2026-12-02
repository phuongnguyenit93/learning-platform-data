# Xác định công việc phù hợp để chạy trên EventLoop

## 1. Bài toán: một thao tác nghiệp vụ có thể làm chậm hàng nghìn kết nối

Netty là framework mạng bất đồng bộ: một số lượng nhỏ luồng EventLoop có thể quản lý rất nhiều Channel. Mỗi Channel được gắn với một EventLoop để xử lý các sự kiện I/O và các tác vụ của pipeline. **Một EventLoop có thể phục vụ nhiều Channel**, vì vậy thời gian mà một handler giữ luồng sẽ làm chậm cả các Channel khác đang chờ trên cùng EventLoop.

Giả sử một server nhận yêu cầu tra cứu đơn hàng:

1. Nhận và giải mã frame TCP thành yêu cầu.
2. Kiểm tra độ dài, mã lệnh và quyền truy cập sơ bộ.
3. Truy vấn JDBC lấy trạng thái đơn hàng.
4. Mã hóa và gửi phản hồi.

Bước 1, bước 2 và phần mã hóa phản hồi nhỏ thường có thể thực hiện nhanh ngay trên EventLoop. Bước 3 dùng JDBC đồng bộ có thể chờ kết nối, đợi cơ sở dữ liệu hoặc bị nghẽn bởi mạng. Nếu gọi JDBC ngay trong channelRead, luồng EventLoop bị giữ trong suốt thời gian chờ và không tiếp tục phục vụ các Channel khác như bình thường.

Mục tiêu của bài học trong module **RUNTIME_NETWORK_ENGINE_NETTY** là chọn đúng nơi chạy từng tác vụ nghiệp vụ khi xây dựng client/server bất đồng bộ với Netty, duy trì khả năng phản hồi của EventLoop và kiểm soát tải. Cần hiểu cả hai nhóm rủi ro: **chờ đợi/blocking** và **tính toán liên tục nhưng chiếm CPU quá lâu**.

## 2. EventLoop thực sự phải làm những gì?

Một vòng lặp sự kiện điển hình của Netty phối hợp xử lý các sự kiện socket, chạy callback trong ChannelPipeline, thực thi các task đã gửi vào executor và các task được lên lịch. Trong cấu hình pipeline thông thường, callback như channelRead, channelActive và handlerAdded chạy trên EventLoop của Channel, trừ khi handler được gắn với một EventExecutorGroup riêng.

Những việc EventLoop làm tốt có ba đặc điểm:

- **Không chờ tài nguyên bên ngoài**: không đợi database, filesystem, HTTP blocking client, lock đang tranh chấp hoặc Future chưa hoàn tất.
- **Ngắn và có giới hạn**: số phép tính và lượng dữ liệu phải xử lý có thể dự đoán; tác vụ hoàn thành sớm để EventLoop quay lại xử lý Channel khác.
- **Gắn với trạng thái I/O và pipeline**: cập nhật trạng thái giao thức, chọn handler, điều chỉnh autoRead, enqueue write, thực hiện callback của tác vụ đã hoàn tất.

Không phải mọi mã Java nằm trong handler đều phải chạy trên EventLoop. Tên phương thức channelRead0 hay việc sử dụng API Netty không khiến một tác vụ tự động trở thành bất đồng bộ. Ví dụ, gọi một DAO đồng bộ bên trong channelRead0 vẫn là blocking dù server sử dụng NioEventLoopGroup.

### Phân loại bằng ví dụ

| Công việc | Có nên chạy trực tiếp trên EventLoop? | Điều kiện hoặc hướng xử lý |
|---|---|---|
| Kiểm tra độ dài frame, magic number, phiên bản giao thức | Thường có | Kiểm tra ngắn, không duyệt dữ liệu khổng lồ |
| Định tuyến lệnh, tra cứu cấu hình nhỏ trong bộ nhớ | Thường có | Dữ liệu đã sẵn có; tránh lock tranh chấp |
| Cập nhật trạng thái Channel, gửi write/flush | Có | Không gọi sync/await để chờ kết quả |
| Parse JSON nhỏ, đã giới hạn kích thước và độ sâu | Có điều kiện | Đo chi phí thực tế; parse payload lớn cần xử lý riêng |
| Truy vấn JDBC/JPA đồng bộ | Không | Offload sang pool cho blocking I/O, hoặc dùng client thực sự bất đồng bộ |
| Gọi REST qua client đồng bộ, đọc/ghi file đồng bộ | Không | Dùng API non-blocking hoặc executor phù hợp |
| Hash mật khẩu, nén dữ liệu lớn, chạy thuật toán tối ưu hóa | Thường không | CPU-intensive; chuyển sang pool CPU có giới hạn |
| Tạo báo cáo, xuất CSV lớn, xử lý hàng triệu bản ghi | Không | Chạy background job/worker; trả kết quả sau |
| Ghi log đồng bộ ra đĩa với volume lớn | Không | Cấu hình logging bất đồng bộ hoặc hạn chế công việc trên luồng I/O |

**Lưu ý:** Không có ngưỡng tuyệt đối kiểu “dưới 10 ms thì an toàn”. Một tác vụ mất 2 ms có thể gây vấn đề nghiêm trọng nếu được gọi hàng nghìn lần mỗi giây trên cùng EventLoop.

## 3. Cách quyết định vị trí thực thi một tác vụ

### Câu hỏi 1: Có thể chờ ngoài CPU hay không?

Hãy kiểm tra đường đi thực tế của mã, kể cả thư viện bên dưới:

- Có gọi Thread.sleep, Future.get, CompletableFuture.join, CountDownLatch.await, BlockingQueue.take hoặc một phương thức I/O đồng bộ không?
- Có thể chờ pool kết nối, semaphore, synchronized/lock, cache miss phải truy vấn từ xa hay DNS đồng bộ không?
- Có chờ callback của chính EventLoop bằng sync/await không? Trường hợp này còn có nguy cơ deadlock.

Chỉ cần **có khả năng chờ không được khống chế**, hãy xem tác vụ đó là ứng viên phải chuyển ra khỏi EventLoop. Đưa lệnh gọi blocking vào một lambda không làm nó bất đồng bộ; chỉ khi lambda được chạy trên executor khác và EventLoop không đợi kết quả, EventLoop mới không bị giữ bởi phần việc ấy.

### Câu hỏi 2: Tác vụ có chiếm CPU quá lâu hoặc thời gian tăng theo dữ liệu không?

Một thuật toán không chờ I/O vẫn có thể làm EventLoop bị “đói” thời gian:

- Parse một JSON vài trăm byte khác với parse tài liệu hàng chục MB.
- Kiểm tra vài field khác với kiểm tra hàng triệu phần tử.
- Tính checksum của header nhỏ khác với hash cả file lớn.
- Regex có thể xử lý rất chậm trên một số input; payload không tin cậy cần giới hạn độ dài và độ phức tạp.

Hãy quan sát cả **trường hợp xấu nhất**, không chỉ thời gian trung bình. Một tác vụ đôi lúc kéo dài 100 ms có thể làm p99 latency của nhiều kết nối tăng vọt dù trung bình nhìn có vẻ ổn.

### Câu hỏi 3: Chi phí nhân với tần suất có vừa ngân sách EventLoop không?

Ước lượng sơ bộ:

~~~text
CPU tiêu thụ mỗi giây ≈ số lần xử lý/giây × thời gian CPU mỗi lần

Ví dụ: 2.000 message/giây × 0,4 ms/message = 800 ms CPU/giây
~~~

Đây đã là khoảng 80% thời gian của **một luồng** chỉ để xử lý tác vụ này; EventLoop còn phải đọc/ghi socket và phục vụ các Channel khác. Con số chỉ là ví dụ để suy luận; thực tế cần đo throughput, độ trễ và phân bổ Channel trên các EventLoop.

### Câu hỏi 4: Tác vụ có phụ thuộc thứ tự và trạng thái Channel không?

Cập nhật trạng thái phiên, giao thức, cờ backpressure và thứ tự gửi phản hồi thường dễ quản lý nhất trên EventLoop. Khi gửi nhiều tác vụ ra worker pool, kết quả có thể về **khác thứ tự nhận**. Vì thế, phải quyết định rõ giao thức cho phép phản hồi ngoài thứ tự hay phải gắn sequence/request ID và sắp xếp lại trước khi ghi.

### Câu hỏi 5: Khi tải tăng, hệ thống chặn hàng đợi ở đâu?

Offload không đồng nghĩa hệ thống có năng lực vô hạn. Nếu tiếp nhận 10.000 việc/giây nhưng worker chỉ giải quyết 2.000 việc/giây, hàng đợi sẽ tăng, bộ nhớ bị giữ lâu và latency vẫn xấu. Trước khi đưa vào production, cần giới hạn hàng đợi, số tác vụ đồng thời, thời gian chờ và có chính sách khi quá tải.

~~~mermaid
flowchart TD
    A[Nhận yêu cầu trên EventLoop] --> B{Có thể block hoặc chờ?}
    B -->|Có| W[Worker / client I/O bất đồng bộ]
    B -->|Không| C{CPU ngắn, dữ liệu có giới hạn?}
    C -->|Không| W
    C -->|Có| D[Kiểm tra / cập nhật trạng thái nhanh trên EventLoop]
    W --> E[Kết quả hoàn tất]
    E --> F[Đưa callback về EventLoop của Channel]
    D --> G[Ghi phản hồi / điều khiển đọc ghi]
    F --> G
~~~

## 4. Ví dụ sai: gọi nghiệp vụ blocking từ channelRead0

Giả sử decoder đã chuyển mỗi request thành một String. Handler sau rất dễ viết nhưng gây nghẽn:

~~~java
final class BadBusinessHandler extends SimpleChannelInboundHandler<String> {
    private final BusinessService service;

    BadBusinessHandler(BusinessService service) {
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) throws Exception {
        // lookupBlocking() gọi JDBC đồng bộ; có thể chờ hàng chục/hàng trăm ms.
        String value = service.lookupBlocking(key);
        ctx.writeAndFlush("OK " + value + "\n");
    }
}
~~~

Khi lookupBlocking đang chờ, EventLoop không thể chạy các callback I/O kế tiếp trên chính luồng đó. Tăng số EventLoop chỉ có thể phân tán bớt tải; nó không sửa được việc blocking bên trong callback.

**Các cách sửa sai cũng cần tránh:** gọi Future.get sau khi submit sang pool; dùng CompletableFuture.supplyAsync mà không chỉ định executor cho tác vụ blocking (có thể dồn vào common pool); hoặc chạy Thread.sleep để “chờ rảnh” trong handler.

## 5. Ví dụ đúng hướng: worker pool có giới hạn và quay lại EventLoop

Ví dụ sau minh họa mô hình cho **nghiệp vụ truy vấn đồng bộ**. Cấu hình pipeline được giả định có decoder chuyển frame thành String và encoder chuyển String trả lời thành bytes. BusinessService là một interface nghiệp vụ có thể gọi database; phần khởi tạo/kết nối database nằm ngoài ví dụ.

~~~java
interface BusinessService {
    String lookupBlocking(String key) throws Exception;
}

// Tạo MỘT pool dùng chung ở cấp ứng dụng, không tạo một pool trên mỗi Channel.
ExecutorService blockingPool = new ThreadPoolExecutor(
    8, 8, 0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(256),
    Executors.defaultThreadFactory(),
    new ThreadPoolExecutor.AbortPolicy()
);

final class BusinessHandler extends SimpleChannelInboundHandler<String> {
    private final ExecutorService blockingPool;
    private final BusinessService service;

    BusinessHandler(ExecutorService blockingPool, BusinessService service) {
        this.blockingPool = blockingPool;
        this.service = service;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String command) {
        // Kiểm tra rẻ và có giới hạn: giữ trên EventLoop.
        if (command.length() > 256) {
            ctx.writeAndFlush("ERR too long\n");
            return;
        }

        final String key = command.trim(); // String là dữ liệu bất biến.

        try {
            blockingPool.execute(() -> {
                try {
                    // Phần có thể chờ JDBC chạy trên worker, không giữ EventLoop.
                    final String value = service.lookupBlocking(key);

                    ctx.executor().execute(() -> {
                        // Đồng bộ hóa thao tác phản hồi với EventLoop của Channel.
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("OK " + value + "\n");
                        }
                    });
                } catch (Exception failure) {
                    ctx.executor().execute(() -> {
                        if (ctx.channel().isActive()) {
                            ctx.writeAndFlush("ERR internal\n");
                        }
                        ctx.fireExceptionCaught(failure);
                    });
                }
            });
        } catch (RejectedExecutionException overloaded) {
            // Pool/hàng đợi đã hết chỗ: trả tín hiệu quá tải ngay trên EventLoop.
            ctx.writeAndFlush("ERR busy\n");
        }
    }
}
~~~

Điểm chính của ví dụ:

1. EventLoop chỉ validate request nhỏ và submit công việc, sau đó có thể xử lý I/O khác.
2. Blocking JDBC chạy trên pool chuyên trách có **8 worker và hàng đợi tối đa 256 task** (giá trị minh họa, phải đo và điều chỉnh).
3. Kết quả được đưa về ctx.executor() trước khi thao tác tiếp với trạng thái Channel và ghi phản hồi; không gọi get/join để đợi.
4. Khi pool đầy, handler trả ERR busy thay vì đẩy vô hạn công việc vào bộ nhớ.
5. Vì inbound là String, ví dụ không cần chuyển quyền sở hữu ByteBuf qua luồng khác.

Đây là **khung tối thiểu**, chưa phải triển khai đầy đủ production: nhiều yêu cầu trên cùng Channel có thể hoàn thành lệch thứ tự; cần thêm giới hạn in-flight **theo Channel**, timeout, huỷ tác vụ không còn cần thiết, lựa chọn phản hồi lỗi an toàn, chính sách retry và xử lý khi executor/EventLoop đang shutdown. Nếu giao thức yêu cầu thứ tự phản hồi, cần bộ đệm sắp thứ tự có giới hạn hoặc xử lý nối tiếp theo Channel.

### Một lựa chọn khác: handler gắn với DefaultEventExecutorGroup

Netty cho phép thêm handler với một EventExecutorGroup riêng, ví dụ:

~~~java
EventExecutorGroup businessExecutors = new DefaultEventExecutorGroup(8);
pipeline.addLast(businessExecutors, "businessHandler", businessHandler);
~~~

Callback của handler đó chạy trên executor được gán thay vì luồng I/O của Channel. Cách này phù hợp khi muốn chuyển toàn bộ phần việc của một handler sang nhóm executor riêng; nó cũng giúp duy trì tính tuần tự của callback trong context tương ứng. Tuy nhiên, **executor đó vẫn là tài nguyên hữu hạn**. Nếu handler chờ JDBC quá lâu, các Channel dùng chung nhóm executor vẫn có thể bị ảnh hưởng. Cần quản lý vòng đời group, đo hàng đợi và chọn chiến lược giới hạn tải phù hợp. Tránh rải nhiều nhóm thread tùy tiện khi chưa có ngân sách tài nguyên.

## 6. Phân biệt ba mô hình xử lý nghiệp vụ

| Mô hình | Đặc điểm | Khi nên chọn |
|---|---|---|
| Xử lý trực tiếp trên EventLoop | Ít chuyển ngữ cảnh, giữ logic protocol tại một luồng | Công việc ngắn, không blocking, chi phí đã đo |
| Worker pool cho blocking I/O | EventLoop submit và nhận kết quả về sau; worker có thể chờ | Phải tích hợp JDBC/SDK/API đồng bộ chưa thay được |
| Client I/O thực sự bất đồng bộ | Không chiếm worker trong lúc chờ tài nguyên ngoài; callback hoàn tất khi có kết quả | Tải cao và có driver/client async đáng tin cậy |

Một client trả về Future/CompletionStage **không chắc** là non-blocking nội bộ. Cần tìm hiểu driver thực thi I/O như thế nào. Ngoài ra, tác vụ CPU nặng (ví dụ giải mã/kiểm tra chữ ký trên payload lớn) nên dùng **pool CPU riêng** với số luồng phù hợp lõi CPU, thay vì trộn vào pool chờ JDBC. Trộn chung khiến việc chờ mạng và việc tính toán tranh tài nguyên khó dự báo.

Các hoạt động như SslHandler, codec và viết vào ChannelPipeline là một phần của đường đi dữ liệu mạng. Không tự ý offload tất cả chỉ vì chúng “có vẻ phức tạp”; hãy đo chi phí thực tế, chú ý kích thước frame và cơ chế thực thi của handler cụ thể. Một callback TLS hoặc giải mã dữ liệu khổng lồ vẫn có thể trở thành điểm nghẽn CPU cần thiết kế lại.

## 7. Giữ thứ tự và bảo toàn dữ liệu khi chuyển luồng

### 7.1. Kết quả worker có thể về sai thứ tự

Với hai yêu cầu A rồi B trên cùng một Channel, pool có thể xử lý:

~~~text
EventLoop:  nhận A ---- nhận B ---------------------- ghi B ---- ghi A
Worker 1:          [A: chờ DB lâu ----------------- hoàn tất]
Worker 2:                    [B: DB trả nhanh -- hoàn tất]
~~~

Nếu giao thức có request ID và cho phép trả ngoài thứ tự, client có thể ghép kết quả theo ID. Nếu giao thức đòi thứ tự, sử dụng sequence tăng dần và bộ đệm kết quả hữu hạn, hoặc thực thi tuần tự từng yêu cầu trên cùng Channel. Việc sắp thứ tự phải gắn với cơ chế hạn chế in-flight để tránh giữ vô hạn kết quả của B khi A quá chậm.

### 7.2. Quyền sở hữu ByteBuf và reference counting

ByteBuf của Netty có thể dùng reference counting và thường **không an toàn nếu nhiều thread truy cập, chỉnh readerIndex/writerIndex hoặc sửa vùng nhớ cùng lúc**. Đặc biệt, SimpleChannelInboundHandler tự release thông điệp reference-counted theo mặc định sau khi channelRead0 trả về.

Khi chuyển xử lý sang worker:

- Nếu message nhỏ và có giới hạn, có thể parse/copy ngay trên EventLoop sang DTO bất biến hoặc byte[] thuộc quyền sở hữu riêng; worker dùng DTO/byte[] ấy. Phải tính cả chi phí copy.
- Nếu bắt buộc chuyển ByteBuf, phải xác định rõ ai retain, ai release, tránh dùng sau khi đã giải phóng; giới hạn số buffer được giữ bởi task đang chờ.
- Không đọc/sửa cùng ByteBuf đồng thời từ EventLoop và worker. Retain chỉ kéo dài vòng đời bộ nhớ, **không** làm ByteBuf thành cấu trúc thread-safe.
- Khi Channel đóng hoặc task bị huỷ, dữ liệu đã retain vẫn phải được giải phóng đúng nơi; phản hồi muộn phải được bỏ qua hợp lý.

Việc chọn cách truyền dữ liệu là một phần của quyết định offload, vì sao chép payload lớn trên EventLoop cũng có thể gây nghẽn CPU.

### 7.3. Đưa kết quả về luồng sở hữu trạng thái

Các API write của Netty hỗ trợ gọi từ thread khác bằng cơ chế lập lịch phù hợp, nhưng tập trung thay đổi trạng thái nghiệp vụ gắn với Channel trên EventLoop giúp tránh race condition và dễ chứng minh thứ tự. Trong ví dụ, ctx.executor().execute(...) là điểm bàn giao rõ ràng về luồng sở hữu. Callback phải kiểm tra Channel còn sử dụng được và cân nhắc tác vụ đã hết hạn trước khi ghi.

## 8. Backpressure: offload phải đi kèm giới hạn tải

Thiết kế bền vững thường có **hai tầng giới hạn**:

1. **Toàn hệ thống:** số worker, dung lượng queue, timeout chờ queue, chính sách reject và giới hạn tài nguyên downstream (DB connection pool, rate limit).
2. **Theo Channel/tenant:** số yêu cầu đang xử lý, lượng dữ liệu chưa gửi, số phản hồi đang chờ đúng thứ tự, quota và thời gian chờ.

Với TCP, khi backlog theo Channel tăng, có thể tạm tắt autoRead trên Channel rồi bật lại sau khi số in-flight giảm xuống ngưỡng thấp. Đây là một tín hiệu giảm tốc về phía nguồn nhận. Tuy nhiên, **setAutoRead(false) không xoá các frame đã đọc hoặc đã được giải mã**, và việc thay đổi cờ không thay thế cho giới hạn hàng đợi nội bộ. Nên kiểm soát cập nhật autoRead và bộ đếm in-flight trên EventLoop; tránh bật/tắt liên tục bằng hai ngưỡng high/low.

Ở chiều outbound, theo dõi channel.isWritable() và WriteBufferWaterMark để tránh chất thêm dữ liệu khi bộ đệm ghi đã quá cao. Một Channel không writable cần chính sách giữ phản hồi có giới hạn, trì hoãn tạo dữ liệu hoặc đóng kết nối quá chậm; không nên tích lũy kết quả trong RAM vô hạn.

Các hình thức quá tải có thể lựa chọn theo nghiệp vụ: trả lỗi busy/retry-after ở tầng giao thức, giảm đọc, timeout, từ chối yêu cầu mới hoặc ngắt kết nối vi phạm quota. Retry mù quáng trong worker có thể khuếch đại tải cho hệ thống downstream.

## 9. Đo lường thay cho phỏng đoán

Khi đánh giá một tác vụ đủ ngắn để ở lại EventLoop hay chưa, đo ít nhất:

| Chỉ số | Gợi ý đọc kết quả |
|---|---|
| Thời gian chạy callback/handler (p50, p95, p99, max) | Tìm spike do payload lớn, GC, lock hoặc xử lý CPU |
| EventLoop lag / thời gian trễ của task lên lịch | Tăng đột biến cho thấy EventLoop đang bị giữ hoặc quá tải |
| Queue size, thời gian chờ queue, số reject của worker | Xác định nghẽn đã chuyển từ EventLoop sang pool chưa |
| In-flight theo Channel và số kết quả chờ đúng thứ tự | Phát hiện một kết nối giữ tài nguyên quá mức |
| Write buffer, channel writability, độ trễ phản hồi end-to-end | Quan sát backpressure và tác động đến client |
| CPU từng thread, thread dump, JFR/profiler | Tìm blocking JDBC, lock contention, parse/hash nặng |

Có thể đo thời gian handler bằng System.nanoTime() cho những đường đi quan trọng rồi xuất histogram. Không nên log đồng bộ từng message trong đường nóng vì bản thân logging có thể làm chậm EventLoop. Với xử lý bất đồng bộ, tách rõ **thời gian chạy trên EventLoop**, **thời gian chờ queue**, **thời gian xử lý worker** và **tổng thời gian phản hồi**; một con số tổng không chỉ ra điểm nghẽn.

Một thí nghiệm hữu ích: chạy nhiều Channel gửi heartbeat ngắn trong khi một Channel liên tục yêu cầu tra cứu chậm. Nếu tra cứu đang chạy trực tiếp trên EventLoop, độ trễ heartbeat của các Channel cùng EventLoop có thể tăng rõ rệt. Sau khi offload và giới hạn tải, heartbeat nên ổn định hơn, còn queue worker và phản hồi busy sẽ phản ánh năng lực downstream thực tế.

## 10. Các lỗi triển khai thường gặp

| Dấu hiệu | Nguyên nhân thường gặp | Hướng sửa |
|---|---|---|
| Chỉ một request DB chậm nhưng nhiều socket cùng trễ | JDBC/HTTP blocking nằm trong channelRead | Chuyển công việc blocking ra worker hoặc client async |
| EventLoop 100% CPU dù không gọi API blocking | Parse, serialize, nén, mã hóa hoặc loop quá lâu | Đo hotspot; giới hạn payload; offload việc CPU nặng |
| Thread tăng theo số kết nối | Tạo new Thread/new pool cho mỗi Channel | Dùng pool được quản lý ở cấp ứng dụng |
| CPU không cao nhưng latency tăng và RAM tăng | Hàng đợi worker không giới hạn hoặc trả kết quả chờ thứ tự | Bounded queue, giới hạn per-Channel, timeout |
| Đôi lúc client nhận kết quả không đúng thứ tự | Nhiều job hoàn tất lệch thời gian | Request ID, resequencing hoặc xử lý tuần tự |
| IllegalReferenceCountException sau offload | ByteBuf đã auto-release trước khi worker dùng | Copy DTO hoặc quản lý retain/release rõ ràng |
| Handler chờ Future và ứng dụng treo | await/sync/get/join trên EventLoop | Callback bất đồng bộ; không chờ đồng bộ |
| Kết nối đóng nhưng job vẫn giữ bộ nhớ | Không có cancellation/timeout và cleanup | Ràng buộc vòng đời request, giải phóng dữ liệu đúng lúc |

## 11. Quy trình thực hành để phân loại một tính năng mới

Giả sử cần thêm lệnh CALCULATE_PRICE với các bước: kiểm tra mã sản phẩm, lấy giá từ cache RAM, gọi dịch vụ khuyến mãi qua HTTP, tính tổng, rồi trả phản hồi. Hãy triển khai và review theo thứ tự:

1. **Vẽ đường đi request:** đánh dấu từng thao tác I/O, lock, CPU và lượng dữ liệu tối đa. Xác nhận HTTP client đang dùng là blocking hay non-blocking.
2. **Giữ phần rẻ trên EventLoop:** kiểm tra framing, giới hạn độ dài, validate mã lệnh, đọc cache bất biến đã sẵn trong RAM và cập nhật state protocol.
3. **Chuyển phần có chờ ra ngoài:** dùng HTTP async thực sự nếu phù hợp; nếu chỉ có client blocking, dùng pool chuyên trách có giới hạn.
4. **Định nghĩa kết quả và thứ tự:** gắn request ID, timeout/cancellation và quy tắc phản hồi muộn khi Channel đã đóng.
5. **Áp dụng giới hạn tải:** max in-flight, queue bounded, chính sách busy, kiểm tra channel.isWritable và cách giảm đọc khi quá tải.
6. **Kiểm tra hành vi:** test handler với EmbeddedChannel cho validate và phản hồi lỗi; test worker bằng executor điều khiển được để xác nhận không đợi trên EventLoop, lỗi được xử lý, kết quả đúng thứ tự theo hợp đồng, buffer không bị leak.
7. **Đo dưới tải:** so sánh p99 EventLoop lag, latency đầu-cuối, số reject và memory khi downstream nhanh/chậm/hỏng.

### Câu hỏi tự kiểm tra

1. Một phép tính giá chỉ tốn 30 micro giây, luôn dùng dữ liệu trong RAM và không cần lock tranh chấp. Có nhất thiết offload không? **Không**: thường giữ trên EventLoop nếu tần suất và tổng CPU budget cho phép.
2. Một thư viện trả CompletableFuture nhưng tự chạy JDBC blocking bên trong. Có phải non-blocking thật không? **Không nhất thiết**: phải xem implementation và executor được dùng.
3. Đã offload JDBC nhưng queue có thể chứa 100.000 yêu cầu. Đã giải quyết xong backpressure chưa? **Chưa**: EventLoop ít bị block hơn nhưng backlog, memory và độ trễ vẫn có thể tăng không giới hạn.
4. Retain ByteBuf rồi cho EventLoop và worker cùng thay đổi index có an toàn không? **Không**: retain quản lý vòng đời, không bảo đảm an toàn truy cập đồng thời.
5. Khi worker trả B trước A, có thể ghi B trước không? **Tùy hợp đồng giao thức**: nếu yêu cầu tuần tự, cần sắp xếp lại hoặc xử lý nối tiếp; nếu hỗ trợ request ID, có thể cho phép phản hồi ngoài thứ tự.

## 12. Nguyên tắc áp dụng

EventLoop nên xử lý **I/O và điều phối nhanh, có giới hạn**. Công việc chờ tài nguyên ngoài hoặc chiếm CPU lâu cần được phân rã, dùng client bất đồng bộ hoặc chuyển sang executor chuyên trách. Sau khi offload, vẫn phải quản lý thứ tự, quyền sở hữu dữ liệu, timeout, queue, backpressure và vòng đời Channel. Quyết định cuối cùng dựa trên đặc tính của từng tác vụ **và số liệu đo dưới tải thực tế**, vì một đoạn mã ngắn vẫn có thể là nút thắt của toàn bộ server Netty.
