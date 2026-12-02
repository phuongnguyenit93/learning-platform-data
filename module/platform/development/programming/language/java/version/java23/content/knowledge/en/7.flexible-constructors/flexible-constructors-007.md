# Biến cục bộ, tham số và kiểm tra đầu vào trong constructor linh hoạt

> Phạm vi áp dụng: Java 25 trở lên. Flexible Constructor Bodies đã trở thành tính năng ổn định từ JDK 25 theo JEP 513; trong JDK 27 không cần bật preview để sử dụng.

Flexible Constructor Bodies cho phép đặt một số câu lệnh trước lời gọi tường minh `super(...)` hoặc `this(...)`. Phần này đặc biệt hữu ích khi constructor cần kiểm tra tham số, chuẩn hóa dữ liệu hoặc tính toán đối số trước khi chuyển quyền khởi tạo cho constructor của lớp cha hay constructor khác trong cùng lớp.

Với chủ đề này, cần phân biệt ba loại dữ liệu thường xuất hiện trong constructor:

- **Tham số constructor** là các giá trị được truyền vào khi tạo đối tượng. Có thể đọc và sử dụng chúng trong phần đầu constructor.
- **Biến cục bộ** là các giá trị trung gian được khai báo trong phần đầu constructor. Chúng có thể lưu dữ liệu đã kiểm tra hoặc đã chuẩn hóa để truyền vào `super(...)` hay `this(...)`.
- **Thuộc tính của đối tượng** là trạng thái gắn với `this`. Quy tắc truy cập chúng trước lời gọi constructor khác chặt chẽ hơn; không thể đọc chúng như biến cục bộ.

## 1. Phần prologue và epilogue

Khi constructor có lời gọi tường minh đến `super(...)` hoặc `this(...)`, các câu lệnh được chia thành hai phần:

```java
class BaseAccount {
    BaseAccount(String accountCode) {
        // Khởi tạo trạng thái của lớp cha
    }
}

class Account extends BaseAccount {
    private final String displayName;

    Account(String rawCode, String rawName) {
        // Prologue: trước lời gọi constructor
        String code = normalizeCode(rawCode);
        String name = normalizeName(rawName);

        super(code);

        // Epilogue: sau lời gọi constructor
        this.displayName = name;
    }

    private static String normalizeCode(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Mã tài khoản không được để trống");
        }
        return value.strip();
    }

    private static String normalizeName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Tên hiển thị không được để trống");
        }
        return value.strip();
    }
}
```

Trong ví dụ này:

- `rawCode` và `rawName` là tham số constructor. Chúng có thể được dùng trực tiếp trong các biểu thức kiểm tra.
- `code` và `name` là biến cục bộ. Chúng giữ kết quả sau khi chuẩn hóa để lời gọi `super(code)` nhận đúng giá trị.
- `this.displayName` chỉ được gán sau `super(code)`, khi phần khởi tạo lớp cha đã hoàn tất.

Prologue chạy trước lời gọi constructor lớp cha hoặc constructor được ủy quyền. Nếu một phép kiểm tra ném ngoại lệ, lời gọi `super(...)` hoặc `this(...)` chưa diễn ra và đối tượng không được tạo thành công. Đây là cách triển khai fail-fast phù hợp cho dữ liệu đầu vào không hợp lệ.

## 2. Sử dụng tham số constructor

Tham số constructor là biến cục bộ của lần gọi constructor đó. Vì vậy, prologue có thể đọc tham số, kiểm tra giá trị, truyền tham số cho phương thức trợ giúp tĩnh hoặc kết hợp nhiều tham số để tạo dữ liệu mới.

```java
class Amount {
    Amount(long value) {
        // Lưu hoặc xử lý giá trị amount
    }
}

class PositiveAmount extends Amount {
    PositiveAmount(long value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value phải lớn hơn 0");
        }

        super(value);
    }
}
```

Lớp `PositiveAmount` kiểm tra tham số `value` trước khi gọi constructor của `Amount`. Nếu giá trị không hợp lệ, ngoại lệ được ném ngay trong prologue. Constructor lớp cha không phải thực hiện công việc khởi tạo với dữ liệu đã biết là sai.

Tham số không được khai báo `final` có thể được gán lại vì tham số cũng là biến cục bộ. Tuy nhiên, nên giữ nguyên giá trị đầu vào và tạo biến cục bộ mới cho dữ liệu đã chuẩn hóa:

```java
class CustomerBase {
    CustomerBase(String name) {
        // Lưu tên chuẩn hóa
    }
}

class Customer extends CustomerBase {
    Customer(String rawName) {
        String normalizedName = normalizeName(rawName);
        super(normalizedName);
    }

    private static String normalizeName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("name không được để trống");
        }
        return value.strip();
    }
}
```

Cách viết này làm rõ sự khác nhau giữa dữ liệu người gọi truyền vào (`rawName`) và dữ liệu đã qua kiểm tra (`normalizedName`). Nếu tham số được khai báo `final`, không thể gán lại tham số đó; việc tạo biến cục bộ mới vẫn được phép.

## 3. Khai báo và sử dụng biến cục bộ trong prologue

Biến cục bộ có thể được khai báo trong prologue để lưu kết quả của phép tính hoặc kiểm tra. Biến phải được gán giá trị chắc chắn trước khi được đọc, giống quy tắc definite assignment trong các khối lệnh Java khác.

```java
class Endpoint {
    Endpoint(String host, int port, String authority) {
        // Lưu thông tin endpoint
    }
}

class NetworkEndpoint extends Endpoint {
    NetworkEndpoint(String hostInput, int portInput) {
        String host = requireHost(hostInput);
        int port = requirePort(portInput);
        String authority = host + ":" + port;

        super(host, port, authority);
    }

    private static String requireHost(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("host không được để trống");
        }
        return value.strip();
    }

    private static int requirePort(int value) {
        if (value < 1 || value > 65_535) {
            throw new IllegalArgumentException("port phải nằm trong khoảng 1..65535");
        }
        return value;
    }
}
```

`host`, `port` và `authority` là các biến cục bộ độc lập với trạng thái đối tượng. Chúng có thể được dùng làm đối số của `super(...)`. Mỗi biến chỉ được sử dụng sau khi đã có giá trị trên mọi nhánh thực thi đi đến vị trí sử dụng.

Từ Java 10, có thể dùng `var` để suy luận kiểu cho biến cục bộ khi biểu thức khởi tạo cung cấp đủ thông tin:

```java
NetworkEndpoint(String hostInput, int portInput) {
    var host = requireHost(hostInput);
    var port = requirePort(portInput);
    var authority = host + ":" + port;
    super(host, port, authority);
}
```

`var` chỉ thay cách khai báo kiểu của biến cục bộ; nó không thay đổi quy tắc prologue, không cho phép đọc `this` và không áp dụng để khai báo kiểu tham số constructor.

## 4. Kiểm tra đầu vào bằng phương thức trợ giúp

Khi quy tắc kiểm tra được dùng ở nhiều constructor, nên gom chúng vào phương thức `static`. Prologue có thể gọi phương thức tĩnh vì phương thức này không cần truy cập đối tượng đang được khởi tạo.

```java
import java.util.Objects;

class PersonBase {
    PersonBase(String name, int age) {
        // Lớp cha lưu hoặc xử lý thông tin chung
    }
}

final class Employee extends PersonBase {
    private final String department;

    Employee(String rawName, int age, String rawDepartment) {
        String name = requireText(rawName, "name");
        int validAge = requireAge(age);
        String department = requireText(rawDepartment, "department");

        super(name, validAge);

        this.department = department;
    }

    private static String requireText(String value, String parameterName) {
        Objects.requireNonNull(value, parameterName);
        String normalized = value.strip();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(parameterName + " không được để trống");
        }
        return normalized;
    }

    private static int requireAge(int age) {
        if (age < 18 || age > 67) {
            throw new IllegalArgumentException("age phải nằm trong khoảng 18..67");
        }
        return age;
    }
}
```

Ví dụ tách rõ ba giai đoạn:

1. **Đọc và kiểm tra tham số:** `rawName`, `age`, `rawDepartment` là đầu vào ban đầu.
2. **Chuẩn bị biến cục bộ:** `name`, `validAge`, `department` chứa dữ liệu hợp lệ đã chuẩn hóa.
3. **Khởi tạo đối tượng:** `super(name, validAge)` chuyển dữ liệu cần thiết cho lớp cha; phần epilogue gán `department` vào trạng thái của lớp con.

`Objects.requireNonNull` phù hợp khi `null` là đầu vào không được chấp nhận. `String.isBlank()` và `String.strip()` phù hợp khi chuỗi chỉ chứa khoảng trắng cũng phải bị từ chối. Hãy chọn loại ngoại lệ nhất quán với hợp đồng API: `NullPointerException` thường biểu thị tham số bắt buộc bị `null`, còn `IllegalArgumentException` biểu thị giá trị có kiểu đúng nhưng nằm ngoài miền hợp lệ.

