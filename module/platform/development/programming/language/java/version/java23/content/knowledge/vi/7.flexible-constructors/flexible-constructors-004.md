# Phần lệnh trước và sau lời gọi constructor tường minh

Flexible Constructor Bodies cho phép một constructor có các câu lệnh ở cả trước và sau lời gọi constructor tường minh `super(...)` hoặc `this(...)`. Phần trước dùng để kiểm tra tham số, tính toán đối số và trong trường hợp phù hợp khởi tạo field của chính lớp đang tạo. Phần sau chạy khi lời gọi constructor được ủy quyền đã hoàn tất, vì vậy có thể thao tác với đối tượng hiện tại như trong phần thân constructor thông thường.

**Trên JDK 27, đây là tính năng ngôn ngữ ổn định từ Java 25 qua JEP 513.** Khi biên dịch bằng JDK 25 trở lên, không cần bật preview cho Flexible Constructor Bodies. Nội dung dưới đây mô tả hành vi ổn định hiện hành; các cờ preview từng cần ở những bản Java cũ không phải cách sử dụng hiện tại.

## 1. Cấu trúc constructor hiện hành

Trong Java hiện đại, thân constructor có thể gồm ba phần theo thứ tự:

```java
class Parent {
    Parent(String value) {
        // Khởi tạo phần trạng thái của lớp cha.
    }
}

class Child extends Parent {
    private final String value;

    Child(String input) {
        // Prologue: câu lệnh trước lời gọi constructor
        String normalized = normalize(input);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("input must not be empty");
        }

        super(normalized); // Constructor invocation

        // Epilogue: câu lệnh sau lời gọi constructor
        this.value = normalized;
        logCreation();
    }

    private static String normalize(String input) {
        return input == null ? "" : input.trim();
    }

    private void logCreation() {
        System.out.println("Created: " + value);
    }
}
```

Hai phần có tên gọi chính thức:

| Phần | Vị trí | Vai trò |
|---|---|---|
| Prologue | Các `BlockStatements` trước lời gọi constructor tường minh | Kiểm tra dữ liệu, chuẩn hóa đầu vào, tính đối số và thực hiện các bước chuẩn bị được phép |
| Constructor invocation | Một lời gọi `this(...)` hoặc `super(...)` | Ủy quyền khởi tạo cho constructor khác của cùng lớp hoặc lớp cha trực tiếp |
| Epilogue | Các `BlockStatements` sau lời gọi constructor | Hoàn tất trạng thái đối tượng sau khi constructor được ủy quyền chạy xong |

`this(...)` gọi một constructor khác trong cùng lớp. `super(...)` gọi constructor của lớp cha trực tiếp. Một constructor chỉ có tối đa một constructor invocation tường minh; không thể gọi cả `this(...)` và `super(...)` trong cùng một constructor. Lời gọi phải xuất hiện trực tiếp trong thân constructor, không đặt bên trong `if`, vòng lặp hoặc một block lồng nhau.

Nếu constructor không viết lời gọi tường minh, Java tự chèn lời gọi `super()` không tham số ở đầu quá trình khởi tạo. Trong trường hợp đó, prologue rỗng và các câu lệnh được viết trong thân constructor thuộc epilogue. Lời gọi ngầm này chỉ hợp lệ khi lớp cha có constructor không tham số mà constructor hiện tại được phép truy cập.

## 2. Prologue: chuẩn bị trước khi gọi constructor

Prologue chạy trước `super(...)` hoặc `this(...)`. Đây là vị trí hữu ích để kiểm tra dữ liệu đầu vào sớm, chuyển đổi dữ liệu và tạo các đối số phức tạp cho constructor được gọi.

Ví dụ dưới đây chuẩn hóa mã khách hàng và từ chối dữ liệu không hợp lệ trước khi gọi constructor lớp cha:

```java
import java.util.Locale;

class Entity {
    private final String code;

    Entity(String code) {
        this.code = code;
        System.out.println("Entity created: " + code);
    }
}

final class Customer extends Entity {
    private final String displayCode;

    Customer(String rawCode) {
        String normalized = normalize(rawCode);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("Customer code is required");
        }

        super(normalized);
        this.displayCode = normalized;
    }

    private static String normalize(String value) {
        return value == null ? "" : value.trim().toUpperCase(Locale.ROOT);
    }

    String displayCode() {
        return displayCode;
    }
}
```

