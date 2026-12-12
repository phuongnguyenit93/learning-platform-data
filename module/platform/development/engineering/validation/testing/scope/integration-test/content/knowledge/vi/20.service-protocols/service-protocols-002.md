# Schema GraphQL và ánh xạ resolver đến dependency

## Mục tiêu học tập

GraphQL cho phép client chọn chính xác field cần lấy, nhưng một schema hợp lệ chưa đủ chứng minh resolver trả dữ liệu đúng, gọi đúng dependency và tôn trọng giao dịch. Một query có thể đi qua nhiều resolver, repository, HTTP client và hệ thống khác. Nếu ánh xạ không đúng, một field có thể trả dữ liệu nhầm khách, thực hiện hàng trăm HTTP call (N+1), hoặc làm lỗi từ dependency lan truyền thành `null` ở vị trí client không ngờ tới.

Bài học thuộc chương **Giao thức dịch vụ**, module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Mục tiêu là kiểm thử tích hợp tương tác thực giữa API, service, database, messaging và phụ thuộc ngoài bằng JUnit 5, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để test ổn định trong CI.

Học xong, bạn có thể:

- Đọc và thiết kế GraphQL Schema Definition Language (SDL): `type`, `Query`, `Mutation`, `input`, `enum`, `ID`, list và nullability.
- Ánh xạ root resolver, field resolver với `@QueryMapping`, `@MutationMapping`, `@SchemaMapping` và `@BatchMapping` trong Spring GraphQL.
- Xác định resolver nào đọc PostgreSQL, resolver nào gọi HTTP service và ranh giới trách nhiệm giữa chúng.
- Kiểm thử `data`, `errors`, `path`, `extensions`, null propagation, input coercion và lỗi dependency.
- Nhận biết lỗi N+1, cách sử dụng batching/DataLoader, request-scoped cache, timeout và security context.
- Kiểm tra mutation đã commit dữ liệu đúng hay chưa, kể cả khi field resolver của response gặp lỗi.

## 1. GraphQL contract khác REST contract thế nào?

Một HTTP REST endpoint như `GET /api/orders/101` thường có response shape do server quyết định. GraphQL thường dùng một endpoint, ví dụ `POST /graphql`, còn client gửi query document mô tả field cần trả.

~~~graphql
query OrderDetails($id: ID!) {
  order(id: $id) {
    id
    status
    customer {
      id
      displayName
    }
  }
}
~~~

HTTP request envelope:

~~~http
POST /graphql HTTP/1.1
Content-Type: application/json
Accept: application/graphql-response+json, application/json

{
  "query": "query OrderDetails($id: ID!) { order(id: $id) { id status customer { id displayName } } }",
  "variables": {"id": "101"},
  "operationName": "OrderDetails"
}
~~~

Kết quả giả định:

~~~json
{
  "data": {
    "order": {
      "id": "101",
      "status": "CREATED",
      "customer": {
        "id": "C-01",
        "displayName": "Nguyễn An"
      }
    }
  }
}
~~~

| Thuộc tính | REST điển hình | GraphQL |
| --- | --- | --- |
| Endpoint | Nhiều đường dẫn resource | Thường một endpoint HTTP cho operations |
| Dữ liệu trả về | Shape do endpoint quy định | Selection set của client giới hạn các field trong schema |
| Thực thi | Controller → service | Root resolver → các nested field resolver khi được chọn |
| Xử lý lỗi | Thường thể hiện qua HTTP status | GraphQL response có thể chứa cả `data` và `errors` |
| Chi phí | Thấy rõ số resource requests | Một query có thể gây N+1 SQL/HTTP hoặc nested expensive fetch |
| Kiểm thử hợp đồng | HTTP status/body/header | SDL, validation/coercion, data/errors/path/nullability và HTTP transport |

GraphQL vẫn dựa vào HTTP, phân quyền, transaction và dependency. SDL mô tả các trường client **được phép hỏi**, không tự đảm bảo dữ liệu đúng hay resolver thực sự gọi đúng service.

## 2. Bối cảnh xuyên suốt: đơn hàng và Customer Directory

Xây dựng GraphQL API cho đơn hàng:

- `order(id: ID!): Order` — truy vấn một đơn, nullable nếu ID không tồn tại.
- `orders: [Order!]!` — danh sách đơn hàng.
- `ordersByCustomer(customerId: ID!): [Order!]!` — danh sách theo khách.
- `createOrder(input: CreateOrderInput!): Order!` — mutation tạo đơn.
- `Order.customer: Customer!` — đọc thông tin khách từ một **HTTP dependency**.

Dữ liệu đơn hàng được lưu ở PostgreSQL; thông tin khách thuộc một dịch vụ khác. Một resolver phải chịu trách nhiệm tìm order trong DB, resolver khác cần batch HTTP lookup để tránh N+1.

~~~mermaid
flowchart LR
    A["Client query/mutation"] --> B["Spring GraphQL /graphql"]
    B --> C["@QueryMapping / @MutationMapping"]
    C --> D["OrderService"]
    D --> E["OrderRepository"]
    E --> F["PostgreSQL Testcontainer"]
    B --> G["@BatchMapping Order.customer"]
    G --> H["CustomerDirectoryClient"]
    H --> I["Customer HTTP service / WireMock"]
    B --> J["GraphQL data + errors"]
~~~

Mỗi thành phần có nguồn sự thật riêng:

| Field/nghiệp vụ | Nguồn dữ liệu | Tầng thực thi |
| --- | --- | --- |
| `Order.id`, `sku`, `quantity`, `status` | DB nội bộ | Order service/repository |
| `Order.customerId` (field Java không public) | DB nội bộ | Dùng để liên kết logical ID |
| `Order.customer` | Customer Directory bên ngoài | Nested resolver / batch HTTP client |
| `createOrder` | Order service có transaction | Root mutation resolver |
| `OrderCreated` event (nếu có) | Outbox/broker | Transaction/outbox publisher riêng |

**Không** tự tạo FK database tới bảng của dịch vụ ngoài. Thông thường chỉ có ID logic; tính tồn tại/ủy quyền của customer phải được quyết định theo contract và được kiểm thử.

## 3. GraphQL SDL: kiểu, input, nullability và enum

Schema minh họa, thường ở `src/main/resources/graphql/schema.graphqls` trong Spring for GraphQL:

~~~graphql
schema {
  query: Query
  mutation: Mutation
}

type Query {
  order(id: ID!): Order
  orders: [Order!]!
  ordersByCustomer(customerId: ID!): [Order!]!
}

type Mutation {
  createOrder(input: CreateOrderInput!): Order!
}

input CreateOrderInput {
  customerId: ID!
  sku: String!
  quantity: Int!
}

