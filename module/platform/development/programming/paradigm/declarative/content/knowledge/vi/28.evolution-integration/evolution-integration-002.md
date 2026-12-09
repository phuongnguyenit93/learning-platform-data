# Tích hợp với mô hình hướng đối tượng và các hàm thuần

Lập trình khai báo, mô hình hướng đối tượng và hàm thuần có thể cùng tồn tại trong một ứng dụng. Mỗi cách tiếp cận giải quyết một phần khác nhau của bài toán: mô hình hướng đối tượng tổ chức trạng thái và trách nhiệm; hàm thuần tính toán kết quả từ đầu vào rõ ràng; đặc tả khai báo mô tả điều kiện, quy tắc hoặc trạng thái mong muốn; lớp tích hợp điều phối việc đọc dữ liệu, gọi hệ thống ngoài và lưu kết quả.

Một ứng dụng không cần chuyển toàn bộ sang phong cách hàm để tận dụng hàm thuần. Cũng không cần biến mọi đối tượng thành cấu trúc bất biến. Điều cần thiết là xác định ranh giới: phần nào sở hữu trạng thái, phần nào chỉ tính toán, phần nào mô tả quy tắc, và phần nào thực hiện tác dụng phụ.

Một cách tổ chức hữu ích là giữ phần tính toán nghiệp vụ ở lõi nhỏ, dễ kiểm thử, rồi để lớp ứng dụng hướng đối tượng điều phối các tương tác bên ngoài. Cách này thường được gọi là functional core, imperative shell.

## 1. Ba cách tiếp cận bổ sung cho nhau

| Cách tiếp cận | Trọng tâm | Ví dụ trách nhiệm |
|---|---|---|
| Hướng đối tượng (OOP) | Đóng gói trạng thái và hành vi | Order bảo vệ chuyển trạng thái từ DRAFT sang PAID |
| Hàm thuần | Tính toán từ input và trả output | Tính tổng tiền, thuế và điểm đủ điều kiện |
| Khai báo | Mô tả kết quả hoặc quy tắc cần thỏa | Đơn hàng được chấp nhận nếu hợp lệ và đã thanh toán |

OOP giúp xác định ai sở hữu dữ liệu và ai có quyền thay đổi nó. Hàm thuần giúp diễn đạt phép tính mà không phụ thuộc vào database, clock hay network. Đặc tả khai báo giúp tách điều kiện cần đạt khỏi cách thực thi điều kiện đó.

Ví dụ một quy trình xử lý đơn hàng:

1. Application service tải Order và chính sách giá từ repository.
2. Hàm thuần tính giá sau giảm và thuế.
3. Đặc tả khai báo kiểm tra đơn có đủ điều kiện thanh toán hay không.
4. Order thực hiện chuyển trạng thái nếu điều kiện hợp lệ.
5. Application service lưu Order và phát event qua adapter.

Mỗi phần có thể dùng phong cách phù hợp mà không cần ép mọi logic vào cùng một kiểu abstraction.

## 2. Phân biệt đối tượng có trạng thái và giá trị chỉ dùng để tính toán

Trong OOP, không phải mọi object đều cần có identity hoặc vòng đời riêng.

- Entity có identity ổn định, ví dụ Order có orderId.
- Aggregate bảo vệ invariant trong một ranh giới cập nhật, ví dụ Order và OrderLine.
- Value object được xác định bằng giá trị, ví dụ Money, Address hoặc DateRange.
- DTO mang dữ liệu qua ranh giới API hoặc persistence.
- Service phối hợp hành vi không thuộc tự nhiên về một entity cụ thể.
- Specification biểu diễn điều kiện có thể kết hợp và đánh giá.

Các object như Money hoặc DateRange thường phù hợp với tính bất biến. Khi một phép tính tạo giá trị mới, object cũ vẫn giữ nguyên:

~~~java
record Money(BigDecimal amount, Currency currency) {
    Money {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(currency);
    }

    Money plus(Money other) {
        requireSameCurrency(other);
        return new Money(amount.add(other.amount), currency);
    }

    int compareTo(Money other) {
        requireSameCurrency(other);
        return amount.compareTo(other.amount);
    }

    private void requireSameCurrency(Money other) {
        if (!currency.equals(other.currency())) {
            throw new IllegalArgumentException("Currency mismatch");
        }
    }
}
~~~

Phương thức plus trả về Money mới. Nó không thay đổi số tiền của object hiện tại, nhờ vậy phép tính dễ suy luận và dễ kiểm thử.

Entity như Order có thể thay đổi trạng thái, nhưng nên kiểm soát thay đổi qua hành vi có ý nghĩa nghiệp vụ thay vì cho phép mọi nơi sửa field tùy ý.

## 3. Functional core và imperative shell

Functional core chứa các phép tính thuần và quy tắc nghiệp vụ. Imperative shell thực hiện I/O, điều phối và quản lý vòng đời.

