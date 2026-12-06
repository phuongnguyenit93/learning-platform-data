# Method area và runtime constant pool theo đặc tả

Khi JVM nạp một class, nó cần giữ metadata mô tả kiểu đó, các field và method, cùng những tham chiếu mà bytecode sẽ dùng khi chạy. Trong mô hình của Java Virtual Machine Specification (JVMS), vùng dữ liệu dùng chung chứa các cấu trúc theo class này được gọi là **method area**. Mỗi class hoặc interface còn có một **runtime constant pool** để biểu diễn hằng số và các tham chiếu symbol cần cho việc thực thi.

Hai khái niệm này thường bị đồng nhất với Metaspace, heap hoặc String pool. Thực tế, method area và runtime constant pool là các khái niệm trừu tượng của đặc tả JVM; Metaspace là cách HotSpot triển khai việc lưu metadata class; còn object String vẫn là object trên heap. Phân biệt đúng các lớp khái niệm giúp giải thích lỗi hết Metaspace, class loader leak, hành vi resolution và kết quả của công cụ chẩn đoán.

## 1. Method area trong mô hình JVM

JVMS định nghĩa method area là vùng dữ liệu runtime được chia sẻ giữa tất cả thread của JVM. Nó được tạo khi JVM khởi động và chứa các cấu trúc theo class hoặc interface, chẳng hạn:

- Runtime constant pool của class hoặc interface.
- Dữ liệu mô tả field và method, gồm thông tin về tên, kiểu, modifier và các cấu trúc liên quan.
- Code cho method và constructor, bao gồm các method đặc biệt phục vụ khởi tạo class, instance và interface.
- Các cấu trúc runtime khác mà JVM cần để thực hiện việc nạp, liên kết và thực thi kiểu.

Method area là vùng dùng chung, không phải một stack riêng cho từng thread. Khi nhiều thread gọi method của cùng class, chúng dùng chung metadata class và runtime constant pool; mỗi thread vẫn có JVM stack và frame riêng cho luồng thực thi của nó.

### 1.1. Method area là khái niệm trừu tượng

Đặc tả JVM mô tả những dữ liệu cần tồn tại và cách chúng được sử dụng, nhưng không bắt buộc mọi JVM phải đặt chúng tại một địa chỉ hay vùng vật lý cụ thể.

Theo JVMS:

- Method area được xem là một phần logic của heap.
- Đặc tả không quy định vị trí vật lý, bố cục chi tiết hay thuật toán cấp phát của nó.
- JVM có thể chọn cách quản lý bộ nhớ và thu hồi dữ liệu phù hợp với implementation.
- Nếu không thể đáp ứng yêu cầu cấp phát cho method area, JVM có thể ném OutOfMemoryError.

Vì vậy, khi đọc sơ đồ bộ nhớ JVM, hãy hiểu method area là vùng dữ liệu logic dùng chung. Đừng suy ra rằng nó nhất thiết là một vùng liên tục nằm bên trong Java heap của mọi implementation.

~~~mermaid
flowchart TB
    subgraph JVM["Các vùng dữ liệu runtime của JVM"]
      direction TB
      subgraph Shared["Dùng chung giữa các thread"]
        H["Heap<br/>Object và array"]
        M["Method area<br/>Metadata class và runtime constant pool"]
      end
      subgraph PerThread["Riêng từng thread"]
        S1["Java stack<br/>Frame, local variables, operand stack"]
        S2["PC register"]
        S3["Native method stack<br/>nếu JVM hỗ trợ riêng"]
      end
    end
~~~

Sơ đồ thể hiện ranh giới logic. Cách một JVM cụ thể hiện thực method area, native stack và các cấu trúc hỗ trợ có thể khác nhau.

### 1.2. Method area không phải Java stack

Tên method area dễ khiến người học liên tưởng đến stack của method. Hai vùng này có mục đích hoàn toàn khác nhau:

| Tiêu chí | Method area | Java stack |
|---|---|---|
| Phạm vi | Chia sẻ giữa các thread | Riêng từng thread |
| Nội dung | Metadata class, runtime constant pool, dữ liệu và code theo class | Frame của các lần gọi method |
| Vòng đời | Gắn với vòng đời JVM và class/class loader | Gắn với vòng đời thread và các lần gọi method |
| Khi tăng sử dụng | Nhiều class, metadata, constant pool và class loader | Nhiều thread hoặc call depth lớn |
| Lỗi thường gặp | OutOfMemoryError liên quan Metaspace trên HotSpot | StackOverflowError hoặc lỗi cấp phát stack |

Một đệ quy sâu thường làm tăng số frame trên Java stack. Việc nạp nhiều class hoặc tạo nhiều class loader thường làm tăng metadata cần lưu trong method area. Hai loại tăng trưởng này cần cách chẩn đoán khác nhau.

## 2. Method area và Metaspace trong HotSpot

Method area là khái niệm của đặc tả; **Metaspace** là cơ chế HotSpot sử dụng để lưu phần lớn class metadata trong native memory.

Từ JDK 8, HotSpot loại bỏ Permanent Generation (PermGen) và chuyển class metadata sang Metaspace. Đây là thay đổi triển khai quan trọng, nhưng không có nghĩa method area trong JVMS được định nghĩa lại thành Metaspace. Method area vẫn là abstraction của đặc tả, còn Metaspace là một cách hiện thực cụ thể của HotSpot.

### 2.1. PermGen và Metaspace

| Đặc điểm | PermGen trên HotSpot cũ | Metaspace trên HotSpot từ JDK 8 |
|---|---|---|
| Nơi lưu class metadata | Permanent Generation trong Java heap | Native memory |
| Giới hạn | Thường cấu hình bằng MaxPermSize | Có thể giới hạn bằng MaxMetaspaceSize |
| Thu hồi | Có thể thu hồi khi class được unload và GC xử lý | Gắn với class unloading và quản lý vùng native metadata |
| Lỗi thường thấy | OutOfMemoryError: PermGen space | OutOfMemoryError: Metaspace |

Việc chuyển sang Metaspace giúp metadata không còn chiếm một vùng cố định bên trong Java heap. Tuy nhiên, native memory vẫn hữu hạn. Nếu ứng dụng liên tục tạo class hoặc class loader không được thu hồi, Metaspace vẫn có thể tăng cho tới khi chạm giới hạn hoặc hệ điều hành không cấp phát thêm bộ nhớ.

### 2.2. Class metadata và đối tượng java.lang.Class

Khi JVM nạp một class, có thể nhìn thấy một đối tượng đại diện kiểu đó qua API Java:

~~~java
Class<?> type = com.example.OrderService.class;
System.out.println(type.getName());
~~~

Đối tượng Class này thường được gọi là **class mirror**. Trong HotSpot, class mirror là một object Java nằm trên heap. Metadata nội bộ mô tả class được lưu trong vùng metadata native của HotSpot.

Điều đó tạo ra hai thứ liên quan nhưng khác nhau:

- Class mirror: object Java có thể được giữ bởi biến, cache, reflection hoặc các cấu trúc ứng dụng.
- Class metadata: dữ liệu runtime của JVM mô tả class, được HotSpot quản lý trong Metaspace.

Giữ một tham chiếu tới Class mirror có thể giữ class và class loader sống, từ đó làm metadata chưa thể được thu hồi. Ngược lại, chỉ nhìn heap size không đủ để biết Metaspace đang tăng hay không.

### 2.3. Static field có nằm trong Metaspace không?

Không nên mặc định mọi dữ liệu static đều là class metadata nằm trong Metaspace. Đặc tả JVM không quy định chính xác vị trí vật lý của từng giá trị field. Trong HotSpot hiện đại, giá trị static field được gắn với class mirror trên Java heap, trong khi cấu trúc metadata mô tả field thuộc Metaspace.

Ví dụ:

~~~java
class RuntimeSettings {
    static int retryLimit = 5;
    static final String MODE = "safe";
    static Object sharedCache = new Object();
}
~~~

Class metadata mô tả tên, descriptor và modifier của các field. Giá trị runtime như retryLimit và tham chiếu sharedCache được quản lý theo cách triển khai của JVM; trên HotSpot, chúng gắn với class mirror. Object được sharedCache trỏ tới vẫn là object trên heap.

