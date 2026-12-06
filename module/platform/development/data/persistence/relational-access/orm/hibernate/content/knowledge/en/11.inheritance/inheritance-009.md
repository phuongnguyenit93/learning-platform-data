# Choosing Object Composition Over Inheritance When Business Relationships Do Not Fit

## 1. The Design Problem: Using Inheritance Just Because of a Few Shared Attributes?

In Hibernate ORM, an entity hierarchy can be mapped to a database using `@Inheritance`, `@MappedSuperclass`, or provider-specific mechanisms. That capability does not mean **every relationship between two business concepts should use `extends`**.

For instance, an e-commerce system has customers, sellers, and moderators. All three have an email, display name, and login password. A tempting design is:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Account { /* id, email, passwordHash */ }

@Entity
public class Customer extends Account { /* ... */ }

@Entity
public class Seller extends Account { /* ... */ }

@Entity
public class Moderator extends Account { /* ... */ }
```

Yet if the same account buys goods, sells goods, and is later granted moderation privileges, this hierarchy poses a hard question: **can an object “change classes” from `Customer` to `Seller` when business data changes?** In standard JPA models, entity type is determined by mapping/class/discriminator; updating a field neither turns a `Customer` instance into a `Seller` instance nor lets it be both subtypes simultaneously.

A more suitable design might be:

```text
                      Account
                         │
                         │ has
                         ▼
                    RoleAssignment
                     ├── CUSTOMER
                     ├── SELLER
                     └── MODERATOR

One Account can hold multiple roles simultaneously;
granting/revoking a role does not change the Account entity type.
```

That is **object composition**: an object's structure and behavior are formed from the components it owns or references. In Java design, composition commonly expresses **HAS-A**, **USES-A**, **PLAYS-A-ROLE**, or **IS-CONFIGURED-BY** relationships. Inheritance fits only when there is a true, stable, substitutable **IS-A** relationship.

This lesson focuses on recognizing when a Hibernate hierarchy misrepresents the domain, alternatives using `@Embedded`, associations, and delegation, and how to safeguard identity, transactions, cascades, and queries after moving to composition.

## 2. How Do IS-A and HAS-A Differ?

Class inheritance:

```java
class SpecialOrder extends Order {}
```

implies `SpecialOrder` **is an** `Order` and can be used wherever an `Order` is expected under the parent class's contract.

Composition:

```java
class Order {
    private DeliveryMethod deliveryMethod;
}
```

implies `Order` **has a** delivery method. `DeliveryMethod` is not a subtype of Order, and changing the delivery method does not require changing the nature of the `Order` entity.

| Question | Favors Inheritance | Favors Composition |
|---|---|---|
| Is “X is a Y” true in domain language? | Yes, not merely due to shared fields | X merely has / plays the role of / uses Y |
| Can X substitute for Y without breaking invariants? | Yes, under behavioral contracts | Behavior depends on configuration or collaborating objects |
| Does an object's role/type change during its lifecycle? | Rarely; type represents stable identity | Frequently changes, toggles, or coexists |
| Can multiple traits combine simultaneously? | A single fixed subtype branch suffices | Multiple independent roles, policies, and options |
| Are polymorphic queries across subtypes sharing a domain identity needed? | Yes | Can query owners or components via relationships |
| Do they merely share a few fields or a piece of code? | **Not enough** reason to use `extends` | Use value objects, components, services, or utilities |
| Can the component be shared across multiple owners? | Rarely makes sense as a subtype | Association to a shared reference entity |

Test these two questions:

> “Is a paid invoice **a different kind of invoice**, or **an invoice in a paid state**?”

> “Is a product shipped via carrier A **a subtype of Product**, or does it **have a shipping configuration/carrier**?”

Ordinarily, state and configuration should be attributes or associated objects of an entity, unless the domain truly defines immutable entity kinds with distinct invariants and lifecycles.

## 3. Substitutability Matters More Than Code Reuse

The Liskov Substitution Principle (LSP) emphasizes that a subtype instance must be usable wherever its supertype is expected without violating contract expectations.

An ill-fitting example:

```java
abstract class Payment {
    abstract void capture();
}

class CashOnDeliveryPayment extends Payment {
    @Override
    void capture() {
        throw new UnsupportedOperationException(
                "COD is not captured through a payment gateway");
    }
}
```

If business logic promises every `Payment.capture()` processes capture, this subtype breaks the contract. Placing `CashOnDeliveryPayment` into the hierarchy just because both “relate to payments” leaves the shared API without a consistent meaning.

A payment transaction can instead be modeled as one `Payment` entity with state and a **processing method** chosen from an appropriate component/policy:

```text
Payment (entity: id, amount, state, methodCode)
    │
    ├── PaymentMethod/Provider configuration
    │       ├── CARD
    │       ├── BANK_TRANSFER
    │       └── CASH_ON_DELIVERY
    │
    └── Application service selects the valid processor
             ├── CardProcessor
             ├── BankTransferProcessor
             └── CashOnDeliveryProcessor
```

If methods genuinely have distinct contracts, use precise interfaces such as `OnlineCapturablePaymentMethod`, `RefundablePaymentMethod`, or separate the `captureOnlinePayment` command from `markCashCollected`. Composition does not mean creating one giant interface containing operations invalid for some components.

### A Sign of Poor Design

When subclasses must override methods solely to throw `UnsupportedOperationException`, code constantly checks `instanceof` to avoid errors, or callers downcast to subtypes before invoking business logic, re-examine the IS-A relationship. The parent may describe an overly broad concept, or the traits may actually be composable roles/policies.

## 4. What Costs Does Entity Inheritance Carry in Hibernate?

Hibernate supports several inheritance mapping strategies, each affecting schemas and SQL differently:

| Strategy | Relational Structure | Benefits | Trade-offs When Hierarchy Fits Poorly |
|---|---|---|---|
| `SINGLE_TABLE` | One table for the whole hierarchy, usually with a discriminator | Simple polymorphic queries; no subtype joins needed | Many subtype-specific columns; complex nullability/constraints |
| `JOINED` | Root table plus separate tables per subtype; linked by ID | Normalized specific fields | Subtype/polymorphic queries involve joins; switching entity types is awkward |
| `TABLE_PER_CLASS` | Each concrete subtype has its own table | Clean separate columns per subtype | Polymorphic queries may need UNION; harder identity generation and hierarchy-wide FKs |
| `@MappedSuperclass` | Copies field mappings down to child entity tables; creates no root entity | Reuses mappings for shared fields | No polymorphic entity queries against mapped superclass; still Java inheritance |

Example:

```java
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;

