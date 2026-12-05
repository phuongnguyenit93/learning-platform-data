# Phân biệt `name()`, `toString()` và `ordinal()` trong Java enum

## 1. Vì sao cần phân biệt ba phương thức?

`enum` được giới thiệu trong Java 5 và vẫn là cách biểu diễn an toàn kiểu cho một tập giá trị hữu hạn trong Java hiện đại. Mỗi hằng enum là một đối tượng thuộc kiểu enum đó; ngoài khả năng dùng với `switch`, `EnumSet` và `EnumMap`, mỗi hằng còn kế thừa các phương thức từ `java.lang.Enum`.

Ba phương thức thường bị nhầm lẫn nhất là:

| Phương thức | Trả về | Ý nghĩa | Có thể tùy biến? | Có phù hợp làm dữ liệu bền vững? |
| --- | --- | --- | --- | --- |
| `name()` | `String` | Tên hằng **đúng như khai báo** trong mã nguồn. | Không; phương thức `final`. | Có thể dùng cho hợp đồng kiểm soát chặt chẽ, nhưng đổi tên hằng sẽ phá dữ liệu/hợp đồng cũ. |
| `toString()` | `String` | Biểu diễn dạng văn bản; mặc định giống `name()`, có thể ghi đè. | Có; phương thức **không** `final`. | Không nên dùng làm mã lưu trữ hoặc định danh API vì có thể thay đổi theo cách hiển thị. |
| `ordinal()` | `int` | Vị trí hằng trong thứ tự khai báo, bắt đầu từ **0**. | Không; phương thức `final`. | Không. Thêm, xóa hoặc sắp xếp lại hằng làm thay đổi chỉ số. |

**Nguyên tắc:** `name()` là tên kỹ thuật của hằng, `toString()` là chuỗi biểu diễn, còn `ordinal()` là vị trí khai báo. Không có phương thức nào tự động tạo ra một **mã nghiệp vụ ổn định qua các lần sửa enum**.

## 2. `name()`: lấy đúng tên hằng trong mã nguồn

Xét enum đơn giản:

```java
enum PaymentStatus {
    PENDING,
    PAID,
    REFUNDED
}

public class NameDemo {
    public static void main(String[] args) {
        PaymentStatus status = PaymentStatus.PAID;

        System.out.println(status.name());     // PAID
        System.out.println(status.toString()); // PAID (chưa ghi đè)
        System.out.println(status.ordinal());  // 1
    }
}
```

`name()` luôn trả về định danh `PAID` của hằng trong định nghĩa enum, bất kể enum có ghi đè `toString()` hay không. Bởi vì `name()` là `final`, không thể thay nó bằng một bản dịch hoặc một chuỗi khác.

### `valueOf()` đọc **tên hằng**, không đọc chuỗi hiển thị

Java tự cung cấp phương thức tĩnh `valueOf(String)` cho mỗi kiểu enum:

```java
PaymentStatus a = PaymentStatus.valueOf("PAID");
System.out.println(a == PaymentStatus.PAID); // true

// PaymentStatus.valueOf("Paid"); // IllegalArgumentException
// PaymentStatus.valueOf("paid"); // IllegalArgumentException
```

`valueOf()` phân biệt chữ hoa/chữ thường, yêu cầu tên khớp chính xác với tên hằng. Chuỗi không hợp lệ làm phát sinh `IllegalArgumentException`; truyền `null` làm phát sinh `NullPointerException`. Nếu đầu vào đến từ người dùng hay hệ thống bên ngoài, cần xác định rõ quy tắc kiểm tra và xử lý lỗi trước khi chuyển đổi.

**Hệ quả thiết kế:** dùng `name()` để lưu trạng thái dưới dạng `PAID` là lựa chọn tốt hơn `ordinal()` khi tên hằng được xem là phần của hợp đồng ổn định. Tuy nhiên, nếu đổi `PAID` thành `SETTLED` thì dữ liệu `PAID` đã lưu không còn được `valueOf()` nhận ra. Khi tên trong mã nguồn có thể đổi, nên định nghĩa mã riêng cho dữ liệu trao đổi.

## 3. `toString()`: biểu diễn dành cho người đọc

