# Kiểm chứng giải phóng tài nguyên bằng số liệu sau nhiều chu kỳ hoạt động

## Mục tiêu bài học

Một ứng dụng có thể chạy tốt trong vài phút đầu nhưng tăng dần số file descriptor, socket, connection, thread hoặc native memory sau mỗi lần xử lý. Đây là dấu hiệu cần điều tra vòng đời tài nguyên. Tuy nhiên, một snapshot đơn lẻ thường không đủ để kết luận có leak: connection pool có thể giữ kết nối idle để tái sử dụng, allocator có thể giữ arena, direct buffer có thể được dọn bất đồng bộ và hệ điều hành có thể giữ socket trong trạng thái chuyển tiếp.

Cách kiểm chứng đáng tin cậy là quan sát nhiều chu kỳ hoạt động có cùng điều kiện, đo tài nguyên trước, trong và sau mỗi chu kỳ, chờ hệ thống hoàn tất cleanup, rồi so sánh baseline và xu hướng. Mục tiêu là xác nhận số tài nguyên đang mở trở về mức ổn định, không tăng không giới hạn và phù hợp với chính sách pool/cache đã thiết kế.

Bài học này hướng dẫn cách thiết kế phép đo, chọn metric, instrument lifecycle, chạy soak test và đọc số liệu từ JVM cùng hệ điều hành.

Sau bài học, bạn có thể:

- Phân biệt resource leak, memory leak, resource retention hợp lệ và tài nguyên đang chờ cleanup.
- Xác định owner, thời điểm acquire, thời điểm release và chuyển giao ownership.
- Đo số tài nguyên tạo mới, đang mở, đang sử dụng, idle, đóng thành công và đóng thất bại.
- Thiết kế test lặp nhiều chu kỳ với workload, warm-up, drain và cooldown có kiểm soát.
- Theo dõi file descriptor, socket, connection pool, thread, direct buffer và native memory.
- Đối chiếu JVM metrics với OS/container metrics.
- Phân tích xu hướng, độ dốc và ngưỡng sai lệch thay vì chỉ nhìn một snapshot.
- Kiểm tra cleanup trên cả đường thành công, exception, timeout và shutdown.
- Viết báo cáo có bằng chứng để kết luận tài nguyên được giải phóng đúng vòng đời.

## 1. Tài nguyên là gì và thế nào là giải phóng đúng?

Tài nguyên là thứ được hệ thống cấp phát hoặc mở để ứng dụng sử dụng và cần một hành động kết thúc rõ ràng. Ví dụ:

- File, directory handle, file channel và file descriptor.
- Socket, network channel, TLS session và connection.
- Database connection, statement, result set và transaction.
- Thread, executor, scheduler và native worker.
- Direct buffer, mapped memory, FFM segment và native handle.
- Lock, semaphore, event registration và subscription.
- GPU context, codec, image handle hoặc tài nguyên do thư viện native cung cấp.

Một tài nguyên được giải phóng đúng khi owner kết thúc việc sử dụng và gọi đúng thao tác release theo contract của API. Sau đó, tài nguyên phải biến mất khỏi tập đang mở hoặc chuyển sang một trạng thái được quản lý hợp lệ, chẳng hạn connection quay về pool idle.

Không phải mọi tài nguyên đều biến mất khỏi process ngay sau close. Một connection pool có thể giữ socket để tái sử dụng; allocator có thể giữ pages; OS có thể giữ socket ở trạng thái TIME_WAIT. Cần đo đúng trạng thái mà ứng dụng muốn kiểm soát.

### 1.1. Vòng đời tổng quát

~~~mermaid
stateDiagram-v2
    [*] --> Created: acquire / allocate
    Created --> InUse: ownership assigned
    InUse --> Released: close / release
    Released --> Reusable: pool or allocator retains
    Reusable --> InUse: reuse
    Reusable --> Destroyed: eviction / shutdown
    Released --> Destroyed: direct close
    InUse --> Failed: operation error
    Failed --> Released: cleanup path
    Failed --> InUse: retry if still valid
    Destroyed --> [*]
~~~

Sơ đồ mô tả các trạng thái khái quát. API cụ thể có thể dùng tên khác hoặc kết hợp nhiều trạng thái. Điều quan trọng là phải biết ai sở hữu tài nguyên ở mỗi bước và điều kiện nào kết thúc ownership.

### 1.2. Acquire, use, release và transfer

- **Acquire:** tạo mới hoặc lấy tài nguyên từ pool.
- **Use:** thực hiện công việc trong thời gian ownership còn hiệu lực.
- **Release:** kết thúc quyền sử dụng và trả tài nguyên về owner/pool hoặc OS.
- **Transfer:** chuyển ownership sang component khác theo một hợp đồng rõ ràng.

Nếu một method trả resource cho caller, phải nói rõ caller có trách nhiệm close hay không. Nếu method giữ resource nội bộ, caller không nên tự close handle mà component vẫn cần dùng.

### 1.3. Resource leak và memory leak

Resource leak xảy ra khi tài nguyên không còn cần thiết nhưng vẫn mở hoặc không được trả về pool/OS. Memory leak là dữ liệu không còn cần nhưng vẫn được giữ trong heap hoặc native memory.

Hai loại có thể liên quan nhưng không đồng nhất:

- Một file descriptor bị bỏ quên là resource leak, dù heap usage gần như không đổi.
- Một global JNI reference có thể giữ object graph Java, tạo heap retention.
- Một direct buffer có thể được giữ bởi reference còn sống; đây có thể là retention hợp lệ hoặc leak tùy ownership.
- Một connection pool giữ 20 connection idle theo cấu hình có thể là hành vi đúng, không phải leak.

## 2. Quy tắc ownership và cleanup xác định

