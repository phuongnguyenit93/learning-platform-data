# Thu thập DTO, entity và thông điệp được gửi ra ngoài

## 1. Vì sao phải thu thập đối số thay vì chỉ verify có lời gọi?

Trong module **ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING**, mục tiêu của unit test Java là dùng test double và Mockito để cô lập các phụ thuộc nhưng vẫn kiểm tra đúng hành vi nghiệp vụ. Khi đối tượng đang kiểm thử **tự tạo** một DTO, entity hoặc thông điệp rồi chuyển nó cho repository/API/event bus, test thường không có sẵn tham chiếu tới object đó.

Ví dụ:

~~~java
OrderEntity entity = new OrderEntity(...);
repository.save(entity);

OrderPlacedMessage event = new OrderPlacedMessage(...);
eventBus.publish(event);
~~~

Chỉ viết:

~~~java
verify(repository).save(any(OrderEntity.class));
verify(eventBus).publish(any(OrderPlacedMessage.class));
~~~

thì test có thể xanh ngay cả khi entity ghi **sai khách hàng hoặc sai tổng tiền**, hay event mang **sai mã đơn**. Hai phép verify chỉ chứng minh đã có lời gọi nhận object đúng kiểu, không chứng minh dữ liệu bên trong đúng.

Mockito **`ArgumentCaptor<T>`** giúp lấy ra đối số đã được truyền cho mock ở bước Act, sau đó dùng assertion của JUnit để kiểm tra các thuộc tính quan trọng:

~~~java
ArgumentCaptor<OrderEntity> entityCaptor =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(entityCaptor.capture());

OrderEntity savedArgument = entityCaptor.getValue();
assertEquals("C-42", savedArgument.customerId());
assertEquals(5_500L, savedArgument.totalCents());
~~~

**Điểm cốt lõi:** captor thu thập **tham chiếu đối số được truyền tại ranh giới mock**. Nó không tự đọc database, không nghe broker thực, không snapshot sâu một object mutable và không tự chứng minh side effect ngoài hệ thống đã thành công.

Bài học thuộc chương **Thu thập tham số** và tập trung đúng ba loại dữ liệu thường xuất hiện trong một service:

1. **Entity gửi tới repository** — cần lưu giá trị gì?
2. **DTO gửi tới một API/adapter** — người nhận nhận được dữ liệu gì?
3. **Thông điệp/event gửi ra ngoài** — event có mô tả chính xác điều đã xảy ra?

### Sau bài này bạn sẽ có thể

- Tạo captor bằng `ArgumentCaptor.forClass(...)` hoặc `@Captor`.
- Thu thập entity từ `repository.save(...)`, DTO từ cổng gửi email và event từ publisher.
- Dùng `capture()` trong `verify(...)`, sau đó đọc `getValue()` hay `getAllValues()`.
- So sánh dữ liệu qua các ranh giới để phát hiện lỗi mapping, sai tổng tiền hoặc sai correlation ID.
- Phân biệt **đối số được gửi vào `save`** với **giá trị repository trả về** sau khi lưu.
- Nhận biết bẫy object mutable: captor giữ tham chiếu, **không phải ảnh chụp lịch sử**.
- Chọn giữa captor, `eq(expected)` và `argThat(...)` để test đủ mạnh nhưng không khóa vào chi tiết triển khai.

> **Môi trường minh họa:** Java 17+, JUnit Jupiter và Mockito. Toàn bộ ví dụ chạy logic service thật với mock ở ranh giới. Chúng không yêu cầu Spring `ApplicationContext`, database hay message broker thật.

## 2. Phân biệt điều muốn quan sát ở từng ranh giới

Dữ liệu có thể đều là object Java, nhưng mỗi ranh giới có trách nhiệm khác nhau:

| Ranh giới | Loại đối số | Hợp đồng đáng kiểm tra | Không nên suy diễn |
| --- | --- | --- | --- |
| `OrderRepository.save(entity)` | Entity/domain persistence model | Đúng khách, đơn hàng, dòng hàng, tổng tiền và trạng thái tại thời điểm save | Database đã commit, generated ID đã được cấp thật |
| `ReceiptGateway.send(dto)` | DTO cho adapter gửi biên nhận | Đúng người nhận, mã đơn, số tiền | Email đã được gửi/nhận |
| `OutboundEventBus.publish(message)` | Thông điệp tích hợp | Đúng event ID, order ID, khách, tổng tiền và payload cần thiết | Message đã vào broker hoặc consumer đã xử lý |
| `OrderIdSource.nextOrderId()` | Không nhận đối số | Cung cấp ID kiểm thử xác định | Có thể dùng captor để thu thập giá trị trả về; captor chỉ bắt **đối số** |

Với test xử lý đơn, `verify(repository).save(any(...))` quá rộng nếu mục đích là chứng minh **entity được tạo đúng**. Nhưng `verify(repository).save(expectedEntity)` cũng có thể bất tiện nếu entity là class mutable hoặc không định nghĩa `equals` theo giá trị. Captor là lựa chọn dễ đọc khi cần kiểm tra **nhiều thuộc tính riêng**.

Các phép kiểm tra nên xuất phát từ hợp đồng. Ví dụ, **tổng tiền và mã đơn** thường cần chính xác; còn một metadata không liên quan tới yêu cầu test có thể không cần kiểm tra. Captor không bắt buộc bạn assert mọi field hiện có trong class.

## 3. Ví dụ xuyên suốt: đặt hàng, lưu entity, phát event và gửi email

Ta xét một chức năng đặt hàng nhỏ. Khi nhận yêu cầu, dịch vụ phải:

1. Kiểm tra khách, email và danh sách mặt hàng.
2. Tính tổng tiền từ số lượng và đơn giá; không thực hiện I/O nếu đầu vào sai.
3. Sinh mã đơn, tạo `OrderEntity` rồi gửi vào `OrderRepository.save(...)`.
4. Dựa trên entity repository trả về, tạo `OrderPlacedMessage` và gửi tới event bus.
5. Tạo `ReceiptEmail` và gửi tới cổng email.
6. Trả `OrderSummary` cho caller.

Mục tiêu của test là kiểm tra **ba payload ở ba ranh giới**. Không có repository hay email server thật.

### 3.1. Các kiểu dữ liệu

Đặt các kiểu sau trong package `example.orders`. Các `record` nhỏ tạo dữ liệu bất biến theo giá trị; `OrderEntity` là class đại diện entity ở ranh giới persistence để minh họa trường hợp cần kiểm tra nhiều getter.

~~~java
package example.orders;

import java.util.List;

record OrderLine(String sku, int quantity, long unitPriceCents) {}

record PlaceOrderRequest(
    String customerId,
    String email,
    List<OrderLine> lines
) {}

enum OrderStatus {
    PLACED
}

final class OrderEntity {
    private final String id;
    private final String customerId;
    private final List<OrderLine> lines;
    private final long totalCents;
    private final OrderStatus status;

    OrderEntity(
        String id,
        String customerId,
        List<OrderLine> lines,
        long totalCents,
        OrderStatus status
    ) {
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.totalCents = totalCents;
        this.status = status;
    }

