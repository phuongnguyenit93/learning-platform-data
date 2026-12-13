# Kiểm chứng chuỗi lời gọi liên quan qua nhiều phụ thuộc

## 1. Vì sao thứ tự lời gọi đôi khi là một phần của nghiệp vụ?

Một unit test có thể xác nhận dịch vụ đã gọi đúng các phụ thuộc nhưng vẫn bỏ sót một lỗi quan trọng: **các hành động xảy ra sai thứ tự**.

Ví dụ, dịch vụ đặt hàng cần thực hiện:

1. Giữ số lượng hàng được yêu cầu.
2. Thu tiền cho đơn hàng.
3. Lưu đơn hàng đã thanh toán.
4. Gửi thông báo xác nhận.

Nếu dịch vụ **thu tiền trước khi giữ hàng**, người mua có thể bị tính tiền cho sản phẩm không còn tồn kho. Nếu dịch vụ **gửi xác nhận trước khi lưu đơn**, khách có thể nhận thông báo về một đơn hàng chưa được ghi nhận. Những tương tác này có ràng buộc về **trình tự**, không chỉ về việc chúng đã xảy ra hay chưa.

Mockito cung cấp **`InOrder`** để kiểm chứng thứ tự tương tác, kể cả khi các lời gọi đi qua **nhiều mock khác nhau**:

~~~java
InOrder sequence = inOrder(inventory, payments, repository, notifications);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(expectedOrder);
sequence.verify(notifications).send("ORD-42", "CUS-9");
~~~

Bài thuộc chương **Thứ tự lời gọi** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**. Toàn module thực hành dùng test double và Mockito để cô lập phụ thuộc trong unit test Java: stubbing, argument matcher, `verify`, `ArgumentCaptor`, phân biệt mock/stub/fake/spy, và đặc biệt là **kiểm thử tương tác vừa đủ để test không dễ vỡ khi refactor**.

Sau bài học, bạn có thể:

- Chỉ ra khi nào thứ tự tương tác là hợp đồng nghiệp vụ, khi nào chỉ là chi tiết triển khai.
- Dùng `Mockito.inOrder(mockA, mockB, ...)` để kiểm chứng thứ tự xuyên qua nhiều phụ thuộc.
- Phân biệt `InOrder.verify(...)` với nhiều lời gọi `verify(...)` độc lập.
- Kiểm chứng nhánh thành công, nhánh thanh toán thất bại và thao tác bù trừ.
- Hiểu rằng `InOrder` không mặc nhiên yêu cầu hai lời gọi phải đứng **liền nhau** và không tự kiểm tra mọi tương tác.
- Kết hợp `InOrder` với argument matcher, `ArgumentCaptor`, `times` và `verifyNoInteractions` có chủ đích.

## 2. verify thông thường không kiểm tra trình tự

Giả sử sau khi gọi một dịch vụ, test viết:

~~~java
verify(inventory).reserve("BOOK-1", 2);
verify(payments).charge("CUS-9", new BigDecimal("30.00"));
~~~

Hai verification này khẳng định rằng:

- `inventory.reserve(...)` đã được gọi đúng một lần với đối số khớp.
- `payments.charge(...)` đã được gọi đúng một lần với đối số khớp.

**Chúng không khẳng định lời gọi nào đến trước.** Cả hai implementation bên dưới đều thỏa hai verification riêng lẻ:

~~~java
// Trình tự A: đúng hợp đồng.
inventory.reserve(sku, quantity);
payments.charge(customerId, total);

// Trình tự B: sai hợp đồng, nhưng vẫn có đủ hai lời gọi.
payments.charge(customerId, total);
inventory.reserve(sku, quantity);
~~~

Nếu tính đúng thứ tự là điều kiện để bảo vệ nghiệp vụ, test cần một kiểm tra khác.

### 2.1. InOrder giải quyết khoảng trống đó

~~~java
InOrder sequence = inOrder(inventory, payments);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("CUS-9", new BigDecimal("30.00"));
~~~

Ở đây, Mockito kiểm tra rằng lời gọi `reserve` phù hợp **xảy ra trước** lời gọi `charge` phù hợp. Nếu thực tế có `charge` rồi mới `reserve`, kiểm tra thứ tự thất bại, dù cả hai lời gọi đều tồn tại.

Điều cần ghi nhớ: **chính thứ tự các dòng `sequence.verify(...)` diễn đạt trình tự kỳ vọng**. Việc gọi `verify(...)` theo thứ tự từ trên xuống trong code test, nhưng **không** dùng `InOrder`, không tạo ra kiểm tra trình tự.

## 3. Những loại trình tự nào đáng được bảo vệ?

Không phải mọi thứ tự đều có giá trị nghiệp vụ. Một test dễ vỡ khi nó cố buộc implementation giữ nguyên mọi bước nhỏ sau mỗi lần refactor.

| Chuỗi tương tác | Có nên kiểm tra thứ tự? | Lý do |
| --- | --- | --- |
| Giữ hàng **trước** khi thu tiền | **Có** | Tránh thu tiền khi chưa chắc có hàng |
| Lưu đơn **trước** khi gửi xác nhận | **Có** | Không thông báo về đơn chưa được ghi nhận |
| Thanh toán lỗi, sau đó **trả lại phần hàng đã giữ** | **Có** | Thao tác bù trừ phải xảy ra sau lỗi |
| Đọc một trường từ DTO trước khi đọc trường khác | Thường **không** | Chi tiết triển khai không ảnh hưởng kết quả |
| Gọi `logger.debug` trước hay sau một phép tính thuần | Thường **không** | Thứ tự log ít khi là hợp đồng của unit |
| Tạo `BigDecimal` trước hay sau khi lấy một hằng số | **Không** | Đây không phải tương tác có ý nghĩa |
| Gửi sự kiện “đơn đã lưu” sau thao tác lưu | **Có**, nếu đó là hợp đồng | Thứ tự liên quan tính nhất quán của sự kiện |

