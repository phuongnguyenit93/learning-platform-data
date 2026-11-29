# Chia constructor thành prologue, lời gọi `super` hoặc `this` và epilogue

> **Phạm vi — Thân constructor linh hoạt, Java 24.** JEP 492 (*Flexible Constructor Bodies, Third Preview*) cho phép chạy các câu lệnh trong constructor trước `super(...)` hoặc `this(...)`. Khả năng này đã **được chuẩn hóa trong Java 25 (JEP 513)** và tiếp tục có giá trị khi dùng JDK hiện hành. Ví dụ Java 24 bên dưới nhằm kiểm tra tương thích với phiên bản preview; với dự án mới, nên dùng JDK còn nhận cập nhật bảo mật, chẳng hạn dòng **Java 25 LTS**, thay vì giữ JDK 24 non-LTS đã qua vòng hỗ trợ thông thường.

## 1. Vì sao cần tách thân constructor?

Trước khi Flexible Constructor Bodies xuất hiện, lời gọi tường minh đến constructor cha `super(...)` hoặc constructor cùng lớp `this(...)` phải đứng đầu thân constructor. Việc **kiểm tra dữ liệu** hoặc **chuẩn hóa tham số** trước khi gọi cha thường phải chuyển sang hàm `static` hoặc viết vào biểu thức truyền tham số, khiến luồng xử lý khó đọc.

Ví dụ trước đây:

```java
class Parent {
    Parent(String code) {
        System.out.println("Parent nhận " + code);
    }
}

class Child extends Parent {
    Child(String code) {
        super(normalize(code)); // Phải dồn xử lý vào hàm gọi trong đối số.
    }

    private static String normalize(String code) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Mã không được rỗng");
        }
        return code.trim().toUpperCase(java.util.Locale.ROOT);
    }
}
```

Từ **Java 25**, có thể đặt xử lý ngay trong constructor; trên **JDK 24** cần bật preview:

```java
class Parent {
    Parent(String code) {
        System.out.println("Parent nhận " + code);
    }
}

class Child extends Parent {
    Child(String code) {
        // PROLOGUE: sử dụng tham số và biến cục bộ trước khi gọi cha.
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Mã không được rỗng");
        }
        String normalized = code.trim().toUpperCase(java.util.Locale.ROOT);

        // CONSTRUCTOR INVOCATION: gọi cha với dữ liệu đã hợp lệ.
        super(normalized);

        // EPILOGUE: xử lý sau khi constructor cha hoàn tất.
        System.out.println("Child đã tạo cho " + normalized);
    }
}
```

Điểm mới nằm ở **vị trí cho phép đặt câu lệnh**, không phải thay đổi ý nghĩa của `super` hoặc `this`. Cả hai vẫn khởi tạo **cùng một đối tượng đang được xây dựng** theo quy tắc Java.

## 2. Ba phần của constructor: prologue → invocation → epilogue

Theo Java Language Specification từ Java 25, khi một constructor chứa lời gọi constructor tường minh, thân constructor có cấu trúc khái niệm:

```java
Constructor(Parameters parameters) {
    // 1. PROLOGUE: không nhất thiết phải có
    // kiểm tra dữ liệu, chuẩn bị tham số, gán trực tiếp field hợp lệ

    super(arguments); // hoặc this(arguments), một trong hai

    // 3. EPILOGUE: không nhất thiết phải có
    // có thể truy cập trạng thái instance theo quy tắc thông thường
}
```

Trong thực tế, các thành phần có thể hiểu như sau:

| Phần | Khi nào chạy? | Được dùng để làm gì? | Giới hạn chính |
| --- | --- | --- | --- |
| **Prologue** | Trước lời gọi tường minh `super(...)` hoặc `this(...)` | Validate tham số, tính giá trị, khai báo biến cục bộ, gán **trực tiếp** một số instance field chưa có initializer | Thuộc *early construction context*: không được đọc/sử dụng đối tượng đang xây dựng như một instance hoàn chỉnh |
| **`super(...)`** | Sau prologue, trước epilogue | Gọi constructor của **lớp cha trực tiếp** | Phải là lời gọi constructor hợp lệ, không đặt tùy ý trong `if`, `try` hay vòng lặp |
| **`this(...)`** | Thay thế `super(...)` trong constructor muốn ủy quyền | Gọi một constructor khác **cùng lớp** | Tránh chu kỳ ủy quyền; việc khởi tạo instance initializer không được lặp lại |
| **Epilogue** | Khi lời gọi constructor đích và các công đoạn khởi tạo liên quan hoàn tất | Hoàn thiện trạng thái, kiểm tra hậu điều kiện, xử lý phụ thuộc vào instance | Vẫn chịu các quy tắc thông thường của Java như definite assignment, exception và `final` |

Lưu ý về trường hợp **không viết lời gọi tường minh**:

```java
class RecordCounter {
    RecordCounter() {
        System.out.println("Nội dung constructor");
    }
}
```

Java vẫn **chèn ngầm `super();` ở đầu** (ngoại trừ constructor của `Object`). Vì vậy toàn bộ phần người lập trình viết ở đây được xem là **epilogue**, không có prologue. Muốn thật sự chạy câu lệnh **trước khi khởi tạo superclass**, phải viết rõ một lời gọi `super(...)` sau những câu lệnh đó.

### Sơ đồ hai đường thực thi

```mermaid
flowchart TD
    A["Bắt đầu tạo đối tượng, field có giá trị mặc định"] --> B["Prologue của constructor hiện tại"]
    B --> C{"Lời gọi constructor?"}
    C -->|"super(...)"| D["Thực thi constructor lớp cha"]
    D --> E["Chạy instance field initializers / initializer blocks của lớp hiện tại"]
    E --> F["Epilogue của constructor hiện tại"]
    C -->|"this(...)"| G["Thực thi constructor khác cùng lớp"]
    G --> H["Epilogue của constructor đang ủy quyền"]
    F --> I["Hoàn tất khởi tạo hoặc báo lỗi"]
    H --> I
```

Nếu constructor **có** lời gọi `this(...)`, phần khởi tạo superclass và instance initializers được thực hiện thông qua chuỗi constructor đích; **không chạy lại instance initializers cho từng constructor ủy quyền**.

## 3. Ví dụ đầy đủ: thứ tự khởi tạo và thời điểm `super` gọi override

Lưu tệp `ConstructorPhases.java`:

```java
class Base {
    Base() {
        System.out.println("2. Base constructor");
        describe(); // Có thể gọi override của lớp con.
    }

    void describe() {
        System.out.println("Base.describe()");
    }
}

final class Child extends Base {
    private final int id; // Blank final: chưa có initializer.
    private String phase = initPhase();

    Child(int raw) {
        // PROLOGUE
        int validated = requirePositive(raw);
        id = validated; // Gán field trực tiếp được phép trong prologue.

        // INVOCATION
        super();

        // EPILOGUE
        System.out.println("4. Child epilogue: id=" + id + ", phase=" + phase);
    }

    private static int requirePositive(int value) {
        System.out.println("1. Kiểm tra id");
        if (value <= 0) {
            throw new IllegalArgumentException("id phải dương");
        }
        return value;
    }

    private static String initPhase() {
        System.out.println("3. Khởi tạo instance field");
        return "ready";
    }

    @Override
    void describe() {
        System.out.println("   Base gọi override: id=" + id + ", phase=" + phase);
    }
}

public class ConstructorPhases {
    public static void main(String[] args) {
        new Child(7);
    }
}
```

**Trên JDK 24 — JEP 492 là preview:**

```sh
javac --enable-preview --release 24 ConstructorPhases.java
java --enable-preview ConstructorPhases
```

**Trên JDK 25 trở lên — JEP 513 đã final:**

```sh
# Nếu javac và java đều là JDK 25
javac --release 25 ConstructorPhases.java
java ConstructorPhases
```

Kết quả dự kiến:

```text
1. Kiểm tra id
2. Base constructor
   Base gọi override: id=7, phase=null
3. Khởi tạo instance field
4. Child epilogue: id=7, phase=ready
```

Đọc kết quả theo đúng thứ tự:

1. Prologue của `Child` tính toán và gán `id = 7`.
2. `super()` chạy constructor `Base`, có thể gọi phương thức `describe()` đã bị override.
3. Vì `id` đã gán trong prologue nên override quan sát được giá trị **7**; `phase` vẫn là **`null`** do field initializer của `Child` **chưa chạy**.
4. Sau khi constructor `Base` kết thúc, `Child` mới chạy initializer `phase = initPhase()`, rồi epilogue.

**Ý nghĩa thiết kế:** gán field cần thiết trước `super(...)` có thể hạn chế việc superclass vô tình nhìn thấy giá trị mặc định của field đó. Tuy nhiên, **không có nghĩa đối tượng đã được khởi tạo hoàn toàn** tại thời điểm `super` chạy. Trên nguyên tắc, constructor của superclass vẫn nên **tránh gọi các phương thức có thể bị override**; đây là một rủi ro thiết kế OOP có thật dù dùng Flexible Constructor Bodies.

## 4. Early construction context: những gì được và không được làm

**Early construction context** bao gồm **các câu lệnh prologue và biểu thức đối số** của `super(...)`/`this(...)`. Java không cho phép mã ở đây **đọc hoặc sử dụng instance chưa khởi tạo xong**, nhưng có một ngoại lệ có kiểm soát dành cho việc **gán trực tiếp field**.

| Trong prologue | Ví dụ | Hợp lệ? |
| --- | --- | --- |
| Đọc tham số, biến cục bộ | `String clean = raw.trim();` | Có, nếu `raw` hợp lệ |
| Validate và `throw` | `if (n < 0) throw new IllegalArgumentException();` | Có |
| Dùng hàm `static` | `int safe = Math.toIntExact(value);` | Có |
| Tính/khởi tạo giá trị độc lập | `List<String> copy = List.copyOf(input);` | Có |
| Gán trực tiếp instance field **chưa có initializer** | `field = safe;`, hoặc `this.field = safe;` | Có, là ngoại lệ cho *simple assignment* |
| Đọc instance field | `int x = field;` | **Không** |
| Đọc/ghi kiểu kết hợp | `field++;`, `field += 2;` | **Không**: cần đọc giá trị cũ |
| Gọi instance method của chính object | `checkState();` hoặc `this.checkState();` | **Không** |
| Dùng `this` như một giá trị | `System.out.println(this);` | **Không** |
| Đọc thành viên instance của cha | `super.value`, `super.method()` | **Không** |
| Tạo inner class gắn với `this` chưa hoàn chỉnh | `new InnerClass();` | **Không**, khi cần enclosing instance hiện tại |

Nhận định dễ nhầm: **`this.field = value;` có thể hợp lệ** dù `this` thông thường bị cấm trong prologue, bởi đặc tả dành ngoại lệ rất hẹp cho **bên trái phép gán đơn `=` vào field hợp lệ**. Điều đó **không cho phép** gọi `this.method()`, đọc `this.field`, truyền `this` ra ngoài hoặc gán field từ lambda/inner class trong early context.

Ví dụ **sai** (không biên dịch, chỉ để học quy tắc):

```java
class Invalid extends Base {
    private int count;

    Invalid(int input) {
        count = input;          // Hợp lệ: gán trực tiếp.
        System.out.println(count); // SAI: đọc instance field trước super().
        count++;                // SAI: đọc rồi ghi, không phải simple assignment.
        describe();             // SAI: gọi instance method của object này.
        super();
    }
}
```

Sửa bằng cách **đọc/ghi các biến cục bộ trước**, rồi chỉ gán field trong phạm vi được phép:

```java
class Valid extends Base {
    private int count;

    Valid(int input) {
        int checked = Math.max(0, input);
        count = checked; // Chỉ ghi field; không đọc giá trị cũ.
        super();
        System.out.println(count); // Sau super(), có thể đọc instance.
    }
}
```

