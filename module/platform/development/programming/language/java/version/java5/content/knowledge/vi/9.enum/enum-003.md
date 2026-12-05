# Trường dữ liệu, hàm tạo và phương thức trong enum

`enum` (kiểu liệt kê) được đưa vào Java từ phiên bản 5 và vẫn là công cụ quan trọng trong Java hiện đại. Một `enum` không chỉ là danh sách các tên hằng số: **mỗi hằng enum là một đối tượng có kiểu xác định**, có thể mang dữ liệu riêng, được khởi tạo bằng hàm tạo và cung cấp các phương thức mô tả quy tắc nghiệp vụ.

Bài thuộc chương **Enum** của module **JAVA_VERSION_JAVA5**. Mục tiêu là xây dựng enum có dữ liệu và hành vi rõ ràng, tận dụng được cú pháp Java 5 cùng các API `EnumSet`, `EnumMap`, `switch`, generics vẫn được dùng rộng rãi. Các ví dụ ưu tiên cách tổ chức còn phù hợp hiện nay: trạng thái bất biến, tên định danh ổn định, kiểm soát đầu vào và tránh phụ thuộc vào thứ tự khai báo.

## 1. Từ tập hợp hằng số đến kiểu có dữ liệu và hành vi

Một enum cơ bản:

~~~java
enum OrderStatus {
    CREATED,
    PAID,
    SHIPPED,
    COMPLETED,
    CANCELLED
}
~~~

Mỗi tên như `OrderStatus.PAID` là một đối tượng thuộc kiểu `OrderStatus`. So với các hằng `int` hoặc `String` tách rời, enum cho phép trình biên dịch kiểm tra kiểu và chỉ chấp nhận các giá trị đã khai báo.

Khi cần biểu diễn thêm mã dữ liệu, nhãn hiển thị hoặc quy tắc chuyển trạng thái, có thể đặt **trường dữ liệu (fields)**, **hàm tạo (constructor)** và **phương thức (methods)** ngay trong enum:

~~~mermaid
classDiagram
    class OrderStatus {
      <<enumeration>>
      CREATED
      PAID
      SHIPPED
      COMPLETED
      CANCELLED
      -String code
      -String label
      -boolean terminal
      +getCode() String
      +getLabel() String
      +isTerminal() boolean
      +canTransitionTo(OrderStatus) boolean
      +fromCode(String) OrderStatus
    }
~~~

Hãy xem enum như một kiểu miền (*domain type*) thể hiện tập giá trị hợp lệ và hành vi của chúng. Không phải mọi danh sách chuỗi đều cần enum: enum phù hợp khi tập giá trị tương đối cố định và được quản lý bởi mã nguồn.

## 2. Khai báo trường và hàm tạo trong enum

Ví dụ đầy đủ dưới đây mô tả vòng đời đơn hàng. Mã `code` dùng để giao tiếp với dữ liệu bên ngoài, `label` phục vụ minh họa hiển thị và `terminal` cho biết trạng thái kết thúc.

~~~java
public enum OrderStatus {
    CREATED("CRT", "Đã tạo", false),
    PAID("PAY", "Đã thanh toán", false),
    SHIPPED("SHP", "Đang giao", false),
    COMPLETED("CMP", "Hoàn tất", true),
    CANCELLED("CXL", "Đã hủy", true);

    private final String code;
    private final String label;
    private final boolean terminal;

    OrderStatus(String code, String label, boolean terminal) {
        if (code == null || code.length() == 0 || label == null) {
            throw new IllegalArgumentException("Thông tin trạng thái không hợp lệ");
        }
        this.code = code;
        this.label = label;
        this.terminal = terminal;
    }

    public String getCode() {
        return code;
    }

    public String getLabel() {
        return label;
    }

    public boolean isTerminal() {
        return terminal;
    }

    public boolean canTransitionTo(OrderStatus next) {
        if (next == null) {
            return false;
        }

        switch (this) {
            case CREATED:
                return next == PAID || next == CANCELLED;
            case PAID:
                return next == SHIPPED || next == CANCELLED;
            case SHIPPED:
                return next == COMPLETED;
            case COMPLETED:
            case CANCELLED:
                return false;
            default:
                throw new IllegalStateException(
                    "Chưa xử lý trạng thái: " + name()
                );
        }
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException("Mã trạng thái không tồn tại: " + code);
    }
}
~~~