Đây là chi tiết triển khai HotSpot, không phải cam kết rằng mọi JVM phải dùng cùng bố cục.

## 3. Runtime constant pool là gì?

Mỗi class hoặc interface có một runtime constant pool. Nó được tạo từ constant pool trong class file khi JVM tạo runtime representation cho class hoặc interface.

Constant pool trong class file chứa những mục như:

- Literal số nguyên, số thực, long và double.
- String literal.
- Tên class, interface, field và method.
- Descriptor mô tả kiểu field và chữ ký method.
- Symbolic reference tới class, field và method.
- Method handle, method type, dynamic constant và invokedynamic call site.

Runtime constant pool cung cấp các giá trị và tham chiếu này cho bytecode trong quá trình thực thi. Nó được cấp phát từ method area theo mô hình của JVMS.

### 3.1. Constant pool trong class file và runtime constant pool

Hai cấu trúc liên quan chặt chẽ nhưng không nên gọi thay thế cho nhau:

| Constant pool trong class file | Runtime constant pool |
|---|---|
| Được ghi trong file .class | Được tạo khi JVM tạo runtime representation của class/interface |
| Dùng các entry có định dạng class file như CONSTANT_Class, CONSTANT_Fieldref, CONSTANT_Methodref | Biểu diễn runtime của các hằng và tham chiếu |
| Chứa symbolic reference chưa cần được phân giải | Có thể giữ kết quả resolution hoặc dữ liệu runtime tương ứng |
| Được compiler và công cụ như javap đọc trực tiếp | Được JVM sử dụng khi thực thi bytecode |

Ví dụ, class file có thể chứa một symbolic reference tới method của java.lang.String. Khi bytecode gọi method đó, JVM cần xác định tham chiếu tương ứng trong runtime. Quá trình này được gọi là **resolution**.

### 3.2. Ví dụ class file

Xét class:

~~~java
package com.example;

public class Greeting {
    public static final int VERSION = 3;
    public static final String PREFIX = "hello";

    public String greet(String name) {
        return PREFIX + name;
    }
}
~~~

Biên dịch và xem cấu trúc:

~~~shell
javac -g -d out src/com/example/Greeting.java
javap -classpath out -v -c -p com.example.Greeting
~~~

Trong output verbose, có thể thấy các mục constant pool tương ứng với:

- Tên class và superclass.
- String literal hello.
- Field reference và method reference.
- Descriptor của greet.
- Bootstrap method liên quan tới nối chuỗi nếu compiler dùng invokedynamic.

Output thực tế phụ thuộc JDK compiler. Không nên dựa vào chỉ số constant pool cố định như #7 hoặc #12; chỉ số có thể đổi khi source hoặc compiler thay đổi.

## 4. Resolution: từ symbolic reference tới tham chiếu runtime

Bytecode không nhất thiết chứa địa chỉ vật lý của class, field hay method. Thay vào đó, class file thường chứa symbolic reference mô tả tên và kiểu của thành phần cần truy cập.

Ví dụ một method gọi:

~~~java
String result = name.trim();
~~~

Bytecode có thể chứa symbolic reference tới method trim của java.lang.String, với descriptor tương ứng. Khi JVM resolution tham chiếu này, nó xác định class/interface đích và thành viên được tham chiếu theo quy tắc của JVMS.

JVMS mô tả direct reference như kết quả resolution, nhưng không bắt buộc direct reference phải là con trỏ bộ nhớ. Nó có thể là con trỏ, offset hoặc dạng biểu diễn khác tùy implementation.

### 4.1. Những loại tham chiếu thường được phân giải

| Loại tham chiếu | Nội dung cần xác định |
|---|---|
| Class/interface reference | Class hoặc interface được mô tả bởi symbolic name |
| Field reference | Field được khai báo hoặc kế thừa theo quy tắc resolution |
| Method reference | Method class được tham chiếu |
| Interface method reference | Method được tham chiếu qua interface |
| Method handle/type | Kiểu handle hoặc method type cần cho dynamic invocation |
| Dynamic constant | Giá trị runtime được tạo qua bootstrap method |
| InvokeDynamic | Call site và target được liên kết qua bootstrap method |

