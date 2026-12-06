# Retained size và cách xác định thành phần giữ đồ thị đối tượng

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Phân biệt shallow size, retained size, retained set và tổng heap đang dùng.
- Mô tả object graph dưới dạng các node và reference edge bắt đầu từ GC roots.
- Giải thích quan hệ dominator, immediate dominator và cách dominator tree biểu diễn quyền chi phối khả năng thu hồi object.
- Dùng retained size để tìm object hoặc thành phần ứng dụng đang giữ phần lớn Java heap.
- Lần theo reference path từ object đáng ngờ về GC root và xác định owner thực tế.
- Phân biệt object tạo ra nhiều allocation với object đang được giữ sống.
- Phân tích heap dump bằng Eclipse Memory Analyzer (MAT).
- Nhận diện các mẫu retention thường gặp như static cache, ThreadLocal, listener, queue, session và class loader.
- Xác minh leak hypothesis bằng nhiều heap dump, GC/JFR metrics và workload ổn định.
- Tránh các kết luận sai do shared references, weak references, object graph lớn hoặc native memory nằm ngoài heap.

## 1. Vì sao cần retained size?

Khi một ứng dụng Java dùng heap ngày càng lớn, câu hỏi quan trọng không chỉ là object nào có kích thước lớn. Ta cần biết object hoặc thành phần nào đang giữ các object khác sống, khiến garbage collector không thể thu hồi chúng.

Ví dụ, một object cache có shallow size chỉ vài chục byte nhưng giữ một map lớn chứa hàng trăm nghìn entry. Shallow size của cache nhỏ, trong khi retained size có thể lên tới hàng trăm MiB. Nếu chỉ sắp xếp theo shallow size, thành phần giữ heap lớn có thể bị bỏ qua.

Retained size giúp chuyển câu hỏi từ việc tìm object tự nó lớn nhất sang việc tìm object hoặc component chi phối một vùng object graph lớn. Ta muốn biết nếu object đó mất khả năng reachable thì phần heap nào có thể trở thành reclaimable, reference path nào nối vùng object đó với GC root và component nào cần sửa lifecycle.

Retained size là một công cụ phân tích object retention. Một snapshot retained size lớn chưa đủ chứng minh memory leak; dữ liệu đó có thể là cache hợp lệ hoặc workload đang hoạt động. Cần xem xu hướng theo thời gian và chính sách lifecycle của component.

## 2. Object graph và GC roots

### 2.1. Object graph là gì?

Heap có thể được mô hình hóa như một đồ thị có hướng:

- **Node:** một object hoặc array trên heap.
- **Edge:** một reference từ field, array element hoặc cấu trúc runtime trỏ tới object khác.
- **Root:** điểm bắt đầu mà garbage collector xem xét để xác định object còn reachable.

Ví dụ:

```text
GC Root
  |
  v
ApplicationContext
  |
  v
UserCache
  |
  v
Map
  |
  +----> User A
  +----> User B
  +----> User C
```

Nếu đường đi từ một GC root tới object vẫn tồn tại qua các reference mạnh, object đó còn reachable và GC không được thu hồi nó.

Một object có thể có nhiều incoming references. Nó cũng có thể nằm trong chu trình reference. Chu trình tự nó không làm object sống mãi: nếu không có đường đi từ bất kỳ GC root nào tới chu trình, toàn bộ chu trình vẫn có thể được thu hồi.

### 2.2. GC roots thường gặp

Các loại GC root phổ biến trong heap dump gồm:

- Reference từ local variable hoặc operand stack của thread đang hoạt động.
- Static field của class đang được giữ bởi class loader còn sống.
- JNI global reference và một số native handle.
- Thread object đang hoạt động và các cấu trúc liên quan đến thread.
- Một số internal VM roots, class metadata roots hoặc system class roots.
- Reference đặc biệt do runtime quản lý.

Tên nhóm root và cách hiển thị có thể khác giữa JDK, heap dump format và công cụ phân tích.

GC root không nhất thiết là component gây leak. Root chỉ là điểm bắt đầu của đường reachable. Thành phần ứng dụng giữ object thường nằm ở các node trung gian trên path từ root tới object.

### 2.3. Reachability và garbage collection

GC xác định object còn sống dựa trên reachability và semantics của các loại reference. Object không còn reachable theo quy tắc collector có thể được thu hồi.

Cần phân biệt:

- Strong reference thường giữ object reachable.
- Soft reference có semantics riêng và có thể được xử lý theo memory pressure.
- Weak reference không giữ referent sống theo cách của strong reference.
- Phantom reference hỗ trợ xử lý sau khi object không còn reachable theo điều kiện tương ứng.