Đây là một enum tự chứa và có thể biên dịch từ Java 5. Các phần cần chú ý:

1. **Mỗi hằng gọi hàm tạo:** `CREATED("CRT", "Đã tạo", false)` truyền ba đối số cho `OrderStatus(String, String, boolean)`. Hàm tạo này được Java gọi khi tạo các hằng enum, không phải mỗi khi một biến tham chiếu đến chúng.
2. **Dấu chấm phẩy sau danh sách hằng:** khi enum có trường, hàm tạo hoặc phương thức ở phía sau, kết thúc danh sách hằng bằng `;`.
3. **Trường `private final`:** mỗi đối tượng giữ giá trị của riêng nó và không đổi sau khởi tạo. Có thể đọc dữ liệu bằng getter nhưng không cung cấp setter.
4. **Hàm tạo kiểm tra bất biến:** đảm bảo mọi hằng khi được tạo đều có mã và nhãn hợp lệ.
5. **Phương thức instance:** `getCode()`, `isTerminal()` và `canTransitionTo(...)` chạy trên một hằng cụ thể; `this` trong `canTransitionTo` là trạng thái hiện tại.
6. **Phương thức static:** `fromCode(...)` tra cứu một hằng theo mã bên ngoài, không gắn với một hằng cụ thể.

Ví dụ sử dụng:

~~~java
OrderStatus current = OrderStatus.fromCode("PAY");

System.out.println(current);              // PAID
System.out.println(current.getCode());    // PAY
System.out.println(current.getLabel());   // Đã thanh toán
System.out.println(current.isTerminal()); // false

boolean allowed = current.canTransitionTo(OrderStatus.SHIPPED);
System.out.println(allowed);              // true

System.out.println(
    OrderStatus.COMPLETED.canTransitionTo(OrderStatus.CREATED)
); // false
~~~

Cách làm này gom **dữ liệu và quy tắc liên quan đến trạng thái** trong một kiểu, giúp các lớp dịch vụ không phải lặp lại chuỗi điều kiện rải rác. Tuy nhiên, các quy trình lớn có nhiều tác nhân, quyền và điều kiện theo thời gian có thể cần lớp dịch vụ hoặc mô hình state machine riêng; không nên ép toàn bộ logic ứng dụng vào enum.

## 3. Quy tắc của constructor trong enum

Hàm tạo enum có những ràng buộc khác lớp thông thường:

| Quy tắc | Ý nghĩa thực tế |
|---|---|
| Constructor không được khai báo `public` hoặc `protected` | Chỉ các hằng được định nghĩa trong enum mới là các instance hợp lệ |
| Có thể viết `private` hoặc bỏ modifier | Constructor không thể được gọi từ bên ngoài enum |
| Không dùng `new OrderStatus(...)` | Java tự tạo số lượng instance tương ứng với các hằng |
| Enum ngầm kế thừa `java.lang.Enum` | Không thể `extends` thêm một lớp khác |
| Enum có thể `implements` interface | Có thể cung cấp hợp đồng hành vi chung |
| Constructor có thể nạp chồng (overload) | Các hằng có thể dùng những bộ tham số hợp lệ khác nhau |
| Các hằng được khởi tạo theo thứ tự khai báo | Không nên phụ thuộc vào chi tiết khởi tạo để tạo side effect |

Ví dụ nạp chồng constructor:

~~~java
enum RetryPolicy {
    NONE(0),
    QUICK(2, 100),
    CAUTIOUS(3, 500);

    private final int maxRetries;
    private final int delayMillis;

    RetryPolicy(int maxRetries) {
        this(maxRetries, 0);
    }

    RetryPolicy(int maxRetries, int delayMillis) {
        if (maxRetries < 0 || delayMillis < 0) {
            throw new IllegalArgumentException("Tham số không hợp lệ");
        }
        this.maxRetries = maxRetries;
        this.delayMillis = delayMillis;
    }

    public int getMaxRetries() {
        return maxRetries;
    }

    public int getDelayMillis() {
        return delayMillis;
    }
}
~~~

`NONE(0)` gọi constructor một tham số, rồi constructor đó ủy quyền bằng `this(maxRetries, 0)`. Các hằng khác gọi trực tiếp constructor hai tham số. Kiểu thiết kế này thích hợp khi nhiều hằng chia sẻ giá trị mặc định rõ ràng.

