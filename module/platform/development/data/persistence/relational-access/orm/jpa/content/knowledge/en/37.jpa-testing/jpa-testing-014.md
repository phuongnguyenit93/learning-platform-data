# Compatibility Testing When Switching JPA Providers or Specification Versions

A JPA application may run reliably for years on one provider, such as Hibernate ORM, yet break when switching to EclipseLink, changing database dialects, upgrading a Hibernate major version, or migrating from JPA 2.x to Jakarta Persistence 3.x. These failures do not necessarily lie in a single `persist()` or `find()` call. They typically stem from **implicit assumptions** about how a provider implements the standard: flush timing, ID allocation, SQL types, insert ordering, lazy proxies, caching, type conversion, JPQL parsing, schema generation, or exception translation.

A thorough compatibility test suite answers more than “does the project compile and pass tests?”—it establishes:

- Which **API/specification version** does the application use?
- Which persistence provider actually bootstraps at runtime?
- Which database, JDBC driver, JDK, and transaction manager participate?
- Which behaviors are guaranteed by the **Jakarta Persistence / JPA contract**?
- Which behaviors are **provider extensions** that must be tested separately?
- Which business invariants must hold when changing one or more components?
- How can regressions be detected early, isolated by cause, and rolled back safely?

This lesson belongs to the **JPA Testing** chapter of **Data Persistence Relational Access ORM JPA**. It covers testing strategies, Java/JUnit/Spring Data JPA examples, CI matrices, and verifiable migration workflows. All version settings in examples must be adapted to your deployed stack; no static compatibility matrix fits every application forever.

---

## 1. Compatibility Must Be Defined as a Behavioral Contract

There are three distinct dimensions of compatibility:

1. **Source/binary compatibility**: the application and its dependencies compile and link against the new API.
2. **Persistence behavioral compatibility**: entity mappings, queries, transactions, and constraints yield the same meaningful outcomes.
3. **Operational compatibility**: latency, SQL counts, locks, cache usage, memory, and migrations remain within acceptable system bounds.

A program that compiles cleanly yet returns a different row count from a non-standard `LEFT JOIN` still breaks business logic. A CRUD flow that returns right results while accidentally multiplying N+1 queries 100-fold can still fail in production.

### 1.1. Equivalent Outcomes Do Not Require Identical SQL

Two providers may emit different SQL:

~~~sql
SELECT id, title FROM document WHERE id = ?
~~~

and:

~~~sql
SELECT d.id, d.title FROM document d WHERE d.id = ?
~~~

Both are semantically equivalent. Never write cross-provider tests asserting exact whitespace, alias names, or column ordering unless explicitly required by a business contract.

### 1.2. What Must Hold Invariant

For instance, an order persistence service must ensure:

- Every Order has a unique primary key.
- Order and OrderLines commit atomically.
- Finding by PK returns the exact entity or `null`.
- Versioned updates never silently overwrite stale data.
- Tenant-scoped queries never return another tenant's rows.
- Pagination preserves deterministic order and accurate counts.
- Rollbacks leave zero business rows behind.
- Lazy collections are never accessed outside valid transaction boundaries.
- Public DTOs preserve meaning even when providers emit different SQL.

### 1.3. Compatibility Tests Are Not Vendor Benchmarks

One provider winning a microbenchmark does not mean the application is compatible. Verifying data accuracy, transactions, and authorization comes first; performance evaluation follows in its own tier.

---

## 2. Classifying Changes to Scope Testing

| Change | Typical Risks | Required Tests |
|---|---|---|
| Hibernate version A → B | JPQL/HQL parser, generators, type mapping, cache, SQL | Mapping + queries + transactions |
| Hibernate → EclipseLink | Vendor extensions, fetch hints, proxies/weaving, batching | Portable suite + extension migration |
| EclipseLink → Hibernate | Named queries, converters, fetching, sequences, cascades | Portable suite + integration |
| JPA 2.x → Jakarta Persistence 3.x | `javax.persistence` → `jakarta.persistence`, dependencies | Compile, bootstrap, mapping |
| Jakarta Persistence 3.0 → 3.1 | New APIs such as `GenerationType.UUID` | Feature compatibility tests |
| Jakarta Persistence 3.1 → 3.2 | API additions such as `getSingleResultOrNull()` | Compile/runtime + null/cardinality |
| Database engine change | SQL dialect, sequence/identity, column types, locks | Testcontainers DB matrix |
| JDBC driver major upgrade | Generated keys, batching, timeouts, result mapping | Data/transaction/throughput tests |
| Spring Data / Spring Boot upgrade | Repository semantics, transaction/exception translation | Service/repository integration |
| JDK upgrade | Bytecode, reflection, modules, proxies, enhancers | Bootstrap + runtime integration |

This matrix is only a starting point. A subtle shift in database collation or timestamp precision can matter more than a major version jump if the domain depends on those semantics.

### 2.1. Change One Variable at a Time When Possible

Upgrading JDK, JPA provider, database, and Spring Boot simultaneously makes root-causing test failures extremely hard. Keep a stable baseline and validate each axis independently before testing the final combination.

### 2.2. Upgrades Do Not Always Change the JPA Spec

A newer provider version may implement the exact same Jakarta Persistence API version while altering internal SQL generation. Conversely, an API spec bump does not always require rewriting every entity.

---

## 3. Build a Runtime Inventory Before Switching

A compatibility test suite should explicitly document:

- JDK runtime version.
- `jakarta.persistence-api` or `javax.persistence-api` version.
- Implementation: Hibernate, EclipseLink, or another specific provider.
- Spring Boot / Spring Data / Jakarta EE platform version.
- JDBC driver and database engine/version.
- Transaction manager: `RESOURCE_LOCAL`, JTA, or Spring local.
- Schema migration tool and version.
- Bytecode enhancement, weaving, proxies, and annotation processors.
- Second-level cache, query cache, and custom cache integrations.
- Provider properties and vendor-specific annotations.
- Custom types, `AttributeConverter`s, and ID generators.
- Native SQL, stored procedures, and query hints.

### 3.1. Verify the Runtime Provider, Not Just Build Dependencies

In multi-dependency systems, declaring Hibernate in a build file does not prove runtime loads it. Another provider may win via service discovery, `persistence.xml`, or container configuration.

### 3.2. “Passing Tests” Do Not Prove the Right Provider Ran

If a test meant to verify EclipseLink silently boots Hibernate instead, green tests give **false confidence**. Every matrix job must assert provider identity or emit unmistakable startup metadata failing when the wrong provider activates.

### 3.3. Lock Transitive Dependencies

An old library can pull `javax.persistence` onto a classpath expecting `jakarta.persistence`. Audit dependency trees and lockfiles at both compile and runtime—do not just rewrite application imports.

---

## 4. Migrating From `javax.persistence` to `jakarta.persistence`

JPA 2.x typically imports:

~~~java
import javax.persistence.Entity;
import javax.persistence.EntityManager;
import javax.persistence.PersistenceContext;
~~~

Jakarta Persistence 3.0+ switches to the namespace:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
~~~

This is a major package/API boundary change, not a trivial text find-and-replace.

### 4.1. Areas to Audit

- Entity annotations: `@Entity`, `@Id`, `@OneToMany`, `@Version`.
- Entity listeners and `AttributeConverter`s.
- Persistence APIs: `EntityManager`, `Query`, Criteria.
- `persistence.xml` XML namespaces and schema declarations.
- Validation packages `javax.validation` / `jakarta.validation` when migrating the surrounding platform.
- CDI / JTA / Servlet APIs during full-platform upgrades.
- Generated static metamodel sources.
- Bytecode enhancement plugins.
- ORM provider modules and cache plugins.
- Third-party libraries returning or accepting `javax.persistence.EntityManager`.

### 4.2. Never Mix Both Types Because Names Look Similar

`javax.persistence.EntityManager` and `jakarta.persistence.EntityManager` are completely distinct Java types. Containers, proxies, or libraries compiled against the old namespace have zero binary compatibility with the new one.

### 4.3. Test Compilation Before Testing Behavior

A CI stage compiling domain, repository, and service modules catches namespace mismatches immediately, before bootstrapping providers and running DB integration tests.

### 4.4. Do Not Mix Different API Generations Recklessly

During migrations, avoid letting both API packages coexist where code and frameworks mix them. If a dependency forces `javax`, plan an upgrade, replacement, or proper isolating adapter rather than dropping a `jakarta` JAR beside it and hoping it works.

---

## 5. Spec-Version-Specific Features Must Be Tested Separately

Examples:

- `GenerationType.UUID` was standardized in **Jakarta Persistence 3.1**.
- `Query.getSingleResultOrNull()` arrived in **Jakarta Persistence 3.2**.
- Providers may have offered UUID generators or nullable single-result extensions earlier, yet standard methods do not exist in older API targets.

### 5.1. Source Compatibility

~~~java
@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

This snippet cannot compile against Jakarta Persistence 3.0 or JPA 2.x. In multi-version test matrices:
- Keep a portable core module free of newer spec APIs.
- Isolate feature modules compiled specifically against the supporting API version.
- Use adapter abstractions if supporting multiple API versions.
- Never attempt invoking newer methods from older binary targets.

### 5.2. `getSingleResultOrNull()` Differs From `getSingleResult()`

