# Đồ thị tham chiếu, đối tượng không còn truy cập và chu trình tham chiếu

Garbage Collector (GC) cần xác định object nào còn có thể được chương trình sử dụng và object nào không còn cần thiết. JVM không thể chỉ đếm số biến đang trỏ tới một object: một object có thể được truy cập gián tiếp qua nhiều object khác, có thể nằm trong một chu trình tham chiếu, hoặc vẫn được giữ bởi static field, thread, cache hay native code.

Để hiểu quyết định thu hồi bộ nhớ, hãy xem heap như một **đồ thị tham chiếu**. Mỗi object là một nút; mỗi field hoặc phần tử chứa object reference là một cạnh có hướng. GC bắt đầu từ một tập điểm gốc gọi là **GC roots**, lần theo các tham chiếu có ý nghĩa sống còn, rồi xác định những object không thể đạt tới từ các root đó.

Một chu trình tham chiếu không tự làm object sống mãi. Nếu không có đường đi từ GC roots tới chu trình, các object trong chu trình vẫn có thể được thu hồi. Ngược lại, chỉ một đường tham chiếu còn tồn tại từ root cũng có thể giữ lại cả một nhóm object lớn dù ứng dụng không còn cần chúng về mặt nghiệp vụ.

Bài học thuộc chương **Nền tảng GC** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Mô hình hóa object và reference thành đồ thị có hướng.
- Giải thích GC roots và khả năng truy cập bắc cầu.
- Phân biệt object còn reachable với object đã unreachable.
- Hiểu vì sao chu trình tham chiếu không gây rò rỉ nếu không còn đường tới từ root.
- Phân biệt tracing GC với reference counting ở mức khái niệm.
- Giải thích strong, soft, weak và phantom references.
- Nhận diện các đường giữ object ngoài ý muốn như static cache, ThreadLocal, listener và executor queue.
- Phân biệt shallow heap, retained heap và đường đi tới GC roots.
- Dùng class histogram, heap dump, JFR và công cụ phân tích heap để điều tra object retention.

## 1. Heap là một đồ thị object

Trong Java, biến kiểu tham chiếu không chứa toàn bộ object. Nó chứa một reference dùng để truy cập object. Một object có thể chứa nhiều reference khác trong field, array hoặc cấu trúc collection.

Ví dụ:

~~~java
class Employee {
    String name;
    Department department;
}

class Department {
    Employee manager;
    List<Employee> members;
}
~~~

Một Employee tham chiếu tới String và Department. Department có thể tham chiếu ngược tới Employee manager và giữ một danh sách thành viên. Từ các object này có thể hình thành một đồ thị có nhiều nhánh và chu trình.

### Nút và cạnh

- **Nút (node):** một object hoặc một cấu trúc runtime có thể giữ reference.
- **Cạnh (edge):** một reference từ object này tới object khác.
- **Đường đi (path):** chuỗi cạnh nối từ một nút tới nút khác.
- **GC root:** điểm bắt đầu mà GC dùng để xác định object nào còn có thể được sử dụng.

Ví dụ:

~~~text
GC Root
   |
   v
  App
   |
   v
 Employee
   |       \
   v        v
 String   Department
              |
              v
           Employee
~~~

Đồ thị thực tế có thể phức tạp hơn nhiều. Một object có thể được tham chiếu bởi hàng nghìn object khác; một collection có thể giữ cả một cây object; nhiều đường khác nhau có thể dẫn tới cùng một object.

### Reference là cạnh có hướng

Nếu object A có field trỏ tới B, ta có cạnh A → B. Điều này không tự tạo cạnh B → A.

~~~java
class Node {
    Node next;
}

Node first = new Node();
Node second = new Node();

first.next = second;
~~~

Trong ví dụ, first trỏ tới object thứ nhất và object thứ nhất trỏ tới object thứ hai. Object thứ hai không tự động trỏ ngược về object thứ nhất.

Việc phân biệt hướng rất quan trọng khi lần theo đường giữ object. Muốn biết vì sao B còn sống, hãy tìm đường từ một GC root tới B theo chiều tham chiếu.

## 2. GC roots là gì?

GC roots là tập các điểm tham chiếu mà collector xem là nguồn gốc của khả năng truy cập object. Chi tiết tập root phụ thuộc JVM, collector và trạng thái runtime, nhưng các nhóm thường gặp gồm:

- Reference đang hoạt động trong stack frame của thread.
- Object hoặc reference được giữ trong register/runtime frame tại thời điểm GC.
- Static field của class còn sống.
- JNI global reference do native code giữ.
- Một số cấu trúc nội bộ của JVM như thread, monitor hoặc class loader đang hoạt động.
- Các root đặc thù khác do implementation quản lý.

GC không bắt đầu từ mọi biến trong mã nguồn. Nó bắt đầu từ trạng thái runtime mà JVM xác định còn sống tại điểm thu thập.

### Stack local có thể giữ object

~~~java
void process() {
    byte[] buffer = new byte[10_000_000];
    doSomething(buffer);
}
~~~

