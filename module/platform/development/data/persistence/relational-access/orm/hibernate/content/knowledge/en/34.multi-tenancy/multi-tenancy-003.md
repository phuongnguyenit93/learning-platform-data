# `CurrentTenantIdentifierResolver` and Its Scope of Use

In SaaS applications using Hibernate/JPA, a single codebase can serve many different organizations. Each organization (*tenant*) needs its own data partition and must never accidentally access another organization's data. Hibernate must know the **tenant identifier** whenever a `Session` is initialized.

A tenant can be selected explicitly:

    try (Session session = sessionFactory.withOptions()
            .tenantIdentifier("tenant-a")
            .openSession()) {
        // Session operating on tenant-a.
    }

However, with Spring Data JPA, JTA, or `SessionFactory.getCurrentSession()`, the application does not directly open every Session. To let Hibernate retrieve the tenant ID from the application context, we use:

    org.hibernate.context.spi.CurrentTenantIdentifierResolver<T>

Example:

    public final class RequestTenantResolver
            implements CurrentTenantIdentifierResolver<String> {

        @Override
        public String resolveCurrentTenantIdentifier() {
            return TenantContext.requireTenantId();
        }

        @Override
        public boolean validateExistingCurrentSessions() {
            return true;
        }
    }

**Core idea:** The resolver supplies **the Session's tenant identity**. It does not authenticate users, select databases/schemas, automatically apply tenant conditions to all native SQL, or replace security mechanisms.

This lesson belongs to the **Multi-Tenancy** chapter in the *Data Persistence Relational Access ORM Hibernate* module. It uses Hibernate ORM 6.6/7.2, Jakarta Persistence, and Spring Boot to clarify the contract, scope of use, integration approaches, transaction/context control, and subtle multi-tenancy bugs.

## 1. Tenant ID and User Identity Are Two Different Concepts

Suppose Alice has permissions in two organizations:

    Alice:
      tenant-a -> ADMIN
      tenant-b -> VIEWER

One request from Alice may select `tenant-a` to modify data. Another request selects `tenant-b` only to read. Here, the tenant ID is not the user ID, display name, hostname, or database URL.

| Concept | Role |
| --- | --- |
| Authentication | Verifies user or service identity |
| Authorization | Determines which actions an identity may perform in which tenant |
| Tenant identifier | Identifies the data partition used by a Session |
| Tenant context | Where the application holds the approved tenant ID |
| `CurrentTenantIdentifierResolver` | Translates tenant context into a tenant ID for Hibernate |
| Connection/schema routing | Locates the corresponding database resource |
| Tenant discriminator | Marks which tenant owns a data row |

A client knowing the string `tenant-b` does not imply permission to access `tenant-b`. Authorization must happen before allowing the resolver to supply that string to Hibernate.

## 2. Three Multi-Tenancy Models

**Database-per-tenant**:

    Application
       |-- tenant-a --> Database A
       |-- tenant-b --> Database B

Each tenant has its own database. Hibernate needs a JDBC connection to the right database.

**Schema-per-tenant**:

    One database
       |-- schema tenant_a: products, orders
       |-- schema tenant_b: products, orders

Tenants share a database but have different schemas; the right schema must be selected on the connection.

**Shared-schema/discriminator**:

    products
    +----+-----------+-------------------+
    | id | tenant_id | name              |
    +----+-----------+-------------------+
    |  1 | tenant-a  | Product for A     |
    |  2 | tenant-b  | Product for B     |
    +----+-----------+-------------------+

Tenants share tables, with each row carrying a tenant discriminator. Hibernate provides `@TenantId` for this mapping style.

The resolver can be used in all three models, but it only provides the **tenant identifier**; other components enforce isolation.

## 3. Responsibility Model

    Authenticated request
            |
            v
    Tenant authorization
            |
            v
    Trusted TenantContext
            |
            v
    CurrentTenantIdentifierResolver
            |
            v
    Hibernate Session with tenant ID
            |
            +--> Database-per-tenant: MultiTenantConnectionProvider
            |
            +--> Schema-per-tenant: schema routing / TenantSchemaMapper
            |
            +--> Shared-schema: @TenantId discriminator
            |
            v
    Tenant SQL and persistence context

The resolver does not automatically determine JDBC URLs, database schemas, access permissions, PK/FK constraints, or native SQL `WHERE` clauses. Writing only a resolver without configuring the appropriate strategy leaves the application **without safe multi-tenancy**.

## 4. Official Contract in Hibernate 6.6/7.2

The generic interface has three key methods:

    public interface CurrentTenantIdentifierResolver<T> {

        T resolveCurrentTenantIdentifier();

        boolean validateExistingCurrentSessions();

        default boolean isRoot(T tenantId) {
            return false;
        }
    }

This is a simplified version to illustrate the contract.

| Method | Meaning |
| --- | --- |
| `resolveCurrentTenantIdentifier()` | Returns the tenant ID in the current context |
| `validateExistingCurrentSessions()` | Whether to verify an existing current Session matches the tenant ID |
| `isRoot(T tenantId)` | Whether to treat this tenant ID as a root tenant per supported features |

Hibernate 6.6/7.2 uses `CurrentTenantIdentifierResolver<T>`. Older Hibernate 5.x/6.1 docs may show a non-generic interface returning `String`. Always cross-check the Javadocs for your exact version.

In our examples, `T` is `String`. This type must remain consistent across mappings and related SPIs.

## 5. When Does Hibernate Call the Resolver?

According to the Hibernate User Guide, two prominent situations stand out:

1. The application uses `CurrentSessionContext` with `SessionFactory.getCurrentSession()`. If a new Session must be created in scope, Hibernate asks the resolver for the tenant ID.
2. The application does not want to pass the tenant ID when creating every Session. The resolver acts as the context-based default tenant source.

    getCurrentSession()
           |
           v
    Is there a current Session in scope?
       |                |
      Yes               No
       |                |
       v                v
    Reuse /          Resolver returns tenant
    validate               |
       |                   v
       |              Open tenant Session
       +-------------------+
                           |
                           v
                       ORM operations

**The resolver is not re-invoked on every query.** Tenant identity is normally bound at Session creation, not as a parameter arbitrarily changing per `SELECT`.

## 6. A Tenant Is Bound to a Session, Not a Single Query

A `Session` owns a tenant ID, persistence context, managed entities, and transaction state.

    Session A:
      tenant-a
      Product id=42 of tenant-a
      Order id=7 of tenant-a

    Session B:
      tenant-b
      Product id=42 of tenant-b
      Order id=7 of tenant-b

Wrong:

    // Session already opened for tenant-a.
    TenantContext.use("tenant-b");

    // Session does not switch tenants!
    session.find(Product.class, 42L);

Changing `ThreadLocal` does not move the Session to `tenant-b`. The L1 cache may still hold `Product` 42 from `tenant-a`.

**To switch tenants, end the unit of work and open a new Session/EntityManager.**

## 7. Thread-Scoped `TenantContext`

For synchronous Servlet applications, `ThreadLocal` can hold the request's tenant ID:

    package com.example.multitenancy;

    public final class TenantContext {

        private static final ThreadLocal<String> CURRENT =
            new ThreadLocal<>();

        private TenantContext() {
        }

        public static String requireTenantId() {
            String id = CURRENT.get();

            if (id == null || id.isBlank()) {
                throw new IllegalStateException(
                    "No valid tenant present"
                );
            }

            return id;
        }

        public static Scope use(String tenantId) {
            if (tenantId == null || tenantId.isBlank()) {
                throw new IllegalArgumentException(
                    "Tenant ID must not be blank"
                );
            }

            String previous = CURRENT.get();
            CURRENT.set(tenantId);

            return () -> {
                if (previous == null) {
                    CURRENT.remove();
                } else {
                    CURRENT.set(previous);
                }
            };
        }

        @FunctionalInterface
        public interface Scope extends AutoCloseable {
            @Override
            void close();
        }
    }

Usage:

    String approvedTenant =
        tenantAuthorization.requireMembership(
            authenticatedPrincipal,
            requestedTenantId
        );

    try (TenantContext.Scope scope =
             TenantContext.use(approvedTenant)) {

        documentService.listDocuments();
    }

`tenantAuthorization` and `documentService` are application components. Set the tenant context **after authentication/authorization** and before the Hibernate Session is created.

### Why Is Cleanup Needed?

Web servers reuse threads. If request A sets `tenant-a` without removing the `ThreadLocal`, request B on the same thread could see `tenant-a` even without authorization.

`try-with-resources` invokes `Scope.close()` even when an exception occurs, and restores the prior value.

Nested scopes do not mean switching tenants inside an already open Session is allowed. Sessions/transactions must still maintain separate boundaries.

## 8. Writing a Fail-Closed Resolver

    package com.example.multitenancy;

    import org.hibernate.context.spi.CurrentTenantIdentifierResolver;

    public final class RequestTenantResolver
            implements CurrentTenantIdentifierResolver<String> {

        @Override
        public String resolveCurrentTenantIdentifier() {
            return TenantContext.requireTenantId();
        }

        @Override
        public boolean validateExistingCurrentSessions() {
            return true;
        }
    }

The resolver only reads context; it needs no knowledge of HTTP requests or JDBC Connections.

**Fail closed** means throwing an exception when the tenant is missing. Do not write:

    @Override
    public String resolveCurrentTenantIdentifier() {
        String id = TenantContext.getOrNull();
        return id == null ? "public" : id;
    }

A request missing context due to a pipeline bug would silently route to tenant `public`. If `public` holds real data, that causes incorrect behavior or data leaks.

Strictly avoid falling back to `system-root`.

## 9. What Is `validateExistingCurrentSessions()` Used For?

Hibernate documents this method for situations where `CurrentSessionContext.currentSession()` detects a current Session **already exists in scope**.

    Existing current Session:
      tenant-a

    Resolver at check time:
      tenant-b

If:

    @Override
    public boolean validateExistingCurrentSessions() {
        return true;
    }

Hibernate can compare the existing Session's tenant with the resolver's result. When they differ, Hibernate can throw:

    org.hibernate.context.TenantIdentifierMismatchException

### What Does It Not Do?

- Does not authenticate user membership.
- Does not check every `SessionFactory.openSession()`.
- Does not check individual SQL `SELECT` statements.
- Does not change the Session's tenant.
- Does not clear managed entities.
- Does not fix a misrouted connection pool.
- Does not automatically add tenant predicates to native SQL.

Therefore, `validateExistingCurrentSessions=true` is a **current-session reuse** bug detector, not an authorization system.

Do not return `false` merely to silence a real mismatch; fix the Session/context lifecycle instead.

## 10. Differences Between `getCurrentSession` and `openSession`

    Session current =
        sessionFactory.getCurrentSession();

    Session fresh =
        sessionFactory.openSession();

