# Tra cứu hằng bằng `values()` và `valueOf()`

## 1. Mục tiêu và bối cảnh

**`enum`** là kiểu dữ liệu biểu diễn một tập giá trị được xác định trước. Được giới thiệu từ Java 5, `enum` vẫn là lựa chọn thông dụng trong Java hiện đại cho trạng thái đơn hàng, quyền hạn, loại sự kiện, mức ưu tiên và các tập giá trị đóng. Mỗi hằng enum là một đối tượng có định danh riêng, không phải một chuỗi ký tự hoặc số nguyên tùy ý.

Khi làm việc với enum, hai thao tác nền tảng là:

- **Liệt kê:** `OrderStatus.values()` lấy tất cả hằng của `OrderStatus`.
- **Tra theo tên khai báo:** `OrderStatus.valueOf("PAID")` lấy hằng `OrderStatus.PAID`.

Bài học này giải thích hợp đồng của hai phương thức, phân biệt chúng với `name()`, `toString()` và `ordinal()`, sau đó áp dụng vào xử lý dữ liệu đầu vào, danh sách lựa chọn và các API generic. Tất cả quy tắc chính vẫn dùng được trên các JDK hiện nay.

Sau bài học, bạn có thể dự đoán kết quả và ngoại lệ khi gọi `values()`/`valueOf()`, tra cứu enum đúng cách từ đầu vào người dùng, và chọn cách lưu mã định danh phù hợp để tránh phụ thuộc vào tên enum khi tích hợp hệ thống.

## 2. Một enum mẫu và hai phương thức tự động có sẵn

`values()` và `valueOf(String)` là các phương thức `public static` được **trình biên dịch khai báo ngầm cho từng kiểu enum**; lập trình viên không cần tự viết và không được khai báo phương thức trùng chữ ký.

```java
enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    CANCELLED
}

public class EnumLookupDemo {
    public static void main(String[] args) {
        OrderStatus[] all = OrderStatus.values();
        System.out.println(all.length);               // 4
        System.out.println(all[0]);                    // NEW

        OrderStatus status = OrderStatus.valueOf("PAID");
        System.out.println(status == OrderStatus.PAID); // true
    }
}
```

Tệp `EnumLookupDemo.java` chứa hai kiểu như trên có thể được biên dịch bằng `javac EnumLookupDemo.java` và chạy với `java EnumLookupDemo`.

Một hằng enum được dùng lại như cùng một đối tượng mỗi khi ta tham chiếu đến nó; `valueOf("PAID")` không tạo đối tượng `OrderStatus` mới. Vì vậy so sánh bằng `==` là đúng và quen thuộc đối với enum:

```java
OrderStatus first = OrderStatus.PAID;
OrderStatus second = OrderStatus.valueOf("PAID");

System.out.println(first == second);      // true
System.out.println(first.equals(second)); // true
```

Dùng `==` cũng có ưu điểm là biểu thức `first == OrderStatus.PAID` không gây `NullPointerException` khi `first` là `null`.

## 3. `values()`: Liệt kê toàn bộ hằng của enum

### 3.1. Kiểu trả về và thứ tự

Đối với enum `E`, trình biên dịch cung cấp phương thức có dạng tương đương:

```java
public static E[] values();
```

`OrderStatus.values()` trả về `OrderStatus[]` với các phần tử theo **đúng thứ tự khai báo**:

| Vị trí mảng | Hằng | `name()` |
| --- | --- | --- |
| `0` | `OrderStatus.NEW` | `"NEW"` |
| `1` | `OrderStatus.PAID` | `"PAID"` |
| `2` | `OrderStatus.SHIPPED` | `"SHIPPED"` |
| `3` | `OrderStatus.CANCELLED` | `"CANCELLED"` |

Cách duyệt thông dụng là vòng lặp `for-each` (cũng được giới thiệu trong Java 5):

```java
for (OrderStatus status : OrderStatus.values()) {
    System.out.println(status.name());
}
```

Kết quả lần lượt là `NEW`, `PAID`, `SHIPPED`, `CANCELLED`. Đoạn code này tự động bao gồm hằng mới được thêm vào enum mà không phải sửa vòng lặp.

