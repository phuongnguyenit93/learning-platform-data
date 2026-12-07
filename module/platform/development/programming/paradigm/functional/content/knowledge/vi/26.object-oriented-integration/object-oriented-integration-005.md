# Dependency injection bằng constructor, giao diện hoặc tham số hàm

Một lớp Java hiếm khi tự mình giải quyết toàn bộ bài toán. Khi tạo hóa đơn, chương trình có thể cần lấy dữ liệu từ kho lưu trữ, chọn chính sách giảm giá, xem thời gian hiện tại, sinh mã giao dịch và gửi thông báo. Câu hỏi thiết kế là: **ai quyết định các phụ thuộc ấy đến từ đâu, và chúng được đưa vào phần xử lý như thế nào?**

Nếu phần tính tiền tự gọi `new SqlOrderRepository()`, `LocalDate.now()`, `UUID.randomUUID()` và `EmailClient.send(...)`, hành vi nghiệp vụ sẽ phụ thuộc trực tiếp vào database, đồng hồ, bộ sinh mã và giao thức mạng. Nó khó kiểm thử, khó thay nguồn dữ liệu và khó suy luận vì đầu vào thực tế không xuất hiện đầy đủ trong chữ ký.

**Dependency injection (DI)** — *tiêm phụ thuộc* — đưa những đối tượng hoặc hành vi mà một thành phần cần **từ bên ngoài vào**, thay vì để thành phần tự tìm hoặc tự tạo mọi thứ. Trong Java, các cách phổ biến là **truyền qua constructor**, **truyền một implementation thông qua giao diện** và **truyền một hàm/callback làm tham số**. Những cách này có thể phối hợp: constructor injection thường nhận đối tượng **qua kiểu interface**, còn một phương thức trong đối tượng đó vẫn có thể nhận **`Function`, `Predicate` hay `Supplier`** cho quyết định riêng từng lần gọi.

Trong module **FUNCTIONAL_PROGRAMMING**, bài học thuộc chương **Tích hợp hướng đối tượng**: làm thế nào sử dụng nguyên tắc lập trình hàm — **pure function**, dữ liệu bất biến, hàm bậc cao, hợp thành và kiểm soát side effect — trong một ứng dụng Java hướng đối tượng. DI là một công cụ tạo **ranh giới phụ thuộc rõ ràng**; nó không tự làm cho mọi đối tượng hay mọi callback trở nên thuần khiết.

Các ví dụ chính sử dụng **Java 17** và Java standard library; không cần Spring hay thư viện DI. Những đoạn code ngắn tập trung vào chữ ký là **minh họa trong ngữ cảnh**; những nhóm ví dụ nhiều lớp cần được đặt cùng package hoặc tổ chức thành các file Java theo quy tắc của compiler.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **dependency**, dữ liệu đầu vào, **dependency injection**, **inversion of control** và **dependency inversion principle**.
2. Viết **constructor injection** cho các phụ thuộc bắt buộc, giữ tham chiếu bằng `private final` và kiểm tra `null`.
3. Định nghĩa **interface như một cổng (port)** và truyền implementation phù hợp từ bên ngoài; phân biệt cách này với mẫu **interface injection** theo nghĩa hẹp.
4. Truyền quy tắc nghiệp vụ bằng `Function`, `BiFunction`, `Predicate` hoặc `Supplier`, và biết khi nào nên dùng một interface đặt tên riêng.
5. Chọn ranh giới giữa phụ thuộc **sống suốt vòng đời đối tượng** và tham số/chính sách **thay đổi theo từng lần gọi**.
6. Tiêm đồng hồ `Clock`, bộ tạo mã hoặc nguồn đọc dữ liệu để kiểm thử có thể lặp lại, thay vì dựa vào global state.
7. Thiết kế **functional core / imperative shell**, giữ logic tính toán độc lập với I/O và biểu diễn lỗi rõ ràng.
8. Tạo ứng dụng mẫu với **composition root** và kiểm thử bằng fake/stub không cần framework.
9. Nhận diện service locator, field injection ẩn, vòng phụ thuộc, mutation trong callback, race condition và lạm dụng abstraction.
10. Đánh giá các đánh đổi về vòng đời, đồng thời, checked exception, transaction, độ rõ ràng và chi phí bảo trì.

## 1. Một phụ thuộc là gì? DI khác việc truyền dữ liệu ra sao?

**Phụ thuộc** là một đối tượng, khả năng hoặc dịch vụ mà một thành phần cần để thực hiện trách nhiệm. Ví dụ:

- `OrderRepository` cung cấp khả năng đọc/lưu đơn hàng.
- `DiscountPolicy` quyết định cách tính mức giảm.
- `Clock` cung cấp thời điểm tham chiếu.
- `NotificationSender` gửi thông báo ra ngoài.
- `Supplier<UUID>` cung cấp mã mới khi tác vụ cần.

Trong khi đó, `orderId` hoặc `quantity` thường là **dữ liệu của một lời gọi cụ thể**, không phải dịch vụ dùng chung. Cả hai có thể được truyền bằng tham số Java, nhưng việc phân biệt giúp thiết kế API có ý nghĩa.

```java
// orderId là dữ liệu một lần gọi.
// repository là phụ thuộc cung cấp một khả năng.
Order findOrder(String orderId, OrderRepository repository);
```

Đoạn trên là sơ đồ chữ ký, chưa phải phương thức độc lập có phần thân. Thực tế có nhiều lựa chọn:

```java
// Phụ thuộc lâu dài: lưu trong constructor của dịch vụ.
OrderService(OrderRepository repository);

// Phụ thuộc theo từng lần gọi: truyền ở phương thức.
Order find(String orderId, OrderRepository repository);

// Hành vi theo từng lần gọi: truyền một hàm.
OrderView toView(Order order, Function<Order, String> labelRule);
```

Điểm cốt lõi là **thành phần nhận khả năng từ bên ngoài**. Nó không phải biết `new JDBCRepository(...)`, tìm một global registry hay đọc environment variable ở mọi nơi.

### 1.1. Dependency injection khác dependency inversion

Hai thuật ngữ liên quan nhưng không đồng nghĩa:

| Khái niệm | Câu hỏi nó trả lời | Ví dụ |
| --- | --- | --- |
| **Dependency injection (DI)** | Phụ thuộc được cung cấp **bằng cách nào**? | Truyền `OrderRepository` vào constructor |
| **Inversion of control (IoC)** | **Ai điều phối** việc tạo và gọi thành phần? | Phần khởi động lắp đối tượng rồi gọi use case |
| **Dependency inversion principle (DIP)** | Module cấp cao phụ thuộc vào **mức trừu tượng nào**? | `OrderService` biết `OrderRepository`, không biết JDBC cụ thể |
| **Pure function** | Kết quả có chỉ dựa vào đầu vào và không tạo hiệu ứng quan sát ngoài không? | `calculateTotal(order, discount)` |

DI có thể hỗ trợ DIP nếu phụ thuộc được biểu diễn qua giao diện/abstraction phù hợp. Nhưng **truyền trực tiếp một lớp cụ thể qua constructor vẫn là DI**, dù sự ghép nối về kiểu có thể cao hơn. Và **dùng interface không tự tạo ra DI** nếu lớp vẫn tự `new` implementation bên trong.

### 1.2. Không phải mọi thứ đều cần injection

```java
int total = Math.addExact(10, 20);
String normalized = raw.strip();
```

Các phép toán xác định, rẻ và không liên quan đến hạ tầng thường **không cần** bọc vào một interface như `AdditionService` hay `StringStripProvider` chỉ để có DI. Tập trung injection vào các **điểm thay đổi hoặc hiệu ứng**: truy cập dữ liệu, thời gian, nguồn ngẫu nhiên, network, chính sách có biến thể thực sự và các khả năng khó tái hiện trong test.

## 2. Ba cách truyền phụ thuộc: chúng không loại trừ nhau

Có ba nhóm kỹ thuật thường được nhắc đến:

| Cách | Nơi nhận | Phù hợp khi | Rủi ro cần kiểm soát |
| --- | --- | --- | --- |
| **Constructor injection** | Constructor của một đối tượng | Phụ thuộc bắt buộc, ổn định trong vòng đời đối tượng | Constructor quá nhiều tham số, vòng phụ thuộc |
| **Interface/port abstraction** | Tham số/field có **kiểu giao diện** | Cần đổi adapter, fake, nhiều implementation | Abstraction giả, quá nhiều giao diện một-phương-thức |
| **Function/method parameter injection** | Tham số của một lần gọi | Chính sách biến đổi/kiểm tra ngắn, phụ thuộc đổi theo tác vụ | Chữ ký dài, khó đặt tên vai trò, callback có hiệu ứng ẩn |

**Lưu ý thuật ngữ:** “Tiêm qua giao diện” trong thực tế Java thường nghĩa là **khai báo phụ thuộc bằng kiểu interface rồi cung cấp implementation**, ví dụ `new CheckoutService(paymentGateway)`. Đây vẫn là **constructor injection**. Ngoài ra còn có mẫu **interface injection theo nghĩa hẹp**: đối tượng đích triển khai một interface như `RequiresLogger` với phương thức `injectLogger(...)` để một bộ lắp ghép gọi sau khi tạo. Mẫu sau ít phổ biến hơn vì có thể tạo trạng thái **chưa khởi tạo đủ**; sẽ phân tích riêng ở mục 6.

### 2.1. Quyền sở hữu và vòng đời

Một phụ thuộc được lưu trong field thường sống cùng đối tượng dịch vụ. Một hàm được truyền qua phương thức có thể chỉ cần cho **một lời gọi**. Đây là khác biệt quan trọng với tài nguyên có vòng đời như database transaction hoặc file stream: **injection không tự quản lý việc mở/đóng tài nguyên**.

```text
Composition root
    |
    +-- tạo repository
    +-- tạo clock
    +-- tạo service(repository, clock)     <-- Constructor injection
    |
    +-- gọi service.execute(command,
                            discountPolicy) <-- Hàm tham số
                          |
                          +-- service gọi repository qua interface
```

## 3. Constructor injection: phụ thuộc bắt buộc xuất hiện ngay khi tạo đối tượng

Xét một dịch vụ cần đọc một khách hàng từ kho lưu trữ và xem ngày hiện tại. Thay vì tự tạo repository và đồng hồ, nó nhận hai phụ thuộc trong constructor:

```java
import java.time.Clock;
import java.time.LocalDate;
import java.util.Objects;
import java.util.Optional;

record Customer(String id, String name) {}

interface CustomerRepository {
    Optional<Customer> findById(String customerId);
}

record CustomerSummary(String id, String name, LocalDate generatedOn) {}

final class CustomerSummaryService {
    private final CustomerRepository repository;
    private final Clock clock;

    CustomerSummaryService(CustomerRepository repository, Clock clock) {
        this.repository = Objects.requireNonNull(repository, "repository");
        this.clock = Objects.requireNonNull(clock, "clock");
    }

    CustomerSummary requireSummary(String customerId) {
        Customer customer = repository.findById(customerId)
            .orElseThrow(() ->
                new IllegalArgumentException(
                    "Customer not found: " + customerId
                )
            );

        return new CustomerSummary(
            customer.id(),
            customer.name(),
            LocalDate.now(clock)
        );
    }
}
```

