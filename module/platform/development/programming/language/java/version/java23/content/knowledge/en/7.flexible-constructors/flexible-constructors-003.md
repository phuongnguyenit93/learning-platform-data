# Bài toán kiểm tra tham số trước `super` hoặc `this`

Khi viết constructor, ta thường cần kiểm tra dữ liệu đầu vào trước khi gọi constructor của lớp cha bằng `super(...)` hoặc chuyển việc khởi tạo cho constructor khác trong cùng lớp bằng `this(...)`. Ví dụ, một `Employee` cần từ chối mức lương âm trước khi constructor của `Person` chạy; một `RetryConfig` cần chuẩn hóa mã thao tác và tính số lần thử trước khi gọi constructor nhận đầy đủ dữ liệu.

Từ **JDK 25**, Java cho phép đặt các câu lệnh trong constructor trước lời gọi `super(...)` hoặc `this(...)`. Cơ chế này có tên *Flexible Constructor Bodies* và đã trở thành tính năng ổn định qua JEP 513. Nhờ đó, việc kiểm tra tham số và chuẩn bị đối số có thể được viết ngay trong constructor, theo đúng thứ tự xử lý.

## 1. Phiên bản Java và trạng thái tính năng

Flexible Constructor Bodies được phát triển qua các bản preview trước khi trở thành tính năng chính thức:

| Phiên bản JDK | JEP | Trạng thái |
| --- | --- | --- |
| JDK 22 | JEP 447 — Statements before `super(...)` | Preview lần đầu |
| JDK 23 | JEP 482 — Flexible Constructor Bodies | Preview lần hai |
| JDK 24 | JEP 492 — Flexible Constructor Bodies | Preview lần ba |
| **JDK 25** | **JEP 513 — Flexible Constructor Bodies** | **Ổn định, không còn preview** |

Các ví dụ trong bài sử dụng cú pháp ổn định từ JDK 25, tiếp tục dùng được trên JDK 26 và các bản Java hiện đại. Khi biên dịch với JDK 25 trở lên, không cần bật `--enable-preview` cho tính năng này. Nếu dự án vẫn đặt mức ngôn ngữ thấp hơn 25, chẳng hạn `--release 23` hoặc `--release 24`, compiler sẽ không chấp nhận cú pháp đã được chuẩn hóa ở JDK 25.

Vì vậy, khi đọc tài liệu Java 23, cần phân biệt thời điểm tính năng được giới thiệu với trạng thái hiện tại của nó. Cú pháp preview trong JDK 23 không phải cách cấu hình cần dùng cho một dự án đã nâng lên JDK 25 trở lên.

## 2. Vì sao cần kiểm tra trước khi gọi constructor khác?

Trước Flexible Constructor Bodies, lời gọi `this(...)` hoặc `super(...)` phải là câu lệnh đầu tiên trong constructor. Điều này khiến một yêu cầu tưởng như đơn giản trở nên khó diễn đạt: ta muốn từ chối dữ liệu sai trước khi constructor lớp cha thực hiện công việc của nó.

Giả sử lớp cha thực hiện ghi log, đăng ký tài nguyên hoặc gọi một dịch vụ bên ngoài trong constructor. Nếu dữ liệu chỉ được kiểm tra sau khi gọi `super(...)`, các tác động đó đã xảy ra trước khi phát hiện đầu vào không hợp lệ. Việc kiểm tra sớm giúp constructor thất bại ngay tại ranh giới nhận dữ liệu.

Một bài toán khác là cần tính nhiều đối số từ một tham số đầu vào. Ví dụ, constructor nhận chuỗi thời gian `"09:45"`, trong khi lớp cha cần hai số nguyên là giờ và phút. Khi có prologue, ta có thể phân tích chuỗi, kiểm tra giới hạn, rồi truyền các biến đã chuẩn bị vào `super(hour, minute)`.

## 3. Cấu trúc constructor linh hoạt

Constructor hiện có thể chứa một nhóm câu lệnh trước lời gọi constructor và một nhóm câu lệnh sau lời gọi đó:

```java
class Child extends Parent {
    Child(Input input) {
        // Prologue: kiểm tra và chuẩn bị dữ liệu
        var prepared = validate(input);

        super(prepared);

        // Epilogue: tiếp tục khởi tạo phần của Child
        finishInitialization();
    }
}
```

Nhóm câu lệnh đứng trước `super(...)` hoặc `this(...)` được gọi là **prologue**. Nhóm câu lệnh đứng sau lời gọi đó được gọi là **epilogue**. Lời gọi constructor tường minh chỉ xuất hiện tối đa một lần trong thân constructor.

Một constructor có thể chọn một trong hai hướng:

- `super(...)`: gọi constructor của lớp cha trực tiếp.
- `this(...)`: gọi một constructor khác trong cùng lớp để tập trung logic khởi tạo.

Hai lời gọi này thay thế lẫn nhau trong một constructor. Một constructor không thể vừa gọi `this(...)` vừa gọi `super(...)` tường minh; constructor được ủy quyền bằng `this(...)` sẽ tiếp tục xử lý chuỗi khởi tạo của nó.

**Chú ý về lời gọi ngầm định:** nếu thân constructor không có lời gọi `super(...)` hoặc `this(...)` tường minh, Java chèn lời gọi `super()` ngầm định trước các câu lệnh thân constructor. Khi đó, các câu lệnh đã viết là phần epilogue. Muốn kiểm tra trước constructor không tham số của lớp cha, hãy viết rõ `super()` sau phần kiểm tra.

## 4. Kiểm tra tham số trước `super(...)`

Ví dụ sau mô phỏng một nhân viên kế thừa từ `Person`. Lớp `Person` chỉ được khởi tạo sau khi mã nhân viên và mức lương đã hợp lệ.

```java
import java.util.Objects;

class Person {
    Person(String name) {
        System.out.println("Person initialized: " + name);
    }
}

final class Employee extends Person {
    private final String name;
    private final long salary;

    Employee(String name, long salary) {
        String checkedName = requireName(name);

        if (salary < 0) {
            throw new IllegalArgumentException("salary must be non-negative");
        }

        // Chỉ gọi constructor lớp cha sau khi dữ liệu hợp lệ.
        super(checkedName);

        this.name = checkedName;
        this.salary = salary;
    }

    private static String requireName(String name) {
        Objects.requireNonNull(name, "name");
        String normalized = name.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("name must not be blank");
        }
        return normalized;
    }
}
```

Trình tự xử lý của `Employee` là:

1. Nhận `name` và `salary` từ tham số constructor.
2. Gọi hàm `static` `requireName` để kiểm tra null, loại bỏ khoảng trắng thừa và từ chối chuỗi rỗng.
3. Kiểm tra `salary` không âm.
4. Chỉ khi các bước kiểm tra thành công, gọi `super(checkedName)`.
5. Sau khi constructor `Person` hoàn tất, gán các trường riêng của `Employee`.

Nếu `name` hoặc `salary` không hợp lệ, exception được ném ra trong prologue và constructor `Person` chưa được gọi. Điều này hữu ích khi constructor lớp cha có side effect hoặc cần dữ liệu đầu vào đã chuẩn hóa.

### Tính toán nhiều đối số trước `super(...)`

Prologue cũng có thể thực hiện nhiều bước xử lý, khai báo biến cục bộ và dùng các câu lệnh điều kiện hoặc vòng lặp. Ví dụ, lớp cha cần giờ và phút, còn lớp con nhận một chuỗi:

```java
class Time {
    Time(int hour, int minute) {
        System.out.printf("Time: %02d:%02d%n", hour, minute);
    }
}

final class Meeting extends Time {
    private final String title;

    Meeting(String title, String text) {
        String[] parts = text.split(":", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("time must use HH:mm format");
        }

        int hour = Integer.parseInt(parts[0]);
        int minute = Integer.parseInt(parts[1]);
        if (hour < 0 || hour > 23 || minute < 0 || minute > 59) {
            throw new IllegalArgumentException("time is out of range");
        }

        super(hour, minute);
        if (title == null || title.isBlank()) {
            throw new IllegalArgumentException("title must not be blank");
        }
        this.title = title.strip();
    }
}
```

