# Used, committed, reserved và cách đọc số liệu heap

Khi quan sát bộ nhớ JVM, ba con số `used`, `committed` và `reserved` mô tả ba trạng thái khác nhau của vùng nhớ. `used` cho biết phần heap đang được sử dụng; `committed` cho biết phần heap JVM đã cam kết để có thể dùng; `reserved` thường chỉ vùng địa chỉ ảo JVM dành trước cho heap. Ba giá trị này không thể cộng với nhau như ba khoản bộ nhớ độc lập.

Sự khác biệt này rất quan trọng khi đọc dashboard, GC log, JMX, Native Memory Tracking (NMT) hoặc số liệu của hệ điều hành. Một heap có thể đang dùng ít bộ nhớ nhưng đã commit nhiều hơn để sẵn sàng cấp phát. JVM cũng có thể reserve một vùng địa chỉ lớn mà chưa commit toàn bộ. Ngược lại, process có thể dùng nhiều RAM hơn heap committed vì còn metaspace, code cache, native thread stack, direct buffer, thư viện native và các cấu trúc runtime khác.

Bài học này giải thích ý nghĩa của từng đại lượng, cách chúng liên hệ với `-Xms` và `-Xmx`, cách lấy số liệu từ Java API và công cụ vận hành, cùng quy trình phân tích khi heap usage, committed memory hoặc RSS tăng bất thường.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt used, committed, reserved, max và free trong ngữ cảnh heap.
2. Giải thích vì sao committed có thể lớn hơn used và reserved có thể lớn hơn committed.
3. Đọc đúng `MemoryUsage` và các phương thức của `Runtime`.
4. Phân biệt heap metrics với RSS, virtual size và container memory.
5. Hiểu quan hệ giữa `-Xms`, `-Xmx`, heap growth và committed memory.
6. Biết vì sao `-Xmx` không phải giới hạn tổng bộ nhớ process.
7. Thu thập số liệu bằng JMX, `jcmd`, `jstat`, GC log, JFR và NMT.
8. Nhận diện các kiểu tăng bộ nhớ khác nhau: live set tăng, allocation churn, heap committed tăng và native memory tăng.
9. Tránh cộng trùng số liệu hoặc kết luận memory leak từ một snapshot.
10. Xây dựng quy trình theo dõi heap headroom và chẩn đoán OOME.

## 1. Mô hình vùng nhớ: reserved, committed và used

### 1.1. Nhìn heap như một vùng địa chỉ có nhiều trạng thái

Để hiểu các con số, hãy hình dung JVM dành trước một vùng địa chỉ ảo cho heap. Trong vùng đó, một phần đã được committed để JVM sử dụng. Trong phần committed, một phần hiện đang chứa object hoặc dữ liệu heap được tính là đang dùng.

~~~text
Vùng địa chỉ heap được reserve
+------------------------------------------------------+
|                                                      |
|  Vùng đã committed                                  |
|  +----------------------------------------------+    |
|  | Used: object và dữ liệu heap đang sử dụng    |    |
|  |----------------------------------------------|    |
|  | Free trong phần committed                    |    |
|  +----------------------------------------------+    |
|                                                      |
|  Reserved nhưng chưa committed                       |
|                                                      |
+------------------------------------------------------+
~~~

Sơ đồ là mô hình khái niệm. Cách JVM và hệ điều hành quản lý page, backing store, vùng heap và collector-specific layout có thể khác nhau.

Ba quan hệ thường gặp là:

- `used <= committed` — phần đang dùng nằm trong phần đã committed.
- `committed <= reserved` — phần committed thường nằm trong vùng địa chỉ đã reserve.
- `committed <= max` — khi JVM xác định được max, committed thường không vượt giới hạn heap đó.

Đây là cách diễn giải heap trong HotSpot phổ biến. Một số API hoặc công cụ không hiển thị reserved, và giá trị max có thể không xác định.

### 1.2. Used — phần heap đang sử dụng

`used` là lượng bộ nhớ heap hiện được báo là đang sử dụng. Phần lớn tương ứng với object còn được heap quản lý, nhưng không nên xem đây là phép đo chính xác tổng kích thước payload nghiệp vụ.

Used có thể bao gồm object đã trở thành garbage nhưng chưa được GC thu hồi. Vì thế, một snapshot `used` cao không chứng minh tất cả object đó còn reachable lâu dài.

Ví dụ:

- Ứng dụng tạo nhiều object tạm trong một request.
- Những object này đã không còn được dùng.
- GC chưa chạy hoặc chưa thu gom vùng chứa chúng.
- Heap `used` vẫn cao cho tới khi collection xảy ra.

Để đánh giá retained live data, hãy so sánh used sau các collection phù hợp, GC log, heap dump và xu hướng qua nhiều chu kỳ.

### 1.3. Committed — phần JVM đã cam kết để dùng

`committed` là lượng bộ nhớ JVM đã cam kết để heap có thể sử dụng. JVM có thể cấp phát object trong phần committed mà không cần mở rộng heap trước.

