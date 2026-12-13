# Vì sao thường dùng đối tượng thật cho value object và kiểu dữ liệu JDK

## 1. Đối tượng nào nên được mock?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, chúng ta dùng test double và Mockito để cô lập phụ thuộc trong unit test Java. Một câu hỏi thường gặp là: **đã dùng Mockito thì có nên mock mọi object được truyền vào service không?**

Câu trả lời thường là **không**. Các giá trị như `String`, `BigDecimal`, `Currency`, `Instant`, `Optional`, `List`, `URI` hay một value object của domain thường nên được tạo bằng constructor, factory hoặc API JDK thật. Chúng là **dữ liệu có ý nghĩa bằng giá trị**, không phải cộng tác viên có hành vi bên ngoài cần cô lập.

Ví dụ, một service tính giá nhận `BigDecimal` và `Currency`. Nếu mock `BigDecimal`, test phải stub các phép `multiply`, `add`, `compareTo` và những lời gọi mà thuật toán có thể sử dụng. Khi implementation đổi cách tính nhưng vẫn đúng về số tiền, test lại phải sửa. Một `BigDecimal` thật đã có sẵn phép toán xác định, nhanh và không phụ thuộc I/O; tạo nó trực tiếp thường đơn giản và đáng tin hơn.

Ngược lại, `PriceCatalog` là một **cổng phụ thuộc** có thể truy vấn database, cache hoặc dịch vụ khác. Đây là nơi mock có ích: test kiểm soát kết quả tìm giá mà không cần kết nối hệ thống thật.

> **Nguyên tắc:** dùng object thật cho dữ liệu và value object; dùng mock cho cộng tác viên có hành vi cần cô lập. Nếu một kiểu JDK đại diện cho dịch vụ hoặc tài nguyên (ví dụ `Clock`, `HttpClient`, `Executor`, `FileSystem`), hãy quyết định theo vai trò của nó, không chỉ theo việc nó thuộc JDK.

### Sau bài học, bạn sẽ có thể

- Phân biệt value object, collection, kiểu dữ liệu JDK và dependency có hành vi.
- Giải thích vì sao mock `BigDecimal`, `Optional`, `List` hoặc `Currency` thường làm test yếu và khó đọc.
- Dùng object thật trong stubbing, verification và assertion.
- Kiểm tra equality theo giá trị, hiểu khác biệt giữa `equals()` và `compareTo()` của `BigDecimal`.
- Dùng `Clock.fixed(...)` để kiểm thử thời gian xác định thay vì mock `Instant` hoặc gọi giờ hệ thống tùy tiện.
- Chọn `List.of(...)`, `Optional.of(...)`, `URI.create(...)`, `UUID.fromString(...)` và các factory JDK để tạo fixture.
- Nhận diện trường hợp nên dùng fake, mock một port hoặc integration test.
- Tránh nhầm khả năng kỹ thuật mock một class final với việc mock đó có ý nghĩa về mặt thiết kế hay không.

## 2. Value object là dữ liệu có ý nghĩa bằng giá trị

Một **value object** mô tả một giá trị trong domain. Hai instance khác nhau có thể đại diện cùng một giá trị nếu các thuộc tính của chúng bằng nhau theo quy tắc của kiểu.

Ví dụ một mã tiền tệ, khoảng thời gian, địa chỉ email đã chuẩn hóa hoặc số tiền thường được dùng như giá trị:

~~~java
record MoneyAmount(
    java.math.BigDecimal value,
    java.util.Currency currency
) {}
~~~

Ta có thể tạo hai object độc lập:

~~~java
MoneyAmount first = new MoneyAmount(
    new java.math.BigDecimal("125.00"),
    java.util.Currency.getInstance("USD")
);
MoneyAmount second = new MoneyAmount(
    new java.math.BigDecimal("125.00"),
    java.util.Currency.getInstance("USD")
);

assertEquals(first, second);
assertNotSame(first, second);
~~~

Hai object không cùng tham chiếu, nhưng record tự sinh `equals()` và `hashCode()` dựa trên các component. Đó là đúng tinh thần **value equality**.

Một mock không mang ngữ nghĩa dữ liệu này. Nó là đối tượng được Mockito quản lý để ghi nhận lời gọi và trả lời theo cấu hình. Dù Mockito có thể mock nhiều class final trong môi trường hỗ trợ, một mock `MoneyAmount` không tự động trở thành một số tiền hợp lệ.

| Câu hỏi | Value object | Collaborator / dependency |
| --- | --- | --- |
| Vai trò | Mô tả một giá trị hoặc dữ liệu | Thực hiện hành vi, truy cập tài nguyên hoặc điều phối công việc |
| Ví dụ | `Money`, `Currency`, `Instant`, `OrderId`, `List<LineItem>` | `PriceCatalog`, `PaymentGateway`, `EmailSender`, `Clock` |
| Điều cần test | Giá trị, invariant, phép toán, equality | Lời gọi, kết quả phụ thuộc, lỗi và tác dụng phụ |
| Test double thường dùng | Thường không cần | Mock hoặc fake có thể phù hợp |
| Ví dụ fixture | `new BigDecimal("12.50")` | `mock(PriceCatalog.class)` |

`Clock` nằm trong JDK nhưng không phải một value object thông thường: nó cung cấp thời gian tại thời điểm được hỏi. Với `Clock`, ta thường dùng implementation thật có thời điểm cố định (`Clock.fixed`) để kết quả xác định.

