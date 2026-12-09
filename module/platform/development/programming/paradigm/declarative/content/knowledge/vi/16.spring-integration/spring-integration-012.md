# Tách quy tắc nghiệp vụ khỏi các cơ chế tích hợp do framework quản lý

Spring cung cấp nhiều cơ chế giúp ứng dụng kết nối với môi trường: dependency injection, HTTP routing, persistence, transaction, security, cache, messaging, scheduling và observability. Các cơ chế này giải quyết những vấn đề kỹ thuật quan trọng, nhưng chúng không nên quyết định bản thân quy tắc nghiệp vụ.

Ví dụ, quy tắc “đơn hàng chỉ được xác nhận khi có ít nhất một dòng hàng và tổng tiền lớn hơn 0” thuộc miền bán hàng. Việc nhận HTTP request, mở transaction, đọc dữ liệu từ database, kiểm tra token, ghi log hoặc gửi message là các cơ chế tích hợp. Nếu trộn tất cả vào một controller hoặc một class phụ thuộc sâu vào Spring, quy tắc nghiệp vụ sẽ khó kiểm thử, khó tái sử dụng và khó hiểu khi thay đổi framework.

Cách tổ chức phù hợp với tư duy khai báo là mô tả quy tắc và use case trong phần lõi của ứng dụng, rồi để Spring quản lý việc kết nối các thành phần ở ranh giới. **Domain quyết định điều gì là hợp lệ; application điều phối use case; infrastructure thực hiện việc giao tiếp với hệ thống bên ngoài.**

Tách biệt không có nghĩa cấm mọi annotation Spring trong toàn bộ mã nguồn. Mục tiêu là giữ những quy tắc có ý nghĩa nghiệp vụ độc lập với HTTP, database, broker và framework; đồng thời đặt các quyết định kỹ thuật ở lớp chịu trách nhiệm cho chúng.

## 1. Vì sao cần tách quy tắc nghiệp vụ khỏi tích hợp?

Một ứng dụng Spring thường có thể bắt đầu bằng một service:

~~~java
@Service
public class OrderService {
    private final OrderRepository repository;
    private final PaymentGateway paymentGateway;

    public OrderService(
            OrderRepository repository,
            PaymentGateway paymentGateway) {
        this.repository = repository;
        this.paymentGateway = paymentGateway;
    }

    @Transactional
    public void placeOrder(OrderRequest request) {
        if (request.items() == null || request.items().isEmpty()) {
            throw new IllegalArgumentException("Order is empty");
        }

        // Load data, calculate price, check policy,
        // call payment provider, save order and send notification.
    }
}
~~~

Cách viết này tiện ở giai đoạn đầu. Nhưng khi class lớn dần, nó có thể đồng thời:

- Nhận dữ liệu từ HTTP DTO.
- Kiểm tra cấu trúc request.
- Áp dụng quy tắc giá và chiết khấu.
- Kiểm tra trạng thái đơn hàng.
- Gọi repository và payment provider.
- Quản lý transaction.
- Gửi event hoặc notification.
- Chuyển lỗi kỹ thuật thành lỗi API.

Các trách nhiệm đó thay đổi vì những lý do khác nhau. Chính sách chiết khấu có thể đổi mà không cần đổi API. Database có thể chuyển từ JPA sang một kho dữ liệu khác mà không cần viết lại quy tắc đặt hàng. Giao thức thanh toán có thể đổi mà không cần sửa logic xác định đơn hàng có hợp lệ hay không.

Khi các trách nhiệm bị trộn, một thay đổi ở lớp tích hợp dễ lan vào phần nghiệp vụ. Test nghiệp vụ cũng cần dựng Spring context, database hoặc mock quá nhiều dịch vụ dù chỉ muốn kiểm tra một điều kiện đơn giản.

### 1.1. Phân loại quyết định

| Quyết định | Thuộc lớp nào? | Ví dụ |
|---|---|---|
| Đơn hàng phải có ít nhất một dòng | Domain | Invariant của Order |
| Khách được giảm 10% khi đủ điều kiện | Domain/policy | PricingPolicy |
| Use case cần lưu đơn và phát sự kiện | Application | PlaceOrder |
| URL POST /orders ánh xạ vào use case | Inbound adapter | Spring MVC controller |
| Lưu Order vào bảng nào | Outbound adapter | JPA repository adapter |
| Mở transaction cho thao tác lưu | Integration boundary | Spring transaction infrastructure |
| Đọc bearer token | Security adapter | Spring Security |
| Gửi event qua Kafka | Messaging adapter | Kafka producer |
| Cache truy vấn danh sách | Infrastructure/query adapter | Spring Cache |

Một quyết định có thể cần phối hợp nhiều lớp. Ví dụ, quyền “người dùng chỉ được hủy đơn của chính mình” có ý nghĩa nghiệp vụ, trong khi xác thực JWT và lấy principal là cơ chế tích hợp. Use case có thể nhận user ID đã được xác thực và gọi policy nghiệp vụ để kiểm tra quyền trên đơn.

### 1.2. Tách biệt giúp thay đổi có phạm vi rõ

Nếu quy tắc nằm trong domain:

- Có thể kiểm thử bằng Java thông thường.
- Có thể dùng lại từ HTTP, batch, message consumer hoặc CLI.
- Không cần dựng Spring context để kiểm tra invariant.
- Có thể thay database hoặc transport mà không viết lại quy tắc.
- Có thể review thay đổi nghiệp vụ mà ít bị nhiễu bởi cấu hình framework.

Nếu tích hợp nằm ở adapter:

- Có thể thay HTTP bằng messaging.
- Có thể thay JPA bằng JDBC hoặc API ngoài.
- Có thể đổi broker mà không đổi domain event.
- Có thể cấu hình retry, timeout và transaction theo công nghệ cụ thể.

## 2. Phân lớp: Domain, Application và Infrastructure

Một cách tổ chức phổ biến là chia ứng dụng thành ba vùng trách nhiệm.

~~~text
        HTTP / REST / Messaging / Batch
                     |
                     v
            Inbound adapters
                     |
                     v
              Application
             use cases / ports
                     |
                     v
                 Domain
          entities / value objects
             policies / rules
                     |
             outbound ports
                     |
                     v
           Infrastructure adapters
          JPA / HTTP client / Kafka
          filesystem / cache / clock
~~~

Mũi tên biểu diễn luồng gọi ở runtime ở mức khái quát. Quy tắc phụ thuộc trong source code nên hướng vào phần lõi: domain và application không cần import class của Spring MVC, JPA provider, Kafka client hoặc HTTP SDK.

### 2.1. Domain: quy tắc và mô hình nghiệp vụ

Domain chứa các khái niệm và quy tắc có ý nghĩa đối với nghiệp vụ:

- Entity và aggregate.
- Value object.
- Domain service hoặc policy.
- Domain event.
- Invariant và trạng thái hợp lệ.
- Các phép tính và quyết định nghiệp vụ.

Domain không cần biết dữ liệu đến từ HTTP hay Kafka. Nó cũng không cần biết đơn hàng được lưu bằng JPA hay document database.

Ví dụ:

~~~java
public final class Order {
    private final OrderId id;
    private final List<OrderLine> lines;
    private final Money total;
    private OrderStatus status;

    private Order(
            OrderId id,
            List<OrderLine> lines,
            Money total) {
        if (lines.isEmpty()) {
            throw new DomainRuleViolation(
                "Đơn hàng phải có ít nhất một dòng hàng"
            );
        }

        if (!total.isPositive()) {
            throw new DomainRuleViolation(
                "Tổng đơn hàng phải lớn hơn 0"
            );
        }

        this.id = id;
        this.lines = List.copyOf(lines);
        this.total = total;
        this.status = OrderStatus.DRAFT;
    }

    public static Order create(
            OrderId id,
            List<OrderLine> lines,
            Money total) {
        return new Order(id, lines, total);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new DomainRuleViolation(
                "Chỉ đơn nháp mới được xác nhận"
            );
        }

        status = OrderStatus.CONFIRMED;
    }
}
~~~

Ví dụ giả định Money, OrderId, OrderLine, OrderStatus và DomainRuleViolation là các kiểu miền đã được định nghĩa. Điểm quan trọng là constructor và confirm bảo vệ invariant mà không cần Spring.

### 2.2. Application: điều phối use case

Application layer mô tả một hành động người dùng hoặc hệ thống muốn thực hiện:

- Đặt hàng.
- Hủy đơn.
- Phê duyệt yêu cầu.
- Tạo báo cáo.
- Đồng bộ danh mục.
- Xử lý một message nghiệp vụ.

Use case điều phối domain object và các port. Nó không nên chứa chi tiết về HTTP request, SQL, Kafka record hay cấu trúc response.

~~~java
public record PlaceOrderCommand(
    String customerId,
    List<RequestedLine> lines
) {
}
~~~

~~~java
public interface OrderRepository {
    void save(Order order);
}

public interface OrderIdGenerator {
    OrderId nextId();
}

public interface OrderEventOutbox {
    void append(OrderPlaced event);
}
~~~

Các interface trên là port: chúng mô tả khả năng application cần từ môi trường. Application không cần biết implementation dùng Spring Data JPA hay một adapter khác.

### 2.3. Infrastructure: chi tiết công nghệ

Infrastructure chứa adapter thực hiện các port hoặc tiếp nhận đầu vào:

- Spring MVC controller.
- JPA entity và Spring Data repository.
- HTTP client tới dịch vụ ngoài.
- Kafka listener và producer.
- Cache implementation.
- Clock, file storage và email provider.
- Transaction manager và cấu hình Spring.

Các adapter chuyển đổi giữa mô hình bên ngoài và mô hình application/domain.

## 3. Dependency Inversion: phần lõi không phụ thuộc chi tiết

Dependency Inversion Principle yêu cầu module cấp cao không phụ thuộc trực tiếp vào module cấp thấp; cả hai phụ thuộc vào abstraction phù hợp.

Trong ứng dụng Spring:

- Use case cần lưu đơn hàng.
- Application định nghĩa OrderRepository port.
- Adapter JPA triển khai port đó.
- Spring inject implementation khi khởi tạo ứng dụng.

~~~text
Application use case
        |
        | depends on
        v
OrderRepository (port)
        ^
        | implements
        |
JpaOrderRepositoryAdapter
        |
        v
Spring Data JPA / Database
~~~

Ví dụ:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Adapter:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {

    private final SpringDataOrderRepository jpaRepository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository jpaRepository,
            OrderMapper mapper) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(mapper.toEntity(order));
    }
}
~~~

Application chỉ biết OrderRepository. Adapter biết Spring Data JPA và cách chuyển đổi persistence model.

### 3.1. Port là hợp đồng theo nhu cầu của application

Port nên mô tả ngôn ngữ của phần lõi, không sao chép API của thư viện ngoài.

Ví dụ, một port có thể là:

~~~java
public interface PaymentAuthorization {
    AuthorizationResult authorize(
        CustomerId customer,
        Money amount,
        PaymentReference reference
    );
}
~~~

Nó diễn tả nhu cầu nghiệp vụ/application. Adapter có thể gọi REST API, SDK của ngân hàng hoặc một dịch vụ nội bộ.