Khi đọc heap dump, hãy kiểm tra loại edge và tùy chọn phân tích weak/soft references. Một path hiển thị trong đồ thị không phải lúc nào cũng có cùng ý nghĩa với một chuỗi strong references.

## 3. Shallow size, retained size và retained set

### 3.1. Shallow size

Shallow size là kích thước trực tiếp của một object, gồm header, primitive fields và phần reference fields được lưu trong object. Nó không cộng kích thước của các object được field trỏ tới.

Ví dụ:

```java
final class Cache {
    Map<String, User> users;
}
```

Shallow size của một instance Cache chỉ bao gồm phần object Cache. Nó không bao gồm HashMap, table array, key String, User object hoặc các object mà chúng tiếp tục tham chiếu.

Shallow size phụ thuộc kiến trúc JVM, object alignment, compressed references, loại field và kích thước array. Vì vậy, cùng một class có thể có shallow size khác nhau trên runtime khác nhau.

### 3.2. Retained set

Retained set của một object A là tập object mà A dominate trong object graph. Theo cách hiểu thực tế, đó là A cùng những object chỉ còn reachable thông qua A trong đồ thị đang phân tích.

Nếu A trở thành unreachable, các object thuộc retained set của A cũng có thể mất đường reachable từ GC roots, trừ khi có thay đổi graph hoặc một reference ngoài tập được tạo ra.

### 3.3. Retained size

Retained size của A là tổng shallow size của các object trong retained set của A. Vì vậy, retained size bao gồm shallow size của chính A và các object bị A dominate.

Công thức khái niệm:

\[
\text{RetainedSize}(A)
=
\sum_{x \in \text{RetainedSet}(A)}
\text{ShallowSize}(x)
\]

Đây là phép tính trên object graph của heap dump. Nó không phải phép đo tổng memory process và không bao gồm native memory như direct buffer ngoài heap, thread stack, JNI allocation hoặc code cache.

### 3.4. Ví dụ so sánh

Giả sử heap dump có:

| Object | Shallow size | Retained size |
|---|---:|---:|
| CacheManager | 48 B | 180 MiB |
| HashMap | 48 B | 180 MiB |
| Entry array | 8 MiB | 160 MiB |
| User object | 96 B | 256 B |
| byte array lớn | 32 MiB | 32 MiB |

CacheManager có shallow size rất nhỏ nhưng retained size lớn vì nó dominate một vùng object graph lớn. byte array có shallow size và retained size gần bằng nhau nếu nó không giữ object khác.

Retained set của một parent bao gồm retained set của các child dominator, nên retained size ở cấp cha và cấp con có thể chồng lấp. Không cộng retained size của các node trong dominator tree để suy ra heap total; một object được tính trong retained set của chính nó và trong retained set của mọi dominator ancestor.

### 3.5. Khi retained size gần shallow size

Retained size thường gần shallow size khi object không dominate nhiều object khác. Ví dụ một String object có thể không giữ object graph lớn, hoặc một byte array không có outgoing reference.

Điều này không có nghĩa object đó vô hại. Nhiều triệu object nhỏ có thể tiêu thụ heap đáng kể dù retained size từng object thấp. Khi đó cần xem histogram, số lượng instance và aggregate shallow size.

## 4. Dominator: ai chi phối khả năng thu hồi?

### 4.1. Định nghĩa dominator

Trong object graph bắt đầu từ GC roots, object A dominate object B nếu mọi đường đi từ các GC roots tới B đều phải đi qua A.

Nói cách khác, nếu loại bỏ A khỏi graph và không còn reference path khác từ roots tới B, B mất reachability qua graph đó. A là dominator của B.

Dominator là quan hệ trên toàn graph. Chỉ nhìn một field reference trực tiếp không đủ để kết luận object nguồn dominate object đích.

### 4.2. Immediate dominator

Immediate dominator (idom) của B là dominator gần B nhất trong dominator tree. Mỗi node khác root có một immediate dominator trong cây.

Ví dụ:

```text
Synthetic GC Root
       |
       v
 ApplicationContext
       |
       v
   CacheManager
       |
       v
     HashMap
       |
       +------> Entry[]
       |          |
       |          +----> User objects
       |
       +------> Cache statistics
```

Trong ví dụ đơn giản này, CacheManager là dominator của các object phía dưới nếu mọi root path tới chúng đều đi qua CacheManager.

Dominator tree là cách biểu diễn quan hệ chi phối, không phải sơ đồ class ownership hoặc cấu trúc field nguyên bản. Một node trong dominator tree có thể dominate nhiều object không phải descendant trực tiếp trong object graph ban đầu.

### 4.3. Shared reference làm thay đổi retained size

Giả sử CacheManager và một component khác cùng tham chiếu tới User object:

```text
GC Root
  |
  +----> CacheManager ----+
  |                      |
  |                      v
  |                    User A
  |
  +----> SessionRegistry -+
```

Nếu có hai đường độc lập từ GC roots tới User A, CacheManager không dominate User A. Khi CacheManager bị loại bỏ, SessionRegistry vẫn giữ User A reachable.

Đây là lý do retained size không đơn giản bằng tổng kích thước mọi object mà một field có thể truy cập. Một object được chia sẻ có thể không thuộc retained set của một owner cụ thể.

### 4.4. Retained size không phải “mọi object con”

Một object có thể tham chiếu tới một object khác nhưng không dominate nó do tồn tại đường đi thay thế. Ngược lại, retained set có thể chứa object ở sâu nhiều cấp, không phải chỉ object được field trực tiếp trỏ tới.

Vì vậy:

- Shallow size mô tả object riêng lẻ.
- Outgoing references mô tả cạnh trực tiếp.
- Reachability mô tả khả năng đi từ root tới object.
- Dominator mô tả quan hệ chi phối trên mọi root path.
- Retained size cộng shallow size của retained set.

## 5. Cách tìm thành phần đang giữ heap

Một object có retained size lớn có thể chỉ là cấu trúc trung gian. Để xác định component cần sửa, hãy lần theo dominator tree và reference path về GC root.

### 5.1. Bắt đầu từ dominator tree

Trong Eclipse MAT:

1. Mở heap dump HPROF.
2. Chờ MAT parse index và hoàn tất snapshot.
3. Mở **Dominator Tree**.
4. Sắp xếp theo Retained Heap giảm dần.
5. Xem các dominator cấp cao có retained heap lớn.
6. Mở rộng node để đi xuống các child dominator.
7. Xem class name, object count, shallow heap và retained heap.
8. Xác định node nào thuộc package/component của ứng dụng.

Dominator tree thường nhanh chóng chỉ ra các vùng lớn được giữ bởi cache, collection, thread hoặc class loader.

### 5.2. Tìm từ object lớn lên owner

Nếu đã biết class hoặc object nghi ngờ:

1. Dùng Histogram hoặc tìm theo class.
2. Chọn instance cụ thể.
3. Xem incoming references để biết object nào đang trỏ tới nó.
4. Dùng **Path to GC Roots** hoặc **Merge Shortest Paths to GC Roots**.
5. Đọc đường đi từ object về root.
6. Xác định field, collection, static owner, thread hoặc registry đang giữ reference.
7. Kiểm tra liệu edge đó là strong reference hay reference đặc biệt.

Khi có nhiều path, xem tất cả path có ý nghĩa. Một path ngắn nhất không nhất thiết là path duy nhất hoặc owner nghiệp vụ duy nhất.

### 5.3. Tìm từ root xuống component

Có thể bắt đầu từ root hoặc dominator cấp cao:

- Static field → singleton → cache → collection.
- Thread root → Thread → ThreadLocalMap → value.
- ClassLoader root → class metadata/static field → registry.
- Executor/thread pool → work queue → task → request context.
- Listener registry → listener → object graph được capture.

Đi từ root xuống giúp nhận diện thành phần sở hữu lifecycle. Đi từ object đáng ngờ lên root giúp hiểu vì sao object không thể được thu hồi. Hai hướng nên được kết hợp.

### 5.4. Đọc tên field trên path

Một path có thể trông như:

```text
GC Root
  -> ApplicationContext
  -> UserService.cache
  -> ConcurrentHashMap.table
  -> Node.value
  -> UserSession.profile
  -> byte[]
```

Trong đó field UserService.cache là manh mối về owner nghiệp vụ. ConcurrentHashMap.table và Node.value chỉ là cấu trúc collection trung gian. Cần tìm nơi cache thêm entry, eviction policy và điều kiện remove.

Không dừng ở tên collection. Hãy xác định component sở hữu collection và lifecycle của entry.

## 6. Workflow với Eclipse Memory Analyzer (MAT)

### 6.1. Tạo heap dump

Với HotSpot, có thể dùng:

```bash
jcmd <pid> GC.heap_dump /secure-dumps/application.hprof
```

Kiểm tra cú pháp bằng:

```bash
jcmd <pid> help GC.heap_dump
```

Heap dump có thể gây pause, thực hiện GC tùy option/JDK và tạo file lớn. Cần đủ disk space, đúng quyền truy cập và chọn thời điểm phù hợp. Tránh dump lặp lại liên tục trong production nếu chưa đánh giá ảnh hưởng.

Một số option có thể thay đổi việc bao gồm unreachable objects hoặc nén file. Đọc help của JDK đang chạy trước khi sử dụng.

### 6.2. Mở heap dump