## 3. Vì sao mock value object thường tạo ra test kém?

Mock một giá trị thường gây ra bốn vấn đề.

**Thứ nhất, mất ngữ nghĩa thật.** Một `BigDecimal` thật biết cộng, nhân, so sánh và xử lý scale theo hợp đồng JDK. Mock chỉ làm những gì test đã stub; phép toán chưa stub có thể trả default answer hoặc hành vi không giống số học.

**Thứ hai, phải stub quá nhiều.** Test muốn tính tổng có thể phải thiết lập nhiều lời gọi `multiply`, `add`, `compareTo` và `scale`. Khi code đổi thứ tự phép tính hoặc dùng API khác tương đương, setup không còn khớp.

**Thứ ba, equality không còn đại diện cho domain.** Một mock không phải fixture giá trị mong đợi. So sánh mock với object thật không chứng minh hai giá trị tương đương.

**Thứ tư, test có thể lặp lại implementation.** Nếu production tính tiền bằng `multiply`, test lại stub `multiply` trả đúng kết quả mong đợi, test chỉ xác nhận cấu hình của chính nó chứ không kiểm tra phép toán thật.

Ví dụ anti-pattern:

~~~java
// Không nên mock một giá trị số để thay thế phép toán thật.
BigDecimal amount = mock(BigDecimal.class);
when(amount.multiply(BigDecimal.valueOf(2)))
    .thenReturn(new BigDecimal("20.00"));
~~~

Đoạn này có thể biên dịch trong cấu hình Mockito hỗ trợ mock kiểu đó, nhưng nó không kiểm tra `BigDecimal.multiply` hoạt động đúng. Nó chỉ khai báo một phản hồi giả cho đúng một lời gọi. Hãy tạo `new BigDecimal("10.00")` rồi gọi phép nhân thật.

### Cô lập I/O, không cô lập phép cộng

Test unit không cần kết nối database để kiểm tra công thức tính tổng. Ta có thể mock repository trả về một giá trị thật, rồi để Java thực hiện phép toán thật:

~~~java
when(catalog.find("SKU-1"))
    .thenReturn(Optional.of(
        new ProductPrice(
            "SKU-1",
            new BigDecimal("12.50"),
            Currency.getInstance("USD")
        )
    ));
~~~

`PriceCatalog` là mock; `Optional`, `ProductPrice`, `BigDecimal` và `Currency` là object thật. Cách kết hợp này vừa cô lập dependency, vừa giữ logic giá trị đúng với JDK/domain.

## 4. Những kiểu JDK thường nên tạo thật

| Kiểu dữ liệu | Cách tạo fixture thật | Vì sao thường không cần mock |
| --- | --- | --- |
| `String` | `"ORD-42"` | Là giá trị bất biến, equality rõ |
| `BigDecimal` | `new BigDecimal("19.95")` | Có số học và quy tắc scale thật |
| `Currency` | `Currency.getInstance("VND")` | Là đối tượng mô tả mã tiền tệ |
| `Instant` | `Instant.parse("2026-06-01T10:15:30Z")` | Là mốc thời gian cụ thể |
| `LocalDate` | `LocalDate.of(2026, 6, 1)` | Là ngày theo lịch, không cần I/O |
| `Duration` | `Duration.ofMinutes(15)` | Là khoảng thời gian có phép toán thật |
| `UUID` | `UUID.fromString("123e4567-e89b-12d3-a456-426614174000")` | Có thể tạo ID xác định cho test |
| `URI` | `URI.create("https://example.test/orders/42")` | Parser và equality có sẵn |
| `Optional<T>` | `Optional.of(value)` / `Optional.empty()` | Là container giá trị thật |
| `List<T>` | `List.of(...)` / `new ArrayList<>(...)` | Có semantics collection, iteration và equality |
| `Set<T>` | `Set.of(...)` / `new HashSet<>(...)` | Thể hiện membership và uniqueness |
| `Map<K,V>` | `Map.of(...)` / `new HashMap<>(...)` | Lưu trữ và truy xuất dữ liệu thật |
| `Locale` | `Locale.forLanguageTag("vi-VN")` | Là cấu hình locale dạng giá trị |
| `ZoneId` | `ZoneId.of("Asia/Ho_Chi_Minh")` | Mô tả múi giờ theo API JDK |

Đây là các ví dụ thường gặp, không phải quy tắc cấm mock mọi class trong `java.*`. Một số kiểu JDK đại diện cho tài nguyên, callback hoặc dịch vụ. Chọn test double theo **vai trò và hợp đồng** của đối tượng.

## 5. Ví dụ xuyên suốt: báo giá với BigDecimal, Currency, Optional và Clock

Ta xây dựng `QuoteService`. Service lấy giá sản phẩm từ một catalog, nhân giá đơn vị với số lượng, kiểm tra currency và gắn thời điểm tạo báo giá.

**Phân chia trách nhiệm:**

- `PriceCatalog`: dependency có thể truy vấn nguồn ngoài, được mock.
- `ProductPrice`, `QuoteRequest`, `Quote`: dữ liệu/value object, tạo thật.
- `BigDecimal`, `Currency`, `Optional`, `Instant`: kiểu JDK, tạo thật.
- `Clock`: nguồn thời gian được inject; dùng `Clock.fixed(...)` để test xác định.

