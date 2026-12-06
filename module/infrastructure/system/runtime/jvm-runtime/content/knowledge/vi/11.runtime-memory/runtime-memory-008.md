# Phân biệt vị trí của biến tham chiếu với vị trí của đối tượng

Trong Java, một biến có kiểu tham chiếu như `User user` không chứa toàn bộ đối tượng `User`. Biến giữ một **giá trị tham chiếu** dùng để truy cập đối tượng. Đối tượng và biến đang giữ tham chiếu đến nó là hai khái niệm khác nhau, có thể nằm ở những vùng lưu trữ khác nhau và có vòng đời khác nhau.

Sự phân biệt này giúp hiểu vì sao hai biến có thể cùng trỏ đến một đối tượng, vì sao gán lại tham số không làm biến phía gọi đổi theo, vì sao một object vẫn sống dù biến cục bộ đã ra khỏi phạm vi, và vì sao GC có thể thu hồi object khi không còn đường tham chiếu từ GC roots.

Trong mô hình runtime của JVM, object và array được cấp phát trong heap dùng chung giữa các luồng; mỗi luồng có Java stack riêng với frame chứa local variable array và operand stack. Nhưng không nên hiểu các mô tả logic này như một sơ đồ địa chỉ vật lý cố định: JIT có thể giữ giá trị trong register, loại bỏ object allocation hoặc tối ưu cách biểu diễn mà vẫn bảo toàn ngữ nghĩa Java.

## 1. Biến tham chiếu và đối tượng là hai thứ khác nhau

Xét đoạn mã:

~~~java
User user = new User("An");
~~~

Có hai việc diễn ra:

1. `new User("An")` tạo một đối tượng `User` và khởi tạo trạng thái của nó.
2. Giá trị tham chiếu đến đối tượng được gán vào biến `user`.

Biến `user` không phải chính đối tượng. Nó chỉ giữ giá trị cho phép chương trình truy cập đối tượng. Nếu gán giá trị tham chiếu đó sang biến khác, hai biến có thể cùng truy cập một object:

~~~java
User first = new User("An");
User second = first;

second.rename("Binh");
System.out.println(first.name()); // Binh
~~~

Phép gán `second = first` sao chép giá trị tham chiếu. Nó không tạo object thứ hai và cũng không sao chép các field của object. Cả hai biến đều tham chiếu đến cùng một instance.

~~~mermaid
flowchart LR
    A["Biến first"] --> O["Một đối tượng User<br/>name = Binh"]
    B["Biến second"] --> O
~~~

Đây là mô hình khái niệm. Mũi tên biểu diễn quan hệ tham chiếu, không phải địa chỉ bộ nhớ mà chương trình Java có thể đọc trực tiếp.

## 2. Vị trí logic của biến và object trong JVM

JVM định nghĩa các vùng dữ liệu runtime với vai trò khác nhau:

- **Java Virtual Machine Stack:** mỗi luồng có stack riêng. Mỗi lần gọi phương thức tạo một frame logic.
- **Frame:** chứa local variable array, operand stack và thông tin hỗ trợ liên kết runtime.
- **Heap:** vùng dữ liệu runtime dùng chung, nơi object và array được cấp phát theo mô hình JVM.
- **Method area:** vùng logic chứa dữ liệu theo lớp như cấu trúc lớp, runtime constant pool, dữ liệu field và method. Cách triển khai vật lý phụ thuộc JVM.

Ví dụ:

~~~java
class User {
    String name;
}

static void greet() {
    User user = new User();
    user.name = "An";
}
~~~

Trong mô hình đơn giản:

| Thành phần | Vị trí logic thường gặp |
|---|---|
| Biến cục bộ `user` | Slot trong local variable array của frame `greet` |
| Object `User` | Heap |
| Field `name` | Bên trong object `User` trên heap |
| String object `"An"` | Object String; literal có thể được intern và dùng chung |
| Tham chiếu từ field `name` | Nằm trong object `User`, trỏ đến String object |

~~~mermaid
flowchart TB
    subgraph T["Java stack của luồng hiện tại"]
      F["Frame greet()"]
      L["Local variable array<br/>slot user: reference"]
      F --> L
    end
    subgraph H["Heap dùng chung"]
      U["User object<br/>field name: reference"]
      S["String object<br/>nội dung An"]
      U --> S
    end
    L --> U
