# OutOfMemoryError do Metaspace hoặc compressed class space

## Mục tiêu bài học

JVM có thể ném OutOfMemoryError dù Java heap vẫn còn nhiều dung lượng. Một nguyên nhân là vùng native memory dùng cho metadata của class đã chạm giới hạn. Trên HotSpot, lỗi thường xuất hiện dưới dạng **java.lang.OutOfMemoryError: Metaspace** hoặc **java.lang.OutOfMemoryError: Compressed class space**.

Metaspace lưu metadata mô tả class và method. Khi bật compressed class pointers, HotSpot còn dùng một vùng địa chỉ riêng gọi là Compressed Class Space để lưu metadata liên quan tới class pointers. Hai vùng có liên quan nhưng không phải cùng một giới hạn. Tăng heap bằng **-Xmx** không tự giải quyết được Metaspace OOME; tăng MaxMetaspaceSize cũng không nhất thiết giải quyết được Compressed Class Space đã cạn.

Nguyên nhân có thể là ứng dụng thực sự nạp quá nhiều class, tạo class động không giới hạn, giữ classloader sau khi undeploy, hoặc đặt giới hạn metadata quá thấp so với workload. Cũng có thể native memory của process đã cạn do các vùng khác. Muốn phân biệt cần xem class loading/unloading, classloader statistics, Metaspace pool, NMT và heap references tới classloader.

Bài học này hướng dẫn cách hiểu hai loại OOME, điều tra xu hướng metadata, nhận diện classloader leak và chọn cấu hình phù hợp. Bạn sẽ học cách thu thập bằng chứng trước khi tăng giới hạn, đồng thời tránh những biện pháp làm lỗi quay lại hoặc khiến container hết memory.

Sau bài học, bạn có thể:

- Phân biệt Java heap, Metaspace và Compressed Class Space.
- Giải thích vì sao Metaspace OOME có thể xảy ra khi heap còn trống.
- Phân biệt MetaspaceSize, MaxMetaspaceSize và CompressedClassSpaceSize.
- Nhận diện class loading tăng bất thường, classloader leak và dynamic class generation.
- Hiểu điều kiện class unloading và vai trò của classloader reachability.
- Đọc ClassLoadingMXBean, MemoryPoolMXBean và NMT.
- Dùng jcmd, JFR và heap dump để tìm classloader giữ metadata.
- Phân biệt tăng trưởng hợp lệ với leak kéo dài qua nhiều chu kỳ workload.
- Đặt giới hạn metadata có headroom và phù hợp container memory.
- Lập quy trình xử lý incident và xác minh sau khi thay đổi.

## 1. Metaspace nằm ở đâu trong bộ nhớ JVM?

### 1.1. Heap và metadata là hai vùng khác nhau

Java heap lưu object instances và các object được ứng dụng tạo ra. Metaspace là vùng native memory HotSpot sử dụng cho metadata của class, chẳng hạn cấu trúc mô tả class, method, field, constant pool và thông tin runtime liên quan.

Mỗi class được nạp thường có một đối tượng java.lang.Class (class mirror) trên Java heap, đồng thời có metadata tương ứng trong Metaspace. Hai phần này liên quan tới cùng class nhưng nằm ở hai miền memory khác nhau.

Do đó, dashboard heap không cho biết toàn bộ dung lượng metadata. Heap used có thể ổn định trong khi Metaspace tăng.

### 1.2. Từ PermGen đến Metaspace

Trước Java 8, HotSpot dùng Permanent Generation (PermGen) cho một số class metadata. Từ Java 8, PermGen được loại bỏ và metadata được chuyển sang Metaspace, dùng native memory.

Hệ quả:

- Các flag cũ như -XX:PermSize và -XX:MaxPermSize không còn là cách cấu hình phù hợp cho Metaspace trên Java 8+.
- Metaspace có thể tăng theo lượng metadata cần thiết, subject to native memory và các giới hạn được cấu hình.
- Heap sizing và metadata sizing phải được xem xét riêng.
- Process có thể vượt container memory limit dù heap chưa đạt Xmx.

### 1.3. Metadata tăng khi nào?

Metadata thường tăng khi:

- Ứng dụng nạp thêm class trong startup hoặc warm-up.
- Framework quét classpath và khởi tạo proxy.
- Runtime tạo class qua bytecode generation.
- Nhiều module/plugin được nạp bằng classloader riêng.
- Ứng dụng triển khai hoặc reload nhiều lần.
- Classloader cũ vẫn còn được tham chiếu sau undeploy.
- Một tenant/request tạo class riêng mà cache không tái sử dụng.

Một lần tăng trong startup có thể là bình thường. Điều đáng lo là class count hoặc metadata tiếp tục tăng qua các chu kỳ workload tương đương, trong khi classloader cũ đáng lẽ phải được giải phóng.

## 2. Metaspace và Compressed Class Space

### 2.1. Metaspace

Metaspace chứa class metadata trong native memory. Nó có thể được mở rộng khi JVM cần thêm metadata và còn khả năng cấp phát trong giới hạn.

Flag -XX:MaxMetaspaceSize đặt giới hạn tối đa cho Metaspace. Nếu metadata cần vượt giới hạn này và JVM không thể thu hồi đủ metadata, có thể xuất hiện:

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Nếu không đặt MaxMetaspaceSize, Metaspace không có một cap nhỏ cố định do flag này áp đặt, nhưng vẫn bị giới hạn bởi native memory, OS/container memory limit và khả năng cấp phát thực tế.

### 2.2. Compressed Class Space

Trên một số cấu hình 64-bit, HotSpot dùng compressed class pointers để biểu diễn class pointers bằng dạng nén. Khi tính năng này được bật, JVM dành một vùng address space riêng cho Compressed Class Space.