### 5.1. Các record và exception

~~~java
package example.pricing;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;

record ProductPrice(
    String sku,
    BigDecimal unitPrice,
    Currency currency
) {}

record QuoteRequest(
    String sku,
    int quantity,
    Currency currency
) {}

record Quote(
    String sku,
    BigDecimal total,
    Currency currency,
    Instant createdAt
) {}

final class ProductNotFoundException extends RuntimeException {
    ProductNotFoundException(String sku) {
        super("Product not found: " + sku);
    }
}

final class CurrencyMismatchException extends RuntimeException {
    CurrencyMismatchException(String sku) {
        super("Currency mismatch: " + sku);
    }
}
~~~

### 5.2. Dependency và service thật

~~~java
package example.pricing;

import java.math.BigDecimal;
import java.time.Clock;
import java.util.Optional;

interface PriceCatalog {
    Optional<ProductPrice> find(String sku);
}

final class QuoteService {
    private final PriceCatalog catalog;
    private final Clock clock;

    QuoteService(PriceCatalog catalog, Clock clock) {
        this.catalog = catalog;
        this.clock = clock;
    }

    Quote quote(QuoteRequest request) {
        if (request == null
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || request.currency() == null) {
            throw new IllegalArgumentException("Invalid quote request");
        }

        Optional<ProductPrice> found =
            catalog.find(request.sku());

        ProductPrice product = found.orElseThrow(
            () -> new ProductNotFoundException(request.sku())
        );

        if (!product.currency().equals(request.currency())) {
            throw new CurrencyMismatchException(request.sku());
        }

        BigDecimal total = product.unitPrice().multiply(
            BigDecimal.valueOf(request.quantity())
        );

        return new Quote(
            product.sku(),
            total,
            product.currency(),
            clock.instant()
        );
    }
}
~~~

Điểm cần chú ý: `QuoteService` dùng `Optional` thật để biểu diễn có/không có giá. Nó dùng `BigDecimal` thật để nhân tiền và `Currency` thật để so sánh currency. Chỉ `PriceCatalog` là mock vì nó đại diện nguồn dữ liệu ngoài.

~~~mermaid
flowchart LR
    T["JUnit test"] --> S["QuoteService thật"]
    S --> C["PriceCatalog mock"]
    C --> O["Optional thật"]
    O --> P["ProductPrice thật"]
    S --> B["BigDecimal thật"]
    S --> M["Currency thật"]
    S --> K["Clock.fixed thật"]
    S --> Q["Quote thật"]
    T --> A["Assert Quote và verify Catalog"]
~~~

## 6. Test thành công: chỉ mock catalog, giữ các value object thật

~~~java
package example.pricing;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Currency;
import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class QuoteServiceTest {
    @Mock PriceCatalog catalog;

    private final Instant fixedInstant =
        Instant.parse("2026-06-01T10:15:30Z");

    private final Clock fixedClock =
        Clock.fixed(fixedInstant, ZoneOffset.UTC);

    private QuoteService service;

    @BeforeEach
    void setUp() {
        service = new QuoteService(catalog, fixedClock);
    }

    @Test
    void calculatesQuoteUsingRealJdkValues() {
        Currency usd = Currency.getInstance("USD");
        ProductPrice price = new ProductPrice(
            "SKU-BOOK",
            new BigDecimal("12.50"),
            usd
        );

        when(catalog.find("SKU-BOOK"))
            .thenReturn(Optional.of(price));

        QuoteRequest request = new QuoteRequest(
            "SKU-BOOK", 3, usd
        );

        Quote actual = service.quote(request);

        Quote expected = new Quote(
            "SKU-BOOK",
            new BigDecimal("37.50"),
            usd,
            fixedInstant
        );

        assertEquals(expected, actual);
        verify(catalog).find("SKU-BOOK");
    }
}
~~~

Kết quả được tính bởi phép toán `BigDecimal` thật: `12.50 × 3 = 37.50`. Test không stub `multiply(...)`, `Currency.equals(...)`, `Optional.orElseThrow(...)` hay `Clock.instant()`.

Vì `Quote` là record, `assertEquals(expected, actual)` kiểm tra các component theo `equals()`. `BigDecimal.equals()` có tính đến scale; ở đây expected và actual đều dùng scale 2 (`37.50`), nên equality đúng.

**Một test tốt không cần mock tất cả giá trị để điều khiển mọi dòng code.** Ta chỉ cần stub catalog trả về `Optional` thật chứa `ProductPrice` thật; phần logic tính giá được thực thi bình thường.

## 7. Optional: dùng of và empty thay vì mock container

`Optional<T>` biểu diễn sự có mặt hoặc vắng mặt của một giá trị. Tạo nó trực tiếp:

~~~java
Optional<ProductPrice> found =
    Optional.of(new ProductPrice(
        "SKU-BOOK",
        new BigDecimal("12.50"),
        Currency.getInstance("USD")
    ));

Optional<ProductPrice> missing = Optional.empty();
~~~

Stubbing hai nhánh:

~~~java
when(catalog.find("SKU-BOOK"))
    .thenReturn(Optional.of(price));

when(catalog.find("SKU-MISSING"))
    .thenReturn(Optional.empty());
~~~

Test nhánh không tìm thấy:

~~~java
@Test
void missingProductUsesRealEmptyOptional() {
    when(catalog.find("SKU-MISSING"))
        .thenReturn(Optional.empty());

    ProductNotFoundException thrown = assertThrows(
        ProductNotFoundException.class,
        () -> service.quote(new QuoteRequest(
            "SKU-MISSING",
            1,
            Currency.getInstance("USD")
        ))
    );

    assertEquals("Product not found: SKU-MISSING", thrown.getMessage());
    verify(catalog).find("SKU-MISSING");
}
~~~

Đoạn này đặt trong `QuoteServiceTest` ở mục 6. `Optional.empty()` thực hiện đúng semantics của container. Mock `Optional` chỉ buộc test stub `isPresent()`, `isEmpty()`, `get()` hoặc `orElseThrow()` theo cách code hiện tại gọi; nếu code refactor từ `orElseThrow` sang `map/orElse`, setup có thể không còn phù hợp.

**Quy tắc:** mock `PriceCatalog`, không mock `Optional<ProductPrice>` mà catalog trả về.

## 8. BigDecimal: giá trị số và scale là hai điều cần phân biệt

`BigDecimal` là kiểu giá trị có quy tắc equality đặc biệt:

~~~java
BigDecimal oneDecimal = new BigDecimal("10.0");
BigDecimal twoDecimals = new BigDecimal("10.00");

assertNotEquals(oneDecimal, twoDecimals);
assertEquals(0, oneDecimal.compareTo(twoDecimals));
~~~

- `equals()` yêu cầu cả giá trị số và scale tương ứng.
- `compareTo()` so sánh giá trị số; hai số trên có kết quả bằng 0 dù scale khác nhau.

Vì vậy, khi kiểm thử tiền:

- Nếu quy ước domain yêu cầu scale cố định (ví dụ luôn lưu hai chữ số thập phân), dùng `equals()` và fixture đúng scale.
- Nếu yêu cầu chỉ quan tâm giá trị số, dùng `compareTo(...) == 0` hoặc assertion helper thể hiện rõ ý nghĩa.
- Không tự động đổi tất cả assertion sang `compareTo` vì scale/precision đôi khi là một phần của hợp đồng serialization hoặc accounting.

Ví dụ assertion chỉ so sánh giá trị số:

~~~java
assertEquals(
    0,
    actual.total().compareTo(new BigDecimal("37.5"))
);
~~~

Ví dụ assertion yêu cầu biểu diễn hai chữ số thập phân:

~~~java
assertEquals(new BigDecimal("37.50"), actual.total());
assertEquals(2, actual.total().scale());
~~~

**Đừng mock `BigDecimal` để né khác biệt scale.** Hãy quyết định semantics đúng của tiền tệ, rồi dùng `BigDecimal` thật để kiểm tra.

## 9. Currency, Instant, LocalDate và UUID: tạo giá trị xác định

Các kiểu JDK này có API tạo giá trị rõ ràng.

~~~java
Currency vnd = Currency.getInstance("VND");

Instant createdAt =
    Instant.parse("2026-06-01T10:15:30Z");

java.time.LocalDate dueDate =
    java.time.LocalDate.of(2026, 6, 15);

java.util.UUID orderId =
    java.util.UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
    );
~~~

Không cần mock `Currency`, `Instant`, `LocalDate` hay `UUID` chỉ để có thể assert chúng. Tạo một giá trị cố định giúp test dễ đọc và tái lập.

Nếu UUID được sinh bên trong service và test cần kiểm soát **nguồn sinh ID**, hãy inject một abstraction như `OrderIdGenerator` hoặc stub collaborator sinh ID. Sau đó vẫn dùng một `UUID` thật làm giá trị trả về:

~~~java
interface OrderIdGenerator {
    UUID next();
}

@Mock OrderIdGenerator idGenerator;

when(idGenerator.next())
    .thenReturn(UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000"
    ));
~~~

Mock generator vì nó là dependency cung cấp hành vi; UUID trả về là giá trị thật.

## 10. Clock: kiểu JDK có hành vi nên dùng fixed clock

Không phải mọi kiểu JDK đều là value object. `Clock` là nguồn thời gian có hành vi. Nếu code gọi `Instant.now()` trực tiếp, test phụ thuộc đồng hồ hệ thống và có thể khó tái lập. Nếu code inject `Clock`, có thể dùng implementation thật `Clock.fixed(...)`:

~~~java
Instant fixed = Instant.parse("2026-06-01T10:15:30Z");
Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

assertEquals(fixed, clock.instant());
~~~

Điều này tạo nguồn thời gian xác định mà không cần mock `Instant` hay `Clock`.

Nếu muốn dịch chuyển thời gian, JDK có `Clock.offset(...)`:

~~~java
Clock later = Clock.offset(
    Clock.fixed(fixed, ZoneOffset.UTC),
    Duration.ofMinutes(30)
);

assertEquals(
    fixed.plus(Duration.ofMinutes(30)),
    later.instant()
);
~~~

Dùng `Clock.fixed` cho test ngày giờ thường ngắn gọn, dễ hiểu và giữ đúng hành vi của API thời gian. Mock `Clock` có thể hữu ích trong trường hợp rất đặc biệt, nhưng thường không cần thiết.

