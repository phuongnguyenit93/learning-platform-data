# Model Reduced to a Database Entity

In an MVC application, a common mistake is treating the Model as merely a collection of classes mapped to database tables. Each table gets an Entity, each Entity has getters/setters, the Controller receives the Entity from a form, the Service updates the fields, and the Repository saves it. This approach can work for simple CRUD, but as business rules, interface types, and security requirements grow, the application model gradually becomes dominated by storage structure.

A database entity describes how data is stored. The application's Model must also express the meaning of the data, valid behaviors, states, relationships, and how information is presented to each user. If there are only ORM Entities, rules tend to drift into Controllers or Services, APIs inadvertently expose table structures, sensitive data becomes vulnerable to binding/serialization issues, and schema changes can directly break the UI.

This lesson analyzes why reducing the Model to a database entity is problematic, identifies common symptoms, and shows how to reorganize models by responsibility. The focus is on maintaining clear boundaries between business logic, persistence, and presentation without mechanically multiplying classes.

## 1. Objectives

After this lesson, you will be able to:

- Explain why the Model in MVC is broader than an ORM entity or database table.
- Distinguish among Domain Model, Persistence Entity, Request DTO, Response DTO, and View Model.
- Recognize signs of schema-first design and an Anemic Domain Model.
- Analyze risks when binding requests directly into a JPA Entity.
- Prevent data exposure and serialization bugs caused by ORM relationships.
- Place behaviors and invariants in the right locations.
- Separate read models from write models when display needs differ from write logic.
- Choose a level of mapping proportional to application complexity.
- Refactor a CRUD Controller operating directly on database entities.

## 2. Model in MVC Is Not Synonymous with Database Entity

In MVC, the Model represents the data and state that the application works with, including business-related rules and behaviors. In Spring MVC, `org.springframework.ui.Model` is a specific abstraction for the Controller to pass attributes to the View. It is not the Domain Model. The same word "Model" can refer to different things, so context must be clarified during design.

| Model Type | Responsibility | Example |
|---|---|---|
| Domain Model | Express business concepts, behaviors, and invariants | `Order`, `Money`, `OrderLine` |
| Persistence Entity | Represent data according to how the ORM stores/reads it | `OrderJpaEntity` |
| Request DTO / Form | Receive data according to the input contract | `CreateOrderRequest` |
| Response DTO | Return data via API | `OrderResponse` |
| View Model | Prepare data for a specific screen | `OrderDetailView` |
| Query / Read Model | Optimize data for reading and searching | `OrderSummaryRow` |
| Spring MVC Model | Pass attributes from Controller to template | `model.addAttribute(...)` |

A single class can take on multiple roles in a small application, yet those roles remain distinct in purpose. When one class begins having to satisfy multiple contracts simultaneously, that is a sign to consider splitting the models.

### 2.1. Business Models Answer Different Questions Than Storage Models

Suppose the business has the concept of an order:

- An order can only be confirmed when it has at least one line item.
- A confirmed order cannot have its prices arbitrarily edited.
- A delivered order cannot be cancelled through the normal workflow.
- The total amount must be calculated from line items, taxes, and discounts according to policy.

The Domain Model must express those rules.

A database entity might contain columns like `id`, `customer_id`, `status`, `total_amount`, `created_at`, `updated_at`, and `version`. Those columns tell you how the data is stored. They do not fully describe the behaviors of confirming, cancelling, or calculating totals. The `status` column is just a value; state transition rules must be protected where business semantics live.

## 3. Signs the Model Is Being Reduced to a Database Entity

One or more of the following symptoms often appear when models are designed around the schema.

### 3.1. One-to-One Table-to-Class Mapping with Only Getters/Setters

