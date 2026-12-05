# Sử dụng enum với câu lệnh switch trong Java

## 1. Vấn đề và ý tưởng chính

`enum` biểu diễn một tập giá trị hữu hạn, có tên và có kiểu rõ ràng. Với các trạng thái như `NEW`, `PAID`, `SHIPPED` hay `CANCELLED`, một câu lệnh `switch` cho phép chọn nhánh xử lý tương ứng mà không cần nối nhiều điều kiện `if/else`.

Từ **Java 5**, `switch` đã hỗ trợ trực tiếp đối số có kiểu `enum`. Đây vẫn là nền tảng hữu ích trong Java hiện đại. Kể từ **Java 14**, dạng `switch expression` và cú pháp nhánh `->` chính thức được chuẩn hóa, giúp việc ánh xạ enum sang kết quả ngắn gọn và giảm lỗi rơi qua nhánh (*fall-through*).

Bài học thuộc chương **Enum**, trong phạm vi nền tảng **JAVA_VERSION_JAVA5**: tập trung vào cách dùng enum với `switch` còn áp dụng hiện nay, đồng thời chỉ ra cách đọc cú pháp cũ khi bảo trì mã Java.

Ví dụ về tập trạng thái đơn hàng:

```java
enum OrderStatus {
    NEW,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

Mỗi giá trị, chẳng hạn `OrderStatus.PAID`, là một hằng enum cùng kiểu `OrderStatus`. Biến có kiểu này chỉ nhận các hằng của enum (hoặc `null` nếu không được kiểm soát), hạn chế lỗi do chuỗi viết sai như `"payed"` hay `"shiped"`.

## 2. Cách viết switch với enum từ Java 5

Cú pháp truyền thống dùng dấu hai chấm `:` và thường kết thúc mỗi nhánh bằng `break`:

```java
static String describeTraditional(OrderStatus status) {
    String description;

    switch (status) {
        case NEW:
            description = "Đơn mới tạo";
            break;
        case PAID:
            description = "Đã thanh toán";
            break;
        case SHIPPED:
            description = "Đang vận chuyển";
            break;
        case DELIVERED:
            description = "Đã giao";
            break;
        case CANCELLED:
            description = "Đã hủy";
            break;
        default:
            throw new IllegalStateException("Trạng thái không hỗ trợ: " + status);
    }

    return description;
}
```

Ở `switch (status)`, biểu thức có kiểu `OrderStatus`. Trong nhãn `case`, chỉ cần viết **tên hằng** như `case PAID:`, không cần viết `OrderStatus.PAID`. Cách này tương thích với cú pháp enum switch có từ Java 5.

Cần phân biệt ba điểm:

- `break` thoát khỏi `switch`, ngăn chạy tiếp sang thân nhánh bên dưới.
- Nếu một nhánh không kết thúc bằng `break`, `return` hoặc `throw`, luồng thực thi có thể **rơi xuống** nhánh tiếp theo (*fall-through*), kể cả khi nhãn `case` tiếp theo không khớp.
- `default` là nhánh dự phòng khi không có nhãn nào khớp; với `switch statement` dạng thông thường, Java không bắt buộc phải có `default` hoặc liệt kê hết các hằng enum.

### Gộp nhiều trạng thái trong switch truyền thống

Một số trạng thái có thể dùng chung hành vi:

```java
static boolean isFinishedTraditional(OrderStatus status) {
    switch (status) {
        case DELIVERED:
        case CANCELLED:
            return true;
        case NEW:
        case PAID:
        case SHIPPED:
            return false;
        default:
            throw new IllegalStateException("Trạng thái không hỗ trợ: " + status);
    }
}
```

Các nhãn `case DELIVERED:` và `case CANCELLED:` ở đây cố ý cùng dẫn tới `return true`. Đó là một trường hợp fall-through có chủ đích, nhưng nếu chỉ quên `break` khi sửa mã thì có thể tạo lỗi nghiệp vụ rất khó nhận ra.

## 3. Cú pháp switch hiện đại: mũi tên và biểu thức

Java hiện đại hỗ trợ hai cải tiến có thể dùng với enum:

| Đặc điểm | `switch statement` dùng `case ...:` | `switch` với `case ... ->` | `switch expression` |
| --- | --- | --- | --- |
| Mục đích | Thực thi một hoặc nhiều câu lệnh | Thực thi nhánh với cú pháp rõ ràng | **Tạo ra một giá trị** |
| Giá trị trả về trực tiếp | Không | Không, nếu dùng như statement | Có, có thể gán hoặc `return` |
| Fall-through ngầm | Có thể có | Không | Với nhánh `->` thì không |
| Kiểm tra đủ nhánh enum | Không bắt buộc với switch statement thông thường | Không bắt buộc nếu vẫn là statement thông thường | **Bắt buộc có đủ trường hợp** |
| Nhu cầu dùng hiện nay | Đọc/bảo trì mã cũ | Tác vụ có tác dụng phụ | Ánh xạ enum sang một giá trị |

**Cú pháp `->` và `switch expression` là tính năng chuẩn từ Java 14.** Khi dự án còn dùng mức ngôn ngữ thấp hơn, cần chọn cú pháp được phiên bản biên dịch hỗ trợ.

### 3.1. Switch statement với nhánh `->`

```java
static void handle(OrderStatus status) {
    switch (status) {
        case NEW -> System.out.println("Đợi khách thanh toán");
        case PAID -> System.out.println("Chuẩn bị giao hàng");
        case SHIPPED -> System.out.println("Theo dõi vận chuyển");
        case DELIVERED, CANCELLED -> System.out.println("Đơn đã kết thúc");
    }
}
```

Các nhánh `->` **không rơi qua nhau** nên không cần `break`. Có thể liệt kê nhiều hằng sau một `case`, ngăn cách bằng dấu phẩy. Cấu trúc này phù hợp khi từng trạng thái cần tạo log, gọi dịch vụ hoặc thực hiện thao tác mà không phải tạo ra giá trị kết quả.

### 3.2. Switch expression khi cần trả về giá trị

```java
static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Mới tạo";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang giao";
        case DELIVERED -> "Đã hoàn thành";
        case CANCELLED -> "Đã hủy";
    };
}
```

`switch` được sử dụng như **một biểu thức** ngay sau `return`. Mỗi nhánh sinh ra một `String`. Dấu chấm phẩy sau ngoặc `}` là dấu kết thúc câu lệnh `return` chứa biểu thức `switch`.

Vì đã liệt kê đủ năm giá trị của `OrderStatus`, ví dụ không cần `default`. Khi thêm hằng enum mới và biên dịch lại, trình biên dịch sẽ buộc cập nhật `switch expression` để tiếp tục bao phủ đủ trạng thái, giúp phát hiện logic còn thiếu.

### 3.3. Nhiều câu lệnh trong một nhánh và từ khóa `yield`

Khi nhánh của `switch expression` cần nhiều bước xử lý, dùng khối `{ ... }` và `yield` để cung cấp giá trị cho biểu thức:

```java
static String nextStep(OrderStatus status) {
    return switch (status) {
        case NEW -> "Thanh toán";
        case PAID -> {
            String task = "Đóng gói";
            yield task + " và bàn giao vận chuyển";
        }
        case SHIPPED -> "Theo dõi giao hàng";
        case DELIVERED, CANCELLED -> "Không còn bước xử lý";
    };
}
```

`yield` trả về **giá trị cho switch expression**, còn `return` sẽ trả về khỏi phương thức chứa nó. Đừng dùng `break` để trả về giá trị trong `switch expression`.

## 4. Chương trình Java hoàn chỉnh

Ví dụ sau sử dụng cú pháp chuẩn từ Java 14 và chỉ cần thư viện chuẩn. Lưu thành tệp `EnumSwitchDemo.java`:

```java
import java.util.Objects;

