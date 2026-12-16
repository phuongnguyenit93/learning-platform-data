# GraphQL Schema and Mapping Resolvers to Dependencies

## Learning Objectives

GraphQL lets clients request the exact fields they need, yet a valid schema alone does not prove resolvers return accurate data, call the right dependencies, or respect transactions. A single query can traverse multiple resolvers, repositories, HTTP clients, and external systems. If mappings are wrong, a field can return another customer's data, trigger hundreds of HTTP calls (N+1), or cause a dependency failure to propagate `null` into places the client never expected.

This lesson belongs to the **Service Protocols** chapter of module **VALIDATION_TESTING_SCOPE_INTEGRATION_TEST**. Its goal is integration testing of real interactions across APIs, services, databases, messaging, and external dependencies using JUnit 5, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation so tests run reliably in CI.

After completing this lesson, you will be able to:

- Read and design GraphQL Schema Definition Language (SDL): `type`, `Query`, `Mutation`, `input`, `enum`, `ID`, lists, and nullability.
- Map root resolvers and field resolvers using `@QueryMapping`, `@MutationMapping`, `@SchemaMapping`, and `@BatchMapping` in Spring GraphQL.
- Identify which resolvers read PostgreSQL, which call HTTP services, and the responsibility boundaries between them.
- Test `data`, `errors`, `path`, `extensions`, null propagation, input coercion, and dependency failures.
- Recognize N+1 problems and apply batching/DataLoader, request-scoped caching, timeouts, and security context propagation.
- Verify whether mutations committed data properly, even when response field resolvers encounter errors.

## 1. How Does a GraphQL Contract Differ from a REST Contract?

An HTTP REST endpoint such as `GET /api/orders/101` typically has a response shape decided by the server. GraphQL usually exposes one endpoint, such as `POST /graphql`, while clients send a query document describing the fields to return.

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

Hypothetical result:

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

| Property | Typical REST | GraphQL |
| --- | --- | --- |
| Endpoint | Multiple resource paths | Usually one HTTP endpoint for operations |
| Returned data | Shape fixed by endpoint | Client selection set restricts fields within schema |
| Execution | Controller → service | Root resolver → nested field resolvers when selected |
| Error handling | Usually expressed via HTTP status | GraphQL response can contain both `data` and `errors` |
| Cost | Visible in resource request count | A single query can trigger N+1 SQL/HTTP or expensive nested fetches |
| Contract testing | HTTP status/body/headers | SDL, validation/coercion, data/errors/path/nullability, and HTTP transport |

GraphQL still relies on HTTP, authorization, transactions, and dependencies. SDL describes the fields clients are **allowed to ask for**; it does not guarantee correct data or that resolvers actually call the right services.

## 2. Running Context: Orders and Customer Directory

Build a GraphQL API for orders:

- `order(id: ID!): Order` — fetch one order, nullable if ID does not exist.
- `orders: [Order!]!` — list of orders.
- `ordersByCustomer(customerId: ID!): [Order!]!` — list by customer.
- `createOrder(input: CreateOrderInput!): Order!` — mutation creating an order.
- `Order.customer: Customer!` — fetches customer details from an **HTTP dependency**.

Order data is stored in PostgreSQL; customer data belongs to another service. One resolver must find orders in the DB, while another resolver must batch HTTP lookups to avoid N+1.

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

Each component has its own source of truth:

| Field/Operation | Data Source | Execution Layer |
| --- | --- | --- |
| `Order.id`, `sku`, `quantity`, `status` | Internal DB | Order service/repository |
| `Order.customerId` (non-public Java field) | Internal DB | Used to link logical ID |
| `Order.customer` | External Customer Directory | Nested resolver / batch HTTP client |
| `createOrder` | Transactional Order service | Root mutation resolver |
| `OrderCreated` event (if any) | Outbox/broker | Separate transaction/outbox publisher |

**Never** create a database FK pointing to an external service's table. Typically only a logical ID exists; customer existence/authorization must be decided by contract and tested.