Đo lường chỉ hữu ích khi lifecycle được thiết kế rõ. Nếu không biết ai chịu trách nhiệm đóng, metric tăng sẽ khó quy về nguyên nhân.

### 2.1. Mỗi resource có một owner rõ ràng

Một thiết kế dễ kiểm chứng trả lời được:

1. Component nào tạo hoặc acquire tài nguyên?
2. Component nào sở hữu tài nguyên sau khi acquire?
3. Có transfer ownership không?
4. Ai chịu trách nhiệm close khi thành công?
5. Ai close khi exception hoặc timeout?
6. Ai cleanup khi service shutdown?
7. Close có được gọi nhiều lần không và API xử lý thế nào?

Ưu tiên mô hình ownership đơn giản. Nếu nhiều component cùng nghĩ mình là owner, có thể xảy ra double-close. Nếu không component nào nhận ownership, có thể xảy ra leak.

### 2.2. Dùng AutoCloseable và try-with-resources

Nhiều Java API triển khai `AutoCloseable` hoặc `Closeable`. Dùng try-with-resources để close tự động khi thoát scope, kể cả khi thân block ném exception.

~~~java
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class FileReaderService {
    public long readSize(Path path) throws Exception {
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            return channel.size();
        }
    }
}
~~~

Compiler sinh cleanup logic tương đương một cấu trúc try/finally. Nếu thân block ném exception và close cũng ném exception, exception từ close được lưu dưới dạng suppressed exception theo quy tắc try-with-resources.

### 2.3. Nhiều tài nguyên phụ thuộc nhau

Khai báo nhiều resource trong try-with-resources:

~~~java
try (var connection = dataSource.getConnection();
     var statement = connection.prepareStatement(
             "select id, name from customer where active = ?")) {
    statement.setBoolean(1, true);

    try (var resultSet = statement.executeQuery()) {
        while (resultSet.next()) {
            process(resultSet.getLong("id"), resultSet.getString("name"));
        }
    }
}
~~~

Các resource được đóng theo thứ tự ngược với thứ tự khai báo: ResultSet, Statement rồi Connection. Điều này thường phù hợp với quan hệ phụ thuộc.

Không đóng connection trả về từ pool bằng API khác với contract của pool. Gọi close trên proxy connection thường có nghĩa trả connection về pool, không nhất thiết đóng socket vật lý.

### 2.4. Close phải có contract rõ

Một wrapper tài nguyên thường cần:

- Quy định close có idempotent hay không.
- Ngăn operation mới sau khi close.
- Xử lý concurrent close.
- Báo lỗi nếu dùng sau close.
- Không release handle khi operation khác còn đang sử dụng.
- Giữ nguyên nguyên nhân gốc nếu cleanup thất bại.

Nếu API không bảo đảm close idempotent, wrapper có thể cần trạng thái riêng để tránh release hai lần. Tuy nhiên, không đánh dấu đã đóng trước khi biết cách xử lý lỗi release; quyết định phải theo contract của underlying resource.

### 2.5. Cleaner và finalization không thay thế close

GC không phải bộ quản lý vòng đời xác định cho file, socket, native handle hoặc connection. Thời điểm object trở nên unreachable và thời điểm cleanup chạy không có deadline chắc chắn.

`Cleaner` có thể dùng làm fallback để giảm hậu quả khi caller quên close, nhưng:

- Cleanup chạy bất đồng bộ.
- Không bảo đảm chạy ngay khi reference biến mất.
- Không nên phụ thuộc Cleaner để trả tài nguyên cần dùng đúng hạn.
- Cleanup action không được giữ strong reference làm object cần cleanup không thể trở nên unreachable.
- Không nên thực hiện công việc blocking dài hoặc phụ thuộc thread-local state trong cleanup action.

Finalization đã bị deprecated và bị loại bỏ dần khỏi mô hình quản lý tài nguyên hiện đại. Dùng `AutoCloseable`, explicit ownership và shutdown hooks/service lifecycle phù hợp.

## 3. Xác định metric cần đo

Một phép kiểm chứng nên đo cả số lượng, trạng thái, dung lượng và thời gian. Một con số tổng không giải thích được tài nguyên đang mở, đang idle hay đã release.

### 3.1. Các loại metric

| Loại | Ví dụ | Ý nghĩa |
|---|---|---|
| Counter | resources_created_total | Tổng số resource được tạo/acquire |
| Counter | resources_closed_total | Tổng số lần close thành công |
| Counter | resource_close_failures_total | Số lần close thất bại |
| Gauge | resources_open | Số resource hiện đang mở theo owner |
| Gauge | resources_in_use | Số resource đang được sử dụng |
| Gauge | pool_idle | Số resource idle trong pool |
| Gauge | pool_pending | Số request đang chờ resource |
| Histogram | resource_lifetime_seconds | Thời gian từ acquire đến release |
| Histogram | close_duration_seconds | Thời gian thực hiện cleanup |
| Gauge | native_bytes_in_use | Native bytes đang được thư viện ghi nhận |
| Gauge | file_descriptors_open | File descriptor đang mở |
| Gauge | active_threads | Số thread đang sống |

Counter thường chỉ tăng trong suốt vòng đời process; gauge phản ánh trạng thái hiện tại và có thể tăng/giảm. Histogram cho biết phân bố thời gian thay vì chỉ trung bình.

### 3.2. Phân biệt created, acquired, closed và returned

Một pool làm rõ vì sao chỉ đếm acquire/close có thể gây hiểu nhầm:

- `created`: tài nguyên vật lý được tạo mới.
- `acquired`: caller lấy một resource từ pool.
- `returned`: caller trả resource về pool.
- `evicted`: pool loại resource khỏi pool.
- `destroyed`: tài nguyên vật lý được đóng/hủy.

