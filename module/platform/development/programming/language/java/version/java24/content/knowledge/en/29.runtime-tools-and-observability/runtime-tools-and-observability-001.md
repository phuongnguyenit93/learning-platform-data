# Giám sát scheduler qua VirtualThreadSchedulerMXBean mới của JDK 24

> **Chương:** Công cụ và quan sát runtime — **JAVA_VERSION_JAVA24**. Bài học giới thiệu `jdk.management.VirtualThreadSchedulerMXBean`, một giao diện **JMX/MXBean đặc thù của JDK**, được bổ sung trong **JDK 24** để giám sát và điều chỉnh mức song song mục tiêu của scheduler phục vụ **virtual threads**. Trọng tâm là thu thập số liệu, diễn giải đúng những chỉ số ước tính, kết hợp công cụ `jcmd`/JFR và đưa ra quyết định vận hành có kiểm chứng.

**Tính cập nhật, tháng 11/2026:** Oracle xác nhận `VirtualThreadSchedulerMXBean` có **`Since: 24`**, tiếp tục được cung cấp trong **JDK 25, 26 và 27**; không phải preview hay incubator. Đây là **API đặc thù của JDK trong module `jdk.management`**, không phải giao diện của thư viện Java SE chung cho mọi JVM implementation. **JDK 24** cũng bổ sung hai lệnh `jcmd Thread.vthread_scheduler` và `Thread.vthread_pollers` (JDK-8337199). Trên **JDK 24+**, **JEP 491** thay đổi tương tác virtual threads với `synchronized`: không còn pin carrier chỉ vì vào Java monitor thông thường. Hãy tránh lặp lại hướng dẫn dựa trên giả định JDK 21 rằng mọi `synchronized` đều gây pinning.

## 1. Mục tiêu học tập

Sau bài này, bạn sẽ biết:

1. Phân biệt **virtual thread**, **carrier platform thread**, **scheduler target parallelism** và **số virtual threads đang chờ chạy**.
2. Lấy `VirtualThreadSchedulerMXBean` bằng `ManagementFactory.getPlatformMXBean(...)`.
3. Đọc đúng `getParallelism()`, `getPoolSize()`, `getMountedVirtualThreadCount()` và `getQueuedVirtualThreadCount()`.
4. Xử lý sentinel `-1` của các chỉ số không biết được, không mặc định dữ liệu là tuyệt đối chính xác.
5. Truy cập bean qua `MBeanServer`/JMX với `ObjectName` chính thức.
6. Biết `setParallelism(int)` có thể **điều chỉnh toàn JVM**, nhưng không thay đổi số virtual thread hay tự giải quyết mọi nghẽn cổ chai.
7. Sử dụng `jcmd Thread.vthread_scheduler`, `Thread.vthread_pollers`, thread dumps và JFR để chẩn đoán theo ngữ cảnh.
8. Thiết kế workload thử nghiệm **CPU-bound** đối chiếu với virtual threads **park/sleep**, rồi quan sát sự thay đổi chỉ số.
9. Tránh nhầm `ThreadMXBean` truyền thống với bộ đếm virtual threads.
10. Đề xuất bảng metric, cảnh báo, quy trình điều tra và thử nghiệm khi tối ưu ứng dụng Java 24+.

**Yêu cầu:** JDK 24 hoặc mới hơn với module `jdk.management`, kiến thức cơ bản về Java threads, `ProcessHandle` hoặc PID khi dùng `jcmd`. Ví dụ dùng Java chuẩn cùng JDK-specific management API; không dùng thư viện bên ngoài.

## 2. Vấn đề cần giải quyết: hàng nghìn virtual threads trên ít carriers

`Thread.ofVirtual()` hoặc `Executors.newVirtualThreadPerTaskExecutor()` cho phép tạo nhiều virtual threads. Khác platform thread, mỗi virtual thread **không cần gắn vĩnh viễn với một OS thread**.

Khi một virtual thread cần chạy Java code, scheduler **mount** nó lên một **carrier** (platform thread). Khi virtual thread chờ I/O hoặc parking theo cách được hỗ trợ, nó thường **unmount**, trả carrier lại cho một virtual thread khác.

~~~mermaid
flowchart TD
    A["Virtual threads: A, B, C, D, ..."] --> B["Virtual thread scheduler<br/>target parallelism = P"]
    B --> C["Carrier platform thread 1"]
    B --> D["Carrier platform thread 2"]
    B --> E["Carrier platform thread ..."]
    C --> F["Chạy mã Java của virtual thread A"]
    D --> G["Chạy mã Java của virtual thread B"]
    F --> H["A chờ I/O → unmount"]
    H --> B
    B --> I["A sẵn sàng trở lại → queued"]
~~~

**Đọc sơ đồ như một mô hình khái niệm, không phải một scheduler contract:** Scheduler của OpenJDK/HotSpot được hiện thực bằng `ForkJoinPool`; cách xếp hàng, work stealing, bù carrier bị chặn và thực thi thực tế còn phụ thuộc phiên bản runtime.

### Ba nhóm trạng thái nên phân biệt

| Nhóm | Ví dụ | Có nhất thiết chiếm carrier? |
|---|---|---|
| **Mounted** | Virtual thread đang thực thi Java trên carrier | **Có**, tại thời điểm quan sát |
| **Queued/runnable** | Virtual thread sẵn sàng bắt đầu/tiếp tục nhưng chờ scheduler | **Chưa**, đang đợi được mount |
| **Parked/waiting** | Virtual thread đang đợi I/O, timer, lock hoặc tín hiệu được hỗ trợ | **Thường không**, nhưng có ngoại lệ pinning |

**Không có phép tính `virtualThreadCount = mounted + queued`.** Một virtual thread có thể đang **parked** mà không thuộc hai nhóm này. Hơn nữa, queued/mounted là **ước tính tức thời**, có thể thay đổi ngay trong khi bạn đang đọc.

### Liên hệ JDK 24 và JEP 491

Từ **JDK 24**, `synchronized` không còn tự khiến virtual thread bị pin carrier chỉ vì Java monitor thông thường (JEP 491). Tuy vậy, **native methods** và **foreign-function calls** vẫn có thể pin carrier, làm giảm khả năng unmount khi chờ. Vì thế, **không** dùng luận điểm cũ “cứ synchronized là pinning” để giải thích một dashboard trên JDK 24–27.

## 3. API mới nằm ở đâu và có trạng thái gì?

Tên giao diện đầy đủ:

~~~java
jdk.management.VirtualThreadSchedulerMXBean
~~~