**Lưu ý thứ tự khởi tạo:** các đối tượng enum được tạo trước hầu hết các trường `static` do lập trình viên khai báo. Constructor và bộ khởi tạo instance của enum không được tham chiếu trực tiếp đến trường `static` của chính enum nếu đó không phải *constant variable*. Đừng cố lấy đối tượng từ một bản đồ tra cứu `static` ngay trong constructor. Hãy tạo bản đồ tra cứu sau khi các hằng đã khởi tạo.

## 4. Vì sao nên ưu tiên trường `private final`?

Một hằng enum chỉ có **một đối tượng đại diện cho mỗi tên hằng trong một lần nạp lớp**, nhưng điều đó không tự động khiến trạng thái bên trong nó bất biến.

Ví dụ cần tránh:

~~~java
enum Environment {
    PRODUCTION;

    private int requestCount;

    public void increaseRequestCount() {
        requestCount++;
    }
}
~~~

`Environment.PRODUCTION` ở đây chứa trạng thái có thể thay đổi và bị chia sẻ bởi tất cả nơi sử dụng. Đoạn `requestCount++` còn có vấn đề cạnh tranh dữ liệu khi nhiều luồng gọi đồng thời. Đối tượng enum không phải vị trí phù hợp để giữ bộ đếm của một request, phiên làm việc hoặc người dùng.

Thiết kế nên dùng:

- Trường `private final` chứa dữ liệu cấu hình cố định, thuộc tính hoặc đặc điểm riêng của hằng.
- Giá trị nguyên thủy, `String` và các đối tượng bất biến khác khi có thể.
- Một thành phần riêng để quản lý trạng thái biến động, ví dụ service, bộ đếm `AtomicInteger` hoặc đối tượng nghiệp vụ có vòng đời rõ ràng.

`final` chỉ ngăn gán lại tham chiếu; nó **không** tự bảo vệ nội dung của một `List` hoặc `Map` có thể thay đổi. Nếu một enum giữ tập hợp như vậy, phải tạo bản sao phòng vệ và cung cấp góc nhìn không thể sửa, hoặc chọn một cấu trúc bất biến phù hợp.

## 5. Phương thức instance: đưa hành vi sát dữ liệu

Trong ví dụ `OrderStatus`, `isTerminal()` trả về thuộc tính có sẵn; `canTransitionTo(...)` biểu diễn quy tắc khác nhau theo từng trạng thái. Đây là hai kiểu phương thức thường gặp:

- **Truy cập thuộc tính:** `getCode()`, `getLabel()`, `isTerminal()`. Dùng khi cần đọc dữ liệu cố định để hiển thị, ghi log hoặc ánh xạ.
- **Hành vi nghiệp vụ:** `canTransitionTo(...)`. Dùng khi mỗi giá trị có ý nghĩa và quy tắc riêng; đây thường là cách rõ ràng hơn so với việc các lớp gọi lặp lại `switch` trên enum.

So sánh:

~~~java
// Logic ở nơi sử dụng: dễ bị nhân bản nếu nhiều chỗ đều cần kiểm tra.
boolean canShip = current == OrderStatus.PAID;

// Logic gắn với enum: nơi sử dụng chỉ hỏi quy tắc đã được định nghĩa.
boolean allowed = current.canTransitionTo(OrderStatus.SHIPPED);
~~~

Phương thức có thể trả giá trị khác nhau tùy hằng mà không cần ghi đè `toString()` hay phụ thuộc vào `ordinal()`. Nếu điều kiện chuyển trạng thái còn phụ thuộc thông tin ngoài enum (quyền truy cập, số dư, ngày giao hàng), hãy truyền thông tin cần thiết một cách rõ ràng hoặc để lớp service phối hợp xử lý.

## 6. Mỗi hằng có thể triển khai hành vi riêng

Khi các hằng có thuật toán khác nhau, Java cho phép khai báo phương thức trừu tượng trong enum và cài đặt riêng trong phần thân từng hằng.

~~~java
enum MatchMode {
    EXACT {
        @Override
        public boolean matches(String text, String query) {
            return text.equals(query);
        }
    },
    PREFIX {
        @Override
        public boolean matches(String text, String query) {
            return text.startsWith(query);
        }
    },
    CONTAINS {
        @Override
        public boolean matches(String text, String query) {
            return text.contains(query);
        }
    };