Khi một connection được trả về pool, số connection vật lý vẫn có thể giữ nguyên. `acquired - returned` đo số connection đang được borrower giữ; `created - destroyed` đo tổng connection vật lý còn tồn tại.

Đừng gộp các khái niệm này vào một metric tên `closed`.

### 3.3. Cân bằng resource ledger

Với một owner không có transfer, số resource đang mở có thể đối chiếu gần đúng:

~~~text
open = successful_creates - successful_releases
~~~

Nếu có transfer giữa owner, ledger của từng owner cần tính cả inbound và outbound transfer:

~~~text
open_by_owner =
    created
  + transferred_in
  - released
  - transferred_out
~~~

Ở cấp toàn hệ thống, transfer nội bộ triệt tiêu nhau. Nếu có pool, phân biệt resource vật lý còn tồn tại với lease/borrower đang giữ resource.

Các số liệu được cập nhật đồng thời có thể lệch tạm thời giữa hai lần scrape. Hãy dùng cùng nguồn metric, timestamp và cửa sổ quan sát phù hợp; không yêu cầu hai counter phân tán phải khớp từng mili giây.

### 3.4. Metric không có cardinality vô hạn

Không gắn request ID, user ID, file path hoặc socket address làm label metric cho từng resource. Điều đó có thể tạo hàng triệu time series và chính hệ thống metric cũng trở thành nguồn tiêu thụ memory.

Dùng label có tập giá trị nhỏ như resource type, pool name, service hoặc outcome. Chi tiết theo từng resource nên ghi vào log/trace có sampling và retention phù hợp.

## 4. Thiết kế phép đo qua nhiều chu kỳ

Mục tiêu là tạo cùng một điều kiện lặp lại, để biết tài nguyên có trở về baseline hay tích lũy sau mỗi chu kỳ.

### 4.1. Một chu kỳ chuẩn

~~~mermaid
flowchart TD
    A["Khởi động ứng dụng"] --> B["Warm-up"]
    B --> C["Ghi baseline"]
    C --> D["Chạy workload cố định"]
    D --> E["Drain request và task"]
    E --> F["Đóng scope / trả resource"]
    F --> G["Chờ cleanup và pool ổn định"]
    G --> H["Lấy snapshot"]
    H --> I{"Còn chu kỳ?"}
    I -->|"Có"| D
    I -->|"Không"| J["Phân tích trend và sai lệch"]
~~~

Mỗi chu kỳ phải dùng cùng số request, concurrency, payload size và thời gian chạy nếu muốn so sánh trực tiếp. Nếu workload thay đổi, phải ghi lại để giải thích metric.

### 4.2. Warm-up trước baseline

Warm-up làm nóng JIT, connection pool, class loading, cache và các lazy initialization. Nếu lấy baseline ngay lúc JVM vừa khởi động, các chu kỳ sau có thể trông như tăng tài nguyên dù chỉ là startup behavior.

Warm-up không được tạo tải vô hạn hoặc che một leak. Hãy định nghĩa số request/thời gian warm-up trước, rồi lấy baseline sau khi hệ thống đã ổn định.

### 4.3. Drain và cooldown

Sau khi workload kết thúc:

- Chờ request đang chạy hoàn tất.
- Chờ executor queue giảm về 0.
- Chờ transaction hoàn tất hoặc rollback.
- Trả connection về pool.
- Đóng file, socket và stream do test sở hữu.
- Chờ callback/native worker dừng.
- Chờ cleanup bất đồng bộ trong giới hạn hợp lý.
- Lấy nhiều snapshot cách nhau một khoảng thời gian.

Cooldown phải được định nghĩa. Nếu chỉ đợi một giây trong khi pool eviction chạy mỗi phút, bạn có thể kết luận sai rằng resource chưa được giải phóng.

### 4.4. Số chu kỳ và thời lượng

Không có số chu kỳ cố định cho mọi ứng dụng. Một bài kiểm chứng có thể bắt đầu với 20–50 chu kỳ để phát hiện xu hướng rõ, sau đó tăng thời lượng soak test theo tốc độ leak dự kiến.

Nếu mỗi chu kỳ rò rỉ 1 descriptor, 10 chu kỳ có thể phát hiện nhanh. Nếu leak xảy ra một lần trên mỗi 100.000 request, cần workload dài hơn. Chọn test duration theo tần suất sự kiện và độ nhạy của metric.

### 4.5. Lặp lại nhiều lần

Chạy nhiều lượt độc lập để tách noise do OS scheduling, JIT, network và background activity. Giữ lại:

- Cấu hình JDK và JVM flags.
- OS/container version.
- Số CPU/CPU quota và memory limit.
- Workload mix và concurrency.
- Thời gian warm-up, cycle và cooldown.
- Phiên bản native library/driver.
- Thời điểm snapshot.

## 5. Ví dụ instrument một resource

Một wrapper có thể ghi nhận acquire, close attempt, close success và close failure. Ví dụ sau minh họa cấu trúc metric; trong ứng dụng thật nên dùng thư viện metrics đã chuẩn hóa thay vì tự xây hệ thống monitoring riêng.

~~~java
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.LongAdder;

final class ResourceMetrics {
    final LongAdder created = new LongAdder();
    final LongAdder closeAttempts = new LongAdder();
    final LongAdder closeSuccesses = new LongAdder();
    final LongAdder closeFailures = new LongAdder();

    private volatile int open;

    synchronized void onCreated() {
        created.increment();
        open++;
    }

    synchronized void onCloseSuccess() {
        closeSuccesses.increment();
        open--;
    }

    void onCloseAttempt() {
        closeAttempts.increment();
    }

    void onCloseFailure() {
        closeFailures.increment();
    }

    synchronized int openCount() {
        return open;
    }
}

