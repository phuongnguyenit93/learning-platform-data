# Đưa I/O chặn và tính toán dài sang bộ thực thi riêng

## 1. Vì sao phải tách tác vụ nghiệp vụ khỏi EventLoop?

Netty xây dựng client/server mạng bất đồng bộ quanh **EventLoop**. Một EventLoop thường phục vụ nhiều Channel: nhận sự kiện đọc, chạy các handler trong pipeline, ghi dữ liệu, hoàn tất các thao tác I/O và thực thi những callback được xếp vào hàng đợi. Trong một Channel, các handler thông thường được gọi tuần tự trên EventLoop đã gắn với Channel đó. Vì vậy, một tác vụ nghiệp vụ chạy lâu có thể kéo chậm **mọi Channel khác dùng chung EventLoop**, chứ không chỉ yêu cầu hiện tại.

Ví dụ, handler nhận lệnh tra cứu tài khoản rồi gọi JDBC đồng bộ mất 800 ms. Nếu lời gọi đó chạy ngay trong channelRead0 trên EventLoop, luồng này không thể kịp thời phục vụ các kết nối khác trong khoảng chờ. Tương tự, một phép tính nặng liên tục chiếm CPU trong 800 ms cũng khiến EventLoop bỏ lỡ nhiều lượt xử lý I/O.

Đích đến của bài này là thiết kế luồng xử lý:

1. **EventLoop** giải mã, kiểm tra đầu vào và chuyển việc nặng sang bộ thực thi phù hợp.
2. **Worker/executor** chạy lời gọi chặn hoặc tính toán lâu; số tác vụ đồng thời và đang xếp hàng được kiểm soát.
3. **EventLoop** nhận kết quả, cập nhật trạng thái gắn với Channel và gửi phản hồi.

Đây là một kỹ năng cốt lõi khi tổ chức **tác vụ nghiệp vụ** trong module Netty: bảo vệ khả năng phản hồi của mạng, đồng thời giữ được kiểm soát về timeout, backpressure, bộ nhớ và vòng đời kết nối.

## 2. Nhận diện đúng loại công việc

| Công việc trong handler | Đặc điểm | Cách xử lý nên cân nhắc |
| --- | --- | --- |
| Kiểm tra header, tra bảng cấu hình nhỏ trong bộ nhớ, định tuyến đơn giản | Ngắn, không chặn, chi phí dự đoán được | Chạy trên EventLoop |
| JDBC đồng bộ, gọi HTTP đồng bộ, đọc file bằng API blocking, chờ khóa/đợi điều kiện | Luồng có thể phải chờ tài nguyên ngoài | Chuyển sang executor dành cho I/O chặn; đặt timeout tại thư viện I/O |
| Mã hóa hoặc xử lý dữ liệu lớn, nén khối lớn, lập báo cáo, tính toán phức tạp | Giữ CPU lâu ngay cả khi không có I/O | Chuyển sang executor dành cho CPU; giới hạn số luồng và quy mô đầu vào |
| Netty non-blocking API hoặc client bất đồng bộ trả Future/callback | Không cần giữ một luồng để chờ kết quả | Dùng API bất đồng bộ và callback; chỉ chuyển phần xử lý thực sự nặng |

**Phân biệt blocking và asynchronous:** một API trả Future chưa chắc không chặn bên trong; ngược lại, gọi get(), join(), await(), Thread.sleep() hoặc chờ khóa trên EventLoop biến một quy trình có Future thành chặn luồng. Cần xem **đoạn mã thực sự được thực thi** trong handler.

Chuyển việc sang pool không làm tác vụ chạy nhanh hơn theo nghĩa tuyệt đối. Nó giúp EventLoop trở lại xử lý I/O nhanh, còn thời gian phản hồi của yêu cầu vẫn bao gồm cả **thời gian đợi trong hàng đợi, thời gian xử lý và thời gian quay về EventLoop**.

## 3. Luồng xử lý được đề xuất

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant P as Business executor
    participant S as Dịch vụ blocking/CPU
    C->>E: Request
    E->>E: Decode, validate, giới hạn đầu vào
    E->>P: Submit(task)
    E-->>E: Tiếp tục xử lý I/O Channel khác
    P->>S: Thực thi nghiệp vụ
    S-->>P: Result hoặc error
    P->>E: eventLoop.execute(callback)
    E->>E: Kiểm tra Channel, timeout, thứ tự
    E-->>C: writeAndFlush(response)
