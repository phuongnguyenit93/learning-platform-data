# Constructor linh hoạt

## Khởi tạo trường trước `super` theo các trường hợp được cho phép

Từ Java 25, **Flexible Constructor Bodies** là tính năng ổn định của ngôn ngữ Java theo [JEP 513](https://openjdk.org/jeps/513). Trên JDK 25, 26 và 27, có thể viết một số câu lệnh trong constructor trước lời gọi tường minh `super(...)` hoặc `this(...)`. Không cần bật preview để sử dụng tính năng này.

Một trường hợp quan trọng là gán giá trị cho một số instance field của chính lớp đang được tạo trước khi constructor của lớp cha chạy. Khả năng này giúp lớp con chuẩn bị trạng thái cần thiết trước khi constructor lớp cha gọi một phương thức có thể được lớp con override. Tuy nhiên, quy tắc không cho phép sử dụng tùy ý đối tượng đang khởi tạo: chỉ những phép gán field đáp ứng điều kiện của Java Language Specification mới hợp lệ.

Phần câu lệnh trước lời gọi constructor tường minh được gọi là *prologue*; phần sau lời gọi đó là *epilogue*. *Early construction context* bao gồm prologue và cả các biểu thức đối số của `super(...)` hoặc `this(...)`, vì vậy cùng các giới hạn truy cập đối tượng đang tạo cũng áp dụng cho đối số truyền vào constructor.

### Vì sao cần khởi tạo field trước `super(...)`?

Khi tạo đối tượng, Java cấp phát bộ nhớ cho các field và gán giá trị mặc định trước khi chạy constructor. Với kiểu số, giá trị mặc định thường là `0`; với `boolean` là `false`; với kiểu tham chiếu là `null`.

Constructor của lớp cha có thể gọi một phương thức instance đã được override ở lớp con. Java vẫn dùng dynamic dispatch trong lúc khởi tạo đối tượng, vì vậy phương thức của lớp con có thể chạy trước khi các field initializer của lớp con được thực thi.

Ví dụ sau có thể in `0` trong constructor của `Base`, dù `Child` khai báo `state = 42`:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private int state = 42;

    @Override
    void printState() {
        System.out.println(state);
    }
}

class Demo {
    public static void main(String[] args) {
        Child child = new Child();
        child.printState();
    }
}
```

Kết quả:

```text
0
42
```

Lời gọi `printState()` trong `Base()` chạy trước initializer `state = 42` của `Child`. Vì vậy, lần gọi đầu đọc giá trị mặc định `0`; sau khi constructor lớp cha hoàn tất, initializer của `Child` mới gán `42`.

### Trường hợp được phép: gán field chưa có initializer

Flexible Constructor Bodies cho phép constructor gán một instance field được khai báo trong chính lớp đó trước lời gọi `super(...)`, nếu field đáp ứng điều kiện sau:

- Field là instance field của lớp đang khai báo constructor, không phải field kế thừa từ lớp cha.
- Khai báo field không có initializer. Đây là field chưa được khởi tạo tại nơi khai báo, thường gọi là *blank field* hoặc *blank final field* nếu có `final`.
- Trong early construction context, field chỉ xuất hiện ở vế trái của phép gán đơn giản `=`. Không được đọc giá trị hiện tại của field trong cùng ngữ cảnh.
- Phép gán không nằm bên trong lambda expression hoặc khai báo inner class được tạo trong early construction context.

Ví dụ dưới đây hợp lệ trên JDK 25 trở lên:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final int state;

    Child(int input) {
        if (input < 0) {
            throw new IllegalArgumentException("input must not be negative");
        }

        // state là blank final field của chính Child.
        // Phép gán diễn ra trước khi Base() chạy.
        this.state = input;
        super();
    }

    @Override
    void printState() {
        System.out.println("state = " + state);
    }
}

class Demo {
    public static void main(String[] args) {
        new Child(42);
    }
}
```

Kết quả:

```text
state = 42
```

Trong prologue của `Child`, chương trình kiểm tra tham số rồi gán `this.state`. Sau đó `super()` mới gọi constructor `Base`; khi `Base` gọi `printState()`, phương thức override của `Child` đọc được `state` đã có giá trị `42`.

Field `state` có thể là `final` vì nó chưa có initializer và được gán đúng một lần. Các quy tắc definite assignment vẫn áp dụng: mọi đường đi hợp lệ của constructor phải gán blank final field trước khi constructor kết thúc, và không được gán field đó lần thứ hai.

### Những phép gán không được phép

Điều kiện quan trọng nhất là field phải chưa có initializer và phép gán không được đọc đối tượng đang khởi tạo. Bảng sau minh họa các trường hợp thường gặp:

Trong bảng, `name` và `count` được hiểu là instance field của lớp đang tạo, trừ khi dòng đó ghi rõ field được kế thừa.

