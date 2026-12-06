# Tái hiện rò rỉ heap, ThreadLocal và class loader với dữ liệu đo

Một ứng dụng Java có thể tăng heap hoặc metaspace liên tục dù request đã hoàn tất và người dùng không còn cần dữ liệu cũ. Nguyên nhân thường không phải garbage collector hoạt động sai, mà là một đường tham chiếu mạnh vẫn giữ object sống: static collection, `ThreadLocal` trên thread tồn tại lâu, hoặc class loader cũ bị một registry của parent class loader giữ lại.

Trong capstone này, ta xây một lab nhỏ để tái hiện ba dạng retention: heap leak qua static collection, `ThreadLocal` giữ dữ liệu trên worker thread và class loader leak do parent registry giữ `Class<?>`. Sau mỗi lần chạy, ta thu GC log, JFR, heap dump, class histogram và class-loader statistics; đọc dominator tree cùng đường đi tới GC roots; sau đó áp dụng cách sửa và so sánh dữ liệu.

Mục tiêu là phân biệt allocation cao với memory leak, hiểu vì sao object vẫn reachable, tìm đúng root giữ object, và xác minh việc sửa lỗi bằng phép đo lặp lại. Các ví dụ cố ý giữ object để phục vụ điều tra; chỉ chạy trong môi trường lab có giới hạn heap và dung lượng đĩa.

## 1. Kết quả học tập và mô hình điều tra

Sau bài thực hành, người học có thể:

- Phân biệt object allocation nhiều với retained heap tăng liên tục.
- Dùng GC log và JFR để xác định thời điểm heap/live set tăng.
- Dùng heap dump, dominator tree và Path to GC Roots để tìm tham chiếu giữ object.
- Nhận ra chuỗi tham chiếu `Thread -> ThreadLocalMap -> Entry.value`.
- Giải thích vì sao `ThreadLocal.remove()` phải chạy trên chính thread sở hữu giá trị.
- Nhận ra `Class<?>`, instance, thread, TCCL hoặc registry có thể giữ class loader sống.
- Hiểu vì sao `URLClassLoader.close()` không đồng nghĩa class đã được unload.
- Sửa root giữ object rồi kiểm tra lại heap, class-loader count và GC behavior.

Quy trình chung:

```mermaid
flowchart TD
    A[Chạy workload có kiểm soát] --> B[Thu GC log và JFR]
    B --> C[Chụp heap dump / histogram / classloader stats]
    C --> D[So sánh live set và retained heap]
    D --> E[Đi theo đường tham chiếu tới GC root]
    E --> F[Xác định owner giữ object]
    F --> G[Sửa lifecycle hoặc reference]
    G --> H[Chạy lại cùng workload]
    H --> I{Live set / loader count ổn định?}
    I -- Chưa --> E
    I -- Có --> J[Ghi nhận bằng chứng và kết luận]
```

## 2. Chuẩn bị môi trường lab

### 2.1 Công cụ

Khuyến nghị JDK 17 trở lên, tốt nhất dùng cùng một bản JDK cho toàn bộ phép đo. Cần có:

- `java`, `javac`, `jar` để build và chạy lab.
- `jcmd` để lấy heap info, histogram, heap dump, JFR và class-loader statistics.
- `jfr` để xem recording.
- GC Unified Logging của HotSpot.
- Eclipse Memory Analyzer (MAT) hoặc công cụ heap-dump tương đương để xem dominator tree và GC roots.

Kiểm tra runtime:

```bash
java -version
jcmd -h
jfr help
```

Các lệnh chẩn đoán dưới đây dùng cú pháp HotSpot. Tên command, event và một số trường output có thể thay đổi theo vendor/JDK; nếu một command không có, xem `jcmd <pid> help` và `jfr metadata` của đúng runtime.

### 2.2 Giữ điều kiện đo nhất quán

Mỗi scenario chạy trong một JVM riêng để heap, JIT profile và GC history không lẫn nhau. Ghi lại:

- JDK vendor, version và build.
- JVM flags, collector và `-Xms`/`-Xmx`.
- Số vòng lặp, kích thước payload và số worker.
- Thời điểm bắt đầu, thời điểm workload hoàn tất và thời điểm chụp dump.
- Heap used/committed, GC count/time, class count và class-loader count.
- Container CPU/memory limit nếu chạy trong container.

Không so sánh một lần chạy có heap 256 MiB với lần khác có heap 1 GiB rồi kết luận chỉ dựa trên số MB. Dùng cùng heap, collector, workload và thời điểm chụp.

### 2.3 Thư mục lab

Tạo cấu trúc ví dụ:

```text
jvm-leak-lab/
  src/
    lab/LeakLab.java
  plugin-src/
    plugin/PluginMarker.java
  out/
  plugin-classes/
  recordings/
  dumps/
  logs/
```

Các thư mục `out`, `plugin-classes`, `recordings`, `dumps` và `logs` chỉ phục vụ lab. Đảm bảo còn đủ dung lượng trước khi tạo heap dump.

## 3. Tạo chương trình tái hiện ba dạng retention

### 3.1 Plugin class được nạp bởi class loader riêng

Tạo file `plugin-src/plugin/PluginMarker.java`:

```java
package plugin;

public final class PluginMarker {
    public String name() {
        return "demo-plugin";
    }
}
```

