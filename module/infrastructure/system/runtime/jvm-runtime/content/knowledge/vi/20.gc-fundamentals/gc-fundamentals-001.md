# Khả năng truy cập đối tượng và các nhóm GC root

## 1. Garbage collector xác định object còn sống như thế nào?

Java quản lý vòng đời bộ nhớ object bằng garbage collection (GC). Ứng dụng không cần gọi `free()` cho từng object. Thay vào đó, garbage collector xác định object nào còn có thể được chương trình sử dụng thông qua các reference đang tồn tại.

Một object được xem là còn sống theo góc nhìn GC khi nó có thể được đi tới từ một tập điểm bắt đầu mà JVM xem là **GC roots**, bằng cách lần theo các reference có ý nghĩa giữ object sống. Nếu không còn đường đi phù hợp từ root đến object, object có thể trở thành ứng viên thu hồi.

Ví dụ:

```text
GC root
   |
   v
 Object A ------> Object B
   |
   v
 Object C

Object D ------> Object E
```

Trong sơ đồ, A, B và C reachable từ root. D và E không có đường đi từ root nên có thể được thu hồi, dù D và E vẫn tham chiếu lẫn nhau.

Điểm quan trọng: **GC không dựa vào việc object có còn nằm trong một biến ở mã nguồn hay không; GC dựa trên trạng thái reference thực tế mà runtime xác định được.** Một biến local có thể đã hết thời gian sống trước khi phương thức kết thúc nếu compiler biết nó không còn được sử dụng. Ngược lại, một object có thể tiếp tục sống sau khi phương thức tạo ra nó đã trả về nếu một root khác vẫn giữ đường tham chiếu.

## 2. Reachability graph: đồ thị khả năng truy cập

Có thể mô hình hóa heap thành một đồ thị có hướng:

- Mỗi object là một node.
- Mỗi reference từ field này sang object khác là một cạnh.
- GC roots là các điểm bắt đầu bên ngoài hoặc ở ranh giới quản lý heap.
- Object reachable là node có thể đi tới từ một root theo quy tắc reachability tương ứng.

```mermaid
flowchart TD
    R1[Thread stack root] --> A[RequestContext]
    A --> B[User]
    A --> C[ShoppingCart]
    C --> D[CartItem]
    R2[Static cache root] --> E[Configuration]
    F[Temporary object] --> G[Temporary child]
    H[Object X] --> I[Object Y]
    I --> H
```

Trong hình, `RequestContext`, `User`, `ShoppingCart`, `CartItem` và `Configuration` có đường đi từ root. `Temporary object` cùng `Temporary child` và chu trình X–Y không có đường đi từ root, nên có thể được thu hồi.

### 2.1. Chu trình reference không làm object sống mãi

Hai object có thể tham chiếu lẫn nhau:

```java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();
first.next = second;
second.next = first;

first = null;
second = null;
```

Sau khi các reference bên ngoài bị bỏ, hai object tạo thành chu trình nhưng không còn đường đi từ GC root. Garbage collector tracing có thể xác định cả hai đều unreachable và thu hồi chúng.

Điều này khác với reference counting thuần túy: chỉ đếm số reference trỏ vào object có thể không thu hồi được một chu trình nếu không có cơ chế bổ sung. GC tracing của JVM dựa trên reachability từ roots nên xử lý được chu trình không còn root.

### 2.2. Unreachable không có nghĩa là được thu hồi ngay lập tức

Khi object không còn reachable theo quy tắc phù hợp, nó trở thành ứng viên thu hồi. Thời điểm vùng nhớ thực sự được thu hồi phụ thuộc collector, chu kỳ GC, loại reference, finalization và chính sách runtime.

Ứng dụng không được dựa vào thời điểm GC chạy để thực hiện cleanup tài nguyên bên ngoài như đóng file, socket hoặc transaction. Hãy dùng `try-with-resources`, `close()` hoặc cơ chế quản lý vòng đời phù hợp.

## 3. GC root là gì?