~~~java
Customer customer =
    query.getSingleResultOrNull();
~~~

On supporting APIs, zero matching rows return `null`, whereas multiple matching rows still represent a non-unique error. Test all three cardinalities—0, 1, and many—and distinguish a **nullable scalar result** from **zero matching rows** when contracted.

### 5.3. Never Use Reflection to Mask Missing APIs

Reflection hacks may compile yet fail unpredictably at runtime. If supporting older spec versions, prefer adapters with explicit compile targets and dedicated integration tests.

---

## 6. Capture a Behavioral Baseline Before Upgrading

Before altering the provider or spec version, run the existing suite and record:

- Passing/failing test inventory.
- Entity CRUD and transaction behavior.
- Applied schema migration versions.
- SQL counts for critical use cases.
- Latency/throughput/p95–p99 across representative workflows.
- Known provider-specific quirks.
- Sanitized fixture/snapshot datasets where relevant.
- Error mapping and cause chains for lock/constraint cases.
- ID allocation settings, cache providers, and fetch plans.

### 6.1. Baselines Need Business-Meaningful Assertions

If a baseline test relies on undefined behavior, it may pass solely because the legacy provider happened to act that way. When a new provider follows the spec differently, separate **true regressions** from **tests built on faulty assumptions**.

### 6.2. Do Not Snapshot Every Generated SQL Verbatim

Snapshot SQL only when the exact SQL shape is a deliberate technical or performance contract. Elsewhere, assert row counts, returned values, atomicity, constraint semantics, and bounded query counts.

### 6.3. Protect Test Data Privacy

Never feed raw production PII databases into CI. Use synthetic or properly anonymized fixtures preserving constraints and distributions safely.

---

## 7. Compatibility Matrix to Execute

Illustrative matrix:

| Group | API | Provider | DB | Focus |
|---|---|---|---|---|
| Baseline | Current API | Current provider | Current DB | Verify original behavior |
| Provider migration | Same API | New provider | Current DB | Implementation differences |
| API upgrade | New API | Supporting provider | Current DB | Namespace/feature shifts |
| DB migration | New API | New provider | New DB | Dialect, constraints |
| Full target | Target stack | Target stack | Target stack | End-to-end correctness |
| Negative compatibility | Old API | Incompatible provider/config | Test DB | Fail fast / clear diagnostics |

Not every cell is vendor-supported. Do not run unsupported combinations and blame provider bugs when they fail.

### 7.1. Stratify Suites by Cost

- Every PR: compile, smoke bootstrap, CRUD, basic queries, mapping, basic transactions.
- Daily or release candidate: full provider/database matrix.
- Pre-cutover: concurrency, load/locking, migration rehearsal, rollback verification.

### 7.2. Log Exact Job Identity

Example job metadata:

~~~text
api=JakartaPersistence-3.x
provider=Hibernate-or-EclipseLink + exact tested version
database=PostgreSQL + exact tested version
jdk=exact runtime
transaction=RESOURCE_LOCAL
schemaMigration=V27
~~~

Substitute exact versions in real builds; never claim “Hibernate compatible” after testing only one specific patch release.

---

## 8. Sample Portable Entity for Cross-Provider Suites

An entity usable consistently across providers:

~~~java
import jakarta.persistence.*;
import java.time.Instant;

@Entity
@Table(
    name = "customer",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customer_tenant_code",
        columnNames = {"tenant_id", "customer_code"}
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "customer_code", nullable = false)
    private String code;

    @Column(nullable = false)
    private String displayName;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private CustomerStatus status;

    @Version
    private long version;

    @Column(name = "created_at")
    private Instant createdAt;

    protected Customer() {}

    public Customer(
            Long tenantId,
            String code,
            String displayName) {
        this.tenantId = tenantId;
        this.code = code;
        this.displayName = displayName;
        this.status = CustomerStatus.ACTIVE;
    }

    public Long getId() { return id; }
    public Long getTenantId() { return tenantId; }
    public String getCode() { return code; }
    public String getDisplayName() { return displayName; }
    public CustomerStatus getStatus() { return status; }
    public long getVersion() { return version; }

    public void rename(String value) {
        displayName = value;
    }
}

enum CustomerStatus {
    ACTIVE, SUSPENDED
}
~~~

`SEQUENCE` suits DBs with native sequences. If the matrix includes a DB lacking sequences, use an appropriate mapping profile while **documenting why the generator differs** rather than attributing strategy differences blindly to the provider.

### 8.1. Keep Entity Semantics Identical Across Matrix Jobs

Do not mutate the business model just to force new tests green unless backed by an approved migration. Express mapping adjustments via isolated config/adapters.

### 8.2. Versioning vs. Business Uniqueness

`@Version` catches stale updates; `UNIQUE(tenant_id, customer_code)` guards business identity. Neither replaces the other.

---

## 9. `PurchaseOrder` Model and Parent–Child Associations

~~~java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private List<OrderLine> lines =
        new ArrayList<>();

    @Version
    private long version;

    protected PurchaseOrder() {}

    public PurchaseOrder(Customer customer) {
        this.customer = customer;
    }

    public void addLine(OrderLine line) {
        lines.add(line);
        line.setOrder(this);
    }

    public void removeLine(OrderLine line) {
        lines.remove(line);
        line.setOrder(null);
    }

    public Long getId() { return id; }
    public List<OrderLine> getLines() {
        return lines;
    }
}
~~~

~~~java
@Entity
@Table(name = "order_line")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(nullable = false)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String sku, int quantity) {
        this.sku = sku;
        this.quantity = quantity;
    }

    public void setOrder(PurchaseOrder order) {
        this.order = order;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public int getQuantity() { return quantity; }
}
~~~

Supply the Java imports and table/sequence DDL matching your test fixture database.

### 9.1. Contracts to Verify

- `persist(order)` cascades line creation.
- Owning side `OrderLine.order` governs the FK.
- `removeLine` on a persistent child with `orphanRemoval` deletes the child.
- `remove(order)` deletes the graph according to cascade policy.
- `merge` of a detached graph exhibits well-verified behavior.
- Lazy associations are accessed cleanly inside transaction/fetch boundaries.

### 9.2. Do Not Rely on SQL Statement Ordering Between Providers

Providers may batch or reorder `INSERT`s within FK rules. Assert final rows and FKs rather than assuming parent/child statements print in identical log order.

---

## 10. Verifying Bootstrap With the Exact Provider

With `RESOURCE_LOCAL` JPA:

~~~java
EntityManagerFactory emf =
    Persistence.createEntityManagerFactory(
        "compatibility-test"
    );
~~~

If the persistence unit leaves the provider unspecified, tests can boot an unintended implementation when multiple providers sit on the classpath.

### 10.1. Explicitly Declare `<provider>` in `persistence.xml`

Example config for a **Hibernate-only profile**:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
  <persistence-unit name="compatibility-test"
                    transaction-type="RESOURCE_LOCAL">
    <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
    <class>com.example.Customer</class>
    <class>com.example.PurchaseOrder</class>
    <class>com.example.OrderLine</class>
    <properties>
      <!-- JDBC, dialect, and schema settings per test profile -->
    </properties>
  </persistence-unit>
</persistence>
~~~

XML schema version and class names must match the live API and provider. For EclipseLink, configure the matching EclipseLink provider class and properties instead of placing two providers on the classpath hoping discovery guesses right.

### 10.2. Never Switch Providers by Accidental Classpath Ordering

Maintain isolated build/test profiles selecting one explicit implementation. If multiple providers must share one JVM, isolate resources, services, enhancement, and config, and verify the active provider explicitly.

### 10.3. Fail Fast on Misconfigured Bootstrap

Smoke tests must fail immediately if entity mappings are missing, connections fail, API level mismatches, `EntityManager` creation fails, or the wrong provider boots.

---

## 11. Separating Portable Contracts From Vendor-Specific Suites

Recommended layout:

~~~text
test/
  portable/
    CrudContractTest
    MappingContractTest
    QueryContractTest
    TransactionContractTest
    AssociationContractTest
    ConcurrencyContractTest
  provider/
    HibernateExtensionTest
    EclipseLinkExtensionTest
  database/
    PostgresSpecificTest
    MysqlSpecificTest
  migration/
    SchemaUpgradeTest
    LegacyDataCompatibilityTest
  performance/
    WritePathBudgetTest
    NPlusOneBudgetTest
~~~

### 11.1. Portable Suite

Exercises standard spec behaviors and business contracts; identical assertions execute across every supported provider matrix cell.

### 11.2. Extension Suite

Code relying on Hibernate `@Filter`, `@BatchSize`, custom `UserType`, cache hints, statistics, or EclipseLink weaving/descriptor features belongs in dedicated suites—these are not portability guarantees.

### 11.3. Database Suite

Native JSON operators, partial indexes, sequences, stored procedures, and lock nuances belong in engine-specific suites.

### 11.4. Do Not Force Portable Tests to Pass on Unsupported Features

When a spec version or DB omits a feature, skip or separate that job transparently with a clear reason rather than weakening assertions secretly.

---

## 12. JUnit 5 Harness for Running One Suite Across Environments

A minimal harness resolving the persistence unit from a system property:

~~~java
public final class JpaCompatibilityHarness {

