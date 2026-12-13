# Kiểm soát UUID, số ngẫu nhiên và dữ liệu sinh tự động

> **Phụ thuộc bên ngoài — `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`**  
> Một unit test Java cần có khả năng lặp lại: cùng input và cùng điều kiện phụ thuộc phải dẫn tới kết quả được dự đoán trước. Điều đó khó xảy ra nếu SUT tự gọi `UUID.randomUUID()`, `Math.random()`, `new Random()` hoặc lấy thời gian hiện tại để sinh ID, mã khuyến mại, số thứ tự hay dữ liệu request. Kết quả khác mỗi lần chạy không phải lỗi của Mockito; đó là dấu hiệu **nguồn sinh dữ liệu chưa được kiểm soát**. Bài này hướng dẫn đưa các nguồn bất định vào ranh giới phụ thuộc, dùng stub/fake hoặc `Clock.fixed` đúng chỗ, kiểm tra kết quả bằng assertion và dùng `ArgumentCaptor`/`verify` khi cần quan sát dữ liệu được gửi ra ngoài. Đồng thời phân biệt **tính xác định trong test** với **tính ngẫu nhiên, duy nhất và an toàn trong sản phẩm thật**.

## 1. Những phụ thuộc khó nhìn thấy

Đoạn code sau trông không gọi HTTP hay cơ sở dữ liệu:

```java
class OrderService {
    Order create(OrderRequest request) {
        UUID id = UUID.randomUUID();
        int discountPercent = (int) (Math.random() * 21);
        Instant createdAt = Instant.now();
        // Tính tiền, ghi đơn và phát sự kiện...
        return null; // Chỉ minh họa cấu trúc.
    }
}
```

Nhưng SUT phụ thuộc vào ba nguồn dữ liệu **ngoài kiểm soát của test**:

- `UUID.randomUUID()` tạo UUID mới, thường khác giữa các lần gọi.
- `Math.random()` sinh giá trị ngẫu nhiên giả không được test cấp trực tiếp.
- `Instant.now()` phụ thuộc đồng hồ hệ thống.

Nếu còn số hóa đơn theo sequence DB, giá trị `AUTO_INCREMENT`, mã transaction do gateway trả về hoặc timestamp do server đóng dấu, các giá trị đó cũng là **dữ liệu phát sinh từ phụ thuộc**. Chúng không nhất thiết ngẫu nhiên nhưng vẫn có thể khiến kỳ vọng trong test không ổn định.

**Triệu chứng thường gặp:**

1. Test cố so sánh với một UUID literal nhưng SUT mỗi lần tạo một UUID khác.
2. Test chạy xanh cục bộ, đôi khi đỏ trên CI vì mức giảm giá ngẫu nhiên thay đổi.
3. Test phải `Thread.sleep(...)` vì timestamp được sinh theo thời gian thực.
4. Test yêu cầu đúng trình tự gọi `Random.nextInt(...)` nhưng một refactor thêm một lần lấy số đã khiến toàn bộ test thất bại.
5. Test mock repository nhưng vẫn so sánh một mã đơn do database cấp như thể đó là một hằng số.

Vấn đề chính không phải “cần mock nhiều hơn”, mà là **xác định đúng điểm hệ thống nhận dữ liệu biến thiên**.

## 2. Phân biệt các loại dữ liệu tự sinh

| Nguồn dữ liệu | Đặc điểm | Cách kiểm soát thường phù hợp |
| --- | --- | --- |
| `UUID.randomUUID()` | UUID do JDK tạo; giá trị không dự đoán trước. | Inject `UuidSource` hoặc `Supplier<UUID>`, test trả UUID cố định. |
| `Random.nextInt(bound)` | Số giả ngẫu nhiên trong phạm vi; kết quả thay đổi theo state. | Inject `RandomGenerator`, stub `nextInt(bound)` hoặc fake có sequence. |
| `Math.random()` | Hàm tiện ích static, khó điều khiển bằng DI nếu gọi thẳng trong SUT. | Chuyển sang abstraction random có thể inject. |
| `Instant.now()` / `LocalDateTime.now()` | Thời gian phụ thuộc môi trường và timezone. | Inject `java.time.Clock`; dùng `Clock.fixed(...)`. |
| Sequence / auto-generated ID từ DB | Giá trị do cơ sở dữ liệu cấp. | Stub adapter trả ID xác định; dùng integration test để kiểm tra sequence thật. |
| ID do HTTP gateway trả về | Dữ liệu của hệ thống ngoài. | Mock gateway trả mã phản hồi có chủ đích. |
| Số thứ tự tăng trong bộ nhớ | Có state qua nhiều lần gọi. | Fake/counter test-isolated; assert tính tăng hoặc tính duy nhất. |
| Token xác thực/bảo mật | Cần entropy và tính chống đoán trong sản phẩm. | Inject cổng tạo token; test giá trị cố định, production dùng CSPRNG thích hợp. |

**Không phải dữ liệu sinh tự động nào cũng nên dùng UUID.** Số hóa đơn theo quy tắc kế toán, idempotency key, public identifier, khóa chính DB và token bí mật có các hợp đồng khác nhau. Chọn đúng kiểu nguồn dữ liệu trước khi chọn công cụ Mockito.

## 3. Nguyên tắc: SUT quyết định *khi nào cần ID*, nguồn sinh quyết định *ID nào*

Một thiết kế dễ kiểm thử tách hai trách nhiệm:

```java
interface UuidSource {
    UUID nextUuid();
}
```

SUT dùng abstraction:

```java
final class OrderService {
    private final UuidSource ids;

    OrderService(UuidSource ids) {
        this.ids = ids;
    }

    UUID newOrderId() {
        return ids.nextUuid();
    }
}
```

Production cung cấp implementation:

```java
final class RandomUuidSource implements UuidSource {
    @Override
    public UUID nextUuid() {
        return UUID.randomUUID();
    }
}
```

Trong test, dùng Mockito:

```java
UuidSource ids = mock(UuidSource.class);

UUID expected = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

when(ids.nextUuid()).thenReturn(expected);

OrderService sut = new OrderService(ids);

assertEquals(expected, sut.newOrderId());
```

Các static import `Mockito.mock`, `Mockito.when` và `Assertions.assertEquals` được giả định trong snippet. Mã trên là ví dụ tối giản về dependency injection; phần 7 sẽ có một SUT nghiệp vụ hoàn chỉnh, không chỉ kiểm tra một hàm chuyển tiếp.

### Vì sao không dùng `@Mock UUID`?

`UUID` là một **giá trị định danh**, không phải một cổng hạ tầng cần mock. Test nên dùng UUID thật nhưng cố định qua `UUID.fromString(...)` và chỉ mock **nguồn tạo UUID**. Cách này giữ các đặc tính `equals`/`hashCode` và phép truyền dữ liệu của UUID thật.

Không cần stub `UUID.toString()`, `equals(...)` hay các method của value object. Việc mock value object chỉ tăng độ phức tạp mà ít giá trị.

### Không phải lúc nào cũng cần interface mới

Nếu ứng dụng nhỏ, có thể inject hàm chuẩn Java:

```java
import java.util.UUID;
import java.util.function.Supplier;

final class OrderIdFactory {
    private final Supplier<UUID> source;

    OrderIdFactory(Supplier<UUID> source) {
        this.source = source;
    }

    UUID createId() {
        return source.get();
    }
}

// Production:
OrderIdFactory production =
        new OrderIdFactory(UUID::randomUUID);

// Test:
UUID fixed = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

OrderIdFactory sut = new OrderIdFactory(() -> fixed);
assertEquals(fixed, sut.createId());
```

`Supplier<UUID>` phù hợp nếu hợp đồng chỉ là “trả một UUID”. `UuidSource` có tên miền nghiệp vụ rõ hơn nếu cần quy tắc riêng, xử lý lỗi, telemetry hay thay đổi loại ID trong tương lai. Cả hai tốt hơn việc cho SUT gọi `UUID.randomUUID()` tại nhiều nơi mà test không điều khiển được.

## 4. UUID: xác định trong test không đồng nghĩa duy nhất ngoài đời

Một UUID version 4 được tạo bằng `UUID.randomUUID()` có không gian giá trị rất lớn và xác suất trùng cực thấp trong điều kiện sinh đúng. Nhưng **khả năng trùng thấp không phải bảo đảm tuyệt đối** và không thay thế unique constraint của cơ sở dữ liệu.

Với unit test, điều cần chứng minh thường là:

- SUT **dùng ID do nguồn trả về**, không tự biến đổi hoặc thay bằng ID khác.
- ID được gắn nhất quán vào entity, event và request gửi sang cổng ngoài.
- Với hai thao tác riêng, SUT có thể dùng **hai ID khác nhau** khi nguồn cấp hai ID khác.
- SUT xử lý hợp đồng thất bại (ví dụ nguồn trả `null`) theo chính sách đã định.

Điều **không nên** kiểm tra trong unit test nghiệp vụ:

```java
// Giòn và sai mục tiêu nếu SUT thực sự gọi UUID.randomUUID():
assertEquals(
        UUID.fromString("123e4567-e89b-42d3-a456-426614174000"),
        sut.createOrder(...).id());
```

SUT chưa được inject nguồn giả thì literal trên gần như chắc chắn không khớp. Nếu test chỉ cần ID hợp lệ, có thể assert `assertNotNull(id)` và các bất biến phù hợp; nếu cần đối chiếu chính xác ID truyền qua nhiều cổng, **inject UUID cố định**.

### So sánh UUID theo giá trị

```java
UUID first = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
UUID second = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");

assertEquals(first, second);
```

Hai instance UUID có nội dung giống nhau được so sánh theo giá trị. Không nên dùng `assertSame(...)` hoặc Mockito `same(...)` trừ khi hợp đồng thật sự yêu cầu đúng cùng reference (điều rất hiếm với UUID).

### UUID cố định trong test cần đúng định dạng

`UUID.fromString(...)` có thể ném `IllegalArgumentException` khi input không hợp lệ. Hãy dùng literal UUID hợp lệ và đặt thành hằng số có tên mô tả:

```java
static final UUID ORDER_ID = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
```

Không cần dùng ID thật của khách hàng hay đơn hàng sản phẩm; hằng số giả trong test vừa rõ ràng vừa không làm rò dữ liệu.

## 5. `RandomGenerator`: kiểm soát cả giá trị lẫn giới hạn

Java 17 có interface `java.util.random.RandomGenerator`. Một service chọn mức giảm 0 đến 20% có thể viết:

```java
import java.util.random.RandomGenerator;

final class DiscountPicker {
    private final RandomGenerator random;

    DiscountPicker(RandomGenerator random) {
        this.random = random;
    }

    int choosePercent() {
        return random.nextInt(21);
    }
}
```

`nextInt(21)` sử dụng **cận trên loại trừ**, nên tập giá trị hợp lệ là `0..20`. Đây là điểm dễ nhầm:

| Lời gọi | Miền kết quả mong đợi |
| --- | --- |
| `random.nextInt(1)` | Chỉ `0`. |
| `random.nextInt(6)` | `0..5`. |
| `random.nextInt(21)` | `0..20`. |
| `random.nextInt(10, 21)` | `10..20` với overload Java 17 tương ứng. |

Trong unit test:

```java
RandomGenerator random = mock(RandomGenerator.class);
when(random.nextInt(21)).thenReturn(10);

DiscountPicker sut = new DiscountPicker(random);

assertEquals(10, sut.choosePercent());
verify(random).nextInt(21);
```

Cách này làm rõ rằng SUT cần **đúng cận trên 21**. Nếu SUT vô tình đổi thành `nextInt(20)`, stub cho `nextInt(21)` sẽ không khớp; test có thể nhận giá trị mặc định `0` hoặc cảnh báo strict stubbing, khiến lỗi dễ phát hiện.

**Giá trị trả bởi Mockito không được generator thật xác thực hộ.** Ví dụ bạn vẫn có thể cấu hình `thenReturn(99)` cho `nextInt(21)`. Điều đó tạo một phản hồi **vi phạm hợp đồng của generator thật**. Có thể dùng nó để kiểm tra phòng vệ nếu SUT có chính sách chống phụ thuộc lỗi, nhưng không dùng giá trị vô lý trong test thành công.

### Primitive mặc định `0` là nguồn false positive

Với mock trả `int`, nếu quên stub:

```java
int percent = random.nextInt(21); // Mock có thể trả 0 mặc định.
```

Test chỉ kiểm tra `percent >= 0` có thể **pass dù không có stubbing**. Để phát hiện SUT sử dụng dữ liệu đúng như dự kiến, hãy đặt phản hồi **khác mặc định**, ví dụ `10`, và assert một kết quả nghiệp vụ phụ thuộc vào nó.

## 6. Có nên dùng `new Random(42)` trong test?

Một generator giả ngẫu nhiên có seed cố định có thể tạo **chuỗi tái lập**:

```java
import java.util.Random;

Random seeded = new Random(42L);

int first = seeded.nextInt(21);
int second = seeded.nextInt(21);
```

Ưu điểm:

- Không phải mock nếu muốn kiểm thử một thuật toán sử dụng nhiều lần rút số.
- Cùng loại implementation và seed có thể tạo lại chuỗi.
- Hữu ích cho bài toán mô phỏng hoặc kiểm thử thuộc tính khi cần phát lại dữ liệu.

Giới hạn:

1. **Kết quả gắn với thuật toán generator**, số lần gọi và **thứ tự gọi**. Một refactor thêm một lượt rút số có thể làm tất cả giá trị phía sau thay đổi.
2. Seed cố định **không phải bằng chứng tính đúng** của phương pháp sinh ngẫu nhiên hoặc phân phối xác suất.
3. Seed cố định chỉ giúp reproducibility trong bối cảnh generator/thuật toán được định nghĩa; đừng coi mọi implementation `RandomGenerator` có chung một sequence.
4. `java.util.Random` không phải lựa chọn phù hợp để tạo token bảo mật hoặc bí mật có tính chống đoán.

**Quy tắc chọn:** Nếu một test nghiệp vụ chỉ cần discount = 10%, dùng Mockito `when(random.nextInt(21)).thenReturn(10)` rõ hơn. Nếu đang kiểm thử thuật toán tiêu thụ một chuỗi ngẫu nhiên, inject một generator được seed hoặc fake sequence sẽ phù hợp hơn.