Tránh để port trả về ResponseEntity, JpaRepository, KafkaTemplate hoặc kiểu response của nhà cung cấp. Nếu application phụ thuộc trực tiếp các kiểu đó, abstraction không còn che được chi tiết tích hợp.

### 3.2. Không cần tạo interface cho mọi class

Dependency inversion không đồng nghĩa mỗi class phải có một interface riêng. Port hữu ích khi nó xác định ranh giới với bên ngoài, một capability cần thay thế hoặc một dependency cần kiểm soát trong test.

Một hàm tính toán thuần như calculateDiscount có thể chỉ cần một class hoặc function Java. Tạo interface cho mọi helper sẽ làm cấu trúc phức tạp mà không tạo thêm giá trị.

## 4. Ví dụ xuyên suốt: đặt hàng

Giả sử use case đặt hàng có các yêu cầu:

1. Khách hàng phải tồn tại và đang được phép mua.
2. Đơn hàng phải có ít nhất một dòng.
3. Số lượng mỗi dòng phải dương.
4. Giá và chiết khấu được tính theo chính sách hiện hành.
5. Đơn hàng được tạo ở trạng thái DRAFT.
6. Khi lưu thành công, hệ thống ghi nhận sự kiện OrderPlaced.
7. Một worker riêng phát sự kiện ra broker để các hệ thống khác xử lý.

Ta có thể chia thành các phần:

| Phần | Trách nhiệm |
|---|---|
| Domain | Order, OrderLine, Money, PricingPolicy, invariant |
| Application | PlaceOrder use case, command, ports |
| Inbound adapter | REST controller hoặc message handler |
| Outbound adapter | JPA repository, outbox writer |
| Framework infrastructure | Spring DI, transaction, validation, Kafka publisher |

### 4.1. Quy tắc giá nằm trong domain

~~~java
public final class PricingPolicy {
    public Money calculateTotal(
            List<OrderLine> lines,
            CustomerTier tier) {

        if (lines.isEmpty()) {
            throw new DomainRuleViolation(
                "Không thể tính giá cho đơn hàng rỗng"
            );
        }

        Money subtotal = lines.stream()
            .map(OrderLine::lineTotal)
            .reduce(Money.zero(), Money::add);

        Money discount = switch (tier) {
            case STANDARD -> Money.zero();
            case GOLD -> subtotal.percentage(5);
            case PLATINUM -> subtotal.percentage(10);
        };

        return subtotal.subtract(discount);
    }
}
~~~

Chính sách GOLD và PLATINUM là ví dụ minh họa. Domain có thể kiểm thử chính sách này mà không cần Spring, database hoặc broker.

Nếu chính sách phụ thuộc vào bảng cấu hình do quản trị viên thay đổi, application có thể lấy policy data qua một port rồi đưa dữ liệu đó vào domain policy. Việc truy xuất cấu hình là tích hợp; cách tính kết quả vẫn thuộc quy tắc nghiệp vụ.

### 4.2. Use case điều phối

~~~java
public final class PlaceOrder {
    private final CustomerReader customers;
    private final OrderRepository orders;
    private final OrderIdGenerator ids;
    private final PricingPolicy pricing;
    private final OrderEventOutbox outbox;

    public PlaceOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        this.customers = customers;
        this.orders = orders;
        this.ids = ids;
        this.pricing = pricing;
        this.outbox = outbox;
    }

    public OrderId handle(PlaceOrderCommand command) {
        Customer customer = customers
            .findRequired(new CustomerId(command.customerId()));

        if (!customer.canPlaceOrder()) {
            throw new DomainRuleViolation(
                "Khách hàng hiện không được phép đặt hàng"
            );
        }

        List<OrderLine> lines = command.lines().stream()
            .map(OrderLine::from)
            .toList();

        Money total = pricing.calculateTotal(
            lines,
            customer.tier()
        );

        Order order = Order.create(
            ids.nextId(),
            lines,
            total
        );

        orders.save(order);
        outbox.append(OrderPlaced.from(order));

        return order.id();
    }
}
~~~

Đây là application service thuần Java. Nó điều phối các port và domain policy. Nó không biết HTTP status code, JPA entity, Kafka topic hoặc transaction annotation.

### 4.3. Spring cấu hình các implementation

Có thể dùng configuration class để tạo use case:

~~~java
@Configuration
public class OrderUseCaseConfiguration {

    @Bean
    PlaceOrder placeOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        return new PlaceOrder(
            customers, orders, ids, pricing, outbox
        );
    }
}
~~~

Các adapter được đăng ký như Spring beans:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {
    // Persistence implementation
}
~~~

Spring quản lý object graph và inject implementation. Domain và use case không cần tự tìm bean trong ApplicationContext.

## 5. Inbound adapter: HTTP không phải domain model

REST controller là adapter ở phía vào. Nó nhận giao thức HTTP, xác thực cấu trúc request, chuyển đổi DTO thành command và gọi use case.

~~~java
public record PlaceOrderRequest(
    @NotBlank String customerId,
    @NotEmpty List<@Valid OrderLineRequest> lines
) {
}

public record OrderLineRequest(
    @NotBlank String productId,
    @Positive int quantity
) {
}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final PlaceOrder placeOrder;

    public OrderController(PlaceOrder placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    public ResponseEntity<PlaceOrderResponse> place(
            @Valid @RequestBody PlaceOrderRequest request) {

        PlaceOrderCommand command = new PlaceOrderCommand(
            request.customerId(),
            request.lines().stream()
                .map(line -> new RequestedLine(
                    line.productId(),
                    line.quantity()
                ))
                .toList()
        );

        OrderId id = placeOrder.handle(command);

        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(new PlaceOrderResponse(id.value()));
    }
}
~~~

