# Đọc dominator tree, GC roots và chuỗi giữ tham chiếu

Khi heap của ứng dụng Java tăng dần, heap dump giúp trả lời câu hỏi quan trọng: **object nào đang giữ bộ nhớ và vì sao GC chưa thể thu hồi chúng?** Histogram cho biết class nào có nhiều instance hoặc chiếm nhiều shallow size; dominator tree cho biết object nào giữ một vùng object graph lớn; đường dẫn tới GC roots giải thích chuỗi tham chiếu khiến object vẫn reachable.

Ba góc nhìn này bổ sung cho nhau. Một class có nhiều instance chưa chắc là nguyên nhân gốc; object có shallow size nhỏ vẫn có thể giữ hàng trăm MiB dữ liệu; một đường tham chiếu tới GC root cho biết object còn sống nhưng chưa chứng minh đó là retention ngoài ý muốn. Cần kết hợp dominator, retained size, root path, vòng đời nghiệp vụ và so sánh heap dump theo thời gian để xác định leak.

## 1. Bắt đầu từ object graph và GC roots

GC không hiểu object nào “còn cần” theo nghiệp vụ. Nó xác định object nào còn reachable từ các điểm bắt đầu được gọi là *GC roots*. Nếu còn đường tham chiếu hợp lệ từ một GC root tới object, collector phải xem object đó là sống theo quy tắc reachability tương ứng.

Các nhóm GC roots thường gặp trong heap dump:

- **Java thread:** tham chiếu từ stack frame, biến cục bộ hoặc trạng thái thread đang hoạt động.
- **Static field:** object được giữ bởi class đã được nạp và các cấu trúc static liên quan.
- **JNI global reference:** tham chiếu mạnh do mã native đăng ký và giữ lại.
- **System/JVM roots:** một số object được JVM hoặc runtime giữ để vận hành.
- **Thread và class loader liên quan:** thread đang sống, context class loader hoặc class metadata có thể kéo dài vòng đời của object và class loader.

Các công cụ phân tích có thể hiển thị thêm loại root hoặc tên nội bộ theo JVM. Cần đọc loại root cụ thể thay vì suy luận chỉ từ tên class.

```mermaid
flowchart TD
    A[GC root: static field] --> B[CacheManager]
    B --> C[Map]
    C --> D[CacheEntry]
    D --> E[Payload byte array]
    F[GC root: worker thread] --> G[Runnable]
    G --> H[Batch]
    H --> I[List of records]
    I --> J[Record objects]
```

Trong sơ đồ, payload và record còn reachable vì có đường tham chiếu từ root. Nếu cache entry đã hết hạn nhưng map vẫn giữ nó, GC không thể tự xóa entry. Nếu worker đã hoàn tất nhưng queue hoặc thread-local vẫn giữ batch, object graph cũng có thể tồn tại lâu hơn dự kiến.

### 1.1. Reachable không đồng nghĩa còn cần thiết

Object có thể còn reachable vì:

- Cache không có eviction hoặc không xóa entry hết hạn.
- Queue giữ task/message chờ xử lý quá lâu.
- Listener/callback chưa được unregister.
- ThreadLocal giữ giá trị sau khi worker xử lý request.
- Static collection giữ object của request đã kết thúc.
- JNI global reference hoặc native callback giữ object Java.
- Một class loader cũ vẫn được thread hoặc object khác tham chiếu.

GC làm đúng nhiệm vụ nếu object còn reachable. Việc object đáng lẽ phải được giải phóng là vấn đề ownership và vòng đời trong ứng dụng.

## 2. Shallow size và retained size

Hai con số thường xuất hiện trong heap analyzer là *shallow size* và *retained size*.

| Khái niệm | Ý nghĩa | Dùng để trả lời |
|---|---|---|
| Shallow size | Kích thước bản thân object, không tính object mà nó tham chiếu | Object này trực tiếp chiếm bao nhiêu heap? |
| Retained size | Tổng shallow size của object và các object chỉ còn reachable thông qua object đó theo dominator relation | Nếu object này được loại khỏi graph, có thể giải phóng bao nhiêu heap? |

