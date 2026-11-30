# Hủy công việc khi timeout hoặc kết nối đã đóng

> **Chương:** Tác vụ nghiệp vụ  
> **Module:** RUNTIME_NETWORK_ENGINE_NETTY  
> **Trọng tâm:** Hủy đúng vòng đời tác vụ bất đồng bộ khi quá hạn hoặc Channel không còn hoạt động; không block EventLoop, không trả response muộn, không rò rỉ ByteBuf, Future, timer hay tài nguyên backend.

Trong một Netty server, nhận xong request **không đồng nghĩa tác vụ nghiệp vụ đã hoàn thành**. Server có thể chuyển việc nặng sang executor, gọi database, HTTP upstream, dịch vụ khác hoặc đợi kết quả từ queue. Trong lúc đó, người dùng có thể đóng kết nối, mạng đứt, request vượt deadline hoặc server chuẩn bị shutdown. Nếu không hủy/cắt liên hệ đúng cách, các task vẫn chạy, chiếm CPU, giữ ByteBuf/connection, cập nhật trạng thái và cố ghi phản hồi vào một Channel đã đóng.

Bài này thuộc module **RUNTIME_NETWORK_ENGINE_NETTY**, hướng đến xây dựng client/server TCP/UDP bất đồng bộ với EventLoop, ChannelPipeline, handler, codec, ByteBuf/reference counting, backpressure, TLS và EmbeddedChannel. Chủ đề này tập trung vào **quản lý tác vụ nghiệp vụ**; các timeout transport, khả năng hủy task, quyền sở hữu response và giới hạn tài nguyên được phối hợp, không thay thế lẫn nhau.

**Sau bài học, bạn có thể:**

1. Phân biệt **timeout request**, idle timeout, read/write timeout, deadline nghiệp vụ và disconnect.
2. Mô tả khác biệt giữa **ngừng chờ kết quả**, **yêu cầu hủy công việc** và **đảo ngược side effect**.
3. Tạo per-request state theo requestId, lưu Future/timer và hủy idempotent từ EventLoop.
4. Dùng CancellationToken kết hợp Java Future.cancel(true), hiểu các giới hạn của CompletableFuture.cancel.
5. Định tuyến kết quả worker trở về Channel EventLoop, ngăn late/stale response.
6. Dọn timeout task, worker queue, ByteBuf, pending promise và tài nguyên khi channelInactive/handlerRemoved.
7. Áp dụng bounded executor, byte budget và backpressure trước khi submit công việc.
8. Dùng EmbeddedChannel kiểm thử deadline, disconnect, completion race, cancellation và exactly-one terminal response.
9. Hiểu ý nghĩa kết quả nghiệp vụ **không xác định** khi timeout xảy ra sau một thao tác không thể đảo ngược.
10. Xây dựng checklist vận hành và quan sát metric cho tác vụ bị hủy hoặc hết hạn.

## 1. Vì sao phải hủy tác vụ khi client không còn đợi?

Giả sử client gửi một lệnh tính báo giá:

~~~text
Client              Netty EventLoop            Worker pool          Backend
  |-- REQ #42 ---------->|                          |                  |
  |                      |---- submit task #42 ---->|                  |
  |                      |                          |---- query ------->|
  |                      |                          |                  |
  X disconnected         |                          |                  |
  |                      | channelInactive          |                  |
  |                      |---- cancel #42 --------->|                  |
  |                      |                          |---- cancel? ---->|
  |                      |                          |                  |
  |                      |               worker result may arrive late |
  |                      |---- discard if stale -----------------------|
~~~

Nếu server không quan tâm sự kiện disconnect, worker có thể tiếp tục truy vấn và sau đó gọi writeAndFlush trên Channel không còn hoạt động. Khi điều này lặp lại với hàng nghìn kết nối, hàng đợi worker, bộ nhớ và số truy vấn backend có thể tăng mà không tạo giá trị cho client.

Tương tự, nếu request có deadline hai giây nhưng backend mất 30 giây, thông báo TIMEOUT cho client **không tự động hủy backend call**. Server phải chủ động gửi tín hiệu hủy tới phần việc có khả năng hủy, hủy timer, thu hồi quota và ngăn response muộn.

### Ba mức “hủy” phải phân biệt

| Mức | Nghĩa | Có bảo đảm dừng CPU/IO? |
| --- | --- | --- |
| **Logical cancellation** | Không còn chấp nhận kết quả, không ghi response muộn | Không |
| **Cooperative cancellation** | Token/interrupt được worker kiểm tra và tự thoát | Chỉ khi worker và thư viện hợp tác |
| **External operation cancellation** | Hủy query/HTTP request/RPC ở client backend | Tùy SDK/protocol/backend, không luôn tức thì |

**Hủy Future không phải rollback transaction.** Một task đã ghi database, publish event hoặc gọi thanh toán có thể vẫn tạo side effect dù request timeout hoặc client ngắt kết nối. Chính sách idempotency, transaction, reconciliation và trạng thái kết quả chưa xác định thuộc thiết kế nghiệp vụ.

## 2. Timeout không phải chỉ có một loại

| Loại timeout | Giám sát điều gì? | Cách xử lý chính |
| --- | --- | --- |
| **TCP connect timeout** | Thời gian thiết lập kết nối | Fail connect attempt, hủy công việc phụ thuộc |
| **TLS handshake timeout** | Thời gian hoàn thành TLS handshake | Fail handshake, close, không submit nghiệp vụ |
| **Read idle timeout** | Khoảng thời gian không có inbound read | Có thể đóng Channel theo policy |
| **Write timeout** | Một outbound write không hoàn tất trong khoảng cho phép | Fail write, cleanup hoặc close |
| **Request deadline** | Tổng ngân sách xử lý request cụ thể | Hủy per-request, trả TIMEOUT nếu còn kết nối |
| **Upstream RPC/DB timeout** | Thời gian backend operation | Fail/hủy operation tương ứng |
| **Client disconnect** | Channel bị đóng/hủy phiên | Hủy tất cả request còn gắn với Channel |
| **Shutdown deadline** | Thời gian tối đa để drain/cancel khi dừng server | Dừng nhận, hủy in-flight khi hết grace period |

**ReadTimeoutHandler không phải request timeout.** Client gửi byte đều đặn có thể tránh read-idle timeout nhưng vẫn giữ một task nghiệp vụ quá lâu. Ngược lại, một request đã offload có thể xử lý hợp lệ trong thời gian Channel không nhận thêm bytes. Dùng deadline gắn với request ID, không dùng mỗi “không có read” làm dấu hiệu công việc đã quá hạn.

### Deadline nên bắt đầu khi nào?

Tùy hợp đồng:
- **End-to-end request deadline:** bắt đầu từ khi request được chấp nhận hoặc từ deadline do caller truyền sau khi được giới hạn.
- **Execution timeout:** bắt đầu sau khi task thực sự được worker nhận; nếu bỏ qua thời gian nằm trong queue, caller có thể chờ lâu hơn SLA.
- **Upstream timeout:** ngân sách còn lại của deadline tổng, không reset về đầy đủ ở mỗi hop.

Đối với giới hạn trải nghiệm người dùng, nên đo **từ lúc nhận/chấp nhận request**, tính cả thời gian chờ worker queue, thay vì chỉ từ khi đoạn business code bắt đầu chạy.

## 3. Netty có hai vòng đời liên quan nhưng khác nhau

### Vòng đời của Channel

~~~text
REGISTERED -> ACTIVE -> [read/write events] -> INACTIVE -> UNREGISTERED
                         |
                         +-- có thể có exception, disconnect, shutdown
~~~

**channelInactive** báo Channel không còn active. Đây là tín hiệu quan trọng để hủy những tác vụ còn gắn với client, nhưng không bảo đảm mọi task đã kịp dừng tại thời điểm callback trả về.

**handlerRemoved** cũng cần cleanup nếu handler đang sở hữu per-channel state: một pipeline có thể bị sửa khi Channel còn mở. **Không được giả định chỉ có channelInactive mới giải phóng tài nguyên.**

### Vòng đời của một request

~~~mermaid
stateDiagram-v2
    [*] --> Accepted
    Accepted --> Running: submit thành công
    Accepted --> Rejected: queue full / quota
    Running --> Completed: worker result trước deadline
    Running --> TimedOut: deadline fired
    Running --> Cancelled: disconnect / app cancellation
    Completed --> [*]: one final response, release state
    TimedOut --> [*]: one timeout response nếu Channel sống
    Cancelled --> [*]: không ghi response vào Channel đã đóng
    Rejected --> [*]: overload response hoặc close
~~~

Đường **Completed**, **TimedOut** và **Cancelled** cạnh tranh với nhau. Cần một cơ chế chỉ chấp nhận **một kết quả cuối cùng** cho mỗi request. Nếu worker hoàn thành đồng thời với timeout, callback đến EventLoop muộn phải được coi là stale.

### Bất biến để code review

1. Mỗi request có **một requestId và một trạng thái terminal duy nhất**.
2. Một request bị xóa khỏi pending map trước khi hủy worker/công bố response cuối.
3. Chỉ EventLoop của Channel thay đổi map/trạng thái protocol.
4. Deadline timer bị cancel khi request đã hoàn tất theo đường khác.
5. Worker completion đi qua EventLoop trước khi kiểm tra còn quyền ghi không.
6. Khi Channel đã inactive, **không write response** cho request cũ.
7. Task đã hủy không được giữ ByteBuf hoặc reservation vô hạn.
8. Khi worker bỏ qua cancel, completion muộn **vẫn không thể resurrect request**.

## 4. Vì sao chỉ gọi Future.cancel(true) chưa đủ?

Với Java **java.util.concurrent.Future**, lời gọi **cancel(true)** có thể:
- Ngăn một task còn nằm trong queue được thực thi.
- Yêu cầu ngắt thread đang chạy nếu implementation hỗ trợ interruption.
- Đánh dấu Future ở trạng thái canceled.

**Không bảo đảm:** thread đang chạy dừng tức thì, blocking I/O tùy ý bị hủy, transaction đã commit được rollback hoặc side effect chưa xảy ra. Một đoạn code nuốt InterruptedException có thể tiếp tục chạy.

Với **CompletableFuture**, **cancel(...) chủ yếu chuyển trạng thái completion sang canceled**; tham số mayInterruptIfRunning không có cùng bảo đảm interrupt worker như FutureTask từ ExecutorService. Cần giữ **handle của thao tác thực** và một cancellation token để đề nghị hủy nguồn làm việc.

~~~java
// Chỉ hủy CompletableFuture dùng làm kết quả là KHÔNG ĐỦ:
CompletableFuture<String> result = new CompletableFuture<>();
result.cancel(true);

