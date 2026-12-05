# Phân biệt GC pressure, memory leak và heap quá nhỏ

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Khi heap tăng, GC chạy dày hoặc ứng dụng gặp `OutOfMemoryError`, cần phân biệt ba nguyên nhân thường gặp: **GC pressure**, **memory leak** và **heap quá nhỏ**. Chúng có thể tạo ra triệu chứng giống nhau nhưng cần cách xử lý khác nhau.

GC pressure mô tả áp lực thu gom rác do ứng dụng cấp phát nhiều, giữ nhiều object hoặc thiếu khoảng trống cho collector hoạt động. Memory leak xảy ra khi ứng dụng giữ tham chiếu tới object không còn cần thiết, khiến chúng vẫn sống và không thể được thu gom. Heap quá nhỏ là tình trạng dung lượng heap tối đa không đủ cho working set hợp lệ và nhu cầu cấp phát trong workload dự kiến. Một hệ thống có thể đồng thời có hơn một vấn đề, ví dụ leak làm live set tăng cho đến khi heap trở nên quá nhỏ.

## 1. Nền tảng: allocation, reachability và garbage collection

### Object được cấp phát và thu gom như thế nào?

Trong JVM, object thông thường được cấp phát trên heap. Khi ứng dụng tạo object mới, JVM cần tìm vùng nhớ phù hợp và cập nhật trạng thái allocator. Khi object không còn reachable từ các GC root theo quy tắc của collector, vùng nhớ của object có thể được thu hồi trong một chu kỳ GC.

GC root thường gồm tham chiếu từ stack của thread đang hoạt động, static field, JNI reference và một số cấu trúc nội bộ JVM. Một object vẫn reachable nếu có đường tham chiếu từ root tới object đó, kể cả khi ứng dụng không còn ý định sử dụng nó. GC không thể tự biết object nào “không còn cần về mặt nghiệp vụ”; nó chỉ dựa vào reachability.

Ví dụ, một `Map` static giữ hàng triệu object theo key nhưng ứng dụng không còn cần các entry cũ. Các entry vẫn reachable từ static field nên GC không được phép thu gom chúng. Đây là dạng giữ tham chiếu gây memory leak ở cấp ứng dụng.

### Heap và các kiểu collector

Nhiều collector của HotSpot dùng mô hình generational, trong đó object mới thường được cấp phát ở vùng young generation. Object sống qua các lần thu gom có thể được promote sang old generation. Chi tiết vùng nhớ, cách di chuyển object và chính sách thu gom phụ thuộc collector và phiên bản JVM.

Với G1, heap được chia thành các region và collector chọn tập region để thu gom; không nên áp dụng cứng mô hình Eden/Survivor/Old theo cùng cách cho mọi collector. ZGC và Shenandoah có cơ chế concurrent relocation/compaction khác G1. Vì vậy, khi đọc metric, cần biết collector đang dùng và hiểu tên sự kiện tương ứng trong GC log.

### Các đại lượng cần phân biệt

| Đại lượng | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Heap used | Dung lượng heap đang được sử dụng tại thời điểm đo | Heap đang chiếm bao nhiêu? |
| Heap committed | Dung lượng heap JVM đã commit và có thể dùng | JVM đã commit bao nhiêu vùng heap? |
| Heap max | Giới hạn heap tối đa JVM có thể sử dụng | Heap có thể mở rộng tối đa đến đâu? |
| Live set / post-GC occupancy | Dung lượng object còn sống sau một chu kỳ thu gom được chọn | Có bao nhiêu object vẫn được giữ? |
| Allocation rate | Tốc độ cấp phát object mới | Ứng dụng tạo object nhanh đến mức nào? |
| Promotion rate | Tốc độ object được chuyển sang vùng sống lâu hơn theo collector | Có bao nhiêu dữ liệu đang tồn tại đủ lâu để được giữ lại? |
| GC pause | Thời gian ứng dụng bị dừng hoặc bị ảnh hưởng bởi pha GC | GC tác động đến latency ra sao? |

`Heap used` có thể tăng giảm theo chu kỳ. `Committed` có thể lớn hơn used và không nhất thiết giảm ngay sau GC. `Max` là giới hạn cấu hình/runtime, không phải dung lượng heap đang sử dụng. Với collector concurrent hoặc incremental, “post-GC occupancy” phải được hiểu theo loại chu kỳ cụ thể; không phải mọi chu kỳ đều thu gom toàn bộ heap.

