# Kiểm tra điều kiện hợp lệ trong hàm khởi tạo của đối tượng giá trị

Trong thiết kế phần mềm theo phong cách hàm, dữ liệu nên có **ý nghĩa rõ ràng**: thay vì truyền đi khắp hệ thống những chuỗi, số nguyên hoặc tập hợp mà bên nhận phải liên tục tự hỏi “giá trị này có hợp lệ không?”, ta có thể định nghĩa một **đối tượng giá trị** (*value object*) chỉ cho phép tạo ra trạng thái đúng với quy tắc miền.

Ví dụ, một số nguyên bất kỳ không nhất thiết là “số lượng vé” hợp lệ: `0`, số âm hoặc số lớn hơn giới hạn hệ thống có thể bị cấm. Một chuỗi bất kỳ cũng không nhất thiết là mã sản phẩm hợp lệ: nó có thể rỗng, chứa khoảng trắng sai vị trí hoặc có ký tự không được hỗ trợ. Nếu các quy tắc ấy chỉ được kiểm tra rải rác ở controller, service và database, bất kỳ đường tạo đối tượng nào bị bỏ sót đều có thể đưa dữ liệu sai vào phần lõi.

**Kiểm tra điều kiện hợp lệ ngay trong constructor** là một cách thiết kế giúp bảo vệ bất biến của đối tượng: hoặc tạo được một giá trị đúng hợp đồng, hoặc việc tạo đối tượng thất bại một cách tường minh. Java hỗ trợ cách này bằng constructor của lớp thông thường và **canonical/compact constructor của `record`**.

Trong module **FUNCTIONAL_PROGRAMMING**, bài học này kết nối việc mô hình hóa dữ liệu Java với **pure function**, dữ liệu bất biến, tính minh bạch của hàm và việc tách các tác dụng phụ ra khỏi lõi nghiệp vụ. Trọng tâm của chương **Mô hình dữ liệu Java** không phải “dùng `record` ở mọi nơi”, mà là **làm cho trạng thái không hợp lệ khó xuất hiện và dễ phát hiện**.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích **value object**, **bất biến đối tượng** (*invariant*) và ý nghĩa của việc thiết kế “tạo ra được tức là hợp lệ”.
2. Xác định quy tắc nào phải được kiểm tra khi tạo giá trị và quy tắc nào thuộc về ca sử dụng, hạ tầng hoặc trạng thái thay đổi theo thời gian.
3. Viết constructor kiểm tra đầu vào cho **lớp `final` có trường `private final`** và cho **Java `record`**.
4. Dùng compact constructor của `record` để chuẩn hóa tham số, kiểm tra `null`, miền số và quan hệ giữa nhiều trường.
5. Tránh nhầm **`final`/`record`** với bất biến sâu; sử dụng defensive copy khi constructor nhận danh sách hoặc mảng có thể thay đổi.
6. Phân biệt chiến lược **ném ngoại lệ khi tạo đối tượng** với **factory trả kết quả lỗi có kiểu**, không dùng `null` để che giấu dữ liệu sai.
7. Tái tạo đối tượng sau thay đổi theo cách **tạo giá trị mới và kiểm tra lại bất biến**, thay vì cung cấp setter phá hợp đồng.
8. Viết kiểm thử cho constructor, ranh giới dữ liệu, trường hợp biên, tính bằng nhau và tính độc lập với trạng thái bên ngoài.

## 1. Value object là một giá trị có ý nghĩa, không chỉ là một túi thuộc tính

Một **value object** thường được nhận biết bằng **giá trị các thành phần** thay vì danh tính kỹ thuật của một instance. Ví dụ, hai đối tượng cùng biểu diễn mã hàng `"BOOK-001"` có thể được coi là bằng nhau theo nghiệp vụ, dù được tạo ở hai thời điểm khác nhau.

Một value object hữu ích thường có các đặc điểm:

- **Có tên miền rõ ràng:** `Quantity`, `ProductSku`, `DateRange`, `UnitPrice` thay vì `int`, `String` hoặc `List` không ngữ cảnh.
- **Có bất biến:** một số trạng thái không được phép tồn tại, ví dụ `Quantity.value() <= 0`.
- **Không bị sửa sau khi tạo:** muốn thay đổi, ta tạo giá trị mới theo cùng hợp đồng.
- **So sánh theo giá trị:** hai giá trị cùng các thành phần có ý nghĩa được coi là tương đương theo quy tắc đã định.
- **Không tự thực hiện I/O:** tạo và kiểm tra đối tượng giá trị thường là thao tác xác định được từ đầu vào.

Đối chiếu:

```java
// Mã nguồn chưa biểu đạt được quy tắc miền:
void reserve(int quantity) {
    // quantity = -3 có được phép không?
}

// Chữ ký truyền tải ý nghĩa tốt hơn:
void reserve(Quantity quantity) {
    // Quantity phải đi qua đường tạo hợp lệ.
}
```

Chữ ký thứ hai không có nghĩa toàn bộ ca sử dụng đã an toàn: số chỗ còn lại, phân quyền và xung đột ghi dữ liệu vẫn cần kiểm tra riêng. Nhưng nó giúp **loại bỏ một nhóm lỗi liên quan đến dữ liệu đầu vào** khỏi những hàm chỉ nhận `Quantity` hợp lệ.

Trong mô hình domain-driven design, value object thường khác **entity**: entity có danh tính ổn định xuyên suốt vòng đời, còn value object nhấn mạnh đặc tính và giá trị. Một mã định danh có thể được **bọc** trong value object, dù đối tượng được mã ấy định danh là entity.

## 2. Bất biến của giá trị khác với điều kiện nghiệp vụ thay đổi

**Bất biến** (*invariant*) là điều kiện phải đúng với **mọi instance hợp lệ** của một kiểu dữ liệu. Ví dụ:

\[
\forall q \in \mathrm{Quantity},\quad q.value > 0.
\]

Nếu kiểu `Quantity` biểu diễn số lượng mặt hàng phải dương, `0` và số âm không thuộc miền giá trị hợp lệ của kiểu ấy. Có thể thực thi bất biến bằng cách ngăn constructor tạo ra chúng.

Không phải mọi điều kiện kiểm tra đều là bất biến cần nhét vào constructor:

| Điều kiện | Đặt ở đâu thường hợp lý? | Vì sao? |
| --- | --- | --- |
| Mã sản phẩm không rỗng, đúng định dạng | Constructor `ProductSku` | Gắn với bản thân giá trị |
| Số lượng phải là số nguyên dương | Constructor `Quantity` | Đúng ở mọi nơi sử dụng kiểu ấy |
| Ngày bắt đầu không sau ngày kết thúc | Constructor `DateRange` | Quan hệ giữa thành phần của **cùng** giá trị |
| Người mua có đủ tiền tại thời điểm thanh toán | Ca sử dụng/giao dịch | Phụ thuộc dữ liệu bên ngoài và thời điểm |
| Còn đủ hàng trong kho | Ca sử dụng + kiểm tra ghi nguyên tử | Trạng thái kho có thể thay đổi |
| Mã giảm giá có còn hiệu lực vào “hôm nay” không | Chính sách nhận `now` rõ ràng | Phụ thuộc đồng hồ và luật theo thời gian |
| Email đã tồn tại trong cơ sở dữ liệu chưa | Dịch vụ hoặc constraint lưu trữ | Cần tra cứu, có race condition |
| Chuỗi JSON chứa đúng trường cần thiết | Lớp decode biên dữ liệu | Cần phân tích dữ liệu thô trước khi tạo domain value |

