# Heap, Metaspace, bộ nhớ trực tiếp và stack luồng

Một tiến trình Apache Tomcat là **một JVM**, nhưng bộ nhớ mà JVM sử dụng không chỉ là **Java heap**. Ngoài các object do Servlet, Filter và framework cấp phát, JVM còn có **Metaspace** chứa metadata của lớp, **direct/native buffers** cho I/O, **stack của các luồng**, **JIT code cache**, bộ nhớ của GC/JVM runtime và phần bộ nhớ do thư viện native hoặc hệ điều hành quản lý.

Vì vậy, nếu đặt `-Xmx2g` cho Tomcat chạy trong một container giới hạn 2 GiB, tiến trình vẫn có thể bị **OOMKilled** trước khi heap chạm ngưỡng `-Xmx`. Ngược lại, nếu biểu đồ RSS tăng nhưng heap sau GC không tăng, vấn đề có thể nằm ở direct buffers, stack, native allocator, class metadata, hoặc thậm chí page cache mà container đang tính vào memory usage. Muốn vận hành an toàn cần **đọc đúng từng vùng, theo dõi đủ các lớp và xây ngân sách tổng**, thay vì chỉ theo dõi một đường biểu đồ heap.

Bài học này thuộc chương **Bộ nhớ và JVM** trong mô-đun vận hành **Apache Tomcat như servlet container**. Trọng tâm là heap, Metaspace, bộ nhớ trực tiếp và stack luồng; từ đó mở rộng vừa đủ đến GC, NIO/TLS, Webapp ClassLoader, JNDI/JDBC và cách chẩn đoán các sự cố bộ nhớ thực tế trên production.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích sự khác biệt giữa heap, Metaspace, direct memory và thread stacks.
2. Phân biệt **reserved**, **committed**, **used**, **RSS**, giới hạn container và bộ nhớ còn có thể sử dụng.
3. Hiểu tác dụng và giới hạn của `-Xms`, `-Xmx`, `-XX:MaxMetaspaceSize`, `-XX:MaxDirectMemorySize`, `-Xss`.
4. Mô tả vì sao nhiều WAR, nhiều Webapp ClassLoader và redeploy có thể gây Metaspace/heap leak.
5. Giải thích tác động của Tomcat thread pool, NIO, Servlet async, WebSocket và TLS tới native memory.
6. Dự trù memory budget cho một Tomcat instance hoặc container có giới hạn RAM.
7. Sử dụng JMX, GC logs, `jcmd`, Native Memory Tracking (NMT) và JFR theo đúng phạm vi.
8. Phân biệt Java `OutOfMemoryError` với Linux/container OOM kill.
9. Thiết kế dashboard và ngưỡng cảnh báo để phát hiện memory pressure sớm.
10. Thực hiện bài lab an toàn, thu thập bằng chứng và triển khai cấu hình JVM có rollback.

## 2. Bản đồ bộ nhớ của một tiến trình Tomcat

```mermaid
flowchart TB
    P[Tomcat JVM process] --> H[Java Heap]
    P --> M[Metaspace + Compressed Class Space]
    P --> D[Direct / native buffers]
    P --> S[Native thread stacks]
    P --> C[JIT Code Cache]
    P --> G[GC/JVM internal structures]
    P --> N[JNI / native libraries + malloc]
    P --> F[Mapped files / shared libraries]
    H --> O[Servlet objects, sessions, caches, request state]
    M --> L[Loaded class metadata, webapp classloaders]
    D --> B[NIO/TLS/direct ByteBuffers]
    S --> T[Tomcat worker, scheduler, GC, application threads]
```

Mỗi nhóm có vòng đời khác nhau. Ví dụ:

- Một `HttpSession` giữ object Java thường làm tăng **heap live set**.
- Một thư viện của WAR bị giữ qua `ThreadLocal` hoặc background thread có thể ngăn **Webapp ClassLoader** được giải phóng; cả heap lẫn Metaspace có thể tăng sau nhiều lần redeploy.
- `ByteBuffer.allocateDirect(...)` cấp phát buffer theo cơ chế off-heap/native của JDK, không dùng heap như một byte array thông thường.
- Một platform thread mới thường cần stack native và các cấu trúc runtime riêng.
- NIO, TLS, JVM/JIT/GC hoặc JNI có thể giữ vùng memory ngoài heap, với cách đo khác nhau.

**Một số vùng bộ nhớ có thể được hệ điều hành chia sẻ, map từ file hoặc chỉ được reserve mà chưa thật sự trở thành resident RAM.** Sơ đồ là bản đồ khái niệm; không phải công thức cộng tất cả số “max” để ra RSS chính xác.

## 3. Heap là gì?

**Java heap** là vùng mà JVM dùng cho đa số object được tạo từ Java code, chẳng hạn:

- `String`, `byte[]`, `HashMap`, `List` và object nghiệp vụ.
- Servlet/Filter/framework request objects và response-related state.
- `HttpSession` attributes.
- Cache ứng dụng, JSON trees, DTO, ORM entities.
- Các object đại diện cho `ByteBuffer`, `Connection` hay `Thread`, kể cả khi chúng quản lý thêm tài nguyên native.

Heap có thể được chia thành vùng thế hệ/region theo garbage collector (GC). GC quyết định object nào còn reachable và thu hồi vùng bộ nhớ không còn được tham chiếu; chi tiết Young/Old/region phụ thuộc GC và JDK đang dùng.

Điểm cần phân biệt: **object wrapper trên heap** và **payload ngoài heap** không nhất thiết nằm cùng nơi. Ví dụ một `DirectByteBuffer` có object Java trên heap nhưng bytes của buffer nằm ở vùng native. Heap dump có thể thấy wrapper mà không chứa đầy đủ nội dung của vùng native mà nó tham chiếu.

## 4. `-Xms`, `-Xmx` và giới hạn heap

Hai tùy chọn quen thuộc:

| JVM option | Ý nghĩa thực dụng |
|---|---|
| `-Xms512m` | Kích thước heap khởi tạo/được JVM thiết lập lúc khởi động |
| `-Xmx2g` | Giới hạn tối đa heap Java mà JVM được phép mở rộng tới |
| `-XX:InitialRAMPercentage=...` | Cách tính heap khởi tạo theo RAM nhận biết, khi không bị cấu hình cố định ghi đè |
| `-XX:MaxRAMPercentage=...` | Cách tính heap tối đa từ RAM nhận biết, khi không đặt `-Xmx` trực tiếp |

Ví dụ:

```bash
# Ví dụ Tomcat chạy trên JDK hỗ trợ các flags này.
CATALINA_OPTS="-Xms512m -Xmx2g"
export CATALINA_OPTS
```

Lưu ý:

1. `-Xmx2g` **không phải giới hạn tổng RAM** của process.
2. `-Xms` không có nghĩa mọi byte của vùng heap đó đều đồng thời resident trên RAM vật lý.
3. Heap càng lớn chưa chắc càng nhanh: GC pauses, memory footprint và headroom native cũng phải được cân nhắc.
4. `-Xms` bằng `-Xmx` có thể phù hợp workload cần footprint ổn định, nhưng có đánh đổi về memory commitment, container pressure và mức dùng tài nguyên.
5. Những giá trị mặc định hoặc ergonomic options thay đổi theo JDK, GC và cơ chế container support; cần kiểm tra trên JVM đang chạy.

Đối với Tomcat external, `CATALINA_OPTS` thường phù hợp cho JVM của lần start/run; cách đặt trong service manager/systemd/Windows service cần theo runtime thực tế. Không assume chỉnh `setenv.sh` sẽ có hiệu lực nếu instance được khởi chạy bởi công cụ khác.

## 5. Heap used, committed và max khác nhau ra sao?

Một MBean JVM thường công bố:

```text
HeapMemoryUsage:
  used      = 1.2 GiB
  committed = 1.8 GiB
  max       = 2.0 GiB
```

Cách diễn giải:

- **Used:** object/heap space được JVM đánh dấu đang dùng tại thời điểm đo.
- **Committed:** dung lượng heap mà JVM đã yêu cầu hệ điều hành cam kết theo cơ chế quản lý memory tương ứng.
- **Max:** giới hạn heap mà JVM có thể sử dụng theo cấu hình/runtime.

Đừng coi `max - used` là “RAM trống của container”. Ngoài heap còn Metaspace, native buffers, thread stacks, code cache, GC và các vùng khác.

Giá trị `used` thường thay đổi do allocation và GC. Sau GC, nếu live set tăng đều qua nhiều chu kỳ, có thể có memory growth/leak; nếu used tăng rồi giảm và đạt plateau ổn định, đó có thể chỉ là **hành vi bình thường của GC**.

Một số MBean có thể trả `max=-1` khi JVM không biết hoặc không công bố giới hạn vùng đó; không chia tự động cho giá trị âm khi tạo alert.

