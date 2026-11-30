# Ngừng nhận công việc và chờ tác vụ đang xử lý

Khi một tiến trình Netty cần dừng để triển khai phiên bản mới, thay cấu hình hoặc tắt máy, việc đóng socket ngay lập tức có thể làm mất yêu cầu đang chạy. Một request có thể đã rời khỏi EventLoop để xử lý trên business executor, đang chờ một dịch vụ bên ngoài hoặc đã tạo xong response nhưng chưa ghi xong xuống socket. Vì vậy, vòng đời dừng cần có một giai đoạn **drain**: ngừng nhận công việc mới, cho các công việc đã được chấp nhận hoàn tất trong một khoảng thời gian giới hạn, rồi mới đóng các tài nguyên mạng và executor.

Trong bài này, bạn sẽ xây dựng quy trình graceful shutdown cho ứng dụng Netty, theo dõi chính xác số tác vụ đang xử lý, phối hợp giữa listener, các kết nối con, EventLoop và business executor, đồng thời xử lý trường hợp hết thời hạn drain.

Sau bài học, bạn có thể:

- Phân biệt việc ngừng nhận kết nối, ngừng nhận request và hoàn tất request đang chạy.
- Thiết kế trạng thái vòng đời đơn điệu, có thể gọi lặp an toàn.
- Theo dõi request đang xử lý xuyên suốt cả công việc bất đồng bộ và thao tác ghi response.
- Đóng listener, drain kết nối hiện tại và dừng EventLoop theo đúng thứ tự.
- Đặt deadline, hủy công việc còn lại và quan sát kết quả shutdown.

## 1. Vì sao cần drain trước khi dừng

Một server Netty thường có nhiều lớp công việc đồng thời:

1. **Listening channel** nhận kết nối TCP mới.
2. **Child channel** đại diện cho từng kết nối đã được chấp nhận.
3. **Request hoặc message** được giải mã từ một child channel.
4. **Business task** có thể được đưa sang executor riêng để tránh chặn EventLoop.
5. **Outbound write** đưa response qua pipeline và ghi dữ liệu xuống socket.

Đóng listening channel chỉ ngăn server nhận thêm kết nối mới. Những child channel đã được tạo vẫn có thể tồn tại. Đóng một child channel cũng không bảo đảm business task đã được đưa sang executor dừng ngay; task đó có thể tiếp tục chạy và cố ghi kết quả về một channel đã đóng.

Ngược lại, đếm số channel đang mở cũng không cho biết có bao nhiêu request còn dang dở. Một kết nối keep-alive có thể đang rảnh, có thể có nhiều stream đồng thời hoặc có task đang chạy dù channel đã bị client ngắt.

Do đó, cần quản lý ít nhất ba khái niệm riêng:

| Khái niệm | Ý nghĩa | Dùng để quyết định |
|---|---|---|
| Kết nối đang mở | Số channel còn hoạt động | Khi nào có thể đóng nhóm channel |
| Request đang xử lý | Công việc ứng dụng đã nhận nhưng chưa kết thúc | Khi nào drain hoàn tất |
| Công việc đang chờ trong queue | Công việc đã được chấp nhận nhưng chưa chạy | Có thể chờ, từ chối hoặc hủy khi hết hạn |

Một request chỉ nên được xem là hoàn tất khi đường xử lý của nó đã đi đến điểm kết thúc mà ứng dụng cam kết. Với server request/response, điểm này thường là khi business operation đã hoàn thành và write future của response đã kết thúc. Nếu chỉ giảm bộ đếm ngay sau khi business method trả về, shutdown có thể đóng channel trước khi response được ghi.

## 2. Mô hình trạng thái vòng đời

Hãy biểu diễn vòng đời server bằng các trạng thái rõ ràng:

```mermaid
stateDiagram-v2
    [*] --> STARTING
    STARTING --> READY
    READY --> DRAINING: readiness xuống và ngừng nhận việc
    DRAINING --> STOPPING: không còn request hoặc hết deadline
    STOPPING --> TERMINATED
    READY --> STOPPING: lỗi nghiêm trọng
    DRAINING --> STOPPING: lỗi nghiêm trọng
```