**Quy tắc thực hành:** constructor của value object nên kiểm tra **những sự thật xác định được chỉ từ các tham số tạo đối tượng**. Không nên gọi database, API, đồng hồ hoặc bộ sinh số ngẫu nhiên ngay trong constructor để quyết định đối tượng có hợp lệ hay không.

Nếu điều kiện phụ thuộc chính sách cấu hình, hãy xem xét xem nó thực sự là **đặc tính bất biến của kiểu** hay **quy tắc của một ca sử dụng cụ thể**. Ví dụ, `Quantity` có thể chỉ bắt buộc `> 0`, trong khi giới hạn “không mua quá 5 vé một lần” thuộc chính sách đặt vé; cùng một `Quantity(8)` có thể hợp lệ trong quy trình nhập kho.

## 3. Bảo vệ bất biến bằng constructor của lớp `final`

Trước khi dùng `record`, hãy xem cách truyền thống với lớp thông thường:

```java
import java.util.Objects;

public final class Quantity {
    private final int value;

    public Quantity(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        this.value = value;
    }

    public int value() {
        return value;
    }

    public Quantity plus(Quantity other) {
        Objects.requireNonNull(other, "other");
        return new Quantity(Math.addExact(value, other.value));
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof Quantity that)) return false;
        return value == that.value;
    }

    @Override
    public int hashCode() {
        return Integer.hashCode(value);
    }

    @Override
    public String toString() {
        return "Quantity[" + value + "]";
    }
}
```

Ví dụ `Quantity` có những điểm chủ chốt:

1. Lớp `final` không thể bị kế thừa để mở một đường đi tạo trạng thái trái hợp đồng thông qua subclass.
2. Trường `value` là `private final`, không có setter thay đổi giá trị sau khi tạo.
3. Constructor từ chối dữ liệu không hợp lệ **trước khi tạo ra instance dùng được**.
4. Phương thức `plus` tạo **một `Quantity` mới**, và giá trị mới lại đi qua cùng constructor. `Math.addExact` từ chối tràn số bằng `ArithmeticException`.
5. `equals`/`hashCode` so sánh theo giá trị, phù hợp với mục đích của value object.

Lớp không cần được coi là “không bao giờ có ngoại lệ”: `plus` có thể thất bại nếu phép cộng vượt miền `int`. Điều có ích là **không xuất hiện đối tượng `Quantity` với giá trị 0 hoặc số âm** qua API công khai này.

Ví dụ sử dụng:

```java
Quantity one = new Quantity(1);
Quantity two = new Quantity(2);
Quantity three = one.plus(two);

System.out.println(three.value()); // 3
System.out.println(one.value());   // 1: giá trị gốc không đổi.

// new Quantity(0);  // IllegalArgumentException.
// new Quantity(-4); // IllegalArgumentException.
```

**Giới hạn:** code trên là một ví dụ về thiết kế API Java bình thường, không phải biện pháp bảo mật chống mọi hình thức reflection, deserialization không tuân thủ hợp đồng hoặc sửa bộ nhớ ngoài ngôn ngữ. Với những framework có cơ chế khôi phục đối tượng riêng, cần kiểm tra cách chúng gọi constructor và thực thi các quy tắc miền.

## 4. Java `record` làm giảm boilerplate nhưng không tự kiểm tra dữ liệu

Java 16+ cung cấp **records** để mô tả các đối tượng mang dữ liệu. Với Java 17, có thể viết:

```java
record Quantity(int value) {
    public Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
```

Đây là **compact canonical constructor**. Java biết danh sách tham số từ header `record Quantity(int value)`; ta không cần lặp lại `int value` hoặc gán `this.value = value`.

Trong compact constructor, các thành phần record được gán tự động từ **giá trị cuối cùng của tham số** sau khi phần thân constructor hoàn tất bình thường. Nếu thân constructor ném ngoại lệ, quá trình xây dựng kết thúc bằng lỗi, không trả về một record hợp lệ.

Những thứ `record` tạo sẵn:

- Các trường instance ứng với record components, có tính `private final`.
- Accessor như `value()`.
- `equals`, `hashCode` và `toString` dựa trên các thành phần record.
- Cấu trúc khai báo làm lộ rõ những phần dữ liệu cấu thành giá trị.

Nhưng record **không tự biết** rằng `value > 0`. Nếu không định nghĩa constructor kiểm tra, `new Quantity(-10)` vẫn được tạo. `record` cũng **không bảo đảm bất biến sâu** nếu có thành phần là đối tượng mutable.

### 4.1. Compact constructor và canonical constructor đầy đủ

Hai cách dưới đây có mục đích tương đương đối với quy tắc `value > 0`, nhưng là **hai lựa chọn riêng**; không khai báo cả hai constructor cùng chữ ký trong một record.

**Dạng compact:**

```java
record PositiveNumber(int value) {
    PositiveNumber {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
    }
}
```

**Dạng canonical đầy đủ:**

```java
record PositiveNumber(int value) {
    PositiveNumber(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException("value must be positive");
        }
        this.value = value;
    }
}
```

Ví dụ dùng cùng tên `PositiveNumber` để so sánh, không được đặt đồng thời trong cùng file/package khi thử biên dịch. Dạng compact thường ngắn hơn khi chỉ cần kiểm tra hoặc chuẩn hóa đầu vào. Ở dạng canonical đầy đủ, ta tự chịu trách nhiệm gán từng component field đúng quy tắc Java.

**Quy tắc phạm vi truy cập:** với record công khai, canonical constructor không được có mức truy cập hẹp hơn record. Không được làm canonical constructor `private` rồi kỳ vọng các lời gọi bên ngoài hoàn toàn không thể tạo record, trừ khi bản thân khai báo/thiết kế quyền truy cập phù hợp với luật ngôn ngữ. Nếu muốn một đường tạo duy nhất trả lỗi có kiểu và chặn mọi lời gọi `new` từ ngoài, một lớp `final` có constructor `private` thường linh hoạt hơn.

### 4.2. Kiểm tra tham số trước khi thành phần record được gán

Trong thân compact constructor, nên dùng **tên tham số `value`**:

```java
record NonBlankText(String value) {
    NonBlankText {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(
                "value must not be blank"
            );
        }
    }
}
```

Không cố đọc `this.value` trước bước gán ngầm của compact constructor. Thứ ta đang kiểm tra và có thể chuẩn hóa là **tham số** đã nhận.

## 5. Chuẩn hóa và kiểm tra nên diễn ra theo một thứ tự có chủ đích

Một value object có thể biểu diễn **dạng chuẩn** (*canonical representation*) để hai đầu vào tương đương được tạo thành cùng một giá trị. Ví dụ mã SKU có quy tắc:

- Bỏ khoảng trắng ở hai đầu.
- Dùng chữ hoa theo quy tắc locale độc lập.
- Chỉ chấp nhận 3–12 ký tự từ `A-Z` và `0-9`.

```java
import java.util.Locale;
import java.util.Objects;

record ProductSku(String value) {
    ProductSku {
        Objects.requireNonNull(value, "value");

        value = value.strip().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9]{3,12}")) {
            throw new IllegalArgumentException(
                "SKU must contain 3-12 uppercase letters or digits"
            );
        }
    }
}
```

Ví dụ sử dụng:

```java
ProductSku a = new ProductSku(" book001 ");
ProductSku b = new ProductSku("BOOK001");

System.out.println(a.value()); // BOOK001
System.out.println(a.equals(b)); // true

// new ProductSku("a");        // Sai độ dài.
// new ProductSku("book-001"); // Sai ký tự theo quy tắc ví dụ.
```

**Tại sao được gán lại tham số `value`?** Trong compact constructor của record, ta được phép biến đổi/thay thế **tham số constructor**; Java sẽ gán kết quả cuối cùng vào field tương ứng. Điều này **khác** với việc sửa field `final` sau khi khởi tạo.