Việc phân tích và kiểm tra diễn ra trước khi `Time` được khởi tạo. Nếu chuỗi sai định dạng hoặc nằm ngoài giới hạn, `Time` không được gọi. Đối số của `super(...)` có thể lấy từ các biến cục bộ đã chuẩn bị trong prologue.

## 5. Kiểm tra và chuẩn hóa trước `this(...)`

`this(...)` thường được dùng để tránh lặp logic giữa các constructor cùng lớp. Flexible Constructor Bodies cũng cho phép kiểm tra tham số và tính toán giá trị mặc định trước khi chuyển quyền khởi tạo sang constructor khác.

Ví dụ, `RetryConfig` có constructor rút gọn nhận mã thao tác. Số lần thử được xác định từ loại thao tác, sau đó constructor chuyển dữ liệu đã chuẩn hóa sang constructor đầy đủ:

```java
import java.util.Locale;
import java.util.Objects;

final class RetryConfig {
    private final String operation;
    private final int maxAttempts;

    RetryConfig(String rawOperation) {
        String normalized = normalizeOperation(rawOperation);
        int attempts = normalized.startsWith("critical-") ? 5 : 1;

        this(normalized, attempts);
    }

    private RetryConfig(String operation, int maxAttempts) {
        this.operation = operation;

        if (maxAttempts < 1) {
            throw new IllegalArgumentException("maxAttempts must be positive");
        }
        this.maxAttempts = maxAttempts;
    }

    private static String normalizeOperation(String operation) {
        Objects.requireNonNull(operation, "operation");
        String normalized = operation.strip().toLowerCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException("operation must not be blank");
        }
        return normalized;
    }
}
```

Constructor thứ nhất chỉ xử lý dữ liệu đầu vào và quyết định số lần thử. Constructor thứ hai tập trung gán các trường và kiểm tra giới hạn của `maxAttempts`. Nếu mã thao tác không hợp lệ, lời gọi `this(...)` không diễn ra.

Khi thiết kế chuỗi constructor, nên để một constructor chịu trách nhiệm thiết lập invariant cuối cùng của đối tượng. Các constructor tiện ích có thể chuẩn hóa hoặc tính giá trị mặc định rồi ủy quyền qua `this(...)`, giúp tránh phân tán logic gán trường và kiểm tra dữ liệu.

### Trường hợp constructor phụ của `record`

Một constructor không canonical của `record` phải ủy quyền cho canonical constructor bằng `this(...)`. Prologue có thể lấy dữ liệu từ tham số, phân tích và kiểm tra trước khi gọi constructor canonical:

```java
record Rectangle(float width, float height) {
    Rectangle(String dimensions) {
        if (dimensions == null) {
            throw new IllegalArgumentException("dimensions must not be null");
        }

        String[] parts = dimensions.split("x", -1);
        if (parts.length != 2) {
            throw new IllegalArgumentException("expected width x height");
        }

        float width = Float.parseFloat(parts[0].strip());
        float height = Float.parseFloat(parts[1].strip());
        if (width <= 0 || height <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(width, height);
    }
}
```

`record` không gọi `super(...)` trong constructor. Constructor phụ phải chuyển các giá trị hợp lệ sang canonical constructor, nơi các component được khởi tạo. Canonical constructor vẫn có cơ chế kiểm tra riêng, chẳng hạn compact constructor, để bảo vệ invariant của record.

## 6. Early construction context: những gì được phép và bị giới hạn

Các câu lệnh trong prologue và biểu thức đối số của `super(...)` hoặc `this(...)` thuộc *early construction context*. Đối tượng đang tạo chưa hoàn tất phần khởi tạo của nó, vì vậy Java giới hạn việc truy cập đối tượng này.

