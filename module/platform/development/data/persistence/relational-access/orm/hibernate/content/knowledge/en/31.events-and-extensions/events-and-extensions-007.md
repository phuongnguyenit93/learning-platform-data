# Jakarta Validation Rules When Entities Are Persisted or Updated

In a Hibernate application, an entity does not merely need to map properly to tables and columns. Before being saved or updated, data must also satisfy **the validity rules of the business model**: names must not be blank, quantities must be positive, emails must be well-formed, end dates must not precede start dates, or a confirmed order must have a shipping address.

Jakarta Bean Validation provides a declarative mechanism for expressing those rules directly on Java objects using constraint annotations such as `@NotNull`, `@NotBlank`, `@Size`, `@Positive`, `@Email`, and `@Valid`. Hibernate Validator is a common implementation of this standard. When integrated with Jakarta Persistence, Hibernate ORM can automatically validate entities at appropriate **lifecycle events** — especially pre-insert and pre-update — and reject operations when constraint violations occur.

The key is distinguishing three layers:

1. **Bean Validation** checks Java object state against constraints and validation groups.
2. **Hibernate ORM** manages entity lifecycles, detects changes, flushes, and translates state to SQL.
3. **Database constraints** such as `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` serve as the final data safeguard in the database.

These three layers complement each other, yet do not completely replace one another. A `@NotNull` in Java **does not prove** the database column has `NOT NULL`; an entity valid under Bean Validation **does not guarantee** the transaction will commit; and an `UPDATE` written in native SQL **does not automatically trigger entity Bean Validation**.

This lesson belongs to the **Events and Extensions** chapter of *Data Persistence Relational Access ORM Hibernate*, focusing on Hibernate ORM 6.x, Hibernate Validator, and Jakarta Persistence on Spring Boot 3.x. Examples use the `jakarta.*` namespace; if an application is still on legacy Java EE/JPA `javax.*`, choose matching versions and dependencies rather than mixing the two API sets.

## 1. What Is Jakarta Validation?

Jakarta Bean Validation defines a standard API for declaring and checking constraints on objects.

Example:

~~~java
import jakarta.validation.constraints.*;

public class RegistrationRequest {

    @NotBlank
    @Size(max = 120)
    private String fullName;

    @NotBlank
    @Email
    private String email;

    @Min(18)
    private int age;

    // Constructors/getters/setters omitted.
}
~~~

With a `Validator`, this object can be checked **without a database**:

~~~java
import jakarta.validation.*;
import java.util.Set;

try (ValidatorFactory factory =
        Validation.buildDefaultValidatorFactory()) {

    Validator validator = factory.getValidator();

    RegistrationRequest request = new RegistrationRequest();
    Set<ConstraintViolation<RegistrationRequest>> violations =
            validator.validate(request);

    for (ConstraintViolation<RegistrationRequest> violation : violations) {
        System.out.println(
                violation.getPropertyPath() + ": " +
                violation.getMessage()
        );
    }
}
~~~

When using Spring Boot, `Validator` is typically container-managed and injectable; there is no need to build a `ValidatorFactory` per request.

### 1.1. How Do Constraint Annotations Differ from Manual Checks?

Declaring:

~~~java
@NotBlank
private String customerName;
~~~

is **validation metadata**. A Bean Validation implementation interprets that annotation when validation is triggered. Simply assigning:

~~~java
order.setCustomerName("");
~~~

does not cause Java to immediately throw an exception just because the field carries `@NotBlank`. Validation runs when code invokes `validator.validate(...)`, when Spring MVC validates a request, or when Hibernate/JPA lifecycle validation is triggered.

Thus **declaring annotations and triggering validation are two separate things**.

### 1.2. Core Components

| Component | Function |
| --- | --- |
| `@NotNull`, `@Size`, `@Positive`, ... | Declares constraints |
| `Validator` | Validates an object against constraint groups |
| `ConstraintViolation<T>` | Describes a specific violation |
| `@Valid` | Triggers cascaded validation to nested objects |
| Validation group | Selects a subset of constraints for a scenario |
| `ConstraintValidator<A,T>` | Code implementing a custom constraint |
| `ValidatorFactory` | Creates/configures `Validator` instances |
| JPA lifecycle integration | Automatically validates entities at appropriate persistence points |

## 2. Example Entities: `PurchaseOrder` and `OrderLine`

Suppose an order management application. An order has customer details, total amount, status, and multiple line items.

### 2.1. `PurchaseOrder`

~~~java
package com.example.sales;

import jakarta.persistence.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    @Size(max = 120)
    @Column(name = "customer_name", nullable = false, length = 120)
    private String customerName;

    @NotBlank
    @Email
    @Size(max = 254)
    @Column(name = "customer_email", nullable = false, length = 254)
    private String customerEmail;

    @NotNull
    @PositiveOrZero
    @Digits(integer = 12, fraction = 2)
    @Column(
        name = "total_amount",
        nullable = false,
        precision = 14,
        scale = 2
    )
    private BigDecimal totalAmount;

    @NotNull
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @NotNull
    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Valid
    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines = new ArrayList<>();

    @Version
    private long version;

    protected PurchaseOrder() {}

    // Constructors, getters, and domain methods omitted.
}
~~~

### 2.2. `OrderLine`

~~~java
package com.example.sales;

import jakarta.persistence.*;
import jakarta.validation.constraints.*;

import java.math.BigDecimal;

@Entity
@Table(name = "order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @NotBlank
    @Size(max = 60)
    @Column(name = "sku", nullable = false, length = 60)
    private String sku;

    @Positive
    @Column(name = "quantity", nullable = false)
    private int quantity;

    @NotNull
    @PositiveOrZero
    @Column(name = "unit_price", nullable = false)
    private BigDecimal unitPrice;

    protected OrderLine() {}

    // Constructors/getters/domain methods omitted.
}
~~~

### 2.3. Enum

~~~java
package com.example.sales;

public enum OrderStatus {
    DRAFT, CONFIRMED, CANCELLED
}
~~~

`public` types are placed in separate Java files. The mapping is an example to explain Validation, omitting complete factories, invariant-enforcing methods, and schema migrations needed to run an application.

**Note:** `@NotBlank` on `customerName` checks that the Java value is non-null and has at least one non-whitespace character. `@Column(nullable = false)` describes mapping/database DDL; both are often used together yet serve two distinct layers.

## 3. Automatic Validation Flow When Saving an Entity

Suppose a service creates a `PurchaseOrder` with an empty email:

~~~java
@Transactional
public Long createOrder(CreateOrderCommand command) {
    PurchaseOrder order = new PurchaseOrder(
            command.customerName(),
            "",                           // Invalid under @NotBlank.
            command.lines()
    );

    entityManager.persist(order);

    return order.getId();
}
~~~

At the appropriate persist or flush step, Hibernate can trigger **pre-insert Bean Validation** for the entity. If `@NotBlank` on `customerEmail` fails, the provider throws `jakarta.validation.ConstraintViolationException` and the save cannot complete within the normal transaction.

~~~mermaid
flowchart TD
    A["Service begins transaction"] --> B["EntityManager.persist(order)"]
    B --> C["Order transitions to managed/pending insert"]
    C --> D["Hibernate needs to execute INSERT"]
    D --> E["JPA Bean Validation pre-persist"]
    E --> F{"Constraint groups valid?"}
    F -- No --> G["ConstraintViolationException"]
    G --> H["Roll back unit of work"]
    F -- Yes --> I["Proceed with SQL INSERT"]
    I --> J["DB constraints / FK / UNIQUE checks"]
    J --> K["Flush + commit succeed if no errors"]
~~~

The diagram illustrates a conceptual sequence. **When validation occurs is not fixed at the `persist()` line itself**:

- Under many identifier generation strategies, inserts are deferred until `flush()` or commit.
- Under strategies like `IDENTITY`, Hibernate may need to INSERT early to obtain the ID, so the error may surface right inside `persist()` or before commit.
- A query can trigger auto-flush before the transaction ends.
- Hibernate lifecycle events occur when the ORM actually processes insert/update/delete per mapping, not when a Java setter is invoked.

Thus callers should not assume `persist()` returning means the data was accepted and committed.

## 4. When Does Hibernate/JPA Run Validation Automatically?

In Jakarta Persistence with Jakarta Bean Validation integration, entity validation typically occurs on these lifecycle events:

| Lifecycle Event | Corresponding ORM Operation | Default Validation Group |
| --- | --- | --- |
| **Pre-persist** | Entity about to be inserted | `jakarta.validation.groups.Default` |
| **Pre-update** | Managed entity has an update about to be written to DB | `jakarta.validation.groups.Default` |
| **Pre-remove** | Entity about to be removed | **No group validated by default** |

These default groups can be reconfigured via persistence properties covered later.

### 4.1. Pre-Persist Does Not Mean Checking Every Constraint Immediately

A new entity instantiated in Java:

~~~java
PurchaseOrder order = PurchaseOrder.draft(...);
~~~

does not self-validate when its constructor finishes. When `entityManager.persist(order)` is called in a persistence context, Hibernate transitions the entity to managed/pending insert. Validation is typically tied to the pre-insert event when Hibernate prepares to write the row.

This explains why two failures can appear at two different points:

~~~java
entityManager.persist(order);
entityManager.flush(); // Forces ORM to execute pending DML.
~~~

If flush triggers the insert, that is where Bean Validation may throw the exception. However, do not rely on `flush()` as the sole boundary because `IDENTITY` inserts or other mechanisms can cause the event earlier.

### 4.2. Pre-Update Ties to Actual Entity Updates

~~~java
@Transactional
public void renameCustomer(Long orderId, String newName) {
    PurchaseOrder order = entityManager.find(
            PurchaseOrder.class,
            orderId
    );

    order.changeCustomerName(newName);
    // Hibernate detects dirty state at flush.
}
~~~

When Hibernate determines an entity needs an UPDATE, pre-update validation checks constraints in the configured group.

**You cannot infer that calling a setter immediately runs pre-update validation.** If a setter assigns the same value, or the entity is not dirty per Hibernate's mechanism, there may be no SQL UPDATE and the pre-update lifecycle is not triggered.

For a change affecting only a collection association, there may be SQL INSERT/DELETE on a join/child table with **no UPDATE on the owner row**. Never design critical business rules assuming the owner always receives a pre-update callback when collection membership changes.

### 4.3. Pre-Remove Does Not Validate by Default

Example deleting an entity no longer valid under `@NotBlank`:

~~~java
entityManager.remove(order);
~~~

By default, the `Default` group is not applied to pre-remove. Practical reason: you should not block cleaning up old corrupted data just because the entity no longer satisfies current creation/update rules. Still, if business requires "only delete order when confirmation code is present," you can configure a dedicated group for pre-remove or check explicitly in the service.

**Do not confuse `remove()` with hard delete in every mapping**: soft deletes via custom SQL/`@SQLDelete` or provider-specific mechanisms have different semantics. Check the actual event path and persistence operation used.

## 5. Installing Hibernate Validator and Integrating with Hibernate ORM

Hibernate ORM is not synonymous with Hibernate Validator. These are two distinct projects/modules with different roles:

- **Hibernate ORM:** entity mapping, persistence context, HQL, SQL, transactions, flushing, lifecycle events.
- **Hibernate Validator:** Jakarta Bean Validation implementation providing constraint validators, message interpolation, and validation factories.

### 5.1. Maven in Spring Boot

With Spring Boot 3.x:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-data-jpa</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
</dependencies>
~~~

An appropriate JDBC driver/database dependency is also required. Spring Boot dependency management selects Hibernate ORM and Hibernate Validator versions compatible with the active Boot release; avoid hardcoding different versions without reason.

`spring-boot-starter-data-jpa` provides JPA infrastructure, yet do not assume every stack/version automatically supplies a Bean Validation provider. `spring-boot-starter-validation` is the standard way to include Hibernate Validator and its integration.

### 5.2. Maven When Configuring JPA Manually

Standalone dependency example:

~~~xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-core</artifactId>
    <version>6.6.0.Final</version>
</dependency>

<dependency>
    <groupId>org.hibernate.validator</groupId>
    <artifactId>hibernate-validator</artifactId>
    <version>8.0.1.Final</version>
</dependency>
~~~

Versions merely illustrate one compatible Jakarta Persistence/Validation combination; real projects should select a coherent BOM/version set. A runtime Jakarta EL implementation may be required for advanced message interpolation beyond simple configurations; check your Hibernate Validator version's requirements.

When migrating from Spring Boot 2/Hibernate 5 to Boot 3/Hibernate 6, replace `javax.validation.*` with `jakarta.validation.*` and use compatible artifacts. Mixing the two namespaces typically causes annotations not to be recognized properly by the newer provider.

### 5.3. Requirements for Auto-Validation to Work

Depending on JPA validation mode, Hibernate must locate a suitable Bean Validation provider at bootstrap/runtime. If no implementation is on the classpath and mode is `AUTO`, the ORM may skip automatic validation per provider rules; if mode requires callback validation, a missing provider can fail bootstrap.

Do not verify merely by spotting annotations in source code. The reliable way is an integration test creating an invalid entity and confirming the persistence layer actually throws `jakarta.validation.ConstraintViolationException` at the appropriate operation.

## 6. Validation Modes: `AUTO`, `CALLBACK`, `NONE`

Jakarta Persistence defines `validation-mode` for a persistence unit. It can be configured in `persistence.xml`:

~~~xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="salesPU">
        <validation-mode>AUTO</validation-mode>
    </persistence-unit>
</persistence>
~~~

Or via persistence property:

~~~properties
jakarta.persistence.validation.mode=AUTO
~~~

| Mode | Meaning | When to Consider |
| --- | --- | --- |
| `AUTO` | Automatically integrates Bean Validation callbacks when a suitable provider is present | Normal default |
| `CALLBACK` | Requires validation callbacks; missing a suitable provider can fail bootstrap | When validation is a mandatory configuration invariant |
| `NONE` | Disables automatic lifecycle Bean Validation from JPA | When the app has an explicit alternative strategy or isolated test needs |

**`NONE` does not erase constraint annotations.** Manual `validator.validate(...)` calls and web/controller validation can still operate. It only controls whether JPA automatically invokes validation during entity lifecycles.

### 6.1. Spring Boot Property Forwarding

When using Spring Boot, JPA provider properties can be passed via:

~~~properties
spring.jpa.properties.jakarta.persistence.validation.mode=CALLBACK
~~~

The `spring.jpa.properties.*` mechanism forwards corresponding properties to the JPA provider. Use the syntax appropriate for your project's configuration source and verify via integration tests that the property takes effect.

Avoid setting the same setting in multiple sources with conflicting values—for example `persistence.xml` specifying `NONE` while Spring Boot properties request `CALLBACK`—and relying on implicit precedence.

### 6.2. When Might Automatic Validation Be Turned Off?

Legacy apps may wish to validate entities via a separate workflow, or batch imports may accept incomplete data into a staging area. Still, disabling lifecycle validation has consequences:

- Invalid entities can slip past the ORM layer.
- DB constraints may catch part of the errors, yet cannot enforce every business rule.
- Other entry points like batch jobs may forget to call manual validation.
- Corrupted legacy data can spread to other read/write use cases.

If enabling `NONE`, explicitly document which layer owns validation and write tests for every critical write path. Never disable validation just to make a failing test pass.

## 7. Constraint Groups: Not Every Rule Applies to Every Operation

An entity often has different levels of checks:

- When creating a draft, only `customerName` must be valid.
- When confirming an order, email and at least one line item are required.
- When updating an order, a separate update rule may need checking.
- When deleting, a dedicated deletion policy may apply instead of all creation constraints.