final class TrackedResource implements AutoCloseable {
    private final AutoCloseable delegate;
    private final ResourceMetrics metrics;
    private final AtomicBoolean closeStarted = new AtomicBoolean();

    TrackedResource(AutoCloseable delegate, ResourceMetrics metrics) {
        this.delegate = delegate;
        this.metrics = metrics;
        metrics.onCreated();
    }

    @Override
    public void close() throws Exception {
        if (!closeStarted.compareAndSet(false, true)) {
            return;
        }

        metrics.onCloseAttempt();
        try {
            delegate.close();
            metrics.onCloseSuccess();
        } catch (Exception failure) {
            metrics.onCloseFailure();
            throw failure;
        }
    }
}
~~~

Đây là ví dụ khái niệm, không phải wrapper dùng chung cho mọi resource. Nếu close thất bại, ví dụ giữ openCount chưa giảm để phản ánh trạng thái chưa xác nhận release. Với API mà close có thể giải phóng một phần rồi ném exception, cần bổ sung trạng thái riêng như release_unknown và dựa vào API cụ thể để xác định trạng thái thực.

Trong production, nên phân biệt created với acquired_from_pool, và close với return_to_pool. Không dùng một wrapper chung nếu nó làm sai semantics của resource.

### 5.1. Vì sao có cả attempts và successes?

Nếu chỉ đếm số lần gọi close, một close thất bại vẫn có thể làm metric trông như đã giải phóng. Hai counter riêng giúp phát hiện cleanup error.

Tương tự, nếu chỉ đếm open gauge, một resource bị mất reference mà không giảm gauge sẽ làm gauge tăng; điều này hữu ích nhưng chưa cho biết API nào không được gọi. Kết hợp counters, gauges, logs và ownership trace để xác định nguyên nhân.

### 5.2. Idempotency và concurrent close

AtomicBoolean trong ví dụ ngăn hai thread cùng gọi delegate close. Nhưng nếu thread đầu tiên thất bại, trạng thái closeStarted vẫn true và lần gọi sau không thử lại. Đây có thể là lựa chọn đúng nếu release không thể retry an toàn, hoặc sai nếu API có contract retry.

Hãy xác định rõ một trong các contract:

- Close idempotent và có thể gọi lại.
- Close chỉ được gọi một lần.
- Close có thể retry sau một số lỗi.
- Close failure làm trạng thái resource không xác định và cần escalation.

Metric phải phản ánh contract đó, không che lỗi bằng một cờ boolean đơn giản.

## 6. Kiểm chứng bằng Java API và JMX

### 6.1. ThreadMXBean

Thread count tăng sau mỗi chu kỳ có thể là dấu hiệu executor không shutdown hoặc native worker không kết thúc.

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.ThreadMXBean;

ThreadMXBean threads = ManagementFactory.getThreadMXBean();

int live = threads.getThreadCount();
int peak = threads.getPeakThreadCount();
int daemon = threads.getDaemonThreadCount();

System.out.printf("live=%d peak=%d daemon=%d%n",
        live, peak, daemon);
~~~

Peak thread count là maximum kể từ khi JVM khởi động, không phải số thread hiện tại. Dùng getThreadCount() để theo dõi gauge hiện tại và thread dump để tìm thread còn sống.

### 6.2. MemoryMXBean

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

System.out.printf(
        "heap used=%d committed=%d max=%d%n",
        heap.getUsed(), heap.getCommitted(), heap.getMax());
~~~

Heap used sau GC có thể giúp phát hiện object retention, nhưng không cho biết mọi native resource đã được release. Không gọi System.gc() trong production chỉ để ép metric về baseline.

### 6.3. BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
            "%s count=%d used=%d capacity=%d%n",
            pool.getName(),
            pool.getCount(),
            pool.getMemoryUsed(),
            pool.getTotalCapacity());
}
~~~

Các pool thường giúp theo dõi direct và mapped buffers. Tên pool và chi tiết phụ thuộc JVM. BufferPoolMXBean không đo tất cả native allocation của JNI hoặc thư viện bên thứ ba.

### 6.4. MemoryPoolMXBean

Dùng MemoryPoolMXBean để quan sát các heap/non-heap pool như Metaspace hoặc Code Cache theo runtime. Nó giúp tách class metadata/code cache growth khỏi resource leak của file/socket.

### 6.5. MBean và metrics framework

Ứng dụng có thể expose metric qua JMX hoặc framework metrics. Mỗi resource pool nên có:

- Total physical resources.
- Active/in-use resources.
- Idle resources.
- Pending acquisition requests.
- Acquire timeout count.
- Creation/destruction count.
- Validation failure count.
- Lifetime và wait-time histogram.

Đối với pool, các metric active/idle/pending thường có giá trị hơn tổng connection count. Tổng connection có thể ổn định ở mức max pool size ngay cả khi không có borrower nào.

## 7. Đo tài nguyên ở cấp hệ điều hành

JVM metrics không nhìn thấy mọi file descriptor, native handle hoặc allocator allocation. Đối chiếu OS là bước cần thiết.

### 7.1. Linux: file descriptor

Đếm descriptor của process:

~~~bash
find /proc/<pid>/fd -maxdepth 1 -type l | wc -l
~~~

Liệt kê target:

~~~bash
ls -l /proc/<pid>/fd
~~~

Có thể dùng:

~~~bash
lsof -p <pid>
~~~

Đếm theo loại file, socket, pipe hoặc file path để tìm nhóm tăng. Quyền truy cập /proc và lsof phụ thuộc user/namespace.

Không kết luận leak chỉ vì số FD không về 0. JVM và thư viện có descriptor nền như log file, selector, epoll, JAR, DNS hoặc monitoring agent. So sánh với baseline của cùng process.

### 7.2. Linux: socket