type Order {
  id: ID!
  sku: String!
  quantity: Int!
  status: OrderStatus!
  customer: Customer!
}

enum OrderStatus {
  CREATED
  CONFIRMED
  CANCELLED
}

type Customer {
  id: ID!
  displayName: String!
}
~~~

Ý nghĩa:

| SDL | Điều kiện hợp lệ | Điều phải kiểm |
| --- | --- | --- |
| `ID!` | Phải cung cấp ID khác null | Không tự đảm bảo UUID/Long hợp lệ hoặc resource có tồn tại |
| `String!` | Không được null | Chuỗi rỗng vẫn cần validation nghiệp vụ |
| `Int!` | Kiểu số nguyên GraphQL theo spec | `quantity=-1` vẫn hợp lệ về kiểu; service cần từ chối |
| `Order` | Có thể có object hoặc null | `order` không có dữ liệu có thể trả `null` không có error theo contract |
| `[Order!]!` | List không null, item không null | List rỗng là `[]`; failure item có thể null-propagate |
| `Customer!` | Field phải resolve object hợp lệ | Dependency lỗi không được lặng lẽ trả `null` mà không có hệ quả |
| `input` | Dùng làm đầu vào | Không thay bằng output object type |
| `enum` | Giá trị nằm trong tập công bố | String lạ bị validation/coercion từ chối |

### Nullability list

| Kiểu | List có thể null? | Item có thể null? |
| --- | --- | --- |
| `[Order]` | Có | Có |
| `[Order!]` | Có | Không |
| `[Order]!` | Không | Có |
| `[Order!]!` | Không | Không |

Non-null là một **cam kết mạnh**. Nếu customer service không sẵn sàng, field `Customer!` không thể được resolve, lỗi có thể lan truyền qua Order và list. Đừng thêm `!` chỉ vì muốn response “đẹp”.

### Missing, explicit null và default

- Đối với argument bắt buộc `ID!`, bỏ qua hoặc gửi `null` sẽ bị GraphQL input validation/coercion từ chối.
- Đối với argument nullable, thiếu và explicit null có thể mang nghĩa nghiệp vụ khác nhau nếu service cần phân biệt; phải giữ thông tin hiện diện tại boundary.
- GraphQL SDL cho phép định nghĩa default cho input argument/field; default được áp dụng theo luật coercion, không có nghĩa database hay mapper tự có cùng default.
- Field output không tồn tại trong SDL không thể được hỏi; property Java ngoài SDL không tự công khai.

## 4. GraphQL operation đi qua những resolver nào?

Trong Spring GraphQL, annotated controllers thường dùng:

- `@QueryMapping` cho field gốc trong `Query`.
- `@MutationMapping` cho field gốc trong `Mutation`.
- `@SchemaMapping(typeName="Order", field="customer")` cho một field lồng nhau.
- `@BatchMapping(typeName="Order", field="customer")` để resolve nhiều parent cùng lúc.
- `@Argument` cho input argument.
- `@GraphQlExceptionHandler` cho exception phát sinh trong data fetching.

~~~mermaid
sequenceDiagram
    participant C as GraphQL client
    participant G as GraphQL runtime
    participant Q as Query resolver
    participant D as PostgreSQL
    participant B as Batch field resolver
    participant H as Customer HTTP service
    C->>G: query { orders { id customer { displayName } } }
    G->>Q: orders()
    Q->>D: SELECT orders
    D-->>Q: Danh sách order
    Q-->>G: List OrderView
    G->>B: customer(List<OrderView>)
    B->>H: GET /v1/customers?ids=...
    H-->>B: Customer array
    B-->>G: Map OrderView -> CustomerView
    G-->>C: data.orders[*].customer
~~~

Một selection chỉ hỏi `orders { id status }` **không được tự động gọi Customer Directory**. Root resolver chỉ tìm order; field `customer` được resolve khi client chọn nó. Một test kiểm số outbound HTTP calls sẽ phát hiện dữ liệu ngoài bị eager-fetch không cần thiết.

## 5. Entity, repository và SQL schema để kiểm thật

Java 17 + Jakarta Persistence + Spring Data JPA:

~~~java
import jakarta.persistence.*;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;

enum OrderStatus {
    CREATED, CONFIRMED, CANCELLED
}

@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "customer_id", nullable = false, length = 64)
    private String customerId;

    @Column(name = "sku", nullable = false, length = 80)
    private String sku;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private OrderStatus status;

    protected OrderEntity() {}

    OrderEntity(String customerId, String sku,
                int quantity, OrderStatus status) {
        this.customerId = customerId;
        this.sku = sku;
        this.quantity = quantity;
        this.status = status;
    }

    Long getId() { return id; }
    String getCustomerId() { return customerId; }
    String getSku() { return sku; }
    int getQuantity() { return quantity; }
    OrderStatus getStatus() { return status; }
}

interface OrderRepository extends JpaRepository<OrderEntity, Long> {
    List<OrderEntity> findByCustomerIdOrderByIdAsc(
            String customerId);
}
~~~

PostgreSQL migration tương ứng:

~~~sql
CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    customer_id VARCHAR(64) NOT NULL,
    sku VARCHAR(80) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('CREATED', 'CONFIRMED', 'CANCELLED'))
);

CREATE INDEX idx_orders_customer_id ON orders(customer_id);
~~~

Với migration-first, bật Hibernate `ddl-auto=validate` để kiểm schema thay vì dùng `update` chữa lỗi schema. Khi kiểm đầy đủ transaction và SQL, dùng PostgreSQL Testcontainers tương ứng môi trường production thay vì chỉ mock `OrderRepository`.

## 6. View model GraphQL không nên là JPA entity

Một query object thường không cần toàn bộ entity. Tách DTO giảm nguy cơ:

- Lộ field nhạy cảm vô tình qua serialization/mapping.
- Truy cập lazy association ngoài transaction.
- Gọi HTTP dependency trong getter.
- Vòng tham chiếu entity hai chiều hoặc query N+1.
- Trộn logic persistence với transport contract.

~~~java
record OrderView(
        String id,
        String sku,
        int quantity,
        OrderStatus status,
        String customerId
) {}

record CustomerView(String id, String displayName) {}

record CreateOrderInput(
        String customerId,
        String sku,
        Integer quantity
) {}

final class OrderViews {
    private OrderViews() {}

    static OrderView from(OrderEntity entity) {
        return new OrderView(
                entity.getId().toString(),
                entity.getSku(),
                entity.getQuantity(),
                entity.getStatus(),
                entity.getCustomerId());
    }
}
~~~

`customerId` chỉ giúp resolve `Order.customer`; vì schema `Order` không định nghĩa field `customerId`, client không thể query nó. Đây là một chính sách công khai có chủ đích. Không dùng entity lazy trực tiếp chỉ vì GraphQL tự có default data fetcher.