- `STARTING`: khởi tạo EventLoopGroup, pipeline, listener và dependency.
- `READY`: nhận kết nối và request mới.
- `DRAINING`: từ chối công việc mới, giữ các công việc đã nhận để chúng có cơ hội hoàn tất.
- `STOPPING`: đóng các channel còn lại, dừng executor và EventLoopGroup.
- `TERMINATED`: các tài nguyên đã kết thúc.

Chuyển trạng thái chỉ đi theo một chiều. Khi đã vào `DRAINING`, không tự chuyển lại `READY`; nếu cần phục vụ trở lại, hãy tạo một vòng đời mới hoặc khởi động lại instance. Lệnh shutdown nên idempotent: gọi nhiều lần vẫn dùng chung một tiến trình dừng và không đóng tài nguyên hai lần theo những đường chạy cạnh tranh.

Trạng thái này nên được quản lý bởi một thành phần lifecycle ở cấp server. Không nên để mỗi handler tự quyết định đóng toàn bộ EventLoopGroup của ứng dụng.

## 3. Trình tự graceful shutdown

Một trình tự thường dùng gồm các bước sau.

### Bước 1: Đánh dấu instance không còn sẵn sàng

Đổi readiness của instance sang false để load balancer hoặc service discovery ngừng gửi lưu lượng mới đến instance. Nếu hạ tầng cần thời gian truyền trạng thái, có thể chờ một khoảng ngắn có giới hạn trước khi đóng listener.

Readiness chỉ là tín hiệu điều phối. Nó không thay thế admission control trong ứng dụng: request vẫn có thể đến từ kết nối cũ, client nội bộ hoặc load balancer chưa cập nhật.

### Bước 2: Chặn request mới ở tầng ứng dụng

Đổi cổng nhận request sang trạng thái đóng. Handler kiểm tra cổng này trước khi đưa request vào queue hoặc gọi business service. Request đến sau thời điểm chuyển trạng thái phải nhận phản hồi từ chối phù hợp hoặc bị đóng theo giao thức.

Việc kiểm tra và tăng bộ đếm phải là một thao tác nguyên tử về mặt logic. Nếu kiểm tra `accepting` và tăng `inFlight` tách rời, shutdown có thể thấy bộ đếm bằng không rồi kết thúc trong khi một request mới vừa vượt qua bước kiểm tra.

### Bước 3: Đóng listening channel

Gọi `serverChannel.close()` để ngừng nhận TCP connection mới. `serverChannel` là channel được bind bởi `ServerBootstrap`; thao tác này không tự đóng các child channel đã được chấp nhận.

Đăng ký child channel vào một `ChannelGroup` ngay khi chúng được tạo, chẳng hạn trong `ChannelInitializer`. Nhờ đó lifecycle manager có thể đóng các kết nối còn lại sau giai đoạn drain. Chỉ đóng listener sau khi admission gate đã chuyển sang trạng thái từ chối để các kết nối đến trong khoảng chuyển tiếp không đưa thêm việc vào hệ thống.

### Bước 4: Chờ request đã nhận hoàn tất

Đợi bộ đếm in-flight về không hoặc đến deadline. Bộ đếm phải bao gồm cả request đã được đưa vào business executor nhưng chưa bắt đầu chạy. Tăng bộ đếm trước khi submit task, và giảm đúng một lần khi request kết thúc, thất bại hoặc bị hủy.

Với request/response, nên giảm bộ đếm sau khi write future của response hoàn tất. Nếu client đóng kết nối trước đó, write future có thể thất bại; listener của future vẫn phải giải phóng lease để drain không bị treo.

### Bước 5: Đóng child channel và dừng executor

