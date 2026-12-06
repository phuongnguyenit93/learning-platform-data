# Filter Effects When Loading by Identifier or Through Associations Across Hibernate Versions

## 1. The Problem: Queries Hide Data, Yet `find(id)` Still Reads It?

Suppose an account management application has an `active_status` column:

```sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    account_number VARCHAR(40) NOT NULL,
    active_status BOOLEAN NOT NULL,
    balance NUMERIC(18, 2) NOT NULL
);

INSERT INTO accounts VALUES
    (1, 101, 'A-001', TRUE,  5000.00),
    (2, 101, 'A-002', FALSE,  900.00),
    (3, 101, 'A-003', TRUE,   100.00);
```

In the UI, users should only see active accounts. A developer enables a Hibernate filter:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);
```

Query:

```hql
select a from Account a order by a.id
```

returns only IDs 1 and 3. Yet on some versions/configurations:

```java
Account account = session.find(Account.class, 2L);
```

can still return the inactive account.

Similarly, a `Customer` with a `@ManyToOne Account` attribute can load an Account that the filter excluded from lists. Meanwhile, `customer.getAccounts()` via a `@OneToMany` collection can still be filtered by the filter.

This is not simply a Hibernate bug. Different data-loading paths have different semantics, and Hibernate **added new options in later versions** to apply filters to key-based loads.

**Goal of this lesson:** distinguish *entity queries*, *direct primary-key loading*, *to-one loading*, *collection loading*, *Persistence Context/caching*, and the changes across **Hibernate 6.5 → 6.6 → 7.x**. This helps avoid designing soft delete or tenant security around the false assumption that filters always apply at every entry point.

## 2. What Is a Filter and What Is Its Scope?

Hibernate `@Filter` is a mechanism that adds dynamic SQL conditions to query operations supported by the mapping once a **named filter** is enabled for the current Hibernate `Session`.

There are typically three parts:

1. `@FilterDef`: declares the filter name, parameters, and certain policies.
2. `@Filter`: attaches that filter to an entity or collection role and specifies the SQL condition.
3. `Session.enableFilter(...)`: enables the filter and supplies parameters before executing queries.

Example:

```java
import jakarta.persistence.*;
import org.hibernate.annotations.Filter;
import org.hibernate.annotations.FilterDef;
import org.hibernate.annotations.ParamDef;
import java.math.BigDecimal;

@Entity
@Table(name = "accounts")
@FilterDef(
    name = "activeAccount",
    parameters = @ParamDef(
        name = "active",
        type = Boolean.class
    )
)
@Filter(
    name = "activeAccount",
    condition = "active_status = :active"
)
public class Account {

    @Id
    private Long id;

    @Column(name = "account_number")
    private String accountNumber;

    @Column(name = "active_status")
    private boolean active;

    @Column(name = "balance")
    private BigDecimal balance;

    protected Account() {}

    public Long getId() { return id; }
    public boolean isActive() { return active; }
}
```

Inside a transaction:

```java
Session session = entityManager.unwrap(Session.class);

session.enableFilter("activeAccount")
       .setParameter("active", true);

List<Account> accounts = session.createQuery(
    "select a from Account a order by a.id",
    Account.class
).getResultList();
```

When the filter is enabled, Hibernate can generate an equivalent condition:

```sql
SELECT *
FROM accounts a
WHERE a.active_status = TRUE
ORDER BY a.id;
```

However, this **does not mean** Hibernate installs a database policy blocking all access to `active_status = FALSE` rows. Filters only affect supported SQL paths executed within a session where the filter is active.

## 3. Viewing One Entity Across Multiple Loading Paths

The same Account can be loaded via:

| Path | Example | Characteristics |
|---|---|---|
| HQL/JPQL entity query | `select a from Account a` | SQL query can apply enabled filters |
| Criteria query | `criteriaQuery.from(Account.class)` | Similar to entity query depending on mapping |
| Load by primary key | `em.find(Account.class, id)` | Hibernate filters **do not apply by default** in many versions; new option since 6.6 |
| Hibernate load-by-id | `session.byId(Account.class).load(id)` | Identifier lookup path; consider `applyToLoadByKey` |
| Reference/proxy | `em.getReference(Account.class, id)` | May not run SQL immediately; condition evaluated on initialization |
| To-one association | `order.getAccount()` with `@ManyToOne` | Target often loaded by identifier; risks bypassing filter by default |
| To-many collection | `customer.getAccounts()` with `@OneToMany` | Filter on collection role usually applies when collection loads |
| JOIN in query | `join fetch c.account` | SQL shape differs from lazy by-key; inspect generated SQL |
| Native SQL/JDBC | `select * from accounts` | Does not inherit Hibernate `@Filter` automatically |

Therefore, avoid the generic question "Does the filter work?" and ask instead:

> Which filter, placed on the entity or collection, enabled when, using what exact load operation, whether SQL actually ran, and on which Hibernate runtime version?

## 4. Version Milestones Table: Critical Changes to Know

| Hibernate ORM | Dynamic filter | `autoEnabled` | `applyToLoadByKey` | Native soft delete |
|---|---|---|---|---|
| 5.x and 6.0–6.3 | Has `@FilterDef`/`@Filter` | Lacks 6.5+ API | No `@FilterDef` option like 6.6 | Typically custom/filter/static conditions |
| **6.4** | Yes | Lacks 6.5 `autoEnabled` | No `applyToLoadByKey` option | **`@SoftDelete` introduced** |
| **6.5** | Yes | **Has `autoEnabled`** | **Not present** in 6.5 Javadocs | Has `@SoftDelete` |
| **6.6** | Yes | Yes, supports parameter resolver | **Has `applyToLoadByKey`** (incubating) | Has `@SoftDelete` |
| **7.x** | Yes | Yes | Yes; default remains `false` in 7.x Javadocs | Yes; API continues evolving |

These are **API/semantics milestones** to know; do not assume every patch release or dialect emits identical SQL. Check your actual Hibernate ORM runtime version, especially when Spring Boot manages dependency versions.

### Differences Between 6.5 and 6.6

`FilterDef` **6.5** Javadocs include `autoEnabled` but not `applyToLoadByKey`.

**6.6** Javadocs added `applyToLoadByKey`, defaulting to `false`, allowing a filter to affect entity loads by identifier. **7.0–7.4** Javadocs continue documenting this feature and `EntityFilterException`.

Therefore, code like:

```java
@FilterDef(
    name = "minimumAmount",
    applyToLoadByKey = true
)
```

**cannot be copied verbatim into Hibernate 6.5**. It requires a version containing that annotation member, such as 6.6 or 7.x.

## 5. Default Behavior: Queries Are Filtered, `find(id)` May Not Be

Definition:

```java
@FilterDef(
    name = "activeAccount",
    parameters = @ParamDef(
        name = "active",
        type = Boolean.class
    )
)
@Filter(
    name = "activeAccount",
    condition = "active_status = :active"
)
@Entity
public class Account {
    @Id Long id;
    boolean active;
}
```

When executing:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

List<Account> found = session.createQuery(
    "from Account a order by a.id",
    Account.class
).getResultList();
```

Hibernate can return `[Account#1, Account#3]`, excluding `Account#2`.

Under the same filter configuration, if run in a **fresh Persistence Context not yet containing ID 2**:

```java
Account byId = session.find(Account.class, 2L);
```

in Hibernate with the default `applyToLoadByKey = false`, direct lookup by primary key **is not excluded merely because a dynamic filter is enabled**. This is explicitly documented in `FilterDef` 6.6/7.x.

### Why Did Hibernate Design It This Way?

Identifier lookups and to-one associations are built on the assumption that the target row exists by foreign key/identity. If a filter makes a target vanish from the object graph:

- A `@ManyToOne(optional = false)` would look as if its target were missing.
- Nullifying an association could lead to overwriting the foreign key.
- Hibernate would have to distinguish "row truly does not exist" from "row hidden by filter".

Hence query-level filtering semantics are not applied indiscriminately to all identity lookups by default.

## 6. Different SQL for HQL Queries vs Identifier Lookups

An entity query with the filter enabled:

```hql
select a
from Account a
where a.id = :id
```

can generate:

```sql
SELECT a.id, a.active_status
FROM accounts a
WHERE a.id = ?
  AND a.active_status = TRUE;
```

However:

```java
session.find(Account.class, id);
```

with the defaults in Hibernate 6.6/7.x can generate:

```sql
SELECT a.id, a.active_status
FROM accounts a
WHERE a.id = ?;
```

The two APIs **do not share the same filter contract**, even though both return an `Account` for the same `id`.

### Security Pitfall

