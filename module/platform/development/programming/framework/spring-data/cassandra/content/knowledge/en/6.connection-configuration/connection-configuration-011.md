# Multiple keyspaces, multiple sessions, and bean disambiguation in Spring Data Cassandra

## 1. When an application needs to access multiple keyspaces

Suppose a Spring Boot application serves two functional domains:

- **Catalog:** reads products from the `catalog_ks` keyspace.
- **Billing:** writes and queries invoices from the `billing_ks` keyspace.

Both domains store data in Apache Cassandra. Developers want to use **entity mapping**, `CassandraRepository`, `CassandraTemplate`, and standard CQL queries. If every repository automatically uses a single session with one default keyspace, queries may hit the **wrong table or keyspace**, or even fail at startup when tables cannot be found.

This lesson belongs to the **Connection Configuration** chapter of **Spring Data Cassandra**: you need an exact understanding of the relationships among **keyspace**, **`CqlSession`**, **`CassandraTemplate`**, **Spring beans**, and repository scan scopes, and then choose a strategy with sensible operational cost.

After this lesson, you should be able to:

1. Explain how one Cassandra cluster can host multiple keyspaces and how a single session can query tables across keyspaces using fully qualified CQL.
2. Know when to use **one session** versus when to create **multiple sessions** with independent configurations.
3. Explicitly identify session/template beans with `@Bean`, `@Qualifier`, and `@Primary` when appropriate.
4. Bind each repository group to the **right `CassandraTemplate`** and verify it with integration tests.
5. Recognize duplicate-bean errors, mis-scanned repositories, wrong keyspaces, wrong datacenters, and the limits of transactions, paging, and consistency when working across multiple keyspaces.

## 2. Four configuration layers that are easy to confuse

| Component | Responsibility | Do not misunderstand as |
| --- | --- | --- |
| **Cassandra keyspace** | Namespace for tables, data types, and replication settings; analogous to schema-level data organization but with Cassandra specifics | Not a separate server or a separate TCP connection |
| **`CqlSession` (Java driver)** | Connects to the cluster, manages metadata, connection pools, and execution profiles; may have a **default keyspace** | Every keyspace does not necessarily require its own session |
| **`CassandraTemplate` / `CassandraOperations`** | Spring Data API executing CQL and object mapping via a session/converter | Adding another template does not automatically fix keyspaces inside entities or repositories |
| **`CassandraRepository`** | Domain repository implemented through the `CassandraOperations` bean Spring attaches to that repository group | A repository interface by itself does not determine which connection is used |

A **Spring bean** is an object managed by Spring. When two beans of type `CqlSession` or `CassandraTemplate` exist, Spring does not inherently know which bean to inject wherever **a single** object of that type is requested.

~~~mermaid
flowchart TB
    A[CatalogRepository] -->|cassandraTemplateRef| B[catalogTemplate]
    C[BillingRepository] -->|cassandraTemplateRef| D[billingTemplate]
    B --> E[catalogSession]
    D --> F[billingSession]
    E -->|default keyspace: catalog_ks| G[(Cassandra cluster)]
    F -->|default keyspace: billing_ks| G
    G --> H[(catalog_ks)]
    G --> I[(billing_ks)]
~~~

The diagram illustrates the **two-session approach**. When both keyspaces reside on the same cluster, you can also use **one session** for CQL statements specifying `keyspace.table`. The final choice depends on access patterns and operational constraints.

## 3. How does a keyspace differ from a cluster?

Within a single Cassandra cluster, you can create multiple keyspaces:

~~~sql
-- Illustrative only on a test cluster with DC named dc1.
-- RF = 3 requires suitable topology/replicas.
CREATE KEYSPACE catalog_ks
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE KEYSPACE billing_ks
WITH replication = {
  'class': 'NetworkTopologyStrategy',
  'dc1': 3
};

CREATE TABLE catalog_ks.products_by_id (
    product_id uuid PRIMARY KEY,
    name text,
    price_cents bigint
);

CREATE TABLE billing_ks.invoices_by_id (
    invoice_id uuid PRIMARY KEY,
    amount_cents bigint,
    state text
);
~~~

**`dc1` is a hypothetical datacenter name** and must match the actual name reported by Cassandra. The RF = 3 example assumes a test cluster with enough nodes; on a single-node environment, create the keyspace with replication suited to your practice setup—never copy RF = 3 verbatim and assume it is production-ready.

