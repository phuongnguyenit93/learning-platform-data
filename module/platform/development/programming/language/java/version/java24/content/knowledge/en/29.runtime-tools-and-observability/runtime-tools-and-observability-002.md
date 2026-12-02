# Đọc số carrier thread, virtual thread đang mount và hàng đợi scheduler

## 1. Mục tiêu: quan sát virtual-thread scheduler của Java 24

**Virtual threads** (tính năng chính thức từ **Java 21, JEP 444**) cho phép ứng dụng tạo rất nhiều tác vụ I/O đồng thời mà không phải dành một OS thread riêng cho mỗi tác vụ. Nhưng khi sử dụng virtual threads, nhìn số **Java platform threads** trong `ThreadMXBean` hoặc nhìn số kết nối đang chờ chưa đủ để biết scheduler có đang bị quá tải hay không.

**Java 24** bổ sung hai công cụ quan sát đáng chú ý:

- **`jdk.management.VirtualThreadSchedulerMXBean`** (**JDK-8338890**): MXBean để đọc **target parallelism**, số **platform threads trong pool**, số **virtual threads đang mounted** và số **virtual threads chờ scheduler**; có thể thay đổi target parallelism khi cần và được hỗ trợ.
- **`jcmd <pid> Thread.vthread_scheduler`** (**JDK-8337199**): lệnh chẩn đoán trực tiếp từ bên ngoài tiến trình, in scheduler và các bộ lập lịch tác vụ hẹn giờ liên quan; đi kèm `Thread.vthread_pollers` để quan sát I/O pollers.

Đây là bài thuộc chương **Công cụ và quan sát runtime** của module `JAVA_VERSION_JAVA24`. Ta sẽ học cách **đọc đúng số carrier thread, virtual threads đang mount và hàng đợi scheduler**, chứ không chỉ ghi nhớ tên lệnh. Nội dung còn áp dụng trên các JDK mới hơn như Java 25–27, nhưng các số liệu và cấu trúc log vẫn phụ thuộc implementation và runtime thực.

> **Trạng thái phiên bản đến tháng 11/2026:** Virtual threads đã final từ Java 21; **MXBean và hai lệnh `jcmd` nói trên được thêm trong Java 24** và vẫn có trên Java 25–27. Java 24 là non-LTS đã qua chu kỳ cập nhật thông thường; với ứng dụng mới, nên chọn JDK còn được hỗ trợ, ví dụ Java 25 LTS. Không cần `--enable-preview` hoặc module incubator cho virtual threads.

## 2. Hiểu chính xác carrier, mount, unmount và hàng đợi

Virtual thread là đối tượng `java.lang.Thread` do JVM lập lịch. Khi nó cần **chạy mã Java**, scheduler có thể **mount** virtual thread lên một **platform thread**; platform thread đang mang virtual thread ấy gọi là **carrier thread**. OS lập lịch carrier, còn JVM lập lịch virtual thread.

Khi virtual thread thực hiện một thao tác blocking **có khả năng unmount** (ví dụ chờ I/O mạng hoặc `CountDownLatch.await()`), JVM có thể **tháo virtual thread khỏi carrier**. Carrier đó được dùng để chạy virtual thread khác.

```text
                         Virtual threads
             ┌───────────────────────────────┐
             │ VT-1    VT-2     VT-3    VT-4│
             └───┬───────┬────────┬─────────┘
                 │       │        └── queued (chưa được chạy)
                 │       ▼
                 │   await / I/O  ── unmounted (đang chờ)
                 ▼
           JVM virtual-thread scheduler
                 │                 │
                 ▼                 ▼
            carrier-1         carrier-2       ← platform threads
                 │                 │
                 └──── OS scheduler ┘

          VT đang chờ I/O ≠ VT đang chờ scheduler.
```

**Ba trạng thái cần phân biệt:**

1. **Mounted:** virtual thread đang được scheduler gắn lên một carrier để thực thi. Có thể chuyển sang trạng thái unmounted khi gặp điểm blocking được hỗ trợ.
2. **Queued:** virtual thread đang chờ scheduler **bắt đầu hoặc tiếp tục thực thi**. Đây là hàng đợi runnable/schedulable tasks của scheduler, không phải tất cả tác vụ đang đợi I/O.
3. **Unmounted và đang chờ:** virtual thread vẫn **sống** nhưng chưa cần chiếm carrier (ví dụ chờ latch hoặc network response). Nó có thể **không nằm trong `getQueuedVirtualThreadCount()`** khi chưa được đánh thức.

**Không suy ra `mounted + queued = số virtual threads sống`.** Một ứng dụng có thể duy trì hàng nghìn virtual threads đang chờ request/response, nhưng chỉ vài virtual threads mounted và rất ít queued.

### Khi một virtual thread bị pin vào carrier

Virtual thread **không thể unmount** ở một số điểm blocking khi còn native/foreign-function frames hoặc một số tình huống VM đặc thù. Điều này gọi là **pinning**. Khi bị pin, virtual thread có thể làm một carrier không phục vụ virtual threads khác trong thời gian đó.

**Khác biệt phiên bản quan trọng:** Trước Java 24, blocking trong một khối `synchronized` từng là nguồn pinning phổ biến. **JDK 24 (JEP 491)** loại bỏ pinning **do monitor synchronization** trong HotSpot. Vì vậy **không khuyên chuyển mọi `synchronized` sang `ReentrantLock` chỉ để tránh pinning** trên Java 24+. Pinning liên quan JNI/native/FFM và một số đường chạy đặc biệt vẫn đáng đo bằng thread dump, JFR và scheduler metrics.