### Lưu ý quan trọng về field initializer

Đừng xem prologue như nơi ghi đè một field **đã có initializer** trong khai báo:

```java
class InvalidField extends Base {
    private int count = 10;

    InvalidField(int input) {
        count = input; // SAI trong prologue: field đã có initializer.
        super();
    }
}
```

Theo quy tắc kiểm tra ngữ cảnh khởi tạo sớm, field được phép gán trong prologue phải **không có initializer tại chỗ khai báo**. Không nên chuyển logic khởi tạo phức tạp bằng cách gán một field có initializer trước `super` rồi kỳ vọng một thứ tự ghi đè tùy ý.

Với **blank `final` field**, việc gán trong prologue hợp lệ nếu tuân thủ *definite assignment* và mỗi đường đi khởi tạo gán hợp lệ đúng số lần. Không được đọc blank `final` trước khi nó được gán.

## 5. `super(...)`: chuẩn hóa dữ liệu trước khi tạo superclass

Một ứng dụng có thể dùng constructor cha để nhận thông tin đã được kiểm tra. Nhờ prologue, mã validate diễn ra **trước khi superclass constructor chạy**:

```java
import java.math.BigInteger;

public final class PositiveInteger extends BigInteger {
    public PositiveInteger(long value) {
        // PROLOGUE
        if (value <= 0) {
            throw new IllegalArgumentException("value phải > 0");
        }
        String decimal = Long.toString(value);

        // CALL
        super(decimal);

        // EPILOGUE
        System.out.println("PositiveInteger đã tạo: " + this);
    }
}
```

Đoạn trên minh họa khác biệt giữa **validation dữ liệu đầu vào** và **validation trạng thái sau khởi tạo**. Nếu tham số không hợp lệ, prologue ném exception và `super(decimal)` **không chạy**. Nếu `super(decimal)` ném exception, epilogue cũng **không chạy**.

Một số điểm cần tránh nhầm:

- Không thể đặt `super(...)` trong hai nhánh `if` để chọn hai constructor cha khác nhau theo kiểu câu lệnh. **Hãy tính toán tham số hoặc loại dữ liệu trong prologue, rồi thực hiện đúng một lời gọi `super(...)` ở vị trí hợp lệ.**
- Không thể gọi `super(...)` hai lần trong một constructor.
- Không thể dùng `return` trong **prologue** để bỏ qua lời gọi constructor. Trong constructor, `return;` **không có giá trị** chỉ hợp lệ ở **epilogue**; `return expression;` luôn bị cấm.
- Nếu không gọi `super` hoặc `this` tường minh, Java đưa vào lời gọi `super()` ngầm ở đầu. Do đó validate trong constructor bình thường **không diễn ra trước superclass** nếu bạn không viết lời gọi tường minh.

Ví dụ **không hợp lệ**:

```java
class Bad extends Base {
    Bad(boolean flag) {
        if (flag) {
            super(); // Sai: lời gọi constructor không nằm ở cấp thân constructor.
        } else {
            super(); // Sai tương tự.
        }
    }
}
```

Cách viết hợp lệ là kiểm tra `flag` trước, sau đó gọi `super()` **một lần ngoài các nhánh**.

## 6. `this(...)`: prologue trước khi ủy quyền constructor cùng lớp

Đôi khi class có nhiều constructor để đáp ứng các dạng đầu vào. Flexible Constructor Bodies cho phép **kiểm tra và tính toán trước khi ủy quyền** cho một constructor chính.