Mặc định `Enum.toString()` trả về cùng chuỗi với `name()`. Điểm khác biệt là **enum có thể ghi đè `toString()`** để cung cấp nội dung dễ hiểu.

```java
enum OrderStatus {
    NEW("N", "Mới tạo"),
    PAID("P", "Đã thanh toán"),
    SHIPPED("S", "Đang giao");

    private final String code;
    private final String label;

    OrderStatus(String code, String label) {
        this.code = code;
        this.label = label;
    }

    public String getCode() {
        return code;
    }

    public String getLabel() {
        return label;
    }

    @Override
    public String toString() {
        return label;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Giả sử chạy đoạn sau:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());      // PAID
System.out.println(status.toString());  // Đã thanh toán
System.out.println(status.ordinal());   // 1
System.out.println(status.getCode());   // P

System.out.println(OrderStatus.valueOf("PAID")); // Đã thanh toán
System.out.println(OrderStatus.fromCode("P"));   // Đã thanh toán
```

Hai dòng cuối đều in `Đã thanh toán` vì `println(Object)` gọi `toString()`. Điều đó **không** có nghĩa `valueOf("Đã thanh toán")` hoặc `valueOf("P")` hợp lệ: cả hai đều ném `IllegalArgumentException` trong ví dụ này. `valueOf("PAID")` tìm theo **tên hằng**; `fromCode("P")` là quy tắc chuyển đổi **do chúng ta tự định nghĩa**.

Ở ví dụ trên, mã `N`/`P`/`S` là định danh nghiệp vụ; tên `NEW`/`PAID`/`SHIPPED` dành cho mã nguồn; nhãn tiếng Việt phục vụ hiển thị. Việc tách ba khái niệm giúp sửa tên biến hoặc đổi giao diện mà không buộc phải thay dữ liệu đã lưu.

### Khi nào nên ghi đè `toString()`?

- Khi cần một chuỗi ngắn, dễ đọc cho log thông thường hoặc giao diện đơn ngữ.
- Khi thông tin hiển thị thuộc về enum và không cần phụ thuộc vào ngữ cảnh người dùng.

Tuy nhiên, `toString()` **không nên đóng vai trò hợp đồng trao đổi dữ liệu**: chỉnh sửa chính tả, thay đổi ngôn ngữ hoặc đổi định dạng trình bày sẽ vô tình đổi chuỗi trả về. Với ứng dụng đa ngôn ngữ, nên dùng `name()` hoặc mã riêng để tra cứu nội dung trong `ResourceBundle`/tầng giao diện theo `Locale`, thay vì cố định nhãn của một ngôn ngữ vào `toString()`.

Ngoài ra, `System.out.println(status)`, nối chuỗi với `status`, và nhiều trường hợp định dạng `%s` cũng sử dụng `toString()`. Nếu cần tên hằng chính xác trong log, metric hoặc nhãn kỹ thuật, hãy gọi `status.name()` một cách tường minh.

## 4. `ordinal()`: chỉ là thứ tự khai báo

`ordinal()` trả về `0`, `1`, `2`, ... theo vị trí của hằng được khai báo:

```java
enum Priority {
    LOW,    // ordinal() = 0
    MEDIUM, // ordinal() = 1
    HIGH    // ordinal() = 2
}
```

Nếu sau này thêm `URGENT` vào trước `HIGH`, `HIGH.ordinal()` sẽ trở thành `3`. Tên `HIGH` vẫn là `HIGH`, nhưng con số không còn giữ nguyên. Đây là lý do không lưu `ordinal()` vào cơ sở dữ liệu, JSON, cấu hình, sự kiện hay giao thức mạng.

Ví dụ **không an toàn**:

```java
int storedValue = Priority.HIGH.ordinal(); // 2

// Một phiên bản sau đó thay đổi thứ tự khai báo:
// enum Priority { LOW, MEDIUM, URGENT, HIGH }
// Priority.values()[storedValue] nay là URGENT, không còn là HIGH.
```

Vấn đề cũng xảy ra khi xóa hoặc sắp xếp lại các hằng. Không được dùng `values()[storedNumber]` như một định dạng giải mã bền vững, kể cả khi giá trị hiện tại đang đúng.