Class này không phụ thuộc vào class của ứng dụng host. Điều đó cho phép lab dùng `ClassLoader.getPlatformClassLoader()` làm parent và buộc `URLClassLoader` tự nạp `plugin.PluginMarker`.

### 3.2 Chương trình LeakLab

Tạo file `src/lab/LeakLab.java`:

```java
package lab;

import java.net.URL;
import java.net.URLClassLoader;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class LeakLab {
    private static final List<byte[]> HEAP_ROOT = new ArrayList<>();
    private static volatile Object LAST_ALLOCATION;

    private static final ThreadLocal<List<byte[]>> REQUEST_DATA =
            ThreadLocal.withInitial(ArrayList::new);

    // Đây là registry thuộc host/system class loader.
    // Giữ Class<?> do plugin loader định nghĩa sẽ giữ loader đó sống.
    private static final List<Class<?>> PLUGIN_TYPES = new ArrayList<>();

    private static final ExecutorService WORKERS =
            Executors.newFixedThreadPool(4);

    private LeakLab() {}

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            throw new IllegalArgumentException(
                    "Usage: LeakLab <heap|heap-fixed|threadlocal|threadlocal-fixed|classloader|classloader-fixed> <count> [plugin.jar]");
        }

        String mode = args[0];
        int count = Integer.parseInt(args[1]);

        if ((mode.equals("classloader") || mode.equals("classloader-fixed"))
                && args.length < 3) {
            throw new IllegalArgumentException("ClassLoader mode requires plugin.jar path");
        }

        switch (mode) {
            case "heap" -> allocateHeap(count, true);
            case "heap-fixed" -> allocateHeap(count, false);
            case "threadlocal" -> runThreadLocal(count, true);
            case "threadlocal-fixed" -> runThreadLocal(count, false);
            case "classloader" -> runClassLoaders(Path.of(args[2]), count, true);
            case "classloader-fixed" -> runClassLoaders(Path.of(args[2]), count, false);
            default -> throw new IllegalArgumentException("Unknown mode: " + mode);
        }

        System.out.printf(
                "READY mode=%s pid=%d heapRoots=%d pluginTypes=%d%n",
                mode, ProcessHandle.current().pid(), HEAP_ROOT.size(), PLUGIN_TYPES.size());

        // Giữ process sống để có thể attach jcmd và chụp dump.
        new CountDownLatch(1).await();
    }

    private static void allocateHeap(int count, boolean retain) {
        for (int i = 0; i < count; i++) {
            byte[] block = new byte[256 * 1024];
            block[0] = (byte) i;
            block[block.length - 1] = (byte) (i >>> 8);

            if (retain) {
                HEAP_ROOT.add(block);
            } else {
                // Chỉ giữ allocation cuối để chứng minh các block trước
                // không còn nằm trong một collection tăng trưởng vô hạn.
                LAST_ALLOCATION = block;
            }
        }
    }

    private static void runThreadLocal(int itemsPerWorker, boolean leak)
            throws InterruptedException {
        int workerCount = 4;
        CountDownLatch ready = new CountDownLatch(workerCount);
        CountDownLatch hold = new CountDownLatch(1);

        for (int i = 0; i < workerCount; i++) {
            WORKERS.execute(() -> {
                try {
                    if (leak) {
                        processRequestsLeaking(itemsPerWorker);
                    } else {
                        processRequestsFixed(itemsPerWorker);
                    }
                    ready.countDown();
                    hold.await();
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                }
            });
        }

        // Bốn task đều giữ worker sống để ThreadLocalMap còn quan sát được.
        ready.await();
    }

    private static void processRequestsLeaking(int count) {
        List<byte[]> values = REQUEST_DATA.get();
        for (int i = 0; i < count; i++) {
            values.add(new byte[64 * 1024]);
        }
        // Cố ý thiếu REQUEST_DATA.remove().
    }

    private static void processRequestsFixed(int count) {
        try {
            List<byte[]> values = REQUEST_DATA.get();
            for (int i = 0; i < count; i++) {
                values.add(new byte[64 * 1024]);
            }
        } finally {
            // Phải gọi trên chính worker thread đã gọi get()/set().
            REQUEST_DATA.remove();
        }
    }

    private static void runClassLoaders(Path pluginJar, int count, boolean leak)
            throws Exception {
        URL pluginUrl = pluginJar.toUri().toURL();

        for (int i = 0; i < count; i++) {
            try (URLClassLoader loader = new URLClassLoader(
                    new URL[]{pluginUrl}, ClassLoader.getPlatformClassLoader())) {
                Class<?> pluginType = loader.loadClass("plugin.PluginMarker");
                if (leak) {
                    PLUGIN_TYPES.add(pluginType);
                }
            }
            // close() đóng tài nguyên JAR/URL của loader; Class<?> trong
            // PLUGIN_TYPES vẫn giữ class và defining loader sống nếu leak=true.
        }
    }
}
```

Chương trình có sáu mode:

| Mode | Hành vi |
|---|---|
| `heap` | Giữ mọi `byte[]` trong static `HEAP_ROOT`. |
| `heap-fixed` | Chỉ giữ allocation cuối trong volatile field. |
| `threadlocal` | Mỗi worker tích lũy payload trong ThreadLocal và không remove. |
| `threadlocal-fixed` | Xóa ThreadLocal trên chính worker sau khi xử lý. |
| `classloader` | Parent registry giữ `Class<?>` từ từng loader. |
| `classloader-fixed` | Không giữ class trong registry; loader có thể trở nên unreachable. |