### 3.2. Mảng trả về có thể sửa, nhưng không sửa được tập hằng enum

Trong mã do trình biên dịch Java phổ biến sinh ra, mỗi lần gọi `values()` nhận một mảng riêng chứa **tham chiếu tới các hằng có sẵn**. Thay phần tử của mảng nhận về không thay đổi định nghĩa enum:

```java
OrderStatus[] snapshot = OrderStatus.values();
snapshot[0] = OrderStatus.CANCELLED;

System.out.println(snapshot[0]);            // CANCELLED
System.out.println(OrderStatus.values()[0]); // NEW
```

Tuy vậy, **không nên sửa mảng từ `values()`** vì nó được dùng như dữ liệu để duyệt, không phải nơi cập nhật trạng thái. Nếu phải cung cấp tập hằng cho mã khác, hãy trả về kiểu dữ liệu có hợp đồng rõ ràng thay vì lưu và chia sẻ một mảng có thể bị thay đổi.

### 3.3. Khi nào dùng `values()`?

Các trường hợp thực tế:

- Tạo danh sách các trạng thái trong bộ lọc hoặc giao diện chọn.
- Duyệt tất cả khả năng khi kiểm tra logic phân loại.
- Khởi tạo bảng tra cứu phụ trợ từ từng hằng.
- Kiểm tra kích thước tập hằng qua `OrderStatus.values().length`.

```java
for (OrderStatus candidate : OrderStatus.values()) {
    if (candidate == OrderStatus.CANCELLED) {
        continue;
    }
    System.out.println("Có thể tiếp tục xử lý: " + candidate.name());
}
```

Thứ tự từ `values()` là **thứ tự khai báo hiện tại**, không phải mã nghiệp vụ bảo đảm bất biến. Nếu đổi vị trí các hằng trong mã nguồn, thứ tự mảng cũng đổi. Khi giao diện cần thứ tự nghiệp vụ cố định, nên khai báo trọng số/thuộc tính sắp xếp riêng.

Trong một đường xử lý gọi rất nhiều lần, nhớ rằng cách triển khai thông dụng của `values()` tạo mảng kết quả để bảo vệ tập hằng. Không cần lo ngại ở vòng lặp bình thường, nhưng tránh gọi lại `values()` vô ích trong vòng lặp lồng nhau; khi cần lưu tập hằng để thao tác với tập hợp, cân nhắc `EnumSet`.

## 4. `valueOf(String)`: Tra cứu chính xác bằng tên khai báo

Đối với enum `E`, trình biên dịch cung cấp:

```java
public static E valueOf(String name);
```

`name` phải **khớp chính xác** với tên hằng trong khai báo enum: phân biệt hoa/thường, không tự bỏ khoảng trắng và không nhận nhãn hiển thị.

```java
OrderStatus a = OrderStatus.valueOf("NEW");       // OrderStatus.NEW
OrderStatus b = OrderStatus.valueOf("SHIPPED");   // OrderStatus.SHIPPED

// OrderStatus.valueOf("new");      // IllegalArgumentException
// OrderStatus.valueOf(" NEW ");    // IllegalArgumentException
// OrderStatus.valueOf("UNKNOWN");  // IllegalArgumentException
// OrderStatus.valueOf("");         // IllegalArgumentException
// OrderStatus.valueOf(null);       // NullPointerException
```

| Đầu vào | Hành vi của `OrderStatus.valueOf(...)` |
| --- | --- |
| `"PAID"` | Trả về `OrderStatus.PAID` |
| `"paid"` | Ném `IllegalArgumentException` |
| `" PAID "` | Ném `IllegalArgumentException` |
| `"UNKNOWN"` | Ném `IllegalArgumentException` |
| `""` | Ném `IllegalArgumentException` |
| `null` | Ném `NullPointerException` |

Nếu tên enum hợp lệ và thuộc đúng kiểu enum, `valueOf` trả về chính đối tượng hằng đang tồn tại. Đây là tra cứu có kiểm tra: không tự tạo ra giá trị lạ khi dữ liệu không khớp.

