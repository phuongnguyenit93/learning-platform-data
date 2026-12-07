# Tái sử dụng phép biến đổi mà không làm ẩn phụ thuộc

Trong một chương trình dataflow, cùng một phép biến đổi thường được dùng ở nhiều pipeline: chuẩn hóa mã định danh, kiểm tra dữ liệu, áp dụng quy tắc giá, làm giàu sự kiện hoặc chuyển đổi schema. Tái sử dụng giúp giảm mã trùng lặp và giữ hành vi nhất quán. Tuy nhiên, một phép biến đổi chỉ dễ dùng lại và dễ kiểm thử khi người đọc biết nó cần dữ liệu, cấu hình, dịch vụ và state nào.

Một hàm có vẻ chỉ nhận một bản ghi nhưng lại đọc cấu hình toàn cục, lấy thời gian hệ thống, gọi service locator hoặc truy cập singleton mutable đang có những phụ thuộc không xuất hiện trong chữ ký. Những phụ thuộc ẩn làm kết quả khó dự đoán, khiến unit test phải dựng môi trường lớn và làm đồ thị dataflow khó quan sát.

Nguyên tắc thiết kế của bài này là: **tái sử dụng định nghĩa phép biến đổi, khai báo phụ thuộc tại nơi tạo graph và làm rõ ranh giới state/side effect**. Phần xử lý thuần nên nhận input cùng config rõ ràng; dịch vụ ngoài nên được inject qua interface; stateful operator cần lifecycle và phạm vi sở hữu cụ thể.

Bài học thuộc chương **Thiết kế chương trình** của module **DATAFLOW_PROGRAMMING**, tập trung vào cách thiết kế pipeline, ghép luồng và biểu diễn quan hệ phụ thuộc thành đồ thị có thể đọc, kiểm thử và vận hành.

## 1. Tái sử dụng transformation trong dataflow

Transformation nhận dữ liệu từ một hoặc nhiều input, áp dụng quy tắc rồi phát output. Ví dụ:

```mermaid
flowchart LR
    A["Raw event"] --> N["Normalize"]
    N --> V["Validate"]
    V --> E["Enrich"]
    E --> P["Project output"]
```

Một nhóm transformation có thể được dùng trong nhiều graph:

- Pipeline đơn hàng dùng normalize và validate trước khi ghi database;
- Pipeline phân tích dùng normalize và project trước khi tính aggregate;
- Pipeline đồng bộ dùng cùng quy tắc normalize khi phát dữ liệu sang hệ thống khác.

Tái sử dụng đúng giúp các pipeline có cùng quy tắc nghiệp vụ. Nhưng cần phân biệt ba thứ:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Transformation definition | Định nghĩa logic và hợp đồng input/output | Hàm chuẩn hóa customerId |
| Operator instance | Một lần triển khai transformation trong graph/runtime | Task normalize chạy trên partition 3 |
| Operator state | Dữ liệu mutable được giữ giữa các event | Counter, window buffer, dedup set |

Có thể dùng chung definition hoặc factory để tạo nhiều operator instance. Không nên mặc định chia sẻ cùng một instance mutable cho nhiều worker.

### Reuse code không đồng nghĩa reuse state

Một hàm thuần có thể được gọi ở nhiều nơi vì nó không giữ state và cùng input cho cùng output. Một stateful operator có thể tái sử dụng thuật toán nhưng cần instance state riêng cho từng key group, partition hoặc task theo semantics của runtime.

Ví dụ, logic tính tổng theo customer có thể được định nghĩa một lần. Mỗi task sở hữu state tổng của các customer được phân công cho task đó. Nếu tất cả task cùng ghi vào một map toàn cục, tính cô lập và khả năng phục hồi sẽ bị phá vỡ.

## 2. Phụ thuộc của một transformation gồm những gì?

Một transformation có thể cần nhiều loại đầu vào ngoài bản ghi chính:

| Loại phụ thuộc | Ví dụ | Cách biểu diễn rõ |
| --- | --- | --- |
| Input contract | Event schema, key, timestamp | Kiểu dữ liệu, schema và validation |
| Configuration | Currency, threshold, rule version | Config object bất biến |
| Reference data | Product catalog, exchange rates | Input stream/table hoặc provider interface |
| External service | Customer API, fraud service | Interface được inject |
| Execution context | Executor, scheduler, tracing | Tham số hoặc dependency được khai báo |
| Time/randomness | Clock, random generator | Clock/Random được inject khi cần kiểm soát |
| Stateful data | Window, dedup set, aggregate | State descriptor và lifecycle rõ ràng |
| Side-effect destination | Database, message broker, file | Sink/port riêng |

Không phải mọi phụ thuộc đều phải là tham số của từng event. Cấu hình và service thường được cung cấp khi dựng graph hoặc tạo operator. Điểm quan trọng là dependency phải hiện diện trong hợp đồng tạo operator và có thể được thay thế trong test.

### Câu hỏi kiểm tra

Khi đọc chữ ký một transformation, hãy hỏi:

1. Dữ liệu nào quyết định output?
2. Cấu hình nào thay đổi kết quả?
3. Có truy cập service, clock, random hoặc môi trường bên ngoài không?
4. Có state mutable không? Ai sở hữu và khôi phục state đó?
5. Có ghi dữ liệu hoặc phát message không?
6. Dependency được tạo ở đâu và lifecycle của nó là gì?

Nếu không thể trả lời từ API hoặc graph definition, có khả năng dependency đang bị ẩn.

## 3. Hàm thuần là đơn vị tái sử dụng tốt

Một pure transformation chỉ phụ thuộc vào input và các tham số tường minh; nó không thay đổi state bên ngoài và không tạo side effect quan sát được.

Có thể biểu diễn:

\[
f : (Input, Config) \rightarrow Output
\]

Với cùng input và cùng config, hàm cho cùng output. Ví dụ:

```java
record RawCustomer(String id, String name) {}
record Customer(String id, String normalizedName) {}

final class CustomerTransforms {
    static Customer normalize(RawCustomer raw) {
        String id = raw.id().trim().toUpperCase(java.util.Locale.ROOT);
        String name = raw.name().trim().replaceAll("\\s+", " ");
        return new Customer(id, name);
    }
}
```

Hàm normalize không đọc environment, không gọi network và không thay đổi raw record. Có thể gọi nó từ nhiều graph, kiểm thử bằng input/output cụ thể và chạy song song nếu kiểu dữ liệu đầu vào không bị mutate từ nơi khác.

### Referential transparency

Một biểu thức thuần có thể được thay bằng kết quả của nó mà không đổi hành vi quan sát được. Ví dụ, nếu `normalize(raw)` luôn cho cùng kết quả, runtime hoặc test có thể tính trước kết quả đó trong cùng điều kiện.

Điều này hỗ trợ:

- Unit test không cần mock service;
- Composition dễ hiểu;
- Parallel execution an toàn hơn;
- Replay cho kết quả ổn định;
- Cache/memoization có thể áp dụng nếu key và config được xác định đầy đủ.

### Cẩn thận với mutable input

Hàm không ghi vào field của object vẫn có thể không thuần nếu nó trả về reference mutable hoặc caller có thể thay đổi object sau khi phát. Dùng immutable record/value object hoặc copy dữ liệu ở ranh giới khi cần bảo vệ hợp đồng.

Các đoạn Java ở những mục tiếp theo chủ yếu là snippet để minh họa từng kỹ thuật; hãy đặt chúng trong class/compilation unit phù hợp và bổ sung các type được tham chiếu. Mục 18 cung cấp một ví dụ Java 17 hoàn chỉnh trong một file.

## 4. Composition: ghép transformation nhỏ thành pipeline

Thay vì tạo một hàm lớn làm mọi việc, chia thành các bước có một trách nhiệm rõ. Với Java, có thể dùng `Function`, `UnaryOperator` và `Predicate`:

```java
import java.util.function.Function;
import java.util.function.Predicate;
import java.util.function.UnaryOperator;

record OrderInput(String id, String customerId, long amountCents) {}
record Order(String id, String customerId, long amountCents) {}

UnaryOperator<String> trim = String::trim;
UnaryOperator<String> uppercase =
    value -> value.toUpperCase(java.util.Locale.ROOT);

Function<OrderInput, Order> normalize = input -> new Order(
    trim.andThen(uppercase).apply(input.id()),
    trim.andThen(uppercase).apply(input.customerId()),
    input.amountCents()
);

Predicate<Order> valid = order ->
    !order.id().isBlank()
    && !order.customerId().isBlank()
    && order.amountCents() >= 0;
```

Ví dụ uppercase customerId chỉ đúng nếu hợp đồng định danh không phân biệt hoa/thường. Nếu ID phân biệt hoa/thường, hãy giữ nguyên case và chuẩn hóa theo contract của nguồn dữ liệu.

Các hàm nhỏ có thể được ghép bằng `compose` hoặc `andThen`:

- `f.andThen(g)` thực hiện f trước rồi g;
- `f.compose(g)` thực hiện g trước rồi f.

Tên biến và kiểu input/output giúp xác định thứ tự. Không nên ghép các bước có contract không tương thích chỉ bằng cast hoặc object tổng quát.

### Composition cần giữ thứ tự nghiệp vụ

Normalize trước validate có thể khác validate trước normalize. Ví dụ chuỗi chỉ chứa khoảng trắng sau trim trở thành chuỗi rỗng. Nếu validate trước trim, bản ghi có thể vượt qua kiểm tra không đúng.

```mermaid
flowchart LR
    I["Raw input"] --> N["Normalize"]
    N --> V["Validate"]
    V --> T["Transform"]
    T --> O["Output"]
```

Thứ tự là một phần của semantics, nên cần được đặt tên và kiểm thử như một pipeline hoàn chỉnh.

## 5. Cấu hình tường minh và bất biến

Nếu cùng transformation được dùng trong nhiều graph với threshold khác nhau, hãy truyền config thay vì đọc biến môi trường bên trong từng event:

```java
import java.math.BigDecimal;
import java.util.Objects;

record PricingConfig(
    BigDecimal discountRate,
    long minimumAmountCents,
    String currency
) {
    PricingConfig {
        Objects.requireNonNull(discountRate);
        Objects.requireNonNull(currency);
        if (discountRate.signum() < 0
                || discountRate.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException("discountRate must be in [0, 1]");
        }
        if (minimumAmountCents < 0) {
            throw new IllegalArgumentException("minimumAmountCents must be >= 0");
        }
    }
}
```

Transformation nhận config rõ ràng:

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.function.Function;

record PricedOrder(String orderId, long amountCents, String currency) {}

static Function<Order, PricedOrder> pricing(PricingConfig config) {
    return order -> {
        if (order.amountCents() < config.minimumAmountCents()) {
            throw new IllegalArgumentException("amount below configured minimum");
        }
        BigDecimal amount = BigDecimal.valueOf(order.amountCents());
        long discounted = amount
            .multiply(BigDecimal.ONE.subtract(config.discountRate()))
            .setScale(0, RoundingMode.HALF_UP)
            .longValueExact();
        return new PricedOrder(order.id(), discounted, config.currency());
    };
}
```

Config bất biến giúp mỗi graph có một bộ quy tắc ổn định. Nếu cần thay đổi cấu hình khi job đang chạy, hãy dùng cơ chế versioned config/update có đồng bộ; không thay field mutable tùy tiện giữa lúc các worker đang xử lý.

### Config version là một phần của lineage

Khi kết quả phụ thuộc discount rate hoặc rule set, log/metric nên nhận diện config version. Khi replay dữ liệu lịch sử, phải biết dùng config version gốc hay version mới theo yêu cầu nghiệp vụ. Không mặc định replay luôn dùng cấu hình hiện tại.

## 6. Inject service thay vì giấu lời gọi bên trong hàm

Một transformation có thể cần tra cứu customer hoặc product. Thay vì gọi static client bên trong lambda, khai báo interface:

```java
import java.util.concurrent.CompletionStage;