~~~

Biến cục bộ tham chiếu đến object trong heap. Object lại có thể chứa field tham chiếu đến object khác. Kết quả là một đồ thị object được nối với nhau bằng các giá trị tham chiếu.

## 3. Biến tham chiếu có thể được lưu ở nhiều nơi

Không phải mọi biến tham chiếu đều nằm trong Java stack. Vị trí logic phụ thuộc nơi khai báo biến:

| Loại biến tham chiếu | Nơi lưu giá trị tham chiếu theo mô hình JVM |
|---|---|
| Biến cục bộ trong phương thức | Local variable array của frame hiện tại |
| Tham số phương thức | Local variable array của frame được gọi |
| Field instance | Bên trong object chứa field đó, thường trên heap |
| Phần tử của mảng tham chiếu | Bên trong array object trên heap |
| Field static | Dữ liệu gắn với lớp/interface trong vùng dữ liệu runtime của lớp; cách lưu vật lý tùy JVM |

Ví dụ:

~~~java
class Session {
    static User currentUser; // static reference

    User owner;              // instance reference

    void update(User next) { // parameter reference
        User local = next;   // local reference
        owner = local;
    }
}
~~~

- `currentUser` là tham chiếu static thuộc lớp `Session`.
- `owner` là field của mỗi object `Session`.
- `next` là tham số trong frame của `update`.
- `local` là biến cục bộ trong frame đó.

Các giá trị tham chiếu có thể cùng trỏ đến một object, dù bản thân chúng được lưu ở những vị trí logic khác nhau.

### 3.1. Field primitive và field reference

Field primitive lưu giá trị primitive. Field reference lưu giá trị tham chiếu:

~~~java
class Order {
    long id;
    double total;
    Customer customer;
}
~~~

Trong object `Order`, các field `id` và `total` chứa dữ liệu primitive; field `customer` chứa giá trị tham chiếu đến một object `Customer` hoặc `null`. Không có object Customer nào tự động được tạo chỉ vì field reference được khai báo.

### 3.2. Array reference và array object

~~~java
User[] users = new User[3];
~~~

Biến `users` giữ tham chiếu đến một array object trên heap. Ba phần tử ban đầu là `null`, vì array reference được khởi tạo với giá trị mặc định:

~~~text
users ──> User[] object
          [ null, null, null ]
~~~

Khi gán:

~~~java
users[0] = new User("An");
~~~

một User object mới được tạo; phần tử `users[0]` lưu tham chiếu đến object đó. Array và từng User object là những object riêng biệt.

## 4. Primitive variable và reference variable

Java có hai nhóm kiểu dữ liệu:

- **Primitive types:** `boolean`, `byte`, `short`, `char`, `int`, `long`, `float`, `double`.
- **Reference types:** class, interface, array và các kiểu tham chiếu khác.

Primitive variable lưu giá trị primitive. Reference variable lưu giá trị tham chiếu hoặc `null`.

~~~java
int count = 10;
User user = new User("An");
~~~

Với `count`, giá trị 10 nằm trong slot cục bộ (hoặc nơi lưu do JVM tối ưu). Với `user`, slot chứa giá trị tham chiếu; trạng thái của User object nằm trong object được tham chiếu.

### So sánh

| Đặc điểm | Primitive variable | Reference variable |
|---|---|---|
| Giá trị lưu | Giá trị primitive | Tham chiếu hoặc `null` |
| Có object riêng không? | Không | Không; object là thực thể riêng |
| Có thể truy cập member bằng dấu chấm? | Không | Có nếu tham chiếu khác `null` |
| Gán sang biến khác | Sao chép giá trị primitive | Sao chép giá trị tham chiếu |
| Có thể gây aliasing object? | Không | Có, khi nhiều biến cùng tham chiếu một object |

Một wrapper như `Integer` là object reference type, khác với `int`. Autoboxing có thể làm mã nguồn trông giống primitive, nhưng giá trị wrapper vẫn là object theo ngữ nghĩa Java.

