# Gán trường trong early construction context và các giới hạn truy cập `this`

> **Bối cảnh phiên bản — cập nhật 29/11/2026:** *Flexible Constructor Bodies* xuất hiện trong **Java 24** dưới dạng **preview lần ba** ([JEP 492](https://openjdk.org/jeps/492)). Từ **Java 25**, tính năng đã **chính thức** theo [JEP 513](https://openjdk.org/jeps/513), tiếp tục có trong các JDK mới hơn. Các ví dụ chính của bài dùng **JDK 25 LTS trở lên**, không cần `--enable-preview`. Java 24 không LTS chỉ được nhắc đến để hiểu lịch sử cú pháp, tránh áp dụng nhầm hướng dẫn preview vào dự án hiện nay.

## 1. Vấn đề mà Flexible Constructor Bodies giải quyết

Trước khi tính năng này hoàn thiện, một constructor có lời gọi tường minh `super(...)` hoặc `this(...)` phải đặt lời gọi ấy ở đầu thân constructor. Điều này làm hai việc khó thực hiện:

- **Kiểm tra hoặc chuẩn hóa tham số trước khi gọi constructor của lớp cha.** Nếu dữ liệu sai, ta có thể muốn từ chối sớm, trước khi lớp cha khởi tạo tài nguyên hoặc thực hiện tác động phụ.
- **Gán một số trường của lớp con trước khi constructor lớp cha chạy.** Trường hợp lớp cha gọi phương thức bị lớp con override đặc biệt dễ bộc lộ các trường còn mang giá trị mặc định. Đây vốn là kiểu thiết kế cần thận trọng, nhưng việc gán sớm có thể giảm một số rủi ro trong mã hiện hữu.

Từ Java 25, constructor có thể viết:

```java
class Parent {
    Parent(int size) { }
}

class Child extends Parent {
    final int size;

    Child(int input) {
        if (input <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        int normalized = Math.min(input, 100);
        this.size = normalized;   // gán đơn hợp lệ cho trường chưa có initializer
        super(normalized);        // gọi constructor cha sau phần chuẩn bị
    }
}
```

Trong ví dụ, `this.size = normalized;` là một **ngoại lệ có điều kiện** đối với quy tắc hạn chế `this` trong thời gian khởi tạo sớm. Điều này **không có nghĩa** toàn bộ đối tượng đã sẵn sàng để đọc trường hoặc gọi phương thức instance trước `super(...)`.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định **prologue**, **explicit constructor invocation**, **epilogue** và **early construction context**.
2. Viết đúng phép gán vào trường instance trong early construction context, bao gồm trường `final` chưa có initializer.
3. Phân biệt **gán đơn `=`** với đọc trường, phép gán kết hợp, toán tử `++`, lời gọi instance method và tham chiếu `this`/`super`.
4. Hiểu thứ tự chạy constructor lớp cha, field initializers và thân constructor lớp con để kiểm tra hành vi thực tế.
5. Chọn cú pháp, cấu hình biên dịch và kiểm thử phù hợp trên JDK hiện hành.

## 2. Vị trí của early construction context

Ví dụ với lời gọi `super(...)` tường minh:

```java
Child(int input) {
    int checked = Math.max(1, input);  // prologue
    this.size = checked;              // prologue
    super(checked);                    // explicit constructor invocation
    System.out.println(this.size);    // epilogue
}
```

Theo **Java Language Specification (JLS) §8.8.7**, *early construction context* bao gồm:

- Các câu lệnh **trước** lời gọi constructor tường minh `super(...)` hoặc `this(...)`, gọi là **prologue**.
- Các biểu thức **nằm trong danh sách đối số** của chính lời gọi `super(...)` hoặc `this(...)`.

Sau lời gọi constructor là **epilogue**. Trong epilogue, các quy tắc truy cập instance thông thường được áp dụng, với điều kiện vẫn tuân thủ visibility, definite assignment và các quy tắc Java khác.

| Phần | Ví dụ | Điều được phép |
|---|---|---|
| Prologue | `int x = input * 2;`, `if (...) throw ...;` | Kiểm tra, tính toán, khai báo biến local, gọi phương thức `static` hoặc phương thức trên đối tượng **khác** đã có; một số phép **gán trực tiếp** cho trường của lớp đang xây dựng. |
| Đối số `super(...)` / `this(...)` | `super(x);` | Dùng tham số, local và biểu thức phù hợp; vẫn bị hạn chế truy cập current instance. |
| Epilogue | `System.out.println(this.size);` | Có thể đọc trường, gọi phương thức instance và sử dụng `this` theo các quy tắc Java thông thường. |

Nếu constructor **không** viết tường minh `super(...)`/`this(...)`, compiler thêm `super();` ngầm ở đầu (trừ những trường hợp đặc biệt như `Object`); khi đó các câu lệnh người dùng viết thuộc epilogue. Không thể viết một prologue có ý nghĩa rồi bỏ luôn lời gọi `super(...)` và hy vọng compiler tự chèn lời gọi ở cuối prologue.

Thân constructor có **tối đa một** lời gọi constructor tường minh, và lời gọi đó nằm trực tiếp ở cấp thân constructor theo grammar, không ở trong `if`, `for` hoặc `try`. Không có cú pháp `return` để kết thúc sớm một constructor đang chạy bình thường; để từ chối đối số trong prologue, có thể `throw` ngoại lệ.

## 3. Gán trường hợp lệ trước `super(...)`: điều kiện chính xác

Quy tắc quan trọng trong **JLS 25 §6.5.6.1, §8.8.7 và §15.8.3**: có thể gán bằng **simple assignment** `=` cho một **instance field được khai báo trong chính lớp có constructor đang chạy**, với các điều kiện:

1. Khai báo trường **không có initializer**, ví dụ `int count;` hoặc `final String code;`, thay vì `int count = 0;`.
2. Biểu thức gán không nằm trong **lambda** hay phần khai báo của **inner class** nằm trong early construction context của lớp đó.
3. Đây là phép **gán**, không phải phép **đọc giá trị cũ**: `count = newValue;` có thể hợp lệ; `count++`, `count += 1`, `int n = count;` thì không.
4. Mọi quy tắc Java thông thường vẫn áp dụng, đặc biệt với trường `final`: phải được gán đúng trên các đường chạy cần thiết, không bị gán lại trái quy tắc *definite assignment*.

Hai cách viết có thể hợp lệ:

```java
class Valid extends Object {
    final int id;
    String name;

    Valid(int input, String rawName) {
        int checked = Math.max(1, input);
        this.id = checked;                // OK
        name = rawName.strip();           // OK: gán trường của chính Valid
        super();
    }
}
```

Viết `this.id = ...` **không đồng nghĩa được phép đọc hay truyền đối tượng `this`**: tại đây `this` chỉ đóng vai trò bộ định danh trường trong phép gán được đặc tả cho phép. Cả dạng có `this.` và dạng không có `this.` đều phải thỏa các điều kiện trên.

### Trường `final` và trường có initializer

| Khai báo trường trong lớp hiện tại | Trong prologue | Giải thích |
|---|---|---|
| `final int id;` | `this.id = value;` **có thể hợp lệ** | Là *blank final* và gán bằng `=`; compiler vẫn kiểm tra mỗi đường thực thi. |
| `int id;` | `id = value;` **có thể hợp lệ** | Không có field initializer, dùng gán đơn. |
| `int id = 7;` | `id = value;` **không hợp lệ ở đây** | Quy tắc gán sớm loại trừ trường **đã khai báo initializer**, dù trường không `final`. |
| `final int id = 7;` | `this.id = value;` **không hợp lệ** | Trường đã có initializer và cũng không được gán lại như blank final. |
| Trường `inherited` từ lớp cha | `parentCount = 3;` **không hợp lệ** | Không thể đọc/gán trường của lớp cha theo ngoại lệ dành riêng cho trường khai báo trong lớp hiện tại. |

Nếu trường đã có initializer (ví dụ `int retryCount = 1;`), chỉ nên điều chỉnh nó **sau** `super(...)`, hoặc thay đổi thiết kế khởi tạo để không cần gán sớm. Không nên bỏ initializer tùy tiện: thứ tự khởi tạo và invariant của lớp có thể thay đổi.

## 4. Các kiểu truy cập `this` vẫn bị cấm trong prologue

**Hạn chế cốt lõi:** trước khi thực thi xong lời gọi `super(...)`/`this(...)`, phần thân constructor **không được quan sát hoặc làm lộ current instance** thông qua các thao tác bị JLS cấm. Dấu `this` tường minh không phải điều kiện duy nhất: truy cập instance ngầm cũng có thể bị cấm.

Ví dụ minh họa lỗi biên dịch, **không ghép các dòng này vào ví dụ chạy đúng**:

```java
class Invalid extends Object {
    int value;

    Invalid(int input) {
        this.value = input;          // OK: phép gán đơn
        // int old = this.value;     // LỖI: đọc trường trước super()
        // int old2 = value;         // LỖI: đọc trường ngầm
        // this.value++;            // LỖI: vừa đọc vừa ghi
        // value += 1;               // LỖI: phép gán kết hợp đọc giá trị cũ
        // System.out.println(this);// LỖI: làm lộ this
        // log();                    // LỖI: gọi instance method ngầm
        // this.log();               // LỖI: gọi instance method tường minh
        // Runnable r = this::log;   // LỖI: method reference gắn với this
        super();
    }

    void log() { System.out.println(value); }
}
```

Những giới hạn cụ thể:

- **Đọc instance field** của lớp hiện tại hoặc lớp cha đều không được, kể cả đã có dòng `this.value = input;` ngay trước đó.
- **Gọi instance method** như `validate()`, `this.validate()`, `hashCode()`, `toString()`, hay method reference `this::validate` đều không được. Nếu hàm kiểm tra không cần trạng thái instance, có thể viết thành **static helper** hoặc thao tác trên tham số.
- **Dùng current `this` làm giá trị** để `System.out.println(this)`, truyền cho callback, đăng ký sự kiện, đồng bộ `synchronized (this)`... đều không hợp lệ.
- **Tham chiếu `super` để đọc trường/gọi method** như `super.value`, `super.hashCode()`, `super::toString` đều không hợp lệ. Ngoại lệ ở đây là cú pháp **lời gọi constructor** `super(...)`.
- **Khởi tạo inner class cần enclosing instance là current object** như `new Inner()` trong constructor của lớp chứa `Inner` cũng bị hạn chế. Một đối tượng khác được truyền vào như tham số có thể được thao tác theo các quy tắc Java thường, vì đó không phải current instance.

### Lambda và inner class không phải cách lách kiểm tra

Quy tắc cấm gán sớm trong biểu thức thuộc lambda/inner class là một phần của JLS; **đừng hoãn phép gán `this.field` vào callback để vượt giới hạn**.

```java
class InvalidLambda {
    int value;

    InvalidLambda(int input) {
        // Runnable r = () -> { this.value = input; }; // LỖI trong early context
        this.value = input;                            // OK nếu gán trực tiếp
        super();
    }
}
```

Một lambda **không bắt giữ current instance**, chỉ tính toán với tham số hoặc biến local phù hợp quy tắc capture, có thể được tạo ở prologue. Ví dụ `java.util.function.IntUnaryOperator op = x -> x * 2;` là phép toán độc lập với `this`. Việc gọi static method hoặc method của **đối tượng tham số** cũng được phép nếu không vô tình làm lộ current instance.

## 5. Thứ tự khởi tạo: vì sao gán sớm có ý nghĩa?

Với đường khởi tạo dùng `super(...)` tường minh, thứ tự khái quát:

```text
new Child(...)
    ↓
Các instance field bắt đầu bằng giá trị mặc định (0, false, null...)
    ↓
Chạy prologue của Child, gồm các phép gán trường hợp lệ
    ↓
Chạy constructor của Parent (và chuỗi lớp cha của Parent)
    ↓
Chạy field initializers / instance initializer blocks của Child
    ↓
Chạy epilogue của Child
    ↓
Trả về đối tượng Child đã xây dựng
```

Thứ tự đầy đủ khi có nhiều mức kế thừa và lời gọi `this(...)` phức tạp hơn, nhưng **chỉ khi parent constructor đã chạy xong** thì mới đến các field/instance initializers thông thường của child. Vì vậy, field có initializer không thể được dùng để thay cho việc gán sớm trước `super(...)`.

### Ví dụ có thể chạy: gán field trước khi parent gọi method bị override

Tạo tệp **`EarlyFieldDemo.java`**:

```java
class Parent {
    Parent() {
        report(); // ví dụ minh họa tình huống gọi method override từ constructor cha
    }

    void report() { }
}

class Child extends Parent {
    final int id;                // blank final, không có initializer

    Child(int rawId) {
        if (rawId <= 0) {
            throw new IllegalArgumentException("id must be positive");
        }
        this.id = rawId;         // gán sớm
        super();                // constructor cha mới gọi report()
    }

    @Override
    void report() {
        System.out.println("Parent observes child id = " + id);
    }
}

public class EarlyFieldDemo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Biên dịch và chạy từ terminal có **JDK 25 LTS trở lên**:

```bash
java -version
javac --release 25 EarlyFieldDemo.java
java EarlyFieldDemo
```

Kết quả:

```text
Parent observes child id = 42
```

Nếu constructor `Child` để `super();` chạy trước và chỉ gán `id = rawId;` sau đó, `Parent.report()` có thể thấy **`0`** — giá trị mặc định của `int` — trước khi trường `id` được gán. Đây là lý do Java cho phép gán một trường của child trước `super(...)`.

> **Giới hạn thiết kế:** constructor của lớp cha **không nên gọi phương thức có thể override** nếu không có nhu cầu kiểm soát chặt hợp đồng lớp con. Dù `id` đã được gán sớm, các trường khác có initializer hoặc các phần trạng thái chưa được khởi tạo vẫn có thể chưa sẵn sàng. Tính năng này hữu ích khi duy trì hierarchy hiện có, **không loại bỏ** mọi rủi ro khi `this` thoát ra trong quá trình khởi tạo.

## 6. Mẫu thực tế: kiểm tra đầu vào và gán `final` trước lớp cha

Giả sử lớp cha nhận một nhãn để ghi nhận sự kiện khởi tạo. Lớp con muốn chắc chắn dữ liệu hợp lệ trước khi constructor cha bắt đầu.

Tạo tệp **`OrderDemo.java`**:

```java
import java.util.Objects;

class AuditBase {
    AuditBase(String category) {
        System.out.println("Create audit entry for " + category);
    }
}

class Order extends AuditBase {
    final String code;
    final int quantity;

    Order(String rawCode, int rawQuantity) {
        String normalized = Objects.requireNonNull(rawCode, "code").strip();
        if (normalized.isEmpty() || rawQuantity <= 0) {
            throw new IllegalArgumentException("Invalid order data");
        }

        this.code = normalized;     // ghi blank final trong early context
        this.quantity = rawQuantity;
        super("order");             // chỉ chạy sau khi kiểm tra và gán hợp lệ
    }

    @Override
    public String toString() {
        return code + " x " + quantity;
    }
}

public class OrderDemo {
    public static void main(String[] args) {
        System.out.println(new Order("  A01  ", 3));
    }
}
```

Chạy:

```bash
javac --release 25 OrderDemo.java
java OrderDemo
```

Kết quả dự kiến:

```text
Create audit entry for order
A01 x 3
```

Ở đầu vào không hợp lệ, `Order` ném ngoại lệ **trước khi gọi constructor `AuditBase`**. Đây là khác biệt hữu ích với cách kiểm tra **sau** `super(...)`: công việc của lớp cha không diễn ra trên dữ liệu đã bị phát hiện sai.

Lưu ý: một ngoại lệ có thể chấm dứt khởi tạo, nên mã gọi constructor vẫn cần xử lý lỗi theo ứng dụng. Không đặt I/O, giao dịch hay tác động phụ không cần thiết trong prologue; ưu tiên validation thuần và tính toán đơn giản để tránh trạng thái dang dở.

## 7. `this(...)`, record và những trường hợp giới hạn

### Gọi constructor khác trong cùng lớp

Prologue cũng có thể đứng trước `this(...)`, nhưng cần nhớ `this(...)` **ủy quyền** cho constructor cùng lớp, nơi các trường thường đã được gán. Tốt nhất dùng prologue để chuẩn hóa tham số, **không gán trước một blank final mà constructor được gọi cũng sẽ gán**:

```java
class UserKey {
    final String value;

    UserKey(String raw) {
        String normalized = java.util.Objects.requireNonNull(raw).strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("empty key");
        }
        this(normalized, true);
    }

    UserKey(String normalized, boolean trusted) {
        this.value = normalized;
    }
}
```

Việc có prologue **không cho phép gọi `this(...)` và `super(...)` trong cùng constructor**, cũng không cho phép gọi `this(...)` theo vòng lặp đệ quy. Lời gọi constructor vẫn phải xuất hiện đúng vị trí theo ngữ pháp Java.

### Record

Với record, **canonical constructor** (kể cả dạng compact) tuân theo quy tắc riêng và **không gọi `super(...)` tường minh**. Tuy nhiên, **noncanonical constructor** có thể thực hiện việc kiểm tra/tính toán rồi dùng `this(...)` để gọi canonical constructor:

```java
record Point(int x, int y) {
    Point(String csv) {
        String[] parts = csv.split(",");
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected x,y");
        }
        int px = Integer.parseInt(parts[0].strip());
        int py = Integer.parseInt(parts[1].strip());
        this(px, py);
    }
}
```

Đây là ví dụ dùng **prologue để chuẩn hóa đối số**, không phải để gán trực tiếp các trường record. Record component fields được khởi tạo theo canonical constructor và không được tự ý gán trong compact canonical constructor.

## 8. Bảng đối chiếu trường hợp đúng/sai

Giả sử trong lớp `Child` có `int value;` không khai báo initializer, đang ở **trước `super();`**:

| Biểu thức | Hợp lệ? | Giải thích |
|---|---|---|
| `this.value = input;` | **Có** | Simple assignment cho trường của lớp hiện tại, không có field initializer. |
| `value = Math.max(0, input);` | **Có** | Gán qua tên trường không có `this.`; vế phải chỉ dùng tham số và static method. |
| `int tmp = input + 1;` | **Có** | Khởi tạo biến local, không đụng trạng thái current instance. |
| `if (input < 0) throw ...;` | **Có** | Kiểm tra tham số, có thể chặn constructor cha chạy. |
| `int old = value;` | **Không** | Đọc trường instance. |
| `this.value++;` / `value += 1;` | **Không** | Đọc giá trị cũ trước khi ghi. |
| `this.validate();` / `validate();` | **Không** | Gọi instance method trên current instance. |
| `System.out.println(this);` | **Không** | Truyền current instance khi chưa được xây dựng đầy đủ. |
| `super.toString();` / `super.someField = 1;` | **Không** | Truy cập instance lớp cha bằng `super` trước lời gọi constructor. |
| `this.initialized = true;` nếu trường khai báo `boolean initialized = false;` | **Không** | Trường có initializer; không thuộc ngoại lệ gán sớm. |
| `Runnable r = () -> this.value = input;` | **Không** | Phép gán bị lồng trong lambda ở early construction context. |
| `OtherValidator.check(input);` | **Có nếu là static** | Không sử dụng instance đang được xây dựng. |

Hãy nhớ: **compile được không có nghĩa là thiết kế khởi tạo an toàn trong mọi trường hợp**. Nếu vế phải của phép gán gọi code có tác động phụ hoặc phụ thuộc đối tượng bên ngoài, vẫn cần xem xét exceptions, concurrency và invariants.

## 9. Hướng dẫn nâng cấp và kiểm thử trên JDK mới

| Môi trường | Trạng thái | Cách biên dịch | Lưu ý |
|---|---|---|---|
| **JDK 24** | **JEP 492 — Third Preview** | Khi phải thử đúng JDK 24: `javac --enable-preview --release 24 ...`, chạy `java --enable-preview ...`. | Chỉ phù hợp kiểm thử tương thích lịch sử hoặc mục tiêu có lý do; không sử dụng cú pháp preview như một baseline production lâu dài. |
| **JDK 25 LTS** | **JEP 513 — Final** | `javac --release 25 ...`, chạy `java ...`. | Cú pháp chính thức; phù hợp cho bài học và việc đánh giá ứng dụng mới nếu dependency và bản vá hỗ trợ. |
| **JDK 26, 27** | Tính năng tiếp tục là **chính thức** | Có thể dùng `--release 25` khi cần target Java 25, hoặc chọn target tương ứng với runtime đã cam kết. | Luôn kiểm thử trên runtime thực tế và đọc release notes khi nâng cấp JDK. |
| **Java 21 LTS** | **Chưa có** Flexible Constructor Bodies | Không thể biên dịch cú pháp prologue trước `super(...)` bằng `--release 21`. | Đưa validation sang helper/static factory, hoặc thiết kế lại constructor theo cú pháp Java 21. |

Với ứng dụng có kế thừa, nên thực hiện các kiểm tra sau:

1. **Biên dịch bằng đúng JDK đích**; xác minh `java -version`, `javac -version` và `--release`. Đừng bật preview vô điều kiện trên JDK 25+.
2. **Kiểm tra cả đầu vào hợp lệ và không hợp lệ:** quan sát constructor cha có chạy hay không khi validation thất bại.
3. **Kiểm tra mọi nhánh gán blank final:** compiler thực hiện definite assignment, nhưng các nhánh nghiệp vụ vẫn cần test đúng giá trị.
4. **Rà soát constructor của lớp cha:** có gọi method override, đăng ký callback hay công bố `this` quá sớm không; việc gán một trường sớm không bảo vệ toàn bộ đối tượng.
5. **Đo lường và kiểm thử nâng cấp thực tế:** thay đổi JDK có thể ảnh hưởng framework, reflection, serialization hoặc instrumentation; tính năng ngôn ngữ này độc lập với cải tiến virtual threads, AOT hay thuật toán mật mã hậu lượng tử của Java 24.

### Câu hỏi tự kiểm tra

1. Vì sao `this.id = id;` có thể hợp lệ trong prologue, nhưng `System.out.println(this.id);` lại không hợp lệ?
2. Vì sao `int retries = 0;` ở cấp trường khiến `retries = input;` trong prologue bị cấm, dù `retries` không phải `final`?
3. Khi constructor cha gọi một phương thức bị override, khác biệt giữa gán `id` **trước** và **sau** `super();` là gì?
4. Khi dùng `this(...)` để ủy quyền, vì sao việc cùng gán một `blank final` ở cả hai constructor có thể gây lỗi?
5. Một thư viện còn hỗ trợ Java 21 có nên đưa cú pháp prologue trước `super(...)` vào mã phát hành cho Java 21 không? Nêu cách thay thế.

## 10. Nguồn chính thức để kiểm chứng

- [Oracle — Flexible Constructor Bodies, Java 25](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): mô tả prologue/epilogue, early construction context, ví dụ gán trường trước `super(...)`, trường hợp inner class và record.
- [Java Language Specification 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): vị trí constructor invocation, phạm vi early context và hạn chế cú pháp.
- [Java Language Specification 25 — §6.5.6.1 Simple Expression Names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5.6.1): phép gán đơn, trường không có initializer, hạn chế lambda/inner class và trường kế thừa.
- [Java Language Specification 25 — §15.8.3 `this`](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.8.3): giới hạn dùng `this` trong early construction context và ngoại lệ dành cho gán trường được phép.
- [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513): bản **chính thức từ Java 25**, nền tảng cho mã mới.
- [Oracle — Flexible Constructor Bodies, Java 26](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): xác nhận tính năng tiếp tục áp dụng trên JDK mới.
- [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): bối cảnh lịch sử của **Java 24**, không dùng làm hợp đồng preview hiện hành.
- [Oracle — Java SE Support Roadmap](https://www.oracle.com/java/technologies/java-se-support-roadmap.html): kiểm tra vòng đời hỗ trợ JDK khi chọn runtime.

**Ghi nhớ:** Early construction context cho phép **kiểm tra, tính toán và một ngoại lệ gán đơn có giới hạn** trước `super(...)` hoặc `this(...)`. Với trường thuộc chính lớp, **không có field initializer**, có thể dùng `this.field = ...`; nhưng **không được đọc field, gọi instance method hay làm lộ `this`** khi đối tượng còn chưa khởi tạo xong. Từ **Java 25**, đây là cú pháp chính thức có thể dùng không cần preview trên JDK còn được bảo trì.
