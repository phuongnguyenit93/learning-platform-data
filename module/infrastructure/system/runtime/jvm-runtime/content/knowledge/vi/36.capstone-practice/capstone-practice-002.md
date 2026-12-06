# Thực nghiệm thời điểm nạp lớp, liên kết và khởi tạo static

Khi một class được dùng lần đầu, JVM không nhất thiết thực hiện mọi công việc trong một bước. Vòng đời class có các giai đoạn loading, linking và initialization. Linking gồm verification, preparation và resolution; một phần resolution có thể được thực hiện trễ khi runtime cần đến symbolic reference. Initialization chạy các static field initializer và static block đã được biên dịch vào method đặc biệt <clinit>.

Phân biệt các giai đoạn này giúp giải thích vì sao class có thể đã được load nhưng static block chưa chạy, vì sao một lỗi verification có thể xuất hiện trước khi method được gọi, vì sao đọc compile-time constant không nhất thiết kích hoạt initialization và vì sao hai thread cùng chạm vào một class có thể khiến một thread phải chờ. Bài thực hành sẽ dùng log, reflection và timestamp để quan sát các mốc này, đồng thời kiểm tra thứ tự khởi tạo và hành vi khi initialization thất bại.

Bài học thuộc phần Thực hành tổng hợp của module RUNTIME_JVM_RUNTIME. Nội dung tập trung vào phép thử có thể chạy lại, cách đọc class loading/initialization logs và giới hạn của việc suy ra thời gian linking từ log.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt loading, linking và initialization theo vòng đời class của JVM.
- Giải thích verification, preparation và resolution.
- Nhận biết những thao tác nào kích hoạt class initialization.
- Phân biệt compile-time constant với static field cần initialization.
- Quan sát thứ tự static field initializer, static block, superclass và interface có default method.
- Dùng Class.forName với cờ initialize để điều khiển thí nghiệm.
- Đọc class loading, class initialization và verification logs.
- Hiểu đồng bộ hóa khi nhiều thread cùng khởi tạo một class.
- Nhận diện ExceptionInInitializerError, NoClassDefFoundError và deadlock do vòng phụ thuộc initialization.
- Viết kết luận từ timestamp và log mà không đánh đồng class loading với class initialization.

## 1. Ba giai đoạn trong vòng đời class

Vòng đời một class thường được mô tả bằng ba giai đoạn lớn:

~~~text
                 Class được yêu cầu
                         |
                         v
                    LOADING
              tìm bytecode và định nghĩa
                         |
                         v
                    LINKING
              +---------------------+
              | Verification        |
              | Preparation         |
              | Resolution          |
              +---------------------+
                         |
                         v
                 INITIALIZATION
              chạy static field init
              và static initializer
                         |
                         v
                Class đã khởi tạo
~~~

Đây là mô hình khái niệm. JVM có thể trì hoãn một số công việc linking, đặc biệt resolution, cho đến khi symbolic reference cần được sử dụng. Các class cũng có thể được load và link trong những thời điểm khác nhau tùy đường thực thi.

### 1.1. Loading

Loading là quá trình JVM tìm biểu diễn bytecode của class/interface và tạo runtime representation. Class loader xác định nguồn bytecode, đọc bytes và gọi cơ chế định nghĩa class như defineClass.

Loading trả lời:

- Binary name của class là gì?
- Loader nào đang yêu cầu class?
- Bytecode đến từ JAR, directory, module hay nguồn tùy chỉnh?
- Class đã được loader đó nạp trước đây chưa?

Loading chưa có nghĩa static field initializer đã chạy.

### 1.2. Linking

Linking chuẩn bị class để JVM có thể thực thi an toàn. Theo mô hình JVM, linking gồm:

1. Verification.
2. Preparation.
3. Resolution.

Các bước có thể được thực hiện từng phần hoặc trễ tùy implementation và thời điểm runtime cần thông tin.

### 1.3. Initialization

Initialization thực thi các initializer của class:

- Gán giá trị cho static fields theo thứ tự khai báo.
- Chạy static initializer blocks theo thứ tự văn bản.
- Thực thi phần code được biên dịch vào method đặc biệt <clinit>.

Initialization chỉ diễn ra một lần cho mỗi class identity trong một class loader. Hai class cùng binary name nhưng do hai defining loader khác nhau định nghĩa là hai class identity; mỗi identity có quá trình initialization riêng.

## 2. Linking gồm những gì?

