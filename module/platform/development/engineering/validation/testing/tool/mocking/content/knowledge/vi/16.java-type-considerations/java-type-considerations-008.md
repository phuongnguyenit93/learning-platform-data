# Phương thức private và ranh giới kiểm thử qua hành vi công khai

> **Chương:** Đặc điểm kiểu Java. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài học giải thích vì sao khi viết unit test Java, ta thường **không gọi, không stub và không verify trực tiếp phương thức `private`**. Thay vào đó, kiểm thử hành vi mà lớp cam kết cung cấp qua API công khai, đồng thời dùng Mockito để mô phỏng những **dependency thật sự nằm ngoài SUT**. Cách tiếp cận này giúp phân biệt đúng mock, stub, fake và spy, sử dụng stubbing, argument matcher, `verify` và `ArgumentCaptor` đúng mục đích, tránh test gãy khi refactor.

## 1. Private là chi tiết triển khai, public là nơi quan sát contract

Trong Java, phương thức `private` chỉ có thể được truy cập trực tiếp từ phạm vi lớp sở hữu nó (bao gồm các quy tắc truy cập của Java đối với lớp lồng nhau). Nó thường dùng để chia nhỏ logic, tái sử dụng một bước xử lý nội bộ và giữ bề mặt API của lớp ở mức tối thiểu.

Ví dụ:

```java
public final class PriceCalculator {
    public long finalPrice(long subtotal) {
        validate(subtotal);
        return subtotal + shippingFee(subtotal);
    }

    private void validate(long subtotal) {
        if (subtotal < 0) {
            throw new IllegalArgumentException("negative subtotal");
        }
    }

    private long shippingFee(long subtotal) {
        return subtotal >= 100_000 ? 0 : 5_000;
    }
}
```

Với lớp này, hợp đồng mà bên ngoài có thể sử dụng là `finalPrice(long)`:

- Đầu vào âm phải bị từ chối.
- Đơn từ 100.000 xu được miễn phí vận chuyển.
- Đơn dưới ngưỡng được cộng thêm 5.000 xu.

Một test có giá trị nên gọi `finalPrice(...)` và khẳng định các kết quả đó. Nó **không cần biết** nội bộ đang dùng `validate`, `shippingFee`, một biểu thức duy nhất, hay một cấu trúc khác.

Nếu sau này người viết code gộp hai phương thức private thành một mà contract `finalPrice` giữ nguyên, test vẫn nên pass. Đây là lý do quan trọng nhất để kiểm thử **hành vi công khai** thay vì từng bước private.

> Quy tắc thực hành: **Đặt kỳ vọng vào những điều bên sử dụng lớp có thể quan sát và phụ thuộc hợp lệ**, không đặt kỳ vọng vào tên hoặc số lần gọi phương thức private.

## 2. “Không test private” có nghĩa là không test logic private?

**Không.** Logic nằm trong phương thức private vẫn phải được kiểm tra, nhưng thường thông qua một đường gọi công khai có thể quan sát kết quả hoặc side effect.

```text
Test JUnit
   |
   |  gọi public API với dữ liệu có chủ đích
   v
CheckoutService.checkout(order)         <-- SUT THẬT
   |
   +--> private validateOrder(order)
   |
   +--> private normalizeOrderId(...)
   |
   +--> private calculatePayableCents(...)
   |
   +--> PaymentGateway.charge(...)      <-- mock collaborator
   |
   +--> ReceiptRepository.save(...)     <-- mock collaborator
   |
   v
Receipt / exception / interaction công khai
   |
   v
assertEquals / assertThrows / verify(repository)
```

Ở đây, các phương thức private đều có thể được thực thi và phát hiện lỗi nhờ test trên `checkout`:

- Nếu `validateOrder` chấp nhận một ID trống, test sẽ thấy hành vi sai hoặc side effect không mong muốn.
- Nếu `normalizeOrderId` không loại khoảng trắng theo contract, mock gateway sẽ nhận ID sai; test có thể kiểm tra đúng ID.
- Nếu `calculatePayableCents` tính sai mức giảm, biên nhận và số tiền gửi tới gateway không đúng.
- Nếu logic bỏ qua lỗi thanh toán và vẫn lưu biên nhận, test sẽ thấy side effect sai trên repository.

Như vậy, **coverage của dòng lệnh private có thể tăng qua việc gọi public API**, nhưng coverage không phải là mục tiêu tự thân: test cần có assertion có ý nghĩa để phát hiện khi kết quả thực sự sai. Không cần một test riêng cho mỗi phương thức private nếu các tình huống công khai đã bảo vệ hợp đồng.

## 3. Ví dụ Java hoàn chỉnh: những private method phục vụ checkout

Ta xây dựng `CheckoutService` xử lý đơn hàng và có ba bước private:

1. `validateOrder` kiểm tra điều kiện đầu vào.
2. `normalizeOrderId` bỏ khoảng trắng thừa ở hai đầu ID.
3. `calculatePayableCents` tính số tiền phải thu: khách `VIP` được giảm 10% phần nguyên theo số xu; khách `STANDARD` không giảm.

Sau các bước này, service gọi cổng thanh toán, xác minh mã giao dịch trả về rồi lưu biên nhận. Hai ranh giới bên ngoài được khai báo bằng interface để test có thể cung cấp mock, thay vì gọi thanh toán hay database thật.