## 3. GraphQL SDL: Types, Inputs, Nullability, and Enums

Illustrative schema, typically placed at `src/main/resources/graphql/schema.graphqls` in Spring for GraphQL:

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

Meaning:

| SDL | Validity Condition | What Must Be Checked |
| --- | --- | --- |
| `ID!` | Non-null ID must be supplied | Does not ensure valid UUID/Long or existing resource |
| `String!` | Cannot be null | Empty strings still need business validation |
| `Int!` | GraphQL integer type per spec | `quantity=-1` is type-valid; service must reject it |
| `Order` | May be an object or null | Missing `order` may return `null` without error per contract |
| `[Order!]!` | Non-null list, non-null items | Empty list is `[]`; item failure can null-propagate |
| `Customer!` | Field must resolve a valid object | Dependency failure must not silently return `null` without consequence |
| `input` | Used for inputs | Cannot be substituted with an output object type |
| `enum` | Value within published set | Unknown strings are rejected by validation/coercion |

### List Nullability

| Type | Can List Be Null? | Can Items Be Null? |
| --- | --- | --- |
| `[Order]` | Yes | Yes |
| `[Order!]` | Yes | No |
| `[Order]!` | No | Yes |
| `[Order!]!` | No | No |

Non-null is a **strong commitment**. If the customer service is unavailable, `Customer!` cannot resolve, and the error can propagate through Order and the list. Do not add `!` merely to make responses look "cleaner".

### Missing, Explicit Null, and Defaults

- For a required `ID!` argument, omitting it or sending `null` is rejected by GraphQL input validation/coercion.
- For nullable arguments, omitted vs. explicit null may carry different business meanings if the service distinguishes them; presence information must be preserved at the boundary.
- GraphQL SDL allows default values on input arguments/fields; defaults are applied by coercion rules, which does not mean databases or mappers automatically share the same default.
- Output fields absent from SDL cannot be queried; Java properties outside SDL are not exposed automatically.

## 4. Which Resolvers Does a GraphQL Operation Traverse?

In Spring GraphQL, annotated controllers commonly use:

- `@QueryMapping` for root fields on `Query`.
- `@MutationMapping` for root fields on `Mutation`.
- `@SchemaMapping(typeName="Order", field="customer")` for a nested field.
- `@BatchMapping(typeName="Order", field="customer")` to resolve multiple parents at once.
- `@Argument` for input arguments.
- `@GraphQlExceptionHandler` for exceptions thrown during data fetching.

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
    D-->>Q: Order list
    Q-->>G: List OrderView
    G->>B: customer(List<OrderView>)
    B->>H: GET /v1/customers?ids=...
    H-->>B: Customer array
    B-->>G: Map OrderView -> CustomerView
    G-->>C: data.orders[*].customer
~~~

A selection asking only for `orders { id status }` **must not automatically call Customer Directory**. The root resolver only loads orders; the `customer` field resolves only when the client selects it. A test checking outbound HTTP call counts will catch unnecessary eager fetching of external data.

## 5. Entities, Repositories, and SQL Schema for Real Testing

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

Corresponding PostgreSQL migration:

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

With migration-first setups, enable Hibernate `ddl-auto=validate` to verify the schema instead of using `update` to patch schema mistakes. When testing transactions and SQL thoroughly, use PostgreSQL Testcontainers matching production rather than merely mocking `OrderRepository`.

## 6. GraphQL View Models Should Not Be JPA Entities

A query object rarely needs the entire entity. Separating DTOs reduces the risk of:

- Accidentally exposing sensitive fields through serialization/mapping.
- Accessing lazy associations outside a transaction.
- Triggering HTTP dependencies inside getters.
- Bidirectional entity reference cycles or N+1 queries.
- Mixing persistence logic with the transport contract.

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

`customerId` exists only to resolve `Order.customer`; because the `Order` schema does not define a `customerId` field, clients cannot query it. This is an intentional exposure policy. Do not expose lazy entities directly just because GraphQL comes with a default data fetcher.