~~~bash
ss -tanp
ss -uanp
~~~

Khi kiểm tra socket, phân biệt:

- ESTABLISHED: connection đang mở.
- LISTEN: socket server đang lắng nghe.
- CLOSE_WAIT: peer đã đóng nhưng local application chưa đóng socket; có thể chỉ ra cleanup bị bỏ sót.
- TIME_WAIT: trạng thái TCP do kernel quản lý sau khi đóng; không có nghĩa Java socket object vẫn mở.
- SYN_SENT/SYN_RECV: connection đang thiết lập.

Số socket trong TIME_WAIT có thể tăng do connection churn mà không phải resource leak ở Java. Hãy xem PID/process ownership và trạng thái TCP.

### 7.3. Windows

Trên Windows có thể dùng:

- Process Explorer để xem handle và thread.
- Resource Monitor để xem socket/network activity.
- Performance Monitor để theo dõi Process Handle Count, Thread Count, Private Bytes và Working Set.
- Get-Process hoặc công cụ Sysinternals phù hợp để lấy snapshot.

Handle count bao gồm nhiều loại kernel object, không chỉ file/socket. Ghi rõ counter đang dùng và so sánh cùng process instance.

### 7.4. Container

Trong container, cần kiểm tra cả giới hạn tài nguyên:

- Memory limit và memory usage.
- PID limit và số PID/thread hiện tại.
- File descriptor limit của process/user.
- Network namespace và socket count.
- OOM/kill events.

Một ứng dụng có thể không leak nhưng chạm giới hạn container vì workload/concurrency vượt capacity. Ngược lại, resource leak chậm có thể chỉ xuất hiện sau nhiều chu kỳ.

## 8. Native Memory Tracking và process memory

### 8.1. Bật NMT

HotSpot Native Memory Tracking cần bật lúc JVM khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Lấy summary:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Lấy baseline và diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT giúp quan sát một số nhóm native memory của HotSpot, chẳng hạn Thread, Class, Code, GC, Compiler, Internal và Other.

NMT không phải bộ đếm mọi malloc trong tiến trình. Native library bên thứ ba có thể không xuất hiện đầy đủ. NMT cũng không đồng nhất với RSS hoặc cgroup memory.

### 8.2. Đối chiếu với RSS

Trên Linux:

~~~bash
grep -E 'VmRSS|VmSize|Threads|FDSize' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

Trên Windows, theo dõi Private Bytes và Working Set. So sánh cùng timestamp với NMT, heap metrics và resource counters.

Nếu NMT ổn định nhưng RSS tăng, điều tra native library, allocator, memory mapping và file cache. Nếu NMT Thread tăng cùng thread count, xem stack và native thread lifecycle.

### 8.3. Không cộng các số liệu trùng nhau

Một số metric có thể mô tả cùng vùng memory từ góc nhìn khác nhau. Heap committed, NMT committed, RSS và container memory không phải các phần độc lập để cộng lại.

Tạo bảng metric có nguồn, đơn vị, scope và semantics rõ ràng. Nếu hai metric cùng đo một vùng, chỉ dùng để đối chiếu chứ không cộng.

## 9. JFR, thread dump và heap dump

### 9.1. Java Flight Recorder

JFR giúp liên kết hoạt động tài nguyên với thời gian:

~~~bash
jcmd <pid> JFR.start name=resource-cycle settings=profile duration=180s filename=resource-cycle.jfr
~~~

Sau khi ghi:

~~~bash
jfr summary resource-cycle.jfr
jfr metadata resource-cycle.jfr
~~~

Tùy JDK và recording profile, JFR có thể cung cấp GC events, allocation, thread start/end, socket/file I/O hoặc native method sampling. Không phải mọi loại close/acquire của thư viện đều có event JFR sẵn; custom JFR event hoặc application metrics có thể cần thiết.

### 9.2. Thread dump

~~~bash
jcmd <pid> Thread.print -l
~~~

Thread dump cho biết thread nào còn sống, trạng thái, stack trace và lock đang giữ/chờ. Lấy nhiều dump cách nhau vài giây khi cần phân biệt thread đang hoạt động với thread bị treo.

Một thread daemon vẫn có thể giữ native resource. Daemon chỉ ảnh hưởng điều kiện JVM shutdown; nó không tự động close socket, file hoặc native handle.

### 9.3. Heap dump

~~~bash
jcmd <pid> GC.heap_dump /path/to/heap.hprof
~~~

Heap dump hữu ích khi wrapper, reference, cache hoặc registry giữ resource object. Tìm đường tham chiếu từ GC roots, dominator tree và collection đang tăng.

Heap dump không liệt kê toàn bộ native memory, file descriptor hay OS handle. Cần kết hợp với OS metrics và native allocator stats.

### 9.4. Correlate theo cùng timeline

Ghi timestamp thống nhất cho:

- Start/end mỗi cycle.
- Resource created/acquired/returned/destroyed.
- JVM heap, thread và buffer pool.
- NMT snapshot.
- RSS/container memory.
- FD/socket/handle count.
- JFR recording window.

Nếu các nguồn lấy mẫu ở thời điểm khác nhau, bạn có thể nhầm trạng thái tạm thời với leak.

## 10. Đọc xu hướng qua nhiều chu kỳ

### 10.1. Baseline và post-cycle

Với mỗi chu kỳ, ghi ít nhất:

| Thời điểm | Ý nghĩa |
|---|---|
| Baseline sau warm-up | Trạng thái ổn định trước workload |
| Peak trong workload | Mức sử dụng cao nhất khi hoạt động |
| Ngay sau drain | Sau khi request/task đã kết thúc |
| Sau cleanup wait | Sau khi close, pool return và async cleanup có thời gian hoàn tất |
| Trước chu kỳ tiếp theo | Mức tài nguyên còn giữ để tái sử dụng |

