# Tránh trả trùng, mất lượt trả và giữ tài nguyên trong callback

Pool tài nguyên ngoài JDBC thường cho phép nhiều tác vụ mượn rồi trả lại một đối tượng có chi phí tạo cao hoặc có giới hạn: buffer, client, channel, session, native handle, worker hoặc resource wrapper. Pool giúp tái sử dụng và giới hạn số tài nguyên vật lý, nhưng chỉ hoạt động đúng khi mỗi lần mượn có một owner và đúng một lần kết thúc ownership.

Ba lỗi lifecycle dễ làm pool mất tính đúng đắn là **trả trùng**, **mất lượt trả** và **giữ resource trong callback quá lâu**. Trả trùng có thể khiến cùng một resource xuất hiện hai lần trong idle queue và được hai borrower dùng đồng thời. Mất lượt trả làm resource không quay về pool, khiến capacity giảm dần rồi pool cạn. Callback giữ resource hoặc giữ lease qua công việc bất đồng bộ có thể chiếm slot trong khi tác vụ thực tế đã kết thúc, hoặc tạo race giữa callback và cleanup.

Bài học này xây dựng mô hình ownership cho pooled resource, giải thích state machine của một lease, cách thiết kế API mượn/trả an toàn, cách xử lý callback đồng bộ và bất đồng bộ, cancellation, timeout, lỗi reset/validation và shutdown. Trọng tâm là bảo đảm resource được trả hoặc loại bỏ đúng một lần, đúng owner và đúng thời điểm.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt resource vật lý, pool entry, borrower và lease.
- Giải thích hậu quả của double return, lost return và callback giữ resource.
- Thiết kế state machine cho một lần borrow.
- Dùng try-with-resources để bảo đảm trả lease trong mọi đường thoát.
- Bảo vệ thao tác release bằng identity/token và chuyển trạng thái nguyên tử.
- Phân biệt return, reset, validate và discard.
- Xử lý exception trong callback mà không làm mất lượt trả.
- Quản lý callback bất đồng bộ, cancellation và timeout.
- Ngăn callback giữ resource sau khi ownership đã kết thúc.
- Xử lý race giữa return, invalidation và pool shutdown.
- Theo dõi borrowed, idle, pending, discarded và lease age.
- Viết kiểm thử phát hiện trả trùng, mất lượt trả và giữ resource quá lâu.

## 1. Pool quản lý resource và lượt mượn

Một pool thường giữ một tập resource vật lý đã được tạo sẵn hoặc tạo theo nhu cầu. Khi borrower cần dùng, pool cấp một resource đang idle hoặc tạo mới nếu còn capacity. Khi borrower hoàn tất, resource được trả về để pool kiểm tra và tái sử dụng.

Các thành phần:

| Thành phần | Vai trò |
|---|---|
| Physical resource | Đối tượng/tài nguyên thực tế, ví dụ buffer, channel, client hoặc native handle |
| Pool entry | Record nội bộ của pool theo dõi resource và trạng thái |
| Borrower | Tác vụ hoặc component đang sử dụng resource |
| Lease/borrow handle | Quyền sử dụng resource trong một khoảng thời gian |
| Idle queue | Các entry đã được trả và sẵn sàng cấp lại |
| Borrowed set | Các entry đang có borrower sở hữu |
| Factory | Tạo resource mới |
| Validator | Kiểm tra resource có còn dùng được không |
| Reset/Passivator | Đưa resource về trạng thái sạch trước khi tái sử dụng |
| Destroyer | Đóng hoặc giải phóng resource không thể tái sử dụng |

Một resource có thể tồn tại lâu hơn một borrower. Lease là quyền sử dụng tạm thời; nó không đồng nghĩa borrower sở hữu resource vật lý vĩnh viễn.

### Resource và lease không phải một

Một API pool có thể trả thẳng resource:

~~~java
Resource resource = pool.borrow();
try {
    use(resource);
} finally {
    pool.release(resource);
}
~~~

Cách này đơn giản nhưng có rủi ro:

- Caller quên release.
- Hai nhánh cùng gọi release.
- Caller release resource không phải của pool.
- Resource được release rồi nhưng callback vẫn giữ reference.
- Resource bị mượn lại trong khi borrower cũ vẫn dùng.
- Hai lần borrow trả về cùng một reference nếu pool bị double return.

Một lease wrapper có thể làm ownership rõ hơn:

~~~java
try (Lease<Resource> lease = pool.acquire()) {
    use(lease.value());
}
~~~

Khi lease đóng, quyền sử dụng kết thúc và pool xử lý return hoặc discard. Lease không nên cho phép caller đóng trực tiếp physical resource nếu pool còn chịu trách nhiệm quản lý lifecycle.

## 2. Ba lỗi lifecycle thường gặp

### Trả trùng (double return)

Một borrower gọi release hai lần cho cùng một lượt mượn, hoặc hai callback cùng nghĩ mình là owner và cùng trả.

Hậu quả có thể gồm:

- Cùng resource được thêm hai lần vào idle queue.
- Hai borrower khác nhau nhận cùng một resource đang được sử dụng.
- Pool count lớn hơn số resource vật lý thực tế.
- Resource bị reset trong lúc borrower khác đang dùng.
- Resource bị đóng khi đã được cấp cho borrower mới.
- Thống kê borrowed/idle sai và pool vượt capacity.

Ví dụ:

~~~java
Resource resource = pool.borrow();

try {
    use(resource);
} finally {
    pool.release(resource);
}

pool.release(resource); // Trả lần thứ hai
~~~

Lần release thứ hai không đại diện cho một lượt mượn mới. Pool cần phát hiện và từ chối hoặc ghi nhận lỗi này theo policy.