## 3. Bốn số liệu của `VirtualThreadSchedulerMXBean`

`VirtualThreadSchedulerMXBean` nằm trong package **`jdk.management`**, thuộc module JDK-specific **`jdk.management`**, **không phải** `java.lang.management.ThreadMXBean` truyền thống. MXBean được đăng ký với ObjectName:

```text
jdk.management:type=VirtualThreadScheduler
```

| Method | Đơn vị | Nghĩa chính xác trên HotSpot JDK 24 |
| --- | --- | --- |
| `getParallelism()` | Số platform threads mục tiêu | **Target parallelism** của scheduler, mặc định theo `Runtime.availableProcessors()`. Không nhất thiết bằng số worker hiện có. |
| `getPoolSize()` | Số platform threads | Các platform threads scheduler **đã tạo mà chưa kết thúc**, gồm carrier đang mang virtual threads **và** worker chưa mang virtual thread. Có thể lớn hơn target parallelism; `-1` nếu không xác định. |
| `getMountedVirtualThreadCount()` | Số virtual threads, **ước lượng** | Số virtual threads **đang mounted** trong scheduler; lý tưởng bằng số platform threads đang làm carrier tại thời điểm đó. Có thể **ước lượng cao hơn thực tế** hoặc trả `-1`. |
| `getQueuedVirtualThreadCount()` | Số virtual threads, **ước lượng** | Số virtual threads chờ scheduler **khởi chạy hoặc chạy tiếp**. Có thể **ước lượng cao hơn thực tế**, có thể trả `-1`; **không gồm mọi virtual thread đang blocked/unmounted**. |

**Công thức cần tránh:** `poolSize = parallelism`, `mounted = poolSize` hay `queued = tất cả pending requests` **không phải bất biến**. Worker có thể đang idle, một số carrier có thể được bổ sung do điều kiện runtime, và mọi chỉ số là **ảnh chụp ở thời điểm đọc**, không phải báo cáo chính xác toàn bộ vòng đời tác vụ.

### Ví dụ cách đọc một ảnh chụp

Giả sử một ứng dụng báo:

```text
parallelism=8 poolSize=9 mounted=4 queued=120
```

**Đây là số minh họa, không phải đo thực tế.** Cách diễn giải hợp lý:

- **`parallelism=8`**: scheduler nhắm tới 8 worker song song, **không** phải ứng dụng chỉ được tạo tối đa 8 virtual threads.
- **`poolSize=9`**: có 9 platform threads thuộc pool, bao gồm threads có thể đang idle; pool có thể vượt target.
- **`mounted≈4`**: ước lượng 4 virtual threads đang được carrier gánh trong thời điểm lấy mẫu.
- **`queued≈120`**: khoảng 120 virtual threads đang chờ cơ hội chạy; nếu tình trạng kéo dài, cần phân tích CPU, pinning, blocking hoặc load.

Nếu `mounted=0` và `queued=0` nhưng HTTP server vẫn có **2.000 requests đang đợi DB**, điều này có thể **hoàn toàn bình thường**: các virtual threads đang parked/unmounted, chờ kết quả I/O, **không yêu cầu carrier** trong lúc chờ.

## 4. Đọc nhanh bằng `jcmd`: không cần sửa source ứng dụng

Hai lệnh `jcmd` mới của JDK 24 có ích khi bạn phải điều tra một JVM đang chạy mà chưa có monitoring code/JMX dashboard.

### 4.1. Xác định tiến trình và runtime

```bash
java -version
jcmd -l
jcmd <PID> VM.version
jcmd <PID> help Thread.vthread_scheduler
```

Thay `<PID>` bằng ID tiến trình Java thực. Các lệnh `jcmd` yêu cầu **quyền phù hợp để attach**, thường là cùng user và trên cùng host/process namespace; trong container có thể phải dùng `jcmd` **bên trong container** hoặc xác định PID theo namespace thực. Không chạy `jcmd 0` trên production nhiều JVM chỉ để lấy dữ liệu một ứng dụng, vì có thể gửi lệnh cho tất cả JVM được tìm thấy.

### 4.2. In thông tin scheduler

```bash
jcmd <PID> Thread.vthread_scheduler
```

Lệnh này được bổ sung trong **JDK 24** và có **impact: Low** theo Oracle `jcmd` manual. Nó in thông tin về scheduler virtual threads và các **delayed task schedulers** hỗ trợ hoạt động có thời hạn chờ. Hãy tìm các trường/cụm tương ứng với:

- **Parallelism/target parallelism**.
- **Size/pool size** của worker platform threads.
- **Mounted/active virtual threads** (khi được implementation báo cáo).
- **Queued virtual threads**.
- Thông tin **delayed/scheduled tasks** nếu có.

**Không hard-code parser dựa vào một dòng output**: nhãn, bố cục và chi tiết hiển thị có thể thay đổi theo bản JDK/vendor. Không cộng hàng đợi delayed timer vào hàng đợi virtual thread runnable mà không hiểu loại dữ liệu.

### 4.3. In I/O pollers

```bash
jcmd <PID> Thread.vthread_pollers
```