`Heap used` tại một thời điểm có thể gồm cả object đã unreachable nhưng chưa được GC thu gom. Vì vậy, một snapshot heap used không tự cho biết live set. `Committed` cũng không đồng nghĩa toàn bộ vùng nhớ đã trở thành resident trong RAM; việc commit/uncommit và mức resident phụ thuộc JVM, collector và hệ điều hành.

## 2. GC pressure là gì?

**GC pressure** là tình trạng hoạt động cấp phát và thu gom rác tạo ra chi phí đáng kể cho CPU, pause time hoặc throughput. GC pressure có thể xuất hiện dù ứng dụng không bị leak.

Các nguyên nhân phổ biến:

- Allocation rate cao do tạo nhiều object tạm trong vòng lặp, serialization, parsing, mapping hoặc xử lý collection.
- Working set lớn khiến collector phải quét, đánh dấu hoặc di chuyển nhiều object.
- Object sống lâu hơn dự kiến và được promote, làm tăng công việc thu gom vùng old/long-lived.
- Batch, queue hoặc concurrency quá lớn làm nhiều object cùng tồn tại.
- Payload lớn tạo nhiều bản sao trên heap.
- Heap headroom thấp khiến GC phải chạy thường xuyên để tạo chỗ cho allocation tiếp theo.
- Collector hoặc cấu hình GC chưa phù hợp với latency/throughput target của workload.

GC pressure không đồng nghĩa với memory leak. Một ứng dụng có thể tạo hàng trăm MB object tạm mỗi giây, nhưng sau mỗi chu kỳ young GC phần lớn object biến mất và live set vẫn ổn định. Khi đó GC pressure có thể cao do allocation churn dù không có object bị giữ bất thường.

### Dấu hiệu thường gặp

- Young/minor GC xảy ra dày, allocation rate cao.
- CPU time dành cho GC tăng và CPU dành cho nghiệp vụ giảm.
- Pause time hoặc tổng thời gian GC tăng; p95/p99 latency có thể xấu đi.
- Allocation stalls hoặc thời gian cấp phát tăng khi heap không còn đủ vùng trống.
- Promotion rate cao hoặc old generation tăng nhanh khi workload giữ object lâu.
- Throughput không tăng tương ứng khi tăng concurrency.

Các dấu hiệu này cần được đối chiếu với collector. Ví dụ, G1 có young, mixed và concurrent marking cycle; ZGC/Shenandoah có các pha concurrent khác nhau. Một con số “GC count” đơn lẻ không đủ để kết luận ứng dụng đang bị pressure.

## 3. Memory leak là gì?

**Memory leak** trong Java xảy ra khi object không còn cần cho nghiệp vụ nhưng vẫn reachable do tham chiếu còn tồn tại. GC hoạt động đúng theo reachability nhưng không thể thu hồi những object đó.

Leak thường biểu hiện theo thời gian: live set sau các chu kỳ thu gom tương đương tăng dần qua các giờ/ngày hoặc qua các vòng xử lý lặp lại. Khi live set tăng, heap headroom giảm; cuối cùng GC có thể chạy thường xuyên và ứng dụng gặp `OutOfMemoryError`.

### Những mẫu leak phổ biến

**Collection hoặc cache không giới hạn**

```java
import java.util.HashMap;
import java.util.Map;

public final class RequestHistory {
    private static final Map<String, RequestInfo> HISTORY = new HashMap<>();

    public void record(String id, RequestInfo info) {
        HISTORY.put(id, info); // không có giới hạn hoặc eviction
    }
}
```

Nếu key không được loại bỏ, map tiếp tục giữ `RequestInfo` và toàn bộ object graph mà chúng tham chiếu. Dùng cache có giới hạn kích thước, TTL/expiry hoặc eviction policy phù hợp với nghiệp vụ.

**Listener/callback không được deregister**

Một object đăng ký listener vào event bus hoặc framework sống lâu. Nếu không hủy đăng ký khi component kết thúc vòng đời, event bus có thể giữ listener và các object mà listener tham chiếu.

**ThreadLocal không được xóa**

Thread pool tái sử dụng worker thread. Giá trị `ThreadLocal` có thể tồn tại suốt thời gian thread sống nếu không gọi `remove()` ở đúng lifecycle boundary, khiến object gắn với request cũ bị giữ lại.