If a developer tests only:

```java
repository.findAll()
```

sees the account hidden, and assumes:

```java
repository.findById(id)
```

must also hide it, an endpoint `GET /accounts/{id}` can unintentionally expose restricted data.

**Dynamic filters do not replace authorization.** Every sensitive read path must be tested through the exact API used; strong tenant isolation requires database RLS, schema/database isolation, or a policy consistently enforced at a trusted access layer.

## 7. Hibernate 6.6+: `applyToLoadByKey = true`

If a filter must apply to direct key-based loads, `@FilterDef` supports the option:

```java
@FilterDef(
    name = "minimumBalance",
    parameters = @ParamDef(
        name = "amount",
        type = BigDecimal.class
    ),
    applyToLoadByKey = true
)
@Filter(
    name = "minimumBalance",
    condition = "balance > :amount"
)
@Entity
@Table(name = "accounts")
public class Account {
    @Id private Long id;
    private BigDecimal balance;
}
```

In a fresh session:

```java
session.enableFilter("minimumBalance")
       .setParameter("amount", new BigDecimal("1000.00"));

Account high = session.find(Account.class, 1L);
Account low = session.find(Account.class, 2L);
```

With data:

```text
Account#1: balance = 5000
Account#2: balance = 900
```

in a test hitting real SQL without the entities already in the Persistence Context:

```text
high != null
low  == null
```

Conceptual SQL for ID 2:

```sql
SELECT *
FROM accounts a
WHERE a.id = 2
  AND a.balance > 1000;
```

`applyToLoadByKey` is declared on the **filter definition**, not as an argument to each `find` call. It takes effect whenever that filter is enabled and applicable to the mapping.

### Caution Around `@Incubating`

Javadocs in 6.6/7.x mark this option `@Incubating`. When upgrading versions, recheck the API, bug fixes, and behavior on specific association mappings.

## 8. `applyToLoadByKey` Does Not Evict Already-Loaded Data from the Session

Try:

```java
Account inactive = session.find(Account.class, 2L);

session.enableFilter("activeAccount")
       .setParameter("active", true);

Account again = session.find(Account.class, 2L);
```

If `inactive` was already loaded into the **first-level Persistence Context**, Hibernate can return the same managed instance when looking up ID 2. Enabling the filter afterward **does not automatically evict a managed entity** from memory.

This remains true even when the filter is configured with `applyToLoadByKey = true`: filters act as conditions when Hibernate executes a load/query path; they are not a retroactive sweep deleting resident objects.

### Consequences

Do not run:

```java
session.enableFilter("tenantFilter")
       .setParameter("tenantId", newTenantId);
```

midway through a Session that already loaded entities from another tenant assuming old data is invalidated.

**Switching tenants/filter parameters mid-unit of work is dangerous territory.** Use a fresh Session/Persistence Context for each tenant or policy scope rather than reusing a context holding entities no longer permitted to be viewed.

## 9. Enable Filters Before the First Query

Good pattern:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        session.enableFilter("activeAccount")
               .setParameter("active", true);

        List<Account> visible = session.createQuery(
            "from Account",
            Account.class
        ).getResultList();

        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
```

In practice, filter configuration must happen **before any read operation that could populate objects/collections in the Persistence Context**, unless the filter is properly `autoEnabled`.

### The "Late Enable" Problem

```java
Customer c = session.find(Customer.class, 101L);
int before = c.getAccounts().size(); // Collection already initialized.

session.enableFilter("activeAccount")
       .setParameter("active", true);

int after = c.getAccounts().size();
```

An already-initialized collection does not automatically refresh merely because a filter was enabled. `after` can still equal `before`.

**Enabling/disabling a filter is not a method to refresh an entity graph.**

## 10. `@OneToMany` Collections: A Very Common Case Where Filters Work

Suppose:

```java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    private Long id;

    @OneToMany(mappedBy = "customer", fetch = FetchType.LAZY)
    @Filter(
        name = "activeAccount",
        condition = "active_status = :active"
    )
    private List<Account> accounts = new ArrayList<>();

    public List<Account> getAccounts() { return accounts; }
}
```

Elsewhere there is a `@FilterDef` for `activeAccount` with a Boolean parameter.

When executing:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

Customer customer = session.find(Customer.class, 101L);
List<Account> accounts = customer.getAccounts();
accounts.size(); // Initializes if collection is lazy.
```

Hibernate can generate:

```sql
SELECT *
FROM accounts a
WHERE a.customer_id = 101
  AND a.active_status = TRUE;
```

With the sample data, the collection contains only `Account#1` and `Account#3`.

### Subtlety

`Customer` loaded by ID **does not need to carry Account's filter**. Afterward, Hibernate loads the collection via a query carrying the condition on the collection role.

This is why the same application can observe:

```text
session.find(Account.class, 2) -> finds Account#2
customer.getAccounts()         -> omits Account#2
```

The two results differ because **the loading path and filter attachment point differ**.

## 11. Entity-Level Filters and Collection-Level Filters Are Not the Same

Entity-level:

```java
@Entity
@Filter(
    name = "activeAccount",
    condition = "active_status = :active"
)
public class Account { /* ... */ }
```

Collection-level:

```java
@OneToMany(mappedBy = "customer")
@Filter(
    name = "activeAccount",
    condition = "active_status = :active"
)
private List<Account> accounts;
```

| Placement | Primary meaning |
|---|---|
| `@Filter` on Account entity | Condition for filtered SQL/query paths when loading Account |
| `@Filter` on `Customer.accounts` | Condition for SQL collection loads on that role |
| `@FilterJoinTable` | Condition applied to rows of the collection's **join table** |

**Do not assume** placing a filter solely on the target entity produces the right collection constraints across all fetch strategies. Design mappings and integration tests for important loading paths, especially to-many, many-to-many, and join fetches.

### Do Not Confuse SQL Conditions with HQL

`@Filter(condition = "active_status = :active")` uses the **SQL column name** `active_status`, not the Java field name `active`.

If an entity property is `createdAt` mapped to physical column `created_at`, the filter condition must reference the column matching the SQL/table alias of the mapping.

## 12. Filters on `@ManyToMany` and `@FilterJoinTable`

Suppose `User` has many `Group`s via a join table:

```text
users
groups
user_group_memberships
  user_id | group_id | membership_active
```

If only active memberships should be fetched, the condition lives on the **join table**:

```java
@ManyToMany(fetch = FetchType.LAZY)
@JoinTable(
    name = "user_group_memberships",
    joinColumns = @JoinColumn(name = "user_id"),
    inverseJoinColumns = @JoinColumn(name = "group_id")
)
@FilterJoinTable(
    name = "activeMembership",
    condition = "membership_active = true"
)
private Set<Group> groups = new HashSet<>();
```

`activeMembership` must be declared via `@FilterDef`.

If the condition is `groups.status = 'ACTIVE'`, it lives on the **target table**, so it needs a mapping/filter targeting the entity/collection entries properly rather than mistakenly targeting the join table column.

### Desired Query Example

```sql
SELECT g.*
FROM user_group_memberships m
JOIN groups g ON g.id = m.group_id
WHERE m.user_id = ?
  AND m.membership_active = TRUE;
```

`@FilterJoinTable` expresses the restriction on `m`. It does not replace an additional filter on `g` if Group status must also be checked.

## 13. To-One `@ManyToOne`: Why Can the Target "Slip Past" the Filter?

Example:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "account_id", nullable = false)
    private Account account;

    public Account getAccount() { return account; }
}
```

Database:

```text
Order#9001.account_id = 2
Account#2.active_status = FALSE
```

When running:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

PurchaseOrder order = session.find(PurchaseOrder.class, 9001L);
Account account = order.getAccount();
account.getAccountNumber();
```

if the default filter does not apply to to-one identifier fetching, Hibernate can load `Account#2` even though `active_status = FALSE`.

This is the semantics documented in `FilterDef` 6.6/7.x Javadocs: **by default, filters do not apply to `@ManyToOne` target lookups or `find()`**.

### Why Is Misunderstanding This Dangerous?

An Accounts list screen might hide inactive accounts, yet an Order detail page still exposes the inactive account through the relation.

If the business only wants "a list of selectable accounts", this behavior may make sense: historical Orders still need to reference closed Accounts.

If the policy is "never read inactive account data under any circumstances", this behavior is unsafe and needs another security boundary or explicitly designed load policy.

## 14. To-One with `applyToLoadByKey = true`: `EntityFilterException`

Change the filter definition:

```java
@FilterDef(
    name = "activeAccount",
    parameters = @ParamDef(
        name = "active",
        type = Boolean.class
    ),
    applyToLoadByKey = true
)
```