Trong khi buffer còn cần thiết cho phần thực thi tiếp theo, reference tới array có thể giữ array reachable. Sau khi giá trị không còn được sử dụng, JVM có thể xem reference đó là dead dù method chưa kết thúc. Phạm vi biến trong mã nguồn không nhất thiết bằng chính xác thời gian object được giữ sống.

### Static field có thể giữ object lâu dài

~~~java
class GlobalCache {
    static final Map<String, byte[]> CACHE = new HashMap<>();
}
~~~

Class còn sống và static field giữ map. Map lại giữ các key và value. Nếu ứng dụng không xóa entry, cả object graph phía sau có thể vẫn reachable trong suốt vòng đời class hoặc class loader.

### Thread có thể giữ object qua stack và ThreadLocal

Một thread đang chạy có thể giữ object qua local variable, task, context hoặc ThreadLocalMap. Nếu thread pool tái sử dụng worker lâu dài, ThreadLocal không được remove có thể giữ dữ liệu của request trước đó.

### JNI reference

Native code có thể giữ Java object thông qua JNI global reference. Nếu native code quên xóa global reference, object có thể vẫn reachable dù Java code không còn giữ reference trực tiếp.

Đây là một lý do điều tra memory retention trong ứng dụng có JNI cần xem cả phía Java và native.

## 3. Reachability là khả năng đi tới từ GC roots

Một object được xem là reachable nếu có một đường tham chiếu hợp lệ từ một GC root tới object đó, theo các quy tắc reachability của Java và reference processing.

Ví dụ:

~~~text
GC Root
   |
   v
 Cache
   |
   v
 Entry
   |
   v
 Payload
   |
   v
 byte[]
~~~

Nếu root còn sống và các cạnh tham chiếu đều là tham chiếu mạnh thông thường, toàn bộ đường đi giữ các object phía sau reachable.

### Reachability có tính bắc cầu

Nếu root tới A, A tới B và B tới C, thì C cũng có thể được truy cập thông qua root:

~~~text
Root → A → B → C
~~~

Không cần có biến local trỏ trực tiếp tới C. Chỉ cần một đường tham chiếu gián tiếp còn tồn tại.

### Nhiều đường có thể cùng giữ một object

~~~text
         Root A
           |
           v
          Cache
           |
           v
          Item
           ^
           |
         Root B
~~~

Nếu một trong các đường từ root còn tồn tại, Item vẫn reachable. Xóa một reference không có nghĩa object sẽ được thu hồi nếu còn đường khác.

### Không reachable không đồng nghĩa đã được thu hồi ngay

Khi object không còn reachable theo quy tắc GC, nó trở thành ứng viên thu hồi. Điều đó không có nghĩa bộ nhớ được giải phóng ngay tại thời điểm reference cuối cùng biến mất.

GC chạy khi JVM quyết định cần hoặc có lợi để thu thập. Object có thể tồn tại thêm một khoảng thời gian trước khi collector xử lý. Java không cung cấp thời điểm thu hồi chính xác cho từng object.

Không dùng System.gc() để xây logic vòng đời. System.gc() chỉ là yêu cầu gợi ý cho JVM; JVM có thể bỏ qua hoặc xử lý theo cấu hình.

## 4. Đồ thị reachable và unreachable

~~~text
             GC Roots
                 |
                 v
               App
                 |
                 v
              Cache
                 |
                 v
              Object A
                 |
                 v
              Object B


       Object X ───────> Object Y
           ^                 |
           |                 |
           └─────────────────┘

       Object P ───────> Object Q
~~~

- App, Cache, A và B có đường đi từ GC roots nên reachable.
- X và Y chỉ tham chiếu lẫn nhau, không có đường từ root nên unreachable.
- P trỏ tới Q nhưng cả hai không có đường từ root, nên cả hai cũng unreachable.

GC có thể thu hồi các object unreachable, kể cả khi chúng còn reference tới nhau.

### Vì sao xóa reference gốc có thể làm cả nhóm unreachable?

~~~java
class Node {
    Node next;
}

Node a = new Node();
Node b = new Node();

a.next = b;
b.next = a;

a = null;
b = null;
~~~

Sau khi hai local reference không còn trỏ tới các node, chu trình chỉ còn các cạnh nội bộ:

~~~text
Node A ─────> Node B
  ^              |
  |              |
  └──────────────┘

Không có đường từ GC roots
~~~

Hai object không thể được chương trình truy cập qua một root, nên chu trình không ngăn tracing GC thu hồi chúng.

Trong mã thực tế, phải bảo đảm không còn reference khác tới A hoặc B, chẳng hạn static field, collection, thread stack hoặc native reference. Gán null cho hai biến chỉ minh họa việc loại bỏ hai đường cụ thể.

## 5. Chu trình tham chiếu không tự gây memory leak

Một chu trình xuất hiện khi object tham chiếu trực tiếp hoặc gián tiếp trở lại object ban đầu.

Ví dụ:

~~~java
class Person {
    Person friend;
}

Person alice = new Person();
Person bob = new Person();

