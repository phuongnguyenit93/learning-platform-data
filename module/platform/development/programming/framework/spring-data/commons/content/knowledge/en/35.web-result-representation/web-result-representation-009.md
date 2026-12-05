# Output DTOs to Control Data Fields and API Contracts

## Objectives and Scope

An object returned by a repository often contains far more information than a client needs. Sending that exact object over HTTP couples the API schema to entities, data relationships, and internal serialization settings.

An output DTO is a data type designed specifically for responses. It explicitly defines which fields are exposed, how values are represented, and the semantics clients can rely on.

This lesson belongs to the **Web Result Representation** chapter of the **SPRING_DATA_COMMONS** module. The content connects DTOs to Spring Data Commons repositories, projections, pagination, and metadata, while keeping query execution and mapping clearly scoped to individual store modules.

After this lesson, you will be able to:

1. Distinguish entity/domain models, repository projections, and response DTOs.
2. Select output fields based on caller needs.
3. Write explicit mappers for IDs, money, timestamps, and statuses.
4. Map a page of data while preserving metadata.
5. Test actual schemas at the HTTP boundary and manage contract changes.

Examples use Java 17 or later. Controller examples assume Spring MVC and an appropriate JSON message converter are configured. The list section uses Spring Data `PagedModel`, available since Spring Data 3.3; if a project does not yet have this type, an application-defined envelope DTO can be used.

## 1. Three Data Types Serving Three Different Roles

| Type | Who does it serve? | Example responsibilities |
|---|---|---|
| Domain model or entity | Business logic and persistence layer | Identity, internal state, aggregate associations |
| Repository projection | Repository read requirements | Selecting properties to fetch or project |
| Response DTO | API clients | Field names, JSON types, and public values |

One class may serve multiple roles in a small system, provided the trade-offs are understood. Reusing a single type does not make those responsibilities identical.

For example, an order entity might contain `tenantId`, customer email, supplier cost, and internal audit notes. An order status lookup endpoint might only need the ID, total amount, public status, and creation timestamp.

Projections help fetch a subset of data. Response DTOs decide what data becomes the HTTP contract. Using a projection in a repository does not by itself resolve authorization or schema design.

Typical flow:

~~~mermaid
flowchart LR
    A["Caller identity"] --> B["Authorized query scope"]
    B --> C["Repository or read port"]
    C --> D["Domain or projection"]
    D --> E["Output mapper"]
    E --> F["Response DTO"]
    F --> G["JSON for client"]
~~~

Each step has its own responsibility. A mapper selecting output fields does not replace data-scoping filters at the query step.

## 2. Why Returning Entities Directly Creates Unintended Coupling

Suppose an entity gains a new getter for internal business logic. Depending on serializer configuration, that getter may introduce a new JSON property. Clients see a change even though the controller was not touched.

Common problems include:

- Adding a field to an entity changes the response as well.
- Internal property names become public field names.
- Data relationships make JSON deeper than expected.
- Getters or lazy relationships in some stores trigger extra read operations.
- Technical states or metadata are exposed even though clients do not need them.
- One type is used for both input and output despite having two different contracts.

Not every store uses proxies or lazy loading like JPA. The common rule is that a domain graph is not by default an appropriate HTTP representation.

A small DTO makes the public scope immediately clear:

~~~java
public record OrderResponse(
    String id,
    Money total,
    String status,
    String createdAt
) {
    public record Money(
        String amount,
        String currency
    ) {
    }
}
~~~

Those four components are the four properties this example intends to expose. Still, the DTO passes through a JSON converter; naming conventions, modules, and annotations must be verified against actual responses.

A DTO can also be poorly designed. If it holds `Object entity`, `Map<String, Object> allFields`, or a nested domain object, the output scope becomes hard to control again.

## 3. Design the Contract Before Writing the Mapper

In this example, the single-order read endpoint returns:

~~~json
{
  "id": "5dd5cbfa-626b-42fd-bf8d-510c606220d0",
  "total": {
    "amount": "123.45",
    "currency": "EUR"
  },
  "status": "processing",
  "createdAt": "2026-01-02T03:04:05Z"
}
~~~

