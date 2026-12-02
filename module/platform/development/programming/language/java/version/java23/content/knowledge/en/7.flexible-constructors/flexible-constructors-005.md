# Ngữ cảnh khởi tạo sớm và giới hạn dùng đối tượng đang tạo

Flexible Constructor Bodies cho phép đặt một số câu lệnh trước lời gọi `super(...)` hoặc `this(...)` trong constructor. Nhờ đó, constructor có thể kiểm tra tham số, tính toán đối số cho lớp cha hoặc chuẩn bị một số field trước khi constructor của lớp cha chạy. Java vẫn kiểm soát chặt việc truy cập đối tượng đang được tạo: trong giai đoạn trước lời gọi constructor, mã không được đọc hay gọi hành vi trên `this` chưa hoàn tất.

Đây là thay đổi của ngôn ngữ Java, không phải một API thư viện. Tính năng đã ổn định từ Java 25; các ví dụ trong bài dùng cú pháp Java 25 trở lên và không cần bật preview.

## Trạng thái tính năng

Flexible Constructor Bodies được phát triển qua các bản preview trước khi trở thành tính năng chính thức:

| Phiên bản Java | JEP | Trạng thái |
|---|---|---|
| Java 22 | JEP 447 — Statements before `super(...)` | Preview lần đầu |
| Java 23 | JEP 482 — Flexible Constructor Bodies | Preview lần thứ hai |
| Java 24 | JEP 492 — Flexible Constructor Bodies | Preview lần thứ ba |
| Java 25 | JEP 513 — Flexible Constructor Bodies | Chính thức, không còn preview |
| Java 26 và Java 27 | — | Cú pháp ổn định được kế thừa từ Java 25 |

Vì module này khảo sát các cải tiến xuất hiện quanh Java 23, cần hiểu Java 23 là một mốc preview của tính năng. Khi viết mã cho JDK hiện đại, hãy dùng đặc tả cuối cùng của Java 25 trở lên; không cần sao chép các tùy chọn bật preview của những bản JDK cũ.

## Constructor có những giai đoạn nào?

Trước Java 22, câu lệnh gọi constructor khác trong cùng lớp (`this(...)`) hoặc constructor của lớp cha (`super(...)`) phải đứng đầu thân constructor. Flexible Constructor Bodies cho phép có một phần mã trước lời gọi đó.

Thân constructor có thể được hiểu qua hai phần:

- **Prologue (phần mở đầu):** các câu lệnh đứng trước lời gọi constructor tường minh `this(...)` hoặc `super(...)`.
- **Epilogue (phần tiếp nối):** các câu lệnh đứng sau lời gọi constructor đó. Nếu constructor không viết lời gọi tường minh, các câu lệnh trong thân được xem là epilogue vì Java chèn lời gọi `super()` ngầm định trước chúng.

Ví dụ:

```java
class BaseAccount {
    BaseAccount(String owner, long balance) { }
}

class Account extends BaseAccount {
    Account(String owner, long balance) {
        // Prologue: kiểm tra và chuẩn bị dữ liệu
        String normalizedOwner = owner.strip();
        if (normalizedOwner.isEmpty()) {
            throw new IllegalArgumentException("owner is required");
        }
        if (balance < 0) {
            throw new IllegalArgumentException("negative balance");
        }

        super(normalizedOwner, balance); // Constructor invocation

        // Epilogue: chạy sau khi constructor lớp cha hoàn tất
        System.out.println("Account initialized");
    }
}
```

`normalizedOwner` là biến cục bộ, được tính từ tham số constructor. `super(...)` chỉ chạy sau khi các kiểm tra trong prologue hoàn tất. Nếu kiểm tra thất bại, exception được ném ra và constructor lớp cha không được gọi.

Lời gọi constructor vẫn chỉ xuất hiện một lần trong thân constructor. Nó phải là lời gọi `this(...)` hoặc `super(...)` phù hợp với cấu trúc lớp; không thể đặt lời gọi đó trong từng nhánh `if` để chọn constructor lúc chạy.

## Early Construction Context là gì?