record CustomerProfile(String customerId, String tier) {}
record EnrichedOrder(
    String id, String customerId, long amountCents, String tier
) {}

interface CustomerDirectory {
    CompletionStage<CustomerProfile> findById(String customerId);
}
```

Operator nhận dependency qua constructor:

```java
import java.util.Objects;
import java.util.concurrent.CompletionStage;

final class CustomerEnricher {
    private final CustomerDirectory directory;

    CustomerEnricher(CustomerDirectory directory) {
        this.directory = Objects.requireNonNull(directory);
    }

    CompletionStage<EnrichedOrder> enrich(Order order) {
        return directory.findById(order.customerId())
            .thenApply(profile -> new EnrichedOrder(
                order.id(),
                order.customerId(),
                order.amountCents(),
                profile.tier()
            ));
    }
}
```

Ở graph construction, dependency được nối rõ:

```java
CustomerDirectory productionDirectory = createCustomerDirectory(clientConfig);
CustomerEnricher enricher = new CustomerEnricher(productionDirectory);
```

Trong test, có thể inject fake directory trả về profile cố định. Transformation vẫn dùng cùng logic, không cần mở network hoặc dựng database.

### Dependency injection không phải service locator

Dependency injection đưa dependency vào operator qua constructor/factory/parameter. Service locator để operator tự tìm dependency từ một registry toàn cục khi chạy.

Khác biệt quan trọng là chữ ký constructor cho thấy operator cần gì. Khi dependency bị ẩn trong locator, graph builder không thể dễ dàng kiểm tra hoặc thay thế nó.

## 7. Tránh các dạng dependency ẩn

Các mẫu sau làm hành vi transformation khó dự đoán:

| Mẫu ẩn | Vấn đề | Cách thay thế |
| --- | --- | --- |
| Static mutable config | Test và graph ảnh hưởng lẫn nhau | Immutable config truyền lúc tạo graph |
| Singleton service lookup | Dependency không xuất hiện trong API | Constructor injection qua interface |
| Đọc environment trong map | Kết quả phụ thuộc process environment | Đọc env ở composition root, parse thành config |
| Gọi system clock trực tiếp | Replay và test khó tái lập | Inject Clock hoặc truyền event time |
| Random toàn cục | Cùng input không còn deterministic | Inject RandomGenerator/seed rõ ràng |
| ThreadLocal context | Context phụ thuộc thread scheduling | Truyền metadata/context tường minh |
| Closure capture mutable variable | Hành vi đổi sau khi graph được tạo | Capture immutable snapshot hoặc parameter |
| Gọi database trong hàm normalize | Pure step bị gắn với I/O | Tách enrich operator và khai báo service |

### Ví dụ dependency ẩn

```java
// Tránh: cấu hình và service không thể thấy từ chữ ký.
static final CustomerClient CLIENT = GlobalServices.customerClient();

static EnrichedOrder transform(Order order) {
    BigDecimal rate = new BigDecimal(System.getenv("DISCOUNT_RATE"));
    CustomerProfile profile = CLIENT.find(order.customerId());
    return applyRules(order, profile, rate);
}
```

Với cách viết này, test phải thay global service/environment hoặc chạy trong process được cấu hình đặc biệt. Replay cùng event ở môi trường khác có thể tạo kết quả khác.

Hãy tách phần đọc cấu hình và tạo client ra composition root; operator nhận config/service qua constructor. Phần thuần như applyRules có thể nhận order, profile và rate trực tiếp.

## 8. Closure và lambda: capture có kiểm soát

Lambda hữu ích để định nghĩa transformation nhỏ. Nhưng lambda có thể capture biến từ scope bên ngoài, vì vậy cần phân biệt capture immutable với capture mutable.

Capture một giá trị bất biến:

```java
PricingConfig config = loadAndValidateConfig();
Function<Order, PricedOrder> transform = pricing(config);
```

Ở đây config là snapshot bất biến được xác định khi graph được tạo.

Capture một tham chiếu mutable:

```java
AtomicReference<PricingConfig> currentConfig = new AtomicReference<>(initialConfig);

Function<Order, PricedOrder> transform =
    order -> priceUsing(order, currentConfig.get());
```

Hành vi của transform thay đổi theo thời điểm event chạy. Điều này có thể là yêu cầu hợp lệ cho dynamic configuration, nhưng update cần có version, consistency policy và observability. Nếu không, hai worker xử lý cùng event có thể dùng hai config khác nhau.

### Khi nào nên dùng class thay cho lambda?

Dùng lambda khi logic ngắn, không có lifecycle phức tạp và dependency rõ từ scope tạo ra. Dùng class/factory khi cần:

- Nhiều dependency;
- Validation cấu hình;
- Lifecycle open/close;
- State hoặc resource cần giải phóng;
- Metric, tracing hoặc retry policy;
- API có tên để đọc graph rõ ràng.

Tên operator như `NormalizeCustomer` hoặc `EnrichOrder` giúp log và execution plan dễ hiểu hơn lambda vô danh.

## 9. Tái sử dụng definition nhưng tạo instance đúng lifecycle

Một transformation factory có thể dùng chung logic tạo operator:

```java
interface OperatorFactory<I, O> {
    java.util.function.Function<I, O> create(OperatorConfig config);
}
```

Runtime có thể gọi factory một lần cho mỗi task/subtask để tạo instance riêng. Với stateful operator, factory nên tạo state gắn với state backend/context của task đó.

```mermaid
flowchart TD
    F["Reusable operator factory"] --> A["Create task instance A"]
    F --> B["Create task instance B"]
    A --> SA[("State A")]
    B --> SB[("State B")]