**GC root** là một reference hoặc vị trí chứa reference mà garbage collector dùng làm điểm bắt đầu khi xác định object còn sống. GC root không nhất thiết là một object Java thông thường. Nó có thể là một slot trong stack/register, một handle do JNI/JVM quản lý, hoặc một tham chiếu trong cấu trúc runtime.

GC roots thường được chia thành một số nhóm khái niệm:

1. Reference trong stack và trạng thái thực thi của các thread.
2. JNI local/global references và các handle native do JVM quản lý.
3. Reference liên quan đến class, class loader và static state.
4. Object đang được giữ bởi monitor hoặc cấu trúc đồng bộ hóa/runtime.
5. VM internal roots, handles và các cấu trúc runtime khác.
6. Reference trong compiled code và metadata mà GC cần quét theo oop map.

Danh sách và cách phân loại chi tiết phụ thuộc JVM implementation, collector và phiên bản. JVM Specification không bắt buộc mọi implementation phải dùng đúng tên hoặc đúng cấu trúc GC root như HotSpot.

## 4. Nhóm root từ Java thread: stack, register và frame

Một Java thread có thể giữ reference đến object trong khi thực thi:

- Local variables của phương thức.
- Tham số phương thức.
- Operand stack của frame bytecode.
- Reference tạm thời mà interpreter hoặc JIT đang giữ.
- Trạng thái của frame đang hoạt động và các frame liên quan.

Ví dụ:

```java
void handleRequest() {
    Request request = new Request();
    User user = loadUser(request.userId());
    process(request, user);
}
```

Khi `handleRequest()` đang chạy, `request` và `user` có thể được giữ bởi frame của thread. GC cần biết vị trí reference đang sống để không thu hồi object còn được sử dụng.

### 4.1. Không phải mọi biến local trong mã nguồn đều là root suốt phương thức

Phạm vi cú pháp của biến không đồng nhất với thời gian sống thực tế của reference. Ví dụ:

```java
void example() {
    Object value = new Object();
    use(value);

    // Sau lần dùng cuối, value có thể không còn là reference sống.
    doOtherWork();
}
```

Sau lần sử dụng cuối cùng, compiler có thể xác định `value` không còn cần thiết, dù biến vẫn nằm trong phạm vi dấu ngoặc nhọn. JIT có thể bỏ reference khỏi trạng thái live tại một safepoint thích hợp. Vì vậy, không nên giả định object luôn sống đến cuối block hoặc cuối phương thức.

### 4.2. Register và oop map

Trong mã JIT, reference có thể nằm trong CPU register thay vì stack memory. Khi GC cần dừng hoặc phối hợp thread tại safepoint, compiler cung cấp metadata như **oop map** để JVM biết register/stack slot nào đang chứa object reference hợp lệ tại vị trí mã máy đó.

Oop map rất quan trọng: collector không thể xem mọi giá trị số trong register là địa chỉ object. Nó cần biết chính xác slot nào là reference để quét và, với collector di chuyển object, cập nhật reference khi cần.

## 5. Nhóm root từ thread đang hoạt động và trạng thái đồng bộ hóa

Các thread đang hoạt động là nguồn root quan trọng vì chúng giữ stack, frame, monitor và trạng thái thực thi. Một thread có thể giữ object qua:

- Local variable hoặc parameter còn sống.
- Object monitor mà thread đang sở hữu.
- Thread context class loader.
- `ThreadLocal` map.
- Task hoặc callback đang được thực thi.

Ví dụ về `ThreadLocal`:

```java
private static final ThreadLocal<RequestContext> CONTEXT =
        new ThreadLocal<>();

void handle(Request request) {
    CONTEXT.set(new RequestContext(request));
    try {
        processRequest();
    } finally {
        CONTEXT.remove();
    }
}
```

Đường giữ object có thể là:

```text
GC root của thread đang hoạt động
   -> Thread object / thread state
      -> ThreadLocalMap
         -> Entry
            -> RequestContext
```

Nếu thread pool giữ platform thread sống lâu và code quên gọi `remove()`, giá trị `ThreadLocal` có thể tiếp tục reachable qua thread đó sau khi request hoàn tất. Với virtual thread, mỗi tác vụ thường có thread riêng và kết thúc theo task, nhưng giá trị lớn vẫn tiêu thụ bộ nhớ trong suốt vòng đời virtual thread; không nên dùng ThreadLocal làm cache nặng không giới hạn.

