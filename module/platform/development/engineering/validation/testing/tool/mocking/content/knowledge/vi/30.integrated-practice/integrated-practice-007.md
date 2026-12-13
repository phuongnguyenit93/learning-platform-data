# Kiểm thử thành phần Spring bằng mock bean và đối chiếu với unit test

> **Chương:** Thực hành tổng hợp. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. Bài thực hành kết hợp JUnit Jupiter, Mockito và Spring Test để **kiểm tra một thành phần nghiệp vụ thật do Spring tạo**, trong khi thay các cổng phụ thuộc bằng mock bean. Người học sẽ viết hai bộ test cho cùng một `CheckoutService`: (1) **unit test thuần** tạo SUT bằng `new` và dùng `@Mock`, (2) **component test có ApplicationContext** dùng `@SpringJUnitConfig`, `@Autowired` và `@MockitoBean`. Sau đó đối chiếu phạm vi bằng chứng, vòng đời mock, strict stubbing, tốc độ, lỗi cấu hình và độ bền sau refactor. Toàn bộ ví dụ dùng Java 17; API `@MockitoBean` cần Spring Framework 6.2+ (thường đi kèm Spring Boot 3.4+).

## 1. Câu hỏi cần trả lời trước khi chọn kiểu test

Một service Spring có thể được test theo nhiều cách. Đừng bắt đầu bằng việc gắn `@SpringBootTest` cho mọi test chỉ vì production dùng Spring.

Có **hai câu hỏi khác nhau**:

1. **Logic nghiệp vụ của lớp có đúng không?** Với collaborator có thể inject qua constructor, thường chỉ cần `new CheckoutService(...)` và mock Mockito riêng cho test.
2. **Spring có thực sự dựng và nối các bean đúng không?** Khi cần kiểm tra bean definitions, `@Value`, qualifier hoặc các cơ chế Spring tham gia vào hành vi, cần một ApplicationContext phù hợp.

Trong bài này, **cùng một thành phần CheckoutService** được kiểm tra ở cả hai tầng. Unit test cung cấp `TaxPolicy` thật bằng constructor; component test yêu cầu **Spring tạo TaxPolicy từ một property**, tạo CheckoutService thật và thay InventoryPort/EventPublisher bằng các bean Mockito mock trong context.

| Tiêu chí | Unit test thuần | Component test với Spring |
| --- | --- | --- |
| SUT đang chạy | Lớp `CheckoutService` thật do test `new` | Bean `CheckoutService` thật do Spring tạo |
| Ai nối dependency? | Test gọi constructor | Spring container |
| Dependency giả | `@Mock` hoặc `Mockito.mock(...)` | `@MockitoBean` đăng ký/thay bean trong context |
| Nguồn cấu hình | Test tạo `new TaxPolicy(1000)` | Spring đọc `shop.tax-bps=1000` và gọi `@Bean` |
| Kiểm chứng được | Logic, output, side effect tới mock | Logic **và** cấu hình/wiring trong phạm vi context |
| Không tự chứng minh | Wiring Spring, DB/HTTP thật | DB/HTTP thật của collaborator đã bị mock |
| Chi phí | Ít setup, thường nhanh | Phải tạo hoặc dùng lại ApplicationContext |
| Cạm bẫy | Mock sai object, test lại stub | Load context quá rộng, mock nhầm bean, cache/parallel state |

**Nguyên tắc:** chọn **tầng nhẹ nhất đủ trả lời câu hỏi test**. Không nhầm một unit test nhiều Mockito mock với integration test, cũng không coi một Spring component test dùng mock bean là end-to-end test.

## 2. Mục tiêu học và tình huống nghiệp vụ

Ta xây một use case checkout đơn giản. Người mua gửi SKU, số lượng và đơn giá:

- SKU phải không rỗng và được bỏ khoảng trắng đầu/cuối.
- Số lượng và đơn giá phải lớn hơn 0.
- Service hỏi `InventoryPort` xem kho có đủ hàng không.
- Nếu thiếu hàng, ném `OutOfStockException` và **không trừ kho, không phát sự kiện**.
- Nếu đủ, service tính `subtotal = quantity × unitPriceCents`.
- Thuế tính bằng một `TaxPolicy` thật, ví dụ **1000 basis points = 10%**.
- Service tạo `CheckoutReceipt`, trừ hàng qua cổng kho, phát sự kiện qua cổng publisher và trả receipt.
- Nếu input không hợp lệ, không tương tác với dependency bên ngoài.

Test phải kiểm tra **kết quả nghiệp vụ trước**, sau đó xác minh interaction quan trọng như `deduct` và `publish`. Đừng verify từng getter hay bắt buộc mọi lời gọi nội bộ theo một thứ tự không được nêu trong contract.

### Ma trận hành vi sẽ kiểm tra

| Nhánh | Đầu vào / phản hồi dependency | Assertion chính | Interaction cần bảo vệ |
| --- | --- | --- | --- |
| Thành công | SKU `" PEN "`; 2 × 2.500 xu; kho có 5 | SKU `PEN`, subtotal `5.000`, tax `500`, total `5.500` | Trừ 2 sản phẩm, publish đúng receipt |
| Thiếu hàng | 4 sản phẩm, kho còn 1 | Ném `OutOfStockException` | Không `deduct`, không `publish` |
| Input sai | SKU chỉ chứa khoảng trắng | Ném `IllegalArgumentException` | Không gọi kho hoặc publisher |
| Spring wiring | Property `shop.tax-bps=1000` | Bean TaxPolicy tính 10% | Service nhận đúng mock bean từ context |
| Cấu hình thay đổi | Property `shop.tax-bps=500` | Thuế 5%, nếu viết test riêng với context config tương ứng | Không cần thay algorithm của SUT |

Không đưa giao dịch database hoặc gửi event thật vào unit/component test này. Những trách nhiệm của adapter cần contract/integration test riêng.

## 3. Mã production Java 17: giữ logic cần test chạy thật

Đặt file `src/main/java/training/springcomponent/CheckoutService.java`. Để ví dụ tự chứa, chỉ `CheckoutService` là `public`; những record/interface còn lại package-private trong cùng file. Dự án thực có thể tách mỗi type ra file riêng khi cần dùng bên ngoài package.

