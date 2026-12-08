# Separating Input Validation, Business Validation, and Storage Constraints

> Chapter: **Cross-Cutting Concerns**

In the **SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED** module, we learn how to organize software using a layered architecture. A feature often needs to validate data at several stages: when receiving a request, when executing business rules, and when writing data to the database. These three types of checks are related, yet they protect different things. This lesson helps place each check at the right boundary so the system both returns clear errors and preserves consistency even when multiple requests run concurrently.

## 1. Why Does Data Need to Be Checked in Multiple Layers?

Consider an order creation API. The client sends `productId`, `quantity`, and a shipping address. Some conditions can be checked immediately upon receiving the request: `productId` must be a valid UUID, `quantity` must be a positive integer, and the address must not be blank. Other conditions can only be known after loading data and applying business rules: is the product currently for sale, is the customer permitted to buy that quantity, does the order exceed a limit? Finally, the database must protect data integrity constraints such as foreign keys, unique order numbers, and non-null required columns.

If you cram everything into the controller, the controller will have to access the database, understand domain rules, and handle data races. If you validate only in the controller, other flows such as background jobs or message consumers can bypass the checks. If you rely solely on the database, users often receive cryptic technical errors and business rules are not expressed in the right place.

A layered design typically divides responsibilities as follows:

| Check Type | Question to Answer | Primary Responsibility |
|---|---|---|
| Input validation | Does the incoming data match the contract's structure, format, and basic value domain? | Presentation or inbound adapter |
| Business validation | Is the operation valid under the policies and current state of the business domain? | Domain, coordinated by Application |
| Storage constraints | Does the persisted data uphold integrity and database-level invariants? | Database and Infrastructure persistence |

A condition may be guarded in multiple layers if each layer has a distinct purpose. For instance, checking `quantity > 0` on the request provides an early error; Domain still protects this invariant because objects can be created from multiple sources; the database can have `CHECK (quantity > 0)` as a final safeguard if that condition is modeled in the schema.

## 2. Input Validation: Verifying the Communication Contract

Input validation verifies whether external data can be parsed and satisfies the contract of the endpoint or message. Common examples:

- Required fields are not missing or empty.
- Strings are within allowed length limits.
- Emails, UUIDs, dates, and phone numbers have an acceptable format.
- Quantities, page numbers, or page sizes lie within the basic value domain.
- Related fields satisfy structural conditions, such as an end date not being earlier than a start date in a scheduling request.
- Payloads do not contain data types or structures unsupported by the API.

With Spring MVC, you can use Jakarta Bean Validation on request DTOs:

```java
public record CreateOrderRequest(
    @NotNull UUID productId,
    @NotNull @Positive Integer quantity,
    @NotBlank @Size(max = 300) String shippingAddress
) {}
```

The controller triggers validation using `@Valid`:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final CreateOrderUseCase createOrder;

    public OrderController(CreateOrderUseCase createOrder) {
        this.createOrder = createOrder;
    }

    @PostMapping
    ResponseEntity<OrderResponse> create(
            @Valid @RequestBody CreateOrderRequest request,
            @AuthenticationPrincipal CustomerPrincipal principal) {
        var command = new CreateOrderCommand(
            principal.customerId(), request.productId(), request.quantity(),
            request.shippingAddress());
        var result = createOrder.execute(command);
        return ResponseEntity.status(HttpStatus.CREATED)
            .body(OrderResponse.from(result));
    }
}
```

If the request fails the annotations, Spring MVC and Bean Validation can reject it before invoking the use case. The application should standardize validation errors into a consistent response, usually containing field names, error codes, and client-displayable messages.

A request DTO is a communication contract. It can evolve across API versions without forcing the Domain model to change along with it. Therefore, avoid using a JPA entity directly as a request body by default. Doing so can let clients submit internal fields such as `id`, `status`, `createdAt`, or persistence relationships they have no authority to control.

### Input validation does not replace business validation

`@Positive` only proves the quantity is a positive number. It does not prove the product exists, is allowed to be sold, or that the customer has permission to buy that quantity. `@Email` checks email format according to the configured validator; it does not prove the address has an active mailbox or belongs to the sender.

Even a check spanning multiple fields in a request is not necessarily a business rule. For example, checking `startDate <= endDate` can be a structural rule of a booking contract. However, whether a time slot still has capacity, falls within a staff member's schedule, or is allowed under a cancellation policy is a business decision requiring domain state.

Do not assume every validation annotation must live in the controller. Dedicated validators for requests or commands can check input contracts. What matters is identifying who owns the condition and whether it must be enforced when the object is constructed from another source.

## 3. Business Validation: Protecting Domain Rules and Invariants

Business validation answers the question: given the current state of the system, is the user allowed to perform this operation? The answer typically requires data loaded from a repository and must obey domain policies.

In the order creation example, rules may include:

- The product exists and is eligible for sale.
- The customer is not suspended from purchasing.
- The quantity does not exceed the per-order limit or the customer's limit.
- The applicable price is determined according to the policy at the time of ordering.
- An order is created only when relevant business conditions are met.

Application loads data and orchestrates; Domain enforces rules belonging to business objects or concepts. For example:

```java
public class Order {
    private final UUID id;
    private final UUID productId;
    private final int quantity;
    private final ShippingAddress shippingAddress;
    private OrderStatus status;