Controller xử lý HTTP concerns:

- Route và HTTP method.
- Parse request body.
- Validation ở mức transport.
- Chuyển DTO sang command.
- Chuyển kết quả sang HTTP response.

Nó không nên tự tính chiết khấu hoặc quyết định trạng thái đơn hàng. Các quy tắc đó cần nằm trong domain/application để mọi adapter đều dùng chung.

### 5.1. Validation ở request và invariant trong domain

Bean Validation như @NotBlank, @Positive và @NotEmpty hữu ích để phát hiện request sai cấu trúc. Nhưng domain vẫn cần bảo vệ invariant của chính nó.

Lý do:

- Use case có thể được gọi từ message consumer hoặc batch, không qua controller.
- DTO validation không bảo đảm mọi caller đều dùng cùng DTO.
- Dữ liệu trong database có thể cũ hoặc không hợp lệ.
- Quy tắc có thể phụ thuộc nhiều đối tượng hoặc trạng thái.

Ví dụ, request có quantity dương nhưng khách hàng đã bị khóa. Điều kiện đó cần được kiểm tra theo trạng thái nghiệp vụ, không chỉ bằng annotation trên DTO.

### 5.2. DTO và domain object có vòng đời khác nhau

Request DTO được thiết kế cho API contract. Domain object được thiết kế để bảo vệ quy tắc và mô hình nghiệp vụ. Persistence entity được thiết kế để lưu trữ.

Ba loại có thể có trường giống nhau, nhưng không nhất thiết nên dùng chung một class. Nếu dùng JPA entity làm request/response DTO, schema database, API contract và domain model bị ràng buộc chặt với nhau.

## 6. Outbound adapter: database và persistence

Domain không nên phụ thuộc trực tiếp vào JPA entity hoặc Spring Data repository. Adapter chịu trách nhiệm chuyển đổi giữa domain model và persistence model.

Ví dụ JPA entity:

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private String id;

    @Column(nullable = false)
    private String status;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal total;

    protected OrderJpaEntity() {
    }

    // Persistence mapping methods
}
~~~

Spring Data repository:

~~~java
interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, String> {
}
~~~

Adapter chuyển đổi:

~~~java
@Repository
public class JpaOrderRepositoryAdapter
        implements OrderRepository {

    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }
}
~~~

Cách tách này cho phép thay đổi mapping hoặc công nghệ lưu trữ mà không làm domain phải biết annotation @Entity, @Column hoặc JpaRepository.

### 6.1. Không phải lúc nào cũng cần tách entity persistence

Với ứng dụng nhỏ, CRUD đơn giản và domain không có nhiều quy tắc, dùng cùng class làm JPA entity và model có thể là lựa chọn thực tế. Nhưng khi class chứa invariant, hành vi domain hoặc cần dùng ngoài persistence, coupling có thể trở thành chi phí đáng kể.

Quyết định tách nên dựa trên độ phức tạp và tốc độ thay đổi của domain, không dựa trên quy tắc máy móc rằng mọi dự án phải có hai class cho mọi bảng.

## 7. Transaction là cơ chế tích hợp, không phải quy tắc nghiệp vụ

Transaction bảo vệ một nhóm thao tác persistence khỏi trạng thái cập nhật dở dang trong phạm vi transaction manager quản lý. Quy tắc “đơn hàng phải có ít nhất một dòng” thuộc domain; quy tắc “ghi order và outbox row trong cùng transaction database” là yêu cầu nhất quán kỹ thuật của application/infrastructure.

Một cách đặt transaction là dùng Spring facade ở ranh giới:

~~~java
@Service
public class TransactionalPlaceOrder {
    private final PlaceOrder useCase;

    public TransactionalPlaceOrder(PlaceOrder useCase) {
        this.useCase = useCase;
    }

    @Transactional
    public OrderId execute(PlaceOrderCommand command) {
        return useCase.handle(command);
    }
}
~~~

Facade này dùng Spring để mở transaction quanh use case. PlaceOrder vẫn không cần import Spring.

Một lựa chọn khác là đặt @Transactional trực tiếp trên application service nếu dự án chấp nhận application layer phụ thuộc Spring. Đây là trade-off thực tế: ranh giới transaction dễ thấy, nhưng use case kém độc lập với framework hơn. Domain model vẫn nên tránh phụ thuộc transaction annotation.

### 7.1. Transaction boundary phải bao trùm đúng thao tác

Trong ví dụ đặt hàng, việc lưu order và outbox record cần cùng transaction database:

~~~text
BEGIN
  INSERT order
  INSERT outbox_event
COMMIT
~~~

Nếu insert order thành công nhưng insert outbox thất bại, transaction rollback cả hai. Nếu publisher gửi message trực tiếp trước commit, consumer có thể nhận sự kiện cho một đơn hàng cuối cùng bị rollback.

Outbox giúp lưu ý định phát event cùng dữ liệu nghiệp vụ, rồi một publisher riêng gửi event sau khi transaction commit.

### 7.2. Gọi dịch vụ ngoài trong database transaction cần thận trọng

Một transaction database không tự bao trùm HTTP call tới payment provider hoặc broker. Nếu gọi dịch vụ ngoài trong khi giữ transaction mở:

- Transaction có thể giữ lock lâu.
- Request ngoài có thể timeout sau khi đã được xử lý.
- Database có thể rollback nhưng dịch vụ ngoài đã thực hiện thanh toán.
- Retry có thể tạo hiệu ứng trùng nếu API ngoài không có idempotency.

