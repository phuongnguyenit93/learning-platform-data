# Preparation và cấp phát dữ liệu tĩnh với giá trị khởi đầu

Khi JVM nạp một lớp, nó chưa chạy ngay các câu lệnh khởi tạo static trong mã nguồn. Quá trình liên kết lớp có bước **preparation** (chuẩn bị), nơi JVM tạo vùng lưu trữ cho các trường static và gán giá trị mặc định cho chúng. Sau đó, ở bước **initialization** (khởi tạo), JVM mới thực thi mã khởi tạo lớp, thường được biểu diễn bằng phương thức đặc biệt **<clinit>**.

Phân biệt hai bước này giúp giải thích vì sao một trường static có thể tồn tại và đã có giá trị trước khi khối static chạy, vì sao một số hằng số được gán sớm qua metadata class file, và vì sao việc đọc một trường static có thể kích hoạt khởi tạo lớp. Đây là nền tảng để hiểu vòng đời lớp, điều tra lỗi khởi tạo, phân tích bytecode và giải thích hành vi runtime của JVM.

## Mục tiêu

Sau bài học, bạn có thể:

- Đặt preparation vào đúng vị trí trong chu trình nạp, liên kết và khởi tạo lớp.
- Giải thích JVM cấp phát dữ liệu cho trường static và gán giá trị mặc định như thế nào.
- Phân biệt giá trị mặc định trong preparation với phép gán do static initializer thực hiện.
- Nhận diện vai trò của thuộc tính ConstantValue và phương thức <clinit>.
- Giải thích thứ tự khởi tạo, hằng số compile-time và một số lỗi thường gặp khi truy cập dữ liệu static.
- Dùng javap để quan sát dấu vết của preparation và initialization trong class file.

## 1. Preparation nằm ở đâu trong vòng đời lớp?

Quá trình xử lý một lớp có thể được mô tả qua ba nhóm công việc:

1. **Loading:** tìm biểu diễn nhị phân của lớp, tạo cấu trúc lớp trong JVM và tạo runtime representation cần thiết.
2. **Linking:** xác minh bytecode (verification), chuẩn bị dữ liệu lớp (preparation) và phân giải tham chiếu ký hiệu (resolution).
3. **Initialization:** thực thi các bộ khởi tạo static của lớp hoặc interface theo quy tắc của Java.

Sơ đồ khái quát:

~~~text
Loading
   |
   v
Linking
   |
   +--> Verification
   |
   +--> Preparation
   |
   +--> Resolution
   |
   v
Initialization
   |
   v
Class sẵn sàng cho các lần sử dụng tiếp theo
~~~

Các công việc này có quan hệ phụ thuộc nhưng không nhất thiết được triển khai như những thao tác tách rời theo đúng thứ tự vật lý trong mọi tình huống. Đặc tả JVM cho phép một số tham chiếu được phân giải muộn (lazy resolution), miễn là hành vi quan sát được vẫn đáp ứng yêu cầu của đặc tả.

Preparation là một phần của linking. Nó chuẩn bị dữ liệu static và các cấu trúc cần thiết để lớp có thể được khởi tạo. Preparation **không thực thi** phần thân static initializer trong mã nguồn.

## 2. JVM cấp phát dữ liệu static như thế nào?

Trường static thuộc về lớp hoặc interface khai báo nó, thay vì được nhân bản trong từng instance. Khi một lớp được chuẩn bị, JVM tạo vùng lưu trữ cho các trường static của lớp đó và gán giá trị mặc định theo kiểu dữ liệu.

Một số giá trị mặc định:

| Kiểu trường | Giá trị mặc định |
|---|---|
| byte, short, int, long | 0 |
| char | ký tự có mã 0, viết là U+0000 |
| float | 0.0f |
| double | 0.0d |
| boolean | false |
| Kiểu tham chiếu | null |

Ví dụ:

~~~java
public class RuntimeSettings {
    static int retryCount;
    static boolean enabled;
    static String endpoint;
    static double timeoutSeconds;
}
~~~

Ngay sau preparation, dữ liệu static có giá trị mặc định:

~~~text
retryCount      = 0
enabled         = false
endpoint        = null
timeoutSeconds  = 0.0
~~~

Các giá trị này được thiết lập trước khi mã khởi tạo static của lớp chạy. Điều đó bảo đảm các trường static có trạng thái xác định khi JVM bước vào initialization.

