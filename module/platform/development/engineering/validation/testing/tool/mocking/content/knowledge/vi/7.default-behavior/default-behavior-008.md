# Vì sao giá trị mặc định có thể làm bài kiểm thử vượt qua sai mục tiêu

## Mục tiêu học tập

Khi dùng Mockito để cô lập phụ thuộc trong unit test Java, một test hiện **xanh (PASS)** chưa chắc đã kiểm tra đúng hành vi nghiệp vụ. Đặc biệt, một **mock chưa được stub** vẫn trả về những giá trị hợp lệ về mặt kiểu dữ liệu. Nếu kết quả đó tình cờ trùng với giá trị test mong đợi, test có thể PASS **mà không chứng minh logic cần kiểm tra đã hoạt động**.

Trong chương *Hành vi mặc định* của module thực hành test double và Mockito, bài học này tập trung vào các tình huống dễ gây **false positive**: test xanh vì hành vi mặc định của mock, vì test đang gọi nhầm mock thay vì đối tượng thật, hoặc vì assertion không bảo vệ yêu cầu. Sau bài này, bạn có thể:

- Nhận biết những giá trị mà Mockito thường trả về khi chưa có stubbing.
- Giải thích vì sao một test có thể PASS dù không chạy đúng nhánh nghiệp vụ.
- Phân biệt **stub để thiết lập dữ liệu** với **assertion/verify để kiểm tra kết quả**.
- Viết test có cả đường đi thành công, thất bại và giá trị biên để tránh bỏ sót lỗi.
- Dùng `verify`, argument matcher và các kiểm tra tương tác đúng mức, hạn chế test dễ vỡ khi refactor.
- Thử một thay đổi sai có chủ đích để kiểm tra test có phát hiện sự khác biệt hay không.

## 1. Mockito làm gì khi bạn chưa stub phương thức?

Một Mockito mock mặc định thường sử dụng cơ chế `RETURNS_DEFAULTS`. Khi gọi phương thức chưa được stub, Mockito **không chạy logic thật** và cung cấp một câu trả lời mặc định phù hợp với kiểu trả về.

| Kiểu trả về của phương thức | Giá trị thường gặp trên mock chưa stub | Ví dụ |
|---|---|---|
| `boolean` | `false` | `gateway.approved()` |
| `int`, `long`, `double`... | `0`, `0L`, `0.0`... | `stock.availableUnits(sku)` |
| Kiểu tham chiếu thông thường | `null` | `repository.loadEntity(id)` |
| `Optional<T>` | `Optional.empty()` | `repository.findById(id)` |
| Các collection/stream được Mockito hỗ trợ | Collection/stream rỗng | `repository.findAll()` |
| `void` | Không thực hiện tác vụ thật | `notifier.send(...)` |

Đây là những ví dụ phổ biến với cấu hình Mockito mặc định; **không nên suy ra mọi kiểu tham chiếu đều trả về `null`**. Kiểu collection, `Optional`, một số wrapper và các `default Answer` tùy chỉnh có thể có hành vi khác. Nếu test phụ thuộc vào một quy tắc cụ thể, hãy kiểm tra phiên bản Mockito và cấu hình mock đang sử dụng.

Ví dụ độc lập:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.mock;

import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.Test;

interface CatalogGateway {
    int count();
    boolean active();
    Optional<String> findName(String code);
    List<String> allNames();
    String loadRawName(String code);
    void refresh();
}

class MockitoDefaultsTest {
    @Test
    void illustratesUnstubbedAnswers() {
        CatalogGateway catalog = mock(CatalogGateway.class);

        assertEquals(0, catalog.count());
        assertFalse(catalog.active());
        assertEquals(Optional.empty(), catalog.findName("SKU-1"));
        assertTrue(catalog.allNames().isEmpty());
        assertNull(catalog.loadRawName("SKU-1"));
        catalog.refresh(); // Không chạy triển khai thật của refresh().
    }
}
```

Test trên chủ yếu **minh họa Mockito**, chưa kiểm tra quy tắc kinh doanh nào. Việc `assertEquals(0, catalog.count())` thành công chỉ chứng minh rằng mock trả mặc định `0`; không chứng minh hệ thống đã đếm đúng sản phẩm.

> **Quy tắc nền tảng:** mock là công cụ tạo một môi trường đầu vào có thể điều khiển. Nếu mục tiêu là kiểm thử `OrderService`, phải gọi **đối tượng `OrderService` thật**; mock các phụ thuộc như `OrderRepository` hoặc `PaymentGateway` khi cần.

## 2. Ví dụ chính: `false` xuất hiện mà không có hàng tồn kho nào được thiết lập

Giả sử hệ thống đặt hàng chỉ chấp nhận đặt trước khi kho đủ số lượng. Ta có hợp đồng sau:

- Số lượng yêu cầu phải lớn hơn `0`.
- Nếu kho có **ít nhất** số lượng được yêu cầu, trả `true`.
- Nếu kho ít hơn số lượng yêu cầu, trả `false`.

**Mã Java 17+ đang được kiểm thử:**

```java
interface StockGateway {
    int availableUnits(String sku);
}