This is an application-chosen schema, not Spring Data's default JSON.

| Field | Chosen contract |
|---|---|
| `id` | String representing the public ID |
| `total.amount` | Decimal string without scientific notation |
| `total.currency` | Currency code |
| `status` | Public status code defined by the API |
| `createdAt` | ISO-8601 timestamp string, UTC in this example |

Internal fields excluded from the schema:

| Source data | Present in this response? | Design rationale |
|---|---|---|
| `tenantId` | No | Used to scope data on the backend |
| `customerEmail` | No | This endpoint does not need contact details |
| `supplierCost` | No | Internal operational data |
| `fraudReviewNote` | No | Not part of the order lookup contract |

Do not include a field and set it to `null` just to show it was hidden. With this schema, the fields above do not exist in the response.

### Output Must Be Separated from Input

An order creation request should not let clients set the ID, calculated total, or internal processing state merely because the response contains those fields.

Therefore, a system can have separate `CreateOrderRequest`, `UpdateDeliveryRequest`, and `OrderResponse`. They may share a few value types without needing to share the entire shape.

Naming DTOs by purpose helps readers understand contracts far better than a single `OrderDto` class holding every field of every endpoint.

## 4. Internal Data Source Used for the Example

To avoid depending on annotations from a specific store module, we use an internal snapshot as input to the mapper:

~~~java
public enum OrderState {
    DRAFT,
    AWAITING_PAYMENT,
    PAYMENT_CAPTURED,
    PACKING,
    DISPATCHED,
    CANCELLED
}
~~~

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;

public record OrderSnapshot(
    UUID id,
    String tenantId,
    String customerEmail,
    BigDecimal totalAmount,
    Currency currency,
    OrderState state,
    Instant createdAt,
    BigDecimal supplierCost,
    String fraudReviewNote
) {
}
~~~

`OrderSnapshot` is not claimed to be a directly persistable entity across all stores. It is the example's internal model, produced by the read layer from an appropriate entity or projection.

The read layer must ensure required fields such as ID, amount, currency, state, and timestamp hold valid values. Business invariants on monetary amounts are handled before converting to the response.

Having internal fields in this model does not mean exposing them over HTTP. The mapper only invokes the accessors required for the chosen contract.

### DTOs Do Not Mutate Source Values

When the response uses a different status code or format, do not mutate the entity just to fit the JSON. Construct a new output value.

Likewise, do not set entity fields to `null` before serialization to "remove fields". Doing so mixes business state mutation with presentation and can cause side effects when objects remain managed by the persistence layer.

## 5. Explicit Mapper for the Public Contract

The mapper below builds only the values `OrderResponse` needs:

~~~java
import java.util.Objects;

public final class OrderResponseMapper {

    private OrderResponseMapper() {
    }

    public static OrderResponse toResponse(OrderSnapshot source) {
        Objects.requireNonNull(source, "order source is required");

        OrderResponse.Money total = new OrderResponse.Money(
            source.totalAmount().toPlainString(),
            source.currency().getCurrencyCode()
        );

        return new OrderResponse(
            source.id().toString(),
            total,
            publicStatus(source.state()),
            source.createdAt().toString()
        );
    }

    private static String publicStatus(OrderState state) {
        return switch (state) {
            case DRAFT -> "draft";
            case AWAITING_PAYMENT -> "pending_payment";
            case PAYMENT_CAPTURED, PACKING -> "processing";
            case DISPATCHED -> "shipped";
            case CANCELLED -> "cancelled";
        };
    }
}
~~~

The classes and records in this lesson are meant as separate source units in the same application package when practicing.

The mapper does not copy all properties by name. Consequently, adding a new field to `OrderSnapshot` does not automatically turn it into a new response field.

This is a clear approach for examples with few fields and specific conversion rules. In larger systems, mapper generators can be used, provided mapper configuration faithfully reflects the exact field set and contract rules.

### 5.1. IDs Are a Public Value Type

The example converts `UUID` to a string. That decouples the JSON type from the Java identifier type.

For large numeric IDs, consider client precision capabilities. Some JavaScript clients cannot accurately represent all values in Java's `long` range using `Number`. Choosing string IDs from the start can be appropriate when the contract calls for it.

