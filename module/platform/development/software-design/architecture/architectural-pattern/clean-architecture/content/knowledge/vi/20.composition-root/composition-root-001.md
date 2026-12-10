# Composition root như nơi ghép nối các implementation thành ứng dụng chạy được

## 1. Một hệ thống có đủ interface vẫn có thể chưa chạy được

Giả sử bạn đã tách một chức năng phát hành báo giá giao hàng thành các thành phần:

- Domain có `Order`, `ShippingQuote` và chính sách tính phí.
- Use case có `QuoteShippingInputPort` và `QuoteShippingInteractor`.
- Application định nghĩa `OrderReader`, `QuoteStore`, `QuoteIdGenerator`.
- Adapter hiện thực các port bằng JDBC, API hoặc bộ nhớ.
- Controller/CLI chỉ gọi input port.

Các class này có thể biên dịch riêng lẻ, nhưng **chưa có object graph**: ai tạo `QuoteShippingInteractor`, truyền `OrderReader` nào, cung cấp đồng hồ nào, mở connection pool khi nào và đóng tài nguyên ra sao?

Nếu mỗi lớp tự giải quyết bằng `new` hoặc tra cứu container thì hệ thống rất dễ có dependency ẩn, vòng phụ thuộc, cấu hình sai môi trường và các class chính sách gắn chặt với hạ tầng.

**Composition root** là nơi **chọn các implementation cụ thể, tạo/cấu hình dependency và lắp chúng thành ứng dụng hoạt động được**. Nó thường nằm ở **entry point/khởi động** của một ứng dụng hoặc một tiến trình, ở phía ngoài các tầng chính sách.

Ví dụ phản mẫu:

```java
// Chống ví dụ: controller tự biết và tạo hạ tầng.
public final class ShippingController {
    public QuoteShippingResult quote(String orderId) {
        OrderReader orders = new JdbcOrderReader(createDataSource());
        QuoteStore store = new JdbcQuoteStore(createDataSource());
        QuoteShippingInputPort useCase = new QuoteShippingInteractor(
                orders, store, new UuidQuoteIdGenerator(),
                Clock.systemUTC(), new ShippingFeePolicy());
        return useCase.issue(new QuoteShippingCommand(orderId));
    }
}
```

Đây là mã **minh họa chống ví dụ**, không phải tệp tự biên dịch: `createDataSource()` và một số adapter chưa được khai báo. Vấn đề không phải từ khóa `new` tự thân; vấn đề là **lớp xử lý giao thức đang sở hữu quyết định lắp ghép hạ tầng**, tạo nhiều `DataSource` và khiến controller phải thay đổi mỗi khi cấu trúc graph hoặc nhà cung cấp thay đổi.

Bài học thuộc chương **Composition Root** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo mục tiêu module, ta áp dụng Clean Architecture để tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**; thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi hơn.

**Mục tiêu học tập:** Sau bài này, bạn có thể xác định vị trí composition root; phân biệt dependency graph với luồng runtime; lắp ghép bằng Java thuần hoặc IoC container; quản lý configuration, resource lifetime và scope; tổ chức nhiều entry point; kiểm thử wiring; nhận biết các phản mẫu như service locator và tự tạo adapter trong use case.

## 2. Định nghĩa: composition root là điểm cấu hình object graph

Composition root không nhất thiết là một class mang tên `CompositionRoot`. Nó có thể là:

- Method `main()` và một vài hàm cấu hình khởi động.
- Module khởi tạo của HTTP server, background worker hay CLI.
- Một tập `@Configuration`/`@Bean`, module dependency injection hoặc bootstrap function.
- Entry point của desktop/mobile app, command handler hoặc một process khác.

Nhiệm vụ chính gồm:

1. **Đọc và xác thực cấu hình triển khai** theo môi trường: endpoint, thông tin kết nối, timeout, feature flags cần thiết.
2. **Chọn implementation của mỗi port**: JDBC hay HTTP gateway, clock thật, ID generator, notifier.
3. **Tạo object và inject dependency**: interactor nhận port; controller nhận input port; presenter nhận configuration hiển thị.
4. **Quản lý lifetime** của resource: connection pool, HTTP client, cache, thread pool, consumer và shutdown hooks.
5. **Gắn các yếu tố xuyên suốt** nếu kiến trúc cần: transaction decorator, logging/tracing, retry với giới hạn, authorization boundary.
6. **Phát hiện lỗi cấu hình sớm**: thiếu biến môi trường, trùng bean, sai graph, cấu hình URL không hợp lệ.
7. **Khởi chạy entry point** sau khi graph sẵn sàng; hỗ trợ đóng các thành phần đúng thứ tự khi dừng.

**Composition root không nên quyết định nghiệp vụ.** Nó có thể chọn một `ShippingFeePolicy` theo cấu hình được phê duyệt, nhưng phép tính ngưỡng miễn phí vận chuyển và điều kiện phát hành báo giá phải nằm trong domain/application.

### 2.1. Thứ mà composition root thực sự tạo

```text
Bootstrap / composition root
  ├── Config (đọc và xác thực)
  ├── DataSource / HTTP client (resources)
  ├── JdbcOrderReader implements OrderReader
  ├── JdbcQuoteStore implements QuoteStore
  ├── UuidQuoteIdGenerator implements QuoteIdGenerator
  ├── Clock.systemUTC()
  ├── ShippingFeePolicy
  ├── QuoteShippingInteractor implements QuoteShippingInputPort
  └── ShippingController / QuoteShippingCli
         └── nhận QuoteShippingInputPort qua constructor
```

Object graph là **cấu trúc tham chiếu dependency**. Nó khác với **sơ đồ chức năng**: lúc chạy, controller gọi use case; use case gọi adapter thông qua port; nhưng khi khởi động, composition root biết và nối các object cụ thể.

### 2.2. Khi nào quá trình lắp ghép diễn ra?

Nói “ở startup” là cách hiểu mặc định hữu ích, nhưng không phải mọi object đều phải tạo ngay lập tức. Composition root có thể đăng ký **factory** để tạo object theo request, job hoặc tenant, miễn:

- Factory và quyền chọn implementation được quản lý tại ranh giới phù hợp.
- Chính sách nghiệp vụ không trực tiếp tra cứu container hoặc lắp ghép tài nguyên kỹ thuật.
- Lifetime, giới hạn số lượng object và xử lý lỗi khởi tạo được định nghĩa.

Một process thường có một **composition root logic** dù nó được chia ra thành nhiều method/module cấu hình. Các process độc lập như API server, CLI migration và background consumer có thể có **những root riêng**, dùng lại domain/application nhưng lắp adapter khác nhau.

## 3. Dependency Rule: vì sao root được biết cả phía trong lẫn phía ngoài?

Theo Dependency Rule, **mã ở tầng trong không phụ thuộc tên hoặc kiểu thuộc tầng ngoài**. Composition root nằm ở phía ngoài và có nhiệm vụ nối các triển khai cụ thể, nên nó **được phép import cả application, domain và adapter**.

```mermaid
flowchart TB
  subgraph Outer["Tầng ngoài / entry point"]
    ROOT["Composition root"]
    CLI["CLI / HTTP controller"]
    JDBC["JDBC / in-memory adapters"]
    ID["UUID generator"]
  end
  subgraph App["Application"]
    INPUT["QuoteShippingInputPort"]
    UC["QuoteShippingInteractor"]
    ORDERS["OrderReader"]
    STORE["QuoteStore"]
    IDPORT["QuoteIdGenerator"]
  end
  subgraph Dom["Domain"]
    FEE["ShippingFeePolicy"]
    QUOTE["Order / ShippingQuote"]
  end
  CLI --> INPUT
  UC -.->|"implements"| INPUT
  UC --> ORDERS
  UC --> STORE
  UC --> IDPORT
  UC --> FEE
  UC --> QUOTE
  JDBC -.->|"implements"| ORDERS
  JDBC -.->|"implements"| STORE
  ID -.->|"implements"| IDPORT
  ROOT --> CLI
  ROOT --> JDBC
  ROOT --> ID
  ROOT --> UC
  ROOT --> FEE
```

Các mũi tên mô tả **phụ thuộc mã nguồn/quan hệ hiện thực**. Việc `ROOT` biết `JdbcQuoteStore` là bình thường; việc `QuoteShippingInteractor` import `JdbcQuoteStore` là dấu hiệu đi ngược ranh giới.

| Thành phần | Được biết | Không nên biết |
| --- | --- | --- |
| Domain | Java core và kiểu miền | Bootstrap, controller, SQL, Spring, provider SDK |
| Application/use case | Domain và các port application | Adapter cụ thể, IoC container, cấu hình hạ tầng |
| Controller/entry adapter | Input port, command/result, giao thức tương ứng | Cách dựng graph, credentials của DB |
| Persistence/network adapter | Port, domain data, thư viện kỹ thuật | Quy tắc use case không cần thiết |
| Composition root | Tất cả type cần để lắp graph | Không chứa chính sách nghiệp vụ lõi |