// Nếu một worker / RPC đang chạy độc lập và không được nối với
// cancellation, nó vẫn có thể tiếp tục tiêu tốn CPU/IO.
~~~

### Hủy hợp tác là hợp đồng với worker

Một worker nên thường xuyên:
- Kiểm tra token trước mỗi bước tốn kém.
- Kiểm tra Thread interruption ở điểm an toàn.
- Thoát khi nhận InterruptedException, giữ cờ interrupt khi thích hợp.
- Hủy request/statement tới backend nếu SDK hỗ trợ.
- Không bắt CancellationException rồi coi là thành công.
- Không tiếp tục tạo output buffer khi caller không còn chờ.

## 5. Vì sao mọi chuyển trạng thái terminal nên đi qua EventLoop?

Netty gán mỗi Channel cho một EventLoop. Business worker có thể chạy ở thread khác; timeout callback được schedule trên EventLoop; channelInactive cũng được giao qua pipeline. Nếu worker sửa trực tiếp **HashMap<Long, Pending>** cùng lúc EventLoop xử lý timeout, rất dễ gặp data race, double response hoặc ConcurrentModificationException.

Mẫu an toàn:

~~~text
Worker thread:
    businessFuture.whenComplete(result, error)
             |
             v
    channel.eventLoop().execute(() -> onResultOnEventLoop(...))

EventLoop:
    pending.get(requestId) == same pending object ?
          |
          +-- Có, Channel active → finalize + write response
          |
          +-- Không → result stale, discard
~~~

Khi **tất cả thay đổi trạng thái request đều tuần tự trên cùng EventLoop**, ta giảm đáng kể lock complexity. Phải giữ đúng contract khi một event loop task không được nhận lúc shutdown; lúc đó cleanup đã phải được xử lý bởi đường Channel close/cancel, và payload completion không được giữ buffer chưa release.

### Kết quả đến muộn là điều bình thường

~~~text
t=0 ms    Request #42 được nhận
t=150 ms  Worker đang gọi backend
t=1000 ms Deadline fired -> remove #42 + request cancellation
t=1100 ms Worker return "OK" vì backend không cancel tức thì
t=1101 ms EventLoop nhận callback cũ -> pending không còn #42 -> DROP
~~~

Server không được gửi OK 42 sau ERR 42 TIMEOUT, và không được tạo lại pending entry #42 từ callback cũ. Nếu requestId được tái sử dụng, phải kiểm tra **identity của pending object** chứ không chỉ requestId để kết quả cũ không ghi đè một request mới.

## 6. Mô hình protocol và giới hạn của ví dụ

Để tập trung vào cancellation, ta dùng **giao thức dòng UTF-8 trên TCP**:

~~~text
Client → Server:
REQ 42 calculate

Server → Client, một trong những kết quả:
OK 42 DONE
ERR 42 TIMEOUT
ERR 42 OVERLOADED
ERR 42 FAILED
ERR 42 DUPLICATE
ERR 42 BUSY
~~~

Mỗi dòng kết thúc bằng newline trên wire. **LineBasedFrameDecoder** giới hạn độ dài và tách request theo dòng; **StringDecoder** chuyển ByteBuf thành String; **StringEncoder** chuyển String response thành bytes.

**Ràng buộc demo:**
- requestId là số nguyên dương kiểu long.
- Một Channel được phép tối đa **8 request đang xử lý**.
- Để dễ theo dõi, requestId không được trùng trong tập pending.
- Timeout mặc định ví dụ **2 giây** từ lúc chấp nhận request.
- Worker pool có **số thread và queue hữu hạn**.
- Kết quả nghiệp vụ demo là chuỗi ngắn cố định DONE.
- Mỗi requestId chỉ được phát **một terminal response** nếu Channel còn sống.
- Connection đã đóng thì không cố gửi response.

Ở production, protocol nên có schema/version, length-prefix hoặc framing đã kiểm chứng, kiểm tra authentication/authorization, deadline, idempotency, ACK và response ordering theo contract. Nếu cho phép nhiều request song song, response có thể đến **khác thứ tự**, nên cần requestId để correlation.

## 7. CancellationToken: trạng thái hủy truyền tới business code

Một token nhỏ dùng AtomicBoolean để worker thread và EventLoop có thể quan sát cancellation:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

public final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    public boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    public boolean isCancelled() {
        return cancelled.get();
    }

    public void throwIfCancelled() {
        if (cancelled.get() || Thread.currentThread().isInterrupted()) {
            throw new CancellationException("Business work cancelled");
        }
    }
}
~~~

Token có ưu điểm không phụ thuộc vào việc Future được tạo bằng executor nào. Mỗi request **sở hữu một token riêng**, không dùng một token global cho toàn service. cancel() idempotent trả false nếu token đã bị hủy.

**CancellationToken chỉ là tín hiệu**, không phải một cơ chế có thể tự ngắt database query hoặc HTTP request. Business service phải thực sự kiểm tra nó và, nếu cần, gọi API cancel của thư viện I/O tương ứng.

## 8. Hợp đồng của một job có thể hủy

Tách interface để handler không phụ thuộc trực tiếp vào FutureTask, thread pool hay SDK backend:

~~~java
import java.util.concurrent.CompletionStage;

public interface BusinessJob {
    CompletionStage<String> result();

    // Non-blocking, idempotent, best-effort.
    void cancel();
}

public interface BusinessService {
    // Phải trả về nhanh: submit sang bounded executor hoặc async SDK.
    // Không chạy blocking business logic trên EventLoop.
    BusinessJob start(String payload);
}
~~~

**BusinessJob.cancel()** có thể gọi Future.cancel(true), hủy RPC, đánh dấu token hoặc cleanup tài nguyên. Nếu SDK không thể hủy công việc đã bắt đầu, implementation vẫn cần bảo đảm **late completion không được phép ghi response**, và việc dọn resources không bị bỏ quên.

**Không định nghĩa cancel() là lời gọi blocking** chờ worker dừng bằng Future.get() hoặc Thread.join(); callback timeout/channelInactive chạy trên EventLoop nên chỉ được gửi yêu cầu hủy nhanh rồi trả về.

## 9. BoundedWorkerBusinessService: hủy Future và kiểm tra token

Service mẫu dùng ThreadPoolExecutor có **4 worker và queue tối đa 32 task**. Hàm start chỉ submit, trả về nhanh; việc chờ giả lập 500 ms chạy trên worker, **không chạy trên EventLoop**.

Trong source Java thực tế, đặt CancellationToken, BusinessJob, BusinessService và các lớp tiếp theo vào file riêng tương ứng.

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CancellationException;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Future;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

public final class BoundedWorkerBusinessService implements BusinessService {
    private final ThreadPoolExecutor workers;

    public BoundedWorkerBusinessService(ThreadPoolExecutor workers) {
        this.workers = workers;
    }

    public static ThreadPoolExecutor newBoundedWorkers() {
        return new ThreadPoolExecutor(
            4, 4, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(32),
            new ThreadPoolExecutor.AbortPolicy());
    }

    @Override
    public BusinessJob start(String payload) {
        // Được gọi từ EventLoop: chỉ submit nhanh, không làm business I/O.
        CancellationToken token = new CancellationToken();
        CompletableFuture<String> outcome = new CompletableFuture<>();

        // submit có thể throw RejectedExecutionException nếu pool đầy.
        Future<?> task = workers.submit(() -> {
            try {
                // Chỉ mô phỏng công việc chậm trong WORKER thread.
                // Thay bằng DB/RPC có timeout/cancel riêng ở production.
                for (int step = 0; step < 10; step++) {
                    token.throwIfCancelled();
                    Thread.sleep(50);
                }
                token.throwIfCancelled();
                outcome.complete("DONE");
            } catch (InterruptedException interrupted) {
                Thread.currentThread().interrupt();
                outcome.completeExceptionally(interrupted);
            } catch (CancellationException cancelled) {
                outcome.completeExceptionally(cancelled);
            } catch (RuntimeException failed) {
                outcome.completeExceptionally(failed);
            }
        });

        return new BusinessJob() {
            private final AtomicBoolean cancelled = new AtomicBoolean();

            @Override
            public CompletionStage<String> result() {
                return outcome;
            }

            @Override
            public void cancel() {
                if (!cancelled.compareAndSet(false, true)) {
                    return;
                }

                // 1. Gửi cooperative cancellation.
                token.cancel();

                // 2. Ngăn task chưa chạy / yêu cầu interrupt worker.
                task.cancel(true);

                // 3. Cố loại FutureTask đã cancel khỏi bounded queue.
                //    Nếu đã chạy, remove không làm dừng công việc.
                if (task instanceof Runnable) {
                    workers.remove((Runnable) task);
                }

                // 4. Đánh dấu kết quả cancelled cho caller.
                //    CompletableFuture.cancel tự nó KHÔNG interrupt worker.
                outcome.cancel(false);
            }
        };
    }
}
~~~

### Phân tích từng đường hủy

- Khi task **đang nằm trong worker queue**, Future.cancel(true) có thể ngăn nó chạy; workers.remove giúp loại phần tử canceled khỏi queue để giải phóng slot nếu đã tìm thấy.
- Khi task **đã chạy**, interrupt chỉ là một tín hiệu. Thread.sleep trong demo sẽ phản ứng bằng InterruptedException; blocking JDBC/SDK khác có thể không tương đương.
- Khi task **đã complete**, hủy sau đó không đảo ngược kết quả hoặc side effect. Handler sẽ quyết định ai thắng cuộc đua hoàn tất/timeout.
- Outcome là CompletableFuture chỉ mang giá trị nhỏ bất biến (String), nên callback muộn có thể bị bỏ mà không giữ một ByteBuf chưa release.
- Shutdown worker pool thuộc **chủ sở hữu server**, không phải handler của từng Channel; không gọi shutdown trên mỗi disconnect.

**Lưu ý:** Một pool bounded queue không đảm bảo toàn service bounded memory nếu quá nhiều Channel vẫn giữ object lớn ở tầng ứng dụng hoặc tạo payload trước khi xin admission. Giới hạn số request per Channel, độ dài input và byte budgets toàn service cũng cần thiết.

### Không nhầm best-effort cancellation với task termination confirmed

Sau khi gọi BusinessJob.cancel(), caller chỉ biết **đã yêu cầu hủy**, không biết backend đã dừng hoặc transaction đã rollback. Nếu ứng dụng cần xác nhận dừng thật, thiết kế một trạng thái/job outcome riêng, không block EventLoop đợi nó.

## 10. Per-request state: chỉ một owner đưa ra terminal result

Mỗi Channel giữ các request đang chạy trong map. Mọi truy cập map và thao tác phát response được gom trên **EventLoop**; worker chỉ đưa completion về đó.