When Order#9001 references Account#2 but the filter excludes Account#2:

```text
Order#9001.account_id = 2
Account#2 exists physically
Account#2 is excluded by activeAccount filter
```

If Hibernate must load the to-one target by key and the filter excludes it, it can throw:

```text
org.hibernate.EntityFilterException
```

This is a Hibernate exception extending `EntityNotFoundException`; it indicates **the target object was excluded by a filter on a to-one association**, not merely that the database row does not exist.

### Why Not Return Null for Every To-One?

If an association has a real foreign key in the DB and the ORM silently turned the reference into `null` due to a filter:

```java
order.getAccount() == null;
```

then flushing a modified entity could cause Hibernate to interpret the association as cleared and write `account_id = NULL`, destroying the link.

Therefore, when `applyToLoadByKey = true` filters out a to-one target, Hibernate signals an error rather than silently nullifying it.

### Does the Exception Always Occur When Loading Order?

Not necessarily. With `fetch = LAZY`, the target may only initialize upon access. With EAGER/join fetch, the SQL shape differs and detection timing can change.

**Failure timing depends on fetch strategy, mapping, and version**, so test the exact path rather than only `session.find(PurchaseOrder, id)`.

## 15. Do Not Use `@NotFound(IGNORE)` to "Fix" Filtered To-One Associations

Hibernate has the annotation:

```java
@NotFound(action = NotFoundAction.IGNORE)
```

Some codebases use it to convert missing targets into `null`. However, the Hibernate User Guide 6.6 specifically warns: combining `@NotFound(IGNORE)` with an `applyToLoadByKey = true` filter can **nullify the association when the target is filtered**, and subsequent flushing can update the FK to NULL and cause data loss.

### Why Is This a Modeling Error?

Suppose:

```text
Order.account_id = 2
Account#2 still exists, only hidden by policy
```

If the Java model shows:

```text
Order.account = null
```

then the model **equates "not allowed to see" with "no relationship exists"**.

This can break:

- Referential integrity.
- Business history.
- Not-null foreign keys.
- Billing or ownership logic.

**Do not use `@NotFound(IGNORE)` as a default workaround for security/soft-delete filters.** If an association may be hidden, design a DTO/reference view or dedicated policy while keeping foreign key semantics intact.

## 16. `optional = true` Does Not Mean "Filtered Targets Become Null Safely"

`@ManyToOne(optional = true)` allows a nullable relationship in the domain; it **does not define** a policy stating "if the target is filtered, Hibernate should clear the link".

Example:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
private Account preferredAccount;
```

If `preferred_account_id = 2` genuinely exists, yet Account#2 is excluded by a filter, the semantics still differ from `preferred_account_id IS NULL`.

When `applyToLoadByKey = true` is used, a to-one association may throw `EntityFilterException` to distinguish those two states.

### API Option When Hiding Targets

You do not have to return an entity:

```java
public record PreferredAccountView(
    Long accountId,
    boolean visible,
    String accountNumber
) {}
```

A service can:

1. Read the foreign key under an appropriate policy.
2. Check permissions/visibility.
3. Return `visible=false` or omit target fields.
4. Never modify the entity's foreign key just because the target is hidden.

Whether `accountId` itself may be returned is also a security decision, not safe by default.

## 17. `@OneToOne` Is Also a To-One Association to Check

For:

```java
@OneToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "profile_id")
private CustomerProfile profile;
```

if `CustomerProfile` is filtered:

- By default it filters entity queries, not necessarily direct target-by-key loads.
- With `applyToLoadByKey=true`, a filtered target may trigger `EntityFilterException`.
- `optional`, owning side, and lazy support affect load timing.
- Shared primary keys with `@MapsId` also have distinct identity/relationship semantics.

Never assume `@OneToOne` and `@OneToMany` handle "hidden targets" identically just because both start with "One".

## 18. LAZY and EAGER Change the SQL Path

### LAZY

```java
@ManyToOne(fetch = FetchType.LAZY)
private Account account;
```

The system may:

1. Load Order.
2. Hold a proxy/reference for Account.
3. Upon calling `getAccount().getAccountNumber()`, load Account by key.
4. Apply or skip filters depending on version/`applyToLoadByKey`.

### EAGER

```java
@ManyToOne(fetch = FetchType.EAGER)
private Account account;
```

Hibernate may use a join or secondary select depending on query/fetch plan. Filter behavior can be affected by SQL join shape; for instance, an inner join to an excluded target can cause **the entire parent row to disappear** from query results.

### Do Not Deduce Behavior from a Single Annotation

`FetchType.LAZY/EAGER` is a hint about timing, not a guarantee over all SQL emitted by Hibernate. `EntityGraph`, HQL join fetch, batch fetching, and bytecode enhancement can all influence execution.

For critical filters, test:

- `find` root + accessing the lazy association.
- HQL select root + join fetch.
- `EntityGraph`.
- Direct query on the target entity.
- Loading in an empty Session vs a Session already holding the target.

## 19. HQL JOIN FETCH Is Not Identical to Lazy To-One Access

Example:

```hql
select o
from PurchaseOrder o
join fetch o.account a
where o.id = :orderId
```

The generated SQL is a joined query, not necessarily equivalent to:

```java
PurchaseOrder o = session.find(PurchaseOrder.class, orderId);
Account a = o.getAccount();
a.getAccountNumber();
```

If filters apply to the joined target or query conditions, `INNER JOIN` can drop the entire Order if the target Account fails the filter; `LEFT JOIN` may keep the Order with association behavior that must be observed.

**Do not state an absolute rule that all JOIN FETCHes always apply or ignore filters the same way.** Restriction placement in ON/WHERE, aliases, association mappings, and versions determine the result.

When a specific query contract is required for authorization, write explicit conditions:

```hql
select o
from PurchaseOrder o
join o.account a
where o.id = :orderId
  and a.active = true
```

Even when one query is filtered properly, another method like `find(Order)` may take a different path. Enforce permissions across **all API paths**, not just one query.

## 20. Already-Initialized Collections Are Not Automatically "Refiltered"

Example:

```java
Customer customer = session.find(Customer.class, 101L);
List<Account> all = customer.getAccounts();
all.size(); // Collection initialized while filter was off.

session.enableFilter("activeAccount")
       .setParameter("active", true);

List<Account> afterEnable = customer.getAccounts();
```

There is no reason for Hibernate to rewrite the contents of `all` using a new predicate once the collection object is initialized. `afterEnable` can still contain `Account#2`.

### Disabling the Filter Also Does Not Repopulate an Initialized Collection

```java
session.disableFilter("activeAccount");
```

if the collection was loaded as a subset, disabling the filter does not cause Hibernate to fetch previously excluded rows automatically.

### Better Practices

- Choose filter parameters before loading.
- Do not switch filters mid-unit of work while operating on a managed graph.
- Use a fresh Session/Persistence Context for different visibility scopes.
- If a fresh filtered list is needed, run an explicit DTO query rather than relying on refreshing a managed collection.

## 21. The Persistence Context Is an Identity Memory, Not an Arbitrary Query Cache

A stateful Hibernate Session maintains an identity map:

```text
(Account.class, id=2) -> Java object Account#2
```

When `find(Account, 2)` is called again, Hibernate can typically return the existing object.

This condition directly affects filter outcomes:

```text
Empty Session + filter enabled -> can query DB with filter
Session already holds Account#2 -> can return managed Account#2
```

Therefore, **no SQL appearing in the log on the second load** is not proof the filter "broke"; it shows Hibernate did not need to run SQL because the object was already in context.

A filter is not an access-control barrier that can "revoke" objects previously handed to the application.

### Should You Call `em.clear()` After Changing Filters?

`entityManager.clear()` detaches managed entities, but:

- It can discard pending changes if not flushed/committed properly.
- Old Java references still exist in application variables.
- Collection snapshots and business invariants can be disrupted.

In sensitive use cases, **a new transaction/new Session** is much easier to reason about than altering visibility policies mid-way through a Session that already performed work.

## 22. Second-Level Cache and Filters: Distinguish Entity Cache from Collection Cache

Hibernate has two layers:

1. **First-level cache (Persistence Context)**: tied to a Session, holds managed entities.
2. **Second-level cache**: shared across Sessions if entities/collections are configured for caching.

Dynamic filters have parameters that vary per session. Caching a collection containing only a subset for tenant A or `active=true` and serving it to another Session risks corrupt data.

Hibernate User Guide 6.6 explains that **you cannot combine `@Filter` and `@Cache` on the same collection mapping** when dynamic restrictions apply, because a filtered collection is unsuitable for storage as a shared collection snapshot.