@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "document_kind")
public abstract class Document {
    @Id
    @GeneratedValue
    private Long id;

    private String title;
}

@Entity
public class Report extends Document {
    private String reportingPeriod;
}

@Entity
public class Letter extends Document {
    private String recipient;
}
```

A query `select d from Document d` can return both `Report` and `Letter` with runtime types resolved from mapping/discriminator. This makes sense **if a report truly is a document and a letter truly is a document**, sharing an identity/lifecycle contract.

Yet building a hierarchy merely because `Customer`, `Partner`, and `Staff` all have an `email` field forces every role-related business change to be solved at the entity-type, discriminator, or migration level. That cost brings no value when the domain only needs one Account with multiple roles.

### 4.1. @MappedSuperclass Is Not Automatically a Valid Domain Relationship

A base class:

```java
import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.Version;

@MappedSuperclass
public abstract class AuditedEntity {
    @Column(name = "created_by", updatable = false)
    protected String createdBy;

    @Version
    protected Long version;
}
```

helps reuse shared mappings across multiple entities. Still, `AuditedEntity` is not itself an entity with a table/ID for polymorphic querying, and `extends AuditedEntity` does not turn those entities into one unified business concept.

When only reusing `createdBy`, `createdAt`, or audit fields, consider an embedded `AuditInfo` component or listener as needed. Choose `@MappedSuperclass` deliberately to share **technical mappings**, without mistaking it for proof of a domain IS-A relationship.

### 4.2. Entity Type Is Not Like a Mutable Status

In entity inheritance, the discriminator or subtype table represents the **entity type**. A record already persisted as one subtype normally cannot “change runtime class” via `setStatus()`. Switching subtypes may require deleting/creating entities and updating discriminators and subtype data through complex migrations, impacting FKs, caches, cascades, and ID semantics.

If status changes over time, modeling state inside the entity reflects the domain far better.

## 5. Core Case Study: Do Not Turn Invoice States into Subclasses

Consider an invoice progressing through `DRAFT → ISSUED → PAID`, and occasionally `CANCELLED`. An ill-suited design:

```java
// Anti-pattern example:
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Invoice { /* ... */ }

@Entity
public class DraftInvoice extends Invoice { /* ... */ }

@Entity
public class IssuedInvoice extends Invoice { /* ... */ }

@Entity
public class PaidInvoice extends Invoice { /* ... */ }
```

Problems:

- An invoice keeps the same document number and identity throughout its lifecycle; it **does not become a new entity** on every status transition.
- Querying `Invoice` must traverse the hierarchy even though those classes represent only a status axis.
- Transitioning state on the same managed entity cannot change its Java class from `DraftInvoice` to `PaidInvoice`.
- Foreign keys pointing to invoices and audit trails become painful if the application must delete the old subtype and create a new one.
- Adding `OVERDUE` or `PARTIALLY_PAID` bloats the hierarchy.

### 5.1. Modeling with One Entity and a Status

Illustrative PostgreSQL DDL:

```sql
CREATE TABLE invoices (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    invoice_no VARCHAR(40) NOT NULL UNIQUE,
    total_amount NUMERIC(19, 2) NOT NULL,
    currency_code VARCHAR(3) NOT NULL,
    status VARCHAR(20) NOT NULL,
    version BIGINT NOT NULL DEFAULT 0,
    CONSTRAINT ck_invoice_total_nonnegative
        CHECK (total_amount >= 0),
    CONSTRAINT ck_invoice_status
        CHECK (status IN ('DRAFT', 'ISSUED', 'PAID', 'CANCELLED'))
);
```

Mapping:

```java
package com.example.billing.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

public enum InvoiceStatus {
    DRAFT, ISSUED, PAID, CANCELLED
}

@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "invoice_no", nullable = false,
            unique = true, length = 40)
    private String invoiceNo;

    @Column(name = "total_amount", nullable = false,
            precision = 19, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "currency_code", nullable = false, length = 3)
    private String currencyCode;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private InvoiceStatus status;

    @Version
    private Long version;

    protected Invoice() {}

    public Invoice(String invoiceNo, BigDecimal totalAmount,
                   String currencyCode) {
        if (invoiceNo == null || invoiceNo.isBlank()
                || totalAmount == null || totalAmount.signum() < 0
                || currencyCode == null || currencyCode.length() != 3) {
            throw new IllegalArgumentException(
                    "Invalid invoice details");
        }
        this.invoiceNo = invoiceNo;
        this.totalAmount = totalAmount;
        this.currencyCode = currencyCode;
        this.status = InvoiceStatus.DRAFT;
    }

    public Long getId() { return id; }
    public InvoiceStatus getStatus() { return status; }
    public Long getVersion() { return version; }

    public void issue() {
        if (status != InvoiceStatus.DRAFT) {
            throw new IllegalStateException(
                    "Only draft invoices can be issued");
        }
        status = InvoiceStatus.ISSUED;
    }

    public void markPaid() {
        if (status != InvoiceStatus.ISSUED) {
            throw new IllegalStateException(
                    "Only issued invoices can be paid");
        }
        status = InvoiceStatus.PAID;
    }

    public void cancel() {
        if (status != InvoiceStatus.DRAFT
                && status != InvoiceStatus.ISSUED) {
            throw new IllegalStateException(
                    "Cannot cancel invoice in current state");
        }
        status = InvoiceStatus.CANCELLED;
    }
}
```

The classes/enums above belong to an illustrative package; in real Java projects, public `InvoiceStatus` and `Invoice` must reside in separate files with matching names. Using an enum with `@Enumerated(EnumType.STRING)` keeps database values readable; renaming enum constants requires a matching migration.

In a transaction:

```java
import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

@Transactional
public void payInvoice(Long invoiceId) {
    Invoice invoice = entityManager.find(Invoice.class, invoiceId);
    if (invoice == null) {
        throw new IllegalArgumentException("Invoice not found");
    }
    invoice.markPaid();
    // Entity retains its id and runtime class Invoice.
    // Hibernate dirty checking → UPDATE status, version on flush/commit.
}
```

One entity keeps the same `id` throughout its lifecycle, and `@Version` detects conflicts when two transactions update the same invoice concurrently. The database still requires suitable constraints/invariants; if multiple write paths bypass methods, Java's `markPaid()` alone cannot protect changes from native SQL, bulk updates, or external systems.

### 5.2. What If States Have Distinctly Different Behaviors?

You can still use **composition with policy/state objects**:

```java
public interface InvoiceActionPolicy {
    boolean canCancel();
    boolean canAcceptPayment();
}

