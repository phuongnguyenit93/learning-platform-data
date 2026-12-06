# Đường đi của thao tác `new` từ kiểm tra lớp đến khởi tạo đối tượng

## 1. Một lệnh `new` thực sự làm những gì?

Trong mã Java, biểu thức `new Customer()` trông như một thao tác đơn giản: tạo một đối tượng rồi gọi constructor. Ở runtime, quá trình này đi qua nhiều bước có trách nhiệm khác nhau:

1. JVM xác định lớp được tham chiếu trong bytecode và bảo đảm lớp có thể được sử dụng.
2. Nếu lớp chưa được khởi tạo, JVM thực hiện class initialization theo quy tắc của Java.
3. JVM cấp phát vùng nhớ cho instance và đặt các trường về giá trị mặc định.
4. JVM thiết lập thông tin nội bộ của object theo cách triển khai của runtime.
5. Bytecode gọi constructor bằng `invokespecial`; constructor lớp cha và các initializer instance được thực hiện theo thứ tự.
6. Khi constructor hoàn tất, biểu thức `new` trả về reference đến object đã được khởi tạo.

Điểm cần phân biệt: bytecode `new` cấp phát instance; lời gọi constructor là một instruction riêng, thường là `invokespecial`. Constructor không tự cấp phát object lần nữa. Nó thiết lập trạng thái cho object đã được cấp phát.

```mermaid
flowchart TD
    A[Java: new Customer] --> B[Bytecode new: resolve class]
    B --> C{Class da initialization?}
    C -->|Chua| D[Initialize superclass va class]
    C -->|Roi| E[Cap phat instance tren heap]
    D --> E
    E --> F[Dat field ve gia tri mac dinh]
    F --> G[Thiet lap object header theo JVM]
    G --> H[invokespecial Customer.<init>]
    H --> I[Constructor superclass]
    I --> J[Instance field initializer va block]
    J --> K[Than constructor]
    K --> L[Tra reference object]
```

Sơ đồ mô tả đường đi khái quát. Một số bước nội bộ được JVM kết hợp hoặc tối ưu, nhưng hành vi quan sát được phải tuân theo ngữ nghĩa Java và đặc tả JVM.

## 2. Từ mã nguồn Java đến bytecode

Xét ví dụ:

```java
class Customer {
    private final String name;

    Customer(String name) {
        this.name = name;
    }
}

public class NewDemo {
    public static void main(String[] args) {
        Customer customer = new Customer("Lan");
        System.out.println(customer);
    }
}
```

Compiler thường chuyển biểu thức tạo object thành chuỗi bytecode có dạng:

```text
new           #...  // class Customer
dup
ldc           #...  // String "Lan"
invokespecial #...  // Customer.<init>(String)
astore_1            // lưu reference vào local variable
```

Ý nghĩa:

- `new` yêu cầu JVM tạo một instance của lớp được tham chiếu trong constant pool.
- `dup` nhân đôi reference trên operand stack để một bản được dùng cho constructor, bản còn lại tiếp tục làm kết quả biểu thức.
- `ldc` đẩy đối số chuỗi lên operand stack.
- `invokespecial` gọi constructor `<init>` trên instance vừa cấp phát.
- `astore_1` lưu reference đã khởi tạo vào local variable tương ứng.

Chuỗi instruction thực tế có thể khác tùy compiler và ngữ cảnh biểu thức. Ví dụ, reference có thể được lưu vào local variable, truyền tiếp vào phương thức hoặc dùng làm receiver của lời gọi kế tiếp.

### 2.1. Xem bytecode bằng `javap`

Biên dịch và xem instruction:

```bash
javac NewDemo.java
javap -c -p NewDemo
```

Tùy chọn `-c` hiển thị bytecode; `-p` hiển thị cả thành viên không public. Để xem constant pool, descriptor và metadata chi tiết hơn:

```bash
javap -c -v -p NewDemo
```

Hãy tìm `new`, `dup` và `invokespecial`. Nếu constructor gọi `super()` hoặc `this()`, xem bytecode của constructor tương ứng để hiểu thứ tự khởi tạo instance.