Classes contain only fields, getters, setters, and ORM annotations. Services perform all calculations and state transitions.

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    private UUID customerId;
    private String shippingAddress;
    private String status;
    private BigDecimal totalAmount;

    public String getShippingAddress() {
        return shippingAddress;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }

    public void setShippingAddress(String shippingAddress) {
        this.shippingAddress = shippingAddress;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

This class does not express what an order can do. Any code holding a reference to the entity can call a setter and put it into an invalid state.

### 3.2. Controller Knows Column Names and Updates State Directly

If the Controller sets `status = "CONFIRMED"` itself or calculates `totalAmount`, the UI knows too much about how business data is stored.

### 3.3. Forms and APIs Use the Entity Directly

A profile edit form might bind straight to a JPA Entity. When a new field is added to the entity, that field can unintentionally become data the client is allowed to submit. This is an over-posting/mass assignment risk.

### 3.4. API Responses Serialize the Entire ORM Object Graph

An entity may have bidirectional relationships such as `Order -> Customer -> Orders`. Direct serialization can cause infinite loops, trigger lazy relationships, cause N+1 queries, or leak internal fields.

### 3.5. Schema Changes Force UI Changes

Adding, renaming, or normalizing a technical column can break forms and responses because the exact same class is being used across all layers.

### 3.6. Rules Are Duplicated Across Multiple Entry Points

An HTML Controller, a REST Controller, and a background job check states or calculate prices on their own. Because there is no business model protecting the rules, each entry point can produce different results.

### 3.7. Tests Must Boot the Database to Verify Simple Rules

If testing that an empty order cannot be confirmed requires starting the full Spring context and database, business logic may be too tightly coupled to persistence.

## 4. Why Does This Design Cause Problems?

### 4.1. The Database Becomes the Language of the Application

Schemas are created for efficient storage and data integrity. They may contain foreign keys, audit columns, status codes, technical flags, or normalized tables. Users and business stakeholders do not necessarily think in those terms.

If class names and method names merely mirror tables and columns, the code talks about how things are stored rather than what behaviors the system must perform.

For example, `updateOrderStatus(String status)` describes writing a value. `confirm()` expresses a business action and can enforce confirmation preconditions.

### 4.2. Invariants Have No Clear Owner

If anywhere in the codebase can change `status`, `totalAmount`, or `quantity`, rules become scattered. One update flow might check before writing; another might forget. When a rule changes, the team has to hunt down every place that implemented it manually.

### 4.3. The UI Is Locked to the Schema

A form might only need a display name and a few editable fields. An API might need a stable contract for clients. An admin screen might need aggregated information. Meanwhile, the database entity contains columns for storage purposes.

Using the same class for all of them causes changes in one concern to impact all others.

### 4.4. Increased Security Risks

Entities often contain fields that should neither be accepted from clients nor returned externally. With direct binding and serialization, adding a field can expand the attack surface without any visible change in the Controller.

### 4.5. ORM Dependencies Leak into Business Logic

Lazy loading, proxies, transactions, annotations, and lifecycle callbacks can affect how objects behave. If the Domain Model depends on these details, testing or changing persistence becomes harder.

### 4.6. Performance Becomes Hard to Control

Serializing an entity graph can trigger numerous queries. A screen might need only three fields, yet the application loads `Customer`, `Items`, `Payments`, and `AuditHistory` relationships. Query models or projections help load only the data needed for reading.

## 5. A Flawed Example: Binding a JPA Entity Directly

Suppose an endpoint allows updating the shipping address. A risky implementation:

~~~java
@PostMapping("/orders/{id}")
public String update(
        @PathVariable UUID id,
        @ModelAttribute OrderEntity form) {

    OrderEntity order = orderRepository.findById(id)
        .orElseThrow();

    order.setShippingAddress(form.getShippingAddress());
    order.setStatus(form.getStatus());
    order.setTotalAmount(form.getTotalAmount());

    orderRepository.save(order);
    return "redirect:/orders/" + id;
}
~~~

Problems:

- `form` is constructed from the request and has the exact same structure as the entity.
- The client can submit `status` or `totalAmount`.
- The Controller itself has to know which fields are allowed to be edited.
- There is no defined domain behavior when the address changes.
- Adding a field to the entity can introduce additional bindable fields.
- There is no distinction between client-proposed data and server-verified data.

Checking forbidden fields only via a blocklist is fragile. When adding a new attribute, developers may forget to update the list.

## 6. Separating the Input Contract from the Persistence Entity

A Request DTO explicitly defines what the client is permitted to send:

~~~java
public record ChangeShippingAddressRequest(
    @NotBlank String recipientName,
    @NotBlank String phoneNumber,
    @NotBlank String addressLine,
    @NotBlank String city
) {}
~~~

The Controller receives the DTO and calls the application use case:

~~~java
@PostMapping("/orders/{id}/shipping-address")
public String changeAddress(
        @PathVariable UUID id,
        @Valid @ModelAttribute ChangeShippingAddressRequest request) {

    changeShippingAddress.handle(
        new ChangeShippingAddressCommand(
            new OrderId(id),
            request.recipientName(),
            request.phoneNumber(),
            request.addressLine(),
            request.city()
        )
    );

    return "redirect:/orders/" + id;
}
~~~

The Application Service loads the aggregate and invokes its behavior:

~~~java
public class ChangeShippingAddressService {
    private final OrderRepository orders;

    public ChangeShippingAddressService(OrderRepository orders) {
        this.orders = orders;
    }

    public void handle(ChangeShippingAddressCommand command) {
        Order order = orders.findById(command.orderId())
            .orElseThrow(OrderNotFoundException::new);

        ShippingAddress address = new ShippingAddress(
            command.recipientName(),
            command.phoneNumber(),
            command.addressLine(),
            command.city()
        );

        order.changeShippingAddress(address);
        orders.save(order);
    }
}
~~~

The Domain Model protects the rule itself:

~~~java
public void changeShippingAddress(ShippingAddress address) {
    Objects.requireNonNull(address);

    if (status != OrderStatus.DRAFT
            && status != OrderStatus.CONFIRMED) {
        throw new OrderRuleViolation(
            "Shipping address cannot be changed in this state"
        );
    }

    this.shippingAddress = address;
}
~~~

This snippet is part of the `Order` Aggregate's behavior: `Order` owns the `shippingAddress` field of type `ShippingAddress` and only permits changes when in an appropriate state.

As a result, a client cannot alter the status or total amount merely by adding fields to the request. The DTO acts as an allowlist for input data; the Domain Model decides whether the action is valid.

The example above assumes types such as `OrderId`, `OrderRepository`, `ShippingAddress`, commands, and exceptions are already defined. In a real system, phone numbers and addresses must be normalized according to business rules, and permission to edit the order must be checked in an application policy.

## 7. Separating the Domain Model from the Persistence Entity When Needed

The Persistence Entity is an adapter for the storage model. It can use JPA annotations, ORM relationships, version fields, and database-oriented columns.

~~~java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(name = "status", nullable = false)
    private String status;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    protected OrderJpaEntity() {}

    public UUID getId() { return id; }
    public void setId(UUID id) { this.id = id; }
    public UUID getCustomerId() { return customerId; }
    public void setCustomerId(UUID customerId) { this.customerId = customerId; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public BigDecimal getTotalAmount() { return totalAmount; }
    public void setTotalAmount(BigDecimal totalAmount) {
        this.totalAmount = totalAmount;
    }
}
~~~

The Domain Model can focus on behavior:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private OrderStatus status;
    private Money total;

    private Order(
            OrderId id,
            CustomerId customerId,
            OrderStatus status,
            Money total) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.total = total;
    }

    public static Order reconstitute(
            OrderId id,
            CustomerId customerId,
            OrderStatus status,
            Money total) {
        return new Order(id, customerId, status, total);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new OrderRuleViolation(
                "Only a draft order can be confirmed"
            );
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public OrderStatus status() {
        return status;
    }

    public Money total() {
        return total;
    }
}
~~~

