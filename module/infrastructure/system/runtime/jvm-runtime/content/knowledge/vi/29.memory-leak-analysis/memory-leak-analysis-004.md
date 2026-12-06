# Heap dump, đường giữ tham chiếu tới GC root và dominator tree

Heap dump là ảnh chụp các object và quan hệ tham chiếu trong Java heap tại một thời điểm. Nó giúp trả lời những câu hỏi mà class histogram không thể trả lời: instance nào đang tồn tại, object nào giữ object khác, reference path nào nối object tới GC root và node nào đang giữ phần lớn bộ nhớ có thể thu hồi.

Ba khái niệm cần kết hợp:

- **Heap dump** cung cấp object graph để điều tra.
- **Path to GC roots** giải thích vì sao một object còn reachable và chưa thể được garbage collector thu hồi.
- **Dominator tree** tổ chức object graph theo quan hệ chi phối, giúp tìm object/container có retained heap lớn.

Một object có shallow size nhỏ vẫn có thể dominate hàng trăm MB object phía sau. Ngược lại, một object có nhiều reference đi tới object khác chưa chắc giữ được chúng nếu vẫn còn đường tham chiếu độc lập từ GC root khác. Vì vậy, phải đọc reference graph và dominator relationship thay vì chỉ nhìn số lượng hoặc cộng kích thước object có thể truy cập.

Quy trình điều tra là chụp dump phù hợp, tìm retained heap, lần ngược tới owner trong ứng dụng và xác minh lifecycle gây retention.

Bài học thuộc chương **Phân tích rò rỉ nhớ** của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào cách tạo và bảo vệ heap dump, hiểu GC roots/reference strength, phân tích path to roots và dominator tree, rồi xác định owner trong code.

## 1. Heap dump là gì?

### 1.1 Snapshot của object graph

Heap dump mô tả các object trong Java heap và các quan hệ tham chiếu giữa chúng tại thời điểm thu thập. Tùy định dạng và công cụ, dump có thể chứa:

- Class metadata cần để mô tả object.
- Instance và array.
- Field values và object references.
- Thông tin class loader.
- Một số thông tin root/reference cần cho phân tích reachability.

Heap dump không phải bản sao toàn bộ memory của process. Nó chủ yếu mô tả Java heap; native memory, thread stacks, code cache, Metaspace và memory mapping không được biểu diễn đầy đủ như object graph heap.

### 1.2 Định dạng HPROF

HotSpot và nhiều công cụ Java thường tạo heap dump dạng HPROF. File thường có phần mở rộng .hprof. Các công cụ như Eclipse Memory Analyzer (MAT), VisualVM hoặc những heap analyzer tương thích có thể đọc định dạng này.

Khả năng đọc metadata và một số extension phụ thuộc phiên bản JDK/tool. Giữ lại thông tin JDK vendor/version cùng file dump để người phân tích biết nguồn snapshot.

### 1.3 Heap dump là snapshot, không phải lịch sử

Một dump cho biết object graph tại một thời điểm. Nó không tự cho biết:

- Object được cấp phát lúc nào.
- Allocation rate trước đó.
- Object tồn tại bao lâu.
- Request hoặc tenant nào tạo object.
- Reference nào được thêm vào ở thời điểm nào.
- Object có còn cần thiết theo nghiệp vụ hay không.

Để hiểu xu hướng, kết hợp nhiều heap dump ở các mốc tương đương với GC logs, JFR allocation events và metrics ứng dụng.

## 2. Khi nào cần heap dump?

Heap dump phù hợp khi cần trả lời câu hỏi về retention và ownership:

- Heap occupancy tăng qua nhiều chu kỳ GC.
- Live set sau GC tăng liên tục.
- Một class nhỏ có thể đang giữ object graph lớn.
- Cache, map, queue hoặc registry có thể không được giới hạn.
- ThreadLocal hoặc listener có thể giữ object ngoài lifecycle.
- Class loader không được unload.
- Cần tìm GC-root path của object đáng nghi.
- Cần xác định dominator và retained heap.

Nếu chỉ cần biết class nào có nhiều instance hoặc shallow bytes, histogram thường nhanh hơn. Nếu cần biết object nào giữ bộ nhớ và vì sao, heap dump cung cấp reference graph cần thiết.

## 3. Tạo heap dump bằng jcmd

### 3.1 Xác định đúng JVM process

~~~bash
jcmd -l
~~~