`getCurrentSession()` depends on `CurrentSessionContext`: thread-bound, JTA, or managed context depending on configuration. It may retrieve an already bound Session, or create a new Session if the contract permits.

`openSession()` opens a new Session. If no explicit tenant ID is passed, Hibernate can use the default resolver.

| API | Characteristics |
| --- | --- |
| `getCurrentSession()` | Uses the current-session context |
| `openSession()` | Opens a new Session |
| `withOptions().tenantIdentifier(id).openSession()` | Opens a Session with an explicit tenant |
| `EntityManagerFactory.createEntityManager(Map)` | Can pass the Hibernate tenant hint |
| Spring `@PersistenceContext` | `EntityManager` is typically managed by Spring |

If the app has not configured a current-session context, `getCurrentSession()` may error. In Spring, there is no need to manually bind `ThreadLocalSessionContext` when the framework manages transactions.

## 11. Explicit Tenant in a Hibernate Session

An explicit approach independent of the resolver:

    try (Session session = sessionFactory.withOptions()
            .tenantIdentifier("tenant-a")
            .openSession()) {

        Transaction tx = session.beginTransaction();

        try {
            processTenantData(session);
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }

Suitable for:

- Scheduled/batch jobs.
- Integration tests.
- Authorized administrative workflows.
- Native Hibernate applications managing Sessions directly.
- Jobs processing one tenant at a time.

When the tenant ID is supplied explicitly, the resolver does not need to select a tenant for that Session builder call.

## 12. Explicit Tenant in a JPA `EntityManager`

Hibernate provides:

    org.hibernate.jpa.HibernateHints.HINT_TENANT_ID

Example:

    import java.util.Map;
    import jakarta.persistence.EntityManager;
    import org.hibernate.jpa.HibernateHints;

    EntityManager em =
        entityManagerFactory.createEntityManager(
            Map.of(
                HibernateHints.HINT_TENANT_ID,
                "tenant-b"
            )
        );

    try {
        List<Product> products = em.createQuery(
            "from Product p", Product.class
        ).getResultList();
    } finally {
        em.close();
    }

This is a Hibernate-specific hint **at EntityManager creation time**, not a query hint to switch the tenant of an existing `EntityManager`.

With a Spring-managed `EntityManager`, it is usually better to let the framework create the tenant-scoped Session via the resolver.

## 13. Configuring the Hibernate Resolver

Primary property:

    hibernate.tenant_identifier_resolver

Constant:

    MultiTenancySettings.MULTI_TENANT_IDENTIFIER_RESOLVER

Programmatic example:

    Map<String, Object> settings = new HashMap<>();

    settings.put(
        MultiTenancySettings.MULTI_TENANT_IDENTIFIER_RESOLVER,
        new RequestTenantResolver()
    );

Hibernate `MultiTenancySettings` allows using a resolver instance, implementation `Class`, or class name depending on version support.

If the resolver requires dependency injection, passing an **instance** is usually easier to control than a string class name.

## 14. `SessionFactoryBuilder` Integration

Native Hibernate boot offers:

    SessionFactoryBuilder.applyCurrentTenantIdentifierResolver(
        CurrentTenantIdentifierResolver<?> resolver
    )

Example:

    Metadata metadata = metadataSources.buildMetadata();

    SessionFactory factory = metadata
        .getSessionFactoryBuilder()
        .applyCurrentTenantIdentifierResolver(
            new RequestTenantResolver()
        )
        .build();

`metadataSources` assumes entity mappings, JDBC services, and tenancy strategy are already configured. The snippet only shows how to register the resolver.

The resolver is registered at **factory bootstrap**, not swapped dynamically between requests.

## 15. Spring Boot `HibernatePropertiesCustomizer`

With Spring Boot 3.x:

    package com.example.multitenancy.config;

    import org.hibernate.cfg.MultiTenancySettings;
    import org.hibernate.context.spi.CurrentTenantIdentifierResolver;
    import org.springframework.boot.autoconfigure.orm.jpa.HibernatePropertiesCustomizer;
    import org.springframework.context.annotation.Bean;
    import org.springframework.context.annotation.Configuration;

    @Configuration(proxyBeanMethods = false)
    public class TenantHibernateConfiguration {

        @Bean
        CurrentTenantIdentifierResolver<String> tenantResolver() {
            return new RequestTenantResolver();
        }

        @Bean
        HibernatePropertiesCustomizer tenantCustomizer(
                CurrentTenantIdentifierResolver<String> resolver) {

            return properties -> properties.put(
                MultiTenancySettings.MULTI_TENANT_IDENTIFIER_RESOLVER,
                resolver
            );
        }
    }

In Spring Boot 4.x, `HibernatePropertiesCustomizer` moved to package:

    org.springframework.boot.hibernate.autoconfigure.HibernatePropertiesCustomizer

Use the right Spring Boot/Hibernate versions. With multiple custom `EntityManagerFactory` beans, ensure the resolver is supplied to the **correct factory**.

An FQCN configuration:

    spring.jpa.properties.hibernate.tenant_identifier_resolver=com.example.multitenancy.RequestTenantResolver

works only when Hibernate/the provider can instantiate from the class name in that version. It does not guarantee constructor dependencies are injected by Spring.

## 16. Ordering of Tenant Context and Transactions

A safe flow:

    HTTP request
      -> Authenticate principal
      -> Authorize requested tenant
      -> TenantContext.use(approvedTenant)
      -> Call @Transactional service
      -> Session/EntityManager created
      -> Repository queries
      -> Commit/rollback and close
      -> Cleanup TenantContext

Example:

    public List<DocumentDto> handleRequest(
            Principal principal,
            String requestedTenant) {

        String authorized =
            tenantAccess.requireAuthorizedTenant(
                principal, requestedTenant
            );

        try (TenantContext.Scope scope =
                 TenantContext.use(authorized)) {

            return transactionalDocumentService.findDocuments();
        }
    }

`transactionalDocumentService` should be a separate bean whose `@Transactional` method is invoked properly through its Spring proxy.

Never set the tenant after the first repository call. The Session may already be opened and bound to a different tenant.

## 17. Servlet Request Filter

A synchronous web application can install `TenantContext` in a filter running **after authentication and before persistence access**.

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain)
            throws ServletException, IOException {

        Principal principal =
            authentication.currentPrincipal();

        String requested =
            tenantSelection.fromRequest(request);

        String authorized =
            tenantAuthorization.requireTenant(
                principal, requested
            );

        try (TenantContext.Scope scope =
                 TenantContext.use(authorized)) {

            chain.doFilter(request, response);
        }
    }

