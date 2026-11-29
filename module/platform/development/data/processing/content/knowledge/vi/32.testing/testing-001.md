# Kiểm thử độc lập từng phép biến đổi thuần túy

> **Chương: Kiểm thử — module `DATA_PROCESSING`.** Một pipeline dữ liệu thường đi qua chuẩn hóa, lọc, biến đổi, gom nhóm, join và tổng hợp. Trong Java, nhiều bước có thể viết bằng Collections và Stream API. Bài này hướng dẫn tách **từng phép biến đổi thuần túy** thành hàm có đầu vào, đầu ra và hợp đồng rõ ràng để kiểm thử trực tiếp, nhanh và có thể lặp lại. Cách làm dùng được cho logic nghiệp vụ trong batch, streaming lẫn xử lý phân tán; phần tương tác với nguồn, state, cửa sổ thời gian, backpressure và sink còn cần những lớp kiểm thử bổ sung.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Nhận diện một phép biến đổi thuần túy và tách nó khỏi thao tác đọc/ghi dữ liệu, thời gian hệ thống và trạng thái dùng chung.
2. Viết **hợp đồng kiểm thử** cho các bước normalize, filter, map, group/aggregate và join: đầu vào, đầu ra, quy tắc dữ liệu lỗi, tính bất biến và thứ tự.
3. Viết unit test bằng **JUnit 5** cho từng hàm Java, bao gồm trường hợp chuẩn, biên, bất hợp lệ, rỗng và tràn số.
4. Kiểm chứng các tính chất như tính xác định (*determinism*), không sửa đầu vào, tính lặp lại của chuẩn hóa (*idempotence*) và tính bất biến theo thứ tự khi bài toán cho phép.
5. Phân biệt unit test của hàm thuần túy với integration test của pipeline có I/O, checkpoint, trạng thái và nơi ghi kết quả.

## 2. Vì sao phải kiểm thử riêng từng phép biến đổi?

Xét pipeline tính doanh thu đơn hàng đã thanh toán:

```mermaid
flowchart LR
    A[(File / queue / DB)] --> B[Đọc và giải mã]
    B --> C[Chuẩn hóa]
    C --> D[Lọc bản ghi]
    D --> E[Ghép thông tin khách hàng]
    E --> F[Gom nhóm và tổng hợp]
    F --> G[(Sink)]
    classDef pure fill:#E8F4E9,stroke:#357B40,color:#173B21;
    class C,D,E,F pure;
```

Trong sơ đồ, các bước giữa pipeline có thể thiết kế thành hàm thuần túy, còn đọc nguồn và ghi sink là các thao tác có tác dụng bên ngoài (*side effect*). Nếu một bài kiểm thử duy nhất đọc file thật, kết nối DB rồi so sánh doanh thu cuối cùng, khi sai kết quả rất khó biết lỗi nằm ở việc chuẩn hóa, lọc, join hay tổng hợp. Với các hàm nhỏ độc lập, ta xác định lỗi ngay tại quy tắc vi phạm.

**Hàm thuần túy** có hai tính chất cơ bản:

- Với cùng đầu vào và cùng quy tắc, hàm luôn cho cùng kết quả hoặc cùng ngoại lệ đã định nghĩa. Nó không phụ thuộc đồng hồ hiện tại, trạng thái biến toàn cục, biến môi trường, dữ liệu DB thay đổi hay nguồn ngẫu nhiên không được truyền vào.
- Hàm không tạo thay đổi quan sát được ở bên ngoài: không ghi DB/file, không phát thông điệp, không sửa collection/đối tượng do người gọi sở hữu và không thay đổi state dùng chung.

```java
final class TransformExamples {
    // Thuần túy: giá trị được quyết định bởi tham số.
    static long addCents(long a, long b) {
        return Math.addExact(a, b);
    }

    // Không thuần túy: kết quả thay đổi theo đồng hồ máy.
    static boolean isLate(java.time.Instant eventTime) {
        return eventTime.isBefore(java.time.Instant.now());
    }

    // Tách dependency thành đối số; dễ test tại mốc thời gian cố định.
    static boolean isLate(java.time.Instant eventTime,
                          java.time.Instant deadline) {
        return eventTime.isBefore(deadline);
    }
}
```

Không phải mọi phép biến đổi dùng Stream API tự động thuần túy. Ví dụ, `stream.peek(x -> externalList.add(x))` làm thay đổi collection bên ngoài; `map(x -> repository.findById(x.id()))` gọi I/O; `parallelStream()` với một `HashMap` chia sẻ chưa đồng bộ có thể làm kết quả không xác định. Ngược lại, một vòng `for` tạo collection mới, không sửa input và chỉ phụ thuộc đối số vẫn có thể thuần túy.