Committed thường lớn hơn used vì heap cần có khoảng trống để phục vụ allocation tiếp theo. Khi heap tăng tải, JVM có thể commit thêm vùng nhớ; khi workload giảm, một số collector/JVM có thể uncommit một phần theo chính sách và phiên bản.

Committed không đồng nghĩa toàn bộ số byte đã trở thành RAM resident trong working set của process. Việc hệ điều hành cấp backing, commit page và đưa page vào RAM phụ thuộc nền tảng, cách ánh xạ bộ nhớ, page fault và chính sách runtime.

### 1.4. Reserved — vùng địa chỉ ảo dành trước

`reserved` thường chỉ vùng địa chỉ ảo mà JVM dành trước cho một cấu trúc bộ nhớ. Với heap, HotSpot có thể reserve một khoảng địa chỉ để có không gian mở rộng heap tới giới hạn dự kiến.

Reserve địa chỉ ảo không có nghĩa toàn bộ vùng đó đang chiếm lượng RAM vật lý tương ứng. Một phần vùng reserve có thể chưa được commit hoặc chưa được chạm tới.

Reserved là thuật ngữ thường thấy trong báo cáo nội bộ JVM, NMT hoặc công cụ hệ điều hành. API `MemoryUsage` chuẩn không có field `reserved`; nó cung cấp `init`, `used`, `committed` và `max`.

### 1.5. Max — giới hạn heap JVM có thể dùng

`max` là mức tối đa mà heap được phép đạt theo cấu hình/ergonomics của JVM. Trong HotSpot, `-Xmx` thường đặt giới hạn này.

`max` có thể không xác định trong một số memory pool/API; JMX biểu diễn trường hợp đó bằng `-1`. Không nên diễn giải `-1` là heap không giới hạn.

### 1.6. Free — khoảng trống bên trong committed heap

`free` trong `Runtime.freeMemory()` là ước lượng lượng heap còn trống trong phần heap hiện đã cấp cho JVM. Có thể ước lượng:

\[
\text{used} \approx \text{committed} - \text{free}
\]

Đây là quan hệ gần đúng từ các số liệu Runtime. Free không phải toàn bộ phần heap còn có thể tăng tới `max`. Khoảng có thể mở rộng thêm, theo mô hình đơn giản, xấp xỉ `max - committed` nếu max được xác định.

Free cũng không bảo đảm mọi allocation đều thành công ngay lập tức. Allocation còn phụ thuộc kích thước object, khả năng thu gom, cấu trúc heap, giới hạn vùng và các điều kiện runtime khác.

## 2. Quan hệ giữa các đại lượng

### 2.1. Ví dụ số liệu heap

Giả sử một JVM đang báo:

| Đại lượng | Giá trị minh họa |
|---|---:|
| Reserved heap address space | 4 GiB |
| Committed heap | 2 GiB |
| Used heap | 1,2 GiB |
| Max heap | 4 GiB |

Diễn giải:

- 4 GiB là vùng địa chỉ ảo heap được dành trước theo ví dụ.
- 2 GiB đã committed và có thể được JVM dùng cho heap.
- 1,2 GiB đang được báo là used.
- Khoảng trống trong committed heap xấp xỉ 0,8 GiB.
- Còn khoảng 2 GiB giữa committed và max mà JVM có thể commit thêm nếu cần và nếu hệ thống cho phép.

Không cộng `4 + 2 + 1.2` GiB. Phần committed nằm trong vùng reserved; used nằm trong committed. Đây là các lớp mô tả lồng nhau, không phải ba vùng độc lập.

### 2.2. Khi used tăng nhưng committed không đổi

Heap đã có đủ phần committed để phục vụ allocation mới. Object được tạo trong vùng đó làm used tăng. Nếu chưa chạm ngưỡng cần mở rộng, committed có thể giữ nguyên.

~~~text
Thời điểm A: committed 2 GiB, used 0.8 GiB
Thời điểm B: committed 2 GiB, used 1.4 GiB
~~~

Đây là diễn biến bình thường khi workload tăng trong phần heap đã commit.

### 2.3. Khi used và committed cùng tăng

Khi used tiến gần phần committed có thể sử dụng, JVM có thể mở rộng heap bằng cách commit thêm vùng nhớ, miễn là chưa chạm max và hệ thống cho phép.

~~~text
Trước: committed 2 GiB, used 1.8 GiB
Sau:   committed 2.5 GiB, used 2.1 GiB
~~~

Committed tăng không tự chứng minh leak. Có thể ứng dụng đang xử lý nhiều request hơn hoặc JVM đang thích nghi với allocation pressure.

### 2.4. Khi used giảm nhưng committed giữ nguyên

Sau GC, nhiều object không còn reachable được thu hồi. Used giảm, nhưng JVM có thể giữ phần committed để phục vụ allocation tiếp theo.

~~~text
Trước GC: committed 2 GiB, used 1.7 GiB
Sau GC:   committed 2 GiB, used 0.9 GiB
~~~

Điều này thường là bình thường. Không cần giả định JVM phải trả toàn bộ committed memory cho hệ điều hành sau mỗi collection.