Thread context class loader cũng có thể giữ class loader của ứng dụng/plugin. Nếu một thread sống lâu tiếp tục giữ context class loader cũ sau redeploy, các lớp và object liên quan có thể không được unload.

## 6. Nhóm root từ JNI và native code

Native code có thể cần giữ object Java qua nhiều lần gọi JNI. JVM cung cấp các loại JNI reference để quản lý vòng đời đó.

### 6.1. JNI local reference

Local reference thường chỉ hợp lệ trong phạm vi native method invocation hiện tại và thread tương ứng. JVM quản lý local reference để object không bị thu hồi khi native code còn dùng reference đó. Khi native frame kết thúc, các local reference thuộc frame được giải phóng theo quy tắc JNI.

Nếu native code tạo rất nhiều local reference trong một vòng lặp dài, cần quản lý local reference phù hợp, ví dụ dùng `DeleteLocalRef()` hoặc local frame APIs khi cần.

### 6.2. JNI global reference

Global reference giữ object sống cho đến khi native code gọi `DeleteGlobalRef()`. Quên xóa global reference là một nguyên nhân có thể làm object tồn tại lâu ngoài dự kiến.

Ví dụ C/JNI minh họa:

```c
// Giữ object qua nhiều native method invocation.
jobject globalRef = (*env)->NewGlobalRef(env, object);

// ... sử dụng globalRef trong thời gian cần thiết ...

(*env)->DeleteGlobalRef(env, globalRef);
```

Đoạn code là minh họa về vòng đời reference; mã thật phải xử lý lỗi, thread/JNIEnv đúng ngữ cảnh và quản lý đồng bộ khi chia sẻ global reference.

### 6.3. JNI weak global reference

Weak global reference không giữ object sống như global reference mạnh. JVM có thể xóa weak reference khi object không còn reachable theo các quy tắc weak-reference processing. Native code phải kiểm tra reference trước khi sử dụng và giải phóng nó bằng `DeleteWeakGlobalRef()` khi không cần nữa.

### 6.4. Con trỏ native thô không tự động là GC root

Không được giả định một địa chỉ object được lưu trong biến C/C++ bất kỳ sẽ tự động giữ object Java sống. Native code phải dùng JNI reference/handle hoặc API được JVM hỗ trợ để duy trì reachability đúng cách. Giữ raw pointer không được quản lý có thể dẫn đến use-after-free hoặc truy cập dữ liệu không còn hợp lệ, đặc biệt với collector có di chuyển object.

## 7. Nhóm root từ class, class loader và static state

Trường `static` thường là một nguồn giữ object sống:

```java
class ApplicationCache {
    static final Map<String, UserSession> SESSIONS = new HashMap<>();
}
```

Nếu `SESSIONS` giữ một `UserSession`, object đó có thể reachable qua class mirror và cấu trúc class/class loader mà JVM giữ. Một static cache không được dọn có thể khiến object tiếp tục sống ngay cả khi request đã kết thúc.

Đường tham chiếu khái quát:

```text
GC root / class-loader data
   -> ClassLoader hoặc Class mirror
      -> static field SESSIONS
         -> Map
            -> UserSession
```

Chi tiết triển khai static storage thay đổi theo JVM. Trong HotSpot, static field được gắn với class mirror (`java.lang.Class`) và các cấu trúc class loader data; cách collector xác định root có thể bao gồm các cấu trúc runtime liên quan.

### 7.1. Class loader có thể giữ cả một nhóm object

Class loader không chỉ liên quan đến metadata lớp. Nó còn có thể là một mắt xích trong đồ thị object:

- Class loader giữ các lớp đã định nghĩa.
- Class mirror giữ static field values.
- Static cache có thể giữ service, listener, callback hoặc object nghiệp vụ.
- Thread hoặc registry toàn cục có thể giữ class loader.

Nếu một plugin class loader vẫn reachable từ root, các lớp do loader định nghĩa và các object mà chúng giữ có thể tiếp tục sống. Đây là một nguyên nhân phổ biến của class-loader leak sau redeploy.