## 3. Xác định hợp đồng trước khi viết test

Hợp đồng biến một mô tả mơ hồ như “chuẩn hóa đơn hàng” thành các điều có thể chứng minh đúng hoặc sai:

| Bước | Ví dụ hợp đồng | Điều cần kiểm thử riêng |
| --- | --- | --- |
| Chuẩn hóa (*normalize/map*) | `" acme " → "ACME"` với mã khách hàng không phân biệt chữ hoa/thường | `null`, chuỗi trống, Unicode, `Locale`, dữ liệu tiền, không sửa đối tượng gốc |
| Lọc (*filter*) | Chỉ chọn đơn `PAID` có số tiền dương | Giá trị bằng 0, trạng thái chưa thanh toán, âm, giá trị tại ranh giới |
| Gom nhóm (*group*) | Cùng khóa khách hàng có một nhóm | Khóa đã chuẩn hóa, nhóm rỗng, thứ tự đầu vào, số lượng nhóm |
| Tổng hợp (*aggregate*) | Cộng số tiền theo từng khách hàng bằng đơn vị cent | Giá trị chính xác, tràn `long`, đảo thứ tự, dữ liệu trùng |
| Join | Ghép đơn hàng với hồ sơ khách hàng theo khóa | Có khớp/không khớp, khóa trùng phía bảng tra cứu, `inner` hay `left` join |
| Cửa sổ (*window*) | Xác định cửa sổ từ `eventTime`, timezone và độ dài được truyền vào | Sát biên, lệch múi giờ, thứ tự sự kiện, thời gian đến muộn |

Trước khi viết ví dụ, thống nhất các quy tắc nghiệp vụ sau:

1. `eventId` **phân biệt** chữ hoa và thường; chỉ loại khoảng trắng đầu/cuối. Không tự ý viết hoa hoặc thay đổi định danh nguồn.
2. `customerId` **không phân biệt** chữ hoa và thường theo hợp đồng minh họa; được `strip()` và viết hoa bằng `Locale.ROOT`.
3. Tiền đầu vào là chuỗi thập phân **không âm**, không có dấu phân tách hàng nghìn, tối đa hai chữ số sau dấu chấm; chuyển sang `long` đơn vị **cent** mà không làm tròn ngầm.
4. Bản ghi không hợp lệ được trả về `Optional.empty()`; đây là lựa chọn đơn giản cho bài học. Trong production thường cần kiểu kết quả có lý do lỗi và nhánh cách ly, không âm thầm đánh mất sự kiện.
5. Chỉ trạng thái `PAID` với số tiền `> 0` tham gia tổng hợp. Hàm tổng hợp giả định input đã chuẩn hóa và **chưa** giải quyết chống trùng `eventId`.

Định nghĩa rõ những điều này giúp test kiểm tra nghiệp vụ thay vì cố bám theo từng dòng code. Chẳng hạn, nếu `eventId = "a1"` và `"A1"` là hai ID khác nhau, unit test phải bảo vệ sự khác biệt đó.

## 4. Ví dụ code Java 17: các phép biến đổi độc lập

Tạo file `src/main/java/example/processing/OrderTransforms.java`. Các hàm không truy cập DB, đồng hồ, file hay state dùng chung. Đầu vào là record bất biến; hàm tổng hợp tạo map mới và trả về dạng không cho sửa đổi.

