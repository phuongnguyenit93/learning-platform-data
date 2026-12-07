# Tái cấu trúc từng phần và bảo toàn hành vi ứng dụng đang có

## 1. Từ ứng dụng hướng đối tượng sang phong cách hàm: không cần viết lại tất cả

Một ứng dụng Java lâu năm thường có service, repository, controller, domain object mutable, callback, transaction và nhiều điểm gọi API bên ngoài. Khi muốn áp dụng Functional Programming (FP), ta dễ bị hấp dẫn bởi một kế hoạch lớn: chuyển mọi `for` thành Stream, đổi mọi class thành record, bỏ setter, dùng `Optional` ở khắp nơi và đưa tất cả logic vào `map`/`flatMap`.

Nhưng **viết lại toàn bộ kiến trúc không phải điều kiện để hưởng lợi từ tư duy hàm**. Trong nhiều hệ thống, cách hiệu quả và an toàn hơn là:

1. Xác định **hành vi bên ngoài phải giữ**.
2. Dựng kiểm thử đủ sức phát hiện sự thay đổi hành vi.
3. Tìm một mảnh logic tính toán nhỏ có thể tách khỏi I/O.
4. Chuyển mảnh đó thành phép biến đổi **đầu vào → đầu ra** có hợp đồng rõ.
5. Giữ nguyên lớp hướng đối tượng và điểm giao tiếp hiện có.
6. Đưa thay đổi vào hệ thống theo từng bước có thể đo lường, đảo ngược hoặc cô lập.
7. Chỉ mở rộng khi bằng chứng kiểm thử và vận hành cho thấy an toàn.

Bài thuộc chương **Tích hợp hướng đối tượng** của module **FUNCTIONAL_PROGRAMMING**. Mục tiêu module là hiểu tư duy lập trình hàm ở mức mô hình ngôn ngữ: pure function, dữ liệu bất biến, hàm bậc cao, hợp thành, đệ quy, lazy evaluation, tác dụng phụ, Functor/Monad và những đánh đổi trong thiết kế phần mềm. Ở đây, trọng tâm là **đưa những tư duy đó vào ứng dụng OOP hiện hữu mà không phá vỡ hợp đồng đang được sử dụng**.

Ví dụ sử dụng Java 17 và JUnit 5. Mỗi đoạn mã được giới thiệu trong phạm vi cụ thể; các lớp thử nghiệm ở những mục sau tham chiếu mô hình miền được định nghĩa trước đó.

### Kết quả cần đạt

Sau bài này, bạn có thể:

- Phân biệt **tương đương về giá trị trả về** với **tương đương về hành vi quan sát được**.
- Tạo *characterization tests* để ghi nhận hành vi của hệ thống cũ trước khi refactor.
- Tách lõi tính toán khỏi vỏ điều phối I/O mà vẫn giữ thứ tự hiệu ứng.
- Phát hiện rủi ro khi thay collection, record, exception, số học, thời gian, đồng thời hoặc cách đánh giá callback.
- Dùng seam, interface và adapter để thay thế từng phần mà không đổi giao diện công khai.
- So sánh hai triển khai trên cùng dữ liệu, triển khai theo canary/feature flag và có phương án quay lại.
- Nhận biết **khi nào không nên refactor** hoặc cần tách thay đổi nghiệp vụ khỏi thay đổi cấu trúc.

## 2. “Bảo toàn hành vi” nghĩa là bảo toàn điều gì?

Hai implementation có thể có code rất khác nhau nhưng vẫn tương đương đối với những người gọi quan trọng. Ta cần nêu rõ **tập quan sát** mà việc refactor phải giữ.

Với một phương thức service, tập quan sát có thể gồm:

| Điều quan sát | Ví dụ |
| --- | --- |
| Giá trị trả về | Tổng tiền, DTO, danh sách kết quả |
| Kiểu và nội dung lỗi | `IllegalArgumentException`, mã lỗi miền, thông điệp |
| Thời điểm ném lỗi | Trước hay sau khi ghi dữ liệu |
| Tác dụng phụ | Ghi DB, xuất sự kiện, gửi HTTP, audit |
| Thứ tự tác dụng phụ | Lưu trước khi thông báo hay ngược lại |
| Số lần thực hiện | Có ghi trùng khi retry không |
| Trạng thái của đối tượng | Setter có được gọi, object có đổi tại chỗ không |
| Thứ tự dữ liệu | Danh sách, thứ tự duyệt, quy tắc phá hòa |
| Hợp đồng API | Kiểu trả về, checked exception, khả năng null, modifiability |
| Hành vi vận hành | Transaction, lock, timeout, retry, đồng thời |

Nếu chỉ so sánh `expectedTotal.equals(actualTotal)`, ta có thể bỏ sót việc một phiên bản **gửi email hai lần**, **ghi DB sau khi đã thông báo**, hoặc **ném lỗi muộn hơn sau khi đã sửa trạng thái**.

### 2.1. Tương đương quan sát được

Ta có thể diễn đạt ý tưởng:

```text
Legacy(input, environment)
             │
             ▼
      return/error + effects

Refactored(input, environment)
             │
             ▼
      return/error + effects

Yêu cầu:
  observable(Legacy) ≡ observable(Refactored)
```

Ký hiệu `≡` ở đây là **quan hệ tương đương theo hợp đồng ứng dụng**, không nhất thiết đòi mọi bước nội bộ giống nhau từng dòng lệnh.

Ví dụ, hai phiên bản có thể khác nhau ở biến tạm, cấu trúc vòng lặp hay số object nội bộ. Chúng không nhất thiết phải có cùng thời gian thực thi ở mức nano giây. Nhưng nếu **deadline, timeout hoặc thứ tự phát event** là yêu cầu công khai, những đặc tính đó cần được đưa vào hợp đồng.

### 2.2. Không phải mọi hành vi cũ đều nên được giữ mãi

Ứng dụng cũ có thể chứa bug, như phép cộng tiền bị tràn `long` hay dùng múi giờ không nhất quán. Có hai công việc khác nhau:

- **Refactor bảo toàn hành vi:** đổi cấu trúc, không chủ đích đổi kết quả/hợp đồng.
- **Sửa bug hoặc thay đổi nghiệp vụ:** đổi hành vi theo yêu cầu có kiểm soát.

Đừng trộn hai loại thay đổi trong một commit rồi không biết sự khác biệt xuất phát từ đâu. Một quy trình tốt thường **ghi nhận hành vi cũ, tách phép tính và sửa cấu trúc trước**, sau đó thực hiện thay đổi nghiệp vụ với test và tiêu chí chấp nhận riêng.

## 3. Ví dụ xuyên suốt: `CheckoutService` kiểu hướng đối tượng

Ta giả định có một service nhận danh sách dòng bán hàng, tính tiền, lưu tổng và phát sự kiện.

### 3.1. Các kiểu dữ liệu và cổng hiệu ứng

```java
import java.util.List;
import java.util.Objects;

record OrderLine(
    String sku,
    int quantity,
    long unitPriceVnd
) {}

record Quote(
    long subtotalVnd,
    long discountVnd,
    long totalVnd
) {}

interface OrderStore {
    void save(String orderId, long totalVnd);
}

interface OrderEvents {
    void accepted(String orderId, long totalVnd);
}
```

Record ở ví dụ chỉ giúp trình bày dữ liệu gọn; **không yêu cầu ứng dụng cũ phải đang dùng record**. Trong dự án thật, có thể giữ nguyên entity/DTO đang được sử dụng và chuyển đổi sang value object **nội bộ** tại seam phù hợp.

### 3.2. Phiên bản service ban đầu

