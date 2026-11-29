# JEP 491: Synchronize Virtual Threads without Pinning

> **Module:** `JAVA_VERSION_JAVA24` · **Chương:** Virtual thread và synchronized.
>
> **Mục tiêu:** giải thích virtual thread và carrier thread, xác định chính xác loại *pinning* được JEP 491 xử lý, phân biệt tình trạng giữ monitor với việc giữ carrier, sử dụng `synchronized` an toàn trên JDK 24+, quan sát các trường hợp pinning còn lại bằng JFR và lập kế hoạch kiểm thử/nâng cấp.

**Trạng thái phiên bản:** **JEP 491 — Synchronize Virtual Threads without Pinning** được tích hợp thành cải tiến runtime **chuẩn trong JDK 24**. Đây không phải API preview hay tính năng cần bật `--enable-preview`. Virtual threads đã là tính năng chuẩn từ **JDK 21 (JEP 444)**. Ở JDK 24 trở lên, `synchronized` thông thường không còn là nguyên nhân trực tiếp khiến một virtual thread bị *pin* vào carrier khi nó chờ monitor hoặc gặp blocking operation trong vùng đồng bộ. Điều này tiếp tục có ý nghĩa khi chạy các bản JDK hiện hành.

**Giới hạn bắt buộc nhớ:** JEP 491 **không xóa mọi pinning**, không làm mọi câu lệnh blocking trở nên không tốn chi phí, không sửa race condition/deadlock, cũng không biến virtual threads thành giải pháp tăng tốc CPU. Những lời khuyên cũ kiểu “hễ có `synchronized` thì phải chuyển thành `ReentrantLock` để virtual threads không pin” áp dụng cho hành vi **JDK 21–23**, không nên sao chép nguyên vào code chạy **JDK 24+**.

## 1. Vì sao virtual threads cần không giữ carrier khi chờ?

### 1.1. Hai loại thread và một bộ lập lịch

Java phân biệt:

- **Platform thread**: `Thread` gắn với thread hệ điều hành (OS thread) trong suốt thời gian sống; việc có quá nhiều platform threads làm tiêu tốn bộ nhớ/tài nguyên hệ điều hành.
- **Virtual thread**: cũng là `java.lang.Thread`, nhưng được JVM lập lịch; trong lúc thực thi Java code, nó được *mount* lên một platform thread gọi là **carrier**.
- **Unmount**: khi virtual thread đi vào một thao tác chờ được hỗ trợ, JVM có thể tạm treo virtual thread và giải phóng carrier để chạy virtual thread khác. Khi sẵn sàng, nó được mount lại, có thể trên carrier khác.
- **Pinning**: trong một số tình huống, virtual thread không thể unmount khi blocking, khiến carrier cũng bị giữ lại suốt thời gian chờ. Nếu xảy ra thường xuyên và kéo dài, throughput của hệ thống có thể giảm.

```text
Virtual thread A ── mount ──> Carrier #1 ──> CPU
       │
       ├─ Chạy mã Java / xử lý request
       │
       ├─ Gặp blocking operation có thể unmount
       │       └─ A tạm treo; Carrier #1 phục vụ Virtual thread B
       │
       └─ Khi sẵn sàng: A được mount lại (không cần cùng carrier)
```

Vì virtual threads nhẹ, một ứng dụng nhiều request chờ I/O có thể sử dụng rất nhiều virtual threads nhưng không cần số carrier tương ứng bằng số request. **Virtual threads tăng khả năng mở rộng khi tác vụ chờ I/O**, không tự làm một phép tính CPU đơn lẻ nhanh hơn.

### 1.2. Khi nào giữ carrier thành vấn đề?

Giả sử một server có rất nhiều request, mỗi request chờ database hoặc mạng. Nếu các virtual threads có thể unmount trong khi chờ, những carrier hữu hạn sẽ tiếp tục xử lý request khác. Nếu nhiều virtual threads bị pin trong lúc chờ lâu, số carrier còn rảnh giảm; tác vụ sẵn sàng chạy có thể phải đợi.

Tuy vậy, **pinning không đồng nghĩa bug về dữ liệu**. Nó là vấn đề tài nguyên và khả năng phục vụ đồng thời. Cần phân biệt ba tình trạng:

| Tình trạng | Bản chất | Câu hỏi chẩn đoán |
| --- | --- | --- |
| **Chờ monitor** | Thread đợi lấy khóa từ `synchronized` | Ai đang giữ lock và trong bao lâu? |
| **Pinning carrier** | Virtual thread đang blocking nhưng không thể unmount | Có native/foreign/VM frame hoặc nguyên nhân pinning khác không? |
| **Deadlock** | Các thread chờ tài nguyên lẫn nhau và không thể tiến triển | Có chu trình khóa hoặc phụ thuộc vòng không? |