### 2.5. Khi committed giảm

Một số collector và phiên bản JVM có thể uncommit vùng heap không còn cần thiết theo chính sách. Khi đó committed có thể giảm, trong khi reserved address space vẫn giữ nguyên.

Khả năng và thời điểm uncommit phụ thuộc collector, cấu hình, JDK và nền tảng. Không phải collector nào cũng co heap giống nhau hoặc trả page về hệ điều hành ngay khi used giảm.

## 3. Các API Java để đọc heap

### 3.1. Runtime

`Runtime` cung cấp các phương thức đơn giản:

- `totalMemory()`: tổng lượng heap hiện JVM đã cấp/committed theo cách API báo.
- `freeMemory()`: ước lượng phần heap trống trong lượng heap đã cấp.
- `maxMemory()`: mức heap tối đa JVM có thể dùng.

Ví dụ:

~~~java
public final class HeapSnapshot {
    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();

        long used = runtime.totalMemory() - runtime.freeMemory();
        long committed = runtime.totalMemory();
        long max = runtime.maxMemory();

        System.out.printf(
            "used=%.2f MiB, committed=%.2f MiB, max=%.2f MiB%n",
            toMiB(used),
            toMiB(committed),
            toMiB(max)
        );
    }

    private static double toMiB(long bytes) {
        return bytes / (1024.0 * 1024.0);
    }
}
~~~

`used` được tính từ hiệu `totalMemory() - freeMemory()` nên chỉ là ước lượng theo hai lần đọc. Các giá trị có thể thay đổi ngay sau khi được lấy.

### 3.2. MemoryMXBean và MemoryUsage

JMX cung cấp `MemoryMXBean` để lấy heap usage:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class JmxHeapSnapshot {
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

        double mib = bytes / (1024.0 * 1024.0);
        System.out.printf("%s=%.2f MiB%n", name, mib);
    }
}
~~~

`MemoryUsage` mô tả:

| Field | Ý nghĩa |
|---|---|
| `init` | Mức bộ nhớ ban đầu JVM yêu cầu hoặc sử dụng làm khởi điểm; có thể không xác định |
| `used` | Lượng bộ nhớ đang dùng tại thời điểm lấy mẫu |
| `committed` | Lượng bộ nhớ đã committed để JVM sử dụng |
| `max` | Mức tối đa; `-1` nếu không xác định |

Các giá trị được lấy tại một thời điểm và không phải snapshot giao dịch bất biến. `max` không phải lúc nào cũng bằng `-Xmx` trong mọi pool hoặc mọi API.

### 3.3. MemoryPoolMXBean

Heap có thể được chia thành nhiều memory pool, ví dụ Eden, Survivor và Old Generation ở collector generational. `MemoryPoolMXBean` cho phép quan sát từng pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

public final class PoolUsage {
    public static void main(String[] args) {
        for (MemoryPoolMXBean pool :
                ManagementFactory.getMemoryPoolMXBeans()) {
            MemoryUsage usage = pool.getUsage();

            System.out.printf(
                "%s: used=%d, committed=%d, max=%d%n",
                pool.getName(),
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax()
            );
        }
    }
}
~~~

Tên pool và số pool phụ thuộc collector/JDK. G1, Serial, Parallel, ZGC và các collector khác có cách tổ chức, hiển thị pool khác nhau.

Không nên hard-code tên pool để làm logic nghiệp vụ. Hãy xem tên pool từ JVM thực tế và xử lý trường hợp `max` không xác định.

### 3.4. Heap và non-heap trong MemoryMXBean

`MemoryMXBean.getHeapMemoryUsage()` và `getNonHeapMemoryUsage()` là hai nhóm khác nhau.

Non-heap usage có thể bao gồm các vùng như Metaspace và Compressed Class Space, cùng các pool runtime khác được JVM báo cáo. Code cache thường cũng được quan sát qua memory pool tương ứng.

Direct buffer, native thread stack và nhiều native allocation khác không được gộp đầy đủ vào non-heap usage. Vì vậy, `heap + non-heap` không phải tổng bộ nhớ process.

## 4. Heap reserved khác gì RAM và virtual memory của hệ điều hành?

### 4.1. Virtual address space

Process có một không gian địa chỉ ảo. JVM có thể reserve một vùng địa chỉ liên tục hoặc nhiều vùng cho heap và các cấu trúc runtime khác.

Reserve địa chỉ giúp JVM quản lý layout và mở rộng vùng nhớ theo chính sách. Nó không có nghĩa toàn bộ địa chỉ đó đang được ánh xạ tới RAM vật lý.

### 4.2. Commit và backing

Khi một vùng được committed, JVM/OS bảo đảm vùng đó có backing theo semantics của nền tảng và cách triển khai. Trên một số hệ điều hành, commit liên quan tới cam kết backing store; trên nền tảng khác, chi tiết page mapping và allocation khác nhau.

Do đó, không nên diễn giải committed là "đã nằm hết trong RAM". Một page committed có thể chưa resident cho tới khi được chạm tới; OS có thể paging hoặc reclaim theo chính sách.