    private JpaCompatibilityHarness() {}

    public static EntityManagerFactory createFactory() {
        String unit = System.getProperty(
            "test.persistence.unit",
            "compatibility-test"
        );

        return Persistence.createEntityManagerFactory(unit);
    }

    public static <T> T transaction(
            EntityManagerFactory emf,
            Function<EntityManager, T> operation) {

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();

            T result = operation.apply(em);

            tx.commit();
            return result;
        } catch (RuntimeException | Error problem) {
            if (tx.isActive()) {
                try {
                    tx.rollback();
                } catch (RuntimeException rollbackFailure) {
                    problem.addSuppressed(rollbackFailure);
                }
            }
            throw problem;
        } finally {
            em.close();
        }
    }
}
~~~

Imports include `jakarta.persistence.*` and `java.util.function.Function`. With Spring/JTA-managed EntityManagers, use the framework's transaction manager rather than this `RESOURCE_LOCAL` helper.

### 12.1. Why Create a New `EntityManager` Per Call?

Verifying DB commits requires reading from a separate context so first-level cache cannot produce false passes.

### 12.2. Switch Providers via Build Profiles

Run the exact same test classes in two separate jobs swapping provider classes, dependencies, and persistence units. Record both JPA spec version and provider version for reproducibility.

---

## 13. JUnit 5 Test Verifying `persist`/`find` and Commit

~~~java
@Test
void persistAndFind_workAcrossProviders() {
    String code = "C-" + UUID.randomUUID();

    Long id = JpaCompatibilityHarness.transaction(
        emf,
        em -> {
            Customer customer = new Customer(
                42L, code, "Alice"
            );

            em.persist(customer);
            em.flush();

            assertTrue(em.contains(customer));
            assertNotNull(customer.getId());

            return customer.getId();
        }
    );

    Customer reloaded = JpaCompatibilityHarness.transaction(
        emf,
        em -> em.find(Customer.class, id)
    );

    assertNotNull(reloaded);
    assertEquals(42L, reloaded.getTenantId());
    assertEquals(code, reloaded.getCode());
    assertEquals("Alice", reloaded.getDisplayName());
}
~~~

### 13.1. Do Not Read Back in the Same Persistence Context

Calling `em.find(Customer.class, id)` right after `persist` can return the managed L1 instance without hitting SQL, proving nothing about transaction commit.

### 13.2. Do Not Assert Generated IDs Before Flush Across All Strategies

`IDENTITY`, `SEQUENCE`, `TABLE`, and `UUID` allocate IDs at different points. Focus assertions on post-flush and post-commit postconditions.

### 13.3. Never Use Exact SQL Text as the Correctness Oracle

Providers can emit different SQL statements while persisting identical logical rows.

---

## 14. Testing Managed Dirty Checking

~~~java
@Test
void dirtyChecking_updatesManagedEntity() {
    Long id = createCustomerFixture();

    JpaCompatibilityHarness.transaction(emf, em -> {
        Customer managed = em.find(
            Customer.class, id
        );

        managed.rename("Updated Name");

        // Do not call em.merge(managed).
        return null;
    });

    String title = JpaCompatibilityHarness.transaction(
        emf,
        em -> em.find(
            Customer.class, id
        ).getDisplayName()
    );

    assertEquals("Updated Name", title);
}
~~~

### 14.1. Expected Behavior

JPA tracks changes on managed entities. Once committed, a fresh context must observe the updated state.

### 14.2. Do Not Pin Exact `UPDATE` Emission Timing

One provider may flush before a query while another flushes at commit. As long as final outcomes satisfy the contract, avoid asserting that `UPDATE` fires right inside the setter.

---

## 15. Testing Detached `merge` and Returned Managed Instances

~~~java
@Test
void merge_detachedCopiesStateToManagedResult() {
    Long id = createCustomerFixture();

    Customer detached = JpaCompatibilityHarness.transaction(
        emf,
        em -> em.find(Customer.class, id)
    );

    detached.rename("Detached State");

    JpaCompatibilityHarness.transaction(emf, em -> {
        assertFalse(em.contains(detached));

        Customer managed = em.merge(detached);

        assertTrue(em.contains(managed));
        assertFalse(em.contains(detached));
        assertNotSame(detached, managed);
        assertEquals("Detached State",
                     managed.getDisplayName());

        return null;
    });

    String stored = JpaCompatibilityHarness.transaction(
        emf,
        em -> em.find(
            Customer.class, id
        ).getDisplayName()
    );

    assertEquals("Detached State", stored);
}
~~~

### 15.1. Both Providers Must Uphold These Semantics

`merge` does not reattach the passed-in object; it returns a managed instance with copied persistent state per JPA merge rules.

### 15.2. Never Assert `merge` Always Emits a `SELECT`

If the context already holds a managed instance with the same identity, or L2 cache intervenes, SQL counts can vary while remaining spec-compliant.

### 15.3. Test Detached Stale Versions Separately

When `@Version` exists, test merging a stale snapshot after a concurrent commit inside dedicated optimistic locking tests rather than mixing it into basic CRUD.

---

## 16. Testing `remove` and Rollback

~~~java
@Test
void remove_committedEntityDisappears() {
    Long id = createCustomerFixture();

    JpaCompatibilityHarness.transaction(emf, em -> {
        Customer managed = em.find(
            Customer.class, id
        );

        assertNotNull(managed);

        em.remove(managed);
        em.flush();

        return null;
    });

    Customer missing = JpaCompatibilityHarness.transaction(
        emf,
        em -> em.find(Customer.class, id)
    );

    assertNull(missing);
}
~~~

Write a companion test performing `persist` or `remove`, calling `flush()`, then calling `rollback()`, and asserting via a fresh transaction that the DB kept zero changes.

### 16.1. Removing a Detached Entity Is Invalid

Test `em.remove(detached)` against standard expectations—typically `IllegalArgumentException`. Never “fix” a migration by removing that check in a newer provider.

### 16.2. Do Not Equate `@PostRemove` With Post-Commit

Callbacks may fire before a transaction later rolls back for another reason. Compatibility suites must distinguish lifecycle callbacks from durable commits.

---

## 17. Testing Entity Lifecycle Callbacks

Standard callbacks:

- `@PrePersist` / `@PostPersist`.
- `@PreUpdate` / `@PostUpdate`.
- `@PreRemove` / `@PostRemove`.
- `@PostLoad`.

### 17.1. Example

~~~java
@PrePersist
void prePersist() {
    if (createdAt == null) {
        createdAt = Instant.now();
    }
}
~~~

Test steps:
1. Instantiate a new entity.
2. Persist and flush inside a transaction.
3. Assert basic local state was populated.
4. Commit.
5. Read back in a fresh context to verify DB persistence.

### 17.2. Do Not Require Callbacks at One Exact Java Statement

Providers may defer SQL until flush; callback timing follows the JPA lifecycle rather than necessarily triggering right after a setter.

### 17.3. Callback Ordering With Inheritance and Listeners

When using superclass listeners, entity listeners, and entity callbacks together, test against spec ordering rules and isolate any vendor-specific assumptions.

### 17.4. Never Call `EntityManager` Inside Callbacks for Portability

Running nested queries, modifying relationships, or firing external side effects inside lifecycle callbacks creates brittle coupling and violates portable callback rules. Move business side effects into services, outboxes, or transaction-aware hooks.

---

## 18. Access Type: Field vs. Property Mapping

Two state-access modes:

~~~java
@Id
private Long id;
~~~

or:

~~~java
@Id
public Long getId() {
    return id;
}
~~~

The placement of `@Id` normally determines the default access type under JPA rules.

### 18.1. Checks Before Upgrading

- Field-access annotations sit on fields.
- Property-access annotations sit on getters.
- `@Access(FIELD)` / `@Access(PROPERTY)` is explicit wherever overridden.
- `@Transient` sits in matching locations.
- Annotations are never accidentally split across fields and getters where providers might interpret them differently.

### 18.2. Side-Effecting Getters Are Dangerous

A property-access getter performing network I/O or mutating state can be invoked at unexpected times across providers. Catch and refactor getters into pure accessors.

### 18.3. Bytecode Enhancement and Proxies

Bytecode enhancement or weaving alters dirty tracking and lazy loading mechanics. When changing providers, run tests with production instrumentation enabled—not merely plain entity compilation.

---

## 19. Embedded Types and Composite IDs

For `@EmbeddedId` or `@IdClass`, compatibility tests must cover:

- Stable identity `equals`/`hashCode`.
- Lookups via composite PK instances.
- Mapped column names and types.
- `@MapsId` relationships if present.
- Composite foreign-key references.
- Physical DB constraint and DDL alignment.

### 19.1. Embedded ID Example

~~~java
@Embeddable
public class MembershipKey implements Serializable {
    private Long tenantId;
    private Long userId;

    protected MembershipKey() {}

    public MembershipKey(Long tenantId, Long userId) {
        this.tenantId = tenantId;
        this.userId = userId;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof MembershipKey that)) {
            return false;
        }
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(userId, that.userId);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, userId);
    }
}
~~~

Imports include `java.io.Serializable` and `java.util.Objects`.

### 19.2. Test Composite PK Lookups Directly

