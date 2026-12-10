# Hỗ trợ REST, GraphQL, CLI hoặc giao diện khác qua các inbound adapter

## 1. Một use case, nhiều cách đưa yêu cầu vào hệ thống

Một ứng dụng quản lý đơn hàng có chức năng **xem chi tiết đơn hàng**. Người dùng có thể truy cập chức năng đó từ REST API cho mobile, GraphQL cho web client, CLI cho nhân viên vận hành hoặc giao diện desktop/server-rendered UI.

Nếu mỗi kênh tự đọc database và tự kiểm tra quyền, cùng một quy tắc có thể được triển khai nhiều lần rồi dần lệch nhau. Nếu ép mọi kênh dùng chung một controller hoặc một DTO HTTP, giao diện mới lại bị buộc theo hợp đồng cũ.

Clean Architecture giải quyết bằng **inbound adapter** (*driving adapter*): mỗi kênh chuyển yêu cầu riêng của nó thành lệnh/query thuộc application rồi gọi **input port**. Use case thực hiện chính sách; adapter chuyển kết quả và lỗi về giao thức tương ứng.

**Ý tưởng cốt lõi:** REST, GraphQL, CLI và UI có thể gọi cùng một input port khi chúng yêu cầu cùng một hành động ứng dụng. Chúng vẫn giữ route, schema, tham số, response, cách xác thực và quy ước lỗi riêng.

Bài thuộc chương **API và giao diện** của module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_CLEAN_ARCHITECTURE`. Module hướng tới việc tách chính sách nghiệp vụ khỏi giao diện, cơ sở dữ liệu và framework theo **Dependency Rule**, đồng thời thiết kế entity, use case, boundary, adapter, composition root và kiểm thử phụ thuộc để hệ thống dễ thay đổi.

Sau bài này, bạn có thể xác định inbound adapter, thiết kế input port dùng được từ nhiều kênh, ánh xạ REST/GraphQL/CLI/UI vào command/query, giữ kiểm tra quyền ở đúng ranh giới và kiểm thử từng adapter mà không nhân bản chính sách nghiệp vụ.

## 2. Inbound adapter là gì?

**Inbound adapter** là thành phần nhận tín hiệu từ bên ngoài và chuyển nó thành lời gọi đến input port của application. Nó là điểm vào của một use case, không phải nơi sở hữu chính sách cốt lõi.

| Kênh | Inbound adapter thường gặp | Công việc của adapter |
| --- | --- | --- |
| REST | Controller/resource handler | Đọc path, query, header, body; map HTTP status và JSON |
| GraphQL | Query/mutation resolver | Đọc arguments, context; map result và GraphQL errors |
| CLI | Command handler/command runner | Parse arguments, options, stdin; map output và exit code |
| Server-rendered UI | Page/action controller | Đọc form, session, route; tạo view model/redirect |
| Desktop/mobile trong cùng process | UI event handler/view controller | Chuyển event thành command và cập nhật view state |
| Message broker | Consumer/message handler | Decode message, xác thực metadata, gọi use case và ack/retry |

Một frontend web chạy trong trình duyệt và gọi REST API là **client của inbound adapter phía server**. JavaScript trong browser không trực tiếp trở thành adapter của application server. Nếu UI nằm cùng process (ví dụ JavaFX hoặc desktop app), event handler có thể là inbound adapter trực tiếp.

### 2.1. Inbound adapter không phải input port

- **Input port** thuộc application, đặt tên theo hành động/use case: `GetOrderDetailsInputPort`, `PlaceOrderInputPort`.
- **Inbound adapter** thuộc phía ngoài: `OrderRestController`, `OrderGraphQlController`, `OrderCliCommand`.
- **Interactor** hiện thực input port, điều phối domain và output ports.

Adapter có thể phụ thuộc vào input port; chiều ngược lại không được xảy ra. Application không cần biết một yêu cầu đến từ URL, GraphQL field hay lệnh terminal.

### 2.2. Sơ đồ kiến trúc

```mermaid
flowchart TB
    REST["REST Controller"]
    GQL["GraphQL Resolver"]
    CLI["CLI Command"]
    UI["Desktop / Server UI"]
    PORT["GetOrderDetailsInputPort"]
    UC["GetOrderDetailsInteractor"]
    DOMAIN["Order / chính sách truy cập"]
    READER["OrderReader output port"]
    DB["Persistence Adapter"]

    REST --> PORT
    GQL --> PORT
    CLI --> PORT
    UI --> PORT
    UC -.->|"implements"| PORT
    UC --> DOMAIN
    UC --> READER
    DB -.->|"implements"| READER