### 4.3. RSS và working set

RSS (Resident Set Size) thường biểu diễn lượng page của process đang resident trong RAM tại thời điểm đo. Trên Windows, các metric như Working Set và Private Bytes có ý nghĩa khác nhau; cần đọc đúng định nghĩa của công cụ.

RSS không bằng heap used và cũng không nhất thiết bằng heap committed. Process còn chứa:

- Java heap pages.
- Metaspace và class metadata.
- JIT code cache.
- Native thread stacks.
- Direct byte buffers và native buffers.
- JVM runtime structures.
- Thư viện native và mapping khác.
- Các page được chia sẻ hoặc ánh xạ từ file.

### 4.4. Container memory

Trong container, memory limit thường áp dụng cho tổng memory được tính vào cgroup, không chỉ Java heap. Heap có thể chỉ là một phần của ngân sách.

Một process có thể OOMKilled bởi container dù Java heap chưa đạt `-Xmx`, vì native memory, direct buffer, thread stack hoặc page cache thuộc phạm vi tính của container.

Hãy đối chiếu heap metrics với cgroup memory usage/limit và process RSS. Không dùng riêng `-Xmx` để đặt container limit.

### 4.5. Sơ đồ các lớp bộ nhớ

~~~text
Container / process memory budget
+--------------------------------------------------------+
| Java heap                                              |
| +---------------------+                                |
| | Reserved address   |                                |
| | +-----------------+ |                                |
| | | Committed       | |                                |
| | | +-------------+ | |                                |
| | | | Used        | | |                                |
| | | +-------------+ | |                                |
| | +-----------------+ |                                |
| +---------------------+                                |
|                                                        |
| Metaspace / class metadata                             |
| JIT code cache                                         |
| Native thread stacks                                   |
| Direct and native buffers                              |
| JVM and native library structures                      |
| Other mapped/resident pages                            |
+--------------------------------------------------------+
~~~

Sơ đồ thể hiện quan hệ khái niệm; không phải mọi nhóm đều có cùng kiểu reserve/commit hoặc được đo bởi cùng công cụ.

## 5. Quan hệ với -Xms, -Xmx và ergonomics

### 5.1. -Xms — heap size ban đầu

`-Xms` đặt kích thước heap ban đầu. JVM dùng giá trị này làm mức khởi đầu cho heap; cách commit thực tế và khả năng co giãn còn phụ thuộc collector và implementation.

Ví dụ:

~~~bash
java -Xms512m -jar app.jar
~~~

Điều này không có nghĩa process chỉ dùng 512 MiB tổng cộng. Đây là cấu hình heap ban đầu; native memory và các vùng khác được tính riêng.

### 5.2. -Xmx — heap maximum

`-Xmx` đặt mức heap tối đa:

~~~bash
java -Xmx2g -jar app.jar
~~~

Heap có thể bắt đầu nhỏ hơn và tăng dần tới max theo nhu cầu. Khi heap chạm giới hạn và không thể thu hồi đủ dung lượng, allocation có thể thất bại và JVM ném `OutOfMemoryError: Java heap space`.

`-Xmx` không giới hạn Metaspace, code cache, native stack, direct buffer hoặc toàn bộ process RSS.

### 5.3. Khi -Xms bằng -Xmx

Cấu hình:

~~~bash
java -Xms2g -Xmx2g -jar app.jar
~~~

đặt initial và maximum heap bằng nhau. Điều này thường giảm hoặc loại bỏ nhu cầu mở rộng heap capacity trong quá trình chạy, nhưng không đảm bảo toàn bộ 2 GiB đã trở thành resident RAM ngay lập tức.

Nếu cần chạm page sớm để giảm page fault trong workload, HotSpot có `-XX:+AlwaysPreTouch` trên các nền tảng hỗ trợ. Flag này có thể làm thời gian startup và mức sử dụng RAM ban đầu tăng; chỉ dùng khi đã đo lợi ích.

### 5.4. Ergonomics và giới hạn môi trường

Nếu không chỉ định `-Xmx`, HotSpot có thể chọn heap max dựa trên tài nguyên nhận diện, ergonomics và các flag như `-XX:MaxRAMPercentage`.

Trong môi trường container, hỗ trợ nhận diện container memory của HotSpot và cấu hình JDK ảnh hưởng cách JVM tính giới hạn. Hãy kiểm tra flags hiệu lực và log khởi động; không suy ra heap max từ tổng RAM của host.

### 5.5. Sizing heap không phải sizing process

Một ngân sách process/container cần tính ít nhất:

- Heap max và heap committed dự kiến.
- Metaspace và class metadata.
- Code cache.
- Native thread stack theo số platform/carrier thread và cấu hình stack.
- Direct buffer và native allocation của thư viện.
- GC/runtime structures.
- Phần headroom cho OS, agent, profiler và biến động workload.

Không có một tỷ lệ cộng cố định phù hợp mọi ứng dụng. Đo process thực tế dưới workload đại diện và giữ headroom cho peak.