Ví dụ, một `HashMap` có shallow size chỉ vài chục byte hoặc vài KiB, nhưng giữ hàng nghìn entry; mỗi entry trỏ tới một DTO và payload byte array. Shallow size nhỏ không phản ánh lượng heap map đang giữ. Retained size có thể lớn hơn rất nhiều.

Retained size là phép đo trên object graph trong heap dump. Nó không phải tổng bộ nhớ native, direct buffer, thread stack hoặc RSS của process. Khi điều tra container memory, phải kết hợp heap retained size với metric off-heap và RSS.

### 2.1. Ví dụ minh họa

Giả sử heap dump có cấu trúc:

```text
CacheManager
  └── entries: HashMap
        ├── Entry A
        │     └── Report
        │           └── rows: Object[...]
        └── Entry B
              └── Report
                    └── content: byte[...]
```

`CacheManager` có thể có shallow size nhỏ. Nhưng nếu nó là đường duy nhất giữ map, các entry và payload, retained size của nó có thể chiếm phần lớn heap. Nếu xóa `CacheManager` khỏi graph, toàn bộ object mà nó dominator giữ có thể trở thành unreachable, trừ khi còn một đường tham chiếu khác từ root.

### 2.2. Không cộng retained size tùy ý

Retained size của node cha thường đã bao gồm các object trong retained set của node con. Vì vậy, không cộng retained size của `CacheManager` với retained size của `HashMap` và `Report` như thể chúng là ba vùng bộ nhớ độc lập; cách cộng đó sẽ đếm trùng.

Khi xếp hạng ứng viên leak, dùng retained size của từng node để tìm vùng giữ lớn, rồi lần theo dominator tree tới node có ownership hợp lý. Hãy tránh cộng các node lồng nhau.

## 3. Dominator và dominator tree

### 3.1. Một object dominator object khác khi nào?

Trong đồ thị tham chiếu từ GC roots, object A *dominates* object B nếu mọi đường đi từ bất kỳ GC root nào tới B đều phải đi qua A.

Nói cách khác, nếu bỏ A khỏi object graph thì B không còn đường nào từ GC root để reachable. A có thể là object giữ trực tiếp B hoặc giữ gián tiếp qua nhiều tầng collection/object khác.

Ví dụ:

```mermaid
flowchart TD
    R[GC root] --> A[CacheManager]
    A --> B[Map]
    B --> C[Entry]
    C --> D[Payload]
    X[Other root] --> D
```

Trong sơ đồ này, `CacheManager` không dominate `Payload` vì vẫn còn đường từ `Other root` tới `Payload`. Nếu bỏ đường `Other root`, `CacheManager` có thể dominate các node bên dưới nếu mọi đường từ root tới chúng đều đi qua nó.

Điểm này giải thích vì sao retained size không đơn giản là cộng toàn bộ object mà một node tham chiếu trực tiếp. Phải xét tất cả đường đi từ root.

### 3.2. Immediate dominator

Một node có thể bị dominate bởi nhiều ancestor. *Immediate dominator* (idom) là dominator gần nhất của node đó trên đường từ root. Dominator tree biểu diễn mỗi object/node dưới immediate dominator của nó.

Trong dominator tree:

- Root của cây đại diện cho các GC roots hoặc super-root tổng hợp do công cụ tạo.
- Mỗi node (trừ root) có một immediate dominator.
- Các descendant trong cây là object bị node đó dominate.
- Retained set của node được biểu diễn bởi node đó cùng các descendant trong dominator tree.

Dominator tree không phải bản sao nguyên trạng của object graph. Object graph có thể có nhiều incoming references và nhiều đường tham chiếu; dominator tree rút gọn quan hệ thống trị để phân tích retained size.

### 3.3. Đọc một node trong dominator tree