Khi drain hoàn tất, đóng các child channel còn mở. Sau đó dừng business executor, chờ nó kết thúc trong thời gian giới hạn, rồi gọi `shutdownGracefully` cho worker và boss EventLoopGroup.

Nếu drain hết hạn, hủy các công việc còn lại theo chính sách của ứng dụng, đóng child channel và tiếp tục shutdown có kiểm soát. Không giữ tiến trình vô thời hạn chỉ vì một dependency bên ngoài không trả kết quả.

## 4. Theo dõi request đang xử lý bằng lease

Một bộ đếm đơn giản có thể bị giảm hai lần nếu cả callback thành công và nhánh lỗi cùng chạy. Có thể dùng một lease có thao tác `close()` idempotent: request lấy lease khi được nhận và giải phóng lease ở mọi đường kết thúc.

Ví dụ dưới đây dùng `CompletableFuture` để báo hiệu khi không còn request nào. Phần đồng bộ hóa chỉ bảo vệ trạng thái và bộ đếm; việc hoàn tất future diễn ra bên ngoài lock để callback không chạy trong vùng khóa.

```java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.atomic.AtomicBoolean;

public final class RequestDrain {
    private final Object lock = new Object();
    private boolean accepting = true;
    private long inFlight;
    private final CompletableFuture<Void> drained = new CompletableFuture<>();

    public Lease tryAcquire() {
        synchronized (lock) {
            if (!accepting) {
                return null;
            }
            inFlight++;
            return new Lease(this);
        }
    }

    public CompletionStage<Void> stopAccepting() {
        boolean complete;
        synchronized (lock) {
            accepting = false;
            complete = inFlight == 0;
        }
        if (complete) {
            drained.complete(null);
        }
        return drained;
    }

    public long inFlight() {
        synchronized (lock) {
            return inFlight;
        }
    }

    private void release() {
        boolean complete;
        synchronized (lock) {
            if (inFlight == 0) {
                throw new IllegalStateException("No request lease to release");
            }
            inFlight--;
            complete = !accepting && inFlight == 0;
        }
        if (complete) {
            drained.complete(null);
        }
    }

    public static final class Lease implements AutoCloseable {
        private final RequestDrain owner;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(RequestDrain owner) {
            this.owner = owner;
        }

        @Override
        public void close() {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
```

`tryAcquire()` vừa kiểm tra `accepting` vừa tăng `inFlight` trong cùng một vùng đồng bộ. `stopAccepting()` đóng cổng nhận việc và hoàn tất future ngay nếu không có request nào. Nếu vẫn còn request, lần `Lease.close()` cuối cùng sẽ hoàn tất future.

Lease cũng bảo vệ trường hợp nhiều nhánh cùng cố giải phóng một request. Dù callback ghi response, callback timeout hoặc nhánh xử lý lỗi cùng gọi `close()`, bộ đếm chỉ giảm một lần. Trong ứng dụng thực tế, vẫn cần ghi log khi có lỗi vòng đời để phát hiện những đường xử lý không kết thúc đúng cách.

## 5. Gắn lease với pipeline và business task

Handler cần lấy lease trước khi dispatch công việc. Nếu không lấy được lease, request đã đến sau khi server bắt đầu drain và phải bị từ chối.

Ví dụ sau minh họa một handler request/response. Các kiểu `Request`, `Response` và `service` đại diện cho mô hình của ứng dụng:

```java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.RejectedExecutionException;

void onRequest(ChannelHandlerContext ctx, Request request) {
    RequestDrain.Lease lease = drain.tryAcquire();
    if (lease == null) {
        ctx.writeAndFlush(serviceUnavailable());
        return;
    }

    final CompletionStage<Response> operation;
    try {
        operation = service.handle(request);
    } catch (RuntimeException error) {
        writeAndRelease(ctx, errorResponse(error), lease);
        return;
    }

    operation.whenComplete((response, error) -> {
        Runnable writeOnEventLoop = () -> {
            Response outgoing =
                    error == null ? response : errorResponse(error);
            writeAndRelease(ctx, outgoing, lease);
        };

        if (ctx.executor().inEventLoop()) {
            writeOnEventLoop.run();
        } else {
            try {
                ctx.executor().execute(writeOnEventLoop);
            } catch (RejectedExecutionException rejected) {
                lease.close();
                // Ghi log: EventLoop không còn nhận được callback ghi response.
            }
        }
    });
}

void writeAndRelease(
        ChannelHandlerContext ctx,
        Response response,
        RequestDrain.Lease lease) {
    try {
        ChannelFuture write = ctx.writeAndFlush(response);
        write.addListener(future -> lease.close());
    } catch (RuntimeException writeError) {
        lease.close();
        ctx.fireExceptionCaught(writeError);
    }
}
```

Trong ví dụ này, callback của business operation có thể chạy trên thread bất kỳ. Phần ghi response được đưa về EventLoop của channel để tuân thủ mô hình xử lý của Netty. Lease chỉ được giải phóng khi write future kết thúc, kể cả khi thao tác ghi thất bại.

Trong mã sản phẩm, hãy bảo đảm `service.handle()` luôn trả về một stage hợp lệ hoặc ném exception đồng bộ. Nếu việc submit business task vào executor bị từ chối, phải giải phóng lease và trả lỗi phù hợp. Nếu không thể đưa callback về EventLoop vì executor đã từ chối task, cần ghi nhận lỗi và giải phóng lease để drain không bị kẹt.

Nếu handler kế thừa `SimpleChannelInboundHandler`, message thường được tự động release sau khi `channelRead0` kết thúc. Không giữ `ByteBuf` đã được release để xử lý bất đồng bộ. Hãy chuyển dữ liệu cần thiết sang DTO bất biến hoặc chủ động `retain()` và `release()` đúng cặp. Bộ đếm drain quản lý vòng đời request, còn reference counting quản lý bộ nhớ; hai cơ chế này giải quyết hai vấn đề khác nhau.

### Tác vụ được xếp hàng cũng là in-flight

Giả sử handler nhận request rồi submit sang một executor:

```java
RequestDrain.Lease lease = drain.tryAcquire();
if (lease == null) {
    reject(ctx);
    return;
}

try {
    businessExecutor.execute(() -> processAndReply(ctx, request, lease));
} catch (RejectedExecutionException rejected) {
    lease.close();
    reject(ctx);
}
```

Lease được lấy trước `execute()`, vì vậy request đang nằm trong queue cũng được tính. Khi shutdown bắt đầu, cổng nhận việc đóng lại; những task đã được submit vẫn nằm trong số in-flight và được chờ cho đến khi chạy xong hoặc bị hủy.

Nếu chỉ tăng bộ đếm khi task bắt đầu chạy, queue có thể còn request nhưng drain lại báo hoàn tất. Khi đó executor hoặc EventLoop bị dừng trước khi task có cơ hội thực thi.

## 6. Phối hợp listener, child channel và EventLoopGroup

Lifecycle manager cần giữ tham chiếu đến các tài nguyên đã tạo:

- `serverChannel`: listening channel được bind.
- `childChannels`: `ChannelGroup` chứa các kết nối được server chấp nhận.
- `RequestDrain`: cổng admission và tín hiệu drain.
- `businessExecutor`: executor chạy nghiệp vụ nếu ứng dụng có offload.
- `workerGroup` và `bossGroup`: các EventLoopGroup của server.
- `shutdownCoordinator`: executor riêng để điều phối shutdown mà không chặn EventLoop.

Ví dụ dưới đây tập trung vào thứ tự gọi API. Các hàm readiness, cancellation và log được cung cấp bởi ứng dụng:

```java
void beginShutdown() {
    markReadinessDown();
    CompletionStage<Void> drained = requestDrain.stopAccepting();

    serverChannel.close().addListener(listenerClosed -> {
        if (!listenerClosed.isSuccess()) {
            logListenerCloseFailure(listenerClosed.cause());
        }

        drained.toCompletableFuture()
                .orTimeout(30, TimeUnit.SECONDS)
                .whenCompleteAsync((ignored, error) -> {
                    if (error != null) {
                        cancelOutstandingRequests();
                    }

                    childChannels.close().addListener(childrenClosed ->
                            shutdownCoordinator.execute(() -> {
                                if (error == null) {
                                    businessExecutor.shutdown();
                                } else {
                                    businessExecutor.shutdownNow();
                                }

                                try {
                                    if (!businessExecutor.awaitTermination(
                                            5, TimeUnit.SECONDS)) {
                                        businessExecutor.shutdownNow();
                                    }
                                } catch (InterruptedException interrupted) {
                                    businessExecutor.shutdownNow();
                                    Thread.currentThread().interrupt();
                                }

                                workerGroup.shutdownGracefully(
                                        0, 5, TimeUnit.SECONDS);
                                bossGroup.shutdownGracefully(
                                        0, 5, TimeUnit.SECONDS);
                            }));
                }, shutdownCoordinator);
    });
}
```

Đoạn mã dùng `CompletableFuture.orTimeout`, có từ Java 9. Với Java 8, có thể dùng `ScheduledExecutorService` để hoàn tất một future timeout hoặc dùng một cơ chế deadline tương đương. Hãy bảo đảm `shutdownCoordinator` là executor riêng, không phải `businessExecutor` đang được dừng.

Các điểm cần chú ý:

- Đóng listener sau khi admission gate đã đóng. Listener close không tự đóng child channel.
- Chờ drain trên executor điều phối. Callback của `ChannelFuture` thường chạy trên EventLoop; không gọi `awaitTermination()`, `sync()` hoặc `get()` có thể chặn lâu từ callback đó.
- Chỉ đóng child channel sau khi drain hoàn tất hoặc deadline đã hết. Khi hết hạn, client có thể không nhận được response; chính sách retry của client cần tính đến khả năng request đã được xử lý nhưng kết quả chưa đến nơi.
- Chờ child channel đóng trước khi shutdown worker EventLoopGroup, vì thao tác close channel vẫn cần EventLoop thực hiện.
- `shutdownGracefully(quietPeriod, timeout, unit)` trả về future. Nếu cần xác nhận tiến trình đã kết thúc, chờ `terminationFuture()` từ thread điều phối hoặc thread quản lý bên ngoài, không chờ ngay trên EventLoop.

Trong ứng dụng có nhiều server listener hoặc nhiều EventLoopGroup, lifecycle manager phải đóng tất cả listener, drain các nhóm request tương ứng và chỉ dừng những group không còn được tài nguyên nào khác sử dụng.

## 7. Xử lý deadline và công việc không thể hoàn tất

Drain không nên chờ vô hạn. Đặt một deadline tổng thể dựa trên thời gian xử lý bình thường, timeout của dependency và thời gian cần dành cho bước đóng tài nguyên.

Khi deadline hết:

1. Ghi nhận số request còn in-flight và tuổi của request lâu nhất.
2. Yêu cầu hủy các task có thể hủy thông qua `Future.cancel(true)`, token cancellation hoặc API của dependency.
3. Ngừng submit công việc mới và đóng child channel còn lại.
4. Dừng business executor; dùng `shutdownNow()` khi đã hết thời gian chờ.
5. Tiếp tục dừng EventLoopGroup và ghi nhận những bước không hoàn tất.

`cancel(true)` chỉ gửi tín hiệu interrupt. Business task phải hợp tác bằng cách kiểm tra interrupt hoặc cancellation token; lời gọi I/O đến dịch vụ ngoài cũng cần timeout riêng. Không có cơ chế nào bảo đảm cưỡng bức dừng an toàn một đoạn mã Java tùy ý đang chạy.

Hãy phân biệt timeout của một request với deadline shutdown. Một request có thể có timeout ngắn hơn để tự kết thúc trước khi toàn server đến hạn. Deadline shutdown là giới hạn cuối cho toàn bộ quá trình drain, không phải lý do để kéo dài vô hạn timeout của từng request.