Một thread **có thể chờ monitor mà không pin carrier** trên JDK 24+. Điều này làm giảm áp lực carrier, nhưng không làm biến mất thời gian chờ lock.

## 2. `synchronized` vốn bảo đảm điều gì?

Java dùng **intrinsic monitor** cho một object. Cú pháp:

```java
private final Object lock = new Object();

void update() {
    synchronized (lock) {
        // Chỉ một thread được giữ monitor này tại một thời điểm.
    }
}
```

Hoặc khóa implicit monitor của `this`:

```java
synchronized void update() {
    // Tương đương synchronized (this) quanh thân method.
}
```

Mỗi monitor cung cấp **mutual exclusion** và **happens-before** theo Java Memory Model khi một thread nhả monitor và thread khác lấy monitor đó sau này. `synchronized` giúp bảo vệ invariant của trạng thái chung; JEP 491 **không thay đổi** các bảo đảm cơ bản này.

Ví dụ dùng được trên **Java 21+**:

```java
public final class ThreadSafeCounter {
    private long value;

    public synchronized void increment() {
        value++;
    }

    public synchronized long get() {
        return value;
    }
}
```

Trong khi các thread cùng tăng `value`, `synchronized` bảo đảm không mất lượt tăng vì race condition và `get()` quan sát giá trị phù hợp với đồng bộ hóa. Thay vào đó dùng `volatile long value` **không đủ** để làm phép `value++` trở thành atomic. Lựa chọn khác có thể là `AtomicLong` nếu đáp ứng tốt hơn yêu cầu.

### 2.1. Pinning không phải đặc tính ngữ nghĩa của `synchronized`

Quy tắc monitor trong ngôn ngữ Java và cách HotSpot quản lý việc **mount/unmount** virtual threads là hai tầng khác nhau:

```text
          Java language / memory model
           synchronized và monitor
                    │
      mutual exclusion + happens-before
                    │
              HotSpot runtime
     ┌──────────────┴───────────────┐
     │                              │
JDK 21–23                        JDK 24+
cơ chế monitor                    JEP 491
có thể pin carrier                thay đổi quản lý monitor
khi blocking                      để virtual thread unmount
```

Do đó, đổi JDK có thể cải thiện khả năng mở rộng mà **không cần sửa lại mọi `synchronized`**. Vẫn phải giữ việc bảo vệ dữ liệu và xử lý khóa cẩn thận như trước.

## 3. Trước JDK 24, những tình huống monitor nào gây pinning?

Trong các JDK **21–23**, virtual thread có thể bị pin khi:

1. **Blocking khi đi vào `synchronized`** vì monitor đang do thread khác giữ.
2. **Blocking bên trong `synchronized`**, ví dụ `Thread.sleep`, chờ I/O mạng hoặc park.
3. **Gọi `Object.wait()`** trên monitor và chờ được đánh thức.

Ví dụ minh họa vấn đề cũ:

```java
private final Object lock = new Object();

void slowOperation() throws InterruptedException {
    synchronized (lock) {
        Thread.sleep(500); // JDK 21–23: sleep khi đang giữ monitor có thể pin.
    }
}
```

Ở JDK 21–23, một virtual thread đang `sleep` **trong vùng monitor** có thể tiếp tục chiếm carrier. Cùng ví dụ trên ở **JDK 24+** không còn pin carrier chỉ vì giữ monitor. Từ đó suy ra: thay `synchronized` bằng `ReentrantLock` **chỉ vì lý do pinning do monitor** không còn là khuyến nghị chung cho JDK 24+.

**Nhưng:** dù không pin carrier, `sleep` trong vùng khóa vẫn **giữ monitor**. Các thread khác muốn lấy cùng `lock` vẫn phải đợi 500 ms hoặc lâu hơn. JEP 491 thay đổi **cách JVM chờ**, không loại bỏ **cạnh tranh tài nguyên được bảo vệ bởi khóa**.

## 4. JEP 491 đã thay đổi gì trong HotSpot?

Mục tiêu của JEP 491 là cho phép virtual threads chờ các hoạt động monitor mà **không buộc giữ carrier đang mount**.

### 4.1. Ba tình huống cải tiến chính

