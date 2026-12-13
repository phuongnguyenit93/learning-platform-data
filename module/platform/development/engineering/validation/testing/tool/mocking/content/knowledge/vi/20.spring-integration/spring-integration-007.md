# Thay phụ thuộc trong `@SpringBootTest`

Trong unit test Java thuần, ta thường tạo `Mockito.mock(...)` hoặc `@Mock` rồi truyền trực tiếp mock vào constructor của service. Nhưng khi sử dụng **`@SpringBootTest`**, service thường được Spring tạo và inject từ **`ApplicationContext`**. Một mock nằm riêng trong test class sẽ **không tự động thay thế** bean mà Spring đã quản lý.

Vì thế, khi cần giữ phần lớn Spring context thật nhưng cô lập một cổng bên ngoài như HTTP client, message publisher hay repository, ta phải **thay bean tại ranh giới Spring TestContext**. Trong các phiên bản Spring hiện đại, lựa chọn tiêu biểu là `@MockitoBean`; các dự án Spring Boot cũ có thể dùng `@MockBean`. Hai kiểu annotation này không được xem là hoàn toàn đồng nhất ở mọi phiên bản, nên cần kiểm tra dependency của dự án trước khi áp dụng.

Bài thuộc chương **Kết hợp Spring** trong module thực hành test double và Mockito trên Java. Mục tiêu: biết vì sao `@Mock` không đủ trong `@SpringBootTest`, thay đúng bean vào context, viết test JUnit Jupiter vừa assert kết quả vừa verify tác động nghiệp vụ, xử lý nhiều bean cùng kiểu, hiểu cache/reset và biết khi nào nên chuyển sang unit test nhẹ hơn.

## 1. Bản chất của vấn đề: Spring inject bean, không inject biến mock bất kỳ

Giả sử production có một service:

~~~java
@Service
class CheckoutService {
    private final InventoryGateway inventory;

    CheckoutService(InventoryGateway inventory) {
        this.inventory = inventory;
    }

    boolean checkout(String sku) {
        return inventory.reserve(sku, 1);
    }
}
~~~

Nếu test chỉ khai báo một field `@Mock`:

~~~java
@SpringBootTest
class CheckoutTest {
    @Mock InventoryGateway inventory;  // Mock local trong test class.
    @Autowired CheckoutService service; // Bean được Spring inject.

    @Test
    void example() {
        when(inventory.reserve("SKU-7", 1)).thenReturn(true);
        // service.checkout(...) không nhất thiết dùng mock ở trên!
    }
}
~~~

thì `inventory` là **biến của test**, không phải bean override. Nó còn cần được Mockito khởi tạo qua `MockitoExtension`, `MockitoAnnotations` hoặc cơ chế tương đương. Ngay cả khi field đã được khởi tạo đúng thành mock, `service` do Spring tạo vẫn có thể đang giữ **InventoryGateway bean thật** trong context.

Có thể hình dung hai cây đối tượng tách biệt:

~~~mermaid
flowchart LR
    subgraph T["Test class"]
       M["@Mock InventoryGateway<br/>mock local"]
    end
    subgraph C["Spring ApplicationContext"]
       S["@Autowired CheckoutService"] --> R["InventoryGateway bean<br/>do Spring quản lý"]
    end
    T -. "không tự thay" .-> R
~~~

Khi dùng bean override, Spring TestContext được cấu hình để tạo hoặc thay bean mục tiêu trước khi test lấy service từ context:

~~~mermaid
flowchart LR
    T["@SpringBootTest"] --> C["Spring Test ApplicationContext"]
    B["@MockitoBean InventoryGateway"] --> C
    C --> S["CheckoutService bean thật"]
    S --> M["InventoryGateway Mockito mock<br/>trong context"]
    M -. "không gọi" .-> E["HTTP / remote inventory thật"]
~~~

**Quy tắc phân biệt:** `@Mock` tạo mock cho code test sử dụng trực tiếp; **`@MockitoBean` / `@MockBean`** tham gia cơ chế thay thế bean của test context. Không nên suy luận việc “có một mock cùng interface” là đủ để Spring tự inject mock đó vào SUT.

## 2. Chọn annotation theo phiên bản Spring

Các API thường gặp:

| Cách tiếp cận | Nơi khai báo / import | Khi áp dụng |
| --- | --- | --- |
| `@Mock` | `org.mockito.Mock` | Unit test không cần Spring context; mock được gắn vào SUT trực tiếp. |
| `@InjectMocks` | `org.mockito.InjectMocks` | Mockito cố gắng tạo/inject SUT ngoài cơ chế Spring; không thay bean context. |
| `@MockitoBean` | `org.springframework.test.context.bean.override.mockito.MockitoBean` | Cơ chế bean override của **Spring Framework 6.2+** (có trong các dòng Spring Boot phù hợp, như Boot 3.4+). |
| `@MockBean` | `org.springframework.boot.test.mock.mockito.MockBean` | API Spring Boot **đời trước**; bị đánh dấu deprecated từ Spring Boot 3.4 để chuyển sang cơ chế `@MockitoBean`. |
| `@TestConfiguration` + `@Bean` | `org.springframework.boot.test.context.TestConfiguration` | Cung cấp bean test/fake hoặc cấu hình test một cách tường minh, tùy cách import và cấu hình context. |

