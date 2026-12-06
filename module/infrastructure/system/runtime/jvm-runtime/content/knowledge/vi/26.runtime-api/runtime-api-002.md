# Ý nghĩa totalMemory(), freeMemory() và maxMemory()

`Runtime.totalMemory()`, `Runtime.freeMemory()` và `Runtime.maxMemory()` là ba phương thức cơ bản để quan sát bộ nhớ heap mà JVM báo cáo. Chúng lần lượt cho biết lượng heap hiện được cấp/đang sẵn sàng sử dụng, lượng còn trống trong phần heap đó và giới hạn heap tối đa mà JVM sẽ cố gắng sử dụng. Ba giá trị giúp ứng dụng hoặc công cụ giám sát có một ảnh chụp nhanh về heap, nhưng không phải phép đo tổng RAM của process và cũng không đủ để kết luận có memory leak.

Điểm quan trọng nhất là hiểu đúng phạm vi và mối quan hệ giữa các giá trị. Trong cách diễn giải thông thường của HotSpot, có thể ước lượng heap đang dùng bằng `totalMemory() - freeMemory()`. Phần `freeMemory()` chỉ là khoảng trống trong heap hiện đã cấp; JVM còn có thể mở rộng heap tới `maxMemory()` nếu cấu hình, collector và hệ điều hành cho phép. Giá trị trả về có thể thay đổi giữa các lần gọi, và các lời gọi riêng lẻ không tạo thành một snapshot nguyên tử.

Bài học này giải thích hợp đồng của ba API, cách tính và hiển thị số liệu an toàn, quan hệ với `-Xms`/`-Xmx`, cách đối chiếu với JMX và GC log, cùng quy trình đọc xu hướng heap để phân biệt allocation pressure, live-set growth và memory leak.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích ý nghĩa của `totalMemory()`, `freeMemory()` và `maxMemory()`.
2. Phân biệt heap capacity hiện tại, khoảng trống trong capacity và khả năng mở rộng heap.
3. Tính used heap ước lượng và headroom từ các giá trị Runtime.
4. Hiểu vì sao các giá trị có thể thay đổi theo thời gian và không phải snapshot nguyên tử.
5. Liên hệ các API với `-Xms`, `-Xmx` và heap ergonomics.
6. Phân biệt heap metrics với RSS, native memory và container memory.
7. Đối chiếu Runtime API với `MemoryMXBean` và `MemoryUsage`.
8. Thu thập số liệu bằng Java code, JMX, `jcmd`, GC log và JFR.
9. Nhận diện các kiểu biến động heap thường gặp.
10. Tránh các kết luận sai khi giám sát hoặc chẩn đoán OutOfMemoryError.

## 1. Runtime và phạm vi của các phương thức bộ nhớ

### 1.1. Lấy Runtime instance

`Runtime` đại diện cho môi trường runtime của ứng dụng Java. Ứng dụng lấy instance hiện tại bằng:

~~~java
Runtime runtime = Runtime.getRuntime();
~~~

Ba phương thức bộ nhớ là:

- `totalMemory()`: tổng lượng bộ nhớ hiện JVM đang dành sẵn cho các object trong heap, theo cách API báo cáo.
- `freeMemory()`: ước lượng lượng bộ nhớ còn trống trong phần heap hiện đã cấp.
- `maxMemory()`: lượng bộ nhớ tối đa mà JVM sẽ cố gắng sử dụng cho heap.

Các giá trị được trả về theo byte dưới kiểu `long`. Khi hiển thị, nên đổi sang MiB hoặc GiB để dễ đọc; khi tính toán, giữ nguyên byte để tránh mất độ chính xác.

### 1.2. Các API này nói về heap

Các phương thức này được dùng để quan sát bộ nhớ phục vụ object allocation trên Java heap. Chúng không báo cáo đầy đủ tổng bộ nhớ process.

Process JVM còn có thể sử dụng:

- Metaspace và class metadata.
- JIT code cache.
- Native thread stacks.
- Direct byte buffers và native buffers.
- Bộ nhớ do JNI hoặc thư viện native cấp phát.
- JVM runtime structures, memory mapping và các vùng khác.

Do đó, không dùng `totalMemory()` hoặc `maxMemory()` để suy ra RSS hay ngân sách memory của container.

### 1.3. Không phải phép đo chính xác mọi object

`freeMemory()` là giá trị ước lượng. Heap có thể chứa garbage chưa được thu gom; vì thế phần used suy ra không đồng nghĩa toàn bộ object đang reachable và cần thiết cho nghiệp vụ.