Code dùng switch expression/syntax của Java hiện đại và `ProcessHandle`; nếu cần chạy trên JDK cũ hơn, đổi switch sang `if/else` và lấy PID từ công cụ hệ điều hành.

### 3.3 Build lab

Từ thư mục `jvm-leak-lab`:

```bash
mkdir -p out plugin-classes recordings dumps logs
javac -d out src/lab/LeakLab.java
javac -d plugin-classes plugin-src/plugin/PluginMarker.java
jar --create --file plugin.jar -C plugin-classes .
```

Nếu dùng Windows PowerShell, có thể tạo thư mục bằng `New-Item -ItemType Directory -Force`, sau đó chạy cùng `javac` và `jar` với đường dẫn Windows. Chạy mỗi scenario trong terminal riêng và giữ process sống cho đến khi hoàn tất chụp dữ liệu.

## 4. Bật quan sát JVM

### 4.1 GC log và class unloading log

Chạy một scenario với heap có giới hạn và Unified Logging:

```bash
java \
  -Xms128m -Xmx256m \
  -XX:+UseG1GC \
  -Xlog:gc*,safepoint:file=logs/gc.log:time,uptime,level,tags \
  -Xlog:class+unload=info:file=logs/class-unload.log:time,uptime,level,tags \
  -cp out lab.LeakLab heap 400
```

`heap 400` giữ khoảng 100 MiB payload trước overhead object/list. Con số này đủ tạo khác biệt rõ trên heap 256 MiB nhưng vẫn cần theo dõi dung lượng thực tế. Không tăng count vô hạn; dừng scenario nếu heap tiến sát giới hạn hoặc máy bị áp lực memory.

Các mode khác:

```bash
java -Xms128m -Xmx256m -XX:+UseG1GC -Xlog:gc*:file=logs/threadlocal-gc.log:time,uptime,level,tags -cp out lab.LeakLab threadlocal 250

java -Xms128m -Xmx256m -XX:+UseG1GC -Xlog:gc*:file=logs/classloader-gc.log:time,uptime,level,tags -Xlog:class+unload=info:file=logs/class-unload.log:time,uptime,level,tags -cp out lab.LeakLab classloader 300 plugin.jar
```

Mỗi thread-local worker giữ 250 × 64 KiB, tức khoảng 16 MiB payload; bốn worker giữ khoảng 64 MiB payload, chưa tính list và object overhead. Class-loader mode tạo 300 loader và 300 định nghĩa `PluginMarker` độc lập.

### 4.2 Xác định PID và JVM flags

Chương trình in dòng `READY` cùng PID. Có thể xác định lại bằng:

```bash
jcmd -l
ps -p <pid> -o pid,nlwp,%cpu,%mem,rss,etime,args
jcmd <pid> VM.flags
jcmd <pid> VM.info
```

Chỉ dùng đúng PID của scenario đang đo. Nếu có nhiều JVM trên cùng máy, ghi kèm mode và thời điểm khởi động để tránh lấy nhầm dump.

### 4.3 Bắt đầu JFR

Sau khi process in `READY`:

```bash
jcmd <pid> JFR.start name=capstone settings=profile filename=recordings/capstone.jfr
```

Chạy workload đã định trước, sau đó dump recording:

```bash
jcmd <pid> JFR.dump name=capstone filename=recordings/capstone.jfr
jcmd <pid> JFR.stop name=capstone
jfr summary recordings/capstone.jfr
```

Đọc event metadata và một số event hữu ích:

```bash
jfr metadata recordings/capstone.jfr
jfr print --events jdk.ObjectAllocationSample,jdk.GarbageCollection,jdk.GCHeapSummary,jdk.ClassLoad,jdk.ClassUnload recordings/capstone.jfr
```

Danh sách event có thể khác theo JDK và recording settings. Nếu event không xuất hiện, kiểm tra `jfr metadata` và cấu hình recording; không suy luận rằng event không xảy ra chỉ vì profile không ghi nó.

JFR allocation sampling cho biết nơi allocation đáng chú ý theo mẫu, không phải bản kê chính xác mọi object đang sống. Để tìm object nào còn được giữ và ai giữ nó, cần heap dump.

### 4.4 Chụp histogram và heap dump

Lấy snapshot trước và sau workload bằng:

```bash
jcmd <pid> GC.heap_info
jcmd <pid> GC.class_histogram
jcmd <pid> GC.heap_dump dumps/heap-after.hprof
```

`GC.heap_dump` có thể tạo pause đáng kể và cần dung lượng đĩa gần với kích thước heap dump. Histogram/heap dump có thể kích hoạt hoạt động GC tùy command và option. Ghi thời điểm chụp để đối chiếu với GC log.

Nếu cần nhiều mốc, đặt tên file theo scenario và thời điểm, ví dụ `heap-before.hprof`, `heap-after-100.hprof`, `heap-after-fix.hprof`. Không ghi đè dump trước đó.

### 4.5 Thread dump và class-loader statistics

```bash
jcmd <pid> Thread.print -l
jcmd <pid> VM.classloader_stats
```

