# Tránh giữ lock trong khi gọi mạng hoặc thực hiện I/O chậm

## Vì sao lock không nên bao quanh một thao tác I/O?

Lock dùng để bảo vệ trạng thái dùng chung trong một khoảng thời gian ngắn. Khi một thread giữ lock rồi gọi HTTP service, truy vấn database, đọc file hoặc chờ socket, thời gian giữ lock phụ thuộc vào hệ thống bên ngoài. Một thao tác vốn chỉ mất vài mili giây có thể kéo dài vài giây do network timeout, retry, connection pool cạn hoặc downstream bị quá tải.

Trong thời gian đó, mọi thread cần cùng lock phải chờ dù phần lớn thời gian chủ sở hữu lock không thực hiện công việc CPU nào. Hệ quả là lock contention tăng, request latency lan truyền, worker bị chiếm, queue dài hơn và các tài nguyên khác như connection, buffer hoặc request context bị giữ lâu hơn.

Nguyên tắc thực hành là: **đọc và cập nhật trạng thái cần bảo vệ trong critical section ngắn; thực hiện I/O bên ngoài lock; sau khi I/O hoàn tất, lấy lock lại để kiểm tra trạng thái và commit kết quả**. Khi thả lock giữa chừng, trạng thái có thể thay đổi bởi thread khác, vì vậy cần version, generation, state transition hoặc cơ chế xác thực tương đương để tránh ghi kết quả cũ lên trạng thái mới.

## 1. Critical section nên bảo vệ điều gì?

Critical section là đoạn code truy cập hoặc thay đổi dữ liệu dùng chung mà cần tính nguyên tử hoặc invariant nhất quán. Ví dụ:

- Kiểm tra một job có đang ở trạng thái `READY` hay không.
- Chuyển job từ `READY` sang `IN_PROGRESS`.
- Cập nhật counter hoặc map dùng chung.
- Commit kết quả nếu nó vẫn thuộc đúng phiên xử lý.
- Thêm/xóa một phần tử khỏi cấu trúc dữ liệu không thread-safe.

Các thao tác sau thường không nên nằm trong critical section:

- Gọi HTTP, RPC hoặc message broker.
- Chờ database connection hoặc chạy query chậm.
- Đọc/ghi file, socket hoặc stream có thể block.
- `sleep`, `Future.get()` hoặc chờ một latch/future khác.
- Gọi callback/plugin do code bên ngoài cung cấp.
- Thực hiện serialization/compression lớn nếu có thể làm ngoài lock.

Một critical section tốt thường chỉ kiểm tra invariant, sao chép dữ liệu cần thiết, cập nhật trạng thái và trả quyền điều khiển nhanh chóng. Nếu cần xử lý CPU lâu, hãy xem xét snapshot bất biến, phân vùng dữ liệu hoặc tính toán ngoài lock rồi commit có kiểm tra.

### 1.1. Lock contention lan truyền như thế nào?

```mermaid
flowchart TD
    A[Thread A lấy lock] --> B[Gọi HTTP / DB khi vẫn giữ lock]
    B --> C[Downstream chậm hoặc timeout]
    C --> D[Lock tiếp tục bị giữ]
    E[Thread B cần cùng lock] --> F[BLOCKED / chờ]
    G[Thread C cần cùng lock] --> H[BLOCKED / chờ]
    D --> I[Queue và request latency tăng]
    F --> I
    H --> I
    I --> J[Worker, connection và memory bị giữ lâu hơn]
```

Một request chậm có thể biến thành bottleneck của toàn bộ nhóm request chỉ vì các request cùng cần một lock. Nếu thread đang giữ lock cũng giữ connection hoặc buffer, thời gian chờ còn làm giảm capacity của các pool liên quan.

### 1.2. Đừng nhầm `sleep()` với thao tác nhường lock

`Thread.sleep()` không tự giải phóng monitor hoặc `Lock`. Nếu gọi sleep khi đang ở trong `synchronized` hoặc đang giữ `ReentrantLock`, thread vẫn giữ lock trong thời gian ngủ.