Cách chọn hợp lý: nếu đảo hai lời gọi có thể làm hệ thống **thu sai tiền, ghi sai trạng thái hoặc tạo tác dụng phụ không hợp lệ**, thứ tự rất đáng kiểm tra. Nếu đảo hai thao tác vẫn giữ nguyên kết quả và hợp đồng bên ngoài, đừng ràng buộc test vào chúng.

## 4. Bài toán xuyên suốt: OrderService có bốn phụ thuộc

Ta xây dựng một `OrderService` nhỏ có bốn cộng tác viên:

- `InventoryPort`: giữ hàng và giải phóng hàng đã giữ.
- `PaymentGateway`: thu tiền; có thể ném ngoại lệ khi thanh toán bị từ chối.
- `OrderRepository`: lưu đơn sau khi thanh toán.
- `ConfirmationSender`: gửi xác nhận sau khi đơn đã được lưu.

Các phụ thuộc đều là những **ranh giới** phù hợp để thay bằng Mockito mock trong unit test; không phải khởi động database, kết nối thanh toán hoặc gửi email thật.

~~~mermaid
flowchart TD
    A["OrderService.place(request)"] --> B{"Request hợp lệ?"}
    B -- "Không" --> X["IllegalArgumentException; không gọi phụ thuộc"]
    B -- "Có" --> C["1. InventoryPort.reserve"]
    C --> D{"Giữ hàng thành công?"}
    D -- "Không" --> Y["OutOfStockException; không thanh toán"]
    D -- "Có" --> E["2. PaymentGateway.charge"]
    E --> F{"Thanh toán thành công?"}
    F -- "Không" --> G["InventoryPort.release"]
    G --> H["Ném PaymentDeclinedException"]
    F -- "Có" --> I["3. OrderRepository.save"]
    I --> J["4. ConfirmationSender.send"]
    J --> K["Trả OrderReceipt"]
~~~

Đối với kịch bản thành công, trình tự nghiệp vụ cần bảo vệ là:

**reserve → charge → save → send**

Đối với kịch bản thanh toán bị từ chối, trình tự quan trọng là:

**reserve → charge (ném lỗi) → release**

Và trong nhánh lỗi đó, **không được** lưu đơn hoặc gửi xác nhận.

### 4.1. Mã Java đầy đủ của SUT

Ví dụ dùng Java 17 để có `record`. Lưu nội dung sau vào `src/main/java/com/example/orders/OrderService.java`:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class OrderService {
    private final InventoryPort inventory;
    private final PaymentGateway payments;
    private final OrderRepository repository;
    private final ConfirmationSender confirmations;

    public OrderService(
            InventoryPort inventory,
            PaymentGateway payments,
            OrderRepository repository,
            ConfirmationSender confirmations) {
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.repository = Objects.requireNonNull(repository);
        this.confirmations = Objects.requireNonNull(confirmations);
    }

    public OrderReceipt place(OrderRequest request) {
        Objects.requireNonNull(request, "request");

        if (request.orderId() == null
                || request.orderId().isBlank()
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0
                || request.unitPrice() == null
                || request.unitPrice().signum() <= 0) {
            throw new IllegalArgumentException("Invalid order request");
        }

        BigDecimal total = request.unitPrice().multiply(
                BigDecimal.valueOf(request.quantity()));

        // 1. Phải giữ hàng trước khi yêu cầu thanh toán.
        inventory.reserve(request.sku(), request.quantity());

        String paymentId;
        try {
            // 2. Chỉ thanh toán khi giữ hàng đã thành công.
            paymentId = payments.charge(request.customerId(), total);
        } catch (PaymentDeclinedException ex) {
            // Trả lại lượng hàng đã giữ sau khi thanh toán bị từ chối.
            inventory.release(request.sku(), request.quantity());
            throw ex;
        }

        Order order = new Order(
                request.orderId(),
                request.customerId(),
                request.sku(),
                request.quantity(),
                total,
                paymentId);

        // 3. Chỉ lưu đơn sau khi thanh toán thành công.
        repository.save(order);

        // 4. Chỉ xác nhận sau khi đã yêu cầu lưu đơn.
        confirmations.send(
                request.orderId(), request.customerId());

        return new OrderReceipt(
                request.orderId(), total, paymentId);
    }
}

record OrderRequest(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal unitPrice) {}

record Order(
        String orderId,
        String customerId,
        String sku,
        int quantity,
        BigDecimal total,
        String paymentId) {}

record OrderReceipt(
        String orderId,
        BigDecimal total,
        String paymentId) {}

interface InventoryPort {
    void reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentGateway {
    String charge(String customerId, BigDecimal amount);
}

interface OrderRepository {
    void save(Order order);
}

interface ConfirmationSender {
    void send(String orderId, String customerId);
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String message) {
        super(message);
    }
}
~~~