### 2.1. Verification

Verification kiểm tra bytecode có tuân thủ các ràng buộc an toàn của JVM hay không. Một số nội dung được kiểm tra:

- Cấu trúc class file và constant pool hợp lệ.
- Kiểu dữ liệu trên operand stack và local variables nhất quán.
- Các lệnh bytecode được dùng đúng.
- Control flow và stack map frames phù hợp.
- Quy tắc truy cập và một số ràng buộc của class file.

Verification giúp JVM phát hiện bytecode không hợp lệ trước hoặc trong quá trình sử dụng class. Nó không chứng minh logic nghiệp vụ đúng và cũng không thay thế mọi kiểm tra bảo mật của ứng dụng.

### 2.2. Preparation

Preparation tạo các static fields và đặt giá trị mặc định theo kiểu dữ liệu. Ở giai đoạn này, JVM chưa chạy các biểu thức gán static trong source code.

Ví dụ:

~~~java
public class Limits {
    static int retries = 5;
    static Object cache = new Object();
}
~~~

Trong preparation:

- retries nhận giá trị mặc định của int là 0.
- cache nhận giá trị mặc định của reference là null.

Khi initialization chạy, các biểu thức gán mới được thực thi:

- retries thành 5.
- cache trỏ đến object mới.

Phân biệt này rất quan trọng khi một class khác quan sát trạng thái trong các tình huống initialization phức tạp hoặc đệ quy.

### 2.3. Resolution

Resolution chuyển symbolic references trong runtime constant pool thành các tham chiếu runtime cụ thể, chẳng hạn xác định class, field hoặc method được tham chiếu.

Ví dụ bytecode có thể chứa symbolic reference đến:

- Một class khác.
- Một field.
- Một method.
- Một interface method.

JVM có thể resolve một số symbolic reference sớm hoặc trì hoãn đến lần đầu cần dùng. Vì vậy:

- Class đã được load không có nghĩa mọi reference đã được resolve.
- Log không nhất thiết cho thấy một pha resolution duy nhất, liên tục.
- Lỗi liên quan symbolic reference có thể xuất hiện khi đường code lần đầu chạm đến reference đó.

Các lỗi có thể liên quan gồm NoClassDefFoundError, NoSuchMethodError, NoSuchFieldError, IllegalAccessError và IncompatibleClassChangeError. Cần đọc nguyên nhân cụ thể; không phải mọi lỗi trong nhóm này đều chỉ do resolution.

## 3. Điều gì kích hoạt initialization?

Java Language Specification định nghĩa các thao tác active use làm class được khởi tạo khi cần. Những trường hợp phổ biến:

- Tạo instance bằng new.
- Gọi static method được khai báo trong class.
- Đọc hoặc ghi static field không phải compile-time constant.
- Một số thao tác reflection yêu cầu giá trị static hoặc tạo instance.
- Class.forName với initialize=true.

Các trường hợp thường không tự kích hoạt initialization:

- Gọi ClassLoader.loadClass.
- Class.forName với initialize=false.
- Lấy class literal như Example.class.
- Đọc compile-time constant đã được compiler inline vào caller.
- Một số thao tác introspection như lấy danh sách declared methods/fields, nếu chưa đọc static value hoặc tạo instance.

Không suy ra initialization chỉ từ việc class name xuất hiện trong source code. Cần xác định bytecode/runtime operation thực sự được thực hiện.

### 3.1. new

~~~java
Example value = new Example();
~~~

Trước khi tạo instance đầu tiên của Example, JVM bảo đảm Example đã được khởi tạo. Superclass cần thiết cũng được khởi tạo theo quy tắc.

### 3.2. Gọi static method

~~~java
Example.run();
~~~

Nếu Example chưa được khởi tạo, JVM thực hiện initialization trước khi static method chạy.

### 3.3. Đọc static field không phải constant variable

~~~java
int timeout = Settings.DEFAULT_TIMEOUT;
~~~

Nếu DEFAULT_TIMEOUT không phải compile-time constant variable, truy cập field sẽ kích hoạt initialization của class/interface khai báo field theo quy tắc JVM.

### 3.4. Compile-time constant

Một constant variable là final variable kiểu primitive hoặc String được khởi tạo bằng constant expression. Compiler có thể inline giá trị vào bytecode của caller.

~~~java
public class Settings {
    public static final int RETRIES = 3;
    public static final String MODE = "safe";
    public static final Integer BOXED_RETRIES = 3;
}
~~~