```

Không chia sẻ mutable map/counter giữa các instance trừ khi thiết kế đã xác định rõ concurrency, consistency, recovery và ownership của state đó.

### Stateless và stateful reuse

| Loại | Có thể chia sẻ gì? | Điều cần giữ |
| --- | --- | --- |
| Pure stateless function | Function/definition | Input không bị mutate; dependency/config bất biến |
| Configured stateless operator | Definition hoặc factory; instance tùy thread-safety | Config snapshot và dependency lifecycle |
| Stateful keyed operator | Logic/factory | State tách theo key group/task và được checkpoint |
| External resource operator | Factory/definition | Mỗi instance có client/resource theo lifecycle và giới hạn connection |
| Sink | Sink contract/factory | Transaction, idempotency và ownership output |

Nếu một object stateless nhưng chứa HTTP client thread-safe, có thể chia sẻ client theo thiết kế. Nếu object chứa mutable buffer không thread-safe, phải tạo instance riêng hoặc đồng bộ hóa có chủ đích. Quyết định phải dựa trên contract của dependency, không dựa vào tên class.

## 10. Stateful transformation: tái sử dụng logic, cô lập state

Một stateful transformation giữ thông tin qua nhiều event. Ví dụ:

- Tổng doanh thu theo customer;
- Số lần đăng nhập thất bại trong một khoảng thời gian;
- Tập event ID đã xử lý;
- Window buffer để join hai stream;
- Trạng thái của một workflow.

State là dependency quan trọng và phải có owner, key, lifecycle, checkpoint/restore semantics rõ ràng.

### Tách quy tắc cập nhật khỏi state storage

Có thể biểu diễn quy tắc cập nhật như một hàm thuần:

\[
update : (State, Event, Config) \rightarrow (NewState, Outputs)
\]

Runtime cung cấp state hiện tại và lưu state mới. Cách tách này giúp tái sử dụng thuật toán mà không buộc nhiều task chia sẻ một map mutable:

```java
record AccountState(long balanceCents, long version) {}
record BalanceEvent(String accountId, long deltaCents) {}
record StateUpdate(AccountState state, boolean accepted) {}

final class BalanceRules {
    static StateUpdate apply(
        AccountState current,
        BalanceEvent event
    ) {
        long nextBalance = Math.addExact(
            current.balanceCents(), event.deltaCents()
        );
        if (nextBalance < 0) {
            return new StateUpdate(current, false);
        }
        return new StateUpdate(
            new AccountState(nextBalance, current.version() + 1),
            true
        );
    }
}
```

Ví dụ trên chỉ mô tả logic update. Runtime phải bảo đảm đọc/ghi state theo đúng key và semantics concurrency; việc cộng version phải có chính sách overflow và version source rõ ràng trong hệ thống thực.

Trong xử lý song song, phép đọc state, áp dụng quy tắc và ghi state mới phải atomic theo key hoặc được bảo vệ bằng cơ chế concurrency của runtime. Chỉ tách logic thành hàm thuần không tự tạo ra tính nguyên tử cho state backend.

### Không dùng static map làm keyed state

Một static map có thể tồn tại lâu hơn task, không tự động checkpoint và có thể bị nhiều thread cập nhật đồng thời. Khi worker restart hoặc rescale, state không đi theo key group đúng cách.

Hãy dùng state API của runtime hoặc một state store có transaction/ownership được xác định. Logic update có thể dùng chung; state storage và state instance phải tuân theo lifecycle của task.

### Stateful operator cần contract lifecycle

Một operator stateful nên làm rõ:

- State key và partitioning key;
- Cách khởi tạo state;
- Cách cập nhật và xử lý event trùng;
- Snapshot/restore;
- TTL và cleanup;
- Cách xử lý schema evolution;
- Hành vi khi state backend lỗi;
- Quy tắc rescale và chuyển ownership.

Nếu những điều này bị giấu trong singleton hoặc biến static, graph builder và runtime khó bảo đảm recovery đúng.

## 11. Side effect phải hiện rõ ở ranh giới

Pure transformation có thể được gọi lại mà không tạo thay đổi bên ngoài. Ghi database, gửi message, gọi API thanh toán hoặc phát email là side effect; cần biểu diễn như một operator/port riêng trong graph.

```mermaid
flowchart LR
    I["Input"] --> T["Pure transformations"]
    T --> V["Validated command"]
    V --> S["Explicit sink / side effect"]
    S --> O["Acknowledgement or result"]
```

Nếu một hàm tên `normalizeOrder` âm thầm gọi database, người dùng graph khó biết node đó cần network, có timeout, retry hoặc transaction. Tách bước `enrichOrder` hoặc `writeOrder` làm dependency và failure policy hiển thị rõ.

### Side effect không nên nằm trong map thuần

Một operator map có thể được runtime retry hoặc replay sau checkpoint. Nếu map vừa tính output vừa gửi email, event replay có thể gửi email lần nữa. Tách computation khỏi side effect giúp áp dụng idempotency, transaction hoặc outbox ở đúng ranh giới.

### Ghi output theo hợp đồng

Sink nên công bố:

- Destination và quyền truy cập;
- Append, upsert hay delete semantics;
- Idempotency key hoặc transaction ID;
- Retryable/permanent error classification;
- Timeout/deadline;
- Commit/ack behavior;
- DLQ hoặc reconciliation policy.

Không nên dùng một interface chung mơ hồ để che giấu việc sink nào ghi vào đâu hoặc có semantics gì.

### Outbox khi cần phối hợp database và message broker

Nếu một transaction cần cập nhật database và phát message, transactional outbox có thể ghi business change cùng outbox row trong một transaction database. Một publisher riêng đọc outbox và phát message theo idempotency key. Cách này không làm hai hệ thống thành một transaction nguyên tử, nhưng giúp không mất ý định phát message khi database commit thành công.

## 12. Dựng graph tại composition root

Composition root là nơi cấu hình ứng dụng, tạo client, đọc config và kết nối các operator thành graph. Đây là vị trí phù hợp để dependency được nhìn thấy tập trung.

```mermaid
flowchart TD
    C["Composition root"] --> CFG["Validated immutable config"]
    C --> DEP["Explicit service adapters"]
    C --> F["Operator factories"]
    CFG --> G["Dataflow graph"]
    DEP --> G
    F --> G
    G --> R["Runtime execution"]
