# `tryLock` có timeout và phản ứng khi không lấy được lock

## 1. Vì sao cần giới hạn thời gian chờ lock?

Khi nhiều thread cùng đọc hoặc cập nhật một trạng thái dùng chung, lock giúp bảo vệ vùng dữ liệu khỏi các thao tác đồng thời không an toàn. Tuy nhiên, thread chờ lock vẫn giữ stack, request context và có thể giữ các tài nguyên khác như connection, buffer hoặc permit. Nếu thời gian chờ không có giới hạn, một critical section bị chậm có thể làm hàng loạt request xếp hàng, khiến latency tăng và tài nguyên runtime bị giữ lâu.

`tryLock` cho phép thử lấy lock mà không chờ vô hạn. Với overload nhận timeout, thread chỉ chờ trong khoảng thời gian được chỉ định. Nếu không lấy được lock trước hạn, method trả `false` để ứng dụng quyết định bước tiếp theo: từ chối sớm, thử fallback, đọc dữ liệu có thể chấp nhận độ cũ, đưa công việc vào hàng đợi có giới hạn hoặc thử lại theo chính sách có kiểm soát.

Timeout không tự giải quyết contention. Nó tạo ra một điểm quyết định rõ ràng để ứng dụng không tiếp tục giữ request và tài nguyên trong lúc chờ một lock đang bận. Muốn giảm contention lâu dài, vẫn phải tìm critical section quá dài, lock granularity quá thô hoặc thiết kế chia sẻ trạng thái chưa phù hợp.

## 2. Các API lấy lock trong Java

`Lock` cung cấp nhiều cách lấy quyền sở hữu:

| API | Hành vi | Có phản ứng với interrupt khi chờ? | Có giới hạn thời gian? |
|---|---|---|---|
| `lock()` | Chờ đến khi lấy được lock | Không hủy việc chờ chỉ vì thread bị interrupt | Không |
| `lockInterruptibly()` | Chờ đến khi lấy được lock hoặc bị interrupt | Có, ném `InterruptedException` | Không |
| `tryLock()` | Thử ngay; trả `true` nếu lấy được, nếu không trả `false` | Không chờ nên không ném `InterruptedException` | Không chờ |
| `tryLock(timeout, unit)` | Chờ tối đa thời gian chỉ định | Có, ném `InterruptedException` | Có |

Với `ReentrantLock`, `tryLock(timeout, unit)` phù hợp khi cần vừa giới hạn thời gian chờ vừa cho phép hủy việc chờ bằng interrupt. Method trả `true` nếu lấy được lock, `false` nếu hết thời gian mà chưa lấy được; nó có thể ném `InterruptedException` nếu thread bị interrupt trong lúc chờ.

```java
private final Lock stateLock = new ReentrantLock();

boolean updateState(State next, long timeout, TimeUnit unit)
        throws InterruptedException {
    if (!stateLock.tryLock(timeout, unit)) {
        return false;
    }

    try {
        applyUpdate(next);
        return true;
    } finally {
        stateLock.unlock();
    }
}
```

`unlock()` phải nằm trong `finally` sau khi đã lấy được lock. Chỉ thread đang sở hữu `ReentrantLock` mới được mở lock đó. Không gọi `unlock()` khi `tryLock` trả `false` hoặc ném `InterruptedException` trước khi lock được lấy.

### 2.1. `tryLock()` không giống `tryLock(0, unit)` trong mọi trường hợp

Với `ReentrantLock` công bằng (fair lock), overload `tryLock()` không tuân theo chính sách fairness và có thể lấy lock trước thread đã chờ lâu hơn. Overload `tryLock(0, unit)` vẫn kiểm tra interrupt và tôn trọng fairness của lock. Đây là khác biệt đáng lưu ý nếu ứng dụng dùng fair lock để giảm starvation.

Fair lock không bảo đảm thứ tự hoàn tất công việc hay latency thấp hơn. Nó thường giảm khả năng một thread mới chen ngang thread đang chờ, nhưng có thể làm throughput thấp hơn trong một số workload. Hãy chọn fairness theo yêu cầu và đo thực tế.

### 2.2. `lockInterruptibly()` khi không cần timeout