**Không nên** stub `LocalDate.now()` hay `Instant.now()` như thể chúng là collaborator instance. Hãy đưa `Clock` qua constructor, hoặc bọc nguồn thời gian trong một abstraction nếu kiến trúc hiện tại yêu cầu.

## 11. Collection: dùng List, Set và Map thật

Collection là container dữ liệu có hành vi đã được JDK định nghĩa. Hãy tạo chúng thật:

~~~java
List<String> skus = List.of("BOOK-1", "PEN-1");

Set<String> uniqueSkus = Set.of("BOOK-1", "PEN-1");

Map<String, Integer> quantityBySku =
    Map.of("BOOK-1", 2, "PEN-1", 1);
~~~

Khi test cần thay đổi collection:

~~~java
List<String> mutableSkus =
    new ArrayList<>(List.of("BOOK-1", "PEN-1"));

mutableSkus.add("BAG-1");
assertEquals(3, mutableSkus.size());
~~~

Một mock `List` không có đầy đủ semantics của collection thật. Bạn có thể stub `size()` hoặc `get(0)`, nhưng iteration, `contains`, `stream`, `isEmpty` và mutation không tự động tạo thành một danh sách nhất quán. Nếu code dưới test cần xử lý danh sách, dùng `List.of(...)` hoặc `ArrayList` thật.

### Equality của collection và thứ tự

- `List.equals()` so sánh các phần tử **theo thứ tự**.
- `Set` biểu diễn membership/uniqueness; không nên dựa vào thứ tự iteration nếu implementation/contract không quy định.
- `Map.equals()` so sánh mapping key/value, không phụ thuộc thứ tự duyệt.
- Nếu thứ tự là một phần của output API, assert một `List` theo đúng thứ tự.
- Nếu chỉ quan tâm tập giá trị, hãy dùng phép so sánh phù hợp với set/multiset; đừng chuyển list sang set nếu phần tử trùng có ý nghĩa.

### Collection bất biến và collection mutable

`List.of(...)`, `Set.of(...)` và `Map.of(...)` phù hợp cho fixture không thay đổi. Chúng không cho phép thêm/xóa phần tử; thao tác mutation sẽ ném `UnsupportedOperationException`.

Nếu code cần sửa collection, dùng `new ArrayList<>(...)`, `new HashMap<>(...)` hoặc implementation phù hợp. Chọn theo hành vi mà code thật yêu cầu, không mock collection chỉ để né việc tạo dữ liệu.

## 12. URI, Path và kiểu JDK gắn với tài nguyên

`URI` và `Path` thường có thể tạo thật để kiểm tra dữ liệu định danh:

~~~java
java.net.URI endpoint =
    java.net.URI.create("https://api.example.test/orders/42");

java.nio.file.Path report =
    java.nio.file.Path.of("reports", "daily.csv");
~~~

Tuy nhiên, cần phân biệt **đối tượng mô tả tài nguyên** với **việc truy cập tài nguyên**:

- `Path.of(...)` tạo giá trị đường dẫn; không chứng minh file tồn tại.
- `Files.readString(path)` thực hiện I/O thật.
- Nếu test logic xây URL/path, tạo `URI`/`Path` thật.
- Nếu test adapter đọc/ghi file, dùng thư mục tạm (ví dụ JUnit `@TempDir`) để kiểm tra filesystem thật ở phạm vi test.
- Nếu code phải làm việc với filesystem ảo hoặc một hệ thống lưu trữ ngoài, cân nhắc abstraction cho file operations và fake/adapter test.

Không nên mock một `Path` chỉ để so sánh đường dẫn. Cũng không nên cho rằng `Path` thật đồng nghĩa đã truy cập file thật.

### Ví dụ test với thư mục tạm

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.nio.file.Files;
import java.nio.file.Path;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class ReportWriterTest {
    @TempDir
    Path tempDir;

    @Test
    void writesReportToRealTemporaryDirectory() throws Exception {
        Path report = tempDir.resolve("daily.csv");

        Files.writeString(report, "sku,quantity\nBOOK-1,2\n");

        assertTrue(Files.exists(report));
        assertEquals(
            "sku,quantity\nBOOK-1,2\n",
            Files.readString(report)
        );
    }
}
~~~

Đây là một ví dụ test filesystem thật ở thư mục tạm, không phải unit test thuần của service báo giá. Nó minh họa rằng đôi khi dùng tài nguyên thật trong phạm vi cô lập còn đơn giản hơn mock các API file.

## 13. Khi nào JDK type là dependency nên được mock hoặc bọc lại?

Không áp dụng quy tắc "thuộc JDK thì không bao giờ mock". Có những kiểu JDK đại diện cho **hành vi hoặc tài nguyên**, chứ không phải dữ liệu thuần.

| Kiểu | Vai trò | Hướng thường phù hợp |
| --- | --- | --- |
| `Clock` | Cung cấp thời gian | Ưu tiên `Clock.fixed`/`Clock.offset`; inject qua constructor |
| `HttpClient` | Gửi HTTP request, có I/O | Bọc bằng application port hoặc dùng test server/adapter test |
| `Executor` | Lên lịch/chạy task | Dùng executor xác định trong unit test hoặc abstraction phù hợp |
| `InputStream` / `Reader` | Đọc dữ liệu, có trạng thái và vòng đời | Dùng stream/string thật cho parser; mock khi kiểm tra lỗi/luồng đặc biệt |
| `FileSystem` | Tài nguyên lưu trữ | Dùng filesystem tạm/fake/adapter test theo yêu cầu |
| `RandomGenerator` | Sinh số ngẫu nhiên | Dùng seed cố định hoặc inject abstraction để kiểm soát |
| `Optional<T>` | Container giá trị | Tạo `Optional.of/empty` thật |
| `BigDecimal` | Giá trị số | Tạo thật, dùng phép toán thật |
| `List<T>` | Collection dữ liệu | Tạo list thật |
| `URI`, `UUID`, `Currency` | Value-like JDK object | Factory JDK thật |