The example snippets use domain types such as `OrderId`, `CustomerId`, `Money`, `OrderStatus`, and `OrderRuleViolation`. `Money` provides `amount()` for the adapter to read the stored value; imports are omitted to focus on the boundary between the two models.

The persistence adapter translates between the two models:

~~~java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {}

@Component
public class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository data;

    public JpaOrderRepository(SpringDataOrderRepository data) {
        this.data = data;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return data.findById(id.value())
            .map(this::toDomain);
    }

    @Override
    public void save(Order order) {
        data.save(toEntity(order));
    }

    private Order toDomain(OrderJpaEntity entity) {
        return Order.reconstitute(
            new OrderId(entity.getId()),
            new CustomerId(entity.getCustomerId()),
            OrderStatus.valueOf(entity.getStatus()),
            new Money(entity.getTotalAmount(), Currency.getInstance("VND"))
        );
    }

    private OrderJpaEntity toEntity(Order order) {
        OrderJpaEntity entity = new OrderJpaEntity();
        entity.setId(order.id().value());
        entity.setCustomerId(order.customerId().value());
        entity.setStatus(order.status().name());
        entity.setTotalAmount(order.total().amount());
        return entity;
    }
}
~~~

This is an illustrative example; the `reconstitute` factory belongs to the Domain Model, while getters/setters and the Spring Data repository belong to the persistence adapter. The example omits optimistic locking to focus on the model boundary; systems with concurrent updates need a `version` field or appropriate locking mechanism and must map conflicts into clear outcomes.