**Không trộn hai annotation chỉ để “chắc chắn”**. Hãy đọc phiên bản Spring Boot/Spring Framework của dự án:

- Với dòng Spring hỗ trợ `@MockitoBean`, ưu tiên API mới khi viết test mới và theo khuyến nghị của stack.
- Với dự án Spring Boot cũ chưa có annotation này, dùng `@MockBean` theo API hiện hữu hoặc cân nhắc test cấu hình theo cách khác.
- Không thay `@MockBean` bằng `@MockitoBean` trong toàn repository một cách máy móc: kiểm tra target bean, qualifier, scope, context caching, reset và các khác biệt phù hợp với phiên bản.

Cách dùng mới điển hình:

~~~java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
class CheckoutSpringTest {
    @MockitoBean
    InventoryGateway inventory;

    @Autowired
    CheckoutService service;
}
~~~

Cách dùng **legacy**, minh họa cho dự án còn hỗ trợ `@MockBean`:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;

@SpringBootTest
class LegacyCheckoutSpringTest {
    @MockBean
    InventoryGateway inventory;

    @Autowired
    CheckoutService service;
}
~~~

Hai đoạn là **hai phương án độc lập**, không phải yêu cầu có cả hai trong một test class. Các đoạn rút gọn giả định đã import `@SpringBootTest`, `@Autowired`, và khai báo các kiểu domain tương ứng.

## 3. Ví dụ xuyên suốt: service đặt hàng với hai phụ thuộc

Để thấy cả việc trả kết quả lẫn tạo tác động ngoài, ta dùng một service đặt hàng có hai cổng:

- `StockGateway`: giao tiếp hệ thống tồn kho, trả có giữ được hàng hay không.
- `OrderWriter`: lưu dữ liệu đơn hàng; đây là phương thức `void`.
- `OrderService`: xử lý logic nghiệp vụ thật và trả kết quả cho caller.

Các model Java 17 đơn giản:

~~~java
record PlaceOrder(String orderId, String sku, int quantity) {}

record StoredOrder(String orderId, String sku, int quantity) {}

enum OrderStatus {
    CONFIRMED,
    OUT_OF_STOCK,
    RETRY_REQUIRED
}

record OrderResult(String orderId, OrderStatus status) {}

interface StockGateway {
    boolean reserve(String sku, int quantity);
}

interface OrderWriter {
    void save(StoredOrder order);
}

final class StockTemporarilyUnavailable extends RuntimeException {
    StockTemporarilyUnavailable(String message) {
        super(message);
    }
}
~~~

Service thật:

~~~java
import java.util.Locale;
import java.util.Objects;

final class OrderService {
    private final StockGateway stock;
    private final OrderWriter orders;

    OrderService(StockGateway stock, OrderWriter orders) {
        this.stock = Objects.requireNonNull(stock);
        this.orders = Objects.requireNonNull(orders);
    }

    OrderResult place(PlaceOrder command) {
        Objects.requireNonNull(command, "command");

        if (command.orderId() == null
                || command.orderId().isBlank()
                || command.sku() == null
                || command.sku().isBlank()
                || command.quantity() <= 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }

        String sku = command.sku()
            .trim()
            .toUpperCase(Locale.ROOT);

        try {
            if (!stock.reserve(sku, command.quantity())) {
                return new OrderResult(
                    command.orderId(), OrderStatus.OUT_OF_STOCK
                );
            }

            orders.save(new StoredOrder(
                command.orderId(), sku, command.quantity()
            ));

            return new OrderResult(
                command.orderId(), OrderStatus.CONFIRMED
            );
        } catch (StockTemporarilyUnavailable error) {
            return new OrderResult(
                command.orderId(), OrderStatus.RETRY_REQUIRED
            );
        }
    }
}
~~~

Đây là một ví dụ **SUT thật** có ba nhánh: giữ hàng thành công, hết hàng và cổng tồn kho tạm lỗi. Tác động lưu đơn chỉ xảy ra sau khi giữ hàng thành công.

Với unit test thuần Mockito, chỉ cần `new OrderService(stockMock, writerMock)`. Nhưng nếu muốn xác nhận **Spring đã wiring đúng service với bean thay thế**, ta sẽ khởi động một Spring TestContext và để `@MockitoBean` thay `StockGateway`, `OrderWriter` **bên trong context**.