Thread dump giúp xác nhận worker còn sống, trạng thái chờ và số thread. Nó thường không hiển thị nội dung object trong `ThreadLocalMap`; heap dump mới là nguồn phù hợp để lần theo value. `VM.classloader_stats` giúp so sánh số class/loader và memory chunks theo class loader trong HotSpot.

## 5. Scenario A — heap leak qua static collection

### 5.1 Cơ chế

Trong mode `heap`, mỗi vòng tạo một `byte[]` 256 KiB rồi thêm vào static `HEAP_ROOT`. Static field được giữ bởi class của application class loader; class này còn sống trong suốt vòng đời process. Mọi array nằm trong list đều reachable từ GC root.

```text
GC Root: LeakLab class / static field
  -> HEAP_ROOT (ArrayList)
     -> elementData[]
        -> byte[256 KiB]
        -> byte[256 KiB]
        -> byte[256 KiB]
        -> ...
```

GC không thể thu hồi các array đó vì vẫn có strong reference hợp lệ. Đây là memory leak theo nghĩa ứng dụng giữ dữ liệu lâu hơn nhu cầu, dù không có object nào bị “mất” khỏi heap theo nghĩa kỹ thuật.

### 5.2 Chạy và thu dữ liệu

```bash
java -Xms128m -Xmx256m -XX:+UseG1GC \
  -Xlog:gc*:file=logs/heap-leak-gc.log:time,uptime,level,tags \
  -cp out lab.LeakLab heap 400
```

Khi process sẵn sàng, chụp `GC.heap_info`, `GC.class_histogram`, JFR và heap dump. Sau đó đợi một khoảng ngắn hoặc chạy một lượng allocation có kiểm soát trong một lần chạy riêng rồi chụp snapshot tiếp theo.

Trong MAT:

1. Mở heap dump.
2. Xem Histogram và tìm `[B` (byte array).
3. Mở Dominator Tree, sắp xếp theo Retained Heap.
4. Tìm `LeakLab` hoặc `HEAP_ROOT` và xem retained set.
5. Dùng Path to GC Roots để lần từ một array lớn về static list.

`Shallow Heap` là kích thước trực tiếp của object; `Retained Heap` là lượng heap có thể được giải phóng nếu object dominator cùng retained set của nó trở nên unreachable. Một `ArrayList` có shallow size nhỏ nhưng có thể dominator hàng trăm MiB array.

### 5.3 Dữ liệu dự kiến

Với payload 400 × 256 KiB, lượng byte payload được giữ xấp xỉ 100 MiB. Heap thực tế còn chứa list backing array, object headers, runtime metadata và dữ liệu khác. Khi GC chạy, used heap sau collection vẫn có xu hướng tăng vì các array còn reachable.

### 5.4 Sửa lỗi

Nếu list chỉ là buffer tạm, không giữ mọi payload:

```java
private static void processWithoutRetention(int count) {
    for (int i = 0; i < count; i++) {
        byte[] block = new byte[256 * 1024];
        block[0] = (byte) i;
        LAST_ALLOCATION = block;
    }
}
```

Nếu list là cache có chủ đích, giới hạn dung lượng, dùng eviction policy và có quy tắc expiry. `clear()` hoặc loại bỏ entry chỉ là bước đúng khi lifecycle xác nhận dữ liệu không còn cần thiết; không xóa cache đang phục vụ request chỉ để làm heap chart giảm.

Sau khi sửa, chạy mode `heap-fixed` với cùng count và flags. Heap sau GC phải ổn định hơn; allocation rate vẫn có thể cao vì chương trình tiếp tục tạo array, nhưng live set không tăng theo số vòng lặp.

## 6. Scenario B — ThreadLocal giữ dữ liệu trên worker thread

### 6.1 ThreadLocal lưu value ở đâu?

`ThreadLocal` không đặt một map toàn cục chứa tất cả value. Mỗi `Thread` có `ThreadLocalMap` riêng. Khi gọi `REQUEST_DATA.get()` trên worker, value được lưu trong map của worker đó.

Trong mode `threadlocal`, mỗi worker thread tích lũy nhiều payload vào list nằm trong ThreadLocal rồi tiếp tục chờ trên latch. Thread pool và các worker còn sống, vì vậy value vẫn reachable:

```text
GC Root: live worker Thread
  -> threadLocals
     -> ThreadLocalMap.table
        -> Entry.value
           -> ArrayList<byte[]>
              -> byte[64 KiB] ...
```

Trong implementation phổ biến, key của `ThreadLocalMap.Entry` là weak reference tới `ThreadLocal`, nhưng `value` vẫn là strong reference. Nếu key bị thu hồi, entry có thể trở thành stale; value vẫn có thể còn được giữ cho đến khi ThreadLocalMap dọn entry trong các thao tác thích hợp. Đây là lý do tạo ThreadLocal tạm thời rồi quên `remove()` có thể gây retention.

### 6.2 Hai dạng lỗi thường gặp

**Dạng 1: static ThreadLocal giữ context cuối cùng trên thread sống lâu.** Key còn sống vì static field, còn worker thread giữ value sau khi request hoàn tất. Với một value đơn, lượng giữ thường bị giới hạn theo số worker nhưng vẫn có thể giữ request/user/session object lâu hơn dự kiến.

**Dạng 2: value tích lũy hoặc ThreadLocal key bị mất.** Nếu value là collection tăng trưởng, dữ liệu có thể tăng theo request. Nếu code tạo ThreadLocal key mới mỗi lần, key yếu có thể biến mất trong khi value vẫn còn ở entry stale, chờ map cleanup.