`Object.wait()` giải phóng monitor của object trong lúc chờ và lấy lại monitor trước khi trả về. `Condition.await()` cũng nhả lock liên kết trong lúc chờ rồi reacquire trước khi tiếp tục. Hai API này dùng để chờ một điều kiện đồng bộ, không phải cách bọc một network call để biến I/O thành an toàn. Khi chờ I/O, hãy thực hiện I/O ngoài critical section.

## 2. Anti-pattern: giữ synchronized trong lúc gọi mạng

Ví dụ sau bảo vệ trạng thái bằng `synchronized`, nhưng giữ monitor trong suốt thời gian gọi remote service:

```java
final class ProfileService {
    private Profile cachedProfile;

    synchronized Profile refreshProfile(String userId) throws IOException {
        Profile latest = remoteClient.fetchProfile(userId);
        cachedProfile = latest;
        return latest;
    }
}
```

Nếu `fetchProfile()` mất 3 giây, mọi thread gọi `refreshProfile()` trên cùng instance phải chờ monitor. Một request bị timeout có thể khiến các request khác xếp hàng sau nó.

Vấn đề không nằm ở từ khóa `synchronized` tự thân. Vấn đề là phạm vi monitor bao trùm một thao tác có thời gian hoàn tất không kiểm soát được. Cũng cần lưu ý rằng `synchronized` là reentrant; việc cùng thread gọi lại method synchronized không làm giảm thời gian giữ monitor.

## 3. Mẫu an toàn: lấy snapshot, I/O ngoài lock, commit có kiểm tra

Một mẫu phổ biến gồm ba pha:

1. **Prepare dưới lock**: xác nhận trạng thái, đánh dấu công việc đang chạy, tạo snapshot bất biến và lấy generation/version.
2. **Execute ngoài lock**: gọi mạng hoặc I/O với timeout; không giữ lock của trạng thái dùng chung.
3. **Commit dưới lock**: lấy lock lại, xác nhận generation/version và trạng thái chưa bị thay đổi/hủy, rồi mới ghi kết quả.

```mermaid
flowchart TD
    A[Nhận yêu cầu] --> B[Lấy lock]
    B --> C[Kiểm tra trạng thái và tạo snapshot]
    C --> D[Đánh dấu IN_PROGRESS, tăng generation]
    D --> E[Nhả lock]
    E --> F[Gọi mạng / thực hiện I/O có timeout]
    F --> G[Lấy lock lại]
    G --> H{Generation và trạng thái còn khớp?}
    H -->|Có| I[Commit kết quả hoặc lỗi]
    H -->|Không| J[Bỏ kết quả đã cũ]
    I --> K[Nhả lock]
    J --> K
```

### 3.1. Ví dụ Java với ReentrantLock và generation

Ví dụ sau mô phỏng một job lấy dữ liệu từ remote service. `generation` giúp nhận diện kết quả thuộc lần xử lý nào; nếu job bị cancel hoặc bắt đầu lần mới, kết quả đến muộn sẽ không được commit.

