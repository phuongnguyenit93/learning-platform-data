# Immutable Natural Keys as a Comparison Criterion When Appropriate in Hibernate

When working with Hibernate entities, two Java objects can represent **the same business record** while residing in two different `Session`/`Persistence Context` instances. Therefore, the `==` operator does not always reflect whether two entities share the same business identity. At that point, developers often consider implementing `equals()` and `hashCode()`.

One useful approach, **when the domain genuinely has a stable natural key**, is to use that key as the comparison criterion. For example, if an account is identified by the pair `(sourceSystem, externalAccountCode)` issued by the source system and guaranteed not to change over its lifetime, two objects carrying that same key pair can be considered the same business entity, even before the database generates an internal primary key.

However, **not every unique attribute is an immutable natural key**, and **not every entity should use a natural key in `equals/hashCode`**. Email, username, SKU, phone number, or an identifier code may look stable today yet change under business policy. If a mutable value is used in `hashCode`, collections like `HashSet` and `HashMap` can misbehave after the entity changes its value.

This lesson clarifies when to use an immutable natural key, the relationship between `@NaturalId` and `@Id`, the rules of Java equality, the impact on Hibernate proxies and lifecycle, as well as the situations where you should avoid applying this strategy.

## 1. Object Identity Has Multiple Layers

When reading ORM code, distinguish at least four concepts:

| Concept | Example | Meaning |
| --- | --- | --- |
| Java reference | `a == b` | Do two variables point to **the exact same Java object**? |
| Database primary key | `id = 1258` | The database identifies the record by primary key |
| Business natural key | `(sourceSystem, externalAccountCode)` | The domain identifies an entity by a business-meaningful value |
| Java equality | `a.equals(b)` | Application rule determining when two objects are considered equal |

In Hibernate, the Persistence Context manages entities by **entity identity tied to the JPA primary key**. Two entities of the same type and same `@Id` in one Persistence Context are normally represented by the same managed instance, whereas two different `Session`s do not share the same Java object.

Example:

```java
ExternalAccount accountInSessionA;
ExternalAccount accountInSessionB;

try (Session a = sessionFactory.openSession();
     Session b = sessionFactory.openSession()) {

    accountInSessionA = a.find(ExternalAccount.class, 1258L);
    accountInSessionB = b.find(ExternalAccount.class, 1258L);
}

// Two objects may represent the same row,
// yet were created and managed in two different Sessions.
System.out.println(accountInSessionA == accountInSessionB); // Usually false.
```

If the entity keeps the default `equals()` from `Object`, two instances with different references are also not equal according to `equals()`. If the domain has a good natural key, the application can choose a comparison rule based on that key.

### Same Primary Key, Different Objects

```text
Session A                  Database                 Session B
+-----------------+       +----------------+       +-----------------+
| ExternalAccount |       | id = 1258      |       | ExternalAccount |
| object A        | ----> | source = ERP   | <---- | object B        |
| id = 1258       |       | key = C-091    |       | id = 1258       |
+-----------------+       +----------------+       +-----------------+

A == B       -> false (commonly)
A.equals(B)  -> depends on the entity's equality strategy
```

**Note:** sharing `@Id` is how Hibernate distinguishes entities in the Persistence Context; `equals()` is a Java contract defined by the class. The two mechanisms are related, not identical.

## 2. What Is a Natural Key?

A **natural key** (*business key*) is one or more attributes that inherently carry identifying meaning in the domain, rather than a purely technical `id` number created solely for database storage.

Candidates worth considering:

- A foreign currency code in a currency catalog, if domain policy treats the code as a stable identifier.
- A partner identifier combined with a source system code, if the source system guarantees the code will not change or be reused.
- A pair `(organizationId, immutableContractCode)` if contract codes are immutable and unique per organization.
- A pair `(tenantId, externalRecordKey)` when a key is unique only within a tenant and never changes.

Examples that are **not necessarily** immutable natural keys:

- Email: can change and can be reused.
- Username: many systems allow renaming or reassigning usernames.
- Phone number: can change, be reclaimed, and be reissued.
- SKU/product code: can change during product reclassification, system migration, or data import.
- Domain name, `slug` path: can change for marketing or restructuring.
- Order number: sometimes assigned only upon confirmation and may vary across tenants, years, or branches.

**A natural key is not automatically immutable.** In this lesson, a natural key should be chosen as an equality criterion only when it simultaneously satisfies these requirements: available before the entity begins being used, stable, normalized, sufficient to distinguish entities within the right scope, and protected by the database.

### Natural Key vs. Surrogate Key

A surrogate key is a technical ID, for example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

A natural key can exist **alongside** a surrogate key:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@NaturalId
@Column(name = "external_code", nullable = false, updatable = false)
private String externalCode;
```

In this case, the JPA primary key is still `id`, while `externalCode` is a secondary business key. Hibernate still tracks the entity by `@Id`; marking `@NaturalId` does not replace `@Id` with another key.

## 3. Why Is Equality Based on an Immutable Natural Key Attractive?

An entity using a database-generated ID typically lacks an `id` right after `new`:

```java
CatalogItem item = new CatalogItem("ITEM-A1");

System.out.println(item.getId()); // null before persist.
```

If `equals/hashCode` depends directly on the later-assigned `id`, the hash code can change between transient and managed states. When the object has already been added to a `HashSet` beforehand, the Java collection does not redistribute the object to the new hash bucket.

If the entity has an **immutable natural key assigned at creation**, it keeps a stable value:

```java
CatalogItem a = new CatalogItem("ITEM-A1");
CatalogItem b = new CatalogItem("ITEM-A1");

// Assuming equals/hashCode is based on the immutable code.
System.out.println(a.equals(b)); // true even before persist.
```

Potential benefits:

1. **Comparison before persist:** no need to wait for Hibernate/database to assign a primary key.
2. **Comparison across Sessions:** detached and managed objects can be equal under the same business identity.
3. **Stable hash:** if the key never changes, `hashCode()` can remain constant throughout the lifecycle.
4. **Expressing the domain:** Java equality reflects how the business identifies entities.
5. **Simpler membership:** Sets and Maps can use a stable key to manage elements.

However, those benefits exist only when the key is truly **unique, immutable, and has clear semantics**. If the business key is edited, or is unique only within a scope omitted from the comparison, the strategy causes bugs instead.

## 4. The Java Contract of `equals()` and `hashCode()`

Regardless of Hibernate, an entity used in Java collections must still satisfy the rules of `Object.equals`:

- **Reflexive:** `x.equals(x)` is `true`.
- **Symmetric:** if `x.equals(y)` then `y.equals(x)` must also be `true`.
- **Transitive:** if `x.equals(y)` and `y.equals(z)` then `x.equals(z)`.
- **Consistent:** while attributes participating in equality do not change, repeated calls return the same result.
- **With `null`:** `x.equals(null)` is `false`.

The crucial hash rule:

> If `a.equals(b)` is `true`, then `a.hashCode() == b.hashCode()` must be true.

The reverse is not required: two objects with equal hashes can still be unequal.

### Why Can't You Override Only `equals`?

`HashSet` and `HashMap` use the hash to determine storage/lookup locations. If two entities share the same natural key and `equals` returns `true`, while `hashCode` is inconsistent, a Set can still contain two elements that the domain considers duplicates.

```java
Set<ExternalAccount> accounts = new HashSet<>();
accounts.add(first);
accounts.add(second);

