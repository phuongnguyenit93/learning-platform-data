# Distinguishing Object Validation, Business Rules, and Database Constraints

In a Java application using JPA, the requirement that "data must be valid" is typically implemented through multiple distinct mechanisms. A `sku` field that cannot be blank, a product that can only be published once approved, and a database that must not contain two products with the same code within a single shop are **three fundamentally different requirements**, even though all of them may loosely be called *validation*.

Consider three questions:

1. **Object validation:** Do the values currently held in a Java object or request DTO conform to the expected format, type, and local conditions?
2. **Business rule / domain invariant:** Is the requested operation allowed given the current state and business context?
3. **Database constraint:** Which states must never be allowed to exist in the rows or relationships persistently stored by the database?

Example:

```java
public record CreateProductRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @DecimalMin("0.00") BigDecimal price
) {}
```

The code above checks input data for simple shape and value rules. However, it **does not prove** that `sku` has not already been used by someone else in another request, and **does not prove** that the account calling the API has permission to create products in this shop.

A business service can check permissions, determine valid state, and construct the entity. Yet even if the service queries `existsBySku(...)` to ensure the code does not exist yet, **two concurrent transactions can both observe "does not exist"**. The database still needs a real `UNIQUE` constraint to block duplicates when both execute `INSERT`.

This is the core idea of **"Distinguishing Object Validation, Business Rules, and Database Constraints"**, in the **Data Validation** chapter under **Data Persistence Relational Access ORM JPA**: each layer has its own responsibility, execution timing, observability, and limits. A sound system does not pick one of the three; it **coordinates them so errors are caught early, business logic stays explicit, and the database cannot persist forbidden states**.

The examples use Java 17+, Jakarta Persistence (`jakarta.persistence`), and Jakarta Bean Validation (`jakarta.validation`). Some examples use Spring Data JPA or Spring MVC and are noted accordingly. DDL syntax is illustrative; SQL dialects, exception-throwing mechanisms, and flush/commit timing must be verified against the actual database and JPA provider.

---

## 1. The Big Picture: Three Layers, Three Kinds of Questions

Consider a product creation API:

```text
HTTP POST /shops/7/products
       │
       ▼
Request DTO
  - sku must contain characters
  - name must not be blank
  - price must be nonnegative
       │
       ▼
Application / domain service
  - does the caller have permission to create products for shop #7?
  - is the shop active and allowed to sell?
  - does a new product start in DRAFT status?
  - does it violate any catalog policy?
       │
       ▼
JPA EntityManager / transaction
  - persist(Product)
  - flush / commit
       │
       ▼
Database constraints
  - PRIMARY KEY(id)
  - NOT NULL(sku, name, price, shop_id)
  - CHECK(price >= 0)
  - UNIQUE(shop_id, normalized_sku)
  - FOREIGN KEY(shop_id) REFERENCES shops(id)
       │
       ▼
Data committed or transaction fails
```

A request can be rejected at any layer. Early rejection is valuable for user experience and load reduction, but **must not be confused with guaranteeing the final invariant in the database**.

### Quick Distinction Table

| Aspect | Object Validation | Business Rule | Database Constraint |
| --- | --- | --- | --- |
| Primary question | "Is this value valid?" | "Is this operation allowed in the current context?" | "Is this data state allowed to be persisted?" |
| Data typically needed | Fields of a DTO/entity, sometimes multiple fields of the same object | Entity/aggregate, state, permissions, time, related data | Rows, columns, keys, relationships, transactions |
| Typical tools | Jakarta Bean Validation, type checks, parsing | Domain methods, services, policies, authorization, locking | NOT NULL, CHECK, UNIQUE, FK, PK, triggers, constraints |
| When it runs | API boundary, Validator invocation, lifecycle validation | When executing a use case/command inside a transaction | When the DB executes SQL, or at commit for deferred constraints |
| Can it check format? | Very well suited | Possible, but should not duplicate needlessly | Only what SQL constraints can express |
| Can it check user permissions? | Insufficient context | Yes, at the authorization/application layer | Does not replace authorization |
| Prevents race conditions on concurrent INSERTs? | No | Not with `exists(...)` alone | A real UNIQUE constraint can protect |
| Applies to JDBC/native writers? | Not automatically | Not if the writer bypasses the service | Yes, if DB constraints remain enabled |
| Error experience | Can return per-field errors | Can return action-specific business errors | Requires translating DB errors into safe messages |
| Protects data when another app writes to the DB | No | Not if the other app bypasses the policy | Yes, for invariants enforced by the DB |

A useful principle: **validate objects and business rules as early as possible, but invariants that can be expressed with database constraints must be protected in the database itself**.

## 2. No Single Layer Completely Replaces the Other Two

Using Bean Validation alone:

```java
@NotBlank
private String sku;
```

cannot prevent two transactions from concurrently creating the same code as long as neither code is blank.

Using business logic alone:

```java
if (!repository.existsByShopIdAndSku(shopId, sku)) {
    repository.save(product);
}
```

cannot prevent a race between the check and the INSERT if the unique constraint is missing.

Using the database alone:

```sql
CONSTRAINT ck_price_nonnegative CHECK (price >= 0)
```

can reject negative prices, but the user only learns "constraint violated" after submitting the request, lacks friendly error messages, and has no logic such as "only administrators may change prices."

Therefore, the right combination is:

```text
Validation detects simple errors early
          +
Domain/service enforces business logic and permissions
          +
Database constraints keep stored state safe
          +
Transactions / locking protect correctness under concurrency
```

Do not assume that placing annotations on an entity automatically collapses these layers into one.

---

## 3. Running Example: Per-Shop Product

Suppose a system manages multiple shops. A product has:

- `id`: identifier.
- `shopId`: owning shop.
- `sku`: product code managed by the shop.
- `name`: display name.
- `price`: nonnegative selling price.
- `status`: `DRAFT`, `APPROVED`, or `PUBLISHED`.
- `version`: optimistic locking guard.
- `approvedAt`: approval timestamp if approved.

Business requirements:

1. SKU is nonblank and normalized.
2. Price is nonnegative.
3. A shop cannot have two Products with the same normalized SKU.
4. Only an approved Product can be published.
5. The user must be authorized to modify Products of the corresponding shop.
6. An update from a stale version must not silently overwrite a newer update on a version conflict.

Part of this can be checked on the object, part requires a domain policy, and part requires DB constraint/transaction support.

### Table Model

```sql
CREATE TABLE shops (
    id BIGINT PRIMARY KEY,
    active BOOLEAN NOT NULL
);

CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    shop_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(14, 2) NOT NULL,
    status VARCHAR(30) NOT NULL,
    approved_at TIMESTAMP NULL,
    version BIGINT NOT NULL,

    CONSTRAINT fk_product_shop
        FOREIGN KEY (shop_id) REFERENCES shops(id),

    CONSTRAINT uq_product_shop_sku
        UNIQUE (shop_id, sku),

    CONSTRAINT ck_product_price
        CHECK (price >= 0),

    CONSTRAINT ck_product_status
        CHECK (status IN ('DRAFT', 'APPROVED', 'PUBLISHED')),

    CONSTRAINT ck_product_published_approved
        CHECK (
            status <> 'PUBLISHED'
            OR approved_at IS NOT NULL
        )
);
```

The SQL above illustrates the **constraint intent**, not a complete migration script that runs verbatim on every database. Boolean syntax, identity generation, check constraints, and Unicode/collation depend on the dialect.

Some invariants can be encoded in the database (`price >= 0`, unique SKU), but **who has permission to publish**, whether an approval is still valid, or whether an internal workflow must be followed remain application rules.

## 4. Layer One: Object and Request DTO Validation

**Object validation** asks whether an instance satisfies conditions on its fields and structure.

Example DTO:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

public record CreateProductRequest(
    @NotBlank
    @Size(max = 80)
    String sku,

    @NotBlank
    @Size(max = 200)
    String name,

    @NotNull
    @DecimalMin("0.00")
    BigDecimal price
) {}
```

These annotations provide local answers:

- Is SKU blank?
- Does SKU exceed the length limit?
- Does Name contain characters?
- Is Price null or negative?

What they **do not tell us**:

- Is SKU unique within the shop?
- Is the user authorized to create for the shop?
- Is the shop currently active?
- Does the product category require special approval?
- Is another record being updated concurrently?

That is the boundary between shape validation and business/database correctness.

## 5. Bean Validation and JPA Are Two Separate Specifications

JPA defines entity mapping and the persistence lifecycle. Jakarta Bean Validation defines constraints and the validation of Java objects.

Example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.validation.constraints.NotBlank;

@Entity
public class Category {

    @Id
    private Long id;

    @NotBlank
    private String name;
}
```

`@Entity` comes from Jakarta Persistence; `@NotBlank` comes from Jakarta Validation.

If the runtime has a Bean Validation provider and JPA validation integration is appropriately configured, validation can run automatically during lifecycle persistence operations. However, **do not assume every `@NotBlank` is guaranteed to be checked whenever arbitrary Java code mutates an entity field**.

Object validation can be invoked explicitly:

```java
Validator validator =
    Validation.buildDefaultValidatorFactory()
        .getValidator();

Set<ConstraintViolation<CreateProductRequest>> violations =
    validator.validate(request);
```

In a production application, `ValidatorFactory` should be managed as a shared resource configured by the container/framework and closed at lifecycle end, rather than building a new factory for each HTTP request.

### A Real Bean Validation Provider Is Required

Having the `jakarta.validation-api` dependency for annotations and APIs **is not enough** without a matching runtime implementation. For example, an application may use Hibernate Validator, which is a **Bean Validation provider**, not identical to the Hibernate ORM JPA provider.

## 6. Common Object Validation Annotations

| Constraint | Basic Meaning | Limits to Remember |
| --- | --- | --- |
| `@NotNull` | Reference must not be null | Does not forbid empty strings |
| `@NotBlank` | CharSequence is not null and contains at least one non-whitespace character | Does not check uniqueness |
| `@NotEmpty` | String/collection/map/array is not empty | Not synonymous with "not all spaces" |
| `@Size(min,max)` | Checks size of string/collection/array | Does not replace DB column length by itself |
| `@Min`/`@Max` | Numeric bounds | Must be applied to compatible types |
| `@DecimalMin`/`@DecimalMax` | Compares decimal against bound | Does not replace DB CHECK |
| `@Positive`/`@PositiveOrZero` | Positive / nonnegative | Null usually requires a separate `@NotNull` |
| `@Digits(integer,fraction)` | Limits digit counts | DB precision/scale must still match |
| `@Pattern` | Matches regex | Does not canonicalize data automatically |
| `@Email` | Checks email structure per constraint provider | Does not verify email exists/is unique |
| `@Past`/`@Future` | Relation to current time | Needs an appropriate clock/timezone policy |
| `@Valid` | Cascaded object validation | Not equivalent to JPA cascade persist/remove |
| `@AssertTrue` | A boolean condition must be true | Suits simple invariants; does not manage transactions |

Not every annotation is valid on every type. For instance, `@NotBlank` cannot be placed on `BigDecimal`; `@Size` is not how you bound a numeric type.

### Null Semantics