alice.friend = bob;
bob.friend = alice;
~~~

Đồ thị:

~~~text
Alice ─────> Bob
  ^           |
  |           |
  └───────────┘
~~~

Nếu Alice và Bob không còn reachable từ GC roots, cả hai có thể được thu hồi.

### Vì sao reference counting gặp khó với chu trình?

Một thuật toán reference counting đơn giản theo dõi số tham chiếu tới mỗi object. Với Alice và Bob:

- Alice có một reference từ Bob.
- Bob có một reference từ Alice.

Ngay cả khi không có reference từ bên ngoài, số tham chiếu nội bộ vẫn khác 0. Một reference counter đơn giản không thể kết luận hai object này có thể được thu hồi chỉ bằng việc đếm số reference.

### Tracing GC giải quyết bằng cách đi từ root

Tracing collector đánh dấu object reachable bằng cách bắt đầu từ GC roots và duyệt đồ thị. Object không được đánh dấu sau quá trình duyệt có thể được thu hồi.

~~~text
GC Roots
   |
   v
Mark reachable objects
   |
   v
Traverse their references
   |
   v
Finish marking
   |
   v
Unmarked objects are candidates for reclamation
~~~

Thuật toán thực tế của JVM có thể dùng nhiều kỹ thuật như generational collection, region-based collection, concurrent marking, evacuation hoặc compaction. Nhưng nguyên tắc nền tảng vẫn là xác định object sống dựa trên khả năng truy cập, không dựa trên việc object có chu trình hay không.

### Chu trình reachable vẫn sống

Nếu một root trỏ tới Alice, chu trình Alice ↔ Bob vẫn reachable:

~~~text
GC Root → Alice → Bob
              ^      |
              |______|
~~~

GC phải giữ cả hai object vì chương trình có thể đi từ root tới chúng. Chu trình không phải nguyên nhân khiến object sống; đường đi từ root mới là yếu tố quyết định.

## 6. Phân biệt unreachable object và memory leak

Một object unreachable có thể được thu hồi. Memory leak trong Java thường xuất hiện khi object vẫn reachable nhưng không còn cần thiết về mặt nghiệp vụ.

Ví dụ:

~~~java
class RequestRegistry {
    static final List<Object> HISTORY = new ArrayList<>();

    static void record(Object request) {
        HISTORY.add(request);
    }
}
~~~

Nếu HISTORY tiếp tục tăng mà không có chính sách giới hạn hoặc xóa, mọi request object được thêm vào vẫn reachable qua static field.

Ứng dụng không còn cần các request cũ, nhưng GC không thể tự biết điều đó. Từ góc nhìn reachability, chúng vẫn đang được chương trình giữ lại.

### Memory leak là vấn đề ownership và lifecycle

Một số nguồn giữ object ngoài ý muốn:

- Static map/list không có giới hạn.
- Cache không có eviction policy.
- Listener đã đăng ký nhưng không được unregister.
- Callback giữ closure tham chiếu tới object lớn.
- ThreadLocal không được remove trên worker tái sử dụng.
- Executor queue giữ task chưa chạy hoặc task bị giữ mãi.
- Class loader cũ còn được thread hoặc registry tham chiếu.
- JNI global reference không được release.

GC chỉ có thể thu hồi object khi không còn đường giữ hợp lệ. Để sửa leak, thường phải sửa nơi sở hữu reference hoặc vòng đời thành phần.

### Một object nhỏ có thể giữ cả graph lớn

~~~text
GC Root
   |
   v
Static Registry
   |
   v
Listener
   |
   v
Request Context
   |
   +------> Large DTO
   |
   +------> byte[] payload
   |
   +------> Parsed Document
~~~

Listener có thể chỉ chiếm vài chục byte, nhưng nó giữ cả request context và các payload lớn. Khi phân tích heap, hãy xem retained heap và đường tới GC roots thay vì chỉ nhìn shallow size của object đầu tiên.

## 7. Strong, soft, weak và phantom references

Java có các loại reference khác nhau để biểu đạt mức độ reachability và hỗ trợ xử lý tài nguyên.

### Strong reference

Reference thông thường trong Java là strong reference:

~~~java
Object value = new Object();
~~~

Nếu object reachable qua strong references từ GC roots, nó được xem là strongly reachable. GC không thu hồi object đó chỉ vì heap đang chịu áp lực.

Hầu hết field, local variable và phần tử collection thông thường là strong reference.

### SoftReference

SoftReference cho phép object được giữ mềm hơn strong reference. Một object chỉ còn reachable thông qua soft reference có thể được collector xóa khi cần bộ nhớ.

~~~java
SoftReference<byte[]> cached =
        new SoftReference<>(new byte[1_000_000]);

byte[] value = cached.get();
~~~

Nếu get() trả về object, local variable value tạo một strong reference trong khoảng sử dụng của nó. Nếu collector đã clear soft reference, get() trả về null.