// For the Set to recognize first and second as duplicate business identities,
// both equals and hashCode must follow the same criteria.
```

### A Stable Hash Is an Operational Requirement, Not Just Code Style

Suppose a key used in `hashCode` changes after being added to a `HashSet`:

```java
Set<Customer> customers = new HashSet<>();
Customer c = new Customer("old@example.test");
customers.add(c);

c.setEmail("new@example.test");

// If hashCode is based on email, the object may still sit in the old bucket.
boolean found = customers.contains(c); // May be false.
```

`HashSet` does not know that an object inside it changed internal values. In a `Map`, a key whose hash changes can similarly cause `map.get(key)` not to find its entry.

That is why **a key that "rarely changes" is still not enough**. If code allows mutating it while the object sits in a Set/Map, the hazard is already present.

## 5. Complete Example: A Natural Key With Two Immutable Fields

Suppose an application imports accounts from multiple external systems. Source systems guarantee that the pair `(sourceSystem, externalAccountCode)` uniquely identifies an account and **never reassigns that code pair to another account**.

The application still uses an internal database-generated `Long id` primary key. When comparing entities in Java, the business key pair can be used.

### Entity

```java
import java.util.Locale;
import java.util.Objects;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import org.hibernate.annotations.NaturalId;

@Entity
@Table(
    name = "external_accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_external_accounts_source_code",
        columnNames = {"source_system", "external_code"}
    )
)
public class ExternalAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId(mutable = false)
    @Column(name = "source_system", nullable = false, updatable = false)
    private String sourceSystem;

    @NaturalId(mutable = false)
    @Column(name = "external_code", nullable = false, updatable = false)
    private String externalAccountCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected ExternalAccount() {
        // No-arg constructor for JPA/Hibernate.
    }

    public ExternalAccount(
            String sourceSystem,
            String externalAccountCode,
            String displayName) {

        this.sourceSystem = normalizeKey(sourceSystem);
        this.externalAccountCode = normalizeKey(externalAccountCode);
        this.displayName = Objects.requireNonNull(displayName);
    }

    private static String normalizeKey(String value) {
        Objects.requireNonNull(value, "Natural key is required");
        String normalized = value.trim().toUpperCase(Locale.ROOT);
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                "Natural key must not be blank");
        }
        return normalized;
    }

    public Long getId() {
        return id;
    }

    public String getSourceSystem() {
        return sourceSystem;
    }

    public String getExternalAccountCode() {
        return externalAccountCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void renameDisplayName(String newName) {
        this.displayName = Objects.requireNonNull(newName);
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof ExternalAccount)) {
            return false;
        }

        ExternalAccount that = (ExternalAccount) other;

        // Do not treat two instances missing the business key as equal.
        return getSourceSystem() != null
            && getExternalAccountCode() != null
            && Objects.equals(
                getSourceSystem(), that.getSourceSystem())
            && Objects.equals(
                getExternalAccountCode(),
                that.getExternalAccountCode());
    }

    @Override
    public int hashCode() {
        // Stable throughout the application lifecycle
        // as long as the two natural-key fields never change.
        return Objects.hash(
            getSourceSystem(),
            getExternalAccountCode());
    }
}
```

This pattern is for a **leaf entity** with no entity subtypes that have separate equality rules. The `instanceof` check works with many Hibernate subclass-based proxies, but when an entity has a complex inheritance hierarchy, the type check must be redesigned to ensure symmetry/transitivity and avoid mistakenly comparing two different entity types. The section on proxies explains more.

### Meaning of Each Annotation

| Component | Role |
| --- | --- |
| `@Id` | Primary key used for JPA/Hibernate identity |
| `@GeneratedValue` | Database/Hibernate assigns technical ID |
| `@NaturalId(mutable = false)` | Declares an immutable business key for Hibernate's dedicated mechanism |
| Two `@NaturalId` fields | Together form a **composite natural ID** |
| `@Column(nullable = false)` | Describes a non-null constraint on the column |
| `@Column(updatable = false)` | Prevents Hibernate from including this column in standard `UPDATE`s |
| `@UniqueConstraint` | Describes a composite unique constraint during schema generation |
| `normalizeKey(...)` | Enforces canonical form before the entity is used |
| `equals/hashCode` | Defines Java-level equality using the natural key |

`@NaturalId` **does not write `equals/hashCode` for you**; those two methods are separate Java code. Conversely, an entity **can use a natural key for comparison without `@NaturalId`**, as long as the business semantics and constraints hold. The annotation only declares extra metadata for Hibernate's natural-id features.

### SQL Table Shape

```sql
CREATE TABLE external_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    source_system VARCHAR(80) NOT NULL,
    external_code VARCHAR(80) NOT NULL,
    display_name VARCHAR(200) NOT NULL,
    CONSTRAINT uk_external_accounts_source_code
        UNIQUE (source_system, external_code)
);
```

This DDL is illustrative. In a real application, column lengths, database case sensitivity, identity syntax, and migrations must match the Hibernate dialect and domain.

**Database constraints are mandatory for storage uniqueness**. `equals` only ensures how two Java objects compare inside a single process; it cannot stop two requests on two servers from concurrently INSERTing the same key.

## 6. Why Does the Pattern Above Have a Stable `hashCode`?

The application constructs the entity with the key right in the constructor:

```java
ExternalAccount a = new ExternalAccount(
    "erp", "ACC-009", "Nguyễn An");

ExternalAccount b = new ExternalAccount(
    "ERP", "ACC-009", "Tên hiển thị cũ");
```

Because normalization brings both sources into the same canonical form:

```java
System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
```

Although `displayName` differs, the domain decided display names do not participate in identity. When renaming:

```java
int before = a.hashCode();
a.renameDisplayName("Nguyễn An Updated");
int after = a.hashCode();

System.out.println(before == after); // true
```

The database-generated ID added later does not participate in comparison either:

```java
Long beforePersistId = a.getId(); // null for a new entity.
entityManager.persist(a);
Long afterPersistId = a.getId();   // Usually populated after ID generation.

System.out.println(a.getSourceSystem()); // Still ERP
System.out.println(a.getExternalAccountCode()); // Still ACC-009
```

Since the natural-key fields do not change, `hashCode` is unaffected when `id` turns from `null` into a number.

### Caution When Objects Are Created Without a Key

JPA/Hibernate may call the no-arg constructor when materializing an entity and populate attributes through internal access mechanisms. The intermediate state during materialization **is not an entity the application should put into a Set**.

In application code, create entities through constructors/factories that guarantee full keys. If public setters allow creating a new object with a `null` key and filling it in gradually, you lose the invariant that "the key exists as soon as the entity begins being used."

Two new objects both with a `null` natural key **should not be treated as equal** merely because both lack data. The `equals` pattern above requires both fields on the left-hand object to be non-`null`. The constructor condition ensures ordinary business objects are always valid.

## 7. How Do Natural Keys Help `Set` and `Map`?

### `Set` Prevents Adding Two Objects With the Same Business Identity

```java
ExternalAccount a = new ExternalAccount(
    "ERP", "ACC-009", "Tên A");