```

Các kênh không gọi lẫn nhau. REST controller không gọi GraphQL resolver; CLI không gọi controller để tái sử dụng nghiệp vụ. **Tất cả gọi cùng input port** nếu ý định ứng dụng giống nhau.

## 3. Xác định khi nào nên dùng chung input port

Đừng chọn port chỉ vì hai endpoint trả dữ liệu giống nhau. Hãy so sánh **ý định nghiệp vụ** và quy tắc cần bảo vệ.

| Hai yêu cầu | Có thể dùng chung? | Lý do |
| --- | --- | --- |
| REST GET order by ID và GraphQL order(id) cùng xem một đơn theo quyền người dùng | Có | Cùng use case xem chi tiết |
| CLI orders show và desktop UI mở trang chi tiết đơn | Có | Khác giao diện, cùng ý định |
| REST tạo đơn và GraphQL createOrder cùng tạo đơn với cùng quy tắc | Có thể | Cùng use case; mỗi adapter map input riêng |
| GraphQL query lấy danh sách và use case xuất báo cáo có chính sách lọc khác | Có thể không | Mục tiêu và yêu cầu dữ liệu có thể khác |
| REST cancelOrder và CLI force-cancel bỏ qua một số điều kiện | Không nên ép chung nếu ngữ nghĩa khác | Hành động cưỡng chế cần use case và quyền riêng |

**Không tạo một input port tổng quát** như `execute(Map<String,Object>)` để phục vụ mọi kênh. Nó làm mất kiểu, làm mờ ý định và chuyển lỗi hợp đồng sang runtime. Mỗi input port nên thể hiện một hành động có tên và dữ liệu đầu vào rõ ràng.

## 4. Ví dụ xuyên suốt: xem chi tiết đơn hàng

Giả định:

1. Đơn có mã, mã khách sở hữu, tổng tiền VNĐ và trạng thái.
2. Người dùng chỉ được xem đơn thuộc về mình.
3. Nếu không tìm thấy đơn hoặc người dùng không sở hữu đơn, use case trả cùng một lỗi `OrderUnavailable` để tránh tiết lộ sự tồn tại của đơn.
4. REST, GraphQL và CLI đều cần cùng thông tin nghiệp vụ nhưng có hợp đồng trình bày khác nhau.

Ví dụ dùng Java 17. Các khối code tương ứng từng tệp theo package; code tập trung vào ranh giới và mapping, lược bỏ cấu hình xác thực/serialization đầy đủ của từng framework.

### 4.1. Domain và application contract

```java
// example/domain/Order.java
package example.domain;

public record Order(
        String id,
        String ownerId,
        long totalVnd,
        Status status) {

    public enum Status { DRAFT, CONFIRMED, CANCELLED }

    public Order {
        if (id == null || id.isBlank()
                || ownerId == null || ownerId.isBlank()
                || totalVnd < 0 || status == null) {
            throw new IllegalArgumentException("Đơn hàng không hợp lệ");
        }
    }

    public boolean belongsTo(String actorId) {
        return ownerId.equals(actorId);
    }
}
```

```java
// example/application/GetOrderDetailsQuery.java
package example.application;

public record GetOrderDetailsQuery(String orderId, String actorId) {
    public GetOrderDetailsQuery {
        if (orderId == null || orderId.isBlank()
                || actorId == null || actorId.isBlank()) {
            throw new IllegalArgumentException("Thiếu thông tin truy vấn");
        }
        orderId = orderId.strip();
        actorId = actorId.strip();
    }
}
```

```java
// example/application/OrderDetails.java
package example.application;

import example.domain.Order;

public record OrderDetails(
        String orderId, long totalVnd, Order.Status status) {}
```

```java
// example/application/OrderReader.java
package example.application;

import example.domain.Order;
import java.util.Optional;

@FunctionalInterface
public interface OrderReader {
    Optional<Order> findById(String orderId);
}
```

```java
// example/application/GetOrderDetailsInputPort.java
package example.application;

@FunctionalInterface
public interface GetOrderDetailsInputPort {
    OrderDetails execute(GetOrderDetailsQuery query);
}
```

```java
// example/application/OrderUnavailable.java
package example.application;