Observations:

- Two keyspaces **can share the same cluster and the same physical nodes**.
- Each keyspace has its own **replication strategy/factor** and can have separate access permissions.
- A table is uniquely identified by **`keyspace.table`**; `catalog_ks.products_by_id` is distinct from `billing_ks.products_by_id`.
- Every table must still design its **partition key around query patterns**. Separating keyspaces does not make `ALLOW FILTERING` or full-table scans efficient.
- **Keyspaces vs. clusters:** if two datasets actually live on **two different clusters**, one session cannot automatically route across both clusters.

## 4. Choosing one session or multiple sessions?

| Scenario | Usually appropriate approach | Reason |
| --- | --- | --- |
| Same cluster, same connection/auth details, occasionally reading another keyspace via CQL | **One `CqlSession`**, CQL specifying `keyspace.table` | Fewer connection pools, lower resource usage, and simpler |
| Same cluster, multiple repository groups with different default keyspaces | **Explicitly named templates/sessions**, or one session with keyspace mapping configured and verified for your version | Reduces mapping and repository scope confusion |
| Two independent clusters | **Multiple `CqlSession` instances** | Each session discovers one cluster and has its own lifecycle/metadata |
| Different accounts/TLS/auth or isolated operational profiles | Usually **multiple sessions** | Never assume one session can safely switch connection identities per request |
| **One keyspace per tenant** with many frequently changing tenants | **Re-evaluate architecture before creating one session per tenant** | Too many sessions inflate connections, memory, and management overhead |

**Practical principle:** `CqlSession` is designed to be **reused and thread-safe**. One session typically manages multiple driver-controlled connections. Never create a new session per repository call, HTTP request, or CQL statement.

### 4.1. One session can access multiple keyspaces

Suppose a session is connected to the cluster and has read permissions on both keyspaces:

~~~java
try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("dc1")
        .withKeyspace(CqlIdentifier.fromCql("catalog_ks"))
        .build()) {

    // Even though the default keyspace is catalog_ks,
    // you can still read a table in billing_ks when CQL specifies the full name.
    PreparedStatement ps = session.prepare(
        "SELECT amount_cents, state " +
        "FROM billing_ks.invoices_by_id WHERE invoice_id = ?");
    Row row = session.execute(ps.bind(invoiceId)).one();
}
~~~

This example uses **Java driver 4.x**, requiring imports for `CqlSession`, `CqlIdentifier`, `PreparedStatement`, `Row`, and `InetSocketAddress`, along with an `invoiceId` variable. `try-with-resources` is for the **standalone driver** example; when Spring manages the session as a bean, let Spring handle closing it.

Setting the default keyspace to `catalog_ks` only governs how **unqualified table names** are resolved in matching CQL/mappings. It **does not lock** the session to one namespace if the account has permissions and CQL uses fully qualified names. Avoid switching the default keyspace between requests by sending `USE other_keyspace`: shared sessions and connection pools make mutable keyspace state unpredictable. Always qualify `keyspace.table` or design separate access configurations.

### 4.2. When should you not force one session across all repositories?

Repositories operate from entity mapping metadata and their assigned `CassandraOperations`. If two entity groups declare `@Table` names **without a keyspace prefix**, both groups may resolve to the same default keyspace when backed by the same template/session. That is a common bug when copying repositories between modules.

Some versions of Spring Data Cassandra support specifying keyspaces via mapping metadata or custom configuration; if you rely on such features, **verify them on your exact library version** with integration tests. The next section demonstrates **two sessions, two templates, and two repository scopes** to illustrate explicit boundaries.

## 5. Spring Boot default: one session and one template

For a single keyspace, Spring Boot generations using `spring.cassandra.*` can configure:

~~~yaml
spring:
  cassandra:
    contact-points:
      - 127.0.0.1
    port: 9042
    local-datacenter: dc1
    keyspace-name: catalog_ks
~~~

Spring Boot auto-configures Cassandra access infrastructure and repositories when matching dependencies exist and auto-configuration conditions are satisfied. In this straightforward setup, application code simply injects `CassandraOperations` or declares repositories.

