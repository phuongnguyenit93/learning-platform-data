# Giới hạn concurrency bằng permit theo tài nguyên

Một dịch vụ có thể nhận rất nhiều request đồng thời, nhưng các tài nguyên phía sau thường có capacity hữu hạn: database chỉ cho phép một số connection nhất định, remote API có giới hạn tải, native library có số operation an toàn, CPU chỉ có một lượng core nhất định và buffer pool chỉ giữ được một lượng bộ nhớ xác định. Nếu mọi request đều đi tiếp mà không có admission control, hệ thống có thể tạo backlog, giữ tài nguyên quá lâu, tăng latency và cuối cùng làm cạn connection, thread hoặc memory.

Semaphore cung cấp một cách giới hạn số operation cùng lúc bằng **permit**. Mỗi permit đại diện cho một phần capacity được phép sử dụng. Một operation phải lấy permit trước khi dùng tài nguyên và trả permit sau khi hoàn tất việc sử dụng. Khi hết permit, operation có thể chờ, thử lại sau hoặc bị từ chối theo chính sách của service.

Giới hạn concurrency bằng permit không chỉ là tạo một semaphore với con số tùy ý. Cần xác định tài nguyên nào đang được bảo vệ, thời gian permit được giữ, capacity thực tế, queue và timeout, cách xử lý cancellation, cùng phạm vi giới hạn trên nhiều replica. Bài học này trình bày cách thiết kế permit để bảo vệ tài nguyên runtime và giữ tiến triển của tác vụ.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là kiểm soát tải đồng thời trước các tài nguyên hữu hạn như CPU, heap/off-heap buffer, database connection, HTTP connection, socket và native operation; đồng thời tránh permit leak, queue không giới hạn và starvation.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích permit và cách Semaphore giới hạn số operation đồng thời.
- Phân biệt concurrency limit, rate limit và queue capacity.
- Chọn vị trí acquire/release theo vòng đời sử dụng tài nguyên.
- Dùng acquire(), tryAcquire() và tryAcquire(timeout) đúng ngữ nghĩa.
- Bảo đảm permit được trả đúng một lần khi thành công, lỗi, timeout hoặc cancellation.
- Chọn fairness phù hợp với throughput và yêu cầu tiến triển.
- Thiết kế giới hạn riêng cho database, HTTP, native, CPU và buffer.
- Tính capacity theo workload, số replica và thời gian giữ tài nguyên.
- Phối hợp permit với connection pool, bounded queue, backpressure và virtual threads.
- Quan sát permit wait, utilization, rejection và resource saturation.

## 1. Concurrency là gì và vì sao cần giới hạn?

Concurrency là số operation đang diễn ra hoặc đang giữ tài nguyên cùng một thời điểm. Nó khác với tốc độ request đến trong một giây.

Ví dụ, một service nhận 1.000 request/giây. Nếu mỗi request giữ một database connection trung bình 50 ms, số query đang chạy trung bình có thể vào khoảng:

1.000 query/giây × 0,05 giây = **50 query đồng thời**.

Nếu database chỉ có capacity an toàn cho 30 query đồng thời từ service này, việc cho phép 50 query cùng chạy có thể làm database quá tải. Các request còn lại nên chờ trong giới hạn hoặc bị từ chối sớm.

### 1.1. Tài nguyên có capacity hữu hạn

| Tài nguyên | Đơn vị capacity có thể giới hạn | Rủi ro khi vượt capacity |
|---|---|---|
| Database | Connection hoặc query đồng thời | Connection pool cạn, lock contention, DB quá tải |
| Remote HTTP API | Request đang in-flight | Rate/connection limit, timeout dây chuyền |
| Native library | Native operation đồng thời | Thread/carrier bị giữ, native state không an toàn |
| CPU | Công việc CPU-bound đang chạy | Context switching, CPU saturation, latency tăng |
| Buffer/off-heap | Buffer đang được mượn hoặc xử lý | Native memory tăng, OOM hoặc buffer pool cạn |
| File/socket | Operation hoặc handle đang mở | Cạn file descriptor, socket backlog |
| Batch worker | Job đang xử lý | Heap retention, queue tăng, tài nguyên bị giữ lâu |

Không nên dùng một semaphore duy nhất cho mọi tài nguyên. Database, remote API và CPU có capacity khác nhau; mỗi loại cần giới hạn và metric riêng.

### 1.2. Concurrency limit không phải rate limit

- **Concurrency limit** giới hạn số operation đang hoạt động cùng lúc.
- **Rate limit** giới hạn số operation được bắt đầu trong một đơn vị thời gian.
- **Queue capacity** giới hạn số operation được phép chờ.

Một semaphore với 20 permit cho phép tối đa 20 operation giữ permit đồng thời. Nếu mỗi operation hoàn tất rất nhanh, số request bắt đầu mỗi giây vẫn có thể rất lớn. Muốn giới hạn 100 request/giây, cần rate limiter hoặc token bucket bên cạnh concurrency limit.

Queue capacity cũng là giới hạn riêng. Semaphore không tự giới hạn số thread đang chờ acquire; nếu hàng triệu request cùng chờ, chúng vẫn có thể giữ request context và memory. Cần admission control hoặc bounded queue ở tầng trước.

## 2. Permit và Semaphore

