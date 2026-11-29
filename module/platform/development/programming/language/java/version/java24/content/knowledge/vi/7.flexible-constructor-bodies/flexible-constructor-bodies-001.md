# JEP 492: Flexible Constructor Bodies — preview lần 3 trong Java 24

## 1. Mục tiêu và tính thời sự của kiến thức

**Flexible Constructor Bodies** cho phép đặt các câu lệnh xử lý trước lời gọi constructor tường minh `super(...)` hoặc `this(...)`. Mục tiêu chính là **kiểm tra, chuẩn hóa tham số trước khi gọi constructor cha hoặc constructor khác**, đồng thời cho phép khởi tạo một số trường của đối tượng sớm hơn để giảm nguy cơ quan sát trạng thái mặc định khi constructor cha gọi phương thức bị ghi đè.

Đây là nội dung của chương **Thân constructor linh hoạt** trong học phần `JAVA_VERSION_JAVA24`, nơi người học khảo sát các khả năng hữu ích của Java 24 và đánh giá cách ứng dụng, kiểm thử, nâng cấp JDK. Khác với một số API thử nghiệm đã đổi dạng hoặc bị loại bỏ, **quy tắc cốt lõi của Flexible Constructor Bodies vẫn áp dụng ngày nay**:

- **Java 22:** JEP 447 — *Statements before super(...)*, preview lần 1.
- **Java 23:** JEP 482 — *Flexible Constructor Bodies*, preview lần 2.
- **Java 24:** **JEP 492 — Flexible Constructor Bodies (Third Preview)**; tiếp tục thử nghiệm, chỉ điều chỉnh nhỏ ở đặc tả.
- **Java 25 trở lên:** **JEP 513 — Flexible Constructor Bodies** được chuẩn hóa, không còn phải bật preview cho riêng tính năng này. Các tài liệu JDK 26/27 tiếp tục mô tả cú pháp chuẩn đó.

> **Định hướng sử dụng hiện nay:** Học `--enable-preview` để tái hiện Java 24 chính xác; với dự án mới, dùng JDK được bảo trì phù hợp (chẳng hạn JDK 25 LTS hoặc bản mới hơn) để sử dụng cú pháp **đã chuẩn hóa**. Không đưa cờ preview của Java 24 vào quy trình build hiện hành một cách máy móc.

Sau bài này, bạn sẽ hiểu mô hình *prologue/epilogue*, dùng constructor linh hoạt để xác thực dữ liệu trước khi ủy quyền khởi tạo, biết điều gì được làm trước `super(...)`, xử lý đúng `final` fields, và tránh những lỗi an toàn khởi tạo thường gặp.

## 2. Vấn đề mà JEP 492 giải quyết

### 2.1. Ràng buộc cũ của constructor

Trong Java trước tính năng này, nếu constructor gọi tường minh `super(...)` hoặc `this(...)`, lời gọi ấy **phải là câu lệnh đầu tiên** của thân constructor. Vì thế, đoạn mã sau không hợp lệ khi biên dịch với mức ngôn ngữ cũ:

```java
import java.math.BigInteger;

class PositiveBigInteger extends BigInteger {
    PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Giá trị phải dương");
        }
        super(Long.toString(value)); // Không hợp lệ trong Java cũ
    }
}
```

Nếu phải giữ `super(...)` ở đầu, lập trình viên thường chuyển kiểm tra vào một **phương thức `static`** gọi bên trong đối số của `super(...)`. Cách đó vẫn dùng được nhưng kém trực quan khi cần nhiều bước kiểm tra, biến cục bộ hoặc nhánh xử lý.

### 2.2. Cú pháp mới: có thể viết câu lệnh trước `super(...)`

Trong **JDK 24 với preview**, cũng như **JDK 25+ ở chế độ chuẩn**, cách viết sau hợp lệ:

```java
import java.math.BigInteger;

public class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("Giá trị phải dương");
        }
        String text = Long.toString(value);
        super(text);
    }

    public static void main(String[] args) {
        System.out.println(new PositiveBigInteger(42));
    }
}
```

Kết quả:

```text
42
```

