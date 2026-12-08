# Indirection Cost, Data Mapping, and Coordinating Changes; Applicability Conditions

This lesson belongs to the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, in the **Layered Architecture Overview** chapter. The module aims at organizing software with layered architecture: each part has clear responsibilities, and parts collaborate across intentional boundaries. This lesson focuses on three practical consequences of creating those boundaries: the cost of intermediate layers, the effort of data mapping, and coordinating changes when requirements evolve.

A new layer can make code easier to understand and change, yet it can also add forwarding steps, extra data models, and additional places to update. The value of layered architecture depends on whether the benefits of separating responsibilities outweigh those costs.

## 1. What Value Does an Intermediate Layer Bring?

In a typical Java/Spring application, a request may pass through a controller, a use-case orchestrator, a business model, and a repository before reading or writing data. These parts serve different purposes:

- **Presentation** accepts external protocols, validates input at a level suited to the protocol, and formats responses.
- **Application** orchestrates a use case: calls necessary components, defines transaction boundaries, and coordinates steps.
- **Business/domain** expresses business rules and state.
- **Data access/infrastructure** translates persistence requests into operations on a database or external system.

These are logical responsibilities. They can reside in the same process and be arranged into different packages or modules. There is no requirement that each responsibility be a separate application or standalone running service.

An intermediate layer earns its keep when it establishes a useful boundary. For instance, an application service can orchestrate order creation: check execution permissions, load required data, invoke order-creation business logic, save the result, and emit an event. The controller does not need to know the order of those steps; the repository does not need to decide the business workflow.

Conversely, a layer that merely forwards calls without adding policy, orchestration, meaningful transformation, or a dependency boundary can lengthen execution paths without improving maintainability. Therefore, do not evaluate an architecture by the number of classes or packages. Check whether each boundary protects a responsibility or a decision likely to change independently.

## 2. Types of Indirection Cost

### 2.1. Runtime Cost

Within the same JVM process, an extra method call through another layer usually has negligible cost compared to database queries, network calls, or file I/O. Still, many layers can accumulate overhead:

- Creating extra intermediate objects and increasing memory and garbage-collection pressure.
- Converting the same data multiple times between nearly identical structures.
- Issuing duplicate queries because data-loading responsibilities are scattered or obscured.
- Adding redundant validation, normalization, or calculation steps.
- Making it hard to see which operation actually takes time when a request traverses too many hops.

For example, a request to view order details might sequentially call controller, facade, manager, service, helper, and repository. If the middle classes simply call the next class in line, they neither reduce queries nor simplify rules; they only lengthen the control flow.

Cost changes dramatically if a logical boundary becomes a network boundary. Calling another service over HTTP or messaging can add network latency, timeouts, connection failures, retries, inter-service authentication, and distributed observability requirements. That is a consequence of deploying into separate processes or services, not the default cost of splitting packages in a layered application.

### 2.2. Development and Operational Cost

Every new layer can increase the number of places to read, edit, and test. An overly deep flow forces maintainers to trace through many files to understand a simple behavior. If every layer also has its own interface, implementation, factory, and mapper without a real need for substitution, the structure becomes heavy.

Transaction boundaries and error handling must also be placed intentionally. If multiple layers open transactions or catch and wrap exceptions on their own, commit/rollback behavior and error details become unpredictable. Usually, the application service is the appropriate place to define a use case's transaction scope; the repository focuses on persistence operations and can translate technical exceptions into error types suited to the caller's contract.

Some signs that intermediate layers are costing more than they are worth:

- A class with names like `Manager` or `Helper` that has no concrete responsibility.
- Many methods that merely forward to another method with identical parameters and return values.
- The same business rule repeated across controller, service, and repository.
- A minor change requiring edits across a string of similarly structured classes.
- Logs and traces failing to clearly show which step decided the outcome or issued queries.