public final class OrderUnavailable extends RuntimeException {
    public OrderUnavailable() {
        super("Không thể truy cập đơn hàng");
    }
}
```

```java
// example/application/GetOrderDetailsInteractor.java
package example.application;

import example.domain.Order;
import java.util.Objects;

public final class GetOrderDetailsInteractor
        implements GetOrderDetailsInputPort {

    private final OrderReader orders;

    public GetOrderDetailsInteractor(OrderReader orders) {
        this.orders = Objects.requireNonNull(orders, "orders");
    }

    @Override
    public OrderDetails execute(GetOrderDetailsQuery query) {
        Objects.requireNonNull(query, "query");
        Order order = orders.findById(query.orderId())
                .filter(found -> found.belongsTo(query.actorId()))
                .orElseThrow(OrderUnavailable::new);

        return new OrderDetails(
                order.id(), order.totalVnd(), order.status());
    }
}
```

Use case nhận `actorId` từ application query và tự kiểm tra quyền truy cập. Adapter phải lấy actor ID từ **nguồn xác thực đáng tin cậy** rồi chuyển đổi thành định danh mà application hiểu. Không cho client tự gửi `actorId` trong JSON hoặc GraphQL arguments để tự nhận mình là chủ đơn.

`OrderReader` là output port do application sở hữu; adapter persistence hiện thực nó. Nếu database lỗi, adapter phải báo lỗi hạ tầng riêng, không biến lỗi kết nối thành `Optional.empty()` vì “không tìm thấy” và “không đọc được” là hai tình huống khác nhau.

## 5. REST adapter: route và HTTP contract ở bên ngoài

REST controller nhận path và principal, tạo query, gọi input port và chuyển kết quả sang DTO HTTP.

```java
// example/adapter/rest/OrderRestResponse.java
package example.adapter.rest;

public record OrderRestResponse(
        String id, long totalVnd, String status) {}
```

```java
// example/adapter/rest/OrderRestController.java
package example.adapter.rest;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.adapter.security.ActorIdMapper;
import java.security.Principal;
import java.util.Objects;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/orders")
public final class OrderRestController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final ActorIdMapper actorIds;

    public OrderRestController(
            GetOrderDetailsInputPort getOrderDetails,
            ActorIdMapper actorIds) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorIds = Objects.requireNonNull(actorIds);
    }

    @GetMapping("/{id}")
    public OrderRestResponse get(
            @PathVariable("id") String id,
            Principal principal) {
        String actorId = actorIds.fromPrincipal(principal);
        OrderDetails result = getOrderDetails.execute(
                new GetOrderDetailsQuery(id, actorId));
        return new OrderRestResponse(
                result.orderId(),
                result.totalVnd(),
                result.status().name());
    }
}
```

`ActorIdMapper` là thành phần của security/web adapter, chuyển principal đã xác thực sang ID nội bộ:

```java
// example/adapter/security/ActorIdMapper.java
package example.adapter.security;

import java.security.Principal;

public interface ActorIdMapper {
    String fromPrincipal(Principal principal);
}
```

Ví dụ chỉ khai báo hợp đồng mapper. Implementation thật cần dựa trên identity provider và cách ứng dụng ánh xạ subject/username sang customer ID. Không giả định `Principal.getName()` luôn chính là mã khách hàng.

REST có thể ánh xạ lỗi ứng dụng thành HTTP:

```java
// example/adapter/rest/OrderRestErrors.java
package example.adapter.rest;

import example.application.OrderUnavailable;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestControllerAdvice
public final class OrderRestErrors {
    public record ErrorBody(String code) {}

    @ExceptionHandler(OrderUnavailable.class)
    public ResponseEntity<ErrorBody> unavailable() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .body(new ErrorBody("ORDER_NOT_FOUND"));
    }
}
```

HTTP 404 là lựa chọn contract của ví dụ nhằm che giấu việc đơn có tồn tại nhưng không thuộc người dùng. API khác có thể chọn 403; điều quan trọng là chính sách được quyết định có chủ đích và thống nhất. Lỗi validation, authentication, rate limit và lỗi hạ tầng cần mapping riêng; không trả stack trace/SQL ra client.

## 6. GraphQL adapter: resolver gọi cùng input port

GraphQL resolver không phải một use case. Nó là adapter chuyển field/arguments/context của GraphQL thành lời gọi application.

Schema minh họa:

```graphql
type Query {
  order(id: ID!): OrderView
}