## 7. Query service, mutation service và transaction

Ví dụ service thật qua repository:

~~~java
import java.util.List;
import org.springframework.data.domain.Sort;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

class InvalidOrderInputException extends RuntimeException {}

@Service
class OrderApplicationService {
    private final OrderRepository repository;

    OrderApplicationService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    OrderView order(String rawId) {
        long id;
        try {
            id = Long.parseLong(rawId);
        } catch (NumberFormatException ex) {
            throw new InvalidOrderInputException();
        }

        // Root Query.order nullable, nên không tìm thấy -> null.
        return repository.findById(id)
                .map(OrderViews::from)
                .orElse(null);
    }

    @Transactional(readOnly = true)
    List<OrderView> orders() {
        return repository.findAll(
                    Sort.by(Sort.Direction.ASC, "id"))
                .stream()
                .map(OrderViews::from)
                .toList();
    }

    @Transactional(readOnly = true)
    List<OrderView> ordersByCustomer(String customerId) {
        return repository.findByCustomerIdOrderByIdAsc(customerId)
                .stream()
                .map(OrderViews::from)
                .toList();
    }

    @Transactional
    OrderView create(CreateOrderInput input) {
        if (input == null
                || input.customerId() == null
                || input.customerId().isBlank()
                || input.sku() == null
                || input.sku().isBlank()
                || input.quantity() == null
                || input.quantity() <= 0) {
            throw new InvalidOrderInputException();
        }

        OrderEntity saved = repository.save(
                new OrderEntity(input.customerId(),
                        input.sku(), input.quantity(),
                        OrderStatus.CREATED));

        return OrderViews.from(saved);
    }
}
~~~

**Phạm vi ví dụ:** Mutation chỉ tạo bản ghi order nội bộ để minh họa resolver và transaction; chưa kiểm tồn kho, thanh toán, giữ hàng hoặc xác thực customer tồn tại ngoài service. Với sản phẩm thực, mọi điều kiện đó cần kiến trúc cụ thể, HTTP contract, timeout, idempotency, outbox/compensation và integration test riêng.

Không thực hiện side effect trong `Query` chỉ để đọc field. Query có thể bị retry, gọi với alias hoặc lặp; một field resolver chỉ đọc không nên tự gửi message “đã tạo đơn”.

## 8. Ánh xạ root GraphQL fields bằng Spring annotations

~~~java
import java.util.List;
import org.springframework.graphql.data.method.annotation.Argument;
import org.springframework.graphql.data.method.annotation.MutationMapping;
import org.springframework.graphql.data.method.annotation.QueryMapping;
import org.springframework.stereotype.Controller;

@Controller
class OrderGraphQlController {
    private final OrderApplicationService service;

    OrderGraphQlController(OrderApplicationService service) {
        this.service = service;
    }

    @QueryMapping
    OrderView order(@Argument String id) {
        return service.order(id);
    }

    @QueryMapping
    List<OrderView> orders() {
        return service.orders();
    }

    @QueryMapping
    List<OrderView> ordersByCustomer(@Argument String customerId) {
        return service.ordersByCustomer(customerId);
    }

    @MutationMapping
    OrderView createOrder(@Argument CreateOrderInput input) {
        return service.create(input);
    }
}
~~~

Tên method mặc định khớp field SDL. Có thể ghi rõ `@QueryMapping(name="ordersByCustomer")` khi tên method Java khác schema.

GraphQL input coercion kiểm kiểu cơ bản trước resolver: ví dụ missing `Int!` hoặc chuỗi ở vị trí `Int` không hợp lệ. Nhưng `quantity=-1` vẫn có type `Int` hợp lệ nên phải kiểm ở service/domain.

### Default PropertyDataFetcher

GraphQL Java có thể dùng cơ chế property fetcher để đọc field từ object Java nếu không đăng ký resolver tùy biến. Vì vậy, schema có field `customer` nhưng thiếu resolver riêng có thể không gây lỗi startup; lỗi chỉ xuất hiện khi client thực sự select field đó. Integration test phải hỏi từng field cần dependency, không chỉ assert ApplicationContext load thành công.

## 9. Contract HTTP của Customer Directory

Giả sử dependency hỗ trợ batch:

~~~http
GET /v1/customers?ids=C-01,C-02 HTTP/1.1
Accept: application/json
~~~

Response:

~~~json
[
  {"id":"C-01","displayName":"Nguyễn An"},
  {"id":"C-02","displayName":"Trần Bình"}
]
~~~

Quy định:

- Gửi danh sách ID duy nhất, thứ tự ổn định để thuận lợi test/debug.
- Response có từng ID hợp lệ; không chấp nhận ID lạ hoặc trùng.
- Với ID không tồn tại, policy cần xác định: trả thiếu ID, trả 404 theo lô hay trả lỗi per-ID.
- Timeout/HTTP 503 từ dependency không được chuyển thành Customer giả hợp lệ.
- Không sao chép body/credential/error trace upstream vào GraphQL error công khai.

Cấu hình `RestClient` với timeout hữu hạn, base URL có thể override trong test:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Configuration
class CustomerDirectoryConfiguration {
    @Bean("customerDirectoryRestClient")
    RestClient directoryRestClient(Environment env) {
        var factory = new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1_000);
        factory.setReadTimeout(1_500);

        return RestClient.builder()
                .baseUrl(env.getRequiredProperty(
                        "app.customer-directory.base-url"))
                .requestFactory(factory)
                .build();
    }
}
~~~

~~~yaml
app:
  customer-directory:
    base-url: https://customer-directory.example
~~~

Trong integration test, thay property trên bằng WireMock chạy cổng local động, không gọi hostname production.

## 10. HTTP adapter có batching

~~~java
import java.util.*;
import java.util.stream.Collectors;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

class CustomerDirectoryUnavailable extends RuntimeException {
    CustomerDirectoryUnavailable() {}
    CustomerDirectoryUnavailable(Throwable cause) {
        super(cause);
    }
}

@Component
class CustomerDirectoryClient {
    private final RestClient http;

    CustomerDirectoryClient(
            @Qualifier("customerDirectoryRestClient") RestClient http) {
        this.http = http;
    }

    Map<String, CustomerView> fetchBatch(Set<String> ids) {
        if (ids.isEmpty()) {
            return Map.of();
        }

        String sortedIds = ids.stream()
                .sorted()
                .collect(Collectors.joining(","));

        try {
            CustomerView[] response = http.get()
                    .uri(uri -> uri.path("/v1/customers")
                            .queryParam("ids", sortedIds)
                            .build())
                    .retrieve()
                    .body(CustomerView[].class);

            if (response == null) {
                throw new CustomerDirectoryUnavailable();
            }

            Map<String, CustomerView> byId = new HashMap<>();
            for (CustomerView item : response) {
                if (item == null
                        || item.id() == null
                        || item.displayName() == null
                        || !ids.contains(item.id())
                        || byId.putIfAbsent(item.id(), item) != null) {
                    throw new CustomerDirectoryUnavailable();
                }
            }
            return byId;

        } catch (RestClientException ex) {
            throw new CustomerDirectoryUnavailable(ex);
        }
    }
}
~~~