Chọn đúng PID của ứng dụng. Trong container, PID từ host có thể khác PID trong PID namespace của container. Công cụ attach thường cần chạy với user và quyền phù hợp với tiến trình JVM.

### 3.2 Tạo dump mặc định

~~~bash
jcmd <pid> GC.heap_dump /var/dumps/heap-incident.hprof
~~~

Trên HotSpot, GC.heap_dump mặc định thường yêu cầu full GC trước khi tạo dump, để tập trung vào object còn live theo semantics của lệnh. Đây là thao tác có impact cao và có thể gây stop-the-world pause đáng kể. Hành vi và option cụ thể cần xác minh theo JDK đang chạy.

### 3.3 Bao gồm cả object unreachable

Một số phiên bản HotSpot hỗ trợ tùy chọn -all:

~~~bash
jcmd <pid> GC.heap_dump -all /var/dumps/heap-all.hprof
~~~

Tùy chọn này yêu cầu dump cả object unreachable đang còn hiện diện trong heap, thay vì chỉ dump live objects sau full GC. Nó hữu ích cho một số mục tiêu phân tích heap population, nhưng dump có thể chứa nhiều garbage chưa được thu hồi và làm file lớn hơn.

Không hiểu -all là toàn bộ object từng được cấp phát trong lịch sử process. Nó chỉ liên quan tới object còn hiện diện tại thời điểm dump.

Kiểm tra cú pháp chính xác:

~~~bash
jcmd <pid> help GC.heap_dump
~~~

### 3.4 Các option khác

Tùy phiên bản JDK, GC.heap_dump có thể hỗ trợ:

- -gz: nén output theo mức hỗ trợ.
- -overwrite: cho phép ghi đè file đích nếu command/JDK hỗ trợ.
- -all: bao gồm object unreachable.

Không sao chép option từ một JDK khác mà chưa kiểm tra help. Đường dẫn phải ghi được bởi user chạy JVM và volume phải đủ dung lượng.

### 3.5 Dùng jmap khi cần

Một số JDK cung cấp jmap:

~~~bash
jmap -dump:format=b,file=/var/dumps/heap.hprof <pid>
jmap -dump:live,format=b,file=/var/dumps/heap-live.hprof <pid>
~~~

Cú pháp và tác động phụ thuộc phiên bản. Dạng live có thể yêu cầu full GC. Trong vận hành hiện đại, jcmd thường là giao diện diagnostic command được ưu tiên; xác minh option bằng trợ giúp của JDK đang dùng.

## 4. Chọn live dump hay all-object dump

| Loại dump | Nội dung khái quát | Dùng khi |
|---|---|---|
| Live-oriented/default | Object được xem là live theo semantics của lệnh; có thể yêu cầu full GC trước dump. | Tìm object đang được giữ và retained heap. |
| All objects | Object còn hiện diện, kể cả unreachable nhưng chưa được thu hồi. | Điều tra heap population trước khi garbage được thu hồi hoặc so sánh với live set. |

Không so sánh trực tiếp retained population của hai dump nếu chế độ khác nhau. All-object dump có thể chứa object sắp được GC thu hồi; live dump tập trung vào object còn reachable.

Một full GC trước dump cũng có thể làm thay đổi trạng thái heap và ảnh hưởng hệ thống. Nếu sự cố chỉ xuất hiện trước GC, dump live có thể không còn thể hiện chính xác population ban đầu. Hãy ghi lại loại dump, thời điểm và GC behavior.

## 5. Tác động và chuẩn bị trước khi dump production

Heap dump là thao tác có thể ảnh hưởng lớn:

- JVM có thể dừng application thread trong một khoảng thời gian.
- Heap inspection cần đọc lượng lớn object và reference.
- File dump có thể gần bằng quy mô heap đang dùng, tùy loại dump và định dạng.
- Dump/copy có thể gây disk I/O và tăng latency.
- Công cụ phân tích dump lớn cần nhiều RAM và thời gian.

Trước khi dump:

1. Xác định PID và namespace chính xác.
2. Kiểm tra JDK/vendor và option được hỗ trợ.
3. Ước lượng dung lượng file và dung lượng tạm.
4. Chọn volume đủ chỗ, có quyền ghi và không làm đầy volume ứng dụng.
5. Chọn cửa sổ vận hành phù hợp nếu có thể.
6. Ghi nhận thời điểm, heap usage, GC state, traffic và symptom.
7. Hạn chế số lần dump; không tạo liên tục trong incident nếu chưa đánh giá impact.
8. Bảo vệ file theo chính sách dữ liệu nhạy cảm.

