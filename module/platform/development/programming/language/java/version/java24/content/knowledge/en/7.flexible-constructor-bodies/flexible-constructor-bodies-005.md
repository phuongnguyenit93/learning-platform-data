# Ủy quyền constructor bằng `this(...)` và quy tắc definite assignment

> **Chương:** Thân constructor linh hoạt  
> **Module:** `JAVA_VERSION_JAVA24` — tìm hiểu các khả năng Java 24 có giá trị khi phát triển trên JDK mới, lựa chọn tính năng chuẩn, đánh giá tương thích và nâng cấp có kiểm thử.  
> **Cập nhật:** 29/11/2026. `Flexible Constructor Bodies` là **Third Preview** ở Java 24 ([JEP 492](https://openjdk.org/jeps/492)) nhưng **đã trở thành tính năng ngôn ngữ chính thức từ Java 25** ([JEP 513](https://openjdk.org/jeps/513)). Bài này dùng quy tắc đã chuẩn hóa trong Java 25–27; các bước dành riêng cho Java 24 chỉ phục vụ kiểm thử hay di chuyển mã đang phụ thuộc preview, không phải hướng dẫn khởi tạo dự án mới trên JDK đã cũ.

## 1. Bài toán: kiểm tra dữ liệu trước khi ủy quyền cho constructor khác

Một class thường có nhiều constructor, nhưng nên tập trung việc thiết lập trạng thái vào một đường khởi tạo nhất quán. Constructor nhận dữ liệu đầu vào tiện lợi có thể **ủy quyền** sang constructor nhận dữ liệu đã chuẩn hóa bằng cú pháp `this(...)`.

Với Java 21 hoặc các bản trước khi tính năng flexible constructor bodies được chuẩn hóa, một lời gọi tường minh `this(...)` hoặc `super(...)` phải đứng đầu thân constructor. Vì vậy, xử lý tham số trước khi gọi `this(...)` thường phải đưa vào biểu thức đối số hoặc phương thức `static` hỗ trợ:

```java
// Cách viết vẫn hợp lệ, kể cả khi cần hỗ trợ JDK cũ:
final class LegacyStyle {
    private final String code;
    private final int retries;

    LegacyStyle(String raw) {
        this(normalize(raw), 3);
    }

    LegacyStyle(String normalized, int retries) {
        this.code = normalized;
        this.retries = retries;
    }

    private static String normalize(String value) {
        String cleaned = java.util.Objects.requireNonNull(value).strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("code trống");
        }
        return cleaned;
    }
}
```

Từ **Java 25**, phần *prologue* của constructor có thể chứa các câu lệnh dùng để tính toán, kiểm tra dữ liệu hoặc chuẩn bị biến cục bộ **trước** lời gọi `this(...)`:

```java
// Java 25+ — chuẩn, không cần --enable-preview
final class ModernStyle {
    private final String code;
    private final int retries;

    ModernStyle(String raw) {
        String cleaned = java.util.Objects.requireNonNull(raw).strip();
        if (cleaned.isEmpty()) {
            throw new IllegalArgumentException("code trống");
        }
        this(cleaned, 3);
    }

    ModernStyle(String code, int retries) {
        if (retries < 0) {
            throw new IllegalArgumentException("retries âm");
        }
        this.code = code;
        this.retries = retries;
    }
}
```

Khả năng này giảm nhu cầu tạo hàm phụ chỉ để tính toán đối số, cho phép đưa điều kiện xác thực ngay gần nơi sử dụng và giữ cho constructor đích chịu trách nhiệm gán các trường của đối tượng.

**Giới hạn cốt lõi:** Những câu lệnh trước `this(...)` chưa được phép sử dụng **đối tượng đang khởi tạo** như một đối tượng đã hoàn chỉnh. Có thể dùng tham số, biến cục bộ, hằng và phương thức tĩnh; không được gọi phương thức instance, đọc trạng thái instance hoặc chuyển `this` đi nơi khác.

## 2. Cấu trúc prologue → `this(...)` → epilogue

Theo Java Language Specification (JLS) mục **8.8.7**, một thân constructor có lời gọi tường minh được chia thành:

```text
Constructor {
    // PROLOGUE: 0 hoặc nhiều câu lệnh trước lời gọi constructor

    this(args...);  // hoặc super(args...), tối đa một lời gọi tường minh

    // EPILOGUE: 0 hoặc nhiều câu lệnh sau lời gọi
}
```

| Thành phần | Vai trò | Điều kiện quan trọng |
|---|---|---|
| **Prologue** | Kiểm tra input, tính giá trị trung gian, gán biến cục bộ, có thể ném exception. | Thuộc *early construction context*; bị hạn chế truy cập instance đang tạo. |
| **`this(args...)`** (*alternate constructor invocation*) | Gọi một constructor khác **cùng class** trên đúng đối tượng đang khởi tạo. | Các đối số phải được tính từ dữ liệu hợp lệ; không được tạo chuỗi ủy quyền vòng. |
| **`super(args...)`** (*superclass constructor invocation*) | Gọi constructor của superclass trực tiếp. | Không được đồng thời gọi `this(...)` và `super(...)` trong cùng thân constructor. |
| **Epilogue** | Chạy sau khi constructor được gọi hoàn tất; có thể dùng `this` và các trường đã khởi tạo. | Vẫn tuân thủ quy tắc definite assignment và đặc biệt là giới hạn gán lại trường `final`. |

Nếu thân constructor **không có lời gọi `this(...)` hoặc `super(...)` tường minh**, Java vẫn chèn lời gọi `super()` ngầm định ở đầu luồng khởi tạo (trừ ngữ cảnh đặc biệt của `Object`). Trong trường hợp đó, những câu lệnh viết trong thân constructor thuộc **epilogue**; chúng không được thực thi trước constructor của superclass. Muốn làm việc trước lời gọi superclass, cần viết `super(...)` **tường minh** sau prologue.

### 2.1. Thứ tự khi có nhiều tầng ủy quyền

Xét:

```java
class Trace {
    final int value;

    Trace(String raw) {
        System.out.println("A: prologue");
        int parsed = Integer.parseInt(raw.strip());
        this(parsed);
        System.out.println("A: epilogue, value=" + value);
    }

    Trace(int value) {
        System.out.println("B: prologue");
        if (value < 0) {
            throw new IllegalArgumentException("negative");
        }
        super();
        this.value = value;
        System.out.println("B: epilogue");
    }
}
```

Khi gọi `new Trace("7")`, kết quả theo thứ tự:

```text
A: prologue
B: prologue
B: epilogue
A: epilogue, value=7
```

Luồng khởi tạo đi qua **prologue của constructor ngoài → prologue constructor được ủy quyền → `super(...)`/khởi tạo lớp cha và field initializers → epilogue constructor đích → epilogue constructor ngoài**. Chỉ constructor cuối cùng trong chuỗi `this(...)` chuyển sang superclass; không thực thi instance initializers của cùng một class lặp lại cho từng tầng ủy quyền.

Khi một prologue ném exception trước `this(...)`, việc ủy quyền không xảy ra; không có đối tượng đã khởi tạo thành công để trả về. Điều này làm xác thực input trước lúc xây dựng trạng thái trở nên tự nhiên hơn.

## 3. Definite assignment: khi nào compiler biết một biến đã có giá trị?

**Definite assignment (DA)** là phân tích luồng điều khiển khi biên dịch: trước khi đọc một biến cục bộ chưa có initializer hoặc một trường `blank final`, compiler phải chứng minh biến đó **đã được gán trên mọi đường đi có thể đến vị trí đọc**.

**Definite unassignment (DU)** là phân tích ngược lại: trước khi gán một biến `final` chưa có initializer, compiler phải chứng minh nó **chưa bị gán trên mọi đường đi tới vị trí gán đó**. DA bảo vệ khỏi đọc giá trị chưa được khởi tạo; DU bảo vệ khỏi gán trùng một biến `final`.

JLS mục **16** và **16.9** quy định cách DA/DU truyền qua prologue, danh sách đối số `this(...)`, lời gọi ủy quyền và epilogue. Quy tắc áp dụng cho cả chương trình bình thường trên Java 25+ và bản Java 24 preview (chi tiết chẩn đoán có thể khác theo compiler).

### 3.1. Biến cục bộ trong prologue phải DA trước khi làm đối số

Ví dụ biên dịch được trên Java 25+:

```java
final class Size {
    final int width;
    final int height;

    Size(String text) {
        int parsed;
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("width bắt buộc");
        }
        parsed = Integer.parseInt(text.strip());
        this(parsed, 1);
    }

    Size(int width, int height) {
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("kích thước phải dương");
        }
        this.width = width;
        this.height = height;
    }
}
```

Trước `this(parsed, 1)`, nếu không có exception thì chắc chắn đã đi qua câu lệnh `parsed = ...`. Do đó `parsed` là **definitely assigned**. Compiler không cần biết dữ liệu cụ thể của `text`; chỉ cần mọi đường điều khiển đến vị trí đọc `parsed` đều đã gán nó.

Ví dụ **không biên dịch**:

```java
// Minh họa lỗi DA, không sao chép vào file Size.java đang biên dịch:
Size(String text) {
    int parsed;
    if (text != null) {
        parsed = Integer.parseInt(text);
    }
    this(parsed, 1); // ERROR: parsed might not have been initialized
}
```

Khi `text == null`, vẫn có đường đi tới `this(parsed, 1)` mà chưa gán `parsed`. Có thể sửa bằng cách **ném exception trong nhánh thiếu dữ liệu**, hoặc gán giá trị hợp lệ trong nhánh `else`, tùy quy tắc nghiệp vụ.

### 3.2. Phân tích theo nhánh, không theo suy đoán giá trị

Compiler chấp nhận:

```java
int retries;
if (strict) {
    retries = 1;
} else {
    retries = 3;
}
this(name, retries); // DA: cả hai nhánh đều gán retries
```

Compiler từ chối nếu thay `else` thành một nhánh `if (!strict)` độc lập mà nó không chứng minh được hai điều kiện bao phủ nhau, hoặc nếu một nhánh không gán và vẫn tiếp tục đến lời gọi.

Biến cục bộ có thể được khai báo trong prologue và đọc lại trong epilogue sau `this(...)` vì phạm vi của nó kéo dài trong thân constructor, miễn là hợp lệ theo các quy tắc phạm vi và DA. Tuy nhiên, không giữ các giá trị cục bộ quá lâu nếu có thể lấy thông tin đã chuẩn hóa từ trường được constructor đích gán.

## 4. Trường `blank final` và ranh giới đặc biệt của `this(...)`

`blank final field` là trường `final` **không có initializer tại chỗ**, ví dụ:

```java
final class Identity {
    final String code; // blank final
}
```

Với một class có nhiều constructor, quy tắc cơ bản là:

1. Mỗi trường instance `blank final` phải được gán **chính xác một lần** trên mọi đường tạo đối tượng hoàn tất bình thường.
2. Trong constructor gọi `this(...)`, các trường `blank final` **khai báo trong chính class đó** phải còn **definitely unassigned sau danh sách đối số** của `this(...)`. Chúng được coi là **definitely assigned sau khi** constructor được ủy quyền hoàn tất.
3. Constructor thực sự thiết lập trạng thái gốc (cuối chuỗi `this(...)`, rồi gọi `super(...)`) phải bảo đảm tất cả trường `blank final` cần thiết được gán hợp lệ trước khi khởi tạo hoàn tất. Một khi `this(...)` đã trả về, constructor ngoài **không được gán lại** những trường đó.
4. Quy tắc trên áp dụng **tĩnh khi biên dịch**. Một chương trình “nghĩ rằng nhánh này không bao giờ chạy” vẫn bị từ chối nếu compiler không chứng minh được DA/DU theo JLS.

### 4.1. Mẫu đúng: một constructor chịu trách nhiệm thiết lập trạng thái

File `ConstructorDelegationDemo.java`, chạy trên **JDK 25+ không cần preview**:

```java
import java.util.Objects;

public final class ConstructorDelegationDemo {
    private final String name;
    private final int priority;

    public ConstructorDelegationDemo(String raw) {
        // Prologue: thao tác với parameter và local, chưa đọc instance.
        String normalized = Objects.requireNonNull(raw, "name").strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name trống");
        }
        int defaultPriority = 5;

        // Chuyển quyền thiết lập hai blank final cho constructor đích.
        this(normalized, defaultPriority);

        // Epilogue: sau khi this(...) hoàn tất, hai field đã có giá trị.
        System.out.println("Đã tạo: " + this.name);
    }

    public ConstructorDelegationDemo(String name, int priority) {
        String cleaned = Objects.requireNonNull(name, "name").strip();
        if (cleaned.isEmpty() || priority < 0 || priority > 10) {
            throw new IllegalArgumentException("Dữ liệu không hợp lệ");
        }
        // Constructor này khởi tạo blank final trên mọi đường bình thường.
        this.name = cleaned;
        this.priority = priority;
    }

    public String summary() {
        return name + " (priority=" + priority + ")";
    }

    public static void main(String[] args) {
        var demo = new ConstructorDelegationDemo("  ingestion  ");
        System.out.println(demo.summary());
    }
}
```

Kết quả:

```text
Đã tạo: ingestion
ingestion (priority=5)
```

Ở constructor một tham số, trường `name` và `priority` còn **DU** trước `this(normalized, defaultPriority)`. Constructor hai tham số gán cả hai. Sau khi gọi `this(...)` trở về, hai trường **DA** và có thể được đọc trong epilogue. Đây là mẫu nên ưu tiên khi muốn giữ *single source of truth* cho logic khởi tạo.

### 4.2. Mẫu sai: gán một `blank final` trước `this(...)`

```java
// Ví dụ cố ý sai:
class InvalidAssignment {
    final String id;

    InvalidAssignment(String input) {
        id = input.strip(); // Có thể là simple assignment hợp lệ trong early context...
        this(input, true);  // ...nhưng SAI: id không còn DU trước alternate invocation.
    }

    InvalidAssignment(String input, boolean unused) {
        this.id = input.strip();
    }
}
```

Nguyên nhân **không chỉ là “cấm mọi phép gán field trước lời gọi constructor”**. Java 25 cho phép một số phép gán đơn giản vào trường của đối tượng trong prologue, nhất là trước `super(...)`. Nhưng với **`this(...)`**, constructor đích sẽ thực hiện bước khởi tạo của **chính class đó**; JLS §16 yêu cầu `blank final` của class vẫn **definitely unassigned** khi ủy quyền. Mẫu này không đáp ứng điều kiện.

**Sửa đúng** bằng cách gán một **biến local** rồi truyền giá trị đã làm sạch:

```java
InvalidAssignment(String input) {
    String normalized = java.util.Objects.requireNonNull(input).strip();
    this(normalized, true); // id vẫn DU; constructor đích sẽ gán nó.
}
```

### 4.3. Mẫu sai: gán `blank final` thêm lần nữa sau `this(...)`

```java
// Ví dụ cố ý sai:
class AssignedTwice {
    final String id;

    AssignedTwice() {
        this("default");
        this.id = "override"; // ERROR: id đã DA sau this(...)
    }

    AssignedTwice(String id) {
        this.id = id;
    }
}
```

Đây là lỗi **definite unassignment**: trường đã được gán bởi constructor đích, nên không được gán lại. Nếu cần một giá trị khác, đưa giá trị đó vào **đối số** của `this(...)` hoặc quy tắc xử lý trong constructor đích; đừng sửa lại trường `final` ở epilogue.

### 4.4. Bảng DA/DU qua lời gọi constructor

| Thời điểm | Biến local trong prologue | `blank final` khai báo trong class |
|---|---|---|
| Bắt đầu constructor | Chưa gán nếu chưa có initializer; có thể gán trước khi đọc. | DU. |
| Ngay trước đối số `this(...)` | Phải DA nếu được đọc trong danh sách đối số. | Phải **DU sau khi tính danh sách đối số** của `this(...)`. |
| Sau khi `this(...)` hoàn tất bình thường | Giá trị local đã gán vẫn khả dụng nếu còn trong scope. | **DA** vì constructor đích đã chịu trách nhiệm khởi tạo. |
| Trong epilogue sau `this(...)` | Có thể dùng local DA. | Có thể **đọc**; không thể gán lần nữa cho `blank final`. |
| Khi dùng `super(...)` thay `this(...)` | Quy tắc DA local vẫn áp dụng. | Khác biệt: một `blank final` của class hiện tại **có thể được gán trong prologue trước `super(...)`**, miễn toàn bộ quy tắc DA/DU và initializer vẫn hợp lệ. |

Các quy tắc này còn liên quan đến instance initializer và field initializer. Một trường `final` đã có initializer, hoặc sẽ được gán trong instance initializer, không thể tùy tiện gán thêm trong prologue hay epilogue. Nếu có nhiều constructor gọi `super(...)`, mọi đường khởi tạo cần thống nhất với các initializer đó.

## 5. Khác biệt quan trọng giữa `this(...)` và `super(...)` trong early construction context

Không nên đánh đồng quy tắc “trước `super(...)` có thể gán field” với trường hợp “trước `this(...)` có thể gán `blank final`”. Bảng sau làm rõ:

| Câu lệnh đặt trước lời gọi tường minh | Trước `this(...)` | Trước `super(...)` |
|---|---|---|
| Khai báo và gán local, tính toán dựa trên parameter | **Được**, nếu đúng scope/DA. | **Được**, cùng điều kiện. |
| Kiểm tra parameter rồi `throw` | **Được**. | **Được**. |
| Gọi phương thức `static`, dùng hằng `static` | **Được**. | **Được**. |
| Đọc instance field, kể cả `field` không viết `this.` | **Không được** trong early construction context. | **Không được**. |
| Gọi instance method, `this.method()`, `super.method()` | **Không được**. | **Không được**. |
| Truyền `this` vào một hàm, sử dụng `this` làm biểu thức | **Không được**. | **Không được**. |
| Gán đơn giản vào instance field, ví dụ `this.x = value;` | Có thể hợp lệ với trường **không phải blank final**; với blank final sẽ vướng điều kiện DU của `this(...)`. | **Có thể hợp lệ** kể cả blank final trong class hiện tại; không được đọc field trước lời gọi, và vẫn phải tuân thủ DA/DU. |
| `this.x++` hoặc `this.x += 1` | **Không được** vì cần đọc giá trị trước. | **Không được** vì cần đọc giá trị trước. |
| Gọi cả `this(...)` và `super(...)` trong cùng constructor | **Không được**; mỗi constructor có tối đa một lời gọi tường minh. | **Không được** tương tự. |

### 5.1. Tại sao Java cho phép gán trước `super(...)`?

Một số superclass gọi phương thức overridable trong constructor, trong khi subclass cần cung cấp dữ liệu cho phương thức đó. Flexible constructor bodies cho phép *một số* trường của subclass được gán trước `super(...)`, giảm nguy cơ phương thức override đọc giá trị mặc định của field:

```java
class Base {
    Base() {
        onCreated(); // Demo cho cơ chế, không khuyến khích thiết kế này.
    }
    void onCreated() {}
}

class Sub extends Base {
    private final String name;

    Sub(String input) {
        String cleaned = java.util.Objects.requireNonNull(input).strip();
        this.name = cleaned; // Simple assignment vào blank final trước super().
        super();
    }

    @Override
    void onCreated() {
        System.out.println("name=" + name);
    }
}
```

**Trong thực tế**, tránh gọi phương thức overridable từ constructor của superclass nếu có thể thiết kế lại: hành vi động khi khởi tạo vẫn có rủi ro nếu override phụ thuộc các trường khác chưa có giá trị. Ví dụ này chỉ minh họa một ngoại lệ hợp lệ của ràng buộc truy cập trước `super(...)` và sự khác biệt với DA/DU khi gọi `this(...)`.

### 5.2. Một số câu lệnh bị cấm dễ nhầm

```java
// Ví dụ cố ý không biên dịch:
class ForbiddenAccess {
    private int count;

    ForbiddenAccess(String input) {
        count++;                         // SAI: phải đọc count trước khi tăng.
        System.out.println(this);        // SAI: làm lộ instance chưa khởi tạo.
        System.out.println(this.count);  // SAI: đọc instance field.
        String text = toString();        // SAI: gọi instance method.
        this(input.length());
    }

    ForbiddenAccess(int n) {
        this.count = n;
    }
}
```

Nếu muốn dùng `count`, hãy tính giá trị từ **parameter/local** rồi chuyển qua `this(n)`; chỉ đọc field sau lời gọi.

## 6. Các ràng buộc khác của ủy quyền constructor

### 6.1. Không đặt `this(...)` bên trong `if`, `try` hoặc vòng lặp

`this(...)` là một **constructor invocation đặc biệt**, không phải lời gọi method bình thường có thể đặt ở mọi vị trí:

```java
// SAI, cú pháp không hợp lệ:
Choice(boolean active) {
    if (active) {
        this(1);
    } else {
        this(0);
    }
}
```

Thay bằng tính toán local rồi ủy quyền **đúng một lần ở vị trí top-level của constructor**:

```java
Choice(boolean active) {
    int code = active ? 1 : 0;
    this(code);
}
```

Tương tự, không được gọi constructor một cách đệ quy trực tiếp hoặc gián tiếp:

```java
// SAI: recursive constructor invocation.
class Cycle {
    Cycle() { this(1); }
    Cycle(int n) { this(); }
}
```

Java phát hiện vòng gọi và từ chối khi biên dịch. Một chuỗi ủy quyền hợp lệ phải đi đến constructor thực sự gọi superclass (tường minh hoặc ngầm định).

### 6.2. Không phụ thuộc vào side effect trong prologue để giữ trạng thái đối tượng

Prologue có thể tạo giá trị cục bộ, cập nhật dữ liệu bên ngoài hoặc ném exception. Để chương trình dễ kiểm thử và an toàn:

- Ưu tiên **hàm thuần** để chuẩn hóa input, sau đó truyền giá trị cho constructor đích.
- Tránh gọi code làm lộ tham chiếu tới đối tượng chưa hoàn tất, hoặc sửa dữ liệu toàn cục không thể khôi phục nếu khởi tạo thất bại.
- Để constructor đích tái kiểm tra các bất biến mà **mọi overload** cần tuân theo, đặc biệt khi một overload được công khai và có thể bị gọi trực tiếp.
- Không diễn giải Java DA/DU như bằng chứng rằng một object đã “sẵn sàng” để tương tác với thread hoặc external system; đó chỉ là kiểm tra **gán biến khi biên dịch**, còn tính toàn vẹn trạng thái và thread-safety cần thiết kế riêng.

## 7. Record với constructor không canonical: ứng dụng `this(...)` hợp lệ

Với `record`, Java 25+ cũng cho phép đặt các câu lệnh trước `this(...)` trong **noncanonical constructor**. Một constructor record không canonical vẫn phải ủy quyền tới canonical constructor (trực tiếp hoặc qua chuỗi hợp lệ), và không được tự gán lại các component field.

```java
// File PortRange.java, Java 25+
public record PortRange(int start, int end) {
    // Compact canonical constructor: kiểm tra bất biến chung.
    public PortRange {
        if (start < 0 || end > 65535 || start > end) {
            throw new IllegalArgumentException("Dải cổng không hợp lệ");
        }
    }

    // Noncanonical constructor nhận chuỗi "start:end".
    public PortRange(String text) {
        String[] parts = java.util.Objects.requireNonNull(text).split(":", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Cần start:end");
        }

        int parsedStart = Integer.parseInt(parts[0].strip());
        int parsedEnd = Integer.parseInt(parts[1].strip());
        this(parsedStart, parsedEnd);
    }

    public static void main(String[] args) {
        System.out.println(new PortRange("8080:8090"));
    }
}
```

Kết quả:

```text
PortRange[start=8080, end=8090]
```

Luồng hợp lệ: tính toán tham số ở prologue của constructor `String` → gọi `this(parsedStart, parsedEnd)` → canonical constructor kiểm tra và khởi tạo component fields. Việc viết lại `this.start = parsedStart;` hoặc `this.end = parsedEnd;` trong noncanonical constructor sẽ vi phạm cơ chế khởi tạo record. Với Java 21 hoặc 24 nếu không muốn phụ thuộc preview, vẫn có thể viết `this(parseStart(text), parseEnd(text));` ngay đầu constructor bằng helper `static`.

## 8. Kiểm thử, biên dịch và nâng cấp theo phiên bản

### 8.1. Java 25 trở lên: dùng cú pháp đã chuẩn

Với file `ConstructorDelegationDemo.java` ở mục 4.1:

```bash
java --version
javac --version
javac --release 25 ConstructorDelegationDemo.java
java ConstructorDelegationDemo
```

Nếu dự án dùng JDK 27 và baseline Java 27, có thể thay `--release 25` bằng `--release 27`. Nếu vẫn phát hành thư viện hỗ trợ nhiều phiên bản, đặt `--release` theo **mức Java thấp nhất được hỗ trợ**; tính năng này không biên dịch với `--release 21`.

Vì JEP 513 đã chuẩn trong JDK 25, **không thêm `--enable-preview` chỉ để cho phép câu lệnh trước `this(...)`**. Nếu dự án dùng một preview **khác** trên JDK 25/26/27, phải bật cờ tương ứng cho preview đó trên đúng bản JDK.

### 8.2. Java 24: đường kiểm thử chỉ dành cho mã còn dùng Third Preview

Khi cần đối chiếu hệ thống phụ thuộc Java 24, dùng **chính JDK 24**:

```bash
javac --enable-preview --release 24 -Xlint:preview ConstructorDelegationDemo.java
java --enable-preview ConstructorDelegationDemo
```

`-Xlint:preview` giúp nhìn ra vị trí phụ thuộc preview; nó **không thay** `--enable-preview`. Java 24 là bản non-LTS đã qua chu kỳ cập nhật thông thường; phần này dành cho việc di chuyển, không khuyến nghị triển khai hệ thống mới phụ thuộc preview ở Java 24.

Không dùng `javac` của JDK 25+ với `--enable-preview --release 24` để “mở lại” preview JDK 24. Một class file biên dịch với preview có ràng buộc phiên bản; hãy **biên dịch lại nguồn trên JDK mới**, bỏ cờ preview nếu chỉ dùng Flexible Constructor Bodies và chạy kiểm thử trên runtime đích.

### 8.3. Danh sách test nên có

| Kiểm thử | Điều phải xác minh |
|---|---|
| **Input hợp lệ** | Mọi overload gọi đúng constructor đích; field đã chuẩn hóa có cùng giá trị. |
| **Input `null`, trống, sai định dạng** | Validation xảy ra trước khi thiết lập trạng thái; exception đúng loại/thông điệp cần thiết. |
| **Các đường DA** | Local được gán trong mọi nhánh đi tới đối số `this(...)`; mã không đọc giá trị chưa khởi tạo. |
| **Các đường DU** | `blank final` không gán trước `this(...)`, không gán lại sau lời gọi; mỗi đường tạo object hoàn tất có field hợp lệ. |
| **Chuỗi overload dài** | Không có vòng `this(...)`, không lặp side effect, initializer không chạy nhiều lần. |
| **Kế thừa và `super(...)`** | Bảo đảm trình tự khởi tạo lớp cha và lớp con; không dựa vào phương thức overridable trong constructor nếu tránh được. |
| **Record noncanonical** | Mọi đường gọi đến canonical constructor, giới hạn dữ liệu component được kiểm tra thống nhất. |
| **Build theo baseline** | `javac --release N` và runtime N thật tương thích; Java 24 preview đã được chuyển sang syntax/API chuẩn Java 25+. |

Không cần chạy benchmark riêng chỉ vì chuyển lời gọi `this(...)` xuống sau vài câu lệnh: mục tiêu chủ đạo là **tính rõ ràng, tính đúng và bất biến của object**, không có cam kết tăng tốc JVM. Các mảng khác của Java 24 như Stream Gatherers, Class-File API, virtual threads, AOT và mật mã hậu lượng tử cần kiểm thử riêng theo API/runtime và chính sách bảo mật.

## 9. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân điển hình | Cách giải quyết |
|---|---|---|
| Compiler báo `constructor call must be the first statement` hoặc lỗi tương tự | Đang dùng mức ngôn ngữ cũ hoặc Java 24 preview chưa bật. | Dùng JDK 25+ và `--release` phù hợp; nếu kiểm thử Java 24, bật `--enable-preview --release 24` trên đúng compiler. |
| `variable ... might not have been initialized` | Local trong prologue chưa DA trước khi dùng làm đối số của `this(...)`. | Gán ở mọi nhánh hoặc ném exception trên nhánh không thể tiếp tục. |
| `variable ... might already have been assigned` / lỗi DU | `blank final` đã gán trước `this(...)`, hoặc được gán lại trong epilogue sau `this(...)`. | Đưa dữ liệu vào local rồi truyền cho constructor đích; chỉ một nơi gán field `final`. |
| `cannot reference this before supertype constructor has been called` | Đọc field, gọi instance method, chuyển `this` đi hoặc đọc trước khi object hoàn tất khởi tạo. | Chỉ dùng parameter/local/static trong early construction context; đọc instance sau lời gọi. |
| `recursive constructor invocation` | Chuỗi `this(...)` quay trở lại chính nó. | Thiết kế một constructor đích dừng ở `super(...)`/implicit `super()`. |
| `call to this must be ...` trong nhánh `if` | `this(...)` bị đặt trong một cấu trúc điều khiển không cho phép. | Tính toán quyết định trong prologue rồi gọi `this(...)` một lần ở cấp thân constructor. |
| Không có constructor superclass phù hợp | Chuỗi ủy quyền cuối cùng cần `super()` nhưng superclass không có constructor không tham số. | Tại constructor đích, gọi `super(args...)` phù hợp. |
| Record bị lỗi khi tự gán component | Noncanonical constructor phải chuyển sang canonical constructor qua `this(...)`. | Chuyển kiểm tra và parse vào prologue, gọi `this(parsed...)` để record khởi tạo component. |
| Compile trên JDK 25+ nhưng runtime cũ không chạy | Bytecode/target release hoặc cú pháp không tương thích với JDK thấp hơn. | Chọn baseline rõ ràng, build và test trên đúng runtime hỗ trợ. |

## 10. Tự luyện với bài toán nhỏ

**Bài 1 — Đọc chương trình:** Với `ConstructorDelegationDemo`, hãy liệt kê thứ tự chạy của prologue, constructor hai tham số và epilogue; giải thích tại sao có thể đọc `this.name` sau `this(...)` nhưng không được đọc trước đó.

**Bài 2 — Tìm lỗi DA:** Trong constructor `Size(String text)`, xóa câu lệnh `throw` và chỉ gán `parsed` khi `text != null`. Giải thích vì sao compiler không thể chứng minh `parsed` đã được gán trước `this(parsed, 1)`, kể cả khi bạn “biết” input lúc chạy không null.

**Bài 3 — Tìm lỗi DU:** Cho một `blank final int port`, viết hai constructor `Port()` và `Port(int)`, trong đó `Port()` gọi `this(8080)`. Hãy thử gán `port = 443` trước và sau lời gọi trong `Port()`, rồi giải thích vì sao cả hai đều không hợp lệ theo quy tắc khi ủy quyền.

**Bài 4 — Chuyển kiểu bản cũ:** Thay các câu lệnh prologue trước `this(...)` bằng một lời gọi helper `static` đặt trực tiếp trong đối số `this(validate(raw), defaultValue)`. Kiểm chứng mã có thể biên dịch ở baseline Java thấp hơn, rồi so sánh ưu/nhược về đọc hiểu và khả năng tái sử dụng hàm validation.

**Bài 5 — Record:** Dùng `PortRange("100:200")`, `PortRange("70000:80000")`, `PortRange("5")` để quan sát đường đi qua prologue và canonical constructor. Phân biệt ngoại lệ do lỗi định dạng với ngoại lệ do bất biến của component.

## 11. Cách ứng dụng thực tế đến JDK 27

**Ưu tiên một nơi nắm quyền gán trường `final`.** Với nhiều overload, constructor nhận dữ liệu chuẩn hóa nên xác nhận các bất biến chung và thiết lập field; những constructor còn lại chỉ chuẩn bị đối số rồi gọi `this(...)`. Nếu muốn kiểm tra dữ liệu *trước khi superclass bắt đầu khởi tạo*, prologue trước `super(...)` hỗ trợ điều đó, nhưng việc gán field có ràng buộc riêng và cần tránh thiết kế constructor superclass gọi code overridable.

Với mã đang chạy Java 24, ghi nhận đó là **Third Preview** và chuyển sang JEP 513 chuẩn ở Java 25+. Tránh giữ cờ preview sau khi toàn bộ tính năng đang dùng đã được chuẩn hóa; đồng thời không tự động bỏ cờ nếu dự án vẫn có những tính năng preview **khác**. Bảo đảm `java`, `javac` và `--release` phản ánh đúng bản JDK mà ứng dụng được hỗ trợ.

## 12. Tài liệu chính thức

1. [OpenJDK — JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — trạng thái ở JDK 24.
2. [OpenJDK — JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — tính năng chuẩn từ JDK 25.
3. [Oracle Java SE 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html) — prologue/epilogue, early construction context, ví dụ `super(...)` và record.
4. [Java Language Specification, Java SE 25 — §8.8.7 Constructor Body và §8.8.7.1 Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7) — cú pháp, `this(...)`, `super(...)` và giới hạn early context.
5. [Java Language Specification, Java SE 25 — §16.9 Definite Assignment, Constructors, and Instance Initializers](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html#jls-16.9) — quy tắc DA/DU đối với blank final và alternate constructor invocation.
6. [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body](https://download.java.net/java/early_access/jdk27/docs/specs/jls/jls-8.html#jls-8.8.7) — đối chiếu ngữ nghĩa hiện hành.
7. [Oracle Java SE 27 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — tài liệu bản Java hiện hành.
8. [Oracle Java SE 25 — Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận JEP 513 đã vĩnh viễn, sau JEP 447/482/492 preview.
9. [Oracle JDK 25 — `javac` Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/javac.html) — cú pháp `--release` và `--enable-preview` khi build.

> **Giới hạn:** Bài mô tả quy tắc chính thức của Java hiện nay. Các ví dụ *cố ý sai* dùng để phân tích lỗi và không được ghép chung với các ví dụ hợp lệ để biên dịch. Khi triển khai thực tế cần kiểm tra bằng compiler và runtime theo baseline dự án; vòng đánh giá chuyên môn tổng thể được xử lý ở bước QA riêng.