### 3.1. Mã production — Java 17+

Đặt vào `src/main/java/training/privatecontract/CheckoutService.java`. Các `record` và interface package-private được đặt cùng file để ví dụ tự chứa, dễ chạy; trong ứng dụng lớn có thể tách riêng thành các tệp đúng trách nhiệm.

```java
package training.privatecontract;

import java.util.Objects;

record Order(String id, long subtotalCents, String customerTier) {}

record Receipt(String orderId, long paidCents, String transactionId) {}

interface PaymentGateway {
    String charge(String orderId, long amountCents);
}

interface ReceiptRepository {
    void save(Receipt receipt);
}

public final class CheckoutService {
    private final PaymentGateway gateway;
    private final ReceiptRepository repository;

    public CheckoutService(PaymentGateway gateway, ReceiptRepository repository) {
        this.gateway = Objects.requireNonNull(gateway, "gateway");
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Receipt checkout(Order order) {
        validateOrder(order);

        String id = normalizeOrderId(order.id());
        long amount = calculatePayableCents(order);

        // Hai dependency bên ngoài được thay bằng mock trong unit test.
        String transactionId = gateway.charge(id, amount);
        if (transactionId == null || transactionId.isBlank()) {
            throw new IllegalStateException("Missing transaction id");
        }

        Receipt receipt = new Receipt(id, amount, transactionId);
        repository.save(receipt);
        return receipt;
    }

    private void validateOrder(Order order) {
        if (order == null
                || order.id() == null
                || order.id().isBlank()
                || order.subtotalCents() <= 0
                || (!"VIP".equals(order.customerTier())
                    && !"STANDARD".equals(order.customerTier()))) {
            throw new IllegalArgumentException("Invalid order");
        }
    }

    private String normalizeOrderId(String rawId) {
        return rawId.trim();
    }

    private long calculatePayableCents(Order order) {
        long subtotal = order.subtotalCents();
        long discount = "VIP".equals(order.customerTier())
                ? subtotal / 10
                : 0L;
        return subtotal - discount;
    }
}
```

**Giả định nghiệp vụ của ví dụ:** ID đầu vào có thể có khoảng trắng biên; service chủ động chuẩn hóa. `Order` ở đây là record dữ liệu không tự validate để minh họa private validation của service. Trong thiết kế domain khác, bạn có thể chuyển validation về constructor record hoặc value object nếu như vậy phản ánh invariants tốt hơn.

`PaymentGateway.charge` trả mã giao dịch không rỗng khi thành công, hoặc ném ngoại lệ khi thất bại. Việc thực thi thanh toán và repository thật được kiểm tra riêng bằng integration/contract test, không nằm trong unit test này.

### 3.2. Tại sao không mock ba private method?

Giả sử ta stub `calculatePayableCents` luôn trả `90_000`; khi đó lỗi tính giảm 10% sẽ bị che. Tương tự, nếu stub `validateOrder` “không làm gì”, test không còn kiểm tra điều kiện từ chối đầu vào.

Đối với unit test của `CheckoutService`, thứ cần chạy thật chính là `checkout` và logic private được nó sử dụng. Phần cần cô lập mới là **PaymentGateway** và **ReceiptRepository**, vì đây là nơi có I/O và side effect bên ngoài.

Điều này cũng áp dụng nếu các phương thức private là `static`, hoặc nếu `CheckoutService` là `final`: quyết định test dựa vào **ranh giới hành vi**, không dựa vào việc framework có khả năng can thiệp bytecode tới mức nào.

## 4. Test công khai bảo vệ cả logic private

Dùng JUnit Jupiter và Mockito. Đặt test vào `src/test/java/training/privatecontract/CheckoutServiceTest.java`:

```java
package training.privatecontract;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutServiceTest {
    @Mock
    PaymentGateway gateway;

    @Mock
    ReceiptRepository repository;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // SUT thật: cả ba phương thức private sẽ chạy khi phù hợp.
        sut = new CheckoutService(gateway, repository);
    }

    @Test
    void vipDuocGiamGiaVaIdDuocChuanHoa() {
        // Given: 123459 / 10 = 12345; phải thu 111114 xu.
        Order order = new Order("  ORD-7  ", 123_459L, "VIP");
        when(gateway.charge("ORD-7", 111_114L)).thenReturn("TX-7");

        // When
        Receipt actual = sut.checkout(order);

        // Then: quan sát kết quả và side effect thuộc contract.
        Receipt expected = new Receipt("ORD-7", 111_114L, "TX-7");
        assertEquals(expected, actual);
        verify(repository).save(expected);
    }

    @Test
    void khachThuongKhongBiGiamGia() {
        Order order = new Order("ORD-8", 50_000L, "STANDARD");
        when(gateway.charge("ORD-8", 50_000L)).thenReturn("TX-8");

        Receipt actual = sut.checkout(order);

        assertEquals(new Receipt("ORD-8", 50_000L, "TX-8"), actual);
    }

    @Test
    void soTienVipNhoHonMuoiXuLamTronPhanNguyen() {
        Order order = new Order("ORD-9", 9L, "VIP");
        when(gateway.charge("ORD-9", 9L)).thenReturn("TX-9");

        assertEquals(9L, sut.checkout(order).paidCents());
    }

    @Test
    void idChiCoKhoangTrangBiTuChoiTruocThanhToan() {
        Order order = new Order("   ", 10_000L, "VIP");

        assertThrows(IllegalArgumentException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(gateway, repository);
    }

    @Test
    void thanhToanLoiThiKhongLuuBienNhan() {
        Order order = new Order("ORD-10", 8_000L, "STANDARD");
        when(gateway.charge("ORD-10", 8_000L))
                .thenThrow(new IllegalStateException("Gateway unavailable"));

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(repository);
    }

    @Test
    void maGiaoDichRongThiKhongLuuBienNhan() {
        Order order = new Order("ORD-11", 20_000L, "STANDARD");
        when(gateway.charge("ORD-11", 20_000L)).thenReturn("");

        assertThrows(IllegalStateException.class,
                () -> sut.checkout(order));

        verifyNoInteractions(repository);
    }
}
```

