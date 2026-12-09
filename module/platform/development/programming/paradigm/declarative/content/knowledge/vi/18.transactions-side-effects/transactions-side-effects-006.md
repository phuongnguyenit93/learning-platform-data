# Tách quyết định thuần khỏi thao tác ghi dữ liệu hoặc gọi dịch vụ

## 1. Vì sao cần tách quyết định khỏi tác dụng phụ?

Một nghiệp vụ thường vừa phải trả lời câu hỏi "nên làm gì?" vừa phải thực hiện việc đó. Ví dụ khi nhận một đơn hàng, hệ thống cần quyết định đơn có đủ điều kiện được chấp nhận không, tính số tiền phải thu, xác định kho xuất hàng, rồi ghi dữ liệu, gọi cổng thanh toán và phát sự kiện.

Nếu trộn tất cả vào một method, logic quyết định dễ bị phụ thuộc vào database, network, đồng hồ hệ thống, random generator và trạng thái bên ngoài. Một phép kiểm tra đơn giản có thể cần khởi tạo cả Spring context hoặc mock nhiều dịch vụ. Khi lỗi xảy ra giữa chừng, khó biết quyết định nghiệp vụ đã sai hay một thao tác I/O đã thất bại.

Một thiết kế hữu ích là tách hai phần:

- **Quyết định thuần (pure decision):** nhận dữ liệu đã có và trả kết luận hoặc kế hoạch dưới dạng giá trị. Cùng đầu vào thì cho cùng kết quả; không ghi database, gửi request hay thay đổi trạng thái bên ngoài.
- **Thực thi tác dụng phụ (effect execution):** đọc/ghi dữ liệu, gọi dịch vụ, gửi thông báo, ghi log hoặc điều phối transaction theo quyết định đã tạo.

Phần quyết định có thể được mô tả như một hàm khai báo. Phần thực thi chịu trách nhiệm tương tác với thế giới bên ngoài. Cách tách này giúp kiểm thử quy tắc độc lập, kiểm soát ranh giới giao dịch và xử lý lỗi I/O rõ ràng hơn.

## 2. Phân biệt quyết định, lệnh và tác dụng phụ

Ba khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Decision | Dựa trên dữ kiện, hệ thống kết luận điều gì? | Đơn được chấp nhận; cần yêu cầu xác minh thêm |
| Command | Hệ thống được yêu cầu thực hiện hành động nào? | ReserveInventory, CapturePayment |
| Side effect | Thế giới bên ngoài thay đổi ra sao? | Ghi reservation, trừ tiền, gửi email |

Một decision có thể tạo ra một hoặc nhiều command. Command được xử lý bởi một handler hoặc adapter và có thể tạo side effect.

Ví dụ:

~~~text
Order facts
    |
    v
Pure decision function
    |
    +--> Reject(reason)
    |
    +--> Accept(total, reservation request, events)
                         |
                         v
                  Effect coordinator
                         |
             +-----------+-----------+
             |           |           |
             v           v           v
          Database   Payment API   Event outbox
~~~

Không nên gọi một object là "decision" nếu nó đã trực tiếp ghi database hoặc gọi HTTP. Giá trị quyết định nên mô tả điều cần làm; một thành phần khác mới thực hiện điều đó.

## 3. Functional Core và Imperative Shell

Một mô hình kiến trúc thường dùng là Functional Core, Imperative Shell:

- **Functional Core:** các hàm nghiệp vụ nhận dữ liệu và trả kết quả; hạn chế hoặc loại bỏ I/O và mutation bên ngoài.
- **Imperative Shell:** đọc dữ liệu, lấy thời gian, cấp ID, mở transaction, gọi core, lưu kết quả và điều phối dịch vụ.

~~~text
                IMPERATIVE SHELL
       Read / Clock / ID / Transaction / I/O
                         |
                         v
                 FUNCTIONAL CORE
              Decide / Validate / Calculate
                         |
                         v
                Decision as a value
                         |
                         v
                IMPERATIVE SHELL
       Persist / Publish / Call service / Respond
~~~

Đây không phải yêu cầu biến toàn bộ ứng dụng thành functional programming. Mục tiêu là đặt logic quyết định ở nơi có thể hiểu và kiểm thử bằng dữ liệu, còn I/O được giữ ở các ranh giới có chủ đích.

## 4. Một hàm thuần có đặc điểm gì?

Hàm thuần (pure function) có hai đặc điểm chính:

1. Kết quả chỉ phụ thuộc vào các đối số đầu vào.
2. Gọi hàm không gây tác dụng phụ quan sát được bên ngoài hàm.

Ví dụ:

~~~java
public static Money calculateTax(Money subtotal, TaxRate rate) {
    return subtotal.multiply(rate.value());
}
~~~

Với cùng subtotal và rate, hàm trả cùng kết quả. Nó không đọc database, không gọi API, không lấy thời gian hiện tại và không sửa một object dùng chung.

Ví dụ không thuần:

~~~java
public Money calculateTax(Order order) {
    TaxRate rate = taxClient.fetchRate(order.region());
    auditRepository.save(new AuditRecord("tax-calculated"));
    return order.subtotal().multiply(rate.value());
}
~~~

Hàm thứ hai phụ thuộc network và database. Kết quả có thể thay đổi giữa hai lần gọi; gọi nó còn tạo side effect. Khó kiểm thử nó như một quy tắc tính toán độc lập.

### Pure không có nghĩa là không dùng object

Một hàm vẫn có thể nhận và trả object, collection hoặc record. Điều quan trọng là không sửa dữ liệu đầu vào, không chia sẻ mutable state và không thực hiện I/O ẩn.

~~~java
public static List<Line> eligibleLines(List<Line> lines) {
    return lines.stream()
        .filter(Line::isEligible)
        .toList();
}
~~~

Hàm này tạo kết quả mới và không sửa list đầu vào. Nếu Line là mutable object và filter method có side effect, tính thuần có thể bị phá vỡ; vì vậy cần xét cả hành vi của các phương thức được gọi.