~~~java
// Trích đoạn minh họa các field cần có cho mỗi pending request:
final class PendingRequest {
    final long id;
    BusinessJob job;
    io.netty.util.concurrent.ScheduledFuture<?> deadlineTimer;

    PendingRequest(long id) {
        this.id = id;
    }
}
~~~

Không cần AtomicBoolean terminal riêng nếu **map identity** là điều kiện quyết định: request được xem là còn hợp lệ chỉ khi pending.get(id) tham chiếu **đúng Pending instance**.

### Tại sao phải so sánh object identity?

~~~text
Request A: id=42, token A
   timeout -> xóa khỏi map

Request B: id=42, token B
   mới được chấp nhận và được đặt vào map

Late completion của A đến
   nếu chỉ pending.containsKey(42): SAI -> có thể trả kết quả A cho B
   nếu pending.get(42) == token A: false -> DROP
~~~

Giới hạn ID được dùng lại trong protocol/demo; với hệ thống có correlation ID xuyên restart hoặc retry, nên có generation/epoch hoặc ID thực sự duy nhất trong phạm vi phù hợp.

## 11. CancelOnTimeoutHandler: một triển khai Netty có deadline và cleanup

Handler sau dùng một HashMap per Channel, tối đa 8 request đồng thời và một deadline timer cho mỗi request. Nó **không xử lý business trực tiếp** trên EventLoop. Callback hoàn thành từ worker được chuyển trở lại cùng EventLoop trước khi được phép quyết định response.

~~~java
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.ScheduledFuture;

import java.time.Duration;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.TimeUnit;

public final class CancelOnTimeoutHandler
        extends SimpleChannelInboundHandler<String> {

    static final int MAX_PENDING = 8;

    private final BusinessService service;
    private final long timeoutNanos;
    private final Map<Long, Pending> pending = new HashMap<>();
    private boolean stopped;

    private static final class Pending {
        final long id;
        BusinessJob job;
        ScheduledFuture<?> deadline;

        Pending(long id) {
            this.id = id;
        }
    }

    public CancelOnTimeoutHandler(
            BusinessService service, Duration timeout) {
        if (service == null || timeout == null
                || timeout.isZero() || timeout.isNegative()) {
            throw new IllegalArgumentException(
                "BusinessService and positive timeout required");
        }
        this.service = service;
        this.timeoutNanos = timeout.toNanos();
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, String line) {

        if (stopped || !ctx.channel().isActive()) {
            return;
        }

        String[] parts = line.split(" ", 3);
        if (parts.length != 3
                || !"REQ".equals(parts[0])
                || parts[2].isEmpty()) {
            respond(ctx, "ERR 0 BAD_REQUEST");
            return;
        }

        final long id;
        try {
            id = Long.parseLong(parts[1]);
            if (id <= 0) {
                throw new NumberFormatException("Nonpositive ID");
            }
        } catch (NumberFormatException invalid) {
            respond(ctx, "ERR 0 BAD_REQUEST");
            return;
        }

        if (pending.containsKey(id)) {
            respond(ctx, "ERR " + id + " DUPLICATE");
            return;
        }
        if (pending.size() >= MAX_PENDING) {
            respond(ctx, "ERR " + id + " BUSY");
            return;
        }

        Pending request = new Pending(id);
        pending.put(id, request);

        try {
            // Tính từ lúc accept, gồm cả thời gian chờ worker queue.
            request.deadline = ctx.executor().schedule(
                () -> onTimeout(ctx, request),
                timeoutNanos, TimeUnit.NANOSECONDS);

            // Phải chỉ submit nhanh; tuyệt đối không block EventLoop.
            request.job = service.start(parts[2]);
            if (request.job == null || request.job.result() == null) {
                throw new IllegalStateException("Invalid BusinessJob");
            }

            request.job.result().whenComplete((value, error) -> {
                // Callback có thể chạy trên worker thread.
                // Không sửa map hay write Channel ngay ở đây.
                try {
                    ctx.executor().execute(
                        () -> onCompleted(ctx, request, value, error));
                } catch (RejectedExecutionException eventLoopStopping) {
                    // EventLoop đã shutdown: không phát response muộn.
                    // Trong demo, result chỉ mang String bất biến.
                }
            });
        } catch (RejectedExecutionException overloaded) {
            terminateWithError(ctx, request, "OVERLOADED");
        } catch (RuntimeException failed) {
            terminateWithError(ctx, request, "FAILED");
        }
    }

    // Chỉ true với chính request instance còn active trong map.
    private boolean take(Pending request) {
        if (pending.get(request.id) != request) {
            return false;
        }
        pending.remove(request.id);
        if (request.deadline != null) {
            request.deadline.cancel(false);
        }
        return true;
    }

    private void onTimeout(
            ChannelHandlerContext ctx, Pending request) {
        if (!take(request)) {
            return; // Đã hoàn tất hoặc bị hủy theo đường khác.
        }

        // Xóa khỏi pending TRƯỚC khi yêu cầu cancel.
        requestCancel(request);

        // Chỉ gửi TIMEOUT nếu Channel vẫn còn sống.
        respond(ctx, "ERR " + request.id + " TIMEOUT");
    }

    private void onCompleted(
            ChannelHandlerContext ctx, Pending request,
            String value, Throwable error) {

        if (!take(request)) {
            return; // Timeout/disconnect đã thắng, bỏ stale completion.
        }
        if (!ctx.channel().isActive() || stopped) {
            return;
        }

        if (error != null || value == null) {
            respond(ctx, "ERR " + request.id + " FAILED");
        } else {
            // Protocol demo trả kết quả cố định, không phản xạ
            // chuỗi tùy ý do worker sinh ra vào line protocol.
            respond(ctx, "OK " + request.id + " DONE");
        }
    }

    private void terminateWithError(
            ChannelHandlerContext ctx, Pending request, String code) {

        if (!take(request)) {
            return;
        }

        // Bao gồm trường hợp service tạo job rồi lỗi ở khâu
        // đăng ký completion callback.
        requestCancel(request);
        respond(ctx, "ERR " + request.id + " " + code);
    }

    private static void requestCancel(Pending request) {
        if (request.job != null) {
            try {
                // Contract: phải nhanh, idempotent, không blocking.
                request.job.cancel();
            } catch (RuntimeException unexpected) {
                // Production: record metric và cleanup độc lập.
                // Không để một job lỗi ngăn cancel các job khác.
            }
        }
    }

    // Gọi khi Channel không còn dùng state của handler này.
    private void stopAll() {
        if (stopped) {
            return;
        }
        stopped = true;

        // Clear map TRƯỚC khi cancel: callback muộn bị vô hiệu.
        List<Pending> previous = new ArrayList<>(pending.values());
        pending.clear();

        for (Pending request : previous) {
            if (request.deadline != null) {
                request.deadline.cancel(false);
            }
            requestCancel(request);
        }
    }

    private static void respond(
            ChannelHandlerContext ctx, String line) {
        if (!ctx.channel().isActive()) {
            return;
        }
        // StringEncoder ở trước handler sẽ encode thành ByteBuf.
        ctx.writeAndFlush(line + "\n")
            .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        stopAll();
        ctx.fireChannelInactive();
    }

    @Override
    public void handlerRemoved(ChannelHandlerContext ctx) {
        stopAll();
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable error) {
        stopAll();
        ctx.close();
    }
}
~~~

### Phân tích đường thành công

~~~text
channelRead0
    -> pending.put
    -> schedule deadline
    -> service.start (non-blocking submit)
    -> completion arrives on worker
    -> EventLoop.execute(onCompleted)
    -> pending.get(id) == same object
    -> remove + cancel deadline
    -> Channel active?
         YES -> write OK
         NO  -> discard
~~~

### Phân tích đường timeout

~~~text
deadline event on Channel EventLoop
    -> take(request)
    -> remove map entry + cancel timer
    -> job.cancel(): token + Future interrupt + outcome cancellation
    -> write ERR TIMEOUT nếu Channel active

Late worker completion
    -> EventLoop callback
    -> take(request) = false
    -> no response
~~~

### Phân tích đường Channel close

~~~text
channelInactive or handlerRemoved
    -> stopped=true
    -> snapshot and clear pending
    -> cancel every deadline timer
    -> cancel each BusinessJob
    -> no write to inactive Channel
    -> late completions see missing request and are ignored
~~~

**Ràng buộc mô hình:** Handler dựa vào việc Netty gọi các lifecycle callbacks trên executor của Channel. Mọi public API do thread ngoài EventLoop sử dụng (ví dụ explicit cancel request) phải marshal về EventLoop trước khi sửa map. Đừng đánh dấu handler này @Sharable vì mỗi instance chứa trạng thái Channel riêng.

## 12. Vì sao thứ tự remove → cancel → respond quan trọng?

Nếu gọi job.cancel() **trước** khi xóa pending, cancellation có thể làm CompletableFuture hoàn thành ngay và kích hoạt callback. Một implementation callback không được marshal hoặc callback có cơ chế reentrancy có thể thấy request vẫn active và phát thêm FAILED bên cạnh TIMEOUT.

Mẫu ở trên:

1. Xác minh request object vẫn là owner hiện tại.
2. Remove entry khỏi map, cancel timer.
3. Gọi BusinessJob.cancel().
4. Nếu Channel còn active, phát một TIMEOUT response.

Khi completion chạy sau đó, nó bị loại bởi identity check. Đây là cách biến các cuộc đua không dự đoán trước thành kết quả logic **đơn nhất**.

### Timeout và success đến cùng lúc, ai thắng?

Nếu cả hai được queue tới EventLoop, callback nào **thực thi và take(request) thành công trước** sẽ quyết định kết quả. Callback còn lại phải no-op. Do đó, đây là guarantee về **một kết quả terminal**, không phải cam kết worker đã dừng trong cùng microsecond.

Nếu SLA yêu cầu không bao giờ trả success sau một **deadline tuyệt đối** dù EventLoop quá tải, cần lưu deadline monotonic và kiểm tra nó ngay trước khi finalize, bên cạnh ScheduledFuture. Một event-loop timer bị xử lý muộn do starvation không thay thế đồng hồ tuyệt đối.

### Có nên giữ timeout timer sau khi success?

Không. Mỗi request hoàn thành phải hủy timer đã lên lịch. Dù timer callback vẫn có thể chạy do race, identity check phải loại bỏ nó. Nếu không cancel timers, hàng nghìn scheduled tasks không cần thiết có thể chiếm hàng đợi và memory.

## 13. Cleanup phải idempotent trên mọi đường thoát

**channelInactive** có thể được gọi sau exception; **handlerRemoved** cũng có thể xảy ra khi pipeline dọn handler. Vì thế stopAll cần **idempotent**; một request không được cancel/release hai lần theo hai đường.