Lưu ý về phạm vi: ví dụ chỉ xử lý một trường hợp bù trừ cụ thể (**thanh toán bị từ chối**). Hệ thống production cần thêm chính sách xử lý lỗi khi lưu đơn hoặc gửi thông báo thất bại, tính idempotency, giao dịch, outbox và việc thanh toán có thể rơi vào trạng thái chưa xác định. Một lời gọi `repository.save(...)` trên mock không chứng minh dữ liệu đã được ghi bền vững.

**Mục tiêu của ví dụ là kiểm tra trình tự điều phối**, không xây dựng quy trình thanh toán production hoàn chỉnh.

## 5. Chuẩn bị JUnit Jupiter, Mockito và Gradle

Ví dụ sử dụng Java 17 trở lên, JUnit Jupiter và Mockito tích hợp với Jupiter. Với `build.gradle` (Groovy DSL):

~~~groovy
plugins {
    id 'java'
}

repositories {
    mavenCentral()
}

java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(17)
    }
}

dependencies {
    testImplementation platform('org.junit:junit-bom:5.11.4')
    testImplementation 'org.junit.jupiter:junit-jupiter'
    testImplementation 'org.mockito:mockito-junit-jupiter:5.15.2'
    testRuntimeOnly 'org.junit.platform:junit-platform-launcher'
}

tasks.named('test', Test) {
    useJUnitPlatform()
}
~~~

Đây là ví dụ phiên bản cụ thể để thực hành, không khẳng định là bộ thư viện mới nhất.

Cấu trúc thư mục:

~~~text
src/
├── main/java/com/example/orders/
│   └── OrderService.java
└── test/java/com/example/orders/
    └── OrderServiceTest.java
~~~

Chạy lớp test bằng Gradle Wrapper:

~~~powershell
# Windows PowerShell, từ thư mục gốc dự án
.\gradlew.bat test --tests "com.example.orders.OrderServiceTest"
~~~

~~~bash
# macOS/Linux, từ thư mục gốc dự án
./gradlew test --tests 'com.example.orders.OrderServiceTest'
~~~

Không cần chạy hệ thống thanh toán, tồn kho hoặc SMTP thật: Mockito sẽ thay các cổng đó trong unit test.

## 6. Unit test kiểm chứng thứ tự qua bốn mock

Lưu nội dung sau vào `src/test/java/com/example/orders/OrderServiceTest.java`:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertSame;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.doThrow;
import static org.mockito.Mockito.inOrder;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InOrder;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class OrderServiceTest {
    @Mock InventoryPort inventory;
    @Mock PaymentGateway payments;
    @Mock OrderRepository repository;
    @Mock ConfirmationSender confirmations;

    private OrderService service;

    @BeforeEach
    void setUp() {
        service = new OrderService(
                inventory, payments, repository, confirmations);
    }

    private OrderRequest validRequest() {
        return new OrderRequest(
                "ORD-42",
                "CUS-9",
                "BOOK-1",
                2,
                new BigDecimal("15.00"));
    }

    @Test
    void reservesThenChargesThenSavesThenConfirms() {
        when(payments.charge(
                "CUS-9", new BigDecimal("30.00")))
                .thenReturn("PAY-17");

        OrderReceipt actual = service.place(validRequest());

        assertEquals(
                new OrderReceipt(
                        "ORD-42",
                        new BigDecimal("30.00"),
                        "PAY-17"),
                actual);

        Order expectedSaved = new Order(
                "ORD-42",
                "CUS-9",
                "BOOK-1",
                2,
                new BigDecimal("30.00"),
                "PAY-17");

        InOrder sequence = inOrder(
                inventory, payments, repository, confirmations);

        sequence.verify(inventory).reserve("BOOK-1", 2);
        sequence.verify(payments).charge(
                "CUS-9", new BigDecimal("30.00"));
        sequence.verify(repository).save(expectedSaved);
        sequence.verify(confirmations).send("ORD-42", "CUS-9");
    }

    @Test
    void releasesStockAfterDeclinedPayment() {
        PaymentDeclinedException declined =
                new PaymentDeclinedException("Card declined");

        when(payments.charge(
                "CUS-9", new BigDecimal("30.00")))
                .thenThrow(declined);

        PaymentDeclinedException actualError = assertThrows(
                PaymentDeclinedException.class,
                () -> service.place(validRequest()));

        assertSame(declined, actualError);

        InOrder sequence = inOrder(inventory, payments);

        sequence.verify(inventory).reserve("BOOK-1", 2);
        sequence.verify(payments).charge(
                "CUS-9", new BigDecimal("30.00"));
        sequence.verify(inventory).release("BOOK-1", 2);

        verifyNoInteractions(repository, confirmations);
    }

    @Test
    void doesNotChargeWhenReservationFails() {
        doThrow(new OutOfStockException("No stock"))
                .when(inventory)
                .reserve("BOOK-1", 2);

        assertThrows(
                OutOfStockException.class,
                () -> service.place(validRequest()));

        verify(inventory).reserve("BOOK-1", 2);
        verify(inventory, never()).release("BOOK-1", 2);
        verifyNoInteractions(payments, repository, confirmations);
    }

    @Test
    void rejectsInvalidRequestBeforeExternalCalls() {
        OrderRequest invalid = new OrderRequest(
                "ORD-42", "CUS-9", "BOOK-1",
                0, new BigDecimal("15.00"));

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(invalid));

        verifyNoInteractions(
                inventory, payments, repository, confirmations);
    }
}
~~~

### 6.1. Điều test thành công thật sự bảo vệ

Bài test `reservesThenChargesThenSavesThenConfirms` có hai lớp kiểm tra:

**Assertion kết quả:**

~~~java
assertEquals(
        new OrderReceipt(
                "ORD-42", new BigDecimal("30.00"), "PAY-17"),
        actual);
~~~

Assertion xác minh kết quả nghiệp vụ mà `OrderService` trả cho người gọi.

**Verification theo thứ tự:**

~~~java
InOrder sequence = inOrder(
        inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(expectedSaved);
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

Verification xác minh những tác động bên ngoài được yêu cầu theo thứ tự có ý nghĩa. Nếu ai đó refactor code thành “gửi xác nhận trước khi lưu đơn”, assertion `OrderReceipt` có thể vẫn đúng nhưng `InOrder` sẽ phát hiện sự thay đổi sai hợp đồng.

### 6.2. Điều test thanh toán thất bại thật sự bảo vệ

Trong `releasesStockAfterDeclinedPayment`, Mockito mô phỏng cổng thanh toán ném `PaymentDeclinedException`. Test kiểm tra:

1. Ngoại lệ được truyền ra đúng như chính sách của ví dụ.
2. `reserve` xảy ra trước `charge`.
3. `release` xảy ra sau `charge` thất bại.
4. `repository` và `confirmations` không có tương tác.

Điểm đáng chú ý: `inventory` xuất hiện **hai lần** trong một chuỗi `InOrder`: đầu tiên `reserve`, sau đó `release`. `InOrder` có thể theo dõi nhiều phương thức trên cùng một mock **và** các phương thức của mock khác xen giữa.

### 6.3. Vì sao nhánh dữ liệu sai không cần InOrder?

Khi request không hợp lệ, hợp đồng yêu cầu **không gọi bất kỳ phụ thuộc nào**. `verifyNoInteractions(...)` diễn đạt trực tiếp điều đó. Không có chuỗi lời gọi nào để sắp thứ tự.

Tương tự, ở nhánh giữ hàng thất bại, test chỉ cần xác minh đã yêu cầu reserve và **không gọi** thanh toán, lưu, thông báo hay release sai. Dùng `InOrder` ở mọi test là thừa.

## 7. Tạo InOrder với nhiều mock đúng cách

Cách dùng chuẩn:

~~~java
InOrder sequence = inOrder(mockA, mockB, mockC);
sequence.verify(mockA).operationA();
sequence.verify(mockC).operationC();
~~~

Một số nguyên tắc quan trọng:

- `inOrder(mockA, mockB, mockC)` đăng ký **các mock cần theo dõi**.
- `sequence.verify(...)` là verification theo thứ tự. Dùng đúng đối tượng mock đã được truyền cho SUT.
- Lời gọi tới mock **không đưa vào `inOrder`** sẽ không thuộc phạm vi trình tự đó.
- Thứ tự các tham số trong `inOrder(mockA, mockB, mockC)` **không phải** thứ tự kỳ vọng; thứ tự kỳ vọng được thể hiện bởi các dòng `sequence.verify(...)`.
- Có thể dùng `InOrder` với **một mock duy nhất** khi cần kiểm tra nhiều phương thức trên mock đó. Tuy nhiên, bài này tập trung vào chuỗi **qua nhiều phụ thuộc**.

### 7.1. Chỉ đưa những mock liên quan vào chuỗi

Nếu một test chỉ muốn bảo vệ “giữ hàng trước khi thu tiền”, có thể viết:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

Không bắt buộc phải thêm `repository` và `confirmations`. Ngược lại, nếu hợp đồng là “lưu xong mới gửi xác nhận”, có thể chỉ theo dõi hai mock này:

~~~java
InOrder sequence = inOrder(repository, confirmations);
sequence.verify(repository).save(expectedSaved);
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

Đây là cách giảm độ phụ thuộc vào những chi tiết không cần thiết: test chỉ mô tả **quan hệ thứ tự cần bảo vệ**.

### 7.2. Thứ tự truyền vào inOrder không ép thứ tự thực thi

Hai lệnh khởi tạo dưới đây cho cùng một tập mock cần theo dõi:

~~~java
InOrder first = inOrder(inventory, payments);
InOrder second = inOrder(payments, inventory);
~~~

Không thể chỉ đổi thứ tự tham số để đổi quy tắc nghiệp vụ. Điều quan trọng là các câu `verify` sau đó. Với cùng lịch sử lời gọi `reserve` rồi `charge`, cả hai đối tượng `InOrder` đều có thể xác minh chuỗi reserve → charge khi được gọi bằng các dòng `verify` tương ứng.

## 8. InOrder xác minh thứ tự tương đối, không tự yêu cầu liền kề

Một nhầm lẫn phổ biến là cho rằng:

~~~java
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

đồng nghĩa “`charge` phải xảy ra **ngay lập tức** sau `reserve`”. Thực tế, **InOrder kiểm tra thứ tự tương đối của những tương tác được chọn**, không mặc nhiên buộc hai tương tác phải kề nhau.

Ví dụ SUT có thể thực hiện:

~~~text
inventory.reserve("BOOK-1", 2)
metrics.increment("stock_reserved")
payments.charge("CUS-9", 30.00)
repository.save(order)
confirmations.send("ORD-42", "CUS-9")
~~~

Khi test chỉ theo dõi `inventory` và `payments`, việc ghi metric nằm giữa hai lời gọi **không làm sai thứ tự** reserve → charge. Nếu metric là chi tiết kỹ thuật có thể được thêm/bớt mà không ảnh hưởng hợp đồng, tốt nhất không đưa nó vào chuỗi bắt buộc.

### 8.1. Không phải mọi lời gọi đều cần verify

Có thể xác minh **một chuỗi con có ý nghĩa** thay vì toàn bộ lịch sử của tất cả mock:

~~~java
InOrder sequence = inOrder(inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(confirmations).send("ORD-42", "CUS-9");
~~~

Đoạn trên **không xác minh** `repository.save(...)` và cũng **không bảo vệ quan hệ** “lưu trước khi xác nhận”. Vì vậy, trong một test mà quan hệ đó quan trọng, cần bổ sung lời `sequence.verify(repository).save(...)` ở vị trí thích hợp.

**Cẩn thận:** việc bỏ một lời `verify` không có nghĩa hành động đó không xảy ra. Nó chỉ có nghĩa test không đặt điều kiện trên hành động ấy.

## 9. InOrder.verifyNoMoreInteractions và giới hạn của nó

Mockito hỗ trợ:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));

