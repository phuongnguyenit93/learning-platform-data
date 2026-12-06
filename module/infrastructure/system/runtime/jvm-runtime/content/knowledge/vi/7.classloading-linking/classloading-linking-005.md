# Liên kết sớm, liên kết lười và thời điểm lỗi được bộc lộ

Một class Java có thể được nạp thành công nhưng vẫn chứa tham chiếu tới một class, field hoặc method chưa được JVM phân giải. Khi chương trình thực sự cần dùng tham chiếu đó, JVM phải xác định nó trỏ tới thành phần nào, kiểm tra quyền truy cập và xác nhận tương thích. Nếu không thể hoàn tất, lỗi liên kết sẽ xuất hiện.

Điểm quan trọng khi điều tra lỗi runtime là **thời điểm JVM thực hiện công việc liên kết và thời điểm lỗi được ném ra không nhất thiết trùng nhau**. JVM implementation có thể phân giải tham chiếu sớm hoặc trì hoãn đến khi cần dùng. Đặc tả JVM cho phép cả hai cách, đồng thời quy định lỗi phân giải phải được bộc lộ tại điểm chương trình trực tiếp hoặc gián tiếp sử dụng tham chiếu không hợp lệ.

Bài học này thuộc chương **Nạp và liên kết lớp** của module **RUNTIME_JVM_RUNTIME**. Module khám phá hoạt động bên trong JVM từ nạp lớp, thực thi bytecode, JIT, mô hình bộ nhớ, GC đến cơ chế luồng và quản lý tài nguyên; đồng thời thực hành đọc GC log, thread dump, heap dump và Java Flight Recorder để giải thích lỗi và tối ưu runtime.

Sau bài học, bạn có thể:

- Phân biệt loading, linking và initialization trong vòng đời class.
- Giải thích verification, preparation và resolution trong giai đoạn linking.
- Phân biệt eager resolution (liên kết/phân giải sớm) với lazy resolution (phân giải lười).
- Giải thích vì sao một ứng dụng có thể khởi động thành công nhưng chỉ lỗi khi một nhánh code được thực thi.
- Nhận diện các lỗi như VerifyError, NoSuchMethodError, NoSuchFieldError, IllegalAccessError và BootstrapMethodError.
- Phân biệt lỗi liên kết với lỗi khởi tạo class như ExceptionInInitializerError.
- Dùng log class loading, javap và công cụ runtime để khoanh vùng thời điểm lỗi.

## 1. Loading, linking và initialization là ba việc khác nhau

Trong JVM, quá trình đưa một class vào trạng thái có thể sử dụng thường được mô tả bằng ba giai đoạn:

1. **Loading (nạp lớp):** tìm bytecode, tạo biểu diễn class/interface trong JVM và tạo đối tượng Class tương ứng.
2. **Linking (liên kết):** kiểm tra class file, chuẩn bị dữ liệu class và phân giải symbolic reference.
3. **Initialization (khởi tạo):** thực thi initializer của class, gồm các phép gán static và khối static được compiler gom vào phương thức <clinit>.

~~~text
Tệp .class / nguồn bytecode
          |
          v
       Loading
          |
          v
       Linking
       /   |   \
      /    |    \
 Verification  Preparation  Resolution
      \    |    /
       \   |   /
          |
          v
    Initialization
          |
          v
   Class sẵn sàng cho
   các thao tác runtime
~~~

Sơ đồ thể hiện các thành phần logic của linking. Trong thực tế, JVM có thể đan xen việc nạp các dependency và phân giải tham chiếu trong quá trình thực hiện. Resolution có thể được tiến hành sớm hoặc trì hoãn; do đó không nên hiểu sơ đồ như một chuỗi thao tác vật lý bắt buộc chỉ diễn ra đúng một lần theo thứ tự đơn giản.

### Loading không đồng nghĩa với resolve toàn bộ tham chiếu

Một class file có thể chứa nhiều symbolic reference trong runtime constant pool, ví dụ:

- Tên class/interface.
- Tên field và descriptor của field.
- Tên method và descriptor của method.
- Method handle, method type, dynamic constant hoặc call site của invokedynamic.

Khi nạp class, JVM tạo cấu trúc runtime để biểu diễn class và constant pool. Việc có một symbolic reference trong constant pool không có nghĩa JVM đã phải phân giải tất cả các reference đó thành đối tượng runtime cụ thể.

Một số dependency phải được tìm thấy sớm để JVM có thể tạo hoặc xác minh class, chẳng hạn superclass hoặc interface được khai báo trong class header. Những dependency khác chỉ cần thiết khi một instruction cụ thể được thực thi.

