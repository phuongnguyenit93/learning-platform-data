# Kết hợp nhiều thao tác bất đồng bộ và xử lý lỗi

## 1. Một request có thể cần nhiều kết quả bất đồng bộ

Trong Netty, một thao tác như `connect()`, `writeAndFlush()` hoặc TLS handshake thường chưa phải toàn bộ công việc của một request. Một gateway có thể cần xác thực, truy vấn dữ liệu từ hai dịch vụ, tổng hợp kết quả, ghi phản hồi, rồi xử lý khả năng một giai đoạn bị lỗi hoặc bị timeout.

~~~text
Client -> Netty ChannelPipeline -> Handler
                                    |
                                    +-- User Service (async) ------+
                                    |                              |
                                    +-- Permission Service (async) +--> combine
                                                                       |
                                                       +---------------+------------+
                                                       |                            |
                                                   Success                        Failure
                                                       |                            |
                                                 Encode + write               Error policy
                                                       |                            |
                                                ChannelFuture                  Respond / close
~~~

**Kết hợp bất đồng bộ** là mô tả quan hệ hoàn tất giữa các thao tác *mà không giữ thread để chờ*. Nếu một thao tác phụ thuộc kết quả của thao tác trước, dùng **chuỗi tuần tự**. Nếu nhiều thao tác độc lập, có thể chạy chúng đồng thời rồi **gom kết quả (fan-in)**.

Bài học này thuộc chương **Future và Promise** của **RUNTIME_NETWORK_ENGINE_NETTY**. Nó nối kết việc thiết kế client/server TCP/UDP, `EventLoop`, `Channel`, pipeline/codec, TLS, quản lý `ByteBuf`, backpressure và kiểm thử `EmbeddedChannel`. Một thiết kế bất đồng bộ đúng phải trả lời đủ bốn câu hỏi:

1. Thao tác nào cần hoàn tất trước khi bắt đầu thao tác tiếp theo?
2. Khi nào toàn bộ công việc được coi là thành công?
3. Lỗi, hủy và timeout được truyền, ghi nhận, dọn tài nguyên thế nào?
4. Callback được thực thi ở đâu để không làm nghẽn I/O EventLoop?

## 2. Phân biệt Future, Promise và ChannelFuture

Netty 4.x có các abstraction:

| Kiểu | Chức năng | Ví dụ |
| --- | --- | --- |
| `io.netty.util.concurrent.Future<V>` | Quan sát kết quả chưa hoàn tất, lỗi và cancellation | Một tác vụ chạy trên EventExecutor |
| `io.netty.util.concurrent.Promise<V>` | Một Future có API để **đặt kết quả** | Tổng hợp hai lời gọi dịch vụ |
| `ChannelFuture` | Future cho thao tác của Channel; kết quả thành công thường là `Void` | `connect()`, `bind()`, `writeAndFlush()`, `close()` |
| `ChannelPromise` | Future của Channel đồng thời cho phép báo success/failure | Future tổng hợp cho một chuỗi ghi |
| `CompletableFuture<V>` của Java | Ghép kết quả các thao tác Java hoặc dịch vụ bất đồng bộ | `allOf()`, `thenCompose()`, `whenComplete()` |
| `PromiseCombiner` của Netty | Tổng hợp nhiều Netty Future vào một Promise | Hai thao tác ghi đều phải thành công |

**Future là quyền quan sát, Promise là quyền hoàn tất.** Netty trả Future cho caller nhưng sở hữu thời điểm thao tác mạng thật sự hoàn tất. Ứng dụng không được tự báo success cho `ChannelFuture` mà Netty đang kiểm soát.

~~~java
// Caller quan sát kết quả.
ChannelFuture connected = bootstrap.connect("127.0.0.1", 9000);

// Khi tự xây một operation tổng hợp, ứng dụng sở hữu Promise.
ChannelPromise total = channel.newPromise();

// Ví dụ Promise có kết quả String, gắn với EventExecutor:
Promise<String> task = eventLoop.newPromise();
~~~

`ChannelPromise` phù hợp biểu diễn một chuỗi hoạt động trên channel; `Promise<V>` tổng quát phù hợp khi kết quả có giá trị nghiệp vụ kiểu V. Không buộc mọi operation nghiệp vụ phải dùng `ChannelPromise` nếu nó không thật sự đại diện cho thao tác channel.

## 3. Trạng thái kết thúc và listener

Một Future có bốn trạng thái logic:

~~~text
                   PENDING
                 /    |    \
                v     v     v
             SUCCESS FAILURE CANCELLED
                 \     |     /
                  TERMINAL
           (không thể hoàn tất lần hai)
~~~

| API | Cách sử dụng |
| --- | --- |
| `isDone()` | Đã hoàn tất theo một trong ba kết quả cuối |
| `isSuccess()` | Đã hoàn tất thành công |
| `isCancelled()` | Đã bị hủy |
| `cause()` | Nguyên nhân thất bại nếu có |
| `addListener(...)` | Được thông báo khi Future hoàn tất |
| `promise.setSuccess(value)` | Hoàn tất success; nếu đã hoàn tất có thể ném lỗi |
| `promise.trySuccess(value)` | Thử success; trả `false` nếu đã có kết quả |
| `promise.setFailure(cause)` | Hoàn tất failure; nếu đã hoàn tất có thể ném lỗi |
| `promise.tryFailure(cause)` | Thử failure; dùng khi các nhánh có thể về cùng lúc |

