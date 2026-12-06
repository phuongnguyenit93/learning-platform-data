# Phân biệt bộ nhớ được thu hồi với bộ nhớ trả lại hệ điều hành

## Mục tiêu bài học

Sau một đợt garbage collection (GC), ứng dụng Java có thể thấy heap used giảm mạnh nhưng mức bộ nhớ tiến trình trong Task Manager, Activity Monitor hoặc RSS của container gần như không đổi. Đây thường không phải mâu thuẫn: **thu hồi object**, **tạo chỗ trống trong heap**, **giảm lượng heap JVM đã commit** và **trả các trang bộ nhớ cho hệ điều hành** là những sự kiện khác nhau.

GC xác định object nào không còn reachable và thu hồi vùng nhớ của chúng để JVM có thể tái sử dụng. JVM có thể giữ phần heap đã commit để cấp phát nhanh cho các object tiếp theo. Chỉ khi chính sách heap và collector quyết định co heap, JVM mới uncommit một phần vùng nhớ; hệ điều hành sau đó mới có thể giảm lượng trang vật lý đang gắn với tiến trình. Ngay cả khi các trang được trả lại, JVM có thể vẫn giữ vùng địa chỉ ảo đã reserve để dùng lại.

Bài học này giúp bạn đọc đúng các số liệu heap và process memory, hiểu vì sao GC không đồng nghĩa với giảm RSS, và chọn công cụ phù hợp để xác nhận memory pressure hoặc memory leak.

Sau bài học, bạn có thể:

- Phân biệt object được thu hồi với heap capacity được trả lại hệ điều hành.
- Giải thích used, committed, max, reserved và resident memory.
- Phân biệt Java heap với Metaspace, Code Cache, thread stack và native memory.
- Đọc các chỉ số từ MemoryMXBean, Runtime, GC log và công cụ hệ điều hành.
- Hiểu cách G1 và ZGC có thể uncommit heap trong những điều kiện nhất định.
- Nhận diện ảnh hưởng của -Xms, -Xmx và chính sách heap sizing.
- Phân biệt memory leak, heap cache hợp lệ và committed heap được giữ để tái sử dụng.
- Điều tra sự khác biệt giữa heap metrics, RSS và container memory.
- Xây dựng phép đo trước/sau GC và sau thời gian idle để kiểm chứng hành vi.

## 1. Bốn sự kiện bộ nhớ cần phân biệt

Khi một object không còn được chương trình tham chiếu theo quy tắc reachability, nó trở thành ứng viên để GC thu hồi. Nhưng điều đó không có nghĩa JVM lập tức trả phần RAM tương ứng cho hệ điều hành.

Hãy phân biệt bốn bước:

1. **Object trở thành không reachable:** không còn đường tham chiếu mạnh từ GC roots theo quy tắc của collector.
2. **GC thu hồi vùng nhớ của object:** vùng đó được đánh dấu hoặc tái sử dụng cho allocation khác trong heap.
3. **Heap co lại / uncommit:** JVM quyết định giảm phần heap committed không còn cần thiết.
4. **Hệ điều hành phản ánh việc trả trang:** các trang vật lý có thể được trả lại hoặc không còn resident trong working set/RSS của tiến trình.

~~~mermaid
flowchart TD
    A["Object không còn reachable"] --> B["GC xác định và thu hồi"]
    B --> C["Heap có thêm vùng trống để tái sử dụng"]
    C --> D{"JVM có quyết định co heap?"}
    D -->|"Không"| E["Heap committed được giữ lại"]
    D -->|"Có"| F["Uncommit một phần vùng heap"]
    F --> G["OS có thể thu hồi backing pages"]
    E --> H["Tiến trình vẫn giữ vùng heap đã commit"]
    G --> I["RSS / working set có thể giảm"]
~~~

GC có thể kết thúc ở bước 2. Ứng dụng vẫn được hưởng lợi vì các allocation tiếp theo dùng lại vùng trống mà không cần xin thêm bộ nhớ từ hệ điều hành. Đây là hành vi bình thường và thường có lợi cho hiệu năng.

### 1.1. Ví dụ trực quan

Giả sử heap của JVM đang có:

- 1.2 GB object đang được dùng hoặc chưa được GC thu hồi.
- 3.0 GB heap đã commit.
- 6.0 GB heap tối đa.

Sau một GC, used giảm còn 700 MB. JVM có thể giữ nguyên 3.0 GB committed vì dự đoán ứng dụng sẽ tiếp tục cấp phát. Khi đó:

- 500 MB object không còn sống đã được thu hồi.
- 2.3 GB committed capacity đang trống hoặc sẵn sàng phục vụ allocation.
- Không có yêu cầu bắt buộc JVM phải trả 2.3 GB đó cho OS.
- RSS có thể vẫn gần mức trước GC nếu các trang heap vẫn resident.

Nếu ứng dụng tiếp tục có burst allocation, việc giữ heap committed giúp tránh phải commit lại bộ nhớ và giảm biến động latency.

### 1.2. Thu hồi không phải xóa byte ngay lập tức

GC quản lý vùng nhớ theo cơ chế của collector. Một object bị thu hồi không nhất thiết làm các byte của nó được ghi đè bằng số 0 ngay lúc đó. Vùng nhớ chỉ cần được đánh dấu/tổ chức để allocation sau có thể sử dụng an toàn.

