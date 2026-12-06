# Phân biệt loading, linking và initialization

Khi JVM cần sử dụng một lớp Java, lớp đó phải được đưa vào runtime, kiểm tra và liên kết với những kiểu mà nó tham chiếu, rồi khởi tạo nếu có một hành động yêu cầu khởi tạo. Ba giai đoạn này thường được gọi là **loading**, **linking** và **initialization**.

Chúng có liên quan nhưng không đồng nghĩa. Loading tạo định nghĩa lớp trong JVM từ biểu diễn nhị phân. Linking làm cho định nghĩa đó đủ hợp lệ và các tham chiếu cần thiết có thể được sử dụng. Initialization thực thi phần khởi tạo tĩnh của lớp. Việc một lớp đã được load không có nghĩa là nó đã được initialize; một lớp có thể được load và link trước khi chương trình thực sự chạy phương thức static hoặc tạo instance của nó.

Bài học đặt ba giai đoạn vào đúng vị trí trong vòng đời lớp, giải thích các bước verification, preparation và resolution, chỉ ra hành động nào kích hoạt initialization, đồng thời hướng dẫn đọc log và chẩn đoán lỗi liên quan đến class loading.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt loading, linking và initialization theo mục đích và kết quả.
2. Giải thích linking gồm verification, preparation và resolution.
3. Mô tả class loader đưa bytecode vào JVM và tạo định nghĩa lớp như thế nào.
4. Nhận biết các hành động chủ động kích hoạt initialization và những thao tác không kích hoạt.
5. Giải thích vai trò của phương thức khởi tạo lớp và thứ tự khởi tạo lớp cha.
6. Phân tích hành vi của hằng compile-time, static field và static initializer.
7. Nhận diện lỗi xảy ra ở loading, linking hoặc initialization.
8. Dùng javap và JVM logging để quan sát quá trình nạp và khởi tạo lớp.

## 1. Ba giai đoạn trong vòng đời lớp

### 1.1. Bức tranh tổng thể

Đặc tả JVM mô tả quá trình lớp được đưa vào runtime qua ba giai đoạn chính:

~~~mermaid
flowchart TD
    A["Ứng dụng cần một kiểu dữ liệu"] --> B["Loading"]
    B --> C1["Linking: Verification"]
    C1 --> C2["Preparation"]
    C2 --> C3["Resolution"]
    C3 --> D["Initialization"]
    D --> E["Lớp sẵn sàng thực hiện hành vi khởi tạo"]
    B -->|Lỗi tìm hoặc đọc định nghĩa| X["Loading failure"]
    C1 -->|Bytecode không hợp lệ| Y["Verification / Linkage error"]
    C3 -->|Không phân giải được tham chiếu| Z["Resolution / Linkage error"]
    D -->|Initializer thất bại| W["Initialization failure"]
~~~

| Giai đoạn | Câu hỏi chính | Kết quả |
|---|---|---|
| Loading | Byte của lớp ở đâu và làm sao tạo định nghĩa lớp trong JVM? | JVM có một định nghĩa lớp được gắn với defining class loader. |
| Linking | Định nghĩa đó có hợp lệ và các tham chiếu có thể được sử dụng không? | Lớp được verification, preparation và resolution theo nhu cầu. |
| Initialization | Khi lớp được sử dụng theo cách yêu cầu khởi tạo, phải thực thi phần static nào? | Phương thức khởi tạo lớp được thực thi theo quy tắc JVM. |

Không nên hiểu sơ đồ là mọi lớp đều phải được nạp, phân giải toàn bộ tham chiếu và khởi tạo ngay khi JVM khởi động. JVM có thể nạp lớp muộn, và một số tham chiếu ký hiệu chỉ được phân giải khi thực sự cần.

### 1.2. Loading không đồng nghĩa với initialization

Ví dụ, một ứng dụng có thể yêu cầu nạp lớp theo tên:

~~~java
ClassLoader loader = Thread.currentThread().getContextClassLoader();
Class<?> type = loader.loadClass("com.example.Report");
~~~

Lời gọi loadClass yêu cầu loader tìm và nạp định nghĩa lớp. Bản thân lời gọi này không yêu cầu thực thi static initializer của Report.

Ngược lại:

~~~java
Class<?> type = Class.forName("com.example.Report");
~~~

Overload một tham số của Class.forName mặc định yêu cầu khởi tạo lớp. Có thể điều khiển hành vi bằng overload:

~~~java
Class<?> type = Class.forName(
    "com.example.Report",
    false,
    loader
);
~~~

Tham số false yêu cầu không khởi tạo lớp tại thời điểm gọi. Lớp vẫn có thể được load và link theo nhu cầu.

Phân biệt này rất hữu ích khi framework quét classpath, đọc annotation, kiểm tra kiểu hoặc phát hiện plugin. Một framework có thể cần biết lớp tồn tại và đọc metadata mà chưa muốn chạy static initializer của lớp đó.

### 1.3. Quá trình có thể xảy ra muộn và theo nhu cầu

JVM không nhất thiết load mọi lớp có thể xuất hiện trong chương trình ngay khi bắt đầu. Một lớp thường được nạp khi có yêu cầu từ một loader hoặc khi JVM cần một kiểu để thực hiện thao tác.