### Linking không phải initialization

Linking xử lý tính hợp lệ và ý nghĩa của class file. Initialization thực thi mã khởi tạo static.

~~~java
class Settings {
    static {
        System.out.println("Settings initialized");
    }

    static int timeout = 500;
}
~~~

JVM có thể load, verify và prepare Settings trước khi chạy khối static. Dòng chữ chỉ xuất hiện khi class được initialize theo quy tắc active use. Việc một class đã được load hoặc link không có nghĩa <clinit> đã chạy.

## 2. Ba phần của linking

Theo mô hình JVM, linking gồm verification, preparation và resolution.

### 2.1. Verification: kiểm tra bytecode hợp lệ

Verification kiểm tra class file và bytecode đáp ứng các ràng buộc của JVM. Ví dụ:

- Cấu trúc class file và các attribute phải hợp lệ.
- Instruction phải dùng đúng loại toán hạng.
- Local variable và operand stack phải có trạng thái kiểu tương thích.
- Lời gọi method và giá trị trả về phải phù hợp descriptor.
- Luồng điều khiển và stack map frame phải nhất quán.
- Quy tắc sử dụng object chưa khởi tạo phải được tuân thủ.

Nếu bytecode vi phạm các điều kiện verification, JVM có thể ném **VerifyError**. Lỗi này khác với **NoSuchMethodError**: một lỗi nói bytecode không hợp lệ, lỗi còn lại nói symbolic reference tới method không thể được phân giải theo cấu trúc runtime.

### 2.2. Preparation: cấp phát dữ liệu class và gán giá trị mặc định

Preparation tạo các cấu trúc dữ liệu static cần thiết cho class và gán giá trị mặc định cho static field.

~~~java
class Limits {
    static int maxUsers = 100;
    static Object cache = new Object();
}
~~~

Ở giai đoạn preparation, static field được cấp phát và nhận giá trị mặc định theo kiểu:

- maxUsers nhận 0.
- cache nhận null.

Các phép gán 100 và new Object() thuộc initialization, không phải preparation. Vì vậy, cần phân biệt giá trị mặc định do preparation với giá trị cuối cùng sau khi <clinit> chạy.

Có một ngoại lệ quan trọng trong cách nhìn này: static field có thuộc tính ConstantValue (thường là biến constant primitive hoặc String được compiler biểu diễn phù hợp) có thể được gán giá trị hằng trong preparation theo quy tắc JVM. Không nên suy luận rằng mọi static field đều chờ <clinit> để nhận mọi giá trị.

### 2.3. Resolution: biến symbolic reference thành tham chiếu runtime

Class file thường lưu tên và descriptor thay vì địa chỉ runtime của class, field hay method. Resolution xác định symbolic reference đó trỏ tới thành phần nào trong môi trường class loader và kiểm tra các điều kiện liên quan.

Ví dụ source:

~~~java
User user = repository.findById(id);
~~~

Bytecode có thể chứa các tham chiếu tới class Repository, method findById và class User. JVM cần phân giải các symbolic reference phù hợp để thực hiện lời gọi và kiểm tra kiểu.

Resolution có thể bao gồm:

- Tìm class hoặc interface được nêu trong reference.
- Tìm field theo tên và descriptor trong class/interface hierarchy theo quy tắc JVM.
- Tìm method theo tên và descriptor, xét loại class/interface và cơ chế lookup tương ứng.
- Kiểm tra quyền truy cập.
- Kiểm tra tính tương thích giữa reference được biên dịch và cấu trúc class đang có lúc runtime.

Nếu class được biên dịch với một API nhưng lúc chạy lại gặp phiên bản API không tương thích nhị phân, resolution có thể thất bại.

## 3. Eager resolution và lazy resolution

### Eager resolution: thực hiện phân giải sớm

Eager resolution là cách JVM thực hiện resolution trước khi chương trình thực sự chạy tới instruction cần symbolic reference đó.

Ví dụ, JVM có thể phân giải một số reference khi đang liên kết class, hoặc trong một giai đoạn chuẩn bị trước khi thực thi method chứa reference.

Lợi ích có thể có:

- Phát hiện sớm một số vấn đề liên kết.
- Giảm công việc cần thực hiện ở lần đầu một reference được sử dụng.
- Cho phép implementation tổ chức và tối ưu metadata runtime theo cách thuận tiện.