```java
package example.processing;

import java.math.BigDecimal;
import java.util.Collections;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.TreeMap;
import java.util.stream.Collectors;

public final class OrderTransforms {
    private OrderTransforms() {}

    public record RawOrder(String eventId, String customerId,
                           String amount, String status) {}

    public record Order(String eventId, String customerId,
                        long amountCents, String status) {}

    public record EnrichedOrder(Order order, String customerTier) {}

    // Hợp đồng: customerId không phân biệt hoa/thường; null là chuỗi rỗng.
    public static String canonicalCustomerId(String raw) {
        return raw == null ? "" : raw.strip().toUpperCase(Locale.ROOT);
    }

    // Biến dữ liệu thô thành dữ liệu đã chuẩn hóa, không sửa RawOrder.
    public static Optional<Order> normalize(RawOrder raw) {
        Objects.requireNonNull(raw, "raw");

        String eventId = raw.eventId() == null
                ? "" : raw.eventId().strip();
        String customerId = canonicalCustomerId(raw.customerId());
        String status = raw.status() == null
                ? "" : raw.status().strip().toUpperCase(Locale.ROOT);

        if (eventId.isEmpty() || customerId.isEmpty()
                || raw.amount() == null) {
            return Optional.empty();
        }

        String amount = raw.amount().strip();
        // Ví dụ chấp nhận 12, 12.3, 12.30; từ chối 12,30, -1 và 1e3.
        if (!amount.matches("[0-9]+(?:\\.[0-9]{1,2})?")) {
            return Optional.empty();
        }

        try {
            long cents = new BigDecimal(amount)
                    .movePointRight(2).longValueExact();
            return Optional.of(new Order(eventId, customerId, cents, status));
        } catch (ArithmeticException overflow) {
            return Optional.empty();
        }
    }

    // Predicate thuần túy, test được mà không cần khởi động pipeline.
    public static boolean isPaidPositive(Order order) {
        Objects.requireNonNull(order, "order");
        return "PAID".equals(order.status()) && order.amountCents() > 0;
    }

    // Inner join với bảng tra cứu đã truyền vào, không truy vấn DB.
    public static Optional<EnrichedOrder> innerJoinCustomer(
            Order order, Map<String, String> tierByCustomer) {
        Objects.requireNonNull(order, "order");
        Objects.requireNonNull(tierByCustomer, "tierByCustomer");
        String tier = tierByCustomer.get(order.customerId());
        return tier == null ? Optional.empty()
                : Optional.of(new EnrichedOrder(order, tier));
    }

    // Tổng hợp theo customerId; cần input đã normalize, không chứa null.
    // Math.addExact giúp fail rõ ràng nếu tràn số nguyên.
    public static Map<String, Long> paidTotalByCustomer(List<Order> orders) {
        Objects.requireNonNull(orders, "orders");
        Map<String, Long> result = orders.stream()
                .filter(OrderTransforms::isPaidPositive)
                .collect(Collectors.toMap(
                        Order::customerId,
                        Order::amountCents,
                        Math::addExact,
                        TreeMap::new));
        return Collections.unmodifiableMap(result);
    }
}
```

Với Java, `record` cung cấp so sánh theo giá trị (`equals/hashCode`) phù hợp để kiểm tra DTO. `TreeMap` giúp thứ tự duyệt kết quả ổn định theo khóa; bản thân bài toán tổng hợp không yêu cầu input phải có thứ tự. Phần cộng dùng `Math.addExact` để **phát hiện tràn số** thay vì cho ra kết quả sai im lặng. Nếu muốn hỗ trợ miền giá trị lớn hơn `long`, cần đổi hợp đồng sang `BigInteger`/`BigDecimal` tương ứng.

Đối với `innerJoinCustomer`, việc không tìm được khách hàng trả `Optional.empty()` là **quy tắc inner join**. Với left join, phải thiết kế kiểu đầu ra biểu diễn thiếu dữ liệu và viết test khác. `Map` đầu vào được cung cấp sẵn thay vì gọi repository trong hàm; việc nạp, kiểm tra trùng khóa và cập nhật bảng tra cứu được kiểm tra ở lớp khác.

## 5. Viết unit test cho từng hàm với JUnit 5

Tạo `src/test/java/example/processing/OrderTransformsTest.java` và dùng JUnit Jupiter (`org.junit.jupiter.api`). Ví dụ sau kiểm tra giá trị mong đợi, tình huống lỗi, không thay đổi input và những tính chất cơ bản của phép tổng hợp.