public class EnumSwitchDemo {
    enum OrderStatus {
        NEW, PAID, SHIPPED, DELIVERED, CANCELLED
    }

    static String displayName(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        return switch (status) {
            case NEW -> "Mới tạo";
            case PAID -> "Đã thanh toán";
            case SHIPPED -> "Đang giao";
            case DELIVERED -> "Đã giao thành công";
            case CANCELLED -> "Đã hủy";
        };
    }

    static boolean canCancel(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        return switch (status) {
            case NEW, PAID -> true;
            case SHIPPED, DELIVERED, CANCELLED -> false;
        };
    }

    static void process(OrderStatus status) {
        Objects.requireNonNull(status, "status");

        switch (status) {
            case NEW -> System.out.println("Đợi thanh toán");
            case PAID -> System.out.println("Chuẩn bị giao hàng");
            case SHIPPED -> System.out.println("Theo dõi vận chuyển");
            case DELIVERED, CANCELLED ->
                System.out.println("Đơn không còn xử lý");
        }
    }

    public static void main(String[] args) {
        OrderStatus status = OrderStatus.PAID;
        System.out.println(displayName(status));
        System.out.println(canCancel(status));
        process(status);
    }
}
```

Biên dịch và chạy bằng JDK 14 trở lên:

```bash
javac EnumSwitchDemo.java
java EnumSwitchDemo
```

Kết quả:

```text
Đã thanh toán
true
Chuẩn bị giao hàng
```

Phân tích:

1. `status` có kiểu tĩnh `OrderStatus` và giá trị `PAID`, nên mỗi `switch` chỉ chạy nhánh `PAID`.
2. `displayName` dùng `switch expression` để ánh xạ enum thành chuỗi hiển thị.
3. `canCancel` dùng một biểu thức `switch` để trả về `boolean` và gom nhóm các trạng thái cùng chính sách.
4. `process` dùng `switch statement` với nhánh `->` để thực hiện thao tác in ra màn hình.
5. `Objects.requireNonNull` đặt điều kiện đầu vào ở ranh giới API: nếu `status == null`, phương thức thất bại ngay với thông báo chỉ ra đối số sai.

Trong ứng dụng thực tế, kết quả `canCancel` còn phụ thuộc quyền người dùng hoặc chính sách nghiệp vụ. Đây là ví dụ minh họa phân nhánh theo trạng thái, không phải một mô hình hoàn chỉnh cho mọi hệ thống đơn hàng.

## 5. Exhaustiveness: thiếu nhánh sẽ xảy ra điều gì?

Giả sử `OrderStatus` ban đầu gồm `NEW`, `PAID`, `SHIPPED`, `DELIVERED` và `CANCELLED`. Sau đó hệ thống bổ sung `REFUNDED`.

Với một `switch expression` không có `default`, việc biên dịch lại đoạn này sẽ báo lỗi vì không bao phủ mọi hằng:

```java
// Giả sử enum đã có thêm REFUNDED.
static String label(OrderStatus status) {
    return switch (status) {
        case NEW -> "Mới tạo";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang giao";
        case DELIVERED -> "Đã hoàn thành";
        case CANCELLED -> "Đã hủy";
        // Thiếu REFUNDED -> lỗi biên dịch về tính đầy đủ.
    };
}
```

Ngược lại, một `switch statement` thông thường có thể biên dịch khi bỏ sót `REFUNDED`; nếu không có `default`, lời gọi có trạng thái này có thể không thực hiện nhánh nào. Điều đó đặc biệt nguy hiểm trong nghiệp vụ yêu cầu trạng thái nào cũng phải được xử lý.

Có hai hướng thiết kế:

- **Enum do ứng dụng sở hữu và mọi trạng thái đều cần xử lý:** ưu tiên `switch expression` liệt kê tường minh tất cả hằng và bỏ `default`. Việc thêm trạng thái tạo ra tín hiệu lỗi khi biên dịch lại.
- **Enum từ thư viện ngoài hoặc muốn có chính sách dự phòng rõ ràng:** cân nhắc `default -> throw new IllegalStateException("Chưa hỗ trợ: " + status)`. Cách này thất bại rõ ràng khi gặp giá trị chưa xử lý, nhưng vì `default` bao phủ trường hợp mới nên **trình biên dịch sẽ không nhắc cập nhật các nhánh** khi enum được mở rộng.

Ở môi trường cập nhật phụ thuộc không đồng bộ, một giá trị enum mới còn có thể xuất hiện khi chạy mà mã ứng dụng chưa được biên dịch lại. Vì vậy, kiểm thử tích hợp và quản lý phiên bản vẫn cần thiết kể cả khi đã có kiểm tra exhaustiveness lúc biên dịch.

## 6. Các trường hợp dễ sai

### 6.1. `null` không phải hằng enum

`null` không phải một hằng của `OrderStatus`. Với `switch` truyền thống, khi đối số là `null`, Java ném `NullPointerException`; nhánh `default` **không** phải nhánh dành cho `null`.

```java
OrderStatus status = null;