| Thao tác trong prologue | Có được phép? | Ghi chú |
| --- | --- | --- |
| Đọc tham số constructor | Có | Tham số đã được gán khi constructor bắt đầu |
| Khai báo và dùng biến cục bộ | Có | Có thể dùng `if`, vòng lặp, `try` và `throw` |
| Gọi phương thức `static` | Có | Phù hợp để dùng hàm kiểm tra và chuẩn hóa |
| Gọi phương thức trên tham số hoặc đối tượng độc lập | Có | Đối tượng đó không phải instance đang được tạo |
| Đọc trường instance của chính đối tượng đang tạo | Không | Giá trị khởi tạo của trường chưa sẵn sàng để đọc |
| Gọi phương thức instance của chính đối tượng đang tạo | Không | Không thể dùng `this` ngầm định hoặc tường minh |
| Truy cập thành viên bằng `super` | Không | Phần superclass chưa được khởi tạo xong |
| Truyền `this` ra ngoài hoặc tạo inner class cần `this` hiện tại | Không | Có nguy cơ làm lộ đối tượng chưa hoàn chỉnh |
| Gán đơn giản cho trường của chính lớp hiện tại chưa có initializer | Có, trong giới hạn của JLS | Đây là ngoại lệ hẹp để khởi tạo trường trước `super(...)`; không được đọc trường đó trong prologue |

Ví dụ sau không hợp lệ vì prologue đọc trường instance và gọi phương thức instance trước `super()`:

```java
class Parent {
    Parent() { }
}

class InvalidChild extends Parent {
    private final int size;

    InvalidChild(int size) {
        if (this.size < size) {  // Lỗi: đọc trường của instance đang tạo
            checkSize();         // Lỗi: gọi phương thức instance
        }
        super();
        this.size = size;
    }

    private void checkSize() { }
}
```

Hãy thay phần xử lý đó bằng tham số, biến cục bộ hoặc phương thức `static`:

```java
class Parent {
    Parent() { }
}

class ValidChild extends Parent {
    private final int size;

    ValidChild(int size) {
        validateSize(size);
        super();
        this.size = size;
    }

    private static void validateSize(int size) {
        if (size <= 0) {
            throw new IllegalArgumentException("size must be positive");
        }
    }
}
```

Lưu ý rằng ngoại lệ gán trường chỉ dành cho trường instance được khai báo trong chính lớp đang có constructor và không có initializer. Không thể dùng nó để đọc giá trị trường, tăng/giảm trường, gọi setter hay thay đổi trường được khai báo ở lớp cha. Khi bài toán chỉ là kiểm tra tham số, cách rõ ràng nhất vẫn là xử lý trên tham số và biến cục bộ.

## 7. Vì sao kiểm tra trước constructor lớp cha có ích?

Ngoài việc tránh side effect khi đầu vào sai, việc khởi tạo sớm còn liên quan đến một lỗi thiết kế quen thuộc: constructor lớp cha gọi phương thức có thể bị lớp con ghi đè.

```java
class Base {
    Base() {
        describe();
    }

    void describe() {
        System.out.println("Base");
    }
}

class Child extends Base {
    private final String label;

    Child(String label) {
        if (label == null) {
            throw new IllegalArgumentException("label must not be null");
        }
        this.label = label;
        super();
    }

    @Override
    void describe() {
        System.out.println(label);
    }
}
```

Ở đây, trường `label` được gán trước khi constructor `Base` chạy. Nếu `Base()` gọi `describe()`, phiên bản override trong `Child` sẽ đọc giá trị đã gán thay vì giá trị mặc định `null`. Đây là một trường hợp đặc biệt mà JDK 25 cho phép gán trường của lớp con trước `super()`.

Tuy nhiên, nếu có quyền thay đổi lớp cha, thiết kế tốt hơn thường là không gọi phương thức có thể override từ constructor. Có thể chuyển lời gọi đó sang phương thức khởi tạo tường minh sau khi đối tượng được tạo, hoặc hạn chế khả năng override bằng `private`/`final` khi phù hợp. Gán trường trước `super()` nên được xem là giải pháp có chủ đích cho tình huống cần xử lý, không phải lý do để constructor lớp cha phụ thuộc vào trạng thái lớp con.

## 8. Khi nào nên dùng prologue và khi nào nên dùng factory method?