type OrderView {
  id: ID!
  totalVnd: String!
  status: String!
}
```

Schema dùng `String` cho tiền để tránh giới hạn signed 32-bit của GraphQL `Int`. Hợp đồng production có thể dùng custom scalar hoặc quy ước số nguyên/decimal được tài liệu hóa rõ.

```java
// example/adapter/graphql/OrderGraphQlView.java
package example.adapter.graphql;

public record OrderGraphQlView(
        String id, String totalVnd, String status) {}
```

```java
// example/adapter/graphql/OrderGraphQlController.java
package example.adapter.graphql;

import example.adapter.security.ActorIdMapper;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import java.security.Principal;
import java.util.Objects;
import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.stereotype.Controller;

@Controller
public final class OrderGraphQlController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final ActorIdMapper actorIds;

    public OrderGraphQlController(
            GetOrderDetailsInputPort getOrderDetails,
            ActorIdMapper actorIds) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorIds = Objects.requireNonNull(actorIds);
    }

    @QueryMapping
    public OrderGraphQlView order(
            @Argument String id, Principal principal) {
        String actorId = actorIds.fromPrincipal(principal);
        OrderDetails result = getOrderDetails.execute(
                new GetOrderDetailsQuery(id, actorId));
        return new OrderGraphQlView(
                result.orderId(),
                Long.toString(result.totalVnd()),
                result.status().name());
    }
}
```

Code là ví dụ theo Spring for GraphQL; việc cung cấp principal vào resolver phụ thuộc cấu hình security/context của ứng dụng. Có thể dùng `@AuthenticationPrincipal` hoặc lấy context đã xác thực theo integration cụ thể. Không nhận actor ID từ GraphQL argument do client điều khiển.

GraphQL thường biểu diễn lỗi qua trường `errors` trong GraphQL response và có thể trả HTTP 200 dù field có lỗi. Vì vậy, cần cấu hình exception resolver/error handler riêng để ánh xạ `OrderUnavailable` thành mã lỗi phù hợp, không bê nguyên HTTP `ResponseEntity` vào application. Nếu GraphQL query có nhiều field cần cùng dữ liệu, cân nhắc batching/DataLoader ở adapter để tránh N+1; đó là tối ưu truy vấn, không phải lý do đưa GraphQL type vào use case.

## 7. CLI adapter: parse lệnh, gọi use case, trả exit code

CLI là một inbound adapter thực sự. Nó nhận đối số và biến chúng thành query; use case không cần biết cú pháp terminal.

```java
// example/adapter/cli/OrderCli.java
package example.adapter.cli;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.application.OrderUnavailable;
import java.io.PrintStream;
import java.util.Objects;

public final class OrderCli {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final CliActorProvider actorProvider;
    private final PrintStream out;
    private final PrintStream err;

    public OrderCli(
            GetOrderDetailsInputPort getOrderDetails,
            CliActorProvider actorProvider,
            PrintStream out,
            PrintStream err) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.out = Objects.requireNonNull(out);
        this.err = Objects.requireNonNull(err);
    }

    public int run(String[] args) {
        if (args == null || args.length != 2
                || !"show".equals(args[0])
                || args[1].isBlank()) {
            err.println("Cách dùng: orders show <order-id>");
            return 2;
        }
        try {
            String actorId = actorProvider.currentActorId();
            OrderDetails result = getOrderDetails.execute(
                    new GetOrderDetailsQuery(args[1], actorId));
            out.printf("Order: %s%n", result.orderId());
            out.printf("Total VND: %d%n", result.totalVnd());
            out.printf("Status: %s%n", result.status());
            return 0;
        } catch (OrderUnavailable ex) {
            err.println("Không thể truy cập đơn hàng");
            return 4;
        }
    }
}
```

```java
// example/adapter/cli/CliActorProvider.java
package example.adapter.cli;

public interface CliActorProvider {
    String currentActorId();
}
```

`CliActorProvider` phải lấy danh tính từ phiên đăng nhập/credential/service account đã xác thực. Không dùng một đối số `--actor-id` tùy ý làm bằng chứng người dùng có quyền xem đơn. Với CLI admin, cần xác định quyền riêng cho lệnh quản trị thay vì bỏ qua kiểm tra trong application.

Exit code là contract của CLI: `0` thành công, `2` sai cú pháp, `4` không thể truy cập đơn trong ví dụ. REST và GraphQL không cần dùng các mã này; mỗi adapter có thể biểu diễn cùng một kết quả theo giao thức của mình.

## 8. Giao diện desktop hoặc server-rendered UI

Trong ứng dụng JavaFX/Swing hoặc UI server-side, event handler có thể gọi input port trực tiếp:

```java
// example/adapter/ui/OrderScreenController.java
package example.adapter.ui;

