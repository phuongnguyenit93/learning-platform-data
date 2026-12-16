# Avoiding Rule Drift When Repeating Validation Across UI, Application, and Database

## Learning Objectives

After this lesson, you will be able to:

- Distinguish input format checks, business invariants, use-case preconditions, and data integrity constraints.
- Place each kind of validation at the right boundary in Clean Architecture.
- Design early UI feedback while still protecting the application against untrusted data.
- Use the domain model as the source of truth for business rules while keeping database constraints consistent.
- Write tests to detect when validation across UI, API, application, and database starts drifting apart.

The examples use Java 17, Jakarta Bean Validation, and SQL. The focus is that each business rule must have a clear owner; other layers may support user experience or protect data, but must never invent a divergent version of the policy.

## 1. Why does validation easily drift?

A quantity field can be checked in multiple places:

- The UI sets a minimum value of 1 so users see errors immediately while typing.
- The REST adapter rejects JSON with a missing or non-positive quantity.
- The domain rejects an `OrderLine` with a zero or negative quantity.
- The database rejects saving a line item with an invalid quantity.

Repeating the same checking intent at multiple boundaries can be necessary. Problems arise when each place defines its own rule. For example, the UI allows a maximum of 100, the API allows 500, the domain has no upper bound, and the database only checks greater than 0. Users may see different outcomes depending on the interface or write path.

Clean Architecture helps define ownership:

- The domain owns core invariants and business rules.
- The application coordinates preconditions needed to execute a use case.
- Adapters validate and transform protocol data before calling the application.
- The UI provides early feedback so users can fix inputs conveniently.
- The database enforces integrity constraints it can guarantee, even under concurrent writes or alternative write paths.

No single validation layer replaces all the others. Each layer protects a different boundary.

## 2. Classify validation before deciding placement

| Check type | Example | Primary owner |
|---|---|---|
| Protocol syntax and structure | Valid JSON types, required fields present, payload within size limit | Inbound adapter |
| Interactive feedback | Quantity input disallows negatives, highlights missing fields right on the form | UI |
| Business invariants | Quantity must be positive, order must have at least one line | Domain |
| Use-case preconditions | Caller has permission, product is still available, command not yet processed | Application coordinating domain and output ports |
| Storage integrity | NOT NULL, CHECK, FOREIGN KEY, UNIQUE | Database |
| Data from external systems | Message or response matches valid schema, values fall within adapter-supported range | Integration adapter |

A check can appear in multiple layers for different purposes. For instance, both the UI and REST adapter may check quantity greater than 0 for fast feedback. The domain must still protect this invariant because the use case can be invoked from a CLI, message consumer, test, or future adapter.

A useful question when placing validation is: "If I remove this layer, what kind of error could slip through?" If the answer is "users lose immediate feedback", it is usually UX validation. If the answer is "the domain could enter an invalid state", the rule must be protected in the domain. If the answer is "two concurrent requests could create duplicate data", storage constraints or atomic operations are required.

## 3. Role of each boundary

### 3.1. UI: helping users correct data early

The UI can check required fields, types, lengths, formats, and display limits. For example:

~~~html
<label for="quantity">Quantity</label>
<input
  id="quantity"
  name="quantity"
  type="number"
  min="1"
  max="50"
  step="1"
  required
/>
~~~

The browser can block submitting inappropriate values and display messages near the input field. The UI can also run JavaScript checks for a smoother experience.

However, data from the browser can always be tampered with or sent directly via an HTTP client. `min`, `required` attributes, or JavaScript snippets are not security barriers and do not protect other adapters. The UI must never be the sole enforcer of a rule.

Do not copy the entire domain model to the frontend just to reuse validation. Share communication contracts at the right level, such as OpenAPI or JSON Schema for request structure; business policy stays in the domain/application.

### 3.2. Inbound adapter: protecting the protocol boundary

The REST adapter must validate request structure before converting it into a command. Jakarta Bean Validation works well for shape checks:

~~~java
package com.acme.shop.order.adapter.in.web;

import com.acme.shop.order.domain.Quantity;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Max;

import java.util.List;

public record CreateOrderRequest(
    @NotEmpty List<@NotNull @Valid LineRequest> lines
) {
    public record LineRequest(
        @NotBlank String sku,
        @NotNull @Positive @Max(Quantity.MAX_PER_LINE) Integer quantity
    ) {}
}
~~~

The controller triggers request body validation:

~~~java
import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/orders")
final class OrderController {
    private final PlaceOrderUseCase placeOrder;

    OrderController(PlaceOrderUseCase placeOrder) {
        this.placeOrder = placeOrder;
    }

    @PostMapping
    ResponseEntity<Void> create(
        @Valid @RequestBody CreateOrderRequest request
    ) {
        var command = new PlaceOrderCommand(
            request.lines().stream()
                .map(line -> new PlaceOrderCommand.Line(
                    line.sku(), line.quantity()
                ))
                .toList()
        );

        placeOrder.execute(command);
        return ResponseEntity.noContent().build();
    }
}
~~~

`CreateOrderRequest` and `LineRequest` belong to the web adapter. They reflect the HTTP contract, not domain entities. Bean Validation rejects payloads missing order lines, with blank SKUs, or with non-positive quantities before invoking the use case.

Validation in the adapter should focus on structure and protocol limits: field types, required fields, payload lengths, date/time formats, and list size limits. These checks protect the application from malformed data and reduce conversion errors.

If a limit is a business policy, such as an order having at most 20 lines, put it in the domain when it is an invariant of every order. If a limit depends on service tier, actor, or use-case flow, the application coordinates policies and required data to decide. The adapter may reflect that limit in the request contract to fail fast, but must not be the sole authority deciding the limit.

### 3.3. Domain: source of truth for business invariants

The domain must protect valid state regardless of where data comes from. Do not attach HTTP, Spring, or JPA annotations to the domain just to share validation.

For example, quantity as a value object:

~~~java
package com.acme.shop.order.domain;

public record Quantity(int value) {
    public static final int MAX_PER_LINE = 50;

    public Quantity {
        if (value <= 0 || value > MAX_PER_LINE) {
            throw new InvalidQuantity(value);
        }
    }
}
~~~

`InvalidQuantity` is a pure Java business exception placed in the domain package:

~~~java
package com.acme.shop.order.domain;

public final class InvalidQuantity extends RuntimeException {
    public InvalidQuantity(int value) {
        super("Quantity must be between 1 and "
            + Quantity.MAX_PER_LINE + ": " + value);
    }
}
~~~

SKU can also be represented by its own type:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;

public record Sku(String value) {
    public Sku {
        Objects.requireNonNull(value, "SKU is required");
        if (value.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
    }
}
~~~

`OrderLine` accepts those already-validated types:

~~~java
package com.acme.shop.order.domain;

import java.util.Objects;

public record OrderLine(Sku sku, Quantity quantity) {
    public OrderLine {
        Objects.requireNonNull(sku);
        Objects.requireNonNull(quantity);
    }
}
~~~

The aggregate protects order-level invariants:

~~~java
package com.acme.shop.order.domain;

import java.util.List;

public final class Order {
    private final List<OrderLine> lines;

    private Order(List<OrderLine> lines) {
        this.lines = List.copyOf(lines);
    }

    public static Order place(List<OrderLine> lines) {
        if (lines == null || lines.isEmpty()) {
            throw new IllegalArgumentException(
                "An order must contain at least one line"
            );
        }
        return new Order(lines);
    }

    public List<OrderLine> lines() {
        return lines;
    }
}
~~~

Here, the rule that quantity is from 1 to 50 lives in `Quantity`; the rule that an order must have at least one line lives in `Order`. Every adapter must go through these types and factories when constructing domain objects. If another use case or a message consumer also builds an `OrderLine`, the rule is still enforced.

Do not turn every single condition into a value object or exception. Create a domain type when it carries business meaning and helps protect invariants. For simple single-point checks, an entity constructor or factory method can be enough.

### 3.4. Application: coordinating use-case preconditions

The application receives commands, builds domain objects, invokes output ports, and orchestrates execution flow. Commands do not need HTTP annotations:

~~~java
package com.acme.shop.order.application;

import java.util.List;

public record PlaceOrderCommand(List<Line> lines) {
    public PlaceOrderCommand {
        lines = List.copyOf(lines);
    }