```java
final class LegacyCheckoutService {
    private final OrderStore store;
    private final OrderEvents events;

    LegacyCheckoutService(
        OrderStore store,
        OrderEvents events
    ) {
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        long subtotal = 0L;

        for (OrderLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            long lineAmount =
                line.unitPriceVnd() * line.quantity();

            subtotal += lineAmount;
        }

        long discount = vip ? subtotal / 10L : 0L;
        long total = subtotal - discount;

        Quote quote = new Quote(
            subtotal,
            discount,
            total
        );

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Trong một phương thức có **hai loại trách nhiệm**:

1. **Tính toán/kiểm tra số liệu** bằng các biến cục bộ.
2. **Thực hiện I/O** qua `store` và `events`.

Việc trộn hai loại trách nhiệm không nhất thiết làm chương trình sai. Nhưng nó khiến việc kiểm thử phép tính phải chuẩn bị các dependency có hiệu ứng, và khiến thay đổi thuật toán có nguy cơ ảnh hưởng luôn thứ tự ghi dữ liệu.

### 3.3. Những hành vi đáng ghi lại trước khi thay đổi

Với mã hiện tại:

- `quantity <= 0` bị từ chối bằng `IllegalArgumentException` với thông điệp cố định.
- Không có kiểm tra riêng `unitPriceVnd >= 0`; giá âm vẫn đi vào phép tính.
- Phép nhân và phép cộng `long` **không có kiểm tra tràn**.
- Giảm giá VIP được tính bằng **chia nguyên `subtotal / 10L`**, nên có làm tròn về phía 0 theo ngữ nghĩa Java.
- `Quote` được tạo **trước** khi ghi dữ liệu.
- `store.save` chạy trước `events.accepted`.
- Nếu `store.save` ném exception thì `events.accepted` không chạy.
- Nếu `events.accepted` ném exception thì `store.save` đã được gọi, và phương thức không trả Quote bình thường.
- Một `List` rỗng được chấp nhận và có tổng bằng 0.
- Nếu có phần tử `null` trong List, việc gọi `line.quantity()` sẽ phát sinh `NullPointerException` ở vị trí đó.

Đây là **hành vi quan sát được hoặc điều kiện biên cần kiểm tra**. Chúng không mặc nhiên là chính sách nghiệp vụ lý tưởng. Trong giai đoạn refactor, tránh tự ý “cải thiện” những hành vi trên mà không có quyết định riêng.

## 4. Tạo bản đồ thay đổi trước khi viết mã

Một bảng nhỏ giúp nhóm xác định *đâu là lõi*, *đâu là hiệu ứng*, *đâu là rủi ro*:

| Phần hiện tại | Vai trò | Có thể tách thuần? | Rủi ro khi đổi |
| --- | --- | --- | --- |
| Vòng lặp cộng tiền | Tính toán | Có, nếu dữ liệu đầu vào ổn định | Tràn số, thứ tự tính, exception |
| Công thức VIP | Quy tắc tính | Có | Làm tròn, số âm, biên số |
| Tạo `Quote` | Giá trị kết quả | Có | Constructor invariant, identity |
| `store.save` | Ghi trạng thái bên ngoài | Không | Transaction, retry, thứ tự |
| `events.accepted` | Phát hiệu ứng | Không | Gửi trùng, lỗi sau khi ghi |
| Constructor dependency | Wiring | Không phải mục tiêu FP | Null policy, lifecycle |
| API `checkout` | Hợp đồng công khai | Giữ ổn định | Caller, binary compatibility |

Một cách chọn điểm bắt đầu là **tính toán cục bộ không phụ thuộc đồng hồ, I/O hay trạng thái đối tượng**. Đây thường là thay đổi có giá trị lớn mà phạm vi kiểm soát được.

## 5. Dựng characterization tests: mô tả hệ thống đang làm gì

*Characterization test* là kiểm thử **ghi nhận hành vi hiện tại**, đặc biệt hữu ích khi tài liệu và business rule chưa đầy đủ. Nó không chứng minh hành vi cũ là đúng về nghiệp vụ, mà tạo mạng lưới cảnh báo khi refactor làm thay đổi.

### 5.1. Test giá trị trả về

Với JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.ArrayList;
import java.util.List;

class LegacyCheckoutServiceTest {
    @Test
    void computesVipDiscountUsingIntegerDivision() {
        List<String> calls = new ArrayList<>();

        OrderStore store = (id, total) ->
            calls.add("save:" + id + ":" + total);

        OrderEvents events = (id, total) ->
            calls.add("event:" + id + ":" + total);

        LegacyCheckoutService service =
            new LegacyCheckoutService(store, events);

        Quote result = service.checkout(
            "O-01",
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        // Subtotal = 212; discount = 212 / 10 = 21.
        assertEquals(new Quote(212L, 21L, 191L), result);

        assertEquals(
            List.of(
                "save:O-01:191",
                "event:O-01:191"
            ),
            calls
        );
    }
}
```

Test cố ý kiểm tra **cả giá trị và thứ tự hiệu ứng**. Nếu chỉ so sánh Quote, việc đảo thứ tự `save` và `event` sẽ không bị phát hiện.

### 5.2. Test lỗi và thời điểm hiệu ứng

```java
@Test
void invalidQuantityHasNoExternalEffects() {
    List<String> calls = new ArrayList<>();

    OrderStore store = (id, total) ->
        calls.add("save");

    OrderEvents events = (id, total) ->
        calls.add("event");

    LegacyCheckoutService service =
        new LegacyCheckoutService(store, events);

    IllegalArgumentException error = assertThrows(
        IllegalArgumentException.class,
        () -> service.checkout(
            "O-02",
            List.of(new OrderLine("BOOK", 0, 100L)),
            false
        )
    );

    assertEquals(
        "quantity must be positive",
        error.getMessage()
    );

    assertEquals(List.of(), calls);
}
```

Nếu phiên bản mới gọi `store.save` rồi mới xác thực quantity, test sẽ phát hiện. Đây là một thay đổi **thời điểm tác dụng phụ**, nguy hiểm hơn nhiều so với thay đổi cấu trúc vòng lặp.

### 5.3. Test failure của dependency

```java
@Test
void storageFailureStopsEventPublication() {
    List<String> calls = new ArrayList<>();

    OrderStore failingStore = (id, total) -> {
        calls.add("save");
        throw new IllegalStateException("store unavailable");
    };

    OrderEvents events = (id, total) ->
        calls.add("event");

    LegacyCheckoutService service =
        new LegacyCheckoutService(failingStore, events);

    assertThrows(
        IllegalStateException.class,
        () -> service.checkout(
            "O-03",
            List.of(new OrderLine("BOOK", 1, 10L)),
            false
        )
    );

    assertEquals(List.of("save"), calls);
}
```

Một test khác nên cố ý ném lỗi từ `events.accepted` và xác minh `save` đã xảy ra. Nếu sự khác biệt này liên quan đến transaction thật, test tích hợp phải quan sát **trạng thái đã commit/rollback** chứ không chỉ số lần gọi mock.

## 6. Bản đồ kiểm thử tối thiểu trước khi bắt đầu refactor

Không thể chỉ có một happy-path test. Hãy lập một ma trận:

| Trường hợp | Kết quả/mối quan tâm |
| --- | --- |
| Không có dòng | Quote bằng 0; vẫn gọi các dependency theo hiện trạng |
| Một dòng hợp lệ | Tổng bằng giá × lượng |
| Nhiều dòng | Tổng theo thứ tự cũ |
| VIP/không VIP | Công thức giảm giá và phép chia nguyên |
| Số lượng 0/âm | Kiểu lỗi, thông điệp, không ghi trước lỗi |
| Giá âm | Ghi nhận chính sách cũ, không âm thầm cấm |
| Tổng gần biên `long` | Ghi nhận overflow hiện tại, dự kiến sửa riêng |
| `orderId == null` | Thời điểm và kiểu lỗi |
| `lines == null` | Thời điểm và kiểu lỗi |
| Dòng null | Kiểu và thời điểm lỗi |
| Store ném exception | Event có chạy không |
| Event ném exception | Store đã chạy chưa |
| Retry | Số lần ghi/phát nếu caller gọi lại |
| Gọi từ nhiều luồng | Có ràng buộc đồng thời nào trong contract không |

Chỉ thêm test cho các trường hợp **có ý nghĩa với hệ thống**, không giả lập mọi input vô lý rồi đóng băng bug không liên quan. Tuy nhiên, với tiền và I/O, **các biên số, lỗi và thứ tự gọi thường rất quan trọng**.

### 6.1. Characterization khác specification

- **Characterization:** “Hệ thống hiện tại trả 0 cho lô rỗng”.
- **Specification:** “Theo nghiệp vụ, lô rỗng phải bị từ chối”.

Nếu hai điều này mâu thuẫn, đây là một **thay đổi hành vi cần quyết định riêng**. Không nên gọi nó là “refactor thuần” chỉ vì sửa bằng một phương thức mới.

## 7. Bước refactor thứ nhất: trích phép tính ra khỏi service

Chưa cần thay controller, repository, event handler, interface hay framework. Ta chỉ trích phần tính toán có sẵn thành một phương thức **không phụ thuộc I/O**.

### 7.1. Trích `calculateQuote` giữ nguyên thuật toán

```java
final class QuoteCalculator {
    private QuoteCalculator() {}

    static Quote calculateQuote(
        List<OrderLine> lines,
        boolean vip
    ) {
        long subtotal = 0L;

        for (OrderLine line : lines) {
            if (line.quantity() <= 0) {
                throw new IllegalArgumentException(
                    "quantity must be positive"
                );
            }

            long lineAmount =
                line.unitPriceVnd() * line.quantity();

            subtotal += lineAmount;
        }

        long discount = vip ? subtotal / 10L : 0L;
        long total = subtotal - discount;

        return new Quote(subtotal, discount, total);
    }
}
```

Mã trên cố ý **không** dùng `Math.multiplyExact`, `Math.addExact` hoặc `BigDecimal` vì làm như vậy sẽ thay đổi hành vi với trường hợp tràn số. Việc thay phép chia nguyên bằng `BigDecimal` cũng có thể thay kết quả làm tròn.

### 7.2. Service mới vẫn giữ cùng chữ ký và thứ tự I/O

```java
final class RefactoredCheckoutService {
    private final OrderStore store;
    private final OrderEvents events;

    RefactoredCheckoutService(
        OrderStore store,
        OrderEvents events
    ) {
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        Quote quote =
            QuoteCalculator.calculateQuote(lines, vip);

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Với **cùng input và cùng môi trường dependency**, thứ tự công việc ở đây tương ứng với bản cũ:

```text
Cũ:
validate request
  → loop & pricing
  → Quote
  → store.save
  → events.accepted
  → return

Mới:
validate request
  → QuoteCalculator.calculateQuote
  → Quote
  → store.save
  → events.accepted
  → return
```

Việc trích hàm không tự làm cho toàn bộ `checkout` thuần; service vẫn có hiệu ứng. Nhưng **lõi tính toán** giờ có thể kiểm thử độc lập.

### 7.3. “Thuần” trong ví dụ này cần những giả định gì?

`calculateQuote` không truy cập DB, không đọc clock, không tạo random, không sửa input hay trạng thái ngoài. Nó dùng `subtotal` mutable **cục bộ**; tính thuần theo nghĩa quan sát bên ngoài không yêu cầu mọi biến cục bộ đều bất biến.

Tuy vậy, nếu `lines` bị một luồng khác sửa đồng thời, hoặc các phần tử là object mutable bị thay đổi lúc tính, kết quả không còn là một hàm ổn định chỉ của snapshot đầu vào. Để suy luận như hàm thuần, cần **dữ liệu đầu vào ổn định**. Hàm cũng có thể ném exception theo input; việc coi exception là một hiệu ứng hay kết quả thất bại tùy mô hình lý thuyết, nên trong bài này ta gọi chính xác hơn là **phép tính xác định, không có I/O và không sửa trạng thái bên ngoài**.

## 8. Kiểm thử trực tiếp lõi mới: không cần mock repository

Một lợi ích của bước trích hàm là quy tắc tính tiền có thể được test bằng input/output:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.List;

class QuoteCalculatorTest {
    @Test
    void calculatesWithoutExternalDependencies() {
        Quote quote = QuoteCalculator.calculateQuote(
            List.of(
                new OrderLine("BOOK", 2, 101L),
                new OrderLine("PEN", 1, 10L)
            ),
            true
        );

        assertEquals(
            new Quote(212L, 21L, 191L),
            quote
        );
    }

    @Test
    void preservesEmptyBatchBehavior() {
        assertEquals(
            new Quote(0L, 0L, 0L),
            QuoteCalculator.calculateQuote(List.of(), true)
        );
    }

    @Test
    void preservesQuantityValidation() {
        assertThrows(
            IllegalArgumentException.class,
            () -> QuoteCalculator.calculateQuote(
                List.of(new OrderLine("X", 0, 1L)),
                false
            )
        );
    }
}
```