## 7. Query Service, Mutation Service, and Transactions

Real service example via repository:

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

        // Root Query.order is nullable, so not found -> null.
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

**Example scope:** The mutation only creates an internal order record to illustrate resolvers and transactions; it does not yet check stock, payments, reservations, or external customer existence. In a real product, all such conditions require explicit architecture, HTTP contracts, timeouts, idempotency, outbox/compensation, and dedicated integration tests.

Never perform side effects inside a `Query` simply for reading fields. Queries may be retried, invoked with aliases, or repeated; a read-only field resolver must never emit an "order created" message.

## 8. Mapping Root GraphQL Fields with Spring Annotations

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

Method names match SDL fields by default. You can specify `@QueryMapping(name="ordersByCustomer")` when the Java method name differs from the schema.

GraphQL input coercion checks basic types before reaching the resolver: for example, missing `Int!` or a string in an `Int` position is invalid. However, `quantity=-1` still has a valid `Int` type, so it must be checked in the service/domain.

### Default PropertyDataFetcher

GraphQL Java can use a property fetcher to read fields from Java objects when no custom resolver is registered. Consequently, a schema declaring `customer` without a dedicated resolver may not fail startup; the error only surfaces when a client actually selects that field. Integration tests must query every field requiring a dependency, not merely assert that the ApplicationContext loads.

## 9. Customer Directory HTTP Contract

Suppose the dependency supports batching:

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

Rules:

- Send deduplicated IDs in deterministic order to aid testing and debugging.
- Responses contain each valid ID; reject unknown or duplicate IDs.
- For non-existent IDs, define the policy: omit missing IDs, return batch 404, or return per-ID errors.
- Timeouts/HTTP 503 from the dependency must never be converted into a fake valid Customer.
- Never copy upstream bodies/credentials/error traces into public GraphQL errors.

Configure `RestClient` with finite timeouts and a base URL that can be overridden in tests:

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

In integration tests, override this property with WireMock running on a dynamic local port instead of calling production hostnames.

## 10. HTTP Adapter with Batching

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

This adapter illustrates a basic batch contract. Production code may also need ID-count and URL-length limits, partner authentication, response size caps, bounded retries/circuit breakers, and a separate error code for protocol violations. Connect/read timeouts apply per request factory attempt, not as a total deadline across multiple retries.

In this example, if the response omits an ID, the map omits that key; the resolver in Section 12 returns null for the field and GraphQL applies non-null propagation. Another design might treat a missing ID as a protocol violation and throw an exception. Choose a consistent policy and test both positive and negative fixtures.

## 11. @SchemaMapping: Simple but Can Cause N+1

Per-object resolution approach:

~~~java
@SchemaMapping(typeName = "Order", field = "customer")
CustomerView customer(OrderView order) {
    return directory.fetchBatch(
            Set.of(order.customerId()))
            .get(order.customerId());
}
~~~

This is only an **approach to understand the problem**—do not register it alongside `@BatchMapping` in the next section. When a client queries 100 orders and selects `customer` on each, this can trigger 100 HTTP calls—known as **N+1** at the service boundary.

| Order Count | Per-Order Resolver | Batch Resolver |
| --- | --- | --- |
| 1 | 1 HTTP call | 1 HTTP call |
| 10 | Possibly 10 calls | 1 or a few calls |
| 100 | Possibly 100 calls | Can chunk batches by limit |
| 1,000 | Risk of overload, timeouts | Needs batching + pagination + limits |

SQL N+1 also occurs if `Order.customer` reads a lazy JPA association; in that case use fetch joins/`@EntityGraph` as appropriate. Do not solve HTTP N+1 by eagerly fetching everything even when the selection set does not request customer.

### Warning About Async Execution

GraphQL data fetchers can execute asynchronously; thread-bound transaction/persistence contexts do not transfer automatically to another executor. Batch HTTP adapters should accept the necessary DTOs/views rather than JPA entities with lazy associations.