    public record Line(String sku, int quantity) {}
}
~~~

Input ports and output ports are defined on the application side:

~~~java
package com.acme.shop.order.application.port.in;

import com.acme.shop.order.application.PlaceOrderCommand;

public interface PlaceOrderUseCase {
    void execute(PlaceOrderCommand command);
}
~~~

~~~java
package com.acme.shop.order.application.port.out;

import com.acme.shop.order.domain.Order;

public interface OrderRepository {
    void save(Order order);
}
~~~

The use case converts the command into domain objects and saves the order:

~~~java
package com.acme.shop.order.application.service;

import com.acme.shop.order.application.PlaceOrderCommand;
import com.acme.shop.order.application.port.in.PlaceOrderUseCase;
import com.acme.shop.order.application.port.out.OrderRepository;
import com.acme.shop.order.domain.Order;
import com.acme.shop.order.domain.OrderLine;
import com.acme.shop.order.domain.Quantity;
import com.acme.shop.order.domain.Sku;

public final class PlaceOrderService implements PlaceOrderUseCase {
    private final OrderRepository orders;

    public PlaceOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Override
    public void execute(PlaceOrderCommand command) {
        var lines = command.lines().stream()
            .map(line -> new OrderLine(
                new Sku(line.sku()),
                new Quantity(line.quantity())
            ))
            .toList();

        var order = Order.place(lines);
        orders.save(order);
    }
}
~~~

The example omits IDs, pricing, inventory, and transactions to focus on validation boundaries. In a real system, the application may also:

- Identify the actor and check permission to execute the use case.
- Load data via output ports to check conditions depending on current state.
- Coordinate reservations, payments, or other necessary operations.
- Translate errors from output ports into meaningful use-case outcomes.

The application should not re-verify every invariant with its own separate set of conditions and then let the domain verify them again. Let the domain protect invariants; the application coordinates information the domain cannot know on its own, such as repository state or external service responses.

### 3.5. Database: the final integrity barrier

The database protects data against application bugs, maintenance scripts, other processes, or concurrent transactions. In PostgreSQL, you can declare:

~~~sql
CREATE TABLE order_line (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL REFERENCES orders(id),
    sku VARCHAR(64) NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity BETWEEN 1 AND 50)
);
~~~

These constraints ensure:

- Each line has an ID.
- The order line references an existing order.
- SKU and quantity cannot be NULL.
- Quantity must be greater than 0.
- Quantity per line does not exceed the limit of 50 per the example policy.

The database does not replace the domain model. A `CHECK` on a single line does not guarantee the `Order` aggregate has at least one order line, because that depends on the existence of other rows. Aggregate-level rules should be protected in the domain and use-case transactions. If a multi-row invariant must be strictly enforced by the database, design an appropriate mechanism such as a constraint trigger or transaction protocol; do not assume a regular `CHECK` solves it.

The database should also not return raw SQL errors directly to users. The persistence adapter must recognize meaningful constraints and translate them into appropriate application errors.

In this example, `Quantity.MAX_PER_LINE` is a policy constant owned by the domain; the request DTO's `@Max` annotation references that constant directly. The frontend can receive the limit from a generated API schema if tooling supports it, or verify it via contract tests. SQL migrations must still hardcode the limit of 50 because the database does not read Java constants; integration tests must verify the schema constraint matches the domain value. When changing a limit, update migrations and related contracts in the same change.

## 4. Avoiding drift between duplicate checks and database constraints

An important example is email uniqueness. The application can ask the repository whether an email already exists to return a friendly message:

~~~java
if (customers.existsByEmail(email)) {
    throw new EmailAlreadyRegistered();
}
customers.save(customer);
~~~

However, checking before saving does not guarantee uniqueness when concurrent requests arrive:

~~~text
Request A: check email -> does not exist
Request B: check email -> does not exist
Request A: insert succeeds
Request B: inserts same email
~~~

Both requests can pass the check before either writes data. Therefore, the database needs a unique constraint on the normalized email value:

~~~sql
ALTER TABLE customer
    ALTER COLUMN normalized_email SET NOT NULL;

CREATE UNIQUE INDEX uq_customer_normalized_email
    ON customer (normalized_email);
~~~

If email is required, the migration must handle existing `NULL` values and set `normalized_email` to `NOT NULL` before creating the unique index; a unique index does not prevent multiple rows with `NULL` values in PostgreSQL.

Application pre-checks provide early feedback; the unique index is the final decisive barrier during concurrent writes. The persistence adapter catches violations of this constraint and maps them to `EmailAlreadyRegistered` or an appropriate conflict outcome. Do not rely on matching database error message strings; identify the specific constraint name or driver/database error code.

Normalization must be consistent. If the business treats emails as case-insensitive, define the normalization rule in a value object or domain service, store the canonical value, and place the unique constraint on that exact value. Do not let the UI lowercase by one rule, the application trim by another, and the database compare under an uncontrolled collation.