## 6. Garbage Collection và khái niệm live set

GC xử lý các object mà chương trình không còn reachable. Vì vậy:

```text
Heap used tăng nhanh khi xử lý request
    -> GC diễn ra
    -> Heap used giảm
    -> Heap lại tăng trong chu kỳ tiếp theo
```

là một mẫu khá bình thường.

Các thước đo hữu ích:

- Heap **sau GC** qua thời gian, không chỉ peak trước GC.
- Allocation rate, promotion/tenuring trend nếu GC cung cấp.
- GC event rate, pause duration, total GC time và CPU overhead.
- Old generation/region occupancy theo GC cụ thể.
- OutOfMemoryError count, process restarts và hiệu ứng latency.
- Object retention theo heap histogram/dump khi cần điều tra sâu.

**Live set** là lượng object thực sự còn reachable sau các hoạt động thu gom phù hợp; tăng dài hạn có thể do cache có chính sách không tốt, session tồn đọng hoặc leak. Nhưng một spike ngay sau deploy hoặc trong giai đoạn warm-up chưa đủ kết luận bị leak.

## 7. Metaspace lưu cái gì?

**Metaspace** là vùng native memory mà HotSpot sử dụng cho metadata của các class được nạp. Nó không phải một phần của Java heap, mặc dù mỗi class còn có những object đại diện như `java.lang.Class` trên heap.

Thông tin liên quan có thể gồm:

- Metadata của classes và interfaces.
- Method/class metadata phục vụ runtime.
- Dữ liệu cấu trúc classloader/class theo implementation HotSpot.
- Một phần thông tin hệ thống cần để thực thi mã Java.

Metaspace gắn chặt với **class loading/unloading**. Trong Tomcat, mỗi WAR thường có một Webapp ClassLoader riêng; framework tạo proxy, bytecode enhancement hoặc nhiều phiên bản WAR có thể làm tăng số class được nạp.

Một số JVM dùng **Compressed Class Space** như vùng riêng dành cho phần metadata class pointers khi bật compressed class pointers. Nó liên quan tới class metadata nhưng **không đồng nhất** toàn bộ Metaspace. Các số reserved/committed của vùng này cần được xem riêng nếu tooling có hỗ trợ.

## 8. `-XX:MaxMetaspaceSize` và `CompressedClassSpaceSize`

Ví dụ:

```bash
# Cấu hình minh họa, không phải giá trị tối ưu chung.
CATALINA_OPTS="-Xmx2g -XX:MaxMetaspaceSize=256m"
export CATALINA_OPTS
```

`-XX:MaxMetaspaceSize` đặt một giới hạn cho lượng metadata class mà JVM có thể cấp phát theo semantics HotSpot/version. Nếu giới hạn quá thấp, JVM có thể ném `OutOfMemoryError: Metaspace` dù heap vẫn còn nhiều chỗ.

`-XX:CompressedClassSpaceSize` liên quan vùng compressed class space khi tính năng tương ứng được bật. **Reserved address space** lớn cho compressed class space không có nghĩa toàn bộ vùng đã tiêu tốn tương ứng lượng RAM vật lý.

Hướng thực hành:

1. Đo Metaspace committed/used theo traffic và số WAR.
2. Quan sát class count sau redeploy/rolling release.
3. Điều tra classloader leak trước khi tăng giới hạn vô hạn.
4. Nếu đặt hard cap, phải có headroom cho class loading hợp lệ, dynamic proxies và framework.
5. Xác minh tương tác của các flags với JDK/HotSpot đang dùng.

Không coi mọi trường hợp `OutOfMemoryError: Metaspace` là do `-Xmx` thiếu dung lượng. Hai vùng này được quản lý khác nhau.

## 9. Classloader leak trong Tomcat sau redeploy

Khi WAR `/orders` được redeploy, Tomcat tạo Context/Webapp ClassLoader mới cho phiên bản ứng dụng mới. ClassLoader cũ chỉ có thể được giải phóng nếu không còn tham chiếu mạnh giữ nó và các object/class metadata liên quan.

```mermaid
flowchart TB
    A[Tomcat worker thread / common library] -->|ThreadLocal hoặc callback| O[Object từ WAR cũ]
    O --> CL[WebappClassLoader cũ]
    CL --> M[Class metadata / Metaspace]
    CL --> H[Objects và static state trên heap]
```

Các nguồn giữ tham chiếu thường gặp:

- `ThreadLocal` được set trong request thread nhưng không `remove()` ở `finally`.
- Background `ScheduledExecutorService` do WAR tạo nhưng không shutdown.
- JDBC pool/HikariCP do ứng dụng quản lý mà không `close()` khi Context stop.
- MBean, event listener, global registry hoặc callback không unregister.
- Static cache/instance lưu ở common classloader tham chiếu object thuộc WAR.
- Thread context classloader (TCCL) hoặc worker tự tạo còn trỏ về classloader cũ.

**Dấu hiệu:** mỗi lần deploy lại, số classloaders/classes/metaspace committed tăng và không trở về mức ổn định sau GC; heap cũng có thể giữ object của nhiều WAR cũ. Đây là loại leak khác với việc một `ArrayList` nghiệp vụ tăng không giới hạn bên trong một WAR đang chạy.

## 10. Vòng đời cleanup khi Context dừng