public final class IssuedInvoicePolicy implements InvoiceActionPolicy {
    @Override
    public boolean canCancel() { return true; }

    @Override
    public boolean canAcceptPayment() { return true; }
}

public final class PaidInvoicePolicy implements InvoiceActionPolicy {
    @Override
    public boolean canCancel() { return false; }

    @Override
    public boolean canAcceptPayment() { return false; }
}
```

These are **regular Java behavior objects**, not necessarily `@Entity` classes. A service can select the policy from the stored `InvoiceStatus`. The system avoids creating Hibernate subclasses for each status while keeping complex per-state logic cleanly organized.

Do not hold an arbitrary Java policy reference in a persistent entity field expecting Hibernate to map it automatically. If holding a runtime handler field on the object, mark it `@Transient` where appropriate or let the service/domain layer resolve the policy from persisted state.

## 6. What Forms Does Composition Take in Hibernate?

“Composition” in object-oriented design does not correspond to a single ORM annotation. A component may be embedded as a value, be a dependent entity, be a shared entity, or be an unpersisted service object.

| Domain Relationship | Representation | When Appropriate | Ownership/Lifecycle |
|---|---|---|---|
| Owner **has one value** | `@Embedded` + `@Embeddable` | Address, date range, monetary amount, small config | Value lives with owner; usually has no separate ID |
| Owner **has multiple values** | `@ElementCollection` | Tag list, a few phone numbers | Elements belong to owner; no separate entity identity |
| Owner **has dependent entities** | `@OneToOne` or `@OneToMany` | Supplementary profile, order lines, approval record with ID | Evaluate cascade/orphanRemoval per domain |
| Entity **references shared entity** | `@ManyToOne`, `@ManyToMany` | Currency, role, category, supplier | Do not cascade remove arbitrarily to shared entities |
| Owner **uses varying behavior** | Java interface + strategy/delegation | Pricing, notifications, payment via providers | Created and owned by service/container; not necessarily mapped |
| Only want to share fields/mappings | `@MappedSuperclass` or embedded component | Audit fields, metadata | Technical choice; not a domain subtype by itself |

When saying “favor composition,” clarify **whether the component has its own identity and lifecycle**, whether it is shared across multiple parents, and whether Hibernate should manage it as an entity or simply as a value object.

## 7. @Embeddable: Extracting Values Without Creating an Entity Hierarchy

Suppose an account needs to store a billing address. `Address` is not a kind of `Account`; an Account **has an** Address.

```java
package com.example.accounts.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class PostalAddress {
    @Column(name = "street", nullable = false)
    private String street;

    @Column(name = "city", nullable = false)
    private String city;

    @Column(name = "postal_code")
    private String postalCode;

    protected PostalAddress() {}

    public PostalAddress(String street, String city,
                         String postalCode) {
        if (street == null || street.isBlank()
                || city == null || city.isBlank()) {
            throw new IllegalArgumentException("Invalid address");
        }
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
}
```

Owner:

```java
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class CustomerAccount {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private PostalAddress billingAddress;

    protected CustomerAccount() {}

    public CustomerAccount(PostalAddress billingAddress) {
        this.billingAddress = billingAddress;
    }

    public void changeBillingAddress(PostalAddress newAddress) {
        this.billingAddress = newAddress;
    }
}
```

In basic mappings, the fields of `PostalAddress` are stored as columns on the `CustomerAccount` table. If the same entity has two addresses (billing/shipping), use `@AttributeOverride(s)` to avoid column name collisions. `@Embeddable` does not automatically create a separate table.

Embedded values normally **have no independent database identity**. Two owners sharing an identical address still hold two distinct sets of values belonging to two owners. When changing an address, the application can replace the entire `PostalAddress`; the owner's dirty checking handles the update within the transaction.

### When Not to Use @Embedded

If an address:

- Has an ID referenced by multiple entities;
- Has its own verification workflow, history, and edit permissions;
- Requires independent pagination, searching, and administration;
- Has a lifecycle independent of the owner;

then `Address` may need to be a separate entity. Conversely, a shipping address snapshot on an order should typically be a value object so it preserves the exact address at placement time rather than dynamically linking to the customer's current address.

### “Immutable” Value Objects and Hibernate

An `@Embeddable` can expose an API without public setters and be replaced with a new instance. However, in traditional JPA mappings, the provider still needs a way to instantiate/populate fields; do not blindly make a `final class` with all `final` fields assuming every Hibernate version handles it. Some Hibernate versions support record embeddables, though support depends on version/mapping and does not make records suitable as `@Entity`.

## 8. Associations: Components with Their Own Identity

An order can link to a centrally managed **delivery method**:

```text
Order
  ├── id
  ├── status
  └── deliveryMethodId ───► DeliveryMethod
                               ├── id
                               ├── code
                               └── displayName
```

If `DeliveryMethod` is shared reference data across many orders, `@ManyToOne` fits far better than creating subtypes `ExpressOrder`, `StandardOrder`, `PickupOrder`:

```java
@Entity
@Table(name = "delivery_methods")
public class DeliveryMethod {
    @Id
    private String code;

    @Column(nullable = false)
    private String displayName;

    protected DeliveryMethod() {}

    public String getCode() { return code; }
}
```

```java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "delivery_method_code", nullable = false)
    private DeliveryMethod deliveryMethod;

    protected Order() {}

    public void chooseDeliveryMethod(DeliveryMethod method) {
        if (method == null) {
            throw new IllegalArgumentException("Missing delivery method");
        }
        this.deliveryMethod = method;
    }
}
```

General DDL:

```sql
CREATE TABLE delivery_methods (
    code VARCHAR(30) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    delivery_method_code VARCHAR(30) NOT NULL,
    CONSTRAINT fk_orders_delivery_method
        FOREIGN KEY (delivery_method_code)
        REFERENCES delivery_methods(code)
);
```

Each order can switch to another method by updating the FK in a transaction; the runtime type of `Order` never changes. New delivery methods can be added as configuration data when shared processing rules already support them. If specialized fee algorithms arise, pair them with appropriate policies/services instead of adding Order subtypes per carrier.

**Do not place `CascadeType.REMOVE`/`ALL` on `Order.deliveryMethod` just because you want Hibernate to “save everything”**: `DeliveryMethod` is a shared entity; deleting one Order must not delete a delivery method still used by other Orders.

### Truly Dependent Entities: @OneToOne and orphanRemoval

When a component has an ID/lifecycle dependent on the owner, `@OneToOne(cascade = ..., orphanRemoval = true)` can make sense. For example, `Account` has `AccountProfile`, where the profile exists only while the account exists.

```java
@Entity
public class AccountProfile {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false)
    private String displayName;

    protected AccountProfile() {}

    public AccountProfile(String displayName) {
        this.displayName = displayName;
    }
}
```

```java
@Entity
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToOne(cascade = CascadeType.ALL, orphanRemoval = true)
    @JoinColumn(name = "profile_id", unique = true)
    private AccountProfile profile;

    protected Account() {}

    public void replaceProfile(AccountProfile newProfile) {
        this.profile = newProfile;
    }
}
```

This snippet illustrates a one-to-one association and dependent lifecycle; in practice, decide FK placement (owner or profile), nullability, and SQL ordering when replacing profiles under a unique constraint. `orphanRemoval=true` means the old profile can be deleted when replaced; use it only if the profile **truly belongs exclusively to the Account and must disappear when detached from its owner**.

If the profile may transfer to another owner or be shared, do not choose orphan removal as shown above. Design the relationship and lifecycle differently in that case.

## 9. Flexible Roles: Account with Multiple Roles Instead of Subtypes

Returning to the Account example: suppose a user can simultaneously buy and sell, and roles can be granted/revoked. Here, a role is a **dynamic attribute/relationship**, not a fixed subclass.

### 9.1. Simple Approach: Role Enum as a Value Set

If roles are a small, stable list without per-assignment metadata:

```java
public enum AccountRole {
    CUSTOMER, SELLER, MODERATOR
}
```

```java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String email;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(name = "account_roles",
            joinColumns = @JoinColumn(name = "account_id"))
    @Enumerated(EnumType.STRING)
    @Column(name = "role_code", nullable = false, length = 30)
    private Set<AccountRole> roles = new HashSet<>();

    protected Account() {}

    public void grant(AccountRole role) {
        roles.add(Objects.requireNonNull(role));
    }

    public void revoke(AccountRole role) {
        roles.remove(role);
    }
}
```

Assume imports for `java.util.HashSet`, `Set`, `Objects`, and the matching Jakarta annotations. DDL:

```sql
CREATE TABLE accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE account_roles (
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    role_code VARCHAR(30) NOT NULL,
    PRIMARY KEY (account_id, role_code)
);
```

One account can hold multiple roles. When a role is revoked, Hibernate updates the collection table within the transaction. This is a set of **values** attached to Account; individual role assignments have no separate entity ID in this simple model.

### 9.2. When Role Grants Carry Metadata: Associative Entity

If you need to know **who** granted the privilege, **when**, **until when**, or require approval, each grant has its own lifecycle. Switch to a `RoleAssignment` entity:

```text
Account (1)
    │
    └── RoleAssignment (N)
           ├── id
           ├── account_id → Account
           ├── role_code
           ├── granted_by
           ├── granted_at
           └── expires_at