Những test này nhanh, ít fixture, không phụ thuộc network, database hoặc clock. **Điểm chính không phải “test nhanh hơn bằng mọi giá”**, mà là xác định chính xác khi nào một sai lệch thuộc phép tính và khi nào thuộc điều phối I/O.

## 9. Bảo toàn hành vi không nhất thiết đồng nghĩa giữ nguyên class nội bộ

Trong ví dụ học tập, ta viết `RefactoredCheckoutService` riêng để đặt hai bản cạnh nhau. **Ở một dự án thật**, thường không cần tạo thêm một service public có tên mới rồi thay toàn bộ caller. Ta có thể giữ:

```java
public final class CheckoutService {
    public Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        // Bên trong gọi QuoteCalculator,
        // chữ ký public vẫn như trước.
        throw new UnsupportedOperationException("illustration");
    }
}
```

Đoạn trên chỉ minh họa **hình thức giữ điểm gọi public**. Khi áp dụng, thay body bằng implementation đã kiểm chứng ở phần 7; không đưa placeholder exception vào sản phẩm.

Ưu tiên giữ ổn định:

- Tên class/package và phương thức public.
- Kiểu trả, tham số, null/exception policy.
- Transaction boundary và annotation liên quan.
- Các interface mà framework hoặc plugin bên ngoài sử dụng.
- Kỳ vọng runtime như serialization/JPA/proxy/DI.
- Những hành vi có ý nghĩa với client hiện có.

Đổi cấu trúc **bên trong** để caller không phải viết lại là chiến lược giảm rủi ro quan trọng.

## 10. Một chu trình refactor nhỏ và có thể đảo ngược

Quy trình nên ngắn, lặp lại được:

```text
Quan sát + ghi test hiện trạng
         │
         ▼
Chọn một trách nhiệm nhỏ
         │
         ▼
Trích hàm / thêm seam
         │
         ▼
Chạy test unit + integration
         │
         ▼
So sánh hành vi quan sát được
         │
         ▼
Commit thay đổi cấu trúc
         │
         ▼
Theo dõi và mở rộng phạm vi
```

Một commit có thể chỉ **trích `calculateQuote`**, commit tiếp theo mới **chuẩn hóa object đầu vào**. Commit khác mới **thay cách báo lỗi** sau khi đã có quyết định nghiệp vụ. Không gộp ba việc thành một thay đổi lớn chỉ vì chúng cùng nằm trong một service.

### 10.1. Những thay đổi nên tách commit

| Refactor cấu trúc | Thay đổi hành vi nên tách riêng |
| --- | --- |
| Trích helper thuần | Bắt đầu cấm giá âm |
| Đổi vòng lặp sang Stream tương đương | Bỏ qua các dòng null trước đây ném lỗi |
| Đưa DTO nội bộ vào boundary | Đổi JSON field hoặc cấu trúc API |
| Dùng injected Clock | Đổi múi giờ/ngày tính phí |
| Đặt adapter quanh repository | Đổi transaction/retry |
| Thêm Result ở bên trong | Đổi HTTP status và exception public |
| Đổi implementation nội bộ | Đổi thứ tự DB write và event |

**Tách ý định thay đổi** giúp review, rollback và phân tích lỗi vận hành đơn giản hơn.

## 11. Tạo seam: đặt một điểm có thể thay thế bên trong hệ thống cũ

Một *seam* là điểm cho phép thay thế một phần implementation mà không phải viết lại toàn bộ đường đi. Trong OOP, seam có thể là:

- Một interface domain service.
- Một constructor parameter.
- Một helper có tên được gọi từ service.
- Một adapter giữa legacy DTO và mô hình mới.
- Một feature flag định tuyến đến hai implementation.

### 11.1. Dùng interface cho phần thuật toán cần thay thế

```java
@FunctionalInterface
interface PricingPolicy {
    Quote calculate(List<OrderLine> lines, boolean vip);
}

final class CheckoutServiceWithPolicy {
    private final PricingPolicy pricing;
    private final OrderStore store;
    private final OrderEvents events;

    CheckoutServiceWithPolicy(
        PricingPolicy pricing,
        OrderStore store,
        OrderEvents events
    ) {
        this.pricing = Objects.requireNonNull(pricing);
        this.store = Objects.requireNonNull(store);
        this.events = Objects.requireNonNull(events);
    }

    Quote checkout(
        String orderId,
        List<OrderLine> lines,
        boolean vip
    ) {
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(lines, "lines");

        Quote quote = pricing.calculate(lines, vip);

        store.save(orderId, quote.totalVnd());
        events.accepted(orderId, quote.totalVnd());

        return quote;
    }
}
```

Wiring:

```java
PricingPolicy policy =
    QuoteCalculator::calculateQuote;

CheckoutServiceWithPolicy service =
    new CheckoutServiceWithPolicy(
        policy,
        store,
        events
    );
```

Ở đây `store` và `events` là các dependency đã tồn tại trong môi trường gọi. `PricingPolicy` là functional interface vì chỉ có một phương thức trừu tượng; ta có thể truyền method reference hoặc lambda trong test.

### 11.2. Không biến interface thành lời hứa về tính thuần

`PricingPolicy` không bị Java ép phải thuần. Một implementation có thể đọc file hoặc sửa biến toàn cục. Ta cần **hợp đồng tài liệu**, nguyên tắc review và test để giữ callback chỉ tính toán.

Nếu không cần hoán đổi thuật toán, một phương thức static nội bộ có tên rõ có thể tốt hơn tạo thêm interface. Dependency injection là công cụ tạo seam, không phải mục tiêu tự thân.

## 12. Functional core / imperative shell: ranh giới nào nên giữ?

Đây là mô hình đặc biệt hữu ích khi tích hợp FP vào OOP:

```text
Controller / Scheduler / Message Handler
                  │
                  ▼
          Imperative Shell
     - đọc input từ hệ thống
     - kiểm tra quyền/transaction
     - gọi API ngoài
                  │
                  ▼
           Functional Core
     - chuẩn hóa giá trị
     - áp dụng quy tắc tính
     - xác thực dữ liệu thuần
     - trả Value / Result
                  │
                  ▼
          Imperative Shell
     - lưu dữ liệu
     - phát event
     - chuyển lỗi sang HTTP/CLI
```

Phần **lõi** có thể làm việc với record bất biến, hàm bậc cao, `map`, `filter`, `fold` hoặc `Result`. Phần **vỏ** vẫn là những object hướng đối tượng có trách nhiệm quản lý I/O và vòng đời.

### 12.1. Đừng nghĩ “shell” nghĩa là có thể viết tùy tiện

Imperative shell cần hợp đồng chính xác về:

- Transaction.
- Retry và idempotency.
- Thứ tự callback.
- Lỗi hạ tầng.
- Timeouts.
- Đồng thời.
- Observability.
- Không ghi đúp/không phát event đúp.

Tách phép tính không làm các vấn đề này tự biến mất. Chúng được đưa tới **đúng vị trí để quan sát và kiểm soát**.

### 12.2. Đừng đưa shell vào trong `map` chỉ vì Java cho phép

```java
// Không khuyến nghị nếu ý định là phép biến đổi thuần.
var totals = lines.stream()
    .map(line -> {
        store.save("side-effect", line.unitPriceVnd());
        return line.unitPriceVnd();
    })
    .toList();
```

Pipeline này trộn I/O với ánh xạ; thay cách terminal operation hoặc xử lý lỗi có thể thay thời điểm hiệu ứng. Trong một cuộc refactor bảo toàn hành vi, việc trộn như vậy còn làm khó so sánh trace trước và sau.

## 13. Mutation và identity: thay object không đồng nghĩa giữ hành vi

Nhiều model OOP giữ **đối tượng mutable** để caller dùng cùng tham chiếu. Ví dụ:

```java
final class LegacyCart {
    private long totalVnd;

    LegacyCart(long totalVnd) {
        this.totalVnd = totalVnd;
    }

    long getTotalVnd() {
        return totalVnd;
    }

    void setTotalVnd(long totalVnd) {
        this.totalVnd = totalVnd;
    }
}
```

Một method cũ:

```java
static void applyDiscount(LegacyCart cart) {
    long total = cart.getTotalVnd();

    cart.setTotalVnd(total - total / 10L);
}
```

Caller có thể có nhiều alias tới cùng Cart:

```java
LegacyCart cart = new LegacyCart(100L);
LegacyCart alias = cart;

applyDiscount(cart);

System.out.println(alias.getTotalVnd()); // 90
```

### 13.1. Refactor sai nếu tự đổi cập nhật tại chỗ thành trả object mới

```java
record ImmutableCart(long totalVnd) {}

static ImmutableCart discounted(ImmutableCart input) {
    long total = input.totalVnd();

    return new ImmutableCart(
        total - total / 10L
    );
}
```

Đây là một **thiết kế giá trị hợp lệ**. Nhưng thay trực tiếp `applyDiscount(LegacyCart)` bằng `discounted(ImmutableCart)` có thể phá caller đang trông chờ **object gốc bị sửa**. Equality, object identity, serialization và integration với ORM cũng có thể thay đổi.

### 13.2. Cách trích phần thuần nhưng giữ mutation đúng ranh giới