- **Package:** `jdk.management`.
- **Module:** `jdk.management` (JDK-specific, exported API).
- **Since:** **24**.
- **JMX ObjectName chính thức:** `jdk.management:type=VirtualThreadScheduler`.
- **Kiểu cha:** `java.lang.management.PlatformManagedObject`.
- **Cách lấy trong chính JVM:** `ManagementFactory.getPlatformMXBean(VirtualThreadSchedulerMXBean.class)`.
- **Cách dùng trong công cụ JMX:** đọc MBean tại ObjectName trên; có thể dùng `ManagementFactory.getPlatformMXBean(connection, ...)` nếu có `MBeanServerConnection`.

**Đây không phải JEP preview, không cần `--enable-preview`.** Không sử dụng `jdk.incubator.*` hoặc `--enable-native-access`. Tuy nhiên, code **module có `module-info.java`** cần khai báo dependency vào `jdk.management` và `java.management`; classpath application có thể resolve module này theo cách cấu hình runtime/JDK.

Tài liệu Oracle JDK 24 Release Notes (JDK-8338890) gọi đây là interface mới để quan sát và quản lý scheduler qua JMX. Tính năng còn hiện diện trong Javadoc JDK 27 với **cùng các phương thức cốt lõi**.

## 4. Bốn chỉ số quan trọng và một thao tác điều chỉnh

~~~text
VirtualThreadSchedulerMXBean
├── int  getParallelism()
├── void setParallelism(int size)
├── int  getPoolSize()
├── int  getMountedVirtualThreadCount()
└── long getQueuedVirtualThreadCount()
~~~

| Phương thức | Nghĩa | Điều không được suy ra |
|---|---|---|
| **`getParallelism()`** | **Mức song song mục tiêu** của scheduler | Không phải tổng số virtual threads hoặc số OS cores luôn được dùng |
| **`getPoolSize()`** | Số carrier **platform threads đã được tạo và chưa kết thúc** trong pool | Không phải số carrier đang bận; có thể **lớn hơn target parallelism** |
| **`getMountedVirtualThreadCount()`** | **Ước tính** số virtual threads đang mounted, có thể trả `-1` | Không phải số virtual threads đang sống; có thể được **ước tính cao hơn thực tế** |
| **`getQueuedVirtualThreadCount()`** | **Ước tính** số virtual threads đang queue để bắt đầu/tiếp tục, có thể trả `-1` | Không tính toàn bộ threads đang đợi I/O/timer; không phải queue size tuyệt đối chính xác |
| **`setParallelism(int size)`** | Thay đổi **target parallelism** của scheduler đang chạy | Không bắt đầu/chấm dứt số lượng virtual threads theo giá trị này |

### 4.1. Giá trị của target parallelism

Theo implementation note của Oracle/HotSpot, scheduler là một `ForkJoinPool`, có:

- **Mức song song mặc định:** bằng `Runtime.getRuntime().availableProcessors()`.
- **Target parallelism tối thiểu:** **1**.
- **Target parallelism tối đa:** **32767** theo Javadoc.
- **`setParallelism(0)`** hoặc giá trị vượt giới hạn sẽ ném `IllegalArgumentException`.
- Một JVM/provider không hỗ trợ thay đổi target có thể ném `UnsupportedOperationException`.

`getParallelism()` cho **mức mục tiêu**. Nó **không ràng buộc tuyệt đối** số carrier mà scheduler có thể tạo trong mọi tình huống. `getPoolSize()` có thể **lớn hơn `getParallelism()`**, ví dụ vì cơ chế bù cho các worker bị chặn; đừng kết luận chỉ số bị sai nếu thấy điều đó.

### 4.2. Sentinel và độ chính xác ước lượng

Javadoc cho phép:

- `getPoolSize() == -1` nếu số thread không biết được.
- `getMountedVirtualThreadCount() == -1` nếu số mounted không biết được.
- `getQueuedVirtualThreadCount() == -1` nếu số queued không biết được.
- Mounted và queued có thể **overestimate**.

Vì thế, **`-1` là unknown**, không phải âm một thread đang sống. Khi xuất sang hệ thống metrics, đánh dấu missing/unknown hoặc bỏ sample, thay vì vẽ `-1` như một số lượng thật rồi tính ratio sai.

### 4.3. Vì sao đọc các chỉ số riêng biệt?

Các phép đo từ MXBean không phải một **snapshot nguyên tử của toàn scheduler**. Một virtual thread có thể chạy/park/unpark giữa hai lần đọc; không được coi tổng hoặc hiệu của các chỉ số là một invariant logic bất biến.

Đối với quan sát vận hành, ưu tiên **time series qua nhiều mẫu**, cùng workload/latency/CPU, thay vì suy đoán nguyên nhân từ một điểm đo.

## 5. Ví dụ đơn giản: đọc scheduler metrics trực tiếp

Tạo tệp **`VirtualSchedulerSnapshot.java`**:

~~~java
import java.lang.management.ManagementFactory;

import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerSnapshot {

    public static void main(String[] args) {
        VirtualThreadSchedulerMXBean scheduler =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (scheduler == null) {
            System.out.println(
                    "Virtual thread scheduler MXBean is unavailable");
            return;
        }

        System.out.println("ObjectName = " + scheduler.getObjectName());
        System.out.println("Parallelism = " + scheduler.getParallelism());
        System.out.println("Pool size = " + scheduler.getPoolSize());
        System.out.println("Mounted = "
                + scheduler.getMountedVirtualThreadCount());
        System.out.println("Queued = "
                + scheduler.getQueuedVirtualThreadCount());
    }
}
~~~

Biên dịch và chạy trên **JDK 24+**:

~~~shell
java --version
javac VirtualSchedulerSnapshot.java
java VirtualSchedulerSnapshot
~~~

Một dạng đầu ra **minh họa** (không phải con số đo thật trong bài):

~~~text
ObjectName = jdk.management:type=VirtualThreadScheduler
Parallelism = 8
Pool size = 0
Mounted = 0
Queued = 0
~~~

Các số có thể rất khác, kể cả khi chạy ngay sau khi JVM vừa khởi động. Scheduler chưa tạo carrier vì chưa có tải cũng có thể cho `pool size = 0`, trong khi `parallelism` là một mức mục tiêu khác 0.

**Không so những con số trên như expected output của unit test.** Chỉ xác nhận ObjectName, kiểu trả về, phạm vi hợp lệ và không gặp exception.

### 5.1. Vì sao `ManagementFactory.getThreadMXBean()` không thay thế được?

`ManagementFactory.getThreadMXBean()` trả về `java.lang.management.ThreadMXBean`, chủ yếu giám sát **platform threads**. Từ JDK 24, Javadoc của nó nói rõ **không hỗ trợ giám sát hoặc quản lý virtual threads**; `getThreadCount()` và `getTotalStartedThreadCount()` không phải tổng số virtual threads.