    String id() { return id; }
    String customerId() { return customerId; }
    List<OrderLine> lines() { return lines; }
    long totalCents() { return totalCents; }
    OrderStatus status() { return status; }
}

record ReceiptEmail(
    String recipient,
    String orderId,
    long amountCents
) {}

record OrderPlacedMessage(
    String eventId,
    String orderId,
    String customerId,
    long totalCents,
    List<OrderLine> lines
) {
    OrderPlacedMessage {
        lines = List.copyOf(lines);
    }
}

record OrderSummary(String orderId, long totalCents) {}
~~~

Ở đây, `OrderEntity` là mô hình persistence tối giản, **không phải JPA entity đầy đủ**: một entity JPA thực tế có thể cần constructor không đối số, mapping, trạng thái managed/detached, ID sinh bởi database và lifecycle riêng. Bài học tập trung vào **đối số gửi tới repository**, không kiểm thử JPA.

### 3.2. Các cổng phụ thuộc

~~~java
package example.orders;

interface OrderIdSource {
    String nextOrderId();
    String nextEventId();
}

interface OrderRepository {
    OrderEntity save(OrderEntity entity);
}

interface ReceiptGateway {
    void send(ReceiptEmail email);
}

interface OutboundEventBus {
    void publish(OrderPlacedMessage message);
}
~~~

Lời gọi `save(...)` trả một `OrderEntity` đại diện trạng thái mà repository cung cấp sau thao tác lưu. Trong test, ta sẽ stub cách trả về này. Với repository thật, giá trị trả về có thể là object khác với object được truyền vào (ví dụ khi một adapter merge/copy đối tượng).

### 3.3. Dịch vụ thật đang kiểm thử

~~~java
package example.orders;

final class PlaceOrderService {
    private final OrderIdSource ids;
    private final OrderRepository repository;
    private final OutboundEventBus events;
    private final ReceiptGateway receipts;

    PlaceOrderService(
        OrderIdSource ids,
        OrderRepository repository,
        OutboundEventBus events,
        ReceiptGateway receipts
    ) {
        this.ids = ids;
        this.repository = repository;
        this.events = events;
        this.receipts = receipts;
    }

    OrderSummary place(PlaceOrderRequest request) {
        if (request == null
                || request.customerId() == null
                || request.customerId().isBlank()
                || request.email() == null
                || request.email().isBlank()
                || request.lines() == null
                || request.lines().isEmpty()) {
            throw new IllegalArgumentException("Invalid order");
        }

        long total = 0L;
        for (OrderLine line : request.lines()) {
            if (line == null
                    || line.sku() == null
                    || line.sku().isBlank()
                    || line.quantity() <= 0
                    || line.unitPriceCents() < 0) {
                throw new IllegalArgumentException("Invalid line");
            }

            long lineTotal = Math.multiplyExact(
                line.unitPriceCents(), line.quantity()
            );
            total = Math.addExact(total, lineTotal);
        }

        if (total <= 0) {
            throw new IllegalArgumentException("Invalid total");
        }

        OrderEntity candidate = new OrderEntity(
            ids.nextOrderId(),
            request.customerId(),
            request.lines(),
            total,
            OrderStatus.PLACED
        );

        OrderEntity stored = repository.save(candidate);

        OrderPlacedMessage message = new OrderPlacedMessage(
            ids.nextEventId(),
            stored.id(),
            stored.customerId(),
            stored.totalCents(),
            stored.lines()
        );
        events.publish(message);

        receipts.send(new ReceiptEmail(
            request.email(),
            stored.id(),
            stored.totalCents()
        ));

        return new OrderSummary(
            stored.id(), stored.totalCents()
        );
    }
}
~~~

**Ý nghĩa các ranh giới:**

- `OrderEntity candidate` được **tạo trong service**: test không thể tham chiếu trực tiếp tới object này trước khi Act, nhưng có thể capture đối số của `save`.
- `OrderPlacedMessage` và `ReceiptEmail` cũng được tạo trong service, nên captor cho phép kiểm tra nội dung đã chuyển cho hai adapter.
- `stored` là kết quả từ repository. Sử dụng nó tạo message và email cho thấy giá trị sau save có thể ảnh hưởng dữ liệu đầu ra.

**Giới hạn cố ý:** code minh họa chưa có transaction, outbox, xử lý email thất bại, phân quyền hay bảo đảm idempotency. Các yêu cầu này cần thiết kế và test riêng. `Math.addExact`/`multiplyExact` giúp báo overflow số học, nhưng không thay thế kiểm tra business rule tiền tệ của hệ thống thật.

### 3.4. Sơ đồ quan sát

~~~mermaid
sequenceDiagram
    participant T as JUnit test
    participant S as PlaceOrderService thật
    participant R as OrderRepository mock
    participant E as OutboundEventBus mock
    participant M as ReceiptGateway mock
    T->>S: place(request)
    S->>S: Tạo OrderEntity
    S->>R: save(entity)
    Note over R: Captor kiểm tra entity đầu vào
    R-->>S: stored entity
    S->>E: publish(OrderPlacedMessage)
    Note over E: Captor kiểm tra thông điệp
    S->>M: send(ReceiptEmail)
    Note over M: Captor kiểm tra DTO
    S-->>T: OrderSummary
    T->>T: Assertions trên 3 payload và kết quả
~~~

## 4. Test hoàn chỉnh: capture cùng lúc entity, DTO và event

Đặt lớp test trong `src/test/java/example/orders/PlaceOrderServiceTest.java`. Dùng MockitoExtension để khởi tạo mock, còn dịch vụ là object thật.

~~~java
package example.orders;