Java cung cấp java.util.concurrent.Semaphore để quản lý một số permit. Khi operation gọi acquire(), semaphore giảm số permit khả dụng. Nếu không còn permit, thread phải chờ. Khi operation gọi release(), permit được trả lại để operation khác có thể tiếp tục.

### 2.1. Semaphore giới hạn N operation

Ví dụ, semaphore có 12 permit:

~~~java
Semaphore dbPermits = new Semaphore(12);
~~~

Tối đa 12 operation có thể giữ permit cùng lúc. Operation thứ 13 phải chờ hoặc bị từ chối tùy cách gọi API.

Semaphore không tự tạo database connection, không kiểm tra query có thực sự kết thúc và không gắn permit với một thread cụ thể. Ứng dụng chịu trách nhiệm chỉ cấp permit trước khi dùng tài nguyên và trả permit sau khi hoàn tất.

### 2.2. Semaphore khác Lock

Lock thường bảo vệ một critical section và có ownership theo thread: thread đã lock phải unlock đúng cách. Semaphore biểu diễn số slot capacity và không ràng buộc release với thread đã acquire.

Điểm này hữu ích khi một operation bắt đầu ở thread này nhưng hoàn tất hoặc cleanup ở thread khác. Tuy nhiên, vì Semaphore không kiểm tra ownership, code có thể vô tình release quá số permit ban đầu. Phải quản lý ownership của permit ở cấp operation.

### 2.3. Binary semaphore

Semaphore có một permit có thể dùng như cơ chế tín hiệu hoặc loại trừ tương hỗ đơn giản, nhưng không có semantics ownership giống Lock. Nếu cần mutual exclusion với ownership, điều kiện reentrancy hoặc condition variable, hãy cân nhắc ReentrantLock hoặc monitor.

Với mục tiêu giới hạn capacity nhiều operation đồng thời, dùng semaphore có số permit lớn hơn một thường rõ ràng hơn.

## 3. Acquire và release đúng vòng đời

Nguyên tắc quan trọng nhất: **chỉ release nếu operation đã acquire thành công, và release đúng một lần khi không còn sử dụng tài nguyên**.

### 3.1. acquire() với try/finally

~~~java
private final Semaphore dbPermits = new Semaphore(20);

public Result query(Request request) throws SQLException, InterruptedException {
    dbPermits.acquire();
    try {
        return database.query(request);
    } finally {
        dbPermits.release();
    }
}
~~~

Nếu database query trả về bình thường hoặc ném exception, finally vẫn trả permit. Nếu acquire() bị interrupt trước khi lấy được permit, luồng điều khiển chưa vào khối try, nên không release nhầm.

### 3.2. Tại sao release quá sớm là sai?

~~~java
dbPermits.acquire();
boolean permitHeld = true;
try (Connection connection = dataSource.getConnection()) {
    dbPermits.release(); // Sai: connection vẫn đang được sử dụng
    permitHeld = false;
    return executeQuery(connection);
} finally {
    if (permitHeld) {
        dbPermits.release();
    }
}
~~~

Permit phải đại diện cho thời gian tài nguyên thực sự bị chiếm. Nếu trả permit ngay sau khi lấy connection, operation khác có thể vào dù connection/query cũ vẫn đang chạy. Khi đó giới hạn concurrency không còn phản ánh capacity thật.

Nếu semaphore bảo vệ việc sử dụng connection, release sau khi connection đã được trả về pool. Nếu chỉ bảo vệ giai đoạn lấy connection, cần đặt tên và mục tiêu semaphore rõ ràng để không nhầm với giới hạn query in-flight.

### 3.3. Không release nếu chưa acquire

Mẫu lỗi:

~~~java
try {
    semaphore.acquire();
    doWork();
} finally {
    semaphore.release();
}
~~~

Nếu acquire() ném InterruptedException, finally vẫn chạy và release một permit chưa từng lấy. Số permit khả dụng có thể tăng vượt capacity ban đầu.

Mẫu đúng là đặt acquire trước khối try/finally hoặc dùng cờ thể hiện permit đã lấy thành công:

~~~java
boolean acquired = false;
try {
    semaphore.acquire();
    acquired = true;
    doWork();
} finally {
    if (acquired) {
        semaphore.release();
    }
}
~~~

Mẫu đầu tiên thường gọn và dễ kiểm tra hơn khi acquire chỉ có một bước. Cờ acquired hữu ích khi logic acquisition phức tạp hoặc permit được lấy ở nhiều nhánh.

### 3.4. Permit handle để giảm lỗi release

Có thể đóng gói permit thành một handle AutoCloseable:

~~~java
final class Permit implements AutoCloseable {
    private final Semaphore semaphore;
    private boolean closed;

    private Permit(Semaphore semaphore) {
        this.semaphore = semaphore;
    }

    static Permit acquire(Semaphore semaphore) throws InterruptedException {
        semaphore.acquire();
        return new Permit(semaphore);
    }

    @Override
    public void close() {
        if (!closed) {
            closed = true;
            semaphore.release();
        }
    }
}
~~~

Sử dụng:

~~~java
try (Permit ignored = Permit.acquire(dbPermits)) {
    return database.query(request);
}
~~~