```java
package example.processing;

import static org.junit.jupiter.api.Assertions.*;

import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import example.processing.OrderTransforms.RawOrder;
import example.processing.OrderTransforms.Order;
import example.processing.OrderTransforms.EnrichedOrder;

class OrderTransformsTest {

    @Test
    void canonicalizeIsDeterministicAndIdempotent() {
        assertEquals("ACME", OrderTransforms.canonicalCustomerId(" acme "));
        assertEquals("", OrderTransforms.canonicalCustomerId(null));
        assertEquals("", OrderTransforms.canonicalCustomerId("   "));

        for (String input : List.of(" acme ", "MiXeD", "")) {
            String once = OrderTransforms.canonicalCustomerId(input);
            assertEquals(once, OrderTransforms.canonicalCustomerId(once));
            assertEquals(once, OrderTransforms.canonicalCustomerId(input));
        }
    }

    @Test
    void normalizeParsesCentsAndKeepsOriginalEventIdCase() {
        RawOrder raw = new RawOrder(" e-01 ", " acme ", "12.30", " paid ");
        RawOrder snapshot = new RawOrder(" e-01 ", " acme ", "12.30", " paid ");

        Optional<Order> expected = Optional.of(
                new Order("e-01", "ACME", 1230L, "PAID"));
        assertEquals(expected, OrderTransforms.normalize(raw));
        assertEquals(expected, OrderTransforms.normalize(raw)); // lặp lại
        assertEquals(snapshot, raw);                            // không mutate

        assertEquals(Optional.of(new Order("A1", "ACME", 0L, "PAID")),
                OrderTransforms.normalize(
                        new RawOrder("A1", "ACME", "0.00", "PAID")));
        assertNotEquals(
                OrderTransforms.normalize(new RawOrder("a1", "ACME", "1", "PAID")),
                OrderTransforms.normalize(new RawOrder("A1", "ACME", "1", "PAID")));
    }

    @Test
    void normalizeRejectsInvalidRowsWithoutThrowingForBadFields() {
        List<RawOrder> invalid = List.of(
                new RawOrder("", "ACME", "1.00", "PAID"),
                new RawOrder("e2", "   ", "1.00", "PAID"),
                new RawOrder("e3", "ACME", "1.001", "PAID"),
                new RawOrder("e4", "ACME", "1,00", "PAID"),
                new RawOrder("e5", "ACME", "-1.00", "PAID"),
                new RawOrder("e6", "ACME", "1e3", "PAID"),
                new RawOrder("e7", "ACME", "92233720368547758.08", "PAID"),
                new RawOrder("e8", "ACME", null, "PAID"));

        for (RawOrder row : invalid) {
            assertTrue(OrderTransforms.normalize(row).isEmpty(),
                    () -> "Unexpected valid row: " + row);
        }
        assertThrows(NullPointerException.class,
                () -> OrderTransforms.normalize(null));
    }

    @Test
    void paidPredicateTestsBothStatusAndMoneyBoundary() {
        assertTrue(OrderTransforms.isPaidPositive(
                new Order("e1", "ACME", 1L, "PAID")));
        assertFalse(OrderTransforms.isPaidPositive(
                new Order("e2", "ACME", 0L, "PAID")));
        assertFalse(OrderTransforms.isPaidPositive(
                new Order("e3", "ACME", 500L, "PENDING")));
    }

    @Test
    void innerJoinTestsMatchAndMissingKey() {
        Order order = new Order("e1", "ACME", 120L, "PAID");
        Map<String, String> customers = Map.of("ACME", "GOLD");
        assertEquals(Optional.of(new EnrichedOrder(order, "GOLD")),
                OrderTransforms.innerJoinCustomer(order, customers));
        assertTrue(OrderTransforms.innerJoinCustomer(order, Map.of()).isEmpty());
        assertEquals(Map.of("ACME", "GOLD"), customers);
    }

    @Test
    void groupingIsCorrectOrderIndependentAndDoesNotMutateInput() {
        List<Order> rows = new ArrayList<>(List.of(
                new Order("e1", "ACME", 100L, "PAID"),
                new Order("e2", "ACME", 250L, "PAID"),
                new Order("e3", "ACME", 900L, "PENDING"),
                new Order("e4", "BETA", 700L, "PAID"),
                new Order("e5", "ACME", 0L, "PAID")));
        List<Order> original = List.copyOf(rows);
        Map<String, Long> expected = Map.of("ACME", 350L, "BETA", 700L);

        Map<String, Long> actual = OrderTransforms.paidTotalByCustomer(rows);
        assertEquals(expected, actual);
        assertEquals(original, rows);
        assertThrows(UnsupportedOperationException.class,
                () -> actual.put("OTHER", 123L));

        Collections.reverse(rows);
        assertEquals(expected, OrderTransforms.paidTotalByCustomer(rows));
    }

    @Test
    void emptyInputAndOverflowAreExplicit() {
        assertEquals(Map.of(), OrderTransforms.paidTotalByCustomer(List.of()));
        assertThrows(ArithmeticException.class, () ->
                OrderTransforms.paidTotalByCustomer(List.of(
                        new Order("e1", "ACME", Long.MAX_VALUE, "PAID"),
                        new Order("e2", "ACME", 1L, "PAID"))));
    }
}
```

Test kiểm tra **kết quả quan sát được** theo hợp đồng thay vì dùng reflection vào phương thức private hoặc ép code phải gọi một hàm phụ theo thứ tự cố định. Ví dụ, `groupingIsCorrectOrderIndependentAndDoesNotMutateInput()` kiểm tra ba thuộc tính có ích: tổng đúng, input không bị sửa, và đổi thứ tự bản ghi không đổi map kết quả.

