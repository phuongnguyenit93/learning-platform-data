# Constructor nối chuỗi qua this và thứ tự khởi tạo

Trong Java, một constructor có thể gọi constructor khác trong cùng lớp bằng **this(...)**. Cách nối chuỗi này giúp nhiều overload dùng chung một luồng khởi tạo, giảm lặp mã và giữ quy tắc tạo đối tượng nhất quán.

Từ Java 25, tính năng **Flexible Constructor Bodies** được chuẩn hóa theo JEP 513. Constructor có thể thực hiện một số câu lệnh kiểm tra hoặc chuẩn bị dữ liệu trước lời gọi **this(...)** hoặc **super(...)**. Để hiểu đúng hành vi, cần phân biệt phần chạy trước lời gọi constructor (prologue), phần chạy sau lời gọi (epilogue), và thời điểm Java chạy field initializer cùng instance initializer block.

Bài này lấy Java 23 làm mốc lịch sử, nhưng ví dụ và khuyến nghị dùng cú pháp ổn định từ Java 25 trở lên. Quy tắc được đối chiếu với Java Language Specification (JLS) 27, vì vậy không cần bật preview khi dùng JDK hiện đại.

## 1. Constructor chaining bằng this(...)

Lời gọi **this(...)** yêu cầu Java gọi một constructor overload khác của chính lớp hiện tại. Nó không tạo một đối tượng mới; tất cả constructor trong chuỗi cùng khởi tạo một đối tượng đang được tạo.

Ví dụ đơn giản:

    public class User {
        private final String name;
        private final int age;

        public User(String name) {
            this(name, 0);
        }

        public User(String name, int age) {
            this.name = name;
            this.age = age;
        }
    }

Khi chạy **new User("An")**, constructor nhận một tham số gọi constructor nhận hai tham số. Constructor thứ hai thực hiện việc gán trạng thái. Nhờ đó, logic gán field chỉ nằm ở một nơi.

Một constructor chỉ có thể có tối đa một lời gọi constructor tường minh: **this(...)** hoặc **super(...)**. Hai lời gọi này không thể cùng xuất hiện trong một constructor. Lời gọi **this(...)** phải chọn được một overload hợp lệ trong cùng lớp. Nếu một chuỗi lời gọi trực tiếp hoặc gián tiếp quay lại chính constructor ban đầu, chương trình mắc lỗi biên dịch do vòng lặp constructor.

### Khi nào dùng this(...)?

- Cung cấp giá trị mặc định cho một overload đơn giản.
- Chuẩn hóa hoặc phân tích đầu vào trước khi chuyển sang constructor chính.
- Tập trung kiểm tra bất biến và gán field tại một constructor được chọn làm điểm khởi tạo chung.
- Giữ các overload ngắn, tránh sao chép cùng một đoạn khởi tạo.

Không nên tạo chuỗi constructor quá dài hoặc để mỗi overload khởi tạo cùng một field theo quy tắc khác nhau. Hãy chọn một constructor chịu trách nhiệm thiết lập trạng thái hoàn chỉnh, còn các overload khác chỉ chuẩn bị tham số rồi ủy quyền bằng **this(...)**.

## 2. Flexible Constructor Bodies và trạng thái hiện hành

Trước Java 25, lời gọi **this(...)** hoặc **super(...)** phải là câu lệnh đầu tiên trong constructor. Điều đó khiến việc kiểm tra nhiều điều kiện hoặc tính toán tham số thường phải đặt trong biểu thức đối số hoặc chuyển sang phương thức trợ giúp.

Flexible Constructor Bodies cho phép đặt một số câu lệnh trước lời gọi constructor. Các câu lệnh trước lời gọi tạo thành **prologue**; các câu lệnh sau lời gọi tạo thành **epilogue**.

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 447 — Statements before super(...) | Preview lần đầu |
| Java 23 | JEP 482 — Flexible Constructor Bodies | Preview lần hai |
| Java 24 | JEP 492 — Flexible Constructor Bodies | Preview lần ba |
| Java 25 | JEP 513 — Flexible Constructor Bodies | Được chuẩn hóa, không còn là preview |
| Java 26–27 | JEP 513 | Tiếp tục là tính năng ngôn ngữ ổn định |