### 2.1. Dữ liệu static khác dữ liệu instance

Với trường instance, vùng lưu trữ thuộc từng đối tượng được cấp phát. Mỗi lần tạo một instance mới, các trường instance được khởi tạo về giá trị mặc định trước khi constructor thực thi.

Với trường static, vùng lưu trữ gắn với lớp khai báo. Dù chương trình tạo một instance hay một triệu instance, trường static vẫn là một vùng dữ liệu dùng chung cho lớp đó.

~~~java
class Counter {
    static int total;
    int local;
}

Counter first = new Counter();
Counter second = new Counter();
~~~

Ở đây, first.local và second.local là hai trường instance riêng. Counter.total là một trường static được chia sẻ ở cấp lớp.

Nếu lớp con kế thừa một trường static, trường đó vẫn thuộc về lớp cha khai báo nó. Cú pháp truy cập qua tên lớp con không tạo ra một bản sao trường static mới trong lớp con.

### 2.2. Vùng lưu trữ nằm ở đâu?

Đặc tả JVM mô tả **method area** như một vùng nhớ logic chứa cấu trúc theo lớp, runtime constant pool, dữ liệu trường và mã phương thức. Đặc tả không bắt buộc mọi JVM phải dùng một cấu trúc vật lý hoặc một thuật toán cấp phát cụ thể.

Trong HotSpot hiện đại, metadata của lớp (ví dụ cấu trúc Klass và thông tin phương thức) được lưu trong Metaspace, vốn sử dụng bộ nhớ native. Giá trị của các trường static được gắn với class mirror, tức đối tượng java.lang.Class tương ứng nằm trong heap. Đây là chi tiết triển khai của HotSpot; không nên biến vị trí vật lý này thành quy tắc áp dụng cho mọi JVM.

Điểm cần nhớ là vòng đời logic của trường static gắn với lớp được định nghĩa bởi một class loader. Khi lớp được unload, vùng metadata và dữ liệu liên quan có thể được thu hồi theo cơ chế của JVM. Nếu defining class loader vẫn reachable, các lớp do loader đó định nghĩa thường không thể được unload; các tham chiếu từ trường static cũng có thể giữ những đối tượng liên quan sống lâu hơn dự kiến.

## 3. Giá trị mặc định và giá trị khởi tạo không giống nhau

Hãy xem lớp sau:

~~~java
public class ServiceConfig {
    static int port = 8080;
    static String environment = System.getProperty("app.env");

    static {
        port = port + 1;
    }
}
~~~

Trong preparation, JVM chuẩn bị các trường static với giá trị mặc định:

~~~text
port        = 0
environment = null
~~~

Sau đó, khi lớp được initialization, mã trong static initializer được thực thi theo thứ tự xuất hiện trong khai báo:

1. Gán port bằng 8080.
2. Đọc system property app.env và gán vào environment.
3. Chạy khối static, tăng port thêm 1.

Sau khi initialization hoàn tất thành công:

~~~text
port        = 8081
environment = giá trị của System.getProperty("app.env")
~~~

Nếu property không tồn tại, environment nhận null. Giá trị mặc định trong preparation chỉ là trạng thái ban đầu của vùng lưu trữ; nó không thay thế các phép gán do mã khởi tạo thực hiện.

### 3.1. Thứ tự khai báo có ý nghĩa

Các biểu thức khởi tạo trường static và các khối static trong một lớp được thực thi theo thứ tự văn bản khi chúng được ghép thành quá trình khởi tạo lớp.

~~~java
class Sequence {
    static int first = mark("first");

    static {
        mark("static block A");
    }

    static int second = mark("second");

    static {
        mark("static block B");
    }

    static int mark(String label) {
        System.out.println(label);
        return 1;
    }
}
~~~

Khi Sequence được khởi tạo, thứ tự in là:

~~~text
first
static block A
second
static block B
~~~

Các trường static đã được chuẩn bị trước đó. Thứ tự văn bản ở đây áp dụng cho các thao tác khởi tạo được thực thi trong initialization.

### 3.2. Quan sát giá trị mặc định trong một chu trình khởi tạo

Một trường có thể được đọc trước khi phép gán nằm phía dưới trong khối khởi tạo được thực thi:

~~~java
class ForwardReference {
    static int first = second + 1;
    static int second = 10;
}
~~~