```java
package training.springcomponent;

import java.util.Objects;

record CheckoutCommand(String sku, int quantity, long unitPriceCents) {}

record CheckoutReceipt(
        String sku,
        int quantity,
        long subtotalCents,
        long taxCents,
        long totalCents
) {}

interface InventoryPort {
    int available(String sku);
    void deduct(String sku, int quantity);
}

interface CheckoutEventPublisher {
    void publish(CheckoutReceipt receipt);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Not enough stock for " + sku);
    }
}

final class TaxPolicy {
    private final int rateBasisPoints;

    TaxPolicy(int rateBasisPoints) {
        if (rateBasisPoints < 0 || rateBasisPoints > 10_000) {
            throw new IllegalArgumentException("Invalid tax rate");
        }
        this.rateBasisPoints = rateBasisPoints;
    }

    long taxFor(long subtotalCents) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        // Làm tròn xuống tới đơn vị xu trong ví dụ này.
        return Math.multiplyExact(
                subtotalCents, (long) rateBasisPoints
        ) / 10_000L;
    }
}

public final class CheckoutService {
    private final InventoryPort inventory;
    private final TaxPolicy taxPolicy;
    private final CheckoutEventPublisher publisher;

    public CheckoutService(
            InventoryPort inventory,
            TaxPolicy taxPolicy,
            CheckoutEventPublisher publisher
    ) {
        this.inventory = Objects.requireNonNull(inventory, "inventory");
        this.taxPolicy = Objects.requireNonNull(taxPolicy, "taxPolicy");
        this.publisher = Objects.requireNonNull(publisher, "publisher");
    }

    public CheckoutReceipt checkout(CheckoutCommand command) {
        if (command == null
                || command.sku() == null || command.sku().isBlank()
                || command.quantity() <= 0
                || command.unitPriceCents() <= 0) {
            throw new IllegalArgumentException("Invalid checkout");
        }

        String sku = command.sku().trim();
        if (inventory.available(sku) < command.quantity()) {
            throw new OutOfStockException(sku);
        }

        // Tính toàn bộ giá trị trước side effect để lỗi số học
        // không gây trừ kho hoặc phát sự kiện dở dang.
        long subtotal = Math.multiplyExact(
                command.unitPriceCents(),
                (long) command.quantity()
        );
        long tax = taxPolicy.taxFor(subtotal);
        long total = Math.addExact(subtotal, tax);

        CheckoutReceipt receipt = new CheckoutReceipt(
                sku, command.quantity(), subtotal, tax, total
        );

        inventory.deduct(sku, command.quantity());
        publisher.publish(receipt);

        return receipt;
    }
}
```

**Điều quan trọng về thiết kế:**

- `CheckoutService` **không** tự `new InventoryPort`, không gọi HTTP và không tạo Mockito mock.
- `TaxPolicy` là code thuần, có thể chạy thật trong cả hai tầng test.
- `Math.multiplyExact`/`addExact` làm lộ overflow thay vì âm thầm đưa ra tổng sai.
- Thứ tự trừ kho rồi publish chỉ minh họa use case; **không có transaction phân tán** bảo đảm tính nguyên tử nếu publish thất bại. Khi yêu cầu nhất quán kho–sự kiện, cần thiết kế giao dịch/outbox/idempotency và integration test.
- `InventoryPort` trả số lượng tồn mà test điều khiển; mock không chứng minh kho production đang có đúng số lượng.

## 4. Phụ thuộc test và phiên bản Spring cần biết

Với Spring Boot, một ví dụ Gradle Groovy DSL:

```groovy
dependencies {
    testImplementation("org.springframework.boot:spring-boot-starter-test")
}

tasks.withType(Test).configureEach {
    useJUnitPlatform()
}
```

Ví dụ trên giả định project đã dùng Spring Boot plugin hoặc BOM để quản lý phiên bản và có dependencies cho Spring context của ứng dụng. `spring-boot-starter-test` thường đưa vào JUnit Jupiter, Mockito và Spring Test; không cần khai báo lại từng version nếu BOM đang quản lý.

Bài sử dụng:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;
```

`@MockitoBean` thuộc **Spring Framework 6.2+**. Với Spring Boot 3.4+, API này được khuyến nghị thay cho annotation Spring Boot cũ:

```java
// Dành cho dự án legacy hỗ trợ @MockBean:
import org.springframework.boot.test.mock.mockito.MockBean;
```

`@MockBean` của Spring Boot đã bị deprecated từ Boot 3.4 để chuyển sang API Spring Test `@MockitoBean`. **Không thay import tùy tiện nếu dependency của dự án chưa hỗ trợ.** Kiểm tra version, BOM và quy ước của codebase trước khi copy code.

| Thành phần | Dùng trong bài | Vai trò |
| --- | --- | --- |
| JUnit Jupiter | `@Test`, `assertEquals`, `assertThrows` | Chạy test và kiểm tra kết quả |
| Mockito Core | `when`, `verify`, `never`, `any` | Stubbing và interaction verification |
| Mockito–JUnit Jupiter | `MockitoExtension`, `@Mock` | Vòng đời mock cho unit test thuần |
| Spring TestContext | `@SpringJUnitConfig`, `@TestPropertySource`, `@Autowired` | Tạo/cache context, inject bean vào test |
| Spring mock-bean override | `@MockitoBean` | Tạo hoặc thay bean bằng Mockito mock |
| Spring Configuration | `@Configuration`, `@Bean`, `@Value` | Tạo service/policy thật từ dependency và property |

**Không dùng `@SpringBootTest` khi một context nhỏ đã kiểm tra đủ wiring cần thiết.** Nếu phải kiểm tra auto-configuration, transaction proxy hay web/security thật, hãy chọn test context phù hợp với cơ chế đó, thay vì giả định context tối giản sẽ bao phủ mọi tính năng Spring.

## 5. Unit test thuần: @Mock + MockitoExtension, không tạo Spring context

Test đầu tiên chỉ hỏi: **logic CheckoutService có đúng khi các dependency phản hồi như đã định không?**

Đặt `src/test/java/training/springcomponent/CheckoutUnitTest.java`:

```java
package training.springcomponent;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class CheckoutUnitTest {

    @Mock
    InventoryPort inventory;

    @Mock
    CheckoutEventPublisher publisher;

    private CheckoutService sut;

    @BeforeEach
    void setUp() {
        // TaxPolicy thật, không phải mock.
        sut = new CheckoutService(
                inventory,
                new TaxPolicy(1_000),
                publisher
        );
    }

    @Test
    void thanhCongTinhThueTruKhoVaPhatSuKien() {
        CheckoutCommand command =
                new CheckoutCommand(" PEN ", 2, 2_500L);

        when(inventory.available("PEN")).thenReturn(5);

        CheckoutReceipt actual = sut.checkout(command);
        CheckoutReceipt expected = new CheckoutReceipt(
                "PEN", 2, 5_000L, 500L, 5_500L
        );

        // Assertion bảo vệ output nghiệp vụ trước.
        assertEquals(expected, actual);

        // Verification bảo vệ side effect ở ranh giới.
        verify(inventory).deduct("PEN", 2);
        verify(publisher).publish(expected);
    }

    @Test
    void thieuHangKhongTruKhoVaKhongPhatSuKien() {
        when(inventory.available("PEN")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(
                        new CheckoutCommand("PEN", 4, 2_500L)
                )
        );

        verify(inventory, never()).deduct(
                anyString(), anyInt()
        );
        verifyNoInteractions(publisher);
    }

    @Test
    void inputSaiBiChanTruocMoiDependency() {
        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand("  ", 2, 2_500L)
                )
        );

        verifyNoInteractions(inventory, publisher);
    }
}
```

### Kết luận chính xác từ unit test

Các test này kiểm tra **code Java thật của CheckoutService** với các phản hồi giả lập từ InventoryPort. Chúng phát hiện được:

- Quên trim SKU, tính sai subtotal/tax/total.
- Cho checkout khi thiếu hàng.
- Vẫn trừ kho hoặc publish trong nhánh lỗi.
- Truyền sai SKU/số lượng/receipt cho collaborator.

Nhưng chúng **không** xác nhận:

- Spring có bean `CheckoutService` hay không.
- Property `shop.tax-bps` có được đọc và chuyển thành `TaxPolicy` đúng không.
- Có hai bean `InventoryPort` làm Spring bị ambiguous hay không.
- Bean thực tế có bị proxy/qualifier khác làm wiring sai hay không.
- Database và publisher adapter thật hoạt động.

Điểm mạnh là test ngắn, cô lập và thường chạy nhanh vì không cần ApplicationContext. `@Mock` chỉ tạo mock cục bộ; nó không đăng ký một bean vào Spring.

## 6. Component test: Spring tạo service thật, @MockitoBean thay collaborator

Bây giờ kiểm tra thêm câu hỏi: **Spring có thể lắp CheckoutService từ `@Bean` và property không, trong khi InventoryPort và publisher được thay bằng mock bean?**

Ta dùng `@SpringJUnitConfig` để tạo **context nhỏ nhất đáp ứng mục tiêu**. Không cần khởi động toàn ứng dụng, datasource, web server hay scan mọi package.

### 6.1. File test đầy đủ

Đặt `src/test/java/training/springcomponent/CheckoutComponentTest.java`:

```java
package training.springcomponent;