| Hoạt động | JDK 21–23 | JDK 24+ với JEP 491 |
| --- | --- | --- |
| Chờ vào `synchronized` vì monitor đang bị giữ | Có thể pin carrier khi blocked | Có thể unmount, carrier phục vụ tác vụ khác |
| Chờ I/O / `sleep` / `park` được hỗ trợ trong vùng `synchronized` | Giữ monitor khiến virtual thread bị pin | Có thể unmount mà vẫn duy trì đúng ownership của monitor |
| `Object.wait()` trong vùng đồng bộ hợp lệ | Cơ chế cũ có thể pin | Có thể chờ và được đánh thức mà không pin **chỉ vì monitor**; quy tắc release/reacquire vẫn giữ nguyên |

JEP 491 điều chỉnh thực thi monitor sao cho ownership gắn đúng với **virtual thread** và không làm pin nó với carrier. Khi virtual thread không chạy, carrier được sử dụng lại; khi virtual thread tiếp tục, JVM khôi phục bối cảnh và quan hệ monitor đúng quy tắc.

### 4.2. Điều không thay đổi

- `synchronized` vẫn **loại trừ tương hỗ**: hai virtual threads không cùng sở hữu monitor theo cách làm mất tính chính xác của critical section.
- `wait()` phải gọi khi **đang giữ monitor**; nó nhả monitor để chờ và lấy lại monitor trước khi trở về theo đúng hợp đồng.
- `notify()`/`notifyAll()` chỉ gửi tín hiệu đến các thread đang chờ monitor; chúng **không tự nhả khóa ngay lập tức** cho tới khi thread thông báo rời vùng đồng bộ.
- Java vẫn có deadlock, starvation và contention nếu lập trình viên thiết kế khóa chưa phù hợp.
- Native/foreign calls và một số đường thực thi JVM vẫn có thể pin carrier.
- Nếu thao tác blocking không hỗ trợ unmount hoặc bị pin vì nguyên nhân **khác monitor**, JEP 491 không bảo đảm carrier được giải phóng.

## 5. Ví dụ thực tế: monitor bảo vệ trạng thái và blocking I/O

Xét một dịch vụ cache nhỏ:

```java
import java.util.HashMap;
import java.util.Map;

public final class LockedCache {
    private final Map<String, String> cache = new HashMap<>();

    public String getOrLoad(String key) throws InterruptedException {
        synchronized (cache) {
            String result = cache.get(key);
            if (result != null) {
                return result;
            }

            // Giả lập I/O của nguồn dữ liệu: 100 ms.
            Thread.sleep(100);
            result = "value-" + key;
            cache.put(key, result);
            return result;
        }
    }
}
```

Code này biên dịch trên Java 21+. Từ **JDK 24**, `Thread.sleep` trong vùng `synchronized` không còn là nguyên nhân trực tiếp pin carrier. Nhưng code **vẫn có vấn đề hiệu năng**: mọi request trùng hoặc khác `key` đều phải xếp hàng vì lock phủ cả quá trình tải dữ liệu.

**Không pin carrier** và **không giữ lock dài** là hai mục tiêu độc lập:

| Tiêu chí | Trong `synchronized` ở ví dụ | Nếu đưa công việc chờ ra ngoài lock |
| --- | --- | --- |
| Pinning do monitor trên JDK 24+ | Không | Không |
| Thời gian giữ monitor | Khoảng thời gian I/O cộng thao tác Map | Ngắn hơn |
| Mức song song của các key độc lập | Bị hạn chế bởi một lock | Có thể cải thiện |
| Rủi ro nạp trùng key | Thường tránh được khi chỉ một thread nạp | Phải xử lý riêng nếu không muốn tải trùng |

Một cách thiết kế khác là dùng `ConcurrentHashMap`, cơ chế tải theo khóa hoặc future/promise có kiểm soát, tùy yêu cầu cache. **Đừng tùy tiện chuyển I/O ra ngoài khóa mà làm mất invariant hoặc sinh tải trùng ngoài ý muốn**; hãy xác định yêu cầu nhất quán trước.

### 5.1. Tách khối tính toán khỏi thời gian chờ khi có thể

Với một tác vụ chờ dịch vụ ngoài, nếu lock chỉ bảo vệ bộ đếm thống kê, nên giữ lock trong phần cập nhật ngắn:

```java
import java.util.concurrent.atomic.AtomicLong;

public class RequestMetrics {
    private final AtomicLong completed = new AtomicLong();

    String request(String key) throws InterruptedException {
        String response = simulateRemote(key); // Chờ ở ngoài critical section.
        completed.incrementAndGet();
        return response;
    }

    private static String simulateRemote(String key)
            throws InterruptedException {
        Thread.sleep(100);
        return "response-" + key;
    }

    long completedCount() {
        return completed.get();
    }
}
```