import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderUnavailable;
import java.util.Objects;

public final class OrderScreenController {
    private final GetOrderDetailsInputPort getOrderDetails;
    private final UiActorProvider actorProvider;
    private final OrderScreenView view;

    public OrderScreenController(
            GetOrderDetailsInputPort getOrderDetails,
            UiActorProvider actorProvider,
            OrderScreenView view) {
        this.getOrderDetails = Objects.requireNonNull(getOrderDetails);
        this.actorProvider = Objects.requireNonNull(actorProvider);
        this.view = Objects.requireNonNull(view);
    }

    public void onOpenOrder(String orderId) {
        try {
            var result = getOrderDetails.execute(
                    new GetOrderDetailsQuery(
                            orderId, actorProvider.currentActorId()));
            view.showOrder(
                    result.orderId(),
                    result.totalVnd(),
                    result.status().name());
        } catch (OrderUnavailable ex) {
            view.showError("Không thể tải đơn hàng");
        }
    }
}
```

```java
// example/adapter/ui/UiActorProvider.java
package example.adapter.ui;

public interface UiActorProvider {
    String currentActorId();
}
```

```java
// example/adapter/ui/OrderScreenView.java
package example.adapter.ui;

public interface OrderScreenView {
    void showOrder(String orderId, long totalVnd, String status);
    void showError(String message);
}
```

`UiActorProvider` và `OrderScreenView` là abstraction của UI adapter, cần được hiện thực bởi framework cụ thể. Với thao tác bất đồng bộ, handler phải xử lý loading, cancellation, thread affinity của UI toolkit và lỗi theo đúng lifecycle; không chặn UI thread bằng một lời gọi mạng/database dài. Ví dụ chỉ bắt `OrderUnavailable`; lỗi kỹ thuật khác cần được xử lý ở error boundary phù hợp thay vì bị che thành “không tìm thấy”.

Nếu UI là SPA chạy trên browser, frontend gọi REST/GraphQL qua mạng; nó không inject Java input port vào browser. **Server controller/resolver vẫn là inbound adapter của ứng dụng backend.**

## 9. Cấu hình để nhiều adapter cùng dùng một use case

Composition root tạo một implementation của input port rồi truyền vào các adapter cần thiết:

```java
// example/bootstrap/OrderEntryPointsConfiguration.java
package example.bootstrap;

