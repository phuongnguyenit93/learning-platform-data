# Thực hành Flexible Constructor Bodies với Java 25 trở lên

Bài thực hành này giúp bạn áp dụng Flexible Constructor Bodies trong một chương trình Java hoàn chỉnh. Ta sẽ kiểm tra dữ liệu đầu vào trước khi gọi constructor lớp cha, chuẩn bị đối số cho `super(...)`, gán một field `final` trước khi constructor cha chạy, rồi dùng `this(...)` để ủy quyền giữa các constructor.

Từ Java 25, Flexible Constructor Bodies là tính năng chính thức theo JEP 513. Các ví dụ dưới đây dùng cú pháp Java 25 chuẩn, không cần `--enable-preview`.

## 1. Chuẩn bị môi trường

Cần JDK 25 trở lên. Kiểm tra phiên bản compiler và runtime:

```bash
javac -version
java -version
```

Tạo file `FlexibleConstructorPractice.java`. Khi biên dịch bằng JDK 25 hoặc mới hơn, dùng:

```bash
javac --release 25 FlexibleConstructorPractice.java
java FlexibleConstructorPractice
```

`--release 25` yêu cầu compiler biên dịch theo cú pháp và API của Java 25. Không bật preview cho JEP 513 khi dùng mức ngôn ngữ Java 25.

## 2. Bài thực hành chính: chuẩn bị field trước `super(...)`

Giả sử hệ thống có một lớp cơ sở `EntityBase`. Constructor của lớp này nhận một mã định danh và gọi `displayName()` để ghi log. Lớp `Customer` kế thừa `EntityBase`, override `displayName()` và cần bảo đảm tên đã sẵn sàng ngay khi constructor lớp cha gọi phương thức đó.

```java
import java.util.Locale;

class EntityBase {
    EntityBase(String key) {
        System.out.println("Base key: " + key);
        System.out.println("Base sees displayName: " + displayName());
    }

    String displayName() {
        return "(not provided)";
    }
}

final class Customer extends EntityBase {
    // Field blank: khai báo nhưng không gán giá trị tại đây.
    private final String displayName;

    Customer(String rawName) {
        // Prologue: kiểm tra và chuẩn hóa tham số.
        if (rawName == null || rawName.isBlank()) {
            throw new IllegalArgumentException("name must not be blank");
        }

        String normalizedName = rawName.strip();

        // Java 25 cho phép gán trực tiếp field blank của lớp hiện tại.
        this.displayName = normalizedName;

        // Constructor lớp cha chạy sau các câu lệnh trên.
        super(normalizedName.toUpperCase(Locale.ROOT));

        // Epilogue: đối tượng đã qua constructor lớp cha.
        System.out.println("Customer ready: " + displayName);
    }

    Customer(String firstName, String lastName) {
        // Prologue của constructor ủy quyền: chỉ xử lý dữ liệu đầu vào.
        if (firstName == null || firstName.isBlank()) {
            throw new IllegalArgumentException("first name must not be blank");
        }
        if (lastName == null || lastName.isBlank()) {
            throw new IllegalArgumentException("last name must not be blank");
        }

        String fullName = firstName.strip() + " " + lastName.strip();
        this(fullName);
    }

    @Override
    String displayName() {
        return displayName;
    }
}

public class FlexibleConstructorPractice {
    public static void main(String[] args) {
        new Customer("  Ada Lovelace  ");

        System.out.println("---");

        new Customer("Grace", "Hopper");

        System.out.println("---");

        try {
            new Customer("   ");
        } catch (IllegalArgumentException exception) {
            System.out.println("Rejected: " + exception.getMessage());
        }
    }
}
```

Kết quả dự kiến:

```text
Base key: ADA LOVELACE
Base sees displayName: Ada Lovelace
Customer ready: Ada Lovelace
---
Base key: GRACE HOPPER
Base sees displayName: Grace Hopper
Customer ready: Grace Hopper
---
Rejected: name must not be blank
```

### Đọc luồng khởi tạo

Với `new Customer("  Ada Lovelace  ")`, Java thực hiện theo thứ tự:

1. Cấp phát đối tượng và gán giá trị mặc định cho các field.
2. Chạy prologue của `Customer(String)`: kiểm tra `rawName`, tạo `normalizedName` và gán `this.displayName`.
3. Đánh giá đối số rồi gọi `EntityBase(String)` qua `super(...)`.
4. Constructor `EntityBase` gọi `displayName()`. Dynamic dispatch chọn phương thức override của `Customer`; field `displayName` đã được gán nên kết quả là `Ada Lovelace`.
5. Sau khi constructor lớp cha hoàn tất, Java chạy các instance initializer và field initializer của `Customer`.
6. Chạy epilogue của `Customer(String)`, in `Customer ready: Ada Lovelace`.

Lệnh gán `this.displayName = normalizedName` là điểm cốt lõi. Field được khai báo trong `Customer`, là field `final` chưa có initializer, và được gán bằng phép gán đơn giản trước `super(...)`.