## 3. Bước 1: phân giải tham chiếu lớp

Instruction `new` chứa một tham chiếu đến mục `CONSTANT_Class` trong constant pool của class file. JVM cần xác định lớp thực tế tương ứng với tên nhị phân đó.

Việc phân giải có thể bao gồm:

- Yêu cầu class loader phù hợp tìm định nghĩa lớp.
- Đọc bytecode từ classpath, module path hoặc nguồn do loader tùy chỉnh cung cấp.
- Xác minh cấu trúc class file và các ràng buộc bytecode khi linking.
- Kiểm tra quyền truy cập và các ràng buộc liên kết cần thiết.
- Xác định superclass, interface và metadata runtime của lớp.

Resolution có thể được thực hiện sớm hoặc trì hoãn đến khi tham chiếu được sử dụng, tùy cách JVM triển khai. Do đó, lỗi thiếu dependency có thể xuất hiện khi ứng dụng chạy đến nhánh code thực hiện `new`, thay vì ngay lúc JVM khởi động.

### 3.1. Lớp phải có thể tạo instance

`new` dùng để tạo instance của một class thông thường. Nếu tham chiếu phân giải đến interface hoặc lớp abstract, instruction không thể tạo instance và JVM ném `InstantiationError`. Array được tạo bằng các instruction riêng như `newarray`, `anewarray` hoặc `multianewarray`, không dùng `new` cho array.

Quyền truy cập cũng phải hợp lệ. Một lớp không thể được khởi tạo trực tiếp từ vị trí bytecode không có quyền truy cập phù hợp. Lớp có thể được tìm thấy nhưng vẫn thất bại ở bước linking hoặc kiểm tra quyền truy cập.

### 3.2. Class loader nào định nghĩa lớp?

Lớp được nhận diện bởi tên nhị phân và defining class loader. Vì vậy, hai class loader khác nhau có thể định nghĩa hai lớp cùng tên nhưng JVM xem chúng là hai kiểu khác nhau.

Điều này có thể quan trọng khi ứng dụng dùng plugin, application server hoặc nhiều phiên bản thư viện. Khi `new` một lớp, JVM phải dùng đúng định nghĩa trong namespace của lớp đang chạy. Nếu API và implementation được nạp từ các loader không tương thích, có thể gặp `ClassCastException`, `LinkageError` hoặc lỗi không tìm thấy lớp.

## 4. Bước 2: class initialization xảy ra trước khi cấp phát

Theo ngữ nghĩa của instruction `new`, nếu lớp được tham chiếu chưa được khởi tạo, JVM thực hiện initialization trước khi tạo instance. Initialization chạy các static field initializer và static block theo thứ tự, sau khi xử lý superclass và các superinterface liên quan theo quy tắc JVM.

Ví dụ:

```java
class Account {
    static {
        System.out.println("Account class initialized");
    }

    Account() {
        System.out.println("Account constructor");
    }
}

public class InitBeforeNewDemo {
    public static void main(String[] args) {
        System.out.println("before new");
        new Account();
        System.out.println("after new");
    }
}
```

Đầu ra:

```text
before new
Account class initialized
Account constructor
after new
```

Static initializer chạy trước constructor. Nếu `Account` đã được khởi tạo trước đó, static block không chạy lại; lần `new` tiếp theo chỉ thực hiện cấp phát và khởi tạo instance.

### 4.1. Thứ tự superclass và interface

Khi khởi tạo một class, JVM bảo đảm superclass đã được khởi tạo trước. Các superinterface có khai báo default method được xử lý theo thứ tự đặc tả trước khi initializer của class hiện tại chạy.

Ví dụ:

```java
class Parent {
    static {
        System.out.println("Parent static");
    }

    Parent() {
        System.out.println("Parent constructor");
    }
}

class Child extends Parent {
    static {
        System.out.println("Child static");
    }

    Child() {
        System.out.println("Child constructor");
    }
}

public class ParentChildNewDemo {
    public static void main(String[] args) {
        new Child();
    }
}
```

Đầu ra:

```text
Parent static
Child static
Parent constructor
Child constructor
```

Static initialization và instance construction là hai chuỗi khác nhau. Static initialization chạy một lần cho mỗi định nghĩa lớp; constructor chạy mỗi lần tạo instance.

### 4.2. Nếu static initialization thất bại

Nếu static initializer ném ngoại lệ, JVM không tiếp tục cấp phát instance qua instruction `new` đó. Lần đầu, lỗi thường xuất hiện dưới dạng `ExceptionInInitializerError` nếu nguyên nhân ban đầu không phải `Error`. Định nghĩa lớp bị đánh dấu erroneous; lần sử dụng chủ động sau có thể nhận `NoClassDefFoundError`.

Khi thấy `new` thất bại, không nên mặc định nguyên nhân là heap hết bộ nhớ. Hãy kiểm tra cả class loading, linking và class initialization.

## 5. Bước 3: tính kích thước và cấp phát instance

Sau khi lớp đã được phân giải và khởi tạo thành công, JVM cần cấp phát vùng nhớ đủ cho object. Kích thước phụ thuộc vào layout của lớp trong runtime:

- Object header theo implementation.
- Các trường instance khai báo trong lớp.
- Các trường instance kế thừa từ superclass.
- Kích thước và cách căn chỉnh các trường.
- Padding để đáp ứng object alignment.

Không thể suy ra chính xác object size chỉ bằng cách cộng kích thước kiểu Java. Ví dụ, một trường reference có thể chiếm kích thước khác nhau tùy compressed oops; object header và padding cũng phụ thuộc HotSpot, kiến trúc và cờ JVM.

### 5.1. Fast allocation path: TLAB

Trong HotSpot, nhiều object nhỏ được cấp phát qua **Thread-Local Allocation Buffer (TLAB)**. Mỗi luồng có một vùng cấp phát riêng bên trong Java heap. Nếu object vừa với vùng còn trống, JVM thường có thể cấp phát bằng cách kiểm tra giới hạn rồi tăng con trỏ cấp phát (bump-pointer allocation).

```text
Java heap
┌─────────────────────────────────────────────────────┐
│ Eden / vùng cấp phát                                  │
│                                                     │
│  TLAB của thread A              TLAB của thread B   │
│  ┌────────────────────┐         ┌────────────────┐  │
│  │ used | free space  │         │ used | free    │  │
│  │       ^ top        │         │       ^ top    │  │
│  └────────────────────┘         └────────────────┘  │
└─────────────────────────────────────────────────────┘
```

TLAB giảm tranh chấp giữa các luồng vì mỗi luồng có thể cấp phát trong vùng riêng. Nhưng TLAB vẫn nằm trong heap và object cấp phát từ TLAB vẫn được garbage collector quản lý.

### 5.2. Slow path khi TLAB không đủ

Nếu TLAB không còn đủ chỗ, JVM có thể:

1. Cấp phát một TLAB mới cho luồng.
2. Cấp phát object qua đường dùng chung trong heap.
3. Thực hiện GC nếu cần thu hồi dung lượng.
4. Nếu không thể đáp ứng yêu cầu cấp phát, ném `OutOfMemoryError`.

Object lớn có thể không phù hợp với TLAB và đi theo đường cấp phát khác. Với một số garbage collector, object rất lớn có thể được xử lý như humongous object hoặc dùng vùng heap đặc biệt; chi tiết phụ thuộc collector.

Không phải mọi `new` đều dẫn đến cùng một đường cấp phát. Kích thước object, trạng thái TLAB, collector, heap occupancy và tối ưu hóa JIT đều có thể ảnh hưởng.

### 5.3. TLAB không phải stack allocation

Tên “Thread-Local” đôi khi khiến người học nhầm TLAB là một phần của thread stack. TLAB là buffer cấp phát riêng cho một luồng nhưng thuộc Java heap. Object trong TLAB vẫn có identity, có thể được tham chiếu từ nhiều nơi và được GC thu gom khi không còn reachable.

## 6. Bước 4: đặt giá trị mặc định và thiết lập object header