Linking cũng không nhất thiết hoàn tất mọi resolution ngay lập tức. Đặc tả cho phép JVM phân giải tham chiếu ký hiệu sớm hoặc trì hoãn đến khi tham chiếu đó được dùng, miễn là lỗi được phát hiện ở thời điểm mà đặc tả yêu cầu.

Initialization còn muộn hơn: một lớp có thể đã load và link nhưng chưa chạy phần khởi tạo static vì chưa có active use.

Vì vậy, khi một lỗi chỉ xuất hiện ở request đầu tiên, một plugin vừa được kích hoạt hoặc một nhánh hiếm, cần xem liệu lớp hoặc tham chiếu liên quan chỉ được nạp, phân giải hay khởi tạo tại thời điểm đó hay không.

## 2. Loading: đưa định nghĩa lớp vào JVM

### 2.1. Nguồn byte của lớp

Class loader tìm biểu diễn nhị phân của một lớp. Nguồn byte có thể là:

- Thư mục chứa tệp class.
- JAR hoặc module trên module path.
- Một kho lưu trữ hoặc máy chủ từ xa.
- Bytecode được tạo động trong runtime.
- Một nguồn tùy biến do ứng dụng hoặc framework cung cấp.

Một class file thường chứa magic number, phiên bản định dạng, constant pool, thông tin lớp cha và interface, field, method, bytecode cùng các attribute.

Có thể xem cấu trúc class file bằng:

~~~bash
javap -v -p com.example.Report
~~~

Lệnh này hiển thị metadata và các attribute của lớp. Để xem riêng bytecode của phương thức, có thể thêm tùy chọn -c.

### 2.2. Class loader tạo định nghĩa lớp

Ở mức khái quát, loading thực hiện các công việc:

1. Tìm hoặc nhận byte của lớp.
2. Kiểm tra định dạng class file ở mức cần thiết để đọc cấu trúc.
3. Yêu cầu JVM tạo định nghĩa lớp từ biểu diễn nhị phân.
4. Gắn định nghĩa lớp với defining class loader.
5. Tạo đối tượng Class đại diện cho định nghĩa lớp trong runtime.

Đối tượng Class là cách Java reflection đại diện cho một lớp hoặc interface. Hai định nghĩa lớp có thể có cùng tên nhị phân nhưng do hai defining class loader khác nhau tạo ra; chúng là hai kiểu dữ liệu khác nhau.

### 2.3. Parent delegation và defining loader

Trong mô hình parent-first phổ biến, một class loader thường hỏi loader cha trước. Nếu loader cha không tìm được lớp, loader hiện tại mới thử tìm byte theo nguồn của nó.

Mô hình này giúp các lớp nền tảng được dùng nhất quán. Một số plugin framework hoặc application server có thể áp dụng child-first cho một số nhóm lớp để cô lập dependency.

Cần phân biệt:

- **Initiating loader:** loader khởi phát yêu cầu nạp một lớp.
- **Defining loader:** loader thực sự định nghĩa lớp trong JVM.

Danh tính của một lớp gắn với tên nhị phân và defining loader. Vì vậy, hai lớp cùng tên com.example.Plugin được định nghĩa bởi hai loader khác nhau không phải cùng một kiểu.

Điều này giải thích một số lỗi như ClassCastException giữa hai lớp có tên giống nhau hoặc lỗi tương thích interface trong hệ thống plugin.

### 2.4. Một số trường hợp đặc biệt

Không phải mọi kiểu dữ liệu đều được nạp từ một tệp class thông thường:

- Kiểu nguyên thủy như int và boolean có đối tượng Class đại diện, nhưng không được class loader nạp như một class file ứng dụng.
- Lớp mảng được JVM tạo trong runtime; defining loader của kiểu mảng phụ thuộc vào kiểu phần tử tham chiếu. Mảng của kiểu nguyên thủy không cần loader ứng dụng để nạp kiểu phần tử.
- Một số lớp nền tảng được bootstrap loader định nghĩa; khi gọi Class.getClassLoader(), lớp do bootstrap loader định nghĩa thường trả về null.

### 2.5. Loading thành công chưa chứng minh lớp có thể chạy

Sau khi load, lớp vẫn có thể gặp lỗi ở linking hoặc initialization. Ví dụ:

- Class file có phiên bản không được JVM hỗ trợ.
- Bytecode không hợp lệ và bị verifier từ chối.
- Lớp tham chiếu tới một kiểu hoặc phương thức không thể phân giải.
- Static initializer ném exception khi lớp được khởi tạo.

Do đó, thấy log class loading thành công không đủ để kết luận mọi dependency và phần khởi tạo của lớp đều hợp lệ.

## 3. Linking: làm cho định nghĩa lớp sẵn sàng được sử dụng

Linking bao gồm ba bước: verification, preparation và resolution. Ba bước có vai trò khác nhau và có thể được JVM thực hiện theo thời điểm khác nhau.

