# Phân biệt thứ tự xử lý nghiệp vụ với chi tiết triển khai nội bộ

## 1. Vì sao “đúng thứ tự gọi” chưa chắc là “đúng nghiệp vụ”?

Một unit test Java dùng Mockito có thể ghi lại tất cả lời gọi lên mock, sau đó kiểm chứng chúng theo đúng thứ tự code hiện tại:

~~~java
InOrder order = inOrder(
        catalog, inventory, payments, repository, events);

order.verify(catalog).unitPrice("BOOK-1");
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-42", amount);
order.verify(repository).save(expectedOrder);
order.verify(events).publish(expectedEvent);
order.verifyNoMoreInteractions();
~~~

Test trông “chặt chẽ” vì nó liệt kê từng bước. Nhưng giả sử nhóm lập trình thay cách lấy giá, thêm cache hoặc tính thuế theo một thuật toán khác mà **không thay đổi hợp đồng đặt hàng**. Test có thể thất bại chỉ vì thứ tự đọc catalog thay đổi hoặc có thêm một tương tác hợp lệ.

Ngược lại, nếu service **thu tiền trước khi giữ hàng**, rồi không còn đủ hàng để giao, đây là thay đổi có **ý nghĩa nghiệp vụ nghiêm trọng**. Một test không kiểm tra quan hệ *giữ hàng trước khi thu tiền* có thể bỏ sót lỗi.

Vấn đề của bài học:

> **Chỉ ràng buộc thứ tự khi quan hệ trước/sau là điều kiện đúng đắn của nghiệp vụ; không ràng buộc thứ tự chỉ vì code hôm nay đang chạy như vậy.**

Bài thuộc chương **Kiểm thử nghiệp vụ** của module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**: thực hành sử dụng test double và Mockito để cô lập phụ thuộc trong unit test Java, từ stubbing, argument matcher đến `verify` và `ArgumentCaptor`; phân biệt mock, stub, fake, spy; kiểm thử tương tác vừa đủ để tránh test dễ vỡ khi refactor. Trọng tâm riêng là **phân biệt thứ tự xử lý nghiệp vụ với chi tiết triển khai nội bộ**.

Sau bài, bạn sẽ có thể:

1. Chuyển yêu cầu nghiệp vụ thành **quan hệ thứ tự cần bảo vệ**, thay vì chép lại thứ tự method.
2. Phân biệt thứ tự **bắt buộc**, thứ tự **có thể thay đổi** và thứ tự **không đủ thông tin để quyết định**.
3. Dùng `InOrder` để xác minh quan hệ nhân quả trên những mock phù hợp, kết hợp assertion kết quả.
4. Viết test cho cả luồng thành công và nhánh lỗi: giữ hàng, thu tiền, lưu đơn, phát sự kiện, giải phóng đặt giữ khi thanh toán thất bại.
5. Hiểu vì sao `InOrder` chỉ kiểm chứng lời gọi quan sát được, không chứng minh database đã commit hay event đã đến broker.
6. Tránh `verifyNoMoreInteractions`/`times`/matcher quá rộng khi không có lý do nghiệp vụ.
7. Thiết kế test cho phép refactor hợp lệ mà vẫn phát hiện sai trình tự làm mất an toàn.

## 2. “Thứ tự nghiệp vụ” và “thứ tự triển khai” khác nhau ở đâu?

**Thứ tự xử lý nghiệp vụ** là quan hệ trước/sau mà nếu vi phạm thì hậu quả hoặc trạng thái bên ngoài không còn đúng theo yêu cầu.

Ví dụ trong quy trình đặt hàng:

- Phải giữ được hàng **trước khi** yêu cầu thanh toán.
- Sau khi thanh toán bị từ chối, phải giải phóng phần hàng đã giữ.
- Chỉ phát sự kiện `OrderPlaced` khi trạng thái đơn đã được ghi nhận theo hợp đồng lưu trữ.
- Khi đầu vào không hợp lệ, không được có bất kỳ tác động ngoài nào.

**Thứ tự triển khai nội bộ** chỉ mô tả cách code chọn tổ chức công việc:

- Hàm `normalizeSku` chạy trước hay sau `parseQuantity`, miễn validation đúng.
- Tính subtotal trước hay sau khi tạo một value object trung gian.
- Dùng một helper để dựng DTO trước hay sau khi chuẩn bị nội dung log.
- Cache được kiểm tra trước một phép tính thuần hay kết quả được tính lại, nếu hiệu năng/cache không thuộc hợp đồng.
- Một method private được tách thành hai method nhỏ trong refactor.

| Câu hỏi | Thứ tự nghiệp vụ | Thứ tự triển khai |
| --- | --- | --- |
| Ai quan tâm? | Nghiệp vụ, người dùng, hệ thống tích hợp | Người đọc code, compiler, cách tổ chức module |
| Đổi thứ tự có thể làm sai kết quả hoặc tác động ngoài? | **Có** | Thường **không**, nếu hợp đồng được giữ |
| Có nên bảo vệ bằng `InOrder`? | Có, khi collaborator boundary thể hiện được quan hệ | Thường không |
| Ví dụ | `reserve → charge` | `calculateSubtotal → buildDto` |
| Refactor hợp lệ có cần test vẫn xanh? | Nếu giữ quan hệ nghiệp vụ | **Có** |
| Thứ tự có tự chứng minh business outcome? | Không, còn cần assert và negative verification | Không |

Một thứ tự không tự nhiên “đúng” hay “sai” trong mọi hệ thống. Ví dụ “lưu đơn trước khi trừ tồn kho” có thể đúng với quy trình **đơn hàng đang chờ xử lý**, nhưng sai với quy trình chỉ ghi đơn sau khi đã giữ hàng. **Hợp đồng cụ thể của hệ thống** mới quyết định thứ tự nào cần kiểm chứng.

## 3. Một phép thử để quyết định có nên verify thứ tự

Trước khi thêm `InOrder`, hãy đặt bốn câu hỏi:

1. **Nếu hoán đổi hai thao tác này, trạng thái hoặc tác dụng ngoài có sai không?**
2. **Có tài liệu nghiệp vụ, invariant, yêu cầu tuân thủ hay failure scenario nào đòi hỏi thứ tự không?**
3. **Hai thao tác có thực sự nằm ở ranh giới có thể quan sát (mock, event, trạng thái lưu) không?**
4. **Nếu refactor implementation hợp lệ, kiểm thử nên giữ hay bỏ ràng buộc này?**

Bảng quyết định:

| Hai hoạt động | Nên ràng buộc thứ tự? | Lý do |
| --- | --- | --- |
| Giữ hàng trước khi thu tiền | **Có** nếu đây là chính sách bán hàng | Tránh thu tiền cho hàng không có sẵn |
| Thu tiền thành công trước khi ghi đơn đã thanh toán | **Có** nếu trạng thái saved order tuyên bố đã thu tiền | Không được ghi trạng thái thành công khi thanh toán lỗi |
| Ghi đơn trước khi phát `OrderPlaced` | **Có** ở mức yêu cầu gửi sự kiện, với điều kiện hợp đồng định nghĩa như vậy | Consumer không nên nhìn thấy đơn chưa lưu |
| Giải phóng hàng giữ sau khi thanh toán bị từ chối | **Có** | Hoàn trả tài nguyên đã giữ |
| Kiểm tra input hợp lệ trước khi gọi cổng ngoài | **Có** | Chặn tác dụng phụ khi request sai |
| Tính thuế trước hay sau phép dựng DTO | Thường **không** | Kết quả tính toán quan trọng hơn thứ tự helper |
| Gọi mapper trước logger | Thường **không** | Chỉ là chi tiết tổ chức code |
| Gọi method đọc catalog trước method kiểm tra cache | **Tùy hợp đồng** | Cache hit rate/giới hạn request có thể là yêu cầu thật |
| Ghi audit trước hay sau thanh toán | **Tùy chính sách audit** | Có hệ thống bắt buộc audit ý định trước thao tác nhạy cảm |

Nếu chưa biết thứ tự có thuộc hợp đồng hay không, **không tự suy diễn từ source code rồi viết test ép theo**. Cần làm rõ chính sách và hậu quả khi đổi thứ tự.

## 4. Mô hình hóa bằng quan hệ trước/sau thay vì danh sách cứng

Nhiều người nghĩ thứ tự nghiệp vụ là một danh sách tuyệt đối:

~~~text
validate -> loadPrice -> calculate -> reserve -> charge -> save -> publish
~~~

Nhưng nghiệp vụ thường chỉ yêu cầu một **tập quan hệ có hướng**:

~~~mermaid
flowchart LR
    V["Validation hợp lệ"] --> R["Giữ tồn kho"]
    R --> P["Thanh toán"]
    P --> S["Lưu đơn"]
    S --> E["Yêu cầu phát sự kiện"]
    Q["Đọc đơn giá"] --> P
    X["Tính tổng"] --> P
~~~

Biểu đồ cho biết:

- `reserve` phải xảy ra trước `charge`.
- `charge` thành công trước `save`.
- `save` trước `publish`.
- Giá và số tiền phải có trước khi thanh toán.
- Nhưng thứ tự **giữa** đọc giá và một số bước chuẩn bị khác có thể để implementation quyết định, tùy các ràng buộc về giữ hàng, lỗi và rollback.

Vì vậy, test không nhất thiết phải bắt chước **toàn bộ** một tuyến tính hóa của biểu đồ. Một vài kiểm chứng cốt lõi có thể đủ để bảo vệ các cạnh quan trọng.

### 4.1. Lỗi thường gặp: khóa cả một tuyến đường chỉ vì nó tồn tại

~~~java
InOrder everyCall = inOrder(
        prices, inventory, payments, orders, events);

everyCall.verify(prices).unitPrice("BOOK-1");
everyCall.verify(inventory).reserve("BOOK-1", 2);
everyCall.verify(payments).charge("ORD-42", amount);
everyCall.verify(orders).save(expectedOrder);
everyCall.verify(events).publish(expectedEvent);
everyCall.verifyNoMoreInteractions();
~~~

Giả sử dự án thêm một bước lấy dữ liệu từ cache hoặc logger làm việc trước/sau bước đọc giá. Nếu thêm mock đó vào danh sách và verify toàn bộ, test nhanh chóng trở thành bản ghi từng dòng triển khai.

Mẫu tốt hơn là chọn **các sự kiện có ý nghĩa nghiệp vụ**, ví dụ `inventory.reserve`, `payments.charge`, `orders.save` và `events.publish`, rồi xác minh quan hệ cần bảo vệ.

### 4.2. Lưu ý: một cạnh quan hệ có thể cần test độc lập

Nếu yêu cầu chỉ là “không thanh toán trước khi giữ hàng”, `InOrder(inventory, payments)` có thể trực tiếp diễn tả invariant đó. Không nhất thiết cần đưa cả catalog, logger, mapper, metrics và cache vào cùng verification.

## 5. Mockito InOrder thực sự kiểm tra điều gì?

`InOrder` là công cụ kiểm chứng **thứ tự invocation** trên các mock được chọn:

~~~java
InOrder businessOrder = inOrder(inventory, payments);

businessOrder.verify(inventory).reserve("BOOK-1", 2);
businessOrder.verify(payments).charge("ORD-42", amount);
~~~

Nó xác minh rằng một lần gọi `reserve` phù hợp đã xảy ra **trước** một lần gọi `charge` phù hợp trong lịch sử tương tác của các mock.

Cần hiểu giới hạn:

- `InOrder` thấy **lời gọi tới Mockito mock**, không thấy trạng thái thật của hệ thống ngoài.
- `InOrder` kiểm tra **trình tự tương đối**, không tự khẳng định rằng không có các lời gọi khác xen giữa.
- Nếu không yêu cầu mọi interaction, các lời gọi không liên quan có thể tồn tại.
- Verify thứ tự không thay thế `assertEquals`, `assertThrows` hoặc kiểm tra tương tác bị cấm.
- Thứ tự gọi không tự chứng minh thao tác đã **hoàn tất bền vững** (commit, broker ack, giao thành công).

### 5.1. InOrder có thể làm việc qua nhiều mock

~~~java
InOrder sequence = inOrder(inventory, payments, orders, events);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", amount);
sequence.verify(orders).save(expectedOrder);
sequence.verify(events).publish(expectedEvent);
~~~

Khi đó `InOrder` kiểm tra một chuỗi nghiệp vụ qua các dependency boundary, không chỉ thứ tự các lời gọi trên một mock.

### 5.2. InOrder chỉ kiểm chứng phần đã yêu cầu

Nếu còn một lời gọi tới mock khác mà test không đề cập, `InOrder` không tự khiến test fail vì lời gọi đó. Đây là **tính chất hữu ích** để không ràng buộc implementation quá mức, nhưng cũng có nghĩa bạn phải thêm verification riêng khi tương tác ngoài ý muốn thực sự bị cấm.

Ví dụ, nếu sau khi thanh toán thất bại **không được** lưu đơn hoặc phát event:

~~~java
verifyNoInteractions(orders, events);
~~~

Kiểm tra này giải quyết một yêu cầu khác với `InOrder`: **ngăn tác dụng phụ**, chứ không phải sắp xếp các tác dụng phụ cho phép.

### 5.3. InOrder.verifyNoMoreInteractions khác Mockito.verifyNoMoreInteractions

`sequence.verifyNoMoreInteractions()` hỏi về những invocation **sau invocation đã được xác minh cuối cùng** trong trật tự đang kiểm tra. Nó không nhất thiết phát hiện mọi invocation trước đó chưa verify.

`Mockito.verifyNoMoreInteractions(mock1, mock2)` nghiêm ngặt hơn đối với các mock đưa vào: nó kiểm tra không còn interaction **chưa được verify** nào trong lịch sử được xét.

Không dùng hai hàm như một “chứng nhận test đã sạch”. Chỉ cấm interaction bổ sung khi **hợp đồng nghiệp vụ** thực sự cấm nó.

## 6. Từ yêu cầu bằng lời sang test contract

Ví dụ yêu cầu:

> Khi khách đặt 2 quyển sách và còn tồn kho, hệ thống phải giữ hàng trước khi thanh toán; chỉ sau khi thanh toán thành công mới lưu đơn và yêu cầu phát sự kiện. Nếu thanh toán bị từ chối, hệ thống phải giải phóng hàng đã giữ và không lưu hay phát đơn thành công.

Chuyển thành các quy tắc quan sát được:

| Quy tắc | Đầu vào/nhánh | Điều cần assert hoặc verify |
| --- | --- | --- |
| Không thu tiền trước khi có hàng | Còn hàng | `reserve` xảy ra trước `charge` |
| Không lưu đơn thành công trước thanh toán | Thanh toán thành công | `charge` trước `save` |
| Chỉ phát event sau khi ghi nhận đơn | Thành công | `save` trước `publish` |
| Không phát sự kiện khi bị từ chối | Thanh toán lỗi | `verifyNoInteractions(orders, events)` |
| Giải phóng hàng sau khi thanh toán bị từ chối | Thanh toán lỗi | `charge` trước `release` |
| Không tính phí khi không giữ được hàng | Hết hàng | Không có `charge` |
| Không gọi phụ thuộc khi request sai | Validation thất bại | `verifyNoInteractions(...)` |
| Tổng tiền và dữ liệu đơn đúng | Thành công | `assertEquals(expectedOrder, actual)` |

Chú ý: chuỗi business này **không đòi hỏi** test verify tên các method private, mapper, log hay thứ tự các phép toán BigDecimal, miễn kết quả và các invariant được giữ.

## 7. Bài toán xuyên suốt: PlaceOrderService với năm cổng

Ta viết một service đặt hàng Java 17. Năm collaborator được inject:

- `PricePort`: tra đơn giá của SKU.
- `InventoryPort`: giữ và giải phóng tồn kho.
- `PaymentPort`: thu tiền và trả mã giao dịch.
- `OrderStore`: lưu đơn đã thanh toán.
- `OrderEvents`: yêu cầu phát sự kiện `OrderPlaced`.

Các giao diện này là **ranh giới phụ thuộc**; trong unit test chúng được thay bằng Mockito mock. `PlaceOrderService` là SUT thật.

### 7.1. Luồng thành công

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant S as PlaceOrderService
    participant Price as PricePort
    participant Inv as InventoryPort
    participant Pay as PaymentPort
    participant DB as OrderStore
    participant Ev as OrderEvents

    C->>S: place(request)
    S->>S: validate
    S->>Price: unitPrice(sku)
    Price-->>S: 50.00
    S->>Inv: reserve(sku, 2)
    Inv-->>S: true
    S->>Pay: charge(orderId, 100.00)
    Pay-->>S: PaymentReceipt(PAY-9)
    S->>DB: save(PlacedOrder)
    S->>Ev: publish(OrderPlaced)
    S-->>C: PlacedOrder
~~~

Trong implementation mẫu, giá được đọc trước khi reserve. Test của bài **không cố ý khóa thứ tự đọc giá so với các phép tính thuần khác**; invariant trọng tâm là quan hệ giữ hàng → thanh toán → lưu đơn → yêu cầu phát event.

### 7.2. Nhánh thanh toán bị từ chối

~~~mermaid
sequenceDiagram
    participant S as PlaceOrderService
    participant Inv as InventoryPort
    participant Pay as PaymentPort
    participant DB as OrderStore
    participant Ev as OrderEvents

    S->>Inv: reserve(sku, qty)
    Inv-->>S: true
    S->>Pay: charge(orderId, total)
    Pay--xS: PaymentDeclinedException
    S->>Inv: release(sku, qty)
    Note over DB,Ev: Không save, không publish
~~~

Đây là một cơ chế **bù trừ** (*compensation*) tối giản: giải phóng tồn kho đã giữ khi cổng thanh toán từ chối. Trong production, failure của thao tác release, retry và idempotency cần chính sách riêng; bài không giả định một lời gọi `release` luôn thành công ở hệ thống thật.

### 7.3. Hợp đồng và giới hạn chủ đích

Trong bài, `OrderStore.save` là một lời gọi **đồng bộ** mô phỏng sự chấp nhận lưu đơn. Việc verify `save` trước `publish` chỉ chứng minh **service yêu cầu save trước publish**; nó không chứng minh database đã commit bền vững trước khi consumer nhận event. Với yêu cầu atomicity của dữ liệu và event, cân nhắc **transactional outbox** và integration test thích hợp.

## 8. Mã production Java 17

Tạo file `src/main/java/com/example/orders/PlaceOrderService.java`:

~~~java
package com.example.orders;

import java.math.BigDecimal;
import java.util.Objects;

public final class PlaceOrderService {
    private final PricePort prices;
    private final InventoryPort inventory;
    private final PaymentPort payments;
    private final OrderStore orders;
    private final OrderEvents events;

    public PlaceOrderService(
            PricePort prices,
            InventoryPort inventory,
            PaymentPort payments,
            OrderStore orders,
            OrderEvents events) {
        this.prices = Objects.requireNonNull(prices);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.orders = Objects.requireNonNull(orders);
        this.events = Objects.requireNonNull(events);
    }

    public PlacedOrder place(PlaceOrderRequest request) {
        if (request == null
                || request.orderId() == null
                || request.orderId().isBlank()
                || request.sku() == null
                || request.sku().isBlank()
                || request.quantity() <= 0) {
            throw new IllegalArgumentException(
                    "Invalid order request");
        }

        BigDecimal unitPrice = Objects.requireNonNull(
                prices.unitPrice(request.sku()),
                "Unit price is required");

        if (unitPrice.signum() <= 0) {
            throw new IllegalArgumentException(
                    "Unit price must be positive");
        }

        BigDecimal total = unitPrice.multiply(
                BigDecimal.valueOf(request.quantity()));

        if (!inventory.reserve(
                request.sku(), request.quantity())) {
            throw new OutOfStockException(request.sku());
        }

        PaymentReceipt payment;
        try {
            payment = Objects.requireNonNull(
                    payments.charge(request.orderId(), total),
                    "Payment receipt is required");
        } catch (PaymentDeclinedException ex) {
            inventory.release(
                    request.sku(), request.quantity());
            throw ex;
        }

        PlacedOrder order = new PlacedOrder(
                request.orderId(),
                request.sku(),
                request.quantity(),
                total,
                payment.paymentId());

        orders.save(order);
        events.publish(new OrderPlaced(
                order.orderId(), order.total(), order.paymentId()));

        return order;
    }
}

record PlaceOrderRequest(
        String orderId, String sku, int quantity) {}

record PaymentReceipt(String paymentId) {}

record PlacedOrder(
        String orderId, String sku, int quantity,
        BigDecimal total, String paymentId) {}

record OrderPlaced(
        String orderId, BigDecimal total, String paymentId) {}

interface PricePort {
    BigDecimal unitPrice(String sku);
}

interface InventoryPort {
    boolean reserve(String sku, int quantity);
    void release(String sku, int quantity);
}