Ví dụ minh họa cần được mở rộng nếu handle có thể được đóng từ nhiều thread; khi đó trạng thái đóng cần đồng bộ hoặc dùng AtomicBoolean. Không chia sẻ cùng một Permit handle cho nhiều owner nếu chưa thiết kế semantics rõ.

## 4. Chọn acquire() hay tryAcquire()

Semaphore cung cấp nhiều cách lấy permit. Chọn API dựa trên chính sách chờ và deadline của request.

| API | Hành vi | Khi phù hợp |
|---|---|---|
| acquire() | Chờ vô thời hạn tới khi có permit hoặc bị interrupt | Task nền có thể chờ và có lifecycle rõ |
| acquireUninterruptibly() | Chờ không phản hồi interrupt trong lúc chờ | Chỉ dùng khi thật sự cần semantics này |
| tryAcquire() | Trả về ngay true/false | Admission fail-fast |
| tryAcquire(timeout, unit) | Chờ tối đa thời gian chỉ định | Request có deadline hoặc timeout |
| release() | Trả một permit | Sau khi hoàn tất sử dụng tài nguyên |

### 4.1. Fail-fast với tryAcquire()

~~~java
if (!dbPermits.tryAcquire()) {
    throw new ServiceOverloadedException("Database concurrency limit reached");
}
try {
    return database.query(request);
} finally {
    dbPermits.release();
}
~~~

Fail-fast phù hợp khi request không thể chờ mà vẫn đáp ứng SLO, hoặc khi cần bảo vệ dependency khỏi backlog. Tầng API có thể trả trạng thái quá tải phù hợp, ví dụ HTTP 429 hoặc 503 tùy semantics của service.

### 4.2. Chờ có giới hạn

~~~java
boolean acquired = dbPermits.tryAcquire(150, TimeUnit.MILLISECONDS);
if (!acquired) {
    throw new ServiceOverloadedException("Timed out waiting for database permit");
}

try {
    return database.query(request);
} finally {
    dbPermits.release();
}
~~~

Timeout 150 ms là ví dụ. Chọn thời gian chờ từ deadline còn lại của request, latency SLO và thời gian dự kiến sử dụng tài nguyên. Không đặt queue wait dài hơn thời gian còn lại để xử lý request.

### 4.3. Fairness

~~~java
Semaphore fairDbPermits = new Semaphore(20, true);
Semaphore throughputDbPermits = new Semaphore(20, false);
~~~

Semaphore fair cố gắng cấp permit theo thứ tự FIFO cho các thread đang chờ tại điểm nội bộ của semaphore. Fairness có thể giảm starvation nhưng có thể giảm throughput do tăng chi phí điều phối và hạn chế barging.

Semaphore non-fair thường có throughput tốt hơn nhưng một thread chờ lâu có thể bị các thread mới liên tục lấy permit trước.

Lưu ý: tryAcquire() không tham số không tuân theo fairness policy và có thể lấy permit ngay cả khi có thread khác đang chờ. Nếu cần tôn trọng fairness khi chờ, dùng tryAcquire(timeout, unit) với timeout phù hợp hoặc acquire().

### 4.4. Interrupt khi đang chờ permit

acquire() và tryAcquire(timeout, unit) có thể ném InterruptedException. Khi request bị hủy hoặc service shutdown, cần truyền interruption đúng cách:

~~~java
try {
    dbPermits.acquire();
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
}
~~~

Nếu method có thể khai báo throws InterruptedException, ưu tiên truyền exception lên tầng quản lý lifecycle. Nếu chuyển thành exception nghiệp vụ, giữ lại interrupt status khi cần để tầng trên có thể nhận biết cancellation.

Không dùng acquireUninterruptibly() như cách né xử lý interruption. Nó có thể khiến task đã bị hủy tiếp tục chờ tài nguyên.

## 5. Permit phải bảo vệ đúng tài nguyên

Mỗi semaphore nên có tên, capacity và vòng đời tương ứng với tài nguyên được bảo vệ. Đừng đặt một semaphore chung trước toàn bộ request nếu chỉ một dependency đang quá tải; cách đó có thể chặn cả công việc không liên quan.

### 5.1. Database query concurrency

Semaphore có thể giới hạn số query đang chạy hoặc số operation đồng thời truy cập một database. Nếu connection pool đã giới hạn connection, semaphore bổ sung chỉ cần thiết khi muốn giới hạn thấp hơn pool capacity hoặc bảo vệ một nhóm query cụ thể.

Tránh cấu hình semaphore lớn hơn connection pool rồi để nhiều worker giữ permit trong khi chờ connection. Khi đó semaphore không còn bảo vệ database query capacity; nó chỉ tạo một hàng chờ khác.

### 5.2. Remote HTTP API

Permit có thể giới hạn số HTTP calls đang in-flight tới một dependency:

~~~java
private final Semaphore partnerPermits = new Semaphore(40);

Response callPartner(Request request) throws IOException, InterruptedException {
    if (!partnerPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new PartnerOverloadedException();
    }
    try {
        return httpClient.send(request);
    } finally {
        partnerPermits.release();
    }
}
~~~

HTTP client connection pool và semaphore có thể cùng tồn tại nhưng phải có capacity tương thích. Semaphore giới hạn call in-flight; connection pool giới hạn kết nối được cấp. Nếu HTTP/2 multiplexing được dùng, số connection không nhất thiết bằng số request đồng thời.

