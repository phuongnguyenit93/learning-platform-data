# Khai báo enum và các hằng enum

## 1. Enum là gì và dùng khi nào?

**Enum** (kiểu liệt kê, viết bằng từ khóa `enum`) được Java bổ sung từ **Java 5** để biểu diễn một tập giá trị hữu hạn, có tên và được xác định trước. Thay vì truyền những chuỗi hoặc số nguyên rời rạc như `"PAID"`, `"CANCELLED"`, `1`, `2`, chương trình có thể sử dụng các hằng có kiểu rõ ràng.

Ví dụ, một đơn hàng chỉ có thể ở một trong các trạng thái đã được định nghĩa:

```java
public enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELLED
}
```

Trong ví dụ này:

- `OrderStatus` là **kiểu enum**.
- `NEW`, `PAID`, `SHIPPED`, `COMPLETED`, `CANCELLED` là **các hằng enum** (enum constants).
- Mỗi hằng là một **đối tượng duy nhất** của kiểu `OrderStatus` trong phạm vi lớp được nạp; hằng không phải chuỗi hay số nguyên.
- Kiểu enum được trình biên dịch kiểm tra, giúp hạn chế truyền nhầm một giá trị không thuộc tập trạng thái đã khai báo.

Sử dụng:

```java
OrderStatus current = OrderStatus.PAID;

if (current == OrderStatus.PAID) {
    System.out.println("Đơn hàng đã thanh toán");
}
```

Đây là một trong các tính năng Java 5 vẫn rất thiết thực trong Java hiện đại, đặc biệt khi thiết kế API, mô hình trạng thái, phân quyền, loại sự kiện hoặc tùy chọn cấu hình có tập giá trị cố định.

**Khi nào nên dùng enum?** Khi tập giá trị nhỏ, có tên rõ ràng, tương đối ổn định và có ý nghĩa nghiệp vụ chung. Nếu người dùng được phép tự tạo thêm giá trị tùy ý trong lúc chương trình chạy (ví dụ tên danh mục sản phẩm do quản trị viên cấu hình), một enum cố định thường không phù hợp.

## 2. Cú pháp khai báo và truy cập hằng

Cú pháp cơ bản:

```java
[access_modifier] enum EnumName {
    CONSTANT_1,
    CONSTANT_2,
    CONSTANT_3
}
```

`access_modifier` là phần tùy chọn theo ngữ cảnh khai báo; dấu ngoặc vuông ở đây chỉ mang ý nghĩa mô tả cú pháp, không gõ vào mã Java.

Một enum đứng đầu tệp nguồn có thể là `public` hoặc có mức truy cập package-private (không ghi từ khóa truy cập). Nếu khai báo `public enum OrderStatus` ở cấp cao nhất, tệp phải có tên **`OrderStatus.java`**.

```java
// File: Priority.java
public enum Priority {
    LOW,
    MEDIUM,
    HIGH,
    CRITICAL
}
```

Truy cập hằng qua tên kiểu:

```java
Priority priority = Priority.HIGH;
System.out.println(priority); // HIGH
```

Những quy tắc quan trọng:

1. Các hằng enum được khai báo **đầu tiên trong thân enum**, cách nhau bằng dấu phẩy. Tên hằng thường viết chữ hoa và dấu gạch dưới theo quy ước Java, ví dụ `VERY_HIGH`.
2. Khi enum **chỉ chứa danh sách hằng**, dấu chấm phẩy sau hằng cuối có thể bỏ. Khi có trường, constructor hoặc phương thức, dùng `;` kết thúc danh sách hằng.
3. Mỗi hằng có kiểu chính là kiểu enum chứa nó, chẳng hạn `Priority.HIGH` có kiểu `Priority`.
4. Không dùng `new Priority()`: Java quản lý việc tạo các đối tượng hằng trong quá trình khởi tạo enum.
5. Không thể tự mở rộng một enum bằng cách khai báo lớp con thông thường; enum có thể **implements interface** nhưng không được `extends` lớp khác do đã kế thừa `java.lang.Enum`.
6. Có thể khai báo enum lồng trong lớp hoặc interface để nhóm phạm vi sử dụng.

Ví dụ enum lồng nhau:

```java
public class HttpRequest {
    public enum Method {
        GET, POST, PUT, DELETE
    }

    private Method method;

    public HttpRequest(Method method) {
        this.method = method;
    }

    public Method getMethod() {
        return method;
    }
}

// Sử dụng: new HttpRequest(HttpRequest.Method.POST)
```

Ở đây chỉ dùng enum để phân loại phương thức; việc hỗ trợ phương thức nào trong một giao thức hoặc ứng dụng cụ thể cần được xác định riêng.

## 3. Hằng enum là đối tượng, không phải `int` hay `String`

Java tự tạo các đối tượng tương ứng với từng hằng. Về cách sử dụng, có thể hình dung một hằng enum như một giá trị singleton có tên: `OrderStatus.PAID` luôn tham chiếu đến cùng một đối tượng enum trong một kiểu đã nạp.

Do đó, so sánh danh tính bằng `==` là lựa chọn tự nhiên:

```java
OrderStatus first = OrderStatus.PAID;
OrderStatus second = OrderStatus.PAID;

System.out.println(first == second);      // true
System.out.println(first.equals(second)); // true
```

Vì `==` với hai tham chiếu enum không yêu cầu gọi phương thức, nó cũng an toàn khi một vế có giá trị `null`:

```java
OrderStatus status = null;

System.out.println(status == OrderStatus.PAID); // false
// status.equals(OrderStatus.PAID); // NullPointerException
```

**Lưu ý:** Một biến kiểu enum là kiểu tham chiếu nên *vẫn có thể nhận `null`*. Kiểu enum ngăn truyền sai hằng, nhưng bản thân nó không tự đảm bảo dữ liệu khác `null`.

So với chuỗi trạng thái:

```java
// Chuỗi tự do: dễ viết sai nhưng vẫn biên dịch
String statusText = "PAIDD";

// Enum: tên hằng sai sẽ bị báo lỗi khi biên dịch
// OrderStatus status = OrderStatus.PAIDD;
OrderStatus status = OrderStatus.PAID;
```

Khi thiết kế lớp, nên dùng `OrderStatus` cho thuộc tính hoặc tham số mang ý nghĩa trạng thái, thay vì chuyển đi chuyển lại thành `String` trong toàn bộ tầng nghiệp vụ.

## 4. Thêm dữ liệu cho từng hằng enum

Một enum không chỉ là danh sách tên: nó có thể chứa **trường, constructor và phương thức**. Ví dụ, mỗi trạng thái đơn hàng có một mã giao tiếp ổn định, nhãn hiển thị và cờ cho biết đơn hàng đã kết thúc hay chưa.

```java
// File: OrderStatus.java
public enum OrderStatus {
    NEW("N", "Mới tạo", false),
    PAID("P", "Đã thanh toán", false),
    SHIPPED("S", "Đang giao", false),
    COMPLETED("D", "Hoàn thành", true),
    CANCELLED("C", "Đã hủy", true);

    private final String code;
    private final String displayName;
    private final boolean terminal;

    OrderStatus(String code, String displayName, boolean terminal) {
        this.code = code;
        this.displayName = displayName;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public String getDisplayName() {
        return displayName;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus item : values()) {
            if (item.code.equals(code)) {
                return item;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không hợp lệ: " + code);
    }
}
```

Cách dùng:

```java
OrderStatus status = OrderStatus.SHIPPED;

System.out.println(status.getCode());        // S
System.out.println(status.getDisplayName()); // Đang giao
System.out.println(status.isTerminal());     // false

OrderStatus restored = OrderStatus.fromCode("D");
System.out.println(restored == OrderStatus.COMPLETED); // true
```

Phân tích điểm cốt lõi:

- Khi liệt kê hằng, dấu ngoặc `("S", "Đang giao", false)` truyền tham số vào constructor ứng với hằng đó.
- Constructor enum không được khai báo `public` hoặc `protected`. Trong ví dụ, không ghi mức truy cập; constructor của enum mặc định là riêng tư.
- Các trường được khai báo `private final` vì mã, nhãn và ý nghĩa trạng thái nên không đổi sau khi khởi tạo. Cách thiết kế **bất biến** này tránh tạo trạng thái chia sẻ có thể bị thay đổi giữa các luồng.
- Phương thức `fromCode` là phương thức tự định nghĩa, nhận mã giao tiếp như `"D"`. Nó **khác** với `valueOf` do Java sinh sẵn, vốn nhận tên hằng như `"COMPLETED"`.
- Khi mã được truyền không tồn tại, phương thức chọn báo lỗi tường minh. Với hệ thống cần phản hồi lỗi đầu vào, có thể thiết kế API trả về trạng thái vắng mặt thay vì tự động chọn một hằng mặc định.