| Sự kiện | Map | Timer | Worker | Response |
| --- | --- | --- | --- | --- |
| Worker success đầu tiên | Remove one | Cancel | Đã hoàn thành | OK nếu active |
| Worker exception đầu tiên | Remove one | Cancel | Đã thất bại | ERR FAILED nếu active |
| Request timeout đầu tiên | Remove one | Cancel | Request cancellation | ERR TIMEOUT nếu active |
| Executor rejected | Remove one | Cancel | Không start hoặc cancel nếu có | ERR OVERLOADED |
| Channel inactive | Clear all | Cancel all | Cancel all | **Không ghi** |
| Handler removed | Clear all | Cancel all | Cancel all | Không ghi |
| Uncaught pipeline exception | Clear all | Cancel all | Cancel all | Close Channel |
| Late callback sau cancel | Không đổi | Không đổi | Ignore result | **Không ghi** |

Trong production, nếu một job cancel() ném RuntimeException, xử lý ghi metric và tiếp tục hủy **các job còn lại**. Bỏ trống catch trong ví dụ chỉ nhằm giữ tập trung vào flow; logging/metrics là phần bắt buộc của vận hành.

### Timeout riêng và disconnect đồng thời

Cả timeout và Channel close callbacks có thể gần nhau. Nếu timeout đã remove một request, stopAll sẽ không nhìn thấy request đó nữa; requestCancel đã được gọi rồi. Nếu Channel close thắng, pending bị clear, timeout callback về sau không thể tạo response. **Không viết logic phụ thuộc thứ tự cố định giữa network close và timer event.**

### Không tự ý đóng toàn Channel khi một request timeout

Nếu protocol hỗ trợ **multiplexing bằng requestId**, một request timeout không nhất thiết cần đóng cả Channel. Handler ví dụ trả ERR TIMEOUT cho request đó, trong khi các request khác có thể tiếp tục. Nếu framing/connection state đã hỏng hoặc đang handshake fail, **close toàn Channel** là hợp lý. Quyết định phải dựa trên contract giao thức, không áp dụng chung cho mọi lỗi.

## 14. Ghép pipeline TCP: frame trước, offload nghiệp vụ sau

Chúng ta dùng một server TCP đơn giản với LineBasedFrameDecoder, StringDecoder, StringEncoder và CancelOnTimeoutHandler:

~~~text
Client TCP bytes
  |
  v
LineBasedFrameDecoder(maxLineLength=4096)
  |
  v
StringDecoder(UTF-8)
  |
  v
CancelOnTimeoutHandler
  |
  +---- BusinessService.start(payload) ---- bounded worker queue
  |                                           |
  |                                           +-- completion/cancel
  |                                                   |
  +<------ EventLoop.execute(onCompleted) -------------+
  |
  v
StringEncoder(UTF-8) → TCP response bytes
~~~

Đây là code server chạy Netty 4.1.x. Thread chính chỉ dùng sync() để chờ bind/close; EventLoop handler không gọi API blocking.

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;

import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.concurrent.ThreadPoolExecutor;

public final class CancelableBusinessTcpServer {
    public static void main(String[] args) throws Exception {
        ThreadPoolExecutor businessWorkers =
            BoundedWorkerBusinessService.newBoundedWorkers();
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup io = new NioEventLoopGroup();

        Channel server = null;
        try {
            BusinessService service =
                new BoundedWorkerBusinessService(businessWorkers);

            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, io)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel channel) {
                        channel.pipeline()
                            .addLast("frame",
                                new LineBasedFrameDecoder(4096))
                            .addLast("decode",
                                new StringDecoder(StandardCharsets.UTF_8))
                            .addLast("encode",
                                new StringEncoder(StandardCharsets.UTF_8))
                            .addLast("business",
                                new CancelOnTimeoutHandler(
                                    service, Duration.ofSeconds(2)));
                    }
                });

            server = bootstrap.bind("127.0.0.1", 9100)
                              .sync().channel();

            System.out.println(
                "Cancelable server on 127.0.0.1:9100");
            server.closeFuture().sync();
        } finally {
            if (server != null) {
                server.close().syncUninterruptibly();
            }
            // Đóng các Channel con và cho handler cleanup.
            io.shutdownGracefully().syncUninterruptibly();
            boss.shutdownGracefully().syncUninterruptibly();

            // Worker pool có chủ sở hữu tại service/server level.
            businessWorkers.shutdownNow();
        }
    }
}
~~~

### Tại sao giới hạn ở cả decoder, handler và worker?

| Tầng | Giới hạn | Nếu thiếu |
| --- | --- | --- |
| TCP line decoder | Tối đa 4096 byte/line | Client có thể gửi dòng khổng lồ |
| Per-Channel handler | Tối đa 8 pending IDs | Một client giữ quá nhiều request |
| Worker pool | 4 threads + 32 queue slots | Queue submit không giới hạn |
| Per-request timer | 2 giây tính cả queue wait | Request nằm trong queue lâu hơn SLA |
| ByteBuf / serialization | Decode trong giới hạn | Buffer retention khi hủy |
| Global budget | Tổng memory/connections/in-flight | Nhiều Channel vẫn có thể vượt capacity |

Giới hạn queue/thread chỉ là một phần. Một service production có thể cần **global byte budget, bounded connection count, per-client rate limit, request timeout riêng theo endpoint** và deadline propagation tới backend.

### Tại sao không dùng Executor với CallerRunsPolicy?

Khi worker queue đầy, CallerRunsPolicy có thể chạy task trên **thread gọi submit**. Trong mẫu của bài, caller là **EventLoop**; chính sách này sẽ khiến business work được thực thi đồng bộ trên EventLoop, phá vỡ mục tiêu không chặn I/O. Vì vậy chọn **AbortPolicy** để fail fast và trả OVERLOADED.

### Thử nhanh với terminal

Một TCP client hỗ trợ gửi dòng có thể gửi:

~~~text
REQ 42 calculate
~~~

Với service mô phỏng hoàn thành dưới deadline, kỳ vọng:

~~~text
OK 42 DONE
~~~

Nếu cần thử timeout, giảm timeout xuống dưới thời gian worker mô phỏng hoặc dùng test clock/controlled worker như các mục tiếp theo. Không tạo load test không giới hạn trên production.

## 15. EmbeddedChannel: ManualService không cần ngủ thật

Muốn test timeout một cách **deterministic**, không nên dựa vào Thread.sleep rồi chờ số mili-giây thực. EmbeddedChannel có event loop clock mô phỏng với advanceTimeBy và runScheduledPendingTasks. Ta dùng ManualService có thể được test điều khiển hoàn tất/cancel.

~~~java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

final class ManualService implements BusinessService {
    final Map<String, ManualJob> jobs = new HashMap<>();

    @Override
    public BusinessJob start(String payload) {
        ManualJob job = new ManualJob();
        jobs.put(payload, job);
        return job;
    }

    ManualJob get(String payload) {
        return jobs.get(payload);
    }

    static final class ManualJob implements BusinessJob {
        final CompletableFuture<String> future = new CompletableFuture<>();
        boolean cancellationRequested;

        @Override
        public CompletionStage<String> result() {
            return future;
        }

        @Override
        public void cancel() {
            cancellationRequested = true;
            // CỐ Ý không complete future: mô phỏng backend bỏ qua hủy.
            // Test sẽ hoàn thành MUỘN để xác nhận stale response bị bỏ.
        }

        void succeed() {
            future.complete("DONE");
        }

        void fail() {
            future.completeExceptionally(
                new IllegalStateException("Simulated backend failure"));
        }
    }
}
~~~

**Giới hạn fixture:** ManualService không có thread thật và trường cancellationRequested chỉ được đọc/ghi tuần tự trong test. Nếu chạy nhiều threads, cần AtomicBoolean hoặc cơ chế đồng bộ phù hợp. Trong production, BusinessJob.cancel phải hủy SDK Future/IO và hoàn tất/cancel outcome nếu có thể; fixture cố ý bỏ qua để kiểm tra hành vi phòng thủ của handler.

## 16. Test timeout: không gửi success sau TIMEOUT

Ví dụ JUnit 5 dưới đây không dùng socket thực, chỉ đưa message dạng String vào handler. Vì **không lắp StringEncoder**, outbound trong test là String có newline, không phải ByteBuf.

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import org.junit.jupiter.api.Test;

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

class CancelOnTimeoutHandlerTest {

    private static EmbeddedChannel newChannel(ManualService service) {
        return new EmbeddedChannel(
            new CancelOnTimeoutHandler(
                service, Duration.ofSeconds(2)));
    }

    private static void expireDeadline(EmbeddedChannel channel) {
        channel.advanceTimeBy(3, TimeUnit.SECONDS);
        channel.runScheduledPendingTasks();
        channel.runPendingTasks();
    }

    @Test
    void timeoutCancelsJobAndLateCompletionIsIgnored() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 42 quote");
            assertNull(channel.readOutbound());

            ManualService.ManualJob job = service.get("quote");
            assertNotNull(job);
            assertFalse(job.cancellationRequested);

            expireDeadline(channel);

            assertTrue(job.cancellationRequested);
            assertEquals("ERR 42 TIMEOUT\n", channel.readOutbound());
            assertNull(channel.readOutbound());

            // Backend cố hoàn thành sau khi deadline thắng.
            job.succeed();
            channel.runPendingTasks();

            // Không được phát thêm OK 42 DONE.
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void successBeforeDeadlineCancelsTimer() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 7 fast");
            ManualService.ManualJob job = service.get("fast");

            job.succeed();
            channel.runPendingTasks();
            assertEquals("OK 7 DONE\n", channel.readOutbound());