`em.find(Membership.class, new MembershipKey(tenant, user))` must return the exact entity without cross-tenant collisions when two tenants share the same `userId`.

### 19.3. Distinguish Provider Quirks From Broken Mappings

A composite key missing proper `equals`/`hashCode` is a mapping/code defect, not a “valid EclipseLink vs. Hibernate difference.”

---

## 20. `AttributeConverter`, Enums, and Temporal Types

### 20.1. Enums

~~~java
@Enumerated(EnumType.STRING)
private CustomerStatus status;
~~~

Assert post-commit rows retain string enum names. Avoid `ORDINAL` if schemas need stability. When migrating legacy ordinal columns, migrate existing data semantically rather than only flipping the annotation to `STRING`.

### 20.2. `AttributeConverter`

~~~java
@Converter(autoApply = false)
public class CurrencyCodeConverter
        implements AttributeConverter<CurrencyCode, String> {

    @Override
    public String convertToDatabaseColumn(
            CurrencyCode code) {
        return code == null ? null : code.value();
    }

    @Override
    public CurrencyCode convertToEntityAttribute(
            String value) {
        return value == null
            ? null
            : new CurrencyCode(value);
    }
}
~~~

Test persistence/readback, null inputs, provider invocation, and column type mapping. Here `CurrencyCode` is an application-defined domain value object.

### 20.3. Temporal Types

Test `Instant`, `LocalDate`, `LocalDateTime`, timezones, and precision when used. Databases may truncate microseconds/milliseconds or apply differing timezone rules.

### 20.4. Numeric Types

Test `BigDecimal` scale/precision, rounding, and DB column DDL. Never assume JDBC drivers return identical numeric scale across all databases.

### 20.5. `NULL` Handling

Verify nullable vs. non-null columns, converter null handling, and SQL defaults. A Java `null` field may override a DB `DEFAULT` if the provider emits an explicit `NULL` in `INSERT`.

---

## 21. Associations, Ownership, Cascades, and `orphanRemoval`

Object-graph persistence is a frequent source of divergence when switching providers.

### 21.1. Owning Side

~~~java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines;

@ManyToOne
@JoinColumn(name = "order_id")
private PurchaseOrder order;
~~~

`OrderLine.order` owns the FK. Tests must set the owning side; adding solely to the inverse collection does not guarantee FK persistence.

### 21.2. `CascadeType.PERSIST`

Persisting a parent with cascade `PERSIST` must persist children per mapping. Fresh reads confirm FKs and child rows exist.

### 21.3. `CascadeType.MERGE`

Merging a detached parent with children propagates only when `MERGE` or `ALL` is mapped. Inspect the returned managed graph.

### 21.4. `CascadeType.REMOVE`

Removing a parent with cascade `REMOVE` removes children per contract; DB FK constraints can affect SQL deletion ordering.

### 21.5. `orphanRemoval`

Removing a *persistent* child from a parent collection marked `orphanRemoval=true` deletes the child by flush/commit. Never test this with a transient unpersisted child expecting a `DELETE` statement.

### 21.6. Many-to-Many

Avoid casual `CascadeType.REMOVE` between independent aggregate roots. Switching providers can expose latent bugs previously hidden by SQL execution order.

---

## 22. Inheritance Strategies

Standard JPA strategies:

- `InheritanceType.SINGLE_TABLE`.
- `InheritanceType.JOINED`.
- `InheritanceType.TABLE_PER_CLASS`.

### 22.1. Test Every Active Strategy Thoroughly

- Persist a subtype and look it up via the base type.
- Run polymorphic JPQL queries.
- Verify discriminator column values and mappings.
- Check inheritance joins and result counts.
- Verify nullable/non-null column constraints in `SINGLE_TABLE`.
- Verify foreign keys and cascades in `JOINED`.
- Check union-like query behavior/performance in `TABLE_PER_CLASS`.

### 22.2. Do Not Pin Provider-Specific Discriminator SQL

Assert subclass runtime types, field values, and result sets; keep SQL shape checks in the performance suite.

### 22.3. Constructor and Proxy Compatibility

Entity classes must honor no-arg constructor and non-final/visibility rules per JPA spec. Non-portable patterns tolerated by one Hibernate optimization may fail under another provider.

---

## 23. JPQL Grammar: Run the Full Query Suite Before Cutover

Representative queries to exercise:

~~~java
SELECT c
FROM Customer c
WHERE c.tenantId = :tenantId
  AND c.status = :status
ORDER BY c.id
~~~

~~~java
SELECT o
FROM PurchaseOrder o
JOIN o.customer c
WHERE c.code = :code
~~~

~~~java
SELECT c.status, COUNT(c)
FROM Customer c
WHERE c.tenantId = :tenantId
GROUP BY c.status
~~~

### 23.1. Hibernate HQL Extensions Are Not Portable JPQL

A query may rely on syntax Hibernate accepts that standard JPQL or EclipseLink rejects. If portability is a goal, stick to standard JPQL or isolate provider-specific paths.

### 23.2. Test Both Parsing and Execution

Named queries may be validated at bootstrap or lazily on first use depending on config. Execute critical queries against real fixtures to verify semantics, not merely syntax parsing.

### 23.3. Test Parameter Binding Variants

- Named parameters.
- Positional parameters where used.
- Enum parameters.
- Entity parameters.
- Collection parameters inside `IN`.
- Explicit null handling.
- Query hints and lock modes.

---

## 24. Result Cardinality and Exception Semantics

Test all three states for `getSingleResult()`:

| Result Set | Expected Behavior |
|---|---|
| Zero rows | `NoResultException` |
| Exactly one row | Returns result |
| Multiple rows | `NonUniqueResultException` |

With `getResultList()`, zero matches return an empty list.

### 24.1. `COUNT` and `SUM` on Empty Sets

~~~java
Long count = em.createQuery(
    "SELECT COUNT(c) FROM Customer c WHERE c.code = :code",
    Long.class
)
.setParameter("code", "NOT-PRESENT")
.getSingleResult();
~~~

Un-grouped `COUNT` returns scalar `0` on zero rows, whereas `SUM`/`AVG` can return `null` on empty sets. Never write tests expecting `NoResultException` for un-grouped aggregates.

### 24.2. `GROUP BY` Changes Cardinality

A `GROUP BY status` query can return multiple rows. Calling `getSingleResult()` is a broken query contract, not a provider regression.

### 24.3. Null Scalar Result vs. Missing Row

A nullable scalar column can return **one row whose value is null**. Never confuse that with a zero-row result. With `getSingleResultOrNull()`, project an identifier too when business logic needs to tell those cases apart.

---

## 25. `JOIN`, `DISTINCT`, and Duplicate Entity Results

Example:

~~~java
SELECT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.id = :id
~~~

An Order with three Lines produces three SQL joined rows. Provider entity identity / result deduplication behavior can differ across versions and query semantics.

### 25.1. Portable Assertion Pattern

When business logic needs distinct root entities, write it explicitly:

~~~java
SELECT DISTINCT o
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.id = :id
~~~

Assert exact distinct root IDs and zero unintended business duplicates.

### 25.2. DTO Projections Differ From Entity Identity

~~~java
SELECT new com.example.LineView(
    o.id, l.sku
)
FROM PurchaseOrder o
JOIN o.lines l
WHERE o.id = :id
~~~

When an Order has three Lines, the projection validly returns three DTO rows—never expect entity-level deduplication to collapse them into one DTO.

### 25.3. Left Joins

Test parents with zero children. `LEFT JOIN` differs from `INNER JOIN` in cardinality, especially if a `WHERE` clause filters the right-hand side.

---

## 26. Pagination, Count Queries, and `ORDER BY`

~~~java
TypedQuery<Customer> query = em.createQuery(
    """
    SELECT c FROM Customer c
    WHERE c.tenantId = :tenantId
    ORDER BY c.id
    """,
    Customer.class
);

query.setFirstResult(offset);
query.setMaxResults(limit);
~~~

### 26.1. Deterministic `ORDER BY`

Without deterministic ordering (including a unique tie-breaker), databases can return shifting pages across valid SQL executions. Always specify explicit sort keys and tie-breakers in pagination tests.

### 26.2. Keep Count Filters Identical to Data Filters

Data and count queries must apply identical tenant, ACL, and business predicates. With to-many joins, use `COUNT(DISTINCT root)` or `EXISTS` rather than counting multiplied join rows.

### 26.3. Collection Fetch Joins + Pagination

Paginating over a to-many fetch join can trigger warnings, silently paginate in memory, or fail outright depending on provider and settings. Test small page sizes on parents with multiple children and monitor SQL counts. The reliable pattern is paginating root IDs first and fetching graphs in a second query.

### 26.4. Keyset Pagination

When using cursor pagination, test tie-breakers, tenant predicates, comparison types, and inclusive/exclusive bounds on every target DB.

---

## 27. Criteria API and Static Metamodel

A portable Criteria query:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();

CriteriaQuery<Customer> cq =
    cb.createQuery(Customer.class);

Root<Customer> c = cq.from(Customer.class);

cq.select(c)
  .where(cb.equal(
      c.get("tenantId"), tenantId
  ))
  .orderBy(cb.asc(c.get("id")));

List<Customer> result =
    em.createQuery(cq).getResultList();
~~~

### 27.1. Verify Criteria Matches JPQL Semantics

