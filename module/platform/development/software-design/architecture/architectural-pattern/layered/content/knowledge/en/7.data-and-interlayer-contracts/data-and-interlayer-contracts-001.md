# Distinguishing request, response, DTO, domain object, and ORM entity

A layered application often has multiple object types describing the same piece of data, yet they serve different contracts and lifecycles. For example, order information may appear in the JSON sent by a client, the command handled by the application layer, the `Order` object enforcing business rules, the JPA entity stored in the database, and the JSON returned to the client. These objects may contain some of the same fields, but that does not mean they should be the same class.

In the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` — learning how to organize software using layered architecture — distinguishing data types helps preserve boundaries between the presentation layer, application layer, business layer, and data access layer. Each type should accurately reflect the contract it serves: request and response serve communication; DTOs transfer data across components; domain objects represent concepts and rules of the domain; ORM entities reflect how data is mapped and persisted.

## 1. Why shouldn't one class be used for every layer?

Suppose a sales system has an order creation feature. An order may require the following information at different points in time:

- The client sends product IDs and quantities in an HTTP request.
- The application layer receives a place-order command, identifies the current customer, and coordinates loading product data.
- The domain model creates an `Order`, checks that the order has valid order lines, and calculates the total amount according to business rules.
- The persistence layer writes data to the `order` and `order_line` tables and their corresponding relationships.
- The API returns the order ID, status, and total amount to the client.

If a single class is used for everything, that class may end up containing JSON annotations, request validation, business behavior, JPA annotations, and response fields. When the API renames a field, the domain model may be affected. When the table structure changes, the API contract may change unintentionally. When returning a JPA object directly, internal data or lazy-loading relationships may be exposed externally.

Separating data types by purpose allows each layer to change for its own reasons. There is no need to create a separate class for every data transfer; only separate when there are different boundaries, lifecycles, or reasons to change.

## 2. Distinguishing the concepts

| Concept | Purpose | Where is it typically used? | Characteristics |
|---|---|---|---|
| Request model / request DTO | Describes the data a channel sends into the system. | Presentation layer, e.g., REST controller. | Reflects the input contract; may have validation annotations and API-specific field names. |
| Response model / response DTO | Describes the data the system returns to a channel. | Presentation layer. | Exposes only necessary information; may differ from internal structure. |
| DTO (Data Transfer Object) | Carries data across a boundary without carrying business processing responsibilities. | Between layers, modules, or processes. | A general concept; request/response models and application input/output models are common forms of DTOs. |
| Domain object | Represents business concepts, state, and rules. | Business/domain layer. | May have identity, behavior, and invariants; does not depend on JSON structure or ORM. |
| ORM entity (e.g., JPA entity) | Maps persisted data to objects managed by the ORM. | Data access/infrastructure layer. | Has persistence annotations and relationships; lifecycle is tied to the persistence context and ORM mechanisms. |

### Request and response are the channel's contract

The request model represents what callers are allowed to send. It can use simple data types, clear field names, and annotations to validate syntax or structure. For example, an API may accept `productId` and `quantity`. The request does not necessarily contain the product price or total amount, as these are data the system must determine itself.

The response model represents what callers are allowed to see. The API may return `orderId`, `status`, and `total`. It does not necessarily return all customer details, internal objects, ORM state, or operational fields.

Request/response contracts generally need to remain stable for API consumers. Therefore, they should not change automatically simply because a domain property name or database column name changes.

### DTO is a name based on the data-transfer role

A DTO is not a specific architectural layer, nor is it necessarily a special kind of Java class. It describes an object used to transfer data across a boundary. An immutable Java record can be a DTO; a regular class can also be a DTO.

Request DTOs and response DTOs are familiar examples, but an application may also define separate commands or results to communicate between adapters and use cases. DTOs typically hold data and simple conversions; they should not contain business workflows or access the database directly.

### Domain objects are responsible for protecting business meaning

A domain object describes a concept in the domain, such as `Order`, `Account`, `Product`, or `Money`. A domain entity typically has a stable identity and business lifecycle; it can provide behavior to change state according to rules.

Not every domain object is an entity. Value objects such as `Money`, `Address`, or `OrderLine` can be identified by value and do not need a separate identity. What matters is that the domain model expresses the language and rules of the domain, rather than merely mirroring table structure.

### ORM entity is the persistence model

A JPA entity is an object mapped by an ORM to a table or storage structure. It may use `@Entity`, `@Id`, `@OneToMany`, `@ManyToOne`, and other annotations. The ORM manages state, relationships, dirty checking, and synchronization with the database.

The word "entity" in JPA is not synonymous with "domain entity." A project may use the same class for both roles if the model is simple and the coupling is acceptable. However, that is a trade-off choice, not a requirement of layered architecture. When business rules are complex or storage structures change frequently, separating domain entities from JPA entities usually helps control boundaries better.

## 3. Example: an order creation flow across different data types

Suppose a client sends a request:

~~~json
{
  "items": [
    {
      "productId": "c39a1c0a-5f4a-47bc-aaf7-84f79f02e41e",
      "quantity": 2
    },
    {
      "productId": "7a09b08d-f77e-42f5-bd0d-7d99f0d1c9c2",
      "quantity": 1
    }
  ],
  "note": "Deliver in the afternoon"
}
~~~

The request does not send prices or total amount. Prices must be fetched from a trusted system data source, after which the domain calculates the total. A request DTO can be defined as follows:

~~~java
public record CreateOrderRequest(
    @NotEmpty List<@Valid CreateOrderItemRequest> items,
    @Size(max = 300) String note
) {}

public record CreateOrderItemRequest(
    @NotNull UUID productId,
    @Positive int quantity
) {}
~~~

This is the HTTP contract. The annotations `@NotEmpty`, `@NotNull`, `@Positive`, and `@Size` validate input structure, types, and bounds. These annotations do not prove that the product exists, is still for sale, or that the customer is allowed to order that product. Those conditions must be evaluated in the use case and domain logic.

The controller converts the request into an application command:

~~~java
public record CreateOrderItemCommand(
    ProductId productId,
    int quantity
) {}

public record CreateOrderCommand(
    CustomerId customerId,
    List<CreateOrderItemCommand> items,
    String note
) {}

public record CreateOrderResult(
    OrderId orderId,
    OrderStatus status,
    Money total
) {}
~~~

Command and result represent the use case contract. They can differ from request/response DTOs: `customerId` can be obtained from the authenticated identity instead of trusting user-supplied data; `ProductId` and `CustomerId` are internal value types instead of raw UUIDs; the result can contain `Money` so the adapter decides how to format currency.

The controller only performs boundary conversion and invokes the use case:

~~~java
@RestController
@RequestMapping("/orders")
class OrderController {
    private final CreateOrderUseCase createOrder;

    OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    ResponseEntity<CreateOrderResponse> create(
            @AuthenticationPrincipal CurrentUser user,
            @Valid @RequestBody CreateOrderRequest request) {
        CreateOrderCommand command = new CreateOrderCommand(
            CustomerId.of(user.customerId()),
            request.items().stream()
                .map(item -> new CreateOrderItemCommand(
                    ProductId.of(item.productId()), item.quantity()))
                .toList(),
            request.note()
        );

        CreateOrderResult result = createOrder.handle(command);

        return ResponseEntity.status(HttpStatus.CREATED)
            .body(new CreateOrderResponse(
                result.orderId().value(),
                result.status().name(),
                result.total().amount(),
                result.total().currency().getCurrencyCode()
            ));
    }
}

public record CreateOrderResponse(
    UUID orderId,
    String status,
    BigDecimal total,
    String currency
) {}
~~~

The example assumes `CurrentUser` is provided by Spring Security after authentication. The controller retrieves the customer identity from the security context instead of trusting an arbitrary `customerId` in the request. In another application, this information might be passed to the use case via a dedicated context object.

### Domain objects express rules

The domain model does not need to know about JSON or API field names:

~~~java
public final class Order {
    private final OrderId id;
    private final CustomerId customerId;
    private final List<OrderLine> lines;
    private final String note;
    private OrderStatus status;

    private Order(
            OrderId id,
            CustomerId customerId,
            List<OrderLine> lines,
            String note) {
        if (lines == null || lines.isEmpty()) {
            throw new EmptyOrderException();
        }
        this.id = id;
        this.customerId = customerId;
        this.lines = List.copyOf(lines);
        this.note = note;
        this.status = OrderStatus.DRAFT;
    }

    public static Order place(
            CustomerId customerId,
            List<OrderLine> lines,
            String note) {
        return new Order(OrderId.newId(), customerId, lines, note);
    }

    public Money total() {
        return lines.stream()
            .map(OrderLine::subtotal)
            .reduce(Money.zero(), Money::add);
    }

    public void confirm() {
        if (status != OrderStatus.DRAFT) {
            throw new InvalidOrderStateException();
        }
        status = OrderStatus.CONFIRMED;
    }

    public OrderId id() {
        return id;
    }

    public CustomerId customerId() {
        return customerId;
    }

    public List<OrderLine> lines() {
        return lines;
    }

    public String note() {
        return note;
    }

    public OrderStatus status() {
        return status;
    }
}
~~~

This snippet illustrates a domain entity with identity, state, and behavior. `OrderLine` and `Money` are domain types; they are not necessarily ORM entities. The domain can enforce the condition that an order must have lines and only allow confirmation when the current state is appropriate. In a real system, rules for pricing, inventory, taxes, and discounts can be modeled using separate value objects or domain policies.

### JPA entities reflect storage structure

A JPA class can be organized according to the tables and relationships to be persisted:

~~~java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(length = 300)
    private String note;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLineJpaEntity> lines = new ArrayList<>();

    protected OrderJpaEntity() {}

    // Constructors and conversion methods omitted for brevity.
}
~~~

`OrderJpaEntity` can contain table mapping details, foreign keys, cascades, and ORM lifecycle rules. It should not become the sole place protecting ordering rules if the system requires an independent domain. A JPA callback or database constraint can enforce certain technical conditions, but does not replace explicit business behavior.

The repository adapter converts between the domain and persistence models:

~~~java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository repository) {
        this.repository = repository;
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity entity = OrderJpaMapper.toEntity(order);
        repository.save(entity);
    }
}
~~~

The mapper can be a separate class or a method within the adapter. When loading data, the adapter can also convert the JPA entity into a domain object. As a result, application/domain code works with the repository contract and domain model without depending directly on Hibernate or Spring Data types.

## 4. Boundaries and where to place mappers

A mapper converts data from one model to another. The mapper's location should follow the boundary across which it converts:

| Conversion | Typically suitable location | Reason |
|---|---|---|
| HTTP request DTO → application command | REST adapter/controller or presentation mapper. | Converts the HTTP contract into the use case contract. |
| Application result → HTTP response DTO | REST adapter/controller or presentation mapper. | Exposes only data appropriate for the API. |
| Domain object ↔ JPA entity | Repository adapter or persistence mapper in infrastructure. | Hides ORM structure and database tables. |
| Message payload → application command | Message adapter. | Converts message schema into the application contract. |
| Domain object → view model | Corresponding presentation adapter. | Prepares data for the screen without making the domain aware of the UI. |

There is no mandatory rule that a mapper must be a separate class. For simple conversions, a constructor or static method may suffice. When mapping many fields, handling relationships, converting enums, or supporting multiple channels, a dedicated mapper makes code easier to read and test.

What must be preserved is the dependency direction. The domain should not import request DTOs, response DTOs, or JPA entities. If the domain needs a concept like `Money`, define it in the domain model instead of using an API or ORM type. Boundary adapters are responsible for converting to and from types understood by inner layers.

## 5. Risks of sharing request, domain object, and ORM entity

Using one class for multiple roles may be fast in small examples, but it creates problems as the system grows:

- **Data exposure:** serializing a JPA entity directly can expose internal fields, sensitive data, or relationship structures not meant for API consumers.
- **Coupling API to the database:** renaming columns, changing relationships, or normalizing tables can unintentionally alter the JSON output.
- **Hard to control write data:** if a request binds directly to a managed entity, callers can send fields like `id`, `role`, `status`, or `ownerId` that they are not permitted to modify. This is a form of mass assignment.
- **ORM coupling:** the domain calling getters may trigger lazy loading, generate unexpected queries, or fail when the persistence context is closed.
- **Mismatched lifecycle:** JPA entities have transient, managed, detached, and removed states; those states should not dictate how the application describes business logic.
- **Hard to evolve individual contracts:** the API, application commands, domain model, and storage schema may need to evolve at different paces.

For example, an order creation API should not accept a client-chosen `status` if the initial status must always be `DRAFT`. The request DTO contains only fields allowed to be submitted. The domain sets the initial status according to rules. The persistence adapter saves that status to the table. The response DTO decides whether to expose the status to the client.

## 6. When can a data type be shared?

Not every application needs to separate all classes. For a small CRUD service with few business rules and little likelihood of schema changes, using one type for both the request and persistence model can reduce conversion code. A simple JPA entity is also occasionally returned over an internal API if that contract is controlled and free of data or relationship risks.

However, consider the following before sharing:

- Are there fields the caller could send that they are not authorized to modify?
- Does the API structure need to remain backward compatible when the database changes?
- Does the domain have rules or behavior that need to remain independent of the ORM?
- Does the entity have lazy relationships, cascades, or internal fields that should not be serialized?
- Are there multiple communication channels with different input schemas?
- Do you need to test the domain without booting Spring/JPA?

If the answers to these questions reveal different responsibilities, separate the data types. If the system is simple and lifecycles genuinely overlap, sharing can be done intentionally with documented trade-offs. There is no need to apply DDD or create many classes merely for formal convention.

## 7. Testing contracts and data conversions

Separate data types help test each boundary:

- **Presentation tests:** verify request JSON is bound and validated properly; unmodifiable fields cannot be overwritten by users; response contains only exposed data.
- **Application tests:** verify commands carry enough information for the use case, and the application coordinates repositories and domain policies correctly.
- **Domain unit tests:** verify `Order`, `Money`, and domain objects protect invariants and transition states properly without needing JPA.
- **Mapper tests:** verify data is converted completely and semantically between domain and JPA entity, or between application result and response DTO.
- **Persistence integration tests:** verify the adapter saves and loads data, relationships, and transactions accurately against a real database.

Do not only test a mapper to verify that all same-named fields are copied. Test meaningful conversions: `UUID` to `ProductId`, `BigDecimal` plus currency to `Money`, status enums mapped accurately, line item lists fully reconstructed, and sensitive fields absent from the response.

If a response DTO changes simply because a JPA field was added, the API may be depending directly on the persistence model. If a domain unit test has to spin up a persistence context just to check an invariant, the domain may be tightly coupled to the ORM. If the controller has to calculate the total price from the request itself, business rules may be sitting in the wrong layer.

## 8. How to choose data types for a new feature

When designing a feature, determine step by step:

1. **What does the caller send?** Create a request model matching the channel's contract and accept only fields the caller is permitted to provide.
2. **What data does the use case need?** Create a command/input model in the application's language; obtain identity and trusted data from the context or required ports.
3. **What concepts do business rules operate on?** Use domain entities, value objects, or policies to protect invariants and behavior.
4. **In what structure is data persisted?** Use a persistence entity if ORM mapping is needed; let the adapter manage the conversion.
5. **What results does the caller need to know?** Create a response model matching the channel's contract instead of returning entire internal objects.
6. **Which boundary does the mapper belong to?** Place conversion in the adapter that owns the protocol or the persistence adapter that owns the storage technology.
7. **Can each part be tested independently?** The domain does not need to know JSON/JPA; mappers and adapters have their own tests for their contracts.

A clear layered system is not defined by the number of classes, but by each data type having an identifiable purpose and owner. Request/response models protect communication contracts; DTOs carry data across boundaries; domain objects hold business meaning and rules; ORM entities serve persistence. When these types are separated by reasons to change and mappers are placed at the right boundaries, the API, business logic, and database can evolve more independently without dragging along unintended changes.
