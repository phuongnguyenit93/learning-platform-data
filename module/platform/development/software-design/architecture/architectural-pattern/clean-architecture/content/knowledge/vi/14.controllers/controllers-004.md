# Gọi input port qua constructor injection thay vì tạo trực tiếp dependency

## 1. Một controller nhỏ có thể phá vỡ ranh giới kiến trúc như thế nào?

Giả sử một ứng dụng quản lý đơn hàng có endpoint `POST /orders/{id}/confirm`. Khi nhận yêu cầu, hệ thống cần kiểm tra đơn có tồn tại, người thao tác có quyền xác nhận, đơn đang ở trạng thái cho phép và sau đó lưu kết quả.

Một controller được viết vội có thể như sau:

```java
// Chống ví dụ: controller tự dựng hạ tầng và nghiệp vụ.
@RestController
class OrderController {
    @PostMapping("/orders/{id}/confirm")
    public String confirm(@PathVariable String id) {
        DataSource source = buildDataSourceFromEnvironment();
        JdbcOrderGateway gateway = new JdbcOrderGateway(source);
        ConfirmOrderInteractor useCase = new ConfirmOrderInteractor(gateway);
        return useCase.execute(new ConfirmOrderCommand(id, "C-7"))
                .status().name();
    }
}
```

Đoạn mã chỉ minh họa phản ví dụ, không phải một tệp có thể biên dịch độc lập: `buildDataSourceFromEnvironment()` là thao tác giả định. Nó cho thấy ba vấn đề quan trọng:

1. **Controller biết lớp triển khai cụ thể** (`JdbcOrderGateway`, `ConfirmOrderInteractor`), thay vì biết hợp đồng hành động của ứng dụng.
2. **Controller quyết định cách khởi tạo dependency**, đọc cấu hình môi trường và có thể tạo kết nối hoặc tài nguyên tốn kém cho mỗi request.
3. **Danh tính người thao tác bị hard-code**, không được lấy từ nguồn xác thực đáng tin; dễ dẫn tới lỗi phân quyền.

Khi chuyển JDBC sang HTTP API hoặc thay framework web, mã controller cũng phải sửa. Khi kiểm thử riêng endpoint, test có thể bị buộc chuẩn bị database chỉ vì controller tự tạo dependency. Việc có gọi một class tên `Interactor` không đủ để bảo vệ kiến trúc.

Giải pháp là để **controller nhận input port qua constructor**, chỉ tạo **request model** và gọi port; nơi khởi động hệ thống (*composition root*) mới tạo interactor, lựa chọn gateway adapter và nối các dependency.

Bài thuộc chương **Controller** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Theo định hướng module, Clean Architecture tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework bằng **Dependency Rule**. Người học thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để thay đổi hệ thống mà không kéo theo các chính sách không liên quan.

### Kết quả học tập

Sau bài học, bạn có thể:

- Giải thích vì sao controller nên phụ thuộc vào **input port của application**, không trực tiếp khởi tạo interactor hoặc persistence adapter.
- Viết **constructor injection** thuần Java và cấu hình composition root bằng Spring.
- Phân biệt **Dependency Inversion**, **Dependency Injection** và **IoC container** trong trường hợp controller.
- Tách trách nhiệm HTTP (đọc request, danh tính, mapping lỗi) khỏi use case (điều phối, phân quyền nghiệp vụ) và entity (bất biến).
- Viết unit test cho controller bằng fake port, unit test interactor bằng fake gateway và integration test cho cấu hình web.
- Nhận diện các tình huống DI vẫn sai: interface thuộc hạ tầng, chữ ký port chứa kiểu framework, singleton mutable và service locator.

## 2. Controller làm gì và không làm gì?

Trong Clean Architecture, controller là **input adapter** (*driving adapter*): nó chuyển một yêu cầu từ giao thức bên ngoài thành dữ liệu mà **input port** của use case hiểu.

Với endpoint xác nhận đơn, trách nhiệm cơ bản là:

1. Nhận HTTP request và trích xuất mã đơn từ path.
2. Lấy danh tính từ cơ chế xác thực đã được ứng dụng cấu hình, không tin vào một `actorId` do client tự khai tùy ý.
3. Tạo `ConfirmOrderCommand` do application sở hữu.
4. Gọi `ConfirmOrderInputPort.execute(command)`.
5. Chuyển kết quả hoặc lỗi có ngữ nghĩa ứng dụng thành HTTP response theo hợp đồng API.

Controller **không nên**:

- Tự mở `Connection`, tạo `DataSource`, chạy SQL hoặc khởi tạo `JpaRepository`.
- Tự tính chính sách xác nhận đơn hay tự sửa entity để bỏ qua bất biến.
- Tự gọi `new ConfirmOrderInteractor(...)` trong handler của request.
- Gọi trực tiếp SDK thanh toán, email hoặc API bên ngoài chỉ vì cần dữ liệu cho use case.
- Truyền `HttpServletRequest`, `ResponseEntity` hoặc `Principal` của web framework sâu vào domain.
- Coi kiểm tra hợp lệ tại HTTP là cách bảo vệ duy nhất cho một bất biến nghiệp vụ.

### 2.1. Bảng phân chia trách nhiệm

| Thành phần | Sở hữu quyết định nào? | Nên biết kiểu gì? | Không nên biết |
| --- | --- | --- | --- |
| **HTTP controller** | Route, parse input, mapping HTTP, danh tính đã xác thực | HTTP DTO, input port, application command/result | SQL, cấu hình DB, chính sách xác nhận chi tiết |
| **Input port** | Hợp đồng về hành động ứng dụng cung cấp | Command/result thuộc application; domain types cần thiết | Spring MVC, JDBC, ORM, URL |
| **Interactor/use case** | Trình tự đọc, kiểm tra quyền, gọi entity và lưu | Input/output port, domain entity/value object | HTTP status, bean/configuration, controller |
| **Entity** | Bất biến và chuyển trạng thái nghiệp vụ | Kiểu domain, giá trị nghiệp vụ | HTTP, framework, database |
| **Output gateway port** | Năng lực dữ liệu mà use case yêu cầu | Domain/application data | `ResultSet`, `EntityManager`, client SDK |
| **Persistence adapter** | SQL/ORM mapping, transaction, lỗi hạ tầng | Gateway port, domain, JDBC/JPA | Không quyết định hộ quy tắc nghiệp vụ cốt lõi |
| **Composition root** | Chọn adapter cụ thể và lắp ghép object | Các port, interactor, adapter, cấu hình framework | Không nên chứa chính sách xác nhận đơn |

### 2.2. Input port là hợp đồng hướng vào ứng dụng

Một input port có thể được viết dưới dạng Java interface:

```java
public interface ConfirmOrderInputPort {
    ConfirmOrderResult execute(ConfirmOrderCommand command);
}
```

Ở ví dụ này:

- **Controller gọi** input port.
- **Interactor hiện thực** input port.
- **Application sở hữu** interface, command và result.
- **Composition root nối** interactor vào controller qua input port.

Input port **không bắt buộc phải có interface trong mọi dự án**. Một controller import trực tiếp class use case **thuộc application** vẫn có thể tuân thủ Dependency Rule, vì import vẫn hướng vào trong. Tuy nhiên, bài này chủ động sử dụng interface input port để làm rõ hợp đồng, kiểm thử controller bằng fake và giảm mức controller biết về interactor cụ thể.

## 3. Constructor injection thực chất thay đổi điều gì?

Thay vì controller tự chọn dependency, nó **tuyên bố dependency bắt buộc tại constructor**:

```java
public final class ConfirmOrderController {
    private final ConfirmOrderInputPort confirmOrder;

    public ConfirmOrderController(ConfirmOrderInputPort confirmOrder) {
        this.confirmOrder = Objects.requireNonNull(
                confirmOrder, "confirmOrder");
    }
}
```

Class controller:

- Chỉ biết **abstraction có ngữ nghĩa application**.
- Có một trạng thái dependency rõ ràng, không cần setter hoặc static global.
- Có thể được tạo trong test bằng một fake, không phải mở toàn bộ ứng dụng.
- Không quyết định rằng production dùng JDBC, JPA hay adapter HTTP.
- Có thể dùng instance bất biến theo chiều dependency (field `final`), thuận tiện cho việc chia sẻ controller giữa request khi bản thân controller không giữ trạng thái request.

**Constructor injection** là một cách hiện thực **Dependency Injection (DI)**. Nó không tự động tạo Dependency Inversion: nếu constructor vẫn nhận `JdbcOrderGateway`, hoặc `ConfirmOrderInputPort` nằm trong package infrastructure và mang kiểu JPA, dependency của controller hoặc use case vẫn bị ràng buộc vào chi tiết.

### 3.1. Trước và sau: ba lớp quan hệ khác nhau

```text
Không phù hợp:
  HTTP controller --new--> JDBC adapter
  HTTP controller --new--> Interactor(JDBC adapter)
  Interactor -----------import---> JDBC adapter

Phù hợp:
  HTTP controller ------import---> ConfirmOrderInputPort
  ConfirmOrderInteractor implements ConfirmOrderInputPort
  ConfirmOrderInteractor -----> OrderGateway (application port)
  JdbcOrderGateway -----------> OrderGateway (implements)
  Composition root -----------new/configure---> các object cụ thể
```

**Luồng chạy** và **hướng phụ thuộc mã nguồn** không đồng nhất. Khi chạy, controller gọi interactor; interactor gọi JDBC adapter thông qua `OrderGateway`. Khi biên dịch, mã trong application không cần import JDBC.

### 3.2. Vì sao không trực tiếp `new` trong controller?

Nếu controller viết:

```java
this.confirmOrder = new ConfirmOrderInteractor(
        new JdbcOrderGateway(dataSource));
```

nó phải biết cả cách lựa chọn adapter, vòng đời `DataSource`, chính sách cấu hình, và có thể các dependency mới mà interactor cần về sau. Controller bị thay đổi vì lý do **của hạ tầng**, ngoài lý do thay đổi giao thức HTTP.

Trong composition root, những thông tin ấy **được phép xuất hiện** vì đó là vị trí chuyên để lắp ghép hệ thống:

```java
OrderGateway gateway = new JdbcOrderGateway(dataSource);
ConfirmOrderInputPort input = new ConfirmOrderInteractor(gateway);
ConfirmOrderController controller = new ConfirmOrderController(input);
```

Đoạn này là **wiring minh họa**, giả định `dataSource` đã được cung cấp. Nó không thuộc controller, entity hay use case. Có thể viết bằng Java thuần hoặc cấu hình IoC container; điều tạo ranh giới đúng là **vị trí chọn implementation và chiều import**, không phải sử dụng container.

## 4. Sơ đồ toàn bộ đường đi của dependency

```mermaid
flowchart TB
    subgraph Outer["Frameworks & Interface Adapters"]
      WEB["ConfirmOrderController"]
      JDBC["JdbcOrderGateway"]
      ROOT["Composition Root"]
    end
    subgraph App["Application / Use Cases"]
      INPUT["ConfirmOrderInputPort"]
      UC["ConfirmOrderInteractor"]
      OUTPUT["OrderGateway (output port)"]
      CMD["ConfirmOrderCommand / Result"]
    end
    subgraph Domain["Entities / Domain"]
      ORDER["Order.confirm()"]
    end
    WEB --> INPUT
    WEB --> CMD
    UC -.->|"implements"| INPUT
    UC --> OUTPUT
    UC --> ORDER
    UC --> CMD
    JDBC -.->|"implements"| OUTPUT
    JDBC --> ORDER
    ROOT --> WEB
    ROOT --> UC
    ROOT --> JDBC
```

Mũi tên trong sơ đồ thể hiện quan hệ biết kiểu, hiện thực hợp đồng hoặc lắp ghép. **Dependency Rule** yêu cầu mã chính sách ở bên trong không tham chiếu kiểu thuộc vòng ngoài. Chính vì vậy:

- Web adapter có thể import input port của application.
- Interactor có thể import domain và output port của application.
- JDBC adapter có thể import output port và domain để làm mapping.
- Composition root có thể import cả adapter và application để nối object.
- Application/domain **không được** import controller, `DataSource`, Spring MVC hoặc class của adapter.

### 4.1. Trình tự gọi lúc chạy

```mermaid
sequenceDiagram
    actor Client
    participant C as HTTP Controller
    participant U as Input Port / Interactor
    participant G as OrderGateway / JDBC Adapter
    participant D as Order Domain
    participant DB as Database
    Client->>C: POST /orders/O-42/confirm
    C->>U: execute(ConfirmOrderCommand)
    U->>G: findById("O-42")
    G->>DB: SELECT id, owner, subtotal, status, version
    DB-->>G: row
    G-->>U: Loaded(Order, version)
    U->>U: Kiểm tra quyền theo actorId
    U->>D: confirm()
    D-->>U: Order(CONFIRMED)
    U->>G: save(confirmed, expectedVersion)
    G->>DB: UPDATE ... WHERE id AND version
    DB-->>G: 1 row hoặc conflict
    G-->>U: hoàn tất
    U-->>C: ConfirmOrderResult
    C-->>Client: HTTP 200 + JSON
```

Controller không biết việc lưu cần SQL, phiên bản hay bao nhiêu bước. Use case không biết route hoặc HTTP response; entity không biết database.

## 5. Ví dụ Java 17 xuyên suốt: xác nhận đơn hàng

Ta dùng các quy tắc giả định:

1. Đơn có mã `id`, mã khách sở hữu `customerId`, tổng tiền hàng bằng VNĐ và trạng thái `DRAFT` hoặc `CONFIRMED`.
2. Đơn chỉ được xác nhận nếu đang ở `DRAFT` và tổng tiền hàng lớn hơn 0.
3. Chỉ khách sở hữu đơn được yêu cầu xác nhận trong use case ví dụ.
4. Mọi cập nhật cần phát hiện phiên bản đã thay đổi để tránh ghi đè trong tình huống đồng thời.
5. REST endpoint `POST /orders/{id}/confirm` lấy danh tính từ context xác thực, gọi input port và trả kết quả.

Mỗi khối code dưới đây thể hiện **một tệp riêng** theo package. Domain và application **không phụ thuộc Spring hoặc JDBC**; chỉ các adapter và bootstrap mới cần thư viện kỹ thuật. Hệ thống thật có thể có nhiều trạng thái, actor roles, kiểm tra thanh toán, giao dịch và domain events; ví dụ chỉ nhằm làm rõ constructor injection và input boundary.

### 5.1. Domain: bảo vệ bất biến và trạng thái

```java
// example/domain/Order.java
package example.domain;

import java.util.Objects;

public record Order(
        String id, String customerId, long subtotalVnd, Status status) {

    public enum Status { DRAFT, CONFIRMED }

    public Order {
        if (id == null || id.isBlank()
                || customerId == null || customerId.isBlank()
                || subtotalVnd < 0) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
        Objects.requireNonNull(status, "status");
    }

    // Trả về một snapshot mới thay vì để caller sửa trực tiếp state.
    public Order confirm() {
        if (status != Status.DRAFT) {
            throw new CannotConfirm("Đơn không ở trạng thái DRAFT");
        }
        if (subtotalVnd == 0) {
            throw new CannotConfirm("Đơn rỗng không thể xác nhận");
        }
        return new Order(id, customerId, subtotalVnd, Status.CONFIRMED);
    }

    public static final class CannotConfirm extends RuntimeException {
        public CannotConfirm(String message) {
            super(message);
        }
    }
}
```