interface PaymentPort {
    PaymentReceipt charge(String orderId, BigDecimal amount);
}

interface OrderStore {
    void save(PlacedOrder order);
}

interface OrderEvents {
    void publish(OrderPlaced event);
}

final class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Out of stock: " + sku);
    }
}

final class PaymentDeclinedException extends RuntimeException {
    PaymentDeclinedException(String message) {
        super(message);
    }
}
~~~

Điểm cần quan sát:

- **Validation** ở đầu: input sai không chạm bất kỳ cổng nào.
- Giá được lấy trước khi đặt giữ; đơn giá không hợp lệ không gây reservation.
- `inventory.reserve(...)` phải thành công trước khi `payments.charge(...)` được gọi.
- `PaymentDeclinedException` dẫn đến `inventory.release(...)` rồi truyền ngoại lệ ra; không đến đoạn lưu đơn và publish.
- Sau thanh toán thành công, service tạo immutable record `PlacedOrder` và phát immutable record `OrderPlaced`.
- `OrderStore` và `OrderEvents` là hai cổng ngoài được mock; test xác minh yêu cầu gọi, không phải kết quả I/O thật.

**Giới hạn quan trọng:** mã ví dụ cố ý chỉ bù trừ khi `PaymentPort` ném `PaymentDeclinedException`. Với timeout không rõ trạng thái thanh toán, ngoại lệ lúc lưu đơn, hoặc thất bại khi release, cần chính sách riêng như reconciliation, idempotency, saga/outbox. Không đem quy tắc try/catch tối giản này làm giao dịch production hoàn chỉnh.

## 9. Cấu hình JUnit 5 và Mockito cho bài thực hành

Ví dụ `build.gradle` (Groovy DSL) với Java 17:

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

Đây là bộ phiên bản **cố định để minh họa**, không nhằm khẳng định phiên bản mới nhất. Cấu trúc:

~~~text
src/
├── main/java/com/example/orders/
│   └── PlaceOrderService.java
└── test/java/com/example/orders/
    └── PlaceOrderServiceTest.java
~~~

Chạy từ thư mục gốc của project:

~~~powershell
# Windows PowerShell
.\gradlew.bat test --tests "com.example.orders.PlaceOrderServiceTest"
~~~

~~~bash
# Linux/macOS
./gradlew test --tests 'com.example.orders.PlaceOrderServiceTest'
~~~

Tất cả test dùng mock, không gọi hệ thống thanh toán, tồn kho, database hoặc event broker thật.

## 10. Bộ unit test: kiểm chứng đủ các quan hệ nghiệp vụ

Đặt vào `src/test/java/com/example/orders/PlaceOrderServiceTest.java`:

~~~java
package com.example.orders;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.inOrder;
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
class PlaceOrderServiceTest {
    @Mock PricePort prices;
    @Mock InventoryPort inventory;
    @Mock PaymentPort payments;
    @Mock OrderStore orders;
    @Mock OrderEvents events;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
                prices, inventory, payments, orders, events);
    }

    private PlaceOrderRequest request() {
        return new PlaceOrderRequest("ORD-42", "BOOK-1", 2);
    }

    private BigDecimal total() {
        return new BigDecimal("100.00");
    }

    private PlacedOrder expectedOrder() {
        return new PlacedOrder(
                "ORD-42", "BOOK-1", 2, total(), "PAY-9");
    }

    @Test
    void successfulOrderPreservesBusinessSequence() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenReturn(new PaymentReceipt("PAY-9"));

        PlacedOrder actual = service.place(request());

        PlacedOrder expected = expectedOrder();
        OrderPlaced expectedEvent =
                new OrderPlaced("ORD-42", total(), "PAY-9");

        assertEquals(expected, actual);

        InOrder sequence =
                inOrder(inventory, payments, orders, events);

        sequence.verify(inventory)
                .reserve("BOOK-1", 2);
        sequence.verify(payments)
                .charge("ORD-42", total());
        sequence.verify(orders)
                .save(expected);
        sequence.verify(events)
                .publish(expectedEvent);
    }

    @Test
    void paymentDeclineReleasesReservationAndNeverStoresOrder() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenThrow(new PaymentDeclinedException(
                        "Payment declined"));

        PaymentDeclinedException error = assertThrows(
                PaymentDeclinedException.class,
                () -> service.place(request()));

        assertEquals("Payment declined", error.getMessage());

        InOrder sequence = inOrder(inventory, payments);
        sequence.verify(inventory)
                .reserve("BOOK-1", 2);
        sequence.verify(payments)
                .charge("ORD-42", total());
        sequence.verify(inventory)
                .release("BOOK-1", 2);

        verifyNoInteractions(orders, events);
    }

    @Test
    void outOfStockDoesNotChargeOrCreateOrder() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(false);

        OutOfStockException error = assertThrows(
                OutOfStockException.class,
                () -> service.place(request()));

        assertEquals("Out of stock: BOOK-1", error.getMessage());

        verify(inventory).reserve("BOOK-1", 2);
        verifyNoInteractions(payments, orders, events);
    }

    @Test
    void invalidRequestStopsBeforeAllDependencies() {
        PlaceOrderRequest invalid =
                new PlaceOrderRequest("ORD-42", " ", 2);

        assertThrows(
                IllegalArgumentException.class,
                () -> service.place(invalid));

        verifyNoInteractions(
                prices, inventory, payments, orders, events);
    }

    @Test
    void orderResultAndEventContentAreAlsoPartOfContract() {
        when(prices.unitPrice("BOOK-1"))
                .thenReturn(new BigDecimal("50.00"));
        when(inventory.reserve("BOOK-1", 2))
                .thenReturn(true);
        when(payments.charge("ORD-42", total()))
                .thenReturn(new PaymentReceipt("PAY-9"));

        PlacedOrder result = service.place(request());

        assertEquals("ORD-42", result.orderId());
        assertEquals(total(), result.total());
        assertEquals("PAY-9", result.paymentId());

        verify(events).publish(
                new OrderPlaced(
                        result.orderId(),
                        result.total(),
                        result.paymentId()));
    }
}
~~~

`MockitoExtension` tạo mock mới theo vòng đời test. `@BeforeEach` chỉ lắp **SUT thật** từ các mock; stubbing được đặt trong test nào thực sự dùng nó, tránh `UnnecessaryStubbingException` ở nhánh validation.

### 10.1. Test thành công kiểm tra hai lớp hợp đồng

Đầu tiên, kiểm tra kết quả nghiệp vụ:

~~~java
assertEquals(expected, actual);
~~~

Sau đó, kiểm tra trình tự **các cổng gây tác động ngoài**:

~~~java
InOrder sequence =
        inOrder(inventory, payments, orders, events);

sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
sequence.verify(orders).save(expected);
sequence.verify(events).publish(expectedEvent);
~~~

Test **không đưa `PricePort` vào `InOrder`**, vì trong ví dụ trọng tâm là thứ tự có ý nghĩa đối với giữ hàng, thanh toán, lưu đơn và publish. Khi chính sách cụ thể yêu cầu lấy giá/khóa giá ở một thời điểm cố định, hãy viết **một invariant riêng** cho chính sách đó.