```java
private static final ThreadLocal<RequestContext> CONTEXT = new ThreadLocal<>();

public void handle(Request request) {
    try {
        CONTEXT.set(buildContext(request));
        process(request);
    } finally {
        CONTEXT.remove();
    }
}
```

**Queue hoặc executor tích lũy tác vụ**

Producer tạo task nhanh hơn consumer. Queue không giới hạn giữ task, closure và payload; dù mỗi task sẽ hoàn tất nếu có đủ thời gian, backlog có thể làm heap tăng rất lớn. Dùng bounded queue, giới hạn concurrency và backpressure.

**ClassLoader leak**

Ứng dụng hot deploy hoặc plugin system có thể giữ tham chiếu đến class, thread, `ThreadLocal`, static registry hoặc driver thuộc classloader cũ. ClassLoader cũ không được thu gom vì còn đường tham chiếu từ một root sống lâu.

**Tích lũy object trong session/persistence context**

ORM có thể giữ entity đã load trong session. Nếu job xử lý hàng trăm nghìn entity mà không giới hạn persistence context, heap tăng theo số entity được quản lý.

### Leak không nhất thiết nằm trong Java heap

Tài nguyên native/direct memory, JNI allocation, memory-mapped region, thread stack, socket buffer hoặc thư viện native có thể tăng mà heap dump không cho thấy nguyên nhân. Cần phân biệt Java heap leak với native/off-heap leak và memory pressure ở cấp container.

## 4. Heap quá nhỏ là gì?

Heap quá nhỏ xảy ra khi `-Xmx` hoặc giới hạn heap hữu hiệu không đủ cho live set hợp lệ, working set đỉnh và khoảng trống cần thiết để collector hoạt động hiệu quả.

Ví dụ, một service cần giữ cache hợp lệ 2,5 GiB, working set xử lý đồng thời 1 GiB và object tạm/GC headroom khác. Nếu heap max chỉ 3 GiB, collector có thể phải chạy thường xuyên dù không có leak. Tăng heap có thể cải thiện nếu container còn ngân sách bộ nhớ và cache/working set là nhu cầu hợp lệ.

### Dấu hiệu thường gặp

- Heap sau các chu kỳ thu gom phù hợp ổn định nhưng luôn gần `Xmx`.
- Allocation rate không bất thường, nhưng khoảng trống giữa live set và heap max quá nhỏ.
- GC xảy ra dày khi tải bình thường hoặc chỉ cần một burst nhỏ là heap chạm trần.
- Tăng `Xmx` trong giới hạn container giúp giảm GC pressure và cải thiện latency mà live set vẫn ổn định.
- Không thấy xu hướng live set tăng liên tục theo thời gian dưới cùng workload.

Heap quá nhỏ là kết luận cần được kiểm chứng. Nếu live set tiếp tục tăng theo thời gian, chỉ tăng `Xmx` có thể trì hoãn OOM mà không sửa nguyên nhân leak.

## 5. So sánh ba tình trạng

| Quan sát | GC pressure do allocation | Memory leak / retention bất thường | Heap quá nhỏ |
|---|---|---|---|
| Allocation rate | Thường cao | Có thể bình thường hoặc cao | Có thể bình thường hoặc cao theo workload |
| Live set sau chu kỳ GC tương đương | Thường ổn định | Tăng dần qua thời gian | Ổn định nhưng gần giới hạn |
| Heap used trước GC | Dao động mạnh theo allocation | Xu hướng nền tăng | Thường nhanh chóng chạm ngưỡng |
| GC frequency | Có thể cao | Tăng khi live set lớn dần | Cao do headroom thấp |
| CPU GC | Có thể tăng do nhiều object tạm | Tăng khi phải xử lý live set lớn | Tăng do thiếu khoảng trống |
| Heap dump | Nhiều object tạm hoặc allocation hotspot | Có dominator/retention path bất thường | Live object có thể hợp lệ, phù hợp workload |
| Hướng xử lý | Giảm allocation churn/working set | Tìm và loại bỏ đường tham chiếu không cần | Tăng heap có kiểm soát hoặc giảm working set |

Các cột không loại trừ lẫn nhau. Leak có thể làm live set lớn, từ đó tạo heap pressure. Heap nhỏ có thể khiến allocation rate bình thường vẫn dẫn đến GC dày. Hãy xác định nguyên nhân gốc bằng xu hướng live set, allocation profile, heap dump và ngân sách container.

