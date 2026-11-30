# Future không hoàn tất hoặc EventLoop bị chặn

Trong Netty, một thao tác I/O thường trả về Future để báo kết quả khi thao tác hoàn tất. Nếu Future cứ ở trạng thái chờ, callback không chạy hoặc nhiều kết nối cùng phản hồi chậm, cần xác định xem thao tác thực sự chưa hoàn tất, listener chưa được thực thi hay EventLoop đang không còn thời gian xử lý công việc.

Bài học này tập trung vào hai tình huống thường bị nhầm lẫn: Future không hoàn tất và EventLoop bị chặn hoặc quá tải. Các ví dụ dùng API Netty 4.x phổ biến; cần đối chiếu phiên bản thư viện thực tế khi áp dụng.

Sau bài học, bạn có thể:

- Phân biệt Future đang chờ, Future thất bại và listener bị trì hoãn.
- Xác định một EventLoop bị chặn, chạy quá tải hay chỉ đang chờ I/O bình thường.
- Tìm nguyên nhân từ thread dump, log, thời gian xử lý handler và trạng thái ghi của Channel.
- Viết handler bất đồng bộ, chuyển tác vụ blocking sang executor phù hợp và đặt timeout đúng tầng.
- Kiểm tra các đường hoàn tất của Promise để tránh tạo Future không bao giờ có kết quả.

## 1. Nhận diện đúng hiện tượng

Không phải mọi Future chưa trả kết quả đều là lỗi EventLoop. Trước tiên hãy xác định trạng thái quan sát được và phạm vi ảnh hưởng.

| Hiện tượng | Dấu hiệu cần kiểm tra | Cách hiểu ban đầu |
|---|---|---|
| Future vẫn đang chờ | `isDone()` trả về `false` trong thời gian dài | Thao tác chưa hoàn tất, Promise chưa được hoàn tất hoặc tiến trình xử lý đang bị trì hoãn |
| Future đã hoàn tất nhưng thất bại | `isDone()` là `true`, `isSuccess()` là `false`, `cause()` có lỗi | Đây là kết quả thất bại; cần xử lý nguyên nhân thay vì tiếp tục chờ |
| Future đã xong nhưng listener chạy muộn | Trạng thái Future đã đổi, log trong listener xuất hiện trễ | Executor thực thi listener có thể đang bận hoặc hàng đợi task đang ùn tắc |
| Nhiều Channel trên cùng EventLoop cùng chậm | Nhiều kết nối có độ trễ tăng đồng thời | Có thể EventLoop chung bị chặn hoặc quá tải |
| Chỉ một thao tác ghi bị chờ | Các Channel khác vẫn bình thường; outbound buffer tăng hoặc Channel không writable | Kiểm tra flush, tốc độ đọc của peer và backpressure |
| Kết nối chưa thiết lập | Future từ `connect()` chưa hoàn tất | Kiểm tra DNS, mạng, connect timeout và trạng thái EventLoop |
| `closeFuture()` chưa hoàn tất | Channel vẫn đang mở | Đây thường là trạng thái bình thường; Future này chỉ hoàn tất khi Channel đóng |

Với Netty, `ChannelFuture` đại diện cho kết quả của một thao tác gắn với Channel. Khi Future hoàn tất, cần phân biệt thành công và thất bại:

- `isDone()` cho biết Future đã có kết quả hay chưa.
- `isSuccess()` cho biết thao tác thành công hay không.
- `cause()` cung cấp lỗi khi thao tác thất bại.
- `addListener()` đăng ký callback để xử lý kết quả mà không phải chặn thread đang gọi.

Future hoàn tất ở tầng I/O không có nghĩa ứng dụng ở đầu bên kia đã đọc, xử lý hoặc lưu dữ liệu thành công. Nếu cần xác nhận nghiệp vụ, giao thức phải có phản hồi hoặc acknowledgement ở tầng ứng dụng.

