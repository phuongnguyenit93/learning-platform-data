# Xử lý đồng thời giữa hoàn thành, timeout và yêu cầu hủy

## 1. Ba sự kiện có thể xảy ra gần như cùng lúc

Một tác vụ bất đồng bộ thường có ba tác nhân điều khiển vòng đời:

- **Completion:** worker hoàn thành công việc hoặc gặp lỗi.
- **Timeout:** deadline của request hoặc operation đã hết.
- **Cancellation:** caller, người dùng hoặc hệ thống shutdown yêu cầu dừng tác vụ.

Trong hệ thống đồng thời, ba sự kiện có thể cạnh tranh nhau. Worker có thể vừa ghi xong dữ liệu thì timer phát timeout. Caller có thể gửi cancel đúng lúc task chuyển sang commit. Task có thể hoàn tất bình thường ngay sau khi `Future.get(timeout)` ném `TimeoutException`.

Nếu không có quy tắc phân xử rõ ràng, ứng dụng có thể trả “timeout” trong khi side effect đã commit, báo “cancelled” nhưng task vẫn giữ connection, hoặc thực hiện fallback trong khi task gốc vẫn tiếp tục cập nhật dữ liệu.

Điểm cần thiết kế là **ai thắng cuộc đua ở từng giai đoạn**, **kết quả nào được công bố cho caller**, và **ai chịu trách nhiệm dọn resource nếu task chưa bắt đầu hoặc chưa dừng**. Future chỉ mô tả trạng thái của kết quả bất đồng bộ; trạng thái thực thi và trạng thái nghiệp vụ cần được quản lý rõ ràng hơn khi operation có side effect hoặc tài nguyên dài hạn.

## 2. Phân biệt deadline, timeout, cancellation và completion

| Khái niệm | Ý nghĩa | Điều nó không bảo đảm |
|---|---|---|
| Deadline | Thời điểm muộn nhất mà kết quả còn được xem là hữu ích | Không tự dừng task khi đến hạn |
| Timeout | Một lần chờ hoặc operation vượt quá khoảng thời gian cho phép | Không tự chứng minh operation đã thất bại hoặc chưa commit |
| Cancellation request | Yêu cầu task dừng hoặc không tiếp tục side effect | Không cưỡng bức kết thúc code |
| Future cancelled | Future chuyển sang trạng thái cancelled | Không chứng minh worker đã dừng và cleanup hoàn tất |
| Task stopped | Phần code thực thi đã kết thúc | Không tự xác định side effect đã commit hay chưa |
| Completion | Operation đã có kết quả cuối cùng theo hợp đồng | Không nhất thiết caller đã nhận được kết quả |

Một request có thể hết deadline trong khi task vẫn chạy. Caller có thể ngừng chờ, nhưng task cần nhận tín hiệu cancellation, hủy I/O đang chờ, đóng resource và báo trạng thái thực tế. Nếu task đã commit trước khi timeout được xử lý, kết quả nghiệp vụ có thể là thành công dù caller chỉ nhìn thấy timeout.

## 3. Các race thường gặp

### 3.1. Completion thắng timeout

Worker hoàn tất và công bố kết quả trước khi timer xử lý timeout. Timeout handler khi chạy phải nhận ra operation đã hoàn tất và không được ghi đè kết quả thành timeout.

Ví dụ: database trả kết quả đúng trước deadline nhưng callback xử lý bị scheduler trì hoãn. Nếu timer chỉ kiểm tra đồng hồ rồi ghi trạng thái timeout mà không phân xử nguyên tử với completion, hệ thống có thể báo timeout sai.

### 3.2. Timeout thắng completion

Deadline hết trước khi operation đạt điểm hoàn tất. Timeout handler thắng quyền quyết định kết quả, yêu cầu task dừng và caller nhận timeout. Worker có thể cần thêm thời gian để thoát khỏi I/O hoặc chạy cleanup.

Trong trường hợp này, Future/result có thể đã báo timeout trong khi thread còn chạy. Không được trả connection hoặc buffer về pool cho đến khi operation thật sự nhả chúng.

### 3.3. Cancellation thắng trước khi task bắt đầu