Đây là adapter mô tả contract batch cơ bản. Có thể cần giới hạn số ID và độ dài URL, xác thực partner, response size cap, retry/circuit breaker có hạn mức và mã lỗi riêng cho protocol violation. Thời gian chờ/read timeout phụ thuộc request factory, không nên suy ra deadline tổng khi có nhiều retry.

Trong ví dụ, nếu response thiếu một ID, map sẽ thiếu key đó; resolver ở mục 12 trả null cho field và GraphQL áp dụng non-null propagation. Một thiết kế khác có thể coi thiếu ID là protocol violation và ném exception. Hãy chọn policy nhất quán, rồi kiểm cả positive/negative fixture.

## 11. @SchemaMapping: đơn giản nhưng có thể tạo N+1

Cách resolve từng object:

~~~java
@SchemaMapping(typeName = "Order", field = "customer")
CustomerView customer(OrderView order) {
    return directory.fetchBatch(
            Set.of(order.customerId()))
            .get(order.customerId());
}
~~~

Đây chỉ là **phương án để hiểu vấn đề**, không đặt cùng lúc với `@BatchMapping` ở phần sau. Khi client hỏi 100 order và mỗi order select `customer`, cách này có thể tạo 100 HTTP calls — gọi là **N+1** ở service boundary.

| Số lượng Order | Resolver từng order | Batch resolver |
| --- | --- | --- |
| 1 | 1 HTTP call | 1 HTTP call |
| 10 | Có thể 10 calls | 1 hoặc vài calls |
| 100 | Có thể 100 calls | Có thể chia batch theo giới hạn |
| 1.000 | Rủi ro quá tải, timeout | Cần batching + pagination + limit |

Cũng có N+1 SQL nếu `Order.customer` lấy từ JPA association lazy; khi đó có thể sử dụng fetch join/`@EntityGraph` theo nhu cầu. Không giải quyết N+1 HTTP bằng cách eager-fetch mọi dữ liệu dù selection không hỏi customer.

### Cảnh báo về async

GraphQL data fetcher có thể chạy bất đồng bộ; không tự mang transaction/persistence context gắn với một thread sang executor khác. Batch HTTP adapter nên nhận DTO/view cần thiết thay vì entity JPA còn lazy association.

## 12. @BatchMapping và DataLoader

Spring GraphQL cung cấp `@BatchMapping` để giải quyết nhiều parent object một lượt:

~~~java
import java.util.*;
import java.util.stream.Collectors;
import org.springframework.graphql.data.method.annotation.BatchMapping;
import org.springframework.stereotype.Controller;

@Controller
class CustomerFieldResolver {
    private final CustomerDirectoryClient directory;

    CustomerFieldResolver(CustomerDirectoryClient directory) {
        this.directory = directory;
    }

    @BatchMapping(typeName = "Order", field = "customer")
    Map<OrderView, CustomerView> customer(List<OrderView> parents) {
        Set<String> customerIds = parents.stream()
                .map(OrderView::customerId)
                .collect(Collectors.toSet());

        Map<String, CustomerView> fetched =
                directory.fetchBatch(customerIds);

        Map<OrderView, CustomerView> resolved = new HashMap<>();
        for (OrderView order : parents) {
            CustomerView value = fetched.get(order.customerId());
            if (value != null) {
                resolved.put(order, value);
            }
        }
        return resolved;
    }
}
~~~

Những điểm phải hiểu:

1. Input là **danh sách source object** `OrderView`; output map từ từng source tới value được resolve.
2. `OrderView` là Java record với equality ổn định, thuận tiện dùng làm key. Nếu dùng mutable object có `equals/hashCode` thay đổi, map dễ sai.
3. Mỗi batch có thể chứa nhiều order cùng `customerId`; dùng `Set` deduplicate để giảm HTTP calls.
4. Batch runtime có thể gọi nhiều lần theo depth, scheduling, max batch size; không khẳng định “bất cứ query nào cũng đúng 1 HTTP request”.
5. Không lưu một `Map` cache dùng chung trong singleton resolver cho nhiều request/tenant. DataLoader request-scoped giúp tránh rò dữ liệu; nếu cache ngoài request phải có khóa và vòng đời phù hợp.
6. Khi một ID vắng trong dependency response, field sẽ thiếu; nullability SDL quyết định hệ quả.

`@BatchMapping` hỗ trợ một trường hợp batching thường gặp. Với logic tùy biến sâu hơn, Spring GraphQL có `BatchLoaderRegistry` và DataLoader của graphql-java để quản lý loader/caching. Khi tự dùng DataLoader, cần kiểm thứ tự key/value, trường hợp thiếu key, per-key errors, tenant context và vòng đời **theo request**.

### Batch mapping khác join fetch

Nếu tất cả dữ liệu ở cùng DB, thường nên xem `@EntityGraph`/fetch join trước. Nếu field đến từ HTTP service, DataLoader/BatchMapping giúp giảm số outbound request. Cả hai cần test bằng nhiều object và assertion về số SQL/HTTP calls.

## 13. GraphQL null propagation và partial data

Một query có thể thất bại **ở field lồng nhau**, sau khi root order đã được tìm thành công.

Schema:

~~~graphql
type Query {
  order(id: ID!): Order
  orders: [Order!]!
}

type Order {
  id: ID!
  customer: Customer!
}
~~~

Nếu `Order.customer` không resolve được:

- `customer: Customer!` cấm null, nên GraphQL tạo execution error.
- Giá trị null có thể lan từ customer lên Order.
- Root `order: Order` nullable nên `data.order` có thể trở thành null.
- Root `orders: [Order!]!` không cho item null và list null; lỗi ở một item có thể làm cả root `data` null.

Ví dụ một response sau khi error handler chuẩn hóa:

~~~json
{
  "data": {
    "order": null
  },
  "errors": [
    {
      "message": "Không thể lấy thông tin khách hàng",
      "path": ["order", "customer"],
      "extensions": {
        "code": "CUSTOMER_DIRECTORY_UNAVAILABLE",
        "classification": "INTERNAL_ERROR"
      }
    }
  ]
}
~~~

Chi tiết chính xác của `message`/`extensions` tùy error handler và phiên bản thư viện; ở đây là **contract minh họa**.

### HTTP status không đủ để kết luận GraphQL thành công

