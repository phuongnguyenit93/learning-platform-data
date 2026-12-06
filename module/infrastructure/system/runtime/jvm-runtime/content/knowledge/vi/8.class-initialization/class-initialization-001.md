# Những thao tác kích hoạt khởi tạo lớp hoặc interface

Trong Java, một lớp có thể đã được nạp và liên kết nhưng vẫn chưa được khởi tạo. Khởi tạo lớp là thời điểm JVM thực thi các biểu thức khởi tạo trường **static** và các khối **static** của lớp. Với interface, JVM thực thi các biểu thức khởi tạo trường của interface. Những thao tác này có thể tạo kết nối, đọc cấu hình, đăng ký thành phần hoặc khởi tạo bộ đệm, vì vậy hiểu chính xác lúc nào chúng chạy rất quan trọng khi phân tích hành vi runtime.

Quy tắc cốt lõi là: **một lớp hoặc interface chỉ được khởi tạo khi có thao tác sử dụng chủ động (active use) theo quy định của Java**. Việc nhắc đến tên kiểu hoặc nạp bytecode của kiểu đó chưa chắc đã khởi tạo nó. Các quy tắc chính được mô tả trong JLS §12.4.1; ở mức JVM, chúng được thực thi theo cơ chế khởi tạo kiểu trong JVMS §5.5.

## 1. Phân biệt nạp lớp, liên kết và khởi tạo

Ba giai đoạn này có mục đích khác nhau:

| Giai đoạn | JVM thực hiện | Có chạy mã khởi tạo static không? |
|---|---|---|
| Nạp lớp (loading) | Tìm bytecode và tạo biểu diễn Class cho kiểu | Không |
| Liên kết (linking) | Kiểm tra bytecode, chuẩn bị vùng lưu trữ cho trường static, và có thể phân giải tham chiếu | Không |
| Khởi tạo (initialization) | Thực thi các biểu thức khởi tạo trường static và khối static theo thứ tự trong mã nguồn | Có |

Trong giai đoạn chuẩn bị của linking, JVM cấp vùng lưu trữ cho các trường static và gán giá trị mặc định như 0, false hoặc null. Giá trị được gán bởi biểu thức khởi tạo trong mã Java chỉ được thiết lập khi lớp thực sự khởi tạo.

Ví dụ:

~~~java
class Cache {
    static int capacity = 128;

    static {
        System.out.println("Cache initialized");
    }
}
~~~

Việc JVM nạp Cache không tự in ra thông báo. Thông báo chỉ xuất hiện khi một thao tác kích hoạt khởi tạo Cache xảy ra. Khi khởi tạo bắt đầu, JVM thực thi các biểu thức khởi tạo trường và khối static theo thứ tự văn bản trong thân lớp.

Có thể hình dung luồng tổng quát như sau:

~~~mermaid
flowchart TD
    A["Nạp lớp"] --> B["Liên kết"]
    B --> C{"Có thao tác sử dụng chủ động?"}
    C -- "Chưa" --> D["Lớp có thể vẫn chưa được khởi tạo"]
    C -- "Có" --> E["Khởi tạo superclass và các superinterface cần thiết"]
    E --> F["Chạy bộ khởi tạo của kiểu"]
    F --> G["Tiếp tục thao tác gọi, đọc, ghi hoặc tạo đối tượng"]
~~~

## 2. Những thao tác kích hoạt khởi tạo một class

Theo JLS §12.4.1, một class được khởi tạo ngay trước lần đầu tiên xảy ra một trong các thao tác sau.

### 2.1. Tạo một đối tượng của class

Khi chương trình tạo instance bằng toán tử **new**, class của đối tượng phải được khởi tạo trước khi JVM tạo đối tượng và gọi constructor.

~~~java
class ConnectionPool {
    static {
        System.out.println("ConnectionPool initialized");
    }

    ConnectionPool() {
        System.out.println("ConnectionPool constructor");
    }
}

ConnectionPool pool = new ConnectionPool();
~~~

Kết quả:

~~~text
ConnectionPool initialized
ConnectionPool constructor
~~~

Khởi tạo class xảy ra trước khi constructor chạy. Nếu class chưa được khởi tạo, JVM cũng xử lý superclass và các superinterface có default method theo quy tắc ở phần sau.

Tạo một mảng có phần tử thuộc kiểu class không tương đương với tạo instance của class đó:

~~~java
ConnectionPool[] pools = new ConnectionPool[10];
~~~

Dòng này tạo một mảng chứa các tham chiếu ConnectionPool, không tạo đối tượng ConnectionPool; vì vậy nó không tự kích hoạt khởi tạo ConnectionPool.

### 2.2. Gọi một static method được khai báo trong class

Khi một static method được gọi, class hoặc interface **khai báo method đó** phải được khởi tạo trước khi thân method được thực thi.

~~~java
class Metrics {
    static {
        System.out.println("Metrics initialized");
    }

    static void record() {
        System.out.println("recording");
    }
}

Metrics.record();
~~~

Kết quả:

~~~text
Metrics initialized
recording
~~~

Điểm cần chú ý là kiểu dùng ở vế gọi không nhất thiết là kiểu khai báo method. Static method có thể được truy cập qua tên subclass nếu Java cho phép kế thừa method đó, nhưng thao tác vẫn khởi tạo kiểu thực sự khai báo method.

~~~java
class Base {
    static {
        System.out.println("Base initialized");
    }

    static void ping() {}
}

class Derived extends Base {
    static {
        System.out.println("Derived initialized");
    }
}

Derived.ping();
~~~

Lời gọi trên dùng method ping được khai báo trong Base, do đó nó kích hoạt Base. Nó không tự kích hoạt Derived chỉ vì tên Derived xuất hiện ở vế gọi.

### 2.3. Gán một static field được khai báo trong class

Gán giá trị cho một static field là thao tác sử dụng chủ động. Class khai báo field phải được khởi tạo trước khi phép gán được thực hiện.

~~~java
class RuntimeConfig {
    static {
        System.out.println("RuntimeConfig initialized");
    }

    static int timeout;
}

RuntimeConfig.timeout = 5000;
~~~

Trước khi phép gán cập nhật timeout, JVM khởi tạo RuntimeConfig. Quy tắc này áp dụng cho thao tác ghi vào static field, kể cả khi phép ghi xuất hiện trong một method khác.

### 2.4. Đọc hoặc sử dụng một static field không phải constant variable

Đọc một static field cũng kích hoạt khởi tạo class khai báo field đó, trừ trường hợp field là **constant variable** theo định nghĩa của Java.

~~~java
class FeatureFlags {
    static {
        System.out.println("FeatureFlags initialized");
    }

    static boolean enabled = true;
}

boolean current = FeatureFlags.enabled;
~~~

Đọc FeatureFlags.enabled kích hoạt khởi tạo FeatureFlags vì enabled không phải constant variable.

Một constant variable phải là biến final có kiểu nguyên thủy hoặc String, được khởi tạo bằng constant expression. Ví dụ:

~~~java
class Protocol {
    static {
        System.out.println("Protocol initialized");
    }

    static final int PORT = 8080;
    static final String NAME = "HTTP";
    static final Integer RETRIES = 3;
    static final String VERSION = new String("1");
}
~~~

| Field | Constant variable? | Đọc field có kích hoạt khởi tạo Protocol? |
|---|---:|---:|
| PORT | Có | Không |
| NAME | Có | Không |
| RETRIES | Không, vì kiểu là Integer | Có |
| VERSION | Không, vì biểu thức tạo đối tượng String không phải constant expression | Có |

Compiler thường thay việc đọc constant variable bằng chính giá trị hằng trong bytecode của lớp sử dụng nó. Vì vậy, khi chương trình đọc Protocol.PORT, bytecode thường không cần truy cập field lúc runtime và không kích hoạt khởi tạo Protocol.

Từ khóa final một mình không đủ để biến field thành constant variable. Kiểu field và biểu thức khởi tạo đều phải đáp ứng định nghĩa trên.

### 2.5. Thực thi một câu lệnh assert nằm trong top-level class

JLS còn quy định rằng một top-level class được khởi tạo khi một câu lệnh assert nằm về mặt từ vựng bên trong class đó được thực thi.

Đây là quy tắc đặc biệt ít gặp hơn các thao tác new, gọi static method hoặc truy cập static field. Không nên dùng assert như một cơ chế điều khiển side effect hay thay thế cho khởi tạo tường minh.

## 3. Những thao tác kích hoạt khởi tạo interface

Interface cũng có trạng thái khởi tạo riêng. Tuy nhiên, interface không thể được tạo instance trực tiếp, và các field khai báo trong interface mặc định là public static final. Những cách sử dụng thường gặp kích hoạt khởi tạo interface là:

- Gọi static method được khai báo trong interface.
- Đọc field được khai báo trong interface nếu field đó không phải constant variable.
- Khởi tạo một class có superinterface khai báo default method; quy tắc này được trình bày ở mục 3.2.

Ví dụ về static method và field của interface:

~~~java
interface Registry {
    int SIZE = initialize();

    static int initialize() {
        System.out.println("Registry initialized");
        return 10;
    }

    static void refresh() {
        System.out.println("refresh");
    }
}

Registry.refresh();
~~~

Lời gọi Registry.refresh() kích hoạt khởi tạo Registry trước khi chạy method. Biểu thức khởi tạo field SIZE được thực thi trong quá trình đó.

Nếu một interface chỉ khai báo constant variable, đọc hằng số đó không tự khởi tạo interface. Quy tắc constant variable áp dụng cho field của interface giống như field của class.

### 3.1. Khởi tạo một interface không tự khởi tạo các superinterface

Đây là điểm khác biệt quan trọng giữa khởi tạo class và khởi tạo interface.

Khi một interface được khởi tạo trực tiếp, JVM không tự động khởi tạo các superinterface của nó. Ví dụ:

~~~java
final class InitLog {
    static int mark(String name) {
        System.out.println(name + " initialized");
        return 1;
    }
}

interface RootApi {
    int ROOT_VALUE = InitLog.mark("RootApi");
}

interface ChildApi extends RootApi {
    int CHILD_VALUE = InitLog.mark("ChildApi");
}
~~~

Nếu thực hiện:

~~~java
System.out.println(ChildApi.CHILD_VALUE);
System.out.println(RootApi.ROOT_VALUE);
~~~

Lần đọc ChildApi.CHILD_VALUE chỉ khởi tạo ChildApi; nó không tự khởi tạo RootApi. Khi dòng đọc RootApi.ROOT_VALUE chạy, RootApi mới được khởi tạo.

Cần phân biệt kiểu khai báo field với kiểu được viết ở vế trái của biểu thức. Nếu field được kế thừa từ một interface cha, field đó vẫn được khai báo trong interface cha. Truy cập field qua tên interface con sẽ kích hoạt interface thực sự khai báo field nếu field cần khởi tạo.

### 3.2. Khởi tạo class sẽ khởi tạo các superinterface có default method

Trước khi một class được khởi tạo, JVM khởi tạo superclass của nó và các superinterface (trực tiếp hoặc gián tiếp) có khai báo default method. Những interface này được xử lý trước khi JVM chạy các biểu thức khởi tạo và khối static của class.

~~~java
interface HasDefaultMethod {
    int READY = InitLog.mark("HasDefaultMethod");

    default void run() {
        System.out.println("run");
    }
}

interface MarkerOnly {
    int READY = InitLog.mark("MarkerOnly");
}

class Worker implements HasDefaultMethod, MarkerOnly {
    static {
        System.out.println("Worker initialized");
    }
}
~~~

Khi thực hiện:

~~~java
Worker worker = new Worker();
~~~

JVM khởi tạo HasDefaultMethod trước Worker, vì HasDefaultMethod khai báo một default method. MarkerOnly không được khởi tạo chỉ vì Worker implements interface này, bởi MarkerOnly không khai báo default method.

Kết quả liên quan đến các thông báo trong ví dụ:

~~~text
HasDefaultMethod initialized
Worker initialized
~~~

Quy tắc này cũng xét các superinterface ở những cấp cha sâu hơn trong cây kế thừa interface. JVM không khởi tạo tất cả interface mà class implements một cách vô điều kiện.

Có thể ghi nhớ hai trường hợp:

- Khởi tạo trực tiếp interface I: không tự khởi tạo các superinterface của I.
- Khởi tạo class C: khởi tạo superclass và các superinterface của C có khai báo default method trước khi khởi tạo C.

## 4. Những thao tác không tự kích hoạt khởi tạo

Nhiều thao tác khiến JVM cần biết thông tin về một kiểu nhưng không phải active use. Chúng có thể dẫn đến việc nạp hoặc phân giải kiểu mà không chạy mã khởi tạo.