These dependencies are illustrative, not Hibernate APIs.

Check filter chain ordering, request exception paths, async servlet dispatches, and Open Session in View. **Never read a client-sent header and trust it immediately.**

## 18. `ThreadLocal` Does Not Automatically Propagate Across Async Threads

Example:

    try (TenantContext.Scope scope =
             TenantContext.use("tenant-a")) {

        CompletableFuture.runAsync(() -> {
            repository.findAll();
        });
    }

The worker thread is not guaranteed to hold the right `TenantContext`; `ThreadLocal` does not automatically propagate across all executors.

| Execution model | Approach |
| --- | --- |
| Synchronous Servlet | Scoped `ThreadLocal` and cleanup |
| `@Async` | Pass explicit tenant ID/context |
| `CompletableFuture` | Scope tenant inside the worker |
| Scheduled job | Explicit tenant from trusted registry |
| Message consumer | Verify tenant from message/source |
| Reactor/WebFlux | Use proper context propagation, not plain `ThreadLocal` |
| Virtual threads | Control lifecycle and propagation |
| Multi-tenant batch | Separate Session/transaction per tenant |

Never use a JVM-wide mutable static `String currentTenant` because concurrent requests will overwrite one another.

## 19. Scheduled Jobs and Background Consumers

There is no HTTP request inside a scheduled job:

    for (String tenantId :
            tenantRegistry.approvedActiveTenants()) {

        try (TenantContext.Scope scope =
                 TenantContext.use(tenantId)) {

            tenantJobService.processOneTenant();
        }
    }

Each iteration must create a transaction/Session for the right tenant; the tenant list must come from a trusted registry.

Explicit approach with native Sessions:

    for (String tenantId : approvedTenantIds) {
        try (Session session = sessionFactory.withOptions()
                .tenantIdentifier(tenantId)
                .openSession()) {

            // One transaction for tenantId.
        }
    }

Do not reuse a single Session across the loop while swapping the tenant context.

For message consumers, the tenant ID in the payload also requires verifying producer/service identity and authorization scope.

## 20. Resolver and `MultiTenantConnectionProvider`

The two contracts answer two distinct questions:

    Resolver:
      "Who is the current tenant?"
      -> tenant-a

    MultiTenantConnectionProvider:
      "For tenant-a, which JDBC Connection should be used?"
      -> DataSource/Database A

Provider methods typically include:

    Connection getConnection(String tenantId);

    void releaseConnection(
        String tenantId, Connection connection);

    Connection getAnyConnection();

    void releaseAnyConnection(Connection connection);

    boolean supportsAggressiveRelease();

This is a study summary, not a complete interface implementation.

The connection provider must pick the right pool/resource, release back to the right pool, keep connection state safe, and serve a metadata connection during Hibernate bootstrap.

The resolver should **not** query the database or open connections itself to look up the tenant; doing so risks recursion and adds overhead.

## 21. Database-per-Tenant Configuration

Hibernate settings:

    hibernate.tenant_identifier_resolver=...
    hibernate.multi_tenant_connection_provider=...

Or in Java:

    properties.put(
        MultiTenancySettings.MULTI_TENANT_IDENTIFIER_RESOLVER,
        tenantResolver
    );

    properties.put(
        MultiTenancySettings.MULTI_TENANT_CONNECTION_PROVIDER,
        multiTenantConnectionProvider
    );

Flow:

    Session tenant-a -> provider -> Database A
    Session tenant-b -> provider -> Database B

`getAnyConnection()` serves Hibernate's metadata/bootstrapping needs under the appropriate contract. It does not represent a "root tenant request" permitted to read all data.

## 22. Schema-per-Tenant on Hibernate 6.6 and 7.2

Example:

    app_db
       schema tenant_a
          products, orders
       schema tenant_b
          products, orders

In Hibernate 6.x, schema-based multi-tenancy typically uses `MultiTenantConnectionProvider` to acquire/set the connection's schema.

Hibernate **7.1+** introduces:

    org.hibernate.context.spi.TenantSchemaMapper<T>

with method:

    String schemaName(T tenantIdentifier);

and setting:

    hibernate.multi_tenant.schema_mapper

Hibernate 7.2 example:

    import org.hibernate.context.spi.TenantSchemaMapper;

    public final class TenantSchemaDirectory
            implements TenantSchemaMapper<String> {

        private final Map<String, String> schemas = Map.of(
            "tenant-a", "tenant_a",
            "tenant-b", "tenant_b"
        );

        @Override
        public String schemaName(String tenantId) {
            String schema = schemas.get(tenantId);

            if (schema == null) {
                throw new IllegalArgumentException(
                    "Unknown tenant"
                );
            }

            return schema;
        }
    }