**Vì sao cần mã riêng?** `name()` gắn với tên hằng trong mã nguồn. Khi enum được dùng để trao đổi dữ liệu với hệ thống khác hoặc lưu lâu dài, một mã ổn định được quy định trong hợp đồng sẽ dễ kiểm soát hơn việc phụ thuộc vào tên hiển thị hoặc thứ tự khai báo.

> Không nên thiết kế các trường enum có thể thay đổi tùy ý (`setCode`, `setDisplayName`, ...). Mỗi hằng được chia sẻ giữa mọi nơi sử dụng kiểu đó; thay đổi dữ liệu của một hằng có thể ảnh hưởng đến toàn bộ chương trình.

## 5. Các phương thức sẵn có để làm việc với hằng enum

Trình biên dịch cung cấp `values()` và `valueOf(String)` cho mỗi kiểu enum. Các hằng còn kế thừa các phương thức hữu ích từ `java.lang.Enum`.

| Phương thức | Công dụng | Ví dụ với `OrderStatus.PAID` |
| --- | --- | --- |
| `OrderStatus.values()` | Lấy mảng các hằng theo thứ tự khai báo | `[NEW, PAID, SHIPPED, COMPLETED, CANCELLED]` |
| `OrderStatus.valueOf("PAID")` | Tìm hằng theo **đúng tên**, phân biệt chữ hoa/chữ thường | `OrderStatus.PAID` |
| `status.name()` | Tên chính xác của hằng được khai báo trong mã | `"PAID"` |
| `status.ordinal()` | Vị trí bắt đầu từ `0` trong danh sách khai báo | `1` |
| `status.toString()` | Biểu diễn chuỗi; mặc định trùng với `name()` | `"PAID"` nếu chưa ghi đè |
| `status.getDeclaringClass()` | Lấy kiểu enum khai báo hằng | `OrderStatus.class` |

Duyệt các hằng:

```java
for (OrderStatus status : OrderStatus.values()) {
    System.out.println(status.name() + " -> " + status.getDisplayName());
}
```

Chuyển từ chuỗi thành hằng:

```java
OrderStatus status = OrderStatus.valueOf("PAID");

// OrderStatus.valueOf("paid");
// Ném IllegalArgumentException vì phân biệt chữ hoa/chữ thường.

// OrderStatus.valueOf("UNKNOWN");
// Ném IllegalArgumentException vì không tồn tại hằng.

// OrderStatus.valueOf(null);
// Ném NullPointerException vì đối số null.
```

Nếu dữ liệu đầu vào đến từ người dùng, hãy xác thực hoặc chuẩn hóa có chủ đích trước khi gọi `valueOf`. Ví dụ, chỉ chuyển về chữ hoa nếu định dạng đầu vào được phép không phân biệt chữ hoa/chữ thường; còn nếu giao thức quy định mã cố định, nên kiểm tra mã theo hợp đồng.

**Không dùng `ordinal()` làm mã lưu trữ hoặc mã nghiệp vụ.** Khi chèn hay sắp xếp lại hằng trong mã nguồn, giá trị `ordinal()` có thể thay đổi và làm hỏng dữ liệu đã lưu. Tương tự, nhãn hiển thị nên dùng trường riêng hoặc cơ chế bản địa hóa; không mặc định lấy `toString()` hay `name()` làm thông điệp hiển thị cho người dùng.

Mỗi lần gọi `values()` trả về một **mảng mới** chứa các tham chiếu đến hằng; sửa phần tử của mảng không làm thay đổi danh sách hằng trong kiểu enum.

## 6. Enum trong `switch`

Enum phù hợp để rẽ nhánh theo tập trạng thái hữu hạn. Cú pháp `switch` truyền thống hoạt động từ Java 5:

```java
static String actionFor(OrderStatus status) {
    switch (status) {
        case NEW:
            return "Chờ thanh toán";
        case PAID:
            return "Chuẩn bị giao hàng";
        case SHIPPED:
            return "Theo dõi vận chuyển";
        case COMPLETED:
            return "Đã hoàn tất";
        case CANCELLED:
            return "Không thực hiện thêm";
        default:
            throw new IllegalStateException("Trạng thái chưa được xử lý: " + status);
    }
}
```

Trong các `case`, dùng tên hằng như `PAID`, không viết `OrderStatus.PAID`.

Trên **Java 14 trở lên**, có thể dùng biểu thức `switch` với nhánh `->` gọn hơn và trả về giá trị trực tiếp:

```java
static String actionFor(OrderStatus status) {
    return switch (status) {
        case NEW -> "Chờ thanh toán";
        case PAID -> "Chuẩn bị giao hàng";
        case SHIPPED -> "Theo dõi vận chuyển";
        case COMPLETED -> "Đã hoàn tất";
        case CANCELLED -> "Không thực hiện thêm";
    };
}
```

Đây là một cú pháp hiện đại áp dụng trên enum có nguồn gốc từ Java 5. Biểu thức `switch` phải xử lý đủ các trường hợp hợp lệ; trong ví dụ đã liệt kê toàn bộ hằng nên không cần `default`. Khi thêm hằng mới, nên rà soát các nhánh xử lý để cập nhật hành vi nghiệp vụ.

Với dữ liệu `status` có thể là `null`, kiểm tra tại ranh giới đầu vào trước khi dùng những đoạn `switch` trên. Đặc biệt, một `switch` kiểu truyền thống với selector `null` sẽ ném `NullPointerException`.

## 7. Hành vi riêng của từng hằng enum

Ngoài việc gán dữ liệu, mỗi hằng có thể định nghĩa **hành vi riêng** bằng phần thân lớp của hằng (constant-specific class body). Cách này có ích khi mỗi trường hợp thực hiện một phép toán khác nhau nhưng vẫn cùng một hợp đồng.

```java
public enum Operation {
    ADD {
        @Override
        public int apply(int a, int b) {
            return a + b;
        }
    },
    MULTIPLY {
        @Override
        public int apply(int a, int b) {
            return a * b;
        }
    };

    public abstract int apply(int a, int b);
}
```

Sử dụng:

```java
int result = Operation.MULTIPLY.apply(4, 5);
System.out.println(result); // 20
```

Mỗi hằng buộc phải triển khai `apply`; thay vì một khối `if/else` hoặc `switch` lớn nằm bên ngoài, hành vi được đặt cạnh hằng tương ứng. Phù hợp khi tập hành vi có giới hạn và gắn chặt với enum. Nếu logic tăng trưởng lớn, cần phụ thuộc nhiều dịch vụ hoặc mở rộng động, cân nhắc tách thành các lớp triển khai giao diện thích hợp.

Enum cũng có thể triển khai interface:

```java
interface Labelled {
    String label();
}

public enum Channel implements Labelled {
    EMAIL("Email"),
    SMS("Tin nhắn");

    private final String text;

    Channel(String text) {
        this.text = text;
    }

    @Override
    public String label() {
        return text;
    }
}
```

Đoạn mã trên cho thấy kiểu enum có thể tham gia vào các hợp đồng chung thông qua `implements`; đây vẫn là tính năng được sử dụng trong Java hiện đại.

## 8. Kết hợp enum với collection

Java 5 giới thiệu hai collection đặc biệt hữu ích cho kiểu enum:

- **`EnumSet<E>`**: tập hợp các hằng của cùng một enum, không có phần tử trùng, chuyên dùng cho tập cờ hoặc tập trạng thái.
- **`EnumMap<K, V>`**: ánh xạ có khóa thuộc một kiểu enum, hữu ích khi lưu cấu hình hoặc thống kê theo từng hằng.

Ví dụ với `OrderStatus` ở phần trên:

```java
import java.util.EnumMap;
import java.util.EnumSet;
import java.util.Map;
import java.util.Set;

public class EnumCollectionsDemo {
    public static void main(String[] args) {
        Set<OrderStatus> active = EnumSet.of(
                OrderStatus.NEW,
                OrderStatus.PAID,
                OrderStatus.SHIPPED
        );

        System.out.println(active.contains(OrderStatus.PAID));      // true
        System.out.println(active.contains(OrderStatus.CANCELLED)); // false

        Map<OrderStatus, Integer> counts = new EnumMap<>(OrderStatus.class);
        counts.put(OrderStatus.NEW, 4);
        counts.put(OrderStatus.PAID, 7);

        System.out.println(counts.get(OrderStatus.PAID)); // 7
    }
}
```

Thứ tự duyệt phần tử trong `EnumSet` và thứ tự duyệt khóa trong `EnumMap` tuân theo thứ tự khai báo các hằng; không nên dựa vào thứ tự này như một quy tắc ưu tiên nghiệp vụ bất biến. Cả hai được tối ưu cho miền khóa/phần tử enum và thường phù hợp hơn `HashSet` hoặc `HashMap` trong tình huống chỉ xử lý hằng enum.

Lưu ý: `EnumSet` không chứa phần tử `null`, và `EnumMap` không cho phép khóa `null`. Với giá trị của `EnumMap`, cần xử lý trường hợp `null` nếu nghiệp vụ cho phép lưu giá trị đó.

## 9. Ví dụ hoàn chỉnh: quy tắc cho phép hủy đơn

Giả sử doanh nghiệp cho phép hủy đơn ở trạng thái `NEW` hoặc `PAID`; đơn đã giao hoặc hoàn tất sẽ không cho hủy qua luồng này. Ta biểu diễn tập trạng thái được phép bằng `EnumSet`, qua đó tránh sử dụng chuỗi tùy ý.

```java
// File: OrderCancellationDemo.java
// Cần có OrderStatus.java đã khai báo ở phần 4.
import java.util.EnumSet;
import java.util.Set;

public class OrderCancellationDemo {
    private static final Set<OrderStatus> CANCELLABLE =
            EnumSet.of(OrderStatus.NEW, OrderStatus.PAID);

    public static boolean canCancel(OrderStatus status) {
        return status != null && CANCELLABLE.contains(status);
    }

    public static void main(String[] args) {
        OrderStatus current = OrderStatus.PAID;

        if (canCancel(current)) {
            System.out.println("Có thể hủy: " + current.getDisplayName());
        }

        System.out.println(canCancel(OrderStatus.SHIPPED)); // false
        System.out.println(canCancel(null));                // false
    }
}
```

Trong ví dụ, `CANCELLABLE` được giữ riêng trong lớp và chỉ được dùng để đọc. Trường `final` chỉ ngăn gán lại **tham chiếu** của tập, không khiến tập tự động bất biến; cần tránh đưa tập có thể thay đổi ra ngoài để các thành phần khác sửa quy tắc hủy đơn. Nếu có yêu cầu công khai tập này, nên trả về một bản sao hoặc một view chỉ đọc.

Ví dụ này chủ yếu minh họa việc khai báo và sử dụng các hằng enum trong một quy tắc nghiệp vụ cụ thể; quy tắc hủy đơn thực tế có thể còn phụ thuộc vào thanh toán, kho hàng và nhiều điều kiện khác.

## 10. Những lỗi thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
| --- | --- | --- |
| Dùng `String` cho mọi trạng thái dù tập giá trị cố định | Lỗi chính tả chỉ xuất hiện khi chạy, khó kiểm soát chỗ sử dụng | Dùng enum trong API nội bộ; chuyển đổi ở ranh giới dữ liệu |
| Gọi `OrderStatus.valueOf("paid")` | Ném `IllegalArgumentException` | Xác định chuẩn đầu vào, phân biệt `name()` và mã nghiệp vụ |
| Xem `ordinal()` như mã cố định để lưu vào cơ sở dữ liệu | Đổi thứ tự khai báo sẽ làm thay đổi mã | Dùng trường `code` ổn định và một phương thức parse được kiểm soát |
| Dùng `new OrderStatus()` | Không biên dịch | Tham chiếu `OrderStatus.NEW`, `OrderStatus.PAID`, ... |
| Cho phép sửa trường bên trong hằng | Dữ liệu chia sẻ của hằng thay đổi ngoài dự kiến | Ưu tiên `private final`; giữ enum bất biến |
| Dùng `status.equals(OrderStatus.PAID)` khi `status` có thể `null` | Ném `NullPointerException` | Dùng `status == OrderStatus.PAID` hoặc kiểm tra `null` |
| Dùng nhãn `toString()` làm định danh giao tiếp | Đổi nội dung hiển thị có thể làm hỏng dữ liệu liên thông | Phân biệt mã ổn định, tên hằng và nhãn hiển thị |