Do not change an already-published ID field from number to string without a compatibility assessment.

### 5.2. Monetary Amounts Need Both Value and Unit

The example uses `BigDecimal.toPlainString()` to avoid converting to binary floating-point or scientific notation in the mapper step.

`"123.45"` is a string under this contract. Another API might use a JSON number or minor-unit integers, but must document how to interpret it accurately.

The mapper above does not normalize every currency to two decimal places. Scale, rounding, and currency unit rules must come from business logic; do not assume all currencies share the same number of fractional digits.

### 5.3. Timestamps Need an Explicit Convention

`Instant.toString()` produces a UTC timestamp representation in ISO-8601 format. The example chooses this string as the output value instead of letting the serializer's default date configuration decide.

If an API requires fixed precision, a specific timezone, or another format, define additional rules. A neat-looking timestamp string whose meaning is unspecified can still cause confusion.

Rules regarding JSON types and number interoperability limits can be checked in [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html).

### 5.4. Public Statuses Do Not Need to Match Internal Enums

Both `PAYMENT_CAPTURED` and `PACKING` map to `processing`. Clients only need to know the order is being processed; internal workflow details can evolve.

Using `state.name()` directly couples the API to Java enum names. Renaming or splitting an internal state can become an unintended contract change.

An explicit `switch` also forces developers to review the mapping when adding a new state. Still, adding a new public status code can affect clients, especially clients that generate enums or switch over a closed set of values.

## 6. Data Authorization Must Happen Before Presentation

A DTO controls which fields are emitted. It does not check which records the caller is permitted to read.

We define a read port with explicit tenant scoping:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

public interface OrderReadPort {

    Optional<OrderSnapshot> findByIdAndTenantId(
        UUID id,
        String tenantId
    );

    Page<OrderSnapshot> findByTenantId(
        String tenantId,
        Pageable pageable
    );
}
~~~

The caller's tenant is provided by a context abstraction:

~~~java
public interface CurrentTenant {

    String requireTenantId();
}
~~~

Implementations of `CurrentTenant` must obtain the tenant from an authenticated user context with proper verification. Never treat an arbitrary client-supplied tenant parameter as proof of permission to access that tenant.

The service executes the query and then maps:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;

@Service
public class OrderQueryService {

    private final OrderReadPort orders;
    private final CurrentTenant currentTenant;

    public OrderQueryService(
        OrderReadPort orders,
        CurrentTenant currentTenant
    ) {
        this.orders = orders;
        this.currentTenant = currentTenant;
    }

    public OrderResponse get(UUID id) {
        String tenantId = currentTenant.requireTenantId();

        OrderSnapshot source = orders
            .findByIdAndTenantId(id, tenantId)
            .orElseThrow(() -> new ResponseStatusException(
                HttpStatus.NOT_FOUND,
                "Order not found"
            ));

        return OrderResponseMapper.toResponse(source);
    }

    public Page<OrderResponse> list(Pageable pageable) {
        String tenantId = currentTenant.requireTenantId();

        return orders.findByTenantId(tenantId, pageable)
            .map(OrderResponseMapper::toResponse);
    }
}
~~~

The example chooses 404 when an order is not found within the permitted scope. This is an illustrative policy; a system must establish its own consistent error policy.

Implementations of `OrderReadPort` must enforce query scope per contract while applying any additional business/permission rules. An interface does not magically create authorization checks just from its method names.

For lists, count and content must belong to the same permitted scope. Do not read across all tenants, filter content in the mapper, and leave a system-wide total intact.

## 7. Controller Returns DTOs and Preserves Pagination

The controller does not return the internal snapshot:

~~~java
import java.util.UUID;

import org.springframework.data.domain.Pageable;
import org.springframework.data.web.PageableDefault;
import org.springframework.data.web.PagedModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping(
        value = "/{id}",
        produces = "application/json"
    )
    public OrderResponse get(
        @PathVariable("id") UUID id
    ) {
        return service.get(id);
    }

    @GetMapping(produces = "application/json")
    public PagedModel<OrderResponse> list(
        @PageableDefault(size = 20, sort = "id")
        Pageable pageable
    ) {
        return new PagedModel<>(
            service.list(pageable)
        );
    }
}
~~~