Nếu vùng này cạn, có thể gặp:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

Flag -XX:CompressedClassSpaceSize cấu hình kích thước vùng Compressed Class Space được reserve cho compressed class pointers. Đây là giới hạn riêng cần xem cùng MaxMetaspaceSize.

Tăng MaxMetaspaceSize không nhất thiết giải quyết lỗi Compressed Class Space nếu chính vùng compressed class space đã hết capacity.

### 2.3. Hai lỗi không đồng nghĩa

| Dấu hiệu | Vùng cần điều tra trước | Cấu hình liên quan |
|---|---|---|
| OutOfMemoryError: Metaspace | Metadata trong Metaspace và native memory | MaxMetaspaceSize, native headroom |
| OutOfMemoryError: Compressed class space | Compressed Class Space | CompressedClassSpaceSize, UseCompressedClassPointers |

Hai vùng có liên hệ trong cơ chế quản lý metadata của HotSpot, nhưng không được coi là cùng một con số. Đọc message OOME chính xác và kiểm tra flags đang chạy.

### 2.4. Compressed class pointers khác compressed oops

Compressed class pointers là cơ chế nén class pointers. Compressed oops là cơ chế nén ordinary object references. Đây là hai tính năng khác nhau.

Không suy luận Compressed Class Space chỉ từ flag -XX:+UseCompressedOops. Hãy kiểm tra UseCompressedClassPointers và CompressedClassSpaceSize trực tiếp.

### 2.5. Reserved và committed

Vùng Compressed Class Space có thể được reserve trước trong virtual address space, trong khi chỉ một phần được commit hoặc trở thành resident.

- Reserved: vùng địa chỉ được dành.
- Committed: vùng được JVM commit theo accounting của runtime.
- Resident: page hiện đang ở RAM theo OS accounting.

Không dùng reserved size như thể đó là lượng RAM đã tiêu thụ. Khi điều tra container OOM, cần xem RSS/cgroup memory cùng với NMT.

## 3. Hiểu các flag cấu hình quan trọng

### 3.1. MaxMetaspaceSize

Flag -XX:MaxMetaspaceSize=<size> đặt giới hạn tối đa cho Metaspace. Ví dụ:

~~~bash
-XX:MaxMetaspaceSize=512m
~~~

Đây chỉ là ví dụ cú pháp, không phải khuyến nghị dùng 512 MiB cho mọi ứng dụng. Giá trị phù hợp phụ thuộc số class, framework, classloader, dynamic generation, workload và JDK.

Giới hạn quá thấp có thể gây OOME trong startup hoặc khi tải tăng. Giới hạn quá cao có thể để metadata tăng chiếm hết native memory/container headroom trước khi process có cơ hội thất bại có kiểm soát.

### 3.2. MetaspaceSize

Flag -XX:MetaspaceSize=<size> không phải hard maximum. Đây là ngưỡng ban đầu liên quan tới việc JVM kích hoạt garbage collection để thu hồi class metadata; JVM có thể điều chỉnh ngưỡng theo hành vi runtime.

Nhầm MetaspaceSize với MaxMetaspaceSize dẫn tới cấu hình sai. Khi gặp OOME, không tăng MetaspaceSize với kỳ vọng nó sẽ nâng trần metadata.

### 3.3. CompressedClassSpaceSize

Flag -XX:CompressedClassSpaceSize=<size> cấu hình vùng compressed class space khi compressed class pointers được dùng. Ví dụ:

~~~bash
-XX:CompressedClassSpaceSize=1g
~~~

Giá trị ví dụ chỉ minh họa. Kiểm tra JDK, address space, heap configuration và flag ergonomics. Vùng được reserve lớn hơn không có nghĩa JVM ngay lập tức dùng toàn bộ physical memory, nhưng vẫn có ảnh hưởng tới virtual address layout và cấu hình process.

### 3.4. UseCompressedClassPointers

Flag -XX:+UseCompressedClassPointers bật compressed class pointers; -XX:-UseCompressedClassPointers tắt. Default và khả năng bật/tắt phụ thuộc JDK, architecture, heap size và VM ergonomics.

Không tắt compressed class pointers chỉ để né lỗi mà chưa đo tác động. Việc tắt có thể thay đổi layout và tăng kích thước reference/metadata pointer, làm tăng memory footprint hoặc thay đổi hiệu năng.

### 3.5. Class unloading

Flag -XX:+ClassUnloading và các flag liên quan kiểm soát khả năng unload class tùy collector/JDK. Không mặc định flag có cùng default ở mọi runtime.

Flag -Xnoclassgc tắt class garbage collection/unloading trong HotSpot. Nếu class unloading bị tắt, metadata của class đã nạp có thể không được thu hồi trong suốt vòng đời process. Chỉ dùng khi có lý do đặc biệt và hiểu rõ hệ quả.

Kiểm tra flags hiệu lực bằng:

~~~bash
jcmd <pid> VM.flags
~~~

Hoặc khởi chạy JVM với cách in flags phù hợp JDK:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

Output cần được đọc trong context của đúng vendor/build và process thực tế.

### 3.6. Không cấu hình theo một con số chung

Trước khi thay đổi flag, đo:

- Metaspace used/committed theo thời gian.
- Compressed Class Space used/committed.
- Số class hiện đang loaded và unloaded.
- Số classloader và số class theo loader.
- NMT Class category.
- RSS/cgroup memory và native headroom.
- Mức tăng sau startup, warm-up và workload steady state.

Sau đó đặt headroom theo biến động thực tế và giới hạn tổng memory của process/container.

## 4. Classloader và vòng đời class metadata

### 4.1. Metadata gắn với classloader