Để chạy test cần có `org.junit.jupiter:junit-jupiter`, `org.mockito:mockito-core` và `org.mockito:mockito-junit-jupiter` trong phạm vi test với các phiên bản tương thích; runner phải chạy JUnit Platform. Bài này không yêu cầu Spring context hay tài nguyên ngoài.

### 4.1. Mỗi test bảo vệ phần nào của code private?

| Kịch bản công khai | Logic private được thực thi | Bằng chứng quan sát |
| --- | --- | --- |
| Checkout VIP với ID có khoảng trắng biên | `validateOrder`, `normalizeOrderId`, `calculatePayableCents` | Receipt có ID `ORD-7` và số tiền `111_114`; repository lưu đúng receipt. |
| Checkout khách STANDARD | Validation, normalize, nhánh không giảm giá | Số tiền giữ nguyên `50_000`. |
| Checkout VIP với 9 xu | Nhánh phép chia nguyên trong tính giảm giá | Kết quả vẫn `9` xu, không làm tròn thành giảm 1 xu. |
| ID chỉ toàn khoảng trắng | Nhánh từ chối của validation | `IllegalArgumentException`, không gọi gateway/repository. |
| Gateway ném ngoại lệ | Private logic hợp lệ rồi đi tới I/O giả | Exception được lan truyền; không lưu receipt. |
| Gateway trả mã giao dịch rỗng | Logic kiểm tra kết quả trước khi lưu | `IllegalStateException` và repository không bị gọi. |

Các test không gọi `validateOrder`, `normalizeOrderId` hay `calculatePayableCents` trực tiếp, nhưng vẫn phát hiện khi đầu ra của chúng làm sai hợp đồng `checkout`. Đây là kiểm thử **qua hành vi công khai**, không phải bỏ qua logic bên trong.

### 4.2. Có cần verify mọi lời gọi đến gateway?

Trong test VIP, một stubbing cụ thể:

```java
when(gateway.charge("ORD-7", 111_114L)).thenReturn("TX-7");
```

giúp mô tả phản hồi dự kiến của dependency với ID và số tiền đúng. Nếu thực tế service truyền ID/số tiền khác, lời gọi có thể không khớp stub; tùy strictness của Mockito, test sẽ thất bại vì mismatch hoặc vì kết quả tiếp theo sai.

Không cần thêm mặc định tất cả các lệnh:

```java
verify(gateway).charge("ORD-7", 111_114L);
verify(repository).save(expected);
// verifyNoMoreInteractions(gateway, repository);
```

Ví dụ trên chỉ minh họa các cách verify có thể dùng; **không phải đoạn thay thế nguyên vẹn** vì `expected` cần được khai báo trong test. Nếu yêu cầu đặc biệt quy định “gateway chỉ được charge chính xác một lần”, verification số lần có ý nghĩa. Nếu không, hãy tập trung vào kết quả và side effect bắt buộc.

## 5. Phân biệt kiểm thử contract với kiểm thử implementation

Có hai kiểu câu hỏi khác nhau:

**Câu hỏi theo contract (nên kiểm tra):**

- Checkout đơn VIP `123_459` xu có thu đúng `111_114` xu không?
- ID đơn có được chuẩn hóa trước khi gửi cho payment gateway không?
- Đơn không hợp lệ có bị từ chối trước bất kỳ side effect nào không?
- Khi payment gateway thất bại, có tránh lưu biên nhận giả không?

**Câu hỏi về implementation (thường không cần khóa vào test):**

- Service gọi `normalizeOrderId` chính xác một lần hay hai lần?
- `calculatePayableCents` có được gọi trước hay sau khi xây một biến tạm không?
- Tên private method có phải là `calculatePayableCents` không?
- Logic kiểm tra đầu vào được viết trong một method hay ba method private?
- Các helper private gọi nhau theo một cây lời gọi cố định hay không?

Test theo contract thường tồn tại tốt qua refactor. Ví dụ, nếu developer tách `calculatePayableCents` thành `discountCents` và `applyDiscount` nhưng giữ nguyên kết quả, bộ test ở mục 4 không cần đổi.

Trái lại, test dựa trên private method phải sửa dù hành vi không đổi. Đó là **coupling giữa test và nội bộ** không đem lại nhiều giá trị với người sử dụng API.

### Tình huống ngoại lệ: hợp đồng thực sự quy định một tương tác

Không phải mọi interaction verification đều xấu. Nếu có yêu cầu “không charge hai lần cho một đơn”, lời gọi `gateway.charge` và số lần thực thi là một phần contract. Hãy `verify(gateway, times(1)).charge(...)` hoặc xác minh idempotency ở tầng phù hợp.