import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.test.context.TestPropertySource;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.ArgumentMatchers.anyInt;
import static org.mockito.ArgumentMatchers.anyString;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@SpringJUnitConfig(CheckoutComponentTest.TestConfig.class)
@TestPropertySource(properties = "shop.tax-bps=1000")
class CheckoutComponentTest {

    @Configuration(proxyBeanMethods = false)
    static class TestConfig {

        @Bean
        TaxPolicy taxPolicy(
                @Value("${shop.tax-bps}") int basisPoints
        ) {
            return new TaxPolicy(basisPoints);
        }

        @Bean
        CheckoutService checkoutService(
                InventoryPort inventory,
                TaxPolicy taxPolicy,
                CheckoutEventPublisher publisher
        ) {
            return new CheckoutService(
                    inventory, taxPolicy, publisher
            );
        }

        // Trong ví dụ này không đăng ký InventoryPort/Publisher thật.
        // @MockitoBean ở test sẽ đưa hai bean mock vào context.
    }

    @Autowired
    CheckoutService sut;

    @Autowired
    TaxPolicy taxPolicy;

    @Autowired
    ApplicationContext context;

    @MockitoBean
    InventoryPort inventory;

    @MockitoBean
    CheckoutEventPublisher publisher;

    @Test
    void beanVaPropertyDuocNoiDung() {
        // Service là bean do Spring tạo, không phải test tự new.
        assertSame(sut, context.getBean(CheckoutService.class));

        // Hai field @MockitoBean trỏ tới các bean mock trong context.
        assertSame(inventory, context.getBean(InventoryPort.class));
        assertSame(
                publisher,
                context.getBean(CheckoutEventPublisher.class)
        );

        // Spring đã resolve shop.tax-bps=1000 thành TaxPolicy thật.
        assertEquals(500L, taxPolicy.taxFor(5_000L));
    }

    @Test
    void componentThanhCongTaoReceiptDung() {
        when(inventory.available("PEN")).thenReturn(5);

        CheckoutReceipt actual = sut.checkout(
                new CheckoutCommand(" PEN ", 2, 2_500L)
        );

        CheckoutReceipt expected = new CheckoutReceipt(
                "PEN", 2, 5_000L, 500L, 5_500L
        );

        assertEquals(expected, actual);
        verify(inventory).deduct("PEN", 2);
        verify(publisher).publish(expected);
    }

    @Test
    void componentThieuHangKhongCoSideEffect() {
        when(inventory.available("PEN")).thenReturn(1);

        assertThrows(
                OutOfStockException.class,
                () -> sut.checkout(
                        new CheckoutCommand("PEN", 4, 2_500L)
                )
        );

        verify(inventory, never()).deduct(
                anyString(), anyInt()
        );
        verifyNoInteractions(publisher);
    }