Ví dụ `HttpClient` không cùng loại với `URI`: `URI` mô tả địa chỉ, còn `HttpClient` thực hiện request. Một test có thể tạo `URI` thật nhưng mock một port `OrderApi` để cô lập network.

**Ưu tiên bọc JDK service sau một interface của ứng dụng** nếu việc mock trực tiếp API JDK làm test phức tạp. Interface của bạn thể hiện đúng hợp đồng cần dùng và tránh buộc business logic phụ thuộc chi tiết thư viện.

## 14. Mockito vẫn dùng value object thật trong stubbing và verification

Một lý do khiến người mới mock value object là nghĩ rằng tham số trong `when` hoặc `verify` cũng cần mock. Không phải vậy.

~~~java
Currency usd = Currency.getInstance("USD");
ProductPrice expectedPrice = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    usd
);

when(catalog.find("SKU-BOOK"))
    .thenReturn(Optional.of(expectedPrice));

verify(catalog).find("SKU-BOOK");
~~~

Trong ví dụ:

- `catalog` là mock.
- `"SKU-BOOK"` là `String` thật.
- `ProductPrice` là record thật.
- `BigDecimal` và `Currency` là JDK object thật.
- `Optional` là container thật.

Mockito sử dụng đối số thật này để đối chiếu theo equality thông thường. Không cần `eq(...)` khi tất cả tham số của invocation đều là literal/value object và không kết hợp matcher khác.

Nếu một tham số dùng matcher, tất cả tham số còn lại trong cùng invocation cũng phải dùng matcher:

~~~java
verify(catalog).find(eq("SKU-BOOK"));
~~~

Ở đây chỉ có một tham số nên cú pháp hợp lệ. Với phương thức nhiều tham số, dùng `eq(value)` cho các tham số chính xác khi tham số khác đã dùng `any(...)`, `argThat(...)` hoặc `capture()`.

### same() không phải lựa chọn mặc định cho value object

`same(expected)` kiểm tra **cùng instance**. Value object thường cần equality theo giá trị:

~~~java
interface PriceSink {
    void accept(ProductPrice price);
}

PriceSink priceSink = mock(PriceSink.class);
ProductPrice expected = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    Currency.getInstance("USD")
);

// Giả sử service thật đã gửi một ProductPrice mới nhưng tương đương.
verify(priceSink).accept(expected); // Equality theo value semantics.
~~~

Chỉ dùng `same(...)` nếu identity thật sự là một phần hợp đồng, ví dụ cần giữ đúng một handle hoặc một object mutable có vòng đời cụ thể. Đối với record/immutable value object, so sánh theo giá trị thường đúng hơn.

## 15. Khi cần ArgumentCaptor, hãy capture DTO thật

Có lúc service tự tạo một object rồi chuyển tới collaborator; lúc này `ArgumentCaptor` hữu ích. Nhưng **object được capture vẫn là object thật**, không cần mock các field bên trong.

Ví dụ:

~~~java
import java.math.BigDecimal;
import java.util.Currency;

import org.mockito.ArgumentCaptor;

import static org.mockito.Mockito.*;

record PriceNotice(
    String sku,
    BigDecimal total,
    Currency currency
) {}

interface PriceNoticeSender {
    void send(PriceNotice notice);
}
~~~

Sau khi chạy service thật, capture payload:

~~~java
PriceNoticeSender sender = mock(PriceNoticeSender.class);

// Giả sử service thật đã được inject sender và đã chạy bước Act.
ArgumentCaptor<PriceNotice> captor =
    ArgumentCaptor.forClass(PriceNotice.class);

verify(sender).send(captor.capture());

PriceNotice sent = captor.getValue();
assertEquals("SKU-BOOK", sent.sku());
assertEquals(new BigDecimal("37.50"), sent.total());
assertEquals(Currency.getInstance("USD"), sent.currency());
~~~

`PriceNotice`, `BigDecimal` và `Currency` đều là giá trị thật. Captor chỉ lấy **đối số được truyền vào mock sender**.

Nếu toàn bộ expected payload đã biết và record có equality tốt, có thể dùng trực tiếp:

~~~java
verify(sender).send(new PriceNotice(
    "SKU-BOOK",
    new BigDecimal("37.50"),
    Currency.getInstance("USD")
));
~~~

Không bắt buộc dùng captor cho mọi DTO. Chọn cách ngắn và rõ nhất cho hợp đồng.

## 16. Những anti-pattern nên tránh