## 4. Test hoàn chỉnh: thay bean trong `@SpringBootTest`

Ví dụ bên dưới sử dụng `@SpringBootTest(classes = ...)` với cấu hình Spring Boot tối thiểu **nằm trong chính test class**. Cách này giúp bài học tự chứa mà không yêu cầu đọc cấu trúc repository production nào khác.

**Lưu ý phiên bản:** ví dụ dùng `@MockitoBean` thuộc Spring Test hiện đại (Spring Framework 6.2+). Với stack cũ, xem biến thể `@MockBean` ở mục 7.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Bean;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest(classes = OrderSpringBootTest.TestApplication.class)
class OrderSpringBootTest {
    // Configuration thật đủ để Spring tạo SUT cùng 2 bean phụ thuộc.
    @SpringBootConfiguration
    static class TestApplication {
        @Bean
        OrderService orderService(
                StockGateway stock, OrderWriter writer) {
            return new OrderService(stock, writer);
        }

        @Bean
        StockGateway stockGateway() {
            // Trong production, đây có thể là HTTP adapter thật.
            return (sku, quantity) -> {
                throw new IllegalStateException(
                    "Không được gọi adapter thật trong test này"
                );
            };
        }

        @Bean
        OrderWriter orderWriter() {
            return order -> {
                throw new IllegalStateException(
                    "Không được lưu ra hạ tầng thật trong test này"
                );
            };
        }
    }

    // Spring quản lý và inject SUT thật.
    @Autowired OrderService service;
    @Autowired ApplicationContext context;

    // Hai field tham gia cơ chế bean override.
    @MockitoBean StockGateway stock;
    @MockitoBean OrderWriter writer;

    @Test
    void contextThucSuChuaBeanMockDuocThay() {
        assertSame(stock, context.getBean(StockGateway.class));
        assertSame(writer, context.getBean(OrderWriter.class));
    }

    @Test
    void duHangThiLuuDonVaTraConfirmed() {
        // Given: thay phản hồi từ hệ thống tồn kho.
        when(stock.reserve("SKU-7", 2)).thenReturn(true);

        // When: gọi bean SUT do Spring inject.
        OrderResult actual = service.place(
            new PlaceOrder("ORD-17", " sku-7 ", 2)
        );

        // Then: vừa assert kết quả, vừa verify tác động nghiệp vụ.
        assertEquals(
            new OrderResult("ORD-17", OrderStatus.CONFIRMED),
            actual
        );

        verify(writer).save(
            new StoredOrder("ORD-17", "SKU-7", 2)
        );
    }

    @Test
    void hetHangThiKhongLuuDon() {
        when(stock.reserve("SKU-8", 1)).thenReturn(false);

        OrderResult actual = service.place(
            new PlaceOrder("ORD-18", "SKU-8", 1)
        );

        assertEquals(
            new OrderResult("ORD-18", OrderStatus.OUT_OF_STOCK),
            actual
        );
        verifyNoInteractions(writer);
    }
}
~~~

Bản test **không tạo `new OrderService(...)` trong thân test**. Thay vào đó, Spring dùng method `@Bean orderService(...)` để tạo SUT và inject hai bean phù hợp. Các field `@MockitoBean` khiến các bean phụ thuộc ở test context được thay bởi Mockito mock; `assertSame(...)` làm rõ **instance mock trong context chính là instance mà test điều khiển**.

Hai adapter giả trong `TestApplication` chỉ minh họa rằng context có **bean gốc để thay**. Chúng không phải HTTP client production hay fake phục vụ nghiệp vụ; nếu việc override thất bại và service gọi adapter, lỗi tường minh giúp phát hiện vấn đề.

### Đọc luồng thực thi

~~~mermaid
sequenceDiagram
    participant J as JUnit Jupiter
    participant ST as Spring TestContext
    participant C as ApplicationContext
    participant T as Test
    participant S as OrderService bean thật
    participant M as StockGateway mock
    participant W as OrderWriter mock
    J->>ST: @SpringBootTest
    ST->>C: Tạo context + xử lý @MockitoBean
    C->>S: Inject StockGateway mock + OrderWriter mock
    ST->>T: Inject OrderService và các mock field
    T->>M: when(reserve(...)).thenReturn(true)
    T->>S: place(command)
    S->>M: reserve("SKU-7", 2)
    M-->>S: true
    S->>W: save(StoredOrder)
    S-->>T: OrderResult(CONFIRMED)
    T->>T: assertEquals + verify
~~~

**Điều được kiểm tra:** wiring Spring và hành vi của `OrderService` khi phụ thuộc trả kết quả đã kiểm soát. **Điều chưa được kiểm tra:** HTTP endpoint tồn kho thật, SQL thật, cấu hình broker thật và transaction của hạ tầng ngoài. Cần integration/contract test tương ứng nếu đó là mục tiêu.