```

DDL:

```sql
CREATE TABLE role_assignments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    account_id BIGINT NOT NULL REFERENCES accounts(id),
    role_code VARCHAR(30) NOT NULL,
    granted_by BIGINT NOT NULL,
    granted_at TIMESTAMP WITH TIME ZONE NOT NULL,
    expires_at TIMESTAMP WITH TIME ZONE,
    CONSTRAINT uq_account_current_role
        UNIQUE (account_id, role_code)
);
```

Entity:

```java
@Entity
@Table(name = "role_assignments")
public class RoleAssignment {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    @Enumerated(EnumType.STRING)
    @Column(name = "role_code", nullable = false, length = 30)
    private AccountRole role;

    @Column(name = "granted_by", nullable = false)
    private Long grantedBy;

    @Column(name = "granted_at", nullable = false)
    private Instant grantedAt;

    @Column(name = "expires_at")
    private Instant expiresAt;

    protected RoleAssignment() {}

    public RoleAssignment(Account account, AccountRole role,
                          Long grantedBy, Instant grantedAt) {
        this.account = Objects.requireNonNull(account);
        this.role = Objects.requireNonNull(role);
        this.grantedBy = Objects.requireNonNull(grantedBy);
        this.grantedAt = Objects.requireNonNull(grantedAt);
    }
}
```

This example assumes imports for `java.time.Instant`, `java.util.Objects`, Jakarta annotations, and an `Account` entity tailored to the association model (replacing the `roles` value collection with assignment relationships). **Do not map both models simultaneously onto the same tables just to “support both”**; they are two alternative designs.

If you need to keep grant/revocation history across multiple cycles of the same role, a unique constraint on `(account_id, role_code)` across all rows no longer fits: decide how to mark active assignments, use a separate history table, a status-filtered partial unique index, or another constraint suited to your database.

**Advantage of composition:** granting a new role does not require changing the runtime class or discriminator of Account. The `RoleAssignment` entity can be queried, checked for validity, and audited as needed while Account preserves a stable identity.

### 9.3. Authorization Is More Than Having a Role Record

Roles are inputs to authorization; having an `Account → RoleAssignment` relationship does not by itself block an HTTP request from accessing another user's resource. The security/service layer must verify active roles, object-level permissions, tenant scope, and account status. When a role is revoked in a transaction, already-issued caches/tokens may require a separate synchronization policy.

## 10. Composing Algorithms via Strategy and Delegation

Not every domain component needs to be stored as a table. A product with varying discount calculation policies can store persistent configuration in the entity while a standalone Java object executes the algorithm.

A multi-branch inheritance design bloats easily:

```text
Product
  ├── SeasonalDiscountProduct
  ├── LoyaltyDiscountProduct
  ├── CouponDiscountProduct
  └── NoDiscountProduct
```

If the same product has both a seasonal promotion and a coupon, a single-axis class hierarchy cannot naturally express combinable rules. If only the policy needs to change without altering the product's identity, subtypes are even more inconvenient.

### 10.1. Value Object Storing Configuration

```java
public enum DiscountKind {
    NONE, PERCENTAGE, FIXED_AMOUNT
}

@Embeddable
public class DiscountConfig {
    @Enumerated(EnumType.STRING)
    @Column(name = "discount_kind", nullable = false)
    private DiscountKind kind;