*Early construction context* (ngữ cảnh khởi tạo sớm) bao gồm:

1. Các câu lệnh trong prologue, tức phần đứng trước `this(...)` hoặc `super(...)`.
2. Các biểu thức đối số của chính lời gọi constructor đó.

Điểm thứ hai rất quan trọng. Giới hạn không chỉ áp dụng cho những dòng viết trước `super(...)`; nó còn áp dụng bên trong biểu thức truyền cho `super(...)` hoặc `this(...)`.

```java
class Parent {
    Parent(int value) { }
}

class Child extends Parent {
    int value;

    Child() {
        super(this.value); // Lỗi: đối số super(...) cũng thuộc early context
    }
}
```

Java chưa thể cho phép mã sử dụng đầy đủ đối tượng hiện tại ở giai đoạn này. Constructor lớp cha có thể chưa chạy; các field của lớp hiện tại có thể vẫn đang ở giá trị mặc định (`0`, `false`, `null`), và các initializer của lớp hiện tại cũng chưa được thực thi.

## Những gì được phép trong ngữ cảnh khởi tạo sớm

Mục tiêu của prologue là làm việc với dữ liệu có sẵn mà không dựa vào trạng thái của đối tượng đang tạo. Những thao tác thường phù hợp gồm:

- Đọc tham số constructor và biến cục bộ.
- Khai báo biến cục bộ, tính toán giá trị trung gian.
- Gọi phương thức `static`, đọc hằng số `static` và dùng các hàm tiện ích không cần đối tượng hiện tại.
- Kiểm tra dữ liệu đầu vào và ném exception nếu không hợp lệ.
- Tính các đối số cần truyền cho `super(...)` hoặc `this(...)`.
- Gán trực tiếp một field chưa có initializer được khai báo trong chính lớp hiện tại, theo ngoại lệ cụ thể của ngôn ngữ.

Ví dụ kiểm tra và chuẩn hóa dữ liệu trước khi gọi constructor lớp cha:

```java
import java.util.Objects;

class Person {
    Person(String name, int age) {
        // Khởi tạo phần Person
    }
}

class Employee extends Person {
    Employee(String name, int age) {
        String checkedName = Objects.requireNonNull(name, "name").strip();
        if (checkedName.isEmpty()) {
            throw new IllegalArgumentException("name is blank");
        }
        if (age < 18) {
            throw new IllegalArgumentException("employee must be an adult");
        }

        super(checkedName, age);
    }
}
```

`Objects.requireNonNull` là lời gọi static và `checkedName` là biến cục bộ, nên prologue không cần truy cập `this`. Đây là cách dùng phù hợp: xác thực sớm và chỉ chuyển dữ liệu đã hợp lệ sang constructor lớp cha.

## Những gì bị hạn chế

Trong early construction context, Java không cho phép truy cập đối tượng thuộc lớp đang được tạo theo cách thông thường. Một số trường hợp dễ nhầm:

| Cách viết | Được phép? | Lý do |
|---|---|---|
| `this.value` để đọc field | Không | Đọc trạng thái của đối tượng chưa hoàn tất |
| `value` để đọc field instance của lớp hiện tại | Không | Việc bỏ `this.` không làm mất truy cập ngầm vào đối tượng hiện tại |
| `this.calculate()` hoặc `calculate()` | Không | Gọi instance method trên đối tượng đang tạo |
| `this::calculate` | Không | Tạo method reference gắn với đối tượng đang tạo |
| `super.value` hoặc `super.calculate()` | Không | Truy cập thành viên của phần superclass trên đối tượng hiện tại |
| `this.value = input` với field blank được khai báo trong chính lớp hiện tại | Có, theo điều kiện bên dưới | Đây là ngoại lệ gán field được quy định rõ |
| `STATIC_LIMIT` hoặc `validate(input)` là thành viên static | Có | Không truy cập instance đang tạo |
| `input.strip()` với `input` là tham số kiểu `String` | Có | Đang gọi phương thức trên một đối tượng đã có sẵn, không phải `this` |
| `return;` trong prologue | Không | Prologue không được kết thúc bằng `return`; dùng `throw` nếu cần dừng khởi tạo sớm |