import example.adapter.cli.CliActorProvider;
import example.adapter.cli.OrderCli;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsInteractor;
import example.application.OrderReader;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class OrderEntryPointsConfiguration {
    @Bean
    public GetOrderDetailsInputPort getOrderDetails(OrderReader orders) {
        return new GetOrderDetailsInteractor(orders);
    }

    @Bean
    public OrderCli orderCli(
            GetOrderDetailsInputPort input,
            CliActorProvider actorProvider) {
        return new OrderCli(input, actorProvider, System.out, System.err);
    }
}
```

Configuration trên minh họa bean input port và CLI; REST/GraphQL controller có thể được Spring component scan. `ActorIdMapper`, `CliActorProvider` và `OrderReader` phải được cấu hình theo môi trường. Không cần khởi tạo desktop UI trong process chỉ chạy REST API.

Một use case stateless có thể là singleton nếu dependencies thread-safe và không giữ request state. Mỗi adapter nhận cùng input port; command/query được tạo mới cho mỗi invocation. Composition root quyết định adapter nào được bật trong từng process/profile.

## 10. Giữ ranh giới khi hợp đồng của từng kênh khác nhau

Chia sẻ use case không có nghĩa chia sẻ nguyên một request/response DTO cho mọi kênh.

| Mối quan tâm | Nơi xử lý |
| --- | --- |
| REST path, query string, JSON field, HTTP status | REST adapter |
| GraphQL schema, field/argument, nullability, resolver error | GraphQL adapter |
| CLI flags, stdin, output text, exit code | CLI adapter |
| UI event, loading/error state, view model | UI adapter |
| Quyền xem đơn, chính sách nghiệp vụ, dữ liệu kết quả | Application/domain |
| SQL, ORM, cache, transaction | Output/persistence adapter |

### 10.1. Validation theo hai lớp

- **Transport validation:** kiểm tra cú pháp giao thức, ví dụ REST path không rỗng, JSON đúng kiểu, GraphQL argument có mặt, CLI có đủ đối số.
- **Application/domain validation:** kiểm tra điều kiện của hành động, quyền truy cập và bất biến; không giả định mọi request đều đi qua cùng một controller.

REST có thể từ chối JSON sai kiểu trước khi gọi use case. Nhưng use case vẫn cần bảo vệ điều kiện như order ID hợp lệ và actor được phép xem đơn, vì CLI, GraphQL hoặc message consumer cũng có thể gọi nó.

### 10.2. Authentication và authorization

Authentication xác định **ai đang gọi**; authorization quyết định **người đó được phép làm gì trên tài nguyên nào**.

- Adapter/framework có thể xác thực token, session, certificate hoặc credential CLI.
- Adapter chuyển identity đã xác thực sang application context/actor ID.
- Use case/domain kiểm tra quyền theo tài nguyên và chính sách nghiệp vụ.
- Output adapter không được để lỗi persistence tiết lộ dữ liệu ngoài quyền.

Không tin actor ID do client gửi như một field tự do. Nếu cùng use case được gọi từ background job, service account hoặc admin CLI, hãy biểu diễn actor/context và quyền tương ứng một cách rõ ràng.

### 10.3. Lỗi và semantics theo kênh

| Kết quả application | REST | GraphQL | CLI/UI |
| --- | --- | --- | --- |
| Không thể truy cập đơn | HTTP 404 theo contract ví dụ | GraphQL error code `ORDER_UNAVAILABLE` hoặc field null theo schema | Exit code lỗi/thông báo thân thiện |
| Input sai | HTTP 400 | GraphQL validation/input error | Exit code usage error hoặc field validation |
| Hết quyền thao tác | HTTP 403 hoặc 404 theo chính sách | GraphQL authorization error | Thông báo không đủ quyền |
| Storage unavailable | HTTP 5xx phù hợp | GraphQL error không lộ chi tiết hạ tầng | Exit code hệ thống, thông báo an toàn |
| Thành công | JSON + status | GraphQL data | Output/view state |

Không nên để application trả `ResponseEntity`, GraphQL `DataFetcherResult` hoặc gọi `System.exit`. Application diễn đạt kết quả/lỗi bằng kiểu trung lập; adapter chọn biểu diễn giao thức.

### 10.4. Idempotency, retry và concurrency

Một REST client có thể retry khi timeout; message consumer có thể nhận lại message; CLI có thể chạy lại lệnh. Với **query đọc dữ liệu**, retry thường đơn giản hơn nhưng vẫn cần timeout/rate limit. Với command gây side effect (đặt hàng, thanh toán, hủy đơn), nhiều inbound adapters phải tuân thủ cùng quy tắc idempotency và concurrency.

Đừng giả định hai request đến từ hai giao thức là hai hành động khác nhau. Nếu cùng ý định nghiệp vụ, use case cần xử lý idempotency key, optimistic locking hoặc transaction theo yêu cầu. Adapter có thể trích idempotency key từ HTTP header hoặc message metadata rồi chuyển vào command theo hợp đồng application.

### 10.5. Versioning hợp đồng theo từng kênh

REST có thể cần version path/header; GraphQL thường tiến hóa schema bằng cách thêm field và deprecate field cũ; CLI có thể cần giữ tương thích option/exit code cho script; UI có thể triển khai đồng thời với backend khác phiên bản. **Không cần version hóa input port mỗi khi JSON field đổi tên.** Giữ application contract ổn định nếu ngữ nghĩa use case không đổi, rồi xử lý version/compatibility ở adapter và API contract.

## 11. Kiểm thử: cùng use case, từng adapter được kiểm tra riêng

### 11.1. Unit test use case chỉ cần fake output port

```java
// example/application/GetOrderDetailsInteractorTest.java — JUnit 5
package example.application;