Thứ tự hợp lý:

```text
Giá trị đầu vào
       |
       v
Kiểm tra null / kiểu phù hợp
       |
       v
Chuẩn hóa được nghiệp vụ cho phép
       |
       v
Kiểm tra bất biến trên dạng chuẩn
       |
       v
Lưu dạng chuẩn trong đối tượng
```

Tuy nhiên, **không phải loại dữ liệu nào cũng được chuẩn hóa tùy ý**. Đổi chữ hoa/chữ thường của một chuỗi định danh chỉ hợp lệ khi hợp đồng miền coi hai dạng ấy là cùng một mã. Ví dụ không nên tự hạ chữ hoa phần local-part của mọi địa chỉ email nếu hệ thống không có quy tắc rõ ràng về tính tương đương. Chuẩn hóa sai có thể làm **mất thông tin**, chứ không chỉ làm dữ liệu “gọn hơn”.

### 5.1. Tránh phụ thuộc locale mặc định

`String.toUpperCase()` dùng locale mặc định ở những trường hợp thích hợp. Nếu ký tự hợp lệ của miền được định nghĩa theo bảng ASCII như mã SKU bên trên, `toUpperCase(Locale.ROOT)` giúp loại bỏ biến thiên do locale mặc định của máy. Nhưng nó không tự bảo đảm quy tắc biến đổi Unicode phức tạp hoặc tương thích với mọi loại định danh.

### 5.2. Không âm thầm “sửa” dữ liệu trái hợp đồng

```java
// Phản mẫu nếu số âm thực ra là dữ liệu sai:
record Quantity(int value) {
    Quantity {
        value = Math.max(1, value); // -100 âm thầm thành 1.
    }
}
```

Cách này giữ cho record trông hợp lệ, nhưng **che giấu lỗi đầu vào**. Với số lượng bắt buộc dương, nên từ chối `-100` thay vì lặng lẽ đổi nó thành `1`. Chuẩn hóa chỉ nên thực hiện những phép biến đổi **được nghiệp vụ định nghĩa là bảo toàn ý nghĩa**.

## 6. Kiểm tra `null` và lỗi trong constructor

Đối với các component kiểu tham chiếu, record không tự từ chối `null`. Ta cần quyết định rõ trường nào bắt buộc:

```java
import java.util.Objects;

record CustomerName(String value) {
    CustomerName {
        Objects.requireNonNull(value, "value");
        value = value.strip();
        if (value.isEmpty()) {
            throw new IllegalArgumentException(
                "Customer name must not be empty"
            );
        }
    }
}
```

`Objects.requireNonNull` ném `NullPointerException` nếu tham số `null`. `IllegalArgumentException` ở đây báo đầu vào có kiểu đúng nhưng vi phạm miền giá trị. Trong thực tế, cần **hợp đồng nhất quán** để người gọi biết ngoại lệ nào được coi là đầu vào sai và ngoại lệ nào là lỗi lập trình.

Hai phương án thường gặp:

| Cách xử lý | Khi hợp lý | Điều cần lưu ý |
| --- | --- | --- |
| `Objects.requireNonNull(x)` | `null` là vi phạm hợp đồng lập trình | Ném `NullPointerException`; thông báo cho developer, không tự suy ra HTTP 400 |
| `throw new IllegalArgumentException(...)` | Dữ liệu không thuộc miền hợp lệ của value object | Nên có thông báo/loại lỗi rõ, đừng lẫn với lỗi I/O |
| Factory trả `Result`/`Either` | Giá trị đầu vào chưa tin cậy; lỗi cần hiển thị chi tiết | Cần thiết kế kênh lỗi có kiểu; constructor bên trong vẫn nên bảo vệ bất biến |

**Không được hiểu “constructor có thể ném ngoại lệ” là value object không thuần khiết theo cùng nghĩa với I/O.** Một constructor chỉ dùng các đối số, không sửa trạng thái ngoài, có thể được coi là một **phép tính xác định nhưng không được định nghĩa cho mọi đầu vào**: đầu vào sai dẫn tới thất bại rõ ràng. Nếu ứng dụng cần mô hình hóa thất bại như **dữ liệu**, dùng factory trả kết quả có kiểu sẽ giúp việc hợp thành và kiểm thử rõ hơn.

## 7. Kiểm tra quan hệ giữa nhiều trường: bất biến toàn bộ giá trị

Một số bất biến không thể kiểm tra từng trường tách rời. Ví dụ một khoảng thời gian chỉ hợp lệ nếu ngày bắt đầu **không sau** ngày kết thúc.

```java
import java.time.LocalDate;
import java.util.Objects;

record DateRange(LocalDate start, LocalDate end) {
    DateRange {
        Objects.requireNonNull(start, "start");
        Objects.requireNonNull(end, "end");

        if (start.isAfter(end)) {
            throw new IllegalArgumentException(
                "start must not be after end"
            );
        }
    }

    boolean contains(LocalDate date) {
        Objects.requireNonNull(date, "date");
        return !date.isBefore(start) && !date.isAfter(end);
    }
}
```

Sử dụng:

```java
import java.time.LocalDate;

DateRange range = new DateRange(
    LocalDate.of(2027, 1, 1),
    LocalDate.of(2027, 1, 31)
);

System.out.println(range.contains(LocalDate.of(2027, 1, 20)));
// true

// new DateRange(LocalDate.of(2027, 2, 1),
//               LocalDate.of(2027, 1, 1)); // lỗi.
```

Hợp đồng ví dụ cho phép `start.equals(end)`: đó là một khoảng gồm đúng một ngày. Nếu nghiệp vụ đòi khoảng có độ dài dương, điều kiện phải đổi thành `!start.isBefore(end)` để từ chối trường hợp bằng nhau.

**Điểm quan trọng:** bất biến toàn bộ giá trị được kiểm tra **khi đã có đủ tất cả component**. Nếu đặt riêng quy tắc `start <= end` vào setter của từng field, rất dễ tạo ra trạng thái trung gian không hợp lệ. Một constructor nhận đủ dữ liệu tránh vấn đề ấy.

## 8. `record` và `final` chưa đủ để bảo đảm bất biến sâu

Xét record có một danh sách:

```java
import java.util.List;

record Team(List<String> members) {}
```

Trường `members` của record là `final` nhưng **đối tượng `List` được tham chiếu có thể mutable**:

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("An"));
Team team = new Team(original);

original.add("Bình");
System.out.println(team.members()); // [An, Bình]
```

Nếu `Team` là một value object có thành viên cố định, đây là một **lỗ hổng bất biến**: người gọi có thể sửa `original` sau khi `Team` đã được tạo. Cần **defensive copy**:

```java
import java.util.List;
import java.util.Objects;

record Team(List<String> members) {
    Team {
        Objects.requireNonNull(members, "members");
        if (members.isEmpty()) {
            throw new IllegalArgumentException(
                "Team must have at least one member"
            );
        }

        members = List.copyOf(members);
    }
}
```

Với `List<String>` ở ví dụ này:

- `List.copyOf` tạo danh sách không cho sửa thông qua API của danh sách kết quả; danh sách nguồn có thể là một implementation mutable.
- Nếu có `null` trong danh sách, `List.copyOf` ném `NullPointerException` theo hợp đồng của nó.
- Danh sách kết quả được dùng làm component của record, nên sửa danh sách gốc không làm thay đổi nội dung của `Team.members()`.
- `String` là bất biến, vì vậy không có đối tượng phần tử mutable cần bảo vệ trong ví dụ này.

```java
import java.util.ArrayList;
import java.util.List;

List<String> original = new ArrayList<>(List.of("An"));
Team team = new Team(original);

