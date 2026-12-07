# Đối tượng để đóng gói ranh giới và hàm để biểu diễn phép biến đổi

Hướng đối tượng (*object-oriented programming*, OOP) và lập trình hàm (*functional programming*, FP) không phải hai lựa chọn loại trừ nhau. Trong nhiều ứng dụng Java, **đối tượng** là cách hợp lý để đóng gói tài nguyên, vòng đời, giao tiếp và những ranh giới có tác dụng phụ; **hàm** lại rất phù hợp để biểu diễn phép biến đổi dữ liệu và quy tắc nghiệp vụ có thể kiểm thử độc lập.

Ví dụ, một ứng dụng báo giá phải đọc đơn giá từ hệ thống lưu trữ, áp dụng chiết khấu, ghi kết quả và trả phản hồi. Đọc database và lưu báo giá là hành động tương tác với bên ngoài. Công thức tính tiền có thể chỉ cần đơn giá, số lượng và chính sách chiết khấu:

```text
Đối tượng điều phối:  lấy giá, quản lý tài nguyên, ghi dữ liệu
Hàm nghiệp vụ:       dữ liệu đầu vào + chính sách -> kết quả tính toán
```

Bài thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Nội dung kết nối pure function, dữ liệu bất biến, hàm bậc cao và hợp thành với encapsulation, interface, dependency injection, vòng đời tài nguyên, transaction và khả năng kiểm thử. Bài cũng nhấn mạnh đánh đổi thực tế khi sử dụng phong cách hàm trong Java: **không biến mọi thứ thành một class, nhưng cũng không ép mọi tài nguyên sống vào một hàm `static`.**

**Phiên bản:** các ví dụ chính sử dụng Java 8+; `record` và `sealed` được đánh dấu Java 17+. Không có quy tắc “mọi phương thức đối tượng đều không thuần” hoặc “mọi lambda đều thuần”. Tính thuần là **tính chất ngữ nghĩa của phép tính**, không phải tên cú pháp.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trách nhiệm của đối tượng giữ ranh giới với hàm biểu diễn phép biến đổi.
2. Giải thích kiến trúc **functional core, imperative shell** mà không biến nó thành một khuôn mẫu cứng.
3. Chuyển các phụ thuộc ẩn như đồng hồ, database hoặc biến mutable thành dữ liệu đầu vào hoặc port có tên rõ.
4. Dùng value object bất biến và hàm thuần để xây quy tắc nghiệp vụ có thể kiểm thử.
5. Thiết kế application service nhận dependency qua constructor, dùng interface hoặc adapter khi thật sự cần.
6. Xác định những tác dụng phụ vẫn tồn tại ở ranh giới: I/O, transaction, retry, concurrent update, authorization.
7. Hợp thành các phép biến đổi bằng `Function`, `Predicate`, `Optional` và Stream mà không che mất thời điểm có hiệu ứng.
8. Kiểm thử riêng phép tính thuần, điều phối use case và adapter hạ tầng.
9. Đánh giá khi nào OOP/FP bổ sung cho nhau và khi nào việc trừu tượng hóa gây phức tạp không đáng có.

## 1. Hai công cụ với hai thế mạnh khác nhau

OOP nhóm dữ liệu và hành vi quanh một đối tượng có hợp đồng, trạng thái và đôi khi có danh tính hoặc vòng đời. FP hướng tới biểu diễn phép tính như sự chuyển đổi **giá trị đầu vào sang giá trị đầu ra**, ưu tiên khả năng thay thế biểu thức bằng kết quả khi không có hiệu ứng.

| Câu hỏi thiết kế | Đối tượng thường phù hợp | Hàm thường phù hợp |
| --- | --- | --- |
| Ai sở hữu kết nối database? | Repository hoặc adapter có vòng đời | Không để phép tính thuần tự mở kết nối |
| Ai tính tổng tiền? | Có thể là method trên value object | Hàm `input -> amount` |
| Ai đọc thời gian? | `Clock` được quản lý ở ranh giới | Hàm nhận `Instant` đã đọc sẵn |
| Ai duy trì HTTP client/cache/session? | Đối tượng quản lý tài nguyên | Không phải phép biến đổi vô trạng thái |
| Ai áp dụng chính sách chiết khấu? | Policy object bất biến nếu cần | Hàm `request + policy -> decision` |
| Ai lưu đơn hàng? | Repository hoặc store adapter | Hàm tạo dữ liệu cần lưu |
| Ai chuyển DTO sang dữ liệu miền? | Adapter nhận yêu cầu bên ngoài | Hàm parse/validate trả dữ liệu hoặc lỗi |
| Ai phối hợp các thao tác có thứ tự? | Application service | Các hàm con thuần có thể hợp thành |

Đây là **định hướng**, không phải ranh giới bắt buộc. Một instance method trên value object bất biến có thể thuần. Một lambda có thể gọi mạng hoặc ghi file.

**Điều cần ưu tiên:** code nói rõ *cái gì là dữ liệu và quyết định*, *cái gì là hành động có hiệu ứng*.

## 2. Tính thuần không phụ thuộc `static`, `class` hay lambda

Một hàm được xem là thuần khi:

1. Kết quả với cùng đầu vào được xác định bởi dữ liệu đầu vào và các phụ thuộc bất biến đã biết.
2. Không tạo tác dụng phụ quan sát được như sửa trạng thái chia sẻ, ghi log, ghi database hoặc thay đổi đầu vào.

Ví dụ:

```java
static long subtotal(long unitPriceCents, int quantity) {
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

Trong miền đầu vào mà phép nhân không tràn, kết quả chỉ phụ thuộc hai đối số và không sửa môi trường. `Math.multiplyExact` có thể ném `ArithmeticException` khi tràn, vì vậy phải phân biệt **tính thuần** với **tính toàn phần** và việc luôn hoàn tất bình thường.

Lambda sau không thuần:

```java
java.util.function.Supplier<Long> now =
    () -> System.currentTimeMillis();
```

Hàm `static` sau cũng không thuần:

```java
static int next() {
    return ++globalCounter; // Giả sử globalCounter là biến mutable.
}
```

Ngược lại, một instance method có thể thuần:

```java
final class Money {
    private final long cents;

    Money(long cents) {
        this.cents = cents;
    }

    Money add(Money other) {
        return new Money(Math.addExact(cents, other.cents));
    }

    long cents() {
        return cents;
    }
}
```

`Money.add` không thay đổi `this` hoặc `other`; nó tạo giá trị mới. Đó là một **phép biến đổi mang tính hàm được đặt trong class**.

Không thể kết luận purity chỉ từ tên phương thức, từ khóa `static`, `final`, hay việc API sử dụng `Function<T,R>`.

## 3. Functional core và imperative shell

Một mô hình phổ biến khi tích hợp FP và OOP là **functional core, imperative shell**:

- **Functional core:** nhận dữ liệu đã được chuẩn bị, áp dụng quy tắc, trả quyết định hoặc dữ liệu kết quả. Không tự truy cập DB, clock, network.
- **Imperative shell:** nhận request, đọc nguồn ngoài, gọi lõi, thực hiện ghi/lệnh, quản lý resource và xử lý lỗi hạ tầng.

```mermaid
flowchart TD
    A["HTTP / CLI / Job"] --> B["Application service: object"]
    B --> C["Port đọc dữ liệu"]
    C --> D["Adapter DB / API"]
    D --> C
    C --> B
    B --> E["Hàm thuần: dữ liệu và chính sách"]
    E --> F["Decision / Result / Value"]
    F --> B
    B --> G["Port ghi dữ liệu"]
    G --> H["Adapter lưu trữ"]
    B --> I["Response / Audit"]
```

Nhìn theo dữ liệu:

```text
I/O đọc
  -> snapshot đã xác thực
  -> hàm biến đổi hoặc quyết định
  -> dữ liệu kết quả
  -> I/O ghi, gửi hoặc phản hồi