Không xem `cause() == null` là bằng chứng success nếu Future vẫn pending hoặc đã bị hủy. Hãy kiểm tra trạng thái phù hợp.

Ví dụ theo dõi một thao tác ghi:

~~~java
ChannelFuture write = channel.writeAndFlush("PONG\n");

write.addListener((ChannelFutureListener) done -> {
    if (done.isSuccess()) {
        recordWriteSuccess();
    } else if (done.isCancelled()) {
        recordWriteCancellation();
    } else {
        recordWriteFailure(done.cause());
    }
});
~~~

Các hàm `record...()` thuộc ứng dụng và phải ngắn, không blocking. Netty sẽ thông báo listener kể cả khi Future đã hoàn tất trước lúc gắn listener.

**Future của write thành công không đồng nghĩa ứng dụng phía peer đã đọc, lưu hay xử lý dữ liệu.** Muốn xác nhận nghiệp vụ, giao thức phải có response/acknowledgement riêng.

## 4. Vì sao không được chờ Future trên EventLoop?

Callback Netty thường chạy trên EventLoop hoặc executor được gán cho handler/channel. Nếu gọi `sync()`, `await()` hoặc `get()` để chờ một Future chưa xong trong handler, chính thread điều phối I/O có thể bị giữ lại.

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String msg) throws Exception {

    ChannelFuture f = ctx.writeAndFlush("ACK\n");
    f.sync();   // SAI: có nguy cơ chặn EventLoop/deadlock.
    nextStep();
}
~~~

Thay bằng:

~~~java
ctx.writeAndFlush("ACK\n")
    .addListener((ChannelFutureListener) result -> {
        if (result.isSuccess()) {
            smallNonBlockingNextStep();
        } else {
            handleError(result.cause());
        }
    });
~~~

Nếu callback gọi JDBC đồng bộ, RPC blocking, `Thread.sleep()`, `Future.get()` hay thực hiện CPU-heavy work, hệ thống vẫn có thể nghẽn dù “đã dùng listener”.

Một số thao tác `sync()`/`await()` không phù hợp có thể khiến Netty phát `BlockingOperationException`; đừng dựa vào ngoại lệ như biện pháp bảo vệ duy nhất. Sử dụng API composition hoặc executor riêng cho blocking work.

**Ngoại lệ thực tế:** thread `main` có thể gọi `bootstrap.bind(port).sync()` để xác nhận khởi động, rồi `serverChannel.closeFuture().sync()` để chờ lúc ứng dụng ngừng. Đây là thread quản lý vòng đời, không phải I/O EventLoop.

## 5. Chuỗi phụ thuộc: viết B khi A đã thành công

Giả sử server cần gửi `WELCOME\n` rồi chỉ gửi `READY\n` **sau khi thao tác ghi WELCOME được Netty báo thành công**:

~~~text
write WELCOME
      |
      +-- failed/cancelled --> combined failed/cancelled
      |
      +-- success ---------> write READY
                                   |
                             +-----+-------+
                             |             |
                           success       failure
                             |             |
                         combined OK   combined error
~~~

Đây là **sequencing**, khác với việc phát hai lệnh ghi liền nhau mà không xét kết quả của lệnh đầu.

### Code hoàn chỉnh: hai write tuần tự

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelPromise;

public final class SequentialWrites {

    public static ChannelFuture welcomeThenReady(Channel channel) {
        ChannelPromise combined = channel.newPromise();

        ChannelFuture first = channel.writeAndFlush("WELCOME\n");
        first.addListener((ChannelFutureListener) firstDone -> {
            if (!firstDone.isSuccess()) {
                if (firstDone.isCancelled()) {
                    combined.cancel(false);
                } else {
                    combined.tryFailure(firstDone.cause());
                }
                return;
            }

            // Nếu caller đã hủy composite, không bắt đầu bước tiếp.
            if (combined.isDone()) {
                return;
            }

            ChannelFuture second = channel.writeAndFlush("READY\n");
            second.addListener((ChannelFutureListener) secondDone -> {
                if (secondDone.isSuccess()) {
                    combined.trySuccess();
                } else if (secondDone.isCancelled()) {
                    combined.cancel(false);
                } else {
                    combined.tryFailure(secondDone.cause());
                }
            });
        });
        return combined;
    }
}
~~~

Hàm này sử dụng outbound `String`, nên pipeline của channel phải chứa `StringEncoder` phù hợp. Gọi `channel.writeAndFlush(...)` khởi phát outbound từ TAIL; message sẽ đi qua các outbound encoder nằm về phía HEAD.

Các tính chất cần đọc đúng:

- Nếu write đầu thất bại, **write thứ hai không được khởi phát**.
- Nếu write thứ hai thất bại, composite thất bại, nhưng **byte của write đầu có thể đã được gửi**.
- Nếu caller hủy composite trong lúc write đầu đang chạy, việc hủy không rút lại các byte đã gửi; ví dụ kiểm tra `isDone()` trước khi bắt đầu stage kế tiếp.
- Không có giao dịch nguyên tử giữa hai write, và cũng không có bằng chứng client đã xử lý cả hai chỉ từ hai Netty Future.

Nếu giao thức yêu cầu đóng connection khi composite thất bại:

~~~java
SequentialWrites.welcomeThenReady(channel)
    .addListener((ChannelFutureListener) done -> {
        if (!done.isSuccess()) {
            recordOperationFailure(done);
            done.channel().close();
        }
    });
~~~

`recordOperationFailure(...)` là hook ứng dụng. Đóng khi lỗi là **chính sách** của protocol; không phải mọi lỗi nghiệp vụ đều buộc phải đóng channel.

## 6. Fan-out/fan-in: tổng hợp nhiều Netty Future

Với các thao tác **không phụ thuộc nhau**, ứng dụng có thể khởi phát cả hai rồi gom kết quả:

~~~text
           +--> Future A --+
START -----+               +--> Aggregate Future
           +--> Future B --+
~~~

Một Future tổng hợp thường biểu diễn “**tất cả thành công**” hoặc “**bất kỳ nhánh nào thất bại**”, nhưng phải định nghĩa rõ điều kiện hoàn tất và ảnh hưởng tới các nhánh đang chạy.

### PromiseCombiner cho hai thao tác ghi

~~~java
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelPromise;
import io.netty.util.concurrent.PromiseCombiner;

public final class CombinedWrites {

    public static ChannelFuture writeBoth(ChannelHandlerContext ctx) {
        // Gọi từ handler bình thường trên đúng EventLoop của channel.
        ChannelPromise result = ctx.newPromise();
        PromiseCombiner combiner =
            new PromiseCombiner(ctx.executor());

        ChannelFuture partOne = ctx.write("PART-1\n");
        ChannelFuture partTwo = ctx.write("PART-2\n");

        combiner.add(partOne);
        combiner.add(partTwo);
        combiner.finish(result);
        ctx.flush();
        return result;
    }
}
~~~

Điều kiện: pipeline có `StringEncoder` về phía HEAD so với context gọi. `PromiseCombiner` gom các future đã được thêm; thao tác cấu hình combiner nên thực hiện trong ngữ cảnh executor phù hợp, không gọi `add()`/`finish()` đồng thời từ nhiều thread. Không thêm Future mới sau `finish()`.

**Hai write trên cùng channel là hai thao tác được tổng hợp kết quả, không có nghĩa chúng chạy song song trên dây TCP.** Netty bảo toàn thứ tự byte đã gửi qua kết nối; composite báo success sau khi cả hai write hoàn tất thành công. Nếu một write thất bại, composite cũng thất bại sau khi tập future thành phần đã được xử lý theo cơ chế của combiner.

Nếu cần phát message cho **nhiều channel**, `ChannelGroup` và `ChannelGroupFuture` có thể là abstraction phù hợp hơn; các channel khác nhau có thể gắn với những EventLoop khác nhau.

### PromiseCombiner không cung cấp rollback

Một nhánh gửi xong rồi nhánh kia lỗi thì dữ liệu đã ra ngoài không tự biến mất. Với tác vụ tạo side effect như trừ tiền hoặc cập nhật dữ liệu, cần cơ chế transaction/compensation hoặc idempotency ở tầng nghiệp vụ. Không dùng một aggregate success/failure để ngụ ý tính nguyên tử của cả hệ thống.

## 7. Ghép hai dịch vụ bất đồng bộ với CompletableFuture

Tại tầng nghiệp vụ, một gateway có thể gọi hai API độc lập và chỉ trả response khi cả hai thành công. `CompletableFuture.allOf(...)` của Java phù hợp trong trường hợp này.

Đoạn sau là **khung mã bên trong handler**, với hai dịch vụ thực sự bất đồng bộ và kiểu DTO của ứng dụng:

~~~java
@Override
protected void channelRead0(
        ChannelHandlerContext ctx, String request) {

    CompletableFuture<UserInfo> userFuture =
        userService.findAsync(request);

    CompletableFuture<Permissions> permissionFuture =
        permissionService.lookupAsync(request);

    CompletableFuture<Void> joined =
        CompletableFuture.allOf(userFuture, permissionFuture);

    joined.whenComplete((ignored, failure) -> {
        try {
            // Backend callback có thể chạy trên thread của backend.
            // Đưa phần cập nhật kết nối/ghi ngắn về Netty EventLoop.
            ctx.channel().eventLoop().execute(() -> {
                if (!ctx.channel().isActive()) {
                    return;
                }

                if (failure != null) {
                    ctx.writeAndFlush("ERROR\n");
                    return;
                }

                // Chỉ đọc kết quả sau nhánh allOf thành công.
                // getNow không chờ một future chưa xong.
                UserInfo user = userFuture.getNow(null);
                Permissions permissions = permissionFuture.getNow(null);

                String response =
                    formatResponse(user, permissions) + "\n";
                ctx.writeAndFlush(response);
            });
        } catch (RejectedExecutionException shutdown) {
            recordRejectedCallback(shutdown);
        }
    });
}
~~~

