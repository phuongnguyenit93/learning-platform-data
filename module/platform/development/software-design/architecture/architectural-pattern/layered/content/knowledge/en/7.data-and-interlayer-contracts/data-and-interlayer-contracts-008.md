# Evolving contracts and maintaining compatibility without cascading changes

*Chapter: Data and contracts between layers*

This lesson belongs to the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, with the goal of **Learning how to organize software using layered architecture**. In layered architecture, layers exchange data through contracts such as Java interfaces, DTOs, result types, events, or storage schemas. A contract describes what one side provides and what the other side is allowed to expect. When business requirements change, contracts may also need to change; the challenge is doing so without forcing every layer, client, or integration component to be modified simultaneously.

A good contract creates a stable boundary around data semantics. Controllers can change how they receive HTTP, databases can change schemas, or the domain model can be reorganized while consumers of the contract keep working. This stability does not mean contracts never change. It means changes are evaluated for impact, translated at appropriate boundaries, and rolled out in a controlled sequence.

## 1. What is an interlayer contract?

A contract is the set of guarantees a provider commits to and a consumer relies on. It is more than a list of field names. Depending on the boundary, a contract may include:

- **Structure:** field names, data types, formats, and relationships among elements.
- **Semantics:** what a field represents, units of measurement, rounding rules, and accepted states.
- **Constraints:** which fields are required, which may be omitted or take null values.
- **Behavior:** success outcomes, possible errors, processing order, and guaranteed side effects.
- **Compatibility:** how existing consumers will react when new fields or values appear.

For example, `OrderRepository.findById(OrderId)` is a contract between the application layer and the data access layer. It tells callers to look up an order by identifier and receive a result that may not exist. The HTTP contract `GET /api/orders/{id}` describes how clients send requests and the response structure. Both contracts may talk about an order, yet they serve different caller groups.

Distinguish contracts from implementations. A contract can be implemented with JPA or JDBC; the same API can be served by a Spring Boot application or a gateway. If callers must know which implementation is used to understand the data, the boundary is leaking too many details.

## 2. Why do changes often cascade?

Changes cascade when multiple components depend on an unprotected structure or implementation detail. For instance, if the controller, application service, domain model, and repository all share a single JPA entity, renaming a column or splitting a relationship can force multiple layers to change along with it. If clients depend on Java exception names or exact error message wording, an internal change can also break clients.

Common causes:

- Using the same class for HTTP requests, domain models, JPA entities, and responses.
- Passing framework types such as `Page`, `EntityManager`, or JPA entities across multiple layers.
- Letting clients depend on class names, field ordering, or unguaranteed error messages.
- Changing a field's meaning without renaming it or versioning the contract.
- Failing to identify who owns a contract and who needs to be notified when it changes.

The diagram below illustrates how adapters and mappers contain changes at boundaries:

```mermaid
flowchart LR
    A["HTTP client"] --> B["Request DTO"]
    B --> C["Controller / Mapper"]
    C --> D["Application contract"]
    D --> E["Domain model"]
    D --> F["Repository port"]
    F --> G["Persistence adapter"]
    G --> H[("Database")]
    E --> C
    C --> I["Response DTO"]
    I --> A
```

Data types at each boundary can differ. Controllers convert requests into application commands; storage adapters convert models into persistence models; response mappers select exposed data. When the database schema changes, the adapter can absorb most of the impact. When the JSON API changes, the presentation layer handles the conversion without forcing the domain model to carry HTTP field names.

There is no need to create a new class for every data type. The goal is to establish boundaries where two sides have different reasons to change or different guarantees.

## 3. Distinguishing compatible changes from breaking changes

A backward-compatible change allows existing consumers to keep functioning under the previous contract. A breaking change prevents older callers from satisfying the new contract, or causes older data to be interpreted differently.

Compatibility must be evaluated by boundary type:

| Boundary | Typically lower-risk changes | Typically breaking-risk changes |
|---|---|---|
| Java interface | Adding a `default` method with suitable behavior | Removing/changing method signatures; adding abstract methods so old implementations fail to compile |
| JSON response | Adding optional fields if clients ignore unknown fields | Removing/renaming fields or changing data types |
| JSON request | Adding optional fields with safe defaults | Adding required fields that old clients do not send |
| Enum | Clients handle unknown values | Clients assume the value set is fixed |
| Event/message | Adding optional attributes old consumers can ignore | Changing meaning, removing attributes, or altering structure consumers read |
| Database schema | Adding nullable columns during transition | Dropping/renaming columns while old application versions are still running |

The assessments in this table depend on actual implementations. For instance, adding a field to a JSON response is usually compatible if clients ignore unknown fields. A client using a strict decoder may reject JSON with new fields. Similarly, adding an enum value may not break a JSON parser, yet can cause a client's `switch` branch or handling logic to fail.

Therefore, do not conclude that "merely adding fields is always safe." Identify which callers use the contract and check how they handle unknown data, missing data, and null values.

## 4. Small changes that can alter semantics

A change can preserve structure yet still break a contract because data semantics changed.

For example, an `amount` field originally meant monetary amount in VND, and is later changed to units of thousands of VND while keeping the name and `BigDecimal` type. The source code compiles and JSON stays valid, yet clients display monetary values off by a factor of one thousand.

Changes to examine carefully:

- **Units:** seconds vs. milliseconds, meters vs. kilometers, VND vs. USD.
- **Precision:** decimal places, rounding behavior, value limits.
- **Null and absence:** does omitting a field mean keep unchanged, clear the value, or use a default?
- **States:** does `CANCELLED` mean customer-cancelled, system-cancelled, or provider-rejected?
- **Ordering:** is a list guaranteed to be sorted chronologically or not?
- **Time:** time zones, formats, and the meaning of created/updated timestamps.
- **Errors:** do HTTP statuses, error codes, and retry conditions change?

For update requests, distinguish omitted fields from fields sent as `null`. For example, when updating a profile, omitting `phone` may mean keeping the existing phone number; sending `phone: null` may mean deleting the phone number. If the contract does not define this clearly, client and server easily misunderstand each other.

Do not repurpose an old field's meaning just to avoid adding a new field. If the new meaning differs significantly, introduce a new field or a new contract version with a transition plan.

## 5. Using DTOs and mappers to isolate changes

A DTO (Data Transfer Object) is a data type used to exchange data across a boundary. Request DTOs, response DTOs, application service commands, and persistence entities can have different structures because they serve different purposes.

For example, an order creation API accepts customer info and order lines:

```java
public record CreateOrderRequest(
        UUID customerId,
        List<CreateOrderLineRequest> items,
        String customerNote) {
}

public record CreateOrderLineRequest(
        String productCode,
        int quantity) {
}
```

The application service can receive a command converted and validated at the use case level:

```java
public record CreateOrderCommand(
        CustomerId customerId,
        List<RequestedOrderLine> items,
        Optional<String> customerNote) {
}
```

The response DTO can expose a separate set of fields:

```java
public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total,
        String currency) {
}
```

The controller or mapper is responsible for conversion:

```java
@PostMapping("/api/orders")
public ResponseEntity<OrderResponse> create(
        @Valid @RequestBody CreateOrderRequest request) {

    CreateOrderCommand command = requestMapper.toCommand(request);
    Order order = createOrderService.execute(command);
    OrderResponse response = orderMapper.toResponse(order);

    return ResponseEntity.status(HttpStatus.CREATED).body(response);
}
```

This is an illustrative example; exact representations of optional fields and validation depend on Jackson configuration, Bean Validation, and the project's API conventions. The key point is that mappers convert data between contracts. If the API renames `customerNote` to `note`, the change can be handled in the request DTO and mapper without renaming properties in the domain model.

Separating DTOs has costs: extra mapping code, types, and tests. For small applications, sharing a single type can be reasonable if parties genuinely share the same lifecycle and semantics. Once the API, domain, and schema begin changing independently, separate DTOs help bound the blast radius.

## 6. Evolving JSON contracts safely

Suppose the API initially returns:

```json
{
  "id": "a2f4",
  "status": "CONFIRMED",
  "total": 250000
}
```

Later the product needs to display the currency. A `currency` field can be added:

```json
{
  "id": "a2f4",
  "status": "CONFIRMED",
  "total": 250000,
  "currency": "VND"
}
```

This is usually compatible with old clients if clients ignore new fields. New clients can use the field when provided by the server. If the server must support old clients during a transition, clearly specify default values or behavior when the field is missing.

Conversely, the following changes risk breaking clients:

- Changing `total` from a number to a currency-formatted string.
- Renaming `status` to `orderStatus` and immediately removing the old field.
- Requiring clients to send `currency` in requests when old clients do not yet know about it.
- Removing enum values that clients still handle.
- Changing `total` from pre-discount subtotal to post-discount total without clarifying semantics.

A safe evolution workflow typically includes:

1. Identify active clients and versions using the contract.
2. Add the new field with clear semantics; preserve old handling during transition if needed.
3. Deploy servers capable of reading both old and new formats, or servers continuing to emit old fields alongside new ones.
4. Update and release clients to use the new field.
5. Monitor usage of the old field and remove it only once necessary callers have migrated.
6. Communicate deprecation timelines and provide migration guidance.

For enum fields, clients should have a branch handling unknown values or a safe default fallback. Never assume a list of states will never expand. For sensitive data or operations with side effects, the fallback branch should reject or transition to a safe handling state rather than guessing meaning.

## 7. Versioning when changes cannot remain compatible

Not every change can be rolled out additively. If semantics, structure, or behavior change substantially, a new contract version may be needed.

An API can use path-based versioning:

```text
/api/v1/orders
/api/v2/orders
```

Or use content negotiation via headers. Each approach has trade-offs regarding routing, documentation, caching, and how clients choose versions. A project should adopt one consistent convention and define support lifetimes for each version.

There is no need to create a new version for every minor change. If adding a compatible optional field, you can keep the same version and update documentation. A new version makes sense when old clients cannot correctly interpret the new contract or when semantic changes cannot safely coexist side-by-side.

Within an internal application, a Java contract between two modules can be modified in a single release if both modules are deployed together. However, if modules have independent release cadences, or are consumed by external plugins or libraries, compatibility must be managed much more strictly. Caller scope and simultaneous deployability determine the required level of versioning.

## 8. Evolving database schemas with expand-contract

Database schemas are also contracts, especially when multiple application versions or services access the data simultaneously. Renaming or dropping a column immediately can break older application versions still running.

Suppose column `customer_name` needs to be renamed to `display_name`. An expand-contract workflow might proceed as:

```mermaid
flowchart TD
    A["1. Expand: add display_name column"] --> B["2. Deploy code reading/writing both columns compatibly"]
    B --> C["3. Backfill historical data into display_name"]
    C --> D["4. Switch code to read/write only display_name"]
    D --> E["5. Confirm no callers use customer_name"]
    E --> F["6. Contract: drop customer_name in a later release"]
```

This strategy creates a transition window during which the new schema and application remain compatible with older application instances. Read/write ordering and concurrent updates during the transition must be designed accurately. Backfills should be idempotent and include progress tracking.

General steps:

- **Expand:** add new structures while old code still works, such as nullable columns or new tables.
- **Compatible deploy:** release application code that works with both pre- and post-expansion schemas.
- **Backfill:** migrate existing data, verifying counts and integrity.
- **Switch:** shift reads and writes exclusively to the new structure.
- **Contract:** only after verifying no legacy callers remain, drop the old structure.

Not every migration requires all steps. Yet when multiple instances, rolling deployments, or multiple applications access a schema, treat the schema as a shared contract. Breaking migrations should be split into independently deployable, recoverable phases.

## 9. Contracts for messages and events

Layers or services can also exchange data via message queues or event buses. An event such as `OrderConfirmed` might be consumed to update inventory, send notifications, or build reports.

Example:

```json
{
  "eventId": "evt-801",
  "eventType": "OrderConfirmed",
  "occurredAt": "2026-11-24T10:30:00Z",
  "orderId": "a2f4",
  "customerId": "c901"
}
```

Events are public data to consumers. When adding new attributes, old consumers must ignore unknown fields or the schema must be governed under agreed compatibility rules. Do not change the meaning of `occurredAt` from confirmation time to message publish time while keeping the same name.