ExternalAccount b = new ExternalAccount(
    "ERP", "ACC-009", "Tên B");

Set<ExternalAccount> accounts = new HashSet<>();
accounts.add(a);
accounts.add(b);

System.out.println(accounts.size()); // 1
```

The display values differ, but the natural-key pair matches; the Set treats them as one element per `equals/hashCode`.

This is especially useful when the domain states: "Within this synchronized account set, each account from a source may appear only once."

However, if `a` and `b` carry conflicting data (e.g., different `displayName` values from updates), `Set` **does not reconcile the two versions automatically**. It only decides membership. The application must choose its own data-update policy.

### `Map` Using Entities as Keys

```java
Map<ExternalAccount, SyncStatus> syncStates =
    new HashMap<>();

syncStates.put(a, SyncStatus.PENDING);

SyncStatus state = syncStates.get(b);
// If a.equals(b), the same status can be retrieved.
```

This illustrates lookup by business identity. In many designs, a simpler approach is using **an immutable value object representing the natural key** as the Map key, rather than the whole entity.

Example:

```java
public record ExternalAccountKey(
    String sourceSystem,
    String externalCode
) {}
```

`record` here illustrates Java 16+; both fields should be canonicalized before constructing the record or inside a compact constructor. In older Java versions, use a value-object class with `equals/hashCode`.

```java
Map<ExternalAccountKey, SyncStatus> states = new HashMap<>();
states.put(new ExternalAccountKey("ERP", "ACC-009"),
           SyncStatus.PENDING);
```

A value-object Map key can avoid loading a Hibernate entity just to establish the key, does not depend on proxies/sessions, and is easier to pass across service boundaries.

### Do Not Equate Java Deduplication With DB Constraints

A `Set` can deduplicate before calling persist, but it does not prevent concurrency:

```text
Request A creates key (ERP, ACC-009)
Request B creates key (ERP, ACC-009)

In two different Sessions/transactions:
    Both have valid Java objects.
    Both attempt to INSERT.

Database unique constraint:
    Allows only one record carrying that key pair.
```

Both the Java layer and the database must enforce rules within the scopes they control.

## 8. How Does Hibernate's `@NaturalId` Work?

`@NaturalId` is a **Hibernate-specific** annotation in `org.hibernate.annotations.NaturalId`. It marks one or more attributes as the natural identifier so Hibernate can:

- Know which attributes together form the natural ID.
- Support APIs for finding entities by natural ID.
- Track natural ID changes when configured as mutable.
- Depending on configuration, coordinate with natural-id caching.

For an `ExternalAccount` entity with two `@NaturalId` fields, you can look it up with Hibernate's native API:

```java
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);

ExternalAccount account = session
    .byNaturalId(ExternalAccount.class)
    .using("sourceSystem", "ERP")
    .using("externalAccountCode", "ACC-009")
    .load();
```

The names `sourceSystem` and `externalAccountCode` in `using(...)` are **entity property names**, not SQL column names `source_system`/`external_code`.

If an entity has only **one** `@NaturalId` attribute, Hibernate also supports a simpler API like `bySimpleNaturalId(Entity.class)` in applicable versions.

### `@NaturalId` Does Not Replace `@Id`

A JPA primary key is still required:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;

@NaturalId
private String externalAccountCode;
```

Hibernate uses `@Id` to manage entity identity in the Persistence Context, regular foreign-key associations, and basic operations like `find(Entity.class, id)`.

`@NaturalId` acts as an additional identifying key and dedicated lookup API. Therefore:

- `find(ExternalAccount.class, 1258L)` uses the primary key.
- `byNaturalId(...).using(...).load()` uses the natural ID.
- `equals/hashCode` is based on the natural key **only if you write it that way yourself**.

There is no rule that marking `@NaturalId` automatically changes Java `equals()` behavior.

### Mutable or Immutable Natural ID?

By default, a Hibernate natural ID is treated as immutable; you can specify explicitly:

```java
@NaturalId(mutable = false)
private String externalCode;
```

When the business allows changing the key, Hibernate also supports:

```java
@NaturalId(mutable = true)
private String editableCode;
```

However, **a mutable natural ID is generally unsuitable as the basis of `hashCode`** if the object can sit in a hashed collection while the key changes. Hibernate may support synchronizing natural-id resolution after updates, but that **does not** make a Java `HashSet` rehash the object automatically.

Distinguish clearly:

| Concern | Managed By Whom? |
| --- | --- |
| Key marked as natural in the ORM | Hibernate `@NaturalId` |
| Allowing edits to natural ID in mapping | Hibernate `mutable` and column mapping |
| Uniqueness across multiple transactions | Primary/unique constraint in the database |
| Two Java objects being equal | `equals()` |
| Bucket placement in HashSet/HashMap | `hashCode()` and Java collection rules |

### Natural-ID Cache Is Not Java Equality

Hibernate can cache `natural key -> primary key` resolution when the corresponding cache infrastructure is enabled. Some configurations can use `@NaturalIdCache` and a second-level cache depending on the provider.

This cache speeds up lookups in appropriate cases; it **does not** turn `@NaturalId` into `equals/hashCode` and does not guarantee every query skips the database. Cache details depend on Hibernate version, cache provider, region, and data state.

## 9. When Is a Natural Key Truly Immutable?

A natural key should be considered **business-immutable**, not merely lacking a public setter on the entity.

For example, a code issued when an account registers:

```text
sourceSystem = ERP
externalCode = ACC-009
```

To use this pair as an equality key, ask: "If the account changes its name, address, or status, does the code pair change?" If only other details change, the natural key may be suitable.

But there are harder questions:

1. Does the source system ever **reuse codes** for another object after deletion?
2. When **merging accounts**, can an old code be transferred to another account?
3. When replacing source software, does `sourceSystem` change?
4. When importing data from two tenants, is the key pair sufficient to distinguish them?
5. If the domain allows **changing a contract code**, is this pair still identity or just an attribute?
6. Upon soft delete, is the old code retired permanently or can it be reissued?

If the business requires changing/recycling the key, it can serve as an **alternate lookup key at a point in time**, not a good Java equality criterion across the object's full lifecycle.

### Technical Immutability vs. Business Immutability

`@Column(updatable = false)` only makes Hibernate omit the column from normal mapped `UPDATE`s; it is not a security mechanism or physical barrier blocking every write path.

Lacking a public setter also does not guarantee data can never change: reflection, direct SQL, migrations, or data integrations can still alter the column.

True immutability requires coordination:

- Domain/constructor rules assign the key only once.
- Mapping prevents arbitrary edits.
- Appropriate unique constraints exist.
- Migration procedures and operations respect the key.
- Clear documentation specifies which values must not be altered.

## 10. Why Are Email, Username, and SKU Usually Risky Choices?

Some systems enforce a unique rule for `email`:

```java
@Column(name = "email", unique = true)
private String email;
```

"Unique" only means two records cannot share that value within the constraint's scope right now; it **does not prove the value is immutable**.

### Example: Email Changing After the Entity Is in a Set

```java
Customer customer = new Customer("old@example.test");
Set<Customer> set = new HashSet<>();
set.add(customer);

// Business allows editing email.
customer.changeEmail("new@example.test");

// If hashCode depends on email, set.contains(customer)
// may fail to find the object in its old bucket.
```

