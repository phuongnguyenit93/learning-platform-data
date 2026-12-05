# Ngăn callback đến muộn sử dụng tài nguyên đã được đóng

Trong ứng dụng bất đồng bộ, một request có thể kết thúc trước khi mọi tác vụ con hoặc callback hoàn tất. Người dùng đóng màn hình, client ngắt kết nối, deadline hết hạn hoặc component bắt đầu shutdown; trong khi đó, callback đã được xếp lịch vẫn có thể chạy sau. Nếu callback giữ tham chiếu tới connection, file, socket, buffer hoặc client đã bị đóng, nó có thể gây lỗi như `ClosedChannelException`, `IOException`, lỗi trạng thái hoặc truy cập dữ liệu không còn hợp lệ.

Gốc rễ thường nằm ở ownership và lifecycle. Ai tạo tài nguyên? Ai có quyền đóng? Tác vụ bất đồng bộ đang mượn tài nguyên trong bao lâu? Hủy tác vụ có thực sự dừng thao tác nền không? Callback có còn thuộc đúng request/generation hiện tại không?

Giải pháp cần phối hợp ba cơ chế:

- **Ownership:** một owner rõ ràng chịu trách nhiệm đóng tài nguyên; task con chỉ mượn hoặc nhận quyền sở hữu được chuyển giao tường minh.
- **Cancellation:** yêu cầu công việc dừng và truyền tín hiệu hủy xuống các thao tác đang chờ.
- **Lifetime/lease:** tài nguyên chỉ được đóng vật lý sau khi mọi thao tác đang sử dụng đã kết thúc hoặc đã nhả lease.

Callback đến muộn còn cần kiểm tra nó có còn được phép thay đổi trạng thái ứng dụng hay không. Một callback có thể không còn hợp lệ dù tài nguyên mà nó dùng vẫn còn sống.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là quản lý ownership của tác vụ bất đồng bộ để callback không dùng tài nguyên sau khi owner đã đóng hoặc thay thế nó.

## 1. Vấn đề callback đến muộn

Xét một màn hình tải dữ liệu:

1. Request tạo một file/channel hoặc mở một resource scope.
2. Tác vụ nền bắt đầu đọc dữ liệu bất đồng bộ.
3. Người dùng chuyển màn hình; owner đóng resource.
4. Callback hoàn tất sau đó và tiếp tục đọc channel hoặc ghi vào state cũ.

Trình tự có thể biểu diễn:

~~~text
Owner          Async task             Callback
  |                |                     |
  |-- start ------>|                     |
  |                |---- pending ------->|
  |-- close resource                     |
  |                |---- completion ---->|
  |                                      |-- use closed resource
~~~

Callback đến sau thời điểm close không nhất thiết là lỗi của scheduler. Scheduler chỉ thực hiện công việc đã được đăng ký. Lỗi nằm ở việc vòng đời callback và vòng đời tài nguyên không được phối hợp.

### 1.1. Ba câu hỏi phải tách riêng

| Câu hỏi | Ý nghĩa | Cơ chế phù hợp |
|---|---|---|
| Công việc có được yêu cầu hủy không? | Owner không còn cần kết quả | Cancellation token/handle |
| Công việc đã ngừng dùng resource chưa? | Không còn thao tác nào đang truy cập resource | Completion/termination signal và lease |
| Callback còn hợp lệ không? | Kết quả còn thuộc request hoặc generation hiện tại | Generation/version check |

Ba câu hỏi này không tương đương. `cancel()` có thể chỉ đặt trạng thái cancelled hoặc gửi interrupt; nó không luôn chứng minh thao tác nền đã ngừng. Ngược lại, tác vụ có thể hoàn tất bình thường nhưng callback của nó đã lỗi thời vì owner đã chuyển sang request mới.

## 2. Xác định owner và borrower

Mỗi tài nguyên cần có một owner chịu trách nhiệm về vòng đời. Các tác vụ khác chỉ được mượn tài nguyên trong phạm vi đã thỏa thuận.

Ví dụ:

| Tài nguyên | Owner thường gặp | Borrower |
|---|---|---|
| DataSource/connection pool | Application hoặc service container | Repository/task mượn connection cho từng thao tác |
| HTTP client dùng chung | Application/service | Request task mượn client; response body có lifecycle riêng |
| Socket/channel | Connection/session component | Read/write operation đang hoạt động |
| File stream | Task đọc/ghi hoặc component sở hữu file | Callback xử lý dữ liệu trong thời gian stream mở |
| Direct buffer | Allocator/pool hoặc component cấp phát | Pipeline xử lý buffer theo lease |
| Request context | Request scope | Các task con được request cho phép chạy |

Một task con không nên tự đóng `DataSource`, HTTP client dùng chung hoặc pool mà nó chỉ mượn. Ngược lại, owner cũng không được đóng một stream hoặc buffer khi borrower vẫn đang sử dụng mà không có giao thức phối hợp.

### 2.1. Phân biệt close, release và cancel

- **close:** owner kết thúc vòng đời tài nguyên hoặc handle.
- **release:** borrower trả lại tài nguyên mượn, ví dụ trả connection về pool hoặc nhả buffer lease.
- **cancel:** yêu cầu task không tiếp tục công việc.
- **complete:** task báo đã hoàn tất theo hợp đồng API.
- **terminate:** phần thực thi thực sự đã dừng và không còn truy cập resource.

Với connection pool, đóng một `Connection` mượn thường trả connection về pool; nó không đóng toàn bộ pool. Với một shared HTTP client, hủy một request không có nghĩa đóng client. Cần dùng đúng API và đúng owner.

## 3. Mô hình lifecycle OPEN, CLOSING và CLOSED

Một resource được chia sẻ với tác vụ bất đồng bộ nên có trạng thái lifecycle rõ:

| Trạng thái | Cho phép acquire mới? | Tác vụ đang giữ lease? | Ý nghĩa |
|---|---|---|---|
| OPEN | Có | Có thể có | Resource nhận borrower mới |
| CLOSING | Không | Có thể còn | Owner đã yêu cầu đóng; chờ borrower hiện tại nhả |
| CLOSED | Không | Không | Resource đã được đóng vật lý |

Chuyển trạng thái:

~~~text
          beginClose()
    OPEN ----------------> CLOSING
                              |
                    last lease released
                              |
                              v
                           CLOSED
~~~

Khi owner chuyển sang `CLOSING`, không cho task mới mượn resource. Các borrower đã có lease được hoàn tất trong phạm vi cho phép; borrower cuối cùng nhả lease sẽ kích hoạt close vật lý. Như vậy, resource không bị đóng giữa một thao tác đang sử dụng.

Nếu hệ thống cần đóng khẩn cấp, phải có chính sách riêng: yêu cầu cancellation, chờ termination trong deadline, sau đó dùng API abort/close có hợp đồng rõ ràng cho thao tác đang chạy. Không giả định có thể đóng cưỡng bức mọi loại resource mà không gây lỗi cho borrower.

## 4. Lease/reference counting để bảo vệ lifetime

Lease là quyền sử dụng resource trong một khoảng thời gian. Owner chỉ đóng resource sau khi đã ngừng nhận lease mới và tất cả lease hiện tại được trả.

Một lease cần có các thuộc tính:

- Chỉ acquire khi resource đang `OPEN`.
- Mỗi acquire tăng số borrower đang hoạt động.
- Release/close lease chỉ có hiệu lực một lần.
- Owner chuyển sang `CLOSING` để từ chối acquire mới.
- Lease cuối cùng được release sẽ kích hoạt close vật lý.
- Việc gọi `resource.close()` diễn ra ngoài lock quản lý để tránh giữ lock trong lúc cleanup có thể block.

Ví dụ triển khai tối giản:

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.locks.ReentrantLock;

final class LeaseGate<T extends AutoCloseable> {
    private enum State { OPEN, CLOSING, CLOSED, CLOSE_FAILED }

    private final ReentrantLock lock = new ReentrantLock();
    private final T resource;
    private State state = State.OPEN;
    private int leases;
    private boolean closeStarted;

    LeaseGate(T resource) {
        this.resource = resource;
    }