## 5. Gán reference không sao chép object

Xét:

~~~java
class Counter {
    int value;
}

Counter a = new Counter();
a.value = 1;

Counter b = a;
b.value = 2;
~~~

Sau phép gán `b = a`, cả hai biến cùng tham chiếu một Counter object:

~~~text
a ─┐
   ├──> Counter object { value = 2 }
b ─┘
~~~

Nếu muốn hai object độc lập, phải tạo object mới và sao chép trạng thái theo nhu cầu:

~~~java
Counter copy = new Counter();
copy.value = a.value;
~~~

Sau đó `a` và `copy` tham chiếu hai object khác nhau. Với object phức tạp, sao chép nông (shallow copy) có thể vẫn chia sẻ các object con; cần xác định rõ hợp đồng copy.

## 6. Java luôn truyền tham số theo giá trị

Java sử dụng **pass-by-value**. Khi gọi phương thức, giá trị của đối số được sao chép vào tham số của phương thức.

Với primitive, bản sao là giá trị primitive:

~~~java
static void increment(int number) {
    number++;
}

public static void main(String[] args) {
    int count = 10;
    increment(count);
    System.out.println(count); // 10
}
~~~

Với object, bản sao là giá trị tham chiếu:

~~~java
static void rename(User user) {
    user.name = "Binh";
}

public static void main(String[] args) {
    User original = new User("An");
    rename(original);
    System.out.println(original.name); // Binh
}
~~~

Caller và callee giữ hai bản sao của cùng giá trị tham chiếu, vì vậy cả hai truy cập cùng object. Phương thức thay đổi trạng thái object nên caller nhìn thấy thay đổi.

Nhưng nếu phương thức gán lại tham số:

~~~java
static void replace(User user) {
    user = new User("Lan");
}
~~~

thì chỉ biến tham số trong frame callee đổi tham chiếu. Biến `original` của caller vẫn trỏ đến object cũ. Điều này chứng minh Java không truyền một biến tham chiếu theo kiểu cho phép callee thay đổi trực tiếp biến của caller.

## 7. Vòng đời của biến tham chiếu khác vòng đời object

Biến cục bộ có phạm vi và thời gian sống gắn với phương thức hoặc block trong mã nguồn. Object có thể tiếp tục tồn tại sau khi biến cục bộ đã ra khỏi phạm vi, miễn là object vẫn reachable qua một đường tham chiếu khác.

Ví dụ:

~~~java
class UserRegistry {
    static User saved;

    static void create() {
        User local = new User("An");
        saved = local;
    }
}
~~~

Sau khi `create()` kết thúc:

- Frame của `create` được loại khỏi Java stack.
- Biến cục bộ `local` không còn là một biến đang hoạt động của frame.
- Static field `UserRegistry.saved` vẫn giữ tham chiếu đến User object.
- Object vẫn reachable và không đủ điều kiện thu gom chỉ vì phương thức đã kết thúc.

~~~mermaid
flowchart TD
    A["Trong create()"] --> B["local reference"]
    B --> O["User object"]
    D["create() return"] --> E["Frame biến mất"]
    C["saved static field"] --> O
~~~

Sơ đồ minh họa trạng thái sau khi frame kết thúc: static field vẫn giữ object sống.

## 8. GC quan tâm đến khả năng reachable, không chỉ phạm vi biến

Garbage Collector không thu gom object chỉ vì biến tạo ra nó đã ra khỏi block. GC xác định object nào còn reachable từ các **GC roots** theo quy tắc của collector.

Các nhóm root thường gặp:

- Tham chiếu từ stack frame của các luồng đang hoạt động, khi giá trị còn live.
- Static reference của lớp đang sống.
- JNI global reference.
- Một số tham chiếu nội bộ JVM và thread.

Ví dụ:

~~~java
User user = new User("An");
user = null;
~~~

Sau phép gán `null`, biến `user` không còn trỏ đến object vừa tạo. Nếu không còn bất kỳ đường tham chiếu mạnh nào khác từ GC roots đến object, object có thể trở thành eligible for garbage collection.

Không thể kết luận object sẽ được thu gom ngay. GC quyết định thời điểm và collector có thể không chạy ngay sau khi biến được gán `null`.