To run in a real application, provide implementation beans for `OrderReadPort` and `CurrentTenant` alongside web/store infrastructure. The ports in this example keep the lesson focused on the output boundary.

`Page.map` converts each element to a DTO while preserving pagination info. It does not filter out records or run a new count query. See the [Page](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/domain/Page.html) API.

The list envelope and element DTO are two separate decisions:

- `OrderResponse` controls the fields of a single order.
- `PagedModel` controls the outer paginated representation.

`org.springframework.data.web.PagedModel` provides a stable representation for pages, available since Spring Data 3.3. It is not the same-named class from Spring HATEOAS. Refer to [Spring Data PagedModel](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/web/PagedModel.html).

If an application has its own custom envelope, it can still use the same `OrderResponse` as the element type. There is no reason to return `PageImpl` directly just because content was mapped to DTOs.


## 8. Combining Response DTOs with Repository Projections

Having a response DTO does not mean you must read the full entity first. The repository layer can use projections to fetch data more appropriately, if supported by the store module.

Example interface projection for read needs:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.UUID;

public interface OrderListProjection {

    UUID getId();

    BigDecimal getTotalAmount();

    Currency getCurrency();

    OrderState getState();

    Instant getCreatedAt();
}
~~~

An illustrative query signature:

~~~java
Page<OrderListProjection> findByTenantId(
    String tenantId,
    Pageable pageable
);
~~~

This signature is understood to belong inside a repository for a mapped domain. Declaring an interface does not make every store provide the exact same query optimization strategy.