import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.*;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.ArgumentCaptor;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class PlaceOrderServiceTest {
    @Mock OrderIdSource ids;
    @Mock OrderRepository repository;
    @Mock OutboundEventBus events;
    @Mock ReceiptGateway receipts;

    private PlaceOrderService service;

    @BeforeEach
    void setUp() {
        service = new PlaceOrderService(
            ids, repository, events, receipts
        );
    }

    @Test
    void capturesEntityEmailDtoAndOutboundMessage() {
        List<OrderLine> lines = List.of(
            new OrderLine("BOOK-1", 2, 1_500L),
            new OrderLine("PEN-1", 1, 2_500L)
        );
        PlaceOrderRequest request = new PlaceOrderRequest(
            "C-42", "buyer@example.test", lines
        );

        // Arrange: test điều khiển ID và phản hồi của repository.
        when(ids.nextOrderId()).thenReturn("ORD-204");
        when(ids.nextEventId()).thenReturn("EVT-204");
        when(repository.save(any(OrderEntity.class)))
            .thenAnswer(invocation ->
                invocation.getArgument(0, OrderEntity.class)
            );

        // Act: thực thi đúng một lần logic service thật.
        OrderSummary actual = service.place(request);

        // Assert 1: kết quả trả cho caller.
        assertEquals(new OrderSummary("ORD-204", 5_500L), actual);

        // Assert 2: thu thập dữ liệu gửi tới ba ranh giới.
        ArgumentCaptor<OrderEntity> entityCaptor =
            ArgumentCaptor.forClass(OrderEntity.class);
        ArgumentCaptor<OrderPlacedMessage> eventCaptor =
            ArgumentCaptor.forClass(OrderPlacedMessage.class);
        ArgumentCaptor<ReceiptEmail> emailCaptor =
            ArgumentCaptor.forClass(ReceiptEmail.class);

        verify(repository).save(entityCaptor.capture());
        verify(events).publish(eventCaptor.capture());
        verify(receipts).send(emailCaptor.capture());

        OrderEntity saved = entityCaptor.getValue();
        OrderPlacedMessage published = eventCaptor.getValue();
        ReceiptEmail emailed = emailCaptor.getValue();

        // Assert 3: entity được yêu cầu lưu.
        assertAll(
            () -> assertEquals("ORD-204", saved.id()),
            () -> assertEquals("C-42", saved.customerId()),
            () -> assertEquals(5_500L, saved.totalCents()),
            () -> assertEquals(OrderStatus.PLACED, saved.status()),
            () -> assertEquals(lines, saved.lines())
        );

        // Assert 4: event đưa ra ngoài.
        assertAll(
            () -> assertEquals("EVT-204", published.eventId()),
            () -> assertEquals("ORD-204", published.orderId()),
            () -> assertEquals("C-42", published.customerId()),
            () -> assertEquals(5_500L, published.totalCents()),
            () -> assertEquals(lines, published.lines())
        );

        // Assert 5: DTO biên nhận.
        assertAll(
            () -> assertEquals(
                "buyer@example.test", emailed.recipient()
            ),
            () -> assertEquals("ORD-204", emailed.orderId()),
            () -> assertEquals(5_500L, emailed.amountCents())
        );

        // Assert 6: cùng một giao dịch phải dùng cùng mã và số tiền.
        assertEquals(saved.id(), published.orderId());
        assertEquals(saved.id(), emailed.orderId());
        assertEquals(saved.totalCents(), published.totalCents());
        assertEquals(saved.totalCents(), emailed.amountCents());
    }
}
~~~

Bộ dữ liệu tính ra:

- Sách: `2 × 1.500 = 3.000` cent.
- Bút: `1 × 2.500 = 2.500` cent.
- Tổng: **5.500 cent**.

Test bắt lỗi nếu service tính sai, lưu sai entity, gửi event sai nội dung hoặc gửi email biên nhận khác số tiền.

### Vì sao không cần stub `publish` hoặc `send`?

Cả `OutboundEventBus.publish(...)` và `ReceiptGateway.send(...)` là phương thức `void` trên Mockito mock mặc định. Nếu không có stubbing riêng, chúng không tạo side effect thật nhưng **vẫn ghi nhận lời gọi**, nên `verify(...capture())` hoạt động.

### Vì sao cần thenAnswer cho save?

`OrderRepository.save(...)` là phương thức **có giá trị trả về**. Nếu không stub, Mockito thường trả `null` đối với `OrderEntity`; code sẽ lỗi ở `stored.id()`. Do test hiện tại không kiểm tra cách adapter persistence sinh entity mới, ta dùng một answer đơn giản **trả lại chính đối số nhận được**:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));
~~~

Stubbing này chỉ mô phỏng phản hồi repository đủ cho luồng. Phần **verification bằng captor** sau Act mới kiểm tra dữ liệu entity.

**Không nên tạo lại quy trình persistence phức tạp trong `thenAnswer`** nếu test chỉ nhắm vào mapping của service.

## 5. Đọc riêng từng captor: ba câu hỏi nghiệp vụ khác nhau

### 5.1. Entity gửi tới repository: dịch vụ định lưu cái gì?

~~~java
ArgumentCaptor<OrderEntity> entityCaptor =
    ArgumentCaptor.forClass(OrderEntity.class);

verify(repository).save(entityCaptor.capture());

OrderEntity candidate = entityCaptor.getValue();
assertEquals("C-42", candidate.customerId());
assertEquals(OrderStatus.PLACED, candidate.status());
assertEquals(5_500L, candidate.totalCents());
~~~

Captor chứng minh **dịch vụ đã gửi object mang các trường trên vào mock repository**. Nó không chứng minh:

- Database thật đã ghi bản ghi.
- Transaction đã commit.
- Entity đã được cấp generated ID thật.
- JPA cascade/constraint/trigger hoạt động như mong đợi.

Đối với unit test của service, đó là mức quan sát phù hợp; các cam kết về persistence thật thuộc integration test.

### 5.2. DTO gửi tới adapter: người nhận sẽ được yêu cầu gửi gì?

~~~java
ArgumentCaptor<ReceiptEmail> emailCaptor =
    ArgumentCaptor.forClass(ReceiptEmail.class);

verify(receipts).send(emailCaptor.capture());

ReceiptEmail dto = emailCaptor.getValue();
assertEquals("buyer@example.test", dto.recipient());
assertEquals("ORD-204", dto.orderId());
assertEquals(5_500L, dto.amountCents());
~~~

Ở đây `ReceiptEmail` là DTO. Test không cần xác minh thư đã được server email nhận, chỉ kiểm tra **dữ liệu mà service yêu cầu adapter gửi**.

Nếu email template được render trong adapter, hãy có unit test riêng cho template/adapter. Tránh kiểm tra HTML email trong test `PlaceOrderService` trừ khi đó là trách nhiệm của lớp này.

### 5.3. Thông điệp gửi ra event bus: sự kiện nói gì?

~~~java
ArgumentCaptor<OrderPlacedMessage> eventCaptor =
    ArgumentCaptor.forClass(OrderPlacedMessage.class);

verify(events).publish(eventCaptor.capture());

OrderPlacedMessage message = eventCaptor.getValue();
assertEquals("EVT-204", message.eventId());
assertEquals("ORD-204", message.orderId());
assertEquals("C-42", message.customerId());
assertEquals(5_500L, message.totalCents());
~~~

Captor kiểm tra payload event mà service tạo. Nếu contract với consumer yêu cầu version, event type, timestamp hoặc idempotency key, đó có thể là các trường quan trọng cần kiểm tra riêng.

**Không đồng nhất publish invocation với broker delivery.** Broker có thể lỗi sau khi nhận lời gọi, hoặc consumer có thể chưa xử lý. Unit test với mock chỉ bảo vệ nội dung và quyết định gửi thông điệp ở lớp đang kiểm thử.

## 6. Phân biệt entity truyền vào save và entity trả về sau save

Một lỗi nhận thức thường gặp: đọc `entityCaptor.getValue()` rồi gọi nó là "entity đã lưu thành công". Nó thực chất là **đối số truyền vào `repository.save`**.

Hãy xem ba khái niệm:

| Giá trị | Nguồn | Captor của `save` có lấy được không? |
| --- | --- | --- |
| `candidate` | Service dựng trước khi gọi repository | **Có**, vì nó là đối số |
| `stored` | `repository.save(candidate)` trả về | **Không trực tiếp** bằng captor của đối số; đây là return value |
| Bản ghi database thực tế | Persistence engine | **Không**, cần kiểm thử tích hợp |