SoftReference không bảo đảm object sẽ tồn tại đến một thời điểm cụ thể. Quyết định xóa phụ thuộc collector và áp lực bộ nhớ; không nên dùng SoftReference làm cache có chính sách eviction hoặc hit ratio cần dự đoán chính xác.

Trong ứng dụng hiện đại, cache có kích thước và eviction policy rõ ràng thường dễ kiểm soát hơn việc dựa vào SoftReference.

### WeakReference

WeakReference không giữ referent sống nếu nó chỉ còn weakly reachable:

~~~java
Object referent = new Object();
WeakReference<Object> reference = new WeakReference<>(referent);

Object value = reference.get();
if (value != null) {
    System.out.println(value);
}
~~~

Khi object không còn strong hoặc soft reachability và chỉ còn được tham chiếu yếu, GC có thể clear weak reference trong quá trình xử lý reference. Sau khi bị clear, get() trả về null.

WeakReference hữu ích cho một số registry, metadata hoặc cache không được phép giữ object sống. Nhưng nó không thay thế lifecycle rõ ràng cho listener hoặc resource.

### PhantomReference

PhantomReference hỗ trợ theo dõi thời điểm object đã tới phantom reachability để phối hợp cleanup bên ngoài cơ chế finalization thông thường.

~~~java
ReferenceQueue<ResourceOwner> queue =
        new ReferenceQueue<>();

PhantomReference<ResourceOwner> phantom =
        new PhantomReference<>(owner, queue);
~~~

PhantomReference.get() luôn trả về null; không dùng nó để lấy lại referent. Khi reference được enqueue theo quy trình phantom reachability, ứng dụng có thể xử lý sự kiện trong ReferenceQueue.

Cleaner của Java dùng cơ chế dựa trên phantom reachability để thực hiện cleanup khi object không còn được sử dụng, nhưng Cleaner không bảo đảm cleanup xảy ra ngay hoặc trước khi process bị terminate. Với tài nguyên cần đóng đúng lúc, ưu tiên try-with-resources hoặc close() tường minh.

### So sánh các loại reference

| Loại | Có giữ object sống như strong reference? | get() | Mục đích thường gặp |
|---|---|---|---|
| Strong | Có | Trả object | Ownership và sử dụng thông thường |
| Soft | Có thể giữ cho tới khi collector quyết định clear | Object hoặc null | Một số cache nhạy với memory pressure |
| Weak | Không ngăn object bị thu hồi khi chỉ còn weakly reachable | Object hoặc null | Registry/cache không sở hữu object |
| Phantom | Không cho phép lấy lại referent | Luôn null | Theo dõi phantom reachability và cleanup |

Reference processing có các quy tắc cụ thể trong Java. Không nên xem soft, weak và phantom như các mức ưu tiên có thể tùy ý thay thế nhau.

## 8. ReferenceQueue và xử lý reference đã bị clear

ReferenceQueue cho phép ứng dụng nhận thông báo khi một Reference object được collector enqueue sau khi referent đạt trạng thái reachability tương ứng.

Ví dụ với WeakReference:

~~~java
ReferenceQueue<Payload> queue = new ReferenceQueue<>();

Payload payload = new Payload();
WeakReference<Payload> weak =
        new WeakReference<>(payload, queue);

payload = null;

// Sau khi GC xử lý weakly reachable referent,
// weak reference có thể được enqueue.
Reference<? extends Payload> cleared = queue.poll();
~~~

Đoạn ví dụ minh họa luồng ý tưởng; không nên chạy queue.remove() trong một test không có timeout rồi giả định GC sẽ xảy ra ngay. poll() trả về null nếu chưa có reference nào được enqueue; cũng có thể dùng remove(timeout) để tránh chờ vô hạn.

### Reference object phải được giữ nếu muốn xử lý queue

Nếu ứng dụng cần biết reference nào đã bị clear, hãy giữ Reference object trong một cấu trúc quản lý cho tới khi nhận được nó từ queue.

Ví dụ, một registry có thể lưu các WeakReference cùng metadata. Khi reference được enqueue, worker dọn entry tương ứng khỏi registry.

### get() có thể trả null

Sau khi referent đã bị clear, get() trả null. Code phải xử lý trường hợp này:

~~~java
Object value = weak.get();

if (value != null) {
    System.out.println(value);
} else {
    removeStaleEntry();
}
~~~

Nếu cần sử dụng object trong một đoạn xử lý, hãy lấy referent một lần vào local strong reference và dùng local đó. Không gọi get() nhiều lần rồi giả định kết quả vẫn khác null.

## 9. WeakHashMap và bẫy reference ngược

WeakHashMap giữ key bằng weak reference, còn value được giữ mạnh. Điều này có thể hữu ích cho metadata gắn với vòng đời của key.

~~~java
Map<Key, Metadata> metadata =
        new WeakHashMap<>();
~~~

Khi key không còn reachable từ nơi khác, entry có thể được loại bỏ trong quá trình xử lý weak reference và dọn map.

Nhưng có một bẫy: nếu value giữ strong reference ngược tới key, key vẫn reachable thông qua map → value → key.

~~~text
GC Root
   |
   v