Nếu yêu cầu “không gửi email khi đơn bị từ chối”, `verifyNoInteractions(emailSender)` có ý nghĩa. Nhưng `verify(serviceSpy).privateHelper(...)` không phải cách hợp lệ hoặc cần thiết để biểu đạt các quy tắc đó.

## 6. Mockito có stub hoặc verify private method trực tiếp được không?

Với **Mockito thông thường**, bạn không thể dùng API `when(...)`, `doReturn(...)` hay `verify(...)` để truy cập và stub/verify trực tiếp một private method từ test bên ngoài lớp. Ví dụ:

```java
CheckoutService sut = new CheckoutService(gateway, repository);

// Minh họa SAI: Java không cho phép gọi private method từ test.
// when(sut.calculatePayableCents(order)).thenReturn(1L);
// verify(sut).validateOrder(order);
```

Có hai lý do riêng biệt:

1. **Quy tắc truy cập Java:** tên phương thức private không thể được gọi trực tiếp ở đây; đoạn mã tương ứng không biên dịch.
2. **Nguyên tắc mocking:** ngay cả khi có thể truy cập bằng thủ thuật, việc thay một bước private của chính SUT thường che logic cần kiểm tra. Mockito cũng không cung cấp API chuẩn để “verify private method” chỉ bằng cách biết tên phương thức.

**Mockito spy không giải quyết việc này.** `spy(new CheckoutService(...))` có thể ghi nhận/cấu hình các lời gọi *mockable* của spy, nhưng không biến private method thành một điểm can thiệp công khai. Đừng dùng spy của SUT rồi tìm cách xác minh mọi cuộc gọi nội bộ.

**Các khả năng khác không đồng nghĩa với mock private:** phiên bản Mockito và mock maker hiện đại có thể hỗ trợ nhiều lớp/phương thức `final` và có API riêng cho một số thao tác static hoặc constructor. Nhưng `private` là một khía cạnh khác; khả năng mock `final` hoặc static không tạo ra phương pháp hợp lý để kiểm thử riêng một private helper.

### 6.1. Khi gặp private static method?

Một private static helper như:

```java
private static long roundDownToCents(long value) {
    return value;
}
```

cũng thuộc logic nội bộ. Nếu nó được gọi từ API công khai, test public API. Không cần dựng static mocking chỉ để can thiệp helper thuần. Nếu code phải mock thời gian hệ thống hoặc nguồn ngẫu nhiên trong static helper, xem lại việc truyền một nguồn có thể kiểm soát (ví dụ `Clock` hay provider được inject) thay vì mock chi tiết private/static.

## 7. Vì sao reflection không phải giải pháp mặc định?

Java Reflection cho phép **một số** thao tác introspection hoặc gọi thành phần không công khai khi môi trường, quyền truy cập và cấu hình module cho phép. Vì vậy có thể gặp những test kiểu:

```java
// Minh họa anti-pattern, KHÔNG phải code test được khuyến nghị:
var method = CheckoutService.class.getDeclaredMethod(
        "calculatePayableCents", Order.class
);
method.setAccessible(true);
long actual = (long) method.invoke(sut, order);
```

Điểm yếu của cách này:

- **Phụ thuộc tên và chữ ký private method:** đổi tên `calculatePayableCents` thành `netAmount` khiến test fail dù hành vi công khai vẫn đúng.
- **Bypass encapsulation:** test trở thành một bên phụ thuộc trái phép vào chi tiết mà API không hứa duy trì.
- **Khó đọc lỗi:** exception từ method có thể được bọc trong `InvocationTargetException`, khác cách gọi API thông thường.
- **Giới hạn module Java 9+:** `setAccessible(true)` có thể bị chặn với một số module/package không mở quyền phản chiếu, dẫn tới lỗi truy cập.
- **Có thể che hành vi phối hợp:** gọi helper riêng không khẳng định rằng public method sử dụng đúng kết quả hoặc xử lý side effect đúng thứ tự.

Ví dụ chỉ minh họa kỹ thuật reflection, giả sử trong test đã có biến `sut` và `order`; code thực tế còn cần xử lý checked exception. **Không cần áp dụng kỹ thuật đó** cho bài toán `CheckoutService` vì các hành vi đã kiểm tra được qua `checkout`.

Reflection có chỗ đứng riêng trong kiểm thử framework, công cụ serialization hay cơ chế cần introspection. Nhưng “muốn kiểm tra private branch” thường chưa đủ lý do để phá ranh giới của một domain service.

## 8. Khi private logic quá phức tạp: sửa thiết kế thay vì thêm kỹ thuật mocking

Có trường hợp private method dài hàng trăm dòng, chứa nhiều nhánh, toán học phức tạp hoặc một chiến lược có ý nghĩa độc lập. Dù vẫn có thể kiểm tra qua public API, việc tạo đủ tình huống gián tiếp có thể khó hiểu và làm test setup nặng nề.

Lúc đó câu hỏi phù hợp không phải “làm sao gọi private method bằng Mockito?” mà là:

> **Logic này có phải một trách nhiệm độc lập xứng đáng có API và test riêng không?**

