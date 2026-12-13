# Kiểm tra tương tác giữa agent mocking và công cụ đo coverage

## 1. Vì sao cùng một bộ test, coverage có thể thay đổi?

Một nhóm phát triển Java có thể gặp tình huống khó hiểu:

- Unit test dùng Mockito chạy **xanh** trên máy lập trình viên.
- Bật JaCoCo để đo coverage thì báo cáo của một số lớp bằng **0%**, thiếu dữ liệu, hoặc test mới bắt đầu lỗi khi mock class `final`, static method hay constructor.
- Chạy riêng một test thì qua, nhưng chạy toàn suite trên CI lại thất bại với thông báo liên quan đến **Java agent**, **Byte Buddy**, **instrumentation** hoặc **class transformation**.
- Sau khi nâng JDK, Mockito in cảnh báo tự gắn agent (dynamic agent loading), mặc dù test và báo cáo coverage trước đó hoạt động.

Để chẩn đoán chính xác, phải phân biệt hai câu hỏi:

1. **Mockito đã thay thế hành vi của đối tượng nào, ở ranh giới nào?**
2. **Công cụ coverage đã quan sát mã bytecode nào thực sự được thực thi?**

Mockito có thể dùng cơ chế *bytecode instrumentation* để tạo một số loại mock. JaCoCo cũng sử dụng một Java agent để gắn đầu dò coverage vào bytecode. Hai công cụ có thể cùng tham gia vào JVM chạy test, nhưng **mục đích và tín hiệu của chúng không giống nhau**.

**Nguyên tắc cốt lõi:** Một mock được gọi không có nghĩa implementation thật của nó đã chạy. Nếu test chỉ gọi phương thức trên mock và nhận kết quả đã stub, việc method thật có coverage 0% thường là **hành vi đúng**, không phải xung đột giữa các agent.

Bài thuộc chương **Tái cấu trúc và bảo trì** của module thực hành test double và Mockito trong Java: dùng stub, matcher, `verify` và `ArgumentCaptor` vừa đủ; đồng thời biết cách duy trì môi trường kiểm thử khi nâng JDK, Mockito, JaCoCo và build tool.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Java agent, mock maker và coverage instrumentation.
2. Giải thích vì sao code thật bên trong mock không được tính vào coverage.
3. Kiểm tra Mockito inline/Byte Buddy và JaCoCo khi cùng hoạt động trong JVM test.
4. Thiết lập và kiểm tra Java agent qua Gradle/Maven mà không giấu các JVM option.
5. Chẩn đoán coverage 0%, cảnh báo dynamic attach, lỗi transform và báo cáo sai phạm vi.
6. Xác nhận rằng refactor hợp lệ không phá test và coverage đo đúng **phần nghiệp vụ được thực thi**.

## 2. Ba tầng thường bị gọi chung là “mocking agent”

| Thành phần | Vai trò | Hoạt động đặc trưng |
| --- | --- | --- |
| **Mockito API** | Tạo mock/spy, stub phản hồi và verify invocation | `mock(...)`, `@Mock`, `when(...).thenReturn(...)`, `verify(...)` |
| **Mock maker + Byte Buddy** | Tạo/biến đổi class để Mockito chặn lời gọi trong một số chế độ | Subclassing, inline mocking, redefinition/retransformation tùy loại mock |
| **Java instrumentation agent** | Tham gia nạp/biến đổi bytecode của JVM | `-javaagent:path/to/agent.jar` hoặc attach runtime khi hỗ trợ |
| **JaCoCo Java agent** | Gắn đầu dò và ghi dữ liệu thực thi để tạo coverage | JaCoCo agent trong test JVM; báo cáo HTML/XML từ execution data |

Mockito 5 sử dụng **inline mock maker** theo mặc định trong các môi trường được hỗ trợ, nên có thể mock nhiều class/method `final` và dùng scoped static/constructor mocking. Tùy phiên bản JDK và cách chạy, Mockito/Byte Buddy có thể cần quyền truy cập `java.lang.instrument.Instrumentation`; nếu không được cung cấp lúc khởi động, Mockito có thể thử cơ chế **dynamic attach**.

JaCoCo có Java agent riêng. Khi bật plugin Gradle JaCoCo hoặc goal Maven `jacoco:prepare-agent` theo cách thông thường, test JVM được cấu hình chạy với agent của JaCoCo. JaCoCo đo code thực thi bằng các đầu dò trong bytecode; nó **không tự kiểm tra Mockito verification** và **không suy luận hành vi từ stubbing**.

### 2.1. Sơ đồ vòng đời instrumentation

```mermaid
flowchart TD
    A["Gradle/Maven khởi chạy JVM test"] --> B["JaCoCo agent khởi tạo coverage"]
    A --> C["Mockito/Byte Buddy lấy Instrumentation khi cần"]
    B --> D["JVM nạp/biến đổi class"]
    C --> D
    D --> E["JUnit chạy SUT thật và mock"]
    E --> F["JaCoCo ghi execution data"]
    E --> G["Mockito ghi invocation trên mock"]
    F --> H["JaCoCo tạo báo cáo từ class files và dữ liệu"]
    G --> I["Mockito verify(...) đánh giá tương tác"]
```

Đây là sơ đồ khái niệm, **không khẳng định một thứ tự transform cố định**. Thứ tự thực tế phụ thuộc JVM startup options, thời điểm class được tải, runtime retransformation và phiên bản các công cụ. Nếu cùng một class bị nhiều công cụ biến đổi, khả năng tương thích phải được xác minh bằng bộ test thực tế; đổi thứ tự agent không phải giải pháp phổ quát.

### 2.2. Điều gì được tính là coverage?

JaCoCo phân tích những bytecode instruction/branch được đánh dấu đã chạy theo dữ liệu agent thu thập. Nó không coi:

- một `when(mock.method()).thenReturn(...)`,
- một `verify(mock).method(...)`,
- một object mock được tạo ra, hoặc
- một implementation nằm trong classpath

là bằng chứng **phần thân method thực của collaborator đã được thực thi**.

Nếu SUT thật chạy, JaCoCo có thể ghi coverage cho **SUT**. Nếu collaborator bị mock và method thật không chạy, code của collaborator không có coverage từ lời gọi đó. Đây là lựa chọn cô lập unit test, không phải lỗi đo lường.