## 2. EventLoop liên quan thế nào đến Future?

Một EventLoop vừa theo dõi sự kiện I/O của các Channel được đăng ký, vừa thực thi các task được gửi đến nó. Một EventLoop thường phục vụ nhiều Channel. Vì vậy, nếu một handler chặn thread EventLoop, các Channel khác được gán cho EventLoop đó cũng có thể bị trễ đọc, ghi, xử lý sự kiện và chạy listener.

Các callback trong pipeline mặc định thường được thực thi trên EventLoop của Channel. Listener của một ChannelFuture cũng thường được thực thi thông qua executor gắn với Future. Do đó, listener cần ngắn gọn và không thực hiện công việc blocking.

Các lời gọi sau có thể chặn thread:

- `ChannelFuture.sync()` và `await()` chờ Future hoàn tất.
- `Future.get()` hoặc `CompletableFuture.join()` chờ kết quả.
- Gọi JDBC, HTTP client đồng bộ, đọc file hoặc thao tác mạng đồng bộ.
- `Thread.sleep()`, chờ lock, chờ semaphore hoặc chờ một thread khác.
- Vòng lặp tính toán nặng hoặc xử lý một message quá lớn ngay trong handler.

Netty có cơ chế phát hiện một số trường hợp gọi thao tác chờ của Netty Future ngay trên EventLoop và có thể ném `BlockingOperationException` khi Future chưa hoàn tất. Cơ chế này không bảo vệ mọi API blocking: chẳng hạn `CompletableFuture.join()` hoặc một thư viện JDBC đồng bộ vẫn có thể giữ thread EventLoop.

Một điểm dễ bỏ sót là `ctx.executor().execute(...)` thường chỉ đưa task trở lại executor của handler, vốn có thể chính là EventLoop hiện tại. Lệnh này hữu ích để sắp xếp thứ tự xử lý trên EventLoop, nhưng không tự chuyển công việc blocking sang thread khác.

## 3. Quy trình chẩn đoán

### Bước 1: Xác định Future đang được quan sát

Ghi lại thao tác tạo Future và điều kiện hoàn tất mong đợi. Ví dụ:

- Future của `connect()` hoàn tất khi thao tác kết nối thành công hoặc thất bại.
- Future của `writeAndFlush()` phản ánh kết quả xử lý thao tác ghi và flush ở tầng transport.
- `closeFuture()` hoàn tất khi Channel đóng.
- Promise do ứng dụng tự tạo chỉ hoàn tất khi code ứng dụng gọi phương thức hoàn tất tương ứng.

Đừng dùng một Future chung để đại diện cho nhiều giai đoạn khác nhau. Với một request, hãy tách thời gian chờ kết nối, thời gian xử lý nghiệp vụ, thời gian ghi và thời gian chờ phản hồi ứng dụng.

### Bước 2: Ghi log thời điểm bắt đầu và kết thúc

Log nên có Channel ID, địa chỉ peer, tên thread, loại thao tác, thời gian đã trôi qua và nguyên nhân thất bại. Dùng `System.nanoTime()` để đo khoảng thời gian vì đây là đồng hồ đơn điệu, phù hợp để đo elapsed time.

Ví dụ theo dõi một thao tác ghi:

~~~~java
long startedAt = System.nanoTime();

ChannelFuture writeFuture = ctx.writeAndFlush(response);
writeFuture.addListener((ChannelFutureListener) future -> {
    long elapsedMs = TimeUnit.NANOSECONDS.toMillis(
        System.nanoTime() - startedAt
    );

    if (future.isSuccess()) {
        logger.debug(
            "write completed channel={} remote={} elapsedMs={} thread={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            elapsedMs,
            Thread.currentThread().getName()
        );
    } else {
        logger.warn(
            "write failed channel={} remote={} elapsedMs={}",
            ctx.channel().id().asShortText(),
            ctx.channel().remoteAddress(),
            elapsedMs,
            future.cause()
        );
    }
});
~~~~