    @Test
    void componentInputSaiKhongChamCongNgoai() {
        assertThrows(
                IllegalArgumentException.class,
                () -> sut.checkout(
                        new CheckoutCommand(" ", 1, 1_000L)
                )
        );

        verifyNoInteractions(inventory, publisher);
    }
}
```

**Tại sao cấu hình này là component test chứ không phải unit test thuần?**

- `@SpringJUnitConfig` tích hợp `SpringExtension` với JUnit Jupiter và nạp context từ `TestConfig`.
- `@TestPropertySource` cung cấp property `shop.tax-bps`.
- `@Value` yêu cầu Spring chuyển property thành `int` cho bean `TaxPolicy`.
- `@Bean` tạo **TaxPolicy thật** và **CheckoutService thật**.
- `@MockitoBean` tạo hai mock bean theo kiểu `InventoryPort` và `CheckoutEventPublisher` để Spring inject chúng vào CheckoutService.
- `@Autowired` lấy đúng object đã nằm trong container. Test `beanVaPropertyDuocNoiDung` xác nhận identity của bean và property-driven behavior.

`@MockitoBean` mặc định có khả năng **tạo hoặc thay** một bean theo kiểu/tên được chọn. Vì `TestConfig` chưa đăng ký hai port, trường hợp trên minh họa khả năng tạo bean mock vào context. Ở ứng dụng có bean thật, `@MockitoBean` có thể thay thế bean tương ứng theo quy tắc override. Phân biệt điều này khi debug: một test tạo được bean mock không tự chứng minh production đã đăng ký bean thật.

### 6.2. Biểu thức @Value trong code

Trong source Java thực, annotation ở ví dụ là:

```java
@Value("${shop.tax-bps}")
```

Spring resolve chuỗi placeholder từ `@TestPropertySource`. Nếu thiếu property, context có thể thất bại khi tạo bean; đó là một lỗi **wiring/config**, không phải một assertion nghiệp vụ của CheckoutService.

## 7. Hai bộ test có điểm giống và khác gì?

Đối chiếu cùng nhánh `PEN`, số lượng 2, đơn giá 2.500 xu:

| Bước | Unit test | Spring component test |
| --- | --- | --- |
| Arrange SUT | `new CheckoutService(inventory, new TaxPolicy(1000), publisher)` | Spring gọi `@Bean checkoutService(...)` |
| Arrange inventory | `@Mock InventoryPort` | `@MockitoBean InventoryPort` |
| Arrange publisher | `@Mock CheckoutEventPublisher` | `@MockitoBean CheckoutEventPublisher` |
| Stub | `when(inventory.available("PEN")).thenReturn(5)` | Giống |
| Act | `sut.checkout(command)` | Giống |
| Assert output | `assertEquals(expected, actual)` | Giống |
| Verify side effect | `verify(inventory).deduct(...); verify(publisher).publish(...)` | Giống |
| Kiểm tra property | Không tự kiểm tra Spring | `taxPolicy.taxFor(5000) == 500`, bean được Spring tạo |
| Context cache | Không liên quan | Spring TestContext có thể tái sử dụng |
| Kiểm tra adapter thực | Không | **Không**, các port vẫn được mock |

Hai bộ test **không nhất thiết phải chứa mọi nhánh y hệt nhau trong codebase thật**. Bài học cho chúng chạy trùng nhánh để dễ so sánh. Trong dự án, nên phân phối trách nhiệm:

- Nhiều case biên và nhánh thuật toán → unit test thuần.
- Một số case đại diện cộng với wiring, property, proxy, qualifier → component test.
- Adapter HTTP/DB/event thật → contract/integration test phù hợp.

Đừng đưa tất cả bài toán nghiệp vụ vào Spring context nếu những case ấy đã được chứng minh ở unit test và context không ảnh hưởng tới logic.

## 8. @Mock khác @MockitoBean ở chính đối tượng mà SUT nhận

Một lỗi rất phổ biến là đặt `@Mock` vào class `@SpringJUnitConfig` hoặc `@SpringBootTest` và nghĩ rằng mock ấy sẽ tự thay bean mà service nhận từ Spring.

**Sai về mặt wiring:**

```java
@SpringJUnitConfig(MyConfig.class)
class WrongSpringTest {

    @Autowired
    CheckoutService sut;

    @Mock
    InventoryPort inventory;  // Mock cục bộ, KHÔNG tự là bean.

    // Stub inventory này không bảo đảm sut dùng cùng instance.
}
```

Trong snippet sai, `@Mock` còn cần một cơ chế khởi tạo annotation Mockito như `MockitoExtension`; dù được khởi tạo thì nó **vẫn không tự đăng ký vào ApplicationContext**.

**Đúng khi muốn thay dependency của Spring bean:**

```java
@SpringJUnitConfig(MyConfig.class)
class CorrectSpringTest {

    @Autowired
    CheckoutService sut;

    @MockitoBean
    InventoryPort inventory;  // Mock được Spring đăng ký/override.
}
```

Hai snippet là **ví dụ khung**: `MyConfig` là cấu hình context cần định nghĩa trong ứng dụng/test.

| API | Đối tượng do ai quản lý? | Có tự thay bean trong context? |
| --- | --- | --- |
| `@Mock` | Mockito/MockitoExtension | **Không** |
| `mock(InventoryPort.class)` | Mockito trực tiếp | **Không** |
| `@InjectMocks` | Mockito thử tạo/lắp SUT trong test | **Không**, không phải Spring DI |
| `@MockitoBean` | Spring Test + Mockito | **Có** theo quy tắc bean override |
| `@Autowired` | Spring container | Inject object/bean có trong context |

**Không dùng cả `@InjectMocks CheckoutService` lẫn `@Autowired CheckoutService` rồi giả định chúng là cùng một SUT.** Một đối tượng có thể do Mockito tạo bên ngoài context, trong khi đối tượng còn lại là Spring bean/proxy. Test nên chọn một đường wiring theo mục tiêu.

## 9. Khi nào cần thay bean thật: name, qualifier và enforceOverride

Trong ứng dụng thực, có thể có nhiều implementation của cùng một interface:

```java
interface InventoryPort {
    int available(String sku);
    void deduct(String sku, int quantity);
}