Java bảo đảm các instance field có giá trị mặc định trước khi constructor body sử dụng chúng:

| Kiểu trường | Giá trị mặc định |
|---|---|
| `byte`, `short`, `int`, `long` | `0` |
| `float`, `double` | `0.0` |
| `char` | `\u0000` |
| `boolean` | `false` |
| Reference | `null` |

JVM phải bảo đảm chương trình không quan sát được các giá trị rác trong trường instance. Trong HotSpot, vùng nhớ object thường được zero trước hoặc trong quá trình cấp phát; việc zeroing có thể được tối ưu theo cách quản lý heap/TLAB, nhưng ngữ nghĩa mặc định của Java luôn được giữ.

Sau khi có vùng nhớ, runtime thiết lập metadata nội bộ cần cho object. Trong layout HotSpot truyền thống, object header thường có:

- **Mark word:** thông tin runtime như trạng thái khóa, identity hash code hoặc dữ liệu GC tùy trạng thái object.
- **Klass pointer:** con trỏ đến metadata mô tả lớp; có thể dùng compressed class pointer.
- **Array length:** với array, có trường độ dài theo layout implementation.

Đây là mô hình HotSpot, không phải layout bắt buộc của mọi JVM. Các phiên bản và tính năng mới có thể thay đổi chi tiết header.

Các trường instance được thiết lập giá trị mặc định trước khi initializer và constructor ghi giá trị nghiệp vụ. Vì vậy, nếu một constructor gọi phương thức khác đọc trường chưa được gán, phương thức đó có thể nhìn thấy `0`, `false` hoặc `null`.

## 7. Bước 5: gọi constructor bằng `invokespecial`

Sau instruction `new`, bytecode thường gọi `<init>` bằng `invokespecial`. `<init>` là tên phương thức đặc biệt trong class file dành cho constructor. Constructor không phải static method và không phải phương thức thông thường được gọi bằng virtual dispatch.

Ví dụ:

```java
class Product {
    private String code;

    Product(String code) {
        this.code = code;
    }
}
```

Constructor `Product(String)` nhận reference đến object đã được cấp phát và thiết lập trạng thái. Bytecode verifier theo dõi reference chưa khởi tạo (uninitialized reference) giữa `new` và lời gọi constructor tương ứng. Mã bytecode không được tùy ý sử dụng object như một instance đã khởi tạo trước khi constructor hoàn tất theo quy tắc verifier.

## 8. Thứ tự constructor, field initializer và instance block

Khi tạo instance của lớp con, constructor chain chạy từ superclass về subclass. Với mỗi lớp, constructor phải gọi constructor của superclass (trực tiếp hoặc ngầm định) trước khi thực hiện phần còn lại của thân constructor. Instance field initializer và instance initializer block của lớp được thực hiện sau khi constructor superclass hoàn tất và trước phần thân constructor còn lại của lớp hiện tại.

Ví dụ:

```java
class Parent {
    int parentValue = mark("Parent field initializer");

    {
        mark("Parent instance block");
    }

    Parent() {
        mark("Parent constructor body");
    }

    int mark(String message) {
        System.out.println(message);
        return 1;
    }
}

class Child extends Parent {
    int childValue = mark("Child field initializer");

    {
        mark("Child instance block");
    }

    Child() {
        mark("Child constructor body");
    }
}

public class InstanceOrderDemo {
    public static void main(String[] args) {
        new Child();
    }
}
```

Đầu ra:

```text
Parent field initializer
Parent instance block
Parent constructor body
Child field initializer
Child instance block
Child constructor body
```

Thứ tự trong cùng một lớp là thứ tự xuất hiện của instance field initializer và instance initializer block trong mã nguồn. Constructor body tiếp tục sau khi superclass constructor và các initializer của lớp hiện tại hoàn tất.

### 8.1. Constructor gọi `this()`

Một constructor có thể gọi constructor khác trong cùng lớp bằng `this(...)`. Khi đó, constructor được ủy quyền sẽ thực hiện chuỗi gọi superclass và instance initializer; các initializer instance của lớp không chạy lặp lại trong mỗi constructor trung gian.