    public abstract boolean matches(String text, String query);
}
~~~

Sử dụng:

~~~java
MatchMode mode = MatchMode.PREFIX;

System.out.println(mode.matches("Java 5 và hiện đại", "Java")); // true
System.out.println(
    MatchMode.EXACT.matches("Java", "java")
); // false: so sánh phân biệt chữ hoa/chữ thường
~~~

Trong ví dụ, `text` và `query` được yêu cầu khác `null`. Nếu đây là đầu vào bên ngoài, hãy kiểm tra trước khi gọi hoặc định nghĩa rõ chính sách xử lý `null`.

Kiểu này giúp loại bỏ `switch` dài khi mỗi hằng thực sự có thuật toán khác nhau. Đổi lại, nếu logic phức tạp hoặc cần nhiều phụ thuộc bên ngoài, có thể phù hợp hơn khi dùng interface và các lớp strategy độc lập. Với tập lựa chọn nhỏ, cố định, constant-specific method vẫn là cách viết gọn và có kiểu an toàn.

**Phân biệt hai tình huống:** nếu hằng chỉ khác nhau về một giá trị cấu hình, dùng trường và constructor là đủ; nếu hằng cần thực thi thuật toán khác nhau, cân nhắc override phương thức ngay trong từng hằng.

## 7. Phương thức static: tra cứu và chuyển đổi đầu vào

`valueOf(String)` được trình biên dịch tạo cho mỗi enum, nhưng phương thức này chỉ khớp **chính xác tên hằng**:

~~~java
OrderStatus a = OrderStatus.valueOf("PAID");
System.out.println(a == OrderStatus.PAID); // true

// OrderStatus.valueOf("PAY");  // IllegalArgumentException
// OrderStatus.valueOf("paid"); // IllegalArgumentException
~~~

Trong khi đó, `fromCode("PAY")` trong ví dụ của chúng ta nhận **mã nghiệp vụ** nằm trong trường `code`. Phân biệt rõ hai kiểu dữ liệu:

| Thành phần | Ví dụ | Dùng cho |
|---|---|---|
| `name()` | `"PAID"` | Tên hằng Java, hữu ích trong mã nguồn và chẩn đoán |
| `getCode()` | `"PAY"` | Mã nghiệp vụ do hệ thống tự quy định |
| `getLabel()` | `"Đã thanh toán"` | Nhãn minh họa dùng để hiển thị |
| `valueOf("PAID")` | `OrderStatus.PAID` | Chuyển tên hằng chính xác về enum |
| `fromCode("PAY")` | `OrderStatus.PAID` | Chuyển mã nghiệp vụ về enum |

Một vài lưu ý thiết kế:

1. `valueOf` phân biệt chữ hoa/chữ thường; không tự cắt khoảng trắng, đổi chữ hoa hay tự đối chiếu theo label.
2. Với đầu vào không hợp lệ, `valueOf` ném `IllegalArgumentException`; với tên `null`, ném `NullPointerException`. Phương thức `fromCode` tự viết có thể chọn báo lỗi hoặc trả về một dạng kết quả khác, nhưng phải tài liệu hóa rõ.
3. Dữ liệu lưu bền vững hoặc API nên dùng mã có hợp đồng ổn định. Nếu dùng `name()` làm mã lưu trữ, việc đổi tên hằng có thể phá dữ liệu cũ. `ordinal()` càng không phù hợp làm mã định danh.
4. Nhãn tiếng Việt trong ví dụ là dữ liệu trình bày đơn giản. Ứng dụng đa ngôn ngữ thường ánh xạ từ mã enum sang tài nguyên i18n thay vì cố định mọi ngôn ngữ trong enum.

**Khi số hằng lớn và cần tra cứu nhiều**, có thể thay vòng lặp `values()` bằng `Map<String, OrderStatus>` được khởi tạo một lần trong phần `static` của enum. Bản đồ phải được xây sau danh sách hằng, khóa là `code` và cần kiểm tra mã trùng:

~~~java
// Ví dụ phần bổ sung cho enum OrderStatus;
// thay implementation fromCode dạng vòng lặp khi thật sự cần.
private static final java.util.Map<String, OrderStatus> BY_CODE =
    buildCodeIndex();