// Ví dụ có cả @Bean "localInventory" và "remoteInventory".
```

Nếu có nhiều bean `InventoryPort`, annotation `@MockitoBean InventoryPort inventory` không nên được dùng một cách mơ hồ. Spring có thể không xác định được bean nào cần override, hoặc mock một bean khác với dependency SUT nhận.

Dùng tên rõ ràng khi cần:

```java
@MockitoBean(name = "remoteInventory")
InventoryPort inventory;
```

Hoặc qualifier tương ứng:

```java
@MockitoBean
@Qualifier("remoteInventory")
InventoryPort inventory;
```

Chú ý cả constructor của SUT/config phải tham chiếu đúng bean đó (ví dụ `@Qualifier` trên tham số khi có nhiều implementation). **Đừng chỉ đổi tên field test rồi kỳ vọng mọi ambiguity được giải quyết.**

### Tạo mới khác với bắt buộc thay thế

`@MockitoBean` có thể tạo một mock bean **khi không tìm thấy bean sẵn có**, tùy cấu hình. Điều đó tiện cho context test nhỏ của mục 6, nhưng đôi khi bạn muốn test thất bại nếu application thiếu bean thật.

Trong Spring Framework 6.2+, có thể dùng:

```java
@MockitoBean(enforceOverride = true)
InventoryPort inventory;
```

`enforceOverride = true` yêu cầu **phải có bean mục tiêu để thay**; nếu không tìm thấy bean phù hợp, context load sẽ fail thay vì tự thêm bean mới. Chỉ dùng khi mục tiêu test là **kiểm chứng bean production hiện diện**, không dùng cho `TestConfig` ở mục 6 vốn cố ý không tạo các port thật.

**Thực hành:** Khi test slice bị thiếu bean do cố tình chỉ load một phần context, tạo mock mới thường hợp lý. Khi test full application và cần khẳng định wiring thật phải tồn tại, cân nhắc enforce override hoặc bổ sung một test wiring không override port đó.

## 10. Component test không đồng nghĩa full @SpringBootTest

Có vài mức tải context thường gặp:

| Kiểu test | Context được tải | Mục tiêu phù hợp |
| --- | --- | --- |
| Unit test `@ExtendWith(MockitoExtension.class)` | Không có Spring | Logic class với dependency mock |
| `@SpringJUnitConfig(classes = TestConfig.class)` | Context nhỏ theo config khai báo | Bean wiring/property của một thành phần |
| `@WebMvcTest(Controller.class)` | MVC test slice của Spring Boot | Routing, validation web, HTTP response; mock service phía sau |
| `@DataJpaTest` | Persistence slice | Entity mapping/query và database test |
| `@SpringBootTest` | Context Boot rộng theo cấu hình app | Nhiều bean/auto-configuration cần kiểm tra cùng nhau |

**Một controller test kiểu `@WebMvcTest` không tự chứng minh logic service** nếu service đã bị `@MockitoBean` thay hoàn toàn. Nó kiểm tra controller/MVC mapping khi collaborator (service) trả phản hồi giả.

Ví dụ phác thảo:

```java
@WebMvcTest(CheckoutController.class)
class CheckoutControllerTest {

    @Autowired
    MockMvc mvc;

    @MockitoBean
    CheckoutService checkoutService;

    @Test
    void traHttp200KhiCheckoutThanhCong() throws Exception {
        // Stub checkoutService.checkout(...) trả CheckoutReceipt.
        // MockMvc gửi HTTP request tới controller thật.
        // Assert HTTP status/body theo contract của endpoint.
    }
}
```

Đoạn này **minh họa cấu trúc**, cần controller, route, security và import tương ứng mới chạy được. Nếu dự án có Spring Security, `@WebMvcTest` có thể vẫn áp dụng security filters; test cần cấu hình authentication phù hợp, không tự ý tắt security để mọi request xanh.

### Chọn tầng test theo chi phí và độ phủ bằng chứng

- Muốn test tính thuế: dùng `TaxPolicy` thật và JUnit, không cần Spring.
- Muốn test logic checkout: dùng `CheckoutService` thật và Mockito mock, không cần Spring.
- Muốn test `@Value`, bean factory, qualifier: dùng một context nhỏ như `@SpringJUnitConfig`.
- Muốn test controller mapping: dùng `@WebMvcTest`.
- Muốn test SQL/constraint: dùng adapter thật + DB test, không mock repository.
- Muốn test toàn chuỗi production: cần một integration/E2E environment phù hợp, không biến mọi collaborator thành mock rồi gọi là E2E.

## 11. Vòng đời mock bean và context cache

Trong unit test của mục 5, `MockitoExtension` khởi tạo field `@Mock` và quản lý Mockito session theo từng test. Mỗi test mặc định có test instance riêng của JUnit Jupiter, vì vậy không nên dựa vào trạng thái mock của test khác.

Trong component test của mục 6, có **hai vòng đời khác nhau**:

1. ApplicationContext có thể được **cache và tái sử dụng** cho nhiều test có cấu hình tương thích.
2. `@MockitoBean` là mock bean trong context; theo chính sách mặc định, Spring Test reset stubbing và lịch sử invocation **sau mỗi test method** (`MockReset.AFTER`).

```text
JUnit test A                     JUnit test B
     |                                |
     v                                v
  @Autowired                      @Autowired
  CheckoutService                 CheckoutService
     |                                |
     +---- cùng ApplicationContext ----+
                    |
                    v
     InventoryPort mock bean M
                    |
        A: stub -> act -> verify
                    |
           Spring reset M (AFTER)
                    |
        B: stub -> act -> verify
```

**Reset không có nghĩa tạo lại context hoặc tạo lại mọi bean.** Các bean thật có thể tiếp tục tồn tại; mock bean thường vẫn là cùng reference nhưng không còn stub/invocation của test trước sau khi reset.

### Hệ quả khi viết @BeforeEach

Không nên đặt mọi stubbing vào `@BeforeEach`, vì một test validation không gọi inventory sẽ có stub thừa. Ví dụ setup kém:

```java
@BeforeEach
void setUp() {
    when(inventory.available("PEN")).thenReturn(5);
}
```

Stub này chỉ cần ở test thành công; các test input sai không dùng. Nếu Mockito strict stubbing đang được áp dụng trong test/session tương ứng, unused stubbing có thể gây `UnnecessaryStubbingException`. Ngoài ra, chuyển stub ra từng test làm intent rõ hơn.

**Lưu ý:** chính sách reset của `@MockitoBean` không đồng nghĩa tự động bật mọi kiểm tra `STRICT_STUBS` của `MockitoExtension`; đừng coi hai cơ chế là một.

## 12. Context cache, @DirtiesContext và chạy song song

### 12.1. Cache key liên quan bean override

Spring TestContext cache key phụ thuộc cấu hình context: config classes, profiles, test properties, context customizers và bean overrides. Hai test component có cùng cấu hình có thể tái sử dụng context, giảm thời gian khởi động.

Nếu mỗi test class khai báo mock bean khác nhau hoặc qualifier/field name fallback khác nhau, context customizer có thể khác và Spring phải tạo thêm context. Khi muốn reuse, giữ declarations/qualifiers **nhất quán** giữa những test có cùng mục đích.

Nhưng không đổi tất cả test về một context khổng lồ chỉ để tối ưu cache; mức độ cô lập và tính dễ hiểu vẫn quan trọng.

### 12.2. @DirtiesContext không phải nút reset Mockito

`@DirtiesContext` đánh dấu context dirty để loại khỏi cache/đóng theo vòng đời cấu hình. Nó đắt hơn reset mock state.

| Vấn đề | Giải pháp ưu tiên |
| --- | --- |
| Mock còn stubbing/invocation của test trước | Kiểm tra reset policy; mỗi test tự stub; không dirty context |
| Bean singleton thật bị test thay đổi state không thể khôi phục | Reset/restore state, hoặc cân nhắc `@DirtiesContext` |
| Test đổi property/profile | TestContext sẽ phân biệt context config; không dùng dirty theo thói quen |
| Database còn dữ liệu | Transaction rollback/cleanup, không phải Mockito reset |
| Event/file ngoài DB còn tồn tại | Cleanup theo loại tài nguyên hoặc môi trường test riêng |

### 12.3. Shared mock bean và parallel execution

Nếu hai test chạy đồng thời, dùng **cùng ApplicationContext và mock bean**, chúng có thể gây race: một test stub/verify, test khác reset mock khi kết thúc. Reset `AFTER` không tự cô lập những test cùng sử dụng singleton mock bean song song.

Cách xử lý:

- Ưu tiên unit test mock riêng theo method để song song hóa nhiều case nghiệp vụ.
- Không chạy song song các component test dùng chung mock bean mutable nếu chưa có thiết kế đồng bộ/cô lập rõ.
- Tách context/test resources theo yêu cầu thực tế khi cần.
- Không gọi `Mockito.reset(mock)` thủ công để giải quyết race; nó cũng xóa trạng thái của object đang dùng chung.

## 13. Unit test, component test và integration test nhìn vào cùng một rủi ro

Giả sử production adapter dùng PostgreSQL và RabbitMQ:

```text
                 CheckoutCommand
                       |
                       v
        +-------------------------------+
        | CheckoutService thật          |
        | validation + pricing + flow   |
        +-------------------------------+
           |           |          |
           v           v          v
    InventoryPort   TaxPolicy  CheckoutEventPublisher
           |           |          |
      SQL adapter   pure Java   message adapter
           |                      |
        Database                Broker