```java
class User {
    String role = log("field initializer");

    User() {
        this("guest");
        log("no-arg constructor body");
    }

    User(String role) {
        log("string constructor body");
        this.role = role;
    }

    static String log(String text) {
        System.out.println(text);
        return text;
    }
}
```

Khi gọi `new User()`, constructor không tham số chuyển quyền sang `User(String)`. Instance initializer chạy một lần trong chuỗi constructor được ủy quyền; sau khi constructor đích hoàn tất, phần còn lại của constructor gọi `this(...)` mới tiếp tục.

## 9. Khi constructor kết thúc, reference đi đâu?

Sau khi constructor hoàn tất bình thường, reference từ biểu thức `new` được đưa về nơi sử dụng: local variable, field, đối số phương thức hoặc một biểu thức lớn hơn.

```java
Customer customer = new Customer("Lan");
```

Ở đây, biến `customer` chứa reference. Trong mô hình thông thường, object được cấp phát trên heap; biến local thuộc frame của luồng đang chạy. Khi method kết thúc, frame bị loại khỏi JVM stack nhưng object vẫn tồn tại nếu còn reference khác giữ nó.

Object không được thu gom chỉ vì phương thức tạo nó đã kết thúc. Garbage collector dựa trên reachability từ GC roots, không dựa vào phạm vi cú pháp của biến tạo object.

## 10. Constructor ném exception và object khởi tạo dở dang

Nếu constructor ném exception, biểu thức `new` không trả về reference như một kết quả bình thường. Object đã được cấp phát nhưng constructor chưa hoàn tất. Nếu object không bị công bố ra ngoài, nó thường trở thành unreachable và có thể được GC thu gom.

Ví dụ nguy hiểm:

```java
class Listener {
    Listener(Registry registry) {
        registry.register(this); // this thoát ra ngoài trước khi constructor hoàn tất
        initializeMoreState();
    }

    void initializeMoreState() {
        // Có thể ném exception hoặc thiết lập thêm field.
    }
}
```

Nếu `Registry` lưu reference hoặc gọi callback ngay trong `register`, code khác có thể nhìn thấy object trước khi constructor hoàn tất. Đây gọi là **this escape**. Object có thể xuất hiện trong trạng thái chưa hợp lệ hoặc một luồng khác có thể đọc field chưa được thiết lập.

Nên hoàn tất việc thiết lập trạng thái trước khi công bố object. Nếu cần đăng ký listener hoặc callback, hãy thực hiện sau khi constructor trả về, thông qua factory hoặc phương thức khởi tạo tường minh.

## 11. Các lỗi có thể xuất hiện trên đường đi của `new`

| Lỗi | Giai đoạn thường gặp | Nguyên nhân cần kiểm tra |
|---|---|---|
| `ClassNotFoundException` | API nạp lớp tường minh | Loader không tìm thấy định nghĩa theo tên yêu cầu |
| `NoClassDefFoundError` | Resolution hoặc sử dụng lớp | Thiếu dependency, liên kết thất bại hoặc lớp từng initialization lỗi |
| `UnsupportedClassVersionError` | Đọc/định nghĩa class file | Runtime cũ hơn phiên bản class file |
| `VerifyError` | Verification | Bytecode không hợp lệ hoặc vi phạm quy tắc verifier |
| `IllegalAccessError` | Linking/access check | Mã không có quyền truy cập lớp hoặc thành viên tại runtime |
| `InstantiationError` | Thực thi `new` | Lớp được phân giải là interface hoặc abstract class |
| `ExceptionInInitializerError` | Class initialization | Static initializer ném exception không phải `Error` |
| `OutOfMemoryError: Java heap space` | Cấp phát instance | Heap không thể đáp ứng yêu cầu cấp phát |
| `OutOfMemoryError: GC overhead limit exceeded` | Cấp phát/GC | JVM dành quá nhiều thời gian cho GC nhưng thu hồi được rất ít dung lượng, nếu giới hạn này được bật |
| Exception từ constructor | `invokespecial <init>` | Logic khởi tạo instance thất bại |

