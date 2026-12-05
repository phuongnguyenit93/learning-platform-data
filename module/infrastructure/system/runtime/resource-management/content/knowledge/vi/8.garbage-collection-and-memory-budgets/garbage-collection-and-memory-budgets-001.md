# Vai trò của GC trong thu hồi đối tượng không còn được tham chiếu

## 1. Garbage collector giải quyết vấn đề gì?

Trong Java, object thông thường được cấp phát trên heap. Khi ứng dụng không còn cần một object, lập trình viên không gọi `free()` cho từng object như trong nhiều ngôn ngữ quản lý bộ nhớ thủ công. JVM sử dụng **garbage collector (GC)** để xác định object nào còn có thể được truy cập và thu hồi vùng nhớ của những object không còn reachable.

GC giúp giảm lỗi giải phóng bộ nhớ quá sớm, giải phóng hai lần hoặc quên giải phóng object trên heap. Tuy nhiên, GC không hiểu ý nghĩa nghiệp vụ của object. Nó không biết một session đã hết hạn, một cache entry đã lỗi thời hay một request đã hoàn tất nếu các tham chiếu vẫn còn tồn tại. Nhiệm vụ của GC là quản lý khả năng truy cập trong đồ thị object và thu hồi bộ nhớ heap khi object không còn được giữ bởi các đường tham chiếu hợp lệ.

Trong `RUNTIME_RESOURCE_MANAGEMENT`, cần hiểu vai trò của GC cùng với ngân sách bộ nhớ JVM/container. GC có thể tái sử dụng heap đã cấp phát, nhưng không làm cho mọi loại bộ nhớ của tiến trình biến mất và cũng không thay thế việc đóng file, socket, connection hoặc giải phóng native resource bằng API tương ứng.

## 2. Reachability: tiêu chí để xác định object còn sống

GC dựa trên **reachability** (khả năng truy cập). Một object được xem là reachable nếu có thể đi theo một chuỗi tham chiếu hợp lệ từ một điểm gốc mà JVM đang xem là còn sống tới object đó.

Các điểm gốc này được gọi là **GC roots**. Những nguồn phổ biến gồm:

- Tham chiếu trong stack frame của các thread đang hoạt động.
- Tham chiếu trong các thanh ghi hoặc cấu trúc nội bộ mà JVM dùng để theo dõi trạng thái thread.
- Static field thuộc class/classloader còn được giữ sống.
- JNI local/global references và các handle do native code giữ.
- Một số tham chiếu nội bộ của JVM, classloader, monitor hoặc runtime.

Danh sách và cách biểu diễn GC roots là chi tiết triển khai JVM. Khi điều tra heap dump, công cụ có thể trình bày chúng dưới các nhóm như thread, class, JNI global hoặc system class. Điều quan trọng là xác định được đường tham chiếu từ root tới object cần điều tra.

### 2.1. Đồ thị tham chiếu

Có thể hình dung heap như một đồ thị: mỗi object là một node, mỗi field tham chiếu là một cạnh. GC bắt đầu từ các root và lần theo các cạnh để đánh dấu object có thể truy cập.

```mermaid
flowchart TD
    R[GC root: thread stack] --> A[RequestHandler]
    A --> B[RequestContext]
    B --> C[Payload]
    S[GC root: static field] --> D[ApplicationCache]
    D --> E[SharedConfig]
    X[Object không có đường đi từ root] -.-> Y[Object tạm]
```

Trong hình, `RequestHandler`, `RequestContext` và `Payload` còn reachable qua thread stack. `ApplicationCache` và `SharedConfig` còn reachable qua static field. `Object tạm` không có đường đi từ GC root nên có thể trở thành eligible for collection.

### 2.2. Object tham chiếu vòng vẫn có thể được thu gom

GC hiện đại không chỉ đếm số tham chiếu đến một object. Nếu hai object tham chiếu lẫn nhau nhưng không có đường đi từ bất kỳ GC root nào, cả hai đều có thể được thu gom.

```java
final class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
// Hai Node vẫn tham chiếu lẫn nhau nhưng không còn reachable từ root.
```

Sau khi các biến giữ tham chiếu từ phạm vi đang hoạt động không còn được dùng và không còn đường tham chiếu khác, chu trình `first`–`second` không giữ được chính nó khỏi GC. Đây là điểm khác biệt quan trọng giữa thuật toán tracing GC và cơ chế reference counting thuần túy.