import example.domain.Order;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class GetOrderDetailsInteractorTest {
    @Test
    void returnsDetailsForOwner() {
        OrderReader fake = id -> Optional.of(
                new Order("O-42", "C-7", 250_000L,
                        Order.Status.CONFIRMED));
        var useCase = new GetOrderDetailsInteractor(fake);

        var result = useCase.execute(
                new GetOrderDetailsQuery("O-42", "C-7"));

        assertEquals("O-42", result.orderId());
        assertEquals(250_000L, result.totalVnd());
        assertEquals(Order.Status.CONFIRMED, result.status());
    }

    @Test
    void doesNotRevealMissingVersusNotOwned() {
        OrderReader missing = id -> Optional.empty();
        OrderReader otherOwner = id -> Optional.of(
                new Order("O-42", "C-999", 250_000L,
                        Order.Status.CONFIRMED));

        var missingUseCase = new GetOrderDetailsInteractor(missing);
        var otherUseCase = new GetOrderDetailsInteractor(otherOwner);
        var query = new GetOrderDetailsQuery("O-42", "C-7");

        assertThrows(OrderUnavailable.class,
                () -> missingUseCase.execute(query));
        assertThrows(OrderUnavailable.class,
                () -> otherUseCase.execute(query));
    }
}
```

Unit test này xác nhận chính sách dùng chung một lần. Nó không phụ thuộc REST, GraphQL, CLI hay Spring.

### 11.2. Adapter tests xác nhận mapping riêng

Mỗi adapter cần test các phần thuộc kênh:

- **REST:** path/body/header thành query; principal map đúng actor; result thành JSON; lỗi thành status/body đúng.
- **GraphQL:** field/argument/context thành query; selection set trả đúng field; lỗi có mã/schema đúng.
- **CLI:** cú pháp lệnh, actor provider, output và exit code.
- **UI:** event thành query, loading/error state và view update; test trên UI toolkit nếu cần.

Ví dụ REST adapter test bằng MockMvc có thể kiểm tra mapping mà không cần database:

```java
// example/adapter/rest/OrderRestControllerTest.java — JUnit 5 + MockMvc
package example.adapter.rest;