## 6. Đọc heap theo thời gian: điều gì xảy ra sau GC?

Một biểu đồ heap used dạng răng cưa thường cho thấy allocation làm heap tăng, sau đó GC thu hồi một phần object và heap used giảm. Hình dạng răng cưa tự nó không phải dấu hiệu leak.

Điều cần quan sát là **mức nền sau các chu kỳ thu gom tương đương**:

- Nếu mức nền ổn định nhưng răng cưa dày và biên độ lớn, nghiêng về allocation pressure hoặc batch/working set lớn.
- Nếu mức nền tăng dần qua nhiều chu kỳ và cùng một loại workload, nghi ngờ object retention hoặc leak.
- Nếu mức nền ổn định nhưng sát heap max, nghi heap thiếu headroom.
- Nếu heap used thấp nhưng RSS/container memory cao, điều tra direct/native memory, thread stack, mmap hoặc memory kernel.

Không so sánh tùy tiện mọi điểm “sau GC”. G1 mixed collection không thu gom toàn bộ old regions; concurrent collector có thể chưa hoàn tất chu kỳ; metric scrape có thể không trùng thời điểm GC. Hãy đối chiếu GC event/cause, loại collector, thời điểm và occupancy tương ứng.

Một xu hướng đáng tin cậy cần cùng điều kiện hoặc đã chuẩn hóa theo workload: request rate, batch size, số cache entry, số replica, dữ liệu được giữ và thời gian chạy. Nếu lượng công việc hoặc cache tăng hợp lệ, live set tăng không nhất thiết là leak.

## 7. Metric và log cần theo dõi

### Nhóm metric JVM/GC

| Metric | Ý nghĩa chẩn đoán |
|---|---|
| Heap used/committed/max | Mức dùng, dung lượng đã commit và trần heap |
| Heap occupancy sau GC | Xu hướng live set và mức giữ object |
| Allocation rate | Tốc độ tạo object mới, hữu ích để phát hiện allocation churn |
| Promotion rate / old-gen occupancy | Object sống lâu, pressure ở vùng old hoặc collector tương ứng |
| GC count và GC cause | Tần suất và nguyên nhân các chu kỳ thu gom |
| Pause duration p50/p95/p99 và tổng pause | Tác động đến latency và thời gian ứng dụng bị dừng |
| Concurrent GC cycle duration | Chi phí và thời gian collector chạy song song với ứng dụng |
| Allocation failure / evacuation failure / to-space exhausted | Dấu hiệu collector không đáp ứng kịp hoặc thiếu vùng trống, tùy collector |
| Class histogram / retained size | Class và object graph đang giữ bộ nhớ |

### Nhóm metric ngoài heap

- Direct buffer pool: count, total capacity và memory used.
- Metaspace và compressed class space.
- Thread count và thread stack footprint ước lượng.
- Native memory theo nhóm JVM nếu bật Native Memory Tracking.
- Process RSS/working set và container memory usage/limit.
- Container OOM events, restart count và kernel OOM kill nếu có.

### Bật GC log trên JDK hiện đại

Với HotSpot JDK 9 trở lên, unified logging có thể được bật bằng:

```bash
java \
  -Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags:filecount=5,filesize=20M \
  -jar service.jar
```

Tên tag và mức chi tiết có thể khác giữa phiên bản/collector. GC log giúp xem loại event, nguyên nhân, thời gian pause, heap trước/sau và các pha concurrent. Không chỉ đếm số dòng `Pause`; cần phân biệt young, mixed, full, concurrent cycle và sự kiện đặc thù của collector.

Với JDK cũ, tùy chọn logging có thể là `-XX:+PrintGCDetails`, `-XX:+PrintGCDateStamps` và `-Xloggc:<file>`. Cú pháp chính xác phụ thuộc phiên bản JDK.

## 8. Dùng JFR để phân biệt allocation pressure và retention

Java Flight Recorder (JFR) có thể ghi allocation sample, object allocation theo class/thread, GC event, pause, thread, lock và hoạt động JVM. Nó phù hợp để xác định nơi tạo object và tương quan allocation với GC.

Khởi chạy ứng dụng với recording:

```bash
java -XX:StartFlightRecording=filename=memory.jfr,settings=profile,dumponexit=true -jar service.jar
```

Hoặc bắt đầu recording trong process đang chạy nếu JDK và quyền attach cho phép:

```bash
jcmd <PID> JFR.start name=memory settings=profile duration=120s filename=memory.jfr
```

JFR giúp trả lời:

- Class nào được cấp phát nhiều nhất?
- Thread hoặc call path nào tạo nhiều object?
- Allocation rate tăng vào thời điểm nào?
- GC pause và concurrent cycle tương quan ra sao với tải?
- Có lock contention hoặc thread behavior làm công việc kéo dài và giữ object lâu không?

JFR allocation sampling thường không ghi nhận mọi allocation một cách đầy đủ như instrumentation từng allocation; hãy hiểu sampling và cấu hình recording trước khi suy ra số byte chính xác. Dùng JFR để khoanh vùng, sau đó kết hợp heap histogram/dump khi cần phân tích object đang sống.

## 9. Heap histogram và heap dump: tìm object đang được giữ

### Histogram

Heap histogram cho biết số lượng instance và tổng shallow size theo class. Nó giúp xác định class nào chiếm nhiều object/byte, nhưng shallow size không bao gồm toàn bộ object graph được tham chiếu.

```bash
jcmd <PID> GC.class_histogram
```

Histogram có thể gây chi phí đáng kể tùy heap và JVM. Thực hiện ở thời điểm phù hợp và đánh giá tác động trước khi dùng trên production.

### Heap dump

Heap dump ghi lại object và quan hệ tham chiếu tại thời điểm chụp. Dùng MAT hoặc công cụ tương đương để xem:

- Dominator tree và retained heap.
- Paths to GC roots.
- Object nào giữ collection, cache, listener hoặc classloader lớn.
- Các instance cùng class tăng theo thời gian.
- Một object nhỏ giữ một graph lớn thông qua field tham chiếu.

Có thể tạo heap dump bằng:

```bash
jcmd <PID> GC.heap_dump /path/to/heap.hprof
```

Tùy JVM, lệnh này có thể yêu cầu GC và gây pause; file dump có thể rất lớn và chứa dữ liệu nhạy cảm trong heap. Hãy bảo vệ quyền truy cập, dung lượng đĩa, quy trình lưu trữ và chính sách dữ liệu trước khi chụp. Tránh tạo dump lặp lại liên tục khi hệ thống đang thiếu tài nguyên.

### Cách đọc dominator và retained heap

Shallow size là kích thước trực tiếp của một object. Retained heap là lượng bộ nhớ có thể được thu hồi nếu object/dominator đó và những object chỉ được giữ bởi nó trở nên unreachable. Một `HashMap` có shallow size nhỏ nhưng retained heap lớn vì nó giữ hàng triệu entry và object graph.

Trong MAT, xem dominator tree rồi lần theo path to GC roots để xác định ai giữ object. Nếu root là static map, ThreadLocal, listener registry hoặc queue, kiểm tra lifecycle và chính sách eviction/cleanup. Đừng chỉ xóa object trong heap dump hoặc kết luận leak từ class có số instance lớn; cần xác minh object đó còn cần thiết theo nghiệp vụ hay không.

## 10. Xác định heap quá nhỏ bằng capacity planning

Heap cần đủ cho live set hợp lệ, working set của request/batch đồng thời, object tạm giữa các chu kỳ GC và khoảng headroom mà collector cần.

Một mô hình sizing sơ bộ:

\[
Xmx_{target} \geq L_{peak} + W_{transient} + H_{GC}
\]

Trong đó:

- `L_peak` là live set đỉnh hợp lệ dưới workload mục tiêu.
- `W_transient` là working set tăng thêm do request, batch, queue và concurrency.
- `H_GC` là khoảng trống cần thiết cho allocation, evacuation/relocation và biến động tải theo collector.

Các thành phần có thể chồng lấp; đây là mô hình tư duy, không phải công thức cộng chính xác cho mọi collector. Hãy đo occupancy và peak dưới tải đại diện, sau đó kiểm thử với burst/soak và headroom rõ ràng.

### Ví dụ sizing

