# Enum triển khai giao diện

## 1. Vì sao một enum cần triển khai interface?

**Enum** được đưa vào từ Java 5 để biểu diễn tập hằng có kiểu rõ ràng và số lượng phần tử xác định, chẳng hạn trạng thái đơn hàng, mức ưu tiên hoặc loại phép toán. Trong Java hiện đại, enum vẫn hữu ích vì mỗi hằng là một đối tượng có thể mang dữ liệu và hành vi riêng.

Một enum có thể triển khai (`implements`) một hoặc nhiều **interface**. Nhờ vậy, các hằng enum có thể được truyền đến những API làm việc với một *hợp đồng hành vi chung*, không cần phụ thuộc vào một kiểu enum cụ thể.

Ví dụ, hệ thống cần mọi trạng thái có một mã ổn định để hiển thị hoặc trao đổi với hệ thống bên ngoài:

```java
interface HasCode {
    String code();
}

enum TicketStatus implements HasCode {
    OPEN("O"),
    IN_PROGRESS("P"),
    CLOSED("C");

    private final String code;

    TicketStatus(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

public class Demo {
    static void printCode(HasCode item) {
        System.out.println(item.code());
    }

    public static void main(String[] args) {
        TicketStatus status = TicketStatus.IN_PROGRESS;
        printCode(status); // P
    }
}
```

`TicketStatus` vừa là **kiểu enum** với ba giá trị hợp lệ, vừa thỏa mãn **kiểu interface** `HasCode`. Phương thức `printCode()` chỉ quan tâm đối tượng có cung cấp `code()`.

Cú pháp tổng quát:

```java
enum TenEnum implements GiaoDienA, GiaoDienB {
    HANG_1, HANG_2;
    // Các trường và phương thức nếu cần
}
```

Các quy tắc ngôn ngữ quan trọng:

- Mọi enum đều kế thừa ngầm định `java.lang.Enum<TenEnum>`; enum không thể `extends` thêm một lớp khác nhưng có thể `implements` nhiều interface.
- Phương thức thực thi hợp đồng interface phải có đúng chữ ký và quyền truy cập hợp lệ; thông thường là `public`. Nên dùng `@Override` để phát hiện sai sót lúc biên dịch.
- Nếu sau danh sách hằng có thêm trường, constructor hoặc phương thức, cần kết thúc danh sách hằng bằng dấu `;`. Constructor enum không thể là `public` hay `protected`.
- Hằng enum được tạo và quản lý bởi JVM; mã ứng dụng không được tạo hằng mới bằng `new`.

## 2. Hai cách cung cấp hành vi cho interface

Các hằng có thể **dùng chung một cách triển khai** hoặc **cung cấp cách triển khai khác nhau**.

### 2.1. Phương thức dùng chung ở cấp enum

Trong ví dụ `TicketStatus`, tất cả hằng dùng chung phương thức:

```java
@Override
public String code() {
    return code;
}
```

Sự khác biệt nằm ở dữ liệu `code` được truyền vào constructor. Cách này phù hợp khi các hằng chỉ khác *tham số* hoặc *dữ liệu bất biến*. Không cần lặp lại cùng một phương thức cho mỗi hằng.

### 2.2. Phương thức riêng cho từng hằng

Khi hành vi thực sự khác nhau, Java cho phép đặt một phần thân lớp ngay sau tên hằng (*constant-specific class body*). Ví dụ, enum triển khai interface chuẩn `IntBinaryOperator` để tính toán:

```java
import java.util.function.IntBinaryOperator;

enum Calculation implements IntBinaryOperator {
    ADD {
        @Override
        public int applyAsInt(int left, int right) {
            return Math.addExact(left, right);
        }
    },
    MAX {
        @Override
        public int applyAsInt(int left, int right) {
            return Math.max(left, right);
        }
    };
}

public class CalculationDemo {
    static int execute(IntBinaryOperator operation, int a, int b) {
        return operation.applyAsInt(a, b);
    }

    public static void main(String[] args) {
        System.out.println(execute(Calculation.ADD, 8, 5)); // 13
        System.out.println(execute(Calculation.MAX, 8, 5)); // 8
    }
}
```

`IntBinaryOperator` là functional interface trong `java.util.function`, được bổ sung ở Java 8 và vẫn dùng phổ biến. `Math.addExact()` cũng có từ Java 8, ném `ArithmeticException` nếu phép cộng `int` bị tràn. Đây là ví dụ kết hợp nền tảng enum của Java 5 với các API Java hiện đại.

Mỗi hằng `ADD` và `MAX` cung cấp thuật toán riêng cho cùng một hợp đồng `applyAsInt`. Hàm `execute()` không cần dùng `if` hoặc `switch` để phân biệt hằng. Nếu không có triển khai chung của phương thức trừu tượng, các hằng có phần thân riêng phải cung cấp triển khai cần thiết, nếu không sẽ có lỗi biên dịch.