### Đừng mock static `Math.random()` theo mặc định

Cố chặn mọi lời gọi `Math.random()` hoặc `UUID.randomUUID()` bằng static mocking khiến test lệ thuộc vào cơ chế instrumentation và phạm vi chặn của Mockito. Với các lớp JDK và phương thức static thường dùng, static mocking còn có thể bị giới hạn hoặc gây hiệu ứng phụ với code thư viện chạy trong cùng thread.

Kỹ thuật ổn định hơn là **chuyển một lời gọi static vào adapter nhỏ rồi inject adapter**. Nếu hoàn toàn chưa thể sửa legacy, static/constructor mocking có thể là giải pháp chuyển tiếp có kiểm soát, nhưng không nên trở thành kiến trúc unit test mặc định.

## 7. Ví dụ hoàn chỉnh: đơn hàng có UUID, giảm giá ngẫu nhiên và timestamp cố định

Bài toán: khi tạo đơn, service phải:

1. Validate SKU, số lượng và đơn giá.
2. Lấy ID từ `UuidSource`.
3. Chọn phần trăm giảm giá trong `0..20` từ `RandomGenerator`.
4. Tính tiền bằng `BigDecimal`, làm tròn hai chữ số thập phân.
5. Lấy thời gian tạo từ `Clock`.
6. Lưu `GeneratedOrder`, sau đó phát `OrderCreated`.

Chúng ta dùng **SUT thật**, mock đúng hai nguồn sinh + hai cổng hiệu ứng và `Clock.fixed` cho thời gian. Code Java 17+ dưới đây là **một file test độc lập** với JUnit Jupiter và MockitoExtension:

```java
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.*;
import static org.mockito.Mockito.*;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import java.util.random.RandomGenerator;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Captor;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class GeneratedOrderServiceTest {

    static final UUID ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174000");

    static final UUID NEXT_ORDER_ID = UUID.fromString(
            "123e4567-e89b-42d3-a456-426614174001");

    static final Instant FIXED_TIME =
            Instant.parse("2026-03-18T10:15:30Z");

    record OrderRequest(
            String sku,
            int quantity,
            BigDecimal unitPrice) { }

    record GeneratedOrder(
            UUID id,
            String sku,
            int quantity,
            int discountPercent,
            BigDecimal total,
            Instant createdAt) { }

    record OrderCreated(UUID orderId, Instant timestamp) { }

    interface UuidSource {
        UUID nextUuid();
    }

    interface OrderRepository {
        void save(GeneratedOrder order);
    }

    interface EventPublisher {
        void publish(OrderCreated event);
    }

    static final class GeneratedOrderService {
        private final UuidSource uuids;
        private final RandomGenerator random;
        private final Clock clock;
        private final OrderRepository repository;
        private final EventPublisher publisher;

        GeneratedOrderService(
                UuidSource uuids,
                RandomGenerator random,
                Clock clock,
                OrderRepository repository,
                EventPublisher publisher) {
            this.uuids = uuids;
            this.random = random;
            this.clock = clock;
            this.repository = repository;
            this.publisher = publisher;
        }

        GeneratedOrder create(OrderRequest request) {
            if (request == null
                    || request.sku() == null
                    || request.sku().isBlank()
                    || request.quantity() <= 0
                    || request.unitPrice() == null
                    || request.unitPrice().signum() <= 0) {
                throw new IllegalArgumentException("invalid order");
            }

            UUID id = uuids.nextUuid();
            if (id == null) {
                throw new IllegalStateException(
                        "UUID source returned null");
            }

            // nextInt(bound) dùng cận trên LOẠI TRỪ.
            int discount = random.nextInt(21);
            if (discount < 0 || discount > 20) {
                throw new IllegalStateException(
                        "discount outside allowed range");
            }

            BigDecimal base = request.unitPrice().multiply(
                    BigDecimal.valueOf(request.quantity()));

            BigDecimal total = base
                    .multiply(BigDecimal.valueOf(100 - discount))
                    .divide(BigDecimal.valueOf(100),
                            2, RoundingMode.HALF_UP);

            Instant now = clock.instant();

            GeneratedOrder order = new GeneratedOrder(
                    id,
                    request.sku(),
                    request.quantity(),
                    discount,
                    total,
                    now);

            // Hợp đồng minh họa: persist trước khi phát event.
            repository.save(order);
            publisher.publish(new OrderCreated(id, now));

            return order;
        }
    }

    @Mock UuidSource uuids;
    @Mock RandomGenerator random;
    @Mock OrderRepository repository;
    @Mock EventPublisher publisher;

    @Captor ArgumentCaptor<GeneratedOrder> savedOrderCaptor;

    private GeneratedOrderService sut;

    @BeforeEach
    void setUp() {
        Clock fixedClock = Clock.fixed(
                FIXED_TIME, ZoneOffset.UTC);

        sut = new GeneratedOrderService(
                uuids, random, fixedClock, repository, publisher);
    }

    static OrderRequest validRequest() {
        return new OrderRequest(
                "BOOK", 2, new BigDecimal("125.00"));
    }

    @Test
    void dung_uuid_va_random_da_cap_de_tinh_tien_that() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(10);

        GeneratedOrder actual = sut.create(validRequest());

        // Kiểm tra kết quả công khai của SUT.
        assertAll("generated order",
                () -> assertEquals(ORDER_ID, actual.id()),
                () -> assertEquals("BOOK", actual.sku()),
                () -> assertEquals(2, actual.quantity()),
                () -> assertEquals(10, actual.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("225.00"), actual.total()),
                () -> assertEquals(FIXED_TIME, actual.createdAt())
        );

        // Kiểm chứng các hiệu ứng ngoài biên theo hợp đồng.
        InOrder sequence = inOrder(repository, publisher);
        sequence.verify(repository).save(
                savedOrderCaptor.capture());

        GeneratedOrder stored = savedOrderCaptor.getValue();
        assertEquals(actual, stored);

        sequence.verify(publisher).publish(
                new OrderCreated(ORDER_ID, FIXED_TIME));
    }

    @Test
    void giam_gia_bang_khong_giu_nguyen_tong_tien() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(0);

        GeneratedOrder result = sut.create(validRequest());

        assertAll("zero discount",
                () -> assertEquals(
                        0, result.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("250.00"), result.total())
        );

        verify(repository).save(result);
    }

    @Test
    void giam_gia_cao_nhat_hop_le_la_hai_muoi_phan_tram() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(20);

        GeneratedOrder result = sut.create(validRequest());

        assertAll("upper discount boundary",
                () -> assertEquals(
                        20, result.discountPercent()),
                () -> assertEquals(
                        new BigDecimal("200.00"), result.total())
        );

        // Kiểm tra bound là quan trọng với hợp đồng 0..20.
        verify(random).nextInt(21);
    }

    @Test
    void du_lieu_sai_khong_sinh_id_hay_tao_hieu_ung() {
        OrderRequest invalid = new OrderRequest(
                "BOOK", 0, new BigDecimal("125.00"));

        IllegalArgumentException error = assertThrowsExactly(
                IllegalArgumentException.class,
                () -> sut.create(invalid));

        assertEquals("invalid order", error.getMessage());

        verifyNoInteractions(
                uuids, random, repository, publisher);
    }

    @Test
    void nguon_uuid_tra_null_phai_dung_truoc_random() {
        when(uuids.nextUuid()).thenReturn(null);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertEquals(
                "UUID source returned null", error.getMessage());

        verify(uuids).nextUuid();
        verifyNoInteractions(random, repository, publisher);
    }

    @Test
    void nguon_random_tra_ngoai_mien_khong_duoc_luu() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        // Giả lập một collaborator lỗi, không phải RandomGenerator thật.
        when(random.nextInt(21)).thenReturn(99);

        IllegalStateException error = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertEquals(
                "discount outside allowed range",
                error.getMessage());

        verifyNoInteractions(repository, publisher);
    }

    @Test
    void luu_that_bai_thi_khong_duoc_phat_event_thanh_cong() {
        when(uuids.nextUuid()).thenReturn(ORDER_ID);
        when(random.nextInt(21)).thenReturn(10);

        IllegalStateException storageError =
                new IllegalStateException("storage unavailable");

        doThrow(storageError).when(repository)
                .save(any(GeneratedOrder.class));

        IllegalStateException actual = assertThrows(
                IllegalStateException.class,
                () -> sut.create(validRequest()));

        assertSame(storageError, actual);
        verify(repository).save(any(GeneratedOrder.class));
        verifyNoInteractions(publisher);
    }

    @Test
    void hai_yeu_cau_nhan_hai_uuid_tu_nguon() {
        when(uuids.nextUuid())
                .thenReturn(ORDER_ID, NEXT_ORDER_ID);
        when(random.nextInt(21)).thenReturn(10, 20);

        GeneratedOrder first = sut.create(validRequest());
        GeneratedOrder second = sut.create(validRequest());

        assertAll("two generated IDs",
                () -> assertEquals(ORDER_ID, first.id()),
                () -> assertEquals(NEXT_ORDER_ID, second.id()),
                () -> assertNotEquals(first.id(), second.id()),
                () -> assertEquals(
                        new BigDecimal("225.00"), first.total()),
                () -> assertEquals(
                        new BigDecimal("200.00"), second.total())
        );

        verify(repository, times(2))
                .save(any(GeneratedOrder.class));
        verify(publisher, times(2))
                .publish(any(OrderCreated.class));
    }
}
```