**Giá trị sử dụng thực tế:** nếu `value` không hợp lệ, constructor ném lỗi **trước khi constructor `BigInteger` được gọi**. Nếu hợp lệ, biến cục bộ `text` được sử dụng trong `super(text)` mà không cần một hàm chuyển đổi `static` chỉ phục vụ constructor.

> `super(...)` và `this(...)` vẫn là các lời gọi constructor đặc biệt, không phải lời gọi phương thức thông thường. Tính năng này cho phép có một đoạn mã **trước** chúng; nó không cho phép gọi constructor cha tùy tiện nhiều lần hoặc gọi từ mọi nhánh điều kiện.

## 3. Hiểu đúng prologue, explicit invocation và epilogue

Thân constructor có lời gọi constructor tường minh được chia thành ba phần:

```java
class Child extends Parent {
    Child(String input) {
        // 1. Prologue: xử lý trước lời gọi constructor
        String normalized = input.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Tên rỗng");
        }

        // 2. Explicit constructor invocation
        super(normalized);

        // 3. Epilogue: xử lý sau lời gọi constructor
        System.out.println("Đã tạo: " + normalized);
    }
}
```

`Parent` ở trên được giả định có constructor `Parent(String)`. Trong chương trình thực tế, chỉ việc đặt các dòng trên vào một lớp con có lớp cha phù hợp.

| Phần | Vị trí | Khả năng |
| --- | --- | --- |
| **Prologue** | Các câu lệnh trước `super(...)` hoặc `this(...)` | Tạo biến cục bộ, tính toán, rẽ nhánh, kiểm tra tham số, ném exception, gán trực tiếp vào một số instance fields chưa khởi tạo |
| **Explicit constructor invocation** | Một `super(...)` hoặc `this(...)`, nằm trực tiếp trong thân constructor | Gọi constructor cha hoặc constructor khác của cùng lớp |
| **Epilogue** | Các câu lệnh sau lời gọi constructor | Có thể truy cập đối tượng đã đi qua giai đoạn gọi constructor cha theo quy tắc thông thường |

```mermaid
flowchart TD
    A["Bắt đầu constructor"] --> B["Prologue: kiểm tra và chuẩn bị dữ liệu"]
    B --> C{"Dữ liệu hợp lệ?"}
    C -- "Không" --> D["Ném exception"]
    C -- "Có" --> E["super(...) hoặc this(...)"]
    E --> F["Khởi tạo theo chuỗi constructor"]
    F --> G["Epilogue"]
    G --> H["Hoàn tất tạo đối tượng"]
```

Đoạn trước lời gọi constructor và **các biểu thức đối số** của lời gọi đó được gọi chung là **early construction context**. Đây là giai đoạn mà các thao tác liên quan đến đối tượng đang xây dựng bị kiểm soát chặt chẽ.

### Khi không viết `super(...)` hay `this(...)` thì sao?

Nếu thân constructor không có lời gọi tường minh, Java vẫn tự chèn **`super()` ngầm ở đầu** nếu lớp cha phù hợp có constructor không tham số. Ví dụ:

```java
class Child extends Parent {
    Child(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Không hợp lệ");
        }
    }
}
```

Đoạn kiểm tra trong ví dụ này chạy **sau lời gọi `super()` ngầm**, vì không có prologue tường minh. Nếu yêu cầu kiểm tra trước constructor cha, phải đặt **`super();` tường minh sau phần kiểm tra**:

```java
class Child extends Parent {
    Child(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("Không hợp lệ");
        }
        super();
    }
}
```

Hai ví dụ giả định `Parent` có constructor `Parent()` không tham số. Điểm này quan trọng khi muốn ngăn constructor cha thực hiện thao tác trước khi dữ liệu được xác thực.

## 4. Quy tắc được phép và bị cấm trước `super(...)`

### 4.1. Có thể thao tác với tham số, biến cục bộ và thành viên `static`

Prologue có thể chứa các câu lệnh Java thông thường **miễn không đọc hoặc dùng đối tượng `this` đang xây dựng trái quy tắc**:

```java
class OrderBase {
    OrderBase(String id, long amount) {
        System.out.printf("Nhận %s: %d%n", id, amount);
    }
}

public class Order extends OrderBase {
    private static final long MAX_AMOUNT = 1_000_000;

    public Order(String rawId, long amount) {
        String id = java.util.Objects.requireNonNull(rawId, "id").strip();
        if (id.isBlank()) {
            throw new IllegalArgumentException("ID rỗng");
        }
        if (amount < 0 || amount > MAX_AMOUNT) {
            throw new IllegalArgumentException("Số tiền ngoài phạm vi");
        }
        super(id, amount);
    }

    public static void main(String[] args) {
        new Order("  OD-7  ", 250_000);
    }
}
```

Kết quả:

```text
Nhận OD-7: 250000
```

Các lệnh `Objects.requireNonNull`, `String.strip`, kiểm tra tham số và truy cập hằng `static` đều không yêu cầu tham chiếu đối tượng `Order` đang được khởi tạo.

### 4.2. Không được đọc, gọi phương thức hoặc làm lộ `this` quá sớm

Đoạn dưới là **ví dụ cố tình sai**, nhằm chỉ ra những truy cập không hợp lệ trong early construction context:

```java
class Base {
    Base() {}
}

class Invalid extends Base {
    int count;

    Invalid(int value) {
        System.out.println(count); // SAI: đọc instance field
        count++;                    // SAI: đọc rồi tăng instance field
        this.toString();            // SAI: gọi phương thức trên this
        System.out.println(this);   // SAI: đưa this ra bên ngoài
        super();
    }
}
```

Tương tự, `super.toString()`, `super.someField`, lời gọi phương thức instance không ghi qualifier và method reference như `this::doWork` đều bị cấm ở giai đoạn này.

**Nguyên tắc thiết kế:** prologue có thể kiểm tra và chuẩn bị đầu vào bằng các đối tượng độc lập, biến cục bộ và thao tác `static`; không được dùng đối tượng đang khởi tạo như thể nó đã hoàn tất constructor cha.

### 4.3. Ngoại lệ quan trọng: được **gán trực tiếp** vào instance field chưa có initializer

Java 24 cho phép **simple assignment** vào field của chính lớp đang xây dựng **nếu field khai báo không có initializer**; ví dụ:

```java
class Base {
    Base() {}
}

class Valid extends Base {
    private final int capacity;

    Valid(int input) {
        if (input <= 0) {
            throw new IllegalArgumentException("capacity phải > 0");
        }
        this.capacity = input; // HỢP LỆ: ghi một lần vào blank final field
        super();
    }
}
```

Đây là ngoại lệ có kiểm soát đối với việc dùng `this`: `this.capacity` xuất hiện **ở vế trái của phép gán đơn giản `=`**. Không được suy rộng thành quyền đọc hoặc gọi phương thức trên `this`.

Các tình huống sau **không hợp lệ trong prologue**:

```java
class Invalid extends Base {
    int count = 10;   // Field đã có initializer
    int total;

    Invalid(int input) {
        count = input;             // SAI: field đã khai báo initializer
        total += input;            // SAI: phép gán kép phải đọc giá trị cũ
        total++;                   // SAI: tăng đòi hỏi đọc giá trị cũ
        Runnable r = () -> {
            total = 5;            // SAI: gán trong lambda ở early context
        };
        super();
    }
}
```

Ví dụ cố tình sai này có nhiều lỗi độc lập. Với `final` field, quy tắc *definite assignment* vẫn áp dụng: mọi đường đi kết thúc constructor bình thường phải gán hợp lệ đúng cách, không được gán trùng.

### 4.4. `super(...)`/`this(...)` phải ở mức trực tiếp của thân constructor

Mỗi constructor chứa **tối đa một** lời gọi constructor tường minh. Không thể đặt hai lời gọi trong hai nhánh `if`:

```java
class Invalid extends Base {
    Invalid(boolean flag) {
        if (flag) {
            super(); // SAI: không được nằm trong nhánh if
        } else {
            super(); // SAI
        }
    }
}
```