| Tiêu chí | Triển khai chung | Triển khai theo từng hằng |
| --- | --- | --- |
| Hành vi | Cùng thuật toán, khác dữ liệu | Có thuật toán khác nhau |
| Vị trí | Trong phần thân chính của enum | Trong `{ ... }` của từng hằng |
| Trường hợp phù hợp | Mã, nhãn, cấu hình cố định | Quy tắc tính toán, hành vi cố định |
| Cần chú ý | Tránh tạo `switch` quá dài để mô tả quá nhiều khác biệt | Tránh lặp cùng logic chỉ khác một tham số |

## 3. Một interface có thể thống nhất nhiều enum khác nhau

Các module nghiệp vụ có thể có các tập sự kiện riêng nhưng cùng cần ghi nhật ký audit. Interface cho phép nhận chúng qua một hợp đồng:

```java
interface AuditEvent {
    String code();
}

enum AccountEvent implements AuditEvent {
    SIGN_IN("account.sign_in"),
    SIGN_OUT("account.sign_out");

    private final String code;

    AccountEvent(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

enum OrderEvent implements AuditEvent {
    CREATED("order.created"),
    CANCELLED("order.cancelled");

    private final String code;

    OrderEvent(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

public class AuditDemo {
    static void record(AuditEvent event) {
        System.out.println("Audit: " + event.code());
    }

    public static void main(String[] args) {
        record(AccountEvent.SIGN_IN); // Audit: account.sign_in
        record(OrderEvent.CREATED);   // Audit: order.created
    }
}
```

Trong thiết kế này, `AccountEvent` và `OrderEvent` vẫn giữ các tập hằng riêng theo từng miền. Cả hai triển khai `AuditEvent` nên `record(AuditEvent)` nhận được cả hai mà không cần kiểu kiểm tra đặc biệt.

Mã bên ngoài như `"account.sign_in"` có thể cần giữ ổn định để tương thích với dữ liệu đã lưu. Nếu dùng `name()` làm mã giao tiếp, việc đổi tên hằng Java có thể phá vỡ tương thích; nếu dùng `ordinal()`, việc đổi thứ tự khai báo hằng có thể làm sai dữ liệu. Trường `code` riêng giúp kiểm soát hợp đồng bên ngoài.

Đây là **đa hình theo interface**: nhiều enum khác nhau cùng cung cấp hành vi mà không phải nhập mọi giá trị thành một enum khổng lồ.

## 4. Triển khai nhiều interface và dùng `default` method

Một enum có thể triển khai nhiều hợp đồng. Ví dụ một hợp đồng xác định mã, hợp đồng khác cung cấp mô tả:

```java
interface Identified {
    String id();
}

interface Described {
    String description();
}

enum Severity implements Identified, Described {
    LOW("L", "Thấp"),
    HIGH("H", "Cao");

    private final String id;
    private final String description;

    Severity(String id, String description) {
        this.id = id;
        this.description = description;
    }

    @Override
    public String id() {
        return id;
    }

    @Override
    public String description() {
        return description;
    }
}
```

Kể từ Java 8, interface có thể định nghĩa `default` method, giúp dùng chung logic nhỏ mà không lặp lại trong nhiều enum:

```java
interface LabeledCode {
    String code();

    default String displayCode() {
        return "[" + code() + "]";
    }
}

enum ProcessState implements LabeledCode {
    READY("READY"),
    FAILED("FAILED");

    private final String code;

    ProcessState(String code) {
        this.code = code;
    }

    @Override
    public String code() {
        return code;
    }
}

// ProcessState.READY.displayCode() trả về "[READY]".
```

Nếu hai interface cùng cung cấp `default` method trùng chữ ký và xảy ra xung đột kế thừa, enum phải giải quyết xung đột, thường bằng cách tự ghi đè phương thức đó.

## 5. Kiểu interface không thay thế mọi khả năng của kiểu enum

Khi tham chiếu được khai báo theo kiểu interface, ta chỉ gọi trực tiếp được những phương thức có trong hợp đồng đó. Các phương thức đặc thù của enum không tự xuất hiện trong interface:

```java
AuditEvent event = AccountEvent.SIGN_IN;
System.out.println(event.code()); // account.sign_in

// event.name();              // Lỗi biên dịch: AuditEvent không khai báo name()
// AuditEvent.values();       // Lỗi biên dịch: interface không có values()
// AuditEvent.valueOf("..."); // Không có phương thức như enum cụ thể

System.out.println(AccountEvent.SIGN_IN.name()); // SIGN_IN
System.out.println(AccountEvent.values().length); // 2
```

`values()` và `valueOf(String)` được cung cấp cho **từng kiểu enum cụ thể**, không phải cho interface mà enum triển khai. Nếu API cần liệt kê các hằng của một enum, nó phải biết chính xác kiểu enum đó hoặc được cung cấp đối tượng `Class` tương ứng để dùng các API phản chiếu phù hợp.

Hai collection được tối ưu cho enum cũng yêu cầu **kiểu enum cụ thể**:

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<AccountEvent> watched = EnumSet.of(
    AccountEvent.SIGN_IN, AccountEvent.SIGN_OUT
);