Heap dump có thể chứa token, session, dữ liệu khách hàng, request body, credential hoặc thông tin nội bộ. Chỉ người được phép mới nên đọc/tải file; mã hóa khi lưu/truyền nếu policy yêu cầu và xóa theo retention.

## 6. GC roots: điểm bắt đầu của reachability

### 6.1 Vì sao object chưa được thu hồi?

Garbage collector xác định object còn sống dựa trên khả năng reachability từ các GC roots. Nếu có đường tham chiếu mạnh từ một root tới object, object đó được xem là reachable và không thể bị thu hồi.

GC root không nhất thiết là object lớn hoặc object nghiệp vụ. Nó có thể là reference trên stack, static field hoặc một handle do runtime/native code giữ.

### 6.2 Các nhóm GC roots thường gặp

Các root cụ thể phụ thuộc JVM implementation, nhưng thường gồm:

| Nhóm | Ví dụ |
|---|---|
| Thread stack roots | Local variable/reference đang được frame sử dụng tại safepoint. |
| Static/class roots | Static field của class đang được giữ bởi class loader sống. |
| JNI global references | Reference native code đăng ký để giữ Java object. |
| Active thread/runtime roots | Thread đang sống và một số cấu trúc runtime liên quan. |
| Monitor/VM roots | Một số reference do monitor hoặc cấu trúc nội bộ JVM giữ. |
| Class loader roots | Loader hoặc class metadata còn được runtime giữ theo lifecycle. |

Không phải mọi biến local từng xuất hiện trong source code đều là root ở mọi thời điểm. JIT có thể tối ưu biến, register và object lifetime; heap analyzer hiển thị root theo snapshot và metadata có sẵn.

### 6.3 Static field

Ví dụ:

~~~java
public final class GlobalRegistry {
    private static final Map<String, Session> SESSIONS =
            new ConcurrentHashMap<>();
}
~~~

Nếu map không xóa session khi hết hạn, static field có thể tạo đường giữ từ class tới map, entry và object graph phía sau. Nếu class loader của class vẫn sống, các object đó có thể tiếp tục reachable.

### 6.4 Thread stack và ThreadLocal

Một thread đang sống có thể giữ object qua local reference hoặc ThreadLocal:

~~~java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();
~~~

Nếu thread pool tái sử dụng platform thread mà code không gọi remove() khi hoàn tất request, value có thể tồn tại lâu hơn request. Đường giữ thường đi qua Thread -> ThreadLocalMap -> Entry -> value.

Trong heap dump, kiểm tra thread pool worker, ThreadLocalMap và object value. ThreadLocal key có thể là weak reference nhưng value vẫn được giữ bởi entry cho tới khi stale entry được xử lý; vì vậy không nên trông chờ weak key tự giải phóng value ngay lập tức.

### 6.5 JNI global references

Native code có thể giữ Java object bằng JNI global reference. Nếu không gọi DeleteGlobalRef khi hết lifecycle, object Java vẫn reachable từ native root.

Khi heap dump cho thấy JNI global root hoặc object có đường giữ bất thường, cần xem xét native code và lifecycle đăng ký/hủy reference. Heap dump có thể chỉ ra root nhưng không nhất thiết giải thích đầy đủ logic native đã tạo nó.

## 7. Reference strength: strong, soft, weak và phantom

### 7.1 Strong reference

Reference thông thường là strong reference. Khi object còn được nối tới GC root qua strong references, nó vẫn reachable và không được thu hồi.

Ví dụ field thông thường:

~~~java
cache.put(key, value);
~~~

Map giữ strong reference tới key/value theo cách triển khai của nó. Nếu entry không bị xóa, object có thể sống lâu.

### 7.2 Soft reference

SoftReference cho phép collector cân nhắc thu hồi referent khi cần memory, theo policy của JVM. Không nên dùng soft reference như một cache có capacity/eviction guarantee. Hành vi thu hồi phụ thuộc runtime và memory pressure.

Khi phân tích heap dump, xem công cụ có tùy chọn bỏ qua weak/soft/phantom references khi tính path hoặc retained set hay không. Cách hiển thị có thể khác giữa tool.

### 7.3 Weak reference