Giả sử repository có hợp đồng **trả một entity khác** chứa ID được chuẩn hóa hoặc sinh mới. Ta có thể cấu hình phản hồi test để kiểm tra service có dùng dữ liệu sau save:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(invocation -> {
        OrderEntity requested =
            invocation.getArgument(0, OrderEntity.class);

        return new OrderEntity(
            "DB-204", // ID mà test mô phỏng repository trả về
            requested.customerId(),
            requested.lines(),
            requested.totalCents(),
            requested.status()
        );
    });
~~~

Nếu dùng đoạn này **thay** stubbing ở mục 4, thì:

- `entityCaptor.getValue().id()` vẫn là `"ORD-204"` — ID mà service truyền vào save.
- `OrderSummary.orderId()` có thể là `"DB-204"` nếu service dùng `stored.id()`.
- `ReceiptEmail.orderId()` và `OrderPlacedMessage.orderId()` cũng nên là `"DB-204"` theo code ví dụ.

Khi thay stubbing, bạn cũng phải **đổi expected assertions** cho output/event/email tương ứng; không được giữ nguyên kỳ vọng của test chính ở mục 4. Đây là một kịch bản **riêng** nhằm kiểm tra quan hệ giữa input và output của repository.

Một adapter persistence thật có thể trả cùng instance, một instance được cập nhật hoặc một instance mới tùy hợp đồng. **Không giả định `save` luôn trả cùng tham chiếu**, và đừng coi dữ liệu captor là snapshot trước khi persistence thay đổi entity.

## 7. Kiểm tra tính nhất quán giữa nhiều ranh giới

Lợi ích lớn nhất của captor khi service tạo nhiều payload là so sánh **quan hệ giữa chúng**, không chỉ assert mỗi object độc lập.

Ví dụ, nếu service nhận tổng tiền đúng nhưng event ghi số tiền khác email, hai hệ thống downstream sẽ có cách hiểu khác nhau về giao dịch. Ta nên kiểm tra:

~~~java
assertEquals(saved.id(), published.orderId());
assertEquals(saved.id(), emailed.orderId());
assertEquals(saved.totalCents(), published.totalCents());
assertEquals(saved.totalCents(), emailed.amountCents());
~~~

Những assertion này bảo vệ **invariant xuyên ranh giới**. Đôi khi chúng còn hữu ích hơn việc hard-code ba lần cùng một giá trị.

Tuy nhiên, cần lưu ý khả năng **cùng sai**: nếu cả ba payload đều mang tổng 5.000 cent do tính sai, các phép so sánh chéo vẫn pass. Vì vậy, test nên có thêm **nguồn kỳ vọng độc lập** từ fixture:

~~~java
assertEquals(5_500L, saved.totalCents());
~~~

Kết hợp cả hai:

1. **Kỳ vọng độc lập**: tổng đúng theo input là 5.500 cent.
2. **Nhất quán xuyên ranh giới**: repository, event và email cùng nói về một đơn và số tiền.

Không nên chỉ assert rằng các object bằng nhau với nhau mà quên kiểm tra chúng có **đúng nghiệp vụ** hay không.

## 8. ArgumentCaptor lấy một hay nhiều lời gọi?

`getValue()` thường dùng khi verify **một lời gọi**. Nếu có nhiều lời gọi cùng phương thức, `getAllValues()` trả danh sách giá trị đã capture theo thứ tự các lần invocation khớp.

Ví dụ dịch vụ xử lý hai đơn trong cùng test. Đây là **một test khác**; có thể đặt như phương thức bổ sung trong `PlaceOrderServiceTest` đã khai báo ở mục 4:

~~~java
@Test
void capturesAllPublishedMessagesAcrossTwoOrders() {
    when(ids.nextOrderId())
        .thenReturn("ORD-205", "ORD-206");
    when(ids.nextEventId())
        .thenReturn("EVT-205", "EVT-206");
    when(repository.save(any(OrderEntity.class)))
        .thenAnswer(inv ->
            inv.getArgument(0, OrderEntity.class)
        );

    PlaceOrderRequest first = new PlaceOrderRequest(
        "C-1", "one@example.test",
        List.of(new OrderLine("BOOK-1", 1, 3_000L))
    );
    PlaceOrderRequest second = new PlaceOrderRequest(
        "C-2", "two@example.test",
        List.of(new OrderLine("PEN-1", 2, 1_000L))
    );

    service.place(first);
    service.place(second);

    ArgumentCaptor<OrderPlacedMessage> eventsCaptor =
        ArgumentCaptor.forClass(OrderPlacedMessage.class);

    verify(events, times(2)).publish(eventsCaptor.capture());

    List<OrderPlacedMessage> messages =
        eventsCaptor.getAllValues();

    assertEquals(2, messages.size());
    assertEquals("ORD-205", messages.get(0).orderId());
    assertEquals("EVT-205", messages.get(0).eventId());
    assertEquals(3_000L, messages.get(0).totalCents());

    assertEquals("ORD-206", messages.get(1).orderId());
    assertEquals("EVT-206", messages.get(1).eventId());
    assertEquals(2_000L, messages.get(1).totalCents());
}
~~~

**Lưu ý về số lần gọi:**

- `verify(events, times(2)).publish(eventsCaptor.capture())` yêu cầu **hai invocation khớp** và bắt đối số của chúng.
- Nếu lời gọi chỉ xảy ra một lần, verification sẽ fail; đừng gọi `getAllValues()` rồi tự đoán vì sao thiếu phần tử.
- `getValue()` khi có nhiều giá trị capture thường trả **giá trị capture cuối**, không thay thế `getAllValues()` khi cần kiểm tra từng event.
- Thứ tự phần tử của `getAllValues()` phản ánh **thứ tự invocation trên mock trong test này**. Đừng dùng chỉ số 0/1 để khóa thứ tự nếu contract không đòi hỏi. Với hệ thống có thứ tự không xác định, hãy dùng phép so sánh theo ID/map hoặc tập giá trị phù hợp.

### Trường hợp phương thức nhận danh sách

Nếu publisher có API `publishBatch(List<OrderPlacedMessage>)`, đó là **một lời gọi với một list**, không phải hai lời gọi `publish(message)`. Captor phải thu thập **list đối số** rồi assert nội dung của nó, thay vì kỳ vọng `times(2)`.

Ngược lại, nếu có hai lần gọi `publishBatch(...)`, `getAllValues()` sẽ trả **hai list**. Luôn phân biệt "số lời gọi tới mock" với "số phần tử bên trong DTO/collection".

## 9. Dùng @Captor và type generic cho payload phức tạp

Thay vì tạo captor trong mỗi phương thức test, Mockito hỗ trợ annotation `@Captor`. Cách này hữu ích nếu cùng một loại payload được capture trong nhiều test.

~~~java
import org.mockito.Captor;

@ExtendWith(MockitoExtension.class)
class CaptorFieldsExample {
    @Mock OutboundEventBus events;
    @Captor ArgumentCaptor<OrderPlacedMessage> eventCaptor;

    @Test
    void capturesMessage() {
        OrderPlacedMessage message = new OrderPlacedMessage(
            "EVT-1", "ORD-1", "C-1", 1_000L,
            List.of(new OrderLine("SKU-1", 1, 1_000L))
        );

        events.publish(message);

        verify(events).publish(eventCaptor.capture());
        assertEquals("EVT-1", eventCaptor.getValue().eventId());
    }
}
~~~