`TenantSchemaMapper` is marked incubating in Hibernate 7.2 and **does not exist in 6.6**. Choose the SPI matching your target version.

Never concatenate a client-supplied tenant ID into an SQL schema identifier; use canonical mapping/allowlisting.

## 23. Schema Connection Leakage

A connection pool reuses connections:

    Tenant-a:
      Borrow Connection C
      Set schema tenant_a
      Query
      Return C without reset

    Tenant-b:
      Borrow SAME C
      Query before setting schema correctly
      -> Can erroneously read tenant_a

Returning `tenant-b` from the resolver cannot fix that bug. The provider/mapper must select the right schema, reset connection state, manage transactions/`search_path`/session variables, and test connection reuse after rollbacks/exceptions.

A helpful test sets pool size = 1 and runs a `tenant-a` request followed by `tenant-b` to force reusing the same connection.

## 24. Shared-Schema with `@TenantId`

SQL:

    CREATE TABLE invoices (
        id BIGINT PRIMARY KEY,
        tenant_id VARCHAR(64) NOT NULL,
        invoice_number VARCHAR(80) NOT NULL,
        total NUMERIC(18, 2) NOT NULL
    );

Entity:

    package com.example.billing.domain;

    import jakarta.persistence.Column;
    import jakarta.persistence.Entity;
    import jakarta.persistence.GeneratedValue;
    import jakarta.persistence.GenerationType;
    import jakarta.persistence.Id;
    import jakarta.persistence.Table;
    import org.hibernate.annotations.TenantId;

    @Entity
    @Table(name = "invoices")
    public class Invoice {

        @Id
        @GeneratedValue(strategy = GenerationType.IDENTITY)
        private Long id;

        @TenantId
        @Column(name = "tenant_id", nullable = false)
        private String tenantId;

        @Column(name = "invoice_number", nullable = false)
        private String number;

        @Column(name = "total", nullable = false)
        private BigDecimal total;

        protected Invoice() {}

        public String getTenantId() {
            return tenantId;
        }
    }

`@TenantId` marks the tenant discriminator. Hibernate 6.x/7.x automatically populates the tenant ID from the Session when the entity first becomes persistent; application code should not mutate that field directly.

The resolver selects the Session's tenant. `@TenantId` mapping supports SQL filtering on appropriate ORM paths.

**Simply having a regular `tenantId` field does not mean tenant filtering is enabled.** A dedicated mapping/strategy is required.

## 25. Native SQL Does Not Automatically Receive the Discriminator Filter

Hibernate documentation explicitly states that native SQL queries **are not automatically filtered by tenant ID** in discriminator-based multi-tenancy.

Wrong if tenant isolation is required:

    session.createNativeQuery(
        "select id, tenant_id, total from invoices"
    );

A tenant-aware approach:

    List<Object[]> rows = session.createNativeQuery(
        """
        select id, tenant_id, total
        from invoices
        where tenant_id = :tenantId
        """,
        Object[].class
    )
    .setParameter("tenantId", authorizedTenantId)
    .getResultList();

Authorization is still required; under strict requirements, combine with database Row-Level Security or another isolation mechanism.

The resolver is **not an SQL firewall** and does not rewrite arbitrary JDBC/raw SQL written by the application.

## 26. Resolver Differs from Hibernate Dynamic `@Filter`

Dynamic filter:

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
    @Entity
    public class Invoice {
        // ...
    }

Enabling:

    session.enableFilter("tenantFilter")
           .setParameter("tenantId", tenantId);

Comparison:

| Mechanism | `CurrentTenantIdentifierResolver` | `@Filter` |
| --- | --- | --- |
| Role | Determines Session tenant identity | Enables predicate on mapping |
| Scope | Session creation/current-session validation | Filter state within Session |
| Database routing | Does not perform itself | Does not perform itself |
| Shared-table isolation | Needs `@TenantId`/strategy | Depends on mappings annotated with filter |
| Native SQL | Does not rewrite automatically | Does not rewrite automatically |
| Toggleable while Session open? | Does not switch tenant identity | Filter can be toggled, but L1 is not re-filtered |

Do not rely on an optional filter as the sole defense layer when tenant isolation is a security requirement.

## 27. `isRoot(T)` and Root Tenant

The interface has a default method:

    default boolean isRoot(T tenantId) {
        return false;
    }

It tells Hibernate whether a tenant ID represents a **root tenant** allowed to access multiple partitions per supported features.

Conceptual example:

    @Override
    public boolean isRoot(String tenantId) {
        return "system-root".equals(tenantId);
    }

**Do not turn every tenant admin into root.** An admin in `tenant-a` is not a system-wide superuser.

Root does not automatically route to every database in database-per-tenant using a separate connection provider. Special authorization, auditing, service identity, and data-scope limits are required.

Especially avoid:

    return tenantId == null ? "system-root" : tenantId;

because a missing-context bug would turn a regular request into root.

## 28. Caching and Tenant Isolation

L1 cache belongs to the Session. If a `tenant-a` Session holds `Product` 42, switching `ThreadLocal` to `tenant-b` while reusing the old Session can return the managed object from A.

Hibernate's L2 cache has tenant-aware mechanisms depending on the multi-tenancy strategy, but hand-rolled application caches can get this wrong:

    Map<Long, ProductDto> cache;