private static java.util.Map<String, OrderStatus> buildCodeIndex() {
    java.util.Map<String, OrderStatus> result =
        new java.util.HashMap<String, OrderStatus>();

    for (OrderStatus status : values()) {
        if (result.put(status.getCode(), status) != null) {
            throw new IllegalStateException("Mã enum bị trùng: " + status.getCode());
        }
    }
    return java.util.Collections.unmodifiableMap(result);
}

// Trong phiên bản sử dụng bản đồ, thay fromCode cũ bằng phương thức này:
public static OrderStatus fromCode(String code) {
    OrderStatus result = BY_CODE.get(code);
    if (result == null) {
        throw new IllegalArgumentException("Mã trạng thái không tồn tại: " + code);
    }
    return result;
}
~~~

Đoạn trên là **phương án thay thế** một phần của enum `OrderStatus`, không được thêm đồng thời với `fromCode` cũ vì hai phương thức sẽ trùng chữ ký. `Collections.unmodifiableMap` ngăn nơi khác thay đổi bảng tra cứu sau khi tạo. Với enum chỉ có vài hằng, vòng lặp ở ví dụ đầy đủ thường đã đủ đơn giản và dễ bảo trì.

## 8. Các phương thức Java cung cấp sẵn cho enum

Bên cạnh các phương thức tự định nghĩa, một enum có những phương thức quen thuộc từ `java.lang.Enum` và các phương thức do trình biên dịch sinh ra.

| Phương thức | Tác dụng | Điều cần tránh |
|---|---|---|
| `OrderStatus.values()` | Lấy mảng tất cả hằng theo thứ tự khai báo | Không xem vị trí trong mảng là mã nghiệp vụ |
| `OrderStatus.valueOf(String)` | Tra theo tên hằng chính xác | Không dùng thay `fromCode` khi đầu vào là mã riêng |
| `status.name()` | Lấy tên khai báo, ví dụ `"PAID"` | Đổi tên hằng có thể ảnh hưởng dữ liệu sử dụng tên này |
| `status.ordinal()` | Lấy vị trí bắt đầu từ `0` | Không lưu vào DB hay gửi làm mã giao tiếp |
| `status.toString()` | Chuỗi biểu diễn; mặc định là `name()` | Không mặc định xem đây là định danh ổn định nếu override |
| `status.compareTo(other)` | So sánh theo thứ tự khai báo | Không suy ra thứ tự ưu tiên nghiệp vụ khi chưa quy định rõ |
| `status.getDeclaringClass()` | Lấy lớp enum khai báo hằng | Dùng khi thật sự cần thao tác phản chiếu/kiểu |
| `status.equals(other)` | So sánh danh tính enum | Không cần override; enum không cho override `equals` |

Ví dụ:

~~~java
for (OrderStatus status : OrderStatus.values()) {
    System.out.println(
        status.name() + " => " + status.getCode()
    );
}

System.out.println(OrderStatus.CREATED.ordinal()); // 0
System.out.println(OrderStatus.PAID.ordinal());    // 1
~~~

Các vị trí `0`, `1` chỉ phản ánh thứ tự hiện tại của mã nguồn. Chèn một hằng mới vào giữa có thể làm thay đổi `ordinal()` của các hằng phía sau. Do đó, hãy lưu `code` ổn định khi tích hợp hệ thống.

`toString()` có thể được override để hiển thị nhưng cần cân nhắc vì logging hoặc framework có thể dựa vào kết quả. Tách `getLabel()` khỏi `name()` và `getCode()` thường giúp tránh nhầm giữa trình bày và định danh.

## 9. So sánh, `switch` và kiểm tra `null`

Vì mỗi hằng enum là một đối tượng duy nhất cho tên đó, **`==` là cách tự nhiên để so sánh hai giá trị enum cùng kiểu**.

~~~java
OrderStatus status = OrderStatus.PAID;

if (status == OrderStatus.PAID) {
    System.out.println("Có thể chuẩn bị giao hàng");
}

OrderStatus unknown = null;
System.out.println(unknown == OrderStatus.PAID); // false, an toàn

// unknown.equals(OrderStatus.PAID); // NullPointerException
~~~

`Enum.equals` đã so sánh danh tính, nên dùng `equals` ở đây không mang lợi ích thêm. `==` còn xử lý được tham chiếu `null` mà không cần gọi phương thức.