Nếu một request đã tạo side effect nhưng response chưa đến client, client có thể gửi lại sau khi kết nối bị đóng. Với thao tác không thể lặp an toàn như tạo đơn hàng hoặc trừ tiền, cần idempotency key hoặc cơ chế deduplication ở tầng ứng dụng. Graceful shutdown giảm khả năng mất response nhưng không thể bảo đảm client luôn biết chắc kết quả của một request khi kết nối bị ngắt.

## 8. Drain theo từng giao thức

Admission control và tín hiệu kết thúc phụ thuộc vào giao thức ứng dụng:

| Giao thức | Cách ngừng nhận việc mới | Cách xử lý việc đang chạy |
|---|---|---|
| HTTP/1.1 | Đánh dấu server draining; trả response từ chối hoặc yêu cầu đóng kết nối cho request mới | Hoàn tất response hiện tại, gửi `Connection: close` khi phù hợp rồi đóng keep-alive |
| HTTP/2 | Gửi `GOAWAY` theo quy tắc của HTTP/2 để peer ngừng mở stream mới | Cho các stream được phép tiếp tục hoàn tất trong giới hạn deadline |
| WebSocket | Từ chối message nghiệp vụ mới hoặc gửi thông báo server đang dừng | Hoàn tất message đang xử lý, thực hiện close handshake nếu còn thời gian |
| TCP tùy biến | Dùng trạng thái admission ở tầng message hoặc frame | Có thể định nghĩa control frame báo dừng; TCP không có thông điệp drain ở tầng ứng dụng |
| UDP | Ngừng đưa datagram mới vào business queue | Theo dõi các datagram đã được chấp nhận và xử lý queue theo deadline |

Không nên áp dụng cùng một cách đóng kết nối cho mọi giao thức. Chẳng hạn, đóng HTTP/2 connection ngay lập tức có thể cắt nhiều stream đang hoạt động; với HTTP/2, `GOAWAY` cung cấp tín hiệu drain phù hợp hơn. Với TCP tùy biến, nếu protocol không có control frame thì server phải dựa vào admission gate và chính sách đóng socket.

## 9. Quan sát tiến trình drain

Các metric và log sau giúp xác định server đang dừng ở bước nào:

| Tín hiệu | Cách diễn giải |
|---|---|
| Lifecycle state | Instance đang `READY`, `DRAINING` hay `STOPPING` |
| In-flight requests | Số request đã nhận nhưng chưa kết thúc |
| Active child channels | Số kết nối còn mở sau khi listener đóng |
| Business queue depth | Công việc đã nhận nhưng chưa được xử lý |
| Rejected during drain | Số request bị từ chối sau khi admission đóng |
| Drain duration | Thời gian từ lúc bắt đầu drain đến khi hoàn tất |
| Drain timeout count | Số lần phải chuyển sang forced shutdown |
| Cancelled task count | Số task đã nhận tín hiệu hủy |
| Failed outbound writes | Response không ghi được trước khi channel đóng |

Gắn correlation ID hoặc request ID vào log để nối được thời điểm nhận request, submit business task, hoàn tất xử lý và kết thúc write future. Tránh log payload nhạy cảm. Khi drain kéo dài, các tín hiệu như in-flight count không giảm, queue depth tăng hoặc một nhóm dependency timeout sẽ giúp khoanh vùng nguyên nhân.

Không dùng riêng số active channel làm tiêu chí drain hoàn tất. Một channel còn mở có thể không có việc; một channel đã đóng vẫn có thể để lại business task đang chạy.