Muốn chọn phương án khởi tạo theo điều kiện, hãy **tính đối số trước** rồi gọi **một** constructor, hoặc tổ chức các constructor overload phù hợp. Cũng không được dùng `return;` để kết thúc constructor ngay trong prologue; có thể dùng `throw` khi dữ liệu không hợp lệ. Các ràng buộc về truy cập, khả năng đi tới lời gọi constructor và exception vẫn được kiểm tra như thông thường.

## 5. Khởi tạo field trước khi constructor cha gọi phương thức bị override

Đây là một động cơ thiết kế quan trọng của JEP 492. Trong Java, nếu constructor cha gọi một phương thức có thể bị ghi đè, cơ chế **dynamic dispatch** có thể dẫn vào phương thức của lớp con khi field của lớp con vẫn đang mang giá trị mặc định.

### 5.1. Trước đây: field có thể bị quan sát ở giá trị mặc định

```java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent");
    }
}

class LegacyChild extends Parent {
    private final int priority;

    LegacyChild(int priority) {
        super();
        this.priority = priority;
    }

    @Override
    void report() {
        System.out.println("priority=" + priority);
    }
}
```

Khi chạy `new LegacyChild(7)`, constructor `Parent` gọi phương thức `report()` của `LegacyChild` **trước** phép gán vào `priority`, dẫn đến:

```text
priority=0
```

Đây là hành vi Java vẫn còn tồn tại: Java không tự vô hiệu dynamic dispatch trong quá trình xây dựng đối tượng.

### 5.2. Với Flexible Constructor Bodies: gán field sớm

```java
class Parent {
    Parent() {
        report();
    }

    void report() {
        System.out.println("Parent");
    }
}

public class ReadyChild extends Parent {
    private final int priority;

    ReadyChild(int priority) {
        if (priority < 1) {
            throw new IllegalArgumentException("priority phải >= 1");
        }
        this.priority = priority; // Gán trước constructor cha
        super();
    }

    @Override
    void report() {
        System.out.println("priority=" + priority);
    }

    public static void main(String[] args) {
        new ReadyChild(7);
    }
}
```

Kết quả:

```text
priority=7
```

Tính năng cho phép đưa phép gán vào prologue để field đã có giá trị trước khi `Parent()` gọi `report()`. Khi tạo chương trình thực tế, **vẫn nên tránh gọi phương thức có thể bị override trong constructor cha** nếu có thể, vì các field khác của lớp con có thể chưa hoàn tất khởi tạo. Gán sớm một field không phải bảo đảm an toàn cho toàn bộ đối tượng, nhất là khi có nhiều lớp kế thừa hoặc instance initializers.

### Thứ tự khởi tạo cần ghi nhớ

Với constructor con gọi `super(...)`, quá trình khởi tạo có thể được hiểu ở mức khái quát như sau:

1. Bộ nhớ cấp phát cho đối tượng; mọi instance field nhận giá trị mặc định của kiểu.
2. **Prologue của constructor con** chạy trước.
3. Lời gọi `super(...)` xử lý constructor cha.
4. Các instance field initializers và instance initialization blocks của lớp con chạy theo thứ tự khai báo.
5. **Epilogue của constructor con** chạy.

Điều này giải thích tại sao chỉ nên gán sớm vào field **không có initializer**, và tại sao không thể mặc định mọi thành phần của đối tượng đã sẵn sàng khi `super(...)` chưa chạy. Với chuỗi `this(...)`, có thể có thêm bước ủy quyền constructor trước khi tới constructor cha.

## 6. `this(...)`: kiểm tra trước khi ủy quyền sang constructor khác

Flexible Constructor Bodies cũng áp dụng khi gọi `this(...)`. Thực tế phổ biến là constructor phụ kiểm tra dữ liệu rồi ủy quyền đến constructor chính (*constructor chaining*).

Ví dụ **record** với constructor phụ:

```java
public record Rectangle(int width, int height) {
    public Rectangle(int side) {
        if (side <= 0) {
            throw new IllegalArgumentException("Cạnh phải > 0");
        }
        this(side, side); // Constructor chính của record
    }

    public static void main(String[] args) {
        Rectangle square = new Rectangle(4);
        System.out.println(square.width() * square.height());
    }
}
```