    Lease<T> acquire() {
        lock.lock();
        try {
            if (state != State.OPEN) {
                return null;
            }
            leases++;
            return new Lease<>(this, resource);
        } finally {
            lock.unlock();
        }
    }

    void beginClose() throws Exception {
        T closeNow = null;
        lock.lock();
        try {
            if (state == State.OPEN) {
                state = State.CLOSING;
            }
            if (state == State.CLOSING && leases == 0 && !closeStarted) {
                closeStarted = true;
                closeNow = resource;
            }
        } finally {
            lock.unlock();
        }
        closeOutsideLock(closeNow);
    }

    private void release() throws Exception {
        T closeNow = null;
        lock.lock();
        try {
            if (leases <= 0) {
                throw new IllegalStateException("Lease count không hợp lệ");
            }
            leases--;
            if (state == State.CLOSING && leases == 0 && !closeStarted) {
                closeStarted = true;
                closeNow = resource;
            }
        } finally {
            lock.unlock();
        }
        closeOutsideLock(closeNow);
    }

    private void closeOutsideLock(T value) throws Exception {
        if (value == null) {
            return;
        }
        try {
            value.close();
            lock.lock();
            try {
                state = State.CLOSED;
            } finally {
                lock.unlock();
            }
        } catch (Exception | Error failure) {
            lock.lock();
            try {
                state = State.CLOSE_FAILED;
            } finally {
                lock.unlock();
            }
            throw failure;
        }
    }

    static final class Lease<T extends AutoCloseable>
            implements AutoCloseable {
        private final LeaseGate<T> owner;
        private final T value;
        private final AtomicBoolean released = new AtomicBoolean();

        private Lease(LeaseGate<T> owner, T value) {
            this.owner = owner;
            this.value = value;
        }

        T value() {
            if (released.get()) {
                throw new IllegalStateException("Lease đã được release");
            }
            return value;
        }

        @Override
        public void close() throws Exception {
            if (released.compareAndSet(false, true)) {
                owner.release();
            }
        }
    }
}
~~~

Đây là mẫu minh họa cho một resource có một owner và nhiều borrower. `beginClose()` từ chối borrower mới; nếu còn lease, resource chỉ được đóng sau khi lease cuối cùng release. `closeStarted` bảo đảm chỉ một thread gọi close vật lý. Nếu close thất bại, trạng thái `CLOSE_FAILED` cần được ghi log/alert và xử lý theo chính sách của ứng dụng; không tự động giả định resource đã đóng thành công.

Lease bảo vệ lifetime, không tự làm resource thread-safe. Các borrower vẫn phải tuân thủ concurrency contract của resource. Mỗi lease nên có một owner sử dụng và release; không chia sẻ lease rồi đóng đồng thời từ nhiều thread. `value()` trả về tham chiếu resource, nên caller không được giữ tham chiếu đó để dùng sau khi lease đã đóng.

Trong hệ thống production, nên bổ sung close-completion signal, metric số lease đang mở, thời gian lease tồn tại, timeout chờ shutdown và cách xử lý borrower bị treo. Nếu lease cuối cùng không bao giờ release, resource sẽ không được đóng; đó là dấu hiệu leak cần quan sát.

## 5. Gắn lease với tác vụ bất đồng bộ

Task phải giữ lease trong toàn bộ thời gian nó có thể truy cập resource. Release lease trong `finally` hoặc try-with-resources để mọi đường thành công/lỗi đều trả lease.

Ví dụ với một task do executor quản lý:

~~~java
LeaseGate.Lease<ReadableChannel> lease = gate.acquire();
if (lease == null) {
    throw new IllegalStateException("Resource đang đóng");
}

try {
    executor.execute(() -> {
        try (LeaseGate.Lease<ReadableChannel> held = lease) {
            if (token.isCancelled()) {
                return;
            }

            Data data = held.value().readWithTimeout();
            if (!token.isCancelled()) {
                publishImmutableResult(data);
            }
        } catch (Exception failure) {
            reportFailure(failure);
        }
    });
} catch (RuntimeException rejected) {
    try {
        lease.close();
    } catch (Exception cleanupFailure) {
        rejected.addSuppressed(cleanupFailure);
    }
    throw rejected;
}
~~~