Không nên dùng nội dung byte còn lại trong vùng nhớ đã thu hồi để suy luận object vẫn tồn tại. Khi reference không còn hợp lệ theo ngữ nghĩa Java, chương trình không được truy cập object đó nữa.

## 2. Used, committed, max và reserved

Các công cụ JVM thường hiển thị nhiều kích thước khác nhau. Đọc nhầm chúng là nguyên nhân phổ biến dẫn đến kết luận sai về memory leak.

### 2.1. Used

**Used** là lượng bộ nhớ đang được JVM ghi nhận là đã sử dụng trong pool hoặc memory area được đo. Với heap, số này phản ánh vùng đã dùng cho object và cấu trúc liên quan tại thời điểm lấy mẫu.

Used có thể bao gồm cả object đã không còn reachable nhưng GC chưa thu hồi. Vì vậy, used trước GC không đồng nghĩa với live set.

Sau một GC phù hợp, heap used thường giảm và tiến gần hơn đến lượng dữ liệu còn sống, nhưng con số chính xác phụ thuộc collector, thời điểm lấy mẫu, vùng dự trữ và cấu trúc nội bộ.

### 2.2. Committed

**Committed** là lượng bộ nhớ JVM đã commit để có thể sử dụng cho vùng nhớ đó. Đối với heap, committed thể hiện capacity mà JVM đã sẵn sàng cung cấp cho allocation.

Khi GC thu hồi object, committed không nhất thiết giảm. Vùng trống có thể được giữ lại để cấp phát nhanh trong các request tiếp theo.

Committed cũng không hoàn toàn đồng nghĩa với RAM vật lý đang resident. Hệ điều hành có thể cấp backing pages theo cách trì hoãn hoặc quản lý working set riêng; vì vậy cần đọc thêm RSS/working set và native memory.

### 2.3. Max

**Max** là giới hạn tối đa mà JVM báo cho memory pool hoặc vùng nhớ. Với Java heap, giá trị này thường liên quan đến -Xmx. Trong một số pool, giá trị max có thể không xác định và API trả về -1.

Max không phải dung lượng đã được cấp phát. Một JVM có thể có max heap 8 GB nhưng chỉ commit 2 GB ở thời điểm hiện tại.

### 2.4. Reserved

**Reserved address space** là vùng địa chỉ ảo mà JVM dành trước cho một mục đích. Việc reserve địa chỉ không có nghĩa toàn bộ vùng đó đã được commit hoặc đang chiếm cùng lượng RAM vật lý.

Một số collector cần reserve một vùng địa chỉ lớn để hỗ trợ layout heap, pointer encoding hoặc di chuyển object. JVM có thể uncommit backing memory mà vẫn giữ vùng địa chỉ ảo đã reserve.

### 2.5. Resident memory và RSS

**Resident Set Size (RSS)** là lượng trang bộ nhớ hiện đang resident trong RAM và được tính cho tiến trình theo cách hệ điều hành cung cấp. Trên Windows, các chỉ số gần tương ứng có thể là Working Set và Private Working Set; trên macOS có các khái niệm resident/physical footprint.

RSS có thể bao gồm:

- Các trang Java heap đang resident.
- Metaspace và class metadata.
- JIT Code Cache.
- Native thread stacks.
- Direct buffers và native allocations.
- Shared libraries và các mapping khác (cách tính shared pages tùy OS).
- Các cấu trúc runtime khác.

RSS không chỉ là Java heap used hoặc heap committed.

### 2.6. Bảng so sánh

| Chỉ số | Trả lời câu hỏi | Có thể giảm sau GC? |
|---|---|---|
| Heap used | JVM đang ghi nhận bao nhiêu heap đã dùng? | Thường có nếu GC thu hồi được object |
| Heap committed | JVM đã commit bao nhiêu heap capacity? | Có thể, nếu collector/heap policy uncommit |
| Heap max | Heap có thể tăng tối đa đến đâu? | Không thay đổi chỉ vì GC |
| Reserved address space | JVM đã dành vùng địa chỉ ảo nào? | Thường vẫn giữ dù uncommit |
| RSS / working set | Bao nhiêu trang của tiến trình đang resident? | Có thể giảm, nhưng không bắt buộc |
| Container memory usage | Container đang bị tính sử dụng bao nhiêu memory? | Có thể thay đổi theo RSS, page cache và accounting của cgroup |

## 3. Vì sao GC thu hồi object nhưng RSS không giảm?

Đây là tình huống thường gặp và không tự nó chứng minh có memory leak.

### 3.1. JVM giữ committed heap để tái sử dụng

GC đã tạo ra vùng trống bên trong heap. JVM giữ vùng này vì:

- Workload có thể tiếp tục cấp phát với tốc độ cao.
- Commit/uncommit liên tục gây overhead.
- Heap đã commit giúp giảm nhu cầu tương tác với OS trong đường allocation.
- Collector có chính sách giữ một khoảng trống để xử lý allocation burst.
- Heap sizing policy chưa thấy lý do để co heap.

Khi đó, heap used giảm nhưng committed vẫn giữ nguyên. RSS có thể vẫn cao vì các trang heap vẫn đang resident.

### 3.2. Trang bộ nhớ vẫn resident

Một object bị thu hồi không đồng nghĩa trang vật lý chứa object đó được trả lại. Nếu trang vẫn chứa object sống khác hoặc thuộc một vùng heap JVM còn giữ, OS không thể đơn giản loại bỏ toàn bộ trang.