## 10. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách sửa |
|---|---|---|
| Đóng tất cả child channel ngay khi nhận tín hiệu dừng | Request đang chạy mất kết nối và response | Đóng admission, chờ drain rồi mới đóng child channel |
| Chỉ đóng listening channel | Kết nối cũ vẫn gửi request mới | Kiểm tra admission ở tầng request hoặc stream |
| Đếm request khi business task bắt đầu chạy | Bỏ sót task còn nằm trong queue | Tăng bộ đếm trước khi submit task |
| Giảm bộ đếm khi business method vừa trả về | Response có thể chưa ghi xong | Giải phóng lease khi write future kết thúc |
| Giải phóng lease ở nhiều nhánh mà không idempotent | Bộ đếm sai hoặc bị âm | Dùng lease có `close()` chỉ giảm một lần |
| Chặn EventLoop bằng `await()` hoặc `sync()` | EventLoop không xử lý được write, close và callback | Điều phối shutdown trên thread riêng |
| Không đặt deadline | Một task treo giữ tiến trình sống vô hạn | Có deadline tổng thể và chính sách hủy |
| Dừng EventLoopGroup trước khi đóng channel | Các thao tác close/write còn lại không được xử lý đúng | Đóng listener và child channel trước, rồi dừng group |
| Giữ `ByteBuf` đã auto-release trong task bất đồng bộ | Lỗi reference count hoặc đọc bộ nhớ không hợp lệ | Copy dữ liệu hoặc quản lý `retain()`/`release()` đúng cách |

## 11. Kiểm chứng quy trình

Có thể kiểm chứng drain bằng một server thử nghiệm và một business operation có thể chủ động giữ lại bằng latch hoặc future.

1. Mở một kết nối client và gửi request A. Giữ business operation của A chưa hoàn tất.
2. Gửi tín hiệu shutdown. Xác nhận readiness xuống, listener đóng và admission gate từ chối request B.
3. Xác nhận request A vẫn được xử lý và response được ghi trước khi child channel bị đóng.
4. Giải phóng operation A. Xác nhận in-flight giảm về không, child channel đóng và EventLoopGroup đi đến termination.
5. Chạy lại thử nghiệm nhưng giữ A lâu hơn deadline. Xác nhận timeout được ghi nhận, cancellation được yêu cầu, channel được đóng và tiến trình tiếp tục shutdown.
6. Gọi shutdown hai lần gần như đồng thời. Xác nhận chỉ có một tiến trình drain và không có lease bị giải phóng hai lần.
7. Làm business executor từ chối submit task. Xác nhận lease được giải phóng và request nhận được lỗi phù hợp.

Các kiểm chứng này tập trung vào thứ tự và tính đầy đủ của vòng đời. Với handler bất đồng bộ, cần kiểm tra cả nhánh thành công, exception đồng bộ, exception từ stage, write failure, executor rejection và channel close trong lúc request đang chạy.

## 12. Quy trình áp dụng

Khi đưa graceful shutdown vào một server Netty, hãy thực hiện theo thứ tự:

1. Xác định chính xác đơn vị công việc cần drain: request, stream, message hay operation.
2. Tạo lifecycle state và admission gate dùng chung cho các handler liên quan.
3. Đăng ký child channel vào `ChannelGroup` ngay khi channel được tạo.
4. Cấp lease trước khi xử lý hoặc xếp request vào queue; giải phóng lease đúng một lần ở mọi đường kết thúc.
5. Đưa readiness xuống, đóng admission gate và đóng listening channel.
6. Chờ drain đến khi bộ đếm về không hoặc deadline hết.
7. Nếu hết hạn, hủy công việc còn lại theo khả năng, rồi đóng child channel.
8. Dừng business executor và EventLoopGroup theo thứ tự phụ thuộc tài nguyên.
9. Ghi nhận thời gian drain, số task còn lại, cancellation và lỗi đóng tài nguyên.

Một quy trình dừng tốt bảo đảm mọi request đã được nhận đều có trạng thái kết thúc có thể quan sát: hoàn tất, thất bại hoặc bị hủy do deadline. Điều này giúp triển khai và vận hành server Netty ổn định hơn, đồng thời làm rõ giới hạn của những request có thể bị gián đoạn khi tiến trình buộc phải dừng.