Ví dụ giả định `ReadableChannel.readWithTimeout()` có timeout và task là borrower duy nhất của lease. Nếu executor từ chối task, caller release lease ngay. Nếu task được nhận, lease được giữ đến khi task kết thúc và resource không bị owner đóng giữa thao tác đọc.

Nếu `publishImmutableResult` chỉ sử dụng dữ liệu đã tách khỏi resource, có thể kết thúc lease trước rồi mới dispatch callback. Nếu callback còn truy cập channel, buffer hoặc response body, lease phải bao trùm cả thời gian callback dùng resource.

### 5.1. Callback chỉ cần dữ liệu đã tách rời

Thiết kế tốt thường chuyển dữ liệu thành kết quả bất biến trước khi callback được dispatch:

~~~java
Data immutableResult;
try (LeaseGate.Lease<ReadableChannel> held = lease) {
    immutableResult = held.value().readAndDecode();
}

callbackExecutor.execute(() -> {
    if (generationIsCurrent(expectedGeneration)) {
        applyResult(immutableResult);
    }
});
~~~

Ở đây lease đã được release trước khi callback chạy. Callback không còn tham chiếu tới channel; nó chỉ dùng dữ liệu đã tách rời. Nếu callback đến muộn, generation check sẽ ngăn nó cập nhật state cũ.

Không gọi dữ liệu là immutable nếu nó chứa `ByteBuffer` mutable, stream, lazy iterator, entity gắn với session đã đóng hoặc view tham chiếu vào buffer được tái sử dụng. Kết quả phải độc lập với lifetime của resource nguồn.

## 6. Cancellation không đồng nghĩa termination

Đây là điểm cần đặc biệt chú ý. Cancellation thường là một yêu cầu, không phải bằng chứng rằng thao tác đã dừng.

| API/cơ chế | Hành vi cần hiểu |
|---|---|
| `Future.cancel(true)` | Yêu cầu hủy; có thể interrupt thread đang chạy nếu implementation hỗ trợ, nhưng task có thể bỏ qua interrupt |
| `Future.cancel(false)` | Không yêu cầu interrupt task đang chạy; ngăn hoặc hủy theo trạng thái API |
| `CompletableFuture.cancel(true)` | Tham số `mayInterruptIfRunning` không điều khiển thread thực thi; không nên dựa vào nó để dừng I/O nền |
| `CompletionStage` | Không có hợp đồng cancellation chung cho toàn bộ upstream computation |
| `ScheduledFuture.cancel(true)` | Yêu cầu hủy lần chạy theo API; task đang chạy phải hợp tác với interrupt |
| Cancellation token tự xây | Chỉ gửi tín hiệu; worker phải kiểm tra token và thao tác blocking cần timeout/cơ chế abort |

Ví dụ, `CompletableFuture` có thể chuyển sang trạng thái cancelled và kích hoạt callback xử lý cancellation, trong khi công việc bên dưới vẫn đang chạy hoặc thư viện I/O chưa dừng sử dụng socket. Nếu callback cancellation release lease ngay, owner có thể đóng socket trong lúc I/O vẫn còn truy cập.

Nguyên tắc:

**Chỉ release lease khi đã có tín hiệu đáng tin cậy rằng borrower không còn sử dụng resource.**

Tín hiệu đó có thể là:

- Worker đã thoát khỏi `try/finally`.
- API cung cấp termination/completion signal bảo đảm không còn truy cập resource.
- Operation handle xác nhận đã dừng và đã cleanup.
- Một giao thức close/abort riêng được API tài nguyên hỗ trợ và đã hoàn tất.

Không dùng trạng thái cancelled của một future bọc ngoài làm termination signal nếu API underlying không bảo đảm điều đó.

## 7. Truyền cancellation xuống các thao tác con

Cancellation cần truyền theo cây ownership:

~~~text
Request owner
   |
   +-- Task A
   |     +-- HTTP operation
   |     +-- response body
   |
   +-- Task B
         +-- DB operation
         +-- buffer lease