Tuy nhiên, phân giải sớm không có nghĩa mọi lỗi đều được phép ném ngay tại thời điểm class vừa được load. Đặc tả JVM đặt ra quy tắc về thời điểm bộc lộ lỗi resolution; phần sau sẽ giải thích kỹ hơn.

### Lazy resolution: chỉ phân giải khi cần

Lazy resolution trì hoãn việc phân giải một symbolic reference cho đến khi chương trình thực hiện thao tác cần reference đó.

Ví dụ, một class có ba method:

~~~java
class ReportService {
    void start() {
        System.out.println("Service started");
    }

    void exportPdf() {
        PdfEngine engine = new PdfEngine();
        engine.export();
    }

    void exportCsv() {
        CsvEngine engine = new CsvEngine();
        engine.export();
    }
}
~~~

Nếu ứng dụng chỉ gọi start(), các reference chỉ cần cho đường chạy exportPdf() hoặc exportCsv() có thể chưa cần được resolve theo cách lazy. Việc một dependency tùy chọn bị thiếu có thể chỉ bộc lộ khi người dùng chọn chức năng tương ứng.

Lazy resolution có thể giúp ứng dụng chỉ phải xử lý những dependency cần cho đường chạy thực tế. Nhưng nó cũng khiến lỗi phụ thuộc vào nhánh code được thực thi và thời điểm người dùng đi tới nhánh đó.

Khả năng trì hoãn còn phụ thuộc verifier có cần thông tin kiểu của dependency đó để xác minh class hay không. Một class được nhắc tới trong bytecode, descriptor hoặc stack map có thể cần được nạp sớm hơn để kiểm tra tính hợp lệ. Vì vậy, ví dụ về nhánh export chỉ minh họa ý tưởng lazy resolution; không thể kết luận mọi class được nhắc trong method chưa gọi đều chắc chắn chưa bị nạp hoặc kiểm tra.

### JVM có thể kết hợp cả hai cách

Eager và lazy là hai chiến lược ở hai đầu của một phổ triển khai. JVM implementation có thể phân giải một số reference sớm và các reference khác khi cần. Không nên giả định tất cả class hoặc mọi constant pool entry đều được resolve cùng lúc.

| Khía cạnh | Eager resolution | Lazy resolution |
|---|---|---|
| Thời điểm làm công việc resolve | Sớm, trước khi instruction cần reference chạy | Khi reference được sử dụng |
| Công việc ở lần sử dụng đầu | Có thể ít hơn nếu đã resolve | Có thể phải thực hiện thêm lookup/linking |
| Khả năng quan sát lỗi | JVM có thể phát hiện lỗi sớm; thời điểm ném lỗi vẫn chịu quy tắc JVM | Lỗi thường gắn với đường chạy đầu tiên cần reference |
| Phụ thuộc nhánh code | Có thể resolve cả reference ở nhánh chưa chạy | Reference ở nhánh chưa chạy có thể chưa cần resolve |
| Mục tiêu | Chuẩn bị trước và giảm công việc ở lần dùng đầu | Trì hoãn công việc không cần thiết |

Không có một cờ portable trong Java để yêu cầu mọi JVM luôn resolve tất cả symbolic reference theo một chiến lược cụ thể. Đây là chi tiết implementation nằm trong giới hạn ngữ nghĩa của đặc tả JVM.

## 4. Quy tắc quan trọng: lỗi resolution được ném khi chương trình dùng reference

Đặc tả JVM cho phép implementation resolve symbolic reference sớm hoặc muộn. Nhưng nếu phát hiện lỗi trong quá trình resolution, lỗi phải được ném tại một điểm trong chương trình trực tiếp hoặc gián tiếp sử dụng symbolic reference không thể resolve.

Điều này tạo ra một khác biệt cần nhớ:

- JVM có thể **phát hiện** vấn đề trước.
- Nhưng thời điểm **ném lỗi quan sát được** phải gắn với việc chương trình sử dụng reference đó theo quy tắc đặc tả.

Vì vậy, một class có thể được nạp và một method có thể tồn tại trong bytecode mà chưa lập tức làm ứng dụng thất bại. Nếu method đó không được gọi, symbolic reference bên trong method có thể chưa tạo ra lỗi quan sát được. Khi đường chạy đi tới instruction cần reference, lỗi mới được bộc lộ.

### Ví dụ: method chỉ lỗi khi được gọi

Giả sử thư viện phiên bản 1 có:

~~~java
public class Greeter {
    public void greet() {
        System.out.println("Hello");
    }
}
~~~

Client được biên dịch với phiên bản 1:

~~~java
public class Client {
    public static void call() {
        new Greeter().greet();
    }
}
~~~