## 5. Biến dữ liệu môi trường thành đầu vào tường minh

Một quy tắc có thể phụ thuộc thời gian, ID, tỷ giá hoặc cấu hình. Để giữ quyết định thuần, hãy đọc những dữ liệu đó ở shell rồi truyền vào core.

Không nên:

~~~java
public static boolean isExpired(Subscription subscription) {
    return subscription.expiresAt().isBefore(Instant.now());
}
~~~

Instant.now() khiến cùng subscription cho kết quả khác nhau theo thời điểm gọi.

Nên:

~~~java
public static boolean isExpired(
        Subscription subscription,
        Instant now) {
    return subscription.expiresAt().isBefore(now);
}
~~~

Shell lấy thời gian:

~~~java
Instant now = clock.instant();
boolean expired = SubscriptionPolicy.isExpired(subscription, now);
~~~

Tương tự, thay vì tự tạo UUID trong hàm quyết định, shell có thể cấp ID và truyền vào. Thay vì tự gọi tỷ giá, shell lấy snapshot tỷ giá rồi truyền dữ liệu đã xác định vào core.

## 6. Model quyết định thành kiểu dữ liệu

Thay vì để hàm quyết định ghi dữ liệu ngay, hãy biểu diễn kết quả bằng một kiểu dữ liệu rõ:

~~~java
public sealed interface OrderDecision
        permits AcceptOrder, RejectOrder {
}

public record AcceptOrder(
        Money total,
        List<DomainEvent> events
) implements OrderDecision {
}

public record RejectOrder(
        String reasonCode
) implements OrderDecision {
}
~~~

Hàm quyết định:

~~~java
public static OrderDecision decide(
        OrderFacts facts,
        PricingPolicy pricingPolicy,
        Instant now) {

    if (facts.items().isEmpty()) {
        return new RejectOrder("ORDER_EMPTY");
    }

    if (facts.customerBlocked()) {
        return new RejectOrder("CUSTOMER_BLOCKED");
    }

    Money total = pricingPolicy.calculate(facts.items());
    if (total.isZeroOrNegative()) {
        return new RejectOrder("INVALID_TOTAL");
    }

    return new AcceptOrder(
        total,
        List.of(new OrderAccepted(facts.orderId(), now))
    );
}
~~~

Decision là dữ liệu. Nó có thể được log, kiểm thử, lưu lại hoặc chuyển cho một coordinator. Hàm không tự ghi OrderAccepted vào event bus; nó chỉ mô tả rằng quyết định chấp nhận tạo ra sự kiện nghiệp vụ đó.

## 7. Domain facts khác với dữ liệu lấy từ database

Core nên nhận một mô hình dữ kiện đủ để ra quyết định, không cần biết dữ liệu đến từ SQL, REST, file hay cache.

Ví dụ:

~~~java
public record OrderFacts(
        String orderId,
        List<OrderLine> items,
        boolean customerBlocked,
        Money creditAvailable,
        Instant requestedAt) {
}
~~~

Shell chịu trách nhiệm lấy dữ liệu:

~~~java
Customer customer = customerRepository.findById(customerId)
    .orElseThrow();
List<OrderLine> lines = orderRepository.findLines(orderId);

OrderFacts facts = new OrderFacts(
    orderId,
    lines,
    customer.isBlocked(),
    customer.creditAvailable(),
    clock.instant()
);
~~~

Core không cần biết customerRepository hoạt động thế nào. Nó chỉ cần facts có kiểu rõ và đủ để quyết định.

Nếu dữ liệu có thể thay đổi đồng thời, shell phải xác định snapshot hoặc version được dùng để quyết định. Không nên lấy facts ở một thời điểm rồi ghi kết quả dựa trên dữ liệu đã lỗi thời mà không có kiểm tra concurrency.

## 8. Ports và Adapters: đặt giao tiếp ở ranh giới

Ports and Adapters (Hexagonal Architecture) là một cách tổ chức để core không phụ thuộc trực tiếp vào công nghệ I/O.

- **Port:** interface mô tả nhu cầu của ứng dụng hoặc khả năng mà ứng dụng cung cấp.
- **Adapter:** triển khai port bằng database, HTTP, message broker, filesystem hoặc dịch vụ khác.

~~~text
              HTTP Controller
                    |
                    v
             Application Service
                    |
          +---------+---------+
          |                   |
          v                   v
     Pure Domain Core      Ports
                              |
                    +---------+---------+
                    |         |         |
                    v         v         v
                 SQL DB   Payment API  Message Broker
                 Adapter   Adapter      Adapter
~~~

Core có thể định nghĩa interface cần thiết hoặc application layer có thể sở hữu port. Điều quan trọng là quy tắc nghiệp vụ không bị khóa vào một implementation cụ thể.

Ví dụ:

~~~java
public interface OrderRepository {
    Optional<OrderSnapshot> find(String orderId);
    void save(Order order);
}

public interface PaymentGateway {
    AuthorizationResult authorize(PaymentRequest request);
}

public interface EventOutbox {
    void append(List<DomainEvent> events);
}
~~~

Adapter JDBC triển khai OrderRepository; adapter HTTP triển khai PaymentGateway; adapter database triển khai EventOutbox. Core hoặc policy thuần không gọi các adapter này.

## 9. Tách domain decision khỏi application orchestration

Hai lớp có trách nhiệm khác nhau:

**Domain policy** trả lời câu hỏi nghiệp vụ dựa trên facts.

**Application service** điều phối luồng: đọc facts, gọi policy, mở transaction, lưu aggregate và ghi outbox.

Ví dụ:

~~~java
public class OrderPolicy {
    public OrderDecision decide(OrderFacts facts, Instant now) {
        if (facts.items().isEmpty()) {
            return new RejectOrder("ORDER_EMPTY");
        }
        return new AcceptOrder(
            calculateTotal(facts.items()),
            List.of(new OrderAccepted(facts.orderId(), now))
        );
    }
}
~~~

Application service:

~~~java
@Service
public class SubmitOrderService {
    private final OrderRepository orders;
    private final OrderPolicy policy;
    private final EventOutbox outbox;
    private final Clock clock;

    public SubmitOrderService(
            OrderRepository orders,
            OrderPolicy policy,
            EventOutbox outbox,
            Clock clock) {
        this.orders = orders;
        this.policy = policy;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public OrderDecision submit(String orderId) {
        OrderSnapshot snapshot = orders.find(orderId).orElseThrow();
        OrderFacts facts = OrderFacts.from(snapshot);
        OrderDecision decision = policy.decide(facts, clock.instant());

        if (decision instanceof AcceptOrder accepted) {
            Order updated = snapshot.accept(accepted.total());
            orders.save(updated);
            outbox.append(accepted.events());
        }

        return decision;
    }
}
~~~

Trong ví dụ, policy thuần có thể được kiểm thử không cần Spring. Application service vẫn có side effect, nhưng các điểm I/O được thể hiện qua port và được bao trong transaction.

Transaction chỉ bảo vệ các resource tham gia transaction manager tương ứng. Việc gọi payment gateway hoặc gửi message trực tiếp trong cùng method không tự trở thành một phần nguyên tử của transaction database.

## 10. Vì sao không gọi dịch vụ ngoài bên trong hàm quyết định?

Giả sử policy tự gọi dịch vụ kiểm tra tín dụng:

~~~java
public Decision decide(Order order) {
    CreditResult credit = creditClient.check(order.customerId());
    if (!credit.approved()) {
        return Decision.reject("CREDIT_DENIED");
    }
    return Decision.accept();
}
~~~

Quyết định lúc này phụ thuộc trạng thái network và credit service. Kiểm thử phải mock HTTP; cùng dữ liệu đơn hàng có thể cho kết quả khác nhau tùy thời điểm và trạng thái dịch vụ.

Tách thành hai bước:

1. Shell gọi credit service, nhận CreditSnapshot.
2. Core nhận OrderFacts và CreditSnapshot, trả decision.

~~~java
CreditSnapshot credit = creditGateway.fetch(customerId);
Decision decision = orderPolicy.decide(orderFacts, credit, now);
~~~

Core có thể kiểm tra logic hạn mức, trạng thái và quy tắc một cách xác định. Shell quyết định cách xử lý timeout, retry hoặc dữ liệu không truy cập được.

Không phải mọi hệ thống đều có thể snapshot đầy đủ trạng thái bên ngoài. Với quyết định cần một cam kết từ dịch vụ, chẳng hạn giữ chỗ hoặc authorize thẻ, đó là một command có side effect và cần workflow riêng, không thể giả vờ là một hàm thuần.

## 11. Phân biệt validation thuần và kiểm tra phụ thuộc hệ thống

Validation có thể chia thành:

- **Structural validation:** dữ liệu có đúng kiểu, trường bắt buộc và miền giá trị không?
- **Domain validation:** tổ hợp dữ liệu có hợp lệ theo quy tắc nghiệp vụ không?
- **External validation:** tài nguyên hoặc điều kiện bên ngoài có tồn tại và đang cho phép không?

Ví dụ:

| Kiểm tra | Có thể thuần? | Lý do |
| --- | --- | --- |
| Quantity lớn hơn 0 | Có | Chỉ cần dữ liệu đầu vào |
| End date sau start date | Có | Quy tắc trên dữ liệu |
| Tổng tiền không vượt hạn mức snapshot | Có | Snapshot được truyền vào |
| Email có tồn tại trong hệ thống identity | Không thuần nếu gọi API | Phụ thuộc dịch vụ ngoài |
| SKU còn hàng ngay lúc reserve | Không thuần nếu phải giữ tồn kho | Cần thao tác đồng bộ/ghi |

Không nên biến một truy vấn tồn tại hoặc kiểm tra quota từ xa thành hàm thuần bằng cách che I/O bên trong một interface. Interface giúp tách phụ thuộc, nhưng không làm một thao tác trở thành pure.

## 12. Quyết định có thể mô tả kế hoạch tác động

Một decision phức tạp có thể trả ra một plan:

~~~java
public record FulfillmentPlan(
        String warehouseId,
        List<ReservationLine> reservations,
        List<DomainEvent> events) {
}
~~~

Hàm thuần:

~~~java
public static FulfillmentPlan planFulfillment(
        OrderFacts order,
        List<WarehouseSnapshot> warehouses) {

    WarehouseSnapshot selected = warehouses.stream()
        .filter(w -> w.canFulfill(order.items()))
        .min(Comparator.comparing(WarehouseSnapshot::distance))
        .orElseThrow(() -> new NoWarehouseAvailable());

    List<ReservationLine> lines = order.items().stream()
        .map(item -> new ReservationLine(item.sku(), item.quantity()))
        .toList();

    return new FulfillmentPlan(
        selected.id(),
        lines,
        List.of(new FulfillmentPlanned(order.orderId(), selected.id()))
    );
}
~~~

Plan không giữ hàng trong kho. Nó chỉ mô tả lựa chọn dựa trên snapshot hiện có. Shell phải gửi command reserve đến inventory service; service có thể từ chối vì tồn kho đã thay đổi kể từ lúc snapshot được đọc.

Đây là khác biệt giữa **decision** và **guarantee**. Một quyết định dựa trên snapshot không thể thay thế một thao tác đồng bộ để chiếm giữ tài nguyên.

## 13. Race condition giữa quyết định và thực thi

Khi core quyết định dựa trên facts, trạng thái bên ngoài có thể đổi trước khi shell thực hiện command:

~~~text
T1: Read inventory = 5
T2: Pure decision says reserve 4
T3: Another order reserves 3
T4: This workflow tries to reserve 4
T5: Inventory service rejects: insufficient stock
~~~

Decision ban đầu không nhất thiết sai; dữ liệu đầu vào đã trở nên cũ. Adapter hoặc dịch vụ sở hữu resource phải kiểm tra lại điều kiện tại thời điểm ghi.

Các kỹ thuật thường dùng:

- Optimistic concurrency/version check.
- Conditional update trong database.
- Atomic reservation API.
- Compare-and-set.
- Re-read và re-decide khi conflict.
- Workflow state machine khi thao tác kéo dài.

Không nên tin một quyết định cũ là bằng chứng rằng side effect chắc chắn thành công.

## 14. Transaction chỉ bao phủ resource được quản lý

Một transaction database có thể làm nhiều thao tác ghi trên cùng resource trở thành nguyên tử:

~~~java
@Transactional
public void approveOrder(Order order) {
    orderRepository.save(order);
    auditRepository.save(AuditRecord.approved(order.id()));
}
~~~

Nếu hai repository tham gia cùng transaction manager và cùng transaction, cả hai ghi có thể commit hoặc rollback cùng nhau.

Nhưng:

~~~java
@Transactional
public void approveOrder(Order order) {
    orderRepository.save(order);
    emailClient.sendApproval(order.customerEmail());
}
~~~

Email gateway không tự tham gia transaction database. Nếu email đã gửi nhưng database rollback, khách hàng nhận email xác nhận cho đơn chưa được commit. Nếu database commit nhưng process chết trước khi gửi email, email không được gửi.

Đây là vấn đề dual write: hai hệ thống độc lập phải thay đổi nhưng không có một transaction nguyên tử chung.

## 15. Transactional Outbox giải quyết dual write như thế nào?

Outbox pattern ghi thay đổi nghiệp vụ và sự kiện cần phát vào cùng một transaction database:

~~~text
Application service
       |
       v
  DB transaction
       |
       +--> Update order
       |
       +--> Insert outbox event
       |
       v
     COMMIT
       |
       v
 Outbox publisher
       |
       v
 Message broker
       |
       v
 Consumer
~~~

Nếu transaction rollback, cả order update và outbox row đều không tồn tại. Nếu commit, outbox event được lưu bền vững và publisher có thể gửi lại sau khi service phục hồi.

Publisher thường đọc các row chưa gửi, publish message rồi đánh dấu đã gửi. Nếu process chết sau khi broker nhận message nhưng trước khi đánh dấu row, publisher có thể gửi lại. Vì vậy consumer cần idempotency hoặc deduplication.

Outbox không tạo exactly-once delivery thần kỳ. Nó giúp bảo đảm event không bị mất giữa commit database và publish; duplicate vẫn có thể xảy ra và phải được xử lý.

## 16. Ví dụ ghi outbox trong cùng transaction

~~~java
@Transactional
public void approve(String orderId) {
    Order order = orderRepository.findById(orderId).orElseThrow();
    OrderDecision decision = policy.decide(OrderFacts.from(order), clock.instant());

    if (decision instanceof RejectOrder rejected) {
        throw new OrderRejectedException(rejected.reasonCode());
    }

    AcceptOrder accepted = (AcceptOrder) decision;
    order.approve(accepted.total());
    orderRepository.save(order);

    for (DomainEvent event : accepted.events()) {
        outboxRepository.insert(OutboxMessage.from(event));
    }
}
~~~

Outbox publisher là một thành phần riêng:

~~~java
public void publishPending() {
    List<OutboxMessage> batch = outboxRepository.claimBatch();

    for (OutboxMessage message : batch) {
        broker.publish(message.type(), message.payload(), message.id());
        outboxRepository.markPublished(message.id());
    }
}
~~~

Đoạn publisher cần chiến lược claim an toàn khi có nhiều worker, lease hoặc lock để tránh xử lý đồng thời ngoài ý muốn. Cách đánh dấu published và transaction quanh từng batch cần được thiết kế theo database và broker cụ thể.

## 17. Idempotency: thực hiện lặp nhưng không nhân đôi kết quả

Trong hệ thống phân tán, request hoặc message có thể được gửi lại do timeout, retry hoặc process restart. Idempotent operation cho cùng một identity không tạo thêm hiệu ứng nghiệp vụ khi được xử lý nhiều lần.

Ví dụ client gửi yêu cầu thanh toán với idempotency key:

~~~http
POST /payments
Idempotency-Key: order-1007-capture-v1
~~~

Payment service lưu key cùng kết quả xử lý. Nếu cùng request được gửi lại với key đó, service trả kết quả đã có thay vì capture thêm lần nữa.

Một key tốt cần:

- Gắn với một ý định nghiệp vụ cụ thể.
- Ổn định qua các lần retry.
- Có phạm vi duy nhất được công bố, ví dụ theo merchant hoặc account.
- Được lưu đủ lâu theo thời gian retry và yêu cầu audit.
- Phát hiện trường hợp cùng key nhưng payload khác.

Không dùng random key mới cho mỗi lần retry. Nếu key đổi, server có thể coi đó là một giao dịch mới.

## 18. Inbox và deduplication ở consumer

Consumer có thể nhận cùng event nhiều lần. Một bảng inbox lưu message ID đã xử lý:

~~~text
Receive message
     |
     v
Begin DB transaction
     |
     v
Check inbox by message ID
     |
     +--> Already processed --> Commit/no-op
     |
     +--> New message
              |
              v
       Apply domain update
              |
              v
       Insert inbox record
              |
              v
            Commit
~~~

Việc ghi inbox record và cập nhật domain state cần nằm trong cùng transaction database. Nếu process chết trước commit, cả hai rollback và message có thể được xử lý lại. Nếu commit thành công, lần giao lại sau được nhận diện là duplicate.

Nếu consumer thực hiện thêm side effect ở dịch vụ ngoài, inbox không làm side effect đó tự động exactly-once. Cần idempotency key cho dịch vụ đích, outbox tiếp theo hoặc saga.

## 19. Retry chỉ an toàn khi hiểu side effect

Retry có ích với lỗi tạm thời như timeout, connection reset hoặc service unavailable. Nhưng retry thao tác không idempotent có thể nhân đôi tác dụng.

Ví dụ:

- Đọc catalog: thường có thể retry an toàn.
- Gửi email: retry có thể gửi email trùng.
- Capture payment: retry có thể trừ tiền lần hai nếu gateway không hỗ trợ idempotency.
- Tạo resource: retry có thể tạo hai resource nếu không có unique request ID.

Phân loại lỗi:

| Loại lỗi | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Permanent | Dữ liệu sai, quyền bị từ chối | Không retry tự động |
| Transient | Timeout, 503, network reset | Retry có giới hạn nếu thao tác an toàn |
| Conflict | Version đã đổi, tài nguyên đã bị cập nhật | Đọc lại và quyết định lại |
| Unknown outcome | Timeout sau khi request có thể đã được xử lý | Tra cứu theo idempotency key trước khi gửi lại |

Unknown outcome đặc biệt nguy hiểm: client không biết server đã thực hiện side effect hay chưa. Hãy truy vấn trạng thái theo request ID hoặc dùng idempotency contract thay vì gửi một command mới với identity mới.

## 20. Không giữ transaction database mở trong lúc chờ network lâu

Một anti-pattern:

~~~java
@Transactional
public void checkout(String orderId) {
    Order order = repository.findById(orderId).orElseThrow();
    paymentGateway.authorize(order.paymentRequest());
    inventoryGateway.reserve(order.items());
    order.markPaid();
    repository.save(order);
}
~~~

Transaction database có thể giữ connection, lock và snapshot trong lúc chờ hai dịch vụ mạng. Nếu một dịch vụ chậm, thời gian transaction kéo dài; contention và timeout tăng.

Hơn nữa, rollback database không thể hoàn tác authorize hoặc reserve đã thành công ở hệ thống ngoài.

Có thể tách thành workflow nhiều bước:

1. Ghi trạng thái PENDING và workflow ID.
2. Commit transaction.
3. Gọi payment/inventory service với idempotency key.
4. Ghi kết quả từng bước trong transaction ngắn.
5. Khi đủ điều kiện, chuyển đơn sang CONFIRMED.
6. Nếu bước sau thất bại, chạy compensation hoặc đưa workflow vào trạng thái cần xử lý.

Đây là một dạng saga hoặc process manager. Nó mô hình hóa tiến trình phân tán thay vì giả định có một transaction ACID bao trùm mọi hệ thống.

## 21. Saga và compensation

Saga chia một quy trình dài thành các local transaction. Mỗi bước có thể có một hành động bù (compensation) để xử lý khi bước sau thất bại.

~~~text
Create order
    |
    v
Reserve inventory
    |
    v
Authorize payment
    |
    v
Confirm order

Nếu authorize thất bại:
Release inventory
Mark order as rejected
~~~

Compensation không phải rollback vật lý như database transaction. Nó là một hành động nghiệp vụ mới nhằm đưa hệ thống về trạng thái chấp nhận được.

Ví dụ refund payment không xóa lịch sử charge; nó tạo một giao dịch hoàn tiền. Release reservation không làm như thể reservation chưa từng tồn tại; nó ghi nhận việc giải phóng.

Mỗi bước saga cần:

- Trạng thái bền vững và workflow ID.
- Idempotency cho command.
- Retry policy và timeout.
- Compensation được xác định trước.
- Quy tắc xử lý khi compensation cũng thất bại.
- Observability để operator biết workflow đang ở bước nào.

## 22. Phân biệt Domain Event và Integration Event

Decision có thể tạo domain event:

~~~java
public record OrderApproved(
    String orderId,
    Instant approvedAt) implements DomainEvent {
}
~~~

Domain event mô tả điều đã xảy ra trong domain. Integration event là thông điệp công bố ra bên ngoài, có thể có schema, version, routing và dữ liệu phù hợp với consumer.

Không phải mọi domain event đều cần phát ra broker. Application layer có thể chuyển domain event thành integration event và ghi vào outbox.

Ví dụ:

~~~text
Pure decision
    |
    v
OrderApproved (domain event)
    |
    v
Application mapping
    |
    v
OrderApprovedV1 (integration event)
    |
    v
Transactional outbox
    |
    v
Message broker
~~~

Tách hai loại event giúp domain model không bị ràng buộc trực tiếp vào schema message hoặc công nghệ broker.

## 23. Command và Query Separation

Command thay đổi trạng thái; query đọc dữ liệu mà không tạo thay đổi nghiệp vụ. Tách hai đường giúp kiểm soát tác dụng phụ:

| Thành phần | Trách nhiệm |
| --- | --- |
| Query service | Đọc dữ liệu và trả projection |
| Decision/policy | Đánh giá facts và trả kết luận |
| Command handler | Điều phối yêu cầu thay đổi trạng thái |
| Repository | Lưu hoặc đọc aggregate |
| External adapter | Gọi dịch vụ ngoài |

Command không nên trả một projection tùy tiện như thể thao tác đã hoàn tất nếu side effect vẫn đang chạy. Với workflow bất đồng bộ, response có thể trả workflow ID và trạng thái PENDING.

CQRS là một kiến trúc rộng hơn, có thể tách read model và write model. Không cần áp dụng CQRS đầy đủ chỉ để tách quyết định thuần khỏi I/O.

## 24. Errors as data: quyết định từ chối không nhất thiết là exception

Một quyết định nghiệp vụ có thể từ chối bình thường:

~~~java
public sealed interface ApprovalDecision
        permits Approved, Rejected {
}

public record Approved(Money amount)
        implements ApprovalDecision {
}

public record Rejected(String code, String message)
        implements ApprovalDecision {
}
~~~

Rejected là kết quả hợp lệ của policy. Nó không nhất thiết là lỗi hệ thống.

Ngược lại, lỗi database timeout hoặc lỗi lập trình có thể được biểu diễn bằng exception hoặc error result ở application boundary. Cần phân biệt:

- Business rejection: nghiệp vụ quyết định không chấp nhận.
- Validation failure: dữ liệu không thỏa hợp đồng.
- Conflict: snapshot không còn đúng.
- Infrastructure failure: không thể đọc/ghi hoặc gọi dịch vụ.
- Unexpected failure: lỗi không dự kiến cần điều tra.

Nếu dùng exception cho mọi business rejection, luồng bình thường trở nên khó đọc. Nếu biến mọi infrastructure failure thành một decision thông thường, hệ thống có thể che giấu lỗi cần retry hoặc cảnh báo.

## 25. Audit log là side effect riêng

Audit trail có thể là yêu cầu pháp lý hoặc vận hành. Không nên để pure decision tự ghi audit vào database.

Thay vào đó, decision hoặc application workflow có thể tạo audit intent:

~~~java
public record AuditIntent(
    String actorId,
    String action,
    String resourceId,
    Instant occurredAt) {
}
~~~

Shell ghi audit trong transaction phù hợp hoặc ghi qua outbox. Cần phân biệt:

- Domain event: sự kiện có ý nghĩa nghiệp vụ.
- Audit record: ai đã làm gì, vào lúc nào, theo context nào.
- Application log: thông tin kỹ thuật để debug.

Không đưa secret hoặc dữ liệu nhạy cảm không cần thiết vào audit/log. Nếu audit phải commit cùng thay đổi nghiệp vụ, lưu nó trong cùng transaction database hoặc qua outbox.

## 26. Kiểm thử pure decision rất đơn giản

Hàm thuần có thể kiểm thử bằng unit test không cần Spring, database hoặc mock server:

~~~java
@Test
void rejectsOrderWhenCustomerIsBlocked() {
    OrderFacts facts = new OrderFacts(
        "O-100",
        List.of(new OrderLine("SKU-1", 2)),
        true,
        Money.of(1000),
        Instant.parse("2026-01-01T00:00:00Z")
    );

    OrderDecision decision = policy.decide(facts, fixedNow);

    assertEquals(
        new RejectOrder("CUSTOMER_BLOCKED"),
        decision
    );
}
~~~

Test tập trung vào quy tắc và output. Không cần mock repository vì policy không biết repository tồn tại.

Các ca nên bao gồm:

- Biên min/max.
- Dữ liệu rỗng hoặc thiếu.
- Trạng thái hợp lệ và không hợp lệ.
- Nhiều quy tắc cùng lúc.
- Thứ tự ưu tiên khi có nhiều lý do từ chối.
- Ngày giờ ở biên timezone hoặc thời hạn.
- Giá trị tiền và rounding.

## 27. Property-based testing cho quy tắc thuần

Vì decision function không I/O, có thể sinh nhiều đầu vào để kiểm tra invariant:

- Tổng số lượng sau phân bổ không vượt số lượng yêu cầu.
- Tổng tiền không âm.
- Nếu khách hàng bị khóa thì không thể nhận kết quả Approved.
- Nếu hạn mức nhỏ hơn số tiền yêu cầu thì không được chấp nhận.
- Cùng facts và policy luôn tạo cùng decision.

Ví dụ thuộc tính:

~~~text
For all valid order facts:
  customerBlocked = true
  => decision = Reject(CUSTOMER_BLOCKED)
~~~

Property-based testing giúp kiểm tra không gian đầu vào rộng hơn một số ví dụ thủ công. Cần tạo generator dữ liệu hợp lệ và dữ liệu biên phù hợp domain.

## 28. Kiểm thử shell và adapter riêng

Pure core dễ test, nhưng application shell và adapter vẫn cần kiểm thử:

| Tầng | Loại test | Điều cần xác minh |
| --- | --- | --- |
| Pure policy | Unit/property test | Decision đúng với facts |
| Application service | Unit hoặc integration test | Đọc đúng dữ liệu, gọi policy, điều phối đúng command |
| Repository adapter | Integration test | Mapping, transaction và concurrency |
| HTTP/message adapter | Contract/integration test | Schema, timeout, auth và error mapping |
| Outbox publisher | Integration test | Publish, retry, claim và duplicate |
| Consumer | Integration test | Inbox deduplication và idempotency |

Mock có thể hữu ích ở application layer để xác minh orchestration. Nhưng không nên chỉ verify thứ tự gọi mock rồi kết luận transaction hoặc broker semantics đã đúng; các hành vi đó cần integration test với resource thật hoặc test container phù hợp.

## 29. Kiểm thử lỗi giữa các bước

Workflow có nhiều side effect cần test các điểm hỏng:

1. Database commit thất bại.
2. Outbox insert thất bại.
3. Publisher gửi message thành công nhưng chết trước khi đánh dấu.
4. Consumer nhận message hai lần.
5. Payment service timeout sau khi đã authorize.
6. Inventory reserve thành công nhưng bước payment thất bại.
7. Compensation thất bại.
8. Process restart khi workflow đang PENDING.

Mỗi ca cần xác định trạng thái bền vững sau lỗi, hành động retry tiếp theo và cách tránh side effect trùng.

Đây là kiểm thử quy trình, không thể thay bằng một unit test cho pure decision.

## 30. Dependency injection giúp đặt ranh giới, không làm I/O trở thành pure

Constructor injection làm phụ thuộc rõ:

~~~java
public class CheckoutService {
    private final OrderRepository orders;
    private final PaymentGateway payments;
    private final Clock clock;
    private final CheckoutPolicy policy;

