# Shallow size, retained size và kích thước đồ thị đối tượng

Khi điều tra bộ nhớ Java, một object có thể trông rất nhỏ nhưng lại giữ một lượng dữ liệu lớn phía sau. Ví dụ, một đối tượng `ArrayList` chỉ chứa vài field, nhưng field bên trong có thể trỏ đến một mảng lớn, rồi mảng đó trỏ đến hàng nghìn object khác. Để hiểu object nào thực sự chiếm bộ nhớ và object nào đang giữ bộ nhớ sống, cần phân biệt **shallow size**, **reachable object graph size** và **retained size**.

- **Shallow size** là kích thước của chính một object, không cộng các object mà nó tham chiếu.
- **Reachable object graph size** là tổng shallow size của các object duy nhất có thể đi tới từ một object gốc theo các cạnh tham chiếu được xét.
- **Retained size** là tổng shallow size của object đó và các object chỉ còn có thể tiếp cận thông qua nó; trong phân tích heap, tập này được xác định bằng quan hệ dominator.

Ba con số trả lời ba câu hỏi khác nhau: object riêng lẻ lớn bao nhiêu, toàn bộ đồ thị mà nó dẫn tới lớn bao nhiêu, và nếu object này không còn được giữ thì phần bộ nhớ nào có thể cùng mất khả năng reachable. Không phân biệt chúng dễ dẫn đến kết luận sai khi tìm memory leak hoặc chọn đối tượng cần tối ưu.

## 1. Mô hình object graph

Một object graph là đồ thị có hướng:

- Mỗi node đại diện cho một object hoặc array instance.
- Mỗi edge đại diện cho một tham chiếu từ field hoặc phần tử mảng này sang object khác.
- Các GC roots là điểm bắt đầu mà JVM/GC dùng để xác định object còn reachable.

Ví dụ:

~~~java
class Department {
    Employee manager;
    List<Employee> employees;
}

class Employee {
    String name;
    Department department;
}
~~~

Một `Department` có thể tham chiếu đến manager, list nhân viên; list lại tham chiếu đến array nội bộ và các Employee. Mỗi Employee có thể tham chiếu ngược về Department. Đồ thị vì vậy có thể chứa nhánh, node dùng chung và chu trình.

~~~mermaid
flowchart TD
    R["GC root / biến static"] --> D["Department"]
    D --> M["Employee manager"]
    D --> L["List<Employee>"]
    L --> A["Object[] backing array"]
    A --> E1["Employee #1"]
    A --> E2["Employee #2"]
    E1 --> D
    E2 --> D
    M --> S["String name"]
~~~

GC không cần đếm số biến đang trỏ đến một object. Với tracing collector, điều quan trọng là có còn đường đi hợp lệ từ GC roots đến object hay không. Một chu trình tham chiếu không có đường từ root vẫn có thể được thu gom.

## 2. Shallow size là gì?

**Shallow size** là lượng bộ nhớ được dùng bởi chính một object instance. Nó thường bao gồm:

- Object header, chứa metadata runtime như mark/identity information và tham chiếu đến metadata lớp theo cách triển khai.
- Các field instance được lưu trong object, gồm primitive field và reference field.
- Padding hoặc alignment cần thiết để đáp ứng bố cục bộ nhớ của JVM.

Shallow size **không** cộng kích thước object mà field reference trỏ tới. Nếu object A có field `name` tham chiếu đến String B, shallow size của A chỉ tính slot tham chiếu nằm trong A; String B được tính riêng.

~~~text
Object A
+-----------------------------+
| Object header               |
| int id                      |
| reference -> Object B       |
| padding / alignment         |
+-----------------------------+
          |
          +------------------------> Object B
                                    +----------------------+
                                    | String header        |
                                    | value / coder fields |
                                    +----------------------+
~~~

Trong ví dụ này:

- Shallow size của A tính header, `id`, reference và padding của A.
- Shallow size của B tính header và các field của B.
- Shallow size của A không cộng B.

### 2.1. Shallow size của object và array

Array cũng là object. Shallow size của array thường bao gồm:

- Object header.
- Thông tin độ dài array.
- Các phần tử array.
- Padding/alignment nếu cần.

Với primitive array, phần tử là giá trị primitive. Với reference array, mỗi phần tử là một slot tham chiếu; object được tham chiếu không nằm trong shallow size của array.