Sau đó runtime thay thư viện bằng phiên bản 2, trong đó method greet() đã bị xóa:

~~~java
public class Greeter {
    public void welcome() {
        System.out.println("Welcome");
    }
}
~~~

Ứng dụng:

~~~java
public class Main {
    public static void main(String[] args) {
        System.out.println("Application started");
        Client.call();
    }
}
~~~

Client.class vẫn chứa symbolic reference tới Greeter.greet(). Khi chạy với phiên bản 2, JVM có thể nạp Main, Client và Greeter; nhưng khi thực thi lời gọi tới method đã bị xóa, resolution không tìm được method tương ứng và **NoSuchMethodError** được ném.

Nếu Main không gọi Client.call(), lỗi ở reference Greeter.greet() có thể không được bộc lộ trên đường chạy đó.

### Cách dựng ví dụ với hai phiên bản thư viện

Có thể chia các file biên dịch thành các thư mục:

~~~text
demo/
+-- src-v1/
|   +-- Greeter.java
+-- src-v2/
|   +-- Greeter.java
+-- client-src/
|   +-- Client.java
|   +-- Main.java
+-- out-v1/
+-- app-classes/
+-- out-v2/
~~~

Biên dịch thư viện v1:

~~~bash
javac -d out-v1 src-v1/Greeter.java
~~~

Biên dịch client bằng API v1:

~~~bash
javac -cp out-v1 -d app-classes client-src/Client.java client-src/Main.java
~~~

Biên dịch thư viện v2:

~~~bash
javac -d out-v2 src-v2/Greeter.java
~~~

Chạy với thư viện v2 được đặt trước class client trên classpath:

~~~bash
java -cp "out-v2:app-classes" Main
~~~

Trên Windows, dấu phân tách classpath là dấu chấm phẩy:

~~~bat
java -cp "out-v2;app-classes" Main
~~~

Kết quả dự kiến là dòng Application started, sau đó NoSuchMethodError khi Client.call() thực hiện lời gọi greet(). Đây là ví dụ về lỗi tương thích nhị phân được bộc lộ ở điểm sử dụng method reference.

## 5. Không phải mọi dependency đều có thể chờ đến lần gọi method

Một số dependency là cấu trúc nền tảng của class. JVM cần chúng sớm để có thể tạo hoặc xác minh class.

Ví dụ:

~~~java
public class OrderService extends MissingBaseService {
}
~~~

Nếu MissingBaseService không có trong môi trường runtime, JVM không thể tạo class OrderService như khai báo. Lỗi có thể xuất hiện ngay khi chương trình cần load OrderService, dù chưa gọi method nào của nó.

Tương tự, class khai báo một interface bắt buộc phải được xác định để hoàn thành cấu trúc class. Các kiểu xuất hiện trong method descriptor hoặc bytecode cũng có thể cần được nạp trong quá trình verification hoặc khi kiểm tra tính tương thích.

Vì vậy, không nên áp dụng quy tắc “mọi dependency thiếu chỉ lỗi khi method được gọi” một cách máy móc. Cần xác định loại symbolic reference và thao tác đầu tiên yêu cầu nó.

| Dependency hoặc thao tác | Khi nào lỗi có thể bộc lộ |
|---|---|
| Superclass bị thiếu | Khi JVM cần load/link class con |
| Interface được class khai báo nhưng bị thiếu | Khi JVM cần xác định cấu trúc class |
| Method reference tới method đã bị xóa | Khi chương trình cần sử dụng reference đó |
| Field reference tới field đã bị xóa | Khi instruction cần đọc hoặc ghi field |
| Class dùng trong nhánh tùy chọn | Có thể chỉ khi nhánh đó được thực thi, nếu class không phải dependency bắt buộc sớm hơn |
| Bytecode sai kiểu hoặc sai cấu trúc | Trong quá trình verification, có thể trước khi method được gọi |

Thời điểm chính xác còn phụ thuộc cách class được load, verifier cần thông tin nào và implementation tiến hành resolution ra sao. Hãy dùng stack trace và log runtime để xác định thao tác đầu tiên làm lộ lỗi.

## 6. Các lỗi thường gặp và giai đoạn phát sinh

Nhiều lỗi liên quan class loading/linking đều là LinkageError hoặc lớp con của nó. Tuy nhiên, không phải mọi exception liên quan class đều là lỗi resolution.

