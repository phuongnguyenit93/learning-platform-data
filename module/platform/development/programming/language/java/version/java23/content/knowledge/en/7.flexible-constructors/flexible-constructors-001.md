# Flexible Constructor Bodies trong Java: chuẩn bị đối tượng trước khi gọi `super()` hoặc `this()`

Flexible Constructor Bodies cho phép đặt một số câu lệnh trước lời gọi tường minh `super(...)` hoặc `this(...)` trong constructor. Nhờ đó, constructor có thể kiểm tra tham số, tính toán đối số cho constructor cha hoặc gán trước một số field của chính lớp hiện tại.

Đây là tính năng của ngôn ngữ Java, không phải một thư viện mới. Tính năng vẫn được sử dụng trong Java hiện đại và đã trở thành cú pháp chính thức từ JDK 25.

## 1. Trạng thái theo phiên bản Java

| Phiên bản | JEP | Trạng thái |
| --- | --- | --- |
| Java 22 | JEP 447 – Statements before `super(...)` | Preview lần đầu; tên ban đầu nhấn mạnh việc đặt câu lệnh trước `super(...)`. |
| Java 23 | JEP 482 – Flexible Constructor Bodies | Preview lần hai; đổi tên và cho phép gán field của lớp hiện tại trước lời gọi constructor tường minh. |
| Java 24 | JEP 492 – Flexible Constructor Bodies | Preview lần ba. |
| Java 25 | JEP 513 – Flexible Constructor Bodies | Chính thức, không còn là preview. |

Vì vậy, khi phát triển mới, hãy dùng JDK 25 trở lên và xem đây là cú pháp Java chuẩn. Không cần bật `--enable-preview` để sử dụng tính năng trên JDK 25+. Nếu dự án vẫn đặt mức ngôn ngữ ở Java 23, tính năng này vẫn thuộc trạng thái preview của phiên bản đó; không nên coi bản preview là hợp đồng tương thích ổn định cho mã nguồn mới.

## 2. Vấn đề của thứ tự khởi tạo constructor truyền thống

Trước Flexible Constructor Bodies, lời gọi `super(...)` hoặc `this(...)` phải đứng ở đầu constructor. Nếu không viết lời gọi tường minh, Java tự chèn `super()` trước các câu lệnh trong thân constructor.

Thứ tự này có thể tạo ra một tình huống khó nhận biết trong kế thừa:

1. Java cấp phát đối tượng và gán giá trị mặc định cho các field, chẳng hạn `0`, `false` hoặc `null`.
2. Constructor của lớp cha chạy trước constructor của lớp con.
3. Nếu constructor lớp cha gọi một phương thức có thể override, phiên bản override ở lớp con có thể chạy khi field của lớp con vẫn mang giá trị mặc định.

Ví dụ, `Parent` gọi phương thức `label()` trong constructor. `Child` override phương thức đó và đọc field `label`:

```java
abstract class Parent {
    Parent() {
        System.out.println("Parent sees: " + label());
    }

    abstract String label();
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        this.label = label;
    }

    @Override
    String label() {
        return label;
    }
}
```

Khi tạo `new Child("Ada")`, `super()` ngầm định chạy trước câu lệnh gán `this.label = label`. Vì vậy, `Parent` gọi phiên bản `label()` của `Child` khi field vẫn là `null`.

Flexible Constructor Bodies cho phép gán field phù hợp trước khi gọi constructor lớp cha, nhờ đó xử lý được tình huống cụ thể này.

## 3. Cấu trúc một flexible constructor body

Một constructor có thể được chia thành ba phần:

```java
Child(String input) {
    // Prologue: chỉ dùng tham số, biến cục bộ và field blank được phép gán
    if (input == null || input.isBlank()) {
        throw new IllegalArgumentException("input must not be blank");
    }
    this.value = input.strip();

    super();

    // Epilogue: lúc này có thể dùng trạng thái instance
    initializeAfterSuper();
}
```

- **Prologue** là phần đứng trước `super(...)` hoặc `this(...)`.
- **Explicit constructor invocation** là lời gọi tường minh `super(...)` hoặc `this(...)`.
- **Epilogue** là phần đứng sau lời gọi đó.
- **Early construction context** gồm prologue và các biểu thức đối số của lời gọi constructor tường minh. Những biểu thức này chịu các giới hạn truy cập đối tượng đang được tạo.

Điểm quan trọng là lời gọi constructor vẫn phải có mặt đúng một lần nếu muốn có prologue. Nếu bỏ lời gọi tường minh, Java chèn `super()` ngầm định ở đầu; các câu lệnh trong thân constructor khi đó vẫn chạy sau constructor lớp cha.

## 4. Kiểm tra dữ liệu và chuẩn bị đối số cho constructor cha

Một ứng dụng trực tiếp là từ chối dữ liệu không hợp lệ trước khi khởi tạo phần lớp cha. Prologue cũng có thể tính toán giá trị sẽ truyền vào `super(...)`.

```java
import java.math.BigInteger;

public final class PositiveBigInteger extends BigInteger {
    public PositiveBigInteger(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }

        super(Long.toString(value));
    }
}
```