| Công cụ | Đếm/quan sát gì? |
|---|---|
| `ThreadMXBean.getThreadCount()` | Platform threads đang sống |
| `VirtualThreadSchedulerMXBean.getPoolSize()` | Carrier threads được scheduler tạo và chưa kết thúc |
| `VirtualThreadSchedulerMXBean.getMountedVirtualThreadCount()` | Ước tính virtual threads đang chiếm carrier |
| `VirtualThreadSchedulerMXBean.getQueuedVirtualThreadCount()` | Ước tính virtual threads chờ scheduling |
| `jcmd Thread.dump_to_file` | Chi tiết stacks của threads theo phạm vi được JDK hỗ trợ; khác metric tổng hợp |

**Không cộng `ThreadMXBean.getThreadCount()` với `getMountedVirtualThreadCount()` để tìm số threads OS**: những tập hợp đó có thể chồng nhau qua carriers, và đối tượng được đếm không cùng loại.

## 6. Ví dụ thực hành: so sánh CPU-bound và parked virtual threads

Để thấy **queued** không đồng nghĩa toàn bộ virtual threads, thử hai pha:

- **CPU-bound:** Nhiều virtual threads sẵn sàng chạy và thực hiện vòng lặp CPU trong thời gian ngắn. Nếu target parallelism thấp, một số tác vụ có thể xếp hàng.
- **Parked/timed wait:** Virtual threads dùng `Thread.sleep(...)`, thường unmount khỏi carrier. Chúng vẫn tồn tại nhưng không cần liên tục xuất hiện trong **mounted/queued**.

**Đây là workload mô phỏng để học quan sát**, không phải một benchmark sản phẩm. Không dùng vòng spin-wait dài trong một dịch vụ thật.

Tạo tệp **`VirtualSchedulerWorkload.java`**:

~~~java
import java.lang.management.ManagementFactory;
import java.time.Duration;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.atomic.AtomicInteger;

import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerWorkload {

    private static final int TASKS = 24;

    private static void printSample(
            String phase,
            VirtualThreadSchedulerMXBean bean,
            AtomicInteger completed) {
        System.out.printf(
                "%s parallelism=%d pool=%d mounted=%d queued=%d done=%d%n",
                phase,
                bean.getParallelism(),
                bean.getPoolSize(),
                bean.getMountedVirtualThreadCount(),
                bean.getQueuedVirtualThreadCount(),
                completed.get()
        );
    }

    private static void runPhase(
            String name,
            boolean cpuBound,
            VirtualThreadSchedulerMXBean bean)
            throws InterruptedException {

        CountDownLatch start = new CountDownLatch(1);
        AtomicInteger completed = new AtomicInteger();
        Thread[] threads = new Thread[TASKS];

        for (int i = 0; i < TASKS; i++) {
            threads[i] = Thread.ofVirtual()
                    .name(name + "-vt-" + i)
                    .start(() -> {
                        try {
                            start.await();
                            if (cpuBound) {
                                long deadline =
                                        System.nanoTime() + 150_000_000L;
                                while (System.nanoTime() < deadline) {
                                    Thread.onSpinWait();
                                }
                            } else {
                                Thread.sleep(Duration.ofMillis(350));
                            }
                        } catch (InterruptedException ex) {
                            Thread.currentThread().interrupt();
                        } finally {
                            completed.incrementAndGet();
                        }
                    });
        }

        start.countDown();

        // Lấy nhiều điểm đo: số liệu là estimate, không là snapshot.
        for (int sample = 0; sample < 15; sample++) {
            printSample(name, bean, completed);
            Thread.sleep(Duration.ofMillis(100));
        }

        for (Thread thread : threads) {
            thread.join();
        }

        printSample(name + "-final", bean, completed);
    }

    public static void main(String[] args)
            throws InterruptedException {
        VirtualThreadSchedulerMXBean bean =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);

        if (bean == null) {
            throw new IllegalStateException(
                    "JDK virtual thread scheduler MXBean not available");
        }

        System.out.println("scheduler=" + bean.getObjectName());
        runPhase("cpu", true, bean);
        runPhase("sleep", false, bean);
    }
}
~~~

### Chạy thử

Trên JDK 24+:

~~~shell
javac VirtualSchedulerWorkload.java
java -Djdk.virtualThreadScheduler.parallelism=2 VirtualSchedulerWorkload
~~~

Property `jdk.virtualThreadScheduler.parallelism` có trong implementation note của `Thread` Java 24; đặt trước tên main class để JVM nhận lúc khởi động. Lệnh trên giới hạn **mức song song mục tiêu ban đầu** thành 2 trong JVM thử nghiệm, nhằm làm hàng đợi dễ quan sát hơn.

**Không chạy thử nghiệm CPU-bound này trên JVM production.** Nó tạo 24 tác vụ bận CPU trong thời gian ngắn chỉ để minh họa; thời gian chính xác và số liệu vẫn chịu ảnh hưởng scheduling và máy thử.

### Cách đọc kết quả

Một dòng có dạng:

~~~text
cpu parallelism=2 pool=2 mounted=2 queued=14 done=8
~~~

Dòng này **chỉ mô phỏng định dạng**, không khẳng định chương trình luôn in các số đó. Trong thực tế, sampler có thể bắt gặp `queued=0` nếu tải xử lý đủ nhanh hoặc bị scheduling giữa các lần đọc.

| Điều có thể thấy | Cách diễn giải hợp lý |
|---|---|
| Pha `cpu` có queued tăng | Nhiều tác vụ runnable cạnh tranh carrier/scheduler |
| Pha `cpu` mounted xấp xỉ parallelism | Carrier đang bận thực thi một số virtual threads |
| Pha `sleep` mounted/queued nhỏ dù nhiều tasks chưa hoàn thành | Các virtual threads đang **sleep/park** và thường không chiếm carrier |
| Pool size giữ nguyên sau khi tải giảm | Carrier đã tạo **chưa kết thúc**, không có nghĩa vẫn đang bận |
| Mounted/queued có giá trị `-1` | Runtime không thể trả số đo, **không phải âm tải** |

**Không suy đoán hiệu năng từ riêng `queued`.** Một queue tăng nhất thời khi mở batch là bình thường. Để kết luận quá tải, cần thêm latency, throughput, CPU, blocking I/O và số request thực tế.

### Nếu thay `Thread.sleep` bằng blocking network I/O?