Từ chữ ký constructor, ta biết rõ:

1. `CustomerSummaryService` **không thể được tạo đúng hợp đồng** nếu thiếu repository hoặc clock; `Objects.requireNonNull` báo lỗi ngay khi lắp ghép.
2. `CustomerRepository` là **giao diện**, nên dịch vụ không cần biết dữ liệu đến từ SQL, file, API hay một Map in-memory.
3. `Clock` làm thời gian trở thành một phụ thuộc **có thể kiểm soát trong test**.
4. Các field `private final` giữ **liên kết tham chiếu** ổn định sau constructor. Chúng không tự chứng minh bản thân repository là immutable/thread-safe.
5. Truy vấn repository là hiệu ứng được điều phối trong service; phép tạo `CustomerSummary` là chuyển dữ liệu đơn giản không cần I/O.

### 3.1. Vì sao không tự tạo dependency trong service?

```java
// Phản mẫu có các phụ thuộc ẩn:
final class HardwiredSummaryService {
    private final JdbcCustomerRepository repository =
        new JdbcCustomerRepository(/* cấu hình thật */);

    CustomerSummary requireSummary(String id) {
        // Truy cập repository thật và đồng hồ hệ thống khi chạy.
        throw new UnsupportedOperationException(
            "Sơ đồ phản mẫu: không phải ví dụ triển khai hoàn chỉnh"
        );
    }
}
```

Đây là **sơ đồ phản mẫu**, không phải code hoàn chỉnh: `JdbcCustomerRepository` chưa được định nghĩa. Điểm cần nhận biết là service tự phụ thuộc vào một implementation cụ thể và cách lắp cấu hình của nó. Test phải dựng/giả lập hạ tầng ấy hoặc thay code production.

Constructor injection giúp chuyển quyết định đó về **nơi khởi động/lắp ghép ứng dụng**, từ đó các lớp thực hiện nghiệp vụ không cần biết cách tạo adapter.

### 3.2. Dùng một fake trong test

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.LocalDate;
import java.util.Map;
import java.util.Optional;

final class InMemoryCustomerRepository implements CustomerRepository {
    private final Map<String, Customer> data;

    InMemoryCustomerRepository(Map<String, Customer> data) {
        this.data = Map.copyOf(data);
    }

    @Override
    public Optional<Customer> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}