WeakHashMap
   |
   v
Entry
   | weak key
   v
  Key <──────────────┐
                     |
   | strong value    |
   v                 |
  Value ─────────────┘
~~~

Trong sơ đồ, map giữ Value mạnh và Value giữ Key mạnh. Vì thế Key không còn chỉ được giữ yếu; nó vẫn có đường strong reference từ root.

Ví dụ:

~~~java
class Key {
}

class Metadata {
    final Key owner;

    Metadata(Key owner) {
        this.owner = owner;
    }
}

Map<Key, Metadata> map = new WeakHashMap<>();

Key key = new Key();
map.put(key, new Metadata(key));

key = null;
~~~

Dù local key đã null, map giữ Metadata mạnh và Metadata giữ Key mạnh. Entry không thể biến mất chỉ nhờ weak key.

Khi dùng WeakHashMap, hãy kiểm tra toàn bộ object graph của value và callback, không chỉ kiểu tham chiếu của key.

## 10. Static cache, listener và ThreadLocal có thể giữ object ra sao?

### Static cache

~~~java
class ImageCache {
    static final Map<String, byte[]> CACHE = new HashMap<>();
}
~~~

Static field giữ map. Map giữ byte arrays. Nếu không giới hạn số entry hoặc kích thước, cache có thể tăng liên tục.

Cách xử lý:

- Đặt maximum size hoặc weight.
- Có eviction policy.
- Xác định thời gian sống của entry.
- Xóa entry khi dữ liệu không còn cần.
- Đo retained heap sau khi workload hoàn tất.

### Listener không unregister

~~~java
eventBus.register(listener);
~~~

Nếu eventBus sống lâu và giữ listener mạnh, listener cùng object graph của nó vẫn reachable. Khi component bị hủy, cần unregister:

~~~java
eventBus.unregister(listener);
~~~

Đăng ký listener là tạo một cạnh tham chiếu mới. Hủy đăng ký là loại bỏ cạnh đó nếu không còn owner khác.

### ThreadLocal trên thread pool

~~~java
private static final ThreadLocal<byte[]> CONTEXT =
        new ThreadLocal<>();

void handleRequest() {
    CONTEXT.set(loadRequestData());

    try {
        process();
    } finally {
        CONTEXT.remove();
    }
}
~~~

Thread pool giữ worker thread lâu dài. Worker có ThreadLocalMap, map giữ value. Nếu không remove, dữ liệu request cũ có thể còn sống sau khi request hoàn tất.

### Executor queue giữ task

Một task trong queue có thể giữ lambda capture hoặc object context:

~~~java
executor.submit(() -> process(largeRequestContext));
~~~

Nếu executor bị nghẽn và queue tăng, các task chưa chạy giữ các object đã capture. Giới hạn queue và quản lý cancellation giúp tránh retention không kiểm soát.

## 11. Finalization, resurrection và Cleaner

Trong Java cũ, object có thể khai báo finalize() để JVM gọi trước khi thu hồi trong một số điều kiện. Finalization có nhiều vấn đề:

- Thời điểm gọi không xác định.
- Có thể làm chậm GC.
- Exception trong finalizer khó xử lý.
- Finalizer có thể làm object sống lại bằng cách lưu this vào static field hoặc nơi reachable khác.
- Thứ tự finalization giữa các object không được bảo đảm.
- Finalization có rủi ro bảo mật và độ tin cậy.

Object có finalizer có thể được đưa qua quy trình finalization trước khi được thu hồi. Nếu finalizer làm object reachable trở lại, object được resurrect và có thể sống thêm; điều này làm phân tích vòng đời phức tạp.

Finalization đã bị deprecated for removal. Không thiết kế resource management mới dựa trên finalize().

### Ưu tiên close() và try-with-resources

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

try-with-resources đóng resource theo luồng điều khiển xác định khi block kết thúc bình thường hoặc do exception.

### Cleaner là phương án dự phòng

Cleaner có thể thực hiện cleanup khi object trở nên phantom reachable, nhưng thời điểm vẫn không xác định. Dùng Cleaner như một safety net cho trường hợp caller quên close, không thay thế API close() tường minh.

## 12. Các mức reachability trong Java

Java định nghĩa các mức reachability để mô tả object có thể được giữ hoặc xử lý thế nào qua các loại Reference. Đây là khái niệm chi tiết hơn cách nói đơn giản “có reference” hoặc “không có reference”.

### Strongly reachable

Object strongly reachable nếu có thể đi tới từ một live thread mà không cần đi qua Reference object. Đây là trường hợp phổ biến của object được giữ bởi biến, field hoặc collection thông thường.

GC không thu hồi object strongly reachable trong quá trình xử lý reference thông thường.

### Softly reachable

Object softly reachable nếu không còn strongly reachable nhưng vẫn có thể đi tới qua một hoặc nhiều SoftReference.

Collector có thể clear soft references theo chính sách của nó, thường trong bối cảnh áp lực bộ nhớ. Java không quy định một thời điểm hoặc ngưỡng heap duy nhất mà mọi collector phải clear soft reference.