Ví dụ:

~~~java
int[] values = new int[100];
User[] users = new User[100];
~~~

Shallow size của `values` bao gồm 100 phần tử int. Shallow size của `users` bao gồm 100 slot tham chiếu, không bao gồm 100 User object mà các phần tử có thể trỏ tới sau này.

### 2.2. Những gì không nằm trong shallow size

Shallow size của một instance không cộng:

- Object được tham chiếu bởi field hoặc phần tử array.
- Metadata lớp trong Metaspace như toàn bộ method metadata và runtime constant pool.
- Bộ nhớ native hoặc off-heap được object quản lý.
- Những object khác có thể truy cập từ object đang đo.

Ví dụ, một `ByteBuffer.allocateDirect(16 * 1024 * 1024)` có thể có Java wrapper object nhỏ nhưng quản lý một vùng native memory lớn. Shallow size của wrapper không thể hiện 16 MiB native payload đó.

### 2.3. Shallow size không phải một hằng số của kiểu Java

Không có một con số shallow size cố định cho mọi JVM đối với `new User()`. Kích thước thực tế phụ thuộc:

- JVM implementation và phiên bản JDK.
- Kiến trúc 32-bit hoặc 64-bit.
- Compressed ordinary object pointers (compressed oops) và compressed class pointers.
- Object alignment và các tùy chọn runtime.
- Số lượng, kiểu và thứ tự field sau khi compiler/JVM bố trí.

Do đó, một ví dụ nói rằng object có kích thước 16, 24 hoặc 32 byte chỉ đúng trong một môi trường cụ thể. Khi đo thực tế, hãy ghi rõ JDK, JVM flags và công cụ đã dùng.

## 3. Reachable object graph size

Trong bài học này, **reachable object graph size** được hiểu là tổng shallow size của tất cả object duy nhất có thể đi tới từ một object gốc bằng cách lần theo các tham chiếu thuộc phạm vi phân tích. Khi mô tả khả năng sống theo GC, mặc định cần xét các strong reference; nếu công cụ được cấu hình để duyệt cả weak/soft/phantom reference thì phải ghi rõ vì kết quả graph sẽ khác.

Gọi `G(r)` là tập object reachable từ object gốc `r`, bao gồm chính `r`; `shallow(x)` là shallow size của object `x`. Khi đó:

~~~text
GraphSize(r) = sum(shallow(x) for each x in G(r))
~~~

Mỗi object được tính một lần, kể cả khi có nhiều đường tham chiếu cùng dẫn đến nó. Nếu đồ thị có chu trình, việc duyệt phải đánh dấu object đã thăm để không đếm lặp vô hạn.

Thuật ngữ “object graph size” không phải một cột số liệu có định nghĩa thống nhất trong mọi công cụ JVM. Một số công cụ dùng tên như graph footprint, total size hoặc reachable size. Khi đọc báo cáo, hãy xác định công cụ đang tính những node và loại reference nào.

### 3.1. Object graph size bao gồm object được chia sẻ

Nếu A và B cùng tham chiếu C:

~~~mermaid
flowchart LR
    A["A"] --> C["C"]
    B["B"] --> C
~~~

Graph size từ A gồm A và C. Graph size từ B gồm B và C. Nếu đo graph bắt đầu từ một root có cả A và B, C chỉ được tính một lần trong tổng của root đó.

Điều này quan trọng khi dùng một object làm entry point cho phép đo. Cộng graph size của nhiều root riêng lẻ có thể đếm lặp những object được chia sẻ giữa các root.

### 3.2. Graph size không đồng nghĩa retained size

Một object có thể nhìn thấy hàng nghìn object trong graph mà nó tham chiếu, nhưng nhiều object trong số đó cũng được giữ bởi đường tham chiếu khác. Nếu object gốc mất đi, các object dùng chung vẫn còn reachable.

Vì vậy, graph size mô tả phạm vi object có thể truy cập từ node; retained size mô tả phạm vi node bị node đó thống trị trong toàn đồ thị từ GC roots.

## 4. Retained size là gì?

**Retained size** của object A là tổng shallow size của:

1. Chính A.
2. Tất cả object nằm trong retained set của A, tức các object mà mọi đường đi từ GC roots đến chúng đều phải đi qua A.