### 8.1. Object không còn được tham chiếu nhưng biến khác vẫn sống

~~~java
User first = new User("An");
User second = first;

first = null;
~~~

Object vẫn reachable qua `second`. Gán `first = null` chỉ xóa một đường tham chiếu; không làm object bị thu gom.

### 8.2. Chu trình tham chiếu vẫn có thể được thu gom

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

Hai object tham chiếu lẫn nhau, nhưng nếu không có đường từ GC root đến chu trình thì cả hai vẫn có thể được thu gom. GC tracing không chỉ dựa trên reference count; một chu trình tự nó không giữ object sống.

## 9. Reference không phải địa chỉ vật lý mà Java có thể thao tác

Ở mức ngôn ngữ, Java không định nghĩa reference là một con trỏ C có thể cộng trừ hoặc dereference tùy ý. Reference là giá trị trừu tượng do JVM quản lý.

Trong một implementation cụ thể, reference có thể được biểu diễn bằng địa chỉ, handle hoặc dạng mã hóa khác. HotSpot có thể dùng compressed ordinary object pointers (compressed oops) trong một số cấu hình. Đây là chi tiết implementation, không phải hợp đồng ngôn ngữ.

Hệ quả:

- Không dùng `System.identityHashCode(object)` như địa chỉ bộ nhớ. Giá trị này là identity hash code, không phải địa chỉ vật lý.
- Không giả định hai object liên tiếp trong source hoặc trong heap sẽ có địa chỉ theo thứ tự tạo.
- Không lưu một địa chỉ native tự suy ra từ reference rồi dùng sau GC.
- Không giả định reference giữ nguyên bit pattern khi GC di chuyển object.

Một số garbage collector có thể di chuyển object để gom vùng nhớ. JVM cập nhật các tham chiếu cần thiết để chương trình Java tiếp tục quan sát đúng object. Mã Java không cần tự sửa reference sau khi object di chuyển.

## 10. Object layout và field reference

Một object thường có phần header và vùng lưu field. Cấu trúc chính xác phụ thuộc JVM, kiến trúc CPU, alignment, compressed pointers và các tùy chọn runtime.

Mô hình minh họa:

~~~text
Object User
+-------------------------------+
| Object header                 |
|  - mark / identity metadata   |
|  - class metadata reference   |
+-------------------------------+
| field name: reference         | ----> String object
+-------------------------------+
| field age: int                |
+-------------------------------+
| padding / alignment (if any)  |
+-------------------------------+
~~~

Reference field nằm trong object chứa nó; object đích là một object riêng. Field primitive lưu giá trị primitive trực tiếp trong layout của object theo quy tắc triển khai.

Không nên dựa vào một kích thước object cụ thể nếu chưa xác định JDK, JVM, kiến trúc và cấu hình. Nếu cần đo object layout trong HotSpot, có thể dùng công cụ như JOL (Java Object Layout) trong môi trường kiểm thử.

## 11. Static reference và instance reference

Hai biến tham chiếu có thể cùng giữ một object nhưng có ảnh hưởng khác nhau đến vòng đời:

~~~java
class Cache {
    static User shared; // static reference
}

class Request {
    User current;       // instance reference
}
~~~

- `Cache.shared` gắn với lớp Cache và có thể giữ object sống trong thời gian lớp/đường tham chiếu đó còn tồn tại.
- `Request.current` thuộc một instance Request; object User có thể được thu gom khi Request và các đường tham chiếu khác không còn reachable.

Static cache là nguồn gây memory leak thường gặp nếu ứng dụng lưu object mà không có chính sách loại bỏ. Tuy nhiên, static field không mặc nhiên là leak; vấn đề nằm ở việc tham chiếu được giữ lâu hơn nhu cầu.

Với ứng dụng plugin hoặc class loader động, static field trong lớp sống lâu có thể giữ object thuộc class loader con, từ đó ngăn class loader cũ được thu hồi.

## 12. Local variable không nhất thiết tồn tại thành ô nhớ vật lý

Mô hình JVM mô tả local variable array và operand stack để giải thích bytecode. Nhưng sau JIT compilation, JVM có thể:

- Giữ giá trị local trong CPU register.
- Gộp nhiều thao tác hoặc loại bỏ biến trung gian.
- Inline phương thức, khiến frame vật lý không còn tương ứng một-một với frame bytecode.
- Xác định một local reference không còn live trước khi phương thức kết thúc.

Vì vậy, “biến nằm trong stack” nên hiểu là vị trí logic trong mô hình thực thi JVM, không phải lời khẳng định mọi biến luôn có một ô nhớ cố định trong native stack.

### 12.1. Escape analysis và scalar replacement

JIT có thể phân tích object có thoát khỏi phạm vi sử dụng hay không. Nếu object không thoát và các điều kiện tối ưu phù hợp, JVM có thể loại bỏ allocation thực tế và thay object bằng các giá trị field riêng lẻ. Kỹ thuật này gọi là **scalar replacement**.

Ví dụ:

~~~java
class Point {
    int x;
    int y;
}

static int distanceSquared() {
    Point point = new Point();
    point.x = 3;
    point.y = 4;
    return point.x * point.x + point.y * point.y;
}
~~~

Nếu JIT chứng minh object `Point` không thoát khỏi phương thức và không có quan sát nào yêu cầu object thực sự tồn tại, nó có thể thay các field bằng scalar values và loại bỏ allocation.

Điều này không có nghĩa Java bảo đảm object được cấp phát trên stack. Mô hình JVM định nghĩa heap là vùng dùng để cấp phát object và array; tuy nhiên, JIT có thể loại bỏ một allocation nếu object không thể được quan sát như một object riêng biệt. Đối với HotSpot, escape analysis thường hỗ trợ scalar replacement. Không nên mặc định rằng mọi object local sẽ được stack allocate.

## 13. Ví dụ tổng hợp: nhiều biến, một object

~~~java
class Profile {
    String name;

    Profile(String name) {
        this.name = name;
    }
}

public class ReferenceDemo {
    static Profile cached;

    static void update(Profile input) {
        Profile local = input;
        local.name = "Updated";
    }

    public static void main(String[] args) {
        Profile first = new Profile("Original");
        Profile second = first;

        update(second);
        cached = first;
        second = null;

        System.out.println(first.name); // Updated
        System.out.println(cached.name); // Updated
    }
}
~~~

Phân tích từng bước:

1. `new Profile("Original")` tạo một Profile object.
2. `first` giữ tham chiếu đến object đó.
3. `second = first` sao chép giá trị tham chiếu; hai biến cùng trỏ đến object.
4. Khi gọi `update(second)`, giá trị tham chiếu được sao chép vào tham số `input`.
5. `local = input` tạo thêm một biến tham chiếu cùng trỏ đến object.
6. `local.name = "Updated"` thay đổi field trên object dùng chung.
7. `cached = first` lưu tham chiếu vào static field.
8. `second = null` chỉ xóa tham chiếu trong biến second; first và cached vẫn trỏ đến object.

~~~mermaid
flowchart TB
    subgraph L["Các biến tham chiếu"]
      A["first"]
      B["second = null"]
      C["cached (static)"]
      D["input (trong update, sau return không còn live)"]
      E["local (trong update, sau return không còn live)"]
    end
    O["Profile object<br/>name = Updated"]
    A --> O
    C --> O
    D -. "trong lúc update chạy" .-> O
    E -. "trong lúc update chạy" .-> O
~~~

Sau khi `update` kết thúc, `input` và `local` không còn thuộc frame hoạt động. `first` và `cached` vẫn giữ object reachable. `second` đã là `null`.

## 14. Quan sát reference và object bằng debugger, heap dump

Khi điều tra memory issue, cần phân biệt:

- Biến nào đang giữ reference?
- Object nào đang được tham chiếu?
- Object có đường đi nào từ GC root?
- Một reference nằm ở local, static field, instance field, array hay JNI global reference?
- Object có thực sự cần tồn tại lâu đến vậy không?

### 14.1. Debugger

Trong IDE debugger:

1. Đặt breakpoint sau lệnh `new`.
2. Quan sát biến local và giá trị field của object.
3. Gán hoặc step qua lệnh `second = first`.
4. Mở object inspector để thấy hai biến tham chiếu cùng một instance.
5. Step qua phép gán field để thấy trạng thái object thay đổi qua cả hai alias.