If `tenant-a` and `tenant-b` both have ID 42, a `Long` key of 42 cannot distinguish them.

A better key:

    record TenantProductKey(
        String tenantId,
        Long productId
    ) {}

HTTP/Redis/DTO caches also need a tenant dimension. A cache hit is not proof that the tenant was authorized.

## 29. Foreign Keys and Database Constraints

The resolver does not create database constraints protecting cross-tenant relationships. With shared tables, composite PK/FKs are sometimes needed:

    CREATE TABLE customers (
        tenant_id VARCHAR(64) NOT NULL,
        customer_id BIGINT NOT NULL,
        name VARCHAR(200) NOT NULL,
        PRIMARY KEY (tenant_id, customer_id)
    );

    CREATE TABLE orders (
        tenant_id VARCHAR(64) NOT NULL,
        order_id BIGINT NOT NULL,
        customer_id BIGINT NOT NULL,
        PRIMARY KEY (tenant_id, order_id),
        FOREIGN KEY (tenant_id, customer_id)
            REFERENCES customers(tenant_id, customer_id)
    );

An FK on the `(tenant_id, customer_id)` pair prevents a `tenant-a` order from referencing a `tenant-b` customer that shares the same local customer ID.

Not every system needs composite PKs; globally unique identifiers can also be used, but constraint design must reflect tenant isolation.

## 30. Database Row-Level Security

With PostgreSQL or DBs supporting RLS, the application can enforce tenant access at the database layer.

Must coordinate:

- DB principal and RLS bypass privileges.
- Tenant context on the connection/transaction.
- Connection pool state reset.
- Policies for native SQL and background jobs.
- Hibernate Session tenant identity.
- Service authorization.

The resolver does not automatically set database session variables and does not replace RLS.

## 31. `@Transactional`, `REQUIRES_NEW`, and Multiple Tenants

A transaction should have a stable tenant context. If Spring `REQUIRES_NEW` creates a new Session, the resolver must see the approved tenant before the new transaction opens.

Do not use `REQUIRES_NEW` as a way to arbitrarily switch tenants while the outer Session still holds managed entities of the old tenant.

For cross-tenant reports:

1. Authorize the cross-tenant operation.
2. Read each tenant using a separate Session/transaction.
3. Convert results to DTOs.
4. Close the Session before switching tenants.
5. Aggregate outside the persistence context.
6. Audit the scope of each tenant.

## 32. Open Session in View (OSIV)

Spring OSIV can keep the `EntityManager` open across controller/view rendering, longer than the service transaction.

Risks:

- Session created before tenant context if web filters are misordered.
- Lazy loading occurring after the transaction.
- Tenant context cleanup occurring before serialization/async continuation.
- Entity graph serialized more broadly than authorized data.

Consider disabling OSIV and using DTOs inside service transactions for sensitive multi-tenant APIs, or designing a consistent request-scoped tenant context.

Never span a single Session across multiple HTTP requests.

## 33. `TenantIdentifierMismatchException`

When a current Session for `tenant-a` still exists while the resolver returns `tenant-b` and validation is enabled, Hibernate can report a mismatch.

Do not swallow the exception and continue using the Session.

Procedure:

1. Stop the unit of work.
2. Roll back the transaction if needed.
3. Close/unbind the Session per framework lifecycle.
4. Find where `TenantContext` changed after Session creation.
5. Fix filter/transaction boundaries.
6. If retrying, create a new Session for the right tenant.

A mismatch indicates a context-management bug, not a normal condition to catch and ignore.

## 34. Unit Testing the Resolver

JUnit 5:

    @Test
    void missingTenantFailsClosed() {
        RequestTenantResolver resolver =
            new RequestTenantResolver();

        assertThrows(
            IllegalStateException.class,
            resolver::resolveCurrentTenantIdentifier
        );
    }

The test must ensure any `ThreadLocal` from previous tests has been cleaned up.

    @Test
    void resolverReadsScopedTenant() {
        RequestTenantResolver resolver =
            new RequestTenantResolver();

        try (TenantContext.Scope scope =
                 TenantContext.use("tenant-a")) {

            assertEquals(
                "tenant-a",
                resolver.resolveCurrentTenantIdentifier()
            );
        }
    }

This unit test verifies resolution, not tenant authorization or database routing.

## 35. Two-Tenant Integration Test

With database/schema-per-tenant:

    tenant-a: Product id=42, name="A Product"
    tenant-b: Product id=42, name="B Product"

Test code:

    try (Session a = sessionFactory.withOptions()
             .tenantIdentifier("tenant-a")
             .openSession();
         Session b = sessionFactory.withOptions()
             .tenantIdentifier("tenant-b")
             .openSession()) {

        Product productA = a.find(Product.class, 42L);
        Product productB = b.find(Product.class, 42L);

        // Assert name/tenant/routing/cache are accurate.
    }

If using shared-table with a global PK, fixtures must obey the PK constraint; do not attempt to insert duplicate IDs when the schema disallows it.

Also test native SQL and caching across multiple tenants, not just entity `find`.

## 36. Testing Current-Session Validation

Scenario:

1. Configure an active `CurrentSessionContext`.
2. Resolver returns `validateExistingCurrentSessions()=true`.
3. `TenantContext` is `tenant-a`.
4. Call `getCurrentSession()` and hold the Session in scope.
5. In the test, switch `TenantContext` to `tenant-b`.
6. Call `getCurrentSession()` again.
7. Verify the mismatch exception per your Hibernate version.
8. Roll back/close/clean up.