sequence.verifyNoMoreInteractions();
~~~

Lệnh cuối kiểm tra rằng không có **tương tác tiếp theo chưa được xác minh trong trình tự** đối với các mock mà `sequence` theo dõi.

Điều quan trọng là **`sequence.verifyNoMoreInteractions()` không giống hoàn toàn `Mockito.verifyNoMoreInteractions(mock...)`**. Bản InOrder có thể bỏ qua những tương tác **chưa verify nhưng xảy ra trước tương tác cuối đã verify**. Vì vậy không nên coi nó là cách mặc định để chứng minh “không có bất kỳ tương tác bổ sung nào”.

Ví dụ độc lập để làm rõ:

~~~java
interface EventPort {
    void first();
    void second();
}

EventPort events = mock(EventPort.class);

events.first();
events.second();

InOrder order = inOrder(events);
order.verify(events).second();

// Có thể thành công: first() xảy ra trước second() đã verify.
order.verifyNoMoreInteractions();

// Nếu dùng kiểm tra toàn cục sau đây,
// nó phát hiện first() còn là một tương tác chưa verify:
// verifyNoMoreInteractions(events);
~~~

Đoạn trên là minh họa hành vi kiểm chứng của Mockito, **không** phải cách thường viết test nghiệp vụ. Trước khi dùng bất kỳ dạng `verifyNoMoreInteractions` nào, hãy hỏi liệu “không có lời gọi bổ sung” có thật sự là một phần của hợp đồng không.

### 9.1. Đừng lạm dụng yêu cầu kiểm tra toàn bộ lịch sử gọi

Việc thêm `verifyNoMoreInteractions` vào mọi unit test có thể làm test vỡ khi refactor thêm một metric, một log hoặc một bước gọi phụ trợ hợp lệ. Tốt hơn:

- Xác minh trình tự quan trọng như reserve → charge → save → send.
- Xác minh hành vi bị cấm như “không gửi xác nhận nếu thanh toán thất bại”.
- Để các lời gọi ngoài hợp đồng được tự do thay đổi.

Nếu thật sự cần bảo đảm một mock **không có lời gọi nào**, hãy dùng `verifyNoInteractions(mock)`. Nếu cần cấm một phương thức cụ thể, dùng `verify(mock, never()).method(...)` với matcher phù hợp.

## 10. Kết hợp InOrder với argument matcher

Matcher hoạt động trong `InOrder.verify` tương tự `Mockito.verify` thông thường.

Ví dụ, nếu chỉ muốn bảo vệ **SKU đúng**, còn số lượng chưa thuộc điều kiện của test đó:

~~~java
InOrder sequence = inOrder(inventory, payments);

sequence.verify(inventory).reserve(
        org.mockito.ArgumentMatchers.eq("BOOK-1"),
        org.mockito.ArgumentMatchers.anyInt());

sequence.verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.any(BigDecimal.class));
~~~

Khi một tham số của cùng lời gọi dùng matcher, các tham số còn lại cũng phải dùng matcher như `eq(...)`. Nếu trộn matcher với giá trị thô trong cùng lời gọi, Mockito có thể báo `InvalidUseOfMatchersException`.

**Không chọn `any()` chỉ vì muốn test dễ pass.** Với quy tắc “thu đúng tổng tiền”, matcher rộng có thể che lỗi truyền sai số tiền. Khi kết quả cần chính xác, dùng giá trị cụ thể:

~~~java
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
~~~

### 10.1. BigDecimal và điều kiện so sánh

`BigDecimal.equals` có xét scale: `new BigDecimal("30.0")` không `equals` với `new BigDecimal("30.00")`. Trong ví dụ, phép nhân `15.00 × 2` tạo `30.00`, nên verification dùng `new BigDecimal("30.00")` phù hợp.

Nếu hợp đồng chỉ yêu cầu **giá trị số bằng 30** và cho phép scale khác nhau, có thể dùng `argThat`:

~~~java
sequence.verify(payments).charge(
        org.mockito.ArgumentMatchers.eq("CUS-9"),
        org.mockito.ArgumentMatchers.argThat(amount ->
                amount != null
                && amount.compareTo(new BigDecimal("30.00")) == 0));
~~~

Matcher này vẫn kiểm tra một điều kiện nghiệp vụ có ý nghĩa; nó không chấp nhận mọi `BigDecimal` như `any(BigDecimal.class)`.

## 11. Dùng ArgumentCaptor trong kiểm chứng theo thứ tự