## 12. @BatchMapping and DataLoader

Spring GraphQL provides `@BatchMapping` to resolve multiple parent objects in one pass:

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

Points to understand:

1. Input is a **list of source objects** `OrderView`; output maps each source to its resolved value.
2. `OrderView` is a Java record with stable equality, making it safe as a map key. Mutable objects whose `equals/hashCode` change easily break map lookups.
3. A batch may include multiple orders sharing the same `customerId`; deduplicating via `Set` reduces HTTP calls.
4. The batch runtime may invoke the method multiple times depending on depth, scheduling, and max batch size; never claim "any query executes exactly 1 HTTP request".
5. Never store a shared `Map` cache in a singleton resolver across requests or tenants. Request-scoped DataLoaders prevent data leakage; any cross-request cache needs tenant-scoped keys and explicit lifecycle rules.
6. When an ID is missing in the dependency response, the field entry is absent; SDL nullability dictates the outcome.

`@BatchMapping` handles a common batching case. For deeper customization, Spring GraphQL provides `BatchLoaderRegistry` and graphql-java's `DataLoader` to manage loading/caching. When using DataLoader directly, verify key/value ordering, missing keys, per-key errors, tenant context, and **per-request** lifecycle.

### Batch Mapping vs. Join Fetch

If all data resides in the same DB, usually evaluate `@EntityGraph`/fetch joins first. If a field comes from an HTTP service, DataLoader/BatchMapping reduces outbound requests. Both require tests with multiple objects and assertions on SQL/HTTP call counts.

## 13. GraphQL Null Propagation and Partial Data

A query can fail **at a nested field** after the root order was found successfully.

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

If `Order.customer` fails to resolve:

- `customer: Customer!` forbids null, so GraphQL emits an execution error.
- The null value can propagate from customer up to Order.
- Root `order: Order` is nullable, so `data.order` can become null.
- Root `orders: [Order!]!` forbids null items and a null list; a failure on one item can turn the entire root `data` into null.

Example response after normalization by the error handler:

~~~json
{
  "data": {
    "order": null
  },
  "errors": [
    {
      "message": "Unable to retrieve customer information",
      "path": ["order", "customer"],
      "extensions": {
        "code": "CUSTOMER_DIRECTORY_UNAVAILABLE",
        "classification": "INTERNAL_ERROR"
      }
    }
  ]
}
~~~

Exact details of `message`/`extensions` depend on the error handler and library version; this is an **illustrative contract**.

### HTTP Status Is Insufficient to Conclude GraphQL Success

Errors occurring during **execution** can still arrive in a GraphQL response with HTTP `200 OK`, accompanied by `errors` and partial `data`. Unparseable requests, validation/coercion errors, or unsupported content types may use different HTTP statuses depending on the GraphQL-over-HTTP media type and framework.

Integration tests should assert:

- Is `data` present and are the selected fields accurate?
- Are `errors` present/absent as expected for the scenario?
- Does `errors[*].path` identify the failed field?
- Is `extensions.code` a published public code?
- Does null propagation match the SDL?
- Are internal messages or sensitive dependency details withheld from public output?

Never write only `.andExpect(status().isOk())` and assume the query worked.

## 14. Mapping Dependency Exceptions to GraphQL Errors

`RestClient` calling Customer Directory can encounter HTTP 503, invalid JSON, connect timeouts, or DNS failures. Never return raw stack traces or raw HTTP responses to the GraphQL client.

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
                .message("Unable to retrieve customer information")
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
                .message("Invalid order input data")
                .extensions(Map.of("code", "INVALID_ORDER_INPUT"))
                .build();
    }
}
~~~

`GraphqlErrorBuilder.newError(env)` attaches the location/path from the data fetching environment. Business and HTTP exceptions are normalized into a public error taxonomy; partner URLs, credentials, and raw exception messages are kept internal.

### Error Classification