Trong ví dụ này, `normalized` là biến cục bộ. `normalize` là phương thức `static`, nên prologue có thể gọi nó mà không cần truy cập đối tượng `Customer` đang được tạo. Nếu dữ liệu không hợp lệ, constructor ném exception và lời gọi `Entity(...)` không diễn ra.

Prologue cũng có thể tính toán giá trị cho đối số của `super(...)`:

```java
class Message {
    Message(String payload) {
        System.out.println("Payload: " + payload);
    }
}

final class JsonMessage extends Message {
    JsonMessage(String source) {
        String payload = source == null ? "{}" : source.trim();
        if (payload.isEmpty()) {
            throw new IllegalArgumentException("Empty payload");
        }
        super(payload);
    }
}
```

Sau khi prologue hoàn tất bình thường, Java đánh giá biểu thức định danh lớp bao quanh (nếu lời gọi `super` có qualifier) và các đối số của constructor theo thứ tự từ trái sang phải, rồi mới gọi constructor được chọn. Các biểu thức đối số vẫn thuộc early construction context, nên chúng cũng không được đọc field hoặc gọi phương thức instance của đối tượng đang tạo.

Lợi ích là phần chuẩn bị được viết thành các câu lệnh có tên biến rõ ràng, dễ đọc và dễ kiểm tra. Trước khi tính năng này được hoàn thiện, lập trình viên thường phải đưa toàn bộ biểu thức vào đối số của `super(...)` hoặc chuyển logic sang một phương thức phụ.

## 3. Giới hạn của early construction context

Prologue và các biểu thức đối số của `this(...)` hoặc `super(...)` thuộc *early construction context* (ngữ cảnh khởi tạo sớm). Ở thời điểm này, constructor của lớp cha chưa hoàn tất và đối tượng của lớp hiện tại chưa sẵn sàng để sử dụng như một đối tượng bình thường.

Trong ngữ cảnh khởi tạo sớm, không được đọc hoặc sử dụng instance đang được tạo theo cách thông thường. Các trường hợp bị cấm gồm:

- Dùng `this` như một biểu thức độc lập hoặc truyền đối tượng hiện tại cho phương thức khác.
- Đọc field của lớp hiện tại hoặc field instance kế thừa từ lớp cha.
- Gọi phương thức instance của lớp hiện tại, kể cả phương thức được viết không có tiền tố `this`.
- Truy cập field hoặc gọi phương thức của lớp cha qua `super`.

Các đoạn sau không hợp lệ:

```java
class InvalidChild extends Parent {
    private String name;

    InvalidChild(String name) {
        System.out.println(this.name); // Lỗi: đọc field của instance
        validateName();                // Lỗi: gọi instance method
        super(name);
    }

    private void validateName() {
        // ...
    }
}
```

Đối số của constructor invocation cũng thuộc early construction context. Vì vậy, `super(getName())` không hợp lệ nếu `getName()` là phương thức instance của đối tượng đang tạo; `super(this.name)` cũng không hợp lệ vì nó đọc field qua `this`.

Những thao tác thường dùng được trong prologue gồm:

- Đọc tham số constructor và biến cục bộ đã khai báo trước đó.
- Khai báo biến cục bộ, dùng điều kiện, vòng lặp, `switch`, block và `throw`.
- Đọc hằng số hoặc field `static` và gọi phương thức `static`.
- Tạo hoặc sử dụng đối tượng độc lập không cần instance đang tạo.
- Gán field của chính lớp đang được khởi tạo theo quy tắc đặc biệt ở phần tiếp theo.

Quy tắc này giữ cho constructor lớp cha không quan sát được một đối tượng con đang ở trạng thái chưa khởi tạo thông qua những truy cập instance tùy ý trong prologue.

## 4. Gán field của lớp hiện tại trước `super(...)`

Flexible Constructor Bodies cho phép một ngoại lệ có chủ đích: constructor có thể gán field của chính lớp đang được tạo trước lời gọi `super(...)`. Đây là phép gán khởi tạo, không phải quyền truy cập instance nói chung. Bạn vẫn không thể đọc giá trị field, gọi phương thức instance hoặc dùng các phép toán cần đọc giá trị cũ như `this.count++` trong prologue.