Task đã được submit nhưng vẫn nằm trong executor queue. Caller cancel trước khi worker bắt đầu. Callable có thể không chạy, vì vậy `finally` nằm bên trong thân task không được thực thi. Nếu caller đã mở file, mượn connection hoặc cấp phát buffer trước khi submit, caller vẫn phải thu hồi các tài nguyên đó.

### 3.4. Cancellation cạnh tranh với commit

Task đã làm xong phần tính toán và chuẩn bị ghi database. Cùng lúc đó, caller gửi cancel. Nếu cancellation thắng trước điểm commit, task có thể dừng và bỏ phần ghi. Nếu commit đã bắt đầu hoặc đã thành công, không thể giả định cancel sẽ hoàn tác side effect.

### 3.5. Completion và cancellation cùng công bố kết quả

Worker và timeout handler cùng gọi `complete()`, `completeExceptionally()` hoặc cập nhật trạng thái nghiệp vụ. Cần một điểm phân xử nguyên tử để chỉ một kết quả cuối cùng được công bố. Những callback đến sau phải quan sát trạng thái đã chốt và không thực hiện side effect lặp.

## 4. Dùng một deadline tổng thay vì cộng dồn timeout riêng

Deadline nên được tạo một lần ở ranh giới nhận request và truyền xuống các bước con. Mỗi bước tính phần thời gian còn lại thay vì được cấp lại toàn bộ timeout ban đầu.

```java
final class Deadline {
    private final long endNanos;

    private Deadline(long endNanos) {
        this.endNanos = endNanos;
    }

    static Deadline after(long timeout, TimeUnit unit) {
        long budget = unit.toNanos(timeout);
        return new Deadline(System.nanoTime() + budget);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }

    boolean isExpired() {
        return remainingNanos() == 0L;
    }
}
```

Đây là helper minh họa cho timeout budget có kích thước thực tế và nhỏ hơn giới hạn tràn của phép cộng. Trong thư viện dùng chung, cần xử lý overflow và timeout không hợp lệ một cách tường minh. `System.nanoTime()` phù hợp để đo khoảng thời gian vì không bị điều chỉnh theo giờ hệ thống.

Ví dụ request có budget 800 ms, gồm chờ lock, lấy connection và query:

| Bước | Thời gian đã dùng | Thời gian còn lại |
|---|---:|---:|
| Bắt đầu request | 0 ms | 800 ms |
| Chờ lock | 70 ms | 730 ms |
| Lấy connection | 90 ms | 640 ms |
| Query và xử lý | 410 ms | 230 ms |

Nếu mỗi bước tự đặt timeout 800 ms, tổng thời gian có thể vượt deadline nhiều lần. Deadline tổng giúp các dependency và task con dùng chung một ngân sách.

## 5. `Future.get(timeout)` và cancellation là hai thao tác riêng

`Future.get(timeout, unit)` chỉ giới hạn thời gian caller chờ kết quả. Khi hết thời gian, method ném `TimeoutException`; task vẫn có thể tiếp tục chạy.

```java
Future<Result> future = executor.submit(this::performWork);

try {
    return future.get(300, TimeUnit.MILLISECONDS);
} catch (TimeoutException timeout) {
    future.cancel(true);
    throw timeout;
}
```

Đoạn code gửi yêu cầu cancel sau timeout. Nó chưa chứng minh `performWork()` đã dừng, resource đã được đóng hoặc side effect chưa xảy ra. Task cần phản ứng với interrupt hoặc cancellation token; các API I/O phải có timeout/cancel riêng.

`cancel(true)` có thể interrupt thread đang chạy trong implementation như `FutureTask`, nhưng không kill thread. `cancel(false)` không yêu cầu interrupt; nếu task đã bắt đầu, nó có thể tiếp tục chạy. Giá trị `true` từ `cancel()` có nghĩa yêu cầu hủy được chấp nhận theo trạng thái Future, không có nghĩa cleanup đã xong.

## 6. Phân xử bằng trạng thái nguyên tử