~~~

Cần xác định rõ **ngưỡng nhận việc** trước khi submit. Nếu có 50.000 kết nối cùng phát lệnh chậm, một executor có tám worker vẫn có thể giữ hàng chục nghìn tác vụ, làm tăng bộ nhớ và thời gian chờ. Vì vậy, tách luồng phải đi cùng giới hạn hàng đợi và chính sách quá tải.

## 4. Cách 1: Gắn DefaultEventExecutorGroup cho handler nghiệp vụ

Netty cho phép chỉ định một EventExecutorGroup khi thêm handler vào pipeline. Các lời gọi của handler được giao cho nhóm executor thay vì chạy trên EventLoop của Channel.

Ví dụ server nhận từng dòng UTF-8 kết thúc bằng ký tự xuống dòng. Giả định repository.findByKeyBlocking(key) là API đồng bộ, có timeout phía database, trả về chuỗi và có thể ném RuntimeException:

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.concurrent.DefaultEventExecutorGroup;
import io.netty.util.concurrent.EventExecutorGroup;

import java.nio.charset.StandardCharsets;

// Tạo một lần ở cấp ứng dụng, dùng chung giữa các Channel.
EventExecutorGroup blockingGroup = new DefaultEventExecutorGroup(8);

// Trong initChannel() của ChannelInitializer:
ChannelPipeline p = ch.pipeline();
p.addLast("frame", new LineBasedFrameDecoder(4096));
p.addLast("decoder", new StringDecoder(StandardCharsets.UTF_8));
p.addLast("encoder", new StringEncoder(StandardCharsets.UTF_8));
p.addLast(blockingGroup, "business", new SimpleChannelInboundHandler<String>() {
    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String key) {
        try {
            // Phần này chạy trên blockingGroup, không chạy trên I/O EventLoop.
            String value = repository.findByKeyBlocking(key);
            ctx.writeAndFlush("OK " + value + "\n");
        } catch (RuntimeException ex) {
            // Log lỗi với request ID ở phía server; không lộ nội tình ra client.
            ctx.writeAndFlush("ERR processing\n");
        }
    }
});

// Khi ứng dụng thực sự dừng, giải phóng group theo vòng đời server:
// blockingGroup.shutdownGracefully().sync();
~~~

Giải thích điểm quan trọng:

- Các handler frame/decoder vẫn được thực thi theo pipeline thông thường. Handler business được đăng ký với blockingGroup nên công việc blocking trong channelRead0 không chiếm EventLoop I/O.
- Tạo **handler instance riêng cho mỗi Channel** trong ví dụ; không chia sẻ một SimpleChannelInboundHandler có trạng thái mutable giữa các kết nối nếu chưa thiết kế thread safety.
- Netty bảo đảm việc ghi Channel từ luồng khác được điều phối qua pipeline phù hợp. Tuy nhiên, khi cần thao tác với **trạng thái ứng dụng do EventLoop sở hữu**, hãy gửi callback về đúng EventLoop bằng ctx.channel().eventLoop().execute(...).
- Không tạo một group mới cho mỗi kết nối hoặc mỗi request. Tạo và quản lý group tại cấp server; gọi shutdownGracefully khi dừng dịch vụ, sau khi đã giải quyết các tác vụ đang chạy.
- ExecutorGroup tự xử lý việc phân phối sự kiện, nhưng cách cấu hình mặc định **không thay thế** một chính sách giới hạn hàng đợi, số việc tồn đọng và từ chối tải rõ ràng. Hãy kiểm tra cấu hình hàng đợi theo phiên bản Netty đang dùng nếu cần giới hạn cứng.

Cách này ngắn gọn khi **cả handler** là nghiệp vụ blocking, và thứ tự sự kiện trên mỗi handler cần được bảo toàn theo cơ chế chọn executor có thứ tự của Netty. Khi cần deadline theo request, kiểm soát admission hoặc tách nhiều nhóm việc độc lập, cách submit tường minh ở phần sau thường dễ quản trị hơn.