## 3. Nhìn vào chính code được thực thi, không chỉ số phần trăm

Giả sử một service tính phí giao hàng:

```java
public final class ShippingService {
    private final RateGateway gateway;

    public ShippingService(RateGateway gateway) {
        this.gateway = gateway;
    }

    public long total(long goodsVnd, String region) {
        if (goodsVnd <= 0) {
            throw new IllegalArgumentException("goods must be positive");
        }
        if (goodsVnd >= 300_000L) {
            return goodsVnd;
        }
        return Math.addExact(goodsVnd, gateway.feeFor(region));
    }
}
```

Nếu test stub `gateway.feeFor("HCM")` trả `15_000L`, rồi gọi `service.total(100_000L, "HCM")`:

1. Constructor và logic thật của `ShippingService` chạy.
2. Mockito cung cấp phí giả lập từ `RateGateway`.
3. Body của một HTTP adapter triển khai `RateGateway` **không chạy**.
4. `verify(gateway).feeFor("HCM")` chỉ xác minh invocation, không chạy adapter.

| Lớp/phương thức | Test unit này có chạy code thật không? | Kỳ vọng coverage |
| --- | --- | --- |
| `ShippingService.total(...)` | **Có** | Các nhánh đã kích hoạt có thể được ghi nhận |
| `RateGateway.feeFor(...)` trên mock | **Không** | Không phải bằng chứng coverage implementation |
| HTTP adapter thật triển khai `RateGateway` | **Không** | Cần adapter test riêng nếu muốn bao phủ nó |
| Mockito/Byte Buddy nội bộ | Có hoạt động hạ tầng, nhưng không phải mục tiêu coverage nghiệp vụ | Thường không nên đưa vào báo cáo sản phẩm |

Do đó, trước khi “sửa coverage”, hãy xác định **phạm vi và loại test**. Một báo cáo cho thấy adapter 0% có thể chính xác nếu tất cả test chỉ mock interface; muốn đo adapter, cần test adapter thật, không cố ép Mockito hoặc JaCoCo đánh dấu code chưa được chạy.

## 4. Ví dụ Java 17 hoàn chỉnh: mock boundary nhưng giữ logic miền thật

Trong phần này, ta xây dựng một test có thể cho thấy khác biệt giữa **coverage thật của service/policy** và phần implementation bị mock.

Quy tắc minh họa:

- `subtotalVnd` phải dương.
- Khách hàng `REGULAR` không được giảm giá.
- Khách hàng `VIP` được giảm 10%, bỏ phần lẻ VND.
- Nếu tiền hàng sau giảm từ 300.000 VND trở lên, miễn phí vận chuyển.
- Nếu không, `ShippingFeePort` cung cấp phí vận chuyển theo vùng.
- Phí vận chuyển âm không hợp lệ và phải bị từ chối.

Chúng ta sẽ tạo **policy miền thật** và mock **hai port phụ thuộc bên ngoài**.

### 4.1. Domain enum, policy và ports

Mỗi khai báo public thuộc file riêng trong `src/main/java/com/example/checkout/`.

`CustomerTier.java`:

```java
package com.example.checkout;

public enum CustomerTier {
    REGULAR,
    VIP
}
```

`DiscountPolicy.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class DiscountPolicy {
    public long discountVnd(long subtotalVnd, CustomerTier tier) {
        if (subtotalVnd <= 0) {
            throw new IllegalArgumentException("subtotal must be positive");
        }
        Objects.requireNonNull(tier, "tier");
        return switch (tier) {
            case REGULAR -> 0L;
            case VIP -> Math.multiplyExact(subtotalVnd, 10L) / 100L;
        };
    }
}
```

`CustomerTierPort.java`:

```java
package com.example.checkout;

public interface CustomerTierPort {
    CustomerTier tierOf(String customerId);
}
```

`ShippingFeePort.java`:

```java
package com.example.checkout;

public interface ShippingFeePort {
    long feeFor(String region);
}
```

`DiscountPolicy` là phép tính miền có thể thực thi ngay trong bộ nhớ. Nếu mock luôn nó, báo cáo coverage của policy có thể thấp **vì test chủ động bỏ qua method thật**.

### 4.2. SUT và result

`CheckoutQuote.java`:

```java
package com.example.checkout;

public record CheckoutQuote(
        long subtotalVnd,
        long discountVnd,
        long shippingVnd,
        long totalVnd) {}
```

`CheckoutQuoteService.java`:

```java
package com.example.checkout;

import java.util.Objects;

public final class CheckoutQuoteService {
    private static final long FREE_SHIPPING_THRESHOLD = 300_000L;

    private final CustomerTierPort tierPort;
    private final ShippingFeePort shippingPort;
    private final DiscountPolicy policy;

    public CheckoutQuoteService(
            CustomerTierPort tierPort,
            ShippingFeePort shippingPort,
            DiscountPolicy policy) {
        this.tierPort = Objects.requireNonNull(tierPort, "tierPort");
        this.shippingPort = Objects.requireNonNull(shippingPort, "shippingPort");
        this.policy = Objects.requireNonNull(policy, "policy");
    }

    public CheckoutQuote quote(
            String customerId, String region, long subtotalVnd) {
        if (customerId == null || customerId.isBlank()
                || region == null || region.isBlank()
                || subtotalVnd <= 0) {
            throw new IllegalArgumentException("Invalid checkout request");
        }

        CustomerTier tier = Objects.requireNonNull(
                tierPort.tierOf(customerId), "Customer tier is missing");

        long discount = policy.discountVnd(subtotalVnd, tier);
        long afterDiscount = Math.subtractExact(subtotalVnd, discount);

        long shipping = 0L;
        if (afterDiscount < FREE_SHIPPING_THRESHOLD) {
            shipping = shippingPort.feeFor(region);
            if (shipping < 0) {
                throw new IllegalStateException("Invalid shipping fee");
            }
        }

        return new CheckoutQuote(
                subtotalVnd,
                discount,
                shipping,
                Math.addExact(afterDiscount, shipping));
    }
}
```

Khi test gọi `quote(...)`, SUT và policy thật chạy; Mockito chỉ trả dữ liệu từ cổng cấp tier/phí. Không có database, HTTP hoặc cổng vận chuyển thật nào bị truy cập.

### 4.3. Test JUnit Jupiter với MockitoExtension