RETRIES và MODE có thể là constant variables. BOXED_RETRIES không phải constant variable vì kiểu của nó là Integer, không phải primitive hoặc String.

Do đó, đọc Settings.RETRIES hoặc Settings.MODE không nhất thiết khởi tạo Settings. Đọc Settings.BOXED_RETRIES là truy cập static field thực và có thể kích hoạt initialization.

### 3.5. Class literal

~~~java
Class<?> type = Settings.class;
~~~

Class literal có thể làm class được load nếu cần, nhưng không phải active use kích hoạt class initialization. Đừng dùng class literal như bằng chứng static initializer đã chạy.

## 4. Thứ tự static initialization

Trong một class, static field initializers và static blocks chạy theo thứ tự xuất hiện trong source. Chúng được kết hợp thành logic của <clinit>.

~~~java
public class OrderDemo {
    static {
        System.out.println("static block A");
    }

    static int value = printAndReturn();

    static {
        System.out.println("static block B");
    }

    private static int printAndReturn() {
        System.out.println("field initializer");
        return 7;
    }
}
~~~

Thứ tự quan sát:

1. static block A.
2. field initializer.
3. static block B.

### 4.1. Giá trị mặc định trước initializer

Preparation đặt default values trước khi initialization thực thi. Trong initialization, các field initializer và static blocks chạy theo thứ tự văn bản.

Nếu static block đọc một field được khai báo phía dưới, field đó có thể vẫn đang giữ giá trị mặc định tại thời điểm đọc.

~~~java
public class TextualOrder {
    static {
        System.out.println("first read = " + value);
    }

    static int value = 42;
}
~~~

Kết quả first read có thể là 0 vì static block chạy trước biểu thức gán value = 42. Đây là lý do nên đặt các static dependencies theo thứ tự rõ ràng và tránh logic phụ thuộc thứ tự khó thấy.

### 4.2. Khởi tạo superclass trước subclass

Khi một class được khởi tạo, superclass của nó phải được khởi tạo trước. Sau đó, initializer của class hiện tại mới chạy.

~~~java
class Parent {
    static {
        System.out.println("Parent initialized");
    }
}

class Child extends Parent {
    static {
        System.out.println("Child initialized");
    }
}
~~~

Khi active use Child lần đầu, output sẽ cho thấy Parent trước Child.

### 4.3. Interface có default method

Khi khởi tạo một class, JVM cũng phải khởi tạo các superinterfaces cần thiết theo quy tắc của Java, đặc biệt các superinterfaces khai báo default methods. Quy tắc duyệt có thứ tự và có tính đệ quy theo đặc tả.

Không phải mọi interface cha đều được khởi tạo chỉ vì một class implement interface đó. Interface không có default method có thể không được initialize ở thời điểm class implement được initialize.

### 4.4. Khởi tạo interface trực tiếp

Khi một interface được active use theo quy tắc initialization, việc khởi tạo interface đó không đồng nghĩa tất cả superinterfaces của nó đều được khởi tạo. Hãy phân biệt quy tắc khởi tạo class với quy tắc khởi tạo interface.

## 5. Thực hành A: Class.forName điều khiển initialization

Tạo thư mục lab:

~~~text
class-init-lab/
  src/
    lab/InitTimingLab.java
    lab/Target.java
  out/
~~~

### 5.1. Class mục tiêu

File Target.java:

~~~java
package lab;

public class Target {
    public static final int COMPILE_TIME_VALUE = 42;
    public static final String COMPILE_TIME_TEXT = "constant";

    public static final Integer BOXED_VALUE = 42;
    public static int runtimeValue = mark("runtimeValue", 7);

    static {
        System.out.println("Target static block");
    }

    private static int mark(String label, int value) {
        System.out.println("initialize " + label);
        return value;
    }

    public static void run() {
        System.out.println("Target.run");
    }
}
~~~

### 5.2. Chương trình thí nghiệm

File InitTimingLab.java:

~~~java
package lab;