```

**Unit test:** `CheckoutService` + Mockito mock inventory/publisher + `TaxPolicy` thật được tạo trực tiếp.

**Spring component test:** `CheckoutService` + `TaxPolicy` thật được Spring tạo, inventory/publisher là `@MockitoBean` trong context.

**Integration test:** inventory adapter hoặc publisher adapter thật kết nối database/broker dành riêng cho test; xác minh mapping, transaction, serialization, delivery contract.

Không có lựa chọn nào tự thay thế tất cả lựa chọn còn lại. Một component test xanh với mock bean **không chứng minh database đã giảm tồn kho** hoặc message đã ra broker. Nó chứng minh Spring nối SUT với mock đúng cách và SUT **yêu cầu** các side effect khi cần.

### Một lỗi nghiêm trọng vẫn chưa được giải quyết trong ví dụ

`inventory.deduct(...)` có thể thành công, rồi `publisher.publish(...)` ném exception. Lúc đó trạng thái kho đã thay đổi nhưng event chưa phát. Unit/component test với mock có thể giúp biểu diễn failure path, nhưng muốn đảm bảo nhất quán thật cần thiết kế transactional boundary, outbox hoặc recovery policy, cùng test trên adapter/hệ thống thật.

**Không suy luận:** `verify(publisher).publish(receipt)` nghĩa là broker đã persist hoặc consumer đã nhận event. `verify` chỉ xác nhận lời gọi trên mock.

## 14. Debug lỗi component test thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `@MockitoBean` không compile | Spring Framework trước 6.2 hoặc import sai | Dùng version tương thích/BOM; dự án Boot cũ có thể dùng `@MockBean` tương ứng |
| `@Autowired CheckoutService` là `null` | Không kích hoạt Spring TestContext hoặc thiếu bean config | Dùng `@SpringJUnitConfig`/`SpringExtension`, khai báo `@Bean`/scan đúng |
| `NoSuchBeanDefinitionException` cho port | Chưa khai báo bean và không có override được áp dụng | Kiểm tra `@MockitoBean`, context customizer, kiểu/qualifier |
| Có nhiều bean InventoryPort | Không rõ bean cần inject/override | Dùng tên hoặc `@Qualifier` rõ ràng, chọn bean đúng |
| Test dùng `@Mock` nhưng SUT gọi bean thật | Mock cục bộ không nằm trong ApplicationContext | Dùng `@MockitoBean` cho Spring bean |
| Stub không ảnh hưởng SUT | Test stub nhầm instance/mock, bean bị qualifier khác | So identity với `context.getBean(...)`, kiểm tra wiring |
| Assertion tax sai | Property không được resolve hoặc rate khác | Kiểm tra `@TestPropertySource`, `@Value`, TaxPolicy bean |
| `UnnecessaryStubbingException` | Stub đặt trong setup chung nhưng test không dùng | Chuyển stub vào test cần; không lenient đại trà |
| `WantedButNotInvoked` | SUT đi nhánh khác hoặc mock bean chưa được inject đúng | Kiểm tra dữ liệu đầu vào, bean identity, logic |
| Context quá chậm | Dùng `@SpringBootTest` rộng hoặc config thay đổi giữa test | Chọn context nhỏ, tối ưu cache hợp lý |
| Test pass riêng fail trong suite | Mock/context bị chia sẻ giữa parallel test hoặc global state | Kiểm tra reset policy, song song, singleton và cleanup |
| `@DirtiesContext` khiến suite chậm | Dùng dirty để reset mock | Bỏ dirty nếu chỉ cần reset Mockito mock |
| Test service xanh nhưng SQL production lỗi | InventoryPort đã được mock nên SQL không chạy | Bổ sung integration test adapter với DB thật |
| Test controller xanh nhưng CheckoutService logic sai | `@WebMvcTest` đã mock cả service | Test service ở unit/component riêng |
| Test chỉ verify side effect, không assert total | Thiếu assertion hành vi nghiệp vụ | Assert receipt trước, verify interaction có ý nghĩa sau |

### Chẩn đoán theo thứ tự

1. Test chạy bằng runner nào? JUnit Jupiter có Spring extension không?
2. ApplicationContext có đúng config/profiles/properties không?
3. SUT lấy dependency nào? Đó có phải mock bean mà test đang stub?
4. Có bao nhiêu bean cùng kiểu? Có qualifier hoặc tên bean cần chọn không?
5. SUT nhận input nào, đi nhánh nào?
6. Failure đến từ assertion nghiệp vụ hay Mockito verification?
7. Có state từ test khác, context cache hoặc parallel race không?

Đừng bắt đầu bằng `verifyNoMoreInteractions` hoặc `lenient()` để che lỗi. Xác định đúng bean và luồng nghiệp vụ trước.

## 15. Thực hành mở rộng: property khác, object giả khác, lỗi khác

### 15.1. Kiểm tra property 5% bằng Spring context khác

Tạo một class test riêng có cùng cấu hình `TestConfig` nhưng:

```java
@SpringJUnitConfig(CheckoutComponentTest.TestConfig.class)
@TestPropertySource(properties = "shop.tax-bps=500")
class CheckoutFivePercentComponentTest {