## 8. Nhóm root từ VM nội bộ, handle và runtime structures

Ngoài reference mà ứng dụng nhìn thấy, JVM có nhiều cấu trúc nội bộ cần giữ object sống trong quá trình thực thi. Ví dụ:

- VM handles dùng trong interpreter, runtime stub hoặc native transition.
- Reference tạm thời trong quá trình xử lý exception, reflection hoặc class loading.
- Object được giữ bởi monitor/monitor subsystem.
- Reference trong cấu trúc runtime của collector hoặc JVM service.
- Một số object mà compiled code giữ trực tiếp hoặc gián tiếp.

Những root này thường không được ứng dụng quản lý trực tiếp. Tuy nhiên, khi heap dump hiển thị một đường giữ object có nhãn như `JNI Global`, `System Class`, `Thread`, `Monitor Used` hoặc loại root nội bộ khác, cần diễn giải theo JVM/tool đang dùng.

Không nên hard-code tên nhóm GC root từ một công cụ phân tích heap vào logic ứng dụng. Tên nhãn có thể khác giữa Eclipse MAT, VisualVM, JProfiler, YourKit và phiên bản HotSpot.

## 9. Compiled code, code cache và reference đang được JIT sử dụng

JIT biên dịch bytecode thành mã máy. Compiled code có thể chứa hằng số hoặc metadata liên quan đến object/class, và cần cung cấp oop map để collector xác định reference đang sống trong register hoặc stack frame.

Khi GC xảy ra:

- JVM phối hợp thread tại safepoint hoặc dùng giao thức phù hợp với collector.
- Oop map cho biết vị trí reference trong compiled frame.
- Collector quét các reference root và cập nhật chúng nếu object được di chuyển.
- Runtime giữ tính nhất quán giữa compiled code, frame và object graph.

Code cache không nên được hiểu là một vùng mà mọi byte trong đó đều là GC root. Chỉ những reference/metadata mà runtime nhận diện và quản lý theo quy tắc cụ thể mới tham gia root scanning. Phân loại chi tiết là implementation-specific.

## 10. Các mức reachability và loại Java reference

Trong Java, reachability có nhiều mức. Chúng ảnh hưởng đến cách object được giữ lại và thời điểm reference có thể bị xóa.

| Loại reachability/reference | Ý nghĩa khái quát | Hành vi khi GC xử lý |
|---|---|---|
| Strongly reachable | Có đường đi từ root qua các strong reference thông thường | Không được thu hồi như object unreachable |
| Softly reachable | Không strongly reachable nhưng có thể đi tới qua `SoftReference` | JVM có thể giữ hoặc xóa soft reference tùy áp lực bộ nhớ và chính sách |
| Weakly reachable | Không strongly/softly reachable và có thể đi tới qua weak reference | Weak reference được xử lý/xóa theo quy tắc weak-reference processing |
| Phantom reachable | Đã không còn strongly/softly/weakly reachable và được phantom reference theo dõi | Có thể được enqueue để hỗ trợ cleanup sau khi object đạt trạng thái phantom reachable |
| Unreachable | Không còn đường đi từ roots theo các quy tắc reachability liên quan | Có thể được thu hồi khi GC xử lý phù hợp |

### 10.1. Strong reference

Mọi phép gán reference thông thường đều tạo strong reference:

```java
User user = new User();
cache.put("current", user);
```

Nếu `cache` còn reachable từ root và entry vẫn tồn tại, `user` cũng reachable. Đặt biến local `user = null` không làm object mất reachability nếu `cache` vẫn giữ reference.

### 10.2. SoftReference

`SoftReference` cho phép GC cân nhắc giữ object cho đến khi có áp lực bộ nhớ. Đây không phải cam kết cache sẽ được giữ đến một thời điểm cụ thể. Ứng dụng không nên dựa vào soft reference để bảo đảm cache hit hoặc kiểm soát chính xác footprint.

```java
SoftReference<byte[]> reference =
        new SoftReference<>(new byte[1024 * 1024]);

byte[] value = reference.get();
if (value == null) {
    value = reloadData();
}
```

