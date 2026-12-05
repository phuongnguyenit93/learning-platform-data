# Kiểu liệt kê và mô hình tập giá trị hữu hạn trong Java

## 1. Vấn đề cần giải quyết

Trong hệ thống thực tế, nhiều thuộc tính chỉ được phép nhận **một giá trị trong một tập lựa chọn hữu hạn**:

- Trạng thái đơn hàng: `CREATED`, `PAID`, `SHIPPED`, `DELIVERED`, `CANCELLED`.
- Mức độ ưu tiên: `LOW`, `MEDIUM`, `HIGH`.
- Loại phép tính hoặc phương thức xác thực được hệ thống hỗ trợ.

Nếu dùng `String`, lập trình viên có thể vô tình viết `"SHPPED"` thay vì `"SHIPPED"`. Nếu dùng các hằng số `int`, ta có thể truyền nhầm một số hoàn toàn không hợp lệ hoặc nhầm giữa hai nhóm hằng số. Cả hai cách đều khiến lỗi chỉ lộ ra khi chương trình chạy.

**`enum`**, được Java giới thiệu từ Java 5 và vẫn được sử dụng rộng rãi trong Java hiện đại, giúp đặt tên và tạo kiểu riêng cho tập giá trị đó:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    DELIVERED,
    CANCELLED
}
```

```java
OrderStatus status = OrderStatus.PAID;

if (status == OrderStatus.PAID) {
    System.out.println("Đơn hàng đã được thanh toán");
}

// Không biên dịch: "PAID" là String, không phải OrderStatus.
// OrderStatus invalid = "PAID";
```

Có thể hình dung kiểu `OrderStatus` biểu diễn tập `{CREATED, PAID, SHIPPED, DELIVERED, CANCELLED}`. Mỗi biến kiểu `OrderStatus` chứa một phần tử của tập này (hoặc `null` đối với biến tham chiếu chưa được ràng buộc không-null). Nhờ đó, **compiler kiểm tra kiểu**, IDE gợi ý các giá trị hợp lệ và mã nguồn diễn đạt rõ ngữ nghĩa nghiệp vụ.

> **Phạm vi bài:** Tập trung vào những đặc điểm của enum từ Java 5 vẫn hữu ích: định nghĩa miền giá trị đóng, gắn dữ liệu/hành vi, kiểm tra đầy đủ với `switch`, biểu diễn tập con bằng `EnumSet`, ánh xạ bằng `EnumMap`, và thiết kế an toàn khi tích hợp API hoặc lưu trữ. Ví dụ dùng cú pháp Java hiện đại ở nơi phù hợp và ghi rõ khi tính năng xuất hiện sau Java 5.

## 2. Enum là một kiểu riêng, không chỉ là nhóm hằng số

Mỗi khai báo `enum` tạo ra một **kiểu tham chiếu** riêng. Mỗi tên như `OrderStatus.PAID` là một thể hiện duy nhất của kiểu đó trong phạm vi class loader tương ứng. Java tạo và quản lý các thể hiện này; không thể dùng `new OrderStatus()` để tạo thêm giá trị.

| Đặc điểm | Ý nghĩa khi thiết kế |
|---|---|
| Tập hằng số được khai báo trước | Các trường hợp hợp lệ hiện rõ trong mã nguồn. |
| Kiểu mạnh | Không thể gán `PaymentStatus` cho biến `OrderStatus` dù hai enum có hằng số trùng tên. |
| Đồng nhất thể hiện | Có thể so sánh hai giá trị của cùng enum bằng `==` hoặc `!=`. |
| Hỗ trợ thuộc tính và phương thức | Một giá trị vừa có tên, vừa có metadata hoặc hành vi theo nghiệp vụ. |
| Tích hợp với `switch`, `EnumSet`, `EnumMap` | Dễ diễn đạt phân nhánh, tập quyền và bảng ánh xạ. |

Một enum kế thừa ngầm định từ `java.lang.Enum<E>`, nên có sẵn một số phương thức:

```java
OrderStatus status = OrderStatus.SHIPPED;

System.out.println(status.name());     // SHIPPED
System.out.println(status.ordinal());  // 2, tính từ 0 theo thứ tự khai báo