Many constraints such as `@Size` and `@PositiveOrZero` treat null as valid and leave presence checking to `@NotNull`. Thus:

```java
@PositiveOrZero
private BigDecimal price;
```

must not be considered equivalent to:

```java
@NotNull
@PositiveOrZero
private BigDecimal price;
```

When data must not be missing, combine the appropriate constraints.

## 7. Request Validation Must Be Triggered at the Boundary

In Spring MVC, for example:

```java
@PostMapping("/shops/{shopId}/products")
public ResponseEntity<ProductView> create(
        @PathVariable Long shopId,
        @Valid @RequestBody CreateProductRequest request) {

    ProductView created =
        productService.create(shopId, request);

    return ResponseEntity.status(HttpStatus.CREATED)
        .body(created);
}
```

`@Valid` instructs Spring to trigger Bean Validation on the request body when the framework is properly configured. In JAX-RS/Jakarta REST or a CLI worker, the triggering mechanism may differ.

Important points:

- Validation at the controller helps report errors early.
- The service must still check permissions and business rules.
- The database must still enforce constraints.
- Never assume every data writer goes through this endpoint.
- An event consumer, scheduled job, or admin tool may call the service directly.

If the business requires the service to protect invariants even outside HTTP, design explicit service/domain validation rather than relying solely on `@Valid` in the controller.

## 8. Bean Validation Can Check Multiple Fields in One Object

For example, a discount range requirement:

```java
public record DiscountRequest(
    @NotNull BigDecimal originalPrice,
    @NotNull BigDecimal discountedPrice
) {}
```

A rule is `discountedPrice <= originalPrice`. This rule needs to inspect **two fields of the same object**. You can use:

- A class-level custom Bean Validation constraint.
- `@AssertTrue` on an appropriate boolean method.
- A domain value object with a validating constructor.
- Application service validation if the semantics depend on context.

Simple example:

```java
public record DiscountRequest(
    @NotNull BigDecimal originalPrice,
    @NotNull BigDecimal discountedPrice
) {

    @AssertTrue(message = "Discounted price exceeds original")
    public boolean isDiscountValid() {
        return originalPrice == null
            || discountedPrice == null
            || discountedPrice.compareTo(originalPrice) <= 0;
    }
}
```

Here, temporarily accepting null in the predicate allows `@NotNull` to report missing-field errors separately instead of throwing a `NullPointerException` when the validator runs constraints in an unspecified order.

**Cross-field object validation still does not solve race conditions or cross-row invariants in the database.**

## 9. When to Use a Custom Constraint?

If multiple DTOs require a SKU in the format:

```text
SKU = uppercase letters, digits, hyphens
Length from 4 to 40 characters
```

You can use `@Pattern`:

```java
@Pattern(regexp = "[A-Z0-9-]{4,40}")
String sku
```

If the rule is complex and reused, define a custom annotation + `ConstraintValidator`. However:

- A custom validator is not the default place to call a repository to check SKU uniqueness.
- A uniqueness query inside a validator still has a race condition.
- A validator must be deterministic and not depend on mutable global state.
- If the rule is a domain state transition, a domain method usually expresses it better.
- If the rule varies by tenant/config, a service or policy object may fit better than a static annotation.

**Custom constraints are useful for reusable object-shape rules, not an excuse to push all business logic into reflection/validation annotations.**

## 10. Validation Groups: Same Object, Multiple Contexts

In Jakarta Bean Validation, constraints can be grouped:

```java
public interface OnCreate {}
public interface OnUpdate {}
```

Example:

```java
public class ProductForm {

    @NotBlank(groups = OnCreate.class)
    private String sku;

    @NotNull(groups = {OnCreate.class, OnUpdate.class})
    @PositiveOrZero(groups = {OnCreate.class, OnUpdate.class})
    private BigDecimal price;
}
```

Invocation:

```java
validator.validate(form, OnCreate.class);

validator.validate(form, OnUpdate.class);
```

Keep in mind:

- Constraints without explicit `groups` belong to the `Default` group.
- Calling a group explicitly does not automatically validate all `Default` constraints unless a group sequence or group inheritance is configured accordingly.
- Validation groups split validation scenarios, but they do not define field update permissions.
- Do not use a single monolithic entity/DTO with excessive groups instead of dedicated command DTOs when an API has distinct operations.

For instance, separate `CreateProductCommand` and `ChangePriceCommand` types are usually clearer and safer than one `ProductDto` shared across create, update, and publish.

## 11. Cascaded `@Valid` Differs from JPA Cascade

A nested request:

```java
public record AddressRequest(
    @NotBlank String street,
    @NotBlank String city
) {}

public record CustomerRequest(
    @NotBlank String name,
    @Valid @NotNull AddressRequest address
) {}
```

`@Valid` requests validation of the `address` object when validating `CustomerRequest`.

In JPA:

```java
@OneToMany(cascade = CascadeType.PERSIST)
private List<OrderLine> lines;
```

`CascadeType.PERSIST` is a **persistence operation propagation rule**, not a Bean Validation annotation.

Do not confuse them:

- `@Valid`: cascades validation into nested objects when invoked.
- `CascadeType.PERSIST`: cascades JPA persist to related entities.
- `orphanRemoval`: handles orphan entity lifecycle deletion.
- `@EntityListeners`: callbacks around the JPA lifecycle.

These mechanisms can work together, but they are not interchangeable. `@Valid` on a request does not persist `Address`, and `CascadeType.PERSIST` does not guarantee children satisfy all Bean Validation constraints if validation is not enabled or configured properly.

## 12. Validation in the JPA Lifecycle: Pre-Persist, Pre-Update

With Bean Validation integration enabled, JPA can trigger validation on an entity before certain lifecycle operations such as persist and update.

Example:

```java
@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue
    private Long id;

    @NotBlank
    @Column(nullable = false)
    private String name;

    @NotNull
    @PositiveOrZero
    @Column(nullable = false)
    private BigDecimal price;
}
```

Usage:

```java
em.getTransaction().begin();

Product product = new Product(...);

em.persist(product);

em.flush(); // Bean Validation failure may be detected here.

em.getTransaction().commit();
```

Do not assume a constraint will throw an exception immediately when calling:

```java
product.setPrice(new BigDecimal("-1"));
```

A regular setter does not automatically invoke `Validator`. Validation can run at a framework boundary, in code that explicitly calls a validator, or during JPA lifecycle validation when enabled.

**The exception may be thrown at persist, flush, or commit depending on the action and provider**, so transaction error handling must cover the commit boundary, not just the setter.

## 13. `validation-mode` in the Persistence Unit

Jakarta Persistence allows configuring Bean Validation integration, for example:

```xml
<persistence-unit name="shopPU">
    <validation-mode>AUTO</validation-mode>
</persistence-unit>
```

The modes:

| ValidationMode | Intent |
| --- | --- |
| `AUTO` | Uses validation integration when a provider is present per specification |
| `CALLBACK` | Requires lifecycle validation callback integration |
| `NONE` | Does not perform automatic lifecycle Bean Validation under this mode |

Key points to understand:

- `NONE` **does not mean** explicit `Validator.validate(...)` calls are forbidden.
- `CALLBACK` requires a compatible Bean Validation provider; without the required implementation/runtime dependencies, bootstrap can fail.
- `AUTO` depends on whether the provider is discoverable and the integration context.
- Application servers or Spring may supply additional configuration.
- JPA validation mode **does not disable database NOT NULL/UNIQUE/CHECK/FK constraints**.

If a controller validation test passes, yet persisting the entity directly in a batch job still stores invalid values, check whether JPA Bean Validation integration is active and whether the DB schema actually has the constraints.

## 14. JPA Lifecycle Groups

JPA defines standard properties for validation groups on lifecycle operations, for example:

```properties
jakarta.persistence.validation.group.pre-persist
jakarta.persistence.validation.group.pre-update
jakarta.persistence.validation.group.pre-remove
```

Corresponding groups can be configured to control which constraints are automatically validated during the JPA lifecycle, depending on version, provider, and runtime.

General meaning:

- Pre-persist: verifies the entity before the INSERT lifecycle.
- Pre-update: verifies the entity when JPA prepares an UPDATE.
- Pre-remove: an appropriate group can be configured for removal; by default, do not assume all create/write constraints are validated before DELETE.
- A Java `@PrePersist` callback is not itself equivalent to full Bean Validation integration.

**Do not confuse JPA validation lifecycle hooks with validation groups on HTTP DTOs.** They share the underlying Bean Validation API, but differ in timing, target objects, and configuration.

## 15. Why Not Put Every Constraint on the Entity?

One entity is used across many use cases:

- Creating a Product.
- Renaming a Product.
- Changing price.
- Approving.
- Publishing.
- Deleting or discontinuing.

A field may be required in one command yet meaningless in another. Forcing all rules into entity annotations easily leads to:

- Requiring fields unrelated to the operation.
- Overly complex validation groups.
- Inability to express state transitions cleanly.
- Cramming repositories/transactions into custom validators.
- Late validation only at flush time.
- Conflating HTTP input shape with database persistence shape.

A pragmatic approach:

1. Request DTO constraints validate each operation's input.
2. Domain methods enforce Product/aggregate invariants.
3. Services check permissions and related DB state.
4. Entity-level constraints protect local properties meaningful to the managed lifecycle.
5. Database constraints keep persisted state safe.

There is no need to duplicate every annotation identically on both DTO and entity; checks are placed according to responsibility, while critical DB invariants always keep the final layer.

---

## 16. Layer Two: What Is a Business Rule?

A **business rule** concerns business meaning, not just data shape.

Examples:

- Only an account with the shop's admin role may create a Product for that shop.
- A suspended shop cannot publish Products.
- A Product must be approved before it can be published.
- Refunds are allowed only when the Payment has settled.
- An Order cannot be cancelled after shipment has been delivered.
- Discounts cannot exceed the threshold allowed by the customer-tier policy.
- One person cannot book overlapping time slots.
- A customer's total credit exposure must not exceed the applicable policy limit.

Some business rules can still be expressed as predicates on an entity, but **the right place to enforce them is usually the domain model or application service**, where the operation and context are known.

### State Transition Example

```text
DRAFT ──approve──► APPROVED ──publish──► PUBLISHED
   ▲                    │                    │
   └──request changes───┘                    └──unpublish──► DRAFT
```

Not every transition is permitted. Simply checking `status IN (...)` in the DB does not enforce valid transitions: it only checks membership in the allowed value set.

## 17. Placing Invariants in Domain Methods

Illustrative Product entity:

```java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @Column(nullable = false)
    private Long shopId;

    @Column(nullable = false, length = 80)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 30)
    private ProductStatus status;

    private Instant approvedAt;

    protected Product() {}

    public Product(
            Long shopId,
            String sku,
            String name,
            BigDecimal price) {

        this.shopId = Objects.requireNonNull(shopId);
        this.sku = ProductSku.normalize(sku);
        this.name = requireName(name);
        setPrice(price);
        this.status = ProductStatus.DRAFT;
    }

    public void setPrice(BigDecimal value) {
        Objects.requireNonNull(value);
        if (value.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be nonnegative"
            );
        }
        this.price = value;
    }

    public void approve(Instant approvedAt) {
        if (status != ProductStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft products can be approved"
            );
        }
        this.approvedAt =
            Objects.requireNonNull(approvedAt);
        status = ProductStatus.APPROVED;
    }

    public void publish() {
        if (status != ProductStatus.APPROVED
                || approvedAt == null) {
            throw new IllegalStateException(
                "Product must be approved first"
            );
        }
        status = ProductStatus.PUBLISHED;
    }

    public Long getId() { return id; }
    public Long getShopId() { return shopId; }
    public String getSku() { return sku; }
    public ProductStatus getStatus() { return status; }

    private static String requireName(String value) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        return value.trim();
    }
}
```

Enum:

```java
public enum ProductStatus {
    DRAFT,
    APPROVED,
    PUBLISHED
}
```

`ProductSku.normalize(...)` is a value-object/helper illustrated later.

### What Domain Methods Control

- `publish()` cannot be called while status is still DRAFT.
- A negative price cannot be set through the method.
- A new Product starts as DRAFT via the factory/constructor.
- Approval has explicit semantics and requires a timestamp.

However, JPA can hydrate an entity from the database using the no-arg constructor and field access; **do not assume every value entering an entity necessarily passes through public business constructors or setters**. That is one reason database constraints and appropriate entity-level validation are needed.

## 18. Business Rules Can Depend on Multiple Entities

Consider the rule:

> "Publish a Product only if the Shop is active and the caller has Shop admin permission."

A single Product object does not hold enough information. An application service can do:

```java
@Transactional
public ProductView publish(
        Long shopId,
        Long productId,
        UserPrincipal actor) {

    permissionService.requireShopAdmin(actor, shopId);

    Shop shop = shopRepository.findById(shopId)
        .orElseThrow(ShopNotFoundException::new);

    if (!shop.isActive()) {
        throw new BusinessRuleViolation(
            "Shop is not active"
        );
    }

    Product product = productRepository
        .findByIdAndShopId(productId, shopId)
        .orElseThrow(ProductNotFoundException::new);

    product.publish();

    return toView(product);
}
```

This is Spring-style pseudocode: repository types, `UserPrincipal`, exceptions, `ProductView`, and `permissionService` are application abstractions. `@Transactional` comes from Spring if using Spring's transaction manager.

Key points:

- Permissions are checked against the actor and shop.
- Whether the shop is currently active is a condition from another entity.
- The Product transition is checked inside the domain method.
- Changes are persisted within the transaction.
- If shop status can change concurrently, consider a concurrency policy to ensure the precondition remains protected.

Do not put `shopRepository.findById(...)` inside an `@AssertTrue` on `Product` just to force every rule into Bean Validation.

## 19. Domain Invariants and Database CHECK Constraints Can Complement Each Other

Rule:

> "A Product in PUBLISHED status must have `approvedAt`."

In the domain:

```java
public void publish() {
    if (status != ProductStatus.APPROVED
            || approvedAt == null) {
        throw new IllegalStateException("Not approved");
    }

    status = ProductStatus.PUBLISHED;
}
```

In the DB:

```sql
CONSTRAINT ck_product_published_approved
CHECK (
    status <> 'PUBLISHED'
    OR approved_at IS NOT NULL
)
```

The two layers provide different value:

- The domain method enforces the semantic transition and reports an understandable error.
- The DB CHECK prevents a writer that bypasses the domain method from storing a PUBLISHED Product with a null `approved_at`.

However, the DB CHECK above **cannot enforce** the transition history "must go from DRAFT to APPROVED then PUBLISHED" if a writer directly sets `status=PUBLISHED` and a non-null `approved_at`. Protecting historical or cross-transaction rules requires service workflows, append-only audit logs, triggers/transition tables, or concurrency policies as needed.

**State data constraints** and **state transition rules** are not the same kind of condition.

## 20. Access Control Is Not Object Validation

Example request:

```json
{
  "sku": "ABC-123",
  "name": "Keyboard",
  "price": 150000
}
```

The object may be completely valid. Yet the caller is not an admin of the shop. The outcome must be an **authorization failure**, not "invalid SKU."

Do not use:

```java
@AssertTrue
boolean isAuthorized() {
    return CurrentUserContext...;
}
```

on an entity to make authorization decisions, because:

- Entities should not depend on HTTP threads or security principals.
- There are non-HTTP entrypoints: CLI, batch jobs, event consumers.
- JPA callbacks may run at flush, not where authorization decisions belong.
- Permissions may change while a request is in flight.
- A DB trigger does not automatically replace user-level authorization without full trusted context.

Place authorization in the application service/security boundary and use **tenant-scoped queries** when loading entities to avoid operating on objects belonging to another shop.

## 21. Domain Logic May Need Consistent Concurrent Data

Inventory example:

```java
if (inventory.getAvailableQuantity() >= requested) {
    inventory.reserve(requested);
}
```

The rule "cannot sell more than available stock" does not merely check that the request field is nonnegative. It depends on the **current state** of `InventoryItem` and competing transactions.

One approach using optimistic locking:

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    @Version
    private Long version;

    private int availableQuantity;

    public void reserve(int requested) {
        if (requested <= 0) {
            throw new IllegalArgumentException();
        }
        if (availableQuantity < requested) {
            throw new InsufficientStockException();
        }
        availableQuantity -= requested;
    }
}
```

If two transactions load the same version and both update it, JPA can detect the conflict at flush/commit via `@Version`.

One approach using a pessimistic lock:

```java
InventoryItem item = em.find(
    InventoryItem.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);

item.reserve(requested);
```

One approach using atomic SQL:

```sql
UPDATE inventory_items
SET available_quantity = available_quantity - :requested
WHERE id = :id
  AND available_quantity >= :requested;
```

After conditional SQL, verify the expected affected row count. **Simply reading the stock count and checking it in the service is not enough to prevent races.**

## 22. Why Is `existsBy...` Not a UNIQUE Constraint?

Suppose Shop #7 does not yet have SKU `ABC-123`.

```text
Transaction A                            Transaction B
      │                                         │
SELECT EXISTS(sku='ABC-123') → false           │
      │                                SELECT EXISTS(...) → false
      │                                         │
INSERT SKU='ABC-123'                           │
      │                                 INSERT SKU='ABC-123'
      │                                         │
COMMIT                                      COMMIT
```

Without a database unique constraint, both INSERTs may be accepted depending on transaction isolation and execution.

**`existsByShopIdAndSku` is only a convenient check of observed state**; it does not protect the window after the SELECT.

With:

```sql
UNIQUE (shop_id, sku)
```

the database must reject one of the two duplicate outcomes when uniqueness is enforced, even if both requests passed object validation and the business pre-check.

### Should You Still Pre-Check Uniqueness?

Yes, to return an easy-to-understand error early for most requests:

```java
if (repository.existsByShopIdAndSku(shopId, normalizedSku)) {
    throw new SkuAlreadyExistsException();
}
```

But always keep DB UNIQUE and handle **write/commit-time violations** as the final safeguard. Never treat a pre-check as sufficient.

---

## 23. Layer Three: What Is a Database Constraint?

Database constraints define table/relation states that the database will not allow to be stored.

Common constraints:

- `PRIMARY KEY`: uniquely identifies each row and is non-null.
- `NOT NULL`: column requires a non-null value.
- `UNIQUE`: uniqueness over a column or combination of columns, with the DB's null/collation semantics.
- `FOREIGN KEY`: references an existing valid row in a related table.
- `CHECK`: boolean condition on row data within DB capabilities.
- `DEFAULT`: default value when SQL INSERT omits the column, not a general validator.
- Generated columns/constraints, exclusion constraints, filtered indexes, or triggers: advanced capabilities depending on the database.

Example table:

```sql
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    shop_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    price DECIMAL(14,2) NOT NULL,

    CONSTRAINT fk_product_shop
        FOREIGN KEY (shop_id) REFERENCES shops(id),

    CONSTRAINT uq_product_shop_sku
        UNIQUE (shop_id, sku),

    CONSTRAINT ck_product_price_nonnegative
        CHECK (price >= 0)
);
```

The database applies constraints when executing SQL or at the point defined by the engine. Constraints still protect data **when a JDBC batch or another application bypasses the Java service**.

## 24. `NOT NULL` and `@NotNull` Are Different

JPA mapping:

```java
@NotNull
@Column(nullable = false)
private BigDecimal price;
```

Two annotations at different layers:

| Declaration | Belongs To | Meaning |
| --- | --- | --- |
| `@NotNull` | Bean Validation | Checks Java property is non-null when validation runs |
| `@Column(nullable = false)` | JPA mapping metadata | Describes column nullability, commonly used in DDL generation and provider mapping |
| `price DECIMAL(...) NOT NULL` | Database schema | DB actually rejects SQL NULL values |

Do not assume `@Column(nullable=false)` replaces Bean Validation on every request or **automatically ensures the production schema already has NOT NULL**. If the production schema is managed by migrations, verify that the migration actually applied the constraint.

Likewise, `@NotNull` only runs when validation is triggered. Direct native SQL can still INSERT NULL if the DB lacks NOT NULL.

### Primitive Default Values

`int quantity` cannot be null in Java, but defaults to `0`. If the business requires `quantity > 0`, `@NotNull` is meaningless for a primitive; use `@Positive`/domain methods and a DB CHECK as needed.

## 25. `@Size` and Column Length

Example:

```java
@NotBlank
@Size(max = 200)
@Column(length = 200, nullable = false)
private String name;
```

Here:

- `@Size(max=200)` checks the length of a Java `CharSequence` via Bean Validation.
- `@Column(length=200)` is mapping/schema metadata defining column length.
- `VARCHAR(200)` in the DB is the length limit according to database semantics (characters/bytes/collation/dialect).

Do not assume `String.length()`, "visible character count," and database byte length always match for Unicode or emoji. If the API has specific limits on grapheme clusters or bytes, define explicit logic and test against the target RDBMS and encoding.

The final guarantee requires an actual schema constraint and error handling if the DB rejects overly long strings.

## 26. Precision, Scale, and Pricing Rules

Example:

```java
@NotNull
@DecimalMin("0.00")
@Digits(integer = 12, fraction = 2)
@Column(
    nullable = false,
    precision = 14,
    scale = 2
)
private BigDecimal price;
```

Here:

- `@DecimalMin("0.00")` checks for a nonnegative price.
- `@Digits(integer=12, fraction=2)` checks digit structure.
- `@Column(precision=14, scale=2)` expresses column metadata.
- `DECIMAL(14,2) CHECK(price >= 0)` protects database state.

You need a policy for rounding and monetary units. For example, if input is `12.345` and the currency allows two decimal places, the application must decide whether to **reject, round HALF_UP, or apply another rule**; do not leave it to the database to round silently.

`BigDecimal` supports decimal precision, yet a valid `BigDecimal` can still violate business rules if it is too large, negative, or in the wrong currency.

## 27. `UNIQUE` and SKU Normalization

Suppose:

```text
abc-123
ABC-123
 ABC-123
```

Should these be treated as one SKU or three distinct SKUs? That is the application's **canonicalization rule**.

Value object:

```java
public final class ProductSku {