Một object X **dominate** object Y nếu mọi đường đi từ bất kỳ GC root nào đến Y đều đi qua X. Nếu bỏ X khỏi đồ thị, các object bị X dominate sẽ không còn reachable từ các root đó.

~~~mermaid
flowchart TD
    R["GC roots"] --> A["Object A"]
    A --> B["Object B"]
    B --> C["Object C"]
    A --> D["Object D"]
    R --> E["Object E"]
    E --> C
~~~

Trong sơ đồ:

- A dominate B vì đường từ root đến B phải đi qua A.
- A dominate D vì đường đến D phải đi qua A.
- A không dominate C vì C còn có đường đi từ root qua E.
- Retained set của A gồm A, B và D; không gồm C.

Nếu tính shallow size của các node đó:

~~~text
RetainedSize(A) = shallow(A) + shallow(B) + shallow(D)
~~~

Retained size thường hữu ích hơn shallow size khi tìm object đang giữ một vùng nhớ lớn. Một node có shallow size nhỏ nhưng dominate một cây object lớn có thể có retained size rất lớn.

### 4.1. Dominator tree

Vì quan hệ dominate có cấu trúc cây sau khi xác định immediate dominator, công cụ phân tích heap thường trình bày **dominator tree**. Mỗi node trong cây là immediate dominator của các node con trực tiếp; retained set của một node tương ứng với node đó và các hậu duệ trong dominator tree.

~~~mermaid
flowchart TD
    R["GC root"] --> A["A"]
    A --> B["B"]
    A --> D["D"]
    R --> E["E"]
    R --> C["C"]
~~~

Đây là dominator tree giản lược của object graph ở trên. C có thể được truy cập qua nhánh A/B hoặc nhánh E, nên không bị A, B hay E dominate; trong sơ đồ này, immediate dominator của C là root. Công cụ xây dominator tree từ toàn bộ đồ thị, không chỉ một nhánh đang nhìn thấy.

### 4.2. Retained size là ước lượng bộ nhớ có thể giải phóng

Nếu A không còn reachable và được thu gom, các object chỉ có đường đi qua A cũng có thể trở thành unreachable. Tổng shallow size của chúng được phản ánh trong retained size.

Đây là cách hiểu hữu ích để tìm nguyên nhân giữ heap sống, nhưng không nên diễn giải thành cam kết rằng gán `A = null` sẽ lập tức làm JVM trả đúng số byte retained size cho hệ điều hành. GC có thể chưa chạy; object có thể được giữ qua weak/soft/finalization hoặc cơ chế runtime khác; heap region và native memory cũng có chính sách quản lý riêng.

## 5. Ví dụ tính shallow, graph và retained size

Giả sử một snapshot có hai GC root reference độc lập trỏ đến A và B. Đồ thị:

~~~mermaid
flowchart TD
    R1["GC root #1"] --> A["A<br/>32 B"]
    R2["GC root #2"] --> B["B<br/>24 B"]
    A --> C["C<br/>16 B"]
    B --> C
    A --> D["D<br/>40 B"]
~~~

Các con số byte trong ví dụ chỉ là dữ liệu giả định để minh họa phép tính, không phải kích thước mặc định của object Java.

| Object | Shallow size |
|---|---:|
| A | 32 B |
| B | 24 B |
| C | 16 B |
| D | 40 B |

### 5.1. Shallow size

Shallow size của A chỉ là 32 B. Nó không cộng C hoặc D.

### 5.2. Reachable graph size

Từ A có thể đi đến A, C và D:

~~~text
GraphSize(A) = 32 + 16 + 40 = 88 B
~~~

Từ B có thể đi đến B và C:

~~~text
GraphSize(B) = 24 + 16 = 40 B
~~~

Toàn bộ object graph reachable từ cả hai root có A, B, C và D. C chỉ được tính một lần:

~~~text
GraphSize(R1, R2) = 32 + 24 + 16 + 40 = 112 B
~~~

### 5.3. Retained size

Nếu A mất đi, D không còn đường nào khác từ root nên được A dominate. C vẫn reachable qua B. Do đó:

~~~text
RetainedSize(A) = 32 + 40 = 72 B
~~~

Nếu B mất đi, C vẫn reachable qua A. Do đó:

~~~text
RetainedSize(B) = 24 B
~~~

C và D có retained size riêng ít nhất bằng shallow size của chính chúng trong ví dụ này:

| Object | Shallow size | Reachable graph size từ object | Retained size |
|---|---:|---:|---:|
| A | 32 B | 88 B | 72 B |
| B | 24 B | 40 B | 24 B |
| C | 16 B | 16 B | 16 B |
| D | 40 B | 40 B | 40 B |

Retained size của các node không nên cộng tùy tiện. D được tính trong retained set của A và cũng là chính nó trong retained set của D. Vì vậy tổng các retained size ở mọi hàng có thể lớn hơn graph size toàn cục.

## 6. Ví dụ thực tế: ArrayList giữ một mảng lớn

Một `ArrayList` thường giữ reference đến một backing array:

~~~java
List<Order> orders = new ArrayList<>();
for (int i = 0; i < 100_000; i++) {
    orders.add(new Order(i));
}
~~~

Đồ thị khái niệm:

~~~mermaid
flowchart TD
    R["GC root / biến orders"] --> L["ArrayList"]
    L --> A["Object[] elementData"]
    A --> O1["Order #1"]
    A --> O2["Order #2"]
    A --> O3["... Order #100000"]
~~~

- Shallow size của ArrayList gồm header và các field của chính ArrayList.
- Shallow size của backing array gồm header, length và các reference slots.
- Mỗi Order có shallow size riêng.
- Graph size từ ArrayList gồm list, backing array và các Order object reachable từ array, cộng thêm object con khác nếu tiếp tục lần theo reference.
- Retained size của ArrayList có thể bao gồm backing array và các Order nếu mọi đường từ GC roots đến chúng đều đi qua ArrayList.

Nếu một Order cũng được giữ bởi cache khác, Order đó có thể không nằm trong retained set của ArrayList. Xóa list khỏi registry khi đó không giải phóng Order dùng chung.

## 7. Ví dụ String và object dùng chung

Một String object có thể tham chiếu đến mảng lưu nội dung. Trong các JDK hiện đại, Compact Strings có thể dùng `byte[]` cùng coder để biểu diễn nội dung Latin-1 hoặc UTF-16. Chi tiết cụ thể phụ thuộc JDK.

~~~java
String a = new String("runtime");
String b = a;
~~~

`a` và `b` cùng tham chiếu một String object. Shallow size của String không cộng backing array; graph size từ String có thể gồm backing array. Nếu backing array chỉ được String đó giữ, nó có thể thuộc retained set của String. Nếu object khác cũng tham chiếu backing array (trong các cấu trúc có thể chia sẻ), retained size sẽ phản ánh quan hệ chia sẻ đó.

Đừng mặc định mọi String đều có cùng shallow size hoặc cùng graph size. Độ dài, coder, JDK, object alignment và việc chia sẻ backing storage có thể làm kết quả khác nhau.

## 8. Vì sao retained size hữu ích khi tìm memory leak?

Histogram thường cho biết class nào có nhiều instance hoặc tổng shallow heap lớn. Nhưng class có nhiều instance chưa chắc là nguyên nhân gốc của memory leak.

Ví dụ:

- Một object cache manager có shallow size chỉ vài chục byte.
- Cache manager giữ một map.
- Map giữ nhiều entry.
- Entry giữ request, response và payload lớn.
- Một static registry của ứng dụng giữ cache manager suốt vòng đời tiến trình.

Shallow size của cache manager có thể nhỏ, nhưng retained size lớn vì nó dominate phần lớn đồ thị cache. Khi tìm leak, retained size giúp tìm node có trách nhiệm giữ nhiều object sống.

Một quy trình phân tích hữu ích:

1. Tìm class hoặc object đang tăng bất thường.
2. Xem shallow heap để biết kích thước riêng.
3. Xem retained heap và dominator tree để tìm object giữ phần lớn heap.
4. Dùng Path to GC Roots để tìm vì sao dominator đó vẫn reachable.
5. Kiểm tra liệu đường tham chiếu có hợp lệ theo vòng đời nghiệp vụ hay là leak.

Không phải object có retained size lớn nào cũng là leak. Một cache có giới hạn và chủ đích giữ dữ liệu có thể hoàn toàn hợp lệ. Leak là khi object được giữ lâu hơn nhu cầu hoặc tăng không có giới hạn dự kiến.

## 9. Đo shallow size bằng Instrumentation