### 5.3. Native operation

Native call có thể giữ carrier hoặc native thread trong lúc chạy. Semaphore đặt trước native call giới hạn số operation đồng thời và bảo vệ thư viện:

~~~java
private final Semaphore nativePermits = new Semaphore(8);

int readDevice(byte[] target) throws InterruptedException {
    nativePermits.acquire();
    try {
        return nativeDevice.read(target);
    } finally {
        nativePermits.release();
    }
}
~~~

Permit chỉ được trả khi native call đã thực sự kết thúc hoặc thư viện xác nhận operation không còn sử dụng tài nguyên. Timeout ở caller không tự chứng minh native call đã dừng.

### 5.4. CPU-bound work

CPU-bound task cần giới hạn theo số core và CPU quota thực tế. Có thể dùng semaphore để giới hạn số công việc CPU-bound đang chạy, nhưng executor với số worker cố định thường đã cung cấp giới hạn concurrency tự nhiên.

Không tạo một semaphore lớn rồi cho hàng nghìn platform threads chạy CPU-bound cùng lúc. Điều đó tăng context switching và contention mà không tăng số CPU cycles khả dụng.

Với container, số CPU khả dụng có thể bị giới hạn bởi cgroup quota/cpuset; đừng chỉ dùng số core vật lý của host.

### 5.5. Buffer và off-heap memory

Nếu buffer pool quản lý N buffer cùng kích thước, permit có thể đại diện cho một buffer đang được mượn:

~~~java
Semaphore bufferPermits = new Semaphore(64);

BufferLease borrowBuffer() throws InterruptedException {
    bufferPermits.acquire();
    try {
        ByteBuffer buffer = bufferPool.borrow();
        return new BufferLease(buffer, bufferPermits, bufferPool);
    } catch (RuntimeException | Error e) {
        bufferPermits.release();
        throw e;
    }
}
~~~

BufferLease.close() cần trả buffer về pool và release permit đúng một lần, kể cả khi việc trả buffer ném exception. Trong hệ thống thực tế nên đóng gói thao tác này thành một ownership handle an toàn, tránh caller release permit nhưng quên trả buffer hoặc ngược lại.

Với buffer có kích thước khác nhau, một permit cho mỗi buffer không giới hạn chính xác byte. Có thể dùng weighted permits hoặc byte budget để giới hạn tổng dung lượng được mượn. Semaphore chuẩn nhận số permit nguyên; acquire(n) yêu cầu đủ n permit như một thao tác, còn việc gọi acquire() nhiều lần riêng lẻ có thể giữ một phần permit trong lúc chờ phần còn lại. Nếu cần nhiều permit, hãy chọn số lượng trước, dùng acquire(n) khi phù hợp và trả đủ số permit đã lấy trong cùng một vòng đời.

## 6. Đặt permit ở đúng ranh giới của tài nguyên

Vị trí acquire quyết định phần nào được giới hạn. Acquire quá sớm khiến permit bị giữ trong khi task còn xử lý việc không liên quan; acquire quá muộn khiến dependency đã bị gọi trước khi capacity được bảo vệ.

Ví dụ request có các bước:

1. Parse và validate request.
2. Lấy database permit.
3. Mượn connection.
4. Chạy query.
5. Trả connection.
6. Trả database permit.
7. Serialize response.

Nếu semaphore bảo vệ query concurrency, acquire ngay trước khi mượn connection/query và release sau khi connection được trả. Không giữ permit trong lúc serialize response nếu bước đó không dùng database.

### 6.1. Permit theo resource lease

Một permit thường nên gắn với resource lease:

- Acquire permit.
- Lấy resource từ pool.
- Sử dụng resource.
- Trả resource về pool.
- Release permit.

Nếu pool tự quản lý capacity và wait queue, semaphore bổ sung có thể không cần thiết. Tránh hai tầng admission có timeout khác nhau mà không có lý do, vì chúng tạo queueing delay khó phân tích.

### 6.2. Nested permits và thứ tự acquire

Một request có thể cần cả permit database và permit remote API. Nếu task giữ permit A trong khi chờ permit B, nhiều task có thể tạo deadlock hoặc giảm capacity hiệu dụng.

Ví dụ:

- Task 1 giữ DB permit và chờ HTTP permit.
- Task 2 giữ HTTP permit và chờ DB permit.
- Cả hai nhóm permit đều không còn slot trống.

Các cách giảm rủi ro:

- Không giữ permit của tài nguyên A trong lúc chờ tài nguyên B nếu có thể tách bước.
- Định nghĩa thứ tự acquire thống nhất cho mọi code path.
- Dùng timeout và cancellation để thoát khỏi chờ vô hạn.
- Tránh acquire một phần nhiều permit rồi chờ phần còn lại.
- Theo dõi thời gian giữ permit và số operation chờ theo từng resource.

### 6.3. Không giữ permit qua retry/backoff

Nếu remote call thất bại và cần retry sau 500 ms, trả permit trước khi ngủ/backoff. Giữ permit trong thời gian chờ retry làm giảm capacity của dependency dù không có request đang được xử lý.

Mỗi lần retry nên acquire permit mới, tuân theo rate limit và deadline tổng của request.

## 7. Concurrency budget và Little’s Law

Little’s Law liên hệ số lượng công việc trung bình trong hệ thống với tốc độ đến và thời gian ở trong hệ thống:

**L = λ × W**

Trong đó:

- L: số operation trung bình đang ở trong hệ thống.
- λ: throughput trung bình (operation/giây).
- W: thời gian trung bình trong hệ thống (giây).

Ví dụ, database xử lý trung bình 400 query/giây và thời gian query trung bình 50 ms:

400 × 0,05 = **20 query đang chạy trung bình**.

Nếu đặt 20 permit, hệ thống có thể không còn headroom cho burst hoặc biến động thời gian query. Capacity nên được xác nhận bằng load test và metric database; Little’s Law giúp ước lượng điểm bắt đầu, không phải công thức chọn limit cuối cùng.

### 7.1. Capacity theo replica

Semaphore trong một JVM thường chỉ giới hạn process đó. Nếu có 4 replica và mỗi replica cho phép 20 query đồng thời, tổng concurrency lý thuyết của service có thể lên tới:

4 × 20 = **80 query đồng thời**.

Nếu database chỉ dành 60 slot cho service, mỗi replica cần giới hạn thấp hơn hoặc cần một cơ chế quota phân phối toàn cụm. Khi autoscaling tăng replica, tổng permit cũng tăng nếu không tính lại budget.

### 7.2. Chừa capacity cho hệ thống

Database có thể còn workload khác, migration, monitoring và admin traffic. Không dành toàn bộ connection budget cho một service.

Ví dụ, nếu database chịu được 100 connection hoạt động và cần giữ 20 slot cho workload khác, service có budget tối đa 80. Nếu có 4 replica, mỗi replica có thể bắt đầu ở 20 permit, sau đó điều chỉnh theo traffic distribution và connection pool.

Phải tính cả:

- Replica tối đa khi autoscaling.
- Connection pool size mỗi replica.
- Background jobs và scheduled tasks.
- Retry traffic.
- Rolling deployment khi old/new replicas cùng chạy.
- Traffic lệch giữa các replica.

### 7.3. Per-tenant và bulkhead

Một semaphore toàn service bảo vệ tổng capacity nhưng một tenant lớn vẫn có thể chiếm hết permit. Có thể kết hợp:

- Global semaphore cho tổng capacity.
- Per-tenant semaphore hoặc quota cho fairness giữa tenant.
- Rate limit theo tenant để hạn chế tốc độ.
- Bulkhead riêng cho nhóm dependency hoặc workload.

Nếu dùng cả global và tenant permit, phải xác định thứ tự acquire và trả lại permit khi lần acquire thứ hai thất bại. Không để tenant permit bị giữ trong khi chờ global permit quá lâu nếu điều đó làm giảm fairness.

## 8. Queue, timeout và backpressure

Semaphore giới hạn số operation đang giữ permit, nhưng không tự giới hạn số thread đang chờ. Hệ thống cần quyết định task nào được chờ và chờ bao lâu.

### 8.1. Admission trước khi tạo backlog

Nếu service nhận request nhanh hơn capacity của dependency, chờ tất cả request trên virtual threads vẫn giữ:

- Request object và payload.
- Context, trace và authentication state.
- Deadline và callback.
- Một số buffer hoặc tài nguyên đã được cấp phát trước đó.

Vì vậy, nên kiểm tra admission sớm trước khi tạo object graph lớn hoặc chiếm tài nguyên khác. Nếu không thể chờ, trả lỗi quá tải có kiểm soát.

### 8.2. Timeout theo deadline tổng

Một request có thể có deadline tổng 800 ms. Nếu đã dùng 300 ms để parse/authenticate, chỉ còn 500 ms cho permit wait, database query và response.

Không cấp timeout riêng 500 ms cho permit rồi tiếp tục thêm 800 ms cho query. Hãy truyền deadline và tính thời gian còn lại bằng monotonic clock:

~~~java
long deadline = System.nanoTime() + TimeUnit.MILLISECONDS.toNanos(800);

long remaining = deadline - System.nanoTime();
if (remaining <= 0 ||
        !dbPermits.tryAcquire(remaining, TimeUnit.NANOSECONDS)) {
    throw new ServiceOverloadedException();
}

try {
    long queryBudget = deadline - System.nanoTime();
    if (queryBudget <= 0) {
        throw new TimeoutException("Request deadline exceeded");
    }
    return database.query(request, queryBudget);
} finally {
    dbPermits.release();
}
~~~

Ví dụ giả định API database nhận timeout theo thời gian còn lại. Trong hệ thống thật, phải chuyển remaining time sang đơn vị và timeout mà driver hỗ trợ, đồng thời kiểm tra query có thực sự bị hủy khi timeout không.

### 8.3. Backpressure và rejection

Khi không lấy được permit trong thời gian cho phép, các lựa chọn gồm:

- Trả lỗi quá tải để caller retry có backoff.
- Đưa task vào bounded queue nếu công việc có thể chờ.
- Giảm tốc độ producer bằng backpressure.
- Load shedding cho workload ít ưu tiên.
- Chuyển sang degraded response nếu nghiệp vụ cho phép.

Không retry ngay lập tức trong vòng lặp khi permit không có. Retry storm có thể làm dependency quá tải hơn.

### 8.4. Virtual threads không xóa memory cost của waiting