Một snapshot heap cao có thể là trạng thái bình thường giữa hai lần GC. Để hiểu live set, cần quan sát sau collection phù hợp và theo dõi xu hướng qua nhiều chu kỳ.

## 2. totalMemory() — heap capacity hiện tại

### 2.1. Ý nghĩa

`totalMemory()` trả về tổng lượng bộ nhớ hiện được JVM dành cho heap để phục vụ object allocation. Trong HotSpot, giá trị này thường được diễn giải gần với heap committed capacity hiện tại.

Nó không phải lượng object đang chiếm chỗ. Nó mô tả dung lượng heap hiện đã có thể sử dụng, bao gồm cả phần đang dùng và phần còn trống.

Ví dụ:

- `totalMemory()` = 1.024 MiB.
- `freeMemory()` = 400 MiB.
- Heap đang dùng ước lượng khoảng 624 MiB.

### 2.2. totalMemory() có thể tăng

JVM có thể bắt đầu với heap nhỏ hơn giới hạn tối đa rồi mở rộng khi nhu cầu allocation tăng. Khi đó `totalMemory()` có thể tăng theo thời gian.

Ví dụ minh họa:

| Thời điểm | totalMemory() | freeMemory() | Used ước lượng |
|---|---:|---:|---:|
| T0 | 512 MiB | 300 MiB | 212 MiB |
| T1 | 768 MiB | 250 MiB | 518 MiB |
| T2 | 1.024 MiB | 410 MiB | 614 MiB |

JVM đã tăng capacity giữa các lần lấy mẫu. Đây không tự động là memory leak; ứng dụng có thể đang có tải lớn hơn hoặc heap đang thích nghi với allocation pressure.

### 2.3. totalMemory() có thể giữ nguyên sau GC

Sau collection, used có thể giảm mạnh trong khi total không đổi. JVM có thể giữ capacity để phục vụ allocation tiếp theo thay vì trả ngay phần heap đã commit về hệ điều hành.

Vì vậy, committed/total cao sau GC không tự chứng minh heap đang bị rò rỉ.

### 2.4. totalMemory() không nhất thiết bằng -Xms

`-Xms` cấu hình kích thước heap ban đầu. `totalMemory()` là giá trị tại thời điểm gọi. Sau khi JVM khởi động và vận hành, giá trị có thể thay đổi theo heap policy, collector và runtime.

Không nên dùng `totalMemory()` như một cách đọc trực tiếp giá trị command line `-Xms`.

## 3. freeMemory() — khoảng trống trong heap hiện tại

### 3.1. Ý nghĩa

`freeMemory()` trả về ước lượng lượng heap còn trống để cấp phát object trong phần heap hiện đang được JVM dành sẵn.

Ví dụ:

- `totalMemory()` = 1.024 MiB.
- `freeMemory()` = 256 MiB.
- Heap used ước lượng = 768 MiB.

Khoảng trống này có thể được dùng cho các allocation mới mà không cần mở rộng heap capacity trước, tùy kích thước object và điều kiện allocation.

### 3.2. freeMemory() không phải toàn bộ heap headroom

Nếu `maxMemory()` lớn hơn `totalMemory()`, JVM có thể còn khả năng mở rộng heap. Phần mở rộng tiềm năng đó không được tính trong `freeMemory()`.

Theo mô hình đơn giản:

- Khoảng trống hiện tại: `freeMemory()`.
- Capacity có thể tăng thêm: `maxMemory() - totalMemory()` khi max được xác định và lớn hơn total.
- Tổng headroom lý thuyết tới max: xấp xỉ `maxMemory() - usedEstimate`.

Các phép tính này chỉ là ước lượng. JVM có thể không mở rộng được vì giới hạn hệ điều hành/container, native memory pressure, collector constraints hoặc allocation shape.

### 3.3. freeMemory() có thể tăng sau GC

Khi GC thu hồi object không còn reachable, heap used có thể giảm và free memory có thể tăng.

~~~text
Trước GC:
totalMemory = 1.024 MiB
freeMemory  =   120 MiB
used        ≈   904 MiB

Sau GC:
totalMemory = 1.024 MiB
freeMemory  =   620 MiB
used        ≈   404 MiB
~~~

Đây là ví dụ minh họa. Capacity không đổi, nhưng phần trống tăng do object được thu hồi.

### 3.4. freeMemory() không bảo đảm một allocation cụ thể thành công

Một object lớn, allocation cần vùng liên tục hoặc tình trạng heap đặc thù có thể không được đáp ứng chỉ vì tổng free memory nhìn có vẻ đủ. Collector có thể cần chạy, heap có thể cần mở rộng hoặc allocation có thể thất bại.