Resolution có thể diễn ra sớm hoặc muộn tùy JVM, miễn tuân thủ các yêu cầu về thời điểm quan sát lỗi theo đặc tả. Vì thế, không nên giả định tất cả symbolic reference được phân giải ngay khi class vừa nạp.

### 4.2. Resolution không đồng nghĩa với class initialization

Cần phân biệt các giai đoạn:

- Loading tạo runtime representation của class.
- Linking gồm verification, preparation và resolution.
- Initialization chạy các biểu thức khởi tạo static và static block theo quy tắc Java.

Resolution có thể yêu cầu JVM nạp thêm class hoặc kiểm tra kiểu. Điều đó không tự động đồng nghĩa class được khởi tạo. Class initialization xảy ra khi có active use theo JLS, chẳng hạn tạo instance, gọi static method hoặc truy cập static field không phải constant variable.

Khi phân tích log, hãy phân biệt sự kiện class load, class resolve và class init. Một class xuất hiện trong log loading chưa chắc đã chạy static initializer.

## 5. Runtime constant pool và các instruction bytecode

Một số bytecode instruction tham chiếu trực tiếp tới runtime constant pool:

| Instruction | Mục đích |
|---|---|
| ldc, ldc_w, ldc2_w | Nạp constant phù hợp từ constant pool |
| getfield, putfield | Đọc hoặc ghi instance field qua field reference |
| getstatic, putstatic | Đọc hoặc ghi static field qua field reference |
| invokevirtual | Gọi method class theo dispatch động |
| invokeinterface | Gọi method qua interface |
| invokespecial | Gọi constructor, private method hoặc lời gọi superclass đặc biệt |
| invokestatic | Gọi static method |
| invokedynamic | Gọi call site được liên kết bởi bootstrap method |
| new, anewarray, checkcast, instanceof | Dùng symbolic reference tới kiểu |

Ví dụ:

~~~java
public int readLength(String value) {
    return value.trim().length();
}
~~~

Bytecode thường cần tham chiếu tới method trim và length. Những tham chiếu này được mô tả trong constant pool của class gọi, rồi được JVM resolution khi cần.

Để xem symbolic reference:

~~~shell
javap -c -v -p -classpath out com.example.Greeting
~~~

Trong output, phần Constant pool giúp nối chỉ số của instruction với class, field hoặc method được tham chiếu. Phần Code cho biết instruction sử dụng tham chiếu đó ở vị trí nào.

## 6. Dynamic constant và invokedynamic

Các phiên bản class file hiện đại có thêm entry cho dynamic constant và invokedynamic. Chúng cho phép JVM liên kết giá trị hoặc call site thông qua bootstrap method.

### 6.1. Dynamic constant

Dynamic constant được biểu diễn bằng CONSTANT_Dynamic trong class file. Khi JVM resolution entry này, bootstrap method tạo ra giá trị constant runtime. Giá trị có thể được lưu lại để các lần dùng sau không cần thực hiện lại toàn bộ bootstrap resolution.

Đây là cơ chế ở mức class file/JVM, khác với static final compile-time constant được compiler inline.

### 6.2. InvokeDynamic

Lambda và nối chuỗi là hai trường hợp thường thấy compiler dùng invokedynamic.

Ví dụ lambda:

~~~java
Runnable task = () -> System.out.println("work");
~~~

Ví dụ nối chuỗi:

~~~java
String message = "hello " + name;
~~~

Compiler có thể sinh invokedynamic với bootstrap method liên quan tới LambdaMetafactory hoặc StringConcatFactory. Khi call site được liên kết, JVM có thể tạo hoặc lấy target phù hợp để thực thi.

Bootstrap method có thể chạy code Java trong quá trình resolution. Vì vậy, resolution của dynamic constant hoặc invokedynamic không chỉ là tra cứu một chuỗi tên; nó có thể kích hoạt logic bootstrap và tạo đối tượng runtime.

Dùng javap verbose để kiểm tra:

~~~shell
javap -classpath out -c -p -v com.example.Greeting
~~~

Tìm các mục InvokeDynamic, Dynamic và attribute BootstrapMethods. Tên bootstrap method và dạng bytecode cụ thể phụ thuộc phiên bản compiler.

## 7. Runtime constant pool không phải String pool