### Tại sao đây là kiểm thử nghiệp vụ, không phải kiểm thử Mockito?

- `GeneratedOrderService.create(...)` **chạy thật**: validation, phép nhân tiền, áp dụng phần trăm, làm tròn, gọi repository và phát event.
- Test không stub phương thức `create(...)` của SUT. Giá trị `225.00` là **kết quả phép tính thật**, phụ thuộc vào phản hồi giả `10%`.
- `UuidSource` và `RandomGenerator` chỉ cung cấp hai giá trị biến thiên. Stub của chúng làm môi trường **xác định**, không thay logic tính giá của SUT.
- `Clock.fixed` là cách dùng object thật của JDK để cung cấp thời gian cố định; không cần Mockito mock riêng cho mọi thứ.
- `ArgumentCaptor<GeneratedOrder>` lấy entity SUT gửi tới repository và so sánh với giá trị trả về.
- `InOrder` chỉ kiểm tra thứ tự **lưu trước khi phát event**, được xem như một hợp đồng trong ví dụ. Nếu sản phẩm dùng outbox và event bất đồng bộ, cần thay kiểm thử bằng hợp đồng mới.
- Các nhánh validation, UUID null và discount ngoài miền giúp bảo đảm **không ghi dữ liệu sai hoặc phát event thành công khi SUT đã thất bại**.

### Vì sao test hai UUID không chứng minh tính duy nhất tuyệt đối?

Mockito trả `ORDER_ID` rồi `NEXT_ORDER_ID` theo cấu hình; test chứng minh SUT **tiêu thụ và giữ lại hai giá trị do nguồn cấp**. Nó **không chứng minh** production generator sẽ không bao giờ trùng ID. Tính duy nhất ở mức lưu trữ thường cần unique constraint và chính sách xử lý collision phù hợp.

## 8. `ArgumentCaptor`: kiểm tra dữ liệu đã sinh được truyền đúng nơi

Nếu SUT tạo ID và gửi cả entity lẫn event, một verification quá rộng:

```java
verify(repository).save(any(GeneratedOrder.class));
verify(publisher).publish(any(OrderCreated.class));
```

chỉ chứng minh có lời gọi với object thuộc kiểu tương ứng. Nó **không chứng minh** ID trong entity và event nhất quán.

Có thể dùng expected object vì `record` hỗ trợ equality theo các thành phần:

```java
verify(repository).save(expectedOrder);
verify(publisher).publish(
        new OrderCreated(ORDER_ID, FIXED_TIME));
```

Hoặc dùng captor khi cần kiểm tra field riêng:

```java
ArgumentCaptor<GeneratedOrder> orderCaptor =
        ArgumentCaptor.forClass(GeneratedOrder.class);

ArgumentCaptor<OrderCreated> eventCaptor =
        ArgumentCaptor.forClass(OrderCreated.class);

verify(repository).save(orderCaptor.capture());
verify(publisher).publish(eventCaptor.capture());

GeneratedOrder order = orderCaptor.getValue();
OrderCreated event = eventCaptor.getValue();

assertAll("generated data consistency",
        () -> assertEquals(ORDER_ID, order.id()),
        () -> assertEquals(order.id(), event.orderId()),
        () -> assertEquals(
                order.createdAt(), event.timestamp())
);
```

Các kiểu `GeneratedOrder`, `OrderCreated` và giá trị `ORDER_ID`, `FIXED_TIME` thuộc ví dụ mục 7. Khi field là `UUID` hoặc `Instant` bất biến, giữ reference không gây vấn đề như capture một mảng mutable. Nếu DTO chứa collection/mảng mutable, captor **không tự tạo deep copy**; cần defensive copy hoặc snapshot nếu muốn kiểm tra trạng thái chính xác tại thời điểm gọi.

### Đừng verify mọi lời gọi sinh dữ liệu chỉ vì có thể

```java
verify(uuids).nextUuid();
verify(random).nextInt(21);
```

có thể hợp lý khi số lần sinh và bound thật sự là hợp đồng. Nhưng ở test tính tiền, assertion ID và tỷ lệ đã áp dụng thường có giá trị hơn việc khóa test vào số lần method tạo ID được gọi. Đừng thêm `verifyNoMoreInteractions(...)` trên mọi generator nếu một thay đổi hợp lệ có thể bổ sung việc sinh correlation ID hoặc metric.

## 9. Nhiều lần sinh giá trị: `thenReturn(a, b)` và `Answer`

Nếu SUT phải tạo hai ID:

```java
when(uuids.nextUuid())
        .thenReturn(ORDER_ID, NEXT_ORDER_ID);
```