Với collector chia heap thành region hoặc có cơ chế allocation riêng, tổng free bytes không mô tả toàn bộ khả năng đáp ứng từng allocation.

### 3.5. Không gọi System.gc() để làm đẹp chỉ số

`System.gc()` chỉ là yêu cầu JVM xem xét thực hiện garbage collection; JVM có thể bỏ qua hoặc xử lý theo cấu hình và collector. Gọi nó trước khi đọc `freeMemory()` không tạo ra một phép đo ổn định, không bảo đảm thu hồi mọi garbage và có thể gây pause hoặc overhead.

Trong monitoring, hãy quan sát GC tự nhiên qua log/JFR thay vì chủ động ép GC để làm chỉ số giảm.

## 4. maxMemory() — giới hạn heap tối đa

### 4.1. Ý nghĩa

`maxMemory()` trả về lượng bộ nhớ tối đa mà JVM sẽ cố gắng sử dụng cho heap. Trong HotSpot, nó thường tương ứng với heap maximum được thiết lập bằng `-Xmx` hoặc được chọn qua ergonomics.

Ví dụ:

~~~bash
java -Xms512m -Xmx2g -jar app.jar
~~~

Trong cấu hình này, heap có initial size 512 MiB và maximum size 2 GiB. `maxMemory()` thường báo xấp xỉ giới hạn 2 GiB, với khác biệt có thể do cách JVM làm tròn, alignment hoặc giới hạn nền tảng.

### 4.2. maxMemory() không phải dung lượng RAM còn trống trên máy

Nếu `maxMemory()` báo 2 GiB, điều đó không có nghĩa máy còn 2 GiB RAM hoặc process được phép dùng tổng cộng 2 GiB.

Đây là giới hạn heap. Process còn cần memory cho metaspace, code cache, thread stack, direct buffer, native library và các vùng khác.

### 4.3. maxMemory() có thể không xác định

Theo hợp đồng API, nếu không có giới hạn tối đa được xác định, `maxMemory()` có thể trả về `-1`.

Khi xử lý kết quả, phải kiểm tra giá trị âm trước khi tính headroom. Không in `-1` như một con số byte hợp lệ và không thực hiện phép trừ trực tiếp rồi hiển thị kết quả âm như dung lượng.

~~~java
long max = Runtime.getRuntime().maxMemory();

if (max < 0) {
    System.out.println("Heap maximum is undefined");
} else {
    System.out.println("Heap maximum is known");
}
~~~

Trong nhiều cấu hình HotSpot hiện đại, max thường được xác định, nhưng code giám sát nên tuân theo contract API.

### 4.4. maxMemory() không bảo đảm JVM có thể dùng hết

Dù max được xác định, process vẫn phải hoạt động trong giới hạn hệ điều hành/container. Nếu native memory tăng hoặc container memory limit quá thấp, process có thể bị kill trước khi Java heap đạt max.

Max là giới hạn runtime sẽ cố gắng tuân thủ, không phải cam kết rằng hệ thống luôn cung cấp đủ RAM vật lý cho toàn bộ heap.

## 5. Quan hệ giữa ba giá trị

### 5.1. Công thức used heap ước lượng

Tại một thời điểm lấy mẫu gần nhau:

\[
\text{usedEstimate} \approx
\text{totalMemory()} - \text{freeMemory()}
\]

Ví dụ:

- total = 1.536 MiB.
- free = 384 MiB.
- used ước lượng = 1.152 MiB.

Cần gọi đây là estimate vì hai phương thức được gọi riêng biệt, trạng thái heap có thể thay đổi giữa hai lần gọi, và free memory là giá trị xấp xỉ.

### 5.2. Khoảng mở rộng heap

Khi max được xác định:

\[
\text{expandableHeadroom} \approx
\max(0,\text{maxMemory()}-\text{totalMemory()})
\]

Đây là phần capacity heap còn có thể tăng theo giới hạn đã báo. Nó không phải phần heap trống hiện tại.

### 5.3. Tổng headroom lý thuyết

Có thể ước lượng:

\[
\text{heapHeadroomEstimate} \approx
\text{maxMemory()}-\text{usedEstimate}
\]

Cách tính này chỉ có ý nghĩa khi max hợp lệ và các giá trị lấy đủ gần nhau. Nó không bảo đảm một object bất kỳ sẽ cấp phát thành công, cũng không tính native/process memory constraints.

### 5.4. Sơ đồ quan hệ