```java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;
import java.util.concurrent.locks.ReentrantLock;

final class JobCoordinator {
    enum State { READY, IN_PROGRESS, COMPLETED, FAILED, CANCELLED }

    static final class Job {
        final String input;
        State state = State.READY;
        long generation;
        String result;
        String failureCode;

        Job(String input) {
            this.input = input;
        }
    }

    static final class Snapshot {
        final String input;
        final long generation;

        Snapshot(String input, long generation) {
            this.input = input;
            this.generation = generation;
        }
    }

    interface RemoteClient {
        String fetch(String input, Duration timeout) throws Exception;
    }

    private final ReentrantLock lock = new ReentrantLock();
    private final Map<String, Job> jobs = new HashMap<>();
    private final AtomicLong generationSequence = new AtomicLong();
    private final RemoteClient remoteClient;

    JobCoordinator(RemoteClient remoteClient) {
        this.remoteClient = remoteClient;
    }

    void add(String id, String input) {
        lock.lock();
        try {
            jobs.put(id, new Job(input));
        } finally {
            lock.unlock();
        }
    }

    void refresh(String id) {
        Snapshot snapshot;

        // Pha 1: đọc và thay đổi state trong critical section ngắn.
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job == null || job.state == State.IN_PROGRESS
                    || job.state == State.CANCELLED) {
                return;
            }

            long generation = generationSequence.incrementAndGet();
            job.generation = generation;
            job.state = State.IN_PROGRESS;
            job.failureCode = null;
            snapshot = new Snapshot(job.input, generation);
        } finally {
            lock.unlock();
        }

        // Pha 2: I/O ngoài lock. Client phải thực thi timeout thật sự.
        String response;
        try {
            response = remoteClient.fetch(
                    snapshot.input, Duration.ofSeconds(2));
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            commitFailure(id, snapshot.generation, "INTERRUPTED");
            return;
        } catch (Exception failure) {
            commitFailure(id, snapshot.generation, "REMOTE_IO");
            return;
        }

        // Pha 3: chỉ commit nếu kết quả vẫn thuộc lần chạy hiện tại.
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job == null || job.generation != snapshot.generation
                    || job.state != State.IN_PROGRESS) {
                return; // Kết quả đến muộn hoặc job đã bị thay đổi/hủy.
            }

            job.result = response;
            job.state = State.COMPLETED;
        } finally {
            lock.unlock();
        }
    }

    private void commitFailure(String id, long generation, String code) {
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job != null && job.generation == generation
                    && job.state == State.IN_PROGRESS) {
                job.failureCode = code;
                job.state = State.FAILED;
            }
        } finally {
            lock.unlock();
        }
    }

    void cancel(String id) {
        lock.lock();
        try {
            Job job = jobs.get(id);
            if (job != null && job.state == State.IN_PROGRESS) {
                job.generation = generationSequence.incrementAndGet();
                // Vô hiệu hóa mọi kết quả của lần chạy cũ.
                job.state = State.CANCELLED;
            }
        } finally {
            lock.unlock();
        }
    }
}
```

Ví dụ tập trung vào đồng bộ trạng thái; `RemoteClient` cần có timeout kết nối/đọc phù hợp và cơ chế hủy I/O nếu API hỗ trợ. `generation` ngăn response cũ ghi đè trạng thái mới, nhưng không tự dừng request đang chạy. Nếu cần dừng remote call, lưu handle/future cancellation theo generation và yêu cầu hủy ngoài lock.

### 3.2. Vì sao cần generation/version?

Khi nhả lock, thread khác có thể:

- Hủy job.
- Thay input hoặc cấu hình.
- Bắt đầu một lần refresh mới.
- Xóa job khỏi registry.
- Chuyển trạng thái sang lỗi hoặc hoàn tất bằng một đường khác.

Nếu thread đầu tiên quay lại và ghi kết quả mà không kiểm tra, nó có thể ghi đè trạng thái mới bằng dữ liệu cũ. Version/generation là một cách optimistic validation: chỉ commit nếu dữ liệu vẫn ở phiên bản mà thao tác đã đọc.

Có thể dùng `AtomicLong`, revision trong database, ETag/version của resource hoặc token attempt riêng. Điều quan trọng là version phải được kiểm tra nguyên tử cùng thao tác commit dưới cơ chế đồng bộ bảo vệ state.

## 4. Dùng immutable snapshot khi rời critical section

Sau khi nhả lock, thread thực hiện I/O không còn được bảo vệ bởi lock ban đầu. Vì vậy, không nên truyền một object mutable dùng chung ra ngoài rồi đọc/ghi nó trong lúc thread khác có thể thay đổi.

Thực hành tốt:

- Copy các field cần thiết vào snapshot bất biến.
- Dùng `record` hoặc class chỉ có field `final` nếu phiên bản JDK phù hợp.
- Với collection, tạo defensive copy hoặc dùng cấu trúc bất biến.
- Không giữ reference tới entity mutable đang được thread khác cập nhật.
- Khi commit, kiểm tra revision/state trước khi áp dụng kết quả.

Ví dụ với record từ JDK 16:

```java
record PaymentRequest(String paymentId, long amount, String currency) {}

PaymentRequest snapshot;
lock.lock();
try {
    Payment payment = payments.get(paymentId);
    snapshot = new PaymentRequest(
            payment.id(), payment.amount(), payment.currency());
} finally {
    lock.unlock();
}

// Dùng snapshot bên ngoài lock.
GatewayResult result = gateway.authorize(snapshot);
```