```java
static long discountTotal(long original) {
    return original - original / 10L;
}

static void applyDiscount(LegacyCart cart) {
    long updated = discountTotal(cart.getTotalVnd());
    cart.setTotalVnd(updated);
}
```

Giờ phép tính được test riêng, còn API cũ **vẫn sửa Cart gốc**. Điều này minh họa chiến lược “**functional core bên trong, mutation được kiểm soát ở biên**” mà không ép hệ thống chuyển toàn bộ sang immutable ngay lập tức.

## 14. Record và immutable DTO: dùng ở đâu để không phá OOP hiện hữu?

`record` phù hợp cho **value object nội bộ** như `Quote`, `PriceBreakdown`, `ValidationIssue` hoặc `CalculationInput`. Tuy nhiên, đổi một entity đang được nhiều framework quản lý thành record có thể thay đổi:

- Identity và equality.
- Khả năng proxy/subclass của ORM.
- Constructor, setter và no-arg constructor.
- Serialization/deserialization.
- Trạng thái lazy loading.
- Kế thừa và giao thức API.
- Cách transaction dirty-checking phát hiện thay đổi.

**Đừng bắt đầu refactor FP bằng cách thay hàng loạt JPA entity thành record.**

### 14.1. Adapter từ entity sang snapshot cho lõi tính toán

```java
record PriceInput(int quantity, long unitPriceVnd) {}

static PriceInput snapshotOf(LegacyLineEntity entity) {
    return new PriceInput(
        entity.getQuantity(),
        entity.getUnitPriceVnd()
    );
}
```

`LegacyLineEntity` ở đây là kiểu entity minh họa đã có sẵn trong ứng dụng, với hai getter tương ứng. Hàm adapter **đọc trạng thái tại thời điểm gọi**, chuyển sang record chứa primitive để lõi xử lý dễ suy luận.

Nếu cần snapshot nhất quán của nhiều field và dữ liệu đang bị sửa đồng thời, đọc hai getter liên tiếp **chưa bảo đảm tính nhất quán**. Có thể cần transaction, lock hoặc snapshot API của nguồn.

### 14.2. Tránh vô tình shallow-immutable

```java
record OrderSnapshot(
    String id,
    List<PriceInput> lines
) {
    OrderSnapshot {
        lines = List.copyOf(lines);
    }
}
```

`List.copyOf` tạo danh sách không cho sửa cấu trúc và tách nhiều thay đổi từ danh sách nguồn. Nhưng không deep-copy object phần tử; ở đây `PriceInput` chỉ chứa primitive nên phù hợp cho ví dụ. Nếu phần tử là mutable entity, cần chuyển từng phần tử sang value object trước.

## 15. Không đổi collection semantics khi chỉ muốn “viết theo Stream”

Một trong những sai khác dễ lọt test nhất là **khả năng sửa được của kết quả**.

### 15.1. `ArrayList` cũ so với `Stream.toList()`

```java
List<String> oldResult = new java.util.ArrayList<>();
oldResult.add("A");
oldResult.add("B");

List<String> newResult = java.util.stream.Stream
    .of("A", "B")
    .toList();
```

`newResult` từ `Stream.toList()` (Java 16+) là danh sách **unmodifiable**, trong khi `oldResult` là `ArrayList` mutable. Nếu caller trước đây có thể `oldResult.add("C")`, đổi sang `toList()` là thay đổi hành vi.

Để giữ hành vi thêm/xóa của kết quả:

```java
List<String> compatibleResult = java.util.stream.Stream
    .of("A", "B")
    .collect(
        java.util.stream.Collectors.toCollection(
            java.util.ArrayList::new
        )
    );
```

Khi return type chỉ ghi `List<T>`, **khả năng sửa được** có thể vẫn là hợp đồng thực tế với caller, dù generic interface không diễn tả điều đó.

### 15.2. `Collectors.toList()` có cam kết trả ArrayList không?

Không nên dựa vào implementation cụ thể của `Collectors.toList()`. JavaDoc không cam kết kiểu, tính mutable, serializable hay thread-safety của List trả về. Nếu caller phụ thuộc ArrayList mutable, dùng `toCollection(ArrayList::new)` hoặc giữ implementation cũ.

### 15.3. Đổi `List` thành `Set` cũng đổi semantics

Nếu vòng lặp cũ giữ phần tử trùng và thứ tự chèn, chuyển sang `toSet()` sẽ:

- Loại phần tử trùng theo equality.
- Không cam kết thứ tự danh sách.
- Có thể làm thay đổi số lượng và vị trí.

**Một refactor chỉ đổi cấu trúc phải bảo vệ quy tắc thứ tự và trùng lặp hiện tại.**

## 16. Thứ tự hiệu ứng và thứ tự dữ liệu có thể là một phần API

Xét:

```java
for (OrderLine line : lines) {
    audit(line.sku());
}
```

Nếu `lines` là List, người vận hành có thể đang nhận log/audit theo thứ tự của List. Thay bằng:

```java
lines.parallelStream()
    .forEach(line -> audit(line.sku()));
```

có thể làm thay đổi thứ tự, đồng thời và số lần hiệu ứng nếu có lỗi hoặc retry. `Stream.forEach` trên parallel Stream **không cam kết encounter order**.

Nếu cần thứ tự:

```java
lines.stream().forEachOrdered(
    line -> audit(line.sku())
);
```

Nhưng **`forEachOrdered` không tự bảo đảm cùng thread, transaction hoặc atomicity**. Nếu audit là thành phần nghiệp vụ quan trọng, việc chuyển từ vòng lặp sang Stream chỉ đáng làm khi ích lợi rõ và hợp đồng hiệu ứng đã được xác định.

### 16.1. `findFirst` và `findAny` không tương đương

```java
OrderLine first = lines.stream()
    .filter(line -> line.quantity() > 0)
    .findFirst()
    .orElseThrow();
```

Đổi `findFirst` thành `findAny` có thể thay phần tử được chọn, đặc biệt khi chạy song song. Nếu hệ thống cần “dòng đầu tiên bị lỗi” để báo với người dùng, một lựa chọn bất kỳ sẽ làm mất tính tái lập.

## 17. Giữ nguyên chính sách exception trong giai đoạn refactor

Một lỗi thường gặp là **nâng cấp khả năng báo lỗi** cùng lúc với đổi cấu trúc.

Ví dụ service cũ:

```java
if (line.quantity() <= 0) {
    throw new IllegalArgumentException(
        "quantity must be positive"
    );
}
```

Nếu đột ngột đổi thành:

```java
return Result.err(
    new ValidationIssue("quantity", "invalid")
);
```

thì caller có thể phải thay:

- Kiểu trả và đường điều khiển.
- HTTP status/response body.
- Exception handler.
- Transaction rollback policy.
- Logging/alerting.
- Retry khi API caller bắt exception.

Có thể dùng `Result` **bên trong lõi**, nhưng cần giữ một adapter ở biên để vẫn phát ra hành vi công khai cũ trong giai đoạn chuyển tiếp.

### 17.1. Một adapter giữa kết quả có kiểu và exception cũ

Giả sử có một kiểu nội bộ:

```java
import java.util.function.Function;

sealed interface CalculationOutcome<T>
    permits CalculationOutcome.Success,
            CalculationOutcome.Invalid {

    <R> R fold(
        Function<? super T, ? extends R> onSuccess,
        Function<String, ? extends R> onInvalid
    );

    record Success<T>(T value)
        implements CalculationOutcome<T> {

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<String, ? extends R> onInvalid
        ) {
            return onSuccess.apply(value);
        }
    }

    record Invalid<T>(String message)
        implements CalculationOutcome<T> {

        @Override
        public <R> R fold(
            Function<? super T, ? extends R> onSuccess,
            Function<String, ? extends R> onInvalid
        ) {
            return onInvalid.apply(message);
        }
    }
}
```

Adapter chuyển kết quả nội bộ về hợp đồng exception cũ:

```java
static <T> T unwrapLegacy(
    CalculationOutcome<T> outcome
) {
    return outcome.fold(
        java.util.function.Function.identity(),
        message -> {
            throw new IllegalArgumentException(message);
        }
    );
}
```

`fold` cho phép xử lý đủ hai nhánh mà không cần ép kiểu generic. Cách này chạy trên Java 17, tránh dùng một phép `instanceof CalculationOutcome.Success<T>` không phù hợp với type erasure khi `T` là type parameter chưa biết. Mã adapter vẫn giữ cách ném `IllegalArgumentException` tại ranh giới công khai.

**Lời khuyên thiết kế:** Nếu mục tiêu của commit chỉ là tách phép tính, chưa cần tạo `CalculationOutcome`. Chỉ thêm kiểu lỗi có cấu trúc khi lợi ích về hợp đồng được kiểm chứng và có kế hoạch tương thích.

### 17.2. Đừng thay `orElseThrow` bằng `orElse(null)` trong API legacy

Những phương thức này có hành vi rất khác khi thiếu dữ liệu. Một bản refactor không nên làm caller từ “nhận exception” chuyển thành “nhận null rồi NPE ở nơi khác”, vì đã đổi vị trí và thông tin lỗi.

## 18. Số học và phép biến đổi: “trông sạch hơn” chưa chắc tương đương

Trong hệ thống xử lý tiền, số lượng và thời gian, thay đổi kiểu số học có thể làm lệch kết quả với input biên.

### 18.1. Chia nguyên khác decimal

```java
long subtotal = 109L;

long oldDiscount = subtotal / 10L;
// 10

double newDiscount = subtotal * 0.1;
// 10.9
```

Hai phép tính không tương đương. Nếu dùng `Math.round` để biến `10.9` thành 11, kết quả vẫn khác 10 của phép chia nguyên.

### 18.2. `Math.addExact` làm thay đổi hành vi tràn

```java
long oldTotal = Long.MAX_VALUE + 1L;
// Long.MIN_VALUE theo quy tắc tràn của long.

long checkedTotal = Math.addExact(
    Long.MAX_VALUE,
    1L
);
// Ném ArithmeticException.
```