**When moving to multiple self-managed sessions**, check whether auto-configuration is still creating a default session/template/repository infrastructure. Avoid leaving default repository scanning active alongside two overlapping `@EnableCassandraRepositories` groups. Options to toggle auto-configuration, property prefixes, and converter construction differ across Spring Boot/Spring Data lines; keep one clear strategy for your running version.

> Version note: Spring Boot 3.x typically uses `spring.cassandra.*`; many Spring Boot 2.x apps use `spring.data.cassandra.*`. The Java examples below illustrate Spring Data Cassandra with Java driver 4.x and should be verified against your project's exact version before copying verbatim.

## 6. Creating two sessions and two CassandraTemplate beans by name

Within the same `dc1` test cluster, we explicitly declare these beans:

| Bean name | Type | Default keyspace | Used for |
| --- | --- | --- | --- |
| `catalogSession` | `CqlSession` | `catalog_ks` | Catalog |
| `catalogTemplate` | `CassandraTemplate` | Follows `catalogSession` | Catalog access/mapping |
| `billingSession` | `CqlSession` | `billing_ks` | Billing |
| `billingTemplate` | `CassandraTemplate` | Follows `billingSession` | Billing access/mapping |

Illustrative example in a Java configuration class:

~~~java
import com.datastax.oss.driver.api.core.CqlIdentifier;
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.core.CassandraTemplate;

@Configuration(proxyBeanMethods = false)
public class MultiKeyspaceCassandraConfig {

    // Shared contact point/DC since the example has two keyspaces on one cluster.
    // Real applications should read host, port, DC, and keyspace from deployment configuration.
    private CqlSession openSession(String keyspace) {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
            .withLocalDatacenter("dc1")
            .withKeyspace(CqlIdentifier.fromCql(keyspace))
            .build();
    }

    @Bean(name = "catalogSession", destroyMethod = "close")
    public CqlSession catalogSession() {
        return openSession("catalog_ks");
    }

    @Bean(name = "billingSession", destroyMethod = "close")
    public CqlSession billingSession() {
        return openSession("billing_ks");
    }

    @Bean(name = "catalogTemplate")
    public CassandraTemplate catalogTemplate(
            @Qualifier("catalogSession") CqlSession session) {
        return new CassandraTemplate(session);
    }

    @Bean(name = "billingTemplate")
    public CassandraTemplate billingTemplate(
            @Qualifier("billingSession") CqlSession session) {
        return new CassandraTemplate(session);
    }
}
~~~

**Significance:**

1. `@Bean(name = "...")` gives each object a stable name in the Spring context.
2. `@Qualifier("catalogSession")` binds the Catalog template to the Catalog session, preventing accidental selection of another session of the same type.
3. `destroyMethod = "close"` ensures Spring closes the sessions when the context shuts down.
4. The two sessions maintain **separate connection pools and metadata**, even though they connect to the same cluster; this is a real resource cost to weigh.
5. The example uses `CassandraTemplate(CqlSession)` for basic mapping. If you have **custom conversions, entity callbacks, converters, custom mapping contexts, or complex schema configuration**, wire the full mapping infrastructure to each template and verify compatibility with your version.

Keyspaces must **exist before initializing sessions** with `withKeyspace(...)`, and the Cassandra account must have corresponding permissions. The snippet above only demonstrates bean boundaries. In real environments, never hardcode endpoints or passwords; use properties/secret managers and configure appropriate TLS, authentication, timeouts, and local DC.

### 6.1. Why not put @Primary on both?

When two `CqlSession` beans exist, an injection point like:

~~~java
// Without specifying which bean:
public SomeService(CqlSession session) {
    // ...
}
~~~

can fail with `NoUniqueBeanDefinitionException` because Spring cannot determine a unique candidate. Ways to resolve this:

- **`@Qualifier("billingSession")`:** clearest and safest whenever code knows exactly which keyspace/domain it targets.
- **`@Primary` on a single bean:** only makes sense when there is one widely agreed default connection. Injections by type pick the primary bean; other call sites should still use `@Qualifier`.
- **Injecting `Map<String, CqlSession>`:** only suitable for orchestrators genuinely managing multiple connections; validate lookup keys before use.

Never put `@Primary` on two sessions of the same type, never rely on bean registration order, and never rename beans randomly to "fix" injection errors.