Lệnh này in thông tin về **I/O pollers** hỗ trợ virtual threads bị chặn ở network I/O. Nó **không** trực tiếp trả số toàn bộ socket/chủ thể request bị blocked; dùng làm dấu hiệu bổ sung khi điều tra lưu lượng I/O hoặc virtual threads đang chờ.

### 4.4. Thread dump và vì sao `Thread.print` không đủ

```bash
# Các platform threads và virtual threads đang mounted (ảnh chụp):
jcmd <PID> Thread.print

# Thread dump giàu thông tin về virtual threads, ghi file:
jcmd <PID> Thread.dump_to_file -format=text vt-threads.txt
jcmd <PID> Thread.dump_to_file -format=json vt-threads.json
```

`Thread.print` là kiểu HotSpot dump truyền thống, hữu ích để thấy **carrier và mounted virtual threads**, nhưng **không liệt kê tất cả virtual threads đang unmounted**. `Thread.dump_to_file` phù hợp hơn để xem virtual threads, tuy nhiên **không bảo đảm liệt kê mọi VT đang sống**: hướng dẫn Oracle JDK 24 nêu các virtual threads đang chờ **network I/O** và các virtual threads được tạo qua **`ExecutorService`**. Một VT tạo trực tiếp bằng `Thread.ofVirtual().start(...)` rồi chờ latch như trong demo có thể **không xuất hiện** trong dump. JSON thích hợp cho công cụ phân tích tự động; muốn đếm chính xác số task của ứng dụng vẫn cần application-level instrumentation.

**Thread dumps có thể chứa dữ liệu nhạy cảm trong stack traces**, tên tác vụ hoặc thông tin nội bộ. Lưu vào đường dẫn an toàn, kiểm soát quyền đọc và chính sách lưu giữ; không upload thread dump production lên dịch vụ công cộng.

## 5. Đọc bằng Java: `VirtualThreadSchedulerMXBean`

Tạo MXBean qua **`ManagementFactory.getPlatformMXBean`**:

```java
import java.lang.management.ManagementFactory;
import jdk.management.VirtualThreadSchedulerMXBean;

VirtualThreadSchedulerMXBean scheduler =
        ManagementFactory.getPlatformMXBean(
                VirtualThreadSchedulerMXBean.class);

if (scheduler == null) {
    throw new IllegalStateException(
            "Runtime không cung cấp VirtualThreadSchedulerMXBean");
}

System.out.println("parallelism=" + scheduler.getParallelism());
System.out.println("poolSize=" + scheduler.getPoolSize());
System.out.println("mounted=" + scheduler.getMountedVirtualThreadCount());
System.out.println("queued=" + scheduler.getQueuedVirtualThreadCount());
```

Đây là **fragment nằm trong method**. Khi biên dịch bằng JDK 24, nên ghi rõ module JDK-specific được dùng:

```bash
javac --add-modules jdk.management MyApp.java
java --add-modules jdk.management MyApp
```

`MyApp.java` chỉ là tên thay thế cho file nguồn của ứng dụng. Ví dụ hoàn chỉnh ở mục sau mang tên **`VirtualSchedulerProbe.java`**.

### Từ JMX đến monitoring dashboard

MXBean được đăng ký tại **`jdk.management:type=VirtualThreadScheduler`**, nên các công cụ JMX có quyền truy cập có thể đọc thuộc tính **Parallelism**, **PoolSize**, **MountedVirtualThreadCount** và **QueuedVirtualThreadCount**. Đây là cách tích hợp với **JMX exporters**, dashboard và alerting.

**Phạm vi áp dụng:** `jdk.management.VirtualThreadSchedulerMXBean` là **JDK-specific extension** có từ **Java 24**, không phải một JMX API chuẩn buộc mọi JVM thứ ba phải triển khai. Java 25–27 trong các bản JDK phù hợp vẫn có API đó. Khi dùng custom `jlink` image, đừng loại module `jdk.management` nếu ứng dụng cần truy cập interface này.

**Bảo mật:** Không tự bật **remote JMX không xác thực** trên môi trường thật. Chỉ expose metrics qua endpoint có kiểm soát, TLS, xác thực và network policy; tránh công khai khả năng quản lý `setParallelism` cho bên không được phép.

## 6. Demo Java hoàn chỉnh: hàng đợi có tải CPU rồi chuyển sang parked

Demo tạo ra **hai giai đoạn khác nhau**, cùng số virtual threads nhưng trạng thái scheduling rất khác:

1. **CPU-saturated:** Hai virtual threads liên tục chạy CPU trên **hai carrier**; 80 virtual threads khác được tạo nhưng phải **chờ vào scheduler queue**.
2. **Parked:** Khi giải phóng hai CPU workers, 80 virtual threads được chạy rồi **`CountDownLatch.await()`**. Chúng vẫn **sống** nhưng có thể **unmount**; số queued giảm đáng kể ngay cả khi còn 80 tasks chưa hoàn tất.

> Đây là **thí nghiệm chẩn đoán trên máy thử nghiệm**, không phải mô hình lập lịch hoặc benchmarking để triển khai production. Demo chủ động dùng `-Djdk.virtualThreadScheduler.parallelism=2` nhằm tạo ra hàng đợi dễ quan sát; không áp cố định `parallelism=2` cho ứng dụng thật mà không đo throughput/latency.

Tạo file **`VirtualSchedulerProbe.java`**:

```java
import java.lang.management.ManagementFactory;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;
import jdk.management.VirtualThreadSchedulerMXBean;

public class VirtualSchedulerProbe {
    private static final int WAITING_TASKS = 80;

    private static void sample(String phase,
            VirtualThreadSchedulerMXBean scheduler) {
        System.out.printf(
                "%-14s | parallelism=%d poolSize=%d mounted=%d queued=%d%n",
                phase,
                scheduler.getParallelism(),
                scheduler.getPoolSize(),
                scheduler.getMountedVirtualThreadCount(),
                scheduler.getQueuedVirtualThreadCount());
    }

    public static void main(String[] args) throws InterruptedException {
        VirtualThreadSchedulerMXBean scheduler =
                ManagementFactory.getPlatformMXBean(
                        VirtualThreadSchedulerMXBean.class);
        if (scheduler == null) {
            throw new IllegalStateException(
                    "VirtualThreadSchedulerMXBean unavailable");
        }

        System.out.println("JDK=" + Runtime.version());
        System.out.println("PID=" + ProcessHandle.current().pid());
        sample("startup", scheduler);

        int burners = Math.min(2, scheduler.getParallelism());
        AtomicBoolean stopCpu = new AtomicBoolean(false);
        CountDownLatch burnersStarted = new CountDownLatch(burners);
        CountDownLatch waitersStarted =
                new CountDownLatch(WAITING_TASKS);
        CountDownLatch releaseWaiters = new CountDownLatch(1);
        List<Thread> cpuThreads = new ArrayList<>();
        List<Thread> waitingThreads = new ArrayList<>();

        try {
            // Hai VT chiếm CPU trong khi cờ stopCpu là false.
            for (int i = 0; i < burners; i++) {
                Thread t = Thread.ofVirtual().name("cpu-" + i)
                        .start(() -> {
                            burnersStarted.countDown();
                            while (!stopCpu.get()) {
                                Thread.onSpinWait();
                            }
                        });
                cpuThreads.add(t);
            }
            if (!burnersStarted.await(5, TimeUnit.SECONDS)) {
                System.err.println(
                        "CPU workers chưa đều được chạy; kiểm tra scheduler");
            }

            // Những VT này ban đầu chờ scheduler do carrier đang bận.
            for (int i = 0; i < WAITING_TASKS; i++) {
                Thread t = Thread.ofVirtual().name("wait-" + i)
                        .start(() -> {
                            waitersStarted.countDown();
                            try {
                                releaseWaiters.await(); // unmount khi parked
                            } catch (InterruptedException e) {
                                Thread.currentThread().interrupt();
                            }
                        });
                waitingThreads.add(t);
            }

            System.out.println("PHASE 1: CPU đang chiếm carrier");
            for (int i = 0; i < 5; i++) {
                Thread.sleep(1_000);
                sample("CPU busy", scheduler);
            }

            // Khi CPU workers kết thúc, các VT queued được chạy.
            stopCpu.set(true);
            for (Thread t : cpuThreads) {
                t.join();
            }
            if (!waitersStarted.await(5, TimeUnit.SECONDS)) {
                System.err.println("Không phải mọi waiter đã được chạy");
            }
            Thread.sleep(200); // để các waiter có thời gian park

            System.out.println("PHASE 2: VT còn sống nhưng parked");
            for (int i = 0; i < 5; i++) {
                Thread.sleep(1_000);
                sample("parked", scheduler);
            }
        } finally {
            stopCpu.set(true);
            releaseWaiters.countDown();
            for (Thread t : cpuThreads) {
                t.join();
            }
            for (Thread t : waitingThreads) {
                t.join();
            }
        }

        sample("completed", scheduler);
    }
}
```

### Biên dịch và chạy trên JDK 24

```bash
java -version
javac -version
javac --add-modules jdk.management VirtualSchedulerProbe.java
java --add-modules jdk.management \
     -Djdk.virtualThreadScheduler.parallelism=2 \
     VirtualSchedulerProbe
```

**PowerShell** có thể dùng một dòng cho lệnh chạy:

```powershell
java --add-modules jdk.management -Djdk.virtualThreadScheduler.parallelism=2 VirtualSchedulerProbe
```

**Không cần `--enable-preview`.** Lệnh dùng compiler của đúng JDK 24 để minh họa API mới, không trộn compiler JDK 23 (chưa có MXBean) với runtime 24. Trên JDK 25/26/27 có API tương ứng, có thể dùng lệnh tương tự để so sánh, nhưng không giả định các con số giống hệt nhau.

### Đọc đầu ra theo ý nghĩa, không dự đoán số cụ thể

```text
JDK=24...
PID=...
startup        | parallelism=2 poolSize=... mounted=... queued=...
PHASE 1: CPU đang chiếm carrier
CPU busy       | parallelism=2 poolSize=... mounted=... queued=...
...
PHASE 2: VT còn sống nhưng parked
parked         | parallelism=2 poolSize=... mounted=... queued=...
...
completed      | parallelism=2 poolSize=... mounted=... queued=...
```

**Kỳ vọng định tính:** trong `CPU busy`, `queued` thường cao do các waiting tasks chưa được mount. Sau khi CPU workers kết thúc, 80 tasks vào `await` và unmount, nên `queued` thường giảm dù các task vẫn chưa hoàn tất. `mounted` và `poolSize` cũng có thể thay đổi.