Các tên `UserInfo`, `Permissions`, `userService`, `permissionService`, `formatResponse()` và `recordRejectedCallback()` do ứng dụng định nghĩa. Đoạn này cần import Java tương ứng; pipeline phải mã hóa outbound String.

Điểm quan trọng:

- Hai dịch vụ phải thực sự async/non-blocking từ góc nhìn thread gọi. Một phương thức trả `CompletableFuture` nhưng tự block trước khi trả future **vẫn có thể chặn EventLoop**.
- `allOf()` đợi mọi future hoàn tất; nếu có nhánh exceptional, joined cũng exceptional. Nó không tự rollback hay hủy các nhánh còn lại.
- `whenComplete()` có thể chạy trên thread hoàn tất future, không nhất thiết là Netty EventLoop.
- Nếu hai backend hoàn thành ngược thứ tự request, ứng dụng cần correlation ID hoặc bộ điều phối thứ tự response theo protocol.
- Future của write phản hồi vẫn phải được theo dõi nếu ứng dụng cần xử lý lỗi ghi.

### Khi cần kết hợp theo phụ thuộc

Nếu Permission Service **cần user ID từ User Service**, không thể gọi độc lập theo request rồi hy vọng đúng. Dùng composition tuần tự:

~~~java
CompletableFuture<Result> operation =
    userService.findAsync(request)
        .thenCompose(user ->
            permissionService.lookupByUserAsync(user.id())
                .thenApply(permissions ->
                    buildResult(user, permissions)));
~~~

`thenCompose()` làm phẳng future phụ thuộc, khác với việc `join()` để chờ. Nếu bước transform `buildResult()` tốn CPU, chỉ định executor phù hợp (ví dụ biến thể `thenApplyAsync(..., cpuPool)`), không mặc định cho nó chạy trên event loop.

## 8. Truyền lỗi mà không mất nguyên nhân

Một chuỗi operation có thể lỗi ở nhiều tầng:

| Bước | Ví dụ lỗi | Phản ứng thường gặp |
| --- | --- | --- |
| Connect/bind | Connection refused, cổng bận | Báo lỗi mạng/khởi động, retry có điều kiện |
| TLS handshake | Chứng chỉ không hợp lệ, handshake timeout | Từ chối/đóng kênh, không fallback sang plaintext tùy tiện |
| Framing/codec | Frame quá dài, schema sai | Trả lỗi protocol hoặc đóng theo chính sách |
| Authentication | Token sai/hết hạn | Trả lỗi xác thực, không cho qua bước nghiệp vụ |
| DB/RPC async | Timeout, server lỗi, circuit breaker mở | Propagate failure, retry có giới hạn nếu idempotent |
| Worker executor | Queue đầy, task bị từ chối | Admission control, trả BUSY hoặc ngắt theo policy |
| Write | Channel inactive, outbound error | Ghi metric, đóng/dọn connection khi phù hợp |
| Client disconnect | Response không còn nơi gửi | Hủy công việc nếu có thể, cleanup ownership |

Đừng gộp tất cả thành `new RuntimeException("failed")` và làm mất stack/cause gốc. Khi hoàn tất promise tổng hợp thất bại, truyền `future.cause()` nếu hợp lệ, hoặc bọc nó với ngữ cảnh và giữ cause.

~~~java
if (step.isSuccess()) {
    combined.trySuccess();
} else if (step.isCancelled()) {
    combined.cancel(false);
} else {
    combined.tryFailure(step.cause());
}
~~~

Chỉ dùng mẫu này trong listener của Future đã hoàn tất. `trySuccess()`/`tryFailure()` hữu ích khi timeout, kết quả backend và client disconnect có thể xảy ra gần nhau: chỉ một nhánh thắng việc hoàn tất. Nhánh thua vẫn có nghĩa vụ dọn tài nguyên mình giữ.

**Không mặc định retry ngay khi write báo lỗi:** peer có thể đã nhận một phần dữ liệu. Với nghiệp vụ có side effect, cần request ID, idempotency và cơ chế xác nhận riêng.

## 9. Timeout và deadline tổng cho nhiều stage

Một operation tổng hợp cần định nghĩa **deadline end-to-end** thay vì cộng vô hạn các timeout từng bước:

~~~text
request accepted                         deadline 500 ms
       |---------------------------------------|
          auth       query A/B       write
             \_______________________/
                  chung ngân sách
~~~

Các timeout thường gặp:

- `ChannelOption.CONNECT_TIMEOUT_MILLIS` cho giai đoạn kết nối client.
- `SslHandler.handshakeFuture()` cùng timeout handshake khi dùng TLS.
- `ReadTimeoutHandler`/`IdleStateHandler` cho read/idle theo quy tắc ứng dụng.
- `WriteTimeoutHandler` cho việc phát hiện write kéo dài bất thường.
- **Deadline nghiệp vụ** cho toàn bộ auth → RPC → response, thường phải tự điều phối.