Ví dụ dưới đây không hợp lệ:

```java
class BaseDevice {
    BaseDevice() { }
}

class Device extends BaseDevice {
    private int serial;

    Device(int serial) {
        this.serial = serial + 1; // Ngoại lệ gán field có thể hợp lệ nếu field blank
        System.out.println(this.serial); // Lỗi: đọc field của đối tượng đang tạo
        initialize();                    // Lỗi: gọi instance method
        super();
    }

    private void initialize() { }
}
```

Dòng gán đầu tiên là trường hợp đặc biệt có thể được chấp nhận nếu `serial` không có initializer và được khai báo trong `Device`. Dòng đọc field và lời gọi instance method vẫn bị cấm. Không thể suy rộng ngoại lệ gán field thành quyền sử dụng `this` tùy ý.

### Ngoại lệ gán field có điều kiện

Java cho phép gán field của đối tượng đang tạo trước `super(...)`, nhưng phạm vi ngoại lệ hẹp:

1. Field phải được khai báo trong chính lớp có constructor đang chạy; không được đọc field của instance hiện tại, kể cả field kế thừa từ superclass, trong early context.
2. Field phải không có initializer tại khai báo. Ví dụ `private final int id;` là field blank; `private int id = 1;` không thuộc ngoại lệ này.
3. Phải dùng phép gán đơn `=` làm vế trái. Các phép như `id++`, `id += 1` cần đọc giá trị hiện tại nên không được phép.
4. Phép gán không được đặt bên trong lambda hoặc khai báo lớp lồng bên trong early construction context; không thể dùng các cấu trúc này để né giới hạn truy cập `this`.
5. Với field `final`, quy tắc definite assignment vẫn áp dụng: field chỉ được gán một lần và mọi đường thực thi phải thỏa mãn yêu cầu khởi tạo của Java.

Ví dụ hợp lệ:

```java
class Message {
    private final String text;

    Message(String text) {
        if (text == null || text.isBlank()) {
            throw new IllegalArgumentException("text is required");
        }

        this.text = text.strip();
        super();
    }
}
```

Ví dụ này minh họa ngoại lệ gán field blank của chính lớp. Nó không cho phép đọc `this.text` trước `super()`; muốn kiểm tra giá trị, hãy kiểm tra tham số `text` trước khi gán.

## Vì sao cần khởi tạo field trước constructor lớp cha?

Một constructor lớp cha có thể gọi một instance method có thể được override. Khi lời gọi đó dispatch đến phiên bản của lớp con, phương thức override có thể quan sát field của lớp con trước khi các initializer và phần thân constructor của lớp con chạy.

Ví dụ:

```java
class Base {
    Base() {
        showState();
    }

    void showState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final int code;

    Child(int code) {
        this.code = code;
    }

    @Override
    void showState() {
        System.out.println(code);
    }
}
```

Khi tạo `new Child(42)`, lời gọi `super()` ngầm định chạy trước các câu lệnh thân constructor. `Base()` gọi `showState()`, và dispatch đến `Child.showState()`. Lúc này `code` chưa được gán nên chương trình in `0`; sau đó constructor `Child` mới gán `42`.

Với Flexible Constructor Bodies, có thể gán field blank trước lời gọi constructor lớp cha:

```java
class SaferChild extends Base {
    private final int code;

    SaferChild(int code) {
        if (code <= 0) {
            throw new IllegalArgumentException("code must be positive");
        }

        this.code = code;
        super();
    }

    @Override
    void showState() {
        System.out.println(code);
    }
}
```

Lần này `Base()` gọi `showState()` sau khi `code` đã được gán trong prologue, nên phương thức in `42`. Đây là một trường hợp cụ thể giúp constructor lớp cha không quan sát giá trị mặc định của field con.