Chuyển sang `Math.addExact` có thể là **sửa lỗi đúng đắn rất cần thiết**, nhưng không phải refactor bảo toàn hành vi với miền input đã cho. Hãy thực hiện bằng một thay đổi nghiệp vụ được đặt tên riêng và test riêng.

### 18.3. Thứ tự cộng double không hoàn toàn kết hợp

```java
double a = 1e16;
double b = -1e16;
double c = 1.0;

double x = (a + b) + c;
double y = a + (b + c);

// x thường là 1.0, y thường là 0.0.
```

Chuyển từ vòng lặp tuần tự sang `parallelStream().sum()` hoặc `reduce` có thể thay thứ tự gộp, tạo sai khác floating-point. Cần quyết định **dung sai chấp nhận được** trước khi coi kết quả mới là tương đương.

### 18.4. Đừng quên kết quả trên nguồn rỗng

`stream().mapToLong(...).sum()` trả 0 trên nguồn rỗng; một hàm legacy có thể ném lỗi hoặc trả Optional.empty. Nếu nghiệp vụ yêu cầu có ít nhất một dòng, một phép tổng trả 0 sẽ **âm thầm thay điều kiện chấp nhận** trừ khi có validation riêng.

## 19. Null, Optional và thời điểm tính toán có thể đổi hành vi

Ví dụ:

```java
String legacy = value != null
    ? value
    : loadFallback();
```

Nếu refactor thành:

```java
String changed = java.util.Optional.ofNullable(value)
    .orElse(loadFallback());
```

thì `loadFallback()` được gọi **ngay cả khi `value` khác null**, vì đối số `orElse` được đánh giá trước lời gọi phương thức. Nếu fallback gọi I/O, ghi metric hoặc có exception, hành vi khác hẳn mã cũ.

Bản giữ lazy fallback:

```java
String compatible = java.util.Optional.ofNullable(value)
    .orElseGet(() -> loadFallback());
```

`orElseGet` chỉ gọi supplier khi Optional rỗng. Tuy vậy, khi chuyển một đoạn legacy phức tạp, phải xét luôn **thứ tự validation/exception và null policy**, không chỉ sự lười của fallback.

### 19.1. `Optional` không phải kết quả lỗi

`Optional.empty()` không chứa nguyên nhân. Thay một API ném lỗi xác thực cụ thể bằng Optional.empty có thể làm mất thông tin mà người dùng hoặc logger đang cần.

### 19.2. Phân biệt “không có dữ liệu” với “không có lỗi”

Một truy vấn có thể thất bại do DB unavailable nhưng hàm mới trả `Optional.empty()`, khiến caller hiểu nhầm thành “không tìm thấy”. Đây là thay đổi hành vi **nguy hiểm** vì che sự cố vận hành.

## 20. Giữ chính xác thứ tự và biên giao dịch

Trong ví dụ CheckoutService, thứ tự là:

```text
calculate Quote
     │
     ▼
store.save
     │
     ▼
events.accepted
     │
     ▼
return Quote
```

Nếu chuyển sang:

```java
events.accepted(orderId, quote.totalVnd());
store.save(orderId, quote.totalVnd());
```

thì dù Quote giống nhau, hành vi đã thay đổi. Khi event listener kiểm tra DB ngay sau khi nhận sự kiện, nó có thể chưa thấy dữ liệu.

### 20.1. Transaction boundary phải được kiểm tra thật

Nếu ứng dụng sử dụng Spring `@Transactional`:

- Việc trích code sang một method trong cùng bean có thể liên quan tới **cơ chế proxy** và self-invocation.
- Tạo service khác hoặc thay điểm gọi có thể thay nơi transaction bắt đầu.
- Rollback phụ thuộc exception type và cấu hình; không nên tự suy “có exception thì mọi thứ được rollback”.
- Gửi HTTP/email/message ra ngoài transaction DB **không tự rollback** khi DB rollback.

**Không đổi vị trí transaction** chỉ để trông theo cấu trúc FP. Hãy kiểm tra transaction integration bằng test thực sự với database/testcontainer hoặc môi trường kiểm thử phù hợp.

### 20.2. Nếu muốn kiến trúc outbox thì đó là một bước khác

Chuyển `events.accepted` sang transactional outbox có thể cải thiện độ tin cậy, nhưng làm thay đổi:

- Thời điểm người nhận thấy sự kiện.
- Khả năng trùng sự kiện.
- Chiến lược retry.
- Error/timeout behavior.
- Trạng thái khi DB commit nhưng worker chưa publish.

Đây là **thay đổi kiến trúc có hợp đồng mới**, không nên gộp trong commit chỉ trích `calculateQuote`.

## 21. Side effect có thể ẩn trong getter và callback

Một getter OOP không phải lúc nào cũng là phép đọc field thuần:

```java
long price = entity.getUnitPriceVnd();
```

Trong ORM hoặc proxy, một getter có thể kích hoạt **lazy loading**, truy vấn DB hoặc phụ thuộc session hiện tại. Nếu ta “tối ưu” bằng cách gọi getter thêm lần nữa hoặc gọi sau khi transaction kết thúc, hành vi có thể thay đổi.

Tương tự:

```java
Supplier<Long> priceSource =
    entity::getUnitPriceVnd;
```

Tạo method reference chưa nhất thiết gọi getter. Gọi `priceSource.get()` lúc khác có thể đọc trạng thái khác hoặc gặp lazy loading exception. **Thay trực tiếp giá trị bằng supplier không chỉ thay cú pháp; nó thay thời điểm đọc**.

### 21.1. Đóng băng thời điểm đọc khi cần

```java
long priceSnapshot = entity.getUnitPriceVnd();

Supplier<Long> stable =
    () -> priceSnapshot;
```

Phiên bản này đọc giá một lần lúc tạo snapshot. Nhưng nếu hợp đồng cũ cần “giá mới nhất khi thực thi”, snapshot làm thay đổi hành vi. Hãy chọn theo nghiệp vụ.

## 22. Đồng thời: “stateless service” chưa đủ để an toàn

Trích phép tính ra hàm không có field mutable là một bước tích cực, nhưng **thread safety** còn phụ thuộc:

- Input collection có bị sửa đồng thời không.
- Object trong List có mutable không.
- Dependency như repository/event publisher có thread-safe không.
- Chính sách transaction và optimistic locking.
- Các callback/collector có sửa accumulator dùng chung không.
- Time-of-check/time-of-use có dẫn đến race không.

### 22.1. Ví dụ race khi chuyển sang parallel

```java
List<Long> totals = new java.util.ArrayList<>();

lines.parallelStream()
    .forEach(line ->
        totals.add(line.unitPriceVnd())
    );
```

`ArrayList.add` không an toàn khi nhiều luồng dùng cùng một List. Việc Stream dùng lambda không làm các update trở thành atomic.

Cách thu dữ liệu:

```java
List<Long> totals = lines.stream()
    .map(OrderLine::unitPriceVnd)
    .toList();
```

Nếu caller cần List mutable, dùng `Collectors.toCollection(ArrayList::new)` như phần trước. Nếu caller cần thứ tự và nguồn có encounter order, `toList` giữ encounter order của Stream có thứ tự theo hợp đồng.

### 22.2. Refactor không được biến một thao tác đồng bộ thành async mà không xét hợp đồng

Nếu method cũ trả về **sau khi lưu xong**, thay bằng method tạo `CompletableFuture` nhưng không đợi hoàn tất là đổi hẳn thời điểm quan sát kết quả. Tương tự, thay `forEach` bằng `parallel` hoặc đổi `thenAccept` thành `thenAcceptAsync` có thể đổi thread, timing và exception propagation.

## 23. Thời gian, random, locale và môi trường: dependency ẩn của hàm

Một phép tính có vẻ thuần:

```java
boolean expired =
    deadline.isBefore(java.time.Instant.now());
```

thực ra phụ thuộc vào đồng hồ hệ thống. Khi refactor, nên đưa dependency vào qua một giá trị hoặc `Clock`.

```java
import java.time.Clock;
import java.time.Instant;

static boolean expiredAt(
    Instant deadline,
    Instant now
) {
    return deadline.isBefore(now);
}

static boolean expired(
    Instant deadline,
    Clock clock
) {
    return expiredAt(
        deadline,
        Instant.now(clock)
    );
}
```

`expiredAt` là phép tính dựa trên hai giá trị tường minh. `expired` là adapter đọc đồng hồ được inject. Test có thể dùng `Clock.fixed` để tạo thời điểm xác định.

**Nhưng trong một refactor bảo toàn hành vi, phải so sánh thời điểm đọc clock với phiên bản cũ.** Nếu trước đây chỉ đọc clock sau khi kiểm tra dữ liệu và giờ lại đọc trước, có thể thay kết quả/metric khi crossing boundary hoặc khi dependency lỗi.

Tương tự cần nghĩ về:

- `Random` và thứ tự lấy số.
- `Locale.getDefault()` và quy tắc viết hoa/parse.
- Múi giờ mặc định của hệ thống.
- Charset mặc định khi đọc file.
- Giá trị cấu hình được reload tại runtime.

Đưa dependency ra tường minh là tốt, nhưng **thay mặc định** có thể là thay đổi nghiệp vụ.

## 24. Adapter và anti-corruption layer: giữ hai mô hình cùng tồn tại

Trong hệ thống đang vận hành, một domain model mới có thể dùng record bất biến, còn dữ liệu cũ dùng entity mutable hoặc DTO có quy tắc đặt tên khác.

```text
Legacy controller / repository
            │
            ▼
      Adapter đọc dữ liệu
            │
            ▼
    Functional value model
            │
            ▼
      Pure transformation
            │
            ▼
      Adapter kết quả
            │
            ▼
Legacy response / persistence
```

Adapter giúp **chuyển định dạng và ý nghĩa có chủ đích** mà không buộc caller cũ biết cấu trúc mới.