Listener trên chỉ ghi nhận kết quả và log. Không gọi `sync()`, `await()`, `get()` hoặc thực hiện công việc nghiệp vụ dài bên trong listener. Log thành công của thao tác ghi cũng không thay thế acknowledgement của giao thức ứng dụng.

### Bước 3: Kiểm tra đường đi của thao tác

Nếu Future chưa hoàn tất, lần theo thao tác từ nơi tạo Future đến nơi phải hoàn tất:

- Với `write()`, xác minh pipeline có gọi `flush()` hoặc dùng `writeAndFlush()` hay chưa. `write()` đưa message vào outbound buffer; nếu không flush, thao tác có thể tiếp tục chờ được chuyển xuống transport.
- Với `connect()`, kiểm tra DNS, địa chỉ đích, khả năng kết nối, connect timeout và lỗi được ghi nhận.
- Với Promise tự tạo, tìm mọi nhánh thành công, thất bại, hủy và ngoại lệ. Mỗi nhánh phải có quyết định hoàn tất rõ ràng.
- Với tác vụ được gửi sang executor khác, kiểm tra executor có bị shutdown, từ chối task hoặc cạn worker hay không.
- Với `closeFuture()`, xác nhận code có đang chờ Channel đóng trong khi Channel vẫn được thiết kế để duy trì kết nối hay không.

Đừng kết luận peer không đọc dữ liệu chỉ từ việc write Future chưa xong. Hãy kiểm tra trạng thái writable, kích thước outbound buffer, tốc độ đọc của peer và cơ chế backpressure.

### Bước 4: Chụp thread dump

Lấy thread dump khi sự cố đang xảy ra. Trên JVM có thể dùng:

~~~~text
jcmd <pid> Thread.print
~~~~

Tìm các thread có tên dạng `nioEventLoopGroup-...` hoặc tên EventLoop do ứng dụng cấu hình. Chụp ít nhất hai lần cách nhau vài giây để xem stack trace có thay đổi hay không.

Một số dấu hiệu thường gặp:

| Stack hoặc trạng thái | Diễn giải |
|---|---|
| EventLoop nằm trong `Future.get()`, `CompletableFuture.join()` hoặc lời gọi chờ tương tự | Có khả năng handler hoặc listener đang chặn để chờ kết quả |
| EventLoop nằm trong JDBC, HTTP client đồng bộ, đọc file hoặc socket blocking | Công việc I/O đồng bộ đang chiếm thread xử lý I/O của Netty |
| EventLoop ở trạng thái `BLOCKED` và chờ monitor | Có tranh chấp khóa; kiểm tra thread đang giữ khóa |
| EventLoop ở trạng thái `RUNNABLE` với cùng stack tính toán qua nhiều lần dump | Có thể đang chạy vòng lặp hoặc xử lý CPU quá nặng |
| EventLoop đang ở `Selector.select`, `epollWait` hoặc cơ chế poll tương đương | Thường là trạng thái chờ I/O bình thường khi không có việc |
| Stack thay đổi liên tục nhưng độ trễ vẫn cao | Có thể EventLoop đang quá tải bởi lượng message hoặc task lớn |

Chỉ nhìn trạng thái `RUNNABLE`, `WAITING` hay tên thread chưa đủ để kết luận. Hãy kết hợp stack trace, mức sử dụng CPU, log thời gian handler và số lượng Channel bị ảnh hưởng.

### Bước 5: Đối chiếu phạm vi ảnh hưởng và metric

- Nếu nhiều Channel cùng EventLoop bị chậm, tập trung kiểm tra thread đó và các handler chạy trên nó.
- Nếu chỉ một Channel bị chậm, kiểm tra trạng thái kết nối, outbound buffer, peer và logic riêng của request.
- Theo dõi thời gian xử lý từng handler, số task chờ, CPU theo thread, số kết nối trên mỗi EventLoop và trạng thái writable của Channel.
- Nếu listener và task timeout đều chạy trễ, đó là dấu hiệu mạnh cho thấy executor liên quan không được lập lịch đúng hạn.