`switch` trên enum cũng có từ Java 5:

~~~java
static String nextAction(OrderStatus status) {
    if (status == null) {
        throw new IllegalArgumentException("Trạng thái không được null");
    }

    switch (status) {
        case CREATED:
            return "Chờ thanh toán";
        case PAID:
            return "Chuẩn bị giao";
        case SHIPPED:
            return "Theo dõi vận chuyển";
        case COMPLETED:
            return "Đóng đơn";
        case CANCELLED:
            return "Kết thúc do hủy";
        default:
            throw new IllegalStateException("Trạng thái chưa hỗ trợ");
    }
}
~~~

Phần `case` viết trực tiếp `PAID`, không viết `OrderStatus.PAID`. Khi thêm hằng mới, rà soát các `switch` liên quan để tránh bỏ sót hành vi. Trong Java hiện đại có thêm *switch expression* và kiểm tra bao phủ tốt hơn trong một số trường hợp, nhưng cách dùng `switch` trên enum vẫn hoàn toàn hợp lệ.

## 10. Kết hợp enum với Collections

Khi khóa hoặc tập phần tử là enum, Java cung cấp hai cấu trúc chuyên biệt từ Java 5:

- `EnumSet<E>`: tập hợp các hằng của một kiểu enum; thích hợp biểu diễn nhóm trạng thái được phép hoặc các quyền.
- `EnumMap<K,V>`: map có khóa là enum; thích hợp lưu cấu hình, số liệu hoặc ánh xạ theo loại trạng thái.

~~~java
import java.util.EnumMap;
import java.util.EnumSet;

class OrderOverview {
    static void demo() {
        EnumSet<OrderStatus> finished =
            EnumSet.of(OrderStatus.COMPLETED, OrderStatus.CANCELLED);

        System.out.println(finished.contains(OrderStatus.COMPLETED)); // true

        EnumMap<OrderStatus, Integer> counts =
            new EnumMap<OrderStatus, Integer>(OrderStatus.class);
        counts.put(OrderStatus.CREATED, 12);
        counts.put(OrderStatus.PAID, 5);

        Integer paidCount = counts.get(OrderStatus.PAID);
        System.out.println(paidCount); // 5
    }
}
~~~

`EnumSet` và `EnumMap` thường gọn và hiệu quả cho dữ liệu enum. Thứ tự duyệt của chúng là thứ tự khai báo enum; đó không phải cam kết về thứ tự nghiệp vụ lâu dài. Trong ứng dụng đa luồng, các cấu trúc này **không mặc nhiên thread-safe**; phải chọn cách đồng bộ phù hợp nếu nhiều luồng cùng thay đổi chúng.

Nếu nhóm trạng thái được mô hình hóa bằng `EnumSet` cố định, hãy tránh cho mã bên ngoài sửa tập hợp chia sẻ. Có thể tạo bản sao khi cung cấp dữ liệu cho caller hoặc dùng cấu trúc chỉ đọc theo hợp đồng API.

## 11. Những sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Hướng xử lý |
|---|---|---|
| Lưu `ordinal()` vào database | Chèn/đổi thứ tự hằng làm thay đổi giá trị | Lưu `code` có nghĩa và ổn định |
| Gọi `valueOf` trên mã ngoài như `"PAY"` | `valueOf` chỉ nhận tên hằng `"PAID"` | Tạo `fromCode` và xác định cách xử lý giá trị không hợp lệ |
| Đưa biến đếm có thể sửa vào trường enum | Mọi nơi dùng chung đối tượng, dễ phát sinh race condition | Đưa trạng thái biến động sang service hoặc đối tượng riêng |
| Getter trả trực tiếp collection có thể thay đổi | Caller có thể làm biến đổi dữ liệu toàn cục | Dùng immutable data/defensive copy |
| Đặt nhiều logic tích hợp vào constructor enum | Khởi tạo lớp trở nên khó đoán, có nguy cơ lỗi thứ tự static | Giữ constructor đơn giản, chỉ tạo giá trị và kiểm tra bất biến |
| Dùng `toString()` làm hợp đồng lưu trữ | Tên hiển thị có thể thay đổi | Tách `getCode()`, `getLabel()` |
| Chuyển mọi nhánh nghiệp vụ thành method trong enum | Enum thành lớp lớn và phụ thuộc vào nhiều service | Giữ logic gắn với từng hằng; tác vụ phức tạp đưa sang lớp chuyên trách |