## 5. Rules for placing validation to avoid unnecessary duplication

A decision matrix helps determine ownership:

| Question | Primary location | What can other layers do? |
|---|---|---|
| Does the request match JSON structure and field types? | Adapter | UI assists valid entry; contract tests verify schema |
| Can the user fix errors immediately while typing? | UI | Server still re-validates untrusted data |
| Is Quantity within 1..50? | Domain `Quantity` | UI and adapter can give fast feedback; DB `CHECK` protects storage |
| Can an order have zero lines? | Domain `Order` | UI can block submit; transactions ensure valid write flow |
| Is the email already registered? | Application via repository; DB unique constraint guarantees concurrency | UI may display hints, never makes the final decision |
| Does the actor have permission to cancel the order? | Server-side use case/policy | UI hides action for UX; never replaces authorization |
| Does data from an external message match schema? | Integration adapter | Domain continues protecting invariants when constructing objects |

Follow these principles:

1. **One owner per business rule.** Explicitly document which entity/value object/policy owns the invariant. Other layers only reflect or guard it according to their own role.
2. **Do not bring frameworks into the domain to reuse annotations.** DTOs may use Bean Validation; the domain uses pure Java constructors, factory methods, and domain types.
3. **Never treat client-side validation as trusted.** Any request, message, or admin command can be crafted outside the UI.
4. **Let the database enforce conditions the database can guarantee.** `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, and `CHECK` are valuable; they complement the domain.
5. **Do not check one condition with multiple different algorithms.** If early feedback is needed in multiple places, share one contract or write equivalence tests to catch drift.
6. **Do not let the application become a duplicate of the domain.** The application coordinates external state and access permissions; the domain holds core rules.

For technical limits such as maximum request size, upload limits, or max items to prevent abuse, adapters can enforce their own bounds. Not every technical limit is a business invariant that needs to live in the domain.

## 6. Returning validation errors across boundaries

Errors need stable meanings so adapters can present them appropriately. An application error can carry a code, relevant field, and safe metadata:

~~~java
public record ValidationIssue(
    String code,
    String field,
    String messageKey
) {}
~~~

Example error codes:

| Error code | Meaning | REST may return | UI may display |
|---|---|---|---|
| REQUEST_FIELD_REQUIRED | Missing field per contract | 400 | Report required field |
| QUANTITY_OUT_OF_RANGE | Quantity outside 1..50 | 422 or agreed code | Report invalid quantity |
| ORDER_EMPTY | Order has no line items | 422 | Ask to add products |
| EMAIL_ALREADY_REGISTERED | Uniqueness conflict | 409 | Suggest logging in or using another email |
| ORDER_NOT_CANCELLABLE | State does not allow cancellation | 409 | Explain why it cannot be cancelled |

HTTP codes are an API contract choice; what matters is publishing them consistently and keeping the domain independent of HTTP status codes. A domain error like `InvalidQuantity` can be translated by the application into a use-case error with a stable code, which the REST adapter maps to a response and the UI adapter maps to a message.

Never return stack traces, SQL, table names, or internal system details to users. Technical details can be logged with a correlation ID for investigation. Avoid catching every exception and returning the same 400 error: validation errors, business conflicts, and system errors must be properly classified.

## 7. Testing to detect validation drift

| Scope | Test type | What to verify |
|---|---|---|
| Domain | Unit test | Value objects and aggregates reject states violating invariants |
| Application | Unit test with fake ports | Permissions, use-case conditions, and handling of output port results |
| Inbound adapter | MVC/controller test | Annotations, mappings, and request errors are translated properly |
| Persistence | Integration test | `CHECK`, `UNIQUE`, `FK`, and constraint error mapping work |
| Contract | Schema/contract test | OpenAPI or JSON Schema matches DTOs and API docs |
| End-to-end | Selective integration test | Boundaries wire together properly and errors present consistently |

Example domain test:

~~~java
@Test
void quantityMustBeWithinAllowedRange() {
    assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(0)
    );
    assertThrows(
        InvalidQuantity.class,
        () -> new Quantity(51)
    );
}
~~~

Example adapter test ensuring a request with quantity 0 is rejected before calling the use case:

~~~java
@Test
void rejectsNonPositiveQuantityAtHttpBoundary() throws Exception {
    mockMvc.perform(post("/orders")
            .contentType(MediaType.APPLICATION_JSON)
            .content("""
                {"lines":[{"sku":"SKU-1","quantity":0}]}
                """))
        .andExpect(status().isBadRequest());

    verifyNoInteractions(placeOrderUseCase);
}
~~~

Add a case for quantity 51 to verify the contract's upper bound is also enforced at the adapter.

Database tests must attempt inserting data violating `CHECK` or `UNIQUE` directly via JDBC/repository to prove the constraint actually exists in the migrated schema. Checking annotations or migration files alone is not enough to prove the database applies the constraint.

For rules reflected across multiple layers, create cross-check tests. For example, valid/invalid values in the request contract should match what the adapter expects; cases the domain must reject must not slip through any use case. You do not need to force the UI and domain to use the same validation library; you need to prove they share the same contract and the domain remains the guardian of invariants.

## 8. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Checking only in JavaScript or HTML | Direct API calls bypass validation | Validate on server and in domain |
| Cramming all checks into controllers | CLI/message use cases bypass rules | Put invariants in domain, use-case conditions in application |
| Putting framework annotations on domain entities | Policy depends on framework | Use value objects, constructors, and factory methods |
| Copying limits into multiple places uncontrolled | Each layer gradually drifts to a different value | Define source of ownership and test contracts |
| Only pre-checking email before insert | Race conditions create duplicates | Use unique constraints and handle conflicts |
| Relying solely on database constraints | Users get confusing technical errors; use case lacks early feedback | Check in domain/application and map persistence errors |
| Catching all exceptions as validation errors | Masks programming or infrastructure bugs | Classify errors and preserve system faults |
| Using one error message for all cases | UI struggles to pinpoint which field needs fixing | Use stable error codes and field paths |

Another warning sign is when domain entities can be instantiated directly from request data or an ORM without passing through invariant-protecting constructors/factories. Audit every object creation path, including mappers, deserialization, and reconstitution mechanisms.

## 9. Roadmap for auditing validation in an existing system

1. Pick a business flow and list all rules currently checked in UI, controller, service, entity, and database.
2. Classify each rule: protocol structure, domain invariant, use-case precondition, security, or storage integrity.
3. Assign a single owner for each rule and document its meaning, boundary values, and failure behavior.
4. Move invariants into the domain; keep structural checks in adapters; move decisions needing external data into the application.
5. Add or fix database constraints for integrity conditions expressible at the storage level.
6. Standardize error codes and how adapters map errors to protocols or UIs.
7. Write unit tests, adapter tests, integration tests, and contract tests for boundary cases.
8. Delete old checks only after confirming they are no longer the sole barrier protecting a rule.

When changing a business rule, update the owner first, then update reflecting contracts and any required constraints. For instance, increasing the maximum quantity limit should not just edit the UI's `max` attribute. Review domain invariants, the API contract, migrations if a matching constraint exists, and boundary tests.

## 10. Review checklist

- [ ] Every validation has a clear category: protocol, UX, domain, use case, security, or storage.
- [ ] The domain protects all critical invariants itself.
- [ ] The application coordinates conditions depending on external state and use-case permissions.
- [ ] Adapters check request structure and map errors without containing business policy.
- [ ] The UI only assists with early feedback; the server never trusts client data.
- [ ] The database has constraints for integrity and uniqueness that must hold under concurrent writes.
- [ ] Constraint errors are translated into meaningful error codes without exposing database internals.
- [ ] API contracts and client validations are tested to prevent drift.
- [ ] Tests exist for boundary values, null/missing data, invalid states, and critical race conditions.
- [ ] No domain object creation path bypasses invariant-protecting constructors or factories.

## 11. Applied exercise

A sales system allows placing orders via web and REST API. Currently, the web limits quantity per line from 1 to 50, the REST API only checks quantity greater than 0, the domain has no `Quantity` value object, and the database only declares the `quantity` column as `INTEGER NOT NULL`. Two concurrent requests can also create two customers with the same email.

Propose a remediation plan following Clean Architecture.

In your solution:

1. Classify each current check and identify where the valid quantity rule belongs.
2. Specify which validation belongs in the UI, request DTO, domain, and database.
3. Propose how to protect the maximum quantity limit so web and REST cannot apply two different values.
4. Explain why checking email existence in the application is insufficient and propose an appropriate database constraint.
5. Describe how the persistence adapter translates a unique violation into a safe business/API error.
6. Propose domain, controller, contract, and integration tests to prove the boundaries are consistent.

A good design clearly names the owner of each rule, how other layers reflect that rule, and the final line of defense protecting data against untrusted requests or concurrent operations.