Virtual thread có thể park khi chờ semaphore mà không giữ carrier trong các đường chờ hỗ trợ unmount. Nhưng mỗi virtual thread vẫn có stack chunk, request context và object graph. Hàng trăm nghìn virtual threads chờ permit có thể làm heap tăng và latency xấu đi.

Kết hợp virtual threads với admission limit, bounded queue hoặc giới hạn số request in-flight. Dễ tạo nhiều virtual threads không có nghĩa nên nhận vô hạn request.

## 9. Xử lý cancellation và timeout đúng cách

Nếu task bị hủy khi đang chờ permit:

- acquire() hoặc tryAcquire(timeout) có thể ném InterruptedException.
- Nếu chưa acquire thành công, task không được release permit.
- Nếu đã acquire, phải release sau khi tài nguyên không còn được sử dụng.

Nếu task bị hủy khi đang sử dụng resource, interrupt không nhất thiết dừng native call hoặc JDBC operation. Phải xác nhận operation đã kết thúc trước khi trả permit và resource.

### 9.1. Cancellation trước khi acquire

~~~java
boolean acquired = false;
try {
    dbPermits.acquire();
    acquired = true;
    return database.query(request);
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
    throw new RequestCancelledException(e);
} finally {
    if (acquired) {
        dbPermits.release();
    }
}
~~~

Nếu interrupt xảy ra trong lúc acquire, cờ acquired vẫn false và không release. Nếu task đã lấy permit, khối finally trả lại sau khi query kết thúc hoặc ném lỗi.

### 9.2. Timeout của caller không đồng nghĩa operation đã dừng

Nếu caller timeout khi đang chờ Future của một database/native operation, operation có thể vẫn chạy ở worker khác. Không release permit ở caller chỉ vì caller hết thời gian chờ; permit thuộc operation thực tế và phải được trả bởi code sở hữu resource khi operation kết thúc.

Thiết kế handle/lease để callback hoàn tất, finally của worker hoặc completion stage trả permit đúng thời điểm. Tránh để caller và worker cùng release một permit.

## 10. Fairness, starvation và throughput

Fair semaphore cố gắng cấp permit theo thứ tự chờ, giảm khả năng một nhóm thread mới liên tục vượt lên trước nhóm chờ lâu. Tuy nhiên, fairness có thể giảm throughput do điều phối nghiêm ngặt hơn.

### 10.1. Khi nào cần fairness?

Fairness có thể phù hợp khi:

- Các tenant hoặc request class cần cơ hội phục vụ công bằng.
- Task có thời gian chờ lâu không được phép bị bỏ đói.
- Workload có burst từ nhiều producer và yêu cầu thứ tự chờ gần FIFO.

Non-fair có thể phù hợp khi:

- Throughput là ưu tiên và thời gian chờ được giới hạn bằng timeout.
- Có admission control hoặc quota riêng cho từng nhóm.
- Workload ngắn và starvation không phải vấn đề thực tế.

### 10.2. Fair semaphore không bảo đảm end-to-end fairness

Semaphore chỉ điều phối tại điểm acquire. Sau khi lấy permit, operation có thể có thời gian sử dụng tài nguyên rất khác nhau. Fairness của semaphore không bảo đảm:

- Mỗi tenant có throughput bằng nhau.
- Mỗi request có latency giống nhau.
- Downstream scheduler hoặc database cũng FIFO.
- Một operation dài không chiếm permit lâu hơn operation ngắn.

Nếu cần fairness theo tenant hoặc priority, cần quota và scheduling policy ở tầng admission/queue.

## 11. Nhiều loại permit và tránh deadlock

Khi operation cần nhiều tài nguyên cùng lúc, cần quản lý thứ tự và ownership rõ.

Ví dụ, xử lý ảnh cần CPU permit, buffer permit và native codec permit. Nếu task giữ CPU permit trong khi chờ buffer, CPU slot có thể bị lãng phí.

Các nguyên tắc:

1. Acquire permit sát thời điểm cần tài nguyên.
2. Trả permit ngay khi hoàn tất sử dụng tài nguyên tương ứng.
3. Tránh giữ permit A trong lúc chờ permit B nếu có thể chia nhỏ pipeline.
4. Nếu buộc phải lấy nhiều permit, dùng thứ tự toàn cục nhất quán.
5. Có timeout hoặc cancellation cho mọi bước chờ.
6. Nếu bước acquire sau thất bại, trả ngay mọi permit đã lấy trước đó.

### 11.1. Mẫu rollback khi lấy nhiều permit

~~~java
boolean cpuAcquired = false;
boolean bufferAcquired = false;
try {
    cpuPermits.acquire();
    cpuAcquired = true;

    bufferPermits.acquire();
    bufferAcquired = true;

    processImage();
} finally {
    if (bufferAcquired) {
        bufferPermits.release();
    }
    if (cpuAcquired) {
        cpuPermits.release();
    }
}
~~~

Ví dụ này trả permit theo thứ tự ngược với thứ tự acquire. Tuy nhiên, nếu processImage() chỉ dùng CPU trong một phần và buffer trong phần khác, nên chia pipeline để không giữ cả hai permit lâu hơn cần thiết.

## 12. Điều chỉnh capacity và thay đổi tải