~~~mermaid
flowchart TD
    A[HTTP / Message / Scheduler] --> B[Application service]
    B --> C[Load entities and policy through ports]
    C --> D[Functional core]
    D --> E[Decision and calculated values]
    E --> F[Domain state transition]
    F --> G[Application service]
    G --> H[Repository / Event publisher / External API]
    H --> I[Database and other systems]
~~~

Functional core nên nhận dữ liệu đã được nạp và trả kết quả có thể kiểm tra. Imperative shell biết database nào được dùng, transaction bắt đầu ở đâu, retry ra sao và event được gửi qua adapter nào.

Ví dụ:

~~~java
record CheckoutInput(
    OrderSnapshot order,
    PricingPolicy policy,
    Instant now
) {}

record CheckoutDecision(
    Money total,
    boolean accepted,
    List<String> reasons
) {}

CheckoutDecision decideCheckout(CheckoutInput input) {
    Money total = calculateTotal(input.order(), input.policy());
    List<String> reasons = validateOrder(input.order(), input.now());
    return new CheckoutDecision(
        total,
        reasons.isEmpty(),
        reasons
    );
}
~~~

Hàm quyết định không tự tải Order, đọc system clock hay lưu database. Mọi dữ liệu ảnh hưởng đến kết quả đều có mặt trong input.

## 4. Thiết kế hàm thuần cho nghiệp vụ

Một hàm thuần có hai thuộc tính chính:

1. Với cùng input, nó luôn trả cùng output.
2. Nó không tạo tác dụng phụ quan sát được như sửa trạng thái bên ngoài, ghi file, gọi network hoặc thay đổi biến dùng chung.

Hàm thuần có thể tạo object mới, ném lỗi theo quy tắc đã xác định hoặc trả về một kiểu kết quả. Điều quan trọng là kết quả chỉ phụ thuộc input và việc gọi hàm không làm thay đổi thế giới bên ngoài.

Ví dụ:

~~~java
Money applyDiscount(Money subtotal, DiscountRate rate) {
    BigDecimal multiplier = BigDecimal.ONE.subtract(rate.value());
    return new Money(
        subtotal.amount().multiply(multiplier),
        subtotal.currency()
    );
}
~~~

Hàm này dễ kiểm thử với nhiều giá trị đầu vào. Không cần database, mock server hoặc thời gian chờ.

Ngược lại, hàm sau không thuần:

~~~java
Money currentPrice(Order order) {
    BigDecimal rate = remotePricingClient.fetchRate(order.customerId());
    return repository.loadSubtotal(order.id()).multiply(rate);
}
~~~

Kết quả phụ thuộc network và database. Khi test, kết quả có thể thay đổi dù tham số order giống nhau.

Có thể tách nó thành hai bước: shell lấy rate và subtotal; core nhận các giá trị đó rồi tính kết quả.

## 5. Đưa thời gian, ngẫu nhiên và môi trường thành input

Các phụ thuộc như clock, random generator, locale, timezone và feature flag thường làm một hàm khó xác định.

Thay vì đọc thời gian hiện tại bên trong hàm:

~~~java
boolean isExpired(Instant expiresAt) {
    return Instant.now().isAfter(expiresAt);
}
~~~

Hãy truyền thời điểm đánh giá:

~~~java
boolean isExpired(Instant expiresAt, Instant evaluatedAt) {
    return evaluatedAt.isAfter(expiresAt);
}
~~~

Application service lấy clock rồi truyền giá trị:

~~~java
Instant now = clock.instant();
boolean expired = isExpired(token.expiresAt(), now);
~~~

Cách làm tương tự với random:

- Shell sinh seed hoặc giá trị ngẫu nhiên.
- Core nhận giá trị đó và tính kết quả.
- Test truyền seed cố định để tái lập trường hợp.

Với locale hoặc timezone, truyền chúng tường minh nếu chúng có thể làm thay đổi kết quả định dạng hoặc quy tắc nghiệp vụ.

## 6. Đặt quy tắc khai báo trong domain model

Một specification mô tả điều kiện một đối tượng phải thỏa. Nó có thể là object bất biến, biểu thức logic hoặc cấu trúc có thể biên dịch sang backend.

Ví dụ điều kiện một Order được phép gửi:

~~~java
record OrderFacts(
    boolean customerActive,
    boolean addressVerified,
    Money total,
    Money creditLimit
) {}

boolean canSubmit(OrderFacts facts) {
    return facts.customerActive()
        && facts.addressVerified()
        && facts.total().compareTo(facts.creditLimit()) <= 0;
}
~~~

Hàm canSubmit thuần nhưng vẫn mang tính khai báo: nó mô tả điều kiện hợp lệ bằng biểu thức kết hợp, không điều phối việc tải dữ liệu hay gửi đơn.

Khi quy tắc cần tái sử dụng hoặc kết hợp linh hoạt, có thể dùng Specification pattern:

~~~java
@FunctionalInterface
interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            isSatisfiedBy(candidate) && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            isSatisfiedBy(candidate) || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !isSatisfiedBy(candidate);
    }
}
~~~

Specification ở dạng hàm Java có thể đánh giá object trong bộ nhớ. Nếu cần dịch cùng quy tắc thành SQL, cần một representation có cấu trúc như expression tree; một lambda Java bất kỳ không tự động chuyển thành SQL.

## 7. Tách điều kiện nghiệp vụ khỏi cách truy xuất dữ liệu

Một quy tắc có thể được sử dụng ở nhiều nơi:

- Kiểm tra một Order vừa được tạo.
- Lọc danh sách Order trong bộ nhớ.
- Tạo query để database lọc.
- Đánh giá một policy trong rule engine.

Nhưng cùng tên quy tắc không bảo đảm mọi cách thực thi có cùng semantics. Cần định nghĩa một contract chung cho null, kiểu số, timezone, collation, duplicate và thứ tự.

Ví dụ Specification có thể có hai adapter:

~~~text
OrderSpecification
    |-- In-memory evaluator
    |-- SQL expression translator
~~~

In-memory evaluator đánh giá trên object. SQL translator sinh predicate và bind parameters. Cả hai cần được kiểm thử bằng cùng tập ví dụ và cùng bộ tính chất.

Nếu một node không thể biểu diễn trong SQL, translator nên báo unsupported hoặc chuyển phần lọc đó về bước hậu xử lý có kiểm soát. Không âm thầm bỏ điều kiện để query chạy được.

## 8. Không biến lambda Java thành query database bằng giả định

Lambda như một biểu thức so sánh trên Order là code thực thi trong JVM. Database không có đủ thông tin để hiểu mọi lambda đã biên dịch thành bytecode.

Để hỗ trợ nhiều backend, có thể biểu diễn quy tắc thành AST/IR:

~~~text
GreaterThan(
  Field("total.amount"),
  Parameter("limit")
)
~~~

Từ representation này:

- Evaluator có thể chạy trên object.
- SQL backend có thể sinh predicate total_amount lớn hơn một parameter.
- DSL renderer có thể hiển thị biểu thức cho người vận hành.
- Validator có thể kiểm tra field và kiểu trước khi chạy.

Một representation chung cần có type system, null semantics, function registry và danh sách operator được backend hỗ trợ. Không phải mọi biểu thức Java đều thuộc tập biểu thức có thể dịch.

## 9. Dùng Java Stream như một lớp biến đổi thuần

Java Stream phù hợp với các pipeline biến đổi dữ liệu:

~~~java
List<Money> totals = orders.stream()
    .filter(Order::isSubmitted)
    .map(Order::total)
    .map(total -> applyDiscount(total, discountRate))
    .toList();
~~~

Pipeline trên dễ hiểu khi các phép biến đổi không sửa object dùng chung và không gọi I/O trong lambda.

Nên giữ repository access ngoài pipeline:

~~~java
List<Order> orders = orderRepository.findSubmitted(customerId);

List<OrderSummary> summaries = orders.stream()
    .map(order -> summarize(order, policy))
    .toList();
~~~

Tránh gọi repository hoặc remote API trong map/filter cho từng phần tử. Cách đó có thể tạo N+1 query, latency khó dự đoán và side effect khó kiểm soát.

### Lambda không tự động thuần

Đoạn sau có mutation:

~~~java
List<String> names = new ArrayList<>();
orders.stream().forEach(order -> names.add(order.customerName()));
~~~

Đoạn này sửa collection bên ngoài. Với parallel stream, shared mutable collection còn có thể gây race condition.

Hãy dùng collector:

~~~java
List<String> names = orders.stream()
    .map(Order::customerName)
    .toList();
~~~

Collector chuẩn giúp engine quản lý accumulation và combine. Nếu dùng custom collector, cần đảm bảo supplier, accumulator, combiner và characteristics tuân thủ contract.

## 10. Giữ entity có hành vi, dùng snapshot cho phép tính

Entity có thể chứa invariant và hành vi chuyển trạng thái:

~~~java
final class Order {
    private final OrderId id;
    private OrderStatus status;
    private Money total;

    void markPaid(PaymentReceipt receipt) {
        if (status != OrderStatus.AWAITING_PAYMENT) {
            throw new IllegalStateException("Order is not awaiting payment");
        }
        if (!receipt.amount().equals(total)) {
            throw new IllegalArgumentException("Payment amount mismatch");
        }
        status = OrderStatus.PAID;
    }
}
~~~

Hàm thuần có thể tính xem receipt có hợp lệ dựa trên snapshot của Order, nhưng chuyển trạng thái vẫn thuộc entity hoặc aggregate để invariant được bảo vệ tại nơi sở hữu state.

Snapshot là dữ liệu bất biến được tạo ra để tính toán:

~~~java
record OrderSnapshot(
    OrderId id,
    OrderStatus status,
    Money total,
    CustomerId customerId
) {}
~~~