### 10.2. Test thanh toán bị từ chối kiểm tra bù trừ

Test kiểm chứng:

1. `reserve` được gọi trước `charge`.
2. Khi `charge` ném `PaymentDeclinedException`, `release` xảy ra sau đó.
3. `orders` và `events` **không nhận lời gọi nào**.

Nó không cần biết SUT tạo các biến local gì, gọi mapper nào, hay cấu trúc `catch` chính xác ra sao. Refactor code nội bộ vẫn hợp lệ nếu ba yêu cầu trên được giữ.

### 10.3. Test tồn kho thiếu không cần InOrder

Nếu không giữ được hàng, chỉ có một tác động liên quan là kiểm tra `reserve`. Sau đó phải **không có** thanh toán, lưu đơn hoặc phát sự kiện.

~~~java
verify(inventory).reserve("BOOK-1", 2);
verifyNoInteractions(payments, orders, events);
~~~

Không có cặp thao tác được phép nào cần so thứ tự, nên `InOrder` không đem lại giá trị. **Đừng sử dụng InOrder trong mọi test chỉ vì đã biết API.**

### 10.4. Test validation kiểm tra điều gì?

Với request sai, service phải ném `IllegalArgumentException` **trước** khi đụng bất kỳ cổng ngoài nào. `verifyNoInteractions(...)` bảo vệ quy tắc đó mà không cần xây dựng một chuỗi thứ tự.

Đây là ví dụ **invariant dạng phủ định**: “không có tác động ngoài” quan trọng hơn “tác động nào chạy trước”.

### 10.5. Vì sao không dùng InOrder trong test dữ liệu event?

Test `orderResultAndEventContentAreAlsoPartOfContract` nhấn mạnh rằng **payload chính xác** vẫn cần được xác minh. Nó dùng `verify(events).publish(expectedEvent)` mà không cần `InOrder`, vì test khác đã bảo vệ chuỗi tác động bên ngoài. Tách mục tiêu giúp failure message rõ và tránh nhiều test khóa cùng một trình tự.

## 11. Phản ví dụ: hai triển khai có cùng kết quả nhưng khác an toàn

Xét hai cách đặt hàng đơn giản hóa:

~~~java
// BẢN ĐÚNG VỚI HỢP ĐỒNG CỦA BÀI:
if (!inventory.reserve(sku, qty)) {
    throw new OutOfStockException(sku);
}
PaymentReceipt payment = payments.charge(orderId, total);
~~~

Và:

~~~java
// BẢN SAI: thu tiền khi chưa chắc có hàng.
PaymentReceipt payment = payments.charge(orderId, total);

if (!inventory.reserve(sku, qty)) {
    throw new OutOfStockException(sku);
}
~~~

Nếu test chỉ stub mọi lời gọi thành công và assert `PlacedOrder` cuối cùng bằng expected, **cả hai cách có thể cho cùng output**. Nhưng cách thứ hai có nguy cơ thu tiền trước khi biết hàng còn.

`InOrder` phát hiện lỗi thuộc quan hệ nghiệp vụ:

~~~java
InOrder sequence = inOrder(inventory, payments);
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
~~~

Nếu thực tế `charge` chạy trước `reserve`, verification thứ tự thất bại.

### 11.1. Sai quy trình khác với sai công thức

Ngược lại, nếu thứ tự đúng nhưng SUT tính tổng 90.00 thay vì 100.00:

~~~java
sequence.verify(inventory).reserve("BOOK-1", 2);
sequence.verify(payments).charge("ORD-42", total());
~~~

verification `charge` với amount **cụ thể** có thể giúp bắt sai. Nhưng nếu bạn chỉ viết `any(BigDecimal.class)`, thứ tự vẫn có thể pass và số tiền sai không bị phát hiện.

Vì thế nên kiểm tra **cả kết quả nghiệp vụ và đối số quan trọng**, chứ không chỉ tin vào một chuỗi tương tác.

## 12. Khi nào verify số lần là một phần nghiệp vụ?

Một số lần gọi thực sự quan trọng:

- Thanh toán chỉ được gọi **một lần** cho một yêu cầu không retry (để tránh thu trùng).
- Giải phóng tồn kho đúng một lần sau một lần giữ hàng bị hủy.
- Không phát hai sự kiện cùng một order nếu hợp đồng chống phát trùng.
- Giới hạn retry tối đa `N` lần với một dependency không ổn định.

Khi đó:

~~~java
verify(payments, times(1))
        .charge("ORD-42", total());

verify(events, never())
        .publish(any(OrderPlaced.class));
~~~

có ý nghĩa. Nhưng không nên verify chính xác số lần gọi mapper, đọc cache hoặc helper trừ khi số lần liên quan trực tiếp tới giới hạn, chi phí hoặc tính đúng đắn đã được yêu cầu.

### 12.1. Phân biệt “không gửi event nào” và “không gửi event sai”

~~~java
verify(events, never())
        .publish(new OrderPlaced("ORD-X", total(), "PAY-9"));
~~~

chỉ cấm **một event có nội dung cụ thể**. Event khác vẫn có thể được gửi.

Trong nhánh thanh toán lỗi, nếu hợp đồng là “không phát bất cứ sự kiện thành công nào”, rõ hơn:

~~~java
verifyNoInteractions(events);
~~~

hoặc, khi vẫn có các event lỗi hợp lệ và chỉ cấm `OrderPlaced`, hãy dùng method/kiểu event được thiết kế để phân biệt rõ. Tránh cấm toàn bộ publisher nếu nghiệp vụ thật sự yêu cầu một `PaymentRejected` event.

### 12.2. InOrder với times(n)

`InOrder.verify(mock, times(n))` có thể được dùng khi một nhóm lời gọi liên tiếp hoặc số lần khớp thuộc hợp đồng. Nhưng nó làm test chặt hơn một verify tối thiểu. Hãy tự hỏi liệu test cần **số lần chính xác**, **thứ tự**, hay cả hai.

Không thêm `times(1)` vào mọi dòng chỉ để tăng độ nghiêm ngặt; `verify(mock).method(...)` vốn đã mặc định kiểm tra đúng một lời gọi khớp.

## 13. Matcher và ArgumentCaptor: kiểm tra dữ liệu đúng mức

Dùng matcher không chính xác có thể biến một test thứ tự tốt thành test quá lỏng.

Ví dụ:

~~~java
sequence.verify(payments)
        .charge(anyString(), any(BigDecimal.class));
~~~

có thể pass dù SUT thu tiền cho sai mã đơn hoặc sai số tiền. Nếu hai tham số này thuộc hợp đồng, dùng giá trị cụ thể:

~~~java
sequence.verify(payments)
        .charge("ORD-42", new BigDecimal("100.00"));
~~~

Khi một method có nhiều đối số và muốn dùng matcher ở một vị trí, áp dụng quy tắc **tất cả đối số trong cùng lời gọi đều phải là matcher**:

~~~java
sequence.verify(payments)
        .charge(eq("ORD-42"), any(BigDecimal.class));
~~~