Even when every email check passes and the database has no duplicate emails, the Java collection can already be broken.

### Usernames Can Change for Business Reasons

Today username `alice` represents one person, yet tomorrow she changes it to `alice.dev` and the name `alice` gets reassigned. Two historical records can have the same username at different times. Comparing entities solely by username would falsely merge two people.

### SKUs Can Change in Business Operations

SKUs are commonly used as product codes, yet they can change during catalog merges, repackaging, or ERP synchronization. If a system genuinely commits to one permanent SKU per physical product identity, it can be used; otherwise, separate a stable `productId` from a mutable `currentSku`.

**Rule:** do not equate "users currently treat this as an identifier" with "this code will never change over the entire lifecycle of the entity and system."

## 11. Natural-Key Equality and Hibernate Proxies

Hibernate can return a **proxy** instead of a fully loaded entity, such as with lazy associations or `getReference`:

```java
ExternalAccount reference =
    entityManager.getReference(ExternalAccount.class, id);
```

In common Hibernate proxy-based loading setups, a proxy can be a subclass of the entity. This affects how type checking works in `equals`.

### Why Can Naive `getClass()` Cause Problems?

A commonly seen implementation:

```java
if (getClass() != other.getClass()) {
    return false;
}
```

Between a real entity and a subclass proxy, `getClass()` on the two objects can differ even though they represent the same entity type. Equality can then fail erroneously.

Conversely, using `instanceof` without thinking about inheritance can also cause bugs if different entity subclasses accidentally compare equal by sharing the same natural key.

### The Right Strategy Depends on the Inheritance Model

For a leaf entity with no mapped subclasses, `instanceof ExternalAccount` as in the earlier example is usually clear. When an entity hierarchy exists, determine:

- Should two entities of different concrete subtypes with the same natural key be treated as one business identity?
- How must equality remain symmetric and transitive?
- Are proxies or bytecode enhancement active?
- Can reading the key via a getter trigger proxy initialization?
- Is the key available once the entity is detached?

Hibernate utilities for determining the persistent class can help handle proxies, though API details and whether proxy initialization occurs depend on the version. **Do not copy a generic "proxy-safe" `equals` template to every entity** before defining the domain's equality rules.

### Use Getters Rather Than Direct Field Access

On an uninitialized subclass proxy, inherited fields on the proxy might not hold the same state as on a hydrated entity. Therefore, an equality pattern accessing via getters is generally safer than reading `other`'s fields directly:

```java
Objects.equals(
    getExternalAccountCode(),
    that.getExternalAccountCode()
);
```

However, calling a natural-key getter on a proxy can trigger a query to initialize the entity. If the proxy is already detached and uninitialized, reading the key can fail with `LazyInitializationException`.

Thus, "natural-key equality" is not always free or database-free. With large entity sets, detached entities, and lazy loading, understand this limitation.

### Do Not Put Database Queries Inside `equals`

Avoid patterns like:

```java
@Override
public boolean equals(Object other) {
    // Wrong idea: do not query a repository or open a Session here.
    // return repository.findMatching(...).isPresent();
    return super.equals(other);
}
```

`equals` can be called very frequently by Java collections. It must have clear semantics, must not depend on transaction state, must produce no side effects, and must not silently query the database. If you need to compare identity by a key outside the entity, convert the key to a known value object or use a dedicated service that verifies the same record.

## 12. Transient, Managed, and Detached Lifecycle

One reason people choose an immutable natural key is stability **across the lifecycle**.

```mermaid
flowchart LR
    T["Transient: new ExternalAccount(key)"] --> P["persist"]
    P --> M["Managed: has DB ID"]
    M --> D["close/detach"]
    D --> DT["Detached: retains key and ID"]
    DT --> MG["merge in another Session"]
    MG --> MM["Another managed instance"]
```

### Before Saving

```java
ExternalAccount first =
    new ExternalAccount("ERP", "ACC-001", "First");
ExternalAccount second =
    new ExternalAccount("ERP", "ACC-001", "Second");

System.out.println(first.getId()); // null
System.out.println(second.getId()); // null

System.out.println(first.equals(second)); // true
```

Here the domain says both objects describe **the same source account code**, even though both are still unpersisted objects. That fits if creating two objects for the same natural key means two copies of one business identity.

However, if the domain considers each created object a **distinct draft record** until approved, applying natural-key equality while transient may be the wrong choice. The domain decides.

### Once Managed

```java
entityManager.persist(first);

// first becomes managed per persist rules.
// id is generated according to @GeneratedValue strategy.
```

The key does not change and `hashCode()` stays stable, even when `id` is assigned.

Do not concurrently persist two entities with the same natural key as two independent records and expect `equals` to merge the data automatically: the unique constraint protects the database, and the persistence operation will report a conflict error.

### When Detached

When an entity leaves the Persistence Context, the immutable natural key remains present on a fully loaded entity:

```java
ExternalAccount detached;
// ... loaded in first transaction/session ...

ExternalAccount managedLater;
// ... loaded in second transaction/session ...

System.out.println(detached == managedLater); // Usually false.
System.out.println(detached.equals(managedLater)); // May be true.
```

This distinction is useful in code reconciling data across two synchronization flows, though watch out for uninitialized proxies.

### With `merge`

`merge` generally returns a managed instance whose state is copied/merged from the detached instance, without necessarily turning the passed-in object itself into a managed one.

```java
ExternalAccount managed =
    entityManager.merge(detached);

System.out.println(managed == detached); // Usually false.
System.out.println(managed.equals(detached)); // True if keys match.
```

Natural-key equality can work well for comparing two objects, yet it **does not automatically make merge safe**. Hibernate still considers primary key, version, cascades, existing rows, and concurrent write conflicts.

## 13. Important Caveat: Equal Natural Keys Do Not Mean Safe Persistence

Suppose two concurrent requests try to create account `(ERP, ACC-009)`:

```text
Request A (Session A)                 Request B (Session B)
new Account(ERP, ACC-009)            new Account(ERP, ACC-009)
persist(accountA)                     persist(accountB)
flush/commit                          flush/commit

Database UNIQUE(source_system, external_code):
    Only one record may own the natural-key pair.
```

One case can commit successfully while the other hits a constraint violation. This happens even when `equals` is implemented properly.

Therefore:

- Do not use an in-JVM `Set` in place of a database unique constraint.
- Do not use `existsBy...` before insert as the sole race-condition guard.
- If idempotency is needed, define an "if present, update/return the same record" rule at the service layer with appropriate transactions/concurrency handling.
- When catching unique constraint errors, identify the exact constraint violated and handle it in context.
- If data is multi-tenant, the uniqueness constraint must include the tenant ID.

**Natural-key equality is a Java comparison rule**, not a transaction management mechanism or automatic duplicate-insert resolver.

## 14. Uniqueness Scope: Global or Per-Tenant?

A natural key is meaningful only when you know **within what scope it is unique**.

For example, a multi-organization system:

```text
Tenant ACME: externalCode = ACC-009
Tenant BETA: externalCode = ACC-009
```

If the code is unique only **within each tenant**, comparing two entities solely by `externalCode` will wrongly conclude that ACME's account and BETA's account are the same.