### Why?

```text
Session A: filter active=true
  Customer#101.accounts -> [Account#1, Account#3]

Session B: filter off
  Customer#101.accounts -> must include [Account#1,#2,#3]
```

If the L2 cache stored only A's subset without encoding parameters/filter scope, B would receive an incomplete list.

### Entity Cache Still Needs Separate Scrutiny

Entity data in the L2 cache is not an authorization mechanism. For load-by-ID paths, cache hits and `applyToLoadByKey`/mapping behavior must be integration-tested on your exact version. Never assume `@Cache` automatically embeds tenant/active status into cache keys compatibly with custom filters.

Especially in multi-tenancy, design cache regions/keys and tenant routing properly; if strong security isolation is required, back it up with DB RLS or appropriate physical isolation.

## 23. Multiple Concurrent Filters

Example:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

session.enableFilter("minimumBalance")
       .setParameter("amount", new BigDecimal("1000"));
```

If Account has both filters attached, queries can receive both predicates:

```sql
WHERE active_status = TRUE
  AND balance > 1000;
```

However, when loading by ID, if only `minimumBalance` declares `applyToLoadByKey = true` while `activeAccount` leaves it `false`, **do not conclude both predicates apply** to identifier lookups.

### Test Case

One Account:

```text
id=2, active=false, balance=5000
```

Result:

- Entity query: excluded because `active=false`.
- Direct find: can slip past the active filter while still passing `minBalance`.

Another Account:

```text
id=3, active=true, balance=500
```

During direct find with `minimumBalance.applyToLoadByKey=true`, it can be excluded.

**Each filter definition carries its own key-loading policy**, not one global Session toggle.

## 24. `autoEnabled` Since Hibernate 6.5 Is Not `applyToLoadByKey`

These two attributes solve **two completely different problems**:

| `@FilterDef` attribute | Question it answers |
|---|---|
| `autoEnabled` | Does a new Session automatically enable the filter? |
| `applyToLoadByKey` | When enabled, does the filter apply to identifier lookups/to-one key loading? |

A filter:

```java
@FilterDef(
    name = "activeAccount",
    autoEnabled = true
)
```

**does not mean** direct `find(id)` is automatically filtered. Since `applyToLoadByKey` defaults to `false` (in 6.6+), auto-enabling only prevents forgetting `enableFilter`—it does not change load-by-key policy.

### With Parameters

In Hibernate 6.5+/6.6+/7.x, auto-enabled filters can use `@ParamDef(resolver = ... )` to supply parameter values via an appropriate `Supplier`.

Illustrative example:

```java
@FilterDef(
    name = "activeAccount",
    autoEnabled = true,
    parameters = @ParamDef(
        name = "active",
        type = Boolean.class,
        resolver = ActiveAccountSupplier.class
    )
)
@Filter(
    name = "activeAccount",
    condition = "active_status = :active"
)
@Entity
public class Account {
    @Id Long id;
    boolean active;
}

public class ActiveAccountSupplier
        implements java.util.function.Supplier<Boolean> {
    @Override
    public Boolean get() {
        return true;
    }
}
```

The resolver is managed by Hibernate via an appropriate bean/provider mechanism; check constructor/managed-bean integration for your version. If the resolver pulls tenant info from a `ThreadLocal`, ensure the tenant context is initialized **before Hibernate creates/binds the Session and runs queries**.

## 25. Why `@Filter` Alone Is Not Enough for Soft Delete

A manual soft-delete model:

```java
@Entity
@Table(name = "accounts")
@FilterDef(name = "notDeleted")
@Filter(
    name = "notDeleted",
    condition = "deleted = false"
)
public class Account {
    @Id Long id;
    @Column(nullable = false)
    boolean deleted;
}
```

Then:

```java
session.enableFilter("notDeleted");
```

List queries can hide deleted rows.

However:

- If a Session forgets to enable the filter, soft-deleted rows appear.
- When `find(id)` bypasses the filter by default, rows remain readable.
- To-one associations can point to deleted targets and load them.
- Calling `remove(entity)` **does not automatically turn into `UPDATE deleted=true`** solely because `@Filter` is present.
- Bulk/native SQL or direct JDBC bypasses the filter.

Thus `@Filter` is not a complete soft-delete solution without write-side delete policies and consistency across all load paths.

## 26. Hibernate 6.4+: `@SoftDelete` Is the Purpose-Built Mechanism

Since Hibernate ORM **6.4**, entity/collection soft deletion has native support via `@SoftDelete`:

```java
import org.hibernate.annotations.SoftDelete;
import org.hibernate.annotations.SoftDeleteType;

@Entity
@Table(name = "accounts")
@SoftDelete(strategy = SoftDeleteType.DELETED)
public class Account {

    @Id
    private Long id;

    @Column(name = "account_number")
    private String accountNumber;
}
```

With the `DELETED` strategy, the boolean indicator means:

```text
false -> row is not deleted
true  -> row is soft-deleted
```

On removal, Hibernate applies corresponding soft-delete logic and SQL loads for the mapping are designed to respect the indicator. It fits better than manually combining filters + custom delete SQL on every entity.

### Differences from `@Filter`

`@SoftDelete` is not an arbitrary per-Session toggleable dynamic filter. It is a **mapping-level visibility/deletion rule**.

In systems needing "restore deleted row" or admin access to deleted records, design a **separate controlled admin path**, possibly using native SQL or another mapping, rather than assuming `session.disableFilter` reveals `@SoftDelete` records.

### Limitations

- Supported `@SoftDelete` entity/collection configurations and strategies vary by version.
- Does not automatically make writes outside Hibernate soft-delete-aware.
- Existing data must be migrated so indicators are valid.
- To-one associations and proxy behaviors still require integration testing on the exact ORM version.

Never claim "`@SoftDelete` solves all security issues"—it solves **soft-delete lifecycle and visibility semantics within Hibernate**.

## 27. `@SQLRestriction`, `@Where`, and Dynamic Filters

Hibernate provides static SQL restrictions.

Example:

```java
@Entity
@SQLRestriction("active_status = true")
public class Account {
    @Id Long id;
}
```

`@SQLRestriction` fits when the restriction is fixed, needs no parameters, and does not need per-Session enabling/disabling.

In older Hibernate code, you may see `@Where(clause = "...")`; this annotation is deprecated in newer versions, and documentation directs users toward `@SQLRestriction` for static restrictions.

| Mechanism | Dynamic per session? | Has params? | Purpose |
|---|---|---|---|
| `@Filter` + `@FilterDef` | Yes | Yes | Optional/session-scoped dynamic visibility |
| `@SQLRestriction` | No | No | Fixed SQL restriction |
| `@SoftDelete` (6.4+) | Not like `@Filter` | Indicator mapping | Soft-delete lifecycle/visibility |
| Business HQL `where` | Per query | Yes | Explicit query rules |
| DB Row-Level Security | DB policy | Per DB session/user context | Database-layer data boundary |

These mechanisms can complement one another, but never assume they share identical semantics for load-by-key, caching, update/delete, and associations.

## 28. Filters and `@SoftDelete` Behave Differently on Soft-Deleted To-One Targets

Suppose:

```text
Order#9001.account_id = 2
Account#2 is soft-deleted
```

If Account uses a **dynamic filter**:

- List queries can exclude Account#2.
- Default identifier lookups may still find Account#2.
- Enabling `applyToLoadByKey=true` can lead to `EntityFilterException` when loading via to-one.

If Account uses **`@SoftDelete`**:

- Hibernate applies native soft-delete semantics to the mapping; the row is treated as no longer visible on normal load paths.
- A to-one association pointing to a deleted row can create a domain problem similar to a missing target (not necessarily the dynamic filter `EntityFilterException` mechanism in all cases).
- The application must decide whether to retain a "historical reference" to deleted targets or model snapshot/tombstone records.

### A More Reasonable Domain Model

If a paid Order must retain account details even after the Account is closed/soft-deleted:

- Store a minimal snapshot on Order: masked account number, provider, account display name at payment time.
- Keep `account_id` as an internal reference if appropriate.
- Expose fields strictly per authorization.
- Do not rely on still being able to load a deleted Account to keep transaction history accurate.

Soft delete has domain semantics, not just shorter `SELECT` statements.

## 29. Filters Do Not Enforce DELETE/UPDATE SQL

`@Filter` is primarily a read/query restriction and should not be used as the sole guard for mutations.

Example:

```java
session.enableFilter("tenantFilter")
       .setParameter("tenantId", tenantId);

