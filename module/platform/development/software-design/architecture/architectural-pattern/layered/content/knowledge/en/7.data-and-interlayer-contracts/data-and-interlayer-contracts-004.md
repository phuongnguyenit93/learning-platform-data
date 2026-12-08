# Placing mappers at the right boundary and controlling mapping overhead

This lesson belongs to the module **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED**, in the chapter **Data and contracts between layers**. The module focuses on organizing software using layered architecture, where presentation, application, business/domain, and data access have distinct responsibilities and collaborate through intentional contracts. This lesson focuses on placing mappers at the right boundaries and controlling the costs of transferring data between models.

A mapper is a component that converts data from one structure or contract into another. A good mapper enables both sides to evolve independently and clarifies data meaning at the boundary. However, each mapping also adds code, object allocations, conversions, and potential discrepancies. Therefore, mapper placement and mapping granularity must be chosen based on the real needs of the application.

## 1. What problem do mappers solve?

In a layered application, one piece of information can appear in multiple shapes. For example, an HTTP order creation request, the data required by the use case, the domain model, and the structure persisted in the database may all differ:

| Data model | Purpose | Example |
|---|---|---|
| HTTP request/response DTO | Contract with client and HTTP protocol | `CreateOrderRequest`, `OrderResponse` |
| Application command/result | Input and output of a use case | `PlaceOrderCommand`, `PlaceOrderResult` |
| Domain model | State, behavior, and business rules | `Order`, `OrderLine`, `Money` |
| Persistence model/entity | Representation suited to schema and ORM | `OrderJpaEntity`, `OrderLineJpaEntity` |

These models may overlap in a simple application. They should be separated when there are differences in purpose, access control, semantics, or change lifecycles.

For instance, an API may accept `productCode` and `quantity`; the application command expresses the intent to place an order; the domain requires a `ProductId` and a valid order line; the JPA entity requires foreign keys and persistence fields. Mappers convert data between those shapes.

If a single object is shared across all layers, schema changes can impact the API, ORM annotations can leak into the domain model, or clients can submit internal fields they are not allowed to decide. If too many nearly identical models are created, the team has to maintain many mappers and verify consistency among them.

The goal is not to create as many DTOs as possible. The goal is to use mappers where two contracts genuinely meet, so each side retains its own responsibilities and control.

## 2. Which boundary should a mapper sit at?

A practical rule is: **a mapper belongs to the adapter or layer converting data from an external contract into the contract it calls, or vice versa**. A mapper needs to understand both source and target types, so it should sit on the side responsible for bridging those two ends.

In Java/Spring applications, common placements include:

| Boundary | Conversion | Typically suitable mapper location |
|---|---|---|
| HTTP into application | Request DTO → command/input model | Presentation adapter or API package |
| Application out to HTTP | Result/domain view → response DTO | Presentation adapter or API package |
| Domain/application into storage | Domain model → persistence entity | Persistence adapter |
| Storage returning data | Persistence entity/projection → domain/read model | Persistence adapter |
| Message into use case | Message payload → command | Messaging adapter |
| Use case result out to message | Result/event → message payload | Messaging adapter |

### 2.1. Mapper at the HTTP boundary

The controller or presentation adapter knows the JSON structure, request data types, and response format. It converts the request DTO into a command understood by the application service. Conversely, it converts the use case result into a response DTO.

Example:

```java
public record CreateOrderRequest(
        String customerId,
        List<OrderLineRequest> lines
) {}

public record OrderLineRequest(
        String productCode,
        int quantity
) {}

public record PlaceOrderLine(
        String productCode,
        int quantity
) {}

public record PlaceOrderCommand(
        String customerId,
        List<PlaceOrderLine> lines
) {}

public record PlaceOrderResult(
        UUID orderId,
        String status
) {}

public record OrderResponse(
        UUID id,
        String status
) {}
```

The HTTP mapper can be written manually:

```java
@Component
class OrderHttpMapper {
    PlaceOrderCommand toCommand(CreateOrderRequest request) {
        var lines = request.lines().stream()
                .map(line -> new PlaceOrderLine(
                        line.productCode(),
                        line.quantity()))
                .toList();

        return new PlaceOrderCommand(request.customerId(), lines);
    }

    OrderResponse toResponse(PlaceOrderResult result) {
        return new OrderResponse(result.orderId(), result.status());
    }
}
```

The controller uses the mapper and then calls the use case:

```java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final PlaceOrderUseCase placeOrder;
    private final OrderHttpMapper mapper;

    OrderController(PlaceOrderUseCase placeOrder, OrderHttpMapper mapper) {
        this.placeOrder = placeOrder;
        this.mapper = mapper;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request) {
        var result = placeOrder.handle(mapper.toCommand(request));
        return ResponseEntity.status(HttpStatus.CREATED)
                .body(mapper.toResponse(result));
    }
}
```

Here, the mapper does not decide whether the order is valid or whether the customer is permitted to place an order. It transforms data structures. Syntactic validation at the HTTP boundary can check required fields or formatting; business rules must still be enforced in application/domain so other entry points such as background jobs or message consumers obey them as well.

### 2.2. Mapper at the persistence boundary

The persistence adapter knows JPA entities, concrete repositories, and how to read/write data. It converts the model used by application/domain into an entity, then converts query results back.

```java
@Repository
class JpaOrderStore implements OrderStore {
    private final SpringDataOrderRepository repository;
    private final OrderPersistenceMapper mapper;

    JpaOrderStore(
            SpringDataOrderRepository repository,
            OrderPersistenceMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public void save(Order order) {
        repository.save(mapper.toEntity(order));
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }
}
```

`OrderStore` is the contract needed by application/domain; `JpaOrderStore` is the adapter implementing the contract using Spring Data JPA. The persistence mapper can live in the same package as the adapter because it depends on both the domain model and the JPA entity.

Not every application needs to separate the domain model from the entity. For simple CRUD with few rules and a largely unified data lifecycle, the application service can work directly with entities. In that case, a separate mapper may not be necessary. If you decide to separate them, keep the mapper on the persistence side so the domain does not need to know about JPA annotations, relationships, or types.

### 2.3. Mappers do not belong in the business core

An HTTP mapper should not be called from the domain because the domain would have to know about Spring MVC request/response types. A JPA mapper should also not reside in the domain if it drags in Hibernate annotations or types.

The business core can provide constructors, factories, or state-restoration methods so adapters can construct valid objects. For instance, `Order.place(...)` can create a new order and check invariants; `Order.reconstitute(...)` can restore persisted state under a clearly designed contract. Mappers call those entry points while rules stay within the domain.

Nor should you create a giant application-wide `CommonMapper` if it lumps together unrelated conversions. Small mappers scoped by boundary are usually easier to understand, test, and modify.

## 3. Structural conversion is not the same as business execution

Mappers should focus on representing the same information in another shape. Tasks generally suited to a mapper:

- Renaming fields or transforming nested structures.
- Converting data types with clear representational rules, such as a string to an identifier.
- Converting lists of elements into corresponding lists.
- Omitting internal fields from responses or setting default values per an explicit technical contract.
- Converting date/time types between two representations sharing the same semantics.

Tasks that should not be hidden inside a mapper:

- Calculating selling prices, discounts, or taxes according to policies.
- Checking user permissions or state transition conditions.
- Querying repositories on its own to look up related data.
- Emitting events, sending emails, or performing side effects.
- Deciding whether a business object is valid.

For example, a mapper can convert `productCode` into `ProductId`, but whether the product exists and is allowed for sale belongs to application/domain. A mapper can convert an amount from a DTO into a `Money` type, while subtotal rules, discount limits, and rounding belong to business policies.