// switch (status) {
//     case NEW -> System.out.println("Mới");
//     default -> System.out.println("Khác");
// }
// Trong switch thông thường không có case null, lời gọi trên ném
// NullPointerException trước khi chạy một nhánh nào.
```

Nếu `null` là dữ liệu không hợp lệ, hãy kiểm tra đầu vào bằng `Objects.requireNonNull(status, "status")`. Nếu `null` là tín hiệu nghiệp vụ hợp lệ, có thể xử lý bằng `if (status == null)` trước `switch`.

Từ Java 21, cú pháp `case null -> ...` được hỗ trợ trong `switch` theo ngôn ngữ hiện đại. Chỉ dùng cú pháp này khi dự án đặt mức ngôn ngữ tương ứng và thật sự có chính sách xử lý `null`; nó không cần thiết cho mã muốn tương thích từ Java 14.

### 6.2. Đừng dựa vào `ordinal()`

`switch (enum)` hoạt động theo **tên hằng enum được xác định trong mã nguồn**, không yêu cầu người viết tự chuyển enum thành chỉ số. Tránh cách sau:

```java
// Không nên:
switch (status.ordinal()) {
    case 0 -> System.out.println("Mới");
    case 1 -> System.out.println("Đã thanh toán");
    default -> System.out.println("Khác");
}
```

`ordinal()` phụ thuộc **thứ tự khai báo** các hằng. Chèn hoặc sắp xếp lại hằng enum có thể làm thay đổi ý nghĩa `0`, `1`, ... và khiến kết quả không còn đúng. Hãy phân nhánh trực tiếp bằng `switch (status)` và `case NEW`, `case PAID`.

Nếu dữ liệu cần lưu lâu dài hoặc trao đổi qua API, không dùng số thứ tự enum làm mã định danh. Khi cần tính ổn định với dữ liệu bên ngoài, khai báo một mã nghiệp vụ riêng cho mỗi hằng.

### 6.3. Không so sánh tên enum bằng chuỗi

`switch` trên enum nhận kiểu `OrderStatus`. Không cần gọi `status.name()` hoặc `status.toString()` để phân nhánh:

```java
// Ưu tiên:
switch (status) {
    case PAID -> System.out.println("Đã thu tiền");
    default -> System.out.println("Trạng thái khác");
}