Timeout đánh dấu một công việc không đáp ứng ngân sách, **không đồng nghĩa các side effect đã được rollback**.

### Ví dụ race giữa write và deadline

Đoạn Java sau trả một `ChannelFuture` tổng hợp, báo failure khi deadline thắng; trong ví dụ này server chủ động đóng channel sau timeout:

~~~java
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelPromise;
import java.util.concurrent.ScheduledFuture;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class TimedWrite {

    public static ChannelFuture writeWithDeadline(
            Channel ch, Object message, long timeoutMillis) {

        ChannelPromise result = ch.newPromise();
        ChannelFuture write = ch.writeAndFlush(message);

        ScheduledFuture<?> timer = ch.eventLoop().schedule(() -> {
            if (result.tryFailure(
                    new TimeoutException("Write deadline exceeded"))) {
                ch.close(); // Chính sách của ví dụ.
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);

        write.addListener((ChannelFutureListener) completed -> {
            timer.cancel(false);

            if (completed.isSuccess()) {
                result.trySuccess();
            } else if (completed.isCancelled()) {
                result.cancel(false);
            } else {
                result.tryFailure(completed.cause());
            }
        });
        return result;
    }
}
~~~

**Giới hạn của ví dụ:** giả định channel đã đăng ký với event loop còn chạy và `schedule()` không bị từ chối. Production cần xử lý `RejectedExecutionException` khi shutdown, validate timeout, và hủy timer khi caller hủy promise nếu cần. Timeout không chắc chắn ngăn peer nhận một phần dữ liệu.

Không dùng timeout rồi “báo success” chỉ vì không thấy ngoại lệ; phải gắn completion đúng trạng thái.

## 10. Cancellation không phải phép hủy mạng hoặc rollback

`future.cancel(false)` có thể chuyển một Future còn cho phép hủy sang trạng thái cancelled. Nhưng hủy Future **không bảo đảm**:

- Rút byte đã gửi khỏi TCP socket.
- Thu hồi một datagram UDP đã được gửi.
- Chấm dứt RPC đã đến backend.
- Dừng ngay JDBC blocking trên thread worker.
- Tự release `ByteBuf` mà ứng dụng giữ riêng.

Vì vậy nên dùng **cooperative cancellation**:

1. Khi request hủy/timeout, đánh dấu kết quả tổng hợp không còn cần phản hồi.
2. Không bắt đầu stage tiếp theo nếu promise đã hoàn tất/hủy.
3. Yêu cầu backend hủy khi API hỗ trợ và phù hợp.
4. Để mỗi stage hoàn tất cleanup riêng, kể cả khi kết quả bị bỏ.
5. Tránh write phản hồi tới channel đã đóng.
6. Ghi nhận kết quả đã xảy ra nếu side effect yêu cầu theo dõi.

Một hàm async cần tách biệt **trạng thái giao thức ứng dụng** khỏi trạng thái Future. Ví dụ Future gửi tiền qua mạng bị cancel không chứng minh giao dịch chuyển tiền ở backend chưa xảy ra.

## 11. Tách kết quả nghiệp vụ khỏi kết quả ghi

Không nên dùng một promise duy nhất với ý nghĩa mơ hồ “request đã xong”. Cần phân biệt các mốc:

~~~text
queryFuture success:
   backend đã trả dữ liệu

writeFuture success:
   thao tác write qua Netty/transport đã hoàn tất

ackFuture success:
   peer đã gửi ACK hợp lệ cho request ID tương ứng
~~~

Ba mốc khác nhau. Một response có thể ghi thành công nhưng client bị ngắt trước khi gửi ACK. Ngược lại, callback nghiệp vụ có thể đến sau khi channel đã đóng; khi đó không nên ghi response nữa.

Nếu protocol có nhiều request in-flight trên một TCP Channel, kết quả async có thể hoàn tất **khác thứ tự nhận request**. Khi yêu cầu response đúng thứ tự, cần correlation ID hoặc bộ đệm reordering có giới hạn. Nếu cho phép out-of-order, client phải có phương thức ghép response đúng request.

Sử dụng `channel.eventLoop().execute(...)` cho bước cập nhật state/write ngắn có thể làm rõ thứ tự thread; không chuyển xử lý JDBC/CPU nặng lên event loop chỉ để “an toàn”.

## 12. ByteBuf và quyền sở hữu khi nối nhiều Future

Nối Future không tự quản lý reference counting của `ByteBuf`. Ví dụ buffer outbound tạo sẵn cho bước sau sẽ bị leak nếu bước trước lỗi và không bao giờ dùng nó:

~~~java
ByteBuf next = Unpooled.copiedBuffer(
    "READY\n", StandardCharsets.UTF_8);

channel.writeAndFlush(first).addListener(done -> {
    if (!done.isSuccess()) {
        // Nếu next chưa chuyển cho Netty, caller còn sở hữu:
        next.release();
        return;
    }
    channel.writeAndFlush(next); // Chuyển quyền sở hữu.
});
~~~

Đây là **khung minh họa**, cần bảo đảm `first` cũng có ownership rõ ràng và xử lý trường hợp listener/nhánh ghi bất thường. Cách dễ kiểm soát hơn: **chỉ tạo ByteBuf của stage tiếp theo ngay khi stage đó thật sự bắt đầu**.

| Tình huống | Ai cần release? |
| --- | --- |
| Inbound `SimpleChannelInboundHandler<ByteBuf>` mặc định autoRelease | Handler/framework auto-release sau callback; muốn dùng sau phải copy/retain |
| Handler giữ retained duplicate cho worker | Worker/chủ sở hữu reference mới phải release trong `finally` |
| Tạo ByteBuf nhưng chưa đưa vào write và stage bị hủy | Caller còn sở hữu nên phải release |
| Đã chuyển ByteBuf vào outbound pipeline | Tuân theo hợp đồng ownership của outbound; không double-release |
| Aggregate failure khi nhánh A đã hoàn tất, nhánh B treo | Cleanup/cancel hợp lý các kết quả còn giữ, tránh giữ bộ nhớ vô hạn |
| Test lấy ByteBuf từ `EmbeddedChannel.readOutbound()` | Test nhận quyền sở hữu và phải release |

Với UDP, `DatagramPacket` cũng có nội dung reference-counted. Đừng bỏ qua sender/recipient khi transform thành DTO hoặc khi retry.

## 13. Backpressure: số Future đang chờ cũng là tải

Một API async có thể khởi phát nhanh nhưng backend chậm. Nếu mỗi request tạo hai RPC mà có 20.000 request mới mỗi giây, hệ thống có thể phải duy trì lượng lớn callback, buffer và trạng thái pending.

Các giới hạn cần thiết:

- **In-flight limit** trên mỗi channel và toàn dịch vụ.
- **Bounded queue** cho executor bắt buộc thực thi JDBC/HTTP blocking.
- **Timeout/deadline** để giải phóng state chờ mãi.
- **Admission control** khi worker queue đầy; không tạo vô hạn request.
- **Outbound watermark** từ `Channel.isWritable()` / `channelWritabilityChanged()`.
- **Giới hạn inbound** bằng frame decoder, `autoRead` và quota nghiệp vụ.

`Channel.isWritable()` phản ánh áp lực pending outbound bytes; nó **không** đo số RPC/DB task chờ. Vì vậy, ngoài writable state, cần quan sát metric số Future pending, queue wait, memory/direct memory và EventLoop lag.

**Bẫy CallerRunsPolicy:** khi worker pool đầy, chính EventLoop gọi `execute()` có thể phải chạy task blocking. Dùng chính sách rejection rõ và trả BUSY/giảm tải thích hợp thay vì vô tình chặn I/O thread.

## 14. TLS, TCP/UDP và semantics Future

### TLS handshake

Với TCP dùng TLS, `SslHandler.handshakeFuture()` là tín hiệu cho giai đoạn TLS. Không lấy `channel.isActive()` làm bằng chứng handshake đã thành công. Nếu bắt tay thất bại, chuỗi operation phải chuyển sang failure và cleanup; không fallback sang plaintext tùy tiện khi security policy yêu cầu TLS.

~~~text
TCP connect future
       |
       v
TLS handshake future
       |
       +-- success -> application protocol
       +-- failure -> close / report / cleanup
~~~

### TCP framing

TCP cung cấp **byte stream**, không giữ ranh giới request. `LineBasedFrameDecoder` hoặc `LengthFieldBasedFrameDecoder` cần đặt trước handler khi tương ứng với protocol. Write future success không đảm bảo peer đã decode được message nếu phần encoding/framing chưa đúng.

### UDP

Future của thao tác gửi `DatagramPacket` không phải xác nhận delivery. UDP không tự bảo đảm đến đích, thứ tự hay retransmission. Một future nghiệp vụ chờ ACK qua UDP phải do ứng dụng tự hoàn tất dựa trên message phản hồi, timeout, request ID và chính sách retry/deduplication.

## 15. EmbeddedChannel: kiểm tra success và failure của chuỗi

`EmbeddedChannel` cho phép tạo pipeline trong bộ nhớ, kiểm tra output, phản ứng của listener và nhánh lỗi mà không cần socket thật.

Dưới đây là test độc lập, tái sử dụng `SequentialWrites.welcomeThenReady(...)` từ phần 5. Một outbound handler giả lập lỗi để chứng minh stage thứ hai không được bắt đầu khi write đầu thất bại.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelOutboundHandlerAdapter;
import io.netty.channel.ChannelPromise;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.string.StringEncoder;
import io.netty.util.ReferenceCountUtil;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

public final class SequentialWritesCheck {

    private static void assertOutbound(
            EmbeddedChannel ch, String expected) {
        ByteBuf buf = ch.readOutbound();
        if (buf == null) {
            throw new AssertionError("Missing outbound " + expected);
        }
        try {
            String actual = buf.toString(StandardCharsets.UTF_8);
            if (!expected.equals(actual)) {
                throw new AssertionError(
                    "Expected " + expected + ", got " + actual);
            }
        } finally {
            buf.release(); // Test sở hữu ByteBuf đọc ra.
        }
    }

    static final class RejectWrites
            extends ChannelOutboundHandlerAdapter {
        @Override
        public void write(ChannelHandlerContext ctx,
                Object msg, ChannelPromise promise) {
            // Consume message outbound và báo thất bại rõ ràng.
            ReferenceCountUtil.release(msg);
            promise.tryFailure(new IOException("forced write failure"));
        }
    }

    public static void main(String[] args) {
        EmbeddedChannel ok = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8));
        try {
            ChannelFuture combined =
                SequentialWrites.welcomeThenReady(ok);
            ok.runPendingTasks();

            if (!combined.isSuccess()) {
                throw new AssertionError(
                    "Composite should succeed", combined.cause());
            }
            assertOutbound(ok, "WELCOME\n");
            assertOutbound(ok, "READY\n");
            if (ok.readOutbound() != null) {
                throw new AssertionError("Unexpected extra write");
            }
        } finally {
            ok.finishAndReleaseAll();
        }

        EmbeddedChannel failed = new EmbeddedChannel(
            new StringEncoder(StandardCharsets.UTF_8),
            new RejectWrites());

        try {
            ChannelFuture combined =
                SequentialWrites.welcomeThenReady(failed);
            failed.runPendingTasks();

            if (combined.isSuccess() || combined.cause() == null) {
                throw new AssertionError("Composite should fail");
            }
            if (failed.readOutbound() != null) {
                throw new AssertionError("Rejected write escaped");
            }
        } finally {
            failed.finishAndReleaseAll();
        }

        System.out.println("PASS: success and failure paths");
    }
}
~~~