Khi mở dominator tree trong công cụ như Eclipse Memory Analyzer (MAT), thường có thể xem:

- Class hoặc tên object.
- Shallow heap.
- Retained heap.
- Số lượng object/instance liên quan.
- Parent hoặc immediate dominator.
- Các child/descendant đang được node giữ.

Hãy sắp xếp theo retained heap giảm dần để tìm những node giữ nhiều bộ nhớ. Sau đó mở node theo từng tầng để tìm object có vai trò nghiệp vụ rõ ràng: cache, map, queue, session registry, listener, thread-local hoặc class loader.

Một node giữ retained heap lớn không tự động là leak. Nó có thể là cache được thiết kế để giữ dữ liệu dùng chung. Câu hỏi cần trả lời là dung lượng đó có phù hợp với giới hạn và vòng đời nghiệp vụ hay không.

## 4. Đọc đường dẫn tới GC roots

### 4.1. Path to GC Roots là gì?

Khi chọn một object nghi vấn và yêu cầu *Path to GC Roots*, heap analyzer lần ngược các tham chiếu từ object đó về một hoặc nhiều root. Đường dẫn cho biết object đang được giữ thông qua những object nào.

Ví dụ:

```text
GC Root: Java Local
  -> Thread "http-worker-7"
    -> ThreadLocalMap
      -> Entry.value
        -> RequestContext
          -> ParsedDocument
            -> byte[] content
```

Đường này gợi ý `byte[] content` còn sống vì một `RequestContext` được giữ trong `ThreadLocalMap` của worker. Nếu request đã hoàn tất nhưng thread pool tái sử dụng worker, cần kiểm tra code có gọi `ThreadLocal.remove()` trong `finally` hay không.

### 4.2. Một object có thể có nhiều đường tới root

Object có thể được giữ bởi nhiều root hoặc nhiều nhánh khác nhau. Xem một đường ngắn nhất không đủ để kết luận rằng xóa một field sẽ giải phóng object. Nếu còn đường khác, object vẫn reachable.

Khi công cụ cung cấp lựa chọn, kiểm tra nhiều path hoặc dùng dominator tree để tìm node kiểm soát toàn bộ đường tham chiếu. Với leak do static cache, path thường đi qua static field; với leak do worker, path có thể đi qua thread/queue/ThreadLocal.

### 4.3. Strong, soft và weak reference trong path

Không phải mọi kiểu reference đều giữ object theo cùng cách:

- Strong reference giữ object reachable thông thường.
- Soft reference có thể giữ object softly reachable cho tới khi JVM clear theo chính sách bộ nhớ.
- Weak reference không giữ object sống khi không còn strong/soft path.
- Phantom reference dùng cho theo dõi sau khi object đã qua các trạng thái reachability trước đó.

Khi tìm nguyên nhân object vẫn sống lâu ngoài dự kiến, hãy xem các strong path trước. Nếu object chỉ còn soft reachable, kiểm tra việc dùng `SoftReference` trong cache và hành vi clear. Với weak reference, kiểm tra reference object/metadata còn nằm trong collection hay không, nhưng đừng nhầm reference object còn sống với referent còn sống.

Một số công cụ có tùy chọn bỏ qua weak/soft/phantom references khi truy vấn Path to GC Roots. Dùng tùy chọn phù hợp với câu hỏi đang điều tra và ghi lại lựa chọn đó, vì nó làm thay đổi các đường tham chiếu được hiển thị.

## 5. Quy trình phân tích bằng Eclipse MAT

Eclipse Memory Analyzer (MAT) là công cụ phổ biến để đọc heap dump HPROF. Tên menu hoặc cách hiển thị có thể thay đổi theo phiên bản, nhưng quy trình phân tích cơ bản như sau.

### Bước 1: Mở heap dump và xem Overview

Overview cung cấp kích thước dump, số object, số class và các báo cáo tổng quan. Xác nhận dump thuộc đúng process, đúng thời điểm và đúng workload cần phân tích.