Với workflow nhiều hệ thống, cân nhắc outbox, idempotency key và saga/process manager thay vì giả định một @Transactional có thể tạo atomicity xuyên mạng.

### 7.3. Spring proxy và self-invocation

Trong proxy-based transaction management, lời gọi method phải đi qua Spring proxy để interceptor áp dụng transaction. Nếu một method trong cùng object gọi trực tiếp một method khác có @Transactional, lời gọi nội bộ đó thường không đi qua proxy và annotation trên method được gọi có thể không được áp dụng như mong đợi.

Ví dụ:

~~~java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // self-invocation
    }

    @Transactional
    public void importOne() {
        // database work
    }
}
~~~

Nếu importAll được gọi qua proxy, transaction có thể áp dụng cho importAll nếu method đó có annotation; nhưng annotation trên importOne không tự được kích hoạt qua self-invocation trong proxy mode mặc định. Có thể tách bean, đặt transaction ở method bên ngoài phù hợp hoặc dùng cơ chế khác có chủ đích.

### 7.4. Rollback rules cần được hiểu

Theo mặc định phổ biến của Spring transaction, RuntimeException và Error làm rollback; checked exception không tự động rollback trừ khi cấu hình rollback rule phù hợp. Nếu use case dùng checked exception cho lỗi nghiệp vụ hoặc tích hợp, cần xác định rõ rollbackFor/noRollbackFor và ranh giới transaction.

Không nên bắt exception rồi nuốt nó bên trong transaction nếu mong muốn rollback. Hành vi cuối cùng phụ thuộc transaction manager và cấu hình thực tế.

## 8. Security: tách xác thực khỏi quy tắc quyền nghiệp vụ

Spring Security quản lý nhiều cơ chế tích hợp:

- Đọc credential hoặc bearer token.
- Xác thực danh tính.
- Tạo SecurityContext.
- Áp dụng filter chain.
- Kiểm soát truy cập ở endpoint hoặc method.

Nhưng quy tắc nghiệp vụ có thể cần biết một actor có được phép thực hiện hành động trên một đối tượng cụ thể hay không.

Ví dụ:

- Người dùng đã đăng nhập: câu hỏi xác thực.
- Người dùng có role ORDER_MANAGER: chính sách truy cập tổng quát.
- Người dùng chỉ được hủy đơn do chính mình tạo, trừ khi là quản lý: quy tắc quyền theo đối tượng.

Có thể dùng Spring Security ở inbound adapter để xác thực và chuyển actor ID vào command:

~~~java
public record CancelOrderCommand(
    String orderId,
    String actorId
) {
}
~~~

Use case kiểm tra quyền theo domain/application policy:

~~~java
public void cancel(CancelOrderCommand command) {
    Order order = orders.findRequired(
        new OrderId(command.orderId())
    );

    CustomerId actor = new CustomerId(command.actorId());

    cancellationPolicy.ensureCanCancel(actor, order);
    order.cancel();

    orders.save(order);
}
~~~

Controller hoặc security adapter chịu trách nhiệm lấy actorId đáng tin cậy từ security context. Policy quyết định actor có được hủy đơn theo quy tắc nghiệp vụ hay không.

Không nên chỉ ẩn nút trên UI hoặc dựa vào request gửi actorId tùy ý. Server phải xác định actor từ danh tính đã xác thực và kiểm tra quyền ở nơi có thẩm quyền.

## 9. Cache: tối ưu truy cập không được thay thế nguồn sự thật

Spring Cache cung cấp abstraction như @Cacheable, @CachePut và @CacheEvict. Các annotation này mô tả cách framework cache kết quả method theo key và điều kiện cấu hình.

Cache là cơ chế kỹ thuật. Quy tắc nghiệp vụ không nên phụ thuộc vào việc một cache entry có tồn tại hay không.

Ví dụ:

~~~java
@Service
public class ProductQueryService {
    private final ProductReader products;

    public ProductQueryService(ProductReader products) {
        this.products = products;
    }

    @Cacheable(cacheNames = "products", key = "#productId")
    public ProductView find(String productId) {
        return products.findView(productId);
    }
}
~~~

Đây là một query service phụ thuộc Spring Cache. Nếu cache miss, method được gọi; nếu cache hit, framework có thể trả kết quả đã lưu.

### 9.1. Cache invalidation là một phần hợp đồng vận hành

Khi sản phẩm đổi giá hoặc bị ngừng bán, cache cần được cập nhật hoặc invalidated đúng phạm vi. Nếu không, giao diện có thể hiển thị giá cũ.

Cần xác định:

- Key và scope.
- TTL hoặc chính sách freshness.
- Sự kiện nào làm invalidation.
- Cách xử lý nhiều instance.
- Hành vi khi cache unavailable.
- Dữ liệu nào tuyệt đối không được xem là authoritative từ cache.

Giá cuối cùng để thanh toán vẫn cần được xác nhận theo nguồn có thẩm quyền. Cache có thể hỗ trợ đọc nhanh nhưng không thay thế kiểm tra nghiệp vụ quan trọng.

## 10. Events và messaging: domain event khác broker message

Domain event biểu diễn một sự kiện có ý nghĩa trong miền, ví dụ OrderPlaced hoặc OrderCancelled. Nó không nhất thiết phải mang định dạng Kafka, RabbitMQ hay Spring ApplicationEvent.

~~~java
public record OrderPlaced(
    OrderId orderId,
    CustomerId customerId,
    Money total
) {
}
~~~

Application có thể yêu cầu ghi event vào một outbox port. Adapter dùng database để lưu event cùng transaction. Publisher đọc outbox và gửi event theo giao thức được chọn.

~~~text
PlaceOrder use case
       |
       v