### 4.1. Lỗi phổ biến: Cho rằng `valueOf` tự chuẩn hóa chuỗi

`valueOf` **không** tự gọi `trim()`, đổi chữ hoa/thường, dịch ngôn ngữ hoặc thử tên gần đúng. Nếu nguồn dữ liệu cần chuẩn hóa, hãy thiết lập quy tắc đó ở biên nhận dữ liệu.

Ví dụ dưới đây chấp nhận `" paid "` hoặc `"Paid"` theo một hợp đồng đầu vào **không phân biệt chữ hoa/thường và bỏ khoảng trắng ở hai đầu**:

```java
import java.util.Locale;
import java.util.Optional;

enum OrderStatus {
    NEW, PAID, SHIPPED, CANCELLED;

    static Optional<OrderStatus> parseInput(String raw) {
        if (raw == null) {
            return Optional.empty();
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            return Optional.empty();
        }

        try {
            return Optional.of(OrderStatus.valueOf(normalized));
        } catch (IllegalArgumentException ignored) {
            return Optional.empty();
        }
    }
}
```

```java
System.out.println(OrderStatus.parseInput(" paid ")); // Optional[PAID]
System.out.println(OrderStatus.parseInput("unknown")); // Optional.empty
System.out.println(OrderStatus.parseInput(null));      // Optional.empty
```

Giải thích các lựa chọn:

- `Locale.ROOT` làm phép đổi hoa/thường độc lập với thiết lập locale của máy chạy. Điều này quan trọng khi tên hằng được định nghĩa bằng mã kỹ thuật.
- `Optional.empty()` biểu diễn việc không tìm thấy; lớp gọi quyết định trả lỗi xác thực đầu vào, cho nhập lại hay xử lý theo luật nghiệp vụ.
- Chỉ bắt `IllegalArgumentException` do tra cứu tên không hợp lệ. Các lỗi lập trình khác không nên bị nuốt dưới dạng giá trị vắng mặt.
- `Optional` là API từ Java 8 và vẫn được sử dụng rộng rãi. `trim()` tương thích với nhiều phiên bản Java; nếu cần xử lý nhiều dạng khoảng trắng Unicode, xem xét `strip()` từ Java 11.

Nếu hợp đồng của API yêu cầu **khớp chính xác**, hãy gọi `valueOf(raw)` trực tiếp sau khi đã kiểm tra `null` và không thực hiện chuẩn hóa. Chuẩn hóa là quyết định nghiệp vụ, không phải tính năng mặc định của `valueOf`.

### 4.2. Không đổi giá trị lỗi thành một hằng hợp lệ một cách tùy tiện

Ví dụ sau dễ che giấu lỗi dữ liệu:

```java
// Không nên mặc định UNKNOWN thành NEW nếu NEW nghĩa là đơn hàng mới.
// OrderStatus status = OrderStatus.parseInput(input).orElse(OrderStatus.NEW);
```

Khi dữ liệu đầu vào phải là một trạng thái có thật, nên thông báo rõ `"Invalid order status"` tại biên API thay vì coi dữ liệu lạ là `NEW`. Nếu miền nghiệp vụ thực sự có trạng thái `UNKNOWN`, có thể khai báo hằng đó cùng quy tắc sử dụng rõ ràng.

## 5. `name()`, `toString()` và `ordinal()` khác gì `valueOf()`?

| API | Ý nghĩa | Dùng khi nào? |
| --- | --- | --- |
| `status.name()` | Trả về tên hằng trong mã nguồn, ví dụ `"PAID"` | Khi cần tên enum chính xác |
| `status.toString()` | Mặc định giống `name()` nhưng **có thể override** | Hiển thị/ghi log theo quyết định của enum |
| `status.ordinal()` | Vị trí khai báo bắt đầu từ `0` | Nội bộ thư viện hoặc thuật toán dựa vào thứ tự, **không lưu như mã bền vững** |
| `OrderStatus.valueOf(text)` | Chuyển **tên hằng chính xác** thành đối tượng enum | Đọc một tên enum đã được kiểm tra |
| `OrderStatus.values()` | Liệt kê hằng của enum theo thứ tự khai báo | Duyệt hoặc xây bảng dữ liệu |