So sánh post-cleanup giữa các chu kỳ quan trọng hơn so sánh peak. Peak có thể tăng theo tải; post-cleanup tăng liên tục mới là dấu hiệu đáng chú ý.

### 10.2. Xu hướng tuyến tính

Ví dụ số file descriptor sau cooldown:

~~~text
Cycle:          1    2    3    4    5    6
Open FD:       42   42   43   42   42   42
~~~

Mức dao động nhỏ quanh baseline có thể là noise hoặc hoạt động nền.

Ví dụ khác:

~~~text
Cycle:          1    2    3    4    5    6
Open FD:       42   47   52   57   62   67
~~~

Nếu workload và cooldown giống nhau, xu hướng tăng đều 5 FD mỗi chu kỳ cần điều tra. Xác định FD nào mới xuất hiện và component sở hữu chúng.

### 10.3. Slope và growth rate

Có thể tính slope đơn giản:

~~~text
slope = (post_value_last - post_value_first)
        / (cycle_last - cycle_first)
~~~

Slope dương ổn định qua nhiều chu kỳ có thể cho thấy tích lũy. Tuy nhiên, cần loại trừ warm-up, cache growth, pool ramp-up và workload drift.

Với metric noisy, dùng median/percentile hoặc regression trên nhiều điểm. Đừng quyết định từ hai snapshot.

### 10.4. Plateau là tín hiệu quan trọng

Một pool có thể tăng dần trong vài chu kỳ đầu đến max size, rồi giữ ổn định. Đây là plateau hợp lệ nếu:

- Tổng pool không vượt cấu hình.
- Active/borrowed trở về 0 sau drain.
- Idle count nằm trong giới hạn.
- Pending acquisition về 0.
- Không có acquire timeout tăng.
- Resource lifetime và wait time phù hợp.

Một resource count giữ ở plateau không tự chứng minh leak. Ngược lại, count tiếp tục tăng sau khi pool đã đạt giới hạn là dấu hiệu cần kiểm tra.

### 10.5. Ngưỡng chấp nhận

Đặt acceptance criteria trước khi chạy:

- open_after_cleanup trở về baseline ± tolerance.
- active_after_drain bằng 0 hoặc bằng mức nền được giải thích.
- pending_after_drain bằng 0.
- close_failures_total không tăng.
- FD/socket/thread count không tăng tuyến tính.
- Native bytes/live allocations không tăng không giới hạn.
- Pool idle không vượt max size.
- RSS có thể giữ một plateau nhưng không có slope tăng không kiểm soát.

Tolerance cần phù hợp với ứng dụng. Đừng đặt yêu cầu RSS phải trở về đúng baseline nếu allocator hoặc pool được thiết kế giữ memory để tái sử dụng.

## 11. Phân biệt leak với retention hợp lệ

### 11.1. Connection pool

Pool giữ một số connection idle để giảm chi phí tạo connection mới. Đo total, active, idle, pending, max và acquire timeout.

Một pool ổn định ở max size với active thấp và idle cao có thể hoàn toàn hợp lệ. Nếu active không giảm sau khi request hoàn tất, kiểm tra borrower giữ connection hoặc transaction chưa kết thúc.

### 11.2. Thread pool

Worker thread thường sống lâu hơn task để tái sử dụng. Số thread không về 0 sau mỗi cycle là bình thường nếu pool vẫn chạy.

Cần so sánh với configured maximum, active worker, queue size và thread state. Thread count tăng qua từng cycle có thể chỉ ra executor mới được tạo nhưng không shutdown.

### 11.3. Direct buffer và native allocator

Native memory có thể được giữ lại để tái sử dụng. Sau khi wrapper không còn reachable, cleanup có thể bất đồng bộ. Allocator có thể giữ arena ngay cả khi block đã free.

Đo live allocation hoặc buffer pool usage cùng RSS. Không dùng RSS đơn lẻ để kết luận direct memory chưa được release.

### 11.4. File descriptor nền

JVM và framework có thể giữ descriptor cho log, JAR, selector, DNS, monitoring agent và native runtime. Baseline phải được lấy sau startup và warm-up.

Tìm descriptor mới theo target/path/type để biết nhóm nào tăng. Đếm tổng FD không cho biết ai mở chúng.

### 11.5. TCP TIME_WAIT

TIME_WAIT là trạng thái TCP do kernel quản lý sau khi đóng kết nối. Nó có thể tồn tại sau khi Java socket đã close. Đừng coi toàn bộ TIME_WAIT là socket leak của ứng dụng.

Cần kiểm tra socket thuộc process nào, trạng thái nào, local/remote endpoint và thời gian tồn tại.

## 12. Kiểm tra mọi đường kết thúc

Một resource thường được đóng trong happy path nhưng bị bỏ quên ở error path. Kiểm thử phải bao phủ:

- Thành công bình thường.
- Exception khi đang xử lý.
- Timeout hoặc cancellation.
- Partial initialization.
- Lỗi acquire sau khi đã tạo một phần resource.
- Retry.
- Concurrent close.
- Shutdown khi operation đang chạy.
- Native callback đang được thực thi.
- Pool eviction hoặc validation failure.

### 12.1. Partial initialization

Nếu constructor tạo nhiều resource và bước cuối thất bại, các resource đã tạo trước đó phải được cleanup. Một factory method có thể dùng try/finally hoặc helper ownership để tránh leak khi khởi tạo dở dang.

### 12.2. Exception suppression

Try-with-resources tự quản lý exception từ close bằng suppressed exceptions. Khi ghi log, giữ cả exception gốc và suppressed exceptions để không mất bằng chứng cleanup failure.

### 12.3. Cancellation và timeout

