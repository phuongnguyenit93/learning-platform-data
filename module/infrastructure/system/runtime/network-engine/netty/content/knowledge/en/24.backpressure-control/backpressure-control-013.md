# Chính sách từ chối, giảm tải và ưu tiên công việc

## 1. Bài toán: hệ thống vẫn nhận kết nối nhưng đã hết khả năng phục vụ

Một server Netty có thể nhận và giải mã dữ liệu rất nhanh nhờ các `EventLoop`, trong khi phần xử lý nghiệp vụ, truy vấn cơ sở dữ liệu hoặc ghi phản hồi diễn ra chậm hơn nhiều. Nếu cứ nhận mọi yêu cầu, hàng đợi công việc và bộ đệm ghi sẽ tăng, độ trễ của **tất cả** yêu cầu xấu đi, rồi hệ thống có thể hết bộ nhớ hoặc ngừng đáp ứng. Trường hợp này cần một **chính sách kiểm soát tải** rõ ràng, ngoài cơ chế truyền tín hiệu backpressure.

Ví dụ: một cụm xử lý ổn định khoảng 100 yêu cầu/giây nhưng đang nhận 140 yêu cầu/giây. Với mỗi giây, khoảng 40 yêu cầu bị dồn thêm vào hàng đợi. Hàng đợi hữu hạn chỉ trì hoãn thời điểm quá tải; nó không tạo thêm năng lực xử lý. Nếu toàn bộ yêu cầu đều chờ, yêu cầu quan trọng cũng dễ bị hết hạn trước khi bắt đầu thực thi.

Ba quyết định cần tách bạch:

1. **Từ chối (rejection/admission control):** không nhận thêm công việc khi không còn năng lực xử lý an toàn; trả tín hiệu lỗi hoặc đóng kết nối theo giao thức.
2. **Giảm tải (load shedding):** chủ động loại bỏ, hủy hoặc rút ngắn phần công việc có giá trị thấp, đã hết hạn hoặc không cần thiết để bảo vệ dịch vụ cốt lõi.
3. **Ưu tiên công việc (prioritization/scheduling):** quyết định việc nào được dùng tài nguyên trước và mỗi nhóm được hưởng bao nhiêu năng lực khi hệ thống bận.

Trong mô-đun `RUNTIME_NETWORK_ENGINE_NETTY`, các quyết định này phải phối hợp với `EventLoop`, `Channel`, pipeline handler, bộ đệm ghi, `ByteBuf`, TCP/UDP và TLS; tránh mọi thao tác chặn trên luồng I/O.

**Sau bài này**, người học có thể chọn chính sách theo loại quá tải; thiết kế giới hạn đồng thời và hàng đợi hữu hạn; phân lớp ưu tiên công bằng; hiện thực điểm từ chối trong pipeline Netty; và kiểm chứng bằng độ trễ, số yêu cầu bị từ chối, bộ nhớ, số tác vụ chờ và tính công bằng.

## 2. Nhận diện đúng nơi bị quá tải

Backpressure là cách **làm chậm nguồn gửi hoặc nguồn tạo công việc** khi phía sau chưa tiêu thụ kịp. Rejection và load shedding trả lời câu hỏi khác: khi đã không thể giữ cam kết dịch vụ, ta sẽ bỏ việc nào và báo cho bên gửi ra sao?

| Điểm nghẽn | Dấu hiệu đáng quan sát | Chính sách phù hợp | Lưu ý trong Netty |
| --- | --- | --- | --- |
| Đầu vào mạng/giải mã | Số khung tin đến vượt khả năng xử lý, decoder tích lũy dữ liệu | Giới hạn kích thước frame, giới hạn tốc độ theo client, tạm dừng đọc khi có cơ chế mở lại | Giới hạn frame trước khi cấp phát/giữ dữ liệu lớn; ngắt đọc không xóa các message đã giải mã |
| Hàng đợi nghiệp vụ | `queueDepth`, tuổi tác vụ chờ và số tác vụ đang chạy tăng | Giới hạn `inFlight`, hàng đợi hữu hạn, từ chối sớm, loại bỏ tác vụ hết hạn | Không chạy công việc nặng trong `channelRead`; không dùng `CallerRunsPolicy` trên EventLoop |
| Phụ thuộc bên ngoài | Connection pool/DB/API hết chỗ, timeout tăng | Bulkhead, timeout, circuit breaker, giới hạn đồng thời theo downstream | Không để tác vụ chờ một downstream giữ tài nguyên của mọi loại yêu cầu |
| Đầu ra tới client chậm | `Channel.isWritable()` chuyển `false`, bộ đệm ghi phình ra | Giảm lượng phản hồi, giới hạn dữ liệu phát sinh, không xếp thêm phản hồi, đóng client chậm theo chính sách | Write-buffer watermark chỉ phản ánh một phần áp lực ghi của `Channel`, không phải giới hạn tổng công việc |
| Cả dịch vụ quá tải | p99 latency và tỷ lệ timeout tăng, nhiều nhóm client cùng bị ảnh hưởng | Admission control toàn cục + quota theo tenant + shedding theo ưu tiên | Dành đủ năng lực cho yêu cầu trọng yếu; hạn chế retry storm |