Đây là nhầm lẫn phổ biến. Runtime constant pool là cấu trúc theo từng class hoặc interface trong method area theo mô hình JVMS. String pool là cơ chế canonicalize các String object, thường được gọi là string intern pool.

Khi class file chứa String literal, runtime constant pool có thể tham chiếu tới String object tương ứng. Bản thân String object vẫn là object trên heap.

~~~java
String first = "runtime";
String second = "runtime";
String third = new String("runtime");

System.out.println(first == second);        // true
System.out.println(first == third);         // false
System.out.println(first == third.intern()); // true
~~~

Giải thích:

- first và second tham chiếu tới cùng một String literal đã được intern.
- third tạo một String object mới trên heap.
- third.intern() trả về tham chiếu canonical cho nội dung chuỗi đó.

Không nên gọi String pool là runtime constant pool. Chúng có liên hệ thông qua String literal nhưng là hai khái niệm khác nhau.

## 8. Method area, heap, Metaspace và code cache

Trong HotSpot, các vùng sau thường được nhắc đến khi chẩn đoán bộ nhớ:

| Vùng | Dữ liệu chính | Ví dụ triệu chứng |
|---|---|---|
| Java heap | Object và array | OutOfMemoryError: Java heap space |
| Metaspace | Class metadata trong native memory | OutOfMemoryError: Metaspace |
| Compressed class space | Một phần class metadata khi dùng compressed class pointers | OutOfMemoryError: Compressed class space |
| Code cache | Mã máy do JIT biên dịch | Code cache đầy có thể ảnh hưởng biên dịch JIT |
| Java thread stack | Frame và dữ liệu thực thi của thread | StackOverflowError hoặc không tạo thêm thread |
| Direct/native memory | Buffer và cấp phát native khác | Native memory exhaustion hoặc lỗi cấp phát native |

Không nên chẩn đoán Metaspace chỉ bằng biểu đồ heap. Heap có thể còn nhiều dung lượng trong khi Metaspace đã chạm giới hạn. Ngược lại, heap tăng không nhất thiết có nghĩa class metadata tăng.

### 8.1. Code cache không phải method area

JVMS mô tả method area chứa code cho method và constructor ở mức mô hình runtime. Trong HotSpot, mã bytecode của class và metadata liên quan được quản lý cùng class metadata, còn mã máy native do JIT biên dịch được lưu trong **code cache**.

Do đó:

- Bytecode trong class file không phải mã máy native.
- Runtime constant pool không phải code cache.
- Metaspace không phải nơi chứa toàn bộ native code do JIT sinh ra.
- Code cache đầy là vấn đề khác với Metaspace đầy.

Khi một method nóng được JIT biên dịch, JVM có thể tạo mã máy và lưu trong code cache. Cấu trúc này phục vụ thực thi tối ưu, không phải runtime constant pool.

## 9. Vòng đời metadata và class unloading

Class metadata có vòng đời gắn với class runtime và class loader định nghĩa class đó. JVM không thường xuyên xóa một class chỉ vì code không gọi method của nó trong một khoảng thời gian ngắn.

Trong HotSpot, class unloading thường có thể xảy ra khi class loader định nghĩa class không còn được giữ sống và collector thực hiện quá trình thu hồi phù hợp. Một class loader còn được tham chiếu có thể giữ cả nhóm class do nó định nghĩa và metadata tương ứng.

### 9.1. Class loader leak

Một ứng dụng server hoặc plugin system có thể tạo class loader mới cho mỗi lần deploy/reload. Nếu một object sống lâu vẫn giữ tham chiếu tới class loader cũ, class loader đó không thể được thu hồi.

Các đường giữ tham chiếu thường gặp:

- Static cache trong class loader sống lâu lưu Class, Method, ClassLoader hoặc object của ứng dụng cũ.
- Thread còn sống giữ context class loader cũ.
- ThreadLocal trên thread dùng chung giữ object được định nghĩa bởi class loader cũ.
- Callback, listener hoặc shutdown hook chưa được gỡ vẫn trỏ tới class hoặc instance cũ.
- Framework giữ proxy hoặc reflection metadata trong cache không có cơ chế xóa.