    @Column(name = "discount_value", precision = 19, scale = 2)
    private BigDecimal value;

    protected DiscountConfig() {}

    public DiscountConfig(DiscountKind kind, BigDecimal value) {
        this.kind = Objects.requireNonNull(kind);
        this.value = Objects.requireNonNull(value);
        if (value.signum() < 0
                || (kind == DiscountKind.PERCENTAGE
                    && value.compareTo(new BigDecimal("100")) > 0)) {
            throw new IllegalArgumentException(
                    "Invalid discount configuration");
        }
    }

    public DiscountKind getKind() { return kind; }
    public BigDecimal getValue() { return value; }
}
```

`DiscountConfig` is a value object belonging to a product or promotion, with no need to become a subtype of `Product`. The Java snippets assume imports for `BigDecimal`, `Objects`, and annotations.

### 10.2. Strategy Handling Behavior

```java
import java.math.BigDecimal;

public interface DiscountPolicy {
    BigDecimal apply(BigDecimal originalPrice, BigDecimal value);
}

public final class PercentageDiscount implements DiscountPolicy {
    @Override
    public BigDecimal apply(BigDecimal originalPrice,
                            BigDecimal value) {
        BigDecimal multiplier = BigDecimal.ONE.subtract(
                value.movePointLeft(2));
        return originalPrice.multiply(multiplier);
    }
}

public final class FixedAmountDiscount implements DiscountPolicy {
    @Override
    public BigDecimal apply(BigDecimal originalPrice,
                            BigDecimal value) {
        return originalPrice.subtract(value).max(BigDecimal.ZERO);
    }
}

public final class NoDiscount implements DiscountPolicy {
    @Override
    public BigDecimal apply(BigDecimal originalPrice,
                            BigDecimal value) {
        return originalPrice;
    }
}
```

Service selecting a strategy from persisted configuration:

```java
public final class PriceCalculator {
    private final Map<DiscountKind, DiscountPolicy> policies;

    public PriceCalculator() {
        this.policies = Map.of(
                DiscountKind.NONE, new NoDiscount(),
                DiscountKind.PERCENTAGE, new PercentageDiscount(),
                DiscountKind.FIXED_AMOUNT, new FixedAmountDiscount());
    }

    public BigDecimal calculate(BigDecimal original,
                                DiscountConfig config) {
        DiscountPolicy policy = policies.get(config.getKind());
        if (policy == null) {
            throw new IllegalArgumentException(
                    "Unsupported discount policy");
        }
        return policy.apply(original, config.getValue());
    }
}
```

This snippet assumes imports for `java.util.Map`, `BigDecimal`; monetary calculations require exact business rounding/currency rules. Dependency injection can be used instead of instantiating strategies directly with `new`.

Here, `PercentageDiscount`, `FixedAmountDiscount`, and `NoDiscount` **are valid Java polymorphism** under the `DiscountPolicy` interface; yet they are **not a JPA entity inheritance hierarchy**. Favoring composition does not mean eliminating all inheritance or interfaces; it places polymorphism at the right layer of responsibility.

If multiple policies can stack, the domain can persist a list of discount rules and use an ordered/conditional policy pipeline. Never create entity subclasses for every combination like `SeasonalAndCouponAndMemberDiscountProduct`.

### 10.3. Note the Persistence vs. Runtime Boundary

If an entity has a field:

```java
private DiscountPolicy discountPolicy;
```

Hibernate does not automatically know which column to persist a Java interface into. The standard approach is persisting `DiscountConfig` or an association to `DiscountRule @Entity`, and mapping that data to a Java policy in the service. If a field is used only at runtime, mark it `@Transient` or keep it out of the entity.

## 11. Business Signs to Avoid Entity Inheritance

### 11.1. One Object Holds Multiple Roles Simultaneously

An Account is simultaneously a buyer and a seller; an Employee is simultaneously a manager and a reviewer. Single inheritance `Buyer extends Account` and `Seller extends Account` cannot directly represent concurrent states. Use role assignments or capability relationships.

### 11.2. Type Is Selected as Configuration and Changes Frequently

An Order switches from standard shipping to express, a Product changes pricing plans, or an Invoice progresses through states. Keeping the same identity while updating data fields or associations makes far more sense than “changing class.”

### 11.3. Independent Traits Combine Together

A Product has a shipping type, tax category, discount policy, and warranty plan. Those four axes are orthogonal. Creating a subtype for every combination multiplies classes by the product of choices:

```text
4 shipping types × 3 tax categories × 5 discount plans
    = 60 potential subtype combinations
```

Composition models each axis as its own component or attribute, cutting class count and letting each policy change independently.

### 11.4. Subclasses Differ Only by a Boolean or a Few Fields

`PremiumCustomer extends Customer` solely because of `premium=true` is a signal to re-evaluate. If premium status can be granted, renewed, or expired, use a `Membership`/`Subscription` entity or value object. If PremiumCustomer is genuinely a distinct customer type with a permanent contract and separate lifecycle, inheritance may still fit; decide from the domain.

### 11.5. Callers Constantly Cast or Check `instanceof`

If everywhere in code looks like:

```java
if (order instanceof ExpressOrder) {
    // Retrieve carrier
} else if (order instanceof PickupOrder) {
    // Retrieve pickup store
}
```

and the branches merely distinguish delivery methods, the entity should probably hold a `DeliveryOption` and delegate processing to a strategy. If subtypes truly have different contracts, polymorphism via appropriate methods/interfaces works well; frequent `instanceof` checks are a warning sign to inspect, even if not absolute proof on their own.

### 11.6. Subclasses Exist Only to Share Columns

`Person`, `Company`, and `Warehouse` all have addresses yet share no IS-A relationship. Create a shared `PostalAddress @Embeddable` or `Address @Entity` depending on identity needs. Avoid placing all three under `AddressOwnerEntity` merely to reuse three fields.

## 12. When Is Inheritance Still the Right Choice?

Favoring composition **does not mean all entity inheritance is wrong**. A hierarchy is valuable when:

1. Subtypes are genuinely forms of the same entity concept, sharing an identity/lifecycle contract.
2. An object's runtime type remains stable after creation.
3. Polymorphic queries and relationships to the superclass are real requirements.
4. Subtype behavior adheres to the superclass contract.
5. Subtype count and attribute structures are relatively stable, and the database mapping strategy has acceptable cost.

For instance, an asset management system has `Asset` with subtypes `VehicleAsset`, `BuildingAsset`, and `EquipmentAsset`. If the business treats them as distinct asset kinds, each with its own metadata and valuation rules, fixed types, and reporting querying all Assets, Hibernate inheritance can fit well.

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Asset {
    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String assetCode;
}

@Entity
public class VehicleAsset extends Asset {
    private String vehicleIdentificationNumber;
}

@Entity
public class BuildingAsset extends Asset {
    private BigDecimal floorArea;
}
```