WeakReference không giữ referent sống theo reachability thông thường. Khi object chỉ còn weakly reachable, collector có thể thu hồi referent và xử lý reference queue theo semantics tương ứng.

Weak key trong WeakHashMap không đảm bảo value tự biến mất nếu value lại giữ strong reference tới key. Khi đó có thể tạo vòng giữ qua value.

### 7.4 Phantom reference

PhantomReference dùng cho một số cơ chế theo dõi sau khi object trở nên phantom reachable, thường kết hợp ReferenceQueue và cleanup logic. get() không trả lại referent. Không dùng phantom reference như strong/weak reference thông thường.

### 7.5 Đọc path có xét reference strength

Một đường hiển thị trong heap analyzer có thể đi qua nhiều loại reference. Khi kết luận object bị giữ, phải xem loại edge:

- Strong path có thể giữ object sống.
- Weak/soft/phantom path có semantics khác và thường cần được loại trừ hoặc diễn giải riêng.
- JNI/native roots có thể tạo đường giữ ngoài code Java thuần.

Đọc path mà không xem reference strength có thể dẫn tới kết luận sai về khả năng thu hồi.

## 8. Path to GC roots

### 8.1 Path là gì?

Path to GC roots là chuỗi reference từ một object đáng nghi đi ngược về một hoặc nhiều GC roots. Nó trả lời: object này còn reachable nhờ ai giữ?

Ví dụ:

~~~text
GC Root: static field
        |
        v
ApplicationRegistry
        |
        v
ConcurrentHashMap
        |
        v
SessionEntry
        |
        v
RequestPayload
        |
        v
byte[]
~~~

Nếu path này tồn tại qua strong references, byte[] còn reachable. Cần xác định vì sao registry vẫn giữ SessionEntry sau khi request kết thúc.

### 8.2 Nhiều path tới cùng object

Một object có thể được giữ bởi nhiều đường tham chiếu độc lập. Xóa một reference chưa chắc làm object unreachable nếu path khác vẫn tồn tại.

~~~text
GC Root A -> Cache A ---+
                        +--> SharedPayload
GC Root B -> Cache B ---+
~~~

Nếu chỉ xóa Cache A, Cache B vẫn giữ SharedPayload. Heap analyzer có thể hiển thị nhiều path; cần xem tất cả đường giữ có ý nghĩa.

### 8.3 Shortest path không nhất thiết là owner gốc

Công cụ có thể hiển thị một hoặc nhiều path ngắn nhất tới root. Path ngắn giúp định hướng, nhưng không luôn là reference path gây retention theo nghiệp vụ. Cần mở các đường khác, xem dominator và xác định container/field thực sự giữ object.

### 8.4 Loại trừ weak/soft references

Khi dùng chức năng Path to GC Roots trong MAT, có thể có tùy chọn bỏ qua weak/soft/phantom references. Chọn chế độ phù hợp với câu hỏi:

- Muốn biết strong path khiến object sống: loại trừ weak/soft/phantom edges.
- Muốn kiểm tra toàn bộ reference graph: xem thêm các loại reference yếu riêng.

Không gộp mọi loại reference thành một đường strong path.

## 9. Dominator tree

### 9.1 Định nghĩa dominator

Trong object graph bắt đầu từ GC roots, node A dominate node B nếu mọi đường đi từ root tới B đều phải đi qua A. Nếu A không còn reachable và không có đường thay thế, các node chỉ có thể đến qua A cũng có thể trở thành unreachable.

Dominator tree tổ chức quan hệ này thành cây để phân tích object nào đang chi phối vùng heap phía sau.

### 9.2 Ví dụ

~~~text
GC Roots
   |
   v
ApplicationRegistry
   |
   v
CacheManager
   |
   +------> Cache A ------> 80 MB objects
   |
   +------> Cache B ------> 120 MB objects
~~~

Nếu mọi đường tới Cache A và Cache B đều đi qua CacheManager, CacheManager dominate các node đó. Nếu xóa CacheManager khỏi graph và không có root path khác, vùng object phía sau có thể được giải phóng.

### 9.3 Dominator khác parent trực tiếp

Object A dominate B không có nghĩa A là field owner trực tiếp của B. Có thể giữa chúng có nhiều node trung gian. Dominator biểu diễn quan hệ trên mọi đường đi từ roots, không chỉ một cạnh reference.

### 9.4 Shared object và dominator