| Lỗi | Ý nghĩa thường gặp | Giai đoạn hoặc thao tác liên quan |
|---|---|---|
| ClassFormatError | Class file có định dạng không hợp lệ | Đọc và kiểm tra cấu trúc class file |
| UnsupportedClassVersionError | Runtime không hỗ trợ phiên bản class file | Khi JVM đọc class file |
| VerifyError | Bytecode không vượt qua verification | Verification |
| NoClassDefFoundError | JVM cần một class definition nhưng không thể cung cấp | Loading/linking hoặc một số lần dùng sau khi class initialization thất bại |
| NoSuchMethodError | Method được tham chiếu không tồn tại theo cấu trúc runtime | Method resolution / lần dùng method reference |
| NoSuchFieldError | Field được tham chiếu không tồn tại theo cấu trúc runtime | Field resolution / lần dùng field reference |
| IllegalAccessError | Code đã biên dịch không còn quyền truy cập thành phần ở runtime | Resolution và kiểm tra access |
| IncompatibleClassChangeError | Cấu trúc runtime không tương thích với loại reference trong bytecode | Resolution / lần dùng reference |
| BootstrapMethodError | Bootstrap method hoặc quá trình liên kết dynamic call site/constant thất bại | Resolution của dynamic constant hoặc invokedynamic |

### ClassNotFoundException khác NoClassDefFoundError

ClassNotFoundException là checked exception thường gặp khi ứng dụng chủ động yêu cầu load class qua Class.forName() hoặc ClassLoader.loadClass() và class loader không tìm thấy class theo yêu cầu.

NoClassDefFoundError là một LinkageError được JVM ném khi cần một class definition nhưng không thể tiếp tục vì class đó không khả dụng. Nó thường xuất hiện khi chạy ứng dụng đã biên dịch nhưng runtime thiếu dependency. Nó cũng có thể xuất hiện ở lần dùng sau khi initialization của class đã thất bại.

### NoSuchMethodError và NoSuchFieldError thường báo hiệu binary incompatibility

Giả sử client được compile với thư viện có:

~~~java
public int calculate(int value) {
    return value * 2;
}
~~~

Nhưng runtime thay bằng phiên bản đã xóa method hoặc thay đổi descriptor. Bytecode client vẫn tham chiếu method cũ. Khi JVM cần resolve reference, không có method khớp tên và descriptor nên NoSuchMethodError có thể xuất hiện.

Tương tự, xóa field hoặc thay đổi descriptor field có thể làm phát sinh NoSuchFieldError.

Một số thay đổi tương thích source nhưng không tương thích binary có thể gây lỗi. Vì vậy, việc source code của ứng dụng không thay đổi không đảm bảo bytecode cũ chạy được với thư viện mới.

### IllegalAccessError và IncompatibleClassChangeError

Các lỗi này có thể xuất hiện khi API thay đổi quyền truy cập hoặc cấu trúc thành phần:

- Method hoặc field vốn public bị giảm quyền truy cập.
- Thành phần thay đổi từ instance sang static hoặc ngược lại.
- Class được kỳ vọng là interface nhưng runtime cung cấp một cấu trúc khác, hoặc ngược lại.
- Quan hệ kế thừa hoặc khai báo method thay đổi theo cách không tương thích với bytecode client.

Đây là dấu hiệu cần so sánh API và class file lúc compile với class file thực tế lúc runtime.

## 7. Phân biệt resolution failure với initialization failure

Một nhầm lẫn phổ biến là coi mọi lỗi xuất hiện khi class được dùng lần đầu đều là lỗi liên kết. Thực tế, JVM có thể hoàn tất linking nhưng thất bại khi chạy mã khởi tạo static.

~~~java
class DatabaseConfig {
    static final String URL = loadUrl();

    static String loadUrl() {
        throw new IllegalStateException("Missing database URL");
    }
}
~~~

Khi class được initialize lần đầu, <clinit> chạy và ném exception. Nếu exception không phải Error, JVM thường bọc nó trong **ExceptionInInitializerError**.

Sau khi initialization thất bại, class bị đánh dấu ở trạng thái erroneous. Những lần active use tiếp theo có thể nhận **NoClassDefFoundError** vì class không thể được initialize thành công.

Đường đi khái niệm:

~~~text
Class được load và link
          |
          v
Active use yêu cầu initialization
          |
          v
Chạy <clinit>
          |
          v
Initializer ném exception
          |
          v
ExceptionInInitializerError
          |
          v
Class ở trạng thái erroneous
          |
          v
Lần active use tiếp theo
          |
          v
NoClassDefFoundError
~~~

Phân biệt ba tình huống:

| Tình huống | Ví dụ lỗi | Hướng điều tra |
|---|---|---|
| Không tìm thấy class dependency | NoClassDefFoundError hoặc ClassNotFoundException tùy cách load | Classpath/module path, class loader, artifact runtime |
| Không resolve được method/field | NoSuchMethodError, NoSuchFieldError | So sánh API compile-time và runtime |
| Mã khởi tạo static thất bại | ExceptionInInitializerError, sau đó có thể NoClassDefFoundError | Đọc nguyên nhân gốc trong <clinit>, cấu hình và dependency của initializer |

## 8. Dynamic linking với invokedynamic và dynamic constant

Ngoài class, field và method reference truyền thống, class file hiện đại có các cơ chế liên kết động.

### invokedynamic

invokedynamic cho phép bytecode gọi một call site được liên kết thông qua bootstrap method. Bootstrap method trả về một CallSite, xác định hành vi lời gọi cho instruction đó.

Cơ chế này được dùng trong một số tính năng của ngôn ngữ và runtime, ví dụ lambda expression hoặc string concatenation trong một số phiên bản compiler/JDK.

Nếu bootstrap method thất bại trong quá trình liên kết call site, JVM có thể ném BootstrapMethodError. Khi call site đã được liên kết thành công, các lần thực thi tiếp theo dùng call site đã liên kết theo quy tắc JVM.

### CONSTANT_Dynamic

Dynamic constant cho phép constant pool entry được tính và liên kết thông qua bootstrap method khi cần. Nếu bootstrap method không thể cung cấp giá trị hợp lệ, quá trình resolution có thể thất bại và tạo BootstrapMethodError.

### Vì sao cần chú ý?

Một stack trace chứa BootstrapMethodError không nhất thiết có nghĩa class file bị hỏng. Hãy kiểm tra:

- Bootstrap method nào được chỉ định trong BootstrapMethods attribute.
- Method handle và descriptor liên quan.
- Nguyên nhân gốc (cause) của BootstrapMethodError.
- Phiên bản thư viện, compiler và runtime.
- Các dependency mà bootstrap method cần khi chạy.

## 9. Class loader và phạm vi resolution

Resolution diễn ra trong bối cảnh class loader. JVM không chỉ nhìn tên class; identity của một class runtime còn gắn với defining class loader.

Hai class có cùng binary name nhưng được định nghĩa bởi hai class loader khác nhau có thể là hai kiểu khác nhau trong JVM.

~~~text
Loader A
   |
   +-- com.example.Plugin
   |
Loader B
   |
   +-- com.example.Plugin
~~~

Hai class com.example.Plugin trong sơ đồ không nhất thiết có cùng identity. Điều này quan trọng trong ứng dụng plugin, application server, framework module hoặc môi trường có nhiều class loader.

Một số biểu hiện:

- ClassCastException dù thông báo cho thấy hai kiểu có cùng tên.
- NoClassDefFoundError do class loader không nhìn thấy dependency mà loader khác có.
- LinkageError do cùng một kiểu được nạp không nhất quán hoặc vi phạm loader constraint.
- Phiên bản class khác nhau được nạp bởi hai loader dẫn tới hành vi khác nhau.

Khi điều tra, cần biết class nào được loader nào định nghĩa, classpath/module path của loader và parent delegation đang được áp dụng ra sao.

Có thể in class loader từ Java:

~~~java
System.out.println(MyService.class.getClassLoader());
System.out.println(Thread.currentThread().getContextClassLoader());
~~~

Class.getClassLoader() cho biết defining loader của class. Thread context class loader là một cơ chế riêng thường được framework sử dụng để tìm class trong ngữ cảnh thread; nó không nhất thiết giống defining loader.

## 10. Quan sát class loading, linking và initialization

### Bật log class loading và initialization

Trên HotSpot JDK 9 trở lên, unified logging có thể giúp theo dõi class được load và khởi tạo:

~~~bash
java -Xlog:class+load=info,class+init=info -jar application.jar
~~~

Có thể kiểm tra các tag và mức log khả dụng của JDK bằng:

~~~bash
java -Xlog:help
~~~

Nếu HotSpot cung cấp tag resolution phù hợp, có thể bật thêm log chi tiết:

~~~bash
java -Xlog:class+resolve=debug -jar application.jar
~~~

Các tag và lượng chi tiết có thể thay đổi theo phiên bản hoặc implementation. Hãy dùng -Xlog:help trên chính JDK đang chạy để xác nhận thay vì mặc định mọi runtime hỗ trợ cùng một tập tag.