Here, `VehicleAsset` *is an* `Asset` with a stable identity. Still, if assets merely differ by “insurance configuration” or “operating unit,” those parts belong as associations/policies of Asset rather than sub-hierarchies for every combination.

### Inheritance and Composition Can Coexist

```text
Asset (@Inheritance JOINED)
  ├── VehicleAsset
  └── BuildingAsset

Each Asset:
  ├── has Owner (@ManyToOne)
  ├── has AuditInfo (@Embedded)
  ├── has MaintenanceRecords (@OneToMany)
  └── uses ValuationPolicy (Java service/strategy)
```

This is often the practical design: inheritance models only the **true taxonomy**, while relationships and mutable behavior are expressed through composition.

## 13. Hibernate Identity: Why Composition Preserves a More Stable Lifecycle

Hibernate uses an entity's identifier mapping to map database rows to managed objects in the persistence context. Within the same `Session`, Hibernate normally returns the same Java instance when retrieving the same entity type and ID. In an inheritance hierarchy, the runtime entity type is mapped via mapping/discriminator, participates in the persistence context, and appears in polymorphic queries.

When a business role or state changes:

```text
STATE VIA INHERITANCE:
  DraftInvoice(id=10)
          │ "paid"
          ▼
  PaidInvoice(id=10) ?   ← Java object/class cannot morph itself.

STATE VIA COMPOSITION:
  Invoice(id=10, status=DRAFT)
          │ markPaid() after valid checks
          ▼
  Invoice(id=10, status=PAID)
                          ← Same entity identity and class.
```

Similarly, an Account granted an extra role does not need the old Account deleted and a new subtype created, so FKs from Orders/Profiles/Messages to Account remain intact.

### Natural Keys and Business Attributes

A business may want to tie a seller role to a business registration number. Even as a business key, role changes should not alter Account's primary key. A stable surrogate `account_id` paired with `seller_profiles` or `role_assignments` tables lets seller data be attached as needed.

Never pick inheritance solely to group records sharing overlapping columns; establish identity and lifecycle first, then decide the class structure.

## 14. Composition Does Not Eliminate Cascade and Ownership Concerns

When splitting components into separate entities, define who owns the relationship and when components may be deleted.

| Relationship | Mapping Direction | Cascades Typically Considered | Risks If Misconfigured |
|---|---|---|---|
| Order has OrderLines living only inside the order | `@OneToMany(mappedBy=...)` + `@ManyToOne` on child | `PERSIST`, `REMOVE`/`orphanRemoval` if domain permits | Unintended child deletion, forgetting to update FK on owning side |
| Order references shared DeliveryMethod | `@ManyToOne` | Usually no cascade remove | Deleting shared method breaks other Orders |
| Account has exclusive Profile | `@OneToOne` | `PERSIST`, possibly `orphanRemoval` | Old profile deleted even if history/owner transfer is needed |
| Account has RoleAssignments | `@OneToMany` or direct child queries | Follows retention/revocation policy | Losing audit trail if assignments are physically deleted |
| Article tagged with shared Tags | `@ManyToMany` or associative entity | Avoid `REMOVE` toward Tag | Deleting Tags used by other Articles |
| Account has Address value | `@Embedded` | No independent entity cascade | Mutating shared address breaks historical snapshots |

**Owning side:** in bidirectional relationships, the side holding the FK or join table governs how Hibernate persists the link. For example, `OrderLine.order` owns the FK in `@OneToMany(mappedBy="order")`. When adding/removing children, helper methods should update both the parent collection and child reference so the in-memory graph stays consistent.

**Orphan removal:** use only if detaching a component from its owner genuinely means it must be deleted. If role assignments must preserve audit history, use `revokedAt`/active status rather than `orphanRemoval=true`.

### Example of Bidirectional Synchronization Helpers

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "order",
            cascade = CascadeType.PERSIST,
            orphanRemoval = true)
    private List<PurchaseLine> lines = new ArrayList<>();

    public void addLine(PurchaseLine line) {
        Objects.requireNonNull(line);
        lines.add(line);
        line.attachTo(this);
    }

    public void removeLine(PurchaseLine line) {
        if (lines.remove(line)) {
            line.detach();
        }
    }
}

@Entity
public class PurchaseLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    void attachTo(PurchaseOrder order) { this.order = order; }
    void detach() { this.order = null; }
}
```

The classes above are conceptual examples with imports omitted. With `orphanRemoval=true`, detaching a child from the parent triggers orphan deletion on flush even if Java's `order` field is temporarily null. Do not use the same helper to “unlink while keeping the row” when the FK is `NOT NULL`.

## 15. Fetch Plans: Composition Does Not Automatically Make SQL Faster

A `JOINED` hierarchy can produce joins to subtype tables, whereas composition produces joins to related entities when queries/fetches require them. Moving to composition makes the model more flexible, yet is not free in performance:

- `@ManyToOne` defaults to `EAGER` in JPA unless specified otherwise; too many eager associations can pull in unnecessary tables/SQL.
- Using `fetch = LAZY` on suitable associations defers loading, yet accessing many proxies in a loop can cause **N+1 queries**.
- `JOIN FETCH` helps when a specific relationship is needed, though fetching large collections or multiple collections at once can explode row counts.
- Passing entity graphs directly to a JSON serializer can cause the serializer to trigger lazy associations unintentionally.
- Second-level caching, batch fetching, and entity graphs are tuning tools after identifying the exact data needed.

Example query fetching orders and delivery method names for display:

```java
public record OrderListRow(
        Long id,
        String deliveryMethodName) {}
```

```java
List<OrderListRow> rows = em.createQuery(
        "select new com.example.read.OrderListRow(" +
        "  o.id, m.displayName) " +
        "from Order o join o.deliveryMethod m " +
        "order by o.id",
        OrderListRow.class)
        .setMaxResults(50)
        .getResultList();