Tuy nhiên, kỹ thuật này không làm cho việc gọi phương thức có thể override trong constructor lớp cha trở nên an toàn nói chung. Các field khác, đặc biệt field có initializer hoặc trạng thái cần nhiều bước thiết lập, vẫn có thể chưa sẵn sàng. Thiết kế tốt vẫn nên tránh để constructor gọi phương thức có thể bị override; nếu không thể thay đổi lớp cha, hãy giới hạn việc gán sớm vào những field thật sự cần thiết và kiểm tra mọi bất biến liên quan.

## Phân biệt `super(...)` và `this(...)`

Hai lời gọi này đều là constructor invocation và đều tạo ra early construction context, nhưng mục đích khác nhau:

| Lời gọi | Ý nghĩa | Cách dùng prologue thường gặp |
|---|---|---|
| `super(args)` | Gọi constructor của lớp cha trực tiếp | Kiểm tra tham số, tính toán đối số cho lớp cha, hoặc gán field blank của lớp hiện tại nếu cần |
| `this(args)` | Ủy quyền sang constructor khác trong cùng lớp | Kiểm tra dữ liệu và tính toán đối số cho constructor được ủy quyền |

Khi dùng `this(...)`, constructor được gọi sẽ chịu trách nhiệm hoàn tất chuỗi khởi tạo của lớp. Không gán field `final` blank của lớp trước lời gọi `this(...)`: quy tắc definite assignment yêu cầu field đó vẫn ở trạng thái chưa được gán sau danh sách đối số của alternate constructor invocation. Hãy để constructor đích khởi tạo field và tránh chia nhỏ logic khởi tạo giữa nhiều constructor.

Các biểu thức truyền vào `this(...)` cũng không được đọc field instance của đối tượng đang tạo:

```java
class Range {
    private final int min;
    private final int max;

    Range(int min, int max) {
        if (min > max) {
            throw new IllegalArgumentException("min > max");
        }
        this.min = min;
        this.max = max;
    }

    Range(int[] bounds) {
        if (bounds == null || bounds.length != 2) {
            throw new IllegalArgumentException("two bounds are required");
        }
        int lower = bounds[0];
        int upper = bounds[1];
        this(lower, upper);
    }
}
```

Constructor thứ hai kiểm tra và trích xuất dữ liệu từ tham số `bounds`, sau đó ủy quyền cho constructor thứ nhất bằng `this(lower, upper)`. Nó không truy cập field `min` hoặc `max` của instance đang tạo.

## Quy tắc với record

Record có quy tắc constructor riêng:

- Constructor canonical chịu trách nhiệm khởi tạo các component của record và không gọi `super(...)`.
- Constructor non-canonical phải ủy quyền tới canonical constructor bằng `this(...)`.
- Prologue của constructor non-canonical có thể đọc tham số, tạo biến cục bộ, xác thực dữ liệu và sau đó gọi `this(...)`.

Ví dụ:

```java
record Rectangle(float width, float height) {
    Rectangle(float[] dimensions) {
        if (dimensions == null || dimensions.length != 2) {
            throw new IllegalArgumentException("width and height are required");
        }

        float w = dimensions[0];
        float h = dimensions[1];
        if (w < 0 || h < 0) {
            throw new IllegalArgumentException("dimensions must be non-negative");
        }

        this(w, h);
    }
}
```

Các phép đọc trong prologue đều truy cập tham số hoặc biến cục bộ. Việc khởi tạo component được thực hiện bởi canonical constructor được gọi qua `this(...)`.

## Constructor không viết `super(...)` có tự có prologue không?

Không. Nếu thân constructor không chứa lời gọi constructor tường minh, Java chèn lời gọi `super()` ngầm định ở đầu. Prologue khi đó rỗng và các câu lệnh được viết trong constructor thuộc epilogue.

```java
class Child extends Parent {
    Child(int value) {
        validate(value); // Chạy sau super() ngầm định
    }
}
```

Muốn `validate(value)` chạy trước constructor lớp cha, hãy viết lời gọi tường minh sau phần kiểm tra:

```java
class Child extends Parent {
    Child(int value) {
        validateInput(value);
        super();
    }

    private static void validateInput(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("value must be non-negative");
        }
    }
}
```