The fix is not to collapse everything into one class. Keep boundaries with clear responsibilities, then eliminate pass-through steps that protect neither a decision nor a contract.

## 3. Data Mapping Across Layers

### 3.1. Why Are Multiple Data Models Needed?

Each boundary may require a different data shape:

| Model | Purpose | Example |
|---|---|---|
| Request/response DTO | HTTP contract, restricting what data is sent or returned | `CreateOrderRequest`, `OrderResponse` |
| Application command/query | Describes the request a use case needs to process | `CreateOrderCommand` |
| Domain model | Represents business state and rules | `Order`, `OrderLine` |
| Persistence model/entity | Fits storage layout and ORM mapping | `OrderJpaEntity` |

These models do not have to be different in every application. They should be separated when each side has different requirements or change lifecycles.

For example, an API may accept `productId` and `quantity`, while the domain model needs an order-line object whose quantity has already been validated. A JPA entity may need foreign keys, version columns, and persistence relationships. Using a single object for all three purposes can cause schema changes to leak to the API, or inadvertently allow clients to populate internal fields such as `status`, `totalAmount`, or `createdAt`.

Separating models helps:

- Keep the API contract stable when the storage schema changes.
- Accept only fields callers are permitted to provide.
- Avoid letting ORM annotations or relationships dictate the business model.
- Normalize data at the boundary, such as date/time formats or identifiers.
- Clearly distinguish raw input, validated data, and returned data.

### 3.2. Mapping Also Has a Cost

Each conversion may require object allocation, collection iteration, null handling, enum conversion, date/time formatting, or loading relationships. When models are nearly identical, maintaining multiple copies can introduce duplicate code and risk of drift.

A common bug is adding a field to one model and forgetting to update the mapper at another boundary. The result can be a field silently dropped, initialized to a wrong default, or missing from responses. Fields with special semantics need careful attention:

- **Null and omitted fields:** in partial-update APIs, omitting a field can mean "keep unchanged," while sending `null` can mean "clear the value." Naive mapping can erase this distinction.
- **Money and quantities:** precision, currency/units, and rounding rules must be preserved; never convert money carelessly to `double`.
- **Time:** time zones and the distinction between an instant and a calendar date must be consistent.
- **Enums and statuses:** storage names or values do not necessarily match public API codes.
- **ORM relationships:** accessing lazy properties during mapping can trigger extra queries, even causing an N+1 query problem when iterating over entities.

Mapping is therefore not mere property copying. It is the translation between two contracts and must be designed and tested according to data semantics.

### 3.3. Mapping Example at Boundaries

Suppose an API receives an order-creation request. The controller converts the request DTO into a command understood by the use case. The application service invokes business logic and returns the result as a response DTO:

```java
public record CreateOrderLineRequest(
        String productId,
        int quantity
) {}

public record CreateOrderRequest(
        List<CreateOrderLineRequest> lines
) {}

public record CreateOrderLine(
        ProductId productId,
        int quantity
) {}

public record CreateOrderCommand(
        List<CreateOrderLine> lines
) {}

@RestController
@RequestMapping("/orders")
class OrderController {
    private final CreateOrderUseCase createOrder;
    private final OrderHttpMapper mapper;

    OrderController(CreateOrderUseCase createOrder, OrderHttpMapper mapper) {
        this.createOrder = createOrder;
        this.mapper = mapper;
    }

    @PostMapping
    OrderResponse create(@RequestBody CreateOrderRequest request) {
        Order order = createOrder.handle(mapper.toCommand(request));
        return mapper.toResponse(order);
    }
}
```

Mappers can be written by hand or generated with a library like MapStruct. Either way, conversion rules must still be reviewed: quantities must be positive, product codes must be converted into the proper identifier type, and responses should only contain fields allowed to be exposed. Syntax and structural checks can live at the HTTP boundary; rules such as "an order must have at least one line" or "quantities must satisfy business validity" must be enforced in application/domain so they do not depend on a specific protocol.