final class ReservationPolicy {
    private final StockGateway stock;

    ReservationPolicy(StockGateway stock) {
        this.stock = stock;
    }

    boolean canReserve(String sku, int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException("requested must be positive");
        }
        return stock.availableUnits(sku) >= requested;
    }
}
```

### Một test yếu nhưng vẫn PASS

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.mockito.Mockito.mock;

import org.junit.jupiter.api.Test;

class WeakReservationPolicyTest {
    @Test
    void rejectsReservation() {
        StockGateway stock = mock(StockGateway.class);
        ReservationPolicy policy = new ReservationPolicy(stock);

        // Không thiết lập kho có bao nhiêu hàng.
        boolean allowed = policy.canReserve("SKU-7", 3);

        assertFalse(allowed);
    }
}
```

Đường đi thật của test là:

1. `policy.canReserve("SKU-7", 3)` gọi `stock.availableUnits("SKU-7")`.
2. `stock` là mock và phương thức `int` **chưa được stub**, nên Mockito trả `0`.
3. `0 >= 3` là `false`, vì vậy `assertFalse(allowed)` PASS.

Test này có kiểm tra một kết quả, nhưng **không cho thấy dữ liệu kho của tình huống đã được sắp đặt có chủ đích**. Nghiêm trọng hơn, nếu ai đó sửa sai logic thành `return false;` với mọi yêu cầu, test trên **vẫn PASS**. Nó không bảo vệ yêu cầu “đủ hàng thì phải cho phép đặt”.

```diff
- return stock.availableUnits(sku) >= requested;
+ return false; // Lỗi có chủ đích: mọi yêu cầu đều bị từ chối.
```

Đây là ví dụ **test xanh sai mục tiêu**: nó chứng minh một lần từ chối, trong khi hệ thống cần phân biệt đủ và thiếu hàng.

## 3. Sửa test: nói rõ dữ liệu đầu vào và kết quả cần bảo vệ