Code phải luôn chấp nhận `get()` trả về `null`. Với cache production, thường nên dùng cache có giới hạn dung lượng/TTL và chính sách eviction rõ ràng.

### 10.3. WeakReference

Weak reference không giữ object sống. Khi object chỉ còn weakly reachable, GC có thể xóa weak reference và enqueue `Reference` vào `ReferenceQueue` nếu được đăng ký.

```java
ReferenceQueue<Metadata> queue = new ReferenceQueue<>();
WeakReference<Metadata> ref =
        new WeakReference<>(new Metadata(), queue);

Metadata value = ref.get();
if (value == null) {
    // Object đã không còn được giữ bởi strong/soft path.
}
```

Trong ví dụ này, nếu không có strong reference nào khác giữ `Metadata`, object có thể được thu hồi. Không nên dùng weak reference để giữ một object mà code cần chắc chắn tồn tại.

### 10.4. PhantomReference và cleanup

`PhantomReference` cho phép theo dõi thời điểm object đã đi đến phantom-reachable state. `get()` của phantom reference luôn trả về `null`; ứng dụng dùng `ReferenceQueue` để biết reference đã được enqueue và thực hiện cleanup theo thiết kế.

Với tài nguyên native, `Cleaner` có thể hỗ trợ cleanup dự phòng. Nhưng cleanup không xác định thời điểm và không thay thế việc đóng tài nguyên rõ ràng bằng `close()` hoặc try-with-resources.

### 10.5. Finalization

Finalization từng cho phép object có `finalize()` được xử lý đặc biệt trước khi thu hồi, và object có thể tự phục hồi bằng cách công bố `this` ra một root. Cơ chế này không xác định thời điểm, có thể gây trì hoãn GC và đã bị deprecated để loại bỏ. Không nên thiết kế vòng đời tài nguyên mới dựa trên finalizer.

## 11. Những đường giữ object thường gây memory leak

Memory leak trong Java thường không phải do object không được GC, mà do object vẫn reachable qua một đường tham chiếu mà ứng dụng không còn cần.

### 11.1. Static collection không được dọn

```java
class SessionRegistry {
    static final Map<String, Session> SESSIONS = new HashMap<>();

    static void register(String id, Session session) {
        SESSIONS.put(id, session);
    }
}
```

Nếu không xóa session khi người dùng đăng xuất hoặc hết hạn, map tĩnh có thể giữ session và toàn bộ object graph mà session tham chiếu.

### 11.2. ThreadLocal trên thread pool sống lâu

Thread pool tái sử dụng platform thread. Giá trị ThreadLocal có thể còn được giữ qua nhiều task nếu không xóa đúng cách:

```java
private static final ThreadLocal<byte[]> BUFFER = new ThreadLocal<>();

void process() {
    try {
        BUFFER.set(new byte[8 * 1024 * 1024]);
        doWork();
    } finally {
        BUFFER.remove();
    }
}
```

Không gọi `remove()` đúng lúc có thể khiến buffer lớn tiếp tục reachable qua thread lâu sống. Trong ThreadLocalMap, key là weak reference, nhưng value không tự động yếu theo key; entry stale có thể giữ value cho đến khi map được dọn.

### 11.3. Listener, callback và scheduler chưa hủy

Một registry toàn cục giữ listener có thể giữ cả component, context và class loader của ứng dụng đã kết thúc. Khi đăng ký listener, timer hoặc callback, hãy có đường unregister/cancel tương ứng.

### 11.4. Class loader cũ sau redeploy

Một thread sống lâu giữ context class loader cũ; một static registry giữ class hoặc proxy; hoặc JNI global reference giữ object từ ứng dụng đã undeploy. Những đường này có thể ngăn class loader và metadata được unload.

### 11.5. Queue không giới hạn

Queue giữ mọi task đã submit nhưng chưa xử lý. Nếu tốc độ producer cao hơn consumer trong thời gian dài, queue trở thành đường giữ mạnh đến payload và object graph của task. Đây có thể là retention do backpressure thiếu, không phải lỗi GC.