Tạo `src/test/java/com/example/checkout/CheckoutQuoteServiceTest.java`:

```java
package com.example.checkout;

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
class CheckoutQuoteServiceTest {
    @Mock CustomerTierPort tierPort;
    @Mock ShippingFeePort shippingPort;

    private CheckoutQuoteService service;

    @BeforeEach
    void setUp() {
        service = new CheckoutQuoteService(
                tierPort, shippingPort, new DiscountPolicy());
    }

    @Test
    void vipDiscountAndShippingExecuteRealBusinessLogic() {
        when(tierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);
        when(shippingPort.feeFor("HCM")).thenReturn(15_000L);

        CheckoutQuote result =
                service.quote("C-VIP", "HCM", 200_000L);

        assertEquals(
                new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
                result);
        verify(shippingPort).feeFor("HCM");
    }

    @Test
    void freeShippingSkipsExternalLookup() {
        when(tierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);

        CheckoutQuote result =
                service.quote("C-REG", "HN", 300_000L);

        assertEquals(
                new CheckoutQuote(300_000L, 0L, 0L, 300_000L),
                result);
        verifyNoInteractions(shippingPort);
    }

    @Test
    void rejectsNegativeShippingFee() {
        when(tierPort.tierOf("C-REG"))
                .thenReturn(CustomerTier.REGULAR);
        when(shippingPort.feeFor("HCM")).thenReturn(-1L);

        assertThrows(IllegalStateException.class,
                () -> service.quote("C-REG", "HCM", 100_000L));
    }

    @Test
    void validatesBeforeConsultingAnyPort() {
        assertThrows(IllegalArgumentException.class,
                () -> service.quote(" ", "HCM", 100_000L));
        verifyNoInteractions(tierPort, shippingPort);
    }
}
```

Trong báo cáo JaCoCo của test này:

- `CheckoutQuoteService` được thực thi và có nhiều nhánh được bao phủ.
- `DiscountPolicy` thật được thực thi ở cả hai hạng `VIP` và `REGULAR`.
- `CustomerTierPort` và `ShippingFeePort` là interface mock; test **không thực thi implementation adapter**.
- `verify(...)` có thể bảo đảm tương tác thuộc hợp đồng, nhưng không tăng coverage code của adapter.

**Đừng kỳ vọng 100% branch coverage chỉ từ bốn test này.** Chúng chưa bao phủ tất cả trường hợp: `null` tier, nhiều dạng input sai, ranh giới tính phần lẻ và overflow. Đây là ví dụ để quan sát quan hệ giữa chạy code thật và công cụ đo coverage, không phải suite hoàn chỉnh.

## 5. Tách “code không chạy” khỏi “agent không ghi được dữ liệu”

Hai hiện tượng có vẻ giống nhau trên dashboard nhưng cần hướng giải quyết khác:

### Trường hợp A — Mock đúng, adapter coverage 0%

```java
when(shippingPort.feeFor("HCM")).thenReturn(15_000L);

CheckoutQuote quote = service.quote("C-VIP", "HCM", 200_000L);

verify(shippingPort).feeFor("HCM");
```

Nếu lớp `HttpShippingFeeAdapter` không được tạo/chạy trong test, JaCoCo không thể đánh dấu những dòng trong adapter là đã thực thi. **Không phải xung đột JaCoCo–Mockito.** Muốn test adapter, tạo adapter thật và dùng HTTP test server/mock server phù hợp để kiểm tra URI, status, JSON.

### Trường hợp B — Service thật đã chạy nhưng báo cáo vẫn 0%

Nếu `CheckoutQuoteService.quote(...)` đã được JUnit gọi thật, assertions chạy qua các nhánh, nhưng báo cáo lại hiển thị **0% cho chính SUT**, lúc đó nên điều tra cấu hình thu thập/report:

- JVM chứa test có được khởi động với JaCoCo agent không?
- Test có chạy trong một JVM fork khác không được instrument không?
- Có file execution data từ phiên chạy này không?
- Task tạo report có thực sự phụ thuộc task chạy test không?
- Report đang đọc **class files đúng build** và data từ đúng module/variant không?
- Có exclude filter bỏ class/package cần đo không?
- Có xóa hoặc ghi đè file `.exec` sau khi chạy test không?
- Nếu dùng offline instrumentation, có đang đem class files đã biến đổi cho bước report sai cách không?
- Có lỗi class id mismatch, transform hoặc hỗ trợ JDK trên log không?

**Quy tắc:** Trước khi kết luận hai agent “đánh nhau”, cần một phép thử tối thiểu có **class thật không mock** đang chạy nhưng vẫn không được JaCoCo ghi. Đó mới là bằng chứng hữu ích cho vấn đề instrumentation hoặc report.

## 6. Mock thông thường, spy, static mock: coverage khác nhau thế nào?

| Kiểu test double | Method implementation thật có chạy? | Ý nghĩa với JaCoCo |
| --- | --- | --- |
| `mock(Repository.class)` và `thenReturn(...)` | Thường **không** | Chỉ SUT gọi mock có thể được cover |
| `@Mock` với `verify(...)` | Không chạy body collaborator chỉ vì verification | `verify` không thay coverage |
| `spy(realObject)`, gọi method không stub | **Có**, nếu method chạy thật | Code real method có thể được cover |
| `doReturn(...).when(spy).method(...)` | Body method bị stub **không** chạy lúc invocation | Không tự tăng coverage của method ấy |
| `mockStatic(Utility.class)` và stub static method | Body method được stub không chạy theo cách thật | Không coi static mock là test logic utility |
| `mockConstruction(Client.class)` | Constructor được mock/chặn thay vì khởi tạo thật theo cơ chế Mockito | Không chứng minh constructor thật/transport đã chạy |

Ví dụ:

```java
DiscountPolicy realPolicy = new DiscountPolicy();
assertEquals(20_000L,
        realPolicy.discountVnd(200_000L, CustomerTier.VIP));
```

Test này chạy policy thật. Còn:

```java
DiscountPolicy policyMock = mock(DiscountPolicy.class);
when(policyMock.discountVnd(200_000L, CustomerTier.VIP))
        .thenReturn(20_000L);

assertEquals(20_000L,
        policyMock.discountVnd(200_000L, CustomerTier.VIP));
```