The complete natural key should be:

```text
(tenantId, externalCode)
```

or if a tenant has multiple source systems:

```text
(tenantId, sourceSystem, externalCode)
```

### Example Equality Including Tenant

```java
@Entity
@Table(
    name = "tenant_accounts",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_tenant_account_code",
        columnNames = {"tenant_id", "account_code"}
    )
)
public class TenantAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @NaturalId(mutable = false)
    @Column(name = "tenant_id", nullable = false, updatable = false)
    private String tenantId;

    @NaturalId(mutable = false)
    @Column(name = "account_code", nullable = false, updatable = false)
    private String accountCode;

    protected TenantAccount() {}

    public TenantAccount(String tenantId, String accountCode) {
        this.tenantId = Objects.requireNonNull(tenantId);
        this.accountCode = Objects.requireNonNull(accountCode);
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getAccountCode() {
        return accountCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantAccount)) return false;

        TenantAccount that = (TenantAccount) other;
        return getTenantId() != null
            && getAccountCode() != null
            && Objects.equals(getTenantId(), that.getTenantId())
            && Objects.equals(getAccountCode(), that.getAccountCode());
    }

    @Override
    public int hashCode() {
        return Objects.hash(getTenantId(), getAccountCode());
    }
}
```

With two tenants:

```java
TenantAccount a = new TenantAccount("ACME", "ACC-009");
TenantAccount b = new TenantAccount("BETA", "ACC-009");

System.out.println(a.equals(b)); // false
```

This is the right semantics when both accounts belong to two independent tenants.

### Separate Schema/Database Multi-Tenancy

In models where each tenant has its own database or schema, two records with the same local primary or natural key can still be two different entities across tenants. If objects from multiple tenants can meet in the same Java collection/service, the **tenant identifier must be part of the logical identity or included in a properly scoped key**.

Never assume `@Id Long id` or `@NaturalId(code)` is enough when each tenant has its own key space.

## 15. Normalizing Keys Before Comparison

Natural keys only behave reliably when the application and database agree on what "same value" means.

Example:

```text
"abc-009"
" ABC-009 "
"Abc-009"
```

If the business treats all three as the same code, the constructor/factory can normalize them:

```java
private static String normalizeAccountCode(String input) {
    Objects.requireNonNull(input, "Account code required");
    String code = input.trim().toUpperCase(Locale.ROOT);
    if (code.isBlank()) {
        throw new IllegalArgumentException("Blank account code");
    }
    return code;
}
```

Note that `String.isBlank()` requires Java 11+; older projects can use `isEmpty()` after `trim()`.

However, normalization is a **domain rule**, not a mandatory trick. For case-sensitive codes, converting to uppercase automatically could falsely merge two valid identifiers.

### Java Equality and Database Collation Can Differ

A SQL column using a case-insensitive collation can treat `abc` and `ABC` as duplicates, whereas Java's `String.equals` treats them as distinct. Result:

- Java `Set` retains both.
- The database unique constraint rejects one of them.

The reverse can also happen if the application normalizes data more aggressively than the database.

To avoid mismatch:

1. Define the key normalization policy.
2. Normalize **before the entity is used** in a Set/Map.
3. Choose matching column types, collations, and unique constraints.
4. Do not vary normalization policy per environment.
5. If changing the normalization rule, treat it as a change affecting identity and migrations.

### Unicode, Whitespace, and Complex Keys

Unicode normalization, diacritics, locale-specific casing, or whitespace stripping may not be as simple as `trim().toUpperCase(...)`. For international natural keys, establish a clearly documented canonicalization rule, consistent across services and verified by the database. Do not silently "fix" user data under unapproved rules.

## 16. Composite Natural Keys and Value Objects

When a natural key has multiple parts, avoid repeatedly concatenating strings:

```java
// Prone to collisions without clear formatting and escaping:
String key = tenantId + ":" + externalCode;
```

For instance, the two pairs `("A:B", "C")` and `("A", "B:C")` both produce `"A:B:C"` without careful encoding. A value-object data structure is safer and clearer.

### Immutable Key Type

With a Java record:

```java
import java.util.Objects;

public record AccountBusinessKey(
    String tenantId,
    String externalCode
) {
    public AccountBusinessKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(externalCode);
    }
}
```

Using the key:

```java
AccountBusinessKey keyA =
    new AccountBusinessKey("ACME", "ACC-009");
AccountBusinessKey keyB =
    new AccountBusinessKey("ACME", "ACC-009");

System.out.println(keyA.equals(keyB)); // true
```

A record auto-generates equality/hash code from its components. With immutable `String` components, it stays stable. However, if a component is a mutable object like a `List`, the record does not automatically make it deeply immutable.

You can provide a method on the entity to extract the key:

```java
public AccountBusinessKey businessKey() {
    return new AccountBusinessKey(
        getTenantId(),
        getAccountCode());
}
```

When comparing at the service layer, you can write:

```java
boolean sameBusinessKey =
    first.businessKey().equals(second.businessKey());
```

This is useful if you do not want to override entity `equals` or when you want to **cleanly separate business-identity comparison from object equality**.

### A Value Object Does Not Have to Be an `@EmbeddedId`

A Java `record` used for key comparison can simply be a DTO/value object in business logic. JPA `@Embeddable` or `@EmbeddedId` is a separate mapping decision with its own requirements for constructors, access, and provider support.

There is no need to turn a business key into a composite primary key just to compare two entities. You can keep `Long id` as the PK and keep the natural-key fields with a unique constraint.

## 17. Using `@NaturalId` and `@Id` Together

A common design:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;

@NaturalId(mutable = false)
@Column(name = "business_code", nullable = false, updatable = false)
private String businessCode;
```

There are two separate purposes:

- `@Id`: supports entity identification in the Persistence Context and foreign keys.
- `@NaturalId`: describes the business key to Hibernate APIs for natural-ID lookup.

You can write a repository lookup by primary key:

```java
Optional<CatalogItem> findById(Long id);
```

and a repository lookup by business key:

```java
Optional<CatalogItem> findByBusinessCode(String code);
```

In Spring Data JPA, `findByBusinessCode` is a regular property query using query derivation; it does not automatically use `Session.byNaturalId` just because the attribute has `@NaturalId`.

If you want to actively use Hibernate's natural-id API, unwrap `Session` in an appropriate repository implementation or build a custom repository.

### You Do Not Have to Use the Natural ID in `equals`

Some domains have a natural ID yet choose entity equality by primary key or reference comparison, because natural IDs carry risks around proxies, lifecycle, or edits in legacy systems. That can be a valid decision.

**`@NaturalId` and natural-key equality do not have to go together.** They solve two different problems: ORM metadata/lookup vs. Java object equality.

## 18. Comparing Natural-Key Equality vs. ID-Based Equality

Two commonly discussed strategies:

| Criterion | Immutable natural key | Database-generated ID |
| --- | --- | --- |
| Key available before persist? | Yes, if assigned immediately by domain | Usually not yet available |
| Stable hash before/after persist? | Yes, if key is immutable | Needs careful design because ID transitions from null to value |
| Carries business meaning | Yes | Usually no |
| Independent of database-generated ID | Yes | No |
| When business allows changing the key | Unsuitable | PK can still remain stable |
| Proxy loading dependency | May require reading key properties | Reading identifier from proxy can be easier depending on API |
| Complexity with inheritance | Possible | Possible |
| When source data lacks a reliable natural key | Unsuitable | Often more suitable |

### Illustrative ID-Based Equality Pattern

One approach for an entity with `@GeneratedValue` is treating two objects with different references as equal only when both already have the same non-null ID:

```java
@Override
public boolean equals(Object other) {
    if (this == other) return true;
    if (!(other instanceof Order)) return false;

    Order that = (Order) other;
    return getId() != null
        && Objects.equals(getId(), that.getId());
}