~~~text
Heap maximum (maxMemory)
+---------------------------------------------------+
|                                                   |
|  Capacity hiện tại (totalMemory)                  |
|  +--------------------------------------------+   |
|  | Used estimate                              |   |
|  |--------------------------------------------|   |
|  | Free hiện tại (freeMemory)                 |   |
|  +--------------------------------------------+   |
|                                                   |
|  Phần JVM còn có thể mở rộng heap                  |
|                                                   |
+---------------------------------------------------+
~~~

Sơ đồ là mô hình khái niệm. Nó mô tả quan hệ giữa capacity và giới hạn, không mô tả mọi chi tiết cấp phát page hoặc layout của collector.

### 5.5. Ví dụ bảng tính

Giả sử Runtime API trả về:

| Giá trị | Byte | MiB xấp xỉ |
|---|---:|---:|
| totalMemory() | 1.610.612.736 | 1.536 |
| freeMemory() | 402.653.184 | 384 |
| maxMemory() | 4.294.967.296 | 4.096 |
| used estimate | 1.207.959.552 | 1.152 |
| expandable headroom | 2.684.354.560 | 2.560 |
| total headroom estimate | 3.087.007.744 | 2.944 |

Used estimate = total - free. Expandable headroom = max - total. Tổng headroom estimate = max - used.

Không cộng used, free, total và max như các vùng bộ nhớ độc lập. Chúng là các đại lượng có quan hệ bao hàm.

## 6. Ví dụ Java đọc và hiển thị số liệu

### 6.1. Snapshot cơ bản

~~~java
public final class RuntimeMemorySnapshot {
    private static final long MIB = 1024L * 1024L;

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long total = runtime.totalMemory();
        long free = runtime.freeMemory();
        long max = runtime.maxMemory();

        long usedEstimate = total - free;

        System.out.printf("total: %d MiB%n", total / MIB);
        System.out.printf("free:  %d MiB%n", free / MIB);
        System.out.printf("used:  %d MiB%n", usedEstimate / MIB);

        if (max >= 0) {
            System.out.printf("max:   %d MiB%n", max / MIB);
            System.out.printf(
                "expandable headroom: %d MiB%n",
                Math.max(0L, max - total) / MIB
            );
            System.out.printf(
                "heap headroom estimate: %d MiB%n",
                Math.max(0L, max - usedEstimate) / MIB
            );
        } else {
            System.out.println("max: undefined");
        }
    }
}
~~~

Ví dụ dùng phép chia nguyên để hiển thị MiB. Nếu cần độ chính xác phần thập phân, chuyển sang `double` khi định dạng, nhưng vẫn giữ số byte kiểu `long` trong các phép tính.

### 6.2. Hàm định dạng có xử lý giá trị không xác định

~~~java
private static String formatMiB(long bytes) {
    if (bytes < 0) {
        return "undefined";
    }

    return String.format("%.2f MiB", bytes / (1024.0 * 1024.0));
}
~~~

Không áp dụng hàm format dương cho `maxMemory()` mà chưa kiểm tra `-1`.

### 6.3. Lấy mẫu có timestamp

~~~java
import java.time.Instant;

public final class HeapSampler {
    public static void sample() {
        Runtime runtime = Runtime.getRuntime();

        long total = runtime.totalMemory();
        long free = runtime.freeMemory();
        long max = runtime.maxMemory();
        long used = total - free;

        System.out.printf(
            "%s total=%d free=%d used~=%d max=%d%n",
            Instant.now(),
            total,
            free,
            used,
            max
        );
    }
}
~~~

Timestamp giúp tương quan với GC log, request metrics và JFR. Đối với monitoring liên tục, nên dùng một scheduler có chu kỳ phù hợp và tránh ghi log quá dày.

### 6.4. Vì sao snapshot không nguyên tử?

Ba phương thức được gọi lần lượt. Trong lúc đó:

- Application thread khác có thể cấp phát object.
- GC có thể bắt đầu hoặc hoàn tất.
- JVM có thể mở rộng heap.
- Một số object có thể được thu hồi.

Vì vậy, giá trị total/free/max trong một dòng log là các lần đọc gần nhau, không phải một transaction snapshot. Khi cần số liệu nhất quán hơn cho quản trị, dùng các API quản lý bộ nhớ phù hợp và hiểu rằng chúng cũng phản ánh trạng thái tại thời điểm lấy mẫu.

## 7. Quan hệ với -Xms, -Xmx và heap ergonomics

### 7.1. -Xms

`-Xms` đặt heap size ban đầu. Nó ảnh hưởng điểm khởi đầu và chính sách heap, nhưng không đồng nghĩa `totalMemory()` luôn giữ nguyên ở giá trị đó suốt vòng đời JVM.

Ví dụ:

~~~bash
java -Xms512m -jar app.jar
~~~