    private ProductSku() {}

    public static String normalize(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }

        String value = raw.trim().toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z0-9-]{4,40}")) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        return value;
    }
}
```

If the application always stores normalized SKUs:

```sql
UNIQUE (shop_id, sku)
```

then database uniqueness protects the normalized values.

However, if writers bypass normalization, they might store lowercase or differing whitespace that the DB collation still treats as distinct. You may need:

- A functional unique index on `LOWER(TRIM(sku))`.
- A generated normalized column with a unique constraint.
- A database check on allowed format.
- A case-insensitive collation when semantics match.
- A consistent write-path convention with tests.

**A unique constraint enforces uniqueness on the values/collation the DB sees; it does not understand "same SKU" if normalization is inconsistent.**

## 28. Per-Tenant or Scoped UNIQUE

A common mistake:

```sql
UNIQUE (sku)
```

in a multi-shop system. It prevents two different shops from using the same code, which may violate business requirements.

If uniqueness is only within each shop:

```sql
CONSTRAINT uq_product_shop_sku
UNIQUE (shop_id, sku)
```

The service operation must pass/check a trusted `shopId`:

```java
Product product = new Product(
    authorizedShopId,
    normalizedSku,
    name,
    price
);
```

Do not simply trust a client-supplied `shopId` from the request body and create the Product. Authorization and tenant scoping belong to the service; the unique constraint protects an **identity scope** in the DB.

### Soft Delete and Partial Uniqueness

If soft-deleted products allow reusing a SKU, the rule may be "each shop has at most one active product per SKU."

Databases supporting **partial/filtered unique indexes** can express:

```sql
-- Illustrative SQL for a dialect supporting partial unique indexes.
CREATE UNIQUE INDEX uq_active_sku
ON products(shop_id, sku)
WHERE deleted_at IS NULL;
```

This is **DB-specific**, not portable DDL across every JPA provider. If partial indexes are unsupported, use an alternative design and an explicit migration.

## 29. NULL with UNIQUE and CHECK Can Be Surprising

Different databases apply different semantics to multiple NULL values in unique keys. Do not assume:

```sql
UNIQUE(email)
```

forbids multiple rows with NULL email across all RDBMSs.

If email is required, add:

```sql
email VARCHAR(320) NOT NULL
```

and appropriate uniqueness. If optional, define clearly whether multiple NULLs are allowed and verify on the target DB.

With CHECK:

```sql
CHECK (price >= 0)
```

SQL three-valued logic may allow NULL because the condition evaluates to UNKNOWN rather than FALSE, depending on constraint semantics. So if price cannot be null, you still need:

```sql
price DECIMAL(14,2) NOT NULL,
CHECK (price >= 0)
```

**CHECK and NOT NULL complement each other**; do not omit either without accounting for SQL NULL semantics.

## 30. FOREIGN KEY Does Not Replace Business Checks

Example where a Product belongs to a Shop:

```sql
FOREIGN KEY (shop_id) REFERENCES shops(id)
```

This constraint ensures `shop_id` references an existing Shop (according to constraint settings and transaction semantics).

It **does not guarantee**:

- The Shop is active.
- The user is permitted to create Products in the Shop.
- The Shop has not exceeded its product quota.
- The Shop belongs to an organization with a valid contract.
- The Product status is allowed to change.

Those conditions usually belong in the application/domain service, or—if they truly must be DB-enforced—require dedicated schemas, locking, triggers, or constraints.

Putting `@ManyToOne(optional=false)` and `@JoinColumn(nullable=false)` provides useful ORM metadata, but the actual foreign key must exist in the DB schema if protection against external writers is required.

## 31. CHECK Can Protect Single-Row Invariants

A straightforward rule:

```sql
CHECK (quantity >= 0)
```

A rule combining fields in the same row:

```sql
CHECK (
    status <> 'PUBLISHED'
    OR approved_at IS NOT NULL
)
```

These CHECKs block invalid data caused by:

- SQL issued by a service that skips domain methods.
- Bulk JPQL/native DML.
- Batch imports.
- ETL jobs.
- Another application accessing the same database.

However, standard CHECK constraints are generally unsuitable for referencing arbitrary sets of rows or tables, and DBs restrict subqueries, user-defined functions, or non-deterministic expressions.

For example, "the sum of `OrderLine` amounts must equal `Order.total`" is a **cross-row/cross-table invariant**. It usually requires transaction-level service logic, triggers/materialized totals/advanced constraints, or a different data design—not just a simple CHECK on the `Order` row.

## 32. Time-Based Business Rules Are Not Static Constraints

Rule:

> "Allow Order cancellation only at least 24 hours before the delivery deadline."

This depends on the current time and delivery schedule. An object check can compute:

```java
boolean cancellable =
    clock.instant().isBefore(
        deliveryAt.minus(24, ChronoUnit.HOURS)
    );
```

However:

- Clock differences across application nodes can cause skew.
- `deliveryAt` may be modified concurrently.
- User permissions may vary with Order state.
- Do not encode a condition on unstable "current time" as a static CHECK and assume the DB will re-evaluate it as time passes.
- Transactions, locks, or versioning are needed during state transitions.

Time-dependent business rules belong in the domain/service using an injected `Clock`, paired with DB constraints for states that can be represented persistently (e.g., disallowing `cancelled_at` when status is not CANCELLED, if that is an invariant).

---

## 33. Responsibility Matrix for Product

| Requirement | Object Validation | Business/Domain | Database |
| --- | --- | --- | --- |
| SKU non-blank | `@NotBlank` | Normalize and reject invalid values | `NOT NULL`, optional format CHECK |
| SKU max 80 chars | `@Size(max=80)` | Normalizing value object | `VARCHAR(80)` |
| Price non-null | `@NotNull` | Constructor/method requires price | `NOT NULL` |
| Price nonnegative | `@DecimalMin("0")` | `setPrice` rejects negatives | `CHECK(price >= 0)` |
| SKU unique within shop | `@Pattern` is insufficient | Optional friendly pre-check | `UNIQUE(shop_id, sku)` |
| User authorized to create | Not a field-shape rule | Authorization in service | Not replaced by UNIQUE/FK |
| Shop must be active | Not a single request property | Query Shop/policy in transaction | May need extra mechanism under concurrency |
| DRAFT → APPROVED → PUBLISHED | More than a single enum value | Domain transition methods | CHECK valid statuses and field pairs; does not enforce history |
| Product belongs to existing shop | `@NotNull shopId` is insufficient | Service looks up authorized shop | FOREIGN KEY |
| Prevent stale updates | DTO carries `expectedVersion` token | Service checks intent | `@Version`/conditional SQL update |
| No negative inventory | Request quantity positive | Reserve logic | CHECK, atomic update/locking |
| No overlapping booking slots | Valid date/time DTO | Slot selection/can-book policy | Appropriate UNIQUE/exclusion/guard lock |

This table does not require copy-pasting every check into all three places. It clarifies **which layer provides good UX, which enforces business logic, and which guarantees integrity across multiple write paths**.

## 34. Invariants Have Multiple Assurance Levels

Classify invariants by level:

1. **Presentation invariant:** Form fields match display/submission format.
2. **Command invariant:** An action has complete, valid inputs.
3. **Entity invariant:** An entity is never in a self-contradictory state in the domain model.
4. **Aggregate invariant:** Entities within an aggregate jointly satisfy rules, such as order total.
5. **Cross-aggregate invariant:** Quotas, uniqueness, balance limits, inventory.
6. **Persistence invariant:** Database rows/relations do not violate constraints.
7. **Security invariant:** Callers cannot manipulate resources outside their permissions/tenant.
8. **Concurrency invariant:** Outcomes remain valid under concurrent transactions.

Not all of these levels can be solved with `@NotNull` or `@AssertTrue`. Good design makes clear **which scope an invariant belongs to and which tool protects it**.

## 35. Reliability of Pre-Checks vs. Database Constraints

Compare:

```java
if (productRepository.existsByShopIdAndSku(shopId, sku)) {
    throw new DuplicateSkuException();
}
```

and:

```sql
UNIQUE (shop_id, sku)
```

A pre-check can:

- Reduce requests hitting DB exceptions.
- Return a clear message right before persist.
- Indicate which SKU is already taken.
- Yet it is not atomic with INSERT if implemented as SELECT then INSERT.

DB UNIQUE can:

- Protect against concurrent inserts.
- Apply to external writers.
- Yet errors may arrive late at flush/commit.
- Require translating error codes/constraint names into sensible messages.
- Lack full user authorization context.

Conclusion: **Pre-checks assist UX; UNIQUE is the final barrier for uniqueness.**

## 36. When Do Errors Appear: Setter, Validator, Flush, or Commit?

A transaction might look like:

```java
em.getTransaction().begin();

Product product = new Product(
    shopId,
    sku,
    name,
    price
);

em.persist(product);

em.getTransaction().commit();
```

Different errors surface at different milestones:

| Milestone | Errors That Can Appear |
| --- | --- |
| JSON parsing | Type mismatches, syntax errors |
| `@Valid` in controller | Blank strings, invalid size, negative price |
| Domain constructor/method | Invalid state or operation |
| Service query/pre-check | Missing shop, unauthorized, seemingly duplicate SKU |
| `em.persist(...)` | Possible mapping/lifecycle/early INSERT errors |
| `em.flush()` | Bean Validation lifecycle, NOT NULL, CHECK, UNIQUE, FK, version conflicts |
| `commit()` | Remaining flush, deferred constraints, transaction errors |
| After commit | Only now can durable success be reported |

**Do not treat `save()` or `persist()` returning without exception as proof that all DB constraints have been checked.** Some constraints are only checked by the DB when INSERT/UPDATE executes, or at commit if deferrable in supporting dialects.

## 37. Flush Does Not Mean the Transaction Committed

Example:

```java
em.getTransaction().begin();

em.persist(product);
em.flush(); // INSERT and constraints may have been checked.

em.getTransaction().rollback();
```

The database may have executed the INSERT, yet rollback prevents the change from being durably committed.

Consequences:

- The Java `Product` object may hold assigned IDs, timestamps, or version values.
- PrePersist callbacks may already have run.
- External side effects in listeners do not automatically roll back.
- The database will not contain the Product after rollback.
- A constraint deferred until commit can still fail commit even if an earlier flush succeeded.

To be certain a Product creation request succeeded, treat it as successful **only after transaction completion**. For external events, consider a transactional outbox rather than sending emails or messages before commit.

## 38. Distinguishing the Two Common `ConstraintViolationException` Types

A very common confusion when using Hibernate ORM + Jakarta Bean Validation:

### Bean Validation Exception

```java
jakarta.validation.ConstraintViolationException
```

Typically carries a list of property/path violations, such as `price must be greater than or equal to 0`, when Bean Validation runs.

### Hibernate ORM / Database Exception

```java
org.hibernate.exception.ConstraintViolationException
```

Typically represents a database constraint violation—such as unique, foreign-key, or check—thrown/wrapped by the ORM from a JDBC error.

The two exceptions **differ in package and origin**. Do not catch a class named `ConstraintViolationException` and assume every failure means "the user entered an invalid field."

In addition, transaction managers may wrap errors in `PersistenceException`, `RollbackException`, or Spring's `DataIntegrityViolationException`.

When classifying:

- Rely on the full exception type and package.
- Inspect the cause chain in a controlled manner.
- For DB constraints, identify the **constraint name/code** from the driver/provider when supported.
- Do not parse raw English error messages as a stable contract.
- Do not log or expose sensitive values in responses.

## 39. Bean Validation Violations Can Be Mapped to Field Errors

A validator:

```java
Set<ConstraintViolation<CreateProductRequest>> violations =
    validator.validate(request);