Run against identical fixtures and compare returned IDs, order, and filters—never literal SQL strings.

### 27.2. Regenerate Static Metamodel Classes

If code uses generated `Customer_` classes, upgrades require matching annotation processors for the right namespace and API. Clean stale generated sources in CI and ensure no old `javax.persistence.metamodel.*` artifacts leak into `jakarta` modules.

### 27.3. Complex Criteria Features

Exercise multi-root joins, `JoinType.LEFT`, correlated subqueries, `cb.exists`, `cb.construct`, and `GROUP BY` if used in production.

### 27.4. Never Reuse `Predicate`s Across Separate Queries

Criteria AST nodes bind to a specific `Root`/`CriteriaQuery`. Rebuild roots, joins, and predicates cleanly for count queries rather than transplanting nodes arbitrarily from the data query.

---

## 28. Native SQL and Stored Procedures

Native SQL inherently ties to database dialects:

~~~java
List<?> rows = em.createNativeQuery(
    """
    SELECT id, customer_code
    FROM customer
    WHERE tenant_id = :tenantId
    """
)
.setParameter("tenantId", tenantId)
.getResultList();
~~~

### 28.1. Divergences to Test

- Identifier quoting and case sensitivity.
- SQL function names.
- Pagination syntax.
- `RETURNING` and identity retrieval.
- JSON and array column types.
- Boolean, UUID, and timestamp mappings.
- JDBC scalar return types.
- `@SqlResultSetMapping` / constructor mapping.
- Stored procedure parameter modes and types.
- Vendor-specific lock hints.

### 28.2. Never Blame JPQL Spec Compliance for Native SQL Failures

If native SQL targets PostgreSQL specifically, a MySQL failure reflects intentional DB coupling rather than a non-compliant JPA provider. Separate DB-specific suites clearly.

### 28.3. Re-Verify Security Scoping

Native queries bypass ORM filters, soft-delete clauses, and tenant predicates automatically applied to entities. Whenever changing providers, re-verify all native read/write paths against cross-tenant fixtures.

---

## 29. Flush Modes and Query Visibility

JPA defines `FlushModeType.AUTO` and `COMMIT`.

### 29.1. `AUTO`

Providers must keep query results consistent with pending persistence-context changes under `AUTO` semantics, either by flushing SQL or via equivalent mechanisms.

### 29.2. `COMMIT`

Visibility of unflushed changes to queries prior to commit is not guaranteed the same way across all cases.

### 29.3. Test Strategy

Separate:
- Managed getters after setters.
- `find` by PK within L1.
- JPQL queries inside transactions holding pending changes.
- Explicit `em.flush()`.
- Post-commit queries in a fresh EM.

### 29.4. Never Use Undefined Behavior as a Portability Oracle

When the specification leaves visibility unspecified in an edge case, do not force two providers to match—use explicit `flush()` or redesign the transaction/query boundary.

---

## 30. `RESOURCE_LOCAL`, JTA, and Spring Transactions

A `RESOURCE_LOCAL` JPA flow:

~~~java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    em.persist(customer);

    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
~~~

In JTA or Spring environments, the container/framework owns the transaction. Never call `em.getTransaction()` on a JTA-managed `EntityManager`.

### 30.1. Essential Regression Cases

- Successful transaction commit.
- Rollback after flush.
- Constraint violations at flush and commit.
- Nested service calls and propagation behavior.
- Read-only transactions.
- Optimistic lock conflicts.
- Transaction timeouts.
- Self-invocation pitfalls on Spring `@Transactional` proxies.
- Commit exceptions thrown after the service method body returns.

### 30.2. Do Not Confuse JPA Exception Rules With Spring Rollback Rules

JPA `NoResultException` does not automatically mark a transaction rollback-only under JPA rules, whereas Spring rolls back unchecked exceptions exiting a `@Transactional` proxy by default. Always anchor assertions to the true transaction owner.

### 30.3. Commit ACK Loss

If a network drop occurs during `COMMIT`, the client cannot know whether the DB committed. Retry tests require idempotency keys and fresh-transaction reconciliation rather than assuming exception equals rollback.

---

## 31. Optimistic Locking Must Be Tested Across Two Contexts

~~~text
Context A: load Customer version V
Context B: load Customer version V
A updates and commits -> version V+1
B attempts stale update -> conflict
~~~

### 31.1. Test Flow

1. Persist fixture and commit.
2. Load the same row in two independent `EntityManager`s.
3. Have A mutate and commit.
4. Have B mutate and flush/commit its stale snapshot.
5. Assert the expected optimistic-lock failure cause chain.
6. Read back in a fresh context confirming the winner's state with zero lost updates.

### 31.2. `@Version` Does Not Enforce Authorization

An unauthorized caller can still supply a valid version number. Re-verify row-level ACL and tenant predicates separately whenever changing providers.

### 31.3. Exception Timing Can Vary

One provider may fail at `merge`, another at `flush` or `commit`. Wrap the whole transactional unit of work in assertions rather than pinning one single Java call.

### 31.4. Never Share One `EntityManager`

Two references in one context do not represent two independent snapshots.

---

## 32. Pessimistic Locks and Timeout Hints

A JPA pessimistic lock:

~~~java
Customer customer = em.find(
    Customer.class,
    id,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

### 32.1. What to Test

- Is the lock mode supported by the DB and provider?
- Are two competing transactions serialized properly?
- Are timeouts honored per contract and DB?
- Do locks release on commit and rollback?
- Does the application retry deadlocks per policy?
- How do `PessimisticLockException` and `LockTimeoutException` surface and translate?

### 32.2. Uneven Query Hint Support

Lock and timeout hints may be partially supported or ignored depending on provider and DB. Avoid `Thread.sleep()` timers as CI oracles; check actual blocking outcomes and DB wait diagnostics.

### 32.3. Target Graceful Degradation When Needed

If a DB/provider lacks support for a specialized lock mode, verify an explicit fallback design or fail-fast check rather than silently assuming the lock took effect.

---

## 33. First-Level Cache, Second-Level Cache, and Query Cache

### 33.1. First-Level Cache

One persistence context maintains a single Java instance per entity identity. `assertSame` inside the same EM is an essential portable contract.

### 33.2. Second-Level Cache

L2 cache setup, invalidation, concurrency strategies, and entity opt-in differ completely across providers. Never expect Hibernate L2 config to carry over unchanged to EclipseLink.

### 33.3. Query Cache

Query caching is normally a vendor extension; upgrades can alter cache keys and invalidation triggers. Test data freshness after `UPDATE`/`DELETE` and strict tenant scoping, not only cache hit ratios.

### 33.4. Avoiding Cache-Induced False Positives

When asserting DB state:
- Commit the transaction.
- Open a fresh EM and transaction.
- Control or bypass L2 cache as needed.
- Never reuse the write context's managed object.
- Use direct queries or JDBC checks when asserting physical consistency.

### 33.5. Multi-Tenant Cache Keys

Caches missing a tenant discriminator can serve another tenant's object when numeric IDs collide. Verify tenant isolation security before optimizing hit rates.

---

## 34. `LAZY`, `EAGER`, `EntityGraph`, and Provider-Specific Fetching

Even with `FetchType.LAZY` or `EAGER`, SQL counts and loading points depend on provider, bytecode enhancement, and query plans.

### 34.1. Separate Behavioral Contracts From Performance

Contract tests verify association data is readable inside allowed transaction boundaries. Separate performance tests measure N+1 queries, fetch joins, round trips, and heap usage.

### 34.2. `LAZY` Is a Hint in Some Mappings

Providers are allowed by spec to fetch eagerly in certain cases; never force portable functional tests to demand strictly one SQL query on association access.

### 34.3. `EntityGraph`

Test named and dynamic entity graphs: confirm intended attributes populate without leaking unrelated graphs. Keep vendor-specific graph hints isolated.

### 34.4. Detached Lazy Access

Hibernate may throw `LazyInitializationException`, while another provider behaves differently. Map DTOs before closing transactions instead of building control flow around vendor-specific exceptions.

---

## 35. Entity Listeners, Converters, and Bean Validation Integration

When applications rely on `@PrePersist`/`@PreUpdate` normalization or Bean Validation constraints, compatibility tests must verify:

- Callbacks fire at proper lifecycle points.
- Validation triggers in the configured lifecycle phase.
- Validation exceptions translate properly.
- Converters execute for both basic and embedded attributes.
- DB constraints still guard data when validation is bypassed.
- Zero external pre-commit side effects fire outside transactions.

### 35.1. Bean Validation Package Changes

During Jakarta EE upgrades, `javax.validation` and `jakarta.validation` are separate namespaces. Check dependencies and exception handlers cleanly.

### 35.2. Providers Do Not Replace Domain Validation Policies

Because Hibernate and EclipseLink flush differently, keep domain validation explicit rather than relying on one provider happening to check constraints earlier.

---

## 36. Schema Generation and Migration DDL

Never enable `create-drop` and conclude a new provider matches the production schema. Production typically deploys Flyway, Liquibase, or controlled SQL scripts.

### 36.1. Test Against Migration-Built Schemas

A dedicated profile should:
1. Provision an empty DB/schema.
2. Run all migrations.
3. Bootstrap the provider with schema validation enabled.
4. Execute CRUD, query, and concurrency suites.
5. Forbid the ORM from dropping or creating tables.

### 36.2. Compare Mappings Against Real DDL

- Column names, lengths, and nullability.
- Primary and foreign keys.
- Unique constraints and composite indexes.
- Enum storage representations.
- Sequence names and increments.
- Identity columns.
- Timestamp precision and timezones.
- Decimal precision and scale.
- Column defaults.
- Join tables and their constraints.

### 36.3. Differing Provider DDL Generators Are Normal

Hibernate and EclipseLink may generate different DDL from `@Table(uniqueConstraints)`. Keep versioned migration scripts as the sole schema source of truth.

### 36.4. Test Against Legacy Data

A clean empty schema may pass while legacy rows containing nulls, truncated strings, ordinal enums, or older formats crash the new mapping. Rehearse migrations against sanitized representative data.

---

## 37. Sequences, Identity Columns, and Generated Keys

Example:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "customer_seq"
)
@SequenceGenerator(
    name = "customer_seq",
    sequenceName = "customer_seq",
    allocationSize = 50
)
private Long id;
~~~