JVM có thể bắt đầu với heap capacity gần mức ban đầu rồi mở rộng theo nhu cầu, tùy cấu hình và collector.

### 7.2. -Xmx

`-Xmx` đặt heap maximum:

~~~bash
java -Xmx4g -jar app.jar
~~~

Trong cấu hình HotSpot thông thường, `maxMemory()` sẽ báo xấp xỉ giới hạn này. Nếu ứng dụng tiến sát max và GC không thu hồi đủ object, allocation có thể thất bại với `OutOfMemoryError: Java heap space`.

### 7.3. Heap size cố định

Nếu cấu hình:

~~~bash
java -Xms2g -Xmx2g -jar app.jar
~~~

thì initial và maximum heap bằng nhau. `totalMemory()` có thể ở gần mức đó ngay từ đầu, nhưng residency của page trong RAM vẫn phụ thuộc hệ điều hành và page touching. Không suy ra toàn bộ 2 GiB đã resident chỉ từ giá trị total.

### 7.4. Ergonomics

Nếu không chỉ định `-Xmx`, JVM có thể chọn heap maximum dựa trên tài nguyên máy/container, phiên bản và các flag ergonomics như `-XX:MaxRAMPercentage`.

Hãy kiểm tra cấu hình thực tế:

~~~bash
jcmd PID VM.flags
~~~

Và xem các property/setting lúc khởi động khi cần. Đừng suy ra max chỉ từ tổng RAM của host, nhất là khi ứng dụng chạy trong container.

### 7.5. Không đặt heap max bằng toàn bộ container limit

Container limit áp dụng cho memory của process/cgroup, không chỉ Java heap. Cần để ngân sách cho:

- Metaspace và class metadata.
- JIT code cache.
- Native thread stack.
- Direct buffer và native library.
- GC metadata và runtime structures.
- Agent, profiler, memory mapping và phần headroom vận hành.

Một JVM có thể bị container OOMKilled trước khi heap đạt `maxMemory()` nếu các vùng khác làm tổng memory vượt giới hạn.

## 8. Đối chiếu với MemoryMXBean và MemoryUsage

### 8.1. Vì sao cần JMX?

Runtime API phù hợp cho ví dụ đơn giản hoặc diagnostic nhanh. JMX cung cấp cách quan sát chuẩn hóa hơn và thêm các trường như init, committed, max.

Ví dụ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class HeapUsageMXBean {
    public static void main(String[] args) {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage usage = bean.getHeapMemoryUsage();

        print("init", usage.getInit());
        print("used", usage.getUsed());
        print("committed", usage.getCommitted());
        print("max", usage.getMax());
    }

    private static void print(String name, long bytes) {
        if (bytes < 0) {
            System.out.println(name + "=undefined");
            return;
        }

        System.out.printf(
            "%s=%.2f MiB%n",
            name,
            bytes / (1024.0 * 1024.0)
        );
    }
}
~~~

### 8.2. MemoryUsage fields

| Field | Ý nghĩa |
|---|---|
| `init` | Mức ban đầu JVM yêu cầu hoặc sử dụng; có thể không xác định |
| `used` | Lượng memory đang được báo là dùng tại thời điểm lấy mẫu |
| `committed` | Lượng memory đã committed để JVM sử dụng |
| `max` | Giới hạn tối đa; `-1` nếu không xác định |

Trong HotSpot, `Runtime.totalMemory()` thường gần với `MemoryUsage.getCommitted()` của heap; `Runtime.maxMemory()` thường gần với `MemoryUsage.getMax()`. Đây là cách đối chiếu thực tế phổ biến, không nên coi là cam kết rằng mọi vendor/JDK/pool phải có giá trị hoàn toàn giống nhau.

### 8.3. MemoryPoolMXBean

JMX cũng cho phép xem từng pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    var usage = pool.getUsage();

    System.out.printf(
        "%s used=%d committed=%d max=%d%n",
        pool.getName(),
        usage.getUsed(),
        usage.getCommitted(),
        usage.getMax()
    );
}
~~~

Tên và số lượng pool phụ thuộc collector. Không hard-code một tập tên pool rồi giả định nó đúng cho Serial, Parallel, G1, ZGC và Shenandoah.

### 8.4. Heap usage và non-heap usage

`MemoryMXBean.getHeapMemoryUsage()` báo heap. `getNonHeapMemoryUsage()` báo các non-heap memory pool được JVM quản lý, chẳng hạn Metaspace và một số vùng runtime khác.

Non-heap không bao gồm đầy đủ mọi native allocation, direct buffer hoặc OS memory. Vì vậy, ngay cả tổng heap + non-heap JMX cũng không bằng tổng process RSS trong mọi trường hợp.