Trong MAT:

1. Chọn File → Open Heap Dump.
2. Mở file .hprof.
3. Chờ MAT đọc dump và xây dựng index.
4. Xem Overview và thông tin tổng quan.
5. Chạy Leak Suspects Report nếu hữu ích.
6. Mở Histogram và Dominator Tree để tự kiểm tra bằng chứng.

MAT có thể cần heap lớn hơn dump để phân tích. Nếu MAT báo lỗi bộ nhớ, điều chỉnh heap của chính tiến trình MAT hoặc dùng máy có RAM phù hợp. Không nhầm heap của MAT với heap của ứng dụng được phân tích.

### 6.3. Histogram

Histogram nhóm instance theo class. Các cột thường có:

- Class name.
- Objects count.
- Shallow heap.
- Retained heap (nếu đã được tính/hiển thị).

Histogram trả lời câu hỏi class nào có nhiều instance hoặc tổng shallow size lớn. Nó chưa cho biết component nào giữ những instance đó.

Ví dụ:

| Class | Instance count | Aggregate shallow heap |
|---|---:|---:|
| byte[] | 850.000 | 420 MiB |
| String | 700.000 | 52 MiB |
| CacheEntry | 500.000 | 44 MiB |
| UserSession | 40.000 | 18 MiB |

Nếu byte[] chiếm nhiều heap, cần tìm ai đang giữ chúng. Dùng dominator tree hoặc chọn instance representative rồi lần path tới roots.

### 6.4. Dominator Tree

Dominator Tree hiển thị object/class/group theo quan hệ dominator và retained heap. Khi phân tích:

- Sắp xếp retained heap giảm dần.
- Mở rộng các node lớn.
- Kiểm tra retained heap của từng nhánh.
- Group theo package/class loader nếu cần.
- Chọn instance cụ thể để xem references.
- Xem incoming references và paths to GC roots.

Một collection có retained heap lớn có thể là owner trực tiếp hoặc chỉ là container của dữ liệu. Cần lần tiếp tới component nghiệp vụ.

### 6.5. Leak Suspects Report

Leak Suspects Report tự động tìm một số mẫu đáng ngờ như dominator lớn, class có nhiều instance hoặc một vùng heap tập trung. Đây là công cụ định hướng, không phải kết luận.

Hãy mở từng suspect và xác minh:

- Retained heap thực tế.
- Dominator chain.
- Reference path tới GC root.
- Object count và xu hướng qua nhiều dump.
- Lifecycle và giới hạn nghiệp vụ.
- Có legitimate owner khác hoặc shared reference không.

Một cache lớn nhưng có maximum size và eviction hoạt động đúng có thể là thiết kế hợp lệ.

### 6.6. Paths to GC Roots

Khi chọn object, MAT có thể hiển thị đường đi về GC roots. Dùng tùy chọn loại trừ weak/soft references nếu câu hỏi là strong retention, nhưng cần hiểu chính xác filter đang loại bỏ edge nào.

Một đường path có giá trị khi xác định được:

- Root loại nào giữ chain bắt đầu.
- Field hoặc collection nào nối tới object.
- Class/component nào sở hữu field.
- Thread hoặc class loader nào đang giữ owner.
- Reference có thể được xóa theo lifecycle nào.

Nếu có nhiều paths, không dừng ở một path đầu tiên. Một object có thể còn reachable qua nhiều owner.

## 7. Các mẫu retention thường gặp

### 7.1. Static collection hoặc singleton cache

Ví dụ:

```java
public final class GlobalCache {
    private static final Map<String, byte[]> CACHE = new ConcurrentHashMap<>();

    public static void put(String key, byte[] value) {
        CACHE.put(key, value);
    }
}
```

Static field giữ collection sống cùng class/class loader. Nếu key mới liên tục được thêm và không có eviction hoặc giới hạn, retained heap của cache tăng theo thời gian.

Kiểm tra:

- Cache có maximum size không?
- Có TTL hoặc eviction không?
- Entry có được remove khi hết hạn không?
- Có key không bao giờ được tái sử dụng?
- Có nhiều tenant/user tạo key không giới hạn?
- Cache có lưu payload lớn không?

### 7.2. ThreadLocal

ThreadLocalMap thuộc về thread. Value có thể tồn tại lâu nếu thread sống lâu và lifecycle không gọi remove() đúng lúc.

Một mẫu nguy hiểm là request worker thread dùng pool; request kết thúc nhưng ThreadLocal value chứa request context hoặc buffer lớn vẫn được giữ.

Kiểm tra path:

```text
Thread Root
  -> Thread
  -> threadLocals
  -> ThreadLocalMap
  -> Entry
  -> value
```