original.add("Bình");
System.out.println(team.members()); // [An]

// team.members().add("Chi");
// UnsupportedOperationException ở runtime.
```

**Lưu ý về bảo đảm:** `List.copyOf` không nhất thiết luôn cấp phát một vùng nhớ mới nếu đầu vào đã là danh sách bất biến thích hợp, nhưng hợp đồng kết quả là danh sách không thể sửa theo API. Đừng thiết kế dựa trên giả định tham chiếu `==`.

### 8.1. Sao chép nông không bảo vệ đối tượng phần tử mutable

```java
import java.util.List;

final class MutableMember {
    String name;
    MutableMember(String name) {
        this.name = name;
    }
}

record MutableTeam(List<MutableMember> members) {
    MutableTeam {
        members = List.copyOf(members);
    }
}
```

Danh sách không thể thêm/xóa phần tử qua accessor, nhưng `MutableMember.name` vẫn thay đổi được. Nếu value object cần bất biến sâu, nên dùng phần tử bất biến (ví dụ record chỉ chứa `String`) hoặc tạo bản sao phù hợp cho từng phần tử mutable; thiết kế quyền sở hữu tham chiếu phải nhất quán.

### 8.2. Nếu component là mảng?

Mảng Java luôn mutable:

```java
record Bytes(byte[] value) {}
```

Ngay cả khi clone mảng ở constructor, accessor mặc định `value()` vẫn có thể trả tham chiếu mảng bên trong; người gọi sửa nó và phá bất biến. Với dữ liệu mảng, một lớp thông thường có **defensive copy cả lúc nhận lẫn lúc trả** thường phù hợp hơn:

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutableBytes {
    private final byte[] data;

    ImmutableBytes(byte[] source) {
        Objects.requireNonNull(source, "source");
        data = source.clone();
    }

    byte[] toArray() {
        return data.clone();
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof ImmutableBytes that
            && Arrays.equals(data, that.data);
    }

    @Override
    public int hashCode() {
        return Arrays.hashCode(data);
    }
}
```

Điều này còn giúp so sánh **nội dung mảng**. `record Bytes(byte[] value)` nếu dùng trực tiếp sẽ có `equals`/`hashCode` theo thành phần mảng; mảng thông thường dùng **định danh tham chiếu** khi so bằng `equals`, không so từng byte. Vì vậy record không phải lựa chọn tối ưu cho mọi dữ liệu mutable.

## 9. Dữ liệu số và tiền: tránh tạo ra giá trị “hợp lệ về kiểu” nhưng sai ý nghĩa

Với số lượng, `int` và `long` giúp tránh một số lỗi dấu phẩy động, nhưng vẫn có giới hạn và có thể tràn. Với tiền, `double` dễ gây sai số biểu diễn; nhiều hệ thống dùng `BigDecimal` cùng chính sách tiền tệ rõ ràng.

Ví dụ `UnitPrice` lưu giá không âm, làm tròn **không tự động** về hai chữ số thập phân:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Objects;

record UnitPrice(BigDecimal amount) {
    UnitPrice {
        Objects.requireNonNull(amount, "amount");

        if (amount.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must not be negative"
            );
        }

        amount = amount.setScale(2, RoundingMode.UNNECESSARY);
    }
}
```

Hợp đồng:

- Giá `0` được phép theo ví dụ (hàng tặng, khuyến mãi).
- `amount.signum() < 0` từ chối số âm.
- `setScale(2, RoundingMode.UNNECESSARY)` chuẩn hóa giá thành hai chữ số thập phân **nếu việc giảm scale không cần làm tròn**; nếu cần làm tròn, nó ném `ArithmeticException`.
- Không dùng phép tạo `new BigDecimal(0.1)` từ literal `double` nếu mong giá trị thập phân chính xác `0.1`; ưu tiên `new BigDecimal("0.10")` hoặc giá trị từ parser thập phân phù hợp.

```java
import java.math.BigDecimal;

UnitPrice a = new UnitPrice(new BigDecimal("12.5"));
UnitPrice b = new UnitPrice(new BigDecimal("12.50"));

System.out.println(a.amount());  // 12.50
System.out.println(a.equals(b)); // true

// new UnitPrice(new BigDecimal("12.345"));
// ArithmeticException: không thể giảm scale xuống 2 mà không làm tròn.
```

**Tại sao phải chuẩn hóa scale?** `BigDecimal.equals` có xét cả giá trị và **scale**; ví dụ `new BigDecimal("12.5").equals(new BigDecimal("12.50"))` là `false` mặc dù `compareTo` cho biết hai số bằng nhau. Chuẩn hóa về scale 2 làm quan hệ `equals` của record phù hợp với quy tắc “mức giá có hai chữ số thập phân” của ví dụ.

**Giới hạn nghiệp vụ:** đây chỉ là một mô hình giá cho hệ thống **đã quy định hai chữ số thập phân**. Tiền tệ thực tế có quy tắc đơn vị nhỏ nhất khác nhau; `UnitPrice` không chứa mã tiền tệ, nên không được dùng để cộng giá USD và VND bừa bãi. Một value object `Money` đầy đủ cần biểu diễn tiền tệ, chính sách scale/làm tròn tương ứng và kiểm tra cùng loại tiền trước khi cộng.

### 9.1. Tránh kiểm tra dữ liệu bằng phép tính làm tràn số

```java
record TicketCount(int value) {
    TicketCount {
        if (value < 1) {
            throw new IllegalArgumentException("Must be positive");
        }
    }
}

TicketCount a = new TicketCount(Integer.MAX_VALUE);
TicketCount b = new TicketCount(1);

// int total = a.value() + b.value(); // Tràn số âm.
int total = Math.addExact(a.value(), b.value());
// ArithmeticException thay vì trả một "số lượng" âm sai.
```

Nếu constructor cho phép mọi `int > 0`, một phép cộng hai giá trị hợp lệ vẫn có thể vượt miền `int`. **Bất biến của toán hạng không tự bảo đảm kết quả phép toán nằm trong miền hợp lệ**. Mọi phép tạo giá trị mới cần đi qua constructor, hoặc trả lỗi rõ khi phép tính không hợp lệ.

## 10. Cấu trúc bất biến giúp gộp điều kiện của nhiều giá trị

Khi một đối tượng giá trị chứa những đối tượng giá trị khác, các bất biến có thể được **xây dựng theo tầng**. Ví dụ:

```java
import java.math.BigDecimal;
import java.util.Objects;