## 9. Theo dõi số liệu bằng công cụ JVM

### 9.1. jcmd

Lấy thông tin heap:

~~~bash
jcmd PID GC.heap_info
~~~

Lệnh này hiển thị thông tin heap phụ thuộc collector và JDK. Dùng để đối chiếu Runtime API và JMX tại cùng thời điểm gần nhau.

Xem flags hiệu lực:

~~~bash
jcmd PID VM.flags
~~~

### 9.2. jstat

Có thể lấy mẫu thống kê GC:

~~~bash
jstat -gcutil PID 1000 10
~~~

Ví dụ lấy 10 mẫu, mỗi giây một lần. Các cột và pool phụ thuộc phiên bản JDK. jstat hữu ích cho xu hướng, nhưng không giải thích object nào giữ heap.

### 9.3. Unified GC logging

Trên JDK 9 trở lên:

~~~bash
-Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags
~~~

GC log giúp đối chiếu:

- Heap trước/sau collection.
- Pause duration.
- Young/full/mixed collection hoặc phase riêng của collector.
- Heap occupancy.
- Lý do collection.
- Tần suất GC và xu hướng sau collection.

Không dùng một lần đọc Runtime API thay thế log theo thời gian.

### 9.4. JFR

Có thể ghi JFR trong khoảng điều tra:

~~~bash
jcmd PID JFR.start name=heap-observe settings=profile duration=60s filename=heap-observe.jfr
jfr summary heap-observe.jfr
~~~

JFR có thể cung cấp GC event, heap summary, allocation event, CPU và thread activity tùy JDK/recording configuration. Nó giúp liên hệ heap fluctuation với allocation và workload.

### 9.5. Heap dump

Khi used sau GC tăng dần qua nhiều chu kỳ, heap dump giúp tìm object giữ heap:

- Dominator tree và retained size.
- Path to GC roots.
- Cache, queue hoặc static collection tăng không giới hạn.
- Session, listener hoặc task result bị giữ.
- Class có nhiều instance bất thường.

Runtime API chỉ cho biết số tổng hợp; heap dump giải thích object graph và nguyên nhân reachability.

### 9.6. OS và container metrics

Theo dõi RSS/working set, cgroup memory current/limit, CPU quota và throttling. Các số liệu này cần thiết vì Java heap chỉ là một phần memory của process.

Nếu heap metrics ổn định nhưng RSS tăng, điều tra direct buffer, native allocation, thread stack, metaspace, code cache và memory mapping.

## 10. Đọc xu hướng và phân biệt các tình huống

### 10.1. Used tăng, total giữ nguyên

Ví dụ:

| Thời điểm | Total | Free | Used ước lượng |
|---|---:|---:|---:|
| T0 | 2 GiB | 1,2 GiB | 0,8 GiB |
| T1 | 2 GiB | 800 MiB | 1,2 GiB |
| T2 | 2 GiB | 400 MiB | 1,6 GiB |

Ứng dụng đang sử dụng thêm phần heap đã committed. Chưa thể kết luận leak. Cần chờ quan sát GC và xem used sau collection.

### 10.2. Used giảm sau GC

Nếu free tăng và used estimate giảm sau collection, GC đã thu hồi một lượng object. Nếu total giữ nguyên, JVM có thể đang giữ capacity cho allocation tiếp theo.

Đây là hành vi phổ biến và không tự nó cho thấy heap sizing sai.

### 10.3. Total tăng, max giữ nguyên

JVM đã mở rộng heap capacity trong giới hạn tối đa. Đây có thể là phản ứng bình thường trước allocation pressure.

Theo dõi xem total tiếp tục tiến sát max hay ổn định sau khi workload giảm. Đối chiếu container memory để bảo đảm còn ngân sách.

### 10.4. Post-GC used tăng qua nhiều chu kỳ

Đây là tín hiệu cần điều tra retention. Nếu workload tương đương nhưng baseline sau GC tăng dần, object có thể đang được giữ bởi cache, queue, session, static field hoặc một reference path không mong muốn.

Dùng heap dump và path to GC roots để xác định object giữ heap. Đổi collector không giải quyết object còn reachable.

### 10.5. Free thấp nhưng total còn xa max

JVM còn có thể mở rộng heap. Free thấp chỉ nói phần capacity hiện tại gần đầy, không có nghĩa max đã chạm.

Tuy vậy, việc mở rộng phụ thuộc cấu hình, collector và tài nguyên OS/container. Nếu process đã sát memory limit, JVM có thể không mở rộng thành công.

### 10.6. Heap thấp nhưng process memory cao