Mockito trả ID thứ nhất ở lời gọi đầu, ID thứ hai ở lời gọi sau. **Sau khi dùng hết chuỗi**, stubbing nối tiếp dạng này thường tiếp tục trả giá trị cuối cùng ở các invocation tiếp theo. Vì vậy nó phù hợp cho kịch bản có **số lần gọi đã biết**, nhưng có thể làm test khó phát hiện một lời gọi thứ ba không mong muốn.

Khi muốn một fake sequence **fail-fast** nếu SUT xin quá nhiều ID:

```java
Deque<UUID> ids = new ArrayDeque<>(
        List.of(ORDER_ID, NEXT_ORDER_ID));

when(uuids.nextUuid()).thenAnswer(invocation -> {
    if (ids.isEmpty()) {
        throw new AssertionError(
                "Unexpected extra UUID generation");
    }
    return ids.removeFirst();
});
```

Đoạn trên cần `java.util.Deque`, `java.util.ArrayDeque` và `java.util.List`. Nó là ví dụ của `Answer` nhỏ, có mục tiêu rõ. Không nên đặt logic nghiệp vụ như tính tổng tiền, quyết định trạng thái đơn hàng hoặc xác định eligibility khuyến mại vào `Answer` chỉ để bắt chước SUT.

### Với nhiều loại ID, dùng cổng có tên hoặc factory thích hợp

Nếu ứng dụng tạo cả `orderId`, `requestId` và `paymentId`, dùng một nguồn generic nhưng test phụ thuộc vào thứ tự “gọi 1 order, gọi 2 payment” có thể giòn. Cân nhắc API tường minh:

```java
interface BusinessIds {
    UUID newOrderId();
    UUID newCorrelationId();
}
```

Test:

```java
when(ids.newOrderId()).thenReturn(ORDER_ID);
when(ids.newCorrelationId()).thenReturn(CORRELATION_ID);
```

`CORRELATION_ID` là hằng UUID hợp lệ khác trong test liên quan. Khi quan hệ giữa ID có ý nghĩa nghiệp vụ, method có tên làm test đọc dễ hơn và ít phụ thuộc vào số lần gọi `nextUuid()` chung.

## 10. Đồng hồ và dữ liệu sinh theo thời điểm

Dù tiêu đề tập trung UUID và số ngẫu nhiên, một **timestamp tự động** thường cùng xuất hiện trong entity hoặc event. Đừng thay thời gian thực bằng `sleep` rồi assert “gần đúng” nếu có thể inject `Clock`.

### Sử dụng `Clock.fixed`

```java
Clock clock = Clock.fixed(
        Instant.parse("2026-03-18T10:15:30Z"),
        ZoneOffset.UTC);

Instant first = clock.instant();
Instant second = clock.instant();

assertEquals(first, second);
```

Trong production:

```java
Clock productionClock = Clock.systemUTC();
```

Tính chất quan trọng:

- Test không phụ thuộc thời điểm máy CI chạy.
- Không cần trì hoãn để đợi đồng hồ chuyển sang giây khác.
- Có thể kiểm tra thời hạn, TTL, trạng thái `expired` bằng các thời điểm cố định khác nhau.
- Có thể giữ cách xử lý timezone rõ ràng, đặc biệt khi chuyển giữa `Instant` và `LocalDate`.

**Không dùng `Clock.fixed` để kết luận việc scheduler sẽ tự kích hoạt ở thời gian đó.** `Clock` chỉ cung cấp nguồn thời gian cho code sử dụng nó; scheduler thật cần kiểm tra riêng nếu là một phần của hệ thống.

### Nếu cần thời gian tiến lên từng bước

Có thể cung cấp một `Clock` do test điều khiển hoặc fake đơn giản, nhưng cần giữ ngữ nghĩa nhất quán. Với phần lớn unit test, **tạo lại SUT với một `Clock.fixed(...)` khác** cho từng kịch bản thường đơn giản hơn việc viết mock cho mọi method của `Clock`.

### Không để timezone mặc định của máy quyết định kết quả

Nếu hợp đồng là lưu `Instant` UTC, dùng `Instant` và `Clock.systemUTC()` hoặc `Clock.fixed(..., ZoneOffset.UTC)`. Nếu hợp đồng là ngày địa phương, định nghĩa rõ `ZoneId` và dùng `LocalDate.now(clock)`; không để timezone của máy developer và máy CI khác nhau làm test thất bại.

## 11. Kiểm tra đúng miền ngẫu nhiên mà không test phân phối một cách giòn

Có hai loại câu hỏi khác nhau:

**Câu hỏi A — Logic nghiệp vụ dùng giá trị đã chọn đúng không?**

Đây là mục tiêu của bài: stub `0`, `10`, `20` và assert tổng tiền. Test này có tính xác định.

**Câu hỏi B — Generator thực có phân phối ngẫu nhiên phù hợp không?**

Đây là vấn đề của implementation/thuật toán, không nên dùng một unit test nghiệp vụ đơn lẻ để “chứng minh” bằng việc đếm vài lượt rút số.

Ví dụ anti-pattern:

```java
RandomGenerator random = new Random();

// Giòn nếu mong một tỷ lệ chính xác trong vài lần chạy:
assertEquals(10, random.nextInt(21));
```

Không có lý do để lần rút số thực trả đúng `10`. Ngay cả assertion “trong 100 lần phải có ít nhất một lần ra 20” cũng có nguy cơ thất bại do xác suất, tạo test flaky.

Nếu cần đánh giá phân phối, dùng quy trình kiểm định thống kê phù hợp với ngưỡng có căn cứ, seed tái lập, và không nhập kết luận thống kê vào một test nghiệp vụ đơn giản. Với unit test tính tiền, hãy **kiểm tra các giá trị biên 0 và 20 một cách xác định**.

### Kiểm thử bất biến thay vì trúng một mẫu ngẫu nhiên

Một thuật toán dùng generator thực có thể được kiểm tra bất biến `0 <= percent && percent <= 20` trong nhiều lượt, nhưng test đó không kiểm chứng việc tính tiền cho đúng từng mức cụ thể. Hai loại test **bổ sung cho nhau**, không thay thế nhau.

## 12. Dữ liệu sinh tự động từ database hoặc gateway

Không phải ID nào cũng do `UUID.randomUUID()` trong Java tạo. Ví dụ repository có thể trả entity đã được DB gán khóa:

```java
interface OrderRepository {
    SavedOrder insert(NewOrder order);
}

record NewOrder(String sku, int quantity) { }

record SavedOrder(long id, String sku, int quantity) { }
```

SUT cần truyền ID vào event sau khi lưu:

```java
SavedOrder saved = repository.insert(
        new NewOrder("BOOK", 2));

events.publish(new OrderCreated(saved.id()));
```

Trong unit test, **stub repository trả một ID có chủ đích**:

```java
when(repository.insert(
        new NewOrder("BOOK", 2)))
        .thenReturn(new SavedOrder(501L, "BOOK", 2));
```

Và verify event mang `501L`. Các kiểu event trong snippet này là ví dụ riêng, không phải `OrderCreated(UUID, Instant)` của mục 7.

Không nên tự set kỳ vọng một sequence database chính xác trong unit test code nghiệp vụ; đó là trách nhiệm của adapter/DB. Nếu phải kiểm tra migration, unique index hay sequence tăng đúng, dùng integration test với DB thật hoặc môi trường phù hợp.