Ngay cả khi một vùng heap đã uncommit, cách OS cập nhật RSS/working set có thể không đồng bộ chính xác với thời điểm GC kết thúc. Cần quan sát theo thời gian và theo công cụ hệ điều hành.

### 3.3. Bộ nhớ ngoài heap không giảm

Có thể GC đã giảm Java heap used nhưng tiến trình vẫn giữ nhiều native memory:

- Metaspace tăng do nhiều lớp được nạp.
- Code Cache chứa mã JIT đã biên dịch.
- Thread stack tăng do số thread lớn.
- Direct ByteBuffer hoặc native library giữ buffer.
- JNI/native allocation chưa được giải phóng.
- Shared library, mapped file hoặc allocator native giữ arena.

Nếu chỉ xem heap, bạn sẽ bỏ sót các vùng này.

### 3.4. Allocator của native code có thể giữ arena

Một thư viện native có thể giải phóng một block cho allocator của nó nhưng allocator giữ arena để tái sử dụng thay vì trả ngay pages cho OS. Vì vậy, native allocation giảm nhưng RSS không giảm tương ứng.

Đây là hành vi phụ thuộc allocator, OS và cách thư viện quản lý bộ nhớ. Cần phân biệt native memory do JVM quản lý với native memory do thư viện bên thứ ba tự quản lý.

## 4. Java heap và các vùng native khác

Để hiểu process memory, không được xem Java heap là toàn bộ bộ nhớ JVM.

~~~mermaid
flowchart TD
    P["Bộ nhớ tiến trình JVM"] --> H["Java heap"]
    P --> M["Metaspace / class metadata"]
    P --> C["JIT Code Cache"]
    P --> S["Thread stacks"]
    P --> D["Direct buffers"]
    P --> N["Native libraries / JNI / allocator"]
    P --> O["Các vùng runtime và mapping khác"]
~~~

### 4.1. Java heap

Heap chứa object và array Java. GC quản lý reachability và vùng nhớ này theo collector. Heap có thể được chia thành young/old generations hoặc các vùng/region tùy collector.

Heap used có thể giảm sau GC. Heap committed chỉ giảm nếu JVM quyết định uncommit hoặc co heap.

### 4.2. Metaspace

Metaspace của HotSpot chứa class metadata và thường sử dụng native memory. Nạp nhiều class hoặc class loader có thể làm Metaspace tăng.

GC có thể unload class khi class loader đủ điều kiện và runtime thực hiện class unloading. Tuy nhiên, class loader leak có thể giữ metadata lâu dài. Điều này khác với heap object bị thu hồi và cũng khác với heap committed.

### 4.3. Code Cache

Code Cache chứa mã máy được JIT biên dịch và một số stub/adapter runtime. Nó thuộc native memory. Việc một object heap được GC không tự động làm Code Cache giảm.

Nmethod có vòng đời riêng: có thể bị invalidated/deoptimized, sweeper thu hồi khi an toàn. Đo Code Cache bằng công cụ compiler thay vì suy luận từ heap used.

### 4.4. Thread stack

Mỗi platform thread thường có native stack riêng. Tăng số thread có thể làm process memory tăng dù Java heap không đổi.

Virtual thread không yêu cầu một native stack cố định lớn như platform thread cho toàn bộ vòng đời; tuy vậy, chúng vẫn có object/continuation state trên heap và có thể tiêu thụ đáng kể bộ nhớ nếu số lượng lớn hoặc giữ context nặng.

### 4.5. Direct buffer và native allocation

DirectByteBuffer lưu phần payload trong native memory, còn object wrapper và bookkeeping nằm trên heap. GC thu hồi wrapper có thể cho phép cleaner giải phóng native memory, nhưng thời điểm phụ thuộc cơ chế cleanup và runtime. Không dùng GC như API đóng tài nguyên đúng hạn.

Nếu ứng dụng sở hữu direct buffer hoặc native resource, ưu tiên API có vòng đời rõ ràng và cleanup xác định. Theo dõi BufferPoolMXBean để xem số lượng và dung lượng direct/mapped buffer khi runtime hỗ trợ.

## 5. Quan sát heap qua Java API

### 5.1. MemoryMXBean

Java Management API cung cấp heap usage:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;

public final class HeapMetrics {
    public static void printHeap() {
        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        MemoryUsage usage = bean.getHeapMemoryUsage();

        System.out.println("used=" + usage.getUsed());
        System.out.println("committed=" + usage.getCommitted());
        System.out.println("max=" + usage.getMax());
    }
}
~~~

Ý nghĩa:

- `getUsed()`: lượng heap đang dùng theo số liệu của JVM.
- `getCommitted()`: heap capacity đã commit.
- `getMax()`: giới hạn tối đa; có thể là -1 nếu không xác định.

Có thể tính gần đúng committed-but-unused:

~~~java
long availableInCommittedHeap =
        usage.getCommitted() - usage.getUsed();
~~~

Đây là khoảng trống trong heap đã commit theo snapshot. Nó không phải số byte chắc chắn sẽ được trả cho OS.

### 5.2. Runtime

Lớp Runtime cung cấp một góc nhìn đơn giản:

~~~java
Runtime runtime = Runtime.getRuntime();

long total = runtime.totalMemory();
long free = runtime.freeMemory();
long max = runtime.maxMemory();