| Tình huống | Cách triển khai phù hợp |
| --- | --- |
| Kiểm tra một vài tham số trước khi gọi `super(...)` | Đặt `if` và `throw` trực tiếp trong prologue |
| Chuẩn hóa dữ liệu hoặc tính nhiều đối số cho lớp cha | Tạo biến cục bộ trong prologue rồi truyền vào `super(...)` |
| Constructor rút gọn cần chọn giá trị mặc định trước `this(...)` | Chuẩn hóa và tính giá trị trong prologue, sau đó ủy quyền bằng `this(...)` |
| Nhiều constructor cần cùng một quy tắc kiểm tra | Dùng phương thức `static` dùng chung hoặc ủy quyền về một constructor trung tâm |
| Quy trình kiểm tra dài, có nhiều phụ thuộc hoặc cần trả nhiều loại kết quả | Dùng static factory method để xác thực và tạo đối tượng |

Prologue nên ngắn và tập trung vào việc kiểm tra tham số hoặc chuẩn bị đối số. Nếu constructor bắt đầu chứa nhiều nhánh nghiệp vụ, truy cập I/O, truy vấn cơ sở dữ liệu hoặc điều phối nhiều dịch vụ, hãy chuyển phần đó sang tầng khác hoặc static factory method. Constructor nên giữ trách nhiệm thiết lập một đối tượng ở trạng thái hợp lệ.

## 9. Tương thích khi biên dịch

Với JDK 25 trở lên, có thể biên dịch mã sử dụng Flexible Constructor Bodies mà không bật preview:

```bash
javac --release 25 -d out src/Employee.java
java -cp out Employee
```

Nếu dự án dùng JDK 25 hoặc JDK 26 làm compiler mặc định, có thể bỏ `--release` khi không cần khóa mức API/ngôn ngữ mục tiêu. Khi đặt `--release 23` hoặc `--release 24`, không thể dùng phiên bản ổn định của cú pháp này vì nó chưa thuộc ngôn ngữ chính thức của các mức đó. Các cờ preview của JDK 22, 23 và 24 chỉ có ý nghĩa khi chủ động duy trì mã nguồn cho đúng phiên bản preview tương ứng; chúng không cần thiết cho dự án hiện đại đã dùng JDK 25+.

## 10. Checklist khi viết constructor có kiểm tra sớm

1. Xác định constructor sẽ gọi `super(...)` hay ủy quyền bằng `this(...)`.
2. Đưa kiểm tra null, miền giá trị, định dạng và quy tắc nghiệp vụ đơn giản vào prologue.
3. Dùng tham số và biến cục bộ để tính đối số; không đọc trường hoặc gọi phương thức instance của đối tượng đang tạo.
4. Chỉ gọi `super(...)` hoặc `this(...)` sau khi dữ liệu cần thiết đã hợp lệ.
5. Giữ một nơi chịu trách nhiệm thiết lập invariant và gán các trường cuối cùng.
6. Nếu không có lời gọi constructor tường minh, nhớ rằng `super()` ngầm định chạy trước phần thân đã viết.
7. Kiểm tra mức ngôn ngữ dự án: cú pháp ổn định cần JDK 25 trở lên.

Flexible Constructor Bodies giúp việc xác thực và chuẩn bị dữ liệu diễn ra đúng trước thời điểm constructor khác bắt đầu chạy. Khi chỉ sử dụng tham số, biến cục bộ và phương thức `static` trong prologue, ta có thể kiểm tra đầu vào rõ ràng, dừng sớm khi dữ liệu sai và giữ cho chuỗi khởi tạo đối tượng dễ hiểu.

## Tài liệu tham khảo

- [JEP 513: Flexible Constructor Bodies](https://openjdk.org/jeps/513) — tính năng được chuẩn hóa trong JDK 25.
- [JEP 492: Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492) — lịch sử preview trong JDK 24.
- [Flexible Constructor Bodies — Java SE 26 Language Guide](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html) — prologue, epilogue, early construction context, khởi tạo trường và record.
- [Java Language Specification, §8.8.7 Constructor Body — Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8.7) — cấu trúc thân constructor và quy tắc prologue/epilogue.
- [Java Language Specification, §8.8.7.1 Constructor Invocations — Java SE 26](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.8.7.1) — lời gọi `this(...)` và `super(...)`.
- [Java Language Changes for Java SE 25](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html) — xác nhận JEP 513 thuộc Java SE 25.