chỉ khẳng định Mockito trả đúng giá trị được stub; nó **không chứng minh** thuật toán chiết khấu của `DiscountPolicy` được chạy. Nếu người học mong policy coverage tăng, cách sửa không phải thay agent mà là dùng **object thật** và assertion từ yêu cầu.

### 6.1. Spy là ngoại lệ cần giải thích chính xác

```java
DiscountPolicy spyPolicy = spy(new DiscountPolicy());
assertEquals(20_000L,
        spyPolicy.discountVnd(200_000L, CustomerTier.VIP));
```

Nếu không stub, spy thực thi method thật và JaCoCo có thể ghi nhận code đó. Nhưng spy không phải phương pháp ưu tiên để “lấy coverage”; dùng object thật đơn giản hơn.

Với spy, `when(spy.method()).thenReturn(...)` có thể **gọi real method ngay lúc cấu hình**, gây side effect và tạo coverage ngoài dự kiến. Nếu bắt buộc stub spy, cân nhắc:

```java
doReturn(20_000L)
        .when(spyPolicy).discountVnd(200_000L, CustomerTier.VIP);
```

Khi đó không dùng kết quả test để kết luận method tính toán thật đã được kiểm chứng. Việc coverage tăng do gọi thật **trong setup** cũng không bảo đảm assertion đủ nhạy với bug.

## 7. Điều gì có thể xung đột thật giữa các Java agent?

JaCoCo và Mockito/Byte Buddy đều có thể tham gia vào **instrumentation**. Tùy loại mock và cấu hình, một class có thể:

1. Được JaCoCo thêm probe khi JVM nạp class.
2. Sau đó được Mockito inline/Byte Buddy **retransform** để chặn method invocation.
3. Hoặc đi qua một thứ tự biến đổi khác khi test JVM khởi động.

Phần lớn cấu hình được hỗ trợ của các phiên bản hiện đại có thể cùng chạy bình thường. Tuy vậy, khi nâng phiên bản JDK, compiler, agent hoặc chọn offline instrumentation, có thể có lỗi liên quan tới giới hạn bytecode/transformer.

Các loại triệu chứng cần xem log:

- `MockitoInitializationException` hoặc thông báo không thể khởi tạo inline mock maker.
- `Could not modify all classes ...` / không thể mock class do instrument hoặc retransform thất bại.
- `Unsupported class file major version`, `IllegalClassFormatException`, `VerifyError`.
- Cảnh báo hoặc lỗi liên quan tới dynamic agent attach trên JDK mới.
- JaCoCo report lỗi class id mismatch hoặc không tương ứng class files.
- Test được chạy nhưng execution data rỗng, thiếu hoặc không được report đọc.

**Không phải mọi lỗi trên đều do JaCoCo kết hợp Mockito.** Ví dụ “unsupported class file version” thường liên quan **phiên bản công cụ không hỗ trợ bytecode JDK hiện tại**. Phải đọc nguyên nhân và phiên bản trong log trước khi đổi agent order.

### 7.1. Tại sao thứ tự agent không phải “thuốc chữa” chung?

`-javaagent` được JVM nạp trong quá trình khởi động, nhưng công cụ có thể đăng ký transformer, nạp class và retransform ở các thời điểm khác nhau. Vì vậy, việc đổi vị trí hai `-javaagent` có thể thay kết quả trong một tổ hợp cụ thể, nhưng:

- không sửa được việc **code thật bị mock**,
- không sửa được report trỏ nhầm module,
- không sửa được phiên bản Byte Buddy/JaCoCo không tương thích JDK,
- và không bảo đảm mọi class đã được biến đổi lại đúng cách.

Thứ tự instrument chỉ nên được điều tra **sau** khi đã xác minh phạm vi test, versions, startup options và thu thập execution data.

## 8. Java 21 và cảnh báo Mockito tự attach agent

Từ JDK 21, JEP 451 đưa ra cảnh báo về **dynamic agent loading** để chuẩn bị cho việc hạn chế attach động trong tương lai. Trên các tổ hợp Java/Mockito/Byte Buddy nhất định, khi test tạo mock dùng inline maker, log có thể xuất hiện cảnh báo kiểu:

```text
WARNING: A Java agent has been loaded dynamically (...)
WARNING: Dynamic loading of agents will be disallowed
         by default in a future release.
```

Đây là thông điệp minh họa, không phải nguyên văn bắt buộc của mọi phiên bản. **Cảnh báo không đồng nghĩa JaCoCo làm sai coverage** hoặc test đang thất bại; nó cho biết một agent đã được đưa vào JVM sau khi JVM khởi động.

Giải pháp dài hạn theo hướng dẫn Mockito trên JDK mới là **cấu hình Mockito như một startup Java agent**, thay vì phụ thuộc vào khả năng tự attach động ở môi trường chạy test:

```text
java -javaagent:/path/to/mockito-core.jar ...
```

Trong build thực tế phải dùng đúng file jar Mockito có hỗ trợ entry point agent của **phiên bản được chọn**. Ví dụ dòng lệnh ở trên chỉ diễn tả cú pháp, không phải một lệnh đầy đủ để chạy project.

### 8.1. Đừng nhầm cờ cho phép attach với cấu hình startup

Một số tài liệu nhắc tới `-XX:+EnableDynamicAgentLoading`. Cờ này liên quan quyền/khả năng **load agent động** của JVM, tùy JDK; nó **không tương đương** với khởi tạo Mockito bằng `-javaagent` lúc startup, không tự khắc phục thiếu dependency/bytecode incompatibility, và không làm test được đo coverage đúng hơn.

Không nên áp dụng một JVM flag lạ cho toàn bộ môi trường CI chỉ để che cảnh báo. Hãy ghi rõ:

1. JVM test đang chạy JDK nào?
2. Mockito và Byte Buddy thuộc phiên bản nào?
3. Mock maker nào đang được sử dụng?
4. Mockito agent đã được cấp ở startup chưa?
5. JaCoCo agent đã được cấp cho **cùng JVM thực thi test** chưa?

Một môi trường Java không hỗ trợ attach hoặc bị khóa chính sách bảo mật có thể **thực sự thất bại** nếu inline mocking yêu cầu instrumentation mà không được cấp trước. Đây là lỗi môi trường cần xử lý có chủ đích, không phải lỗi của một assertion Mockito.

## 9. Cấu hình Gradle: JaCoCo và Mockito agent trong JVM test