Jakarta Validation provides **groups** to select constraint subsets.

### 7.1. Declaring Groups with Marker Interfaces

~~~java
package com.example.sales.validation;

public interface OnCreate {}
~~~

~~~java
package com.example.sales.validation;

public interface OnUpdate {}
~~~

~~~java
package com.example.sales.validation;

public interface OnConfirm {}
~~~

These interfaces normally have no methods. They serve as identifiers for constraint groups, not validation functions.

### 7.2. Attaching Groups to Constraints

~~~java
@Entity
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NotBlank
    private String customerName;  // Default group.

    @NotBlank(groups = OnCreate.class)
    @Email(groups = OnCreate.class)
    private String customerEmail;

    @NotNull(groups = OnConfirm.class)
    private Instant confirmedAt;

    @NotNull(groups = OnUpdate.class)
    private String changeReason;

    protected PurchaseOrder() {}
}
~~~

This snippet focuses on constraints; a real project needs full mappings per the business model. Requiring `changeReason` on every edit to every order may not fit real business rules unless limited to specific transitions; the example serves to illustrate group selection.

### 7.3. What Is the `Default` Group?

A constraint without a `groups` declaration, e.g.:

~~~java
@NotBlank
private String customerName;
~~~

belongs to `jakarta.validation.groups.Default`. Calling:

~~~java
validator.validate(order);
~~~

is equivalent to validating the `Default` group (unless a default group sequence is redefined). It **does not automatically validate every custom group**.

Similarly, JPA lifecycle validation validates `Default` on pre-persist and pre-update by default. A constraint specifying only `groups=OnConfirm.class` is not automatically checked on every `persist()`/update unless group selection or group sequence configuration selects it.

### 7.4. One Constraint Belonging to Multiple Groups

~~~java
@NotBlank(groups = {
    Default.class,
    OnCreate.class,
    OnUpdate.class
})
private String customerName;
~~~

Here `jakarta.validation.groups.Default` is imported. The same constraint can be selected by any of those groups. When specifying multiple groups in a single validation call, the provider follows rules to avoid evaluating the same constraint redundantly in one pass; do not rely on exception message counts matching group occurrences.

## 8. Configuring Groups for Lifecycle Events

Jakarta Persistence provides properties:

~~~properties
jakarta.persistence.validation.group.pre-persist
jakarta.persistence.validation.group.pre-update
jakarta.persistence.validation.group.pre-remove
~~~

They can be set in `persistence.xml` as comma-separated fully qualified Java group names:

~~~xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
  <persistence-unit name="salesPU">
    <properties>
      <property
          name="jakarta.persistence.validation.group.pre-persist"
          value="jakarta.validation.groups.Default,com.example.sales.validation.OnCreate"/>

      <property
          name="jakarta.persistence.validation.group.pre-update"
          value="jakarta.validation.groups.Default,com.example.sales.validation.OnUpdate"/>

      <property
          name="jakarta.persistence.validation.group.pre-remove"
          value="com.example.sales.validation.OnDelete"/>
    </properties>
  </persistence-unit>
</persistence>
~~~

Assume `com.example.sales.validation.OnDelete` is a real group marker interface in the application.

### 8.1. Effect of the Configuration Above

- Pre-persist validates `Default` and `OnCreate`.
- Pre-update validates `Default` and `OnUpdate`.
- Pre-remove validates `OnDelete` instead of validating no group by default.

If you declare only:

~~~properties
jakarta.persistence.validation.group.pre-persist=com.example.sales.validation.OnCreate
~~~

then **do not assume `Default` is also checked**: this property overrides the selected groups for that event. If both `Default` and a custom group are desired, declare both.

### 8.2. Caution When Attaching a Group to Every Update

Suppose `OnConfirm` requires `confirmedAt != null`. If `OnConfirm` is added to **every pre-update**, a draft order valid at creation can no longer be edited, because simply changing the customer name triggers `OnConfirm` validation.

That is a **group design error**, not a Hibernate bug:

- Pre-update groups apply to the lifecycle event, without automatically inferring a `DRAFT → CONFIRMED` transition.
- If only order confirmation needs `OnConfirm`, the service should validate `OnConfirm` **at the transition**, or use an appropriate group/workflow design.
- Do not let a simple edit unexpectedly demand complete data for another business state.

### 8.3. Property Configuration Does Not Auto-Validate on SELECT

Pre-persist/pre-update/pre-remove properties do not cause every entity loaded from the DB to auto-validate. When running:

~~~java
PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, id);
~~~

JPA does not throw `ConstraintViolationException` just because a DB row violates a Java constraint. If legacy data must be checked after loading, call `validator.validate(order)` explicitly in the appropriate workflow or use a data migration verification mechanism.

## 9. Group Sequences and Validation Ordering

If cheap constraints must run before expensive checks, Jakarta Validation lets you define `@GroupSequence`.

~~~java
import jakarta.validation.GroupSequence;
import jakarta.validation.groups.Default;

public interface BasicChecks {}
public interface ExpensiveChecks {}

@GroupSequence({
    Default.class,
    BasicChecks.class,
    ExpensiveChecks.class
})
public interface OrderValidationSequence {}
~~~

Executing:

~~~java
Set<ConstraintViolation<PurchaseOrder>> violations =
        validator.validate(order, OrderValidationSequence.class);
~~~

Meaning: evaluate groups in the declared order. If an earlier group in the sequence has violations, subsequent groups may **not be executed**. This is useful when a check only makes sense if basic fields are already valid.

### 9.1. Do Not Confuse a Sequence with a Group Union

~~~java
validator.validate(order, BasicChecks.class, ExpensiveChecks.class);
~~~

does not carry the same ordered short-circuit guarantee as `@GroupSequence`. If tiered dependency validation is wanted, use a sequence.

### 9.2. Redefining the `Default` Group on an Entity

A class can redefine its `Default` group sequence per the spec. When doing so, obey Bean Validation sequence rules, such as including the class's own group in the sequence and avoiding cycles. This is an advanced technique; avoid overusing it when transition-time service validation is already clear enough.

Hibernate Validator also has extensions for dynamic default group sequences. When using extensions, document the provider dependency and test relevant entity states; do not treat it as portable Jakarta Validation API.

## 10. `@Valid`: Cascading Validation to Related Objects

The `@Valid` annotation on an association or embedded value tells Bean Validation to validate the referenced object as well.

### 10.1. Validation Cascade for `OrderLine`

~~~java
@Entity
public class PurchaseOrder {

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL
    )
    @Valid
    private List<OrderLine> lines = new ArrayList<>();

    // ...
}
~~~

When `PurchaseOrder` is validated and the provider traverses `lines`, each `OrderLine` can be validated against the corresponding group.

For example, if a line has:

~~~java
@Positive
private int quantity;
~~~

with `quantity = 0`, graph validation may produce a violation path pointing to `lines[0].quantity` (index/key format in paths depends on collection type).

### 10.2. `@Valid` Does Not Mean `CascadeType.PERSIST`

These two annotations are completely different:

| Annotation | Effect |
| --- | --- |
| `jakarta.validation.Valid` | Cascades **constraint validation** to the referenced object |
| `jakarta.persistence.CascadeType.PERSIST` | Cascades **persist operations** per JPA |
| `CascadeType.MERGE` | Cascades **merge operations** |
| `CascadeType.REMOVE` | Cascades **remove operations** |
| `CascadeType.ALL` | Combines JPA cascade operations |

You can have `@Valid` without JPA cascading: the validator checks child objects while persisting/merging children still follows separate JPA mapping/cascade rules. Conversely, having JPA cascade persist **without `@Valid`** does not guarantee validating the parent will traverse the entire child graph; however, a child entity itself, when persisted, still undergoes its own lifecycle validation.

### 10.3. Validating Associations with Lazy Loading