Không suy luận rằng `channel.isWritable() == true` đồng nghĩa server còn CPU, bộ nhớ hay worker. Ngược lại, worker rảnh cũng không có nghĩa phản hồi có thể đẩy tới client chậm. Cần **nhiều cổng kiểm soát tải**, mỗi cổng bảo vệ một tài nguyên cụ thể.

```mermaid
flowchart TD
    A[Client / TCP / HTTP] --> B[Netty decoder + kiểm tra giới hạn frame]
    B --> C{Quota client / tenant và giới hạn in-flight?}
    C -- Không --> R[Từ chối có kiểm soát]
    C -- Có --> D{Thời hạn còn đủ và có năng lực phục vụ?}
    D -- Không --> S[Giảm tải / hủy yêu cầu hết hạn]
    D -- Có --> E[Hàng đợi hữu hạn theo lớp ưu tiên]
    E --> F[Worker / downstream được giới hạn]
    F --> G{Channel còn có thể nhận phản hồi?}
    G -- Có --> H[writeAndFlush + quan sát ChannelFuture]
    G -- Không --> I[Đóng/hủy theo giao thức và giải phóng tài nguyên]
    H --> J[Giải phóng permit / cập nhật metric]
    R --> J
    S --> J
    I --> J
```

## 3. Chính sách từ chối: nhận có điều kiện, từ chối càng sớm càng tốt

Một yêu cầu nên được nhận **chỉ khi** hệ thống có đủ ngân sách cho phần công việc đã hứa thực hiện. Ngân sách thường gồm: số công việc đang chạy, số công việc chờ, thời gian chờ tối đa, dung lượng bộ nhớ, quota của client/tenant và tình trạng downstream. Thực tế có thể dùng các giới hạn đơn giản trước, sau đó hiệu chỉnh theo phép đo.

### 3.1. Các lớp giới hạn

- **Giới hạn toàn cục:** chặn việc tăng vô hạn của tổng số yêu cầu đang chạy và chờ; đây là lớp bảo vệ cuối cùng.
- **Giới hạn theo client/tenant:** một client gửi nhiều yêu cầu không chiếm hết ngân sách của client khác. Với dịch vụ nhiều tenant, nên có quota riêng cho mỗi tenant có danh tính đã xác thực.
- **Giới hạn theo loại công việc/downstream:** truy vấn nặng, ghi cơ sở dữ liệu hoặc gọi API bên ngoài cần ngân sách khác nhau; một phụ thuộc chậm không kéo theo tất cả phụ thuộc khác.
- **Giới hạn theo hạn chót:** không xếp hàng một yêu cầu nếu thời gian chờ dự kiến cộng thời gian thực thi đã vượt `deadline` còn lại.

Một thiết kế đơn giản dùng `inFlight = running + queued + awaitingResponse`; tăng ngay khi chấp nhận yêu cầu và giảm **đúng một lần** khi tác vụ kết thúc, bị hủy hoặc phản hồi hoàn tất. Sau đó, thêm hàng đợi hữu hạn để giới hạn bộ nhớ và thời gian chờ. `inFlight` chỉ chính xác theo phạm vi bạn định nghĩa; nếu chỉ đếm công việc CPU mà không đếm phản hồi đang chờ ghi, cần giới hạn riêng cho đầu ra.

### 3.2. Phản hồi từ chối theo giao thức