## 5. Vì sao nên assert kết quả trước, verify tương tác sau?

Với `@SpringBootTest`, một lỗi wiring có thể làm test thất bại trước khi SUT chạy. Khi wiring đúng, bài test vẫn phải chứng minh **nghiệp vụ**, không chỉ chứng minh “bean tồn tại”.

Kịch bản thành công phía trên dùng:

~~~java
assertEquals(
    new OrderResult("ORD-17", OrderStatus.CONFIRMED),
    actual
);
verify(writer).save(
    new StoredOrder("ORD-17", "SKU-7", 2)
);
~~~

Hai assertion bảo vệ hai hợp đồng khác nhau:

1. Caller phải nhận `CONFIRMED`, không phải `OUT_OF_STOCK` hay `RETRY_REQUIRED`.
2. Hệ thống phải yêu cầu lưu **đúng** đơn, với SKU đã chuẩn hóa, không chỉ trả status thành công.

Nếu chỉ assert kết quả, service có thể trả `CONFIRMED` mà quên lưu. Nếu chỉ verify `save(...)`, service có thể lưu đúng nhưng trả status sai.

Kịch bản hết hàng thì **cấm** thao tác lưu:

~~~java
verifyNoInteractions(writer);
~~~

`verifyNoInteractions(writer)` mạnh vì cấm toàn bộ tương tác trên writer. Chỉ dùng khi hợp đồng quy định không được gọi writer chút nào. Nếu writer sau này có method đọc/metric hợp lệ mà chỉ muốn cấm `save(...)`, thay bằng verification hẹp:

~~~java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;

verify(writer, never()).save(any(StoredOrder.class));
~~~

Dòng trên là **phương án thay thế** chứ không cần bổ sung máy móc vào cùng test. Chú ý matcher kiểu `any(StoredOrder.class)` không khớp `null`; nếu cần cấm cả `save(null)` thì chọn matcher hoặc phạm vi verification thích hợp.

## 6. Kịch bản lỗi và input không hợp lệ

### Khi cổng tồn kho báo lỗi tạm thời

Theo chính sách của `OrderService`, `StockTemporarilyUnavailable` được bắt và chuyển thành `RETRY_REQUIRED`; không được lưu đơn trong trường hợp này.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

// Đoạn này là method @Test đặt trong OrderSpringBootTest bên trên.
@Test
void congTonKhoLoiThiTraRetryVaKhongLuu() {
    when(stock.reserve("SKU-9", 1)).thenThrow(
        new StockTemporarilyUnavailable("Inventory timeout")
    );

    OrderResult actual = service.place(
        new PlaceOrder("ORD-19", "SKU-9", 1)
    );

    assertEquals(
        new OrderResult("ORD-19", OrderStatus.RETRY_REQUIRED),
        actual
    );
    verifyNoInteractions(writer);
}
~~~

Ví dụ này minh họa một method test **có thể bổ sung vào class ở mục 4**; không phải file Java độc lập có đủ import và field. Vì SUT đã xử lý exception, `assertThrows` không phù hợp cho nhánh này. Nếu hợp đồng yêu cầu ngoại lệ lan ra, khi ấy nên dùng `assertThrows(...)`.

### Khi input không hợp lệ

SUT phải từ chối trước khi gọi bất kỳ cộng tác viên nào:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verifyNoInteractions;

// Method @Test trong cùng class, dùng field đã được Spring/Mockito inject.
@Test
void soLuongBangKhongThiKhongGoiPhuThuoc() {
    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(
            new PlaceOrder("ORD-20", "SKU-7", 0)
        )
    );

    verifyNoInteractions(stock, writer);
}
~~~

Không nên stub `stock.reserve(...)` trong test này: stub sẽ không được sử dụng nếu SUT kiểm tra input đúng, làm test nhiễu và có thể bị strict stubbing báo `UnnecessaryStubbingException`.

## 7. Hỗ trợ stack cũ với `@MockBean`

Ở những dự án Spring Boot dùng API legacy, các test cùng ý tưởng có thể khai báo:

~~~java
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;

@SpringBootTest(classes = OrderSpringBootTest.TestApplication.class)
class OrderSpringBootLegacyTest {
    @MockBean StockGateway stock;
    @MockBean OrderWriter writer;

    @Autowired OrderService service;

    // @Test: when(stock.reserve(...)).thenReturn(...);
    // rồi gọi service.place(...) và assert/verify.
}
~~~

Về mục đích, `@MockBean` trong Spring Boot đời trước được dùng để **thêm hoặc thay một Mockito mock trong Spring ApplicationContext**. Nhưng đây là API đã được đánh dấu deprecated trong các dòng Boot mới hơn (từ Boot 3.4). Nếu dự án đã nâng cấp sang nền tảng hỗ trợ `@MockitoBean`, hãy dùng cơ chế mới theo hướng dẫn của phiên bản hiện tại.