```

**Shell không nhất thiết phải lớn hoặc phức tạp.** Nó có thể chỉ là một method trong application service điều phối ba bước. Giá trị của mô hình là biết rõ *nơi nào code được phép phụ thuộc thế giới bên ngoài*.

### Ranh giới không phải rào cản cấm OOP ở lõi

Functional core vẫn có thể dùng `class`, `interface`, `record`, các value object bất biến và instance method. Ngược lại, imperative shell có thể dùng lambda. Khác biệt nằm ở **mức độ phụ thuộc và hiệu ứng**, không phải cú pháp.

## 4. Vì sao object phù hợp để đóng gói ranh giới?

Một ranh giới giao tiếp thường phải quản lý:

- **Tài nguyên**: kết nối JDBC, HTTP client, file, queue.
- **Vòng đời**: tạo, dùng, đóng, cấu hình, timeout.
- **Trạng thái có kiểm soát**: cache, session, connection pool, metrics.
- **Lỗi hạ tầng**: mất kết nối, retry, timeout, exception.
- **Định danh và quyền truy cập**: tenant, token hoặc session được cấp quyền.
- **Giao diện thay thế**: fake adapter trong test, adapter thật khi triển khai.

Ví dụ port:

```java
interface InventoryGateway {
    int availableQuantity(String sku);
}
```

Implementation có thể gọi database. **Interface không làm thao tác đó thuần**; nó chỉ tạo một hợp đồng cho hiệu ứng, giúp phần quyết định không biết chi tiết hạ tầng.

Một object quản lý vòng đời:

```java
final class ResourceSession implements AutoCloseable {
    private boolean closed;

    void ensureOpen() {
        if (closed) {
            throw new IllegalStateException("Session closed");
        }
    }

    @Override
    public void close() {
        closed = true;
    }
}
```

Đây là mô hình trạng thái tối giản, không phải JDBC session thật. Trong tình huống này, **mutation có kiểm soát** diễn đạt vòng đời rõ hơn việc cố biến tài nguyên sống thành một giá trị bất biến.

### Encapsulation không phải giấy phép giấu mọi phụ thuộc

Nếu `EverythingService` âm thầm đọc clock, DB, cache và gửi HTTP trong một method, ta vẫn khó suy luận về tác dụng phụ, dù hành vi nằm “bên trong đối tượng”. Đóng gói có ích khi **trách nhiệm nhất quán và hợp đồng rõ**, không phải khi che nguồn dữ liệu.

## 5. Vì sao hàm phù hợp để biểu diễn phép biến đổi?

Một phép biến đổi có dạng:

\[
f : A \rightarrow B
\]

Ví dụ:

```java
static String normalizeSku(String raw) {
    return raw.trim().toUpperCase(java.util.Locale.ROOT);
}
```

Hàm nhận chuỗi và tạo chuỗi mới; không cần biết request đến qua HTTP hay CLI, không mở DB.

Một phép tính có nhiều dữ liệu đầu vào:

```java
final class PricingInput {
    final long unitPriceCents;
    final int quantity;

    PricingInput(long unitPriceCents, int quantity) {
        this.unitPriceCents = unitPriceCents;
        this.quantity = quantity;
    }
}

static long subtotal(PricingInput input) {
    return Math.multiplyExact(
        input.unitPriceCents,
        input.quantity
    );
}
```

`PricingInput` là **value object** tổ chức dữ liệu. Việc sử dụng class cho dữ liệu không làm mất tính chất hàm của phép tính.

Một phép biến đổi dễ suy luận thường có:

- Đầu vào đủ và tường minh.
- Không tự lấy thời gian hoặc đọc global mutable state.
- Không sửa input.
- Kết quả hoặc lỗi hợp đồng rõ.
- Có thể test bằng bảng `input -> output`.
- Có thể ghép với phép biến đổi khác.

## 6. Tách một method hỗn hợp thành lõi và vỏ

Giả sử một method làm ba việc:

```java
class OrderService {
    private final Database database;

    OrderService(Database database) {
        this.database = database;
    }

    long totalFor(String sku, int quantity) {
        long price = database.readPrice(sku);
        long total = price * quantity;
        database.writeAudit(sku, total);
        return total;
    }
}
```

`Database` ở đây là một abstraction giả định. Method trộn **đọc dữ liệu**, **tính toán** và **ghi audit**; muốn kiểm tra công thức phải chuẩn bị hạ tầng.

Tách phép tính:

```java
static long calculateSubtotal(
    long unitPriceCents,
    int quantity
) {
    if (unitPriceCents < 0 || quantity <= 0) {
        throw new IllegalArgumentException("Invalid input");
    }
    return Math.multiplyExact(unitPriceCents, quantity);
}
```

Lớp điều phối giữ các hành động:

```java
class OrderService {
    private final Database database;

    OrderService(Database database) {
        this.database = database;
    }

    long totalFor(String sku, int quantity) {
        long price = database.readPrice(sku);
        long total = calculateSubtotal(price, quantity);
        database.writeAudit(sku, total);
        return total;
    }
}
```

Hai snippet trên là phác thảo ở cùng module; `Database` và `calculateSubtotal` cần được khai báo/phạm vi sử dụng phù hợp mới biên dịch thành một chương trình.

**Khác biệt cốt lõi:** giờ có thể kiểm tra công thức mà không khởi tạo DB. Đồng thời vẫn có thể kiểm thử riêng **thứ tự gọi** và **cách xử lý kết quả** của `OrderService`.

## 7. Giá trị bất biến là cầu nối tự nhiên

Để hàm biến đổi dễ suy luận, đầu vào nên không bị một phần khác của hệ thống **sửa trong lúc tính**.

Value object Java 8:

```java
import java.util.Objects;

final class ProductSnapshot {
    private final String sku;
    private final long unitPriceCents;

    ProductSnapshot(String sku, long unitPriceCents) {
        this.sku = Objects.requireNonNull(sku);
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
        this.unitPriceCents = unitPriceCents;
    }

    String sku() {
        return sku;
    }

    long unitPriceCents() {
        return unitPriceCents;
    }
}
```

`final` cố định liên kết field, nhưng không đóng băng sâu mọi object:

```java
final class BadContainer {
    final java.util.List<String> items;

    BadContainer(java.util.List<String> items) {
        this.items = items;
    }
}
```

Nếu caller vẫn giữ `items`, họ có thể sửa nội dung của `BadContainer` qua tham chiếu cũ. Khi cần snapshot cấu trúc:

```java
this.items = java.util.Collections.unmodifiableList(
    new java.util.ArrayList<>(items)
);
```

Cách trên chỉ chụp **cấu trúc list**, không tự sao chép sâu phần tử mutable.

### Java 17+: `record`

Có thể viết:

```java
record ProductSnapshot(String sku, long unitPriceCents) {
    ProductSnapshot {
        java.util.Objects.requireNonNull(sku);
        if (unitPriceCents < 0) {
            throw new IllegalArgumentException("Negative price");
        }
    }
}
```

`record` giảm boilerplate và phù hợp value semantics, nhưng component kiểu `List` hay mảng vẫn có thể mutable. Cần thiết kế invariant và defensive copy nếu muốn snapshot sâu hơn.

## 8. Đọc trạng thái ngoài thành snapshot trước khi quyết định

Tồn kho, giá và trạng thái tài khoản có thể thay đổi theo thời gian. Ta có thể chuyển trạng thái đã đọc thành input tường minh:

```java
final class StockSnapshot {
    final int available;
    final int requested;

    StockSnapshot(int available, int requested) {
        this.available = available;
        this.requested = requested;
    }
}

static boolean canAllocate(StockSnapshot stock) {
    return stock.requested > 0
        && stock.available >= stock.requested;
}
```

`canAllocate` là quyết định dựa trên **ảnh chụp đã nhận**, không tự truy vấn lại hệ thống.

Tuy nhiên, snapshot có thể **hết hạn** trước khi ghi giảm tồn kho. Kết quả `canAllocate(available=5, requested=4) == true` không bảo đảm một giao dịch khác không vừa lấy mất hàng. **Hàm thuần không tự tạo transaction hoặc tính nguyên tử.**

Khi thực hiện lệnh ghi, ranh giới hạ tầng có thể cần cập nhật có điều kiện, locking hoặc kiểm tra phiên bản để tránh overbooking. Tách quyết định và hành động giúp trách nhiệm rõ hơn chứ không cho phép bỏ qua nhất quán dữ liệu.

## 9. Port là hợp đồng, không phải lớp cụ thể

Một port mô tả điều use case cần từ thế giới ngoài:

```java
interface PriceCatalog {
    java.util.OptionalLong findUnitPriceCents(String sku);
}
```

Port ghi kết quả:

```java
interface QuoteStore {
    void save(Quote quote, java.time.Instant createdAt);
}
```

`Quote` là kiểu kết quả sẽ được định nghĩa ở ví dụ đầy đủ.

Adapter thực tế có thể là JDBC, HTTP hoặc file. Adapter test có thể đọc/ghi vào `Map` hoặc `List`.

Không cần tạo `Interface`, `Impl`, `Factory`, `AbstractBase` cho **mọi** helper. Dùng interface khi nó thể hiện một **ranh giới hoặc biến thể hợp lý**, không phải khi muốn tăng số lớp.

### `Optional` của port đọc không nói mọi lỗi

`OptionalLong.empty()` có thể biểu thị **không tìm thấy SKU**. Nó không đủ để diễn đạt DB timeout, không có quyền, hoặc dữ liệu hỏng. Port và adapter phải có hợp đồng riêng cho lỗi hạ tầng; không nên âm thầm chuyển mọi exception thành empty.

## 10. Constructor injection làm lộ phụ thuộc

Thiết kế khó thay thế:

```java
class QuoteService {
    private final PriceCatalog catalog = new JdbcPriceCatalog();
}
```

`JdbcPriceCatalog` trong snippet là implementation hạ tầng giả định. Điều phối bị gắn cứng với cách tạo DB client.

Một thiết kế dễ thay:

```java
final class QuoteService {
    private final PriceCatalog catalog;
    private final QuoteStore store;
    private final java.time.Clock clock;