Sử dụng Mockito `@Mock` và JUnit 5 `MockitoExtension` để cô lập kho, sau đó stub **giá trị thực sự có ý nghĩa với từng tình huống**:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ReservationPolicyTest {
    @Mock StockGateway stock;

    @Test
    void allowsReservationWhenEnoughUnitsExist() {
        when(stock.availableUnits("SKU-7")).thenReturn(5);
        ReservationPolicy policy = new ReservationPolicy(stock);

        boolean allowed = policy.canReserve("SKU-7", 3);

        assertTrue(allowed);
    }

    @Test
    void rejectsReservationWhenUnitsAreInsufficient() {
        when(stock.availableUnits("SKU-7")).thenReturn(2);
        ReservationPolicy policy = new ReservationPolicy(stock);

        boolean allowed = policy.canReserve("SKU-7", 3);

        assertFalse(allowed);
    }

    @Test
    void allowsReservationAtExactStockBoundary() {
        when(stock.availableUnits("SKU-7")).thenReturn(3);
        ReservationPolicy policy = new ReservationPolicy(stock);

        assertTrue(policy.canReserve("SKU-7", 3));
    }

    @Test
    void rejectsInvalidQuantityBeforeConsultingStock() {
        ReservationPolicy policy = new ReservationPolicy(stock);

        assertThrows(
            IllegalArgumentException.class,
            () -> policy.canReserve("SKU-7", 0)
        );
        verifyNoInteractions(stock);
    }
}
```

Lúc này, các test tách bạch bốn yêu cầu: **đủ**, **thiếu**, **vừa đủ** và **đầu vào không hợp lệ**. Nếu sửa logic thành `return false;`, test “đủ hàng” và “vừa đủ” sẽ FAIL. Nếu đổi `>=` thành `>`, test “vừa đủ” sẽ FAIL. Nếu bỏ kiểm tra số lượng không hợp lệ, test cuối có thể phát hiện sai lệch về ngoại lệ hoặc lời gọi không mong muốn.

Lưu ý:

- `when(stock.availableUnits("SKU-7")).thenReturn(5)` là **stubbing (Arrange)**: quy định mock phản hồi ra sao.
- `assertTrue(allowed)` là **assertion (Assert)**: quy định nghiệp vụ phải cho kết quả gì.
- `verifyNoInteractions(stock)` ở ca đầu vào không hợp lệ bảo vệ một **hợp đồng có ý nghĩa**: không tra kho khi yêu cầu chưa qua validation.

Trong các test thành công/thất bại còn lại, không bắt buộc phải `verify(stock).availableUnits("SKU-7")` nếu giá trị trả về đã chứng minh quy tắc cần thiết. Kiểm tra quá nhiều lời gọi phụ làm test dễ vỡ khi đổi cách thực thi mà hợp đồng vẫn đúng.

## 4. `Optional.empty()` có thể khiến test ngoại lệ xanh vì sai lý do

Giả sử nghiệp vụ lấy trạng thái một đơn hàng và phải ném lỗi khi không tìm thấy:

```java
import java.util.NoSuchElementException;
import java.util.Optional;

record Order(String id, boolean paid) {}

interface OrderRepository {
    Optional<Order> findById(String id);
}

final class OrderStatusService {
    private final OrderRepository orders;

    OrderStatusService(OrderRepository orders) {
        this.orders = orders;
    }

    boolean isPaid(String id) {
        Order order = orders.findById(id)
            .orElseThrow(() -> new NoSuchElementException("Order missing: " + id));
        return order.paid();
    }
}
```

Test sau **PASS mà không thiết lập rõ “không tồn tại đơn hàng”**:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;

import java.util.NoSuchElementException;
import org.junit.jupiter.api.Test;

class WeakOrderStatusTest {
    @Test
    void reportsMissingOrder() {
        OrderRepository repository = mock(OrderRepository.class);
        OrderStatusService service = new OrderStatusService(repository);

        assertThrows(
            NoSuchElementException.class,
            () -> service.isPaid("ORD-9")
        );
    }
}
```

Mockito trả `Optional.empty()` cho `repository.findById("ORD-9")` chưa được stub, nên `orElseThrow(...)` ném đúng loại ngoại lệ. Trên bề mặt, test đã kiểm tra trường hợp không tìm thấy; nhưng nếu mã bị sửa thành tra **một ID khác**, mock cũng trả rỗng và test vẫn PASS:

```diff
- Order order = orders.findById(id)
+ Order order = orders.findById("WRONG-ID")
      .orElseThrow(() -> new NoSuchElementException("Order missing: " + id));
```

Nếu việc **tra cứu đúng ID yêu cầu** là một phần hợp đồng, ta cần sắp đặt tình huống và kiểm tra tương tác đúng chỗ:

```java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.NoSuchElementException;
import java.util.Optional;
import org.junit.jupiter.api.Test;

class ExplicitMissingOrderTest {
    @Test
    void usesRequestedIdAndReportsMissingOrder() {
        OrderRepository repository = mock(OrderRepository.class);
        when(repository.findById("ORD-9")).thenReturn(Optional.empty());
        OrderStatusService service = new OrderStatusService(repository);

        assertThrows(
            NoSuchElementException.class,
            () -> service.isPaid("ORD-9")
        );
        verify(repository).findById("ORD-9");
    }
}
```

Một test bổ sung cho **đơn tồn tại** nên stub `Optional.of(new Order("ORD-9", true))` và `assertTrue(service.isPaid("ORD-9"))`, để phát hiện implementation luôn ném lỗi.

**Vì sao không dùng `verify(repository).findById(anyString())`?** Matcher đó chỉ kiểm tra có một chuỗi nào đó được truyền vào; nó không phát hiện `"WRONG-ID"`. Khi ID là một phần hợp đồng, kiểm tra đúng giá trị hoặc dùng `eq("ORD-9")`.