Tình huống hữu ích là lớp cha gọi một phương thức có thể bị lớp con override trong constructor của nó. Trước đây, phương thức override có thể đọc field của lớp con khi field đó vẫn mang giá trị mặc định `0`, `false` hoặc `null`. Với JEP 513, lớp con có thể gán field trước khi gọi constructor lớp cha:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base state");
    }
}

final class Child extends Base {
    private final int limit;

    Child(int limit) {
        if (limit < 0) {
            throw new IllegalArgumentException("limit must be non-negative");
        }

        this.limit = limit;
        super();
    }

    @Override
    void printState() {
        System.out.println("Child limit: " + limit);
    }

    public static void main(String[] args) {
        new Child(42);
    }
}
```

Kết quả:

```text
Child limit: 42
```

`limit` là blank `final` field, tức field `final` chưa có biểu thức khởi tạo tại khai báo. Prologue gán giá trị đúng một lần trước khi gọi `Base()`. Khi constructor `Base` gọi `printState()`, phương thức override của `Child` đọc được giá trị `42`.

Có một chi tiết về thứ tự khởi tạo cần nhớ: sau khi constructor lớp cha chạy xong, Java thực thi các biểu thức khởi tạo field và các instance initializer của lớp hiện tại, theo thứ tự văn bản. Sau đó epilogue mới chạy. Do đó, nếu một field đã có initializer tại khai báo, initializer đó có thể ghi đè giá trị đã gán trong prologue:

```java
class Base {
    Base() {
        printState();
    }

    void printState() {
        System.out.println("Base state");
    }
}

class ChildWithInitializer extends Base {
    private int level = 1;

    ChildWithInitializer(int level) {
        this.level = level;
        super();
        // Sau super() và instance initializer, level có giá trị 1.
    }
}
```

Trong trường hợp cần giữ giá trị đã chuẩn bị trước `super(...)`, hãy dùng field chưa có initializer tại khai báo và tuân thủ quy tắc definite assignment đối với `final`. Nếu field có initializer, thường nên gán giá trị mong muốn trong epilogue sau khi `super(...)` hoàn tất.

Khả năng gán field sớm không biến việc gọi phương thức override từ constructor lớp cha thành một thiết kế tốt. Đối tượng con vẫn chưa hoàn tất toàn bộ quá trình khởi tạo; phương thức override có thể phụ thuộc vào những field khác chưa được gán hoặc thực hiện side effect không mong muốn. Hãy tránh gọi phương thức có thể override trong constructor lớp cha khi có thể kiểm soát thiết kế đó.

## 5. Epilogue: hoàn tất sau lời gọi constructor

Epilogue gồm các câu lệnh sau constructor invocation. Với lời gọi `super(...)`, epilogue chạy sau khi constructor lớp cha kết thúc bình thường và sau khi các field initializer cùng instance initializer của lớp hiện tại đã chạy. Ở phần này, có thể đọc field, gọi phương thức instance và dùng `this` theo quy tắc Java thông thường.

Ví dụ:

```java
class AccountBase {
    AccountBase(String id) {
        System.out.println("Base initialized: " + id);
    }
}

final class Account extends AccountBase {
    private final String id;
    private boolean ready;

    Account(String rawId) {
        String normalized = rawId == null ? "" : rawId.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("id is required");
        }

        super(normalized);