~~~mermaid
flowchart TD
    A["Định nghĩa lớp đã được load"] --> B["Verification"]
    B --> C["Preparation"]
    C --> D["Resolution"]
    B -->|Không hợp lệ| X["VerifyError hoặc lỗi liên kết khác"]
    C --> E["Static fields có giá trị ban đầu"]
    E --> D
    D -->|Thiếu class / field / method| Y["LinkageError tương ứng"]
    D --> Z["Tham chiếu có thể được sử dụng"]
~~~

### 3.1. Verification: kiểm tra tính hợp lệ

Verification kiểm tra class file và bytecode tuân thủ các ràng buộc của định dạng JVM và mô hình kiểu. Mục tiêu là bảo đảm bytecode có thể được thực thi theo cách an toàn trong mô hình JVM.

Một số kiểm tra tiêu biểu:

- Class file có cấu trúc và phiên bản hợp lệ.
- Tên lớp, lớp cha, interface và các thành viên được khai báo đúng định dạng.
- Các lệnh bytecode sử dụng toán hạng đúng kiểu.
- Operand stack không bị underflow hoặc vượt giới hạn.
- Các đường điều khiển hợp nhất có trạng thái stack tương thích.
- Biến cục bộ được đọc sau khi đã có giá trị phù hợp.
- Các quy tắc truy cập kiểu và thành viên được tuân thủ.

Ví dụ, một chuỗi bytecode tự tạo cố lấy số nguyên từ một slot chưa được khởi tạo hoặc thực hiện phép toán trên kiểu không phù hợp có thể bị verifier từ chối.

Class file hiện đại có thể chứa StackMapTable để hỗ trợ xác minh kiểu tại các điểm trong bytecode. Đây là metadata hỗ trợ verifier, không phải mã lệnh được chương trình gọi trực tiếp.

Nếu bytecode không hợp lệ, JVM có thể ném VerifyError hoặc một lỗi liên kết khác tùy loại vi phạm. Những lỗi này thường xuất hiện khi dùng bytecode generator, instrumentation agent, compiler không tương thích hoặc thư viện đã bị biến đổi bytecode.

Verification không thay thế kiểm tra bảo mật ở cấp ứng dụng. Một chương trình có bytecode hợp lệ vẫn có thể chứa lỗi nghiệp vụ, truy cập dữ liệu sai hoặc sử dụng tài nguyên không an toàn.

### 3.2. Preparation: chuẩn bị dữ liệu static

Trong preparation, JVM tạo các cấu trúc cần thiết cho lớp và chuẩn bị vùng lưu trữ cho các field static. Các field static được đặt về giá trị mặc định theo kiểu:

| Kiểu field | Giá trị mặc định |
|---|---|
| Kiểu số nguyên | 0 |
| float | 0.0f |
| double | 0.0d |
| boolean | false |
| char | ký tự null |
| Tham chiếu | null |

Ví dụ:

~~~java
class Configuration {
    static int retries = 5;
    static String endpoint = "https://service.example";
    static Object client = new Object();
}
~~~

Trong preparation, các field static trước hết có giá trị mặc định. Các biểu thức khởi tạo như retries = 5 hoặc new Object() được thực thi trong quá trình initialization thông qua phần khởi tạo lớp, theo thứ tự trong mã nguồn.

Có một trường hợp đặc biệt: field static final là constant variable theo định nghĩa của Java, có giá trị hằng compile-time và được biểu diễn bằng ConstantValue attribute. Giá trị hằng này được thiết lập theo quy tắc preparation trước khi lớp được initialize. Không phải mọi field static final đều là constant variable.

Ví dụ:

~~~java
class Limits {
    static final int MAX_RETRIES = 3;
    static final String REGION = "ap-southeast-1";

    static final Integer DEFAULT_PORT = Integer.valueOf(8080);
}
~~~

MAX_RETRIES và REGION có thể là constant variable vì biểu thức khởi tạo là hằng compile-time phù hợp. DEFAULT_PORT không phải constant variable vì nó là tham chiếu object được tạo bằng lời gọi phương thức.

### 3.3. Resolution: phân giải tham chiếu ký hiệu

Bytecode thường không lưu địa chỉ bộ nhớ trực tiếp tới một lớp hoặc phương thức. Thay vào đó, nó dùng symbolic reference trong constant pool.

Ví dụ, lệnh gọi phương thức có thể tham chiếu tới:

- Tên lớp hoặc interface.
- Tên phương thức.
- Descriptor mô tả kiểu tham số và kiểu trả về.

Resolution chuyển symbolic reference thành tham chiếu mà JVM có thể sử dụng trong runtime. Việc này có thể bao gồm xác định lớp, field hoặc method tương ứng, kiểm tra quyền truy cập và kiểm tra tính hợp lệ của tham chiếu.

Ví dụ mã nguồn:

~~~java
class InvoiceService {
    void create() {
        TaxCalculator calculator = new TaxCalculator();
        calculator.calculate();
    }
}
~~~

Trong bytecode của InvoiceService, các tham chiếu tới TaxCalculator và calculate() được mô tả trong constant pool. Khi JVM cần dùng các tham chiếu này, nó phải tìm định nghĩa lớp và xác định thành viên phù hợp.

Một số lỗi có thể xuất hiện trong resolution:

- NoClassDefFoundError khi lớp cần thiết không thể được tìm thấy hoặc định nghĩa không thể sử dụng.
- NoSuchMethodError khi method được tham chiếu không tồn tại trong định nghĩa runtime phù hợp.
- NoSuchFieldError khi field được tham chiếu không tồn tại.
- IllegalAccessError khi tham chiếu vi phạm quy tắc truy cập.
- IncompatibleClassChangeError khi loại thành viên hoặc quan hệ kiểu không tương thích với bytecode đã biên dịch.

### 3.4. Resolution có thể được trì hoãn

Đặc tả JVM cho phép resolution được thực hiện eager hoặc lazy. JVM có thể phân giải một tham chiếu sớm, hoặc đợi tới khi bytecode thực sự dùng tham chiếu đó.

Điều này có hệ quả thực tế: một ứng dụng có thể khởi động thành công dù một nhánh ít dùng tham chiếu tới dependency bị thiếu hoặc không tương thích. Lỗi chỉ xuất hiện khi nhánh đó chạy.

Ví dụ, một ứng dụng có nhiều module xử lý báo cáo, xuất PDF và gửi email. Nếu dependency PDF chỉ được gọi khi người dùng chọn chức năng xuất PDF, lỗi resolution của thư viện PDF có thể chỉ xuất hiện ở request đầu tiên cho chức năng đó.

Khi điều tra lỗi xuất hiện muộn, hãy xác định lệnh bytecode hoặc đường gọi đã kích hoạt resolution, thay vì chỉ kiểm tra thời điểm tiến trình khởi động.

## 4. Initialization: thực thi phần khởi tạo lớp

### 4.1. Phương thức khởi tạo lớp

Initialization là giai đoạn thực thi phương thức khởi tạo lớp có tên đặc biệt &lt;clinit&gt;, nếu lớp có phương thức này.

Trình biên dịch Java tạo &lt;clinit&gt; từ:

- Biểu thức khởi tạo field static không phải constant variable.
- Các khối static initializer.

Thứ tự thực hiện theo thứ tự xuất hiện trong mã nguồn của lớp.

Ví dụ:

~~~java
class AppSettings {
    static int first = initializeFirst();

    static {
        System.out.println("static block A");
    }

    static int second = initializeSecond();

    static {
        System.out.println("static block B");
    }

    private static int initializeFirst() {
        System.out.println("initialize first");
        return 10;
    }

    private static int initializeSecond() {
        System.out.println("initialize second");
        return 20;
    }
}
~~~

Khi AppSettings được initialize, thứ tự đầu ra là:

~~~text
initialize first
static block A
initialize second
static block B
~~~

Trình biên dịch gom các hành động này vào &lt;clinit&gt; theo thứ tự văn bản. Không có &lt;clinit&gt; nếu lớp không có công việc khởi tạo static cần thực thi.

Constructor như AppSettings() là phương thức khởi tạo instance, thường có tên bytecode &lt;init&gt;. Nó khác hoàn toàn với &lt;clinit&gt;:

| Tên đặc biệt | Vai trò | Thời điểm |
|---|---|---|
| &lt;clinit&gt; | Khởi tạo dữ liệu static của lớp hoặc interface | Khi định nghĩa lớp được initialize, tối đa một lần cho mỗi định nghĩa lớp |
| &lt;init&gt; | Khởi tạo một instance mới | Khi constructor của object được gọi |

### 4.2. Những hành động kích hoạt initialization

Java Language Specification định nghĩa một số hành động chủ động (active use) khiến lớp hoặc interface được initialize nếu chưa được initialize.

Các trường hợp thường gặp:

1. Tạo instance mới của một lớp bằng toán tử new.
2. Gọi phương thức static được khai báo bởi lớp.
3. Gán field static được khai báo bởi lớp hoặc interface.
4. Đọc field static được khai báo bởi lớp hoặc interface, trừ constant variable.
5. Một số thao tác reflection yêu cầu initialize lớp, chẳng hạn Class.forName(name) mặc định.

Ví dụ:

~~~java
class Feature {
    static {
        System.out.println("Feature initialized");
    }

    static void run() {
        System.out.println("run");
    }
}

public class Main {
    public static void main(String[] args) {
        Feature.run();
    }
}
~~~

Lệnh Feature.run() là active use vì gọi phương thức static được khai báo bởi Feature. JVM phải initialize Feature trước khi thực hiện lời gọi đó nếu lớp chưa được initialize.

### 4.3. Những thao tác không nhất thiết kích hoạt initialization

Một số thao tác chỉ cần biết định nghĩa lớp hoặc metadata, không yêu cầu khởi tạo lớp:

- Gọi ClassLoader.loadClass(name) không yêu cầu initialization.
- Gọi Class.forName(name, false, loader) không yêu cầu initialization.
- Lấy class literal như Feature.class không tự nó initialize Feature.
- Gọi getClass() trên một object đã tồn tại không yêu cầu initialize lớp chỉ vì thao tác đó.
- Tạo mảng có kiểu phần tử là một lớp không tự động initialize lớp phần tử.
- Đọc constant variable từ lớp khác thường không initialize lớp khai báo hằng, vì giá trị hằng có thể được nhúng vào bytecode bên gọi.