Điều cần chú ý:

- `RejectWrites` đặt về phía TAIL hơn `StringEncoder`, nên outbound đi từ TAIL sẽ gặp nó trước và bị từ chối.
- Khi outbound handler tự **tiêu thụ** message, nó phải release nếu message reference-counted và hoàn tất `ChannelPromise` với lỗi; không được bỏ promise khiến caller chờ vô hạn.
- Test giải phóng mọi `ByteBuf` lấy ra từ `readOutbound()`.
- Test xác nhận logic callback và pipeline trong bộ nhớ; **không** chứng minh TCP kernel, TLS handshake thật hay throughput sản xuất.

## 16. Test matrix cho nhiều thao tác bất đồng bộ

| Test | Kết quả mong đợi |
| --- | --- |
| Hai write phụ thuộc đều success | Composite success; đúng thứ tự và số message |
| Write đầu fail | Composite fail; không khởi động write thứ hai |
| Write thứ hai fail | Composite fail; không giả định write đầu bị rollback |
| Caller cancel trước stage kế tiếp | Stage sau không được bắt đầu khi đã thấy cancellation |
| Timeout và write completion về gần nhau | Một kết quả cuối; không double completion |
| Nhánh RPC A fail, B vẫn chạy | Failure policy rõ; B được cancel/cleanup khi thích hợp |
| Channel đóng trước khi backend trả kết quả | Không write phản hồi lên channel đóng; không leak |
| Worker pool từ chối task | Không block EventLoop, có phản hồi/giảm tải phù hợp |
| Payload `ByteBuf` tạo cho stage không được chạy | Buffer còn thuộc caller được release |
| PromiseCombiner có một nhánh fail | Composite phản ánh thất bại, không rollback nhánh đã ghi |
| TLS handshake fail | Không xử lý payload như kết nối đã xác thực |
| Write success nhưng thiếu ACK ứng dụng | Không đánh dấu request nghiệp vụ thành công giả |
| UDP send success nhưng datagram thất lạc | Deadline/ACK/retry nếu protocol yêu cầu |
| Hai backend trả kết quả ngược thứ tự | Response đúng correlation/order của protocol |