Nếu có, hãy trích xuất sang một lớp cộng tác có tên diễn đạt nghiệp vụ, đưa vào qua constructor hoặc để nguyên là value object/utility thuần khi thích hợp.

### 8.1. Tách logic tính giảm giá thành một lớp thật

Ví dụ với logic `calculatePayableCents`, nếu quy tắc tăng độ phức tạp, có thể trích ra lớp `DiscountCalculator`:

```java
package training.privatecontract;

public final class DiscountCalculator {
    public long payableCents(long subtotal, String tier) {
        if (subtotal <= 0) {
            throw new IllegalArgumentException("Invalid subtotal");
        }
        if (!"VIP".equals(tier) && !"STANDARD".equals(tier)) {
            throw new IllegalArgumentException("Invalid tier");
        }

        long discount = "VIP".equals(tier) ? subtotal / 10 : 0L;
        return subtotal - discount;
    }
}
```

Đây là **một lớp với API công khai có ý nghĩa nghiệp vụ**. Nó không cần Mockito để test thuật toán:

```java
package training.privatecontract;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class DiscountCalculatorTest {
    private final DiscountCalculator calculator = new DiscountCalculator();

    @Test
    void vipDuocGiamMuoiPhanTramLamTronPhanNguyen() {
        assertEquals(111_114L,
                calculator.payableCents(123_459L, "VIP"));
        assertEquals(9L, calculator.payableCents(9L, "VIP"));
    }

    @Test
    void khachThuongKhongDuocGiam() {
        assertEquals(50_000L,
                calculator.payableCents(50_000L, "STANDARD"));
    }

    @Test
    void tierLaKhongHopLeThiBiTuChoi() {
        assertThrows(IllegalArgumentException.class,
                () -> calculator.payableCents(10_000L, "UNKNOWN"));
    }
}
```

### 8.2. Thay đổi service sau khi trích xuất

Trong **phiên bản refactor** của `CheckoutService`, có thể nhận `DiscountCalculator` qua constructor và thay lời gọi private bằng:

```java
// Minh họa các phần thay đổi trong CheckoutService,
// không phải một class hoàn chỉnh để biên dịch riêng.
private final DiscountCalculator discounts;

// Constructor refactor nhận thêm DiscountCalculator discounts:
// this.discounts = Objects.requireNonNull(discounts, "discounts");

// Bên trong checkout(...) sau khi validate:
long amount = discounts.payableCents(
        order.subtotalCents(), order.customerTier()
);
```

Khi đó:

- `DiscountCalculatorTest` kiểm tra thuật toán thuần, trực tiếp, không cần mock.
- `CheckoutServiceTest` kiểm tra orchestration qua API `checkout`. Có thể dùng calculator **thật** vì nó nhanh và thuần, hoặc stub dependency qua một interface khi cần mô phỏng quy tắc đặc biệt khó tạo.
- Logic private cũ đã được tách thành **một trách nhiệm công khai có ý nghĩa**, không chỉ đổi `private` thành `public` để test gọi được.

**Không trích xuất máy móc mọi private method.** Một helper ngắn dùng để kiểm tra `null`, chuẩn hóa chuỗi hoặc chuyển đổi giá trị tạm thời thường vẫn nên private. Chỉ tách khi nó có hành vi và vòng đời thay đổi đáng kể, hoặc làm ranh giới trách nhiệm trở nên rõ hơn.

### 8.3. Khi nào chọn interface cho collaborator mới?

Nếu logic có nhiều chiến lược được chọn theo cấu hình, ví dụ giảm giá VIP, nhân viên, đối tác, một interface `DiscountPolicy` có thể là ranh giới hợp lý:

```java
interface DiscountPolicy {
    long payableCents(long subtotal, String tier);
}
```

Nhưng nếu chỉ có một công thức thuần đơn giản và không cần thay thế, một `DiscountCalculator` concrete class là đủ. Không cần tạo interface chỉ vì Mockito dễ mock interface. Mục tiêu của thiết kế là **giảm coupling và diễn đạt trách nhiệm**, không phải tăng số lượng mock.

## 9. Mock, stub, fake, spy đặt ở đâu trong bài toán private method?

| Công cụ | Mục tiêu đúng | Không nên dùng để |
| --- | --- | --- |
| **Mock `PaymentGateway`** | Cô lập HTTP/thanh toán thật; thiết lập thành công hoặc thất bại; xác minh lệnh charge nếu contract yêu cầu | Thay private method của `CheckoutService`. |
| **Stub** trên gateway | Ví dụ `when(gateway.charge(...)).thenReturn("TX-7")` | Coi kết quả đã stub là bằng chứng thuật toán private đúng mà không gọi SUT. |
| **Fake `ReceiptRepository`** | Thay DB bằng bộ nhớ trong test cần nhiều thao tác lưu/đọc | Giả định fake đã kiểm tra chính xác transaction/SQL của DB thật. |
| **Spy một collaborator an toàn** | Giữ phần lớn hành vi thật và thay một nhánh rõ ràng trong legacy code | Cố verify/stub private method của chính SUT hoặc vô tình chạy I/O trong setup. |
| **Đối tượng `CheckoutService` thật** | Chạy public `checkout` và toàn bộ logic private liên quan | Stub chính `checkout` rồi tuyên bố đã kiểm tra thuật toán. |