Không phải mọi lỗi khi nhìn thấy dòng `new` đều là lỗi cấp phát heap. Cần xác định lỗi xuất hiện ở resolution, initialization, allocation hay constructor.

## 12. JIT có thể tối ưu thao tác `new` như thế nào?

Trong mã bytecode, `new` mô tả ngữ nghĩa tạo object. Khi phương thức đủ nóng, JIT có thể phân tích object và tối ưu allocation nếu việc đó không làm thay đổi hành vi quan sát được.

Các kỹ thuật có thể liên quan:

- **Escape analysis:** phân tích object có thoát khỏi phạm vi tối ưu hay không.
- **Scalar replacement:** thay object bằng các giá trị field riêng lẻ và loại bỏ allocation vật lý.
- **Inlining:** chèn thân phương thức vào caller để compiler nhìn thấy đường truyền reference xuyên qua lời gọi.
- **Dead code elimination:** loại bỏ allocation và thao tác không ảnh hưởng đến kết quả quan sát.

Ví dụ:

```java
class Size {
    int width;
    int height;
}

static int area(int width, int height) {
    Size size = new Size();
    size.width = width;
    size.height = height;
    return size.width * size.height;
}
```

Nếu object `size` không escape và JIT chứng minh các thao tác có thể thay thế, compiler có thể loại bỏ allocation và tính trực tiếp `width * height`. Điều này **không có nghĩa object được chuyển từ heap lên stack**. Object có thể không tồn tại như một allocation vật lý nào trong đường chạy đã tối ưu.

Tối ưu hóa phụ thuộc workload, compiler, profile, phiên bản JVM và trạng thái biên dịch. Không nên viết code dựa trên giả định mọi object cục bộ đều được loại bỏ.

## 13. Quan sát đường đi của `new` bằng công cụ

### 13.1. `javap`: xem instruction

```bash
javac NewDemo.java
javap -c -v -p NewDemo
```

Tìm `new`, `dup`, `invokespecial`, `putfield` và các lời gọi phương thức liên quan. Điều này giúp phân biệt allocation với constructor và các phép gán field.

### 13.2. Class loading và initialization log

Trên JDK 9 trở lên:

```bash
java -Xlog:class+load=info,class+init=info -cp . NewDemo
```

Log giúp xác định lớp được nạp và thời điểm initialization. Định dạng và chi tiết phụ thuộc JVM; ứng dụng lớn có thể tạo rất nhiều log nên hãy lọc theo lớp cần điều tra.

### 13.3. JFR và allocation profiling

Với HotSpot hỗ trợ JFR, có thể ghi nhận allocation trong một khoảng thời gian:

```bash
jcmd 24680 JFR.start name=new-path settings=profile duration=60s filename=new-path.jfr
```

Mở file bằng Java Mission Control để xem các sự kiện allocation và stack trace theo cấu hình recording. Event allocation dạng sampling không nhất thiết ghi mọi object. Nếu JIT đã loại bỏ allocation, sẽ không có object vật lý tương ứng để ghi nhận.

### 13.4. Heap dump và histogram

Nếu nghi ngờ ứng dụng tạo quá nhiều instance của một lớp, có thể dùng histogram:

```bash
jcmd 24680 GC.class_histogram
```

Hoặc tạo heap dump khi cần phân tích object đang sống:

```bash
jcmd 24680 GC.heap_dump /tmp/app-heap.hprof
```

Heap dump cho biết object còn tồn tại tại thời điểm chụp và quan hệ reference; nó không ghi lại toàn bộ allocation đã xảy ra trong quá khứ. Để phân tích allocation rate, kết hợp JFR hoặc profiler phù hợp.

## 14. Quy trình điều tra khi thao tác `new` chậm hoặc thất bại