record OrderLine(
    ProductSku sku,
    Quantity quantity,
    UnitPrice unitPrice
) {
    OrderLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
        Objects.requireNonNull(unitPrice, "unitPrice");
    }

    BigDecimal lineTotal() {
        return unitPrice.amount()
            .multiply(BigDecimal.valueOf(quantity.value()));
    }
}
```

Điều kiện để ví dụ hoạt động:

- `ProductSku` đã kiểm tra mã và lưu dạng chuẩn.
- `Quantity` đã bảo đảm số lượng dương.
- `UnitPrice` đã bảo đảm giá không âm và đúng scale hai chữ số.
- `OrderLine` chỉ cần ngăn các component bắt buộc là `null` và áp dụng những **quy tắc riêng của dòng hàng**, nếu có.

`lineTotal` là **pure function** theo các giá trị thành phần: đọc dữ liệu, tính kết quả mới, không ghi database và không sửa đối tượng gốc. Trong ví dụ này, số lượng là `int` và tiền dùng `BigDecimal`, vì vậy không có tràn số nguyên máy theo cách của phép nhân `int`; tuy nhiên tính toán rất lớn vẫn có chi phí bộ nhớ/CPU cần quản lý.

Một ưu điểm của mô hình “validated types” là các hàm tầng trên **không phải lặp lại kiểm tra `quantity > 0` ở mọi nơi**, với điều kiện mọi đường tạo `Quantity` đều giữ bất biến.

### Không tạo quá nhiều lớp chỉ để làm đẹp chữ ký

Không cần bọc mỗi `String` và `int` thành một class trong mọi bài toán. Hãy chọn value object khi có **bất biến, đơn vị đo, quy tắc so sánh, hành vi miền hoặc rủi ro nhầm kiểu** đáng được bảo vệ. Ví dụ `LengthInMeters` và `WeightInKilograms` giúp tránh truyền nhầm `double` giữa hai đơn vị; còn một cờ UI chỉ dùng một lần có thể không cần một value object riêng.

## 11. Constructor từ chối hay factory trả lỗi có kiểu?

Constructor ném ngoại lệ giúp hợp đồng **“không bao giờ tạo thành công giá trị sai”** rất rõ. Nhưng ở ranh giới nhận **dữ liệu người dùng chưa được kiểm tra**, lỗi có thể là kết quả *bình thường* cần hiển thị chi tiết, không phải sự cố bất ngờ.

Có hai kiểu thiết kế phổ biến:

**Hướng A — constructor kiểm tra và ném ngoại lệ:**

```java
try {
    ProductSku sku = new ProductSku(rawSku);
    // Dùng giá trị hợp lệ.
} catch (IllegalArgumentException exception) {
    // Thông báo mã SKU không đúng hợp đồng.
}
```

Đoạn trên giả định `rawSku` không phải `null`; nếu `null` cũng là đầu vào dự kiến từ UI, cần xử lý nhánh ấy hoặc thống nhất loại ngoại lệ. Không nên gộp mọi `RuntimeException` vào “mã SKU không hợp lệ”, vì điều đó che giấu lỗi lập trình và lỗi hạ tầng.

**Hướng B — factory trả kết quả như dữ liệu:**

```java
sealed interface SkuCreation
    permits SkuCreation.Valid, SkuCreation.Invalid {

    record Valid(ProductSku value) implements SkuCreation {}
    record Invalid(String message) implements SkuCreation {}
}

class ProductSkuFactory {
    static SkuCreation create(String raw) {
        if (raw == null) {
            return new SkuCreation.Invalid("SKU is required");
        }

        try {
            return new SkuCreation.Valid(new ProductSku(raw));
        } catch (IllegalArgumentException exception) {
            return new SkuCreation.Invalid(
                "SKU must contain 3-12 letters or digits"
            );
        }
    }
}
```

Người gọi xử lý tường minh:

```java
SkuCreation created = ProductSkuFactory.create(" book001 ");

if (created instanceof SkuCreation.Valid success) {
    System.out.println(success.value().value()); // BOOK001
} else if (created instanceof SkuCreation.Invalid failure) {
    System.out.println(failure.message());
}
```

Ở ví dụ B:

1. Constructor `ProductSku` vẫn bảo vệ bất biến; **không có đường tạo value object sai** chỉ vì dùng factory.
2. Factory chuyển một lỗi tạo mã hợp lệ theo miền thành **một biến thể dữ liệu**, giúp code giao diện không cần dùng ngoại lệ cho đường kiểm tra thông thường.
3. Factory chỉ bắt `IllegalArgumentException` đúng với hợp đồng validation; nó không nuốt mọi lỗi.
4. Có thể dùng nhiều mã lỗi có kiểu thay vì chuỗi `message` nếu UI cần đa ngôn ngữ hoặc muốn phân biệt trường hợp “quá dài” và “ký tự cấm”.

**Tách trách nhiệm:** một factory có thể kiểm tra định dạng sơ bộ để trả lỗi thân thiện, nhưng constructor phải là **hàng rào cuối cùng** giữ invariant đối với mọi đường tạo công khai. Với kiểu phức tạp, nhiều lỗi đầu vào độc lập có thể được tích lũy bằng một mô hình `Validation` thay vì fail-fast; điều đó thuộc **chính sách kiểm tra dữ liệu đầu vào**, không buộc constructor phải trả nhiều lỗi cùng lúc.

## 12. Dữ liệu thô, DTO và value object không nên bị trộn

Một API thường nhận JSON, CSV, form hoặc message. Lớp bên ngoài có trách nhiệm **giải mã và kiểm tra cấu trúc dữ liệu thô** trước khi tạo domain value:

```text
HTTP JSON / CSV / Message
          |
          v
Parse + schema validation     <-- dữ liệu chưa tin cậy
          |
          v
DTO có kiểu rõ ràng
          |
          v
Tạo ProductSku/Quantity/...   <-- domain invariants
          |
          v
Use case nhận value objects
          |
          v
Pure decision + I/O có kiểm soát
```

Ví dụ DTO đơn giản:

```java
record OrderLineRequest(String sku, Integer quantity) {}
```

Trong DTO, `quantity` là `Integer` nên có thể là `null`; điều đó phản ánh dữ liệu đầu vào **có thể thiếu**. Còn `Quantity` trong domain sử dụng `int` dương và không chấp nhận trạng thái thiếu. Lớp chuyển đổi quyết định:

```java
import java.util.Objects;

record OrderLineValues(ProductSku sku, Quantity quantity) {
    OrderLineValues {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
    }
}

class RequestMapper {
    static OrderLineValues toDomain(OrderLineRequest request) {
        if (request == null) {
            throw new IllegalArgumentException("Request is required");
        }
        if (request.sku() == null) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (request.quantity() == null) {
            throw new IllegalArgumentException("Quantity is required");
        }

        return new OrderLineValues(
            new ProductSku(request.sku()),
            new Quantity(request.quantity())
        );
    }
}
```

`OrderLineValues` cũng kiểm tra `null` trong constructor, vì nó có thể được tạo từ những nơi khác ngoài `RequestMapper`. Lớp chuyển đổi chỉ chịu trách nhiệm phân biệt dữ liệu thô bị thiếu trước khi gọi constructor; các value object vẫn bảo vệ bất biến của chính chúng. Không nên trông chờ mọi caller đều sử dụng đúng một mapper để giữ hợp đồng của các kiểu có API tạo công khai.

### Không ép dữ liệu thành domain bằng cast

```java
// Sai ý định nếu source là JSON hoặc dữ liệu chưa được xác thực:
// Quantity quantity = (Quantity) rawJsonValue;
```

Một phép cast chỉ kiểm tra/khẳng định kiểu tham chiếu tại runtime; nó không biến `-2` thành `Quantity`. Hãy dùng parser/decoder rồi gọi constructor hoặc factory để dữ liệu thực sự được kiểm tra.

### Các công cụ Bean Validation có thay constructor được không?

Annotation như `@NotNull`, `@Positive`, `@Valid` trong hệ sinh thái Jakarta Bean Validation hữu ích khi framework **thực thi quá trình validation** ở ranh giới phù hợp. Nhưng **việc đặt annotation lên field/record component tự nó không có nghĩa mọi lệnh `new` thủ công đều bị chặn**.

Nếu thiết kế yêu cầu bất biến **mọi lúc**, constructor/factory phải tự thực thi hoặc được bảo đảm qua cơ chế tạo đối tượng bắt buộc của ứng dụng. Framework validation thường đóng vai trò bổ sung để báo lỗi đầu vào đẹp hơn, không phải lời hứa thay thế invariant của domain.

## 13. Không đặt I/O, thời gian và chính sách trạng thái vào constructor

Ví dụ phản mẫu:

```java
class Coupon {
    Coupon(String code) {
        // Không nên:
        // - gọi database để kiểm tra code đã dùng chưa;
        // - gọi HTTP để xác định quyền truy cập;
        // - gọi LocalDate.now() để quyết định tính hợp lệ động;
        // - ghi log hoặc tạo đơn hàng ngay trong constructor.
    }
}
```

Những thao tác ấy tạo ra vấn đề:

- Constructor khó kiểm thử vì phụ thuộc đồng hồ, mạng hoặc dịch vụ ngoài.
- Khởi tạo một **giá trị** có thể vô tình gây tác dụng phụ.
- Điều kiện như “còn hạn” có thể thay đổi sau khi đối tượng được tạo, nên việc constructor kiểm tra **một lần** không thể bảo đảm kết quả vĩnh viễn.
- Truy vấn “còn hàng” hoặc “mã chưa được dùng” có thể có race condition giữa lúc đọc và lúc ghi.

Mô hình tốt hơn là để **value object biểu diễn dữ liệu tự thân**, còn một hàm nghiệp vụ kiểm tra điều kiện theo thời điểm hoặc snapshot do lớp ngoài cung cấp:

```java
import java.time.LocalDate;
import java.util.Objects;