| Anti-pattern | Vì sao có vấn đề | Thay thế |
| --- | --- | --- |
| Mock `BigDecimal` rồi stub phép nhân | Không kiểm tra số học thật | Tạo `new BigDecimal(...)` |
| Mock `Optional` | Mất semantics container, setup bám cách code gọi | `Optional.of(...)` / `Optional.empty()` |
| Mock `List` chỉ để chứa fixture | Iteration/mutation/equality không còn là collection tự nhiên | `List.of(...)` / `ArrayList` |
| Mock `Currency`, `Instant`, `UUID` | Giá trị JDK đã có factory xác định | `getInstance`, `parse`, `fromString` |
| Dùng `same(expectedValue)` cho record | Bắt identity không cần thiết | Equality theo giá trị |
| Mock toàn bộ DTO rồi stub từng getter | Test lặp cấu trúc object và che lỗi mapping | DTO/record thật |
| Stub mọi phép toán của value object | Test trở thành bản sao implementation | Chạy phép toán thật |
| Gọi `Instant.now()` trực tiếp trong test kỳ vọng cố định | Phụ thuộc đồng hồ và thời điểm chạy | `Clock.fixed(...)` |
| Mock `Path` để kiểm tra chuỗi đường dẫn | Không kiểm tra semantics của Path | `Path.of(...)`/`resolve(...)` |
| Dùng object mutable dùng chung giữa test | Trạng thái rò rỉ, phụ thuộc thứ tự test | Fixture mới cho mỗi test |
| Chỉ so sánh ba payload với nhau | Cả ba có thể cùng sai | Thêm expected độc lập từ input |

### Anti-pattern: mock DTO để kiểm tra mapping

~~~java
// Không nên: DTO được tạo để mang dữ liệu.
ProductPrice price = mock(ProductPrice.class);
when(price.sku()).thenReturn("SKU-BOOK");
when(price.unitPrice()).thenReturn(new BigDecimal("12.50"));
when(price.currency()).thenReturn(Currency.getInstance("USD"));
~~~

Cách này biến một record/value object thành một mock có ba stub. Dùng constructor:

~~~java
ProductPrice price = new ProductPrice(
    "SKU-BOOK",
    new BigDecimal("12.50"),
    Currency.getInstance("USD")
);
~~~

Nếu muốn kiểm tra mapping từ entity sang DTO, tạo entity và DTO thật, sau đó assert các trường. Mock chỉ các cổng có hành vi bên ngoài.

## 17. Khi nào cần fake hoặc integration test thay vì object thật đơn giản?

Không phải cứ dùng object thật là đủ. Chọn mức test theo trách nhiệm:

- **Value object thuần:** tạo thật và test invariant/phép toán bằng unit test.
- **Dependency có trạng thái nhỏ:** mock với Answer ngắn hoặc fake in-memory.
- **Adapter database/HTTP/file:** unit test logic điều phối với port mock; integration test adapter với tài nguyên phù hợp.
- **Thời gian:** `Clock.fixed` cho logic thời gian; test tích hợp riêng nếu cần kiểm tra lịch scheduler thực.
- **Serialization:** tạo object thật và serialize bằng mapper thật trong test chuyên biệt; không mock `String` hoặc `Map` JSON để giả lập output.
- **Concurrency/transaction:** cần test có đồng bộ và hạ tầng phù hợp; một mock value object không chứng minh tính nguyên tử.

Một fake phù hợp khi cần nhiều thao tác phối hợp trên cùng state. Ví dụ `InMemoryPriceCatalog` có thể lưu giá trong `Map<String, ProductPrice>` thật. Nếu chỉ một test cần catalog trả về một giá cố định, mock `PriceCatalog` với `Optional.of(price)` thường ngắn hơn.

## 18. Những trường hợp dễ nhầm và cách chọn

| Trường hợp | Nên làm | Tránh |
| --- | --- | --- |
| Giá tiền trong input | `new BigDecimal("19.95")` | Mock `BigDecimal` |
| Không tìm thấy sản phẩm | Stub catalog trả `Optional.empty()` | Mock `Optional` rồi stub `isEmpty()` |
| Có danh sách dòng hàng | `List.of(line1, line2)` | Mock `List` |
| Cần ngày giờ xác định | `Clock.fixed(...)` và `Instant` thật | Dựa vào `Instant.now()` |
| ID cố định trong fixture | `UUID.fromString(...)` | Mock `UUID` |
| Kiểm tra currency | `Currency.getInstance(...)` | Mock `Currency` |
| Gọi HTTP | Mock port ứng dụng hoặc dùng test server | Mock `URI` |
| Đọc/ghi file | `Path` thật và temp directory | Mock `Path` để giả lập file tồn tại |
| Cần test event payload | Record thật + captor hoặc `eq(expected)` | Mock từng getter của event |
| Cần kiểm tra identity của resource | Có thể dùng `same` nếu hợp đồng nói rõ | Dùng `same` chỉ vì test tiện |

## 19. Bài tập thực hành

**Bài A — chọn object thật:** Viết fixture `ProductPrice` cho SKU `SKU-PEN`, giá `2.75` USD. Hãy liệt kê thành phần nào là object thật và thành phần nào nên mock khi kiểm thử `QuoteService`.

**Bài B — Optional:** Stub `PriceCatalog.find(...)` cho hai trường hợp có giá và không có giá. Dùng `Optional.of(...)` và `Optional.empty()`. Vì sao mock `Optional` không đem lại lợi ích?

**Bài C — BigDecimal:** So sánh `new BigDecimal("10.0")` và `new BigDecimal("10.00")` bằng `equals()` và `compareTo()`. Khi hợp đồng yêu cầu scale 2, assertion nào phù hợp?