Kết quả:

```text
16
```

Record **không thể dùng `super(...)` trong constructor của nó**; constructor không phải canonical phải ủy quyền đến canonical constructor bằng `this(...)` theo quy tắc của record. JEP 492 cho phép đặt các bước xử lý hợp lệ trước lời gọi `this(...)` này.

Một constructor phụ của lớp thông thường cũng có thể làm tương tự:

```java
class Range {
    private final int start;
    private final int end;

    Range(int start, int end) {
        if (end < start) {
            throw new IllegalArgumentException("end < start");
        }
        this.start = start;
        this.end = end;
    }

    Range(int end) {
        if (end < 0) {
            throw new IllegalArgumentException("end âm");
        }
        int start = 0;
        this(start, end);
    }
}
```

Chú ý: chuỗi `this(...)` không được tự gọi lặp lại thành vòng đệ quy giữa các constructor. Khi dùng constructor chaining, giữ logic xác thực và khởi tạo nhất quán ở constructor đích.

## 7. Chạy và kiểm thử với đúng phiên bản JDK

### 7.1. JDK 24: phải bật preview

Kiểm tra công cụ:

```bash
java --version
javac --version
```

Hai lệnh cần cho thấy phiên bản **24** khi bạn muốn tái hiện chính xác JEP 492. Với tệp `PositiveBigInteger.java` ở mục 2, có hai cách chạy:

**Chạy trực tiếp từ nguồn:**

```bash
java --enable-preview --source 24 PositiveBigInteger.java
```

**Biên dịch tường minh rồi chạy:**

```bash
javac --enable-preview --release 24 PositiveBigInteger.java
java --enable-preview PositiveBigInteger
```

`--enable-preview` bật cú pháp preview. Khi biên dịch tường minh, `--release 24` ràng buộc mức ngôn ngữ/API của Java 24; khi chạy từ tệp nguồn, `--source 24` chỉ rõ mức nguồn. Trình biên dịch và JVM của **JDK 24** là lựa chọn đúng cho các thao tác này; không nên giả định mã classfile được biên dịch bằng preview của Java 24 sẽ chạy nguyên trạng trên JVM phiên bản khác.

### 7.2. Java 25+: cú pháp đã chính thức

Với **JDK 25 trở lên**, cùng mã nguồn sử dụng Flexible Constructor Bodies có thể chạy mà **không cần** `--enable-preview`:

```bash
java PositiveBigInteger.java
```

Hoặc:

```bash
javac PositiveBigInteger.java
java PositiveBigInteger
```

Điều này chỉ áp dụng cho phần cú pháp Flexible Constructor Bodies đã chuẩn hóa. Nếu chương trình đồng thời sử dụng một **tính năng preview khác** của JDK đang chạy, vẫn cần cấu hình preview riêng cho tính năng đó.

### 7.3. Các kiểm thử nên thực hiện

| Trường hợp | Đầu vào/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Hợp lệ | `new PositiveBigInteger(42)` | Tạo đối tượng chứa 42 |
| Dữ liệu lỗi | `new PositiveBigInteger(0)` | Ném `IllegalArgumentException` trong prologue |
| Field được gán trước `super()` | `new ReadyChild(7)` | In `priority=7` |
| Record hợp lệ | `new Rectangle(4)` | Kích thước 4×4 |
| Record không hợp lệ | `new Rectangle(-1)` | Ném `IllegalArgumentException` trước `this(...)` |
| Thiếu preview ở JDK 24 | Biên dịch nguồn có prologue bằng `javac` bình thường | Lỗi biên dịch về cú pháp cần preview |
| JDK 25+ | Biên dịch cùng mã, không bật preview | Hợp lệ với cú pháp đã chuẩn hóa |

Trong dự án, các điều kiện quan trọng như xác thực tham số và thứ tự khởi tạo nên được khẳng định bằng **unit test**. Không dựa duy nhất vào việc chương trình demo in ra kết quả mong đợi.

## 8. Những nhầm lẫn thường gặp

### “Có thể dùng mọi thành viên của `this` trước `super(...)`”