    private Order(UUID id, Product product, int quantity,
                  ShippingAddress shippingAddress) {
        this.id = id;
        this.productId = product.getId();
        this.quantity = quantity;
        this.shippingAddress = shippingAddress;
        this.status = OrderStatus.PENDING;
    }

    public static Order create(Product product, int quantity,
                               Customer customer,
                               ShippingAddress shippingAddress) {
        if (quantity <= 0) {
            throw new InvalidOrderQuantityException();
        }
        if (!product.isSellable()) {
            throw new ProductNotSellableException(product.getId());
        }
        if (!customer.canPlaceOrder()) {
            throw new CustomerCannotOrderException(customer.getId());
        }
        if (quantity > customer.maximumOrderQuantity()) {
            throw new OrderQuantityLimitExceededException();
        }
        return new Order(UUID.randomUUID(), product, quantity, shippingAddress);
    }
}
```

Constructors, getters, and mapping are omitted from the example. The conditions above do not merely verify that the request has valid data types; they decide whether an order may be created under current policies. Hence, the creation behavior enforces them directly inside the Domain.

The application service coordinates loading data and invoking the behavior:

```java
@Service
public class CreateOrderService implements CreateOrderUseCase {
    private final ProductRepository products;
    private final CustomerRepository customers;
    private final OrderRepository orders;

    public CreateOrderService(ProductRepository products,
                              CustomerRepository customers,
                              OrderRepository orders) {
        this.products = products;
        this.customers = customers;
        this.orders = orders;
    }

    @Transactional
    public OrderResult execute(CreateOrderCommand command) {
        Product product = products.findById(command.productId())
            .orElseThrow(ProductNotFoundException::new);
        Customer customer = customers.findById(command.customerId())
            .orElseThrow(CustomerNotFoundException::new);

        Order order = Order.create(product, command.quantity(), customer,
            command.shippingAddress());
        orders.save(order);
        return OrderResult.from(order);
    }
}
```

Application does not need to rewrite conditions regarding sellability or limits. It loads data, invokes Domain behavior, and saves the result. If a rule needs to coordinate multiple aggregates or requires a policy not belonging to any single entity, it can live in an appropriate domain service or policy. Avoid dumping all rules into a controller or an application service merely because the data happens to be available there.

## 4. Storage Constraints: Protecting Integrity at the Database

Storage constraints ensure the database cannot accept data states that violate defined integrity conditions. They are especially important when multiple requests run concurrently, multiple applications write to the same database, or a write occurs outside the main HTTP flow.

Common constraints:

| Constraint | What It Protects | Example |
|---|---|---|
| `NOT NULL` | Required column must have a value | `product_id` must not be null |
| `UNIQUE` | Value or combination of values cannot be duplicated | Unique order number or idempotency key |
| `PRIMARY KEY` | Unique row identifier | `orders.id` |
| `FOREIGN KEY` | Reference relationship must point to an existing row | `orders.customer_id` references `customers.id` |
| `CHECK` | Value must satisfy a conditional expression | `quantity > 0`, `total >= 0` |

DDL example:

```sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    customer_id UUID NOT NULL,
    product_id UUID NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    total NUMERIC(18, 2) NOT NULL CHECK (total >= 0),
    idempotency_key VARCHAR(100) NOT NULL UNIQUE,
    CONSTRAINT fk_order_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_order_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);