record CouponPeriod(DateRange validity) {
    CouponPeriod {
        Objects.requireNonNull(validity, "validity");
    }

    boolean isValidOn(LocalDate today) {
        return validity.contains(today);
    }
}
```

`isValidOn` là **pure function** vì ngày `today` được truyền tường minh. Nếu dùng `LocalDate.now()` bên trong, kết quả sẽ phụ thuộc thời gian thực thi không hiện trong chữ ký. Lớp điều phối đọc đồng hồ một lần và truyền `today` cho quyết định; với hệ thống phân tán hoặc kiểm tra thời hạn nhạy cảm, còn phải xác định timezone và thời điểm tham chiếu bằng chính sách nhất quán.

Một **bất biến constructor** không thay thế kiểm tra **giao dịch**. Ví dụ `Quantity(3)` hợp lệ theo kiểu, nhưng đặt 3 vé khi còn 2 vé vẫn phải bị từ chối ở ca sử dụng và cơ chế ghi nguyên tử.

## 14. Thay đổi value object bằng cách tạo giá trị mới

Khi dữ liệu được thiết kế bất biến, hành vi “sửa” nên là một phép biến đổi **trả về đối tượng mới**:

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }

    Quantity increasedBy(int additional) {
        if (additional < 0) {
            throw new IllegalArgumentException(
                "additional must not be negative"
            );
        }
        return new Quantity(Math.addExact(value, additional));
    }
}
```

```java
Quantity first = new Quantity(2);
Quantity second = first.increasedBy(3);

System.out.println(first.value());  // 2
System.out.println(second.value()); // 5
```

`increasedBy` không sửa `first`; mọi kết quả lại qua constructor nên bất biến `value > 0` được giữ. Tràn số được báo rõ thay vì trả một số âm.

Với record nhiều thành phần, có thể viết **with-method**:

```java
import java.util.Objects;

record CartLine(ProductSku sku, Quantity quantity) {
    CartLine {
        Objects.requireNonNull(sku, "sku");
        Objects.requireNonNull(quantity, "quantity");
    }

    CartLine withQuantity(Quantity newQuantity) {
        return new CartLine(sku, newQuantity);
    }
}
```

Điều này hữu ích trong **functional core**: hàm nhận giá trị cũ, trả giá trị mới, không sửa đối tượng cũ. Nhưng không nên dùng sao chép mọi giá trị lớn một cách máy móc; cần đánh giá kích thước dữ liệu, quyền sở hữu tham chiếu và cấu trúc dữ liệu bất biến phù hợp.

### Bất biến kiểu khác bất biến giao dịch

Nếu `CartLine` thay đổi số lượng thì tổng tiền đơn hàng cũng phải được tính lại, đó có thể là **quy tắc của aggregate hoặc use case**, không phải luôn là trách nhiệm của `CartLine`. Thiết kế phải phân biệt **bất biến cục bộ** (“quantity dương”) và **bất biến liên đối tượng** (“tổng đơn hàng khớp các dòng hàng trong giao dịch hiện tại”).

## 15. Serialization, ORM và những đường khôi phục đối tượng

Constructor validation chỉ có ích nếu những đường tạo/khôi phục đối tượng thực tế **không đi vòng qua bất biến**.

Trong Java hiện đại, cần xem xét các tình huống:

- **JSON → record:** một mapper có thể dùng canonical constructor của record, nhưng cách gọi, thiết lập mặc định, chuyển đổi kiểu và xử lý lỗi phụ thuộc thư viện/cấu hình. Không nên giả định mọi mapper đều bảo toàn invariant chỉ vì domain dùng record.
- **ORM/entity hydration:** framework ORM thường có yêu cầu về constructor, proxy và lifecycle riêng; entity mutable do ORM quản lý có thể không thích hợp làm value object bất biến trực tiếp. Có thể dùng domain value object riêng và mapper/adapter ở ranh giới persistence.
- **Java serialization hoặc framework đặc biệt:** cần kiểm tra cơ chế khôi phục và thời điểm invariant được áp dụng; với dữ liệu không tin cậy, luôn xem đó là một ranh giới cần xác thực.
- **Reflection:** code có đặc quyền có thể thực hiện những thao tác khác API khởi tạo thông thường. Constructor không phải một biên bảo mật tuyệt đối.

Nguyên tắc kiểm tra:

```text
Nguồn dữ liệu ngoài
        |
        v
Adapter/decoder
        |
        v
Constructor/factory có kiểm tra bất biến
        |
        v
Domain chỉ nhận giá trị hợp lệ
```

Với hệ thống có dữ liệu lịch sử sai hoặc đang di chuyển schema, cần chiến lược **migration/repair** có kiểm soát, chứ không âm thầm cho value object mang trạng thái sai để “tạm chạy cho được”. Khi không thể khôi phục dữ liệu hợp lệ, báo lỗi có đủ thông tin nội bộ để sửa và không đưa giá trị lỗi vào luồng nghiệp vụ như một giá trị thành công.

## 16. Kiểm thử constructor: kiểm tra cả những gì bị từ chối

Một constructor validation tốt nên có test cho **những giá trị hợp lệ, giá trị biên và mọi dạng đầu vào sai**.

Ví dụ helper kiểm thử không phụ thuộc framework:

```java
class ConstructorChecks {
    static void expectIllegalArgument(Runnable action) {
        try {
            action.run();
            throw new AssertionError(
                "Expected IllegalArgumentException"
            );
        } catch (IllegalArgumentException expected) {
            // Đúng kênh lỗi mong đợi.
        }
    }

    static void checkQuantity() {
        Quantity one = new Quantity(1);
        if (one.value() != 1) {
            throw new AssertionError("Incorrect quantity");
        }

        expectIllegalArgument(() -> new Quantity(0));
        expectIllegalArgument(() -> new Quantity(-1));
    }
}
```

Đây là ví dụ cho phép kiểm tra nhanh; trong dự án thật, nên dùng test framework như JUnit và assertion được tổ chức theo test case. `expectIllegalArgument` chỉ được dùng cho những constructor có hợp đồng ném `IllegalArgumentException`; với `Objects.requireNonNull` có thể cần kiểm tra `NullPointerException` riêng.

### 16.1. Ma trận test cho ba value object