Task bị cancel không đồng nghĩa mọi resource tự close. Kiểm tra interruption, cancellation callback và resource ownership. Socket read có thể cần đóng socket hoặc cấu hình timeout để giải phóng thread đang block.

### 12.4. Shutdown

Shutdown phải có thứ tự:

1. Ngừng nhận công việc mới.
2. Ngừng hoặc drain queue theo chính sách.
3. Chờ task đang chạy trong thời hạn xác định.
4. Cancel/interrupt task quá hạn nếu contract cho phép.
5. Close connection, channel, executor và native resource.
6. Xác nhận active count, pending count và resource count.
7. Ghi log các resource còn mở trước khi process kết thúc.

Không dùng shutdown hook làm nơi duy nhất quản lý lifecycle. Component nên có API close/stop được gọi trong vòng đời ứng dụng và hook chỉ là lớp bảo vệ cuối cùng khi phù hợp.

## 13. Bài thực hành: xác nhận resource trở về baseline

### 13.1. Mô hình thử nghiệm

Tạo một service mở file hoặc socket trong mỗi request và dùng try-with-resources để đảm bảo close. Mỗi cycle xử lý cùng số request, sau đó drain và đợi cooldown.

Ghi các cột:

~~~text
cycle
requests_started
requests_completed
resources_created_total
resources_close_attempts_total
resources_closed_total
resources_open_after_drain
fd_count_after_drain
thread_count_after_drain
heap_used_after_drain
direct_buffer_used_after_drain
rss_after_drain
~~~

### 13.2. Cách chạy

1. Khởi động JVM với cấu hình cố định.
2. Đợi warm-up hoàn tất.
3. Lấy baseline JVM và OS metrics.
4. Chạy 100 request cùng concurrency đã định nghĩa.
5. Đợi request hoàn tất và queue drain.
6. Đóng resource trong scope.
7. Chờ cooldown đã định nghĩa.
8. Lấy snapshot post-cycle.
9. Lặp lại tối thiểu 20 lần hoặc theo thời lượng test.
10. Vẽ post-cycle values theo cycle index và xem slope/plateau.

### 13.3. Kết quả mong đợi

Với resource được close đúng:

- resources_open_after_drain trở về 0 hoặc mức nền được giải thích.
- resources_closed_total tăng tương ứng với số lần acquire cần close.
- close_failures_total không tăng.
- FD count dao động quanh baseline.
- Thread count giữ trong giới hạn pool.
- Direct/native metrics ổn định sau cleanup window.
- RSS có thể giữ plateau do allocator/OS nhưng không tăng không giới hạn.

Nếu metric tăng, tìm loại resource và owner trước khi sửa. Đừng tăng memory limit hoặc ép GC để che xu hướng.

## 14. Bài thực hành: kiểm tra connection pool

Với một connection pool, ghi:

- Total physical connections.
- Active/borrowed connections.
- Idle connections.
- Pending acquisition requests.
- Acquire timeout count.
- Connection creation/destruction.
- Max/min pool size.
- Connection lifetime và usage duration.

Thực hiện 20–50 cycle với cùng request count:

1. Chờ pool khởi tạo/warm-up.
2. Lấy baseline.
3. Tạo tải đồng đều.
4. Đợi request và transaction kết thúc.
5. Xác nhận active về 0.
6. Chờ idle eviction nếu đang kiểm tra eviction.
7. Lấy snapshot.
8. Lặp lại.

Một pool được cấu hình min size 5 có thể giữ 5 connection idle sau cycle. Điều đó đúng nếu active về 0, total nằm trong min/max và pending không tăng.

## 15. Bài thực hành: file descriptor và native resource

Trên Linux staging:

1. Lấy PID của JVM.
2. Đếm /proc/<pid>/fd.
3. Ghi target của từng descriptor hoặc dùng lsof -p.
4. Chạy workload lặp lại mở/đóng file/socket.
5. Drain và lấy FD snapshot sau mỗi cycle.
6. Nhóm descriptor theo file, socket, pipe, eventfd hoặc loại khác.
7. Kiểm tra socket state bằng ss.
8. So sánh với application resource counters.

Nếu tổng FD tăng, tìm descriptor mới xuất hiện ở cycle nào. Dùng thread dump/JFR/log để xác định call path mở tài nguyên. Trên Windows, dùng Process Explorer hoặc Performance Monitor để so sánh handle count và loại handle nếu công cụ hỗ trợ.

## 16. Bài thực hành: kiểm tra direct/native memory

1. Bật NMT summary khi khởi động nếu cần.
2. Ghi heap used/committed và BufferPoolMXBean.
3. Chạy workload tạo direct buffer hoặc native resource.
4. Đóng/clear owner theo đúng API.
5. Chờ cleanup window.
6. Lấy NMT diff, buffer pool metrics và RSS.
7. Lặp lại nhiều cycle.
8. Phân biệt live bytes, committed/retained memory và RSS.

Không gọi `System.gc()` giữa mỗi cycle như một cơ chế cleanup. Nếu cần một thử nghiệm riêng để quan sát Cleaner/GC behavior, ghi rõ đó là test diagnostic và không dùng làm bằng chứng cho lifecycle production.

## 17. Đọc kết quả và xác định nguyên nhân