Các metric cần được gắn với từng EventLoop hoặc từng nhóm Channel khi có thể. Một con số trung bình toàn ứng dụng có thể che khuất một EventLoop đơn lẻ đang bị nghẽn.

## 4. Nguyên nhân thường gặp và cách xử lý

### 4.1. Chờ Future ngay trong EventLoop

Một lỗi điển hình là gọi `sync()`, `await()` hoặc chờ một Future nghiệp vụ ngay trong `channelRead()`:

~~~~java
@Override
public void channelRead(ChannelHandlerContext ctx, Object msg) {
    CompletableFuture<Response> future = service.handleAsync(msg);

    // Sai: join() giữ thread đang chạy handler cho đến khi có kết quả.
    Response response = future.join();

    ctx.writeAndFlush(response);
}
~~~~

Nếu tác vụ nghiệp vụ cần một callback chạy trên cùng EventLoop để hoàn tất, việc chờ ngay trên EventLoop còn tạo ra vòng chờ: EventLoop đợi Future, trong khi callback cần EventLoop mới có thể chạy. Với Netty Future, một số trường hợp sẽ bị phát hiện và ném `BlockingOperationException`; với API khác, thread có thể bị giữ mà không có cảnh báo tương đương.

Cách xử lý là nối tiếp bằng callback hoặc chuyển công việc blocking sang executor nghiệp vụ. Khi cần chờ trong test hoặc code khởi động chạy ngoài EventLoop, vẫn phải đặt timeout và xử lý kết quả timeout rõ ràng.

### 4.2. Chạy nghiệp vụ blocking trong handler

Nếu một handler cần gọi dịch vụ đồng bộ, hãy chuyển phần đó sang executor có giới hạn worker và hàng đợi. Khi có kết quả, đưa thao tác ghi trở lại executor của Channel.

Ví dụ dưới đây giả định message đã được decoder chuyển thành đối tượng Request thông thường, không còn là ByteBuf cần quản lý reference count:

~~~~java
public final class RequestHandler
        extends SimpleChannelInboundHandler<Request> {

    private final Executor businessExecutor;
    private final RequestService service;

    public RequestHandler(
            Executor businessExecutor,
            RequestService service) {
        this.businessExecutor = businessExecutor;
        this.service = service;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx,
            Request request) {

        CompletableFuture
            .supplyAsync(() -> service.handle(request), businessExecutor)
            .whenComplete((response, error) -> {
                try {
                    ctx.executor().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return;
                        }

                        if (error != null) {
                            ctx.fireExceptionCaught(error);
                            return;
                        }

                        ctx.writeAndFlush(response)
                            .addListener((ChannelFutureListener) write -> {
                                if (!write.isSuccess()) {
                                    logger.warn(
                                        "Cannot write response for channel {}",
                                        ctx.channel().id().asShortText(),
                                        write.cause()
                                    );
                                }
                            });
                    });
                } catch (RejectedExecutionException rejected) {
                    logger.warn(
                        "EventLoop rejected response task for channel {}",
                        ctx.channel().id().asShortText(),
                        rejected
                    );
                }
            });
    }
}
~~~~

Trong ví dụ:

- `businessExecutor` phải được cấu hình với số worker và hàng đợi có giới hạn. Hàng đợi không giới hạn có thể biến nghẽn tức thời thành tăng bộ nhớ kéo dài.
- `ctx.executor().execute()` đưa phần ghi response về executor của handler để thao tác với Channel theo đúng ngữ cảnh thực thi.
- Phải xử lý trường hợp Channel đã đóng và trường hợp executor từ chối task.
- Listener ghi chỉ ghi log lỗi; nếu cần retry, phải có chính sách retry, giới hạn và xử lý idempotency phù hợp.
- Nếu message được chuyển sang thread khác là ByteBuf hoặc đối tượng reference-counted khác, phải xác định rõ quyền sở hữu. Có thể cần retain trước khi chuyển và release đúng một lần sau khi dùng; không giữ message đã bị auto-release bởi handler.