Ví dụ một ứng dụng tự tạo scheduler cần dọn tài nguyên:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycle implements ServletContextListener {
    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        scheduler = Executors.newSingleThreadScheduledExecutor();
        // Đăng ký tác vụ hợp lệ; không minh họa chạy vòng lặp vô hạn.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (scheduler != null) {
            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

Snippet dùng `jakarta.servlet` (Tomcat/Jakarta-compatible). Với các Tomcat cũ dùng Java EE Servlet API, namespace là `javax.servlet`. Ví dụ không bao quát hết cleanup: JDBC pools, file handles, timer, listeners, MBeans, NIO channels và TCCL cũng phải được đóng/hủy theo ownership của ứng dụng.

Tomcat có một số cảnh báo và biện pháp chống memory leak khi dừng Context, nhưng **không nên dựa vào container để tự chữa mọi leak của ứng dụng**. Cần thiết kế shutdown và kiểm tra nhiều chu kỳ redeploy.

## 11. Bộ nhớ trực tiếp (direct memory) là gì?

Java NIO hỗ trợ `ByteBuffer.allocateDirect(size)` để tạo buffer mà payload thường được lưu ngoài heap. Direct buffers có thể giúp các thao tác I/O giảm nhu cầu copy trong một số đường xử lý, nhưng chúng có chi phí:

- Quản lý metadata wrapper trên heap.
- Cấp phát/bảo toàn vùng native memory bên dưới.
- Giải phóng theo cơ chế Cleaner/GC của JDK hoặc lifecycle tương ứng.
- Áp lực lên RSS và giới hạn container dù heap biểu đồ vẫn bình thường.

Ví dụ:

```java
import java.nio.ByteBuffer;

public final class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
        buffer.putInt(0, 42);
        System.out.println("Direct buffer? " + buffer.isDirect());
        // Không lặp cấp phát vô hạn; ví dụ chỉ minh họa sự khác biệt.
    }
}
```

**Direct memory** không hoàn toàn đồng nghĩa với **mọi native memory**. JNI, OpenSSL, native libraries, `malloc`, mapped files và các cấu trúc JVM có thể cấp phát ngoài heap mà không bị đếm vào cùng một quota DirectByteBuffer.

## 12. `-XX:MaxDirectMemorySize` có giới hạn điều gì?

Tùy chọn HotSpot thường dùng:

```bash
# Giới hạn minh họa cho các direct buffers được JDK accounting.
CATALINA_OPTS="-Xmx2g -XX:MaxDirectMemorySize=384m"
export CATALINA_OPTS
```

`-XX:MaxDirectMemorySize` liên quan mức memory tối đa cho direct buffer allocations chịu cơ chế accounting của HotSpot/JDK. Khi vượt giới hạn, ứng dụng có thể gặp `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory` hoặc thông điệp tương đương, tùy JDK.

**Không suy diễn:**

- Giới hạn này bao phủ toàn bộ native memory của tiến trình.
- Tất cả native allocator phải báo cùng một `OutOfMemoryError`.
- Mọi `MappedByteBuffer`/memory-mapped file đều có cùng cách accounting như direct buffer allocations.
- Giá trị mặc định luôn bằng `-Xmx` trên mọi Java version/runtime.

Giá trị mặc định và implementation details cần được xác minh bằng runtime flags, JVM version và đo thực tế.

## 13. NIO Connector, TLS và WebSocket tạo áp lực native memory như thế nào?

Tomcat HTTP NIO Connector xử lý các socket và dữ liệu thông qua buffer structures, có thể sử dụng heap/native buffers tùy implementation. Khi có nhiều concurrent connections, chi phí bộ nhớ có thể tăng theo:

- Số TCP/TLS connections.
- Socket read/write buffers.
- Dữ liệu HTTP header/body đang được giữ.
- Servlet async request state.
- WebSocket frames và application message buffers.
- Outbound queues khi client chậm.
- TLS session state và native crypto provider nếu sử dụng.

Cần phân biệt **HTTP request buffers** với **application ByteBuffers**: một phần thuộc Tomcat Connector, một phần thuộc framework/webapp hoặc native driver. Việc tăng `maxConnections` từ 2.000 lên 20.000 có thể làm tăng số đối tượng/socket/buffer tiềm năng ngay cả khi `maxThreads` không tăng.

Không áp công thức cố định “mỗi connection tốn N KiB” nếu chưa đo cùng TLS/protocol/traffic mix. HTTP/2 multiplexing, keep-alive và WebSocket có profile khác nhau.

## 14. Mapped memory và native allocations khác direct buffer

Một tiến trình Java còn có thể dùng:

- **Memory-mapped files** thông qua FileChannel hoặc runtime components.
- **JNI libraries** gọi native code và cấp phát bằng allocator riêng.
- **OpenSSL/native TLS** nếu hạ tầng tương ứng được sử dụng.
- **Code cache** cho JIT-compiled machine code.
- **GC metadata, card tables, remembered sets** và JVM internal structures.
- **Shared libraries và file-backed memory mappings**.
- **Thread stacks** và các phần cấp phát native của hệ điều hành.

Các nguồn này có thể xuất hiện trong RSS hoặc cgroup memory usage nhưng **không** nhất thiết thể hiện hết trong Direct BufferPoolMXBean.

Hệ quả vận hành: heap ổn và direct buffer pool chỉ chiếm 100 MiB **không chứng minh** phần còn lại của native memory cũng ổn. Cần tiếp tục so sánh JMX, NMT, process memory, mappings và thư viện native đang dùng.

## 15. Thread stack: mỗi platform thread có vùng stack riêng

Một **platform thread** thông thường cần stack riêng để lưu call frames, local variables, return addresses và một số cấu trúc native. Stack này **không nằm trong Java heap** theo cách các Java objects thông thường được cấp phát.

Tomcat có nhiều loại thread:

- HTTP Connector worker threads hoặc shared Executor threads.
- Acceptor/poller/selector threads theo Connector.
- GC, JIT compiler, reference processing và JVM service threads.
- Application background jobs và scheduler threads.
- JDBC driver/network helper threads, monitoring agents và log appenders.

Một tiến trình có `maxThreads=400` không có nghĩa chỉ có đúng 400 threads hoặc 400 stacks. Các thành phần JVM, nhiều Connector, Executor và webapp có thể tạo thêm rất nhiều thread.

## 16. `-Xss` và chi phí stack

Ví dụ flag:

```bash
# Tham số minh họa; không hạ Xss khi chưa kiểm thử stack depth.
CATALINA_OPTS="-Xmx2g -Xss1m"
export CATALINA_OPTS
```

`-Xss` kiểm soát kích thước stack dành cho Java platform threads theo HotSpot/JDK/platform semantics. Tuy nhiên:

1. **Reserved stack virtual address space** không đồng nghĩa đã tiêu thụ từng đó RSS.
2. Committed/resident stack pages tăng theo mức thread sử dụng thực.
3. JVM còn có native thread metadata, guard pages và runtime overhead.
4. Giá trị mặc định thay đổi theo OS/architecture/JDK.
5. Đặt quá thấp có thể gây `StackOverflowError` với recursion hoặc deep call stacks hợp lệ.
6. Đặt quá cao có thể giảm headroom cho hàng trăm/hàng nghìn platform threads.

Mô hình sơ bộ:

```text
Platform thread stack reservation envelope
    ≈ number_of_threads × configured_stack_size
```

Chỉ dùng để **ước lượng reserved address space**, không lấy kết quả làm số RSS chắc chắn. Muốn biết resident usage/commit cần dùng OS/NMT/profiling phù hợp.

## 17. `maxThreads` và số thread thực sự trong Tomcat

```xml
<Executor name="httpWorkers"
          namePrefix="tomcat-http-"
          maxThreads="180"
          minSpareThreads="20" />
```

Đây là ví dụ một `Executor` trong Tomcat, không phải file `server.xml` đầy đủ. Khi Connector dùng `executor="httpWorkers"`, worker limit có thể do Executor quản lý thay vì `maxThreads` trên Connector.

Tăng max worker:

- Có thể giúp workload I/O-bound khi CPU và downstream còn capacity.
- Có thể gây nhiều stacks/native allocation và thread scheduling overhead.
- Có thể làm nhiều thread chờ JDBC pool, tăng heap retained request state.
- Có thể đẩy database vào trạng thái lock contention nghiêm trọng hơn.

Vì vậy, số thread cần được chọn theo **CPU quota, request worker occupancy, database capacity và memory budget**, không chỉ dựa trên open TCP connections hoặc số user online.

## 18. Virtual threads thay đổi phép tính gì?

Một số Tomcat/JDK hỗ trợ Executor dựa trên **virtual threads** (tùy phiên bản/runtime, thường gắn với Java 21+). Virtual threads không đòi hỏi **một native platform stack riêng cho từng virtual thread** giống mô hình truyền thống. Chúng được JVM quản lý, dùng carrier threads và các stack chunks có thể nằm trên heap theo cơ chế implementation.

Tuy vậy:

- Virtual threads **vẫn dùng heap memory** cho trạng thái và stack chunks.
- Carrier platform threads **vẫn có native stacks**.
- Dữ liệu request, session, I/O buffers và DB connection vẫn tiêu thụ tài nguyên.
- CPU, database và network không tự tăng công suất vì có thêm virtual threads.
- Các tình huống pinning/blocking và compatibility cần kiểm thử theo JDK/framework.
- Không thể áp `maxThreads × -Xss` để tính trực tiếp memory footprint cho một triệu virtual threads.

Khi dùng Executor virtual threads, cần theo dõi concurrency thực, active requests, downstream pooling và JVM heap/native metrics; đừng sao chép công thức sizing của platform-thread pool.

## 19. StackOverflowError khác OutOfMemoryError không tạo được thread

Hai trường hợp dễ nhầm:

**`StackOverflowError`:** một thread gọi quá sâu hoặc không dừng recursion, vượt giới hạn stack có thể sử dụng.

```java
// Ví dụ minh họa; KHÔNG gọi trong production.
static void recurseWithoutExit() {
    recurseWithoutExit();
}
```

**`OutOfMemoryError: unable to create native thread`:** JVM/OS không thể tạo thêm platform thread do thiếu native memory, giới hạn process/thread, ulimit, cgroup PID quota hoặc nguyên nhân tương ứng.

Giải pháp khác nhau:

- Với StackOverflowError: điều tra recursion, stack depth, cấu trúc thuật toán, chỉ điều chỉnh `-Xss` khi có bằng chứng.
- Với không tạo được native thread: kiểm tra thread count, thread leak, stack reservation, PID limits, native memory headroom và số Executor/pools.
- Không mặc định tăng heap hoặc tăng `-Xmx` để chữa lỗi thiếu native threads; đôi khi **giảm heap cap** tạo thêm headroom native mới là phần cần đánh giá.

## 20. Code Cache và các vùng JVM ngoài bốn nhóm chính

Ngoài heap, Metaspace, direct buffers và stacks, HotSpot còn dùng vùng **Code Cache** cho code đã được JIT biên dịch. JVM còn cần memory cho:

- GC bookkeeping, remembered sets, marking structures.
- JIT compiler threads và compilation metadata.
- Internal runtime allocations và symbol tables.
- Class metadata liên quan Metaspace/Compressed Class Space.
- Native modules của security/TLS, monitoring, profiling.
- JNI allocators, JDBC driver native components nếu có.

Các options như `-XX:ReservedCodeCacheSize` có thể điều chỉnh code cache theo JDK, nhưng **không nên tune trước khi có metrics/cảnh báo cụ thể**. Code cache exhausted có thể ảnh hưởng JIT compilation và hiệu năng dù heap có headroom.

Một model chính xác phải phân biệt loại memory JVM **reserve virtual address space** và phần thật sự **committed/resident** trên RAM.

## 21. Reserved, committed, RSS và cgroup memory không giống nhau

| Đại lượng | Ý nghĩa thực dụng | Rủi ro diễn giải sai |
|---|---|---|
| **Reserved** | Khoảng không gian địa chỉ ảo được dành ra | Không tương đương RAM vật lý đã sử dụng |
| **Committed** | Bộ nhớ đã được JVM/allocator cam kết theo cách đo của công cụ | Không nhất thiết bằng RSS |
| **Used** | Dữ liệu đang dùng trong một pool/memory region | Không tự bao gồm mọi overhead |
| **RSS** | Các trang bộ nhớ hiện resident trong RAM của process theo OS | Có thể gồm shared/file-backed pages; không bằng tổng heap used |
| **Virtual memory size (VSZ/VIRT)** | Không gian địa chỉ ảo process đang map/reserve | Có thể rất lớn mà RAM không bị sử dụng tương ứng |
| **Cgroup memory.current** | Memory được cgroup tính theo cơ chế kernel, gồm nhiều loại memory | Không phải riêng RSS của JVM |

Ví dụ một JVM có `VSZ=12 GiB` và `RSS=2.2 GiB` không tự chứng minh nó tiêu thụ 12 GiB RAM. Một số vùng chỉ reserve address space; file-backed pages và shared libraries có cách accounting riêng.

Ngược lại, cgroup memory usage có thể bao gồm page cache và memory của các process khác trong cùng cgroup/pod theo cách kernel/container runtime tổ chức. Vì vậy **không cộng RSS các container rồi coi đó là chính xác memory.current của pod**.

## 22. Memory budget khi Tomcat chạy trong container

Một mô hình đánh giá ban đầu:

```text
Container memory budget >=
    expected Java heap peak
  + expected Metaspace committed peak
  + direct/native buffers peak
  + platform thread stacks committed peak
  + JIT/code cache + GC/JVM internal memory
  + JNI/TLS/native libraries/other allocations
  + safety margin for burst, GC and failover
```

Các nhóm trên có thể **chồng lấn trong một số công cụ đo hoặc có semantics khác**, vì vậy mô hình là **ngân sách kế hoạch**, không phải một phép cộng từ các dashboard thiếu định nghĩa.

Ví dụ container giới hạn **4 GiB**, đặt các **envelope lập kế hoạch minh họa**:

| Nhóm | Ngân sách minh họa |
|---|---:|
| Java heap cap | 2.048 MiB |
| Direct-buffer allocation budget | 384 MiB |
| Metaspace/metadata đã đo và dự phòng | 256 MiB |
| Thread stack resident + thread native overhead dự kiến | 180 MiB |
| JIT/code cache và phần liên quan | 160 MiB |
| GC/native libraries/other allocations dự kiến | 300 MiB |
| Safety margin | 512 MiB |
| **Tổng ngân sách** | **3.840 MiB** |

Giới hạn container 4 GiB tương đương 4.096 MiB nên còn 256 MiB ngoài các envelope trên. **Không xem 384 MiB direct và 256 MiB Metaspace là những giới hạn chắc chắn của mọi native allocation**, cũng không dùng `-Xss × thread count` như con số resident đáng tin. Mọi envelope phải đo và điều chỉnh trên workload thật.

Nếu backend dùng TLS native, số lượng WebSocket sessions lớn hoặc JNI nặng, native overhead có thể cao hơn nhiều. Nếu muốn heap cao hơn, phải làm rõ **phần nào sẽ bị lấy mất headroom** chứ không chỉ tăng `-Xmx`.

## 23. JVM có nhận biết container limit không?

Các HotSpot JDK hiện đại thường có cơ chế **container awareness**. Tùy version và flags, JVM có thể dùng memory/CPU limits do cgroup công bố để chọn heap size, GC và số processor khả dụng.

Một số lựa chọn:

```text
-XX:+UseContainerSupport
-XX:MaxRAMPercentage=60.0
-XX:InitialRAMPercentage=15.0
```

Nhưng:

1. Không giả định mọi JDK build/version đọc cgroup v1/v2 giống nhau.
2. Nếu đặt `-Xmx` cố định, nó là ranh giới heap trực tiếp và các percentage options không được cộng dồn như một cap thứ hai.
3. JVM heap ergonomics không nhất thiết trừ đi đủ memory cho native libraries, direct buffers, thread stacks và sidecars.
4. Cgroup CPU quota ảnh hưởng throughput, từ đó ảnh hưởng số thread/connections phù hợp.
5. Kiểm tra **giới hạn mà JVM thực sự nhận** sau khi start, không chỉ file cấu hình Kubernetes.

Container memory limit và heap cap cần được xem như hai lớp khác nhau. Kể cả JVM nhận biết chính xác giới hạn RAM, ứng dụng vẫn có thể OOMKilled vì native memory vượt ngân sách.

## 24. Xem memory limit và usage ở Linux/cgroup v2

Trong một container/Linux có cgroup v2, các file thường gặp:

```bash
# Chạy trong môi trường được phép; đường dẫn cgroup thực có thể khác.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

Giải thích:

- `memory.max`: giới hạn bộ nhớ của cgroup, có thể là `max` nếu không đặt hard limit.
- `memory.current`: mức memory đang được kernel tính cho cgroup.
- `memory.stat`: breakdown theo categories mà kernel cung cấp.
- `memory.events`: các sự kiện liên quan ngưỡng, OOM và OOM kill tùy cấu hình/kernel.

Không xem một file cgroup mẫu là luôn nằm đúng `/sys/fs/cgroup` trong mọi host/container; cgroup path/mount namespace và phiên bản v1/v2 có thể khác. Kubernetes metrics có thể hiển thị **working set** hoặc **usage**, không cùng định nghĩa với JVM heap used.

Khi điều tra container OOM, phải biết đang xem **process**, **container**, **pod** hay **node** memory limit.

## 25. Đo RSS, VSZ và số luồng của Tomcat process

Một số lệnh Linux minh họa trên host/container có quyền truy cập:

```bash
# PID là PID JVM Tomcat trên đúng host / PID namespace.
ps -o pid,ppid,rss,vsz,nlwp,cmd -p 12345

# Thông tin bộ nhớ tiến trình do kernel báo.
cat /proc/12345/status
cat /proc/12345/smaps_rollup
```

Các trường thường gặp:

- `RSS` của `ps` thường theo KiB.
- `VSZ` cũng có thể rất lớn do reserved address space.
- `NLWP` là số lightweight processes/threads mà OS nhìn thấy.
- `VmRSS`, `VmSize`, `Threads` trong `/proc/PID/status`.
- `smaps_rollup` có các tổng hợp mapping memory, có thể yêu cầu quyền đọc phù hợp.

**Không dùng PID ví dụ 12345 như tiến trình thật.** Nếu Tomcat chạy trong container, PID phía host và trong namespace có thể khác. Trên Windows, các lệnh này không có; dùng công cụ OS/JDK tương đương và kiểm chứng semantics.

Để phân tích sâu mappings, có thể dùng công cụ hệ điều hành được phê duyệt; output có thể chứa đường dẫn, thư viện và thông tin nhạy cảm.

## 26. JMX theo dõi heap, Metaspace và direct buffer pools

JMX chuẩn Java cung cấp các MBeans hữu ích:

| Nhóm | MBean thường gặp | Thuộc tính |
|---|---|---|
| Heap/non-heap | `java.lang:type=Memory` | `HeapMemoryUsage`, `NonHeapMemoryUsage` |
| Memory pools | `java.lang:type=MemoryPool,name=*` | `Usage`, `PeakUsage`, tên pool |
| GC | `java.lang:type=GarbageCollector,name=*` | `CollectionCount`, `CollectionTime` |
| JVM threads | `java.lang:type=Threading` | `ThreadCount`, `PeakThreadCount` |
| Class loading | `java.lang:type=ClassLoading` | `LoadedClassCount`, `UnloadedClassCount` |
| Direct buffers | `java.nio:type=BufferPool,name=direct` | `Count`, `MemoryUsed`, `TotalCapacity` |
| Mapped buffers | `java.nio:type=BufferPool,name=mapped` | Count/capacity/memory, nếu MBean hiện diện |

**`java.nio:type=BufferPool,name=direct` không đo toàn bộ native memory**. Nó chỉ mô tả các buffer pools được JDK thống kê qua interface tương ứng. Các thư viện JNI/TLS có thể cấp phát ngoài heap mà không được phản ánh ở đây.

Metaspace có thể xuất hiện dưới các `MemoryPool` với tên chứa `Metaspace`/`Compressed Class Space` tùy HotSpot. Trước khi tạo exporter rules, hãy query MBeans thực tế của JDK đang chạy.

## 27. Native Memory Tracking (NMT) là gì?

HotSpot **Native Memory Tracking** có thể ghi nhận nhiều nhóm native allocations của JVM, chẳng hạn:

- Java Heap (reserved/committed).
- Class/Metaspace.
- Thread (stack/overhead).
- Code.
- GC.
- Compiler, Internal, Symbol và một số nhóm khác.

Bật NMT thường cần startup flag:

```bash
# Chỉ minh họa; NMT có overhead cần đo.
CATALINA_OPTS="-XX:NativeMemoryTracking=summary"
export CATALINA_OPTS
```

NMT có các chế độ như `summary` và `detail` theo JDK/HotSpot. Chế độ chi tiết có overhead lớn hơn. NMT thường **không được bật hồi tố chỉ bằng một câu lệnh jcmd nếu JVM start không có NMT**, và việc bật cần cân nhắc CPU/memory overhead.

**Quan trọng:** NMT đo nhiều allocation của **HotSpot JVM**, nhưng **không bao quát tất cả native memory của mọi third-party library/JNI allocator**. Vì vậy NMT committed không nhất thiết bằng RSS. Nếu RSS tăng mà NMT không tăng tương ứng, cần nghĩ tới JNI, native TLS, mappings, libc allocator, page cache hoặc accounting khác.

## 28. Dùng `jcmd` để xem heap và native memory

Trên host/container có JDK tools và quyền attach process phù hợp:

```bash
# Liệt kê Java processes mà jcmd có thể thấy.
jcmd -l

# Snapshot heap layout, GC và memory thông tin có sẵn.
jcmd 12345 GC.heap_info

# NMT đã được bật từ khi JVM start.
jcmd 12345 VM.native_memory summary
```

Một cách so sánh NMT theo thời gian:

```bash
# Chạy trong khoảng quan sát được phép.
jcmd 12345 VM.native_memory baseline

# Sau một khoảng tải hợp lệ:
jcmd 12345 VM.native_memory summary.diff
```

Khi diễn giải:

1. Xem **reserved** và **committed** riêng.
2. So thay đổi giữa hai mốc, không chỉ con số tuyệt đối.
3. Cùng lúc theo dõi RSS/cgroup, heap after GC, direct buffer pool.
4. Đối chiếu deploy/reload, số threads, connections và workload.
5. Biết NMT không tính mọi allocation của thư viện native bên ngoài HotSpot.

Một số `jcmd` diagnostics có thể tạo overhead hoặc gây pause tùy lệnh/JDK; dùng trên production có quyền và theo runbook. Không chạy hàng loạt dump/histogram lặp lại trên JVM đang quá tải.

## 29. GC logs và Java Flight Recorder (JFR)

Với JDK hiện đại hỗ trợ unified logging, có thể bật GC logging:

```bash
# Cấu hình ví dụ; file path phải writable và có rotation/quota.
CATALINA_OPTS="-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m"
export CATALINA_OPTS
```

GC logs giúp quan sát allocation pressure, pauses, heap regions, GC causes và trend sau deploy theo khả năng của collector/JDK.

**Java Flight Recorder** có thể thu các sự kiện JVM để phân tích thread, allocation, GC và latency:

```bash
# Chỉ chạy theo kế hoạch quan sát có giới hạn thời gian.
jcmd 12345 JFR.start name=tomcat_memory settings=profile duration=60s filename=/var/diagnostics/tomcat-memory.jfr
```

Lưu ý: setting names và sự kiện JFR phụ thuộc JDK; chế độ `profile` có chi phí cao hơn mức tối thiểu. File recording có thể chứa stack traces, class names, đường dẫn và metadata nội bộ; phải phân quyền, retention và cleanup theo chính sách bảo mật.

Không để GC logs/JFR recordings tăng vô hạn trong disk của Tomcat container.

## 30. Heap dump và class histogram: dùng khi nào?

Khi nghi **heap leak** hoặc **classloader leak**, heap dump có thể giúp xác định:

- Object type nào chiếm nhiều heap.
- Những object nào giữ `HttpSession`, request buffer, cache entries.
- Retained-size và GC roots.
- References từ static/ThreadLocal/background thread tới Webapp ClassLoader cũ.

Một số công cụ:

```bash
# Có thể tạo pause/đòi nhiều dung lượng disk; chỉ theo runbook.
jcmd 12345 GC.class_histogram

# Dump có thể rất lớn và chứa dữ liệu nhạy cảm.
jcmd 12345 GC.heap_dump /var/diagnostics/tomcat-heap.hprof
```

Heap dump **không chứa toàn bộ off-heap/native allocations**. Nó có thể chứa username, token, session state, request bodies và dữ liệu nghiệp vụ nên cần bảo vệ đặc biệt.

Trên JVM production đang kiệt tài nguyên, dump có thể làm thêm stop-the-world pause, tăng I/O và hết dung lượng disk. Phải đánh giá tác động, nơi lưu an toàn, quyền đọc, hạn lưu và có phương án thay thế ít xâm lấn trước khi chạy.

## 31. Chuẩn bị chẩn đoán khi Java heap OOM

Một số HotSpot flags thường gặp:

```bash
# Ví dụ startup options, phải xác minh thư mục có đủ dung lượng.
CATALINA_OPTS="-Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/tomcat-oom.hprof \
  -XX:ErrorFile=/var/diagnostics/hs_err_pid%p.log"
export CATALINA_OPTS
```

Ý nghĩa:

- `-XX:+HeapDumpOnOutOfMemoryError`: yêu cầu JVM tạo heap dump khi gặp điều kiện OOME mà cơ chế HotSpot hỗ trợ.
- `-XX:HeapDumpPath`: đường dẫn dump, cần dung lượng và quyền ghi phù hợp.
- `-XX:ErrorFile`: log lỗi nghiêm trọng (fatal JVM errors) nếu phát sinh; **không phải mọi Java OOME đều tạo hs_err**.

**Không đảm bảo có heap dump khi container bị kernel OOMKilled.** Nếu kernel gửi SIGKILL khi cgroup vượt limit, JVM có thể không có cơ hội tạo diagnostics. Vì vậy phải thu cả Kubernetes/container events và cgroup `memory.events`, không chỉ tìm `.hprof`.

Không lưu heap dump vào image layer hoặc vị trí mọi người có quyền tải; file có thể chứa secrets/PII.

## 32. Phân biệt các dạng `OutOfMemoryError`

| Biểu hiện | Vùng/nguyên nhân cần điều tra | Công cụ ưu tiên |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Heap object growth, cache/session leak, heap cap thiếu | Heap after GC, heap dump, JFR |
| `GC overhead limit exceeded` | JVM dành quá nhiều thời gian thu gom mà thu hồi rất ít theo policy/JDK | GC logs, heap allocation/retention |
| `OutOfMemoryError: Metaspace` | Class metadata quá lớn, classloader leak hoặc cap thấp | ClassLoading MBeans, NMT, classloader analysis |
| `OutOfMemoryError: Compressed class space` | Vùng class-space metadata bị giới hạn | Memory pools, NMT, class counts |
| `OutOfMemoryError: Direct buffer memory` hoặc thông điệp tương tự | Direct buffer quota/retention vượt giới hạn | BufferPoolMXBean, NMT, NIO usage |
| `OutOfMemoryError: unable to create native thread` | Native memory/PID/thread quota exhaustion | ThreadCount, OS tasks, cgroup pids |
| Linux/container `OOMKilled` | Tổng cgroup memory vượt giới hạn hoặc kernel quyết định kill | cgroup memory/events, container status, RSS, NMT |

Tên thông báo chính xác có thể thay đổi theo JDK, collector, allocation path và native library. Một process có thể gặp **native allocation failure** hoặc fatal JVM error mà không xuất đúng chuỗi trong bảng.

Không áp một giải pháp duy nhất “tăng `-Xmx`” cho tất cả các dòng trên.

## 33. Native memory tăng mà heap ổn: điều tra thế nào?

Ví dụ:

```text
Tomcat process:
  Java heap used after GC: ổn định ~900 MiB
  JVM heap max:           2048 MiB
  RSS:                    tăng từ 1.9 lên 3.4 GiB
  Active HTTP connections: tăng mạnh
  Direct BufferPool used: tăng
  JVM ThreadCount:       cũng tăng
```

Một quy trình hợp lý:

1. Xác nhận cùng PID/JVM, tránh ghép dữ liệu từ hai pod khác nhau.
2. Đối chiếu thời điểm deploy, connection surge, WebSocket sessions, TLS settings.
3. So `java.nio BufferPool` và DirectByteBuffer retention.
4. So NMT `Thread`, `Class`, `Internal`, `GC` theo baseline/diff.
5. Kiểm tra `ThreadCount`, thread dumps và `-Xss`.
6. So RSS và cgroup memory.current/memory.stat.
7. Nếu NMT không giải thích phần tăng, kiểm tra JNI/native allocators/mappings.
8. Xác định tài nguyên có được giải phóng sau traffic giảm/GC/connection close không.

Không kết luận “direct memory leak” chỉ vì RSS tăng và heap ổn. Thực tế có thể là thread stack commitments, mapped files hoặc native allocator chưa trả trang về OS.

## 34. Heap tăng sau mỗi request: phân biệt cache với leak

Một cache hợp lệ có thể tăng lúc khởi động rồi **đạt một mức plateau**. Một leak thường có retained set tăng sau nhiều chu kỳ tải/GC, nhất là khi request kết thúc nhưng references vẫn tồn tại.

Với Tomcat, cần xem:

- `HttpSession` chứa dữ liệu lớn hoặc không có timeout/invalidation phù hợp.
- Cache ứng dụng không giới hạn entry count/byte hoặc TTL.
- Static collections giữ user/request state.
- `ThreadLocal` dùng trên worker được tái sử dụng nhưng không `remove()`.
- Logger/metrics tạo labels không giới hạn và giữ string objects.
- Async futures/tasks hoặc WebSocket sessions không cleanup.
- JDBC/ORM session/ResultSet giữ object graph lâu hơn cần thiết.

Ví dụ cleanup ThreadLocal:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void process(String id) {
    REQUEST_ID.set(id);
    try {
        doWork();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Nếu `doWork()` không tồn tại trong class ví dụ, đoạn code là **minh họa một phương thức**, không phải chương trình Java hoàn chỉnh. Nguyên tắc quan trọng là `finally` luôn dọn state của thread đã mượn từ pool trước khi Tomcat phục vụ request khác.

## 35. Phân tích Metaspace tăng sau nhiều lần redeploy

Một thí nghiệm staging hữu ích:

1. Start Tomcat với một WAR test và ghi `LoadedClassCount`, Metaspace committed, heap after GC.
2. Warm-up ứng dụng để các class được nạp tương đối ổn định.
3. Thực hiện vài chu kỳ **redeploy có kiểm soát** trên staging.
4. Mỗi lần chờ ứng dụng cũ shutdown và hệ thống ổn định; ghi lại số threads, classes, Metaspace.
5. Quan sát sự có mặt của Webapp ClassLoader cũ nếu công cụ/JVM hỗ trợ classloader statistics.
6. Kiểm tra `ThreadLocal`, scheduler, JNDI pools, listeners, MBeans và custom classloader.
7. Sửa nguồn giữ tham chiếu, lặp lại và so xu hướng.
8. Không chạy thí nghiệm này trên production đang phục vụ request thực.

Một số MBeans/counters có thể giữ peak/lifetime history hoặc class unloading không xảy ra ngay tức thì; **một lần đo chưa chứng minh classloader leak**. Cần đủ thời gian/GC phù hợp và bằng chứng retained roots.

## 36. Cách theo dõi stack và tình trạng tạo quá nhiều threads

Các dấu hiệu:

- `java.lang:type=Threading.ThreadCount` tăng liên tục.
- `ps NLWP`/`/proc/PID/status Threads` tăng.
- `jcmd Thread.print` xuất hiện nhiều tên scheduler/executor không được dọn.
- NMT mục `Thread` tăng về committed/reserved.
- `unable to create native thread` hoặc lỗi PID quota.
- CPU context switching tăng, memory vẫn lớn dù heap after GC ổn.

Một lệnh chẩn đoán:

```bash
# Cân nhắc output lớn và dữ liệu nhạy cảm trên production.
jcmd 12345 Thread.print -l
```

Đừng chỉ giảm `-Xss` để cho phép tạo thêm threads khi nguyên nhân là **thread leak**. Cần tìm nơi `new Thread`/Executor được tạo, lifecycle Context shutdown và giới hạn background task.

## 37. Memory và JDBC/JNDI trên Tomcat

Connection pool thường được quản lý bằng Tomcat Context Resource/JNDI hoặc framework. JDBC pool ảnh hưởng memory theo nhiều cách:

- Mỗi physical connection có Java objects, driver state, socket/native I/O buffers.
- Các request chờ borrow giữ request objects và có thể giữ worker thread stack.
- Pool quá lớn tăng số database sessions, có thể tăng native/heap footprint.
- Pool của WAR cũ không được đóng sau redeploy có thể giữ thread và Webapp ClassLoader.
- ResultSet/ORM entity graphs trong heap có thể tăng khi batch/query trả dữ liệu lớn.

Nếu gặp OOM trong giờ cao điểm, hãy xem **JDBC pool active/waiters, SQL duration, request concurrency** cùng heap/native graphs. Một giới hạn pool thấp gây hàng chờ dài và retained request state; giới hạn quá cao có thể khiến database quá tải và giữ connection lâu hơn.

Quản lý đúng lifecycle và capacity ở downstream có thể cải thiện memory hơn việc đơn thuần tăng heap.

## 38. Memory và session/WebSocket/async trong ứng dụng

Đặc điểm các ứng dụng web:

| Loại state | Thường ảnh hưởng tới | Biện pháp |
|---|---|---|
| `HttpSession` chứa object graph lớn | Heap live set | Lưu ID/thông tin tối thiểu, timeout/invalidate |
| WebSocket session/connection state | Heap + socket/direct/native memory | Giới hạn connections, buffers, lifetime và cleanup |
| Outbound WebSocket queue cho client chậm | Heap retained byte arrays/messages | Bounded queue, coalesce/drop/close policy |
| Servlet async request chờ lâu | Heap request state + connection slot | Deadline/cancellation và lifecycle cleanup |
| Multipart upload/buffering | Heap, direct, temp disk tùy triển khai | Size quotas, streaming và file cleanup |
| Cache không giới hạn | Heap + GC pressure | Byte/entry quotas, TTL, eviction |
| ThreadLocal per request | Heap retention trên worker | `remove()` trong `finally` |
| Background executor sau undeploy | Native stacks + heap + Metaspace | Shutdown và unregister đầy đủ |

Một Tomcat instance có 5.000 WebSocket connections không nhất thiết cần 5.000 workers, nhưng **vẫn cần ngân sách socket/buffer/session**. Đừng đánh đồng ThreadPool size với toàn bộ memory cost của concurrent connections.

## 39. Dashboard production nên có những biểu đồ nào?

Một dashboard vận hành nên kết hợp:

1. **Heap:** used/committed/max và heap after GC.
2. **Metaspace:** used/committed cùng loaded/unloaded class trends.
3. **Direct/mapped buffer pools:** memory used, total capacity, count.
4. **JVM threads:** live/peak thread count, Tomcat busy threads.
5. **Process:** RSS, virtual memory với chú thích semantics, file descriptors.
6. **Container:** memory.current/working set, limit, OOM events, restarts.
7. **GC:** pause trend, collection count/time rate, allocation pressure.
8. **Requests:** request rate, p95/p99, errors, Executor/Connector saturation.
9. **Connections:** open sockets, WebSocket sessions, keep-alive stats.
10. **Dependencies:** JDBC pool active/waiting, database lock/latency.
11. **Deployment:** build ID, Context count và số lần redeploy.
12. **Native memory:** NMT summary/diff theo các phiên quan sát có kiểm soát.

Cảnh báo nên dựa trên **xu hướng kéo dài và kết hợp tín hiệu**, không chỉ một spike heap used. Khi heap sau GC và RSS cùng tăng nhưng không giải phóng, đó là dấu hiệu khác với heap dao động mạnh nhưng RSS ổn.

## 40. Cảnh báo: dấu hiệu sớm thay vì chờ JVM chết

| Tín hiệu | Điều kiện minh họa | Cần kiểm chứng |
|---|---|---|
| Heap after GC tăng dài hạn | Baseline tăng qua nhiều chu kỳ | Cache warm-up hay retained leak? |
| Metaspace committed tăng sau redeploy | Số versions/classloaders cũ không giảm | Classloading activity hay classloader leak? |
| Direct BufferPool used tăng cùng connections | NIO buffers giữ lâu | Workload bình thường hay queue leak? |
| ThreadCount tăng không trở về | Scheduler/Executor tạo dư | Thread leak, Tomcat pool sizing |
| RSS sát container limit | Headroom quá ít trước traffic burst | Native + heap + page cache + sidecars |
| Cgroup OOM events/restarts | Process bị kill ngoài Java exception | memory.events, pod status, kube events |
| GC pause/overhead tăng | Allocation/heap pressure | JVM/GC logs, latency và CPU quota |
| Connection/queue tăng mạnh | Workload/slow clients/downstream wait | Connector, JDBC, WebSocket metrics |
| Heap dump liên tục được tạo | OOME lặp lại | Disk quota, crash-loop và root cause |

Các ngưỡng như “80% heap” hoặc “90% container” phải được hiệu chỉnh bằng workload, burst và SLO. Heap GC có thể sử dụng phần lớn không gian tối đa hợp lệ theo collector; ngược lại, một container có RSS chưa cao vẫn có thể hết native thread PID quota.

## 41. Runbook khi Tomcat bị OOMKilled

Nếu process bị Linux/container kill không có Java stack trace:

1. Xác minh **đúng thời điểm** container exit reason, PID, pod/node và memory limit.
2. Kiểm tra `memory.events` và Kubernetes/container runtime logs nếu có.
3. Xem container memory usage/working set và process RSS trước sự cố.
4. Đối chiếu JVM heap/Metaspace/direct/thread metrics gần thời điểm kill.
5. Kiểm tra native-memory trend/NMT nếu đã bật.
6. Xem số open connections, thread count, WebSocket sessions, JDBC pool và load.
7. Kiểm tra cgroup page cache và các process/sidecar khác chung scope.
8. Nếu heap không cao, **đừng vội tăng `-Xmx`**; nó có thể làm headroom native tệ hơn.
9. Áp mitigation phù hợp: giảm concurrency, giới hạn queues/buffers, rollback release, thêm memory có tính toán.
10. Thu thập bằng chứng và mở điều tra root cause trước khi cố định cấu hình mới.

Một container OOMKilled có thể **không có** heap dump, `hs_err` hoặc exception log vì kernel dừng JVM ngay. Điều này không chứng minh heap không liên quan; cần xem các đường metrics trước đó.

## 42. Runbook khi thấy `OutOfMemoryError: Java heap space`

1. Xác minh message/stack trace và phiên bản JVM.
2. Đọc heap used/committed/max, GC frequency/pauses và heap after GC.
3. Xem traffic mix, số sessions, cache, request payload sizes và batch jobs.
4. Nếu có dump đã được tạo an toàn, phân tích retained-size/dominators/GC roots.
5. Phân biệt leak thật với nhu cầu heap cao hợp lệ sau thay đổi traffic.
6. Nếu static cache, ThreadLocal hoặc session lưu quá nhiều dữ liệu, sửa ownership/TTL/quota.
7. Nếu heap cap quá thấp so với live set đã đo và container còn headroom, cân nhắc tăng `-Xmx` có kiểm soát.
8. Kiểm thử memory budget tổng và GC/SLO sau thay đổi.
9. Rollout một node, giữ rollback và đo lại heap/native.
10. Đảm bảo file dump được xóa/lưu trữ bảo mật theo policy.

**Không** giải quyết chỉ bằng cách restart theo lịch để “dọn memory”. Restart có thể giảm triệu chứng tạm thời nhưng cũng làm mất session, gây downtime và che leak.

## 43. Runbook khi Metaspace hoặc direct memory tăng

| Nhánh | Bước đầu | Cần điều tra tiếp |
|---|---|---|
| **Metaspace OOME** | Đọc class counts, MemoryPool usage và NMT Class | Redeploy frequency, proxies, Webapp ClassLoader retention |
| **Direct memory OOME** | BufferPoolMXBean direct MemoryUsed/Count, NMT và RSS | NIO buffers, WebSocket queues, native components |
| **Native thread OOME** | Threading/OS NLWP, pid limit, NMT Thread | Executor/scheduler lifecycle, `-Xss`, process limits |
| **RSS tăng nhưng NMT ổn** | So cgroup, smaps, mappings, shared/file-backed pages | JNI/native TLS, third-party malloc, page cache |
| **Code cache warning** | JVM code cache stats, JIT logs/metrics | Compiler activity, code cache sizing theo JDK |

Một số thao tác diagnostics trên tiến trình gần OOM có thể gây thêm áp lực. Ưu tiên số liệu đã có sẵn từ metrics/JMX, sau đó dùng `jcmd`/JFR/dump theo mức rủi ro được duyệt.

## 44. Ví dụ startup flags cho một Tomcat container

Giả sử **container memory limit 4 GiB**, cần thử một cấu hình staging:

```bash
# setenv.sh minh họa. Đường dẫn phải có quyền ghi và disk quota.
CATALINA_OPTS="-Xms512m \
  -Xmx2g \
  -XX:MaxDirectMemorySize=384m \
  -XX:NativeMemoryTracking=summary \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/tomcat-oom.hprof \
  -Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m"
export CATALINA_OPTS
```

Đây là **cấu hình để thử và đo**, không phải khuyến nghị áp cho mọi Tomcat:

- `-Xmx2g` dành tối đa khoảng 2 GiB cho heap, phần còn lại phải chứa tất cả native memory và overhead khác.
- `-XX:MaxDirectMemorySize=384m` giới hạn nhóm direct buffers được HotSpot/JDK accounting, không cap toàn bộ native.
- Chưa hard-cap Metaspace trong ví dụ, để tránh giới hạn quá thấp khi chưa biết workload classes.
- NMT có overhead nên phải đo chi phí trước khi bật thường trực.
- GC logs có rotation; heap dumps phải có dung lượng/retention riêng và bảo mật.
- JDK 9+ unified logging syntax và các JVM flags phải được xác minh trên version mục tiêu.
- Nếu Tomcat chạy bằng systemd, Windows service hoặc container entrypoint khác, bảo đảm options thực sự được truyền vào JVM.

Sau khi startup, xác minh flags effective; không coi file `setenv.sh` được sửa là bằng chứng JVM đang dùng các tùy chọn đó.

## 45. Kiểm tra flags đang có hiệu lực

Trên một JVM được phép inspect:

```bash
# Kiểm tra JVM flags thực sự, không dump toàn bộ môi trường chứa secret.
jcmd 12345 VM.flags

# Kiểm tra command line trong phạm vi cần thiết; cẩn thận secret trong args.
jcmd 12345 VM.command_line

# Kiểm tra heap layout.
jcmd 12345 GC.heap_info
```

Lưu ý `VM.command_line` hoặc `VM.system_properties` có thể chứa JDBC URL, credential hoặc các tham số nhạy cảm nếu tổ chức đã cấu hình không tốt. Không dán raw output vào ticket công khai.

Với Java flags dựa trên cgroup percentages, có thể dùng các phương thức JDK được hỗ trợ để kiểm tra giá trị MaxHeapSize hiệu lực; đừng cộng cả `-Xmx` và `MaxRAMPercentage` như hai giới hạn độc lập.

## 46. Bài lab 1: đo bốn vùng chính bằng JMX/NMT

**Môi trường:** Tomcat staging riêng, không có dữ liệu khách hàng.

1. Dựng một WAR đơn giản và cấu hình JVM với heap cap vừa phải, bật NMT `summary` nếu môi trường cho phép.
2. Ghi `HeapMemoryUsage` (used/committed/max).
3. Ghi `Metaspace` memory pool và `ClassLoading` MBean.
4. Ghi `java.nio BufferPool direct` (Count/MemoryUsed/TotalCapacity).
5. Ghi `Threading.ThreadCount` và OS `NLWP`.
6. Ghi NMT summary với các nhóm Heap/Class/Thread/Code/GC.
7. Gửi một lượng request hợp lệ nhỏ, quan sát các metric trước/sau.
8. Cho workload lắng xuống, theo dõi sau GC/cleanup.
9. So NMT committed với RSS/cgroup memory, giải thích vì sao chúng không khớp tuyệt đối.
10. Lưu số liệu và tắt những công cụ diagnostics không cần thiết.

Không tạo một vòng lặp cấp phát vô hạn hoặc đặt heap quá nhỏ để cố tình làm sập môi trường dùng chung.

## 47. Bài lab 2: thread pool và stack memory

1. Trên staging, ghi worker `maxThreads`, JVM ThreadCount, `-Xss` và container memory limit.
2. Tạo workload I/O-bound nhẹ được kiểm soát để Tomcat sử dụng thêm worker hợp lệ.
3. Theo dõi thread count, NMT Thread reserved/committed, RSS và CPU context switches.
4. So kết quả với ước lượng `thread_count × Xss` về **reserved**.
5. Giảm tải, xác minh ThreadPool không tiếp tục tăng vô hạn.
6. Kiểm tra các thread từ app scheduler có shutdown đúng khi redeploy hay không.
7. Không tăng worker đến mức chạm PID quota/native OOM chỉ để minh họa giới hạn.
8. Rút ra ảnh hưởng của platform threads đối với memory budget và khả năng xử lý request.

Nếu muốn nghiên cứu virtual threads, sử dụng JDK/Tomcat hỗ trợ và so heap/carrier threads/latency riêng; không áp mô hình một native stack per virtual thread.

## 48. Bài lab 3: redeploy và Metaspace lifecycle

1. Dùng WAR staging có một Servlet, Filter, Listener và scheduler được cleanup.
2. Warm-up rồi ghi loaded classes, Metaspace committed, heap after GC.
3. Redeploy có kiểm soát trong số lần giới hạn, chờ Context cũ shutdown.
4. Quan sát class count và thread count sau từng vòng.
5. Xác minh scheduler, JDBC pool ứng dụng, listener và MBeans đã được unregister/close.
6. Tạo phiên bản lab có một lifecycle cleanup bị bỏ sót để **quan sát có kiểm soát**, không deploy lên production.
7. Sửa cleanup, lặp lại và đối chiếu Metaspace/classloader trend.
8. Dùng heap dump/classloader analysis trên staging nếu cần thiết và an toàn.
9. Kết thúc bằng xóa tài nguyên thử nghiệm, dọn diagnostic dumps.
10. Ghi nguyên nhân tham chiếu giữ WAR cũ, không chỉ số Metaspace tăng.

## 49. Bài lab 4: container memory và heap cap

1. Dựng Tomcat staging trong container có memory limit rõ ràng và đủ headroom.
2. Đặt `-Xmx` nhỏ hơn limit, không dùng cấu hình buộc gây OOM.
3. Ghi cgroup memory.max/current/events và process RSS.
4. So heap used/committed, Metaspace, direct buffer pool và ThreadCount.
5. Cho workload tăng dần trong mức an toàn; quan sát cgroup usage và JVM pool metrics.
6. Nếu `memory.current` cao hơn tổng heap used và direct buffer pool, phân tích các vùng khác.
7. Thử thay một tham số như keep-alive connection count hoặc thread max trong staging để thấy tác động.
8. Đảm bảo không làm sập shared nodes; dùng resource quota và ngưỡng dừng trước OOM.
9. Thu hồi cấu hình và xác minh mức memory hồi phục sau thời gian hợp lý.
10. Kết luận phần memory nào đang chiếm headroom, không dựa vào một chỉ số.

## 50. Quy trình thay đổi JVM memory settings trong production

1. **Inventory:** Tomcat/JDK/GC version, Connector, Executor, số WAR, WebSocket, JDBC pool, container limit.
2. **Baseline:** heap after GC, Metaspace, BufferPool direct, ThreadCount, RSS, cgroup memory và GC latency.
3. **Budget:** lập ngân sách heap + native/mapped/thread/GC + margin; xác định worst-case burst.
4. **Hypothesis:** nêu rõ đang chữa heap pressure, Metaspace leak, direct buffers hay thread exhaustion.
5. **Staging:** kiểm thử tải, GC logs, NMT và failover/canary với workload tương đương.
6. **Security:** bảo vệ logs, heap dumps, JFR files và diagnostic endpoints.
7. **One-node rollout:** thay JVM flags ở một instance, restart đúng process, xác minh effective flags.
8. **Observe:** so RSS, heap/GC, native trends, error rate, p95/p99 và container OOM events.
9. **Rollback:** giữ phiên bản flags/config và capacity headroom để quay lại nếu lỗi.
10. **Lifecycle:** kiểm tra cleanup sau redeploy/scale-in, không để thread/connection từ WAR cũ.
11. **Repeat:** khi JDK, Tomcat, GC, protocol hoặc traffic mix thay đổi, đo lại budget.

Điều chỉnh `server.xml`, JVM flags và GC thường cần restart process theo cơ chế khởi động Tomcat đang dùng. Reload một WAR không thay đổi `-Xmx`, `-Xss` hoặc `MaxDirectMemorySize` của JVM hiện tại.

## 51. Checklist production

- [ ] Biết JVM memory limit và Tomcat đang chạy trên host, VM hay cgroup/container.
- [ ] Hiểu `-Xmx` chỉ giới hạn heap; không phải tổng process RSS.
- [ ] Biết các vùng heap, Metaspace, direct buffers, thread stacks và code cache.
- [ ] Phân biệt reserved/committed/used/RSS/cgroup usage trong dashboard.
- [ ] Theo dõi heap after GC và GC pause/overhead, không chỉ heap used tức thời.
- [ ] Theo dõi Metaspace/Compressed Class Space và loaded/unloaded classes.
- [ ] Theo dõi `java.nio BufferPool` direct/mapped nhưng không coi đó là toàn bộ native.
- [ ] Tính native memory headroom khi điều chỉnh `-Xmx`.
- [ ] Có memory budget theo thread count/stack, NIO/TLS, WebSocket và JDBC.
- [ ] Xác minh `-Xss` hợp lý; không hạ stack mà chưa kiểm thử.
- [ ] Hiểu virtual threads không dùng một native stack cho từng virtual thread.
- [ ] Kiểm tra effective JVM flags, JDK container awareness và cgroup limits.
- [ ] NMT nếu bật có overhead đã được đánh giá và không bị hiểu là toàn bộ native RSS.
- [ ] JFR/GC logs/dumps có quota, quyền và retention phù hợp.
- [ ] HeapDumpOnOutOfMemoryError không bị coi là bảo đảm khi kernel OOMKilled.
- [ ] Có lifecycle cleanup cho ThreadLocal, Executor, JDBC pool, WebSocket và MBeans.
- [ ] Có bài kiểm tra redeploy để phát hiện Webapp ClassLoader/Metaspace leak.
- [ ] Có dashboard heap/Metaspace/direct/threads/RSS/cgroup cùng request/DB metrics.
- [ ] Có runbook phân biệt Java heap OOME, Metaspace OOME, direct OOME và container OOMKilled.
- [ ] Mọi thay đổi memory flags được staging test, canary và rollback.

## 52. Câu hỏi tự kiểm tra

1. Vì sao một Tomcat có `-Xmx2g` vẫn có thể sử dụng RSS trên 2 GiB?
2. Heap, Metaspace, direct buffers và thread stack khác nhau về nội dung lưu trữ như thế nào?
3. Reserved address space có bằng committed hoặc RSS không? Vì sao?
4. `-Xms`, `-Xmx` và `MaxRAMPercentage` tác động ở đâu?
5. Tại sao JVM Metaspace tăng khi số WAR/loaded classes tăng?
6. Classloader cũ bị giữ sau redeploy có thể khiến heap và Metaspace không được giải phóng thế nào?
7. `-XX:MaxDirectMemorySize` có giới hạn mọi JNI/native allocation không?
8. JVM BufferPoolMXBean `direct` phản ánh những dữ liệu nào và bỏ sót những gì?
9. Khi nào `-Xss` quá nhỏ gây `StackOverflowError`? Khi nào số threads gây native OOM?
10. Với virtual threads, tại sao phép nhân `virtual_thread_count × -Xss` không phù hợp?
11. NMT khác RSS như thế nào? NMT có bao quát mọi native thư viện không?
12. Cgroup `memory.current` có nhất thiết bằng RSS của Tomcat process không?
13. Vì sao kernel OOMKilled có thể không tạo heap dump và `hs_err`?
14. Heap sau GC tăng đều nên kiểm tra cache/session/ThreadLocal ra sao?
15. Metaspace committed tăng sau redeploy có phải lúc nào cũng là leak không?
16. Tại sao tăng `-Xmx` có thể làm thiếu headroom cho direct buffers/native stacks?
17. Những chỉ số nào cần dùng để phân biệt heap leak và direct memory pressure?
18. Tomcat `maxThreads` và số platform threads thực tế khác nhau thế nào?
19. Nêu các bước an toàn để thu JFR hoặc heap dump trên staging và bảo vệ file.
20. Nếu RSS tăng nhưng heap/direct/NMT ổn, những nguồn memory nào cần điều tra?
21. Vì sao tăng heap không phải giải pháp chung cho mọi `OutOfMemoryError`?
22. Hãy lập memory budget cho một Tomcat container 4 GiB, nêu giả định và margin.

## 53. Kết luận

Trong Apache Tomcat, **heap chỉ là một phần của bộ nhớ JVM**. Object ứng dụng, session và cache thường dùng heap; **Metaspace** gắn với metadata của classes và Webapp ClassLoader; **direct buffers** liên quan NIO/I/O và có thể làm tăng native memory; **platform thread stacks** tiêu tốn không gian địa chỉ và một phần RAM ngoài heap. Bên cạnh đó còn **Code Cache, GC, JNI/native TLS và mapped memory**. Do vậy phải phân biệt `used`, `committed`, `reserved`, `RSS` và `cgroup memory usage` trước khi đưa ra kết luận.

Phương pháp vận hành bền vững là **dự trù tổng ngân sách và headroom**, quan sát đồng thời JVM MBeans, NMT, GC/JFR, process RSS và container events; phân biệt Java `OutOfMemoryError` với kernel OOM kill; quản lý lifecycle của WAR, session, threads, direct buffers và JDBC pools. Khi có bằng chứng rõ, mới điều chỉnh `-Xmx`, `MaxMetaspaceSize`, `MaxDirectMemorySize` hoặc `-Xss` qua staging test, canary và rollback. Mục tiêu không phải dùng hết RAM được cấp, mà là giúp Tomcat **phục vụ ổn định, giải phóng tài nguyên đúng vòng đời và có đủ headroom khi production gặp burst hoặc sự cố**.