## 7. Binding each repository to the right template

Suppose repositories are organized into **two separate packages**:

~~~text
com.example.catalog.repository
  ProductRepository

com.example.billing.repository
  InvoiceRepository
~~~

Declare repository scanning configuration for each group. The two configuration classes below live in **two separate Java files**, each managing its own repository package:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.cassandra.repository.config.EnableCassandraRepositories;

@Configuration(proxyBeanMethods = false)
@EnableCassandraRepositories(
    basePackages = "com.example.catalog.repository",
    cassandraTemplateRef = "catalogTemplate"
)
public class CatalogRepositoryConfig {
}

@Configuration(proxyBeanMethods = false)
@EnableCassandraRepositories(
    basePackages = "com.example.billing.repository",
    cassandraTemplateRef = "billingTemplate"
)
public class BillingRepositoryConfig {
}
~~~

`cassandraTemplateRef` references **the template's bean name**, not the keyspace name or session name. If you accidentally write `cassandraTemplateRef = "billingSession"`, Spring will not receive the data-operations bean required by the repository.

The repository interfaces themselves can look very similar:

~~~java
// Located in package com.example.catalog.repository
public interface ProductRepository
        extends CassandraRepository<Product, UUID> {
}

// Located in package com.example.billing.repository
public interface InvoiceRepository
        extends CassandraRepository<Invoice, UUID> {
}
~~~

This is a condensed example: import `CassandraRepository` and `UUID`, and define `Product`/`Invoice` entities mapped to their respective tables. Basic entity example:

~~~java
@Table("products_by_id")
public class Product {
    @PrimaryKey("product_id")
    private UUID productId;

    @Column("name")
    private String name;

    @Column("price_cents")
    private Long priceCents;

    // Constructors, getters/setters, equals/hashCode as appropriate.
}
~~~

Here the table is named `products_by_id` **without a keyspace** on the entity. The Catalog repository group uses `catalogTemplate` and the session whose default keyspace is `catalog_ks`; likewise Billing uses `billing_ks`. If an entity specifies a keyspace explicitly or uses `@Query` with `keyspace.table`, verify it aligns with the repository configuration.

**Rule to prevent overlapping scans:** keep the two groups' packages disjoint, and ensure Spring Boot's auto-discovery does not re-register the same interfaces alongside manual scan configurations. In multi-module projects, use clean package layouts or `basePackageClasses` with marker classes so package moves do not silently cross boundaries.

## 8. Disambiguating beans when using CassandraTemplate in services

If a service executes queries through a template, inject via `CassandraOperations` with an explicit bean name:

~~~java
import java.util.UUID;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.cassandra.core.CassandraOperations;
import org.springframework.stereotype.Service;

@Service
public class CatalogReadService {
    private final CassandraOperations catalogOps;

    public CatalogReadService(
            @Qualifier("catalogTemplate") CassandraOperations catalogOps) {
        this.catalogOps = catalogOps;
    }

    public Product findProduct(UUID productId) {
        return catalogOps.selectOneById(productId, Product.class);
    }
}
~~~

`selectOneById(...)` demonstrates ID-based entity lookup; method signatures and mapping must fit your Spring Data Cassandra version. When both Catalog and Billing template beans exist, Spring selects the bean based on **`@Qualifier`** in the constructor, not because the parameter is named `catalogOps`.

If a service genuinely needs both:

~~~java
@Service
public class ConsolidatedService {
    private final CassandraOperations catalog;
    private final CassandraOperations billing;

    public ConsolidatedService(
            @Qualifier("catalogTemplate") CassandraOperations catalog,
            @Qualifier("billingTemplate") CassandraOperations billing) {
        this.catalog = catalog;
        this.billing = billing;
    }

    // Combine results via business logic in Java; Cassandra does not JOIN across keyspaces.
}
~~~

**Design note:** if a business workflow reads Catalog and then writes Billing, those are **two operations that can fail independently**. Injecting both templates does not create a distributed transaction. Implement retries, idempotency, intermediate states, and reconciliation according to business requirements.

## 9. Common mistakes with multiple keyspaces

### 9.1. Using one session and assuming repositories pick keyspaces automatically

If `ProductRepository` and `InvoiceRepository` bind to the same default template while entities only declare `@Table("...")`, one or both may query the **wrong keyspace**. Naming packages properly is not enough; bind repositories to the right template and verify actual queries.