**Lưu ý về chống trùng:** Hàm `paidTotalByCustomer` cộng **mọi** bản ghi `PAID` được truyền vào. Nếu cùng `eventId` xuất hiện hai lần, hàm sẽ cộng hai lần. Đây không phải lỗi của unit test: nó phản ánh hợp đồng của hàm. Khi hệ thống yêu cầu idempotency, phải thêm một bước chống trùng có quy tắc xung đột rõ ràng, rồi kiểm thử bước ấy độc lập. Đừng viết assertion “tự bỏ qua trùng” khi code chưa thực hiện hành vi đó.

## 6. Chọn ca kiểm thử có khả năng tìm ra lỗi

Mỗi phép biến đổi tối thiểu cần kiểm tra **trường hợp điển hình, biên và bất hợp lệ**. Có thể dùng bảng đặc tả này làm nguồn viết test:

| Phép biến đổi | Input | Kết quả dự kiến / yêu cầu |
| --- | --- | --- |
| Chuẩn hóa ID | `" acme "` | `"ACME"` |
| Chuẩn hóa ID | `null`, `"  "` | Chuỗi rỗng theo hợp đồng ví dụ |
| Chuẩn hóa ID | `"a1"` và `"A1"` ở **event ID** | Giữ khác nhau; không dùng rule customer ID cho event ID |
| Parse tiền | `"0"`, `"0.00"`, `"12.3"` | `0`, `0`, `1230` cent |
| Parse tiền | `"1.999"`, `"1,00"`, `"1e3"` | Từ chối; không làm tròn âm thầm |
| Parse tiền | Vượt `Long.MAX_VALUE` cent | Từ chối/trả lỗi theo hợp đồng |
| Lọc đơn | `PAID, amount=1` | Chọn |
| Lọc đơn | `PAID, amount=0` hoặc `PENDING, amount=1` | Bỏ khỏi tập tổng hợp |
| Group/tổng | Nhiều bản ghi cho một khách hàng | Một khóa; tổng đúng theo cent |
| Group/tổng | Danh sách rỗng | Map rỗng, không `null` |
| Join | Có khóa trong `tierByCustomer` | Kết quả chứa giá trị đúng của bảng tra |
| Join | Không có khóa | `Optional.empty()` với inner join |

Một vài kỹ thuật tăng sức phát hiện lỗi:

- **Equivalence partitioning:** Chia dữ liệu theo các nhóm có hành vi giống nhau: hợp lệ / sai định dạng / vượt giới hạn; `PAID` / chưa thanh toán; có join / không join.
- **Boundary value analysis:** Kiểm tra `0`, `1`, giá trị lớn nhất cho phép, số thập phân đúng hai chữ số và sai ba chữ số; với cửa sổ thử thời điểm ngay trước, đúng tại và ngay sau biên.
- **Negative test:** Chủ động gửi `null`, chuỗi trắng, mã sai, số không phân tích được, overflow; xác nhận lỗi được xử lý theo hợp đồng, không chỉ dựa vào chương trình “không bị crash”.
- **Small independent oracle:** Với vài bản ghi, tính tổng kỳ vọng bằng tay hoặc bằng cách độc lập rất đơn giản. Không lấy output của chính hàm đang kiểm thử làm expected.
- **Có thông báo khi fail:** Đặt tên test theo hành vi như `normalizeRejectsInvalidRows...` và kèm input gây lỗi để người sửa dễ tái hiện.

Chỉ so sánh tổng cuối là chưa đủ. Ví dụ, hai khách hàng bị gán nhầm khóa có thể vẫn giữ nguyên tổng toàn hệ thống; do đó phải kiểm tra **kết quả theo từng khóa**, số nhóm, số bản ghi hợp lệ và những bất biến liên quan.

## 7. Kiểm thử tính chất, không chỉ ví dụ cố định

Khi các phép biến đổi trở nên phức tạp, kiểm thử một số **tính chất tổng quát** sẽ bắt lỗi mà vài dòng fixture không thấy được. Những tính chất sau áp dụng khi hợp đồng của hàm cho phép:

| Tính chất | Phát biểu dễ kiểm thử | Giới hạn |
| --- | --- | --- |
| Xác định | `f(x)` hai lần cho cùng kết quả | Không được ẩn dependency thời gian/DB/random |
| Không sửa input | Input sau khi gọi tương đương trước khi gọi | Đảm bảo không để lọt collection/DTO có thể thay đổi |
| Chuẩn hóa lặp lại | `normalizeKey(normalizeKey(x)) = normalizeKey(x)` | Chỉ cho phép nếu quy tắc chuẩn hóa thật sự idempotent |
| Lọc lặp lại | `filter(P, filter(P, xs)) = filter(P, xs)` | Predicate không có side effect và không phụ thuộc trạng thái |
| Tổng bất biến theo hoán vị | `aggregate(xs) = aggregate(permutation(xs))` | Phép tổng phải độc lập thứ tự; không áp dụng cho xử lý có thứ tự hoặc số thực không chính xác |
| Tổng theo phân mảnh | `sum(xs ++ ys) = add(sum(xs), sum(ys))` | Cùng khóa và quy tắc, không overflow; merge phải đúng |
| Rỗng là phần tử trung hòa | `sum([]) = 0`; `aggregate([]) = {}` | Bám sát hợp đồng từng phép toán |

Ví dụ kiểm tra tính chất mà không cần thư viện property-based:

```java
// Bổ sung vào OrderTransformsTest, nơi đã import List và assertEquals.
@Test
void totalCanBeComputedByMergingTwoPartitions() {
    List<OrderTransforms.Order> left = List.of(
            new OrderTransforms.Order("e1", "ACME", 100L, "PAID"));
    List<OrderTransforms.Order> right = List.of(
            new OrderTransforms.Order("e2", "ACME", 250L, "PAID"));

    long merged = Math.addExact(
            OrderTransforms.paidTotalByCustomer(left).get("ACME"),
            OrderTransforms.paidTotalByCustomer(right).get("ACME"));
    long fromWhole = OrderTransforms.paidTotalByCustomer(
            List.of(left.get(0), right.get(0))).get("ACME");

    assertEquals(merged, fromWhole);
}
```

Có thể mở rộng sang property-based testing với **jqwik** hoặc QuickTheories: sinh danh sách đơn hàng hợp lệ với seed tái tạo được, kiểm tra tổng không âm khi input không âm, phép cộng sau khi xáo trộn, tính idempotent của chuẩn hóa và kết quả khi phân vùng/ghép lại. Cần chọn bộ sinh phù hợp dữ liệu thật, đưa ra ví dụ nhỏ nhất khi fail (*shrinking*) và tránh phát biểu một tính chất không đúng với hợp đồng. Đặc biệt, phép cộng `double` có sai số và không kết hợp tuyệt đối; bài toán tiền nên dùng số nguyên theo cent hoặc `BigDecimal` theo quy tắc làm tròn đã thống nhất.

### 7.1. Metamorphic testing khi khó tính expected đầy đủ

Đối với dữ liệu nhiều khóa, thay đổi input theo cách đã biết tác động lên output:

- Thêm một đơn `PENDING` hợp lệ: tổng doanh thu `PAID` **không thay đổi**.
- Thêm đơn `PAID` 100 cent vào khách hàng `ACME`: tổng `ACME` **tăng đúng 100** nếu không overflow, nhóm khác giữ nguyên.
- Hoán vị đơn hàng khi tổng hợp theo khóa: map tổng **không đổi**.
- Thêm khách hàng không được tham chiếu vào bảng tra cứu: kết quả join hiện tại **không đổi**.
- Thay `"acme"` bằng `" ACME "` ở `customerId`: kết quả sau chuẩn hóa **không đổi** theo hợp đồng đã chọn.

Đây là cách tìm lỗi do chuẩn hóa sai, sai khóa group hoặc filter nhầm mà không phải viết hàng trăm bộ expected thủ công.

## 8. Dùng Stream API thế nào để mỗi bước vẫn có thể test độc lập?

Thay vì đặt toàn bộ logic vào một chuỗi lambda dài, hãy gọi những hàm có tên mô tả rõ mục đích:

```java
List<OrderTransforms.RawOrder> input = List.of(
        new OrderTransforms.RawOrder("e1", " acme ", "12.30", "paid"),
        new OrderTransforms.RawOrder("e2", "acme", "3.00", "PENDING"),
        new OrderTransforms.RawOrder("e3", "beta", "7.00", "PAID"));

List<OrderTransforms.Order> clean = input.stream()
        .map(OrderTransforms::normalize)
        .flatMap(Optional::stream)
        .toList();

Map<String, Long> totals = OrderTransforms.paidTotalByCustomer(clean);
// {ACME=1230, BETA=700}
```