If a mapper has to call the database or a network service, responsibility boundaries are blurring. Fetching data should be performed by the orchestrating application service or responsible adapter; the mapper then converts the already-available data. This keeps mappers easy to test, free of unexpected I/O, and prevents hiding query costs.

## 4. Controlling mapping costs

Mapping carries several kinds of costs. Do not look only at the CPU time of a property assignment.

### 4.1. Processing and memory allocation costs

Each conversion can allocate new objects, iterate collections, convert types, or copy data. In a single request, the cost is usually small compared to I/O. However, if the system processes tens of thousands of records, mapping multiple times across nearly identical models can increase allocations and garbage collection pressure.

For example, a flow might convert an entity into a read model, the read model into an application DTO, and then into a response DTO even when the models have no meaningful differences. Examine whether an appropriate projection can be returned directly from the query, or whether a single model can serve two boundaries without leaking responsibilities.

Do not optimize by removing every mapper. Measure execution time and allocations before making changes. One clean conversion can be far cheaper than the tight coupling and maintenance cost it prevents.

### 4.2. Query costs triggered during mapping

A mapper may look like it is only reading properties, yet JPA entities have lazy relationships. When the mapper iterates over a collection or calls a getter on an unloaded association, Hibernate can emit additional queries. Looping over many entities can create an N+1 problem.

For instance, converting a list of 100 orders and reading `order.getLines()` can issue one query to fetch the orders plus many additional queries to fetch the order lines, depending on configuration and fetch strategy. The primary cost here is database I/O, not Java conversion overhead.

How to control this:

- Identify the data the use case or screen actually needs.
- Load required data upfront via fetch joins, entity graphs, or dedicated queries intentionally.
- Use projections when only a subset of read fields is needed.
- Paginate when processing large datasets.
- Avoid letting mappers query on their own or decide loading strategies.
- Verify SQL query counts in integration tests or observability tools when N+1 risks exist.

A mapper should receive data already prepared appropriately. Querying and fetch optimization belong to the repository/adapter and application orchestration.

### 4.3. Maintenance and contract synchronization costs

When a new field is added, every related mapper may need updating. If the system has many model copies, the risk of forgetting a mapping, mapping incorrectly, or losing data increases.

For example, adding `deliveryInstruction` to a request but forgetting to map it into the command causes the data to vanish before reaching the application service. Adding `currency` to the domain while the response mapper only returns the amount can cause clients to misinterpret the value. These bugs often go undetected if tests only assert that an object was created.

Manage contracts intentionally:

- Name fields according to their meaning on each side; do not force identical names if semantics differ.
- Clearly specify which fields are required, optional, read-only, or system-determined.
- When adding a field, trace the entire data path from source to destination.
- For public APIs, consider backward compatibility and contract versioning.
- For long-lived stored or transmitted messages, define how consumers handle older or newer versions.

## 5. Mapping edge cases to handle carefully

### 5.1. Null, absent fields, and partial updates

In a creation request, `null` may mean no value was provided. In a partial update request, three states can differ:

- Field absent: keep the current value.
- Field present with `null`: clear the value if the contract permits.
- Field present with a value: update to that value.

If a mapper turns both an absent field and `null` into the same Java value, it may unintentionally erase data. Use a type or structure capable of expressing this distinction, such as a presence-tracking wrapper, JSON Merge Patch, or a command with explicit update operations.

Do not copy all properties blindly from a request into an entity and save directly. That approach can allow clients to overwrite `id`, `status`, `ownerId`, `createdAt`, or fields only the system is authorized to set. Map only the allowlisted fields permitted for update and let application/domain enforce the corresponding rules.

### 5.2. Currency and numbers

Do not convert money to `double` merely for mapping convenience. Use `BigDecimal` or an appropriate monetary type, clearly specifying scale, currency, and rounding rules. Two values of `100` carry different meanings if one is VND and the other is USD.

A mapper can convert fields like `amount` and `currencyCode` into a `Money` object, ensuring the representation preserves precision. Rules for addition, exchange rates, and rounding belong to business logic or a dedicated service.