Helpful principles:

- Name events after business facts that occurred, such as `OrderConfirmed`, rather than commands like `ConfirmOrder`.
- Document schema versions or compatibility rules if the system manages multiple producers/consumers.
- Consumers should handle duplicate messages idempotently when the system provides at-least-once delivery.
- Avoid putting JPA entities or internal objects into payloads; events should be independent contracts.
- Do not remove fields or alter semantics without a migration path for consumers.

Events are immutable in the sense of facts that happened: if business information changes later, emit a new event rather than retroactively altering the meaning of old events. Specific event management practices also depend on storage, replay, and integration needs.

## 10. Testing contract compatibility

Contract tests verify that providers and consumers share the same understanding of an interface. They can cover schema checks, API tests, inter-module interface tests, or message tests.

A practical strategy includes:

| Test | Question to answer |
|---|---|
| Provider contract test | Does the server return the committed status, fields, types, and semantics? |
| Consumer contract test | Does the client rely only on the parts of the contract it genuinely needs? |
| Compatibility test | Are new payloads accepted by older clients per specifications? |
| Integration test | Do adapters, mappers, and persistence collaborate properly? |
| Migration test | Does the post-migration schema preserve and migrate data accurately? |

Example testing JSON responses with MockMvc:

```java
mockMvc.perform(get("/api/orders/{id}", orderId))
        .andExpect(status().isOk())
        .andExpect(jsonPath("$.id").value(orderId.toString()))
        .andExpect(jsonPath("$.status").value("CONFIRMED"))
        .andExpect(jsonPath("$.total").isNumber());
```

This test verifies the fields the client relies on. If `currency` is added to the contract, add tests for new clients and verify whether old clients accept the new payload under actual configuration. In multi-consumer systems, consumer-driven contract testing can capture each consumer's expectations and verify the provider still satisfies them.

Tests do not replace documentation. OpenAPI specs, JSON Schemas, or event docs should explicitly state required fields, optional fields, nullability, enums, units, and error codes. Automated checks can catch many discrepancies before release.

## 11. Workflow for changing contracts without cascading

When a contract needs to change, follow these steps:

1. **Identify boundaries and callers:** who provides, who consumes, and how many versions are running?
2. **Describe the change:** which fields are added, removed, or reinterpreted; what happens to existing data?
3. **Evaluate compatibility:** can old callers read/write the new payload? Are there implicit dependencies?
4. **Choose the translation point:** DTO mapper, adapter, anti-corruption layer, or API version.
5. **Plan the rollout sequence:** deployment order for providers, consumers, migrations, and deprecation dates.
6. **Test and observe:** contract tests, integration tests, usage logs, and compatibility error alerts.
7. **Retire legacy parts safely:** remove old fields, methods, or schemas only after required callers have migrated.

An adapter or anti-corruption layer can translate between external and internal models. For example, a payment provider uses the status `SETTLED`, whereas the application's domain uses `PAID`. The adapter maps the external status into the internal concept. If the provider renames its status, the change is contained inside the adapter instead of cascading across the domain model.

Not every change needs a dedicated adapter or a new API version. An internal change can be deployed synchronously if there is only one caller and both sides ship in the same release. Choose the level of protection proportional to caller count, release cadence, and the consequences of breaking the contract.

## 12. Principles to uphold

Contracts between layers can evolve without cascading changes when the team clarifies each boundary's responsibilities and controls how data crosses those boundaries. Core principles:

- Design contracts around caller needs without exposing implementation details.
- Keep structure and semantics stable; treat unit, nullability, status, and error changes as contract changes.
- Use DTOs and mappers when sides have different reasons to change.
- Prefer additive changes with safe defaults when old clients must remain supported.
- Use versioning or expand-contract workflows for breaking changes.
- Test contracts on both provider and consumer sides, especially when multiple teams release independently.
- Remove legacy contracts only after confirming callers have migrated.

Good design does not prevent software from changing. It localizes changes, allows step-by-step rollout, and verifies compatibility with tests. When each layer depends on an appropriate contract rather than another layer's internal structure, the system can grow without forcing every component to change at once.