### Gateway trả mã giao dịch

```java
interface PaymentGateway {
    ChargeResult charge(ChargeRequest request);
}

record ChargeResult(String paymentId, boolean accepted) { }
```

Test có thể stub `paymentId` bằng chuỗi cố định `"PAY-501"`, rồi kiểm tra SUT giữ và truyền mã đó chính xác. Đừng cố mock trình sinh ID **nội bộ của gateway** mà test không sở hữu; cổng gateway là ranh giới phù hợp.

### Test fake có state

Nếu một repository test cần sinh số thứ tự tăng dần, fake có thể dùng bộ đếm nội bộ:

```java
final class InMemoryOrderNumberSource {
    private long next = 501L;

    long nextNumber() {
        return next++;
    }
}
```

Đây là fake đơn giản, **không có độ bền, transaction hoặc cơ chế đồng bộ đa luồng**. Tạo fake mới theo từng test để tránh thứ tự test ảnh hưởng kết quả. Đừng suy ra rằng hành vi tăng số trong bộ nhớ tương đương sequence database thật khi có rollback hoặc concurrent requests.

## 13. UUID trùng, trả null và chính sách retry

Với generator bên ngoài, SUT nên có hợp đồng rõ nếu nguồn trả giá trị không dùng được. Trong ví dụ đầy đủ, nguồn trả `null` dẫn tới:

```java
throw new IllegalStateException("UUID source returned null");
```

Test chứng minh **không lưu entity và không phát event** khi chưa có ID. Đây là một chính sách hợp lý cho service tạo đơn; những ứng dụng khác có thể retry, tạo ID dự phòng hoặc trả lỗi cấu hình.

### Nếu yêu cầu xử lý collision

Một cách tiếp cận là thử ID mới khi repository báo ID đã tồn tại:

```java
interface UuidSource {
    UUID nextUuid();
}

interface IdRegistry {
    boolean exists(UUID id);
}

final class UniqueIdAllocator {
    private final UuidSource source;
    private final IdRegistry registry;

    UniqueIdAllocator(UuidSource source, IdRegistry registry) {
        this.source = source;
        this.registry = registry;
    }

    UUID allocate() {
        for (int attempt = 0; attempt < 3; attempt++) {
            UUID candidate = source.nextUuid();

            if (candidate != null && !registry.exists(candidate)) {
                return candidate;
            }
        }
        throw new IllegalStateException("no available ID");
    }
}
```

Test với Mockito:

```java
UUID duplicate = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174000");
UUID available = UUID.fromString(
        "123e4567-e89b-42d3-a456-426614174001");

UuidSource ids = mock(UuidSource.class);
IdRegistry registry = mock(IdRegistry.class);

when(ids.nextUuid()).thenReturn(duplicate, available);
when(registry.exists(duplicate)).thenReturn(true);
when(registry.exists(available)).thenReturn(false);

UniqueIdAllocator sut = new UniqueIdAllocator(ids, registry);

assertEquals(available, sut.allocate());

verify(ids, times(2)).nextUuid();
verify(registry).exists(duplicate);
verify(registry).exists(available);
```

**Quan trọng:** kiểm tra `exists` rồi mới insert có thể bị **race condition** nếu nhiều luồng cùng tạo ID. Đây chỉ là ví dụ về **logic retry đã được test**, không phải cơ chế bảo đảm tính duy nhất cho hệ thống phân tán. Trong production, dùng unique constraint/insert atomically và xử lý vi phạm uniqueness hoặc giao thức cấp ID phù hợp. Test integration cần bảo vệ chính sách đó.

### Đừng giả định UUID v4 là một counter

Hai UUID liên tiếp không mang nghĩa thời gian hoặc thứ tự tăng dần. Không assert ID thứ hai phải “lớn hơn” ID thứ nhất. Nếu nghiệp vụ cần tính đơn điệu, hãy dùng loại ID/generator được thiết kế cho yêu cầu đó, không ép `UUID.randomUUID()` tuân theo.

## 14. Idempotency key khác ID nội bộ

Một request thanh toán có thể bị gửi lại sau timeout. Nếu mỗi lần retry tạo idempotency key hoàn toàn mới:

```java
// Nguy cơ: mỗi retry có key mới nên gateway có thể coi là yêu cầu khác.
String key = UUID.randomUUID().toString();
gateway.charge(key, request);
```

thì cùng một hành động nghiệp vụ có thể bị xử lý nhiều lần, tùy hợp đồng gateway.

**Hợp đồng đúng** thường là:

- Tạo một key ổn định cho **một ý định nghiệp vụ**.
- Dùng **lại key đó** khi retry cùng ý định.
- Tạo key mới khi đó là một **giao dịch nghiệp vụ khác**.

Ví dụ API:

```java
interface PaymentGateway {
    ChargeResult charge(
            String idempotencyKey, ChargeRequest request);
}
```

Test không cần gọi random thật. Cho `UuidSource` trả key cố định rồi mô phỏng lần gửi đầu thất bại do timeout:

```java
String stableKey = ORDER_ID.toString();

when(ids.nextUuid()).thenReturn(ORDER_ID);

// Gợi ý kịch bản cần SUT hỗ trợ retry:
// verify(gateway, times(2)).charge(eq(stableKey), any());
```

Đây là **khung yêu cầu**, không phải unit test hoàn chỉnh: để chứng minh key được tái sử dụng, SUT phải có logic retry với cùng key và test cần tạo phản hồi timeout/thành công theo hợp đồng. Không nên đưa một verification không có code Act vào test rồi coi đó là bằng chứng.

Idempotency cũng cần được gateway và storage đảm bảo ở tầng tích hợp. Chỉ sinh một UUID cố định trong test **không tự làm API có tính idempotent**.

## 15. Token bí mật và mã OTP: ranh giới bảo mật

Không phải nguồn random nào cũng có yêu cầu như nhau.

| Mục đích | Chọn nguồn production | Hướng test |
| --- | --- | --- |
| Chọn một nhánh demo hoặc mức giảm giá | `RandomGenerator`/nguồn phù hợp. | Stub mức cụ thể và các biên. |
| Tạo UUID đơn hàng thông thường | `UUID.randomUUID()` nếu phù hợp hợp đồng định danh. | Inject `UuidSource`, trả UUID cố định. |
| Tạo session token, reset token hoặc khóa bí mật | Nguồn CSPRNG như `SecureRandom` và thiết kế token an toàn phù hợp. | Inject cổng tạo token; test giá trị giả, không dùng RNG seeded cho production. |
| Tạo OTP | CSPRNG, policy độ dài/range, expiry, rate limit, bảo vệ storage. | Kiểm thử định dạng, expiry và workflow bằng source/Clock kiểm soát. |

**Không chuyển `new Random(42)` từ test sang production** để tạo token. Seed dễ đoán làm kết quả có thể bị dự đoán. Test vẫn có thể cấp một token cố định qua dependency để kiểm tra SUT lưu hash, phát thông báo hoặc từ chối token hết hạn theo đúng yêu cầu; tính không thể đoán phải được bảo đảm ở implementation production và qua đánh giá bảo mật chuyên biệt.

### Không log trực tiếp bí mật trong test