**Không yêu cầu `queued` luôn đúng bằng 80**: các số liệu là ước lượng; runtime có thể bổ sung hoặc dùng lại worker, và việc sampling ảnh hưởng kết quả. Nếu `parallelism` không phải 2, kiểm tra đúng `java` và startup property. Demo cố tình tạo CPU spin trong một khoảng ngắn để làm rõ hành vi; **không sử dụng CPU spin loop** như cách chờ xử lý request thật.

### Quan sát song song từ terminal khác

Trong lúc chương trình đang ở một trong hai pha, lấy **PID được in** rồi chạy:

```bash
jcmd <PID> Thread.vthread_scheduler
jcmd <PID> Thread.vthread_pollers
jcmd <PID> Thread.dump_to_file -format=json virtual-threads.json
```

So sánh ảnh chụp `jcmd` với các dòng `sample(...)` có thời điểm gần nhau. **Chúng có thể không bằng nhau** vì scheduler đang thay đổi liên tục; sai khác nhỏ không tự chứng minh có bug.

## 7. `ThreadMXBean` truyền thống **không đếm virtual threads**

Một nhầm lẫn thường gặp là dùng:

```java
import java.lang.management.ManagementFactory;

int liveThreads = ManagementFactory.getThreadMXBean()
        .getThreadCount();
```

`java.lang.management.ThreadMXBean` chủ yếu quản lý **platform threads**. Trên Java 24, `getThreadCount()`, `getPeakThreadCount()`, `getDaemonThreadCount()` và `getTotalStartedThreadCount()` **không bao gồm virtual threads**. Vì vậy 10.000 virtual threads đang tồn tại không đồng nghĩa `getThreadCount()` tăng thêm 10.000.

| Cần biết điều gì? | Dùng nguồn nào? |
| --- | --- |
| Số platform threads JVM đang sống | `ManagementFactory.getThreadMXBean().getThreadCount()` |
| Số platform threads trong **virtual-thread scheduler** | `VirtualThreadSchedulerMXBean.getPoolSize()` |
| Số VT đang **mounted** | `getMountedVirtualThreadCount()` |
| Số VT đang chờ scheduler | `getQueuedVirtualThreadCount()` |
| VT bị blocked/parked và stack trace | `jcmd Thread.dump_to_file` (phạm vi không đầy đủ), JFR và application instrumentation |
| Số requests đang in-flight hoặc task đang sống | **Application-level metrics**, không thể suy ra đầy đủ từ MXBean scheduler |

**Không tự tính “tổng virtual threads = threadCount + queued”**. `ThreadMXBean` và scheduler MXBean đếm **hai tập khác nhau**, và queued không bao trùm các VT unmounted.

## 8. Kết hợp JFR để phân tích nguyên nhân queue tăng

`jcmd` và MXBean trả ảnh chụp hiện tại, còn **JDK Flight Recorder (JFR)** cung cấp sự kiện theo thời gian để truy tìm **pinning**, lỗi submit và đặc tính vòng đời virtual threads.

### Các sự kiện JFR đáng theo dõi

| Sự kiện | Mặc định theo tài liệu Java 24 | Ý nghĩa |
| --- | --- | --- |
| `jdk.VirtualThreadPinned` | **Được bật**, threshold mặc định **20 ms** | VT bị pin đủ lâu, carrier không được giải phóng trong khoảng đó. |
| `jdk.VirtualThreadSubmitFailed` | **Được bật** | JVM không thể start/unpark/schedule một VT, có thể vì thiếu tài nguyên. |
| `jdk.VirtualThreadStart` | **Tắt** | Nhìn sự kiện bắt đầu VT, nhưng khối lượng dữ liệu có thể lớn. |
| `jdk.VirtualThreadEnd` | **Tắt** | Nhìn sự kiện kết thúc VT; dùng cấu hình recording tùy chọn. |

**JEP 491 trên Java 24 làm thay đổi cách diễn giải pinning:** `synchronized` thông thường **không còn gây monitor-related pinning** như ở JDK 21–23; native/FFM và các điểm runtime đặc thù vẫn có thể gây pinning. JFR event có ngưỡng; **không có event** không chứng minh tuyệt đối không tồn tại tình huống blocked hoặc scheduler saturation.

### Tạo JFR recording cho một ứng dụng

```bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,dumponexit=true \
     --add-modules jdk.management \
     -Djdk.virtualThreadScheduler.parallelism=2 \
     VirtualSchedulerProbe

jfr print --events jdk.VirtualThreadPinned,jdk.VirtualThreadSubmitFailed \
     virtual-threads.jfr
```

**Kết quả có thể trống** vì demo không cố ý dùng JNI/FFM hoặc thực hiện pinning; điều đó **không phải lỗi**. `VirtualThreadStart/End` mặc định tắt; nếu thật sự cần audit số VT bắt đầu/kết thúc, hãy dùng một **JFR configuration tùy chỉnh** có bật hai event, hoặc công cụ JDK Mission Control, và đánh giá tác động dữ liệu/CPU khi có hàng triệu virtual threads.

**Không kết luận** từ một recording đơn lẻ rằng queue cao “chắc chắn do pinning”. Hãy kết hợp scheduler metrics, CPU, JFR events, thread dump, request latency và downstream metrics.

## 9. Cách đọc ba số chính trong vận hành

### Tình huống A — nhiều virtual threads, queue thấp

Một dịch vụ I/O-bound có hàng chục nghìn request đang chờ DB. MXBean có thể báo:

```text
parallelism=16  poolSize=16  mounted=2  queued=0
```