`AtomicLong` ở đây phù hợp vì yêu cầu chỉ là tăng đếm atomic. Nếu invariant gồm **nhiều field phải thay đổi cùng nhau**, cần dùng lock hoặc cách đồng bộ khác cho toàn bộ invariant; không thay bằng một atomic field rồi cho rằng hệ thống đã thread-safe.

## 6. Ví dụ chạy virtual threads qua một synchronized block

Chương trình sau dùng **API chuẩn từ Java 21** và được thiết kế để chạy cả trên JDK 21 lẫn JDK 24+:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public class MonitorWithVirtualThreads {
    private static final Object LOCK = new Object();
    private static long counter;

    private static void increment() {
        synchronized (LOCK) {
            counter++;
        }
    }

    public static void main(String[] args) throws Exception {
        try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
            List<Future<?>> tasks = new ArrayList<>();
            for (int i = 0; i < 10_000; i++) {
                tasks.add(executor.submit(
                    MonitorWithVirtualThreads::increment
                ));
            }
            for (Future<?> task : tasks) {
                task.get(); // Bảo đảm mọi tác vụ đã hoàn tất.
            }
        }

        if (counter != 10_000) {
            throw new AssertionError("Expected 10000, got " + counter);
        }
        System.out.println("counter=" + counter);
    }
}
```

Kết quả mong đợi:

```text
counter=10000
```

Ví dụ giúp kiểm tra **tính đúng đắn của monitor** và lifecycle executor. Nó **không chứng minh trực tiếp đã có hoặc không có pinning**, vì critical section chỉ làm một phép tăng rất nhanh. Muốn đánh giá tác động của JEP 491, phải thiết kế workload có chờ lâu, có contention hoặc I/O thích hợp, rồi thu thập chỉ số thay vì nhìn mỗi thời gian chạy một vòng nhỏ.

### 6.1. Thử nghiệm minh họa chờ trong monitor

```java
import java.util.concurrent.CountDownLatch;

public class BlockingInsideMonitor {
    private static final Object LOCK = new Object();

    public static void main(String[] args) throws InterruptedException {
        CountDownLatch inside = new CountDownLatch(1);

        Thread sleeper = Thread.ofVirtual().start(() -> {
            synchronized (LOCK) {
                inside.countDown();
                try {
                    Thread.sleep(1_000);
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            }
        });

        inside.await();

        Thread independent = Thread.ofVirtual().start(
            () -> System.out.println("Independent task completed")
        );

        independent.join();
        sleeper.join();
    }
}
```

Bài thực hành:

1. Chạy chương trình với JDK 21 hoặc 23 và JDK 24+.
2. Với môi trường kiểm thử riêng, có thể thêm `-Djdk.virtualThreadScheduler.parallelism=1` để giảm số carrier mục tiêu, khiến khác biệt về khả năng phục vụ tác vụ độc lập dễ quan sát hơn.
3. Dùng JFR để đo nếu có pinning; đừng chỉ dựa vào một dòng `println` hoặc một lần đo thời gian.

**Lưu ý kỹ thuật:** cờ `jdk.virtualThreadScheduler.parallelism` là tham số bộ lập lịch phục vụ kiểm thử, **không phải** cách khắc phục deadlock hay giải pháp tối ưu production mặc định. Một lần chạy cụ thể vẫn chịu tác động của JVM, OS, JIT và lịch thực thi; kết luận dựa vào nhiều lần đo và dữ liệu JFR.

## 7. `Object.wait` và `notifyAll` vẫn tuân theo điều kiện vòng lặp

JEP 491 cũng xử lý trường hợp virtual threads cần dùng cơ chế chờ/tín hiệu dựa trên monitor. Mẫu mã an toàn vẫn dùng vòng `while`, không dùng `if`, vì có thể xảy ra **spurious wakeups** và nhiều thread có thể cạnh tranh điều kiện sau khi thức dậy.

```java
public final class Gate {
    private boolean open;

    public synchronized void awaitOpen() throws InterruptedException {
        while (!open) {
            wait(); // Nhả monitor, chờ, rồi phải lấy lại monitor trước khi về.
        }
    }