Đoạn trên là **một lớp test độc lập** để minh họa annotation; khi tách file, thêm các import JUnit/Mockito tương ứng với lớp test chính ở mục 4. `MockitoExtension` khởi tạo cả `@Mock` và `@Captor`.

### Với generic: tránh lạm dụng raw type

Giả sử API nhận danh sách thông điệp:

~~~java
interface BatchEventBus {
    void publishBatch(List<OrderPlacedMessage> messages);
}
~~~

Với `@Captor`, có thể giữ khai báo generic dễ đọc:

~~~java
@Mock BatchEventBus batchEvents;
@Captor ArgumentCaptor<List<OrderPlacedMessage>> batchCaptor;

// Sau khi code thật đã gọi batchEvents.publishBatch(...):
verify(batchEvents).publishBatch(batchCaptor.capture());

List<OrderPlacedMessage> messages =
    batchCaptor.getValue();
~~~

Đây là **đoạn mẫu đặt bên trong một lớp test có các trường tương ứng**; hãy bảo đảm có bước Act gọi `publishBatch` trước khi verify. Nếu tạo captor bằng `ArgumentCaptor.forClass(List.class)`, Java có thể phát ra cảnh báo về **generic type erasure/raw type** khi gán sang `ArgumentCaptor<List<OrderPlacedMessage>>`. `@Captor` thường thuận tiện hơn với nested generics.

Captor không kiểm tra đầy đủ loại phần tử bên trong list tại runtime; test vẫn cần assertion về nội dung phần tử để chứng minh payload đúng.

## 10. Bẫy quan trọng: captor giữ reference, không tạo snapshot

Đối với DTO bất biến (`record`) và các entity không thay đổi sau khi gửi, `getValue()` thường khá trực quan. Nhưng với **entity JPA mutable** hoặc message có setter, có một vấn đề tinh vi:

> Mockito ghi nhận **tham chiếu object** đã được truyền; nếu object bị sửa sau lời gọi, khi bạn capture và đọc nó thì bạn có thể thấy **trạng thái mới**, không phải trạng thái ở thời điểm lời gọi.

Ví dụ độc lập:

~~~java
interface MutableSink {
    void accept(MutablePayload payload);
}

static final class MutablePayload {
    String status;

    MutablePayload(String status) {
        this.status = status;
    }
}

@Test
void captorSeesLaterMutation() {
    MutableSink sink = mock(MutableSink.class);
    MutablePayload payload = new MutablePayload("NEW");

    sink.accept(payload);
    payload.status = "UPDATED"; // Biến đổi sau invocation.

    ArgumentCaptor<MutablePayload> captor =
        ArgumentCaptor.forClass(MutablePayload.class);

    verify(sink).accept(captor.capture());

    // Captor trả về cùng object đang có trạng thái UPDATED.
    assertSame(payload, captor.getValue());
    assertEquals("UPDATED", captor.getValue().status);
}
~~~

Đặt `MutableSink` và lớp lồng `MutablePayload` bên trong một lớp test, cùng phương thức `@Test` trên; các import JUnit/Mockito giống mẫu ở mục 4. Test chỉ thấy **reference đã thay đổi**; không được kết luận `sink.accept(...)` đã nhận một payload có status `UPDATED` tại thời điểm nó được gọi.

### Khi cần kiểm tra dữ liệu *ngay lúc gọi*

Có ba hướng giải quyết:

1. **Ưu tiên payload bất biến**, ví dụ `record` với các trường và collection bất biến. Nếu muốn kiểm tra một event đã publish, message immutable thường là thiết kế tốt.
2. **Chụp snapshot ngay trong `Answer`** tại thời điểm mock được gọi.
3. **Dùng fake có trạng thái hoặc integration test** khi điều cần kiểm chứng là lưu bền vững sau nhiều thao tác.

Ví dụ snapshot một thuộc tính mutable vào biến riêng:

~~~java
import java.util.concurrent.atomic.AtomicReference;

AtomicReference<String> statusAtSend =
    new AtomicReference<>();

doAnswer(invocation -> {
    MutablePayload received =
        invocation.getArgument(0, MutablePayload.class);

    statusAtSend.set(received.status);
    return null; // Phương thức accept(...) trả void.
}).when(sink).accept(any(MutablePayload.class));

MutablePayload payload = new MutablePayload("NEW");
sink.accept(payload);
payload.status = "UPDATED";

assertEquals("NEW", statusAtSend.get());
verify(sink).accept(payload);
~~~

Trong một test thực tế, tạo `sink = mock(MutableSink.class)` và khai báo `MutablePayload` như ở ví dụ trước, sau đó cấu hình `doAnswer` **trước bước Act**. Giá trị `statusAtSend` là một **snapshot riêng** được ghi tại thời điểm invocation; khác với reference trong captor.

Không nên dùng `AtomicReference` chỉ vì có nhiều thread: trong ví dụ này nó là holder tiện dụng cho lambda. Nếu thật sự có xử lý bất đồng bộ, test cần đồng bộ hóa đúng giao thức để tránh race condition.

### List.copyOf không phải deep copy

Trong ví dụ đơn hàng, `OrderEntity` và `OrderPlacedMessage` gọi `List.copyOf(lines)`. Thao tác đó tạo một list không thể chỉnh sửa qua API list nhưng **không deep-copy từng phần tử**. Vì `OrderLine` là `record` gồm các giá trị bất biến nên ví dụ an toàn. Nếu phần tử là entity mutable, test vẫn phải lưu ý khả năng phần tử bị sửa sau khi gửi.

## 11. Capture không chỉ để kiểm tra object: còn để kiểm tra quan hệ dữ liệu

Hãy hình dung service vô tình tạo event với đúng ID nhưng sai khách:

~~~java
new OrderPlacedMessage(
    eventId, stored.id(),
    "WRONG-CUSTOMER", // Bug
    stored.totalCents(),
    stored.lines()
);
~~~

Một test chỉ verify:

~~~java
verify(events).publish(any(OrderPlacedMessage.class));
~~~

vẫn có thể pass. Captor cho phép phân tích và nêu rõ lỗi:

~~~java
OrderPlacedMessage published = eventCaptor.getValue();

assertEquals("C-42", published.customerId());
assertEquals(saved.customerId(), published.customerId());
~~~

Tương tự, khi email được gửi tới sai địa chỉ:

~~~java
ReceiptEmail emailed = emailCaptor.getValue();
assertEquals("buyer@example.test", emailed.recipient());
~~~

Một điểm cân bằng: test không phải assert **mọi field nội bộ** của entity. Chỉ kiểm tra các trường mà thay đổi sai sẽ phá vỡ nghiệp vụ hoặc hợp đồng tích hợp. Ví dụ nếu sau này entity thêm `createdByIp` chỉ phục vụ logging, một test về tính đúng đắn tổng tiền không nhất thiết phải thêm assertion cho trường mới.

### Mutation-thinking: test sẽ bắt lỗi nào?