### 6.3 Vì sao thread pool làm vấn đề kéo dài?

Thread pool tái sử dụng platform thread. Kết thúc một task không đồng nghĩa worker thread chết. Khi worker tiếp tục sống, ThreadLocal value có thể tồn tại qua nhiều request. Đây là lý do code theo kiểu request-scoped context phải dọn state trước khi worker trả về pool.

### 6.4 Sửa bằng try/finally và remove đúng thread

Mẫu phù hợp:

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

`remove()` phải chạy trên chính thread đã `set()` value. Gọi `CONTEXT.remove()` từ thread điều phối/main không xóa entry trong worker thread. Nếu task có nhiều nhánh return/exception, đặt cleanup trong `finally` để tránh bỏ sót.

Không lưu toàn bộ request body, session graph hoặc object lớn trong ThreadLocal nếu chỉ cần vài giá trị nhỏ. Cân nhắc truyền context tường minh qua tham số nếu có thể.

### 6.5 Kiểm chứng

Trong heap dump, tìm `java.lang.Thread`, `threadLocals`, `ThreadLocalMap$Entry`, `value` rồi lần đến `ArrayList` và `byte[]`. Dùng Path to GC Roots để xác định worker nào đang giữ list. Thread dump cho biết worker vẫn tồn tại và đang chờ, còn heap dump cho biết value được giữ qua cấu trúc nào.

Chạy `threadlocal-fixed` với cùng số worker và payload. Khi helper trả về, `remove()` đã chạy trên từng worker; thread có thể vẫn tồn tại nhưng `ThreadLocalMap` không còn giữ list payload của task.

## 7. Scenario C — class loader leak

### 7.1 Vòng đời class loader

Class được định nghĩa bởi một class loader cụ thể. Hai class có cùng binary name nhưng được định nghĩa bởi hai loader khác nhau là hai runtime class khác nhau. Khi một plugin loader không còn reachable, các class do loader đó định nghĩa có thể được unload trong một chu kỳ GC hỗ trợ class unloading.

Để class loader trở nên eligible for unloading, không còn strong reference tới loader, class do nó định nghĩa hoặc object giữ loader/class. Chỉ gọi `close()` không đáp ứng điều kiện này.

### 7.2 Root giữ class loader trong lab

Mode `classloader` tạo một `URLClassLoader` mới, nạp `plugin.PluginMarker`, thêm `Class<?>` vào static `PLUGIN_TYPES` của host rồi đóng loader.

```text
GC Root: application/system class loader
  -> LeakLab.PLUGIN_TYPES (static)
     -> Class<?> plugin.PluginMarker
        -> defining ClassLoader (URLClassLoader)
           -> loaded class metadata
```

`Class<?>` giữ defining class loader. Vì parent/system loader giữ registry, plugin loader không thể được thu hồi. Sau nhiều lần nạp, số loader và số class được định nghĩa có thể tăng; metaspace/class metadata cũng có thể tăng.

### 7.3 close() không phải unload()

`URLClassLoader.close()` đóng JAR/file handles và ngăn loader tiếp tục mở resource từ URL đã đóng theo hợp đồng của nó. Các class đã được định nghĩa vẫn tồn tại cho đến khi loader trở nên unreachable và JVM thực hiện class unloading. Vì vậy, đóng URLClassLoader là cleanup tài nguyên I/O, không phải lệnh unload class.

### 7.4 Quan sát class loader

```bash
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_histogram
```

So sánh số class loader, class count và metaspace/chunk usage trước và sau workload. Trong class unload log, tìm dòng unload `plugin.PluginMarker` khi loader cuối cùng được thu hồi. Tên/format output tùy JDK.

JFR có thể ghi class load/unload events và class-loader statistics tùy recording settings. Dùng `jfr metadata` để xác nhận event hiện diện trong JDK đang chạy.

### 7.5 Sửa lỗi bằng lifecycle unregister

Khi plugin dừng, host phải gỡ mọi reference thuộc parent loader trước khi bỏ loader:

```java
void unloadPlugin(ClassLoader loader, Class<?> pluginType) throws Exception {
    // Ví dụ: gỡ khỏi registry/cache của host.
    PLUGIN_TYPES.remove(pluginType);

    // Sau đó đóng resource của URLClassLoader.
    if (loader instanceof URLClassLoader urlLoader) {
        urlLoader.close();
    }
}
```

Đoạn code minh họa thứ tự tổng quát. Trong ứng dụng thực tế, phải giải phóng tất cả references, không chỉ một registry. Kiểm tra:

- Instance plugin nằm trong cache/static collection của host.
- Listener đăng ký vào event bus hoặc callback registry.
- Thread do plugin tạo và `Thread` context class loader (TCCL).
- `ThreadLocal` value trên worker thread.
- Executor, timer hoặc scheduled task chưa shutdown.
- JDBC driver, logging plugin, MBean hoặc service provider đã đăng ký.
- Shutdown hook, callback, reflection `Method`, `MethodHandle` hoặc proxy class.
- Cache của framework giữ `Class`, `ClassLoader` hoặc metadata của plugin.