`ordinal()` chủ yếu phục vụ các cấu trúc dữ liệu chuyên biệt và cơ chế nội bộ dựa trên thứ tự của enum. Khi cần tập hợp hoặc bản đồ theo enum, dùng thẳng **`EnumSet`** và **`EnumMap`** thay vì tự lấy `ordinal()` để lập chỉ số:

```java
import java.util.EnumMap;
import java.util.EnumSet;

EnumSet<Priority> important = EnumSet.of(Priority.HIGH);

EnumMap<Priority, String> descriptions =
        new EnumMap<>(Priority.class);
descriptions.put(Priority.HIGH, "Ưu tiên cao");
```

Hai cấu trúc trên nhận **hằng enum có kiểu rõ ràng** làm phần tử/khóa, thay cho việc mã ứng dụng phải tự duy trì vị trí số nguyên.

### Thứ tự hiển thị hoặc mức ưu tiên nên được mô hình hóa rõ

Thứ tự khai báo là ổn định trong một phiên bản enum nhưng dễ bị thay đổi khi chỉnh sửa mã nguồn. Nếu nghiệp vụ yêu cầu thứ bậc độc lập với việc sắp xếp tệp nguồn, hãy thêm trường riêng:

```java
enum Severity {
    CRITICAL(100),
    LOW(10),
    HIGH(50);

    private final int rank;

    Severity(int rank) {
        this.rank = rank;
    }

    public int getRank() {
        return rank;
    }
}
```

`Severity.CRITICAL.ordinal()` là `0`, nhưng mức quan trọng nghiệp vụ của nó được biểu diễn bằng `getRank() == 100`. Việc sắp xếp theo `rank` hay `ordinal` phải là lựa chọn có chủ đích, không phải hệ quả ngẫu nhiên của thứ tự liệt kê.

## 5. Chọn cách biểu diễn theo từng nhu cầu

| Nhu cầu | Cách chọn | Lý do |
| --- | --- | --- |
| So sánh hai trạng thái enum | `a == b` | Mỗi hằng là một đối tượng enum duy nhất trong kiểu; so sánh theo định danh hằng. |
| Ghi tên kỹ thuật của hằng vào log | `status.name()` | Nhận đúng tên khai báo, không phụ thuộc `toString()`. |
| Hiển thị ngắn cho người dùng | `status.toString()` hoặc `getLabel()` | Có thể tùy chỉnh định dạng; đa ngôn ngữ nên tra nhãn qua tài nguyên giao diện. |
| Chuyển chuỗi tên hằng thành enum | `OrderStatus.valueOf("PAID")` | Phù hợp khi hợp đồng dùng chính tên hằng, kiểm tra đúng chữ hoa/thường. |
| Lưu/đọc mã trạng thái qua API, DB, message | `getCode()` và `fromCode()` | Mã riêng có thể giữ nguyên ngay cả khi tên hằng hoặc nhãn hiển thị đổi. |
| Đọc vị trí của hằng trong khai báo | `ordinal()` | Chỉ có ý nghĩa trong phiên bản định nghĩa enum hiện tại. |
| Tạo tập/bản đồ keyed by enum | `EnumSet`/`EnumMap` | Không cần tự chuyển enum thành chỉ số. |

### Dùng enum với `switch`

`switch` trên enum dựa vào chính **hằng enum**, không dựa vào kết quả của `toString()`:

```java
OrderStatus status = OrderStatus.PAID;

switch (status) {
    case NEW:
        System.out.println("Chưa thanh toán");
        break;
    case PAID:
        System.out.println("Đã thanh toán");
        break;
    case SHIPPED:
        System.out.println("Đang vận chuyển");
        break;
}
```

Dù `OrderStatus.PAID.toString()` trả về `Đã thanh toán`, nhãn `case` vẫn là `PAID`. Ghi đè `toString()` cũng không ảnh hưởng đến việc so sánh hai hằng bằng `==`.

### Với JPA và JSON: xác định hợp đồng tuần tự hóa

Khi lưu enum qua ORM hoặc gửi JSON, kết quả có thể phụ thuộc cấu hình framework/serializer. Chẳng hạn với JPA, cách ánh xạ dùng **ordinal** rất dễ làm sai dữ liệu nếu thứ tự hằng thay đổi; ánh xạ theo **tên** tránh rủi ro vị trí nhưng vẫn bị ảnh hưởng khi đổi tên hằng. Nếu API hoặc database cần mã riêng lâu dài, xây dựng bộ chuyển đổi tường minh từ enum sang `code` và ngược lại. Không suy đoán rằng framework mặc định sẽ gọi `toString()` để lưu enum.