**Bài D — thời gian:** Viết `Clock.fixed` ở `2026-06-01T10:15:30Z`. Dùng nó để kiểm tra `createdAt` của `Quote`. Vì sao không nên gọi `Instant.now()` trong expected?

**Bài E — collection:** Tạo hai `List<OrderLine>` có cùng phần tử nhưng khác thứ tự. Dự đoán `equals()` của chúng. Nếu API yêu cầu thứ tự, test nên assert thế nào?

**Bài F — mock hay real:** Một service gọi `HttpClient.send(...)` và xử lý response. Phân biệt `URI` (giá trị địa chỉ) với `HttpClient` (dependency có I/O). Đề xuất application port để test service.

**Bài G — captor:** Service tạo `PriceNotice` rồi gửi qua `PriceNoticeSender`. Viết `ArgumentCaptor<PriceNotice>` và assert SKU, amount, currency. Vì sao không cần mock `BigDecimal` bên trong?

**Bài H — same hay equals:** Service tạo mới một record `ProductPrice` có cùng component với fixture. Nên verify bằng equality hay `same`? Giải thích sự khác nhau.

**Bài I — Path và file thật:** Viết test dùng `@TempDir`, `Path.resolve` và `Files.writeString` để tạo file. Phần nào là unit test của logic path và phần nào kiểm tra I/O thật?

**Bài J — thiết kế test:** Một đồng nghiệp mock `BigDecimal`, `Currency`, `Optional` và `List` rồi stub hàng chục method. Hãy đề xuất thay thế bằng object thật và chỉ giữ mock ở các collaborator cần cô lập.

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | `ProductPrice`, `BigDecimal`, `Currency` thật; mock `PriceCatalog` |
| B | `Optional.of(price)` và `Optional.empty()` thật; mock catalog vì nó là cổng truy vấn |
| C | `equals()` false theo scale; `compareTo()` bằng 0; nếu scale là hợp đồng thì assert scale 2 |
| D | `Clock.fixed(instant, ZoneOffset.UTC)`; expected ổn định qua mọi lần chạy |
| E | `List.equals()` có xét thứ tự; dùng list expected nếu thứ tự là hợp đồng |
| F | `URI` là dữ liệu; `HttpClient` thực hiện I/O, có thể bọc bằng `OrderApi`/`HttpTransport` port |
| G | Capture DTO thật; `BigDecimal` thật có phép toán và equality đã định nghĩa |
| H | Equality theo component của record; `same` chỉ cho cùng instance |
| I | `Path`/`Files` thật trong thư mục tạm; đây là test I/O có phạm vi cô lập |
| J | Dựng value/collection thật; mock `PriceCatalog`, API port hoặc collaborator có side effect |

## 20. Checklist trước khi viết Mockito test

- [ ] Tôi đã xác định đối tượng là **giá trị** hay **dependency có hành vi**.
- [ ] Tôi dùng object thật cho `String`, `BigDecimal`, `Currency`, `Instant`, `Optional`, collection và value object phù hợp.
- [ ] Tôi không mock value object chỉ để kiểm soát phép toán mà JDK đã cung cấp.
- [ ] Tôi dùng mock ở ranh giới I/O hoặc collaborator cần cô lập.
- [ ] Với thời gian, tôi cân nhắc inject `Clock` và dùng `Clock.fixed`.
- [ ] Tôi hiểu `BigDecimal.equals()` và `compareTo()` có semantics khác nhau.
- [ ] Fixture collection có đúng semantics thứ tự/membership mà hợp đồng yêu cầu.
- [ ] Tôi không nhầm `Path` mô tả đường dẫn với việc file thực sự tồn tại.
- [ ] Tôi dùng `Optional.of/empty` thật để biểu diễn kết quả có/không có dữ liệu.
- [ ] Tôi dùng equality theo giá trị cho record/value object; chỉ dùng `same` khi identity thuộc hợp đồng.
- [ ] Khi capture DTO, tôi capture object thật và assert trường nghiệp vụ cần thiết.
- [ ] Mỗi test có fixture độc lập, tránh mutable state dùng chung.
- [ ] Test không stub mọi method của một kiểu dữ liệu chỉ để lặp implementation.
- [ ] Tôi đã chọn fake hoặc integration test nếu dependency có state/I/O phức tạp.
- [ ] Test bảo vệ hợp đồng công khai và vẫn bền vững khi refactor implementation.

### Tài liệu tham khảo

- [Java SE 17 — BigDecimal](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/math/BigDecimal.html)
- [Java SE 17 — Optional](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Optional.html)
- [Java SE 17 — Currency](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Currency.html)
- [Java SE 17 — Clock](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/time/Clock.html)
- [Java SE 17 — Collection](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Collection.html)
- [Mockito — stubbing, verification và mock maker](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [JUnit Jupiter User Guide](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** Mock giúp cô lập **hành vi của dependency**, không thay thế các giá trị dữ liệu đã có implementation đáng tin cậy. Hãy tạo `BigDecimal`, `Currency`, `Optional`, collection, `Instant` và value object thật; dùng `Clock.fixed` khi cần thời gian xác định; mock `PriceCatalog`, gateway hoặc port có I/O. Test sẽ đơn giản, thực thi đúng semantics Java và ít phụ thuộc vào chi tiết triển khai hơn.