```

Ví dụ:

```java
PricingConfig pricingConfig = loadPricingConfig(environment);
CustomerDirectory customerDirectory = createCustomerDirectory(clientSettings);
OrderPipelineFactory factory =
    new OrderPipelineFactory(pricingConfig, customerDirectory);

DataflowGraph graph = new DataflowGraph();
graph.source(orderSource)
    .map("normalize-order", OrderTransforms::normalize)
    .map("validate-and-price", factory::price)
    .mapAsync("enrich-customer", factory::enrich)
    .sink("orders-output", orderSink);
```

Đây là pseudocode mô tả cách lắp graph; tên API builder phụ thuộc framework. Ý chính là config và adapter được tạo ở một nơi rồi truyền tới factory/operator. Transformation không tự tìm dependency từ môi trường khi nhận event.

### Graph metadata nên hiển thị dependency

Mỗi node có thể khai báo:

| Metadata | Mục đích |
| --- | --- |
| Stable operator name/ID | Log, metric, checkpoint mapping và lineage |
| Input/output schema | Kiểm tra tương thích giữa các cạnh |
| Config version | Biết quy tắc nào tạo ra output |
| Required services | Nhận biết dependency ngoài và quyền truy cập |
| State descriptor | Key, state schema, TTL và checkpoint |
| Side-effect contract | Sink/destination, transaction và idempotency |
| Execution policy | Executor, concurrency, timeout và retry |
| Error policy | Reject, retry, DLQ hoặc fail task |

Tên node không nên chỉ là tên lambda vô danh. Tên ổn định giúp so sánh execution plan và metric qua các lần deploy.

## 13. Tái sử dụng subgraph và chia sẻ kết quả

Một pipeline con có thể được đóng gói thành graph fragment/factory:

```text
RawOrder
  -> Normalize
  -> Validate
  -> Price
  -> PricedOrder
```

Graph bán hàng và graph phân tích có thể dùng chung fragment này với cùng config version. Mỗi graph vẫn cần tạo operator instance và dependency theo lifecycle của chính nó.

### Shared subgraph khác với copy code

Có hai cách dùng lại:

1. **Reuse definition:** cùng một transformation/factory được lắp ở nhiều graph; mỗi graph có node instance riêng.
2. **Share computed stream:** một upstream node thực sự phát một stream được nhiều downstream consumer dùng chung.

Hai cách có semantics khác nhau. Share computed stream có thể tiết kiệm CPU nhưng cần xác định buffering, fan-out, backpressure, retention và hành vi khi một consumer chậm.

### Fan-out không tự động có nghĩa tính một lần

```mermaid
flowchart TD
    S["Source"] --> N["Normalize once in shared node"]
    N --> A["Analytics branch"]
    N --> B["Operational branch"]
```

Graph trên thể hiện một node upstream có hai downstream edge. Runtime có thể buffer, multicast hoặc materialize theo cách riêng. Một graph khác có hai bản sao node normalize có thể tính hai lần. Không nên giả định optimizer tự chia sẻ computation nếu framework không cam kết.

Khi share stream, cần trả lời:

- Consumer nào được quyền backpressure upstream?
- Một consumer chậm có làm chậm tất cả consumer không?
- Có buffer riêng theo nhánh hay không?
- Nếu một nhánh fail, nhánh còn lại có tiếp tục không?
- Có cần durable materialization để replay độc lập không?
- Ordering và delivery semantics có được giữ cho từng nhánh không?

### Không share mutable operator instance chỉ để tiết kiệm object

Nếu một operator có state hoặc không thread-safe, share instance giữa nhiều graph/task có thể tạo race condition và trộn state. Tái sử dụng factory thường an toàn hơn chia sẻ object đang chạy.

## 14. Context dữ liệu phải tường minh và có kiểu

Một transformation đôi khi cần event cùng metadata như event time, tenant, trace ID hoặc schema version. Có thể truyền chúng trong một record context có kiểu:

```java
import java.time.Instant;

record EventContext(
    String tenantId,
    Instant eventTime,
    String traceId,
    int schemaVersion
) {}