| Mã trong prologue | Hợp lệ? | Lý do |
|---|---|---|
| `this.name = input;` | Có, nếu `name` là blank field của lớp hiện tại | `this` chỉ được dùng làm đích của phép gán field được phép. |
| `name = input;` | Có, với cùng điều kiện và khi tên không bị biến cục bộ/tham số che khuất | Field của lớp hiện tại ở vế trái phép gán đơn giản. |
| `int size = input.length();` | Có | Chỉ đọc tham số và gọi phương thức trên đối tượng tham số. |
| `name++;` hoặc `name += 1;` | Không | Các toán tử này cần đọc giá trị hiện tại của field. |
| `this.count = this.count + 1;` | Không | Vế phải đọc field của đối tượng đang khởi tạo; có thể dùng biến cục bộ hoặc tham số thay thế. |
| `this.printState();` hoặc `printState();` | Không | Gọi instance method của đối tượng đang khởi tạo. |
| `this::printState` hoặc `super.printState()` | Không | Tạo method reference tới instance đang tạo hoặc truy cập thành viên qua `super`. |
| `System.out.println(this);` | Không | Truyền hoặc quan sát đối tượng đang khởi tạo. |
| `super.name = input;` hoặc `name = input;` với `name` là instance field kế thừa | Không | Không được truy cập field của lớp cha trong early construction context của lớp con. |

Ngoài ra, không thể gán sớm một field đã có initializer:

```java
class Child extends Base {
    private int state = 10;

    Child(int input) {
        // Lỗi biên dịch: state đã có initializer trong khai báo.
        this.state = input;
        super();
    }
}
```

Nếu cần gán field trước `super(...)`, hãy bỏ initializer ở khai báo và thực hiện phép gán hợp lệ trong prologue. Không thay phép gán đơn giản bằng phép gán kết hợp, tăng/giảm, hoặc biểu thức cần đọc giá trị field.

### Các câu lệnh có thể đặt trong prologue

Prologue là phần câu lệnh đứng trước lời gọi constructor tường minh. Trong phần này, có thể thực hiện các công việc không tham chiếu đến instance đang được tạo, chẳng hạn:

- Kiểm tra tham số và ném ngoại lệ nếu dữ liệu không hợp lệ.
- Tính toán giá trị trung gian từ tham số hoặc biến cục bộ.
- Gọi static method để chuẩn hóa hoặc chuyển đổi dữ liệu.
- Tạo và sử dụng một đối tượng độc lập không cần instance đang được tạo làm enclosing instance.
- Gán blank instance field của chính lớp đang tạo theo điều kiện đã nêu.

Các biểu thức đối số của `super(...)` cũng nằm trong early construction context. Ví dụ, `super(this.limit)` không hợp lệ vì đọc field của instance đang tạo; nếu cần truyền giá trị, hãy tính nó từ tham số hoặc biến cục bộ trước lời gọi `super(...)`.

Ví dụ, có thể tách logic kiểm tra sang static method:

```java
class Child extends Base {
    private final String code;

    Child(String rawCode) {
        String normalized = Child.normalize(rawCode);
        this.code = normalized;
        super();
    }

    private static String normalize(String rawCode) {
        if (rawCode == null || rawCode.isBlank()) {
            throw new IllegalArgumentException("code is required");
        }
        return rawCode.trim().toUpperCase();
    }
}
```

`normalize` là static method nên không cần truy cập instance `Child` đang được tạo. Giá trị trả về được giữ trong biến cục bộ rồi gán vào blank final field `code` trước `super()`.

### Thứ tự khởi tạo và ý nghĩa của prologue

Theo JLS §12.5, quá trình khởi tạo một đối tượng lớp thông thường diễn ra theo thứ tự chính sau:

1. Java cấp phát bộ nhớ cho đối tượng và gán giá trị mặc định cho các instance field trong toàn bộ hệ thống lớp.
2. Gán tham số cho constructor được gọi.
3. Chạy các câu lệnh trong prologue của constructor, nếu có.
4. Thực hiện lời gọi constructor tường minh `super(...)` hoặc `this(...)`. Nếu constructor không có lời gọi tường minh, Java thực hiện lời gọi `super()` ngầm định trước phần thân constructor.
5. Khi chuỗi constructor lớp cha hoàn tất, Java chạy instance field initializer và instance initializer của lớp hiện tại theo thứ tự văn bản.
6. Chạy epilogue, tức các câu lệnh sau lời gọi constructor tường minh.

Vì vậy, muốn gán field trước khi constructor lớp cha chạy, phải đặt phép gán trong prologue và viết lời gọi `super(...)` tường minh phía sau. Nếu bỏ lời gọi này, Java chèn `super()` ngầm định trước các câu lệnh trong thân constructor; những câu lệnh đó không còn là prologue.

Thứ tự trên cũng giải thích vì sao field initializer của lớp con không thể thay thế phép gán sớm. Các initializer này chỉ chạy sau khi constructor lớp cha hoàn tất.

### Trường hợp lớp lồng nhau