Điều này giúp framework đọc metadata hoặc kiểm tra kiểu mà chưa chạy logic static của lớp. Tuy nhiên, một thao tác tiếp theo có thể trở thành active use và kích hoạt initialization.

### 4.4. Constant variable và static final

Một constant variable là biến final có kiểu primitive hoặc String và được khởi tạo bằng constant expression theo định nghĩa của JLS.

Ví dụ:

~~~java
class ProductInfo {
    static {
        System.out.println("ProductInfo initialized");
    }

    static final int VERSION = 2;
    static final String NAME = "Learning Platform";
    static final Integer BUILD = Integer.valueOf(42);
}
~~~

Một lớp khác:

~~~java
public class Client {
    public static void main(String[] args) {
        System.out.println(ProductInfo.VERSION);
        System.out.println(ProductInfo.NAME);
    }
}
~~~

Trình biên dịch có thể nhúng giá trị VERSION và NAME vào bytecode của Client. Việc đọc các constant variable này không nhất thiết initialize ProductInfo.

BUILD là một đối tượng Integer, không phải constant variable. Truy cập BUILD là truy cập field static và có thể kích hoạt initialization của ProductInfo.

Điểm này cũng giải thích một số vấn đề tương thích binary: nếu thư viện thay đổi giá trị hằng compile-time nhưng client chưa được biên dịch lại, client có thể tiếp tục dùng giá trị cũ đã được nhúng trong bytecode.

### 4.5. Thứ tự khởi tạo superclass và subclass

Khi một lớp được initialize, superclass của nó phải được initialize trước. Điều này bảo đảm phần static của lớp cha đã chạy trước phần static của lớp con.

Ví dụ:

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

public class InitOrder {
    public static void main(String[] args) {
        new Child();
    }
}
~~~

Kết quả:

~~~text
Parent initialized
Child initialized
~~~

Quy tắc còn bao gồm các superinterface có khai báo default method theo trình tự được JLS quy định khi khởi tạo class. Không nên suy rộng thành việc mọi interface cha đều tự động được initialize chỉ vì một class hoặc interface khác được khởi tạo.

Việc initialize một interface không tự động initialize tất cả superinterface của nó chỉ vì quan hệ extends. Interface được initialize khi có active use phù hợp theo quy tắc của Java.

### 4.6. Initialization được đồng bộ

Initialization của một định nghĩa lớp được JVM đồng bộ bằng cơ chế khóa gắn với lớp. Mục đích là bảo đảm &lt;clinit&gt; chỉ được thực thi một lần thành công cho định nghĩa lớp đó.

Khái quát:

- Một thread giành quyền thực hiện initialization.
- Thread đó chạy &lt;clinit&gt;.
- Thread khác cần initialize cùng lớp sẽ chờ cho đến khi trạng thái initialization được xác định.
- Nếu cùng thread yêu cầu initialize lại lớp đang được chính nó initialize, JVM xử lý theo quy tắc reentrant của initialization và không chạy &lt;clinit&gt; lặp lại.

Cơ chế này giúp các thread khác không quan sát trạng thái static như thể lớp đã initialize xong khi &lt;clinit&gt; còn đang chạy.

Tuy nhiên, initialization có thể gây deadlock nếu static initializer tạo hoặc chờ thread khác, trong khi thread đó lại cần initialize một lớp đang bị khóa bởi thread đầu tiên. Vì vậy, không nên đặt tác vụ mạng, chờ thread hoặc logic phức tạp trong static initializer.

## 5. Khi initialization thất bại

### 5.1. Exception trong &lt;clinit&gt;

Xét:

~~~java
class BrokenConfig {
    static final String VALUE = loadValue();

    private static String loadValue() {
        throw new IllegalStateException("Configuration unavailable");
    }
}
~~~

Nếu lỗi xảy ra trong quá trình initialize, JVM đánh dấu định nghĩa lớp đó là erroneous. Lần đầu tiên, nếu nguyên nhân là một throwable không thuộc Error, JVM thường ném ExceptionInInitializerError để bọc nguyên nhân.

Nếu &lt;clinit&gt; ném một Error, JVM có thể truyền Error đó ra thay vì bọc thành ExceptionInInitializerError.

### 5.2. Lần sử dụng tiếp theo có thể nhận NoClassDefFoundError

Khi một định nghĩa lớp đã bị đánh dấu erroneous vì initialization thất bại, các lần active use tiếp theo không chạy lại &lt;clinit&gt;. Chúng thường nhận NoClassDefFoundError cho biết lớp không thể được initialize.

Vì vậy, cần phân biệt hai tình huống:

| Lỗi | Ý nghĩa |
|---|---|
| ExceptionInInitializerError | Lần khởi tạo hiện tại thất bại vì exception trong static initialization. |
| NoClassDefFoundError sau đó | Định nghĩa lớp trước đó đã thất bại khi initialize và hiện ở trạng thái erroneous. |

Không nên chỉ nhìn NoClassDefFoundError rồi kết luận chắc chắn file class bị thiếu. Hãy kiểm tra log trước đó để tìm ExceptionInInitializerError hoặc nguyên nhân ban đầu.