Separating into two classes is not always necessary. For a small CRUD application with few rules, using a single class can be a reasonable choice. Splitting is worthwhile when the domain has behavior, the schema changes independently of business logic, multiple interfaces share the same rules, or the ORM makes the model hard to control.

## 8. Domain Model Is Not View Model

A Domain Model expresses business meaning; a View Model is designed around display needs. An order detail screen might require:

- Formatted order number.
- Customer name.
- Status label in the UI language.
- Formatted total amount.
- Line items and quantities.
- Actions the current user is permitted to perform.

A View Model can be defined as:

~~~java
public record OrderDetailView(
    String orderNumber,
    String customerName,
    String statusLabel,
    String formattedTotal,
    List<OrderLineView> lines,
    boolean canCancel
) {}
~~~

A View Model does not need to mirror the structure of the Domain Model. It can combine data from multiple aggregates or read services, and can contain fields purely for display.

Do not put `formattedTotal` into the Domain Model because formatting depends on locale and the UI. The domain holds `Money`; a presenter or mapper converts it into a string according to the appropriate language and format.

### 8.1. Display Data Is Not Business State

The `canCancel` field in the View Model can be computed from a policy so the UI can show or hide a button. This is only a UX hint. The Application Service must still check permissions and the Domain Model must still check state when receiving a cancel command.

## 9. Read Model and Write Model Can Differ

A list query often needs aggregated data, whereas an update operation needs a behavioral aggregate. Forcing both to use the same entity graph can cause over-fetching and complex mapping.

Example read model:

~~~java
public record OrderSummaryRow(
    UUID orderId,
    String customerName,
    String status,
    BigDecimal totalAmount,
    Instant createdAt
) {}
~~~

A query service can use projections directly:

~~~java
public interface OrderQueries {
    Page<OrderSummaryRow> search(OrderSearchCriteria criteria);
    OrderReadData getById(UUID id);
}
~~~

Write use cases still load the Domain Aggregate via a repository:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

Separating read and write models does not require implementing full CQRS. You can simply use DTO projections for queries and a Domain Model for write commands within the same application and the same database.

Only adopt separate CQRS or a dedicated read store when query complexity, read load, or scaling needs genuinely require it. Do not introduce message brokers, eventual consistency, and multiple databases just to avoid a simple DTO mapping.

## 10. Avoid Serializing ORM Entities Directly

Returning a JPA Entity directly from a REST Controller can create several issues.

### 10.1. Exposing Internal Fields

An entity may contain:

- Password hashes or tokens.
- Internal flags.
- Approval states.
- Foreign keys or tenant information.
- Operational notes.
- Versions and persistence metadata.