Nhưng chỉ làm vậy nếu thật sự có lý do cho phép mọi amount. Trong ví dụ này, số tiền phải chính xác nên verify cụ thể có lợi hơn.

### 13.1. Captor dành cho dữ liệu SUT tự tạo

Nếu `PlacedOrder` được SUT tạo từ nhiều nguồn và test muốn kiểm tra từng trường:

~~~java
ArgumentCaptor<PlacedOrder> captor =
        ArgumentCaptor.forClass(PlacedOrder.class);

verify(orders).save(captor.capture());

PlacedOrder saved = captor.getValue();

assertEquals("ORD-42", saved.orderId());
assertEquals(new BigDecimal("100.00"), saved.total());
assertEquals("PAY-9", saved.paymentId());
~~~

Captor giúp kiểm tra **nội dung**, không tự chứng minh `save` xảy ra trước `publish`. Khi cần cả hai, có thể kết hợp `InOrder` với captor:

~~~java
InOrder sequence = inOrder(orders, events);

ArgumentCaptor<PlacedOrder> captor =
        ArgumentCaptor.forClass(PlacedOrder.class);

sequence.verify(orders).save(captor.capture());
sequence.verify(events).publish(any(OrderPlaced.class));

assertEquals(new BigDecimal("100.00"),
        captor.getValue().total());
~~~

Ở production, nếu payload là đối tượng **khả biến** và bị thay đổi sau lời gọi, `ArgumentCaptor` giữ tham chiếu chứ không tự sao chép trạng thái tại thời điểm invocation. Dùng immutable DTO hoặc `doAnswer` chụp snapshot tại thời điểm gọi nếu cần lịch sử dữ liệu.

## 14. Lựa chọn verify tương tác hay assert trạng thái?

`InOrder` không phải cách duy nhất kiểm tra quy tắc nghiệp vụ. Một fake repository hoặc state machine mô phỏng trạng thái có thể thể hiện yêu cầu theo cách ít phụ thuộc cách SUT gọi method.

Ví dụ fake inventory:

~~~java
final class InMemoryInventory implements InventoryPort {
    private int available;
    private int reserved;

    InMemoryInventory(int available) {
        this.available = available;
    }

    @Override
    public boolean reserve(String sku, int quantity) {
        if (quantity > available) {
            return false;
        }
        available -= quantity;
        reserved += quantity;
        return true;
    }

    @Override
    public void release(String sku, int quantity) {
        reserved -= quantity;
        available += quantity;
    }

    int available() {
        return available;
    }

    int reserved() {
        return reserved;
    }
}
~~~

Khi thanh toán bị từ chối, assert:

~~~java
assertEquals(0, fakeInventory.reserved());
assertEquals(10, fakeInventory.available());
~~~

có thể bảo vệ **trạng thái hoàn trả** rõ hơn chỉ verify rằng `release` đã được gọi. Tuy nhiên, fake phải được thiết kế theo hợp đồng. Nó không chứng minh DB thật hoặc kho phân tán đã cập nhật thành công.

| Mục tiêu | Cách thường phù hợp |
| --- | --- |
| Giữ hàng phải có trước thanh toán | `InOrder(inventory, payments)` |
| Không được gọi payment khi hết hàng | `verifyNoInteractions(payments)` |
| Tổng tiền và trạng thái đơn đúng | `assertEquals(expected, actual)` |
| Payload lưu/phát chính xác | `verify(...expected)` hoặc `ArgumentCaptor` |
| Sau lỗi, kho trở lại trạng thái ban đầu | Fake in-memory + assert state |
| Đảm bảo transaction DB commit trước event được xử lý | Integration test, outbox và cơ chế transaction |
| Biết event được gửi lên broker thật | Contract/integration test với adapter |
| Dữ liệu hiển thị đúng sau nhiều bước | Assert public state/output |

Chọn test double theo **câu hỏi cần trả lời**, không theo số công cụ Mockito có thể sử dụng.

## 15. “Lưu trước khi publish” chưa chứng minh commit trước khi publish

Test này:

~~~java
InOrder sequence = inOrder(orders, events);

sequence.verify(orders).save(expectedOrder);
sequence.verify(events).publish(expectedEvent);
~~~

chứng minh SUT đã **gọi phương thức save trước publish**. Nó **không** chứng minh:

- Transaction đã commit khi `save(...)` trả về.
- Event đã được broker xác nhận nhận thành công.
- Consumer chỉ thấy bản ghi đã commit.
- Không có khoảng trống làm đơn đã lưu nhưng event chưa gửi khi publisher gặp lỗi.

Ví dụ trong ứng dụng Spring/JPA, `repository.save(...)` có thể chỉ gắn entity vào persistence context; commit của transaction có thể xảy ra **sau khi method service trả về**. Nếu service phát event trước khi transaction commit, consumer có thể nhận event trong khi bản ghi chưa hiển thị.

### 15.1. Giao dịch và outbox là hợp đồng tích hợp

Khi yêu cầu là **ghi đơn và phát event một cách đáng tin cậy**, giải pháp production có thể là:

1. Trong một transaction, ghi order và **outbox event**.
2. Commit transaction.
3. Worker riêng đọc outbox và publish tới broker.
4. Đánh dấu đã gửi hoặc retry với idempotency.

Đó là quan hệ ở mức **transaction và delivery**, không thể chứng minh đầy đủ bằng `InOrder` trên hai Mockito mock. Unit test bảo vệ logic quyết định ghi gì; integration test bảo vệ hành vi commit/outbox/broker.

### 15.2. Không bắt test unit gánh mọi đảm bảo phân tán

Nếu test của SUT chỉ có năm mock và thấy đúng thứ tự gọi, hãy mô tả chính xác nó bảo vệ **lịch sử invocation**. Không đặt tên test như `eventIsAlwaysDeliveredAfterDatabaseCommit` khi chưa kiểm tra transaction hoặc broker thật.

Đặt tên tốt hơn:

~~~java
void requestsEventPublicationAfterOrderSave()
~~~

vì tên phản ánh bằng chứng test thực sự thu được.

## 16. Refactor hợp lệ: test nào nên tiếp tục xanh?

Giả sử `PlaceOrderService` được refactor:

- Thay hai helper tính tiền bằng một hàm thuần.
- Trích xuất phương thức `buildPlacedOrder(...)`.
- Thêm log hoặc metrics.
- Tối ưu việc đọc config mà không làm thay đổi business output.
- Thay công thức nội bộ nhưng giữ đúng kết quả.
- Thay cách dựng `OrderPlaced` nhưng giữ payload và thời điểm publish.

Nếu các invariant vẫn được giữ, test nghiệp vụ nên **tiếp tục pass**.

Ngược lại, các thay đổi sau phải khiến test thất bại:

- `payments.charge` được gọi trước khi `inventory.reserve` thành công.
- SUT ghi đơn như đã thanh toán khi `charge` bị từ chối.
- SUT phát `OrderPlaced` trước khi gọi save trong hợp đồng của bài.
- SUT quên `release` sau lỗi thanh toán.
- SUT tính sai số tiền hoặc dùng sai order ID.
- SUT gọi gateway khi đầu vào không hợp lệ.