Ở đây `validateInput` là phương thức `static`, nên không cần truy cập đối tượng `Child` đang tạo.

## Lưu ý về lớp lồng nhau

Quy tắc tập trung vào instance của lớp có constructor đang chạy. Một lớp lồng bên trong có thể truy cập instance của lớp bao ngoài qua `Outer.this` nếu đó là một enclosing instance đã tồn tại; instance đó không phải đối tượng `Inner` đang được tạo. Ngược lại, tạo một member inner class của chính lớp đang khởi tạo có thể cần tham chiếu ngầm tới `this` và vì vậy không hợp lệ trong early construction context.

```java
class Outer {
    int count;

    class Inner {
        Inner() {
            Outer.this.count++; // Truy cập enclosing instance đã tồn tại
            super();
        }
    }
}
```

Đây là trường hợp nâng cao; trong mã thông thường, nên giữ prologue đơn giản và tránh tạo đối tượng lồng nhau nếu việc đó cần dùng instance của lớp đang tạo.

## Thực hành nên áp dụng

1. **Xác thực càng sớm càng tốt.** Kiểm tra null, miền giá trị và các điều kiện bất biến của tham số trước khi gọi constructor lớp cha.
2. **Tính đối số trong biến cục bộ.** Khi đối số phức tạp, đặt phép tính vào biến cục bộ để dễ đọc, kiểm thử và xử lý exception.
3. **Giữ prologue độc lập với `this`.** Chỉ dùng tham số, biến cục bộ, thành viên static và các đối tượng đã có sẵn.
4. **Chỉ gán field sớm khi có lý do cụ thể.** Ngoại lệ gán field phục vụ trường hợp cần cung cấp trạng thái tối thiểu cho constructor lớp cha; không biến prologue thành nơi khởi tạo toàn bộ object.
5. **Không đọc field trước lời gọi constructor.** Nếu cần kiểm tra dữ liệu, hãy kiểm tra tham số trước khi gán field.
6. **Giữ một nơi chịu trách nhiệm khởi tạo.** Với `this(...)`, để constructor được ủy quyền xử lý các field và bất biến của lớp.
7. **Tránh gọi phương thức override từ constructor lớp cha.** Gán field sớm chỉ giảm một số rủi ro cụ thể, không bảo đảm mọi trạng thái của lớp con đã sẵn sàng.
8. **Không nhầm prologue với static initializer.** Prologue chạy cho mỗi lần tạo đối tượng; static initializer chạy một lần khi lớp được khởi tạo.
9. **Dùng tham số constructor khi đủ rõ.** Flexible Constructor Bodies mở rộng thứ tự viết mã, nhưng không thay thế thiết kế constructor đơn giản, có trách nhiệm rõ ràng.

## Biên dịch với JDK hiện đại

Flexible Constructor Bodies là tính năng ngôn ngữ ổn định từ Java 25. Ví dụ chỉ dùng tính năng này có thể biên dịch mà không bật preview:

```bash
javac --release 25 FlexibleConstructorDemo.java
java FlexibleConstructorDemo
```

Nếu dùng JDK mới hơn, có thể thay `25` bằng mức `--release` mà dự án hỗ trợ. Không cần `--enable-preview` cho Flexible Constructor Bodies trong Java 25 trở lên.

## Tài liệu tham khảo

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — đặc tả mục tiêu và trạng thái chính thức của tính năng trong Java 25.
- [Java SE 27 Language Guide: Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, giới hạn truy cập instance, gán field sớm và record.
- [Java Language Specification, Java SE 27, §8.8.7–§8.8.7.1](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html) — cấu trúc constructor body và constructor invocation.
- [JEP 447: Statements before `super(...)`](https://openjdk.org/jeps/447) — preview đầu tiên trong Java 22.
- [JEP 482: Flexible Constructor Bodies](https://openjdk.org/jeps/482) — preview lần thứ hai trong Java 23.
- [JEP 492: Flexible Constructor Bodies](https://openjdk.org/jeps/492) — preview lần thứ ba trong Java 24.