| Kiểu | Đầu vào | Kết quả mong đợi |
| --- | --- | --- |
| `Quantity` | `1` | Thành công |
| `Quantity` | `0`, `-1` | `IllegalArgumentException` |
| `ProductSku` | `" book001 "` | Thành công; lưu `"BOOK001"` |
| `ProductSku` | `null` | `NullPointerException` theo hợp đồng ví dụ |
| `ProductSku` | `"ab"`, `"bad-code"` | `IllegalArgumentException` |
| `DateRange` | `start == end` | Thành công theo quy tắc ví dụ |
| `DateRange` | `start.isAfter(end)` | `IllegalArgumentException` |
| `DateRange` | Một ngày là `null` | `NullPointerException` |
| `UnitPrice` | `"12.5"` | Thành công; scale chuẩn thành `12.50` |
| `UnitPrice` | `"-0.01"` | `IllegalArgumentException` |
| `UnitPrice` | `"12.345"` | `ArithmeticException` từ `UNNECESSARY` |

### 16.2. Test tính bằng nhau sau chuẩn hóa

```java
ProductSku a = new ProductSku(" book001 ");
ProductSku b = new ProductSku("BOOK001");

if (!a.equals(b) || a.hashCode() != b.hashCode()) {
    throw new AssertionError(
        "Equivalent SKU values must compare equally"
    );
}
```

Khi value object có quy tắc bình thường hóa, **`equals` và `hashCode` phải phản ánh cách chuẩn hóa đã chọn**. Điều này đặc biệt quan trọng nếu dùng value object làm khóa trong `HashMap` hoặc phần tử trong `HashSet`.

### 16.3. Test defensive copy bằng hai hướng sửa

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("An"));
Team team = new Team(source);

source.add("Bình");
if (!team.members().equals(List.of("An"))) {
    throw new AssertionError(
        "Source mutation changed value object"
    );
}