### 24.1. Giá trị domain khác payload API

Một DTO JSON có thể chứa field nullable theo phiên bản API. Record domain có thể yêu cầu những trường luôn hợp lệ. Adapter cần làm rõ:

- Null có nghĩa gì?
- Field vắng mặt có khác field có giá trị null?
- Giá/tiền theo đơn vị nào?
- Timezone, locale và rounding policy là gì?
- Danh sách có được giữ thứ tự, duplicate và mutability không?
- Nếu lỗi thì trả exception, HTTP status hay Result?

Mỗi quyết định phải được test như **hành vi công khai**, không chỉ test class mới tạo được object.

## 25. Strangler pattern: thay dần thay vì chuyển một lần

Khi module quá lớn để thay nội bộ trong một commit, có thể dùng một facade định tuyến:

```text
                 Existing Clients
                        │
                        ▼
                  CheckoutFacade
                    /       \
                   /         \
             Legacy Path    New Path
                   \         /
                    \       /
              Shared public contract
```

Bắt đầu với đường cũ cho 100% traffic. Sau khi kiểm chứng đường mới:

1. Chạy đường mới trong môi trường test.
2. So sánh kết quả của hai lõi tính toán trên dữ liệu cố định.
3. Bật canary cho một phân đoạn lưu lượng nhỏ có thể nhận diện.
4. Theo dõi sai khác số liệu/lỗi/độ trễ.
5. Tăng dần tỷ lệ nếu có bằng chứng tương đương.
6. Giữ đường cũ hoặc cơ chế quay lại trong giai đoạn chuyển tiếp.

### 25.1. Định tuyến cần ổn định theo một đơn vị nghiệp vụ

Không nên chọn ngẫu nhiên từng lời gọi nếu cùng một đơn có thể bị retry qua các đường khác nhau với trạng thái chưa tương thích. Có thể dùng **hash ổn định theo tenant/order ID** hoặc feature flag có quy tắc rõ.

### 25.2. Nếu hai đường có side effect, không được chạy cả hai thật

Gọi hai service Checkout thật với cùng request để “so sánh” có thể khiến hệ thống:

- Ghi hai đơn.
- Phát hai event.
- Gửi hai thông báo.
- Trừ tồn kho hai lần.

Trong shadow mode, chỉ nên chạy song song **phần tính toán thuần** hoặc dùng môi trường giả lập tách biệt không thể tạo side effect sản xuất.

## 26. Differential testing: so sánh cũ và mới trên cùng input

Khi đã trích lõi tính toán, có thể so sánh hai implementation với **cùng dữ liệu đầu vào**. Ví dụ:

```java
static Quote legacyPricing(
    List<OrderLine> lines,
    boolean vip
) {
    long subtotal = 0;

    for (OrderLine line : lines) {
        if (line.quantity() <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        subtotal +=
            line.unitPriceVnd() * line.quantity();
    }

    long discount = vip ? subtotal / 10L : 0L;

    return new Quote(
        subtotal,
        discount,
        subtotal - discount
    );
}
```

`legacyPricing` ở đây là bản tính toán tham chiếu minh họa, chưa có I/O. Ta có thể tạo nhiều tập dữ liệu rồi so:

```java
List<OrderLine> sample = List.of(
    new OrderLine("A", 2, 12L),
    new OrderLine("B", 3, 9L)
);

for (boolean vip : List.of(false, true)) {
    Quote expected = legacyPricing(sample, vip);
    Quote actual =
        QuoteCalculator.calculateQuote(sample, vip);

    if (!expected.equals(actual)) {
        throw new AssertionError(
            "Difference for vip=" + vip
        );
    }
}
```

Một phép so sánh sâu hơn cần bao gồm **cùng kiểu exception và trace hiệu ứng** trên các input có lỗi, chứ không chỉ output cho dữ liệu hợp lệ.

### 26.1. Dữ liệu nào nên được đưa vào differential test?

- Các trường hợp thực tế được **ẩn danh** và tách thông tin nhạy cảm.
- Các biên số lượng, giá, giảm giá, số lượng dòng.
- Danh sách rỗng, một phần tử, nhiều phần tử.
- Duplicate SKU, thứ tự khác nhau.
- Lỗi dependency được mô phỏng.
- Input có null hoặc dữ liệu lỗi nếu là phần của contract.
- Những case đã từng gây sự cố.

Đừng sao chép log chứa dữ liệu cá nhân hoặc bí mật vào fixture test công khai. **Ẩn danh, kiểm soát truy cập và lưu giữ dữ liệu** vẫn là yêu cầu vận hành.

## 27. Golden master và characterization snapshot: hữu ích nhưng có bẫy

*Golden master test* lưu một bộ đầu ra chuẩn từ hệ thống cũ rồi so bản mới:

```text
Representative inputs
        │
        ├── Legacy implementation
        │       │
        │       ▼
        │   Golden outputs
        │
        └── New implementation
                │
                ▼
       Compare with golden
```

Phù hợp khi hệ thống có nhiều nhánh khó tái lập bằng tay. Tuy nhiên, trước khi lưu snapshot cần loại bỏ hoặc kiểm soát:

- Timestamp, UUID, random token không phải quy tắc cố định.
- Giá trị không ổn định theo timezone/locale.
- Thứ tự Map không được cam kết.
- Các trường riêng tư hoặc bí mật.
- ID môi trường, đường dẫn tuyệt đối, session token.
- Chênh lệch do dữ liệu nguồn thay đổi giữa hai lần chạy.

### 27.1. Không chuẩn hóa mất dữ liệu mà contract thực sự cần

Nếu API công khai **bắt buộc** trả transaction ID hoặc giữ thứ tự các event, việc xóa ID/thứ tự khỏi comparison có thể giấu regression. Chỉ chuẩn hóa những trường **đã được xác định là không liên quan** đến hợp đồng.

### 27.2. Golden master không thay thế specification

Nếu phiên bản cũ tính sai trong một case, golden master ghi lại cái sai đó. Khi sửa bug có chủ đích, cần cập nhật test theo **yêu cầu nghiệp vụ mới**, không ép hệ thống mới bắt chước bug mãi mãi.

## 28. Property-based và metamorphic testing bổ sung cho ví dụ cụ thể

Ngoài test đầu ra cho vài case, ta có thể kiểm tra những **tính chất** của lõi tính toán.

Với domain đã được xác định:

- Tính tổng không phụ thuộc vào tên SKU nếu giá/số lượng giữ nguyên.
- Với `vip=false`, `discountVnd == 0`.
- Với các giá trị không âm trong miền không tràn, `totalVnd == subtotalVnd - discountVnd`.
- Khi tăng số lượng một dòng với đơn giá không âm, tổng không giảm trong miền không tràn và cùng chính sách giá.
- Nếu `lines` là List of records bất biến, hàm không sửa input.

### 28.1. Tránh suy luật sai ngoài miền

Luật “tăng quantity làm total không giảm” **có thể sai với hành vi cũ** nếu giá âm được chấp nhận hoặc long overflow. Luật nào cũng cần **tiền điều kiện**. Không đưa một tính chất “nghe có vẻ hợp lý” vào test rồi coi implementation không thỏa là regression, khi thực tế specification chưa xác định.

### 28.2. Dùng metamorphic test để kiểm tra refactor

Nếu hàm chỉ cộng giá trị không có side effect và không có ràng buộc theo thứ tự, ta có thể kiểm tra việc hoán vị dòng có làm thay tổng hay không. Nhưng nếu hệ thống tính chiết khấu dựa vào **dòng đầu** hoặc ném lỗi ở **dòng sai đầu tiên**, hoán vị sẽ đổi hành vi, nên không được áp dụng luật đó.

## 29. Shadow mode và so sánh trên đường đi thực tế

Sau khi unit/integration test đạt, có thể chạy **shadow computation**: tính toán song song hai lõi với cùng snapshot, dùng một kết quả cho quyết định thật, kết quả còn lại chỉ để so sánh.

```text
                   Input snapshot
                         │
              ┌──────────┴─────────┐
              ▼                    ▼
        Legacy calculator     New calculator
              │                    │
              ▼                    ▼
        Live decision       Comparison only
              │                    │
              ▼                    ▼
        One I/O path       Differences metric
```

**Không** áp dụng shadow mode trực tiếp với service gây I/O như `store.save` hoặc `events.accepted` khi chưa có cơ chế cô lập hiệu ứng.

### 29.1. So sánh cái gì?

- Output/các trường quan trọng của Quote.
- Kiểu/mã lỗi.
- Số lượng phần tử xử lý.
- Độ trễ và tài nguyên (không cần bitwise giống nhau).
- Những khác biệt được phép như thứ tự của tập hợp không có order nếu contract không yêu cầu.
- Chênh lệch theo phân nhóm khách hàng, loại đơn, kích thước lô.

Nếu hai phép tính chứa dependency thời gian/random, phải cung cấp **cùng snapshot/seed/clock** hoặc xác định quy tắc so sánh tương ứng.

### 29.2. Shadow vẫn có chi phí và rủi ro

Một pipeline shadow có thể nhân đôi CPU, memory hoặc số lần đọc dependency. Nếu phần lõi “thuần” vẫn vô tình gọi DB, shadow sẽ tác động hệ thống sản xuất. Chỉ bật khi đã kiểm tra **đường gọi thực sự và vòng đời tài nguyên**.

## 30. Canary và feature flag: thay đổi theo lát cắt có thể kiểm chứng

Sau khi đường mới được chứng minh tương đương ở cấp test và shadow:

- Chọn một lát traffic nhỏ theo khóa ổn định.
- Theo dõi error rate, latency, failed transactions, event delivery và số liệu nghiệp vụ.
- So sánh với baseline cùng điều kiện.
- Định nghĩa ngưỡng/tiêu chí ngừng hoặc quay lại.
- Tăng dần tỷ lệ khi không có sai khác bất thường.