Account account = session.get(Account.class, id);
account.setBalance(BigDecimal.ZERO);
```

If identifier lookup does not apply the filter, this operation can update an Account outside the intended visibility scope.

Similarly, bulk HQL DML:

```hql
update Account a
set a.balance = :newBalance
where a.id = :id
```

must not be protected by trusting that a named filter will always apply on every mutation path. Such operations require explicit authorization/tenant predicates or enforced RLS.

### Proper Write-Side Policy

- Check authorization before acting.
- Load entities using queries with explicit tenant predicates.
- Keep tenant/owner fields immutable.
- Use optimistic locking and constraints as needed.
- Include explicit `WHERE tenant_id = :tenantId` in bulk DML.
- If enforcement across all clients is required, use RLS or database/schema isolation.

Never equate "the user cannot see the row" with "the user cannot update/delete the row".

## 30. Tenant Filters: Example of a Serious Risk

Entity:

```java
@Entity
@Table(name = "documents")
@FilterDef(
    name = "tenantFilter",
    parameters = @ParamDef(
        name = "tenantId",
        type = String.class
    )
)
@Filter(
    name = "tenantFilter",
    condition = "tenant_id = :tenantId"
)
public class Document {
    @Id private Long id;
    @Column(name = "tenant_id")
    private String tenantId;
}
```

Service:

```java
@Transactional(readOnly = true)
public Document findForTenant(long documentId, String tenantId) {
    Session session = em.unwrap(Session.class);
    session.enableFilter("tenantFilter")
           .setParameter("tenantId", tenantId);

    return em.find(Document.class, documentId);
}
```

When running under default version/config settings that bypass direct load by key, this method **can return another tenant's Document**.

This is not a minor UI glitch; it can be a cross-tenant data breach.

### Better Approach

```java
@Transactional(readOnly = true)
public DocumentView findForTenant(
        long documentId,
        String trustedTenantId) {

    Document document = em.createQuery(
        "select d from Document d " +
        "where d.id = :id " +
        "and d.tenantId = :tenantId",
        Document.class
    )
    .setParameter("id", documentId)
    .setParameter("tenantId", trustedTenantId)
    .getResultStream()
    .findFirst()
    .orElseThrow(NotFoundOrForbiddenException::new);

    return toAuthorizedView(document);
}
```

`trustedTenantId` must come from a trusted authentication/session tenant context, never directly from a query param `tenantId` allowing clients to pick arbitrary tenants.

For system-wide isolation, use **properly configured Hibernate multi-tenancy** (if fitting the topology) or database RLS—never just a filter that could be forgotten or bypassed.

## 31. Tenant Boundaries on To-One Relations

Example:

```text
Tenant A: Order#9001.account_id=2
Tenant B: Account#2
```

An FK referencing only account ID without tenant ID can permit cross-tenant links if the schema allows it. Even if filters hide list queries, to-one load-by-key can fetch Account#2.

### Data Design

- Consider composite keys/foreign keys including the tenant key where enforcement is needed.
- Ensure inserts/updates cannot create cross-tenant associations.
- Establish tenant routing and Session scope before loading.
- Test direct finds, lazy associations, eager joins, collections, native queries, and bulk mutations.
- Never use `@NotFound(IGNORE)` to mask mismatches; it can lose links and hide data bugs.

Fixing a filter does not replace fixing foreign keys that permit invalid relationships.

## 32. Filters Enabled in a Session Can Be Forgotten or Disabled

`Session.enableFilter` controls filter state on that Session.

If a Session lives across multiple steps:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

// ... work 1

session.disableFilter("activeAccount");

// ... work 2
```

After `disableFilter`, subsequent queries lose that restriction. If a service manages Session scope unclearly, it may accidentally turn off a filter before a sensitive query.

In Spring JPA:

- Transaction/request scopes govern the actual EntityManager.
- `@PersistenceContext` typically injects a proxy, yet the underlying current Session must still be scoped properly.
- OSIV can keep the Persistence Context open beyond service transactions within the request.
- `@Async` workers do not inherit the request thread's Session/filter state.

**Never enable a filter on one thread expecting it to apply in another worker thread.**

## 33. `@Async` and Session-Scoped Filters

Example:

```java
@Transactional
public void scheduleProcess(String tenantId) {
    em.unwrap(Session.class)
      .enableFilter("tenantFilter")
      .setParameter("tenantId", tenantId);

    asyncFacade.processDocument(documentId);
}
```

Inside `processDocument` running on a worker thread with its own transaction/EntityManager, the filter **is not automatically enabled** just because the caller enabled it on the request thread.

Correct pattern:

1. Pass a trusted tenant ID or job ID explicitly.
2. Have the worker open its own transaction.
3. Apply the right tenant/filter policy on the worker's Session before loading.
4. Use explicit authorization/tenant predicates on load paths.
5. Clear thread-local context if used inside `finally`.

If using an auto-enabled filter with a parameter resolver, ensure the resolver reads the current job's tenant rather than stale `ThreadLocal` state from a previous worker run.

## 34. Filter Parameters and SQL Injection

A filter:

```java
@FilterDef(
    name = "regionFilter",
    parameters = @ParamDef(
        name = "region",
        type = String.class
    )
)
@Filter(
    name = "regionFilter",
    condition = "region_code = :region"
)
```

And:

```java
session.enableFilter("regionFilter")
       .setParameter("region", regionFromTrustedContext);
```

Hibernate binds parameters via JDBC mechanisms rather than concatenating values directly into SQL fragments.

**Never build `condition` by concatenating client input**:

```java
// Avoid building arbitrary SQL fragments from input.
String condition = "tenant_id = '" + userInput + "'";
```

`@Filter.condition` is a static mapping SQL fragment, not a user-supplied field. Dynamic sorting/conditions require allow-lists and bound parameters.

Beyond injection, if a parameter value comes from the wrong tenant, the filter still runs valid SQL while returning unauthorized data.

## 35. NULL, Booleans, and Filter SQL Conditions

For instance, a soft-delete column might be nullable due to legacy schema:

```text
deleted = FALSE
deleted = TRUE
deleted = NULL
```

Filter:

```sql
deleted = FALSE
```

will **not match `deleted = NULL` rows** under SQL three-valued logic.

If business logic treats NULL as "not deleted", the predicate must be explicit:

```sql
(deleted = FALSE OR deleted IS NULL)
```

Better yet, migrate the data and enforce `NOT NULL`/valid defaults wherever possible to avoid unintended tri-state logic.

### Column Type Conversions

Different DBs have different boolean syntax. `@Filter.condition` uses SQL fragments, and dialect/naming affect actual SQL; test on the target database rather than assuming all DDL and `TRUE/FALSE` literals behave identically across all DBs.

## 36. Filters and JOIN Conditions Can Differ from WHERE

Suppose:

```sql
SELECT o.id, a.id
FROM purchase_orders o
LEFT JOIN accounts a
  ON a.id = o.account_id
 AND a.active_status = TRUE;
```

The Order still appears when the target Account is excluded; Account columns in the SQL result can be NULL.

If the condition is placed in `WHERE`:

```sql
SELECT o.id, a.id
FROM purchase_orders o
LEFT JOIN accounts a ON a.id = o.account_id
WHERE a.active_status = TRUE;
```

then Orders without a matching target can be dropped completely, making the `LEFT JOIN` behave like an `INNER JOIN`.

Where Hibernate places a filter restriction depends on query/mapping/dialect. When debugging:

1. Inspect the generated SQL.
2. Check whether the filter condition is in `ON` or `WHERE`.
3. Check join type (`INNER`/`LEFT`).
4. Count root rows before/after filtering.
5. Test both soft-deleted targets and genuinely missing targets.

Do not conclude a to-one will always become null or always throw an exception from looking at a short HQL snippet alone.

## 37. Collection Filters Do Not Delete Hidden Elements

A `customer.getAccounts()` collection showing only active Accounts:

```java
session.enableFilter("activeAccount")
       .setParameter("active", true);

Customer c = session.find(Customer.class, 101L);
c.getAccounts().size(); // Sees only a subset.
```

Non-visible Accounts **still exist in the database**. Filters govern read visibility; they do not delete rows, change foreign keys, or guarantee the DB relationship only contains the visible subset.

### What If the Application Modifies a Filtered Collection?

Operations such as:

```java
c.getAccounts().clear();
```

can interact with collection persistence semantics, cascades/`orphanRemoval`, and dirty checking. Because the collection holds only a subset, predicting SQL deletes/updates from the Java view alone can go wrong.

**Never treat a filtered collection as the complete source of truth for clearing/replacing an entire relationship** unless ORM behavior on that mapping is verified.