## 3. Strong reference và các mức reachability

Với tham chiếu Java thông thường, một object được giữ sống khi còn đường tham chiếu mạnh từ GC root. Java cũng có các loại tham chiếu trong package `java.lang.ref` với semantics khác nhau.

| Loại tham chiếu | Ý nghĩa khái quát | Ứng dụng thường gặp và lưu ý |
|---|---|---|
| Strong | Tham chiếu thông thường; object còn reachable khi có đường strong reference từ root | Quan hệ sở hữu và sử dụng object trong ứng dụng |
| Soft | Object có thể được giữ đến khi JVM cần bộ nhớ; GC có thể xóa soft reference | Cơ chế giữ dữ liệu có thể tái tạo, nhưng không phải cache có TTL/capacity đáng tin cậy |
| Weak | Không giữ object sống trước một lần xử lý weakly reachable phù hợp | Registry hoặc map có key yếu, quan hệ phụ trợ không nên kéo dài vòng đời key |
| Phantom | `get()` không cung cấp object; reference có thể được enqueue sau khi object trở nên phantom reachable và xử lý reachability liên quan hoàn tất | Theo dõi trạng thái sau khi object không còn truy cập được; dùng cùng `ReferenceQueue` và cơ chế cleanup phù hợp |

Strong reference là mặc định. Chỉ khi không còn đường strong reference từ root thì object mới có thể đi vào các mức reachability yếu hơn và đủ điều kiện để GC xử lý theo semantics tương ứng.

### 3.1. Soft reference không phải chính sách cache

`SoftReference` cho phép JVM giữ object đến khi cần thu hồi bộ nhớ, nhưng ứng dụng không có deadline hoặc capacity rõ ràng cho việc xóa. Thời điểm và lựa chọn object bị xóa phụ thuộc JVM và áp lực bộ nhớ. Nếu nghiệp vụ cần TTL, giới hạn byte, eviction, thống kê hit/miss hoặc cách ly theo tenant, hãy dùng cache có chính sách rõ ràng.

Không nên dùng soft reference như một cách né lập ngân sách heap. Dưới áp lực bộ nhớ, nhiều entry có thể bị xóa cùng lúc và tạo ra một đợt cache miss lớn, làm tăng tải lên dependency.

### 3.2. Weak reference và vòng đời key

`WeakReference` không giữ referent sống chỉ vì chính weak reference còn tồn tại. Khi referent không còn strong hoặc soft reachable và chỉ còn weak reachability, GC có thể xóa weak reference và đưa nó vào `ReferenceQueue` nếu được đăng ký.

`WeakHashMap` dùng weak reference cho key, nhưng value vẫn được map giữ mạnh. Nếu value trực tiếp hoặc gián tiếp tham chiếu ngược tới key, key có thể vẫn reachable qua đường `map -> value -> key`; khi đó mục nhập không biến mất như mong đợi. Cần xem toàn bộ đồ thị tham chiếu, không chỉ nhìn loại collection.

### 3.3. Phantom reference và cleanup

`PhantomReference` không phải cách lấy lại object để tiếp tục sử dụng. Nó phục vụ theo dõi trạng thái reachability muộn hơn và thường đi cùng `ReferenceQueue`. Với tài nguyên native, API như `Cleaner` hoặc wrapper `AutoCloseable` có thể cung cấp cơ chế cleanup dự phòng, nhưng đường đi chính vẫn nên là đóng tường minh.

## 4. GC thu hồi object như thế nào?

Các collector khác nhau có thuật toán và cách tổ chức heap khác nhau, nhưng nhiều thuật toán tracing có các bước khái quát:

1. **Mark:** bắt đầu từ GC roots, duyệt đồ thị và đánh dấu object reachable.
2. **Reclaim:** thu hồi hoặc tái sử dụng vùng nhớ chứa object không được đánh dấu.
3. **Relocate/compact (nếu collector dùng):** di chuyển object còn sống để giảm phân mảnh và tạo vùng nhớ liên tục hơn; cập nhật các tham chiếu liên quan.

Đây là mô hình khái niệm. Một collector thực tế có thể chia thành nhiều pha, chạy song song hoặc đồng thời với application thread, dùng region, remembered set, barrier và cơ chế relocation riêng.