Đoạn ví dụ dùng `Optional` của `java.util.Optional` và `Map` của `java.util.Map` (các import tương ứng cần có ở vị trí sử dụng). `.toList()` có từ Java 16. Mỗi hàm có thể được test qua input tường minh; sau đó thêm **một vài integration test** để xác nhận thứ tự kết nối các hàm đúng. Việc `.flatMap(Optional::stream)` loại hàng lỗi là hành vi có chủ đích trong ví dụ; trong pipeline thật, hãy thu thập lý do từ chối, số lượng đầu vào/đầu ra và xử lý vùng cách ly theo yêu cầu nghiệp vụ.

**Tách transformation khỏi orchestration:**

- `normalize`, `isPaidPositive`, `innerJoinCustomer`, `paidTotalByCustomer`: unit test bằng dữ liệu nằm trong bộ nhớ, không cần fake DB, không cần mock `Stream` hoặc `List`.
- Đọc/giải mã file, gọi DB, commit offset, cập nhật checkpoint, ghi sink: integration/contract test với dependency phù hợp. Các tác vụ này có side effect và không thể chứng minh đúng chỉ bằng unit test cho hàm thuần túy.
- Trong ứng dụng streaming, tách phép tính theo sự kiện khỏi việc giữ state và quản lý watermark; kiểm tra các phép tính riêng trước, sau đó test logic chuyển trạng thái và recovery của runtime.

## 9. Kiểm thử phép biến đổi có ngữ cảnh thời gian hoặc state

Không phải cứ có cửa sổ thời gian, join hoặc state là không thể tách phần thuần túy. Điều quan trọng là **truyền ngữ cảnh cần thiết qua đối số**, tránh đọc từ nguồn có thể thay đổi ở bên trong hàm.

### 9.1. Cửa sổ thời gian

Với cửa sổ cố định `[10:00, 10:05)` theo UTC, đặt một hàm nhận `eventTime` và mô tả cửa sổ, trả về `windowStart`. Bài unit test nên kiểm tra:

| `eventTime` UTC | Cửa sổ 5 phút kỳ vọng |
| --- | --- |
| `10:00:00.000` | `10:00` |
| `10:04:59.999` | `10:00` |
| `10:05:00.000` | `10:05` |
| `09:59:59.999` | `09:55` |

Thời gian đến muộn là tính chất của nguồn, watermark và chính sách vận hành; hàm đặt bản ghi vào cửa sổ chỉ biết **event time**. Muốn thử xử lý late event, có thể viết hàm thuần túy `isAcceptedLate(eventTime, watermark, allowedLateness)` và test tại biên, rồi kiểm tra việc cập nhật state/sink ở lớp cao hơn. Tránh gọi `Instant.now()` bên trong logic cần test; truyền `Instant` hoặc `Clock` cố định từ bên ngoài.

### 9.2. State được xem như dữ liệu đầu vào/đầu ra

Với một reducer, có thể định nghĩa:

```java
final class TotalReducer {
    record RunningTotal(long cents) {}

    static RunningTotal accumulate(RunningTotal oldState, long deltaCents) {
        return new RunningTotal(Math.addExact(oldState.cents(), deltaCents));
    }
}

// Ý tưởng unit test:
// accumulate(new RunningTotal(100), 250) == new RunningTotal(350)
// oldState vẫn là RunningTotal(100)
```

Hàm trên thuần túy vì nhận state cũ và trả **state mới**. Việc lưu state xuống RocksDB, Redis, checkpoint hay phân vùng theo khóa thuộc lớp orchestration. Cần test thêm khả năng restore, replay, sự kiện trùng, checkpoint và giao dịch của sink; unit test reducer không thay thế các kiểm thử ấy.

## 10. Những sai lầm thường gặp

| Dấu hiệu | Vì sao gây vấn đề | Cách sửa |
| --- | --- | --- |
| Test chạy qua file/DB thật để kiểm tra hàm normalize | Phụ thuộc I/O, khó khoanh vùng lỗi | Gọi `normalize(raw)` trực tiếp bằng fixture trong bộ nhớ |
| Hàm nhận `List` rồi `sort()` tại chỗ | Làm đổi input của caller | Copy ra danh sách mới hoặc dùng stream và trả kết quả mới |
| `map()` gọi HTTP hoặc đọc đồng hồ | Kết quả phụ thuộc bên ngoài | Truyền dữ liệu/thời gian cần thiết vào hàm; tách adapter |
| Test dùng output production làm expected | Lỗi ở implementation cũng có mặt ở oracle | Tính expected độc lập theo quy tắc nghiệp vụ |
| Test kiểm tra số lần `map()` được gọi thay vì output | Bám chi tiết triển khai, dễ vỡ khi refactor | Kiểm tra giá trị, cardinality, invariant và ngoại lệ có hợp đồng |
| Tiền dùng `double`, so sánh `==` | Sai số nhị phân; tổng có thể phụ thuộc thứ tự | `long` theo cent / `BigDecimal` và quy tắc làm tròn rõ ràng |
| `parallelStream()` dùng accumulator chung không đồng bộ | Race condition, kết quả thất thường | Dùng collector đúng quy tắc, tránh side effect; test thêm concurrency nếu cần |
| Chỉ test input bình thường | Không bắt được null, overflow, duplicate, empty, lỗi biên | Bổ sung lớp biên và ca dữ liệu hỏng |
| Mặc định mọi phép toán đều đổi thứ tự được | Join, top-N, sort, dedup chọn “bản đầu tiên” có thể phụ thuộc thứ tự | Mô tả thứ tự hoặc tie-breaker thành một phần hợp đồng |
| Test unit pass rồi kết luận pipeline exactly-once | Chưa kiểm tra source/state/sink, retry, checkpoint | Viết integration test và failure-injection test riêng |