## 6. Đọc số liệu từ các công cụ JVM

### 6.1. jcmd PID GC.heap_info

Lệnh:

~~~bash
jcmd PID GC.heap_info
~~~

cung cấp thông tin heap tại thời điểm lấy mẫu. Nội dung phụ thuộc collector và JDK; có thể hiển thị heap capacity, used, region hoặc generation details.

Dùng lệnh này để đối chiếu với JMX và GC log. Đừng giả định format hoặc field giống nhau trên mọi phiên bản.

### 6.2. jstat

Ví dụ lấy thống kê GC theo chu kỳ:

~~~bash
jstat -gc PID 1000 10
jstat -gcutil PID 1000 10
~~~

Các lệnh lấy mẫu theo chu kỳ, hữu ích để quan sát occupancy và bộ đếm collection. `jstat` là công cụ lấy mẫu; nó không giải thích object nào đang giữ heap và không thay thế GC log/JFR.

### 6.3. Unified GC logging

Có thể bật log:

~~~bash
-Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags
~~~

GC log giúp theo dõi:

- Heap trước/sau collection.
- Các pha GC và pause duration.
- Lý do collection.
- Thay đổi occupancy theo chu kỳ.
- Concurrent phase và stop-the-world phase tùy collector.

Log là nguồn dữ liệu theo thời gian. Dùng nó để phân biệt một snapshot cao với xu hướng tăng bền vững.

### 6.4. Native Memory Tracking

Nếu bật NMT từ lúc khởi động, có thể xem native memory:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Sau đó:

~~~bash
jcmd PID VM.native_memory summary
~~~

Có thể dùng `detail` khi cần phân tích sâu hơn, nhưng overhead và lượng output có thể tăng.

NMT có thể báo reserved/committed theo các nhóm bộ nhớ JVM. Nó hữu ích để phân tích native memory, nhưng không theo dõi đầy đủ mọi allocation của thư viện native bên thứ ba hoặc mọi hoạt động của hệ điều hành. Cần đọc phần chú thích của NMT output và đối chiếu OS metrics.

NMT phải được bật khi JVM khởi động; không thể bật đầy đủ hồi tố cho những allocation đã diễn ra trước đó.

### 6.5. JFR

Có thể thu recording ngắn:

~~~bash
jcmd PID JFR.start name=heap-observe settings=profile duration=60s filename=heap-observe.jfr
jfr summary heap-observe.jfr
~~~

JFR có thể cung cấp heap summary, GC events, allocation events và thông tin runtime tùy JDK/configuration. Dùng recording để correlate allocation, GC và CPU theo thời gian.

JFR không tự cung cấp đầy đủ retained object graph. Khi cần xác định object nào giữ heap, hãy dùng heap dump và công cụ phân tích heap.

### 6.6. Heap dump

Heap dump ghi lại object graph tại thời điểm dump. Có thể dùng để tìm:

- Class có nhiều instance hoặc shallow size lớn.
- Dominator và retained size.
- Path to GC roots.
- Collection/cache giữ object.
- Request context, listener hoặc task result còn reachable.

Heap dump không đo reserved address space theo nghĩa OS. Nó giải thích object đang chiếm heap và vì sao object còn sống.

## 7. Cách đọc một dashboard heap

### 7.1. Luôn xem đủ used, committed và max

Một dashboard chỉ hiển thị heap used có thể làm người xem hiểu nhầm rằng JVM đang sắp hết RAM hoặc đang leak. Nên hiển thị ít nhất:

- Heap used.
- Heap committed.
- Heap max.
- Heap usage sau GC hoặc một metric live-set gần đúng nếu có.
- GC pause và collection count.
- Process RSS hoặc working set.
- Container memory usage và limit nếu chạy trong container.

Reserved không phải metric có sẵn trong mọi API. Nếu dashboard hiển thị reserved, cần ghi rõ nguồn và định nghĩa.

### 7.2. Dùng cùng đơn vị và cùng thời điểm

Không so sánh used ở một thời điểm với committed ở một thời điểm khác rồi kết luận quan hệ. Metrics thường được scrape lệch thời điểm; GC có thể xảy ra giữa hai lần lấy mẫu.

Chuẩn hóa đơn vị MiB/GiB, timestamp và JVM instance. Nếu dùng nhiều nguồn như JMX, NMT và OS, ghi rõ metric nào đến từ đâu.

### 7.3. Tránh cộng trùng

Không cộng:

- Heap total và các memory pool con của heap như thể chúng độc lập.
- Used với committed.
- Reserved với committed.
- Heap committed với RSS rồi gọi kết quả là process memory.
- Heap và non-heap JMX với RSS mà không xét các vùng đã được tính trùng.

Một dashboard tốt phải chỉ rõ metric là tổng, thành phần hay vùng chứa.

### 7.4. Dùng xu hướng thay vì snapshot

Một snapshot `used` cao có thể là workload bình thường. Hãy xem:

- Used tăng rồi giảm sau GC hay tiếp tục tăng qua nhiều chu kỳ?
- Post-GC baseline có tăng đều không?
- Committed có mở rộng rồi giữ nguyên hay co lại?
- RSS tăng cùng heap hay tăng riêng?
- Container memory có tiến sát limit không?
- Allocation rate và live set thay đổi thế nào?

## 8. Ví dụ phân tích số liệu

### 8.1. Tình huống A — used tăng, committed ổn định

Số liệu:

| Thời điểm | Used | Committed | Max |
|---|---:|---:|---:|
| T0 | 700 MiB | 2 GiB | 4 GiB |
| T1 | 1,1 GiB | 2 GiB | 4 GiB |
| T2 | 1,5 GiB | 2 GiB | 4 GiB |

Diễn giải: heap đang dùng nhiều hơn trong phần committed hiện tại. Chưa có bằng chứng JVM cần mở rộng heap hoặc đang leak. Cần xem GC cycle, allocation rate và post-GC baseline.

### 8.2. Tình huống B — used giảm sau GC, committed giữ nguyên

| Thời điểm | Used | Committed | Max |
|---|---:|---:|---:|
| Trước GC | 1,7 GiB | 2 GiB | 4 GiB |
| Sau GC | 850 MiB | 2 GiB | 4 GiB |

Diễn giải: collection thu hồi object không còn reachable. JVM giữ lại committed capacity để phục vụ allocation sau đó. Đây không phải dấu hiệu leak chỉ vì committed chưa giảm.

### 8.3. Tình huống C — post-GC used tăng dần

| Chu kỳ | Used sau GC | Committed | Max |
|---|---:|---:|---:|
| GC 1 | 600 MiB | 1 GiB | 4 GiB |
| GC 2 | 760 MiB | 1 GiB | 4 GiB |
| GC 3 | 940 MiB | 1,5 GiB | 4 GiB |
| GC 4 | 1,2 GiB | 2 GiB | 4 GiB |

Diễn giải: live set hoặc object còn reachable có xu hướng tăng. Có thể là cache tăng theo dữ liệu, queue backlog, session retention, leak hoặc workload thay đổi. Cần heap dump để tìm dominator và path to GC roots, đồng thời đối chiếu lượng request/dữ liệu.

### 8.4. Tình huống D — heap ổn định nhưng RSS tăng

Heap used và committed gần như không đổi, nhưng RSS process tăng. Hướng điều tra chuyển sang:

- Direct byte buffers.
- Native allocation của thư viện.
- Số platform/carrier thread và native stack.
- Metaspace/code cache.
- Memory mapping và page residency.
- Agent, profiler hoặc JNI library.

NMT và OS process metrics giúp thu hẹp vùng. Heap dump có thể không phát hiện nguyên nhân nếu memory nằm ngoài Java heap.

### 8.5. Tình huống E — container OOM khi heap còn dưới max

Ví dụ `-Xmx` là 4 GiB nhưng heap used chỉ 2,5 GiB tại thời điểm container bị kill. Điều này vẫn có thể xảy ra nếu process còn native memory, direct buffer, thread stacks và các vùng khác làm tổng cgroup usage vượt limit.

Đối chiếu container memory current/limit, RSS, NMT, direct buffer pool và số thread. Không mặc định tăng `-Xmx` sẽ sửa vấn đề.

## 9. Phân biệt heap pressure, memory leak và allocation churn

### 9.1. Heap pressure

Heap pressure xuất hiện khi nhu cầu cấp phát cao so với headroom hiện có. Nó có thể làm GC thường xuyên, pause tăng hoặc allocation chậm.

Heap pressure có thể là kết quả của workload hợp lệ, không nhất thiết là leak.

### 9.2. Memory leak

Memory leak xảy ra khi object không còn cần cho nghiệp vụ nhưng vẫn reachable do reference bị giữ. Ví dụ:

- Cache không giới hạn.
- Static collection giữ request/session.
- Listener không được unregister.
- Queue backlog không được tiêu thụ.
- ThreadLocal giữ context lâu hơn cần thiết.
- Future/task registry không loại bỏ kết quả cũ.

Dấu hiệu quan trọng là live set/post-GC baseline tăng qua thời gian trong điều kiện workload tương đương.

### 9.3. Allocation churn

Allocation churn là tốc độ tạo và loại bỏ object cao. Heap used có thể dao động mạnh, nhưng sau GC baseline vẫn tương đối ổn định.

Dùng JFR allocation profiling hoặc công cụ profiler để tìm class/method tạo nhiều object. Giảm churn có thể cải thiện CPU và GC overhead dù không có leak.

### 9.4. Committed cao không đồng nghĩa leak

JVM có thể giữ committed memory sau khi object đã được thu hồi. Nếu used giảm sau GC nhưng committed vẫn cao, có thể chỉ là heap capacity được giữ lại cho lần cấp phát tiếp theo.

Cần kiểm tra live set, GC log và RSS trước khi kết luận.

## 10. Quy trình chẩn đoán khi số liệu heap bất thường

### Bước 1 — Xác định metric và nguồn