| Thao tác | Ví dụ | Kết quả |
|---|---|---|
| Lấy class literal | Widget.class | Không tự khởi tạo Widget |
| Tạo mảng của kiểu | new Widget[10] | Không tự khởi tạo Widget |
| Ép kiểu hoặc kiểm tra kiểu | (Widget) value, value instanceof Widget | Không tự khởi tạo Widget |
| Nạp class bằng class loader | loader.loadClass("app.Widget") | Nạp class nhưng không tự khởi tạo |
| Gọi Class.forName với cờ false | Class.forName(name, false, loader) | Không khởi tạo class |
| Đọc constant variable | Widget.DEFAULT_SIZE | Không tự khởi tạo class khai báo hằng |

Hai cách dùng Class.forName cần được phân biệt rõ:

~~~java
Class.forName("app.Widget");
~~~

Overload một tham số khởi tạo class theo mặc định. Trong khi đó:

~~~java
Class.forName("app.Widget", false, loader);
~~~

Nạp class bằng class loader được chỉ định nhưng không yêu cầu JVM khởi tạo class. Tham số boolean là lựa chọn quan trọng khi một framework muốn kiểm tra hoặc khám phá kiểu trước khi quyết định có sử dụng nó hay không.

Các API reflection cũng tuân theo quy tắc active use khi thực sự thực hiện thao tác tương ứng. Ví dụ, gọi một static method qua Method.invoke, đọc hoặc ghi static field qua Field.get/Field.set, hay tạo instance qua Constructor.newInstance có thể kích hoạt khởi tạo kiểu khai báo thành phần đó. Chỉ lấy metadata của một class không đồng nghĩa với việc mọi static initializer của class sẽ chạy.

## 5. Nhìn từ bytecode và JVM

Ở mức bytecode, các instruction thường gắn với active use gồm:

| Bytecode instruction | Thao tác Java thường tạo ra | Kiểu cần được khởi tạo |
|---|---|---|
| new | new C() | Class C |
| invokestatic | C.run() | Class hoặc interface khai báo method được phân giải |
| getstatic | Đọc C.value | Class hoặc interface khai báo field được phân giải |
| putstatic | Gán C.value = ... | Class hoặc interface khai báo field được phân giải |

JVM khởi tạo kiểu cần thiết trước khi thực hiện instruction tương ứng. Khi phân giải tham chiếu field hoặc method, kiểu khai báo thực sự có thể khác kiểu được ghi trong mã nguồn. Đây là lý do Child.value có thể khởi tạo Parent nếu field value được khai báo trong Parent.

Với constant variable, compiler Java thường đưa giá trị hằng trực tiếp vào bytecode của lớp sử dụng. Khi đó không có instruction getstatic cho lần đọc hằng số thông thường. Đây là cách bytecode thực hiện ngoại lệ constant variable trong JLS.

Class literal như C.class được biểu diễn bằng việc lấy đối tượng Class tương ứng, không phải instruction tạo instance new và không tự khởi tạo C.

## 6. Ví dụ tổng hợp: xác định class nào được khởi tạo

Xét hai class sau:

~~~java
class Parent {
    static {
        System.out.println("Parent initialized");
    }

    static int value = 10;
    static final int LIMIT = 5;
}

class Child extends Parent {
    static {
        System.out.println("Child initialized");
    }

    static void ping() {
        System.out.println("Child.ping");
    }
}

class Fresh {
    static {
        System.out.println("Fresh initialized");
    }
}
~~~

Chạy chương trình:

~~~java
public class TriggerDemo {
    public static void main(String[] args) {
        System.out.println("A");
        Class<?> type = Child.class;

        System.out.println("B");
        System.out.println(Child.LIMIT);

        System.out.println("C");
        System.out.println(Child.value);

        System.out.println("D");
        Child.ping();

        new Fresh();
        new Child();
    }
}
~~~

Kết quả:

~~~text
A
B
5
C
Parent initialized
10
D
Child initialized
Child.ping
Fresh initialized
~~~

Giải thích theo thứ tự:

1. Child.class lấy class literal. JVM có thể nạp Child, nhưng chưa khởi tạo Child.
2. Child.LIMIT đọc constant variable được khai báo trong Parent. Compiler có thể inline giá trị 5, nên không class nào được khởi tạo bởi lần đọc này.
3. Child.value tham chiếu field được khai báo trong Parent. Vì value không phải constant variable, JVM khởi tạo Parent. Child vẫn chưa được khởi tạo.
4. Child.ping() gọi static method được khai báo trong Child. JVM khởi tạo Child; superclass Parent đã khởi tạo nên không chạy lại. Sau đó thân method mới được thực thi.
5. new Fresh() kích hoạt khởi tạo Fresh trước khi tạo instance.
6. new Child() không chạy lại static initializer của Child, vì class này đã được khởi tạo ở bước 4.