Một lựa chọn khác là gắn handler blocking vào `DefaultEventExecutorGroup` khi thêm vào pipeline:

~~~~java
EventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);

pipeline.addLast(
    businessGroup,
    "businessHandler",
    new BlockingBusinessHandler(service)
);
~~~~

Cách này chuyển việc thực thi handler sang executor group. Cần quản lý vòng đời và shutdown group cùng ứng dụng, chọn số worker phù hợp và theo dõi hàng đợi. Nếu mọi worker của group đều bị chặn, các handler được gán vào group vẫn sẽ bị trì hoãn. Không dùng executor không giới hạn để che giấu một dịch vụ downstream đang chậm.

### 4.3. Chỉ write mà không flush

Đoạn code sau có thể để message nằm trong outbound buffer:

~~~~java
ctx.write(response);
~~~~

Nếu không có một lần flush tiếp theo, thao tác ghi có thể chưa được đẩy xuống transport và Future liên quan có thể tiếp tục chờ. Khi cần gửi ngay, dùng:

~~~~java
ctx.writeAndFlush(response);
~~~~

Nếu cố ý gom nhiều message để giảm số lần flush, cần xác định rõ điểm flush, giới hạn dữ liệu đang chờ và xử lý trường hợp Channel không còn writable.

### 4.4. Promise tự tạo không được hoàn tất ở mọi nhánh

Khi tự tạo Promise, ứng dụng chịu trách nhiệm hoàn tất nó. Một nhánh return sớm, exception bị bỏ qua hoặc callback không được gọi có thể khiến Future chờ vô thời hạn.

Ví dụ cách hoàn tất an toàn hơn:

~~~~java
Promise<Result> promise = ctx.executor().newPromise();

try {
    Result result = calculate();
    promise.trySuccess(result);
} catch (Throwable cause) {
    promise.tryFailure(cause);
}
~~~~

Trong code thực tế, không nên bắt `Throwable` một cách máy móc nếu không có chiến lược xử lý lỗi phù hợp. Với tác vụ bất đồng bộ, cần hoàn tất Promise cả khi submit task thất bại, executor từ chối task, tác vụ bị hủy hoặc timeout xảy ra. Dùng `trySuccess()` và `tryFailure()` khi có thể có nhiều đường cạnh tranh hoàn tất; kiểm tra giá trị trả về nếu cần biết Promise đã được hoàn tất trước đó hay chưa.

Nếu dùng timeout, phải xử lý cuộc đua giữa kết quả thật và timeout. Chỉ một kết quả được chấp nhận; tác vụ đến muộn không được ghi đè kết quả đã hoàn tất.

### 4.5. Listener làm quá nhiều việc

Listener được gọi khi Future hoàn tất, thường trên executor gắn với Future. Nếu listener thực hiện truy vấn database, gọi HTTP đồng bộ hoặc xử lý CPU nặng, nó có thể chặn EventLoop giống như một handler blocking.

Giữ listener ở mức ngắn: kiểm tra `isSuccess()`, lấy `cause()`, cập nhật trạng thái nhỏ hoặc lên lịch công việc tiếp theo. Chuyển xử lý dài sang executor nghiệp vụ.

### 4.6. EventLoop quá tải dù không có lời gọi blocking rõ ràng

Một handler có thể không gọi API chờ nhưng vẫn chiếm EventLoop quá lâu do:

- Parse hoặc serialize payload lớn.
- Nén, mã hóa, băm hoặc xử lý CPU trên message lớn.
- Duyệt cấu trúc dữ liệu lớn hoặc thực hiện nhiều lần cấp phát.
- Nhận lượng message cao hơn khả năng xử lý.
- Tạo quá nhiều task nhỏ khiến hàng đợi EventLoop tăng liên tục.

Đo thời gian handler, kích thước message, tốc độ message vào/ra và CPU theo thread. Chuyển công việc CPU nặng sang executor có giới hạn, giới hạn kích thước request và áp dụng backpressure khi tốc độ đầu vào vượt khả năng xử lý.

## 5. Đặt timeout ở đúng tầng

Timeout giúp một thao tác chờ có giới hạn, nhưng timeout không tự sửa được EventLoop bị chặn. Nếu task timeout cũng cần chạy trên EventLoop đang bị giữ, callback timeout có thể đến muộn cùng với các task khác.

Chọn timeout theo loại thao tác:

| Nhu cầu | Cơ chế phù hợp | Ý nghĩa |
|---|---|---|
| Giới hạn thời gian thiết lập TCP | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Giới hạn thời gian kết nối theo cấu hình Bootstrap |
| Phát hiện không có dữ liệu đọc trong một khoảng | `ReadTimeoutHandler` | Theo dõi thời gian không nhận được dữ liệu đọc |
| Phát hiện thao tác ghi kéo dài | `WriteTimeoutHandler` | Theo dõi thời gian hoàn tất thao tác ghi |
| Phát hiện kết nối không có hoạt động | `IdleStateHandler` | Phát sinh sự kiện khi read, write hoặc cả hai không hoạt động |
| Giới hạn thời gian xử lý một request | Deadline ở tầng ứng dụng | Bao phủ thời gian nghiệp vụ theo định nghĩa của giao thức |

Ví dụ cấu hình connect timeout:

~~~~java
Bootstrap bootstrap = new Bootstrap()
    .group(eventLoopGroup)
    .channel(NioSocketChannel.class)
    .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 5_000);
~~~~

`ReadTimeoutHandler` đo khoảng không có dữ liệu đọc, không tự hiểu request nào đang chờ response. `IdleStateHandler` phát hiện trạng thái idle, không thay thế deadline nghiệp vụ. Nếu giao thức yêu cầu mỗi request phải có response trong một khoảng nhất định, hãy quản lý deadline theo request ID và hoàn tất hoặc hủy trạng thái chờ khi hết hạn.

Không dùng timeout quá ngắn để che giấu việc EventLoop hoặc dịch vụ downstream đang quá tải. Hãy log loại timeout, thời điểm bắt đầu, thời gian thực tế, Channel và request ID để có thể phân biệt timeout mạng với timeout xử lý.

## 6. Bảng đối chiếu nhanh khi xử lý sự cố

| Triệu chứng | Bằng chứng tiếp theo | Hướng xử lý |
|---|---|---|
| `ChannelFuture` của write chờ lâu, Channel vẫn active | Kiểm tra đã flush chưa, `isWritable()`, outbound buffer và write timeout | Bổ sung flush đúng điểm, điều tiết tốc độ gửi, xử lý backpressure và lỗi ghi |
| Nhiều kết nối cùng EventLoop chậm | Thread dump cho thấy EventLoop ở trong lời gọi blocking hoặc stack CPU kéo dài | Chuyển blocking/CPU nặng khỏi EventLoop; giảm thời gian handler |
| Future đã done nhưng callback không thấy log | Kiểm tra executor của listener, task queue và log trước/sau callback | Kiểm tra executor bận, lỗi log hoặc callback bị trì hoãn |
| Future tự tạo không bao giờ done | Lần theo tất cả nhánh success, failure, cancel, timeout và submit task | Hoàn tất Promise trên mọi đường đi, kể cả khi submit bị từ chối |
| Timeout handler cũng chạy muộn | So sánh thread dump và độ trễ task EventLoop | Khắc phục nghẽn EventLoop trước khi điều chỉnh timeout |
| Chỉ request của một peer chậm | Kiểm tra remote address, tốc độ đọc, writable state và thời gian phản hồi peer | Điều tra peer, mạng và backpressure của kết nối đó |
| Connect Future chờ đến rất lâu | Kiểm tra DNS, địa chỉ đích, connect timeout và lỗi mạng | Cấu hình timeout, xác minh resolver và xử lý lỗi kết nối |