Khai báo trên không hợp lệ trong Java vì simple name của biến static được tham chiếu trước khi khai báo trong ngữ cảnh bị cấm bởi quy tắc forward reference. Có thể quan sát trạng thái mặc định qua lời gọi phương thức:

~~~java
class InitializationOrder {
    static int first = readSecond();
    static int second = 10;

    static int readSecond() {
        return second;
    }
}
~~~

Khi first được khởi tạo, second đã được chuẩn bị với giá trị 0 nhưng phép gán 10 của nó chưa chạy. Vì vậy, readSecond trả về 0 và first nhận 0. Sau đó second được gán 10.

Ví dụ này cho thấy vì sao việc đọc trường static trong quá trình initialization cần chú ý đến thứ tự thực thi, kể cả khi tất cả trường đã có vùng lưu trữ và giá trị mặc định.

## 4. ConstantValue và hằng số compile-time

Một trường static final có thể được compiler ghi giá trị trực tiếp vào class file bằng thuộc tính **ConstantValue**. Điều này áp dụng cho constant variable theo định nghĩa của Java: biến final có kiểu nguyên thủy hoặc String và được khởi tạo bằng constant expression.

Ví dụ:

~~~java
public class Protocol {
    public static final int VERSION = 3;
    public static final String NAME = "JVM";
    public static final Integer LIMIT = 100;
}
~~~

VERSION và NAME là constant variables vì kiểu của chúng là primitive/String và biểu thức khởi tạo là hằng số compile-time. LIMIT là Integer, không phải constant variable theo định nghĩa của Java.

Trong class file:

- VERSION và NAME có thể có thuộc tính ConstantValue.
- LIMIT cần phép khởi tạo thông thường trong mã <clinit>, vì biểu thức boxing tạo giá trị tham chiếu.

Theo quy tắc JVM, giá trị của trường có ConstantValue được gán trong preparation. Các trường static khác bắt đầu với giá trị mặc định và nhận giá trị từ mã khởi tạo khi lớp được initialization.

### 4.1. Vì sao đọc constant variable không kích hoạt initialization?

JLS quy định việc sử dụng một constant variable không gây khởi tạo lớp khai báo nó. Compiler có thể thay thế tham chiếu đến hằng số bằng giá trị literal ngay trong class file của bên sử dụng.

~~~java
class Constants {
    static {
        System.out.println("Constants initialized");
    }

    static final int PORT = 8080;
    static final Integer BOXED_PORT = 8080;
}

public class Client {
    public static void main(String[] args) {
        System.out.println(Constants.PORT);
    }
}
~~~

Lời gọi đọc Constants.PORT không nhất thiết kích hoạt static block của Constants vì PORT là constant variable. Compiler có thể ghi trực tiếp số 8080 vào bytecode của Client.

Ngược lại, đọc Constants.BOXED_PORT là truy cập trường static không phải constant variable. Việc này kích hoạt initialization của Constants nếu lớp chưa được khởi tạo.

### 4.2. Hằng số được inline có thể gây bất ngờ khi nâng cấp thư viện

Giả sử thư viện công bố:

~~~java
public class ApiVersion {
    public static final int CURRENT = 1;
}
~~~

Ứng dụng biên dịch với thư viện này. Compiler có thể inline giá trị 1 vào bytecode của ứng dụng. Sau đó thư viện đổi CURRENT thành 2, nhưng nếu chỉ thay JAR thư viện mà không biên dịch lại ứng dụng, mã client đã biên dịch có thể vẫn dùng 1.

Vì vậy, không nên xem mọi public static final là giá trị có thể thay đổi độc lập với client. Nếu giá trị cần được cập nhật tại runtime qua bản phát hành thư viện, cân nhắc dùng trường không phải constant variable hoặc một phương thức truy cập.

## 5. Initialization và phương thức <clinit>

Compiler tạo phương thức khởi tạo lớp có tên đặc biệt <clinit> khi lớp cần thực thi các biểu thức khởi tạo static hoặc static block. Đây không phải constructor và chương trình Java không thể gọi trực tiếp phương thức này.

Ví dụ:

~~~java
class CacheSettings {
    static int capacity = 128;
    static String label;

    static {
        label = "primary";
        capacity *= 2;
    }
}
~~~

Compiler có thể chuyển các phép gán thành bytecode trong <clinit> theo thứ tự. Một đoạn disassembly minh họa có thể trông như sau:

~~~text
sipush 128
putstatic CacheSettings.capacity
ldc "primary"
putstatic CacheSettings.label
getstatic CacheSettings.capacity
iconst_2
imul
putstatic CacheSettings.capacity
return
~~~

Đây là mô tả minh họa đã lược bỏ chỉ số constant-pool. javac thường dùng sipush cho số 128 và iconst_2 cho số 2; compiler hoặc phiên bản khác có thể chọn lệnh hằng số tương đương. Điều cần quan sát là các phép gán thông thường được thực thi trong <clinit>, còn trường có ConstantValue có thể được xử lý trực tiếp từ metadata.

### 5.1. Không phải lớp nào cũng cần <clinit>

Nếu lớp không có biểu thức khởi tạo static hoặc static block cần thực thi, compiler có thể không sinh <clinit>. Việc cấp phát dữ liệu static và gán giá trị mặc định vẫn thuộc preparation.

Đây là lý do không nên dùng sự tồn tại của <clinit> làm điều kiện duy nhất để xác định lớp có trường static hay không.

### 5.2. Constructor và <clinit> có vòng đời khác nhau

<clinit> chạy cho lớp một lần trong quá trình initialization. Constructor <init> chạy khi tạo instance và có thể chạy nhiều lần.

~~~text
Class initialization:
    preparation
        |
        v
    execute <clinit> once

Object creation:
    allocate instance
        |
        v
    assign default values to instance fields
        |
        v
    execute instance initializers and constructor
~~~

Một lớp có thể được khởi tạo dù chưa có instance nào được tạo, ví dụ khi chương trình gọi một static method hoặc truy cập một static field không phải constant variable.

## 6. Khi nào JVM khởi tạo một lớp?

Loading hoặc preparation không đồng nghĩa lớp đã được initialization. Theo quy tắc Java, initialization thường được kích hoạt bởi các hành động chủ động như:

- Tạo instance mới của lớp bằng new.
- Gọi một static method được khai báo bởi lớp.
- Gán hoặc đọc một static field được khai báo bởi lớp, nếu field đó không phải constant variable.
- Một số thao tác reflection yêu cầu khởi tạo lớp.
- Lớp con được khởi tạo thì lớp cha cần được khởi tạo trước.

Các thao tác chỉ dùng kiểu theo một số cách không nhất thiết kích hoạt initialization. Ví dụ, việc lấy literal class như SomeType.class không tự nó là một hành động chủ động làm khởi tạo SomeType.

### 6.1. Khởi tạo lớp cha trước lớp con

Trước khi một lớp được khởi tạo, lớp cha của nó phải được khởi tạo trước. Điều này bảo đảm phần trạng thái static của lớp cha đã sẵn sàng trước khi lớp con thực hiện các bộ khởi tạo của mình.

~~~java
class ParentConfig {
    static {
        System.out.println("Parent");
    }
}

class ChildConfig extends ParentConfig {
    static {
        System.out.println("Child");
    }
}

public class Main {
    public static void main(String[] args) {
        new ChildConfig();
    }
}
~~~

Kết quả:

~~~text
Parent
Child
~~~

Với interface, quy tắc phức tạp hơn: khởi tạo một lớp không có nghĩa mọi interface mà nó triển khai đều được khởi tạo ngay. Các interface có default method có vai trò đặc biệt trong thứ tự initialization theo JLS. Khi điều tra thứ tự khởi tạo liên quan đến interface, cần xét chính xác quan hệ kế thừa và default method thay vì áp dụng máy móc quy tắc của class.

### 6.2. Initialization an toàn giữa các luồng

JVM đồng bộ hóa quá trình initialization của một lớp. Nếu nhiều luồng cùng kích hoạt khởi tạo một lớp, chỉ một luồng thực hiện mã khởi tạo; các luồng còn lại chờ cho đến khi quá trình hoàn tất hoặc thất bại.

Khi initialization hoàn tất thành công, các luồng khác nhìn thấy trạng thái static đã được thiết lập theo quy tắc memory model. Đây là nền tảng của initialization-on-demand holder idiom:

~~~java
public class ServiceRegistry {
    private ServiceRegistry() { }

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder chỉ được initialization khi instance() truy cập Holder.INSTANCE lần đầu. Cơ chế initialization của lớp giúp tạo singleton an toàn luồng mà không cần tự viết double-checked locking.

### 6.3. Điều gì xảy ra nếu <clinit> thất bại?

Nếu mã khởi tạo static ném exception, lớp không thể hoàn tất initialization thành công. Nếu lỗi ban đầu không phải Error, JVM thường bọc nó trong ExceptionInInitializerError. Lớp được đánh dấu erroneous; những lần chủ động sử dụng tiếp theo có thể thất bại với NoClassDefFoundError vì JVM không khởi tạo lại lớp đó như thể chưa từng xảy ra lỗi.

Ví dụ:

~~~java
class BrokenConfig {
    static final int PORT = Integer.parseInt("not-a-number");
}
~~~

Khi BrokenConfig được initialization, phép parse ném NumberFormatException. Lần truy cập đầu tiên thường nhận ExceptionInInitializerError; các lần truy cập tiếp theo có thể nhận NoClassDefFoundError với thông tin rằng initialization đã thất bại.

Khi điều tra lỗi này, hãy tìm exception gốc trong cause chain và xác định thao tác đầu tiên kích hoạt initialization. Một lỗi xuất hiện ở nơi đọc static field có thể bắt nguồn từ static initializer chạy trước đó.

## 7. Quan sát preparation và initialization bằng javap

JDK cung cấp javap để đọc cấu trúc class file và bytecode. Có thể dùng một ví dụ nhỏ để so sánh ConstantValue với phép gán trong <clinit>.

### 7.1. Tạo lớp thử nghiệm

~~~java
public class InitExample {
    static int port = 8080;
    static final int VERSION = 3;
    static final String NAME = "runtime";
    static final Integer LIMIT = 100;