record ContextualEvent<T>(EventContext context, T value) {}
```

Context dữ liệu là một phần của input contract. Nó khác với dependency như HTTP client hoặc database connection. Không nên nhét cả service, config, clock và arbitrary object vào một `Map<String, Object>` chung rồi gọi đó là context.

### Phân biệt ba nhóm

- **Event data:** giá trị nghiệp vụ được xử lý và có thể phát lại;
- **Event metadata:** key, event time, tenant, trace, schema version;
- **Execution dependency:** client, executor, state backend, metric registry.

Event data/metadata thường đi theo record hoặc envelope. Execution dependency thường được inject vào operator lúc graph được tạo.

### Tránh context phình to

Nếu mọi hàm đều nhận một context khổng lồ, dependency vẫn bị che khuất vì không biết hàm thực sự dùng field nào. Hãy tạo type nhỏ theo nhu cầu, ví dụ `PricingContext` chỉ chứa pricing config/version; `EnrichmentContext` chỉ chứa customer lookup contract.

## 15. Bất đồng bộ mà vẫn thấy rõ executor và dependency

Transformation bất đồng bộ có thể trả `CompletionStage<O>` hoặc `Publisher<O>` thay vì output ngay. Nhưng executor, scheduler, concurrency limit và external service vẫn là dependency.

Ví dụ dùng `CompletableFuture`:

```java
CompletionStage<EnrichedOrder> enrich(
    Order order,
    CustomerDirectory directory,
    Executor executor
) {
    return directory.findById(order.customerId())
        .thenApplyAsync(
            profile -> toEnrichedOrder(order, profile),
            executor
        );
}
```

Executor được truyền rõ ràng. Nếu bỏ tham số executor và dùng overload mặc định, continuation có thể chạy trên common ForkJoinPool hoặc thread hoàn thành stage trước đó; điều đó có thể làm concurrency và resource usage khó quan sát.

### Không tạo executor mới cho từng event

Executor thường có lifecycle ở cấp application/operator. Tạo thread pool cho từng event có thể làm cạn thread và khiến shutdown khó kiểm soát. Hãy inject executor được quản lý, đặt giới hạn thread/queue và đóng nó theo lifecycle ứng dụng.

### CompletableFuture không tự cung cấp backpressure

Một pipeline có thể tạo hàng triệu future nếu upstream phát nhanh hơn downstream hoàn thành. Cần giới hạn số request in-flight, dùng semaphore/bulkhead hoặc chuyển sang Reactive Streams với demand/backpressure được quản lý.

Với Reactive Streams, subscription/request/cancel là một phần contract. Operator có thể cần giới hạn prefetch, buffer và concurrency. Không nên bọc một nguồn vô hạn bằng danh sách future không giới hạn.

### Timeout và retry cũng là dependency/policy

Timeout, retry count, backoff, scheduler và idempotency policy cần được khai báo. Không đặt retry ẩn trong từng transformation nếu graph cần quan sát hoặc phối hợp retry ở cấp task.

## 16. Hợp đồng transformation phải nói rõ semantics

Một transformation dùng lại giữa nhiều graph cần một contract ổn định. Chỉ ghi kiểu Java input/output là chưa đủ:

| Thuộc tính | Điều cần xác định |
| --- | --- |
| Input schema | Field bắt buộc, nullable, format, schema version |
| Output schema | Field được tạo/loại bỏ, compatibility và nullability |
| Determinism | Cùng input/config có cho cùng output không? |
| Ordering | Có phụ thuộc thứ tự event hoặc ordering upstream không? |
| Thread safety | Có thể gọi đồng thời trên cùng instance không? |
| Mutation | Có mutate input hoặc output object không? |
| State | Có state không, owner và checkpoint semantics là gì? |
| Side effect | Có gọi service/ghi output không? Có idempotent không? |
| Error behavior | Reject, retryable failure hay task failure? |
| Configuration | Config fields, defaults và version nào ảnh hưởng kết quả? |

Contract giúp graph builder biết có thể ghép node nào, optimizer được phép rewrite gì và runtime cần đảm bảo điều kiện nào.

### Không dùng null để mã hóa mọi trạng thái

Nếu một record không hợp lệ, không tìm thấy reference hoặc dependency tạm thời unavailable, đừng trả null cho cả ba trường hợp. Dùng kết quả có kiểu để caller phân biệt:

```java
sealed interface TransformResult<T>
    permits Success, Rejected, Retryable {
}

record Success<T>(T value) implements TransformResult<T> {}
record Rejected<T>(String code, String reason)
    implements TransformResult<T> {}
record Retryable<T>(String code, String reason)
    implements TransformResult<T> {}
```

Đây là mô hình kết quả minh họa. Trong ứng dụng thực, có thể dùng sealed hierarchy, error channel của framework hoặc type tương đương. Lỗi lập trình ngoài dự kiến vẫn cần được báo lên supervision policy thay vì biến thành một record reject vô danh.

## 17. Version hóa transformation và config

Khi transformation được tái sử dụng ở nhiều graph, thay đổi logic có thể ảnh hưởng dữ liệu và state đã tạo bởi phiên bản trước.

Nên quản lý:

- Transformation name và version;
- Input/output schema version;
- Config version;
- Reference data version nếu lookup ảnh hưởng output;
- State schema version;
- Error policy và side-effect contract;
- Ngày hiệu lực nếu quy tắc nghiệp vụ có thời điểm áp dụng.

Ví dụ, phép tính giá phiên bản 2 thay đổi cách làm tròn. Replay event cũ bằng version 2 có thể tạo giá khác version 1. Cần quyết định replay theo logic gốc hay logic mới và lưu metadata đủ để giải thích kết quả.

### Thay đổi tương thích

| Thay đổi | Tác động cần kiểm tra |
| --- | --- |
| Thêm field output optional | Consumer cũ có bỏ qua field mới an toàn không? |
| Đổi tên/xóa field | Consumer, schema registry và state migration |
| Thay normalization | Join key, dedup key và partition mapping |
| Thay default config | Replay và kết quả của graph khác nhau |
| Thay service contract | Timeout, retry, auth và error mapping |
| Thay state layout | Checkpoint restore, rescale và migration |

Không nên cập nhật một transformation dùng chung rồi giả định mọi graph có thể nâng cấp đồng thời. Dùng version rõ ràng hoặc rollout có kiểm soát khi consumer chưa cùng nhịp.

## 18. Ví dụ Java 17 hoàn chỉnh: pipeline đơn hàng có dependency tường minh

Ví dụ dưới đây ghép pure transformation với một dependency tra cứu customer bất đồng bộ. Config và executor được truyền khi tạo pipeline; service được khai báo qua interface.

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Objects;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;
import java.util.concurrent.Executor;

public class ReusableOrderPipeline {
    record RawOrder(
        String id,
        String customerId,
        long amountCents
    ) {}

    record Order(
        String id,
        String customerId,
        long amountCents
    ) {}

    record PricedOrder(
        String id,
        String customerId,
        long amountCents,
        String currency
    ) {}

    record CustomerProfile(String customerId, String tier) {}

    record EnrichedOrder(
        String id,
        String customerId,
        long amountCents,
        String currency,
        String customerTier
    ) {}

    record PricingConfig(
        BigDecimal discountRate,
        long minimumAmountCents,
        String currency
    ) {
        PricingConfig {
            Objects.requireNonNull(discountRate);
            Objects.requireNonNull(currency);
            if (discountRate.signum() < 0
                    || discountRate.compareTo(BigDecimal.ONE) > 0) {
                throw new IllegalArgumentException(
                    "discountRate must be between 0 and 1"
                );
            }
            if (minimumAmountCents < 0 || currency.isBlank()) {
                throw new IllegalArgumentException("invalid pricing config");
            }
        }
    }

    interface CustomerDirectory {
        CompletionStage<CustomerProfile> findById(String customerId);
    }

    static final class OrderTransforms {
        static Order normalize(RawOrder raw) {
            Objects.requireNonNull(raw);
            String id = Objects.requireNonNull(raw.id()).trim();
            String customerId = Objects.requireNonNull(raw.customerId())
                .trim().toUpperCase(Locale.ROOT);
            return new Order(id, customerId, raw.amountCents());
        }

        static void validate(Order order, PricingConfig config) {
            if (order.id().isBlank() || order.customerId().isBlank()) {
                throw new IllegalArgumentException("missing order identity");
            }
            if (order.amountCents() < config.minimumAmountCents()) {
                throw new IllegalArgumentException("amount below minimum");
            }
        }

        static PricedOrder price(Order order, PricingConfig config) {
            BigDecimal amount = BigDecimal.valueOf(order.amountCents());
            long discounted = amount
                .multiply(BigDecimal.ONE.subtract(config.discountRate()))
                .setScale(0, RoundingMode.HALF_UP)
                .longValueExact();
            return new PricedOrder(
                order.id(),
                order.customerId(),
                discounted,
                config.currency()
            );
        }
    }

    static final class Pipeline {
        private final PricingConfig config;
        private final CustomerDirectory directory;
        private final Executor cpuExecutor;

        Pipeline(
            PricingConfig config,
            CustomerDirectory directory,
            Executor cpuExecutor
        ) {
            this.config = Objects.requireNonNull(config);
            this.directory = Objects.requireNonNull(directory);
            this.cpuExecutor = Objects.requireNonNull(cpuExecutor);
        }

        CompletionStage<EnrichedOrder> process(RawOrder raw) {
            CompletableFuture<PricedOrder> prepared =
                CompletableFuture.supplyAsync(() -> {
                    Order order = OrderTransforms.normalize(raw);
                    OrderTransforms.validate(order, config);
                    return OrderTransforms.price(order, config);
                }, cpuExecutor);

            return prepared.thenCompose(priced ->
                directory.findById(priced.customerId())
                    .thenApplyAsync(profile -> new EnrichedOrder(
                        priced.id(),
                        priced.customerId(),
                        priced.amountCents(),
                        priced.currency(),
                        profile.tier()
                    ), cpuExecutor)
            );
        }
    }

    static Pipeline create(
        PricingConfig config,
        CustomerDirectory directory,
        Executor cpuExecutor
    ) {
        return new Pipeline(config, directory, cpuExecutor);
    }
}
```