```

Each `ConstraintViolation` can provide:

- Property path.
- Message template / interpolated message.
- Invalid value (handle with security care).
- Root bean / leaf bean.
- Constraint descriptor.

An API can translate this into:

```json
{
  "code": "VALIDATION_FAILED",
  "fields": [
    {
      "field": "sku",
      "message": "must not be blank"
    },
    {
      "field": "price",
      "message": "must be greater than or equal to 0"
    }
  ]
}
```

This is an illustrative JSON contract, not a mandatory Jakarta Validation format. In real products, messages are typically localized and avoid exposing raw invalid values if they contain sensitive data.

### Should Every Bean Validation Message Be Exposed?

Not necessarily. Persistence-layer violations may reference internal entity fields outside the public API; controllers should map them to messages and field names matching the endpoint contract.

## 40. Business Errors Need Clear Error Codes

Service:

```java
if (!shop.isActive()) {
    throw new BusinessRuleViolation(
        "SHOP_INACTIVE",
        "Shop is not active"
    );
}
```

A domain error can include:

- A stable machine-readable code.
- A human-readable message.
- Safe context telling the client how to proceed.
- A correlation ID for logs.

Example:

```json
{
  "code": "SHOP_INACTIVE",
  "message": "Shop is not active and cannot publish products."
}
```

This differs from input format errors and from database integrity failures. An API may choose HTTP 400, 409, or 422 depending on its contract, as long as it is consistent.

**Not every business-rule failure is a technical 500 error**, nor should every SQL error be masked as a 400 to hide bugs.

## 41. Database Constraint Errors Need Selective Mapping

Suppose the unique constraint is named:

```sql
uq_product_shop_sku
```

When the DB rejects a Product with a duplicate SKU, the application can map the error to:

```json
{
  "code": "SKU_ALREADY_EXISTS",
  "message": "Product SKU already exists in this shop."
}
```

The right approach is to **identify the specific constraint** via provider/driver translation and map it to the corresponding domain error.

Avoid:

```java
catch (RuntimeException ex) {
    throw new DuplicateSkuException();
}
```

because a `RuntimeException` could be:

- A connection timeout.
- A foreign key violation.
- A deadlock.
- A null pointer bug.
- An optimistic locking conflict.
- A serialization failure.
- Another validation error.

When the database returns an unrecognized error, let it propagate to an appropriate error boundary, log it in a controlled way, and do not pretend it is a "duplicate SKU."

## 42. SQL Errors at Commit Can Happen Outside the Service Body's `try/catch`

In Spring proxy-based transactions:

```java
@Service
public class ProductService {

    @Transactional
    public ProductView create(
            Long shopId,
            CreateProductRequest request) {

        Product product = new Product(
            shopId,
            request.sku(),
            request.name(),
            request.price()
        );

        repository.save(product);

        return toView(product);
    }
}
```

The transaction interceptor may flush/commit **after the method body returns**. Therefore, a `catch` inside the method wrapping only `repository.save` may miss a UNIQUE violation thrown at commit.

Approaches:

- Place exception translation outside the transaction layer (controller advice / application boundary).
- Or explicitly `flush()` when early error detection is needed within a handleable scope, while still accounting for commit failures.
- Do not swallow exceptions once a transaction is rollback-only.
- Do not treat returning a DTO before commit as durable success.

With resource-local `EntityTransaction`, wrap `commit()` inside the `try/catch`.

## 43. Do Not Continue Using a Transaction After a Serious Integrity Error

Wrong example:

```java
try {
    em.persist(product);
    em.flush();
} catch (PersistenceException ex) {
    product.setSku("ANOTHER-SKU");
    em.flush(); // Attempting to continue in a failed transaction.
}
```

If a DB constraint violation puts the transaction or provider into a failed or rollback-only state, mutating a field and flushing again **is not a safe pattern**.

Instead:

1. Classify the error at the boundary.
2. Roll back the current transaction.
3. Close the failed unit of work's persistence context.
4. If business policy allows retrying, open a new transaction and context.
5. Reload relevant state and apply a valid command.
6. Do not merely retry operations on the failed managed entity.

Some databases mark a transaction aborted after a SQL error and reject all subsequent SQL until rollback. Never build logic assuming every DB permits "fix and continue" after a constraint failure.

## 44. Domain Methods and `@PrePersist` Are Different

A late validation style:

```java
@PrePersist
@PreUpdate
void checkState() {
    if (price.signum() < 0) {
        throw new IllegalStateException("Negative price");
    }
}
```

Pros: provides a defensive check when an entity passes through the managed lifecycle.

Cons:

- Runs late at persist/flush.
- Does not fire for bulk/native SQL.
- If `price` is null, throws `NullPointerException` unless checked explicitly.
- Does not validate business transitions or history.
- Unsuitable for repository queries or modifying association graphs.
- Does not replace DB CHECK constraints.

A domain method:

```java
public void changePrice(BigDecimal newPrice) {
    if (newPrice == null || newPrice.signum() < 0) {
        throw new IllegalArgumentException("Invalid price");
    }
    this.price = newPrice;
}
```

reports errors **immediately at the business operation** and keeps code easier to reason about. Local callbacks and database constraints can be combined when needed, but never assume callbacks alone suffice.

## 45. A JPA Entity Can Be Loaded Without Calling the Business Constructor

Suppose `Product` has a constructor:

```java
public Product(String name, BigDecimal price) {
    // validation...
}
```

and a no-arg constructor:

```java
protected Product() {}
```

The JPA provider can instantiate the entity via the no-arg constructor and hydrate persistent fields from the DB using field or property access depending on mapping. Thus, the business constructor does not automatically guard every row read from the DB.

If the DB contains invalid legacy data, queries can still return an entity violating expected invariants. Rather than treating constructors as DB enforcement:

- Enforce database constraints via migrations.
- Backfill/clean legacy data.
- Design domain methods for state transitions.
- Verify data quality and schema compatibility in integration tests.
- Use DTOs/value objects for types with construction invariants where appropriate.

Object validation and database integrity are two distinct responsibilities.

## 46. Entity Annotations Do Not Automatically Make the Production Schema Correct

Example:

```java
@Column(nullable = false, unique = true)
private String sku;
```

If the production schema is managed via Flyway/Liquibase/migrations, changing an annotation **does not mean the DB automatically added NOT NULL or UNIQUE**.

Even `unique=true` on SKU alone may have the wrong scope if the business rule requires uniqueness per shop.

Therefore:

- Entity mapping describes the ORM model.
- Migrations define the actual deployed schema.
- DDL generation is useful in dev/test, not a substitute for production migration review.
- Schema drift between entities and the DB must be detected.
- Do not casually use auto schema update to alter constraints on a production database without handling existing data.

For compound unique keys, use `@Table(uniqueConstraints=...)` to express mapping metadata and author the corresponding migration; do not rely on `@Column(unique=true)` for a multi-column constraint.

## 47. Describing Composite Uniqueness in JPA

Entity:

```java
@Entity
@Table(
    name = "products",
    uniqueConstraints = @UniqueConstraint(
        name = "uq_product_shop_sku",
        columnNames = {"shop_id", "sku"}
    )
)
public class Product {

    @Id
    private Long id;

    @Column(name = "shop_id", nullable = false)
    private Long shopId;

    @Column(name = "sku", nullable = false)
    private String sku;
}
```

This annotation informs metadata/DDL generators of the intended uniqueness, yet **only a constraint that exists and is enforced by the database actually blocks concurrent duplicates**.

If the current database migration does not create `uq_product_shop_sku`, the annotation does not make production safe.

### Designing Stable Constraint Names

Explicit constraint names help when:

- Reading and classifying SQL errors.
- Writing migrations.
- Inspecting schemas.
- Mapping API errors to domain codes.
- Comparing schemas across environments.

Do not hardcode parsing raw error messages like `"Duplicate entry"` to identify a constraint, as names and messages vary by dialect and driver.

## 48. DDL Migrations When Adding Constraints to Existing Data

Suppose the `products` table already contains duplicates and negative prices:

```sql
SELECT shop_id, sku, COUNT(*)
FROM products
GROUP BY shop_id, sku
HAVING COUNT(*) > 1;

SELECT id, price
FROM products
WHERE price < 0 OR price IS NULL;
```

You cannot simply add:

```sql
ALTER TABLE products
ADD CONSTRAINT uq_product_shop_sku UNIQUE (shop_id, sku);
```

and expect it to succeed while violating data exists.

A migration workflow:

1. Define the new invariant and scope.
2. Quantify invalid legacy data.
3. Agree on business-approved cleanup/backfill.
4. Update code writers so no new invalid data is created.
5. Apply the constraint/index migration.
6. Verify the resulting physical schema.
7. Monitor constraint violations after rollout.
8. Remove transitional workaround code once the whole system uses the new policy.

For high-write-volume systems, plan online migrations, table locking/index creation, and cross-version application compatibility.

**A database constraint is a long-term data contract; adding one requires managing historical data and rollout.**

## 49. Choosing Strong Constraints Without Locking Down Business Flexibility by Mistake

A constraint:

```sql
UNIQUE (email)
```

may fit a "one account per email globally" system, yet break a multi-tenant system where one email joins multiple organizations.

A CHECK:

```sql
CHECK (discount_percentage <= 50)
```

may be true today yet wrong when policy allows 70% for a special campaign.

Before pushing a business policy into the DB, ask:

- Is the rule a **lasting invariant across all time**?
- Does the rule depend on shop, actor, time, or external configuration?
- Is there legacy data with different rules?
- Does the policy need frequent changes without schema migrations?
- Can the rule be expressed cleanly as CHECK/UNIQUE/FK?
- If a trigger is needed, who maintains, tests, and monitors it?
- Is there a risk a DB-only rule is poorly communicated by the service?

Not every business rule should become a CHECK constraint, yet truly invalid data states should be blocked in the DB whenever feasible.

---

## 50. Single-Request Uniqueness Checks Do Not Suffice Under Concurrency

Suppose a user wants to create a `Reservation` for a room and date:

```java
if (!reservationRepository.existsByRoomIdAndDate(roomId, date)) {
    reservationRepository.save(
        new Reservation(roomId, date)
    );
}
```

At check time, the room may be free. Before INSERT, another transaction may book the same room.

If the business rule is one reservation per room/day:

```sql
UNIQUE (room_id, reserved_date)
```

protects well in the DB.

If bookings have overlapping time intervals, a simple UNIQUE on `start_time` is insufficient. Options include:

- DB exclusion constraints on range types in supporting DBs.
- Locking a room guard row in the transaction before checking overlap.
- Serializable isolation with appropriate transaction retry.
- A slot-granularity model with unique keys.
- A per-room serializing allocator/service.
- Combining constraints and application logic.

**Choose constraints based on the real invariant**, not merely UNIQUE because it is easy to write.

## 51. Order Total Rule and OrderLine Items

An aggregate:

```text
Order
 ├─ Line A: quantity 2 × unitPrice 100
 └─ Line B: quantity 1 × unitPrice 50