Vì vậy, dự án dùng Java 25 trở lên có thể sử dụng prologue và epilogue mà không cần cờ preview. Với Java 23, đây vẫn là tính năng preview của JEP 482; không nên lấy lệnh chạy preview cũ làm cấu hình cho dự án Java hiện đại.

### Cấu trúc constructor hiện nay

    public class Example {
        public Example(String raw) {
            // Prologue: kiểm tra hoặc chuẩn bị dữ liệu
            String normalized = normalize(raw);

            this(normalized, 1);

            // Epilogue: chạy sau constructor được ủy quyền
            System.out.println("Constructor một tham số hoàn tất");
        }

        public Example(String value, int mode) {
            super();
            // Epilogue của constructor này
            System.out.println(value + ", mode=" + mode);
        }

        private static String normalize(String value) {
            return value == null ? "" : value.strip();
        }
    }

Trong ví dụ, constructor một tham số thực hiện công việc trong prologue trước khi gọi **this(...)**. Sau khi constructor hai tham số và phần khởi tạo liên quan hoàn tất, các câu lệnh phía sau **this(...)** mới chạy.

Prologue thuộc **early construction context**. Mục đích là chuẩn bị cho việc tạo đối tượng, không phải thao tác trên đối tượng đã hoàn chỉnh. Có thể dùng tham số, biến cục bộ, biểu thức và phương thức static thích hợp để kiểm tra hoặc tính toán. Không được đọc field của instance đang tạo, gọi instance method, dùng **this** hoặc truy cập thành phần instance qua **super** trong ngữ cảnh này.

Java 25 cũng cho phép gán một số field của chính lớp đang tạo trong prologue, nếu field chưa có initializer. Ngoại lệ này không cho phép đọc field vừa gán ngay trong prologue. Field đã có initializer không thể được gán sớm theo cách này, vì field initializer chỉ chạy sau khi constructor của superclass hoàn tất. Với constructor ủy quyền qua **this(...)**, cách dễ bảo trì nhất thường là dùng prologue để kiểm tra và chuẩn bị tham số, rồi để constructor đích gán trạng thái.

Một prologue có thể ném exception để dừng việc tạo đối tượng trước khi constructor được ủy quyền hoặc constructor superclass bắt đầu chạy. Không thể dùng **return** để thoát khỏi prologue trước lời gọi constructor.

### Nếu không viết this(...) hoặc super(...)

Nếu constructor không chứa lời gọi constructor tường minh và lớp không phải **Object**, Java chèn lời gọi **super()** ngầm định. Phần thân do lập trình viên viết được xem là epilogue. Do đó, constructor sau vẫn gọi constructor không tham số của superclass trước khi chạy câu lệnh in:

    public class Report {
        public Report() {
            System.out.println("Report constructor body");
        }
    }

Quy tắc ngầm định này chỉ dùng được nếu superclass có constructor không tham số truy cập được. Nếu không có constructor phù hợp, cần gọi **super(arguments)** tường minh.

## 3. Thứ tự thực thi khi nối chuỗi bằng this(...)

Lời gọi **this(...)** đệ quy xử lý constructor đích trước khi quay lại phần còn lại của constructor gọi nó. Điểm quan trọng là instance initializer và field initializer của một lớp chỉ chạy ở nhánh constructor thực hiện lời gọi **super(...)** (tường minh hoặc ngầm định), không chạy lại cho từng constructor trong chuỗi **this(...)**.

Quá trình tạo một đối tượng có thể hiểu theo thứ tự sau:

1. Java cấp phát vùng nhớ cho đối tượng. Tất cả instance field của lớp và các superclass được đặt về giá trị mặc định như **0**, **false** hoặc **null**.
2. Constructor được gọi bởi biểu thức **new** nhận các tham số. Nếu có prologue, prologue chạy trước lời gọi constructor.
3. Nếu constructor gọi **this(...)**, Java đánh giá các đối số từ trái sang phải rồi xử lý constructor được ủy quyền trên cùng đối tượng. Nếu constructor đích cũng gọi **this(...)**, quá trình tiếp tục đi sâu hơn. Prologue của chuỗi này chạy từ constructor ngoài vào constructor trong.
4. Chuỗi cuối cùng phải đi tới constructor gọi **super(...)** hoặc dùng **super()** ngầm định. Các constructor superclass tiếp tục được xử lý theo cùng nguyên tắc, cho đến **Object**.
5. Khi constructor superclass hoàn tất, Java chạy field initializer và instance initializer block của lớp hiện tại theo thứ tự văn bản trong phần khai báo lớp.
6. Epilogue của constructor gọi **super(...)** chạy. Sau khi constructor đó hoàn tất, các constructor đã ủy quyền bằng **this(...)** lần lượt tiếp tục epilogue, từ constructor trong cùng trở ra constructor ngoài cùng.

Với một lớp con, phần prologue của lớp con có thể chạy trước constructor superclass. Tuy nhiên, field initializer và instance initializer block của lớp con chỉ chạy sau khi constructor superclass trả về. Đây là khác biệt quan trọng khi superclass gọi một phương thức có thể bị override trong constructor của nó.

### Sơ đồ luồng this(...)

    new Item(...)
        |
        v
    Prologue của constructor ngoài
        |
        v
    this(...) -> Prologue của constructor được gọi
        |
        v
    this(...) tiếp theo (nếu có)
        |
        v
    super(...) hoặc super() ngầm định
        |
        v
    Constructor của superclass
        |
        v
    Field initializer và instance initializer của lớp hiện tại
        |
        v
    Epilogue của constructor gọi super(...)
        |
        v
    Epilogue của constructor ủy quyền gần nhất
        |
        v
    ... quay ra epilogue của constructor ngoài cùng

Lời gọi **this(...)** không làm chạy lại initializer của lớp. Các initializer của từng lớp trong hệ phân cấp chạy một lần trong quá trình khởi tạo đối tượng, sau khi constructor superclass tương ứng hoàn tất.

Static field initializer và static initializer block thuộc quá trình khởi tạo lớp, không thuộc chuỗi constructor của từng đối tượng. Chúng chạy khi lớp được khởi tạo theo quy tắc của JLS, và chỉ một lần cho mỗi lần định nghĩa lớp bởi class loader.

## 4. Ví dụ đầy đủ về thứ tự khởi tạo

Ví dụ sau có một constructor ủy quyền bằng **this(...)**, một constructor gọi **super(...)**, field initializer và instance initializer block:

    class Parent {
        Parent(String code) {
            System.out.println("1. Parent constructor: " + code);
        }
    }

    public class Item extends Parent {
        private String code = mark("2. Field initializer");
        private int level;

        {
            System.out.println("3. Instance initializer block");
        }

        public Item(String rawCode) {
            String normalized = normalize(rawCode);
            if (normalized.isEmpty()) {
                throw new IllegalArgumentException("code is required");
            }

            this(normalized, 1);

            System.out.println("5. Item(String) epilogue");
        }

        public Item(String code, int level) {
            super(code);
            this.code = code;
            this.level = level;
            System.out.println("4. Item(String, int) epilogue");
        }

        private static String normalize(String value) {
            return value == null ? "" : value.strip();
        }

        private static String mark(String message) {
            System.out.println(message);
            return "default";
        }

        public static void main(String[] args) {
            new Item("  A-17  ");
        }
    }

Kết quả:

    1. Parent constructor: A-17
    2. Field initializer
    3. Instance initializer block
    4. Item(String, int) epilogue
    5. Item(String) epilogue

Diễn giải:

- **Item(String)** chạy prologue trước. Phương thức static **normalize** chuẩn hóa tham số và điều kiện kiểm tra có thể ném exception trước khi gọi constructor khác.
- **this(normalized, 1)** chuyển cùng đối tượng sang **Item(String, int)**. Constructor đích gọi **super(code)**.
- Constructor **Parent** hoàn tất trước. Sau đó field initializer của **Item** chạy, tiếp đến instance initializer block của **Item**, đúng thứ tự khai báo trong lớp.
- Epilogue của **Item(String, int)** gán giá trị cuối cho các field và in dòng thứ tư.
- Khi constructor đích trả về, epilogue của **Item(String)** tiếp tục và in dòng thứ năm.

Field **code** có initializer nên prologue của constructor không thể gán sớm field này. Nó nhận giá trị **default** từ field initializer sau khi **Parent** hoàn tất, rồi được gán thành **A-17** trong epilogue của constructor đích. Ví dụ cho thấy field initializer không chạy ở mỗi overload; nó chạy một lần trong quá trình khởi tạo phần **Item** của đối tượng.

## 5. Vì sao thứ tự này quan trọng?

### Ngăn superclass quan sát field ở giá trị mặc định

Java cho phép dynamic dispatch trong constructor. Nếu constructor superclass gọi một phương thức có thể bị override, phiên bản của lớp con có thể chạy trước khi field initializer của lớp con được thực hiện. Khi đó, phương thức override có thể nhìn thấy giá trị mặc định của field.

Flexible Constructor Bodies cho phép gán một field chưa có initializer trong prologue trước **super(...)**, để constructor superclass không quan sát field đó ở giá trị mặc định. Cần nhớ rằng prologue không thể đọc field hoặc gọi instance method. Nếu field đã có initializer, Java thực hiện initializer sau khi superclass constructor hoàn tất và không cho phép gán field đó sớm trong prologue.

Với constructor nối chuỗi bằng **this(...)**, hãy xác định constructor nào trong chuỗi thực sự gọi **super(...)** và thời điểm superclass gọi phương thức override. Chỉ thêm prologue khi nó giải quyết một yêu cầu cụ thể về kiểm tra đầu vào hoặc trạng thái sớm; không đưa logic phụ thuộc vào đối tượng vào prologue.

### Kiểm tra trước khi gây tác dụng phụ

Nếu constructor superclass mở file, đăng ký listener hoặc cấp phát tài nguyên, kiểm tra tham số trong prologue giúp từ chối đầu vào sai trước khi những tác dụng phụ đó xảy ra. Khi constructor dùng **this(...)**, việc kiểm tra ở constructor ngoài cùng có thể dừng toàn bộ chuỗi trước khi constructor đích được gọi.

Tuy vậy, validation nên nhất quán giữa các overload. Nếu nhiều constructor nhận cùng một dữ liệu đầu vào, hãy gom quy tắc kiểm tra vào một phương thức static hoặc một constructor đích phù hợp để tránh mỗi overload áp dụng tiêu chuẩn khác nhau.

## 6. Những lỗi thường gặp

| Lỗi | Vì sao không đúng | Cách xử lý |
|---|---|---|
| Gọi **this(...)** rồi tiếp tục gọi **super(...)** trong cùng constructor | Một constructor chỉ có một lời gọi constructor tường minh | Để constructor được ủy quyền gọi **super(...)** |
| Một constructor gọi trực tiếp hoặc gián tiếp lại chính nó | Tạo chuỗi đệ quy không có điểm kết thúc; là lỗi biên dịch | Thiết kế một constructor đích không gọi lại chuỗi đó |
| Đọc field hoặc gọi instance method trước **this(...)** | Prologue là early construction context, đối tượng chưa sẵn sàng để được sử dụng | Dùng tham số, biến cục bộ hoặc phương thức static |
| Cho rằng initializer chạy ở mỗi overload | Constructor gọi **this(...)** chỉ ủy quyền; initializer không chạy lại | Đặt logic gán mặc định trong field initializer hoặc constructor đích |
| Cho rằng epilogue của constructor ngoài chạy trước constructor đích | **this(...)** phải hoàn tất trước khi câu lệnh sau lời gọi được thực thi | Đọc luồng theo thứ tự gọi đệ quy và quay lui |
| Dùng cú pháp prologue trên JDK cũ như thể đã ổn định | Trước Java 25, tính năng này là preview hoặc chưa có | Nâng JDK lên 25+ và cấu hình source/release tương ứng |