Application service có thể lấy snapshot từ entity, đưa vào core để tính quyết định, rồi yêu cầu entity thực hiện transition tương ứng.

Không nên để core giữ reference tới entity mutable rồi thay đổi nó âm thầm. Điều đó làm ranh giới giữa phép tính và state transition trở nên khó thấy.

## 11. Application service điều phối, domain object bảo vệ invariant

Application service thường thực hiện trình tự:

1. Mở transaction hoặc xác định transaction boundary.
2. Đọc entity và dữ liệu cần thiết qua port.
3. Gọi hàm thuần hoặc specification để tính quyết định.
4. Gọi hành vi domain để cập nhật state.
5. Lưu thay đổi.
6. Ghi event hoặc command theo cơ chế nhất quán.

Ví dụ:

~~~java
final class SubmitOrderService {
    private final OrderRepository orders;
    private final CustomerQuery customers;
    private final PricingPolicyRepository policies;
    private final CreditLimitPort creditLimits;
    private final Clock clock;

    SubmitOrderService(
            OrderRepository orders,
            CustomerQuery customers,
            PricingPolicyRepository policies,
            CreditLimitPort creditLimits,
            Clock clock) {
        this.orders = orders;
        this.customers = customers;
        this.policies = policies;
        this.creditLimits = creditLimits;
        this.clock = clock;
    }

    SubmitResult submit(OrderId id) {
        Order order = orders.getRequired(id);
        CustomerSnapshot customer = customers.getSnapshot(order.customerId());
        PricingPolicy policy = policies.currentFor(order.customerId());
        Money limit = creditLimits.currentFor(customer.id());

        SubmitDecision decision = decideSubmit(new SubmitInput(
            order.snapshot(), customer, policy, limit, clock.instant()));

        if (!decision.accepted()) {
            return SubmitResult.rejected(decision.violations());
        }

        order.submit(decision.total());
        orders.save(order);
        return SubmitResult.accepted(order.id());
    }
}
~~~

Đây là ví dụ về phân chia trách nhiệm. Trong ứng dụng thật, transaction thường được quản lý bởi framework hoặc decorator ở application boundary. Quy tắc quan trọng là application service điều phối, còn invariant thuộc domain object hoặc domain service.

## 12. Ports and adapters giúp cô lập tác dụng phụ

Port là interface mô tả khả năng mà application cần. Adapter kết nối interface đó với database, message broker hoặc API cụ thể.

~~~mermaid
flowchart LR
    A[HTTP adapter] --> B[Application service]
    B --> C[Domain model and pure functions]
    B --> D[Repository port]
    B --> E[Payment port]
    D --> F[SQL adapter]
    E --> G[Payment API adapter]
~~~

Application service phụ thuộc vào port, không cần biết repository dùng JDBC, JPA hay một database khác.

Lợi ích:

- Core không phụ thuộc framework.
- Test có thể truyền dữ liệu trực tiếp cho hàm thuần.
- Adapter có thể được kiểm thử contract riêng.
- Thay database không làm thay đổi quy tắc nghiệp vụ.
- Tác dụng phụ được gom vào một số ranh giới rõ.

Không nên tạo interface cho mọi class chỉ vì có thể. Port có giá trị khi nó tạo ranh giới thay đổi, quyền sở hữu hoặc kiểm thử thực sự.

## 13. Phân biệt domain service và application service

Hai loại service thường bị trộn lẫn:

| Loại | Trách nhiệm | Ví dụ |
|---|---|---|
| Domain service | Quy tắc nghiệp vụ không thuộc tự nhiên về một entity | Tính phân bổ phí giữa nhiều account |
| Application service | Điều phối use case và I/O | Tải account, gọi domain service, lưu kết quả |

Domain service có thể là hàm thuần nếu chỉ tính toán từ dữ liệu đã truyền vào. Nếu nó cần truy cập hệ thống ngoài, nên tách phần truy xuất ra port hoặc application layer.

Ví dụ domain service:

~~~java
Allocation allocateFee(
    List<AccountSnapshot> accounts,
    Money fee
) {
    // Phân bổ theo tỷ trọng và quy tắc làm tròn.
}
~~~

Application service tải account, gọi allocateFee và lưu allocation. Nhờ vậy, thuật toán phân bổ không bị gắn với database.

## 14. Tích hợp với repository mà không làm rò rỉ persistence

Repository là ranh giới giữa domain/application và persistence. Có hai hướng phổ biến:

- Repository trả entity hoặc aggregate để domain tiếp tục bảo vệ invariant.
- Query port trả projection/snapshot bất biến cho các tác vụ đọc và tính toán.

Không nên đưa persistence entity có lazy relationship vào core thuần. Việc truy cập field có thể kích hoạt query ngầm, phụ thuộc transaction hoặc ném lỗi khi session đã đóng.

Với truy vấn báo cáo, projection thường phù hợp hơn:

~~~java
record OrderRow(
    OrderId id,
    CustomerId customerId,
    Money total,
    OrderStatus status
) {}
~~~