Save Order + Outbox row
       |
       v
Database commit
       |
       v
Outbox publisher
       |
       v
Kafka / RabbitMQ / HTTP
       |
       v
Consumer adapter
       |
       v
Another application use case
~~~

### 10.1. Consumer chuyển message thành command

Một Kafka listener là inbound adapter:

~~~java
@Component
public class OrderMessageListener {
    private final HandleOrderCommand useCase;

    public OrderMessageListener(HandleOrderCommand useCase) {
        this.useCase = useCase;
    }

    @KafkaListener(topics = "order-commands")
    public void receive(OrderCommandMessage message) {
        useCase.handle(
            new PlaceOrderCommand(
                message.customerId(),
                message.lines().stream()
                    .map(this::toRequestedLine)
                    .toList()
            )
        );
    }
}
~~~

Listener xử lý Kafka record và chuyển đổi sang application command. Nó không nên chứa quy tắc tính giá hoặc trạng thái đơn hàng.

### 10.2. Duplicate delivery và idempotency

Message broker có thể giao lại message khi consumer xử lý xong nhưng chưa ack, hoặc khi kết nối bị gián đoạn. Consumer cần xử lý duplicate an toàn.

Có thể dùng event ID hoặc command ID ổn định và lưu dấu đã xử lý cùng thay đổi nghiệp vụ trong transaction phù hợp. Nếu consumer gọi dịch vụ ngoài, cần cơ chế idempotency ở phía dịch vụ đó hoặc quy trình đối soát.

Đừng giả định @KafkaListener hoặc một transaction annotation tự bảo đảm exactly-once cho mọi hệ thống liên quan.

## 11. Retry, timeout và circuit breaker là chính sách tích hợp

Spring ecosystem có thể cung cấp các cơ chế retry, timeout, circuit breaker hoặc bulkhead thông qua thư viện và cấu hình.

Các cơ chế này quyết định cách ứng dụng phản ứng với lỗi hạ tầng, nhưng không nên làm thay đổi ý nghĩa nghiệp vụ một cách ngầm định.

Ví dụ, retry một request đọc dữ liệu thường dễ an toàn hơn retry một lệnh charge payment. Nếu request thanh toán đã được xử lý nhưng response bị mất, retry không có idempotency key có thể thu tiền hai lần.

Cần phân biệt:

- Lỗi tạm thời có thể retry.
- Lỗi validation không nên retry vô hạn.
- Timeout có thể tạo kết quả không xác định.
- Circuit breaker ngăn gọi tiếp khi dependency đang lỗi.
- Fallback cần có ý nghĩa nghiệp vụ rõ ràng, không giả vờ rằng hành động đã thành công.

Một policy retry nên được cấu hình ở adapter hoặc integration layer, với số lần, backoff, timeout và loại exception rõ ràng. Domain không nên biết tên annotation retry hoặc thư viện HTTP client cụ thể.

## 12. Scheduling và background jobs

@Scheduled hoặc scheduler khác có thể kích hoạt một use case theo thời gian:

~~~java
@Component
public class ExpiredOrderJob {
    private final ExpireOrders useCase;

    public ExpiredOrderJob(ExpireOrders useCase) {
        this.useCase = useCase;
    }

    @Scheduled(cron = "0 */10 * * * *")
    public void run() {
        useCase.expireDueOrders();
    }
}
~~~

Scheduler là inbound adapter: nó tạo trigger. Use case quyết định đơn hàng nào đủ điều kiện hết hạn và chuyển trạng thái theo quy tắc nghiệp vụ.

Nếu nhiều instance cùng chạy job, cần kiểm soát phân phối công việc, locking hoặc idempotency. Không nên giả định @Scheduled chỉ chạy một lần trên toàn cluster; mỗi application instance có thể chạy scheduler riêng nếu không có cơ chế điều phối.

## 13. Observability và logging không phải quy tắc domain

Logging, metrics và tracing giúp hiểu hệ thống đang hoạt động ra sao. Chúng thường thuộc lớp tích hợp hoặc application instrumentation.

Ví dụ:

- Trace ID đi theo request.
- Metric ghi thời gian xử lý.
- Log ghi lỗi kết nối database.
- Audit record ghi actor đã thực hiện hành động nghiệp vụ.

Cần phân biệt telemetry kỹ thuật với audit nghiệp vụ. Log “HTTP 500” không thay thế một audit event “OrderCancelled by actor X”. Audit nghiệp vụ có thể là dữ liệu cần lưu bền vững, có chính sách truy cập và retention rõ ràng.

Không nên để domain phụ thuộc logger hoặc tracing API chỉ để tính quy tắc. Nếu domain cần phát một sự kiện có ý nghĩa, hãy biểu diễn nó như domain event hoặc kết quả use case; adapter quyết định cách ghi log, metric hoặc gửi telemetry.

## 14. Xử lý lỗi qua các ranh giới

Mỗi lớp nên báo lỗi theo ngôn ngữ phù hợp với trách nhiệm của nó.

| Lớp | Dạng lỗi | Ví dụ |
|---|---|---|
| Domain | Vi phạm quy tắc | Đơn đã hủy không thể xác nhận |
| Application | Không tìm thấy hoặc không thể thực hiện use case | Không tìm thấy đơn hàng |
| Adapter | Lỗi giao tiếp | HTTP timeout, broker unavailable |
| Persistence | Lỗi lưu trữ | Unique constraint violation |
| API boundary | Biểu diễn lỗi cho client | HTTP 400, 403, 404, 409, 500 |

Domain không nên ném ResponseStatusException vì đó là khái niệm HTTP. Adapter chuyển lỗi nghiệp vụ sang response phù hợp.