Ví dụ này dùng lời gọi phương thức override trong constructor lớp cha để làm rõ thứ tự khởi tạo. Trong thiết kế ứng dụng thực tế, nên tránh gọi phương thức có thể override từ constructor vì những trạng thái khác của lớp con và các initializer của lớp con vẫn chưa chạy.

## 3. Thực hành ủy quyền bằng `this(...)`

Constructor `Customer(String firstName, String lastName)` kiểm tra hai tham số, ghép thành `fullName`, rồi gọi `this(fullName)`. Constructor nhận một chuỗi chịu trách nhiệm chuẩn hóa tên, gán field và gọi constructor lớp cha.

Điều cần nhớ:

- Một constructor chỉ có tối đa một lời gọi constructor tường minh: `this(...)` hoặc `super(...)`.
- Khi constructor gọi `this(...)`, constructor được ủy quyền tiếp tục thực hiện chuỗi khởi tạo, bao gồm lời gọi `super(...)`.
- Không thêm `super(...)` vào constructor đã gọi `this(...)`.
- Prologue của constructor ủy quyền không được đọc field của đối tượng đang tạo. Hãy truyền dữ liệu qua tham số và biến cục bộ.
- Với field `final`, để constructor được ủy quyền chịu trách nhiệm gán field; không gán field đó trước `this(...)` rồi yêu cầu constructor đích gán lại.

## 4. Thực hành với record constructor

Record không thể gọi trực tiếp một constructor lớp cha tùy ý. Constructor không canonical của record phải ủy quyền tới một constructor khác của cùng record bằng `this(...)`. Java 25 cho phép đặt bước phân tích và xác thực dữ liệu trước lời gọi này.

```java
record RectangleSize(int width, int height) {
    RectangleSize(String widthText, String heightText) {
        int parsedWidth = Integer.parseInt(widthText);
        int parsedHeight = Integer.parseInt(heightText);

        if (parsedWidth <= 0 || parsedHeight <= 0) {
            throw new IllegalArgumentException("dimensions must be positive");
        }

        this(parsedWidth, parsedHeight);
    }
}
```

Ví dụ sử dụng:

```java
RectangleSize size = new RectangleSize("800", "600");
System.out.println(size.width() + " x " + size.height());
```

Kết quả:

```text
800 x 600
```

Hai chuỗi được chuyển thành số và kiểm tra trước khi constructor canonical nhận hai giá trị `int`. Nếu chuỗi không hợp lệ, `Integer.parseInt` ném `NumberFormatException`; nếu kích thước không dương, prologue ném `IllegalArgumentException`. Trong cả hai trường hợp, lời gọi `this(...)` không diễn ra.

## 5. Phân biệt thao tác hợp lệ và không hợp lệ

Early construction context bao gồm prologue và các biểu thức đối số của lời gọi `super(...)` hoặc `this(...)`. Mục tiêu là không sử dụng đối tượng đang được khởi tạo trước khi constructor cha hoàn tất.

| Thao tác trong prologue hoặc đối số constructor | Kết quả | Cách xử lý |
| --- | --- | --- |
| Kiểm tra tham số như `rawName == null` | Hợp lệ | Dùng trực tiếp tham số. |
| Gọi `rawName.strip()` | Hợp lệ | Đây là lời gọi trên đối tượng tham số, không phải đối tượng đang tạo. |
| Khai báo biến cục bộ để chuẩn hóa dữ liệu | Hợp lệ | Dùng biến cục bộ làm đầu vào cho `super(...)` hoặc `this(...)`. |
| Gọi phương thức `static` để xác thực tham số | Hợp lệ | Bảo đảm phương thức không truy cập đối tượng đang tạo. |
| Gán `this.displayName = normalizedName` | Hợp lệ trong trường hợp field blank của lớp hiện tại | Chỉ dùng phép gán trực tiếp cho field khai báo trong lớp này và không có initializer. |
| Đọc `this.displayName` hoặc `displayName` | Không hợp lệ | Chỉ đọc field sau lời gọi constructor tường minh. |
| Gọi `displayName()` hoặc `validate()` là instance method của đối tượng đang tạo | Không hợp lệ | Chuyển logic sang phương thức `static` nhận tham số, hoặc thực hiện sau `super(...)`. |
| Dùng `this.displayName++` hoặc `this.count += 1` | Không hợp lệ | Đây là thao tác cần đọc giá trị hiện tại của field. |
| Đọc field hoặc gọi phương thức của superclass bằng `super` | Không hợp lệ | Thực hiện sau lời gọi constructor tường minh. |
| Truy cập field instance kế thừa bằng tên ngắn | Không hợp lệ | Không thể đọc trạng thái instance trước khi constructor cha hoàn tất. |

Ví dụ dưới đây có lỗi biên dịch trong Java 25:

```java
class InvalidCustomer extends EntityBase {
    private final String displayName;

    InvalidCustomer(String rawName) {
        System.out.println(displayName); // Đọc field quá sớm
        validate();                      // Gọi instance method quá sớm
        this.displayName = rawName;
        super(rawName);
    }

    private void validate() {
        // ...
    }
}
```

Sửa bằng cách kiểm tra tham số trực tiếp trong prologue hoặc gọi một phương thức `static` nhận dữ liệu đầu vào. Chỉ gán field blank theo dạng `this.displayName = ...`; chuyển các thao tác cần đọc trạng thái instance xuống epilogue.

## 6. Thứ tự initializer và lý do field phải là blank

Khi constructor gọi `super(...)`, trình tự khởi tạo của lớp hiện tại là:

1. Prologue.
2. Constructor lớp cha và chuỗi constructor của các lớp tổ tiên.
3. Field initializer và instance initializer của lớp hiện tại, theo thứ tự khai báo.
4. Epilogue.

Do đó, field muốn gán trong prologue phải được khai báo không có initializer. Java không cho phép dùng cơ chế này để gán trước field đã có initializer. Quy tắc này tránh tình huống initializer chạy sau `super(...)` ghi đè giá trị vừa gán.

Ví dụ, field sau không phải field blank:

```java
private final String displayName = "Unknown";
```

Muốn gán nó trong prologue, hãy khai báo không có giá trị khởi tạo tại chỗ:

```java
private final String displayName;
```

Sau đó gán đúng một lần bằng phép gán đơn giản:

```java
this.displayName = normalizedName;
```

Nếu constructor dùng `this(...)`, constructor được ủy quyền sẽ hoàn tất quá trình khởi tạo. Không thiết kế chuỗi constructor để cùng gán một blank `final` field nhiều lần.

## 7. Các bài tập tự kiểm tra

**Bài 1 – Xác thực trước `super(...)`**

Thêm constructor `Customer(String rawName, String countryCode)`. Hãy kiểm tra cả hai tham số trước khi gọi `super(...)`, sau đó truyền mã quốc gia đã chuẩn hóa cho constructor lớp cha. Không đọc field instance trong prologue.

**Bài 2 – Phân tích một mã đầu vào**

Tạo constructor nhận chuỗi dạng `CODE-123`. Tách phần mã và số bằng biến cục bộ, kiểm tra định dạng, rồi truyền dữ liệu đã phân tích vào `super(...)`. Nếu chuỗi sai định dạng, ném `IllegalArgumentException` trước khi gọi constructor cha.

**Bài 3 – Sửa lỗi truy cập sớm**

Cho đoạn mã sau:

```java
class Product extends EntityBase {
    private final String name;

    Product(String name) {
        this.name = name;
        if (this.name.isBlank()) {
            throw new IllegalArgumentException("blank name");
        }
        super(name);
    }
}
```

Hãy giải thích vì sao việc đọc `this.name` trong điều kiện không hợp lệ. Sửa bằng cách kiểm tra tham số `name` trước, sau đó gán field blank và gọi `super(...)`.

**Bài 4 – Dùng record**

Mở rộng `RectangleSize` để nhận một chuỗi duy nhất dạng `800x600`. Phân tích hai số, xác thực chúng trong prologue, rồi gọi `this(width, height)`.

## 8. Checklist khi áp dụng trong dự án

- [ ] Dự án dùng JDK 25 trở lên hoặc compiler có hỗ trợ mức phát hành Java 25.
- [ ] Constructor có lời gọi `super(...)` hoặc `this(...)` tường minh sau prologue.
- [ ] Prologue chỉ xử lý tham số, biến cục bộ, dữ liệu ngoài và các thao tác hợp lệ với early construction context.
- [ ] Field được gán trước `super(...)` thuộc chính lớp hiện tại và không có initializer.
- [ ] Field blank `final` chỉ được gán một lần trên mọi đường thực thi hợp lệ.
- [ ] Constructor dùng `this(...)` giao trách nhiệm khởi tạo cho constructor được ủy quyền.
- [ ] Không dựa vào việc gọi phương thức override từ constructor lớp cha để thiết kế trạng thái phức tạp.

## Tài liệu tham khảo

- [JEP 513 – Flexible Constructor Bodies](https://openjdk.org/jeps/513): tính năng chính thức trong Java 25.
- [Oracle Java 25 Language Guide – Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/25/language/flexible-constructor-bodies.html): ví dụ, early construction context, gán field trước `super(...)` và record constructor.
- [Java Language Specification, Java SE 25 – §8.8.7 Constructor Body](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.8.7): cấu trúc prologue, invocation, epilogue và early construction context.
- [Java Language Specification, Java SE 25 – §8.10.4 Record Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4): quy tắc constructor canonical và non-canonical của record.
- [Java Language Specification, Java SE 25 – Chapter 16 Definite Assignment](https://docs.oracle.com/javase/specs/jls/se25/html/jls-16.html): quy tắc gán biến và field `final`.