## 7. Quy trình khắc phục trong production

Khi có cảnh báo Future pending hoặc độ trễ EventLoop tăng, thực hiện theo thứ tự sau:

1. **Khoanh vùng:** xác định thời điểm bắt đầu, Channel bị ảnh hưởng, EventLoop tương ứng và loại Future đang chờ.
2. **Xác nhận trạng thái:** đọc `isDone()`, `isSuccess()` và `cause()`; ghi nhận thời gian chờ cùng thao tác tạo Future.
3. **Thu thập bằng chứng:** lấy thread dump lặp lại, CPU theo thread, thời gian handler, task queue nếu có metric và trạng thái writable của Channel.
4. **Tìm điểm chặn:** tìm `sync()`, `await()`, `get()`, `join()`, I/O đồng bộ, lock, sleep hoặc vòng lặp dài trong handler và listener.
5. **Kiểm tra đường hoàn tất:** xác minh flush, Promise, callback, executor rejection, shutdown và các nhánh exception.
6. **Giảm tải có kiểm soát:** giới hạn request, giảm tốc độ gửi, áp dụng backpressure hoặc tạm ngừng nhận thêm công việc nếu hệ thống có cơ chế phù hợp.
7. **Sửa nguyên nhân:** chuyển tác vụ blocking hoặc CPU nặng sang executor có giới hạn; giữ callback EventLoop ngắn; hoàn tất Promise trên mọi nhánh; đặt deadline đúng tầng.
8. **Xác minh sau sửa:** theo dõi lại thời gian handler, pending Future, độ trễ listener, task queue, CPU và tỷ lệ timeout trong điều kiện tải tương đương.

Không nên chỉ tăng số EventLoop hoặc timeout để xử lý một handler đang chặn. Nếu một thread vẫn bị giữ bởi I/O đồng bộ, tăng số thread chỉ có thể trì hoãn thời điểm nghẽn và làm tăng chi phí tài nguyên.

## 8. Những nguyên tắc cần giữ

- Không chờ một Future chưa hoàn tất trên EventLoop.
- Không gọi dịch vụ blocking trong handler hoặc listener chạy trên EventLoop.
- Dùng listener hoặc composition bất đồng bộ để nối tiếp các thao tác I/O.
- Chuyển tác vụ blocking và CPU nặng sang executor có giới hạn, có metric và có vòng đời rõ ràng.
- Gọi `flush()` ở đúng điểm; theo dõi writable state và giới hạn dữ liệu đang chờ gửi.
- Hoàn tất Promise trên mọi nhánh, kể cả lỗi submit, timeout và hủy.
- Dùng thread dump cùng metric theo EventLoop để xác định nguyên nhân; không kết luận chỉ từ một trạng thái thread.
- Phân biệt timeout kết nối, timeout đọc/ghi và deadline xử lý request.
- Giữ listener ngắn và bảo toàn quyền sở hữu ByteBuf khi chuyển message qua thread.

Khi Future chưa hoàn tất, câu hỏi đầu tiên là thao tác nào chịu trách nhiệm hoàn tất nó. Khi EventLoop bị chặn, câu hỏi đầu tiên là công việc nào đang giữ thread đó. Trả lời được hai câu hỏi bằng log, thread dump và trạng thái Future sẽ giúp khoanh vùng sự cố nhanh và chọn cách sửa đúng tầng.