~~~

Khi request bị hủy:

1. Đánh dấu cancellation token của request.
2. Ngừng nhận task con mới.
3. Gửi cancellation tới task con đang hoạt động.
4. Mỗi task kiểm tra token tại các điểm an toàn.
5. API I/O nhận timeout/cancel/abort theo hợp đồng.
6. Task cleanup và release lease sau khi thực sự ngừng sử dụng resource.
7. Owner bắt đầu đóng resource khi không còn borrower.

Ví dụ token tối giản:

~~~java
import java.util.concurrent.CancellationException;
import java.util.concurrent.atomic.AtomicBoolean;

final class CancellationToken {
    private final AtomicBoolean cancelled = new AtomicBoolean();

    boolean cancel() {
        return cancelled.compareAndSet(false, true);
    }

    boolean isCancelled() {
        return cancelled.get();
    }

    void throwIfCancelled() {
        if (isCancelled()) {
            throw new CancellationException("Task đã bị hủy");
        }
    }
}
~~~

Token này chỉ cung cấp trạng thái. Nó không tự interrupt thread, đóng socket hay hủy future. Owner cần giữ danh sách handle cần cancel hoặc dùng cơ chế cancellation scope/structured concurrency phù hợp với JDK/framework đang chạy.

Kiểm tra token trước khi bắt đầu từng bước tốn tài nguyên, trước khi enqueue task con và trước khi publish kết quả. Với thao tác blocking, token cần được kết hợp timeout hoặc API có thể đánh thức khi hủy.

## 8. Ngăn callback lỗi thời bằng generation/version

Một callback có thể chạy sau khi owner đã bắt đầu một request mới. Dù tài nguyên mới vẫn còn mở, kết quả của request cũ không được ghi đè state mới.

Ví dụ:

1. Generation 10 bắt đầu tải dữ liệu.
2. Người dùng đổi bộ lọc; generation 11 bắt đầu.
3. Generation 11 hoàn tất trước.
4. Callback generation 10 đến sau và ghi đè kết quả generation 11.

Dùng generation token:

~~~java
final class ViewState {
    private long generation;
    private boolean closed;
    private Result current;

    synchronized long beginLoad() {
        if (closed) {
            throw new IllegalStateException("View đã đóng");
        }
        return ++generation;
    }

    synchronized boolean applyIfCurrent(long expected, Result result) {
        if (closed || generation != expected) {
            return false;
        }
        current = result;
        return true;
    }

    synchronized void close() {
        closed = true;
        generation++;
    }
}
~~~

Khi callback hoàn tất:

~~~java
long expectedGeneration = viewState.beginLoad();

loadAsync().whenComplete((result, failure) -> {
    if (failure != null) {
        return;
    }
    viewState.applyIfCurrent(expectedGeneration, result);
});
~~~

Việc kiểm tra generation và cập nhật state nằm trong cùng synchronized method, nên close hoặc generation mới không thể xen giữa hai bước. Critical section chỉ cập nhật state trong bộ nhớ; không thực hiện I/O, chờ queue hoặc gọi callback bên ngoài lock.

Generation check bảo vệ tính hợp lệ của kết quả, nhưng không giữ resource sống. Nếu callback cần dùng resource, vẫn phải có lease. Nếu callback chỉ dùng immutable result, generation check có thể đủ để ngăn side effect lỗi thời.

## 9. Không để callback đóng tài nguyên của owner

Callback thường được đăng ký trong một component nhưng thực thi ở thread khác và thời điểm khác. Nếu callback gọi `close()` trên resource dùng chung, nó có thể đóng tài nguyên mà request khác vẫn đang dùng.

Các quy tắc:

- Owner tạo resource là nơi quyết định thời điểm close.
- Borrower release lease; không đóng resource gốc nếu không sở hữu.
- Ownership transfer phải rõ ràng, ví dụ API trả về stream mới và caller nhận trách nhiệm close.
- Callback chỉ nhận handle/lease giới hạn, không nhận quyền close toàn bộ pool/client.
- `close()` nên idempotent ở cấp owner nếu nhiều đường shutdown có thể gọi.
- Không giữ raw resource reference sau khi lease hết hạn.

