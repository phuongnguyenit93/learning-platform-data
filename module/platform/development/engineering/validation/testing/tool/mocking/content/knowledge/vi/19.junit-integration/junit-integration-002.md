# `@BeforeEach`, `@AfterEach` và giới hạn của thiết lập dùng chung

## Mục tiêu học tập

Trong một lớp kiểm thử có nhiều phương thức `@Test`, ta thường muốn tránh lặp lại việc tạo service, mock và dữ liệu đầu vào. JUnit Jupiter (JUnit 5) cung cấp `@BeforeEach` và `@AfterEach` để thiết lập và dọn dẹp **cho từng lần thực thi test**. Tuy nhiên, gom mọi lệnh `when(...).thenReturn(...)` vào `@BeforeEach` có thể làm test khó hiểu, tạo **stubbing không được dùng** và khiến kết quả phụ thuộc vào dữ liệu dùng chung.

Trong chương **Kết hợp JUnit** thuộc module thực hành test double và Mockito, bài này giúp bạn:

- Phân biệt vòng đời `@BeforeEach`, `@Test`, `@AfterEach` và phạm vi của fixture.
- Kết hợp `@ExtendWith(MockitoExtension.class)` với `@Mock`, `@Captor`, SUT thật và strict stubbing.
- Chỉ đặt **thiết lập dùng chung thực sự** vào `@BeforeEach`, để những stub đặc thù ở từng test.
- Giải thích vì sao `STRICT_STUBS` có thể báo `UnnecessaryStubbingException` khi setup chung quá rộng.
- Dùng `@AfterEach` để đóng tài nguyên thực sự cần đóng; ưu tiên `try-with-resources` cho `MockedStatic` hoặc `MockedConstruction` có phạm vi cục bộ.
- Viết test độc lập, không phụ thuộc thứ tự chạy, trạng thái mutable hoặc cấu hình từ test trước.

## 1. JUnit Jupiter gọi các phương thức vòng đời khi nào?

Trong vòng đời test thông thường, một lần thực thi diễn ra theo thứ tự:

```text
JUnit tạo/chuẩn bị test instance
    ↓
Extension thực hiện các callback thích hợp
    ↓
@BeforeEach: chuẩn bị fixture cho lần test hiện tại
    ↓
@Test: chạy kịch bản và assertion
    ↓
@AfterEach: dọn dẹp cho lần test hiện tại
    ↓
Extension hoàn tất vòng đời và kiểm tra sau test (nếu có)
```

Sơ đồ diễn tả luồng khái quát: **thứ tự chính xác của từng callback extension** còn phụ thuộc API và cấu hình JUnit. Điểm quan trọng là `@BeforeEach` và `@AfterEach` thuộc **mỗi lần thực thi test**, không phải chỉ chạy một lần cho cả lớp.

Ví dụ tối giản:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class CounterLifecycleTest {
    private int counter;

    @BeforeEach
    void setUp() {
        counter = 0;
    }

    @AfterEach
    void tearDown() {
        // Chỉ dọn dẹp nếu test có tài nguyên cần giải phóng.
    }

    @Test
    void incrementsOnce() {
        counter++;
        assertEquals(1, counter);
    }

    @Test
    void incrementsTwice() {
        counter += 2;
        assertEquals(2, counter);
    }
}
```

Với mặc định `@TestInstance(TestInstance.Lifecycle.PER_METHOD)`, JUnit Jupiter thường tạo **test instance mới cho mỗi phương thức test**. Dù vậy, `@BeforeEach` vẫn rất hữu ích để trình bày một bước khởi tạo có chủ đích, đồng nhất giữa các test.

Nếu dùng `@TestInstance(PER_CLASS)`, các phương thức có thể dùng **cùng test instance**; `@BeforeEach` vẫn chạy trước mỗi lần test, nhưng những field không được đặt lại có thể giữ trạng thái từ lần trước. Không nên dựa vào việc JUnit tình cờ chạy test theo một thứ tự cụ thể.

## 2. Phân biệt ba nhóm thiết lập

Trong test Mockito, cần tách rõ ba việc:

| Nhóm | Ví dụ | Vị trí thường phù hợp |
|---|---|---|
| **Khởi tạo cấu trúc chung** | Tạo `OrderService` thật từ `@Mock PriceCatalog` và `@Mock ReceiptSender` | `@BeforeEach` |
| **Stubbing cho kịch bản** | `when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L)` | **Bên trong test cần stub đó** |
| **Dọn tài nguyên** | Đóng `MockedStatic`, session hoặc resource có vòng đời rõ ràng | `try-with-resources` hoặc `@AfterEach` |

Điều không nên làm là coi `@BeforeEach` như “kho chứa tất cả stubbing có thể cần”, rồi hi vọng từng test bỏ qua những stub không liên quan. **Tái sử dụng code setup** không phải mục tiêu cao hơn **tính độc lập và dễ đọc** của test.

Một mô hình thường phù hợp:

```java
@Mock PriceCatalog catalog;
@Mock ReceiptSender sender;
private OrderService service;