long used = total - free;

System.out.println("used=" + used);
System.out.println("committed-like total=" + total);
System.out.println("free in current heap=" + free);
System.out.println("max=" + max);
~~~

`totalMemory()` là lượng heap JVM hiện có, không phải RSS. `freeMemory()` là phần trống trong heap hiện tại theo cách API báo. `maxMemory()` là mức heap tối đa mà JVM có thể cố gắng sử dụng.

Không cộng `freeMemory()` vào số RSS hoặc dùng `totalMemory()` làm tổng bộ nhớ tiến trình.

### 5.3. MemoryPoolMXBean

Có thể xem từng memory pool:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool : ManagementFactory.getMemoryPoolMXBeans()) {
    MemoryUsage usage = pool.getUsage();
    System.out.println(
            pool.getName()
            + " used=" + (usage == null ? -1 : usage.getUsed())
            + " committed=" + (usage == null ? -1 : usage.getCommitted())
            + " max=" + (usage == null ? -1 : usage.getMax()));
}
~~~

Tên pool thay đổi theo collector và JDK. Ví dụ có thể thấy Eden, Survivor, Old Gen, G1 Eden Space hoặc pool khác. Không hardcode tên pool như một hợp đồng portable.

### 5.4. BufferPoolMXBean

Để quan sát direct/mapped buffers:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.BufferPoolMXBean;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
            pool.getName()
            + " count=" + pool.getCount()
            + " used=" + pool.getMemoryUsed()
            + " capacity=" + pool.getTotalCapacity());
}
~~~

Đây là dữ liệu hữu ích khi heap ổn định nhưng process memory vẫn tăng. Tuy nhiên, không phải mọi native allocation đều xuất hiện trong buffer pool metrics.

## 6. Heap sizing: -Xms và -Xmx

Hai tham số phổ biến:

- `-Xms`: kích thước heap ban đầu và mức heap tối thiểu mà HotSpot dùng cho heap sizing.
- `-Xmx`: kích thước heap tối đa.

Ví dụ:

~~~bash
java -Xms512m -Xmx4g -jar app.jar
~~~

JVM bắt đầu với heap ban đầu khoảng 512 MB và có thể tăng đến 4 GB theo nhu cầu. Collector có thể điều chỉnh committed heap trong khoảng cho phép theo chính sách của nó.

### 6.1. Khi Xms bằng Xmx

~~~bash
java -Xms4g -Xmx4g -jar app.jar
~~~

Cấu hình này đặt min/initial và max heap bằng nhau. JVM không thể co committed heap xuống dưới mức tối thiểu đó. Vì vậy, sau GC, heap used có thể giảm nhưng heap committed vẫn gần 4 GB.

Cấu hình này có thể giúp tránh resize heap và tạo hành vi bộ nhớ ổn định hơn trong một số workload, nhưng cũng giữ một mức heap lớn trong suốt vòng đời tiến trình. Trong container có giới hạn memory thấp, cần tính cả native memory bên cạnh heap.

### 6.2. Khi Xms thấp hơn Xmx

~~~bash
java -Xms512m -Xmx4g -jar app.jar
~~~

JVM có khoảng linh hoạt để tăng heap khi cần và có thể co heap nếu collector/policy hỗ trợ và điều kiện phù hợp. Tuy nhiên, không có bảo đảm rằng heap sẽ co ngay sau mỗi GC.

### 6.3. Heap sizing là quyết định cân bằng

Heap quá nhỏ có thể gây GC thường xuyên và tăng pause/CPU. Heap quá lớn có thể làm tăng memory footprint, thời gian xử lý một số pha GC hoặc chi phí container. Xms cao có thể giảm resize nhưng giữ committed memory lâu hơn.

Hãy chọn heap size dựa trên:

- Live set sau GC ở tải đại diện.
- Allocation rate và burst pattern.
- Collector và JDK version.
- Latency/throughput mục tiêu.
- Native memory, thread count và direct buffer.
- Memory limit của container/VM.
- Mức headroom cần thiết để tránh OOMKill.

## 7. Khi nào JVM trả heap memory lại hệ điều hành?

Khả năng uncommit phụ thuộc collector, JDK version, flags và workload. JVM có thể thu hồi object mà vẫn giữ committed heap. Để trả lại bộ nhớ, collector phải hỗ trợ co heap hoặc uncommit và thấy vùng nhớ không còn cần thiết theo chính sách.

### 7.1. G1: periodic GC và trả vùng heap không dùng

G1 có khả năng trả một phần committed heap không sử dụng về hệ điều hành trong các điều kiện phù hợp. JEP 346 (JDK 12) cải thiện khả năng G1 trả memory trong thời gian ứng dụng idle bằng cơ chế periodic GC.

Một số điểm cần hiểu:

- G1 có thể thực hiện periodic collection khi được cấu hình và khi điều kiện phù hợp.
- Sau khi xác định vùng heap không cần giữ, G1 có thể uncommit một số vùng/region.
- Heap không thể co thấp hơn mức tối thiểu do heap sizing đặt ra.
- Nếu workload tiếp tục cấp phát, heap có thể commit lại memory.
- Periodic GC có thể gây công việc GC và ảnh hưởng latency; không bật chỉ vì muốn RSS giảm nếu chưa đo.