`Order.confirm()` là một **hành vi nghiệp vụ** chứ không phải câu lệnh HTTP hoặc SQL. Bất kể đầu vào đến từ web, CLI hay message consumer, caller không thể yêu cầu `confirm()` trên một đơn trống hoặc đã xác nhận rồi mà không nhận lỗi.

Ở đây `Order` là record bất biến để giữ ví dụ ngắn; nếu mô hình lớn lên thành aggregate có vòng đời phức tạp, có thể dùng class encapsulate trạng thái với các method chuyển đổi rõ hơn. **Bất biến và quyền sở hữu hành vi** mới là điều quan trọng, không phải cú pháp record.

### 5.2. Application định nghĩa command và result

```java
// example/application/ConfirmOrderCommand.java
package example.application;

public record ConfirmOrderCommand(String orderId, String actorId) {
    public ConfirmOrderCommand {
        if (orderId == null || orderId.isBlank()
                || actorId == null || actorId.isBlank()) {
            throw new InvalidCommand();
        }
        orderId = orderId.strip();
        actorId = actorId.strip();
    }

    public static final class InvalidCommand extends RuntimeException {
        public InvalidCommand() {
            super("Thiếu thông tin xác nhận đơn");
        }
    }
}
```

```java
// example/application/ConfirmOrderResult.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public record ConfirmOrderResult(String orderId, Order.Status status) {
    public ConfirmOrderResult {
        if (orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException("Thiếu mã đơn");
        }
        Objects.requireNonNull(status, "status");
    }
}
```

`ConfirmOrderCommand` mô tả **dữ liệu use case cần**. Nó không nhận `HttpServletRequest`, `@PathVariable`, `Principal` hoặc đối tượng security framework. `ConfirmOrderResult` không chứa `ResponseEntity` hay mã HTTP 200.

Trong ví dụ này `actorId` là ID đã được tầng ngoài chuyển từ principal xác thực, **không phải giá trị do client tự điền để xác nhận đơn của người khác**. Một hệ thống thật cần phân biệt `Principal.getName()` (có thể là username/email) với `CustomerId` nội bộ; adapter/security layer phải ánh xạ danh tính đáng tin vào kiểu được application chấp nhận.

### 5.3. Input port là API ổn định mà controller gọi

```java
// example/application/ConfirmOrderInputPort.java
package example.application;

@FunctionalInterface
public interface ConfirmOrderInputPort {
    ConfirmOrderResult execute(ConfirmOrderCommand command);
}
```

Interface:

- Do **application** sở hữu vì nó định nghĩa khả năng “xác nhận đơn”.
- Chỉ dùng dữ liệu của phía ứng dụng và domain.
- Không yêu cầu biết JDBC hay Spring.
- Cho phép fake đơn giản trong unit test của controller.

Method trả `ConfirmOrderResult` trực tiếp vì đây là một use case **đồng bộ**. Một mô hình Clean Architecture khác có thể dùng `ConfirmOrderOutputBoundary` để gọi presenter thay cho return result; cách nào cũng được nếu không kéo HTTP type vào phía trong.

### 5.4. Output port để interactor yêu cầu đọc và lưu

```java
// example/application/OrderGateway.java
package example.application;

import example.domain.Order;
import java.util.Objects;
import java.util.Optional;

public interface OrderGateway {
    Optional<LoadedOrder> findById(String orderId);

    void save(Order updatedOrder, long expectedVersion);

    record LoadedOrder(Order order, long version) {
        public LoadedOrder {
            Objects.requireNonNull(order, "order");
            if (version < 0) {
                throw new IllegalArgumentException("Version không hợp lệ");
            }
        }
    }

    final class Conflict extends RuntimeException {
        public Conflict(String orderId) {
            super("Đơn đã thay đổi: " + orderId);
        }
    }
}
```

Đây là **outbound/gateway port** của application, không phải interface của Spring Data. `LoadedOrder` chứa entity và token phiên bản. Use case chỉ biết rằng `save` phải kiểm tra phiên bản đọc trước đó; cách lưu là trách nhiệm adapter.

Vì bài học tập trung vào input port, không cần xây cả một framework repository generic. Port nhỏ và định hướng hành động giúp tránh rò rỉ `Pageable`, `EntityManager` hoặc `ResultSet`.

### 5.5. Interactor hiện thực input port và dùng output port

```java
// example/application/ConfirmOrderInteractor.java
package example.application;

import example.application.OrderGateway.LoadedOrder;
import example.domain.Order;
import java.util.Objects;

public final class ConfirmOrderInteractor
        implements ConfirmOrderInputPort {

    private final OrderGateway orders;

    public ConfirmOrderInteractor(OrderGateway orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public ConfirmOrderResult execute(ConfirmOrderCommand command) {
        Objects.requireNonNull(command, "command");
        LoadedOrder loaded = orders.findById(command.orderId())
                .orElseThrow(OrderMissing::new);
        Order order = loaded.order();

        // Kiểm tra quyền trong use case; không tin actorId từ URL/body.
        if (!order.customerId().equals(command.actorId())) {
            throw new NotAllowed();
        }

        Order confirmed = order.confirm(); // Bất biến thuộc domain.
        orders.save(confirmed, loaded.version());

        return new ConfirmOrderResult(
                confirmed.id(), confirmed.status());
    }

    public static final class OrderMissing extends RuntimeException {}
    public static final class NotAllowed extends RuntimeException {}
}
```

Interactor có constructor injection với `OrderGateway` vì **ứng dụng cần một khả năng lưu trữ**, nhưng không được tự `new JdbcOrderGateway(...)`. Controller lại tiêm **input port** thay vì biết interactor này. Đây là **hai ranh giới DI khác nhau**:

```text
Controller -> ConfirmOrderInputPort -> Interactor
                                         |
                                         v
                                 OrderGateway -> Jdbc Adapter
```

Việc kiểm tra chủ sở hữu trong use case là **quy tắc quyền của ví dụ**, không đại diện mọi hệ thống. Có thể cần vai trò nhân viên, chính sách ủy quyền, tenant isolation và audit. Đặc biệt, không chỉ kiểm tra `actorId` từ body; phải thiết lập danh tính qua một nguồn xác thực đáng tin và đảm bảo các đường xử lý khác cũng có chính sách tương đương.

### 5.6. Controller nhận input port ở constructor

```java
// example/adapter/web/ConfirmOrderController.java
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import java.security.Principal;
import java.util.Objects;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/orders")
public final class ConfirmOrderController {
    private final ConfirmOrderInputPort confirmOrder;

    public ConfirmOrderController(ConfirmOrderInputPort confirmOrder) {
        this.confirmOrder = Objects.requireNonNull(
                confirmOrder, "confirmOrder");
    }

    public record ConfirmOrderHttpResponse(
            String orderId, String status) {}

    @PostMapping("/{id}/confirm")
    public ResponseEntity<ConfirmOrderHttpResponse> confirm(
            @PathVariable("id") String id,
            Principal principal) {
        if (principal == null) {
            throw new ResponseStatusException(
                    HttpStatus.UNAUTHORIZED, "Authentication required");
        }

        ConfirmOrderResult result = confirmOrder.execute(
                new ConfirmOrderCommand(id, principal.getName()));
        return ResponseEntity.ok(new ConfirmOrderHttpResponse(
                result.orderId(), result.status().name()));
    }
}
```

Các điểm cần quan sát:

1. **Field là interface:** `ConfirmOrderInputPort`, không phải `ConfirmOrderInteractor` hoặc `JdbcOrderGateway`.
2. **Constructor khai báo dependency:** Nếu không có input port, controller không có cách hoạt động hợp lệ.
3. **Không `new` use case trong endpoint:** handler chỉ xây command nhẹ cho **từng request** và gọi dependency đã được cung cấp.
4. **Tách dữ liệu qua biên:** `Principal` và `ResponseEntity` ở web adapter; command/result ở application.
5. **Không có field lưu `actorId` hoặc trạng thái request:** một controller singleton có thể phục vụ nhiều request mà không chia sẻ sai dữ liệu giữa chúng.

`principal.getName()` trong ví dụ được **giả định** là mã khách hàng đã xác thực như `C-7`. Nếu framework trả username, email hoặc external subject, web/security adapter phải ánh xạ tới `CustomerId` nội bộ trước khi gọi use case. **Không được suy diễn mọi principal name là cùng loại ID với `Order.customerId`.**

Tương tự, có thể lấy principal bằng annotation của Spring Security nếu ứng dụng dùng Spring Security. Khi đó annotation và đối tượng framework vẫn ở **web/security adapter**, không làm bẩn input port.

### 5.7. Map lỗi ứng dụng sang HTTP ở phía ngoài

```java
// example/adapter/web/ConfirmOrderHttpErrors.java
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInteractor;
import example.application.OrderGateway;
import example.domain.Order;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class ConfirmOrderHttpErrors {
    public record ErrorHttpResponse(String code) {}

    @ExceptionHandler(ConfirmOrderCommand.InvalidCommand.class)
    public ResponseEntity<ErrorHttpResponse> invalidInput() {
        return ResponseEntity.badRequest()
                .body(new ErrorHttpResponse("INVALID_COMMAND"));
    }

    @ExceptionHandler(ConfirmOrderInteractor.OrderMissing.class)
    public ResponseEntity<ErrorHttpResponse> notFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    // Với chính sách ví dụ, không xác nhận sự tồn tại đơn
    // cho một người không sở hữu đơn.
    @ExceptionHandler(ConfirmOrderInteractor.NotAllowed.class)
    public ResponseEntity<ErrorHttpResponse> concealed() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorHttpResponse("ORDER_NOT_FOUND"));
    }

    @ExceptionHandler(Order.CannotConfirm.class)
    public ResponseEntity<ErrorHttpResponse> invalidState() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("ORDER_NOT_CONFIRMABLE"));
    }

    @ExceptionHandler(OrderGateway.Conflict.class)
    public ResponseEntity<ErrorHttpResponse> staleVersion() {
        return ResponseEntity.status(HttpStatus.CONFLICT)
                .body(new ErrorHttpResponse("ORDER_CHANGED"));
    }
}
```

Đối với ví dụ, chọn **404 cho cả không tìm thấy và không có quyền** để không tiết lộ sự tồn tại của đơn cho người lạ. Trong một API khác, chính sách có thể yêu cầu 403; phải thống nhất với bảo mật và contract của sản phẩm. Lỗi trạng thái đơn hoặc phiên bản được map thành 409; domain **không** biết HTTP 409.

Đoạn mã chưa bao gồm handler cho lỗi parser, content type, authentication/authorization filter hoặc exception SQL không đoán trước. Trong sản phẩm thật cần một **error contract** nhất quán, logging an toàn và phản hồi 5xx không lộ host, câu SQL, stack trace hoặc dữ liệu cá nhân.

### 5.8. JDBC adapter hiện thực output port, không thuộc controller

```java
// example/adapter/jdbc/JdbcOrderGateway.java
package example.adapter.jdbc;

import example.application.OrderGateway;
import example.domain.Order;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;
import javax.sql.DataSource;

public final class JdbcOrderGateway implements OrderGateway {
    private final DataSource source;

    public JdbcOrderGateway(DataSource source) {
        this.source = Objects.requireNonNull(source, "source");
    }

    @Override
    public Optional<LoadedOrder> findById(String orderId) {
        String sql = """
                SELECT id, customer_id, subtotal_vnd, status, version
                FROM orders WHERE id = ?
                """;
        try (var connection = source.getConnection();
             var stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, orderId);
            try (var rows = stmt.executeQuery()) {
                if (!rows.next()) return Optional.empty();

                long subtotal = rows.getLong("subtotal_vnd");
                if (rows.wasNull()) {
                    throw new IllegalStateException("subtotal_vnd NULL");
                }
                long version = rows.getLong("version");
                if (rows.wasNull()) {
                    throw new IllegalStateException("version NULL");
                }
                Order order = new Order(
                        rows.getString("id"),
                        rows.getString("customer_id"),
                        subtotal,
                        Order.Status.valueOf(rows.getString("status")));
                return Optional.of(new LoadedOrder(order, version));
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không đọc được đơn", ex);
        }
    }

    @Override
    public void save(Order updatedOrder, long expectedVersion) {
        Objects.requireNonNull(updatedOrder, "updatedOrder");
        if (updatedOrder.status() != Order.Status.CONFIRMED) {
            throw new IllegalArgumentException("Chỉ lưu trạng thái CONFIRMED");
        }
        String sql = """
                UPDATE orders SET status = ?, version = version + 1
                WHERE id = ? AND version = ? AND status = 'DRAFT'
                """;
        try (var connection = source.getConnection();
             var stmt = connection.prepareStatement(sql)) {
            stmt.setString(1, updatedOrder.status().name());
            stmt.setString(2, updatedOrder.id());
            stmt.setLong(3, expectedVersion);
            if (stmt.executeUpdate() != 1) {
                throw new Conflict(updatedOrder.id());
            }
        } catch (SQLException ex) {
            throw new IllegalStateException("Không lưu được đơn", ex);
        }
    }
}
```

Adapter biết tên bảng, các cột SQL, `DataSource`, cách đọc row và cập nhật có điều kiện. Nó ánh xạ dữ liệu thành `Order` và trả qua `OrderGateway`. **Controller không import một dòng mã JDBC nào.**

`WHERE version = ? AND status = 'DRAFT'` là một phần cơ chế **optimistic concurrency** dành cho tình huống ví dụ. Để nó có hiệu lực, **mọi đường cập nhật cùng bản ghi phải quản lý version nhất quán**. Nếu thay đổi owner hoặc các trường khác không tăng version, kiểm tra quyền dựa trên bản đọc cũ có thể không còn đúng lúc ghi. Hệ thống thật cần xét transaction, tenant/owner predicate, cập nhật nhiều bảng, authorization tại thời điểm commit và mức cô lập giao dịch.

Phần code trên không có transaction bao trùm thao tác đọc–ghi và chỉ cập nhật một bảng; không nên xem nó là giải pháp hoàn chỉnh cho mọi ca đồng thời. Có thể triển khai transaction ở application boundary/adapter theo chính sách hệ thống, nhưng không để domain phụ thuộc annotation transaction của framework.

Nếu gateway mất kết nối, adapter chuyển `SQLException` thành lỗi hạ tầng không lộ kiểu driver trong chữ ký port. Khi use case cần phân biệt lỗi tạm thời để retry, nên định nghĩa loại lỗi ứng dụng hoặc `Result` do phía application sở hữu, thay vì bắt interactor import `SQLException`.

## 6. Composition root mới là nơi chọn implementation

Trong ví dụ với Spring Boot, ta có thể dùng `@Configuration` để nối các bean:

```java
// example/bootstrap/OrderConfirmationConfiguration.java
package example.bootstrap;

import example.adapter.jdbc.JdbcOrderGateway;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderInteractor;
import example.application.OrderGateway;
import javax.sql.DataSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderConfirmationConfiguration {

    @Bean
    public OrderGateway orderGateway(DataSource source) {
        return new JdbcOrderGateway(source);
    }

    @Bean
    public ConfirmOrderInputPort confirmOrderInputPort(
            OrderGateway gateway) {
        return new ConfirmOrderInteractor(gateway);
    }
}
```

`ConfirmOrderController` được Spring phát hiện qua `@RestController`, và Spring truyền bean `ConfirmOrderInputPort` vào **constructor duy nhất** của controller. Với một constructor phù hợp, Spring không bắt buộc viết `@Autowired` trên constructor.

Spring Boot cần một `DataSource` đã được cấu hình bên ngoài (URL, thông tin xác thực và connection pool). **Không đưa các bí mật kết nối vào controller, use case hoặc file Markdown ví dụ.**

### 6.1. Vòng đời các dependency

| Dependency | Vòng đời điển hình | Lưu ý |
| --- | --- | --- |
| Controller | Singleton trong Spring MVC thường gặp | Giữ field dependency bất biến; không lưu `actorId`/request body vào field |
| Input port/interactor | Thường là singleton nếu stateless | Các dependency sử dụng phải thread-safe theo cách dùng |
| JDBC gateway | Có thể là singleton giữ `DataSource` | Không giữ một `Connection` dùng chung giữa nhiều request |
| DataSource/connection pool | Quản lý bởi bootstrap/framework | Cấp và thu hồi connection đúng cách; quản lý đóng tài nguyên |
| Request DTO/command | Tạo cho mỗi request | Không giữ như mutable singleton state |
| HTTP response DTO | Tạo theo kết quả mỗi request | Không dùng một response mutable chung |

Constructor injection chỉ quyết định **cách nhận dependency**, không tự bảo đảm thread safety. Một controller singleton với field `lastUserId` hoặc `lastResult` vẫn có lỗi race condition và rò rỉ thông tin người dùng.

### 6.2. Nếu có hai implementation của input port?

Nếu Spring tìm thấy hai bean cùng kiểu `ConfirmOrderInputPort`, injection có thể bị **mơ hồ**. Giải pháp là cấu hình rõ một bean phù hợp, hoặc dùng tên bean/`@Qualifier` ở tầng wiring theo tiêu chuẩn dự án. Không nên cho controller tự chọn dựa trên `instanceof` hoặc đọc biến môi trường để `new` implementation.

Với yêu cầu chọn chính sách khác nhau theo tenant hoặc tính năng, hãy định nghĩa chiến lược/abstraction có ý nghĩa và đưa quyết định vào tầng phù hợp; **không mặc định một factory trong controller** là giải pháp sạch.

### 6.3. Thay adapter mà không đổi controller

Giả sử thay PostgreSQL bằng một dịch vụ nội bộ. Chỉ cần một adapter khác hiện thực `OrderGateway`:

```java
// Ý tưởng ở composition root:
OrderGateway gateway = new RemoteOrderGateway(remoteClient);
ConfirmOrderInputPort input = new ConfirmOrderInteractor(gateway);
ConfirmOrderController controller = new ConfirmOrderController(input);
```

`RemoteOrderGateway` và `remoteClient` ở đây là **tên minh họa**, không phải class đã được định nghĩa trong ví dụ. Nếu hợp đồng vẫn tương thích, controller không thay vì nó chỉ gọi input port. Tuy nhiên nếu API đối tác có ngữ nghĩa cập nhật khác, ví dụ không hỗ trợ optimistic concurrency, không thể khẳng định thay adapter là miễn phí; phải bảo đảm những yêu cầu về nhất quán và lỗi của port được đáp ứng.

## 7. So sánh constructor injection với các cách khác

| Cách thiết kế | Ví dụ | Hệ quả | Khi nào cân nhắc |
| --- | --- | --- | --- |
| **Constructor injection qua input port** | `Controller(ConfirmOrderInputPort port)` | Dependency bắt buộc, test bằng fake, ít coupling | Mặc định phù hợp cho controller |
| Inject class interactor cụ thể | `Controller(ConfirmOrderInteractor uc)` | Vẫn hướng vào application, nhưng controller biết implementation | Có thể chấp nhận nếu input port interface không cần thiết |
| Field injection | `@Autowired private ConfirmOrderInputPort port;` | Khó thể hiện invariant lúc tạo, khó tạo bằng Java thuần | Thường không ưu tiên trong code mới |
| Setter injection | `setConfirmOrder(port)` | Object có thể chưa được cấu hình hoặc bị thay đổi | Khi dependency thật sự tùy chọn/được thay thế có chủ đích |
| `new` interactor/adapter trong controller | `new ConfirmOrderInteractor(new JdbcOrderGateway(...))` | Controller sở hữu wiring và biết hạ tầng | Tránh trong controller |
| Service locator trong handler | `container.getBean(ConfirmOrderInputPort.class)` | Dependency ẩn, gắn controller với container | Tránh khi có thể inject qua constructor |
| Static global/singleton tự tạo | `ConfirmOrderService.getInstance()` | Trạng thái toàn cục, khó test và kiểm soát vòng đời | Không dùng để né DI |

### 7.1. Field injection che đi điều kiện khởi tạo

```java
// Không ưu tiên:
@RestController
class ConfirmOrderController {
    @Autowired
    private ConfirmOrderInputPort confirmOrder;
}
```

Một test hoặc thư viện tạo class này bằng `new ConfirmOrderController()` sẽ nhận controller chưa có dependency. Constructor injection khiến **thiếu dependency được phát hiện khi tạo**, và class dùng được trong unit test mà không cần chạy container.

### 7.2. Service locator vẫn là dependency ở runtime

```java
// Chống ví dụ: mỗi handler tự hỏi IoC container về dependency.
ConfirmOrderInputPort port =
        applicationContext.getBean(ConfirmOrderInputPort.class);
port.execute(command);
```

Với service locator, chữ ký constructor không còn nói rõ controller cần gì. Test phải chuẩn bị hoặc fake một container, còn controller phải biết API container. **IoC container nên nằm ở composition root**, không xuất hiện trong nghiệp vụ request handler nếu không có lý do kỹ thuật đặc biệt.

### 7.3. Interface sai chỗ vẫn làm hỏng Dependency Rule

```java
// Chống ví dụ: đặt port tại infrastructure và trả kiểu framework.
package infrastructure.order;

public interface ConfirmOrderInputPort {
    org.springframework.http.ResponseEntity<OrderJpaEntity>
        execute(org.springframework.web.context.request.WebRequest request);
}
```

Dù controller nhận interface qua constructor, **application không thể hiện thực interface này mà không phụ thuộc Spring/JPA**. Đặt input port ở application và dùng command/result theo ngôn ngữ use case; để web adapter chuyển dữ liệu HTTP và persistence adapter chuyển kiểu ORM.

## 8. Kiểm thử controller độc lập: giá trị lớn nhất của constructor injection

Vì controller nhận input port qua constructor, **test có thể truyền fake** và quan sát chính xác command được tạo ra. Không cần khởi động server, kết nối database hoặc tạo Spring context cho các kiểm tra điều phối đơn giản.

### 8.1. Unit test controller bằng fake input port