### Bước 2: Xem Histogram

Histogram nhóm object theo class và hiển thị số instance cùng shallow heap. Dùng nó để nhận diện:

- Class có số lượng instance bất thường.
- Array hoặc collection chiếm nhiều shallow heap.
- Class mới tăng mạnh sau một lần deploy.
- Các lớp nghiệp vụ có số instance không tương xứng với request/session đang hoạt động.

Histogram là điểm bắt đầu để chọn class/object cần xem tiếp. Nó không cho biết object bị giữ bởi ai.

### Bước 3: Mở Dominator Tree

Sắp xếp theo retained heap giảm dần. Tìm các node lớn như `HashMap`, `ConcurrentHashMap`, queue, cache manager, session registry, thread hoặc class loader. Mở rộng node để lần tới object có ý nghĩa nghiệp vụ.

Đừng chỉ chọn node đầu tiên có retained heap lớn nhất. JVM có thể có các cấu trúc runtime lớn nhưng hợp lệ; hãy xem tên object, owner và thời gian sống dự kiến.

### Bước 4: Chọn object nghi vấn và xem Path to GC Roots

Từ node lớn hoặc instance bất thường, mở path tới GC roots. Đọc từ object đang chọn ngược về root để xác định chuỗi giữ tham chiếu. Kiểm tra các field quan trọng và loại reference trên từng cạnh.

Nếu có nhiều path, kiểm tra tất cả path phù hợp hoặc dùng dominator tree để xác định điểm kiểm soát. Chọn chế độ loại weak/soft references khi muốn tìm đường strong retention; xem riêng soft reference nếu nghi cache đang giữ object trong memory pressure.

### Bước 5: Dùng incoming/outgoing references

- **Incoming references:** object nào đang trỏ tới object được chọn?
- **Outgoing references:** object được chọn đang trỏ tới những object nào?

Incoming references giúp lần ngược owner; outgoing references giúp hiểu retained object graph và tìm field chứa payload lớn. Kết hợp hai hướng để tránh chỉ nhìn một nhánh.

### Bước 6: Xác minh bằng code và vòng đời

Sau khi thấy path, quay lại source code để trả lời:

- Ai tạo object hoặc đăng ký listener?
- Ai có trách nhiệm xóa entry hoặc unregister?
- Sự kiện nào kết thúc vòng đời?
- Cleanup có chạy khi exception, timeout hoặc cancellation không?
- Object có được giữ bởi thread pool, queue hoặc static field lâu hơn dự kiến không?

Heap dump chỉ cho biết trạng thái tại một thời điểm. Cần đối chiếu với code và sự kiện runtime để xác định nguyên nhân.

## 6. Thu thập heap dump có chủ đích

Trên HotSpot, có thể dùng `jcmd` để tạo heap dump:

```bash
jcmd <pid> GC.heap_dump /secure/path/application.hprof
```

Tên lệnh, tùy chọn và hành vi có thể khác theo JDK/vendor. Kiểm tra `jcmd <pid> help GC.heap_dump` trên runtime đang chạy trước khi sử dụng.

Lưu ý khi thu thập:

- Heap dump có thể rất lớn; cần đủ dung lượng đĩa và thời gian ghi.
- Yêu cầu dump có thể gây safepoint, pause hoặc tác động đáng kể tới ứng dụng; đo và chọn thời điểm phù hợp.
- Theo mặc định, một số chế độ dump tập trung vào object còn sống và có thể yêu cầu GC trước khi ghi; tùy chọn dump tất cả object có thể làm kết quả khác. Kiểm tra hành vi của phiên bản JVM.
- Heap dump có thể chứa dữ liệu nhạy cảm như token, thông tin cá nhân, request body hoặc credential. Lưu trữ và chia sẻ theo chính sách bảo vệ dữ liệu của hệ thống.
- Ghi nhận build, JDK, collector, heap size, thời điểm, throughput và tải tại lúc dump.