## 5. Cách 2: Submit vào ThreadPoolExecutor có hàng đợi hữu hạn

Trong cách này, handler vẫn nhận dữ liệu trên EventLoop. Nó chỉ làm công việc nhẹ, gửi task vào pool và lập tức trả quyền điều khiển cho Netty. Ví dụ dùng hai lớp: một pool dùng chung và một handler không giữ ByteBuf sau khi trả khỏi channelRead0.

**Khởi tạo pool tại cấp ứng dụng:**

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

ThreadPoolExecutor businessPool = new ThreadPoolExecutor(
    8,                             // corePoolSize
    8,                             // maximumPoolSize
    0L, TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(128), // số task chờ hữu hạn
    new ThreadPoolExecutor.AbortPolicy()
);

// Trong initChannel(), sau decoder và encoder:
// pipeline.addLast("business", new BusinessTaskHandler(
//     businessPool, key -> repository.findByKeyBlocking(key)));
//
// Khi đóng server: ngừng nhận request mới, xử lý chính sách
// draining/cancel, rồi shutdown pool ở cấp ứng dụng.
~~~

**Handler bất đồng bộ hóa đoạn gọi blocking:**

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

public final class BusinessTaskHandler
        extends SimpleChannelInboundHandler<String> {

    private final Executor businessPool;
    private final Function<String, String> blockingService;

    public BusinessTaskHandler(
            Executor businessPool,
            Function<String, String> blockingService) {
        this.businessPool = businessPool;
        this.blockingService = blockingService;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        try {
            CompletableFuture
                .supplyAsync(() -> blockingService.apply(request), businessPool)
                .whenComplete((result, failure) -> {
                    // Callback có thể chạy trên worker hoặc thread khác;
                    // đưa bước cập nhật Channel về đúng I/O EventLoop.
                    ctx.channel().eventLoop().execute(() -> {
                        if (!ctx.channel().isActive()) {
                            return; // client đã ngắt kết nối
                        }
                        if (failure != null) {
                            ctx.writeAndFlush("ERR processing\n");
                        } else {
                            ctx.writeAndFlush("OK " + result + "\n");
                        }
                    });
                });
        } catch (RejectedExecutionException overloaded) {
            // AbortPolicy từ chối khi toàn bộ worker và queue đều bận.
            // Với giao thức production, trả mã lỗi quá tải có cấu trúc.
            ctx.writeAndFlush("ERR busy\n");
        }
    }
}
~~~

Trong ví dụ, inbound String đã được giải mã, giới hạn độ dài và là dữ liệu bất biến. Vì vậy, chuyển String sang worker an toàn hơn chuyển trực tiếp một ByteBuf đang nằm dưới cơ chế auto-release. Trong hệ thống thật, cần kiểm tra quyền truy cập đầu vào, giới hạn kích thước request, ghi log có request ID và tránh gửi exception gốc cho client.

ThreadPoolExecutor ở đây có tối đa **8 task đang chạy** và **128 task đợi**, chưa kể request chưa được nhận ở tầng socket. Khi cả worker lẫn hàng đợi đều đầy, AbortPolicy ném RejectedExecutionException để handler trả lời quá tải. Không dùng CallerRunsPolicy cho pool được submit từ EventLoop: khi đầy, chính EventLoop sẽ phải thực thi tác vụ blocking, làm hỏng mục tiêu tách luồng. DiscardPolicy cũng nguy hiểm vì bỏ task mà không báo lại client.

**Lưu ý về thứ tự:** nhiều request của cùng Channel chạy trên pool có thể hoàn tất khác thứ tự nhận. Việc callback cùng quay về một EventLoop chỉ tuần tự hóa **thời điểm callback chạy**, không tự khôi phục thứ tự yêu cầu ban đầu. Với giao thức request/response song song, đưa request ID vào response và ghép theo ID; với giao thức bắt buộc đúng thứ tự, cần hàng đợi theo Channel hoặc cơ chế buffer/reorder có giới hạn.

## 6. Vòng đời dữ liệu, thread safety và reference counting

Tách luồng làm lộ ra ba nhóm lỗi thường bị che khuất khi mọi việc chỉ chạy tuần tự trên EventLoop.