    QuoteService(
        PriceCatalog catalog,
        QuoteStore store,
        java.time.Clock clock
    ) {
        this.catalog = java.util.Objects.requireNonNull(catalog);
        this.store = java.util.Objects.requireNonNull(store);
        this.clock = java.util.Objects.requireNonNull(clock);
    }
}
```

Lợi ích:

1. Đổi adapter thực thành fake mà không sửa business rule.
2. Tiêm `Clock.fixed(...)` để test xác định.
3. Đưa cấu hình tài nguyên về **composition root**.
4. Nhìn thấy trách nhiệm của lớp qua constructor.

DI **không làm lớp này thuần**: nó vẫn có thể gọi I/O. Mục đích là kiểm soát việc phát sinh I/O và tránh phụ thuộc cứng.

## 11. Hướng phụ thuộc và hướng chạy không giống nhau

Một service có thể chạy từ trong ra ngoài để gọi adapter, nhưng source code của adapter có thể phụ thuộc **port do tầng ứng dụng định nghĩa**.

```mermaid
flowchart LR
    H["HTTP Controller"] --> S["QuoteService"]
    S --> P["PricingRules thuần"]
    S --> IC["PriceCatalog port"]
    S --> IS["QuoteStore port"]
    D["DB adapter"] -.implements.-> IC
    W["Write adapter"] -.implements.-> IS
    T["Fake cho test"] -.implements.-> IC
```

Nếu ngày mai thay JDBC bằng một API mạng, **công thức tính tiền không nên thay đổi**. Đó là một lợi ích cụ thể của việc phân biệt phụ thuộc hạ tầng và quy tắc.

**Hướng chạy:** request vào service, service gọi adapter và rule.

**Hướng phụ thuộc source:** tầng lõi không import JDBC/HTTP; adapter có thể biết port; phần ghép hệ thống chọn implementation.

Một ứng dụng nhỏ có thể chỉ cần **một service, một port và vài hàm**, không cần kiến trúc nhiều lớp theo khuôn mẫu.

## 12. Ví dụ xuyên suốt: yêu cầu báo giá

Ta dựng một ví dụ Java 8 có thể chạy, đủ nhỏ để hiểu nhưng vẫn thể hiện ranh giới giữa object và function.

Yêu cầu:

1. Người dùng gửi SKU và số lượng.
2. Hệ thống đọc đơn giá từ catalog.
3. Quy tắc tính thành tiền, giảm giá và tổng sau giảm.
4. Kết quả báo giá được ghi cùng thời điểm tạo.
5. Caller nhận một value object, không tự tính lại tiền.

Quy tắc minh họa:

```text
subtotalCents = unitPriceCents × quantity
discountCents = floor(subtotalCents × discountBasisPoints / 10_000)
totalCents    = subtotalCents - discountCents
```

`discountBasisPoints` là tỷ lệ theo **điểm cơ bản**: `1_000` tương ứng giảm `10%`, `10_000` tương ứng `100%`. Đơn giá được biểu diễn bằng `long` theo đơn vị cent để tránh thao tác số thập phân nhị phân trong ví dụ. Hệ thống tiền thật cần quy tắc tiền tệ, đơn vị, làm tròn và giới hạn miền dữ liệu chặt chẽ hơn.

### Các trách nhiệm được tách

| Thành phần | Việc cần làm | Hiệu ứng |
| --- | --- | --- |
| `QuoteRequest` | SKU, số lượng | Không |
| `DiscountPolicy` | Chính sách tỷ lệ | Không |
| `PricingInput` | Snapshot đơn giá + yêu cầu | Không |
| `PricingRules.price` | Tính toán giá trị | Không |
| `PriceCatalog` | Port đọc đơn giá | Có ở implementation |
| `QuoteStore` | Port ghi báo giá | Có ở implementation |
| `Clock` | Nguồn thời gian | Có phụ thuộc môi trường |
| `QuoteService` | Điều phối use case | Có qua các port |
| `MemoryCatalog`, `MemoryStore` | Adapter thử nghiệm | Có trạng thái có kiểm soát |

## 13. Chương trình đầy đủ Java 8

Lưu đoạn sau trong file `PricingApplication.java`. Các kiểu phụ được lồng trong cùng một `public class`, vì vậy đây là một ví dụ hoàn chỉnh để đọc, biên dịch và chạy trên JDK 8 trở lên.

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.OptionalLong;

public final class PricingApplication {

    // Dữ liệu yêu cầu, không giữ reference tới hạ tầng.
    static final class QuoteRequest {
        final String sku;
        final int quantity;

        QuoteRequest(String sku, int quantity) {
            this.sku = Objects.requireNonNull(sku);
            this.quantity = quantity;
        }
    }

    // Chính sách được truyền tường minh như giá trị.
    static final class DiscountPolicy {
        final int discountBasisPoints;

        DiscountPolicy(int discountBasisPoints) {
            this.discountBasisPoints = discountBasisPoints;
        }
    }

    // Snapshot đầy đủ cho phép tính thuần.
    static final class PricingInput {
        final String sku;
        final int quantity;
        final long unitPriceCents;

        PricingInput(String sku, int quantity, long unitPriceCents) {
            this.sku = sku;
            this.quantity = quantity;
            this.unitPriceCents = unitPriceCents;
        }
    }

    // Dữ liệu kết quả: không chứa repository hay HTTP client.
    static final class Quote {
        final String sku;
        final int quantity;
        final long subtotalCents;
        final long discountCents;
        final long totalCents;

        Quote(
            String sku,
            int quantity,
            long subtotalCents,
            long discountCents
        ) {
            this.sku = sku;
            this.quantity = quantity;
            this.subtotalCents = subtotalCents;
            this.discountCents = discountCents;
            this.totalCents = subtotalCents - discountCents;
        }
    }

    // Functional core: không mở DB, ghi file hay đọc đồng hồ.
    static final class PricingRules {
        private PricingRules() {}

        static Quote price(
            PricingInput input,
            DiscountPolicy policy
        ) {
            Objects.requireNonNull(input);
            Objects.requireNonNull(policy);

            if (
                input.quantity <= 0 ||
                input.unitPriceCents < 0
            ) {
                throw new IllegalArgumentException(
                    "Invalid quantity or unit price"
                );
            }

            if (
                policy.discountBasisPoints < 0 ||
                policy.discountBasisPoints > 10_000
            ) {
                throw new IllegalArgumentException(
                    "Invalid discount"
                );
            }

            long subtotal = Math.multiplyExact(
                input.unitPriceCents,
                input.quantity
            );

            long weightedDiscount = Math.multiplyExact(
                subtotal,
                policy.discountBasisPoints
            );
            long discount = weightedDiscount / 10_000;

            return new Quote(
                input.sku,
                input.quantity,
                subtotal,
                discount
            );
        }
    }

    // Port đọc: hợp đồng hạ tầng.
    interface PriceCatalog {
        OptionalLong findUnitPriceCents(String sku);
    }

    // Port ghi: hợp đồng hạ tầng.
    interface QuoteStore {
        void save(Quote quote, Instant createdAt);
    }

    // Đối tượng điều phối, chỉ chọn thứ tự các bước.
    static final class QuoteService {
        private final PriceCatalog catalog;
        private final QuoteStore store;
        private final Clock clock;

        QuoteService(
            PriceCatalog catalog,
            QuoteStore store,
            Clock clock
        ) {
            this.catalog = Objects.requireNonNull(catalog);
            this.store = Objects.requireNonNull(store);
            this.clock = Objects.requireNonNull(clock);
        }

        Quote issueQuote(
            QuoteRequest request,
            DiscountPolicy policy
        ) {
            Objects.requireNonNull(request);

            long unitPrice = catalog
                .findUnitPriceCents(request.sku)
                .orElseThrow(() -> new IllegalArgumentException(
                    "Unknown SKU: " + request.sku
                ));

            PricingInput snapshot = new PricingInput(
                request.sku,
                request.quantity,
                unitPrice
            );

            Quote quote = PricingRules.price(snapshot, policy);

            // Tác dụng phụ nằm ở shell, không ở PricingRules.
            store.save(quote, clock.instant());
            return quote;
        }
    }

    // Fake adapter đọc: state được đóng gói trong object.
    static final class MemoryCatalog implements PriceCatalog {
        private final Map<String, Long> prices;

        MemoryCatalog(Map<String, Long> source) {
            prices = Collections.unmodifiableMap(
                new HashMap<>(source)
            );
        }

        @Override
        public OptionalLong findUnitPriceCents(String sku) {
            Long price = prices.get(sku);

            return price == null
                ? OptionalLong.empty()
                : OptionalLong.of(price);
        }
    }

    // Fake adapter ghi.
    static final class MemoryStore implements QuoteStore {
        private final List<Quote> saved = new ArrayList<>();

        @Override
        public void save(Quote quote, Instant createdAt) {
            Objects.requireNonNull(quote);
            Objects.requireNonNull(createdAt);
            saved.add(quote);
            // Ví dụ chưa lưu createdAt trong record.
        }

        int savedCount() {
            return saved.size();
        }
    }

    public static void main(String[] args) {
        PriceCatalog catalog = new MemoryCatalog(
            Collections.singletonMap("BOOK-1", 1_000L)
        );

        MemoryStore store = new MemoryStore();

        Clock fixedClock = Clock.fixed(
            Instant.parse("2026-01-01T00:00:00Z"),
            ZoneOffset.UTC
        );

        QuoteService service = new QuoteService(
            catalog,
            store,
            fixedClock
        );

        Quote quote = service.issueQuote(
            new QuoteRequest("BOOK-1", 3),
            new DiscountPolicy(1_000)
        );

        System.out.println(quote.subtotalCents); // 3000
        System.out.println(quote.discountCents); // 300
        System.out.println(quote.totalCents);    // 2700
        System.out.println(store.savedCount());  // 1
    }
}
```