@BeforeEach
void setUp() {
    service = new OrderService(catalog, sender);
}

// Mỗi @Test tự stub những phản hồi của dependency mà nó cần.
```

`@Mock` được Mockito khởi tạo thông qua extension; `OrderService` vẫn là đối tượng thật. Không cần `Mockito.mock(...)` cho service chứa logic đang được kiểm tra.

## 3. Ví dụ xuyên suốt: service đặt hàng và hai phụ thuộc

Giả sử service nhận mã sản phẩm, số lượng và email. Nó truy vấn giá, tính tổng, gửi biên lai và trả kết quả. Nếu input không hợp lệ, nó phải dừng **trước khi gọi phụ thuộc**.

**Mã ứng dụng (Java 17+):**

```java
record Receipt(String sku, int quantity, long totalCents) {}

record OrderResult(String sku, long chargedCents) {}

interface PriceCatalog {
    long unitPriceCents(String sku);
}

interface ReceiptSender {
    void send(String email, Receipt receipt);
}

final class OrderService {
    private final PriceCatalog catalog;
    private final ReceiptSender sender;

    OrderService(PriceCatalog catalog, ReceiptSender sender) {
        this.catalog = catalog;
        this.sender = sender;
    }

    OrderResult place(String sku, int quantity, String email) {
        if (sku == null || sku.isBlank()
                || quantity <= 0
                || email == null || email.isBlank()) {
            throw new IllegalArgumentException("Invalid order");
        }

        long price = catalog.unitPriceCents(sku);
        if (price <= 0) {
            throw new IllegalStateException("Price unavailable");
        }

        long total = Math.multiplyExact(price, quantity);
        sender.send(email, new Receipt(sku, quantity, total));
        return new OrderResult(sku, total);
    }
}
```

Trong các test dưới đây, `PriceCatalog` và `ReceiptSender` là mock. Mockito không đọc kho giá thật hoặc gửi email thật. `OrderService` **phải là SUT thật** để ta kiểm tra validation, phép nhân và quyết định khi nào gửi biên lai.

## 4. Cách viết nên dùng: chung phần khởi tạo, riêng phần stubbing

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;

    private OrderService service;

    @BeforeEach
    void setUp() {
        // Chỉ thiết lập đối tượng và quan hệ phụ thuộc dùng chung.
        service = new OrderService(catalog, sender);
    }

    @Test
    void sendsReceiptForValidOrder() {
        // Given: chỉ test này mới cần có đơn giá.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);

        // When
        OrderResult result = service.place(
            "SKU-7", 2, "an@example.com"
        );

        // Then
        assertEquals(new OrderResult("SKU-7", 5_000L), result);
        verify(sender).send(
            "an@example.com",
            new Receipt("SKU-7", 2, 5_000L)
        );
    }

    @Test
    void rejectsBlankSkuWithoutTouchingCollaborators() {
        // Given: không cần stubbing vì validation phải dừng sớm.

        // When + Then
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(" ", 2, "an@example.com")
        );
        verifyNoInteractions(catalog, sender);
    }

    @Test
    void doesNotSendReceiptWhenPriceUnavailable() {
        // Given: riêng nhánh không có giá cần giá không hợp lệ.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(0L);

        // When + Then
        assertThrows(
            IllegalStateException.class,
            () -> service.place("SKU-7", 2, "an@example.com")
        );
        verifyNoInteractions(sender);
    }
}
```

**Tại sao cách này ổn định?**