Ví dụ dưới đây dành cho **Gradle Groovy DSL** ở một module Java có JUnit Jupiter. Mục tiêu là chỉ rõ: JaCoCo do Gradle JaCoCo plugin quản lý, còn Mockito agent được đưa vào JVM test qua `jvmArgs`.

```groovy
plugins {
    id 'java'
    id 'jacoco'
}

repositories {
    mavenCentral()
}

// Ví dụ giả định các phiên bản tương thích được truyền qua gradle.properties
// hoặc -P: mockitoVersion, junitVersion, jacocoVersion.
def mockitoVersion = providers.gradleProperty("mockitoVersion").get()
def junitVersion = providers.gradleProperty("junitVersion").get()

configurations {
    mockitoAgent
}

dependencies {
    testImplementation(
            "org.junit.jupiter:junit-jupiter:" + junitVersion)
    testImplementation(
            "org.mockito:mockito-core:" + mockitoVersion)
    testImplementation(
            "org.mockito:mockito-junit-jupiter:" + mockitoVersion)

    // Chỉ cần chính jar Mockito cho tùy chọn -javaagent.
    // Byte Buddy vẫn đến từ dependency runtime/test thông thường.
    mockitoAgent("org.mockito:mockito-core:" + mockitoVersion) {
        transitive = false
    }
}

jacoco {
    toolVersion = providers.gradleProperty("jacocoVersion").get()
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()

    // Mockito nhận Instrumentation ngay từ khi JVM test khởi động.
    jvmArgs("-javaagent:" +
            configurations.mockitoAgent.singleFile.absolutePath)
}

tasks.named('jacocoTestReport') {
    dependsOn(tasks.named('test'))
    reports {
        html.required = true
        xml.required = true
    }
}
```

**Điều kiện của ví dụ:**

- Project phải cung cấp ba thuộc tính phiên bản thực tế và tương thích (`mockitoVersion`, `junitVersion`, `jacocoVersion`). Đoạn cấu hình không tự chọn version hiện hành.
- Đây là một ví dụ module Java đơn giản, không phải cấu hình bắt buộc cho mọi multi-project build.
- Mockito `mockito-core` trên test classpath vẫn cần các dependency runtime mà nó khai báo, bao gồm Byte Buddy thích hợp; cấu hình `mockitoAgent` bỏ dependency bắc cầu **chỉ để lấy một agent jar**.
- Plugin `jacoco` cấu hình JaCoCo cho các task test được hỗ trợ; **không cần tự gắn thêm một JaCoCo jar bất kỳ bằng `jvmArgs`** khi plugin đã quản lý agent.
- Task report cần đọc dữ liệu từ task test; một report task chạy đơn lẻ trước test có thể chưa có execution data.
- Nếu có nhiều task như `integrationTest`, cần cấu hình và tổng hợp execution data đúng task; không mặc định báo cáo `jacocoTestReport` đã gộp toàn bộ các JVM.

Với dự án có version catalog hoặc Spring dependency management, hãy điều chỉnh dependency notation theo project thay vì tạo **hai phiên bản Mockito khác nhau** cho testImplementation và agent.

### 9.1. Quy trình kiểm tra trên Gradle

Những lệnh minh họa thường được chạy ở module/build root phù hợp:

```text
./gradlew clean test jacocoTestReport
```

Trên Windows, có thể sử dụng `gradlew.bat`. Đọc:

- Kết quả từng test của JUnit.
- Log JVM test về agent/Byte Buddy.
- File execution data do plugin cấu hình và báo cáo HTML/XML.
- Source/class files tương ứng với lần build vừa chạy.

Trong bài viết này **không thực thi lệnh Gradle**. Các con số hoặc trạng thái chạy test, nếu có trong ví dụ, chỉ là kỳ vọng để bạn tự kiểm chứng khi triển khai.

## 10. Cấu hình Maven: đừng ghi đè `argLine` của JaCoCo

Với Maven, một lỗi điển hình là plugin JaCoCo thiết lập JVM argument vào property `argLine` nhưng cấu hình `maven-surefire-plugin` lại **ghi đè toàn bộ** bằng một chuỗi agent khác. Khi đó test vẫn chạy nhưng JaCoCo không được cấp cho JVM test.

Phần cấu hình sau chỉ minh họa ý tưởng phối hợp với **Maven Surefire** (không phải một `pom.xml` đầy đủ):