### Mất lượt trả (lost return)

Borrower lấy resource nhưng một đường code không trả lại:

~~~java
Resource resource = pool.borrow();

if (invalidInput()) {
    return; // Không release
}

use(resource);
pool.release(resource);
~~~

Hậu quả:

- Số borrowed tăng nhưng số idle không phục hồi.
- Pool capacity khả dụng giảm dần.
- Request sau phải chờ dù resource vật lý vẫn tồn tại.
- Pool có thể tạo thêm resource đến max rồi từ chối hoặc timeout.
- Thread/task chờ acquire tăng và kéo theo queue/memory tăng.

Exception, return sớm, timeout, cancellation và callback ném lỗi đều có thể tạo lost return nếu cleanup không nằm trong finally hoặc scope tự động.

### Giữ resource trong callback (retained lease)

Callback nhận resource rồi giữ reference hoặc khởi chạy tác vụ bất đồng bộ sử dụng resource sau khi callback đã kết thúc:

~~~java
pool.withResource(resource -> {
    executor.submit(() -> use(resource));
    return null;
});
~~~

Nếu withResource tự return resource ngay khi callback kết thúc, worker có thể tiếp tục dùng resource đã được cấp cho borrower khác. Nếu callback chờ worker hoàn tất, resource bị giữ trong suốt thời gian chờ và có thể chiếm pool slot lâu hơn dự kiến.

Vấn đề cốt lõi là lifetime của resource không còn khớp với lifetime của công việc sử dụng nó.

## 3. State machine của một lease

Một lease cần có trạng thái xác định. Mô hình tối giản:

~~~mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Borrowed: acquire
    Borrowed --> Returning: close / release
    Returning --> Idle: reset and validate pass
    Returning --> Destroyed: reset or validation fails
    Borrowed --> Invalid: invalidate
    Invalid --> Destroyed: lease ends, then destroy
    Idle --> Destroyed: pool shutdown
    Borrowed --> Returning: shutdown after borrower finishes
    Destroyed --> [*]
~~~

Ý nghĩa:

- **Idle:** resource nằm trong pool và chưa có borrower.
- **Borrowed:** một lease đang sở hữu quyền sử dụng.
- **Returning:** pool đang reset/validate trước khi tái sử dụng.
- **Invalid:** resource đã được đánh dấu không được cấp lại.
- **Destroyed:** resource đã được đóng hoặc giải phóng.

Một entry không được đồng thời ở Idle và Borrowed. Mỗi lần chuyển Idle → Borrowed phải tạo ra một lượt lease mới. Khi lease kết thúc, chỉ đúng lượt đó mới được chuyển sang Returning.

Invalid là dấu đánh dấu resource không được cấp cho borrower mới; nó không cho phép pool destroy vật lý khi borrower hiện tại vẫn đang dùng. Thông thường, owner kết thúc lease trước, sau đó pool mới destroy resource.

### Vì sao chỉ kiểm tra resource reference là chưa đủ?

Một pool có thể tái sử dụng cùng object reference qua nhiều lượt:

1. Borrower A nhận resource R ở lease 1.
2. A trả R.
3. Borrower B nhận R ở lease 2.
4. A gọi release(R) trễ lần nữa.

Nếu pool chỉ kiểm tra R đang có trong borrowed set, lần release trễ của A có thể vô tình trả resource mà B đang sở hữu. Vì vậy, pool cần phân biệt **lượt mượn** bằng lease/token/generation, không chỉ bằng identity của resource.

### Lease token và generation

Mỗi lần acquire có thể cấp một token duy nhất hoặc tăng generation counter:

~~~text
resource identity = R
lease generation  = 41
next lease        = 42
~~~

Release phải khớp cả resource entry và lease generation. Release của generation 41 sau khi generation 42 đã bắt đầu phải bị từ chối.

Token có thể là object lease riêng, UUID, counter hoặc record nội bộ. Không dùng equals() của resource làm bằng chứng ownership vì hai resource khác nhau có thể được coi là equal theo domain logic.

## 4. Bảo đảm release đúng một lần

Cách phổ biến là bọc lease trong một object AutoCloseable. close() dùng chuyển trạng thái nguyên tử để chỉ một caller thắng quyền kết thúc lease.

~~~java
final class Lease<T> implements AutoCloseable {
    private final T value;
    private final AtomicBoolean closed = new AtomicBoolean();
    private final Consumer<T> releaser;

    Lease(T value, Consumer<T> releaser) {
        this.value = value;
        this.releaser = releaser;
    }

    T value() {
        if (closed.get()) {
            throw new IllegalStateException("Lease is closed");
        }
        return value;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            releaser.accept(value);
        }
    }
}
~~~

Đây là skeleton minh họa. Pool production còn phải gắn token/generation với pool entry, xử lý exception từ reset/destroy, đảm bảo value() không race với close() và quy định rõ thread-safety của lease.

AtomicBoolean chỉ bảo vệ việc chuyển trạng thái đóng một lần; nó không làm resource bên trong thread-safe. Mẫu này phù hợp nhất khi lease có một owner và được dùng theo kiểu thread-confined. Nếu nhiều thread cùng đọc resource hoặc một thread có thể đóng trong lúc thread khác đang dùng, cần đồng bộ lifetime riêng. Kiểm tra closed trong value() cũng không ngăn được race xảy ra ngay sau khi method trả reference; không chia sẻ raw resource qua nhiều thread nếu contract không cho phép.

### Idempotent close không thay thế phát hiện double return

Có hai policy hợp lệ tùy API:

- **Strict:** lần close thứ hai ném exception hoặc ghi nhận lỗi để phát hiện bug.
- **Idempotent:** close lặp lại không làm thay đổi trạng thái và không gọi releaser lần nữa.

Idempotent close bảo vệ pool khỏi trả trùng vật lý, nhưng nếu mọi double close đều bị im lặng, bug ownership có thể bị che khuất. Có thể giữ hành vi idempotent cho API công khai nhưng tăng counter/log có rate limit khi close lặp lại.

Không để releaser.accept() chạy nhiều lần chỉ vì nhiều thread cùng gọi close. CAS bảo đảm chỉ một thread chuyển trạng thái từ open sang closed.

Nếu releaser ném exception, lease đã chuyển sang closed nên caller không được gọi close lần nữa để thử release lại. Pool phải tự bảo đảm accounting và chuyển entry sang trạng thái an toàn, thường là discard hoặc hoàn tất cleanup lỗi. Ghi nhận lỗi release riêng để không biến một lỗi reset thành lost return âm thầm.

### Release phải kiểm tra token ở pool

Lease wrapper chỉ bảo đảm một lần gọi releaser từ wrapper đó. Pool vẫn phải xác minh token đúng với borrower đang sở hữu entry:

~~~text
release(entry, leaseToken):
    lock pool state
    if entry.state != BORROWED:
        reject duplicate/invalid release
    if entry.currentToken != leaseToken:
        reject stale lease
    entry.state = RETURNING
    unlock pool state
    reset and validate resource
    lock pool state
    if pool closed or resource invalid:
        entry.state = DESTROYED
    else:
        entry.state = IDLE
        add entry once to idle queue
    unlock pool state
~~~

Đây là pseudocode. Không giữ lock pool trong khi gọi reset, validator hoặc destroyer nếu các thao tác đó có thể block; nhưng cần trạng thái Returning để entry không bị cấp lại trong lúc cleanup.

## 5. Dùng try-with-resources cho mọi lượt mượn

Khi lease implement AutoCloseable, try-with-resources là default:

~~~java
try (Lease<Buffer> lease = bufferPool.acquire()) {
    Buffer buffer = lease.value();
    encodeMessage(buffer, message);
    send(buffer);
}
~~~

Khi block kết thúc bình thường hoặc ném exception, lease.close() được gọi tự động.

Các đường thoát được bảo vệ:

- Return khỏi method.
- Break khỏi loop.
- Exception checked.
- RuntimeException.
- Error.
- Timeout được chuyển thành exception.
- Callback ném lỗi.

### Không chỉ đóng ở cuối đường thành công

Đoạn code dễ làm mất lượt trả:

~~~java
Buffer buffer = pool.acquire();
encode(buffer);
send(buffer);
pool.release(buffer);
~~~

Nếu encode hoặc send ném exception, release không chạy.

Cách tối thiểu:

~~~java
Buffer buffer = pool.acquire();
try {
    encode(buffer);
    send(buffer);
} finally {
    pool.release(buffer);
}
~~~

Lease AutoCloseable giúp thể hiện ownership tốt hơn và tránh lặp finally ở mọi caller.

### Không trả lease trước khi tác vụ sử dụng kết thúc

Đoạn code sai:

~~~java
try (Lease<Buffer> lease = pool.acquire()) {
    executor.submit(() -> encode(lease.value()));
}
~~~

Block đóng lease ngay sau khi submit. Worker có thể chạy sau đó và đọc resource đã được trả về pool.

Phải để scope bao trùm toàn bộ thời gian sử dụng, hoặc chuyển ownership lease cho worker một cách tường minh.

## 6. Callback đồng bộ: callback không được giữ resource

Một API callback có thể mượn resource, gọi callback và trả resource ngay khi callback hoàn tất:

~~~java
<T, R> R withResource(
        ResourcePool<T> pool,
        Function<T, R> callback) throws Exception {

    try (Lease<T> lease = pool.acquire()) {
        return callback.apply(lease.value());
    }
}
~~~

Contract của API này phải nói rõ:

- Callback được mượn resource trong thời gian gọi.
- Resource chỉ hợp lệ trong callback.
- Callback không được lưu reference để dùng sau khi return.
- Callback không được đóng physical resource do pool quản lý.
- Nếu callback cần bất đồng bộ, phải dùng API chuyển giao lease riêng.

### Không capture resource trong object sống lâu

Ví dụ:

~~~java
AtomicReference<Buffer> saved = new AtomicReference<>();

withResource(bufferPool, buffer -> {
    saved.set(buffer);
    return null;
});

// saved vẫn giữ reference, nhưng lease đã kết thúc.
useLater(saved.get());
~~~

Giữ Java reference không có nghĩa vẫn còn quyền sử dụng resource. Pool có thể đã reset và cấp buffer đó cho borrower khác.

Có thể trả dữ liệu độc lập từ callback, chẳng hạn byte array mới, immutable DTO hoặc kết quả đã parse. Không trả borrowed resource trừ khi API chuyển ownership một cách rõ ràng.

### Callback không nên block không giới hạn

Nếu callback thực hiện HTTP call, chờ queue, sleep hoặc đợi người dùng, resource bị giữ suốt thời gian đó. Pool có thể cạn dù CPU không cao.

Giữ callback ngắn và đặt deadline cho công việc cần resource. Nếu phải xử lý lâu, cân nhắc copy dữ liệu ra representation độc lập rồi trả lease trước khi thực hiện bước chậm.

## 7. Callback bất đồng bộ: ai sở hữu lease?

Callback bất đồng bộ thường khởi chạy công việc rồi trả về ngay. Có hai thiết kế:

1. Callback chỉ dùng resource trong thời gian callback; dữ liệu cần thiết được copy trước khi callback return.
2. Lease được chuyển ownership sang task bất đồng bộ và chỉ được đóng khi task hoàn tất.

Không được trộn hai contract này.

### Thiết kế A: callback chỉ mượn đồng bộ

~~~java
Result result = withResource(pool, resource -> {
    byte[] snapshot = resource.copyToByteArray();
    return executor.submit(() -> process(snapshot));
});
~~~

Resource được copy sang byte array độc lập trước khi callback kết thúc. Worker không còn phụ thuộc resource trong pool.

Cách này tăng copy/allocation và có thể không phù hợp payload lớn. Cần giới hạn kích thước snapshot.

### Thiết kế B: chuyển lease sang task

~~~java
Lease<Buffer> lease = pool.acquire();

try {
    Future<?> task = executor.submit(() -> {
        try (lease) {
            process(lease.value());
        }
    });
    return task;
} catch (RuntimeException | Error submissionFailure) {
    try {
        lease.close();
    } catch (RuntimeException | Error cleanupFailure) {
        submissionFailure.addSuppressed(cleanupFailure);
    }
    throw submissionFailure;
}
~~~

Ví dụ thể hiện ý tưởng ownership transfer: sau khi submit thành công, worker sở hữu lease và đóng nó khi kết thúc. Nếu submit thất bại, caller vẫn còn ownership và phải đóng.

Trong Java, lambda chỉ capture biến local final/effectively final. Ví dụ trên giả định lease không bị gán lại. Production code cần xử lý executor shutdown, task bị hủy trước khi bắt đầu và task bị remove khỏi queue; nếu task chưa chạy, finally trong worker sẽ không bao giờ chạy.

Cú pháp dùng biến resource đã khai báo bên ngoài trong try-with-resources yêu cầu Java 9 trở lên. Với JDK cũ hơn, dùng try/finally bên trong Runnable. Ví dụ này chỉ minh họa chuyển ownership khi submit thành công; wrapper task vẫn phải xử lý cancellation trước khi bắt đầu như phần tiếp theo.

### Task bị hủy trước khi bắt đầu

Đây là đường mất lượt trả thường bị bỏ sót:

1. Caller acquire lease.
2. Caller submit task và chuyển lease cho task.
3. Executor nhận task vào queue.
4. Future bị cancel trước khi worker chạy.
5. Runnable không được thực thi.
6. try-with-resources trong Runnable không chạy.
7. Lease bị giữ mãi.

Cần một cơ chế ownership có thể release cả khi task chưa bắt đầu, ví dụ wrapper task có trạng thái QUEUED/RUNNING/FINISHED/CANCELLED và một lần cleanup nguyên tử. Khi executor loại bỏ task khỏi queue, cancellation handler phải kết thúc lease nếu task chưa chuyển sang RUNNING.

Không gọi close từ cả caller và worker mà không có state/token chung; nếu không, double return vẫn có thể xảy ra.

## 8. Mô hình task ownership với trạng thái nguyên tử

Một wrapper task có thể đảm bảo chỉ một bên chịu trách nhiệm cleanup:

~~~java
enum TaskState {
    QUEUED, RUNNING, FINISHED, CANCELLED
}
~~~

Các chuyển trạng thái hợp lệ:

| Trạng thái hiện tại | Sự kiện | Trạng thái kế tiếp | Ai cleanup lease? |
|---|---|---|---|
| QUEUED | Worker bắt đầu | RUNNING | Worker |
| QUEUED | Cancel/remove trước khi chạy | CANCELLED | Canceller |
| RUNNING | Cancel được yêu cầu | RUNNING | Worker sau khi dừng |
| RUNNING | Task kết thúc | FINISHED | Worker |
| FINISHED | Cancel trễ | FINISHED | Không cleanup lần nữa |
| CANCELLED | Runnable chạy trễ do race | CANCELLED | Không dùng lease |

Chuyển trạng thái cần dùng CAS hoặc lock để không có hai owner cùng thắng. Nếu cancel xảy ra sau khi worker chuyển sang RUNNING, canceller chỉ yêu cầu dừng; worker phải đóng resource trong finally sau khi ngừng sử dụng.

Pseudocode:

~~~text
run():
    if CAS(QUEUED, RUNNING) fails:
        return
    try:
        use lease.resource
    finally:
        lease.close()
        state = FINISHED

cancelBeforeStart():
    if CAS(QUEUED, CANCELLED) succeeds:
        remove task from queue if possible
        lease.close()
    else if state == RUNNING:
        request interruption/cancellation
~~~

Nếu executor vẫn có thể chạy Runnable sau khi remove thất bại, Runnable phải kiểm tra state trước khi dùng resource. Lease.close() cần idempotent hoặc có token guard để cleanup không xảy ra hai lần.

## 9. Không giữ resource trong completion callback quá lâu

Một số API bất đồng bộ cho phép callback hoàn tất khi response headers đã đến nhưng body hoặc resource còn mở. Cần phân biệt completion của stage với completion của resource.

Ví dụ:

~~~java
future.thenApply(result -> {
    return process(result);
});
~~~

Nếu result chứa stream/channel/buffer được pool quản lý, stage hoàn tất không tự đóng resource. Callback có trách nhiệm consume/close hoặc chuyển ownership rõ ràng.

### Completion stage có thể chạy inline

Một số CompletionStage callback có thể chạy trên thread hoàn tất stage trước đó nếu dùng non-async method. Callback block có thể làm chậm thread I/O hoặc thread hoàn tất.

Dùng thenApplyAsync/whenCompleteAsync với executor phù hợp khi công việc block hoặc CPU-heavy. Nhưng executor async không tự giải quyết resource ownership; lease vẫn phải được giữ đến khi callback thực sự xong.