Trong trường hợp I/O được JDK hỗ trợ unmount, bạn có thể thấy nhiều virtual threads chờ network nhưng số mounted thấp. **Không** đồng nhất điều đó với service bị idle: các yêu cầu vẫn có thể chờ upstream, connection pool hoặc timeout. Khi đó cần kết hợp metrics của HTTP/DB, `jcmd Thread.vthread_pollers` và JFR events về socket.

## 7. Giám sát thông qua JMX MBeanServer

MXBean mới được tự động đăng ký với **platform MBeanServer** dưới tên chính xác:

~~~text
jdk.management:type=VirtualThreadScheduler
~~~

Tên này khác với `java.lang:type=Threading` của `ThreadMXBean`. Trong JMX, các getters được biểu diễn dưới dạng **attributes**, ví dụ `Parallelism`, `PoolSize`, `MountedVirtualThreadCount` và `QueuedVirtualThreadCount`.

### 7.1. Truy cập qua ObjectName tại chính JVM

Tạo **`VirtualSchedulerJmxProbe.java`**:

~~~java
import java.lang.management.ManagementFactory;
import javax.management.MBeanServer;
import javax.management.ObjectName;

public class VirtualSchedulerJmxProbe {

    public static void main(String[] args) throws Exception {
        MBeanServer server =
                ManagementFactory.getPlatformMBeanServer();

        ObjectName name = new ObjectName(
                "jdk.management:type=VirtualThreadScheduler"
        );

        if (!server.isRegistered(name)) {
            System.out.println("VirtualThreadScheduler MXBean unavailable");
            return;
        }

        Object parallelism = server.getAttribute(name, "Parallelism");
        Object poolSize = server.getAttribute(name, "PoolSize");
        Object mounted = server.getAttribute(
                name, "MountedVirtualThreadCount");
        Object queued = server.getAttribute(
                name, "QueuedVirtualThreadCount");

        System.out.println("Parallelism=" + parallelism);
        System.out.println("PoolSize=" + poolSize);
        System.out.println("Mounted=" + mounted);
        System.out.println("Queued=" + queued);
    }
}
~~~

Chạy:

~~~shell
javac VirtualSchedulerJmxProbe.java
java VirtualSchedulerJmxProbe
~~~

Đường đi này giúp bạn quan sát MBean bằng **tên chuẩn** mà không cần truy cập class `jdk.management.VirtualThreadSchedulerMXBean` trong source. Nhưng nó vẫn cần **runtime thực sự có bean đó**, không phải bất kỳ JVM Java SE nào cũng triển khai.

### 7.2. Proxy cho remote JMX connection

Nếu công cụ quản trị đã có một `MBeanServerConnection` được xác thực và bảo vệ, có thể lấy proxy typed:

~~~java
// Đoạn minh họa trong phương thức đã có MBeanServerConnection connection:
VirtualThreadSchedulerMXBean remote =
        ManagementFactory.getPlatformMXBean(
                connection,
                VirtualThreadSchedulerMXBean.class);

if (remote != null) {
    System.out.println(remote.getQueuedVirtualThreadCount());
}
~~~

Khi sử dụng đoạn code này cần import `java.lang.management.ManagementFactory`, `javax.management.MBeanServerConnection` và `jdk.management.VirtualThreadSchedulerMXBean`.

**Bảo mật:** JMX remote là giao diện quản trị nhạy cảm, đặc biệt vì bean có **setParallelism**. Không bật JMX không authentication trên network công khai. Ưu tiên công cụ management có bảo mật, TLS, quyền truy cập và phạm vi mạng hạn chế; tránh publish trực tiếp JMX port từ container ra Internet.

### 7.3. Module application

Nếu ứng dụng dùng `module-info.java`, khai báo rõ dependencies:

~~~java
module com.example.scheduler.monitor {
    requires java.management;
    requires jdk.management;
}
~~~

Nếu dùng classpath, thường không cần thay đổi mô hình module, nhưng runtime tối giản tạo bằng `jlink` có thể **không chứa `jdk.management`**. Trường hợp đó cần kiểm tra module có mặt và đưa vào runtime image phù hợp. Không cố dùng `--add-modules jdk.incubator.*`; bean này thuộc **module JDK chính thức `jdk.management`**.

## 8. setParallelism: có thể thay đổi scheduler lúc chạy

API:

~~~java
void setParallelism(int size)
~~~

Theo Javadoc, nó **điều chỉnh target parallelism** của scheduler. Giá trị tăng có thể cho phép scheduler dùng thêm carriers khi cần; giảm có thể giảm số carriers scheduler sử dụng. Tuy nhiên, thay đổi **không ép mọi mounted thread lập tức unmount** và không tự động điều chỉnh application backpressure.

### Ví dụ chỉ dành cho JVM thử nghiệm

~~~java
// Đã lấy được VirtualThreadSchedulerMXBean bean:
int original = bean.getParallelism();

try {
    bean.setParallelism(2); // Chỉ thử trong JVM riêng!
    System.out.println("New parallelism=" + bean.getParallelism());

    // Tạo tải kiểm thử và quan sát latency/queued/pool/CPU.
} finally {
    bean.setParallelism(original);
}
~~~

Đây là **mảnh code minh họa**, không phải chương trình độc lập. `setParallelism` có thể ném `IllegalArgumentException` hoặc `UnsupportedOperationException` theo Javadoc; nếu cần xử lý an toàn trong công cụ thực tế, phải bắt/ghi nhận lỗi của bước **set** lẫn **restore** và không tiếp tục giả định cấu hình cũ đã được khôi phục.

**Cảnh báo vận hành:** Đây là **thay đổi toàn scheduler của JVM**, không phải riêng một request, executor hay một nhóm virtual threads. Nó ảnh hưởng các workload dùng default virtual thread scheduler trong cùng JVM. Chỉ thay đổi khi có owner, quyền quản trị và kế hoạch rollback, sau khi quan sát đủ dữ liệu.

### Khi nào có thể cân nhắc điều chỉnh?

- Một thử nghiệm A/B chứng minh CPU-bound tasks xếp hàng trong khi còn **CPU quota/headroom thực sự** và latency bị ảnh hưởng.
- Ứng dụng có những giai đoạn tải có thể kiểm soát, cần đánh giá thay đổi target cùng metrics.
- Đang điều tra điều kiện runtime cụ thể với hướng dẫn JDK/vendor.

**Không nên dùng setParallelism như cách duy nhất để sửa:**

- Blocking database/network vì downstream chậm.
- Connection pool hoặc rate limiter quá thấp.
- Native/FFM pinning kéo dài.
- CPU host/container đã bão hòa.
- Queue tăng do upstream bắn quá nhiều request mà không có backpressure.

Nếu CPU đã đạt giới hạn, tăng target parallelism có thể chỉ làm tăng contention, context switching và memory overhead.