### 5.3. Time and time zones

`LocalDate`, `LocalDateTime`, `OffsetDateTime`, and `Instant` represent different concepts. Do not convert them mechanically just because two fields are both stored as timestamps.

For example, a delivery date may be a calendar date in a local time zone; an order creation timestamp is an absolute instant in time. The mapper needs to understand both source and target contracts, while rules for default time zones must be agreed upon in the appropriate layer. Incorrect conversion can shift dates or instants when clients operate in different time zones.

### 5.4. Enums and states

Internal enum names do not have to match public API codes or values stored in the database. Renaming `CONFIRMED` to `ACCEPTED` in Java can affect data persisted with `EnumType.STRING`; the API might also need to retain the old code for compatibility.

Map enums explicitly when values carry contract significance. Avoid using ordinals because reordering enum constants can misinterpret historical data. For business states, a mapper only translates representations; transitioning from one state to another must be performed by the domain according to rules.

### 5.5. Collections, bidirectional relationships, and circular references

Entities can have bidirectional relationships such as `Order` holding `OrderLine` while `OrderLine` references `Order`. Recursively mapping both directions can cause infinite loops or build massive object graphs. API responses should also avoid accidentally returning the entire ORM graph.

Explicitly choose the direction and depth of data to convert. For example, an order response can contain a list of order lines with IDs and quantities without nesting the entire order back inside each line. For large collections, consider pagination or a separate endpoint.

## 6. Choosing how to implement mappers

No single tool fits every project. Three common options:

| Implementation approach | Suitable when | Notes |
|---|---|---|
| Manual mapping | Few fields, explicit conditions or rules | Can become repetitive as models and fields grow |
| MapStruct | Many stable structural conversions, compile-time code generation desired | Requires explicit configuration for special fields and reviewing generated code |
| Reflection/runtime mapper | Flexible models or dynamic configuration needs | Errors can be harder to catch at compile time and carries runtime cost |

Manual mapping is often easy to read:

```java
OrderResponse toResponse(OrderView view) {
    return new OrderResponse(
            view.id().toString(),
            view.status().apiCode(),
            view.total().amount(),
            view.total().currency().getCurrencyCode());
}
```

With MapStruct, you can declare the conversion contract:

```java
@Mapper(componentModel = "spring")
public interface OrderHttpMapper {
    PlaceOrderCommand toCommand(CreateOrderRequest request);

    OrderResponse toResponse(PlaceOrderResult result);
}
```

MapStruct generates Java code at compile time, allowing many mapping errors to be caught early. However, the tool does not automatically understand business meaning. Conversions such as public enums, time zones, ignored fields, or default values must be configured and reviewed explicitly. Using a library does not eliminate the responsibility of contract design.

Reflection mappers can be useful in certain systems requiring dynamic configuration, though mapping by field name can hide mismatches until runtime. Consider debuggability, performance, type safety, and configuration complexity.

Do not create a generic mapper abstraction just to make every class conform to the same interface. A mapper can be a simple class with a few methods. Introduce interfaces or frameworks only when they yield tangible benefits such as swapping implementations, standardizing large volumes of conversions, or aiding contract verification.

## 7. Testing mappers and data paths

Tests should focus on conversions that can alter meaning or lose data. You do not need a separate test for every trivial assignment if boundary tests already protect the behavior.

Several testing levels:

- **Mapper unit tests:** verify required fields, optional fields, enums, money, time, collections, and null/absent cases.
- **HTTP/message contract tests:** verify realistic payloads and their conversion into commands or responses.
- **Persistence adapter integration tests:** verify entity mapping, queries, lazy relationships, transactions, and round-trip reloaded data.
- **End-to-end data path tests:** useful for critical flows where data crosses multiple boundaries and risks getting lost or changing meaning.

Example unit test for a mapper:

```java
class OrderHttpMapperTest {
    private final OrderHttpMapper mapper = new OrderHttpMapperImpl();

    @Test
    void mapsEveryRequestLineToCommand() {
        var request = new CreateOrderRequest(
                "C-100",
                List.of(
                        new OrderLineRequest("P-10", 2),
                        new OrderLineRequest("P-20", 1)));

        var command = mapper.toCommand(request);

        assertEquals("C-100", command.customerId());
        assertEquals(2, command.lines().size());
        assertEquals("P-10", command.lines().get(0).productCode());
        assertEquals(2, command.lines().get(0).quantity());
    }
}
```

This example assumes MapStruct generated `OrderHttpMapperImpl`. If the mapper is handwritten, the test can instantiate the mapper class directly. What matters is checking that the output preserves data and meaning without depending on the code generation tool.

For persistence mappers, test behaviors that unit tests cannot verify—such as whether the entity is saved and restored accurately, whether enums are persisted in the right format, or whether relationships trigger unexpected queries. Do not mock the repository in every test and conclude JPA mapping is correct.

## 8. Process for selecting mappers and controlling costs

When adding a boundary or modifying a model, follow this sequence:

1. **Identify both contracts:** where does data come from, where will it be used, and who owns each model?
2. **Identify semantic differences:** which fields are simply renamed, which change types, and which need special validation or transformation?
3. **Choose mapper placement:** presentation adapter, persistence adapter, or messaging adapter depending on the boundary being connected.
4. **Map only necessary data:** avoid loading and converting an entire object graph if the use case only needs a few fields.
5. **Keep mappers pure:** do not query the database, make network calls, or execute business policies inside a mapper.
6. **Test risky cases:** null/absent, enums, money, time, collections, and allowlisted updatable fields.
7. **Measure when performance issues arise:** examine query counts, allocations, processing time, and payload sizes before optimizing.
8. **Review data paths when contracts change:** ensure new fields reach the right destination and do not accidentally leak internal data.

An example optimization decision: if an order listing API only displays the order ID, creation date, and total amount, it does not necessarily need to load the entire aggregate along with all order lines and map everything. A projection or dedicated read query may be more suitable. Conversely, if a use case needs to verify order invariants before changing state, sufficient data must be loaded for the domain to execute rules. Data optimization must never bypass business validation.

## 9. Signs it is time to revisit your mapping design

Re-examine the design if you encounter any of the following situations:

- A mapper contains pricing, authorization, or state logic, or calls a repository.
- Multiple mappers convert across identical intermediate models without establishing useful boundaries.
- A field is frequently forgotten when updating DTOs, commands, or entities.
- A response mapper leaks ORM entities or relationships out to the API.
- Conversion triggers numerous database queries without callers realizing it.
- A bulk property copy allows clients to write to internal fields.
- Mapping errors only surface at runtime even though contracts could be checked at compile time.
- The team "optimizes" by sharing every model even though sides have different permissions and lifecycles.

Solutions may include moving the mapper back to the right adapter, clarifying contracts, reducing model count, using projections, loading data tailored to the use case, or adding tests. Do not assume adding a framework or adding another layer will fix the problem.

## 10. Takeaways

- Mappers convert between data contracts; they should live in the adapter or layer responsible for bridging both sides.
- HTTP mappers typically belong to presentation adapters; JPA mappers belong to persistence adapters; message mappers belong to messaging adapters.
- The domain should not depend on HTTP DTOs or JPA entities just to perform conversions.
- Mappers should focus on structure and data representation. Business rules, queries, and side effects belong elsewhere.
- Mapping costs include object allocation, CPU, extra queries, risk of data loss, and maintaining multiple contracts.
- Pay attention to null/absent values, money, time, enums, collections, and lazy relationships.
- Choose manual mapping, MapStruct, or runtime tools based on scale and complexity; tools do not replace contract design.
- Test risky conversions and measure performance before optimizing. Only separate models when independence and change control justify the maintenance cost.