### 6.1. ByteBuf và đối tượng có vòng đời tham chiếu

Netty sử dụng ReferenceCounted cho nhiều đối tượng, tiêu biểu là ByteBuf. SimpleChannelInboundHandler tự release message sau khi channelRead0 kết thúc theo cấu hình mặc định. Nếu chuyển **chính ByteBuf** vào worker mà không giữ thêm tham chiếu, worker có thể đọc dữ liệu đã bị giải phóng.

Hai cách xử lý hợp lệ:

1. Trên EventLoop, sao chép/giải mã dữ liệu cần thiết thành đối tượng sở hữu độc lập (chẳng hạn DTO bất biến, byte[] được copy, String); sau đó mới submit. Đây thường là cách đơn giản nhất.
2. Nếu thật sự cần truyền ByteBuf, gọi retain() trước khi giao việc và bảo đảm release() **đúng một lần** ở mọi nhánh kết thúc của worker, kể cả lỗi, từ chối, cancel và shutdown. Phải phân định rõ bên nào sở hữu tham chiếu; tránh dùng ByteBuf đồng thời ở nhiều luồng nếu có thao tác thay đổi reader/writer index.

Ví dụ khung quản lý sở hữu khi cần giữ ByteBuf:

~~~java
ByteBuf retained = input.retain();
try {
    pool.execute(() -> {
        try {
            processReadOnly(retained);
        } finally {
            retained.release();
        }
    });
} catch (RejectedExecutionException ex) {
    // Task chưa được nhận nên worker không thể release thay ta.
    retained.release();
    onOverloaded();
}
~~~

Khung trên giả định input còn được phía handler sở hữu tới lúc channelRead0 kết thúc và processReadOnly không ghi dữ liệu; trách nhiệm release tham chiếu ban đầu vẫn thuộc handler/codec sở hữu nó. Nếu task đã được nhận nhưng không bao giờ chạy do shutdownNow(), kiến trúc phải thu hồi và giải phóng các task tồn đọng. Điều này là lý do nên ưu tiên chuyển DTO đã giải mã thay vì giữ ByteBuf xuyên qua hàng đợi.

### 6.2. Trạng thái gắn với Channel

Biến đếm, map phiên đăng nhập, hàng đợi phản hồi hoặc các field của handler thường được thiết kế với giả định chỉ EventLoop chạm vào. Nếu worker trực tiếp sửa những trạng thái đó, lỗi race condition có thể xuất hiện. Nên thống nhất nguyên tắc: **worker tính toán hoặc gọi blocking service; EventLoop sở hữu trạng thái Channel và phát phản hồi**.

Trong cách 2, ctx.channel().eventLoop().execute(...) luôn trả callback về EventLoop I/O của Channel. Chú ý ctx.executor() không phải lúc nào cũng là EventLoop: nếu handler được gắn một EventExecutorGroup riêng như cách 1, ctx.executor() có thể trỏ đến executor của handler.

### 6.3. Đóng kết nối và hủy task

Client có thể đóng Channel trong lúc JDBC vẫn đang chạy. Trước khi ghi, kiểm tra channel.isActive() trên EventLoop; đồng thời giới hạn thời gian tác vụ tồn tại và giải phóng mọi slot/bộ nhớ đã giữ. Future.cancel(true) hoặc timeout của CompletableFuture không bảo đảm chấm dứt một lời gọi I/O blocking; kết nối HTTP/database cần timeout riêng và cơ chế hủy tương thích của client đó.

## 7. Timeout, phản hồi muộn và quá tải

Một thiết kế hoàn chỉnh phải coi **timeout và từ chối task** là những trạng thái bình thường của hệ thống có giới hạn tài nguyên.

**Quy trình một request có deadline:**

1. EventLoop cấp request ID, ghi nhận deadline và đăng ký timeout bằng eventLoop.schedule(...).
2. Thử chiếm slot nhận việc rồi submit vào executor. Nếu vượt ngưỡng, trả mã busy/retryable phù hợp giao thức; không xếp hàng vô hạn.
3. Worker thực hiện tác vụ; library JDBC/HTTP phải có connect/read/query timeout phù hợp, có thể ngắn hơn deadline tổng.
4. Khi kết quả về EventLoop, kiểm tra Channel còn hoạt động và request còn pending. Nếu còn, đánh dấu hoàn thành, hủy timeout và trả **một** response.
5. Nếu timeout xảy ra trước, đánh dấu hoàn thành rồi trả timeout; kết quả đến muộn sẽ bị bỏ qua. Giải phóng slot và tài nguyên theo một đường duy nhất, kể cả trường hợp task kết thúc sau timeout.