### 37.1. What to Verify

- Sequence, table, or identity object exists in the DB.
- Concurrent inserts produce zero ID collisions.
- Generated IDs are populated by the point application code expects them.
- Flushes and rollbacks leave no corrupted committed rows.
- Provider sequence optimizer matches the DB sequence `INCREMENT`.
- Rolling deployments do not mix incompatible ID generator algorithms.
- JDBC batching throughput meets SLOs.

### 37.2. Never Assert Contiguous IDs

Sequence caches, pooling, and rollbacks create gaps; concurrent commits do not finish in ID order.

### 37.3. `AUTO` Is Provider-Dependent

`GenerationType.AUTO` can select a completely different generator after switching providers or dialects. Record the **effective strategy** and validate real DDL, SQL, and latency.

---

## 38. Performance Compatibility: N+1, Batching, Flush Cost

An upgrade can return identical rows while raising query count from 2 to 101.

### 38.1. Workflows to Benchmark

- Paginated 50-row DTO lists.
- Detailed `PurchaseOrder` + `OrderLine` loads.
- Batch persisting 1,000 entities.
- Updating 100 versioned rows.
- Cascaded graph deletions.
- Counts and pagination with joins and ACLs.
- Chunked exports.
- Multi-tenant reads.
- Concurrent unique-key inserts.

### 38.2. Key Metrics

| Metric | Purpose |
|---|---|
| SQL count / request | Detect N+1 |
| JDBC batches / executions | Verify batching |
| p50 / p95 / p99 latency | Service quality |
| DB CPU / WAL / locks | Spot bottlenecks |
| Heap / GC | Persistence context and cache footprint |
| Open connections | Transaction and pool health |
| Entity fetch counts | Catch unexpected loads |
| Error / retry rate | Stability |
| Data correctness incidents | Always higher priority than micro-optimizations |

### 38.3. Do Not Compare Raw Query Counts Mechanically

One provider may use a join where another uses a secondary SELECT for the same result. Treat query-count shifts as regressions only when they violate SLOs or defined budgets.

### 38.4. Hibernate-Specific Tuning

`hibernate.jdbc.batch_size`, `hibernate.order_inserts`, `@BatchSize`, and `@Fetch` are extensions. Switching providers requires replacing them with target-provider configs—EclipseLink will ignore Hibernate properties.

---

## 39. Spring Data JPA Compatibility

Spring Data abstractions:

~~~java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    Optional<Customer> findByTenantIdAndCode(
        Long tenantId,
        String code
    );
}
~~~

### 39.1. Query Derivation

Verify:
- Derived method-name parsing.
- Nested association paths.
- `Optional` / `List` / `Page` / `Slice` returns.
- Null parameter semantics per business rules.
- Custom `@Query` JPQL and native SQL.
- Interface projections and DTO constructors.
- Specifications and Criteria queries.
- Dynamic sorting and pagination.

### 39.2. Exception Translation

Spring translates JPA `NonUniqueResultException`, constraint errors, and lock failures into `DataAccessException` subtypes. Switching providers changes underlying cause chains. Assert business error semantics and API responses while checking root causes selectively.

### 39.3. Spring `@Transactional` Proxy

A method body can return before the transaction interceptor commits. Commit-time failures surface to the caller rather than inside the method body—wrap the full proxy call in assertions.

### 39.4. Spring Boot Dependency Alignment

Spring Boot BOMs align compatible versions of Spring Data, Hibernate, Jakarta Persistence APIs, and JDBC drivers. Pinning an unsupported provider major version outside BOM alignment creates artificial failures unrelated to the JPA spec. Verify version compatibility matrices carefully.

---

## 40. `@DataJpaTest` and Implicit Transaction Rollback

~~~java
@DataJpaTest
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository repository;

    @Autowired
    TestEntityManager tem;

    @Test
    void savesCustomer() {
        Customer customer =
            new Customer(42L, "C-123", "Alice");

        Customer saved =
            repository.save(customer);

        tem.flush();
        tem.clear();

        assertTrue(
            repository.findById(
                saved.getId()
            ).isPresent()
        );
    }
}
~~~

### 40.1. Critical Distinction

`@DataJpaTest` normally runs inside a test transaction that rolls back afterward. `flush`/`clear` alone never prove commit durability.

### 40.2. Dedicated Commit Tests

To test transaction manager commits and rollbacks, use `TransactionTemplate`, `TestTransaction`, or opt specific tests out of outer test transactions.

### 40.3. Embedded Database Auto-Replacement

Spring slice tests may substitute an embedded DB automatically. When matrix cells require PostgreSQL or EclipseLink specifically, lock datasource and provider profiles cleanly so H2 or default Hibernate never sneaks back in.

---

## 41. Running Real Database Matrices With Testcontainers

A Spring integration example:

~~~java
@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class PostgresCustomerTest {

    @Container
    static PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16");

    @DynamicPropertySource
    static void config(
            DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }
}
~~~

Match the container image/version to supported DBs, and pair with build profiles to switch providers cleanly.

### 41.1. When Switching DB Engines

Run dedicated jobs/containers per target DB. Never force PostgreSQL-native SQL to pass on MySQL if the application intentionally targets PostgreSQL.

### 41.2. Limits of Single-Container Testing

A single container does not simulate replication lag, failover, distributed locks, or network partitions. Use fault-injection and staging tests for those scenarios.

---

## 42. CI Matrices Cannot Rely on One Arbitrary JAR Setup

A structured CI pipeline:

~~~text
Stage 1: Compile
   - API namespace + JDK + metamodel processor

Stage 2: Bootstrap smoke
   - baseline + target providers
   - assert actual runtime implementation

Stage 3: Portable suite
   - CRUD / mappings / JPQL / Criteria
   - constraints / transactions / concurrency

Stage 4: Provider extension suite
   - Hibernate-only features
   - EclipseLink-only features

Stage 5: Database-specific suite
   - native SQL / indexes / locks / schema migrations

Stage 6: Operational acceptance
   - N+1 / batching / latency guardrails
   - failover / reconciliation where relevant

Stage 7: Migration rehearsal
   - existing schema/data + target provider
   - rollback verification
~~~

### 42.1. Isolate Matrix Dependencies

Each matrix job must resolve the exact intended provider and API versions. Whenever multiple provider classes coexist, enforce explicit selection and assert no fallback occurred.

### 42.2. Build Execution Scope

This guide covers CI test architecture; exact Maven/Gradle execution commands follow your project pipeline setup.

### 42.3. Share Contract Suites

Execute the same portable contract test source against both baseline and target environments so neither profile secretly lowers expectations.

---

## 43. Classifying Matrix Failures

When a test fails, triage cleanly:

| Failure Category | Symptoms | Action |
|---|---|---|
| API incompatibility | `CompileError` / `NoSuchMethodError` | Align dependencies and API targets |
| Wrong provider | Unexpected runtime implementation | Fix classpath / `persistence.xml` |
| Mapping error | Bootstrap failure, unknown attribute | Fix annotations / access mode |
| Dialect / schema | Missing sequence, table, or type | Update DDL migrations / config |
| JPQL extension | Query fails parsing on new provider | Rewrite to portable JPQL or adapter |
| Result semantics | Wrong nulls, cardinality, or order | Fix query contract or fixtures |
| Lifecycle regression | Cascade/merge/remove diverges | Align mapping and provider behavior |
| Transaction bug | Rollback/commit diverges from contract | Inspect transaction owner and config |
| Cache bug | Stale or cross-tenant reads | Fix cache keys and invalidation |
| Concurrency issue | Lost updates / lock timeouts | Verify `@Version`, locks, and isolation |
| Performance regression | Degraded N+1, batching, or p99 | Tune fetch plans and settings |
| Test defect | Relies on undefined behavior | Fix test intent to match spec contract |

### 43.1. Do Not Blame Every Failure on “A Hibernate Bug”

Often application code relied on an HQL extension or non-portable mapping quirk. Cross-check against the spec, query shape, and business contract.

### 43.2. When a Provider Violates the Spec

If a provider demonstrably breaks defined standard behavior, keep a minimal reproducer, report against the exact provider/DB versions, and test any temporary application workaround carefully.

