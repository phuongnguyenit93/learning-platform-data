# Chẩn đoán các đoạn mã bị cấm trước explicit constructor invocation

## 1. Mục tiêu và phạm vi phiên bản

**Flexible Constructor Bodies** cho phép thực hiện công việc chuẩn bị trước khi constructor gọi `super(...)` hoặc `this(...)`. Thay đổi này đặc biệt hữu ích khi cần kiểm tra dữ liệu đầu vào, tính toán tham số để truyền lên lớp cha, hoặc khởi tạo sớm một số field của lớp con. Tuy nhiên, đối tượng đang được xây dựng **chưa hoàn tất quá trình khởi tạo**, nên trình biên dịch vẫn cấm nhiều cách truy cập `this`, `super` và thành viên instance.

Bài này thuộc chương **Thân constructor linh hoạt** của module Java 24; đề bài cụ thể là **chẩn đoán những đoạn mã bị cấm trước explicit constructor invocation**. Trọng tâm là phân biệt đoạn mã hợp lệ với đoạn mã gây lỗi, tìm nguyên nhân theo đặc tả và đưa ra cách sửa an toàn.

**Trạng thái theo phiên bản:**

| Phiên bản Java | Trạng thái | Ý nghĩa đối với mã nguồn |
| --- | --- | --- |
| Java 22 | JEP 447 — *Statements before `super(...)`* (Preview) | Lần thử nghiệm đầu; chưa cho phép một số cách khởi tạo field như các bản sau |
| Java 23 | JEP 482 — *Flexible Constructor Bodies* (Second Preview) | Mở rộng để có thể gán field trước lời gọi constructor khác theo điều kiện chặt chẽ |
| **Java 24** | **JEP 492 — Third Preview** | Phải bật `--enable-preview` khi thử các constructor có prologue trước `super(...)`/`this(...)` |
| **Java 25 và các phiên bản sau** | **JEP 513 — Final** | Đã là tính năng chuẩn; không cần cờ preview **chỉ vì** dùng flexible constructor bodies |

Các quy tắc cốt lõi trong bài **vẫn áp dụng khi lập trình Java hiện nay**, vì tính năng đã được chuẩn hóa từ Java 25. Các lệnh bật preview bên dưới chỉ phục vụ mục tiêu **Java 24**; khi triển khai sản phẩm, phải chọn JDK còn được hỗ trợ và kiểm tra đúng compiler/runtime đang dùng.

Sau bài học, bạn có thể:

1. Xác định **prologue**, **explicit constructor invocation**, **epilogue** và **early construction context**.
2. Nhận diện lỗi truy cập `this` trực tiếp/gián tiếp, đọc instance field, gọi instance method, dùng `super.*`, tạo inner class và `return` quá sớm.
3. Phân biệt các phép **gán trực tiếp cho field hợp lệ** với phép đọc, tăng, gán ghép hoặc gán field có initializer vốn bị cấm.
4. Chẩn đoán lỗi cú pháp khi đặt `super(...)`/`this(...)` sai vị trí, trong nhánh `if`/`try` hoặc tạo vòng gọi constructor.
5. Thử những ví dụ hợp lệ trên JDK 24 và chuyển chúng sang JDK 25+ mà không mang theo cơ chế preview đã không còn cần thiết.