Nếu công việc được phép chờ lâu nhưng phải dừng được khi request bị hủy hoặc service shutdown, `lockInterruptibly()` có thể phù hợp. Nếu cần cả deadline, `tryLock(timeout, unit)` thường rõ ràng hơn vì nó giới hạn thời gian chờ và vẫn hỗ trợ interruption.

`synchronized` không cung cấp API tương đương để chờ monitor trong một khoảng thời gian tùy chọn. Khi cần timed acquisition hoặc interruptible acquisition, có thể cân nhắc `Lock` như `ReentrantLock`.

## 3. Đặt timeout theo deadline của công việc

Timeout chờ lock phải nằm trong ngân sách thời gian còn lại của request hoặc task. Nếu request có deadline 500 ms, không nên dành 500 ms chỉ để chờ lock rồi mới bắt đầu xử lý, gọi database và trả response.

Một cách làm là tạo deadline bằng `System.nanoTime()` và tính thời gian còn lại trước mỗi lần chờ:

```java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(500);

long remainingNanos = deadline - System.nanoTime();
if (remainingNanos <= 0) {
    return Result.deadlineExceeded();
}

if (!stateLock.tryLock(remainingNanos, TimeUnit.NANOSECONDS)) {
    return Result.lockBusy();
}

try {
    return updateAndBuildResult();
} finally {
    stateLock.unlock();
}
```

`System.nanoTime()` phù hợp để đo khoảng thời gian vì nó là đồng hồ monotonic, không bị điều chỉnh bởi thay đổi giờ hệ thống. Không dùng `currentTimeMillis()` để tính elapsed timeout. Với deadline rất dài hoặc có nguy cơ tràn số khi cộng, hãy giữ một budget có kiểm soát và tính thời gian còn lại bằng phép trừ elapsed theo quy ước của ứng dụng.

Nếu request còn phải lấy nhiều lock hoặc chờ nhiều dependency, mỗi lần chờ cần dùng phần ngân sách còn lại, không cấp lại toàn bộ timeout ban đầu. Ví dụ, chờ lock 100 ms rồi gọi database không có nghĩa request có thêm một deadline mới 500 ms.

### 3.1. Timeout lock không phải timeout toàn bộ operation

`tryLock(100, MILLISECONDS)` chỉ giới hạn thời gian lấy lock. Sau khi lock được lấy, critical section có thể chạy lâu hơn 100 ms. Nếu code trong critical section gọi HTTP, truy vấn database hoặc chờ I/O, lock có thể bị giữ lâu và làm các thread khác timeout.

Vì vậy:

- Giữ critical section ngắn và chỉ bao quanh thao tác cần bảo vệ.
- Không thực hiện remote I/O hoặc chờ dependency khi đang giữ lock nếu có thể tránh.
- Dùng timeout riêng cho database/socket và deadline tổng cho request.
- Đo cả lock wait time lẫn lock hold time.

## 4. Xử lý khi không lấy được lock

Khi `tryLock` trả `false`, code không sở hữu lock. Không được truy cập vùng dữ liệu cần lock như thể đã lấy thành công. Cần chọn phản ứng dựa trên ý nghĩa nghiệp vụ của thao tác.

### 4.1. Từ chối sớm

Nếu thao tác cần cập nhật trạng thái nhất quán và không thể trì hoãn, trả kết quả bận hoặc quá tải cho caller. Ở tầng HTTP, có thể dùng `409 Conflict`, `423 Locked`, `429 Too Many Requests` hoặc `503 Service Unavailable` tùy semantics API; không chọn mã chỉ vì có lock timeout. Thông điệp nên giúp caller hiểu có thể thử lại hay cần giải quyết xung đột.

```java
UpdateResult update(AccountId id, Change change)
        throws InterruptedException {
    if (!accountLock.tryLock(50, TimeUnit.MILLISECONDS)) {
        return UpdateResult.busy();
    }

    try {
        applyChange(id, change);
        return UpdateResult.updated();
    } finally {
        accountLock.unlock();
    }
}
```

Caller có thể chuyển kết quả `busy` thành response phù hợp hoặc đưa công việc sang một cơ chế retry bên ngoài. Không trả thành công nếu thay đổi chưa được thực hiện hoặc chưa được lưu bền vững.