| Thay đổi trong service | Assertion nào nên fail? |
| --- | --- |
| Bỏ phép nhân quantity khi tính tổng | `saved.totalCents() == 5_500L` hoặc `OrderSummary` |
| Lưu entity với khách `C-99` | `saved.customerId() == "C-42"` |
| Gửi email tới địa chỉ khác | `emailed.recipient()` |
| Event dùng order ID khác entity | `published.orderId() == saved.id()` |
| Event có tổng tiền khác email | Các phép so sánh chéo về amount |
| Event ID rỗng dù hợp đồng yêu cầu có ID | Assertion trên `published.eventId()` |
| Refactor đổi cách dựng DTO nhưng vẫn cùng payload | Test vẫn nên pass nếu giữ nguyên hợp đồng |
| Thêm helper thuần túy trước khi publish | Captor không cần đổi nếu payload không đổi |

Đây là cách đánh giá sức mạnh của test: một lỗi nghiệp vụ ở ranh giới phải khiến test fail; thay đổi triển khai hợp lệ không nên khiến test đỏ.

## 12. Capture trong nhánh lỗi: phải có hay không có payload?

Không phải mọi luồng đều tạo đủ ba payload. Nếu input không hợp lệ, service phải dừng **trước khi gọi bất kỳ phụ thuộc nào**:

~~~java
@Test
void invalidLineDoesNotCreateExternalSideEffects() {
    PlaceOrderRequest invalid = new PlaceOrderRequest(
        "C-42",
        "buyer@example.test",
        List.of(new OrderLine("BOOK-1", 0, 1_500L))
    );

    assertThrows(
        IllegalArgumentException.class,
        () -> service.place(invalid)
    );

    verifyNoInteractions(ids, repository, events, receipts);
}
~~~

Ở đây **không cần captor**, vì yêu cầu là **không có lời gọi** để capture. `verifyNoInteractions(...)` diễn đạt trực tiếp hợp đồng tốt hơn một captor rỗng hoặc `getValue()`.

### Repository báo lỗi: event và email không được gửi

~~~java
@Test
void repositoryFailureDoesNotPublishOrEmail() {
    when(ids.nextOrderId()).thenReturn("ORD-207");
    when(repository.save(any(OrderEntity.class)))
        .thenThrow(new IllegalStateException(
            "storage unavailable"
        ));

    PlaceOrderRequest request = new PlaceOrderRequest(
        "C-42",
        "buyer@example.test",
        List.of(new OrderLine("BOOK-1", 1, 5_500L))
    );

    IllegalStateException thrown = assertThrows(
        IllegalStateException.class,
        () -> service.place(request)
    );

    assertEquals("storage unavailable", thrown.getMessage());

    ArgumentCaptor<OrderEntity> captor =
        ArgumentCaptor.forClass(OrderEntity.class);

    // Save đã được yêu cầu dù mock repository ném lỗi.
    verify(repository).save(captor.capture());
    assertEquals(5_500L, captor.getValue().totalCents());

    // Không phát event hoặc email khi save chưa hoàn tất.
    verifyNoInteractions(events, receipts);
}
~~~

**Vì sao capture vẫn hoạt động?** Mockito ghi nhận invocation `save(...)` trước khi stubbing ném exception. Test có thể inspect đối số đã gửi vào repository dù lời gọi kết thúc bằng lỗi.

**Vì sao không stub `ids.nextEventId()`?** Code chỉ gọi nó **sau khi `save` trả thành công**. Trong nhánh lỗi này, lời gọi không đến đó; stub event ID sẽ thừa và có thể bị strict stubbing cảnh báo.

### Khi không có lời gọi thì getValue sẽ không có dữ liệu hợp lệ

Không nên viết:

~~~java
ArgumentCaptor<ReceiptEmail> captor =
    ArgumentCaptor.forClass(ReceiptEmail.class);

// Nếu receipts.send(...) không hề xảy ra:
verify(receipts).send(captor.capture()); // Verification fail.
ReceiptEmail email = captor.getValue();   // Không đến được dòng này.
~~~

Nếu kỳ vọng **không gửi email**, chọn `verifyNoInteractions(receipts)` hoặc `verify(receipts, never()).send(any(...))` theo phạm vi hợp đồng. Captor dùng khi **đối số được gửi là thứ cần kiểm tra**, không phải khi thao tác bị cấm.

## 13. Captor, eq và argThat: chọn cách ít phức tạp nhất

`ArgumentCaptor` không phải lựa chọn mặc định trong mọi test. Hãy bắt đầu từ câu hỏi **điều gì phải đúng?**

| Nhu cầu | Kỹ thuật phù hợp | Ví dụ |
| --- | --- | --- |
| Dữ liệu đã biết hoàn toàn và có `equals` tốt | Literal hoặc `eq(expected)` | `verify(events).publish(expectedMessage)` |
| Chỉ một hoặc hai thuộc tính cần thỏa điều kiện | `argThat(...)` | `argThat(e -> e.totalCents() == 5_500L)` |
| Đối tượng được tạo bên trong service, cần kiểm tra nhiều field | **`ArgumentCaptor` + assertions** | Capture `OrderEntity` |
| Cần so sánh nhiều payload gửi qua các adapter | Nhiều captor và assertion quan hệ | Entity ID = event order ID = email order ID |
| Có nhiều lời gọi cần đối chiếu từng payload | `times(n)` + `getAllValues()` | Hai event với hai order ID |
| Cần kiểm tra hành động **không được gọi** | `verifyNoInteractions` hoặc `never` | Không publish khi save lỗi |
| Cần kiểm tra trạng thái database thực tế | Integration test | Transaction commit và ID từ DB |

Ví dụ, nếu `OrderPlacedMessage` là record và tất cả field đã biết:

~~~java
OrderPlacedMessage expected = new OrderPlacedMessage(
    "EVT-204",
    "ORD-204",
    "C-42",
    5_500L,
    List.of(
        new OrderLine("BOOK-1", 2, 1_500L),
        new OrderLine("PEN-1", 1, 2_500L)
    )
);

verify(events).publish(expected);
~~~

Đây là một phép kiểm tra giá trị **gọn hơn captor**, nhờ `equals` của record. Nếu một trường động như timestamp/event ID không được cố định mà vẫn phải thỏa một quy tắc, `argThat` hoặc captor giúp không khóa toàn bộ object.

Ví dụ `argThat`:

~~~java
verify(events).publish(argThat(message ->
    message != null
        && "ORD-204".equals(message.orderId())
        && message.totalCents() == 5_500L
        && message.eventId() != null
        && !message.eventId().isBlank()
));
~~~

**Cân bằng:** dùng captor khi việc tách nhiều assertion giúp giải thích lỗi. Dùng literal/`eq` khi object đơn giản. Dùng `argThat` khi predicate thật sự ngắn và thuộc tính cần kiểm tra ít.

### Không nên dùng captor như một matcher cho stubbing

Lối viết sau không phải ưu tiên:

~~~java
ArgumentCaptor<OrderEntity> captor =
    ArgumentCaptor.forClass(OrderEntity.class);

when(repository.save(captor.capture()))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));
~~~

Trong stubbing, một matcher như `any(OrderEntity.class)` thường rõ ý định hơn. Captor dùng chủ yếu ở **verification sau Act**, nơi việc không gọi phương thức sẽ khiến test fail rõ ràng. Đặc biệt, dùng captor chỉ trong stubbing rồi đọc giá trị có thể làm lỗi "method không được gọi" khó chẩn đoán hơn.