Quan trọng: **`valueOf` tra theo `name()`, không tra theo `toString()`**.

```java
enum PaymentState {
    WAITING, COMPLETED;

    @Override
    public String toString() {
        return this == WAITING ? "Đang chờ" : "Hoàn thành";
    }
}

System.out.println(PaymentState.WAITING.name());      // WAITING
System.out.println(PaymentState.WAITING.toString());  // Đang chờ
System.out.println(PaymentState.valueOf("WAITING"));   // Đang chờ (do toString())
// PaymentState.valueOf("Đang chờ");                  // IllegalArgumentException
```

Dòng `println(PaymentState.valueOf("WAITING"))` **in ra** `"Đang chờ"` do `println` gọi `toString()`, nhưng đối tượng trả về vẫn là `PaymentState.WAITING`.

`name()` là `final`, do đó enum không override được. `ordinal()` thay đổi khi vị trí khai báo thay đổi; không dùng ordinal làm mã lưu DB, khóa giao tiếp API hoặc mã serial hóa liên hệ đối tác.

## 6. Đọc mã nghiệp vụ bên ngoài: khi nào `valueOf` không phù hợp?

Giả sử API đối tác gửi `"created"`, `"sent"` và `"received"`. Những chuỗi này là **mã giao tiếp**, không nhất thiết trùng tên enum trong Java:

```java
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

enum DeliveryStatus {
    CREATED("created"),
    DISPATCHED("sent"),
    RECEIVED("received");

    private final String code;
    private static final Map<String, DeliveryStatus> BY_CODE;

    DeliveryStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    static {
        Map<String, DeliveryStatus> index = new HashMap<>();
        for (DeliveryStatus status : values()) {
            DeliveryStatus previous = index.put(status.code, status);
            if (previous != null) {
                throw new IllegalStateException("Trùng code: " + status.code);
            }
        }
        BY_CODE = Collections.unmodifiableMap(index);
    }

    public static Optional<DeliveryStatus> fromCode(String code) {
        return Optional.ofNullable(code == null ? null : BY_CODE.get(code));
    }
}
```

```java
DeliveryStatus internal = DeliveryStatus.valueOf("DISPATCHED");
System.out.println(internal.code());                 // sent

System.out.println(DeliveryStatus.fromCode("sent")); // Optional[DISPATCHED]
// DeliveryStatus.valueOf("sent");                    // IllegalArgumentException
```

Thiết kế này tách biệt:

- **Tên enum** (`DISPATCHED`): phục vụ việc đọc và tổ chức mã Java, `valueOf` dùng tên này.
- **Mã giao tiếp** (`"sent"`): là hợp đồng tích hợp, `fromCode` tra theo mã này.
- **Nhãn người dùng** (ví dụ `"Đang giao"`): có thể đổi theo ngôn ngữ hoặc giao diện.

Nếu sau này cần đổi tên hằng Java, nhà phát triển có thể giữ nguyên `code` để tránh thay đổi giao thức bên ngoài. Với các ứng dụng lưu tên enum trong DB hoặc thông điệp, đổi tên hằng sẽ làm dữ liệu cũ không còn tra được bằng `valueOf`; cần kế hoạch tương thích hoặc ánh xạ mã ổn định.

Lưu ý về ví dụ: `Map` được xây dựng trong `static` block **sau khi các hằng enum đã được tạo**, kiểm tra mã trùng và cung cấp bản đồ chỉ đọc ra bên ngoài. Không cần tự viết một vòng lặp qua `values()` cho **mỗi lần** tra cứu mã ngoài khi tập giá trị cố định.

## 7. Tra cứu enum trong code generic

Hai phương thức `values()` và `valueOf(String)` là static của **từng enum cụ thể**. Không thể gọi `E.values()` trên tham số kiểu `E extends Enum<E>`, bởi vì `values()` không phải một phương thức static chung được kế thừa từ `java.lang.Enum`.