Thread được tạo bởi plugin có thể giữ context class loader của plugin. Nếu thread vẫn sống, loader có thể vẫn reachable dù registry class đã được xóa. Cần dừng thread, xóa context class loader hoặc kết thúc executor theo lifecycle đã thiết kế.

### 7.6 Kiểm chứng unload

Chạy `classloader-fixed` với cùng plugin JAR và số vòng lặp. Chụp class-loader statistics trước/sau, sau đó yêu cầu GC trong môi trường lab nếu cần:

```bash
jcmd <pid> GC.run
```

`GC.run` là yêu cầu GC chẩn đoán, không phải bảo đảm mọi class loader sẽ unload ngay và không nên gọi thường xuyên trong production. Xem `class-unload.log` và `VM.classloader_stats` sau đó. Nếu loader vẫn tồn tại, quay lại heap dump và tìm Path to GC Roots.

## 8. Đọc heap dump bằng dominator tree và GC roots

### 8.1 Shallow size và retained size

- **Shallow size:** bộ nhớ trực tiếp của một object, không tính object mà nó tham chiếu.
- **Retained size:** tổng lượng object chỉ còn reachable qua dominator đó; nếu dominator mất đi và không có đường root khác, retained set có thể được giải phóng.
- **Dominator:** object A dominates B nếu mọi đường từ GC roots đến B đều đi qua A.

Một object nhỏ như `ArrayList` hoặc registry có thể giữ hàng trăm MiB payload. Sắp xếp theo shallow size đôi khi bỏ qua owner thật; dominator tree thường giúp tìm object giữ nhiều memory nhất.

### 8.2 Path to GC Roots

Với object đáng nghi, lần ngược về GC root và ghi lại từng edge:

1. Root là static field, live thread, JNI global reference hay runtime structure?
2. Object trung gian nào giữ payload?
3. Owner nào chịu trách nhiệm kết thúc lifecycle?
4. Vì sao owner chưa giải phóng reference sau khi request/plugin kết thúc?
5. Cleanup cần diễn ra ở đâu và trên thread nào?

Trong MAT, dùng `Path to GC Roots` và loại trừ weak/soft/phantom references khi cần tập trung vào strong retention. Đọc toàn bộ chain, không chỉ object cuối.

### 8.3 Dấu vết của ba scenario

| Scenario | Dominator/root thường thấy | Object giữ |
|---|---|---|
| Heap static list | `LeakLab.HEAP_ROOT` hoặc `ArrayList.elementData` | Nhiều `[B` (byte arrays). |
| ThreadLocal | `Thread.threadLocals` → `ThreadLocalMap$Entry.value` | List và payload thuộc worker thread. |
| Class loader | `LeakLab.PLUGIN_TYPES` → `Class<?>` → defining loader | Class metadata và object thuộc plugin loader. |

Nếu dump có nhiều root path, một object có thể được giữ bởi nhiều owner. Xóa một reference chưa đủ nếu còn đường strong reference khác.

## 9. Đọc GC log, JFR và histogram cùng nhau

### 9.1 GC log cho biết heap sau collection

Trong GC log, theo dõi:

- Heap used trước/sau GC.
- Old generation/live set có tăng qua các chu kỳ hay không.
- Tần suất và thời gian Young/Full GC.
- Pause duration và concurrent work.
- Allocation pressure và dấu hiệu evacuation/allocation failure.

Nếu used heap giảm sau GC rồi nhanh chóng tăng vì allocation ngắn hạn, đó có thể là churn. Nếu heap sau các collection tương đương tiếp tục tăng theo thời gian, cần tìm retained objects.

### 9.2 JFR cho biết allocation xảy ra ở đâu

Trong JFR, xem allocation samples để tìm method/package tạo object, GC events để đặt mốc collection và class load/unload events để theo dõi loader. JFR trả lời “allocation đến từ đâu và khi nào”; heap dump trả lời “object nào vẫn sống và ai giữ nó”.

Không kết luận memory leak chỉ từ allocation sample cao. Một workload có allocation rate lớn nhưng object chết nhanh có thể có live set ổn định và chỉ tạo GC pressure.

### 9.3 Histogram cho biết class nào tăng

Lấy histogram tại nhiều thời điểm và so sánh số instance/bytes theo class. Các tín hiệu ví dụ:

- `[B` tăng mạnh: byte arrays được giữ hoặc allocation churn cao.
- `ArrayList` và backing arrays tăng: collection/cache có thể đang tích lũy.
- `ThreadLocalMap$Entry` hoặc payload class tăng: kiểm tra ThreadLocal và worker lifetime.
- Class của plugin cùng số class loader tăng: kiểm tra plugin unload lifecycle.

Histogram không cho biết đầy đủ owner giữ object; dùng heap dump để xác nhận đường tham chiếu.

## 10. Dữ liệu đo mẫu và cách diễn giải

Bảng dưới đây là **dữ liệu minh họa** để luyện đọc xu hướng, không phải kết quả benchmark được đo trên máy của người học. Khi thực hành, thay bằng số liệu từ GC log, histogram và heap dump của chính lab.