### 4.1. Mark-sweep

Mark-sweep đánh dấu object còn sống, sau đó quét và thu hồi vùng nhớ của object không còn sống. Cách này có thể để lại các khoảng trống rời rạc (fragmentation), khiến một allocation lớn khó tìm được vùng liên tục phù hợp dù tổng dung lượng trống vẫn còn.

### 4.2. Copying hoặc evacuation

Một số collector sao chép/di chuyển object còn sống từ vùng nguồn sang vùng đích, rồi tái sử dụng toàn bộ vùng nguồn. Cách này có thể giảm phân mảnh và phù hợp với vùng trẻ nơi tỷ lệ object chết thường cao. Chi phí phụ thuộc lượng object còn sống cần di chuyển.

### 4.3. Mark-compact

Mark-compact đánh dấu object sống, sau đó dồn chúng lại để tạo vùng trống lớn hơn. Việc di chuyển và cập nhật tham chiếu có chi phí; collector cần phối hợp với thread ứng dụng để đảm bảo tham chiếu vẫn đúng.

### 4.4. Concurrent và parallel collection

- **Parallel GC work:** nhiều GC worker chạy song song để hoàn thành một pha GC nhanh hơn. Một số pha có thể dừng application thread.
- **Concurrent GC work:** một số công việc GC chạy đồng thời với application thread, giúp giảm thời gian dừng nhưng cần thêm cơ chế phối hợp và có thể tiêu thụ CPU khi ứng dụng vẫn đang chạy.

Concurrent không có nghĩa là không có pause. Các collector vẫn có thể cần các pha stop-the-world ngắn để thiết lập hoặc hoàn tất trạng thái nhất quán. Mục tiêu và trade-off khác nhau giữa collector.

## 5. Generational GC và giả thuyết object chết sớm

Nhiều workload tạo ra rất nhiều object ngắn hạn. **Generational hypothesis** cho rằng object mới thường có xác suất chết sớm cao hơn object đã tồn tại qua nhiều chu kỳ thu gom.

Các collector generational tận dụng đặc điểm này bằng cách ưu tiên thu gom vùng chứa object mới. Mô hình truyền thống mô tả:

- **Young generation:** vùng dành cho object mới, thường có Eden và Survivor spaces trong các collector generational truyền thống.
- **Old generation:** nơi giữ object sống lâu hơn sau khi vượt qua một số chu kỳ hoặc điều kiện promotion.

Nếu object không còn reachable khi vùng trẻ được thu gom, vùng nhớ của nó có thể được tái sử dụng nhanh mà không cần giữ object qua các chu kỳ sau. Object còn sống có thể được giữ lại hoặc promotion tùy collector và heuristic.

Không phải mọi collector đều có cùng sơ đồ Young/Old. G1 quản lý heap bằng regions và có các collection set; ZGC và Shenandoah có cách tổ chức khác, trong đó chế độ generational còn phụ thuộc phiên bản JDK. Hãy đọc log và metric theo collector thực tế.

### 5.1. Allocation rate và live set

Hai đại lượng không nên bị nhầm lẫn:

- **Allocation rate:** lượng bộ nhớ object được cấp phát trong một đơn vị thời gian, ví dụ MiB/s.
- **Live set:** lượng bộ nhớ của các object còn reachable tại thời điểm quan sát, thường được ước lượng rõ hơn sau một chu kỳ thu gom thích hợp.

Allocation rate cao có thể đi cùng live set ổn định nếu object chết nhanh và GC thu hồi hiệu quả. Live set tăng qua nhiều chu kỳ tải tương đương gợi ý dữ liệu được giữ lâu hơn, cache/queue tăng hoặc có retained object cần điều tra.

### 5.2. Promotion không tự động là memory leak

Object sống lâu và được promotion có thể hoàn toàn hợp lệ: cấu hình, cache có giới hạn, session còn hoạt động hoặc dữ liệu dùng chung. Promotion tăng chỉ là tín hiệu để tìm hiểu workload và thời gian sống object. Cần kết hợp heap histogram, retained size và đường tham chiếu để kết luận có leak hay không.

## 6. GC roots, object retention và memory leak

GC không thu gom object chỉ vì ứng dụng không còn muốn dùng nó. Nếu object vẫn reachable, GC phải xem nó là live. Một số nguồn retention phổ biến:

- Static map/list giữ entry không xóa.
- Cache không có capacity hoặc expiry phù hợp.
- Queue tăng liên tục vì producer nhanh hơn consumer.
- Listener/callback đăng ký nhưng không unsubscribe.
- `ThreadLocal` giữ context trong worker thread lâu dài.
- Future, task registry hoặc completion handler giữ kết quả quá lâu.
- Classloader của plugin vẫn bị thread, static field hoặc context classloader tham chiếu.

Khi heap tăng, cần tìm root path giữ object sống thay vì chỉ tăng heap size hoặc ép GC chạy. Heap dump và dominator tree giúp tìm object giữ nhiều bộ nhớ; path to GC roots giúp xác định ai đang giữ tham chiếu.

### 6.1. Ví dụ retention qua static map

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

final class RequestRegistry {
    private static final Map<String, RequestContext> ACTIVE =
        new ConcurrentHashMap<>();

    static void start(String requestId, RequestContext context) {
        ACTIVE.put(requestId, context);
    }

    static void finish(String requestId) {
        ACTIVE.remove(requestId);
    }
}
```

Nếu `finish()` không được gọi ở mọi đường kết thúc, map giữ `RequestContext` và toàn bộ object graph mà nó tham chiếu. GC không thể thu hồi các object này vì static map vẫn là đường đi từ root.

Một cách sửa là đặt thao tác remove trong lifecycle `finally`, hoặc dùng registry có timeout/eviction nếu trạng thái nghiệp vụ cần được giữ qua thời gian. Việc xóa phải phù hợp với semantics request; không xóa quá sớm khi tác vụ bất đồng bộ vẫn còn sử dụng context.

### 6.2. Vòng đời classloader

Class và static field thuộc classloader. Khi ứng dụng/plugin cần unload, classloader phải trở nên unreachable và không còn các thread, listener, static registry hoặc context classloader giữ nó. GC có thể thu hồi class metadata liên quan khi điều kiện unload phù hợp, nhưng việc gọi `System.gc()` không đảm bảo classloader sẽ unload ngay.

## 7. GC không phải cơ chế đóng tài nguyên ngoài heap

Một object Java có thể đại diện cho tài nguyên bên ngoài heap:

| Wrapper/object | Tài nguyên liên quan | Việc ứng dụng cần làm |
|---|---|---|
| `FileInputStream` | File descriptor | Gọi `close()` khi đọc xong |
| `Socket` | Socket và trạng thái TCP | Đóng socket hoặc trả handle theo hợp đồng pool |
| JDBC `Connection` | Connection handle/connection pool | Gọi `close()` để trả về pool hoặc đóng theo driver |
| `DirectByteBuffer` | Vùng nhớ direct ngoài heap | Giới hạn và quản lý theo API/runtime; không dựa vào thời điểm GC |
| JNI wrapper | Native allocation/handle | Gọi hàm release tương ứng qua `close()` hoặc scope quản lý |

GC thu hồi object wrapper khi không còn reachable theo semantics tương ứng, nhưng thời điểm đó không phải deadline giải phóng file descriptor, socket, connection hoặc native allocation. Dùng `AutoCloseable` và `try-with-resources` cho tài nguyên có API đóng; với tài nguyên dùng chung, phân biệt rõ owner và borrower.

`System.gc()` chỉ là yêu cầu/gợi ý cho JVM xem xét thực hiện GC; JVM có thể bỏ qua hoặc trì hoãn. Gọi nó không đảm bảo tài nguyên bên ngoài được đóng và có thể gây pause hoặc tiêu tốn CPU không cần thiết. Finalization cũng không phải cơ chế cleanup xác định; với code mới, dùng cleanup tường minh và chỉ xem Cleaner là fallback phù hợp.

## 8. Khi nào GC chạy?

GC có thể được kích hoạt bởi nhiều điều kiện, chẳng hạn:

- Vùng cấp phát không còn đủ chỗ cho allocation mới.
- Heap occupancy vượt ngưỡng hoặc heuristic của collector.
- Collector cần hoàn thành chu kỳ concurrent trước khi vùng nhớ cạn.
- Runtime nhận yêu cầu GC từ API hoặc công cụ, nếu cấu hình cho phép xử lý yêu cầu đó.
- Một số điều kiện nội bộ khác phụ thuộc collector và phiên bản JVM.

Không có quy tắc đơn giản rằng “mỗi lần một object trở thành unreachable thì GC chạy”. GC gom nhiều object trong một chu kỳ để giảm chi phí tổng thể. Thời điểm và tần suất phụ thuộc allocation rate, live set, heap size, collector, CPU, memory pressure và mục tiêu pause/throughput.

### 8.1. Thu hồi heap không đồng nghĩa trả bộ nhớ ngay cho hệ điều hành

Khi GC thu hồi object, vùng heap đó trước hết trở thành dung lượng JVM có thể tái sử dụng cho allocation tiếp theo. JVM có thể tiếp tục giữ heap đã commit để tránh phải xin lại bộ nhớ ở lần cấp phát sau. Một số collector và phiên bản JVM có thể uncommit hoặc trả bớt vùng nhớ trong những điều kiện nhất định, nhưng thời điểm và mức độ phụ thuộc implementation, collector, heap policy và tải.

Vì vậy, heap used giảm sau GC không đảm bảo RSS hoặc container working set giảm cùng tỷ lệ. Khi đánh giá memory footprint, theo dõi đồng thời heap used/committed/max và RSS/container memory. Mục tiêu của GC trước hết là duy trì khả năng cấp phát và thu hồi object trong heap; việc trả memory về hệ điều hành là hành vi riêng của JVM/collector.

### 8.2. Allocation failure và OutOfMemoryError

Nếu JVM không thể cấp phát object dù đã thực hiện các bước thu gom phù hợp, ứng dụng có thể nhận `OutOfMemoryError: Java heap space`. Một số tình huống khác có thể gây OOME, ví dụ không đủ native memory cho thread hoặc direct buffer, hoặc code tạo quá nhiều object/array.

OOME không đồng nghĩa mọi trường hợp đều do leak. Nguyên nhân có thể là heap budget quá nhỏ, concurrency/payload vượt giả định, cache không giới hạn, queue backlog, object retention hoặc allocation burst. Cần xem loại OOME, GC logs, heap dump và container memory.

### 8.3. GC overhead và hiệu năng

Khi GC dành tỷ lệ thời gian lớn để thu gom nhưng thu hồi được ít dung lượng, ứng dụng có thể chậm mạnh. HotSpot có thể phát sinh `GC overhead limit exceeded` trong một số điều kiện. Đây là một tín hiệu về áp lực heap, không phải chẩn đoán root cause duy nhất.

Nếu GC liên tục chạy nhưng live set gần bằng heap capacity, có thể heap không đủ cho workload hoặc có retained memory. Nếu allocation rate cao nhưng live set thấp, có thể cần xem allocation churn và cost của collector trước khi quyết định tăng heap hoặc thay đổi code.

## 9. Các collector phổ biến và trade-off

Không có collector tốt nhất cho mọi workload. Lựa chọn phụ thuộc mục tiêu latency, throughput, heap size, CPU budget, phiên bản JDK và khả năng vận hành.

| Collector | Đặc điểm khái quát | Khi cân nhắc |
|---|---|---|
| Serial GC | GC đơn luồng, đơn giản, có các pha dừng ứng dụng | Ứng dụng nhỏ, heap nhỏ hoặc môi trường ít CPU |
| Parallel GC | Tối ưu throughput bằng nhiều GC worker; có pause stop-the-world | Batch hoặc workload ưu tiên tổng thông lượng |
| G1 GC | Region-based, cân bằng throughput và mục tiêu pause; mặc định trên nhiều cấu hình HotSpot server hiện đại | Workload server đa dạng, heap vừa đến lớn |
| ZGC | Collector độ trễ thấp, thực hiện nhiều công việc đồng thời; có thể hỗ trợ heap lớn | Ứng dụng nhạy với pause và có ngân sách CPU phù hợp |
| Shenandoah | Thu gom và di chuyển object đồng thời ở nhiều pha để hướng tới pause ngắn | Workload nhạy latency trên JVM hỗ trợ |

Tên, tính năng generational, trạng thái production support và cờ cấu hình phụ thuộc phiên bản JDK/vendor. Trước khi chọn, kiểm tra tài liệu đúng phiên bản và benchmark bằng workload thực tế. Collector có pause ngắn hơn có thể tiêu thụ thêm CPU hoặc có trade-off throughput; pause mục tiêu không phải cam kết rằng mọi pause đều thấp hơn một ngưỡng tuyệt đối.

### 9.1. Stop-the-world và pause time

Stop-the-world (STW) là khoảng thời gian application thread bị tạm dừng để JVM thực hiện một pha cần trạng thái nhất quán. GC pause có thể ảnh hưởng latency của request, nhất là p99 khi pause trùng với thời gian xử lý.

Concurrent collector giảm một phần công việc phải thực hiện trong STW bằng cách chạy đồng thời với application thread. Tuy nhiên, concurrent work dùng CPU và có thể cạnh tranh với ứng dụng. Nếu CPU quota chặt, GC concurrent có thể kéo dài hoặc làm giảm throughput ứng dụng.

### 9.2. Đọc pause cùng throughput và CPU

Không chỉ tối ưu pause time. Hãy quan sát:

- Tổng thời gian GC và số chu kỳ.
- Pause distribution và p95/p99 của request.
- Throughput hoàn tất và CPU usage.
- Allocation rate, live set và heap occupancy.
- Concurrent GC duration và CPU cạnh tranh.
- Sự kiện promotion, evacuation failure hoặc allocation stall tùy collector.

Một cấu hình giảm pause nhưng làm CPU tăng mạnh có thể không phù hợp với container có quota nhỏ. Một cấu hình throughput cao nhưng pause dài có thể không đạt SLO latency. Cần đánh giá theo mục tiêu dịch vụ.

## 10. Heap budget trong JVM và container

GC hoạt động trên heap Java, nhưng memory limit của container áp dụng cho tổng bộ nhớ tiến trình/container theo cách môi trường triển khai đo lường. Không thể đặt `-Xmx` bằng toàn bộ memory limit rồi giả định JVM không vượt giới hạn.

Tổng bộ nhớ tiến trình có thể gồm:

- Java heap: object và array được cấp phát trên heap.
- Metaspace: metadata của class và classloader.
- Code cache: mã máy do JIT biên dịch.
- Thread stack: stack của platform thread và một số cấu trúc liên quan.
- Direct buffer và native allocation.
- JNI/native library memory, memory mapping và vùng nhớ của runtime.
- Các phần overhead khác của JVM và hệ điều hành.

### 10.1. Phân biệt heap used, committed và max

- **Heap used:** dung lượng heap đang được sử dụng tại thời điểm đo.
- **Heap committed:** dung lượng heap JVM đã commit để có thể dùng, có thể lớn hơn used.
- **Heap max:** giới hạn heap tối đa mà JVM được phép sử dụng theo cấu hình/ergonomics.

Committed không đồng nghĩa toàn bộ vùng đó luôn resident trong RAM theo cùng cách ở mọi hệ điều hành. RSS/working set và container memory metric phản ánh góc nhìn tiến trình/container; cần đọc cùng heap metrics để hiểu tổng thể.

### 10.2. Lập ngân sách theo thành phần

Một mô hình ngân sách đơn giản:

\[
M_{container} \geq M_{heap} + M_{metaspace} + M_{code} + M_{stacks} + M_{direct/native} + M_{overhead} + M_{headroom}
\]

Các thành phần biến động theo ứng dụng và JVM. Headroom cần dành cho burst, thread tăng, JIT, GC, native allocation và sai số đo. Không dùng công thức này như một tỷ lệ cố định cho mọi hệ thống; hãy đo từng thành phần và kiểm chứng ở tải mục tiêu.

### 10.3. Ví dụ ngân sách

Giả sử một container có memory limit 2 GiB. Một ngân sách sơ bộ có thể là:

| Thành phần | Ngân sách giả định |
|---|---:|
| Java heap max | 1.100 MiB |
| Metaspace và class metadata | 160 MiB |
| Code cache | 80 MiB |
| Thread stacks | 180 MiB |
| Direct/native allocation | 180 MiB |
| JVM/OS overhead và mapping | 100 MiB |
| Headroom cho burst và biến động | 248 MiB |
| **Tổng** | **2.048 MiB** |

Đây chỉ là ví dụ để minh họa cách phân chia. Giá trị thực tế phải dựa trên đo đạc, số thread, thư viện native, tải và memory limit. `-Xmx1100m` không bảo đảm tiến trình chỉ dùng 1.100 MiB; phần ngoài heap vẫn cần được tính.

## 11. Theo dõi GC và heap trong vận hành

Một dashboard hữu ích nên kết hợp heap, GC, CPU, latency và container memory:

| Nhóm | Metric | Câu hỏi chẩn đoán |
|---|---|---|
| Heap | Used, committed, max, occupancy | Heap đang tiến gần giới hạn hay live set tăng? |
| Allocation | Bytes allocated/sec, allocation by class/site | Object nào tạo áp lực cấp phát? |
| GC | Count, duration, pause, cause, reclaimed bytes | GC chạy thường xuyên hay thu hồi ít? |
| Live set | Heap sau GC hoặc estimate theo collector | Mức nền có tăng qua các chu kỳ tải tương đương? |
| CPU | Process/container CPU, throttling | GC và ứng dụng có tranh chấp CPU không? |
| Latency | p50/p95/p99, timeout, error | Pause hoặc allocation stall có ảnh hưởng request? |
| Container | RSS/working set, memory limit, OOM event | Tổng bộ nhớ có vượt headroom dù heap còn trống? |
| Native memory | Direct buffer, NMT, thread count, library metrics | Áp lực nằm ngoài heap ở đâu? |

### 11.1. GC logs

Trên các HotSpot JDK hiện đại, unified logging có thể bật GC log bằng cấu hình như:

```text
-Xlog:gc*,safepoint:file=gc.log:time,uptime,level,tags
```

Định dạng và chi tiết event thay đổi theo phiên bản. GC log giúp xác định loại collection, nguyên nhân kích hoạt, thời gian pause, occupancy và một số thông tin về vùng nhớ. Không nên chỉ nhìn số lần GC; cần xem dung lượng thu hồi và xu hướng sau collection.

### 11.2. JFR và heap analysis

Java Flight Recorder có thể thu thập event về allocation, GC, thread, CPU và một số hoạt động runtime với overhead thường phù hợp cho chẩn đoán khi cấu hình đúng. Heap histogram cho biết số lượng và shallow size theo class. Heap dump cùng dominator tree/path to GC roots giúp tìm object giữ bộ nhớ.

Heap dump có thể lớn và chứa dữ liệu nhạy cảm; cần quy trình thu thập, lưu trữ và truy cập phù hợp. Trong production, có thể bắt đầu bằng metric/JFR/histogram rồi mới quyết định có cần heap dump hay không.

### 11.3. Không dùng một chỉ số để kết luận

Ví dụ, heap used cao không nhất thiết có nghĩa leak: JVM có thể giữ committed heap để tái sử dụng. GC count cao không nhất thiết là lỗi nếu pause thấp và throughput ổn định. CPU thấp không chứng minh GC khỏe nếu ứng dụng đang bị block ở I/O. Hãy ghép xu hướng và phạm vi đo trước khi kết luận.

## 12. Ví dụ điều tra: heap gần đầy nhưng GC thu hồi rất ít

Một API bắt đầu timeout sau nhiều giờ chạy. Dashboard cho thấy heap used tăng dần, GC chạy dày hơn nhưng sau mỗi chu kỳ heap vẫn gần mức cũ. Throughput giảm và p99 latency tăng.

Quy trình điều tra:

1. So sánh tải, concurrency và payload trong các khoảng thời gian tương đương.
2. Đọc GC logs để xác định collector, loại collection, pause và lượng bộ nhớ thu hồi.
3. So sánh live-set estimate sau collection qua nhiều chu kỳ.
4. Dùng JFR hoặc heap histogram tìm class có số lượng/size tăng nhanh.
5. Nếu cần, thu heap dump và dùng dominator tree/path to GC roots để tìm owner giữ object.
6. Kiểm tra cache, static map, queue, session, listener, `ThreadLocal` và callback.
7. Sửa vòng đời hoặc giới hạn cấu trúc giữ dữ liệu; chạy lại workload tương đương để xác nhận live set ổn định.

Nếu live set cao nhưng hợp lệ và tăng theo concurrency, có thể cần điều chỉnh heap budget hoặc giới hạn concurrency. Nếu live set tăng do entry không còn cần thiết, tăng `-Xmx` chỉ trì hoãn lần cạn heap tiếp theo. Cần phân biệt hai tình huống bằng reference analysis.

## 13. Quy trình chọn và điều chỉnh GC

1. **Định nghĩa mục tiêu:** throughput, p99 latency, thời gian pause, memory footprint hay cold-start.
2. **Lập baseline:** ghi JDK, collector, JVM flags, heap max, container memory/CPU limit và workload.
3. **Đo trạng thái hiện tại:** heap occupancy, allocation rate, live set, GC duration, CPU và latency.
4. **Xác định bottleneck:** phân biệt allocation churn, retained memory, heap thiếu, CPU throttling hoặc native memory pressure.
5. **Thay đổi từng yếu tố:** chỉ đổi collector, heap size hoặc một nhóm tham số liên quan trong mỗi thử nghiệm.
6. **Chạy workload đại diện:** bao gồm warm-up, steady-state, burst và giai đoạn tải giảm.
7. **So sánh nhiều lần:** dùng cùng môi trường, cùng dữ liệu và cùng cách đo.
8. **Kiểm tra headroom:** bảo đảm heap và native memory không đẩy container tới OOM.
9. **Triển khai có quan sát:** theo dõi GC, latency, CPU, RSS và lỗi sau thay đổi.

Không sao chép nguyên một bộ JVM flags từ hệ thống khác mà không hiểu mục tiêu và phiên bản. Nhiều flag là implementation-specific và có thể thay đổi semantics qua các bản JDK. Bắt đầu từ ergonomics mặc định của JVM, đo rồi mới điều chỉnh có chủ đích.

## 14. Những hiểu lầm thường gặp

- **Object không còn được dùng sẽ được GC ngay:** GC không chạy theo từng object và không có deadline thu hồi.
- **Object tham chiếu vòng không thể được thu gom:** tracing GC có thể thu gom chu trình không còn đường đi từ root.
- **Heap used cao luôn là leak:** có thể là live set hợp lệ, cache đã warm-up hoặc heap đang giữ vùng đã commit để tái sử dụng.
- **Allocation rate cao luôn là leak:** object ngắn hạn có thể được thu gom nhanh và live set vẫn ổn định.
- **Gọi `System.gc()` giải phóng chắc chắn:** đây không phải lệnh bảo đảm và có thể làm hệ thống chậm.
- **GC đóng file/socket/connection:** GC quản lý object trên heap; tài nguyên ngoài heap cần cleanup tường minh.
- **Concurrent GC không có pause:** concurrent collector vẫn có thể có STW phase.
- **Collector pause thấp luôn tốt hơn:** cần cân bằng pause, throughput, CPU và memory overhead.
- **`-Xmx` là giới hạn memory của container:** tiến trình còn metaspace, stack, code cache, direct và native memory.
- **SoftReference là cache tự quản lý:** không có capacity/TTL và eviction ổn định theo yêu cầu nghiệp vụ.

## 15. Nguyên tắc áp dụng

- GC xác định object sống dựa trên reachability từ GC roots, không dựa trên ý định nghiệp vụ.
- Object không còn đường strong reference từ root có thể trở thành eligible for collection; thời điểm thu hồi phụ thuộc collector và áp lực runtime.
- Chu trình object không có đường đi từ root vẫn có thể được thu gom.
- Phân biệt allocation rate, live set và heap occupancy để tách allocation churn khỏi retained memory.
- Dùng cache/queue/session có giới hạn và kết thúc tham chiếu theo lifecycle.
- Chọn collector theo SLO latency, throughput, CPU budget, heap size và phiên bản JDK.
- Theo dõi GC cùng heap, CPU, latency, RSS và native memory.
- Lập heap budget trong tổng memory budget container; giữ headroom cho native và biến động tải.
- Đóng file, socket, connection và native resource bằng API cleanup tường minh.
- Dùng GC logs, JFR, histogram và heap dump theo mục tiêu điều tra; không kết luận từ một metric đơn lẻ.

Garbage collector giúp JVM thu hồi bộ nhớ của object không còn reachable và tái sử dụng heap cho các lần cấp phát tiếp theo. Khi hiểu GC roots, reachability, collector trade-off và ngân sách bộ nhớ, người vận hành có thể phân biệt object tạm với dữ liệu được giữ lâu, chẩn đoán heap pressure và cấu hình ứng dụng phù hợp với giới hạn JVM/container.