Đừng copy import `org.springframework.test.context.bean.override.mockito.MockitoBean` vào một dự án chưa có Spring Framework phiên bản cung cấp annotation đó. Ngược lại, đừng viết hướng dẫn mới phụ thuộc vào `@MockBean` mà không nhận thức về tình trạng deprecated của nó.

## 8. Thay bean theo kiểu, theo tên và qualifier

Thay bean theo **type** là trường hợp dễ nhất khi context chỉ có **một bean ứng viên**:

~~~java
@MockitoBean
StockGateway stock;
~~~

Nếu context có hai bean `StockGateway`:

~~~java
@Configuration
class StockConfig {
    @Bean("primaryStockGateway")
    StockGateway primary() {
        return (sku, quantity) -> true;
    }

    @Bean("backupStockGateway")
    StockGateway backup() {
        return (sku, quantity) -> false;
    }
}
~~~

việc chỉ ghi `@MockitoBean StockGateway stock` có thể không đủ để xác định bean nào cần thay. Hãy chỉ rõ tên bean hoặc qualifier phù hợp:

~~~java
// Chỉ override bean có tên tương ứng.
@MockitoBean(name = "primaryStockGateway")
StockGateway primaryStock;
~~~

Và nếu SUT cần đúng bean đó:

~~~java
@Service
class InventoryFacade {
    private final StockGateway stock;

    InventoryFacade(
            @Qualifier("primaryStockGateway") StockGateway stock) {
        this.stock = stock;
    }

    boolean available(String sku) {
        return stock.reserve(sku, 1);
    }
}
~~~

Ở đây `@Qualifier` thuộc `org.springframework.beans.factory.annotation.Qualifier`. Nếu service nhận bean theo tên/qualifier, test cũng cần chỉ rõ **bean đang được SUT sử dụng**. Mock nhầm bean dự phòng sẽ làm stub không tác động đến nhánh cần kiểm tra.

Một số lưu ý với `@MockitoBean`:

- Theo cơ chế thông thường, Spring có thể **tạo mock bean mới nếu không tìm thấy bean phù hợp**, thay vì luôn bảo đảm đã thay một bean sẵn có.
- Khi cần bắt buộc phải có bean gốc được thay, có thể dùng `@MockitoBean(enforceOverride = true)` ở các phiên bản Spring hỗ trợ thuộc tính này. Điều đó giúp phát hiện sai tên bean hoặc sai cấu hình.
- Trong một số tình huống, Spring TestContext sử dụng tên field hoặc `@Qualifier` như thông tin phân biệt. Tên/qualifier không nhất quán giữa các test có thể làm tăng số context cache khác nhau.
- Không xem `@Primary` là cách sửa mọi xung đột: cần xác định **bean nào SUT thực sự inject** và vì sao.

Nếu hệ thống có nhiều bean cùng type, hãy đọc thông báo lỗi context và chọn bean dựa vào chức năng, tên và qualifier thật, không tùy tiện xóa bean khác cho test “xanh”.

## 9. Scope và các ràng buộc của bean override

Spring quản lý nhiều scope như singleton, prototype, request hoặc session. `@MockitoBean` trong Spring Test sử dụng cơ chế bean override với những ràng buộc riêng; một quy tắc quan trọng của cơ chế này là **thay thế singleton bean**. Nếu cố thay một bean non-singleton, framework có thể từ chối thay thế; trường hợp này không nên giải quyết bằng ép cast hoặc reset Mockito.

Với bean định nghĩa qua `FactoryBean`, cơ chế override cũng có quy tắc riêng; không nên mặc nhiên cho rằng việc thay “sản phẩm” của factory tương đương với thay chính factory. Các trường hợp này cần kiểm tra Javadoc đúng phiên bản và thiết kế test context rõ ràng.

**Ranh giới cần nhớ:** thay bean không đồng nghĩa loại bỏ **mọi tác dụng ngoài** của application. Các bean khác vẫn có thể được tạo lúc context khởi động, chạy initialization callback, đọc config, kết nối database hoặc kích hoạt scheduler nếu môi trường cho phép.

Ví dụ, chỉ mock `StockGateway` không ngăn một `@PostConstruct` ở bean khác thực thi hoặc một `ApplicationRunner` gọi API ngoài. Cấu hình test cần chủ động tắt các tác động không liên quan bằng profile/property/test configuration phù hợp, thay vì cho rằng một `@MockitoBean` đã cô lập toàn hệ thống.

## 10. ApplicationContext cache và lịch sử tương tác của mock

`@SpringBootTest` thường tốn chi phí hơn test Mockito thuần vì Spring phải dựng context và thực hiện auto-configuration theo cấu hình. Spring TestContext có **context caching** để các test có cấu hình tương đương dùng lại context.