A new field added to an entity can appear in JSON without an explicit API decision.

### 10.2. Bidirectional Relationship Cycles

Example:

~~~java
@Entity
public class CustomerEntity {
    @OneToMany(mappedBy = "customer")
    private List<OrderEntity> orders;
}

@Entity
public class OrderEntity {
    @ManyToOne
    private CustomerEntity customer;
}
~~~

Serializing `Customer` can traverse into `orders`, each order serializes `customer`, and the loop continues. JSON annotations to ignore one side can solve a specific cycle, but they do not produce a stable API contract.

### 10.3. Lazy Loading and N+1 Queries

The serializer may invoke getters on lazy relationships after the Controller returns the object. Depending on transaction boundaries and Open Session in View configuration, this can cause:

- `LazyInitializationException`.
- Additional queries fired during serialization.
- N+1 queries when serializing lists.
- Unpredictable response latency.

### 10.4. API Contract Coupled to ORM

Changing `FetchType`, relationship names, or entity structure can alter the JSON output. API clients should not depend on JPA internal structure.

The solution is to query only the needed data, map to a Response DTO, and explicitly control exposed fields.

~~~java
public record OrderResponse(
    UUID id,
    String status,
    BigDecimal totalAmount
) {}

public record OrderReadData(
    UUID id,
    String status,
    BigDecimal totalAmount
) {}

@GetMapping("/api/orders/{id}")
public OrderResponse get(@PathVariable UUID id) {
    OrderReadData order = orderQueries.getById(id);

    return new OrderResponse(
        order.id(),
        order.status(),
        order.totalAmount()
    );
}
~~~

## 11. Do Not Let the Database Schema Dictate Form Contracts

A profile update form might only allow changing the display name and time zone. The Persistence Entity might also have `role`, `locked`, `passwordHash`, `createdAt`, and `tenantId`.

Do not use the entity as a form object. Use a request DTO containing only allowed input fields, check permissions on the server, and obtain administrative fields from trusted sources.

| Data | Appropriate Source |
|---|---|
| User-entered display name | Request DTO |
| Account role | Server-side administrative policy/workflow |
| Active tenant | Authenticated security context |
| Creation timestamp | Server/clock |
| Order total amount | Domain calculation or pricing policy |
| Approval status | Permitted business behavior |
| Record ID | Path or command, followed by scope check |

Never treat hidden fields as trusted data. Users can modify any value sent by the client.

## 12. Validation Is More Than Checking NOT NULL Columns

Database constraints like `NOT NULL`, `UNIQUE`, foreign keys, and check constraints are very important, but they do not replace the business model.

Validation layers serve different purposes:

| Layer | Example | Purpose |
|---|---|---|
| Request binding | Valid JSON types, required fields | Protocol contract |
| DTO validation | Non-blank string, valid length | Input error feedback |
| Value Object | Non-negative `Money`, valid `EmailAddress` | Protect meaningful values |
| Domain Entity/Aggregate | Empty order cannot be confirmed | Protect business invariants |
| Application policy | Actor has permission to modify order | Protect use case |
| Database constraint | Foreign keys, unique, version | Protect storage integrity |

Do not put all rules as annotations on JPA Entities and assume the domain is protected. A background job might create an entity without passing through Controller validation; a state rule must be enforced by Domain behavior.

The database still needs constraints because an application can have multiple processes, concurrent requests, or bugs in upper layers. Domain rules and database constraints complement each other.

## 13. Do Not Turn Services into the Entire Model

When entities only have setters, Services end up containing all the behavior:

~~~java
public void confirm(UUID id) {
    OrderEntity order = repository.findById(id).orElseThrow();

    if (!"DRAFT".equals(order.getStatus())) {
        throw new IllegalStateException("Invalid state");
    }

    if (order.getTotalAmount().signum() <= 0) {
        throw new IllegalStateException("Invalid total");
    }

    order.setStatus("CONFIRMED");
    repository.save(order);
}
~~~