A `@ManyToOne(fetch = LAZY)` or `@OneToMany(fetch = LAZY)` relationship may not be loaded yet. When integrating Bean Validation with JPA, the provider uses traversable resolution based on whether the association is loaded to avoid accidentally forcing the entire graph to load unnecessarily.

Do not claim "putting `@Valid` always loads every lazy association" or "never loads anything": behavior can depend on whether the object is initialized, field/property access, provider, and validation context. Inspect SQL and fetch plans if a validation cascade risks expanding the graph too broadly.

### 10.4. Avoid Uncontrolled Bidirectional Validation

Entity graphs often have bidirectional links:

~~~text
Order
  -> lines
     -> order
        -> lines
        ...
~~~

Bean Validation has cycle detection by object identity/group during cascaded validation within a single validation call, yet placing `@Valid` on both sides is rarely necessary. Choose cascade direction based on aggregate boundaries and use cases to reduce unnecessary work.

## 11. `@ConvertGroup`: Converting Groups Across Associations

A scenario: when validating `PurchaseOrder` under `Default`, `OrderLine` items must be checked under `LineChecks`.

~~~java
public interface LineChecks {}
~~~

~~~java
@Entity
public class PurchaseOrder {

    @Valid
    @ConvertGroup(
        from = Default.class,
        to = LineChecks.class
    )
    @OneToMany(mappedBy = "order", cascade = CascadeType.ALL)
    private List<OrderLine> lines = new ArrayList<>();

    // ...
}
~~~

On `OrderLine`:

~~~java
@Positive(groups = LineChecks.class)
private int quantity;
~~~

Required imports:

~~~java
import jakarta.validation.Valid;
import jakarta.validation.groups.ConvertGroup;
import jakarta.validation.groups.Default;
~~~

When validation cascades from parent to child under the `Default` group, the group is converted to `LineChecks` on the child side. This allows aggregate components to apply tailored rule sets without forcing every constraint into `Default`.

### 11.1. Do Not Use `@ConvertGroup` to Mask a Confusing Model

If a field is only required when `Order` transitions to `CONFIRMED`, an explicit `OnConfirm` group and service transition are often easier to follow than a web of group conversions. `@ConvertGroup` is useful, yet best reserved for when the model genuinely needs group translation at an association boundary.

Additionally, group conversion only applies during cascaded validation; do not put `@ConvertGroup` on a field lacking `@Valid` expecting it to trigger validation by itself.

## 12. Persist, Merge, and Dirty Checking: Which Object Is Validated?

### 12.1. Persisting a New Entity

~~~java
PurchaseOrder order = PurchaseOrder.createDraft(command);
entityManager.persist(order);
~~~

The new entity becomes managed per the JPA lifecycle; when Hibernate prepares the INSERT, pre-persist validation runs under the configured groups.

### 12.2. Merging a Detached Entity

~~~java
PurchaseOrder detached = loadFromAnotherContext();
detached.changeCustomerName("New name");

PurchaseOrder managed = entityManager.merge(detached);
~~~

`merge()` copies state from the detached object into a **managed instance** governed by JPA. The `detached` reference does not automatically become managed merely because `merge` was called. Pre-update validation typically runs against the managed entity state being written, not as a promise that every field of the detached object is validated right on the `merge()` line.

If `merge` leads to an INSERT for a new entity, the corresponding lifecycle behavior may be pre-persist instead of pre-update. Understand entity state and identifier strategy.

**Recommendation:** for update use cases, typically load the managed entity within the transaction and call permitted domain methods/patch fields, rather than accepting an object from a request and blindly merging every field.

### 12.3. Dirty Checking Might Not Emit an UPDATE

~~~java
PurchaseOrder managed = entityManager.find(
        PurchaseOrder.class,
        orderId
);

managed.changeCustomerName(managed.getCustomerName());
~~~

If actual state did not change, Hibernate may not issue a SQL UPDATE. Without a pre-update event, corresponding JPA lifecycle validation may not execute. Therefore **do not rely on pre-update validation as a mandatory check for every command regardless of whether the row changed**.

If a command must be validated even when not dirty, validate the request/aggregate explicitly at the service boundary.

### 12.4. Bulk HQL/JPQL and Native SQL Usually Bypass Entity Validation

Example:

~~~java
entityManager.createQuery(
        "update PurchaseOrder o " +
        "set o.customerEmail = :email " +
        "where o.status = :status"
    )
    .setParameter("email", "invalid-email")
    .setParameter("status", OrderStatus.DRAFT)
    .executeUpdate();
~~~

This is a **bulk update** via HQL/JPQL. It does not load and dirty-check each `PurchaseOrder` like normal managed entities, and therefore **does not trigger pre-update Bean Validation per row**.

Similarly:

~~~java
entityManager.createNativeQuery(
        "update purchase_orders set customer_email = :email"
    )
    .setParameter("email", "not-an-email")
    .executeUpdate();
~~~

Native SQL goes directly to the database. If the DB only has `NOT NULL` and no `CHECK` constraint for email format, a malformed string can be saved successfully.

### 12.5. Other Write Paths Must Also Be Checked

- `JdbcTemplate` or JDBC batching.
- Direct database scripts.
- ETL/import jobs.
- Migration DML.
- Another application sharing the database.
- Stored procedures or triggers.
- Bulk deletes/updates per provider.

These paths do not by default pass through Jakarta Bean Validation on entities. If a rule must hold across every write path, enforce an appropriate **DB constraint**, API/domain checks, or an intentional shared validation layer.

## 13. Lifecycle Callbacks and Bean Validation

Jakarta Persistence also has callbacks such as `@PrePersist`, `@PreUpdate`, `@PreRemove`:

~~~java
@Entity
public class PurchaseOrder {

    @PrePersist
    void setCreationTime() {
        if (createdAt == null) {
            createdAt = Instant.now();
        }
    }

    // ...
}
~~~

Callbacks can assign normalized values or timestamps before SQL is written. Per Jakarta Persistence lifecycle integration, automatic validation applies around lifecycle callback events before DB operations; changes made by callbacks can affect the state being validated.

However, do not design callbacks as a "hidden business service":

- Callbacks should not call remote APIs or produce side effects hard to roll back.
- Should not open transactions/repository calls from callbacks.
- Should not assume callbacks run on bulk HQL/native updates.
- Should not call `persist()/remove()` arbitrarily on other entities inside callbacks without understanding spec/provider restrictions.
- Keep callbacks small, deterministic, and tied to the entity's own state.

### 13.1. Separating Responsibilities

| Component | Suitable Responsibility |
| --- | --- |
| Constructor/domain method | Guard invariants verifiable immediately |
| `@PrePersist` / `@PreUpdate` | Populate small technical metadata/normalization when suitable |
| Jakarta Bean Validation | Check declarative constraints on the object graph |
| Spring service | Orchestrate use cases, transitions, authorization, transactions |
| Database constraints | Protect data correctness at the storage layer |

**Do not rely solely on pre-update callbacks to enforce every business transition**, because lifecycle events are governed by ORM dirty checking/flushing, not every user action.

## 14. Custom Constraints: Rules Spanning Multiple Fields

Simple annotations like `@NotNull` and `@Positive` validate individual properties. Yet a rule like "delivered date must not precede shipped date" must inspect at least two fields.

You can create a class-level constraint.

### 14.1. Declaring the Annotation

~~~java
package com.example.sales.validation;

import jakarta.validation.Constraint;
import jakarta.validation.Payload;

import java.lang.annotation.*;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = DeliveryDatesValidator.class)
@Documented
public @interface ValidDeliveryDates {

    String message() default
        "deliveredAt must not be before shippedAt";

    Class<?>[] groups() default {};

    Class<? extends Payload>[] payload() default {};
}
~~~

### 14.2. Writing the Validator

~~~java
package com.example.sales.validation;