---

## 44. Prefer Provider-Resilient Assertions

Guiding principles:

- Assert **persisted row values** instead of raw SQL strings.
- Assert **managed vs. detached semantics** instead of proxy class names.
- Assert **committed transaction state** via fresh reads instead of ID presence.
- Assert **constraint failure semantics** instead of verbatim vendor messages.
- Assert **optimistic conflict outcomes** instead of exact millisecond timing.
- Assert **logical query cardinality** instead of physical joined row counts.
- Assert **authorization/tenant scoping** on returned IDs instead of SQL text.
- Assert **latency and SQL budgets** in performance suites rather than turning every functional test into a microbenchmark.

### 44.1. When Exact Native Integration Tests Still Matter

If the app relies on a custom SQL function, stored procedure, or provider hint, assert exact behavior inside the dedicated extension/DB suite—never mislabel it as a portable JPA contract.

---

## 45. Planning the Migration Before Switching Providers

Safe cutover sequence:

1. Inventory dependencies and vendor extensions.
2. Freeze baseline tests and document known quirks.
3. Confirm the target provider supports your API, JDK, and DB stack.
4. Pass compile and bootstrap smoke checks on the target profile.
5. Pass the portable CRUD, mapping, and query suites.
6. Pass transaction, cascade, locking, and constraint suites.
7. Port provider-specific annotations and hints.
8. Align DDL migrations and validate against legacy data fixtures.
9. Benchmark target workloads.
10. Run staged rehearsals using synthetic/sanitized datasets.
11. Monitor metrics and exception translation.
12. Prepare rollback procedures for data or latency regressions.
13. Roll out incrementally by tenant/service/region when supported.
14. Monitor post-cutover data correctness alongside uptime.

### 45.1. Irreversible Changes Need Special Care

Switching enum ordinal to string, changing PK `Long → UUID`, altering column precision, sequence allocators, discriminator columns, or table layouts requires explicit data migrations. Code rollback alone never reverts schema/data mutations.

### 45.2. Rolling Deployments With Coexisting App Versions

When old and new versions share one database during deployment, verify backward/forward schema compatibility, sequence allocator harmony, and DTO/event compatibility—a new provider's ID strategy must not collide with the old version.

### 45.3. Never Patch Schema Drift With ORM `create-drop` During Rollout

Production migrations must remain explicit and recoverable—never enable auto drop/create when a new provider complains about schema mismatches.

---

## 46. Cutover and Rollback Rehearsals With Production-Like Data

Rehearsal workflow:

~~~text
Existing database schema + sanitized data
                 |
                 v
     Apply migration scripts
                 |
                 v
     Start target provider/API
                 |
                 v
   Run compatibility contract suite
                 |
                 v
   Validate checksums/counts/keys/FKs
                 |
                 v
       Perform representative writes
                 |
                 v
    Test rollback-compatible path
                 |
                 v
      Confirm invariant remains true
~~~

### 46.1. Never Rehearse Only Against an Empty Schema

Empty schemas hide legacy nulls, duplicate keys, malformed dates, retired enum strings, and incompatible historic rows.

### 46.2. Verify Both Reads and Writes

After migrating, verify existing rows, FK integrity, row counts, aggregates, and domain invariants—not merely table existence.

### 46.3. Rollback Rehearsals Must Include New Writes

An older app binary might crash reading rows written by the new provider version even when schema downgrade looks clean. Always exercise rolling back after **writes performed by the target version**.

---

## 47. When to Keep a Provider-Specific Adapter

Sometimes applications require features outside standard JPA:

- Advanced batch fetching and statement tuning.
- Vendor-specific custom column types.
- Database lock hints.
- Specialized temporal or JSON mappings.
- Provider-specific cache APIs.
- Advanced query extensions.

### 47.1. Keep Extensions Out of the Core Domain

Isolate extensions behind narrow persistence adapters so future provider switches leave business logic untouched.

### 47.2. Enforce an Adapter Contract Suite

For example, `DocumentSearchPort.search(...)` must return identical DTOs and authorized IDs regardless of backend. Hibernate and EclipseLink adapters can use different internal implementations while passing the exact same contract suite.

### 47.3. Avoid Over-Abstracting Everything Unnecessarily

If your system commits exclusively to one provider and DB for clear value, keeping targeted extensions can be pragmatic—so long as they are documented and explicitly tested rather than pretending switching costs zero.

---

## 48. Post-Upgrade Observability

Monitor closely:

- Bootstrap and query-parsing errors.
- Rollback, constraint, and optimistic-lock error rates.
- Unexpected nulls or empty result pages.
- Cross-tenant authorization denials or leaks.
- N+1 queries, SQL counts, and slow-query logs.
- Connection pool wait times and timeouts.
- Cache hit/miss rates and stale-data incidents.
- Sequence allocation and ID generator anomalies.
- DB locks and deadlocks.
- Heap/GC pressure after loading entity graphs.
- Outbox lag and retries where applicable.
- API error rates and business correctness metrics.

### 48.1. Separate Real Failures From Telemetry Renames

New providers often rename logs and metrics. If an error counter drops to zero, verify bugs vanished rather than instrumentation mapping silently breaking.

### 48.2. Prioritize Data Correctness Over SQL Cosmetics

A duplicate business charge or cross-tenant leak demands immediate action; a changed table alias in SQL logs does not.

---

## 49. Common Anti-Patterns in Compatibility Testing

| Anti-Pattern | Problem | Alternative |
|---|---|---|
| Compiling and declaring compatibility | Ignores mappings, queries, and DB | Bootstrap + full integration suite |
| Not asserting runtime provider | Tests may still run old provider | Explicit provider identity checks |
| Mixing `javax` and `jakarta` API JARs | Binary/type mismatches | Clean dependency alignment |
| Testing solely on H2 | Misses dialect, locks, and DDL | Production-like containerized DB |
| Snapshot-matching exact SQL text | Breaks on aliases and ordering | Assert behavioral contracts |
| Skipping legacy data fixtures | Hidden old-row failures | Sanitized legacy-data rehearsals |
| Calling `find` in same EM as DB proof | L1 cache false positive | Fresh verification transaction |
| Using ID presence as commit proof | IDs can allocate pre-commit | Commit + fresh readback |
| Treating `merge` as reattach-in-place | Violates JPA lifecycle | Assert returned managed copy |
| Asserting non-spec SQL timing | False regressions | Assert postconditions |
| Picking `AUTO` without checking generator | ID strategy shifts silently | Verify effective generator |
| Skipping `@Version` tests | Silent lost updates | Two-context concurrency tests |
| Testing only `SELECT`s | Bulk DML/deletes fail silently | Full mutation test suite |
| Ignoring `COUNT`/pagination | Data leaks or broken pages | Scoped count/page tests |
| Overlooking native SQL paths | Provider filters bypassed | Dedicated DB/vendor suites |
| Testing only root entities | Cascade/FK/lazy bugs slip | Full association graph tests |
| Treating vendor hints as standard | Silently ignored elsewhere | Dedicated extension suite |
| Assuming `@DataJpaTest` rollback commits | False confidence | `TransactionTemplate` / explicit boundaries |
| Ignoring transitive dependency conflicts | Runtime classpath clashes | CI lockfiles and tree audits |
| Upgrading provider + DB + JDK at once | Tangled root causes | Isolated matrix axes |
| Skipping rollback rehearsals | Stuck during incidents | Tested cutover/rollback plan |

---

## 50. Hands-On Exercises

### Exercise 1. Switching Hibernate to EclipseLink

Is a test checking only `assertNotNull(em)` sufficient?

**Answer:** No. Assert the live provider implementation, entity mappings, queries, and DB transactions.

### Exercise 2. `javax` to `jakarta`

Why is changing import statements alone insufficient?

**Answer:** Binary APIs, `persistence.xml`, providers, validators, annotation processors, and transitive dependencies must all align on the `jakarta` namespace.

### Exercise 3. `GenerationType.UUID`

Does it compile against JPA 2.2?

**Answer:** No; it was standardized in Jakarta Persistence 3.1.

### Exercise 4. `getSingleResultOrNull`

Should a module targeting Jakarta Persistence 3.0 invoke it directly?

**Answer:** No, because the 3.0 API lacks that method; upgrade the API/runtime or use a portable alternative.

### Exercise 5. Two Providers Emitting Different SQL Aliases

**Answer:** Not an incompatibility as long as behavioral results and performance budgets hold.

### Exercise 6. `@DataJpaTest` `save` Followed by `clear`

**Answer:** Usually still runs inside an auto-rolled-back test transaction, proving nothing about commit durability.

### Exercise 7. `find` Immediately After `persist`

**Answer:** Returns the L1-managed instance; use a fresh transaction/EM to verify committed DB state.

### Exercise 8. Detached `merge`

**Answer:** Returns a managed copy while leaving the detached input detached.

### Exercise 9. Sequence `allocationSize`

**Answer:** Must stay aligned between the JPA generator optimizer and physical sequence DDL; provider changes can alter sequence increments and gaps.

### Exercise 10. `AUTO`

**Answer:** Provider and dialect choose the concrete strategy; inspect the effective generator explicitly.

### Exercise 11. HQL Query Works on Hibernate, Fails on EclipseLink