| Situation | Detection Point | Expected GraphQL Response |
| --- | --- | --- |
| Missing `quantity: Int!` | GraphQL input validation | Request error before calling resolver |
| `quantity=-3` | Domain validation | `INVALID_ORDER_INPUT`, DB unchanged |
| `order(id="abc")` | Service ID parser | Input error, no `NumberFormatException` leaked |
| Order does not exist | Query service | `order:null` per sample contract |
| Customer service 503 | HTTP adapter / field resolver | Dependency error, null propagation |
| Customer response invalid ID | Adapter contract check | Dependency/protocol error |
| Database constraint failure | Service/repository | Stable GraphQL error and transaction rollback |
| User not allowed to read order | Security/service | FORBIDDEN or hide resource existence per policy |

When an external dependency is unavailable, never swallow the error and return a fake `Customer` or an empty list that misleads the client into thinking no data exists.

## 15. Choosing the Spring GraphQL Testing Level

| Level | Tools | What It Proves |
| --- | --- | --- |
| Unit | Plain JUnit/service/mapper | Validation logic, pure mapping |
| GraphQL slice | `@GraphQlTest` + `GraphQlTester` + mocked dependencies | SDL, resolver annotations, argument binding, and response shape |
| Full context + Mock inbound HTTP | `@SpringBootTest + @AutoConfigureMockMvc` | GraphQL endpoint, controller, real service/repository, and real outbound HTTP if using WireMock |
| Real inbound HTTP | `@SpringBootTest(RANDOM_PORT)` + HTTP/`HttpGraphQlTester` | Web server socket, security filters, media types, and request transactions |
| Full integration | PostgreSQL/broker Testcontainers + test HTTP server | SQL, commit/outbox, dependency failures, and messaging |

`@GraphQlTest` is convenient for fast schema checks. However, when repositories and clients are mocked, it **does not** prove the real dependencies interact properly.

Short example with `GraphQlTester`:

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

This snippet assumes the test injects `GraphQlTester` and seeded order ID `101`. Do not assume a `GraphQlTester` bean exists in every `@SpringBootTest` unless the appropriate tester is configured.

## 16. Integration Testing with MockMvc, WireMock, and PostgreSQL

Configuring a full Spring Boot context, PostgreSQL Testcontainers, and a WireMock HTTP server on a dynamic port:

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

    // Place tests from the following sections inside this class.
}
~~~

To run, the application needs Spring for GraphQL, web/JPA/test starters, the PostgreSQL driver, migrations, Testcontainers JUnit/PostgreSQL, Spring Boot Testcontainers, and WireMock. `@ServiceConnection` is available in Spring Boot 3.1+. Appropriate package/import declarations must be added in the actual project.

The purpose of `execute` here is to test **successful HTTP transport and execution-time errors** in the illustrated tests. For GraphQL validation/parse request errors that may return HTTP 4xx, write a separate helper that does not require status OK when testing those cases.

### Fixture Isolation

- Each test creates only the rows it needs and deletes those exact IDs afterward.
- Never call `deleteAll()` on a shared database; another test's data could be deleted accidentally.
- WireMock stubs are reset before each test; **do not enable parallel execution for classes sharing a server with `resetAll()`**, unless namespaces/servers are separated.
- If the ApplicationContext is cached across multiple test classes, ensure the WireMock lifecycle does not shut down while the context still uses the configured HTTP client.
- Default test transaction rollback **does not automatically roll back** requests handled on another server thread; cleanup must reflect real transaction boundaries.

## 17. Testing Field Selection and Batching

### 17.1. When Customer Is Not Selected, the HTTP Dependency Must Not Be Called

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

This test catches root resolvers eagerly loading profiles or DTO mappers performing HTTP I/O contrary to the selection set.

### 17.2. Two Customers Fetched in One HTTP Batch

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

This test assumes the test schema/container contains only the two seeded orders (or that the repository is scoped by tenant/fixture). In a database with other seeded rows, `orders` would return additional rows and break the assertion. A production API needs pagination/tenant filtering rather than returning all orders unboundedly by default.