Java Instrumentation cung cấp `Instrumentation.getObjectSize(Object)` để lấy một ước lượng implementation-specific về lượng bộ nhớ mà object chiếm. API này không tính các object được tham chiếu.

Agent đơn giản:

~~~java
import java.lang.instrument.Instrumentation;

public final class SizeAgent {
    private static volatile Instrumentation instrumentation;

    public static void premain(String args, Instrumentation inst) {
        instrumentation = inst;
    }

    public static long shallowSizeOf(Object object) {
        if (instrumentation == null) {
            throw new IllegalStateException("Agent chưa được nạp");
        }
        return instrumentation.getObjectSize(object);
    }
}
~~~

Manifest của agent cần khai báo:

~~~text
Premain-Class: SizeAgent
~~~

Chạy ứng dụng với agent:

~~~bash
java -javaagent:size-agent.jar -jar app.jar
~~~

Sau đó gọi `SizeAgent.shallowSizeOf(object)` trong ứng dụng. Kết quả là shallow size ước lượng theo implementation; nó không phải retained size và không phải phép đo toàn bộ object graph.

Không nên gọi API này liên tục trên hot path của ứng dụng production. Dùng nó cho kiểm tra có kiểm soát hoặc công cụ profiling riêng.

## 10. Đo object layout và graph footprint bằng JOL

JOL (Java Object Layout) là công cụ giúp quan sát bố cục object trong một JVM cụ thể. Hai API hữu ích:

- `ClassLayout`: xem layout và kích thước instance/array được chọn.
- `GraphLayout`: duyệt object graph reachable từ một hoặc nhiều root object và tính footprint của các object được duyệt.

Ví dụ:

~~~java
import org.openjdk.jol.info.ClassLayout;
import org.openjdk.jol.info.GraphLayout;

public class MeasureObjects {
    public static void main(String[] args) {
        Order order = new Order(42);

        System.out.println(
            ClassLayout.parseInstance(order).toPrintable()
        );

        GraphLayout graph = GraphLayout.parseInstance(order);
        System.out.println(graph.toFootprint());
        System.out.println("Graph total: " + graph.totalSize());
    }
}
~~~

`ClassLayout` giúp xem shallow layout của instance. `GraphLayout` tính footprint của các object reachable theo cách JOL duyệt. Graph footprint không đồng nghĩa retained size: JOL không xác định dominator set của object từ toàn bộ heap và GC roots như công cụ phân tích heap dump.

Kết quả JOL phụ thuộc JVM đang chạy. Hãy chạy trong đúng JDK và cấu hình cần khảo sát; đừng lấy một số đo trên laptop rồi coi đó là kích thước cố định trên mọi môi trường.

## 11. Đọc shallow heap và retained heap trong Eclipse MAT

Eclipse Memory Analyzer (MAT) phân tích heap dump và hiển thị các cột quan trọng:

- **Shallow Heap:** tổng shallow size của object hoặc nhóm object được chọn.
- **Retained Heap:** lượng heap được giữ bởi object hoặc nhóm object theo phép tính retained set/dominator.
- **Dominator Tree:** cấu trúc các object và object bị chúng dominate.
- **Path to GC Roots:** đường tham chiếu từ GC root đến object được chọn.
- **Histogram:** số instance và tổng shallow heap theo class.

### 11.1. Tạo heap dump

Với HotSpot, có thể dùng:

~~~bash
jcmd <pid> GC.heap_dump ./application.hprof
~~~

Hoặc dùng `jmap -dump` nếu công cụ và phiên bản JDK hỗ trợ. Heap dump có thể gây pause và tạo file lớn; hãy cân nhắc dung lượng đĩa, tải ứng dụng và chính sách dữ liệu nhạy cảm.

### 11.2. Quy trình trong MAT

1. Mở file `.hprof`.
2. Xem Histogram để tìm class có số instance hoặc shallow heap tăng cao.
3. Chọn instance hoặc nhóm object đáng ngờ.
4. Xem Dominator Tree để xác định object nào giữ phần lớn heap.
5. Đọc Retained Heap để ước lượng vùng object bị giữ bởi dominator.
6. Chọn Path to GC Roots để tìm static field, thread, cache, listener hoặc registry giữ object sống.
7. Kiểm tra các đường tham chiếu có đúng vòng đời nghiệp vụ không.