Điểm cần quan sát:

- `OrderTransforms` chỉ nhận dữ liệu và config; không truy cập network hoặc global state.
- Ví dụ uppercase customerId giả định ID không phân biệt hoa/thường; với ID phân biệt hoa/thường, phải bỏ bước uppercase và dùng đúng quy tắc equality của domain.
- `CustomerDirectory` làm rõ external lookup và trả `CompletionStage`.
- `Pipeline` nhận config, service và executor qua constructor.
- `create` là factory có thể được gọi khi graph được dựng; runtime có thể tạo pipeline instance theo task lifecycle.
- `thenCompose` nối stage bất đồng bộ mà không tạo CompletionStage lồng nhau.
- Executor được chỉ định cho bước CPU; directory adapter chịu trách nhiệm thực thi I/O theo contract của nó.

Trong production, cần thêm timeout, retry budget, concurrency limit, tracing và error mapping theo contract. Nếu pipeline được chạy ở nhiều task, hãy xác định directory adapter có thread-safe và có giới hạn connection phù hợp hay không.

### Dùng fake dependency để kiểm thử

```java
PricingConfig config = new PricingConfig(
    new BigDecimal("0.10"),
    100L,
    "VND"
);

CustomerDirectory fakeDirectory = customerId ->
    CompletableFuture.completedFuture(
        new CustomerProfile(customerId, "GOLD")
    );

Executor directExecutor = Runnable::run;
Pipeline pipeline = Pipeline.create(config, fakeDirectory, directExecutor);

EnrichedOrder result = pipeline.process(
    new RawOrder(" O-1 ", " c-7 ", 1000L)
).toCompletableFuture().join();

// result.customerId() == "C-7"
// result.amountCents() == 900
// result.customerTier() == "GOLD"
```

Đây là đoạn kiểm thử minh họa dùng fake dependency và direct executor để kết quả xác định. Test thực tế nên kiểm tra cả invalid input, lookup failure, timeout và cancellation.

## 19. Kiểm thử transformation và graph composition

Một chiến lược kiểm thử tốt đi từ hàm nhỏ tới graph hoàn chỉnh:

| Loại kiểm thử | Phạm vi | Ví dụ |
| --- | --- | --- |
| Unit test pure function | Input/config/output | Normalize, validate, price |
| Boundary test | Null, empty, overflow, malformed input | ID rỗng, amount âm |
| Dependency contract test | Adapter/service behavior | Timeout, not found, rate limit |
| Operator lifecycle test | Open/process/snapshot/restore/close | State khôi phục đúng |
| Graph integration test | Wiring và edge semantics | Normalize trước validate; branch output |
| Concurrency test | Thread safety và state ownership | Nhiều task xử lý đồng thời |
| Replay test | Determinism/idempotency | Cùng event được phát lại |
| Compatibility test | Schema/config/state version | Restore checkpoint cũ |

### Kiểm thử composition

Không chỉ test từng hàm độc lập. Một lỗi phổ biến là mỗi transformation đúng nhưng thứ tự ghép sai. Ví dụ:

- Trim sau validation thay vì trước validation;
- Enrich trước filter khiến gọi service cho event sẽ bị loại;
- Ghi sink trước khi kiểm tra business rule;
- Dùng config version khác giữa hai nhánh của cùng graph.

Graph test nên xác minh thứ tự node, số lần gọi dependency và kết quả cuối.

### Property-based tests

Với normalization, có thể kiểm tra tính idempotent:

\[
normalize(normalize(x)) = normalize(x)
\]

Với pure transformation, cùng input/config phải cho output bằng nhau. Với partitioner, cùng key và partition count phải luôn ra cùng partition trong cùng version contract. Property test giúp phát hiện trường hợp biên mà ví dụ cố định bỏ sót.

### Kiểm thử dependency ẩn

Một cách kiểm tra thiết kế là tạo operator trong test mà không có environment/global service. Nếu không thể khởi tạo khi chưa dựng toàn bộ application, có thể dependency đang bị ẩn. Fake implementation giúp kiểm thử hành vi mà không gọi hệ thống bên ngoài.

## 20. Quan sát và lineage của transformation tái sử dụng

Khi một transformation được dùng ở nhiều graph, metric cần cho biết instance nào đang chạy với config và dependency nào.

Nên ghi nhận:

- Stable operator name/ID và graph/job ID;
- Transformation version và config version;
- Input/output schema version;
- Input/output record count;
- Processing latency và failure count;
- External dependency latency, timeout và retry;
- State size, checkpoint/restore duration nếu stateful;
- Queue occupancy, in-flight count và backpressure;
- Trace/correlation ID qua các nhánh graph.

Không ghi secret, token hoặc raw payload nhạy cảm vào log để chứng minh dependency. Ghi service name, config version và correlation metadata là đủ cho phần lớn chẩn đoán.

### Một definition có thể có nhiều instance metric

Ví dụ `NormalizeOrder` được dùng trong graph A và graph B. Dashboard cần phân biệt:

```text
transformation=NormalizeOrder
version=2
graph=orders-realtime
operator_instance=normalize-3

transformation=NormalizeOrder
version=2
graph=orders-analytics
operator_instance=normalize-1
```

Nhờ vậy, có thể biết cùng definition nhưng workload hoặc config khác nhau đang tạo ra hành vi khác nhau ở graph nào.

## 21. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Đọc config global trong transformation | Test/replay phụ thuộc môi trường | Inject immutable config |
| Gọi service locator từ lambda | Dependency bị ẩn | Constructor/factory injection |
| Capture mutable config trong closure | Cùng event có thể cho kết quả khác theo thời điểm | Snapshot config/version hoặc dynamic update protocol |
| Chia sẻ stateful instance giữa worker | Race condition và trộn state | Factory tạo instance theo task/key ownership |
| Dùng static map làm keyed state | Không checkpoint/rescale đúng | State backend/runtime state API |
| Đặt side effect trong pure map | Replay có thể lặp side effect | Tách sink/port và dùng idempotency/transaction |
| Dùng context Map<String,Object> | API không rõ dependency và kiểu dữ liệu | Context record nhỏ, typed |
| Dùng common pool mặc định mà không chủ ý | Khó kiểm soát concurrency và latency | Inject executor/scheduler |
| Tạo thread pool cho mỗi event | Thread/resource exhaustion | Quản lý executor theo application/operator lifecycle |
| Tạo future không giới hạn | Queue và memory tăng | Bounded concurrency hoặc Reactive Streams backpressure |
| Chỉ test transformation riêng lẻ | Không phát hiện sai thứ tự composition | Graph integration test |
| Thay logic mà không version | Replay và state migration khó giải thích | Version transformation/config/schema |
| Dùng lambda vô danh cho node quan trọng | Log/metric khó truy vết | Đặt operator name và metadata ổn định |

## 22. Bài tập tự kiểm tra

**Câu 1.** Một hàm normalize gọi static CustomerClient để lấy tên khách hàng. Dependency nào đang bị ẩn và nên thiết kế lại ra sao?

*Đáp án:* CustomerClient là external dependency. Tách lookup thành interface được inject vào operator enrich; giữ normalize là pure transformation.

**Câu 2.** Hai graph dùng cùng logic tính giá nhưng có discount rate khác nhau. Có cần copy code không?

*Đáp án:* Không. Dùng cùng transformation definition/factory với hai immutable config instance và ghi nhận config version.

**Câu 3.** Có nên chia sẻ cùng một stateful operator instance giữa 8 worker để tránh tạo nhiều object?

*Đáp án:* Không mặc định. Mỗi task/partition cần state ownership và lifecycle riêng; chia sẻ instance mutable có thể gây race và làm checkpoint sai.

**Câu 4.** Vì sao side effect như gửi email không nên nằm trong map được runtime replay?

*Đáp án:* Map có thể chạy lại sau failure/checkpoint recovery. Side effect có thể bị thực hiện nhiều lần; cần sink boundary với idempotency/outbox/transaction.

**Câu 5.** Lambda capture một AtomicReference config đang được cập nhật. Điều gì cần được xác định?

*Đáp án:* Update visibility, version, thời điểm hiệu lực và consistency giữa worker. Nếu cần kết quả ổn định, capture immutable config snapshot.

**Câu 6.** CompletableFuture pipeline tạo quá nhiều request đang chờ. Vì sao inject executor vẫn chưa đủ?

*Đáp án:* Executor điều khiển thread nhưng không tự giới hạn demand/in-flight work. Cần bounded concurrency, queue limit, semaphore hoặc Reactive Streams backpressure.

## Ghi nhớ

**Tái sử dụng logic nhưng giữ dependency hiển thị.** Pure transformation nên nhận input và config tường minh; service được inject qua interface; stateful operator có owner/lifecycle/checkpoint riêng; side effect được đặt ở sink boundary. Factory giúp tạo operator instance đúng phạm vi, còn composition root kết nối config, service và graph.

Đừng để global mutable state, service locator, environment lookup hoặc closure capture làm thay đổi hành vi ngoài contract. Hãy đặt tên/version cho transformation, mô tả input/output/error/state semantics, giới hạn concurrency và kiểm thử cả node lẫn graph. Một transformation tái sử dụng tốt là transformation mà người đọc có thể biết nó cần gì, làm gì, có thể chạy lại ra sao và ai chịu trách nhiệm cho state/side effect của nó.