### Weakly reachable

Object weakly reachable nếu không còn strongly reachable hoặc softly reachable, nhưng vẫn có thể đi tới qua WeakReference.

Weak references được xử lý để object không bị giữ sống chỉ bởi các weak reference. Khi referent bị clear, get() trả về null; reference object có thể được enqueue nếu đã đăng ký ReferenceQueue.

### Phantom reachable

Object phantom reachable khi không còn strong, soft hoặc weak reachability và đã đi tới giai đoạn phantom reachability theo quy tắc của Java. PhantomReference cho phép theo dõi giai đoạn này mà không cho phép lấy lại referent.

Trong thiết kế mới, Cleaner thường là lựa chọn dễ dùng hơn việc tự quản lý phantom references, nhưng cleanup vẫn không deterministic.

### Unreachable

Object unreachable khi không còn đường truy cập hợp lệ theo các mức reachability và reference processing. Object có thể trở thành ứng viên thu hồi, nhưng thời điểm giải phóng bộ nhớ vẫn do GC quyết định.

### Bảng tóm tắt

| Mức | Đường tham chiếu còn lại | Ý nghĩa |
|---|---|---|
| Strongly reachable | Strong path từ live thread/root | Được giữ sống |
| Softly reachable | Chỉ còn đường qua SoftReference | Collector có thể clear theo chính sách |
| Weakly reachable | Chỉ còn đường qua WeakReference sau khi xét soft reachability | Weak reference có thể bị clear |
| Phantom reachable | Không còn strong/soft/weak reachability; tới giai đoạn phantom | Có thể được theo dõi bằng PhantomReference |
| Unreachable | Không còn đường reachability hợp lệ | Là ứng viên thu hồi |

Không nên suy luận rằng các mức này là một bộ đếm đơn giản hoặc collector phải xử lý mọi object theo một lịch thời gian cố định. Hãy dùng chúng để hiểu ngữ nghĩa của reference, còn thời điểm cụ thể phụ thuộc runtime.

## 13. Shallow heap, retained heap và dominator

Khi phân tích heap dump, một object có thể có shallow size nhỏ nhưng giữ một object graph lớn.

- **Shallow heap:** dung lượng bản thân object, không tính object được nó tham chiếu.
- **Retained heap:** dung lượng object và phần object graph sẽ trở nên unreachable nếu object đó được loại bỏ khỏi đồ thị reachable, theo quan hệ giữ độc quyền.
- **Dominator:** object A dominator của B nếu mọi đường đi từ GC roots tới B đều đi qua A.

Ví dụ:

~~~text
GC Root
   |
   v
 Registry
   |
   +------> Listener A -----> Payload A
   |
   +------> Listener B -----> Payload B
~~~

Nếu Registry là đường duy nhất giữ Listener A/B và payload phía sau, Registry có thể có retained heap lớn dù bản thân nó rất nhỏ.

### Vì sao retained heap hữu ích?

Giả sử một object Registry chỉ có shallow size 64 byte nhưng giữ một triệu entry, mỗi entry giữ một payload lớn. Nhìn shallow size có thể khiến ta bỏ qua Registry; retained heap và dominator tree giúp xác định nó là điểm giữ phần lớn bộ nhớ.

### Path to GC roots

Công cụ phân tích heap thường cho phép xem đường đi từ object tới GC roots. Khi một object đáng lẽ phải được giải phóng nhưng vẫn sống, hãy tìm đường đi này và xác định cạnh nào cần được gỡ bỏ.

Câu hỏi hữu ích:

1. Root nào đang giữ object?
2. Object trung gian nào tạo đường tham chiếu?
3. Đường đó có thuộc owner hợp lệ không?
4. Khi component/request kết thúc, cạnh nào đáng lẽ phải bị loại bỏ?
5. Có listener, task, ThreadLocal hoặc static cache nào bị quên cleanup không?

## 14. Đọc heap dump để tìm object retention

Có thể lấy class histogram từ tiến trình HotSpot:

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histogram cho biết số instance và shallow bytes theo class. Nó giúp xác định nhóm class chiếm nhiều object hoặc dung lượng, nhưng không cho biết đầy đủ đường tham chiếu giữ từng instance.

Tạo heap dump:

~~~bash
jcmd <pid> GC.heap_dump /tmp/application.hprof
~~~

Mở file bằng Eclipse Memory Analyzer (MAT) hoặc công cụ tương thích.

### Quy trình phân tích

1. **Xem histogram:** tìm class có số lượng hoặc shallow heap lớn.
2. **Xem dominator tree:** tìm object giữ retained heap lớn.
3. **Xem paths to GC roots:** xác định đường tham chiếu giữ object.
4. **Nhận diện owner:** static field, cache, thread, ThreadLocal, listener, executor hoặc JNI.
5. **So sánh theo thời gian:** lấy dump ở các giai đoạn tương ứng để xác định nhóm object tăng.
6. **Đối chiếu code:** tìm nơi tạo, đăng ký, giữ và giải phóng reference.
7. **Sửa lifecycle:** giới hạn cache, unregister listener, remove ThreadLocal, cancel task hoặc release native reference.
8. **Đo lại:** xác nhận retained heap giảm sau khi workload và cleanup hoàn tất.