### 16.1. Một thí nghiệm “mutation” không cần công cụ đặc biệt

Thử đổi vị trí hai dòng trong implementation mẫu:

~~~java
// Thử lỗi có chủ đích trong bản sao code khi luyện tập:
PaymentReceipt payment = payments.charge(orderId, total);
boolean reserved = inventory.reserve(sku, quantity);
~~~

Chạy test `successfulOrderPreservesBusinessSequence`. Nó nên thất bại vì invariant bị vi phạm.

Sau đó hoàn nguyên. Đổi tên helper nội bộ hoặc trích xuất phương thức chỉ tính toán dữ liệu, không thay thứ tự giữ hàng/thu tiền. Test nên vẫn pass. Đây là cách tự kiểm tra rằng test bảo vệ đúng **hợp đồng nghiệp vụ**, không bám sát cấu trúc code.

## 17. Nhánh thất bại và trạng thái bù trừ cần được đặc tả rõ

Thứ tự xử lý quan trọng nhất thường lộ ra **khi có lỗi**:

| Lỗi xảy ra ở đâu? | Yêu cầu trong mô hình bài | Điều test cần kiểm tra |
| --- | --- | --- |
| Validation | Không gọi ranh giới ngoài | `verifyNoInteractions` tất cả mock |
| Đọc giá trả dữ liệu không hợp lệ | Không giữ hàng, không thu tiền | Không có `reserve`, `charge`, `save`, `publish` |
| Reserve báo hết hàng | Không thu tiền | Không có `charge`, `save`, `publish` |
| Charge bị từ chối | Giải phóng hàng giữ; không lưu, không publish | `reserve → charge → release`, không tương tác store/events |
| Save thất bại | Cần chính sách hoàn tiền/giữ hàng riêng | **Bài chưa định nghĩa đủ**, không tự thêm assertion giả |
| Publish thất bại | Cần cơ chế retry/outbox | **Bài chưa định nghĩa đủ**, không suy luận giao dịch đã toàn vẹn |
| Release thất bại | Có thể mất trạng thái hoặc che ngoại lệ gốc | Cần chiến lược bù trừ và ghi nhận thất bại |

**Tránh viết test ràng buộc hành vi chưa được yêu cầu.** Ví dụ nếu sản phẩm chưa định nghĩa phải hoàn tiền sau lỗi `OrderStore.save`, đừng tùy tiện tạo một verify `refund` rồi coi đó là yêu cầu. Hãy đưa vấn đề thành một quyết định nghiệp vụ hoặc kiến trúc trước.

### 17.1. Cẩn thận khi bù trừ thất bại

Trong implementation:

~~~java
catch (PaymentDeclinedException ex) {
    inventory.release(sku, quantity);
    throw ex;
}
~~~

nếu `release` cũng ném lỗi, ngoại lệ của release có thể thay thế ngoại lệ thanh toán gốc. Đây là giới hạn cần chỉ rõ và thiết kế hành vi production theo chính sách rollback/retry. Mockito có thể mô phỏng cả hai lỗi, nhưng **test phải dựa trên hợp đồng được xác định** thay vì tự đoán hành vi đúng.

## 18. Lỗi thường gặp khi dùng InOrder để kiểm thử nghiệp vụ

| Dấu hiệu | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Refactor helper làm test fail dù output đúng | Test verify method/thứ tự nội bộ | Bỏ ràng buộc không thuộc hợp đồng |
| Test pass dù thanh toán trước giữ hàng | Không verify thứ tự cần thiết | Thêm `InOrder(inventory,payments)` |
| Test pass dù publish cả khi thanh toán lỗi | Chỉ verify trình tự lời gọi cho phép | Thêm negative verification trên store/event |
| Test pass dù amount sai | Dùng `any(BigDecimal.class)` quá rộng | Verify giá trị hoặc assert total đúng |
| Test fail sau khi thêm log/metric | `verifyNoMoreInteractions` được dùng quá rộng | Chỉ cấm interaction có ý nghĩa |
| Có 2 lời gọi nhưng test chỉ cần 1 | Mức kiểm tra số lần chưa xác định | Nêu rõ quy tắc chống trùng hoặc retry |
| `InOrder` pass nhưng DB chưa commit | Mockito chỉ ghi nhận lời gọi | Integration test transaction/outbox |
| `InOrder` fail dù method đều được gọi | Quan hệ trước/sau sai hoặc test đang ép thứ tự không cần | Phân biệt lỗi nghiệp vụ với over-verification |
| Matcher báo `InvalidUseOfMatchersException` | Trộn matcher và giá trị thô | Dùng `eq(...)` cho tham số cố định |
| Unused stubbing trong test lỗi | Stub catalog/payment ở nhánh không dùng | Chỉ stub các lời gọi nhánh thực sự đi qua |
| Captor đọc hai lần cùng một trạng thái | SUT tái sử dụng DTO mutable | Immutable payload hoặc snapshot lúc invocation |
| Spy gọi API/DB thật | Method chưa stub trên spy chạy implementation thật | Mock cổng I/O thay vì spy adapter thật |
| Test chạy riêng xanh, cả suite đỏ | Mock/Answer/fake chia sẻ state | Tạo fixture mới mỗi test |
| Test thứ tự flaky khi async | Verify trước khi công việc kết thúc | Đồng bộ theo completion, kiểm soát executor |

### 18.1. Đọc failure message đúng lớp vấn đề

Nếu `InOrder` báo:

~~~text
Wanted after previous invocation:
payments.charge("ORD-42", 100.00)
But was invoked before:
inventory.reserve("BOOK-1", 2)
~~~

hãy hỏi trước: “**Hai thao tác này có bắt buộc theo thứ tự không?**”

- Nếu có, khả năng cao đây là lỗi của SUT hoặc test data.
- Nếu không, test đang ràng buộc thứ tự triển khai; cần sửa test.
- Nếu chưa rõ, bổ sung business contract trước khi chọn phía sai.

Không sửa một test thứ tự thất bại bằng cách xóa `InOrder` vô điều kiện, cũng không sửa bằng cách bắt code quay lại trình tự cũ nếu trình tự ấy không cần thiết.

## 19. Checklist thiết kế một test có thứ tự

Trước khi viết code:

1. Viết một câu nghiệp vụ có từ **“trước”, “sau”, “chỉ khi”, “không được”**.
2. Xác định ranh giới cần quan sát: inventory, payment, repository, event, hay một trạng thái công khai.
3. Phân biệt **kết quả đúng**, **thứ tự bắt buộc** và **tương tác bị cấm**.
4. Chỉ đưa các mock có quan hệ vào `InOrder`.
5. Assert output/exception trước hoặc cùng với verification cần thiết.
6. Chọn matcher đủ cụ thể để bảo vệ ID, amount và payload quan trọng.
7. Không dùng `verifyNoMoreInteractions` như phản xạ.
8. Kiểm tra nhánh lỗi, nhất là compensation và tác dụng phụ không được phép.
9. Hỏi test có tiếp tục pass khi đổi helper hoặc tối ưu nội bộ hợp lệ hay không.
10. Nếu yêu cầu là commit/delivery thật, bổ sung integration/contract test thay vì tăng verification trên mock.