Ngoài ra, enum không thích hợp cho tập giá trị liên tục thay đổi bởi quản trị viên hoặc cấu hình dữ liệu thời gian chạy. Khi cần tạo mới trạng thái mà không biên dịch lại ứng dụng, một bảng dữ liệu hoặc mô hình khác có thể phù hợp hơn.

## 12. Bài tập áp dụng

### Bài 1 — Viết enum có trường và constructor

Tạo `TicketPriority` gồm ba hằng `LOW`, `MEDIUM`, `HIGH`. Mỗi hằng có `code` lần lượt là `"L"`, `"M"`, `"H"` và `targetHours` lần lượt là `72`, `24`, `4`. Yêu cầu:

1. Trường `private final`.
2. Constructor kiểm tra `targetHours > 0`.
3. Getter cho hai trường.
4. Phương thức `isUrgent()` trả về `true` khi `targetHours <= 4`.
5. `fromCode(String)` để chuyển mã ngoài thành hằng.

**Gợi ý lời giải:**

~~~java
enum TicketPriority {
    LOW("L", 72),
    MEDIUM("M", 24),
    HIGH("H", 4);

    private final String code;
    private final int targetHours;

    TicketPriority(String code, int targetHours) {
        if (code == null || code.length() == 0 || targetHours <= 0) {
            throw new IllegalArgumentException("Ưu tiên không hợp lệ");
        }
        this.code = code;
        this.targetHours = targetHours;
    }

    public String getCode() {
        return code;
    }

    public int getTargetHours() {
        return targetHours;
    }

    public boolean isUrgent() {
        return targetHours <= 4;
    }

    public static TicketPriority fromCode(String code) {
        for (TicketPriority value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException("Mã ưu tiên không tồn tại: " + code);
    }
}
~~~

### Bài 2 — Dự đoán kết quả

~~~java
OrderStatus state = OrderStatus.fromCode("CMP");

System.out.println(state == OrderStatus.COMPLETED);
System.out.println(state.isTerminal());
System.out.println(state.canTransitionTo(OrderStatus.PAID));
System.out.println(OrderStatus.valueOf("COMPLETED").getCode());
~~~

**Đáp án:** lần lượt là `true`, `true`, `false` và `CMP`. `fromCode("CMP")` trả về chính hằng `COMPLETED`; đây là trạng thái kết thúc nên không chuyển tiếp được. `valueOf("COMPLETED")` tra theo tên hằng, sau đó `getCode()` trả về mã nghiệp vụ.

### Bài 3 — Câu hỏi thiết kế

Nếu ứng dụng lưu `OrderStatus.PAID.ordinal()` vào bảng đơn hàng, điều gì xảy ra khi bổ sung một hằng mới trước `PAID`? Nếu yêu cầu hiển thị đa ngôn ngữ, có nên đưa toàn bộ bản dịch tiếng Anh, tiếng Việt, tiếng Nhật thành các trường trong từng hằng?

**Định hướng:** vị trí `ordinal()` sẽ thay đổi, có thể khiến dữ liệu cũ bị hiểu sai. Nên lưu mã ổn định và có quy tắc migration khi thay đổi hợp đồng. Với ứng dụng đa ngôn ngữ, thường giữ mã enum ổn định và để tầng hiển thị sử dụng nguồn bản dịch hoặc khóa i18n.

## 13. Ghi nhớ khi thiết kế enum trong Java hiện đại

Một enum tốt mô tả **tập giá trị hữu hạn có ý nghĩa**, giữ các thuộc tính cố định bằng `private final`, dùng constructor để thiết lập trạng thái hợp lệ và bổ sung phương thức cho những hành vi thật sự gắn với các hằng. Khi hành vi khác biệt đáng kể, từng hằng có thể cài đặt phương thức trừu tượng; khi chỉ khác dữ liệu, trường và constructor là đủ.

Trong mã ứng dụng, ưu tiên `==` để so sánh enum, `EnumSet`/`EnumMap` khi làm việc với collection theo enum, `name()` khi cần tên khai báo và một `code` riêng khi cần hợp đồng dữ liệu ổn định. Không dựa vào `ordinal()` để lưu trữ và không biến enum thành nơi chứa trạng thái toàn cục có thể thay đổi.