Ví dụ, nếu một `ConcurrentHashMap` trong static registry dominate hàng triệu object nghiệp vụ, vấn đề có thể nằm ở logic xóa entry hoặc TTL của cache. Nếu một `ThreadLocalMap` giữ class loader/plugin object, vấn đề có thể nằm ở việc không gọi `ThreadLocal.remove()` trên worker thread sống lâu.

### 11.3. Retained size của một nhóm object

Khi chọn một nhóm object, retained heap phụ thuộc cách công cụ gom nhóm và tính dominator. Không phải lúc nào cũng bằng tổng retained size của từng instance. Các retained set có thể chồng lấn; một object dùng chung chỉ được tính theo quan hệ dominate trong toàn heap graph.

Khi báo cáo, ghi rõ đang nói về retained size của một instance, một dominator subtree hay một nhóm được MAT tổng hợp.

## 12. Reference đặc biệt và cách diễn giải object graph

Java có các loại reference với semantics khác nhau:

- Strong reference: thông thường giữ object reachable.
- Soft reference: collector có thể xử lý theo chính sách bộ nhớ.
- Weak reference: không giữ referent sống theo cách strong reference.
- Phantom reference: hỗ trợ theo dõi sau khi object không còn reachable theo các quy tắc tương ứng.

Khi đọc heap dump, cần chú ý công cụ có tính các đường weak/soft/phantom reference như cạnh mạnh trong phép tính graph hay không. Với câu hỏi “object có còn sống theo semantics GC không?”, không nên coi mọi edge hiển thị trong heap dump đều tương đương strong reference.

Một số công cụ cho phép chọn cách xử lý weak/soft references khi tìm Path to GC Roots. Hãy ghi nhận tùy chọn phân tích đang dùng, nhất là khi điều tra cache dựa trên SoftReference hoặc registry dùng WeakHashMap.

## 13. Heap object size không bao gồm toàn bộ native memory

Shallow size và retained heap tập trung vào object trên Java heap. Một object có thể quản lý tài nguyên nằm ngoài heap:

- `ByteBuffer.allocateDirect()` quản lý direct/native memory.
- JNI object wrapper có thể giữ native allocation.
- Một số thư viện dùng memory-mapped file hoặc native arena.
- Thread có native stack ngoài Java heap.
- Metaspace lưu class metadata ngoài Java heap.

Ví dụ:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(64 * 1024 * 1024);
~~~

Shallow size của `buffer` không phải 64 MiB. Heap dump có thể cho thấy wrapper object và một số object quản lý vòng đời native memory, nhưng vùng native payload không được cộng vào shallow heap/retained heap như một Java object thông thường.

Khi heap dump không giải thích được RSS hoặc process memory, hãy xem thêm Native Memory Tracking (NMT) trên HotSpot:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
jcmd <pid> VM.native_memory summary
~~~

NMT phải được bật khi khởi chạy để theo dõi; nó không phải phép đo toàn bộ mọi vùng nhớ do mọi thư viện native cấp phát. Cần kết hợp số liệu JVM, hệ điều hành và công cụ native phù hợp.

## 14. Những yếu tố làm thay đổi kết quả đo

| Yếu tố | Ảnh hưởng |
|---|---|
| JDK/JVM version | Header, object layout và cách biểu diễn String/collection có thể đổi. |
| Compressed oops | Thay đổi độ rộng reference trong một số cấu hình HotSpot. |
| Object alignment | Có thể làm object được làm tròn lên boundary phù hợp. |
| Array length | Array lớn có shallow size lớn dù các phần tử reference chưa trỏ đến object. |
| Shared references | Graph size có thể đếm một object dùng chung một lần; retained size không tính object nếu có đường khác giữ nó. |
| Cycles | Graph traversal phải đánh dấu object đã thăm; chu trình không tự giữ object sống nếu không reachable từ root. |
| Weak/soft references | Cách tính reachability và retained set phụ thuộc semantics và tùy chọn công cụ. |
| Native/off-heap memory | Không được phản ánh đầy đủ trong shallow heap hoặc retained heap. |
| Snapshot timing | Heap dump thể hiện trạng thái tại một thời điểm; workload và GC có thể làm số liệu thay đổi. |

Khi so sánh hai lần đo, nên dùng cùng JDK, JVM flags, workload, trạng thái warm-up và cách tạo heap dump. Nếu thay đổi môi trường, cần ghi rõ vì con số không còn so sánh trực tiếp.