```java
public final class PortNumber {
    private final int value;

    public PortNumber(String raw) {
        // PROLOGUE: xác thực ngay tại overload nhận String.
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Thiếu cổng");
        }
        String normalized = raw.trim();
        int parsed = Integer.parseInt(normalized);

        // INVOCATION: ủy quyền sang constructor nhận int.
        this(parsed);

        // EPILOGUE: value đã được khởi tạo bởi constructor đích.
        System.out.println("Đã đọc cổng từ chuỗi: " + normalized);
    }

    public PortNumber(int value) {
        // Không có explicit invocation: implicit super() xảy ra đầu tiên.
        if (value < 1 || value > 65535) {
            throw new IllegalArgumentException("Cổng ngoài miền 1..65535");
        }
        this.value = value;
    }

    public int value() {
        return value;
    }

    public static void main(String[] args) {
        System.out.println(new PortNumber(" 8080 ").value());
    }
}
```

Kết quả:

```text
Đã đọc cổng từ chuỗi: 8080
8080
```

**Đường thực thi của `new PortNumber(" 8080 ")`:**

1. Prologue của constructor `String` xác thực, tạo `normalized` và `parsed`.
2. `this(parsed)` chuyển việc khởi tạo sang constructor `int`, cũng trên **cùng đối tượng**.
3. Constructor `int` gọi ngầm `super()`, thực hiện khởi tạo cần thiết và gán `value`.
4. Constructor `int` kết thúc, rồi epilogue của constructor `String` in thông báo.

Mẫu này giúp tránh nhiều lớp helper `static` chỉ tồn tại vì ràng buộc cũ. Dù vậy, cần có **một đường ủy quyền kết thúc tại constructor gọi `super(...)`** (tường minh hoặc ngầm); không tạo chu kỳ `this()` giữa các constructor.

### Vì sao không nên gán blank `final` trước `this(...)`?

Giả sử constructor được ủy quyền cũng gán field `final` của lớp. Nếu constructor gọi `this(...)` lại gán field đó trong prologue, sẽ vi phạm quy tắc **definite assignment**: field `final` không được gán hai lần trên cùng đường tạo đối tượng. Vì vậy, khi dùng `this(...)`, **ưu tiên tính toán vào biến cục bộ trước rồi truyền tham số**, để constructor đích quản lý trạng thái.

## 7. Phân biệt thứ tự chạy khi dùng `super` và `this`

Bảng dưới phản ánh quy tắc thực thi theo JLS §12.5:

| Bước | Có `super(...)` | Có `this(...)` |
| --- | --- | --- |
| 1 | Gán tham số của constructor hiện tại | Gán tham số của constructor hiện tại |
| 2 | Chạy **prologue** (nếu có) | Chạy **prologue** (nếu có) |
| 3 | Đánh giá đối số và chạy constructor superclass | Đánh giá đối số và chạy constructor cùng lớp được ủy quyền |
| 4 | Khi superclass hoàn tất: chạy **instance field initializers** và **instance initializer blocks** của lớp hiện tại | Constructor đích thực hiện chuỗi khởi tạo; **không chạy lại** initializer của lớp chỉ vì quay về constructor ủy quyền |
| 5 | Chạy **epilogue** của constructor hiện tại | Chạy **epilogue** sau khi `this(...)` trả về |

Nếu một bước ném exception, các bước sau **không mặc định tiếp tục**. Không có cơ chế tự chuyển sang constructor overload khác khi prologue hoặc constructor đích thất bại.

**Phân biệt với static initialization:** lớp có static initializer/static fields được khởi tạo theo quy tắc class initialization riêng trước khi thao tác tạo object phù hợp diễn ra; *prologue/epilogue* ở đây chỉ là các phần của **constructor instance**.

## 8. Cờ Java 24 preview và cú pháp final từ Java 25

| Phiên bản | JEP | Trạng thái tính năng | Điều kiện build/run |
| --- | --- | --- | --- |
| Java 22 | JEP 447, *Statements before super(...)* | Preview lần đầu | Chỉ dùng preview tương ứng của JDK 22 |
| Java 23 | JEP 482, *Flexible Constructor Bodies* | Preview lần 2 | Chỉ dùng preview tương ứng của JDK 23 |
| **Java 24** | **JEP 492**, *Third Preview* | **Preview lần 3** | `javac --enable-preview --release 24` và `java --enable-preview` nếu chạy class dùng preview |
| **Java 25** | **JEP 513** | **Final**, trở thành phần chính thức của Java SE | Không cần `--enable-preview` chỉ vì Flexible Constructor Bodies |
| Java 26 trở lên | Cú pháp đã ổn định theo JEP 513 | Có thể tiếp tục sử dụng với JDK còn hỗ trợ | Biên dịch và kiểm thử theo phiên bản JDK đích |