### 5.3. Không thể thử lại initialization bằng cách gọi static method lần nữa

Vì trạng thái erroneous gắn với định nghĩa lớp do defining loader tạo ra, gọi lại phương thức static hoặc tạo instance không làm JVM chạy lại &lt;clinit&gt; cho định nghĩa đó.

Trong một số hệ thống plugin, việc tạo một defining class loader mới có thể tạo một định nghĩa lớp mới, nhưng đây không phải cách sửa lỗi cấu hình. Nó còn có thể gây rò rỉ class loader và tạo nhiều bản kiểu dữ liệu cùng tên.

Cách xử lý đúng là sửa nguyên nhân khởi tạo thất bại, kiểm tra cấu hình hoặc dependency, rồi khởi động lại hoặc nạp lại trong một lifecycle được thiết kế rõ ràng.

## 6. Phân biệt lỗi theo từng giai đoạn

Không phải mọi lỗi có chữ Class trong tên đều là lỗi loading. Cần xác định lỗi xuất hiện ở giai đoạn nào và nguyên nhân trực tiếp là gì.

| Lỗi | Giai đoạn thường liên quan | Ý nghĩa |
|---|---|---|
| ClassNotFoundException | Loading theo yêu cầu tên lớp | Loader không tìm thấy lớp được yêu cầu bằng tên. Đây là checked exception trong một số API như Class.forName. |
| NoClassDefFoundError | Loading/linking hoặc initialization thất bại trước đó | JVM không thể cung cấp định nghĩa lớp cần thiết; đôi khi là hậu quả của initialization đã thất bại. |
| UnsupportedClassVersionError | Đọc/định nghĩa class file | Class file có phiên bản mới hơn JVM hỗ trợ. |
| VerifyError | Verification | Bytecode không vượt qua kiểm tra verifier. |
| NoSuchMethodError | Resolution/linking | Bytecode tham chiếu tới method không tồn tại trong runtime class phù hợp. |
| NoSuchFieldError | Resolution/linking | Field được tham chiếu không tồn tại. |
| IllegalAccessError | Resolution/linking | Truy cập thành viên không hợp lệ theo quyền truy cập runtime. |
| ExceptionInInitializerError | Initialization | Static initializer thất bại vì throwable không phải Error. |
| Error gốc từ &lt;clinit&gt; | Initialization | Initializer ném một Error; lỗi có thể được truyền ra trực tiếp. |

### 6.1. ClassNotFoundException và NoClassDefFoundError

ClassNotFoundException thường xuất hiện khi chương trình chủ động yêu cầu loader tìm lớp bằng tên, ví dụ Class.forName hoặc ClassLoader.loadClass, nhưng không tìm thấy.

NoClassDefFoundError là LinkageError. Nó thường xuất hiện khi bytecode hoặc runtime cần một định nghĩa lớp nhưng không thể sử dụng định nghĩa đó. Các nguyên nhân có thể là:

- Dependency có lúc compile nhưng không có ở runtime.
- Classpath hoặc module path sai.
- Class loader không nhìn thấy lớp cần thiết.
- Lớp đã từng thất bại trong initialization.
- Một dependency bị thay đổi không tương thích.

Khi thấy NoClassDefFoundError, hãy đọc đầy đủ thông báo và cause chain. Dòng Could not initialize class thường hướng tới lỗi initialization trước đó; thông báo tên lớp không tìm thấy thường hướng tới dependency hoặc class loader.

### 6.2. NoSuchMethodError và NoSuchFieldError

Các lỗi này thường phản ánh sự không tương thích binary giữa code đã biên dịch và thư viện có mặt lúc runtime.

Ví dụ:

1. Ứng dụng được biên dịch với phiên bản thư viện có method calculate().
2. Runtime nạp một phiên bản thư viện khác đã bỏ hoặc đổi chữ ký method.
3. Khi bytecode gọi method đó, JVM không phân giải được tham chiếu tương ứng.
4. JVM ném NoSuchMethodError.

Kiểm tra dependency tree, class loader thực tế, vị trí JAR được nạp và chữ ký method bằng javap. Không nên chỉ sửa bằng cách thêm một JAR khác mà chưa xác định phiên bản nào được loader chọn.

## 7. Ví dụ tổng hợp: quan sát ba giai đoạn

### 7.1. Tạo chương trình minh họa

~~~java
class BaseConfig {
    static {
        System.out.println("BaseConfig <clinit>");
    }
}

class ServiceConfig extends BaseConfig {
    static final int RETRIES = 3;

    static {
        System.out.println("ServiceConfig <clinit>");
    }

    static void start() {
        System.out.println("ServiceConfig.start");
    }
}

public class LifecycleDemo {
    public static void main(String[] args) throws Exception {
        ClassLoader loader = LifecycleDemo.class.getClassLoader();

        System.out.println("before loadClass");
        Class<?> type = loader.loadClass("ServiceConfig");
        System.out.println("after loadClass");

        System.out.println("before Class.forName false");
        Class.forName("ServiceConfig", false, loader);
        System.out.println("after Class.forName false");

        System.out.println("before active use");
        ServiceConfig.start();
        System.out.println("after active use");
    }
}
~~~