        this.id = normalized;
        this.ready = true;
        logReady();
    }

    private void logReady() {
        System.out.println("Account ready: " + id + ", ready=" + ready);
    }
}
```

Trong ví dụ, `normalized` được tạo và kiểm tra trong prologue. Sau khi `AccountBase(...)` hoàn tất, epilogue gán `id`, cập nhật `ready` và gọi `logReady()`. Phương thức instance chỉ được gọi ở giai đoạn đối tượng đã đi qua lời gọi constructor lớp cha.

## 6. Thứ tự thực thi và constructor delegation

Để hiểu kết quả của prologue và epilogue, cần nhìn vào toàn bộ chuỗi khởi tạo:

1. Bộ nhớ cho object được cấp phát và các field instance nhận giá trị mặc định của kiểu (`0`, `false`, `null`, ...).
2. Tham số của constructor được gán từ các đối số truyền vào.
3. Prologue của constructor hiện tại chạy, nếu có lời gọi tường minh.
4. Lời gọi `super(...)` hoặc `this(...)` được thực hiện.
5. Trong constructor của chuỗi thực hiện lời gọi `super(...)`, sau khi constructor lớp cha kết thúc bình thường, các field initializer và instance initializer của lớp đó chạy theo thứ tự khai báo.
6. Epilogue của constructor đang xét chạy sau khi lời gọi `this(...)` hoặc `super(...)` trả về bình thường.

Khi constructor gọi `this(...)`, constructor được gọi sẽ tiếp tục chuỗi khởi tạo. Chuỗi đó cuối cùng phải đi đến một constructor gọi `super(...)` hoặc lời gọi `super()` ngầm định. Các field initializer và instance initializer của lớp được thực thi trong nhánh constructor thực hiện lời gọi `super`, sau đó epilogue của constructor đó chạy. Khi nó trả về, epilogue của constructor đã gọi `this(...)` mới tiếp tục. Java không thực thi lại field initializer cho mỗi lần constructor cùng lớp ủy quyền qua `this(...)`.

Ví dụ về chuẩn hóa trước `this(...)` và phần hoàn tất sau khi constructor được ủy quyền trả về:

```java
final class User {
    private final String name;
    private final int age;

    User(String rawName) {
        String normalized = rawName == null ? "" : rawName.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name is required");
        }

        this(normalized, 0);
        System.out.println("Created user: " + this.name);
    }

    User(String name, int age) {
        if (age < 0) {
            throw new IllegalArgumentException("age must be non-negative");
        }

        super();
        this.name = name;
        this.age = age;
    }
}
```

Constructor `User(String rawName)` thực hiện kiểm tra trước `this(...)`. Constructor hai tham số gọi `super()` và khởi tạo các field. Khi constructor hai tham số kết thúc, epilogue của constructor một tham số tiếp tục và có thể đọc `this.name`.

Một constructor không được tạo chuỗi `this(...)` gọi vòng lặp trực tiếp hoặc gián tiếp. Trình biên dịch phát hiện lỗi khi một constructor cuối cùng gọi lại chính nó thông qua các constructor khác.

## 7. Constructor của record

Record không cho phép constructor gọi `super(...)` trực tiếp. Constructor không canonical (constructor có tham số khác danh sách component) phải ủy quyền tới canonical constructor bằng `this(...)`. Prologue vẫn có thể phân tích và kiểm tra dữ liệu trước lời gọi này.

```java
record Size(int width, int height) {
    Size(String text) {
        if (text == null) {
            throw new IllegalArgumentException("size is required");
        }

        String[] parts = text.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("Expected WIDTHxHEIGHT");
        }