Thay thế nên dùng:

~~~java
when(repository.save(any(OrderEntity.class)))
    .thenAnswer(inv -> inv.getArgument(0, OrderEntity.class));

// Sau Act:
verify(repository).save(captor.capture());
~~~

Đoạn cuối giả định `captor` đã được khai báo như ví dụ trước.

## 14. Matcher cùng invocation: đừng trộn eq với literal

Trong ví dụ chính, các phương thức `save`, `publish` và `send` mỗi phương thức chỉ có **một** tham số nên `verify(mock).method(captor.capture())` không phức tạp.

Với phương thức có nhiều tham số:

~~~java
interface AuditGateway {
    void record(String tenantId, OrderPlacedMessage message);
}
~~~

Nếu capture tham số thứ hai, tham số thứ nhất cũng phải dùng matcher:

~~~java
ArgumentCaptor<OrderPlacedMessage> captor =
    ArgumentCaptor.forClass(OrderPlacedMessage.class);

verify(audit).record(
    eq("tenant-main"),
    captor.capture()
);
~~~

Sai:

~~~java
verify(audit).record(
    "tenant-main", // literal trộn với matcher capture()
    captor.capture()
);
~~~

Vì `capture()` là một argument matcher, Mockito yêu cầu **toàn bộ đối số trong cùng invocation** được biểu diễn bằng matcher: `eq(...)`, `any(...)`, `argThat(...)`, `capture()`, v.v.

Nếu tất cả đối số đều có giá trị rõ ràng, không cần matcher nào:

~~~java
verify(audit).record(
    "tenant-main", expectedMessage
);
~~~

Cú pháp cuối giả định `expectedMessage` là message đã được chuẩn bị trong test và so sánh theo `equals()`.

### Null và kiểu đối số

- `any(OrderEntity.class)` của Mockito chỉ khớp object đúng kiểu và **không null**; không nên dùng `any()` rộng nếu hợp đồng cấm null.
- `captor.capture()` không thay thế việc kiểm tra null. Khi đọc `getValue()`, có thể cần `assertNotNull(...)` trước khi gọi getter để lỗi rõ ràng.
- Với `getAllValues()`, hãy kiểm tra số lượng kỳ vọng và ràng buộc về thứ tự nếu contract có liên quan.

## 15. Các lỗi thường gặp khi thu thập DTO/entity/message

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Captor không có giá trị, verification fail | Code chưa gọi mock hoặc gọi instance khác | Kiểm tra constructor injection, bước Act, nhánh xử lý |
| Mockito báo `Wanted but not invoked` | Sai method/sai tham số trên mock | Đọc actual invocations, xác định ranh giới đúng |
| `getValue()` không phải event mong đợi | Có nhiều lời gọi, `getValue()` lấy giá trị cuối | Dùng `times(n)` + `getAllValues()` |
| Entity cap có ID sau save dù trước đó chưa có | Entity mutable bị repository/mock sửa tại chỗ | Captor giữ reference; snapshot tại thời điểm invocation nếu cần |
| Message list bị đổi sau khi publish | List hoặc phần tử mutable được chia sẻ | Dùng payload bất biến/bản sao phù hợp |
| Test chỉ assert entity = event nhưng cùng sai tổng tiền | Thiếu expected độc lập từ input | Kết hợp assert giá trị đúng và so sánh chéo |
| Test xanh dù email sai người nhận | Chỉ verify `send(any(...))` | Capture DTO và assert recipient |
| Test chỉ dùng captor mà không có assertion | Đã thu thập nhưng chưa chứng minh điều gì | Assert các field business-critical |
| Lỗi matcher khi capture tham số thứ hai | Trộn literal với `capture()` | Dùng `eq(...)` cho tham số literal |
| `NullPointerException` trong assertion getter | Captured value null | Kiểm tra `assertNotNull` trước khi đọc |
| Test mong dữ liệu thật đã lưu | Mockito không chạy persistence engine | Dùng integration test DB và transaction |
| `@Captor` generic gặp raw type warning | Dùng `forClass(List.class)` gán không an toàn | Dùng `@Captor ArgumentCaptor<List<T>>` |
| Code test khó bảo trì vì capture tất cả object | Oververification các field không thuộc hợp đồng | Chỉ capture ranh giới quan trọng; chọn literal hoặc `argThat` khi đủ |

Một lỗi thiết kế tinh vi là **dùng captor để kiểm tra implementation chứ không kiểm tra hợp đồng**. Chẳng hạn, test bắt buộc mỗi entity phải có thứ tự setter hoặc gọi một mapper nội bộ cụ thể. Refactor sang constructor/builder hợp lệ sẽ làm test gãy vô ích. Captor nên tập trung vào **dữ liệu thực sự truyền qua ranh giới**, không vào con đường tạo ra dữ liệu đó.

## 16. Khi nào cần InOrder hoặc verifyNoMoreInteractions?

Captor bảo vệ **nội dung đối số**. Nó không mặc nhiên chứng minh **thứ tự** các lời gọi hoặc không có lời gọi bổ sung.

Nếu hợp đồng yêu cầu **lưu đơn trước rồi mới phát event**, có thể kết hợp:

~~~java
InOrder ordered = inOrder(repository, events);

ordered.verify(repository).save(any(OrderEntity.class));
ordered.verify(events).publish(any(OrderPlacedMessage.class));
~~~

Đây là ví dụ riêng; import `org.mockito.InOrder` và static `inOrder`/`any` nếu tách file. Không cần thêm `InOrder` vào mọi test capture vì thứ tự một số helper không phải hợp đồng.

**Không nên tự động thêm `verifyNoMoreInteractions(...)` cho mọi mock.** Nó có thể làm test fail khi code thêm một lời gọi hợp lệ, ví dụ metric hoặc truy vấn không liên quan. Chỉ dùng khi yêu cầu thật sự cấm mọi tương tác bổ sung.

Trong ví dụ đặt hàng, nếu hợp đồng cấm gửi hai event cho một đơn, `verify(events).publish(captor.capture())` kiểm tra đúng **một lời gọi khớp phương thức đó**. Tuy nhiên, các lời gọi khác không khớp hoặc các phương thức khác trên mock vẫn có thể tồn tại; chọn kiểm tra số lần/phạm vi chính xác khi cần ràng buộc chống duplicate. Việc hệ thống thật tránh xử lý event trùng cần thêm thiết kế idempotency và test phù hợp.

### Thứ tự invocation khác với transaction thành công

Ngay cả khi `ordered.verify(repository)...` rồi `ordered.verify(events)...` đều pass, ta chỉ biết invocation `save` tới mock xảy ra trước invocation `publish` tới mock. Không thể suy ra database đã commit trước khi broker nhận event. Nếu hợp đồng yêu cầu atomicity/độ tin cậy liên hệ hai hệ thống, xem xét transaction/outbox và integration test.

## 17. Bài tập thực hành

**Bài A — capture entity:** Dùng `ArgumentCaptor<OrderEntity>` để lấy đối số của `repository.save(...)`. Với input hai dòng hàng giá 1.500 cent × 2 và 2.500 cent × 1, viết assertion kiểm tra tổng tiền, mã khách, danh sách dòng hàng và trạng thái.