Query adapter có thể lấy các cột cần thiết rồi trả OrderRow. Core tính toán trên projection mà không cần biết ORM hoặc schema database.

## 15. Tách read model và write model khi cần

Command path và query path có yêu cầu khác nhau:

- Write model cần bảo vệ invariant và thực hiện transition.
- Read model cần trả dữ liệu phù hợp cho truy vấn, báo cáo hoặc projection.

Không phải ứng dụng nào cũng cần CQRS, nhưng phân biệt hai nhu cầu giúp tránh dùng entity mutable cho mọi phép đọc.

Ví dụ:

- Submit order tải aggregate để kiểm tra và thay đổi trạng thái.
- Báo cáo doanh thu dùng SQL projection và hàm thuần tổng hợp.
- Dashboard có thể đọc từ materialized view hoặc read replica.

Các read model có thể được tối ưu độc lập, miễn là contract và consistency expectation được công bố rõ.

## 16. Side effect phải được đặt ở ranh giới điều phối

Một hàm thuần nên trả về điều cần làm thay vì tự thực hiện hành động:

~~~java
record PaymentCommand(
    OrderId orderId,
    Money amount,
    PaymentAttemptId attemptId,
    String idempotencyKey
) {}

PaymentCommand createPaymentCommand(
        OrderSnapshot order,
        PaymentAttemptId attemptId) {
    return new PaymentCommand(
        order.id(),
        order.total(),
        attemptId,
        "pay-" + attemptId.value()
    );
}
~~~

Application service gửi command qua PaymentPort. Idempotency key nên định danh một thao tác thanh toán cụ thể; chỉ dùng order ID có thể không đủ nếu một đơn được phép tạo nhiều payment attempt. Hàm tạo command có thể được kiểm thử độc lập; adapter chịu trách nhiệm network, timeout và mapping lỗi.

Nếu external API có thể xử lý request nhưng response bị mất, retry có thể lặp tác động. Idempotency key cần ổn định cho cùng nghiệp vụ và được external system hỗ trợ hoặc được bảo vệ bằng cơ chế lưu trạng thái tương ứng.

## 17. Transaction và event khi kết hợp OOP với hàm thuần

Hàm thuần không tự tạo transaction. Transaction thuộc application/persistence boundary.

Một use case có thể cần:

- Thay đổi trạng thái aggregate.
- Ghi outbox event.
- Commit cả hai trong cùng transaction.
- Publisher gửi event sau commit.

~~~mermaid
sequenceDiagram
    participant App as Application service
    participant Core as Pure decision
    participant DB as Database
    participant Pub as Event publisher
    App->>DB: Load aggregate
    DB-->>App: Entity snapshot
    App->>Core: Evaluate rule and calculate
    Core-->>App: Decision
    App->>DB: Update aggregate and insert outbox
    DB-->>App: Commit
    Pub->>DB: Read outbox
    Pub-->>Pub: Publish event
~~~

Việc ghi outbox cùng transaction tránh trạng thái database đã commit nhưng event không có bản ghi bền vững để phát. Publisher có thể gửi lặp khi retry; consumer vẫn cần xử lý idempotent.

## 18. Dùng Result hoặc kiểu lỗi tường minh

Hàm thuần có thể biểu diễn kết quả không hợp lệ bằng exception hoặc một kiểu kết quả tường minh. Với lỗi nghiệp vụ dự kiến, Result/Either thường làm rõ các khả năng:

~~~java
sealed interface SubmitResult {
    record Accepted(OrderId id) implements SubmitResult {}
    record Rejected(List<RuleViolation> violations)
        implements SubmitResult {}
}
~~~

Application service có thể xử lý từng nhánh:

- Accepted: thực hiện transition và lưu.
- Rejected: trả lỗi validation cho caller.
- Infrastructure failure: xử lý retry, timeout hoặc lỗi hệ thống ở adapter/application boundary.

Không nên biến mọi lỗi thành boolean false. Một kết quả false không phân biệt được vi phạm nghiệp vụ, dữ liệu thiếu hay database đang lỗi.

## 19. Giữ ngữ nghĩa nhất quán giữa Java và SQL

Khi cùng một quy tắc được chạy trong JVM và database, cần chú ý khác biệt:

- SQL có TRUE, FALSE và UNKNOWN do NULL; Java boolean chỉ có true/false nếu không dùng Boolean nullable.
- SQL có bag semantics; Stream có thể giữ duplicate và encounter order.
- Collation và case sensitivity có thể khác giữa database và Java.
- Decimal scale, rounding và floating-point có thể khác.
- Timezone và timestamp precision có thể khác.
- String comparison, Unicode normalization và null ordering phụ thuộc môi trường.

Ví dụ điều kiện phủ định:

~~~sql
NOT (country_code = 'VN')
~~~

không chọn hàng có country_code NULL vì biểu thức cho UNKNOWN. Nếu evaluator Java coi null là khác VN và trả true, hai backend không tương đương.