Do not write a test asserting `openSession()` performs the exact same validation as `getCurrentSession()`. The contract applies to current-session context.

## 37. Testing Async Propagation and Connection Reuse

For async:

    Trusted message tenant-a
       -> worker verifies scope
       -> TenantContext.use(tenant-a)
       -> create Session/transaction
       -> process
       -> cleanup

No tenant → fail closed, never pick up a stale `ThreadLocal` from the worker pool.

For schema connection reuse:

    Pool size = 1
    tenant-a borrows C -> schema tenant_a -> release
    tenant-b borrows C -> schema tenant_b -> release

If `tenant-b` sees `tenant-a` data, the bug is in schema routing/reset; the resolver cannot fix it.

Also test exception/rollback paths.

## 38. Monitoring and Performance

| Metric | What to observe |
| --- | --- |
| Tenant resolution failures | Requests/jobs missing a tenant |
| Tenant mismatch | Invalid current Session scope |
| Unauthorized selection | Users attempting to pick disallowed tenants |
| DB pool usage | Routing/pool capacity |
| Connection state leaks | Wrong schema or role after reuse |
| SQL latency | Per-tenant workload and indexing |
| Cache hit/miss | Tenant-aware caching |
| Schema migration state | Tenant DB/schema version skew |
| Background job progress | Per-tenant retries/checkpoints |

The resolver should be lightweight with no blocking network/DB I/O. Never query the `SessionFactory` itself from inside the resolver to look up the tenant directory: that risks recursive Session opening.

## 39. Troubleshooting

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Resolver not called | Explicit tenant or existing Session | Inspect Session creation |
| Missing tenant | Context set too late | Set before transaction |
| Mismatch exception | Existing Session tenant differs from context | Fix scope |
| Resolver returns null | No trusted tenant present | Fail closed |
| Entire app uses same tenant | Static/global fallback | Scoped context |
| Root sees all data | `isRoot` too broad | Special authorization |
| Schema B reads A | Connection not reset | Provider/pool |
| Native SQL sees all tenants | Missing tenant predicate/RLS | Fix SQL/database policy |
| `@TenantId` does not filter | Incorrect mapping/config | Inspect SQL and mapping |
| Hibernate 6.6 lacks `TenantSchemaMapper` | API added in 7.1 | Choose SPI matching version |
| Spring does not inject resolver | FQCN instantiated outside Spring | Use customizer instance |
| Multi-EMF only one has resolver | Config not applied to all factories | Configure each factory |
| `@Async` missing tenant | `ThreadLocal` did not propagate | Explicit worker scope |
| Scheduler uses old tenant | Forgot cleanup | `try-with-resources`/`finally` |
| Cache serves wrong tenant | App cache key lacks tenant | Tenant-aware key |
| Old Session sees old entity | L1 persistence context | New Session |
| OSIV loads out of scope | Extended lifecycle | DTO/OSIV policy |
| Connection pool exhausted | Unbounded per-tenant pools | Capacity planning |
| Hibernate startup loop | Resolver calls Hibernate session | Resolver reads context only |

## 40. Anti-Patterns to Avoid

**Global mutable tenant:**

    public static String currentTenant;

Concurrent requests can overwrite each other.

**Trusting client headers directly:**

    return request.getHeader("X-Tenant-Id");

Without authorization, users can guess other tenants.

**Falling back to root when tenant is missing:**

    return tenantId == null ? "system-root" : tenantId;

Turns a bug into highest privilege.

**Changing context mid-Session:**

    // Session tenant-a already exists.
    TenantContext.use("tenant-b");

Does not change the Session's tenant.

**Resolver opening connections itself:**

    public String resolveCurrentTenantIdentifier() {
        Connection c = dataSource.getConnection();
        // ...
    }

Mixes responsibilities, risking recursion and resource leaks.

**Cache keyed only by entity ID:**

    Map<Long, ProductDto> globalCache;

Can collide across tenants.

## 41. Mechanism Selection Diagram

    Start: need to access tenant data
       |
       +-- Explicit and authorized tenant available?
       |       |
       |       +-- Yes -> Session.withOptions().tenantIdentifier(id)
       |
       +-- No -> Trusted tenant context available?
               |
               +-- No -> Fail closed
               |
               +-- Yes -> CurrentTenantIdentifierResolver
                           |
                           v
                    Hibernate Session tenant
                           |
           +---------------+----------------+
           |               |                |
       Database         Schema          Shared table
           |               |                |
       Connection       Schema mapper      @TenantId
       provider          / routing         discriminator
           |               |                |
           +---------------+----------------+
                           |
                      SQL + auth +
                    cache isolation

## 42. Scenario Exercises

**1.** Does the resolver return a JDBC Connection? **No**, it returns a tenant ID.

**2.** Must the resolver be called before every `SELECT`? **No**, mainly when determining the Session's tenant.

**3.** Does `validateExistingCurrentSessions` verify user membership? **No**, it only relates to existing current Session tenant mismatches.

**4.** Can you switch tenants mid-Session using `ThreadLocal`? **No**.

**5.** What should happen when tenant context is missing? **Fail closed**, never fall back arbitrarily.

**6.** Which SPI does database-per-tenant need? **`MultiTenantConnectionProvider`**.

**7.** Which SPI does Hibernate 7.2 schema-based multitenancy have? **`TenantSchemaMapper`**, introduced in 7.1.

**8.** Does Hibernate 6.6 have `TenantSchemaMapper`? **No**.

**9.** How is the tenant column marked in shared-table? **`@TenantId`**.