HotSpot quản lý metadata theo các cấu trúc gắn với classloader, thường được biểu diễn qua ClassLoaderData. Các class do một loader định nghĩa được quản lý trong context của loader đó.

Khi loader không còn reachable và điều kiện unloading được đáp ứng, JVM có thể unload các class do loader định nghĩa và thu hồi metadata tương ứng. Việc này thường diễn ra trong một GC cycle hỗ trợ class unloading.

### 4.2. Điều kiện để class có thể unload

Một class không được unload chỉ vì ứng dụng không còn gọi method của nó. Về cơ bản, classloader định nghĩa class phải có thể được thu hồi và không còn reference sống giữ loader/classes lại.

Các object/class metadata có thể tạo thành một reference graph vòng tròn; cycle không ngăn GC thu hồi nếu toàn bộ graph không còn reachable từ GC roots. Nhưng chỉ một reference mạnh từ root cũng có thể giữ cả loader và các class của nó.

Các yếu tố cần xem:

- Classloader còn được giữ bởi static field/global registry không?
- Thread hoặc ThreadLocal có giữ class/loader không?
- Context ClassLoader của thread có trỏ tới loader cũ không?
- Executor hoặc scheduled task còn chạy không?
- MBean, JDBC driver, logging registry hoặc shutdown hook có giữ object của ứng dụng không?
- MethodHandle, reflection object, proxy hoặc callback có còn được giữ không?

### 4.3. Unloading không đồng nghĩa với URLClassLoader.close

URLClassLoader.close() đóng các JAR/resource mà loader đã mở theo contract của API. Nó không tự động unload các class đã được load và không làm loader unreachable.

Muốn class được unload, ứng dụng phải giải phóng các reference giữ loader và class graph. Close tài nguyên và giải phóng classloader là hai nhiệm vụ khác nhau.

### 4.4. Classloader graph

~~~text
GC Root
  |
  +--> Application static registry
          |
          +--> Plugin instance
                  |
                  +--> Plugin Class
                          |
                          +--> Defining ClassLoader
                                  |
                                  +--> Other classes / metadata

Thread
  |
  +--> contextClassLoader --------------------+
                                              |
ThreadLocal / executor task -----------------+
                                              |
                                              v
                                      Old ClassLoader
                                      remains reachable
~~~

Sơ đồ minh họa một số đường giữ loader. Khi một đường reference mạnh còn tồn tại, loader có thể không được thu hồi.

## 5. Nguyên nhân phổ biến của Metaspace OOME

### 5.1. Classloader leak sau redeploy

Trong application server hoặc plugin system, mỗi lần deploy có thể tạo một classloader mới. Nếu loader cũ còn bị giữ bởi static registry, thread, MBean hoặc library cache, class metadata của deployment cũ không được unload.

Pattern điển hình:

1. Deploy version A tạo loader A.
2. Request tạo object/class thuộc loader A.
3. Undeploy A nhưng thread/registry vẫn giữ object.
4. Deploy version B tạo loader B.
5. Lặp lại qua nhiều lần redeploy.
6. Metaspace và số loader tăng theo thời gian.

### 5.2. Dynamic class generation không giới hạn

Framework có thể tạo class khi dùng:

- Proxy generation.
- Bytecode enhancement.
- ORM entity proxies.
- Dependency injection/AOP proxies.
- Scripting engines.
- Expression compilers.
- Runtime schema/code generation.
- Serialization/deserialization code generation.

Dynamic generation không tự động là leak. Vấn đề xuất hiện khi mỗi request/tenant/input tạo class mới mà không tái sử dụng hoặc loader chứa class không thể được thu hồi.

Kiểm tra cache key, class naming, loader ownership và số class được tạo theo workload.

### 5.3. Classloader tạo theo request hoặc tenant

Tạo một classloader mới cho mỗi request thường là dấu hiệu thiết kế cần xem xét. Nếu loader có vòng đời dài hơn request hoặc bị giữ bởi executor/cache, class count có thể tăng theo traffic.

Nếu cần isolation theo tenant/plugin, hãy xác định rõ lifecycle, giới hạn số loader, unload strategy và resource cleanup.

### 5.4. Thread context classloader

Thread có thể giữ context classloader:

~~~java
Thread.currentThread().setContextClassLoader(pluginLoader);
~~~

Nếu thread được trả về pool nhưng context classloader không được khôi phục, thread sống lâu có thể giữ plugin loader qua nhiều lần redeploy.

Pattern an toàn là lưu loader cũ, đặt loader tạm trong scope cần thiết rồi khôi phục trong finally:

~~~java
Thread thread = Thread.currentThread();
ClassLoader previous = thread.getContextClassLoader();

try {
    thread.setContextClassLoader(pluginLoader);
    runPluginTask();
} finally {
    thread.setContextClassLoader(previous);
}
~~~

Đoạn code minh họa việc khôi phục context loader. Cần xử lý thêm cancellation và exception theo contract của task.

### 5.5. ThreadLocal giữ class hoặc loader

ThreadLocal trên thread pool có thể giữ object thuộc plugin loader. Nếu task kết thúc nhưng không remove value, thread pool worker vẫn giữ object và loader.

Trong scope thích hợp:

~~~java
try {
    pluginContext.set(context);
    runTask();
} finally {
    pluginContext.remove();
}
~~~

Không chỉ kiểm tra ThreadLocal của ứng dụng; framework, logging, security context và tracing library cũng có thể có thread-local state.

### 5.6. Global registries và callbacks

Các registry tồn tại lâu có thể giữ object của loader ngắn hạn:

- MBeanServer registrations.
- JDBC DriverManager registrations.
- Logging framework registries.
- Shutdown hooks.
- Timer/executor tasks.
- ServiceLoader/provider caches.
- Static listener lists.
- Metrics registries và callback closures.
- Native library callbacks.

Khi undeploy, cần deregister/unregister theo contract của từng API. Chỉ xóa static field trong application không đủ nếu một thư viện toàn cục còn giữ callback.

### 5.7. Class unloading bị tắt hoặc không diễn ra

Nếu class unloading bị tắt, metadata không được thu hồi như mong đợi. Một số collector/JDK có behavior hoặc flag khác nhau đối với class unloading.

Kiểm tra flags hiệu lực và tài liệu collector hiện tại. Không suy luận chỉ từ một Full GC đã chạy; xác minh có class unload events và số loaded classes giảm hay không.

### 5.8. Workload hợp lệ nhưng giới hạn quá thấp

Một ứng dụng có nhiều framework, generated classes hoặc plugin hợp lệ có thể cần Metaspace lớn. Nếu workload ổn định, số class ổn định và không có loader retention, OOME có thể do giới hạn cấu hình thấp.

Trong trường hợp này, tăng giới hạn có kiểm soát có thể phù hợp, nhưng phải tính cả native/container headroom.

### 5.9. Native memory exhaustion

Metaspace sử dụng native memory. Nếu process gần chạm cgroup memory limit hoặc OS không cấp phát được native pages, JVM có thể gặp lỗi allocation dù MaxMetaspaceSize chưa đạt.

Đối chiếu NMT, RSS, cgroup metrics, direct buffers, thread stacks, code cache và native libraries. Không coi mọi message Metaspace là bằng chứng duy nhất của classloader leak.

## 6. Phân biệt growth hợp lệ với leak

### 6.1. Growth trong startup và warm-up

Khi JVM khởi động, framework nạp class, tạo proxy, quét annotations và khởi tạo runtime. Metaspace thường tăng rồi đạt plateau.

Đây có thể là behavior hợp lệ nếu:

- Loaded class count tăng mạnh lúc đầu rồi ổn định.
- Classloader count ổn định sau startup.
- Metaspace used/committed đạt plateau.
- Redeploy/reload không làm số loader tăng mãi.
- RSS/container memory còn headroom.

### 6.2. Leak qua nhiều chu kỳ

Pattern đáng nghi:

- Sau mỗi redeploy, loaded class count không trở về gần baseline.
- Số classloader cũ tăng dần.
- Metaspace used sau GC tăng qua từng chu kỳ.
- NMT Class category tăng đều.
- Heap dump cho thấy classloader cũ còn reachable từ GC roots.
- RSS/native memory tăng cùng xu hướng.

Một snapshot đơn lẻ không đủ để xác nhận leak. Cần nhiều mốc có workload và thời gian cooldown tương đương.

### 6.3. Phân biệt used và committed

Metaspace committed có thể giữ cao sau khi class metadata được unload vì allocator có thể giữ chunks để tái sử dụng. Vì vậy:

- Used giảm nhưng committed không giảm ngay không nhất thiết là leak.
- Used tăng liên tục sau các chu kỳ tương đương đáng lo hơn.
- Committed plateau có thể là allocator reuse.
- RSS có thể giữ cao do native allocator hoặc OS residency.

Đọc cả used, committed và classloader count, không chỉ một metric.

### 6.4. Class count không phải byte count

Hai class có thể dùng metadata khác nhau. Class có method/field/constant pool phức tạp có footprint khác class nhỏ. Class count tăng là tín hiệu, không phải phép đo chính xác Metaspace bytes.

Cũng cần phân biệt current loaded class count với total loaded class count tích lũy từ lúc JVM start.

## 7. Thu thập dữ liệu bằng Java management APIs

### 7.1. ClassLoadingMXBean

ClassLoadingMXBean cung cấp số class hiện đang loaded, tổng class đã loaded và số class đã unloaded.

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

ClassLoadingMXBean bean =
    ManagementFactory.getClassLoadingMXBean();

System.out.printf(
    "loaded=%d totalLoaded=%d unloaded=%d%n",
    bean.getLoadedClassCount(),
    bean.getTotalLoadedClassCount(),
    bean.getUnloadedClassCount()
);
~~~

Diễn giải:

- getLoadedClassCount(): số class đang loaded tại thời điểm đọc.
- getTotalLoadedClassCount(): tổng class đã được load kể từ khi JVM start.
- getUnloadedClassCount(): tổng class đã unload kể từ khi JVM start.

Lấy delta theo thời gian để xem class load/unload rate. Không lấy totalLoaded làm số class đang sống.

### 7.2. MemoryPoolMXBean

Có thể đọc pool metadata:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryUsage;

for (MemoryPoolMXBean pool :
        ManagementFactory.getMemoryPoolMXBeans()) {
    String name = pool.getName();

    if (name.toLowerCase().contains("meta")
            || name.toLowerCase().contains("class")) {
        MemoryUsage usage = pool.getUsage();
        MemoryUsage peak = pool.getPeakUsage();

        if (usage != null) {
            System.out.printf(
                "%s used=%d committed=%d max=%d peakUsed=%d%n",
                name,
                usage.getUsed(),
                usage.getCommitted(),
                usage.getMax(),
                peak == null ? -1 : peak.getUsed()
            );
        }
    }
}
~~~

Pool names phụ thuộc JDK. Có thể thấy Metaspace và Compressed Class Space riêng. Ghi đúng tên và số liệu thực tế thay vì hard-code giả định.

### 7.3. Lấy sample theo chu kỳ

Thu thập các metric sau mỗi khoảng thời gian phù hợp:

- Current loaded classes.
- Total loaded/unloaded counters.
- Metaspace used/committed.
- Compressed Class Space used/committed.
- Heap used/committed.
- RSS/cgroup memory.
- Uptime và workload phase.

Tránh poll quá dày. Một sample mỗi vài chục giây hoặc mỗi phút thường đủ để nhìn trend trong incident, tùy tốc độ growth và khả năng của monitoring.

### 7.4. Cảnh báo theo trend

Một cảnh báo hữu ích có thể kết hợp:

- Metaspace used tăng liên tục trong nhiều cửa sổ.
- Current loaded classes tăng không plateau.
- Class unload rate thấp bất thường.
- NMT Class committed tăng.
- Headroom tới MaxMetaspaceSize hoặc container limit giảm.

Không chỉ cảnh báo khi chạm 90% một lần; dùng slope và thời gian dự kiến tới exhaustion để có thời gian điều tra.

## 8. Chẩn đoán bằng jcmd

Các diagnostic command có thể khác theo JDK/vendor. Trước khi dùng, kiểm tra:

~~~bash
jcmd <pid> help
~~~

### 8.1. Xem Metaspace

Trên HotSpot có hỗ trợ command tương ứng:

~~~bash
jcmd <pid> VM.metaspace
~~~

Output có thể hiển thị used/committed/reserved và phân bố theo loader/chunk tùy JDK và options. Đọc header/help của runtime hiện tại.

### 8.2. Xem classloader statistics

~~~bash
jcmd <pid> VM.classloader_stats
~~~

Command này có thể cung cấp thống kê theo classloader như loader type, số class, chunk usage và metadata usage tùy phiên bản.

Dùng để tìm loader có số class hoặc footprint lớn. Một loader lớn không tự động là leak; cần biết nó còn cần tồn tại hay không.

### 8.3. Xem VM flags và command line

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Kiểm tra:

- MaxMetaspaceSize.
- MetaspaceSize.
- CompressedClassSpaceSize.
- UseCompressedClassPointers.
- Class unloading flags.
- NativeMemoryTracking mode.
- Các flag liên quan heap/collector.

Giá trị hiệu lực của process quan trọng hơn cấu hình trong file deployment chưa chắc đã được áp dụng.

### 8.4. Xem heap info

~~~bash
jcmd <pid> GC.heap_info
~~~

Heap info giúp đặt metadata usage cạnh heap state. Heap còn trống không loại trừ Metaspace exhaustion.

### 8.5. NMT summary và diff

NMT cần được bật khi JVM khởi động, ví dụ:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Sau đó:

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Category Class có thể giúp theo dõi Metaspace-related native memory. NMT có overhead và không theo dõi đầy đủ mọi native allocation bên ngoài HotSpot.

### 8.6. Không chạy command nặng tùy tiện

Một số command có thể cần safepoint hoặc tạo output lớn. Đọc trợ giúp của đúng command và đánh giá impact. Không lấy heap dump hoặc detail output liên tục trong production chỉ để xem trend.

## 9. JFR và class loading/unloading events

### 9.1. Vai trò của JFR

Java Flight Recorder có thể ghi event liên quan class loading/unloading, GC và runtime behavior. Event availability, fields, threshold và default settings phụ thuộc JDK.

Các event có thể gặp gồm:

- jdk.ClassLoad.
- jdk.ClassUnload.
- Event tổng hợp Metaspace liên quan GC trên một số JDK.
- GC events và heap summary.
- Thread lifecycle events.

Kiểm tra recording metadata để xác nhận event có trong JDK và được bật.

### 9.2. Recording có thời hạn

Ví dụ:

~~~bash
jcmd <pid> JFR.start name=metaspace settings=profile duration=120s filename=metaspace.jfr
~~~

Kiểm tra cú pháp bằng:

~~~bash
jcmd <pid> help JFR.start
jcmd <pid> JFR.check
~~~

Profile settings có thể tăng event volume và overhead. Chọn thời lượng đủ bắt được chu kỳ load/unload và không ghi vô hạn.

### 9.3. Đọc summary và event metadata

~~~bash
jfr summary metaspace.jfr
jfr metadata metaspace.jfr
~~~

Summary cho biết event counts và recording duration. Metadata cho biết event fields có trong file.

### 9.4. In class load/unload events

~~~bash
jfr print --events jdk.ClassLoad,jdk.ClassUnload metaspace.jfr
~~~

Nếu event name không có trong JDK hiện tại, dùng metadata để tìm event tương ứng. Phân tích:

- Class name.
- Defining classloader.
- Timestamp.
- Event thread.
- Class unload occurrence.
- Sự tương quan với deploy/reload hoặc workload.

### 9.5. JFR không thay thế heap dump

JFR cho biết class được load/unload theo thời gian nhưng không luôn giải thích đầy đủ object nào đang giữ classloader. Nếu nghi leak, heap dump và GC roots có thể cần thiết để tìm reference path.

## 10. Heap dump và tìm classloader bị giữ

### 10.1. Khi nào cần heap dump?

Dùng heap dump khi classloader statistics cho thấy loader cũ còn tồn tại hoặc Metaspace used không giảm sau các chu kỳ có thể unload.

Heap dump giúp tìm:

- ClassLoader instances.
- Class objects và instances thuộc loader.
- Static references.
- Thread context classloader.
- ThreadLocal values.
- Executor/task queues.
- MBean/listener/registry references.
- Dominator tree và retained heap.

Heap dump không chứa toàn bộ native Metaspace như một object graph Java; nó giúp tìm Java references giữ loader, từ đó giải thích vì sao metadata không thể unload.

### 10.2. Tạo dump có kế hoạch

Ví dụ:

~~~bash
jcmd <pid> GC.heap_dump /secure-diagnostics/metaspace-incident.hprof
~~~