Ghi rõ số liệu đến từ `Runtime`, JMX `MemoryUsage`, memory pool, GC log, NMT hay OS. Xác định heap hay process/native memory.

### Bước 2 — Lấy cùng timestamp

Thu used, committed, max, RSS, container memory, GC count và pause trong cùng cửa sổ. Tránh so sánh metric không đồng bộ.

### Bước 3 — Quan sát nhiều chu kỳ GC

Xem used trước/sau collection và post-GC baseline. Nếu baseline ổn định, có thể là allocation churn; nếu tăng liên tục, cần điều tra retention.

### Bước 4 — Xác định heap hay native

Nếu heap committed/used tăng, phân tích heap. Nếu heap ổn định nhưng RSS hoặc container usage tăng, kiểm tra native memory, direct buffer, thread stack và mapping.

### Bước 5 — Dùng công cụ đúng câu hỏi

- GC log: khi nào collection diễn ra, pause bao lâu, heap thay đổi ra sao?
- JFR: allocation nào tăng, GC event nào xảy ra, CPU ra sao?
- Heap dump: object nào giữ heap và đường dẫn GC root là gì?
- NMT: nhóm native memory nào reserve/commit tăng?
- OS/container metrics: process hoặc cgroup đang resident/charge bao nhiêu?

### Bước 6 — Kiểm tra headroom

So sánh committed với max, heap used với committed, và process/container memory với limit. Giữ khoảng trống cho peak allocation và native memory.

### Bước 7 — Thay đổi một yếu tố và đo lại

Có thể giảm retention, giới hạn queue/cache, xử lý allocation churn, điều chỉnh `-Xms`/`-Xmx` hoặc sửa native buffer lifecycle. Đo lại cùng workload và cùng metric.

## 11. Thiết lập giám sát và cảnh báo

### 11.1. Theo dõi nhiều chỉ số

Một bộ dashboard vận hành nên có:

| Nhóm | Metric | Câu hỏi |
|---|---|---|
| Heap | Used | Heap đang chứa bao nhiêu dữ liệu được báo là dùng? |
| Heap | Committed | JVM đã commit bao nhiêu capacity? |
| Heap | Max | Giới hạn heap là bao nhiêu? |
| GC | Pause count/duration | GC thường xuyên hay pause dài? |
| GC | Post-GC used | Live set có tăng theo thời gian? |
| Process | RSS/Working Set | Process đang resident bao nhiêu? |
| Native | NMT reserved/committed | Nhóm native nào tăng? |
| Container | Memory current/limit | Còn bao nhiêu ngân sách trước khi bị cgroup limit? |

### 11.2. Cảnh báo theo xu hướng và headroom

Không dùng một ngưỡng phần trăm heap used duy nhất cho mọi ứng dụng. Alert nên xét:

- Used tiến sát committed trong thời gian dài.
- Committed tiến sát max.
- Post-GC baseline tăng bền vững.
- Full GC lặp lại hoặc allocation failure.
- RSS/container usage tiến sát limit.
- GC pause p99 hoặc tổng pause vượt mục tiêu dịch vụ.

Ngưỡng cụ thể phải dựa trên workload, collector, heap sizing, SLA và native memory baseline.

### 11.3. Phân biệt cảnh báo heap và container

Có thể heap còn headroom nhưng container gần limit. Cũng có thể heap used cao nhưng container còn dư nhiều do limit lớn. Tạo alert riêng cho heap pressure và process/container memory pressure.

## 12. Các lỗi và tình huống dễ gặp

### 12.1. OutOfMemoryError: Java heap space

Đây là dấu hiệu JVM không thể cấp phát object trên Java heap sau các nỗ lực cần thiết. Nguyên nhân có thể là heap max quá thấp so với live set, allocation burst, leak hoặc object quá lớn.

Thu GC log và heap dump, kiểm tra used sau GC, dominator và path to GC roots.

### 12.2. OutOfMemoryError: GC overhead limit exceeded

JVM có thể phát lỗi này khi dành quá nhiều thời gian cho GC nhưng thu hồi được rất ít bộ nhớ theo điều kiện của runtime. Nó thường gợi ý heap pressure nghiêm trọng hoặc live set quá lớn, nhưng cần đọc log và cấu hình thực tế.

### 12.3. OutOfMemoryError: Direct buffer memory

Lỗi này liên quan giới hạn direct buffer/native memory, không đồng nghĩa Java heap đã đầy. Kiểm tra direct buffer pool, vòng đời buffer, NMT và container memory.

### 12.4. OutOfMemoryError: Metaspace

Lỗi này liên quan Metaspace/class metadata. Kiểm tra class loading/unloading, classloader retention và cấu hình metaspace. Tăng `-Xmx` không trực tiếp tăng giới hạn Metaspace.

### 12.5. Container OOMKilled

Container có thể bị hệ điều hành kill khi cgroup memory vượt limit mà JVM chưa kịp ném Java `OutOfMemoryError`. Dùng container events/metrics, process RSS, NMT và heap metrics để xác định nhóm bộ nhớ tăng.

## 13. Checklist đọc số liệu heap