Hãy tìm thread pool worker giữ value và xác minh mọi nhánh code đều cleanup. Trong finally, thường cần gọi ThreadLocal.remove() nếu value chỉ có ý nghĩa trong scope của request/task.

### 7.3. Listener và callback registry

Một registry giữ listener bằng strong reference. Nếu listener của component đã đóng không được unregister, listener có thể giữ cả component, view model, session hoặc object graph lớn.

Kiểm tra:

- Có đăng ký listener khi start và unregister khi stop không?
- Lifecycle dispose/close có được gọi không?
- Registry có giữ listener toàn cục không?
- Callback có capture outer instance hoặc request context không?

### 7.4. Executor queue và task chưa hoàn tất

Executor queue có thể giữ task, lambda hoặc Runnable. Task có thể capture request, payload, session và nhiều object khác.

Kiểm tra:

- Queue có unbounded không?
- Task có bị kẹt do downstream chậm?
- Có timeout/cancel không?
- Có task retry không giới hạn không?
- Task đã hoàn tất nhưng vẫn còn trong queue/registry không?
- Thread pool có bị starvation khiến queue không drain?

Retained size lớn ở queue có thể phản ánh backlog do throughput thấp, không nhất thiết là object leak truyền thống. Tuy nhiên, backlog không giới hạn vẫn có thể gây OOM.

### 7.5. Session và request registry

Session registry, WebSocket connection map hoặc request tracking table có thể giữ dữ liệu lớn nếu expiration/close path không hoạt động.

Kiểm tra:

- Session hết hạn có bị remove?
- Disconnect có cleanup connection?
- Request hoàn tất có remove correlation entry?
- Có retry/timeout path bỏ qua cleanup?
- Registry có key cardinality tăng theo thời gian?

### 7.6. ClassLoader retention

Class loader có thể giữ class metadata, static fields và object graph của ứng dụng/module. Trong môi trường redeploy/plugin/hot reload, class loader cũ cần trở thành unreachable để metadata và class instances có thể được thu hồi.

Các nguyên nhân thường gặp:

- Thread sống lâu có context class loader trỏ tới class loader cũ.
- Static registry bên ngoài giữ class hoặc instance từ loader cũ.
- JDBC driver, logging handler, shutdown hook hoặc listener không deregister.
- ThreadLocal value giữ class từ deployment cũ.
- Cache hoặc reflection metadata lưu class loader cũ.

Tìm đường path từ GC root đến class loader và xác định owner ngoài lifecycle deployment.

### 7.7. Inner class và lambda capture

Inner class không static có thể giữ reference tới enclosing instance. Lambda có thể capture biến hoặc object từ scope tạo lambda.

Một callback nhỏ có thể vô tình giữ controller/service/request graph lớn. Kiểm tra synthetic fields, captured arguments và lifecycle của callback.

### 7.8. Buffer pool và native memory

Direct ByteBuffer có object wrapper trên Java heap nhưng phần data buffer có thể nằm ngoài heap. Retained size trong heap dump chỉ mô tả object graph trên heap, không thể cộng đầy đủ native bytes được cấp phát.

Nếu RSS tăng nhưng retained heap không tăng tương ứng, kiểm tra:

- BufferPoolMXBean.
- Direct buffer count/capacity/memory used.
- Cleaner/reference lifecycle.
- JNI/native allocations.
- NMT và OS/container metrics.

Không dùng retained size để giải thích toàn bộ process memory.

## 8. Phân biệt allocation hot path và retention owner

JFR allocation sampling trả lời object được tạo ở đâu. Heap dump và dominator tree trả lời object còn được giữ bởi ai.

Ví dụ:

- JFR cho thấy parser tạo nhiều byte arrays.
- Heap dump cho thấy phần lớn byte arrays nằm dưới UploadSessionRegistry.
- Path to GC Roots cho thấy static registry giữ session chưa được expire.
- Component owner là session registry; allocation call path chỉ là nơi tạo buffer.

Nếu chỉ tối ưu parser, allocation rate có thể giảm nhưng session vẫn bị giữ sống. Nếu chỉ xóa registry entry, allocation hot path có thể vẫn tạo churn lớn. Hai loại bằng chứng trả lời hai câu hỏi khác nhau.

| Câu hỏi | Công cụ/bằng chứng phù hợp |
|---|---|
| Object được tạo ở đâu? | JFR allocation samples, profiler |
| Class nào có nhiều instance? | Heap histogram |
| Object nào dominate vùng heap lớn? | Dominator tree, retained heap |
| Reference nào giữ object sống? | Paths to GC Roots, incoming references |
| Vì sao heap tăng theo thời gian? | Nhiều heap dumps, GC after-collection trend |
| Process memory ngoài heap tăng ở đâu? | NMT, BufferPoolMXBean, OS/container metrics |