Nếu snapshot chứa array hoặc collection mutable, `final` chỉ cố định reference chứ không làm nội dung bất biến. Cần copy sâu phần dữ liệu có thể bị thay đổi đồng thời.

## 5. Không giữ lock trong lúc chờ connection hoặc transaction chậm

### 5.1. Connection pool acquisition cũng là một dạng chờ

Một lời gọi `dataSource.getConnection()` có thể chờ pool cấp connection. Nếu gọi trong critical section, thread giữ lock trong suốt thời gian chờ. Sau khi lấy được connection, query cũng có thể chậm vì lock database, scan lớn hoặc network.

Mẫu nên dùng:

1. Dưới lock, xác nhận state và tạo snapshot query.
2. Nhả lock.
3. Lấy connection với acquisition timeout và chạy transaction ngắn.
4. Đóng/return connection.
5. Lấy lock lại để commit state nếu version còn hợp lệ.

Không giữ application lock trong khi chờ pool. Cũng không giữ connection lâu hơn cần thiết trong lúc thực hiện tính toán hoặc gọi một dịch vụ khác.

### 5.2. Tránh giữ database transaction qua remote call

Một transaction có thể giữ row lock hoặc các resource database cho đến commit/rollback. Nếu mở transaction, cập nhật row rồi gọi HTTP service trước khi commit, lock database có thể bị giữ trong suốt thời gian remote call. Điều này làm tăng contention ở database và có thể gây deadlock giữa nhiều hệ thống.

Khi nghiệp vụ cần phối hợp database và remote service, cân nhắc:

- Commit trạng thái trung gian ngắn như `PENDING` trước khi gọi remote.
- Dùng outbox để ghi sự kiện cần gửi trong cùng transaction với thay đổi dữ liệu.
- Dùng saga/compensation khi quy trình nhiều bước không thể có một transaction nguyên tử.
- Sau remote response, mở transaction mới để xác thực version và commit trạng thái cuối.
- Dùng idempotency key để xử lý retry và response đến muộn.

Không thể tạo một transaction ACID duy nhất bao trùm database và HTTP call thông thường. Cần thiết kế state machine và khả năng phục hồi thay vì giữ lock/transaction mở trong thời gian mạng.

## 6. Lock timeout, interrupt và thời gian chờ

### 6.1. Dùng tryLock cho critical section có thể bỏ qua

`ReentrantLock.tryLock(timeout, unit)` cho phép chờ lock trong một khoảng giới hạn và có thể bị interrupt:

```java
if (!lock.tryLock(100, TimeUnit.MILLISECONDS)) {
    throw new BusyException("State đang được cập nhật");
}
try {
    updateSmallSharedState();
} finally {
    lock.unlock();
}
```

Đoạn code chỉ giữ lock cho cập nhật nhỏ. Nếu không lấy được lock, caller có thể trả lỗi busy, retry với backoff hoặc lên lịch lại. Không nên lấy lock bằng timeout rồi vẫn gọi remote service bên trong.

`tryLock()` không tham số trả ngay nếu lock không lấy được. Biến thể có timeout ném `InterruptedException`, nên caller phải xử lý hoặc khai báo exception và giữ đúng interrupt semantics.

### 6.2. Deadline tổng và timeout từng dependency

Một request có thể trải qua nhiều bước: lấy lock, lấy connection, query, gọi HTTP và commit. Nếu mỗi bước có timeout độc lập quá lớn, tổng thời gian có thể vượt deadline của request.

Hãy truyền deadline tổng và tính thời gian còn lại trước mỗi thao tác chờ. Dùng `System.nanoTime()` để đo deadline tương đối trong tiến trình; không dùng `currentTimeMillis()` để đo elapsed time vì đồng hồ tường có thể thay đổi.

Ví dụ:

```java
long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(3);

long remaining = deadline - System.nanoTime();
if (remaining <= 0) {
    throw new TimeoutException("Request deadline exceeded");
}

if (!lock.tryLock(remaining, TimeUnit.NANOSECONDS)) {
    throw new TimeoutException("Could not acquire state lock in time");
}
try {
    updateSmallSharedState();
} finally {
    lock.unlock();
}
```