## 6. Những nhầm lẫn cần tránh trong code review

1. **“`name()` và `toString()` luôn giống nhau.”** Chúng chỉ giống nhau theo mặc định; `toString()` có thể được ghi đè.
2. **“`valueOf()` hiểu chuỗi in từ `toString()`.”** `valueOf()` tìm tên hằng chính xác. Chuỗi hiển thị không phải khóa tra cứu mặc định.
3. **“`ordinal()` là ID duy nhất ổn định.”** Nó chỉ là vị trí, đổi thứ tự khai báo có thể khiến ID cũ chỉ vào hằng khác.
4. **“`name()` đủ ổn định để không bao giờ cần mã riêng.”** `name()` ổn định trong một bản định nghĩa enum, nhưng đổi tên hằng sẽ thay giá trị trả về và phá dữ liệu/hợp đồng phụ thuộc tên cũ.
5. **“Ghi đè `toString()` làm thay đổi logic `switch`.”** `switch` dựa trên hằng enum, không dựa trên chuỗi biểu diễn.
6. **“Cần số thứ tự nên tự dùng `ordinal()` làm khóa của `Map`.”** Dùng trực tiếp hằng enum với `EnumMap`, hoặc một trường `rank`/`code` nếu đó là quy tắc nghiệp vụ thực sự.

## 7. Bài tập kiểm tra

**Câu 1.** Với `OrderStatus.PAID` trong ví dụ, ba biểu thức `name()`, `toString()`, `ordinal()` trả gì?

**Đáp án:** `"PAID"`, `"Đã thanh toán"`, `1`.

**Câu 2.** Sau khi thêm `VALIDATING` trước `PAID`, phương thức nào trong ba phương thức sẽ thay đổi ở hằng `PAID` nếu mã còn lại giữ nguyên?

**Đáp án:** `ordinal()` thay từ `1` thành `2`. `name()` vẫn là `PAID` và `toString()` vẫn trả nhãn `Đã thanh toán`.

**Câu 3.** API đang lưu trạng thái bằng `"P"` và cần cho phép đổi `PAID` thành tên hằng khác trong bản cập nhật. Chọn `valueOf()`, `ordinal()` hay cách nào?

**Đáp án:** Giữ mã nghiệp vụ `"P"` bằng `getCode()`/`fromCode()`, có kiểm soát giá trị chưa biết. `valueOf()` gắn với tên hằng, còn `ordinal()` phụ thuộc thứ tự.

**Câu 4.** Một lập trình viên thay `toString()` của `PAID` từ `Đã thanh toán` thành `Thanh toán hoàn tất`. Điều gì xảy ra với `OrderStatus.valueOf("PAID")`?

**Đáp án:** Vẫn trả về `OrderStatus.PAID`; chỉ biểu diễn văn bản do `toString()` cung cấp thay đổi.

## Ghi nhớ

- Dùng **`name()`** khi cần tên hằng đúng như khai báo; coi việc đổi tên là thay đổi hợp đồng nếu dữ liệu bên ngoài phụ thuộc vào nó.
- Dùng **`toString()`** cho cách biểu diễn có thể tùy chỉnh; không mặc định coi chuỗi này là khóa lưu trữ.
- Dùng **`ordinal()`** khi thực sự cần vị trí khai báo ở thời điểm chạy; tránh lưu, truyền qua mạng, hoặc dùng làm mã nghiệp vụ.
- Khi cần định danh ổn định qua các phiên bản, khai báo **`code` riêng**, cung cấp bộ chuyển đổi hai chiều và kiểm tra đầu vào không hợp lệ.

### Tài liệu tham khảo

- [Java SE API — `java.lang.Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html): hợp đồng chính thức của `name()`, `toString()`, `ordinal()` và `valueOf()`.
- [Java Language Specification — Enum Classes, §8.9](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9): cú pháp, hằng enum và hành vi của enum.
- [Java SE API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html) và [`EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html): cấu trúc dữ liệu thiết kế chuyên cho enum.