Ở ví dụ core, SUT là `CheckoutService` và dependency mock là gateway/repository. Nếu dùng `@InjectMocks` cho `CheckoutService`, nhớ rằng annotation này **cố tạo/tiêm vào một object thật**, không biến chính SUT thành mock. Constructor injection tường minh thường dễ hiểu, đặc biệt khi muốn trộn collaborator thật như `DiscountCalculator` với mock của ranh giới I/O.

### 9.1. Tại sao spy SUT thường làm test giòn?

Một ý tưởng dễ gặp:

```java
CheckoutService spySut = spy(new CheckoutService(gateway, repository));
```

Bạn có thể verify những lời gọi mockable phù hợp trên spy, chẳng hạn một public method được gọi. Nhưng việc “`verify(spySut).checkout(order)`” thường chỉ khẳng định rằng test đã gọi chính phương thức Act, không thêm bằng chứng hành vi nghiệp vụ. Nó không cho bạn quyền truy cập hợp lệ tới private helpers.

Nếu test dựa trên thứ tự gọi các method nội bộ, nó có thể fail khi refactor dù số tiền charge và biên nhận vẫn đúng. **Ưu tiên quan sát output và side effect ở collaborator** thay vì đếm các bước trung gian.

## 10. Mockito matcher, verify và ArgumentCaptor: kiểm tra ranh giới quan sát được

Mặc dù không verify trực tiếp private method, ta vẫn có thể bảo vệ **đầu ra của logic private tại boundary** bằng các công cụ Mockito.

### 10.1. Verify đối số gửi tới gateway

Nếu contract yêu cầu service gửi ID đã chuẩn hóa và số tiền tính đúng, có thể verify:

```java
verify(gateway).charge("ORD-7", 111_114L);
```

Câu này kiểm tra một tương tác quan trọng với **mock collaborator**, không phải cấu trúc private của SUT.

### 10.2. Matcher: rộng vừa đủ, không che lỗi

```java
import static org.mockito.ArgumentMatchers.eq;
import static org.mockito.ArgumentMatchers.anyLong;

when(gateway.charge(eq("ORD-7"), anyLong()))
        .thenReturn("TX-7");
```

Đoạn này hợp lệ vì **cả hai đối số đều dùng matcher**. Tuy nhiên, `anyLong()` có thể cho test xanh ngay cả khi service tính sai số tiền (nếu test không assert số tiền ở nơi khác). Nếu số tiền đúng là một phần yêu cầu, ưu tiên `eq(111_114L)` hoặc literal cụ thể, và/hoặc assert `paidCents`.

Không dùng matcher như dữ liệu để gọi SUT. Chẳng hạn, `anyString()` không phải một order ID thật; matcher chỉ có ý nghĩa trong ngữ cảnh stubbing/verification của Mockito.

### 10.3. ArgumentCaptor khi SUT tạo object phức tạp

Trong ví dụ `Receipt` là record, có `equals` theo giá trị nên chỉ cần:

```java
verify(repository).save(
        new Receipt("ORD-7", 111_114L, "TX-7")
);
```

Khi đối số phức tạp hoặc muốn assert các field riêng, có thể dùng:

```java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Receipt> captor =
        ArgumentCaptor.forClass(Receipt.class);
verify(repository).save(captor.capture());

Receipt saved = captor.getValue();
assertEquals("ORD-7", saved.orderId());
assertEquals(111_114L, saved.paidCents());
```

Snippet này giả định test đã chạy `sut.checkout(order)` thành công và `repository` là mock đã nhận lời gọi `save`. `ArgumentCaptor` không kiểm tra phương thức private; nó quan sát **dữ liệu đi ra khỏi ranh giới public/collaborator**.

### 10.4. Khi nào không nên verify?

Đừng dùng `verifyNoMoreInteractions(gateway, repository)` ở cuối mọi test chỉ để “kiểm chứng sạch toàn bộ”. Nếu thêm một lời gọi hợp lệ để kiểm tra idempotency hoặc metric, một test chỉ quan tâm biên nhận có thể fail dù contract vẫn được giữ.

Chỉ kiểm tra số lần, không có tương tác hoặc thứ tự khi đó thực sự là yêu cầu, ví dụ không charge hai lần, không lưu khi thanh toán thất bại, hoặc không phát thông báo trước khi thanh toán thành công.

## 11. Ranh giới khác cần tránh: private method không phải API của framework mocking

### 11.1. Đừng tăng visibility chỉ để gọi test

Một thay đổi như:

```java
// Trước
private long calculatePayableCents(Order order) { /* ... */ }

// Sau: chỉ vì test muốn gọi trực tiếp
public long calculatePayableCents(Order order) { /* ... */ }
```

là **mở rộng API của class** mà không có yêu cầu từ người sử dụng. Nó khiến code khác có thể phụ thuộc vào phương thức vốn chỉ được dùng nội bộ.

Một `package-private` method giúp test cùng package truy cập trực tiếp, nhưng cũng mở rộng phạm vi coupling giữa các class trong package. Không xem đây là giải pháp mặc định cho mọi helper; cân nhắc trước tiên liệu public behavior có đủ để kiểm tra hay không.

### 11.2. Đừng kiểm tra implementation bằng tên method

Các công cụ như reflection, bytecode instrumentation hoặc framework đặc thù có thể “nhìn” vào chi tiết nội bộ. Nhưng test chỉ xác nhận “method private X đã chạy hai lần” không giải thích vì sao người dùng của `CheckoutService` cần điều đó.