@Override
public int hashCode() {
    // Avoids hash changing from null ID to new ID.
    // This is only one design direction; proxies/inheritance must be considered.
    return Order.class.hashCode();
}
```

A class-constant hash keeps the hash stable; the trade-off is that many objects share the same hash, affecting performance in some large hashed collections. When proxies/inheritance exist, the entity type-check policy must also be handled appropriately.

This lesson does not aim to declare ID-based strategies always good or bad. It clarifies that **an immutable natural key is a useful comparison criterion when it genuinely exists**, and avoids several pitfalls of generated IDs.

## 19. Why Should You Not Put All Fields Into `equals`/`hashCode`?

IDEs, Lombok, or code generators may suggest equality based on all fields:

```java
// Conceptual anti-example:
// equals comparing id, code, name, email, status, createdAt, orders, ...
```

This is generally unsuitable for Hibernate entities:

- `name`, `status`, and `email` can change, making the hash unstable.
- Lazy associations like `orders` can get initialized during comparison, issuing extra queries.
- Bidirectional relationships can cause infinite recursion: `Order.equals(Customer)` -> `Customer.equals(orders)` -> ...
- Large collections make equality very expensive.
- Comparing all fields causes two entities with the same identity but different update states to be treated as two different objects.

Natural-key equality usually compares only **a small set of immutable identifying fields**; it excludes descriptive data and mutable associations.

### When Using Lombok

Lombok `@Data` can generate `equals/hashCode` over class fields and `toString` including associations. Using it directly on entities with lazy relationships requires caution.

If an entity genuinely has a suitable natural key, one option is to **explicitly specify the identity fields** by writing `equals/hashCode` manually or configuring Lombok to include/exclude deliberately. Do not let an IDE or annotation decide identity on behalf of the domain.

## 20. Natural-Key Immutability in Systems With Historical Data Updates

One challenge is that a natural key can appear immutable in version 1 yet change as additional systems integrate:

```text
Year 1:
    externalCode issued by ERP-A, unique and unchanging.

Year 2:
    Company migrates from ERP-A to ERP-B.
    Account codes are converted.

Year 3:
    Old and new data must be merged.
```

If `equals/hashCode` used `externalCode` and now codes change:

- Objects already in a `HashSet` can fail lookup after the key changes.
- Old detached entities and new managed entities may stop comparing equal.
- Natural-id caches and external references outside Hibernate may require invalidation/migration.
- Unique constraints and external references must be adjusted.

A more resilient design may be:

1. Maintain an **immutable internal ID** as primary identity.
2. Store multiple source codes in a separate `ExternalIdentifier` entity with source + externalCode.
3. Allow adding/updating external aliases without changing the primary key.
4. Use aliases only for lookup, not as `equals/hashCode` of the root entity.

Example:

```text
Customer
    id = 1258 (immutable)

CustomerExternalIdentifier
    (source = ERP-A, code = OLD-009, customerId = 1258)
    (source = ERP-B, code = NEW-552, customerId = 1258)
```

This illustrates that **"a natural key good for lookup" is not necessarily "a good key for object equality"** when the real-world domain evolves.

## 21. Soft Delete and Key Reuse

Suppose a system allows soft-deleting accounts:

```text
ACME / ACC-009 / deleted=true
```

Later, a new account is reissued code `ACC-009`. Now two different historical accounts share the same natural key at two different times.

If `equals` relies solely on `(tenantId, accountCode)`, both objects will be treated as the same entity even though the domain considers them two distinct accounts.

Decisions to make:

- **Do not reuse codes:** keep the unique constraint even for soft-deleted rows.
- **Allow code reuse:** do not use that code for entity equality across all time, or add an immutable identity component distinguishing lifetimes.
- **Use a surrogate ID:** the natural code can be used to look up active records, while entity equality follows another stable identity.

In databases supporting partial unique indexes, uniqueness can be enforced for active records; however, that **does not make the business code immutable across history**.

This demonstrates why choosing `equals` must consider historical data and key-reuse policy, not just current DDL.

## 22. When Should You Not Override Equality With a Natural Key?

There are many situations where natural-key equality is a poor choice:

### Natural Key Does Not Exist at Creation

For example, a voucher number assigned only upon issuance. The draft entity has no code yet; only after issuance does it receive one. If the object was already in a `Set` before receiving its code, the hash changes.

### Natural Key Can Change

Email, username, slug, or item code can be edited. A Java collection already holding the entity does not update its hash.

### Natural Key Is Unique Only at a Point in Time

Codes are reused after soft deletion or deregistration. Two distinct historical entities can share the same code.

### Natural Key Is Not Unique Within the Comparison Scope

Codes overlap across tenants, branches, fiscal years, or source systems. Omitting a scope component in equality causes two different entities to be treated as one.

### Natural Key Requires Lazy Queries to Compute

If equality has to read `entity.getParent().getBusinessCode()` across a lazy association, comparing objects can trigger SQL, detached proxy errors, or relationship recursion. Avoid depending on complex associations or store an immutable scalar key instead.

### Source Data Is Uncontrolled

If imported data lacks normalization conventions, has duplicate/missing codes, or is updated outside Hibernate, do not build equality on unreliable attributes.

### Need to Distinguish Two Transient Objects Even With the Same Business Key

Some workflows create separate draft records and validate duplicates later. If two drafts with the same code are still two separate units to process, code-based equality could lose one when placed into a Set.

In these cases, you can keep default reference equality or use a carefully designed identifier-based strategy, depending on domain requirements.

## 23. At Which Abstraction Layer Should the Equality Criterion Live?

Sometimes the application does not need to alter `Entity.equals`, only **compare natural keys in a specific use case**.

### Approach 1: Define an Explicit Helper

```java
public boolean hasSameExternalKey(ExternalAccount other) {
    if (other == null) {
        return false;
    }
    return Objects.equals(
               getSourceSystem(), other.getSourceSystem())
        && Objects.equals(
               getExternalAccountCode(),
               other.getExternalAccountCode());
}
```

This method expresses "same source key" without forcing every Java collection to treat the two objects as `equals`.

### Approach 2: Use a Key Value Object

```java
ExternalAccountKey aKey = a.externalKey();
ExternalAccountKey bKey = b.externalKey();

boolean same = aKey.equals(bKey);
```

If the key is a record/immutable class, equality work is decoupled from the entity lifecycle.

### Approach 3: Use a `Comparator` for Sorting

```java
Comparator<ExternalAccount> byExternalKey =
    Comparator.comparing(ExternalAccount::getSourceSystem)
        .thenComparing(ExternalAccount::getExternalAccountCode);