A rich Domain Model can express the behavior directly:

~~~java
public void confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new OrderRuleViolation("Only draft orders can be confirmed");
    }

    if (total.amount().signum() <= 0) {
        throw new OrderRuleViolation("An order must have a positive total");
    }

    status = OrderStatus.CONFIRMED;
}
~~~

The Application Service still needs to exist to load the aggregate, call `confirm()`, save the result, and coordinate transactions and external ports. The difference is that it invokes business behavior instead of manually manipulating every column.

Not every line of logic needs to be forced into an Entity. Rules spanning multiple objects or lacking a natural owner can belong in a Domain Service. Placement should be based on language and ownership of the rule.

## 14. When Should a Single Class Be Shared?

Separating the Domain Model and Persistence Entity carries costs: mapping, more files, constructors/factories, and the risk of keeping two models out of sync. Do not turn class separation into an absolute rule.

| Situation | Appropriate Direction |
|---|---|
| Small CRUD, few rules, single interface | Sharing a simple entity and DTO may suffice |
| Form updates only a small subset of fields | Use a dedicated request DTO |
| API needs a stable contract | Use a dedicated Response DTO |
| Domain has complex state and invariants | Domain Model with behavior |
| ORM relationships/lazy loading cause issues | Query projection or DTO |
| Multiple interfaces share business rules | Separate use cases and Domain Model |
| Schema changes independently of business rules | Consider splitting the persistence model |
| Large aggregated reports | Read Model/projection |

Sharing a single class can still be a reasonable choice if the purposes truly overlap, there is no sensitive data, no mass assignment risk, and no leaking of ORM details. What matters is understanding the trade-off and maintaining protective boundaries.

## 15. How to Refactor When the Model Has Been Reduced

You do not need to rewrite the entire application at once. You can migrate gradually, starting with one use case that has clear rules.

### Step 1: Choose one business action

For example: confirming an order. Avoid starting by splitting every entity and repository simultaneously.

### Step 2: Document the rules

Identify valid states, confirmation conditions, modified data, and rejection cases.

### Step 3: Create an input DTO

Accept only the fields the client is allowed to send. Do not accept `status` or `totalAmount` if they are determined by the server.

### Step 4: Move behavior into the Domain Model

Create a `confirm()` method to check state and invariants. Restrict setters or avoid providing setters for critical fields.

### Step 5: Create an Application Service

The Service loads the aggregate, calls `confirm()`, saves the result, and coordinates events/ports if needed.

### Step 6: Keep the persistence adapter

Initially, you can use the same database and Spring Data JPA. Only split out a separate ORM Entity when there is a concrete reason; you do not need to change databases to improve the Domain Model.

### Step 7: Create a Response/View Model

Select only the data needed for the screen or API. Do not return an ORM object graph.

### Step 8: Write tests by boundary

Domain unit tests verify rules; application tests verify orchestration; integration tests verify mapping and transactions; MVC tests verify binding and responses.

~~~mermaid
flowchart TD
    A["Controller manipulates Entity directly"]
    B["Identify use case and invariants"]
    C["Create Request DTO / Command"]
    D["Move behavior into Domain Model"]
    E["Application Service orchestrates"]
    F["Persistence Adapter saves aggregate"]
    G["Response DTO / View Model"]

    A --> B --> C --> D --> E --> F --> G
~~~

Refactoring one use case at a time keeps changes small, testable, and incrementally deployable.

## 16. Testing Once Models Are Separated

### 16.1. Domain Unit Tests

Verify behavior without a database:

~~~java
@Test
void confirmedOrderCannotChangeShippingAddress() {
    Order order = aConfirmedOrder();

    assertThrows(
        OrderRuleViolation.class,
        () -> order.changeShippingAddress(aNewAddress())
    );
}
~~~

### 16.2. DTO Binding and Mass Assignment Tests

Send a request containing extra fields not in the DTO, such as `status`, `role`, or `totalAmount`. Verify that those fields cannot alter server state.