Trên các bản HotSpot hỗ trợ, `-XX:G1PeriodicGCInterval` cấu hình khoảng thời gian cho periodic GC. Mặc định và các tùy chọn liên quan phụ thuộc phiên bản. Kiểm tra bằng:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

hoặc trên tiến trình đang chạy:

~~~bash
jcmd <pid> VM.flags -all
~~~

Không giả định mọi bản JDK đều có cùng flags hoặc cùng hành vi.

### 7.2. ZGC: uncommit vùng heap không dùng

ZGC được thiết kế để có thể uncommit memory không còn cần thiết. JEP 351 đưa khả năng trả unused heap memory về OS vào ZGC từ JDK 13.

Trên các phiên bản HotSpot hỗ trợ, các tùy chọn liên quan gồm:

- `-XX:+ZUncommit` / `-XX:-ZUncommit`: bật hoặc tắt uncommit.
- `-XX:ZUncommitDelay=<seconds>`: khoảng thời gian heap không dùng trước khi uncommit, tùy phiên bản và mặc định.

Khi heap rảnh trong thời gian đủ lâu, ZGC có thể uncommit phần memory không cần. Khi allocation tăng trở lại, JVM có thể commit memory trở lại.

Việc uncommit vẫn bị giới hạn bởi minimum heap size và chính sách collector. Đặt `-Xms` cao có thể làm giảm khả năng trả heap xuống thấp.

### 7.3. Các collector khác

Serial, Parallel, G1, ZGC, Shenandoah và các collector khác có chính sách heap sizing/uncommit khác nhau theo phiên bản. Một số collector chủ yếu giữ heap committed để tái sử dụng; một số có cơ chế co hoặc trả memory trong điều kiện nhất định.

Không suy ra rằng một flag G1 hoặc ZGC áp dụng cho collector khác. Hãy đọc tài liệu của JDK/vendor đang chạy và kiểm tra flags thực tế.

## 8. Vì sao heap committed giảm nhưng RSS không giảm tương ứng?

Uncommit là bước JVM giảm lượng heap đã commit, nhưng RSS là chỉ số do OS đo cho toàn bộ tiến trình. Có nhiều lý do khiến hai số không giảm đồng thời:

- Các trang heap còn resident do cách OS quản lý working set.
- Native memory khác vẫn chiếm RAM.
- Shared mappings hoặc allocator native làm cách tính RSS khác với heap committed.
- Process có nhiều thread stack, Metaspace hoặc Code Cache.
- OS chưa cập nhật hoặc công cụ đang lấy mẫu ở thời điểm khác.
- Container memory accounting có thể bao gồm thêm page cache hoặc memory charged theo cgroup.

Ngược lại, RSS có thể giảm do OS reclaim page mà heap committed của JVM không thay đổi. JVM vẫn có thể coi vùng đó là committed nhưng các trang vật lý bị reclaim và có thể phải fault lại khi truy cập.

Do đó, committed và RSS là hai phép đo khác nhau, có quan hệ nhưng không đồng nhất.

## 9. Container memory và giới hạn tiến trình

Trong container, cần phân biệt heap max với memory limit của container. Ví dụ:

~~~text
Container memory limit: 2 GiB
-Xmx: 1500 MiB
~~~

Phần còn lại phải đủ cho Metaspace, Code Cache, thread stacks, direct buffers, native libraries, JVM runtime và overhead của tiến trình. Nếu heap chạm gần Xmx trong khi native memory tăng, container có thể bị OOMKilled dù Java heap chưa ném OutOfMemoryError.

HotSpot hiện đại có thể nhận biết container limits qua container support. Tuy nhiên, cách nhận biết và các cờ liên quan phụ thuộc JDK. Có thể kiểm tra:

~~~bash
jcmd <pid> VM.flags -all
~~~

Đừng đặt Xmx bằng toàn bộ memory limit. Cần dành headroom cho native memory và biến động workload.

### 9.1. Container usage không phải chỉ heap

Trên Linux cgroup v2, `memory.current` thể hiện lượng memory hiện đang được tính cho cgroup. Nó có thể bao gồm anonymous memory, file cache và các khoản accounting khác. Vì vậy, nó không bằng RSS của một JVM hoặc heap committed.

Để điều tra, đối chiếu:

- Heap used/committed/max từ JVM.
- RSS và process memory từ OS.
- `memory.current`, `memory.stat`, `memory.events` của cgroup.
- Native memory tracking nếu đã bật.
- Direct buffer và thread metrics.

### 9.2. OOMError và OOMKilled khác nhau

`OutOfMemoryError: Java heap space` là lỗi JVM báo khi không thể cấp phát object trong heap theo điều kiện hiện tại.

`OutOfMemoryError: Metaspace` liên quan đến class metadata.

Container OOMKill là hành động của kernel/container runtime khi memory usage vượt giới hạn. JVM có thể bị kết thúc đột ngột mà không kịp tạo heap dump hoặc ném một OutOfMemoryError có thể xử lý.

Đọc container events và kernel logs khi tiến trình biến mất bất ngờ.

## 10. Chẩn đoán bằng GC log

### 10.1. JDK 9 trở lên

Bật unified GC logging:

~~~bash
java -Xlog:gc*,gc+heap=info:file=gc.log:time,uptime,level,tags -jar app.jar
~~~

Log có thể cho biết:

- Heap occupancy trước và sau GC.
- Heap capacity tại thời điểm log.
- Loại GC và nguyên nhân kích hoạt.
- Các pha GC và thời gian pause.
- Thay đổi heap region/capacity tùy collector và mức log.