| Dấu hiệu sau cooldown | Hướng điều tra |
|---|---|
| Open resource tăng đều theo cycle | Thiếu close, ownership transfer không được theo dõi hoặc cleanup failure |
| Created tăng nhưng destroyed không tăng, pool total ổn định | Có thể là pool reuse; kiểm tra active/idle |
| Active connection không về 0 | Borrower giữ connection, transaction hoặc result set chưa đóng |
| FD tăng nhưng application open gauge ổn định | Descriptor được mở ngoài instrumentation hoặc metric scope thiếu |
| Thread count tăng sau mỗi cycle | Executor/worker không shutdown hoặc native thread leak |
| Heap ổn định, RSS tăng, NMT ổn định | Native library/allocator/mapping ngoài NMT |
| Direct buffer usage tăng | Buffer wrapper/reference hoặc pool giữ buffer |
| Native live bytes giảm, RSS giữ plateau | Allocator retention, fragmentation hoặc OS working set |
| Close failure tăng | Cleanup path lỗi; cần xem exception và resource-specific semantics |
| TIME_WAIT tăng nhưng process FD giảm | TCP kernel lifecycle, connection churn; không nhất thiết là Java leak |
| Pool pending tăng và acquire timeout xuất hiện | Pool capacity, slow operation hoặc connection không được trả |

Bảng này đưa ra giả thuyết ban đầu. Xác nhận bằng resource identity, owner, timestamp và tool tương ứng.

## 18. Báo cáo kiểm chứng

Một báo cáo tốt có thể tái hiện và kiểm tra lại. Ghi rõ:

### 18.1. Môi trường

- JDK vendor/version và JVM flags.
- OS/container version.
- CPU quota, memory limit, PID/FD limits.
- Phiên bản framework, driver và native library.
- Cấu hình thread/connection/resource pool.

### 18.2. Workload

- Số cycle.
- Request count mỗi cycle.
- Concurrency và payload.
- Warm-up duration.
- Drain/cooldown duration.
- Retry, timeout và error rate.

### 18.3. Kết quả

- Baseline, peak và post-cleanup cho từng metric.
- Min/median/p95/max nếu metric có phân bố.
- Slope theo cycle.
- Close success/failure.
- Pool active/idle/pending.
- FD/socket/thread/native memory.
- JFR/thread dump/heap dump nếu đã thu.

### 18.4. Kết luận

Chỉ kết luận resource lifecycle được kiểm chứng khi:

- Tất cả resource type quan trọng có metric hoặc bằng chứng tương đương.
- Cleanup được xác nhận sau các đường kết thúc chính.
- Post-cycle values trở về baseline/plateau đã giải thích.
- Không có xu hướng tăng không kiểm soát trong thời lượng test.
- Các giới hạn pool/cache và OS được tôn trọng.
- Có ghi rõ những resource chưa thể quan sát trực tiếp.

Nếu một resource không có metric trực tiếp, nêu rõ giới hạn và bằng chứng gián tiếp đã dùng. Không gọi kết quả “không leak” tuyệt đối khi chỉ mới chạy một workload hoặc một thời gian ngắn.

## 19. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Object không còn reference thì resource đã đóng | GC reachability không thay thế close xác định |
| Close được gọi nghĩa release thành công | Cần đo close success/failure và trạng thái sau close |
| Connection pool giữ socket là leak | Idle resource trong giới hạn pool có thể là hành vi đúng |
| Thread pool phải về 0 sau mỗi request | Worker thread có thể sống để tái sử dụng |
| RSS không giảm nghĩa cleanup thất bại | Allocator/OS có thể giữ memory sau release |
| TIME_WAIT là socket Java bị leak | TIME_WAIT do TCP kernel quản lý sau close |
| Một snapshot đủ kết luận | Cần nhiều cycle cùng workload và cooldown |
| Counter close bằng counter create là đủ | Cần gauge open, active/idle và transfer/eviction semantics |
| System.gc() là cách release tài nguyên | GC không thay thế close và không bảo đảm thời điểm |
| Cleaner bảo đảm close ngay | Cleaner bất đồng bộ và chỉ nên là fallback |
| Heap dump chứa mọi resource native | Cần OS/native metrics cho file descriptor, handle và native allocation |
| Metric tăng trong warm-up là leak | Có thể là lazy initialization hoặc pool ramp-up |

## 20. Checklist trước khi xác nhận resource lifecycle

- Mỗi resource type có owner rõ ràng chưa?
- Acquire, use, transfer và release có contract rõ không?
- Happy path và mọi error path đều cleanup chưa?
- Close attempt, close success và close failure có metric riêng chưa?
- Resource pool có phân biệt physical total, active và idle không?
- Baseline được lấy sau warm-up chưa?
- Workload và concurrency giữa các cycle có giống nhau không?
- Drain và cooldown đủ dài theo cleanup/eviction interval chưa?
- Có ít nhất nhiều post-cycle snapshots để đánh giá slope không?
- FD/socket/handle/thread count có đối chiếu ở cấp OS không?
- NMT, heap, direct buffer và RSS có được hiểu đúng scope không?
- Có nhầm TIME_WAIT, pool idle hoặc allocator retention với leak không?
- Có test exception, timeout, cancellation, partial init và shutdown chưa?
- Acceptance criteria và tolerance được đặt trước test chưa?
- Báo cáo có ghi rõ phạm vi quan sát và giới hạn kết luận không?

## Ghi nhớ

Muốn chứng minh tài nguyên được giải phóng đúng, hãy đo theo lifecycle và lặp lại cùng workload qua nhiều chu kỳ. Phân biệt resource vật lý được tạo/hủy với lease được acquire/return, resource đang active với resource idle trong pool, và native memory đang được dùng với memory allocator giữ để tái sử dụng. Dùng try-with-resources và ownership rõ ràng cho cleanup xác định; Cleaner chỉ là fallback. Kết hợp application counters/gauges, JMX, BufferPoolMXBean, NMT, JFR, thread dump và OS metrics như FD, socket, handle, RSS hoặc cgroup memory. Sau drain và cooldown, post-cycle values nên trở về baseline hoặc một plateau có lý do, không tăng không kiểm soát. Một snapshot hoặc RSS đơn lẻ không đủ để kết luận leak hay xác nhận release.