Một lưu ý thêm về tương thích: việc **thêm** hằng mới có thể ảnh hưởng đến quy tắc xử lý trạng thái ở nhiều nơi; đổi tên hoặc xóa hằng có thể làm hỏng dữ liệu và cấu hình từng lưu bằng tên. Vì vậy, thay đổi danh sách enum cần đi cùng việc rà soát API, xử lý `switch`, dữ liệu đã lưu và các hệ thống tích hợp.

## 11. Thực hành và tự kiểm tra

**Bài tập 1 — Khai báo enum:** Tạo enum `TicketPriority` gồm `LOW`, `NORMAL`, `HIGH`, `URGENT`. Viết đoạn mã duyệt `values()` và in `name()` cho từng hằng. Sau đó so sánh `TicketPriority.HIGH == TicketPriority.HIGH` và giải thích kết quả.

**Bài tập 2 — Hằng có dữ liệu:** Bổ sung cho mỗi hằng `TicketPriority` một nhãn tiếng Việt và mã ổn định, ví dụ `"L"`, `"N"`, `"H"`, `"U"`. Dùng `private final`, constructor và getter; viết phương thức `fromCode`. Thử với mã đúng, mã không tồn tại và `null`, rồi quyết định cách phản hồi phù hợp cho API.

**Bài tập 3 — Sử dụng trong collection:** Tạo `EnumSet<TicketPriority>` chứa `HIGH` và `URGENT` để đánh dấu các mức cần ưu tiên xử lý. Tạo `EnumMap<TicketPriority, Integer>` lưu số vé ở mỗi mức ưu tiên. Viết điều kiện kiểm tra xem một vé có thuộc tập ưu tiên hay không.

Tự trả lời trước khi xem gợi ý:

1. Vì sao các hằng `enum` có thể so sánh bằng `==` một cách rõ nghĩa?
2. Constructor của enum có thể khai báo `public` không? Vì sao không dùng `new` để tạo hằng?
3. `name()`, `ordinal()` và `getCode()` tự định nghĩa khác nhau ở điểm nào?
4. Khi nào nên dùng `EnumSet` thay cho tập hợp chuỗi trạng thái?
5. Việc thêm một hằng mới có thể tác động như thế nào đến các biểu thức `switch`?

**Gợi ý:** Hằng enum là những đối tượng có danh tính cố định; constructor được Java quản lý; `name()` là tên trong mã nguồn, `ordinal()` là vị trí khai báo, còn `getCode()` có thể do hợp đồng nghiệp vụ quy định. `EnumSet` thích hợp khi cần thao tác trên tập con của các hằng đã biết. Khi danh sách hằng thay đổi, luôn kiểm tra lại mọi nơi có logic phụ thuộc trạng thái.

## 12. Ghi nhớ

- Khai báo `enum` bằng danh sách các hằng ở đầu thân kiểu; kết thúc danh sách bằng `;` nếu có thêm trường, constructor hay phương thức.
- Mỗi hằng là đối tượng thuộc đúng kiểu enum; truy cập qua `EnumName.CONSTANT` và so sánh bằng `==`.
- Enum hỗ trợ trường `private final`, constructor, phương thức, thực thi interface và hành vi riêng cho từng hằng.
- `values()`, `valueOf()`, `name()` và `ordinal()` phục vụ các mục đích khác nhau. Không dùng `ordinal()` làm mã lưu trữ ổn định.
- Dùng `switch`, `EnumSet` và `EnumMap` khi chúng diễn đạt rõ logic của tập giá trị hữu hạn.
- Thiết kế hằng bất biến, cân nhắc `null` tại ranh giới đầu vào, và đặt mã giao tiếp riêng nếu enum tham gia vào dữ liệu tồn tại lâu dài.