## 9. Phân tích retained size một cách có hệ thống

### 9.1. Đừng chỉ chọn object có retained size lớn nhất

Object lớn nhất có thể là root-level application context, class loader hoặc một collection trung tâm hợp lệ. Hãy drill down để tìm nhánh thuộc component nghiệp vụ và object có thể được giải phóng theo lifecycle.

Các chỉ số hữu ích:

- Retained heap theo dominator.
- Shallow heap theo class.
- Instance count.
- Tỷ lệ retained heap trên tổng heap.
- Số lượng object theo package/class loader.
- Thay đổi các chỉ số qua nhiều snapshot.

### 9.2. Tìm dominator chain

Một chain có thể là:

```text
GC Root
  -> Application singleton
    -> CacheService
      -> ConcurrentHashMap
        -> CacheEntry
          -> Payload
            -> byte[]
```

Hãy xác định node nào là component owner, node nào chỉ là collection implementation và node nào là payload. Component owner thường có lifecycle hoặc policy có thể thay đổi; collection implementation chỉ là cấu trúc lưu trữ.

### 9.3. Kiểm tra incoming references

Với một object nghi ngờ:

1. Xem mọi incoming reference.
2. Phân loại strong/weak/soft/phantom theo edge semantics.
3. Tìm owner trực tiếp.
4. Xem owner có nhiều reference path khác nhau không.
5. Kiểm tra field có thể null/remove/clear không.
6. Kiểm tra object có được chia sẻ với component hợp lệ khác không.

Nếu object có nhiều owner độc lập, xóa một reference có thể không giải phóng object. Cần tìm tất cả retaining paths.

### 9.4. Xác định component, không chỉ class

Class name có thể chỉ là HashMap, Object[], byte[] hoặc ConcurrentHashMap Node. Đây thường không phải thành phần cần sửa.

Đọc path ngược tới field ứng dụng:

- OrderService.pendingOrders
- TenantRegistry.sessions
- EventBus.listeners
- WorkerContext.requestState
- PluginManager.classLoaders

Tên field, package, thread name và class loader có thể kết hợp để nhận diện owner. Nếu object graph bị framework che khuất, dùng source code và runtime metrics để xác nhận.

## 10. Xác minh leak bằng nhiều heap dump

### 10.1. Một snapshot không đủ

Một heap dump là ảnh chụp tại một thời điểm. Retained size lớn có thể là dữ liệu hợp lệ trong giờ cao điểm. Để nhận diện leak, hãy quan sát cùng ứng dụng qua nhiều thời điểm và workload có thể so sánh.

Một quy trình:

1. Thu heap dump baseline sau warm-up.
2. Chạy workload đại diện với concurrency/request rate được ghi lại.
3. Chờ các request/task hoàn tất và GC có cơ hội xử lý rác.
4. Thu snapshot tiếp theo ở điều kiện tương đương.
5. So sánh instance count, retained heap và dominator chain.
6. Lặp lại để xác định xu hướng tăng liên tục.
7. Kiểm tra component có giới hạn/eviction/cleanup theo thiết kế không.

Không ép System.gc() tùy tiện trên production để tạo snapshot “sạch”. Full GC có thể gây pause và thay đổi hành vi; nếu cần so sánh sau collection, hãy dùng môi trường kiểm thử hoặc quy trình capture đã đánh giá.

### 10.2. MAT Compare Basket và snapshot comparison

MAT có các tính năng hỗ trợ so sánh snapshot hoặc đưa object/class vào Compare Basket tùy phiên bản. Có thể so sánh:

- Số instance của class.
- Aggregate shallow heap.
- Retained heap của nhóm object/dominator.
- Object mới xuất hiện hoặc tăng theo thời gian.
- Class loader hoặc thread giữ graph mới.

Đảm bảo dump có cùng ứng dụng version, JDK, workload và thời điểm tương đối. Nếu không, khác biệt có thể do dữ liệu đầu vào hoặc warm-up.

### 10.3. Leak trend và legitimate growth

Dấu hiệu leak đáng chú ý:

- Sau các chu kỳ workload tương tự, heap sau GC tăng đều.
- Instance count của một nhóm object tăng mà không giảm sau lifecycle kết thúc.
- Retained heap của một owner tăng liên tục.
- Reference path lặp lại tới cùng registry/cache/thread.
- Số entry vượt giới hạn nghiệp vụ hoặc không có eviction.
- Object thuộc session/request/deployment đã kết thúc vẫn còn reachable.

Dấu hiệu legitimate growth:

- Cache tăng tới capacity rồi ổn định.
- Session count tăng theo active users và giảm sau expiration.
- Queue tăng khi tải tăng nhưng drain sau khi downstream phục hồi.
- Warm-up tạo object/cached metadata rồi plateau.
- Heap tăng theo input dataset được thiết kế để giữ trong memory.

Cần hiểu expected lifetime trước khi gọi một object là leak.

### 10.4. So sánh theo retained owner

Khi class histogram cho thấy byte arrays tăng, so sánh dominator tree để xem byte arrays đang chuyển vào nhánh nào. Nếu arrays tăng dưới một cache owner cụ thể, điều tra cache policy. Nếu phân tán dưới nhiều active request, có thể là concurrency hoặc backlog.

Theo dõi cả số lượng và retained bytes. Một triệu object nhỏ và một vài array lớn có biểu hiện khác nhau.

## 11. Những giới hạn và sai lầm khi đọc retained size

### 11.1. Retained size là phép tính trên snapshot

Kết quả phụ thuộc object graph ở thời điểm dump và cách công cụ xử lý reference types. Sau khi ứng dụng tiếp tục chạy, reference có thể được thêm/xóa và retained size thay đổi.

### 11.2. Không bao gồm native memory

Heap dump không thể hiện toàn bộ direct buffer payload, JNI allocation, thread stack, code cache hoặc native library allocation. Retained heap tăng ít nhưng RSS tăng mạnh có thể là vấn đề ngoài heap.

### 11.3. Shared object không thuộc retained set của mọi owner

Nếu nhiều root path cùng giữ object, một owner đơn lẻ có thể không dominate object đó. Không cộng kích thước object reachable từ owner để ước lượng retained size.

### 11.4. Root lớn không nhất thiết là nguyên nhân

Một root như system class loader hoặc thread root có thể là điểm bắt đầu hợp lệ. Tìm component trong path và lifecycle bị lỗi thay vì gán trách nhiệm cho root.

### 11.5. Retained size lớn không tự động là leak

Một cache có giới hạn lớn hoặc một dataset được chủ ý giữ trong memory có thể có retained size lớn mà không phải leak. Kiểm tra business capacity, TTL, eviction, close/remove và trend.

### 11.6. Leak Suspects chỉ là heuristic

MAT có thể đánh dấu một object graph đáng ngờ nhưng report tự động không hiểu toàn bộ semantics nghiệp vụ. Xác minh bằng path, source code, metrics và snapshot comparison.

### 11.7. Một path được hiển thị chưa chắc là strong retention

Weak/soft/phantom reference có semantics khác strong reference. Chọn filter phù hợp và đọc loại edge trước khi kết luận object bị giữ sống.

## 12. Quy trình điều tra hoàn chỉnh

1. **Xác nhận triệu chứng:** heap after GC tăng, OOM, RSS tăng hay GC pressure?
2. **Thu baseline:** JDK, collector, JVM flags, container limit, workload, heap metrics và RSS.
3. **Tạo heap dump:** dùng đúng PID, path được bảo vệ và dung lượng đủ.
4. **Mở trong MAT:** kiểm tra overview, histogram và dominator tree.
5. **Tìm top retained dominators:** sắp xếp theo retained heap và mở rộng nhánh.
6. **Xác định owner:** lần tới field/package/component của ứng dụng.
7. **Tìm paths to GC roots:** xác định root, retaining field và loại reference.
8. **Kiểm tra lifecycle:** close, remove, clear, unregister, eviction, timeout và thread cleanup.
9. **Đối chiếu JFR:** tìm allocation hot path, thread/lock/queue và thời điểm tăng.
10. **Đối chiếu metrics:** heap after GC, GC log, MXBean, NMT, buffer pool và cgroup memory.
11. **Lặp snapshot:** so sánh dưới workload tương đương để chứng minh xu hướng.
12. **Sửa owner/lifecycle:** đặt bound, eviction, cleanup hoặc hủy reference đúng lúc.
13. **Xác minh sau sửa:** chạy lại workload, so sánh retained heap và latency/GC.
14. **Ghi kết luận:** nêu object owner, reference path, bằng chứng, tác động và giới hạn.

## 13. Ví dụ điều tra: cache giữ byte arrays

Một service xử lý upload. Sau vài giờ, heap after GC tăng từ 700 MiB lên 1,8 GiB. GC pause tăng và cuối cùng xảy ra Java heap OOM.

### Bước 1: Histogram

Histogram cho thấy số lượng byte arrays và UploadRecord tăng mạnh.

Điều này cho biết class chiếm heap, nhưng chưa xác định owner.

### Bước 2: Dominator Tree

Dominator tree cho thấy một UploadSessionRegistry có retained heap 1,1 GiB. Phần lớn retained set của registry chứa map entry, UploadRecord và byte arrays.