public final class InitTimingLab {
    public static void main(String[] args) throws Exception {
        String name = "lab.Target";
        ClassLoader loader = InitTimingLab.class.getClassLoader();

        System.out.println("1. before Class.forName(false)");
        Class<?> type = Class.forName(name, false, loader);
        System.out.println("2. after Class.forName(false)");
        System.out.println("class = " + type.getName());
        System.out.println("loader = " + type.getClassLoader());

        System.out.println("3. before reading compile-time constant");
        System.out.println(Target.COMPILE_TIME_VALUE);
        System.out.println("4. after reading compile-time constant");

        System.out.println("5. before reading boxed field");
        System.out.println(Target.BOXED_VALUE);
        System.out.println("6. after reading boxed field");

        System.out.println("7. before Class.forName(true)");
        Class.forName(name, true, loader);
        System.out.println("8. after Class.forName(true)");
    }
}
~~~

### 5.3. Biên dịch và chạy

~~~bash
javac -d out src/lab/Target.java src/lab/InitTimingLab.java
java -cp out lab.InitTimingLab
~~~

### 5.4. Điều cần quan sát

- Class.forName với initialize=false yêu cầu load class nhưng không chạy static initializer.
- In tên class và defining loader không tự kích hoạt initialization.
- Đọc COMPILE_TIME_VALUE có thể được compiler inline, vì vậy không cần initialize Target.
- Đọc BOXED_VALUE là truy cập static field không phải constant variable, nên Target được initialize trước khi trả giá trị.
- Class.forName với initialize=true không chạy initializer lần thứ hai nếu class đã được khởi tạo.

Vì BOXED_VALUE được đọc trước bước Class.forName(true), các dòng initialize runtimeValue và Target static block sẽ xuất hiện trước marker số 6. Lần gọi Class.forName(true) sau đó chỉ xác nhận class đã được khởi tạo.

### 5.5. Kiểm tra bytecode

Dùng javap:

~~~bash
javap -classpath out -c -verbose lab.InitTimingLab
~~~

Tìm đoạn bytecode đọc COMPILE_TIME_VALUE. Compiler thường đã thay giá trị constant trực tiếp vào caller, nên không có getstatic đến Target.COMPILE_TIME_VALUE. Đối với BOXED_VALUE, bytecode thường có getstatic.

Bytecode là bằng chứng tốt để giải thích vì sao một biểu thức source code không tạo active use ở runtime.

## 6. Thực hành B: Thứ tự superclass, interface và static block

Tạo các class:

~~~java
package lab;

class Base {
    static {
        System.out.println("Base <clinit>");
    }
}

interface Marker {
    int VALUE = InitLog.print("Marker field");
}

interface WithDefault {
    int VALUE = InitLog.print("WithDefault field");

    default void execute() {
        System.out.println("default execute");
    }
}

class InitLog {
    static int print(String message) {
        System.out.println(message);
        return 1;
    }
}

class Derived extends Base implements Marker, WithDefault {
    static {
        System.out.println("Derived <clinit>");
    }
}
~~~

Tạo main:

~~~java
package lab;