Nếu hệ thống sinh token nhạy cảm, tránh đưa token thực vào log/assertion failure chứa PII hoặc dữ liệu sản phẩm. Trong test có thể dùng một chuỗi giả rõ ràng, chẳng hạn `"test-token-value"`, nhưng đừng dùng dữ liệu credential thật. Bảo đảm test log chỉ chứa fixture giả.

## 16. Một số anti-pattern và cách sửa

| Anti-pattern | Vì sao nguy hiểm | Giải pháp |
| --- | --- | --- |
| SUT trực tiếp gọi `UUID.randomUUID()` và test assert UUID literal. | Không thể dự đoán giá trị. | Inject `UuidSource`/`Supplier<UUID>`. |
| SUT gọi `Math.random()` nhiều nơi. | Khó kiểm soát nhánh, dễ flaky. | Dùng `RandomGenerator`/abstraction inject. |
| Stub `random.nextInt(21)` nhưng chỉ assert `discount >= 0`. | Giá trị mặc định `0` cũng có thể pass. | Stub giá trị khác 0 và assert kết quả tính toán. |
| Dùng `new Random(42)` rồi assert mọi giá trị ở vị trí cố định trong test nghiệp vụ. | Thứ tự tiêu thụ random trở thành chi tiết implementation. | Stub giá trị mục tiêu, hoặc fake sequence khi thực sự cần. |
| Dùng `Thread.sleep` để đợi timestamp khác. | Chậm và phụ thuộc scheduling/CI. | Inject `Clock.fixed` hoặc clock điều khiển. |
| Dùng `any(UUID.class)` cho mọi verification. | Không biết entity/event có cùng ID hay không. | Verify UUID cố định hoặc captor + assert nhất quán. |
| Mockito mock `UUID` rồi stub `toString`. | Mock value object không cần thiết. | Dùng UUID thật, kiểm soát nguồn. |
| Chỉ verify `repository.save(any())`. | Không kiểm tra dữ liệu SUT sinh. | Captor/`eq` trên entity cụ thể. |
| Dùng mock static `UUID.randomUUID` trong mọi test. | Phụ thuộc instrumentation, phạm vi chặn. | Tách adapter/source để inject. |
| Seed RNG thông thường cho mã bảo mật. | Có thể dự đoán token. | CSPRNG ở production, deterministic source ở test. |
| Dùng `verify(times(1))` làm bằng chứng UUID không trùng trong hệ thống. | Chỉ quan sát một lời gọi test. | Unique constraint và chính sách collision/retry. |
| Tạo fake sequence chia sẻ giữa nhiều test. | State bị tiêu thụ theo thứ tự chạy. | Mỗi test có fake riêng hoặc mock lifecycle tách biệt. |
| Dùng cùng UUID trong mọi thao tác mà vẫn assert uniqueness. | Test không phản ánh yêu cầu khác ID. | Cấp các UUID khác nhau theo từng ý định cần kiểm tra. |
| Phát event trước khi kiểm tra lưu thành công. | Có thể phát sự kiện thành công sai. | Test nhánh lưu lỗi và verify event không xảy ra; cân nhắc outbox. |

## 17. Tổ chức test với MockitoExtension và strict stubbing

Một test khó bảo trì thường stub sẵn mọi thứ:

```java
@BeforeEach
void setUp() {
    when(uuids.nextUuid()).thenReturn(ORDER_ID);
    when(random.nextInt(21)).thenReturn(10);
    // Và nhiều stub cho mọi trường hợp...
}
```

Nhưng test validation không được gọi generator. Với `MockitoExtension` ở chế độ strict stubbing, các stub không được dùng có thể gây `UnnecessaryStubbingException`. Nên:

1. Để `@BeforeEach` tạo **SUT thật** và clock test.
2. Đặt stubbing của generator trong **test thực sự cần sinh ID/random**.
3. Đặt test validation không có stubbing và dùng `verifyNoInteractions(...)`.
4. Chọn `when(...).thenReturn(...)` cho method trả giá trị; `doThrow(...)` cho method `void` cần mô phỏng lỗi.
5. Nếu có nhiều lần gọi, chỉ dùng `thenReturn(a, b)` khi số lần gọi là một phần kịch bản.
6. Không bật `lenient()` hoặc `reset(...)` đại trà để che các stubbing không phù hợp.

### Mismatch ở `nextInt(bound)` có thể là bug thật

```java
when(random.nextInt(21)).thenReturn(10);
```

Nếu SUT đổi nhầm thành `nextInt(20)`, test có thể nhận cảnh báo mismatch theo cơ chế strictness, hoặc nhận phản hồi mock mặc định nếu mismatch không bị chặn trong bố cục test cụ thể. Dù thế nào, assertion **discount = 10** và **total = 225.00** bảo vệ hành vi trực tiếp. Nếu bound chính xác thuộc hợp đồng, thêm:

```java
verify(random).nextInt(21);
```

Nhưng tránh kiểm tra mọi helper khác nếu chúng không ảnh hưởng đầu ra hoặc an toàn nghiệp vụ.

## 18. Khi nào dùng mock, fake hay dữ liệu thật cố định?

```mermaid
flowchart TD
    A[SUT cần dữ liệu tự sinh] --> B{Loại nguồn?}
    B -->|UUID / ID| C[Inject UuidSource hoặc Supplier]
    B -->|Số ngẫu nhiên| D[Inject RandomGenerator]
    B -->|Timestamp| E[Inject Clock]
    B -->|ID của DB/gateway| F[Mock adapter trả kết quả]
    C --> G{Cần một hay nhiều kết quả?}
    D --> G
    G -->|Một giá trị cố định| H[Mockito thenReturn]
    G -->|Chuỗi có số lần biết trước| I[thenReturn a,b / fake sequence]
    G -->|State nhiều bước| J[Fake riêng với hợp đồng rõ]
    E --> K[Clock.fixed / clock điều khiển]
    F --> L[Stub ID phản hồi rồi assert truyền tiếp]
    H --> M[Gọi SUT thật, assert kết quả]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[Verify hiệu ứng quan trọng, tránh chi tiết nội bộ]
```

| Tình huống | Lựa chọn thường tốt nhất |
| --- | --- |
| Test service tính giá theo discount 10%. | `when(random.nextInt(21)).thenReturn(10)`. |
| Test ID được giữ nhất quán giữa entity và event. | `when(ids.nextUuid()).thenReturn(fixedUuid)`; assert/captor. |
| Test hai lần tạo đơn phải có hai ID do source cấp. | `thenReturn(id1, id2)` hoặc fake sequence. |
| Test token hết hạn tại thời điểm xác định. | `Clock.fixed(...)` và token source giả. |
| Test một thuật toán mô phỏng dùng nhiều random draw. | Generator được seed hoặc fake sequence, tùy hợp đồng. |
| Test database cấp khóa chính. | Stub repository trả entity có ID cố định. |
| Test unique constraint/race condition khi lưu. | Integration test với database phù hợp. |
| Test sức mạnh entropy của token. | Đánh giá thuật toán/nguồn CSPRNG riêng; không dùng một vài giá trị Mockito làm bằng chứng. |

## 19. Checklist trước khi hoàn tất unit test