## 5. Mock nhầm chính SUT: test xanh dù logic thật chưa từng chạy

Một sai lầm khác là mock ngay **lớp cần kiểm thử** rồi so sánh kết quả mặc định:

```java
class DiscountCalculator {
    int discount(int subtotal) {
        return subtotal / 10;
    }
}
```

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.mock;
import org.junit.jupiter.api.Test;

class WeakDiscountCalculatorTest {
    @Test
    void incorrectlyTestsMockInsteadOfProductionLogic() {
        DiscountCalculator calculator = mock(DiscountCalculator.class);

        assertEquals(0, calculator.discount(1_000));
    }
}
```

Test PASS vì `discount(...)` trên mock chưa stub trả mặc định `0`. Phương thức thật **phải trả `100`**, nhưng chưa được gọi lần nào. Một test đúng cần tạo SUT thật:

```java
@Test
void calculatesTenPercentDiscount() {
    DiscountCalculator calculator = new DiscountCalculator();

    assertEquals(100, calculator.discount(1_000));
}
```

Chỉ khi lớp có phụ thuộc khó cô lập mới cần mock **phụ thuộc ấy**. Ví dụ `CheckoutService` thật được truyền `@Mock PaymentGateway`; không cần `@Mock CheckoutService` để kiểm tra thuật toán checkout.

## 6. Trả về mặc định khác với “hành vi thật sự đã được chứng minh”

Ngoài `0` và `false`, hai trường hợp hay gây hiểu nhầm là **collection rỗng** và **phương thức `void`**.

**Collection rỗng:** mock một `ProductRepository.findAll()` trả về danh sách rỗng có thể khiến `assertTrue(service.listProducts().isEmpty())` PASS. Kết quả đó chưa chứng minh service lọc, sắp xếp hay phân quyền đúng; test cần dữ liệu đầu vào làm lộ được các nhánh hành vi đó (ví dụ có ít nhất một sản phẩm được phép và một sản phẩm không được phép).

**`void` không làm gì:** mock của `Notifier.send(...)` không gửi email hoặc ghi mạng thật. `verify(notifier).send("an@example.com", "READY")` chỉ chứng minh **SUT đã yêu cầu gửi** với các đối số được kiểm tra, **không chứng minh email đã được chuyển phát**. Kiểm thử tích hợp cho adapter gửi email mới kiểm tra việc kết nối và gửi thực sự.

| Tình huống | Điều `PASS` có thể chứng minh | Điều chưa được chứng minh |
|---|---|---|
| `assertFalse(...)` sau khi mock `boolean` chưa stub | SUT cho ra `false` trong điều kiện mock mặc định | SUT có xử lý đúng trường hợp `true` hay không |
| `assertEquals(0, ...)` với mock `int` | Giá trị `0` khớp mong đợi | Đã dùng đúng nguồn số liệu hay chưa |
| `assertThrows(...)` với `Optional.empty()` mặc định | Nhánh thiếu dữ liệu tạo ra ngoại lệ | Đã tra đúng ID và xử lý dữ liệu tồn tại hay chưa |
| `verify(notifier).send(...)` | Lời gọi được ghi nhận | Email thật đã được gửi thành công |
| Stub nhiều phương thức nhưng không assert | Cách cấu hình mock đã được khai báo | Hành vi nghiệp vụ cuối cùng |

## 7. Mockito strict stubbing có tự ngăn được test xanh sai mục tiêu không?

Khi dùng `@ExtendWith(MockitoExtension.class)`, Mockito có cơ chế **strict stubbing** giúp phát hiện một số stub không được dùng và một số trường hợp đối số lời gọi khác stub đã định, tùy phiên bản và cấu hình. Ví dụ, test stub `findById("ORD-9")` nhưng code gọi `findById("WRONG-ID")` có thể bị báo mismatch hoặc unused stub.

Tuy nhiên, strict stubbing **không thay thế assertion**:

- Một mock **chưa có stub nào** trả `0`, `false`, `Optional.empty()` vẫn có thể khiến assertion yếu PASS.
- Một stub được dùng đúng cách nhưng SUT tính toán sai vẫn cần assertion trên **kết quả** để bị phát hiện.
- Dùng `lenient()` tùy tiện để che cảnh báo có thể khiến lỗi thiết lập test khó nhận ra hơn.

Hãy xem strict stubbing như một lớp hỗ trợ chất lượng fixture; nguồn xác nhận nghiệp vụ vẫn là **điều test tự mình assert/verify**.

### `RETURNS_SMART_NULLS` và `RETURNS_DEEP_STUBS` có phải thuốc chữa?

Mockito cho phép chỉ định `Answer` khác khi tạo mock (ví dụ `mock(MyType.class, RETURNS_SMART_NULLS)`). `RETURNS_SMART_NULLS` có thể cung cấp thông báo dễ truy vết hơn đối với một số lời gọi chưa stub dẫn đến `null`; nó **không** chứng minh test đang kiểm tra đúng yêu cầu. `RETURNS_DEEP_STUBS` giúp stubbing chuỗi lời gọi sâu, nhưng có thể khiến test phụ thuộc nhiều vào cấu trúc object và khó bảo trì khi refactor. Chỉ dùng các chế độ này khi có lý do rõ ràng; giải pháp chính vẫn là **thiết kế dependency dễ test và mô tả đúng từng tình huống**.

## 8. Thử làm sai mã để đánh giá test có phát hiện lỗi

Một cách kiểm tra test thực sự bảo vệ hợp đồng là tạo **một lỗi có chủ đích** trên bản thực hành hoặc nhánh tạm, chạy lại test rồi khôi phục:

```diff
// ReservationPolicy.canReserve(...)
- return stock.availableUnits(sku) >= requested;
+ return stock.availableUnits(sku) > requested;
```

Nếu bộ test chỉ dùng trường hợp kho có `5` và yêu cầu `3`, kết quả cả hai biểu thức vẫn `true`: mutant **sống sót**. Test tại ranh giới `availableUnits = 3`, `requested = 3` sẽ yêu cầu `true` ở mã đúng nhưng nhận `false` trên mã bị đổi và do đó **FAIL**.

Một thử nghiệm khác là đổi biểu thức thành `return false;`. Nếu test `allowsReservationWhenEnoughUnitsExist()` thất bại, bạn biết test đang bảo vệ ít nhất một trường hợp thành công.

Các bước thực hiện:

1. Chạy test trên mã đúng và ghi nhận PASS.
2. Chỉ sửa **một quy tắc nhỏ** sao cho mã vẫn biên dịch và hành vi dự kiến thay đổi.
3. Chạy test, tìm **assertion nghiệp vụ** thất bại và giải thích vì sao.
4. Nếu test vẫn PASS, xem dữ liệu và assertion có đi qua tình huống khác biệt hay không.
5. **Khôi phục mã đúng**, chạy lại test và giữ kết quả PASS trước khi kết thúc.

Một FAIL do lỗi biên dịch hoặc cấu hình test không đủ chứng minh test phát hiện sai hành vi. Ngược lại, không phải mutant nào sống sót cũng biểu thị lỗi test: một số thay đổi **tương đương về hành vi** trên toàn bộ miền đầu vào hợp lệ.

## 9. Quy trình viết test không phụ thuộc may rủi của mặc định

Khi kiểm thử một dịch vụ có mock, hãy đặt ba câu hỏi:

1. **Arrange – Dữ liệu nguồn là gì?** Với mỗi lời gọi của phụ thuộc ảnh hưởng kết quả, hãy xác định test đang cố ý dùng stub, fake hay một trường hợp mặc định được chọn có chủ đích. Đừng xem `0` hoặc `empty` ngẫu nhiên là dữ liệu đã được khai báo.
2. **Act – Đối tượng nào đang chạy?** Đối tượng chứa logic muốn kiểm tra phải là **SUT thật**. Mock chủ yếu dành cho repository, gateway, client và các ranh giới khó kiểm soát.
3. **Assert – Nếu sửa sai quy tắc thì câu lệnh nào đỏ?** Kiểm tra kết quả hoặc trạng thái nghiệp vụ. Chỉ verify lời gọi, số lần gọi hay đối số khi **tương tác đó chính là hợp đồng cần bảo vệ**.

Checklist thực hành:

| Câu hỏi kiểm tra | Ví dụ bằng chứng đủ rõ |
|---|---|
| Test đã thiết lập đầy đủ điều kiện có ý nghĩa chưa? | `when(stock.availableUnits("SKU-7")).thenReturn(5)` |
| Test có xét cả trường hợp thuận và nghịch không? | `assertTrue` khi đủ hàng, `assertFalse` khi thiếu hàng |
| Test có xét ranh giới quan trọng không? | `availableUnits == requested` |
| SUT có chạy logic thật không? | `new ReservationPolicy(stock)` |
| Có lạm dụng matcher rộng không? | Dùng `eq("SKU-7")` nếu đúng SKU là hợp đồng |
| Verification có bảo vệ hành vi bên ngoài không? | `verifyNoInteractions(stock)` khi đầu vào invalid |
| Test có bắt được một sai lệch có chủ đích không? | Đổi `>=` thành `>` làm test ranh giới FAIL |

Không cần ép mỗi test phải chứa mọi loại assertion. Test trả về giá trị có thể chỉ cần `assertEquals` hoặc `assertTrue`; test chuyên về tương tác có thể dùng `verify`. Mục tiêu là mỗi test trả lời **một câu hỏi nghiệp vụ rõ ràng** và thất bại khi câu trả lời bị thay đổi.

## 10. Tự kiểm tra kiến thức

**Tình huống A:** `@Mock PaymentGateway gateway` có phương thức `boolean charge(...)`. Bạn không stub và test `assertFalse(gateway.charge(...))` PASS. Test đã kiểm chứng luồng thanh toán bị từ chối chưa?

**Đáp án:** Chưa. Nó chủ yếu xác nhận giá trị mặc định `false` của mock, chưa chạy logic của một dịch vụ thanh toán thật. Nên tạo SUT thật, stub gateway theo tình huống và assert kết quả hoặc tương tác cần thiết.

**Tình huống B:** Test dùng mock `OrderRepository` chưa stub, nhưng `assertThrows(NoSuchElementException.class, ...)` PASS. Lỗ hổng nào có thể còn lại?

**Đáp án:** `Optional.empty()` mặc định gây ngoại lệ với **mọi ID**. Test có thể không phát hiện SUT truyền sai ID hoặc không xử lý đơn tồn tại. Nên stub rõ `Optional.empty()`/ `Optional.of(...)` và kiểm tra ID khi hợp đồng yêu cầu.

**Tình huống C:** MockitoExtension không báo unused stubbing, vậy test chắc chắn đã đủ mạnh?

**Đáp án:** Không. Strict stubbing giúp phát hiện một số lỗi sử dụng stub; nó không kiểm tra các quy tắc nghiệp vụ mà test chưa assert.

**Tình huống D:** Với `stock = 3`, `requested = 3`, đổi `>=` thành `>` có làm test `assertTrue(canReserve(...))` thất bại không?

**Đáp án:** Có. Đây là ca biên phân biệt “đủ chính xác” với “phải dư ra ít nhất một đơn vị”.

**Tình huống E:** `verify(notifier).send(email, message)` PASS có nghĩa email đã được gửi đến hộp thư chưa?

**Đáp án:** Không. Nó chỉ chứng minh lời gọi được gửi đến mock; cần kiểm thử adapter hoặc tích hợp để kiểm tra hệ thống email thật.

### Ghi nhớ

- Mock chưa stub vẫn phản hồi: `0`, `false`, `null`, `Optional.empty()`, collection rỗng hoặc không làm gì với `void`, tùy kiểu trả về.
- **Một test xanh không đủ chứng minh test đã đạt đúng mục tiêu**; đối chiếu kết quả với dữ liệu được thiết lập và yêu cầu nghiệp vụ.
- **Mock phụ thuộc, chạy SUT thật** để kiểm tra logic đang cần bảo vệ.
- **Stub tạo điều kiện**, **assertion/verify kiểm tra hợp đồng**; stubbing tự nó không phải một phép kiểm tra.
- Test cả **đường đi thành công, thất bại và giá trị biên** để khó bỏ sót lỗi trả giá trị mặc định.
- Strict stubbing và `verify` có ích, nhưng không thay thế assertion về kết quả nghiệp vụ.
- Thử một sai lệch có chủ đích, xác nhận test FAIL vì đúng lý do, rồi khôi phục mã gốc để bảo đảm bộ test vừa hữu ích vừa ổn định.