Ví dụ: repository nhận `DataSource` do application container sở hữu. Repository chỉ mở và đóng từng `Connection`; không gọi `dataSource.close()` khi một request hoàn tất. Ngược lại, nếu task tự tạo một file stream riêng cho task đó, task có thể sở hữu và đóng stream trong try-with-resources.

## 10. Xử lý callback đã được xếp lịch khi owner đóng

Một callback có thể đã nằm trong queue của executor khi owner chuyển sang `CLOSING`. Có ba cách:

1. **Hủy trước khi chạy:** nếu callback chưa bắt đầu và Future/handle hỗ trợ cancellation, hủy nó; vẫn xác minh cleanup của tác vụ gốc.
2. **Chạy nhưng no-op:** callback kiểm tra owner state/generation và thoát ngay nếu đã đóng hoặc lỗi thời.
3. **Hoàn tất bằng dữ liệu độc lập:** nếu callback chỉ cần immutable result, cho phép callback chạy nhưng không cho truy cập resource đã đóng.

Không nên dựa vào việc shutdown executor sẽ tự xóa mọi callback hoặc đảm bảo callback đang chạy đã dừng. `shutdown()` thường cho phép task đã submit tiếp tục; `shutdownNow()` chỉ yêu cầu interrupt và trả về task chưa bắt đầu, không thể buộc task bỏ qua interrupt phải dừng.

Nếu callback executor bị shutdown và từ chối callback, cần xử lý `RejectedExecutionException`. Nếu callback đang giữ lease, đường từ chối phải release lease đúng một lần. Nếu callback chỉ giữ immutable data, có thể ghi nhận kết quả bị bỏ mà không ảnh hưởng resource.

## 11. Callback và response body/stream

Một tình huống tinh vi là future hoàn tất khi response headers đã sẵn sàng, nhưng body stream vẫn còn phải được đọc. Nếu owner đóng response body hoặc connection ngay khi future complete, callback xử lý body sẽ gặp lỗi.

Với stream/body:

- Xác định API báo completion ở giai đoạn headers, body hay toàn bộ body.
- Nếu response chứa stream, giữ lease cho đến khi stream được consume/close.
- Đọc body theo giới hạn kích thước hoặc streaming; không materialize vô hạn vào heap.
- Đóng stream/body trong try-with-resources.
- Nếu callback chỉ cần dữ liệu đã decode, tạo immutable result rồi release stream lease trước khi dispatch callback.

Tương tự, `ByteBuffer` có thể là view trên vùng memory do pool quản lý. Không trả buffer về pool trong khi callback hoặc I/O vẫn đang đọc nó. Dùng reference count/lease của allocator và release đúng một lần.

## 12. Race giữa cancel, callback và close

Các sự kiện có thể xảy ra đồng thời:

- Owner gọi cancel.
- Worker hoàn tất I/O.
- Callback được đưa vào executor.
- Owner bắt đầu close resource.
- Callback kiểm tra generation.

Không thể giải quyết race chỉ bằng một boolean không có giao thức đồng bộ. Cần xác định điểm tuyến tính hóa (linearization point) cho các chuyển trạng thái:

- `OPEN -> CLOSING`: từ thời điểm này không nhận borrower mới.
- `ACTIVE -> CANCEL_REQUESTED`: từ thời điểm này worker phải dừng ở điểm an toàn.
- `LEASED -> RELEASED`: từ thời điểm này borrower không được dùng resource nữa.
- `CURRENT -> SUPERSEDED`: từ thời điểm này callback cũ không được publish state.

Atomic variable, lock hoặc state machine cần bảo đảm các chuyển trạng thái hợp lệ và cleanup chỉ chạy một lần. Không gọi `resource.close()` trong critical section quản lý trạng thái nếu close có thể block hoặc gọi callback ngược.

### 12.1. Quy tắc giải quyết race