Khi completion và timeout cùng có thể công bố kết quả, cần một điểm phân xử mà chỉ một bên thắng. `AtomicReference.compareAndSet()` hoặc các primitive đồng bộ tương đương có thể thực hiện chuyển trạng thái nguyên tử.

Một state machine nghiệp vụ đơn giản:

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> RUNNING: worker nhận task
    QUEUED --> CANCELLED_BEFORE_START: cancel thắng
    QUEUED --> TIMED_OUT_BEFORE_START: deadline thắng
    RUNNING --> COMMITTING: worker giành quyền commit
    RUNNING --> CANCEL_REQUESTED: cancel thắng
    RUNNING --> TIMED_OUT: timeout thắng
    RUNNING --> FAILED: lỗi trước commit
    CANCEL_REQUESTED --> CANCELLED: cleanup hoàn tất
    TIMED_OUT --> TIMED_OUT_STOPPED: task dừng và cleanup xong
    COMMITTING --> SUCCEEDED: commit thành công
    COMMITTING --> FAILED: commit thất bại
    SUCCEEDED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
    CANCELLED_BEFORE_START --> [*]
    TIMED_OUT_BEFORE_START --> [*]
    TIMED_OUT_STOPPED --> [*]
```

Tên trạng thái là ví dụ cho operation có một điểm commit. Hệ thống thực tế có thể cần tách riêng **outcome của nghiệp vụ** với **execution/cleanup state**. Ví dụ caller đã nhận timeout nhưng worker vẫn đang dừng, khi đó outcome là timeout trong khi execution vẫn ở trạng thái stopping.

### 6.1. Quy tắc chuyển trạng thái

- Worker chỉ bắt đầu nếu chuyển được `QUEUED -> RUNNING`.
- Timeout trước khi worker bắt đầu có thể chuyển `QUEUED -> TIMED_OUT_BEFORE_START`; worker thấy trạng thái khác `QUEUED` thì bỏ qua callable.
- Cancellation trước khi worker bắt đầu có thể chuyển `QUEUED -> CANCELLED_BEFORE_START`.
- Khi đang chạy, timeout/cancel cạnh tranh chuyển `RUNNING` sang trạng thái yêu cầu dừng. Chỉ một chuyển đổi thành công.
- Worker chỉ được bắt đầu side effect không thể đảo ngược nếu chuyển được `RUNNING -> COMMITTING`.
- Nếu cancellation/timeout đã thắng và state không còn `RUNNING`, worker không được bắt đầu commit.
- Khi commit thành công hoặc thất bại, worker công bố kết quả từ `COMMITTING`.
- Sau khi dừng và cleanup, worker phát tín hiệu execution stopped riêng.

CAS giúp xác định bên nào thắng cuộc đua ở một điểm cụ thể. Nó không tự hủy I/O, rollback database hoặc đóng resource; phần thực thi vẫn phải tuân theo state machine.

## 7. Điểm commit là ranh giới quan trọng

Đối với tác vụ chỉ tính toán trong bộ nhớ, cancellation có thể dừng ở bất kỳ điểm kiểm tra an toàn nào. Với tác vụ có side effect như ghi database, gửi message hoặc trừ tiền, cần xác định điểm mà operation chuyển từ “có thể hủy mà chưa tạo hiệu lực” sang “đang commit hoặc đã tạo hiệu lực”.

Một quy tắc thường dùng:

1. Task chạy phần kiểm tra và chuẩn bị dữ liệu.
2. Task kiểm tra deadline/cancellation.
3. Task thực hiện CAS từ `RUNNING` sang `COMMITTING`.
4. Chỉ bên thắng CAS mới được bắt đầu commit.
5. Commit hoàn tất thì công bố `SUCCEEDED`; lỗi commit thì công bố `FAILED` và thực hiện rollback theo transaction semantics.

Nếu timeout handler thắng CAS trước bước 3, task phải bỏ commit. Nếu worker thắng bước 3 trước timeout, timeout không được tuyên bố operation chắc chắn đã bị hủy. Caller có thể ngừng chờ vì deadline, nhưng trạng thái operation phải tiếp tục được theo dõi đến khi commit hoàn tất hoặc thất bại.

Với database, transaction và commit là ranh giới phù hợp để xác định side effect. Với message broker, cần xem thời điểm broker xác nhận publish/ack. Với HTTP call tới dịch vụ khác, caller không thể luôn biết remote side effect đã xảy ra hay chưa khi connection timeout; cần idempotency key hoặc API tra cứu trạng thái.

## 8. Ví dụ CAS cho cuộc đua giữa timeout và commit

Ví dụ sau minh họa quyết định ai được phép bắt đầu commit:

```java
enum Phase {
    QUEUED,
    RUNNING,
    COMMITTING,
    SUCCEEDED,
    FAILED,
    CANCEL_REQUESTED,
    CANCELLED,
    CANCELLED_BEFORE_START,
    TIMED_OUT,
    TIMED_OUT_BEFORE_START,
    TIMED_OUT_STOPPED
}