Khi thấy một con số heap bất thường, hãy kiểm tra:

- [ ] Metric là used, committed, reserved, max hay RSS?
- [ ] Nguồn là JMX, Runtime, GC log, NMT hay OS?
- [ ] Các giá trị có cùng timestamp và đơn vị không?
- [ ] Used có nằm trong committed không?
- [ ] Committed có đang tiến gần max không?
- [ ] Reserved có phải vùng địa chỉ bao ngoài committed không?
- [ ] Used sau GC có ổn định hay tăng qua nhiều chu kỳ?
- [ ] Heap ổn định nhưng RSS/container memory có tăng không?
- [ ] Direct buffer, metaspace, code cache và thread stack đã được tính chưa?
- [ ] Có cộng trùng heap total với memory pool hoặc reserved với committed không?
- [ ] Đã xác định object retention bằng heap dump khi cần chưa?
- [ ] Đã đối chiếu native memory bằng NMT và OS metrics chưa?

## 14. Những nhầm lẫn cần tránh

1. **Cho rằng used, committed và reserved là ba vùng độc lập để cộng lại.** Đây là các trạng thái/phạm vi lồng nhau.
2. **Cho rằng committed chính là RAM resident.** Committed và RSS có định nghĩa khác nhau.
3. **Cho rằng reserved address space đã chiếm lượng RAM tương ứng.** Reserve địa chỉ ảo không đồng nghĩa toàn bộ vùng đã resident.
4. **Cho rằng used chỉ gồm object còn reachable.** Garbage chưa được thu gom có thể vẫn nằm trong used.
5. **Cho rằng committed phải giảm ngay sau GC.** JVM có thể giữ capacity cho allocation tiếp theo.
6. **Cho rằng reserved luôn hiển thị qua JMX.** `MemoryUsage` chuẩn không có field reserved.
7. **Cho rằng max luôn là số hữu hạn.** Một số memory pool/API có thể báo `-1` khi không xác định.
8. **Cho rằng Runtime.totalMemory là tổng RAM process.** Nó mô tả heap đã cấp/committed, không bao gồm toàn bộ native memory.
9. **Cho rằng Runtime.freeMemory là tổng heap còn có thể mở rộng.** Nó là phần trống trong heap đã cấp; khoảng mở rộng tới max là phần khác.
10. **Cho rằng `-Xmx` giới hạn tổng memory process.** Nó giới hạn Java heap, không giới hạn mọi native allocation.
11. **Cho rằng heap used thấp thì container không thể OOM.** Native memory và các vùng khác có thể làm cgroup vượt limit.
12. **Cho rằng heap committed cao chứng minh memory leak.** Cần xem post-GC live set và object retention.
13. **Cho rằng RSS bằng heap committed.** RSS gồm các page resident từ nhiều vùng và có thể khác đáng kể.
14. **Cho rằng non-heap JMX bao gồm toàn bộ native memory.** Direct buffer và native allocation không được gộp đầy đủ vào non-heap usage.
15. **Cho rằng NMT theo dõi mọi native allocation.** NMT có phạm vi và giới hạn theo implementation.
16. **Cho rằng một snapshot đủ kết luận leak.** Cần xu hướng nhiều chu kỳ và heap dump khi cần.
17. **Cho rằng phải cộng heap total với các pool con.** Có thể đang đếm trùng cùng vùng memory.
18. **Cho rằng tăng `-Xmx` luôn giải quyết OOM.** Nguyên nhân có thể nằm ở native memory, container limit hoặc retention.
19. **Cho rằng `-Xms` bằng `-Xmx` đảm bảo mọi page luôn nằm trong RAM.** Cần phân biệt heap capacity với residency và page touching.
20. **Cho rằng mọi collector có cùng chính sách uncommit.** Hành vi co heap phụ thuộc collector, JDK và nền tảng.

## Kết luận

Used, committed và reserved mô tả các lớp khác nhau của bộ nhớ heap. Used là phần đang được báo là dùng; committed là capacity JVM đã cam kết để sử dụng; reserved thường là vùng địa chỉ ảo dành trước. Committed thường chứa used, còn reserved thường bao ngoài committed. Không cộng các giá trị này như những vùng độc lập.

`Runtime` và JMX `MemoryUsage` giúp đọc used, committed và max; reserved thường cần nguồn báo cáo khác như NMT hoặc công cụ nền tảng. RSS, working set và container memory đo phạm vi process/OS khác với heap. `-Xmx` giới hạn heap chứ không giới hạn toàn bộ bộ nhớ process.

Khi chẩn đoán, hãy xem used trước/sau GC, committed, max, RSS và container limit trong cùng cửa sổ thời gian. Used sau GC tăng dần gợi ý live set hoặc retention tăng; used giảm nhưng committed giữ nguyên có thể là hành vi bình thường; heap ổn định nhưng RSS tăng hướng điều tra sang native memory. Kết hợp GC log, JFR, heap dump, NMT và OS metrics để xác định đúng vùng đang tăng trước khi thay đổi heap sizing.