Feature flag thường nên được đặt **ở ranh giới điều phối**, không rải những nhánh `if (newMode)` khắp hàng chục hàm thuần. Các nhánh phân tán dễ khiến cùng một request đi qua pha trộn hai implementation.

### 30.1. Quay lại code cũ không có nghĩa rollback trạng thái

Nếu đường mới đã thay schema DB, phát event hoặc lưu bản ghi, tắt feature flag chỉ đổi **đường đi tiếp theo**, không tự đảo dữ liệu đã ghi. Vì vậy một kế hoạch rollback cần đánh giá:

- Data migration có tương thích ngược không.
- Có khả năng đọc dữ liệu do cả hai phiên bản ghi không.
- Cần bù trừ hay sửa dữ liệu đã phát sinh không.
- Event consumer có nhận cả hai version không.
- Có thao tác một chiều không thể hoàn tác không.

Đây là lý do **giữ schema và protocol ổn định** trong bước refactor ban đầu thường có giá trị lớn.

## 31. Tránh đổi quá nhiều thứ trong cùng một lần

Một bản “refactor lớn” rất dễ bao gồm đồng thời:

```text
Class mutable → record
for-loop → parallel stream
exception → Optional.empty
long → BigDecimal
synchronous → CompletableFuture
JPA repository → new data source
HTTP response field đổi tên
event được gửi trước DB save
```

Mỗi chuyển đổi trên có thể tác động hành vi. Nếu tất cả cùng thay, khi test hoặc vận hành thấy sai khác, rất khó biết nguyên nhân.

Một lịch thay đổi an toàn hơn:

| Vòng | Thay đổi | Bằng chứng cần |
| --- | --- | --- |
| 1 | Thêm test characterization | Giá trị, lỗi, trace hiệu ứng được ghi nhận |
| 2 | Trích phép tính thuần | Unit test và trace legacy giữ nguyên |
| 3 | Đưa input snapshot qua adapter | Test alias, null, thứ tự, data consistency |
| 4 | Thêm Result nội bộ nếu cần | Adapter bảo toàn exception/status public |
| 5 | Chọn Stream/collector cho phép tính rõ hơn | Test thứ tự/trùng/lazy/empty |
| 6 | Đưa seam và định tuyến | Differential/shadow không double side effect |
| 7 | Đổi nghiệp vụ có chủ đích | Specification mới, migration và canary |

Không nhất thiết phải làm đủ bảy vòng. Nếu sau vòng 2 hệ thống đã dễ đọc, dễ test và đủ hiệu quả, có thể **dừng đúng chỗ**.

## 32. Những trường hợp nên giữ OOP thay vì cưỡng ép FP

Phong cách hàm rất hợp cho **chuyển đổi giá trị**: tính tiền, chuẩn hóa, validation, chọn chiến lược, map dữ liệu, phân loại, tổng hợp. Nhưng nhiều trách nhiệm trong ứng dụng Java vẫn phù hợp tự nhiên với object:

- Entity quản lý bởi ORM và vòng đời transaction.
- Adapter repository, HTTP client và message producer.
- Resource owner như connection, stream, file handle.
- Cache có trạng thái và chính sách invalidation.
- Actor/event loop hoặc state machine có thiết kế riêng.
- Dependency injection, lifecycle hooks và framework extension points.

**Tích hợp FP không yêu cầu loại bỏ OOP.** Một service hướng đối tượng có thể quản lý tài nguyên và gọi nhiều hàm thuần; một record bất biến có thể được đưa qua repository adapter; một functional interface có thể dùng để inject chiến lược mà không cần một class hierarchy lớn.

### 32.1. Tránh abstraction chỉ vì “trông hàm hơn”

Nếu một biểu thức `stream().map(...).flatMap(...).collect(...)` khó đọc hơn vòng lặp cũ và không tăng khả năng test/bảo toàn invariant, đừng ép refactor. Một vòng lặp với mutation **cục bộ**, không lộ state ngoài và không I/O vẫn có thể là lựa chọn thiết kế tốt.

## 33. Checklist code review cho từng commit refactor

Trước khi merge, xem xét lần lượt:

### Hợp đồng và dữ liệu

1. Input/output có cùng kiểu và semantics không?
2. Null, empty, duplicate và encounter order có được giữ không?
3. Collection trả ra có cùng quy tắc sửa được không?
4. Record/value object có làm thay alias/identity đang được sử dụng không?
5. Constructor validation có tạo lỗi sớm hơn không?
6. Chữ ký API/exception/serialization có tương thích với caller không?

### Logic và số học

7. Chính sách làm tròn, chia nguyên, overflow có thay đổi không?
8. Có bỏ qua giá trị thiếu thay vì báo lỗi không?
9. Logic chạy cùng số lần hay có side effect trong callback làm khác quan sát không?
10. Có dựa vào thời gian/random/locale hoặc cấu hình runtime không?
11. Các luật đại số áp dụng trong **miền input nào**?

### Hiệu ứng và vận hành

12. Thứ tự DB write, event, audit có giữ nguyên không?
13. Transaction boundary, rollback, lock, retry có bị đổi không?
14. Một request có thể chạy qua cả hai đường và ghi hai lần không?
15. Có nguồn hoặc object bị sửa đồng thời không?
16. Deadline/timeout/cancellation có đổi không?
17. Có đủ metric/log để so canary và phát hiện sai khác không?
18. Nếu quay lại, dữ liệu mới có còn đọc được bởi code cũ không?

Không phải commit nào cũng cần một cuộc họp lớn; checklist chỉ giúp review **những vùng rủi ro phù hợp** với phần code đã sửa.

## 34. Những sai lầm đặc trưng khi tái cấu trúc OOP ↔ FP

### Sai lầm 1 — Đo “bảo toàn” chỉ bằng giá trị trả về

Hai service có cùng Quote nhưng gửi event khác thứ tự hoặc gửi trùng không tương đương về hành vi.

### Sai lầm 2 — “Sửa luôn” bug tràn số trong commit refactor

Đổi `+` thành `Math.addExact` hoặc `long` thành `BigDecimal` có thể đúng về nghiệp vụ nhưng đổi kết quả/exception. Tách thay đổi có chủ đích.

### Sai lầm 3 — Đổi entity mutable thành record trên diện rộng

Điều này có thể phá ORM/proxy/identity/serialization. Dùng record nội bộ và adapter có hợp đồng, đừng ép chuyển toàn bộ model.

### Sai lầm 4 — Dùng `Stream.toList()` khi caller cần danh sách mutable

`Stream.toList()` trả list unmodifiable. Cần giữ contract về mutability thay vì chỉ so nội dung.

### Sai lầm 5 — Dùng `findAny` hoặc parallel Stream ở nơi yêu cầu thứ tự

Điều đó có thể thay phần tử được chọn hoặc thứ tự hiệu ứng. Không lấy kết quả “lần chạy thử giống nhau” làm bằng chứng.

### Sai lầm 6 — Dùng `Optional.empty()` che mọi loại exception

Không tìm thấy, input sai và DB unavailable cần có thể phân biệt nếu caller dựa vào nguyên nhân.

### Sai lầm 7 — Đặt tác dụng phụ trong `map`/`peek`/predicate

Làm khó suy luận thời điểm và số lần thực thi, đặc biệt khi Stream có lazy evaluation, short-circuit và parallel.

### Sai lầm 8 — Tưởng feature flag đảo ngược mọi thứ

Feature flag chỉ thay đường đi tương lai, không xóa các ghi dữ liệu hoặc event đã xảy ra.

### Sai lầm 9 — Chạy cả service cũ và mới trong shadow mode trên production

Nếu cả hai có side effect, có thể ghi hoặc phát sự kiện trùng. Shadow nên so sánh phần tính toán an toàn hoặc môi trường cách ly.

### Sai lầm 10 — Dùng mock để chứng minh transaction đã commit/rollback

Mock chỉ chứng minh gọi phương thức theo kịch bản, không thể khẳng định database thực sự rollback. Cần integration test ở tầng dữ liệu.

### Sai lầm 11 — Tưởng method reference luôn làm đúng thời điểm đọc

`entity::getPrice` trì hoãn lời gọi; snapshot đọc giá ngay. Hai cách khác nhau nếu object có thể đổi/lazy-load.

### Sai lầm 12 — Đổi đồng bộ thành async để “có thể scale hơn”

Nếu phương thức cũ chỉ trả sau khi lưu, async có thể khiến caller quan sát trạng thái sớm hơn hoặc lỗi được chuyển sang kênh khác. Đây là đổi contract.

### Sai lầm 13 — Xóa test legacy ngay khi test lõi mới pass

Lõi mới đúng không bảo đảm shell vẫn lưu/gửi đúng. Giữ characterization và integration tests cho tới khi seam mới được kiểm chứng.

### Sai lầm 14 — Tối ưu quá sớm khi chưa biết điểm nghẽn

Trích hàm trước, đo profiling, rồi mới cân nhắc allocation, stream overhead hoặc parallel. Không phức tạp hóa cấu trúc để theo đuổi lợi ích giả định.

## 35. Bài tập thực hành

### Bài 1 — Xác định quan sát cần bảo toàn

Với `LegacyCheckoutService`, liệt kê ít nhất tám điều caller hoặc hệ thống ngoài có thể quan sát. Phân biệt **kết quả**, **ngoại lệ**, **tác dụng phụ**, **thứ tự** và **tính mutable**.

### Bài 2 — Characterization test thất bại của event

Thêm test nơi `store.save` thành công nhưng `events.accepted` ném `IllegalStateException`. Xác minh store đã được gọi trước, event đã thử gọi, phương thức không trả Quote bình thường. Giải thích những gì test này **không chứng minh** về commit/rollback DB thật.

### Bài 3 — Trích hàm không đổi phép tính

Từ `LegacyCheckoutService`, viết `QuoteCalculator.calculateQuote` tương đương. Không dùng `Math.addExact`, không đổi kiểu số, không đổi công thức VIP. So sánh các giá trị trả và exception.