Khi viết tiện ích generic, sử dụng `Enum.valueOf(Class<E>, String)` hoặc `Class<E>.getEnumConstants()`:

```java
public final class EnumHelpers {
    private EnumHelpers() {}

    public static <E extends Enum<E>> E requireByName(
            Class<E> enumType, String name) {
        return Enum.valueOf(enumType, name);
    }

    public static <E extends Enum<E>> void printAll(Class<E> enumType) {
        for (E constant : enumType.getEnumConstants()) {
            System.out.println(constant.name());
        }
    }
}
```

```java
OrderStatus paid = EnumHelpers.requireByName(OrderStatus.class, "PAID");
EnumHelpers.printAll(OrderStatus.class);
```

Các điểm cần nhớ:

- `Enum.valueOf(OrderStatus.class, "PAID")` có cùng ý nghĩa tra tên như `OrderStatus.valueOf("PAID")`.
- `Enum.valueOf` ném `IllegalArgumentException` nếu tên không tồn tại; ném `NullPointerException` nếu `enumType` hoặc `name` là `null`.
- `getEnumConstants()` trả về mảng hằng theo thứ tự khai báo khi `Class` đại diện cho enum; với lớp không phải enum, phương thức trả `null`.
- Trong hàm generic có ràng buộc `E extends Enum<E>` và `Class<E>` hợp lệ, `getEnumConstants()` dùng được như cách liệt kê tổng quát.

Nếu mục tiêu là **tập hợp** các hằng với phép thêm/xóa/kiểm tra thuộc tập, `EnumSet` thường phù hợp hơn thao tác thủ công trên mảng:

```java
import java.util.EnumSet;

EnumSet<OrderStatus> active = EnumSet.of(
        OrderStatus.NEW, OrderStatus.PAID, OrderStatus.SHIPPED);

System.out.println(active.contains(OrderStatus.PAID)); // true

EnumSet<OrderStatus> everyStatus = EnumSet.allOf(OrderStatus.class);
System.out.println(everyStatus.size()); // 4
```

`EnumSet` là collection chuyên biệt cho enum, gọn và hiệu quả. Nó hữu ích cho tập trạng thái được phép hoặc tập quyền; còn `values()` là lựa chọn tự nhiên khi chỉ cần danh sách các hằng.

## 8. Tình huống thực tế: Nhận trạng thái từ request và trả thông báo lỗi

Giả sử endpoint nhận chuỗi query `status`. Nếu hợp đồng API cho phép nhập không phân biệt chữ hoa, bạn có thể dùng phương thức `parseInput` ở phần 4:

```java
// Mã minh họa phần logic xử lý, không phụ thuộc framework.
public static String handleStatusFilter(String rawStatus) {
    return OrderStatus.parseInput(rawStatus)
            .map(s -> "Đang lọc theo: " + s.name())
            .orElse("Trạng thái không hợp lệ");
}
```

```java
System.out.println(handleStatusFilter(" paid "));
// Đang lọc theo: PAID

System.out.println(handleStatusFilter("archived"));
// Trạng thái không hợp lệ
```

Trong API thật, nhánh không hợp lệ nên được chuyển thành phản hồi kiểm tra đầu vào thích hợp, ví dụ HTTP 400 nếu request yêu cầu một trạng thái hợp lệ. `Optional.empty()` giúp lớp giao tiếp quyết định chính sách thay vì để `IllegalArgumentException` lan truyền ngoài ý muốn.

Nếu đầu vào đã được hệ thống nội bộ bảo đảm là tên enum hợp lệ, lời gọi trực tiếp `OrderStatus.valueOf(name)` ngắn gọn và rõ ý định. Việc tự duyệt `values()` để so khớp từng `name()` không cần thiết trong trường hợp này.

## 9. Các lỗi và ngộ nhận thường gặp