1. **Xác định instruction và lớp:** dùng `javap -c -v` để xem class reference và constructor được gọi.
2. **Kiểm tra class loading:** xác nhận defining loader, classpath/module path và dependency.
3. **Kiểm tra class initialization:** tìm static initializer, superclass và lỗi `<clinit>` nếu có.
4. **Phân biệt allocation với constructor:** xác định thời gian/cost đến từ cấp phát hay logic trong constructor.
5. **Kiểm tra heap và TLAB:** xem GC log, allocation profile và trạng thái heap nếu nghi ngờ áp lực cấp phát.
6. **Kiểm tra object layout:** dùng JOL khi cần hiểu header, field, alignment và kích thước instance trên đúng JVM.
7. **Kiểm tra JIT:** xác định phương thức đã nóng chưa, có inline hoặc scalar replacement hay không.
8. **Tái hiện có kiểm soát:** giữ cùng JDK, heap, workload và số luồng để so sánh.
9. **Đọc exception gốc:** phân loại lỗi resolution, initialization, allocation hay constructor trước khi thay đổi cấu hình.

Không nên tăng `-Xmx` ngay khi thấy `new` thất bại. Nếu lỗi nằm ở class loader, static initialization hoặc constructor, tăng heap không giải quyết nguyên nhân.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| Constructor cấp phát object | `new` cấp phát instance; constructor thiết lập trạng thái của instance đó |
| `new` chỉ cấp phát bộ nhớ | Nó còn yêu cầu phân giải lớp và khởi tạo lớp nếu chưa initialized |
| Static initializer chạy sau constructor | Class initialization xảy ra trước khi `new` cấp phát instance |
| `new` và `invokespecial <init>` là cùng một instruction | Chúng là hai instruction riêng với vai trò khác nhau |
| TLAB là một phần của thread stack | TLAB nằm trong Java heap và vẫn được GC quản lý |
| Mọi object đều đi qua cùng một đường cấp phát | TLAB, shared allocation path và đường cấp phát object lớn có thể khác nhau |
| Field có thể chứa giá trị rác trước constructor | Java bảo đảm field instance có giá trị mặc định trước khi initializer/constructor sử dụng |
| `main` kết thúc thì object local chắc chắn được thu gom | Object được GC theo reachability, không theo thời điểm kết thúc phương thức |
| Object constructor lỗi chưa từng được cấp phát | Instance có thể đã được cấp phát; `new` chỉ không trả reference bình thường khi constructor ném exception |
| Không thấy allocation trong JFR nghĩa là object nằm trên stack | Có thể allocation đã bị tối ưu bỏ, đã không còn sống hoặc event sampling không ghi nhận |

## 16. Tự kiểm tra kiến thức

1. Bytecode `new` và `invokespecial <init>` khác nhau như thế nào?
2. Vì sao JVM phải phân giải lớp trước khi tạo instance?
3. `new` kích hoạt class initialization trong trường hợp nào?
4. Vì sao static initializer chạy trước cấp phát instance?
5. TLAB là gì và tại sao nó vẫn thuộc Java heap?
6. Những thông tin nào ảnh hưởng đến kích thước object?
7. Khi nào JVM dùng đường cấp phát chậm hoặc cần GC?
8. Giá trị mặc định của field instance được thiết lập trước hay sau constructor body?
9. Thứ tự superclass constructor, instance field initializer, instance block và subclass constructor body là gì?
10. Vì sao constructor không nên công bố `this` trước khi hoàn tất?
11. Phân biệt `InstantiationError`, `ExceptionInInitializerError`, `OutOfMemoryError` và exception do constructor ném.
12. Vì sao scalar replacement không có nghĩa object được chuyển lên stack?

## 17. Ghi nhớ

Đường đi của `new` bắt đầu từ tham chiếu lớp trong bytecode: JVM phân giải và kiểm tra lớp, thực hiện class initialization nếu cần, cấp phát instance trên heap, đặt field về giá trị mặc định và thiết lập metadata object. Sau đó `invokespecial <init>` chạy constructor chain từ superclass đến subclass, xen kẽ instance field initializer và instance block theo thứ tự. TLAB là đường cấp phát nhanh nằm trong heap; JIT có thể loại bỏ allocation bằng scalar replacement nhưng điều đó không phải stack allocation. Khi chẩn đoán, hãy tách biệt lỗi class loading, class initialization, allocation và constructor để tìm đúng nguyên nhân.