Nguồn chuẩn: [JEP 492](https://openjdk.org/jeps/492), [Oracle JDK 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html), [đặc tả bổ sung JLS Java 24 cho JEP 492](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html) và [JEP 513](https://openjdk.org/jeps/513).

## 2. Ba vùng của constructor: lỗi nằm ở đâu?

Theo JLS preview của Java 24, constructor có thể có dạng:

```text
ConstructorBody:
    { [BlockStatements] }
    { [BlockStatements] ExplicitConstructorInvocation [BlockStatements] }
```

Nếu có lời gọi `super(...)` hoặc `this(...)` **tường minh**, các câu lệnh đứng trước tạo thành **prologue**, lời gọi constructor ở giữa là **explicit constructor invocation (ECI)**, các câu lệnh sau là **epilogue**:

```java
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    private final int size;

    Child(int raw) {
        int normalized = Math.max(raw, 0); // (1) prologue: hợp lệ
        size = normalized;                 // (2) prologue: gán trực tiếp hợp lệ
        super(normalized);                 // (3) explicit constructor invocation
        System.out.println("ready");     // (4) epilogue
    }
}
```

**Early construction context** gồm **toàn bộ prologue và các biểu thức nằm trong lời gọi ECI**, chẳng hạn tham số `super(normalized)` hoặc `this(normalized)`. Các hạn chế truy cập đối tượng chưa hoàn chỉnh áp dụng cho cả hai vị trí. Sau khi ECI kết thúc và chuyển sang epilogue, constructor có thể sử dụng các thành viên instance theo quy tắc Java thông thường.

Một điểm dễ chẩn đoán sai: nếu constructor **không viết `super(...)` hoặc `this(...)` tường minh**, Java sẽ thực hiện `super()` ngầm ở đầu constructor (trừ trường hợp đặc biệt của `Object`). Khi đó các câu lệnh người viết nhìn thấy nằm ở **epilogue**, không phải một prologue có thể tùy ý di chuyển `super()` về sau. Nếu lớp cha không có constructor không tham số phù hợp, phải viết `super(args)` tường minh.

## 3. Bảng chẩn đoán nhanh các lệnh trước `super(...)` / `this(...)`

Các ví dụ dưới đây giả định mọi câu lệnh được đặt **trước lời gọi constructor tường minh** trong JDK 24 với preview được bật.

| Đoạn mã | Hợp lệ? | Quy tắc và hướng xử lý |
| --- | --- | --- |
| `int n = Integer.parseInt(raw);` | **Có** | Tính toán từ tham số/local; không cần đối tượng đang khởi tạo |
| `if (n < 0) throw new IllegalArgumentException();` | **Có** | Kiểm tra và ném exception sớm, trước khi gọi superclass constructor |
| `int n = Config.DEFAULT_SIZE;` | **Có** | Đọc thành viên `static` qua tên lớp |
| `this` trong `log(this)` | **Không** | Làm lộ tham chiếu đối tượng chưa khởi tạo |
| `System.out.println(this)` | **Không** | Lỗi dù chỉ muốn log: vẫn truy cập `this` |
| `int n = value;` khi `value` là instance field | **Không** | Đọc field của đối tượng hiện tại quá sớm |
| `value++` hoặc `value += 2` | **Không** | Gán ghép cần đọc giá trị cũ của field |
| `this.value = n;` với field cùng lớp **không có initializer** | **Có** | Ngoại lệ hợp lệ: phép **gán đơn `=` trực tiếp** trong prologue |
| `this.value = n;` khi field khai báo `int value = 1;` | **Không** | Field đã có initializer trong khai báo, nên không được gán sớm |
| `this.value = this.other;` | **Không** | Vế trái có thể hợp lệ, nhưng vế phải **đọc instance field** |
| `validate(n);` khi `validate` là instance method của lớp hiện tại | **Không** | Gọi ngầm qua `this` |
| `Checks.validate(n);` với `static` method | **Có** | Không cần truy cập instance đang xây dựng |
| `super.value`, `super.validate()` hoặc `super::validate` | **Không** | Truy cập thành viên qua `super` trước ECI là bất hợp lệ |
| `new Inner()` với `Inner` là non-static inner class của lớp hiện tại | **Không** | Cần một enclosing instance chưa khởi tạo xong |
| `Runnable r = () -> this.value = n;` | **Không** | Ngoại lệ gán field không được sử dụng **bên trong lambda/inner class** ở early context |
| `if (bad) return;` với đích `return` là constructor | **Không** | `return` không được xuất hiện ở **prologue** |
| `if (bad) throw new IllegalArgumentException();` | **Có** | `throw` được phép trước ECI; object không được tạo thành công khi exception xảy ra |
| `if (flag) super(1); else super(2);` | **Không** | ECI phải là câu lệnh trực tiếp của constructor body, không nằm trong nhánh |

**Nguyên tắc:** Trước ECI, có thể **chuẩn bị dữ liệu** và **gán trực tiếp một số field của chính lớp này**, nhưng không được **quan sát, gọi phương thức hoặc chuyển tham chiếu `this` của đối tượng đang xây dựng**. Đây là hạn chế của **early construction context**, không còn là quy tắc cũ “`super(...)` luôn phải ở dòng đầu tiên”.

## 4. Nhóm lỗi truy cập `this` và instance members

### 4.1. Dùng `this` để đọc, gọi hàm hoặc chuyển cho nơi khác

**Sai — cố ghi log đối tượng trước `super(...)`:**

```java
class Parent {
    Parent(int id) { }
}

class BadLog extends Parent {
    BadLog(int id) {
        System.out.println(this); // LỖI: tham chiếu đối tượng đang xây dựng
        super(id);
    }
}
```

Không thể sửa bằng cách viết `System.out.println(toString());` vì `toString()` vẫn là **instance method** được gọi ngầm trên `this`. Bên trong phần tham số của `super(...)` cũng không được viết `super(toString().length())`.

**Đúng — log tham số hoặc chuyển log sang epilogue:**

```java
class GoodLog extends Parent {
    GoodLog(int id) {
        System.out.println("id=" + id); // log dữ liệu đầu vào
        super(id);
        System.out.println(this);        // ở epilogue, hợp lệ
    }
}
```

Ghi log `this` sau ECI là **hợp lệ về cú pháp**, nhưng trong thiết kế API vẫn cần tránh khiến đối tượng chưa hoàn tất các bước khởi tạo khác bị xuất bản ra ngoài. Đặc biệt, đừng truyền `this` cho thread, callback hoặc registry từ constructor nếu có thể trì hoãn tới sau khi đối tượng hoàn chỉnh.

### 4.2. Đọc field, tăng field hoặc dùng toán tử gán ghép

**Sai — mọi dòng liên quan đến đọc trạng thái đều bị cấm trong prologue:**

```java
class BadRead extends Parent {
    int count;

    BadRead(int input) {
        int old = count;    // LỖI: đọc instance field
        count++;            // LỖI: phải đọc count cũ trước khi tăng
        count += input;     // LỖI: gán ghép cần đọc giá trị cũ
        super(input);
    }
}
```

**Đúng — tính bằng biến local rồi gán đơn:**

```java
class GoodAssignment extends Parent {
    int count;

    GoodAssignment(int input) {
        int computed = Math.max(0, input);
        count = computed;  // HỢP LỆ: gán trực tiếp cho field chưa có initializer
        super(computed);
    }
}
```

`this.count = computed;` cũng hợp lệ trong trường hợp này: `this` được phép xuất hiện **chỉ** như phần bên trái của phép gán đơn vào field thỏa điều kiện. Đừng suy rộng thành cho phép sử dụng `this` để đọc, truyền làm tham số hoặc gọi phương thức.

### 4.3. Field đã có initializer hoặc là field kế thừa

**Sai — field đã khởi tạo trong khai báo:**

```java
class BadInitializedField extends Parent {
    int count = 10;

    BadInitializedField(int input) {
        count = input; // LỖI: field có initializer ở chỗ khai báo
        super(input);
    }
}
```

Đây không đơn thuần là cảnh báo “giá trị bị ghi đè”. Trong Java 24, việc gán field có initializer **ngay trong prologue bị cấm**. Nếu có lý do hợp lệ để khởi tạo trước superclass constructor, hãy bỏ initializer ở chỗ khai báo và gán bằng phép `=` đơn trong prologue; nếu không cần khởi tạo sớm, chuyển phép gán xuống epilogue.

**Sai — field của superclass:**

```java
class ParentWithField {
    protected int code;
    ParentWithField(int value) { code = value; }
}

class BadInherited extends ParentWithField {
    BadInherited(int input) {
        code = input; // LỖI: field thuộc superclass, không được gán trong early context
        super(input);
    }
}
```

Đừng sửa bằng `super.code = input`: truy cập `super.code` trước ECI cũng bị cấm. Hãy để **superclass tự khởi tạo** field bằng đối số `super(input)` hoặc xử lý sau ECI theo hợp đồng lớp cha.

### 4.4. Gọi phương thức instance, kể cả khi không ghi `this`

**Sai:**

```java
class BadValidation extends Parent {
    private int normalize(int value) { return Math.max(value, 0); }

    BadValidation(int raw) {
        int normalized = normalize(raw); // LỖI: gọi instance method ngầm qua this
        super(normalized);
    }
}
```

**Đúng — dùng hàm static thuần hoặc biến local:**

```java
class GoodValidation extends Parent {
    private static int normalize(int value) { return Math.max(value, 0); }

    GoodValidation(int raw) {
        int normalized = normalize(raw);  // HỢP LỆ: static method
        super(normalized);
    }
}
```

`normalize(raw)` ở đây hợp lệ vì `normalize` được khai báo **`static`**. Khi chẩn đoán một lời gọi không có tên đối tượng đứng trước, cần mở khai báo phương thức hoặc xem thông báo của compiler để biết đó là **static** hay **instance**, chứ không suy từ cách viết.

## 5. Nhóm lỗi với `super`, inner class, lambda và `return`

### 5.1. `super(...)` là ECI hợp lệ; `super.field` / `super.method()` thì không

```java
class Base {
    protected int value;
    Base(int value) { this.value = value; }
    void check() { }
}

class BadSuperAccess extends Base {
    BadSuperAccess(int value) {
        // super.check();   // LỖI trước ECI
        // int old = super.value; // LỖI trước ECI
        super(value);        // HỢP LỆ: explicit constructor invocation
        super.check();       // HỢP LỆ: sau ECI
    }
}
```

Không được lẫn `super(value);` (**constructor invocation**) với `super.check();` (**gọi phương thức instance của lớp cha**). Trong ví dụ trên, hai dòng lỗi đã được comment để phần code còn lại biên dịch được.

### 5.2. Tạo non-static inner class thường cần `this` ngầm

```java
class BadInner extends Parent {
    class Worker { }
    static class StaticWorker { }

    BadInner(int input) {
        // Worker worker = new Worker(); // LỖI: cần BadInner.this
        StaticWorker worker = new StaticWorker(); // HỢP LỆ
        super(input);
    }
}
```

`new Worker()` cần **enclosing instance** của `BadInner` và vì thế bị cấm ở early construction context. Một nested class `static` không đòi `BadInner.this`, nên có thể tạo trong prologue. Có các trường hợp inner class nằm trong **một đối tượng bao ngoài khác** đã được khởi tạo và có thể truy cập; khi đó phải xác định chính xác **đối tượng nào** đang là early construction target, không gán nhãn tất cả nested classes đều bị cấm.

### 5.3. Gán field trong lambda/inner class không được hưởng ngoại lệ

**Sai dù chỉ định chạy lambda sau:**

```java
class BadCapture extends Parent {
    int count;

    BadCapture(int input) {
        Runnable assign = () -> this.count = input; // LỖI ở early context
        super(input);
        assign.run();
    }
}
```

JLS 24 ngăn phép gán field trong **lambda hoặc khai báo inner class** nằm bên trong prologue, ngay cả khi sự thực thi dự kiến diễn ra sau `super(...)`. Hãy di chuyển việc tạo lambda phụ thuộc `this` xuống epilogue, hoặc chỉ capture dữ liệu local/đối số và dùng một hàm static không truy cập đối tượng.

### 5.4. `return` trong prologue bị cấm; `throw` dùng để kiểm tra đầu vào

**Sai:**

```java
class BadEarlyReturn extends Parent {
    BadEarlyReturn(int input) {
        if (input < 0) return; // LỖI: return có đích là constructor trong prologue
        super(input);
    }
}
```

**Đúng — từ chối đối số sai bằng exception:**

```java
class CheckedChild extends Parent {
    CheckedChild(int input) {
        if (input < 0) {
            throw new IllegalArgumentException("input must be non-negative");
        }
        super(input);
    }
}
```

`throw` có thể **hoàn thành đột ngột** và không chạy constructor cha khi đầu vào không hợp lệ. Còn `return;` **trong epilogue** có thể hợp lệ theo quy tắc constructor của Java 24. Nếu dùng checked exception, vẫn phải tuân thủ quy tắc `throws`/`catch` bình thường.

## 6. Vị trí của lời gọi `super(...)` và `this(...)`: không tùy ý rẽ nhánh

Flexible Constructor Bodies không có nghĩa ECI là một lệnh gọi phương thức thông thường. Java 24 cho phép **các câu lệnh nằm trước ECI**, nhưng ECI vẫn phải là **một lời gọi constructor tường minh duy nhất, xuất hiện trực tiếp trong constructor body**. Đặt lời gọi ở trong `if`, vòng lặp, `try` hoặc một block con đều không khớp ngữ pháp của ECI.

**Sai — hai lời gọi constructor trong hai nhánh:**

```java
class BadBranch extends Parent {
    BadBranch(int input) {
        if (input < 0) {
            super(0);      // LỖI: ECI trong if
        } else {
            super(input);  // LỖI: ECI trong else
        }
    }
}
```

**Đúng — quyết định đối số trước, chỉ gọi constructor một lần:**

```java
class GoodBranch extends Parent {
    GoodBranch(int input) {
        int normalized = input < 0 ? 0 : input;
        super(normalized);
    }
}
```

Tương tự, **không** viết `try { super(input); } catch (...) { ... }`; hãy xử lý lỗi khi tính toán/validate trong prologue và gọi `super(...)` trực tiếp. Một constructor không thể vừa gọi `this(...)` rồi lại `super(...)`, và constructor chaining không được tạo chu trình `A() -> A(int) -> A()`.

**Dùng `this(...)` để ủy quyền vẫn hợp lệ:**

```java
class Delegating {
    private final int amount;

    Delegating(String raw) {
        int parsed = Integer.parseInt(raw); // local computation
        if (parsed < 0) throw new IllegalArgumentException("negative");
        this(parsed);                       // một ECI trực tiếp
    }

    Delegating(int amount) {
        this.amount = amount;               // không cần ECI tường minh
    }
}
```

Không dùng việc gán field trong prologue trước `this(...)` như một cách thay thế cơ chế constructor chaining: các quy tắc **definite assignment** đối với `final` fields và yêu cầu tránh ghi đè vẫn phải được kiểm tra. Cách dễ hiểu hơn là validate/tính tham số trước khi ủy quyền, để constructor đích thực hiện khởi tạo field.

### Trường hợp khác: thiếu ECI tường minh không phải là cách bỏ qua `super()`

```java
class NeedsArg {
    NeedsArg(int count) { }
}

class BadImplicitSuper extends NeedsArg {
    BadImplicitSuper(int count) {
        System.out.println(count); // statement thông thường
        // Không viết super(count): compiler cố gọi super() ngầm và báo lỗi
    }
}
```

Với lớp cha chỉ có `NeedsArg(int)`, Java không thể tự sinh lời gọi `super()` hợp lệ. Sửa bằng `super(count);` **tường minh**, đặt sau các phép kiểm tra/tính toán hợp lệ trong prologue. Đây là lỗi **thiếu constructor phù hợp**, không phải do tham chiếu `this` hay do chưa bật preview.

## 7. Khởi tạo field sớm: ngoại lệ có ích nhưng phải chẩn đoán chính xác

Một ứng dụng quan trọng của tính năng là tránh superclass constructor **gọi phương thức bị override** khi field của lớp con còn giá trị mặc định.

```java
class CallbackBase {
    CallbackBase() { describe(); }
    void describe() { }
}

class SafeCallbackChild extends CallbackBase {
    final int id;                 // KHÔNG có initializer ở khai báo

    SafeCallbackChild(int input) {
        if (input <= 0) throw new IllegalArgumentException("id must be positive");
        id = input;               // gán sớm cho field thuộc chính lớp này
        super();                  // superclass có thể gọi describe() sau khi id đã được gán
    }

    @Override void describe() {
        System.out.println("id=" + id);
    }

    public static void main(String[] args) {
        new SafeCallbackChild(42);
    }
}
```

Trên JDK 24 khi bật preview, ví dụ in:

```text
id=42
```

**Vì sao lại hợp lệ?** `id = input` là phép gán đơn cho một field do **chính `SafeCallbackChild` khai báo**, chưa có initializer và không nằm trong lambda/inner class. Khi `super()` gọi `describe()`, field `id` đã nhận giá trị 42.

Điều này **không biến việc gọi phương thức overridable từ superclass constructor thành một thiết kế được khuyến nghị**. Đối tượng có thể còn những trường/trạng thái khác chưa sẵn sàng; ưu tiên thiết kế superclass không gọi phương thức có thể override trong constructor. Gán sớm chỉ là công cụ giảm rủi ro trong tình huống phải bảo trì một hierarchy đã tồn tại.

## 8. Thực hành chẩn đoán với JDK 24

### 8.1. Xác minh công cụ và cấu hình preview

```bash
java --version
javac --version
```

Phải thấy **JDK 24** ở cả compiler và runtime khi muốn thử đúng JEP 492. Ví dụ file `CtorLab24.java` dưới đây **chạy được** và cho thấy cả validate đầu vào lẫn gán field trước `super(...)`:

```java
class ConstructorBase {
    ConstructorBase(int size) {
        System.out.println("base size=" + size);
    }
}

public class CtorLab24 extends ConstructorBase {
    private final int size;

    public CtorLab24(String raw) {
        int parsed = Integer.parseInt(raw);
        if (parsed <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
        size = parsed;
        super(parsed);
        System.out.println("child size=" + size);
    }

    public static void main(String[] args) {
        new CtorLab24("7");
    }
}
```

Biên dịch và chạy với JDK 24:

```bash
javac --enable-preview --release 24 CtorLab24.java
java --enable-preview CtorLab24
```

Kết quả mong đợi:

```text
base size=7
child size=7
```

Hoặc dùng source-file mode của JDK 24 để thử trực tiếp:

```bash
java --enable-preview --source 24 CtorLab24.java
```

Các dòng được cố tình đánh dấu **LỖI** ở các mục trước là **mẫu âm tính để đọc và chẩn đoán**, không ghép tất cả chúng vào file hợp lệ này. Muốn xác minh từng lỗi, chỉ thêm **một** đoạn sai vào một constructor thử nghiệm tại một thời điểm, rồi đọc thông báo compiler liên quan.

### 8.2. Đọc lỗi compiler theo nguyên nhân thay vì thuộc lòng thông điệp

| Dấu hiệu trong lỗi/đoạn mã | Câu hỏi cần kiểm tra | Hướng sửa |
| --- | --- | --- |
| `cannot reference this before supertype constructor...` | Có dùng `this`, instance method, field hoặc non-static inner class không? | Di chuyển sang epilogue; với dữ liệu đầu vào dùng local/static helper; chỉ giữ phép gán field đúng ngoại lệ |
| `cannot reference ... before supertype constructor...` | Có đọc field hay dùng `super.*` trực tiếp/gián tiếp? | Dùng tham số constructor hoặc lệnh khởi tạo của superclass; tránh đọc state chưa xong |
| Thông báo về **initialized field** | Field đã có `= ...` trong khai báo chưa? | Không gán field đó trước ECI; chuyển xuống epilogue hoặc thiết kế field không có initializer |
| `constructor ... cannot be applied to given types` | Constructor không viết ECI, dẫn tới `super()` ngầm nhưng superclass chỉ có constructor tham số? | Viết `super(args)` tường minh ở đúng cấp constructor body |
| Lỗi cú pháp quanh `super(...)` trong `if`/`try` | ECI có bị đặt trong block lồng nhau không? | Tính/validate biến trước; gọi ECI **một lần** ở cấp ngoài |
| Lỗi liên quan `return` | Có `return` trực tiếp từ constructor ngay trong prologue không? | Nếu đầu vào sai thì `throw`; không `return` trước khi gọi constructor khác |
| Lỗi constructor recursion | `this(...)` gọi vòng qua lại giữa các constructor? | Thiết kế một điểm khởi tạo đích rõ ràng; bỏ chu trình ủy quyền |
| Tính năng preview bị từ chối | `javac`, `java` đã là JDK 24 và có bật preview ở cả compile/run chưa? | Dùng `--enable-preview --release 24` lúc biên dịch; `--enable-preview` khi chạy |

Thông báo lỗi cụ thể khác nhau giữa bản `javac`, patch level, IDE và bản phân phối JDK. Đừng dựa vào một câu lỗi tiếng Anh duy nhất; hãy xác định **đoạn mã nằm trước hay sau ECI**, **loại symbol bị truy cập** và **phiên bản thực sự của compiler**.

## 9. Quy trình sửa mã khi nâng cấp lên JDK hiện nay

Khi review những constructor có prologue, áp dụng trình tự:

1. **Xác định JDK đích.** Java 24: preview theo JEP 492. Java 25 trở đi: tính năng chuẩn theo JEP 513; **bỏ cờ preview nếu dự án không dùng tính năng preview nào khác**.
2. **Tìm ECI trực tiếp.** Mỗi constructor có thể có một `super(...)` hoặc `this(...)` tường minh ở cấp body; nếu không có, kiểm tra `super()` ngầm có hợp lệ không.
3. **Khoanh vùng early construction context.** Bao gồm prologue và biểu thức tham số của ECI. Với mỗi biểu thức, kiểm tra nó có đụng tới đối tượng đang xây dựng không.
4. **Kiểm tra field assignment.** Chỉ gán đơn cho field do chính lớp này khai báo, không có initializer, không nằm trong lambda/inner class; không đọc, tăng hoặc gán ghép trước ECI.
5. **Kiểm tra side effects.** Validate để fail fast là hợp lý; hạn chế I/O, mở tài nguyên, đăng ký callback, tạo thread hoặc log `this` trong quá trình khởi tạo.
6. **Chuyển logic cần trạng thái instance** xuống epilogue; với logic chỉ dùng đầu vào, giữ ở prologue hoặc gọi static helper rõ nghĩa.
7. **Thử cả đường đi thành công và thất bại.** Ví dụ chuỗi sai `"abc"`, số `0`, số âm, giá trị cực lớn, exception từ superclass constructor; kiểm tra field `final` được gán đúng và không làm rò rỉ object.
8. **Biên dịch và chạy CI trên JDK mục tiêu**, cập nhật Maven/Gradle/IDE và bỏ `--enable-preview` nếu không còn trường hợp khác cần preview. Class file dựa trên preview JDK 24 nên được **biên dịch lại**, không kỳ vọng chạy nguyên vẹn trên JDK mới.

### Quy tắc thiết kế nên giữ lâu dài

Flexible constructor bodies là một tính năng **đã chuẩn hóa**, nhưng nó không biến mọi thao tác trước `super(...)` thành an toàn. Đối với hệ thống phát triển trên JDK mới, có thể dùng prologue cho **kiểm tra đối số, chuẩn hóa dữ liệu và gán field sớm khi thật cần**, đồng thời giữ cho constructor nhỏ, dễ kiểm thử, không chuyển tham chiếu `this` ra bên ngoài và không phụ thuộc vào callback từ superclass constructor.

## 10. Tài liệu tham khảo chính thức

1. [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): phạm vi Java 24, các ví dụ và động cơ thiết kế.
2. [Oracle Java 24 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/24/language/flexible-constructor-bodies.html): minh họa prologue/epilogue, cấm `this`/`super`, phép gán field và inner class.
3. [JLS preview Java 24 — Flexible Constructor Bodies (Third Preview)](https://docs.oracle.com/en/java/javase/24/docs/specs/flexible-constructor-bodies-jls.html): quy định chi tiết tại §6.5.6.1 (field), §8.8.7 (constructor body), §8.8.7.1 (ECI), §14.17 (`return`), §15.8.3 (`this`), §15.9.2 (inner class), §16 (definite assignment).
4. [Oracle Java 24 — Preview Language and VM Features](https://docs.oracle.com/en/java/javase/24/language/preview-language-and-vm-features.html): cách biên dịch/chạy preview với `javac` và `java`.
5. [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513) và [Oracle Java 25 — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): đối chiếu trạng thái **final** từ Java 25; dùng khi hướng dẫn người học viết mã trên JDK mới.