Giả sử service có live set ổn định khoảng 2,2 GiB sau các chu kỳ GC tương đương. Trong giờ cao điểm, request và batch đồng thời tạo thêm khoảng 0,8 GiB object đang sống; collector cần thêm vùng trống để hoạt động hiệu quả. Heap max 3 GiB có thể không đủ headroom. Nếu container memory limit là 6 GiB và các thành phần ngoài heap được đo khoảng 1,5 GiB, có thể thử tăng `Xmx` có kiểm soát, vẫn giữ dự phòng cho native memory và biến động.

Không chọn `Xmx` bằng toàn bộ memory limit container. Tổng memory của process còn có metaspace, code cache, thread stack, direct buffer, JNI/native allocation, GC metadata, memory-mapped file và phần native của thư viện. Container có thể bị OOM kill dù heap chưa đạt `Xmx`.

## 11. Ngân sách bộ nhớ container và JVM

Một container Java cần ngân sách tổng thể:

\[
M_{container} \approx M_{heap} + M_{metaspace} + M_{code} + M_{stacks} + M_{direct/native} + M_{other} + H
\]

Trong đó `H` là headroom cho biến động, kernel-accounted memory và các thành phần không được mô hình hóa đầy đủ. Công thức là khung capacity planning; các vùng nhớ có thể được commit/resident theo thời gian và cách accounting phụ thuộc kernel/runtime.

| Thành phần | Nguồn tiêu thụ | Cách quan sát |
|---|---|---|
| Java heap | Object, collection, payload, cache, queue | JVM heap metrics, GC log, heap dump |
| Metaspace/class space | Metadata class và classloader | JMX/JVM metrics, `jcmd VM.classloader_stats` tùy JDK |
| Code cache | JIT compiled code | JVM code cache metrics |
| Thread stack | Stack của platform thread và native thread | Thread count, cấu hình `-Xss`, process/container memory |
| Direct/native memory | DirectByteBuffer, JNI, thư viện native | BufferPoolMXBean, NMT, profiler native |
| GC/runtime structures | Card table, remembered set, mark bitmap và metadata tùy collector | GC log, NMT một phần, JVM metrics |
| Mapped file/kernel | mmap, socket buffer và các vùng kernel được tính vào cgroup | RSS/PSS, cgroup memory metrics, OS tools |

`-Xmx` chỉ giới hạn Java heap. `-XX:MaxDirectMemorySize` có thể giới hạn direct buffer memory do JVM quản lý theo cơ chế tương ứng, nhưng không bao phủ mọi native allocation. `-Xss` ảnh hưởng kích thước stack mỗi platform thread; tăng số thread có thể làm memory footprint tăng dù heap không đổi.

### Xem bộ nhớ container