Total = 250
```

Object validation can verify:

- `quantity > 0`.
- `unitPrice >= 0`.
- `productId` is present.

The domain invariant ensures:

```java
public BigDecimal calculateTotal() {
    return lines.stream()
        .map(line -> line.getUnitPrice()
            .multiply(BigDecimal.valueOf(line.getQuantity())))
        .reduce(BigDecimal.ZERO, BigDecimal::add);
}
```

The database can protect:

- `CHECK(quantity > 0)` on lines.
- `CHECK(unit_price >= 0)` on lines.
- FK `order_id`.
- NOT NULL.
- Unique constraints per domain model.

However, "`Order.total` always equals the sum of all lines" is a **cross-row aggregate invariant**. If `Order.total` is stored separately for performance, decide how to maintain it:

- Recalculate in the service within the same transaction.
- Lock the Order root / OrderLines appropriately.
- Use versioning to detect concurrent updates.
- Use DB triggers/materialized calculations when genuinely required.
- Or **do not store total** if query/DTO projection performs adequately.

Never assume `@AssertTrue` on `Order` protects against native SQL adding a line directly in the DB.

## 52. The Transaction Is Where the Layers Come Together

A Product creation workflow can be visualized as:

```text
Request DTO
    │
    ▼
Bean Validation
    │
    ├─ field error → return 400/422 per API
    │
    ▼
Application service begins transaction
    │
    ├─ resolve actor/tenant/permissions
    ├─ load Shop and check status
    ├─ normalize SKU, create DRAFT Product
    ├─ optional duplicate pre-check
    ├─ em.persist(product)
    └─ flush / commit
              │
              ├─ UNIQUE / CHECK / FK / NOT NULL checked by DB
              ├─ optimistic/DB concurrency checks
              └─ commit or rollback
    │
    ▼
API boundary selectively maps errors
```

Real systems may involve more operations or transactions, yet the contract should be clear:

- Domain services return success only when the transaction completes successfully at the applicable boundary.
- Do not publish external events before commit if false-positive notifications must be avoided.
- Translate DB exceptions without losing technical causes in logs.
- If retrying, start a fresh unit of work against current state.
- Do not continue using a persistence context after a failed transaction.

## 53. Resource-Local Transaction Error Handling

A skeleton:

```java
public Long create(
        EntityManagerFactory emf,
        CreateProductRequest request,
        Long authorizedShopId) {

    EntityManager em = emf.createEntityManager();

    try {
        em.getTransaction().begin();

        Product product = new Product(
            authorizedShopId,
            request.sku(),
            request.name(),
            request.price()
        );

        em.persist(product);

        // Depending on ID strategy, flush completes insert and
        // surfaces many DB errors earlier.
        em.flush();

        Long id = product.getId();

        em.getTransaction().commit();

        return id;
    } catch (RuntimeException failure) {
        if (em.getTransaction().isActive()) {
            try {
                em.getTransaction().rollback();
            } catch (RuntimeException rollbackFailure) {
                failure.addSuppressed(rollbackFailure);
            }
        }
        throw failure;
    } finally {
        em.close();
    }
}
```

In this example, the caller must **validate the request object, permissions, and shop policy** in the appropriate layer; this method focuses on transaction/JPA write mechanics. Do not treat it as a complete production endpoint.

In JTA/Spring environments, the transaction manager handles commit/rollback. Do not call `em.getTransaction()` arbitrarily on a container-managed EntityManager.

## 54. Validation Errors After Rollback Do Not Automatically Restore Java Objects

A transaction:

```java
Product product = em.find(Product.class, id);

product.setPrice(new BigDecimal("-1"));

try {
    em.flush();
} catch (RuntimeException failure) {
    em.getTransaction().rollback();
}
```

Even though the DB rejected the UPDATE and rolled back, the `product` object in the heap still holds price `-1`. Database rollback does not undo setters on Java instances.

To return committed DB state after an error:

- Close the failed context.
- Reload `Product` in a fresh context/transaction.
- Never use an entity from a rolled-back transaction as a "current saved state" DTO.
- To preserve user input, keep it in a separate command/form DTO.

This is the distinction between **Java object state** and **committed database state**.

## 55. DTO and Entity Validation Can Legitimately Differ

Example of a partial update changing only price:

```java
public record ChangePriceRequest(
    @NotNull
    @PositiveOrZero
    BigDecimal newPrice,

    @NotNull Long expectedVersion
) {}
```

Do not force the client to send `name`/`sku`/`status` when they are irrelevant to the operation.

Service:

```java
public void changePrice(
        Long productId,
        ChangePriceRequest request) {

    Product product = repository.findById(productId)
        .orElseThrow();

    checkVersion(
        product.getVersion(),
        request.expectedVersion()
    );

    product.setPrice(request.newPrice());
}
```

`checkVersion` is an application helper/service policy. After the method returns, the managed update flushes/commits at the transaction boundary, and `@Version` guards against races between the check and the DB write.

You do not need one "full-entity DTO" with all optional fields for every PATCH API. Dedicated command DTOs restrict updates to **the exact fields the user is authorized to modify**.

## 56. Validation Does Not Replace Authorization and Mass-Assignment Protection

A design flaw:

```java
public record ProductUpdateRequest(
    String name,
    BigDecimal price,
    Long shopId,
    boolean approved
) {}
```

If an endpoint lets any user submit this object and copies it straight into the entity:

```java
mapper.copyAllFields(request, product);
```

a user can alter `shopId` or `approved` even though all values pass `@NotNull` and `@Size`.

Validation ensures **values have valid shape**; it does not ensure **the caller is allowed to edit that field**.

A safer service accepts allowlisted commands:

```java
public record RenameProductCommand(
    @NotBlank String newName
) {}

public record ChangeProductPriceCommand(
    @NotNull @PositiveOrZero BigDecimal price
) {}
```

and applies them through methods that verify permissions, tenant, and state.

## 57. Mapping Errors to HTTP Status Codes

There is no single mandatory HTTP mapping for every API, yet a consistent policy can be chosen:

| Context | Commonly Used Status | Example Business Code |
| --- | --- | --- |
| Malformed JSON syntax/type | 400 Bad Request | `INVALID_REQUEST` |
| Invalid object field | 400 or 422 | `VALIDATION_FAILED` |
| Unauthorized | 403 Forbidden (or 404 to hide existence) | `FORBIDDEN` |
| ID not found | 404 Not Found | `PRODUCT_NOT_FOUND` |
| Disallowed state transition | 409 or 422 | `INVALID_STATE_TRANSITION` |
| SKU unique conflict | 409 Conflict | `SKU_ALREADY_EXISTS` |
| Stale version/If-Match | 409 or 412 | `STALE_VERSION` |
| Insufficient stock | 409 or 422 per contract | `INSUFFICIENT_STOCK` |
| DB connection error | 500/503 per infrastructure | `SERVICE_UNAVAILABLE` |
| Unrecognized SQL error | 500, log internal cause | `INTERNAL_ERROR` |

Do not map every `DataIntegrityViolationException` to an "invalid input" error: it could be a migration bug or an internal FK violation. Only map recognized constraints with clear domain meaning to public error codes.

## 58. Testing: Test Each Layer Separately

Multiple kinds of tests are needed because no single test proves everything.

| Test Type | Goal |
| --- | --- |
| Bean Validation unit test | Fields, cross-field rules, groups, messages/paths |
| Domain unit test | State transitions and local invariants |
| Service test | Authorization, tenant scope, business policies |
| JPA integration test | Persistence validation, callbacks, flush/commit behavior |
| Database integration test | Real NOT NULL, UNIQUE, CHECK, FK |
| Concurrency integration test | Race conditions, version/locking/atomic SQL |
| API integration test | HTTP error mapping and response fields |
| Migration/schema test | Constraints exist in the deployed DB |
| External writer test | Native/bulk/JDBC cannot bypass database invariants |

**A passing `@NotBlank` DTO test does not prove a DB unique constraint exists**; conversely, a DB test rejecting negative prices does not prove the API returns friendly field errors.

## 59. Unit Testing Bean Validation

A JUnit 5 example:

```java
@Test
void rejectsBlankSkuAndNegativePrice() {
    CreateProductRequest request =
        new CreateProductRequest(
            " ",
            "Keyboard",
            new BigDecimal("-100")
        );

    Set<ConstraintViolation<CreateProductRequest>> violations =
        validator.validate(request);

    Set<String> invalidFields = violations.stream()
        .map(v -> v.getPropertyPath().toString())
        .collect(Collectors.toSet());

    assertTrue(invalidFields.contains("sku"));
    assertTrue(invalidFields.contains("price"));
}
```

`validator` is obtained from an appropriate `ValidatorFactory` in the test fixture. The test checks violations by property path rather than asserting exact English messages that may vary by provider or localization.

Another test should verify boundary values for `@Size` and `@Digits`.

## 60. Unit Testing Domain State Transitions

```java
@Test
void cannotPublishDraftProduct() {
    Product product = new Product(
        7L,
        "ABC-123",
        "Keyboard",
        new BigDecimal("150000")
    );

    assertEquals(
        ProductStatus.DRAFT,
        product.getStatus()
    );

    assertThrows(
        IllegalStateException.class,
        product::publish
    );
}
```

This test needs no database because the invariant "cannot publish before approval" resides on the Product's current state.

Add a test for the valid flow:

```java
@Test
void approvedProductCanBePublished() {
    Product product = sampleDraftProduct();

    product.approve(Instant.parse(
        "2026-01-01T00:00:00Z"
    ));

    product.publish();

    assertEquals(
        ProductStatus.PUBLISHED,
        product.getStatus()
    );
}
```

If rules require Shop state and user permissions, use service tests with policy collaborators or appropriate integration tests. Do not force every domain test to boot an `EntityManager` when the logic does not depend on persistence.

## 61. Integration Test: Real Database CHECK

A test checking CHECK should deliberately **bypass object validation and domain methods** to prove the database constraint protects on its own.

Conceptual JDBC example:

```java
@Test
void databaseRejectsNegativePrice() {
    assertThrows(SQLException.class, () -> {
        try (Connection c = dataSource.getConnection();
             PreparedStatement ps = c.prepareStatement(
                 "INSERT INTO products " +
                 "(id, shop_id, sku, name, price, " +
                 "status, version) " +
                 "VALUES (?, ?, ?, ?, ?, ?, ?)"
             )) {

            ps.setLong(1, newTestId());
            ps.setLong(2, existingShopId);
            ps.setString(3, "NEG-PRICE");
            ps.setString(4, "Invalid item");
            ps.setBigDecimal(5, new BigDecimal("-1"));
            ps.setString(6, "DRAFT");
            ps.setLong(7, 0L);

            ps.executeUpdate();
        }
    });
}
```

This example requires real fixture/transaction setup, an appropriate ID strategy, and a real database with the CHECK constraint. Do not assert only `SQLException.class` if a framework wraps the error or the SQL engine reports a specific subtype; inspect the SQLState/constraint deliberately.

Crucially, going through `Product.setPrice` would be blocked by the domain method before reaching the DB. To prove a database CHECK, use a direct SQL path in an isolated test.

## 62. Integration Test: UNIQUE Under Concurrency

Goal: two writers cannot both commit the same `(shop_id, sku)`.

A test can:

1. Seed Shop and commit.
2. Prepare two independent transactions.
3. Have both A and B try to INSERT a Product with the same SKU.
4. Coordinate timing with latches/barriers instead of arbitrary sleeps.
5. Wait for both commit/rollback outcomes.
6. Verify the DB ends up with exactly one `(shop, sku)` row.
7. Verify one writer succeeded and the other received a unique conflict or corresponding transaction failure.

Pseudo-flow:

```text
Thread A / Transaction A     Thread B / Transaction B
            │                            │