Trong ví dụ này, điều kiện được kiểm tra trước khi constructor `BigInteger(String)` chạy. Nếu tham số không hợp lệ, constructor ném exception ngay trong prologue. Nếu hợp lệ, biểu thức `Long.toString(value)` tạo đối số cho constructor cha.

Prologue cũng có thể khai báo biến cục bộ để tránh lặp lại phép tính:

```java
class TextBase {
    TextBase(String value) {
        System.out.println("Received: " + value);
    }
}

final class NormalizedChild extends TextBase {
    NormalizedChild(String rawValue) {
        if (rawValue == null || rawValue.isBlank()) {
            throw new IllegalArgumentException("value must not be blank");
        }

        String normalized = rawValue.strip();
        super(normalized);
    }
}
```

Các phép tính trong prologue phải dựa trên tham số, biến cục bộ, thành viên `static` hoặc dữ liệu bên ngoài hợp lệ. Không thể đọc field của đối tượng đang được tạo để tính đối số cho `super(...)`.

## 5. Gán field của lớp hiện tại trước khi gọi `super(...)`

Khả năng được bổ sung trong lần preview Java 23 cho phép constructor gán field chưa có initializer của chính lớp đó trước khi gọi constructor cha. Đây là điểm giúp xử lý tình huống constructor lớp cha gọi phương thức được override.

```java
abstract class Parent {
    Parent() {
        System.out.println("Parent sees: " + label());
    }

    abstract String label();
}

final class Child extends Parent {
    private final String label;

    Child(String label) {
        if (label == null || label.isBlank()) {
            throw new IllegalArgumentException("label must not be blank");
        }

        this.label = label.strip();
        super();
    }

    @Override
    String label() {
        return label;
    }

    public static void main(String[] args) {
        new Child("Ada");
    }
}
```

Kết quả:

```text
Parent sees: Ada
```

Lệnh `this.label = label.strip()` chạy trước `super()`. Khi constructor `Parent` gọi `label()`, field `label` của `Child` đã có giá trị.

Quyền gán trước này có giới hạn: field phải được khai báo trong chính lớp chứa constructor và không có initializer tại chỗ khai báo. Phép gán phải là phép gán trực tiếp, ví dụ `this.label = label`. Các biểu thức cần đọc giá trị cũ như `this.count++`, `this.count += 1` hoặc `this.count = this.count + 1` không hợp lệ trong early construction context.

## 6. Dùng `this(...)` để ủy quyền cho constructor khác

Flexible Constructor Bodies cũng cho phép đặt câu lệnh trước lời gọi `this(...)`. Cách này hữu ích khi một constructor cần phân tích, chuẩn hóa hoặc xác thực dữ liệu đầu vào rồi chuyển kết quả cho constructor khác.

```java
record Size(int width, int height) {
    Size(String widthText, String heightText) {
        int parsedWidth = Integer.parseInt(widthText);
        int parsedHeight = Integer.parseInt(heightText);

        if (parsedWidth <= 0 || parsedHeight <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(parsedWidth, parsedHeight);
    }
}
```

Constructor nhận chuỗi chuyển dữ liệu thành số và kiểm tra điều kiện trước khi gọi constructor canonical của record bằng `this(...)`. Nếu việc phân tích hoặc xác thực thất bại, constructor canonical không được gọi.

Với constructor ủy quyền bằng `this(...)`, constructor được gọi tiếp tục chịu trách nhiệm hoàn tất chuỗi khởi tạo, bao gồm việc gọi constructor lớp cha. Không viết thêm một lời gọi `super(...)` trong cùng constructor đã gọi `this(...)`.

## 7. Những gì được phép và không được phép trong prologue

Early construction context được giới hạn để tránh sử dụng đối tượng khi phần lớp cha chưa được khởi tạo. Bảng sau tóm tắt các trường hợp thường gặp:

| Thao tác trước `super(...)` hoặc `this(...)` | Hợp lệ? | Ghi chú |
| --- | --- | --- |
| Kiểm tra tham số constructor | Có | Có thể ném exception nếu dữ liệu không hợp lệ. |
| Khai báo và dùng biến cục bộ | Có | Biến cục bộ có thể lưu kết quả trung gian. |
| Tính đối số từ tham số hoặc biến cục bộ | Có | Dùng để chuẩn bị đối số cho `super(...)` hoặc `this(...)`. |
| Gọi phương thức `static` | Có | Phương thức không được truy cập đối tượng đang được tạo. |
| Gán trực tiếp field chưa có initializer của chính lớp hiện tại | Có | Ví dụ `this.id = id`; không đọc giá trị cũ của field. |
| Đọc `this.field` hoặc field instance bằng tên ngắn | Không | Đối tượng chưa qua lời gọi constructor cha. |
| Gọi phương thức instance của đối tượng đang được tạo | Không | Bao gồm cả lời gọi phương thức không ghi rõ `this`. |
| Đọc field hoặc gọi phương thức qua `super` | Không | Thành viên của lớp cha chưa sẵn sàng để truy cập. |
| Gán field được kế thừa từ lớp cha | Không | Quyền gán trước chỉ áp dụng cho field khai báo trong lớp hiện tại. |
| Gán trước field đã có initializer | Không | Field có initializer sẽ được khởi tạo trong giai đoạn sau lời gọi constructor cha. |