## 5. Dùng biến cục bộ trước lời gọi `this(...)`

Prologue không chỉ đứng trước `super(...)`. Một constructor cũng có thể khai báo biến cục bộ và kiểm tra đầu vào trước khi gọi constructor khác trong cùng lớp bằng `this(...)`.

```java
class RetryPolicyBase {
    RetryPolicyBase(int attempts) {
        // Khởi tạo chính sách thử lại
    }
}

final class RetryPolicy extends RetryPolicyBase {
    RetryPolicy(String rawAttempts) {
        int parsedAttempts = Integer.parseInt(rawAttempts);
        this(parsedAttempts);
    }

    RetryPolicy(int attempts) {
        if (attempts < 1 || attempts > 10) {
            throw new IllegalArgumentException("attempts phải nằm trong khoảng 1..10");
        }
        super(attempts);
    }
}
```

Constructor nhận chuỗi phân tích chuỗi thành số trong prologue, sau đó chuyển giá trị cho constructor nhận `int`. Constructor nhận `int` chịu trách nhiệm kiểm tra miền giá trị trước khi gọi lớp cha. Nếu chuỗi không biểu diễn được một số nguyên, `Integer.parseInt` ném `NumberFormatException` và quá trình khởi tạo dừng trước khi `this(...)` được gọi.

Khi thiết kế constructor overload, hãy xác định một đường khởi tạo chịu trách nhiệm kiểm tra từng bất biến. Tránh để một overload công khai bỏ qua kiểm tra mà overload khác đang thực hiện. Việc kiểm tra dữ liệu ở constructor cuối cùng trước `super(...)` thường giúp mọi đường khởi tạo dùng chung một hợp đồng.

## 6. Phạm vi truy cập trong early construction context

Các câu lệnh trong prologue và các biểu thức đối số của `super(...)` hoặc `this(...)` thuộc *early construction context*. Đối tượng đang tạo chưa sẵn sàng để được truy cập như một đối tượng thông thường.

| Có thể thực hiện | Không được thực hiện |
| --- | --- |
| Đọc tham số constructor | Đọc trường instance của đối tượng đang tạo |
| Khai báo, gán và đọc biến cục bộ đã khởi tạo | Gọi phương thức instance của đối tượng đang tạo |
| Dùng hằng số, trường `static` và phương thức `static` phù hợp | Dùng biểu thức `this` thông thường hoặc truy cập thành viên qua `super` |
| Gọi phương thức trên đối tượng độc lập, chẳng hạn `rawValue.strip()` | Dùng tham chiếu phương thức hoặc biểu thức khác để truy cập instance đang tạo |
| Kiểm tra điều kiện và ném ngoại lệ bằng `throw` | Dùng `return` để thoát khỏi prologue |

Ví dụ sau không hợp lệ vì `this.code` là trường của đối tượng đang tạo và đang được đọc trước `super(...)`:

```java
class InvalidAccount extends BaseAccount {
    private String code;

    InvalidAccount(String input) {
        if (this.code == null) {       // Lỗi: đọc trường instance quá sớm
            throw new IllegalArgumentException("code chưa có giá trị");
        }
        super(input);
    }
}
```

Hãy kiểm tra dữ liệu từ tham số hoặc biến cục bộ thay vì đọc trường của đối tượng:

```java
InvalidAccount(String input) {
    String code = normalizeCode(input);
    super(code);
    this.code = code;
}
```

Lời gọi `super(...)` hoặc `this(...)` phải nằm trong constructor body và chỉ có tối đa một lời gọi như vậy. Mọi đường thực thi hoàn tất bình thường của prologue phải đi đến lời gọi constructor. Có thể kết thúc sớm bằng `throw`, nhưng không thể dùng `return` trong prologue.

Nếu constructor không viết lời gọi tường minh, Java chèn lời gọi `super()` không tham số. Khi đó prologue rỗng và các câu lệnh viết trong constructor chạy ở phần epilogue, sau lời gọi `super()` ngầm định. Vì vậy, muốn kiểm tra đầu vào trước constructor lớp cha, cần viết rõ lời gọi `super(...)` hoặc `this(...)` sau các câu lệnh kiểm tra.