import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class DeliveryDatesValidator
        implements ConstraintValidator<ValidDeliveryDates, Shipment> {

    @Override
    public boolean isValid(
            Shipment shipment,
            ConstraintValidatorContext context
    ) {
        if (shipment == null) {
            return true;
        }

        if (shipment.getDeliveredAt() == null) {
            return true; // Not yet delivered is valid here.
        }

        if (shipment.getShippedAt() == null) {
            return false;
        }

        return !shipment.getDeliveredAt()
                .isBefore(shipment.getShippedAt());
    }
}
~~~

### 14.3. Attaching the Constraint to the Entity

~~~java
@Entity
@ValidDeliveryDates
public class Shipment {

    @Id
    private Long id;

    private Instant shippedAt;
    private Instant deliveredAt;

    // Getters...
}
~~~

These classes are illustrative and require `java.time.Instant`, Jakarta Persistence imports, and appropriate constructors. A class-level custom validator runs when the validation group of that constraint is selected.

### 14.4. Targeting the Violation to a Specific Property

By default, a class-level violation path may point to the root object. If the API should report the error on `deliveredAt`, customize the context:

~~~java
context.disableDefaultConstraintViolation();

context.buildConstraintViolationWithTemplate(
        "Delivery date must follow shipping date"
    )
    .addPropertyNode("deliveredAt")
    .addConstraintViolation();

return false;
~~~

This snippet belongs inside the failure branch of `isValid()`, placed where the delivery date is determined invalid. Do not arbitrarily throw exceptions inside a validator for common invalid input; return `false` so Bean Validation aggregates violations.

### 14.5. Custom Validators Should Be Side-Effect Free

Never let a `ConstraintValidator` call a repository to mutate entities or send emails. Validators can be called multiple times across multiple boundaries, including web validation, programmatic validation, and JPA lifecycles. They should:

- Have clear semantics.
- Not mutate the object being validated.
- Not produce unintended writes.
- Avoid slow I/O that causes flush timeouts.
- Not assume a transaction always exists if the validator uses a dependency.

For rules requiring transaction/database isolation such as uniqueness under concurrency, prefer database constraints rather than a custom validator querying the DB alone.

## 15. Unique Constraints: Bean Validation Does Not Replace Database Concurrency Control

A very common question: "I can write a validator checking whether the email already exists, so do I still need `UNIQUE` in the database?"

Suppose two requests A and B both do:

~~~text
A: SELECT count(customer where email = x) -> 0
B: SELECT count(customer where email = x) -> 0

A: INSERT email = x
B: INSERT email = x
~~~

If checked only by querying in a validator, both requests see the email does not exist yet and both attempt to INSERT. That is a **race condition**.

Stronger mechanism:

~~~java
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_email",
        columnNames = "email"
    )
)
~~~

Alongside a migration creating an actual `UNIQUE` constraint in the DB:

~~~sql
alter table customers
    add constraint uk_customer_email unique (email);
~~~

DDL syntax is illustrative and must match your DBMS and existing data. `@UniqueConstraint` informs schema generation of intent, yet if production manages schemas via Flyway/Liquibase, **only applied migrations determine whether the constraint actually exists**.

### 15.1. Pre-Check for Better UX, DB Constraint for Correctness

You can pre-query whether an email is taken to provide an early message. Yet **never treat that query as an atomic guarantee**. Still be prepared to handle database unique violations at flush/commit.

A custom Bean Validation uniqueness check also has drawbacks:

- Must exclude the current entity itself on updates.
- Prone to N+1 queries when validating multiple entities.
- Subject to transaction-level race conditions.
- Can execute multiple times during ORM flushes.
- Does not protect data coming from JDBC/imports/external systems.

For uniqueness invariants, the database is the final safeguard.

## 16. `ConstraintViolationException` from Bean Validation

When entity lifecycle validation fails, the exception is typically:

~~~java
jakarta.validation.ConstraintViolationException
~~~

Violations can be inspected:

~~~java
try {
    entityManager.persist(order);
    entityManager.flush();
} catch (jakarta.validation.ConstraintViolationException ex) {

    for (ConstraintViolation<?> violation :
            ex.getConstraintViolations()) {

        System.out.println(
            violation.getPropertyPath() +
            " -> " +
            violation.getMessage()
        );
    }

    throw ex; // Let transaction boundary roll back.
}
~~~

This illustrates reading the errors; in a Spring app, let the exception propagate across the transactional boundary and translate it to an API response at an outer layer (e.g., `@ControllerAdvice`), instead of swallowing the exception and trying to keep using the same Hibernate Session.

### 16.1. Information Inside `ConstraintViolation`

| API | Content |
| --- | --- |
| `getPropertyPath()` | Path to the violating property, possibly including collection nodes |
| `getMessage()` | Interpolated message per locale/provider |
| `getMessageTemplate()` | Template declared on the constraint |
| `getInvalidValue()` | The invalid value |
| `getConstraintDescriptor()` | Constraint metadata |
| `getRootBean()` | Root object being validated |
| `getLeafBean()` | Object holding the constraint at the violation point |

**Security warning:** never log `getInvalidValue()` or `getRootBean()` directly to production logs/API responses, as they can contain personal data, secrets, tokens, or the entire entity graph. Return only field paths and messages conforming to the API contract.

### 16.2. Two Different `ConstraintViolationException` Classes

This is a frequent source of confusion:

~~~java
// Bean Validation:
jakarta.validation.ConstraintViolationException

// Hibernate ORM/JDBC constraint:
org.hibernate.exception.ConstraintViolationException
~~~

Both classes share the same simple name yet belong to different packages and mean different things.

- `jakarta.validation.ConstraintViolationException`: Java object violated Bean Validation constraints.
- `org.hibernate.exception.ConstraintViolationException`: database rejected a SQL operation due to a DB constraint (e.g., UNIQUE, FK, CHECK), wrapped by Hibernate into an ORM exception.
- In Spring, DB errors may be translated into `DataIntegrityViolationException` depending on the repository/exception-translation path.

Do not catch one class believing it covers both. When designing error handling, distinguish **object validation errors** from **database integrity errors**.

### 16.3. Exceptions Surfacing at Commit

If `persist()` does not flush immediately:

~~~java
@Transactional
public void create(PurchaseOrder order) {
    entityManager.persist(order);
    // No flush() called.
}
~~~

Hibernate may only detect the violation when the transaction interceptor performs flush/commit **after the method body returns**. Therefore a try/catch inside the same method around `persist` may miss the error.

If you need to detect it proactively at a controlled point, `flush()` can be called:

~~~java
entityManager.persist(order);
entityManager.flush();
~~~

Yet a Bean Validation/JDBC error at flush is not a signal to patch the entity and arbitrarily continue the transaction. Roll back and start a fresh unit of work if retrying.

## 17. Transaction Rollback and Session State After Errors

`jakarta.validation.ConstraintViolationException` is a runtime exception. With Spring's default `@Transactional`, if the exception escapes the transactional interceptor, Spring normally marks the transaction for rollback.

~~~java
@Service
public class OrderService {

    @Transactional
    public Long create(CreateOrderCommand command) {
        PurchaseOrder order = PurchaseOrder.from(command);
        entityManager.persist(order);
        entityManager.flush();
        return order.getId();
    }
}
~~~

If validation fails, the caller should receive a proper error response. The transaction is not committed.

### 17.1. Do Not Continue a Session After an ORM Failure

Avoid:

~~~java
@Transactional
public void unsafe(PurchaseOrder order) {
    try {
        entityManager.persist(order);
        entityManager.flush();
    } catch (RuntimeException exception) {
        // Attempting to fix a field and continue the same EntityManager/transaction:
        order.setCustomerEmail("fixed@example.com");
        entityManager.flush();
    }
}
~~~

Once an ORM operation fails at flush, the session/persistence context may hold unreliable pending actions or snapshot state, and the transaction may be rollback-only. Do not "heal" a failed flush by retrying in the same context.