At the persistence boundary, the adapter can map the domain model to a JPA entity and map the saved result back into the model used by the business layer:

```java
@Repository
class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository jpaRepository;
    private final OrderPersistenceMapper mapper;

    JpaOrderRepository(
            SpringDataOrderRepository jpaRepository,
            OrderPersistenceMapper mapper
    ) {
        this.jpaRepository = jpaRepository;
        this.mapper = mapper;
    }

    @Override
    public Order save(Order order) {
        OrderJpaEntity entity = mapper.toEntity(order);
        OrderJpaEntity saved = jpaRepository.save(entity);
        return mapper.toDomain(saved);
    }
}
```

This example illustrates an architectural choice, not a mandatory rule for every project. In a small CRUD application with few rules and little likelihood of independent change, using the entity as an internal model can be reasonable. When the domain has its own behavior, multiple data sources, or an API that must remain stable across schema changes, separating models usually pays off more clearly.

### 3.4. Choosing a Mapping Strategy

Three approaches are common:

1. **Manual mapping:** rules are easy to inspect and convenient when transformations are conditional or have complex semantics. The downside is repetitive code when field counts grow large.
2. **Generated mappers:** reduce boilerplate and catch some mismatches at compile time. Special fields need explicit configuration to avoid letting auto-generated mapping hide important conversions.
3. **Sharing one model:** reduces conversions and type counts. This fits when boundaries genuinely share the same semantics and lifecycle; it increases coupling if sides need to evolve independently.

Place each mapper at the boundary it translates. An HTTP mapper should not decide how an entity is stored; a persistence mapper should not hold pricing rules or ordering permissions. This placement gives every translation a clear owner.

## 4. Coordinating Changes Across Multiple Layers

A new requirement often touches several parts, but not every requirement needs edits in every layer. The scope of change depends on where affected decisions live.

### 4.1. Identifying the Kind of Change

Suppose the product needs to add delivery instructions to orders. Different scenarios can arise:

- If an existing field only needs to be shown in the response, changes may sit mainly in the API contract and response mapper.
- If users can enter instructions when creating an order, the request DTO, command, and application flow may need updates.
- If instructions must be stored long-term, the persistence model and database schema also need changes.
- If instructions have limits or business rules, the domain model must protect those invariants.

Do not automatically add the same field to every class simply because classes have matching names. Follow the data and determine which places actually need to know that information. A layer should only change when its responsibility or contract is genuinely affected.

### 4.2. Keeping Contracts Stable and Managing Dependencies

Coordinating changes is easier when each layer depends on contracts tailored to its responsibility. Presentation can depend on use cases or application contracts; application calls needed abstractions; persistence adapters implement repository contracts. When the schema changes while repository and domain contracts stay unchanged, edits can be isolated to the adapter and migration.

Conversely, if the controller depends directly on a JPA entity, a relationship or column-name change can spill into the API. If domain depends on a specific Spring Data repository, switching storage technology impacts business logic. The purpose of boundaries is to restrict such propagation.

For APIs consumed by multiple clients, backward compatibility must be considered. Adding optional fields is usually less risky than renaming or changing the meaning of existing fields. Breaking contract changes may require API versioning, a deprecation window, or a client rollout plan. For schemas, migrations must be ordered for safe deployment, especially when old and new application versions can run concurrently for a period.

### 4.3. Coordinating Across People and Teams

When multiple people work on different layers, clear contracts reduce conflicts. The API team needs to agree on request/response structures; the business team needs to agree on command meanings and rules; the data team needs to agree on migrations and storage layout. These decisions should be captured in types, contract documentation, examples, and tests rather than informal conversations alone.

There is no need to impose heavy approval processes for every minor edit. Coordination effort should match impact scope: an internal mapper can be updated by one person; changing a public API or shared schema requires notice and coordinated rollout.