Với phép join, cần đặc biệt kiểm tra cardinality: nếu một mã khách hàng khớp **nhiều** bản ghi ở phía tra cứu, inner join trong mô hình quan hệ có thể nhân số dòng. Dùng `Map` đã ngầm áp đặt một giá trị trên mỗi khóa; phải xác định điều kiện duy nhất và cách xử lý xung đột **trước** khi dựng map. Với phép deduplicate, cần công bố rõ giữ bản ghi đầu tiên/cuối cùng hay chọn theo version/eventTime; tính bất biến theo hoán vị không còn đúng nếu “đầu tiên” là quy tắc nghiệp vụ.

## 11. Bài tập tự luyện

**Bài 1 — Kiểm thử một phép chuẩn hóa.** Viết `canonicalSku(String)` theo hợp đồng: trim khoảng trắng, viết hoa bằng `Locale.ROOT`, từ chối chuỗi trống. Tạo test cho `" ab-12 "`, `null`, khoảng trắng, ký tự Unicode và idempotence. Nêu rõ sự khác nhau giữa *từ chối* và *trả chuỗi rỗng*.

**Bài 2 — Kiểm thử nhóm và tổng hợp.** Viết `totalByCustomer(List<Order>)` chỉ lấy đơn `PAID`; fixture có ít nhất hai khách hàng, bản ghi 0 cent, đơn `PENDING`, input rỗng và trường hợp overflow. Đổi thứ tự input để kiểm tra bất biến.

**Bài 3 — Kiểm thử inner join.** Viết hàm ghép đơn hàng với bảng khách hàng bất biến. Thử có khóa, không có khóa, bảng rỗng, `customerId` chưa chuẩn hóa và khóa có nhiều giá trị ở dữ liệu nguồn. Giải thích cách lưu lỗi khi dữ liệu khách hàng bị trùng.

**Bài 4 — Test phép biến đổi trong streaming.** Tách `assignWindow(eventTime, windowSize)` khỏi nơi đọc watermark. Dùng `Instant` cố định để test thời điểm đúng biên cửa sổ, trước biên 1 ms và sau biên 1 ms. Sau đó lập kế hoạch integration test cho checkpoint và sự kiện đến muộn.

## 12. Checklist hoàn thành

- [ ] Mỗi hàm transform có input/output, hợp đồng dữ liệu lỗi và quy tắc thứ tự rõ ràng.
- [ ] Hàm được kiểm thử trực tiếp, không phụ thuộc file/DB/network/đồng hồ thật.
- [ ] Unit test có expected độc lập, ít nhất một ca bình thường, rỗng, biên và bất hợp lệ thích hợp.
- [ ] Test bảo đảm hàm không sửa input, có tính xác định và các invariant phù hợp.
- [ ] Tổng hợp tiền tránh sai số, nêu rõ cách xử lý overflow, duplicate và khóa group.
- [ ] Join định nghĩa cardinality và hành vi khi thiếu khóa; window định nghĩa rõ event time, biên và timezone.
- [ ] Có test kết nối các bước của pipeline và test I/O/state/checkpoint/sink ở cấp tích hợp khi cần.

**Ghi nhớ:** Kiểm thử độc lập từng phép biến đổi thuần túy giúp phát hiện sai quy tắc dữ liệu nhanh và chính xác. Giá trị lớn nhất đến từ **hợp đồng rõ, input nhỏ, expected đáng tin cậy và các bất biến có ý nghĩa nghiệp vụ**; sau khi các hàm riêng lẻ được kiểm chứng, tiếp tục kiểm thử chúng hoạt động đúng với nhau trong pipeline thực tế.