| Ngộ nhận hoặc cách dùng dễ lỗi | Quy tắc đúng |
| --- | --- |
| `valueOf("paid")` tìm được `PAID` | `valueOf` phân biệt hoa/thường, chỉ nhận tên chính xác |
| `valueOf(null)` trả về `null` | Ném `NullPointerException` |
| `values()` trả về các tên dạng `String[]` | Trả về mảng các **đối tượng enum** (`E[]`) |
| Có thể tạo thêm hằng mới bằng `valueOf` | Không; `valueOf` chỉ trả về hằng đã khai báo |
| `valueOf` sẽ tìm theo `toString()` | Tìm theo `name()`, bất kể `toString()` có override hay không |
| `ordinal()` là ID ổn định | Vị trí thay đổi khi sửa thứ tự khai báo; nên dùng mã riêng |
| Có thể gọi `E.values()` trong hàm generic | Dùng `enumType.getEnumConstants()` hoặc `EnumSet.allOf(enumType)` |
| Cứ sửa mảng từ `values()` là sửa tập hằng | Mảng kết quả có thể thay phần tử, nhưng định nghĩa hằng không đổi |
| Mọi chuỗi từ API đều nên chuyển bằng `valueOf` | Chỉ khi hợp đồng nguồn dữ liệu đúng bằng tên khai báo |

## 10. Tự luyện tập và đáp án

Cho enum:

```java
enum Priority { LOW, MEDIUM, HIGH }
```

**Bài 1.** Dự đoán giá trị của `Priority.values()[1]` và `Priority.values().length`.

**Bài 2.** Lệnh nào chạy thành công: `Priority.valueOf("HIGH")`, `Priority.valueOf("high")`, `Priority.valueOf(null)`?

**Bài 3.** Nếu đổi thứ tự khai báo thành `HIGH, LOW, MEDIUM`, điều gì xảy ra với `values()[0]` và `ordinal()` của `HIGH`?

**Bài 4.** Viết hàm generic `byName(Class<E> type, String text)` nhận vào lớp enum và tên hằng, trả về đối tượng enum tương ứng.

**Bài 5.** API gửi mã ngoài `"H"` nhưng hằng có tên `HIGH`. Nên dùng `valueOf("H")` hay một bộ ánh xạ mã riêng?

**Đáp án tham khảo:**

1. `Priority.values()[1] == Priority.MEDIUM`; độ dài là `3`.
2. `"HIGH"` trả về `Priority.HIGH`; `"high"` ném `IllegalArgumentException`; `null` ném `NullPointerException`.
3. `values()[0]` trở thành `HIGH`; `Priority.HIGH.ordinal()` đổi từ `2` thành `0`.
4. Có thể dùng:
   ```java
   static <E extends Enum<E>> E byName(Class<E> type, String text) {
       return Enum.valueOf(type, text);
   }
   ```
5. Dùng thuộc tính mã ngoài cùng bảng ánh xạ hoặc hàm `fromCode("H")`; `valueOf("H")` sẽ ném `IllegalArgumentException` nếu hằng có tên `HIGH`.

## 11. Nguồn tham khảo và cách áp dụng

- [Java Language Specification, `8.9.3 — Enum Members](https://docs.oracle.com/javase/specs/jls/se26/html/jls-8.html#jls-8.9.3): định nghĩa hai phương thức tự động `values()` và `valueOf(String)`, cùng thứ tự hằng.
- [Java SE 26 API — `java.lang.Enum`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Enum.html): quy tắc `name()`, `ordinal()`, `toString()` và `Enum.valueOf(Class, String)`.
- [Java SE 26 API — `java.lang.Class`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/lang/Class.html): `getEnumConstants()` cho xử lý generic.
- [Java SE 26 API — `java.util.EnumSet`](https://docs.oracle.com/en/java/javase/26/docs/api/java.base/java/util/EnumSet.html): thao tác tập hợp chuyên biệt cho enum.

**Ghi nhớ:** `values()` để liệt kê, `valueOf(String)` để tra **tên khai báo chính xác**, `Enum.valueOf(Class, String)` để tra tên trong code generic. Với mã từ hệ thống bên ngoài hoặc dữ liệu cần tương thích lâu dài, định nghĩa mã ổn định riêng và quy tắc chuyển đổi ở ranh giới hệ thống.