Heap dump có thể làm tiến trình tạm dừng hoặc tạo tải I/O lớn, đồng thời chứa dữ liệu nhạy cảm. Chỉ thu thập và lưu trữ theo quy trình phù hợp môi trường.

### JFR và GC log bổ sung thông tin gì?

JFR có thể cho biết nơi cấp phát object, allocation pressure, GC event và hoạt động thread. Nó giúp tìm allocation site, nhưng không thay thế heap dump khi cần xem đầy đủ object graph và path to GC roots.

GC log giúp hiểu thời điểm và kết quả collection, heap occupancy và pause. Nó không tự giải thích vì sao một object cụ thể còn reachable.

Dùng các công cụ bổ sung cho nhau:

| Công cụ | Câu hỏi chính |
|---|---|
| GC log | Khi nào GC chạy, thu hồi bao nhiêu, pause ra sao? |
| Class histogram | Class nào có nhiều instance hoặc shallow bytes? |
| Heap dump + MAT | Object nào giữ object nào và đường tới GC roots là gì? |
| JFR | Allocation đến từ đâu, GC/thread activity diễn ra thế nào? |
| Thread dump | Thread nào đang giữ stack, lock hoặc trạng thái có thể giữ object? |

## 15. Ví dụ điều tra một cache tăng không giới hạn

Một service có heap tăng dần dù số request đồng thời không tăng. Class histogram cho thấy số lượng CacheEntry và byte[] lớn.

### Quan sát đồ thị

~~~text
GC Root
   |
   v
Static CacheManager
   |
   v
Map
   |
   +----> CacheEntry 1 ----> byte[] payload
   |
   +----> CacheEntry 2 ----> byte[] payload
   |
   +----> CacheEntry 3 ----> byte[] payload
   |
   +----> ...
~~~

Mọi entry còn reachable qua static cache. GC không thể tự loại bỏ chúng chỉ vì request đã kết thúc.

### Điều tra

- Kiểm tra map có giới hạn số entry không.
- Kiểm tra key có chứa tenant hoặc request ID làm cardinality tăng không.
- Kiểm tra TTL có thực sự xóa entry hay chỉ đánh dấu hết hạn.
- Kiểm tra eviction có chạy đúng không.
- Kiểm tra entry value có giữ thêm object graph không.
- So sánh retained heap trước và sau khi xóa entry.

### Sửa thiết kế

- Dùng cache có maximum size/weight và eviction.
- Đặt TTL phù hợp với nghiệp vụ.
- Không giữ request context hoặc payload lớn trong cache nếu không cần.
- Có metric về entry count, estimated weight và eviction.
- Kiểm thử lifecycle khi tenant hoặc session bị xóa.

Điểm mấu chốt là xóa cạnh tham chiếu không còn hợp lệ. Khi không còn đường từ root, object và phần graph chỉ được nó giữ có thể trở thành ứng viên thu hồi.

## 16. Quy trình suy luận object có thể được thu hồi hay không

Khi xem một object đáng lẽ đã hết vòng đời, hãy làm theo thứ tự:

1. Xác định instance cụ thể và class của nó.
2. Tìm tất cả reference trực tiếp tới object.
3. Lần ngược các reference tới GC roots.
4. Phân loại cạnh: strong, soft, weak hoặc phantom.
5. Kiểm tra có chu trình nội bộ hay không, nhưng đừng kết luận chu trình tự giữ object sống.
6. Xác định root path nào còn tồn tại.
7. Xác định owner nào phải xóa reference khi nghiệp vụ kết thúc.
8. Kiểm tra reference processing hoặc ReferenceQueue nếu dùng weak/soft/phantom reference.
9. Đối chiếu heap dump ở nhiều thời điểm.
10. Xác nhận retained heap giảm sau khi sửa.

Nếu không tìm thấy đường từ root nhưng object vẫn xuất hiện trong snapshot, hãy xem trạng thái reachability, thời điểm dump và đặc thù collector/reference processing. Object unreachable có thể chưa được thu hồi tại thời điểm quan sát.