Nếu object X có một path từ A và một path độc lập từ B, A có thể không dominate X. Vì vậy retained heap của A không bao gồm toàn bộ X dù A có thể reach tới X.

Đây là lý do không cộng kích thước mọi object reachable từ một object để suy ra retained size.

## 10. Shallow size, retained size và retained set

| Metric | Câu hỏi |
|---|---|
| Shallow size | Bản thân object chiếm bao nhiêu byte? |
| Retained size | Nếu object/dominator này bị loại khỏi graph, bao nhiêu byte có thể trở thành unreachable theo dominator semantics? |
| Retained set | Tập object được giữ bởi node theo quan hệ retained/dominator trong công cụ. |
| Used heap | Bao nhiêu heap đang được sử dụng tại thời điểm đo. |

Retained size là metric phân tích graph, không phải phép đo RSS hay native memory. Cách công cụ tính có thể có chi tiết riêng, đặc biệt với weak/soft references và special roots.

Một cache manager có shallow size 64 byte nhưng retained size 300 MB có thể đáng điều tra hơn một mảng lớn chỉ còn được giữ bởi một request đang chạy hợp lệ.

## 11. Phân tích heap dump bằng Eclipse MAT

### 11.1 Mở dump và kiểm tra overview

1. Mở file HPROF trong Eclipse Memory Analyzer.
2. Kiểm tra dump có đọc hoàn tất và metadata có hợp lệ không.
3. Xem heap size, số class/object và tổng dung lượng.
4. Ghi nhận dump là live hay all-object nếu biết.
5. Chạy Leak Suspects report như bước định hướng.

MAT có thể cần nhiều RAM để phân tích dump lớn. Đừng mở dump production lớn trên máy thiếu memory hoặc volume tạm.

### 11.2 Histogram

Histogram nhóm object theo class và có thể cho biết số instance, shallow heap và retained heap theo khả năng của tool. Dùng nó để chọn class đáng nghi, sau đó mở instance cụ thể hoặc chuyển sang dominator tree.

### 11.3 Dominator Tree

Dominator Tree giúp xếp hạng object/container theo retained heap. Tập trung vào:

- Static registry hoặc singleton.
- Cache và map lớn.
- Queue/backlog.
- Thread và ThreadLocalMap.
- Listener/observer registry.
- ClassLoader và class metadata references.
- JNI/native roots nếu có.

Một retained heap lớn là tín hiệu về ownership, không tự chứng minh leak. Cache có giới hạn và đang phục vụ request có thể hợp lệ.

### 11.4 Path to GC Roots

Với object đáng nghi:

1. Chọn object hoặc một instance đại diện.
2. Mở chức năng Path to GC Roots.
3. Chọn chế độ loại trừ weak/soft/phantom references nếu cần strong path.
4. Xem root type.
5. Lần qua các field/container trung gian.
6. Mở thêm path nếu có nhiều đường giữ.
7. Ghi lại class, field và instance owner có thể liên quan.

Không dừng ở dòng đầu tiên của path. Hãy tìm field nghiệp vụ có thể thay đổi lifecycle và xác định code chịu trách nhiệm.

### 11.5 Leak Suspects report

Leak Suspects là heuristic dựa trên đặc điểm heap và retained objects. Report giúp tìm khu vực cần xem, nhưng không hiểu đầy đủ yêu cầu nghiệp vụ hoặc lifecycle. Xác minh bằng dominator, GC-root path, code và metrics.

## 12. Các mẫu retention thường gặp

### 12.1 Static collection không được giới hạn

~~~java
static final Map<String, Session> SESSIONS =
        new ConcurrentHashMap<>();
~~~

Nếu entry không được xóa khi session hết hạn, map giữ session và toàn bộ graph phía sau. Cần TTL, capacity, cleanup khi close và metrics về size/eviction.

### 12.2 Queue/backlog không có giới hạn

Producer có thể tạo message nhanh hơn consumer xử lý. Queue giữ strong references tới message, payload và các object phụ trợ.

Kiểm tra queue depth, enqueue/dequeue rate, oldest message age, retry backlog và backpressure. Heap dump có thể cho thấy queue dominate payload.

### 12.3 Listener/Callback không unregister

Một event bus hoặc framework registry giữ listener. Listener giữ outer object, service hoặc class loader. Khi component dừng mà không unregister, toàn bộ object graph có thể tồn tại.

Kiểm tra register/unregister đối xứng, subscription handle và shutdown lifecycle.