Khi class loader cũ còn sống, class metadata tương ứng có thể tiếp tục chiếm Metaspace. Triệu chứng là số class loaded hoặc dung lượng Metaspace tăng sau mỗi lần redeploy dù heap không nhất thiết tăng tương ứng.

### 9.2. Class unloading không giống object collection

| Đối tượng | Điều kiện thu hồi |
|---|---|
| Object thông thường | Không còn đường tham chiếu mạnh có thể truy cập từ GC roots, theo quy tắc collector |
| Class metadata | Class phải đủ điều kiện unload; trong HotSpot điều này thường gắn với class loader có thể thu hồi |
| Class mirror | Object Class không còn được giữ sống; việc này liên quan tới khả năng unload class |
| String interned | Tuân theo cơ chế quản lý StringTable và reachability của String object trên JVM cụ thể |

Không nên cố giữ Class mirror trong một cache toàn cục nếu cache đó không có chính sách lifecycle. Với hệ thống plugin, cần thiết kế rõ thao tác unregister, đóng executor, xóa ThreadLocal và giải phóng tham chiếu tới class loader khi unload plugin.

## 10. Giới hạn Metaspace và các cờ JVM

Một số tùy chọn HotSpot liên quan:

| Tùy chọn | Vai trò |
|---|---|
| -XX:MetaspaceSize | Ngưỡng ban đầu liên quan đến việc kích hoạt GC khi Metaspace tăng; không phải kích thước Metaspace đã cấp phát cố định |
| -XX:MaxMetaspaceSize | Giới hạn tối đa cho Metaspace |
| -XX:CompressedClassSpaceSize | Kích thước vùng địa chỉ được dành cho compressed class space khi cơ chế compressed class pointers được dùng |
| -XX:+ClassUnloading | Cho phép class unloading trong collector/runtime có hỗ trợ |
| -Xnoclassgc | Tắt class garbage collection trên HotSpot; cần cân nhắc kỹ vì metadata có thể tích lũy |

Không nên đặt MaxMetaspaceSize chỉ dựa trên mức sử dụng hiện tại của một lần chạy ngắn. Hãy đo số class được nạp, số class loader, tốc độ tạo class động và khả năng unload qua nhiều chu kỳ hoạt động.

MetaspaceSize cũng không phải cờ đặt dung lượng khởi tạo theo nghĩa giống Xms. Nó là high-water mark/threshold liên quan đến GC; khi metadata tăng, JVM có thể điều chỉnh ngưỡng này.

## 11. Chẩn đoán Metaspace và class loader

### 11.1. Đọc class loading metrics

Có thể dùng ClassLoadingMXBean:

~~~java
import java.lang.management.ClassLoadingMXBean;
import java.lang.management.ManagementFactory;

public class ClassLoadingReport {
    public static void print() {
        ClassLoadingMXBean bean = ManagementFactory.getClassLoadingMXBean();

        System.out.println("loaded now = " + bean.getLoadedClassCount());
        System.out.println("total loaded = " + bean.getTotalLoadedClassCount());
        System.out.println("unloaded = " + bean.getUnloadedClassCount());
    }
}
~~~

Các chỉ số:

- getLoadedClassCount(): số class hiện đang được nạp.
- getTotalLoadedClassCount(): tổng số class đã được nạp kể từ khi JVM bắt đầu.
- getUnloadedClassCount(): tổng số class đã unload.

Nếu total loaded tăng liên tục nhưng unloaded gần như không tăng trong workload có nhiều reload, hãy kiểm tra class loader lifecycle. Các số liệu này không trực tiếp cho biết byte metadata đã dùng; cần kết hợp công cụ khác.

### 11.2. Dùng jcmd kiểm tra tiến trình HotSpot

Một số lệnh hữu ích:

~~~shell
jcmd <pid> VM.classloader_stats
jcmd <pid> VM.metaspace
jcmd <pid> VM.flags
~~~

- VM.classloader_stats cung cấp thống kê class loader và metadata liên quan.
- VM.metaspace hiển thị thống kê Metaspace trên các phiên bản HotSpot hỗ trợ lệnh này.
- VM.flags cho biết các cờ VM đang có hiệu lực.