### 3.1. Ba khái niệm dễ nhầm: DIP, DI và IoC container

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Dependency Inversion Principle (DIP)** | Phụ thuộc mã nguồn hướng vào abstraction nào? | Interactor biết `OrderReader` thay vì `JdbcOrderReader` |
| **Dependency Injection (DI)** | Object nhận dependency từ bên ngoài bằng cách nào? | `new QuoteShippingInteractor(reader, store, ids, clock, policy)` |
| **IoC container** | Công cụ nào quản lý việc tạo/nối các object? | Spring quản lý `@Bean` và constructor injection |

DI có thể làm **thủ công**, không cần Spring. Dùng Spring cũng không tự bảo đảm DIP: nếu interactor inject trực tiếp `JpaOrderRepository` của adapter thì phụ thuộc vẫn bị khóa vào chi tiết. Ngược lại, dùng `new` trong một **composition root** không phá Dependency Rule.

### 3.2. Compile-time dependency khác runtime flow

```mermaid
sequenceDiagram
    participant R as Composition root
    participant A as CLI adapter
    participant U as InputPort / Interactor
    participant P as OrderReader port
    participant M as InMemoryOrderReader
    participant D as ShippingFeePolicy
    participant S as QuoteStore / InMemoryQuoteStore
    R->>M: new adapter + cấu hình
    R->>U: new Interactor(M, S, ID, Clock, D)
    R->>A: new CLI(U)
    Note over R,A: Graph đã sẵn sàng
    A->>U: issue(QuoteShippingCommand)
    U->>P: findById(orderId)
    P->>M: dispatch implementation
    M-->>U: Order
    U->>D: feeFor(Order)
    D-->>U: feeVnd
    U->>S: save(ShippingQuote)
    U-->>A: QuoteShippingResult
```

Ở runtime, lời gọi có thể đi từ use case ra adapter thông qua interface. Điều đó **không** có nghĩa application import adapter. Hãy kiểm tra hướng import để đánh giá Dependency Rule, và kiểm tra object graph để đánh giá wiring.

## 4. Ví dụ xuyên suốt: lắp một ứng dụng CLI báo giá giao hàng

Ta xây một ứng dụng nhỏ **có thể chạy bằng Java 17** mà không cần framework:

1. CLI nhận mã đơn hàng, ví dụ `O-42`.
2. Use case đọc đơn thông qua `OrderReader`.
3. Domain policy tính phí: đơn từ **500.000 VNĐ** được miễn phí; còn lại nội thành **25.000 VNĐ**, ngoại thành **40.000 VNĐ**.
4. Use case lấy mã báo giá từ `QuoteIdGenerator`, lấy thời điểm từ `Clock` và lưu `ShippingQuote` qua `QuoteStore`.
5. CLI hiển thị kết quả hoặc thông báo không tìm thấy đơn.
6. Composition root quyết định phiên bản ví dụ dùng adapter in-memory và UUID; production có thể thay adapter JDBC/API.

Các mức phí và ngưỡng là **giả định học tập**, không phải quy định vận chuyển. Mỗi khối Java dưới đây là **một tệp theo đường dẫn ghi trong comment**, không ghép nhiều class public vào cùng một tệp. Các phần domain/application không import framework hoặc package adapter.

### 4.1. Cấu trúc package minh họa

```text
src/
  example/
    domain/
      Order.java
      QuoteId.java
      ShippingQuote.java
      ShippingFeePolicy.java
    application/
      QuoteShippingCommand.java
      QuoteShippingResult.java
      QuoteShippingInputPort.java
      OrderReader.java
      QuoteStore.java
      QuoteIdGenerator.java
      OrderNotFound.java
      QuoteShippingInteractor.java
    adapter/
      memory/
        InMemoryOrderReader.java
        InMemoryQuoteStore.java
      id/
        UuidQuoteIdGenerator.java
      cli/
        QuoteShippingCli.java
    bootstrap/
      CliCompositionRoot.java
      Main.java
```

Đây là sơ đồ của **ví dụ một process CLI**. Trong dự án lớn có thể chia thành nhiều module theo dependency rules thay vì chỉ dùng package. Không cần thêm lớp chỉ vì một thư mục có tên như vậy.

### 4.2. Domain: entity/snapshot và phép tính nghiệp vụ

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(String id, long subtotalVnd, Zone zone) {
    public enum Zone { INNER_CITY, OUTER_CITY }

    public Order {
        if (id == null || id.isBlank() || subtotalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(zone, "zone");
    }
}
```

```java
// example/domain/QuoteId.java
package example.domain;

public record QuoteId(String value) {
    public QuoteId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Mã báo giá không hợp lệ");
        }
    }
}
```

```java
// example/domain/ShippingFeePolicy.java
package example.domain;

import java.util.Objects;

public final class ShippingFeePolicy {
    public long feeVndFor(Order order) {
        Objects.requireNonNull(order, "order");
        if (order.subtotalVnd() >= 500_000L) return 0L;
        return order.zone() == Order.Zone.INNER_CITY
                ? 25_000L : 40_000L;
    }
}
```

```java
// example/domain/ShippingQuote.java
package example.domain;

import java.time.Instant;
import java.util.Objects;

public record ShippingQuote(
        QuoteId id,
        String orderId,
        long shippingFeeVnd,
        long totalVnd,
        Instant issuedAt) {

    public ShippingQuote {
        Objects.requireNonNull(id, "id");
        Objects.requireNonNull(issuedAt, "issuedAt");
        if (orderId == null || orderId.isBlank()
                || shippingFeeVnd < 0 || totalVnd < shippingFeeVnd) {
            throw new IllegalArgumentException("Báo giá không hợp lệ");
        }
    }
}
```

Domain quyết định mức phí và điều kiện dữ liệu có ý nghĩa nghiệp vụ. Nó không biết giá sẽ được đọc từ SQL, API, cache hay `Map`. `ShippingQuote` là **snapshot bất biến của một báo giá**, không tự chứng minh quy tắc uniqueness hoặc idempotency của thao tác tạo báo giá.

### 4.3. Application: command, result và các port

```java
// example/application/QuoteShippingCommand.java
package example.application;

public record QuoteShippingCommand(String orderId) {
    public QuoteShippingCommand {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn hàng");
        }
        orderId = orderId.strip();
    }
}
```

```java
// example/application/QuoteShippingResult.java
package example.application;

import java.time.Instant;

public record QuoteShippingResult(
        String quoteId,
        String orderId,
        long shippingFeeVnd,
        long totalVnd,
        Instant issuedAt) {}
```

```java
// example/application/QuoteShippingInputPort.java
package example.application;

@FunctionalInterface
public interface QuoteShippingInputPort {
    QuoteShippingResult issue(QuoteShippingCommand command);
}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String id);
}
```

```java
// example/application/QuoteStore.java
package example.application;

import example.domain.ShippingQuote;

@FunctionalInterface
public interface QuoteStore {
    void save(ShippingQuote quote);
}
```

```java
// example/application/QuoteIdGenerator.java
package example.application;

import example.domain.QuoteId;

@FunctionalInterface
public interface QuoteIdGenerator {
    QuoteId nextId();
}
```

```java
// example/application/OrderNotFound.java
package example.application;

public final class OrderNotFound extends RuntimeException {
    public OrderNotFound(String id) {
        super("Không tìm thấy đơn: " + id);
    }
}
```

Ba outbound ports diễn đạt **năng lực application cần**, không mô tả kỹ thuật triển khai:

- `OrderReader`: tìm một đơn để tính phí.
- `QuoteStore`: lưu báo giá đã phát hành.
- `QuoteIdGenerator`: cấp mã báo giá thuộc domain.

`QuoteShippingInputPort` lại là **input port** mà CLI/controller gọi để yêu cầu một tình huống sử dụng. Tất cả interface nằm ở **application** vì ứng dụng xác định ngữ nghĩa của các khả năng này.

### 4.4. Interactor chỉ nhận dependency qua constructor

```java
// example/application/QuoteShippingInteractor.java
package example.application;

import example.domain.Order;
import example.domain.QuoteId;
import example.domain.ShippingFeePolicy;
import example.domain.ShippingQuote;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

public final class QuoteShippingInteractor
        implements QuoteShippingInputPort {

    private final OrderReader orders;
    private final QuoteStore quotes;
    private final QuoteIdGenerator ids;
    private final Clock clock;
    private final ShippingFeePolicy feePolicy;

    public QuoteShippingInteractor(
            OrderReader orders,
            QuoteStore quotes,
            QuoteIdGenerator ids,
            Clock clock,
            ShippingFeePolicy feePolicy) {
        this.orders = Objects.requireNonNull(orders, "orders");
        this.quotes = Objects.requireNonNull(quotes, "quotes");
        this.ids = Objects.requireNonNull(ids, "ids");
        this.clock = Objects.requireNonNull(clock, "clock");
        this.feePolicy = Objects.requireNonNull(feePolicy, "feePolicy");
    }

    @Override
    public QuoteShippingResult issue(QuoteShippingCommand command) {
        Objects.requireNonNull(command, "command");
        Order order = orders.findById(command.orderId())
                .orElseThrow(() -> new OrderNotFound(command.orderId()));

        long feeVnd = feePolicy.feeVndFor(order);
        long totalVnd = Math.addExact(order.subtotalVnd(), feeVnd);
        QuoteId id = ids.nextId();
        Instant issuedAt = clock.instant();
        ShippingQuote quote = new ShippingQuote(
                id, order.id(), feeVnd, totalVnd, issuedAt);
        quotes.save(quote);

        return new QuoteShippingResult(
                id.value(), order.id(), feeVnd, totalVnd, issuedAt);
    }
}
```

Interactor biết các **interface** và kiểu domain/JDK. Nó không import `InMemoryOrderReader`, `UuidQuoteIdGenerator`, `System.out` hoặc IoC container.

`java.time.Clock` đã là abstraction của Java, vì vậy ví dụ không tạo thêm `TimeSource` riêng. Trong test có thể truyền `Clock.fixed(...)`. Nếu hệ thống thật cần ngữ nghĩa nguồn thời gian đặc biệt, use case có thể sở hữu một port thích hợp, nhưng **không thêm wrapper chỉ để tăng số interface**.

### 4.5. Adapter trong bộ nhớ: đọc đơn

```java
// example/adapter/memory/InMemoryOrderReader.java
package example.adapter.memory;