Việc này tạo hai vấn đề cần phân biệt:

### 10.1. Context dùng lại không đồng nghĩa dữ liệu nghiệp vụ tự reset

Nếu context có một singleton fake repository chứa `Map` hoặc một service có `counter`, state của bean có thể còn sau test trước khi cùng context được dùng lại. Mock thay `StockGateway` cũng không tự làm rỗng dữ liệu trong bean khác.

Với fixture có state, lựa chọn tốt thường là:

- Dùng mock cho cổng ngoài, rồi chỉ verify tác động cần thiết.
- Cung cấp fake với API dọn dữ liệu rõ ràng qua `@BeforeEach` nếu phải kiểm tra trạng thái trong bộ nhớ.
- Dùng test configuration riêng hoặc cách ly dữ liệu bằng transaction/cleanup phù hợp.
- Chỉ dùng `@DirtiesContext` khi thật sự cần bỏ context bị thay đổi không thể dọn sạch, vì việc tạo lại context gây tốn thời gian.

### 10.2. Mock bean cũng có vòng đời reset riêng

Trong cơ chế Spring Test Mockito bean override, mock có chính sách reset theo test method (có thể cấu hình qua API `MockReset` ở những phiên bản hỗ trợ). Với thiết lập mặc định, framework thường reset mock giữa các test để không mang stubbing/lịch sử verification từ kịch bản trước.

**Nhưng không được suy ra** rằng Spring đã reset mọi singleton, fake, dữ liệu database, static field hoặc đối tượng SUT có state. Nếu test chỉ pass khi được chạy theo thứ tự nhất định, hãy kiểm tra cả state của bean thật lẫn việc tạo fixture, không chỉ thêm `Mockito.reset(...)`.

Việc thay/mock bean cũng tham gia cấu hình context; tập override hoặc qualifier khác nhau giữa các test có thể tạo **context cache key khác nhau**, làm suite khởi động nhiều context. Giữ cấu hình test nhất quán theo mục tiêu kiểm thử, nhưng **không** gom mọi mock của cả hệ thống vào một base class chỉ để tối ưu cache.

## 11. Test với HTTP layer: `@SpringBootTest` và `MockMvc`

Khi cần xác minh request HTTP đi qua controller, Spring MVC, service và những bean đã thay, có thể kết hợp:

~~~java
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@SpringBootTest
@AutoConfigureMockMvc
class OrderHttpIntegrationTest {
    @MockitoBean StockGateway stock;
    @MockitoBean OrderWriter writer;

    // @Autowired MockMvc mvc;
    // @Test: when(stock.reserve(...)).thenReturn(true);
    // sau đó mvc.perform(post("/orders")...) rồi kiểm tra status/body.
}
~~~

**Đây là khung test**, cần có controller, routing, JSON model và security configuration thật của ứng dụng mới hoàn chỉnh. `MockMvc` gửi request qua MVC infrastructure **trong JVM**, không bắt buộc mở HTTP server thật. Import `AutoConfigureMockMvc` trong khung trên phản ánh cách tổ chức package thường gặp ở Spring Boot 3.x; với các dòng Boot mới thay đổi cấu trúc module test, hãy dùng package tương ứng với dependency thực tế.

Khi chỉ muốn test controller/MVC và không cần toàn bộ application, một test slice như `@WebMvcTest` có thể nhanh hơn. Ngược lại, khi yêu cầu là kiểm tra wiring giữa nhiều bean production, `@SpringBootTest` là lựa chọn có ý nghĩa.

Cân nhắc ranh giới:

| Điều cần chứng minh | Loại test thường phù hợp |
| --- | --- |
| Thuật toán của `OrderService` với các cổng giả | JUnit 5 + Mockito thuần, không cần Spring. |
| Spring tạo SUT và inject đúng bean đã override | `@SpringBootTest` + `@MockitoBean` / API phù hợp phiên bản. |
| Routing, validation, JSON, MVC advice | `@WebMvcTest` hoặc `@SpringBootTest` + `MockMvc` tùy phạm vi. |
| SQL/JPA mapping hoặc transaction thật | Integration test với database thử nghiệm/phù hợp; không mock toàn bộ repository nếu mục tiêu là database. |
| HTTP client thực sự gửi/nhận đúng protocol | Contract/integration test với server kiểm thử; mock bean không chứng minh transport thật. |

## 12. Vì sao `@Mock` + `@InjectMocks` không thay thế được context?

Trong unit test thuần:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceUnitTest {
    @Mock StockGateway stock;
    @Mock OrderWriter writer;

    @InjectMocks OrderService service;

    @Test
    void tinhQuyetDinhKhiConHang() {
        when(stock.reserve("SKU-7", 2)).thenReturn(true);

        OrderResult actual = service.place(
            new PlaceOrder("ORD-17", "SKU-7", 2)
        );

        assertEquals(
            new OrderResult("ORD-17", OrderStatus.CONFIRMED),
            actual
        );
    }
}
~~~