Ví dụ:

~~~java
@RestControllerAdvice
public class ApiExceptionHandler {

    @ExceptionHandler(DomainRuleViolation.class)
    ResponseEntity<ApiError> handleDomainRule(
            DomainRuleViolation exception) {
        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .body(new ApiError("BUSINESS_RULE", exception.getMessage()));
    }
}
~~~

Đây chỉ là mapping minh họa. Không phải mọi DomainRuleViolation đều nên trở thành HTTP 409; cần phân loại lỗi và định nghĩa API contract cụ thể.

Lỗi kỹ thuật như database unavailable thường cần response 5xx và log/tracing phù hợp. Không nên chuyển mọi lỗi thành 400 vì làm sai ý nghĩa lỗi và khiến client xử lý không đúng.

## 15. Cấu hình Spring là composition root

Composition root là nơi ứng dụng kết nối các implementation với abstraction. Trong Spring, ApplicationContext và configuration classes thường đảm nhiệm vai trò này.

~~~java
@Configuration
public class ApplicationConfiguration {

    @Bean
    PricingPolicy pricingPolicy() {
        return new PricingPolicy();
    }

    @Bean
    PlaceOrder placeOrder(
            CustomerReader customers,
            OrderRepository orders,
            OrderIdGenerator ids,
            PricingPolicy pricing,
            OrderEventOutbox outbox) {
        return new PlaceOrder(
            customers, orders, ids, pricing, outbox
        );
    }
}
~~~

Spring biết implementation nào được inject. Domain không cần gọi ApplicationContext, không tự tìm bean và không cần dùng service locator.

### 15.1. Constructor injection giúp dependency hiển thị

~~~java
@Service
public class OrderQueryService {
    private final OrderReader orders;

    public OrderQueryService(OrderReader orders) {
        this.orders = orders;
    }
}
~~~

Constructor injection làm dependency rõ ràng, hỗ trợ object bất biến và giúp unit test tạo instance trực tiếp. Tránh field injection nếu muốn dependency được nhìn thấy trong API khởi tạo của class.

### 15.2. Tránh để domain tự lấy bean

Một domain object không nên gọi ApplicationContextProvider.getBean(PaymentGateway.class). Cách này tạo dependency ẩn, làm domain phụ thuộc container và khiến test khó thiết lập.

Hãy truyền dependency qua constructor của use case hoặc domain service nếu thực sự cần.

## 16. Kiểm thử theo ranh giới

Tách quy tắc khỏi tích hợp giúp chọn đúng loại test.

### 16.1. Domain unit tests

Test domain bằng Java thông thường:

~~~java
@Test
void cannotConfirmEmptyOrder() {
    assertThrows(
        DomainRuleViolation.class,
        () -> Order.create(
            new OrderId("O-1"),
            List.of(),
            Money.zero()
        )
    );
}
~~~

Test này không cần Spring context, database hoặc mock HTTP client. Nó kiểm tra invariant của domain.

### 16.2. Application use case tests

Tạo fake hoặc stub cho các port:

- CustomerReader trả khách hàng hợp lệ hoặc bị khóa.
- OrderRepository ghi nhận order đã lưu.
- OrderEventOutbox ghi nhận event.
- OrderIdGenerator trả ID xác định.

Kiểm tra use case điều phối đúng thứ tự và gọi port phù hợp. Các test này xác nhận application behavior nhưng không kiểm tra JPA mapping hoặc HTTP.

### 16.3. Adapter integration tests

Test riêng các chi tiết công nghệ:

- JPA adapter map domain sang entity và ngược lại.
- HTTP client serialize request và xử lý status.
- Kafka adapter chuyển event sang message đúng schema.
- Cache invalidation hoạt động đúng.
- Spring Security filter chain xác thực và phân quyền.
- Transaction rollback theo cấu hình.

Dùng test slice hoặc integration test phù hợp thay vì khởi động toàn bộ ứng dụng cho mọi trường hợp.

### 16.4. End-to-end tests

Một số luồng quan trọng cần kiểm tra qua nhiều lớp:

1. HTTP request đến controller.
2. DTO được validate và chuyển thành command.
3. Use case gọi domain policy.
4. Adapter lưu order và outbox.
5. Transaction commit.
6. Publisher gửi event.
7. Consumer xử lý event và cập nhật hệ thống đích.

Không cần viết mọi test thành end-to-end. Hãy giữ phần lớn quy tắc trong test nhỏ, rồi dùng một số integration test để chứng minh wiring giữa các thành phần.

### 16.5. Bảng chọn loại test

| Câu hỏi | Loại test phù hợp |
|---|---|
| Chiết khấu được tính đúng? | Domain unit test |
| Use case lưu order khi hợp lệ? | Application test với fake ports |
| JPA mapping đúng? | Persistence integration test |
| @Transactional rollback đúng? | Spring transaction integration test |
| Endpoint trả status phù hợp? | MVC slice/integration test |
| Kafka message được deserialize đúng? | Messaging adapter test |
| Luồng từ HTTP đến event hoạt động? | Một số end-to-end tests |

## 17. Các kiểu coupling thường gặp và cách tháo gỡ

### 17.1. Controller chứa quy tắc nghiệp vụ

Dấu hiệu: controller tính giá, kiểm tra trạng thái, cập nhật entity và quyết định quyền.

Cách cải thiện: chuyển hành vi thành use case/domain policy; controller chỉ chuyển đổi giao thức.

### 17.2. Domain import annotation Spring/JPA

Dấu hiệu: entity domain có @Entity, @OneToMany, @Transactional hoặc @Autowired chỉ để framework vận hành.