Interface projections are commonly backed by proxies in Spring Data. Closed projections can enable data-fetching optimizations, with exact capabilities depending on the module. Class-based projections are another option with corresponding constructor and mapping requirements. See [Spring Data Commons — Projections](https://docs.spring.io/spring-data/commons/reference/repositories/projections.html).

Once a projection is obtained, the application can still map it to `OrderResponse` to preserve public field names and status codes.

### Projections and Responses Can Evolve Independently

Suppose a store change requires a different projection at the read layer, or combining data from two sources. If the response DTO keeps its contract unchanged, clients need not know about that change.

Conversely, a new API version might add `trackingUrl` when the existing projection lacks the needed data. That is a new read requirement to design, not just adding a getter and hoping the serializer finds data.

If you use the exact same class as both repository projection and response DTO, consciously accept the coupling between constructor/query mapping and the public contract. For responses involving multiple conversions like currency and status in this example, a dedicated mapper keeps boundaries clearer.

### JSON Field Names Do Not Automatically Rename Query Properties

If the response uses `createdAt` while the domain renames it to `createdOn`, the mapper can preserve the public field name.

However, query derivation and `Sort` still operate against the property model supported by the query layer. JSON renaming annotations do not automatically change how a repository interprets a sort key.

If clients can sort by public keys, maintain a mapping table and an allowlist of permitted keys. Do not expose every internal property merely because it exists on the model.

## 9. Serialization Annotations and DTOs Have Complementary Roles

Jackson provides annotations such as `@JsonProperty`, `@JsonIgnore`, and `@JsonInclude`. They control representation, but do not define business logic or record read permissions.

Example keeping a JSON name when the Java component name differs:

~~~java
import com.fasterxml.jackson.annotation.JsonProperty;

public record TimestampResponse(
    @JsonProperty("createdAt")
    String creationTime
) {
}
~~~

In a compatible Jackson configuration, the public field still carries the name `createdAt`.

Using annotations on DTOs keeps JSON rules localized to public data types. Placing annotations directly on domain classes lets serialization decisions ripple across every place sharing that domain model.

`@JsonIgnore` can be useful for a specific property, but an ignore list does not replace reviewing the entire set of exposed fields. Whenever adding a new field or getter, decide explicitly whether it belongs in JSON.

Annotation descriptions are in the official [Jackson Annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations) documentation.

### Null and Missing Fields Need Clear Semantics

These two responses do not share the same structure:

~~~json
{
  "deliveryEta": null
}
~~~

~~~json
{}
~~~

The system must decide:

- Does `null` mean the field was considered and currently has no value?
- Does omitting a field mean it does not belong to this representation?
- Does an empty value carry specific business meaning or is it just a technical default?

A DTO that permits `null` does not by itself decide whether it is omitted or serialized. `@JsonInclude` policies or converter configurations can affect that behavior.

Do not use empty strings, `0`, or synthetic timestamps to fill unknown values if clients might interpret them as real data.

In the lesson's main `OrderResponse`, all four fields are expected to be present with values. If the data source lacks a required value, handle it per the business/error contract instead of silently altering the schema.

## 10. One DTO per Meaningful Use Case

You do not need a separate response class for every single endpoint. A DTO can be reused when semantics and public exposure are genuinely identical.

Conversely, one giant DTO serving every consumer group often spawns conditionals:

~~~text
If list: drop fields.
If detail: include relationships.
If operations: include costs.
If customer: remove internal notes.
~~~

A more controllable alternative is separate representations:

| Representation | Example need |
|---|---|
| `OrderListResponse` | Concise list display |
| `OrderDetailResponse` | Detailed info permitted for reading |
| `OrderOperationsResponse` | Data for authorized operations workflows |
| `OrderExportRow` | Columns per data export contract |

Types can share small value types such as `MoneyResponse` when semantics match. Neither copy everything needlessly nor force every response into one shared inheritance hierarchy.

Choosing an operations-focused DTO must rely on verified authorization context. A query parameter like `view=operations` does not by itself grant permission to see extra fields.

### Fields or Expand Parameters Are Not Access Control

Some APIs let clients select `fields` or expand relations via `expand`. When supporting this, the server must map public selections onto fields permitted for the caller.

Do not take field names directly from requests to reflect across arbitrary entity properties. Nor should you select Java projection classes from unvalidated input.

Hiding a field from a schema does not protect that value across every channel. Logs, caches, and other endpoints still require proper context handling; the DTO's scope in this lesson is the response being designed.

## 11. Nested Graphs and Mapping Costs

DTOs can contain other DTOs:

~~~java
import java.util.List;

public record OrderDetailResponse(
    String id,
    List<LineResponse> lines
) {
    public record LineResponse(
        String productId,
        String productName,
        int quantity
    ) {
    }
}
~~~

In this example, the output relationship stops at line-item data. It does not loop back to the entire order or embed the raw product entity.

Points to decide when using nested DTOs:

- Should a collection always appear as an array?
- Does element order carry meaning?
- How large can the element count grow?
- Is the relationship already loaded, or will the mapper trigger extra data fetches?
- Is a separate endpoint better suited for large collections?

Do not call a repository per item inside a mapper without accounting for query counts. On a page of many orders, looking up each customer or product can create an N+1 pattern.

Solutions include projections, batched queries, module-appropriate fetching, or a dedicated read model. There is no single generic Commons fetch annotation that works identically across all stores.

DTOs bound the JSON graph. They do not make queries lighter if the backend already loaded unnecessary data beforehand.

### Mappers Should Be Predictable

In the main example, the mapper only transforms already-available data without opening transactions or calling external systems.

If a response needs supplementary data from another service, the service layer should orchestrate fetching under explicit policies and pass required inputs to the mapping step. That makes costs, failures, and execution lifecycles visible.

Auditing metadata such as creator or last-modified time must also be evaluated against the contract. Just because a field is managed by auditing infrastructure does not mean it automatically belongs in public responses.

## 12. Publishing Schemas and Managing Changes

A Java DTO is only part of the contract. Clients need schemas, semantic descriptions, and JSON examples.

Below is an illustrative OpenAPI schema excerpt, not a complete OpenAPI document:

~~~yaml
components:
  schemas:
    MoneyResponse:
      type: object
      required:
        - amount
        - currency
      properties:
        amount:
          type: string
          description: Decimal value without scientific notation.
          example: "123.45"
        currency:
          type: string
          description: Currency code.
          example: EUR

    OrderResponse:
      type: object
      required:
        - id
        - total
        - status
        - createdAt
      properties:
        id:
          type: string
          format: uuid
        total:
          $ref: '#/components/schemas/MoneyResponse'
        status:
          type: string
          enum:
            - draft
            - pending_payment
            - processing
            - shipped
            - cancelled
        createdAt:
          type: string
          format: date-time
          description: UTC timestamp in ISO-8601 format.
~~~

Schema constraints must match real data. If a field can be null, describe nullability per your schema version instead of just marking it required and leaving clients guessing.

`required` describes presence. It does not explain the full business meaning of values. Likewise, having `format` on a field does not mean every tool will validate all rules the application needs.

Refer to [OpenAPI Specification 3.1.1](https://spec.openapis.org/oas/v3.1.1.html) for describing schemas and responses.

### Distinguishing Internal Changes from Public Changes

| Change | Necessarily changes the API? |
|---|---|
| Rename domain field while mapper keeps output identical | No |
| Change store while keeping data and representation identical | No |
| Change code `processing` to `packing` | Changes public value/meaning |
| Change `amount` from string to JSON number | Changes type |
| Remove a published field | Changes schema |
| Add a public enum value | Must evaluate clients handling closed value sets |
| Add an optional field | Must consider clients' ability to ignore new fields |
| Change null policy to omitted | Can affect how clients parse data |

Do not assume every SDK accepts new fields or new enum values. Compatibility policies must be grounded in supported consumers.

If an older representation exposed entities directly, switching to a DTO can still break clients reading legacy fields. Define the target schema and migration plan rather than assuming changing a Java return type at the controller is always compatible.

## 13. Testing the Fields That Actually Cross HTTP

Testing only `mapper.toResponse(source)` does not verify that the JSON converter emits the right field names and types. HTTP boundary testing verifies the representation clients receive.

The example below uses Mockito and MockMvc with the classes from earlier sections:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Currency;
import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;

import org.springframework.test.web.servlet.MockMvc;

import static org.hamcrest.Matchers.aMapWithSize;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;
import static org.springframework.test.web.servlet.setup.MockMvcBuilders.standaloneSetup;

class OrderResponseContractTest {

    private static final UUID ORDER_ID = UUID.fromString(
        "5dd5cbfa-626b-42fd-bf8d-510c606220d0"
    );

    private final OrderReadPort orders = mock(OrderReadPort.class);

    private MockMvc web() {
        CurrentTenant tenant = () -> "tenant-a";

        OrderQueryService service =
            new OrderQueryService(orders, tenant);

        return standaloneSetup(new OrderController(service))
            .build();
    }

    private OrderSnapshot source() {
        return new OrderSnapshot(
            ORDER_ID,
            "tenant-a",
            "customer@example.invalid",
            new BigDecimal("123.45"),
            Currency.getInstance("EUR"),
            OrderState.PACKING,
            Instant.parse("2026-01-02T03:04:05Z"),
            new BigDecimal("70.00"),
            "MANUAL_REVIEW_ONLY"
        );
    }

    @Test
    void exposesOnlyThePublicContract() throws Exception {
        when(orders.findByIdAndTenantId(ORDER_ID, "tenant-a"))
            .thenReturn(Optional.of(source()));

        web().perform(get("/orders/{id}", ORDER_ID)
                .param("tenantId", "tenant-b"))
            .andExpect(status().isOk())
            .andExpect(jsonPath("$", aMapWithSize(4)))
            .andExpect(jsonPath("$.id").value(ORDER_ID.toString()))
            .andExpect(jsonPath("$.total", aMapWithSize(2)))
            .andExpect(jsonPath("$.total.amount").value("123.45"))
            .andExpect(jsonPath("$.total.currency").value("EUR"))
            .andExpect(jsonPath("$.status").value("processing"))
            .andExpect(jsonPath("$.createdAt")
                .value("2026-01-02T03:04:05Z"))
            .andExpect(jsonPath("$.tenantId").doesNotExist())
            .andExpect(jsonPath("$.customerEmail").doesNotExist())
            .andExpect(jsonPath("$.supplierCost").doesNotExist())
            .andExpect(jsonPath("$.fraudReviewNote").doesNotExist());

        verify(orders).findByIdAndTenantId(
            ORDER_ID,
            "tenant-a"
        );
    }

    @Test
    void returnsNotFoundForTheVisibleScope() throws Exception {
        when(orders.findByIdAndTenantId(ORDER_ID, "tenant-a"))
            .thenReturn(Optional.empty());

        web().perform(get("/orders/{id}", ORDER_ID))
            .andExpect(status().isNotFound());

        verify(orders).findByIdAndTenantId(
            ORDER_ID,
            "tenant-a"
        );
    }
}
~~~

This example requires JUnit, Mockito, spring-test, the corresponding Hamcrest/JSONPath libraries, and a JSON converter supporting records. This is a test pattern for learners to apply, not a report claiming tests were already run on a live application.

The first test uses the tenant from the stub context provided to the service, even though the request passes another query parameter. It verifies context usage in the example, not that real user authentication has been implemented properly.

Checking field counts at the root and in nested objects catches unintended properties appearing. When intentionally adding a public field, update the schema and tests along with the change.

### Additional Checks Worth Including

| Case | What to verify |
|---|---|
| Two internal states with same public code | Mapper preserves the exact policy |
| ID or monetary amount with edge-case range | JSON type and representation do not drift unexpectedly |
| Timestamp with fractional seconds | Matches formatting/precision policy |
| Source missing required value | Error is handled intentionally |
| DTO with optional fields | Null/omission behavior matches schema |
| Paginated list | Both DTO content and metadata are accurate |
| Different audience | Right representation chosen per verified permissions |
| Converter upgrade | Field names and types do not change accidentally |
| Adding an internal field to source | Public response keeps the exact same field set |
| Querying on a real store | Projection, data scope, and read cost are appropriate |

Standalone MockMvc does not verify the full JSON or security configuration of a real application. When such configurations affect the contract, write tests using the appropriate application context.

## 14. Common Design Mistakes

| Practice | Consequence | How to handle |
|---|---|---|
| Returning entities directly for every endpoint | Schema coupled to persistence model | Define representations per use case |
| DTO wraps the whole entity again | Public graph remains hard to control | Use explicit element/nested DTO types |
| Copying all properties by name | New internal fields can leak through the mapper | Explicitly select public fields |
| Hiding fields only on the frontend | Values still travel in HTTP responses | Control fields before serialization |
| Using `enum.name()` as default public code | API coupled to internal enum names | Map public codes intentionally |
| Calling repositories inside each mapping iteration | Can trigger excessive read operations | Coordinate/batch/project at the read layer |
| Filtering records after pagination | Content and total lose consistent meaning | Apply conditions inside the query |
| Using the same DTO for create, update, and read | Mixes distinct permissions and fields | Separate contracts by purpose |
| Using `Map<String, Object>` for every response | Hard to control types and schema | Use explicit types when shape is known |
| Changing annotations without testing HTTP | Runtime schema can drift from docs | Verify actual JSON over HTTP |

A manual mapper is not mandatory in every project. The criterion is that field sets and conversion rules are reviewable, not the line count of code.

Similarly, DTOs do not replace domain design. A good domain model still bears responsibility for protecting business invariants; response DTOs focus on how information is delivered externally.

## 15. Hands-On Exercise

Pick a data-reading endpoint backed by a repository or read port:

1. List all source data fields and the purpose of each field.
2. Determine the exact set of fields clients actually need, including nested objects.
3. Specify the name, JSON type, null rule, and meaning of each field.
4. Create a response DTO and a mapper that does not mutate the source.
5. Map an internal enum to intentional public codes.
6. Choose conventions for IDs, money, and timestamps.
7. Scope data at the query layer based on caller context.
8. If paginated, use `Page.map` and an appropriate envelope.
9. Consider projections within your store module's capabilities to avoid over-fetching.
10. Write HTTP tests verifying both required fields and excluded private fields.
11. Try adding an internal field to the source and check whether the public contract stays unchanged.
12. Document a migration path if an older API already exposed a different schema.

The desired outcome is: **clients depend on a clearly designed representation; repositories and projections serve data reading; mappers turn authorized data into DTOs; internal changes do not automatically become API contract changes.**