In services mutating sensitive relationships:

- Load the full association needing updates within a controlled scope.
- Or use explicit DML with clear predicates.
- Define explicit behavior for rows hidden by filters.
- Integration-test emitted SQL and DB state after flush.

## 38. JOIN FETCH Collections and Pagination

Example:

```hql
select c
from Customer c
left join fetch c.accounts
order by c.id
```

If `accounts` is to-many, the JOIN produces multiple rows per Customer. Combining `setFirstResult`/`setMaxResults` can make Hibernate log warnings or paginate in memory to avoid slicing a collection mid-parent.

Filters also alter joined row counts, making results unpredictable:

- Fewer or more Accounts per Customer depending on the filter.
- Hard-to-predict query/caching costs.
- Customer count does not simply equal joined row count.

When paginating roots:

1. Fetch the page of Customer IDs using conditions and a stable `ORDER BY`.
2. Load DTOs/associations for those paged IDs.
3. Apply filters within proper scope if needed.
4. Preserve page ID ordering; never assume `IN (:ids)` retains order.

Do not just verify the displayed list looks right while ignoring whether SQL loads excessive data.

## 39. COUNT Queries and Filters

A page query:

```hql
select a
from Account a
order by a.id
```

and count query:

```hql
select count(a)
from Account a
```

are both entity queries and can honor enabled filters. However, if a service counts via **native SQL**:

```sql
SELECT COUNT(*) FROM accounts;
```

then the count can include rows hidden by filters.

### API Pitfall

```text
items = 8 active accounts
totalElements = 12 all accounts
```

Totals are inconsistent if both queries do not use the same business predicates.

For multi-tenancy or soft delete:

- Data queries, count queries, and authorization scopes must align.
- Native counts need explicit `WHERE` clauses.
- Filters must be enabled before both queries if relying on filters.
- Results can still differ if the DB changes between statements (depending on isolation).

## 40. Filters and Entity Equality/Identity

An entity may be loaded via `find` before enabling a filter. Afterward, a filtered query excludes that row while the Persistence Context still holds the object.

```java
Account a = session.find(Account.class, 2L);

session.enableFilter("activeAccount")
       .setParameter("active", true);

List<Account> visible = session.createQuery(
    "from Account",
    Account.class
).getResultList();
```

`a` remains a valid Java reference regardless of whether `visible` contains it. Never rely on `visible.contains(a)` to decide whether the object is authorized for access or update.

The identity map enforces object identity rules within a Session, not business visibility policies.

### Testing Direct By-ID Access in a Fresh Session Still Matters

To verify load-by-key filtering, always test in a **Session that has never loaded that entity**. Otherwise, first-level cache hits can prevent the test from exercising the identifier SQL path.

## 41. Things to Watch with `EntityGraph`

JPA `EntityGraph` controls which associations are fetched in a query or `find`:

```java
EntityGraph<PurchaseOrder> graph =
    em.createEntityGraph(PurchaseOrder.class);
graph.addAttributeNodes("account");

PurchaseOrder order = em.find(
    PurchaseOrder.class,
    orderId,
    Map.of("jakarta.persistence.fetchgraph", graph)
);
```

With a graph, Hibernate may alter the SQL to fetch Account alongside Order instead of doing a lazy load by key later.

**Do not assume** `applyToLoadByKey=true` gives every `EntityGraph` identical behavior to the lazy path: loading root by ID, fetch graphs, JOINs, and secondary selects are distinct mechanisms to compare.

Test graphs with both active and inactive targets and record SQL/exception outcomes, especially for optional relations.

## 42. Real-World Symptoms and How to Investigate

| Symptom | Cause to check first |
|---|---|
| List query hides row yet `find(id)` sees it | Filters do not apply to direct key loads by default |
| `@ManyToOne` loads a hidden target | Target loaded by identifier when `applyToLoadByKey=false` |
| After setting `applyToLoadByKey=true`, to-one throws | FK target exists but is excluded by filter |
| Enabling filter leaves old elements in collection | Collection was already initialized beforehand |
| Disabling filter does not show extra rows in collection | Existing collection is an already-loaded snapshot |
| Filter has no effect inside `@Async` | Worker runs in new Session without filter/context |
| Native SQL still reads deleted rows | Hibernate filters do not apply to native/JDBC SQL |
| Hibernate 6.5 fails to compile `applyToLoadByKey` | Member added in 6.6 |
| Collection cache fails alongside `@Filter` | L2 collection cache cannot store subsets per filter params |
| `@NotFound(IGNORE)` causes NULL FK after load | Filtered to-one treated as missing/null; flush breaks link |
| Filter works yet actor accesses cross-tenant data | Missing authorization/DB isolation; L1 cache or by-ID path |
| HQL join fetch drops parent roots | `INNER JOIN`/target condition can exclude parent |

Never guess from a single method's output. Inspect SQL logs, active filter state, Hibernate version, and a clean session to reproduce.

## 43. Integration Test Pattern: Query vs Default Find

Assume the `Account` mapping from Section 2 with the default filter (no `applyToLoadByKey`).

Test against a real database:

```java
@Test
void queryCanExcludeRowButFindByIdCanSeeIt() {
    doInNewTransaction(em -> {
        Session session = em.unwrap(Session.class);
        session.enableFilter("activeAccount")
               .setParameter("active", true);

        List<Account> active = em.createQuery(
            "select a from Account a order by a.id",
            Account.class
        ).getResultList();

        assertThat(active)
            .extracting(Account::getId)
            .containsExactly(1L, 3L);

        Account inactive = em.find(Account.class, 2L);
        assertThat(inactive).isNotNull();
    });
}
```

`doInNewTransaction` is a project-supplied test helper, not a JPA API. Test setup must seed data and ensure entity ID 2 **has not already been loaded into the Persistence Context** before calling `find`.

This test expectation reflects the default filtering path in supported versions like 6.6/7.x; if mappings use `@SoftDelete` or other static restrictions, results can differ.

## 44. Integration Test Pattern: `applyToLoadByKey=true`

Create a dedicated filter:

```java
@FilterDef(
    name = "minimumBalance",
    applyToLoadByKey = true,
    parameters = @ParamDef(
        name = "amount",
        type = BigDecimal.class
    )
)
@Filter(
    name = "minimumBalance",
    condition = "balance > :amount"
)
```

In a fresh session:

```java
@Test
void idLookupHonorsMinimumBalance() {
    doInNewTransaction(em -> {
        Session session = em.unwrap(Session.class);
        session.enableFilter("minimumBalance")
               .setParameter("amount", new BigDecimal("1000"));

        Account high = em.find(Account.class, 1L);
        Account low = em.find(Account.class, 2L);

        assertThat(high).isNotNull();
        assertThat(low).isNull();
    });
}
```

Preconditions:

- Hibernate version **6.6 or 7.x** supporting the `applyToLoadByKey` member.
- No `Account#2` already managed in context.
- SQL path hits the real DB with the proper mapping.

If the test sees no SQL due to caching, adjust setup/test scope rather than drawing conclusions from a cache hit.

## 45. Integration Test Pattern: Filtered To-One Target

Seed:

```text
PurchaseOrder#9001.account_id = 2
Account#2.balance = 900
minimumBalance.amount = 1000
```