Một mẫu tối giản:

~~~java
// Arrange
when(inventory.reserve("BOOK-1", 2)).thenReturn(true);
when(payments.charge("ORD-42", total))
        .thenReturn(new PaymentReceipt("PAY-9"));

// Act
PlacedOrder actual = service.place(request);

// Assert
assertEquals(expected, actual);

// Verify CHỈ những cạnh nghiệp vụ.
InOrder order = inOrder(inventory, payments);
order.verify(inventory).reserve("BOOK-1", 2);
order.verify(payments).charge("ORD-42", total);
~~~

Trong SUT đầy đủ ở mục 8, mẫu này cần stub thêm `PricePort` để service có thể đi đến reserve/charge. Đoạn trên chỉ minh họa **hình dạng của một test contract**, không phải phương thức test đầy đủ có thể chép nguyên vào bộ test ở mục 10.

## 20. Bài tập thực hành

### Bài 1 — Phân loại thứ tự

Phân loại các cặp sau thành “thứ tự nghiệp vụ”, “chi tiết triển khai” hoặc “chưa đủ thông tin”: giữ hàng/thu tiền, ghi log/tạo DTO, lưu đơn/phát sự kiện, kiểm tra cache/đọc catalog, validate/gọi payment. Giải thích hậu quả khi đổi thứ tự.

### Bài 2 — Viết invariant thay cho mô tả code

Cho chuỗi `loadPrice → calculate → reserve → charge → save → publish`, viết ra **ba quan hệ trước/sau tối thiểu** mà hệ thống bán hàng của bài phải giữ. Không nhắc tên helper private.

### Bài 3 — InOrder tối thiểu

Viết test chỉ xác minh `inventory.reserve` trước `payments.charge`. Giải thích vì sao không cần đưa `PricePort`, logger hoặc helper vào controller nếu không có yêu cầu tương ứng.

### Bài 4 — Mutation về thứ tự

Cố ý chuyển `charge` lên trước `reserve` trong bản sao SUT của bài. Chạy test thành công và chỉ ra verification nào phát hiện lỗi. Sau đó hoàn nguyên.

### Bài 5 — Thanh toán bị từ chối

Stub `PaymentPort.charge` ném `PaymentDeclinedException`. Assert lỗi, verify `reserve → charge → release` và không có interaction với `OrderStore` hoặc `OrderEvents`.

### Bài 6 — Hết hàng không được thanh toán

Stub `reserve` trả false, assert `OutOfStockException`, và chứng minh `PaymentPort` không được gọi. Giải thích vì sao không cần `InOrder` trong test này.

### Bài 7 — Matcher quá rộng

Đổi verify `charge("ORD-42", 100.00)` thành `charge(anyString(), any(BigDecimal.class))`. Sau đó cố tình gửi sai order ID hoặc amount. Phân tích test nào có thể bị pass sai và cách sửa.

### Bài 8 — Captor kết hợp với thứ tự

Dùng `ArgumentCaptor<PlacedOrder>` trong `sequence.verify(orders).save(captor.capture())`, rồi verify `events.publish(...)` xảy ra sau. Assert đúng `orderId`, `total` và `paymentId`.

### Bài 9 — Fake kiểm tra bù trừ

Thay `InventoryPort` bằng `InMemoryInventory` và mô phỏng thanh toán bị từ chối. Assert tồn kho khả dụng và reserved quay về trạng thái ban đầu. So sánh với việc chỉ verify `release`.

### Bài 10 — Tác dụng của verifyNoMoreInteractions

Thêm một lời ghi metrics hợp lệ trong service. Nếu test cũ verify tất cả mock với `verifyNoMoreInteractions`, phân tích tại sao nó có thể fail không cần thiết. Viết lại để chỉ cấm tác động nghiệp vụ sai.

### Bài 11 — Commit không đồng nghĩa save invocation

Giả sử `OrderStore.save` dùng JPA trong một transaction còn mở, còn `events.publish` gửi ngay qua broker. Giải thích vì sao `InOrder(save,publish)` không chứng minh consumer sẽ thấy row đã commit. Đề xuất một integration test hoặc transactional outbox.

### Bài 12 — Thiết kế lại test sau refactor

Tách `PlaceOrderService` thành nhiều helper pure, thêm cache và chuyển mapper sang một class riêng mà vẫn giữ quan hệ `reserve → charge → save → publish`. Xác định những test nên vẫn pass và những verification cần bỏ vì phụ thuộc implementation.

## 21. Checklist kết thúc bài

- [ ] Có thể giải thích sự khác nhau giữa thứ tự nghiệp vụ và thứ tự triển khai nội bộ.
- [ ] Không viết `InOrder` chỉ để chép lại từng lời gọi trong source.
- [ ] Biết chọn những cặp thao tác cần giữ quan hệ trước/sau.
- [ ] Biết `InOrder` kiểm tra invocation trên mock, không chứng minh commit hoặc delivery.
- [ ] Biết `InOrder` có thể xác minh trình tự tương đối mà không buộc mọi call.
- [ ] Phân biệt `InOrder.verifyNoMoreInteractions` với `Mockito.verifyNoMoreInteractions`.
- [ ] Kết hợp assert kết quả với verify tương tác có ý nghĩa.
- [ ] Viết được test `reserve → charge → save → publish` trong luồng thành công.
- [ ] Viết được test `reserve → charge → release` khi thanh toán bị từ chối.
- [ ] Dùng `verifyNoInteractions` để cấm lưu đơn và phát event khi lỗi.
- [ ] Không dùng matcher quá rộng làm mất kiểm tra ID, amount hoặc payload.
- [ ] Biết khi nào `ArgumentCaptor` giúp quan sát dữ liệu SUT tạo ra.
- [ ] Biết khi nào fake và assertion trạng thái rõ hơn interaction verification.
- [ ] Không ràng buộc thứ tự mapper, helper, logging hoặc cache nếu không thuộc hợp đồng.
- [ ] Biết phân tích refactor/mutation để kiểm tra tính bền của test.
- [ ] Không suy ra repository đã commit từ một lời gọi `save` trên mock.
- [ ] Nhận diện trường hợp cần outbox, transaction hoặc integration test.
- [ ] Có thể giải thích vì sao test tốt phải **bắt lỗi nghiệp vụ thật**, nhưng vẫn cho phép thay đổi cách triển khai hợp lệ.

**Ghi nhớ:** thứ tự xử lý nghiệp vụ là một **hợp đồng về nhân quả và tác dụng ngoài**, còn thứ tự triển khai nội bộ là một lựa chọn thiết kế có thể thay đổi. Dùng Mockito `InOrder` để bảo vệ các ràng buộc như **giữ hàng trước khi thu tiền** và **lưu đơn trước khi yêu cầu phát sự kiện**; kết hợp kiểm tra kết quả và những tương tác bị cấm. Đừng biến test thành bản chụp từng dòng code: test bền phải thất bại khi nghiệp vụ sai và tiếp tục xanh khi refactor đúng.