`@InjectMocks` là cơ chế Mockito cố gắng tạo/tiêm các mock vào SUT, **không** yêu cầu Spring dựng bean, không xử lý `@Configuration` hoặc kiểm tra profile/qualifier của application. Ví dụ này kiểm tra **logic service**, không kiểm tra wiring Spring.

Nếu muốn luồng phụ thuộc minh bạch hơn, có thể bỏ `@InjectMocks` và tự gọi `new OrderService(stock, writer)` trong `@BeforeEach`. Hai cách đều phù hợp với unit test nhỏ; không cần khởi động Spring context chỉ để kiểm tra một phép quyết định đơn giản.

**Không trộn `@InjectMocks` và `@Autowired` trên cùng SUT chỉ vì không hiểu đối tượng nào đang được gọi.** Khi test cần Spring wiring, lấy SUT từ `@Autowired`; khi test cần logic thuần, tự tạo SUT hoặc dùng Mockito injection rõ ràng.

## 13. Lỗi thường gặp khi thay phụ thuộc

| Triệu chứng | Nguyên nhân có thể gặp | Cách xử lý |
| --- | --- | --- |
| Stub `when(...)` không ảnh hưởng service | Mock là `@Mock` local, SUT lấy bean khác từ Spring. | Dùng annotation override bean phù hợp phiên bản hoặc dựng SUT thủ công nếu chỉ unit test. |
| `NullPointerException` khi `when(mock.method())` | `@Mock` không được khởi tạo; nhầm giữa Spring và Mockito extension. | Dùng đúng cơ chế khởi tạo annotation; `@MockitoBean` cần Spring TestContext. |
| Context không khởi động do nhiều bean cùng type | Không xác định được bean cần inject/override. | Dùng tên bean, `@Qualifier`, kiểm tra injection target. |
| Mock được tạo nhưng bean gốc không tồn tại | Cơ chế replace-or-create có thể thêm bean mới. | Khi cần bắt buộc thay bean có sẵn, dùng `enforceOverride = true` nếu phiên bản hỗ trợ. |
| Không tìm thấy `@MockitoBean` khi compile | Phiên bản Spring Test chưa có annotation hoặc import sai. | Kiểm tra phiên bản Framework/Boot, dùng API tương ứng. |
| Cảnh báo deprecated trên `@MockBean` | Dùng API legacy ở Boot mới. | Lên kế hoạch chuyển sang bean override mới theo phiên bản, kiểm tra hành vi khác biệt. |
| `Wanted but not invoked` | SUT dùng bean khác, nhánh code không chạy hoặc mock sai qualifier. | Kiểm tra bean được inject, input và nhánh nghiệp vụ; tránh verify tùy tiện. |
| `UnnecessaryStubbingException` | Stub ở setup nhưng kịch bản không dùng. | Stub sát test cần nó, không tắt strictness theo thói quen. |
| Test pass riêng, fail khi chạy suite | State của singleton/fake/database hoặc cấu hình cache/reset không sạch. | Tạo/cleanup fixture riêng, xem vòng đời context và data, chỉ dùng `@DirtiesContext` khi cần. |
| Test khởi động chậm | Quá nhiều `@SpringBootTest` và các tổ hợp override khác nhau. | Dùng unit test/slice khi đủ, chia mục tiêu wiring riêng. |
| Mockito test xanh nhưng adapter production lỗi | Bean đã mock nên HTTP/SQL thật không chạy. | Thêm integration/contract test đúng tầng. |
| Test phụ thuộc thứ tự hoặc chạy song song dễ lỗi | Mock/fake và singleton state chia sẻ giữa test/context. | Cô lập state và chú ý context cache, transaction, parallel execution. |

Một lỗi kiến trúc thường gặp là mock cả `OrderService` đang cần kiểm thử, rồi assert rằng controller trả đúng dữ liệu mà chính test đã stub. Bài đó chỉ kiểm tra routing/mapping ở controller, **không còn kiểm tra logic của OrderService**. Chọn ranh giới mock theo câu hỏi kiểm thử, không theo số lượng bean có thể thay.

## 14. Bài tập: thay đúng bean có qualifier và không mock thừa

Giả sử application có hai cổng tồn kho:

~~~java
@Configuration
class InventoryConfiguration {
    @Bean("warehouseInventory")
    StockGateway warehouseInventory() {
        return (sku, quantity) -> true;
    }

    @Bean("partnerInventory")
    StockGateway partnerInventory() {
        return (sku, quantity) -> false;
    }
}
~~~

Một `OrderService` trong production nhận `@Qualifier("partnerInventory") StockGateway` qua constructor, còn `OrderWriter` là bean lưu đơn.

**Yêu cầu:**