### 12.4 ThreadLocal trên thread pool

Thread pool giữ worker thread sống lâu. ThreadLocalMap của worker có thể giữ value qua nhiều request nếu không remove. Đặt cleanup trong finally:

~~~java
try {
    CONTEXT.set(context);
    handleRequest();
} finally {
    CONTEXT.remove();
}
~~~

### 12.5 ClassLoader retention

Ứng dụng plugin/redeployment có thể tạo class loader mới nhưng loader cũ còn được giữ bởi:

- Static reference trong parent loader.
- Thread context class loader.
- ThreadLocal value.
- Scheduled task hoặc executor worker.
- JDBC driver, logging handler hoặc registry chưa deregister.
- JNI global reference.

Kiểm tra class loader object, loaded class count/unload logs và path to GC roots.

### 12.6 Cache có thể hợp lệ hoặc leak

Cache có thể giữ object lâu theo thiết kế. Cần phân biệt cache hợp lệ với leak bằng capacity/weight limit, TTL/expiration, eviction policy, hit/miss/eviction metrics, retained heap theo key/value và khả năng plateau.

Không xóa cache chỉ vì retained heap lớn nếu chưa hiểu mục đích và ảnh hưởng hiệu năng.

## 13. Ví dụ điều tra end-to-end

Một service có live heap tăng từ 1,2 GB lên 3,5 GB qua vài giờ. Histogram cho thấy byte[] và com.example.UploadSession tăng. Các bước:

1. Ghi JDK, heap max, GC state, traffic và thời điểm.
2. Chụp live heap dump trong cửa sổ được phê duyệt.
3. Mở dump trong MAT, chạy Leak Suspects để định hướng.
4. Mở Dominator Tree và tìm object có retained heap lớn.
5. Chọn một UploadSession đại diện và xem Path to GC Roots.
6. Path cho thấy static RetryRegistry -> ConcurrentHashMap -> RetryEntry -> UploadSession -> byte[].
7. Đối chiếu code: retry entry được xóa khi success nhưng nhánh timeout/failure không cleanup.
8. Sửa cleanup để mọi terminal state đều xóa entry; thêm TTL/capacity và metric backlog.
9. Chạy lại cùng workload, so sánh live heap, dominator và queue size.

Kết luận chỉ được xác nhận khi sau thay đổi, object không còn cần thiết được giải phóng và live set đạt plateau dưới workload tương đương. Một path duy nhất trong dump là bằng chứng retention tại snapshot; code và thử nghiệm xác nhận nguyên nhân nghiệp vụ.

## 14. Các giới hạn và bẫy khi đọc heap dump

- Dump là snapshot; trạng thái sau đó có thể khác.
- Full GC trước dump có thể làm mất object unreachable vốn đang hiện diện trước đó.
- All-object dump có thể chứa garbage và làm nhiễu kết luận về live retention.
- Reference strength ảnh hưởng reachability; weak/soft/phantom edges không giống strong references.
- Một object có thể có nhiều path tới GC roots.
- Shortest path không nhất thiết là owner nghiệp vụ cần sửa.
- Retained size phụ thuộc dominator graph và cách tool xử lý special references.
- Heap dump không cho biết allocation history hoặc thời điểm reference được tạo.
- Heap dump không đại diện toàn bộ native memory/RSS/Metaspace.
- Công cụ có thể cần RAM và disk lớn để mở/parse dump.
- File có thể chứa dữ liệu nhạy cảm.

## 15. Quy trình điều tra khuyến nghị

1. **Xác nhận triệu chứng:** heap sau GC tăng, OOM, cache growth hay native memory issue?
2. **Thu thập baseline:** JDK, collector, Xmx, container limits, GC logs, JFR và application metrics.
3. **Chụp histogram:** chọn live/all rõ ràng và xác định class đáng nghi.
4. **Lập kế hoạch dump:** PID, option, pause impact, storage và quyền truy cập.
5. **Tạo heap dump:** dùng jcmd hoặc công cụ tương thích; ghi lại semantics live/all.
6. **Kiểm tra file:** tồn tại, kích thước hợp lý, có thể đọc bằng analyzer.
7. **Xem histogram và dominator tree:** tìm retained heap lớn.
8. **Xem path to GC roots:** xác định root, reference strength và field giữ object.
9. **Mở rộng mọi path:** kiểm tra shared references và alternate roots.
10. **Đối chiếu code/lifecycle:** cache, queue, ThreadLocal, listener, static field, class loader hoặc JNI.
11. **Đặt giả thuyết và sửa:** cleanup, bound, eviction, unregister, remove hoặc release đúng lifecycle.
12. **Xác minh:** lặp workload và so sánh live set, retained heap, metrics và GC behavior.