### Phân biệt với JVM properties lúc startup

| Cách cấu hình | Phạm vi | Khi áp dụng |
|---|---|---|
| `-Djdk.virtualThreadScheduler.parallelism=N` | Mức song song ban đầu của default scheduler | **Khi JVM/scheduler được tạo**, theo implementation JDK |
| `-Djdk.virtualThreadScheduler.maxPoolSize=N` | Giới hạn cấu hình số carriers mà scheduler có thể dùng, theo implementation JDK | Khi khởi tạo scheduler; **không phải MXBean setter** |
| `VirtualThreadSchedulerMXBean.setParallelism(N)` | Thay **target parallelism** của scheduler đang chạy | Runtime, toàn JVM |

Theo Javadoc `Thread` JDK 24, `maxPoolSize` mặc định là 256, trong khi `parallelism` mặc định là `availableProcessors()`. **Target parallelism không phải maximum pool size**. Đừng dùng `setParallelism` như thể nó đổi được `maxPoolSize`, và không giả định mọi JVM implementation phải dùng đúng các system properties này.

## 9. Lệnh jcmd mới trong JDK 24

Ngoài MXBean, **JDK 24** thêm hai diagnostic commands (JDK-8337199):

~~~shell
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
~~~

**Ý nghĩa:**

- **`Thread.vthread_scheduler`:** Thông tin scheduler của virtual threads, target parallelism, số thread và một số counters. Có thể gồm cả **delayed-task schedulers** hỗ trợ virtual threads thực hiện timed operations.
- **`Thread.vthread_pollers`:** Thông tin về các **I/O pollers** dùng cho những virtual threads bị block trong network I/O.

Lệnh tương ứng **không phải** MBean getter; nó cung cấp snapshot chẩn đoán theo định dạng command output của JDK. Không tạo parser production phụ thuộc cố định vào mọi dòng text của `jcmd` vì format có thể thay đổi.

### Thao tác đầy đủ

~~~shell
# Xem tiến trình Java (khi jcmd có thể nhìn thấy):
jcmd -l

# Kiểm tra command JVM đích có hỗ trợ không:
jcmd <PID> help Thread.vthread_scheduler
jcmd <PID> help Thread.vthread_pollers

# Chẩn đoán:
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
~~~

`<PID>` là **process ID thực tế**; thay bằng số khi chạy (không gõ nguyên dấu ngoặc nhọn vào shell).

**Yêu cầu attach:** Theo Oracle `jcmd` manual, công cụ cần chạy **trên cùng máy**, thường với **cùng effective user/group** của JVM đích. Trong container hoặc Kubernetes, PID namespace, quyền attach, image không có JDK tools hoặc JVM options có thể làm việc attach khó hơn. Không dùng `jcmd` như một nguồn số liệu định kỳ tần suất cao nếu MXBean/JMX đủ đáp ứng.

### So sánh MXBean và jcmd

| Công cụ | Thế mạnh | Hạn chế |
|---|---|---|
| `VirtualThreadSchedulerMXBean` | Programmatic metrics qua Java/JMX, dễ lấy time series | Số liệu estimate, không giải thích nguyên nhân từng stack |
| `Thread.vthread_scheduler` | Snapshot có các counters/chi tiết thêm từ JVM | Format text/fields phụ thuộc build |
| `Thread.vthread_pollers` | Quan sát hạ tầng I/O polling cho virtual threads | Không phải bộ đếm toàn bộ virtual threads đang chờ I/O |
| `Thread.dump_to_file` | Stacks và trạng thái threads phục vụ phân tích | Chi phí và kích thước file tăng theo workload |
| **JFR** | Sự kiện theo thời gian: pinning, submit failures, I/O/blocking | Cần thiết lập/diễn giải event thresholds và overhead |

## 10. Thread dumps và JFR để giải thích một hàng đợi tăng

MXBean cho biết **điều gì đang xảy ra ở mức tổng hợp**; nhưng nó không nói virtual thread **nào** gây ra chậm. Khi `queued` cao hoặc throughput giảm, cần đi sâu.

### 10.1. Thread dumps

Trên JDK 24+ có thể tạo thread dump:

~~~shell
jcmd <PID> Thread.dump_to_file -format=text threads.txt
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Chọn một format mỗi lần khi cần, tránh tạo trùng file với cùng tên. Oracle nói thread dumps này có thể ghi nhận virtual threads, gồm các threads đang chờ mạng và những threads được tạo qua `ExecutorService`, nhưng **không phải ảnh chụp hoàn hảo mọi virtual thread trong mọi tình huống**; khác với thread dump truyền thống về loại metadata có trong file.

**Cảnh báo bảo mật:** Thread dumps có thể chứa tên request, stack frames, đường dẫn tài nguyên và thông tin nội bộ. Lưu file theo quyền tối thiểu, thời hạn giữ hợp lý, tránh gửi tự động vào log công khai.

### 10.2. JFR events liên quan virtual threads

Một số event quan trọng theo tài liệu Oracle:

| Event | Ý nghĩa | Mặc định |
|---|---|---|
| `jdk.VirtualThreadStart` | Virtual thread bắt đầu | **Tắt** mặc định |
| `jdk.VirtualThreadEnd` | Virtual thread kết thúc | **Tắt** mặc định |
| `jdk.VirtualThreadPinned` | Virtual thread bị pin carrier lâu hơn threshold | **Bật**, thường threshold 20 ms |
| `jdk.VirtualThreadSubmitFailed` | Lỗi khi scheduler submit/start hoặc unpark virtual thread | **Bật** mặc định |
| `jdk.SocketRead` / `jdk.SocketWrite` | Dữ liệu và thời gian hoạt động socket | Tùy cấu hình recording, thường có threshold |

Ví dụ ghi JFR trong một lần thử nghiệm JVM:

~~~shell
java -XX:StartFlightRecording=filename=virtual-threads.jfr,dumponexit=true,settings=profile \
     -jar your-app.jar
~~~

`your-app.jar` là **artifact placeholder**, thay bằng ứng dụng thật. Trên PowerShell, đặt lệnh một dòng.

Đọc bản ghi sau khi JVM đã dump JFR:

~~~shell
jfr summary virtual-threads.jfr
jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed virtual-threads.jfr
~~~

Nếu muốn theo dõi **Start/End** chi tiết, cần kích hoạt chúng trong một **JFR configuration** phù hợp; không giả định recording mặc định sẽ chứa toàn bộ vòng đời virtual threads. Với ứng dụng rất nhiều virtual threads, bật Start/End cho mọi thread có thể tạo **khối lượng dữ liệu lớn**. Bảo đảm lựa chọn event/threshold và quyền xem dữ liệu theo chính sách vận hành.