```xml
<properties>
    <!-- Dùng giá trị version tương thích do project quản lý. -->
    <mockito.version>VERSION_CHON_TRONG_DU_AN</mockito.version>
    <argLine></argLine>
</properties>

<build>
    <plugins>
        <plugin>
            <groupId>org.jacoco</groupId>
            <artifactId>jacoco-maven-plugin</artifactId>
            <executions>
                <execution>
                    <goals>
                        <goal>prepare-agent</goal>
                    </goals>
                </execution>
                <execution>
                    <id>report</id>
                    <phase>verify</phase>
                    <goals>
                        <goal>report</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>

        <plugin>
            <groupId>org.apache.maven.plugins</groupId>
            <artifactId>maven-surefire-plugin</artifactId>
            <configuration>
                <!-- @{argLine}: late evaluation của property JaCoCo. -->
                <argLine>@{argLine} "-javaagent:${settings.localRepository}/org/mockito/mockito-core/${mockito.version}/mockito-core-${mockito.version}.jar"</argLine>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Giải thích:

- `jacoco:prepare-agent` chuẩn bị tùy chọn agent phù hợp và thường ghi vào Maven property `argLine`.
- Surefire sử dụng cú pháp **late property evaluation** `@{argLine}` để giữ phần agent JaCoCo khi chạy JVM fork.
- Cùng `argLine` bổ sung Mockito startup agent với jar tương ứng phiên bản.
- `<argLine></argLine>` cho phép tránh một số lỗi về property chưa được thiết lập nếu JaCoCo không chạy; trong dự án thực tế còn phải xem các plugin khác có sử dụng chung property không.
- Dependency Mockito/Byte Buddy/JUnit, phiên bản plugin, repository, cấu hình fork, và cách tải jar phải được hoàn thiện theo build của dự án. Đường dẫn từ Maven local repository ở đây là ví dụ thông dụng, không nên coi đúng cho mọi môi trường (mirror, offline repository hoặc packaging đặc biệt).
- Không hardcode một đường dẫn jar từ máy cá nhân vào CI.

Nếu dự án dùng Maven Failsafe cho integration test, đó là một JVM/task khác: cần cấu hình execution data và report tương ứng. Không kết luận coverage của integration test sẽ tự xuất hiện trong JaCoCo report của unit-test-only phase.

### 10.1. Quy tắc phối hợp `argLine`

| Cấu hình | Kết quả có thể xảy ra | Điều cần làm |
| --- | --- | --- |
| Surefire dùng `@{argLine}` và thêm Mockito agent | Giữ phần JaCoCo + Mockito startup agent | Kiểm tra cả hai hiện diện trong JVM thực |
| Surefire hardcode `argLine` chỉ cho Mockito | JaCoCo có thể bị loại khỏi lệnh chạy test | Bổ sung cơ chế giữ JaCoCo argLine |
| JaCoCo chỉ chạy `report`, không có `prepare-agent`/data | Thiếu dữ liệu thực thi | Cấu hình agent ở giai đoạn test |
| Build chạy Surefire và Failsafe nhiều fork | Dữ liệu phân tán qua JVM/task | Thu thập/gộp đúng execution data |

Không sửa báo cáo coverage bằng cách ép tỷ lệ lên 100% hoặc tự tạo file `jacoco.exec` rỗng. Phải bảo đảm JVM thật sự ghi được dữ liệu.

## 11. Một thử nghiệm có kiểm soát để phân lập lỗi agent

Khi CI bị lỗi chỉ lúc bật JaCoCo, thay vì tắt ngẫu nhiên plugin, hãy làm một ma trận đối chứng trên **cùng một JDK, cùng dependency set**:

| Lượt | Kiểu test | JaCoCo | Mockito inline có tham gia? | Mục tiêu |
| --- | --- | --- | --- | --- |
| A | JUnit thuần gọi `DiscountPolicy` thật | Bật | Không cần mock | Kiểm tra JaCoCo đo được class thật |
| B | JUnit + Mockito mock interface `CustomerTierPort` | Bật | Tùy mock maker | Kiểm tra SUT thật + mock cơ bản |
| C | Mockito mock final/static trong phạm vi hẹp | Bật | Có | Kiểm tra transform/retransform khi cùng JaCoCo |
| D | Cùng test C | Tắt riêng JaCoCo trong một lượt chẩn đoán | Có | So sánh có phải tương tác giữa agent hay không |
| E | Cùng test C | Bật | Mockito agent khởi tạo ở startup | Kiểm tra vấn đề dynamic attach |

**Cách đọc kết quả:**

- A cũng không tạo coverage → điều tra JaCoCo/build/report trước, chưa quy lỗi Mockito.
- A, B ổn; C lỗi khi bật JaCoCo nhưng D ổn → có tín hiệu để điều tra khả năng tương thích agent/instrumentation hoặc kiểu mock đặc biệt.
- C lỗi cả khi tắt JaCoCo → có thể chính inline mocking/JDK/Byte Buddy hoặc kiểu class không hỗ trợ, chưa chứng minh xung đột agent.
- C thành công nhưng báo cáo thiếu lớp thật đã chạy → kiểm tra paths, filters, class id và execution data.
- E giải quyết lỗi attach → ghi nhận cấu hình startup agent trong build thay vì dựa vào trạng thái JVM của máy cá nhân.

Ma trận này là **kế hoạch chẩn đoán**, không khẳng định một tổ hợp cụ thể chắc chắn lỗi. Chỉ tắt JaCoCo tạm thời để phân lập; sau khi tìm nguyên nhân phải bật lại coverage nếu đó là yêu cầu của pipeline.

### 11.1. Test nhỏ cho static mocking, trong phạm vi hẹp

Khi cần kiểm tra Mockito inline có hoạt động cùng agent coverage hay không, có thể thử một lớp tĩnh đơn giản:

```java
// src/main/java/com/example/checkout/LegacyFee.java
package com.example.checkout;

public final class LegacyFee {
    private LegacyFee() {}

    public static long calculate(long subtotalVnd) {
        return Math.multiplyExact(subtotalVnd, 10L) / 100L;
    }
}
```

```java
// src/test/java/com/example/checkout/LegacyFeeMockingTest.java
package com.example.checkout;

import org.junit.jupiter.api.Test;
import org.mockito.MockedStatic;
import org.mockito.Mockito;

import static org.junit.jupiter.api.Assertions.assertEquals;