Nếu SUT tự dựng một đối tượng `Order`, có thể dùng **`ArgumentCaptor<Order>`** để kiểm tra object đã truyền vào repository, đồng thời xác minh nó được lưu **trước khi** gửi thông báo.

Đoạn sau là lựa chọn thay thế cho phần `InOrder` của test thành công:

~~~java
import org.mockito.ArgumentCaptor;

ArgumentCaptor<Order> savedCaptor =
        ArgumentCaptor.forClass(Order.class);

InOrder sequence = inOrder(
        inventory, payments, repository, confirmations);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(repository).save(savedCaptor.capture());
sequence.verify(confirmations).send("ORD-42", "CUS-9");

Order saved = savedCaptor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals("BOOK-1", saved.sku());
assertEquals(2, saved.quantity());
assertEquals(0, saved.total().compareTo(new BigDecimal("30.00")));
assertEquals("PAY-17", saved.paymentId());
~~~

Ở đây:

- `sequence.verify(repository).save(savedCaptor.capture())` xác minh **vị trí** của lời gọi `save` trong chuỗi và thu lại đối tượng thực tế.
- `sequence.verify(confirmations).send(...)` xác minh lời gửi thông báo nằm sau lời lưu đơn.
- Các `assertEquals` kiểm tra **nội dung của `Order`**, không chỉ thứ tự.

Trong ví dụ dùng `record`, nếu bạn đã có một `expectedSaved` rõ ràng thì `sequence.verify(repository).save(expectedSaved)` ngắn hơn. Captor đáng dùng khi đối tượng được SUT tạo có nhiều trường hoặc một số trường chỉ có thể kiểm tra sau khi gọi.

### 11.1. Captor và InOrder giải quyết hai câu hỏi khác nhau

| Công cụ | Câu hỏi |
| --- | --- |
| `InOrder` | Hành động nào xảy ra trước hành động nào? |
| `ArgumentCaptor` | Đối tượng thực tế được truyền vào là gì? |
| `times(n)` | Lời gọi khớp xảy ra bao nhiêu lần? |
| `assertEquals(...)` | Kết quả hoặc dữ liệu thực tế có đúng không? |

Có thể kết hợp các công cụ khi test thật sự cần từng câu trả lời. Nhưng đừng mặc định dùng cả bốn cho mọi kịch bản.

## 12. Trường hợp một mock được gọi nhiều lần, xen giữa các mock khác

Trong nhánh thanh toán thất bại, `inventory` được gọi hai lần:

~~~text
inventory.reserve("BOOK-1", 2)
payments.charge("CUS-9", 30.00)    // Ném PaymentDeclinedException
inventory.release("BOOK-1", 2)
~~~

Cách diễn đạt tốt nhất là kiểm tra **từng sự kiện nghiệp vụ theo thứ tự**:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(inventory).release("BOOK-1", 2);
~~~

Nếu một phương thức cụ thể của cùng mock được gọi lặp lại nhiều lần, Mockito cũng hỗ trợ verification mode:

~~~java
sequence.verify(gateway, times(2)).someMethod();
~~~

Tuy nhiên, trong kiểm chứng theo thứ tự, cách gộp nhiều lời gọi có thể mang ràng buộc chặt hơn về **cụm các lời gọi liên tiếp phù hợp**. Nếu các sự kiện quan trọng bị xen giữa bởi thao tác khác, thường rõ nhất là xác minh **từng sự kiện tại đúng vị trí** thay vì gộp số lần để che mất trình tự.

Với giới hạn số lần gọi nhưng không quan tâm thứ tự của từng lần, một verification riêng như `verify(gateway, times(2)).someMethod()` thường đủ. Chỉ bổ sung `InOrder` khi thứ tự mang ý nghĩa riêng.

## 13. Test có InOrder vẫn phải kiểm tra nhánh bị cấm

Kiểm tra trình tự không tự động đảm bảo **những hành động không nên xảy ra** đã không xảy ra.

Ví dụ ở nhánh thanh toán bị từ chối:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge(
        "CUS-9", new BigDecimal("30.00"));
sequence.verify(inventory).release("BOOK-1", 2);
~~~

Chuỗi này chưa nói gì về `repository` và `confirmations`. Nếu hợp đồng yêu cầu **không lưu đơn, không gửi thông báo**, cần kiểm tra thêm:

~~~java
verifyNoInteractions(repository, confirmations);
~~~

Nếu trong ứng dụng có tương tác hợp lệ khác với repository hoặc sender, có thể thay kiểm tra rộng bằng `never()` cho những phương thức bị cấm cụ thể:

~~~java
verify(repository, never()).save(any());
verify(confirmations, never()).send(anyString(), anyString());
~~~

Trong đoạn trên, `anyString()` **không khớp null**. Nếu cần cấm lời gọi với **bất kỳ** đối số nào, kể cả null, hãy dùng matcher tổng quát `any()` hoặc `verifyNoInteractions` khi hợp đồng cho phép. Chọn matcher dựa trên điều cần bảo vệ, không chỉ dựa trên cú pháp ngắn gọn.

## 14. Phân biệt mock, stub, fake và spy khi kiểm tra thứ tự

Các loại test double có vai trò khác nhau dù có thể được tạo bằng cùng công cụ:

| Loại / vai trò | Ví dụ trong bài | Cách kiểm tra thường phù hợp |
| --- | --- | --- |
| **Stub** | `when(payments.charge(...)).thenReturn("PAY-17")` | Tạo phản hồi cố định để SUT đi vào nhánh thành công |
| **Mock** | `inventory`, `payments`, `repository`, `confirmations` | `verify` hoặc `InOrder` nếu tương tác là hợp đồng |
| **Fake** | Repository in-memory giữ các `Order` đã lưu | Assert trạng thái sau khi chạy SUT |
| **Spy** | Bọc repository giả để theo dõi một số lời gọi, vẫn chạy code thật | Thận trọng với tác dụng phụ, chỉ dùng khi cần |

Một mock có thể được stub phản hồi và được verify trong cùng test. Nhưng **stubbing không chứng minh thứ tự**; chỉ sau khi SUT chạy và có `InOrder.verify` thì test mới kiểm chứng lịch sử tương tác.

Nếu quan hệ cần bảo vệ là trạng thái cuối của đơn hàng, fake repository với dữ liệu thật trong bộ nhớ có thể tạo test dễ hiểu hơn. Nếu quan hệ bắt buộc là “gửi sự kiện **sau** khi lưu”, `InOrder` thích hợp vì thứ tự tương tác chính là điều cần kiểm tra.

Đừng spy một client thanh toán thật hoặc repository truy cập DB thật chỉ để theo dõi thứ tự: unit test có thể tạo I/O ngoài ý muốn. Constructor injection với mock tại các ranh giới bên ngoài là lựa chọn dễ kiểm soát hơn.

## 15. Những lỗi thường gặp với InOrder

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Hai `verify` riêng đều pass nhưng thứ tự sai | `verify` thông thường không kiểm tra trình tự | Dùng `InOrder` trên các mock liên quan |
| `InOrder` không thấy một lời gọi | Mock không thuộc `inOrder(...)`, verify sai instance hoặc đối số không khớp | Kiểm tra tập mock và constructor injection |
| Test fail dù nghiệp vụ vẫn đúng sau refactor | Đang ràng buộc thứ tự của helper/log/metric | Chỉ giữ quan hệ thứ tự thực sự là hợp đồng |
| Tưởng `inOrder(a, b)` có nghĩa a phải được gọi trước b | Thứ tự tham số của factory không đặt kỳ vọng | Viết các dòng `sequence.verify` theo thứ tự mong muốn |
| Tưởng hai lời gọi phải đứng sát nhau | InOrder cho phép kiểm tra chuỗi con theo thứ tự | Chỉ thêm ràng buộc bổ sung nếu liền kề thật sự cần thiết |
| `verifyNoMoreInteractions` quá nhạy với lời gọi mới | Đang kiểm tra toàn bộ lịch sử không thuộc hợp đồng | Bỏ điều kiện thừa, dùng `never` cho hành vi bị cấm |
| `never()` pass dù có tương tác với đối số khác | Matcher chỉ khớp một số đối số | Dùng `any()` hoặc `verifyNoInteractions` nếu muốn bao quát |
| `InvalidUseOfMatchersException` | Trộn matcher với đối số thô trong cùng phương thức | Dùng `eq(...)` với các đối số cố định |
| Lỗi BigDecimal dù số tiền nhìn giống nhau | `equals` xét scale | Dùng dữ liệu thống nhất hoặc `argThat(compareTo(...) == 0)` |
| `UnnecessaryStubbingException` | Stub không được gọi trong nhánh test | Bỏ stub thừa hoặc chuyển về đúng test |
| Verify mock nhưng SUT dùng đối tượng khác | Mock cấp ở test khác với mock truyền vào SUT | Tạo SUT từ đúng mock do test sở hữu |

### 15.1. Thất bại do đảo thứ tự là tín hiệu nghiệp vụ

Trong test thành công, thử hoán đổi hai dòng trong implementation:

~~~java
// Chỉ minh họa lỗi thiết kế; không giữ thay đổi này.
confirmations.send(request.orderId(), request.customerId());
repository.save(order);
~~~

Dù `OrderReceipt` và dữ liệu trong `Order` có thể không thay đổi, `InOrder` sẽ phát hiện việc gửi trước khi lưu. Sau khi quan sát, hãy khôi phục trình tự đúng.

### 15.2. Không dùng InOrder như một bản ghi toàn bộ execution trace

Nếu test ghi lại và verify từng bước kỹ thuật theo đúng thứ tự hiện tại, bạn đang biến unit test thành bản sao của implementation. Một lần refactor thay đổi thứ tự các helper không quan trọng sẽ buộc sửa test dù hợp đồng vẫn đúng.

Nên mô tả quan hệ nghiệp vụ bằng một câu trước khi viết code, ví dụ:

> Đơn phải được lưu sau khi thu tiền thành công và trước khi khách nhận xác nhận.

Sau đó chỉ verify những lời gọi cần thiết để chứng minh câu đó.

## 16. Quy trình thực hành kiểm chứng chuỗi qua nhiều phụ thuộc

Khi cần dùng `InOrder`, áp dụng quy trình ngắn:

1. **Vẽ chuỗi nghiệp vụ** gồm các tác dụng bên ngoài và nhánh lỗi có ý nghĩa.
2. **Đánh dấu những quan hệ “trước/sau” thật sự bắt buộc**, chẳng hạn giữ hàng trước thu tiền.
3. **Chọn mock liên quan**, không đưa mọi collaborator vào `inOrder(...)` theo thói quen.
4. **Stub tối thiểu** để SUT đi vào nhánh đang kiểm thử; ví dụ thanh toán thành công trả mã, thanh toán thất bại ném ngoại lệ.
5. **Gọi SUT thật**, không chỉ cấu hình mock và verify ngay.
6. **Assert kết quả công khai hoặc ngoại lệ** theo hợp đồng.
7. **Verify chuỗi quan trọng bằng InOrder** và bổ sung kiểm tra hành vi bị cấm nếu cần.
8. **Đọc lại độ bền của test**: một refactor không đổi hợp đồng có làm test fail không? Nếu có, cân nhắc bỏ verification quá cụ thể.