Mapping:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "account_id", nullable = false)
private Account account;
```

Conceptual test:

```java
@Test
void filteredToOneTargetIsNotSilentlyNullified() {
    doInNewTransaction(em -> {
        Session session = em.unwrap(Session.class);
        session.enableFilter("minimumBalance")
               .setParameter("amount", new BigDecimal("1000"));

        PurchaseOrder order =
            em.find(PurchaseOrder.class, 9001L);

        assertThatThrownBy(() ->
            order.getAccount().getAccountNumber()
        ).isInstanceOf(EntityFilterException.class);
    });
}
```

This expectation targets **LAZY to-one target key loading** under the declared mapping. If proxies/bytecode enhancement change wrapper exceptions or initialization timing, assert the actual cause in your harness rather than assuming the exception always fires at `find(PurchaseOrder)`.

### Do Not Fix with `@NotFound(IGNORE)`

Attempting to turn filtered targets into null can cause lost links on flush as warned in the User Guide. If a target must be hidden from an API, a projection/DTO is safer.

## 46. Version Test Matrix

| Experiment | Hibernate 6.4 | Hibernate 6.5 | Hibernate 6.6 | Hibernate 7.x |
|---|---|---|---|---|
| Entity HQL query with filter enabled | Test | Test | Test | Test |
| `find(id)` and default filter | Test behavior | Test behavior | Not applied by default | Not applied by default |
| `@FilterDef(autoEnabled=true)` | Lacks 6.5 member | Yes | Yes | Yes |
| `@FilterDef(applyToLoadByKey=true)` | No member | No member | Yes | Yes |
| Filtered `@ManyToOne` target | Test lazy/eager | Test lazy/eager | May throw `EntityFilterException` when key filter on | Follows Javadocs contract |
| Collection `@Filter` | Test | Test | Test | Test |
| `@SoftDelete` | Since 6.4 | Yes | Yes | Yes |
| Entity already in L1 cache | Not auto-revoked | Not auto-revoked | Not auto-revoked | Not auto-revoked |

Do not force a test suite using 6.6 annotation members to compile on 6.5. If a project supports multiple Hibernate versions, split modules/source sets or use appropriate test profiles.

## 47. Testing on Spring Data JPA

Repository:

```java
public interface AccountRepository
        extends JpaRepository<Account, Long> {

    List<Account> findByActiveTrue();
}
```

Entry points:

```java
repository.findAll();
repository.findById(2L);
repository.findByActiveTrue();
```

do not share identical filter/where semantics:

- `findAll` usually runs through an entity query where filters can apply.
- `findById` usually uses a JPA identifier lookup; check `applyToLoadByKey`.
- `findByActiveTrue` carries an explicit predicate, keeping active-status checks stable regardless of dynamic filters, though tenant authorization must still be verified.

### `@Transactional` and Current Session

In a service:

```java
@Transactional(readOnly = true)
public List<Account> activeAccounts() {
    Session session = em.unwrap(Session.class);
    session.enableFilter("activeAccount")
           .setParameter("active", true);
    return repository.findAll();
}
```

The filter is enabled on the transaction-bound Hibernate Session when using a proper EntityManager/transaction setup.

However, if the repository is invoked in a different transaction, another thread, or after the Session already loaded entities, behavior can differ. Never trust an aspect enabling filters in a controller to cover every repository call in the system.

## 48. Lower-Risk API Pattern When Visibility Policy Is Needed

Instead of returning raw entities:

```java
public record AccountView(
    Long id,
    String maskedAccountNumber,
    boolean active
) {}
```

Service design:

```java
@Transactional(readOnly = true)
public AccountView getVisibleAccount(
        long accountId,
        String trustedTenantId) {

    Account account = em.createQuery(
        "select a from Account a " +
        "where a.id = :id " +
        "  and a.tenantId = :tenantId " +
        "  and a.active = true",
        Account.class
    )
    .setParameter("id", accountId)
    .setParameter("tenantId", trustedTenantId)
    .getResultStream()
    .findFirst()
    .orElseThrow(NotFoundOrForbiddenException::new);

    return new AccountView(
        account.getId(),
        mask(account.getAccountNumber()),
        account.isActive()
    );
}
```

`tenantId`, `getAccountNumber`, `mask`, and exceptions represent expected domain/helper components in a real application. The example highlights:

- Explicit security/visibility predicates at the data access boundary.
- Tenant ID obtained from a trusted auth context.
- No reliance on implicit filter-enabled state.
- Returning redacted DTOs instead of serializing entity graphs.

Where stricter requirements apply, add DB RLS and security tests. Filters remain helpful to avoid repeating query predicates, but **are never the sole protection layer**.

## 49. Common Mistakes

### Mistake 1: "Once `@Filter` is enabled, `find(id)` will always obey it"

False by default in Hibernate 6.6/7.x. Check `applyToLoadByKey` and your exact version.

### Mistake 2: "`autoEnabled` enables direct-load filtering too"

No. `autoEnabled` governs whether the filter turns on; `applyToLoadByKey` governs whether it applies to key loads.

### Mistake 3: "`@ManyToOne` filters just like `@OneToMany`"

No. To-one typically loads targets by identifier, whereas to-many collections have their own collection load SQL.

### Mistake 4: "If a target is hidden, a nullable association should become null"

No. When an FK still holds a value and the target is only filtered out, nullifying it risks data loss; `EntityFilterException` exists for this reason.

### Mistake 5: "`@NotFound(IGNORE)` suppresses errors harmlessly"

Dangerous when combined with key filters; Hibernate warns of the risk of FKs being overwritten with NULL.

### Mistake 6: "Enabling a filter after loading a collection updates the list"

No. An initialized collection retains its loaded snapshot.

### Mistake 7: "Disabling a filter adds hidden records back into the collection"

It does not reload automatically.

### Mistake 8: "Changing filter params revokes already-managed entities"

No. Objects already in the Persistence Context do not lose references automatically.

### Mistake 9: "Filters provide absolute tenant isolation"

No. By-ID, native, bulk, and cache paths must all be checked; use authorization/DB enforcement.

### Mistake 10: "`@Filter` alone implements soft delete"

No. It does not convert `remove` into a marker UPDATE; consider `@SoftDelete` in 6.4+.

### Mistake 11: "`@SQLRestriction` is a toggleable filter"

No. It is a static restriction.

### Mistake 12: "`@Filter` on the target and `@FilterJoinTable` are the same"

No. Conditions on target rows differ from conditions on join-table rows.

### Mistake 13: "Caching only affects speed, not filter tests"

No. L1 caching skips SQL execution; L2 collection caching is incompatible with arbitrary filtered subsets.

### Mistake 14: "Missing `WHERE` in SQL logs means Hibernate ignored the filter"

The statement might be a default direct by-ID path or **no SQL ran due to an identity-map hit**. Distinguish these before concluding.

### Mistake 15: "Filtered HQL queries mean all `JOIN FETCH`es are safe"

No. Join types and restriction placement can drop parent roots or yield different to-one semantics.

## 50. Hands-On Exercise 1: Query vs Find on 6.5 and 6.6

Create three Accounts as in the introduction:

```text
ID=1 active=true
ID=2 active=false
ID=3 active=true
```

1. Configure `@FilterDef` and `@Filter` for `activeAccount`.
2. Enable the filter in a fresh Session.
3. Execute HQL `from Account`.
4. Run `find(Account.class, 2L)` in another fresh Session.
5. Observe SQL and outputs.
6. Try `@FilterDef(applyToLoadByKey=true)` on Hibernate 6.6.
7. Note that this annotation member **does not exist in 6.5**.
8. Check what `find` returns when `true` is set and the Account is inactive.

Explain why the two code paths can differ for the same ID.

## 51. Hands-On Exercise 2: Filtered To-One Association

Seed:

```text
Order#9001 -> Account#2 inactive
```

Requirements:

1. Map `@ManyToOne(fetch=LAZY)`.
2. Enable the default filter `applyToLoadByKey=false`.
3. Load Order, then initialize Account; record the result.
4. Change to `applyToLoadByKey=true` on 6.6/7.x.
5. Load in a fresh Session and access the target.
6. Observe `EntityFilterException` or the corresponding wrapper.
7. Try `optional=true` and verify you should not assume hidden targets auto-nullify.
8. Do not add `@NotFound(IGNORE)` to clear the link.
9. Compare with explicit HQL JOIN and `EntityGraph`.

## 52. Hands-On Exercise 3: To-Many and Filters on Collection Initialization

Seed:

```text
Customer#101
  Account#1 active=true
  Account#2 active=false
  Account#3 active=true