class LegacyFeeMockingTest {
    @Test
    void scopedStaticMockAndRealMethodAreDistinct() {
        try (MockedStatic<LegacyFee> mocked =
                     Mockito.mockStatic(LegacyFee.class)) {
            mocked.when(() -> LegacyFee.calculate(100L))
                    .thenReturn(7L);

            // Đây là giá trị do Mockito stub, không phải công thức thật.
            assertEquals(7L, LegacyFee.calculate(100L));
        }

        // Ngoài scope, method thật được chạy.
        assertEquals(10L, LegacyFee.calculate(100L));
    }
}
```

Test này có hai mục tiêu riêng:

1. Xác minh Mockito có thể **mở/đóng phạm vi static mocking** trong JVM test.
2. Phân biệt method bị stub với method thật khi quan sát coverage.

Khi đọc báo cáo JaCoCo cho `LegacyFee.calculate(...)`, **lời gọi ngoài scope mới là bằng chứng method thật chạy**. Không được coi `mocked.when(...)` hoặc assertion trả 7 là test công thức 10%.

`MockedStatic` phải được đóng bằng `try-with-resources`; static mocking có phạm vi theo thread tạo mock và có thể ảnh hưởng các lời gọi trên thread đó nếu không đóng đúng cách. Test chạy song song hoặc code đa luồng cần thiết kế thêm cơ chế kiểm soát phạm vi, không dựa vào static mock toàn cục.

## 12. Chẩn đoán JaCoCo báo sai class hoặc class id mismatch

Một báo cáo thiếu coverage không nhất thiết do JaCoCo probe không hoạt động. JaCoCo còn cần **khớp execution data với class bytes được dùng để dựng báo cáo**.

Ví dụ quá trình sai:

1. Test được chạy trên class build A và ghi execution data.
2. Sau đó CI compile lại code thành class build B hoặc dùng instrumentation khác.
3. Report dùng class B nhưng đọc execution data từ A.
4. Class ID không khớp; coverage có thể vắng mặt hoặc báo lỗi/mismatch.

Nguyên tắc bảo trì:

- Giữ test, execution data và class files trong cùng một build có dấu vết rõ.
- Không lấy `jacoco.exec` từ một branch/build rồi ghép tùy ý với class files khác.
- Nếu dùng **offline instrumentation** (JaCoCo biến đổi class trước khi chạy), phải tuân thủ quy trình dùng original class files khi dựng report; tránh tự instrument lại class đã offline-instrument hoặc để agent online chồng lên mà không có cấu hình được hỗ trợ.
- Xác nhận các bước shading, bytecode enhancement, obfuscation hoặc code generation có làm đổi class bytes không.
- Với multi-module, báo cáo tổng hợp cần execution data và class directories tương ứng từng module.

Đừng nhầm một class ID mismatch với `WantedButNotInvoked` của Mockito. Chúng thuộc hai hệ thống khác nhau: **coverage data mapping** và **interaction verification**.

## 13. Bộ câu hỏi chẩn đoán theo triệu chứng

| Triệu chứng | Khả năng nguyên nhân | Kiểm tra đầu tiên | Cách xử lý theo bằng chứng |
| --- | --- | --- | --- |
| Adapter 0%, service có coverage | Adapter bị mock, không chạy | Có tạo adapter thật trong test không? | Thêm adapter test riêng nếu cần |
| Service thật chạy nhưng report 0% | JaCoCo agent/data/report sai | Test JVM có JaCoCo agent? Exec data có mới? | Sửa cấu hình test/report |
| Mockito không mock được final/static | Inline mock maker/Instrumentation/Byte Buddy lỗi | Stack trace và JDK/version | Đồng bộ version, cấp startup agent nếu phù hợp |
| Cảnh báo dynamic agent loading trên Java 21+ | Agent được attach sau JVM startup | Log JVM và mockito agent startup | Cấu hình `-javaagent` chính thức |
| Chỉ lỗi khi có JaCoCo và static mock | Có thể là vấn đề transformer/retransform | Ma trận test A–E, class/agent versions | Nâng phiên bản tương thích, giảm phạm vi mock, phân lập |
| `Unsupported class file major version` | Agent/tool chưa hỗ trợ bytecode JDK | Phiên bản JaCoCo, Mockito, Byte Buddy, JDK | Nâng tool theo compatibility matrix |
| Test xanh nhưng report không có class mới | Exclude/filter/report input sai | Report scope/classDirectories | Sửa include/exclude và source sets |
| Coverage thay đổi sau refactor dù test xanh | Code paths thực thi thay đổi, hoặc report mapping | Diff code và class files | Xem branch behavior, không ép score |
| Report build trước khác report build sau | Dữ liệu/class file stale hoặc task cache | Dùng clean build để đối chứng | Đồng bộ artifact/build stages |
| Coverage thiếu integration tests | Task/fork/source sets khác | JaCoCo có gắn với integrationTest không? | Cấu hình thu thập/gộp data |
| Test pass khi chạy IDE, fail ở Gradle/CI | JVM args/JDK/classpath không giống | So sánh JDK, fork, agent options | Chuẩn hóa test runtime |
| Test chỉ verify mock nhưng policy không cover | Code policy chưa chạy | Policy có bị mock/spy stub không? | Dùng policy thật, assert độc lập |

### 13.1. Đọc log theo thứ tự hữu ích

1. Xác nhận **test JVM thực tế** (không chỉ JDK của Gradle daemon hoặc Maven process).
2. Kiểm tra Mockito, Byte Buddy, JaCoCo, JUnit và phiên bản plugin build.
3. Kiểm tra có `-javaagent` nào khi test JVM khởi động; so sánh với cấu hình dự kiến.
4. Đọc **nguyên nhân gốc** trong stack trace, không dừng ở lỗi wrapper `MockitoException`.
5. Chạy phép thử đối chứng không mock (`DiscountPolicy`), mock interface, rồi final/static.
6. Nếu test chạy xanh nhưng số liệu sai, kiểm tra file execution data, class ID, excludes và report task.
7. Ghi nhận phiên bản/cách sửa để tránh lỗi tái xuất khi nâng JDK hoặc dependency.

Không in hàng loạt JVM properties hoặc environment variables chứa token/secret vào log CI chỉ để chẩn đoán agent. Chỉ thu thập thông tin JVM flags, classpath/version và báo cáo cần thiết đã được phép.

## 14. Coverage cao không thay thế chất lượng assertion

Ngay cả khi JaCoCo đo đúng 100% line coverage ở một method, test vẫn có thể yếu:

```java
when(tierPort.tierOf("C-VIP")).thenReturn(CustomerTier.VIP);
CheckoutQuote result = service.quote("C-VIP", "HCM", 200_000L);
assertNotNull(result);  // Quá yếu nếu yêu cầu là tính đúng phí.
```

Để bắt lỗi “bỏ xử lý giảm giá”, test cần expected độc lập:

```java
assertEquals(
        new CheckoutQuote(200_000L, 20_000L, 15_000L, 195_000L),
        result);