### 4.2. Fallback sang dữ liệu chỉ đọc

Nếu nghiệp vụ cho phép dữ liệu hơi cũ, có thể trả snapshot hoặc cache đã được công bố an toàn thay vì chờ lock thêm. Fallback phải được định nghĩa rõ về độ cũ tối đa, thời điểm cập nhật và trường hợp dữ liệu không còn hợp lệ.

Không đọc trực tiếp các field đang được nhiều thread cập nhật mà không có cơ chế visibility/synchronization. Snapshot cần được công bố bằng cơ chế an toàn luồng như immutable object được gán qua `volatile`, `AtomicReference` hoặc một lock đọc phù hợp.

### 4.3. Đưa công việc vào hàng đợi có giới hạn

Nếu thao tác có thể xử lý sau, có thể gửi command vào queue hoặc broker. Hàng đợi cần giới hạn dung lượng, deadline, retry policy và semantics xác nhận. Chỉ trả `accepted` sau khi công việc đã được nhận vào nơi lưu giữ có bảo đảm phù hợp; queue chỉ nằm trong heap sẽ mất khi process restart.

Không tạo một virtual thread hoặc platform thread mới cho mỗi lần timeout để chờ cùng lock. Cách đó chỉ chuyển backlog sang một nơi khác và làm tăng số task giữ request context.

### 4.4. Bỏ qua thao tác best-effort

Một số thao tác cập nhật thống kê hoặc làm mới cache có thể bỏ qua khi lock bận. Chỉ áp dụng nếu mất lần cập nhật đó không làm sai dữ liệu nghiệp vụ. Cần đếm số lần bỏ qua và có cách tái tạo dữ liệu khi cần.

## 5. Xử lý interruption đúng cách

`tryLock(timeout, unit)` ném `InterruptedException` nếu thread bị interrupt trong lúc chờ. Khi exception được ném, trạng thái interrupt thường đã bị clear. Nếu method không thể truyền exception lên caller, cần khôi phục cờ interrupt sau khi xử lý:

```java
try {
    if (!stateLock.tryLock(100, TimeUnit.MILLISECONDS)) {
        return Result.lockBusy();
    }
} catch (InterruptedException interrupted) {
    Thread.currentThread().interrupt();
    return Result.cancelled();
}

try {
    return updateState();
} finally {
    stateLock.unlock();
}
```

Trong ví dụ, `return` ở nhánh timeout hoặc interruption xảy ra trước khối `try/finally` của phần critical section, nên không gọi `unlock()` khi chưa lấy lock. Nếu method có thể khai báo `throws InterruptedException`, thường nên để caller xử lý cancellation thay vì chuyển interruption thành kết quả chung chung.

Không bắt `InterruptedException` rồi bỏ qua. Làm vậy có thể khiến shutdown hoặc cancellation không dừng được công việc, giữ thread và tài nguyên lâu hơn deadline.

## 6. Dùng tryLock với nhiều lock

Deadlock có thể xảy ra khi hai thread lấy các lock theo thứ tự ngược nhau. Ví dụ thread A giữ lock X rồi chờ Y, trong khi thread B giữ Y rồi chờ X. Timeout có thể giúp một bên bỏ cuộc, nhưng không thay thế thiết kế thứ tự lock nhất quán.

### 6.1. Thiết lập thứ tự lock

Nếu nhiều thao tác cần cùng một nhóm lock, hãy xác định thứ tự toàn cục và luôn lấy theo thứ tự đó. Ví dụ, lock account có ID nhỏ hơn được lấy trước lock account có ID lớn hơn. Điều này loại bỏ chu trình chờ trong đồ thị lock nếu mọi đường code tuân thủ quy tắc.

### 6.2. Thử lấy nhiều lock với cùng deadline

Khi không thể bảo đảm thứ tự do thiết kế, có thể thử lấy từng lock với phần thời gian còn lại; nếu không lấy đủ, nhả các lock đã lấy theo thứ tự ngược:

```java
boolean transfer(Account from, Account to, long timeout, TimeUnit unit)
        throws InterruptedException {
    if (from.id().equals(to.id())) {
        return true; // Chuyển giữa cùng một account là no-op.
    }

    Account first = from.id().compareTo(to.id()) <= 0 ? from : to;
    Account second = first == from ? to : from;
    Lock firstLock = first.lock();
    Lock secondLock = second.lock();

    long budgetNanos = unit.toNanos(timeout);
    long started = System.nanoTime();
    boolean firstLocked = false;
    boolean secondLocked = false;

    try {
        firstLocked = firstLock.tryLock(budgetNanos, TimeUnit.NANOSECONDS);
        if (!firstLocked) {
            return false;
        }

        long remaining = budgetNanos - (System.nanoTime() - started);
        if (remaining <= 0) {
            return false;
        }

        secondLocked = secondLock.tryLock(remaining, TimeUnit.NANOSECONDS);
        if (!secondLocked) {
            return false;
        }

        performTransfer(from, to);
        return true;
    } finally {
        if (secondLocked) {
            secondLock.unlock();
        }
        if (firstLocked) {
            firstLock.unlock();
        }
    }
}
```

Ví dụ minh họa dùng chung một budget và nhả lock theo thứ tự ngược. `Account.lock()` phải trả về một `Lock` ổn định thuộc account; phép sắp thứ tự theo ID phải có ID duy nhất và thứ tự so sánh ổn định. Chuyển giữa cùng một account được xem là no-op để tránh lấy cùng lock hai lần ngoài ý muốn.

Khi có thể, vẫn nên ưu tiên quy tắc thứ tự lock cố định. Dùng timeout rồi retry liên tục với thứ tự ngẫu nhiên có thể tạo livelock: các thread liên tục lấy được một phần lock, timeout, nhả ra rồi đụng nhau lần nữa.

## 7. Retry có kiểm soát sau lock timeout

Retry chỉ hữu ích khi lock có khả năng được giải phóng trong thời gian ngắn và operation có thể thử lại an toàn. Retry không giới hạn có thể làm contention nặng hơn.

Một chính sách retry nên có:

- Số lần thử tối đa.
- Deadline tổng, không cấp lại timeout đầy đủ ở mỗi vòng.
- Backoff tăng dần và jitter để các thread không thức dậy cùng lúc.
- Kiểm tra cancellation/interruption giữa các lần thử.
- Idempotency hoặc kiểm tra trạng thái để tránh áp dụng side effect hai lần.
- Metric về số lần retry và thời gian chờ tích lũy.

Ví dụ pseudocode:

```java
long deadline = System.nanoTime() + totalBudgetNanos;
long backoffNanos = initialBackoffNanos;

while (true) {
    long remaining = deadline - System.nanoTime();
    if (remaining <= 0) {
        return Result.deadlineExceeded();
    }

    long lockWait = Math.min(remaining, perAttemptLockWaitNanos);
    if (lock.tryLock(lockWait, TimeUnit.NANOSECONDS)) {
        try {
            return performIdempotentUpdate();
        } finally {
            lock.unlock();
        }
    }

    if (Thread.currentThread().isInterrupted()) {
        return Result.cancelled();
    }

    long sleepNanos = Math.min(backoffNanos, deadline - System.nanoTime());
    if (sleepNanos <= 0) {
        return Result.deadlineExceeded();
    }
    TimeUnit.NANOSECONDS.sleep(addJitter(sleepNanos));
    backoffNanos = backoffNanos >= maxBackoffNanos / 2
            ? maxBackoffNanos
            : backoffNanos * 2;
}
```

Đây là pseudocode: `maxBackoffNanos` phải là giá trị dương; hàm `addJitter` cần giới hạn kết quả trong khoảng backoff còn lại và deadline cần được truyền từ caller. Cách tăng backoff ở trên tránh nhân đôi vượt giới hạn đã cấu hình. `sleep()` có thể ném `InterruptedException`, vì vậy method thực tế phải truyền exception hoặc khôi phục interrupt. Với nhiều trường hợp, trả lỗi bận ngay hoặc chuyển sang queue có giới hạn sẽ đơn giản và dễ dự đoán hơn retry trong thread đang giữ request.

## 8. Giữ critical section ngắn