Đó **có thể là hành vi bình thường**: phần lớn virtual threads đang **unmounted**, chờ DB/socket. Cần xem **DB connection pool**, downstream response time và request timeout, không tăng scheduler parallelism chỉ vì số request lớn.

### Tình huống B — queue cao kéo dài, CPU bận

```text
parallelism=8  poolSize=8  mounted=8  queued=2500
```

Khi hàng đợi tăng nhiều lần đo liên tiếp cùng lúc CPU gần đầy, có thể có quá nhiều virtual threads thực hiện **CPU-bound work** hoặc nhiều tác vụ runnable tranh carrier. Kiểm tra CPU profiles, allocation/GC, stack traces và request concurrency. **Virtual threads không làm phép tính CPU chạy nhanh hơn**; chúng phù hợp nhất với workload blocking I/O.

### Tình huống C — queue cao nhưng CPU không đầy

```text
parallelism=8  poolSize=20  mounted=7  queued=1200
```

Đây **không đủ bằng chứng** để quy lỗi cho scheduler. Cần xem sự kiện JFR pinning, native calls, class loading, lock contention, GC/safepoints, cgroup CPU throttling và số worker bổ sung. `poolSize` vượt `parallelism` **có thể hợp lệ**, nên không dùng riêng tỷ lệ đó làm alarm.

### Tình huống D — queue bằng 0 nhưng người dùng vẫn chờ

```text
parallelism=8  poolSize=8  mounted=1  queued=0
```

Nếu p99 latency vẫn cao, vấn đề có thể nằm ở **database locks, network, queue của application executor/connection pool**, hoặc virtual threads unmounted đang chờ dữ liệu. `getQueuedVirtualThreadCount()` **không phải** thước đo tất cả backpressure.

> Các số ở bốn tình huống đều **minh họa**, không lấy từ phép benchmark hay JVM thật. Quan trọng nhất là **xu hướng trong nhiều mẫu liên tiếp**, có tương quan với workload và các chỉ số khác.

## 10. Thu thập và đặt cảnh báo đúng cách

Trong dashboard, nên thu ít nhất các chuỗi sau:

| Metric gợi ý | Nguồn | Lưu ý khi diễn giải |
| --- | --- | --- |
| `vt_scheduler_parallelism` | `getParallelism()` | Target; mặc định theo `availableProcessors()`, có thể ảnh hưởng bởi container CPU/quota. |
| `vt_scheduler_pool_size` | `getPoolSize()` | Số platform worker threads đã tạo; không phải mọi OS thread của JVM. |
| `vt_scheduler_mounted` | `getMountedVirtualThreadCount()` | **Estimate**; không mặc định là số chính xác tuyệt đối. |
| `vt_scheduler_queued` | `getQueuedVirtualThreadCount()` | **Estimate** runnable/continuation queue; không gồm mọi blocked VT. |
| `app_requests_inflight` | Application metrics | Là số request/tác vụ, hoàn toàn khác số scheduled virtual threads. |
| `app_queue_length` | Application executor/connection pool | Hàng đợi nghiệp vụ có thể tăng khi scheduler queue vẫn thấp. |
| `cpu_utilization` / `cpu_throttling` | OS/container | Dùng để kiểm tra starvation hoặc thiếu CPU quota. |
| `jfr_virtual_thread_pinned` | JFR | Chỉ những sự kiện đủ điều kiện/đã bật; không phải mọi VT bị block. |
| `db_pool_pending` / `downstream_latency` | DB/client metrics | Giải thích trường hợp VT parked/unmounted nhưng request chậm. |

### Nguyên tắc ghi metrics

1. **Loại bỏ hoặc đánh dấu missing** khi `getPoolSize`, `getMountedVirtualThreadCount` hay `getQueuedVirtualThreadCount` trả `-1`; **không ghi `-1` như một số lượng thật** hoặc tự đổi thành 0.
2. Lấy mẫu theo chu kỳ hợp lý, ví dụ **1–5 giây**, theo mức tải và chi phí của exporter; ghi timestamp và JDK version/vendor.
3. Nhìn **queue duy trì liên tục** trong nhiều chu kỳ, kết hợp p95/p99 latency, CPU, GC và số tác vụ đã hoàn tất. Không báo sự cố chỉ vì một spike ngắn.
4. Không so sánh tuyệt đối `queued` giữa hai JDK builds như một chỉ tiêu chuẩn hóa quốc tế; đây là **JDK-specific, estimated metric**.
5. Bảo đảm application-level cancellation/timeout và resource limits; virtual threads có thể tăng concurrency đến mức làm cạn connection pools hoặc downstream quotas.

### Có nên thay đổi `setParallelism`?

`VirtualThreadSchedulerMXBean.setParallelism(int)` cho phép **điều chỉnh target parallelism** ở runtime (khi implementation hỗ trợ). Mặc định là số processor sẵn có; chỉ số này **không phải giới hạn tổng số virtual threads**.

**Không vội tăng parallelism khi queued cao.** Nếu CPU-bound workload đã dùng hết CPU, thêm carrier thường không tăng throughput mà còn tăng contention. Nếu nguồn gây tắc là pinned/native blocking, cần tối ưu code và kiểm tra pinning trước. Với I/O-bound workload đã unmount đúng cách, queue có thể thấp dù đang có nhiều request.

Trong thử nghiệm có kiểm soát, có thể đặt startup property HotSpot:

```bash
java -Djdk.virtualThreadScheduler.parallelism=4 \
     --add-modules jdk.management VirtualSchedulerProbe
```