Nếu total/used/max thấp nhưng RSS hoặc container memory cao, hướng điều tra chuyển sang native memory và non-heap. Kiểm tra direct buffers, thread count, stack size, metaspace, code cache, JNI và thư viện native.

Không tăng heap max khi vấn đề đang nằm ngoài heap.

## 11. Ví dụ chẩn đoán thực tế

### 11.1. Ứng dụng tăng tải theo giờ

Số liệu cho thấy used tăng trong giờ cao điểm, total tăng theo và max ổn định. Sau giờ cao điểm, GC thu hồi nhiều object và used giảm, nhưng total vẫn cao.

Diễn giải:

- JVM đã mở rộng capacity để phục vụ tải.
- Object tạm đã được thu hồi.
- Heap committed có thể được giữ lại.
- Chưa có bằng chứng memory leak chỉ từ việc total không giảm.

Cần xem post-GC baseline và RSS trước khi thay heap sizing.

### 11.2. Cache tăng không giới hạn

Số liệu used sau GC tăng qua nhiều giờ dù request rate và dữ liệu đầu vào tương đối ổn định. Free giảm dần và total tiến gần max.

Hướng xử lý:

1. Thu GC log để xác định baseline sau collection.
2. Lấy heap dump tại thời điểm phù hợp.
3. Tìm dominator có retained size lớn.
4. Kiểm tra cache eviction, key cardinality và TTL.
5. Sửa retention policy rồi đo lại.

### 11.3. Allocation churn cao

Used tăng nhanh giữa các lần GC rồi giảm mạnh sau collection. Post-GC baseline ổn định nhưng GC xảy ra thường xuyên.

Đây có thể là allocation churn thay vì leak. Dùng JFR allocation profiling để tìm class/method tạo nhiều object. Giảm allocation không cần thiết nếu số liệu cho thấy chi phí CPU/GC đáng kể.

### 11.4. Container bị OOMKilled

Runtime API báo heap used còn thấp hơn max đáng kể, nhưng process bị kill. Điều này có thể xảy ra khi native memory, direct buffers, thread stacks hoặc các vùng khác làm cgroup memory vượt limit.

Đối chiếu heap, RSS, NMT, direct buffer pool, số thread và container memory. Không coi maxMemory là ngân sách toàn process.

## 12. Xây dựng metric và cảnh báo

### 12.1. Các metric nên ghi nhận

| Metric | Nguồn | Ý nghĩa |
|---|---|---|
| Heap total/committed | Runtime/JMX | Capacity hiện có |
| Heap free | Runtime | Khoảng trống trong capacity hiện tại |
| Heap used estimate | total - free | Ước lượng phần đang dùng |
| Heap max | Runtime/JMX | Giới hạn heap |
| Post-GC used | GC log/JFR/JMX | Gần đúng xu hướng live set |
| GC pause/count | GC log/JFR | Chi phí và tần suất collection |
| Allocation rate | JFR/profiler | Tốc độ tạo object |
| RSS/working set | OS | Page process đang resident |
| Container memory | cgroup/container runtime | Mức dùng so với limit |

Ghi rõ nguồn, đơn vị và timestamp. Nếu scrape các metric từ nguồn khác nhau, chúng có thể không cùng thời điểm.

### 12.2. Cảnh báo theo xu hướng

Không dùng một ngưỡng free memory tuyệt đối cho mọi ứng dụng. Có thể cảnh báo khi:

- Used tiến sát max trong một khoảng thời gian.
- Total tăng liên tục và tiến sát max.
- Post-GC baseline tăng bền vững.
- Full GC lặp lại hoặc allocation failure xuất hiện.
- GC pause p99 vượt mục tiêu.
- RSS/container memory tiến sát limit.

Ngưỡng phải được xác định từ workload, SLA, collector và memory budget.

### 12.3. Tránh cảnh báo giả

Một lần free memory thấp có thể chỉ là thời điểm ngay trước GC. Một lần total tăng có thể là heap growth bình thường. Dùng nhiều mẫu, GC events và post-GC baseline để xác định xu hướng.

## 13. Những nhầm lẫn cần tránh