// Tránh chuyển sang String chỉ để quyết định nhánh:
// switch (status.name()) { ... }
```

Phân nhánh trực tiếp theo enum giúp trình biên dịch kiểm tra tên hằng và phát hiện lỗi chính tả hoặc hằng bị đổi tên. Với `String`, những tên đó chỉ là dữ liệu ký tự và không có cùng mức kiểm tra kiểu.

### 6.4. `switch` không thay thế kiểm tra chuyển trạng thái

Một enum thường mô tả **trạng thái**, còn chuyển trạng thái đúng hay sai có thể phụ thuộc trạng thái trước, quyền truy cập và điều kiện hệ thống. Có thể đặt điều kiện rõ ràng:

```java
static OrderStatus markPaid(OrderStatus current) {
    Objects.requireNonNull(current, "current");

    return switch (current) {
        case NEW -> OrderStatus.PAID;
        case PAID, SHIPPED, DELIVERED, CANCELLED ->
            throw new IllegalStateException("Không thể thanh toán khi trạng thái là " + current);
    };
}
```

Ví dụ dùng `Objects` của `java.util` như trong chương trình hoàn chỉnh. Với luồng nghiệp vụ phức tạp hơn, cần thiết kế quy tắc chuyển trạng thái có kiểm soát và kiểm thử riêng; một `switch` chỉ là cách biểu diễn quyết định, không tự bảo đảm giao dịch hoặc tính nhất quán dữ liệu.

## 7. Khi nào nên dùng switch, khi nào đặt hành vi vào enum?

`switch (enum)` phù hợp khi **một chức năng cần quyết định theo tập trạng thái cố định**, ví dụ chuyển trạng thái sang nhãn hiển thị, mã màu, mức ưu tiên, nhánh điều khiển hoặc hành động kế tiếp.

| Tình huống | Cách tiếp cận phù hợp | Lý do |
| --- | --- | --- |
| Ánh xạ trạng thái thành một kết quả | `switch expression` | Ngắn, rõ kiểu kết quả, kiểm tra đủ hằng |
| Chạy một hành động theo trạng thái | `switch statement` dạng `->` | Không rơi qua nhánh, dễ theo dõi luồng |
| Đọc mã viết từ Java 5 | `case ...:` với `break` | Hiểu chính xác luồng thực thi và fall-through |
| Cùng một hành vi luôn gắn với chính enum đó | Cân nhắc trường/phương thức trong enum | Tránh lặp lại `switch` cùng một quy tắc ở nhiều nơi |
| Có quá nhiều điều kiện phụ thuộc ngữ cảnh | Cân nhắc tách quy tắc nghiệp vụ thành lớp/phương thức riêng | Giữ điều kiện đủ rõ, dễ kiểm thử và bảo trì |

Ví dụ, nếu mỗi giá trị `OrderStatus` luôn có một nhãn cố định, có thể lưu nhãn ngay trong enum. Nhưng nếu nhiều màn hình cần nhãn khác nhau, một hàm ánh xạ theo ngữ cảnh với `switch expression` vẫn là lựa chọn rõ ràng.

**Không nên tạo `switch` khổng lồ** vừa xác thực quyền, thay đổi cơ sở dữ liệu, gọi mạng, gửi thông báo và ghi log trong một nhánh. Hãy đưa phần xử lý thực tế vào các hàm có tên rõ nghĩa, để `switch` thể hiện quyết định chính.

## 8. Bài tập tự kiểm tra

Cho enum và hai phương thức:

```java
enum Priority {
    LOW, MEDIUM, HIGH, CRITICAL
}