    public CheckoutService(
            OrderRepository orders,
            PaymentGateway payments,
            Clock clock,
            CheckoutPolicy policy) {
        this.orders = orders;
        this.payments = payments;
        this.clock = clock;
        this.policy = policy;
    }
}
~~~

Dependency injection giúp thay adapter, cấu hình và kiểm thử. Nhưng một method gọi payments.authorize vẫn là method có side effect dù PaymentGateway là interface.

Đừng đánh đồng "không dùng new" với "pure". Pure là thuộc tính hành vi; dependency injection là kỹ thuật tổ chức phụ thuộc.

## 31. Đưa clock, ID generator và randomness vào shell

Các nguồn không xác định nên được cô lập:

~~~java
public interface IdGenerator {
    String nextId();
}
~~~

Shell:

~~~java
String orderId = idGenerator.nextId();
Instant requestedAt = clock.instant();
OrderCommand command = new OrderCommand(orderId, requestedAt, request);
~~~

Core:

~~~java
public static OrderDecision decide(OrderCommand command, Policy policy) {
    // Deterministic decision from explicit values.
}
~~~

Test có thể dùng Clock.fixed và ID generator giả định trước. Production dùng clock và UUID generator thật. Điều đó giữ logic quyết định ổn định và làm test không phụ thuộc thời gian chạy.

Nếu randomness là một phần của thuật toán nghiệp vụ, truyền seed hoặc kết quả random vào như dữ liệu. Nếu random chỉ tạo identity kỹ thuật, tạo nó ở shell.

## 32. Side effect có thể được biểu diễn thành Effect Plan

Một cách khác là core trả về kế hoạch các hiệu ứng:

~~~java
public record CheckoutPlan(
    OrderUpdate orderUpdate,
    PaymentCommand paymentCommand,
    List<DomainEvent> events) {
}
~~~

Core:

~~~java
public static CheckoutPlan planCheckout(
        OrderFacts facts,
        PricingPolicy pricing,
        Instant now) {

    Money total = pricing.calculate(facts.items());

    return new CheckoutPlan(
        new OrderUpdate(facts.orderId(), "PENDING_PAYMENT", total),
        new PaymentCommand(facts.orderId(), total),
        List.of(new CheckoutStarted(facts.orderId(), now))
    );
}
~~~

Plan không tự gọi PaymentGateway. Application service đọc plan và thực hiện theo workflow đã định.

Điều này hữu ích khi muốn xem trước tác động, audit quyết định, mô phỏng hoặc cần approval trước khi thực hiện. Tuy nhiên, plan có thể hết hiệu lực khi trạng thái bên ngoài thay đổi; adapter vẫn phải xác minh điều kiện và xử lý conflict.

## 33. Preview và dry-run

Khi decision tách khỏi I/O, hệ thống có thể cung cấp chế độ preview:

- Hiển thị số tiền dự kiến.
- Liệt kê tài nguyên sẽ được tạo hoặc cập nhật.
- Cho biết policy nào cho phép hoặc từ chối.
- So sánh trạng thái hiện tại với trạng thái dự kiến.
- Yêu cầu phê duyệt trước khi thực thi.

Dry-run không được thực hiện side effect thật. Nhưng nó cũng không bảo đảm lệnh sau đó sẽ thành công vì dữ liệu có thể đổi giữa preview và apply.

Một preview nên ghi rõ snapshot/version được dùng, thời điểm tạo và thời hạn hợp lệ nếu có. Khi thực thi, shell có thể kiểm tra version; nếu khác, đọc lại và tạo plan mới.

## 34. Khi nào quyết định thuần chưa đủ?

Không phải mọi quy trình đều có thể chuyển thành một phép tính thuần duy nhất:

- Cần reserve tài nguyên để tránh tranh chấp.
- Cần xác minh credential trực tiếp với identity provider.
- Cần thanh toán qua cổng bên ngoài.
- Cần thực hiện workflow nhiều bước với trạng thái trung gian.
- Cần phản ứng theo event đến bất đồng bộ.

Trong các trường hợp này, hãy tách **quyết định cục bộ** khỏi **command có side effect** và mô hình hóa workflow rõ ràng. Không cố biến thao tác có cam kết bên ngoài thành một hàm pure giả tạo.

Ví dụ quyết định có thể nói "cần authorize 500.000 VND". Payment gateway mới xác nhận authorization có thành công không. Sau kết quả đó, core hoặc state machine quyết định bước tiếp theo.

## 35. Những anti-pattern thường gặp

| Anti-pattern | Vấn đề | Hướng sửa |
| --- | --- | --- |
| Policy tự gọi repository | Quyết định phụ thuộc I/O | Truyền facts vào policy |
| Hàm tính toán gọi Instant.now | Kết quả phụ thuộc thời điểm ẩn | Truyền Instant vào |
| Hàm quyết định tự tạo UUID | Khó tái lập test | Cấp ID ở shell |
| Domain rule gửi email | Side effect bị trộn vào policy | Trả event/command rồi xử lý riêng |
| Gọi payment trong DB transaction dài | Lock lâu và rollback không hoàn tác payment | Tách workflow/saga |
| Retry command không idempotent | Tạo side effect trùng | Idempotency key và dedup |
| Dựa vào snapshot để khẳng định reserve thành công | Race condition | Atomic reserve hoặc version check |
| Mock mọi adapter rồi bỏ integration test | Không kiểm tra semantics thật | Test transaction, outbox và contract riêng |
| Dùng exception cho mọi business rejection | Luồng bình thường khó hiểu | Model rejection thành data |
| Coi interface là pure | Che giấu I/O và thời gian | Đánh giá theo hành vi thực tế |

## 36. Quy trình refactor từ method trộn lẫn sang hai phần

Với một method hiện đang đọc, tính toán và ghi dữ liệu cùng lúc:

1. Liệt kê các dữ liệu method đọc từ repository, clock, config và dịch vụ ngoài.
2. Xác định phần nào là facts cần cho quyết định.
3. Viết một hàm policy nhận facts và trả decision.
4. Đưa thời gian, ID và randomness thành input tường minh.
5. Giữ repository và client trong application service hoặc adapter.
6. Chuyển side effect thành command, repository write hoặc event.
7. Chọn transaction boundary phù hợp với các resource thực sự tham gia.
8. Nếu cần publish message, cân nhắc outbox.
9. Nếu retry, xác định idempotency và unknown outcome.
10. Viết unit test cho policy và integration test cho workflow.
11. Chạy song song hành vi cũ/mới trong test hoặc shadow mode nếu rủi ro cao.
12. Xóa logic trùng sau khi xác minh kết quả tương đương.

Không cần refactor toàn bộ hệ thống một lần. Bắt đầu từ một quyết định có quy tắc rõ và ít phụ thuộc bên ngoài.

## 37. Ví dụ end-to-end: chấp nhận đơn và xử lý thanh toán

### Dữ kiện đầu vào

~~~java
public record CheckoutFacts(
    String orderId,
    String customerId,
    List<OrderLine> lines,
    boolean customerBlocked,
    Money creditLimit,
    Money outstandingBalance,
    Instant requestedAt) {
}
~~~

### Quyết định thuần

~~~java
public sealed interface CheckoutDecision
        permits CheckoutRejected, CheckoutAccepted {
}

public record CheckoutRejected(String code)
        implements CheckoutDecision {
}

public record CheckoutAccepted(
        Money amount,
        String idempotencyKey,
        List<DomainEvent> events)
        implements CheckoutDecision {
}

public final class CheckoutPolicy {
    public CheckoutDecision decide(CheckoutFacts facts) {
        if (facts.customerBlocked()) {
            return new CheckoutRejected("CUSTOMER_BLOCKED");
        }

        if (facts.lines().isEmpty()) {
            return new CheckoutRejected("ORDER_EMPTY");
        }

        Money amount = facts.lines().stream()
            .map(line -> line.unitPrice().multiply(line.quantity()))
            .reduce(Money.zero(), Money::add);

        Money available = facts.creditLimit()
            .subtract(facts.outstandingBalance());

        if (amount.compareTo(available) > 0) {
            return new CheckoutRejected("CREDIT_LIMIT_EXCEEDED");
        }

        return new CheckoutAccepted(
            amount,
            facts.orderId() + "-capture-v1",
            List.of(new CheckoutRequested(
                facts.orderId(),
                facts.requestedAt()
            ))
        );
    }
}
~~~

### Application workflow

~~~java
@Service
public class CheckoutApplicationService {
    private final CheckoutFactsReader factsReader;
    private final CheckoutPolicy policy;
    private final OrderRepository orders;
    private final EventOutbox outbox;
    private final Clock clock;