1. Acquire lease và kiểm tra state owner trong cùng một vùng đồng bộ.
2. Khi owner đóng, đổi state trước rồi mới cancel task.
3. Callback kiểm tra cancellation/generation trước side effect.
4. Lease chỉ release sau khi thao tác cuối cùng dùng resource kết thúc.
5. Cleanup dùng cờ atomic hoặc state machine để chỉ chạy một lần.
6. Không giữ lock trong lúc chờ termination hoặc gọi API I/O.

Thứ tự cụ thể có thể khác theo API, nhưng phải bảo đảm không có khoảng thời gian mà owner tin resource đã hết borrower trong khi callback vẫn có thể truy cập nó.

## 13. Timeout và shutdown có giới hạn

Owner không nên chờ callback vô thời hạn khi shutdown. Dùng một deadline chung:

1. Chuyển owner sang `CLOSING` để chặn lease mới.
2. Gửi cancellation tới task con.
3. Chờ task termination trong thời gian còn lại.
4. Nếu task kết thúc, lease được release và resource đóng.
5. Nếu hết deadline, ghi nhận borrower còn hoạt động và áp dụng chính sách abort/force-close được API hỗ trợ.
6. Báo trạng thái shutdown chưa sạch nếu resource vẫn còn được sử dụng hoặc close thất bại.

Không giả vờ shutdown thành công khi task vẫn giữ resource. Đóng cưỡng bức có thể là chính sách hợp lệ cho socket/channel cụ thể để đánh thức I/O, nhưng phải xác minh API đảm bảo điều gì xảy ra với thao tác đang chạy và không áp dụng chung cho mọi resource.

Metric hữu ích:

- Số lease đang mở và tuổi lease lớn nhất.
- Số task active/cancel requested/terminated.
- Thời gian từ cancel request đến termination.
- Số callback bị bỏ vì owner đóng hoặc generation cũ.
- Số lần close thất bại và thời gian close.
- Số resource còn sống sau shutdown deadline.

## 14. Các mẫu code nên dùng

### 14.1. try-with-resources cho resource do task sở hữu

~~~java
executor.submit(() -> {
    try (InputStream input = Files.newInputStream(path)) {
        return parse(input);
    }
});
~~~

Task tạo stream và tự sở hữu nó; stream được đóng khi task hoàn tất hoặc ném exception. Nếu owner bên ngoài cần hủy task, vẫn phải kiểm tra API đọc có phản ứng với interrupt/close hay không.

### 14.2. Borrow resource dùng chung qua lease

~~~java
Lease<SharedChannel> lease = channelGate.acquire();
if (lease == null) {
    throw new IllegalStateException("Channel đang đóng");
}

try (lease) {
    lease.value().write(message);
}
~~~

Owner có thể gọi `beginClose()` bất kỳ lúc nào. Channel chỉ được đóng khi borrower cuối cùng release. Lease không thay thế việc đồng bộ các write nếu channel không hỗ trợ concurrent writes.

### 14.3. Callback chỉ publish khi còn đúng generation

~~~java
long generation = state.beginLoad();

loadAsync().whenComplete((result, failure) -> {
    if (failure != null) {
        state.recordFailureIfCurrent(generation, failure);
        return;
    }
    state.applyIfCurrent(generation, result);
});
~~~

Các method `recordFailureIfCurrent` và `applyIfCurrent` cần kiểm tra generation/closed state và cập nhật state nguyên tử. Không gọi network hoặc database trong method đồng bộ này.

### 14.4. Cleanup callback bằng finally

~~~java
CompletionStage<Result> stage = startOperation();

stage.whenComplete((result, failure) -> {
    try {
        if (failure == null && token.isActive()) {
            handleResult(result);
        }
    } finally {
        releaseOperationOwnership();
    }
});
~~~

Mẫu này chỉ đúng nếu completion của `stage` là termination signal đáng tin cậy cho operation và callback là nơi duy nhất sở hữu cleanup. Nếu cancellation có thể hoàn tất stage trước khi underlying operation ngừng dùng resource, cleanup phải chuyển sang termination hook của operation gốc.

## 15. Những lỗi thường gặp