```

A `Comparator` is used for ordering or comparing by specific criteria. Be careful with `TreeSet`: it determines duplicate elements via `compare(...) == 0`, not `equals`. If the comparator uses only display name, two accounts with the same name can be wrongly dropped.

### Approach 4: Query the Database by Natural Key

If the real goal is knowing whether a record exists:

```java
ExternalAccount account = session
    .byNaturalId(ExternalAccount.class)
    .using("sourceSystem", "ERP")
    .using("externalAccountCode", "ACC-009")
    .load();
```

This is a query operation, not calling `equals` in Java. Picking the right tool for the job makes the code clearer.

## 24. Domain Examples: Stable Natural Key or Not?

Consider these eight models:

| Entity | Candidate natural key | Assessment |
| --- | --- | --- |
| `Currency` | Currency code from a governed catalog | Can be suitable if the application mandates codes never change and are never reused |
| `ExternalAccount` | `(sourceSystem, externalCode)` | Suitable if the source system commits to immutability/uniqueness |
| `Customer` | Email | Usually unsuitable because it can change/be reused |
| `Product` | SKU | Suitable only when SKU is a genuinely immutable identifier |
| `Invoice` | Invoice number | Must evaluate tenant/year scope and when the number is issued |
| `BlogPost` | Slug | Unsuitable if editors can change the slug |
| `TenantMembership` | `(tenantId, userId)` | Can be suitable if membership is not reused with the same identity across multiple joins |
| `EventLog` | Timestamp | Usually not unique enough and can collide |

### Case 1: Fixed Code Catalog

A `currency_units` table has a `code` like `USD`, `EUR`. If the domain manages catalog versions so codes never change over the entity's lifetime, this can be a good key.

However, in accounting systems spanning decades, a currency code can be replaced or retired. History and code-reuse rules must be defined. Do not assume every external standard code is absolutely immutable forever.

### Case 2: Customer Account

Email is normally a contact attribute and can carry a unique constraint while active, yet it is not a permanent identity for a person or organization. When a customer changes email, primary key `id` stays the same. If `equals` compares email, the same customer before and after the change can suddenly be treated as different.

### Case 3: Membership Relationship

A membership may have the pair `(tenantId, userId)`. If the application treats one membership as unique and continuous, this pair can be a natural key. However, if a user leaves an organization and rejoins, creating **a new membership record** with separate history, the two memberships do not necessarily share a single business identity. A separate `membershipId` may be needed.

**Lesson:** uniqueness in a single data snapshot is not enough; evaluate the entire business lifecycle.

## 25. Impact on APIs, DTOs, and Serialization

A Hibernate entity does not have to be the DTO returned from a REST API. An entity with natural-key `equals/hashCode` can still be mapped to a DTO containing:

```java
public record AccountResponse(
    Long id,
    String sourceSystem,
    String externalCode,
    String displayName
) {}
```

This lets the API expose both the technical key and business key clearly without coupling clients to which fields Java `equals` uses.

If the system publishes events or exchanges data across microservices, define the **ID contract**:

- Do events use a global surrogate ID or a natural key?
- Does the natural key sufficiently distinguish tenant/source?
- If a key changes, is there an alias/migration message?
- Do consumers use the key as a Map/cache key?
- Must data preserve identity after system merges?

Do not rely on `toString()` or JSON serialization of entities to answer those identity questions. Domain keys should be modeled explicitly in DTO/event schemas.

## 26. Testing Equality Behavior Across the Lifecycle

For an entity using an immutable natural key, write **illustrative scenarios** to reason about behavior before using it in a Set/Map.

### Two New Objects With the Same Key

```java
ExternalAccount a =
    new ExternalAccount("ERP", "ACC-001", "A");
ExternalAccount b =
    new ExternalAccount("ERP", "ACC-001", "B");

assert a.equals(b);
assert a.hashCode() == b.hashCode();
```

### Two Objects With Different Keys

```java
ExternalAccount a =
    new ExternalAccount("ERP", "ACC-001", "A");
ExternalAccount b =
    new ExternalAccount("ERP", "ACC-002", "B");

assert !a.equals(b);
```

### Hash Unchanged When Non-Identity Fields Change

```java
ExternalAccount a =
    new ExternalAccount("ERP", "ACC-001", "Old Name");

int hashBefore = a.hashCode();
a.renameDisplayName("New Name");

assert hashBefore == a.hashCode();
```

### Object Placed in `HashSet` Then Persisted

```java
ExternalAccount a =
    new ExternalAccount("ERP", "ACC-001", "A");

Set<ExternalAccount> set = new HashSet<>();
set.add(a);

entityManager.persist(a);