## 7. Ngoại lệ: gán trường chưa khởi tạo trong prologue

Quy tắc early construction context không đồng nghĩa với việc tuyệt đối không thể chạm đến trường instance. Java cho phép gán trường của lớp đang được khởi tạo trước `super(...)` bằng phép gán, nhưng không cho phép đọc giá trị trường đó trong prologue. Trường được gán phải là trường chưa có initializer; với trường `final`, phép gán phải tuân thủ quy tắc definite assignment và chỉ được thực hiện một lần.

```java
import java.util.Objects;

class Parent {
    Parent() {
        printState();
    }

    void printState() {
        System.out.println("Parent");
    }
}

class Child extends Parent {
    private final String state;

    Child(String input) {
        this.state = Objects.requireNonNull(input);
        super();
    }

    @Override
    void printState() {
        System.out.println(state);
    }
}
```

Ở đây `state` là trường `final` chưa có initializer và được gán trước `super()`. Nếu constructor của lớp cha gọi phương thức được override, phần triển khai ở lớp con có thể quan sát giá trị đã gán thay vì giá trị mặc định `null`.

Đây là khả năng chuyên biệt để kiểm soát thứ tự khởi tạo. Gọi phương thức có thể bị override từ constructor lớp cha vẫn là thiết kế cần tránh khi có thể, vì lớp con có thể chưa hoàn tất các bất biến khác. Với kiểm tra đầu vào thông thường, hãy ưu tiên tham số và biến cục bộ trong prologue; chỉ gán trường sớm khi có lý do thiết kế rõ ràng.

## 8. Quy trình kiểm tra đầu vào nên áp dụng

Một constructor có prologue dễ đọc khi các bước được sắp xếp theo trình tự sau:

1. Xác định tham số bắt buộc và miền giá trị hợp lệ của từng tham số.
2. Kiểm tra `null`, chuỗi rỗng, khoảng trắng, giới hạn số và các điều kiện phụ thuộc giữa nhiều tham số.
3. Chuẩn hóa dữ liệu thành biến cục bộ có tên mô tả rõ ý nghĩa, chẳng hạn `normalizedName` hoặc `validatedPort`.
4. Gọi `super(...)` hoặc `this(...)` bằng các giá trị đã kiểm tra.
5. Trong epilogue, gán những trường còn lại và hoàn tất trạng thái của lớp hiện tại.

Không nên đặt thao tác có tác dụng phụ khó đảo ngược vào prologue, chẳng hạn mở kết nối, đăng ký listener toàn cục hoặc ghi dữ liệu ra hệ thống bên ngoài. Một kiểm tra thất bại sẽ dừng trước lời gọi constructor, nhưng các tác dụng phụ đã thực hiện trong prologue không tự động được Java hoàn tác. Prologue phù hợp nhất với việc kiểm tra, chuẩn hóa và tính toán dữ liệu có thể thực hiện an toàn trước khi đối tượng được khởi tạo.

## 9. Trạng thái theo phiên bản Java

| Phiên bản | Trạng thái của Flexible Constructor Bodies |
| --- | --- |
| Java 22 | Preview lần 1, JEP 447 — tên ban đầu là *Statements before super(...)* |
| Java 23 | Preview lần 2, JEP 482 |
| Java 24 | Preview lần 3, JEP 492 |
| Java 25 | Ổn định, JEP 513 |
| Java 26 và Java 27 | Tiếp tục là tính năng ổn định; không cần `--enable-preview` |

Với dự án hiện đại dùng JDK 25 trở lên, hãy áp dụng cú pháp ổn định của JEP 513 và biên dịch theo release mục tiêu của dự án. Các tài liệu Java 22–24 chỉ có giá trị tham khảo lịch sử về quá trình preview; không cần bật preview để sử dụng tính năng này trên JDK 25–27.

## Tài liệu tham khảo

- [JEP 513 — Flexible Constructor Bodies](https://openjdk.org/jeps/513)
- [Oracle Java 27 Language Updates — Flexible Constructor Bodies](https://docs.oracle.com/en/java/javase/27/language/flexible-constructor-bodies.html)
- [Java Language Specification, Java SE 27 — Constructor Body và Constructor Invocations](https://docs.oracle.com/javase/specs/jls/se27/html/jls-8.html)
- [Oracle Java Language Changes Summary — trạng thái permanent/preview theo phiên bản](https://docs.oracle.com/en/java/javase/27/language/java-language-changes-summary.html)