### Bước 3: Path to GC Roots

Path hiển thị:

```text
GC Root
  -> ApplicationContext
  -> UploadSessionRegistry.activeSessions
  -> ConcurrentHashMap
  -> UploadRecord.payload
  -> byte[]
```

Đây là bằng chứng cho thấy registry đang giữ payload. Tiếp theo cần xác định vì sao session vẫn nằm trong activeSessions.

### Bước 4: Kiểm tra lifecycle

Source review và metrics cho thấy session chỉ bị remove khi client gửi completion callback. Một số client ngắt kết nối trước callback; timeout cleanup không chạy trên nhánh disconnect.

### Bước 5: Xác minh

Tạo workload upload rồi ngắt kết nối trước completion. Sau khi cleanup được sửa, heap dump tiếp theo cho thấy số active session giảm, retained heap của registry ổn định và heap after GC không còn tăng theo thời gian.

Bài học: byte arrays là object chiếm nhiều bytes, nhưng owner cần sửa là session registry và lifecycle cleanup. Tối ưu cách tạo byte array không giải quyết việc registry giữ session quá lâu.

## 14. Checklist đọc một dominator tree

- [ ] Heap dump thuộc đúng process, build và thời điểm incident.
- [ ] MAT parse hoàn tất và report không có lỗi index.
- [ ] Đã xem tổng heap và histogram.
- [ ] Đã sắp xếp dominator theo retained heap.
- [ ] Đã mở rộng node lớn để tìm component nghiệp vụ.
- [ ] Đã phân biệt shallow heap với retained heap.
- [ ] Đã kiểm tra shared references và nhiều retaining paths.
- [ ] Đã xem path tới GC roots và loại reference.
- [ ] Đã xác định owner field/component, không dừng ở HashMap hoặc byte[].
- [ ] Đã kiểm tra lifecycle, eviction, cleanup và queue bounds.
- [ ] Đã so sánh nhiều snapshot nếu kết luận leak trend.
- [ ] Đã kiểm tra native memory nếu RSS không khớp heap.
- [ ] Đã xác minh sau thay đổi bằng workload tương đương.

## 15. Tự kiểm tra sau bài học

1. Shallow size khác retained size ở điểm nào?
2. Retained set của object A bao gồm những object nào?
3. Định nghĩa dominator trong object graph bắt đầu từ GC roots.
4. Immediate dominator được biểu diễn thế nào trong dominator tree?
5. Vì sao object A tham chiếu object B nhưng không nhất thiết dominate B?
6. Shared reference từ hai GC roots ảnh hưởng retained size ra sao?
7. Vì sao retained size lớn không tự động chứng minh memory leak?
8. Dùng Histogram và Dominator Tree trong MAT theo trình tự nào?
9. Path to GC Roots giúp tìm component owner như thế nào?
10. Vì sao cần xem mọi retaining paths thay vì một path ngắn nhất?
11. ThreadLocal, listener registry và executor queue có thể giữ object graph ra sao?
12. ClassLoader leak thường liên quan lifecycle nào?
13. JFR allocation sample khác heap dump retention analysis như thế nào?
14. Vì sao retained size không giải thích đầy đủ RSS?
15. Cần so sánh những gì giữa nhiều heap dump để chứng minh leak?
16. Làm thế nào xác minh một cache lớn là legitimate growth hay unbounded retention?

## Tài liệu tham khảo

- [Eclipse Memory Analyzer (MAT)](https://eclipse.dev/mat/)
- [MAT Documentation](https://help.eclipse.org/latest/topic/org.eclipse.mat.ui.help/welcome.html)
- [Java jcmd tool documentation](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html)
- [Java Flight Recorder documentation](https://docs.oracle.com/en/java/javase/25/jfapi/flight-recorder-configurations.html)

## Ghi nhớ

Shallow size là kích thước trực tiếp của object; retained size là tổng shallow size của retained set mà object dominate. A dominate B khi mọi đường từ GC roots tới B đều đi qua A. Dominator tree giúp tìm owner giữ vùng heap lớn, còn Paths to GC Roots giúp lần từ object về field, collection, thread, static registry hoặc class loader đang giữ nó. Shared references có thể khiến object không thuộc retained set của một owner cụ thể. Trong MAT, kết hợp Histogram, Dominator Tree, incoming references và paths to GC roots; không dừng ở HashMap, byte[] hoặc một root chung. JFR chỉ ra allocation hot path, còn heap dump cho biết retention owner. Xác minh leak bằng nhiều snapshot dưới workload tương đương, kiểm tra lifecycle và so sánh heap after GC. Retained size chỉ mô tả Java heap snapshot, không bao gồm toàn bộ native memory hoặc RSS.