1. Viết `@SpringBootTest` và chọn đúng bean tồn kho để override bằng `@MockitoBean(name = "partnerInventory")`; giải thích vì sao chỉ ghi `@Mock StockGateway inventory` không đủ.
2. Stub bean đã thay để `reserve("SKU-7", 2)` trả `true`, rồi gọi `OrderService` được `@Autowired`.
3. Assert kết quả là `CONFIRMED` và verify lưu `StoredOrder` có dữ liệu đúng.
4. Viết kịch bản khi tồn kho trả `false` và chứng minh không lưu đơn.
5. Nếu bỏ bean `partnerInventory` khỏi configuration, làm cách nào để test **bắt buộc fail** thay vì âm thầm thêm mock mới?
6. Nếu chỉ muốn kiểm tra nhánh `true`/`false` của service mà không kiểm tra Spring wiring, có cần `@SpringBootTest` không?
7. Giải thích nguy cơ khi một test thay bean bằng `@MockitoBean`, test khác dùng fake singleton có state trong cùng context hoặc cùng suite.

**Gợi ý:**

~~~java
// Bên trong một test class dùng Spring Framework hỗ trợ MockitoBean:
@MockitoBean(name = "partnerInventory", enforceOverride = true)
StockGateway inventory;

@MockitoBean
OrderWriter writer;

@Autowired
OrderService service;

// Trong @Test thành công:
when(inventory.reserve("SKU-7", 2)).thenReturn(true);
OrderResult result = service.place(
    new PlaceOrder("ORD-7", "SKU-7", 2)
);
assertEquals(
    new OrderResult("ORD-7", OrderStatus.CONFIRMED),
    result
);
verify(writer).save(
    new StoredOrder("ORD-7", "SKU-7", 2)
);
~~~

Khung trên giả định `OrderService` thực sự được Spring cấu hình inject bean `partnerInventory` và bean `OrderWriter` đã tồn tại; các import và bean ứng dụng được cung cấp trong bài tập. Nếu project không có `enforceOverride` do phiên bản cũ, phải kiểm tra phương án tương đương mà stack hỗ trợ và xác nhận bean mục tiêu tồn tại.

## 15. Checklist khi dùng `@SpringBootTest` và Mockito

- Test thực sự cần **Spring wiring/configuration**, hay chỉ cần unit test thuần cho service?
- Đã xác định **SUT thật** và đúng cổng phụ thuộc cần cô lập chưa?
- Annotation thay bean có tương thích phiên bản Framework/Boot của dự án không?
- Mock có ở **ApplicationContext** và được inject đúng vào SUT, thay vì chỉ là biến local của test?
- Nếu có nhiều bean cùng type, đã dùng tên/qualifier đúng đối tượng cần thay?
- Nếu muốn chắc chắn thay bean có sẵn, có cấu hình kiểm tra mục tiêu override phù hợp?
- Những bean chưa mock có thể thực hiện I/O ở startup không? Đã cấu hình test profile/property an toàn?
- Stubbing đặt sát kịch bản để tránh `UnnecessaryStubbingException`?
- Test assert **kết quả nghiệp vụ**, chỉ verify tác động thật sự cần thiết và đối số có ý nghĩa?
- Có tránh `verifyNoMoreInteractions` hoặc `times(n)` không thuộc hợp đồng?
- Có hiểu context cache, reset mock và state của fake/singleton/database là những vấn đề khác nhau?
- Có tránh lạm dụng `@DirtiesContext` và quá nhiều context cấu hình khác nhau?
- Có bài integration/contract test riêng cho phần adapter ngoài đã được thay bằng mock?
- Nếu dùng `@MockBean` legacy, có ghi nhận kế hoạch tương thích khi nâng cấp Spring?

**Tài liệu tra cứu chính thức:** [Spring Framework TestContext — Mockito Bean Override](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html), [Spring Boot — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/reference/testing/spring-boot-applications.html), [Spring Framework — Context Caching](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework/ctx-management/caching.html) và [Mockito documentation](https://site.mockito.org/). Đối chiếu với **phiên bản dependency thực tế** vì bean override và API test thay đổi theo các đời Spring.

**Ghi nhớ:** Trong `@SpringBootTest`, muốn thay phụ thuộc của **bean do Spring quản lý**, phải thay nó **bên trong ApplicationContext** bằng cơ chế bean override phù hợp phiên bản, chẳng hạn `@MockitoBean`; `@Mock` đơn lẻ không làm việc đó. Test nên giữ SUT thật, stub đúng cổng I/O, assert kết quả và verify tác động quan trọng. Đồng thời cần quản lý context cache, singleton state và các bean khác có thể gây I/O. Làm đúng ranh giới sẽ giúp test Spring vừa có giá trị về wiring, vừa tránh quá chậm hoặc dễ vỡ khi refactor.