import example.adapter.security.ActorIdMapper;
import example.application.GetOrderDetailsInputPort;
import example.application.GetOrderDetailsQuery;
import example.application.OrderDetails;
import example.domain.Order;
import java.security.Principal;
import org.junit.jupiter.api.Test;
import org.springframework.test.web.servlet.MockMvc;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class OrderRestControllerTest {
    @Test
    void mapsHttpRequestToApplicationQuery() throws Exception {
        GetOrderDetailsInputPort input = mock(GetOrderDetailsInputPort.class);
        ActorIdMapper actors = principal -> "C-7";
        when(input.execute(new GetOrderDetailsQuery("O-42", "C-7")))
                .thenReturn(new OrderDetails(
                        "O-42", 250_000L, Order.Status.CONFIRMED));
        MockMvc mvc = standaloneSetup(
                new OrderRestController(input, actors)).build();

        mvc.perform(get("/api/orders/O-42")
                .principal((Principal) () -> "subject-C7"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$.id").value("O-42"))
            .andExpect(jsonPath("$.status").value("CONFIRMED"));

        verify(input).execute(new GetOrderDetailsQuery("O-42", "C-7"));
    }
}
```

Test dùng fake mapper và input port mock để xác nhận mapping của REST adapter. Nó không kiểm tra token validation hoặc filter chain; phần đó cần integration test với cấu hình xác thực thật. Để biên dịch test cần Mockito và Spring MVC Test trong test classpath.

### 11.3. Contract/integration test theo từng giao thức

Khi adapter phục vụ consumer độc lập:

- REST contract test bảo vệ status, JSON names, optional fields và version.
- GraphQL schema test bảo vệ field names, nullability, error extensions và query shape.
- CLI test bảo vệ cú pháp, exit codes và output mà script vận hành đang dùng.
- UI test bảo vệ tương tác quan trọng và accessibility semantics.
- Integration test xác nhận adapter kết nối đúng input port và persistence output port.

Một test use case chung **không thay thế** contract test cho từng API. Ngược lại, contract test không thay thế test domain/use case.

## 12. Lỗi thiết kế thường gặp

1. **Mỗi adapter tự triển khai nghiệp vụ:** REST kiểm tra quyền, GraphQL quên kiểm tra, CLI bỏ qua. Đưa chính sách vào use case/domain.
2. **Dùng controller làm service chung:** GraphQL gọi REST controller nội bộ hoặc CLI gọi method của web controller. Cả hai nên gọi input port trực tiếp.
3. **Application import giao thức:** input port nhận `HttpServletRequest`, GraphQL `DataFetchingEnvironment` hoặc CLI `String[]`. Chuyển thành command/query trung lập.
4. **Một DTO cho tất cả kênh:** response REST, GraphQL và UI có nhu cầu khác. Giữ application response trung lập; từng adapter tạo DTO/view model riêng.
5. **Tin identity từ request body:** actor ID phải đến từ security context/credential đáng tin, rồi use case kiểm tra quyền trên tài nguyên.
6. **Tạo input port tổng quát:** `execute(Map)` làm mất ngữ nghĩa. Đặt tên port theo hành động và dùng kiểu có cấu trúc.
7. **Bật mọi adapter trong mọi process:** CLI không cần khởi động GraphQL server; desktop process không cần message consumer nếu không dùng. Composition root chỉ lắp entry points cần thiết.
8. **Gộp khác biệt lỗi thành một chuỗi:** REST status, GraphQL error và CLI exit code có contract riêng; map từ lỗi application một cách nhất quán.

## 13. Quy trình thêm một inbound adapter mới

1. Xác định adapter mới phục vụ **cùng use case hay một hành động khác**.
2. Nếu cùng hành động, tái sử dụng input port và command/query hiện có; nếu ngữ nghĩa khác, định nghĩa input port/use case riêng.
3. Xác định cách xác thực, ánh xạ actor và transport validation.
4. Tạo adapter-specific request/response/view model; không để kiểu framework đi vào application.
5. Gọi input port qua constructor injection; không tự tạo interactor hoặc gọi adapter khác.
6. Mapping lỗi và kết quả theo contract của kênh.
7. Thêm adapter test và contract/integration test; giữ unit test use case độc lập.
8. Đăng ký adapter ở composition root/process cần nó và xác nhận lifecycle/configuration.

## 14. Bài tập tự đánh giá

**Bài tập A — Cùng port hay use case mới?** REST xem đơn theo ID, GraphQL truy vấn đơn theo ID và CLI hiển thị đơn cùng xem chi tiết. Hãy vẽ ba adapter gọi một input port, chỉ ra dữ liệu riêng của mỗi giao thức.

*Gợi ý:* Cùng ý định xem chi tiết nên có thể dùng chung `GetOrderDetailsInputPort`; mỗi adapter tạo `GetOrderDetailsQuery` từ nguồn identity đáng tin và tạo output riêng.

**Bài tập B — Thêm mutation.** GraphQL cần `cancelOrder(id)` còn REST đã có endpoint hủy đơn.

*Gợi ý:* Nếu cùng chính sách hủy, hai adapter gọi chung `CancelOrderInputPort`; domain/use case kiểm tra trạng thái và quyền. GraphQL resolver không gọi REST controller.

**Bài tập C — Bảo vệ actor identity.** Một request gửi actor ID giả để xem đơn người khác.

*Gợi ý:* Không lấy actor từ body. Xác thực principal/token, map subject sang actor ID nội bộ ở adapter, truyền vào application query; use case kiểm tra ownership.

**Bài tập D — Thiết kế lỗi đa kênh.** Use case ném `OrderUnavailable`; hãy map sang REST, GraphQL và CLI mà không import kiểu của các giao thức vào application.

*Gợi ý:* REST chọn status/body, GraphQL chọn error code/extensions, CLI chọn stderr/exit code. Giữ một lỗi application có ngữ nghĩa trung lập.

**Bài tập E — Kiểm thử.** Liệt kê test nào dùng fake output port, test nào cần MockMvc/GraphQlTester/CLI harness và test nào phải xác thực security thật.

*Gợi ý:* Unit test use case bảo vệ chính sách; adapter test bảo vệ mapping; contract/integration test bảo vệ giao thức; security integration test bảo vệ identity/filter chain.

## 15. Ghi nhớ

**Inbound adapter là cửa vào của một use case.** REST controller, GraphQL resolver, CLI command và UI handler chuyển yêu cầu theo giao thức riêng thành command/query rồi gọi input port của application. Khi cùng ý định nghiệp vụ, nhiều adapter có thể dùng chung một input port mà không gọi lẫn nhau.

Giữ route, schema, CLI syntax, view model, authentication mapping và cách biểu diễn lỗi ở phía adapter. Giữ quyền truy cập tài nguyên và quy tắc nghiệp vụ trong use case/domain; giữ persistence và framework ở output adapters. Với ranh giới này, hệ thống có thể thêm hoặc thay một kênh giao tiếp mà không nhân bản chính sách hay kéo framework vào lõi.