Với JDK cũ, tùy chọn -verbose:class có thể hiển thị thông tin class loading:

~~~bash
java -verbose:class -jar application.jar
~~~

### Dùng javap để xem symbolic reference

javap -verbose giúp xem constant pool và các instruction trong class file:

~~~bash
javap -c -v -p com.example.Client
~~~

Khi điều tra NoSuchMethodError, tìm:

- Constant pool entry dạng Methodref hoặc InterfaceMethodref.
- Tên class/interface được tham chiếu.
- Tên method và descriptor.
- Instruction invoke sử dụng constant pool entry đó.

Ví dụ output minh họa:

~~~text
#12 = Methodref #7.#13
     // com/example/Greeter.greet:()V

invokevirtual #12
     // Method com/example/Greeter.greet:()V
~~~

Descriptor ()V có nghĩa method không nhận tham số và trả về void. Nếu runtime cung cấp Greeter không còn method có descriptor tương ứng, resolution có thể thất bại khi instruction cần method reference được thực thi.

### Dùng jcmd xem class loader

Trên các JDK có hỗ trợ diagnostic command tương ứng:

~~~bash
jcmd <pid> VM.classloaders
jcmd <pid> VM.classloader_stats
~~~

Các lệnh này giúp quan sát cây class loader và thống kê liên quan. Chúng không thay thế việc kiểm tra từng symbolic reference, nhưng có ích khi nghi ngờ class được nạp từ nhiều nguồn hoặc nhiều loader.

### Ghi lại thông tin runtime cần thiết

Khi báo lỗi liên kết, lưu lại:

- Phiên bản JDK và vendor.
- Lệnh khởi chạy thực tế và classpath/module path.
- Phiên bản artifact lúc compile và lúc runtime.
- Class loader đã định nghĩa class liên quan.
- Stack trace đầy đủ, gồm cause và suppressed exception.
- Log class loading/initialization quanh thời điểm lỗi.
- Constant pool reference và instruction tương ứng từ javap -v.

Những dữ liệu này giúp phân biệt lỗi thiếu dependency, API không tương thích, lỗi verifier và initializer thất bại.

## 11. Quy trình điều tra lỗi chỉ xuất hiện khi chạy một chức năng

Giả sử dịch vụ khởi động thành công, health check hoạt động, nhưng khi người dùng chọn chức năng xuất PDF thì nhận NoClassDefFoundError hoặc NoSuchMethodError.

Có thể điều tra theo trình tự:

1. **Xác định instruction hoặc thao tác đầu tiên trong stack trace.** Xem method nào đang chạy và dependency nào được yêu cầu.
2. **Xác định loại lỗi.** Phân biệt class không tìm thấy, method/field không resolve, access mismatch, verification failure hay initialization failure.
3. **Kiểm tra class file của client.** Dùng javap -c -v để tìm symbolic reference và descriptor.
4. **Kiểm tra artifact runtime.** Xác định JAR hoặc module thực sự chứa class được nạp, không chỉ xem dependency khai báo trong build file.
5. **Kiểm tra class loader.** Xác định defining loader, parent loader và thứ tự tìm kiếm.
6. **Kiểm tra đường chạy.** Xác định vì sao lỗi chỉ xuất hiện khi nhánh PDF được gọi; nhánh khác có dùng cùng dependency không.
7. **Kiểm tra initialization.** Nếu có ExceptionInInitializerError hoặc NoClassDefFoundError sau lần khởi tạo đầu, đọc cause để tìm lỗi trong <clinit>.
8. **Đối chiếu phiên bản.** So sánh API/descriptor lúc compile với class file thực tế lúc runtime.
9. **Sửa dependency hoặc cách đóng gói.** Đồng bộ phiên bản binary, sửa classpath/module path hoặc điều chỉnh class loader.
10. **Kiểm tra lại cả đường chạy khởi động và chức năng lỗi.** Một lần startup thành công không đủ chứng minh mọi nhánh lazy dependency đều hợp lệ.

Đừng chỉ sửa bằng cách thêm một JAR có tên tương tự. Nếu có nhiều phiên bản cùng tồn tại, class loader có thể tiếp tục nạp phiên bản không mong muốn. Hãy xác minh nguồn class thực tế.