Depending on the framework and JSON/form binding configuration, unknown fields may be ignored or rejected. Whichever behavior is chosen, data outside the DTO must not affect the entity.

### 16.3. Response DTO Tests

Verify that the response contains only public fields and does not leak password hashes, internal flags, tenant metadata, or unnecessary ORM relationships.

### 16.4. Query and Query-Count Tests

For list screens, verify that the query loads only needed data and does not trigger N+1 queries during mapping/serialization. You can use integration tests with SQL statistics or an appropriate query inspection tool.

### 16.5. Persistence Mapping Tests

If the Domain Model is separated from the JPA Entity, test round-trip mapping: save a domain object, reload it, and verify that identity, state, value objects, and aggregate invariants are preserved.

## 17. Common Pitfalls When Fixing This Mistake

### Splitting every class into three identical copies

Creating identical Domain Entities, JPA Entities, and DTOs for every table can increase mapping overhead without adding value. Only split when there is a real difference in responsibility.

### Only renaming the Entity to Domain Model

Renaming does not give a class behavior. You must identify invariants, behaviors, and state ownership.

### Moving logic into the Controller to avoid anemic entities

The Controller remains a protocol adapter. Put rules into use cases and the Domain Model so they can be shared across HTML, APIs, and jobs.

### Using DTOs while still trusting client data

DTOs restrict bindable fields, yet prices, owners, tenants, roles, and statuses still need to be determined or verified on the server.

### Using a View Model as a Domain Model

A View Model may contain formatted strings, display flags, or aggregated data. Do not use it to mutate business state.

### Separating persistence and letting mappers make business decisions

Mappers only convert data. Do not place confirmation rules, pricing calculations, or access permissions inside mappers.

### Returning entities and using annotations to hide fields

Serialization annotations can help in specific cases, but they do not replace API DTOs. Relationships and lazy loading can still cause issues.

### Forgetting transactions and concurrency

An in-memory Domain Model does not automatically protect against two concurrent requests. Use transactions, optimistic locking, or appropriate mechanisms to protect updates and related invariants.

## 18. Workflow for Choosing Models for an MVC Feature

Before creating classes, answer these questions:

1. **Who uses this data?** Domain, persistence, form, API, or a specific screen?
2. **What business meaning does the data carry?** Are there behaviors or invariants that must be protected?
3. **Which fields is the client allowed to send?** Are there fields only the server may decide?
4. **What data does the screen need?** Is aggregation or custom formatting required?
5. **What structure does the ORM require?** Are there relationships or lifecycles that should not leak out?
6. **Do multiple entry points share the rules?** Do HTML, APIs, jobs, and messages invoke the same use case?
7. **Does complexity justify mapping?** Does splitting classes create a useful boundary or just add boilerplate?
8. **Where is it tested?** Can rules be tested independently of the database?

A quick decision table:

| If the answer is primarily... | Consider... |
|---|---|
| "Store and load data" | Persistence Entity/Repository |
| "Receive client input" | Request DTO/Form |
| "Protect rules and state" | Domain Model |
| "Display on a single screen" | View Model |
| "Efficient aggregated queries" | Read Model/Projection |
| "Orchestrate an action" | Application Service |

## 19. Conclusion

The Model in MVC should not be equated with a database entity. An ORM Entity describes how data is stored; the Domain Model expresses meaning, behaviors, and invariants; Request/Response DTOs define communication contracts; a View Model serves a specific screen; a Read Model optimizes queries. These models can share a class when responsibilities genuinely overlap, but they should not be forced together merely because they share similar fields.

When Controllers bind directly to entities and Services manually mutate columns, rules scatter, APIs easily leak schemas, and systems become hard to change. Separating input DTOs, placing behavior in the Domain Model, using Application Services for orchestration, and returning appropriate View Models keeps boundaries clear. Apply just enough separation for the actual complexity: protect business rules and communication contracts first, and separate persistence models only when doing so brings concrete benefits.