```

Assume record `OrderListRow` lives in package `com.example.read` and entity mappings have the accessed fields. Constructor projections select only the two values needed for display instead of loading the entire graph of `Order`, `DeliveryMethod`, and other collections. Ensure proper indexes and deterministic pagination ordering.

### Do Not Use Inheritance to Dodge One Join

Some designs fold `DeliveryMethod` into subtypes of Order just to avoid an FK join. Yet query cost must be weighed against misrepresenting the domain: subtype explosion, complex migrations, difficulty changing roles/configurations, and difficulty reusing methods across orders.

If a few display values are read repeatedly, choose projections, read models, or controlled denormalization of an attribute. Do not distort domain ontology just to eliminate an unmeasured JOIN.

## 16. Transactions and Concurrency After Splitting Components

When an entity spans multiple components, transaction boundaries must enclose changes that must be atomic. For example, granting the `SELLER` role requires creating a `RoleAssignment` and setting up a seller profile:

```text
begin transaction
    ├── verify Account is eligible
    ├── insert RoleAssignment(accountId, SELLER)
    ├── create/update SellerProfile
    └── commit

If any step fails → roll back all DB changes in the same transaction.
```

Running this as two separate service methods each committing independently risks leaving the account in an inconsistent business state if the first succeeds and the second fails.

### 16.1. Does `@Version` on the Owner Automatically Protect Every Association?

Do not assume so. If `Account` has `@Version` yet a transaction only `INSERT`s a `RoleAssignment` via the child entity, Account's version **is not necessarily incremented** because no field on Account itself was updated. Similarly, changing `OrderLine.quantity` does not necessarily increment `Order.version`.

When an invariant spans the whole aggregate, establish a consistent protocol:

- Lock the owner with `PESSIMISTIC_WRITE` in all write paths requiring serialization.
- Use optimistic locking and explicitly increment/verify the owner's version per design.
- Place appropriate unique/foreign-key/check constraints in the database to prevent race conditions.
- Keep transactions bounded and handle constraint/lock/timeout exceptions.

For instance, if each Account can have at most one active assignment per role, a unique constraint matching the active-status model is mandatory protection. Two transactions both checking “no role yet” and inserting concurrently can still race; Java checks do not replace constraints.

### 16.2. Composition with External Services

If Invoice has a PaymentProvider and a business action both commits SQL and calls an external payment API, rolling back Hibernate cannot “undo” a transaction already confirmed at the provider. Composition organizes behavior; it does not create distributed transactions. Idempotency keys, transactional outboxes, sagas, or reconciliation workflows may be needed depending on requirements.

## 17. Migrating from an Ill-Fitting Hierarchy to Composition

Transforming an existing inheritance model with live data is more than editing Java classes. Identity, FKs, history, and rolling-deployment compatibility across concurrent application versions must be preserved.

Suppose the legacy schema uses `JOINED`:

```text
accounts(id, email, ...)
  ├── customers(account_id PK/FK, ...)
  ├── sellers(account_id PK/FK, ...)
  └── moderators(account_id PK/FK, ...)