### Giữ lease đến khi stage hoàn tất

Một abstraction có thể gắn cleanup vào completion:

~~~java
Lease<Resource> lease = pool.acquire();

CompletableFuture<Result> work;
try {
    work = startAsync(lease.value());
} catch (RuntimeException failure) {
    lease.close();
    throw failure;
}

return work.whenComplete((result, failure) -> lease.close());
~~~

Cách này giữ lease đến khi stage hoàn tất. Cần xác nhận startAsync không giữ resource sau khi future báo complete. Nếu completion chỉ báo headers hoặc enqueue công việc khác, lease cần theo lifetime thật của resource.

Nếu caller cancel future, whenComplete thường được gọi khi future hoàn tất ở trạng thái cancelled; tuy nhiên, cancellation có thể không dừng operation nền. Không đóng lease trong khi operation vẫn đang dùng resource. Cancellation contract phải bảo đảm worker dừng trước khi cleanup, hoặc resource được chuyển sang một owner vẫn theo dõi operation.

Đoạn code cần import java.util.Objects. Nó giả định operation trả về một stage không null và stage chỉ hoàn tất sau khi mọi thao tác sử dụng resource đã kết thúc. Nếu không đáp ứng hai điều kiện này, dùng một task wrapper có ownership/cancellation state rõ ràng thay vì gắn cleanup trực tiếp vào stage.

## 10. Return, reset, validate và discard là bốn thao tác khác nhau

Trả resource không có nghĩa chỉ đưa reference vào idle queue. Pool thường phải chuẩn bị resource trước khi cấp lại.

| Thao tác | Mục đích | Ví dụ |
|---|---|---|
| Return | Kết thúc lease và bàn giao lại cho pool | lease.close() |
| Reset/passivate | Xóa state của borrower trước | Clear buffer, reset protocol state, xóa callback |
| Validate | Kiểm tra resource có còn dùng được | Kiểm tra channel/client/session |
| Discard/destroy | Loại resource khỏi pool và giải phóng vật lý | Close socket, free native memory |

Thứ tự thường gặp:

1. Lease chuyển sang Returning.
2. Pool ngừng cấp entry này.
3. Reset resource.
4. Validate resource.
5. Nếu pass và pool còn mở, đưa về Idle.
6. Nếu fail hoặc pool đã đóng, destroy resource.
7. Cập nhật metrics và release waiter phù hợp.

### Reset thất bại

Nếu reset ném exception hoặc không thể đưa resource về trạng thái sạch, không đưa nó vào idle queue. Đánh dấu invalid và destroy. Ghi nhận nguyên nhân để phát hiện lỗi lặp lại.

### Validation không thay thế reset

Một resource vẫn có thể hoạt động về kỹ thuật nhưng chứa state của borrower cũ. Ví dụ buffer còn dữ liệu cũ, client còn authentication context hoặc protocol channel còn message dang dở. Validation chỉ xác nhận resource còn dùng được; reset bảo đảm state không rò rỉ giữa borrowers.

### Discard không phải return bình thường

Nếu borrower làm hỏng resource hoặc phát hiện protocol state không an toàn, gọi invalidate/discard. Pool phải giảm tổng resource count và có thể tạo resource thay thế theo policy. Không đưa resource lỗi vào idle queue rồi hy vọng borrower sau phát hiện.

## 11. Phân biệt release và close vật lý

Với pooled resource, gọi lease.close() thường kết thúc quyền mượn và trả entry về pool. Nó không nhất thiết gọi resource.close() vật lý.

Ví dụ:

- Pooled byte buffer: reset position/limit rồi tái sử dụng.
- Pooled HTTP client: trả wrapper/permit về pool; client vật lý vẫn sống.
- Pooled channel: chỉ trả nếu protocol/session còn sạch và pool sở hữu channel.
- Native memory block: trả về allocator/cache; chỉ free vật lý khi pool discard hoặc shutdown.
- Worker/thread: trả worker về executor nếu executor quản lý pool; không tự terminate thread sau mỗi task.

Không cho caller nhầm lease.close() với resource.close(). API nên đặt tên và kiểu rõ ràng: Lease, BorrowedResource, invalidate() hoặc discard().

## 12. Race giữa return và pool shutdown

Pool có thể đóng trong lúc borrower vẫn đang giữ resource. Shutdown cần định nghĩa:

- Ngừng nhận acquire mới.
- Đánh dấu pool là closing/closed.
- Xử lý waiter đang chờ.
- Resource idle được destroy.
- Resource borrowed được destroy khi borrower trả về, hoặc chờ grace period rồi yêu cầu cancellation.
- Return sau khi pool closed không được đưa resource trở lại idle.
- Mỗi physical resource chỉ destroy một lần.

### Quy trình shutdown

~~~mermaid
flowchart TD
    A[Pool OPEN] --> B[Mark CLOSING]
    B --> C[Reject new acquire]
    C --> D[Destroy idle resources]
    D --> E[Wait for borrowed leases]
    E --> F{Grace deadline reached?}
    F -- No --> G[Lease returned]
    G --> H[Destroy returned resource]
    H --> I{Borrowed count is zero?}
    I -- No --> E
    I -- Yes --> J[Pool CLOSED]
    F -- Yes --> K[Request cancellation / report outstanding leases]
    K --> L[Destroy when safe or escalate by contract]
    L --> J
~~~

Không destroy physical resource ngay khi borrower vẫn đang dùng nếu thao tác đó có thể gây use-after-close hoặc native memory corruption. Pool cần chờ owner kết thúc hoặc dùng cancellation protocol được resource hỗ trợ.

### Return đến sau shutdown