| Giao thức / tình huống | Hành vi gợi ý | Điều cần tránh |
| --- | --- | --- |
| HTTP: vượt quota cụ thể của client/tenant | `429 Too Many Requests`, có thể kèm `Retry-After` khi tính được thời điểm thử lại hợp lý | Trả `200` rồi âm thầm bỏ việc; hứa thời điểm khôi phục không có căn cứ |
| HTTP: toàn dịch vụ hoặc downstream tạm quá tải | `503 Service Unavailable`; có thể kèm `Retry-After` nếu có thông tin đáng tin | Cho mọi client retry ngay, đồng thời và không giới hạn |
| TCP giao thức tự định nghĩa | Thông điệp `BUSY`/mã từ chối có `request-id`, hoặc đóng kết nối nếu không thể phản hồi an toàn | Gửi lỗi vượt quá khả năng ghi của kết nối; bỏ message khiến client chờ vô hạn |
| UDP | Bỏ datagram hoặc trả mã lỗi ngắn khi hợp lý, dùng quota theo nguồn và hạn chế khuếch đại | Gửi phản hồi từ chối lớn hơn nhiều lần dữ liệu nhận được |
| Client chậm / kênh ghi không còn writable | Dừng sinh dữ liệu; cân nhắc đóng kết nối theo timeout/policy | Tiếp tục `writeAndFlush` hàng loạt với niềm tin rằng Netty tự giới hạn lượng phản hồi |

Từ chối là kết quả dự kiến khi quá tải, vì vậy phải có log/metric phân biệt với lỗi ứng dụng. Với HTTP, chỉ retry các thao tác an toàn hoặc đã thiết kế idempotency, có exponential backoff + jitter và ngân sách retry hữu hạn. Phản hồi lỗi quá nhiều cũng tiêu thụ CPU và băng thông: đôi khi đóng kết nối hoặc giảm tốc đọc là lựa chọn bảo vệ tốt hơn.

### 3.3. Vì sao hàng đợi lớn không giải quyết vấn đề?

Theo định luật Little, gần trạng thái ổn định `L ≈ λ × W` (số công việc trung bình trong hệ thống bằng thông lượng hoàn tất nhân thời gian lưu lại trung bình). Hàng đợi lớn thường làm `W` tăng. Ví dụ một worker pool có 4 luồng, mỗi việc chiếm trung bình 50 ms thì công suất lý tưởng khoảng `4 / 0,05 = 80 việc/giây` nếu không có overhead và không tranh chấp tài nguyên. Khi nhận 150 việc/giây, backlog lý thuyết tăng khoảng 70 việc/giây; hàng đợi 64 phần tử có thể đầy trong chưa tới một giây. Giảm `queueCapacity` để giữ latency mục tiêu thường có ích hơn việc tăng hàng đợi đến hàng nghìn phần tử.

## 4. Giảm tải có chủ đích

Giảm tải nên dựa trên **giá trị và hạn chót của công việc**, không chọn ngẫu nhiên mọi yêu cầu như nhau. Những dạng thường dùng:

| Kỹ thuật | Ví dụ | Điều kiện an toàn |
| --- | --- | --- |
| Drop trước khi thực thi | Bỏ bản cập nhật telemetry không quan trọng khi queue gần đầy | Dữ liệu có thể mất và có metric về tỉ lệ mất |
| Coalescing / chỉ giữ bản mới nhất | 10 cập nhật trạng thái cùng một thiết bị thành 1 cập nhật cuối | Logic chỉ cần trạng thái mới nhất, không cần mọi sự kiện trung gian |
| Lấy mẫu | Chỉ gửi 10% sự kiện debug khi tải cao | Không dùng cho dữ liệu audit, giao dịch hoặc an toàn bắt buộc |
| Hủy việc hết hạn | Bỏ truy vấn có `deadline` đã qua trước lúc worker bắt đầu | Giải phóng permit, vùng nhớ và trả kết quả timeout rõ ràng |
| Trả kết quả suy giảm chức năng | Trả dữ liệu cache có thời hạn thay vì gọi dịch vụ gợi ý | Ghi rõ mức độ cũ của dữ liệu nếu ảnh hưởng đến người dùng |
| Ngắt tính năng phụ | Không thực hiện phân tích phụ sau khi đã ghi giao dịch chính | Có định nghĩa rõ thao tác nào là bắt buộc và thao tác nào là tùy chọn |