Việc đánh dấu completed nên được thực hiện ở cùng EventLoop khi cả timeout callback và completion callback cùng quay lại đó. Khi đó có thể dùng trạng thái theo request được sở hữu bởi EventLoop thay cho những cập nhật cạnh tranh từ nhiều worker. Nếu phải cập nhật giữa các luồng, cần đồng bộ hóa hoặc atomic state tương ứng.

**Backpressure có nhiều lớp:**

- **Admission:** giới hạn tác vụ đang chạy cộng với tác vụ đang đợi, theo toàn server và/hoặc từng client; từ chối có kiểm soát khi đầy.
- **Inbound:** với protocol phù hợp, tạm dừng đọc qua ChannelConfig.setAutoRead(false) khi vượt ngưỡng và bật lại khi hạ tải. Thực hiện việc này trên EventLoop và thiết kế ngưỡng cao/thấp để tránh bật tắt liên tục. Dừng đọc không xóa ngay dữ liệu đã nằm trong bộ đệm phía kernel/Netty.
- **Outbound:** xem channel.isWritable() và các water mark của hàng đợi ghi; không tiếp tục tạo vô hạn response cho một client đang nhận chậm. Các sự kiện channelWritabilityChanged giúp điều chỉnh tốc độ phát.
- **Downstream:** pool thread không được vượt khả năng của connection pool database, dịch vụ nội bộ và giới hạn CPU/RAM. Tăng worker không thể khắc phục database đã bão hòa.

Khi không còn khả năng giữ một phản hồi chờ an toàn, giao thức nên định nghĩa mã lỗi quá tải và hướng retry có giới hạn; tránh xử lý một yêu cầu bị timeout rồi vẫn tiếp tục phát kết quả trễ.

## 8. Chọn và vận hành executor

| Quyết định | Gợi ý thực hành | Rủi ro nếu bỏ qua |
| --- | --- | --- |
| Tách pool theo loại việc | Pool I/O blocking và pool CPU thường nên độc lập; với nghiệp vụ đặc biệt chậm, cân nhắc bulkhead riêng | Một nhóm request chậm chiếm hết worker của nhóm khác |
| Số worker CPU | Bắt đầu gần số core CPU thực dụng được cấp, sau đó đo và điều chỉnh | Quá nhiều thread gây tranh CPU và chuyển ngữ cảnh |
| Số worker I/O blocking | Đo thời gian chờ, độ trễ downstream, kích thước connection pool và giới hạn hệ thống | Pool quá nhỏ gây chờ dài; quá lớn làm cạn tài nguyên downstream |
| Hàng đợi | Dùng queue hữu hạn và giới hạn riêng cho client nếu cần | Tích tụ request, trễ tăng, nguy cơ OOM |
| Rejection | Phát hiện ngay, trả busy hoặc giảm tốc nhận, theo hợp đồng giao thức | Mất request âm thầm hoặc EventLoop bị bắt chạy task |
| Shutdown | Ngừng nhận việc mới, quyết định drain/cancel, thu hồi tài nguyên, shutdown pool đúng vòng đời | Mất phản hồi, rò rỉ tài nguyên và thread không thoát |

Với Java 21+, virtual threads có thể giúp viết các API blocking dễ hơn, nhưng vẫn cần giới hạn số request đồng thời và số kết nối tới downstream. Virtual thread không biến phép tính CPU nặng thành không tốn CPU, và cũng không loại bỏ yêu cầu timeout, backpressure hay quản lý ByteBuf.

**Các chỉ số nên quan sát cùng nhau:** độ trễ vòng lặp xử lý I/O; độ dài hàng đợi executor; số worker active; số task rejected; thời gian queue wait và execution time; tỷ lệ deadline exceeded; thời gian response theo percentile; pool kết nối downstream; số byte đang đợi ghi và tốc độ kết nối ngắt giữa chừng. Chỉ nhìn mức sử dụng CPU sẽ bỏ sót tình trạng đợi I/O hoặc hàng đợi tăng liên tục.