## 16. Những hiểu lầm thường gặp

| Hiểu lầm | Cách hiểu đúng |
|---|---|
| Heap dump là bản sao toàn bộ process memory. | Nó chủ yếu mô tả Java heap/object graph, không phải toàn bộ native/RSS. |
| Heap dump mặc định luôn chứa mọi object kể cả garbage. | Semantics live/all phụ thuộc option; HotSpot mặc định thường yêu cầu full GC trước dump. |
| GC root là object lớn nhất trong heap. | Root là điểm bắt đầu reachability như stack/static/JNI/runtime references. |
| Có path tới root nghĩa là mọi edge đều strong. | Cần xem reference strength; weak/soft/phantom có semantics khác. |
| Một path ngắn nhất luôn là owner thật. | Có thể có nhiều path; cần xem dominator và lifecycle nghiệp vụ. |
| Object giữ nhiều reference thì dominate mọi object phía sau. | Dominator yêu cầu mọi đường từ roots đều đi qua node đó. |
| Retained size bằng tổng shallow size của mọi object reachable. | Shared references và alternate paths khiến phép cộng đó sai. |
| Retained heap lớn chắc chắn là leak. | Cache hoặc registry có thể giữ dữ liệu hợp lệ; cần đối chiếu yêu cầu nghiệp vụ. |
| Leak Suspects report là kết luận cuối. | Đây là heuristic, cần xác minh dominator, roots và code. |
| Full GC trước dump luôn tốt hơn. | Nó có thể loại garbage nhưng thay đổi trạng thái và gây pause; chọn theo câu hỏi. |
| Heap dump không có dữ liệu nhạy cảm. | Nó có thể chứa payload, token, session và dữ liệu người dùng. |
| Một dump đủ để chứng minh memory leak. | Cần xu hướng, code/lifecycle và xác minh dưới workload tương đương. |

## 17. Checklist vận hành

- Xác định đúng PID, namespace, user và JDK vendor/version.
- Chọn live-oriented hay all-object dump theo câu hỏi.
- Kiểm tra cú pháp GC.heap_dump trên runtime thực tế.
- Ước lượng pause, CPU, disk space và analyzer memory.
- Ghi timestamp, heap usage, GC state và workload.
- Lưu file trên volume đủ chỗ, có quyền ghi và retention rõ ràng.
- Bảo vệ heap dump như dữ liệu nhạy cảm.
- Kiểm tra dump đọc được trước khi phân tích.
- Dùng histogram để chọn class, dominator tree để tìm retained heap.
- Dùng Path to GC Roots và kiểm tra reference strength.
- Xem nhiều path và shared references trước khi kết luận owner.
- Đối chiếu với code, cache/queue metrics và lifecycle.
- Xác minh thay đổi bằng workload và snapshot tương đương.

## 18. Những điểm cần ghi nhớ

- Heap dump là snapshot của Java heap và object references, không phải lịch sử allocation hay bản sao toàn bộ process memory.
- GC roots là điểm bắt đầu reachability; strong reference path giữ object sống.
- GC roots thường liên quan thread stacks, static fields, JNI global references và runtime structures.
- Weak, soft và phantom references có semantics khác strong references; cần đọc loại edge trên path.
- Path to GC roots trả lời vì sao object còn reachable; có thể tồn tại nhiều path độc lập.
- Dominator tree xác định node mà mọi đường từ roots tới object phía sau đều phải đi qua.
- Shallow size là kích thước object; retained size phản ánh vùng heap được giữ theo dominator semantics.
- Không cộng mọi object reachable để tính retained size vì shared references và alternate paths.
- Histogram định hướng class; heap dump, dominator và GC-root path mới giúp tìm object owner.
- Cache/queue/ThreadLocal/listener/static registry/class loader/JNI reference là các nguồn retention thường gặp.
- Heap dump có thể gây pause lớn, cần dung lượng và analyzer memory, đồng thời có thể chứa dữ liệu nhạy cảm.
- Chỉ xác nhận leak sau khi đối chiếu reference path với code/lifecycle và kiểm tra xu hướng dưới workload tương đương.