| Scenario | Sau warmup | Sau workload, trước GC snapshot | Sau GC cùng điều kiện | Diễn giải |
|---|---:|---:|---:|---|
| Heap static list — heap used | 42 MiB | 145 MiB | 143 MiB | Payload vẫn reachable qua static list. |
| Heap fixed — heap used | 42 MiB | 48 MiB | 44 MiB | Allocation đã xảy ra nhưng đa số block không còn được giữ. |
| ThreadLocal leak — heap used | 43 MiB | 110 MiB | 108 MiB | Bốn worker còn sống giữ list trong ThreadLocalMap. |
| ThreadLocal fixed — heap used | 43 MiB | 111 MiB | 45 MiB | `remove()` đã chạy trên worker; GC thu hồi payload không còn reachable. |
| ClassLoader leak — loader count | 12 | 312 | 312 | Parent registry giữ các `Class<?>` và defining loader. |
| ClassLoader fixed — loader count | 12 | 312 trong lúc load | Gần mức nền sau unload | Loader đã unreachable; cần GC/class unloading để thu hồi. |

### 10.1 Vì sao live heap và RSS không giống nhau?

Heap dump/histogram phản ánh object trên Java heap. RSS còn gồm committed/resident heap pages, metaspace, code cache, thread stacks, direct buffers, JNI/native memory, mapped files và shared pages. Vì vậy:

- Live heap giảm không bảo đảm RSS giảm ngay.
- Class loader unload có thể giảm metaspace sau khi GC/class unloading chạy; OS có thể giữ committed pages để tái sử dụng.
- ThreadLocal cleanup có thể giảm retained heap nhưng thread stacks vẫn còn vì worker pool vẫn sống.
- RSS cao không tự chứng minh Java heap leak; cần kiểm tra native memory và cgroup metrics.

### 10.2 Cách so sánh đúng

1. Chụp baseline sau warmup với cùng flags.
2. Chạy cùng số request/iteration và cùng payload size.
3. Chụp histogram/heap dump sau workload.
4. Thực hiện cleanup theo đúng owner lifecycle.
5. Cho runtime cơ hội thực hiện GC/class unloading; không coi `System.gc()` là cam kết.
6. Chụp lại cùng loại metrics.
7. So sánh live set, retained heap, loader count và GC behavior, đồng thời ghi RSS riêng.

## 11. Kết quả mong đợi trước và sau khi sửa

| Bằng chứng | Trước khi sửa | Sau khi sửa |
|---|---|---|
| Heap sau các GC tương đương | Tăng theo workload. | Ổn định quanh live set cần thiết. |
| Dominator tree | Static list/ThreadLocal/registry giữ payload. | Retained set của owner cũ biến mất hoặc bị giới hạn. |
| ThreadLocal | Worker thread giữ value sau request. | `remove()` chạy trên worker; value không còn trong map. |
| Class loader | Loader count tăng và không giảm. | Loader có thể unload khi mọi strong reference đã được gỡ. |
| Class unloading log | Ít/không có unload cho plugin loader bị giữ. | Có thể thấy class unload sau khi loader unreachable và GC phù hợp xảy ra. |
| Allocation rate | Có thể cao. | Có thể vẫn cao; fix leak không nhất thiết giảm allocation. |
| GC frequency | Có thể tăng vì live set lớn hoặc churn. | Có thể giảm nếu retained heap giảm; phụ thuộc workload. |

Một fix tốt không nhất thiết làm mọi metric giảm. Ví dụ, thay cache vô hạn bằng cache bounded có thể giữ live heap ở một mức ổn định nhưng allocation rate không đổi. Đánh giá theo mục tiêu và bằng chứng của từng loại leak.

## 12. Bài tập mở rộng

### Bài tập 1: phân biệt churn và leak

Thay mode heap bằng workload tạo payload rồi bỏ tham chiếu ngay. Thu JFR allocation samples và nhiều histogram sau GC. Giải thích vì sao allocation rate có thể cao trong khi live set ổn định.

### Bài tập 2: ThreadLocal stale key

Tạo ThreadLocal key cục bộ trong một task, `set()` payload lớn rồi để key hết scope mà không gọi `remove()`. Giữ worker sống. Chụp heap dump và tìm `ThreadLocalMap$Entry` có key đã bị clear nhưng value vẫn còn. Quan sát rằng stale entry có thể được dọn trong các thao tác map tiếp theo; không giả định thời điểm cleanup xác định.

### Bài tập 3: class loader bị thread giữ

Sau khi bỏ `PLUGIN_TYPES`, tạo một thread có `contextClassLoader` trỏ tới plugin loader và để thread sống. Kiểm tra loader vẫn còn trong `VM.classloader_stats`. Dừng thread và trả TCCL về loader phù hợp; chạy lại quan sát class unloading.

### Bài tập 4: nhiều đường giữ cùng một plugin

Cho plugin đăng ký listener, MBean hoặc JDBC driver. Chỉ xóa class khỏi `PLUGIN_TYPES` rồi chụp dump. Tìm root còn lại, viết cleanup tương ứng và chứng minh loader có thể unload.

### Bài tập 5: so sánh G1 với ZGC

Chạy cùng workload trên hai collector nếu JDK hỗ trợ. So sánh pause, GC CPU, live heap và throughput. Không kết luận collector nào sửa memory leak: collector có thể thay đổi thời gian/biểu hiện của GC nhưng không loại bỏ strong reference sai lifecycle.

## 13. Lỗi thường gặp khi điều tra