Timeout chỉ giới hạn thời gian chờ trước khi vào critical section; nó không giới hạn thời gian giữ lock. Nếu một thread giữ lock trong lúc gọi HTTP 2 giây, mọi thread khác cần lock đó có thể hết timeout dù bản thân thao tác cập nhật dữ liệu chỉ cần vài microsecond.

Nên:

- Tính toán dữ liệu độc lập trước khi lấy lock nếu có thể.
- Lấy lock, kiểm tra điều kiện và cập nhật trạng thái tối thiểu.
- Sao chép snapshot cần thiết rồi nhả lock trước khi serialize hoặc gửi network.
- Không chờ semaphore, connection pool hoặc queue trong khi giữ lock nếu có thể tránh.
- Tránh gọi callback do code bên ngoài cung cấp trong critical section.
- Không thực hiện logging đồng bộ nặng trong lúc giữ lock.

Ví dụ tách phần tính toán và phần cập nhật:

```java
PreparedChange prepared = validateAndPrepare(input); // Không cần lock.

if (!stateLock.tryLock(50, TimeUnit.MILLISECONDS)) {
    return Result.lockBusy();
}

try {
    verifyVersion(prepared.expectedVersion());
    applyPreparedChange(prepared);
} finally {
    stateLock.unlock();
}
```

Nếu dữ liệu đầu vào có thể thay đổi giữa lúc prepare và update, hãy xác minh version/condition dưới lock trước khi commit. Không di chuyển kiểm tra cần tính nhất quán ra ngoài lock nếu điều đó làm mất atomicity.

## 9. Chọn lock và granularity phù hợp

`ReentrantLock` phù hợp khi cần timed acquisition, interruptible wait, fairness tùy chọn hoặc nhiều `Condition`. Tuy nhiên, lock không phải lựa chọn duy nhất.

- Dùng `synchronized` cho vùng bảo vệ đơn giản khi không cần timed acquisition hoặc tính năng bổ sung của `Lock`.
- Dùng `AtomicReference`, `AtomicLong` hoặc cấu trúc concurrent khi thao tác có thể biểu diễn bằng atomic update.
- Dùng immutable snapshot hoặc copy-on-write khi đọc nhiều, ghi ít và chấp nhận chi phí tạo snapshot.
- Dùng read/write lock khi có nhiều reader và ít writer, sau khi đo contention thực tế.
- Dùng lock striping hoặc lock theo key để giảm tranh chấp giữa các đối tượng độc lập.

Lock theo key cần quản lý vòng đời. Một `ConcurrentHashMap<Key, ReentrantLock>` không xóa entry có thể trở thành nguồn memory leak nếu số key tăng liên tục. Cần registry có giới hạn, striping cố định hoặc cơ chế thu hồi an toàn không xóa lock khi thread khác vẫn đang giữ/tham chiếu nó.

Không dùng lock cục bộ trong JVM để bảo vệ dữ liệu được nhiều process hoặc nhiều instance cập nhật. Trong trường hợp đó cần transaction, optimistic concurrency/versioning, unique constraint, distributed coordination hoặc một cơ chế đồng bộ phù hợp ở hệ thống lưu trữ.

## 10. Fairness, starvation và livelock

`ReentrantLock` mặc định không công bằng (non-fair). Một thread mới có thể lấy lock trước thread đã chờ, nên trong tải cạnh tranh cao một số thread có thể chờ lâu hơn.

Fair lock ưu tiên thread chờ lâu hơn theo thứ tự gần FIFO tại điểm tranh chấp, nhưng không bảo đảm thứ tự tuyệt đối của toàn bộ công việc và có thể giảm throughput. Fairness cũng không giải quyết critical section dài hoặc dependency bị treo.

Phân biệt:

- **Contention:** nhiều thread cùng cần một lock và phải chờ.
- **Starvation:** một thread liên tục không có cơ hội lấy lock trong khi thread khác tiếp tục tiến triển.
- **Deadlock:** một nhóm thread chờ vòng tròn các lock/tài nguyên và không thể tiến triển.
- **Livelock:** các thread vẫn hoạt động, liên tục nhả/thử lại nhưng không hoàn thành công việc.