Không tự ý drop dữ liệu giao dịch, lệnh thanh toán, audit hoặc thông điệp cần delivery guarantee: phải có protocol hỗ trợ từ chối/thử lại, deduplication, idempotency và/hoặc lưu bền vững. Với lệnh đã nhận thành công, hủy trong queue có thể vi phạm cam kết; làm rõ **thời điểm hệ thống xác nhận đã nhận trách nhiệm**. Việc hủy một `Future` cũng không bảo đảm I/O downstream đã ngừng; vẫn phải quản lý timeout, result late và giải phóng permit đúng vòng đời.

### 4.1. Trạng thái giảm tải với hysteresis

Ví dụ chính sách ba mức; ngưỡng chỉ để minh họa, phải hiệu chỉnh theo SLO, tải thực tế và tài nguyên:

| Chế độ | Tín hiệu vào chế độ (ví dụ) | Hành động |
| --- | --- | --- |
| `NORMAL` | Queue nhỏ hơn 50%, deadline còn dư | Nhận yêu cầu theo quota bình thường; ghi metric nền |
| `DEGRADED` | Queue trên 60% hoặc p99 bắt đầu vượt ngân sách | Giảm quota tác vụ nền, bỏ việc hết hạn, tạm ngừng tính năng phụ |
| `CRITICAL` | Queue trên 85% hoặc thời gian chờ cũ nhất tiến sát deadline | Từ chối sớm lớp ưu tiên thấp; duy trì ngân sách bảo vệ nghiệp vụ cốt lõi |
| `RECOVERY` | Queue giảm dưới 40% và độ trễ phục hồi ổn định, ví dụ 30 giây | Nới quota **từng bước**, sau đó về `NORMAL` |

Ngưỡng vào/ra khác nhau và thời gian duy trì tránh dao động bật/tắt liên tục. Không chỉ dựa vào CPU: khi DB chậm, CPU của Netty có thể thấp nhưng số `inFlight` và thời gian chờ vẫn đang tăng. Cần kết hợp kích thước queue, tuổi tác vụ, số permit đã dùng, tỉ lệ lỗi và latency cuối đầu-cuối.

## 5. Ưu tiên công việc mà không làm nhóm khác bị bỏ đói

**Mức ưu tiên chỉ có ý nghĩa khi gắn với chính sách cấp tài nguyên.** Phân lớp theo nhu cầu kinh doanh và hạn chót, ví dụ:

| Lớp | Công việc mẫu | Chính sách dưới tải cao |
| --- | --- | --- |
| `P0` — thiết yếu | Heartbeat điều khiển quan trọng, tác vụ bảo đảm an toàn vận hành | Có quota dành riêng, hạn xử lý ngắn, vẫn chịu kiểm soát tải |
| `P1` — tương tác | Yêu cầu người dùng trực tiếp, lệnh nghiệp vụ cần trả lời sớm | Được ưu tiên phần lớn năng lực khả dụng; có giới hạn theo tenant |
| `P2` — nền | Đồng bộ phụ, tính báo cáo, telemetry có thể lấy mẫu | Giảm tốc, coalesce hoặc từ chối trước khi tác động P0/P1 |

**Strict priority** (luôn lấy P0 trước) có nguy cơ khiến P1/P2 không bao giờ được chạy nếu P0 đến liên tục. Thay vào đó, có thể dùng **weighted round robin** hoặc **deficit round robin**: ví dụ mỗi vòng phân phối tối đa 6 lượt cho P0, 3 lượt cho P1 và 1 lượt cho P2, rồi cho lớp còn công việc mượn phần năng lực chưa dùng. Nếu thời gian thực thi giữa các yêu cầu khác nhau đáng kể, điều phối theo **ước tính chi phí/tokens** thay vì chỉ đếm số yêu cầu; `deficit round robin` hữu ích để không thiên vị công việc lớn hoặc nhỏ.

Quy tắc thực tế khi thiết kế scheduler:

1. **Giới hạn số phần tử và tuổi** cho *từng* queue, đồng thời giới hạn tổng. `PriorityBlockingQueue` mặc định **không giới hạn dung lượng**; việc chỉ đặt thứ tự ưu tiên lên queue này không giải quyết nguy cơ hết bộ nhớ.
2. **Quota bảo vệ** năng lực tối thiểu cho tác vụ thiết yếu nhưng đặt trần để lớp P0 không thể tự nhận vô hạn. Phần tài nguyên chưa dùng có thể cho lớp khác mượn.
3. **Fairness theo tenant bên trong từng lớp** để một tenant không chiếm hết quota của P1. Danh tính và quyền khai báo mức ưu tiên phải được xác thực ở server; không tin trường `priority=critical` do client tự gửi.
4. **Deadline-aware admission:** không cho công việc đã hết hạn vào queue; có thể tăng ưu tiên có giới hạn cho việc chờ lâu (aging) nhằm tránh starvation, nhưng không kéo việc hết hạn trở lại.
5. **Giữ thứ tự giao thức nếu cần:** một TCP connection có thể gửi nhiều yêu cầu và worker xử lý song song khiến phản hồi không cùng thứ tự. Dùng `request-id`, hoặc scheduler tuần tự cho giao thức yêu cầu thứ tự tuyệt đối.

Ví dụ cụm chịu được 100 việc/giây, đầu vào P0=10, P1=70, P2=60. Nếu mọi việc có chi phí tương đương và SLO P0/P1 cần bảo vệ, có thể xử lý đủ 10 P0 + 70 P1, dành khoảng 20 cho P2, và giảm tải 40 P2. Khi P0/P1 tăng tiếp, quota và chính sách fairness quyết định phần nào phải từ chối; không có lớp nào được bảo đảm nhận vô hạn.

## 6. Hiện thực một admission gate hữu hạn với Netty 4.x

Ví dụ sau minh họa một TCP server theo giao thức **mỗi request một dòng**, phản hồi `OK`, `ERROR` hoặc `BUSY`. `LineBasedFrameDecoder` giới hạn frame đầu vào; `StringDecoder` biến `ByteBuf` thành `String` trước khi chuyển sang worker. Một `CapacityGate` dùng chung trên các channel chặn tổng số yêu cầu đang xử lý/chờ gửi; `ThreadPoolExecutor` có queue hữu hạn và `AbortPolicy` để từ chối khi đã đầy.

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.atomic.AtomicInteger;

// Dùng một instance chung cho các Channel của cùng một service.
final class CapacityGate {
    private final AtomicInteger inFlight = new AtomicInteger();
    private final int limit;

    CapacityGate(int limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    boolean tryAcquire() {
        for (;;) {
            int current = inFlight.get();
            if (current >= limit) return false;
            if (inFlight.compareAndSet(current, current + 1)) return true;
        }
    }

    void release() {
        inFlight.decrementAndGet(); // Một lần cho mỗi tryAcquire() thành công.
    }

    int used() { return inFlight.get(); }
}

// Tạo handler riêng cho từng Channel; gate và pool được chia sẻ.
final class AdmissionHandler extends SimpleChannelInboundHandler<String> {
    private final CapacityGate gate;
    private final ThreadPoolExecutor workers;

    AdmissionHandler(CapacityGate gate, ThreadPoolExecutor workers) {
        this.gate = gate;
        this.workers = workers;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        // isWritable() nói về áp lực ghi của Channel, không thay thế gate.
        if (!ctx.channel().isWritable() || !gate.tryAcquire()) {
            reject(ctx);
            return;
        }

        try {
            workers.execute(() -> {
                String reply;
                try {
                    reply = processBusinessRequest(request);
                } catch (Exception failure) {
                    reply = "ERROR";
                }

                // Netty cho phép write từ thread khác; thao tác outbound được
                // chuyển sang EventLoop phù hợp. Permit giữ tới khi write xong.
                try {
                    if (!ctx.channel().isActive() || !ctx.channel().isWritable()) {
                        gate.release();
                        ctx.close();
                        return;
                    }
                    ChannelFuture write = ctx.writeAndFlush(reply + "\n");
                    write.addListener((ChannelFutureListener) future -> {
                        gate.release();
                        if (!future.isSuccess()) ctx.close();
                    });
                } catch (RuntimeException writeFailure) {
                    gate.release();
                    ctx.close();
                }
            });
        } catch (RejectedExecutionException fullOrShuttingDown) {
            gate.release(); // Đã lấy permit nhưng pool không nhận việc.
            reject(ctx);
        }
    }