    public CheckoutApplicationService(
            CheckoutFactsReader factsReader,
            CheckoutPolicy policy,
            OrderRepository orders,
            EventOutbox outbox,
            Clock clock) {
        this.factsReader = factsReader;
        this.policy = policy;
        this.orders = orders;
        this.outbox = outbox;
        this.clock = clock;
    }

    @Transactional
    public CheckoutDecision requestCheckout(String orderId) {
        CheckoutFacts facts = factsReader.read(orderId, clock.instant());
        CheckoutDecision decision = policy.decide(facts);

        if (decision instanceof CheckoutAccepted accepted) {
            orders.markPendingPayment(orderId, accepted.amount());
            outbox.append(accepted.events());
        }

        return decision;
    }
}
~~~

### Payment worker

Một worker đọc event từ outbox/broker rồi gọi payment gateway với idempotency key đã tạo. Sau khi nhận kết quả, worker cập nhật trạng thái payment trong transaction riêng và phát event tiếp theo qua outbox.

~~~text
Checkout decision
       |
       v
DB: PENDING_PAYMENT + Outbox event
       |
       v
Payment worker
       |
       v
Authorize/Capture with idempotency key
       |
       +--> Success --> DB: PAID + Outbox: PaymentCaptured
       |
       +--> Declined --> DB: PAYMENT_FAILED + Outbox: PaymentDeclined
       |
       +--> Unknown outcome --> Query gateway by idempotency key
~~~

Ví dụ cho thấy core quyết định có đủ điều kiện bắt đầu checkout hay không. Payment gateway mới quyết định thao tác authorize/capture có thành công ở thời điểm thực hiện. Kết quả đó tiếp tục làm đầu vào cho bước quyết định tiếp theo.

Trong hệ thống thực tế, cần phân biệt authorize và capture, chính sách hoàn tiền, thời hạn idempotency key, retry, reconciliation và trạng thái đơn hàng. Không nên coi một lệnh thanh toán bên ngoài là thao tác database có thể rollback.

## 38. Checklist review ranh giới quyết định và side effect

Khi review một service, hãy hỏi:

- Quy tắc nghiệp vụ có thể được gọi bằng dữ liệu mà không cần Spring hoặc database không?
- Hàm quyết định có đọc clock, random, environment hoặc network ẩn không?
- Có mutation trên shared state hoặc object đầu vào không?
- Kết quả quyết định có được biểu diễn bằng kiểu dữ liệu rõ không?
- Command và event có được phân biệt với decision không?
- Application service có điều phối I/O ở một nơi dễ quan sát không?
- Transaction có chỉ bao resource thật sự tham gia không?
- Side effect ngoài transaction có xử lý dual write không?
- Retry có idempotency và cách xử lý unknown outcome không?
- Workflow dài có trạng thái bền vững và compensation không?
- Có test thuần cho policy và integration test cho adapter không?
- Log/audit có tách khỏi logic quyết định và bảo vệ dữ liệu nhạy cảm không?

## Kết luận

Tách quyết định thuần khỏi thao tác ghi dữ liệu hoặc gọi dịch vụ giúp biến quy tắc nghiệp vụ thành phép tính trên dữ kiện có thể kiểm tra, trong khi application shell quản lý I/O, transaction và vòng đời workflow. Decision có thể trả kết luận, command hoặc effect plan dưới dạng dữ liệu; adapter thực hiện các tác động đó ở ranh giới được kiểm soát.

Tách lớp không làm side effect biến mất và cũng không khiến nhiều hệ thống trở thành một transaction duy nhất. Khi có database và dịch vụ ngoài, cần xử lý dual write bằng outbox, duplicate bằng idempotency/inbox, quy trình nhiều bước bằng saga và trạng thái trung gian. Một core thuần kết hợp với shell có trách nhiệm rõ giúp quyết định dễ kiểm thử, side effect dễ quan sát và toàn bộ quy trình dễ phục hồi khi lỗi xảy ra.