## 9. Các lỗi phổ biến và cách kiểm chứng

| Dấu hiệu | Nguyên nhân hay gặp | Hướng kiểm tra/sửa |
| --- | --- | --- |
| Nhiều Channel cùng tăng latency khi một request chậm | JDBC, sleep, get/join hoặc tính toán lớn trên EventLoop | Xác định thread thực thi, offload đoạn chặn và đo event-loop latency |
| Queue executor tăng mãi, request time out hàng loạt | Nhận tải không giới hạn; worker chậm hơn tốc độ đến | Giới hạn queue/in-flight, rejection, inbound backpressure |
| Response của request B đến trước A | Hai task kết thúc khác thứ tự | Dùng correlation ID hoặc giữ thứ tự theo Channel |
| IllegalReferenceCountException hoặc payload sai | ByteBuf được auto-release trước khi worker dùng; truy cập đồng thời không an toàn | Giải mã/copy trước submit hoặc retain/release có chủ sở hữu rõ ràng |
| Đã timeout nhưng vẫn gửi thêm response | Thiếu trạng thái kết thúc request chung giữa timeout và callback | Điều phối mọi chuyển trạng thái trên EventLoop và chỉ gửi một lần |
| EventLoop vẫn đứng dù đã dùng pool | CallerRunsPolicy, callback nặng quay về EventLoop hoặc có thao tác chặn ở handler trước khi submit | Ghi thread name, profile code path, tránh chạy business trong callback |
| Đã tăng số worker nhưng thông lượng giảm | Database/HTTP downstream bão hòa, pool tranh tài nguyên | Đo downstream concurrency, pool connection, queue wait, áp dụng bulkhead |

**Kịch bản thực hành đề xuất:** dựng server echo có tra cứu giả lập chậm 500 ms và nhiều Channel kết nối đồng thời. Đầu tiên thử gọi tác vụ ngay trên EventLoop; sau đó dùng pool 8 worker và hàng đợi 128, bắn tải vượt năng lực xử lý và so sánh độ trễ request ngắn với số task bị từ chối. Tiếp theo cho client ngắt giữa chừng, cho một task lỗi và cho kết quả về sau deadline. Kiểm tra mỗi request tối đa một response, task từ chối không block EventLoop, queue không vượt cấu hình và tài nguyên không rò rỉ.

Với EmbeddedChannel, có thể kiểm tra logic handler và callback bằng fake executor/dịch vụ có điều khiển; khi kết hợp executor thật, phối hợp bằng CountDownLatch hoặc Future và chạy các pending task của EmbeddedChannel đúng thời điểm. Tránh test dựa chủ yếu vào Thread.sleep vì dễ sai khác theo tốc độ máy. Thử nghiệm hiệu năng cuối cùng vẫn cần server thực, nhiều kết nối và quan sát thread/queue/latency.

## 10. Checklist áp dụng vào một handler mới

- Công việc trước submit có thực sự nhỏ và không chặn EventLoop?
- Input đã được giới hạn kích thước, giải mã phù hợp và có quyền sở hữu bộ nhớ rõ ràng?
- Pool có đủ tài nguyên, được dùng chung đúng vòng đời và có queue/in-flight hữu hạn?
- Có policy khi quá tải, timeout ở downstream và deadline tổng của request?
- Callback có kiểm tra trạng thái request/Channel, bảo đảm một response và tôn trọng thứ tự giao thức?
- Có cơ chế giảm tốc inbound/outbound và chỉ số quan sát queue wait, rejection, latency?
- Đã kiểm tra lỗi, ngắt kết nối, shutdown và tình huống kết quả đến muộn?

Khi đáp ứng các điểm trên, handler Netty có thể tích hợp tác vụ nghiệp vụ đồng bộ hoặc tính toán dài mà vẫn duy trì được đặc tính phản hồi của kiến trúc EventLoop. Chìa khóa là **phân ranh giới thực thi rõ ràng** và **kiểm soát số việc đang tồn tại trong hệ thống** ở mọi thời điểm.