Một lease được acquire trước shutdown nhưng close sau khi pool chuyển CLOSING phải được chấp nhận như thao tác kết thúc ownership; resource được destroy thay vì tái nhập idle queue.

Đây không phải double return. Đây là release hợp lệ của một lease còn outstanding.

## 13. Timeout và cancellation khi acquire

Acquire thường có thể chờ nếu không còn resource idle và pool đã đạt max capacity.

API nên hỗ trợ timeout hoặc deadline:

~~~java
try (Lease<Resource> lease =
         pool.acquire(Duration.ofMillis(200))) {
    use(lease.value());
}
~~~

Nếu timeout:

- Không tạo lease giả.
- Không tăng borrowed count.
- Waiter được gỡ khỏi queue.
- Không để callback hoặc waiter giữ reference đến resource đã được cấp cho request khác.
- Ghi nhận acquisition timeout.

### Fairness và queue

Pool có thể dùng FIFO hoặc policy khác cho waiter. Queue không giới hạn có thể làm heap tăng và request hết deadline trước khi được cấp resource.

Đặt:

- Max pending borrowers.
- Acquire timeout.
- Request deadline.
- Cancellation khi caller không còn chờ.
- Fairness policy nếu cần.
- Metrics queue depth và wait duration.

Nếu caller cancel trong lúc acquire đang chờ, waiter phải được gỡ hoặc đánh dấu cancelled để resource được cấp cho waiter tiếp theo. Race giữa cấp resource và cancel cần state transition nguyên tử; nếu resource đã được cấp, bên thắng phải đóng lease ngay nếu caller không còn nhận nó.

## 14. Callback ném exception và cleanup failure

Callback có thể ném exception sau khi đã thay đổi state resource:

~~~java
withResource(pool, resource -> {
    resource.beginOperation();
    throw new IllegalStateException("processing failed");
});
~~~

Pool phải reset hoặc discard resource theo state hiện tại. Không giả định mọi resource đều có thể reset sau mọi exception.

Một policy:

- Exception nghiệp vụ nhưng resource state sạch: reset rồi return.
- Timeout/cancel giữa protocol exchange: có thể phải discard.
- IOException/network reset: validate hoặc discard.
- Native resource corruption: destroy.
- Reset failure: destroy và báo lỗi.

### Exception trong releaser

Nếu close() gọi reset rồi reset ném lỗi, không để entry ở Returning mãi. Pool phải chuyển entry sang Destroyed hoặc trạng thái lỗi, cập nhật counters và giải phóng capacity theo policy.

Không nuốt lỗi reset/destroy hoàn toàn. Có thể giữ exception chính của callback và gắn lỗi cleanup bằng suppressed exception, tương tự try-with-resources.

### Tránh callback cleanup gọi lại release

Nếu pool gọi callback onReturn(resource) để reset resource, callback đó không được tự gọi pool.release(resource) lần nữa. Chỉ pool lifecycle owner mới điều khiển transition Returning → Idle/Destroyed.

## 15. Resource bị giữ bởi callback và closure

Một callback có thể vô tình giữ resource qua:

- Field của object sống lâu.
- Static cache.
- Lambda được lưu vào event listener.
- CompletionStage chưa hoàn tất.
- Scheduled task.
- Queue hoặc retry buffer.
- Reactive subscription.
- ThreadLocal.
- Logging context hoặc tracing baggage.
- Callback đăng ký vào resource rồi không deregister.

Ví dụ listener giữ resource:

~~~java
resource.onComplete(() -> process(resource));
~~~

Nếu resource được return trước khi callback chạy, callback giữ reference đến resource đã được pool cấp cho borrower khác.

Giải pháp:

- Callback phải hoàn tất trước khi release.
- Hoặc callback được cấp lease riêng và lease chỉ đóng sau callback.
- Hủy/deregister listener khi kết thúc.
- Không capture borrowed resource vào closure tồn tại lâu hơn lease.
- Capture immutable data cần thiết thay vì resource.
- Dùng bounded queue và timeout cho task giữ resource.

### ThreadLocal

Đặt resource vào ThreadLocal để tiện truy cập có thể tạo retention nếu không gọi remove() ở cuối scope. Thread pool tái sử dụng thread nên ThreadLocal có thể sống qua nhiều request.

Nếu cần ThreadLocal, xóa trong finally và không để resource pooled được dùng bởi request sau.

## 16. Không trả resource trong khi callback còn chạy

Một callback có thể được gọi trên nhiều thread hoặc reentrant tùy framework. Nếu hai callback cùng dùng một resource, pool phải bảo đảm họ có hai lease riêng hoặc API phải serialize rõ ràng.

Không chia sẻ cùng một lease cho nhiều consumer nếu lease không hỗ trợ concurrency. Atomic close chỉ bảo vệ release một lần; nó không làm resource thread-safe.

### Callback reentrant

Nếu callback mượn cùng pool lần nữa trong khi giữ lease trước, có thể xảy ra deadlock khi pool max size nhỏ:

1. Pool có max size 1.
2. Callback A giữ resource duy nhất.
3. A gọi callback B và B acquire cùng pool.
4. B chờ resource.
5. A không thể kết thúc để trả resource vì đang chờ B.

Đây là pool starvation do nested borrow. Tránh nested acquire cùng pool, truyền resource/lease hiện có khi contract cho phép, hoặc thiết kế capacity và API tránh reentrancy. Không tăng max size một cách tùy tiện nếu nested call có thể đệ quy sâu.

## 17. Ví dụ: callback synchronous có timeout và return an toàn

Một abstraction minh họa:

~~~java
<T, R> R withResource(
        ResourcePool<T> pool,
        Duration acquireTimeout,
        Function<T, R> callback) throws Exception {

    try (Lease<T> lease = pool.acquire(acquireTimeout)) {
        return callback.apply(lease.value());
    }
}
~~~

Contract cần ghi rõ callback đồng bộ:

- Callback chỉ sử dụng resource trong thời gian apply.
- Callback không giữ resource hoặc truyền sang task khác.
- Lease đóng sau khi callback return hoặc ném exception.
- Resource được reset/validate trước khi tái sử dụng.
- Nếu callback làm resource không an toàn, nó gọi lease.invalidate() hoặc báo pool discard theo API.
- Acquire timeout không đồng nghĩa timeout cho callback; callback cần deadline riêng.

Nếu callback có thể block, caller nên truyền deadline/cancellation token hoặc dùng API async có ownership rõ ràng.

## 18. Ví dụ: lease bất đồng bộ với completion và cancellation

Mẫu khái quát khi stage thực sự đại diện cho toàn bộ thời gian dùng resource:

~~~java
<T, R> CompletableFuture<R> withResourceAsync(
        ResourcePool<T> pool,
        Function<T, CompletableFuture<R>> operation) {

    Lease<T> lease = pool.acquire();

    CompletableFuture<R> stage;
    try {
        stage = Objects.requireNonNull(
            operation.apply(lease.value()),
            "operation returned null"
        );
    } catch (RuntimeException | Error failure) {
        try {
            lease.close();
        } catch (RuntimeException | Error cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }

    return stage.whenComplete((value, failure) -> lease.close());
}
~~~

Ví dụ cần import java.util.Objects, java.util.concurrent.CompletableFuture và java.util.function.Function.

Đây là abstraction minh họa và cần điều chỉnh theo contract thực tế:

- Nếu operation.apply() ném lỗi trước khi trả stage, lease được đóng.
- Nếu stage hoàn tất, lease được đóng.
- Nếu stage bị cancel và operation thực sự dừng dùng resource, lease được đóng.
- Nếu cancel chỉ đổi trạng thái Future nhưng I/O/worker nền vẫn chạy, không được đóng lease ngay; phải đợi operation thực tế dừng hoặc chuyển cleanup cho owner của worker.
- Nếu stage hoàn tất trước khi operation nền kết thúc, stage không đại diện đúng lifetime và API này không an toàn.

Không dùng whenComplete như bằng chứng rằng mọi native I/O đã dừng. Cancellation contract của thư viện resource phải được kiểm tra.

## 19. Metrics cho double return, lost return và retained lease

Một dashboard pool nên theo dõi:

| Metric | Ý nghĩa | Tín hiệu cần chú ý |
|---|---|---|
| total resources | Tổng resource vật lý | Vượt max hoặc giảm bất thường |
| idle resources | Resource sẵn sàng cấp | Về 0 kéo dài |
| borrowed resources | Resource đang có lease | Tăng nhưng không giảm |
| pending acquire | Số borrower đang chờ | Tăng liên tục |
| acquire wait duration | Thời gian chờ resource | p95/p99 tăng |
| lease age | Tuổi của lease đang mở | Một số lease vượt ngưỡng |
| return count | Số lần return hợp lệ | Không cân bằng với acquire |
| duplicate return count | Release trùng/stale token | Lớn hơn 0 |
| invalidation/discard count | Resource bị loại | Tăng đột biến |
| reset/validation failure | Resource không thể tái sử dụng | Tăng liên tục |
| pool exhaustion/timeout | Acquire không thành công | Request lỗi hoặc queue tăng |
| shutdown outstanding leases | Lease chưa đóng khi shutdown | Cleanup kéo dài |

### Cân bằng acquire và release

Trong một khoảng thời gian, có thể kiểm tra:

~~~text
borrowed_end
  = borrowed_start
  + successful_acquire
  - completed_release
  - completed_discard
~~~

Công thức là mô hình accounting; định nghĩa metric phải thống nhất việc discard có kết thúc lease hay không. Double return không được trừ borrowed count lần thứ hai.

Nếu acquired count tăng đều nhưng release count thấp hơn và borrowed gauge tăng, có thể có lost return hoặc lease còn chạy lâu. Nếu count cân bằng nhưng pending vẫn tăng, bottleneck có thể do reset chậm, resource creation chậm hoặc capacity quá thấp.

### Lease age histogram

Theo dõi tuổi lease giúp tìm callback giữ resource lâu. Có thể gắn operation name hoặc pool name ổn định. Không gắn resource ID, user ID hoặc request ID làm label metric có cardinality cao.

## 20. Logging và tracing theo lease

Khi acquire, ghi nhận:

- Pool name.
- Lease token/generation.
- Operation name.
- Thời điểm acquire.
- Thread/task owner.
- Deadline nếu có.

Khi release/discard, ghi:

- Lease token.
- Duration.
- Return hay discard.
- Reset/validation outcome.
- Lý do invalidation.
- Caller/task completion state.

Không log payload, credential, token bí mật hoặc nội dung buffer nhạy cảm.

Để tránh log quá nhiều, chỉ log lease vượt ngưỡng, duplicate return, reset failure và acquire timeout; có sampling/rate limit cho sự kiện thường xuyên.

## 21. Kiểm thử các lỗi ownership

### Test trả trùng

1. Acquire lease.
2. Gọi close hai lần hoặc gọi release bằng token cũ.
3. Xác nhận physical resource chỉ được đưa vào idle queue một lần.
4. Xác nhận duplicate metric/log được ghi.
5. Acquire hai lease khác nhau và chứng minh chúng không nhận cùng entry đồng thời.

### Test mất lượt trả

Tạo các đường:

- Callback return sớm.
- Callback ném exception.
- Mapping ném RuntimeException.
- Acquire thành công rồi submit task thất bại.
- Task bị cancel trước khi bắt đầu.
- Executor shutdown khi task còn trong queue.
- Timeout trong lúc resource đang được dùng.
- Reset ném exception.

Sau mỗi test, xác nhận borrowed count trở về baseline hoặc resource bị discard và capacity accounting đúng.

### Test callback giữ resource

1. Callback capture resource vào closure.
2. Callback hoàn tất và lease đóng.
3. Borrower khác nhận resource.
4. Thử chạy closure cũ.
5. Xác nhận API không cho dùng lease đã đóng hoặc test phát hiện misuse.

Không thể luôn ngăn Java code giữ raw object reference. Thiết kế lease API nên buộc caller truy cập resource qua lease.value() có kiểm tra trạng thái và documentation cấm lưu reference. Với resource có thể được cấp lại, cần xem xét generation wrapper hoặc facade vô hiệu hóa sau close.

### Test shutdown race

- Acquire nhiều lease.
- Bắt đầu pool shutdown.
- Trả lease trong lúc pool đang CLOSING.
- Xác nhận resource trả về bị destroy, không vào idle queue.
- Xác nhận destroy không chạy hai lần.
- Xác nhận acquire mới bị từ chối.
- Xác nhận shutdown report các lease chưa hoàn tất sau grace deadline.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Release ở cuối đường thành công | Exception làm mất lượt trả | try-with-resources/finally |
| Gọi release từ nhiều callback | Double return | Một owner và token/generation |
| Chỉ kiểm tra resource identity | Release trễ của borrower cũ trả nhầm lease mới | Kiểm tra lease token |
| Im lặng bỏ qua mọi double close | Che bug ownership | Counter/log hoặc strict mode |
| Callback giữ raw resource sau return | Use-after-return và race | Không capture; copy dữ liệu hoặc chuyển lease |
| Submit task rồi đóng lease ngay | Worker dùng resource đã tái cấp | Giữ lease đến task completion |
| Task bị cancel trước khi chạy | Cleanup trong Runnable không được gọi | Canceller cleanup khi task còn QUEUED |
| Cancel Future được coi là worker đã dừng | Đóng resource khi I/O còn chạy | Chờ operation thực tế dừng |
| Reset lỗi nhưng vẫn enqueue | Borrower sau nhận resource bẩn | Discard |
| Validate nhưng không reset | State borrower cũ rò sang borrower mới | Reset và validate theo contract |
| Destroy khi borrower còn dùng | Use-after-close/native corruption | Chờ ownership kết thúc |
| Return sau pool shutdown vào idle | Resource sống sót ngoài pool | Destroy khi pool CLOSING/CLOSED |
| Callback block lâu | Pool starvation | Deadline, page/copy, bounded work |
| Nested acquire cùng pool | Deadlock khi capacity nhỏ | Tránh reentrancy hoặc thiết kế rõ |
| Queue acquire không giới hạn | Heap và latency tăng | Bounded waiters và timeout |
| Dùng resource pool như thread-safe object | Nhiều borrower cùng mutate một resource | Lease độc quyền hoặc resource concurrency contract |

## 23. Checklist code review

- [ ] Mỗi lần acquire tạo một lease/token riêng.
- [ ] Có một owner chịu trách nhiệm kết thúc lease.
- [ ] Lease được đóng đúng một lần.
- [ ] Pool kiểm tra token/generation, không chỉ resource identity.
- [ ] try-with-resources bao trùm toàn bộ lifetime sử dụng.
- [ ] Không return resource chỉ ở cuối đường thành công.
- [ ] Callback đồng bộ không giữ resource sau khi return.
- [ ] Callback bất đồng bộ chuyển ownership tường minh.
- [ ] Task bị cancel trước khi chạy vẫn cleanup lease.
- [ ] Cancel khi task RUNNING chờ worker dừng trước cleanup.
- [ ] CompletionStage thực sự đại diện toàn bộ lifetime sử dụng.
- [ ] Reset/validate failure dẫn đến discard.
- [ ] Resource không được enqueue hai lần.
- [ ] Pool shutdown từ chối acquire mới và xử lý outstanding lease.
- [ ] Return sau shutdown destroy resource.
- [ ] Acquire queue có giới hạn và timeout.
- [ ] Có metrics lease age, duplicate return, pending và discard.
- [ ] Có test exception, early return, cancellation, executor shutdown và race.
- [ ] Không log dữ liệu nhạy cảm trong lease diagnostics.

## Kết luận

Pool chỉ có thể tái sử dụng resource an toàn khi mỗi lượt borrow có một lease riêng, một owner rõ ràng và đúng một điểm kết thúc. Double return có thể đưa cùng resource vào pool nhiều lần; lost return làm capacity giảm; callback giữ resource sau khi kết thúc lease có thể gây use-after-return hoặc pool starvation.

Dùng lease AutoCloseable và try-with-resources cho callback đồng bộ. Với công việc bất đồng bộ, chuyển ownership cho task và đóng lease khi operation thực sự dừng; xử lý riêng task bị cancel trước khi bắt đầu. Pool cần kiểm tra token/generation, reset và validate trước khi enqueue, discard resource lỗi và xử lý return trong lúc shutdown.

Theo dõi borrowed count, pending acquire, lease age, duplicate return, reset failure và outstanding lease khi shutdown. Kiểm thử đường exception, early return, cancellation và race để chứng minh mỗi resource chỉ được cấp cho một borrower tại một thời điểm và chỉ quay lại pool sau khi owner cũ đã kết thúc sử dụng.