**10.** Is simply having a field named `tenantId` without annotation/policy enough? **No**.

**11.** Does native SQL automatically get a tenant `WHERE` added? **No**, in discriminator mode.

**12.** Should `isRoot` be enabled for `tenant-a`'s admin? **No**, if they are only an admin within one tenant.

**13.** Should Spring `TenantContext` be set before or after `@Transactional`? **Before the Session/transaction is created**.

**14.** Does `ThreadLocal` automatically pass through `CompletableFuture`? **Not guaranteed**.

**15.** Can L2/app caches mix data when IDs are identical? **Yes**, if cache keys omit the tenant.

**16.** Should a scheduler processing multiple tenants reuse one Session? **No**, separate per tenant.

**17.** Where must a connection retaining an old tenant `search_path` be fixed? **Provider/schema routing/pool**.

**18.** Does root automatically access every database? **No**, connection routing remains separate.

**19.** What is `HINT_TENANT_ID` used for? **Passing the tenant ID when creating an `EntityManager` with Hibernate provider**.

**20.** Should the resolver be used as the sole security layer? **No**, authorization and DB isolation are required.

## 43. Implementation Checklist

- Have a reliable canonical tenant ID / tenant directory.
- Authenticate and authorize the tenant before resolving.
- Never trust a tenant header without checking membership.
- Resolver reads only trusted context, performs no DB queries.
- Missing tenant fails closed; never fall back to root.
- Use the right generic type and Hibernate version.
- Enable current-session validation where appropriate.
- One Session/transaction belongs to one tenant.
- Tenant context exists prior to Session creation.
- Clean up `ThreadLocal` even on exceptions.
- Async workers/schedulers receive explicit tenants.
- Database mode has a proper connection provider.
- Schema mode has version-appropriate routing/mapper.
- Shared table has `@TenantId` and proper DB constraints.
- Native SQL/JDBC is controlled separately.
- Root tenant is strictly authorized and audited.
- Connection pool resets schema/role state.
- L1/L2/application caches are tenant-aware.
- Spring customizer applies to the right `EntityManagerFactory`.
- OSIV does not open Sessions outside tenant scope.
- Test isolation, mismatch, cache, async, and connection reuse.
- Monitor resolution failures and unauthorized access.

## 44. Summary

**`CurrentTenantIdentifierResolver<T>` is a callback letting Hibernate know the current tenant identifier when a Session needs to determine its tenant.** It is not a complete multi-tenancy mechanism on its own.

Key points:

1. `resolveCurrentTenantIdentifier()` returns a tenant ID, not a `Connection`.
2. `validateExistingCurrentSessions()` helps detect current-session tenant mismatches; it does not replace authorization.
3. `isRoot` is a special privilege per supported features, not a default.
4. Tenant identity belongs to the Session; never switch mid-unit-of-work using `ThreadLocal`.
5. Use `tenantIdentifier(id)` or `HINT_TENANT_ID` to supply an explicit tenant when creating a Session/`EntityManager`.
6. Register the resolver via `hibernate.tenant_identifier_resolver`, `MultiTenancySettings`, or a Spring customizer.
7. Database-per-tenant requires a connection provider; schema-per-tenant requires routing; shared-table has `@TenantId`.
8. Hibernate 7.1+ offers `TenantSchemaMapper`, differing from SPI usage in 6.6.
9. Native SQL does not automatically receive tenant filters in shared-table mode.
10. `ThreadLocal`, async, transactions, caches, and connection pools all require protecting tenant context.
11. Authorization always runs **before** the resolver is permitted to return a tenant ID.

A solid multi-organization design must answer: **Who validates the tenant? Which tenant does the Session carry? Which component routes the database/schema? Which SQL requires a tenant predicate? How are cache and connection states isolated?** The resolver is the link translating application context into the Hibernate Session's tenant identity.

## References

- [Hibernate ORM 7.2 Javadocs — CurrentTenantIdentifierResolver](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/context/spi/CurrentTenantIdentifierResolver.html)
- [Hibernate ORM 6.6 Javadocs — CurrentTenantIdentifierResolver](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/context/spi/CurrentTenantIdentifierResolver.html)
- [Hibernate ORM 7.2 Introduction — Multi-tenancy](https://docs.hibernate.org/orm/7.2/introduction/html_single/)
- [Hibernate ORM 6.6 Introduction — Multi-tenancy](https://docs.hibernate.org/orm/6.6/introduction/html_single/)
- [Hibernate ORM 7.2 Javadocs — MultiTenancySettings](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/cfg/MultiTenancySettings.html)
- [Hibernate ORM 7.2 Javadocs — TenantSchemaMapper](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/context/spi/TenantSchemaMapper.html)
- [Hibernate ORM 7.2 Javadocs — MultiTenantConnectionProvider](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/engine/jdbc/connections/spi/MultiTenantConnectionProvider.html)
- [Hibernate ORM 7.2 Javadocs — @TenantId](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/annotations/TenantId.html)
- [Hibernate ORM 7.2 Javadocs — HibernateHints](https://docs.hibernate.org/orm/7.2/javadocs/org/hibernate/jpa/HibernateHints.html)
- [Spring Boot 3.5 — HibernatePropertiesCustomizer](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/autoconfigure/orm/jpa/HibernatePropertiesCustomizer.html)
- [Spring Boot 4 — HibernatePropertiesCustomizer](https://docs.spring.io/spring-boot/api/java/org/springframework/boot/hibernate/autoconfigure/HibernatePropertiesCustomizer.html)