Semaphore chuẩn có số permit ban đầu nhưng không có API cấu hình capacity động theo cách thay thế nguyên tử. Có thể release thêm permit, nhưng giảm capacity phức tạp hơn vì không thể thu hồi permit đang được operation giữ.

### 12.1. Không dùng drainPermits để resize tùy tiện

drainPermits() lấy toàn bộ permit hiện còn khả dụng. Nó không lấy lại permit đang được giữ bởi operation. Dùng nó như một thao tác resize đơn giản có thể gây trạng thái khó hiểu và phá vỡ invariant capacity.

Nếu cần thay đổi giới hạn động:

- Dùng controller quản lý admission và capacity ở một abstraction riêng.
- Giảm cấp phát permit mới trong khi các operation hiện tại hoàn tất tự nhiên.
- Tính lại capacity theo replica/tenant khi autoscaling.
- Ghi nhận capacity hiện tại, in-flight count và thời gian chuyển trạng thái.

### 12.2. Không tăng permit để chữa queue dài nếu dependency đang bão hòa

Nếu database CPU hoặc lock wait đã cao, tăng permit có thể làm database nhận thêm công việc và latency tệ hơn. Trước khi tăng concurrency, xác định bottleneck:

- DB CPU, connection wait, lock contention hoặc I/O.
- Remote API rate limit hoặc latency.
- CPU quota và runnable queue.
- Native call duration.
- Buffer pool wait và memory pressure.

Điều chỉnh permit dựa trên capacity đo được và SLO, không dựa chỉ vào queue depth.

## 13. Quan sát và cảnh báo

Semaphore cần metric ở cả điểm chờ và điểm sử dụng tài nguyên.

### 13.1. Metric gợi ý

| Metric | Ý nghĩa |
|---|---|
| Configured permits | Capacity cấu hình |
| Available permits | Permit còn khả dụng tại thời điểm đo |
| In-flight operations | Số operation đang giữ permit |
| Acquire wait duration | Thời gian chờ permit |
| Acquire timeout count | Số lần không lấy được permit trong deadline |
| Rejection count | Số operation bị từ chối do quá tải |
| Resource utilization | Mức sử dụng thực tế của dependency |
| Hold duration | Thời gian operation giữ permit |
| Queue depth | Số task đang chờ ở queue riêng |
| Cancellation/interruption | Số operation bị hủy khi chờ hoặc đang chạy |

Với semaphore có số permit cố định, in-flight có thể suy ra từ configured permits trừ available permits nếu không có thao tác release sai hoặc drain/resize ngoài dự kiến. Vẫn nên đo operation thực tế để phát hiện permit leak và double release.

availablePermits() là ảnh chụp tại một thời điểm và có thể thay đổi ngay sau khi đọc do các thread khác acquire/release. Dùng nó cho metrics/diagnostics, không dùng mẫu đọc này để quyết định rằng một operation chắc chắn có thể vào; hãy gọi tryAcquire() hoặc acquire() để đồng bộ admission.

### 13.2. Dấu hiệu permit leak

- Available permits giảm dần và không phục hồi sau khi workload kết thúc.
- In-flight count thấp hơn số permit đang bị giữ theo suy luận.
- Acquire wait tăng dù dependency không bận.
- Task lỗi hoặc cancellation xảy ra ở nhánh không có finally release.
- Một resource lease không được close.

### 13.3. Dấu hiệu capacity quá thấp hoặc quá cao

Capacity quá thấp có thể làm acquire wait và rejection tăng dù dependency còn dư khả năng. Capacity quá cao có thể làm dependency saturation, connection wait, lock contention và p99 tăng.

Theo dõi cùng lúc semaphore metrics và downstream metrics. Semaphore wait cao nhưng DB utilization thấp có thể cho thấy limit đặt quá chặt hoặc permit bị giữ quá lâu ở phần code không cần DB.

### 13.4. Logging có kiểm soát

Không log mọi lần acquire/release ở mức INFO trong tải cao. Dùng metrics histogram, sampling và log khi:

- Acquire timeout hoặc rejection.
- Permit hold vượt ngưỡng.
- Available permits gần zero trong thời gian dài.
- Shutdown còn operation đang giữ permit.

Ghi resource name, operation type, tenant hoặc request correlation ID phù hợp; tránh log payload hoặc dữ liệu nhạy cảm.

## 14. Ví dụ tích hợp: giới hạn truy vấn database

Ví dụ dưới đây giới hạn số query đồng thời, chờ tối đa 100 ms để có permit và trả permit sau khi connection được trả về pool:

~~~java
public final class BoundedRepository {
    private final Semaphore queryPermits = new Semaphore(24, true);
    private final DataSource dataSource;

    public BoundedRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public List<Row> findRows(String key)
            throws SQLException, InterruptedException {
        if (!queryPermits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new SQLTransientException("Database admission limit reached");
        }

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement =
                     connection.prepareStatement(
                             "select id, value from records where key = ?")) {
            statement.setString(1, key);
            try (ResultSet resultSet = statement.executeQuery()) {
                return mapRows(resultSet);
            }
        } finally {
            queryPermits.release();
        }
    }
}
~~~

Trong ví dụ này:

- 24 là concurrency budget minh họa, cần đo và cấu hình theo database.
- 100 ms là admission wait minh họa, phải nằm trong deadline request.
- Connection và statement được đóng bằng try-with-resources.
- Permit được trả sau khi connection đã đóng/trả về pool.
- Fairness bật để giảm barging giữa các thread chờ.