- Cả ba test có cùng SUT và dependency, vì vậy constructor đặt ở `@BeforeEach` là hợp lý.
- Hai test cần truy vấn catalog khai báo **câu trả lời riêng**, tránh phụ thuộc dữ liệu mặc định không rõ nghĩa.
- Test validation không stub gì; `verifyNoInteractions` bảo vệ yêu cầu **không có side effect khi input sai**.
- Test thành công assert **kết quả** và verify **dữ liệu biên lai** — không kiểm tra mọi bước nội bộ chỉ vì Mockito cho phép.

`Receipt` là `record`, nên phép so sánh bằng giá trị phù hợp. Với DTO phức tạp hoặc object mutable, `ArgumentCaptor<Receipt>` có thể hữu ích để kiểm tra các trường cụ thể; không bắt buộc phải thêm captor khi so sánh trực tiếp đã đủ.

## 5. Cách viết dễ gây lỗi: stub tất cả trong `@BeforeEach`

Xét phiên bản sau. Nó có vẻ giảm lặp dòng `when(...)`, nhưng lại tạo một stub không được sử dụng ở test validation:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OversharedStubbingExampleTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;
    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(catalog, sender);
        // Không nên: mọi test đều tạo stub, dù chưa chắc cần.
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
    }

    @Test
    void rejectsBlankSku() {
        assertThrows(
            IllegalArgumentException.class,
            () -> service.place(" ", 2, "an@example.com")
        );
    }
}
```

Với `MockitoExtension` dùng **`STRICT_STUBS`**, assertion về validation có thể PASS, nhưng sau test Mockito phát hiện stub `unitPriceCents("SKU-7")` không được dùng và báo **`UnnecessaryStubbingException`**.

Lỗi không có nghĩa validation của service sai. Nó cho biết fixture đã chuẩn bị một hành vi **không thuộc kịch bản đang kiểm tra**. Cách sửa ưu tiên: xóa dòng stub khỏi `@BeforeEach` và đặt nó vào test thành công nếu thực sự cần.

### Vì sao không nên xử lý bằng `lenient()` ngay?

```java
// Có thể làm mất cảnh báo, nhưng không làm test rõ hơn:
lenient().when(catalog.unitPriceCents("SKU-7"))
    .thenReturn(2_500L);
```

`lenient()` hữu ích cho một số trường hợp đặc biệt có lý do, nhưng dùng nó để giữ lại một stub vô nghĩa là **che nguyên nhân thay vì sửa fixture**. Nếu mọi test trong lớp đều phải dùng một stub chung, hãy xác nhận điều đó qua các kịch bản thực tế; nếu chỉ một phần cần, đưa stub tới đúng các test đó.

## 6. Helper dùng chung có điều kiện: giảm lặp mà không tạo stub thừa

Nếu nhiều test đều cần một sản phẩm có đơn giá, có thể tạo helper **không chạy tự động**:

```java
private void givenPrice(String sku, long cents) {
    when(catalog.unitPriceCents(sku)).thenReturn(cents);
}
```

Trong test:

```java
@Test
void discountsAreNotAppliedToBasePrice() {
    givenPrice("SKU-7", 2_500L);

    assertEquals(
        new OrderResult("SKU-7", 5_000L),
        service.place("SKU-7", 2, "an@example.com")
    );
}
```

Ở đây `givenPrice` là helper minh họa **nằm trong cùng test class** có field `catalog` và `service` của mục 4. Lợi ích của helper là diễn đạt dữ liệu đầu vào bằng ngôn ngữ dễ hiểu. Tuy nhiên, nếu helper chỉ thay thế một dòng rõ ràng bằng một tên hàm mơ hồ như `initAllMocks()`, nó có thể làm người đọc khó tìm nguyên nhân khi test fail.

**Nguyên tắc:** trích xuất helper cho setup lặp lại **có ý nghĩa**, không phải cho mọi lệnh Mockito một cách máy móc. Helper không nên chứa assertion hoặc tương tác với nhiều dependency không liên quan đến tên của nó.

## 7. `@AfterEach` thực sự nên làm gì?

`@AfterEach` chạy sau mỗi lần thực thi test và thường dùng để **giải phóng tài nguyên do test sở hữu**: đóng session/connection test, xóa file tạm đặc thù, hủy đăng ký listener hoặc kết thúc một scoped mock.

Nó **không phải** nơi phải đặt `Mockito.reset(mock)` cho mọi mock chỉ để chuẩn bị test tiếp theo. Khi dùng `MockitoExtension` và fixture độc lập từng test, các mock được quản lý theo vòng đời test; việc reset thường làm mất stubbing/lịch sử tương tác không cần thiết và có thể che lỗi thiết kế.

| Tình huống | Có cần `@AfterEach`? | Cách xử lý ưu tiên |
|---|---|---|
| `@Mock` field do `MockitoExtension` quản lý | **Không** chỉ để reset | Để extension quản lý |
| SUT thật chỉ chứa logic thuần | Thường **không** | Không cần cleanup giả |
| `MockedStatic` chỉ dùng trong một test | Thường **không** | Dùng `try-with-resources` ngay trong test |
| Scoped mock mở từ `@BeforeEach` | **Có**, nếu chọn cách mở ở lifecycle | Đóng đúng scope ở `@AfterEach` |
| File/connection/listener test được tạo thủ công | Thường **có** hoặc dùng `AutoCloseable` cục bộ | Dọn đúng tài nguyên |
| Biến static mutable của ứng dụng bị test thay đổi | Có thể cần khôi phục riêng | Không nghĩ rằng Mockito tự rollback |

Với JUnit Jupiter, `@AfterEach` là hook cleanup, và test framework vẫn có thể gọi nó khi test thất bại. Tuy nhiên, nếu một resource được mở ở phạm vi cục bộ, **`try-with-resources` gần nơi mở** thường giúp người đọc thấy rõ ownership hơn.

## 8. Ví dụ `try-with-resources`: scoped static mock không rò rỉ

Mockito có các bộ điều khiển `MockedStatic<T>` và `MockedConstruction<T>` cho static/constructor mocking. Chúng không phải instance mock thông thường; **phải đóng** để tránh phạm vi mock tồn tại trên thread đang giữ đăng ký.

Ví dụ dùng hàm static có kết quả thật xác định:

```java
final class LegacyFeeTable {
    private LegacyFeeTable() {}

