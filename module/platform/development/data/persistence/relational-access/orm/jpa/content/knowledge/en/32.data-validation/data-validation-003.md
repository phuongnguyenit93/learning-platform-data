# Designing Validation Groups Before Persist, Update, and Remove in JPA

In an application using **Jakarta Persistence (JPA)**, the same entity may require different validation rules depending on **the phase of its data lifecycle**. On creation, we want to ensure required information is present. On update, we want to preserve invariants of the existing record and apply rules specific to edits. Before deletion, we may need to confirm the record is in a state that permits removal.

For example, in a sales system with a `CatalogItem` entity:

- **Before persist:** product SKU, name, and price must be valid; the record is created in `DRAFT` status.
- **Before update:** general invariants still hold; editing details of a published product must obey corresponding rules.
- **Before remove:** only an item in `DRAFT` or `ARCHIVED` status may be deleted under the example's simple policy.

If every constraint is placed in a single group, phase-specific rules leak into other phases. Jakarta Bean Validation supports **validation groups**—marker interfaces—and JPA integrates them into **pre-persist**, **pre-update**, and **pre-remove** events.

~~~text
Application service
      |
      v
EntityManager.persist(entity)
           or
managed entity mutated and flushed
           or
EntityManager.remove(entity)
      |
      v
JPA lifecycle validation integration
      |
      +-- pre-persist -> validation group on create
      |
      +-- pre-update  -> validation group on update
      |
      +-- pre-remove  -> validation group before delete
      |
      v
Bean Validation provider evaluates constraints
      |
      +-- No violations -> proceed with lifecycle/SQL
      |
      +-- Violations    -> ConstraintViolationException,
                           operation/transaction fails
~~~

**Key point:** validation groups are a mechanism to **select which set of rules runs**, not a way to open transactions, detect concurrent modifications by another user, or replace database constraints. Notably, JPA **validates the `Default` group before persist and update by default, yet normally triggers no validation group before remove** unless configured.

This lesson covers declaring groups, attaching constraints, configuring lifecycle validation properties in `persistence.xml`, designing groups and group sequences, distinguishing automatic validation from service/API validation, handling cascades, deletion limits, and testing with a real `EntityManager`.

## 1. Why Distinguish Persist, Update, and Remove?

An entity can go through three distinct operations:

~~~text
NEW/TRANSIENT
      |
      | EntityManager.persist
      v
MANAGED
      |
      | mutate persistent fields
      v
DIRTY MANAGED
      |
      | flush/commit
      v
DATABASE UPDATE

MANAGED
      |
      | EntityManager.remove
      v
REMOVED
      |
      | flush/commit
      v
DATABASE DELETE
~~~

Each phase has different conditions. For instance:

| Rule | On Create | On Update | On Delete |
| --- | --- | --- | --- |
| Non-empty SKU | Needed | Still an invariant if SKU is stored | Not the primary check |
| Nonnegative price | Needed | Needed | Usually irrelevant |
| Non-duplicate SKU | Must be protected by DB UNIQUE | Relevant if editing SKU is allowed | No |
| Only unpublished items can be deleted | No | No | Needed |
| Cannot delete when referencing orders exist | No | No | Needs transaction, FK/domain query |

Do not use arbitrary annotations to describe all of these requirements. Classify them into:

1. Constraints on the **current entity state**.
2. Constraints applying only to a specific lifecycle phase.
3. Rules requiring reads of **other entities or the database**.
4. Constraints that must be enforced by the database during concurrent transactions.

Validation groups primarily address (1) and (2). Services/transactions and DB constraints handle the rest.

## 2. Bean Validation and JPA Are Related Specifications, Not Identical

**Jakarta Bean Validation** provides:

- Constraints such as `@NotNull`, `@NotBlank`, `@Size`, `@Min`, `@DecimalMin`.
- Marker interfaces for validation groups.
- `Validator.validate(object, groups...)`.
- Cascade validation via `@Valid`.
- Group sequences and group conversion.

**Jakarta Persistence** provides:

- Entity lifecycle and `EntityManager`.
- Persistence context, dirty checking, flush, and transaction integration.
- Properties specifying **which Bean Validation groups must run at each lifecycle event**.

An entity:

~~~java
@Entity
public class CatalogItem {

    @NotBlank
    private String sku;

    // ...
}
~~~

does not by itself state when it will be validated. Behavior depends on the JPA validation mode, Bean Validation provider, and group configuration for pre-persist/pre-update/pre-remove.

### Namespaces in This Lesson

This lesson uses:

~~~java
jakarta.persistence.*
jakarta.validation.*
jakarta.validation.constraints.*
~~~

matching modern Jakarta Persistence/Bean Validation. Older JPA 2.x projects may use `javax.persistence.*` and `javax.validation.*`; do not mix namespaces across generations without verifying dependencies and providers.

## 3. What Is a Validation Group?

A **group** is typically just a marker interface:

~~~java
package com.example.shop.validation;

public interface OnCreate {
}
~~~

Similarly:

~~~java
package com.example.shop.validation;

public interface OnUpdate {
}
~~~

And:

~~~java
package com.example.shop.validation;

public interface OnRemove {
}
~~~

These interfaces **contain no execution logic**. They act as labels for tagging constraints and selecting them when invoking the validator.

Example:

~~~java
@NotBlank(groups = OnCreate.class)
private String sku;
~~~

The constraint is selected only when validating a group set that includes `OnCreate` per Bean Validation rules. Validating only `OnUpdate.class` does not automatically include this constraint.

### Group Names Have No Magic

`OnCreate`, `OnUpdate`, and `OnRemove` are project conventions, not built-in JPA enums. You can name them `CreateChecks`, `UpdateChecks`, `DeleteChecks`, provided annotations and JPA configuration use the exact same names consistently.

## 4. The `Default` Group

Bean Validation defines:

~~~java
import jakarta.validation.groups.Default;
~~~

If a constraint **omits the `groups` attribute**, it belongs to `Default`:

~~~java
@NotNull
private BigDecimal price;
~~~

is group-equivalent to:

~~~java
@NotNull(groups = Default.class)
private BigDecimal price;
~~~

### `Default` Is Not Automatically Included in Other Groups

Suppose:

~~~java
@NotNull
private BigDecimal price;

@NotBlank(groups = OnCreate.class)
private String sku;
~~~

Calling:

~~~java
validator.validate(item, OnCreate.class);
~~~

**does not automatically** check `@NotNull` on `price`, because `price` belongs to `Default`, not `OnCreate`.

To check both:

~~~java
validator.validate(
    item,
    Default.class,
    OnCreate.class
);
~~~

Or use a well-designed group sequence or group inheritance hierarchy.

This is a frequent mistake when changing `pre-persist` configuration from `Default` to `OnCreate` alone: constraints without explicit groups **get silently skipped**.

## 5. Do Not Write Every Constraint Twice Unless Necessary

There are two common strategies.

### Strategy A — Shared Constraints Belong to `Default`

~~~java
@NotBlank
private String name;

@NotNull
@DecimalMin("0.00")
private BigDecimal price;

@AssertTrue(groups = OnRemove.class)
public boolean isDeletionAllowed() {
    return status == ItemStatus.DRAFT
        || status == ItemStatus.ARCHIVED;
}
~~~

Then configure both pre-persist and pre-update **to include `Default`**, while pre-remove uses `OnRemove`.

Advantage: a core invariant is declared in one place.

### Strategy B — Explicitly Declare Constraints Across Multiple Groups

~~~java
@NotBlank(groups = {
    OnCreate.class,
    OnUpdate.class
})
private String name;
~~~

Advantage: reading the annotation immediately shows which phases apply. Disadvantage: repeating group names becomes noisy and harder to maintain when adding new groups.

### Which Should You Choose?

For domain entities with many shared invariants, **`Default` for always-true rules** plus dedicated groups for phase-specific rules is usually easier to maintain. If a project wants completely separate groups, enforce a clear policy so shared constraints are never omitted by mistake.

## 6. Configuring JPA's Three Lifecycle Validation Properties

JPA uses the property keys:

~~~text
jakarta.persistence.validation.group.pre-persist
jakarta.persistence.validation.group.pre-update
jakarta.persistence.validation.group.pre-remove
~~~

They specify **which constraint groups Bean Validation runs when JPA executes the corresponding lifecycle validation**.

| Property | Event | Purpose |
| --- | --- | --- |
| `jakarta.persistence.validation.group.pre-persist` | Before lifecycle persist/INSERT | Selects groups validated before creation |
| `jakarta.persistence.validation.group.pre-update` | Before lifecycle entity update | Selects groups validated before UPDATE |
| `jakarta.persistence.validation.group.pre-remove` | Before lifecycle remove/DELETE | Selects groups validated before deletion |

### Important Default Values

In standard Bean Validation/JPA configuration:

- **pre-persist** checks `jakarta.validation.groups.Default`.
- **pre-update** checks `jakarta.validation.groups.Default`.
- **pre-remove** **checks no groups by default**.

Therefore, merely adding:

~~~java
@AssertTrue(groups = OnRemove.class)
public boolean isDeletionAllowed() {
    return status == ItemStatus.DRAFT;
}
~~~

**is not enough to expect `EntityManager.remove()` to check `OnRemove`**. You must configure the pre-remove group or validate explicitly in the service.

## 7. Configuring `persistence.xml` for All Three Groups

Assume the groups reside in package:

~~~text
com.example.shop.validation.OnCreate
com.example.shop.validation.OnUpdate
com.example.shop.validation.OnRemove
~~~

Example `persistence.xml` fragment:

~~~xml
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    version="3.1">
  <persistence-unit name="shopPU"
                    transaction-type="RESOURCE_LOCAL">

    <validation-mode>AUTO</validation-mode>

    <properties>
      <property
          name="jakarta.persistence.validation.group.pre-persist"
          value="jakarta.validation.groups.Default,com.example.shop.validation.OnCreate"/>

      <property
          name="jakarta.persistence.validation.group.pre-update"
          value="jakarta.validation.groups.Default,com.example.shop.validation.OnUpdate"/>

      <property
          name="jakarta.persistence.validation.group.pre-remove"
          value="com.example.shop.validation.OnRemove"/>
    </properties>
  </persistence-unit>
</persistence>
~~~

This example selects:

~~~text
CREATE:  Default + OnCreate
UPDATE:  Default + OnUpdate
REMOVE:  OnRemove
~~~

### Notes

Class names in the property are **fully qualified class names**, comma-separated, matching compiled classes on the classpath. This fragment omits JDBC properties, provider settings, and entity scanning, which must be added in a real persistence unit.

### Why Does `pre-remove` Omit `Default` in This Example?

`Default` typically contains data-completeness rules for a valid live entity, which are not necessarily deletion preconditions. When deleting an invalid legacy row that business policy allows cleaning up, accidentally running `Default` on remove can block cleanup needlessly.