Nếu getConnection() có thể chờ lâu, connection pool có thể đã có queue riêng. Cần đặt connection acquisition timeout và cân nhắc bỏ semaphore nếu pool đã là admission boundary phù hợp. Nếu giữ cả semaphore lẫn pool wait, tổng thời gian chờ phải nằm trong deadline chung.

## 15. Những sai lầm thường gặp

- **Dùng một semaphore cho mọi dependency:** capacity khác nhau và một dependency chậm có thể chặn toàn service.
- **Nhầm concurrency limit với rate limit:** semaphore không giới hạn số request bắt đầu mỗi giây.
- **Không giới hạn số waiter:** nhiều thread/virtual thread vẫn có thể giữ memory khi chờ permit.
- **Release trước khi resource được trả:** operation khác vào sớm trong khi resource cũ vẫn đang bị dùng.
- **Release khi acquire bị interrupt:** số permit tăng vượt capacity.
- **Double release:** Semaphore không kiểm tra ownership như Lock.
- **Không release trong exception path:** permit leak làm capacity giảm dần.
- **Giữ permit trong backoff/retry:** giảm capacity dù operation không sử dụng resource.
- **Giữ permit khi chờ một resource khác:** có thể gây deadlock hoặc giảm utilization.
- **Cấu hình permit lớn hơn downstream pool:** tạo queue thứ hai và làm chờ khó đo.
- **Tăng permit khi dependency đã bão hòa:** tăng concurrency có thể làm latency tệ hơn.
- **Cho rằng virtual threads không cần admission control:** chúng vẫn giữ heap state và có thể dồn tải vào dependency.
- **Dùng fairness mặc định mà không hiểu tryAcquire():** untimed tryAcquire có thể vượt qua hàng chờ fair.
- **Dùng drainPermits để resize tùy tiện:** có thể phá vỡ capacity invariant.
- **Coi timeout của caller là operation đã dừng:** resource vẫn có thể đang được dùng ở worker/native call.

## 16. Quy trình thiết kế concurrency budget

**1. Xác định tài nguyên.** Ghi rõ database, remote API, CPU, native operation, buffer, socket hoặc file cần bảo vệ.

**2. Xác định đơn vị permit.** Một permit đại diện cho một connection, một query, một buffer, một native operation hay một đơn vị byte.

**3. Đo capacity.** Dùng metric downstream, pool size, CPU quota, memory budget và SLO để xác định giới hạn ban đầu.

**4. Tính workload.** Ước lượng concurrency trung bình bằng throughput × thời gian giữ tài nguyên; kiểm chứng với burst và tail latency.

**5. Tính theo replica.** Nhân giới hạn mỗi instance với số replica tối đa, bao gồm rollout và background workers.

**6. Chọn admission policy.** Quyết định chờ vô hạn, chờ có timeout, fail-fast hay bounded queue; ưu tiên deadline của request.

**7. Đặt acquire/release đúng chỗ.** Acquire sát lúc bắt đầu dùng tài nguyên, release sau khi resource được trả hoặc operation thực sự kết thúc.

**8. Thiết kế cancellation.** Xử lý interrupt, timeout và native cancellation; không trả permit khi operation vẫn dùng tài nguyên.

**9. Phối hợp các permit.** Đặt thứ tự acquire nhất quán, tránh giữ permit không cần thiết và tránh chờ nhiều resource lồng nhau.

**10. Đo và điều chỉnh.** Theo dõi permit wait, hold duration, downstream utilization, queue, rejection và p95/p99; thay đổi từng bước.

## 17. Checklist vận hành

- [ ] Mỗi semaphore có resource name, capacity và owner rõ ràng.
- [ ] Permit đại diện cho một đơn vị capacity có thể giải thích.
- [ ] Acquire xảy ra trước khi bắt đầu sử dụng tài nguyên.
- [ ] Release chỉ xảy ra sau khi tài nguyên thực sự được trả.
- [ ] Mọi đường lỗi/cancellation đều trả permit đúng một lần.
- [ ] InterruptedException được xử lý và interrupt status được bảo toàn khi cần.
- [ ] Timeout acquire nằm trong deadline tổng của request.
- [ ] Queue/waiter count có giới hạn hoặc admission policy rõ.
- [ ] Concurrency limit được phân biệt với rate limit.
- [ ] Permit capacity tương thích với connection pool và downstream capacity.
- [ ] Đã tính tổng permit trên số replica tối đa và trong rollout.
- [ ] Đã đánh giá fairness và starvation.
- [ ] Đã kiểm tra nested permit, thứ tự acquire và rollback.
- [ ] Đã đo available permits, in-flight, wait/hold duration và rejection.
- [ ] Đã kiểm thử load, burst, timeout, cancellation và shutdown.

Permit là đơn vị capacity của một tài nguyên cụ thể. Semaphore giúp giới hạn số operation đang sử dụng tài nguyên, nhưng ứng dụng phải quản lý đúng vòng đời acquire/release, deadline, cancellation và queue. Đo capacity theo workload, tính tổng giới hạn trên các replica và quan sát cả semaphore lẫn dependency giúp kiểm soát concurrency mà vẫn duy trì tiến triển của tác vụ.