## 12. Phân biệt object đang sống với object chiếm retained heap lớn

Một object reachable chưa chắc là nguyên nhân chính của memory pressure. Điều quan trọng là nó giữ lại bao nhiêu object khác.

- **Shallow size:** kích thước bản thân object, không tính object được nó tham chiếu.
- **Retained size:** lượng bộ nhớ có thể được giải phóng nếu object đó và các object chỉ còn được giữ thông qua nó không còn reachable.
- **Dominator:** object A dominator object B nếu mọi đường đi từ GC roots đến B đều phải đi qua A.

Ví dụ, một `HashMap` có shallow size nhỏ nhưng có thể giữ hàng triệu entry và payload, dẫn đến retained size rất lớn. Khi phân tích memory leak, retained size và dominator tree thường hữu ích hơn chỉ sắp xếp theo shallow size.

## 13. Tìm GC root path bằng heap dump

Heap dump giúp xem object đang tồn tại tại thời điểm chụp và các đường reference giữ chúng.

### 13.1. Tạo heap dump bằng `jcmd`

```bash
jcmd -l
jcmd 24680 GC.heap_dump /tmp/app-heap.hprof
```

Thay `24680` bằng PID thực tế. Heap dump có thể gây pause, tốn dung lượng và tạo tải I/O đáng kể. Chọn thời điểm thu thập phù hợp và bảo vệ file vì heap dump có thể chứa dữ liệu nhạy cảm của người dùng.

### 13.2. Dùng Eclipse MAT

Trong Eclipse Memory Analyzer Tool (MAT):

1. Mở file `.hprof`.
2. Xem Histogram để tìm class có số instance hoặc tổng shallow size lớn.
3. Chọn một object đáng ngờ và dùng **Path to GC Roots**.
4. Loại trừ weak/soft reference trong truy vấn khi cần tìm đường giữ mạnh.
5. Mở Dominator Tree để xem object nào giữ retained heap lớn.
6. Đi theo đường root về Thread, static field, JNI global reference, class loader hoặc cấu trúc runtime.

Khi đọc path, hỏi: “Đường giữ này còn cần thiết theo vòng đời nghiệp vụ không?” Một đường root hợp lệ về mặt JVM vẫn có thể là leak về mặt ứng dụng nếu cache, listener hoặc task không được giải phóng.

### 13.3. Histogram không thay thế root path

Có thể lấy histogram trực tiếp:

```bash
jcmd 24680 GC.class_histogram
```

Histogram cho biết class nào có nhiều instance hoặc chiếm shallow bytes lớn. Nó không giải thích object được giữ bởi root nào. Để tìm nguyên nhân retention, cần heap dump và phân tích đường đi từ GC roots.

## 14. Đọc GC log và root scanning

Trên JDK 9 trở lên, unified logging cho phép xem các pha GC:

```bash
java -Xlog:gc*,gc+phases=debug:file=gc.log:time,uptime,level,tags -jar app.jar
```

Log có thể cho biết thời gian các pha root scanning hoặc xử lý reference theo collector và mức log. Tên pha, tag và độ chi tiết khác nhau giữa G1, ZGC, Shenandoah và các collector khác. Không nên giả định mọi collector đều có cùng một dòng log “scan roots”.

GC log giúp trả lời:

- Có bao nhiêu thời gian dành cho pha root scanning hoặc các pha liên quan?
- Sự kiện GC nào có pause và pause kéo dài bao lâu?
- Heap occupancy trước/sau GC thay đổi ra sao?
- Có dấu hiệu reference processing hoặc class unloading đáng chú ý không?

GC log không nhất thiết cho biết chính xác object nào được giữ bởi root nào. Để xác định root path cụ thể, hãy dùng heap dump analyzer.

## 15. Quy trình điều tra khi object không được thu hồi