### Chạy trên JDK 24 để tái hiện preview

```sh
java --version
javac --version

javac --enable-preview --release 24 ConstructorPhases.java
java --enable-preview ConstructorPhases
```

Nếu bỏ `--enable-preview` khi **biên dịch** bằng `javac` 24, compiler không cho phép câu lệnh trước `super(...)`/ `this(...)`. Trong trường hợp tạo class phụ thuộc preview, chạy trên **JDK 24** cũng cần `--enable-preview`.

### Chạy trên JDK 25 hoặc JDK hiện hành

```sh
# Minh họa khi cả javac và java đang là JDK 25
java --version
javac --version

javac --release 25 ConstructorPhases.java
java ConstructorPhases
```

**Không cần `--enable-preview` chỉ để dùng prologue/epilogue.** Nếu trong cùng mã nguồn còn sử dụng **tính năng khác vẫn ở trạng thái preview** (chẳng hạn primitive patterns ở Java 25), thì vẫn phải cấu hình preview cho **tính năng đó** theo JDK đích.

Các class được biên dịch bằng preview của **JDK 24** có thể mang class-file version **68.65535**; không mang nguyên binary preview đó sang JDK 25 rồi mong cờ preview làm nó chạy. Cách đúng là **biên dịch lại mã nguồn** trên bản JDK mục tiêu, chạy test và loại bỏ flag preview khi hết cần.

## 9. Mẫu thiết kế nên dùng và những rủi ro cần nhớ

### Khi nên dùng prologue

- Xác thực tham số trước khi lớp cha nhận chúng, giúp lỗi xuất hiện đúng nơi xảy ra.
- Chuẩn hóa dữ liệu, tính tham số trung gian có tên rõ ràng và tránh biểu thức `super(veryLongExpression(...))`.
- Gán một số **blank instance fields** bắt buộc phải có giá trị trước khi superclass constructor chạy, trong tình huống đã hiểu rõ vòng đời khởi tạo.
- Với `this(...)`, chuẩn bị biến cục bộ rồi ủy quyền vào constructor chính để giảm logic trùng lặp.

### Những điều prologue không giải quyết thay bạn

- **Superclass gọi overridden method trong constructor:** Java vẫn dispatch theo kiểu động. Field chưa được khởi tạo có thể có giá trị mặc định; prologue chỉ giúp những field được gán đúng sớm.
- **Thoát `this`:** không được phát tán object chưa hoàn chỉnh, đăng ký callback, gọi instance method hay đưa `this` cho thread trong early construction context.
- **Quản lý exception:** lỗi validate được ném trước superclass constructor là hữu ích, nhưng cần thông báo lỗi rõ ràng; tránh side effect ngoài object mà sau đó không thể rollback.
- **Quy tắc `final`:** `final` có definite-assignment; không thể tự gán lại trong nhiều constructor trên cùng đường thực thi.
- **Không lạm dụng side effect trong prologue:** ưu tiên phép kiểm tra và tính toán thuần túy, để dễ đọc, tái sử dụng và viết test.
- **Tương thích Java cũ:** dùng syntax prologue trước explicit invocation sẽ không được `javac --release 21` hỗ trợ, kể cả khi compiler hiện tại mới hơn.

Ở góc nhìn phát triển trên JDK mới, Flexible Constructor Bodies là **tính năng ngôn ngữ đã chuẩn hóa**, khác với những cơ chế phụ thuộc phiên bản như AOT, cấu hình virtual threads hoặc mật mã/provider. Việc lựa chọn JDK vẫn cần xét bản vá, nhà cung cấp và kiểm thử thực tế; **không cần giữ nguyên JDK 24 chỉ để dùng cú pháp constructor linh hoạt**.