final class Operation {
    private final AtomicReference<Phase> phase =
            new AtomicReference<>(Phase.QUEUED);

    boolean start() {
        return phase.compareAndSet(Phase.QUEUED, Phase.RUNNING);
    }

    boolean requestTimeout() {
        for (;;) {
            Phase current = phase.get();
            Phase next;
            if (current == Phase.QUEUED) {
                next = Phase.TIMED_OUT_BEFORE_START;
            } else if (current == Phase.RUNNING) {
                next = Phase.TIMED_OUT;
            } else {
                return false;
            }
            if (phase.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    boolean requestCancel() {
        for (;;) {
            Phase current = phase.get();
            Phase next;
            if (current == Phase.QUEUED) {
                next = Phase.CANCELLED_BEFORE_START;
            } else if (current == Phase.RUNNING) {
                next = Phase.CANCEL_REQUESTED;
            } else {
                return false;
            }
            if (phase.compareAndSet(current, next)) {
                return true;
            }
        }
    }

    boolean beginCommit() {
        return phase.compareAndSet(Phase.RUNNING, Phase.COMMITTING);
    }

    Phase phase() {
        return phase.get();
    }
}
```

Đây là phần lõi minh họa, chưa phải implementation đầy đủ. Code production cần xử lý cả timeout/cancel khi `QUEUED`, kết quả `COMMITTING`, lỗi worker, cancellation token, cleanup completion và tín hiệu cho caller. Cần bổ sung transition hợp lệ cho từng terminal state thay vì ghi đè trạng thái tùy ý.

Worker có thể dùng quy tắc (các hàm chuyển trạng thái và cleanup được lược bỏ để tập trung vào thứ tự):

```java
void runOperation() throws Exception {
    if (!operation.start()) {
        return; // Timeout/cancel đã thắng trước khi task bắt đầu.
    }

    try {
        PreparedChange change = prepare();
        if (Thread.currentThread().isInterrupted()) {
            operation.requestCancel();
            return;
        }

        if (!operation.beginCommit()) {
            return; // Timeout/cancel đã thắng trước điểm commit.
        }

        commit(change);
        operation.markSucceeded();
    } catch (Exception | Error failure) {
        operation.markFailedIfStillRunningOrCommitting(failure);
        throw failure;
    } finally {
        releaseOwnedResources();
        operation.markStoppedAfterCleanup();
        signalExecutionStopped();
    }
}
```

Các hàm `markSucceeded`, `markFailedIfStillRunningOrCommitting`, `markStoppedAfterCleanup`, `releaseOwnedResources` và `signalExecutionStopped` đại diện cho logic chuyển trạng thái và thông báo của ứng dụng. Chúng phải dùng transition nguyên tử, không ghi đè một trạng thái timeout/cancel đã thắng; execution-stopped là tín hiệu riêng sau cleanup. Không copy đoạn mã này nguyên xi nếu chưa định nghĩa rõ transition khi commit thất bại, cleanup ném exception hoặc timeout đến trong lúc commit. Đặc biệt, không được đổi `TIMED_OUT` thành `SUCCEEDED` chỉ vì một callback đến muộn; hãy ghi nhận outcome thực tế của side effect ở một trường riêng nếu cần reconciliation.

## 9. Dùng CompletableFuture: chỉ một kết quả được công bố

`CompletableFuture` hỗ trợ các thao tác `complete`, `completeExceptionally`, `cancel`, `orTimeout` và `completeOnTimeout`. Các thao tác hoàn tất cạnh tranh nhau; chỉ một kết quả đầu tiên được chấp nhận. Giá trị boolean của `complete()`/`completeExceptionally()` cho biết lời gọi có thắng cuộc đua công bố kết quả hay không.

```java
CompletableFuture<Result> result = new CompletableFuture<>();

boolean completed = result.complete(value);
if (!completed) {
    // Một completion/cancel/timeout khác đã thắng trước đó.
}
```

Nếu dùng `orTimeout()`, CompletableFuture có thể hoàn tất exceptional với `TimeoutException`. Nếu dùng `completeOnTimeout()`, nó có thể hoàn tất bằng giá trị fallback. Cả hai đều điều khiển kết quả của CompletableFuture; không tự bảo đảm supplier hoặc I/O gốc đã dừng.

Với `CompletableFuture.cancel(true)`, tham số `mayInterruptIfRunning` không được dùng để interrupt thread xử lý supplier. Nếu cần hủy operation bên dưới, phải giữ handle của nó, ví dụ `Future` từ executor, `HttpRequest`/`CompletableFuture` do HTTP client trả về, JDBC statement hoặc channel mà task sở hữu.

### 9.1. Không để fallback chạy song song với task gốc

Một lỗi phổ biến là khi timeout, trả fallback ngay nhưng không gửi cancellation tới task gốc. Task gốc vẫn có thể tiếp tục ghi dữ liệu sau khi caller đã nhận fallback. Nếu fallback cũng thực hiện side effect, hai đường có thể ghi đè hoặc xử lý trùng.

Fallback chỉ an toàn khi:

- Task gốc đã dừng hoặc có cơ chế fencing ngăn nó commit.
- Fallback chỉ cung cấp dữ liệu đọc có thể cũ và không tạo side effect xung đột.
- Hoặc cả hai đường được bảo vệ bằng idempotency/version check để chỉ một kết quả được chấp nhận.

## 10. Timer timeout và task completion

Một `ScheduledExecutorService` có thể phát tín hiệu khi deadline hết:

```java
ScheduledFuture<?> timeoutTask = scheduler.schedule(
        () -> operation.requestTimeout(),
        deadline.remainingNanos(),
        TimeUnit.NANOSECONDS);

try {
    return taskFuture.get(deadline.remainingNanos(), TimeUnit.NANOSECONDS);
} finally {
    timeoutTask.cancel(false);
}
```

Đây là pseudocode minh họa. Timer cần kiểm tra kết quả transition trước khi gửi tín hiệu tới task:

```java
if (operation.requestTimeout()) {
    cancellationToken.cancel();
    taskFuture.cancel(true); // Future có thể cancelled trước khi cleanup hoàn tất.
} else if (operation.phase() == Phase.COMMITTING) {
    recordCallerDeadlineExceeded(); // Commit đã thắng; tiếp tục theo dõi operation.
}
```

Nếu timeout thắng khi task đang chạy hoặc còn trong queue, coordinator yêu cầu task dừng và Future có thể chuyển sang cancelled. Nếu `COMMITTING` đã thắng, không gửi interrupt như thể side effect chắc chắn chưa xảy ra; caller có thể hết thời gian chờ, nhưng operation vẫn phải được theo dõi đến kết quả commit. `timeoutTask.cancel(false)` khi operation hoàn tất giúp giảm timer không cần thiết, nhưng nếu timer đã bắt đầu chạy thì nó có thể vẫn cạnh tranh với completion. CAS/state machine phải quyết định bên thắng.

Không để mỗi timeout callback block chờ task dừng. Timer thread nên gửi tín hiệu cancellation nhanh rồi trả về; cleanup diễn ra trong task hoặc một coordinator riêng. Nếu callback timeout chờ I/O hoặc `Future.get()`, một nhóm task chậm có thể làm nghẽn chính scheduler timeout.

Timer queue cũng giữ tham chiếu tới operation. Hãy hủy timer sau completion và cấu hình chính sách loại bỏ task đã cancel khỏi queue nếu scheduler hỗ trợ, để tránh giữ request context lâu hơn cần thiết.

## 11. Truyền cancellation xuống các operation con

Một request có thể gồm nhiều nhánh: gọi profile service, gọi database, tải file và tính toán. Hủy Future tổng không tự động dừng mọi nhánh nếu các handle con không được quản lý.

Một coordinator nên:

1. Giữ handle của từng child operation.
2. Dùng chung deadline hoặc truyền thời gian còn lại.
3. Khi caller cancel hoặc deadline hết, yêu cầu hủy từng child.
4. Đóng resource riêng của child theo ownership.
5. Chờ child dừng/cleanup trong một grace period nếu cần xác nhận.
6. Ghi nhận child nào đã hoàn tất, bị hủy, timeout hoặc có side effect chưa rõ.

Nếu một nhánh bắt buộc thất bại, có thể hủy sibling task để giảm tài nguyên. Tuy nhiên, nếu một sibling đã commit side effect, cancellation không tự rollback nó. Pipeline cần transaction phân tán, saga/compensation hoặc idempotency tùy yêu cầu nghiệp vụ.

## 12. Ownership và cleanup trong các cửa sổ race

| Thời điểm cancellation xảy ra | Ai thường sở hữu resource? | Việc cần làm |
|---|---|---|
| Trước khi submit | Caller | Caller đóng/trả resource đã chuẩn bị |
| Task ở queue, chưa chạy | Caller hoặc coordinator | Loại task nếu cần; cleanup resource chưa chuyển ownership |
| Task đã bắt đầu | Task | Task dừng an toàn và cleanup trong `finally` |
| Task đang chờ I/O | Task/adapter I/O | Gửi cancel, đóng handle nếu được phép, chờ operation nhả resource |
| Task đang commit | Transaction/operation | Theo dõi kết quả commit; không giả định cancel hoàn tác |
| Task đã hoàn tất | Owner theo lifecycle | Không cleanup lần hai; trả resource đúng một lần |
| Task dùng resource chia sẻ | Service/pool là owner; task là borrower | Task trả phần đã mượn, không đóng pool dùng chung |

Một nguyên tắc hữu ích là chuyển ownership một cách rõ ràng và nguyên tử. Nếu submit bị rejection, caller vẫn phải cleanup. Nếu task đã được nhận ownership, task chịu trách nhiệm trả resource ngay cả khi cancellation đến. Không có hai bên cùng nghĩ bên kia sẽ đóng resource.

## 13. Idempotency và xử lý kết quả không chắc chắn

Timeout ở client không chứng minh server chưa thực hiện side effect. Ví dụ, client gửi yêu cầu thanh toán; server commit giao dịch nhưng response bị mất trên network. Client timeout và retry có thể tạo giao dịch thứ hai nếu không có idempotency.

Các kỹ thuật thường dùng:

- **Idempotency key:** cùng một operation ID chỉ được áp dụng một lần ở phía server.
- **Optimistic version check:** chỉ cập nhật nếu version vẫn là giá trị mong đợi.
- **Transaction:** gom thay đổi trong một ranh giới commit/rollback rõ ràng.
- **Outbox/inbox:** phối hợp cập nhật dữ liệu và phát message có thể retry.
- **Operation status endpoint:** caller tra cứu trạng thái cuối cùng sau timeout.
- **Compensation:** thực hiện hành động bù nếu side effect đã xảy ra và nghiệp vụ cho phép.

Không retry side effect chỉ vì caller timeout. Trước hết xác minh operation đã commit chưa hoặc dùng idempotency key để retry an toàn.

## 14. Shutdown cạnh tranh với completion và timeout

Shutdown là một nguồn cancellation khác. Khi service dừng:

1. Dừng nhận request/message mới.
2. Ngừng producer và timer tạo thêm task.
3. Cho task đang chạy một khoảng grace period để hoàn tất.
4. Với task quá hạn, gửi cancellation/interrupt theo hợp đồng.
5. Xử lý task còn nằm trong queue và resource chưa chuyển ownership.
6. Chờ task cleanup trong giới hạn thời gian.
7. Đóng database pool, HTTP client, scheduler và resource dùng chung sau khi borrower đã dừng hoặc theo chính sách forced shutdown.

Nếu shutdown và timeout cùng đến, state machine vẫn phải có một kết quả quyết định. Có thể lưu reason đầu tiên (CLIENT_CANCEL, DEADLINE, SHUTDOWN) và không ghi đè reason sau, hoặc lưu nhiều signal nhưng chỉ một lần chuyển sang stopping. Hành vi này phải được định nghĩa để metrics và log không mâu thuẫn.

## 15. Quan sát và metrics cho race condition

Chỉ đếm số timeout hoặc số Future cancelled không đủ để biết hệ thống có dừng task và giải phóng tài nguyên hay không.

| Metric | Ý nghĩa |
|---|---|
| `operation_started_total` | Số operation thực sự bắt đầu |
| `operation_succeeded_total` | Số operation hoàn tất thành công |
| `operation_failed_total` | Số operation thất bại |
| `timeout_fired_total` | Số timer phát timeout |
| `cancel_requested_total` | Số yêu cầu hủy được gửi |
| `cancel_accepted_total` | Số Future/state machine chấp nhận yêu cầu hủy |
| `cancel_raced_with_completion_total` | Số lần cancel đến khi completion đã thắng hoặc đang commit |
| `task_stopped_total` | Số task xác nhận đã ngừng thực thi |
| `cleanup_completed_total` | Số task hoàn tất cleanup |
| `cancel_to_stop_duration` | Thời gian từ yêu cầu hủy đến khi task dừng |
| `active_after_timeout` | Task còn chạy sau khi caller đã timeout |
| `resource_held_after_cancel` | Resource còn được giữ sau khi cancellation được chấp nhận |
| `late_completion_total` | Kết quả đến sau deadline/caller timeout |

Đối chiếu metrics với queue depth, active worker, connection pool, socket, direct memory, heap và request latency. Một tỷ lệ `active_after_timeout` cao có thể cho thấy I/O không phản ứng với cancel hoặc task bỏ qua interrupt.

Ghi log/trace theo operation ID để ghép sự kiện submit, start, timeout, cancel, commit, stop và cleanup. Tránh dùng operation ID làm label metric có cardinality cao.

## 16. Kiểm thử deterministic cho các cuộc đua

Không nên kiểm thử race bằng cách gọi `Thread.sleep()` và hy vọng hai sự kiện trùng thời điểm. Dùng `CountDownLatch`, `CyclicBarrier` hoặc test hook để điều khiển chính xác điểm dừng.

Các kịch bản quan trọng:

1. **Completion trước timeout:** giữ timer chưa chạy, hoàn tất task, sau đó kích hoạt timer; kết quả thành công phải được giữ.
2. **Timeout trước completion:** kích hoạt timeout khi task đang chạy; task nhận cancellation, cleanup và không được commit nếu timeout thắng trước commit point.
3. **Cancel trước start:** giữ worker bận, cancel task trong queue và xác nhận callable không chạy; resource của caller được trả.
4. **Cancel trong lúc prepare:** task dừng trước commit và không tạo side effect.
5. **Cancel trong lúc commit:** xác nhận chính sách commit thắng hoặc transaction rollback đúng; caller không báo sai rằng side effect chắc chắn chưa xảy ra.
6. **Completion và cancel đồng thời:** lặp nhiều lần và xác nhận chỉ một terminal outcome được công bố.
7. **Timeout callback chạy muộn:** timer phát sau khi operation thành công; callback phải không ghi đè kết quả.
8. **CompletableFuture timeout:** `orTimeout`/`cancel` không được xem là bằng chứng supplier đã dừng.
9. **Child operation:** hủy request tổng và xác nhận từng child nhận cancellation/timeout.
10. **Shutdown race:** shutdown cạnh tranh với submit, completion và timer; queue/task/resource đều có owner rõ ràng.
11. **Cleanup exactly-once:** kiểm tra connection, permit, buffer và file descriptor chỉ được trả/đóng một lần.
12. **Retry sau timeout:** mô phỏng response mất sau commit và xác nhận idempotency ngăn side effect trùng.

Test cần timeout tổng để tránh treo CI. Ngoài assertion trạng thái Future, hãy kiểm tra signal `taskStopped`, cleanup latch và số resource đang mượn trước/sau test.

## 17. Những sai lầm thường gặp

- **Coi `TimeoutException` là task đã dừng:** nó chỉ nói caller không nhận kết quả trong thời gian chờ. Gửi cancellation và xác nhận cleanup.
- **Coi `cancel(true)` là kill thread:** interrupt là tín hiệu hợp tác. Task phải phản ứng và đóng resource.
- **Để timeout ghi đè completion:** cần CAS hoặc primitive phân xử để chỉ một outcome thắng.
- **Để fallback chạy song song với task gốc:** có thể tạo hai side effect. Chặn commit bằng state/version hoặc dùng idempotency.
- **Không định nghĩa commit point:** cancellation có thể đến sau khi side effect đã xảy ra. Xác định ranh giới nghiệp vụ.
- **Cộng timeout riêng cho từng dependency:** tổng thời gian vượt deadline. Truyền deadline tổng và tính remaining budget.
- **Cleanup chỉ trong thân task:** task bị cancel trước khi chạy sẽ không vào `finally`. Caller/coordinator dọn resource chưa chuyển ownership.
- **Đóng resource dùng chung khi một child bị hủy:** ảnh hưởng các child khác. Phân biệt owner và borrower.
- **Tin `CompletableFuture.cancel(true)` sẽ interrupt supplier:** CompletableFuture không dùng cờ đó để dừng computation. Giữ handle operation gốc.
- **Retry ngay sau timeout:** operation cũ có thể đã commit. Dùng idempotency hoặc tra cứu trạng thái.
- **Timer callback block chờ task:** làm nghẽn scheduler timeout. Gửi tín hiệu nhanh, cleanup ở worker/coordinator.
- **Chỉ đo Future cancelled:** bỏ qua task còn chạy và resource còn giữ. Đo task stopped và cleanup completed riêng.

## 18. Checklist thiết kế

- Có một deadline tổng dựa trên đồng hồ monotonic không?
- Các timeout con có dùng phần thời gian còn lại không?
- Completion, timeout và cancellation có một quy tắc phân xử nguyên tử không?
- State machine có phân biệt outcome nghiệp vụ với execution/cleanup state không?
- Task có kiểm tra cancellation trước điểm commit không?
- Có xác định rõ điểm commit và hành vi nếu timeout đến trong lúc commit không?
- Task chưa bắt đầu có được cleanup resource do caller chuẩn bị không?
- I/O, JDBC, native call và child task có cơ chế cancel/timeout riêng không?
- Fallback có ngăn side effect trùng với task gốc không?
- Retry có idempotency key hoặc cơ chế kiểm tra trạng thái không?
- Timer được hủy sau completion và callback không block không?
- Shutdown dừng producer trước khi đóng resource dùng chung không?
- Metrics phân biệt timeout, cancel accepted, task stopped và cleanup completed không?
- Test có bao phủ completion/timeout/cancel đồng thời và kiểm tra resource release không?

## 19. Kết luận

Completion, timeout và cancellation có thể cạnh tranh nhau; không thể giải quyết chỉ bằng cách gọi `Future.cancel(true)` sau `Future.get(timeout)`. Cần deadline tổng, state machine hoặc CAS để xác định bên thắng, điểm commit để bảo vệ side effect và cơ chế xác nhận task đã dừng/cleanup xong.

Future cancelled không đồng nghĩa worker đã dừng; timeout không chứng minh operation chưa commit; cancellation trong lúc commit không tự rollback dữ liệu. Hãy truyền cancellation xuống I/O và child task, quản lý ownership trước/sau submit, dùng idempotency cho retry và đo riêng các mốc timeout, cancel, stop, commit và cleanup. Khi những ranh giới này rõ ràng, hệ thống có thể phản hồi deadline nhất quán mà vẫn thu hồi thread, connection, socket, buffer và bộ nhớ an toàn.