Ví dụ các biểu thức không hợp lệ:

```java
Child(String value) {
    System.out.println(this.label); // Không được đọc field instance
    validate();                     // Không được gọi instance method
    this.count++;                   // Không được đọc rồi cập nhật field
    super();
}
```

Ngay cả đối số của `super(...)` và `this(...)` cũng thuộc early construction context. Vì vậy, biểu thức như `super(this.label)` không hợp lệ.

## 8. Thứ tự khởi tạo và các giới hạn cần nhớ

Với constructor gọi `super(...)`, thứ tự khái quát là:

1. Bộ nhớ của đối tượng được cấp phát; các field nhận giá trị mặc định.
2. Prologue chạy. Đây là nơi có thể xác thực tham số, tính toán dữ liệu và gán các field blank hợp lệ của lớp hiện tại.
3. Constructor lớp cha được gọi qua `super(...)`.
4. Sau khi constructor lớp cha hoàn tất, các initializer của instance và các khối khởi tạo instance của lớp hiện tại chạy.
5. Epilogue chạy.

Điều này giải thích vì sao Java chỉ cho phép gán trước field không có initializer: một initializer chạy sau `super(...)` có thể ghi đè giá trị đã gán trong prologue. Với lời gọi `this(...)`, constructor được ủy quyền thực hiện chuỗi khởi tạo; sau khi nó trả về, phần còn lại của constructor ủy quyền tiếp tục chạy.

Flexible Constructor Bodies không làm cho `this` trở nên khả dụng tự do trước `super(...)`. Ngoại lệ cho phép gán field là có chủ đích và rất hẹp. Đừng dùng prologue để xây dựng một phần lớn trạng thái đối tượng hoặc gọi mã có tác dụng phụ khó kiểm soát.

Đặc biệt, việc gọi phương thức có thể override từ constructor lớp cha vẫn là thiết kế rủi ro. Flexible Constructor Bodies có thể giúp một số field cần thiết sẵn sàng trước lời gọi đó, nhưng những field khác và các initializer của lớp con vẫn chưa chạy. Khi có thể, hãy tránh gọi phương thức có thể override trong constructor; nếu không thể, giữ phương thức được gọi đơn giản và xác định rõ trạng thái tối thiểu mà nó cần.

## 9. Khi nào nên áp dụng

- **Xác thực trước khi khởi tạo lớp cha:** từ chối tham số sai trước khi constructor cha thực hiện công việc hoặc tạo tác dụng phụ.
- **Chuẩn bị đối số:** chuẩn hóa chuỗi, chuyển đổi kiểu hoặc tính toán giá trị truyền cho `super(...)`.
- **Bảo vệ field cần thiết trước dynamic dispatch:** gán một field blank của lớp con trước khi constructor cha gọi phương thức được override.
- **Chuẩn hóa constructor overload:** xử lý dữ liệu đầu vào trước khi ủy quyền qua `this(...)`.

Nên giữ prologue ngắn, dễ đọc và chỉ phụ thuộc vào dữ liệu đầu vào có thể truy cập hợp lệ. Nếu cần đọc nhiều field, gọi nhiều phương thức instance hoặc thiết lập một đồ thị trạng thái phức tạp, hãy xem lại thiết kế kế thừa và trách nhiệm khởi tạo của các lớp.

## 10. Biên dịch và tương thích hiện tại

Với JDK 25 trở lên, có thể biên dịch mã sử dụng Flexible Constructor Bodies như mã Java thông thường. Ví dụ, khi dùng JDK 25 để kiểm tra mức tương thích Java 25:

```bash
javac --release 25 PositiveBigInteger.java
```

Không cần cờ `--enable-preview` cho JEP 513 trên Java 25+. Nếu cần phát hành thư viện cho nhiều mức Java, hãy đặt mức source/release tối thiểu phù hợp với phiên bản runtime mà ứng dụng hỗ trợ; mã có flexible constructor body không thể được biên dịch như cú pháp Java chuẩn cho target Java 23.

## Tài liệu tham khảo

- [JEP 513 – Flexible Constructor Bodies](https://openjdk.org/jeps/513): phiên bản chính thức từ Java 25.
- [JEP 482 – Flexible Constructor Bodies (Second Preview)](https://openjdk.org/jeps/482): thay đổi trong lần preview Java 23.
- [JEP 492 – Flexible Constructor Bodies (Third Preview)](https://openjdk.org/jeps/492): lần preview Java 24.
- [Oracle Java 26 Language Guide – Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/26/language/flexible-constructor-bodies.html): cú pháp, early construction context, giới hạn truy cập và ví dụ hiện hành.
- [Oracle Java 25 – Java Language Changes by Release](https://docs.oracle.com/en/java/javase/25/language/java-language-changes-release.html): xác nhận JEP 513 đã trở thành tính năng chính thức trong Java 25.