public final class OrderLab {
    public static void main(String[] args) throws Exception {
        System.out.println("before Derived");
        Class.forName("lab.Derived", true, OrderLab.class.getClassLoader());
        System.out.println("after Derived");
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac -d out src/lab/*.java
java -cp out lab.OrderLab
~~~

Kết quả cần được diễn giải theo quy tắc:

- Base được khởi tạo trước Derived.
- Superinterface khai báo default method có thể cần được khởi tạo trước class implement.
- Marker không khai báo default method; không kết luận nó đã được initialize chỉ vì Derived được khởi tạo.
- Nếu đọc Marker.VALUE trực tiếp, thao tác đó có thể kích hoạt initialization của interface Marker.

Để quan sát rõ hơn, thêm static block vào từng interface và thử active use interface trực tiếp. Lưu ý field trong interface mặc định là public static final; nếu initializer không phải constant expression, field initialization vẫn là một phần của quá trình interface initialization.

## 7. Thực hành C: Quan sát class loading và initialization logs

HotSpot unified logging có các tag liên quan class loading và initialization. Ví dụ:

~~~bash
java \
  -Xlog:class+load=info,class+init=info,verification=info \
  -cp out lab.InitTimingLab
~~~

Có thể ghi log ra file:

~~~bash
java \
  -Xlog:class+load=info,class+init=info,verification=info:file=/evidence/class-lifecycle.log:time,uptime,level,tags \
  -cp out lab.InitTimingLab
~~~

Tag và mức log phụ thuộc JDK. Xác nhận trên runtime đang dùng bằng:

~~~bash
java -Xlog:help
~~~

### 7.1. class+load

Log class+load giúp quan sát class được nạp, nguồn class và một số thông tin loader. Dùng nó để xác định class xuất hiện trước hay sau một mốc ứng dụng.

Log class load không chứng minh static initializer đã chạy.

### 7.2. class+init

Log class+init giúp quan sát các sự kiện liên quan class initialization. Đối chiếu với marker trong static blocks để xác nhận thứ tự và thời điểm.

Một class có thể xuất hiện trong class+load từ trước nhưng chỉ được initialize khi active use xảy ra.

### 7.3. verification

Verification logging có thể cung cấp bằng chứng về quá trình bytecode verification. Mức chi tiết và cách hiển thị tùy JDK. Không phải mọi bước linking đều có một dòng log tương ứng dễ nhận diện.

### 7.4. Resolution

Resolution có thể được thực hiện lazy. Một số JDK có thể cung cấp log liên quan class resolution; kiểm tra tag có sẵn qua -Xlog:help. Đừng mặc định có một event duy nhất đánh dấu toàn bộ linking đã hoàn tất.

## 8. Đo thời gian từng mốc

Có thể dùng System.nanoTime để đo khoảng thời gian giữa các thao tác trong cùng process.

~~~java
long start = System.nanoTime();
Class<?> type = Class.forName("lab.Target", false, loader);
long loaded = System.nanoTime();

Class.forName("lab.Target", true, loader);
long initialized = System.nanoTime();

System.out.printf(
        "load request elapsed=%.3f ms%n",
        (loaded - start) / 1_000_000.0);
System.out.printf(
        "init request additional=%.3f ms%n",
        (initialized - loaded) / 1_000_000.0);
~~~

### 8.1. Không gọi đây là phép đo linking chính xác

Khoảng thời gian Class.forName(false) đo đường đi của lời gọi đó: tìm class, load nếu cần và các công việc runtime cần thiết tại thời điểm đó. Nó không đảm bảo toàn bộ verification, preparation và resolution đã hoàn tất.

Khoảng thời gian Class.forName(true) có thể bao gồm initialization và cả công việc linking/resolution còn trì hoãn. Do đó, không được gán toàn bộ delta cho riêng <clinit> nếu chưa có bằng chứng khác.

### 8.2. Đo <clinit> riêng

Trong lab, có thể ghi marker System.nanoTime ngay đầu và cuối static block hoặc helper được gọi từ field initializer. Cách này đo phần code do ứng dụng kiểm soát, nhưng vẫn có overhead từ logging và runtime.

Không dùng System.out.println trong benchmark chính xác cao. Console I/O có thể tốn nhiều thời gian hơn công việc initialization đang đo. Dùng marker tối giản hoặc JFR/event instrumentation và chạy nhiều lần trong process mới.

### 8.3. Class initialization chỉ một lần

Một class identity chỉ được initialize một lần. Nếu chạy nhiều lần Class.forName(true) trong cùng process, lần sau không đo lại static initialization. Để so sánh cold initialization, mỗi trial cần một JVM process mới hoặc một class identity mới trong class loader riêng.

## 9. Đồng bộ hóa khi nhiều thread khởi tạo cùng class

JVM bảo đảm class initialization được đồng bộ. Một thread thực hiện initialization; các thread khác cần chờ cho đến khi quá trình đó hoàn tất.

### 9.1. Mô hình

~~~text
Thread A: active use Target
       |
       v
   bắt đầu <clinit>
       |
       +------------------+
       |                  |
       v                  v
Thread B: active use   Thread C: active use
Target                 Target
       |                  |
       v                  v
    chờ init            chờ init
       |                  |
       +--------+---------+
                |
                v
       Thread A hoàn tất init
                |
                v
       B và C tiếp tục
~~~

Các thread khác nhìn thấy trạng thái đã khởi tạo theo quy tắc memory synchronization của JVM. Không cần tự tạo synchronized block quanh static initializer để bảo đảm initialization một lần.

### 9.2. Static initializer chạy lâu

Nếu <clinit> thực hiện I/O, gọi network, chờ lock hoặc khởi tạo dependency nặng, thread đầu tiên sẽ bị giữ lại. Những thread khác active use class cũng có thể phải chờ.

Tránh đặt công việc có thể block hoặc phụ thuộc hệ thống bên ngoài trong static initializer. Ưu tiên lazy initialization có API lifecycle và timeout rõ ràng.

### 9.3. Deadlock do vòng phụ thuộc

Hai class có thể tạo vòng phụ thuộc khi khởi tạo:

- Thread A bắt đầu initialize ClassA rồi cần ClassB.
- Thread B bắt đầu initialize ClassB rồi cần ClassA.
- Mỗi thread giữ tiến trình initialization của class mình và chờ class còn lại.

Đây có thể tạo class initialization deadlock. Thread dump có thể cho thấy thread đang chờ trong đường code liên quan class initialization.

Thiết kế tránh static initializer gọi chéo giữa nhiều subsystem. Đưa dependency graph vào bước bootstrap tường minh thường dễ kiểm soát hơn.

## 10. Lỗi khi static initialization thất bại

Nếu code trong class initializer ném exception, class có thể trở thành erroneous trong class loader đó.

### 10.1. ExceptionInInitializerError

Nếu exception không phải Error thoát khỏi initializer, JVM thường bọc nó trong ExceptionInInitializerError ở lần initialization thất bại đầu tiên.

~~~java
public class BrokenConfig {
    static {
        if (System.getProperty("lab.fail") != null) {
            throw new IllegalStateException("configuration unavailable");
        }
    }
}
~~~

Chạy:

~~~bash
java -Dlab.fail=true -cp out lab.BrokenConfigDemo
~~~

Lần active use đầu tiên có thể báo ExceptionInInitializerError với cause là IllegalStateException.

### 10.2. NoClassDefFoundError ở lần dùng sau

Sau khi class initialization thất bại, class identity đó không được xem như đã khởi tạo thành công. Những lần active use tiếp theo thường ném NoClassDefFoundError với thông tin rằng class không thể được khởi tạo.

Đây là lý do log có thể cho thấy ExceptionInInitializerError ở lần đầu và NoClassDefFoundError ở các request sau. Cần tìm lỗi gốc ở lần initialization đầu tiên.

### 10.3. Phục hồi bằng class loader mới?

Class identity bị đánh dấu erroneous trong defining loader hiện tại. Một defining loader khác có thể định nghĩa một class identity mới từ bytecode tương ứng, nhưng đây không phải cách phục hồi thông thường cho ứng dụng.

Không tạo loader mới chỉ để che giấu static initialization failure. Hãy sửa nguyên nhân gốc và quản lý lifecycle một cách rõ ràng.

## 11. Lazy initialization và initialization-on-demand holder

Một cách trì hoãn tạo singleton là initialization-on-demand holder:

~~~java
public final class ServiceRegistry {
    private ServiceRegistry() {}

    private static class Holder {
        static final ServiceRegistry INSTANCE = new ServiceRegistry();
    }

    public static ServiceRegistry instance() {
        return Holder.INSTANCE;
    }
}
~~~

Holder chỉ được initialize khi instance() truy cập Holder.INSTANCE lần đầu. JVM bảo đảm class initialization đồng bộ, nên mẫu này có thể tạo lazy singleton an toàn khi constructor không có side effect nguy hiểm.

### 11.1. Khi nào holder không phù hợp?

- Initialization cần tham số runtime.
- Cần retry khi dependency tạm thời chưa sẵn sàng.
- Cần close/shutdown rõ ràng.
- Initialization có thể thất bại và cần policy phục hồi.
- Có nhiều cấu hình hoặc tenant riêng.

Trong các trường hợp đó, một lifecycle manager hoặc dependency injection container thường phù hợp hơn static initializer.

## 12. Phân biệt class loading với class initialization trong log

Một class có thể được load sớm do:

- Một class khác tham chiếu nó trong constant pool.
- Framework scan classpath.
- Reflection hoặc service discovery.
- Verification/resolution của một đường thực thi.
- Class loader chủ động load class.

Nhưng static initialization chỉ chạy khi có active use theo quy tắc.

### 12.1. Ví dụ

~~~text
10.000 ms  class lab.Target loaded
10.005 ms  application continues bootstrap
10.100 ms  endpoint becomes ready
12.500 ms  first request accesses Target.BOXED_VALUE
12.501 ms  Target initialization begins
12.503 ms  Target initialization completes
~~~

Trong ví dụ, Target được load trước readiness nhưng chỉ initialize khi request đầu tiên chạm static field. Nếu chỉ đo startup đến readiness, chi phí initialization bị bỏ qua và xuất hiện trong latency request đầu.

### 12.2. Vì sao framework có thể làm class load sớm?

Framework có thể scan annotations, đọc metadata hoặc tạo proxy trong startup. Các thao tác này có thể load nhiều class. Không phải mọi thao tác reflection đều initialize class, nhưng framework có thể chủ động tạo instance hoặc đọc static field khiến initialization xảy ra.

Khi điều tra, cần phân biệt:

- Class được load để đọc metadata.
- Class được verify/link.
- Class được initialize vì active use.
- Instance được tạo và constructor chạy.

## 13. Đo startup và first-use latency

Nếu mục tiêu là tối ưu startup, cần xác định initialization diễn ra trước hay sau readiness.

### 13.1. Các mốc cần ghi

- Process start.
- JVM bootstrap complete theo mốc được chọn.
- Class loaded.
- Class initialized.
- Application ready.
- First request start/end.

### 13.2. Phân tích chuyển chi phí

Một thay đổi lazy initialization có thể làm readiness nhanh hơn nhưng tăng first-request latency. Ngược lại, eager initialization làm startup dài hơn nhưng giảm độ trễ request đầu.

Đánh giá cả hai:

| Chiến lược | Readiness | First request | Failure visibility |
|---|---|---|---|
| Eager initialization | Có thể chậm hơn | Thường ít việc khởi tạo hơn | Lỗi xuất hiện lúc startup |
| Lazy initialization | Có thể nhanh hơn | Có thể chậm ở lần đầu | Lỗi xuất hiện khi feature được dùng |

Không có lựa chọn tốt cho mọi hệ thống. Quyết định phụ thuộc SLO, traffic pattern, readiness semantics và khả năng retry.

## 14. Công cụ hỗ trợ điều tra

### 14.1. Unified logging

~~~bash
java -Xlog:class+load=info,class+init=info -jar application.jar
~~~

Kiểm tra tag bằng java -Xlog:help trên đúng JDK.

### 14.2. javap

~~~bash
javap -c -verbose -classpath out lab.InitTimingLab
javap -c -verbose -classpath out lab.Target
~~~

Tìm:

- getstatic/putstatic.
- invokestatic.
- new.
- Method <clinit>.
- ConstantValue attribute.

Bytecode giúp giải thích active use và compile-time constant inlining.

### 14.3. JFR

JFR có thể bổ sung timeline về class loading, thread start, allocation, CPU và GC. Event có sẵn phụ thuộc JDK và recording settings. Dùng cùng JDK/settings khi so sánh.

~~~bash
jcmd <pid> JFR.start name=class-init settings=profile duration=5m filename=/evidence/class-init.jfr
~~~

JFR không nhất thiết cung cấp một event hoàn chỉnh cho mọi bước verification/preparation/resolution. Kết hợp với unified logs và application markers.

### 14.4. Thread dump

Nếu startup hoặc request đầu bị kẹt trong class initialization:

~~~bash
jcmd <pid> Thread.print
~~~

Tìm thread đang chờ hoặc đang chạy static initializer. Đối chiếu stack trace với class dependency và lock ownership. Một thread dump là snapshot; lấy thêm snapshot sau một khoảng thời gian nếu cần phân biệt chờ tạm thời với deadlock.

## 15. Quy trình thực nghiệm có thể lặp lại

1. Xác nhận JDK vendor/version/build và classpath.
2. Biên dịch lab từ source sạch.
3. Chạy từng thí nghiệm trong process mới để class chưa được initialize từ lần trước.
4. Bật class+load và class+init logs.
5. Ghi marker trước/sau Class.forName(false).
6. Quan sát class metadata mà không tạo instance.
7. Đọc compile-time constant và kiểm tra bytecode caller.
8. Đọc non-constant static field để kích hoạt initialization.
9. Thử superclass/interface ordering.
10. Chạy thử lỗi initializer trong process riêng.
11. Chạy thử nhiều thread cùng active use class.
12. Lưu log, output, JDK version và command line.
13. Lặp lại để tách chi phí startup khỏi filesystem/JIT/cache noise.

Không chạy nhiều biến thể trong cùng process nếu mục tiêu là đo first initialization, vì class identity chỉ được initialize một lần.

## 16. Những nhầm lẫn thường gặp

1. **“Class đã load thì static block đã chạy.”** Không đúng. Loading và initialization là hai giai đoạn khác nhau.
2. **“Class.forName(name, false, loader) khởi tạo class.”** Không đúng. Cờ false yêu cầu không initialize class.
3. **“ClassLoader.loadClass luôn chạy <clinit>.”** Không đúng. Loading không tự đồng nghĩa initialization.
4. **“Linking luôn hoàn tất ngay sau loading.”** Không đúng. Resolution có thể lazy.
5. **“Preparation chạy biểu thức gán static trong source.”** Không đúng. Preparation đặt default values; biểu thức gán chạy trong initialization.
6. **“Đọc mọi static final đều không initialize.”** Không đúng. Chỉ constant variables phù hợp có thể được inline; object/reference hoặc giá trị không phải constant expression vẫn cần field access.
7. **“Class literal kích hoạt initialization.”** Không đúng. Class literal không phải active use kích hoạt initialization.
8. **“Static block của subclass chạy trước superclass.”** Không đúng. Superclass được initialize trước.
9. **“Initialize một class luôn initialize tất cả interface cha.”** Không đúng. Quy tắc đặc biệt liên quan superinterfaces khai báo default methods; interface không có default method không tự động initialize chỉ vì class implement nó.
10. **“Static initializer chạy lại mỗi lần gọi static method.”** Không đúng. Mỗi class identity chỉ initialize một lần.
11. **“Mọi thread cùng chạy static initializer.”** Không đúng. JVM đồng bộ initialization; các thread khác chờ.
12. **“ExceptionInInitializerError là lỗi gốc.”** Không nhất thiết. Kiểm tra cause và lần active use đầu tiên.
13. **“NoClassDefFoundError luôn có nghĩa thiếu file class.”** Không đúng. Nó cũng có thể xuất hiện khi class trước đó initialization thất bại.
14. **“Thời gian Class.forName(false) là toàn bộ linking time.”** Không đúng. Runtime có thể trì hoãn resolution và các công việc khác.
15. **“Log class+load chứng minh class đã initialize.”** Không đúng. Cần class+init hoặc marker tương ứng.

## 17. Mẫu báo cáo thí nghiệm

~~~text
Experiment:
JDK vendor/version/build:
OS / architecture:
Classpath / module path:
JVM flags:
Process run ID:

Class under test:
Defining loader:

Observed events:
  Load request start/end:
  Initialization start/end:
  Static field/block order:
  Superclass/interface order:
  First active use:

Evidence:
  class+load log:
  class+init log:
  verification/resolution evidence:
  javap output:
  JFR recording:

Result:
  Which operation triggered initialization?
  Which work was deferred?
  Any failure or waiting thread?
  Readiness vs first-use impact:

Limitations:
  Instrumentation overhead:
  Resolution not directly isolated:
  Other environmental noise:
~~~

Ghi rõ đơn vị thời gian, process mới hay process đã chạy, và liệu class identity đã được initialize trước đó hay chưa.

## 18. Checklist hoàn thành

- Đã đọc đúng ba giai đoạn loading, linking và initialization.
- Đã phân biệt verification, preparation và resolution.
- Đã chạy Class.forName với initialize=false và true.
- Đã kiểm tra defining loader.
- Đã quan sát class load trước class initialization.
- Đã kiểm tra compile-time constant bằng javap.
- Đã kích hoạt initialization qua non-constant static field.
- Đã quan sát thứ tự static field initializer và static blocks.
- Đã kiểm tra superclass và interface có default method.
- Đã thử nhiều thread cùng active use class.
- Đã quan sát lỗi ExceptionInInitializerError và lần dùng sau.
- Đã đọc unified class loading/initialization logs.
- Đã phân biệt mốc JVM startup, readiness và first-use latency.
- Đã ghi giới hạn của phép đo và deferred resolution.

## Kết luận

Loading, linking và initialization là các giai đoạn khác nhau trong vòng đời class. Loading tìm và định nghĩa bytecode; linking gồm verification, preparation và resolution; initialization chạy static field initializers và static blocks trong <clinit>. Resolution có thể được thực hiện lazy, vì vậy không nên coi một mốc class load là bằng chứng toàn bộ linking đã hoàn tất.

Thực nghiệm với Class.forName, compile-time constants, javap và unified logging cho thấy class có thể được load trước nhưng chỉ initialize khi có active use. Initialization chạy một lần cho mỗi class identity, theo thứ tự superclass và các superinterfaces cần thiết, đồng thời được JVM đồng bộ giữa các thread. Khi initializer thất bại, lần đầu có thể thấy ExceptionInInitializerError và lần dùng sau có thể thấy NoClassDefFoundError. Đo riêng readiness và first-use latency để phát hiện trường hợp ứng dụng chỉ chuyển chi phí initialization từ startup sang request đầu tiên.