    @Autowired
    TaxPolicy taxPolicy;

    @MockitoBean
    InventoryPort inventory;

    @MockitoBean
    CheckoutEventPublisher publisher;

    @Test
    void thueNamPhanTram() {
        assertEquals(250L, taxPolicy.taxFor(5_000L));
    }
}
```

Đoạn này cần import JUnit/Spring/Mockito tương ứng như class test ở mục 6. Vì property khác, Spring TestContext có thể tạo context riêng. **Không sửa một static property toàn cục trong giữa test** chỉ để chuyển 10% sang 5%; thay bằng configuration được xác định rõ.

Ở ví dụ này chỉ assert TaxPolicy property-driven; nếu muốn xác nhận CheckoutService dùng đúng tax rate 5%, thêm test gọi service thật và assert receipt.

### 15.2. Thử một behavior exception của publisher

Trong unit test, nếu muốn kiểm tra `publish` ném lỗi, có thể dùng:

```java
when(inventory.available("PEN")).thenReturn(5);

doThrow(new IllegalStateException("broker unavailable"))
        .when(publisher)
        .publish(any(CheckoutReceipt.class));

assertThrows(
        IllegalStateException.class,
        () -> sut.checkout(new CheckoutCommand("PEN", 2, 2_500L))
);
```

Đây là **snippet test bổ sung** giả định các import Mockito/JUnit và fixture như `CheckoutUnitTest`. Nó chứng minh exception truyền ra theo thiết kế hiện tại. Nhưng kho đã được yêu cầu trừ trước lúc publisher lỗi, nên test cần nêu rõ yêu cầu compensation/outbox nếu sản phẩm đòi hỏi nhất quán. Không tự gọi nhánh này là “transaction rollback”.

### 15.3. Assert nội dung sự kiện với ArgumentCaptor

Khi receipt có field được tạo động, có thể capture object publisher nhận:

```java
ArgumentCaptor<CheckoutReceipt> captor =
        ArgumentCaptor.forClass(CheckoutReceipt.class);

verify(publisher).publish(captor.capture());