    static {
        port++;
    }
}
~~~

Biên dịch:

~~~bash
javac -g -d out InitExample.java
~~~

### 7.2. Xem ConstantValue và class initializer

~~~bash
javap -classpath out -p -v InitExample
~~~

Trong output, tìm các phần:

- Field VERSION và NAME có thể hiển thị thuộc tính ConstantValue với giá trị 3 và runtime.
- Field LIMIT không phải constant variable, nên không có ConstantValue tương ứng.
- Phương thức <clinit> chứa bytecode gán port, boxing giá trị 100 cho LIMIT và tăng port.

Với output disassemble ngắn gọn hơn:

~~~bash
javap -classpath out -p -c InitExample
~~~

Lệnh -c hiển thị bytecode của <clinit>. Nó giúp nhận ra những phép gán nào được thực thi trong initialization.

### 7.3. Liên hệ với runtime

Kết quả javap cho phép đối chiếu ba lớp thông tin:

| Thông tin | Nguồn | Vai trò |
|---|---|---|
| Giá trị mặc định của trường | Quy tắc JVM trong preparation | Trạng thái ban đầu trước khi mã static chạy |
| ConstantValue | Attribute trong class file | Giá trị của constant variable được gán trong preparation |
| Các lệnh trong <clinit> | Bytecode của class initializer | Thực thi phép gán static và static block trong initialization |

javap cho thấy class file đã ghi gì; nó không tự chứng minh lớp đã được khởi tạo trong một tiến trình cụ thể. Để biết initialization có xảy ra lúc nào trong ứng dụng, cần kết hợp log, debugger, breakpoint hoặc công cụ quan sát runtime.

## 8. Các tình huống dễ gây nhầm lẫn

### 8.1. Trường static đã có giá trị trước static block

Đúng. Mọi trường static đã được chuẩn bị với giá trị mặc định trước khi initialization bắt đầu. Constant variable có thể đã nhận giá trị compile-time thông qua ConstantValue trong preparation.

### 8.2. Gọi static method có tạo instance không?

Không. Gọi static method có thể kích hoạt initialization của lớp khai báo phương thức, nhưng không tự tạo instance. Dữ liệu static gắn với lớp, không gắn với một object cụ thể.

### 8.3. Truy cập trường static qua một biến object có nghĩa trường thuộc object đó?

Không. Java cho phép cú pháp truy cập static qua biểu thức tham chiếu, nhưng trường vẫn thuộc lớp khai báo. Cách viết qua tên lớp thường rõ ràng hơn và tránh gây hiểu nhầm.

### 8.4. Trường final nào cũng là compile-time constant?

Không. Trường phải có kiểu primitive hoặc String và được khởi tạo bằng constant expression mới là constant variable theo định nghĩa Java. Một trường final kiểu Integer, Object hoặc giá trị được tính bằng lời gọi phương thức không phải constant variable.

### 8.5. Mọi interface đều được khởi tạo cùng lớp triển khai?

Không. Initialization của interface có quy tắc riêng. Không nên suy ra tất cả interface được khởi tạo chỉ vì một lớp triển khai chúng được khởi tạo.

## 9. Quy trình điều tra lỗi liên quan đến static initialization

Khi ứng dụng gặp giá trị static bất ngờ hoặc lỗi ExceptionInInitializerError, hãy làm theo trình tự:

1. Xác định lớp khai báo trường static và class loader định nghĩa lớp đó.
2. Phân loại trường: primitive, reference, constant variable hay trường final không phải hằng số compile-time.
3. Dùng javap -p -v để kiểm tra ConstantValue, Signature và các attribute liên quan.
4. Dùng javap -p -c để đọc các lệnh trong <clinit> và xác định thứ tự gán.
5. Tìm hành động chủ động đầu tiên kích hoạt initialization, chẳng hạn new, static method hoặc static field access.
6. Nếu có lỗi, đọc cause chain của ExceptionInInitializerError và kiểm tra các lần sử dụng sau khi lớp đã bị đánh dấu erroneous.
7. Nếu có nhiều luồng, xác định luồng nào thực hiện initialization và luồng nào đang chờ.
8. Kiểm tra việc unload class loader nếu nghi ngờ dữ liệu static giữ tài nguyên hoặc đối tượng lâu hơn dự kiến.

Không nên chẩn đoán lỗi chỉ bằng cách xem giá trị cuối cùng của trường. Hãy phân biệt giá trị mặc định, ConstantValue và các phép gán trong <clinit> để tìm đúng thời điểm trạng thái thay đổi.

## 10. Những nhầm lẫn thường gặp

1. **“Preparation chạy static block.”** Không đúng. Preparation tạo dữ liệu static và gán giá trị mặc định; static initializer chạy trong initialization.
2. **“Trường static bắt đầu bằng giá trị ghi trong mã nguồn ngay khi loading.”** Không chính xác. Lớp phải đi qua preparation và initialization; constant variable có cơ chế ConstantValue riêng.
3. **“ConstantValue và <clinit> là một việc.”** Không đúng. ConstantValue là class-file attribute dùng cho constant variable; <clinit> chứa các thao tác khởi tạo được thực thi.
4. **“Mọi trường static final đều là hằng số compile-time.”** Không đúng. Kiểu và biểu thức khởi tạo phải đáp ứng định nghĩa constant variable.
5. **“Đọc bất kỳ static field nào cũng khởi tạo lớp.”** Không đúng. Việc đọc constant variable không kích hoạt initialization của lớp khai báo nó.
6. **“Mỗi instance có bản sao của trường static.”** Không đúng. Trường static thuộc về lớp khai báo và được chia sẻ ở cấp lớp.
7. **“HotSpot bắt buộc lưu toàn bộ dữ liệu static trong Metaspace.”** Không đúng. Metadata lớp nằm trong Metaspace, còn giá trị trường static của HotSpot hiện đại gắn với class mirror trong heap; đây là chi tiết triển khai, không phải yêu cầu vật lý chung của đặc tả.
8. **“Nếu <clinit> thất bại, JVM sẽ thử chạy lại ở lần truy cập kế tiếp.”** Không đúng. Lớp bị đánh dấu erroneous; lần sử dụng tiếp theo có thể thất bại với NoClassDefFoundError.

## Kết luận

Preparation là bước trong linking nơi JVM tạo vùng lưu trữ cho các trường static và thiết lập giá trị mặc định. Constant variable có thể nhận giá trị qua ConstantValue trong class file. Những phép gán static thông thường và static block được thực thi trong initialization, thường nằm trong phương thức <clinit>.

Khi phân tích vòng đời lớp, hãy tách biệt loading, linking và initialization; đồng thời phân biệt dữ liệu static với dữ liệu instance, giá trị mặc định với giá trị khởi tạo và ConstantValue với bytecode của <clinit>. javap giúp quan sát cấu trúc class file, còn log và công cụ runtime giúp xác định thời điểm lớp thực sự được khởi tạo. Đây là cơ sở để điều tra lỗi khởi tạo, thứ tự static và các vấn đề vòng đời class loader trong JVM.