Một lỗi thiết kế khác là gọi phương thức có thể override từ constructor superclass. Ngay cả khi đã hiểu thứ tự initializer, việc để constructor gọi logic đa hình có thể khiến lớp con bị quan sát khi chưa hoàn tất. Nên tránh gọi phương thức override trong constructor hoặc chỉ gọi những phương thức được thiết kế rõ ràng để an toàn trong giai đoạn khởi tạo.

## 7. Cách tổ chức constructor dễ bảo trì

- Chọn một constructor làm điểm khởi tạo chính: constructor này gọi **super(...)** và thiết lập trạng thái hoàn chỉnh.
- Các overload khác dùng **this(...)** để cung cấp giá trị mặc định, chuyển đổi đầu vào hoặc ủy quyền.
- Dùng prologue để kiểm tra tham số và chuẩn bị giá trị cần truyền; giữ nó độc lập với trạng thái instance.
- Chỉ gán field trong prologue khi cần bảo đảm superclass constructor nhìn thấy giá trị sớm, và field chưa có initializer.
- Đặt phần xử lý cần truy cập **this** sau lời gọi **this(...)** hoặc **super(...)**, tức trong epilogue.
- Giữ chuỗi constructor ngắn, có một hướng đi rõ ràng và không tạo vòng gọi.
- Kiểm tra thứ tự field initializer và instance initializer block bằng cách đọc từ trên xuống trong thân lớp.

Khi một overload chỉ khác constructor chính ở giá trị mặc định, vẫn có thể đặt lời gọi **this(...)** ngay dòng đầu. Flexible Constructor Bodies bổ sung khả năng chuẩn bị dữ liệu khi cần; nó không bắt buộc mọi constructor phải có prologue.

## 8. Phạm vi tương thích

| Môi trường | Khuyến nghị |
|---|---|
| Java 25 trở lên | Dùng Flexible Constructor Bodies như tính năng ổn định, không bật preview |
| Java 23 | JEP 482 mới ở preview lần hai; chỉ dùng khi duy trì một dự án preview cũ có chủ đích |
| Java 22 | JEP 447 là preview ban đầu; không dùng làm nền tảng cho mã mới hiện nay |
| Java 21 trở xuống | Lời gọi **this(...)** hoặc **super(...)** phải ở đầu constructor theo quy tắc của phiên bản đó |

Nếu thư viện cần hỗ trợ nhiều mức JDK, phải chọn mức source compatibility thấp nhất làm chuẩn biên dịch. Không thể đặt prologue theo cú pháp Java 25 trong source code rồi kỳ vọng compiler Java 21 chấp nhận. Có thể giữ constructor tương thích cũ với lời gọi **this(...)** ở câu lệnh đầu tiên và chuyển validation vào biểu thức đối số hoặc phương thức static.

## 9. Tài liệu tham khảo

1. [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — phiên bản được chuẩn hóa trong Java 25.
2. [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — trạng thái preview ở Java 24.
3. [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482) — trạng thái preview ở Java 23.
4. [JEP 447: Statements before super(...) (Preview)](https://openjdk.org/jeps/447) — preview đầu tiên ở Java 22.
5. [Oracle Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — prologue, epilogue và early construction context.
6. [Java Language Specification 27 — §8.8.7 Constructor Body và §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html) — cú pháp constructor, lời gọi **this(...)**, **super(...)** và giới hạn vòng gọi.
7. [Java Language Specification 27 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se27/html/jls-12.html) — thứ tự prologue, lời gọi constructor, initializer và epilogue.
8. [Oracle Java SE 27 — Java Language Changes Summary](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html) — xác nhận JEP 513 là tính năng ổn định từ Java 25.