Timeout giúp thread bỏ chờ và cho phép ứng dụng phản ứng, nhưng retry đồng bộ và không có jitter có thể tạo livelock. Hãy dùng lock ordering, giới hạn retry, backoff và deadline tổng.

## 11. Quan sát lock contention

Để xác định timeout có cần thiết và ngưỡng nào phù hợp, hãy đo:

| Chỉ số | Ý nghĩa |
|---|---|
| Lock acquisition attempts | Số lần thử lấy lock |
| Acquisition success/failure | Tỷ lệ lấy được lock và timeout |
| Lock wait duration | Thời gian chờ trước khi lấy được hoặc timeout |
| Lock hold duration | Thời gian giữ lock sau khi lấy được |
| Queue length estimate | Số thread ước lượng đang chờ lock |
| Critical section duration | Thời gian chạy của đoạn code được bảo vệ |
| Timeout/retry count | Số lần không lấy được lock và số lần thử lại |
| Request latency | Tác động của contention lên p95/p99 |

Với `ReentrantLock`, các method như `isLocked()`, `hasQueuedThreads()` và `getQueueLength()` có thể hỗ trợ quan sát, nhưng một số kết quả chỉ là ước lượng và không nên dùng làm điều kiện đồng bộ nghiệp vụ. Không gọi chúng liên tục trong hot path nếu overhead ảnh hưởng workload.

JFR, thread dump và profiler có thể giúp tìm stack đang giữ lock hoặc chờ lock. Khi phân tích thread dump, xem nhiều snapshot theo thời gian để phân biệt lock hold lâu với một trạng thái chờ thoáng qua. Đối chiếu timestamp với request latency, CPU, GC và dependency wait.

Metrics nên gắn nhãn theo loại lock hoặc operation có cardinality hữu hạn. Tránh dùng user ID, account ID hoặc request ID làm label.

## 12. Ví dụ thực tế: cập nhật trạng thái có timeout

Một service cập nhật trạng thái của một thiết bị. Nếu một thao tác khác đang cập nhật cùng thiết bị, request mới chỉ chờ tối đa 40 ms. Nếu không lấy được lock, service trả kết quả bận để caller quyết định retry theo deadline của họ.

```java
final class DeviceStateService {
    private final Lock lock = new ReentrantLock();
    private DeviceState state;

    UpdateResult update(DeviceCommand command) throws InterruptedException {
        if (!lock.tryLock(40, TimeUnit.MILLISECONDS)) {
            return UpdateResult.busy();
        }

        try {
            if (!command.isValidFor(state)) {
                return UpdateResult.conflict();
            }
            state = state.apply(command);
            return UpdateResult.updated(state.version());
        } finally {
            lock.unlock();
        }
    }
}
```

Ví dụ dùng một lock cho toàn bộ service để minh họa. Nếu nhiều thiết bị độc lập được cập nhật đồng thời, một lock toàn cục có thể gây contention không cần thiết. Có thể cân nhắc lock theo thiết bị hoặc lock striping, nhưng phải quản lý vòng đời lock và đảm bảo mọi thao tác cùng một thiết bị dùng chung cơ chế đồng bộ.

Nếu cập nhật trạng thái được lưu trong database và nhiều instance cùng chạy, lock trong JVM này không bảo vệ được instance khác. Khi đó cần transaction/version check hoặc cơ chế khóa ở database/dịch vụ điều phối.

## 13. Kiểm thử timeout và phản ứng khi lock bận

Một bài kiểm thử hữu ích phải xác minh cả kết quả và vòng đời lock:

1. Thread A lấy lock và giữ trong một khoảng thời gian được điều khiển bằng latch.
2. Thread B gọi `tryLock` với timeout ngắn.
3. Xác nhận B trả `false` gần thời gian timeout đã định, trong sai số scheduler hợp lý.
4. Xác nhận B không thực hiện phần cập nhật cần lock.
5. Giải phóng A và xác nhận lock có thể được lấy lại.
6. Interrupt một thread đang chờ và xác nhận `InterruptedException` được xử lý đúng.
7. Kiểm tra mọi đường thành công đều unlock đúng một lần.
8. Kiểm tra retry có deadline và không tạo vòng lặp không giới hạn.
9. Chạy tải đồng thời để đo p95/p99, timeout rate và lock hold time.