**Value of verifying call counts:** A query returning the right data while issuing 100 HTTP requests is still a performance and stability bug. Selecting multiple parents catches N+1 issues that a single-order fixture would miss.

### 17.3. Adding Tests for Duplicate Keys or Missing Batch Responses

Create 2 orders with the same `customerId=C-01`; the dependency should receive only one ID. When the partner returns an unknown or duplicate ID in the array, the adapter must reject it rather than misassigning it. When the partner omits an ID, GraphQL handles the missing value per nullability/contract (do not substitute an empty Customer).

## 18. Testing Dependency Failures and Non-Null Propagation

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
    // A non-null field failure can null-propagate to the root.
    assertThat(response.path("data").isNull()).isTrue();
    assertThat(response.toString())
            .doesNotContain("partner outage");
}
~~~

The GraphQL HTTP response can still be `200` on an execution error; tests must inspect `errors`. If the schema changes to `customer: Customer`, other parts of `data` can still be returned; tests must match the **new nullability** instead of keeping old assumptions.

Also add timeout tests using a WireMock delay longer than the read timeout and verify normalized errors without leaking raw exceptions. With retries/circuit breakers, verify attempt counts and finite deadlines; never assume a timeout means the dependency never processed the request.

## 19. Testing Mutations and Input Coercion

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

A negative test:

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

A positive test must verify `data.createOrder.id` and then read back the DB on an appropriate transaction/connection **after the mutation completes**. Do not assert only the GraphQL response and skip persistence verification.

| Input | Verification Layer | Expectation |
| --- | --- | --- |
| Missing `input` | GraphQL variable validation | Error before resolver |
| `input=null` | Non-null input | Error before resolver |
| `quantity=null` | `Int!` | Error before resolver |
| `quantity="2"` | Wrong scalar type | Input coercion error |
| `quantity=0` or negative | Domain validation | `INVALID_ORDER_INPUT`, no DB write |
| `quantity=2` | Valid | New row, accurate data |
| Unknown field in input | GraphQL schema | Input error, service not called |
| Unknown field in selection | GraphQL validation | Query error before fetching |

GraphQL input validation does not replace DB constraints or business rules. For HTTP validation errors, test the server's actual transport policy rather than assuming every status is 200.

## 20. Transactions, Mutations, and Errors Occurring After Commit

This is a critical GraphQL scenario that superficial tests easily overlook.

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
    D-->>M: Saved ID
    M-->>G: OrderView
    G->>F: customer(OrderView)
    F->>H: GET customer
    H-->>F: 503
    F-->>G: GraphQL error
    G-->>U: errors, data may be null
    Note over D: Order may already be committed
~~~

**A GraphQL execution error does not mean the mutation rolled back.** When the root service commits the new order and then a nested field resolver fails, the client may receive `data=null` even though the database contains the order. Blindly retrying the mutation risks creating duplicate records.

Tests must:

1. Send a mutation selecting `customer` to force the dependency resolver to run after the root mutation.
2. Have Customer Directory return 503.
3. Assert the public error and null propagation per SDL.
4. Query the DB/outbox **after the request** to verify whether the order committed or rolled back per the real transaction boundary.
5. If the contract requires idempotency, resend the same request key and prove two orders are not created.
6. Do not put `@Transactional` on the test method in a way that unintentionally alters the service's commit boundary.

When emitting an `OrderCreated` event, write an outbox record in the same DB transaction and publish after commit; brokers do not participate in ordinary JDBC rollbacks. Test with PostgreSQL + Kafka/RabbitMQ Testcontainers when messaging is required.

## 21. Security, Tenants, and Request Context

The schema itself does not restrict who may query an order:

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

Enforce:

- Spring Security at the HTTP boundary to authenticate tokens/principals.
- Tenant/owner filtering in services/repositories when querying `order`/`orders`, not bare system-wide `findById`.
- `customer` field resolver must honor the same principal/tenant and avoid fetching unauthorized profiles.
- DataLoader/request caches must never use a global cache keyed only by ID when IDs can collide across tenants, nor leak data between two requests.
- For async fetchers, preserve security context intentionally according to the runtime used.
- If policy requires hiding resource existence, return null/not-found instead of leaking forbidden; test per contract.

Minimum security test suite with two tenants:

1. Tenant A reads order A successfully.
2. Tenant A cannot read order B.
3. The `orders` list never leaks row B.
4. The `customer` resolver does not make HTTP calls for unauthorized IDs.
5. Aliases and nested selections cannot bypass authorization.

The service code in this lesson is a **single-tenant illustrative model**, not a copy-paste template for complex authorization systems. With MockMvc, keep security filters enabled and provide valid principals/CSRF configuration instead of disabling them to pass tests.

## 22. Query Complexity, Depth, and N+1 in CI

A short GraphQL operation can still trigger heavy I/O:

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

Design explicit limits:

- Paginate lists and cap returned record counts; an unpaginated `orders: [Order!]!` is only suitable for demos.
- Enforce query depth/complexity limits or persisted queries per policy.
- Bound DataLoader max batch size and concurrency; never put thousands of IDs in a single HTTP URL.
- Enforce timeouts, circuit breakers, bounded retries, and overall deadlines.
- Emit metrics for SQL statements, outbound HTTP calls, resolver latency, and error rates.
- Apply rate limiting/throttling appropriately; do not allow heavy queries just because HTTP sees one request.

| Performance / Abuse-Prevention Test | Evidence |
| --- | --- |
| `orders { id }` | Zero customer HTTP calls |
| `orders { customer { id } }` with 20 orders | Bounded batch calls |
| 20 orders across 3 customers | Requests only unique IDs per batch contract |
| Overly deep/complex query | Rejected per policy without flooding dependencies |
| Slow customer service | Finite deadline, public GraphQL error |
| Two different users | No DataLoader/cache state leaked across requests |

Avoid assertions overly coupled to DataLoader's internal scheduling; focus on **bounded call counts**, accurate results, and zero per-user data leaks.

## 23. Schema Evolution and Client Compatibility

| SDL / Resolver Change | Impact | Required Test |
| --- | --- | --- |
| Add optional output field | Usually minimal impact on old clients | Existing queries still run, new field accurate |
| Remove/rename field | Old queries fail validation | Old client query fixtures |
| Make field non-null | May increase null propagation | Dependency failure tests |
| Change `Customer!` to `Customer` | Generated client types change | Partial data tests |
| Add enum value | Exhaustive client switches may break | Consumer compatibility tests |
| Add required input field | Old mutations become invalid | Input contract tests |
| Change `ID`/scalar type | Coercion/serialization changes | Historical client payloads |
| Move resolver from DB to HTTP service | Semantics, latency, auth, errors change | Integrated HTTP + DB tests |
| Change batching behavior | N+1 or wrong ID mapping | Multi-parent call counts and negative fixtures |
| Change authorization | Clients observe different data/errors | Tenant/principal tests |

Old fields can be marked `@deprecated`:

~~~graphql
type Customer {
  id: ID!
  displayName: String!
  legacyName: String @deprecated(reason: "Use displayName")
}
~~~

Yet deprecation is only metadata; the server must still support the field until the removal policy permits dropping it. Never remove a resolver or field used by clients without a compatibility plan and tests.

## 24. Priority Integration Test Matrix