Kiểm tra command help và impact trên đúng JDK. Heap dump có thể lớn, cần storage, I/O và có thể gây pause. File có thể chứa dữ liệu nhạy cảm; giới hạn quyền truy cập và retention.

### 10.3. Phân tích trong heap analyzer

Trong công cụ phân tích heap:

1. Tìm các object classloader.
2. Nhóm theo classloader type/name.
3. So sánh số class và retained size.
4. Xác định loader thuộc deployment/plugin nào.
5. Xem Path to GC Roots.
6. Tìm static registry, thread, ThreadLocal, MBean hoặc executor giữ loader.
7. Xác minh reference có thể được giải phóng bằng lifecycle cleanup không.

### 10.4. Đọc dominator tree

Một classloader có retained heap lớn có thể giữ nhiều class mirrors, instances và object graph. Nhưng retained heap không bằng Metaspace bytes; đây là dung lượng heap có thể được thu hồi nếu dominator đó trở nên unreachable.

Dùng heap analyzer để xác định owner/reference path, không chuyển retained heap thành dự báo chính xác về native metadata.

### 10.5. WeakReference và kiểm thử unload

Trong test có kiểm soát, có thể giữ WeakReference tới classloader sau undeploy, giải phóng references, rồi quan sát sau GC cycles. Đây chỉ là kiểm tra hỗ trợ; GC timing không deterministic và việc WeakReference chưa cleared ngay không tự chứng minh leak.

Không dùng vòng lặp System.gc() trong production để ép class unloading. Dùng controlled test và quan sát class unload events.

## 11. Các pattern classloader leak và cách khắc phục

### 11.1. Context ClassLoader không được khôi phục

Nguyên nhân: thread pool worker sống lâu, task đổi context classloader nhưng không trả lại loader cũ.

Khắc phục: save/restore trong finally, hoặc dùng task wrapper quản lý context classloader theo scope.

### 11.2. ThreadLocal không được remove

Nguyên nhân: ThreadLocal value giữ plugin object/class trên worker thread.

Khắc phục: remove trong finally; kiểm tra cả framework thread-local và context propagation.

### 11.3. Executor hoặc timer không shutdown

Nguyên nhân: plugin tạo executor/timer và thread tiếp tục chạy sau undeploy.

Khắc phục: đóng executor theo lifecycle, hủy scheduled tasks, chờ termination có timeout và khôi phục thread context classloader.

### 11.4. Global registry không deregister

Nguyên nhân: plugin đăng ký MBean, JDBC driver, listener hoặc callback vào registry toàn cục.

Khắc phục: unregister/deregister khi undeploy; dùng API cleanup tương ứng và xác minh registry không còn reference.

### 11.5. Static cache giữ class hoặc Method

Nguyên nhân: cache sống lâu giữ Class, Method, MethodHandle, proxy hoặc metadata thuộc loader cũ.

Khắc phục: scope cache theo loader, xóa khi unload, dùng weak/soft references chỉ khi semantics phù hợp. Weak reference không thay thế lifecycle cleanup.

### 11.6. Dynamic class generation không tái sử dụng

Nguyên nhân: tạo class mới cho từng expression, tenant, request hoặc schema mà loader không được thu hồi.

Khắc phục:

- Reuse generated classes khi input tương đương.
- Giới hạn cache size và key cardinality.
- Dùng classloader lifecycle rõ ràng.
- Tránh tạo loader theo request nếu không cần isolation.
- Theo dõi class generation rate.

### 11.7. Classloader giữ bởi native callback

Native library có thể giữ global JNI reference tới object hoặc class thuộc loader cũ. Khắc phục cần unregister callback, delete global references và detach native lifecycle theo JNI contract.

Heap dump có thể không giải thích toàn bộ native ownership; cần kết hợp native library instrumentation.

## 12. Phân biệt Metaspace OOME với các lỗi memory khác

| Error hoặc metric | Vùng/khả năng | Dấu hiệu cần kiểm tra |
|---|---|---|
| OutOfMemoryError: Java heap space | Java heap | Heap occupancy, allocation, retained objects |
| OutOfMemoryError: Metaspace | Class metadata/native memory | Metaspace used, classloader stats, NMT Class |
| OutOfMemoryError: Compressed class space | Compressed Class Space | Class space usage, CompressedClassSpaceSize |
| OutOfMemoryError: Direct buffer memory | Direct buffers | BufferPoolMXBean, direct memory limits |
| OutOfMemoryError: unable to create native thread | OS/native thread resources | Thread count, stack reservation, OS limits |
| Container OOMKilled | Cgroup/process memory | memory.current/events, RSS, native categories |
| Native allocation failure | Native memory/OS | NMT, RSS/PSS, allocator/library stats |

Một process có thể gặp nhiều áp lực đồng thời. Ví dụ, classloader leak làm Metaspace tăng, đồng thời thread leak làm native stack tăng; container có thể OOM trước khi Metaspace chạm MaxMetaspaceSize.

## 13. Quy trình điều tra Metaspace OOME

### Bước 1: Bảo toàn thông tin lỗi

Ghi nguyên văn OOME message, stack trace, timestamp, PID, process start time, JDK vendor/version, JVM flags và deployment version.

Phân biệt message Metaspace với Compressed class space. Không gộp hai loại thành một lỗi chung.

### Bước 2: Kiểm tra giới hạn hiệu lực

Thu:

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.command_line
~~~

Ghi MaxMetaspaceSize, MetaspaceSize, CompressedClassSpaceSize, UseCompressedClassPointers, class unloading flags và NMT mode.

### Bước 3: Đọc pool metrics và class counters

Lấy:

- Metaspace used/committed/max.
- Compressed Class Space used/committed/max.
- Current loaded classes.
- Total loaded classes.
- Unloaded classes.
- Heap used/committed.
- RSS và cgroup memory.

Xác định metadata tăng nhanh hay đã đạt plateau.

### Bước 4: Lấy classloader statistics

Dùng command có sẵn trong JDK:

~~~bash
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
~~~

Nếu command không có, xem danh sách command được runtime hỗ trợ và dùng JMX/JFR hoặc công cụ tương ứng. Không giả định mọi vendor/version có cùng command.

### Bước 5: So sánh NMT baseline/diff

Nếu NMT đã được bật từ startup:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Xem category Class và các category native khác. NMT không thay thế heap analysis và không bao phủ mọi native library allocation.

### Bước 6: Xem class load/unload rate

Dùng ClassLoadingMXBean và JFR events. Đặt các mốc cạnh deploy, plugin reload, tenant activity và dynamic generation.

Nếu totalLoaded tăng nhưng currentLoaded ổn định và unload tăng tương ứng, đó có thể là churn hợp lệ. Nếu currentLoaded và loader count tăng qua mỗi chu kỳ, điều tra retention.

### Bước 7: Thu heap dump khi có giả thuyết

Nếu nghi classloader leak, lập kế hoạch heap dump để tìm loader cũ và Path to GC Roots. Đánh giá pause, dung lượng, quyền truy cập và dữ liệu nhạy cảm trước khi capture.

### Bước 8: Sửa lifecycle hoặc giới hạn generation

Ưu tiên giải phóng reference, dừng thread/executor, deregister registry, cleanup JNI global references hoặc reuse generated classes. Tăng cap chỉ khi đã xác định workload cần thêm metadata và không có leak.

### Bước 9: Xác minh qua nhiều chu kỳ

Chạy cùng workload/deploy cycles. Kiểm tra classloader count, loaded/unloaded counters, Metaspace used, NMT Class và RSS sau cooldown.

### Bước 10: Đặt alert và headroom

Thiết lập cảnh báo theo slope và headroom tới giới hạn, không chỉ chờ OOME. Ghi lại baseline sau startup để so sánh các lần release sau.

## 14. Ví dụ: OOME sau nhiều lần redeploy

Giả sử một application server gặp Metaspace OOME sau nhiều lần redeploy:

| Metric | Sau startup | Sau redeploy lần 1 | Sau lần 5 |
|---|---:|---:|---:|
| Current loaded classes | 18.000 | 27.000 | 63.000 |
| Total loaded classes | 18.000 | 36.000 | 108.000 |
| Unloaded classes | 0 | 9.000 | 45.000 |
| Metaspace used | 180 MiB | 260 MiB | 610 MiB |
| Classloader count | 8 | 14 | 34 |

Số liệu minh họa. Current loaded classes và loader count tiếp tục tăng qua các lần redeploy, dù một phần class đã unload. Cần:

1. Lấy VM.classloader_stats và xác định loader cũ.
2. Tìm Path to GC Roots trong heap dump.
3. Kiểm tra context classloader của pool threads.
4. Kiểm tra MBean, JDBC driver, listener và global caches.
5. Kiểm tra executor/timer do deployment tạo.
6. Sửa cleanup và chạy lại nhiều chu kỳ.

Không kết luận chỉ từ total loaded classes tăng; cần current count, unload count và loader references.

## 15. Ví dụ: Compressed Class Space cạn

Giả sử OOME message là:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

Quy trình:

1. Xác minh UseCompressedClassPointers có bật không.
2. Đọc CompressedClassSpaceSize và MaxMetaspaceSize từ VM.flags.
3. Xem Compressed Class Space used/committed qua MemoryPoolMXBean hoặc VM.metaspace.
4. Kiểm tra classloader stats và class generation rate.
5. Xem Metaspace thường còn headroom hay cũng đã gần giới hạn.
6. Kiểm tra classloader leak và dynamic generation.
7. Nếu workload hợp lệ và loader lifecycle đúng, đánh giá tăng CompressedClassSpaceSize cùng native/container headroom.
8. Benchmark và theo dõi sau thay đổi.

Tăng MaxMetaspaceSize đơn thuần có thể không giải quyết được nếu giới hạn compressed class space mới là bottleneck.

## 16. Ví dụ: heap còn trống nhưng Metaspace OOME

Giả sử:

- Xmx = 4 GiB.
- Heap used = 1,6 GiB.
- Metaspace used gần MaxMetaspaceSize.
- Current loaded class count tăng liên tục.

Heap còn trống không giúp JVM cấp metadata vượt MaxMetaspaceSize. Cần điều tra class loading/unloading và classloader retention.

Nếu classloader count ổn định, loaded class count plateau và workload cần nhiều metadata, có thể cần điều chỉnh cap. Nếu số loader tăng qua mỗi deployment, tăng cap chỉ trì hoãn lỗi.

## 17. Cấu hình và vận hành sau khi đã xác định nguyên nhân

### 17.1. Khi nào tăng MaxMetaspaceSize?

Có thể cân nhắc khi:

- Workload hợp lệ cần nhiều metadata.
- Loaded class count đạt plateau.
- Classloader lifecycle được quản lý đúng.
- Không có loader leak trong heap analysis.
- Container/native headroom đủ.
- Đã thử nghiệm với workload đại diện.

Đặt cap có headroom và theo dõi native/container memory. Không đặt cap gần bằng toàn bộ memory limit vì process còn cần heap, stacks, code cache, direct buffers và native libraries.

### 17.2. Khi nào tăng CompressedClassSpaceSize?

Chỉ cân nhắc khi lỗi cụ thể là Compressed class space, compressed class pointers đang bật và metrics xác nhận vùng này đạt giới hạn trong workload hợp lệ.