    public synchronized void open() {
        open = true;
        notifyAll();
    }
}
```

Ở JDK 24+, virtual thread có thể chờ `Object.wait()` mà không pin carrier **chỉ vì cơ chế monitor này**. Nhưng:

- `wait()` vẫn nhả monitor của đối tượng đang được đợi; `notifyAll()` không thay đổi quyền sở hữu monitor.
- Lời gọi `wait()` ngoài synchronized tương ứng sẽ ném `IllegalMonitorStateException`.
- Không được coi `notifyAll()` là cam kết mọi thread sẽ lập tức tiếp tục; chúng phải cạnh tranh lấy lại monitor.
- Cancellation/interruption vẫn có thể báo `InterruptedException`, cần xử lý theo hợp đồng API.
- Với yêu cầu `await` điều kiện phức tạp, timeout hoặc nhiều loại tín hiệu, `ReentrantLock` và `Condition` vẫn là các lựa chọn hữu ích **vì tính năng đồng bộ**, không phải vì cần tránh monitor pinning trên JDK 24+.

## 8. `ReentrantLock` có còn cần thiết không?

**Có**, nhưng lựa chọn nên dựa trên những đặc tính của khóa:

| Nhu cầu | `synchronized` | `ReentrantLock` |
| --- | --- | --- |
| Khóa ngắn, bảo vệ invariant chung | Thường đủ và dễ đọc | Có thể dùng nhưng thêm quản lý thủ công |
| `tryLock()` không chờ | Không có API tương đương trực tiếp | Có |
| Khóa có timeout | Không có cú pháp acquire-timeout đơn giản | `tryLock(timeout, unit)` |
| Chờ lấy khóa có thể interrupt | Không có API monitorenter interruptible trực tiếp | `lockInterruptibly()` |
| Nhiều `Condition` trên cùng lock | `wait/notify` ít biểu đạt hơn | Hỗ trợ `newCondition()` |
| Mục đích duy nhất là tránh monitor pinning **trên JDK 24+** | **Không cần thay** chỉ vì điều này | Không mang lợi ích đặc thù ấy |

Ví dụ khi yêu cầu timeout là có thật:

```java
import java.util.concurrent.TimeUnit;
import java.util.concurrent.locks.ReentrantLock;

public class TimedAccess {
    private final ReentrantLock lock = new ReentrantLock();
    private int value;