| Scenario | GraphQL Expectation | Dependency / DB |
| --- | --- | --- |
| Root query succeeds | `data.order` accurate, no `errors` | JPA reads row |
| Select scalars only | No errors, right fields | 0 outbound customer calls |
| Select nested customer | Customer ID/name accurate | Correct HTTP batch call |
| Multiple orders | Each order gets right customer | No HTTP/SQL N+1 |
| Customer batch misses an ID | Non-null error/null propagation per policy | Never misassigns customer |
| Customer HTTP 503 | Public GraphQL error | Upstream body not leaked |
| Customer timeout | Error with published code | Finite time budget |
| Non-existent Order ID | `data.order=null` per contract | No DB write |
| Malformed ID | Input error | Java exception not leaked |
| Missing required input | GraphQL request error | Service not called |
| Negative quantity | Domain error | Order not created |
| Valid mutation | `createOrder` returns ID/status | Row committed |
| Mutation commits, nested resolver fails | Execution error present | Inspect DB/outbox after commit |
| Tenant A asks for order B | Null/error per policy | Tenant B data untouched |
| Old client query | Remains valid while supported | Schema/resolvers unbroken |

Split tests into groups for schema/validation, root resolvers, nested batching, external failures, mutation transactions, and security. One giant test makes failures hard to diagnose and often depends on shared fixtures.

## 25. Practice Exercise

**Context:** An Order GraphQL API backed by PostgreSQL that fetches `Order.customer` via the Customer Directory HTTP service.

Tasks:

1. Create the SDL from Section 3 with `Query`, `Mutation`, `Order`, `Customer`, input, and enum.
2. Create real migrations, entity, and repository, tested with PostgreSQL Testcontainers and Hibernate `validate`.
3. Implement query/mutation resolvers calling the service, input validation, and `OrderView` mapper.
4. Write a simple `@SchemaMapping` for `customer`, seed multiple orders, and measure HTTP calls to observe N+1.
5. Replace with `@BatchMapping`; test duplicate, missing, and mismatched IDs, plus correct source mapping.
6. Implement the HTTP adapter with finite timeouts and base URL overridden via WireMock dynamic port.
7. Write `@GraphQlExceptionHandler`; verify `data/errors`, `path`, `extensions.code`, and zero upstream leaks.
8. Write a test selecting only `id/status` and assert **0 HTTP customer calls**.
9. Write negative mutation tests and real commit tests; if the nested customer resolver fails after creating an order, verify the true DB state.
10. Add multi-tenant authorization tests and schema compatibility fixtures when required by the application.

**Passing criteria:** Queries/mutations match the schema; resolvers call the right dependencies the right number of times; GraphQL errors follow nullability and error contracts; DB data, transactions, and post-commit events match real outcomes; fixtures are isolated and repeatable in CI.

## 26. Pre-Review Checklist

| Question | Expected Evidence |
| --- | --- |
| Does SDL define accurate fields/arguments/types/nullability? | Schema and validation tests |
| Are root resolvers distinguished from nested field resolvers? | Real queries and selection set tests |
| Are missing field resolvers masked by default fetchers? | Tests selecting every dependency-backed field |
| Are DTOs separated from entities? | No accidental field/lazy association leaks |
| Do root resolvers read a real DB? | Spring Context + PostgreSQL container |
| Does the customer resolver make real HTTP calls in tests? | WireMock request verification |
| Is N+1 prevented? | Multi-parent fixture + bounded outbound call counts |
| Does batching handle duplicate/missing/bad IDs? | Negative fixtures |
| Does null propagation match `!` in SDL? | Assertions on `errors`, `path`, and `data` |
| Are GraphQL errors distinguished from HTTP status? | Envelope assertions, not just `200` |
| Does input validation protect the domain? | DB unchanged on invalid input |
| Are security and tenant contexts tested? | Two-tenant and principal fixtures |
| Do mutations commit properly? | Post-request DB readback, not test rollbacks |
| Is messaging/outbox tested when present? | Post-commit event tests |
| Are complexity/batch/time limits enforced? | Depth, rate, and latency checks per policy |
| Does CI use proper fixtures and cleanup? | Dynamic ports, isolated IDs, bounded waits |

**Remember:** Every GraphQL field is both a **schema promise** and a **path to a dependency**. Integration tests must prove that resolvers fetch the right data, preserve authorization, control SQL/HTTP call counts, represent errors accurately in GraphQL, and verify real transactions and side effects instead of merely checking HTTP 200.