If business rules require `Default` on remove, configure it explicitly. **Choosing which groups apply to remove is a business decision**, not an obligation to copy `pre-update`.

## 8. Where Else Can Properties Be Set Besides `persistence.xml`?

Depending on JPA bootstrap and how `EntityManagerFactory` is managed, persistence unit properties can be passed programmatically or via framework configuration, e.g., when creating `EntityManagerFactory`:

~~~java
Map<String, Object> properties = new HashMap<>();

properties.put(
    "jakarta.persistence.validation.group.pre-persist",
    "jakarta.validation.groups.Default,"
        + "com.example.shop.validation.OnCreate");

properties.put(
    "jakarta.persistence.validation.group.pre-update",
    "jakarta.validation.groups.Default,"
        + "com.example.shop.validation.OnUpdate");

properties.put(
    "jakarta.persistence.validation.group.pre-remove",
    "com.example.shop.validation.OnRemove");

EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "shopPU", properties);
~~~

Bootstrap methods and property overrides must follow the actual provider and container. In Spring Boot, ensure properties are forwarded to the **JPA provider**, rather than confusing them with Spring MVC validation options.

### Do Not Use `Query.setHint` to Configure Pre-Remove Groups System-Wide

Lifecycle validation groups are a persistence-unit / EMF integration setting; not every `Query.setHint()` meaningfully overrides them.

To validate a specific operation against another group, calling `Validator.validate(entity, Group.class)` explicitly in the service is far clearer than relying on an unsupported query hint.

## 9. `ValidationMode`: `AUTO`, `CALLBACK`, `NONE`

JPA defines:

~~~java
import jakarta.persistence.ValidationMode;
~~~

Modes:

| Mode | General Meaning |
| --- | --- |
| `AUTO` | Integrates validation when a compatible Bean Validation provider is present, per environment rules |
| `CALLBACK` | Requires callback-style validation; missing a compatible provider can fail bootstrap |
| `NONE` | Disables JPA's automatic Bean Validation integration |

In XML:

~~~xml
<validation-mode>AUTO</validation-mode>
~~~

### Does `NONE` Disable All Validation in the Application?

No. If a service calls:

~~~java
validator.validate(item, OnCreate.class);
~~~

that is **explicit Bean Validation**; the persistence unit's `ValidationMode.NONE` is not a global kill switch for `Validator`.

### Does `AUTO` Mean a Provider Is Always Present?

No. A compatible Bean Validation API/provider and integration must exist. An app with JPA but no compatible Bean Validation implementation may skip constraints silently in `AUTO`.

Thus, if production relies on lifecycle validation for data protection, write **real integration tests**; never assume annotations are running just by reading them.

## 10. Preparing Maven Dependencies

Example for Jakarta Persistence and Bean Validation:

~~~xml
<dependencies>
  <dependency>
    <groupId>jakarta.persistence</groupId>
    <artifactId>jakarta.persistence-api</artifactId>
    <version><!-- runtime-compatible version --></version>
  </dependency>

  <dependency>
    <groupId>jakarta.validation</groupId>
    <artifactId>jakarta.validation-api</artifactId>
    <version><!-- runtime-compatible version --></version>
  </dependency>

  <!-- Add a JPA provider like Hibernate ORM/EclipseLink
       and a Bean Validation implementation like Hibernate Validator
       compatible with the project's Jakarta stack. -->
</dependencies>
~~~

This is an **illustrative outline**, not a ready-to-run copy-paste POM. Never leave placeholder comments in real builds; pick versions via BOM/framework and verify provider integrations.

### Bean Validation Implementation Differs from JPA Provider

Hibernate ORM and Hibernate Validator are two separate projects/components with distinct roles:

- Hibernate ORM provides JPA persistence.
- Hibernate Validator provides the Bean Validation implementation.

Sharing the "Hibernate" brand name does not mean the JPA provider automatically brings every Bean Validation implementation dependency.

## 11. Designing the Running Example: `CatalogItem`

Let's model a stateful catalog item:

~~~java
package com.example.shop.domain;