Biên dịch và chạy:

~~~bash
javac LifecycleDemo.java
java LifecycleDemo
~~~

Đầu ra khái quát:

~~~text
before loadClass
after loadClass
before Class.forName false
after Class.forName false
before active use
BaseConfig <clinit>
ServiceConfig <clinit>
ServiceConfig.start
after active use
~~~

Kết quả minh họa rằng loadClass và Class.forName với initialize=false không yêu cầu chạy static initializer. Lời gọi static method là active use nên kích hoạt initialization. BaseConfig được initialize trước ServiceConfig.

Thời điểm loading/linking chi tiết và log nội bộ có thể khác nhau tùy JVM. Chương trình minh họa quy tắc initialization, không khẳng định mọi thao tác linking phải hoàn tất tại đúng một dòng source cụ thể.

### 7.2. Quan sát class loading và initialization

Với JDK hiện đại hỗ trợ unified logging:

~~~bash
java -Xlog:class+load=info,class+init=info LifecycleDemo
~~~

- class+load hiển thị thông tin lớp được nạp.
- class+init hiển thị thông tin initialization.
- Log có thể chứa nhiều lớp nền tảng và thư viện; hãy lọc theo tên lớp ứng dụng.

Trên các JDK cũ hơn, có thể dùng tùy chọn:

~~~bash
java -verbose:class LifecycleDemo
~~~

Cú pháp và mức chi tiết logging phụ thuộc phiên bản JVM. Dùng java -Xlog:help để xem tag và mức log được hỗ trợ trong runtime đang chạy.

### 7.3. Xem bytecode và constant pool

Dùng:

~~~bash
javap -c -v -p LifecycleDemo
javap -c -v -p ServiceConfig
~~~

Tập trung vào:

- Constant pool entry cho tên lớp, method và field.
- Code attribute của main và start.
- Lệnh invokestatic dùng để gọi ServiceConfig.start().
- ConstantValue attribute nếu field constant variable được phát sinh.
- Phương thức &lt;clinit&gt; nếu lớp có static initializer.

javap giúp nhìn thấy bytecode và metadata trong class file. Nó không cho biết toàn bộ thời điểm resolution nội bộ của JVM; cần kết hợp với runtime log khi điều tra.

## 8. Những yếu tố ảnh hưởng tới thứ tự và thời điểm

### 8.1. Loading là nhu cầu của runtime, không phải thứ tự file

JVM không bắt buộc nạp lớp theo thứ tự alphabet, thứ tự JAR hoặc thứ tự khai báo trong mã nguồn. Một lớp có thể được nạp vì superclass, interface, descriptor, reflection, framework scanning hoặc một lời gọi runtime cần tới nó.

Thứ tự log class loading có thể thay đổi khi:

- Thêm thư viện hoặc agent.
- Thay đổi classpath/module path.
- Thay đổi JDK.
- Bật/tắt framework component hoặc plugin.
- Thay đổi luồng request đầu tiên.

Không nên dùng thứ tự log nạp lớp như một hợp đồng ứng dụng.

### 8.2. Linking không nhất thiết eager

JVM có thể trì hoãn resolution. Một lớp có thể được load và verification thành công nhưng một tham chiếu method chỉ được resolution khi nhánh bytecode chứa lệnh gọi chạy lần đầu.

Điều này thường xuất hiện trong ứng dụng có nhiều tính năng tùy chọn. Một dependency chỉ được dùng trong chức năng hiếm có thể chưa gây lỗi cho đến khi chức năng đó được gọi.

### 8.3. Initialization chỉ xảy ra khi có active use

Việc framework phát hiện một class hoặc tạo Class object không nhất thiết chạy &lt;clinit&gt;. Initialization phụ thuộc active use và các quy tắc của Java.

Nếu static initializer có side effect như mở kết nối, đọc file cấu hình hoặc đăng ký global listener, side effect chỉ xảy ra khi lớp được initialize. Đây là một lý do cần tránh static initializer có hành vi I/O hoặc phụ thuộc môi trường quá phức tạp.

### 8.4. Class loader tạo namespace độc lập

Một ứng dụng có thể có nhiều loader cùng định nghĩa một tên lớp. Điều đó làm cho loading và resolution phụ thuộc loader đang thực hiện yêu cầu.

Khi điều tra lỗi class cast hoặc linkage trong plugin, hãy ghi nhận:

- Tên lớp nhị phân.
- ClassLoader của đối tượng.
- Defining loader của interface và implementation.
- Nguồn JAR hoặc module được loader sử dụng.
- Quy tắc delegation của loader.

Chỉ so sánh tên lớp là chưa đủ để xác định hai đối tượng có cùng kiểu runtime hay không.

## 9. Hướng điều tra theo triệu chứng