Debugger thường hiển thị object ID hoặc nội dung object theo cách riêng của IDE. Không diễn giải ID đó như địa chỉ bộ nhớ.

### 14.2. Heap dump

Có thể tạo heap dump từ tiến trình HotSpot bằng:

~~~bash
jcmd <pid> GC.heap_dump ./heap.hprof
~~~

Trong Eclipse Memory Analyzer (MAT) hoặc công cụ tương đương:

- Tìm class và instance cần điều tra.
- Xem outgoing references để thấy object đang giữ những object nào.
- Xem incoming references để thấy ai đang giữ object.
- Dùng Path to GC Roots để tìm đường tham chiếu từ root.
- Dùng dominator tree để xác định object hoặc collection đang giữ phần lớn heap.

Heap dump thể hiện object graph tại thời điểm chụp. Nó không phải ảnh chụp đầy đủ mọi biến local đang tồn tại trong mọi register; cách biểu diễn và mức thông tin phụ thuộc định dạng dump và JVM.

### 14.3. Thread dump và JFR

Thread dump giúp xác định luồng đang thực thi phương thức nào, đang giữ monitor nào hoặc đang chờ tài nguyên nào. Nó hữu ích để tìm đường giữ object qua thread hoặc task đang chạy, nhưng không thay thế heap dump khi cần xem toàn bộ object graph.

Java Flight Recorder có thể cung cấp dữ liệu allocation, GC, thread và hoạt động runtime theo cấu hình recording. JFR hữu ích để phát hiện allocation rate cao, object được tạo nhiều hoặc thời điểm GC tăng, trong khi heap dump hữu ích để xác định object còn sống và đường tham chiếu giữ chúng.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Biến `user` chính là User object | Biến giữ giá trị tham chiếu; object là thực thể riêng. |
| `second = first` tạo bản sao object | Phép gán sao chép giá trị tham chiếu; cả hai có thể cùng trỏ đến một object. |
| Mọi reference variable đều nằm trên stack | Local/parameter có vị trí logic trong frame; field và array element nằm trong object; static reference gắn với lớp. |
| Mọi object luôn được cấp phát vật lý trên heap | Heap là mô hình runtime; JIT có thể loại allocation bằng tối ưu nếu ngữ nghĩa cho phép. |
| Gán một biến thành `null` sẽ thu gom object | Object vẫn sống nếu còn đường tham chiếu từ GC root khác. |
| Chu trình tham chiếu không thể được thu gom | Chu trình không reachable từ root vẫn có thể được GC thu gom. |
| Java reference luôn là raw pointer ổn định | Reference là giá trị trừu tượng; implementation có thể mã hóa hoặc cập nhật khi GC di chuyển object. |
| `identityHashCode` là địa chỉ object | Đây là identity hash code, không phải địa chỉ vật lý. |
| Java truyền object bằng tham chiếu | Java truyền bản sao của giá trị tham chiếu theo cơ chế pass-by-value. |
| Local biến mất thì object cũng biến mất | Object có thể tiếp tục sống qua static field, field khác, array, thread hoặc JNI reference. |

## Ghi nhớ

Biến tham chiếu và object là hai thực thể khác nhau. Biến giữ giá trị tham chiếu; object giữ trạng thái và các field. Local reference và parameter có vị trí logic trong frame, instance reference nằm trong object chứa field, array reference nằm trong array object, còn static reference gắn với dữ liệu runtime của lớp. Object và array được mô hình JVM đặt trong heap dùng chung.

Java truyền tham số theo giá trị. Khi truyền object, giá trị được sao chép là reference nên caller và callee có thể cùng thay đổi object, nhưng gán lại tham số không đổi biến caller. GC xác định object còn sống qua đường đi từ GC roots, không chỉ dựa trên phạm vi biến hoặc số lượng tham chiếu. Khi điều tra memory, hãy xác định cả nơi lưu reference lẫn object mà nó trỏ đến, sau đó dùng heap dump và Path to GC Roots để tìm đường giữ object sống.