Đây là **tùy chọn implementation-specific** của JDK Reference Implementation, không được Java SE bảo đảm ở mọi VM. Không kết luận giá trị 4 là tối ưu: đo throughput, p95/p99, CPU và GC trên môi trường đích. Không cần chỉnh `jdk.virtualThreadScheduler.maxPoolSize` nếu chưa có số liệu và hiểu rõ giới hạn runtime.

## 11. Vấn đề triển khai với container, JMX và toolchain

### 11.1. Container/CPU quota

`Runtime.availableProcessors()` có thể phản ánh CPU count hoặc quota trong container tùy cấu hình JVM. Vì **parallelism mặc định theo số processor mà JVM thấy**, cùng JAR có thể báo parallelism khác giữa laptop và production Kubernetes. Dùng:

```bash
jcmd <PID> VM.flags
jcmd <PID> Thread.vthread_scheduler
```

Kết hợp cgroup CPU metrics, thread dumps và application metrics để hiểu nguyên nhân. Không giả định số carrier cần luôn bằng số vCPU mà cloud provider quảng cáo.

### 11.2. Môi trường thiếu `jdk.management` hoặc quyền attach

- Nếu `VirtualThreadSchedulerMXBean` không có do custom runtime image thiếu module, **đóng gói lại `jlink` runtime** có module `jdk.management`, hoặc dùng lệnh `jcmd` khi có JDK tools/permission phù hợp.
- Nếu `jcmd` không attach được, kiểm tra user, PID namespace, container setup và chính sách bảo mật. Đừng tự bật debug port/JMX public để “vượt rào”.
- Với ứng dụng chạy trên JDK **trước 24**, interface MXBean và `Thread.vthread_scheduler` **chưa tồn tại**; đừng tìm cờ `--enable-preview` để làm chúng xuất hiện.
- Một số tooling chỉ thu **platform ThreadMXBean** sẽ bỏ sót virtual-thread scheduling. Cần nâng exporter/JMX dashboards phù hợp JDK 24+.

### 11.3. Không đưa overhead quan sát vào đường nóng

Đọc MXBean là thao tác quan sát, không nên gọi hàng chục nghìn lần mỗi request. Thu thập theo định kỳ/từ monitoring subsystem, còn `Thread.dump_to_file` và JFR event streams nên giới hạn phạm vi. Khi phát hiện queue tăng, lấy **một số thread dump theo thời gian** thay vì liên tục dump mọi VT ở hệ có hàng triệu threads.

## 12. Lỗi hiểu nhầm thường gặp

| Triệu chứng / nhận định | Nguyên nhân thật | Cách xử lý |
| --- | --- | --- |
| “`poolSize=16` nên có 16 virtual threads.” | `poolSize` đếm **platform worker threads**, không phải VT. | Xem `mounted`/`queued` và metrics số task của ứng dụng. |
| “`mounted=2` nghĩa là chỉ có 2 request.” | Hàng nghìn VT có thể đang parked, không chiếm carrier. | Đo requests in-flight và dump/JFR; đừng dùng mounted làm số request. |
| “`queued=0` chứng tỏ không có tác vụ chờ.” | Queue scheduler khác waiters của DB, latch, socket, executor. | Kết hợp downstream latency và application queues. |
| “`queued=500` luôn là memory leak.” | Có thể là spike CPU/load hợp lệ hoặc ngắn hạn. | Xem xu hướng, completion rate, CPU/p99 và tình trạng ổn định. |
| “`poolSize > parallelism` là lỗi JVM.” | Scheduler có thể có nhiều platform worker hơn target. | Kiểm tra pinning/blocking và dữ liệu trong JFR/dump. |
| “`getMountedVirtualThreadCount` phải chính xác từng thread.” | Javadoc nói **ước lượng**, có thể overestimate/`-1`. | Dùng để theo dõi xu hướng, không cho làm invariant tuyệt đối. |
| `getQueuedVirtualThreadCount()==-1` | Implementation không biết/không cung cấp chỉ số. | Ghi missing, không coi là queue âm hoặc bằng 0. |
| `ThreadMXBean.getThreadCount` ít dù có 10.000 VT | API truyền thống chỉ quản lý platform threads. | Dùng `VirtualThreadSchedulerMXBean` và application telemetry. |
| `jcmd Thread.vthread_scheduler` không nhận lệnh | JDK trước 24 hoặc VM/vendor không có diagnostic command. | Kiểm tra `java -version`, `jcmd <PID> help`, công cụ từ đúng JDK. |
| `Thread.print` bỏ sót nhiều VT parked | Chỉ thấy mounted VT cùng platform threads. | Dùng `Thread.dump_to_file -format=json` để có góc nhìn rộng hơn, nhưng vẫn không bảo đảm đủ mọi VT. |
| “`synchronized` luôn pin carrier.” | Đây là hiểu biết **trước JDK 24**. | JEP 491 đã khắc phục monitor-related pinning; kiểm tra native/FFM và các blocking paths khác. |
| Không có `jdk.VirtualThreadPinned` event | Event có threshold, cấu hình và loại blocking khác nhau. | Kiểm tra recording/JFR config, dump, CPU và queue; không kết luận chắc chắn không pin. |
| Queue tăng trong container dù laptop bình thường | CPU quota/availableProcessors khác, downstream hoặc load khác. | Đo cgroup CPU throttling, parallelism, workload và p99 trên staging. |
| Bật remote JMX để đọc scheduler rồi lộ endpoint | Thiếu auth/TLS/network policy. | Dùng exporter có kiểm soát, chỉ mở quyền cần thiết. |