Ví dụ minh họa:

~~~text
[12.345s][info][gc] GC(17) Pause Young ... 1800M->420M(4096M) 12.4ms
~~~

Diễn giải:

- Trước GC, heap used khoảng 1800 MB.
- Sau GC, heap used khoảng 420 MB.
- Heap capacity/committed được hiển thị trong ngoặc là khoảng 4096 MB theo format minh họa.
- Pause khoảng 12.4 ms.

Điểm quan trọng: used giảm mạnh nhưng capacity vẫn 4096 MB. Đây là ví dụ điển hình của memory được thu hồi bên trong heap nhưng heap committed vẫn được giữ.

Format thật phụ thuộc collector/JDK. Đừng coi con số trong ngoặc là RSS hoặc tổng memory tiến trình.

### 10.2. JDK 8

HotSpot JDK 8 thường dùng:

~~~bash
java -XX:+PrintGCDetails -XX:+PrintGCDateStamps -Xloggc:gc.log -jar app.jar
~~~

Các cờ và format có thể khác theo vendor/build. Dùng `java -XX:+PrintFlagsFinal -version` để kiểm tra cờ trên runtime thực tế.

### 10.3. So sánh nhiều thời điểm

Lấy mẫu ở các mốc:

1. Sau khi JVM khởi động.
2. Sau khi workload tăng tải.
3. Ngay sau một GC lớn.
4. Sau khi tải giảm.
5. Sau một khoảng idle.
6. Khi workload tăng trở lại.

Ghi used, committed, max, RSS và container memory tại từng mốc. Một snapshot đơn lẻ không thể cho biết heap có co lại hay không.

## 11. Chẩn đoán bằng jcmd và Native Memory Tracking

### 11.1. Xem heap

Với HotSpot:

~~~bash
jcmd <pid> GC.heap_info
~~~

Lệnh hiển thị thông tin heap theo collector và phiên bản. Có thể thấy heap capacity, used hoặc region summary. Không phải mọi bản JVM có output giống nhau.

Xem các lệnh khả dụng:

~~~bash
jcmd <pid> help
~~~

### 11.2. Xem JVM flags

~~~bash
jcmd <pid> VM.flags -all
~~~

Tìm:

- `InitialHeapSize`
- `MaxHeapSize`
- `MinHeapSize` nếu runtime hiển thị
- Flags liên quan collector
- Flags periodic GC/uncommit
- Container support và memory percentage flags

### 11.3. Native Memory Tracking

Native Memory Tracking (NMT) có thể giúp phân loại một phần native memory của HotSpot. Phải bật NMT lúc khởi động:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Nếu cần so sánh theo thời gian, có thể lấy baseline rồi xem diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT có overhead và không bao quát mọi allocation của thư viện native bên thứ ba. Không coi tổng NMT là phép đo hoàn hảo của RSS hoặc container memory. Chỉ bật mức detail cần thiết trong môi trường phù hợp.

## 12. Theo dõi bằng JFR và metric

JFR có thể ghi GC events, heap summary, allocation, thread và một số thông tin runtime memory tùy JDK/profile.

Bắt recording:

~~~bash
jcmd <pid> JFR.start name=memory-return settings=profile duration=120s filename=memory-return.jfr
~~~

Xem tổng quan:

~~~bash
jfr summary memory-return.jfr
jfr metadata memory-return.jfr
~~~

Tìm các event GC/heap summary có trong recording, ví dụ:

~~~bash
jfr print --events jdk.GarbageCollection,jdk.GCHeapSummary memory-return.jfr
~~~

Tên event và field phụ thuộc JDK. Kiểm tra metadata trước khi dùng truy vấn cố định.

JFR giúp tương quan heap usage, GC cycle, allocation và latency theo timeline. Để đánh giá OS memory, vẫn cần metric hệ điều hành hoặc container.

### 12.1. Metric nên thu thập

| Metric | Mục đích |
|---|---|
| Heap used sau GC | Ước lượng live set theo thời điểm |
| Heap committed | Biết JVM đang giữ bao nhiêu heap capacity |
| Heap max | Giới hạn heap |
| RSS/working set | Bộ nhớ resident của tiến trình |
| Container memory current | Memory đang bị tính cho cgroup |
| Metaspace used/committed | Theo dõi class metadata |
| Code Cache used | Theo dõi native code cache |
| Direct buffer used/capacity | Theo dõi buffer ngoài heap |
| Thread count/stack footprint | Phát hiện native stack tăng |
| GC pause/frequency | Đánh giá collector và allocation pressure |

Không chỉ ghi trung bình. Với memory pressure, cần theo dõi peak, slope tăng theo thời gian và các mốc trước/sau khi tải giảm.

## 13. Phân biệt memory leak, heap retention và memory được giữ để tái sử dụng

### 13.1. Heap retention hợp lệ

Sau GC, heap used còn 1 GB và ổn định qua nhiều chu kỳ. Đây có thể là live set hợp lệ của cache, session đang hoạt động hoặc dữ liệu ứng dụng cần giữ.

Không phải mọi object sống lâu đều là leak. Cần đối chiếu với nghiệp vụ, ownership và expected lifetime.

### 13.2. Memory được giữ để tái sử dụng