### 9.2. Creating a new session on every request

Sessions are not single-use connections. The driver manages pools, topology discovery, and metadata caches. Continuously opening and closing sessions inflates connection setup, authentication, statement preparation, and infrastructure pressure. Reuse Spring-managed session beans.

### 9.3. Assuming two keyspaces support transactions or JOINs like an RDBMS

CQL does not support arbitrary SQL JOINs between tables, even within the same keyspace; applications typically use **query-driven table design** or combine data in the service layer. **Logged batches** are not ACID transactions with isolation across multiple partitions or keyspaces. **LWTs** have specific scope and cost and do not turn two repositories into a global transaction. If business synchronization between Catalog and Billing is needed, define eventual consistency models, workflows/sagas, or consider another database if strict atomicity is mandatory.

### 9.4. Thinking the session determines replication or consistency

Replication strategy and factor are configured on **the keyspace in Cassandra**. Consistency level is configured per statement, execution profile, or driver policy. Which default keyspace a session selects **does not alter RF** or make queries strongly consistent. When using multiple keyspaces, verify consistency and timeouts against each dataset's requirements.

### 9.5. Ignoring per-keyspace paging and schema differences

Two repositories may return similar result types while backing **different schemas**, mappings, and TTLs. When reading multiple pages, paging state belongs to a specific query and condition; never pass a Catalog page token to a Billing query. Aggregating two sources requires explicit ordering, deduplication, and partial-failure rules in the application layer.

### 9.6. Overlooking the resource cost of multiple sessions

Two sessions targeting the same cluster create **two sets of connection pools and background resources**. For a few fixed keyspaces, that cost may be acceptable for clear bean separation; for hundreds or thousands of tenants, "one session per tenant" quickly inflates resource consumption and complexity. Evaluate genuine isolation requirements, session counts, and connection/observability policies.

## 10. Testing the right beans, keyspaces, and permissions

Multi-keyspace bugs rarely surface in unit tests mocking a single repository. Run **integration tests** against a test Cassandra instance with the exact configured keyspaces and tables.

### 10.1. Test plan

| Check | Action | Passing signal |
| --- | --- | --- |
| Bean wiring | Boot Spring context with two sessions and two templates | No `NoUniqueBeanDefinitionException`; beans have expected names |
| Default keyspace | Read `session.getKeyspace()` on each bean | Catalog = `catalog_ks`, Billing = `billing_ks` |
| Catalog repository | Write/read `Product` by primary key | Row exists in `catalog_ks.products_by_id` |
| Billing repository | Write/read `Invoice` by primary key | Row exists in `billing_ks.invoices_by_id` |
| Access isolation | Verify target tables with fully qualified CQL | No data written into the wrong namespace |
| Permissions | Use corresponding roles on test cluster | Operations succeed only within granted permissions |
| Partial failure | Simulate failures in a Billing operation group | Catalog continues per policy; Billing logs and retries appropriately |
| Resource cleanup | Shut down Spring context | Sessions are closed by Spring with no session leaks |

Example checking session identity in an integration test:

~~~java
@SpringBootTest
class MultiKeyspaceWiringTest {
    @Autowired
    @Qualifier("catalogSession")
    CqlSession catalogSession;

    @Autowired
    @Qualifier("billingSession")
    CqlSession billingSession;

    @Test
    void sessionsUseExpectedKeyspaces() {
        assertEquals(
            CqlIdentifier.fromCql("catalog_ks"),
            catalogSession.getKeyspace().orElseThrow());
        assertEquals(
            CqlIdentifier.fromCql("billing_ks"),
            billingSession.getKeyspace().orElseThrow());
    }
}
~~~

This test needs imports for JUnit 5, Spring Test, the driver, and static `assertEquals`. Note that it only proves **each session's default keyspace**—not yet that repositories are bound to the right templates. Add read/write tests verified via **keyspace-qualified CQL** to catch mapping or repository-scanning errors.

### 10.2. Quick symptom diagnostics