## 13. Bài tập và checklist

**Bài 1 — Nhận diện số:** `parallelism=4`, `poolSize=6`, `mounted=3`, `queued=100`. Có bao nhiêu virtual threads đang sống? **Không thể suy ra chính xác**. Trong 100 queued chưa chắc có mọi VT parked, còn poolSize là platform workers.

**Bài 2 — Parked vs queued:** 500 VT đang `CountDownLatch.await()` và đã unmount; queue có bắt buộc là 500? **Không**. Chúng vẫn sống nhưng chưa chờ scheduler tiếp tục, chỉ được lên lịch khi được đánh thức.

**Bài 3 — Công cụ:** Muốn đọc thông số scheduler từ terminal trên JDK 24, dùng lệnh nào? **`jcmd <PID> Thread.vthread_scheduler`**; để xem pollers dùng **`Thread.vthread_pollers`**.

**Bài 4 — API:** `ThreadMXBean.getThreadCount()` có tính virtual threads không? **Không**. Dùng **`VirtualThreadSchedulerMXBean`** cho thông số scheduler và application metrics cho live tasks.

**Bài 5 — JVM flag:** Vì sao demo dùng `-Djdk.virtualThreadScheduler.parallelism=2`? Để cố ý tạo **CPU contention** dễ quan sát, **không phải tuning production**.

**Bài 6 — Java 24:** `synchronized` còn mặc định pin carrier khi chờ I/O như Java 21? **Không theo cơ chế monitor cũ** nhờ JEP 491; các trường hợp native/FFM vẫn cần chú ý.

**Bài 7 — Cảnh báo:** Scheduler queue tăng 5 giây, CPU 95%, p99 tăng. Có cần tăng parallelism? **Chưa thể kết luận**. Kiểm tra CPU-bound tasks, pinning, GC và downstream; chỉ đổi sau A/B.

**Bài 8 — Nguồn dữ liệu:** `getMountedVirtualThreadCount()` trả `-1`. Có nên báo 0 trên dashboard? **Không**; đây là **unknown/unavailable**, không phải đo bằng 0.

### Checklist triển khai

- [ ] Xác nhận **JDK 24+** và `jdk.management` có sẵn trong runtime.
- [ ] Phân biệt **carrier platform threads**, **mounted VT**, **queued VT** và **parked/unmounted VT**.
- [ ] Đọc `parallelism`, `poolSize`, `mounted`, `queued` từ MXBean hoặc `jcmd`.
- [ ] Nhớ `mounted` và `queued` là **ước lượng**, `-1` là unavailable.
- [ ] Không dùng `ThreadMXBean` thông thường để đếm virtual threads.
- [ ] Biết `Thread.dump_to_file` cho góc nhìn rộng hơn `Thread.print`, nhưng **không bảo đảm liệt kê mọi parked VT**.
- [ ] Kết hợp JFR `VirtualThreadPinned`/`SubmitFailed`, CPU, GC và downstream latency.
- [ ] Không áp lời khuyên cũ “thay mọi `synchronized`” trên **Java 24+**.
- [ ] Kiểm soát remote JMX, file dump và JFR artifacts vì có thể chứa thông tin nhạy cảm.
- [ ] Đo nhiều lần với **cùng JDK/build, CPU quota và workload** trước khi tuning scheduler.
- [ ] Ưu tiên quy trình quan sát và backpressure thay vì tăng vô điều kiện parallelism.

## Tài liệu chính thức còn áp dụng

1. [Oracle — Consolidated JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24all-relnotes.html): **JDK-8338890**, MXBean để monitor/manage scheduler; **JDK-8337199**, hai lệnh `jcmd` mới.
2. [Oracle Java SE 24 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): bốn số liệu, `-1`/estimate, `setParallelism`, JMX ObjectName, JDK-specific interface.
3. [Oracle Java SE 24 — `jcmd`](https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html): `Thread.vthread_scheduler`, `Thread.vthread_pollers`, `Thread.print`, `Thread.dump_to_file` và impact.
4. [Oracle Java SE 24 — Virtual Threads](https://docs.oracle.com/en/java/javase/24/core/virtual-threads.html): mount/unmount, carrier, pinning, JFR virtual-thread events và thread dumps.
5. [Oracle Java SE 24 — `ThreadMXBean`](https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/ThreadMXBean.html): chỉ quản lý platform threads, không giám sát virtual threads.
6. [Oracle Java SE 24 — `Thread`](https://docs.oracle.com/en/java/javase/24/docs/api/java.base/java/lang/Thread.html): `Thread.ofVirtual`, scheduler implementation properties và các API lập lịch.
7. [OpenJDK — JEP 444: Virtual Threads](https://openjdk.org/jeps/444): virtual threads chính thức từ Java 21 và mô hình thread-per-request.
8. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491): loại bỏ monitor-related pinning ở Java 24, phân biệt native/foreign pinning.
9. [Oracle Java SE 27 — `VirtualThreadSchedulerMXBean`](https://docs.oracle.com/en/java/javase/27/docs/api/jdk.management/jdk/management/VirtualThreadSchedulerMXBean.html): xác nhận API và ý nghĩa số liệu vẫn áp dụng khi nâng lên JDK mới.