**Bài B — capture DTO:** Thu thập `ReceiptEmail` sau `service.place(...)`. Kiểm tra địa chỉ `buyer@example.test`, order ID và số tiền 5.500 cent. Vì sao verify `send(any(ReceiptEmail.class))` không đủ?

**Bài C — capture event:** Thu thập `OrderPlacedMessage` và kiểm tra event ID, order ID, khách, tổng tiền và dòng hàng. Giải thích vì sao test không khẳng định message đã được broker nhận.

**Bài D — nhất quán xuyên ranh giới:** Sử dụng ba captor để assert entity/order ID bằng event/order ID và email/order ID; tổng tiền của ba payload bằng nhau. Nêu thêm một assertion độc lập từ fixture để tránh trường hợp cả ba cùng sai.

**Bài E — hai event:** Gọi `service.place(...)` hai lần với các ID khác nhau. Dùng `times(2)` và `getAllValues()` để kiểm tra hai event. Nếu hai lần gọi có thể thực hiện bất đồng bộ không bảo đảm thứ tự, bạn sẽ đổi cách assert thế nào?

**Bài F — entity mutable:** Repository mock nhận một entity `MutableOrder`, sau đó test hoặc code đổi trạng thái của object từ `NEW` sang `SAVED`. Captor lấy trạng thái nào khi kiểm tra sau cùng? Làm thế nào lấy giá trị **ngay tại thời điểm save được gọi**?

**Bài G — @Captor generic:** Một adapter có API `publishBatch(List<OrderPlacedMessage>)`. Viết khai báo `@Captor ArgumentCaptor<List<OrderPlacedMessage>>` và kiểm tra một batch có đúng hai event. Vì sao `times(2)` trên `publishBatch` không đồng nghĩa batch có hai phần tử?

**Bài H — lỗi repository:** Khi `repository.save(...)` ném `IllegalStateException`, yêu cầu không có email/event. Bạn nên dùng captor cho phần nào và `verifyNoInteractions(...)` cho phần nào?

**Bài I — choosing a tool:** Với ba tình huống "toàn bộ record mong đợi đã biết", "chỉ cần order ID có tiền tố ORD-", "cần kiểm tra bảy trường liên hệ với nhau", hãy chọn giữa `eq`/literal, `argThat` và `ArgumentCaptor`. Giải thích tiêu chí bảo trì.

**Bài J — phát hiện lỗi mapping:** Service tính tổng đúng trong `OrderSummary` nhưng dùng giá trị khác khi tạo `OrderPlacedMessage`. Test chỉ assert `OrderSummary` có bắt lỗi không? Hãy đề xuất assertion trên captor để bắt lỗi.

### Gợi ý đáp án

| Bài | Điểm cần đạt |
| --- | --- |
| A | `verify(repository).save(captor.capture())`; kiểm tra `5_500L`, `C-42`, status `PLACED`, lines |
| B | Capture DTO và assert recipient/orderId/amount; matcher rộng chỉ kiểm tra loại đối số |
| C | Capture `OrderPlacedMessage`; mock chỉ ghi nhận publish invocation, không chạy broker thật |
| D | So sánh chéo cộng với `assertEquals(5_500L, saved.totalCents())` từ fixture |
| E | `verify(events, times(2)).publish(captor.capture())`, `getAllValues()`; nếu không có thứ tự, so sánh theo orderId/map |
| F | Captor có thể thấy trạng thái **sau mutation**; dùng snapshot immutable trong `doAnswer` tại invocation |
| G | `@Captor ArgumentCaptor<List<OrderPlacedMessage>> batchCaptor`; một batch là một lời gọi với một list |
| H | Capture input đã gửi vào `save` nếu cần; dùng `verifyNoInteractions(events, receipts)` để cấm side effect |
| I | Literal/`eq` cho record cụ thể; `argThat` cho quy tắc ngắn; captor cho nhiều assertion |
| J | Không chắc; phải capture event rồi so sánh `totalCents` với expected và entity/output |

## 18. Checklist trước khi chốt test

- [ ] Tôi đang chạy **service thật**, chỉ mock các ranh giới cần cô lập.
- [ ] Tôi hiểu sự khác nhau giữa DTO, entity và outbound message tại từng ranh giới.
- [ ] Tôi capture **sau Act**, bên trong `verify(mock).method(captor.capture())`.
- [ ] Tôi chỉ gọi `getValue()` sau khi verification phù hợp thành công.
- [ ] Với nhiều lời gọi, tôi sử dụng `times(n)` và `getAllValues()` khi cần.
- [ ] Tôi đã assert các trường nghiệp vụ quan trọng: mã, người nhận, số tiền, trạng thái và ID liên kết.
- [ ] Tôi có ít nhất một expected độc lập từ fixture, không chỉ so sánh các payload với nhau.
- [ ] Tôi không nhầm argument của `save` với giá trị `save` trả về hoặc bản ghi thật trong database.
- [ ] Tôi biết captor lưu reference, không tự tạo snapshot cho mutable entity.
- [ ] Nếu payload có collection mutable, tôi đánh giá rủi ro chia sẻ tham chiếu.
- [ ] Tôi ưu tiên `@Captor` khi cần khai báo generic an toàn, dễ đọc.
- [ ] Tôi dùng `eq` cho literal còn lại nếu cùng invocation đã có `capture()`.
- [ ] Tôi không dùng captor chỉ để lặp lại một assertion có thể diễn đạt ngắn bằng literal/`eq`.
- [ ] Với nhánh bị cấm, tôi dùng verification âm thay vì cố capture một lời gọi không tồn tại.
- [ ] Tôi không coi captor là bằng chứng transaction, email hay event delivery thật.
- [ ] Test có thể tiếp tục pass sau refactor hợp lệ nếu payload ở ranh giới giữ đúng hợp đồng.

### Tài liệu tham khảo

- [Mockito ArgumentCaptor — `capture`, `getValue`, `getAllValues`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentCaptor.html)
- [Mockito `@Captor` — injection và generics](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Captor.html)
- [Mockito API — `verify`, `when` và `doAnswer`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/Mockito.html)
- [Mockito ArgumentMatchers — `eq` và `any`](https://javadoc.io/doc/org.mockito/mockito-core/latest/org.mockito/org/mockito/ArgumentMatchers.html)
- [JUnit Jupiter User Guide — assertion và test lifecycle](https://docs.junit.org/current/user-guide/)

---

**Ghi nhớ:** `ArgumentCaptor` dùng để **quan sát chính xác dữ liệu mà service thật gửi tới các mock ở ranh giới**. Hãy capture entity trong `save`, DTO trong `send` và message trong `publish`; kiểm tra các trường quan trọng và sự nhất quán giữa chúng. Đừng nhầm argument được capture với trạng thái đã commit, đừng quên rủi ro object mutable và đừng dùng captor khi literal/`eq` hoặc `argThat` đã diễn đạt hợp đồng rõ hơn. Một unit test tốt bảo vệ dữ liệu được gửi ra mà vẫn chịu được refactor hợp lệ.