## 15. Cách chọn metric theo câu hỏi

| Câu hỏi cần trả lời | Metric/công cụ phù hợp |
|---|---|
| Một instance chiếm bao nhiêu byte? | Shallow size; JOL ClassLayout hoặc MAT Shallow Heap |
| Một object dẫn đến bao nhiêu object khác và tổng footprint là bao nhiêu? | Reachable graph size/graph footprint; JOL GraphLayout hoặc duyệt heap graph |
| Object nào đang giữ nhiều heap nhất? | Retained size và Dominator Tree trong MAT |
| Vì sao object vẫn sống? | Path to GC Roots |
| Class nào có nhiều instance? | Histogram |
| Native memory đang tăng ở đâu? | NMT và công cụ OS/native |
| Allocation nào xảy ra thường xuyên trong workload? | JFR allocation events hoặc profiler |

Không có một metric đơn lẻ trả lời tất cả câu hỏi. Một quy trình tốt thường dùng JFR để tìm allocation hotspot, heap dump để xem object còn sống, dominator tree để xác định vùng heap bị giữ và Path to GC Roots để tìm nguyên nhân.

## 16. Ví dụ điều tra cache giữ object lớn

Giả sử một ứng dụng có cache:

~~~java
class ResponseCache {
    private final Map<String, Response> entries =
        new ConcurrentHashMap<>();

    void put(String key, Response response) {
        entries.put(key, response);
    }
}
~~~

Một instance Response có thể giữ:

- Một String key.
- Một byte array payload.
- Danh sách item.
- Các object metadata khác.

Histogram có thể cho thấy `byte[]` chiếm nhiều shallow heap. Nhưng điều đó chưa cho biết cache nào đang giữ các array.

Phân tích:

1. Mở Dominator Tree và tìm `ResponseCache` hoặc map backing table.
2. Kiểm tra retained heap của map/cache.
3. Mở Path to GC Roots của một Response hoặc byte array lớn.
4. Xác định cache entry có TTL, eviction hoặc invalidation không.
5. So sánh heap dump sau khi tải cache và sau khi hết vòng đời dữ liệu.

Nếu cache dominate payload và số entry tăng mãi, nguyên nhân có thể là thiếu eviction. Nếu payload còn được giữ bởi request đang xử lý hoặc một registry khác, xóa cache có thể không làm payload biến mất ngay.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Shallow size bao gồm object được field tham chiếu | Shallow size chỉ tính object hiện tại; object đích tính riêng. |
| Object có shallow size nhỏ thì không đáng quan tâm | Nó có thể dominate một graph lớn và có retained size lớn. |
| Reachable graph size bằng retained size | Graph size tính mọi object có thể đi tới; retained size chỉ tính object bị node dominate. |
| Cộng graph size của nhiều root không bị đếm lặp | Các graph có thể chia sẻ object; cần hợp nhất node theo identity. |
| Cộng retained size của mọi node ra tổng heap | Retained set có thể lồng nhau; phép cộng sẽ đếm trùng. |
| Retained size là số byte OS trả lại ngay khi gán null | Đây là phép tính trên heap graph snapshot, không phải cam kết thời điểm GC hoặc RSS giảm. |
| Kích thước object cố định theo class | JVM, JDK, alignment và compressed references có thể làm layout khác nhau. |
| Heap dump phản ánh mọi native memory | Heap dump chủ yếu phản ánh Java heap; native memory cần công cụ riêng. |
| Mọi edge trong dump là strong reference | Weak/soft/phantom references có semantics riêng; cần xem cách công cụ xử lý. |

## Ghi nhớ

Shallow size đo kích thước của chính object. Reachable object graph size cộng shallow size của các object duy nhất có thể đi tới từ một root. Retained size cộng shallow size của object và những object bị nó dominate, tức các object không còn đường đi từ GC roots nếu bỏ node đó.

Khi tìm memory leak, hãy dùng shallow heap để biết object riêng lẻ lớn bao nhiêu, graph footprint để hiểu phạm vi object liên quan, retained heap và dominator tree để tìm node đang giữ heap, rồi dùng Path to GC Roots để xác định đường tham chiếu. Đối chiếu heap dump với JOL, Instrumentation, JFR và Native Memory Tracking khi cần; luôn ghi rõ JDK, JVM flags, thời điểm snapshot và cách công cụ tính reference.