Cách cải thiện: tách persistence model hoặc dùng adapter/configuration để nối dependency. Nếu dự án nhỏ vẫn chọn dùng chung class, cần hiểu đó là trade-off và giữ invariant không phụ thuộc lifecycle của framework.

### 17.3. Application gọi trực tiếp SDK ngoài

Dấu hiệu: use case phụ thuộc KafkaTemplate, RestClient, WebClient, EntityManager hoặc SDK thanh toán.

Cách cải thiện: định nghĩa port theo nhu cầu của application và triển khai adapter ở infrastructure.

### 17.4. Service locator che giấu dependency

Dấu hiệu: class tự lấy bean từ static context hoặc container.

Cách cải thiện: constructor injection ở composition root, truyền dependency rõ ràng.

### 17.5. Dùng event framework như domain event

Dấu hiệu: domain import Spring ApplicationEvent hoặc Kafka class để phát sự kiện.

Cách cải thiện: domain tạo event thuần Java; adapter chuyển đổi sang Spring event hoặc broker message.

### 17.6. Dùng annotation như nơi chứa toàn bộ nghiệp vụ

Dấu hiệu: class có nhiều annotation với semantics chồng chéo, nhưng không rõ thành phần nào thực thi và thứ tự nào được áp dụng.

Cách cải thiện: giữ annotation cho metadata và integration concerns; đưa quy tắc quan trọng vào domain policy có thể gọi và kiểm thử trực tiếp.

### 17.7. Tách quá nhiều lớp không cần thiết

Dấu hiệu: một thao tác CRUD đơn giản có nhiều interface, mapper, wrapper và adapter không tạo ranh giới có giá trị.

Cách cải thiện: chỉ tách khi có khác biệt trách nhiệm, khả năng thay thế, yêu cầu test hoặc độ phức tạp đủ lớn. Kiến trúc là công cụ quản lý thay đổi, không phải mục tiêu tạo nhiều file.

## 18. Lộ trình tách dần một ứng dụng Spring hiện có

Không cần viết lại toàn bộ ứng dụng để cải thiện ranh giới.

1. **Chọn một use case có quy tắc rõ.** Ví dụ đặt hàng hoặc hủy đơn.
2. **Liệt kê quyết định nghiệp vụ.** Tách invariant, policy và trạng thái hợp lệ khỏi thao tác HTTP/database.
3. **Tạo domain object hoặc policy thuần Java.** Chuyển quy tắc vào method có tên theo ngôn ngữ nghiệp vụ.
4. **Tạo application command và use case.** Đưa orchestration vào một class có dependency rõ.
5. **Định nghĩa port cho hệ thống ngoài.** Chỉ tạo abstraction tại ranh giới cần thay thế hoặc kiểm soát.
6. **Viết adapter cho implementation hiện có.** Bọc Spring Data, HTTP client hoặc broker mà không đổi hạ tầng ngay.
7. **Đặt transaction boundary.** Chọn vị trí Spring quản lý transaction và kiểm tra rollback, proxy, outbox.
8. **Giữ controller mỏng.** Chuyển request thành command và map kết quả/lỗi.
9. **Viết test theo lớp.** Domain unit test, application test và adapter integration test.
10. **Chuyển từng use case.** Theo dõi coupling và xóa đường code cũ khi không còn caller.

Có thể bắt đầu bằng cách tách một policy thuần Java khỏi một service lớn. Chỉ sau khi ranh giới đã rõ mới cần quyết định có tách module hoặc package vật lý hay không.

## 19. Khi nào nên dùng annotation Spring trực tiếp?

Không cần cực đoan loại bỏ Spring khỏi mọi class. Một số vị trí hợp lý để dùng annotation:

- @RestController trên inbound adapter.
- @Repository trên persistence adapter.
- @Component hoặc @Service để đăng ký adapter/service.
- @Transactional tại transaction boundary.
- @Cacheable trên query adapter/service.
- @KafkaListener trên message adapter.
- @Scheduled trên scheduler adapter.
- @Validated hoặc Bean Validation trên transport DTO.
- @PreAuthorize ở ranh giới truy cập nếu policy phù hợp.

Điểm cần xem xét là annotation đang mô tả cơ chế kỹ thuật hay đang che giấu một quy tắc nghiệp vụ quan trọng. Nếu rule chỉ tồn tại trong biểu thức SpEL, controller annotation hoặc cấu hình framework mà không có domain/application model rõ, nó có thể khó tái sử dụng và kiểm thử ngoài framework.

Với một số ứng dụng, đặt @Transactional trên application service là thực tế hợp lý. Với hệ thống cần framework-agnostic core, có thể dùng facade/decorator ở ranh giới. Chọn theo nhu cầu thay đổi và khả năng kiểm thử của dự án.

## 20. Nguyên tắc ghi nhớ

Spring rất hữu ích để quản lý object graph, transaction, HTTP, persistence, security, cache, messaging và scheduling. Nhưng framework không nên là nơi duy nhất chứa quy tắc nghiệp vụ.

Domain mô tả điều gì là hợp lệ và trạng thái nào được phép. Application điều phối use case qua các port. Adapter chuyển đổi giữa giao thức hoặc công nghệ bên ngoài và mô hình bên trong. Spring kết nối các implementation và áp dụng cơ chế kỹ thuật tại composition root hoặc integration boundary.

**Giữ quy tắc nghiệp vụ ở phần lõi; để Spring quản lý cách ứng dụng giao tiếp với thế giới bên ngoài.** Tách như vậy giúp thay đổi công nghệ ít ảnh hưởng đến chính sách, test nhanh hơn và làm rõ nơi chịu trách nhiệm khi một quyết định sai hoặc một tích hợp thất bại.