```

1. Attach `@Filter` to `Customer.accounts`.
2. In Session A, enable the filter **before** loading the collection: expect 2 rows.
3. In Session B, load the entire collection before enabling the filter: observe the initialized collection.
4. Disable the filter and read the same collection again.
5. Open a fresh unfiltered Session C and compare the full collection.
6. Test `orphanRemoval` or `clear()` on a filtered collection in a separate test DB.
7. Never promote mutation test behavior to production without explicit business rules.

## 53. Hands-On Exercise 4: `@FilterJoinTable` for Memberships

Create:

```text
users
groups
memberships(user_id, group_id, membership_active)
```

1. Attach `@FilterJoinTable` to `User.groups`.
2. Enable `activeMembership`.
3. Query User and initialize groups.
4. Observe the SQL restriction targeting the `memberships` column.
5. Add `@Filter` on `Group` to filter Group status separately.
6. Explain the difference between target-row visibility and link-row visibility.

## 54. Hands-On Exercise 5: Caching and Filters

1. Enable the filter and query Account#2 (excluded).
2. Use `find(Account#2)` in the same/new Session to inspect the by-ID path.
3. Load Account#2 **before** enabling the filter; call `find` again afterward.
4. Verify no SQL runs on an L1 cache hit.
5. Test an already-initialized collection and switch filter params.
6. Observe L2 collection cache/filter restriction behavior.
7. If your project uses tenant filters, test L2 cache cross-tenant isolation across multiple sessions.

Distinguish caching behavior from SQL filtering instead of calling every difference a "Hibernate bug".

## 55. Hands-On Exercise 6: Soft Delete Across Versions

1. Hibernate 6.3 or legacy code: design soft delete via flag + filter + custom deletion.
2. Document which lookup paths can still bypass the filter.
3. Hibernate 6.4+: try `@SoftDelete` mapping.
4. Create, remove, and query Account; observe soft-delete SQL.
5. Test direct `find`, lazy to-one, and collection queries after removal.
6. Test data migration adding the soft-delete indicator to legacy rows.
7. Test an admin needing deleted rows and design a dedicated API instead of assuming `disableFilter` suffices.

Do not compare behavior across two DBs with differing schemas without accounting for migrations.

## 56. Hands-On Exercise 7: Tenant Leakage and Authorization

Create:

```text
Tenant A: Document#101
Tenant B: Document#202
```

1. Enable `tenantFilter=A`.
2. Verify `findAll` sees only A.
3. Check `findById(202)` on your exact Hibernate version.
4. Check lazy associations from an A entity to a B target if schema allows.
5. Enable `applyToLoadByKey=true` on 6.6/7.x and retry.
6. Try changing the tenant parameter mid-Session after already loading entity B.
7. Test an `@Async` worker lacking automatic filters.
8. Switch to explicit tenant predicates + authorization checks.
9. If DB supports it, add RLS and test directly over JDBC.

Goal: prove that query filtering and **tenant security boundaries** are not the same thing.

## 57. Hands-On Exercise 8: COUNT, JOIN, and Fetch Plans

1. Write a filtered HQL Account query and matching HQL count.
2. Write a native count without WHERE and note the discrepancy.
3. Add a to-many JOIN and inspect root cardinality.
4. Use JOIN FETCH collection + pagination and inspect SQL/warnings.
5. Implement two-step ID pagination.
6. Use `EntityGraph` to fetch a filtered to-one target.
7. Compare with lazy to-one and explain SQL shape differences.

## 58. Self-Check Questions

1. How does `@FilterDef` differ from `@Filter`?
2. Is a filter enabled at the Session scope or database-wide?
3. Why can an HQL query be filtered yet `find(id)` still return a hidden row?
4. In which version milestone did `applyToLoadByKey` appear in `@FilterDef`?
5. Does `autoEnabled` replace `applyToLoadByKey`?
6. Why does `@ManyToOne` behave differently from a `@OneToMany` filtered collection?
7. Why can a filtered to-one target throw `EntityFilterException`?
8. Why can nullifying a target with a real FK cause data loss?
9. Why is `@NotFound(IGNORE)` dangerous in this scenario?
10. Does `@ManyToOne(optional=true)` mean hidden targets must become null?
11. Can enabling a filter after an entity is managed "re-hide" that entity?
12. Does enabling/disabling a filter after collection initialization re-query the collection?
13. Which table does `@FilterJoinTable` apply its condition to?
14. Does a `@Filter` condition use Java field names or SQL column names?
15. Why does `@Filter` not replace full soft-delete behavior?
16. Which Hibernate release line added `@SoftDelete`?
17. How does `@SQLRestriction` differ from dynamic filters?
18. Do native SQL/JdbcTemplate automatically use Hibernate `@Filter`?
19. Why are filters insufficient for tenant security?
20. What issue exists between `@Filter` and `@Cache` on collections?
21. Why can HQL count differ from native count when filters are active?
22. Why should filters be tested in a fresh Session?
23. Do `@Async` workers automatically inherit filters enabled on the request?
24. Can JOIN FETCH/EAGER alter the SQL path compared to lazy by-key?
25. What must be verified before upgrading from Hibernate 6.5 to 6.6 to use `applyToLoadByKey`?

**Hints:** (1) definition vs mapping attachment; (2) Session; (3) bypasses identifier lookup by default; (4) 6.6; (5) no; (6) direct target ID differs from collection SQL; (7) prevents nullifying a real FK; (8) flush can overwrite FK with null; (9) causes lost links; (10) no; (11) does not auto-revoke; (12) no; (13) join table; (14) SQL column; (15) does not handle write-side removal; (16) 6.4; (17) static restriction; (18) no; (19) bypasses and lacks DB enforcement; (20) cache unaware of dynamic subsets; (21) native skips filters; (22) avoid L1 cache hits; (23) no; (24) yes; (25) verify version, mapping, to-one exceptions, and tests.

## 59. Key Principles to Remember

1. **The load path determines filter behavior.** HQL/Criteria queries, `find(id)`, to-one loads, and collections are not automatically equivalent.
2. **Hibernate 6.6/7.x do not apply dynamic filters to primary-key lookups by default**, such as `find()` and `@ManyToOne` targets; `applyToLoadByKey` defaults to `false`.
3. **`applyToLoadByKey=true` exists since Hibernate 6.6** and can filter direct lookups; do not use this annotation member in code built on 6.5.
4. **When a filter excludes a to-one target**, Hibernate may throw `EntityFilterException` instead of silently setting a foreign-key association to null.
5. **Avoid `@NotFound(IGNORE)` to hide filtered targets.** Nullifying associations risks writing away FKs.
6. **To-many collections apply filters on collection loads**, and `@FilterJoinTable` targets restrictions on join-table rows.
7. **Filters take effect per Session, not database-wide**, and only along supported mappings/SQL paths.
8. **Enable filters before loading.** Objects or collections already initialized in the Persistence Context are not automatically filtered or refreshed when filters change.
9. **`autoEnabled` differs from `applyToLoadByKey`.** One governs enabling; the other governs key-lookup semantics.
10. **`@SoftDelete` since 6.4 is the dedicated approach for soft deletion**, distinct from dynamic filters and static `@SQLRestriction`.
11. **Filters are not authorization or RLS.** Reinforce with trusted tenant contexts, explicit predicates, and database enforcement where needed.
12. **Do not treat a filtered collection as the entire association for bulk clearing/editing** when hidden rows remain.
13. **Filters and L1/L2 caches must be designed together.** First-level hits alter load paths; dynamically filtered collections do not fit shared collection cache snapshots.
14. **Fetch plans, JOIN types, and SQL ON/WHERE placement affect results**, especially for to-one, eager loading, and join fetches.
15. **Integration tests on the exact Hibernate version and database** must cover queries, find by ID, lazy/eager relations, collections, caches, tenants, async, and native/bulk paths.

When an application needs to "hide" records, the critical question is not simply **"did we write `@Filter`?"** but **"do all data read and write paths honor the same visibility policy, and what guarantees does the current Hibernate version provide?"**. Distinguishing identifier loads from relation loads is the decisive step in preventing soft-delete bugs, inconsistent results, and leaks across foreign key associations.

### Official Version-Specific References

- [Hibernate ORM 6.5 Javadocs — FilterDef (no applyToLoadByKey yet)](https://docs.hibernate.org/orm/6.5/javadocs/org/hibernate/annotations/FilterDef.html)
- [Hibernate ORM 6.6 Javadocs — FilterDef](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/FilterDef.html)
- [Hibernate ORM 7.4 Javadocs — FilterDef](https://docs.hibernate.org/orm/7.4/javadocs/org/hibernate/annotations/FilterDef.html)
- [Hibernate ORM 6.6 Javadocs — EntityFilterException](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/EntityFilterException.html)
- [Hibernate ORM 7.4 Javadocs — EntityFilterException](https://docs.hibernate.org/orm/7.4/javadocs/org/hibernate/EntityFilterException.html)
- [Hibernate ORM 6.6 User Guide — @Filter and load by key](https://docs.hibernate.org/orm/6.6/userguide/html_single/#pc-filter)
- [Hibernate ORM 6.6 User Guide — @FilterJoinTable](https://docs.hibernate.org/orm/6.6/userguide/html_single/#pc-filter-join-table)
- [Hibernate ORM 6.6 Introduction — Filters](https://docs.hibernate.org/orm/6.6/introduction/html_single/)
- [Hibernate ORM 6.6 User Guide — Soft Delete](https://docs.hibernate.org/orm/6.6/userguide/html_single/#soft-delete)
- [Hibernate ORM 7.x Javadocs — SoftDelete](https://docs.hibernate.org/orm/current/javadocs/org/hibernate/annotations/SoftDelete.html)
- [Hibernate ORM 6.6 Javadocs — Filter](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/Filter.html)
- [Hibernate ORM 6.6 Javadocs — FilterJoinTable](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/annotations/FilterJoinTable.html)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