### Phân tích trách nhiệm

- `QuoteRequest`, `DiscountPolicy`, `PricingInput` và `Quote` là **dữ liệu**.
- `PricingRules.price` là **phép tính**: không nhận database client, clock hay store.
- `QuoteService` đọc đơn giá, tạo snapshot, gọi lõi và ghi kết quả.
- `MemoryCatalog` và `MemoryStore` chỉ là **implementation của port** cho minh họa/kiểm thử.
- `Clock.fixed(...)` cho phép test không phụ thuộc thời gian hiện tại.

### Giới hạn của ví dụ

Đây là bài học về phân chia trách nhiệm, **không phải hệ thống thương mại sẵn sàng chạy production**:

1. Khi dữ liệu sai, `PricingRules` ném `IllegalArgumentException`; tràn `long` trong phép nhân tạo `ArithmeticException`. Hệ thống lớn có thể chọn **kiểu lỗi có cấu trúc**.
2. `MemoryStore` chỉ giữ `Quote`; tham số thời gian được nhận nhưng chưa lưu vào một record bền vững.
3. Giá được đọc tại một thời điểm; ví dụ chưa có transaction, versioning hay cơ chế giữ giá.
4. Chưa có authorization, idempotency, xử lý retry, mạng hoặc cơ chế báo lỗi chi tiết.
5. Việc sao chép `Map` của catalog chỉ cố định cấu trúc/giá trị `Long` trong ví dụ; adapter DB thật có hành vi phức tạp hơn.

**Những giới hạn ấy thuộc ranh giới thực thi và hợp đồng sản phẩm**, không phải lý do đưa tất cả I/O vào hàm tính giá.

## 14. Kiểm thử phép tính thuần mà không cần mock

Với lớp `PricingApplication` đã định nghĩa:

```java
PricingApplication.PricingInput input =
    new PricingApplication.PricingInput(
        "BOOK-1", 3, 1_000L
    );

PricingApplication.DiscountPolicy policy =
    new PricingApplication.DiscountPolicy(1_000);

PricingApplication.Quote quote =
    PricingApplication.PricingRules.price(input, policy);

if (quote.subtotalCents != 3_000L) {
    throw new AssertionError("Subtotal mismatch");
}

if (quote.discountCents != 300L) {
    throw new AssertionError("Discount mismatch");
}

if (quote.totalCents != 2_700L) {
    throw new AssertionError("Total mismatch");
}
```

Đoạn test minh họa đặt trong cùng package với `PricingApplication`, nơi các nested class và field package-private của ví dụ có thể truy cập.

Không cần khởi tạo database, HTTP client, server hay clock. Phép tính được kiểm tra bằng **đầu vào và kết quả**.

### Kiểm thử các trường hợp biên

Với bài toán tính giá, nên kiểm tra:

- `quantity == 1`, số lượng lớn hợp lệ.
- Số lượng `0` hoặc âm.
- Đơn giá âm.
- Tỷ lệ chiết khấu `0`, `10_000` và ngoài miền.
- Phép nhân `long` bị tràn.
- Quy tắc làm tròn khi số tiền không chia hết cho `10_000`.
- Kết quả không âm và không lớn hơn thành tiền trước giảm.

Có thể kiểm thử tính chất:

\[
0 \le discountCents \le subtotalCents
\]

\[
0 \le totalCents \le subtotalCents
\]

với điều kiện đầu vào hợp lệ và phép toán không tràn.

**Một tập case hữu hạn không chứng minh tổng quát mọi tính chất.** Ta nên kết hợp với lập luận từ công thức, ràng buộc kiểu miền và property-based testing khi phù hợp.

## 15. Kiểm thử use case bằng fake adapter

Cùng ví dụ trên, ta kiểm thử **thứ tự điều phối** và **tác dụng phụ ở port ghi** mà không cần DB thật:

```java
PricingApplication.PriceCatalog catalog =
    new PricingApplication.MemoryCatalog(
        java.util.Collections.singletonMap(
            "BOOK-1", 1_000L
        )
    );

PricingApplication.MemoryStore store =
    new PricingApplication.MemoryStore();

java.time.Clock fixedClock = java.time.Clock.fixed(
    java.time.Instant.parse("2026-01-01T00:00:00Z"),
    java.time.ZoneOffset.UTC
);

PricingApplication.QuoteService service =
    new PricingApplication.QuoteService(
        catalog, store, fixedClock
    );

PricingApplication.Quote quote = service.issueQuote(
    new PricingApplication.QuoteRequest("BOOK-1", 3),
    new PricingApplication.DiscountPolicy(1_000)
);

if (quote.totalCents != 2_700L) {
    throw new AssertionError("Wrong quote");
}

if (store.savedCount() != 1) {
    throw new AssertionError("Quote was not saved");
}
```

Lợi ích:

- Chạy **application service thật**, thay phụ thuộc bằng fake.
- Dùng **clock cố định** nên kiểm thử dễ tái lập.
- Có thể kiểm tra gọi store theo số lần, dữ liệu và thời gian (nếu fake lưu đầy đủ).

**Nhưng fake không chứng minh** SQL đúng, transaction thật an toàn hoặc timeout hạ tầng được xử lý. Vì vậy nên phân lớp kiểm thử:

```text
Pure unit tests     -> quy tắc input/output
Use-case tests      -> điều phối với fake/mocks có chủ đích
Integration tests   -> repository/API/transaction thực
End-to-end tests    -> luồng quan trọng của hệ thống
```

Không cần mock một phép nhân số học hay một hàm thuần chỉ để làm test trông giống test OOP.

## 16. Lỗi nghiệp vụ nên được biểu diễn ở mức phù hợp

`Optional<T>` diễn đạt **có hay không có giá trị**, nhưng không nói **vì sao**. Một use case báo giá có thể thất bại vì:

- SKU không tồn tại.
- Số lượng không hợp lệ.
- Giá âm hoặc tỷ lệ chiết khấu vượt miền.
- Lỗi lưu trữ.
- Lỗi phân quyền.

Với một tính toán có nhiều kiểu thất bại dự kiến, có thể dùng:

```text
validate : RawRequest -> Result<ValidRequest, ValidationError>
price    : ValidRequest × Policy -> Result<Quote, PricingError>
```

Một phác thảo Java 17+ dùng sealed sum type:

```java
sealed interface PricingResult
    permits Priced, Rejected {}

record Priced(long totalCents)
    implements PricingResult {}

record Rejected(String code)
    implements PricingResult {}
```

Từ đó, một hàm thuần có thể trả `Rejected("INVALID_QUANTITY")` thay cho ném exception cho lỗi nghiệp vụ **dự kiến**.

**Không gom mọi lỗi hạ tầng thành một `Optional.empty()`**. Nếu DB mất kết nối mà adapter trả empty, hệ thống có thể hiểu sai rằng sản phẩm không tồn tại. Boundary cần phân biệt vắng mặt hợp lệ với timeout, lỗi database và sự cố điều phối.

## 17. Đặt dữ liệu gần với kiểu nghiệp vụ

Một phương thức nhận nhiều số dễ gây nhầm:

```java
static long compute(long price, long quantity, long rate);
```

Nếu các số mang ý nghĩa khác nhau, tạo value object:

```java
final class DiscountInput {
    final long subtotalCents;
    final int discountBasisPoints;

    DiscountInput(
        long subtotalCents,
        int discountBasisPoints
    ) {
        this.subtotalCents = subtotalCents;
        this.discountBasisPoints = discountBasisPoints;
    }
}
```

Lợi ích:

1. Tên field làm rõ đơn vị và vai trò.
2. Có thể kiểm tra invariant tại constructor/factory.
3. Dễ tạo snapshot và test.
4. Khi thay thế công thức, caller không cần biết thứ tự các số không có tên.

**Tránh truyền toàn bộ `ApplicationContext`** gồm database, logger, HTTP client, cache và mọi cấu hình vào một hàm lõi. Một tham số khổng lồ có thể che **nhiều phụ thuộc thực tế**, dù chữ ký chỉ có một đối số.

## 18. Phương thức đối tượng hoàn toàn có thể là phép tính thuần

Không cần đặt mọi công thức vào `static UtilityClass`. Value object có thể chứa hành vi chỉ phụ thuộc chính giá trị của nó.

```java
final class Temperature {
    private final double celsius;

    Temperature(double celsius) {
        this.celsius = celsius;
    }

    double fahrenheit() {
        return celsius * 9.0 / 5.0 + 32.0;
    }
}
```

`fahrenheit()` không sửa đối tượng hay gọi I/O.

Một phép biến đổi trả object mới:

```java
final class Point {
    final int x;
    final int y;

    Point(int x, int y) {
        this.x = x;
        this.y = y;
    }

    Point translate(int dx, int dy) {
        return new Point(
            Math.addExact(x, dx),
            Math.addExact(y, dy)
        );
    }
}
```

**Khi nào đặt method trong value object?** Khi đó là hành vi gắn chặt với invariant của chính giá trị.

**Khi nào tách policy?** Khi có nhiều cách tính thay đổi độc lập với cấu trúc dữ liệu hoặc cần chia sẻ chính sách giữa nhiều miền khác nhau.

## 19. Hàm bậc cao nối hai thế giới

Java có `Function<A,B>`, `Predicate<T>`, `Supplier<T>`, `Consumer<T>` và những functional interface khác. Một object có thể **nhận hàm như chính sách**:

```java
import java.util.function.Function;

final class DisplayService {
    private final Function<String, String> formatter;

    DisplayService(Function<String, String> formatter) {
        this.formatter = formatter;
    }

    String display(String rawName) {
        return formatter.apply(rawName);
    }
}
```

Lắp ghép:

```java
DisplayService service =
    new DisplayService(String::trim);

System.out.println(service.display("  An  ")); // An
```

- Object đóng gói **chính sách đã chọn**.
- Function biểu diễn phép biến đổi.
- Nếu formatter thuần, object không có mutable state thì `display` có thể thuần theo `rawName`.

### Nhưng `Function` không nêu ý nghĩa nghiệp vụ

Nếu chính sách chuẩn hóa SKU có invariant và trách nhiệm rõ, đôi khi một interface có tên tốt hơn:

```java
@FunctionalInterface
interface SkuNormalizer {
    String normalize(String raw);
}
```

Đừng tạo interface riêng cho mọi phép `String::trim`; cũng đừng dùng `Function<String,String>` để che việc callback thực sự là **một hành động gửi mạng**.

## 20. Hợp thành phép biến đổi bằng `Function`

Cho ba hàm:

```java
import java.util.Locale;
import java.util.function.Function;

Function<String, String> trim = String::trim;
Function<String, String> uppercase =
    s -> s.toUpperCase(Locale.ROOT);
Function<String, Integer> length = String::length;
```

Ta có:

```java
Function<String, Integer> normalizedLength =
    trim.andThen(uppercase).andThen(length);

System.out.println(
    normalizedLength.apply("  fp  ")
); // 2
```

Mô hình:

\[
A \xrightarrow{f} B \xrightarrow{g} C
\]

Đầu ra hàm trước trở thành đầu vào hàm sau. Với các callback thuần, kết quả dễ suy luận theo giá trị.

**Không nhầm composition với orchestration I/O.** Một `Function<String,User>` gọi DB và một `Function<User,Boolean>` gửi email vẫn có tác dụng phụ; việc dùng `andThen` không tự cung cấp transaction, timeout hoặc retry.

Hãy đặt tên và phân chia những hành động có hiệu ứng ở một use case rõ ràng khi cần kiểm soát hành vi.

## 21. `Stream.map` cho snapshot, repository ở boundary

Giả sử service đã tải danh sách dữ liệu:

```java
java.util.List<ProductSnapshot> products =
    repository.loadProducts();
```

`repository` là phụ thuộc hạ tầng giả định, còn `ProductSnapshot` là value object như phần đầu bài.

Sau đó có thể biến đổi:

```java
java.util.List<String> skus = products.stream()
    .map(ProductSnapshot::sku)
    .filter(sku -> !sku.isEmpty())
    .collect(java.util.stream.Collectors.toList());
```

Với dữ liệu bất biến và callback thuần, đây là pipeline biến đổi dễ kiểm thử.

Nhưng:

```java
java.util.List<Long> prices = skus.stream()
    .map(repository::loadPriceFromDatabase)
    .collect(java.util.stream.Collectors.toList());
```

mang một hiệu ứng DB vào `map`. Java cho phép, song phải xét:

- Có thể phát sinh **N truy vấn** thay vì một truy vấn theo lô.
- Lazy evaluation ảnh hưởng thời điểm đọc dữ liệu.
- `parallelStream` có thể gây truy vấn đồng thời và tranh connection pool.
- Lỗi và timeout có thể bị che trong một biểu thức ngắn.

Một application service có thể đọc dữ liệu cần thiết theo batch, tạo snapshot và dùng các phép biến đổi thuần cho phần tính toán phía sau.

## 22. Lazy evaluation: dựng hành động khác với chạy hành động

`Supplier<T>` có thể biểu diễn một phép tính trì hoãn:

```java
java.util.function.Supplier<Long> deferred =
    () -> expensiveCalculation();
```

`expensiveCalculation()` là phương thức giả định. Khi tạo `deferred`, thân hàm chưa chạy; mỗi lần gọi `deferred.get()` có thể thực hiện lại phép tính. **Thunk thông thường không tự có memoization.**

Một ví dụ về `Optional`:

```java
String value = optional.orElse(readFromNetwork());
```

Giả sử `optional` là `Optional<String>` và `readFromNetwork()` trả `String`. Java **đánh giá đối số** trước khi gọi `orElse`, nên có thể đọc mạng ngay cả khi Optional đã có giá trị.

Muốn chỉ đọc khi thiếu:

```java
String value = optional.orElseGet(
    () -> readFromNetwork()
);
```

**Trì hoãn không làm I/O thuần**. Nó chỉ thay đổi *thời điểm* thực hiện. Khi có retry/backoff hoặc bất đồng bộ, boundary phải quản lý những cơ chế đó.

## 23. Mutation được cô lập khác với mutation bị cấm tuyệt đối

Một collector Java thường dùng bộ đệm mutable để thu kết quả:

```java
java.util.List<Integer> doubled =
    source.stream()
        .map(n -> n * 2)
        .collect(java.util.stream.Collectors.toList());
```

`source` là một collection số nguyên giả định. Việc `collect` dùng mutation nội bộ **không mâu thuẫn** với việc người gọi thấy một phép biến đổi tạo dữ liệu kết quả mới, miễn mutable state không bị chia sẻ và không vi phạm hợp đồng.

Ngược lại, một callback sửa danh sách nguồn trong lúc duyệt:

```java
// Không khuyến nghị:
// source.stream().map(n -> {
//     source.add(n);
//     return n * 2;
// });
```

có thể vi phạm yêu cầu non-interference của Stream, tạo exception hoặc hành vi khó đoán.

Sự phân biệt đúng là:

```text
Mutation cục bộ, do một thành phần sở hữu rõ
    có thể là implementation detail hợp lệ.

Mutation chia sẻ, ẩn sau quy tắc thuần tưởng tượng
    làm suy luận và concurrency khó khăn.
```

**Không cần đạt “zero mutation” ở mọi tầng**. Cần kiểm soát nơi mutation sống, ai sở hữu nó và đầu ra có bị chia sẻ ngoài ý muốn hay không.

## 24. Transaction và TOCTOU không được giải quyết bằng hàm thuần

**TOCTOU** (*time of check to time of use*) là khoảng trễ giữa lúc kiểm tra trạng thái và lúc sử dụng kết quả kiểm tra, trong khi trạng thái bên ngoài có thể thay đổi.

Ví dụ đặt hàng:

```text
T1: Đọc số lượng tồn kho = 5
T2: Hàm thuần canAllocate(5, 4) trả true
T3: Giao dịch khác đặt mất 3 sản phẩm
T4: Ghi giảm 4 sản phẩm dựa trên snapshot cũ
```

Hàm thuần **đúng cho dữ liệu tại T2**, nhưng không bảo đảm số lượng còn đủ ở T4.

Một giải pháp hạ tầng là **cập nhật có điều kiện**:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
```

Sau câu lệnh, ứng dụng cần kiểm tra **số dòng bị ảnh hưởng**. Nếu cập nhật không thành công, có thể là tồn kho không đủ hoặc SKU không tồn tại; phải phân biệt theo hợp đồng nghiệp vụ.

Khi nhiều bảng cần thay đổi cùng nhau, cần transaction hoặc một chiến lược nhất quán phù hợp. Với hệ phân tán, có thể còn cần saga, outbox hoặc các cơ chế chuyên biệt khác.

**Functional core tính một quyết định trên dữ liệu; imperative shell phải thực thi quyết định an toàn khi thế giới thay đổi.** Đây là ranh giới quan trọng không được che bởi chữ “thuần”.

## 25. Retry và idempotency thuộc ranh giới thực thi

Gọi lại một hàm thuần không tạo tác dụng phụ:

```java
static long twice(long x) {
    return Math.multiplyExact(x, 2);
}
```

Nhưng gửi lại lệnh:

```java
paymentGateway.charge(card, amount);
```

có thể thu tiền nhiều lần nếu provider không hỗ trợ **idempotency**. `paymentGateway`, `card` và `amount` là các giá trị hạ tầng giả định.

Nếu request thanh toán timeout, client có thể **không biết giao dịch đã được thực hiện hay chưa**. Retry một lệnh ghi khác với tính lại một giá trị.

Ứng dụng cần:

1. Xác định lệnh nào có thể **lặp an toàn**.
2. Dùng **idempotency key** khi API/nhà cung cấp hỗ trợ.
3. Lưu và truy vấn trạng thái theo hợp đồng giao dịch.
4. Phân biệt thất bại **trước khi áp dụng lệnh** với trạng thái **không rõ lệnh đã áp dụng chưa**.
5. Giới hạn retry, backoff và timeout để tránh tạo áp lực ngoài ý muốn.

Hàm thuần có thể tạo **dữ liệu command** như `ChargeRequest`; đối tượng gateway/service quản lý **gửi và đối soát command**.

Một interface cho phép cấu hình:

```java
interface PaymentGateway {
    Receipt charge(ChargeRequest request);
}
```

`Receipt` và `ChargeRequest` là kiểu miền minh họa. Interface làm rõ ranh giới, nhưng **không tự làm thao tác `charge` idempotent**.

## 26. Thời gian là dữ liệu khi quyết định; là hiệu ứng khi lấy

Một rule hết hạn dùng đồng hồ hệ thống trực tiếp:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

khó test tại mốc biên vì kết quả phụ thuộc đúng thời điểm chạy.

Đưa `now` thành đầu vào:

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    // Đến đúng deadline được coi là hết hạn.
    return !now.isBefore(deadline);
}
```

Vỏ chương trình nhận `Clock` qua constructor và lấy dữ liệu:

```java
java.time.Instant now = clock.instant();
boolean isExpired = expired(deadline, now);
```

`clock` và `deadline` là biến đã được cung cấp bởi application layer.

Khi test:

```java
java.time.Clock fixed = java.time.Clock.fixed(
    java.time.Instant.parse("2026-12-01T09:00:00Z"),
    java.time.ZoneOffset.UTC
);

java.time.Instant now = fixed.instant();
```

Nhờ vậy, cùng đầu vào cho cùng quyết định. **Đồng hồ là nguồn môi trường ở boundary; `Instant` là giá trị ở core.**

Với random cũng tương tự: rule có thể nhận một giá trị ngẫu nhiên đã tạo sẵn, còn việc chọn nguồn `SecureRandom` hay bộ sinh khác thuộc ranh giới và yêu cầu bảo mật.

## 27. Bảo mật và phân quyền: core được phép quyết định, boundary phải cưỡng chế

Có thể biểu diễn một quy tắc phân quyền như hàm thuần:

```java
final class PermissionInput {
    final boolean active;
    final boolean resourceOwner;

    PermissionInput(boolean active, boolean resourceOwner) {
        this.active = active;
        this.resourceOwner = resourceOwner;
    }
}

static boolean allowed(PermissionInput input) {
    return input.active && input.resourceOwner;
}
```

Nếu đầu vào là snapshot đáng tin, quyết định dễ kiểm thử.

Nhưng ứng dụng **không thể chỉ kiểm tra tại UI** rồi cho phép ghi trực tiếp ở backend. Boundary đáng tin phải:

- Xác thực danh tính và nguồn dữ liệu.
- Đọc quyền hoặc trạng thái phù hợp.
- Thực hiện kiểm tra đúng nơi có quyền cưỡng chế.
- Xử lý thay đổi trạng thái hoặc quyền theo yêu cầu nhất quán.
- Ghi audit nếu cần và không làm lộ dữ liệu qua thông báo lỗi.

**Pure policy không tự bảo vệ đường đi dữ liệu hoặc ngăn một request bị giả mạo.** Nó là một phần của thiết kế bảo mật, không phải toàn bộ cơ chế thực thi.

## 28. Bất đồng bộ: `thenApply` và `thenCompose` có vai trò khác nhau

Java có `CompletableFuture<T>` để biểu diễn tác vụ hoàn thành ở thời điểm sau. Boundary có thể cung cấp một Future:

```java
interface CustomerGateway {
    java.util.concurrent.CompletableFuture<Customer> load(String id);
}
```

`Customer` là kiểu domain giả định.

Sau khi dữ liệu được đọc, một phép biến đổi:

```java
java.util.concurrent.CompletableFuture<String> name =
    gateway.load("u1")
        .thenApply(Customer::displayName);
```

`gateway` là đối tượng phụ thuộc; nếu `displayName` là method thuần, đây là phép biến đổi **giá trị kết quả**.

Khi cần nối một tác vụ async khác:

```java
java.util.concurrent.CompletableFuture<Quote> quoteFuture =
    gateway.load("u1")
        .thenCompose(customer -> quoteGateway.create(customer));
```

`quoteGateway` và `Quote` là các thành phần minh họa. `thenCompose` xử lý callback trả `CompletableFuture<Quote>` và tránh kết quả Future lồng nhau.

| Phương thức | Callback | Ý nghĩa |
| --- | --- | --- |
| `thenApply` | `T -> U` | Biến đổi kết quả |
| `thenCompose` | `T -> CompletableFuture<U>` | Nối công việc bất đồng bộ |
| `thenAccept` | `Consumer<T>` | Thực hiện một hành động |
| `exceptionally` | `Throwable -> T` | Cung cấp chiến lược phục hồi theo hợp đồng |

Callback có thể có tác dụng phụ dù nằm trong `thenApply`. Đồng thời, thread thực thi, scheduling, executor và cách lỗi lan truyền cần được quản lý theo **hợp đồng Future thực tế**, không thể suy từ riêng kiểu hàm.

**Trì hoãn và bất đồng bộ không đồng nghĩa thuần.** Vỏ ứng dụng chịu trách nhiệm timeout, cancellation, retry, transaction và quan sát kết quả khi có hiệu ứng.

## 29. Khi đối tượng có trạng thái là lựa chọn đúng