```java
// example/adapter/web/ConfirmOrderControllerTest.java — JUnit 5
package example.adapter.web;

import example.application.ConfirmOrderCommand;
import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import example.domain.Order;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderControllerTest {
    @Test
    void mapsAuthenticatedRequestToInputPort() {
        AtomicReference<ConfirmOrderCommand> captured =
                new AtomicReference<>();
        ConfirmOrderInputPort fake = command -> {
            captured.set(command);
            return new ConfirmOrderResult(
                    command.orderId(), Order.Status.CONFIRMED);
        };

        // Constructor injection: không dùng Spring context hay database.
        ConfirmOrderController controller = new ConfirmOrderController(fake);
        var response = controller.confirm("O-42", () -> "C-7");

        assertEquals(HttpStatus.OK, response.getStatusCode());
        assertEquals("O-42", captured.get().orderId());
        assertEquals("C-7", captured.get().actorId());
        assertNotNull(response.getBody());
        assertEquals("CONFIRMED", response.getBody().status());
    }

    @Test
    void refusesAnonymousCallerBeforeInvokingUseCase() {
        ConfirmOrderInputPort fake = command -> {
            throw new AssertionError("Không được gọi use case");
        };
        ConfirmOrderController controller = new ConfirmOrderController(fake);

        ResponseStatusException error = assertThrows(
                ResponseStatusException.class,
                () -> controller.confirm("O-42", null));
        assertEquals(HttpStatus.UNAUTHORIZED, error.getStatusCode());
    }

    @Test
    void requiresDependencyAtConstruction() {
        assertThrows(NullPointerException.class,
                () -> new ConfirmOrderController(null));
    }
}
```

Test này kiểm tra **controller có gọi đúng input port, truyền đúng danh tính và ánh xạ kết quả**. Nó không kiểm tra logic xác nhận của entity hoặc SQL. Vì controller thuần Java có thể được tạo bằng `new` **trong test**, không có gì mâu thuẫn với nguyên tắc “không `new` interactor/adapter bên trong controller”.

### 8.2. Unit test interactor với fake gateway

```java
// example/application/ConfirmOrderInteractorTest.java — JUnit 5
package example.application;

import example.application.OrderGateway.LoadedOrder;
import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class ConfirmOrderInteractorTest {
    static final class FakeGateway implements OrderGateway {
        Optional<LoadedOrder> loaded = Optional.empty();
        Order saved;
        long savedVersion = -1L;
        int saveCount;

        @Override
        public Optional<LoadedOrder> findById(String id) {
            return loaded;
        }

        @Override
        public void save(Order order, long expectedVersion) {
            saved = order;
            savedVersion = expectedVersion;
            saveCount++;
        }
    }

    @Test
    void confirmsOwnedDraftAndPersistsWithVersion() {
        var draft = new Order(
                "O-42", "C-7", 120_000L, Order.Status.DRAFT);
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(draft, 12L));

        ConfirmOrderInputPort useCase =
                new ConfirmOrderInteractor(gateway);
        ConfirmOrderResult result = useCase.execute(
                new ConfirmOrderCommand("O-42", "C-7"));

        assertEquals(Order.Status.CONFIRMED, result.status());
        assertNotNull(gateway.saved);
        assertEquals(Order.Status.CONFIRMED, gateway.saved.status());
        assertEquals(12L, gateway.savedVersion);
        assertEquals(1, gateway.saveCount);
    }

    @Test
    void refusesOtherCustomerWithoutSaving() {
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(
                new Order("O-42", "C-7", 120_000L, Order.Status.DRAFT),
                12L));

        var useCase = new ConfirmOrderInteractor(gateway);
        assertThrows(ConfirmOrderInteractor.NotAllowed.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("O-42", "C-999")));
        assertEquals(0, gateway.saveCount);
    }

    @Test
    void refusesEmptyOrderBeforeSaving() {
        FakeGateway gateway = new FakeGateway();
        gateway.loaded = Optional.of(new LoadedOrder(
                new Order("O-42", "C-7", 0L, Order.Status.DRAFT),
                12L));

        var useCase = new ConfirmOrderInteractor(gateway);
        assertThrows(Order.CannotConfirm.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("O-42", "C-7")));
        assertEquals(0, gateway.saveCount);
    }

    @Test
    void reportsNotFoundWithoutSaving() {
        FakeGateway gateway = new FakeGateway();
        var useCase = new ConfirmOrderInteractor(gateway);

        assertThrows(ConfirmOrderInteractor.OrderMissing.class,
                () -> useCase.execute(
                        new ConfirmOrderCommand("missing", "C-7")));
        assertEquals(0, gateway.saveCount);
    }
}
```

Test application không import `JdbcOrderGateway`, Spring MVC hay `DataSource`. Việc thay persistence adapter không làm đổi các test này nếu `OrderGateway` vẫn đáp ứng đúng hợp đồng.

### 8.3. Web MVC test cho route, JSON và exception mapping

Một controller unit test thuần chưa chứng minh cấu hình Spring MVC, route, serializer hoặc advice hoạt động. Có thể dùng Spring MVC Test theo cách **standalone** để kiểm tra một lát cắt giao thức:

```java
// example/adapter/web/ConfirmOrderWebTest.java — minh họa Spring MVC Test
package example.adapter.web;

import example.application.ConfirmOrderInputPort;
import example.application.ConfirmOrderResult;
import example.domain.Order;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class ConfirmOrderWebTest {
    @Test
    void postRouteReturnsApiResponse() throws Exception {
        ConfirmOrderInputPort fake = cmd -> new ConfirmOrderResult(
                cmd.orderId(), Order.Status.CONFIRMED);

        MockMvc mvc = MockMvcBuilders
                .standaloneSetup(new ConfirmOrderController(fake))
                .setControllerAdvice(new ConfirmOrderHttpErrors())
                .build();

        mvc.perform(post("/orders/O-42/confirm")
                .principal(() -> "C-7"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.orderId").value("O-42"))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));
    }
}
```

Ví dụ giả định có dependency Spring MVC Test và JSON converter trong test classpath. `standaloneSetup` **không thay thế integration test cấu hình security filter chain hoặc toàn bộ Spring Boot context**. Với ứng dụng thật, nên có test:

- Request không xác thực bị chặn theo cấu hình bảo mật thực.
- Principal được ánh xạ đúng sang mã khách nội bộ.
- Chính sách CSRF, authentication và authorization phù hợp phương thức POST.
- Error contract cho 400/404/409 và lỗi 5xx an toàn.
- Bean input port được injection đúng khi khởi động hệ thống.

### 8.4. Integration test cho composition root và JDBC adapter

Các test cần thiết khác:

- **Wiring:** context có đúng một bean `ConfirmOrderInputPort` phù hợp, controller nhận đúng dependency và không xảy ra vòng phụ thuộc.
- **Mapping JDBC:** row hợp lệ thành domain entity, dữ liệu NULL/status lạ bị phát hiện, kết nối được đóng đúng.
- **Optimistic concurrency:** hai giao dịch cùng đọc version cũ thì chỉ một cập nhật hợp lệ theo hợp đồng; lần còn lại nhận `OrderGateway.Conflict`.
- **Đường ghi khác:** mọi luồng cập nhật đơn đều tăng version đúng; không có bypass qua script/adapter khác làm mất hiệu lực kiểm tra.
- **Bảo mật:** client không thể gửi `actorId` giả để xác nhận đơn người khác; không lộ sự tồn tại bản ghi trái phép.

**Constructor injection giúp tách các lớp để test, nhưng không tự bảo đảm tính đúng đắn của transaction, security hay mapping.**

## 9. Các lỗi thực tế dễ mắc khi áp dụng DI cho controller

### 9.1. Inject input port nhưng interface đặt trong infrastructure

```text
Không phù hợp:
  web.Controller -> infrastructure.ConfirmOrderInputPort
  application.Interactor -> infrastructure.ConfirmOrderInputPort

Phù hợp:
  web.Controller -> application.ConfirmOrderInputPort
  application.Interactor implements application.ConfirmOrderInputPort
```

Interface do phía **chính sách sử dụng** sở hữu. Cả vị trí package lẫn kiểu trong chữ ký phải được xem xét. Có interface không cứu được code nếu use case import một tầng ngoài chỉ để truy cập nó.