static int retryLimit(Priority priority) {
    return switch (priority) {
        case LOW, MEDIUM -> 3;
        case HIGH -> 1;
        case CRITICAL -> 0;
    };
}

static void notify(Priority priority) {
    switch (priority) {
        case CRITICAL -> System.out.println("Gọi trực");
        case HIGH -> System.out.println("Thông báo gấp");
        case MEDIUM, LOW -> System.out.println("Theo dõi");
    }
}
```

Hãy tự trả lời:

1. `retryLimit(Priority.MEDIUM)` trả về bao nhiêu? Vì sao nhánh `LOW, MEDIUM` không cần `break`?
2. `notify(Priority.CRITICAL)` in gì? Phương thức này có giá trị trả về không?
3. Nếu bổ sung `BLOCKER` vào `Priority`, phương thức nào gây lỗi biên dịch do thiếu nhánh? Cách cập nhật đúng là gì?
4. Vì sao việc thay `switch (priority)` bằng `switch (priority.ordinal())` làm đoạn mã khó bảo trì?

**Đáp án:**

1. Trả về `3`. Nhánh mũi tên `->` không có fall-through.
2. In `Gọi trực`. `notify` trả về `void` và dùng `switch statement`.
3. `retryLimit` thiếu trường hợp trong `switch expression` nên biên dịch lại sẽ báo lỗi. Bổ sung `case BLOCKER -> ...` sau khi xác định chính sách retry. `notify` là `switch statement` thông thường nên có thể không báo lỗi, nhưng cũng phải cập nhật hành vi.
4. `ordinal()` gắn logic với thứ tự khai báo. Thêm hoặc đổi thứ tự hằng khiến các con số mang ý nghĩa khác, còn nhãn `case HIGH`, `case LOW` thể hiện trực tiếp ý định và được trình biên dịch kiểm tra.

## 9. Tài liệu tham khảo

- [JLS, chương 14 — The switch Statement](https://docs.oracle.com/javase/specs/jls/se25/html/jls-14.html#jls-14.11): cú pháp và ngữ nghĩa câu lệnh `switch`.
- [JLS, chương 15 — Switch Expressions](https://docs.oracle.com/javase/specs/jls/se25/html/jls-15.html#jls-15.28): biểu thức `switch` và điều kiện bao phủ các trường hợp.
- [OpenJDK JEP 361 — Switch Expressions](https://openjdk.org/jeps/361): tính năng được chuẩn hóa trong Java 14.
- [OpenJDK JEP 441 — Pattern Matching for switch](https://openjdk.org/jeps/441): cập nhật Java 21, bao gồm cách xử lý `null` trong `switch`.

**Ghi nhớ:** Khi làm việc với enum, hãy dùng `switch` trực tiếp trên kiểu enum. Ưu tiên nhánh `->` để tránh fall-through và `switch expression` khi cần tạo giá trị; dùng cú pháp cũ khi đọc mã Java 5. Chú ý giá trị `null`, độ đầy đủ của các trường hợp và tác động khi bộ hằng enum thay đổi.