| Symptom | Possibilities to check |
| --- | --- |
| `NoUniqueBeanDefinitionException` for `CqlSession` or `CassandraOperations` | Multiple beans of the same type; missing `@Qualifier` or a sensible single `@Primary` |
| Repository bean not created | Package not scanned, repository config inactive, or overlapping scan/auto-config conditions |
| Repository hits the wrong table | Wrong `cassandraTemplateRef`, wrong entity mapping, wrong default keyspace |
| `unconfigured keyspace` or `unconfigured table` | Keyspace/table not created yet, typo in name, or CQL uses an unexpected default keyspace |
| Initial connection succeeds, subsequent queries time out | Nodes discovered by driver are unreachable, wrong local DC, network or cluster issue |
| One keyspace reads fine, another gets `Unauthorized` | Different roles/privileges or session connected with insufficient account permissions |
| Creating many sessions makes app slow/resource-starved | Too many connection pools, driver metadata, and background threads; revisit reuse model |

## 11. Step-by-step practice

**Context:** a test Cassandra cluster has two keyspaces `catalog_ks` and `billing_ks`, with tables `products_by_id` and `invoices_by_id` as in section 3.

1. **Verify infrastructure:** run a CQL query on `system.local` to get the datacenter name; check keyspaces and permissions. Choose an RF matching the test environment's node count.
2. **Test a single session:** build a `CqlSession` with Catalog as default keyspace; run `SELECT ... FROM billing_ks.invoices_by_id WHERE invoice_id = ?` using a bound parameter. Explain why the session can still read Billing when permissions allow.
3. **Define beans:** create `catalogSession`, `billingSession`, and both templates. Start the Spring context, inject with `@Qualifier`, and verify `getKeyspace()`.
4. **Scope repositories:** place repositories into two separate packages and configure `@EnableCassandraRepositories` with matching `cassandraTemplateRef`. Verify no auto-scan overlaps.
5. **Test writes/reads:** save one Product and one Invoice, and verify directly via CQL using fully qualified `keyspace.table` names; never infer the target table solely from the repository name.
6. **Test an intentional misconfiguration:** temporarily point Catalog's `cassandraTemplateRef` to `billingTemplate`. Observe the error or wrong behavior, then restore the correct config. Never do this against real data.
7. **Test ambiguous injection:** inject `CqlSession` without a qualifier. Explain why Spring reports multiple candidates; fix it with `@Qualifier` rather than adding `@Primary` arbitrarily.
8. **Evaluate cost:** record open session counts, associated connections, and why the project separates sessions. If only occasional cross-keyspace reads occur on the same cluster, compare against a single session with fully qualified CQL.

**Completion criteria:** the learner can trace the entire path:

~~~text
Repository/Service
    -> CassandraTemplate selected by bean name / @Qualifier
    -> template's CqlSession
    -> default keyspace or keyspace.table in CQL
    -> Cassandra coordinator and replicas
~~~

## 12. Self-check questions

1. How many keyspaces can a Cassandra cluster hold, and are you required to open one session per keyspace?
2. At what identification level does `catalog_ks.products_by_id` differ from `billing_ks.products_by_id`?
3. If a session has default keyspace `catalog_ks`, what CQL lets it read a table in `billing_ks`?
4. Why should you not run `USE billing_ks` between requests on a shared session?
5. What are the differences among `CqlSession`, `CassandraTemplate`, `CassandraOperations`, and `CassandraRepository`?
6. Which problems do `@Bean(name = "billingTemplate")` and `@Qualifier("billingTemplate")` solve?
7. Which bean's name must `cassandraTemplateRef` on `@EnableCassandraRepositories` point to?
8. When two `CqlSession` beans of the same type exist, what does `@Primary` mean? When should `@Qualifier` be preferred?
9. Why is a passing `session.getKeyspace()` test insufficient to prove `BillingRepository` reads the right keyspace?
10. Why do multiple sessions raise resource cost even when all point to the same cluster?
11. If a business operation spans two keyspaces, does Spring automatically provide an ACID transaction across both keyspaces?
12. Which limitations of paging, consistency, and partition key design still apply when using multiple keyspaces?

**Lesson takeaway:** **keyspaces** organize data, **sessions** manage cluster connectivity, **templates** are Spring Data's access gateways, and **repositories** bind to templates via configuration. Establishing clear bean boundaries and testing access paths with fully qualified CQL is essential to prevent keyspace mix-ups; choosing one or multiple sessions should reflect real isolation needs and connection overhead.