Trong hệ thống thực tế, cần tính deadline theo cách tránh overflow và truyền phần thời gian còn lại cho connection acquisition, HTTP request và các bước tiếp theo.

## 7. Callback, Future và asynchronous I/O

### 7.1. Không gọi callback bên ngoài khi đang giữ lock

Callback có thể gọi ngược vào component hiện tại, lấy lock khác, thực hiện I/O hoặc chạy code không kiểm soát được. Nếu gọi callback trong critical section, có thể tạo lock inversion, reentrant side effect hoặc kéo dài thời gian giữ lock.

Mẫu an toàn là copy danh sách listener dưới lock, nhả lock rồi gọi từng listener:

```java
List<Listener> snapshot;
Event event;

lock.lock();
try {
    event = createEventFromState();
    snapshot = List.copyOf(listeners);
} finally {
    lock.unlock();
}

for (Listener listener : snapshot) {
    listener.onEvent(event);
}
```

Nếu listener có thể bị unregister sau khi snapshot được tạo, cần xác định semantics: listener đã được snapshot có được nhận event đang phát hay không. Nếu không, cần token/registration state hoặc cơ chế serialize event phù hợp. Không giữ lock chỉ để ép callback chạy đồng bộ.

### 7.2. CompletableFuture: hoàn thành future ngoài lock

Các continuation của `CompletableFuture` có thể chạy ngay trên thread hoàn thành future nếu dùng `thenApply`/`thenAccept` không chỉ định executor. Vì vậy, không nên gọi `complete()` trong critical section nếu continuation có thể chạy code bên ngoài hoặc block.

Mẫu:

1. Cập nhật state và lấy danh sách future/callback cần thông báo dưới lock.
2. Nhả lock.
3. Gọi `complete()` hoặc dispatch callback ngoài lock.

```java
CompletableFuture<Result> waiter;
Result result;

lock.lock();
try {
    result = computeSmallResultFromState();
    waiter = pendingWaiter;
    pendingWaiter = null;
} finally {
    lock.unlock();
}

if (waiter != null) {
    waiter.complete(result); // Continuation có thể chạy inline; hiện không giữ lock.
}
```

Nếu continuation thực hiện CPU nặng hoặc blocking I/O, dùng executor phù hợp để dispatch. Không mặc định `thenApplyAsync()` giải quyết mọi vấn đề: executor của continuation vẫn cần bounded capacity, timeout và rejection policy.

## 8. Tránh deadlock và lock-order inversion

Giữ lock trong lúc I/O không chỉ tăng thời gian chờ; nó còn tạo thêm khả năng deadlock nếu remote callback hoặc code khác cần một lock mà thread hiện tại đang giữ.

Ví dụ:

- Thread A giữ lock `orderLock`, gọi service B.
- Service B callback về ứng dụng và cần `customerLock`.
- Thread C giữ `customerLock`, gọi service A và cần `orderLock`.
- Hai thread chờ nhau tạo chu trình deadlock.

Các nguyên tắc:

- Không gọi code bên ngoài khi đang giữ lock nếu có thể tránh.
- Nếu phải lấy nhiều lock, xác định một thứ tự toàn cục và tuân thủ ở mọi nơi.
- Giữ critical section ngắn và không block.
- Dùng timeout/interruptible lock acquisition khi semantics cho phép.
- Tách trạng thái thành nhiều aggregate nhỏ hoặc partition để giảm lock chung.
- Dùng immutable snapshot và commit có version để giảm nhu cầu giữ lock dài.

Timeout không phải cách sửa deadlock về mặt thiết kế; nó chỉ giúp một số luồng thoát khỏi chờ vô hạn. Cần loại bỏ chu trình phụ thuộc hoặc giới hạn phạm vi lock.

## 9. Khi nào cần giữ lock qua nhiều bước?

Một số invariant thật sự yêu cầu một chuỗi cập nhật nguyên tử. Tuy nhiên, việc gọi network/I/O thường không thể trở thành một phần nguyên tử của lock trong tiến trình. Có thể thay bằng state machine:

| Trạng thái | Ý nghĩa | Chuyển trạng thái |
|---|---|---|
| `READY` | Có thể bắt đầu | `IN_PROGRESS` khi claim |
| `IN_PROGRESS` | Một attempt đang thực hiện I/O | `COMPLETED`, `FAILED`, `CANCELLED` |
| `COMPLETED` | Kết quả đã commit | Trạng thái kết thúc hoặc bước tiếp theo |
| `FAILED` | Attempt thất bại | `RETRY_WAIT` hoặc kết thúc |
| `RETRY_WAIT` | Đợi retry/backoff | `IN_PROGRESS` với generation mới |
| `CANCELLED` | Không nhận kết quả của attempt cũ | Trạng thái kết thúc |

Mỗi transition được bảo vệ bằng lock hoặc atomic compare-and-set. I/O chạy ngoài lock. Khi kết quả quay lại, kiểm tra attempt id/generation và deadline trước khi commit.

Với công việc cần đảm bảo không mất khi process crash, state machine phải được lưu bền vững trong database/message broker; lock trong JVM chỉ bảo vệ thread trong một process, không thay thế distributed coordination.

## 10. Quan sát lock hold time và I/O wait

Không chỉ đo số lần lock được lấy. Cần biết lock bị giữ bao lâu và thread đang làm gì trong khoảng đó.

| Metric/signal | Ý nghĩa |
|---|---|
| Lock wait time | Thời gian thread chờ lấy lock |
| Lock hold time | Thời gian từ lock acquisition đến unlock |
| Critical section duration | Thời gian phần code cần bảo vệ thực sự chạy |
| I/O duration | Thời gian HTTP/DB/file/socket operation |
| Queue wait | Thời gian task chờ worker hoặc dependency |
| Blocked/parked thread | Thread đang chờ monitor, lock hoặc synchronizer |
| Timeout/retry/cancel | Số thao tác không hoàn tất trong deadline |
| In-progress age | Tuổi của state đang chờ remote response |

### 10.1. Thread dump

Thread dump có thể cho thấy thread `BLOCKED` chờ intrinsic monitor và monitor owner; nhiều thread cùng chờ một monitor là tín hiệu lock contention. Với `ReentrantLock`, thread thường ở trạng thái `WAITING`/`PARKED` khi chờ synchronizer, nên cần đọc stack trace và synchronizer owner chứ không chỉ lọc `BLOCKED`.

Lấy nhiều snapshot cách nhau một khoảng để xác định thread có bị kẹt lâu hay chỉ chờ thoáng qua. Nếu stack trace của owner nằm trong HTTP client, JDBC, socket read hoặc file I/O trong lúc giữ lock, đó là dấu hiệu rõ cần thu hẹp critical section.

### 10.2. JFR và profiler

Java Flight Recorder có thể cung cấp sự kiện như Java Monitor Enter, Thread Park, socket read/write, file read/write, execution sample và một số sự kiện JDBC tùy JDK/instrumentation. Ghép thời gian lock wait với I/O event để xem lock bị giữ trong lúc downstream chậm.

Không phải mọi thư viện hoặc native I/O đều được JFR mô tả đầy đủ. Có thể cần tracing ở client, JDBC pool metrics hoặc profiler của thư viện.

### 10.3. Cảnh báo theo thời gian giữ lock

Có thể ghi histogram lock wait/hold time theo loại lock hoặc operation. Tránh log mỗi lần acquire ở tần suất cao vì logging tự nó có thể tạo contention. Dùng histogram, sampling và threshold cảnh báo. `ReentrantLock.getQueueLength()` chỉ là ước lượng quan sát, không dùng làm cơ chế admission hoặc đồng bộ.

## 11. Kiểm thử sau khi bỏ I/O khỏi lock

Một bản sửa không chỉ cần chạy qua happy path. Cần xác nhận state vẫn đúng khi có race giữa remote response và cancel/retry.

Các kịch bản nên có:

1. Remote call nhanh và thành công.
2. Remote call chậm gần hết timeout.
3. Remote call timeout hoặc ném exception.
4. Job bị cancel khi I/O đang chạy.
5. Một attempt mới bắt đầu trước khi response cũ quay về.
6. Hai request đồng thời cùng muốn refresh một job.
7. Callback/reentrant code cố truy cập cùng state.
8. Shutdown trong khi task đang chờ I/O.
9. Connection pool cạn hoặc downstream trả lỗi 5xx.
10. Tải tăng để đo lock wait/hold, p95/p99 và throughput.

Sau khi sửa, lock hold time phải gần với thời gian cập nhật state, không còn bao gồm thời gian mạng/I/O. Đồng thời xác nhận không có kết quả cũ ghi đè state mới, không có permit/resource lease bị trả sớm và task bị cancel không tiếp tục commit.

## 12. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi HTTP trong `synchronized` | Tất cả thread cần monitor phải chờ remote call | Snapshot/state transition, unlock, I/O, validate và commit |
| Chờ connection trong khi giữ lock | Lock bị giữ dù worker chưa bắt đầu query | Lấy connection ngoài lock với timeout |
| Giữ DB transaction qua HTTP call | Row lock/transaction kéo dài, tăng DB contention | Transaction ngắn, outbox/saga/state machine |
| Nhả lock rồi commit kết quả không kiểm tra version | Response cũ ghi đè state mới | Generation/revision và state validation |
| Truyền mutable object ra ngoài lock | Data race hoặc snapshot không nhất quán | Immutable snapshot/defensive copy |
| Gọi callback trong critical section | Reentrancy, lock inversion và hold time tăng | Snapshot listener rồi gọi ngoài lock |
| `CompletableFuture.complete()` trong lock | Continuation có thể chạy inline và block | Lấy future dưới lock, complete sau unlock |
| Dùng `Thread.sleep()` để chờ trong lock | Sleep không giải phóng lock | Chờ ngoài lock hoặc dùng Condition đúng mục đích |
| Chỉ thêm lock timeout | Request fail nhanh hơn nhưng thiết kế vẫn giữ lock qua I/O | Thu hẹp critical section và đặt timeout cho dependency |
| Cancel rồi release resource ngay | Task có thể vẫn đang dùng resource | Chỉ release sau khi task/I/O kết thúc an toàn |
| Dùng lock JVM cho công việc nhiều instance | Không bảo vệ state giữa các process | DB constraint, optimistic version, distributed coordination có fencing |

## 13. Checklist review critical section

Trước khi merge thay đổi có lock, hãy kiểm tra:

1. Lock bảo vệ invariant hoặc dữ liệu dùng chung cụ thể nào?
2. Có network, database, file, socket hoặc blocking call bên trong không?
3. Có chờ future, semaphore, latch, sleep hoặc callback trong khi giữ lock không?
4. Có thể tạo immutable snapshot và nhả lock trước khi I/O không?
5. Khi quay lại, có kiểm tra version/generation/state trước khi commit không?
6. Có xử lý response đến muộn sau cancel/retry không?
7. Timeout có được truyền qua các dependency và deadline tổng không?
8. Có release connection, buffer, permit và lock trong mọi đường lỗi không?
9. Có gọi code bên ngoài hoặc hoàn thành future trong critical section không?
10. Có lock ordering nhất quán và tránh lock inversion không?
11. Đã đo lock wait/hold time, I/O duration và p95/p99 trước/sau chưa?
12. Đã test race giữa success, timeout, cancellation, retry và shutdown chưa?

## Kết luận

Giữ lock trong khi gọi mạng hoặc thực hiện I/O chậm làm critical section phụ thuộc vào latency bên ngoài. Một remote call chậm có thể giữ monitor/lock lâu, chặn nhiều thread, làm queue tăng và kéo theo việc giữ connection, buffer cùng request context lâu hơn.

Hãy bảo vệ các transition trạng thái ngắn bằng lock, tạo snapshot bất biến, nhả lock trước I/O, rồi reacquire để xác minh generation/version và commit. Đặt timeout/deadline cho lock và dependency, xử lý cancellation/response muộn, không gọi callback hoặc hoàn thành future trong critical section, và đo lock hold/wait cùng I/O duration. Cách này giảm contention mà vẫn giữ tính đúng đắn của trạng thái và vòng đời tài nguyên.