Nếu số lần gọi ảnh hưởng nghiệp vụ, hãy đo ở ranh giới quan sát được: số charge, số event, dữ liệu lưu, kết quả trả về, hoặc thay đổi trạng thái công khai.

### 11.3. Đừng test chỉ để đạt coverage 100%

Một nhánh private không truy cập được bằng bất kỳ đường public hợp lệ nào có thể là:

- Code chết hoặc nhánh không thể xảy ra trong thực tế.
- Logic mang trách nhiệm khác và nên tách thành component riêng.
- Nhánh phòng thủ cho invariant đã được bảo đảm ở lớp khác.
- Một dấu hiệu rằng API/contract đang thiếu kịch bản mà người dùng thực sự cần.

Trước khi dùng reflection để đánh vào nhánh ấy, cần xác định **một kịch bản nghiệp vụ quan sát được** mà nhánh đó bảo vệ. Coverage là chỉ số hỗ trợ tìm vùng chưa được thực thi, không phải mục tiêu lớn hơn thiết kế và hành vi đúng.

### 11.4. Java module, `final`, `record` và `static`

- **`private`** là một mức truy cập; việc JDK/Mockito có hỗ trợ mock một số class/method `final` không làm private helper trở thành contract.
- **`record`** là cấu trúc dữ liệu thường dễ khởi tạo thật và so sánh theo giá trị; không cần mock record để truy cập private logic của service.
- **`static`** có thể là pure helper hoặc global dependency. Đừng vội mock static helper thuần; đưa nguồn biến thiên (đồng hồ, random, external client) qua một seam được inject khi cần.
- **Java Platform Module System** có thể giới hạn reflection và instrumentation. Viết test qua API công khai thường giảm phụ thuộc vào `--add-opens` hoặc các thủ thuật truy cập.

## 12. Chẩn đoán khi test private logic quá khó

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Test báo lỗi biên dịch khi gọi `sut.privateMethod(...)` | Quy tắc `private` của Java | Gọi API công khai; kiểm tra kết quả hoặc side effect. |
| `when(sut.privateMethod())` không thể viết | Private method không truy cập được; `sut` có thể còn là object thật | Mock collaborator bên ngoài, không stub private helper. |
| Test dùng reflection gãy khi đổi tên helper | Test phụ thuộc implementation | Xóa reflection test, diễn đạt lại kịch bản qua public API. |
| `InaccessibleObjectException` khi `setAccessible` | Module/package không cho phép deep reflection | Tránh truy cập private nếu không thực sự là bài toán framework. |
| `NullPointerException` do stubbing gateway không khớp | Mockito mock có default answer, có thể trả `null` | Kiểm tra ID/amount thực tế; sửa stub hoặc logic, không dùng `any()` quá rộng để che lỗi. |
| `PotentialStubbingProblem` | Strict stubbing phát hiện một số trường hợp gọi khác đối số đã stub | Xác định test đang sai hay production sai trước khi chỉnh. |
| `UnnecessaryStubbingException` | Stub thừa không được dùng | Bỏ stubbing không cần thiết, đặt setup gần từng test. |
| `NotAMockException` khi `verify(sut)` | SUT là object thật | Assert kết quả thật; verify mock collaborator nếu cần. |
| Test có quá nhiều stub để đi đến một private branch | SUT có nhiều trách nhiệm, fixture quá phụ thuộc implementation | Đánh giá extract class/collaborator; test theo hợp đồng riêng của component. |
| Refactor private method khiến hàng loạt test gãy | Test bám tên/lượt gọi/thứ tự nội bộ | Chuyển sang assertion trên hành vi quan sát được và side effect nghiệp vụ. |
| Test pass dù private calculation sai | Chỉ stub một kết quả bên ngoài hoặc chỉ assert “không ném lỗi” | Thêm test biên và assertion phân biệt đúng/sai, không chỉ nâng coverage. |

**Cách debug hiệu quả:** xác định kỳ vọng công khai trước; xem dữ liệu truyền vào SUT; kiểm tra dependency mock có đúng instance/đối số hay không; sau đó xem thuật toán private gây khác biệt nào ở kết quả hoặc side effect. Đừng bắt đầu bằng việc tìm mẹo “hack private”.

## 13. Bài thực hành tự kiểm tra

### Bài A — Đổi từ “test private” sang “test contract”

Có `PriceCalculator` ở mục 1. Viết ba test JUnit Jupiter gọi `finalPrice(...)`:

1. `subtotal = 100_000`: không cộng vận chuyển.
2. `subtotal = 99_999`: cộng 5.000 xu.
3. `subtotal = -1`: ném `IllegalArgumentException`.

**Gợi ý:**

```java
PriceCalculator calculator = new PriceCalculator();

assertEquals(100_000L, calculator.finalPrice(100_000));
assertEquals(104_999L, calculator.finalPrice(99_999));
assertThrows(IllegalArgumentException.class,
        () -> calculator.finalPrice(-1));
```

Không cần Mockito vì `PriceCalculator` là logic thuần.

### Bài B — Tìm bug trong tính giảm giá mà không gọi private method

Tạm đổi phép giảm giá của VIP từ `subtotal / 10` thành `subtotal / 20` trong `calculatePayableCents`. Dự đoán test nào của `CheckoutServiceTest` sẽ fail và tại sao. Khôi phục code sau thí nghiệm.