## 17. Các nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Object không còn biến local trỏ tới thì chắc chắn unreachable. | Có thể còn đường gián tiếp từ static, thread, collection hoặc native reference. |
| Hai object trỏ lẫn nhau sẽ không được GC thu hồi. | Tracing GC thu hồi được chu trình nếu không có đường từ GC roots. |
| GC thu hồi object ngay khi reference cuối cùng biến mất. | Object trở thành ứng viên thu hồi; thời điểm GC xử lý không được bảo đảm. |
| Memory leak chỉ xảy ra khi object unreachable nhưng chưa được thu hồi. | Trong Java, leak thường là object vẫn reachable nhưng không còn cần thiết. |
| Static field luôn gây leak. | Static field chỉ giữ object sống khi class/loader còn sống và reference còn tồn tại; vấn đề là retention ngoài ý muốn hoặc không giới hạn. |
| WeakHashMap luôn tự loại key khi không còn biến local. | Value có thể giữ key gián tiếp; còn có thể có root path khác. |
| SoftReference là cache có TTL. | Không có thời điểm tồn tại được bảo đảm; collector quyết định clear theo chính sách và memory pressure. |
| WeakReference bảo đảm callback cleanup được gọi. | Muốn xử lý notification, dùng ReferenceQueue; thời điểm enqueue không xác định. |
| PhantomReference có thể lấy lại object. | get() luôn trả null; nó dùng để theo dõi phantom reachability. |
| Cleaner bảo đảm resource được đóng ngay khi object không còn dùng. | Cleaner không deterministic; ưu tiên close() và try-with-resources. |
| Shallow heap cho biết object nào giữ nhiều bộ nhớ nhất. | Retained heap/dominator tree mới giúp tìm object giữ graph lớn. |
| GC log giải thích đầy đủ memory leak. | Heap dump và path to GC roots cần thiết để tìm reference giữ object. |

## 18. Bài tập tự kiểm tra

### Bài 1: Vẽ object graph

Một Application giữ Map; Map giữ UserSession; UserSession giữ User và byte[] payload.

**Câu hỏi:** Hãy vẽ đồ thị tham chiếu và xác định đường từ GC root tới payload. Nếu xóa entry khỏi Map và không còn reference khác, object nào có thể trở thành unreachable?

**Gợi ý:** Reachability có tính bắc cầu qua nhiều object.

### Bài 2: Chu trình tham chiếu

Hai Node tham chiếu lẫn nhau. Sau đó mọi reference từ biến local và static tới hai node được xóa.

**Câu hỏi:** Vì sao tracing GC vẫn có thể thu hồi cả hai? Vì sao reference counting đơn giản gặp khó?

**Gợi ý:** Không có đường từ root dù các cạnh nội bộ vẫn tồn tại.

### Bài 3: Static registry gây leak

Một static List giữ các listener sau khi màn hình hoặc component đã bị hủy.

**Câu hỏi:** Vì sao listener vẫn reachable? Cần gỡ cạnh nào trong lifecycle?

**Gợi ý:** Tìm đường static root → list → listener → object graph.

### Bài 4: WeakHashMap và value giữ key

Một WeakHashMap lưu key và value; value có field owner trỏ về key.

**Câu hỏi:** Vì sao key có thể không được thu hồi dù map dùng weak key?

**Gợi ý:** Map giữ value mạnh; value giữ key mạnh.

### Bài 5: Chọn loại Reference

Bạn cần lưu metadata cho object mà không muốn registry giữ object sống, hoặc cần theo dõi thời điểm object tới phantom reachability.

**Câu hỏi:** Khi nào cân nhắc WeakReference, ReferenceQueue và PhantomReference? Vì sao SoftReference không phải cache policy đáng tin cậy?

**Gợi ý:** Phân biệt mục đích reachability với cơ chế cleanup.

### Bài 6: Shallow và retained heap

Một Listener chỉ chiếm 64 byte nhưng giữ một RequestContext có nhiều buffer lớn.

**Câu hỏi:** Vì sao shallow heap không phản ánh tác động bộ nhớ? Dùng dominator tree và path to GC roots thế nào?

**Gợi ý:** Tìm object chi phối đường tới các payload lớn.

### Bài 7: Phân tích heap dump

Class histogram cho thấy byte[] tăng liên tục. Heap dump cho thấy nhiều array được giữ qua ThreadLocalMap của worker pool.

**Câu hỏi:** Hãy mô tả đường tham chiếu và cách sửa lifecycle. Vì sao cần remove() trong finally?

**Gợi ý:** Worker thread sống lâu; ThreadLocal value có thể tồn tại qua nhiều request.

## 19. Ghi nhớ khi phân tích đồ thị tham chiếu

Khi xác định object còn sống hay có thể được thu hồi, hãy đặt ba câu hỏi:

1. **Object được giữ bởi đường nào?** Bắt đầu từ GC roots và lần theo reference theo đúng chiều.
2. **Đường đó có còn cần thiết không?** Phân biệt strong ownership hợp lệ với retention ngoài ý muốn.
3. **Object graph nào sẽ được giải phóng nếu bỏ cạnh này?** Dùng retained heap, dominator tree và path to GC roots để tìm điểm giữ bộ nhớ lớn.

GC tracing xác định object sống dựa trên khả năng truy cập từ roots. Chu trình tham chiếu không tự ngăn thu hồi; chỉ đường reachable mới giữ object sống. Soft, weak và phantom references thay đổi cách object tham gia reachability và reference processing, nhưng không thay thế ownership và cleanup rõ ràng. Hãy kết hợp heap dump, GC log, JFR và phân tích lifecycle để tìm cạnh tham chiếu cần loại bỏ, thay vì cố ép GC chạy hoặc chỉ nhìn số lượng object.