    static int percent() {
        return 2;
    }
}

final class FeeCalculator {
    long withFee(long amount) {
        if (amount < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        return Math.addExact(
            amount,
            Math.multiplyExact(amount, LegacyFeeTable.percent()) / 100
        );
    }
}
```

Unit test:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class FeeCalculatorScopedTest {
    @Test
    void restoresRealStaticBehaviorAfterEachLocalScope() {
        FeeCalculator calculator = new FeeCalculator();
        assertEquals(102L, calculator.withFee(100L));

        try (MockedStatic<LegacyFeeTable> fees =
                 mockStatic(LegacyFeeTable.class)) {
            fees.when(LegacyFeeTable::percent).thenReturn(5);

            assertEquals(105L, calculator.withFee(100L));
            fees.verify(LegacyFeeTable::percent);
        }

        // Sau khi close(), lời gọi static chạy logic thật.
        assertEquals(2, LegacyFeeTable.percent());
        assertEquals(102L, calculator.withFee(100L));
    }
}
```

Tại đây, `try-with-resources` gọi `close()` cả khi assertion trong scope ném lỗi. Phần Then và `verify` đều nằm **trong scope còn mở**. Điều này quan trọng vì `MockedStatic` không có cùng vòng đời với một `@Mock` instance.

`reset()` hay `clearInvocations()` trên scoped mock không thay thế `close()`: chúng thay đổi trạng thái stubbing/lịch sử, không kết thúc việc đăng ký intercept.

### Khi bắt buộc mở scope ở `@BeforeEach`

Đây là một lựa chọn khác, nhưng có chi phí quản lý field và cleanup:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mockStatic;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;

class FeeCalculatorLifecycleScopeTest {
    private MockedStatic<LegacyFeeTable> fees;

    @BeforeEach
    void openScope() {
        fees = mockStatic(LegacyFeeTable.class);
    }

    @AfterEach
    void closeScope() {
        if (fees != null) {
            fees.close();
            fees = null;
        }
    }