Lỗi phát sinh trong **execution** thường vẫn có thể xuất hiện ở GraphQL response với HTTP `200 OK`, đi kèm `errors` và một phần `data`. Request không parse được, validation/coercion lỗi hoặc content type không hỗ trợ có thể sử dụng HTTP status khác tùy GraphQL-over-HTTP media type và framework.

Integration test cần assert:

- Có `data` và field được chọn đúng không?
- Có/không có `errors` đúng tình huống?
- `errors[*].path` có chỉ ra field thất bại?
- `extensions.code` có phải mã public được công bố?
- Null propagation có khớp SDL?
- Không đưa thông báo hoặc nội dung nhạy cảm của dependency ra public?

Không viết duy nhất `.andExpect(status().isOk())` rồi coi query đã đúng.

## 14. Ánh xạ exception dependency thành GraphQL error

`RestClient` gọi Customer Directory có thể nhận HTTP 503, invalid JSON, connect timeout hoặc DNS failure. Không trả stack trace/HTTP response thô cho client GraphQL.

~~~java
import graphql.GraphQLError;
import graphql.GraphqlErrorBuilder;
import graphql.schema.DataFetchingEnvironment;
import java.util.Map;

import org.springframework.graphql.execution.ErrorType;
import org.springframework.graphql.data.method.annotation.GraphQlExceptionHandler;
import org.springframework.web.bind.annotation.ControllerAdvice;

@ControllerAdvice
class GraphQlErrorAdvice {

    @GraphQlExceptionHandler
    GraphQLError unavailable(
            CustomerDirectoryUnavailable ex,
            DataFetchingEnvironment env) {

        return GraphqlErrorBuilder.newError(env)
                .errorType(ErrorType.INTERNAL_ERROR)
                .message("Không thể lấy thông tin khách hàng")
                .extensions(Map.of(
                        "code", "CUSTOMER_DIRECTORY_UNAVAILABLE"))
                .build();
    }

    @GraphQlExceptionHandler
    GraphQLError invalidOrderInput(
            InvalidOrderInputException ex,
            DataFetchingEnvironment env) {

        return GraphqlErrorBuilder.newError(env)
                .errorType(ErrorType.BAD_REQUEST)
                .message("Dữ liệu đơn hàng không hợp lệ")
                .extensions(Map.of("code", "INVALID_ORDER_INPUT"))
                .build();
    }
}
~~~

`GraphqlErrorBuilder.newError(env)` gắn thông tin vị trí/path của data fetching environment. Exception nghiệp vụ/HTTP được chuẩn hóa thành error taxonomy công khai; không đưa partner URL, credential hoặc raw exception message ra ngoài.

### Phân loại lỗi

| Tình huống | Nơi phát hiện | Response GraphQL mong đợi |
| --- | --- | --- |
| Thiếu `quantity: Int!` | GraphQL input validation | Request error trước khi gọi resolver |
| `quantity=-3` | Domain validation | `INVALID_ORDER_INPUT`, DB không đổi |
| `order(id="abc")` | Service ID parser | Input error, không lộ `NumberFormatException` |
| Order không tồn tại | Query service | `order:null` theo contract mẫu |
| Customer service 503 | HTTP adapter / field resolver | Dependency error, null propagation |
| Customer response sai ID | Adapter contract check | Dependency/protocol error |
| Database constraint lỗi | Service/repository | GraphQL error ổn định và transaction rollback |
| User không được phép đọc order | Security/service | FORBIDDEN hoặc che tồn tại tài nguyên theo policy |

Khi phụ thuộc ngoài không sẵn sàng, đừng nuốt lỗi rồi trả một `Customer` giả hoặc list rỗng khiến client hiểu sai rằng không có dữ liệu.

## 15. Chọn mức kiểm thử Spring GraphQL

| Mức | Công cụ | Điều chứng minh |
| --- | --- | --- |
| Unit | JUnit/service/mapper thuần | Logic validation, mapping thuần |
| GraphQL slice | `@GraphQlTest` + `GraphQlTester` + mock dependency | SDL, resolver annotation, argument binding và response shape |
| Full context + Mock HTTP inbound | `@SpringBootTest + @AutoConfigureMockMvc` | GraphQL endpoint, controller, service, repository thật và outbound HTTP thật nếu có WireMock |
| Real inbound HTTP | `@SpringBootTest(RANDOM_PORT)` + HTTP/`HttpGraphQlTester` | Web server socket, security filters, media type và transaction request |
| Full integration | PostgreSQL/broker Testcontainers + test HTTP server | SQL, commit/outbox, dependency failure và messaging |

`@GraphQlTest` rất tiện cho kiểm thử nhanh schema. Tuy nhiên nếu dùng mock repository và mock client thì **không** chứng minh được các dependency thực sự tương tác đúng.

Ví dụ ngắn với `GraphQlTester`:

~~~java
@Test
void readsOrderViaGraphQlTester() {
    graphQlTester.document("""
        query($id: ID!) {
          order(id: $id) { id status }
        }
        """)
        .variable("id", "101")
        .execute()
        .path("order.id")
        .entity(String.class)
        .isEqualTo("101");
}
~~~

Snippet giả định test đã inject `GraphQlTester` và seed order ID `101`. Không tự cho rằng bean `GraphQlTester` có mặt trong mọi `@SpringBootTest` nếu chưa cấu hình tester phù hợp.

## 16. Integration test với MockMvc, WireMock và PostgreSQL

Cấu hình một Spring Boot full context, PostgreSQL Testcontainers và WireMock HTTP server cổng động:

~~~java
import static com.github.tomakehurst.wiremock.client.WireMock.*;
import static com.github.tomakehurst.wiremock.core.WireMockConfiguration.options;
import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.github.tomakehurst.wiremock.WireMockServer;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.springframework.http.MediaType;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@SpringBootTest
@AutoConfigureMockMvc
@Testcontainers
class OrderGraphQlIntegrationIT {

    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    private static final WireMockServer customers =
            new WireMockServer(options().dynamicPort());

    static {
        customers.start();
    }

    @DynamicPropertySource
    static void customerUrl(DynamicPropertyRegistry registry) {
        registry.add("app.customer-directory.base-url",
                customers::baseUrl);
    }

    @Autowired MockMvc mvc;
    @Autowired ObjectMapper mapper;
    @Autowired OrderRepository repository;

    private final List<Long> createdIds = new ArrayList<>();

    @BeforeEach
    void resetPartnerStubs() {
        customers.resetAll();
    }

    @AfterEach
    void cleanupRows() {
        for (Long id : createdIds) {
            repository.deleteById(id);
        }
    }

    @AfterAll
    static void stopPartner() {
        customers.stop();
    }

    private long seed(String customerId, String sku) {
        OrderEntity saved = repository.saveAndFlush(
                new OrderEntity(
                        customerId, sku, 1, OrderStatus.CREATED));
        createdIds.add(saved.getId());
        return saved.getId();
    }