Không tạo heap dump liên tục trong production nếu chưa đánh giá ảnh hưởng. Thường nên thu thập một dump khi nghi ngờ và một dump tiếp theo sau một khoảng thời gian với workload tương đương để so sánh xu hướng.

## 7. Các mẫu reference chain thường gặp

### 7.1. Static Map giữ object không còn cần

Code:

```java
final class ReportRegistry {
    private static final Map<String, Report> REPORTS = new HashMap<>();

    static void register(String id, Report report) {
        REPORTS.put(id, report);
    }
}
```

Nếu không xóa report khi hết hạn, path có thể là:

```text
GC Root: System Class
  -> ReportRegistry.REPORTS
    -> HashMap table
      -> HashMap.Node.value
        -> Report
          -> rows / payload
```

Trong dominator tree, `REPORTS` hoặc map có thể có retained heap lớn. Cách xử lý là định nghĩa vòng đời report, xóa entry khi hoàn tất, đặt maximum size/TTL và có eviction phù hợp. Chỉ tăng heap sẽ trì hoãn thời điểm đầy bộ nhớ.

### 7.2. ThreadLocal giữ request context

Thread pool giữ worker thread sống lâu. Nếu request context được đặt vào ThreadLocal nhưng không được xóa, worker có thể giữ context sau khi request kết thúc.

```java
private static final ThreadLocal<RequestContext> CURRENT = new ThreadLocal<>();

void handle(Request request) {
    CURRENT.set(buildContext(request));
    try {
        process(request);
    } finally {
        CURRENT.remove();
    }
}
```

Đường giữ tham chiếu có thể là:

```text
GC Root: Java Thread
  -> ThreadLocalMap
    -> Entry.value
      -> RequestContext
        -> Request / ParsedBody / byte[]
```

Key của entry trong `ThreadLocalMap` được giữ bằng weak reference, nhưng value vẫn là tham chiếu mạnh. Khi key bị clear, value không nhất thiết được loại ngay; việc dọn stale entry phụ thuộc hoạt động tiếp theo của ThreadLocalMap. Gọi `remove()` trong `finally` sau khi xử lý là cách quản lý vòng đời rõ ràng.

### 7.3. Queue giữ task và payload

Queue giữ task đang chờ thực thi. Task có thể giữ request, batch hoặc payload lớn:

```text
GC Root: Worker/Executor
  -> WorkQueue
    -> Runnable / FutureTask
      -> BatchJob
        -> List<Record>
          -> byte[] payload
```

Nếu producer nhanh hơn consumer, queue depth tăng và retained heap tăng. Cần giới hạn queue, áp dụng backpressure, timeout hoặc reject policy rõ ràng. Với task bị hủy, phải loại task khỏi queue khi API hỗ trợ và giải phóng tham chiếu tới payload.

### 7.4. Listener hoặc callback chưa unregister

Một publisher sống lâu giữ listener; listener lại giữ service/request context:

```text
GC Root: Application Singleton
  -> EventPublisher
    -> listeners
      -> Listener
        -> RequestContext / ServiceGraph
```

Nếu component đã dừng nhưng listener chưa unregister, toàn bộ graph có thể còn sống. Dùng registration handle có `close()` hoặc unregister trong lifecycle shutdown. Weak listener chỉ phù hợp nếu việc listener biến mất tự nhiên là semantics được chấp nhận; nó không thay thế cleanup tường minh cho listener bắt buộc.

### 7.5. ClassLoader không được giải phóng

Trong ứng dụng plugin hoặc container web, class loader cũ có thể còn sống sau redeploy vì một thread, static field, ThreadLocal, JNI global reference hoặc callback giữ tham chiếu. Class và static data do class loader đó định nghĩa cũng có thể tiếp tục chiếm heap.

Path thường cần kiểm tra:

- Thread context class loader.
- Thread pool không dừng khi ứng dụng/plugin unload.
- Static registry trong thư viện dùng chung.
- ThreadLocal của worker dùng chung.
- Listener/callback đăng ký vào singleton sống lâu.
- JNI global reference chưa được release.

Trong MAT, xem dominator tree theo class loader và path to GC roots của class loader cũ. So sánh số lượng class loader sau nhiều lần redeploy để xác nhận có tích lũy hay không.

## 8. So sánh nhiều heap dump để xác nhận leak

Một heap dump đơn lẻ cho biết trạng thái tại một thời điểm, nhưng không đủ chứng minh object đang tăng theo thời gian. Leak thường được xác nhận bằng xu hướng dưới workload tương đương.

Quy trình so sánh:

1. Chạy workload đại diện và ghi baseline sau warm-up.
2. Thu heap dump A cùng throughput, concurrency và queue/cache metrics.
3. Tiếp tục chạy cùng loại workload trong một khoảng thời gian đủ dài.
4. Thu heap dump B với điều kiện gần tương đương.
5. So sánh instance count, shallow/retained heap theo class, dominator và root path.
6. Kiểm tra object nào tăng theo số request đã hoàn tất thay vì theo số request đang hoạt động.

Ví dụ bảng so sánh:

| Nhóm object | Dump A | Dump B | Diễn giải cần kiểm tra |
|---|---:|---:|---|
| Active request context | 120 | 130 | Có thể tương ứng concurrency hiện tại |
| Expired report | 2.000 | 18.000 | Có thể thiếu eviction/cleanup |
| Queue task | 500 | 8.000 | Có thể consumer chậm hoặc queue không giới hạn |
| Old class loader | 1 | 4 | Kiểm tra redeploy và thread/listener còn giữ |

Số liệu trên chỉ minh họa. Cần chuẩn hóa theo tải và xác nhận entry thật sự hết hạn. Nếu Dump B được thu khi throughput hoặc concurrency cao hơn nhiều, số object tăng có thể là tải hợp lệ.

### 8.1. Object count tăng có luôn là leak?

Không. Object count tăng có thể do:

- Throughput hoặc concurrency tăng.
- Cache được làm nóng và chưa đạt trạng thái ổn định.
- Dataset hoặc số tenant tăng hợp lệ.
- Queue đang xử lý backlog tạm thời.
- Heap dump được chụp ở giai đoạn khác nhau của chu kỳ GC.

Leak đáng nghi khi object thuộc vòng đời đã kết thúc vẫn tích lũy qua nhiều chu kỳ, retained heap tăng liên tục và root path dẫn về owner không dọn dữ liệu.

## 9. Từ reference chain tới nguyên nhân gốc

Khi đã tìm được đường giữ object, cần chuyển từ quan sát heap sang phân tích lifecycle:

### Bước 1: Xác định object lớn hoặc tăng bất thường

Dùng Histogram để tìm class count/bytes bất thường và Dominator Tree để tìm object giữ retained heap lớn. Ghi lại class, instance, shallow size, retained size và class loader.

### Bước 2: Chọn một instance đại diện

Chọn object có retained size lớn hoặc thuộc nhóm tăng mạnh. Tránh chỉ phân tích instance đặc biệt không đại diện. Xem outgoing references để hiểu payload và incoming references để tìm owner.

### Bước 3: Lần tới GC roots

Mở một hoặc nhiều path to GC roots. Xác định root type, các collection/container trung gian và field giữ object. Kiểm tra weak/soft edge riêng nếu liên quan.

### Bước 4: Tìm owner trong source code

Map với cache service; queue với producer/consumer; ThreadLocal với worker/request filter; listener với publisher/subscriber; class loader với lifecycle plugin/deployment. Xác định nơi đăng ký và nơi cần unregister/remove/clear.

### Bước 5: Đối chiếu với vòng đời nghiệp vụ