    public boolean incrementWithTimeout() throws InterruptedException {
        if (!lock.tryLock(200, TimeUnit.MILLISECONDS)) {
            return false;
        }
        try {
            value++;
            return true;
        } finally {
            lock.unlock();
        }
    }
}
```

`finally` bảo đảm nhả lock khi code bên trong ném ngoại lệ. Với `synchronized`, compiler/JVM giúp nhả monitor khi rời block do exception; không cần viết `unlock()` thủ công.

**Cẩn thận:** việc thay một cách cơ học `synchronized` → `ReentrantLock` có thể làm mất thiết kế `wait/notify` ban đầu, gây sai thứ tự khóa, quên `unlock()` hoặc phá khả năng tương thích. Trên JDK 24+ hãy kiểm tra hiệu năng thực tế và yêu cầu API trước khi refactor.

## 9. Pinning nào vẫn có thể xảy ra trên JDK 24 và mới hơn?

JEP 491 xử lý **pinning liên quan monitor Java thông thường**. Pinning còn lại có thể do:

1. **Native methods/JNI và foreign functions**: virtual thread đi qua native/FFM code và chưa thể unmount an toàn ở những đường thực thi nhất định.
2. **Callback từ native/foreign code trở về Java** rồi đi vào blocking operation khi stack còn native frame, làm carrier không được giải phóng.
3. **Một số hoạt động JVM liên quan nạp/khởi tạo class**, chẳng hạn chờ hoàn tất khởi tạo một class do thread khác thực hiện.
4. **Một số I/O hoặc thao tác hệ điều hành không hỗ trợ unmount tại điểm chờ**, tùy implementation, nền tảng và phiên bản runtime.

Các mục này là **khả năng cần quan sát**, không có nghĩa mọi lời gọi JNI, mọi class loading hoặc mọi thao tác file đều chắc chắn phát sinh JFR pinning event. Ngay cả trường hợp một OS thread bị blocking, không phải mọi biểu hiện chậm đều mang nguyên nhân pinning giống nhau. Phải nhìn vào stack trace, sự kiện JFR, loại thao tác và điều kiện tải cụ thể.

Đặc biệt khi ứng dụng dùng thư viện JDBC, TLS provider, driver native, JNI agent hoặc FFM, hãy xác định **phần nào thật sự đi qua native code** và kiểm thử trên đúng JDK/runtime triển khai. Chỉ nhìn vào mã ứng dụng không đủ để kết luận thư viện phía dưới luôn hỗ trợ unmount.

## 10. Quan sát bằng Java Flight Recorder (JFR) và thread dump

### 10.1. `jdk.VirtualThreadPinned`: công cụ chẩn đoán đúng cho JDK 24+

**JFR** có event `jdk.VirtualThreadPinned` để ghi nhận virtual thread bị pin khi chờ. Trên JDK 24, event này mặc định được bật với **ngưỡng 20 ms**; vì vậy sự kiện không xuất hiện **không chứng minh pinning hoàn toàn không tồn tại**. Có thể không có tình huống pinning trong mẫu tải, hoặc những lần xảy ra ngắn hơn ngưỡng.

Các event khác liên quan:

| Event | Ý nghĩa | Hướng sử dụng |
| --- | --- | --- |
| `jdk.VirtualThreadPinned` | Chờ trong khi giữ carrier lâu hơn threshold | Tìm vị trí, nguyên nhân, tần suất và thời gian pinning |
| `jdk.VirtualThreadSubmitFailed` | Scheduler không submit/unpark virtual thread thành công | Theo dõi dấu hiệu vấn đề tài nguyên hoặc scheduler |
| `jdk.VirtualThreadStart` / `jdk.VirtualThreadEnd` | Virtual thread bắt đầu/kết thúc (thường tắt mặc định) | Chỉ bật thêm khi cần phân tích vòng đời, tránh volume sự kiện lớn |

Bật recording khi khởi động ứng dụng:

```bash
java -XX:StartFlightRecording=filename=pinning.jfr,dumponexit=true -jar app.jar
```

Hoặc ghi nhận một ứng dụng đang chạy bằng `jcmd`:

```bash
jcmd <PID> JFR.start name=pin-check settings=profile duration=60s filename=pinning.jfr
```

Sau khi recording đã hoàn tất:

```bash
jfr print --events jdk.VirtualThreadPinned pinning.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed pinning.jfr
```

`<PID>` là placeholder, thay bằng process ID ứng dụng thật. Thông tin sự kiện cụ thể (stack trace, operation, reason, carrier, threshold) có thể khác theo release và cấu hình JFR. Nếu cần ghi nhận những lần pin ngắn, điều chỉnh **threshold của event JFR** trong JDK Mission Control/cấu hình JFR thích hợp và cân nhắc chi phí thu thập dữ liệu.

### 10.2. Đừng dựa vào cờ chẩn đoán đã lỗi thời

Hướng dẫn JDK 21–23 thường đề xuất:

```bash
# CÁCH CŨ: chỉ có ý nghĩa với những JDK cũ, không dùng để chẩn đoán JDK 24+.
java -Djdk.tracePinnedThreads=full -jar app.jar
```

Từ **JDK 24**, `jdk.tracePinnedThreads` không còn cung cấp cơ chế chẩn đoán cũ và **không nên sử dụng để kiểm tra pinning**. Vì đây là một Java system property, truyền nó có thể không gây lỗi JVM, nhưng **không có stack trace cũng không đồng nghĩa đã hết pinning**. Cách tương ứng cho JDK 24+ là JFR với `jdk.VirtualThreadPinned`.

### 10.3. Thread dump dành cho virtual threads

```bash
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
```

Dùng thread dump để quan sát virtual threads đang chờ, điểm blocking và đường gọi; kết hợp với JFR để xác định **pinning lâu**, **contention** hoặc **deadlock**. Dạng JSON thuận lợi cho công cụ xử lý tự động. Thread dump này khác một số thread dump truyền thống: không nên giả định nó luôn có mọi địa chỉ object/monitor hay thống kê JNI.

Khi điều tra vấn đề scalability, thu thập cùng lúc **throughput**, **p95/p99 latency**, **tần suất và thời gian event pinning**, **CPU**, **GC**, và trạng thái kết nối/lock. Một event `jdk.VirtualThreadPinned` ngắn và hiếm không đủ để kết luận đó là nguyên nhân gây nghẽn hệ thống.

## 11. Giới hạn tài nguyên và chống nghẽn ngoài monitor

Virtual threads rẻ hơn platform threads nhưng **không làm tài nguyên bên ngoài vô hạn**. Ví dụ database chỉ cho phép 20 kết nối thì tạo 10.000 virtual threads không tăng được giới hạn đó. Nên sử dụng pool kết nối đúng cách, rate limit hoặc `Semaphore` khi cần.

```java
import java.util.concurrent.Semaphore;

public final class ExternalServiceLimiter {
    private final Semaphore permits = new Semaphore(20);