try {
    team.members().add("Chi");
    throw new AssertionError("Expected unmodifiable list");
} catch (UnsupportedOperationException expected) {
    // Danh sách không cho sửa từ accessor.
}
```

Kiểm thử này chỉ chứng minh danh sách `String` được bảo vệ theo hợp đồng; nếu thành phần là object mutable thì cần test riêng việc thay đổi object bên trong, như phần 8.1 đã phân tích.

### 16.4. Property-based testing

Bên cạnh các giá trị ví dụ, có thể kiểm tra những thuộc tính:

1. Mọi `Quantity` được tạo thành công đều có `value() > 0`.
2. Mọi `ProductSku` được tạo thành công đều khớp regex `[A-Z0-9]{3,12}`.
3. Với mọi `DateRange` được tạo thành công, `!start().isAfter(end())`.
4. `new ProductSku(sku.value()).equals(sku)` với `sku` đã hợp lệ.
5. Tạo `Team` từ danh sách hợp lệ không để mutation ở danh sách nguồn làm thay đổi nội dung của `Team`.

Property-based testing có thể tìm các tình huống biên mà ví dụ thủ công chưa nghĩ tới, nhưng vẫn phải dựa trên **định nghĩa invariant đúng**; nó không tự chứng minh các quy tắc nghiệp vụ đang được đặt ở lớp phù hợp.

## 17. Những lỗi thiết kế thường gặp

| Ngộ nhận hoặc phản mẫu | Cách hiểu và xử lý đúng |
| --- | --- |
| “`record` tự cấm `null` và số âm.” | Record tự sinh cấu trúc, không biết bất biến miền; cần constructor kiểm tra. |
| “`final` khiến mọi đối tượng con bất biến.” | `final` cố định biến/trường tham chiếu; nội dung đối tượng được tham chiếu vẫn có thể mutable. |
| “Một lần validation ở controller là đủ.” | Có thể còn đường tạo từ test, batch, worker, mapper hoặc service; value object cần tự bảo vệ invariant. |
| “Mọi lỗi đầu vào nên âm thầm đổi thành giá trị mặc định.” | Chỉ chuẩn hóa khi không đổi nghĩa; đầu vào trái hợp đồng phải bị từ chối rõ ràng. |
| “Constructor nên truy cập database để kiểm tra mã duy nhất.” | Tính duy nhất phụ thuộc trạng thái chia sẻ; cần constraint/giao dịch hoặc use case, không thuộc invariant thuần của value object. |
| “`List.copyOf` làm immutable cả phần tử bên trong.” | Chỉ tạo danh sách không cho sửa qua API; phần tử mutable vẫn được chia sẻ tham chiếu. |
| “Record chứa mảng tự so sánh từng phần tử.” | Mảng dùng equality theo tham chiếu; cần value class với `Arrays.equals/hashCode` hoặc mô hình dữ liệu khác. |
| “Dùng `double` cho tiền thì giá trị luôn chính xác.” | Decimal tài chính cần cách biểu diễn/đơn vị và chính sách làm tròn phù hợp. |
| “`BigDecimal.equals` chỉ xem giá trị toán học.” | Nó xét scale; cần chuẩn hóa nhất quán nếu muốn `12.5` tương đương `12.50`. |
| “`Quantity` hợp lệ thì phép cộng hai Quantity luôn hợp lệ.” | Có thể tràn số; phép toán tạo giá trị mới vẫn phải kiểm tra. |
| “Factory trả lỗi có kiểu thì constructor được phép bỏ validation.” | Constructor là hàng rào giữ invariant cho mọi đường tạo được mở ra; factory chỉ cải thiện kênh lỗi. |
| “Một value object hợp lệ chứng minh giao dịch có thể commit.” | Hàng tồn, quyền, hạn dùng và các trạng thái khác cần kiểm tra tại ca sử dụng/giao dịch. |
| “Đặt annotation là mọi đường `new` tự chạy validation.” | Chỉ đúng nếu có cơ chế thực thi validation thích hợp; constructor thủ công không mặc nhiên gọi Bean Validation. |
| “Bất biến bắt buộc dùng vô số class.” | Chỉ tạo value object khi bất biến/đơn vị/hành vi miền đem lại lợi ích rõ ràng. |

## 18. Bài tập thực hành

### Bài 1 — viết bất biến cho số lượng

Cho:

```java
record Quantity(int value) {}
```

Yêu cầu: số lượng phải dương. Hãy sửa record để `new Quantity(0)` và `new Quantity(-2)` bị từ chối.

**Đáp án gợi ý:**

```java
record Quantity(int value) {
    Quantity {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
    }
}
```

### Bài 2 — tìm lỗi trong record có danh sách

```java
record Tags(List<String> values) {
    Tags {
        if (values.isEmpty()) {
            throw new IllegalArgumentException("Empty tags");
        }
    }
}
```

**Câu hỏi:** Có thể tạo record bằng `null` không? Có thể sửa danh sách gốc sau khi tạo record không? Hãy đề xuất thay đổi.

**Đáp án:** `null` làm việc gọi `values.isEmpty()` ném `NullPointerException` ngoài ý muốn rõ ràng; nên kiểm tra `Objects.requireNonNull(values, "values")`. Danh sách gốc mutable vẫn được chia sẻ tham chiếu; nên chuẩn hóa bằng `values = List.copyOf(values)` trong compact constructor. Với danh sách chứa phần tử mutable còn phải xét bất biến sâu.

### Bài 3 — chuẩn hóa có làm thay đổi ý nghĩa?

```java
record ProductSku(String value) {
    ProductSku {
        value = value.strip().toUpperCase();
    }
}
```

**Câu hỏi:** Đoạn code thiếu những gì?

**Đáp án:** thiếu kiểm tra `null` trước `strip()`, thiếu kiểm tra định dạng/độ dài theo hợp đồng, phụ thuộc locale mặc định của `toUpperCase()`, và quan trọng nhất là chưa xác nhận rằng mã SKU được phép coi chữ hoa và chữ thường tương đương. Dùng `Locale.ROOT` chỉ khi quy tắc mã cho phép.

### Bài 4 — kiểm tra quan hệ nhiều trường

Hãy viết `DateRange(LocalDate start, LocalDate end)` cho phép hai ngày bằng nhau nhưng không cho `start > end`.

**Đáp án:** dùng compact constructor, kiểm tra `start` và `end` khác `null`, rồi `if (start.isAfter(end)) throw new IllegalArgumentException(...)`. Phép kiểm tra dựa hoàn toàn trên tham số nên có thể thuần khiết và dễ test.

### Bài 5 — record có mảng và equality

```java
record Digest(byte[] bytes) {}
```

Hai instance được tạo từ hai mảng khác tham chiếu nhưng cùng nội dung có được record mặc định coi là bằng nhau không? Tại sao?

**Đáp án:** không. Mảng dùng `equals` theo tham chiếu, record mặc định dùng equality của các thành phần. Ngoài ra mảng có thể bị sửa sau khi tạo record hoặc qua accessor. Có thể chuyển sang lớp `final` dùng clone lúc nhận/trả, `Arrays.equals` và `Arrays.hashCode` như ví dụ `ImmutableBytes`.

### Bài 6 — lỗi đầu vào và lỗi hệ thống

Một controller nhận số lượng dưới dạng chuỗi `"abc"`, rồi gọi `new Quantity(Integer.parseInt(raw))`. Nếu `parseInt` thất bại, đó là lỗi gì? Có nên bắt mọi `RuntimeException` rồi trả “không có số lượng” không?

**Đáp án:** đây là lỗi parse dữ liệu đầu vào, cần phân loại và trả thông báo phù hợp. Không nên nuốt mọi ngoại lệ thành thiếu dữ liệu; các ngoại lệ khác có thể là bug hoặc lỗi hạ tầng. DTO/decoder có thể trả `Result<ParseError, Quantity>` nếu yêu cầu biểu diễn lỗi như dữ liệu.

### Bài 7 — bất biến dữ liệu và tính nhất quán giao dịch

`Quantity(3)` hợp lệ, nhưng kho chỉ còn 2 mặt hàng. Constructor `Quantity` có nên truy cập cơ sở dữ liệu để ngăn tạo giá trị này không?

**Đáp án:** không. “Số lượng dương” là bất biến của `Quantity`; “có đủ tồn kho để xuất 3” là điều kiện **thay đổi theo trạng thái**, cần ca sử dụng/transaction kiểm tra khi thực hiện. Ngay cả khi kiểm tra tồn kho từ trước, lúc commit vẫn phải bảo vệ tránh race condition.

### Bài 8 — BigDecimal và phép so sánh

Tại sao `new BigDecimal("12.5").equals(new BigDecimal("12.50"))` là `false`? Làm thế nào để `UnitPrice` coi chúng là cùng giá?

**Đáp án:** `BigDecimal.equals` phân biệt scale. Constructor có thể chuẩn hóa các giá trị hợp lệ sang cùng scale 2 bằng `setScale(2, RoundingMode.UNNECESSARY)`; nếu đầu vào đòi làm tròn, từ chối hoặc có chính sách làm tròn tường minh.

### Bài 9 — value object mới thay thế giá trị cũ

Hãy đề xuất phương thức `withQuantity(Quantity q)` cho `CartLine(ProductSku sku, Quantity quantity)`.

**Đáp án:** `return new CartLine(sku, q);`, với constructor `CartLine` kiểm tra mọi trường bắt buộc khác `null`. Đối tượng cũ không đổi; đối tượng mới được kiểm tra lại.

### Bài 10 — chọn vị trí kiểm tra

Phân loại các điều kiện sau: kiểm tra trong constructor value object, tại biên decode, hay trong ca sử dụng/giao dịch?

1. Mã SKU chỉ gồm chữ và số theo quy tắc.
2. JSON không có trường `quantity` bắt buộc.
3. Người dùng không có quyền thanh toán cho đơn hàng.
4. `DateRange` có ngày kết thúc trước ngày bắt đầu.
5. Một coupon đã được dùng bởi người khác trong lúc thanh toán.
6. Giá `BigDecimal` cần đúng scale theo loại tiền được mô hình hóa.

**Đáp án:** (1), (4), (6) phù hợp constructor của value object khi miền giá trị đã được xác định; (2) phù hợp lớp decode/input validation; (3), (5) cần use case, phân quyền và cơ chế giao dịch nhất quán. (6) còn cần quy tắc tiền tệ đúng miền, không nên áp dụng scale 2 cho mọi currency.

## 19. Checklist thiết kế constructor cho value object Java

1. **Xác định bất biến cụ thể:** đối tượng này phải luôn thỏa những điều kiện nào từ chính các thành phần của nó?
2. **Phân biệt lỗi loại nào:** dữ liệu sai kiểu, `null`, sai miền giá trị, hay lỗi trạng thái bên ngoài?
3. **Chọn cấu trúc:** `record` gọn cho dữ liệu chủ yếu bất biến, lớp `final` linh hoạt hơn khi cần kiểm soát constructor, cache hoặc defensive copy nâng cao.
4. **Kiểm tra `null` trước khi truy cập thuộc tính:** đừng để một `NullPointerException` khó hiểu xuất hiện vì quên hợp đồng đầu vào.
5. **Chuẩn hóa có chủ đích:** `strip`, uppercase, scale hay sắp xếp dữ liệu chỉ khi miền coi các dạng đó là tương đương.
6. **Kiểm tra sau chuẩn hóa:** bảo đảm các thành phần cuối cùng được lưu thực sự thỏa invariant.
7. **Kiểm tra nhiều trường cùng nhau:** quan hệ `start <= end` hoặc cùng đơn vị cần được xác minh trên toàn bộ giá trị.
8. **Bảo vệ tham chiếu mutable:** danh sách cần defensive copy, mảng cần copy lúc nhận/trả, phần tử mutable cần chiến lược sâu hơn.
9. **Định nghĩa equality phù hợp miền:** record dùng equality của các thành phần; chú ý `BigDecimal.scale`, mảng và giá trị đã chuẩn hóa.
10. **Không thực hiện I/O trong constructor:** đọc database/clock/network ở lớp điều phối và truyền dữ kiện đến hàm quyết định khi cần.
11. **Không nuốt lỗi:** constructor ném ngoại lệ có hợp đồng, hoặc factory chuyển lỗi dự kiến thành `Result`/`Either` có kiểu.
12. **Mọi đường tạo phải giữ invariant:** kiểm tra ORM, mapper, serialization và những adapter phục hồi dữ liệu.
13. **Phép biến đổi tạo instance mới:** không thêm setter làm lộ trạng thái sai; dùng constructor để kiểm tra lại sau mỗi thay đổi.
14. **Đừng nhầm hợp lệ với có thể commit:** kiểm soát tồn kho, phân quyền, uniqueness và race condition ở ca sử dụng/giao dịch.
15. **Kiểm thử biên và bất biến:** giá trị thấp nhất/cao nhất, `null`, rỗng, scale, tràn số, mutation nguồn, equality/hashCode và cả những trạng thái không được phép tạo.

**Kết luận:** kiểm tra điều kiện hợp lệ trong constructor giúp **đối tượng giá trị trở thành một lời cam kết có ý nghĩa**: khi mã đã nhận được `Quantity`, `ProductSku` hay `DateRange` qua đường tạo hợp lệ, nó có thể dựa trên những bất biến đã được kiểm tra thay vì lặp lại các phép `if` ở mọi tầng. Kết hợp constructor validation với **dữ liệu bất biến, defensive copy, lỗi tường minh và hàm biến đổi thuần khiết** giúp phần lõi Java dễ suy luận hơn. Nhưng những điều kiện phụ thuộc môi trường, thời điểm và trạng thái chia sẻ vẫn phải được bảo vệ ở đúng ranh giới ca sử dụng và hạ tầng; không có constructor nào thay thế được giao dịch nguyên tử hay chính sách nghiệp vụ.