EnumMap<AccountEvent, Integer> counts =
    new EnumMap<>(AccountEvent.class);
counts.put(AccountEvent.SIGN_IN, 1);

// EnumSet<AuditEvent> invalid; // AuditEvent chỉ là interface
// EnumMap<AuditEvent, Integer> invalid;
```

`EnumSet<E>` và `EnumMap<K, V>` yêu cầu tham số phần tử hoặc khóa là kiểu enum. Vì vậy không thể khai báo chúng với `AuditEvent`, dù tất cả đối tượng runtime đều là enum. Nếu cần tập hợp nhiều enum khác nhau cùng triển khai một interface, hãy sử dụng collection thông thường như `List<AuditEvent>` hoặc `Set<AuditEvent>`.

Với các hằng **cùng kiểu enum**, toán tử `==` là cách so sánh hợp lệ và thường được ưu tiên vì mỗi hằng là một đối tượng duy nhất:

```java
boolean same = AccountEvent.SIGN_IN == AccountEvent.SIGN_IN; // true
```

Không suy rộng đặc điểm này sang các lớp bao như `Integer`, nơi `==` trên hai tham chiếu không biểu thị phép so sánh giá trị.

## 6. Chọn cách thiết kế phù hợp trong Java hiện đại

| Nhu cầu | Cách thiết kế | Lý do |
| --- | --- | --- |
| Tập giá trị cố định cùng cung cấp mã/nhãn | Enum có trường bất biến, triển khai interface | Hợp đồng rõ ràng, ít lặp mã |
| Mỗi giá trị có một thuật toán riêng | Enum triển khai interface, hằng ghi đè phương thức | Đa hình, tránh rải nhánh điều kiện |
| Nhiều enum ở nhiều miền cần một API chung | Interface chung, từng enum triển khai | Giữ ranh giới từng miền |
| Hành vi phụ thuộc dịch vụ bên ngoài hoặc dữ liệu từng request | Strategy/service được quản lý và tiêm phụ thuộc | Enum không nên giữ trạng thái thay đổi theo request |
| Mã cần lưu trong cơ sở dữ liệu hoặc trao đổi qua API | Trường mã ổn định được khai báo tường minh | Tránh phụ thuộc vào tên hoặc thứ tự hằng |
| Cần `EnumSet` hoặc `EnumMap` | Dùng kiểu enum cụ thể | Các collection này có ràng buộc kiểu enum |

**Tránh đặt trạng thái thay đổi theo request trong trường của enum.** Hằng enum được chia sẻ trong ứng dụng; trạng thái có thể thay đổi sẽ gây lỗi logic hoặc vấn đề đồng thời nếu không quản lý cẩn thận. Các ví dụ dùng trường `private final` và phương thức không sửa trạng thái hằng. Với thao tác có phụ thuộc như truy cập cơ sở dữ liệu, gọi dịch vụ hoặc sử dụng cấu hình động, nên cân nhắc đưa hành vi vào lớp service/strategy.

Enum triển khai interface phù hợp nhất khi **tập lựa chọn cố định** và **hợp đồng hành vi ổn định**. Nếu các hằng chỉ khác một nhãn, một trường dữ liệu và phương thức dùng chung thường đã đủ; không nhất thiết tạo phần thân cho từng hằng.

## 7. Bài tập vận dụng

**Bài 1 — Phương thức chung:** Tạo interface `CodeLabel` có `String code()` và enum `PaymentState` gồm `PENDING("P")`, `PAID("D")`, `FAILED("F")`. Viết hàm nhận `CodeLabel` rồi in mã. Xác nhận `PaymentState.PAID` cho kết quả `D`.

**Bài 2 — Hành vi theo hằng:** Tạo enum `NumberOperation implements IntBinaryOperator` có `MULTIPLY` (dùng `Math.multiplyExact`) và `MIN` (dùng `Math.min`). Viết hàm nhận `IntBinaryOperator` và hai số nguyên; đầu vào `(6, 4)` lần lượt cho kết quả `24` và `4`.

**Bài 3 — Nhiều enum chung interface:** Tạo `UserEvent` và `InvoiceEvent`, mỗi enum có mã ổn định và cùng triển khai `DomainEvent { String code(); }`. Viết `publish(DomainEvent event)` nhận được cả hai loại. Giải thích vì sao `EnumSet<DomainEvent>` không hợp lệ.

Khi tự đánh giá lời giải, hỏi ba điều: phương thức được triển khai **ở cấp enum hay từng hằng**; API nhìn thấy **kiểu enum hay kiểu interface**; và dữ liệu cần lưu có thật sự là **trạng thái bất biến của một hằng** hay không.

**Ghi nhớ:** Khả năng enum triển khai interface đã có từ Java 5 và vẫn là nền tảng thiết kế hữu ích. Nó kết hợp tập hằng an toàn kiểu với tính đa hình, và có thể dùng cùng các API hiện đại như `java.util.function`, `default` method, `EnumSet` và `EnumMap` khi phù hợp.