### 10.3. Diễn giải pinning chính xác trên JDK 24+

Từ JEP 491, `synchronized` không còn là lý do **mặc định** khiến virtual thread bị pin carrier. Pinning vẫn có thể xuất hiện khi chạy native method hoặc foreign function; nếu có event `VirtualThreadPinned`, hãy kiểm tra stack thực tế. **Không** kết luận ngay mọi lần pin là do synchronized chỉ từ tên event.

Pinning có thể làm giảm khả năng tận dụng carrier nhưng **không tự khiến chương trình sai về kết quả**. Cần phân biệt vấn đề mở rộng/latency với lỗi correctness.

## 11. Bản đồ quan sát: từ metric đến nguyên nhân

Có nhiều tình huống khiến `queued` cao, nhưng phương án sửa khác nhau.

| Hiện tượng | Giả thuyết hợp lý | Cần đối chiếu |
|---|---|---|
| Queued tăng khi CPU gần 100% quota | CPU-bound work đang tranh carrier | CPU host/container, ứng dụng CPU profile, throughput |
| Queued tăng kéo dài, mounted cao, latency tăng | Scheduler không theo kịp runnable work | Load pattern, per-request durations, runnable tasks, jcmd scheduler |
| Pool size cao hơn parallelism | Scheduler có nhiều carriers đang tồn tại, có thể do blocking compensation | JFR pinning, native calls, thread stacks |
| Mounted thấp, queued thấp nhưng request latency cao | Threads đang đợi I/O/downstream hoặc bị giới hạn upstream | Socket events, DB connection pool, HTTP metrics |
| Queued = 0 nhưng service không xử lý request | Có thể nghẽn ở accept queue, lock, rate limiter hoặc bên ngoài scheduler | Server request queue, worker admission control |
| Mounted/queued = -1 | Chỉ số không khả dụng | Runtime/build hỗ trợ, metric exporter có sentinel handling |
| VirtualThreadSubmitFailed xuất hiện | Scheduler gặp vấn đề submit/unpark, có thể do tài nguyên | JFR stacks, resource exhaustion, JVM logs |
| `setParallelism` tăng nhưng throughput không tăng | Bottleneck không nằm ở target parallelism | CPU, I/O, lock contention, downstream SLO |

**Không có công thức chẩn đoán duy nhất.** Dùng **time series cùng thời điểm** và traces để xác định mối quan hệ giữa scheduler, độ trễ và công việc hữu ích.

### Ví dụ quy trình điều tra thực tế

~~~mermaid
flowchart TD
    A["Cảnh báo p95/p99 latency tăng"] --> B["Kiểm tra CPU, memory, I/O,<br/>queued/mounted/pool/parallelism"]
    B --> C{"Queued cao trong nhiều mẫu?"}
    C -->|"Không"| D["Ưu tiên kiểm tra downstream,<br/>DB pool, I/O, locks, admission"]
    C -->|"Có"| E{"CPU đã bão hòa?"}
    E -->|"Có"| F["CPU profiling, bớt CPU-bound work,<br/>backpressure, tăng quota hợp lý"]
    E -->|"Không"| G["jcmd scheduler + dump + JFR"]
    G --> H{"Pinning/native blocking?"}
    H -->|"Có"| I["Giảm/đổi native blocking,<br/>kiểm soát pinning"]
    H -->|"Chưa rõ"| J["Đo A/B target parallelism,<br/>xem latency/CPU/throughput"]
    F --> K["Chạy lại load test và theo dõi"]
    I --> K
    J --> K
    D --> K
~~~

## 12. Xuất metrics sang dashboard một cách đúng đắn

Một số metric names gợi ý (do **ứng dụng tự đặt**, không phải tên chính thức của JDK):

~~~text
jvm_virtual_scheduler_parallelism
jvm_virtual_scheduler_pool_size
jvm_virtual_scheduler_mounted_threads
jvm_virtual_scheduler_queued_threads
~~~

**Định nghĩa:**

| Metric | Đơn vị | Loại | Lưu ý |
|---|---|---|---|
| `jvm_virtual_scheduler_parallelism` | Thread mục tiêu | Gauge | Target, không phải số threads thực |
| `jvm_virtual_scheduler_pool_size` | Platform threads | Gauge | Số carriers đang tồn tại, không phải số bận |
| `jvm_virtual_scheduler_mounted_threads` | Virtual threads | Gauge/estimate | Không cộng với tổng virtual threads |
| `jvm_virtual_scheduler_queued_threads` | Virtual threads | Gauge/estimate | Có thể overestimate; không gồm toàn bộ parked |
| `app_request_duration_seconds` | Giây | Histogram | Metric do **ứng dụng** tạo, để liên hệ scheduler với latency |
| `app_in_flight_requests` | Requests | Gauge | Không đồng nghĩa queued |
| `process_cpu_usage` | CPU | Gauge/rate | Giúp loại giả thuyết không có CPU headroom |

Khi metric là `-1`, **bỏ sample hoặc đánh dấu unavailable**, không mang giá trị âm vào đồ thị. Có thể lấy mẫu mỗi **1–5 giây** tùy mức độ quan sát, sau đó tính rolling average/max/percentile thích hợp. Không nên gọi metric exporter ở tần suất rất cao chỉ vì Java có một getter tiện lợi.

### Cảnh báo nên dựa trên nhiều tín hiệu

**Không đặt rule như `queued > 10 ⇒ lỗi` cho mọi service.** Hàng đợi tăng trong burst ngắn là bình thường; ngưỡng phù hợp phụ thuộc workload và SLO.

Gợi ý rule **chỉ mang tính khung**, cần hiệu chỉnh theo dữ liệu:

~~~text
Cảnh báo điều tra khi:
- queued tăng duy trì qua nhiều mẫu trong cửa sổ có ý nghĩa;
- đồng thời p95/p99 latency hoặc timeout/error rate tăng;
- hoặc JFR có VirtualThreadSubmitFailed, tài nguyên gần giới hạn;
- hoặc throughput giảm trong khi admission rate giữ nguyên.
~~~

**Không coi ratio queued/parallelism như một throughput guarantee.** Queued là estimate và scheduler có thể thay đổi theo load; parallelism là target, không là capacity được bảo đảm.

### Cardinality và bảo mật

Không gắn label `virtualThreadId`, raw stack trace, request ID duy nhất hoặc user ID lên mỗi scheduler metric. Dùng nhãn ổn định như `service`, `instance`, `jdk_version`, `environment` và `scheduler` theo thực tế cần thiết. Điều này giảm bùng nổ cardinality và rủi ro rò rỉ thông tin.