OrderStatus parsed = OrderStatus.valueOf("PAID");
OrderStatus[] all = OrderStatus.values();

System.out.println(parsed == OrderStatus.PAID); // true
System.out.println(all.length);                 // 5
```

Phân biệt chức năng của các phương thức:

- `name()` trả về **đúng tên hằng số** khai báo trong mã.
- `valueOf(String)` tìm hằng số theo đúng tên, **phân biệt chữ hoa/chữ thường**; tên không tồn tại gây `IllegalArgumentException`, đối số `null` gây `NullPointerException`.
- `values()` trả về mảng chứa các giá trị theo thứ tự khai báo; có thể dùng để duyệt, và mỗi lần gọi nhận một mảng mới.
- `ordinal()` trả về vị trí khai báo, **chỉ nên dùng khi thực sự cần vị trí nội bộ**. Chèn hoặc sắp xếp lại hằng số làm thay đổi vị trí này, vì vậy không dùng nó làm mã nghiệp vụ, ID database hay định dạng trao đổi.
- `toString()` mặc định trả về tên hằng số, nhưng enum có thể ghi đè để hiển thị. Không mặc định xem `toString()` là một mã lưu trữ ổn định.

Hằng số enum có thể được truyền vào phương thức, trả về từ phương thức, sử dụng làm khóa map hoặc là thành phần của object giống những kiểu tham chiếu khác.

## 3. Gắn dữ liệu nghiệp vụ và giữ enum bất biến

Giá trị enum thường cần nhiều thông tin hơn tên hằng số. Ví dụ trạng thái thanh toán có **mã giao tiếp ổn định** và cho biết quy trình đã kết thúc hay chưa:

```java
import java.util.Objects;

public enum PaymentStatus {
    PENDING("pending", false),
    PAID("paid", true),
    FAILED("failed", true),
    CANCELLED("cancelled", true);

    private final String externalCode;
    private final boolean terminal;

    PaymentStatus(String externalCode, boolean terminal) {
        this.externalCode = externalCode;
        this.terminal = terminal;
    }

    public String externalCode() {
        return externalCode;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public static PaymentStatus fromExternalCode(String code) {
        Objects.requireNonNull(code, "code");

        for (PaymentStatus status : values()) {
            if (status.externalCode.equals(code)) {
                return status;
            }
        }

        throw new IllegalArgumentException(
                "Unsupported payment status: " + code);
    }
}
```

Ví dụ sử dụng:

```java
PaymentStatus status = PaymentStatus.fromExternalCode("paid");
System.out.println(status == PaymentStatus.PAID); // true
System.out.println(status.isTerminal());          // true
System.out.println(status.externalCode());        // paid
```

**Lý do thiết kế:**

1. Các đối tượng `PaymentStatus` tồn tại chung trong toàn ứng dụng. Thuộc tính `private final` giúp mỗi giá trị có metadata ổn định, tránh việc một luồng hoặc một request sửa dữ liệu rồi ảnh hưởng tới tất cả request khác.
2. Constructor enum không thể được gọi từ mã bên ngoài để tạo một trạng thái tùy ý. Giá trị được khởi tạo cùng các hằng số.
3. Mã `externalCode` tách riêng khỏi `name()`: nếu đổi tên Java để cải thiện mã nguồn, ta vẫn có thể giữ nguyên hợp đồng trao đổi dữ liệu.
4. `fromExternalCode` định nghĩa cách hệ thống xử lý mã lạ: **từ chối rõ ràng** bằng exception. Với dữ liệu đến từ hệ thống ngoài, có thể chọn chính sách khác (ví dụ trả về `Optional<PaymentStatus>`), nhưng không nên âm thầm coi mã không nhận diện là một trạng thái hợp lệ.

Với enum nhỏ và việc phân tích mã không thường xuyên, duyệt `values()` đơn giản và rõ ràng. Nếu lookup diễn ra rất nhiều lần, có thể tạo một `Map<String, PaymentStatus>` bất biến để tra nhanh, đồng thời kiểm tra mã trùng khi khởi tạo.

Lưu ý: `final` chỉ ngăn **gán lại tham chiếu**. Nếu trường `final` chứa `List` hoặc `Map` có thể thay đổi thì object chưa chắc bất biến; cần sao chép phòng vệ và dùng collection không thể sửa. Tránh lưu biến đếm, session, thời điểm request hoặc dữ liệu của người dùng trong các hằng số enum.

## 4. Đưa hành vi đúng chỗ

Enum có thể có phương thức bình thường hoặc mỗi hằng số có cách cài đặt khác nhau. Điều này hữu ích khi tất cả lựa chọn tạo thành một tập đóng và mỗi lựa chọn có một quy tắc riêng.

```java
public enum ArithmeticOperation {
    ADD {
        @Override
        public int apply(int left, int right) {
            return Math.addExact(left, right);
        }
    },
    MULTIPLY {
        @Override
        public int apply(int left, int right) {
            return Math.multiplyExact(left, right);
        }
    };