    private JsonNode execute(String query, Map<String, ?> variables)
            throws Exception {
        String payload = mapper.writeValueAsString(Map.of(
                "query", query,
                "variables", variables));

        MvcResult result = mvc.perform(post("/graphql")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(payload))
                .andExpect(status().isOk())
                .andReturn();

        return mapper.readTree(
                result.getResponse().getContentAsByteArray());
    }

    // Đặt các test ở mục sau vào class này.
}
~~~

Để chạy, ứng dụng cần Spring for GraphQL, starter web/JPA/test, PostgreSQL driver, migration, Testcontainers JUnit/PostgreSQL, Spring Boot Testcontainers và WireMock. `@ServiceConnection` khả dụng ở Spring Boot 3.1+. Các import/package phù hợp cần được thêm trong project thực tế.

Mục đích của `execute` ở đây là kiểm **successful HTTP transport và execution-time errors** trong các test được minh họa. Đối với GraphQL request lỗi validation/parse có thể trả HTTP 4xx, nên viết helper khác không ép status OK khi kiểm những trường hợp đó.

### Cô lập fixture

- Mỗi test tạo chính những row nó cần, xóa đúng ID sau test.
- Không dùng `deleteAll()` trên database dùng chung; dữ liệu của test khác có thể bị xóa nhầm.
- WireMock stub được reset trước từng test; **không bật parallel cho class dùng chung server với `resetAll()`**, trừ khi đã tách namespace/server.
- Nếu ApplicationContext được cache giữa nhiều test class, bảo đảm WireMock lifecycle không kết thúc khi context vẫn còn sử dụng HTTP client đã được tạo.
- Test transaction rollback mặc định **không tự rollback** request xử lý ở server thread khác; cleanup phải dựa vào transaction boundary thật.

## 17. Test field selection và batching

### 17.1. Không chọn customer thì không được gọi HTTP dependency

~~~java
@Test
void selectingOnlyScalarsDoesNotCallCustomerService()
        throws Exception {
    long id = seed("C-01", "SKU-A");

    JsonNode result = execute("""
        query($id: ID!) {
          order(id: $id) {
            id
            sku
            status
          }
        }
        """, Map.of("id", String.valueOf(id)));

    assertThat(result.has("errors")).isFalse();
    assertThat(result.at("/data/order/id").asText())
            .isEqualTo(String.valueOf(id));
    assertThat(result.at("/data/order/status").asText())
            .isEqualTo("CREATED");

    customers.verify(0,
            getRequestedFor(urlPathEqualTo("/v1/customers")));
}
~~~

Test này phát hiện root resolver eager-load profile hoặc DTO mapper thực hiện HTTP I/O trái với selection set.

### 17.2. Hai customer được lấy bằng một HTTP batch

~~~java
@Test
void nestedCustomerUsesOneBatchRequest() throws Exception {
    seed("C-01", "SKU-A");
    seed("C-02", "SKU-B");

    customers.stubFor(get(urlPathEqualTo("/v1/customers"))
        .withQueryParam("ids", equalTo("C-01,C-02"))
        .willReturn(okJson("""
            [
              {"id":"C-01","displayName":"An"},
              {"id":"C-02","displayName":"Bình"}
            ]
            """)));

    JsonNode result = execute("""
        query {
          orders {
            sku
            customer {
              id
              displayName
            }
          }
        }
        """, Map.of());

    assertThat(result.has("errors")).isFalse();
    JsonNode items = result.at("/data/orders");
    assertThat(items.size()).isEqualTo(2);
    assertThat(items.get(0).path("customer")
            .path("displayName").asText()).isEqualTo("An");
    assertThat(items.get(1).path("customer")
            .path("displayName").asText()).isEqualTo("Bình");

    customers.verify(exactly(1),
        getRequestedFor(urlPathEqualTo("/v1/customers")));
}
~~~

Test giả định schema/container test chỉ chứa hai order đang seed (hoặc repository được scope bằng tenant/fixture). Trong database có seed khác, `orders` sẽ trả thêm row, khiến assertion sai. Một production API cần pagination/tenant filtering, không nên mặc định trả toàn bộ order không giới hạn.

**Giá trị của verify call count:** Query trả đúng data nhưng phát 100 HTTP requests vẫn có thể là lỗi hiệu năng và ổn định. Test chọn nhiều parent giúp bắt N+1 mà một fixture chỉ có 1 order không phát hiện.

### 17.3. Bổ sung test key trùng hoặc batch response thiếu

Tạo 2 order cùng `customerId=C-01`; dependency chỉ cần nhận một ID. Khi partner trả ID lạ/duplicate trong array, adapter phải không gán nhầm và ném lỗi đã xác định. Khi partner trả thiếu một ID, GraphQL xử lý thiếu value theo nullability/contract (đừng thay bằng Customer rỗng).

## 18. Test lỗi dependency và non-null propagation

~~~java
@Test
void customerService503CreatesGraphQlError()
        throws Exception {
    seed("C-01", "SKU-A");

    customers.stubFor(get(urlPathEqualTo("/v1/customers"))
        .willReturn(aResponse()
            .withStatus(503)
            .withBody("<html>partner outage</html>")));

    JsonNode response = execute("""
        query {
          orders {
            id
            customer {
              displayName
            }
          }
        }
        """, Map.of());

    assertThat(response.path("errors").isArray()).isTrue();
    assertThat(response.path("errors").size()).isPositive();
    assertThat(response.path("errors").get(0)
            .path("extensions").path("code").asText())
            .isEqualTo("CUSTOMER_DIRECTORY_UNAVAILABLE");

    // orders: [Order!]!, Order.customer: Customer!
    // Lỗi một field non-null có thể null-propagate đến root.
    assertThat(response.path("data").isNull()).isTrue();
    assertThat(response.toString())
            .doesNotContain("partner outage");
}
~~~

GraphQL HTTP response có thể vẫn là `200` trong execution error; test phải đọc `errors`. Nếu đổi schema thành `customer: Customer`, các phần data khác có thể còn được trả; test phải theo **nullability mới**, không giữ assumption cũ.

Cần thêm test timeout với WireMock delay dài hơn read timeout và kiểm lỗi đã chuẩn hóa, không rò exception raw. Với retry/circuit breaker, kiểm số attempts và deadline hữu hạn; không giả định timeout nghĩa là dependency chưa từng xử lý request.

## 19. Test mutation và input coercion

Mutation:

~~~graphql
mutation Create($input: CreateOrderInput!) {
  createOrder(input: $input) {
    id
    sku
    quantity
    status
  }
}
~~~

Variables:

~~~json
{
  "input": {
    "customerId": "C-01",
    "sku": "SKU-A",
    "quantity": 2
  }
}
~~~

Một test negative:

~~~java
@Test
void negativeQuantityDoesNotWriteOrder()
        throws Exception {
    long before = repository.count();

    JsonNode response = execute("""
        mutation($input: CreateOrderInput!) {
          createOrder(input: $input) { id }
        }
        """, Map.of("input", Map.of(
                "customerId", "C-01",
                "sku", "SKU-BAD",
                "quantity", -3)));

    assertThat(response.path("errors").isArray()).isTrue();
    assertThat(response.path("errors").get(0)
            .path("extensions").path("code").asText())
            .isEqualTo("INVALID_ORDER_INPUT");

    assertThat(repository.count()).isEqualTo(before);
}
~~~

Test thành công cần xác minh `data.createOrder.id` rồi đọc lại DB trong transaction/connection phù hợp **sau khi mutation hoàn thành**. Không chỉ assert GraphQL response mà bỏ qua persistence.

| Input | Mức kiểm | Kỳ vọng |
| --- | --- | --- |
| Thiếu `input` | GraphQL variable validation | Error trước resolver |
| `input=null` | Non-null input | Error trước resolver |
| `quantity=null` | `Int!` | Error trước resolver |
| `quantity="2"` | Sai scalar type | Input coercion error |
| `quantity=0` hoặc âm | Domain validation | `INVALID_ORDER_INPUT`, DB không ghi |
| `quantity=2` | Hợp lệ | Row mới, data đúng |
| Unknown field trong input | GraphQL schema | Input error, không gọi service |
| Unknown field trong selection | GraphQL validation | Query error trước fetch |

GraphQL input validation không thay DB constraint hay nghiệp vụ. Với HTTP validation errors, test chính sách transport cụ thể của server thay vì mặc định tất cả status đều 200.

## 20. Transaction, mutation và lỗi xảy ra sau commit

Đây là một trường hợp quan trọng của GraphQL mà test sơ sài dễ bỏ qua.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant G as GraphQL runtime
    participant M as Mutation resolver
    participant D as PostgreSQL
    participant F as Customer field resolver
    participant H as HTTP dependency
    U->>G: mutation { createOrder { id customer { displayName } } }
    G->>M: createOrder()
    M->>D: BEGIN, INSERT, COMMIT
    D-->>M: ID đã lưu
    M-->>G: OrderView
    G->>F: customer(OrderView)
    F->>H: GET customer
    H-->>F: 503
    F-->>G: GraphQL error
    G-->>U: errors, data có thể null
    Note over D: Order có thể đã commit
~~~

**GraphQL execution error không đồng nghĩa rollback mutation.** Khi root service tạo order đã commit rồi nested field resolver lỗi, client có thể nhận `data=null` nhưng database vẫn có order. Điều này khiến retry mutation mù có nguy cơ tạo bản ghi trùng.

Test phải:

1. Gửi mutation có selection `customer` để ép resolver dependency chạy sau root mutation.
2. Cho Customer Directory trả 503.
3. Assert error public và null propagation theo SDL.
4. Query DB/outbox **sau request** để xác minh order đã commit hay rollback theo transaction boundary thật.
5. Nếu contract yêu cầu idempotency, gửi lại cùng request key và chứng minh không tạo hai order.
6. Không dùng `@Transactional` trên method test làm thay đổi ranh giới commit của service một cách ngoài ý muốn.

Khi có event `OrderCreated`, nên ghi outbox cùng DB transaction và publish sau commit; broker không nằm trong JDBC rollback thông thường. Test với PostgreSQL + Kafka/RabbitMQ Testcontainers khi chức năng messaging được yêu cầu.

## 21. Security, tenant và request context

Schema không tự hạn chế ai được truy vấn order:

~~~graphql
query {
  order(id: "102") {
    id
    customer {
      displayName
    }
  }
}
~~~

Phải áp dụng:

- Spring Security ở HTTP boundary để xác thực token/principal.
- Service/repository lọc theo tenant/owner khi truy vấn `order`/`orders`, không chỉ `findById` toàn hệ thống.
- Field resolver `customer` phải tôn trọng cùng principal/tenant và tránh truy vấn profile không được phép.
- DataLoader/request cache không được dùng cache global chỉ dựa vào ID khi ID có thể trùng giữa tenant; không rò dữ liệu qua hai request.
- Với fetcher chạy async, bảo toàn security context có chủ đích theo runtime được sử dụng.
- Nếu policy yêu cầu che việc tài nguyên có tồn tại, trả null/not-found thay vì lộ forbidden; phải test theo contract.

Bộ test bảo mật tối thiểu có hai tenant:

1. Tenant A đọc order A thành công.
2. Tenant A không đọc được order B.
3. Danh sách `orders` không rò row B.
4. Resolver `customer` không gọi HTTP dependency cho ID không được phép.
5. Các alias/nested selection không bypass authorization.

Code service ở bài là **mô hình đơn tenant để minh họa**, không dùng nguyên xi cho hệ thống phân quyền phức tạp. Với MockMvc, giữ filter/security và bổ sung principal/CSRF đúng theo cấu hình thay vì tắt để test pass.

## 22. Query complexity, depth và N+1 trong CI

Một GraphQL operation ngắn có thể yêu cầu nhiều I/O:

~~~graphql
query {
  first: order(id: "1") {
    customer { displayName }
  }
  second: order(id: "2") {
    customer { displayName }
  }
  third: order(id: "3") {
    customer { displayName }
  }
}
~~~

Cần thiết kế giới hạn:

- Phân trang danh sách và giới hạn số bản ghi trả về; ví dụ `orders: [Order!]!` không phân trang chỉ phù hợp demo.
- Giới hạn query depth/complexity hoặc persisted queries theo policy.
- DataLoader max batch size và concurrency; không đặt hàng nghìn ID vào một HTTP URL.
- Timeout, circuit breaker, bounded retries và overall deadline.
- Metrics số SQL statements, outbound HTTP calls, resolver latency, error rate.
- Rate limit/throttling phù hợp, không tự cho phép query nặng chỉ vì HTTP chỉ có một request.

| Test hiệu năng/chống lạm dụng | Bằng chứng |
| --- | --- |
| `orders { id }` | Không có customer HTTP calls |
| `orders { customer { id } }` với 20 order | Batch calls có giới hạn |
| 20 order chung 3 customer | Chỉ request những ID duy nhất theo batch contract |
| Query quá sâu/phức tạp | Từ chối đúng policy, không flood dependency |
| Customer service chậm | Deadline hữu hạn, GraphQL error công khai |
| Hai user khác nhau | Không rò DataLoader/cache state qua request |

Đừng viết assertion quá phụ thuộc scheduling nội bộ của DataLoader; tập trung vào **giới hạn số call**, kết quả đúng và không có per-user data leak.