// Assuming persist succeeds and natural key is immutable.
assert set.contains(a);
```

This illustrates the advantage over a hash code based on a late-generated ID.

### Equality Across Sessions

Create a record and commit; then load the record in two independent Sessions/transactions. The objects can be `!=` by reference yet `equals` is `true` if the natural keys match. Ensure the entity/proxy already has key data and the Session is still appropriate when accessing getters.

### Testing Proxies and Detached State

In an environment with lazy proxies, compare a loaded entity with an uninitialized reference; inspect query impact and how equality behaves when detached. Do not assume a single Java snippet handles every proxy/inheritance mapping.

The `assert` examples above illustrate expected behavior; Java assertions must be enabled if run directly. In real test projects, use a framework like JUnit so checks are explicit and independent of JVM flags.

## 27. Common Mistakes

### Mistake 1: Using a Mutable Code as the Hash Code

`username`, `email`, or `slug` gets edited after the object is already inside a `HashSet`. `contains/remove` can return false because the hash bucket no longer matches.

**Resolution:** if the key is not immutable, do not use it for entity `hashCode`. You can compare by ID or a value object for a specific use case.

### Mistake 2: Natural Key Unique Only Per Tenant, but Equality Omits Tenant

Two entities `(ACME, ACC-001)` and `(BETA, ACC-001)` are treated as equal, dropping one element when added to a Set.

**Resolution:** include tenant/source in the comparison key and unique constraint; or use an appropriate global ID.

### Mistake 3: Overriding Only `equals`, Not `hashCode`

Two objects equal by business key have different hashes, violating the Java contract.

**Resolution:** always design both methods together on the same stable values.

### Mistake 4: Two Transient Entities With Null Keys Treated as Equal

`Objects.equals(null, null)` returns `true`. If `equals` only compares an unassigned `code` field, two new entities can be treated as duplicates even though they are two distinct drafts.

**Resolution:** require the key in the constructor/factory or treat as equal only when the key is valid and non-null.

### Mistake 5: Mixing the Natural Key With Other Mutable Fields

`equals` compares both `code` and `displayName`. When a user changes the name, objects with the same business identity suddenly become unequal.

**Resolution:** use only fields that genuinely define identity; do not compare status, balance, update timestamps, or mutable associations.

### Mistake 6: Accessing Fields Directly on a Hibernate Proxy

`equals` reading `that.code` on an unhydrated proxy may not behave the same as comparing two loaded entities.

**Resolution:** consider access via getters and proxy behavior, while keeping in mind getters can trigger initialization.

### Mistake 7: Rigid `getClass()` Checks With Proxies

A proxy subclass has a different Java runtime class from a fully loaded entity; rigid class-equality checks can return false.

**Resolution:** establish a concrete persistent-type comparison policy suited to proxies/inheritance rather than copying mechanically.

### Mistake 8: Using `instanceof` for a Hierarchy While Ignoring Subtypes

Two subclasses with the same natural key are treated as equal even though the domain treats them as two different entity types. This can break symmetry when a subclass adds comparison criteria.

**Resolution:** design equality at the right level of the hierarchy and test symmetry/transitivity.

### Mistake 9: Thinking `@NaturalId` Auto-Generates `equals/hashCode`

The annotation only adds Hibernate metadata; it does not change `Object.equals` behavior.

**Resolution:** write or configure equality explicitly; verify the domain decision first.

### Mistake 10: Using `@Column(unique = true)` While Missing the Production Constraint

The annotation may be used during schema generation, while the production database is managed by separate migrations; duplicate records can still be inserted if the actual constraint does not exist.

**Resolution:** inspect/migrate the real unique constraint in the DB rather than relying only on entity annotations.

### Mistake 11: Reading a Natural Key Through a Lazy Relation in `equals`

`equals` calls `getParent().getCode()`, leading to N+1 queries or `LazyInitializationException` when detached.

**Resolution:** prefer a scalar key stored directly and immutably; or use a value object outside the entity.

### Mistake 12: Natural Key Reused After Soft Delete

Two different historical records share the same key and are treated as equal.

**Resolution:** consider uniqueness across time; use a surrogate ID or a version/epoch component sufficient to distinguish them if required by the domain.

### Mistake 13: Using Only an In-Memory Set to Prevent Duplicates Across Requests

Two independent transactions concurrently persist entities with the same natural key.

**Resolution:** database constraints and a concurrency-safe uniqueness handling strategy.

### Mistake 14: Letting Lombok `@Data` Compare All Associations

`equals/hashCode` touches lazy collections, risking recursion and extra queries.

**Resolution:** specify equality fields explicitly and keep mutable/lazy associations out of comparisons.

### Mistake 15: Treating Natural ID and Primary Key as the Same

An entity has `id=1258` and `externalCode=ACC-001`. Changing or using a natural key does not mean `find(Entity.class, "ACC-001")` is valid when `@Id` is `Long`.

**Resolution:** distinguish `find` by PK from `byNaturalId`/queries by business key.

## 28. Checklist for Deciding Whether to Use an Immutable Natural Key for `equals`/`hashCode`

Before choosing a field or set of fields for object equality, ask:

| Question | If the answer is "no" |
| --- | --- |
| Does the key exist before the entity is used in a Set/Map? | Should not be used as a lifecycle-wide stable hash |
| Is the key truly immutable for the entire life of the entity? | Unsuitable for entity `hashCode` |
| Is the key unique within the comparison scope? | Must add tenant/source or pick another key |
| Can the key ever be reissued to another entity? | Insufficient to identify entity across history |
| Is key normalization consistent with the database? | Java equality and constraints may diverge |
| Is the key stored in scalar fields without complex lazy queries? | Equality may be unstable/costly in SQL |
| Do entity inheritance/proxies have clear type-comparison rules? | Must resolve before overriding |
| Does the DB actually have a matching unique constraint? | Cannot protect uniqueness across transactions |
| Does natural-key equality match the domain's meaning of "same entity"? | Compare the key only in specific use cases; do not override entity equality |
| If an external source code changes, is there a migration/alias strategy? | Natural key may become brittle coupling |

If all core conditions are met, an immutable natural key is a strong equality strategy. If even one or two foundational conditions fail, an ID-based option or comparison via an external business-key value object may be safer.

## 29. Self-Check Questions

**1. How does a natural key differ from a surrogate key?**

A natural key carries identifying meaning in the domain, such as a source-system and account-code pair; a surrogate key is a technical value like `id BIGINT` generated to identify a record. An entity can have both.

**2. When is a natural key suitable for `equals/hashCode`?**

When the key is assigned before the entity is used, never changes throughout its lifecycle, is unique within the right scope, has consistent normalization, and is protected in the database.

**3. Why might an email with a unique constraint still be unsuitable?**

Unique does not mean immutable. Email can change or be reused; hashing by email can break `HashSet`/`HashMap` when email changes.

**4. Does `@NaturalId` automatically override `equals`?**

No. It is Hibernate-specific metadata for natural identifiers and lookup APIs. Java equality is still decided by the class.

**5. When `@Id Long id` and `@NaturalId String code` coexist, which key does Hibernate `find(Entity.class, id)` use?**

`find` uses the `@Id` primary key. Natural keys have separate APIs or queries.

**6. Should two accounts in different tenants with the same `accountCode` be equal?**

No, if tenant is part of the identification scope. Equality must include the tenant or use another global ID.

**7. Why must you override `hashCode` as well when overriding `equals`?**

Java requires equal objects to have equal hash codes. Violating this causes hashed collections to misbehave.

**8. How do Hibernate proxies affect equality?**

Proxies can be subclasses with lazy state; naive `getClass()` checks or unguarded field/getter access carry risks. A clear proxy/inheritance policy is needed, avoiding unexpected queries.

**9. What is the advantage of putting an entity with an immutable natural key into a `HashSet` before persist?**

Because the key and hash are already stable, the database assigning an ID after persist does not change the hash, so the collection can still find the object.

**10. If a business code is mutable, how can you still compare by natural key without overriding `equals`?**

Yes. Use a `hasSameBusinessKey` method, a key value object, or a specialized comparator for that use case, while keeping another strategy for entity equality.

**11. Why is `@Column(updatable = false)` not enough to guarantee immutability?**

It primarily controls Hibernate-generated SQL UPDATEs and does not prevent direct SQL, migrations, or business rule changes. Immutability must be enforced across domain logic and data operations.

**12. Is a natural key that is unique in the system today but reusable after soft deletion suitable for equality across history?**

Not necessarily. Two distinct entities at two different times can carry the same key. A surrogate ID or a sufficiently distinguishing criterion is needed.

## 30. Key Takeaways

- **Hibernate entity identity and Java equality are two different concepts.** `@Id` is used for persistence identification; `equals/hashCode` is defined by Java code.
- **A natural key is truly suitable for equality only when immutable and unique within the right scope.** Current uniqueness is insufficient if the key can change or be reused.
- **A natural key stable before `persist` avoids hash changes when the database assigns `@GeneratedValue`.**
- **`@NaturalId` is a Hibernate feature for declaring/looking up natural keys; it does not implement Java equality.**
- **`equals` and `hashCode` must be consistent** and not depend on mutable fields or complex lazy associations without a clear reason.
- **Proxies, inheritance, transient, and detached states** make entity equality more complex than equality on ordinary value objects.
- **Tenant/source scope and normalization** are part of identity when a business key is not globally unique.
- **Database unique constraints** protect uniqueness across concurrent transactions, complementing Java equality.
- If a natural key is not durable, **do not force it into entity equality**; compare by surrogate ID or use an immutable key object for specific business operations.

The value of this strategy lies in consistency: if the domain already has a key that is truly immutable, always present before use, sufficient to distinguish entities, and enforced by the database, using that key to implement `equals/hashCode` can make Hibernate object identity clear and stable. Otherwise, choosing a different comparison strategy is better design, not a missing annotation.