Giải pháp:

1. Định nghĩa semantics chung trong contract.
2. Dùng typed expression/IR thay vì lambda tùy ý.
3. Quy định null policy và conversion.
4. Kiểm thử differential trên cùng dữ liệu.
5. Từ chối backend không thể bảo toàn semantics.

## 20. Kiểm thử hàm thuần và mô hình hướng đối tượng

Hàm thuần có thể kiểm thử trực tiếp bằng input/output:

~~~java
@Test
void appliesTenPercentDiscount() {
    Money result = applyDiscount(
        money("100.00", "USD"),
        discountRate("0.10")
    );

    assertThat(result).isEqualTo(money("90.00", "USD"));
}
~~~

Với entity, test hành vi và invariant:

~~~java
@Test
void cannotPayAnOrderTwice() {
    Order order = awaitingPaymentOrder();
    order.markPaid(validReceiptFor(order));

    assertThatThrownBy(() ->
        order.markPaid(validReceiptFor(order))
    ).isInstanceOf(IllegalStateException.class);
}
~~~

Với application service, kiểm tra use case qua port:

- Đọc đúng aggregate.
- Gọi core với dữ liệu cần thiết.
- Không lưu khi quyết định bị từ chối.
- Lưu transition khi hợp lệ.
- Ghi outbox trong cùng transaction boundary.

Với adapter, kiểm thử contract với database/API thật hoặc test container khi semantics của hạ tầng quan trọng.

## 21. Property-based và differential test cho quy tắc dùng chung

Một rule có thể được kiểm tra trên nhiều input:

- Tổng sau phân bổ phải bằng tổng ban đầu trong rounding policy.
- Discount không làm giá âm nếu policy cấm.
- Một filter bổ sung bằng AND không mở rộng tập kết quả.
- Chuyển đổi DTO qua lại bảo toàn các field được contract yêu cầu.

Nếu có evaluator Java và SQL backend, chạy cùng fixture qua cả hai rồi so sánh theo contract. Đặc biệt tạo dữ liệu có NULL, duplicate, decimal boundary và timezone boundary.

Reference evaluator nên độc lập với SQL translator. Nếu cả hai dùng chung một hàm lỗi, differential test sẽ không phát hiện được sai lệch.

## 22. Hiệu năng: đừng để abstraction tạo N+1 hoặc copy quá nhiều

Tách core và shell giúp rõ ranh giới, nhưng thiết kế không hợp lý có thể gây chi phí:

- Tải từng entity trong vòng lặp thay vì batch.
- Map qua nhiều DTO trung gian không cần thiết.
- Tạo quá nhiều object tạm trong pipeline lớn.
- Chạy rule trên toàn bộ dữ liệu trong JVM dù database có thể lọc an toàn.
- Gọi remote service trong lambda.

Nguyên tắc:

- Đưa predicate có thể dịch sang SQL xuống database.
- Chỉ tải cột hoặc aggregate cần thiết.
- Batch I/O và tránh N+1.
- Giữ phép tính thuần đủ nhỏ và có thể profile.
- Đo trên dữ liệu đại diện trước khi tối ưu.
- Không hy sinh semantics để đạt một query nhanh hơn.

## 23. Concurrency và vòng đời object

Hàm thuần dễ chạy đồng thời vì không sửa state dùng chung. Tuy nhiên, nó có thể vẫn không thread-safe nếu input tham chiếu tới object mutable bị thread khác thay đổi trong lúc tính toán.

Với OOP:

- Aggregate thường được cập nhật trong transaction hoặc qua concurrency control.
- Value object bất biến có thể được chia sẻ an toàn.
- Singleton service nên stateless hoặc chỉ giữ dependency thread-safe.
- Không lưu dữ liệu request trong field của service dùng chung.
- Khi dùng parallel stream, tránh side effect trên collection hoặc entity dùng chung.

Nếu hai request cùng cập nhật một aggregate, cần optimistic locking, version check hoặc cơ chế serialization phù hợp. Hàm thuần chỉ làm phép tính xác định; nó không tự giải quyết conflict khi ghi database.

## 24. Tiến hóa hệ thống cũ theo từng ranh giới

Không cần viết lại một ứng dụng OOP để đưa hàm thuần vào. Có thể tiến hóa theo từng bước:

1. Chọn một phép tính nghiệp vụ đang bị trộn với I/O.
2. Liệt kê tất cả dữ liệu mà phép tính cần.
3. Tạo input/output type rõ ràng.
4. Di chuyển phần tính toán sang hàm thuần.
5. Để application service tiếp tục tải dữ liệu và lưu kết quả.
6. Viết test cho hàm mới và giữ regression test cho use case.
7. Sau khi ổn định, tách specification hoặc expression tree nếu cần nhiều backend.

Ví dụ trước:

~~~java
void submit(OrderId id) {
    Order order = repository.get(id);
    Money tax = taxClient.calculate(order);
    if (order.total().plus(tax).compareTo(limitService.limit()) > 0) {
        throw new OrderRejectedException();
    }
    order.markSubmitted();
    repository.save(order);
}
~~~

Sau khi tách:

~~~java
record LimitDecision(Money total, boolean accepted) {}

LimitDecision decideSubmit(
    OrderSnapshot order,
    Money tax,
    Money limit
) {
    Money total = order.total().plus(tax);
    boolean accepted = total.compareTo(limit) <= 0;
    return new LimitDecision(total, accepted);
}
~~~

Application service vẫn tải order, lấy tax và limit, gọi decideSubmit, rồi yêu cầu entity chuyển trạng thái và lưu. Phần tính toán nay có thể test mà không cần mock tax client hoặc repository.

## 25. Những anti-pattern khi kết hợp các phong cách

| Anti-pattern | Vấn đề | Cách cải thiện |
|---|---|---|
| Entity gọi trực tiếp HTTP client | Domain phụ thuộc hạ tầng và khó tái lập | Đưa I/O ra application port |
| Hàm thuần đọc system clock | Cùng input có thể cho kết quả khác | Truyền thời điểm vào |
| Lambda Stream ghi database | Side effect và N+1 khó kiểm soát | Batch I/O ở shell |
| Mọi object đều mutable | Khó chia sẻ và kiểm tra invariant | Dùng value object bất biến |
| Mọi object đều là record | Có thể làm mất identity và behavior của entity | Chọn kiểu theo domain |
| Dùng Specification lambda để sinh SQL | Lambda JVM không phải expression tree | Dùng typed AST/IR |
| Application service chứa toàn bộ rule | Quy tắc khó tái sử dụng và test | Chuyển phép tính sang core/domain |
| Domain service quản lý transaction và network | Trộn policy với orchestration | Phân chia domain/application |
| Repository trả ORM entity cho mọi query | Lazy loading và schema rò vào core | Dùng projection cho read path |
| Core sửa entity mutable âm thầm | Side effect bị che khuất | Trả decision rồi gọi transition rõ ràng |
| Bắt mọi exception rồi trả false | Mất thông tin nguyên nhân | Phân biệt rejection và infrastructure failure |
| Retry command không idempotent | Có thể tạo tác động lặp | Dùng idempotency key và deduplication |

## 26. Ví dụ xuyên suốt: gửi đơn hàng

Giả sử use case gửi đơn hàng cần:

- Kiểm tra khách hàng đang hoạt động.
- Kiểm tra địa chỉ giao hàng đã xác minh.
- Tính giảm giá và thuế.
- Xác nhận hạn mức tín dụng.
- Chuyển Order sang SUBMITTED.
- Lưu Order và ghi event.

### Domain types

~~~java
record SubmitInput(
    OrderSnapshot order,
    CustomerSnapshot customer,
    PricingPolicy pricing,
    Money creditLimit,
    Instant evaluatedAt
) {}

record SubmitDecision(
    Money total,
    List<String> violations
) {
    boolean accepted() {
        return violations.isEmpty();
    }
}
~~~

### Hàm thuần quyết định

~~~java
SubmitDecision decideSubmit(SubmitInput input) {
    List<String> violations = new ArrayList<>();

    if (!input.customer().active()) {
        violations.add("CUSTOMER_INACTIVE");
    }
    if (!input.customer().addressVerified()) {
        violations.add("ADDRESS_NOT_VERIFIED");
    }

    Money discounted = applyDiscount(
        input.order().subtotal(),
        input.pricing().discountRate()
    );
    Money total = addTax(discounted, input.pricing().taxRate());

    if (total.compareTo(input.creditLimit()) > 0) {
        violations.add("CREDIT_LIMIT_EXCEEDED");
    }

    return new SubmitDecision(total, List.copyOf(violations));
}
~~~

Trong triển khai thực tế, các helper cần bảo đảm cùng currency, rounding policy và không sửa input. Nếu evaluatedAt tham gia quy tắc thời hạn, hàm sẽ dùng giá trị đó thay vì đọc clock.

### Application orchestration

~~~java
SubmitResult submit(OrderId id) {
    Order order = orders.getRequired(id);
    CustomerSnapshot customer = customers.getSnapshot(order.customerId());
    PricingPolicy pricing = pricingPolicies.currentFor(customer.id());
    Money limit = creditLimits.currentFor(customer.id());

    SubmitDecision decision = decideSubmit(
        new SubmitInput(
            order.snapshot(),
            customer,
            pricing,
            limit,
            clock.instant()
        )
    );

    if (!decision.accepted()) {
        return SubmitResult.rejected(decision.violations());
    }

    order.submit(decision.total());
    orders.save(order);
    outbox.append(OrderSubmitted.from(order));
    return SubmitResult.accepted(order.id());
}
~~~