    @Test
    void quotesFivePercent() {
        fees.when(LegacyFeeTable::percent).thenReturn(5);
        assertEquals(105L, new FeeCalculator().withFee(100L));
    }
}
```

**Không** mở một `MockedStatic` dùng chung trong `@BeforeAll` rồi để nhiều test kế thừa vô thời hạn, trừ khi bạn thật sự kiểm soát được scope/thread/lifecycle. Mock static có phạm vi gắn với **thread tạo scope**; một lời gọi ở thread khác (ví dụ `CompletableFuture`) không tự động chịu stub ở thread JUnit. Dù tránh việc các test dùng chung một Java field, bạn vẫn phải đóng scope chính xác để không làm ảnh hưởng test chạy tiếp trên cùng thread.

## 9. `MockitoAnnotations.openMocks(this)`: dùng khi không có extension

`@ExtendWith(MockitoExtension.class)` thường là cách gọn nhất khi kết hợp JUnit 5 và Mockito. Nếu môi trường không dùng extension, bạn có thể khởi tạo annotation thủ công:

```java
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.mockito.Mock;
import org.mockito.MockitoAnnotations;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

class ManualMockitoInitializationTest {
    @Mock PriceCatalog catalog;
    @Mock ReceiptSender sender;

    private AutoCloseable mocks;
    private OrderService service;

    @BeforeEach
    void setUp() {
        mocks = MockitoAnnotations.openMocks(this);
        service = new OrderService(catalog, sender);
    }

    @AfterEach
    void tearDown() throws Exception {
        if (mocks != null) {
            mocks.close();
        }
    }