| Triệu chứng/kết luận vội | Điều cần xác minh |
|---|---|
| Heap used cao nghĩa là leak. | So sánh live heap sau collection tương đương và retained paths. |
| Allocation sample lớn chứng minh leak. | Allocation có thể churn; cần biết object còn sống hay không. |
| `System.gc()` chạy mà heap không giảm, GC bị lỗi. | Object có thể vẫn reachable; GC không thu hồi object còn strong reference. |
| Gọi `ThreadLocal.remove()` trên main thread nhưng worker vẫn giữ value. | `remove()` chỉ xóa entry của thread hiện tại. |
| ThreadLocal key đã GC nên value chắc chắn mất ngay. | Entry key yếu nhưng value mạnh; stale entry có thể còn đến khi map cleanup. |
| `URLClassLoader.close()` xong thì class unload. | Close resource không gỡ strong references tới class/loader. |
| Xóa static registry là đủ unload plugin. | Thread, TCCL, listener, MBean, JDBC driver, ThreadLocal và cache khác có thể còn giữ loader. |
| Class loader count chưa giảm ngay nghĩa là leak vẫn còn. | Unloading phụ thuộc loader unreachable, GC và class unloading; xem root path và log. |
| RSS không giảm sau khi heap giảm nghĩa fix thất bại. | RSS gồm native/committed/shared memory và không nhất thiết co ngay. |
| Heap dump không có object lớn nên không có leak. | Có thể leak nằm ở object graph nhiều node nhỏ; xem dominator/retained size và classloader metadata. |

## 14. Checklist hoàn thành capstone

### Chuẩn bị và tái hiện

- [ ] Ghi JDK vendor/version, collector và heap limits.
- [ ] Build `LeakLab` và plugin JAR.
- [ ] Chạy riêng heap leak, ThreadLocal leak và class loader leak.
- [ ] Chụp GC log, JFR, histogram, heap dump và class-loader statistics.
- [ ] Ghi PID, số vòng lặp, payload size và thời điểm chụp.

### Phân tích

- [ ] Xác định live set sau GC có tăng hay không.
- [ ] Xác định class/array có retained heap lớn.
- [ ] Ghi đường Path to GC Roots cho mỗi scenario.
- [ ] Chỉ ra owner chịu trách nhiệm giải phóng reference.
- [ ] Phân biệt heap, metaspace và RSS.

### Sửa và xác minh

- [ ] Giới hạn hoặc xóa static collection theo lifecycle.
- [ ] Gọi `ThreadLocal.remove()` trong `finally` trên đúng worker thread.
- [ ] Unregister plugin references, dừng thread/task và đóng loader.
- [ ] Chạy lại cùng workload và cùng JVM flags.
- [ ] So sánh live heap, retained heap, ThreadLocalMap, loader count và class-unload log.
- [ ] Lưu bằng chứng trước/sau và ghi rõ giới hạn của phép đo.

## 15. Tóm tắt kỹ thuật

- Memory leak trong Java thường là object vẫn reachable qua strong reference nhưng không còn cần thiết.
- Allocation rate cao không đồng nghĩa leak; live set/retained heap sau GC mới cho biết object còn được giữ.
- Static collection có thể trở thành GC root path dài hạn và giữ toàn bộ payload.
- `ThreadLocal` value nằm trong map của từng thread; thread pool tái sử dụng worker nên value có thể sống qua nhiều request.
- `ThreadLocal.remove()` phải chạy trên thread đã sở hữu value, thường đặt trong `finally`.
- ThreadLocal key là weak reference trong implementation thông dụng, nhưng value là strong reference; stale entry có thể giữ value đến khi map cleanup.
- Class được định nghĩa bởi loader cụ thể; `Class<?>`, instance, thread, TCCL hoặc registry có thể giữ loader sống.
- `URLClassLoader.close()` đóng resource nhưng không ép class unloading.
- Class unloading chỉ có thể xảy ra khi loader và mọi class/object phụ thuộc không còn reachable, sau đó GC/class unloading xử lý.
- JFR allocation samples giúp tìm nơi tạo object; GC log cho biết xu hướng collection; heap dump và dominator tree xác định owner giữ object.
- `VM.classloader_stats`, class histogram và class-unload log hỗ trợ xác minh class loader lifecycle.
- Fix phải gỡ đúng reference ở đúng owner và đúng thread; chỉ tăng heap hoặc đổi collector không giải quyết root cause.
- Kết quả cần được xác minh bằng cùng workload, flags và các snapshot trước/sau có thể so sánh.

Capstone hoàn tất khi mỗi scenario có đủ ba bằng chứng: một xu hướng đo được, một đường tham chiếu tới GC root giải thích vì sao object còn sống, và một phép chạy lại cho thấy cleanup làm retained set ổn định hoặc biến mất. Kết luận phải phân biệt heap object, class metadata và process RSS; đồng thời ghi rõ những gì JFR, GC log, heap dump và class-loader statistics có thể hoặc không thể chứng minh.

## 16. Tài liệu tham khảo

- [Java SE API — ThreadLocal](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/ThreadLocal.html) — semantics của `get`, `set` và `remove`.
- [Java SE API — URLClassLoader](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLClassLoader.html) — lifecycle và `close()`.
- [JDK Mission Control](https://www.oracle.com/java/technologies/jdk-mission-control.html) — phân tích Java Flight Recorder.
- [JDK Flight Recorder Runtime Guide](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf) — recording và event data.
- [Eclipse Memory Analyzer](https://eclipse.dev/mat/) — heap dump, dominator tree và leak analysis.