INSERT (7, ABC-123)             INSERT (7, ABC-123)
            │                            │
         COMMIT                      COMMIT
            │                            │
          success                conflict / rolled back
            └────────────┬───────────────┘
                         ▼
             COUNT(*) WHERE shop=7
                         AND sku=ABC-123
                         = 1
```

Wait behavior and SQL exception timing depend on database isolation and lock scheduling. Yet the invariant must be **zero duplicate committed rows** when the unique constraint is correct.

### Do Not Share One EntityManager Across Two Transactions

`EntityManager` is not thread-safe. Each thread needs its own context and DB transaction. Do not run concurrency tests on an H2/in-memory setup if its lock/isolation behavior differs from production and then assume production guarantees match.

## 63. Integration Test: Rules Not Bypassed by Native SQL

If the schema has:

```sql
CHECK (price >= 0)
```

a native UPDATE test:

```java
em.createNativeQuery(
    "UPDATE products SET price = ? WHERE id = ?"
).setParameter(1, new BigDecimal("-1"))
 .setParameter(2, productId)
 .executeUpdate();
```

should be rejected by the database when the SQL executes if CHECK is enforced.

Meanwhile, Java `@PreUpdate` callbacks and per-entity Bean Validation do not need to run for the native update, so do not treat them as the source of protection in this test.

After the error:

- Roll back the transaction.
- Re-read using a fresh context.
- Verify the previous price remains committed.
- Check the constraint name/SQLState if the API needs translation.

## 64. Integration Test: Application Error Mapping

An API test:

```text
POST /shops/7/products
Body: {"sku":"ABC-123","name":"A","price":100}

→ 201 Created

POST /shops/7/products
Body: {"sku":"ABC-123","name":"B","price":120}

→ 409 Conflict
   {"code":"SKU_ALREADY_EXISTS", ...}
```

This test should verify:

- The response contains no raw SQL or stack traces.
- No duplicate row exists after the two requests.
- The domain error code is stable.
- SKUs differing only by case/whitespace follow the canonicalization policy.
- Users in another shop can use the same SKU per the rule.
- User permissions and tenant context are enforced.
- Separate concurrency tests remain necessary; two sequential requests do not prove race safety.

## 65. Testing Rollback and Error Timing

A transaction:

```java
em.getTransaction().begin();

em.persist(productA);
em.persist(productBWithDuplicateSku);

try {
    em.flush();
    em.getTransaction().commit();
} catch (RuntimeException failure) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
}
```

With proper database transactions, if one INSERT causes a unique violation leading to rollback, all INSERTs in that transaction must follow rollback semantics; there must not be a "half-committed batch" if the transaction truly rolled back.

Keep in mind:

- IDs may be allocated before rollback, leaving gaps in sequences.
- Java objects may retain IDs even though no DB row exists.
- `@PostPersist` callbacks may have fired for some entities before rollback.
- Logging "saved" before commit is error-prone.
- External side effects require separate coordination.

The test should check committed database state via a fresh connection/context after rollback rather than relying on the failed managed graph.

## 66. Legacy Data and Ingestion from External Systems

A CSV import file might contain:

```text
SKU = "  abc-123  "
NAME = ""
PRICE = -20.00
SHOP = 999 (does not exist)
```

A solid ingestion pipeline:

1. Parses input and reports per-row formatting errors.
2. Normalizes SKUs according to policy.
3. Validates fields before creating domain objects.
4. Checks business context and shop permissions.
5. Manages batch sizes and transaction boundaries.
6. Relies on DB NOT NULL/CHECK/UNIQUE/FK as last-line protection.
7. Records duplicate/constraint failures with handleable error codes.
8. Decides between batch-wide atomicity and partial success per requirements.
9. Does not rely only on HTTP controller `@Valid` because the CSV path bypasses the controller.
10. Uses idempotency keys to avoid duplicate creation on retry.

If import uses JDBC batching, entity callbacks do not automatically run; database constraints must still protect the data.

## 67. Error State Model and Handling Responsibilities

A clean design:

```text
Validation error:
    Field/syntax → client can fix input

Business rule error:
    Operation/state/permission → client must change action
    or wait for valid state

Database constraint error:
    Last-line invariant violated → application maps
    to known domain error or logs internal failure

Concurrency conflict:
    State changed between read and write → client reloads/retries
    per policy, no blind overwrite

Infrastructure error:
    DB unavailable/timeout → retry/degrade operationally,
    never misreport as duplicate SKU