### Kiểm thử tích hợp

Để xác nhận toàn đường truyền, có thể dựng Netty TCP server trên `127.0.0.1:0` để OS cấp cổng tạm, tạo client thật, kiểm tra connect, TLS nếu có, write, response/ACK, close, timeout và backpressure dưới tải. Khi kiểm thử deadline, không đòi JVM timer chạy đúng từng mili giây; đo theo ngưỡng có dung sai và chờ tại **thread test**, không chặn I/O EventLoop.

## 17. Những sai lầm thường gặp

| Cách làm sai | Hệ quả | Cách đúng |
| --- | --- | --- |
| `sync()`/`await()` trong handler | Nghẽn EventLoop hoặc deadlock | Listener/composition |
| `CompletableFuture.join()` ngay sau lời gọi async | Biến API async thành blocking | `thenCompose()`/`allOf()`/`whenComplete()` |
| Gọi `promise.setSuccess()` ngay sau `writeAndFlush()` | Báo thành công khi write chưa hoàn tất | Theo dõi write future |
| Bỏ qua `cause()` của stage lỗi | Mất nguyên nhân, khó chẩn đoán | Propagate lỗi có ngữ cảnh |
| Hai callback cùng `setSuccess()`/`setFailure()` | Lỗi hoàn tất hai lần | Dùng `trySuccess()`/`tryFailure()` |
| Tưởng cancel Future thu hồi byte đã ghi | Duplicate hoặc sai side effect | ACK/idempotency cấp ứng dụng |
| Timeout rồi bỏ mặc các worker | Leak, task thừa | Cancellation có phối hợp và cleanup |
| Cho rằng PromiseCombiner là transaction | Dữ liệu có thể đã ra mạng trước lỗi | Tách atomicity nghiệp vụ |
| Dùng PromiseCombiner ngoài executor không phối hợp | Race/order khó kiểm soát | Điều phối cùng executor thích hợp |
| Giữ ByteBuf chờ nhiều Future không giới hạn | Direct memory tăng | Ownership và memory budget |
| Đặt JDBC blocking trong listener | EventLoop bị nghẽn | Offload pool có giới hạn |
| Coi write future success là peer ACK | Trả success sai nghĩa | Message/ACK có correlation ID |
| Không giới hạn số RPC/future in-flight | Backlog và RAM tăng vô hạn | Admission control, deadline |
| Để RPC hoàn tất ngược thứ tự mà ghi tùy ý | Sai protocol yêu cầu ordering | Reorder buffer/correlation ID |
| Chỉ kiểm thử nhánh thành công | Lỗi race, timeout, release bị bỏ sót | Fault injection và test tất cả nhánh |