1. **Đóng resource ngay khi gọi cancel:** task có thể vẫn đang chạy.
2. **Coi CompletableFuture.cancel(true) là interrupt:** tham số này không dừng thread thực thi theo cách đó.
3. **Release lease khi future wrapper cancelled:** underlying I/O có thể vẫn dùng resource.
4. **Callback giữ raw resource reference:** owner không biết borrower còn hoạt động.
5. **Task con đóng shared client/pool:** phá resource của các request khác.
6. **Không kiểm tra generation:** kết quả cũ ghi đè state mới.
7. **Kiểm tra cancelled rồi làm side effect không nguyên tử:** cancellation có thể xen vào giữa check và update.
8. **Giữ connection/stream sau khi task kết thúc:** resource leak và pool exhaustion.
9. **Đóng buffer trước khi callback/I/O hoàn tất:** use-after-release hoặc dữ liệu bị ghi đè.
10. **Dùng ThreadLocal giữ resource:** lifetime khó quan sát và cleanup không rõ.
11. **Tin rằng shutdownNow dừng mọi task:** task có thể bỏ qua interrupt.
12. **Chờ cleanup vô hạn:** shutdown bị treo khi borrower không kết thúc.
13. **Không xử lý executor rejection:** lease hoặc permit bị rò rỉ khi callback không được chạy.
14. **Gọi close dưới lock quản lý:** dễ tạo lock contention hoặc callback re-entry.

## 16. Quy trình điều tra callback dùng resource đã đóng

1. Xác định resource cụ thể và owner tạo/đóng nó.
2. Tìm mọi borrower/callback giữ reference tới resource.
3. Ghi lại thời điểm acquire, cancel request, task termination, callback dispatch và close.
4. Xác minh cancellation API có thực sự dừng operation hay chỉ đổi trạng thái future.
5. Kiểm tra callback có thể chạy sau khi owner chuyển sang `CLOSING` không.
6. Kiểm tra stream/body/buffer đã được consume/release trước close chưa.
7. Dựng timeline hoặc wait-for/lifetime graph để thấy thứ tự race.
8. Thêm lease hoặc operation handle để kéo dài lifetime đúng phạm vi.
9. Thêm generation check để ngăn callback cũ publish state.
10. Bảo đảm cleanup idempotent và chạy trong mọi đường success/failure/rejection/cancel.
11. Thêm timeout cho operation và shutdown.
12. Reproduce với callback delay, cancellation đồng thời và executor shutdown.
13. Xác minh không có callback dùng resource sau close, lease không bị rò rỉ và owner cuối cùng đóng đúng một lần.

## 17. Checklist thiết kế ownership bất đồng bộ

- Resource có một owner rõ ràng và tài liệu hóa quyền close/release.
- Borrower chỉ nhận lease/handle trong phạm vi lifetime được cấp.
- Owner chuyển `OPEN -> CLOSING` trước khi ngừng nhận borrower mới.
- Lease được release đúng một lần sau khi operation thật sự ngừng dùng resource.
- Cancellation được truyền tới task con và API I/O có timeout/abort phù hợp.
- Không dùng trạng thái cancelled của wrapper future làm bằng chứng termination nếu API không bảo đảm.
- Callback kiểm tra generation/owner state trước khi publish side effect.
- Kết quả chuyển qua callback là immutable và độc lập với resource đã đóng khi có thể.
- Response body, stream, connection, buffer và file handle được đóng/release đúng owner.
- Executor rejection, callback exception và shutdown đều có cleanup.
- Close không chạy bên trong lock quản lý lifecycle.
- Có metric lease age, active task, cancel-to-termination và close failure.
- Shutdown có deadline và báo rõ resource/task chưa kết thúc.
- Load/concurrency test bao gồm cancel/close race và callback đến muộn.

Callback đến muộn là vấn đề phối hợp lifetime giữa owner, borrower và scheduler. Khi ownership được xác định rõ, tác vụ mượn resource qua lease, cancellation được xem là yêu cầu cho đến khi termination được xác nhận, và callback kiểm tra generation trước side effect, ứng dụng có thể đóng tài nguyên đúng thời điểm mà không tạo use-after-close, leak hoặc cập nhật trạng thái lỗi thời.