Đánh giá address space layout, JDK flags và tổng memory. Không tăng theo phỏng đoán.

### 17.3. Khi nào không nên tăng giới hạn?

Không tăng chỉ để che:

- Classloader leak.
- Generated class không giới hạn.
- ThreadLocal/global registry giữ loader cũ.
- Class unloading bị tắt ngoài ý muốn.
- Deploy/undeploy cleanup không hoàn chỉnh.
- Native memory/container đã gần cạn.

### 17.4. Không dùng System.gc như biện pháp vận hành

Gọi System.gc không bảo đảm classloader có thể unload. Nếu loader còn reachable, GC không thể thu hồi. Forced GC có thể gây pause và làm latency xấu.

Sửa reference lifecycle và xác minh unload events có giá trị hơn ép GC lặp lại.

### 17.5. Cấu hình container

Tổng memory budget phải dành chỗ cho:

- Java heap.
- Metaspace và Compressed Class Space committed pages.
- Code Cache.
- Thread stacks.
- Direct/native buffers.
- GC/compiler/internal structures.
- JNI/native libraries.
- Mapped files và OS accounting.

Không đặt Xmx cộng MaxMetaspaceSize bằng memory.max rồi bỏ qua các vùng native khác. Dùng RSS/cgroup metrics để kiểm chứng thực tế.

## 18. Những ngộ nhận cần tránh

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| Heap còn trống thì không thể OOME | Metaspace/Compressed Class Space là giới hạn riêng |
| Metaspace nằm trong Java heap | Metaspace dùng native memory |
| MetaspaceSize là hard maximum | MaxMetaspaceSize mới là cap |
| MaxMetaspaceSize tăng Compressed Class Space | Hai cấu hình không thay thế nhau |
| Compressed class pointers giống compressed oops | Đây là hai cơ chế khác nhau |
| URLClassLoader.close unload class | close giải phóng tài nguyên mở, không tự unload class |
| Class không được gọi nữa sẽ tự unload | Classloader phải unreachable và unloading phải được hỗ trợ |
| Một lần Full GC không unload nghĩa là leak | Có thể còn reference hoặc collector/flags không unload ở lần đó |
| Committed không giảm nghĩa metadata vẫn sống | Allocator có thể giữ chunks để tái sử dụng |
| Total loaded classes là số class đang sống | Đây là counter tích lũy |
| Tăng cap luôn là cách sửa tốt | Có thể chỉ trì hoãn leak và làm cạn container |
| NMT theo dõi mọi native allocation | NMT không bao phủ đầy đủ mọi thư viện native |
| Heap dump chứa đầy đủ Metaspace | Heap dump chủ yếu giúp tìm Java references giữ loader |
| Tắt class unloading là cách ổn định production | Có thể làm metadata tăng cho tới khi process hết memory |

## 19. Checklist trước và sau khi xử lý Metaspace OOME

### Trước khi thay đổi

- OOME message là Metaspace hay Compressed class space?
- JDK vendor/version/build và OS đã được ghi chưa?
- MaxMetaspaceSize, MetaspaceSize, CompressedClassSpaceSize có được đọc từ process thật không?
- UseCompressedClassPointers có được xác minh không?
- Class unloading flags có được kiểm tra không?
- Heap used/committed và Metaspace pools có timestamp không?
- Current loaded, total loaded và unloaded classes có được phân biệt không?
- Classloader count và class-per-loader có được thu không?
- NMT Class category có tăng không?
- RSS/cgroup memory còn headroom không?
- Có deploy/reload hoặc dynamic class generation không?
- Có thread/context classloader, ThreadLocal, MBean, JDBC, executor hoặc registry giữ loader không?
- Có bằng chứng Path to GC Roots chưa?
- Có kế hoạch bảo vệ heap dump/JFR vì dữ liệu nhạy cảm không?

### Sau khi thay đổi

- Loader cũ có được giải phóng sau undeploy không?
- ClassUnload events có xuất hiện phù hợp không?
- Current loaded classes có đạt plateau không?
- Metaspace used có ổn định qua nhiều workload cycles không?
- Compressed Class Space có đủ headroom không?
- NMT Class và RSS có phù hợp với dự kiến không?
- Container memory có đủ cho heap và các vùng native khác không?
- Throughput, latency và GC pause có bị ảnh hưởng không?
- Có alert theo trend/headroom và quy trình rollback không?

## Ghi nhớ

Metaspace lưu class metadata trong native memory, còn Compressed Class Space là vùng riêng phục vụ compressed class pointers khi tính năng đó được bật. Vì vậy, heap còn trống không loại trừ OutOfMemoryError: Metaspace hoặc Compressed class space; MaxMetaspaceSize và CompressedClassSpaceSize cũng không phải cùng một giới hạn. MetaspaceSize là ngưỡng liên quan tới metadata-triggered GC, không phải hard maximum. Hãy đọc OOME message và flags hiệu lực, theo dõi current loaded/unloaded classes, Metaspace pools, classloader statistics và NMT Class category. Nếu số loader cũ tăng qua redeploy, tìm reference path từ thread context classloader, ThreadLocal, executor, MBean, JDBC driver, listener hoặc global cache; URLClassLoader.close không tự unload class. Dùng JFR class load/unload events và heap dump có kế hoạch để xác nhận lifecycle. Chỉ tăng giới hạn khi workload hợp lệ, loader có thể được thu hồi đúng cách và native/container headroom đủ. Một kết luận tốt phân biệt metadata growth hợp lệ, classloader leak, compressed class space exhaustion và native memory pressure, rồi xác minh qua nhiều chu kỳ workload tương đương.