| Triệu chứng | Giai đoạn cần kiểm tra trước | Dữ liệu nên thu thập |
|---|---|---|
| ClassNotFoundException khi quét plugin | Loading | Classpath/module path, tên lớp, initiating loader, nguồn byte. |
| UnsupportedClassVersionError | Loading/đọc class file | Phiên bản JDK biên dịch và JDK chạy, major version của class file. |
| VerifyError sau instrumentation | Verification | Bytecode trước/sau biến đổi, StackMapTable, phiên bản agent và compiler. |
| NoSuchMethodError sau deploy | Resolution | Phiên bản JAR runtime, dependency tree, defining loader, method descriptor. |
| NoSuchFieldError sau nâng cấp thư viện | Resolution | Field signature, phiên bản thư viện compile/runtime. |
| ExceptionInInitializerError ở request đầu | Initialization | Cause gốc, static initializer, cấu hình, I/O và dependency được dùng trong &lt;clinit&gt;. |
| NoClassDefFoundError: Could not initialize class | Initialization đã thất bại trước đó | Log đầu tiên của ExceptionInInitializerError hoặc Error gốc. |
| Ứng dụng khởi động chậm do static initializer | Initialization | class+init log, JFR, thời gian I/O và lock trong initializer. |
| ClassCastException giữa hai lớp cùng tên | Loading/namespace | Defining loader của hai kiểu và nguồn class. |

### 9.1. Một quy trình chẩn đoán ngắn

Khi gặp lỗi liên quan class:

1. Ghi lại exception đầy đủ, cause chain và stack trace.
2. Xác định lỗi xuất hiện lúc yêu cầu nạp, lúc dùng một tham chiếu hay lúc chạy static initializer.
3. Kiểm tra class loader và nguồn byte của lớp.
4. Nếu là linkage error, so sánh phiên bản compile-time và runtime của dependency.
5. Nếu là initialization error, tìm lỗi gốc trong &lt;clinit&gt; và xác định active use đầu tiên.
6. Dùng class loading/initialization log và javap để xác nhận giả thuyết.
7. Sau khi sửa dependency hoặc initializer, khởi động lại trong lifecycle phù hợp và xác minh lớp được nạp/khởi tạo thành công.

Không nên xử lý mọi NoClassDefFoundError bằng cách thêm JAR vào classpath. Nếu lớp đã bị đánh dấu erroneous do initialization thất bại, thêm JAR không sửa được trạng thái của định nghĩa lớp đang tồn tại.

## 10. Những nhầm lẫn cần tránh

1. **Cho rằng loadClass đồng nghĩa với initialize.** loadClass yêu cầu nạp lớp, không tự yêu cầu chạy phần khởi tạo static.
2. **Cho rằng linking chỉ là tìm file dependency.** Linking gồm verification, preparation và resolution.
3. **Cho rằng resolution luôn hoàn tất ngay sau loading.** JVM có thể trì hoãn resolution đến khi symbolic reference được sử dụng.
4. **Cho rằng static field initializer chạy trong preparation.** Giá trị mặc định được thiết lập trong preparation; các biểu thức static thông thường chạy trong phần khởi tạo lớp khi initialization.
5. **Cho rằng mọi static final đều là compile-time constant.** Chỉ constant variable theo định nghĩa Java mới có hành vi nhúng giá trị hằng đặc biệt.
6. **Cho rằng class literal hoặc reflection nào cũng initialize lớp.** Class.forName một tham số mặc định initialize; overload có initialize=false thì không. Class literal không tự initialize lớp.
7. **Cho rằng khởi tạo subclass có thể bỏ qua superclass.** Superclass được initialize trước subclass theo quy tắc Java.
8. **Cho rằng tất cả interface cha đều initialize khi class khởi tạo.** Quy tắc liên quan đến superinterface khai báo default method; không phải mọi interface cha đều tự động initialize.
9. **Cho rằng ExceptionInInitializerError luôn là lỗi gốc.** Cần xem cause; nếu initializer ném Error, Error đó có thể được truyền trực tiếp.
10. **Cho rằng NoClassDefFoundError luôn có nghĩa thiếu file class.** Nó cũng có thể xuất hiện vì một định nghĩa lớp đã thất bại trong initialization.
11. **Cho rằng cùng tên lớp nghĩa là cùng kiểu.** Danh tính kiểu còn phụ thuộc defining class loader.
12. **Cho rằng static initializer là nơi phù hợp để khởi động mọi dịch vụ.** I/O, network hoặc chờ thread trong phần khởi tạo lớp có thể làm chậm startup, gây deadlock hoặc khiến lớp rơi vào trạng thái erroneous.

## Kết luận

Loading đưa định nghĩa lớp vào JVM và gắn nó với defining class loader. Linking làm cho định nghĩa lớp hợp lệ và có thể sử dụng thông qua verification, preparation và resolution. Initialization thực thi phần khởi tạo lớp khi có active use theo quy tắc Java; nó được đồng bộ và chỉ chạy một lần cho mỗi định nghĩa lớp.

Khi chẩn đoán lỗi, hãy phân loại giai đoạn trước khi xử lý: lỗi tìm lớp hướng tới loader và nguồn byte; VerifyError hướng tới bytecode; NoSuchMethodError hoặc NoSuchFieldError hướng tới resolution và tương thích binary; ExceptionInInitializerError hoặc NoClassDefFoundError sau đó hướng tới static initialization. Kết hợp javap, class loading log, initialization log và cause chain sẽ giúp xác định chính xác thời điểm lỗi phát sinh trong vòng đời lớp.