## 10. Kiểm thử khi thêm prologue vào constructor

Các trường hợp nên kiểm tra khi refactor:

| Ca kiểm thử | Đầu vào/thao tác | Kết quả cần xác nhận |
| --- | --- | --- |
| Validate trước superclass | `new Child(-1)` | Ném `IllegalArgumentException`, constructor cha không được gọi |
| Đường khởi tạo thành công | `new Child(7)` | Đúng thứ tự prologue → `super` → field initializer → epilogue |
| Override được gọi sớm | Base constructor gọi `describe()` | Blank field đã gán trong prologue có giá trị đúng; field khác chưa init vẫn có thể mặc định |
| Constructor delegation | `new PortNumber(" 8080 ")` | Chỉ constructor đích gán `final value`; epilogue constructor gọi `this` chạy sau |
| Sai miền dữ liệu | `new PortNumber("99999")` | Lỗi validate từ constructor `int`; epilogue của `String` không chạy |
| Exception trong prologue | `new PortNumber("abc")` | Lỗi parse xảy ra trước `this(parsed)` |
| Code không hợp lệ | Đọc field/đặt `super` trong `if` | Compiler từ chối |
| Migration từ Java 24 | Clean build bằng JDK 25+ | Không cần preview cho Flexible Constructor Bodies, kết quả logic giữ nguyên |

**Gợi ý kiểm thử tốt hơn việc chỉ đọc log:** xây lớp cha test có một counter ở constructor, hoặc sử dụng dependency được truyền qua constructor để kiểm tra thứ tự gọi và việc không gọi superclass khi prologue thất bại. Nếu test với class ghi log/trạng thái global, reset giữa các ca để tránh phụ thuộc thứ tự test.

## 11. Câu hỏi tự đánh giá

**Câu 1.** Constructor dưới đây có thể chạy trên Java 25 không?

```java
class Example extends Base {
    Example(String code) {
        String checked = java.util.Objects.requireNonNull(code);
        super();
        System.out.println(checked);
    }
}
```

Có, với giả định `Base` có constructor không tham số truy cập được. `checked` là biến cục bộ được khai báo trong prologue và dùng lại hợp lệ trong epilogue.

**Câu 2.** Tại sao đoạn sau bị từ chối?

```java
class Example extends Base {
    int status;

    Example() {
        System.out.println(status);
        super();
    }
}
```

Vì mã đọc **instance field của object chưa hoàn tất quá trình khởi tạo** trong early construction context. Có thể chuyển lệnh in xuống epilogue hoặc in một biến cục bộ tính trước `super()`.

**Câu 3.** Nếu constructor A gọi `this(...)` tới constructor B, B gọi `super(...)`, thì instance field initializers của A/B có chạy hai lần không?

Không. Cả A và B là constructor của **cùng lớp**; các instance initializers được thực hiện **một lần** trong quá trình khởi tạo, sau khi chuỗi gọi superclass thích hợp hoàn tất.

## Nguồn tham khảo chính thức

- [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — mục tiêu và phạm vi bản Java 24.
- [Oracle Java 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html) — early construction context, initializer và ví dụ `super(...)`.
- [Java SE 24 — JLS preview cho Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html) — đặc tả các hạn chế và thứ tự thực thi.
- [Oracle Java 24 — Language Changes by Release](https://docs.oracle.com/en/java/javase/24/language/java-language-changes-release.html) — xác nhận JEP 492 là preview lần 3.
- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) — tính năng final trong Java 25.
- [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html) — hướng dẫn cú pháp đã chính thức.
- [Java SE 25 JLS §8.8.7 — Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7) — prologue, explicit constructor invocation, epilogue và quy tắc truy cập.
- [Java SE 25 JLS §12.5 — Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5) — quy tắc khởi tạo object và thứ tự thực thi.
- [Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác minh tính năng thành final.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html) — chọn JDK còn cập nhật khi dùng trong sản phẩm.