Hãy nêu thêm một test biên khác cho phép chia nguyên, chẳng hạn `subtotal = 19`: giảm 1 xu, phải thu 18 xu. Không cần khai báo thêm phương thức public chỉ để xem mức giảm.

### Bài C — Bảo vệ thứ tự side effect có ý nghĩa

Thêm một `AuditPublisher` bên ngoài và yêu cầu chỉ phát sự kiện `PAID` **sau khi** gateway trả mã giao dịch hợp lệ và biên nhận được lưu. Thiết kế test theo output/interaction public, dùng mock các dependency I/O và `InOrder` **chỉ nếu thứ tự là contract**. Không verify những lời gọi private.

### Bài D — Từ chối đầu vào trước I/O

Bổ sung test cho `Order` có `customerTier = "UNKNOWN"` và `Order` có `id == null`. Với từng trường hợp, gọi `checkout`, assert `IllegalArgumentException` và `verifyNoInteractions(gateway, repository)`. Giải thích vì sao test đã kiểm tra `validateOrder` qua API công khai.

### Bài E — Khi nào trích xuất lớp mới?

Một private method `calculateShippingRisk` dài nhiều nhánh, dùng trong hai public workflow và liên tục đổi theo chính sách vận chuyển. Hãy phân tích: giữ private hay tách `ShippingRiskPolicy` thành một lớp/interface riêng? Nêu ít nhất hai dấu hiệu cho thấy logic có trách nhiệm độc lập, rồi đề xuất test trực tiếp trên policy thật và mock dependency I/O ở service.

### Bài F — Nhận diện anti-pattern reflection

Một test dùng `getDeclaredMethod("calculatePayableCents", Order.class)` rồi `setAccessible(true)`, trong khi test khác đã assert biên nhận VIP/Standard đúng. Nêu các lý do nên bỏ reflection test, và một trường hợp hiếm việc phản chiếu private hợp lý hơn (ví dụ test một framework serialization đang kiểm tra chính khả năng introspection).

### Đáp án định hướng và tiêu chí đạt

- **A:** Các assertion qua `finalPrice` bảo vệ cả validation lẫn phí vận chuyển. Không cần gọi `validate` hoặc `shippingFee`.
- **B:** Test VIP với số tiền `123_459` và các biên liên quan sẽ phát hiện thuật toán sai vì `paidCents` khác dự kiến; test STANDARD không nhất thiết phát hiện bug chỉ nằm trong nhánh VIP.
- **C:** Xác minh thứ tự các **collaborator bên ngoài** khi yêu cầu quy định; không verify private helpers.
- **D:** Kết hợp `assertThrows` + `verifyNoInteractions` bảo vệ điều kiện từ chối trước side effect.
- **E:** Trích xuất nếu policy có tên riêng, vòng đời thay đổi riêng, nhiều consumer hoặc setup công khai trở nên quá khó; không tách chỉ để làm test dễ gọi một method.
- **F:** Reflection test coupling vào tên và chữ ký, khó bảo trì; framework introspection là bài toán khác với unit test nghiệp vụ.

## 14. Checklist khi kiểm thử class có phương thức private

- [ ] Tôi đã mô tả được **hành vi công khai** mà người dùng hoặc component khác kỳ vọng.
- [ ] Tôi gọi SUT thật qua API công khai, không mock chính logic đang cần kiểm tra.
- [ ] Tôi chọn dữ liệu đầu vào để đi qua các nhánh private có **hậu quả quan sát được**.
- [ ] Tôi assert output, ngoại lệ hoặc side effect thuộc contract, không chỉ “chạy qua dòng code”.
- [ ] Tôi chỉ mock dependency ở ranh giới I/O hoặc nguồn kết quả khó tạo; không tìm cách stub private method.
- [ ] Tôi không dùng reflection/`setAccessible` chỉ để gọi private helper trong unit test nghiệp vụ.
- [ ] Tôi không tăng visibility từ private sang public/package-private đơn thuần để viết test.
- [ ] Tôi chỉ verify tương tác và thứ tự khi chúng thực sự là yêu cầu; tránh over-verification khi refactor.
- [ ] Nếu private logic quá phức tạp, tôi đánh giá việc **trích xuất một component có trách nhiệm rõ ràng**.
- [ ] Tôi biết mock, fake và spy là các lựa chọn cho collaborator, không phải mục tiêu của test.
- [ ] Tôi không coi coverage 100% hoặc số lượng test private là thước đo duy nhất của chất lượng.
- [ ] Tôi vẫn có integration/contract test riêng cho payment/database thật nếu yêu cầu.

**Kết luận:** Private method trong Java là **chi tiết triển khai của một hành vi công khai**. Unit test tốt sẽ kiểm tra kết quả và side effect có ý nghĩa qua public API, qua đó vẫn phát hiện lỗi trong validation, chuẩn hóa và tính toán private mà không phụ thuộc tên hoặc cách tổ chức các helper. Mockito nên dùng để cô lập collaborator bên ngoài, không phải để phá encapsulation của SUT. Khi logic private thực sự là một trách nhiệm độc lập, hãy trích xuất thành component rõ nghĩa rồi kiểm thử API của component đó. Cách này giúp test vừa phát hiện lỗi nghiệp vụ vừa bền khi refactor.