        int width = Integer.parseInt(parts[0].trim());
        int height = Integer.parseInt(parts[1].trim());
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("Dimensions must be positive");
        }

        this(width, height);
    }
}
```

Constructor `Size(String)` phân tích chuỗi và kiểm tra hai kích thước trong prologue, sau đó chuyển các giá trị sang canonical constructor bằng `this(width, height)`. Canonical constructor chịu trách nhiệm thiết lập các component của record. Compact canonical constructor là một dạng khác: nó không chứa lời gọi `this(...)` hoặc `super(...)` tường minh, và trình biên dịch tự gán các component field từ tham số sau khi phần thân compact constructor hoàn tất.

**Lưu ý về preview trên JDK 27:** tài liệu Oracle ghi nhận rằng khi bật preview features, các giới hạn early-construction cũng được áp dụng cho toàn bộ mã constructor của record trong bối cảnh phát triển value classes. Đây là tương tác với tính năng preview riêng của JDK 27. Các ví dụ trong bài mô tả chế độ ngôn ngữ ổn định, không bật preview; nếu dự án bật preview vì tính năng khác, hãy kiểm tra lại quy tắc record constructor tương ứng.

## 8. Phân biệt trạng thái theo phiên bản Java

Tính năng được thử nghiệm trước khi trở thành một phần ổn định của ngôn ngữ:

| Phiên bản | JEP | Trạng thái |
|---|---|---|
| Java 22 | [JEP 447](https://openjdk.org/jeps/447) | Preview lần đầu, tên ban đầu là Statements before `super(...)` |
| Java 23 | [JEP 482](https://openjdk.org/jeps/482) | Preview lần hai, đổi tên thành Flexible Constructor Bodies và mở rộng quy tắc gán field |
| Java 24 | [JEP 492](https://openjdk.org/jeps/492) | Preview lần ba |
| Java 25 | [JEP 513](https://openjdk.org/jeps/513) | Hoàn tất, trở thành tính năng ổn định |
| Java 26 và Java 27 | — | Tiếp tục là tính năng ổn định của ngôn ngữ |

Vì Java 23 chỉ có phiên bản preview, không nên dùng tài liệu preview của Java 23 hoặc Java 24 làm hướng dẫn bật tính năng cho môi trường hiện tại. Trên JDK 25 trở lên, sử dụng cú pháp trực tiếp và không thêm `--enable-preview` cho tính năng này. Ví dụ, có thể biên dịch mã với mức tương thích Java 25 bằng JDK mới hơn:

```bash
javac --release 25 Example.java
java Example
```

Đối với ứng dụng mới hoặc nhánh nâng cấp đang dùng JDK 25+, hãy giữ mã theo đặc tả ổn định của JEP 513.

## 9. Khi nào nên dùng prologue và epilogue?

Prologue hữu ích khi constructor cần từ chối dữ liệu sai trước khi gọi constructor lớp cha, tính toán đối số có nhiều bước, hoặc gán một blank field của lớp hiện tại trước khi constructor lớp cha có thể gọi phương thức override. Epilogue phù hợp với việc hoàn tất trạng thái phụ thuộc vào lớp cha đã khởi tạo, gọi phương thức instance và thực hiện các bước hậu khởi tạo nhẹ.

Một số nguyên tắc thực hành:

- Giữ prologue ngắn, xác định và dễ kiểm thử. Ưu tiên kiểm tra tham số, chuẩn hóa chuỗi, tính toán số học và tạo giá trị đối số.
- Chỉ dùng gán field sớm khi có lý do về thứ tự khởi tạo. Chú ý field initializer có thể chạy sau `super(...)` và ghi đè giá trị vừa gán.
- Không truy cập field hoặc phương thức instance trong early construction context. Nếu cần đọc trạng thái đối tượng, chuyển công việc đó sang epilogue.
- Tránh I/O, truy cập mạng, truy vấn cơ sở dữ liệu, chờ khóa hoặc khởi tạo tài nguyên nặng trong constructor. Dùng factory, builder hoặc bước khởi tạo tường minh khi công việc có side effect hoặc có thể thất bại lâu.
- Tránh để constructor lớp cha gọi phương thức có thể override. Việc gán field sớm giải quyết một số trường hợp đọc giá trị mặc định, nhưng không làm cho việc công bố một object chưa hoàn tất trở nên an toàn.
- Dùng `this(...)` để gom logic khởi tạo dùng chung vào một constructor chính, tránh lặp quy tắc gán field và kiểm tra dữ liệu.
- Với record, dùng constructor không canonical để chuyển đổi hoặc xác thực dữ liệu đầu vào rồi ủy quyền tới canonical constructor.

## Kết luận

Prologue và epilogue cho phép tổ chức quá trình khởi tạo quanh lời gọi constructor tường minh một cách rõ ràng. Prologue dành cho dữ liệu đầu vào và các bước chuẩn bị không truy cập instance đang tạo; epilogue chạy sau constructor được ủy quyền và có thể hoàn tất trạng thái đối tượng. Trên Java 25, Java 26 và Java 27, Flexible Constructor Bodies là tính năng ổn định qua JEP 513, nên mã ứng dụng hiện tại không cần bật preview.

## Tài liệu tham khảo

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [JEP 492 — Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492)
- [JEP 482 — Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482)
- [JEP 447 — Statements before `super(...)` (Preview)](https://openjdk.org/jeps/447)
- [Oracle Java 27 Language Updates — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Specification, Java SE 27 — §8.8.7 Constructor Body and §8.8.7.1 Constructor Invocations](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-8.html#jls-8.8.7)
- [Java Language Specification, Java SE 27 — §12.5 Creation of New Class Instances](https://docs.oracle.com/en/java/javase/27/docs/specs/jls/jls-12.html#jls-12.5)
- [Oracle JDK 25 — Significant Changes](https://docs.oracle.com/en/java/javase/25/migrate/significant-changes-jdk-25.html)