```

Target:

```text
accounts(id, email, ...)
account_roles(account_id, role_code, ...)
seller_profiles(id, account_id, ...)
```

In the old model, an account belonged to one specific subtype; in the new model, an account holds multiple roles. Decide which roles existing accounts receive, and where seller/customer-specific fields belong.

### 17.1. Rollout Steps

1. **Define the new domain rules.** Which roles can coexist? When a role is revoked, is the profile deleted? Must historical data be retained?
2. **Add new schema via migration.** Create role assignment/profile tables, FKs, unique constraints, indexes, and valid defaults; do not drop old tables yet.
3. **Backfill data.** Derive roles and profile data from each old subtype; preserve `accounts.id` so business table FKs need not change.
4. **Reconcile data.** Verify account counts, role mappings, linked data, missing records, and uniqueness conflicts. Define how to handle accounts missing subtypes or corrupt legacy data.
5. **Switch read paths.** New services query roles/profiles instead of discriminators. Use DTOs/adapters if API contracts must remain compatible during transition.
6. **Switch write paths.** Commands creating/granting/revoking roles write to the new schema; plan compatibility if rolling deployments keep old app versions writing the old schema.
7. **Cut over and clean up.** Drop old subtype mappings/tables only after all new instances, data, and auxiliary jobs have migrated. Maintain an appropriate rollback plan for the migration type.

If `SINGLE_TABLE` was used previously, migrations can convert discriminators into role assignments and move subtype columns to profile tables or retain them on the owner as decided. If a record gains multiple simultaneous roles while the old schema allows only one discriminator, new data cannot be fully represented on old app versions; resolve compatibility before enabling multi-role features.

### 17.2. Things to Avoid

- Do not “change the entity class in memory” hoping Hibernate updates discriminators and subtype tables.
- Do not drop subtype tables before backfills and cutover are verified.
- Do not apply `cascade = ALL` blindly to every new relationship, risking deletion of shared data.
- Do not rely on `merge()` of a partially populated detached graph to perform domain migrations.
- Do not leave two different ORM mappings writing to the same table under conflicting semantics for long periods.

Migrations do not necessarily require changing Account's primary key. Keeping identity stable is a major benefit of composition: what changes is role and association data, not the Account object referenced by other domains.

## 18. Practical Decision Scenarios

### A. Product with Many Independently Changing Traits

A product has a tax category, shipping policy, warranty plan, and promotional campaign. Do not create every combination `TaxableDiscountedExpressProduct`. Use `Product @Entity` with `TaxCategory`, `DeliveryOption`, `WarrantyPlan`, and policies; map relationships with `@Embedded` or associations depending on identity/lifecycle.

### B. User with Multiple Privileges and Roles

Roles are granted, expire, get revoked, and can coexist. Use account + role assignments. If privileges are just a few stable enums without metadata, `@ElementCollection` may suffice; if audit, status, or granter tracking is needed, use an associative entity.

### C. Invoice Progressing Through a Lifecycle

DRAFT/ISSUED/PAID states belong to the same invoice. Use one entity with `@Enumerated(EnumType.STRING)`, domain methods, and `@Version`. State-dependent behavior can use policy/state objects not persisted as entity subtypes.

### D. Multiple Asset Types Sharing a Domain Identity

`VehicleAsset` and `BuildingAsset` can be true subtypes of `Asset` if they are always stable asset kinds with a shared contract. Use Hibernate inheritance when polymorphic queries and mappings fit; details such as owner, insurance, and valuation still use composition.

### E. Order with Multiple Line Items

A line item is not “a kind of Order.” Use `OrderLine @Entity` with `@ManyToOne Order`, querying by FK and using proper helpers if maintaining a bidirectional collection. With thousands of lines, do not force Order to always load the entire list; paginate child items independently.

### F. Multiple Payment Methods

A payment method is not a subtype of Payment Transaction in every domain. You can store `methodCode` and link account/provider details, using processor strategies in services. If a domain genuinely has distinct Payment subtypes, analyze capture/refund/lifecycle contracts before choosing inheritance.

### G. Customer and Vendor Sharing Legal Details

If an organization is both a customer and a vendor, a single-axis `Customer extends Party` / `Vendor extends Party` hierarchy causes friction. Model `Party @Entity` with `CustomerRelationship`, `VendorRelationship`, or role assignments. Legal addresses are `@Embedded` or address entities depending on history and sharing needs.

### H. Reporting Across Multiple Document Types

If `Invoice`, `Receipt`, and `CreditNote` are all genuinely `FinancialDocument`s with shared ID/lifecycle and the system needs polymorphic queries, inheritance may be right. If they merely share a reporting view, use a `DocumentListRow` projection / union SQL or a read model without forcing all tables into one entity hierarchy.

## 19. Common Pitfalls When Moving to Composition

| Symptom | Cause | Remediation |
|---|---|---|
| An Account gets “frozen” in its initial role | Chose `Customer extends Account` as if it were a state | Move roles to grantable/revocable values or associations |
| Polymorphic queries join many subtype tables just to read a few shared fields | `JOINED` hierarchy poorly matches query needs | Revisit domain identity; use projections or composition where appropriate |
| Order ends up with dozens of subtypes for shipping/tax/discount | Multiple independent trait axes encoded as classes | Compose separate components/policies |
| Hibernate does not know how to persist a strategy interface | Confused runtime behavior object with persistent state | Persist config/type/association; instantiate policy in service |
| Deleting Order accidentally deletes DeliveryMethod | Cascade REMOVE toward shared entity | Never cascade remove to reference data |
| Replacing an embedded value does not persist changes | Detached owner or uncommitted transaction | Load managed owner and update inside transaction |
| N+1 after switching to `@ManyToOne` | Accessing lazy associations inside loops | Use DTO/projection queries or explicit fetch plans |
| New role granted yet permission checks stay stale | Unsynchronized caches/tokens or authorization state | Design validity windows, refresh/invalidation, and security boundaries |
| Two requests grant the same role concurrently causing duplicates | Existence checked only in Java | Enforce unique constraints, transactions, and conflict handling |
| Account's `@Version` stays unchanged when editing RoleAssignment | Only child entity was updated | Apply a consistent aggregate locking/versioning protocol |
| Migration breaks historical FKs | Deleted and recreated entities when switching subtypes | Preserve account IDs, backfill, and execute controlled cutover |
| Used `@Embedded` for components needing independent search/deletion | Value objects lack entity IDs | Switch to entity associations if independent identity is needed |
| Orphan removal deletes audit records | “Revoke” lifecycle mistaken for “delete” | Use status/retention or archiving instead |
| Adding many flags to owner instead of subtypes creates messy logic | Too many responsibilities crammed into one entity | Extract value objects, policies/services, and clean aggregate boundaries |

## 20. A Decision Process for Hibernate Architecture

Before adding `extends SomeEntity`, answer in order:

**1. Is this genuinely an IS-A relationship?** Simply sharing `id`, `name`, `address`, or audit needs is not sufficient reason for entity inheritance.

**2. Is the subtype substitutable for the superclass?** Do shared methods hold a valid contract for every subtype? Does any subtype have to throw `UnsupportedOperationException` on a supposedly shared operation?

**3. Can the kind change over its lifecycle?** If a user can become a seller, an invoice becomes paid, or an order changes shipping methods, that points to state/role/association.

**4. Are traits concurrent or orthogonal?** If an object has arbitrary combinations of roles/strategies, composition prevents subtype explosion.

**5. Does the component have its own identity?** Pure values use `@Embeddable`; dependent entities use `@OneToOne`/`@OneToMany`; reference data uses `@ManyToOne`; behavior uses strategies that need not be persisted.

**6. Who owns the lifecycle?** Decide cascade/orphanRemoval, FK ownership, soft delete/audit. Never enable cascade REMOVE toward shared entities.

**7. Which transaction boundary preserves invariants?** If owner and component must change together, manage them in the same transaction; define versioning/locking/constraints for concurrent modifications.

**8. What are the critical queries?** Do you need polymorphic queries on a superclass or owner/association queries? Measure SQL and choose fetch plans/projections instead of guessing inheritance is always fast or composition always slow.

**9. If the domain evolves later, which design scales cleanly?** Adding a new role or policy should mean adding data/strategies whenever those traits do not alter entity identity.

**10. If the system already holds live data, do migrations preserve IDs/FKs?** Design parallel schemas, backfill, switch read/write paths, and clean up legacy parts methodically.

## 21. Summary Decision Flowchart

```text
                    Two concepts share data/behavior
                                      │
                               Is it true IS-A?
                            ┌─────────┴─────────┐
                            │                   │
                           YES                  NO
                            │                   │
                   Can subtype substitute        ▼
                   superclass per contract?  HAS-A / ROLE / STATE /
                            │                 USES-A / SHARES-A
                      ┌─────┴─────┐             │
                     YES          NO            ▼
                      │            │      Must component be stored in DB?
                      │       Composition        │
                      ▼                    ┌─────┴─────┐
              Stable runtime type?        YES          NO
                  ┌───┴───┐                │            │
                 YES      NO               ▼            ▼
                  │        │       Has entity identity? Java strategy,
                  │    State/role              │        service, policy
                  │    composition       ┌─────┴──────┐
                  ▼                      │            │
             Consider @Inheritance      NO           YES
             SINGLE_TABLE / JOINED       │            │
             / TABLE_PER_CLASS           ▼            ▼
                                  @Embedded /     Association
                                  @ElementCollection @OneToOne /
                                                    @ManyToOne /
                                                    @OneToMany
                                                         │
                                                         ▼
                                              Cascade, FK, fetch,
                                              version, and transaction
                                              aligned to domain lifecycle
```

When the business relationship is **having a component, playing a role, carrying a state, or using a policy**, composition preserves clearer meaning than entity inheritance. Hibernate provides value mappings, entity associations, and transaction mechanisms to implement that design. Inheritance remains valuable for subtypes that **genuinely represent kinds of the same entity**, with stable contracts and identities; everything else belongs in components and relationships aligned with the business lifecycle.