1. **Liệt kê mọi nguồn bất định** trên đường đi SUT: UUID, random, clock, sequence, HTTP response.
2. **Không mock SUT.** Tạo SUT thật và inject nguồn dữ liệu cùng các cổng phụ thuộc.
3. **Tách nguồn tạo dữ liệu thành cổng nhỏ** nếu SUT đang tự gọi static helper.
4. **Dùng giá trị fixture cố định hợp lệ** cho ID, tỷ lệ và thời gian.
5. **Đặt matcher đúng chữ ký**: `nextInt(21)` cần đúng bound; `anyInt()` không thay cho mọi số lượng/overload.
6. **Stub từng nhánh cục bộ**, không đặt stubbing thừa trong `@BeforeEach`.
7. **Kiểm tra các giá trị biên** của miền ngẫu nhiên, ví dụ `0` và `20`.
8. **Assert kết quả nghiệp vụ**, không chỉ verify đã gọi generator.
9. **Kiểm tra sự nhất quán giữa dữ liệu trả về, entity lưu và event**, dùng captor/expected value phù hợp.
10. **Chặn hiệu ứng khi dữ liệu không hợp lệ**, ví dụ ID null, random ngoài miền, input sai.
11. **Dùng `Clock.fixed` khi timestamp ảnh hưởng kết quả**, không dựa vào thời gian thực hoặc `sleep`.
12. **Nếu có nhiều lần sinh ID**, phân biệt cần nhiều ID hay cần một idempotency key ổn định.
13. **Không dùng mock/captor làm bằng chứng tính duy nhất xuyên hệ thống**; có unique constraint và test tầng DB.
14. **Không đánh tráo random thông thường với CSPRNG** khi tạo token bảo mật.
15. **Kiểm tra môi trường và vòng đời test**, tránh fake state chia sẻ, mock static rò phạm vi hoặc strictness bị vô hiệu hóa.
16. **Đặt verification ở ranh giới nghiệp vụ**, tránh khóa thuật toán vào số lần gọi generator không quan trọng.

## 20. Câu hỏi tự kiểm tra

**1. Vì sao unit test so sánh một UUID cụ thể với `UUID.randomUUID()` thường thất bại?**  
Vì SUT tự sinh giá trị khó dự đoán. Hãy inject nguồn UUID và stub trả một UUID cố định, hoặc chỉ assert bất biến hợp đồng nếu không cần đối chiếu ID cụ thể.

**2. Có nên tạo `@Mock UUID` để kiểm soát ID không?**  
Không cần trong hầu hết trường hợp. Dùng UUID thật nhưng cố định và mock **nguồn sinh ID**. UUID là value object.

**3. `random.nextInt(21)` trả miền giá trị nào?**  
Từ `0` đến `20`, vì cận trên loại trừ. Test cần kiểm tra giá trị biên theo miền này.

**4. Vì sao test chỉ assert discount không âm có thể pass dù quên stub `nextInt`?**  
Mock method trả `int` có thể trả `0` mặc định; `0` là giá trị không âm. Nên stub `10` và assert số tiền được tính thật.

**5. `new Random(42L)` có luôn tốt hơn Mockito `thenReturn(10)` không?**  
Không. Seed cố định hữu ích khi cần tái lập một chuỗi, nhưng test nghiệp vụ một giá trị thường dễ hiểu hơn với `thenReturn(10)` và ít phụ thuộc thứ tự tiêu thụ random.

**6. `Clock.fixed(...)` giúp gì?**  
Làm thời gian SUT quan sát được trở nên xác định. Test không cần chờ hoặc phụ thuộc timezone/CI khi kiểm tra `Instant`.

**7. Vì sao cần kiểm tra ID trong entity và event bằng nhau?**  
Vì một lỗi có thể khiến SUT gắn hai ID khác nhau cho cùng đơn. Dùng UUID đã stub, expected object hoặc `ArgumentCaptor` để đối chiếu.

**8. `verify(repository).save(any())` có chứng minh tổng tiền và UUID đúng không?**  
Không. Nó chỉ chứng minh có lời gọi khớp matcher. Cần assert giá trị trả về và/hoặc capture object gửi tới repository.

**9. Nếu Mockito trả hai UUID bằng `thenReturn(id1, id2)`, test có chứng minh production không bao giờ trùng ID không?**  
Không. Nó chỉ chứng minh SUT dùng đúng hai giá trị được cấp trong test. Tính duy nhất cần nguồn ID phù hợp, unique constraint và xử lý collision.

**10. Có thể dùng `Math.random()` để tạo reset token bảo mật không?**  
Không nên. Token nhạy cảm cần nguồn ngẫu nhiên mật mã phù hợp như `SecureRandom`; test vẫn có thể inject token giả để kiểm tra workflow.

**11. Có nên dùng một idempotency key mới cho mỗi lần retry cùng giao dịch không?**  
Thông thường không. Nếu hợp đồng gateway dựa vào idempotency key, retry của cùng ý định nghiệp vụ cần dùng lại key ổn định; test phải kiểm tra điều đó.

**12. Test validation có cần stub UUID và random không?**  
Không, nếu validation phải dừng trước khi gọi các nguồn đó. Nên assert exception và `verifyNoInteractions(...)` cho những cổng bị cấm.

**13. Vì sao `UUID.fromString(...)` trong test tốt hơn một chuỗi ID tùy tiện?**  
Nó tạo đối tượng `UUID` thật, đúng kiểu và có equality theo giá trị. Literal phải đúng định dạng để tránh lỗi fixture.

**14. Nếu SUT dùng `random.nextInt(20)` thay vì `nextInt(21)`, test nên làm gì?**  
Giữ stub/verification đủ cụ thể và assertion kết quả để phát hiện bound sai. Không đổi matcher thành `anyInt()` chỉ để test xanh nếu 0..20 là hợp đồng.

**15. Fake sinh số thứ tự bằng bộ đếm trong RAM có thay thế được sequence database thật không?**  
Không hoàn toàn. Nó phù hợp kiểm tra điều phối trong unit test, nhưng không mô phỏng durability, transaction hoặc tranh chấp đồng thời của DB.

**16. Nếu nguồn sinh dữ liệu trả `null` hoặc giá trị ngoài miền, cần kiểm tra gì?**  
Theo hợp đồng đã chọn, assert SUT ném lỗi hoặc chuyển trạng thái phù hợp, và bảo đảm **không lưu dữ liệu sai hay phát sự kiện thành công**.

**Kết luận:** UUID, random và dữ liệu phát sinh tự động là những **phụ thuộc bên ngoài theo nghĩa tính xác định của kiểm thử**, dù không nhất thiết là HTTP hay database. Cách bền vững nhất là đưa chúng qua **nguồn có thể inject** (`UuidSource`/`Supplier<UUID>`, `RandomGenerator`, `Clock` hoặc adapter dữ liệu), stub/fake chỉ những phản hồi cần thiết, để **SUT thật** thực hiện tính toán và assert kết quả/hiệu ứng bằng JUnit + Mockito. Khi test yêu cầu tính duy nhất, idempotency hoặc entropy, phải kiểm tra đúng hợp đồng ở tầng thích hợp, không nhầm một giá trị giả cố định với bảo đảm của hệ thống sản phẩm.