### 9.2. Tiêm framework repository vào controller rồi gọi trực tiếp

```java
// Không phù hợp cho một hành động cần chính sách use case.
@RestController
class OrderController {
    private final JpaOrderRepository repository;

    OrderController(JpaOrderRepository repository) {
        this.repository = repository;
    }

    // Handler tự đổi trạng thái rồi save...
}
```

Đây vẫn là **constructor injection**, nhưng controller đang trực tiếp thao tác persistence và có nguy cơ bỏ qua quy tắc domain/use case. Với CRUD rất đơn giản, một ứng dụng có thể chấp nhận thiết kế khác; nhưng nếu mục tiêu là bảo vệ chính sách Clean Architecture, controller nên gọi input port của use case.

### 9.3. Cho controller quyết định nghiệp vụ

```java
// Chống ví dụ: chỉ HTTP channel kiểm tra, kênh khác có thể bỏ qua.
if (order.getSubtotalVnd() > 0 && order.getStatus() == DRAFT) {
    order.setStatus(CONFIRMED);
}
```

Use case hoặc domain phải là nơi bảo vệ quy tắc. Controller chỉ quyết định chi tiết HTTP và có thể từ chối cú pháp input không hợp lệ sớm; không nên là **đường bảo vệ duy nhất** của bất biến.

### 9.4. Truyền thẳng đối tượng HTTP/security framework vào input port

```java
// Chống ví dụ: application buộc biết thế giới HTTP.
interface ConfirmOrderInputPort {
    ResponseEntity<?> execute(HttpServletRequest request);
}
```

Hãy chuyển request sang `ConfirmOrderCommand`, với danh tính đã xác thực, mã đơn và dữ liệu nghiệp vụ cần thiết. HTTP adapter xử lý route, headers và cách phản hồi. Nếu domain cần vai trò/ngữ cảnh ủy quyền, tạo **kiểu thuộc application/domain** thay cho `HttpServletRequest`.

### 9.5. Dùng static context hoặc `getBean()` trong method

Mỗi lần handler tự tra cứu container, dependency bị ẩn, thử nghiệm khó thay thế và code phụ thuộc API container. Nếu input port là bắt buộc, **nhận qua constructor** là cách rõ ràng hơn.

### 9.6. Inject dependency nhưng giữ trạng thái theo request trong singleton

```java
// Sai nếu controller là singleton phục vụ nhiều request đồng thời.
private String currentCustomerId;
private ConfirmOrderResult lastResult;
```

Hai request có thể ghi đè và đọc nhầm dữ liệu. Dùng biến cục bộ trong handler và command/result bất biến. Nếu cần state theo phiên, phải chọn scope/phạm vi sở hữu có chủ đích, không giấu state trong singleton.

### 9.7. Mọi thứ đều là service có thể inject

Không phải bất kỳ phép tính đơn giản nào cũng cần một interface và bean. Những phép tính domain thuần có thể là method của entity/value object/domain service. Controller chỉ cần biết **đầu mối use case**, không nên nhận mười repository, clock, generator, gateway rồi tự điều phối chính sách.

### 9.8. Tạo input port interface nhưng trả về kiểu của presenter HTTP

```java
// Không nên: framework type xuất hiện ở ứng dụng.
interface ConfirmOrderInputPort {
    ResponseEntity<ConfirmHttpResponse> execute(ConfirmOrderCommand cmd);
}
```

Chọn `ConfirmOrderResult` hoặc output boundary thuộc application; web adapter map sang `ResponseEntity`. Khi thêm CLI, gRPC hoặc batch entry point, use case không cần import web framework.

## 10. Những câu hỏi kiến trúc cần trả lời trước khi refactor

### 10.1. Đặt input port ở domain hay application?

Input port mô tả **một tình huống sử dụng ứng dụng**, ví dụ `ConfirmOrder` hoặc `ApproveRefund`, nên thường đặt ở **application**. Domain sở hữu bất biến và chính sách cốt lõi, không cần biết rằng một HTTP endpoint cụ thể gọi use case nào.

Khi một domain service cần dữ liệu bên ngoài, nó có thể nhận snapshot từ use case hoặc phụ thuộc abstraction mang ngữ nghĩa miền. Đó là câu chuyện về **output/domain boundary**, không phải lý do đặt input port của controller vào domain.

### 10.2. Có cần input port interface cho mọi controller?

Không. Nếu controller phụ thuộc class use case thuộc application mà không biết hạ tầng, Dependency Rule vẫn đúng. Tuy nhiên interface input port đáng cân nhắc khi:

- Muốn nhiều input adapter chia sẻ một hợp đồng ứng dụng rõ ràng.
- Muốn unit test controller bằng fake đơn giản.
- Muốn che lớp interactor cụ thể hoặc hỗ trợ cấu hình implementation theo môi trường.
- Muốn giới hạn API mà web adapter được phép gọi.

Không cần tạo interface chỉ để đặt tiền tố `I`. Chi phí thêm abstraction nên được biện minh bằng mục tiêu bảo vệ ranh giới.

### 10.3. Controller có nên trả kết quả thẳng từ input port?

Với request đồng bộ, `ConfirmOrderResult execute(command)` có thể là hợp đồng đơn giản và hiệu quả. Web adapter chuyển result sang response DTO riêng. Một hệ thống khác có thể dùng **output boundary/presenter** do application định nghĩa, nơi use case gọi presenter để tách cách trình bày.

Hai cách đều có thể tuân thủ Clean Architecture. Quan trọng là **kiểu HTTP không xuất hiện trong hợp đồng application** và lifetime của presenter (nếu có mutable state) phù hợp với từng request.

### 10.4. Cấu hình transaction ở đâu?

Controller không nên tự bắt đầu/commit transaction để thao tác nghiệp vụ. Transaction boundary có thể được điều phối bởi application service và áp dụng bằng decorator/adapter/framework configuration ở tầng ngoài, tùy kiến trúc. Nếu gắn annotation transaction của Spring trực tiếp lên interactor, nhóm cần nhận thức đó là **một phụ thuộc framework vào application** và cân nhắc đánh đổi với mục tiêu độc lập framework.

Không có một cách chung cho mọi hệ thống; yêu cầu nhất quán khi lưu nhiều bảng, phát sự kiện, optimistic locking và retry phải được làm rõ. **DI không thay thế thiết kế giao dịch.**

### 10.5. Kiểm soát quyền ở đâu?

Security middleware có thể xác thực, chặn route hoặc áp chính sách giao thức; use case vẫn phải bảo vệ quy tắc ai được thao tác trên đơn cụ thể. Một batch job hoặc message consumer không đi qua cùng HTTP filter chain có thể gọi use case qua input adapter khác.

Trong ví dụ, controller truyền `actorId` lấy từ principal được xác thực, use case kiểm tra sở hữu. Với hệ thống đa tenant hoặc vai trò phức tạp, command có thể dùng value object `ActorContext` do application sở hữu và một authorization port, nhưng vẫn phải kiểm tra tại boundary đáng tin và cập nhật nguyên tắc đồng thời.

## 11. Quy trình refactor controller đang tự tạo dependency

Giả sử controller hiện tại gọi `new JdbcOrderGateway(...)` và `new ConfirmOrderInteractor(...)`. Một lộ trình nhỏ, kiểm soát rủi ro:

1. **Viết rõ hành vi endpoint hiện tại.** Status code, body, lỗi xác thực, quyền truy cập và các quy tắc xác nhận đơn.
2. **Định nghĩa input command/result của use case.** Chỉ chứa dữ liệu ứng dụng cần; không có request/response framework.
3. **Tạo `ConfirmOrderInputPort` ở application.** Method diễn đạt hành động `execute(command)` thay vì endpoint/method HTTP.
4. **Để interactor hiện thực input port.** Interactor chỉ import domain và output gateway ports.
5. **Tách persistence thành adapter hiện thực `OrderGateway`.** Mapping SQL/ORM và xử lý lỗi bên ngoài domain/application.
6. **Đổi constructor của controller nhận input port.** Bỏ `new` implementation khỏi controller; chỉ giữ request parsing, command mapping và response mapping.
7. **Đặt wiring ở composition root.** Tạo bean port, interactor, gateway adapter và cấu hình DataSource hoặc các dependency hạ tầng.
8. **Viết ba lớp test.** Controller unit test với fake port; interactor unit test với fake gateway; web/JDBC integration test và wiring test.
9. **Thử thay một implementation.** Inject fake/memory gateway hoặc adapter khác; xác định chính sách và controller có phải sửa không.
10. **Review imports và vòng đời.** Controller không import JDBC/Interactor cụ thể, application không import Spring/JPA, controller singleton không có request state.

Trong hệ thống lớn, refactor theo từng endpoint/use case để hạn chế thay đổi quá rộng. Không cần thay toàn bộ database, authentication hay API contract cùng lúc nếu mục tiêu là làm sạch một ranh giới.

## 12. Checklist review pull request

Trước khi chấp nhận một controller mới hoặc refactor, kiểm tra:

1. **Constructor có nêu rõ dependency bắt buộc?** Field dependency nên `private final` và được kiểm tra khác null khi tạo.
2. **Dependency đó có phải input port do application sở hữu?** Nếu inject class cụ thể, vẫn bảo đảm class thuộc tầng phù hợp.
3. **Controller có `new` interactor, repository, connection, SDK client không?** Những hành vi đó thuộc composition root hoặc adapter thích hợp.
4. **Input port có chứa kiểu HTTP/ORM/framework không?** Cả tham số, kiểu trả về và lỗi cần được xem xét.
5. **Controller có tự quyết định chính sách nghiệp vụ không?** Nếu có, đưa về domain/use case.
6. **Danh tính dùng từ nguồn đã xác thực chưa?** Có kiểm tra quyền trên object ở use case và tránh lộ sự tồn tại dữ liệu không?
7. **Controller có giữ mutable state theo request trong singleton không?** Nếu có, cần đổi sang biến cục bộ/DTO bất biến hoặc chọn scope có chủ đích.
8. **Có thể tạo controller bằng fake input port trong unit test không?** Test có cần khởi động database một cách không cần thiết không?
9. **Composition root có cấu hình đúng dependency và vòng đời không?** Tránh bean trùng, vòng phụ thuộc và nhầm môi trường.
10. **Lỗi và dữ liệu ra ngoài có được mapping riêng ở HTTP adapter không?** Không trả raw SQL error hoặc domain object chứa trường nội bộ.

## 13. Bài tập thực hành

### Bài tập A — Refactor controller có `new`

Cho đoạn mã:

```java
@RestController
class RefundController {
    @PostMapping("/refunds/{id}/approve")
    public String approve(@PathVariable String id) {
        var repo = new JpaRefundRepository(/* ... */);
        var service = new ApproveRefundService(repo);
        return service.approve(id);
    }
}
```

**Yêu cầu:** Thiết kế `ApproveRefundInputPort`, `ApproveRefundCommand` và controller nhận input port qua constructor. Chỉ ra nơi tạo adapter và interactor.

*Gợi ý:* `application.ApproveRefundInputPort` mô tả hành động, `ApproveRefundInteractor` hiện thực, `RefundGateway` thuộc application, `JpaRefundAdapter` hiện thực gateway, composition root nối các object. HTTP adapter lấy danh tính người duyệt từ context xác thực và mapping result sang response.

### Bài tập B — Phân biệt DI, DIP và IoC container

Ba phương án:

```java
// A
Controller(JdbcOrderGateway gateway) { /* ... */ }

// B
Controller(ConfirmOrderInputPort port) { /* ... */ }

// C
Controller(ApplicationContext context) { /* handler gọi getBean */ }
```

**Yêu cầu:** Phương án nào sử dụng constructor injection? Phương án nào cô lập controller khỏi implementation? Phương án nào che dependency trong handler?

*Gợi ý:* A và B đều nhận dependency qua constructor, nhưng B phụ thuộc hợp đồng use case. C truyền container rồi thực hiện service location; không thể coi việc dùng IoC container là tự động đáp ứng DIP.

### Bài tập C — Test controller mà không cần database

Thiết kế fake `ConfirmOrderInputPort` lưu lại `ConfirmOrderCommand` được truyền vào. Kiểm tra:

- URL có `orderId = "O-42"` được đưa đúng vào command.
- Principal đã xác thực được chuyển thành `actorId` đúng loại.
- Result `CONFIRMED` được chuyển sang HTTP 200 và JSON đúng schema.
- Request không có principal không gọi use case.

*Gợi ý:* Tạo controller trực tiếp bằng `new ConfirmOrderController(fake)` trong test, hoàn toàn khác với việc controller **tự** tạo interactor khi chạy production.

### Bài tập D — Đổi adapter nhưng giữ controller

Một hệ thống thay `JdbcOrderGateway` bằng adapter truy cập dịch vụ đơn hàng bên ngoài. Dịch vụ mới không cung cấp trường version, chỉ cho phép cập nhật trạng thái không điều kiện.

**Yêu cầu:** Phân tích vì sao không thể chỉ thay wiring rồi tuyên bố hai adapter tương đương; đề xuất hợp đồng về optimistic concurrency hoặc giải pháp nhất quán thay thế.

*Gợi ý:* `OrderGateway.save(order, expectedVersion)` đã cam kết phát hiện cập nhật đồng thời. Adapter mới phải cung cấp hành vi tương đương (ETag/If-Match, compare-and-set, transaction hoặc thiết kế lại hợp đồng/chính sách). Không nên giả vờ bỏ qua `expectedVersion`.

### Bài tập E — Câu hỏi bảo mật và vòng đời

Một controller singleton có field `currentUserId`. Mỗi request gán field này từ `Principal`, sau đó gọi use case. Hai request đến gần như đồng thời.

**Yêu cầu:** Nêu rủi ro, sửa code dùng biến cục bộ/command bất biến và giải thích nơi nên kiểm tra quyền sở hữu đơn. Viết một test thể hiện các request không chia sẻ state.

*Gợi ý:* Không lưu dữ liệu request trong field singleton. Đưa actor từ principal đáng tin vào command; use case kiểm tra quyền và gateway bảo đảm dữ liệu đồng thời phù hợp. Test riêng không thay thế kiểm tra security context thật.

## 14. Tóm tắt

**Controller là input adapter, không phải composition root.** Controller nên nhận input port qua constructor injection, chuyển request ngoài thành command của application, gọi use case và ánh xạ kết quả hoặc lỗi trở lại giao thức. Việc lựa chọn interactor, gateway, database và các dependency kỹ thuật thuộc composition root.

**Constructor injection làm dependency hiện rõ nhưng không tự bảo đảm kiến trúc sạch.** Để thực sự tuân thủ Dependency Rule, input port và kiểu dữ liệu của nó phải thuộc phía chính sách sử dụng; interactor phụ thuộc domain và output port, còn adapter hạ tầng phụ thuộc các hợp đồng ấy để hiện thực. Kiểm thử với fake input port và fake gateway, kết hợp integration test cho wiring, security và persistence, giúp thay đổi controller/framework hoặc adapter dữ liệu mà hạn chế ảnh hưởng tới chính sách nghiệp vụ cốt lõi.