public enum ItemStatus {
    DRAFT,
    PUBLISHED,
    ARCHIVED
}
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE catalog_items (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    sku VARCHAR(80) NOT NULL,
    name VARCHAR(160) NOT NULL,
    price NUMERIC(14, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,

    CONSTRAINT uq_item_tenant_sku
      UNIQUE (tenant_id, sku),

    CONSTRAINT ck_item_price
      CHECK (price >= 0),

    CONSTRAINT ck_item_status
      CHECK (status IN (
        'DRAFT', 'PUBLISHED', 'ARCHIVED'
      ))
);
~~~

`NOT NULL`, `UNIQUE`, and `CHECK` constraints live in the database and protect all compatible writers, including JDBC, native SQL, or external services without Bean Validation.

### Why Include `@Version`?

If two users update the same `CatalogItem` in separate transactions, Bean Validation does not detect lost updates. `@Version` enables optimistic concurrency checks on JPA managed-entity write paths.

Validation and versioning solve two different classes of problems.

## 12. Marker Interfaces for the Events

~~~java
package com.example.shop.validation;

public interface OnCreate {
}
~~~

~~~java
package com.example.shop.validation;

public interface OnUpdate {
}
~~~

~~~java
package com.example.shop.validation;

public interface OnRemove {
}
~~~

These groups are referenced by constraints and persistence configuration; they are not JPA lifecycle annotations.

### Why Not Create an Enum?

Bean Validation groups are identified by **Class/interface tokens**, not an enum:

~~~java
validator.validate(item, OnCreate.class);
~~~

You cannot substitute:

~~~java
validator.validate(item, Operation.CREATE); // Wrong API.
~~~

To communicate with domain code via an operation enum, the application can map enum values to groups, while the Bean Validation API itself takes `Class<?>... groups`.

## 13. Entity with Shared Constraints and Specific Groups

~~~java
package com.example.shop.domain;

import com.example.shop.validation.OnCreate;
import com.example.shop.validation.OnUpdate;
import com.example.shop.validation.OnRemove;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;
import java.math.BigDecimal;

@Entity
@Table(name = "catalog_items")
public class CatalogItem {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotNull
    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @NotBlank
    @Size(max = 80)
    @Column(nullable = false, length = 80)
    private String sku;

    @NotBlank
    @Size(max = 160)
    @Column(nullable = false, length = 160)
    private String name;

    @NotNull
    @DecimalMin("0.00")
    @Column(nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private ItemStatus status;

    @Version
    @Column(nullable = false)
    private Long version;

    protected CatalogItem() {
    }

    public CatalogItem(
            Long tenantId,
            String sku,
            String name,
            BigDecimal price) {
        this.tenantId = tenantId;
        this.sku = sku;
        this.name = name;
        this.price = price;
        this.status = ItemStatus.DRAFT;
    }

    @AssertTrue(
        groups = OnCreate.class,
        message = "New item must be in DRAFT status")
    public boolean isNewItemInDraft() {
        return status == ItemStatus.DRAFT;
    }

    @AssertTrue(
        groups = OnRemove.class,
        message = "Only DRAFT or ARCHIVED items may be deleted")
    public boolean isDeletionAllowed() {
        return status == ItemStatus.DRAFT
            || status == ItemStatus.ARCHIVED;
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public ItemStatus getStatus() { return status; }
    public Long getVersion() { return version; }

    public void changeName(String nextName) {
        this.name = nextName;
    }

    public void changePrice(BigDecimal nextPrice) {
        this.price = nextPrice;
    }

    public void publish() {
        if (status != ItemStatus.DRAFT) {
            throw new IllegalStateException(
                "Only DRAFT items can be published");
        }
        status = ItemStatus.PUBLISHED;
    }

    public void archive() {
        if (status != ItemStatus.PUBLISHED) {
            throw new IllegalStateException(
                "Only PUBLISHED items can be archived");
        }
        status = ItemStatus.ARCHIVED;
    }
}
~~~

### Meaning of Groups in This Entity

- `@NotBlank`, `@NotNull`, `@DecimalMin`, `@Size` belong to **`Default`**. They are shared invariants whenever the record is persisted or updated.
- `isNewItemInDraft()` belongs to **`OnCreate`**. This requirement applies specifically at creation.
- `isDeletionAllowed()` belongs to **`OnRemove`**. This requirement applies on deletion.
- `OnUpdate` currently has no dedicated constraint in this minimal example; the group is still defined so policy can expand cleanly if needed.

### Be Careful with Property-Access Validation

`@AssertTrue` on the JavaBean getter `isDeletionAllowed()` constrains a computed boolean property. With field-access JPA mapping (since `@Id` is on a field), it does not become a database column. Never query the database inside such a getter.

### Why Not Put `@Null(groups=OnCreate)` on `id`?

For IDs generated by the database or provider, when the generated ID gets assigned relative to lifecycle validation varies by generation strategy. The rule "clients cannot supply their own ID" belongs on the **create request DTO**, not solely on entity `@Null(id)` at pre-persist.

## 14. Defining an Update-Only Constraint

Suppose business rules require `name` on update to have at least 5 characters, while creation allows shorter draft names:

~~~java
@NotBlank
@Size(max = 160)
@Size(
    min = 5,
    groups = OnUpdate.class,
    message = "Name on update must be at least 5 characters")
private String name;
~~~

When pre-persist is configured as `Default + OnCreate`:

~~~text
Name "Ab" is non-empty, <=160 -> valid under these groups.
~~~

When pre-update is configured as `Default + OnUpdate`:

~~~text
Name "Ab" -> violates @Size(min=5).
~~~

### Note on Realistic Policy

This example illustrates **phase-based differences**. A rule like "newly created names may be shorter than updated names" may not fit every domain. Have a real business justification before splitting groups rather than creating groups just to have extra interfaces.

### Note on Multiple Constraints of the Same Type

Multiple constraints of the same annotation type on one field are supported in Bean Validation via repeatable/composed annotations in modern versions. If an older environment lacks direct repeatable syntax, use the container annotation or move the rule into a class-level constraint.

## 15. Bean Validation Checks Entity State, Not "Only Dirty Fields"

In JPA `pre-update`:

~~~java
item.changePrice(new BigDecimal("125000.00"));
~~~

When validation runs, it applies `Default + OnUpdate` to the **entire entity state**, not only to `price` simply because Java code changed `price`.

Implications:

- If `name` violates an `OnUpdate` constraint even though it wasn't touched in the current transaction, updating `price` still fails.
- If a legacy entity already holds invalid data, editing any property can be blocked.
- Validation groups are not a diff system tracking "which fields the client sent" or "which delta changed."

### If You Only Want to Validate a Single Incoming Field from a Request

Do that on the DTO/command before touching the entity:

~~~java
public record ChangePriceRequest(
    @NotNull
    @DecimalMin("0.00")
    BigDecimal price
) {
}
~~~

Still retain **final entity invariants** and DB constraints. Never disable entity-state validation just to bypass a broken legacy row without a migration plan.

## 16. From API Request to Lifecycle Validation

A request to create an item:

~~~json
{
  "sku": "BOOK-JPA",
  "name": "Java Persistence",
  "price": 150000.00
}
~~~

The controller can validate the input DTO first:

~~~java
public record CreateCatalogItemRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @DecimalMin("0.00") BigDecimal price
) {
}
~~~

The service constructs the entity and persists it:

~~~java
CatalogItem item = new CatalogItem(
    tenantId,
    request.sku(),
    request.name(),
    request.price()
);

em.persist(item);
~~~

At flush/commit, JPA lifecycle validation checks the configured pre-persist groups.

### Why Are Two Validation Layers Needed?

**DTO validation** produces early errors tied to the request contract. **Entity validation** guards persistent state before writing, even when entities are created by a batch job bypassing the HTTP controller. **DB constraints** protect data across every database writer.

No single layer completely replaces the others.

## 17. `@Valid` and `@Validated` in Spring Are Not Lifecycle Groups

In Spring MVC:

~~~java
@PostMapping("/catalog-items")
public ResponseEntity<?> create(
        @Valid @RequestBody CreateCatalogItemRequest request) {
    // ...
}
~~~

`@Valid` triggers Bean Validation on the request DTO via Spring MVC integration. It **is not a JPA pre-persist property**.

If using Spring's `@Validated`:

~~~java
@Validated(OnCreate.class)
@RequestBody CreateCatalogItemRequest request
~~~

that tells Spring which validation group to apply to the **request argument**; it does not make JPA `EntityManager` automatically pick `OnCreate` for persistence operations. The configurations are independent.

### `@Validated` Is Spring-Specific

`org.springframework.validation.annotation.Validated` belongs to Spring, whereas `jakarta.validation.Valid` belongs to Bean Validation. In plain Java/Jakarta EE, use `Validator` and the corresponding framework integrations.

### Do Not Use Entities as Request DTOs by Default

An entity carries `id`, `tenantId`, `version`, associations, and server-controlled fields. Deserializing JSON directly into an entity risks over-posting and authorization bypasses. DTOs cleanly isolate client-editable fields.

## 18. Manual Validation with `Validator`

JPA lifecycle validation may run only at flush/commit. Sometimes a service wants to fail early before doing further work.

~~~java
import jakarta.validation.Validator;
import jakarta.validation.ConstraintViolation;
import jakarta.validation.groups.Default;

Set<ConstraintViolation<CatalogItem>> violations =
    validator.validate(
        item,
        Default.class,
        OnCreate.class
    );

if (!violations.isEmpty()) {
    throw new IllegalArgumentException(
        "Item does not meet creation criteria");
}
~~~

Here `validator` is typically injected by CDI/Spring/Bean Validation integration, or obtained from `ValidatorFactory`.

### Does `Validator.validate()` Write to the Database?

No. It checks object constraints for the requested groups; the API itself is not `EntityManager.flush`. A custom `ConstraintValidator` could query the DB, though that is risky and not `Validator`'s intended role.

### You Can Validate Early, Yet JPA Still Checks on Write

~~~text
Service validate() -> OK
Service modifies another property
flush() -> Entity validation detects invalid state
~~~

That is why manual validation does not necessarily replace lifecycle validation. When business integrity requires protecting persistent state, keep JPA/DB checks at the write boundary.

## 19. How Are Groups Selected When Calling `Validator`?

Options:

~~~java
validator.validate(item);
~~~

Validates the `Default` group.

~~~java
validator.validate(item, OnCreate.class);
~~~

Selects only `OnCreate` and groups connected via inheritance or sequence.

~~~java
validator.validate(
    item,
    Default.class,
    OnCreate.class
);
~~~

Selects both `Default` and `OnCreate`.

### Do Not Pass Strings Instead of `Class` to the `Validator` API

Wrong:

~~~java
validator.validate(item, "OnCreate");
~~~

Right:

~~~java
validator.validate(item, OnCreate.class);
~~~

JPA XML properties take **string class names**, while the `Validator` Java API takes **`Class<?> group` tokens**.

## 20. Validating Single Properties and `validateValue`

Bean Validation offers:

~~~java
validator.validateProperty(
    item,
    "name",
    OnUpdate.class
);
~~~

to validate a single named property against a group.

It also provides:

~~~java
validator.validateValue(
    CatalogItem.class,
    "price",
    new BigDecimal("-10.00"),
    Default.class
);
~~~

to test a hypothetical value against a property's constraints without applying that state to a managed entity.

### When Is This Useful?

When a form wants to check "is this new price valid per constraints?" prior to mutating state.

### Limitations

- Cross-field and class-level invariants are not covered like full-object validation.
- Knows nothing about transaction state or DB uniqueness.
- Single-property validation does not guarantee the final entity is valid.

Thus, these APIs support early feedback but **do not replace full-state validation and database constraints at commit**.

## 21. Group Inheritance

Groups can extend other groups:

~~~java
package com.example.shop.validation;

public interface BasicChecks {
}
~~~

~~~java
package com.example.shop.validation;

public interface OnUpdate extends BasicChecks {
}
~~~

When a group is requested, Bean Validation's group inheritance rules cause constraints on super-interface groups to be evaluated alongside the extending group.

Example:

~~~java
@NotNull(groups = BasicChecks.class)
private BigDecimal price;
~~~

When validating:

~~~java
validator.validate(item, OnUpdate.class);
~~~

constraints in `BasicChecks` are also selected via group inheritance.

### Why Avoid Indiscriminate Inheritance?

If `OnRemove` extends a group containing all `CreateChecks`, deletion could be blocked for missing fields irrelevant to deletion. Design group hierarchies from **business meaning**, not just to save keystrokes.

## 22. Group Sequences for Phased Validation

In an operation, you may want **basic constraints checked first**, followed by more complex constraints.

~~~java
package com.example.shop.validation;

import jakarta.validation.GroupSequence;
import jakarta.validation.groups.Default;

@GroupSequence({
    Default.class,
    OnCreate.class
})
public interface CreateChecksInOrder {
}
~~~

Invocation:

~~~java
validator.validate(
    item,
    CreateChecksInOrder.class
);
~~~

Meaning: evaluate `Default` first. If `Default` has violations, Bean Validation **does not proceed** to `OnCreate` in the sequence.

### Why Is This Useful?

For example:

1. Check `name` is non-blank and `price` is non-null.
2. Only if valid, run a more complex create-specific constraint.

### Does Not Guarantee Order of Individual Constraints Within the Same Group

A group sequence orders **between groups**, not "`@NotNull` before `@Size` before `@DecimalMin`" on properties within the same group.

With multiple violations inside one group, the API does not guarantee discovery or iteration order matches annotation declaration order.

## 23. Group Sequence for Update

Similarly:

~~~java
@GroupSequence({
    Default.class,
    OnUpdate.class
})
public interface UpdateChecksInOrder {
}
~~~

Service:

~~~java
Set<ConstraintViolation<CatalogItem>> violations =
    validator.validate(
        item,
        UpdateChecksInOrder.class
    );
~~~

### Can a Group Sequence Be Configured as a Lifecycle Group?

You can reference a group sequence interface when selecting operation groups in environments/providers supporting it per Bean Validation rules, yet you must verify exact semantics and test real JPA integration.

For example:

~~~xml
<property
    name="jakarta.persistence.validation.group.pre-update"
    value="com.example.shop.validation.UpdateChecksInOrder"/>
~~~

uses the sequence interface as the validation root for pre-update.

### When Is a Sequence Unnecessary?

If you only have a few fast constraints, configuring `Default,OnUpdate` is enough. A sequence makes sense when phase ordering matters—for example, skipping an expensive validator when basic fields are already invalid.

## 24. Do Not Overlap `Default` and a Group Sequence Arbitrarily

Suppose:

~~~java
@GroupSequence({Default.class, OnCreate.class})
public interface CreateChecksInOrder {
}
~~~

and you call:

~~~java
validator.validate(
    item,
    Default.class,
    CreateChecksInOrder.class
);
~~~

This makes the design harder to reason about: `Default` is requested directly while also appearing inside the sequence. Bean Validation deduplicates certain validations per spec, yet **you should not rely on overlapping group lists to produce arbitrary ordering**.

### Pick One Consistent Contract

- If ordering matters: validate the **sequence interface**.
- If ordering does not matter: validate independent groups.

### Class-Level `Default` Group Sequence Redefinition Is a Special Case

Bean Validation also permits **redefining the `Default` group sequence on a class**, requiring the sequence to include the bean class itself per the specification. That differs from defining an independent sequence interface as shown above.

Do not copy:

~~~java
@GroupSequence({Default.class, OnCreate.class})
@Entity
public class CatalogItem { ... }
~~~

to redefine `Default` on the class: that violates the `Default` redefinition rules. When class-level default redefinition is needed, study `@GroupSequence({CatalogItem.class, ...})` and its cascading effects; do not treat it as required for lifecycle groups.

## 25. When Should `OnCreate` and `OnUpdate` Live Only on DTOs?

An entity may have unchanging invariants throughout its life, while **request contracts** differ:

~~~text
CreateItemRequest:
  sku, name, price are all required

PatchItemRequest:
  name and price are optional
  omitted field means "no change"
~~~

If you put `@NotNull(groups=OnUpdate.class)` on `entity.price`, pre-update checks **the entity's final state**, without knowing whether `price` was sent in the PATCH payload.

### Better Design

Create DTO:

~~~java
public record CreateItemRequest(
    @NotBlank String sku,
    @NotBlank String name,
    @NotNull @DecimalMin("0.00") BigDecimal price
) {
}
~~~

Patch DTO:

~~~java
public record ChangeItemNameRequest(
    @NotBlank
    @Size(max = 160)
    String name,

    @NotNull
    Long expectedVersion
) {
}
~~~

The entity keeps `Default` constraints for shared invariants. The service applies updates to the managed entity after verifying permissions and version, and JPA checks entity state at flush.

### Why Does This Matter?

**Lifecycle validation groups are not a one-to-one match for HTTP methods.** A PATCH operation might trigger INSERT, UPDATE, or no write depending on the use case; conversely, a non-HTTP batch writer still needs entity lifecycle validation.

## 26. Immutability Constraints Do Not Rely Only on Bean Validation

A `PUBLISHED` Product must not change its SKU. Should you add:

~~~java
@AssertTrue(groups = OnUpdate.class)
public boolean isSkuUnchanged() { ... }
~~~

Not easily, because the current entity normally holds only the **new SKU value**, not a portable snapshot of the "old SKU" to compare against. State-based validators lack full mutation history.

### How to Handle It

- Do not expose a domain method to change SKU on PUBLISHED entities.
- Have the service verify status and version before calling mutations.
- If DB enforcement is required, use triggers/constraints or an appropriate data model.
- For concurrent writes, use optimistic locking or pessimistic locks per use case.

**The `OnUpdate` group does not automatically know which fields changed.** Keep that characteristic in mind when designing constraints.

## 27. When Is `PrePersist` Checked?

In JPA, calling:

~~~java
em.persist(item);
~~~

transitions the new entity to managed state and schedules/initiates persistence per generation strategy and provider. **SQL INSERT and lifecycle validation may occur at flush or at another point depending on JPA/provider**, so never infer from `persist()` returning without exception that the record is valid and committed.

Example:

~~~java
tx.begin();
em.persist(item);

// With many providers, validation/INSERT may
// not have completed here yet.

em.flush();
tx.commit();
~~~

### When Will `ConstraintViolationException` Be Thrown?

Possibly during:

- `persist()`/flush path if the provider validates eagerly.
- `em.flush()`.
- `tx.commit()` when flush triggers automatically.

**Error-handling code must wrap the transaction boundary**, not only the setter or `persist` call.

## 28. `PreUpdate` Applies Only When a Matching Lifecycle UPDATE Occurs

A transaction:

~~~java
CatalogItem item = em.find(
    CatalogItem.class, itemId);

// No changes made.

tx.commit();
~~~

gives no reason for a provider to issue a SQL UPDATE solely to check `OnUpdate`.

### When the Entity Is Dirty

~~~java
item.changePrice(new BigDecimal("125000.00"));
em.flush();
~~~

the provider runs the update path and applies pre-update lifecycle validation if Bean Validation integration is enabled.

### Do Not Use Pre-Update as Validation for Every GET

To validate a newly loaded entity, call `Validator.validate()` explicitly in the service or run a dedicated data-quality check. Pre-update lifecycle validation is not a generic "validate on every entity access" hook.

## 29. `PreRemove` Validates No Groups by Default

This is easy to overlook.

Declaring:

~~~java
@AssertTrue(groups = OnRemove.class)
public boolean isDeletionAllowed() {
    return status == ItemStatus.DRAFT
        || status == ItemStatus.ARCHIVED;
}
~~~

is not enough. Without configuring:

~~~text
jakarta.persistence.validation.group.pre-remove
~~~

JPA lifecycle validation normally **checks no groups on remove by default**.

### Explicit Configuration

~~~xml
<property
    name="jakarta.persistence.validation.group.pre-remove"
    value="com.example.shop.validation.OnRemove"/>
~~~

### Why Is the Default Different?

When deleting, many pre-save validity rules no longer matter. For instance, a legacy record missing `name` may need to be deleted for cleanup. Running all `Default` constraints before remove could block cleanup.

Depending on the domain, pre-remove checks must be **designed deliberately**.

## 30. Remove in a Service: Transaction, State, and Permissions

A resource-local JPA service:

~~~java
public void deleteItem(
        EntityManager em,
        long tenantId,
        long itemId) {

    CatalogItem item =
        em.find(CatalogItem.class, itemId);

    if (item == null
            || !Objects.equals(
                item.getTenantId(), tenantId)) {
        throw new ItemNotFoundException(itemId);
    }

    // Check business rules explicitly here,
    // rather than relying solely on callback config.
    if (!item.isDeletionAllowed()) {
        throw new IllegalStateException(
            "Current status does not allow deletion");
    }

    em.remove(item);
}
~~~

This method **assumes `EntityManager` already participates in an active transaction**, and `ItemNotFoundException` is an application unchecked exception.

### Why Check in Both the Service and Pre-Remove?

The service returns clear business errors and verifies tenant/ACL rules, while pre-remove Bean Validation supplies **an extra state guard** for other JPA managed-entity delete paths.

However, if the business rule must query whether referencing Bookings or OrderLines exist, perform that in the right transaction and still rely on FK/constraints for integrity under concurrency.

## 31. Deleting with Related-Entity Checks: Limits of Group Validation

Example:

> Do not delete `CatalogItem` if referencing `OrderLine` rows exist.

An `@AssertTrue(groups=OnRemove.class)` inspecting only `CatalogItem` fields **cannot know** what is in `order_lines` unless the callback/validator queries the DB.

Querying the DB inside an entity validator introduces risks:

- N+1 queries when deleting multiple items.
- Race conditions between SELECT and DELETE.
- Differing transaction isolation semantics.
- Hard-to-manage repository injection / provider lifecycles.
- Re-entrant entity reads / validation queries.

### Better Approach

1. Check the business condition in the service for early user-friendly errors.
2. Have a database foreign key `order_lines.item_id -> catalog_items.id` with the appropriate DELETE rule.
3. If coordinated state transitions are required, use row locks, optimistic versioning, or atomic SQL.
4. Handle database constraint violations at the transaction boundary.

**A validation group does not turn a "no related rows exist" check into an atomic check under concurrent transactions.**

## 32. Do Not Use Class-Level Constraints to Call Repositories Arbitrarily

While some environments allow dependency injection into constraint validators:

~~~java
public boolean isValid(
        CatalogItem item,
        ConstraintValidatorContext context) {
    return !orderRepository.existsByItemId(item.getId());
}
~~~

should not be your default pre-remove solution.

### Race Example

~~~text
TX_A: Validator queries -> no OrderLine.
TX_B: INSERTS OrderLine referencing Item and COMMITS.
TX_A: DELETES CatalogItem.
~~~

Without an FK or proper locking/isolation, data integrity breaks. The validator reflects only **query time**, not DELETE time.

### When Is a Class-Level Constraint Useful?

When the condition depends solely on **local entity state**, such as two timestamps having valid ordering or a status matching a flag.

Database-wide rules belong in transactions/services and DB constraints.

## 33. Creating a Custom Constraint for `OnRemove` When Local Logic Is Complex

If deletion requires checking multiple **local fields**, you can write a class-level constraint.

Annotation:

~~~java
package com.example.shop.validation;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy =
    RemovalAllowedValidator.class)
public @interface RemovalAllowed {

    String message()
        default "Deletion criteria not met";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
~~~

Validator:

~~~java
package com.example.shop.validation;

import com.example.shop.domain.CatalogItem;
import com.example.shop.domain.ItemStatus;
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class RemovalAllowedValidator
        implements ConstraintValidator<
            RemovalAllowed, CatalogItem> {

    @Override
    public boolean isValid(
            CatalogItem item,
            ConstraintValidatorContext context) {

        if (item == null) {
            return true;
        }

        return item.getStatus() == ItemStatus.DRAFT
            || item.getStatus() == ItemStatus.ARCHIVED;
    }
}
~~~

Applying to the entity:

~~~java
@Entity
@RemovalAllowed(groups = OnRemove.class)
public class CatalogItem {
    // ...
}
~~~

### Null Semantics

In the example, the validator returns `true` when the object is null because non-nullness of the reference is normally checked by `@NotNull` on the owning property. This is a common convention for custom constraints, though not mandatory for every validator.

### Do Not Register Two Redundant Constraints Blindly

If the entity already has `@AssertTrue(groups=OnRemove.class)` on `isDeletionAllowed()`, adding `@RemovalAllowed(groups=OnRemove.class)` with identical logic produces duplicate violations. Pick one representation, or keep both only if their messages/semantics genuinely differ.

## 34. `@Valid` for Cascading Validation

An embeddable and entity:

~~~java
@Embeddable
public class Address {

    @NotBlank
    private String line1;

    @NotBlank
    private String city;
}
~~~

Entity:

~~~java
@Entity
public class Supplier {

    @Id
    private Long id;

    @Embedded
    @Valid
    private Address address;
}
~~~

`@Valid` requests **cascaded validation** into the referenced object when the validation engine traverses that path for the selected groups and traversability rules.

### `@Valid` Differs from JPA Cascade Persist/Remove

| Annotation | Mechanism | Role |
| --- | --- | --- |
| `jakarta.validation.Valid` | Bean Validation | Cascades constraint validation |
| `jakarta.persistence.CascadeType.PERSIST` | JPA | Cascades persistence operation |
| `jakarta.persistence.CascadeType.MERGE` | JPA | Cascades merge |
| `jakarta.persistence.CascadeType.REMOVE` | JPA | Cascades remove |

Adding `@Valid` **does not persist another `Address` entity or delete associations**.

### `Address` Is Embeddable

Here, `Address` is a value object owned by `Supplier`, not an entity with its own identity. Combining `@Embedded` + `@Valid` is a common pattern for validating nested state.

## 35. Cascade Validation and Active Groups

Suppose:

~~~java
@Embeddable
public class Address {

    @NotBlank
    private String city;

    @NotBlank(groups = OnCreate.class)
    private String line1;
}
~~~

When calling:

~~~java
validator.validate(
    supplier,
    OnCreate.class
);
~~~

and `Supplier` has `@Valid Address address`, the `OnCreate` group propagates per cascading rules. `OnCreate` constraints on `Address` are checked, while `city` (in `Default`) is not selected by `OnCreate` alone.

### If You Need `Default + OnCreate`

~~~java
validator.validate(
    supplier,
    Default.class,
    OnCreate.class
);
~~~

or a well-designed sequence/group conversion.

### Do Not Infer "All Associations Are Valid" from "Parent Valid"

`@Valid` must be placed in the right spots, groups must align, and lazy traversability may restrict unloaded attributes. See the next section.

## 36. `@ConvertGroup` When Parent and Child Use Different Groups

Suppose `Supplier` uses `OnCreate` while `Address` uses `AddressChecks`:

~~~java
public interface AddressChecks {
}
~~~

Address:

~~~java
@NotBlank(groups = AddressChecks.class)
private String city;
~~~

Supplier:

~~~java
@Embedded
@Valid
@ConvertGroup(
    from = OnCreate.class,
    to = AddressChecks.class)
private Address address;
~~~

When validating `Supplier` with `OnCreate`, the group is **converted** while cascading to `address` so constraints in `AddressChecks` are selected.

### Imports

~~~java
import jakarta.validation.Valid;
import jakarta.validation.groups.ConvertGroup;
~~~

### Key Takeaways

- Group conversion applies on a **cascaded validation association/property**.
- It creates no new transaction.
- It does not "convert" `Supplier`'s own constraints.
- Never use group conversion in a way that forces Hibernate to load unnecessary `LAZY` associations.

### When Is It Needed?

When a nested value object is reused across contexts and its internal groups should stay decoupled from external operation group names.

## 37. Entity Associations, `LAZY` Loading, and Validation

Example:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@Valid
private Category category;
~~~

A `Product` pre-update validation should not silently trigger extra SQL just to validate `Category` unnecessarily. JPA/Bean Validation integration uses **traversability rules** to decide which attributes/associations can be traversed, accounting for loaded state of lazy attributes.

### Common Misconception

`@Valid` is not `JOIN FETCH`.

If `Category` is unloaded, do not assume JPA will fetch and validate the entire `Category` graph before every update. Loaded/unloaded rules, traversability, and provider integration must be understood and tested per mapping.

### Design Guidance

- Validate key scalar invariants of `Product` on `Product` itself.
- For loaded nested embeddables, use `@Valid` and groups.
- For entity associations with independent lifecycles, validate them in the service of the operation modifying the association if needed.
- Never use cascaded validation instead of FKs, referential integrity, or transaction locks.

## 38. Do Not Confuse JPA Cascade Remove with Pre-Remove Validation

Suppose:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.REMOVE)
private List<OrderLine> lines;
~~~

Removing `Order` causes JPA to cascade remove to `OrderLines` per mapping. Lifecycle events apply to each entity removed via JPA.

However:

- `CascadeType.REMOVE` does not determine pre-remove Bean Validation groups.
- Database `ON DELETE CASCADE` deletes child rows **in the database** without JPA instantiating or validating each child entity.
- JPQL bulk DELETE also skips the per-entity lifecycle processing of `em.remove(managedEntity)`.

### Conclusion

If an invariant must hold **across all deletion paths**, JPA pre-remove constraints alone are not enough. Database constraints, triggers, or restricting writers may be necessary.

## 39. Difference Between `@PreRemove` Callback and Pre-Remove Validation Groups

Two distinct concepts:

**JPA lifecycle callback:**

~~~java
@PreRemove
private void beforeRemove() {
    // Lifecycle method, not a Bean Validation group.
}
~~~

**Bean Validation group:**

~~~java
@AssertTrue(groups = OnRemove.class)
public boolean isDeletionAllowed() { ... }
~~~

configured via:

~~~text
jakarta.persistence.validation.group.pre-remove
    = com.example.shop.validation.OnRemove
~~~

### How Do They Differ?

| Topic | `@PreRemove` | Bean Validation Pre-Remove |
| --- | --- | --- |
| Mechanism | JPA entity lifecycle callback | JPA integration with Bean Validation |
| Code executed | Method defined on entity/listener | `ConstraintValidator` for configured groups |
| Violation reporting | Exception thrown by code | `ConstraintViolation` set |
| Triggering | Remove lifecycle callback | Controlled by validation mode + pre-remove groups |
| Flexibility | One method can run imperative logic | Declarative constraint rules |

Do not assume a universal fixed ordering between every callback and validation across all providers if logic depends on their interaction. Design constraints so they do not depend on a callback "secretly fixing state" just to pass.

## 40. Can `@PrePersist`/`@PreUpdate` Callbacks Mutate State?

A common use case:

~~~java
@PrePersist
void beforePersist() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
~~~

paired with constraint:

~~~java
@NotNull
private Instant createdAt;
~~~

The design issue is **timing**: callbacks, Bean Validation, and ID generation each have ordering rules. If a constraint passes only because a callback populates the value, verify the exact order against your spec/provider and test it.

### More Stable Alternative

If `createdAt` is a domain requirement:

- Assign it in the factory, domain constructor, or service before `persist`.
- Or use a timestamp generation/DB default mechanism with a clear contract tested alongside validation.

Do not spread the same initialization across multiple lifecycle hooks assuming "one of them will run first."

### Do Not Mutate Associations Inside Callbacks

Lifecycle callbacks carry portability limits; avoid calling `EntityManager`/query operations or arbitrarily mutating relationships in the same context. Performing mutations in domain/service methods before lifecycle operations keeps behavior transparent.

## 41. Bean Validation Exceptions Differ from Database Constraint Exceptions

When Bean Validation detects a violation:

~~~java
jakarta.validation.ConstraintViolationException
~~~

The exception carries:

~~~java
Set<ConstraintViolation<?>> violations =
    ex.getConstraintViolations();
~~~

When the database rejects SQL due to UNIQUE, FK, CHECK, or NOT NULL, the JPA provider throws a `PersistenceException` or wrapper, such as Hibernate's SQL constraint exception.

### Two Different Error Categories

| Kind | When Detected | Rule Source |
| --- | --- | --- |
| Bean Validation violation | When `Validator` runs in lifecycle/service | Java annotations / custom constraints |
| Database constraint violation | When DB executes INSERT/UPDATE/DELETE | SQL schema / constraints / triggers |

### Why Distinguish Them?

Similarly named exceptions in different libraries are not the same class:

- `jakarta.validation.ConstraintViolationException` is Bean Validation.
- `org.hibernate.exception.ConstraintViolationException` is Hibernate ORM's SQL infrastructure exception.

Never catch by the short class name and assume every error is an HTTP 400 validation failure.

### Transaction Boundary

Both error types may surface only at `flush()` or `commit()`. The service must roll back per transaction ownership; never catch and continue a rollback-only transaction.

## 42. Handling `ConstraintViolationException` Structurally

A service/helper snippet:

~~~java
try {
    em.flush();
} catch (jakarta.validation.ConstraintViolationException ex) {
    for (ConstraintViolation<?> violation :
            ex.getConstraintViolations()) {

        String property =
            violation.getPropertyPath().toString();

        String message =
            violation.getMessage();

        // Controlled internal logging; do not leak sensitive data.
        logValidationIssue(property, message);
    }

    throw ex;
}
~~~

`logValidationIssue` is an illustrative helper, not a built-in API.

### Do Not Always Return Raw Messages to Clients

A custom `ConstraintValidator` message might contain internal IDs or domain details. APIs must map violations to field errors fitting the request contract, stripping sensitive data and avoiding exposing unauthorized entity graph paths.

### Do Not Commit After an Exception

In a JPA transaction, a lifecycle validation exception can mark the transaction rollback-only. Let the framework or transaction owner roll back and handle the error at the proper layer.

## 43. `RESOURCE_LOCAL` Example: Creating an Item

~~~java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public class CatalogItemWriter {

    private final EntityManagerFactory emf;

    public CatalogItemWriter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Long create(CatalogItem item) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            em.persist(item);
            em.flush();

            tx.commit();
            return item.getId();

        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackError) {
                    ex.addSuppressed(rollbackError);
                }
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

In this example, `EntityManagerFactory` is created from a persistence unit configured with:

~~~text
pre-persist = Default + OnCreate
pre-update  = Default + OnUpdate
pre-remove  = OnRemove
~~~

### When Does Validation Run?

It can run during a persistence lifecycle/flush step; never assume the exception must be thrown right on `em.persist(item)`. Calling `em.flush()` surfaces many errors prior to `tx.commit()`, yet **does not turn flush into commit**.

### What If Flush Succeeds Yet Commit Fails?

The operation is still unconfirmed. Handle the commit error, roll back if the transaction remains active, and never return success to the client.

## 44. `RESOURCE_LOCAL` Example: Updating an Item

~~~java
public void changePrice(
        long itemId,
        long tenantId,
        BigDecimal newPrice) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        CatalogItem item =
            em.find(CatalogItem.class, itemId);

        if (item == null
                || !Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new ItemNotFoundException(itemId);
        }

        item.changePrice(newPrice);

        // Dirty checking / JPA pre-update validation
        // when the provider performs the update.
        em.flush();
        tx.commit();

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

### Does a Managed Entity Need `merge`?

No. `em.find()` returns a managed entity; mutating `price` via a domain method and flushing/committing triggers JPA dirty checking.

### Which Groups Run?

With the configured settings, pre-update validation selects **`Default + OnUpdate`**. Even if `OnUpdate` has no dedicated constraints yet, `Default` protects `name`, `sku`, `price`, and `status`.

### Concurrent Updates

If the entity has `@Version`, JPA detects optimistic conflicts when another transaction committed a newer version. Passing Bean Validation **does not mean the version is still current**; both mechanisms work together.

## 45. `RESOURCE_LOCAL` Example: Removing an Item

~~~java
public void deleteItem(long tenantId, long itemId) {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        CatalogItem item =
            em.find(CatalogItem.class, itemId);

        if (item == null
                || !Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new ItemNotFoundException(itemId);
        }

        em.remove(item);
        em.flush();
        tx.commit();

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

When JPA validation integration is active and `pre-remove` is set to `OnRemove`, `isDeletionAllowed()` is evaluated during the remove lifecycle.

### Never Assume "No Validation Violations = DELETE Guaranteed to Succeed"

The database may still reject the delete because:

- Foreign keys reference `CatalogItem`.
- Another transaction modified data per isolation/locking rules.
- A trigger or check constraint rejects deletion.
- The connection or transaction fails.

Handle all related exceptions at the transaction boundary.

## 46. Spring `@Transactional`: Wrapping the Entire Unit of Work in a Service

Spring example:

~~~java
package com.example.shop;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;
import java.util.Objects;

@Service
public class CatalogService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public Long create(CatalogItem item) {
        em.persist(item);
        em.flush();
        return item.getId();
    }

    @Transactional
    public void updatePrice(
            long tenantId,
            long itemId,
            BigDecimal nextPrice) {

        CatalogItem item =
            em.find(CatalogItem.class, itemId);

        if (item == null
                || !Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new ItemNotFoundException(itemId);
        }

        item.changePrice(nextPrice);
    }

    @Transactional
    public void delete(
            long tenantId,
            long itemId) {

        CatalogItem item =
            em.find(CatalogItem.class, itemId);

        if (item == null
                || !Objects.equals(
                    item.getTenantId(), tenantId)) {
            throw new ItemNotFoundException(itemId);
        }

        em.remove(item);
    }
}
~~~

With a Spring transaction-managed `EntityManager`, **never call `em.getTransaction().begin()`/`commit()` directly**; the Spring transaction manager owns the lifecycle.

### When Does the Caller Know It Committed?

If the method runs in a transaction started by the Spring proxy, the interceptor commits after the method body returns and before the caller receives normal control. If the method joins an outer transaction, commit belongs to the outer boundary; returning from the inner method does not mean data committed.

### Note on `readOnly` Transactions

A service executing persist, update, or remove requires a writable transaction. `@Transactional(readOnly=true)` is not an optimization to use on operations that mutate the database.

## 47. Difference Between `@Valid`, `@Validated`, and JPA Group Properties in Spring

In a Spring MVC + Spring Data JPA stack:

~~~text
Controller:
   @Valid / @Validated
         |
         v
   Validate request DTO
         |
         v
Service:
   @Transactional
         |
         v
   Load managed entity / apply domain methods
         |
         v
JPA provider:
   pre-persist / pre-update / pre-remove validation groups
         |
         v
Database:
   NOT NULL / CHECK / UNIQUE / FK / locking
~~~

### Do Not Misconfigure Layers

Placing:

~~~java
@Validated(OnUpdate.class)
public class CatalogController { ... }
~~~

does not mean every entity UPDATE in the persistence unit automatically checks `OnUpdate`.

Conversely, configuring:

~~~text
jakarta.persistence.validation.group.pre-update=...
~~~

does not mean Spring MVC validates only `OnUpdate` on every request DTO.

**Each layer must maintain its own validation-group contract.**

## 48. Lifecycle Validation Is Not Authorization

Suppose `CatalogItem` has:

~~~text
id=10
tenantId=300
status=DRAFT
~~~

All `Default` and `OnRemove` constraints pass, yet a user in tenant 400 **is not allowed to delete that item**.

### Rules

- Check tenant/ACL when looking up the resource and before mutating it.
- Validation groups carry neither user identity nor per-request permissions.
- Do not place permission checks inside `@AssertTrue` reading a thread-local current user.
- In multi-tenant setups, DB row-level security can provide an extra layer if applicable.

### Why Not Turn Security into a Bean Validation Group?

Constraints should be pure checks on state. Access control depends on actor, roles, organization, resource policies, and request context—fitting the application service/security layer instead.

## 49. Validation and Optimistic Locking

Example:

~~~text
CatalogItem#10 version=7, price=100000

TX_A: reads version=7, sets price=110000.
TX_B: reads version=7, sets price=120000.
~~~

Both states satisfy:

~~~java
@DecimalMin("0.00")
private BigDecimal price;
~~~

Yet both cannot blindly overwrite each other if business rules forbid lost updates.

`@Version` solves **stale state version** races on managed entity writes:

~~~sql
UPDATE catalog_items
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

**Validation groups do not replace optimistic locking.**

### Pre-Remove and Concurrent Updates

An item may be `DRAFT` when read by the service, yet published by another transaction before `DELETE`. `OnRemove` on local state would pass on the stale snapshot. Protecting deletion rules under contention requires version checks, locking, conditional DELETEs, or appropriate isolation.

### Design Approach

- Validate local state.
- Check `expectedVersion` when users delete from a UI holding a prior snapshot.
- Use optimistic versioning or pessimistic locks per use case.
- Enforce DB FKs and constraints.
- Handle conflicts at the commit boundary.

## 50. Validation and Pessimistic Locking

When deletion requires "delete only if unused":

~~~java
CatalogItem item = em.find(
    CatalogItem.class,
    itemId,
    LockModeType.PESSIMISTIC_WRITE);
~~~

The lock coordinates concurrent writers on the **`CatalogItem` row**. Yet another transaction inserting an `OrderLine` referencing the item may involve locks/constraints on other tables.

### Do Not Assume Locking One Row Protects Everything

If an invariant spans multiple rows or query predicates, locking one `CatalogItem` does not automatically lock every `OrderLine` or `Invoice` in the DBMS.

### Separation of Responsibilities

| Mechanism | What It Protects |
| --- | --- |
| Bean Validation `OnRemove` | Local state checked per group |
| `PESSIMISTIC_WRITE` | Coordinates concurrent transactions on DB-locked rows |
| `@Version` | Detects stale versions on protocol-compliant write paths |
| FK/UNIQUE/CHECK | Final data integrity constraints in the DB |

Do not treat three validation groups as a complete solution to concurrency problems.

## 51. Bulk JPQL UPDATE Does Not Run Per-Entity Validation

Example:

~~~java
int count = em.createQuery(
        "UPDATE CatalogItem i " +
        "SET i.price = :p " +
        "WHERE i.tenantId = :tenant")
    .setParameter("p", new BigDecimal("-10.00"))
    .setParameter("tenant", tenantId)
    .executeUpdate();
~~~

JPQL bulk updates generate SQL directly **without loading each managed `CatalogItem`**, so JPA does not apply per-entity pre-update lifecycle validation to each affected row.

Without:

~~~sql
CHECK (price >= 0)
~~~

in the database, negative values can be written via bulk UPDATE despite `@DecimalMin("0.00")` on the entity.

### Protection Strategy

- Validate bulk operation parameters in the service.
- Enforce DB constraints.
- Manually check/increment `@Version` if optimistic concurrency is required.
- Synchronize or evict persistence contexts and caches around bulk operations.

**An annotation on an entity does not guard SQL writers that bypass the entity lifecycle.**

## 52. Bulk JPQL DELETE Also Bypasses Per-Entity Pre-Remove Validation

Example:

~~~java
int deleted = em.createQuery(
        "DELETE FROM CatalogItem i " +
        "WHERE i.status = :status")
    .setParameter(
        "status", ItemStatus.ARCHIVED)
    .executeUpdate();
~~~

Do not expect:

~~~text
JPA loads every ARCHIVED CatalogItem.
JPA validates OnRemove on each item.
JPA calls @PreRemove on each item.
JPA then DELETES each row.
~~~

This is a bulk operation, not a loop of `em.remove(managedItem)`.

### If Deletion Rules Must Apply to Every Delete Path

Enforce SQL predicates, FKs/constraints, triggers, or dedicated deletion workflows; never let a bulk DELETE silently bypass lifecycle rules.

### Native SQL and Stored Procedures

Similarly, native DELETEs and stored procedures operate outside the managed entity lifecycle and do not trigger per-entity JPA Bean Validation.

## 53. Legacy Data and Update Groups

Suppose legacy data contains:

~~~text
CatalogItem#15:
  sku = ""
  name = "Legacy Item"
  price = 100000
~~~

The system later adds:

~~~java
@NotBlank
private String sku;
~~~

With pre-update including `Default`, a transaction modifying only `Item#15`'s price will fail because `sku` is invalid.

### Is This a Bug?

Not really. Validation is protecting the entity's final invariants. Yet migration plans must account for pre-existing data before adding constraints.

### Options

1. **Data migration:** clean legacy SKUs before enabling the constraint.
2. **Staged rollout:** backfill/classify records and apply constraints in phases.
3. **Domain-specific exceptions:** relax a rule temporarily only with clear justification and expiration, without emptying `Default`.
4. **DB constraint strategy:** once clean, add matching NOT NULL/UNIQUE/CHECK constraints.

### Never Disable All Pre-Update Validation to Work Around One Broken Row

Doing so opens the door for other writes to store invalid data. Fix the data and rollout instead of hiding errors by dropping `Default`.

## 54. Common Configuration Errors

| Symptom | Possible Cause |
| --- | --- |
| `OnCreate` does not run | Wrong property key or misspelled group class name |
| `Default` constraints skipped on create | `pre-persist` set to `OnCreate` alone, omitting `Default` |
| `OnRemove` does not run | `pre-remove` group property not configured |
| `@Valid` DTO test passes yet `em.persist` fails | DTO and entity lifecycle validation are separate layers |
| `ValidationMode.NONE` yet `Validator` still reports errors | `NONE` disables only automatic JPA integration |
| `AUTO` without a validation provider | Missing runtime implementation or integration |
| No error immediately at `persist` | Validation/SQL deferred until flush/commit |
| `OnUpdate` absent when only calling `find` | No update lifecycle event occurred |
| `OnUpdate` fails an unmodified field | Validator checks whole entity state, not only dirty fields |
| Removing a legacy row fails `Default` | `pre-remove` unnecessarily configured with `Default` |
| Bulk JPQL UPDATE writes bad data | Bypasses per-entity lifecycle validation |
| SQL FK blocks DELETE despite `OnRemove` passing | DB constraint differs from local state constraint |
| Violation wrapped in `RollbackException` | Exception raised at commit boundary |
| Spring `catch` inside service misses error | Commit runs in transaction interceptor outside method body |
| `@Validated` group on controller does not affect JPA | Request validation is separate from lifecycle validation |
| Misconfigured `GroupSequence` | Invalid sequence or circular dependency |
| Cascade `@Valid` misses child | Missing `@Valid`, group conversion, or lazy traversability |
| Validation slows down due to DB queries | Custom `ConstraintValidator` performs I/O |
| Cross-tenant delete still passes validation | Validation is not authorization |
| Entity with `@Version` still hits optimistic conflicts | Valid constraints do not prevent concurrent writes |

## 55. Implementation Strategy in a Real Project

For a JPA module with create/update/remove, follow this process:

1. List the entity's business invariants.
2. Put **always-true** invariants in `Default`.
3. List rules that genuinely differ across create/update/remove.
4. Define minimal, clear marker interfaces.
5. Attach groups to constraints and choose validation messages.
6. Configure persistence unit `pre-persist`/`pre-update`/`pre-remove` properties.
7. Verify `ValidationMode` and the Bean Validation provider.
8. Validate DTOs at the API boundary per request contract.
9. Validate managed entities at the lifecycle boundary.
10. Enforce DB constraints for critical data invariants.
11. Enforce tenant/ACL checks in services and queries.
12. For remove, protect FKs, associations, and concurrency separately.
13. Handle `ConstraintViolationException` and DB errors at the transaction boundary.
14. Integration-test create/update/remove with a real `EntityManager`.
15. Test that bulk/native operations do not accidentally bypass invariants.
16. Monitor production validation failures by constraint and operation type.

### "Fewer, Right Groups" Rule

If create and update differ only in a couple of DTO fields, do not invent dozens of entity groups. `Default` plus one or two focused groups often suffices.

Groups should reflect **lifecycle state rules**; authorization, request workflows, and database concurrency require their own dedicated tools.

## 56. Integration Testing Real JPA Lifecycle Validation

A unit test:

~~~java
validator.validate(item, OnRemove.class);
~~~

proves the constraint works when `Validator` is invoked, **not that JPA's `pre-remove` is configured correctly**.

Integration tests require:

~~~text
EntityManagerFactory with real validation provider and properties
                 |
                 v
Separate transaction
                 |
                 v
persist/update/remove managed entity
                 |
                 v
flush/commit or catch validation exception
                 |
                 v
rollback and re-read DB via fresh context
~~~

### Avoid Testing Only with Mocked `EntityManager`

Mocking `em.persist()` never executes provider lifecycle validation, so tests pass even with broken XML properties.

### Verify Exceptions at the Boundary

In Spring, commit may occur outside the service method; invoke via the proxy or an appropriate transaction template to observe real failures.

## 57. Testing Pre-Persist with `Default + OnCreate`

Valid fixture:

~~~java
CatalogItem valid = new CatalogItem(
    tenantId,
    "BOOK-JPA",
    "Java Persistence",
    new BigDecimal("150000.00")
);
~~~

Expected:

~~~text
Default:
  SKU, name, price, status all valid.
OnCreate:
  status == DRAFT.
=> Persist/flush/commit succeeds.
~~~

Invalid fixture:

~~~java
CatalogItem invalid = new CatalogItem(
    tenantId,
    "",
    "Java Persistence",
    new BigDecimal("150000.00")
);
~~~

Expected:

~~~text
Default:
  @NotBlank sku violated.
=> pre-persist validation fails when lifecycle check runs.
~~~

### Testing `OnCreate` Independently

Create an entity in `PUBLISHED` status prior to persist via a test fixture or controlled package-private helper:

~~~text
Default constraints all valid.
OnCreate: isNewItemInDraft() == false.
=> expect validation failure.
~~~

Avoid arbitrary reflection in production; test fixtures can expose package-private helpers to construct test states cleanly.

## 58. Testing Pre-Update with `Default + OnUpdate`

Procedure:

1. Persist a valid `CatalogItem` and commit.
2. Close the fixture `EntityManager`.
3. Open a fresh `EntityManager`/transaction.
4. Find the managed item.
5. Change `name` to violate `OnUpdate`, or set negative `price` to violate `Default`.
6. Flush/commit and verify the matching violation.
7. Roll back and verify in a fresh context that the DB retains the old state.

### Why Force a Real Update?

Simply finding an entity and committing unchanged state may trigger neither SQL UPDATE nor pre-update validation. Tests must ensure **real dirty state** and the corresponding query/flush path.

### Do Not Pass Detached Entities in Tests Without Accounting for Merge Semantics

Constructing a new object with an ID and calling `merge` invokes provider load/copy semantics; for clean pre-update tests, **finding a managed entity and mutating via domain methods** is clearer.

## 59. Testing Pre-Remove With and Without Group Configuration

Distinguish two configurations:

### A. With `pre-remove = OnRemove`

Fixture: `Item` in `PUBLISHED` status (valid under `Default`).

~~~text
em.remove(item)
flush/commit
=> OnRemove validation violated,
   transaction does not succeed.
~~~

### B. Without Pre-Remove Groups Configured

Under default lifecycle integration, `OnRemove` is not selected automatically merely because the constraint exists. Unless DB FKs or triggers block it, remove proceeds to `DELETE`.

**Never use Scenario B against production data.** Test against an isolated persistence unit and test database fixture with rollback or isolated test transactions.

### Why Test Both?

To prove the rule genuinely comes from **lifecycle group configuration**, rather than a custom exception in a domain method or a database FK constraint.

## 60. Testing That the `Default` Group Was Not Lost

A dangerous misconfiguration:

~~~xml
<property
    name="jakarta.persistence.validation.group.pre-update"
    value="com.example.shop.validation.OnUpdate"/>
~~~

If the entity has:

~~~java
@NotNull
private BigDecimal price;
~~~

then `Default` is not included in pre-update under that configuration.

### Simple Verification Test

1. Persist a valid `Item`.
2. Load the managed item.
3. Set `price=null` while dirtying the entity.
4. Flush.
5. If pre-update specifies only `OnUpdate` and `price` has no `OnUpdate` constraint, Bean Validation **will not** report `@NotNull`, though DB `NOT NULL` may fail afterward.

### Fix

~~~xml
<property
    name="jakarta.persistence.validation.group.pre-update"
    value="jakarta.validation.groups.Default,com.example.shop.validation.OnUpdate"/>
~~~

Then test both Bean Validation and database behavior to confirm the policy is enforced.

## 61. Testing a Group Sequence

Suppose:

~~~java
@GroupSequence({
    Default.class,
    OnCreate.class
})
public interface CreateChecksInOrder {
}
~~~

Tests:

- Item violating both `Default` and `OnCreate`: constraints in the later sequence group are not evaluated once the earlier group has violations.
- Item passing `Default` yet violating `OnCreate`: receives the `OnCreate` violation.
- Item passing both: zero violations.

### Do Not Rely on `Set` Iteration Order

`Validator.validate()` returns a `Set<ConstraintViolation>`; do not rely on iteration order to prove a group sequence works. Check **which violations were produced** or use isolated pure test-only validators with a recorder.

### Do Not Use I/O in a Validator Just to Trace Sequence Execution

Putting external side effects inside a test validator makes tests brittle; use a pure, isolated test-only constraint validator and recorder if proving sequence short-circuiting.

## 62. Testing `@Valid` Cascade and `@ConvertGroup`

Suppose `Supplier` contains `Address`:

~~~java
@Embedded
@Valid
@ConvertGroup(
    from = OnCreate.class,
    to = AddressChecks.class)
private Address address;
~~~

Test:

1. `Supplier` satisfies its root `OnCreate` constraints.
2. `Address.city` is blank, constrained under `AddressChecks`.
3. Validate `Supplier` with `OnCreate`.
4. Assert a violation at property path `address.city` when converter and cascade apply.

### Why No DB Is Needed in the First Test?

Group conversion is a Bean Validation feature; a unit test with a real `Validator` verifies the mapping. Then a JPA integration test verifies lifecycle groups invoke it during persistence.

## 63. Testing That Bulk Operations Do Not Trigger Per-Entity Validation

With a persistence unit configured with pre-update groups:

~~~java
em.createQuery(
    "UPDATE CatalogItem i SET i.price = :bad " +
    "WHERE i.id = :id")
  .setParameter("bad", new BigDecimal("-10.00"))
  .setParameter("id", itemId)
  .executeUpdate();
~~~

If the database has `CHECK(price >= 0)`, the DB rejects the SQL. That is a **DB constraint**, not per-entity Bean Validation.

### Tests Must Classify the Cause

- Was a DB SQL/JDBC exception thrown?
- Or a Bean Validation `ConstraintViolationException`?
- Does a managed entity already in context hold stale state after the bulk update?

Never catch `RuntimeException` indiscriminately and claim "pre-update validation protected the bulk update."

## 64. Testing Concurrency Before Remove

Use case:

> Delete `CatalogItem` if still `DRAFT` and no `OrderLine` exists.

Two transactions:

~~~text
TX_A                             TX_B
-------------------------------  ---------------------------------
Find DRAFT Item.
OnRemove validation passes.
                                 INSERT referencing OrderLine.
                                 COMMIT.
DELETE Item.
COMMIT?
~~~

If an FK protects the reference, the database rejects the DELETE or coordinates locks appropriately. Without an FK or proper locking/isolation—relying solely on Java validation—the application can corrupt state.

### Takeaway

Group validation validates **an object's state at one point in time**; it does not protect invariants spanning concurrently written rows. Database constraints and transaction semantics must be part of the design.

## 65. Common Anti-Patterns

| Anti-Pattern | Why It Is Wrong | Alternative |
| --- | --- | --- |
| Creating `OnRemove` interface and assuming remove validates automatically | Default pre-remove selects no groups | Configure `pre-remove` explicitly |
| Setting `pre-persist` to `OnCreate` only, dropping `Default` | Shared constraints stop running | Include `Default` or use explicit inheritance/sequence |
| Using `OnUpdate` to validate only changed fields | Groups validate full entity state, not dirty deltas | DTO/command validation and domain methods |
| Putting `@Null` on generated IDs to enforce create | ID generation timing differs by provider | Validate on request DTO |
| Deleting when `OnRemove` passes without checking FKs | `OrderLines` may still reference item | Service guard + DB FK/constraints |
| `ConstraintValidator` querying repository per row | N+1 queries and races | Service queries/transactions + DB invariants |
| Using `@Valid` instead of `CascadeType.PERSIST` | Two distinct mechanisms | Configure persistence cascades separately |
| Using `CascadeType.REMOVE` assuming child validators always run | DB cascades/bulk deletes bypass entity lifecycle | Explicit testing and DB constraints |
| Setting `ValidationMode.NONE` to disable all validation | Disables only automatic JPA integration | Control explicit `Validator` calls separately |
| Omitting Bean Validation provider | `AUTO` may silently skip validation | Add dependencies and boot tests |
| Catching errors only around `persist()` | Errors may surface at flush or commit | Handle at transaction boundary |
| Catching violations and continuing to commit | Transaction is rollback-only | Roll back per transaction ownership |
| Assuming bulk JPQL updates run entity constraints | No per-entity lifecycle | Validate inputs + DB constraints |
| Binding HTTP JSON directly to entities | Over-posting / tenant / ID tampering | DTOs + authorization + managed mutations |
| Using validation groups for authorization | No actor/security context | Security/service layer |
| Mutating associations or SQL inside `OnRemove` | Lifecycle/re-entrancy/race hazards | Handle in service before remove |
| Putting `Default` in class-level `GroupSequence` redefinition | Violates sequence specification rules | Follow proper sequence semantics |
| Creating dozens of groups per endpoint | Hard to understand and tightly coupled | Few groups aligned with lifecycle state |
| Testing only `Validator.validate()` | Leaves JPA `pre-*` properties untested | Integration tests with real `EntityManager`/transactions |
| Testing only H2/mocks when DB FKs/locking differ | Diverges from production semantics | Test on production-equivalent DBMS |

## 66. Decision Flow for Selecting Groups

~~~text
What rule needs to be checked?
           |
           v
Does the rule always hold for a persistent entity?
          /  \
        Yes   No
         |     |
         v     v
      Default  Which phase does it apply to?
                /      |        \
             Create  Update    Delete
               |       |         |
               v       v         v
           OnCreate OnUpdate  OnRemove
               \       |         /
                \      |        /
                 v     v       v
         Configure matching JPA pre-* group
                        |
                        v
            Does rule need only local state?
                     /       \
                   Yes        No
                    |          |
                    v          v
             Bean Validation  Service/transaction/
             constraint       DB constraint/locking
                    \          /
                     v        v
             Integration test on provider/DB
~~~

### Questions to Ask Before Choosing `OnRemove`

- Is deletion hard delete or soft delete?
- Do `DRAFT`, `PUBLISHED`, and `ARCHIVED` have different deletion permissions?
- Do FKs, `OrderLines`, `Payments`, or `History` reference it?
- Should users send `expectedVersion` to avoid deleting modified state?
- Which delete paths bypass the JPA lifecycle, such as bulk SQL?
- Are audit logs, outbox events, or retention policies required on deletion?

If answers span multiple entities or external systems, **a validation group is only a small piece of the workflow**.

## 67. Practice Exercises

### Exercise 1 — Default Group

A field has `@NotBlank` with no `groups` specified. Which group does it belong to?

**Hint:** `jakarta.validation.groups.Default`.

### Exercise 2 — Marker Interface

How is `OnCreate` declared?

**Hint:** `public interface OnCreate {}`.

### Exercise 3 — `OnCreate` Group

If you call only `validator.validate(item, OnCreate.class)`, is `@NotNull` in `Default` guaranteed to run?

**Hint:** No; include `Default` or configure group inheritance/sequence.

### Exercise 4 — `pre-persist` Property

Write the exact property key to configure the pre-persist group.

**Hint:** `jakarta.persistence.validation.group.pre-persist`.

### Exercise 5 — `pre-update` Property

Write the exact property key to configure the pre-update group.

**Hint:** `jakarta.persistence.validation.group.pre-update`.

### Exercise 6 — `pre-remove` Property

Write the exact property key to configure the pre-remove group.

**Hint:** `jakarta.persistence.validation.group.pre-remove`.

### Exercise 7 — Default Pre-Remove

No pre-remove group is configured. Will JPA automatically validate `OnRemove`?

**Hint:** No; by default pre-remove selects no groups.

### Exercise 8 — `Default + OnCreate`

You want to check both shared constraints and creation checks. What should the XML value contain?

**Hint:** `jakarta.validation.groups.Default,com.example.shop.validation.OnCreate`.

### Exercise 9 — `Validator` Java API

Select multiple groups:

~~~java
validator.validate(item, ???);
~~~

**Hint:** `Default.class, OnCreate.class`.

### Exercise 10 — Bean Validation vs. Database

Can `@NotBlank` on SKU replace `UNIQUE (tenant_id, sku)`?

**Hint:** No; `@NotBlank` checks non-whitespace presence, while `UNIQUE` protects duplicate keys in the DB.

### Exercise 11 — `@AssertTrue` on Remove

`isDeletionAllowed()` returns `false` when Item is `PUBLISHED`. Which group fits?

**Hint:** `@AssertTrue(groups=OnRemove.class)`, plus configuring the `pre-remove` property.

### Exercise 12 — Update Checks Whole State

A service updates only `price`, yet `name` violates `Default` `@NotBlank`. Can pre-update fail?

**Hint:** Yes; entity state is validated as a whole, not only the dirty `price` field.

### Exercise 13 — Checking Only a Request Field

You want to validate a PATCH `price` before loading the entity. Which Bean Validation APIs help?

**Hint:** DTO validation, `validateValue`, or `validateProperty` depending on design.

### Exercise 14 — `ValidationMode.NONE`

If `ValidationMode.NONE` is set, are explicit `validator.validate(item)` calls disabled?

**Hint:** No.

### Exercise 15 — `ValidationMode.CALLBACK`

If `CALLBACK` is requested without a compatible Bean Validation implementation, what happens?

**Hint:** Bootstrap/integration can fail rather than silently skipping validation.

### Exercise 16 — `GroupSequence`

To validate `Default` before `OnCreate`, which annotation do you use?

**Hint:** `@GroupSequence({Default.class, OnCreate.class})` on a **sequence interface**.

### Exercise 17 — Group Sequence Short-Circuiting

If the first group in a sequence fails, are later groups still required to run?

**Hint:** No; subsequent groups are skipped per sequence behavior.

### Exercise 18 — Class-Level `Default` Sequence

Can you place `@GroupSequence({Default.class, OnCreate.class})` directly on the entity class to redefine `Default`?

**Hint:** Not valid for class-level redefinition; the sequence must include the entity class itself.

### Exercise 19 — `@Valid`

Is `@Valid` on `Address` equivalent to `CascadeType.PERSIST`?

**Hint:** No; one cascades validation, the other cascades JPA persistence.

### Exercise 20 — `@ConvertGroup`

`Supplier` is validated with `OnCreate`, while `Address` uses `AddressChecks`. Which annotation converts the group on cascade?

**Hint:** `@ConvertGroup(from=OnCreate.class,to=AddressChecks.class)` on the `@Valid` property.

### Exercise 21 — `LAZY` Association

Should you assume every `@Valid` `LAZY` association is loaded to validate the full entity graph?

**Hint:** No; understand traversability/provider behavior rather than using `@Valid` as a fetch plan.

### Exercise 22 — `@PreRemove` vs. `OnRemove`

Are `@PreRemove` and `@AssertTrue(groups=OnRemove.class)` the same mechanism?

**Hint:** No; JPA lifecycle callbacks differ from Bean Validation group selection.

### Exercise 23 — Remove and FK

`OnRemove` passes, yet `OrderLine` still references `Item`. Can the database still reject `DELETE`?

**Hint:** Yes; FKs are independent of local validation.

### Exercise 24 — Querying DB in a Validator

Why does calling `existsByItemId()` from an `OnRemove` `ConstraintValidator` not guarantee the invariant under concurrency?

**Hint:** Race between check and DELETE/INSERT; use DB constraints and transaction locking.

### Exercise 25 — Transaction Phase

`em.persist(item)` throws no exception. Is JPA guaranteed to have validated and committed?

**Hint:** Not yet; validation and SQL can wait until flush/commit.

### Exercise 26 — Pre-Update Not Triggered

Find an entity and commit without changing persistent state. Is pre-update validation guaranteed to run?

**Hint:** No; no update lifecycle event occurred.

### Exercise 27 — Bulk Update

A JPQL bulk UPDATE sets `price=-10`. Does entity `@DecimalMin` block each row automatically?

**Hint:** No; bulk operations bypass per-entity validation; use a DB `CHECK`.

### Exercise 28 — Bulk Delete

Does a JPQL bulk DELETE of `ARCHIVED` items invoke `OnRemove` per row?

**Hint:** Not like `em.remove(managedEntity)`.

### Exercise 29 — Spring `@Validated`

Does `@Validated(OnCreate.class)` on a controller configure JPA pre-persist groups?

**Hint:** No; request validation is separate from lifecycle validation.

### Exercise 30 — Validation Exceptions

What is the difference between `jakarta.validation.ConstraintViolationException` and a SQL FK/UNIQUE constraint error?

**Hint:** One is Bean Validation; the other is database constraint enforcement.

### Exercise 31 — Rollback

A pre-update validation exception occurs at commit. Should you catch it inside a setter and treat the update as saved?

**Hint:** No; the commit boundary requires rollback and error propagation.

### Exercise 32 — Legacy Data

An old row has an empty SKU; updating `price` fails `Default` pre-update. Should you disable all entity validation?

**Hint:** No; use a migration, rollout, and invariant strategy.

### Exercise 33 — Generated ID

Why shouldn't `@Null(groups=OnCreate.class)` on a generated entity ID be your sole defense against clients supplying IDs?

**Hint:** ID generation timing varies; use a DTO/contract to prevent over-posting.

### Exercise 34 — Concurrency

Two transactions both update `price` to valid values based on an old version. Does Bean Validation detect the lost update?

**Hint:** No; use `@Version`/locking.

### Exercise 35 — Cross-Tenant Delete

An item belongs to tenant B; all `OnRemove` constraints pass. May a tenant A user delete it?

**Hint:** No; authorization and tenant checks are independent.

### Exercise 36 — Custom Constraint

To check complex local state before remove, which annotation APIs can you use?

**Hint:** `@Constraint(validatedBy=...)` and `ConstraintValidator<Annotation, Entity>`.

### Exercise 37 — Testing Pre-Remove

A unit test `validator.validate(item, OnRemove.class)` passes. Does that prove `EntityManager.remove` will run `OnRemove`?

**Hint:** Not yet; integration-test with the real validation group property.

### Exercise 38 — Testing Update

Why is finding an entity and committing without changes insufficient to prove `OnUpdate` triggers?

**Hint:** No SQL UPDATE or update lifecycle event may occur.

### Exercise 39 — Testing Affected Rows

A native SQL DELETE violates an FK. Why not call that "testing the `OnRemove` constraint"?

**Hint:** Native SQL and FKs operate at the database layer, not JPA per-entity callbacks.

### Exercise 40 — Minimalist Design

An entity has only shared invariants and no special create/update rules. Must you create `OnCreate` and `OnUpdate`?

**Hint:** No; the `Default` group handles both under default configuration.

## 68. Quick Reference Table

| Item to Remember | Rule |
| --- | --- |
| What are validation groups for? | Selecting Bean Validation constraint subsets by use case/phase |
| Default group | `jakarta.validation.groups.Default` |
| Constraint without `groups` | Belongs to `Default` |
| `Validator` Java API | `validator.validate(entity, Group.class)` |
| `pre-persist` property | `jakarta.persistence.validation.group.pre-persist` |
| `pre-update` property | `jakarta.persistence.validation.group.pre-update` |
| `pre-remove` property | `jakarta.persistence.validation.group.pre-remove` |
| Default `pre-persist` | `Default` |
| Default `pre-update` | `Default` |
| Default `pre-remove` | No groups selected |
| Create item checking shared invariants | `Default + OnCreate` |
| Update item checking shared invariants | `Default + OnUpdate` |
| Conditional item deletion | `OnRemove` + service/DB protection |
| New group declaration | Marker interface with no magic |
| Multiple groups in JPA property | Comma-separated fully qualified class names |
| Bean Validation modes | `AUTO`, `CALLBACK`, `NONE` |
| Does `NONE` disable manual `Validator`? | No |
| Validate a single field? | `validateProperty` / `validateValue` |
| Group sequence | Order across groups; later groups may be skipped |
| `@Valid` | Cascades Bean Validation |
| `@ConvertGroup` | Converts groups on cascaded associations |
| JPA cascade `PERSIST`/`REMOVE` | Distinct from `@Valid` |
| Does `PreUpdate` check only dirty fields? | No, checks entity state for the group |
| Does a `pre-remove` constraint run automatically? | Not unless configured |
| Is `@PreRemove` the same as `OnRemove` group? | No |
| Does validation replace FK/UNIQUE/CHECK? | No |
| Does validation replace `@Version`? | No |
| Do bulk JPQL UPDATE/DELETE run per-entity validation? | No |
| Bean Validation error | `jakarta.validation.ConstraintViolationException` |
| DB constraint error | Different SQL/provider exception |
| When do errors surface? | Potentially at flush/commit |
| Proper testing | Real `EntityManagerFactory` + transactions + persistence config |
| Request DTO groups | Keep separate from entity lifecycle groups |
| Access control rules | Service/security layer, not groups |

## Conclusion

**Designing validation groups before persist, update, and remove** lets a JPA entity enforce phase-appropriate constraints instead of applying every check indiscriminately. In Jakarta Bean Validation, groups like `OnCreate`, `OnUpdate`, and `OnRemove` are simple marker interfaces; constraints are assigned via `groups`, and JPA integrates them through the three standard properties `jakarta.persistence.validation.group.pre-persist`, `pre-update`, and `pre-remove`.

The key configuration rule is that **pre-persist and pre-update validate `Default` by default, whereas pre-remove selects no groups by default**. When introducing custom groups, preserve shared invariants by including `Default` or designing an appropriate group hierarchy/sequence—never replace `Default` with `OnCreate`/`OnUpdate` and accidentally drop `@NotNull`, `@NotBlank`, or `@DecimalMin`. For remove, enable `OnRemove` deliberately when lifecycle checks are desired.

However, **Bean Validation inspects object state, not the broader concurrent database world**. It does not replace DB `UNIQUE`/`CHECK`/`FK` constraints, transaction isolation, optimistic/pessimistic locking, tenant authorization, or multi-entity domain rules. Paths such as bulk JPQL, native SQL, and stored procedures bypass per-entity lifecycle validation, keeping database constraints indispensable.

A durable design **keeps shared invariants in `Default`, adds only truly meaningful groups, validates DTOs at the API boundary, validates entities in the JPA lifecycle, protects consistency with database constraints and transactions, and verifies behavior with real integration tests**. This layered separation produces clearer errors, prevents blocking legitimate deletions, and keeps business rules consistent across all write paths.