import example.application.OrderReader;
import example.domain.Order;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public final class InMemoryOrderReader implements OrderReader {
    private final Map<String, Order> data;

    public InMemoryOrderReader(Map<String, Order> data) {
        this.data = Map.copyOf(Objects.requireNonNull(data, "data"));
    }

    @Override
    public Optional<Order> findById(String id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

Đây là một adapter phù hợp để học, demo hoặc test. Vì map được copy vào lúc khởi tạo, thay đổi `Map` nguồn bên ngoài không sửa dữ liệu trong adapter. Nếu ứng dụng cần ghi/cập nhật đơn trong bộ nhớ, cần thiết kế abstraction và đồng bộ riêng thay vì giả vờ một map bất biến là database.

### 4.6. Adapter trong bộ nhớ: lưu báo giá

```java
// example/adapter/memory/InMemoryQuoteStore.java
package example.adapter.memory;

import example.application.QuoteStore;
import example.domain.QuoteId;
import example.domain.ShippingQuote;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class InMemoryQuoteStore implements QuoteStore {
    private final ConcurrentHashMap<QuoteId, ShippingQuote> data =
            new ConcurrentHashMap<>();

    @Override
    public void save(ShippingQuote quote) {
        Objects.requireNonNull(quote, "quote");
        if (data.putIfAbsent(quote.id(), quote) != null) {
            throw new IllegalStateException("QuoteId bị trùng");
        }
    }

    // Phương thức quan sát phục vụ demo/test adapter; không nằm trong port.
    public Optional<ShippingQuote> findLocal(QuoteId id) {
        return Optional.ofNullable(data.get(id));
    }
}
```

`ConcurrentHashMap.putIfAbsent` chỉ bảo vệ tính duy nhất của **QuoteId trong process này**. Dữ liệu không bền vững qua restart, không được chia sẻ giữa nhiều instance và không bảo đảm idempotency của một ý định nghiệp vụ. Khi thay bằng database, cần unique constraint, giao dịch và chính sách retry/duplicate phù hợp.

### 4.7. Adapter cấp mã báo giá

```java
// example/adapter/id/UuidQuoteIdGenerator.java
package example.adapter.id;

import example.application.QuoteIdGenerator;
import example.domain.QuoteId;
import java.util.UUID;

public final class UuidQuoteIdGenerator implements QuoteIdGenerator {
    @Override
    public QuoteId nextId() {
        return new QuoteId(UUID.randomUUID().toString());
    }
}
```

Interactor yêu cầu `QuoteId`, không biết thuật toán sinh UUID. Có thể cấu hình adapter khác khi cần, miễn giữ ngữ nghĩa và ràng buộc của port. UUID có xác suất trùng rất thấp nhưng không phải một cơ chế chứng minh tuyệt đối không trùng; storage vẫn phải bảo vệ uniqueness.

### 4.8. CLI adapter chỉ gọi input port

```java
// example/adapter/cli/QuoteShippingCli.java
package example.adapter.cli;

import example.application.OrderNotFound;
import example.application.QuoteShippingCommand;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingResult;
import java.io.PrintStream;
import java.util.Objects;

public final class QuoteShippingCli {
    private final QuoteShippingInputPort input;
    private final PrintStream out;
    private final PrintStream err;

    public QuoteShippingCli(
            QuoteShippingInputPort input, PrintStream out, PrintStream err) {
        this.input = Objects.requireNonNull(input, "input");
        this.out = Objects.requireNonNull(out, "out");
        this.err = Objects.requireNonNull(err, "err");
    }

    public int run(String[] args) {
        if (args == null || args.length != 1 || args[0].isBlank()) {
            err.println("Cách dùng: Main <orderId>");
            return 2;
        }
        try {
            QuoteShippingResult result =
                    input.issue(new QuoteShippingCommand(args[0]));
            out.printf("quoteId=%s%n", result.quoteId());
            out.printf("orderId=%s%n", result.orderId());
            out.printf("shippingFeeVnd=%d%n", result.shippingFeeVnd());
            out.printf("totalVnd=%d%n", result.totalVnd());
            out.printf("issuedAt=%s%n", result.issuedAt());
            return 0;
        } catch (OrderNotFound ex) {
            err.println("Không tìm thấy đơn hàng");
            return 3;
        }
    }
}
```

CLI biết giao thức dòng lệnh, mã thoát và cách in output; nó chỉ gọi `QuoteShippingInputPort`. Việc inject `PrintStream` giúp unit test không phải thay đổi `System.out`/`System.err` toàn cục. Không nên log trực tiếp toàn bộ exception/hệ thống nội bộ ra output người dùng.

### 4.9. Composition root thủ công: lắp graph tại bootstrap

```java
// example/bootstrap/CliCompositionRoot.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import example.adapter.id.UuidQuoteIdGenerator;
import example.adapter.memory.InMemoryOrderReader;
import example.adapter.memory.InMemoryQuoteStore;
import example.application.OrderReader;
import example.application.QuoteIdGenerator;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingInteractor;
import example.application.QuoteStore;
import example.domain.Order;
import example.domain.ShippingFeePolicy;
import java.io.PrintStream;
import java.time.Clock;
import java.util.Map;
import java.util.Objects;

public final class CliCompositionRoot {
    private CliCompositionRoot() {}

    public static QuoteShippingCli build(
            Clock clock, PrintStream out, PrintStream err) {
        Objects.requireNonNull(clock, "clock");

        OrderReader orders = new InMemoryOrderReader(Map.of(
                "O-42", new Order(
                        "O-42", 200_000L, Order.Zone.INNER_CITY),
                "O-500", new Order(
                        "O-500", 500_000L, Order.Zone.OUTER_CITY)));
        QuoteStore quotes = new InMemoryQuoteStore();
        QuoteIdGenerator ids = new UuidQuoteIdGenerator();
        ShippingFeePolicy policy = new ShippingFeePolicy();

        QuoteShippingInputPort input = new QuoteShippingInteractor(
                orders, quotes, ids, clock, policy);
        return new QuoteShippingCli(input, out, err);
    }
}
```

```java
// example/bootstrap/Main.java
package example.bootstrap;

import java.time.Clock;

public final class Main {
    private Main() {}

    public static void main(String[] args) {
        QuoteShippingCliAdapterRunner.run(args);
    }

    // Cách viết gọn: đặt hàm chạy ngay bên trong entry point.
    private static final class QuoteShippingCliAdapterRunner {
        private static void run(String[] args) {
            int code = CliCompositionRoot.build(
                    Clock.systemUTC(), System.out, System.err).run(args);
            if (code != 0) System.exit(code);
        }
    }
}
```

**Quan sát điểm quan trọng:** `CliCompositionRoot` được phép import **adapter cụ thể** và **use case**; `QuoteShippingInteractor` không cần biết cách root tạo nó. Toàn bộ các class trong ví dụ sử dụng Java 17+ và thư viện chuẩn; Spring không bắt buộc.

Có thể viết `Main.main` ngắn hơn bằng cách gọi trực tiếp `CliCompositionRoot.build(...).run(args)`; nested runner ở đây chỉ minh họa việc tách bước chạy khỏi khâu dựng graph. Đối với ứng dụng thực, cần cân nhắc cách trả exit code và cách đóng tài nguyên trước khi thoát.

**Kết quả ví dụ** (ID và `issuedAt` thay đổi theo mỗi lần chạy):

```text
> java -cp out example.bootstrap.Main O-42
quoteId=<UUID mới>
orderId=O-42
shippingFeeVnd=25000
totalVnd=225000
issuedAt=<Instant UTC khi chạy>
```

Đơn `O-500` đạt ngưỡng miễn phí nên `shippingFeeVnd=0`. Mã đơn không tồn tại được CLI báo lỗi với exit code 3. Đây là dữ liệu mẫu lưu trong bộ nhớ, **không phải hệ thống lưu trữ production**.

### 4.10. Chúng ta đã ghép những gì?

| Object được dựng | Concrete implementation | Interface/bên tiêu thụ |
| --- | --- | --- |
| `orders` | `InMemoryOrderReader` | `OrderReader` mà interactor cần |
| `quotes` | `InMemoryQuoteStore` | `QuoteStore` mà interactor cần |
| `ids` | `UuidQuoteIdGenerator` | `QuoteIdGenerator` mà interactor cần |
| `clock` | `Clock.systemUTC()` do entry point chọn | `Clock` mà interactor cần |
| `policy` | `ShippingFeePolicy` | Logic domain được interactor sử dụng |
| `input` | `QuoteShippingInteractor` | `QuoteShippingInputPort` mà CLI gọi |
| `cli` | `QuoteShippingCli` | Entry adapter nhận input port và streams |

Root tập trung **quyết định cấu hình**, chứ không chứa công thức phí giao hàng, xử lý mã đơn hay chuyển trạng thái nghiệp vụ. Nếu một dependency đổi, nơi đầu tiên cần kiểm tra là wiring/adapter của root, không phải sửa mọi controller hoặc entity.

## 5. Cùng graph đó có thể được lắp bằng Spring

Khi dùng Spring, container giúp tạo object, quản lý bean, resolve dependency và cấu hình lifecycle. **Nó không thay thế vai trò thiết kế của composition root**: nhóm phát triển vẫn phải quyết định port nào dùng implementation nào và vòng đời ra sao.

### 5.1. Một configuration tạo các bean theo port

Ví dụ tương ứng với cấu hình in-memory ở trên:

```java
// example/bootstrap/QuoteShippingConfiguration.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import example.adapter.id.UuidQuoteIdGenerator;
import example.adapter.memory.InMemoryOrderReader;
import example.adapter.memory.InMemoryQuoteStore;
import example.application.OrderReader;
import example.application.QuoteIdGenerator;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingInteractor;
import example.application.QuoteStore;
import example.domain.Order;
import example.domain.ShippingFeePolicy;
import java.time.Clock;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
public class QuoteShippingConfiguration {

    @Bean
    public Clock quoteClock() {
        return Clock.systemUTC();
    }

    @Bean
    @Profile("demo")
    public OrderReader demoOrderReader() {
        return new InMemoryOrderReader(Map.of(
                "O-42", new Order(
                        "O-42", 200_000L, Order.Zone.INNER_CITY),
                "O-500", new Order(
                        "O-500", 500_000L, Order.Zone.OUTER_CITY)));
    }

    @Bean
    @Profile("demo")
    public QuoteStore demoQuoteStore() {
        return new InMemoryQuoteStore();
    }

    @Bean
    public QuoteIdGenerator quoteIdGenerator() {
        return new UuidQuoteIdGenerator();
    }

    @Bean
    public ShippingFeePolicy shippingFeePolicy() {
        return new ShippingFeePolicy();
    }

    @Bean
    public QuoteShippingInputPort quoteShippingInputPort(
            OrderReader orders,
            QuoteStore quotes,
            QuoteIdGenerator ids,
            Clock clock,
            ShippingFeePolicy policy) {
        return new QuoteShippingInteractor(
                orders, quotes, ids, clock, policy);
    }

    @Bean
    public QuoteShippingCli quoteShippingCli(
            QuoteShippingInputPort input) {
        return new QuoteShippingCli(input, System.out, System.err);
    }
}
```

Khi bật profile `demo`, Spring tạo `InMemoryOrderReader` và `InMemoryQuoteStore`; hai bean được tiêm vào interactor theo **kiểu port**. Khi triển khai thật, cần cấu hình các bean `OrderReader` và `QuoteStore` tương đương qua JDBC/HTTP/persistence adapter, chẳng hạn trong một configuration khác dành cho `prod`.

**Chỉ bật profile `demo` ở môi trường demo.** Ứng dụng production không được âm thầm chuyển sang in-memory nếu thiếu bean lưu trữ bền vững: hãy để startup **fail fast** khi dependency bắt buộc chưa được cấu hình.

### 5.2. Boot launcher/entry point

```java
// example/bootstrap/SpringQuoteApplication.java
package example.bootstrap;

import example.adapter.cli.QuoteShippingCli;
import org.springframework.boot.CommandLineRunner;
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.context.annotation.Bean;

@SpringBootApplication
public class SpringQuoteApplication {
    public static void main(String[] args) {
        SpringApplication.run(SpringQuoteApplication.class, args);
    }

    @Bean
    CommandLineRunner quoteCliRunner(QuoteShippingCli cli) {
        return args -> {
            int exitCode = cli.run(args);
            if (exitCode != 0) {
                throw new IllegalStateException(
                        "CLI kết thúc với exit code " + exitCode);
            }
        };
    }
}
```

Ứng dụng Spring trên là **biến thể khác** của `Main` Java thuần, không chạy cả hai launcher trong cùng process. Để chạy demo cần bật profile `demo`, có Spring Boot dependency phù hợp và đầu vào CLI hợp lệ. Phần xử lý exit code ở đây chỉ minh họa; một CLI production có thể dùng `ExitCodeGenerator` hoặc lifecycle/exit handling của framework.

Những class ở **domain** và **application** hoàn toàn không có annotation Spring. Vì vậy:

- Unit test use case vẫn tạo interactor bằng constructor Java thuần.
- Composition root quyết định chọn Spring hay wiring thủ công.
- Nếu thay framework DI, phần code chính sách không nhất thiết phải sửa.
- Kiểm thử Spring context đảm bảo bean được nối đúng, không thay thế unit test nghiệp vụ.

### 5.3. Component scanning không miễn trừ trách nhiệm wiring

Việc đặt `@Component` lên mọi implementation rồi trông chờ Spring tự quét có thể đủ cho một ứng dụng nhỏ, nhưng cần kiểm soát:

- Có **nhiều implementation** cùng interface không? Nếu có, bean nào là lựa chọn có chủ đích?
- Có bean nào chỉ dành cho test/demo nhưng bị đưa vào production không?
- Có dependency nào yêu cầu configuration cụ thể, ví dụ timeout hoặc endpoint?
- Có **scope** nào không phù hợp, như session data trong singleton?
- Có bean nào tạo connection/resource trước khi credentials được xác thực?

`@Qualifier`, `@Primary`, `@Profile`, conditional configuration hoặc khai báo `@Bean` có thể giúp lựa chọn rõ ràng. Dùng chúng một cách **tập trung ở bootstrap/configuration**, thay vì để domain hoặc use case tự kiểm tra active profile.

## 6. Chọn implementation theo môi trường và mục đích

Một port thường có nhiều implementation tiềm năng:

| Port/năng lực | Demo/test | Production có thể chọn | Điều kiện phải giữ |
| --- | --- | --- | --- |
| `OrderReader` | In-memory fake | JDBC, service API, cache-aware gateway | Không tìm thấy khác lỗi nguồn; dữ liệu mang đúng nghĩa miền |
| `QuoteStore` | In-memory map | Transactional JDBC/JPA, một dịch vụ persistence | Lưu bền vững, uniqueness, lỗi và transaction theo hợp đồng |
| `QuoteIdGenerator` | Fixed ID generator | UUID/ULID hoặc cơ chế cấp ID | Định dạng, uniqueness và semantics ID |
| `Clock` | `Clock.fixed(...)` | `Clock.systemUTC()` hoặc nguồn được kiểm soát | Mốc thời gian có ngữ nghĩa nhất quán |
| Input adapter | CLI test harness | HTTP controller, message handler, CLI | Chuyển dữ liệu vào input port đúng hợp đồng |

Để thay adapter, **đổi wiring tại root** sau khi kiểm chứng adapter mới đáp ứng hợp đồng. Không nên viết:

```java
// Chống ví dụ: use case biết deployment environment.
if ("prod".equals(System.getenv("APP_ENV"))) {
    this.orders = new JdbcOrderReader(...);
} else {
    this.orders = new InMemoryOrderReader(...);
}
```

Mã application khi đó bị ràng buộc cả environment lẫn adapter. Việc đọc cấu hình, dựng connection và chọn implementation thuộc **composition root/tầng ngoài**.

### 6.1. Ví dụ chọn một adapter production

Nếu production dùng database, root có thể thay:

```java
// Pseudocode wiring: JdbcOrderReader, JdbcQuoteStore và dataSource
// là các implementation/tài nguyên do hạ tầng production cung cấp.
OrderReader orders = new JdbcOrderReader(dataSource);
QuoteStore quotes = new JdbcQuoteStore(dataSource);
QuoteIdGenerator ids = new UuidQuoteIdGenerator();

QuoteShippingInputPort input = new QuoteShippingInteractor(
        orders, quotes, ids, Clock.systemUTC(),
        new ShippingFeePolicy());
```

Đây là **đoạn minh họa wiring production**, không phải Java có thể biên dịch độc lập trong ví dụ: `JdbcOrderReader`, `JdbcQuoteStore`, `dataSource` chưa được định nghĩa ở phần demo in-memory. Trước khi triển khai thật, phải hiện thực adapter, cấu hình pool/transaction và chứng minh các hợp đồng của port được giữ.

Phần **domain và interactor** có thể được dùng lại. Nhưng “chỉ thay wiring” không có nghĩa adapter mới chắc chắn tương đương: nếu JDBC không hỗ trợ xử lý lỗi/transaction/idempotency mà use case yêu cầu, cần thiết kế lại hợp đồng hoặc thêm cơ chế tương ứng.

### 6.2. Không để thiếu cấu hình trở thành trạng thái hợp lệ

Giả sử production cần `DATABASE_URL` và `DATABASE_PASSWORD`. Nếu root im lặng chuyển sang database in-memory khi thiếu biến môi trường, ứng dụng có thể nhận request thành công nhưng mất dữ liệu sau restart. Đó là lỗi nghiêm trọng.

Một chiến lược là **xác thực cấu hình trước khi mở resource**:

```java
// example/bootstrap/StorageSettings.java
package example.bootstrap;

import java.net.URI;
import java.util.Objects;

public record StorageSettings(URI endpoint, String username) {
    public StorageSettings {
        Objects.requireNonNull(endpoint, "endpoint");
        if (endpoint.getScheme() == null) {
            throw new IllegalArgumentException("Endpoint thiếu scheme");
        }
        if (username == null || username.isBlank()) {
            throw new IllegalArgumentException("Thiếu user");
        }
    }
}
```

Đây là ví dụ nhỏ cho cấu hình; JDBC URL không phải lúc nào cũng là `URI` hợp lệ theo cú pháp chuẩn, vì vậy khi dùng JDBC thật nên có loại cấu hình/validation phù hợp với driver. **Không chứa password trong `toString()` của record nếu cấu hình có thể bị log.** Secrets nên được đưa vào runtime qua secret manager/credential provider và quản lý vòng đời, không đặt trong source hoặc ví dụ hard-code.

### 6.3. Dựng graph theo thứ tự hợp lý

Thông thường:

1. Đọc nguồn config/secret và xác thực giá trị bắt buộc.
2. Khởi tạo resource dùng chung: connection pool, HTTP client, message consumer.
3. Tạo adapter sử dụng resource đó.
4. Tạo domain policy và application interactor với các port.
5. Tạo controller/CLI/worker nhận input port.
6. Đăng ký route/job, chuyển trạng thái readiness khi đủ điều kiện.
7. Bắt đầu nhận request; khi shutdown, ngừng nhận request mới rồi đóng resource.

Một IoC container có thể tạo bean theo dependency graph thay vì theo thứ tự thủ công; tuy nhiên các yêu cầu **readiness** và thứ tự đóng tài nguyên vẫn phải được thiết kế rõ khi có tác vụ bất đồng bộ.

## 7. Vòng đời và scope: graph đúng kiểu vẫn có thể sai runtime

Constructor injection giải quyết **ai cung cấp dependency**, không tự giải quyết **dependency sống trong bao lâu**.

### 7.1. Bảng scope

| Đối tượng | Scope thường phù hợp | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Domain policy thuần, stateless | Có thể dùng chung trong process | Không đáng kể nếu không giữ mutable state |
| Interactor stateless | Có thể dùng chung nếu dependency thread-safe | Nếu lưu request data vào field, request này có thể đọc dữ liệu request khác |
| In-memory store | Process-scoped trong demo | Dữ liệu không bền vững, không chia sẻ đa instance |
| JDBC connection pool | Process/application scoped | Tạo pool mỗi request làm cạn tài nguyên |
| JDBC `Connection` | Thường theo transaction/operation | Chia sẻ một connection trên nhiều thread, rò rỉ transaction |
| HTTP client | Thường tái sử dụng tùy client | Tạo client/connection mới liên tục có thể tốn chi phí |
| Request command/result | Theo một invocation | Không được giữ trong singleton mutable field |
| Presenter có field `viewModel` | Theo request nếu stateful | Lộ dữ liệu giữa request khi chia sẻ singleton |
| Job/consumer handler | Theo process hoặc job tùy thiết kế | Lifecycle/acknowledgment và shutdown không nhất quán |

Một lỗi dễ mắc:

```java
// Chống ví dụ: singleton interactor giữ dữ liệu của request trước.
public final class BadQuoteUseCase {
    private String currentCustomerId;

    public void execute(String customerId) {
        currentCustomerId = customerId;
        // Request khác có thể ghi đè field ngay tại đây.
    }
}
```

Interactor trong ví dụ chính chỉ giữ **các dependency bất biến**; dữ liệu theo request nằm trong biến cục bộ và record. Vì vậy có thể tạo một interactor dùng lại trong nhiều lần gọi, giả sử các adapter của nó an toàn theo hợp đồng.

### 7.2. Resource ownership và shutdown

Root hoặc container nên chịu trách nhiệm đóng resource mà nó tạo:

- Dừng nhận request mới/đưa service ra khỏi readiness.
- Đợi hoặc hủy task đang chạy theo chính sách graceful shutdown.
- Flush/ack event nếu cần và còn trong thời gian cho phép.
- Đóng HTTP client/connection pool/consumer theo API của implementation.
- Không đóng `System.out`/`System.err` như một tài nguyên được riêng một request sở hữu.

Không phải mọi interface resource đều là `AutoCloseable`. Ví dụ `javax.sql.DataSource` không hứa có `close()`; có thể cần đóng object pool cụ thể hoặc để container thực hiện destroy callback. Nếu root tự quản lý một `AutoCloseable`, có thể dùng `try-with-resources` khi vòng đời phù hợp.

### 7.3. Tránh vòng phụ thuộc

Ví dụ graph có vòng:

```text
OrderService -> NotificationService -> OrderService
```

Một container có thể báo lỗi khi khởi động hoặc phải dùng lazy injection để phá vòng. **Lazy injection không tự giải quyết một trách nhiệm thiết kế sai**. Hãy kiểm tra:

- Hai class có đang trộn các trách nhiệm không?
- Có một port hoặc domain event giúp tách luồng không?
- Có nên tách interactor điều phối ra khỏi adapter phụ trợ?
- Có cần một actor/factory được quản lý rõ để phá chu kỳ thật sự không?

Object graph nên có hướng phụ thuộc dễ hiểu; nếu có chu kỳ ở cấp module, cũng cần kiểm tra lại Dependency Rule.

## 8. Decorator và cross-cutting concerns được nối tại root

Một tác vụ như đếm số lần đọc đơn, đo latency hoặc thêm caching thường là quan tâm **xuyên suốt**, không phải chính sách tính phí vận chuyển.

Giả sử muốn đo số lần gọi `OrderReader` trong demo:

```java
// example/adapter/observability/CountingOrderReader.java
package example.adapter.observability;

import example.application.OrderReader;
import example.domain.Order;
import java.util.Objects;
import java.util.Optional;
import java.util.concurrent.atomic.LongAdder;

public final class CountingOrderReader implements OrderReader {
    private final OrderReader delegate;
    private final LongAdder calls = new LongAdder();

    public CountingOrderReader(OrderReader delegate) {
        this.delegate = Objects.requireNonNull(delegate, "delegate");
    }

    @Override
    public Optional<Order> findById(String id) {
        calls.increment();
        return delegate.findById(id);
    }

    public long callCount() {
        return calls.sum();
    }
}
```

Root có thể nối decorator quanh adapter:

```java
OrderReader jdbc = new JdbcOrderReader(dataSource);
OrderReader reader = new CountingOrderReader(jdbc);
QuoteShippingInputPort input = new QuoteShippingInteractor(
        reader, quoteStore, idGenerator, clock, policy);
```

Đoạn wiring này là **pseudocode production** vì JDBC adapter và các biến tài nguyên chưa được triển khai trong demo. Interactor chỉ biết `OrderReader`; nó không phải sửa để có metric. Decorator cũng tuân thủ hợp đồng của port.

### 8.1. Decorator không nên thay đổi semantics mà không có hợp đồng

- **Cache** có thể trả dữ liệu cũ, cần quy định TTL và invalidation trước khi dùng cho nghiệp vụ nhạy thời điểm.
- **Retry** có thể tạo lệnh ghi trùng nếu operation không idempotent; timeout không chứng minh lệnh cũ chưa được thực hiện.
- **Transaction** cần chọn boundary phù hợp; không nên mặc định bao gồm một HTTP call chậm trong transaction database.
- **Tracing/logging** cần tránh log token, PII hoặc payload nhạy cảm.

Root có thể gắn những behavior này, nhưng **ngữ nghĩa chính sách và đặc tính port** phải được xác định trước.

### 8.2. Transaction boundary thuộc đâu?

Nếu use case cần ghi báo giá và một outbox event trong cùng transaction, việc gọi hai gateway `save` riêng lẻ không tự bảo đảm nguyên tử. Có thể dùng:

- Một application port có operation kết hợp đủ ngữ nghĩa transaction.
- Một transaction executor/decorator do application contract hoặc ranh giới hạ tầng hỗ trợ.
- Outbox pattern với transaction thực trong persistence adapter.

Ví dụ khái niệm một decorator quanh input port:

```java
// Pseudocode: TransactionRunner là abstraction do tầng phù hợp sở hữu.
public final class TransactionalQuoteShipping
        implements QuoteShippingInputPort {
    private final QuoteShippingInputPort delegate;
    private final TransactionRunner transactions;

    public QuoteShippingResult issue(QuoteShippingCommand cmd) {
        return transactions.inTransaction(() -> delegate.issue(cmd));
    }
}
```

Đoạn trên **không phải tệp độc lập** vì cố ý lược bớt constructor/import/định nghĩa `TransactionRunner` để làm rõ ý tưởng. Khi triển khai thật, cần xác định owner của transaction contract, scope, isolation, retry và loại công việc được phép ở trong transaction. Root quyết định gắn decorator nhưng **không tự thay thế việc thiết kế nhất quán dữ liệu**.

## 9. Một root, nhiều entry point và factories theo yêu cầu

Không phải mọi chương trình chỉ có một controller:

```text
HTTP API process
  Root API -> HTTP controllers -> Application input ports
                                  -> JDBC/API adapters

Background worker process
  Root Worker -> Message consumers -> Application input ports
                                     -> JDBC/API adapters

CLI/admin process
  Root CLI -> Command handler -> Application input ports
                               -> JDBC/API adapters
```

Cả ba có thể dùng chung các module application/domain; mỗi process có root **theo điểm khởi động và runtime dependencies** của nó. Worker có thể cần message broker, API cần HTTP server, CLI chỉ cần console. Không cần bắt application biết đang chạy trong môi trường nào.

### 9.1. Một graph có thể có nhiều adapter đầu vào

Ví dụ HTTP controller và CLI đều gọi `QuoteShippingInputPort.issue(command)`. Root tạo một interactor và truyền nó cho cả hai input adapters nếu phù hợp lifetime/concurrency.

Nếu các kênh cần **chính sách authorization khác nhau**, đừng dựa vào việc một kênh tự thực hiện kiểm tra rồi để kênh khác bỏ qua. Đặt các quy tắc bảo vệ dữ liệu và hành động ở use case/domain hoặc một boundary đáng tin, đồng thời xác thực ở từng adapter đầu vào.

### 9.2. Factory khi cần tạo object theo request

Một số object như presenter chứa state hoặc transaction context phải tạo mới theo request. Root có thể inject một **factory** cho controller, thay vì inject một presenter mutable singleton.

```java
// Ví dụ khái niệm trong web adapter: factory tạo presenter theo request.
public interface QuotePresenterFactory {
    QuotePresenter create();
}
```

Composition root có thể cung cấp factory cho adapter web. Chính sách application không cần biết lifetime của một view model. Nếu chỉ cần output bất biến, có thể đơn giản hơn bằng presenter stateless nhận response model và trả view model.

**Không biến factory thành một service locator tổng quát.** Nó nên diễn đạt một mục đích rõ, ví dụ tạo presenter mới hoặc session giao dịch, chứ không cho bất kỳ class nào lấy mọi dependency bằng một tên chuỗi.

## 10. Kiểm thử: phân biệt chính sách, adapter và wiring

Composition root tạo được graph không có nghĩa graph đó thực hiện đúng nghiệp vụ. Ngược lại, unit test use case đạt không chứng minh ứng dụng có cấu hình được các adapter thật. Ba lớp kiểm thử bổ sung cho nhau.

| Loại kiểm thử | Mục tiêu | Dependency dùng trong test | Lỗi có thể phát hiện |
| --- | --- | --- | --- |
| **Domain/use-case unit test** | Quy tắc phí và trình tự phát hành báo giá | Fake ports, `Clock.fixed` | Sai ngưỡng, sai phí, không lưu, gọi ID/clock không đúng |
| **Adapter test** | Implementation của port giữ hợp đồng | Memory adapter hoặc database thật/test container | Mapping sai, trùng ID, transaction, rò rỉ resource |
| **Composition smoke/integration test** | Graph được dựng và entry point chạy | Adapter thật/dành cho demo, cấu hình hợp lệ | Thiếu bean, injection sai, vòng phụ thuộc, sai profile |
| **End-to-end test** | Hệ thống qua giao thức thực | App khởi chạy, HTTP/CLI/DB tùy use case | Sai route, credentials, lỗi môi trường, serialization |

### 10.1. Unit test interactor bằng fake ports

Đây là mục đích sâu của việc đưa dependency ra constructor: **test có thể tự cung cấp hiện thực đủ nhỏ** mà không cần khởi động graph production.

```java
// example/application/QuoteShippingInteractorTest.java — JUnit 5
package example.application;

import example.domain.Order;
import example.domain.QuoteId;
import example.domain.ShippingFeePolicy;
import example.domain.ShippingQuote;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingInteractorTest {
    static final class CapturingStore implements QuoteStore {
        ShippingQuote saved;
        int calls;

        @Override
        public void save(ShippingQuote quote) {
            this.saved = quote;
            calls++;
        }
    }

    @Test
    void issuesQuoteWithDeterministicIdTimeAndFee() {
        OrderReader reader = id -> Optional.of(
                new Order("O-42", 200_000L,
                        Order.Zone.INNER_CITY));
        CapturingStore store = new CapturingStore();
        QuoteIdGenerator ids = () -> new QuoteId("Q-TEST-1");
        Instant fixed = Instant.parse("2026-12-10T09:00:00Z");
        Clock clock = Clock.fixed(fixed, ZoneOffset.UTC);

        QuoteShippingInputPort useCase = new QuoteShippingInteractor(
                reader, store, ids, clock, new ShippingFeePolicy());
        QuoteShippingResult result = useCase.issue(
                new QuoteShippingCommand("O-42"));

        assertEquals("Q-TEST-1", result.quoteId());
        assertEquals("O-42", result.orderId());
        assertEquals(25_000L, result.shippingFeeVnd());
        assertEquals(225_000L, result.totalVnd());
        assertEquals(fixed, result.issuedAt());
        assertEquals(1, store.calls);
        assertNotNull(store.saved);
        assertEquals(new QuoteId("Q-TEST-1"), store.saved.id());
    }

    @Test
    void rejectsMissingOrderBeforeIdGenerationAndSave() {
        OrderReader reader = id -> Optional.empty();
        QuoteStore store = quote -> {
            throw new AssertionError("Không được lưu báo giá");
        };
        QuoteIdGenerator ids = () -> {
            throw new AssertionError("Không được cấp ID");
        };
        var useCase = new QuoteShippingInteractor(
                reader, store, ids, Clock.systemUTC(),
                new ShippingFeePolicy());

        assertThrows(OrderNotFound.class,
                () -> useCase.issue(
                        new QuoteShippingCommand("missing")));
    }

    @Test
    void usesFreeShippingForLargeOrder() {
        OrderReader reader = id -> Optional.of(
                new Order("O-500", 500_000L,
                        Order.Zone.OUTER_CITY));
        CapturingStore store = new CapturingStore();
        var useCase = new QuoteShippingInteractor(
                reader, store, () -> new QuoteId("Q-TEST-2"),
                Clock.fixed(
                        Instant.parse("2026-12-10T09:00:00Z"),
                        ZoneOffset.UTC),
                new ShippingFeePolicy());

        var result = useCase.issue(
                new QuoteShippingCommand("O-500"));

        assertEquals(0L, result.shippingFeeVnd());
        assertEquals(500_000L, result.totalVnd());
    }
}
```

Các test không import `example.adapter` hoặc `example.bootstrap`. Chúng chứng minh **logic application/domain có thể kiểm thử độc lập** với cách composition root lắp graph.

### 10.2. Unit test CLI bằng fake input port

```java
// example/adapter/cli/QuoteShippingCliTest.java — JUnit 5
package example.adapter.cli;

import example.application.QuoteShippingCommand;
import example.application.QuoteShippingInputPort;
import example.application.QuoteShippingResult;
import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class QuoteShippingCliTest {
    @Test
    void forwardsOrderIdToInputPortAndFormatsResult() {
        AtomicReference<QuoteShippingCommand> captured =
                new AtomicReference<>();
        QuoteShippingInputPort fake = command -> {
            captured.set(command);
            return new QuoteShippingResult(
                    "Q-1", command.orderId(),
                    25_000L, 225_000L,
                    Instant.parse("2026-12-10T09:00:00Z"));
        };
        ByteArrayOutputStream outBytes = new ByteArrayOutputStream();
        ByteArrayOutputStream errBytes = new ByteArrayOutputStream();
        var cli = new QuoteShippingCli(
                fake,
                new PrintStream(
                        outBytes, true, StandardCharsets.UTF_8),
                new PrintStream(
                        errBytes, true, StandardCharsets.UTF_8));

        int exit = cli.run(new String[] {"O-42"});

        assertEquals(0, exit);
        assertEquals("O-42", captured.get().orderId());
        String out = outBytes.toString(StandardCharsets.UTF_8);
        assertTrue(out.contains("quoteId=Q-1"));
        assertTrue(out.contains("shippingFeeVnd=25000"));
        assertTrue(out.contains("issuedAt=2026-12-10T09:00:00Z"));
        assertEquals("", errBytes.toString(StandardCharsets.UTF_8));
    }

    @Test
    void returnsUsageErrorWithoutCallingUseCase() {
        QuoteShippingInputPort fake = command -> {
            throw new AssertionError("Không được gọi use case");
        };
        var cli = new QuoteShippingCli(
                fake, System.out, System.err);

        assertEquals(2, cli.run(new String[0]));
    }
}
```

Test thứ hai dùng `System.err` nên sẽ in một dòng hướng dẫn trong output test; nếu cần test hoàn toàn kín, cung cấp `PrintStream` từ buffer như test đầu. Mục tiêu là kiểm tra CLI mapping và exit code, **không phải khởi động database**.

### 10.3. Smoke test composition root thủ công

Một smoke test khác kiểm tra việc **tất cả thành phần được nối đúng**:

```java
// example/bootstrap/CliCompositionRootTest.java — JUnit 5
package example.bootstrap;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class CliCompositionRootTest {
    @Test
    void assembledGraphCanHandleOneRealRequest() {
        ByteArrayOutputStream outBytes = new ByteArrayOutputStream();
        ByteArrayOutputStream errBytes = new ByteArrayOutputStream();
        Clock fixed = Clock.fixed(
                Instant.parse("2026-12-10T09:00:00Z"),
                ZoneOffset.UTC);

        var cli = CliCompositionRoot.build(
                fixed,
                new PrintStream(
                        outBytes, true, StandardCharsets.UTF_8),
                new PrintStream(
                        errBytes, true, StandardCharsets.UTF_8));
        int exit = cli.run(new String[] {"O-42"});

        assertEquals(0, exit);
        String output = outBytes.toString(StandardCharsets.UTF_8);
        assertTrue(output.contains("orderId=O-42"));
        assertTrue(output.contains("shippingFeeVnd=25000"));
        assertTrue(output.contains("totalVnd=225000"));
        assertTrue(output.contains("issuedAt=2026-12-10T09:00:00Z"));
        assertTrue(errBytes.size() == 0);
    }
}
```

Smoke test này sử dụng **implementation thật của demo**, không phải các fake của unit test use case. Nó không kiểm tra UUID cụ thể vì ID được tạo ngẫu nhiên; test chỉ khẳng định luồng thực thi đúng và kết quả ổn định về nghiệp vụ.

Điều mà smoke test chứng minh:

- Root có thể dựng graph hoàn chỉnh.
- CLI nhận được input port không null.
- Interactor nhận các adapter có thể hoạt động.
- Domain policy và thời gian đầu vào tạo kết quả phù hợp.

Điều mà smoke test **chưa** chứng minh: JDBC transaction, cấu hình Spring production, security HTTP, phân tán đa instance, outbox, idempotency hoặc khả năng bền vững sau restart.

### 10.4. Spring context test cho các bean được nối

Nếu dùng Spring Boot, có thể kiểm tra `@Configuration` riêng bằng `ApplicationContextRunner`:

```java
// example/bootstrap/QuoteShippingConfigurationTest.java
package example.bootstrap;

import example.application.OrderReader;
import example.application.QuoteShippingInputPort;
import example.application.QuoteStore;
import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import static org.assertj.core.api.Assertions.assertThat;

class QuoteShippingConfigurationTest {
    private final ApplicationContextRunner runner =
            new ApplicationContextRunner()
                .withInitializer(context ->
                        context.getEnvironment()
                               .setActiveProfiles("demo"))
                .withUserConfiguration(
                        QuoteShippingConfiguration.class);

    @Test
    void demoProfileBuildsRequiredPorts() {
        runner.run(context -> {
            assertThat(context).hasSingleBean(OrderReader.class);
            assertThat(context).hasSingleBean(QuoteStore.class);
            assertThat(context).hasSingleBean(
                    QuoteShippingInputPort.class);
        });
    }
}
```

Ví dụ này yêu cầu **Spring Boot Test và AssertJ** trong test classpath. Nó kiểm tra tập bean ở profile demo mà không cần chạy toàn bộ HTTP server. Với production, cần thêm test cấu hình profile production và kiểm tra điều kiện **thiếu dependency thì khởi động thất bại**, thay vì fallback nhầm sang memory store.

Một số bean được tạo bằng conditional configuration hoặc dynamic proxy; test thực tế cần xem graph, kiểu, qualifier, resource cleanup và cấu hình ngoại vi phù hợp, không chỉ đếm số bean.

### 10.5. Kiểm tra dependency hướng vào trong

Dùng kiểm tra kiến trúc như ArchUnit hoặc quy tắc module có thể phát hiện ứng dụng import sai tầng:

```text
example.domain:
  KHÔNG import example.application, example.adapter,
  example.bootstrap hoặc framework/ORM

example.application:
  CÓ THỂ import example.domain
  KHÔNG import example.adapter, example.bootstrap, Spring,
  JDBC/ORM types hoặc config của deployment

example.adapter:
  CÓ THỂ import example.application/domain
  CÓ THỂ import thư viện kỹ thuật cần thiết

example.bootstrap:
  CÓ THỂ import tất cả thành phần cần để lắp graph
```

**Đừng coi bootstrap được import mọi thứ là lý do đặt nghiệp vụ tại đó.** Root phụ thuộc nhiều thành phần vì nó *ghép* chúng, không phải vì nó *sở hữu* chính sách.

## 11. Những phản mẫu thường gặp khi lắp ứng dụng

### 11.1. Đưa `new` adapter vào controller hoặc interactor

```java
// Sai ranh giới: application tự quyết định persistence implementation.
class QuoteShippingInteractor {
    private final OrderReader orders =
            new JdbcOrderReader(openDatabaseConnection());
}
```

Use case không thể test độc lập, chịu thay đổi vì JDBC và cấu hình kết nối. Đưa việc tạo `JdbcOrderReader` về composition root, để interactor nhận `OrderReader` qua constructor.

### 11.2. Dùng service locator ở mọi nơi

```java
// Dependency ẩn trong code nghiệp vụ.
OrderReader orders = GlobalContainer.get(OrderReader.class);
```

Code chỉ khai báo dependency khi chạy, không thể biết nhu cầu từ constructor, khó test ngoài container và phụ thuộc framework global. **Container nên phục vụ cấu hình/khởi động**, không phải trở thành registry cho mọi đối tượng nghiệp vụ.

### 11.3. Dùng root như một “God Object”

Một class `ApplicationContext` tự định nghĩa có hàng trăm getter:

```java
context.getDatabase();
context.getPayments();
context.getClock();
context.getMailClient();
context.getRepositories();
```

nếu bị truyền sâu vào use case, nó trở thành **service locator trá hình**. Hãy tiêm đúng các port cần thiết vào từng constructor. Có thể tách cấu hình thành nhiều module/tệp để root logic dễ quản lý, nhưng không trao quyền tra cứu tùy ý cho domain.

### 11.4. Đọc biến môi trường trong domain

```java
// Không đúng chỗ nếu phí là chính sách được cấu hình từ deployment.
String tier = System.getenv("SHIPPING_TIER");
long fee = ...;
```

Nếu chính sách có tham số cấu hình thực, root có thể tạo một `ShippingFeePolicy` với dữ liệu cấu hình đã xác thực hoặc use case nhận policy từ nguồn theo hợp đồng. **Không để entity/domain service tự biết deployment environment**. Phân biệt policy configuration do nghiệp vụ phê duyệt với chi tiết kỹ thuật của deployment.

### 11.5. Cùng một resource nhưng mỗi adapter tự tạo một pool

```java
// Chống ví dụ: từng adapter tự mở một connection pool.
new JdbcOrderReader(newConnectionPool());
new JdbcQuoteStore(newConnectionPool());
```

Trong nhiều trường hợp, nên để root tạo một pool theo cấu hình và truyền `DataSource` dùng chung. Tuy nhiên, việc dùng chung pool **không đồng nghĩa tự chia sẻ transaction**: mỗi operation vẫn cần quản lý connection/transaction context đúng cách.

### 11.6. Singleton chứa trạng thái theo request

Một `@Singleton` presenter hoặc interactor có field `currentUserId` dễ bị hai request đồng thời ghi đè. Root phải hiểu **scope**, nhưng class cũng cần thiết kế stateless hoặc có confinement đúng. DI container không tự làm object mutable thành thread-safe.

### 11.7. Root biết tên adapter nhưng bỏ qua semantics

`RemoteOrderReader` và `JdbcOrderReader` có thể cùng hiện thực interface nhưng khác về consistency, latency, timeout hoặc quyền truy cập. Không chỉ kiểm tra “có cùng method”; cần contract test và xác định tính đúng của use case khi chuyển adapter.

### 11.8. Dùng fallback in-memory khi production storage hỏng

Khi không kết nối được database, âm thầm chuyển sang in-memory khiến ứng dụng có vẻ hoạt động nhưng dữ liệu không bền vững. Trừ khi nghiệp vụ chấp thuận chế độ offline/degraded có hợp đồng riêng, root nên fail fast hoặc đánh dấu unhealthy, **không giả vờ persistence vẫn bảo đảm như cũ**.

### 11.9. Bỏ qua lỗi khi khởi tạo hoặc đóng tài nguyên

Một kết nối thành công khi khởi động không chứng minh nó luôn khả dụng. Readiness, timeout, retry, shutdown và telemetry phải được định nghĩa. Khi root mở một resource rồi bước kế tiếp lỗi, cần đóng resource đã mở, tránh leak.

### 11.10. Mọi thứ thành interface chỉ để “lắp DI”

`ShippingFeePolicy` thuần có thể được tạo trực tiếp trong root. Không cần tự tạo `IShippingFeePolicyFactoryProvider` nếu không có nhu cầu biến thiên hoặc ranh giới thật. **Composition root không yêu cầu mỗi class có một interface**; nó yêu cầu các dependency quan trọng được lắp ở nơi có trách nhiệm.

## 12. Checklist thiết kế composition root

Khi review một pull request thêm port, adapter hoặc entry point, hỏi:

1. **Root nằm ở đâu?** Có thể xác định điểm tập trung tạo và nối các implementation không?
2. **Use case có nhận dependency qua constructor?** Có import adapter cụ thể, Spring context hoặc service locator không?
3. **Các port thuộc bên chính sách sử dụng?** Chữ ký có kiểu framework/SDK/ORM bị rò rỉ không?
4. **Mỗi port đã được chọn implementation có chủ đích?** Trường hợp nhiều bean/trùng qualifier được xử lý ra sao?
5. **Config đã được validate?** Thiếu endpoint/secret/currency/timezone có fail fast thay vì default sai không?
6. **Resource lifetime rõ chưa?** Ai tạo/đóng pool, client, worker; có resource bị tạo mỗi request không?
7. **Scope có an toàn?** Singleton có giữ request state hoặc dùng formatter mutable chung không?
8. **Có việc nghiệp vụ trong root không?** Nếu có, đưa về domain/application hoặc chính sách cấu hình phù hợp.
9. **Cross-cutting decorator giữ semantics không?** Retry có an toàn khi timeout không rõ kết quả? Cache có làm stale dữ liệu nghiệp vụ không?
10. **Lỗi bootstrap có quan sát được không?** Startup có thông báo rõ thiếu bean/config, readiness và shutdown đúng không?
11. **Có thể chạy unit test không cần root?** Use case với fake ports và clock fixed có hoạt động không?
12. **Có smoke/integration test cho root không?** Đúng profile, đúng adapter, không vòng dependency, graph chạy một request thực?
13. **Có entry point khác dùng chung application không?** Những đường đó có thực hiện xác thực/quyền nghiệp vụ đúng không?
14. **Thay adapter có được kiểm chứng?** Contract tests và yêu cầu transaction/idempotency có được giữ?

Một câu hỏi review đặc biệt hữu ích: **“Nếu ngày mai đổi PostgreSQL sang một storage adapter khác, class nào phải sửa?”** Câu trả lời lý tưởng là adapter/mapping, composition root/config và các test liên quan — không phải entity, use case hay mọi controller không liên quan.

## 13. Quy trình refactor từ ứng dụng tự tạo dependency

Giả sử một controller hiện tại tạo `JdbcOrderReader`, gọi `UuidQuoteIdGenerator` và tự dựng interactor cho mỗi request.

1. **Vẽ graph hiện tại.** Ghi các dependency cụ thể và vị trí `new`/`getBean`/`System.getenv`.
2. **Xác định chính sách nghiệp vụ.** Tách phép tính phí, bất biến entity và trình tự use case khỏi code controller.
3. **Định nghĩa input port và outbound ports.** Dùng tên theo nhu cầu use case; không để SQL/HTTP type trong chữ ký.
4. **Chuyển interactor sang constructor injection.** Bắt buộc nhận `OrderReader`, `QuoteStore`, `QuoteIdGenerator` và clock/policy phù hợp.
5. **Đưa mapping hạ tầng vào adapter.** JDBC/HTTP/in-memory implementations hiện thực port; test riêng.
6. **Tạo composition root ở bootstrap.** Dựng config/resource, adapter, policy, interactor và controller/CLI theo thứ tự.
7. **Gỡ wiring khỏi input adapter.** Controller/CLI nhận input port, chỉ chuyển request và kết quả.
8. **Thiết kế lifecycle và lỗi.** Scope, connection pool, transaction, shutdown, missing config.
9. **Viết test theo tầng.** Unit domain/use case, adapter contract, composition smoke, end-to-end thiết yếu.
10. **Thử thay một implementation.** Dùng fake/memory/JDBC khác bằng cách đổi wiring; kiểm chứng không kéo chính sách đi theo.

Không cần refactor toàn bộ ứng dụng trong một pull request. Chọn một use case có test hành vi, tạo ranh giới và di chuyển dần dependency về root. Root có thể được chia thành nhiều cấu hình theo feature khi số lượng dependency tăng, nhưng phải còn một **đường lắp ghép cuối** rõ ràng ở entry point.

## 14. Bài tập thực hành

### Bài tập A — Vẽ object graph và phân loại dependency

Một web controller gọi `ReserveSeatInteractor`. Interactor cần `SeatReader`, `ReservationWriter` và `Clock`. Production có `JdbcSeatReader` và `JdbcReservationWriter`; test có fake ports.

**Yêu cầu:** Vẽ graph ở composition root, chỉ ra ai sở hữu interface và nơi nào được phép import JDBC classes.

*Gợi ý:* Input port thuộc application; output ports thuộc application; adapters hiện thực output ports; root tạo và truyền vào interactor; web controller chỉ biết input port và DTO ứng dụng.

### Bài tập B — Refactor `new` trong controller

```java
@PostMapping("/orders/{id}/quote")
public QuoteResponse quote(@PathVariable String id) {
    var useCase = new QuoteShippingInteractor(
            new JdbcOrderReader(dataSource),
            new JdbcQuoteStore(dataSource),
            new UuidQuoteIdGenerator(),
            Clock.systemUTC(),
            new ShippingFeePolicy());
    return map(useCase.issue(new QuoteShippingCommand(id)));
}
```

**Yêu cầu:** Đổi controller nhận `QuoteShippingInputPort` qua constructor; đưa việc tạo adapter/interactor vào root bằng Java thuần hoặc Spring `@Configuration`.

*Gợi ý:* Tạo một graph dùng chung tại startup, dependency controller là `private final QuoteShippingInputPort`; command được tạo cho từng request; chuyển result thành HTTP DTO ở adapter.

### Bài tập C — Dùng hai implementation theo profile

Có `InMemoryQuoteStore` cho demo và `JdbcQuoteStore` cho production. Cả hai hiện thực `QuoteStore`.

**Yêu cầu:** Mô tả cấu hình có điều kiện theo environment/profile. Điều gì xảy ra nếu production thiếu DB URL hoặc cả hai bean cùng được đăng ký?

*Gợi ý:* Root chọn rõ implementation; fail fast nếu production thiếu cấu hình; nếu có hai bean cần qualifier/conditional thích hợp; không để interactor gọi `System.getenv`.

### Bài tập D — Lỗi vòng đời và concurrency

Một `@Singleton` controller có field `currentUserId`. Một `JdbcOrderReader` giữ một `Connection` mở mãi trong field. Hai request đồng thời đến.

**Yêu cầu:** Phân tích ít nhất hai rủi ro, sửa scope/ownership và nêu vai trò root.

*Gợi ý:* Controller dùng biến cục bộ/command bất biến; reader giữ `DataSource` dùng chung, nhưng mượn và đóng `Connection` theo operation/transaction. Root tạo pool, quản lý shutdown và tránh request state trong singleton.

### Bài tập E — Test wiring, không nhầm với test nghiệp vụ

Viết một unit test cho `QuoteShippingInteractor` bằng fake reader, store và ID generator. Viết thêm một smoke test cho `CliCompositionRoot` bằng clock cố định.

**Yêu cầu:** Mỗi test chứng minh điều gì và không chứng minh điều gì?

*Gợi ý:* Unit test khẳng định phí, thứ tự điều phối và dữ liệu lưu; smoke test khẳng định graph demo nối được và CLI chạy. Không test nào thay thế integration test JDBC, Spring production profile hoặc hệ thống security thật.

### Bài tập F — Transaction decorator và idempotency

Một use case lưu đơn rồi phát sự kiện. Khi publish timeout, client retry toàn bộ lệnh và có thể tạo đơn thứ hai.

**Yêu cầu:** Nêu vì sao chỉ inject `EventPublisher` là chưa đủ; đề xuất transaction/outbox/idempotency design và nơi wiring decorator.

*Gợi ý:* Root gắn decorator/cấu hình transaction, nhưng hợp đồng use case/port phải định nghĩa tính nhất quán. Outbox trong cùng giao dịch và consumer idempotent có thể giảm rủi ro, tùy kiến trúc.

## 15. Ghi nhớ

**Composition root là điểm ghép nối ứng dụng, không phải nơi chứa chính sách.** Nó đọc cấu hình, chọn implementation của port, khởi tạo resource, dựng interactor, nối input adapter và quản lý vòng đời. Root được phép biết cả adapter và application vì nó nằm ở tầng ngoài; domain/use case không được import lại root hoặc chi tiết triển khai.

**Dependency Injection không bắt buộc có IoC container.** Với Java thuần, root dùng constructor và `new` một cách có chủ đích. Với Spring, `@Configuration` và `@Bean` giúp container thực hiện việc dựng graph, nhưng người thiết kế vẫn chịu trách nhiệm scope, configuration, adapter selection và tương thích hợp đồng.

Khi domain, use case, boundary, adapter và composition root có trách nhiệm rõ, có thể thay giao diện, database, framework hoặc một integration provider bằng cách thay những thành phần phía ngoài phù hợp. Unit test bảo vệ chính sách; adapter test bảo vệ hợp đồng; composition smoke test bảo vệ wiring; và kiểm thử tích hợp bảo đảm ứng dụng **thật sự chạy được với cấu hình đã chọn**.