Early construction context chỉ hạn chế việc truy cập instance của lớp đang được tạo. Trong constructor của một inner class, đối tượng của lớp bao ngoài là một instance khác; do đó, có thể truy cập thành viên của enclosing instance nếu có tham chiếu hợp lệ đến nó.

```java
class Outer {
    private int registrations;

    private void register() {
        registrations++;
    }

    class Inner extends Base {
        Inner() {
            // Outer.this là enclosing instance, không phải Inner đang tạo.
            Outer.this.register();
            super();
        }
    }
}
```

Ngược lại, không thể tạo một inner class mà việc tạo nó cần chính instance `this` của lớp đang khởi tạo làm enclosing instance. Ví dụ `new InnerHelper()` trong prologue của constructor `Outer` không hợp lệ nếu `InnerHelper` là inner member class của `Outer`.

### Constructor của record

Record có quy tắc constructor riêng. Canonical constructor khởi tạo các component field và không được gọi `super(...)` hoặc `this(...)` tường minh. Noncanonical constructor phải gọi canonical constructor thông qua `this(...)`; các câu lệnh chuẩn bị dữ liệu và kiểm tra tham số có thể đứng trước lời gọi đó.

```java
record Pair<T extends Number>(T x, T y) { }

record Rectangle(float width, float height) {
    Rectangle(Pair<Float> corner) {
        float widthValue = corner.x().floatValue();
        float heightValue = corner.y().floatValue();

        if (widthValue < 0 || heightValue < 0) {
            throw new IllegalArgumentException("dimensions must not be negative");
        }

        // Delegates to the canonical constructor, which initializes components.
        this(widthValue, heightValue);
    }
}
```

Trong trường hợp này, prologue dùng dữ liệu đầu vào để tính toán và kiểm tra. Việc gán `width` và `height` được thực hiện bởi canonical constructor. Không áp dụng cách gán blank field trước `super(...)` của lớp thông thường cho component field của record.

### Lịch sử và trạng thái theo JDK

| JDK | JEP | Trạng thái |
|---|---|---|
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | Preview lần đầu với tên *Statements before super(...)*. |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Preview lần thứ hai, đổi tên thành *Flexible Constructor Bodies* và bổ sung khả năng gán field của chính lớp trước lời gọi constructor. |
| Java 24 | [JEP 492](https://openjdk.org/jeps/492) | Preview lần thứ ba. |
| Java 25 | [JEP 513](https://openjdk.org/jeps/513) | Tính năng được hoàn tất và trở thành một phần ổn định của Java. |
| Java 26–27 | — | Tiếp tục sử dụng tính năng ổn định; không cần cờ preview. |

Vì tính năng đã hoàn tất từ Java 25, mã nguồn nhắm đến JDK 25 trở lên không cần dùng `--enable-preview`. Các ví dụ cũ gắn với preview của Java 22–24 chỉ có ý nghĩa lịch sử; khi phát triển hiện tại, hãy dựa vào đặc tả và compiler của JDK đang triển khai.

### Biên dịch và chạy

Với JDK 25 trở lên, có thể biên dịch mã dùng Flexible Constructor Bodies mà không bật preview:

```bash
javac --release 25 Demo.java
java Demo
```

Nếu dự án dùng JDK 27, có thể đặt `--release 25` để giới hạn ngôn ngữ và API mục tiêu ở Java 25, là phiên bản đầu tiên có tính năng ổn định. Không thêm `--enable-preview` cho tính năng này.

### Khuyến nghị sử dụng

- Dùng phép gán trước `super(...)` khi lớp cha có thể gọi phương thức được override và phương thức lớp con cần một blank field có giá trị ngay trong thời gian constructor lớp cha chạy.
- Chỉ gán field được khai báo trong chính lớp hiện tại, chưa có initializer; với blank `final` field, bảo đảm mọi đường đi của constructor đều gán đúng một lần.
- Dùng tham số, biến cục bộ và static helper để kiểm tra hoặc chuẩn bị giá trị. Không đọc field, gọi instance method hay truyền `this` trong prologue.
- Không coi tính năng này là lý do để gọi phương thức có thể override trong constructor. Thiết kế an toàn hơn thường là tránh gọi phương thức overridable trong constructor của lớp cha; phép gán sớm chỉ giải quyết trường hợp cần kiểm soát thứ tự khởi tạo cụ thể.

### Tài liệu tham khảo

- [Flexible Constructor Bodies — Java SE 27 Language Guide](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 482: Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482)
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492)
- [JEP 447: Statements before super(...) (Preview)](https://openjdk.org/jeps/447)
- [Java Language Specification, Java SE 25 — §6.5.6.1 Simple Expression Names](https://docs.oracle.com/javase/specs/jls/se25/html/jls-6.html#jls-6.5.6.1)
- [Java Language Specification, Java SE 25 — §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7)
- [Java Language Specification, Java SE 25 — §12.5 Creation of New Class Instances](https://docs.oracle.com/javase/specs/jls/se25/html/jls-12.html#jls-12.5)