Heap used giảm từ 2 GB xuống 500 MB nhưng committed vẫn 4 GB. Nếu committed ổn định và không tăng qua các chu kỳ, JVM có thể đang giữ capacity để phục vụ burst tiếp theo.

Đây là trạng thái bình thường trong nhiều workload server.

### 13.3. Heap leak

Dấu hiệu thường gặp:

- Heap used sau GC tăng dần qua nhiều chu kỳ với workload tương tự.
- Live object count hoặc dominator retained size tăng.
- Cache/collection/static registry giữ object không còn cần.
- Heap dump cho thấy đường tham chiếu từ GC roots đến object đáng lẽ đã hết vòng đời.

Dùng heap dump và Path to GC Roots để xác định object nào đang giữ memory.

### 13.4. Native memory leak

Dấu hiệu:

- Heap used sau GC tương đối ổn định.
- RSS hoặc container memory tăng dần.
- NMT category, direct buffer, thread count hoặc native allocator tăng.
- Process có thể bị OOMKilled dù heap chưa chạm Xmx.

Cần điều tra native libraries, direct buffers, JNI, thread stacks, Metaspace và Code Cache.

### 13.5. Heap committed không giảm không chứng minh leak

Committed giữ nguyên sau GC có thể chỉ là chính sách heap sizing. Chỉ khi used/live set tăng không kiểm soát hoặc native memory tăng bất thường mới có cơ sở nghi leak. Đừng kết luận từ một con số committed duy nhất.

## 14. Thực hành: đo bộ nhớ trước và sau GC

Tạo một chương trình thử nghiệm để quan sát heap used và committed:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.ArrayList;
import java.util.List;

public class HeapReturnDemo {
    private static final MemoryMXBean MEMORY =
            ManagementFactory.getMemoryMXBean();

    private static void report(String label) {
        MemoryUsage usage = MEMORY.getHeapMemoryUsage();
        Runtime runtime = Runtime.getRuntime();

        System.out.printf(
                "%s used=%d MB committed=%d MB max=%d MB total=%d MB free=%d MB%n",
                label,
                toMb(usage.getUsed()),
                toMb(usage.getCommitted()),
                toMb(usage.getMax()),
                toMb(runtime.totalMemory()),
                toMb(runtime.freeMemory()));
    }

    private static long toMb(long bytes) {
        return bytes / (1024 * 1024);
    }

    public static void main(String[] args) throws Exception {
        report("startup");

        List<byte[]> allocations = new ArrayList<>();
        for (int i = 0; i < 100; i++) {
            allocations.add(new byte[4 * 1024 * 1024]);
        }

        report("after allocation");

        allocations.clear();
        report("after clear");

        // Chỉ dùng trong chương trình thử nghiệm để quan sát.
        System.gc();
        Thread.sleep(2_000);

        report("after gc request");
        Thread.sleep(30_000);

        report("after idle");
    }
}
~~~

Chương trình giữ các byte array trong list, sau đó clear để bỏ strong reference. Lệnh `System.gc()` chỉ là request/hint; JVM có thể bỏ qua hoặc xử lý theo chính sách. Vì vậy, kết quả phải được diễn giải dựa trên GC log và runtime thực tế.

Chạy với một cấu hình heap có khoảng co giãn:

~~~bash
java -Xms128m -Xmx1g -Xlog:gc*,gc+heap=info HeapReturnDemo
~~~

Thử lại với Xms bằng Xmx:

~~~bash
java -Xms1g -Xmx1g -Xlog:gc*,gc+heap=info HeapReturnDemo
~~~

So sánh:

- Used trước và sau GC.
- Committed heap.
- RSS/working set của tiến trình.
- Số liệu sau thời gian idle.
- Khác biệt giữa hai cấu hình Xms/Xmx.

Kết quả không giống nhau trên mọi collector hoặc JDK. Bài thực hành nhằm quan sát quan hệ giữa các chỉ số, không tạo một output cố định.

## 15. Thực hành với G1 periodic GC và ZGC uncommit

### 15.1. G1

Trên JDK hỗ trợ G1 periodic GC, thử cấu hình interval phù hợp trong môi trường test:

~~~bash
java -XX:+UseG1GC -XX:G1PeriodicGCInterval=5000 -Xms256m -Xmx2g -Xlog:gc*,gc+heap=info -jar app.jar
~~~

Ví dụ này yêu cầu periodic GC theo interval 5 giây trên runtime có hỗ trợ flag. Cần kiểm tra flag và điều kiện hoạt động trên JDK cụ thể; periodic GC không có nghĩa cứ hết đúng 5 giây là chắc chắn uncommit memory.

Quan sát khi ứng dụng idle:

- Có periodic GC hay không.
- Heap used và committed thay đổi ra sao.
- RSS/container memory có giảm hay không.
- Có tác động latency/CPU không.

Không bật periodic GC trong production chỉ để làm biểu đồ RSS đẹp hơn. GC bổ sung có thể tiêu thụ CPU hoặc gây pause trong lúc hệ thống đang cần latency ổn định.

### 15.2. ZGC

Trên HotSpot có ZGC hỗ trợ uncommit, kiểm tra các flag liên quan:

~~~bash
java -XX:+UseZGC -XX:+PrintFlagsFinal -version
~~~

Nếu runtime có `ZUncommit` và `ZUncommitDelay`, có thể thử workload tạo burst rồi idle, sau đó quan sát heap committed và process memory. Không giả định mọi bản ZGC hoặc mọi vendor có cùng mặc định.