    public abstract int apply(int left, int right);
}
```

```java
int result = ArithmeticOperation.ADD.apply(4, 5); // 9
```

Mỗi hằng số hiện thực cùng một hợp đồng `apply`; phía gọi không cần tự phân nhánh `if/else` để chọn phép toán. `Math.addExact` và `Math.multiplyExact` (có từ Java 8) báo lỗi khi tràn số nguyên thay vì trả về kết quả sai âm thầm.

Tuy nhiên, **không phải hành vi nào cũng nên đưa vào enum**. Khi logic cần repository, giao dịch, API bên ngoài hoặc nhiều phụ thuộc thay đổi thường xuyên, nên đặt phần xử lý trong một service/strategy phù hợp. Enum có thể đóng vai trò **khóa lựa chọn** để service quyết định chiến lược; tránh biến mỗi hằng số thành nơi chứa toàn bộ nghiệp vụ.

## 5. Phân nhánh đầy đủ bằng switch

Khi một hành động phụ thuộc vào **một** trạng thái, `switch` thể hiện rõ các trường hợp của tập hữu hạn:

```java
public static String describe(OrderStatus status) {
    return switch (status) {
        case CREATED -> "Đơn mới";
        case PAID -> "Đã thanh toán";
        case SHIPPED -> "Đang vận chuyển";
        case DELIVERED -> "Đã giao";
        case CANCELLED -> "Đã hủy";
    };
}
```

Đây là **switch expression** (được chuẩn hóa từ Java 14), có thể dùng trong Java 17 trở lên. Với `switch` trên enum, không cần viết `OrderStatus.PAID` tại từng nhánh; `case PAID` là đủ.

Điểm có ích của switch expression là **tính đầy đủ**: compiler yêu cầu các trường hợp của enum phải được xử lý hoặc có `default`. Trong ví dụ, việc không có `default` giúp phát hiện tại lúc biên dịch nguồn khi thêm một hằng số mới mà chưa cập nhật nhánh xử lý. Khi các hằng số có ý nghĩa nghiệp vụ khác nhau, đây thường là tín hiệu tốt hơn so với một `default` chung che khuất trường hợp mới.

Với giá trị `status == null`, ví dụ sẽ phát sinh `NullPointerException`. Thiết kế API nên quy định rõ `null` có hợp lệ không; có thể dùng `Objects.requireNonNull(status)` tại ranh giới phương thức. Không coi `null` là một trạng thái enum.

**Khi nào dùng cách nào?** Nếu quy tắc là một thuộc tính tự nhiên, cố định của từng hằng số (như `isTerminal()`), có thể đặt trong enum. Nếu câu hỏi mang tính ngữ cảnh của một use case (như câu chữ trên UI hay quyền của người đang đăng nhập), một `switch` trong tầng ứng dụng thường dễ bảo trì hơn.

## 6. Một giá trị hay một tập giá trị: EnumSet

`OrderStatus` biểu diễn **một** trạng thái tại một thời điểm. Nhưng có những thuộc tính cho phép **nhiều lựa chọn cùng tồn tại**, chẳng hạn các quyền đang được cấp. Khi đó, `EnumSet<E>` thuộc `java.util` là collection chuyên dụng cho phần tử enum:

```java
import java.util.EnumSet;

enum Permission {
    READ, WRITE, EXPORT, AUDIT
}

EnumSet<Permission> permissions =
        EnumSet.of(Permission.READ, Permission.EXPORT);

boolean canExport = permissions.contains(Permission.EXPORT); // true
permissions.add(Permission.AUDIT);
permissions.remove(Permission.READ);

EnumSet<Permission> all = EnumSet.allOf(Permission.class);
EnumSet<Permission> none = EnumSet.noneOf(Permission.class);
EnumSet<Permission> copy = EnumSet.copyOf(permissions);
```

Giải thích:

- `EnumSet.of(...)` tạo một tập con; cùng một quyền không thể xuất hiện hai lần.
- `EnumSet.allOf(...)` và `noneOf(...)` tạo tập đầy đủ và tập rỗng; có thể dùng cùng `add`, `remove`, `contains`.
- Thứ tự duyệt theo **thứ tự khai báo** của hằng số. Đừng dựa vào thứ tự đó như thứ tự trình bày nghiệp vụ nếu nó có thể đổi.
- `EnumSet` rất gọn và hiệu quả cho tập các giá trị enum, phù hợp hơn việc tự xử lý cờ bit bằng số nguyên. Nó **có thể thay đổi**, nên khi dùng làm cấu hình hoặc trả về từ API cần cân nhắc sao chép và bảo vệ khỏi thay đổi ngoài ý muốn.
- `EnumSet` không chứa `null`; các thao tác thêm `null` bị từ chối.

Phân biệt rõ hai mô hình:

| Nhu cầu | Biểu diễn gợi ý |
|---|---|
| Một đơn hàng có đúng một trạng thái hiện tại | `OrderStatus` |
| Một tài khoản có thể có nhiều quyền | `EnumSet<Permission>` |
| Cần một bảng gắn dữ liệu theo từng trạng thái | `EnumMap<OrderStatus, V>` |

## 7. Dùng enum làm khóa với EnumMap

`EnumMap<K, V>` tối ưu cho trường hợp **mọi khóa đều thuộc cùng một enum**. Nó cho phép biểu diễn các quy tắc gắn với trạng thái mà không phải ghép chuỗi để làm khóa:

```java
import java.util.EnumMap;

EnumMap<OrderStatus, String> labels =
        new EnumMap<>(OrderStatus.class);

labels.put(OrderStatus.CREATED, "Mới tạo");
labels.put(OrderStatus.PAID, "Đã thanh toán");
labels.put(OrderStatus.SHIPPED, "Đang giao");
labels.put(OrderStatus.DELIVERED, "Hoàn tất");
labels.put(OrderStatus.CANCELLED, "Đã hủy");

System.out.println(labels.get(OrderStatus.PAID)); // Đã thanh toán
```

`EnumMap` chỉ nhận khóa enum thuộc kiểu đã khai báo, không cho phép khóa `null`, và duyệt khóa theo thứ tự khai báo. **Giá trị** có thể là `null` nên `get(key) == null` không đủ để phân biệt khóa không tồn tại với khóa có giá trị null; nếu cần, dùng thêm `containsKey(key)`.

`EnumMap` thích hợp với cấu hình, giá hiển thị, thời hạn xử lý hoặc bảng handler theo trạng thái. Đây vẫn là một `Map` có thể thay đổi; nếu đưa ra ngoài ranh giới module, hãy cân nhắc cung cấp bản sao hoặc một view chỉ đọc.

## 8. Enum và mô hình máy trạng thái hữu hạn

Một hệ thống thường không chỉ quan tâm **các trạng thái nào tồn tại** mà còn quan tâm **được phép chuyển giữa những trạng thái nào**. Enum diễn đạt miền trạng thái; một hàm riêng mô tả các cạnh chuyển hợp lệ.

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED
    SUBMITTED --> APPROVED
    SUBMITTED --> REJECTED
```

```java
public enum ReviewStatus {
    DRAFT,
    SUBMITTED,
    APPROVED,
    REJECTED;

    public boolean canTransitionTo(ReviewStatus next) {
        return switch (this) {
            case DRAFT -> next == SUBMITTED;
            case SUBMITTED -> next == APPROVED || next == REJECTED;
            case APPROVED, REJECTED -> false;
        };
    }
}
```

```java
ReviewStatus current = ReviewStatus.SUBMITTED;

if (!current.canTransitionTo(ReviewStatus.APPROVED)) {
    throw new IllegalStateException("Invalid status transition");
}
```

Phương thức `canTransitionTo` là quy tắc **thuần**: chỉ kiểm tra cặp trạng thái hiện tại và tiếp theo, không tự ghi database. Khi cập nhật trạng thái thật, application service vẫn phải kiểm tra quyền, điều kiện nghiệp vụ và xử lý tranh chấp đồng thời nếu nhiều request cùng thay đổi một bản ghi. Một enum không tự bảo đảm tính nguyên tử của thao tác cập nhật.

Nếu các chuyển trạng thái thay đổi theo cấu hình hoặc phụ thuộc nhiều loại tác nhân, nên tách quy tắc sang một thành phần chuyên trách thay vì gắn tất cả vào enum.

## 9. Ranh giới API, dữ liệu lưu trữ và khả năng phát triển

Giá trị enum có thể là một phần của hợp đồng Java nội bộ hoặc dữ liệu giao tiếp giữa nhiều hệ thống. Hai tình huống này cần cách xử lý khác nhau.

**Trong cùng một ứng dụng Java:** ưu tiên truyền trực tiếp kiểu enum, chẳng hạn `updateStatus(OrderStatus next)`. Compiler giúp ngăn lỗi truyền sai kiểu.

**Khi trao đổi JSON, thông điệp, dữ liệu database:** cần chọn rõ biểu diễn ngoài và cách chuyển đổi:

```java
String storedCode = PaymentStatus.PAID.externalCode(); // "paid"
PaymentStatus restored = PaymentStatus.fromExternalCode(storedCode);
```

Một số nguyên tắc ổn định hợp đồng:

1. **Không lưu `ordinal()`.** Thêm, xóa hoặc đổi thứ tự hằng số có thể khiến số cũ mang nghĩa mới.
2. **Cân nhắc `name()` khi dữ liệu đi ra ngoài mã nguồn.** Tên hằng số dễ dùng nhưng việc đổi tên sẽ ảnh hưởng payload hoặc bản ghi đã lưu. Dùng mã tường minh như `externalCode` nếu cần vòng đời độc lập.
3. **Quy định cách xử lý giá trị chưa biết.** Người nhận API có thể chưa được nâng cấp khi phía gửi thêm trạng thái mới. Xác định rõ: từ chối, trả lỗi có cấu trúc, hay ánh xạ sang trạng thái `UNKNOWN` khi nghiệp vụ thực sự chấp nhận. Không tự động biến mọi giá trị lỗi thành `UNKNOWN` nếu điều đó che mất lỗi dữ liệu.
4. **Phân biệt tên, nhãn hiển thị và mã trao đổi.** Nhãn tiếng Việt hoặc văn bản từ `toString()` có thể được bản địa hóa hoặc thay đổi theo sản phẩm; không nên dùng làm khóa ổn định.
5. **Cấu hình serializer/ORM theo hợp đồng thực tế.** Ví dụ, JPA `@Enumerated(EnumType.STRING)` lưu **tên hằng số**, chứ không tự sử dụng `externalCode`. Muốn lưu mã riêng cần bộ chuyển đổi thích hợp (ví dụ `AttributeConverter`).

Việc **thêm một hằng số enum** là thay đổi về tập giá trị nghiệp vụ. Các điểm sử dụng cần được xem xét lại: `switch`, kiểm tra chuyển trạng thái, quyền truy cập, mapping DB và client API. Đừng giả định thêm hằng số là thay đổi tương thích với mọi phía sử dụng.

## 10. Khi nào nên và không nên chọn enum?

| Phù hợp với enum | Nên cân nhắc cách khác |
|---|---|
| Loại bản tin, vai trò xử lý, độ ưu tiên có danh mục do mã nguồn kiểm soát | Danh mục sản phẩm, địa điểm, đối tác do người dùng hoặc quản trị viên thêm thường xuyên |
| Quy trình có một tập trạng thái hữu hạn, rõ ràng | Các trạng thái do plugin động hoặc dịch vụ bên ngoài định nghĩa tùy ý |
| Quy tắc theo lựa chọn đủ nhỏ và ổn định | Đối tượng có vòng đời riêng, dữ liệu thay đổi, phải lưu hoặc quản lý độc lập |
| Tập các quyền cố định cần kết hợp bằng `EnumSet` | Hệ thống quyền động có điều kiện, phạm vi và chính sách phức tạp |

**Những lỗi thường gặp:**

- Dùng `ordinal()` làm ID hoặc giá trị giao tiếp vì hiện tại nó có vẻ ngắn gọn.
- Giữ dữ liệu thay đổi theo request trong một trường của enum, khiến toàn bộ chương trình cùng chia sẻ trạng thái.
- Gọi `valueOf()` trực tiếp trên dữ liệu đầu vào mà không xác định cách báo lỗi với giá trị không hợp lệ.
- Mặc định `null` là một trường hợp enum và quên thiết kế xử lý ở ranh giới.
- Dùng một enum quá lớn để gom nhiều miền giá trị khác nhau; nên đặt tên kiểu theo đúng một khái niệm nghiệp vụ.
- Dùng `EnumSet` để biểu diễn trạng thái **chỉ được có một giá trị**, hoặc dùng một enum đơn để diễn đạt **nhiều lựa chọn đồng thời**.
- Phụ thuộc vào thứ tự `values()` cho thứ tự ưu tiên nghiệp vụ, dù thứ tự khai báo có thể đổi.

## 11. Bài tập vận dụng

**Tình huống:** Một dịch vụ kiểm duyệt tài liệu có bốn trạng thái: `DRAFT`, `SUBMITTED`, `APPROVED`, `REJECTED`. Khi mới tạo, tài liệu là `DRAFT`; người viết chỉ được nộp từ `DRAFT`; người duyệt được chấp thuận hoặc từ chối từ `SUBMITTED`.

Hãy thực hiện lần lượt:

1. Khai báo `enum ReviewStatus` và viết `canTransitionTo(ReviewStatus next)` trả về `true` chỉ với ba cạnh chuyển hợp lệ. Đối chiếu với ví dụ ở mục 8.
2. Viết `switch expression` để hiển thị thông báo cho cả bốn trạng thái; cố ý thêm trạng thái `ARCHIVED` để quan sát compiler yêu cầu xử lý trường hợp mới khi biên dịch lại.
3. Khai báo `enum ReviewerPermission { VIEW, SUBMIT, APPROVE, REJECT }`. Dùng `EnumSet` biểu diễn những quyền một vai trò được phép thực hiện và kiểm tra `contains(APPROVE)`.
4. Gắn mã ngoài ổn định (`"draft"`, `"submitted"`, `"approved"`, `"rejected"`) cho từng trạng thái. Viết hàm chuyển từ mã sang enum và kiểm thử hành vi khi mã không tồn tại.

**Tiêu chí tự kiểm tra:** Các trường hợp hợp lệ được biểu diễn trực tiếp bằng kiểu enum; không có magic string trong logic trạng thái; không dùng `ordinal()` để lưu trữ; enum không chứa dữ liệu mutable của từng request; việc thêm trạng thái mới buộc người phát triển rà soát các nhánh xử lý.

## 12. Ghi nhớ

Enum là cách mô hình hóa một **miền giá trị hữu hạn, được kiểm soát bởi mã nguồn** với tính an toàn kiểu. Khi cần một giá trị, dùng chính kiểu enum; khi cần một tập các giá trị, dùng `EnumSet`; khi cần ánh xạ từ enum sang dữ liệu, dùng `EnumMap`. Đặt metadata bất biến và hành vi nhỏ, ổn định gần hằng số; giữ logic phụ thuộc ngữ cảnh trong tầng ứng dụng. Tại ranh giới hệ thống, xác định mã trao đổi và chính sách xử lý giá trị không hợp lệ thay vì phụ thuộc vào `ordinal()` hoặc vào tên Java có thể được đổi.

**Tài liệu chuẩn để tra cứu sâu hơn:**

- [Java API — `Enum`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Enum.html)
- [Java API — `EnumSet`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumSet.html)
- [Java API — `EnumMap`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/EnumMap.html)
- [Java Language Specification — Enum Classes](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.9)