Hỏi object đáng lẽ kết thúc khi nào: request hoàn tất, session hết hạn, job kết thúc, listener đóng, plugin unload hay batch được xử lý xong? Xác định sự kiện cleanup có thực sự chạy trên mọi đường thành công/lỗi/cancel hay không.

### Bước 6: Sửa ownership hoặc giới hạn

Thêm cleanup tường minh, TTL/eviction, giới hạn queue, `ThreadLocal.remove()`, unregister listener hoặc dừng thread/executor. Tránh xóa tham chiếu ngẫu nhiên nếu object còn cần cho request đang chạy.

### Bước 7: Xác nhận sau sửa

Chạy lại workload tương đương, thu dump mới và so sánh retained heap, số object, root path, GC frequency, RSS và latency. Kết quả tốt là object thuộc vòng đời đã kết thúc không còn tích lũy và memory ổn định ở tải mục tiêu.

## 10. Các bẫy khi đọc dominator và root path

- **Chọn object có shallow size lớn nhất.** Object nhỏ có thể dominate một graph lớn hơn nhiều.
- **Coi retained size là memory của riêng object.** Retained size bao gồm object trong retained set.
- **Cộng retained size của ancestor và descendant.** Dễ đếm trùng cùng một vùng object graph.
- **Coi mọi object có retained heap lớn là leak.** Cache hoặc dataset có thể là working set hợp lệ.
- **Chỉ xem một path to GC roots.** Object có thể có nhiều đường giữ; xóa một đường chưa chắc giải phóng object.
- **Coi root path là nguyên nhân gốc.** Path cho biết tại sao object còn reachable; phải đối chiếu với lifecycle để xác định retention sai.
- **Bỏ qua weak/soft references.** Chúng có semantics riêng và có thể ảnh hưởng việc diễn giải cache hoặc metadata.
- **Nhầm weak key với value yếu trong WeakHashMap.** Key yếu nhưng value vẫn mạnh và có thể giữ ngược key.
- **Dựa vào một heap dump.** Cần so sánh nhiều thời điểm với workload tương đương để xác định xu hướng.
- **Chỉ nhìn heap mà bỏ qua native memory.** Heap dump không giải thích toàn bộ RSS/off-heap.
- **Bỏ qua chi phí và độ nhạy của heap dump.** Dump có thể gây pause và chứa dữ liệu nhạy cảm.

## 11. Checklist đọc dominator tree và GC roots

- [ ] Heap dump thuộc đúng process, build, JDK và thời điểm cần điều tra.
- [ ] Đã ghi throughput, concurrency, queue/cache size và tải khi chụp dump.
- [ ] Đã xem Histogram để tìm class/count bất thường.
- [ ] Đã sắp xếp Dominator Tree theo retained heap.
- [ ] Đã phân biệt shallow size với retained size.
- [ ] Đã tránh cộng retained size của node cha và node con.
- [ ] Đã chọn instance đại diện và xem incoming/outgoing references.
- [ ] Đã lần một hoặc nhiều path to GC roots và ghi nhận loại root.
- [ ] Đã phân biệt strong, soft và weak reference edges.
- [ ] Đã xác định owner trong code và sự kiện kết thúc vòng đời.
- [ ] Đã kiểm tra cache, queue, ThreadLocal, listener, static field và class loader.
- [ ] Đã so sánh heap dump theo thời gian dưới workload tương đương.
- [ ] Đã xác nhận sau sửa bằng retained heap, object count, GC, RSS và latency.

Dominator tree cho biết object nào kiểm soát một vùng lớn của object graph; retained size ước lượng lượng heap gắn với vùng đó. GC roots và path to GC roots giải thích vì sao object còn reachable. Hãy dùng Histogram để định hướng, Dominator Tree để tìm vùng giữ lớn, rồi lần reference chain về owner và kiểm tra vòng đời trong source code. Chỉ kết luận leak khi xu hướng qua nhiều dump và workload tương đương cho thấy object đã hết vòng đời vẫn bị giữ; sau khi sửa, xác nhận bằng heap, GC, RSS và latency.