Một object `ConnectionSession` có lifecycle có thể cần mutable state, trong khi value object `Money` nên bất biến. Hai nhu cầu đều hợp lý:

```text
State có vòng đời rõ:
  connection, session, cache, accumulator có chủ sở hữu

Giá trị cho phép tính:
  request, snapshot, policy, decision, result
```

Vấn đề không phải “có mutation hay không”, mà là:

- Ai có quyền sửa trạng thái?
- Có bao nhiêu nơi cùng giữ tham chiếu?
- Trạng thái có bị thay đổi giữa hai bước quyết định không?
- Có yêu cầu đồng bộ giữa nhiều thread không?
- Người gọi có thấy hiệu ứng qua hợp đồng hay bị bất ngờ?

Một class giữ `private` mutable state có thể có tính đóng gói tốt, nhưng **không vì `private` mà tự an toàn luồng hoặc không có side effect**.

Một value object `final` có thể vẫn trỏ tới `List` mutable; vì thế cần xét defensive copy và invariant, không chỉ từ khóa.

## 30. Hai anti-pattern đối xứng

### God Service: mọi thứ đều là method của một object

```java
class EverythingService {
    // pricing, tax, audit, network, DB, auth,
    // notification, cache, timeout, report...
}
```

Một class gánh quá nhiều trách nhiệm sẽ khó test, khó thay đổi và dễ lan truyền phụ thuộc.

### God Function: một hàm nhận cả ứng dụng

```java
static Result process(WholeApplicationContext ctx) {
    // Đọc mọi thứ từ ctx.
    return null;
}
```

Đây là pseudocode: `Result` và `WholeApplicationContext` chưa được định nghĩa. Một tham số duy nhất không làm hàm trở nên thuần nếu `ctx` chứa DB client, logger, clock, cache và mutable state.

### Một cách chia hợp lý

```text
PricingRules       -> công thức/decision thuần
AuthorizationRule  -> quyết định quyền trên dữ liệu
PriceCatalog       -> hợp đồng dữ liệu đơn giá
QuoteStore         -> hợp đồng lưu báo giá
QuoteService       -> use case điều phối
```

Không cần tạo class cho từng phép toán `+`, cũng không cần một interface cho mọi implementation chỉ có một lần sử dụng. Hãy chia theo **trách nhiệm, ranh giới hiệu ứng và tốc độ thay đổi độc lập**.

## 31. Lộ trình refactor một hệ thống đang trộn nhiều trách nhiệm

Không phải thay toàn bộ kiến trúc một lần. Một lộ trình nhỏ, an toàn:

1. **Nhận diện use case** đang khó test, ví dụ tính giá kèm DB.
2. **Vẽ luồng dữ liệu**: request → đọc trạng thái → quyết định → ghi.
3. **Ghi các phụ thuộc môi trường**: giờ, cấu hình, random, database, network.
4. **Tạo value object/snapshot** cho dữ liệu cần tính.
5. **Trích công thức** thành hàm có input/output rõ.
6. **Viết test cho hàm thuần** dựa trên case và luật miền dữ liệu.
7. **Giữ lớp cũ làm vỏ điều phối**, gọi hàm thuần bên trong.
8. **Tiêm dependency** vào constructor ở những nơi cần fake.
9. **Thêm test use case** kiểm tra điều phối bằng fake.
10. **Giữ hoặc bổ sung integration test** cho DB/API/transaction.
11. **Đo hiệu năng và độ phức tạp**, tránh tối ưu quá sớm.
12. **Tách thêm chỉ khi có lợi ích rõ**; đừng refactor vì chỉ muốn tăng số class hay lambda.

```mermaid
flowchart TD
    A["Method hỗn hợp"] --> B["Tách input snapshot"]
    B --> C["Trích pure function"]
    C --> D["Test theo input/output"]
    D --> E["Service điều phối port"]
    E --> F["Fake và integration tests"]
```

### Vì sao ưu tiên tách công thức trước?

Vì đây thường là bước có **rủi ro thấp và lợi ích ngay**: người học hiểu business rule độc lập, còn hành vi I/O hiện tại vẫn ở vị trí dễ quan sát. Không cần tự xây một framework dependency injection mới.

## 32. Bảng đánh đổi thiết kế

| Lựa chọn | Lợi ích | Chi phí và giới hạn |
| --- | --- | --- |
| Lõi tính toán thuần | Kiểm thử nhanh, tái sử dụng, dễ lý luận | Phải cung cấp dữ liệu và chính sách tường minh |
| Object adapter cho I/O | Quản lý tài nguyên, timeout, lifecycle | Cần test adapter/hạ tầng |
| Constructor injection | Dễ dùng fake, phụ thuộc rõ | Có thể nhiều tham số nếu class quá nhiều trách nhiệm |
| Value object bất biến | Giảm lỗi chia sẻ trạng thái | Sao chép dữ liệu, cân nhắc object lồng |
| `Optional<T>` | Nói rõ vắng mặt dự kiến | Không chứa lý do lỗi |
| `Result<T,E>` hoặc sum type | Lỗi nghiệp vụ có cấu trúc | Cần thêm kiểu và quy ước xử lý |
| `Function<A,B>` như chính sách | Hợp thành, giảm class không cần thiết | Có thể làm mờ tên và ngữ nghĩa miền |
| Instance method thuần | Hành vi gần với value object | Có thể tạo class phình to nếu nhét mọi chính sách |
| Stream/Collector | Pipeline ngắn, dễ biến đổi | Phải hiểu lazy, stateful operations, effects |
| Tách core/shell | Quy tắc không phụ thuộc DB/HTTP | Không tự giải quyết transaction hay concurrency |
| Async future | Mô tả kết quả hoàn thành sau | Scheduling, exception và cancellation có độ phức tạp riêng |

**Thước đo chất lượng** không phải số lượng class hay lambda. Hãy tự hỏi: có thể kiểm tra quy tắc khi không có database? có nhìn thấy nơi side effect diễn ra? có thay API hạ tầng mà không sửa công thức? có phân biệt lỗi nghiệp vụ với lỗi kỹ thuật?

## 33. Các ngộ nhận phổ biến

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “OOP và FP phải chọn một.” | Có thể dùng object quản lý boundary, hàm cho transformation. |
| “Mọi method trong class đều không thuần.” | Method trên value object bất biến có thể thuần. |
| “`static` hoặc lambda đồng nghĩa hàm thuần.” | Cú pháp không loại bỏ state và I/O. |
| “Truyền repository vào hàm là đủ để thành FP.” | Hàm vẫn có hiệu ứng nếu gọi repository. |
| “Đóng gói vào object là xóa mọi tác dụng phụ.” | Encapsulation chỉ quản lý, không xóa I/O. |
| “`final` và record làm bất biến sâu.” | Object lồng vẫn có thể mutable. |
| “Tính toán từ snapshot đảm bảo không oversell.” | Còn cần transaction và kiểm tra đồng thời. |
| “DI biến service thành pure.” | DI làm phụ thuộc rõ, không biến I/O thành phép tính thuần. |
| “`Optional.empty()` là lỗi chung cho mọi tình huống.” | Nó chỉ biểu diễn không có giá trị, không chứa lý do. |
| “Hàm `Function` trong Stream luôn stateless.” | Callback có thể mutate hoặc gọi dịch vụ. |
| “Có thể retry mọi lệnh ghi như gọi lại hàm toán học.” | Lệnh ghi có thể không idempotent. |
| “Không được có mutation trong chương trình FP.” | Mutation được cô lập tại boundary/accumulator vẫn có vai trò. |
| “Mọi helper đều cần interface và adapter.” | Trừu tượng phải có giá trị thực tế. |
| “Functional core đủ làm hệ thống đúng.” | Hạ tầng còn phải lo bảo mật, transaction, concurrency, lỗi. |

## 34. Bài tập và lời giải mẫu

### Bài 1. Phân loại công việc

Cho các thao tác: lấy giá từ DB, tính tiền, ghi báo giá, đọc giờ, quyết định khách VIP từ dữ liệu đã biết.

**Đáp án:** Lấy giá, ghi báo giá và đọc giờ thuộc boundary có hiệu ứng. Tính tiền và quyết định VIP trên **dữ liệu tường minh đã hợp lệ** có thể đặt trong functional core.

### Bài 2. Hàm `static` có chắc chắn thuần?

```java
static boolean available(String sku) {
    return database.count(sku) > 0;
}
```

**Đáp án:** Không. Hàm đọc database (phụ thuộc ngoài), dù `static`. Có thể tách:

```java
static boolean available(int availableQuantity) {
    return availableQuantity > 0;
}
```

Nhưng thời điểm đọc và quyết định ghi vẫn phải được xử lý ở boundary.

### Bài 3. Chuyển phụ thuộc thời gian thành dữ liệu

Từ:

```java
static boolean expired(java.time.Instant deadline) {
    return java.time.Instant.now().isAfter(deadline);
}
```

Hãy biểu diễn chính sách “đến đúng hạn là hết hạn”.

**Đáp án:**

```java
static boolean expired(
    java.time.Instant deadline,
    java.time.Instant now
) {
    return !now.isBefore(deadline);
}
```

Caller lấy `now` qua `Clock` ở ranh giới, nên test có thể cố định mốc thời gian.

### Bài 4. Method thuần trên value object

Viết `Money.add` không sửa `this` hay `other`.

**Một đáp án:**

```java
Money add(Money other) {
    return new Money(
        Math.addExact(this.cents, other.cents)
    );
}
```

Giả sử đặt trong lớp `Money` có field `cents` và constructor thích hợp.

### Bài 5. Vì sao không new JDBC trong service?

```java
class BillingService {
    private final Repository repository = new JdbcRepository();
}
```

**Đáp án:** Điều phối ghép cứng với implementation và cách tạo tài nguyên, khó dùng fake trong test. Tiêm interface `Repository` qua constructor và tạo `JdbcRepository` tại composition root.

### Bài 6. Kiểm thử gì không cần mock?

Một phép tính `subtotal = unitPrice * quantity` nhận dữ liệu hợp lệ.

**Đáp án:** Test trực tiếp hàm thuần bằng input/output. Không cần mock network, DB, logger hay clock.

### Bài 7. Tồn kho thay đổi sau kiểm tra

Hàm `canAllocate(5,4)` trả `true`, nhưng giao dịch khác lấy hàng trước khi lưu.

**Đáp án:** Kết quả đúng cho snapshot, chưa đủ an toàn thực thi. Cần conditional update, optimistic locking hoặc transaction phù hợp ở boundary.

### Bài 8. `Optional` có đủ mô tả lỗi không?

Một repository trả empty cả khi SKU không tồn tại lẫn khi DB mất kết nối.

**Đáp án:** Không tốt nếu hai trường hợp cần phân biệt. Dùng empty cho vắng mặt dự kiến; lỗi DB phải được báo hoặc chuyển thành kiểu lỗi có nhãn.

### Bài 9. `final List` có bất biến không?

```java
final java.util.List<String> values =
    new java.util.ArrayList<>();

values.add("A");
```

**Đáp án:** List vẫn có thể thay đổi nội dung. `final` chỉ cấm gán lại tham chiếu biến; nếu cần snapshot, sao chép và bảo vệ cấu trúc.

### Bài 10. Callback là giá trị hay hành động?

Một callback `Function<String,String>` chỉ trim và một callback gửi HTTP request có cùng kiểu trả `String`. Có giống nhau về tính thuần không?

**Đáp án:** Không. Kiểu hàm không phân loại hiệu ứng. Callback gửi HTTP phụ thuộc môi trường và thường có side effect, cần quản lý như boundary.

### Bài 11. Retry thanh toán

Client timeout sau khi gửi lệnh `charge` và không biết giao dịch đã áp dụng chưa. Có thể gửi lại vô điều kiện không?

**Đáp án:** Không. Cần chính sách idempotency, mã yêu cầu và đối soát trạng thái theo API provider.

### Bài 12. `thenApply` hay `thenCompose`?

Một hàm biến `User -> String`; hàm khác trả `User -> CompletableFuture<Quote>`. Ghép sau `CompletableFuture<User>` thế nào?

**Đáp án:** Dùng `thenApply` cho `User -> String`, dùng `thenCompose` cho hàm trả Future để tránh Future lồng. Cả hai vẫn có thể chứa callback có hiệu ứng tùy implementation.

### Bài 13. Khi nào không cần quá nhiều interface?

Một CLI đọc một file nhỏ, lọc số dương và in kết quả. Có bắt buộc tạo nhiều layer theo Clean Architecture?

**Đáp án:** Không. Có thể tách hàm parse/lọc thuần và một lớp CLI điều phối đọc/in. Chỉ thêm port/adapter nếu làm rõ biến thể hay nhu cầu kiểm thử/hạ tầng thực tế.

### Bài 14. Dữ liệu hay hành động?

Một lệnh cần “gửi thông báo sau khi lưu giao dịch”. Nên để `PricingRules` gửi thông báo luôn không?

**Đáp án:** Không, nếu `PricingRules` là core thuần. Core có thể trả **decision/event data** như `NotificationRequested`; boundary ứng dụng chịu trách nhiệm lưu giao dịch, gửi sự kiện, retry và đảm bảo thông báo không bị mất/lặp theo hợp đồng.

### Bài 15. Bất biến không giải quyết mọi thứ

Có `CustomerSnapshot` immutable, nhưng giá trị được lấy từ DB trước đó 20 phút. Hàm quyết định dựa trên snapshot có chắc phản ánh chính sách hiện tại không?

**Đáp án:** Không. Immutable chỉ nói dữ liệu không bị sửa sau khi tạo. **Tính mới và tính nhất quán** của snapshot là trách nhiệm hạ tầng và chính sách dữ liệu.

## 35. Checklist áp dụng trong dự án Java

Trước khi viết hoặc refactor một use case, hãy kiểm tra:

1. **Có những tác dụng phụ nào?** DB, HTTP, filesystem, clock, random, queue, logging?
2. **Ai sở hữu tài nguyên?** Object nào quản lý vòng đời, kết nối và đóng resource?
3. **Những quy tắc nào chỉ cần dữ liệu?** Có thể thành `A -> B` hoặc `(A,Policy) -> Result`?
4. **Đầu vào đã tường minh chưa?** Có đọc global mutable state từ trong core không?
5. **Snapshot có đủ và hợp lệ không?** Có cần validation và data freshness không?
6. **Value object có bất biến theo yêu cầu không?** Cần defensive copy cho collection?
7. **Class/interface có trách nhiệm rõ không?** Hay đang là God Service?
8. **Có cần port thật không?** Hay một class cụ thể đủ đơn giản?
9. **Constructor injection có giúp thấy dependency?** Có dấu hiệu nhiều nhiệm vụ bị trộn?
10. **Lỗi nghiệp vụ và lỗi hạ tầng có khác nhau không?** `Optional`, `Result`, exception được dùng đúng chưa?
11. **Có transaction hoặc TOCTOU không?** Ai đảm bảo điều kiện vẫn đúng lúc ghi?
12. **Retry và idempotency đã có chính sách chưa?** Lệnh ghi có thể bị áp dụng hai lần không?
13. **Callback trong Stream/Future có thể có hiệu ứng không?** Có phụ thuộc thứ tự/số lần chạy?
14. **Clock và random được tạo ở đâu?** Rule có nhận giá trị đầu vào để test xác định không?
15. **Các mức kiểm thử đã đủ chưa?** Core, application với fake, integration và E2E?
16. **Có xử lý bất đồng bộ không?** Ai quản lý executor, timeout, cancellation?
17. **Phân quyền có được thực thi ở boundary đáng tin không?** Có giả định sai rằng UI đã kiểm tra đủ?
18. **Kiến trúc có quá nhiều abstraction không?** Một helper thuần và một service nhỏ có thể đã đủ?
19. **Hiệu năng đã được đo chưa?** Tránh kết luận từ số lớp, số lambda hoặc Stream.
20. **Luồng dữ liệu có dễ theo dõi không?** `I/O -> snapshot -> transform -> result -> I/O`.

**Kết luận:** Đối tượng và hàm là hai công cụ bổ sung. **Đối tượng** giúp đóng gói tài nguyên, trạng thái có vòng đời, adapter và cách phối hợp hành động; **hàm thuần** nhận dữ liệu đã chuẩn bị rồi trả phép biến đổi, quyết định hoặc lỗi nghiệp vụ có cấu trúc. Mô hình *functional core, imperative shell* cho phép giữ một vùng dễ suy luận ở trong, còn I/O và mutation có kiểm soát ở ngoài. Tuy nhiên, lõi thuần không tự tạo transaction, idempotency hay bảo đảm snapshot còn mới; chính các boundary phải thực hiện điều đó. Khi đặt đúng trách nhiệm và tránh tầng trừu tượng thừa, một hệ thống Java có thể tận dụng **encapsulation của OOP** lẫn **hợp thành, bất biến và khả năng kiểm thử của FP**.