CheckoutReceipt sent = captor.getValue();
assertEquals("PEN", sent.sku());
assertEquals(5_500L, sent.totalCents());
```

Nếu `CheckoutReceipt` là record có `equals` đầy đủ, `verify(publisher).publish(expected)` như test gốc ngắn hơn. **Không dùng captor chỉ để tăng số dòng verification.**

### 15.4. Chỉ kiểm tra thứ tự nếu contract yêu cầu

Nếu hệ thống tuyên bố **phải trừ kho trước khi phát sự kiện**, test có thể dùng:

```java
InOrder order = inOrder(inventory, publisher);
order.verify(inventory).deduct("PEN", 2);
order.verify(publisher).publish(expected);
```

Nhưng thứ tự là một yêu cầu nghiệp vụ/giao thức thực sự, không phải vì code hiện tại viết hai dòng theo thứ tự đó. Nếu sau này dùng transactional outbox, thứ tự invocation có thể thay đổi hợp lệ trong khi contract bên ngoài được giữ nguyên; test phải được cập nhật theo hợp đồng mới.

## 16. Bài thực hành tổng hợp từng bước

### Bài A — Xây dựng unit test thuần

Dùng `CheckoutService` mục 3, tạo `CheckoutUnitTest` với `@ExtendWith(MockitoExtension.class)`. Viết ba test:

1. Thành công với SKU được trim, subtotal/tax/total đúng.
2. Thiếu hàng ném exception và không phát event.
3. Input sai không gọi dependency.

Không tạo ApplicationContext; dùng `new TaxPolicy(1000)` và `new CheckoutService(...)`.

### Bài B — Chuyển sang component test với mock bean

Tạo `@SpringJUnitConfig` có hai bean thật:

- `TaxPolicy` đọc property `shop.tax-bps`.
- `CheckoutService` nhận dependency qua bean method parameters.

Đặt `@MockitoBean` cho `InventoryPort` và `CheckoutEventPublisher`. Inject `@Autowired CheckoutService` rồi lặp lại test thành công. Chứng minh bằng `ApplicationContext.getBean` rằng mock được test stub cũng là bean SUT nhận.

### Bài C — So sánh hai thất bại

Xóa annotation `@MockitoBean` của inventory khỏi component test trong khi `TestConfig` không định nghĩa InventoryPort. Dự đoán context load sẽ lỗi gì. Sau đó đưa annotation trở lại nhưng stub `@Mock InventoryPort` cục bộ thay vì bean. Dự đoán vì sao test có thể nhận response mặc định từ **mock bean khác**.

Ghi rõ: lỗi context là vấn đề Spring wiring; stub nhầm instance là vấn đề định danh test double.

### Bài D — Chuyển 10% thành 5%

Chỉ đổi `@TestPropertySource(properties = "shop.tax-bps=500")` ở class component test mới. Assert `TaxPolicy.taxFor(5000) == 250`. Với unit test, tạo trực tiếp `new TaxPolicy(500)`. Phân biệt điều mỗi test chứng minh.

### Bài E — Gắn qualifier có chủ đích

Giả sử ứng dụng có `localInventory` và `remoteInventory` cùng kiểu. Đặt qualifier cho dependency cần dùng và `@MockitoBean(name = "...")` để override đúng bean. Giải thích điều gì xảy ra nếu test chỉ mock một bean nhưng SUT vẫn nhận bean còn lại.

### Bài F — Kiểm tra không phát event ở nhánh lỗi

Ở cả unit và component test, đặt kho chỉ còn 1 sản phẩm nhưng command yêu cầu 4. Assert `OutOfStockException`. Chỉ verify `deduct` không xảy ra và `publisher` không có interaction. Không cần `verifyNoMoreInteractions` ở mọi mock.

### Bài G — Chọn tầng test cho từng rủi ro

Phân loại các yêu cầu: tính thuế, wiring `@Value`, HTTP status endpoint, JSON serialization, SQL unique constraint, event broker delivery và logic inventory. Chọn unit/component/MVC slice/integration tương ứng, giải thích vì sao chỉ mock bean không chứng minh adapter thật hoạt động.

### Bài H — Giảm thời gian suite

Có 100 test service, mỗi test dùng `@SpringBootTest` với mock bean, trong khi 90 test chỉ kiểm tra các nhánh Java thuần. Đề xuất chuyển 90 test sang MockitoExtension/unit test, giữ 10 test context đại diện cho property/bean wiring/auto-config quan trọng, và bổ sung integration test có mục tiêu cho adapter thật.

### Bài I — Tìm điểm không nguyên tử trong quy trình checkout

Khi `inventory.deduct` thành công và `publisher.publish` ném exception, điều gì đang xảy ra? Viết test diễn tả failure path, rồi đề xuất thiết kế transaction/outbox/compensation hoặc idempotency thích hợp thay vì chỉ tăng số dòng `verify`.

### Đáp án định hướng

- **A:** `new` SUT và `TaxPolicy`, `@Mock` cho hai boundary; assert kết quả và verify side effect quan trọng.
- **B:** `@SpringJUnitConfig` + `@TestPropertySource` + `@Autowired` + `@MockitoBean` để Spring dựng bean thật và đưa mock vào context.
- **C:** Thiếu mock bean và thiếu bean thật gây lỗi dependency khi khởi tạo context; `@Mock` cục bộ không tự thay bean trong context.
- **D:** Cả hai kiểm tra tax logic, nhưng component test còn kiểm tra Spring resolve property vào bean.
- **E:** Chọn tên/qualifier nhất quán trên override và injection point.
- **F:** Assertion exception đứng trước kiểm tra side effect bị cấm.
- **G:** Chọn test theo rủi ro; database/broker cần integration/contract test với adapter thật.
- **H:** Phần lớn branch logic không cần Spring, giữ component test đại diện và kiểm tra adapter riêng.
- **I:** Một phương thức gọi liên tiếp hai side effect không bảo đảm atomicity; cần thiết kế nhất quán và test theo tầng phù hợp.

## 17. Rubric đánh giá bài thực hành

| Tiêu chí | Đạt khi |
| --- | --- |
| **Phân định SUT/test double** | `CheckoutService` và `TaxPolicy` chạy thật; chỉ InventoryPort/Publisher được mock |
| **Unit test độc lập** | Không có Spring context; MockitoExtension khởi tạo `@Mock` |
| **Spring component wiring** | `@Autowired` nhận bean thật; `@MockitoBean` là chính bean dependency SUT dùng |
| **Cấu hình property** | Thuế 10% được đưa qua `@TestPropertySource` và `@Value`, không tự `new` policy trong component test |
| **Assertions** | Receipt đúng SKU, subtotal, tax, total; ngoại lệ đúng ở nhánh lỗi |
| **Verification vừa đủ** | Chỉ verify `deduct`/`publish` có ý nghĩa; cấm side effect ở nhánh lỗi |
| **Chống test giòn** | Không verify getter/helper hoặc mọi thứ tự nội bộ theo thói quen |
| **Phạm vi bằng chứng** | Nêu rõ mock bean không chứng minh SQL/HTTP/event broker thật |
| **Quản lý vòng đời** | Test không chia sẻ stub theo thứ tự; hiểu reset mock và cache context |
| **Lựa chọn tầng** | Có lý do khi dùng unit, component, MVC slice hoặc integration |

Nếu code của unit test và component test có quá nhiều duplicate arrange, có thể chia sẻ **fixture factory thuần** trả record đầu vào/expected, nhưng không dùng static mutable mock hoặc global fixture đã stub sẵn. Tránh trích xuất quá mức làm bài test mất khả năng đọc độc lập.

## 18. Checklist trước khi kết thúc một component test dùng mock bean

- [ ] Tôi xác định câu hỏi là **logic lớp** hay **Spring wiring/config**.
- [ ] Tôi dùng `@Mock` cho unit test không cần Spring và `@MockitoBean` cho bean nằm trong context.
- [ ] Tôi không nhầm `@InjectMocks` với `@Autowired`.
- [ ] Tôi giữ SUT thật, chỉ mock collaborator cần cô lập.
- [ ] Tôi chọn đúng phiên bản Spring hỗ trợ `@MockitoBean` (Framework 6.2+).
- [ ] Tôi dùng `@SpringJUnitConfig`/context nhỏ khi đủ, không mặc định tải toàn bộ `@SpringBootTest`.
- [ ] Tôi biết `@TestPropertySource` và `@Value` thực sự tạo giá trị TaxPolicy trong component test.
- [ ] Tôi chọn đúng bean khi có qualifier hoặc nhiều implementation.
- [ ] Tôi hiểu khi nào `@MockitoBean` tạo mới và khi nào nên dùng `enforceOverride = true`.
- [ ] Tôi assert output/state/exception của SUT trước khi verify interaction.
- [ ] Tôi chỉ verify số lần/thứ tự khi đó là yêu cầu nghiệp vụ thực sự.
- [ ] Tôi không đặt stub không dùng trong `@BeforeEach`.
- [ ] Tôi hiểu Spring reset mock bean mặc định sau mỗi test nhưng có thể reuse context.
- [ ] Tôi không dùng `@DirtiesContext` chỉ để reset Mockito mock.
- [ ] Tôi không chạy song song các test dùng chung mutable mock bean nếu thiếu cô lập.
- [ ] Tôi không tuyên bố component test với mock bean đã kiểm tra adapter DB/broker/HTTP.
- [ ] Tôi có contract/integration test riêng cho những rủi ro phía sau boundary.
- [ ] Tôi không dùng `verifyNoMoreInteractions` hoặc `lenient` để che mismatch wiring.
- [ ] Tôi giữ test đọc được, không phụ thuộc thứ tự và bền với refactor hợp lệ.

**Kết luận:** Với cùng một `CheckoutService`, **unit test Mockito** bảo vệ logic Java bằng cách tự dựng SUT và inject mock cục bộ; **component test Spring** chạy SUT thật do Spring tạo, dùng `@MockitoBean` để cô lập các port và kiểm tra thêm việc nối bean/property trong một ApplicationContext. Hai tầng bổ sung cho nhau: unit test nhanh và phủ sâu các nhánh, component test chứng minh cấu hình/wiring đúng trong phạm vi tải, còn adapter thật cần integration test riêng. Hãy chọn tầng theo **bằng chứng cần thu được**, assert hành vi nghiệp vụ trước, verify side effect vừa đủ và quản lý vòng đời mock/context để test đáng tin cậy, dễ bảo trì khi refactor.