Standard handling:

1. Roll back the current transaction.
2. End/discard the failed persistence context.
3. Return structured validation errors to the caller.
4. Once the user fixes the input, re-run the operation in a **new transaction and context**.

### 17.2. Manual Validation Before Persist Helps Avoid Failed Flushes

You can validate before the entity becomes managed:

~~~java
Set<ConstraintViolation<PurchaseOrder>> violations =
        validator.validate(order);

if (!violations.isEmpty()) {
    throw new jakarta.validation.ConstraintViolationException(
            "Invalid order",
            violations
    );
}

entityManager.persist(order);
~~~

Manual validation gives a deterministic error point, yet **must not completely replace lifecycle validation**: state could change afterward, other entities may be persisted in the same unit of work, or another entry point might skip the manual check.

When needing to check `OnConfirm` before a business transition, manual validation at the service boundary is typically clear, while JPA `Default` validation stays as the final guard on the ORM path.

## 18. Spring MVC Validation and JPA Validation Happen at Different Times

Request DTO:

~~~java
public record CreateOrderRequest(
        @NotBlank String customerName,
        @NotBlank @Email String customerEmail,
        @NotEmpty List<@Valid CreateOrderLineRequest> lines
) {}
~~~

Controller:

~~~java
@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderService service;

    @PostMapping
    public ResponseEntity<?> create(
            @Valid @RequestBody CreateOrderRequest request
    ) {
        Long id = service.create(request.toCommand());
        return ResponseEntity.ok(id);
    }
}
~~~

`@Valid @RequestBody` in Spring MVC validates the **request DTO** before the controller method runs. When the DTO violates constraints, Spring usually raises a web-layer binding/validation exception, such as `MethodArgumentNotValidException` depending on signature/framework version.

JPA lifecycle validation checks **entity state** when Hibernate prepares to persist/update.

| Criterion | Request Validation | JPA Entity Lifecycle Validation |
| --- | --- | --- |
| Target | HTTP request DTO | Managed ORM entity/state |
| Timing | Before/at controller handler execution | Pre-persist/pre-update/... |
| Trigger | `@Valid`/`@Validated` in MVC or method validation | JPA Bean Validation integration |
| Typical error | Spring binding/validation exception | `jakarta.validation.ConstraintViolationException` |
| Applies to batch jobs? | No, if job skips HTTP | Possibly, if job uses ORM entity lifecycle |
| Replaces DB constraints? | No | No |

Some rules can be shared between DTOs and entities, yet do not force every entity to mirror HTTP schema annotations. DTOs and entities have distinct lifecycles; a request may allow optional fields for PATCH, whereas an entity must always remain valid under business state.

### 18.1. `@Validated` for Use-Case Groups

Spring provides `@Validated` to select validation groups in Spring-supported contexts, e.g.:

~~~java
@PostMapping("/confirm")
public ResponseEntity<?> confirm(
        @Validated(OnConfirm.class)
        @RequestBody ConfirmOrderRequest request
) {
    // ...
}
~~~

`@Validated` belongs to `org.springframework.validation.annotation.Validated`. It selects groups at the web/method layer and **does not automatically change JPA pre-update groups**. If the entity needs `OnConfirm` validation on a domain transition, validate that group appropriately or configure lifecycle groups per your model design.

### 18.2. PATCH and Validation Groups

With PATCH, DTOs often allow fields to be null meaning "do not update." Copying an entity's `@NotNull` onto every PATCH DTO field would reject valid requests.

Solutions include:

- Using separate request DTOs for create/patch.
- Distinguishing absent vs. explicit null per API schema.
- Applying patches to a managed entity inside a transaction.
- Validating the entity/default group after mutation as needed.
- Validating transition-specific groups separately for business actions.

**Never use entities directly as request bodies and merge all client fields**, especially ID, status, `tenantId`, version, or ownership fields.

## 19. Validating Constraints Tied to Dynamic Data and Groups

### 19.1. Order State-Dependent Rules

A `DRAFT` order may lack a shipping address. Once `CONFIRMED`, the address is mandatory. At least two approaches exist:

**Option A — Explicit validation at transition**

~~~java
@Service
public class ConfirmationService {

    private final Validator validator;

    @Transactional
    public void confirm(Long orderId) {
        PurchaseOrder order =
                entityManager.find(PurchaseOrder.class, orderId);

        Set<ConstraintViolation<PurchaseOrder>> violations =
                validator.validate(order, OnConfirm.class);

        if (!violations.isEmpty()) {
            throw new jakarta.validation.ConstraintViolationException(
                    violations
            );
        }

        order.confirm();
    }
}
~~~

If `order.confirm()` populates additional data that affects constraints, consider validating **the target state** after applying the transition but before flush/commit. Ordering depends on whether the domain method permits momentarily invalid in-memory state.

**Option B — State-aware class-level invariant**

~~~java
@ValidOrderState
@Entity
public class PurchaseOrder {
    private OrderStatus status;
    private String shippingAddress;
}
~~~

A custom class-level validator checks `shippingAddress` when `status == CONFIRMED`. Because the constraint belongs to `Default`, it runs automatically on pre-persist/pre-update, while allowing `DRAFT` state to omit the address.

Option B protects the invariant across every entity write path with lifecycle validation; Option A makes the use case explicit. Both can be combined: domain transition validates early, while class-level invariants guard the ORM boundary.

### 19.2. Do Not Use Groups to Bypass Mandatory DB Constraints

If the database `shipping_address` column is `NOT NULL`, a Draft order without an address still cannot insert, even if Bean Validation skips that constraint in `Default`. When designing state-dependent constraints, database nullability must match the draft-allowing model. Keep the column nullable and combine class-level business validation or conditional DB `CHECK` constraints where supported.

Validation groups only control **which Java constraints are selected**, not database structure.

## 20. Order of Callbacks, Validation, and SQL: What to Expect?

For an ORM-managed entity, a simplified flow looks like:

~~~text
New Java object
    ↓
service/domain method creates or mutates state
    ↓
EntityManager.persist(...) or managed dirty state
    ↓
Hibernate flush decides INSERT/UPDATE action
    ↓
JPA/Hibernate lifecycle callbacks per event
    ↓
Automatic Bean Validation for configured groups
    ↓
SQL INSERT/UPDATE + DB constraints
    ↓
Commit transaction or roll back on error
~~~

This is a conceptual ordering diagram. Implementations may invoke callbacks, validate, and generate IDs at specific points depending on mapping/version; do not use this diagram to guess the exact source-code line where an event fires.

### 20.1. When a Callback Modifies a Field Itself

~~~java
@PrePersist
void beforeInsert() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
~~~

Constraint:

~~~java
@NotNull
private Instant createdAt;
~~~

A pre-insert callback can supply a timestamp so the state passes validation. However, do not abuse callbacks to patch invalid user inputs; validation failures should surface cleanly instead of silently replacing a blank email with a placeholder.

### 20.2. Why Listeners Are Not the Place for Arbitrary Repository Calls?

Entity listeners execute inside the ORM lifecycle, often near flush time. If a listener runs queries, persists other entities, sends messages, or touches large lazy graphs, you risk reentrancy, flush-order bugs, deadlocks, N+1 queries, or post-rollback side effects. Separate complex business logic into application services/domain event handlers with explicit transaction semantics.

## 21. Bean Validation Does Not Guarantee Data Remains Valid After Saving

Even if Hibernate auto-validates on pre-persist/pre-update, data can change outside the ORM path:

~~~sql
update purchase_orders
set customer_email = 'not-an-email'
where id = 42;
~~~

If the database lacks a matching constraint, the SQL succeeds. Later, the application:

~~~java
PurchaseOrder order =
        entityManager.find(PurchaseOrder.class, 42L);
~~~

can still load the invalid state. **Automatic entity validation does not mean validate-on-load.**

Consequences:

- Legacy data may violate newly added annotations.
- Other applications can bypass validation.
- Batch/native updates bypass callbacks.
- DB migrations require data checks/backfills when changing constraints.
- Never assume every loaded managed entity is valid for a new business operation.

If a use case needs validation on externally ingested data, validate at ingestion and enforce DB constraints for invariants the database can uphold.

## 22. Performance: Validation Is Not Free

When a transaction flushes many entities, JPA validation can run many times along the event path. Costs can come from:

- Reflection/metadata lookups (usually cached by providers).
- Object graph traversal with `@Valid`.
- Class-level/custom validators.
- Message interpolation.
- Custom validation logic calling DB/network.
- Complex constraint groups/sequences.
- Validating thousands of child records in batch imports.

### 22.1. Batch Processing

Example importing 20,000 `OrderLine` entities:

~~~java
@Transactional
public void importLines(List<LineInput> inputs) {
    int count = 0;

    for (LineInput input : inputs) {
        entityManager.persist(toOrderLine(input));

        if (++count % 50 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

This pattern bounds persistence context size, yet **does not solve batch transaction errors**: one invalid entity mid-batch can roll back the whole transaction; Hibernate/JDBC errors must be treated as unit-of-work failures. If the app must skip bad rows while committing valid rows, validate/partition data beforehand and use separate transactions/chunks, never continuing a Session after a failed flush.

### 22.2. Avoid Validators Querying the DB Per Row

A custom validator calling:

~~~java
repository.existsBySku(value.getSku());
~~~

on every row causes N+1 database round trips and race conditions. Usually you can optimize by validating input structure first, doing batch lookups in the service, and letting DB constraints enforce uniqueness.

### 22.3. Do Not Turn Off Validation to Optimize Before Measuring

If flush is slow, the root cause may be JDBC batching, indexes, locks, association fetching, or SQL execution rather than validation. Use profiling/metrics to measure actual cost. Disabling all JPA lifecycle validation may speed up a benchmark while sacrificing correctness across write paths.

## 23. Common Errors and Diagnosis

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| `@NotBlank` does not block insert | Missing provider, validation mode `NONE`, unselected group, or non-ORM write | Check provider/mode/groups and integration test |
| No error immediately after `persist()` | Validation can happen at flush/commit | Force flush in tests or observe transaction boundary |
| Entity not dirty so `@PreUpdate` did not run | Hibernate saw no need to UPDATE row | Validate in service if command must always be checked |
| Collection modified yet owner not validated | Collection DML does not always trigger owner `PRE_UPDATE` | Validate aggregate explicitly when modifying association |
| `OnConfirm` constraint skipped on update | Pre-update defaults to `Default` only | Call `validator.validate(entity, OnConfirm.class)` at transition |
| Draft cannot be edited due to missing `confirmedAt` | `OnConfirm` added to all pre-updates | Redesign groups per state/use case |
| Invalid child missed by parent validation | Missing `@Valid` or child not in validation graph | Add `@Valid` intentionally, check cascades |
| Child persisted yet parent `@Valid` missed it | JPA cascade and Bean Validation cascade differ | Configure both cascades explicitly |
| Error surfaces at commit, not inside method | Hibernate flushes at transaction boundary | Catch outside proxy / validate early if needed |
| DB unique violation despite valid `@Email` | `@Email` checks format, not uniqueness | DB `UNIQUE` constraint |
| Caught wrong Bean Validation exception type | Confusing `jakarta.validation` vs. `org.hibernate.exception` | Distinguish class packages |
| `noRollbackFor` yet transaction rolls back | DB/Hibernate already marked rollback-only after SQL failure | Do not continue failed Session |
| Bulk HQL/native UPDATE saves malformed data | Bypasses per-entity callbacks | Pre-validate, DB constraints, or use managed updates |
| Entity updates slow due to large `@Valid` graph | Expensive cascaded validation/custom validators | Audit graph, groups, profile, and aggregate design |
| One bad item in batch rolls back all | Shared transaction and failed flush | Pre-validate/chunk, use separate contract-defined transactions |
| Validate-on-load does not happen | JPA does not validate `SELECT`/`find` by default | Check data in use cases or migrations |
| `@NotNull` on generated ID causes create failure | Checking generated field too early/wrong group | Do not place ID invariant at wrong timing |
| Constraint annotation missing from generated schema | DDL integration/provider did not generate desired constraint | Write explicit DB migrations |
| `@Validated` Spring controller works yet JPA does not | Two separate integration points | Check JPA validation mode/provider separately |

Never fix these issues by immediately turning off validation. First identify which object is being validated, which group is active, which event fired, and which layer threw the exception.

## 24. Testing Lifecycle Validation on a Real Database

A unit test calling `validator.validate(order)` proves Bean Validation annotations work, yet **does not prove JPA auto-triggers validation at flush**. To verify integration, run tests against real Hibernate/JPA.

### 24.1. Testing Pre-Persist

~~~java
@DataJpaTest
class OrderValidationIntegrationTest {

    @PersistenceContext
    EntityManager em;

    @Test
    void invalid_email_is_rejected_before_insert() {
        PurchaseOrder order = PurchaseOrder.testDraft(
                "Alice",
                "not-an-email"
        );

        assertThrows(
            jakarta.validation.ConstraintViolationException.class,
            () -> {
                em.persist(order);
                em.flush();
            }
        );
    }
}
~~~

`PurchaseOrder.testDraft` is an assumed test factory ensuring other fields are valid so the test fails solely due to email. With `IDENTITY`, failure may occur at `persist`, so wrap both `persist` and `flush` in the lambda to stay independent of ID generation timing.

`@DataJpaTest` comes from Spring Boot Test, `@PersistenceContext` from Jakarta Persistence, and `@Test` from JUnit Jupiter.

### 24.2. Testing Pre-Update

~~~java
@Test
void blank_customer_name_is_rejected_on_update() {
    PurchaseOrder order =
            em.find(PurchaseOrder.class, existingOrderId);

    order.changeCustomerName("   ");

    assertThrows(
        jakarta.validation.ConstraintViolationException.class,
        em::flush
    );
}
~~~

Test setup must ensure `existingOrderId` exists and the entity is managed. A separate transaction between fixture setup and update may be needed to isolate events. If a prior failure made the persistence context rollback-only, do not reuse that context for further assertions.

### 24.3. Testing Bulk Update Bypass

~~~java
@Test
void bulk_update_bypasses_entity_validation() {
    int changed = em.createQuery(
            "update PurchaseOrder o " +
            "set o.customerEmail = :email " +
            "where o.id = :id"
        )
        .setParameter("email", "invalid")
        .setParameter("id", existingOrderId)
        .executeUpdate();

    assertEquals(1, changed);
}
~~~

This assumes the DB has no `CHECK` constraint on email format. The outcome does not prove the DB accepts arbitrary data; another DB constraint could still reject SQL. The test demonstrates that **bulk HQL does not iterate each entity to run Jakarta Bean Validation callbacks**.

### 24.4. Testing Custom Groups

~~~java
@Test
void confirm_group_rejects_missing_confirmation_data() {
    PurchaseOrder order = validDraft();

    Set<ConstraintViolation<PurchaseOrder>> violations =
            validator.validate(order, OnConfirm.class);

    assertFalse(violations.isEmpty());
}
~~~

The test requires a field constrained by `OnConfirm`; do not assume `Default` yields the same result.

### 24.5. Testing Spring Transaction Rollback

For a `@Transactional` service, invoke it from a non-transactional test or use an independent transaction, trigger a failure, and inspect the DB via a fresh `EntityManager`/transaction. If the test method itself is `@Transactional` and rolls back at the end, it can mask a bug where the service committed prematurely. Explicitly control test transaction boundaries to verify commits/rollbacks.

### 24.6. Cases to Cover

1. Invalid new entity at pre-persist.
2. Invalid dirty managed entity at pre-update.
3. No UPDATE when entity is not dirty.
4. Invalid cascaded child via `@Valid`.
5. Properly configured `OnCreate`/`OnUpdate` validation groups.
6. Pre-remove does not validate `Default` by default.
7. `OnConfirm` runs only at the intended transition.
8. Exception carries expected `ConstraintViolation` set and property paths.
9. Transaction rolls back, leaving no invalid row in DB.
10. Bulk/native writes bypass entity validation.
11. Legacy malformed data can still load via JPA.
12. DB constraints still block invalid uniqueness/FK when Bean Validation is insufficient.
13. Lazy associations do not trigger unexpected N+1 during cascaded validation.
14. When `@PrePersist` populates timestamps, state validates properly.
15. Jakarta Validation/provider namespaces align in CI/runtime.

## 25. Workflow for Designing Entity Validation

A pragmatic approach when modeling in Hibernate:

1. **State entity invariants clearly.** E.g., `customerName` non-blank, `quantity` positive, `amount` non-negative.
2. **Put constraints on the right model layer.** Request DTO rules differ from persistent entity invariants and transition-specific rules.
3. **Prefer built-in annotations first.** `@NotBlank`, `@NotNull`, `@Size`, `@Positive`, `@Digits`, `@Email`.
4. **Use custom constraints for cross-field rules**, avoiding side effects and DB queries inside validators.
5. **Group by real lifecycle needs.** `Default` for always-true invariants, custom groups for create/update/confirm when needed.
6. **Configure pre-persist/pre-update/pre-remove explicitly**, remembering not to drop `Default` when adding custom groups.
7. **Use `@Valid` intentionally** to validate related graphs; distinguish it from JPA cascades.
8. **Enable the right provider/validation mode**, with integration tests confirming auto-validation.
9. **Do not rely on validation-on-update for non-dirty commands**, collection-only changes, or bulk SQL.
10. **Validate transitions at the service boundary** when business requires immediate checks regardless of flush.
11. **Keep DB constraints for invariants needing atomicity**, especially `NOT NULL`, `UNIQUE`, `FK`, and feasible `CHECK`s.
12. **Let exceptions exit the transaction boundary** to roll back; never continue a Session after an ORM failure.
13. **Distinguish Bean Validation vs. DB constraint exceptions** when mapping to HTTP/domain errors.
14. **Monitor performance** of cascaded validation and custom validators in batch workloads.
15. **Test against the real DBMS** and non-ORM write paths, not solely `validator.validate`.

## 26. Self-Check Exercises

### Exercise 1 — Validation Timing

A service calls `em.persist(order)` and returns without calling flush. The email is invalid. Can you conclude the exception must be thrown right at `persist`? Why can an `IDENTITY` generator alter timing?

### Exercise 2 — Pre-Update

A managed entity has a setter called with its current value. Hibernate emits no UPDATE. Can you rely on pre-update validation to validate that command?

### Exercise 3 — Default Group

Constraint:

~~~java
@NotNull(groups = OnConfirm.class)
private Instant confirmedAt;
~~~

Why might default pre-update validation skip checking this constraint? How do you validate on the `DRAFT → CONFIRMED` transition?

### Exercise 4 — Lifecycle Groups

A persistence unit needs pre-persist to check `Default` and `OnCreate`; pre-update to check `Default` and `OnUpdate`; and pre-remove not to validate. Write the corresponding properties and identify which value is the default.

### Exercise 5 — `@Valid` vs. Cascade Persist

`Order` holds `List<OrderLine>`. Why does `cascade = CascadeType.PERSIST` not mean parent validation traverses all child lines? Why does `@Valid` not automatically INSERT children?

### Exercise 6 — Group Conversion

When validating `Order` under `Default`, `Lines` must validate under `LineChecks`. Which annotation converts groups at the association boundary, and which cascade annotation must accompany it?

### Exercise 7 — Checked vs. Runtime Exception

Is `jakarta.validation.ConstraintViolationException` checked or runtime? If it escapes a `@Transactional` service under Spring defaults, how is the transaction handled?

### Exercise 8 — Two Exceptions with the Same Name

Explain the difference between:

~~~text
jakarta.validation.ConstraintViolationException
org.hibernate.exception.ConstraintViolationException
~~~

In a Spring repository, what exception may DB errors be translated into?

### Exercise 9 — Unique Email

Two concurrent requests check that an email does not exist using a custom validator and then both insert. Why can duplicates still occur? Which constraint must exist in the DB?

### Exercise 10 — Bulk Update

Why can `update PurchaseOrder o set o.customerEmail = :email` save an invalid email even though the entity field has `@Email`?

### Exercise 11 — Collection Update

An invalid `OrderLine` is added to the collection without changing any `PurchaseOrder` field. Is parent pre-update validation guaranteed to run? Suggest a clearer way to validate the aggregate.

### Exercise 12 — Spring MVC and JPA

A controller uses `@Valid @RequestBody` so invalid request DTOs are rejected. Does a batch job writing entities via `EntityManager` automatically go through controller validation? Which mechanism can guard the ORM write?

### Exercise 13 — Callbacks

A `@PrePersist` callback sets `createdAt = Instant.now()` if null. What does `@NotNull` on `createdAt` ensure? Why avoid network I/O inside callbacks?

### Exercise 14 — Transactions After Errors

A flush throws `ConstraintViolationException`. Should you catch it, fix the field, and flush again in the same Hibernate `Session`? Describe the right transaction boundary.

### Exercise 15 — Test Coverage

Why does a unit test calling `validator.validate(order)` not prove the ORM actually enabled lifecycle validation? Outline an integration test proving invalid orders are not inserted.

**Hints:** (1) may happen at flush/commit or early due to `IDENTITY`; (2) no; (3) `OnConfirm` is not in `Default`; validate the group at transition; (4) configure pre-persist and pre-update groups, pre-remove empty by default; (5) JPA cascade and Bean Validation cascade are separate; (6) `@ConvertGroup` pairs with `@Valid`; (7) runtime, rolls back by default; (8) Java object validation vs. DB integrity violation; (9) race condition, DB `UNIQUE`; (10) bulk update bypasses per-entity validation; (11) no, validate aggregate in service; (12) no, JPA lifecycle validation; (13) timestamp and flush-phase side effects; (14) roll back, fresh context; (15) run persist + flush with a real provider.

## 27. References

- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/): constraints, groups, cascaded validation, `Validator`, and `ConstraintViolation`.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): entity lifecycle events, automatic Bean Validation integration, validation modes, and group properties.
- [Hibernate Validator Reference Guide](https://docs.jboss.org/hibernate/validator/8.0/reference/en-US/html_single/): built-in constraints, custom validators, group sequences, group conversion, JPA integration, and metadata.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): persistence context, lifecycle events, flushing, bulk updates, and constraint handling.
- [Spring Framework Reference — Validation](https://docs.spring.io/spring-framework/reference/core/validation/beanvalidation.html): Bean Validation integration in Spring.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, rollback rules, and transaction boundaries.
- [Spring Boot Reference — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html): auto-configuration of the Bean Validation provider and method validation.

**Conclusion:** Jakarta Bean Validation lets you declare and enforce rules on Java entities; Hibernate ORM can automatically trigger constraints on **pre-persist** and **pre-update** events (defaulting to the `Default` group), while **pre-remove** validates no group by default. Validation typically binds to **flush/persistence actions**, rather than setters or `persist()` at a fixed line. When rules vary by business state, select groups and service-level validation deliberately, use `@Valid` to cascade checks across object graphs while remembering it differs from `CascadeType.PERSIST`. Data still needs DB constraints and safe transaction handling because bulk/native SQL, external writers, or concurrent updates can bypass entity validation. When Bean Validation fails at flush, roll back the transaction and never reuse the failed Hibernate `Session`; report violations clearly to callers and retry in a fresh unit of work once the data is corrected.