**Không.** Chỉ có quyền gán trực tiếp vào field phù hợp theo quy tắc đặc biệt; đọc field, tăng biến, gọi instance method, truyền `this` vào nơi khác vẫn bị cấm trong early construction context.

### “Chỉ cần viết câu lệnh trong constructor là nó tự chạy trước constructor cha”

**Không.** Nếu không viết lời gọi tường minh, `super()` ngầm vẫn nằm ở đầu. Muốn có prologue, viết phần xử lý rồi **`super();` hoặc `this(...);` tường minh** theo cấu trúc hợp lệ.

### “Có thể gọi `super(...)` trong `if/else` hoặc nhiều lần”

**Không.** Ngữ pháp cho phép tối đa một lời gọi constructor tường minh, ở mức trực tiếp trong thân constructor. Điều kiện nên được giải quyết ở phần tính toán đối số hoặc bằng constructor overload.

### “Từ Java 25 vẫn phải bật `--enable-preview` cho JEP 492”

**Không.** JEP 492 mô tả **preview trên Java 24**; tính năng đã được chuẩn hóa thành **JEP 513 trên Java 25**. Hãy dùng hướng dẫn của đúng phiên bản JDK đang build/run.

### “Gán field trước `super()` là cách chữa triệt để rủi ro gọi overridable method trong constructor”

**Không.** Kỹ thuật này chỉ giúp **những field đã gán** sẵn sàng đúng thời điểm. Các field khác và các bước khởi tạo của lớp con vẫn có thể chưa chạy. Thiết kế tránh gọi overridable method trong constructor cha vẫn thường dễ kiểm soát hơn.

## 9. Bài tập tự luyện

1. **Xác thực sớm:** viết lớp `PositiveDistance` kế thừa `BigInteger`, nhận số `long`, từ chối số âm trước `super(Long.toString(value))`. Chạy một trường hợp hợp lệ và một trường hợp không hợp lệ.
2. **Phân biệt prologue/epilogue:** viết lớp con của lớp `Parent` có constructor in ra thông điệp. Cho lớp con in `"A"` trước `super()` và `"C"` sau `super()`, còn cha in `"B"`. Dự đoán thứ tự in.
3. **Đọc so với gán field:** thử biên dịch ví dụ có `this.capacity = value;` trước `super()` và thay bằng `this.capacity++;`. Giải thích tại sao chỉ một cách hợp lệ.
4. **Constructor chaining:** viết `record Point(int x, int y)` cùng constructor phụ `Point(int value)`; xác thực `value >= 0` rồi gọi `this(value, value)`.
5. **Nâng cấp:** trên JDK 24 chạy các ví dụ bằng cờ preview; trên JDK 25+ biên dịch lại nguồn mà không bật preview. Đối chiếu thông báo lỗi và output.

**Kết quả gợi ý:** bài 2 in lần lượt `A`, `B`, `C`; bài 3 `++` phải đọc giá trị cũ trong early construction context nên bị cấm; bài 4 constructor phụ của record có thể đặt kiểm tra trước `this(...)` trên JDK 24 preview hoặc JDK 25+ chuẩn.

## 10. Tài liệu tham khảo chính thức

- [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): mục đích và phạm vi của phiên bản preview Java 24.
- [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): ví dụ prologue/epilogue, early construction context, khởi tạo field trước `super(...)`, record.
- [Oracle JDK 24 — Đặc tả JLS cho Flexible Constructor Bodies (Third Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): quy tắc cú pháp, phân giải tên, truy cập `this`, definite assignment, kiểm tra lỗi biên dịch.
- [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513): chính thức hóa trong Java 25.
- [Oracle JDK 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): xác nhận JEP 513 đã trở thành tính năng chuẩn.
- [Oracle JDK 26 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): cách diễn giải các quy tắc vẫn áp dụng trong JDK mới.

**Ghi nhớ:** JEP 492 là tên của *preview lần 3 ở Java 24*; điều có giá trị lâu dài là **cơ chế prologue trước `super(...)`/`this(...)`, giới hạn early construction context và khả năng gán sớm field phù hợp**, hiện đã là ngôn ngữ Java chuẩn từ JDK 25.