## 13. A/B test trước khi tuning parallelism

Một thay đổi `setParallelism` hoặc startup property phải được đánh giá như thử nghiệm runtime:

| Thành phần | Baseline | Biến thể |
|---|---|---|
| JDK build/vendor | Cùng bản chính xác | Cùng bản |
| Service/image | Cùng commit/config | Cùng commit/config |
| CPU quota/limits | Giống nhau | Giống nhau |
| Parallelism | Default hoặc giá trị đã biết | Giá trị mới có lý do |
| Workload | Cùng request mix, concurrency, duration | Giống nhau |
| Metrics | Queued, mounted, pool, CPU, latency, throughput | Cùng instrumentation |
| JFR/jcmd | Lấy bản chẩn đoán khi cần | Lấy bản tương đương |
| Kết luận | Số liệu thực, có phân bố | Đánh giá SLO và chi phí |

### Quy trình gợi ý

1. Đặt mục tiêu rõ: giảm latency p99 khi CPU-bound tasks xếp hàng, hoặc tăng throughput mà không vượt CPU quota.
2. Đo baseline nhiều lượt đủ dài; ghi median/p95/p99, error rate, CPU, pool, queued.
3. Chỉ đổi **target parallelism**, giữ cùng JDK, heap, GC, image và workload.
4. Quan sát cả **thời gian sau warm-up** và tình huống tải đột biến. Không chỉ lấy con số cao nhất của throughput.
5. Nếu không cải thiện hoặc có regression, **khôi phục cấu hình cũ**.
6. Chỉ rollout sau khi staging/canary với điều kiện thực tế đạt tiêu chí.

**Không đánh giá A/B bằng cách chạy JDK 24 default rồi JDK 27 với parallelism khác:** Các JDK còn thay đổi GC, JIT, scheduler, virtual thread synchronization và hạ tầng khác. Cần phép thử tách riêng ảnh hưởng phiên bản runtime.

### Đặc biệt trong container

`Runtime.availableProcessors()` có thể chịu ảnh hưởng CPU quota/cpuset; khi container resources thay đổi, target mặc định có thể thay đổi. Hãy ghi `java --version`, `availableProcessors()`, CPU quota, `getParallelism()` và `getPoolSize()` của **đúng JVM production**, không dự đoán từ CPU vật lý của host.

## 14. Những giới hạn quan trọng khi dùng MXBean

### 14.1. MXBean là JDK-specific

Các class nằm trong `jdk.management`, không phải `java.management` thuần Java SE. Một runtime custom/jlink hoặc implementation khác có thể không có MXBean; công cụ quản trị cần **fallback** (ví dụ JFR/jcmd/metrics của server) và không crash toàn ứng dụng chỉ vì bean không tồn tại.

### 14.2. Không phải tổng số virtual threads

`getMountedVirtualThreadCount()` **không** đếm toàn bộ virtual threads được tạo hay đang sống. `getQueuedVirtualThreadCount()` **không** đếm những virtual threads đang parked do I/O/timer. `getPoolSize()` đếm platform carriers được scheduler tạo. Nếu cần quan sát lifecycle cụ thể, cân nhắc instrumentation ở application layer hoặc JFR Start/End với sampling/giới hạn hợp lý.

### 14.3. Không phải profiler

MXBean cung cấp số **tổng hợp**. Nó không cho biết stack gây pinning, CPU hotspots, connection pool saturation hay thread nào đang đọc socket. Đó là lý do cần **JFR**, `jcmd` và metrics nghiệp vụ.

### 14.4. JMX management có tác động ghi

`setParallelism` là thao tác có thể ảnh hưởng năng lực xử lý của **toàn JVM**. Nếu exporter hoặc người vận hành chỉ cần đọc, nên cấu hình quyền **read-only** khi hạ tầng cho phép, không cấp toàn bộ quyền JMX write cho dashboard.

### 14.5. Scheduler target không phải admission control

Tăng/giảm parallelism không giới hạn chính xác số requests được chấp nhận, số DB connections, số virtual threads tạo ra hoặc số tasks tồn tại. Dùng **semaphore/rate limiter/queue bounded** ở tầng ứng dụng để kiểm soát tài nguyên và backpressure, không dùng `setParallelism` làm quota tổng requests.

## 15. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `cannot find symbol: VirtualThreadSchedulerMXBean` | Compiler trước JDK 24, module `jdk.management` không có/không được resolve | Dùng JDK 24+ đủ module; named module thêm `requires jdk.management` |
| `NoClassDefFoundError` lúc chạy | Runtime cũ hoặc image `jlink` thiếu module | Đồng bộ build/runtime, bổ sung module hoặc fallback |
| `ManagementFactory.getPlatformMXBean(...)` trả `null` | JVM không triển khai MXBean này | Kiểm tra vendor/build, không giả định mọi JVM hỗ trợ |
| `getPoolSize() == 0` dù parallelism > 0 | Pool chưa cần tạo carrier hoặc vừa không có work | Tạo workload và đo lại, không coi là lỗi |
| Queued tăng đột biến trong vài mẫu | Burst runnable tasks, CPU contention | Kết hợp latency, CPU, load thay vì alert cứng |
| Queued gần 0 nhưng request vẫn chậm | I/O/downstream/locks hoặc admission queue ngoài scheduler | Xem JFR socket, DB pool, server metrics |
| Pool size lớn hơn parallelism | Pool có thể tạo thêm carriers khi cần | Theo dõi blocked/native/pinning, không coi là lỗi |
| Mounted/queued = `-1` | Số liệu không biết được | Không tính toán trên sentinel, dùng phương án quan sát khác |
| `setParallelism(0)` bị từ chối | Giá trị ngoài dải hợp lệ | Đặt mức 1..32767 theo Javadoc và giới hạn vận hành |
| `setParallelism` ném `UnsupportedOperationException` | Runtime không hỗ trợ thay đổi target | Không cố bypass; dùng cấu hình được runtime hỗ trợ |
| `setParallelism` làm latency xấu đi | Bão hòa CPU/contended work hoặc bottleneck khác | Khôi phục, đo CPU và SLO, giảm tranh chấp |
| `jcmd <PID>` không attach được | Quyền, container namespace, image thiếu công cụ | Kiểm tra PID, effective user, runtime image và chính sách attach |
| JFR thiếu `VirtualThreadStart/End` | Event tắt mặc định | Cấu hình rõ ràng nếu thực sự cần, kiểm soát overhead |
| JFR có `VirtualThreadPinned` | Native/foreign-function pinning hoặc tình huống liên quan | Xem stack thực tế; không mặc định đổ lỗi `synchronized` trên JDK 24+ |
| JMX remote không truy cập được | Chưa bật JMX connector, network auth/TLS/ACL | Sửa bảo mật và network policy; không mở port không xác thực |
| JDK 21 không có MXBean | Giao diện chỉ được bổ sung ở JDK 24 | Dùng JDK 24+ hoặc giải pháp quan sát của JDK 21 phù hợp |