    public String fetch(String key) throws InterruptedException {
        permits.acquire();
        try {
            // Thay bằng call thực có timeout khi tích hợp hệ thống.
            Thread.sleep(50);
            return "data-" + key;
        } finally {
            permits.release();
        }
    }
}
```

Mỗi virtual thread có thể chờ semaphore mà không cần một thread pool 20 worker chỉ để giới hạn truy cập. Trong production, thêm timeout, cancellation, metrics và cách xử lý lỗi theo hợp đồng của dịch vụ. Nếu pool kết nối đã làm nhiệm vụ giới hạn tương đương, không tự động thêm semaphore trùng chức năng.

**Không nên tạo pool virtual threads chỉ để tiết kiệm virtual thread**; `Executors.newVirtualThreadPerTaskExecutor()` khởi tạo một virtual thread cho mỗi task, còn giới hạn tài nguyên dùng công cụ đúng mục đích.

## 12. Quy trình đánh giá và nâng cấp JDK

### Bước 1 — Xác định JDK thật của ứng dụng

```bash
java --version
javac --version
```

Xác nhận compiler, runtime, container image, vendor và framework. Với virtual threads, **JDK 21–23** và **JDK 24+** có hành vi pinning do `synchronized` khác nhau. Không lấy bài viết cũ dùng JDK 21 rồi áp dụng mọi kết luận vào JDK 24/25/26/27.

### Bước 2 — Định nghĩa workload có ý nghĩa

Chọn request path thực sự có nhiều blocking I/O hoặc monitor contention; đo baseline trên JDK mục tiêu. Tránh benchmark giả như 100 task `System.out.println`, vì console I/O và serialization của logger có thể làm nhiễu đáng kể.

### Bước 3 — Thu thập JFR và đặc tính chờ

Tách bạch:

- Virtual thread chờ lock, nhưng carrier đã được giải phóng.
- Virtual thread chờ do native/VM frame nên carrier bị giữ.
- Virtual thread đang làm CPU-bound và không có lý do unmount.
- Hệ thống bị giới hạn bởi database/network/connection pool.

Đừng quy mọi p99 latency cao thành pinning. Xác định bottleneck bằng dữ liệu để tránh refactor nhầm.

### Bước 4 — Kiểm chứng đúng đắn đồng thời

Việc JEP 491 sửa pinning **không chứng minh** hệ thống không có lost update, race, deadlock hoặc thread leak. Chạy test concurrent cùng dữ liệu biên, kiểm tra invariant và lifecycle task, đảm bảo interruption/cancellation được xử lý.

### Bước 5 — So sánh kết quả và quyết định

Nếu ứng dụng có nguồn lực nâng cấp, thử JDK 24+ hoặc JDK được tổ chức hỗ trợ cùng framework/driver thích hợp để hưởng cải tiến của JEP 491. Những cải tiến khác của JDK 24 (Stream Gatherers, Class-File API, AOT, mật mã hậu lượng tử) có thể có giá trị độc lập; **JEP 491 là thay đổi runtime và không yêu cầu chỉnh sửa source code chỉ để bật nó**.

Cần đánh giá chính sách phát hành: **JDK 24 không phải bản LTS**; các môi trường production thường nên chọn bản JDK được nhà cung cấp duy trì và vá bảo mật phù hợp. Không sao chép giả định về nhà cung cấp hoặc cờ diagnostic từ một JDK cũ.

## 13. Các lỗi tư duy thường gặp

| Nhận định | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Từ Java 24, mọi blocking operation không pin carrier.” | Vẫn có native/FFM và một số tình huống VM | JEP 491 giải quyết phần lớn **monitor-related pinning** |
| “Không pin thì `synchronized` chạy song song cùng một khóa.” | Đánh đồng carrier với monitor ownership | Mutual exclusion vẫn bảo đảm, thread khác tiếp tục chờ lock |
| “Phải đổi mọi `synchronized` sang `ReentrantLock`.” | Lặp lại lời khuyên trước JDK 24 | Chọn `ReentrantLock` vì `tryLock`, timeout, `Condition` hoặc yêu cầu riêng |
| “`Thread.sleep` bên trong lock luôn vô hại từ Java 24.” | Vẫn giữ lock và chặn các tác vụ cần lock đó | Cân nhắc giảm critical section nếu phù hợp invariant |
| “Không có JFR event là không có pinning.” | Event có threshold, có thể thiếu workload đại diện | Tăng độ bao phủ, xem ngưỡng và chỉ số hệ thống |
| “Virtual thread là công cụ tăng tốc thuật toán CPU-bound.” | Nhầm throughput tác vụ I/O với tốc độ tính toán | Dùng concurrency theo bottleneck, không kỳ vọng CPU miễn phí |
| “`-Djdk.tracePinnedThreads` vẫn là cách đo trên JDK 24+.” | Cơ chế cũ đã lỗi thời | Dùng JFR `jdk.VirtualThreadPinned` |
| “JEP 491 sửa deadlock.” | Monitor semantics không đổi | Vẫn phải thống nhất thứ tự lock, giới hạn thời gian giữ và test deadlock |

## 14. Bài tập tự luyện

**Bài 1 — Giải thích lời khuyên trước/sau JDK 24.** Một thư viện dùng `synchronized` quanh socket I/O. Trình bày khác biệt về carrier pinning trên JDK 21 so với JDK 24. Vì sao việc giữ lock quanh I/O có thể vẫn là một bottleneck?

**Bài 2 — Thử nghiệm pinning.** Chạy `BlockingInsideMonitor` trên hai JDK (nếu có) với các test tương tự, rồi thu thập JFR. Tách kết luận về **có carrier pinning hay không** và **có nhiều thread chờ cùng monitor hay không**.

**Bài 3 — Quan sát và ngưỡng.** Ghi JFR ở một workload nhiều request, lọc `jdk.VirtualThreadPinned`. Nêu hai lý do hợp lệ khiến JFR không có event dù ứng dụng vẫn có thao tác blocking.

**Bài 4 — Kiểm soát tài nguyên.** Một service dùng 5.000 virtual threads để gọi backend có giới hạn 30 kết nối. Viết giải pháp với connection pool hoặc `Semaphore`; giải thích vì sao thread pool nhỏ không phải cách ưu tiên chỉ để limit virtual threads.

**Bài 5 — Tính đúng đắn của monitor.** Chạy `MonitorWithVirtualThreads` với 10.000 lượt tăng. Thay `increment()` thành không đồng bộ, xác định vì sao kết quả có thể sai; sau đó thay bằng `AtomicLong` và nêu khác biệt với nhiều-field invariant.

**Bài 6 — Tính năng `Object.wait`.** Viết hai virtual threads: một thread `awaitOpen()`, một thread gọi `open()` sau một sự kiện. Giải thích lý do phải dùng `while (!open)` và tác dụng của `notifyAll()` trên monitor.

**Bài 7 — Đọc code cũ.** Một hướng dẫn đề nghị thay hết `synchronized` bằng `ReentrantLock` và chạy `-Djdk.tracePinnedThreads=full`. Nêu lý do cách này sai thời điểm đối với JDK 24+, rồi đề xuất quy trình quan sát trên JDK hiện hành.

## 15. Nguồn tham khảo và kiểm chứng phiên bản

- [OpenJDK JEP 491 — Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): mục tiêu, phạm vi và thay đổi ở JDK 24.
- [Oracle JDK 24 — Significant Changes in JDK 24](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html): xác nhận JEP 491 là cải tiến runtime không cần preview.
- [Oracle JDK 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): carrier, pinning còn lại, hướng dẫn sử dụng `Semaphore`, `ExecutorService`, JFR và `jcmd`.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): virtual threads trở thành tính năng chuẩn từ JDK 21.
- [Inside Java — Performance Improvements in JDK 24, 19/03/2025](https://inside.java/2025/03/19/performance-improvements-in-jdk24/): giải thích tác động JEP 491 và việc bỏ khuyến nghị thay mọi monitor bằng lock.
- [Inside Java — New Loom Builds Improve Monitors, 22/06/2024](https://inside.java/2024/06/22/quality-heads-up/): quá trình xử lý monitorenter, blocking trong monitor, `Object.wait` và việc `jdk.tracePinnedThreads` không còn xuất stack trace trên thiết kế mới.
- [Oracle JDK 26 — Virtual Threads](https://docs.oracle.com/en/java/javase/26/core/virtual-threads.html) và [Oracle JDK 27 — Virtual Threads](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html): tài liệu vận hành và JFR mới hơn.
- [Dev.java — Virtual Threads](https://dev.java/learn/new-features/virtual-threads/): giải thích diễn tiến JDK 21–23 so với cải tiến JDK 24+.

**Ghi nhớ:** từ JDK 24, `synchronized` và các thao tác monitor thông thường **không còn buộc virtual thread giữ carrier khi blocking**. Đây là cải tiến về cách JVM lập lịch, **không phải thay đổi quy tắc loại trừ tương hỗ**. Hãy giữ cách đồng bộ đúng đắn, tránh critical section không cần thiết, quan sát pinning còn lại bằng JFR và chỉ tối ưu sau khi xác định bottleneck thật trên JDK đang triển khai.