1. **Cho rằng totalMemory() là heap used.** Đây là capacity hiện tại, không phải lượng object đang chiếm.
2. **Cho rằng freeMemory() là toàn bộ phần heap còn có thể mở rộng.** Nó chỉ ước lượng phần trống trong capacity hiện tại.
3. **Cho rằng maxMemory() là RAM vật lý còn trống.** Đây là giới hạn heap mà JVM sẽ cố gắng sử dụng.
4. **Cho rằng totalMemory() luôn bằng -Xms.** Heap capacity có thể thay đổi sau startup.
5. **Cho rằng maxMemory() luôn bằng đúng chuỗi -Xmx.** Giá trị có thể chịu ảnh hưởng alignment, ergonomics và implementation.
6. **Cho rằng maxMemory() không bao giờ âm.** API có thể trả -1 nếu max không xác định.
7. **Cho rằng total/free/max là một snapshot nguyên tử.** Các method được gọi riêng và heap có thể thay đổi giữa các lần đọc.
8. **Cho rằng total - free là số object còn reachable chính xác.** Đây là used estimate; garbage chưa thu gom có thể vẫn nằm trong đó.
9. **Cho rằng free thấp luôn dẫn tới OutOfMemoryError.** JVM có thể GC hoặc mở rộng heap nếu còn khả năng.
10. **Cho rằng free cao bảo đảm mọi allocation thành công.** Kích thước object, layout heap và điều kiện runtime vẫn có thể ảnh hưởng.
11. **Cho rằng gọi System.gc() sẽ luôn tăng freeMemory.** Đây chỉ là yêu cầu, không phải bảo đảm.
12. **Cho rằng GC phải làm totalMemory giảm.** JVM có thể giữ capacity sau collection.
13. **Cho rằng maxMemory giới hạn toàn bộ process memory.** Native memory và non-heap có ngân sách riêng.
14. **Cho rằng heap chưa đạt max thì container không thể OOM.** Cgroup tính cả những vùng ngoài Java heap.
15. **Cho rằng Runtime API thay thế được JMX và GC log.** Các nguồn bổ sung cung cấp pool, phase và xu hướng chi tiết hơn.
16. **Cho rằng một snapshot used cao chứng minh leak.** Cần so sánh post-GC baseline qua nhiều chu kỳ và xem object retention.
17. **Cho rằng used giảm sau GC chứng minh ứng dụng không leak.** Một leak vẫn có thể tồn tại trong baseline còn lại và tăng dần.
18. **Cho rằng đổi collector sửa được object retention.** Collector không thể thu hồi object còn reachable.
19. **Cho rằng các đơn vị MB và MiB giống nhau.** 1 MiB = 1.048.576 byte; 1 MB = 1.000.000 byte.
20. **Cho rằng có thể dùng int để giữ byte count.** Heap lớn có thể vượt giới hạn int; dùng long.

## 14. Checklist sử dụng Runtime memory API

- [ ] Lấy một Runtime instance bằng `Runtime.getRuntime()`.
- [ ] Đọc total, free và max theo byte kiểu long.
- [ ] Tính used estimate bằng total - free.
- [ ] Kiểm tra max < 0 trước khi tính headroom.
- [ ] Ghi timestamp và đơn vị nhất quán.
- [ ] Không xem các lần đọc là snapshot nguyên tử.
- [ ] Không gọi System.gc() chỉ để làm đẹp số liệu.
- [ ] Đối chiếu với MemoryMXBean/MemoryUsage khi cần.
- [ ] Bật GC logging để xem xu hướng trước/sau collection.
- [ ] Dùng JFR khi cần tìm allocation churn.
- [ ] Dùng heap dump khi post-GC baseline tăng và cần tìm object retention.
- [ ] Theo dõi RSS/container memory để phát hiện native memory pressure.
- [ ] Không đặt heap max bằng toàn bộ container memory.
- [ ] Chọn alert dựa trên xu hướng và SLA, không chỉ một snapshot.

## Kết luận

`Runtime.totalMemory()` báo capacity heap hiện tại; `Runtime.freeMemory()` ước lượng khoảng trống trong capacity đó; `Runtime.maxMemory()` báo giới hạn heap tối đa mà JVM sẽ cố gắng sử dụng. Có thể ước lượng used bằng total trừ free, và ước lượng khả năng mở rộng bằng max trừ total khi max được xác định.

Các số liệu này thay đổi theo workload, GC và heap ergonomics. Chúng không phải snapshot nguyên tử, không mô tả chính xác object còn reachable và không đại diện cho toàn bộ RAM của process. `-Xms` ảnh hưởng heap size ban đầu; `-Xmx` đặt giới hạn heap, nhưng native memory và container budget vẫn phải được tính riêng.

Trong vận hành, hãy ghi total/free/max cùng timestamp, đối chiếu với JMX, GC log và JFR, rồi quan sát post-GC baseline qua nhiều chu kỳ. Nếu baseline tăng, dùng heap dump để tìm object retention; nếu heap ổn định nhưng RSS tăng, điều tra native memory. Đọc đúng ba phương thức này giúp phân biệt heap capacity, allocation pressure và giới hạn bộ nhớ trước khi quyết định tuning.