Danh sách lệnh chẩn đoán phụ thuộc phiên bản JDK. Có thể xem các lệnh được hỗ trợ bằng:

~~~shell
jcmd <pid> help
~~~

Chạy công cụ bằng JDK tương thích và tài khoản có quyền attach tới tiến trình đích. Không nên giả định mọi nhà cung cấp JVM đều có đúng tập lệnh HotSpot.

### 11.3. Native Memory Tracking

Metaspace dùng native memory, vì vậy Native Memory Tracking (NMT) có thể giúp quan sát nhóm cấp phát native do JVM quản lý.

NMT phải được bật khi khởi động:

~~~shell
java -XX:NativeMemoryTracking=summary -jar service.jar
~~~

Sau đó:

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

Nếu muốn so sánh thay đổi theo thời gian:

~~~shell
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT có overhead và không phải bộ đếm cho mọi byte native do mọi thư viện bên ngoài cấp phát. Hãy dùng nó như một nguồn bằng chứng về các nhóm bộ nhớ JVM, kết hợp số liệu hệ điều hành và công cụ theo dõi của ứng dụng.

### 11.4. Log class load và unload

Trên HotSpot JDK 9 trở lên, unified logging có thể ghi sự kiện class load và unload:

~~~shell
java -Xlog:class+load=info,class+unload=info -jar service.jar
~~~

Nếu log class load tăng liên tục nhưng class unload không xuất hiện tương ứng, hãy xem xét:

- Ứng dụng có tạo class proxy hoặc generated class liên tục không?
- Có class loader mới được tạo trong mỗi lần reload không?
- Cache hoặc thread có đang giữ class loader cũ không?
- Có framework instrumentation, scripting hoặc plugin nào tạo class động không?

Log class load/unload có thể rất lớn trong ứng dụng nhiều class. Chỉ bật trong thời gian điều tra và cấu hình output phù hợp.

## 12. Đọc OutOfMemoryError liên quan method area

Các thông báo lỗi khác nhau gợi ý vùng bộ nhớ cần kiểm tra:

| Thông báo | Hướng điều tra ban đầu |
|---|---|
| OutOfMemoryError: Metaspace | Kiểm tra MaxMetaspaceSize, số class loader, class unloading và native memory |
| OutOfMemoryError: Compressed class space | Kiểm tra compressed class space và lượng class metadata |
| OutOfMemoryError: Java heap space | Kiểm tra object retention và heap; không mặc định quy về Metaspace |
| OutOfMemoryError: unable to create native thread | Kiểm tra giới hạn thread, native memory, process/thread limit và stack size |
| StackOverflowError | Kiểm tra call depth hoặc recursion trên Java stack |

Khi gặp OutOfMemoryError: Metaspace, tăng MaxMetaspaceSize có thể giúp nếu giới hạn đặt quá thấp và máy còn đủ native memory. Nhưng nếu nguyên nhân là class loader leak, tăng giới hạn chỉ trì hoãn thời điểm lỗi.

Một quy trình hợp lý:

1. Ghi lại JDK, collector, MaxMetaspaceSize và các cờ class unloading.
2. Thu classloader_stats và Metaspace statistics ở nhiều thời điểm.
3. Đối chiếu tổng số class loaded/unloaded.
4. Kiểm tra class loader nào tích lũy class.
5. Tìm các tham chiếu giữ class loader cũ trong heap dump hoặc qua profiler.
6. Sửa lifecycle của cache, thread, ThreadLocal, listener và plugin.
7. Chạy lại qua nhiều chu kỳ deploy/reload để xác nhận metadata ổn định.

Heap dump có thể giúp tìm object ClassLoader, Class mirror, Thread, ThreadLocal hoặc cache đang giữ tham chiếu. Tuy nhiên, heap dump không trực tiếp chứa toàn bộ Metaspace; cần kết hợp thống kê native metadata để giải thích mức sử dụng Metaspace.

## 13. Ví dụ điều tra: Metaspace tăng sau mỗi lần reload plugin

Giả sử một ứng dụng server cho phép nạp và gỡ plugin. Sau mỗi lần reload, heap vẫn gần như ổn định nhưng Metaspace tăng.

Một hướng điều tra:

**Bước 1 — Đo class loading.** Ghi loadedClassCount, totalLoadedClassCount và unloadedClassCount trước/sau mỗi lần reload.

**Bước 2 — Đo class loader.** Chạy VM.classloader_stats để xác định số class loader và lượng metadata theo loader.

**Bước 3 — Kiểm tra class unloading.** Bật log class unload trong môi trường thử nghiệm và xác nhận loader cũ có được thu hồi sau khi plugin đóng hay không.

**Bước 4 — Tìm đường giữ tham chiếu.** Dùng heap dump hoặc profiler để tìm thread, ThreadLocal, static cache, callback hoặc registry còn giữ class loader cũ.

**Bước 5 — Sửa lifecycle.** Khi unload plugin, dừng executor, gỡ listener, xóa ThreadLocal, unregister callback và xóa cache chứa class hoặc instance của plugin.

**Bước 6 — Kiểm tra qua nhiều chu kỳ.** Metaspace có thể không giảm ngay sau một lần unload do thời điểm GC và chính sách allocator. Quan trọng là mức sử dụng ổn định sau nhiều chu kỳ thay vì tăng không giới hạn.

Không nên kết luận có leak chỉ từ một lần chụp. Cần quan sát xu hướng qua nhiều chu kỳ và xác định class loader cũ còn reachable hay không.

## 14. Những nhầm lẫn thường gặp

| Nhận định | Cách hiểu chính xác |
|---|---|
| Method area luôn nằm trong Java heap | JVMS mô tả vùng logic; implementation có thể lưu metadata ở native memory |
| Method area chính là Metaspace | Metaspace là cách HotSpot hiện thực phần lớn class metadata, không phải định nghĩa của JVMS |
| Runtime constant pool là String pool | Runtime constant pool theo từng class/interface; String pool quản lý String intern |
| String literal được lưu như object trong Metaspace | String object nằm trên heap; runtime constant pool có thể tham chiếu tới nó |
| Tất cả static field đều nằm trong Metaspace | Vị trí vật lý phụ thuộc JVM; HotSpot hiện đại gắn giá trị static với class mirror trên heap |
| JIT native code nằm trong runtime constant pool | Mã máy JIT của HotSpot được lưu trong code cache |
| Class không còn được gọi sẽ unload ngay | Class unloading phụ thuộc khả năng thu hồi class loader và chu kỳ GC |
| Heap còn trống thì không thể OOME Metaspace | Metaspace dùng native memory và có giới hạn riêng |
| Tăng MaxMetaspaceSize luôn sửa được leak | Tăng giới hạn không giải quyết class loader còn bị giữ sống |

## 15. Ghi nhớ

- Method area là vùng dữ liệu runtime dùng chung theo JVMS, chứa cấu trúc class/interface, runtime constant pool, field/method data và code theo class.
- Runtime constant pool được tạo cho từng class hoặc interface từ constant pool của class file và phục vụ việc nạp hằng số, resolution symbolic reference và dynamic call site.
- Method area là khái niệm đặc tả; Metaspace là cách HotSpot lưu class metadata trong native memory từ JDK 8.
- Class mirror là object Class trên heap; metadata mô tả class và object đại diện class là hai cấu trúc khác nhau.
- String literal có thể được tham chiếu từ runtime constant pool nhưng String object thuộc heap; String intern pool không đồng nhất với runtime constant pool.
- Resolution có thể kéo theo loading nhưng không đồng nghĩa class initialization.
- Class unloading gắn với lifecycle của class loader; thread, ThreadLocal, cache và callback có thể vô tình giữ loader cũ.
- Dùng ClassLoadingMXBean, jcmd, NMT và unified logging để đối chiếu class load/unload và Metaspace.
- OutOfMemoryError: Metaspace cần được điều tra riêng với heap exhaustion và Java stack exhaustion.

Khi JVM báo lỗi Metaspace hoặc bộ nhớ native tăng bất thường, hãy bắt đầu từ số class đang nạp, số class đã unload và thống kê theo class loader. Đối chiếu những dữ liệu đó với heap dump và NMT sẽ giúp phân biệt giới hạn cấu hình với class loader leak, thay vì chỉ tăng bộ nhớ theo phỏng đoán.