```

Different error categories may share an HTTP status code in the API yet still must be distinguished in source code and observability.

For example, a `UNIQUE(shop_id, sku)` conflict is duplicate data, whereas `OptimisticLockException` is a version conflict. Both might map to 409, yet the frontend takes different corrective actions: change the SKU vs. reload the newer entity.

## 68. Optimizing Performance Without Compromising Correctness

Some validations generate many queries:

```java
for (ProductDraft draft : drafts) {
    if (repository.existsByShopIdAndSku(
            shopId, draft.sku())) {
        ...
    }
}
```

With 10,000 drafts, this code can issue N existence queries. You can improve it by:

- Normalizing and deduplicating **within the input batch**.
- Querying existing SKUs once for a bounded set of IDs.
- Using batch INSERTs and handling DB uniqueness errors.
- Chunking transactions/batches deliberately.
- Using an import staging table for large datasets.
- Measuring SQL counts and constraint errors.
- Defining an all-or-nothing or partial-success policy.

Yet even when a batch pre-check detects duplicates upfront, **the UNIQUE constraint must still exist** to guard against concurrent writers.

Never drop a DB constraint merely to speed up imports without designing an equivalent integrity mechanism.

## 69. Decision Table: Where Should Each Rule Live?

| Rule | Where to Start? | Should DB Protection Exist? |
| --- | --- | --- |
| Valid email structure | Request/Bean Validation | Consider CHECK/normalized column if DB needs consistent format |
| Verified email | Domain/account workflow | Can store flag/status; cannot infer from regex alone |
| Email unique per tenant | Domain pre-check + canonicalization | **UNIQUE on normalized email/tenant** |
| Price nonnegative | Request + domain method | **CHECK(price >= 0), NOT NULL** |
| Cannot publish before approval | Domain transition | CHECK on current row invariant if appropriate |
| Only admin may approve | Authorization/service | Cannot replace with a simple CHECK |
| Order has at least one line when submitted | Aggregate method | State/locking design; DB cross-row protection if needed |
| No negative stock | Domain reserve | CHECK + locking/atomic SQL |
| Two bookings cannot overlap | Service/concurrency policy | Exclusion/guard lock/serializable/slot uniqueness per DB |
| `shop_id` must reference existing shop | Service may check | **FOREIGN KEY** |
| Client update cannot overwrite newer version | Expected-version/service | `@Version`/conditional SQL |
| Actor must belong to organization | Security/service | Tenant scoping, DB row-level security if applicable |
| Total = sum(lines) | Aggregate/service | Trigger/generated strategy/locking if cross-row guarantee required |
| Audit data for every SQL writer | Application/event pipeline | DB trigger/CDC if full DB coverage required |
| Fixing system time errors | Injected clock/domain policy | Cannot rely on NOT NULL alone |

Decide based on **semantics and scope**, not merely whichever tool the team happens to prefer.

## 70. Common Design Mistakes

### Mistake 1: Treating `@Column(nullable=false)` as request validation

It is mapping metadata and does not automatically return field errors when a user enters null before persistence.

### Mistake 2: Treating `@NotNull` as a real database NOT NULL

No. Bean Validation may not run on JDBC or native write paths.

### Mistake 3: Treating `@Column(unique=true)` as sufficient anti-race protection in production

Only when the DB actually has a properly scoped unique constraint; metadata does not guarantee a migration ran.

### Mistake 4: Using `existsBy...` and omitting UNIQUE

Two transactions can both pass the pre-check. Database uniqueness is required.

### Mistake 5: Putting authorization into an entity validator

Entities should not depend on HTTP principals or repository contexts. Check permissions at the service/security boundary.

### Mistake 6: Accepting full entities from clients and mass-assigning

Valid field values may still be unauthorized to change. Use operation-specific command DTOs.

### Mistake 7: Assuming `@Valid` equals JPA cascade persist

Validation cascade and persistence cascade are different mechanisms.

### Mistake 8: Relying on `@PreUpdate` to guard native SQL

Native/bulk DML bypasses per-entity callbacks. DB constraints cover direct writers.

### Mistake 9: Adding CHECK without NOT NULL

SQL NULL may not be rejected by CHECK as intended.

### Mistake 10: Unique key missing tenant scope

Can wrongly block products in other shops.

### Mistake 11: Using default collation and assuming case-insensitive SKUs

Requires canonicalization, indexes, or collations matching the rule.

### Mistake 12: Assuming any valid status enum implies a valid transition

A status-set CHECK does not enforce DRAFT → APPROVED → PUBLISHED.

### Mistake 13: Treating flush success as guaranteed commit

The transaction can still roll back or fail deferred constraints at commit.

### Mistake 14: Catching every `PersistenceException` and saying "duplicate code"

Obscures error classification and hides bugs or schema issues. Identify the specific constraint.

### Mistake 15: Continuing to use the same EntityManager/transaction after a constraint failure

The transaction may be rollback-only or the database transaction aborted. Roll back and use a new context.

### Mistake 16: Failing to test external writers

JDBC batch jobs bypass HTTP, domain, and Bean Validation, yet DB constraints must still block invalid writes.

### Mistake 17: Testing business logic only with mocked repositories

Mocks do not prove UNIQUE, CHECK, or FK constraints exist and work.

### Mistake 18: Testing only DB constraints and ignoring API errors

Users receive unhelpful or sensitive SQL messages.

### Mistake 19: Failing to inspect legacy data before migrations

Adding NOT NULL or UNIQUE will fail if legacy rows already violate them.

### Mistake 20: Forgetting concurrency when checking balances/inventory

An object-level check does not hold under competing transactions.

### Mistake 21: Treating database constraints as a replacement for authorization

The DB protects row relationships; it does not know whether a user may publish.

### Mistake 22: Using the wrong Java type for money

`double` suffers from binary representation inaccuracy; use `BigDecimal` with clear scale and currency policies where appropriate.

### Mistake 23: Misunderstanding null-safe Bean Validation

`@PositiveOrZero` may accept null; add `@NotNull` if required.

### Mistake 24: Confusing Bean Validation and SQL `ConstraintViolationException`

Same short name, different packages and causes.

### Mistake 25: Calling an entity setter and assuming the DB is already updated

Managed state may only be dirty in memory; SQL is issued at flush/commit and may still be rejected by constraints.

## 71. Practice Exercises

### Exercise 1: Classify Three Rules

1. SKU must not be blank.
2. Only admins may publish.
3. SKU must be unique within each shop.

**Answer:** (1) object validation / domain value object, plus DB NOT NULL/format policy; (2) authorization/domain service; (3) DB composite UNIQUE, optionally with a friendly pre-check.

### Exercise 2: Negative Price

```java
@PositiveOrZero
private BigDecimal price;
```

**Question:** Can this field be null?

**Answer:** Yes, because this constraint generally permits null; add `@NotNull` if required. The DB needs NOT NULL and `CHECK(price >= 0)` when persisted values must be present and nonnegative.

### Exercise 3: Name Length

DTO has `@Size(max=200)` while the database column is `VARCHAR(100)`.

**Question:** What is the bug?

**Answer:** The object and DB layers are out of sync. A 150-character string passes Bean Validation yet gets rejected by the DB. Synchronize contract, mapping, and schema migration.

### Exercise 4: Duplicate SKU

Two concurrent requests both pass pre-check `exists=false`.

**Question:** How do you prevent two duplicate rows?

**Answer:** `UNIQUE(shop_id, sku)` in the DB and handle exceptions at flush/commit; you can keep the pre-check for early error feedback.

### Exercise 5: Publish Product

`Product.status` is `DRAFT`; the user sends `PUBLISHED` directly.

**Question:** Is `@NotNull` on `status` enough?

**Answer:** No. Domain transitions and authorization are needed; the DB can CHECK valid statuses and `approvedAt` relationships, though not transition history.

### Exercise 6: Invalid Foreign Key

Request carries a valid `Long` `shopId`, but the Shop does not exist.

**Question:** Does `@NotNull` detect this?

**Answer:** No. The service can look up the Shop to fail early; the DB FK is the final guard.

### Exercise 7: Partial Update

An endpoint only allows changing price, yet the DTO includes `approved` and `shopId`.

**Question:** What is the risk?

**Answer:** Mass assignment; validation does not decide field-edit permissions. Use `ChangePriceCommand`.

### Exercise 8: Transaction Flush

`em.persist(product)` returns normally, yet `commit()` throws a unique violation.

**Question:** Is this a contradiction?

**Answer:** No. SQL and constraint checks can occur at flush or commit rather than during `persist`.

### Exercise 9: Spring Exception

`org.hibernate.exception.ConstraintViolationException` is thrown.

**Question:** Is this Bean Validation's `jakarta.validation.ConstraintViolationException`?

**Answer:** No. It is typically an ORM wrapper for a DB constraint violation; inspect package and cause.

### Exercise 10: Native SQL

A batch import uses JDBC to store `price = -10`.

**Question:** Will `@PrePersist` or controller `@Valid` block it?

**Answer:** No. A DB CHECK is the safeguard if it exists and is enforced.

### Exercise 11: Legacy Data

The `products` table has duplicate SKUs, and you want to add UNIQUE.

**Question:** What must be done before migrating?

**Answer:** Inventory duplicate rows, decide canonicalization/cleanup, update writers, and apply constraints once data is valid.

### Exercise 12: NULL with CHECK

The DB has `CHECK(price >= 0)` without `NOT NULL`.

**Question:** Is `price` guaranteed non-null?

**Answer:** No. SQL CHECK usually does not reject UNKNOWN from null; NOT NULL is required.

### Exercise 13: Wrong Unique Scope

Two shops need the same SKU, yet the DB has `UNIQUE(sku)`.

**Question:** How do you fix it?

**Answer:** Make it unique per `(shop_id, normalized_sku)` per business rules; handle existing data and migrations.

### Exercise 14: Concurrent Inventory

Two transactions both read `quantity=1` and want to `reserve(1)`.

**Question:** Does Bean Validation `requested > 0` prevent overselling?

**Answer:** No. Locking, optimistic versioning, or atomic conditional SQL plus DB CHECK are required.

### Exercise 15: Email Format

`@Email` passes.

**Question:** Is the email verified or unique?

**Answer:** No. A verification workflow and uniqueness on normalized email/tenant are needed if required.

### Exercise 16: DTO Group

`@NotBlank(groups=OnCreate.class)` is declared, yet code only validates `Default`.

**Question:** Is the constraint guaranteed to run?

**Answer:** No. Validate the appropriate group or configured group sequence.

### Exercise 17: Cascade Validation

`CustomerRequest` contains `AddressRequest`, without `@Valid` on the `address` field.

**Question:** Are nested constraints always validated?

**Answer:** No. Cascaded validation must be declared and triggered appropriately.

### Exercise 18: Deferred Uniqueness

The database supports deferrable unique constraints.

**Question:** Does `flush()` succeeding guarantee `commit()` will succeed?

**Answer:** No. The constraint may be checked at commit.

### Exercise 19: HTTP Error Mapping

The DB throws an FK violation because code referenced an invalid shop.

**Question:** Should this always map to 400 "Invalid SKU"?

**Answer:** No. Identify the constraint/error source and map to the right domain error; if it is a bug, treat it as an internal error and log it.

### Exercise 20: Data Source of Truth

After a SQL constraint failure and rollback, the Java `Product` object still has `price = -1`.

**Question:** Can that entity be returned as the "current Product"?

**Answer:** No. Re-read from a new transaction/context if committed state is needed; keep request DTOs separate for unsaved input.

### Exercise 21: Soft Delete

Business rules allow reusing a SKU after a Product is soft-deleted.

**Question:** Does `UNIQUE(shop_id, sku)` still fit?

**Answer:** Not if reusing the same code is required. Use a partial unique index or another DB-appropriate data model with migrations.

### Exercise 22: Aggregate Total

`Order.total` must equal the sum of `OrderLines`.

**Question:** Does an `@AssertTrue` on `Order` protect against all JDBC writers?

**Answer:** No. This is a cross-row invariant needing an appropriate transaction, data model, or DB strategy; object validation only runs when invoked.

### Exercise 23: Security

A user submits a valid Product payload with someone else's `shopId`.

**Question:** Which layer handles this?

**Answer:** Authorization and tenant-scoped loading in the service, not `@NotNull shopId` or FK.

### Exercise 24: Choosing a Test

You want to prove `CHECK(price >= 0)` exists in a production-like DB.

**Question:** Should you use a setter unit test or a direct-SQL integration test?

**Answer:** An integration test against the real schema with SQL bypassing domain and Bean Validation.

### Exercise 25: Three Layers in One Use Case

**Requirement:** Design a Product creation endpoint enforcing nonnegative price, per-shop unique SKU, and shop-admin-only creation.

**Hint:** DTO `@NotBlank`, `@PositiveOrZero`; service authorizes shop admin + normalizes SKU + optional duplicate pre-check, persists inside a transaction; DB enforces NOT NULL/CHECK/UNIQUE/FK; catch/translate known unique violations after flush/commit, roll back, and return clear error codes.

## 72. JPA Data Validation Design Checklist

Before concluding an invariant is protected:

1. Is the rule field shape, state transition, authorization, or database integrity?
2. Does the request DTO have constraints matching the operation?
3. Is the validator actually triggered at every required entrypoint?
4. Do validation groups run `Default`/create/update groups properly?
5. Do nested DTOs have `@Valid` where needed?
6. Is object validation null-safe and applied to compatible types?
7. Are SKUs/emails normalized consistently before uniqueness checks?
8. Do domain methods reject invalid state transitions?
9. Does the application service verify permissions/tenant from trusted context?
10. Are there cross-entity conditions requiring transactions/locking?
11. Is the rule vulnerable to concurrency between read and write?
12. Is `existsBy...` backed by a real DB UNIQUE constraint?
13. Do entity mappings and actual migration schemas match?
14. Does the DB enforce NOT NULL on required columns?
15. Are there CHECK constraints for unacceptable values?
16. Is there a composite UNIQUE matching the business scope?
17. Are FOREIGN KEYs present for referential integrity?
18. Are DB NULL, collation, and normalization semantics accounted for?
19. Do any writers use JDBC, native SQL, or bulk SQL bypassing JPA validation?
20. Are `@Version`, locks, or atomic SQL used for concurrent updates?
21. Can SQL errors appear at flush or commit?
22. Are exceptions wrapped by the transaction manager handled?
23. Are Bean Validation `ConstraintViolation` and DB constraint violations distinguished?
24. Are DB errors mapped by constraint name/type rather than raw messages?
25. Do failed transactions roll back and open a fresh context on retry?
26. Does the API distinguish validation, business, concurrency, and infrastructure errors?
27. Are mass assignment and overposting prevented?
28. Are domain objects unit-tested without a DB where appropriate?
29. Are constraints integration-tested against a real DB?
30. Do concurrency tests prove duplicates/overselling cannot occur?
31. Is legacy data cleaned up in migrations before adding constraints?
32. Are legacy/import/batch writers tested?
33. Is audit/tracing sufficient to spot repeated constraint violations?
34. Are external events withheld until after commit when consistency requires it?
35. Are Java object state and committed DB state distinguished after rollback?

This checklist is not meant to duplicate every check everywhere mechanically. Its goal is to **make clear which layer is responsible for values, business logic, durability, and concurrent correctness**.

## Conclusion

**Object validation, business rules, and database constraints are three distinct layers of defense in a JPA application.**

- **Object validation** (typically Jakarta Bean Validation) checks the shape and local conditions of DTOs/entities: nullability, length, format, negative numbers, and cross-field constraints. It catches errors early and produces clear field errors, but only runs when triggered.
- **Business/domain validation** determines whether an action is permitted in the current context: authorization, tenant scope, state transitions, quotas, stock, or multi-entity conditions. It belongs in domain methods and application services alongside transactions and concurrency policies.
- **Database constraints** (NOT NULL, CHECK, UNIQUE, FK, PK, and advanced mechanisms) protect persisted state even when an SQL writer bypasses JPA or Bean Validation. They form the final barrier, though they do not replace friendly business messages or authorization workflows.

The hardest part is rarely writing annotations—it is **handling concurrency and error timing**. An `existsBy...` pre-check can pass in two concurrent requests; only a real UNIQUE constraint blocks two committed duplicates. Bean Validation can fail at the API boundary or at JPA flush, while database constraints can fail at SQL execution or commit. Always roll back, identify exceptions by type and cause, map errors selectively, and never continue using a failed persistence context.

When designing a rule, ask yourself: **"Does this rule govern a value, an action, or persisted state? Must it hold when JDBC or native SQL writes data? Can it be violated between two concurrent transactions? And if the DB rejects it at commit, what error will the API return?"** Answering those four questions clearly aligns JPA, domain, and database layers to their proper responsibilities: **catch errors early, express business logic clearly, and never commit invalid data**.