**Answer:** Check whether the query uses non-standard HQL extensions outside JPQL; rewrite to portable JPQL or extract an adapter.

### Exercise 12. `COUNT(*)` Disagrees With Data Page

**Answer:** Verify matching filters, join cardinality, `COUNT(DISTINCT)`/`EXISTS`, and tenant scoping.

### Exercise 13. To-Many `JOIN`

**Answer:** Compare distinct roots vs. joined rows; apply `DISTINCT` or DTO projections per contract.

### Exercise 14. `SUM` Over Zero Rows

**Answer:** Returns scalar `null` rather than throwing `NoResultException`; align test expectations to aggregate semantics.

### Exercise 15. Grouped JPQL Aggregates

**Answer:** Can return multiple rows; use `getResultList()` rather than `getSingleResult()`.

### Exercise 16. Criteria Metamodel Fails to Compile

**Answer:** Update annotation processors and rebuild generated sources cleanly under the target namespace and API.

### Exercise 17. Persisted Ordinal Enums

**Answer:** Converting from `ORDINAL` to `STRING` requires a data migration, not just changing the Java annotation.

### Exercise 18. `Instant` Precision Differs in DB

**Answer:** Assert readbacks at schema-supported precision/tolerance rather than demanding nanoseconds unsupported by the column.

### Exercise 19. Cascaded Child Not Saved

**Answer:** Inspect `CascadeType.PERSIST` and owning-side FK fields before blaming the new provider.

### Exercise 20. `orphanRemoval` Does Not Delete a New Transient Child

**Answer:** Check persistent child state and spec semantics; never expect `DELETE` for an unpersisted transient orphan.

### Exercise 21. `@Version` Stale Update

**Answer:** Use two independent persistence contexts and assert the optimistic conflict plus winning DB state.

### Exercise 22. Lock Timeouts

**Answer:** Check vendor/DB hint support, transaction ownership, and exception translation.

### Exercise 23. Hibernate `@Filter` on Native SQL

**Answer:** Provider entity filters do not apply automatically to native SQL; test explicit tenant predicates or DB RLS.

### Exercise 24. New Provider Introduces N+1

**Answer:** Functional tests may stay green; enforce SQL-count/latency budgets and tune fetch plans.

### Exercise 25. Old and New App Versions Concurrently Allocating IDs

**Answer:** Verify generator algorithms and sequence DDL compatibility across rolling deployments to prevent collisions.

### Exercise 26. Production Schema Owned by Flyway

**Answer:** Run migration scripts plus provider schema validation rather than ORM `create-drop`.

### Exercise 27. Testing Only Empty Databases

**Answer:** Misses legacy data incompatibilities; rehearse migrations on sanitized legacy fixtures.

### Exercise 28. Caching After Upgrade

**Answer:** Verify cache invalidation, tenant-scoped keys, stale reads, and vendor cache configurations.

### Exercise 29. Native SQL Returns Different Numeric Types

**Answer:** JDBC/provider scalar mappings can vary; use explicit result mappings/conversions verified on the target DB.

### Exercise 30. Code Rollback After Target Writes

**Answer:** Verify the older code version can safely read schemas and rows written by the newer version, rather than only rolling back binaries.

---

## 51. Provider / Spec Migration Checklist

1. Recorded exact API, JDK, provider, DB, and JDBC driver versions?
2. Verified the intended provider actually boots at runtime?
3. Established a baseline portable contract suite?
4. Separated standard spec features from provider extensions?
5. Audited `javax` ↔ `jakarta` dependency boundaries?
6. Updated annotation processors and static metamodels?
7. Executed smoke bootstrap tests with the right persistence unit?
8. Aligned `RESOURCE_LOCAL` / JTA / Spring transaction ownership?
9. Tested `persist`/`find`/`merge`/`remove`?
10. Verified commits with fresh-context readbacks?
11. Verified `flush` followed by `rollback`?
12. Tested managed dirty checking?
13. Verified `merge` returns a managed copy without attaching input?
14. Tested invalid detached/`remove` error paths?
15. Verified callbacks do not assume post-commit semantics?
16. Tested `@Version` stale updates across two contexts?
17. Tested pessimistic locks and timeouts if used?
18. Verified PK, `UNIQUE`, and FK constraints on a real DB?
19. Tested sequence, identity, and UUID generators?
20. Verified pooled generator optimizers match DB sequence increments?
21. Tested attribute converters, enums, temporal types, and numeric precision?
22. Tested embedded/composite keys and `@MapsId`?
23. Tested inheritance hierarchies and discriminators?
24. Tested owning sides, cascades, and `orphanRemoval`?
25. Tested lazy loading, `EntityGraph`, and fetch joins?
26. Executed JPQL and Criteria queries against realistic fixtures?
27. Verified named queries parse and execute cleanly?
28. Tested scalar nulls, `COUNT`, `SUM`, and `GROUP BY`?
29. Verified paginated stable `ORDER BY` and count parity?
30. Tested to-many `JOIN` cardinality?
31. Tested native SQL and stored procedures if used?
32. Tested bulk `UPDATE`/`DELETE` lifecycle interactions?
33. Verified tenant/ACL scoping and DTO projections?
34. Verified L1, L2, and query cache consistency?
35. Measured SQL counts, N+1, batching, and latency budgets?
36. Ran integration suites on a production-matching DB engine/version?
37. Tested real migration scripts rather than `create-drop` alone?
38. Included sanitized legacy data fixtures?
39. Tested Spring Data derived queries and `Optional`/`Page` returns?
40. Tested Spring exception translation and HTTP error mapping?
41. Accounted for `@DataJpaTest` default rollback behavior?
42. Structured CI matrices across API, provider, and DB axes?
43. Excluded unsupported combinations from false failure reports?
44. Verified rolling deployments with coexisting old/new app versions?
45. Included target writes in cutover and rollback rehearsals?
46. Enabled post-cutover correctness metrics and alerts?
47. Documented every provider-specific workaround?
48. Prepared plans for hard-to-reverse schema changes?
49. Ensured test suites remain order-independent?
50. Configured fail-fast checks whenever runtime provider mismatches occur?

---

## 52. Decision Diagram

~~~text
          Planning a JPA Provider / API Change
                            |
                            v
                 Inventory existing stack
                            |
                            v
               Verify target combination is
                  vendor-supported?
                     /          \
                   No           Yes
                    |            |
                    v            v
               Pick another  Compile & bootstrap
                 target         smoke tests
                                 |
                                 v
                      Portable contract suite
                         /            \
                       Fail           Pass
                        |               |
                        v               v
                 Classify failure   Extension/DB suites
                 - spec violation        |
                 - app assumption        v
                 - config/DDL      Performance budgets
                        |                |
                        v                v
                   Fix + rerun     Data migration rehearsal
                                         |
                                         v
                               Rollback plan verified?
                                    /       \
                                  No        Yes
                                   |         |
                                   v         v
                              Hold cutover  Staged rollout
                                               |
                                               v
                                    Monitor correctness + SLO
~~~

### 52.1. Never Force Green Tests into Production at Any Cost

If passing tests requires disabling assertions on transaction atomicity, uniqueness, or authorization, the underlying defect remains unsolved. Fix the implementation—or revise the test contract strictly with documented spec/business justification.

---

## 53. Summary

1. **JPA compatibility spans three layers**: source/binary, behavioral, and operational; passing compilation proves only the first.
2. **Confirming the exact runtime provider** is the mandatory first check in any provider matrix.
3. **`javax.persistence` → `jakarta.persistence` is an API/package boundary change**, demanding dependency, processor, and platform alignment.
4. **Do not call newer spec APIs on older targets**—such as `GenerationType.UUID` (3.1) and `getSingleResultOrNull()` (3.2).
5. **Test spec-guaranteed behaviors**, never forcing providers to emit identical SQL text, proxy classes, or statement orderings.
6. **Fresh `EntityManager`s/transactions post-commit** separate persistence-context state from committed database state.
7. **`persist`/`find`/`merge`/`remove`, cascades, `orphanRemoval`, converters, composite IDs, and inheritance** all need regression coverage aligned with active mappings.
8. **JPQL, Criteria, result cardinality, and pagination** must execute against real fixtures, not merely parse.
9. **Transactions, locks, and optimistic concurrency** require real-DB integration tests with separate contexts.
10. **Native SQL, hints, caches, and Hibernate/EclipseLink extensions** belong in explicitly scoped suites.
11. **Schema migrations and legacy data** matter far more than a new provider generating a clean empty schema.
12. **Spring `@DataJpaTest` rolls back implicitly**, so committed-outcome tests need explicit transaction boundaries.
13. **Performance compatibility** checks N+1, batching, p95/p99, and DB waits—not just CRUD correctness.
14. **CI matrices, migration rehearsals, and rollback plans** catch mismatches before cutover.
15. **Preserve security and business invariants** across providers, including tenant scoping, uniqueness, and transaction atomicity.

A successful JPA provider or spec upgrade leaves the application **reading accurately, writing accurately, rolling back safely, blocking lost updates, and leaking zero data**, even as generated SQL, proxies, query plans, and cache internals evolve. Codify those invariants as repeatable behavioral tests, record exact runtime environments on every run, and manage provider-specific differences as explicit dependencies rather than ignoring them until production fails.