Transaction bao quanh cập nhật Order và ghi outbox. Nếu cần gọi payment provider, application service tạo command và điều phối qua port theo quy trình phù hợp; không gọi network từ decideSubmit.

### Bộ test tương ứng

1. Unit test cho applyDiscount, addTax và decideSubmit.
2. Property test cho các invariant về tiền và giới hạn.
3. Domain test cho Order transition và trạng thái không hợp lệ.
4. Application test xác minh port calls và nhánh accepted/rejected.
5. Integration test xác minh Order và outbox cùng commit.
6. Contract test cho adapter của repository và event publisher.
7. Differential test nếu cùng specification được chạy trên Java evaluator và SQL backend.

## 27. Checklist thiết kế ranh giới

Khi kết hợp OOP, hàm thuần và đặc tả khai báo, hãy tự hỏi:

1. Entity hoặc aggregate nào sở hữu invariant?
2. Giá trị nào nên là immutable value object?
3. Phép tính nào có thể nhận đủ input và trở thành hàm thuần?
4. Clock, random, environment và feature flag có được truyền rõ ràng không?
5. Quy tắc nào nên biểu diễn thành Specification hoặc expression tree?
6. Có cần chạy cùng rule trên object và SQL không?
7. Nếu có nhiều backend, semantics NULL, số học và thứ tự đã thống nhất chưa?
8. Application service có đang làm rõ transaction và I/O boundary không?
9. Repository trả entity hay projection phù hợp với use case?
10. Side effect có idempotency và retry policy không?
11. Test có tách unit, domain, application và adapter contract không?
12. Có N+1 query hoặc remote call trong pipeline không?
13. Object dùng chung có mutable state gây race condition không?
14. Có thể tiến hóa từng use case mà không viết lại toàn hệ thống không?

## 28. Liên hệ với lập trình khai báo

Lập trình khai báo mô tả kết quả, điều kiện hoặc trạng thái cần đạt. OOP tổ chức dữ liệu có identity, invariant và hành vi. Hàm thuần thực hiện các phép tính xác định trên dữ liệu đã được cung cấp. Application layer kết nối ba phần này với persistence, network, transaction và event.

| Thành phần | Vai trò trong hệ thống |
|---|---|
| Declarative specification | Mô tả điều kiện hoặc policy |
| Pure function | Đánh giá và tính kết quả từ input rõ ràng |
| Entity/aggregate | Sở hữu identity, state và invariant |
| Value object | Biểu diễn giá trị bất biến |
| Application service | Điều phối use case và transaction |
| Port/adapter | Cô lập database, API và message broker |
| Test suite | Xác minh quy tắc, transition và tích hợp |

Sự kết hợp hiệu quả không đến từ việc dùng thật nhiều pattern. Nó đến từ việc đặt trạng thái, phép tính, đặc tả và tác dụng phụ vào đúng ranh giới. Khi các ranh giới rõ, quy tắc nghiệp vụ có thể được kiểm thử độc lập, domain model vẫn bảo vệ invariant và hạ tầng có thể thay đổi mà không buộc phải viết lại phần tính toán.

## 29. Câu hỏi tự kiểm tra

Một hệ thống quản lý đơn hàng đang dùng OOP với ORM, application service và một số Stream pipeline. Các quy tắc tính giá, eligibility và hạn mức hiện đang trộn với truy vấn database và gọi API bên ngoài.

Hãy đề xuất cách tích hợp hàm thuần và đặc tả khai báo:

- Xác định entity, aggregate và value object.
- Chọn một phép tính để tách thành pure function.
- Thiết kế input/output snapshot cho phép tính.
- Biểu diễn điều kiện eligibility bằng Specification.
- Giải thích khi nào cần AST/IR để dịch rule sang SQL.
- Đặt repository, clock và external API ở ranh giới nào.
- Xác định transaction boundary khi cập nhật Order và ghi event.
- Thiết kế idempotency cho một external command có retry.
- Chọn test cho core, domain transition, application service và adapter.
- Lập kế hoạch refactor từng use case mà không viết lại toàn bộ ứng dụng.

Sau đó giải thích:

- Vì sao OOP và hàm thuần không loại trừ nhau?
- Khi nào một quy tắc nên là method của entity, domain service hay pure function?
- Vì sao lambda Stream không tự động trở thành SQL?
- Làm thế nào giữ semantics giống nhau giữa Java evaluator và database?
- Vì sao clock và random nên được truyền vào phép tính?
- Khi nào immutable value object giúp concurrency an toàn?
- Vì sao application service nên sở hữu orchestration và transaction?
- Làm thế nào tách side effect mà vẫn bảo đảm tính nhất quán của nghiệp vụ?

OOP giúp tổ chức ai sở hữu trạng thái; hàm thuần làm rõ cách tính; đặc tả khai báo diễn đạt điều kiện cần thỏa. Khi kết nối chúng qua các ranh giới rõ ràng, ứng dụng có thể tiến hóa từng phần mà vẫn giữ được tính đúng đắn và khả năng kiểm thử.