Trong nhiều hệ thống, chỉ một hoặc hai cặp quan hệ thứ tự đã đủ bảo vệ quy tắc quan trọng. Số lượng dòng `InOrder.verify` không phải thước đo chất lượng test.

## 17. Bài tập thực hành

### Bài 1 — Chứng minh verify riêng lẻ chưa đủ

Tạo một SUT cố tình gọi `payments.charge` trước `inventory.reserve`. Viết hai `verify` độc lập và quan sát chúng vẫn có thể pass. Sau đó thêm `InOrder` để bắt lỗi thứ tự.

### Bài 2 — Kiểm tra chuỗi thành công

Sử dụng `OrderServiceTest` ở mục 6. Assert biên nhận, kiểm tra chuỗi **reserve → charge → save → send**, và xác minh dữ liệu của `Order` được truyền cho repository.

### Bài 3 — Thanh toán thất bại và giải phóng kho

Stub cổng thanh toán ném `PaymentDeclinedException`. Kiểm tra trình tự **reserve → charge → release**; dùng `verifyNoInteractions(repository, confirmations)` để bảo vệ nhánh không lưu/không gửi.

### Bài 4 — Giữ hàng thất bại

Stub `inventory.reserve` ném `OutOfStockException`. Kiểm tra payment/repository/confirmation không được gọi. Giải thích vì sao không cần `InOrder` cho kịch bản này.

### Bài 5 — Giới hạn tập mock

Chỉ đưa `inventory` và `payments` vào `inOrder(...)`; kiểm tra reserve trước charge. Sau đó tạo một `InOrder` mới theo dõi `repository` và `confirmations`; kiểm tra save trước send. So sánh độ rõ ràng với chuỗi bốn mock.

### Bài 6 — Cố tình đảo thứ tự

Đảo `repository.save(order)` và `confirmations.send(...)` trong bản sao của SUT. Dự đoán assertion biên nhận và `InOrder` sẽ có kết quả nào. Khôi phục thứ tự đúng.

### Bài 7 — Captor trong InOrder

Thay `sequence.verify(repository).save(expectedSaved)` bằng `ArgumentCaptor<Order>`, sau đó assert `orderId`, `sku`, `quantity`, `total`, `paymentId`. Giải thích vì sao test vẫn cần `sequence.verify(confirmations)` để chứng minh thứ tự lưu trước gửi.

### Bài 8 — Tránh verification thừa

Giả sử service thêm `metrics.increment("order_saved")` sau khi lưu, trước khi gửi. Nêu những test nào **nên** tiếp tục pass, và khi nào việc verify thứ tự metric là hợp lý. Không thêm metric vào chuỗi chỉ vì nó xuất hiện trong code.

### Bài 9 — So sánh các kiểm tra “không có thêm”

Tạo một mock với hai lời gọi `first()` rồi `second()`. Kiểm tra `second()` bằng `InOrder` và so sánh `InOrder.verifyNoMoreInteractions()` với `Mockito.verifyNoMoreInteractions(mock)`. Giải thích tại sao không nên dùng hai API như thể tương đương.

## 18. Checklist hoàn thành bài học

- [ ] Hiểu `verify(mockA)` và `verify(mockB)` riêng lẻ không xác minh thứ tự.
- [ ] Biết tạo `InOrder sequence = inOrder(mockA, mockB, ...)`.
- [ ] Biết đặt các `sequence.verify(...)` theo thứ tự nghiệp vụ kỳ vọng.
- [ ] Hiểu thứ tự tham số trong `inOrder(...)` không quyết định thứ tự yêu cầu.
- [ ] Biết InOrder kiểm tra thứ tự tương đối và không mặc nhiên yêu cầu liền kề.
- [ ] Kiểm tra được chuỗi thành công qua nhiều mock.
- [ ] Kiểm tra được thao tác bù trừ sau lỗi và những hành động không được phép.
- [ ] Biết chọn tập mock chỉ gồm các phụ thuộc liên quan tới thứ tự quan trọng.
- [ ] Phân biệt `InOrder.verifyNoMoreInteractions` và `Mockito.verifyNoMoreInteractions`.
- [ ] Biết kết hợp matcher, `ArgumentCaptor` và số lần gọi mà không over-verify.
- [ ] Giữ SUT thật, cô lập các phụ thuộc hạ tầng bằng mock hoặc double thích hợp.
- [ ] Tránh ràng buộc test vào trình tự chi tiết của log, metric hoặc helper nội bộ.

**Ghi nhớ:** kiểm chứng chuỗi lời gọi qua nhiều phụ thuộc có giá trị khi **thứ tự chính là một phần của hợp đồng**. `InOrder` giúp diễn tả những quan hệ “phải làm A trước B”, nhưng chất lượng của test phụ thuộc vào việc chọn đúng các quan hệ cần bảo vệ. Kết hợp assertion kết quả với một vài verification quan trọng sẽ giúp unit test phát hiện lỗi điều phối mà vẫn bền vững trước refactor hợp lệ.