            expireDeadline(channel);
            assertFalse(job.cancellationRequested);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }

    @Test
    void backendFailureProducesOneFailedResponse() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = newChannel(service);

        try {
            channel.writeInbound("REQ 9 fails");
            service.get("fails").fail();
            channel.runPendingTasks();

            assertEquals("ERR 9 FAILED\n", channel.readOutbound());
            expireDeadline(channel);
            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

### Vì sao dùng advanceTimeBy?

EmbeddedChannel cho phép điều chỉnh **đồng hồ của event loop test** mà không cần chờ hai giây thật. Sau khi advance, gọi runScheduledPendingTasks để thực thi timer đến hạn; runPendingTasks xử lý các callbacks được queue. Nhờ vậy, test độc lập với tốc độ CPU và scheduler của máy.

Điều này khác với timeout production: EventLoop.schedule sử dụng cơ chế thời gian nội bộ và callback sẽ chạy khi EventLoop có cơ hội xử lý task. Nếu EventLoop bị block, timer cũng bị xử lý trễ; vì vậy không được làm business work blocking trên EventLoop.

## 17. Test client đóng kết nối: cancel tất cả, không gửi response

Test này mô phỏng Channel bị đóng trước khi worker hoàn thành. **channelInactive** phải hủy job và mọi completion muộn không được phát output.

Bổ sung các phương thức sau vào cùng class CancelOnTimeoutHandlerTest ở mục 16:

~~~java
@Test
void disconnectCancelsPendingJobWithoutWriting() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 10 slow");
        ManualService.ManualJob job = service.get("slow");

        channel.close();
        assertTrue(job.cancellationRequested);

        // Giả lập SDK bỏ qua cancel rồi trả kết quả muộn.
        job.succeed();
        channel.runPendingTasks();

        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void disconnectCancelsAllConcurrentRequests() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 101 alpha");
        channel.writeInbound("REQ 102 beta");
        channel.writeInbound("REQ 103 gamma");

        channel.close();

        assertTrue(service.get("alpha").cancellationRequested);
        assertTrue(service.get("beta").cancellationRequested);
        assertTrue(service.get("gamma").cancellationRequested);

        service.get("alpha").succeed();
        service.get("beta").succeed();
        service.get("gamma").succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void handlerRemovalAlsoCancelsOutstandingWork() {
    ManualService service = new ManualService();
    CancelOnTimeoutHandler handler = new CancelOnTimeoutHandler(
        service, Duration.ofSeconds(2));
    EmbeddedChannel channel = new EmbeddedChannel(handler);

    try {
        channel.writeInbound("REQ 22 waiting");
        channel.pipeline().remove(handler);

        assertTrue(service.get("waiting").cancellationRequested);
        service.get("waiting").succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

### Vì sao handlerRemoved cũng quan trọng?

Netty pipeline có thể bị thay đổi vì HTTP→WebSocket upgrade, idle handler replacement, route rebinding hoặc cleanup. Nếu handler đang giữ map/timer mà bị remove khi Channel vẫn active, **chỉ xử lý channelInactive sẽ không đủ**. Việc giải phóng ở cả hai callback phải idempotent; handlerRemoved sau close không được double-cancel hoặc double-release.

## 18. Test race: requestId tái sử dụng và hoàn tất lỗi

Một lỗi tinh vi xảy ra khi request cũ đã timeout, client gửi **request mới cùng requestId**, rồi worker cũ trả kết quả. Handler phải so sánh **Pending object identity** để không trả nhầm kết quả cũ cho request mới.

~~~java
@Test
void oldCompletionCannotCompleteNewRequestWithReusedId() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 42 first");
        ManualService.ManualJob first = service.get("first");
        expireDeadline(channel);
        assertEquals("ERR 42 TIMEOUT\n", channel.readOutbound());

        // ID 42 được tái sử dụng sau timeout trong demo.
        channel.writeInbound("REQ 42 second");
        ManualService.ManualJob second = service.get("second");
        assertNotNull(second);

        // Completion cũ không thể lấy mất request mới.
        first.succeed();
        channel.runPendingTasks();
        assertNull(channel.readOutbound());

        second.succeed();
        channel.runPendingTasks();
        assertEquals("OK 42 DONE\n", channel.readOutbound());
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void duplicateActiveRequestIdIsRejectedWithoutCancellingOriginal() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        channel.writeInbound("REQ 7 original");
        channel.writeInbound("REQ 7 duplicate");
        assertEquals("ERR 7 DUPLICATE\n", channel.readOutbound());

        ManualService.ManualJob original = service.get("original");
        assertFalse(original.cancellationRequested);

        original.succeed();
        channel.runPendingTasks();
        assertEquals("OK 7 DONE\n", channel.readOutbound());
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

**Lưu ý về contract:** Một server thật có thể yêu cầu requestId duy nhất trong toàn phiên, hoặc một khoảng thời gian chống replay. Demo cho phép ID tái sử dụng sau khi request terminal để minh họa race. Đây là **quy tắc ứng dụng**, không phải điều kiện do Netty bắt buộc.

## 19. Test overload: pool từ chối phải fail-fast

Có hai loại quá tải khác nhau:
- **Per-Channel MAX_PENDING:** client đã có 8 request in-flight, trả BUSY cho ID mới.
- **Worker pool RejectedExecutionException:** pool/queue toàn service đã đầy, trả OVERLOADED, không giữ timer vô hạn.

~~~java
@Test
void perChannelPendingLimitRejectsNinthRequest() {
    ManualService service = new ManualService();
    EmbeddedChannel channel = newChannel(service);

    try {
        for (int id = 1; id <= 8; id++) {
            channel.writeInbound("REQ " + id + " work" + id);
        }

        channel.writeInbound("REQ 9 extra");
        assertEquals("ERR 9 BUSY\n", channel.readOutbound());

        for (int id = 1; id <= 8; id++) {
            assertNotNull(service.get("work" + id));
        }
        assertNull(service.get("extra"));
    } finally {
        channel.finishAndReleaseAll();
    }
}

@Test
void rejectedExecutorHasOneOverloadedResponse() {
    BusinessService rejectingService = payload -> {
        throw new java.util.concurrent.RejectedExecutionException(
            "Worker queue full");
    };

    EmbeddedChannel channel = new EmbeddedChannel(
        new CancelOnTimeoutHandler(
            rejectingService, Duration.ofSeconds(2)));

    try {
        channel.writeInbound("REQ 5 load");
        assertEquals("ERR 5 OVERLOADED\n", channel.readOutbound());

        expireDeadline(channel);
        assertNull(channel.readOutbound());
    } finally {
        channel.finishAndReleaseAll();
    }
}
~~~

Những test này khẳng định handler không giữ request pending khi service không thể nhận việc. **Không dùng CallerRunsPolicy**, vì nó có thể khiến chính EventLoop thực thi business code khi worker pool đầy.

## 20. EmbeddedChannel: kiểm tra codec và ByteBuf ownership

Các test trước đưa String trực tiếp vào handler. Test tích hợp pipeline thực tế nên gửi **raw ByteBuf**, cho LineBasedFrameDecoder và StringDecoder tự giải mã; response đi qua StringEncoder để tạo **ByteBuf outbound**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LineBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import io.netty.handler.codec.string.StringEncoder;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;
import java.time.Duration;

import static org.junit.jupiter.api.Assertions.*;

class CancelableTcpPipelineTest {

    @Test
    void framedUtf8RequestProducesFramedResponse() {
        ManualService service = new ManualService();
        EmbeddedChannel channel = new EmbeddedChannel(
            new LineBasedFrameDecoder(4096),
            new StringDecoder(StandardCharsets.UTF_8),
            new StringEncoder(StandardCharsets.UTF_8),
            new CancelOnTimeoutHandler(
                service, Duration.ofSeconds(2)));

        ByteBuf inbound = Unpooled.copiedBuffer(
            "REQ 123 sample\n", StandardCharsets.UTF_8);

        try {
            channel.writeInbound(inbound);

            service.get("sample").succeed();
            channel.runPendingTasks();

            ByteBuf outbound = channel.readOutbound();
            assertNotNull(outbound);
            try {
                assertEquals("OK 123 DONE\n",
                    outbound.toString(StandardCharsets.UTF_8));
            } finally {
                outbound.release();
            }

            assertNull(channel.readOutbound());
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

**Ownership:** Khi message được chuyển vào pipeline bằng writeInbound, test không release inbound ByteBuf thêm lần nữa; decoder/handler downstream sở hữu và xử lý nó. Sau readOutbound, test sở hữu ByteBuf phản hồi và phải release ở finally. Đây là mô hình tránh leak/double-release khi kiểm thử Netty.

## 21. ByteBuf và cancellation: bẫy lớn khi Future chưa từng chạy

Ở mẫu TCP dòng, **StringDecoder chuyển inbound ByteBuf thành String** trước khi gửi sang business worker. Worker chỉ giữ String có giới hạn độ dài. Vì vậy, cancel worker trước khi nó bắt đầu **không giữ một reference-counted ByteBuf chưa release**.

Với binary protocol hoặc payload lớn, điều này khác biệt rất quan trọng.

### Anti-pattern: giữ retainedSlice vào task queue

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf input) {

    ByteBuf retained = input.retainedSlice();

    // Ví dụ SAI nếu không có cleanup riêng khi cancel task đang QUEUED.
    Future<?> work = workers.submit(() -> {
        try {
            process(retained);
        } finally {
            retained.release();
        }
    });

    // Nếu work.cancel(true) trước khi task chạy,
    // Runnable không chạy => finally không chạy => retained bị leak.
}
~~~

Đoạn trên minh họa vấn đề: **finally bên trong Runnable chỉ chạy nếu Runnable thực sự bắt đầu thực thi**. Khi Future bị cancel trong worker queue, Runnable có thể không bao giờ chạy. ByteBuf retained nằm trong closure của task có thể bị giữ lâu hoặc leak nếu không có cleanup độc lập cho nhánh cancel-before-start.

### Mẫu đơn giản hơn: copy dữ liệu nhỏ theo quota

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, ByteBuf frame) {

    if (frame.readableBytes() > MAX_PAYLOAD_BYTES) {
        ctx.close();
        return;
    }

    byte[] data = new byte[frame.readableBytes()];
    frame.getBytes(frame.readerIndex(), data);

    // Truyền immutable hoặc privately-owned byte[] tới bounded service.
    // submitOwnedBytes phải kiểm soát queue/cancel/deadline tương tự handler.
    submitOwnedBytes(data);
}
~~~

Đây là **fragment minh họa**, không phải một class Java hoàn chỉnh: MAX_PAYLOAD_BYTES và submitOwnedBytes do ứng dụng định nghĩa. Khi dùng SimpleChannelInboundHandler<ByteBuf> với autoRelease mặc định, **không tự release frame** sau channelRead0. Việc copy sang byte[] nhỏ có quota loại bỏ rủi ro retain/release xuyên qua một task bị cancel trước khi chạy.

Nếu cần zero-copy/retained views cho dữ liệu lớn:
1. Định nghĩa **owner rõ ràng** cho buffer khi queued, running, canceled và completed.
2. Khi cancel trước lúc worker start, owner của queue phải release.
3. Khi worker đã start, worker sở hữu view và release trong finally khi dừng.
4. Dùng state machine/atomic handoff tránh cả queue và worker release cùng buffer.
5. Nếu cancel trong lúc worker vẫn đọc, **không release buffer dưới tay worker**; đợi worker ack/dừng an toàn.
6. Hạn chế số retained buffers, bytes và thời gian giữ trên toàn process.

**Một công việc bị hủy về mặt logic vẫn có thể đang giữ memory về mặt vật lý.** Đếm quota/metrics cho cả active workers chưa thoát, retained ByteBuf và kết quả completion đang đợi EventLoop.

### Outbound ByteBuf có vòng đời riêng

Nếu worker tạo ByteBuf response trên worker thread:
- Trước khi gửi lại EventLoop, response buffer thuộc worker/request.
- Nếu Channel đã đóng hoặc request timeout trước khi bàn giao, response buffer phải release.
- Nếu đã gọi ctx.writeAndFlush(response), ownership chuyển cho Netty; không release lần hai.
- Nếu EventLoop từ chối schedule callback vì shutdown, đường catch phải release response buffer chưa chuyển ownership.

Vì vậy ví dụ chính chỉ chuyển **String nhỏ bất biến** về EventLoop để giảm số nhánh lifetime trong bài học.

## 22. Hủy business I/O thực tế: database, HTTP upstream và message broker

Một worker thread interrupt không tự động đồng nghĩa query/database hoặc remote RPC bị dừng. Cần kết nối cancellation với chính API của hệ thống đích.

| Backend | Cancel/timeout có thể dùng | Hạn chế |
| --- | --- | --- |
| JDBC | Statement.cancel(), query timeout, connection/session timeout | Driver/server không bảo đảm dừng hoặc rollback ngay |
| Async HTTP client | Cancel handle của request, timeout/deadline theo API | Server upstream có thể đã xử lý side effect |
| Netty outbound RPC | Promise/ChannelFuture/correlation state và cancel protocol nếu có | Hủy Future không rút lại bytes đã gửi |
| Database reactive driver | Subscription.cancel(), driver deadline | Tùy driver và operation đã được commit |
| Kafka/message broker | Pause/stop consumption, cancel local processing, nack/requeue theo policy | Message có thể đã ack/commit hoặc publish |
| CPU worker | CancellationToken, thread interruption | Loop phải kiểm tra token định kỳ |
| File streaming | Hủy read request, đóng stream, giới hạn chunk | Blocking I/O hoặc OS operation có thể không ngắt tức thời |

### Ví dụ ý tưởng khi JDBC

~~~java
// Chạy ở bounded worker, KHÔNG ở Netty EventLoop:
try (PreparedStatement statement =
         connection.prepareStatement("SELECT value FROM items WHERE id=?")) {

    statement.setQueryTimeout(2);
    statement.setString(1, itemId);

    // Khi request hủy, chủ sở hữu job có thể gọi statement.cancel()
    // theo contract của driver; kiểm tra thread safety tương ứng.
    try (ResultSet rs = statement.executeQuery()) {
        token.throwIfCancelled();
        // Đọc kết quả có giới hạn.
    }
}
~~~

Đây là **fragment minh họa** cho mối liên hệ giữa query timeout, token và Statement.cancel. Không chuyển Statement/Connection giữa threads một cách tùy tiện; driver có thể có hạn chế thread-safety và transaction state. Nếu cancellation callback chạy ở EventLoop, API cancel có thể block; hãy dispatch theo một cơ chế riêng có bound/deadline thay vì giữ EventLoop.

### Khi upstream đã thực hiện side effect

Request thanh toán bị timeout sau khi gửi lệnh debit không có nghĩa lệnh chưa được thực hiện. Do đó:
- Trả trạng thái **UNKNOWN/PENDING** thay vì hứa chắc “thất bại không tác dụng”.
- Dùng idempotency key để tránh lặp debit khi client retry.
- Định nghĩa API tra cứu trạng thái hoặc reconciliation.
- Phân biệt timeout của client **không thấy kết quả** với backend **báo chắc chắn rollback/thất bại**.
- Không hủy một transaction đang commit theo cách khiến dữ liệu rơi vào trạng thái không được giám sát.

## 23. Deadline propagation: dùng một ngân sách thay vì reset timeout

Khi nghiệp vụ gọi nhiều upstream nối tiếp, nếu mỗi hop có timeout 2 giây mà tổng request budget chỉ 2 giây, reset timeout ở từng hop có thể khiến request chờ 6–10 giây.

Mẫu deadline dựa trên **System.nanoTime()** cho các phép tính **trong cùng JVM**:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;

long startedAt = System.nanoTime();
long deadlineAt = startedAt + Duration.ofSeconds(2).toNanos();

// Trước một upstream call khác:
long remainingNanos = deadlineAt - System.nanoTime();
if (remainingNanos <= 0) {
    throw new java.util.concurrent.TimeoutException(
        "Request deadline expired");
}

long backendTimeoutMillis =
    Math.max(1L, TimeUnit.NANOSECONDS.toMillis(remainingNanos));
// Đặt timeout của client SDK không vượt tổng budget còn lại.
~~~

**Lưu ý overflow/clock:** Với deadline durations hữu hạn được giới hạn hợp lý, cộng System.nanoTime theo cách chuẩn có thể dùng trong một process; cần xử lý overflow khi nhận timeout tùy ý hoặc cực lớn. Không serialize giá trị nanoTime tuyệt đối giữa các server, vì mỗi process có mốc đồng hồ đơn điệu khác nhau. Truyền **remaining timeout** hoặc **wall-clock deadline đã kiểm soát clock skew** tùy hợp đồng hệ thống.

### Admission và deadline khi worker queue đầy

Nếu job mất 1,5 giây trong queue và tổng budget 2 giây, worker chỉ còn khoảng 0,5 giây. Bắt đầu đếm timeout từ lúc worker chạy là sai so với end-to-end SLA. Handler mẫu **schedule deadline ngay lúc accept**, nên task chưa kịp chạy vẫn có thể bị cancel trong queue.

## 24. Disconnect có thể được phát hiện muộn

Khi client gọi close() hoặc máy khách mất mạng, server không nhất thiết nhận ngay **channelInactive** tại đúng thời điểm người dùng không còn chờ. TCP có thể mất thời gian phát hiện half-open connection, mạng đứt không báo FIN/RST hoặc thiết bị trung gian giữ socket.

Vì vậy, không nên chọn duy nhất một dấu hiệu:

- **channelInactive:** cleanup ngay khi Channel thực sự bị đóng.
- **Application request deadline:** chặn task sống quá lâu dù Channel vẫn active.
- **Read/idle timeout:** xác định một số kết nối không hoạt động, theo policy giao thức.
- **Ping/Pong hoặc heartbeat:** quan sát liveness nếu protocol cần và hỗ trợ.
- **Explicit client cancellation:** nếu protocol có thông điệp CANCEL requestId, server có thể xử lý sớm.
- **Server shutdown:** hủy sau grace period ngay cả khi network socket chưa báo close.

### Một ví dụ với IdleStateHandler

~~~java
pipeline.addLast("idle", new IdleStateHandler(
    30, 0, 0, TimeUnit.SECONDS));
pipeline.addLast("business",
    new CancelOnTimeoutHandler(service, Duration.ofSeconds(2)));
~~~

Với IdleStateHandler, khi không có read trong thời gian đã cấu hình, nó phát **IdleStateEvent**; bản thân event không tự hủy business tasks. Một handler/lifecycle policy phải quyết định đóng Channel hoặc giữ kết nối. Với giao thức raw TCP ở bài, nếu chọn close khi reader idle thì channelInactive của business handler sẽ cleanup.

**Đừng đóng một connection đang xử lý request dài chỉ vì không có inbound bytes** nếu giao thức cho phép client gửi một request rồi đợi kết quả. Idle timeout phải được chọn theo use case, không lấy nó thay cho business deadline.

### Client gửi CANCEL requestId

Nếu protocol hỗ trợ lệnh CANCEL 42, hãy xử lý nó trên EventLoop:

~~~text
Client → Server: CANCEL 42
EventLoop:
  lookup pending[id=42]
  if found:
    remove pending entry
    cancel deadline timer
    request job cancellation
    optionally send ACK_CANCEL 42
  else:
    return already-complete/not-found according to contract
~~~

Cần **authentication/authorization** để một client không thể hủy job của tenant khác. Nếu client gửi CANCEL trong khi kết quả đã hoàn tất, response ACK_CANCEL không nên hứa chắc side effect đã rollback; chỉ xác nhận trạng thái hủy logic theo contract.

## 25. Graceful shutdown và drain/cancel còn đang chạy

Khi service triển khai phiên bản mới hoặc ngừng hoạt động, mục tiêu là:
1. Ngừng nhận kết nối/request mới.
2. Cho các task ngắn đã chấp nhận cơ hội hoàn thành trong grace period.
3. Khi grace period hết, yêu cầu cancel các task còn lại.
4. Đóng Channel, để channelInactive/handlerRemoved cleanup per-Channel state.
5. Shutdown worker pool và các backend clients sau khi xử lý các task còn active.
6. Xác minh không còn ByteBuf retained, timer hoặc worker queue treo.

~~~text
RUNNING
  |
  v
DRAINING: stop accepting / reject new work
  |
  +--> completed existing tasks -> final response
  |
  +--> deadline or grace elapsed
            |
            v
      CANCEL PENDING TASKS
            |
            v
      CLOSE CHANNELS
            |
            v
      TERMINATE WORKERS / CLEANUP
~~~

### Không nhầm đóng listening Channel với đóng tất cả client Channels

Đóng Channel mà ServerBootstrap bind chỉ ngừng listener chấp nhận kết nối mới. Những child Channels đang active có lifecycle riêng; cần ChannelGroup/tracking hoặc shutdown EventLoopGroup theo chính sách để đảm bảo per-client cleanup.

Một hướng xây dựng:

~~~java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup clients =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// Trong ChannelInitializer, thêm child Channel sau khi chấp nhận:
clients.add(childChannel);

// Khi đã hết drain deadline, đóng các client Channels còn lại:
clients.close();

// Đợi ChannelGroupFuture ở thread shutdown riêng nếu cần.
// Không gọi await()/sync() trong EventLoop callback.
~~~

Đoạn trên minh họa API tracking/lifecycle, không phải một server main hoàn chỉnh. Chủ sở hữu shutdown phải **không block EventLoop**, không shutdown worker pool trước khi đã quyết định xử lý các tác vụ queued/running, và có maximum grace period để process không chờ vô hạn.

### Đóng Channel khác dừng side effect

Nếu một job đã chuyển việc sang hệ thống bền vững (queue/database batch), đóng Channel có thể chỉ hủy **đợi phản hồi của client**, còn công việc đã được ghi vào durable queue có thể tiếp tục. Phải quyết định rõ đâu là task **tied-to-connection** và đâu là task **durable/independent**. Không hủy một thanh toán đã durable bằng cách xóa record chỉ vì socket đóng.

## 26. Capacity và backpressure đi cùng cancellation

Một ứng dụng có thể cancel đúng nhưng vẫn overload nếu nó tiếp nhận số task mới nhanh hơn số task thực sự dừng. Chỉ đếm pending map có thể sai khi worker bỏ qua interruption.

| Loại tài nguyên | Cách giới hạn |
| --- | --- |
| Per-Channel pending requests | MAX_PENDING=8 trong demo |
| Worker running threads | Core/maxPoolSize hữu hạn |
| Worker queued tasks | ArrayBlockingQueue có bound |
| Per-message input bytes | LineBasedFrameDecoder / payload max |
| Global in-flight memory | Semaphore/byte-credit admission |
| Backend active calls | Pool/limiter riêng cho DB/RPC |
| Scheduled deadline tasks | Tương ứng pending request; cancel khi terminal |
| Results/response buffers | Bounded per-Channel outbound pending |
| EventLoop task queue | Không schedule completion/task vô hạn |
| Retry attempts | Bounded retries + deadlines |

### Logical pending và physical running khác nhau

Sau timeout, handler xóa pending entry và có thể lập tức nhận request khác. Nhưng nếu worker/backend không phản ứng với hủy, resource cũ vẫn chiếm CPU, connection hoặc memory. Vì thế:
- **Logical pending count** đo request còn hợp lệ với caller.
- **Physical worker count** đo công việc đang tiêu tốn tài nguyên.
- **Cancellation requested count** không đồng nghĩa **cancellation acknowledged count**.
- Quota cho backend concurrency nên được trả khi backend thực sự kết thúc, không chỉ khi xóa pending logical state.
- Khi circuit breaker mở hoặc backend chậm, reject sớm thay vì tạo thêm việc đã biết sẽ timeout.

Đây là điểm then chốt để tránh vòng lặp: **request timeout → release quota quá sớm → accept request mới → worker cũ chưa dừng → overload nặng hơn**.

### Backpressure từ Channel ra ứng dụng

Nếu client không đọc response, Channel có thể chuyển sang **unwritable**. Điều này là tín hiệu giảm/đình chỉ producer chứ không tự chặn write. Khi request hoàn tất, response không được enqueue vô hạn; phải phối hợp Channel.isWritable, outbound queue/credit và write Future failure. Một response có thể nhỏ trong demo, nhưng ở production có thể là file, ảnh hoặc nhiều HTTP chunks.

Không dùng channelWritabilityChanged như một tín hiệu đủ để hủy **toàn bộ** business work; policy tùy use case: có thể pause result stream, ưu tiên timeout, hoặc chuyển sang durable store.

## 27. Phân loại lỗi đúng giao thức

Trong bài dùng giao thức dòng, các response là **ERR TIMEOUT, ERR OVERLOADED, ERR FAILED, ERR BUSY**. Khi áp dụng sang các protocol khác, ý nghĩa phải được ánh xạ đúng:

| Trường hợp | Raw TCP mẫu | HTTP/1.1 gợi ý | WebSocket gợi ý |
| --- | --- | --- | --- |
| Business deadline hết | ERR TIMEOUT | 504 nếu gateway upstream timeout, hoặc mã ứng dụng hợp lý | Application error có requestId nếu kết nối còn sống |
| Worker pool đầy | ERR OVERLOADED | 503 Service Unavailable/429 tùy nguyên nhân | Application overload response hoặc close theo policy |
| Client chưa gửi request hoàn chỉnh | Không đủ frame | 408 khi request read timeout theo semantics | Message/framing timeout theo protocol |
| Connection đã đóng | Không gửi response | Không thể gửi HTTP response | Không gửi data frame sau Close |
| Một tác vụ bị hủy, connection còn | Remove ID, giữ Channel | Cancel per-request nếu protocol cho phép | Cancel per-message |
| Server bị lỗi | ERR FAILED | 500 hoặc status cụ thể | Application error / Close 1011 tùy mức lỗi |

**408 và 504 không đồng nghĩa:** HTTP 408 liên quan thời gian server chờ request từ client; 504 thường dành cho gateway/proxy không nhận được phản hồi upstream kịp hạn. Một endpoint ứng dụng riêng có thể dùng 503/422 hoặc schema lỗi cho timeout nghiệp vụ theo contract.

### HTTP/2, gRPC và nhiều stream trên một connection

Trong HTTP/2, một TCP/TLS Channel có thể chứa nhiều streams. Nếu **một stream bị reset hoặc hủy**, connection có thể vẫn active. Do đó, chỉ dùng **channelInactive** là chưa đủ: cần hook hủy **per-stream** và giữ danh sách tác vụ theo stream/request ID. gRPC thường có deadline/cancellation context riêng; bridge cancellation tới backend, và kiểm tra completion trước khi gửi response trên stream đã đóng.

### UDP không có khái niệm client TCP Channel close tương đương

Với UDP datagrams, một DatagramChannel server thường phục vụ nhiều peer. Không thể dùng channelInactive của UDP Channel để nhận biết một **client cụ thể** đã dừng đợi. Dùng requestId, peer address, expiry, cancellation message và quota theo peer; hủy khi deadline hoặc session protocol hết hạn.

## 28. Observability: chứng minh việc hủy thực sự có tác dụng

| Metric gợi ý | Ý nghĩa |
| --- | --- |
| business_requests_accepted_total | Request được chấp nhận |
| business_requests_completed_total | Completion trước deadline |
| business_requests_timed_out_total | Request hết hạn |
| business_requests_cancelled_disconnect_total | Hủy do Channel inactive |
| business_requests_cancelled_explicit_total | Hủy từ app/client command |
| business_worker_cancel_requested_total | Đã gửi yêu cầu hủy worker/backend |
| business_worker_cancel_acknowledged_total | Worker/backend thực sự xác nhận dừng |
| business_late_completion_discarded_total | Kết quả đến sau terminal state |
| business_pending_requests | Số pending IDs còn hợp lệ |
| business_worker_queue_depth | Số task đang chờ worker |
| business_worker_running | Số task đang chạy |
| business_worker_rejections_total | Bounded executor từ chối |
| business_time_to_cancel_ms | Thời gian từ yêu cầu hủy đến worker dừng |
| business_request_duration_ms | Độ trễ request chấp nhận→terminal |
| business_backend_active_calls | Số DB/RPC chưa thực sự thoát |
| business_pending_bytes | ByteBuf/immutable data còn bị giữ |
| business_write_failures_total | Response write không thành công |

Không phải metric nào cũng có sẵn từ Netty; nhiều metric phải được service/worker implement theo sự kiện. Không tạo metric label chứa requestId bất kỳ, user ID hoặc full URL do client gửi: cardinality có thể vô hạn và gây rò rỉ thông tin nhạy cảm.

### Log sự kiện an toàn

Nên log:
- Request ID đã chuẩn hóa và correlation/trace ID được kiểm soát.
- Loại terminal state: COMPLETED / TIMEOUT / CANCELLED / REJECTED.
- Thời gian queue wait, execution, cancel requested và cancel confirmed.
- Channel/session ID dạng sampling khi cần debug.
- Class của exception, backend service và cancellation reason.

Không log toàn bộ payload, token bí mật, SQL parameters nhạy cảm hoặc raw ByteBuf. Một client gửi nhiều request malformed/timeout có thể tạo log flood; cần sampling/rate limit.

### Runbook khi số task canceled tăng nhưng CPU không giảm

1. Kiểm tra worker pool active count/queue depth.
2. Xác định có worker nuốt InterruptedException hoặc bỏ qua token không.
3. Xem SDK backend có cancel handle, timeout và release connection không.
4. Phân biệt logical pending đã giảm với physical running chưa giảm.
5. Kiểm tra queued FutureTask canceled có được loại khỏi queue không.
6. Xem pending CompletableFuture callbacks có giữ Channel/ByteBuf lâu sau disconnect không.
7. Kiểm tra circuit breaker, admission control và retry storm.
8. Test shutdown/disconnect/timeout bằng load test có deadline và leak detector.
9. Chỉnh policy/SDK thay vì chỉ tăng số threads/heap/timeout.

## 29. Những sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ timeout response, không yêu cầu cancel backend | Task vẫn chiếm tài nguyên | BusinessJob.cancel và upstream cancellation |
| Chỉ gọi CompletableFuture.cancel(true) | Worker vẫn có thể chạy | Giữ FutureTask/SDK handle + token |
| Gọi Future.get hoặc sync trên EventLoop | Chặn I/O/timer, deadlock/tail latency | Non-blocking callback |
| Worker gọi ctx.writeAndFlush trực tiếp khi hoàn thành | Race timeout/close, response stale | Marshal về EventLoop và kiểm tra Pending identity |
| Hủy trước rồi mới xóa pending | Reentrant completion có thể gửi FAILED lẫn TIMEOUT | Remove terminal state trước cancel |
| Không hủy deadline timer khi success | Timer tasks thừa, callback đua | Cancel timer khi take() thành công |
| Chỉ cleanup khi channelInactive | Handler removed vẫn giữ refs | Cleanup idempotent cả handlerRemoved |
| Giữ ByteBuf retained trong queued Future | Cancel trước khi run khiến finally không chạy | Owned payload lifecycle hoặc bounded copy |
| Release ByteBuf trong cả cancel và worker finally | Double-release/use-after-free | State machine ownership và CAS handoff |
| Một Channel vô hạn request | Per-connection memory/callback tăng | MAX_PENDING + per-request deadline |
| Dùng Executors.newFixedThreadPool mà không nhìn queue | Queue mặc định có thể không bounded | ThreadPoolExecutor + ArrayBlockingQueue + AbortPolicy |
| Dùng CallerRunsPolicy từ EventLoop | Blocking business chạy ngay trên EventLoop | Abort/reject hoặc safe async admission |
| Xóa pending map và trả quota CPU ngay khi cancel | Worker vật lý chưa dừng | Phân biệt logical vs physical resource quota |
| Tái sử dụng requestId nhưng chỉ kiểm tra containsKey | Completion cũ có thể ghi nhầm request mới | So sánh Pending object identity |
| Reset timeout ở mỗi upstream hop | Tổng request vượt SLA | Propagate remaining deadline |
| Retry ngay khi timeout không idempotency | Side effect trùng | Idempotency key, status lookup |
| Gửi OK sau ERR TIMEOUT | Hai kết quả cuối mâu thuẫn | Exactly-one-terminal-state check |
| Gửi response vào Channel đã close | Write failures, giữ pending data | Check active và cleanup, không retry vào Channel cũ |
| Dùng ReadTimeoutHandler làm business timeout | Lỗi logic với long-running request | Per-request scheduled deadline |
| Tin rằng client close được phát hiện lập tức | Work không được cancel khi half-open | Deadline + heartbeat + disconnect cleanup |
| Không log trạng thái hủy thực tế | Khó biết cancel có hiệu lực không | Metrics requested vs acknowledged |

### Ví dụ minh họa race sai

~~~java
// SAI: callback worker giữ trực tiếp ctx và không có request-state check.
backendFuture.whenComplete((value, error) -> {
    if (error == null) {
        ctx.writeAndFlush(value); // Có thể đã TIMEOUT hoặc Channel inactive.
    }
});

// SAI: timeout chỉ gửi lỗi nhưng không hủy business work.
ctx.executor().schedule(
    () -> ctx.writeAndFlush("ERR TIMEOUT\n"),
    2, TimeUnit.SECONDS);
~~~

Cả hai đoạn code trên thiếu terminal state owner, thiếu cancellation handle, thiếu resource cleanup. **Một timeout response không phải là cơ chế hủy task.**

## 30. Checklist thiết kế và bài tập thực hành

### Checklist cho code review

1. Có **requestId + pending owner** rõ ràng cho mỗi tác vụ không?
2. Deadline bắt đầu từ lúc request được chấp nhận, gồm queue wait không?
3. Có giới hạn **per-channel pending**, worker queue và **global in-flight memory** không?
4. Có đảm bảo business operation không blocking EventLoop không?
5. Worker có **CancellableJob/BusinessJob handle** thay vì chỉ CompletableFuture outcome không?
6. Cancel operation có non-blocking, idempotent và hợp tác với worker/upstream SDK không?
7. Timeout callback có xóa pending trước khi gọi cancel không?
8. Worker completion có được marshal về Channel EventLoop không?
9. Completion có xác minh **request object identity**, Channel active và trạng thái terminal không?
10. Thành công/thất bại/timeout/close có hủy deadline timer đúng một lần không?
11. channelInactive có hủy toàn bộ task đang gắn với Channel không?
12. handlerRemoved có cleanup giống channelInactive theo cách idempotent không?
13. Nếu EventLoop shutdown, callback muộn có bỏ kết quả mà không leak ByteBuf không?
14. Nếu job cancel trước khi worker bắt đầu, queued retained ByteBuf có đường release không?
15. Nếu worker đang đọc ByteBuf, có ngăn cancel path release dưới tay worker không?
16. Có tránh xóa physical resource quota trước khi worker/backend thật sự kết thúc không?
17. Có chống retry side effect trùng khi client thấy timeout không?
18. Timeout có được phân biệt với HTTP 408, 504, 503 hoặc protocol error khác không?
19. Có cân nhắc Channel half-open, idle/heartbeat và shutdown grace period không?
20. Có test deterministic cho timeout, late completion, disconnect và reused requestId không?
21. Có test worker queue rejected, per-channel BUSY và eventual cleanup không?
22. Có bảo vệ log/metrics khỏi payload nhạy cảm và high cardinality không?
23. Nếu backend không thể cancel, có upper bound deadline và stale-response protection không?
24. Khi service shutdown, ai ngừng accept, ai đóng client Channels và ai shutdown worker pool?
25. Có test slow backend/slow client với memory, EventLoop latency và worker metrics không?

### Bài tập A — Timeout thắng completion

Dùng ManualService, gửi REQ 42 rồi advance event loop clock quá deadline. Kiểm tra:
- Nhận duy nhất ERR 42 TIMEOUT.
- BusinessJob.cancel được gọi.
- Worker complete muộn không tạo response thứ hai.
- Timer đã được loại khỏi request state.
- Không giữ pending entry cho request cũ.

### Bài tập B — Completion thắng timeout

Gửi một request khác và hoàn thành nó trước deadline. Sau đó advance clock vượt timeout. Kiểm tra:
- Nhận duy nhất OK.
- Không có TIMEOUT sau OK.
- Không gọi cancel job thành công chỉ vì timer cũ.
- Handler vẫn xử lý request tiếp theo.

### Bài tập C — Disconnect trước khi worker chạy

Tạo executor chỉ có một thread, một queue hữu hạn; làm worker đang bận để request mới nằm trong queue. Đóng Channel trước khi request mới chạy, kiểm tra:
- FutureTask queued bị hủy và được remove nếu khả dụng.
- Pending map/timer được cleanup.
- Không có response vào Channel đã đóng.
- Nếu task giữ ByteBuf, ownership cleanup vẫn diễn ra khi nó **không bao giờ chạy**.

### Bài tập D — Hủy lúc backend đã tạo side effect

Giả lập một operation ghi dữ liệu rồi block trước khi trả ACK. Client timeout và retry với cùng idempotency key. Thiết kế:
- State result có thể là UNKNOWN.
- Idempotency key tránh ghi hai lần.
- Một API trạng thái xác nhận kết quả cuối.
- Metrics phân biệt cancel requested và backend operation confirmed.
- Không khẳng định rollback chỉ từ việc Future bị cancel.

### Bài tập E — Nhiều request trên một Channel

Gửi 8 request IDs khác nhau, hoàn thành theo thứ tự ngược, timeout một request, đóng Channel khi còn 3 request. Kiểm tra:
- Correlation theo ID đúng dù completion out-of-order.
- Một ID timeout không tự hủy toàn Channel nếu contract cho phép.
- Channel close hủy mọi pending còn lại.
- Không có write muộn từ task đã timeout/close.
- Pending map, worker reservations và buffers về 0 theo policy.

### Câu hỏi tự đánh giá

1. Vì sao client disconnect không nhất thiết làm worker tự dừng?
2. Khi Future.cancel(true) trả true, có thể khẳng định database transaction đã rollback không?
3. Khác nhau giữa CompletableFuture.cancel và FutureTask.cancel(true) là gì?
4. Vì sao phải route worker completion về EventLoop?
5. Sự khác nhau giữa channelInactive và handlerRemoved trong cleanup là gì?
6. Tại sao timeout timer phải cancel khi worker success?
7. Vì sao xóa pending trước gọi BusinessJob.cancel giúp tránh double response?
8. Tại sao một request ID có thể cần object identity hoặc generation?
9. Nếu worker trả kết quả sau TIMEOUT, nên ghi gì xuống Channel?
10. Khi client đóng kết nối giữa chừng, có nên cố gửi ERR CANCELLED qua Channel đó không?
11. Khi nào ngừng một business operation là không thể đảo ngược side effect?
12. Tại sao executor queue hữu hạn vẫn chưa đủ chống OOM toàn process?
13. Nếu Future bị cancel trước khi Runnable bắt đầu, khối finally trong Runnable có chạy không?
14. Khi giữ retainedSlice của ByteBuf qua worker, ai được release nếu task chưa từng chạy?
15. Sự khác nhau giữa read idle timeout và per-request deadline là gì?
16. Vì sao HTTP 408 và 504 không nên bị gộp vào một loại lỗi?
17. Làm sao phát hiện connection half-open khi Channel chưa báo inactive?
18. Khi HTTP/2 stream bị hủy, có nên cancel toàn TCP Channel không?
19. UDP server cần quản lý timeout per peer ra sao nếu không có TCP disconnect?
20. Thế nào là một bài test cancellation thật sự deterministic?
21. Cần đo metric gì để phân biệt logical cancel và physical worker termination?
22. Vì sao không nên dùng CallerRunsPolicy trong EventLoop?
23. Khi work được submit qua RPC async, cancel handle phải giữ những thông tin nào?
24. Khi system shutdown, thứ tự stop accept, drain, cancel, close và worker shutdown ảnh hưởng gì?
25. Khi nào cần từ chối request trước khi submit thay vì chỉ dựa vào timeout?

### Đáp án định hướng

- **1–4:** Cancel là yêu cầu hợp tác; completion cần trở lại EventLoop để bảo vệ shared request state.
- **5–10:** Lifecycle, timer và exactly-one-terminal ownership quyết định không có response muộn.
- **11–14:** Side effect và ByteBuf retained không tự được hoàn tác/giải phóng khi Future bị cancel.
- **15–19:** Deadline nghiệp vụ và lifecycle transport/stream/peer là những ranh giới khác nhau.
- **20–25:** Kiểm thử nên chủ động điều khiển clock/completion; cần bounded admission, cleanup và physical resource metrics.

## 31. Tài liệu tham khảo và kết luận

- [Netty 4.1 — ChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/ChannelInboundHandler.html): channelInactive, exceptionCaught, lifecycle và inbound events.
- [Netty 4.1 — ChannelHandler](https://netty.io/4.1/api/io/netty/channel/ChannelHandler.html): handlerAdded/handlerRemoved và trách nhiệm cleanup.
- [Netty 4.1 — ChannelFuture](https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html): bất đồng bộ I/O completion; không block EventLoop.
- [Netty 4.1 — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html): advanceTimeBy, runScheduledPendingTasks và test pipeline.
- [Netty 4.1 — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html): idle events khác per-request deadline.
- [Netty 4.1 — ReadTimeoutHandler](https://netty.io/4.1/api/io/netty/handler/timeout/ReadTimeoutHandler.html): read inactivity timeout và Channel close policy.
- [Netty 4.1 — LineBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LineBasedFrameDecoder.html): TCP line framing và limit.
- [Netty 4.1 — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html): inbound autoRelease semantics.
- [Netty — Reference-counted objects](https://netty.io/wiki/reference-counted-objects.html): retain/release và ownership qua async boundary.
- [Java 17 — Future](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/Future.html): cancel và mayInterruptIfRunning.
- [Java 17 — CompletableFuture](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/CompletableFuture.html): completion, callback và cancellation semantics.
- [Java 17 — ThreadPoolExecutor](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ThreadPoolExecutor.html): bounded queue, rejection và shutdown.
- [Java 17 — ScheduledExecutorService](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ScheduledExecutorService.html): deadline scheduling/cancel semantics.

**Giới hạn minh họa:** Các đoạn code dùng API Netty 4.1.x, Java 8+ và JUnit Jupiter. ManualService cố ý không thực hiện cancellation thật để test kết quả đến muộn. Server ví dụ không bao gồm authentication/authorization, idempotency storage, TLS, production logging, full graceful shutdown coordinator hoặc global admission budget. Chưa chạy Gradle/test thực tế trong bước viết Markdown này; cần xác minh và áp dụng vòng Content QA riêng theo quy trình module.

**Ghi nhớ:** **Timeout hoặc Channel close phải làm request mất quyền phát response và phải yêu cầu hủy công việc đang chạy**, nhưng hủy không đồng nghĩa worker/backend dừng tức thì hay side effect đã rollback. Với Netty, hãy giữ trạng thái request **trên EventLoop**, dùng **deadline timer + cancellable work handle + bounded executor**, loại request khỏi pending trước khi hủy, và kiểm tra đúng **object identity** trước mỗi final response. Cleanup timer, worker, pending state và ByteBuf ở **completion, timeout, channelInactive, handlerRemoved và shutdown**; kiểm thử cả late completion, queued task chưa chạy, reuse requestId và resource limit để hệ thống giữ được tính đúng đắn khi mạng hoặc backend lỗi.