### Bài 4 — Tách bug fix khỏi refactor

Sau khi hoàn thành bài 3, tạo một yêu cầu nghiệp vụ mới: **từ chối overflow**. Thiết kế bước thay đổi riêng dùng `Math.multiplyExact`/`Math.addExact` hoặc kiểu số có miền lớn hơn. Nêu test nào thay đổi và vì sao đó không còn là refactor bảo toàn hành vi.

### Bài 5 — Identity và mutation

Dùng `LegacyCart` và alias ở phần 13. Giải thích vì sao trả `ImmutableCart` mới làm caller qua alias không nhìn thấy cập nhật. Trích `discountTotal` để giữ side effect setter ở biên.

### Bài 6 — Collection semantics

Thay vòng lặp tạo `ArrayList` bằng Stream mà vẫn trả kết quả **mutable** và giữ thứ tự phần tử. So sánh `toList`, `Collectors.toList` và `toCollection(ArrayList::new)`.

### Bài 7 — Null và Optional

Cho:

```java
String result = value != null ? value : loadFallback();
```

Viết lại bằng Optional sao cho fallback chỉ chạy khi value null. Sau đó giải thích vì sao `orElse(loadFallback())` có thể đổi hành vi.

### Bài 8 — Exception semantics

Một service cũ ném `IllegalArgumentException` với thông điệp cụ thể. Tạo một implementation nội bộ trả một nhánh lỗi có kiểu, rồi viết adapter làm caller cũ vẫn nhận exception tương thích. Kiểm tra cả thời điểm phát sinh lỗi so với thao tác ghi dữ liệu.

### Bài 9 — Đồng hồ như dependency

Thay `Instant.now()` trong một phép kiểm tra hết hạn bằng `Clock` được inject và `expiredAt(deadline,now)`. Viết test dùng `Clock.fixed`. Nêu những điều có thể thay đổi nếu chuyển thời điểm đọc clock.

### Bài 10 — Chọn nơi chuyển entity sang record

Một JPA entity có các getter lazy và setter được ORM theo dõi. Vẽ adapter tạo một `OrderSnapshot` từ entity rồi đưa vào hàm thuần. Xác định transaction boundary cần có khi đọc field lazy.

### Bài 11 — So sánh hành vi dưới lỗi dependency

Viết fake `OrderStore` và `OrderEvents` ghi trace. Dùng cùng bộ input chạy phiên bản cũ và phiên bản mới. So sánh return/exception/trace. Thêm một lỗi ở store và một lỗi ở event.

### Bài 12 — Shadow mode không có double side effect

Thiết kế một sơ đồ chạy `legacyPricing` và `newPricing` trên **cùng snapshot** rồi chỉ cho một kết quả đi qua `store.save`. Tạo metric cho sai khác và giải thích tại sao không thể gọi cả hai CheckoutService thật.

### Bài 13 — Feature flag ổn định

Thiết kế định tuyến 5% tenant sang implementation mới mà mỗi tenant luôn đi cùng đường trong các lần gọi. Mô tả cách theo dõi error rate và tiêu chí rollback. Nêu giới hạn của rollback nếu schema đã thay đổi.

### Bài 14 — Đồng thời và collection

Phân tích hai đoạn:

```java
lines.parallelStream().forEach(
    line -> totals.add(line.unitPriceVnd())
);

List<Long> values = lines.stream()
    .map(OrderLine::unitPriceVnd)
    .toList();
```

Nêu giả định về thread safety của `totals`, mutability của danh sách kết quả và encounter order.

### Bài 15 — Diff test và input biên

Tạo bộ input gồm danh sách rỗng, giá âm, quantity 0, danh sách có phần tử null, giá trị gần `Long.MAX_VALUE` và nhiều dòng. Với mỗi case, mô tả kết quả/exception và trace mong đợi ở cả hai phiên bản.

### Bài 16 — Quyết định không refactor

Một vòng lặp ngắn đã rõ, chỉ sửa biến tích lũy cục bộ, không I/O, có test, không gặp lỗi hiệu năng. Có đáng đổi sang ba tầng `flatMap`/`reduce` hay không? Đưa ra tiêu chí về độ rõ, tính đúng, khả năng test và chi phí bảo trì.

### Bài 17 — Tách feature khỏi refactor

Đội ngũ muốn đồng thời hỗ trợ giảm giá VIP 12%, thay đổi email thông báo và chuyển sang FP. Đề xuất chuỗi thay đổi nhỏ, test tương ứng và cách giữ đường quay lại. Phân biệt từng commit **cấu trúc** với commit **đổi chính sách**.

### Bài 18 — Chuẩn bị bản review

Viết một báo cáo ngắn cho Pull Request vừa trích `QuoteCalculator`: mô tả phạm vi, các hành vi được giữ, danh sách test, những thay đổi **cố ý chưa làm**, rủi ro còn lại và bước tiếp theo. Không tuyên bố “không có rủi ro” chỉ vì unit test pass.

## 36. Câu hỏi tự đánh giá

1. Refactor bảo toàn hành vi khác sửa bug như thế nào?
2. Vì sao giá trị trả về bằng nhau chưa đủ chứng minh hai service tương đương?
3. Những tác dụng phụ nào thường cần giữ thứ tự?
4. Characterization test làm rõ điều gì và không chứng minh điều gì?
5. Vì sao test lỗi dependency quan trọng như test happy path?
6. Functional core có thể dùng mutation cục bộ không?
7. Những điều kiện nào giúp `QuoteCalculator` có kết quả xác định?
8. Nếu input List bị sửa đồng thời, giả định tính thuần bị ảnh hưởng ra sao?
9. Vì sao không nên đổi `+` thành `Math.addExact` trong commit chỉ refactor?
10. Phép chia nguyên trong chính sách VIP ảnh hưởng kết quả như thế nào?
11. Một seam có thể nằm ở đâu trong hệ thống OOP?
12. Interface có một abstract method có tự bảo đảm callback thuần không?
13. Vì sao DTO/record nội bộ có thể ít rủi ro hơn đổi JPA entity?
14. Identity của object mutable có thể là một phần hành vi công khai như thế nào?
15. `List.copyOf` tạo bất biến sâu hay chỉ snapshot cấu trúc?
16. `Stream.toList()` khác một `ArrayList` cũ ở điểm quan trọng nào?
17. `Collectors.toList()` có cam kết trả một `ArrayList` mutable không?
18. `findAny` có bảo đảm chọn phần tử đầu tiên theo encounter order không?
19. Vì sao parallel `forEach` có thể đổi thứ tự audit?
20. Vì sao `Optional.orElse(expensive())` có thể làm thêm công việc?
21. `Optional.empty()` có diễn đạt được DB unavailable không?
22. Tại sao thời điểm đọc một lazy getter là một phần hành vi?
23. Dùng `Clock.fixed` giúp kiểm thử điều gì?
24. Khi nào một thay đổi synchronous → asynchronous phá hợp đồng caller?
25. Transaction DB có tự rollback một email/event đã phát không?
26. Vì sao shadow mode không nên chạy hai service có side effect thật?
27. Feature flag có đảo ngược dữ liệu đã ghi hay không?
28. Differential test nên so sánh những gì ngoài result?
29. Golden master có thể đóng băng bug cũ không?
30. Khi nào cần kiểm tra cả thứ tự lẫn số lượng event?
31. Những bất biến nào phải có tiền điều kiện rõ trước khi property-test?
32. Việc thêm một record nội bộ có nhất thiết phải thay API public không?
33. Vì sao nên tách đổi hợp đồng exception khỏi đổi cấu trúc vòng lặp?
34. Trong trường hợp nào giữ OOP là lựa chọn tốt?
35. Khi nào một vòng lặp cục bộ phù hợp hơn Stream phức tạp?
36. Nếu một PR đổi cả schema, transaction, kiểu số và pattern FP, nên chia nhỏ thế nào?
37. Tiêu chí nào cho phép tăng tỷ lệ canary?
38. Sau khi đổi internal implementation, tại sao integration test vẫn cần?
39. Một thay đổi “tương đương” có bắt buộc có cùng tốc độ tính không?
40. Năng lực FP nào giúp tách tính toán khỏi I/O mà không loại bỏ lớp hướng đối tượng?

## 37. Kết luận: refactor an toàn là quá trình thay cấu trúc có bằng chứng

Tái cấu trúc từng phần từ OOP sang phong cách hàm không phải cuộc thi đổi được nhiều cú pháp nhất. Mục tiêu là **làm phần tính toán dễ suy luận và kiểm thử hơn, trong khi hành vi ứng dụng đang vận hành vẫn được kiểm soát**.

Một quy trình bền vững:

```text
Characterize legacy behavior
          │
          ▼
Capture observable contract
          │
          ▼
Extract a small pure calculation
          │
          ▼
Keep imperative shell + public API stable
          │
          ▼
Run unit + integration + differential tests
          │
          ▼
Review order, errors, mutation, concurrency
          │
          ▼
Ship gradually, observe and preserve rollback path
```

Tư duy hàm cung cấp những công cụ mạnh: phép biến đổi giá trị, dữ liệu bất biến, hàm bậc cao, hợp thành, `map`/`flatMap`, tách hiệu ứng và khả năng suy luận theo quy luật. Hướng đối tượng vẫn có vai trò trong quản lý tài nguyên, lifecycle, transaction, repository và giao tiếp framework. Hai phong cách **không đối lập bắt buộc**; chúng có thể cùng tồn tại và bổ trợ nhau qua những ranh giới có tên rõ.

**Nguyên tắc cuối cùng:** Trước mỗi thay đổi, hãy trả lời được ba câu hỏi: **hành vi nào phải giữ, bằng chứng nào chứng minh đã giữ, và đường quay lại là gì nếu nhận định sai**. Khi ba câu hỏi đó có câu trả lời cụ thể, việc đưa Functional Programming vào hệ thống Java hiện hữu mới thực sự là một cải tiến có kiểm soát.