class CustomerSummaryTest {
    public static void main(String[] args) {
        var repo = new InMemoryCustomerRepository(
            Map.of("u-1", new Customer("u-1", "An"))
        );
        Clock fixed = Clock.fixed(
            Instant.parse("2027-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        var service = new CustomerSummaryService(repo, fixed);
        CustomerSummary result = service.requireSummary("u-1");

        if (!result.generatedOn().equals(LocalDate.of(2027, 1, 15))) {
            throw new AssertionError("Wrong date");
        }
        if (!result.name().equals("An")) {
            throw new AssertionError("Wrong customer");
        }
    }
}
```

Đoạn test **không cần database hoặc đồng hồ thật**. `Clock.fixed` giúp ngày tạo báo cáo ổn định bất kể thời điểm chạy; `Map.copyOf` tránh bị sửa thông qua dữ liệu Map nguồn, miễn là các `Customer` bất biến theo cấu trúc record được dùng ở ví dụ.

**Giới hạn:** ví dụ vẫn có hiệu ứng đọc repository trong use case và phụ thuộc thời gian vào `Clock`. Việc tiêm chúng làm phụ thuộc **hiện rõ và kiểm thử được**, không biến toàn bộ `requireSummary` thành một pure function theo nghĩa toán học.

## 4. Giao diện (port): nơi module cấp cao dừng biết chi tiết hạ tầng

Trong thiết kế theo hướng **ports and adapters** hoặc *hexagonal architecture*, một module nghiệp vụ khai báo **khả năng nó cần**, còn adapter triển khai khả năng ấy.

```text
                 Application / Domain
               +----------------------+
               |  CustomerSummary     |
               |       Service        |
               |          |           |
               |          v           |
               |   CustomerRepository |  <-- Port (interface)
               +-----------+----------+
                           ^
                           |
               +-----------+-----------+
               |                       |
         SqlCustomerRepo         InMemoryRepo
          (production)              (test)
```

Module nghiệp vụ **phụ thuộc vào abstraction** `CustomerRepository`, không trực tiếp vào adapter SQL. Trong Java, abstraction có thể là `interface` hoặc đôi khi lớp trừu tượng phù hợp.

### 4.1. Giao diện nhỏ, diễn đạt ngôn ngữ nghiệp vụ

```java
import java.util.Optional;

interface OrderLookup {
    Optional<Order> findById(String id);
}

interface OrderWriter {
    void save(Order order);
}
```

Hai cổng riêng có thể hữu ích nếu một ca sử dụng chỉ cần đọc, ca khác chỉ cần ghi. Nhưng không phải lúc nào cũng phải tạo hai giao diện: nếu mọi use case cần cùng một nhóm phương thức, một `OrderRepository` phù hợp có thể đơn giản hơn.

Các nguyên tắc:

- Tên interface nên mô tả **khả năng cần**, không buộc theo tên công nghệ cụ thể (tránh `IJdbcRepository` nếu domain không quan tâm JDBC).
- Kết quả `Optional<Order>` cần có hợp đồng: **empty nghĩa là không tìm thấy sau một lần đọc thành công**, không phải mọi lỗi.
- Exception/transaction/lỗi hạ tầng nên có quy tắc rõ trong cổng hoặc adapter.
- Một cổng có nhiều phương thức là hợp lý nếu chúng thực sự thuộc **cùng trách nhiệm**, không phải nhét mọi thao tác vào `GodService`.

### 4.2. Một interface không đồng nghĩa một implementation giả

Nếu chỉ có một phép chuyển đổi ngắn `Order → OrderView` và không có nhu cầu đổi implementation, một `Function<Order,OrderView>` hoặc phương thức thuần khiết đặt tên có thể đủ. Ngược lại, với cổng gửi thông báo phải có retry, timeout, metrics hoặc nhiều phương thức nghiệp vụ, một interface đặt tên như `NotificationSender` thường dễ diễn đạt hợp đồng hơn `Consumer<Message>`.

**DIP không buộc bạn viết interface cho mọi lớp.** Mục tiêu là quản lý hướng phụ thuộc giữa các phần mềm thay đổi vì những lý do khác nhau.

## 5. Constructor injection qua interface: hai khái niệm hợp tác

Một ví dụ hoàn chỉnh hơn về **constructor injection nhận một interface**:

```java
import java.util.Objects;
import java.util.Optional;

record Order(String id, long totalCents) {}

interface OrderReader {
    Optional<Order> find(String orderId);
}

final class OrderQueryService {
    private final OrderReader reader;

    OrderQueryService(OrderReader reader) {
        this.reader = Objects.requireNonNull(reader, "reader");
    }

    Order require(String orderId) {
        return reader.find(orderId).orElseThrow(
            () -> new IllegalArgumentException(
                "Order not found: " + orderId
            )
        );
    }
}
```

Nếu triển khai cho Map trong bộ nhớ:

```java
import java.util.Map;
import java.util.Optional;

final class MapOrderReader implements OrderReader {
    private final Map<String, Order> data;

    MapOrderReader(Map<String, Order> data) {
        this.data = Map.copyOf(data);
    }

    @Override
    public Optional<Order> find(String orderId) {
        return Optional.ofNullable(data.get(orderId));
    }
}

class WireOrderQuery {
    public static void main(String[] args) {
        OrderReader reader = new MapOrderReader(
            Map.of("O-1", new Order("O-1", 5_000L))
        );
        var service = new OrderQueryService(reader);

        System.out.println(service.require("O-1").totalCents()); // 5000
    }
}
```

Phân tích:

- **DI:** `MapOrderReader` được tạo **ngoài** `OrderQueryService` rồi truyền vào constructor.
- **Abstraction:** trường `reader` chỉ biết `OrderReader`.
- **Thay thế:** test hoặc production có thể cung cấp implementation khác mà không thay `OrderQueryService`.
- **Không tự bảo đảm tính thuần khiết:** nếu implementation đọc database, `require` vẫn có I/O. Nếu đọc Map cố định, hành vi dễ tái lập hơn.

### 5.1. Khi nào dùng interface ở constructor?

Các dấu hiệu có lợi:

1. Phụ thuộc mô tả một **khả năng lâu dài** của dịch vụ, chẳng hạn repository, message publisher, policy provider.
2. Có nhiều adapter thật hoặc cần fake/stub để test.
3. Module nghiệp vụ cần độc lập với công nghệ và hạ tầng triển khai.
4. Hợp đồng có nhiều thao tác liên quan và cần tên phương thức nói rõ ý nghĩa.

Nếu chỉ dùng một chức năng toán học nhỏ, một tham số hàm có thể rõ hơn. Cả hai lựa chọn cần được đánh giá qua **ý nghĩa của phụ thuộc**, không chỉ dựa trên quy tắc “interface luôn tốt hơn class”.

## 6. “Interface injection” theo nghĩa hẹp: đối tượng đích yêu cầu được tiêm

Một số tài liệu dùng **interface injection** cho mẫu trong đó đối tượng được tiêm **implements một interface khai báo phương thức tiêm dependency**.

```java
interface AuditSink {
    void record(String event);
}

interface NeedsAuditSink {
    void injectAuditSink(AuditSink sink);
}

final class LegacyJob implements NeedsAuditSink {
    private AuditSink audit;

    @Override
    public void injectAuditSink(AuditSink sink) {
        this.audit = java.util.Objects.requireNonNull(sink);
    }

    void run() {
        if (audit == null) {
            throw new IllegalStateException("AuditSink not initialized");
        }
        audit.record("job-completed");
    }
}
```

Một bộ lắp ghép có thể làm:

```java
AuditSink sink = event -> System.out.println("AUDIT " + event);
LegacyJob job = new LegacyJob();
job.injectAuditSink(sink);
job.run();
```

**Vấn đề của mẫu này:** đối tượng `LegacyJob` có thể tồn tại giữa `new LegacyJob()` và `injectAuditSink(...)` trong trạng thái **chưa đủ phụ thuộc**. Một lời gọi `run()` sớm sẽ lỗi. Phương thức tiêm cũng có thể được gọi nhiều lần, tạo ra cấu hình mutable không mong đợi, và việc tiêm trở thành một quy trình theo thứ tự thời gian (*temporal coupling*).

Vì vậy, với **phụ thuộc bắt buộc**, constructor injection thường đơn giản và an toàn hơn:

```java
final class Job {
    private final AuditSink audit;

    Job(AuditSink audit) {
        this.audit = java.util.Objects.requireNonNull(audit);
    }

    void run() {
        audit.record("job-completed");
    }
}
```

**Kết luận thuật ngữ:** “nhận implementation bằng interface trong constructor” là sự kết hợp **constructor injection + programming to an interface**. “Interface injection” theo nghĩa hẹp là cơ chế đối tượng đích implements một **injection contract**. Chúng không phải tên gọi có thể hoán đổi mà không giải thích.

## 7. Tiêm hành vi qua tham số hàm: một dependency có thể chỉ là phép tính

Java cho phép truyền hành vi bằng lambda hoặc method reference qua các giao diện hàm chuẩn:

| Giao diện | Dạng đầu vào → đầu ra | Ví dụ phụ thuộc |
| --- | --- | --- |
| `Function<T,R>` | `T → R` | Chuyển `Order` thành `OrderView` |
| `BiFunction<T,U,R>` | `(T,U) → R` | Tính phí với đơn hàng và khu vực |
| `Predicate<T>` | `T → boolean` | Kiểm tra có được áp dụng ưu đãi không |
| `Supplier<T>` | `() → T` | Cấp mã yêu cầu hoặc lấy giá trị mặc định |
| `UnaryOperator<T>` | `T → T` | Chuẩn hóa một giá trị cùng kiểu |
| `Consumer<T>` | `T → void` | Thực hiện hành động, ví dụ ghi log |

Đây là **function parameter injection** khi bên gọi chọn callback để phương thức thực hiện hành vi, thay vì phương thức tự quyết định một implementation cứng.

### 7.1. Ví dụ: biến đổi danh sách với hàm được tiêm

```java
import java.util.List;
import java.util.function.Function;
import java.util.function.Predicate;

final class Transformations {
    private Transformations() {}

    static <A, B> List<B> selectAndMap(
        List<A> source,
        Predicate<? super A> condition,
        Function<? super A, ? extends B> transform
    ) {
        return source.stream()
            .filter(condition)
            .map(transform)
            .toList();
    }
}
```

Gọi hàm:

```java
import java.util.List;

List<String> names = List.of("An", "", "Bình", "Chi");

List<Integer> lengths = Transformations.selectAndMap(
    names,
    name -> !name.isBlank(),
    String::length
);

System.out.println(lengths); // [2, 4, 3]
```

`Transformations` không giữ trạng thái và không biết trước **quy tắc chọn** hay **quy tắc biến đổi**. Nó chỉ điều phối thao tác. Hai callback là giá trị được truyền qua tham số, tạo điều kiện cho hàm bậc cao và hợp thành theo kiểu.

**Lưu ý:** `Predicate` và `Function` là giao diện hàm nhưng callback **không bắt buộc thuần khiết**. Một lambda có thể ghi file, sửa danh sách hoặc đọc biến static; điều đó ảnh hưởng tính đúng khi tối ưu Stream hoặc xử lý song song. Muốn thiết kế theo phong cách hàm, nên ưu tiên các callback **stateless, non-interfering và xác định theo đầu vào**.

### 7.2. Tiêm chính sách của mỗi giao dịch

Giả sử chính sách giảm giá của một giao dịch có dạng `long → long` theo đơn vị **cent**. Có thể tiêm một `LongUnaryOperator` cho từng lời gọi:

```java
import java.util.Objects;
import java.util.function.LongUnaryOperator;

final class Pricing {
    private Pricing() {}

    static long finalCents(
        long subtotalCents,
        LongUnaryOperator discountRule
    ) {
        if (subtotalCents < 0) {
            throw new IllegalArgumentException("Negative subtotal");
        }
        Objects.requireNonNull(discountRule, "discountRule");

        long result = discountRule.applyAsLong(subtotalCents);
        if (result < 0 || result > subtotalCents) {
            throw new IllegalArgumentException(
                "Discount result is outside allowed range"
            );
        }
        return result;
    }
}
```

```java
import java.util.function.LongUnaryOperator;

LongUnaryOperator noDiscount = amount -> amount;
LongUnaryOperator tenPercentOff =
    amount -> amount - amount / 10;

System.out.println(Pricing.finalCents(5_000L, noDiscount)); // 5000
System.out.println(Pricing.finalCents(5_000L, tenPercentOff)); // 4500
```

Chính sách được **tiêm bằng tham số hàm**; phần tính có thể kiểm thử bằng dữ liệu cụ thể mà không cần tạo class service cho mỗi chiến lược. `Pricing.finalCents` xác thực **kết quả** của policy, nên một callback không đúng hợp đồng không thể trả giá âm hoặc lớn hơn subtotal thành kết quả bình thường.

Đây là ví dụ hẹp: chỉ tính giảm giá một lần, số tiền không âm và policy trả giá sau giảm. Quy tắc tiền tệ, thuế, hoàn tiền, khuyến mãi chồng nhau và tràn số cần được thiết kế riêng trong hệ thống thực.

### 7.3. Khi nào không nên ép callback thành `Function`?

Nếu một phụ thuộc cần nhiều thao tác hoặc hợp đồng lỗi riêng, interface chuyên biệt rõ hơn:

```java
interface ShipmentProvider {
    ShipmentQuote quote(Address destination, PackageInfo parcel);
    String createShipment(ShipmentQuote quote);
}
```

Đoạn trên là **sơ đồ API** (chưa định nghĩa `ShipmentQuote`, `Address` và `PackageInfo`). Một `BiFunction<Address, PackageInfo, ShipmentQuote>` không đủ để biểu diễn **cả hai thao tác**, thông tin lỗi, quyền sở hữu transaction hoặc chính sách retry của provider.

Nguyên tắc: khi tên vai trò và giao ước giữa nhiều phương thức **quan trọng hơn hình dạng một phép gọi**, dùng interface đặt tên theo miền thay vì một chuỗi `Function<...>` khó đọc.

## 8. Phụ thuộc lưu dài hạn hay tham số riêng từng lời gọi?

Không có một cách tiêm tối ưu cho mọi trường hợp. Hãy xét **độ ổn định của phụ thuộc**:

| Câu hỏi | Gợi ý chọn |
| --- | --- |
| Mọi lần gọi của một service dùng cùng repository? | Constructor injection |
| Hệ thống thay adapter SQL ↔ in-memory? | Interface port + constructor injection |
| Mỗi request cần policy discount khác nhau? | Tham số hàm hoặc đối tượng policy truyền theo lời gọi |
| Callback chỉ dùng để lọc/ánh xạ trong một pipeline? | `Predicate` / `Function` trong tham số |
| Đồng hồ của một service cần kiểm soát trong test? | `Clock` trong constructor |
| Một lần xử lý cần timestamp đã chốt? | Truyền `Instant now` như **dữ liệu** |
| Cần nhiều thao tác trên một dependency với trạng thái/lifecycle riêng? | Interface hoặc service class được tiêm |
| Dependency optional có thể vắng mặt? | Hợp đồng riêng (Null Object, `Optional` ở mức thích hợp, policy tường minh), không âm thầm truyền `null` |

### 8.1. Đừng biến một dependency ổn định thành hàng loạt tham số lặp lại

```java
// Mỗi lời gọi đều phải đưa repository:
Order requireOrder(String id, OrderReader reader);

// Nếu một OrderQueryService luôn dùng cùng reader,
// constructor injection có thể đơn giản hơn:
new OrderQueryService(reader).require("O-1");
```

Ngược lại, **không nên lưu vào field** một policy thay đổi với mỗi giao dịch rồi gọi `service.setDiscountPolicy(...)` trước mỗi lần tính: điều đó tạo trạng thái mutable phụ thuộc thứ tự và rủi ro khi nhiều request dùng chung service.

### 8.2. Function parameter injection tương tự Strategy pattern nhưng nhẹ hơn

Trong OOP, *Strategy pattern* thường biểu diễn một thuật toán có thể hoán đổi bằng interface và các class implementation. Java lambda cho phép diễn đạt dạng đơn giản của nó:

```java
import java.util.function.UnaryOperator;

UnaryOperator<String> trim = String::strip;
UnaryOperator<String> upper =
    text -> text.toUpperCase(java.util.Locale.ROOT);

String a = trim.apply("  java "); // java
String b = upper.apply("java");   // JAVA
```

Nếu chiến lược chỉ có **một phép gọi**, lambda có thể gọn. Nếu cần metadata, validation, nhiều phương thức hoặc tài nguyên, một class triển khai interface có thể dễ kiểm soát hơn. Các cách này **không đối nghịch về nguyên tắc thiết kế**; chúng là công cụ ở các mức cấu trúc khác nhau.

## 9. Tiêm nguồn thời gian và số ngẫu nhiên để kiểm thử có thể lặp lại

Một chương trình có thể trông như không dùng I/O nhưng vẫn phụ thuộc vào **môi trường**: `Instant.now()`, `LocalDate.now()`, `UUID.randomUUID()` hoặc `new Random()` bên trong phần tính.

### 9.1. Thời gian là dependency khi kết quả phụ thuộc vào thời điểm gọi

```java
import java.time.Clock;
import java.time.LocalDate;
import java.time.ZoneId;
import java.util.Objects;

final class EligibilityService {
    private final Clock clock;

    EligibilityService(Clock clock) {
        this.clock = Objects.requireNonNull(clock);
    }

    boolean isExpired(LocalDate expiryDate) {
        Objects.requireNonNull(expiryDate);
        return expiryDate.isBefore(LocalDate.now(clock));
    }
}
```

Trong production:

```java
Clock productionClock = Clock.systemUTC();
EligibilityService service = new EligibilityService(productionClock);
```

Trong test:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.LocalDate;

Clock testClock = Clock.fixed(
    Instant.parse("2027-05-20T10:00:00Z"),
    ZoneOffset.UTC
);

var service = new EligibilityService(testClock);
System.out.println(service.isExpired(LocalDate.of(2027, 5, 19))); // true
System.out.println(service.isExpired(LocalDate.of(2027, 5, 20))); // false
```

`Clock.fixed` tạo thời gian cố định, khiến test không lệ thuộc ngày chạy. Ứng dụng vẫn phải xác định **timezone chính sách** khi diễn đạt ngày lịch. `Clock.systemUTC()` dùng UTC; nếu nghiệp vụ định nghĩa “hết hạn theo ngày địa phương”, cần dùng vùng thời gian đã được chọn thay vì vô tình dùng mặc định của máy.

**Một bước gần pure hơn:** nếu phép quyết định chỉ cần `LocalDate today`, tách:

```java
import java.time.LocalDate;

static boolean isExpired(LocalDate expiry, LocalDate today) {
    return expiry.isBefore(today);
}
```

Lớp ngoài đọc `today = LocalDate.now(clock)` **một lần**, truyền cho hàm thuần khiết. Đây là khác biệt giữa **tiêm một khả năng đọc đồng hồ** và **tiêm dữ liệu thời gian đã chốt**.

### 9.2. Sinh mã qua `Supplier<UUID>`

```java
import java.util.Objects;
import java.util.UUID;
import java.util.function.Supplier;

record Correlation(String requestId, String payload) {}

final class CorrelationFactory {
    private final Supplier<UUID> ids;

    CorrelationFactory(Supplier<UUID> ids) {
        this.ids = Objects.requireNonNull(ids);
    }

    Correlation create(String payload) {
        UUID id = Objects.requireNonNull(ids.get(), "id");
        return new Correlation(id.toString(), payload);
    }
}
```

Production có thể lắp:

```java
CorrelationFactory prod =
    new CorrelationFactory(UUID::randomUUID);
```

Test dùng nguồn cố định:

```java
import java.util.UUID;

UUID fixed = UUID.fromString(
    "00000000-0000-0000-0000-000000000123"
);
CorrelationFactory test = new CorrelationFactory(() -> fixed);

System.out.println(test.create("hello").requestId());
// 00000000-0000-0000-0000-000000000123
```

Ở đây injection giúp xác định hành vi trong test. **Không được** dùng bộ sinh cố định ở production khi cần mã khó đoán hoặc duy nhất; tùy mục đích, cần cơ chế sinh ngẫu nhiên/định danh có hợp đồng bảo mật và khả năng chống trùng phù hợp.

### 9.3. Không nhầm “supplier đã được tiêm” với hàm thuần khiết

`UUID::randomUUID` và `LocalDate.now(clock)` vẫn đọc nguồn không xác định trước từ góc nhìn của một lời gọi chỉ có `payload`. Injection **tách nguồn không xác định khỏi phần xử lý**, nhưng muốn có pure function, nên truyền **giá trị ID và thời điểm đã được tạo** vào phép biến đổi thuần khiết:

```java
static Correlation buildCorrelation(UUID id, String payload) {
    return new Correlation(id.toString(), payload);
}
```

## 10. Phản mẫu thường gặp: Service Locator và field injection ẩn

### 10.1. Service Locator giấu phụ thuộc vào registry toàn cục

```java
// Phản mẫu mô tả ý tưởng, không phải API chuẩn của Java:
// final class ReportService {
//     Report create(String id) {
//         OrderRepository repo = GlobalServices.get(OrderRepository.class);
//         Clock clock = GlobalServices.get(Clock.class);
//         ...
//     }
// }
```

Điểm bất lợi:

- Constructor không cho thấy ReportService cần gì.
- Test phải chỉnh **global registry**, có nguy cơ ảnh hưởng test khác.
- Khả năng sử dụng của đối tượng phụ thuộc vào thứ tự thiết lập registry.
- Phụ thuộc thật chỉ xuất hiện **khi phương thức chạy**, lỗi cấu hình đến muộn.

Một DI container được dùng tại **composition root** để lắp đối tượng không nhất thiết là Service Locator phản mẫu. Điểm khác biệt là **module nghiệp vụ nhận dependency rõ ràng**, thay vì mọi nơi gọi vào container để tự đi tìm.

### 10.2. Field injection có thể khiến đối tượng có trạng thái thiếu

Ví dụ theo cú pháp Spring/Jakarta mang tính minh họa:

```java
// Annotation dưới đây là minh họa cho framework,
// không phải Java standard library tự thực hiện injection.
//
// class OrderService {
//     @Inject OrderRepository repository;
// }
```

Field injection được framework sử dụng trong một số dự án, nhưng có đánh đổi:

- Phụ thuộc không xuất hiện trong chữ ký constructor.
- `new OrderService()` bên ngoài container có thể tạo một đối tượng chưa được lắp đủ.
- Unit test thường cần container/reflection hoặc thiết lập trạng thái gián tiếp.
- Khó dùng field `final` cho phụ thuộc bắt buộc trong mẫu tiêm sau khi tạo.

Không phải mọi framework hay cơ chế field injection đều sai, nhưng với **phụ thuộc bắt buộc và bất biến về cấu hình**, constructor injection thường dễ hiểu, dễ test và tránh trạng thái chưa sẵn sàng hơn.

### 10.3. Phụ thuộc static mutable

```java
// Phản mẫu:
// static OrderRepository CURRENT_REPOSITORY;
// static void setRepository(OrderRepository next) {
//     CURRENT_REPOSITORY = next;
// }
```

Một field static mutable khiến test chạy song song hoặc request đồng thời ảnh hưởng lẫn nhau. Tiêm vào đối tượng có vòng đời rõ hoặc truyền tham số làm phụ thuộc **cục bộ và kiểm soát được** hơn.

## 11. Functional core / imperative shell: kết hợp DI và hàm thuần khiết

DI đặc biệt hữu ích khi kết hợp với **functional core / imperative shell**:

- **Functional core:** nhận các giá trị đã có, tính kết quả mới; không tự đọc database, đồng hồ, network hay ghi trạng thái chia sẻ.
- **Imperative shell:** đọc dữ liệu, quyết định thời điểm chạy, kiểm soát lỗi, giao dịch và xuất kết quả qua các adapter được tiêm.

```text
                    Composition root
                           |
         +-----------------+------------------+
         |                 |                  |
    CartRepository      Clock            ReceiptSink
         |                 |                  |
         +-----------------+------------------+
                           |
                           v
                    CheckoutService
                           |
      +--------------------+--------------------+
      |                    |                    |
   load cart         Pricing.quote(...)   publish receipt
     (I/O)             (pure core)             (I/O)
                           ^
                           |
                 LongUnaryOperator rule
                (truyền theo mỗi lời gọi)
```

Mẫu này không chỉ quan tâm “có inject hay không”, mà còn **phân biệt phụ thuộc cung cấp khả năng có hiệu ứng** với **chính sách tính toán thuần khiết**.

## 12. Ví dụ Java 17 chạy độc lập: checkout có constructor DI và hàm chính sách

Ta xây dựng một chương trình nhỏ:

- `CartReader` là **port đọc giỏ hàng**.
- `ReceiptSink` là **port xuất biên nhận**.
- `Clock` là nguồn thời gian được tiêm qua constructor.
- `LongUnaryOperator discountRule` là **quy tắc giảm giá** được tiêm theo lời gọi.
- `Pricing.quote` nhận dữ liệu và quy tắc, tạo kết quả mới, **không làm I/O**.

Ví dụ dùng `long` cho đơn vị tiền nhỏ nhất, giả định **mọi số tiền đều cùng đơn vị tiền** và số lượng là số nguyên dương. Nó không xử lý tiền tệ khác nhau, thuế, thanh toán thực hoặc retry giao dịch; mục đích là làm rõ **ranh giới trách nhiệm**.

### 12.1. Mã nguồn hoàn chỉnh

Tạo file `CheckoutDemo.java` trong một dự án Java 17:

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.function.LongUnaryOperator;

public class CheckoutDemo {
    record Line(String sku, long unitCents, int quantity) {
        Line {
            Objects.requireNonNull(sku, "sku");
            if (sku.isBlank()) {
                throw new IllegalArgumentException("Blank SKU");
            }
            if (unitCents < 0 || quantity <= 0) {
                throw new IllegalArgumentException(
                    "Invalid price or quantity"
                );
            }
        }
    }

    record Cart(String id, List<Line> lines) {
        Cart {
            Objects.requireNonNull(id, "id");
            Objects.requireNonNull(lines, "lines");
            lines = List.copyOf(lines);
        }
    }

    record Quote(long subtotalCents, long finalCents) {
        Quote {
            if (subtotalCents < 0 ||
                finalCents < 0 ||
                finalCents > subtotalCents) {
                throw new IllegalArgumentException("Invalid quote");
            }
        }
    }

    record Receipt(String cartId, Quote quote, Instant generatedAt) {}

    interface CartReader {
        Optional<Cart> find(String cartId);
    }

    interface ReceiptSink {
        void publish(Receipt receipt);
    }

    static final class Pricing {
        static Quote quote(
            Cart cart,
            LongUnaryOperator discountRule
        ) {
            Objects.requireNonNull(cart, "cart");
            Objects.requireNonNull(discountRule, "discountRule");

            long subtotal = cart.lines().stream()
                .mapToLong(line -> Math.multiplyExact(
                    line.unitCents(), (long) line.quantity()
                ))
                .reduce(0L, Math::addExact);

            long finalCents = discountRule.applyAsLong(subtotal);
            return new Quote(subtotal, finalCents);
        }
    }

    static final class CheckoutService {
        private final CartReader carts;
        private final ReceiptSink receipts;
        private final Clock clock;

        CheckoutService(
            CartReader carts,
            ReceiptSink receipts,
            Clock clock
        ) {
            this.carts = Objects.requireNonNull(carts, "carts");
            this.receipts = Objects.requireNonNull(receipts, "receipts");
            this.clock = Objects.requireNonNull(clock, "clock");
        }

        Receipt execute(
            String cartId,
            LongUnaryOperator discountRule
        ) {
            Cart cart = carts.find(cartId).orElseThrow(
                () -> new IllegalArgumentException(
                    "Cart not found: " + cartId
                )
            );

            Quote quote = Pricing.quote(cart, discountRule);
            Receipt receipt = new Receipt(
                cart.id(), quote, clock.instant()
            );

            receipts.publish(receipt);
            return receipt;
        }
    }

    static final class MapCartReader implements CartReader {
        private final Map<String, Cart> data;

        MapCartReader(Map<String, Cart> data) {
            this.data = Map.copyOf(data);
        }

        @Override
        public Optional<Cart> find(String id) {
            return Optional.ofNullable(data.get(id));
        }
    }

    static final class RecordingReceiptSink implements ReceiptSink {
        private final List<Receipt> published = new ArrayList<>();

        @Override
        public void publish(Receipt receipt) {
            published.add(receipt);
        }

        List<Receipt> recorded() {
            return List.copyOf(published);
        }
    }

    public static void main(String[] args) {
        Cart cart = new Cart(
            "C-1",
            List.of(
                new Line("BOOK", 1_500L, 2),
                new Line("PEN", 250L, 4)
            )
        );

        CartReader reader = new MapCartReader(
            Map.of(cart.id(), cart)
        );
        var sink = new RecordingReceiptSink();
        Clock fixed = Clock.fixed(
            Instant.parse("2027-01-15T10:00:00Z"),
            ZoneOffset.UTC
        );

        CheckoutService checkout =
            new CheckoutService(reader, sink, fixed);

        LongUnaryOperator tenPercentOff =
            subtotal -> subtotal - subtotal / 10;

        Receipt result = checkout.execute(
            "C-1", tenPercentOff
        );

        System.out.println(result.quote());
        // Quote[subtotalCents=4000, finalCents=3600]
        System.out.println(result.generatedAt());
        // 2027-01-15T10:00:00Z
        System.out.println(sink.recorded().size()); // 1
    }
}
```

### 12.2. Phân tích từng đường phụ thuộc

| Thành phần | Nhận gì? | Cơ chế DI | Tính chất |
| --- | --- | --- | --- |
| `CheckoutService` | `CartReader` | Constructor + interface | Đọc dữ liệu qua port; có thể gây I/O |
| `CheckoutService` | `ReceiptSink` | Constructor + interface | Gửi dữ liệu ra ngoài; có hiệu ứng |
| `CheckoutService` | `Clock` | Constructor | Cung cấp thời điểm; kiểm soát được trong test |
| `CheckoutService.execute` | `LongUnaryOperator` | Tham số hàm | Chính sách theo từng lần gọi |
| `Pricing.quote` | `Cart` + policy | Tham số dữ liệu + hàm | Thuần theo đầu vào, nếu policy thuần |
| `CheckoutDemo.main` | Các implementation cụ thể | Composition root | Quyết định lắp ghép toàn hệ thống |

**Điều không được bỏ qua:** `Pricing.quote` chỉ là pure function **nếu `discountRule` cũng thuần** và dữ liệu `Cart` không bị thay đổi trong quá trình tính. Một callback tùy ý đọc biến static mutable hay gọi API sẽ phá giả định; chữ ký `LongUnaryOperator` không tự ràng buộc tính thuần khiết.

### 12.3. Bất biến dữ liệu và lỗi không bị nuốt

`Line` kiểm tra số tiền không âm và số lượng dương; `Cart` sao chép danh sách bằng `List.copyOf`; `Quote` kiểm tra giá trị cuối nằm trong `[0, subtotal]`. `Math.multiplyExact` và `Math.addExact` ném `ArithmeticException` khi phép toán vượt phạm vi `long`. Không có kết quả “âm vì tràn số” bị trả như một quote thành công.

Ở `CheckoutService.execute`:

1. Không có giỏ hàng → ném ngoại lệ yêu cầu/không tìm thấy, **không** xuất biên nhận.
2. Policy không hợp lệ hoặc tính tiền tràn → thất bại trước `ReceiptSink.publish`.
3. Tính xong → tạo `Receipt` có timestamp từ `Clock`, rồi yêu cầu sink xuất kết quả.
4. Sink thất bại → ngoại lệ của sink cần được xử lý bởi lớp ứng dụng/hạ tầng theo yêu cầu nghiệp vụ; **không tự suy ra đã xuất thành công**.

Trong hệ thống giao dịch thật, có thể còn vấn đề **xuất một lần hay nhiều lần**, retry sau lỗi mạng, outbox pattern và transaction với database. DI **làm lộ ranh giới để xử lý các vấn đề ấy**, chứ không giải quyết chúng tự động.

### 12.4. Test không cần nguồn thật

`RecordingReceiptSink` là một **spy/fake có trạng thái** cho test, không phải adapter an toàn đa luồng để dùng chung trong production. `MapCartReader` là fake đọc dữ liệu đã biết. `Clock.fixed` là thời gian do test quyết định. Chúng giúp test lần lượt kiểm tra **kết quả nghiệp vụ**, **số lần xuất** và **thứ tự sự kiện** mà không cần network/database.

Nếu muốn chạy nhiều request song song trong production, phải thay `RecordingReceiptSink` bằng một implementation có hợp đồng đồng thời phù hợp hoặc quản lý vòng đời đối tượng riêng theo request.

## 13. DI không loại bỏ tác dụng phụ: lựa chọn cổng I/O và ranh giới lỗi

Trong functional programming, một pure function không có **tác dụng phụ quan sát được** và cho kết quả có thể suy từ đầu vào. DI khiến phụ thuộc rõ ràng hơn, nhưng **không đổi bản chất** của một lời gọi mạng hay ghi dữ liệu.

```java
// Truyền repository qua interface vẫn có thể là I/O:
Order order = repository.findById(orderId)
    .orElseThrow(...);

// Phần tính toán chỉ dựa vào dữ liệu đã đọc:
long cents = calculateTotal(order);
```

Đoạn trên là **sơ đồ trong ngữ cảnh**; các tên phụ thuộc chưa khai báo thành một file độc lập.

Với thiết kế được chia đúng ranh giới, ta không cần biến tất cả use case thành pure function. Thay vào đó:

- Use case **điều phối** những hiệu ứng cần thiết.
- Core xử lý **quy tắc nghiệp vụ** chủ yếu như các phép biến đổi giá trị.
- Ports định nghĩa **khả năng**; adapters biết hạ tầng cụ thể.
- Lỗi của hiệu ứng được biểu diễn và xử lý **tại tầng chịu trách nhiệm**.

### 13.1. Checked exception và giao diện chuyên biệt

Các giao diện `Function<T,R>`, `Supplier<T>`, `Consumer<T>` của Java **không khai báo checked exception**. Nếu callback cần truy cập file và có thể ném `IOException`, không thể truyền trực tiếp lambda ném checked exception vượt qua `Function.apply`.

```java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.function.Function;

class FileExample {
    // Không biên dịch nếu không xử lý IOException:
    // Function<Path, String> read = Files::readString;

    static String read(Path path) throws IOException {
        return Files.readString(path);
    }
}
```

Với I/O quan trọng, một **port có hợp đồng lỗi** thường rõ hơn:

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.Optional;

interface TextFileReader {
    Optional<String> readIfPresent(Path path) throws IOException;
}
```

Ở đây `Optional.empty()` phải được hiểu là **file không tồn tại sau một lần kiểm tra/đọc hợp lệ theo chính sách adapter**; lỗi quyền truy cập, lỗi mạng hoặc lỗi đọc khác cần phân loại theo `IOException`, không được biến thành `empty` đại trà.

### 13.2. Tạo functional interface riêng khi cần checked exception

Nếu thật sự cần truyền một hàm đọc file như tham số, có thể khai báo contract:

```java
@FunctionalInterface
interface IOFunction<A, B> {
    B apply(A value) throws java.io.IOException;
}

final class IOTransform {
    static <A, B> B execute(
        A input,
        IOFunction<A, B> function
    ) throws java.io.IOException {
        return function.apply(input);
    }
}
```

`IOFunction` làm kênh lỗi **hiển thị trong chữ ký**. Tuy nhiên, mỗi custom interface cũng có chi phí API; nếu việc đọc file có nhiều chính sách và vòng đời phức tạp, cổng `TextFileReader` theo miền có thể dễ bảo trì hơn.

### 13.3. Không ép lỗi hệ thống thành giá trị mặc định

```java
// Phản mẫu:
// try {
//     return repository.findById(id);
// } catch (Exception error) {
//     return Optional.empty(); // Lỗi I/O bị giả làm "không tìm thấy".
// }
```

Nếu repository **thành công nhưng không thấy** có nghĩa `empty`, còn **không đọc được** là lỗi khác, việc chuyển mọi lỗi thành `Optional.empty()` làm sai quyết định fallback. DI không thay thế chính sách phân loại lỗi; nó chỉ giúp lựa chọn adapter và kiểm soát nơi lỗi xuất hiện.

## 14. Function parameter injection và tính thuần khiết của callback

Một hàm được truyền qua tham số là **giá trị có thể chứa hành vi và closure**. Nó có thể nắm giữ những biến/đối tượng ở môi trường xung quanh:

```java
import java.util.concurrent.atomic.AtomicInteger;
import java.util.function.Function;

AtomicInteger counter = new AtomicInteger();
Function<Integer, Integer> numbered = value -> {
    counter.incrementAndGet(); // Hiệu ứng trên state bên ngoài!
    return value * 2;
};
```

Mặc dù `counter` có tham chiếu *effectively final*, nội dung của nó thay đổi. Nếu truyền `numbered` vào `Stream.map`, số lần thực hiện có thể phụ thuộc terminal operation, short-circuit hoặc tối ưu của Stream; chạy song song có thể tạo thứ tự bộ đếm khó dự đoán. `AtomicInteger` chỉ giúp một thao tác cập nhật đơn lẻ có bảo đảm atomicity, **không biến hàm thành pure**.

### 14.1. Nên tiêm cấu hình cố định thay vì trạng thái biến đổi

```java
import java.util.function.LongUnaryOperator;

long fixedCap = 10_000L;

LongUnaryOperator clampToCap =
    value -> Math.min(value, fixedCap);
```

Ở đây `fixedCap` là dữ liệu cố định trong closure, không phải một biến mutable thay đổi trong quá trình tính. Với cùng đầu vào và cùng giá trị đã capture, callback trả kết quả ổn định. Nếu cần chính sách dựa vào cấu hình **thay đổi theo thời điểm**, nên quyết định khi nào chốt snapshot rồi truyền dữ liệu vào hàm thay vì để mỗi lời gọi tự đọc một global mutable configuration.

### 14.2. Đừng giấu I/O trong hàm có tên “calculate”

```java
// Tên hàm có vẻ thuần khiết, nhưng callback truy cập dịch vụ bên ngoài:
// Function<Order, Long> price =
//     order -> remotePricingApi.fetchPrice(order.id());
```

Đoạn này có thể hợp lệ với một use case I/O, nhưng khi truyền vào `map` hoặc `reduce` sẽ tạo các vấn đề về timeout, retry, tải đồng thời, thứ tự và kiểm soát lỗi. Nếu đòi **giá trị đã tính thuần khiết**, hãy đọc dữ liệu bên ngoài thành snapshot rồi chuyển snapshot vào core.

## 15. Vòng đời, thread safety và scope của dependency

Một object được tạo qua DI có thể được dùng bởi **một request** hoặc **nhiều request**. Constructor injection **không cam kết** mọi implementation được tiêm đều an toàn khi dùng đồng thời.

### 15.1. Service được chia sẻ với adapter mutable

```java
import java.util.ArrayList;
import java.util.List;

final class UnsafeEventSink implements ReceiptSink {
    private final List<Receipt> events = new ArrayList<>();

    @Override
    public void publish(Receipt receipt) {
        events.add(receipt);
    }
}
```

Đây là **ví dụ phản mẫu nếu dùng chung giữa các luồng**, tham chiếu tới `ReceiptSink` và `Receipt` của mục 12. `ArrayList.add` không thread-safe khi nhiều thread cập nhật đồng thời. Nếu service singleton cùng nhận một instance `UnsafeEventSink`, có thể có race condition dù field trong service là `final`.

Chọn giải pháp tùy yêu cầu:

- Dùng adapter có cơ chế xử lý đồng thời rõ (queue, thread-safe collection, transaction, cơ sở dữ liệu).
- Cấp một đối tượng chỉ dùng trong phạm vi một request nếu thích hợp.
- Không sửa state chia sẻ trong callback thuần khiết.
- Với I/O phải có chính sách retry, timeout, độ bền, thứ tự và kiểm tra trùng.

### 15.2. Dependency ngắn hạn không nên bị giữ sai vòng đời

Một transaction hoặc stream file thường có thời điểm **mở/đóng**; không nên tiêm một `InputStream` đã mở vào singleton rồi dùng vô hạn nếu nó chỉ được phép đọc một lần. Có thể tiêm **factory**/`Supplier` mở tài nguyên mỗi khi cần, nhưng **đóng tài nguyên vẫn thuộc trách nhiệm** của lớp mở/điều phối:

```java
import java.io.InputStream;
import java.io.IOException;
import java.util.Objects;
import java.util.function.Supplier;

final class StreamProcessor {
    private final Supplier<InputStream> source;

    StreamProcessor(Supplier<InputStream> source) {
        this.source = Objects.requireNonNull(source);
    }

    int readFirstByte() throws IOException {
        try (InputStream stream =
                 Objects.requireNonNull(source.get(), "source result")) {
            return stream.read(); // -1 nếu đã hết dữ liệu.
        }
    }
}
```

Đây là ví dụ tối giản về **quyền sở hữu tài nguyên**: `Supplier<InputStream>` không khai báo checked `IOException`, nên cách mở stream có checked exception cần adapter phù hợp. Nếu factory mở file và có thể ném checked `IOException`, nên dùng một interface chuyên biệt như `InputStreamFactory.open() throws IOException` thay vì che lỗi bằng `UncheckedIOException` không có hợp đồng.

### 15.3. Constructor injection không thay thế transaction

Nếu một use case cần đồng bộ việc lưu đơn và gửi thông báo, DI không bảo đảm hai hiệu ứng nguyên tử với nhau. Thiết kế thường cần transaction database, **outbox**, idempotent consumer hoặc một workflow xác nhận riêng. Việc inject `OrderRepository` và `NotificationSender` chỉ làm những kết nối này rõ ràng để lớp điều phối có thể tổ chức đúng.

## 16. Composition root: lắp ghép ở một nơi, dùng phụ thuộc ở nơi khác

**Composition root** là nơi ứng dụng lựa chọn implementation cụ thể, cấu hình vòng đời và lắp các thành phần. Một ví dụ không dùng framework:

```java
import java.time.Clock;

public final class Application {
    public static void main(String[] args) {
        OrderReader repository = createOrderReaderFromConfig();
        Clock clock = Clock.systemUTC();

        OrderQueryService queryService =
            new OrderQueryService(repository);

        Order order = queryService.require("O-1");
        System.out.println(order.id());
    }

    private static OrderReader createOrderReaderFromConfig() {
        // Chỗ này có thể chọn adapter SQL, in-memory hoặc mock
        // theo cấu hình startup. Trả implementation đúng contract.
        throw new UnsupportedOperationException(
            "Sơ đồ composition root"
        );
    }
}
```

Đoạn này là **sơ đồ cấu trúc**, không phải ứng dụng có thể chạy trọn vẹn: hàm khởi tạo adapter còn để mở và `clock` chưa được sử dụng. Ví dụ chạy độc lập đầy đủ ở mục 12 cho thấy cách lắp các implementation thực tế.

Trong ứng dụng thật, composition root cần giải quyết:

1. Lựa chọn adapter theo cấu hình môi trường.
2. Truyền phụ thuộc bắt buộc đến constructor tương ứng.
3. Quản lý scope/lifecycle: singleton, theo request, theo transaction hoặc factory.
4. Đóng các tài nguyên do ứng dụng sở hữu khi kết thúc.
5. Phát hiện lỗi cấu hình hoặc vòng phụ thuộc **ở bước lắp ghép**, thay vì giữa một nghiệp vụ quan trọng.

### 16.1. Có cần Spring, Guice hoặc CDI để dùng DI?

**Không.** DI là một kỹ thuật thiết kế có thể thực hiện bằng `new` và truyền tham số. Framework/container có thể tự động hóa việc lựa chọn implementation, scope và wiring, nhưng **các nguyên tắc về hợp đồng và vòng đời không thay đổi**.

Ví dụ ý tưởng dùng annotation thuộc framework:

```java
// Mã minh họa, annotation không thuộc java.base:
// @Service
// final class CheckoutService {
//     private final CartReader reader;
//
//     CheckoutService(CartReader reader) {
//         this.reader = reader;
//     }
// }
```

Đừng nhầm việc container tự gọi constructor với việc business service nên phụ thuộc trực tiếp vào container. Khi test core, vẫn có thể dựng `new CheckoutService(fake)` mà không cần khởi động framework nếu thiết kế các constructor và port đúng cách.

### 16.2. Một constructor có quá nhiều dependency

```java
// Dấu hiệu cần xem lại trách nhiệm:
// new GiantService(
//     repository, mailer, clock, gateway, cache, mapper,
//     metrics, logger, pricingApi, invoiceStore, scheduler, ...
// );
```

Không có con số thần kỳ “constructor trên N tham số là sai”. Nhưng quá nhiều dependency có thể báo rằng class đang gom nhiều trách nhiệm. Cách xử lý tốt là **chia use case hoặc gom một cụm khả năng thực sự có cùng nghĩa**, thay vì lấp lỗi bằng một đối tượng `Dependencies` khổng lồ hoặc Service Locator trá hình.

## 17. Kiểm thử bằng fake, stub, spy và contract test

DI cho phép các bài kiểm thử đưa **phụ thuộc chủ động kiểm soát** vào code thật. Nhưng một fake chỉ chứng minh service đúng **khi phụ thuộc tuân thủ hợp đồng**; adapter production vẫn cần integration/contract test riêng.

### 17.1. Test pure core độc lập với service

Với file `CheckoutDemo.java` ở mục 12, một kiểm thử có thể gọi trực tiếp lõi:

```java
import java.util.List;

// Đặt đoạn này trong main/test ở cùng package với CheckoutDemo.
var cart = new CheckoutDemo.Cart(
    "C-1",
    List.of(
        new CheckoutDemo.Line("A", 1_000L, 2),
        new CheckoutDemo.Line("B", 250L, 4)
    )
);

CheckoutDemo.Quote quote = CheckoutDemo.Pricing.quote(
    cart,
    subtotal -> subtotal - 500L
);

if (quote.subtotalCents() != 3_000L ||
    quote.finalCents() != 2_500L) {
    throw new AssertionError("Wrong total");
}
```

Không cần tạo `CheckoutService`, không cần database hoặc clock. Tại đây dependency injection xảy ra dưới dạng **tham số hàm** `subtotal -> subtotal - 500L`.

### 17.2. Test service khi không tìm thấy dữ liệu

```java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Map;

var reader = new CheckoutDemo.MapCartReader(Map.of());
var sink = new CheckoutDemo.RecordingReceiptSink();
var service = new CheckoutDemo.CheckoutService(
    reader,
    sink,
    Clock.fixed(Instant.EPOCH, ZoneOffset.UTC)
);

try {
    service.execute("missing", amount -> amount);
    throw new AssertionError("Expected missing cart");
} catch (IllegalArgumentException expected) {
    if (!expected.getMessage().contains("Cart not found")) {
        throw new AssertionError("Wrong error", expected);
    }
}

if (!sink.recorded().isEmpty()) {
    throw new AssertionError("Receipt must not be published on failure");
}
```

Test kiểm tra cả **lỗi trả ra** và **không phát sinh hiệu ứng xuất dữ liệu** khi giỏ hàng không tồn tại. Nếu chỉ assert exception mà không kiểm tra sink, ta có thể bỏ sót một lỗi thứ tự gọi có hậu quả thật.

### 17.3. Fake, stub, spy và mock khác nhau ở mục tiêu

| Test double | Mục tiêu | Ví dụ |
| --- | --- | --- |
| **Stub** | Trả đầu vào kiểm thử được định trước | `OrderReader` luôn trả một `Order` |
| **Fake** | Implementation đơn giản có hành vi sử dụng được | `MapCartReader` dùng `Map` |
| **Spy** | Ghi lại các tương tác để assert | `RecordingReceiptSink` lưu các `Receipt` |
| **Mock** | Đối tượng được cấu hình kỳ vọng tương tác | Framework xác nhận `publish` gọi đúng một lần |

Những thuật ngữ này có thể được dùng linh hoạt giữa các nhóm, nhưng ý nghĩa thực hành là **chọn công cụ theo điều muốn chứng minh**. Không bắt buộc dùng thư viện mocking: một class fake nhỏ thường rõ hơn cho các tình huống thuần Java.

### 17.4. Contract test của adapter

Giả sử cổng `CustomerRepository.findById` có hợp đồng:

- ID tồn tại → trả `Optional.of(Customer)`.
- ID không tồn tại sau truy vấn thành công → trả `Optional.empty()`.
- Database mất kết nối → báo lỗi hạ tầng theo loại đã công bố, không trả `empty`.

Test với `InMemoryCustomerRepository` không thể chứng minh `JdbcCustomerRepository` tuân thủ hợp đồng ấy. Cần **test adapter thực** với một cơ sở dữ liệu kiểm thử hoặc môi trường được kiểm soát; nếu cần, dùng một bộ contract tests tái sử dụng cho nhiều adapter.

### 17.5. Test song song và kiểm soát state

Một service không sửa field nhưng nhận `List` mutable hoặc một callback có state vẫn có thể không an toàn khi chạy nhiều request. Cần kiểm tra **cả các phụ thuộc được tiêm**, không chỉ class có constructor injection.

Chạy một test song song thành công một lần **không chứng minh tuyệt đối** không có race condition; việc lựa chọn cấu trúc dữ liệu/thread ownership và hợp đồng của adapter mới là cơ sở lập luận chính.

## 18. Khi nào interface tốt hơn `Function`, và ngược lại?

Hai cách không chỉ khác cú pháp mà còn khác cách **mã hóa hợp đồng**.

### 18.1. Một phép biến đổi xác định, ít chính sách phụ trợ

```java
import java.util.function.Function;

record Person(String id, String fullName) {}
record PersonView(String displayName) {}

Function<Person, PersonView> toView =
    person -> new PersonView(person.fullName().strip());
```

`Function<Person,PersonView>` là vừa đủ. Việc định nghĩa riêng interface `PersonViewConverter` có thể không mang nhiều giá trị nếu chỉ đổi tên `apply` thành `convert`.

### 18.2. Một khả năng có nghĩa nghiệp vụ và nhiều ràng buộc

```java
interface PaymentGateway {
    Authorization authorize(PaymentRequest request);
    CaptureResult capture(String authorizationId);
}
```

Đây là **sơ đồ API**; các kiểu `Authorization`, `PaymentRequest` và `CaptureResult` cần được định nghĩa theo hệ thống thực. Khả năng thanh toán có nhiều bước và hợp đồng lỗi, retry, idempotency, điều kiện trạng thái. Interface chuyên biệt giúp hiển thị những điều ấy rõ hơn một `Function<PaymentRequest,Authorization>` đơn lẻ.

### 18.3. Phân biệt chính sách và cổng

Một **chính sách** có thể được tính hoàn toàn bằng dữ liệu đã có:

```java
import java.util.function.Predicate;

record User(int age, boolean active) {}

Predicate<User> eligible =
    user -> user.active() && user.age() >= 18;
```

Một **cổng** thường đại diện cho hoạt động cần khả năng bên ngoài:

```java
interface UserDirectory {
    boolean exists(String userId);
}
```

Mặc dù `UserDirectory.exists` trả `boolean` và có thể thay bằng `Predicate<String>` về mặt chữ ký, một interface đặt tên riêng giúp ghi rõ **đây là truy vấn dữ liệu**, có thể cần cache, timeout, lỗi hạ tầng và phân quyền. Dùng `Predicate<String>` cho truy vấn mạng sẽ không biến truy vấn thành phép kiểm tra thuần khiết.

### 18.4. Ma trận chọn đơn giản

| Tình huống | Lựa chọn thường rõ hơn |
| --- | --- |
| Một phép chuyển `A → B` trong một hàm xử lý | `Function<A,B>` |
| Điều kiện lọc theo dữ liệu đã có | `Predicate<T>` |
| Nguồn tạo ID cho test, không có checked exception | `Supplier<UUID>` |
| Repository có truy vấn, ghi, transaction/lỗi riêng | Interface port |
| Logger, publisher, HTTP client cần vòng đời riêng | Interface/class được tiêm constructor |
| Policy có nhiều nhánh và metadata, dùng ở nhiều nơi | Interface đặt tên hoặc class policy bất biến |
| Chính sách khác theo mỗi request | Tham số hàm hoặc value object policy theo lần gọi |
| Quy tắc cố định suốt vòng đời service | Constructor injection nếu thực sự cần lưu |

**Nguyên tắc:** tối ưu cho **người đọc hiểu được phụ thuộc và lỗi**, không phải cho số lượng interface ít nhất hay nhiều nhất.

## 19. DI theo hàm và mô hình Reader: truyền môi trường dưới dạng dữ liệu

Trong functional programming, có thể biểu diễn một phép tính **phụ thuộc môi trường** dưới dạng hàm:

\[
\mathrm{Environment} \rightarrow \mathrm{Result}.
\]

Ví dụ, một cấu hình giảm giá là **dữ liệu bất biến**:

```java
record DiscountConfig(int percent) {
    DiscountConfig {
        if (percent < 0 || percent > 100) {
            throw new IllegalArgumentException(
                "Percent must be between 0 and 100"
            );
        }
    }
}
```

Thay vì để hàm giá tự đọc biến global `DISCOUNT_PERCENT`, hãy truyền cấu hình:

```java
import java.util.function.Function;
import java.util.function.LongUnaryOperator;

class DiscountFunctions {
    static LongUnaryOperator fromConfig(DiscountConfig config) {
        return subtotal -> subtotal
            - subtotal / 100 * config.percent()
            - (subtotal % 100) * config.percent() / 100;
    }

    static Function<DiscountConfig, LongUnaryOperator> policyFactory() {
        return DiscountFunctions::fromConfig;
    }
}
```

Công thức trên thực hiện phép giảm phần nguyên gần đúng theo **cent**:

\[
\mathrm{discount}=
\left\lfloor\frac{\mathrm{subtotal}\times\mathrm{percent}}{100}\right\rfloor
\]

với tiền đề `subtotal >= 0`, `0 <= percent <= 100` và không có lỗi tràn trong các phép tính tương ứng. Công thức tách thương và số dư để tránh phép nhân `subtotal * percent` trực tiếp (có thể tràn ngay cả khi thương cuối nằm trong miền). Tuy vậy, việc tính `(subtotal % 100) * percent` có giới hạn tối đa `99 * 100` nên an toàn với `long`; tích `subtotal / 100 * percent` không vượt `subtotal` trong miền không âm. Trong hệ thống tài chính cần quy tắc làm tròn cụ thể, khả năng kết hợp với thuế/phiếu giảm và chính sách đơn vị tiền tệ.

```java
DiscountConfig tenPercent = new DiscountConfig(10);
LongUnaryOperator tenOff =
    DiscountFunctions.policyFactory().apply(tenPercent);

System.out.println(tenOff.applyAsLong(5_000L)); // 4500
```

Trong ví dụ, `Function<DiscountConfig, LongUnaryOperator>` là **hàm tạo chính sách** từ môi trường bất biến. Đây là một dạng tiêm phụ thuộc bằng hàm: core không biết cấu hình lấy từ file, database hay command line.

### 19.1. Phép tính có môi trường và Reader-like pattern

Có thể khái quát thành:

```java
import java.util.function.Function;

record PricingEnvironment(DiscountConfig discount) {}

Function<PricingEnvironment, LongUnaryOperator> makePolicy =
    env -> DiscountFunctions.fromConfig(env.discount());
```

Trong lập trình hàm, kiểu `Environment → A` thường liên quan đến **Reader pattern**. Một hàm như vậy có thể được hợp thành bằng `andThen` hoặc những combinator phù hợp mà không cần cơ chế reflection/DI container. Tuy nhiên, **không cần gọi mọi `Function<Env,A>` là Monad**; một cấu trúc Reader đầy đủ còn có các phép tổ hợp và luật, còn ở đây ta chỉ đang truyền cấu hình qua hàm.

### 19.2. Khi nào không nên dùng một `Environment` khổng lồ?

```java
// Phản mẫu thiết kế nếu môi trường gom mọi thứ không liên quan:
// record Everything(
//     Database db, Mailer mailer, Clock clock,
//     Logger logger, HttpClient http, ...
// ) {}
```

Truyền một object “mọi dependency của hệ thống” cho mọi hàm có thể biến thành **Service Locator trá hình**, dù không dùng global state. Nó khiến hàm có quyền truy cập **nhiều khả năng hơn nó thật sự cần** và gây khó test/khó kiểm soát hiệu ứng. Hãy giữ môi trường **nhỏ, có ý nghĩa của một phép tính hoặc nhóm quy tắc**.

## 20. Chuyển một lớp OOP đang phụ thuộc cứng sang thiết kế có DI

Giả sử code ban đầu:

```java
// Phản mẫu minh họa:
// class InvoiceService {
//     Invoice create(String orderId) {
//         var order = new SqlOrderRepository().find(orderId);
//         long amount = compute(order);
//         new SmtpMailer().send(order.customer(), amount);
//         return new Invoice(orderId, amount, LocalDate.now());
//     }
// }
```

Trong một lớp, code đang thực hiện đồng thời: tạo adapter SQL, đọc dữ liệu, tính tiền, gửi thư, đọc đồng hồ, tạo hóa đơn. Một lộ trình cải tiến có thể gồm:

1. **Đo/ghi lại hành vi hiện tại bằng test**, nhất là các nhánh không tìm thấy, lỗi tính toán và lỗi gửi thư.
2. **Trích phép tính thuần khiết:** `calculateInvoice(order, policy)` nhận dữ liệu và trả số tiền/hóa đơn chưa phát hành.
3. **Định nghĩa ports đúng nhu cầu:** `OrderReader`, `NotificationSender` hoặc một interface chuyên biệt cho billing.
4. **Chuyển việc tạo implementation ra ngoài:** constructor `InvoiceService(OrderReader, NotificationSender, Clock)`.
5. **Truyền chính sách theo lời gọi** nếu discount/tax rule thay đổi theo giao dịch; hoặc lưu trong constructor nếu policy cố định theo vòng đời service.
6. **Lắp production ở composition root**; giữ class nghiệp vụ độc lập với JDBC/SMTP cụ thể.
7. **Thêm test bằng fake/stub** cho service, và contract/integration test cho adapter thật.
8. **Đánh giá I/O và giao dịch:** gửi email sau commit? retry được không? có cần outbox và idempotency?
9. **Kiểm tra thread safety/lifetime:** singleton có giữ adapter mutable không, có nguồn tài nguyên nào phải đóng không?
10. **Chỉ tối ưu khi cần:** không mở thêm interface hoặc lớp wrapper không có ý nghĩa.

Không nhất thiết phải refactor toàn bộ một lần. Có thể bắt đầu với **trích pure calculations** hoặc **tiêm Clock**, xác minh test ổn định, rồi mới thay adapter lớn hơn. Mỗi bước giữ hành vi hiện có và làm rõ ranh giới, tránh đổi kiến trúc kèm đổi chính sách nghiệp vụ mà không nhận ra.

## 21. Những ngộ nhận và phản mẫu

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| “DI nghĩa là bắt buộc dùng Spring.” | Có thể DI thủ công bằng `new` + constructor/parameter; framework chỉ hỗ trợ wiring/lifecycle. |
| “Dùng interface là đã có DI.” | Nếu class vẫn tự tạo implementation bên trong, phụ thuộc chưa được đưa từ ngoài vào. |
| “Constructor injection và interface injection là cùng một mẫu.” | Constructor injection chỉ nơi nhận; interface có thể là kiểu abstraction. Mẫu interface injection nghĩa hẹp dùng phương thức tiêm riêng. |
| “Mọi lớp cần một interface.” | Không; chỉ trừu tượng khi hợp đồng hoặc hướng phụ thuộc có lợi ích. |
| “`final` làm dependency thread-safe.” | Nó cố định tham chiếu field, không làm bất biến các đối tượng bên trong. |
| “Tiêm `Clock` làm mọi phương thức trở thành pure.” | Hàm đọc Clock vẫn phụ thuộc vào kết quả đọc; pure core có thể nhận `Instant`/`LocalDate` đã chốt. |
| “Lambda truyền qua tham số luôn thuần khiết.” | Lambda có thể capture mutable state, ghi I/O hoặc ném ngoại lệ. |
| “`Function<T,R>` đủ cho mọi adapter.” | Giao diện chuẩn không diễn đạt nhiều thao tác, checked exception và hợp đồng miền phức tạp. |
| “Inject một `Supplier` đồng nghĩa tài nguyên tự đóng.” | Caller/adapter phải quản lý quyền sở hữu và đóng tài nguyên đúng vòng đời. |
| “Test bằng fake chứng minh adapter SQL chạy đúng.” | Fake kiểm tra logic với hợp đồng giả định; adapter thật cần integration/contract test. |
| “Một service singleton luôn an toàn nếu field là `final`.” | Implementation được tiêm có thể mutable hoặc không thread-safe. |
| “DI tự tạo transaction nhất quán.” | Transaction, outbox, idempotency và xử lý lỗi cần thiết kế riêng. |
| “Tiêm policy qua setter trước mỗi request cũng như tham số.” | Setter mutable trên shared service tạo temporal coupling và nguy cơ race; tham số theo lời gọi rõ hơn. |
| “Constructor nhận càng nhiều dependency càng linh hoạt.” | Quá nhiều dependency có thể báo một class đang có quá nhiều trách nhiệm. |
| “Service Locator là DI tốt vì lấy được mọi thứ từ container.” | Truy cập registry từ business logic giấu dependency; composition root nên lắp ngoài rồi truyền tường minh. |
| “Dependency injection là đưa toàn bộ dữ liệu vào một Environment.” | Nên đưa đúng phụ thuộc cần thiết, tránh object khổng lồ cấp quyền truy cập mọi hạ tầng. |
| “Callback tính tiền trả số âm cũng hợp lệ vì caller tự chọn.” | Core nên bảo vệ bất biến kết quả và lỗi tính toán; injection không miễn trừ validation. |
| “Tách core là phải bỏ mọi vòng lặp, OOP và mutation.” | Functional core chủ yếu kiểm soát hiệu ứng và dữ liệu, không cấm mọi cấu trúc ngôn ngữ. |

## 22. Bài tập thực hành có đáp án

### Bài 1 — nhận diện phụ thuộc ẩn

```java
class PromotionService {
    boolean active() {
        return LocalDate.now().getMonthValue() == 12;
    }
}
```

**Yêu cầu:** phụ thuộc nào bị ẩn? Viết lại để test được ngày bất kỳ.

**Đáp án:** phụ thuộc vào **đồng hồ và timezone của môi trường**. Tiêm `Clock` vào constructor rồi dùng `LocalDate.now(clock)`, hoặc tốt hơn nếu chỉ là quyết định nghiệp vụ, truyền `LocalDate today` vào phương thức thuần khiết:

```java
static boolean active(LocalDate today) {
    return today.getMonthValue() == 12;
}
```

### Bài 2 — constructor injection qua interface

Một `ReportService` cần đọc báo cáo qua `ReportRepository`. Hãy thiết kế field, constructor và phương thức `load(id)` mà không tự tạo implementation.

**Đáp án gợi ý:**

```java
interface ReportRepository {
    java.util.Optional<Report> find(String id);
}

final class ReportService {
    private final ReportRepository repository;

    ReportService(ReportRepository repository) {
        this.repository = java.util.Objects.requireNonNull(repository);
    }

    Report load(String id) {
        return repository.find(id)
            .orElseThrow(() -> new IllegalArgumentException("Not found"));
    }
}
```

`Report` là kiểu miền giả định đã được định nghĩa ở dự án. Điểm chính: **không có `new SqlReportRepository()` trong `ReportService`**.

### Bài 3 — phân biệt interface và interface injection theo nghĩa hẹp

Cho `new OrderQueryService(reader)` với `reader` mang kiểu `OrderReader`. Đó là constructor injection hay interface injection?

**Đáp án:** **constructor injection**, trong đó phụ thuộc được **khai báo qua kiểu interface**. Mẫu interface injection theo nghĩa hẹp sẽ yêu cầu class đích implements một interface có phương thức như `injectOrderReader(...)` để một bộ lắp ghép gọi sau khi tạo; cách đó có nguy cơ trạng thái chưa được khởi tạo đủ.

### Bài 4 — tiêm phép biến đổi

Cho `List<String> names`. Hãy viết hàm nhận `Function<String,Integer>` để chuyển mỗi tên thành độ dài.

**Đáp án gợi ý:**

```java
static List<Integer> transform(
    List<String> names,
    java.util.function.Function<String, Integer> rule
) {
    return names.stream().map(rule).toList();
}

List<Integer> lengths = transform(names, String::length);
```

Đây là một phép tiêm hành vi qua tham số; nếu `rule` thuần khiết và `names` chứa dữ liệu hợp lệ, kết quả dễ kiểm thử.

### Bài 5 — đặt policy theo vòng đời

Một `CheckoutService` được chia sẻ cho nhiều request, mỗi request có chính sách giảm giá khác nhau. Bạn sẽ dùng `setDiscountPolicy(...)` trên service hay truyền policy vào `execute(...)`?

**Đáp án:** ưu tiên **tham số policy theo mỗi lời gọi** để tránh thay đổi field dùng chung giữa các request. Chỉ đặt trong constructor nếu policy thực sự cố định suốt vòng đời instance hoặc mỗi instance có scope phù hợp.

### Bài 6 — kiểm tra tính thuần khiết

```java
AtomicInteger calls = new AtomicInteger();
Function<Integer, Integer> f = x -> {
    calls.incrementAndGet();
    return x * 2;
};
```

**Câu hỏi:** vì sao không thể coi `f` là pure chỉ vì kiểu là `Function`?

**Đáp án:** `f` sửa state bên ngoài qua `calls.incrementAndGet()`, nên có tác dụng phụ quan sát được; capture biến *effectively final* không làm đối tượng được tham chiếu bất biến. Có thể tách phép tính `x -> x * 2` và đo số lần gọi trong một lớp điều phối/kiểm thử riêng.

### Bài 7 — fake repository

Cho cổng `OrderReader.find(String) -> Optional<Order>`. Hãy tạo fake trả dữ liệu từ Map.

**Đáp án:** triển khai `MapOrderReader` như mục 5, lưu `Map.copyOf(data)` và trả `Optional.ofNullable(data.get(id))`. Với dữ liệu không tồn tại, trả `Optional.empty()`; với lỗi giả lập, fake có thể ném loại exception đúng contract để test các nhánh lỗi.

### Bài 8 — kiểm thử trước và sau lỗi

Với `CheckoutService.execute`, giỏ hàng không tồn tại và `ReceiptSink` ghi lại số lần `publish`. Điều gì cần assert?

**Đáp án:** phương thức ném lỗi “không tìm thấy”; **sink chưa được gọi**; không có `Receipt` thành công. Nếu giỏ hàng hợp lệ, assert tổng tiền đúng, thời gian từ fixed Clock và sink nhận đúng một biên nhận.

### Bài 9 — checked exception trong callback

`Files::readString` có thể ném `IOException`. Có thể truyền trực tiếp vào `Function<Path,String>` mà không xử lý lỗi không?

**Đáp án:** không; `Function.apply` không khai báo checked `IOException`. Có thể dùng interface chuyên biệt `IOFunction<Path,String>` với `throws IOException`, hoặc `TextFileReader` có hợp đồng đọc file rõ. Không nuốt mọi lỗi rồi trả chuỗi rỗng để ép chữ ký.

### Bài 10 — vòng đời tài nguyên

Vì sao tiêm một `InputStream` đã mở vào singleton có thể sai?

**Đáp án:** stream có vòng đời riêng, có thể chỉ đọc một lần, cần đóng và không nhất thiết an toàn đa luồng. Thường nên inject một factory/port mở tài nguyên cho mỗi tác vụ rồi đóng bằng `try-with-resources`, hoặc tổ chức dependency theo scope thích hợp.

### Bài 11 — phân loại Dependency Inversion

`OrderQueryService` biết `OrderReader`; `JdbcOrderReader` implements `OrderReader`; composition root tạo `JdbcOrderReader` rồi truyền cho service. Đâu là DI, đâu là DIP?

**Đáp án:** **DI** là hành động truyền `JdbcOrderReader` vào constructor service. **DIP** là việc module cấp cao `OrderQueryService` phụ thuộc vào cổng `OrderReader` chứ không phụ thuộc chi tiết JDBC. Hai điều phối hỗ trợ nhau nhưng không phải cùng một khái niệm.

### Bài 12 — refactor một lớp phụ thuộc cứng

```java
class UserNotifier {
    void notify(String userId) {
        EmailGateway gateway = new EmailGateway();
        gateway.send(userId, "Hello");
    }
}
```

**Yêu cầu:** giả sử `EmailGateway` có thể thay bằng một adapter ghi nhận trong test; hãy thiết kế lại bằng interface và constructor.

**Đáp án gợi ý:**

```java
interface MessageSender {
    void send(String recipientId, String body);
}

final class UserNotifier {
    private final MessageSender sender;

    UserNotifier(MessageSender sender) {
        this.sender = java.util.Objects.requireNonNull(sender);
    }

    void notify(String userId) {
        sender.send(userId, "Hello");
    }
}
```

Đặt implementation gửi email thật tại composition root, còn test có thể truyền spy ghi lại `recipientId` và `body`. Đừng nhầm việc thay adapter với việc làm `notify` thành pure function: nó vẫn điều phối hiệu ứng gửi thông báo.

### Bài 13 — functional core với cấu hình

Cho `DiscountConfig(percent)` và `LongUnaryOperator`. Tại sao nên xây policy từ một config **bất biến** thay vì để callback tự đọc `GlobalConfig.percent` mỗi lần?

**Đáp án:** vì một snapshot cố định làm kết quả phụ thuộc vào đầu vào và cấu hình đã chốt, dễ tái lập trong test và tránh sự thay đổi ngầm giữa các phần của một tính toán. Nếu chính sách cần cập nhật theo thời gian thực, lớp điều phối quyết định **khi nào lấy snapshot** rồi truyền vào.

### Bài 14 — chọn cách tiêm phù hợp

Phân loại:

1. `CustomerRepository` dùng ở mọi lần gọi của `CustomerService`.
2. Hàm đổi `Person` thành `PersonView` được chọn theo từng báo cáo.
3. `Clock` dùng trong service cần test theo ngày cố định.
4. `PaymentGateway` gồm các thao tác authorize/capture.
5. `Predicate<Order>` chọn đơn thuộc một chiến dịch.

**Đáp án:** (1) constructor injection, thường nhận qua interface; (2) tham số `Function<Person,PersonView>`; (3) constructor injection của `Clock` hoặc truyền ngày đã chốt vào pure core; (4) cổng interface chuyên biệt, có thể tiêm qua constructor; (5) tham số `Predicate<Order>`.

### Bài 15 — vì sao DI không đủ cho tính đúng giao dịch?

Giả sử use case gọi `repository.save(order)` rồi `email.send(receipt)`. Nếu lưu DB thành công nhưng email thất bại, DI có tự rollback cả hai không?

**Đáp án:** không. DI chỉ lắp phụ thuộc; DB transaction không tự mở rộng tới dịch vụ email. Cần chính sách nhất quán: outbox, retry/idempotency, đánh dấu trạng thái thông báo, hoặc workflow khác theo yêu cầu. Không dùng kết quả test với fake để kết luận hệ thống phân tán sẽ có atomicity.

## 23. Checklist áp dụng DI trong Java kết hợp lập trình hàm

1. **Liệt kê khả năng bên ngoài mà thành phần cần:** repository, clock, mã ngẫu nhiên, gateway, logger, publisher, v.v.
2. **Phân biệt dependency với dữ liệu:** `orderId` khác `OrderRepository`; `LocalDate today` khác khả năng đọc `Clock`.
3. **Chọn nơi tiêm theo vòng đời:** phụ thuộc bắt buộc ổn định → constructor; policy thay đổi từng request → tham số.
4. **Đánh giá abstraction:** interface cho port/hợp đồng miền, `Function`/`Predicate` cho một hành vi nhỏ có kiểu rõ.
5. **Giữ phụ thuộc bắt buộc là `final` khi hợp lý** và từ chối `null` ở constructor; nhớ rằng `final` không làm đối tượng được tham chiếu thread-safe.
6. **Không tự khởi tạo adapter trong business logic:** chuyển quyết định wiring đến composition root.
7. **Không tìm dependency từ registry global trong core:** tránh service locator và trạng thái ẩn.
8. **Tách logic thuần khiết khỏi I/O:** đọc dữ liệu ở lớp ngoài, tính qua hàm giá trị, thực hiện hiệu ứng ở ranh giới.
9. **Truyền Clock/ID generator khi cần kiểm thử:** sử dụng `Clock.fixed` và stub `Supplier`; không đưa nguồn cố định vào production nhạy cảm.
10. **Giữ callback stateless khi áp dụng tư duy hàm:** không tự tin rằng lambda là pure chỉ vì nó implements `Function`.
11. **Xác thực dữ liệu và kết quả policy:** một dependency được tiêm vẫn có thể vi phạm bất biến miền hoặc trả `null` trái hợp đồng.
12. **Định nghĩa rõ kênh lỗi:** missing, invalid input, checked exception và lỗi hạ tầng không phải cùng một trạng thái.
13. **Kiểm soát scope và đồng thời:** service singleton có thể được dùng đồng thời; adapter mutable cần hợp đồng an toàn luồng.
14. **Quản lý vòng đời tài nguyên:** file, transaction, HTTP client, cursor có quy tắc mở/đóng riêng; không giao cho DI tự đoán.
15. **Không trộn DI với đảm bảo transaction:** thiết kế retry, outbox, idempotency và nhất quán ở đúng tầng.
16. **Viết test cho core và service riêng:** core kiểm tra đầu vào–đầu ra; service kiểm tra thứ tự gọi, lỗi và hiệu ứng.
17. **Test adapter thật theo contract:** fake không thay thế integration test SQL/HTTP.
18. **Tránh vòng phụ thuộc và constructor “khổng lồ”:** xem lại trách nhiệm và hướng phụ thuộc, không che bằng object chứa mọi dịch vụ.
19. **Không lạm dụng interface/higher-order abstraction:** ưu tiên API được người đọc hiểu và bảo trì.
20. **Refactor từng bước:** giữ hành vi hiện tại, đưa phụ thuộc ẩn ra ngoài, rồi cải thiện ranh giới của những hàm cần tính thuần khiết.

**Kết luận:** Dependency injection bằng **constructor**, **giao diện/port** hoặc **tham số hàm** là ba cách phối hợp để làm hiện rõ **thành phần đang cần gì** và **ai quyết định implementation hoặc chính sách**. Constructor injection thích hợp cho các khả năng bắt buộc sống cùng dịch vụ; interface giúp module nghiệp vụ phụ thuộc vào hợp đồng thay vì chi tiết hạ tầng; hàm truyền qua tham số phù hợp với quy tắc ngắn, có thể hợp thành và thay đổi theo từng lần gọi. Khi kết hợp với **functional core / imperative shell**, kiểm soát dữ liệu bất biến, lỗi và vòng đời, DI giúp Java OOP dễ kiểm thử và suy luận hơn — nhưng không tự biến I/O thành pure function, cũng không thay thế đồng bộ, transaction hay các bất biến nghiệp vụ.