1. **Xác nhận hiện tượng:** xem heap usage sau GC, allocation rate và xu hướng tăng qua nhiều chu kỳ.
2. **Lấy histogram:** tìm class có số lượng/size tăng bất thường.
3. **Chụp heap dump:** chọn thời điểm phù hợp và bảo vệ dữ liệu dump.
4. **Tìm root path:** dùng MAT hoặc profiler để tìm đường strong reference từ GC roots đến object.
5. **Đánh giá vòng đời:** xác định root có hợp lệ và còn cần giữ object hay không.
6. **Kiểm tra retained size/dominator:** tìm object cha hoặc registry đang giữ nhiều dữ liệu nhất.
7. **Kiểm tra nhóm root:** thread stack/ThreadLocal, static cache, class loader, JNI global ref, monitor hoặc VM handle.
8. **Sửa đường giữ:** remove ThreadLocal, unregister listener, clear cache, cancel task, close resource hoặc xóa JNI global reference đúng lúc.
9. **Tái hiện và đo lại:** so sánh heap histogram, retained heap và GC behavior sau thay đổi.

Đừng chỉ tăng `-Xmx` khi object vẫn được giữ bởi một root không còn cần thiết. Tăng heap có thể trì hoãn OOME nhưng không sửa nguyên nhân retention.

## 16. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Object hết scope là được GC ngay | GC dựa trên reachability thực tế, không dựa riêng vào dấu ngoặc nhọn |
| Chu trình object giữ nhau thì không thể thu hồi | Nếu chu trình không có đường từ root, tracing GC có thể thu hồi cả chu trình |
| Object unreachable được thu hồi tức thì | Nó chỉ đủ điều kiện; thời điểm thu hồi do collector quyết định |
| Mọi biến local đều là root đến cuối phương thức | Compiler có thể xác định reference không còn live sau lần sử dụng cuối |
| Mọi số trong register đều là object reference | Oop map xác định chính xác vị trí chứa reference trong compiled frame |
| Raw native pointer luôn giữ object Java sống | Native code cần JNI reference/handle được quản lý đúng cách |
| WeakReference bảo đảm object còn tồn tại đến khi gọi `get()` | Object có thể bị GC xóa weak reference bất cứ lúc nào theo quy tắc |
| Static field luôn là root độc lập | Static value được giữ qua class/class mirror/class-loader runtime structures |
| ThreadLocal key yếu nên value cũng tự yếu | Value có thể còn được giữ bởi ThreadLocalMap của thread lâu sống |
| Histogram cho biết ai giữ object | Histogram chỉ thống kê lớp và số lượng/size; cần root path để tìm nguồn giữ |
| Mọi GC root có cùng danh sách trên mọi JVM | Nhóm root và nhãn chi tiết phụ thuộc implementation/collector/tool |

## 17. Tự kiểm tra kiến thức

1. Reachability graph biểu diễn object và reference như thế nào?
2. GC root khác object thông thường trong heap ở điểm nào?
3. Vì sao chu trình reference không có đường từ root vẫn có thể được thu hồi?
4. Phân biệt thời gian sống theo scope của biến với liveness mà compiler xác định.
5. Oop map giúp collector tìm reference trong register và compiled frame như thế nào?
6. Nêu các nhóm GC root thường gặp trong HotSpot.
7. JNI local, global và weak global reference khác nhau như thế nào?
8. Vì sao static cache hoặc ThreadLocal có thể gây memory leak?
9. Class loader và context class loader có thể giữ object graph ra sao?
10. Strong, soft, weak và phantom reachability khác nhau thế nào?
11. Shallow size, retained size và dominator có ý nghĩa gì khi phân tích heap?
12. Vì sao histogram chưa đủ để kết luận nguyên nhân object không được thu hồi?

## 18. Ghi nhớ

GC xác định object còn sống bằng cách lần theo reference từ các GC roots. Roots thường đến từ thread stack/register, JNI references, class/static state, monitor, VM handles và compiled runtime state; danh sách cụ thể phụ thuộc JVM và collector. Object không có đường đi từ root có thể được thu hồi, kể cả khi nó nằm trong một chu trình reference. Khi object tồn tại lâu ngoài dự kiến, hãy tìm root path và retained size bằng heap dump analyzer, rồi kiểm tra ThreadLocal, static cache, listener, task, class loader và JNI global reference. Histogram và GC log hỗ trợ định hướng, nhưng root path mới chỉ ra cấu trúc đang giữ object.