Không kiểm thử timeout bằng `Thread.sleep()` đơn thuần nếu cần thứ tự xác định; dùng `CountDownLatch`, `CyclicBarrier` hoặc công cụ concurrency test để điều khiển trạng thái. Test cần có timeout tổng để không treo CI nếu assertion sai.

## 14. Những sai lầm thường gặp

- **Dùng `lock()` khi request có deadline ngắn:** thread có thể chờ lâu và giữ context. Dùng timed/interruptible acquisition phù hợp.
- **Quên `unlock()` trong `finally`:** exception làm lock bị giữ vĩnh viễn. Mọi đường sau khi lấy lock phải đi qua finally.
- **Gọi `unlock()` dù chưa lấy được lock:** gây `IllegalMonitorStateException`. Theo dõi trạng thái acquisition rõ ràng.
- **Bắt rồi bỏ qua `InterruptedException`:** cancellation và shutdown không còn hiệu lực. Truyền exception hoặc khôi phục interrupt.
- **Giữ lock khi gọi network/database:** critical section kéo dài và làm tăng contention. Tách I/O ra ngoài lock nếu có thể.
- **Retry ngay lập tức:** nhiều thread cùng tranh lock và tạo livelock. Dùng backoff, jitter và giới hạn lần thử.
- **Coi timeout là sửa deadlock:** timeout chỉ giúp bỏ chờ; thiết kế thứ tự lock vẫn cần được xử lý.
- **Dùng `tryLock()` không xét fairness:** có thể chen ngang thread chờ lâu trên fair lock. Chọn overload đúng semantics.
- **Tạo lock theo key không thu hồi:** registry lock tăng không giới hạn. Dùng striping hoặc lifecycle registry an toàn.
- **Dùng lock cục bộ cho nhiều instance:** lock chỉ bảo vệ trong phạm vi JVM. Dùng transaction/versioning hoặc coordination ở tầng dùng chung.

## 15. Checklist triển khai

- Có thực sự cần lock cho trạng thái dùng chung hay có thể dùng atomic/immutable/concurrent structure?
- Critical section đã được giữ ngắn và không chứa I/O không cần thiết chưa?
- Timeout có nằm trong deadline tổng của request/task không?
- Dùng `tryLock(timeout, unit)` hay `lockInterruptibly()` theo đúng nhu cầu chưa?
- Mọi đường sau khi lấy lock đều `unlock()` trong `finally` chưa?
- `InterruptedException` có được truyền hoặc khôi phục interrupt không?
- Khi timeout, hệ thống có phản ứng nghiệp vụ rõ ràng không?
- Retry có giới hạn, backoff, jitter và idempotency không?
- Nhiều lock có thứ tự lấy nhất quán và nhả theo thứ tự ngược không?
- Lock fairness có được chọn dựa trên yêu cầu và phép đo không?
- Lock wait/hold duration, timeout rate và request latency có được theo dõi không?
- Lock có bảo vệ đúng phạm vi process hay cần transaction/distributed coordination?
- Đã kiểm thử contention, timeout, interrupt, shutdown và tải kéo dài chưa?

## 16. Kết luận

`tryLock(timeout, unit)` giúp giới hạn thời gian chờ lock và cho phép ứng dụng phản ứng khi không lấy được quyền sở hữu. Khi timeout, code phải coi thao tác là chưa được thực hiện và chọn chính sách phù hợp: từ chối sớm, fallback an toàn, đưa vào queue có giới hạn hoặc retry có deadline và backoff. Khi bị interrupt, cần giữ đúng semantics cancellation bằng cách truyền exception hoặc khôi phục cờ interrupt.

Timeout chỉ kiểm soát thời gian lấy lock; nó không tự giới hạn thời gian giữ lock và không thay thế thiết kế thứ tự lock, critical section ngắn hay quản lý tài nguyên. Hãy gắn thời gian chờ với deadline tổng, đo lock wait/hold, kiểm thử các đường timeout/interruption và chỉ dùng retry khi operation có thể thử lại an toàn. Cách làm này giúp tránh để một lock bận kéo dài thời gian giữ thread, request context và các tài nguyên runtime khác.