## 12. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Load class thành công nghĩa là mọi reference trong class đã resolve. | Loading tạo biểu diễn class; resolution có thể diễn ra sớm hoặc muộn. |
| Linking và initialization là cùng một giai đoạn. | Linking gồm verification, preparation, resolution; initialization chạy mã <clinit>. |
| Eager resolution luôn ném lỗi ngay khi load class. | JVM có thể phát hiện sớm; lỗi resolution phải được ném tại điểm chương trình sử dụng reference theo quy tắc đặc tả. |
| Lazy resolution có nghĩa mọi dependency chỉ được tìm khi gọi method. | Superclass, interface và dependency cần cho verification/cấu trúc class có thể cần sớm hơn. |
| Không lỗi lúc startup nghĩa dependency đầy đủ. | Nhánh code chưa chạy có thể chưa yêu cầu một số reference. |
| NoClassDefFoundError luôn chỉ là thiếu JAR. | Nó có thể do thiếu class definition hoặc do class trước đó initialization thất bại. |
| ExceptionInInitializerError là lỗi resolution. | Đây là lỗi trong initialization khi <clinit> thực thi. |
| NoSuchMethodError là lỗi compile. | Thường xảy ra lúc runtime khi bytecode tham chiếu method không tồn tại trong API runtime. |
| Hai class cùng tên luôn là cùng một kiểu. | Class identity còn gắn với defining class loader. |
| BootstrapMethodError có nghĩa class file hỏng. | Có thể là bootstrap method của dynamic call site hoặc dynamic constant thất bại. |

## 13. Bài tập tự kiểm tra

### Bài 1: Phân biệt ba giai đoạn

Một class có static initializer ghi log, nhưng ứng dụng chỉ tạo instance class đó sau khi xử lý một request.

**Câu hỏi:** Loading, linking và initialization khác nhau như thế nào? Log static initializer xuất hiện ở giai đoạn nào?

**Gợi ý:** <clinit> thuộc initialization. Class có thể đã được load/link trước active use.

### Bài 2: API thay đổi giữa compile-time và runtime

Client được biên dịch với thư viện có method send(String). Runtime thay bằng phiên bản chỉ có send(Object).

**Câu hỏi:** Vì sao source code client không đổi nhưng có thể nhận NoSuchMethodError? Descriptor có vai trò gì?

**Gợi ý:** Method resolution cần khớp tên và descriptor theo bytecode reference.

### Bài 3: Dependency chỉ được dùng ở một nhánh

Ứng dụng khởi động và xử lý request bình thường. Khi người dùng chọn chức năng export, JVM báo thiếu class của thư viện export.

**Câu hỏi:** Vì sao lỗi có thể chỉ xuất hiện lúc này? Trường hợp nào dependency vẫn có thể phải được nạp hoặc kiểm tra sớm hơn?

**Gợi ý:** Phân biệt dependency trong method body chưa chạy với superclass/interface hoặc kiểu cần cho việc tạo và verify class.

### Bài 4: Phân biệt lỗi linking và initialization

Lần đầu dùng DatabaseConfig, JVM ném ExceptionInInitializerError. Lần sau dùng class này nhận NoClassDefFoundError.

**Câu hỏi:** Vì sao hai lỗi xuất hiện nối tiếp? Cần đọc thông tin nào để tìm nguyên nhân gốc?

**Gợi ý:** Class có thể chuyển sang erroneous state sau khi <clinit> thất bại.

### Bài 5: Đọc constant pool

Chạy javap -c -v trên class gặp NoSuchMethodError.

**Câu hỏi:** Hãy xác định Methodref, tên method, descriptor và instruction invoke sử dụng reference đó. Sau đó xác định JAR runtime cung cấp class đích.

**Gợi ý:** Descriptor mô tả kiểu tham số và kiểu trả về; so sánh với class file thực tế runtime.

## 14. Ghi nhớ khi phân tích thời điểm lỗi

Khi một ứng dụng Java chỉ lỗi sau một thao tác hoặc trên một nhánh code, hãy phân biệt ba câu hỏi:

1. **Class nào đã được load?** Kiểm tra nguồn bytecode, defining class loader và dependency bắt buộc.
2. **Reference nào đã được resolve?** Xác định symbolic reference, descriptor và instruction cần reference.
3. **Class nào đã được initialize?** Kiểm tra active use và kết quả thực thi <clinit>.

Eager và lazy resolution là các chiến lược implementation được đặc tả JVM cho phép. Công việc resolve có thể diễn ra sớm hoặc khi cần; thời điểm lỗi được ném phải tuân theo quy tắc sử dụng symbolic reference. Kết hợp hiểu biết về verification, preparation, resolution, initialization với stack trace, javap và log class loader sẽ giúp xác định chính xác vì sao một lỗi chỉ xuất hiện khi chương trình đi tới một đường chạy cụ thể.