## 5. Testing to Control the Cost of Change

Layered architecture only helps when boundaries make verifying behavior easier. Tests should be placed where discrepancies can be caught at reasonable cost:

- **Domain unit tests:** verify invariants and business rules without starting Spring or connecting to a database.
- **Application service unit tests:** verify orchestration order, outcomes, and handling of cases such as missing data or unmet preconditions.
- **Mapper tests:** needed when there is conversion logic, optional fields, enums, money, time, or nested structures. Simple field-copying mappers can be covered alongside contract tests instead of maintaining duplicate test suites.
- **Adapter/repository integration tests:** verify queries, ORM mapping, transactions, and migrations against an appropriate database.
- **Contract or web-layer tests:** verify request/response payloads, status codes, validation, and API compatibility.

For example, a mapper unit test should verify meaningful cases rather than merely asserting that the method returns an object:

```java
@Test
void mapsEachRequestedLineToApplicationCommand() {
    var request = new CreateOrderRequest(List.of(
            new CreateOrderLineRequest("P-100", 2),
            new CreateOrderLineRequest("P-200", 1)
    ));

    var command = mapper.toCommand(request);

    assertEquals(2, command.lines().size());
    assertEquals(new ProductId("P-100"), command.lines().get(0).productId());
    assertEquals(2, command.lines().get(0).quantity());
}
```

This test is useful if the mapper could drop lines, swap IDs, or misread quantities. If mapping is trivial assignment, the value of a standalone test may be low; prioritize testing behavior at public boundaries and high-risk rules.

When a change spans multiple layers, tests at boundaries help pinpoint whether a failure lies in conversion, orchestration, business logic, or storage. Avoid writing tests that simply assert every getter/setter call; such tests tightly lock in implementation details without protecting important behavior.

## 6. When Should You Accept Extra Layers and Models?

Separating layers and mapping is usually worthwhile when one or more of the following hold:

- Parts have different reasons to change—for instance, the API changes frequently while business rules need to remain stable.
- Multiple interfaces share one use case, such as a REST API, background jobs, and an admin UI.
- Business logic has rules or states complex enough to warrant a dedicated model.
- Storage layout is likely to change or needs to be isolated from the rest of the system.
- Multiple teams develop concurrently and need clear contracts to work independently.
- Security requirements dictate that public data be controlled differently from internal data.

Keeping a simpler structure can be more suitable when the application is small, mostly CRUD, has few rules, exposes one interface, and data models share the same lifecycle. In that case, controller, service, and repository may already suffice; there is no need to add interfaces, commands, domain objects, and mappers for every operation if they merely repeat the same structure.

You can use these questions when deciding whether to add a layer or model:

1. Which decision, rule, or contract does this class own?
2. If this class were removed, which responsibilities would be mixed or depend in the wrong direction?
3. Does the new data model have different semantics or lifecycle from existing models?
4. Are the mapping and testing costs offset by change isolation?
5. Is there evidence of a need for substitution, reuse, or independent coordination, or is this just speculative scaffolding?

Without concrete benefit, start with a small structure and split further when responsibilities or change pressure emerge. Where clear boundaries already exist, do not merge them just to reduce file count.

## 7. Key Takeaways

- Every intermediate layer needs a clear enough responsibility or contract to justify its reading, invocation, and maintenance cost.
- Calls between classes in the same JVM are usually cheap; duplicate queries, unnecessary object allocations, and network boundaries are the cost sources worth measuring carefully.
- DTOs, commands, domain models, and entities can differ because they serve different contracts. Creating all of them for every application is not mandatory.
- Mapping is semantic translation; pay attention to nulls, money, time, enums, and ORM relationships.
- When requirements change, update only the layers whose responsibility or contract is affected; keep dependencies routed through stable contracts to limit propagation scope.
- Choose the degree of layering based on business complexity, number of interfaces, data lifecycles, coordination scale, and actual operational cost.