## 16. Bài tập thực hành

1. **Đọc API:** Lấy `VirtualThreadSchedulerMXBean` bằng `ManagementFactory.getPlatformMXBean`. In ObjectName và bốn chỉ số.
2. **Kết quả ước tính:** Giải thích vì sao `mounted=20` không chứng minh JVM chỉ có 20 virtual threads.
3. **Sentinel:** Thiết kế cách exporter xử lý `queued=-1`, không làm sai biểu đồ latency/throughput.
4. **Pool size:** Vì sao `poolSize=10`, `parallelism=8` là trạng thái có thể hợp lệ?
5. **Workload CPU:** Chạy `VirtualSchedulerWorkload` với `-Djdk.virtualThreadScheduler.parallelism=2` trong JVM thử nghiệm, thu nhiều mẫu queued/mounted.
6. **Workload sleep:** So sánh pha `sleep` và `cpu`. Vì sao 24 virtual threads đang ngủ không bắt buộc tạo queued=24?
7. **JMX ObjectName:** Dùng `MBeanServer.getAttribute` truy cập `Parallelism` và `QueuedVirtualThreadCount` tại `jdk.management:type=VirtualThreadScheduler`.
8. **Tuning:** Trong test JVM riêng, thử `setParallelism(2)` và khôi phục giá trị cũ. Ghi nhận vì sao không được tùy tiện làm trong production.
9. **jcmd:** Chạy `jcmd <PID> Thread.vthread_scheduler` và `Thread.vthread_pollers`; mô tả thông tin mỗi lệnh cung cấp.
10. **Thread dump:** Tạo dump dạng JSON; so sánh với MXBean metrics và nêu hai loại dữ liệu mà một trong hai công cụ không cung cấp.
11. **JFR:** Ghi `VirtualThreadPinned`/`VirtualThreadSubmitFailed`. Giải thích khác nhau giữa scheduler queue và pinning.
12. **ThreadMXBean:** Vì sao `ManagementFactory.getThreadMXBean().getThreadCount()` không phải số virtual threads trong chương trình?
13. **JDK 21 vs 24:** Một library giám sát được biên dịch cho JDK 24 dùng `jdk.management.VirtualThreadSchedulerMXBean`. Lý do nào khiến nó không compile/run trên JDK 21?
14. **Incident:** Queued tăng trong khi latency p99 cao; đề xuất cây kiểm tra CPU, downstream, pinning và backpressure trước khi tăng parallelism.
15. **An toàn:** Nếu một hệ thống metrics có quyền `setParallelism` qua remote JMX mà không xác thực, rủi ro là gì và nên giới hạn quyền ra sao?
16. **Nâng cấp JDK:** Nêu tính năng của JDK 24: MXBean mới và hai `jcmd` commands; vì sao nên kiểm tra lại số liệu khi nâng JDK 24 lên 27, thay vì giả định các counters không đổi nội bộ?

**Tiêu chí hoàn thành:** Bạn đọc được MXBean mới trên JDK 24+, hiểu **parallelism là target**, **pool size là carriers**, **mounted/queued là ước tính và có thể `-1`**, phối hợp `jcmd`/JFR khi cần tìm nguyên nhân và biết rằng thay đổi `setParallelism` ảnh hưởng scheduler ở **cấp JVM**, không phải một request riêng.

## 17. Tài liệu tham khảo chính thức

1. Oracle, [JDK 24 Release Notes: New MXBean to Monitor and Manage Virtual Thread Scheduler (JDK-8338890)](https://www.oracle.com/java/technologies/javase/24all-relnotes.html) — xác nhận API mới trong JDK 24 và `jcmd` commands mới.
2. Oracle, [`VirtualThreadSchedulerMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html) — tất cả getters/setter, sentinel, ObjectName, cách lấy qua `ManagementFactory`.
3. Oracle, [`VirtualThreadSchedulerMXBean` — Java SE 27](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html) — API tiếp tục hỗ trợ và giới hạn chính thức tới JDK 27.
4. Oracle, [`jdk.management` package — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/package-summary.html) — vị trí API đặc thù JDK.
5. Oracle, [`ManagementFactory` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ManagementFactory.html) — `getPlatformMXBean`, `MBeanServerConnection` và truy cập MXBean.
6. Oracle, [`ThreadMXBean` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ThreadMXBean.html) — `getThreadCount` không bao gồm virtual threads.
7. Oracle, [`Thread` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html) — hệ thống properties của scheduler và virtual threads.
8. Oracle, [Virtual Threads — Java 24](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html) — scheduler/mounting, pinning còn lại, JFR events và thread dump.
9. Oracle, [`jcmd` Command — Java 24](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html) — attach, PID, `Thread.vthread_scheduler` và `Thread.vthread_pollers`.
10. Oracle, [`jcmd` Command — Java 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html) — hai lệnh vẫn được hỗ trợ.
11. OpenJDK, [JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) — thay đổi quan trọng từ JDK 24 khi diễn giải pinning.
12. Oracle, [Virtual Threads — Java 27](https://docs.oracle.com/en/java/javase/27/core/virtual-threads.html) — kiến thức scheduler/JFR còn áp dụng trên JDK hiện hành.
13. Oracle, [Java Management Extensions (JMX) Technology](https://docs.oracle.com/en/java/javase/24/management/using-platform-mbean-server-and-platform-mxbeans.html) — cách dùng MBeanServer, MXBean proxies và triển khai quản trị.
14. Oracle, [`ProcessHandle` — Java SE 24](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/ProcessHandle.html) — lấy PID và phân biệt JVM process với platform/virtual threads.

> **Ghi nhớ:** `jdk.management.VirtualThreadSchedulerMXBean` được bổ sung **trong JDK 24** và vẫn có tới **JDK 27**. Sử dụng `ManagementFactory.getPlatformMXBean` hoặc JMX ObjectName `jdk.management:type=VirtualThreadScheduler` để xem **target parallelism**, **số carrier platform threads**, **mounted** và **queued virtual threads**. Các bộ đếm mounted/queued là **ước tính**, không phải tổng số virtual threads. Khi có sự cố, kết hợp **`jcmd Thread.vthread_scheduler`, `Thread.vthread_pollers`, JFR, CPU và latency metrics** trước khi điều chỉnh `setParallelism`.