```

Và để kiểm tra một side effect bắt buộc ở ranh giới, dùng `verify(...)` với đối số cụ thể nếu hợp đồng cần. Nhưng đừng tăng coverage bằng cách:

- stub mọi nhánh rồi verify tất cả interaction,
- tạo mock cho chính SUT,
- ép spy gọi real method trong setup chỉ để tăng số dòng,
- hoặc viết assertion khớp đúng giá trị do mock trả mà không chạy logic miền.

**Coverage là số đo đường thực thi; mutation testing, expected output độc lập và review hợp đồng giúp đánh giá độ nhạy của test với lỗi.** Khi hai agent cùng chạy, mục tiêu vẫn là code thật được kiểm thử đúng hành vi, không phải làm mọi lớp hiển thị 100%.

## 15. Thực hành bảo trì khi nâng JDK, Mockito hoặc JaCoCo

Một quy trình nâng phiên bản có kiểm soát:

1. **Lưu baseline:** JDK test hiện tại, Mockito/Byte Buddy/JaCoCo versions, JVM flags, test pass rate và coverage report của branch chuẩn.
2. **Nâng theo bộ tương thích:** Kiểm tra release notes và hỗ trợ bytecode của cả JaCoCo lẫn Byte Buddy/Mockito cho JDK mục tiêu. Tránh vô tình có nhiều phiên bản Byte Buddy do dependency conflict.
3. **Chạy smoke tests:** JUnit thuần với policy thật; Mockito mock interface; final/static mocking nếu project có sử dụng.
4. **Kiểm tra khởi tạo agent:** Trên JDK yêu cầu startup instrumentation, cấu hình Mockito `-javaagent` có chủ đích và giữ JaCoCo agent.
5. **Chạy đầy đủ:** Các task test, coverage report, kiểm tra excludes, class directories và execution data sau clean build.
6. **So sánh có ngữ cảnh:** Coverage tăng/giảm do thêm code, đổi logic hay thay scope report? Không kết luận chỉ dựa trên tỷ lệ tổng.
7. **Ghi rõ cấu hình trong build:** Không dựa vào biến môi trường hoặc IDE cá nhân mà CI không có.
8. **Giữ test bền với refactor:** Test kiểm tra kết quả và tương tác thuộc hợp đồng; không verify mọi method nội bộ chỉ để tăng số liệu.

Nếu một phiên bản công cụ gặp lỗi không tương thích, ưu tiên nâng lên phiên bản được duy trì và hỗ trợ JDK hiện tại. Chỉ cân nhắc workaround như đổi mock maker hoặc bỏ static mocking sau khi đánh giá tác động lên test; không tắt coverage/strictness một cách lâu dài để che lỗi.

## 16. Bài tập thực hành

1. **Đọc coverage đúng tầng.** Mock `ShippingFeePort` rồi gọi `CheckoutQuoteService.quote(...)`. Vì sao JaCoCo có thể ghi coverage cho service nhưng không ghi cho `HttpShippingFeeAdapter`?
2. **Đối chứng không Mockito.** Viết một JUnit test gọi `new DiscountPolicy().discountVnd(200_000L, VIP)`. Nếu JaCoCo vẫn báo 0% cho policy, bạn sẽ kiểm tra những gì trước?
3. **Mock sai mục tiêu.** Thay `new DiscountPolicy()` bằng `mock(DiscountPolicy.class)`, stub giảm giá 20.000 VND rồi xem test có còn chạy logic thật không. Nêu nguy cơ false confidence.
4. **Final/static mocking.** Dùng scoped `MockedStatic<LegacyFee>` rồi gọi method thật ngoài scope. Chỉ ra invocation nào kiểm thử công thức thật và vì sao scope phải đóng.
5. **Phân biệt lỗi agent.** Một test không mock chạy được nhưng test static mock thất bại với lỗi Byte Buddy. Lập ma trận thử với JaCoCo bật/tắt và Mockito startup agent để xác định nguyên nhân.
6. **Java 21 dynamic attach.** Đọc cảnh báo dynamic agent trong log; giải thích khác biệt giữa startup `-javaagent` và attach runtime. Vì sao cảnh báo không tự chứng minh JaCoCo coverage sai?
7. **Gradle.** Viết cấu hình JaCoCo plugin và một `mockitoAgent` configuration dùng cùng Mockito version. Chỉ ra task chạy test và task report, tránh gắn JaCoCo agent hai lần.
8. **Maven.** Cho `jacoco:prepare-agent` thiết lập property `argLine` nhưng Surefire thay bằng chuỗi chỉ có Mockito. Sửa bằng late evaluation và giải thích vì sao execution data có thể thiếu.
9. **Đọc class ID mismatch.** Một job thu thập JaCoCo data từ build A nhưng report dùng class files build B. Giải thích tại sao report không thể ánh xạ probe chính xác.
10. **Multi-module.** Có unit test và integration test chạy ở hai JVM/task. Lập danh sách execution data/class directories cần tổng hợp; vì sao chỉ report của unit test không đại diện cả module?
11. **Coverage và mutation.** Tạo test `assertNotNull(...)` rồi thay logic giảm giá thành luôn 0. Nếu test vẫn xanh dù coverage dòng cao, bổ sung assertion nào?
12. **Refactor an toàn.** Đổi cách `DiscountPolicy` thực hiện phép tính nhưng giữ kết quả cho mọi input hợp lệ. Test nên tiếp tục xanh; giải thích vì sao `verify(policy).discountVnd(...)` không cần thiết nếu policy là object thật.

### Checklist tự đánh giá

- [ ] Tôi phân biệt Mockito verification với JaCoCo execution coverage.
- [ ] Tôi hiểu mock/stub thường không chạy method implementation thật của collaborator.
- [ ] Tôi biết JaCoCo và Mockito/Byte Buddy có thể cùng sử dụng JVM instrumentation.
- [ ] Tôi không kết luận xung đột agent chỉ vì adapter bị mock có 0% coverage.
- [ ] Tôi biết tạo đối chứng có JUnit thuần và code thật khi điều tra JaCoCo.
- [ ] Tôi xác định đúng test JVM, startup `-javaagent` và versions.
- [ ] Tôi hiểu cảnh báo Java 21 dynamic attach và lựa chọn startup agent có chủ đích.
- [ ] Tôi biết cách giữ JaCoCo `argLine` khi thêm Mockito agent trong Maven.
- [ ] Tôi biết Gradle JaCoCo plugin thường tự quản lý JaCoCo agent cho task test.
- [ ] Tôi kiểm tra execution data, class id, class directories và excludes trước khi sửa code.
- [ ] Tôi dùng mock port để cô lập I/O, giữ logic miền thật và expected độc lập.
- [ ] Tôi xem coverage là thông tin hỗ trợ, không là bằng chứng duy nhất của chất lượng test.

**Ghi nhớ:** Mockito và JaCoCo có thể cùng tham gia vào JVM test bằng cơ chế instrumentation, nhưng chúng đo/điều khiển **hai khía cạnh khác nhau**. Mockito mô phỏng và xác minh tương tác; JaCoCo quan sát **bytecode thật được thực thi**. Khi coverage bất thường, trước tiên hãy hỏi **code thật có chạy hay đã bị mock?**, sau đó mới điều tra **agent startup, phiên bản JDK/Byte Buddy/JaCoCo, execution data và class files của báo cáo**. Xây dựng đối chứng tối thiểu, sửa cấu hình theo bằng chứng và giữ assertion gắn với hợp đồng nghiệp vụ sẽ giúp test ổn định qua các lần refactor và nâng cấp công cụ.