    private static String processBusinessRequest(String request) {
        // Thay bằng nghiệp vụ thực; tuyệt đối không chạy việc nặng trên EventLoop.
        return "OK";
    }

    private static void reject(ChannelHandlerContext ctx) {
        if (!ctx.channel().isActive()) return;
        if (!ctx.channel().isWritable()) {
            ctx.close(); // Không cố xếp thêm lỗi vào outbound buffer đang đầy.
            return;
        }
        ctx.writeAndFlush("BUSY\n");
        // Production: giới hạn tần suất BUSY theo client; có thể đóng Channel
        // sau nhiều lần từ chối để tránh tạo bão phản hồi lỗi.
    }
}
```

Cấu hình pool và pipeline tương ứng (đặt trong phần khởi tạo server, rồi shutdown pool khi server dừng):

```java
ThreadPoolExecutor workers = new ThreadPoolExecutor(
    4, 4, 0L, java.util.concurrent.TimeUnit.MILLISECONDS,
    new java.util.concurrent.ArrayBlockingQueue<>(64),
    new ThreadPoolExecutor.AbortPolicy()
);
CapacityGate sharedGate = new CapacityGate(68); // 4 running + tối đa 64 queued.

// Trong ServerBootstrap:
bootstrap.childOption(
    io.netty.channel.ChannelOption.WRITE_BUFFER_WATER_MARK,
    new io.netty.channel.WriteBufferWaterMark(32 * 1024, 128 * 1024)
);
bootstrap.childHandler(new io.netty.channel.ChannelInitializer<io.netty.channel.socket.SocketChannel>() {
    @Override
    protected void initChannel(io.netty.channel.socket.SocketChannel ch) {
        ch.pipeline().addLast(new io.netty.handler.codec.LineBasedFrameDecoder(4096));
        ch.pipeline().addLast(new io.netty.handler.codec.string.StringDecoder(
            java.nio.charset.StandardCharsets.UTF_8));
        ch.pipeline().addLast(new io.netty.handler.codec.string.StringEncoder(
            java.nio.charset.StandardCharsets.UTF_8));
        ch.pipeline().addLast(new AdmissionHandler(sharedGate, workers));
    }
});
```

**Giới hạn của ví dụ:** đây là gate tối thiểu minh họa một mức ưu tiên; để dùng thật cần thêm quota theo tenant, deadline, metric, timeout công việc, `request-id` nếu multiplex/pipelining, chính sách rõ ràng cho ngoại lệ và quản lý vòng đời pool. Nếu dùng `ByteBuf` thay vì `String` để chuyển sang worker, phải `retain()`/copy trước khi ra khỏi handler và `release()` ở mọi đường kết thúc: `SimpleChannelInboundHandler` thường tự giải phóng message inbound sau `channelRead0`. Không giữ tham chiếu `ByteBuf` đã bị giải phóng trong một tác vụ bất đồng bộ.

Mẫu trên dùng `AbortPolicy` có chủ ý. `CallerRunsPolicy` sẽ chạy tác vụ bị từ chối ngay trên luồng gọi `execute()`; nếu đó là `EventLoop` của Netty, thao tác nặng sẽ chặn cả I/O, heartbeat và các channel khác cùng EventLoop. Queue phải hữu hạn; đừng dùng mặc định unbounded của các factory pool mà không kiểm tra.

### 6.1. Watermark và kiểm soát đọc

Netty hỗ trợ `WriteBufferWaterMark(low, high)`: khi số byte ghi đang chờ vượt ngưỡng `high`, `Channel.isWritable()` có thể thành `false`; khi giảm xuống dưới `low`, trạng thái có thể thành `true` và phát sinh `channelWritabilityChanged`. Đây là cơ chế hysteresis của **bộ đệm ghi mỗi channel**, không phải lệnh tự động giảm tốc toàn server.

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        // Cơ hội tiếp tục bơm dữ liệu từ nguồn phát có giới hạn.
        // Ví dụ: scheduleNextChunk() nếu còn demand và chưa hết quota.
    } else {
        // Ngừng tạo/đưa thêm dữ liệu đầu ra cho Channel chậm này.
    }
    ctx.fireChannelWritabilityChanged();
}
```

`AUTO_READ=false` hoặc `ctx.read()` thủ công có thể làm giảm lượng dữ liệu đầu vào trên một channel, nhưng phải thiết kế đường **mở đọc trở lại** khi áp lực đã giảm. Điều đó không thu hồi các message đã đi qua decoder, không thay thế giới hạn queue và có thể ảnh hưởng handshake/protocol handler nếu áp dụng sai vị trí. Với HTTP/2, nhiều stream chia sẻ một connection: ưu tiên dùng flow control và quota theo stream/request thích hợp trước khi đóng băng đọc toàn connection. Với TLS, giữ pipeline và các sự kiện bắt tay/đóng kết nối hoạt động đúng khi thay đổi chế độ đọc.

## 7. Kết hợp admission control, shedding và priority scheduler

Ở hệ thống nhiều lớp ưu tiên, một `AdmissionHandler` đơn thuần không đủ. Có thể tách `AdmissionController` ra khỏi queue và worker, dùng API ở mức ý tưởng:

```text
onRequest(request):
    validate_frame_auth_and_request(request)
    tenant = authenticatedTenant(request)
    priority = serverClassifies(request, tenant)  // không tin ưu tiên tự khai

    if expired(request.deadline) or estimatedCostExceedsBudget(request):
        reject_or_timeout(request); return
    if not globalPermit.tryAcquire()
       or not tenantPermit.tryAcquire(tenant)
       or not downstreamPermit.tryAcquire(request.type):
        releaseAnyPermitsAlreadyAcquired()
        reject_busy(request); return

    if not boundedPriorityQueue[priority].offer(request):
        releaseAllPermits()
        reject_busy(request); return

dispatcherLoop():
    select_queue_by_weight_and_tenant_fairness()
    if expired(task.deadline):
        report_timeout(task); releaseAllPermits(); continue
    execute_async_with_timeout(task)
    on_completion_or_cancel:
        send_response_if_channel_can_accept_it()
        releaseAllPermitsExactlyOnce()
```

Đây là **pseudocode chính sách**, không phải chương trình Netty có thể biên dịch. Trong implementation thực, gom các permit vào một đối tượng có `close()` idempotent (`AtomicBoolean.compareAndSet`) để phòng việc hoàn tất, hủy, timeout và đóng channel xảy ra đồng thời. Với tác vụ bất đồng bộ có callback muộn, kiểm tra trạng thái request trước khi gửi phản hồi. Khi bận, scheduler nên lấy việc thành từng lượt nhỏ rồi trả quyền cho EventLoop; dispatcher nặng phải ở executor riêng, không thực hiện vòng lặp dài trên EventLoop.

Tách quyết định thành hai thời điểm: **admission lúc mới nhận request** để bảo vệ bộ nhớ và số công việc; **scheduling trước khi thực thi** để bảo vệ hạn chót, ưu tiên và tài nguyên worker. Khi công việc bị hủy lúc còn trong queue, phải lấy phần tử ra hoặc đánh dấu để bỏ qua và giải phóng permit, tránh để `inFlight` mắc kẹt.

## 8. Đo lường, kiểm thử và vận hành

Metric tối thiểu nên có nhãn `reason`, `priority`, `tenant` ở mức cardinality có kiểm soát:

- `admission_accepted_total` và `admission_rejected_total{reason=global_limit|tenant_limit|pool_full|expired|unwritable}`; đo tỷ lệ reject theo lớp ưu tiên.
- `inflight_requests`, `worker_active_count`, `worker_queue_depth`, `oldest_queue_wait_ms` và thời gian chờ queue theo percentile.
- Latency p50/p95/p99 từ lúc nhận đến khi phản hồi hoàn tất, timeout và error rate; quan sát **goodput** (yêu cầu hữu ích hoàn tất đúng hạn), không chỉ throughput tổng.
- Số channel không writable, thời gian không writable, byte đang pending, số kết nối bị đóng vì chậm; bộ nhớ direct/off-heap và heap.
- Tỷ lệ shed/drop/coalesce; mức thực thi được phân chia giữa P0/P1/P2 và giữa các tenant để phát hiện starvation.

Các tình huống kiểm chứng với `EmbeddedChannel` cho logic handler, cộng kiểm thử tải tích hợp với TCP/HTTP thật:

| Kịch bản | Kỳ vọng có thể kiểm chứng |
| --- | --- |
| `inFlight` chưa đạt giới hạn, queue còn chỗ | Nhận yêu cầu; sau khi write thành công hoặc thất bại, permit trở lại mức ban đầu |
| `inFlight` đầy hoặc pool ném `RejectedExecutionException` | Từ chối ngay; không thực thi nghiệp vụ; không rò permit |
| Kênh ghi vượt high watermark | Không xếp thêm lượng lớn phản hồi; xử lý/đóng kết nối chậm theo policy; phục hồi khi xuống dưới low watermark |
| Một tenant gửi bão yêu cầu | Tenant đó chạm quota trước khi ảnh hưởng quota tối thiểu của tenant khác |
| P2 đến nhiều, P0/P1 đến đều | Goodput đúng hạn của P0/P1 được bảo vệ; P2 vẫn có phần tài nguyên hoặc bị shed theo chủ đích, không tăng queue vô hạn |
| Công việc timeout trước khi được chạy | Không thực hiện công việc hết hạn, không gửi kết quả thành công muộn, giải phóng mọi permit |
| Client liên tục retry khi nhận `BUSY`/503 | Tốc độ thử lại bị hạn chế; server không tăng phản hồi lỗi đến mức quá tải thêm |
| Channel đóng giữa lúc tác vụ đang chạy | Callback không ghi vào kết nối đã đóng; mọi `ByteBuf`/permit giữ bởi tác vụ được giải phóng |

Đối với phép thử fairness/priority, tạo tải đồng thời nhiều lớp và thống kê yêu cầu **hoàn tất trong deadline** qua một cửa sổ đủ dài. Chỉ đo độ dài queue hoặc thứ tự lấy tác vụ không chứng minh được P0 thực sự được bảo vệ. Nên bơm thêm lỗi downstream, client đọc chậm và sự kiện đóng kênh đúng thời điểm để phát hiện lỗ hổng giải phóng tài nguyên.

### Những lỗi thiết kế thường gặp

1. **Chỉ tăng queue size khi timeout tăng:** backlog lớn hơn thường làm đuôi latency tệ hơn.
2. **Dùng `Channel.isWritable()` như giới hạn tải CPU:** chỉ nhìn áp lực outbound của channel, bỏ sót worker/downstream.
3. **Dùng `CallerRunsPolicy` tại `channelRead`:** chuyển công việc nặng sang EventLoop và chặn mọi channel trên luồng đó.
4. **Ưu tiên tuyệt đối không có quota/fairness:** một nhóm hoặc tenant làm nhóm khác bị đói lâu dài.
5. **Bỏ công việc nhưng không giải phóng tài nguyên:** rò `ByteBuf`, permit, completion future hoặc bộ nhớ queue.
6. **Chỉ dùng retry để xử lý 429/503:** retry đồng loạt biến quá tải ngắn thành bão tải kéo dài.
7. **Dừng đọc mà không có đường tiếp tục đọc:** kênh treo, client chờ mãi; hoặc dừng sai lớp ảnh hưởng đến TLS/HTTP/2.

## 9. Bài tập thiết kế

Một service Netty có 8 worker nghiệp vụ, 3 nhóm: `P0` (điều khiển), `P1` (tương tác), `P2` (đồng bộ nền). Trong giờ cao điểm P2 tăng đột biến; đồng thời một số client TCP đọc phản hồi rất chậm. Hãy đề xuất giới hạn `inFlight`, queue theo lớp, quota tenant, watermark, `deadline`, mã từ chối và metric để giữ p99 của P0/P1 trong SLO. Giải thích cách ngăn P2 chiếm toàn bộ hàng đợi và cách bảo đảm P0 không bỏ đói P1/P2.

Một phương án hợp lý phải thể hiện **hai ngân sách độc lập**: ngân sách xử lý (worker, concurrency, downstream) và ngân sách đầu ra (bộ đệm channel, kích thước phản hồi, thời gian client đọc). Hàng đợi hữu hạn + admission control làm chặn tăng backlog; phân lớp ưu tiên có quota/fairness bảo vệ loại việc quan trọng; shedding loại việc P2 hoặc việc hết hạn; phản hồi `BUSY`/429/503 có kiểm soát giúp client điều chỉnh tốc độ; và đo goodput cùng p99 chứng minh chính sách đạt mục tiêu.