    @Test
    void quotesPrice() {
        when(catalog.unitPriceCents("SKU-7")).thenReturn(2_500L);
        assertEquals(
            new OrderResult("SKU-7", 5_000L),
            service.place("SKU-7", 2, "an@example.com")
        );
    }
}
```

`openMocks(this)` trả một `AutoCloseable` cần được đóng theo vòng đời. **Không dùng đồng thời `MockitoExtension` và `openMocks(this)` chỉ để khởi tạo cùng những field `@Mock`**, vì điều này có thể tạo ra nhiều lần khởi tạo và làm rối người đọc về instance nào đang được SUT sử dụng.

Quan trọng: `openMocks(this)` không phải sự thay thế đầy đủ cho cơ chế **strictness và phiên làm việc** của `MockitoExtension`. Nếu dự án cần quản lý nghiêm ngặt stubbing mà không dùng extension, có thể dùng `MockitoSession` với `finishMocking()` trong cleanup; đừng tự suy rằng mọi quy tắc strict stubbing tự kích hoạt chỉ vì các annotation đã được khởi tạo.

## 10. `@Mock`, `@Captor`, `@InjectMocks` và giới hạn của “tự động”

`MockitoExtension` thường khởi tạo các field đánh dấu `@Mock`, `@Spy`, `@Captor` và thực hiện cơ chế injection cho `@InjectMocks` phù hợp. Tuy nhiên:

- `@Mock` tạo test double; **không tự lựa chọn stub đúng nghiệp vụ**.
- `@Captor` tạo captor; **không tự capture** bất cứ lời gọi nào. Bạn vẫn cần `verify(mock).method(captor.capture())`.
- `@Spy` cho phép dùng một phần hành vi thật; nếu stub bằng `when(spy.method())`, phương thức thật **có thể chạy trong lúc Arrange**.
- `@InjectMocks` là tiện ích để Mockito thử đưa các mock vào SUT theo constructor/setter/field. Nó **không phải dependency injection container hoàn chỉnh**, không bảo đảm mọi dependency được inject như kỳ vọng và không biến SUT thành mock.

Khi ví dụ chỉ có hai dependency, lệnh `service = new OrderService(catalog, sender)` trong `@BeforeEach` thường rõ hơn và giúp người đọc biết **SUT đang nhận đúng mock nào**. Với SUT nhiều dependency, `@InjectMocks` có thể giảm boilerplate, nhưng hãy hiểu các quy tắc injection và ưu tiên thiết kế constructor rõ ràng ở production.

## 11. Những giới hạn khác của thiết lập dùng chung

### 11.1. Dữ liệu mutable và trạng thái giữa các test

Nếu `@BeforeEach` gán một `List` mới vào field, test thường có dữ liệu riêng:

```java
private java.util.List<String> events;

@BeforeEach
void setUpEvents() {
    events = new java.util.ArrayList<>();
}
```

Nhưng nếu `events` được khai báo `static` và nhiều test sửa cùng một danh sách, việc tạo lại field khác **không bảo đảm** loại bỏ trạng thái đã chia sẻ. Tương tự, `@TestInstance(PER_CLASS)` có thể giữ các field mutable nếu setup không chủ động đặt lại.

Chỉ dùng dữ liệu dùng chung bất biến và rõ ràng (ví dụ hằng số `"SKU-7"`, value object bất biến) khi chúng thực sự giống nhau ở mọi kịch bản.

### 11.2. Thứ tự test và test chạy song song

Không nên thiết kế “test A tạo dữ liệu, test B sử dụng dữ liệu từ test A”. JUnit có thể chạy test độc lập, chọn một method từ IDE hoặc chạy song song. Mỗi test phải có **Given tự đủ**, không lệ thuộc một lần gọi `when(...)` trong test khác.

Với `@ParameterizedTest`, `@BeforeEach` và `@AfterEach` cũng tham gia cho **từng lượt invocation**, không phải chỉ một lần cho cả tập dữ liệu. Đây là lợi thế nếu setup/cleanup theo lượt đúng cách, nhưng cũng có nghĩa stub thừa trong `@BeforeEach` sẽ lặp lại vấn đề ở nhiều lượt.

### 11.3. `@Nested` và setup kế thừa

JUnit Jupiter hỗ trợ `@Nested` cho những nhóm kịch bản có Given chung. Các callback `@BeforeEach` ở lớp bao ngoài và lớp nested có thể cùng chạy theo thứ tự từ ngoài vào trong; `@AfterEach` theo chiều dọn dẹp ngược lại. Điều này làm setup dễ **xếp chồng**: nếu lớp ngoài stub quá nhiều, test nested cho validation vẫn có thể gặp unused stubbing.

Hãy giữ setup lớp ngoài ở mức cấu trúc chung. Những kịch bản có cùng loại stubbing có thể đưa vào nested class phù hợp, nhưng đừng để cấu trúc nested che mất dữ liệu mà mỗi test thực sự cần.

## 12. Bảng chẩn đoán lỗi thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| `UnnecessaryStubbingException` sau một test validation | `@BeforeEach` đã stub catalog dù nhánh validation không dùng | Chuyển stub sang test cần, không vội `lenient()` |
| `NullPointerException` trên field `@Mock` | Thiếu `MockitoExtension` hoặc khởi tạo annotation phù hợp | Chọn đúng một cơ chế khởi tạo |
| Test PASS riêng nhưng FAIL khi chạy cả lớp | Có state/shared static/fixture leak hoặc phụ thuộc thứ tự | Tách dữ liệu theo test, đóng scope/tài nguyên, kiểm tra globals |
| Lỗi static mock đã được đăng ký trên thread | Scope `MockedStatic` trước chưa đóng | Dùng `try-with-resources` hoặc `@AfterEach` chắc chắn |
| Test phụ thuộc giá trả về `0` hoặc `null` mặc định | Thiếu stub cho đường đi cần phản hồi | Stub riêng từng kịch bản và assert đúng hành vi |
| `reset(mock)` xuất hiện sau mọi test | Đang dọn dẹp không cần thiết hoặc che việc tái sử dụng sai fixture | Dùng mock theo từng test, bỏ reset thường lệ |
| `@InjectMocks` tạo SUT nhưng dependency vẫn `null` | Injection không đáp ứng constructor/cấu trúc cụ thể | Khởi tạo SUT tường minh và kiểm tra thiết kế |
| Test song song không nhận stub static | `MockedStatic` gắn với thread khác | Dùng dependency inject hoặc kiểm tra đúng phạm vi |
| Captor chưa có giá trị | Chưa chạy SUT hoặc chưa verify với `capture()` | Act trước, Verify sau rồi mới `getValue()` |

## 13. Quy trình viết fixture gọn và đáng tin cậy

Một cách thực hành cho từng lớp test:

1. Xác định **SUT thật** và các dependency nào cần mock/fake/spy.
2. Bật `MockitoExtension` nếu dùng JUnit 5 và cần annotation Mockito.
3. Đặt **constructor SUT và cấu trúc chung** vào `@BeforeEach`, chỉ khi nó thực sự lặp lại.
4. Trong từng test, stub **chính xác các lời gọi thuộc kịch bản**, với matcher không quá rộng.
5. Chạy SUT và assert **đầu ra, ngoại lệ hoặc trạng thái**; `verify` các side effect có ý nghĩa.
6. Đóng scoped mock/file/connection bằng `try-with-resources` hoặc cleanup được quản lý rõ ràng.
7. Nếu `STRICT_STUBS` báo stub thừa, **sửa setup** trước khi cân nhắc giảm strictness.
8. Chạy riêng từng test và toàn lớp để phát hiện nguy cơ phụ thuộc thứ tự, nhưng **không coi một lần chạy PASS là bằng chứng tuyệt đối** không có shared state.

### Bài tập mutation nhỏ

Tạm đổi mã `OrderService.place(...)`:

```diff
- sender.send(email, new Receipt(sku, quantity, total));
+ sender.send("wrong@example.com", new Receipt(sku, quantity, total));
```

Test `sendsReceiptForValidOrder` phải FAIL vì `verify(sender).send("an@example.com", ...)` bảo vệ đúng email nhận biên lai. Nếu test chỉ viết `verify(sender).send(anyString(), any(Receipt.class))`, lỗi này có thể bị bỏ sót.

Sau khi quan sát, **khôi phục mã đúng** và xác nhận test PASS. Kỹ thuật này giúp kiểm tra chất lượng assertion/verification, không cần tăng số lượng dòng `verify` vô ích.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Nên đặt `new OrderService(catalog, sender)` hay `when(catalog.unitPriceCents("SKU-7"))...` vào `@BeforeEach`?

**Đáp án:** Khởi tạo SUT là cấu trúc chung phù hợp để đặt ở `@BeforeEach`. Stub đơn giá nên nằm trong từng test thực sự cần nó; không áp dụng máy móc nếu mọi test có điều kiện khác nhau.

**Câu 2.** Vì sao test validation có thể gặp `UnnecessaryStubbingException` dù `assertThrows` đã PASS?

**Đáp án:** `@BeforeEach` đã tạo stub catalog, nhưng validation dừng trước khi truy vấn giá. Với `STRICT_STUBS`, Mockito nhận diện stub không dùng sau test.

**Câu 3.** Có phải mọi field `@Mock` đều cần `Mockito.reset(...)` trong `@AfterEach`?

**Đáp án:** Không. Với `MockitoExtension`, vòng đời mock được quản lý theo test. Việc reset thường lệ thường thừa, thậm chí làm khó phát hiện setup sai.

**Câu 4.** Phải dùng `@AfterEach` cho `MockedStatic` không?

**Đáp án:** Không bắt buộc. Nếu mở scope trong từng test, `try-with-resources` rõ và an toàn hơn. Nếu mở ở `@BeforeEach`, phải đóng ở `@AfterEach` hoặc cơ chế cleanup tương ứng.

**Câu 5.** `@TestInstance(PER_CLASS)` có thay đổi việc `@BeforeEach` chạy trước mỗi test không?

**Đáp án:** Không. `@BeforeEach` vẫn chạy cho từng lần test; điểm cần chú ý là test instance có thể được tái sử dụng, nên các field mutable cần được thiết lập lại có chủ đích.

**Câu 6.** Dùng `MockitoAnnotations.openMocks(this)` cùng `MockitoExtension` để “chắc chắn mock được tạo” có tốt không?

**Đáp án:** Không nên. Hai cơ chế có thể khởi tạo trùng field và làm rối vòng đời. Chọn một phương án phù hợp; nếu dùng `openMocks`, đóng `AutoCloseable` đúng cách.

**Câu 7.** Tại sao test không nên phụ thuộc thứ tự thực thi hoặc stub từ test trước?

**Đáp án:** JUnit có thể chạy riêng một test, đổi thứ tự hoặc chạy song song. Fixture độc lập cho từng test giúp kết quả ổn định và giảm lỗi chỉ xuất hiện trên CI.

### Ghi nhớ

- `@BeforeEach` chuẩn bị **fixture cho từng lần test**; `@AfterEach` dọn tài nguyên của lần test ấy.
- Với JUnit 5, `MockitoExtension` thường là cơ chế gọn để khởi tạo `@Mock`, `@Captor`, `@Spy` và quản lý strictness.
- Đặt **cấu trúc chung** trong setup; đặt **stubbing riêng theo hành vi** trong từng test. Setup quá rộng dễ gây `UnnecessaryStubbingException`.
- Không reset mock theo thói quen; chỉ đóng tài nguyên thật sự cần cleanup, đặc biệt các scope `MockedStatic`/`MockedConstruction`.
- `try-with-resources` thích hợp cho scope cục bộ; nếu dùng `@BeforeEach` để mở resource, phải có chiến lược đóng chắc chắn.
- Tổ chức test độc lập và kiểm tra **kết quả nghiệp vụ cùng tương tác vừa đủ**, để refactor hợp lệ không khiến test vỡ vô ích.