## 18. Bài tập tình huống

**Tình huống:** một gateway Netty nhận yêu cầu `GET_PROFILE` qua TCP. Nó cần User Service và Permission Service, có SLA 500 ms. Client có thể disconnect trong lúc hai service đang chạy.

1. **Khi nào fan-out được?** Khi hai dịch vụ độc lập; nếu tra cứu quyền cần user ID thì dùng chuỗi `thenCompose()`.
2. **Có nên chờ `get(500, MILLISECONDS)` ngay trong `channelRead0()`?** Không. Điều đó có thể chặn EventLoop.
3. **Một nhánh lỗi trước còn nhánh kia vẫn đang chạy thì làm gì?** Định nghĩa quy tắc hoàn tất, cancellation best-effort và cleanup kết quả/tài nguyên của nhánh còn lại.
4. **Nếu timeout và success đến gần như cùng lúc, làm sao chỉ một bên được báo kết quả?** Dùng promise completion một lần với `trySuccess()`/`tryFailure()` hoặc state machine tương đương.
5. **CloseFuture của Channel có tự cancel RPC không?** Không. Ứng dụng phải điều phối hủy và dọn state theo lifecycle.
6. **Nếu write Future success, client đã xử lý profile chưa?** Chưa chứng minh. Cần ACK nghiệp vụ nếu đó là yêu cầu.
7. **Nếu giữ một ByteBuf retained trong lúc chờ Permission Service, ai release?** Thành phần sở hữu reference đó phải release trên success/failure/timeout/cancel.
8. **Nếu permission fail nhưng user service đã thực hiện side effect, promise failure có hoàn tác side effect không?** Không. Cần idempotency/compensation hoặc giao dịch do nghiệp vụ định nghĩa.
9. **Nếu dùng thread pool cho JDBC mà hàng đợi không giới hạn thì đã giải quyết xong overload chưa?** Chưa. Cần giới hạn in-flight, bounded queue, timeout và xử lý reject.
10. **Nếu thay TCP bằng UDP, write future có chứng minh datagram đã được peer nhận không?** Không. UDP không bảo đảm delivery hay ordering.

### Checklist khi thiết kế Future/Promise

- [ ] Mỗi Future có ý nghĩa completion rõ ràng (connect, TLS, nghiệp vụ, write, ACK).
- [ ] Không chờ blocking trên EventLoop bằng `sync()`, `await()`, `get()` hoặc `join()`.
- [ ] Sử dụng chuỗi khi có dependency, fan-out/fan-in khi độc lập.
- [ ] Chỉ báo composite success khi mọi điều kiện đã được xác minh.
- [ ] Propagate nguyên nhân failure; phân biệt failure, cancel, timeout.
- [ ] Dùng API try-complete khi có thể có nhiều callback đua nhau hoàn tất.
- [ ] Có deadline tổng và cleanup timer, worker task và kết quả giữ tạm.
- [ ] Không giả định cancel/timeout rollback I/O hoặc side effect nghiệp vụ.
- [ ] Ownership của `ByteBuf` rõ trên từng nhánh success và error.
- [ ] Có in-flight limit, worker queue hữu hạn, backpressure và metric EventLoop lag.
- [ ] Test thành công, lỗi từng stage, cancellation, timeout, peer disconnect và race.
- [ ] Kiểm tra bằng `EmbeddedChannel` và thêm test socket thật khi cần xác nhận transport/TLS.

**Ghi nhớ:** `Future` cho phép **quan sát** kết quả một thao tác bất đồng bộ; `Promise` cho phép **hoàn tất** một operation tổng hợp do ứng dụng điều phối. Muốn kết hợp chúng an toàn trong Netty phải xác định thứ tự phụ thuộc, điều kiện thành công, chính sách lỗi và deadline, đồng thời tránh chặn EventLoop. Future success không tự bảo đảm ACK nghiệp vụ, cancellation không rollback dữ liệu đã gửi và aggregate failure không thay thế việc cleanup `ByteBuf` hay kiểm soát backpressure.