## 23. Schema evolution và tương thích client

| Thay đổi SDL/resolver | Tác động | Test cần có |
| --- | --- | --- |
| Thêm output field optional | Thường ít ảnh hưởng client cũ | Query hiện tại vẫn chạy, field mới đúng |
| Xóa/đổi tên field | Query cũ không validate | Query fixtures của client cũ |
| Đổi field thành non-null | Có thể làm tăng null propagation | Dependency failure test |
| Đổi `Customer!` thành `Customer` | Type của generated client thay đổi | Partial data test |
| Thêm enum value | Client exhaustive switch có thể vỡ | Consumer compatibility test |
| Thêm input field bắt buộc | Mutation cũ không còn hợp lệ | Input contract tests |
| Đổi kiểu `ID`/scalar | Coercion/serialization khác | Historical client payloads |
| Chuyển resolver từ DB sang HTTP service | Semantics, latency, auth, lỗi thay đổi | Integrated HTTP + DB tests |
| Thay batch behavior | N+1 hoặc mapping ID sai | Multi-parent call count và negative fixtures |
| Đổi authorization | Client thấy data/errors khác | Tenant/principal tests |

Có thể đánh dấu field cũ bằng `@deprecated`:

~~~graphql
type Customer {
  id: ID!
  displayName: String!
  legacyName: String @deprecated(reason: "Use displayName")
}
~~~

Nhưng deprecation chỉ là metadata; server vẫn phải hỗ trợ cho đến khi chính sách loại bỏ cho phép. Đừng xóa resolver/field đang được client dùng mà không có compatibility plan và test.

## 24. Ma trận integration test cần ưu tiên

| Tình huống | GraphQL expectation | Dependency / DB |
| --- | --- | --- |
| Root query thành công | `data.order` đúng, không `errors` | JPA đọc row |
| Chỉ select scalar | Không có lỗi, đúng field | 0 outbound customer calls |
| Select nested customer | Customer đúng ID/name | HTTP batch call đúng |
| Nhiều order | Mỗi order đúng customer | Không N+1 HTTP/SQL |
| Customer batch thiếu một ID | Non-null error/null propagation theo policy | Không gán nhầm customer |
| Customer HTTP 503 | Public GraphQL error | Không lộ upstream body |
| Customer timeout | Error có mã công khai | Time budget hữu hạn |
| Order ID không tồn tại | `data.order=null` theo contract | Không ghi DB |
| ID sai định dạng | Input error | Không lộ Java exception |
| Missing required input | GraphQL request error | Không gọi service |
| Quantity âm | Domain error | Không tạo order |
| Mutation hợp lệ | `createOrder` đúng ID/status | Row đã commit |
| Mutation commit, nested resolver lỗi | Có execution error | Kiểm DB/outbox sau commit |
| Tenant A hỏi order B | Null/error theo policy | Không truy cập dữ liệu tenant B |
| Client query cũ | Vẫn hợp lệ nếu đang hỗ trợ | Không vỡ schema/resolver |

Chia test thành nhóm schema/validation, root resolver, nested batching, external failure, mutation transaction và security. Một test khổng lồ khó tìm lỗi và thường phụ thuộc fixture chung.

## 25. Bài thực hành

**Bối cảnh:** GraphQL API đơn hàng lưu PostgreSQL và lấy `Order.customer` qua Customer Directory HTTP.

Thực hiện:

1. Tạo SDL trong mục 3 với `Query`, `Mutation`, `Order`, `Customer`, input và enum.
2. Tạo migration + entity + repository thật, test với PostgreSQL Testcontainers và Hibernate `validate`.
3. Implement query/mutation resolver gọi service, validation dữ liệu và mapper `OrderView`.
4. Viết `@SchemaMapping` đơn cho `customer`, seed nhiều order, đo số HTTP calls để thấy N+1.
5. Thay bằng `@BatchMapping`; kiểm ID trùng, thiếu, sai và batch mapping đúng source.
6. Implement HTTP adapter với timeout hữu hạn, base URL override bằng WireMock dynamic port.
7. Viết `@GraphQlExceptionHandler`; kiểm `data/errors`, `path`, `extensions.code` và không lộ upstream.
8. Viết test selection chỉ hỏi `id/status` phải có **0 HTTP customer calls**.
9. Viết test negative mutation và test commit thực; nếu nested customer resolver lỗi sau khi tạo order, xác minh trạng thái DB đúng.
10. Thêm multi-tenant authorization tests và schema compatibility fixtures khi ứng dụng có các yêu cầu này.

**Tiêu chí đạt:** Các query/mutation khớp schema; resolver gọi đúng dependency đúng số lần; lỗi GraphQL tuân thủ nullability và error contract; dữ liệu DB, transaction và event sau commit đúng kết quả thực tế; fixture độc lập và chạy lại được trong CI.

## 26. Checklist trước khi review

| Câu hỏi | Bằng chứng mong đợi |
| --- | --- |
| SDL có đúng field/argument/type/nullability? | Schema và validation tests |
| Có phân biệt root resolver với nested field resolver? | Query thực và selection set tests |
| Missing field resolver có bị default fetcher che giấu? | Test select từng field cần dependency |
| DTO có tách khỏi entity? | Không vô tình lộ field/lazy association |
| Resolver root có đọc DB thật? | Spring Context + PostgreSQL container |
| Resolver customer có gọi HTTP thật trong test? | WireMock request verification |
| Có tránh N+1? | Multi-parent fixture + bounded outbound call count |
| Batch có xử lý trùng/thiếu/sai ID? | Negative fixtures |
| Null propagation có đúng `!` trong SDL? | Assert `errors`, `path` và `data` |
| Có phân biệt GraphQL errors với HTTP status? | Envelope assertion, không chỉ `200` |
| Input validation có bảo vệ domain? | DB không thay đổi khi input sai |
| Có kiểm security/tenant context? | Hai tenant, principal fixtures |
| Mutation có commit đúng? | Đọc DB sau request, không dựa vào rollback test |
| Có kiểm messaging/outbox khi tồn tại? | Test event sau commit |
| Có giới hạn complexity/batch/time? | Kiểm depth, rate, latency theo policy |
| CI có fixture và cleanup đúng? | Dynamic port, ID riêng, bounded wait |

**Ghi nhớ:** Mỗi field GraphQL vừa là **lời hứa của schema**, vừa là **đường đi tới dependency**. Kiểm thử tích hợp phải chứng minh resolver lấy đúng dữ liệu, bảo toàn phân quyền, kiểm soát số HTTP/SQL calls, biểu diễn lỗi đúng theo GraphQL và xác minh transaction/side effect thực tế thay vì chỉ quan sát một HTTP 200.