Ví dụ này cho thấy tên kiểu xuất hiện trong biểu thức không quyết định một mình class nào được khởi tạo. Cần xác định member được khai báo ở đâu và thao tác đang đọc, ghi, gọi hay tạo instance.

## 7. Khởi tạo một lần và hệ quả khi có lỗi

Trong một class loader, JVM chỉ khởi tạo một lần cho mỗi class hoặc interface runtime. Nếu nhiều luồng cùng chạm vào một class chưa khởi tạo, JVM bảo đảm chỉ một luồng thực hiện quá trình khởi tạo; các luồng khác phải chờ trạng thái khởi tạo được xác định. Vì vậy, static initializer thường được dùng để thiết lập trạng thái dùng chung.

Nếu mã khởi tạo thất bại, JVM đánh dấu class hoặc interface đó ở trạng thái khởi tạo lỗi. Lần sử dụng đầu tiên có thể nhận ExceptionInInitializerError nếu nguyên nhân là một ngoại lệ không thuộc Error; các lần active use sau có thể nhận NoClassDefFoundError vì kiểu không thể được khởi tạo thành công.

Một class cùng tên nhưng được định nghĩa bởi hai class loader khác nhau là hai kiểu runtime khác nhau. Mỗi định nghĩa có trạng thái khởi tạo riêng, nên static initializer có thể chạy một lần cho từng class loader.

## 8. Cách kiểm tra khi static initializer chạy ngoài dự kiến

Khi một log xuất hiện sớm hơn dự kiến hoặc một thao tác tưởng như chỉ đọc metadata lại kéo theo side effect, hãy lần lượt kiểm tra:

1. Xác định class hoặc interface thực sự khai báo static field hay static method được truy cập. Đừng chỉ nhìn tên kiểu ở vế trái.
2. Tìm thao tác active use đầu tiên: new, gọi static method, đọc field không phải constant variable, hoặc ghi static field.
3. Kiểm tra field có thật sự là constant variable hay không. final với kiểu Integer, hoặc String được tạo bằng new, không đáp ứng điều kiện.
4. Với interface, kiểm tra interface đó được khởi tạo trực tiếp hay được kéo vào bởi class có superinterface khai báo default method.
5. Kiểm tra class loader nếu cùng một tên class xuất hiện trong nhiều module, plugin hoặc application context.

Có thể dùng công cụ JDK để xác nhận giả thuyết:

~~~shell
# Xem bytecode của lớp gọi để tìm new, invokestatic, getstatic và putstatic
javap -c -p -v app.TriggerDemo

# JDK 9 trở lên: ghi log sự kiện khởi tạo class
java -Xlog:class+init=info app.TriggerDemo
~~~

javap giúp xác định compiler đã tạo instruction nào và có inline constant variable hay không. Log class+init giúp quan sát thứ tự khởi tạo trong JVM HotSpot. Khi đọc log, hãy đối chiếu sự kiện khởi tạo với instruction hoặc API đã kích hoạt nó.

## 9. Ghi nhớ

- Nạp hoặc liên kết một class không đồng nghĩa với khởi tạo class.
- Tạo instance, gọi static method, ghi static field hoặc đọc static field không phải constant variable là các active use chính.
- Đọc constant variable không tự khởi tạo kiểu khai báo vì compiler thường inline giá trị hằng.
- Khởi tạo một interface không tự khởi tạo superinterface của nó.
- Khởi tạo một class sẽ khởi tạo superclass và các superinterface có khai báo default method trước khi chạy static initializer của class.
- Tên kiểu được dùng trong mã nguồn không nhất thiết là kiểu được khởi tạo; hãy tìm kiểu thực sự khai báo field hoặc method.

Khi phân tích một vấn đề runtime liên quan đến static initializer, hãy xác định **thao tác active use đầu tiên** và **kiểu thực sự khai báo thành phần được sử dụng**. Hai thông tin này thường giải thích được vì sao một class hoặc interface bắt đầu khởi tạo tại thời điểm quan sát được.