```

The database enforces these conditions at write time. If two requests attempt to create an order with the same `idempotency_key` concurrently, the unique constraint allows only one row to be written successfully. If the application merely queried first to see whether the key existed before inserting, both requests could still read "does not exist" before writing. The unique constraint resolves the race at the database, which holds final authority.

Storage constraints should reflect data invariants that can and should be enforced by the database. Not every business rule is suitable as a `CHECK` constraint. For example, checking whether a customer is currently suspended requires reading state in another table or following a business workflow; simple database constraints are usually not the right place to express that entire policy.

## 5. How Do the Three Check Types Work Together?

An order creation request can go through the following steps:

```mermaid
flowchart TD
    A[HTTP request] --> B[Presentation: validate DTO]
    B -->|Valid| C[Application: load customer/product]
    B -->|Invalid| X[400 / validation response]
    C --> D[Domain: check business rules]
    D -->|Rule violated| Y[Business error]
    D -->|Valid| E[Repository / Infrastructure]
    E --> F[(Database constraints)]
    F -->|Write succeeded| G[Commit and return result]
    F -->|Constraint violated| Z[Translate persistence error]
```

Each step has its own meaning:

1. Presentation rejects malformed requests or missing fields before running the use case.
2. Application loads data needed by the business logic and invokes Domain behavior.
3. Domain rejects operations violating policies or invariants based on the provided state.
4. Infrastructure writes the data; the database verifies storage-level integrity constraints.
5. If the database rejects the write, Infrastructure/Application translates the technical error into an error meaningful to the use case.

Not every request needs all steps. For example, a simple read query may only need input validation and a projection query. When writing data, however, database constraints remain a vital layer of protection for integrity.

## 6. Handling Errors at the Right Boundary

Each type of check has a different way of responding:

- Input errors are typically mapped to an API validation response, such as HTTP 400 with invalid-field details.
- Business errors can be represented using business exceptions or explicit typed results; Presentation maps them to an HTTP status matching the API contract, commonly 409 for state conflicts or 422 for content that cannot be processed under policy.
- Storage constraint errors must be identified and translated. For instance, a unique violation may correspond to an idempotency conflict or an order number that already exists; a foreign key violation may indicate referenced data changed or a programming bug.

Do not return raw SQL, table names, column names, or JDBC driver messages to the client. That information is useful in internal logs, yet it can leak system internals and makes it hard to maintain a stable API contract.

With Spring, request validation errors can be handled centrally via `@RestControllerAdvice`. Business and persistence errors can also be mapped at the web boundary, though causes must be distinguished so not every exception turns into the same error code.

Conceptual example:

```java
@RestControllerAdvice
public class ApiExceptionHandler {
    @ExceptionHandler(ProductNotSellableException.class)
    ResponseEntity<ApiError> productNotSellable(
            ProductNotSellableException ex) {
        return ResponseEntity.unprocessableEntity()
            .body(new ApiError("PRODUCT_NOT_SELLABLE"));
    }

    @ExceptionHandler(DuplicateIdempotencyKeyException.class)
    ResponseEntity<ApiError> duplicateRequest(
            DuplicateIdempotencyKeyException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("REQUEST_ALREADY_PROCESSED"));
    }
}
```

This illustrates how application errors are mapped to responses. In practice, constraint violation exceptions may be wrapped by Spring/Hibernate and need root-cause or constraint-name inspection inside the adapter before being converted into an application error. Do not catch every `DataIntegrityViolationException` and conclude it is always a duplicate error; it could originate from a foreign key, not-null, or another check constraint.

## 7. Avoiding Misplaced Duplicate Checks and Data Races

Some conditions can be checked early to improve user experience, yet they still require protection at the place of final authority.

For example, before creating an account, Application can check whether the email already exists to return a friendly message. Yet between the read and write, another request may create an account with the same email. Thus, the database still needs a unique constraint on the normalized email. When the insert is rejected, the application translates the error into `EmailAlreadyRegisteredException` or the corresponding conflict result.

Similarly, checking stock quantity by reading `available_quantity` and comparing in Java is insufficient to stop two concurrent requests from buying the last unit. Concurrency control is required, such as optimistic locking with `@Version`, pessimistic locking, or a conditional update statement:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :quantity
WHERE product_id = :productId
  AND available_quantity >= :quantity;
```