Với cgroup v2, có thể xem:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
```

`memory.current` là mức memory đang được cgroup tính, `memory.max` là giới hạn (hoặc `max` nếu không đặt hard limit), và `memory.events` có thể cho biết sự kiện như `oom` hoặc `oom_kill`. Đường dẫn có thể khác theo cgroup namespace/mount. Cần đối chiếu đúng cgroup của container/Pod.

`memory.current` có thể bao gồm anonymous memory, file cache và các loại memory khác theo accounting của kernel. Khi cần phân tích chi tiết, xem thêm `memory.stat`; không nên coi toàn bộ chênh lệch giữa RSS và heap là leak native nếu chưa tách các loại memory.

## 12. Phân biệt Java heap OOM và container OOM

Không phải mọi sự cố “out of memory” đều là heap leak.

| Triệu chứng | Phạm vi | Hướng điều tra |
|---|---|---|
| `java.lang.OutOfMemoryError: Java heap space` | Java heap không thể đáp ứng allocation | Heap occupancy, live set, heap dump, GC log, `Xmx` |
| `GC overhead limit exceeded` | JVM dành quá nhiều thời gian GC nhưng thu hồi quá ít theo điều kiện của JVM | Live set, leak/retention, heap sizing, allocation pressure |
| `OutOfMemoryError: Metaspace` | Metaspace/class metadata | Classloader, dynamic class generation, metaspace usage |
| `OutOfMemoryError: Direct buffer memory` | Direct buffer memory theo giới hạn JVM | DirectBufferPool, buffer lifecycle, `MaxDirectMemorySize` |
| Native allocation failure | Native memory/JVM/OS không cấp phát được | NMT, RSS, thread count, JNI/native library và OS limits |
| Container bị OOM kill/restart, không có Java OOME rõ ràng | Cgroup memory limit hoặc host pressure | `memory.events`, kernel/container events, RSS và tổng memory budget |

Nếu kernel OOM killer kết thúc process, JVM có thể không có cơ hội ghi stack trace hoặc heap dump. Kiểm tra container status, exit code, restart reason và kernel log/monitoring của nền tảng.

## 13. Native Memory Tracking và direct buffer

Native Memory Tracking (NMT) có thể theo dõi một số nhóm native memory do HotSpot quản lý. Cần bật từ lúc JVM khởi động:

```bash
java -XX:NativeMemoryTracking=summary -jar service.jar
```

Sau đó có thể xem:

```bash
jcmd <PID> VM.native_memory summary
```

NMT có overhead và không bao phủ toàn bộ bộ nhớ do mọi thư viện native hoặc kernel sử dụng. Nó hỗ trợ phân tích xu hướng, không phải tổng RSS chính xác. Chọn `summary` hoặc `detail` theo nhu cầu và chi phí chấp nhận được.

Direct buffer có thể được theo dõi qua `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d used=%d capacity=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getMemoryUsed(),
        pool.getTotalCapacity()
    );
}
```

Theo dõi direct memory cùng heap và RSS. Nếu heap ổn định nhưng direct buffer used hoặc container memory tăng liên tục, hãy kiểm tra vòng đời buffer, reference count và native allocation.

## 14. Quy trình chẩn đoán theo thứ tự

Khi GC dày hoặc memory tăng, thực hiện theo trình tự để tránh thay đổi cấu hình trước khi biết nguyên nhân:

1. **Xác định phạm vi sự cố:** Java heap, process RSS, direct/native memory hay container memory; kiểm tra OOME, OOM kill và restart event.
2. **Ghi nhận cấu hình:** JDK, collector, `Xms`, `Xmx`, direct memory limit, thread count, container memory limit và CPU limit.
3. **Đối chiếu tải:** request rate, concurrency, batch size, queue depth, payload size, cache size và thời điểm deploy.
4. **Đọc GC log:** loại event/cause, pause, allocation/occupancy trước-sau, concurrent cycle, promotion và dấu hiệu evacuation/allocation failure.
5. **Quan sát live set:** so sánh occupancy sau các chu kỳ tương đương qua nhiều cửa sổ thời gian dưới workload có thể so sánh.
6. **Đo allocation:** dùng JFR để tìm class/thread/call path tạo object nhiều; xác định allocation churn hay object retention.
7. **Chụp histogram/dump khi cần:** tìm dominator, retained heap và path to GC roots; xác minh object có còn cần thiết không.
8. **Đối chiếu native/container:** xem NMT, direct buffer, thread count, RSS, cgroup memory usage/events.
9. **Thử một giả thuyết:** giảm allocation, giới hạn cache/queue/concurrency, sửa lifecycle, tăng heap trong ngân sách hoặc thay đổi cấu hình collector có kiểm soát.
10. **Benchmark và soak test:** so sánh throughput, p95/p99, GC CPU/pause, live set, allocation rate và container headroom trước/sau.

Không ép gọi `System.gc()` để “kiểm tra leak” trong production. Lệnh này không bảo đảm mọi object không cần thiết sẽ được thu gom ngay và có thể gây pause lớn. Hãy dùng GC log, heap dump và profiler để xác định reachability.

## 15. Chọn biện pháp theo nguyên nhân

| Nguyên nhân đã xác nhận | Biện pháp phù hợp | Điều cần kiểm chứng |
|---|---|---|
| Allocation churn cao | Giảm object trung gian, tránh copy payload, tối ưu parsing/serialization, dùng primitive hoặc cấu trúc dữ liệu phù hợp khi có lợi | Allocation rate, GC CPU/pause và CPU time/request |
| Batch/working set quá lớn | Giảm page/batch size, streaming, bounded queue, bounded concurrency | Peak heap, live set, throughput và thời gian xử lý |
| Cache/collection leak | Giới hạn size, TTL, eviction, cleanup hoặc bỏ tham chiếu đúng lifecycle | Retained heap và xu hướng entry/object sau tải |
| Listener/ThreadLocal leak | Deregister/remove trong cleanup/finally, dừng thread và executor đúng vòng đời | Path to GC roots, thread count và live set |
| ORM giữ entity | Flush/clear theo batch phù hợp, projection hoặc cursor | Persistence context size, heap sau GC và DB transaction |
| Heap max không đủ cho live set hợp lệ | Tăng `Xmx` trong memory budget hoặc giảm working set/cache/concurrency | GC frequency, latency, RSS và container headroom |
| Direct/native memory tăng | Kiểm soát buffer lifecycle, pool capacity, JNI/native allocations và thread stack | NMT, BufferPoolMXBean, RSS và cgroup memory |
| Collector chưa phù hợp | Đánh giá collector/flags bằng benchmark theo SLO | Pause distribution, throughput, CPU và memory overhead |

Object pooling không phải giải pháp mặc định cho GC pressure. Pool có thể giữ object sống lâu hơn, làm live set tăng và tạo contention. Chỉ dùng khi allocation/benchmark chứng minh có lợi và lifecycle/size được giới hạn rõ ràng.

## 16. Ví dụ phân tích ba tình huống

### Tình huống A: allocation cao nhưng không leak

Một API tạo nhiều `String`, map và DTO khi parse JSON. Heap used tăng nhanh từ 1 GiB lên 3 GiB, sau young GC giảm về khoảng 1,2 GiB. Mức nền sau GC ổn định trong suốt tải; JFR cho thấy allocation tập trung ở parser và mapper. Đây là dấu hiệu allocation churn/GC pressure. Tối ưu parser, tránh tạo bản sao và xử lý theo chunk có thể giảm allocation.

### Tình huống B: live set tăng qua từng giờ

Một service có heap max 4 GiB. Sau các chu kỳ GC tương đương, occupancy tăng từ 1,5 GiB lên 2,1 GiB rồi 3,2 GiB dù request rate và cache workload tương đương. Heap dump cho thấy static map giữ object theo request ID không có eviction; dominator tree cho thấy map giữ phần lớn retained heap. Đây là memory leak/retention bất thường. Tăng `Xmx` có thể trì hoãn sự cố nhưng không loại bỏ đường tham chiếu.

### Tình huống C: live set ổn định nhưng sát Xmx

Một service giữ cache hợp lệ và dữ liệu session với live set sau GC khoảng 3,4 GiB. Heap max chỉ 3,6 GiB; khi traffic tăng, object tạm làm heap nhanh chóng chạm giới hạn và GC chạy liên tục. Live set không tăng theo thời gian và heap dump không cho thấy retention bất thường. Đây có thể là heap quá nhỏ hoặc working set/concurrency quá lớn. Cần thử giảm concurrency/cache hoặc tăng `Xmx` trong ngân sách container, sau đó benchmark lại.

## 17. Những điểm cần ghi nhớ

- GC pressure là chi phí cấp phát/thu gom cao; nó có thể xảy ra khi live set ổn định và không có leak.
- Memory leak là object không còn cần thiết nhưng vẫn reachable; live set sau các chu kỳ thu gom tương đương thường tăng theo thời gian.
- Heap quá nhỏ là thiếu dung lượng cho live set hợp lệ, working set đỉnh và GC headroom; live set có thể ổn định nhưng sát `Xmx`.
- Heap used, committed, max, live set và allocation rate là các đại lượng khác nhau; không kết luận từ một biểu đồ heap duy nhất.
- GC log và JFR giúp hiểu loại GC, pause, allocation và call path; heap histogram/dump giúp tìm object đang giữ bộ nhớ và đường tới GC root.
- Heap dump và diagnostic command có thể gây pause, tiêu thụ CPU/đĩa và chứa dữ liệu nhạy cảm; cần quản lý an toàn.
- `Xmx` không phải memory limit của container. Metaspace, code cache, thread stack, direct/native memory và kernel-accounted memory cũng tiêu thụ ngân sách.
- Phân biệt Java heap OOME, direct/native OOM và container OOM kill trước khi chọn biện pháp.
- Sửa leak bằng cách loại bỏ retention path; giảm GC pressure bằng cách giảm allocation/working set; chỉ tăng heap khi container còn headroom và live set là hợp lệ.

Phân biệt đúng GC pressure, memory leak và heap quá nhỏ giúp chọn giải pháp dựa trên bằng chứng. Theo dõi live set và allocation cùng GC log, heap dump và memory container sẽ cho biết ứng dụng đang tạo object quá nhanh, giữ object quá lâu hay đơn giản cần thêm headroom cho workload hợp lệ.