### 15.3. Điều kiện so sánh công bằng

Khi so sánh collector:

- Dùng cùng JDK build nếu có thể.
- Giữ cùng Xms/Xmx và workload.
- Ghi rõ collector flags.
- Chờ cùng khoảng idle.
- Đo heap used, committed, RSS và container usage.
- Lặp lại nhiều lần.
- Đo throughput và latency song song.

Không chỉ so sánh RSS cuối cùng. Collector có thể giữ nhiều memory hơn nhưng đạt latency/throughput tốt hơn cho workload; quyết định phải dựa trên yêu cầu hệ thống.

## 16. Quy trình điều tra khi RSS không giảm sau GC

1. **Xác nhận GC đã chạy:** xem GC log hoặc JFR, không dựa riêng vào lời gọi `System.gc()`.
2. **So sánh heap used:** kiểm tra used trước/sau GC và live set qua nhiều chu kỳ.
3. **So sánh committed:** xem JVM có giữ nguyên heap capacity hay đã uncommit.
4. **Kiểm tra Xms/Xmx:** Xms cao có thể ngăn heap co xuống thấp.
5. **Xác định collector/JDK:** kiểm tra khả năng uncommit và periodic GC của runtime cụ thể.
6. **Đo RSS/working set:** dùng công cụ OS cùng timestamp với JVM metrics.
7. **Đo native memory:** xem Metaspace, Code Cache, thread stacks, direct buffers và NMT.
8. **Kiểm tra container:** đọc memory.current, memory.stat và OOM events nếu chạy trong cgroup.
9. **Tìm retention path nếu heap used tăng:** tạo heap dump và dùng dominator tree/Path to GC Roots.
10. **Tìm native growth nếu heap ổn định:** điều tra JNI, allocator, direct buffer và thread count.
11. **Thử thay đổi trong staging:** điều chỉnh Xms, periodic GC hoặc collector flags khi có bằng chứng.
12. **Xác nhận lại:** đo nhiều chu kỳ load-idle và đánh giá cả RSS lẫn latency.

## 17. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| GC xong thì RSS phải giảm | GC thu hồi object trong heap; uncommit và OS page reclaim là bước riêng |
| Heap used bằng heap committed | Used là phần đang dùng; committed là capacity JVM đã commit |
| Heap committed bằng RAM vật lý | Committed là số liệu JVM; RSS do OS đo và còn gồm nhiều vùng khác |
| Xmx là lượng RAM JVM đang dùng | Xmx là giới hạn heap tối đa |
| Reserved nghĩa là đã chiếm toàn bộ RAM | Reserved chủ yếu nói về vùng địa chỉ ảo |
| RSS cao nghĩa Java heap leak | RSS có thể đến từ Metaspace, stack, direct buffer hoặc native allocator |
| Heap used giảm nhưng committed giữ nguyên là leak | Có thể JVM giữ heap để tái sử dụng |
| System.gc() bảo đảm thu hồi và trả RAM | Đây chỉ là request; collector/policy quyết định hành vi |
| Mọi collector đều trả memory giống nhau | Khả năng và thời điểm uncommit phụ thuộc collector, JDK và flags |
| Xms không ảnh hưởng khả năng co heap | Xms đặt mức heap tối thiểu/ban đầu và có thể giới hạn mức co |
| Container memory bằng heap usage | Container accounting gồm nhiều loại memory ngoài heap |
| Direct buffer nằm trong Java heap | Payload direct buffer ở native memory; wrapper nằm trên heap |

## 18. Checklist khi đọc số liệu bộ nhớ JVM

- GC có thực sự chạy trong khoảng thời gian đang điều tra không?
- Heap used giảm bao nhiêu sau GC?
- Heap committed có giảm không?
- Heap max và Xms/Xmx hiện tại là bao nhiêu?
- Collector có hỗ trợ uncommit/periodic memory return trên JDK này không?
- RSS/working set được đo bằng công cụ nào và ở cùng timestamp không?
- Metaspace, Code Cache, thread stack và direct buffer có tăng không?
- Container memory limit và memory.current có tạo áp lực không?
- Heap used sau GC có tăng qua nhiều chu kỳ không?
- Heap dump có retention path bất thường không?
- Native memory tracking có được bật và category nào tăng?
- Thay đổi cấu hình có giữ được latency/throughput mục tiêu không?

## Ghi nhớ

GC thu hồi object để tạo vùng trống có thể tái sử dụng bên trong heap. JVM có thể giữ heap committed để phục vụ allocation tiếp theo, nên heap used giảm không đồng nghĩa committed hoặc RSS giảm. Committed là capacity JVM đã commit; reserved là vùng địa chỉ ảo; RSS/working set là trang resident của toàn tiến trình và còn bao gồm native memory. G1 có periodic GC/uncommit trong các JDK hỗ trợ; ZGC có khả năng uncommit vùng heap không dùng, nhưng hành vi phụ thuộc phiên bản, flags, Xms và workload. Khi RSS không giảm, hãy đo đồng thời heap used, committed, max, RSS, container memory, Metaspace, Code Cache, thread và direct buffers. Chỉ kết luận memory leak khi có xu hướng tăng không hợp lý và bằng chứng về object/native allocation bị giữ lâu, không dựa vào một snapshot committed hoặc RSS.