The application checks the affected row count. If it is 0, stock was insufficient or the data changed before the update. The exact approach depends on the database and the system's contention-handling policy.

This is a key distinction: business validation decides whether the operation is valid under policy; concurrency control and constraints ensure that decision is not invalidated by competing writes.

## 8. Avoiding Placing All Validation in a Single Layer

Several practices commonly cause design flaws:

- **Validating only in the controller:** Background jobs, consumers, or tests calling Application directly can bypass checks.
- **Putting all checks into Domain:** Domain is forced to understand JSON formatting, HTTP annotations, or request DTO details.
- **Relying solely on the database:** Errors surface late with cryptic messages, and business policies become mixed into the schema.
- **Duplicating entire rules everywhere:** The same policy can be implemented differently and drift over time.
- **Using entities as request/response models:** Clients can manipulate or see internal fields outside the API contract.
- **Treating pre-write checks as absolute guarantees:** Concurrent modifications can occur between checking and writing.

Place checks where sufficient information exists and where ownership belongs. Repeating a simple check in multiple layers is acceptable when the purposes differ: a request validator for early feedback, Domain to guard invariants, and a database constraint to guard durable data. However, avoid duplicating a complex policy in multiple places.

## 9. Testing the Three Types of Checks

Each type of check should be tested at the appropriate level:

| Type | Appropriate Test | Examples |
|---|---|---|
| Input validation | Web/controller test or validator test | Missing `productId`, quantity equals 0, address too long |
| Business validation | Domain unit test and Application test | Product discontinued, customer suspended, limit exceeded |
| Storage constraints | Persistence integration test with a real database or compatible environment | Unique key, foreign key, quantity check, rollback on write failure |

Scenarios that should be covered:

1. Malformed requests are rejected before the Application service is invoked.
2. Structurally valid requests violating Domain rules are rejected with the appropriate business error.
3. Valid data is written successfully and can be read back.
4. Two concurrent requests using the same unique key create only one valid record.
5. When a constraint rejects a write, the transaction leaves no unintended partial changes.

Unit tests with mocks do not prove the database enforces constraints properly. Conversely, database integration tests do not replace unit tests that verify individual business rules quickly and clearly.

## 10. Checklist When Designing Validation

When adding a validation condition, ask:

1. Does this condition check contract format or a business decision?
2. Which component has enough information to evaluate the condition?
3. If the object is created from a message consumer or batch job, is the condition still protected?
4. Does the condition need a database constraint to prevent duplicate data or invalid references?
5. Can a race condition occur between checking and writing?
6. Is the error translated into a clear response or application result?
7. Are there tests at the right levels for input, domain, and persistence?

If the condition concerns request structure, place it in the inbound adapter. If it determines valid business state, protect it in Domain and let Application coordinate. If it protects data integrity across all write paths, use appropriate constraints in the database. This separation keeps each layer focused on its responsibility and creates complementary layers of protection.

## Key Takeaways

- Input validation protects the communication contract: formatting, required fields, lengths, and basic value ranges.
- Business validation protects policies and invariants based on domain state; Application loads data and coordinates, Domain decides valid behavior.
- Storage constraints such as `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` protect integrity at the database.
- A condition may be checked in multiple layers for different purposes; avoid duplicating an entire complex policy everywhere.
- Pre-write checks do not eliminate race conditions; constraints and concurrency control protect the final write.
- Translate technical errors into meaningful application errors without leaking SQL or database details to the API.
- Test input, Domain, and persistence at their proper levels to verify both user experience and data integrity.
