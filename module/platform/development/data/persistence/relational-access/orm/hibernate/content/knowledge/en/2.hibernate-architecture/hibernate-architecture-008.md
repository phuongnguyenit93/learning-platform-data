# Boundaries Between Public API, Extension SPI, and Internal Details You Should Not Depend On in Hibernate

When using Hibernate, developers encounter many classes, interfaces, and annotations under packages such as `jakarta.persistence`, `org.hibernate`, `org.hibernate.spi`, `org.hibernate.engine`, and `org.hibernate.internal`. They may all live in the same JARs and carry Java's `public` modifier, yet they **do not share the same intended usage or compatibility guarantees**.

Understanding this boundary is an important part of application architecture: using the right API keeps code maintainable, leverages Hibernate effectively, and limits upgrade impact; depending directly on implementation structures can break an application simply because the framework refactored an internal class.

This lesson focuses on three questions:

1. Which **public APIs** should applications use to access data?
2. Which **extension SPIs** are meant for people building integrations or customizing Hibernate?
3. Which **internal details** should be left strictly for Hibernate's own use, even if accessible from Java code?

## 1. Distinguishing the Three Types of Contracts

### 1.1. Public API: Contracts for Hibernate Users

An **API (*Application Programming Interface*)** consists of types, methods, and behaviors published by the framework for applications to call.

Hibernate exposes two common API groups:

- **Standard Jakarta Persistence API:** `EntityManager`, `EntityManagerFactory`, `@Entity`, `@Id`, `@ManyToOne`, JPQL, Criteria API, `Metamodel`, etc. This contract is defined by the Jakarta Persistence specification, with Hibernate serving as an implementing provider.
- **Hibernate-specific publicly supported API:** for example `org.hibernate.Session`, `SessionFactory`, `org.hibernate.query.Query`, and certain query, statistics, or advanced Hibernate features. These APIs can be a great fit when an application deliberately chooses Hibernate, though they do not transfer verbatim to another provider.

“Public” here means **published for external consumption by design**, not merely carrying the `public` keyword in Java declarations.

### 1.2. Extension SPI: Contracts for Integrators Extending Hibernate

An **SPI (*Service Provider Interface*)** is an extension point allowing the framework to **call back into code supplied by an application or integration library**. An SPI can be an interface to implement, a service to register, or a callback to hook in.

Examples of needs addressed by Hibernate-published SPIs/integrations:

- Inspecting or adjusting SQL strings prepared by Hibernate via `StatementInspector`.
- Integrating services during bootstrap via `Integrator` or version-appropriate contributors.
- Customizing connection provisioning or tenant resolution using multitenancy contracts.
- Contributing custom data types or advanced mapping mechanisms when Jakarta Persistence converters fall short.

An SPI **is meant to be used externally**—that is its purpose. However, it is generally an advanced contract, more tightly coupled to Hibernate's architecture and more prone to change across upgrades, especially when marked *incubating*.

### 1.3. Internal Details: Implementation Mechanics, Not Guaranteed Integration Points

Hibernate needs many classes to execute ORM: persistence context managers, entity persisters, action queues, SQL generators, `Session` implementations, proxies, dirty-checking engines, mapping initializers, etc.

These structures serve **how Hibernate performs its work**, not a promise that application code can rely on them long-term.

For example, rather than casting an object to `org.hibernate.internal.SessionImpl` to call an implementation method, look for the `Session` contract, `EntityManager`, or a documented SPI that meets the need. The `Session` implementation class can change in the next release; the `Session` contract is the proper reference point.

### Quick Comparison Table

| Criterion | Public API | Extension SPI | Internal details |
|---|---|---|---|
| Who calls whom? | Application calls framework | Framework calls extension; typically registered or bootstrapped | Hibernate components call each other |
| Primary users | Developers writing business/repository code | Adapter authors, integration libraries, plugins | Hibernate maintainers |
| Examples | `EntityManager`, `Session`, `Query` | `StatementInspector`, `Integrator`, supported providers/contributors | `SessionImpl`, persister/action queue implementations |
| Coupling level | Prefer standard API; native API when needed | Use only for clear extension requirements | Avoid direct coupling |
| Upgrade risk | Governed by contract and versioning policy | Can be higher, depending on SPI and API stability status | High; may change without preserving compatibility |

**Guiding rule:** pick **the narrowest officially supported contract** for your need. Do not reach for an SPI for ordinary CRUD; neither should you avoid every Hibernate-specific API if your system genuinely needs it.

## 2. Where the Boundaries Sit in Architecture

One way to visualize dependency layers:

```text
                  JAVA APPLICATION
+------------------------------------------------+
| Domain / Application Service                   |
|    |                                           |
|    v                                           |
| Repository / Persistence Adapter               |
+----+----------------------+--------------------+
     |                      |
     | data operations      | specialized integration
     v                      v
+------------------+   +------------------------+
| PUBLIC API       |   | SUPPORTED EXTENSION SPI|
| Jakarta          |   | StatementInspector,     |
| Persistence      |   | Integrator, providers…  |
| or Session API   |   +------------+-----------+
+--------+---------+                |
         |                          |
         v                          v
+------------------------------------------------+
|                  HIBERNATE ORM                 |
|     Implementation, SQL generation, dirty      |
|     checking, mapping engine, action queue…    |
|     (internal details)                         |
+------------------------+-----------------------+
                         |
                         v
                     JDBC driver
                         |
                         v
                 Relational Database
```

The **application** selects and uses public contracts. **Hibernate** decides which internal algorithms, classes, and structures execute those contracts. When customization is needed, the application supplies an implementation of a supported SPI and lets Hibernate call into it.

This boundary does not mean an application must never import `org.hibernate.*`. Classify **each contract according to documentation and intended purpose**, because the same root namespace holds application APIs, SPIs, and implementations alike.

## 3. First API Tier: Prefer Jakarta Persistence for Routine Operations

For loading, saving, modifying, deleting, and querying entities, Jakarta Persistence is usually the natural choice.

Example of a minimal persistence adapter:

```java
import jakarta.persistence.EntityManager;

public final class JpaPurchaseOrderRepository {
    private final EntityManager entityManager;

    public JpaPurchaseOrderRepository(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    public PurchaseOrder findById(Long id) {
        return entityManager.find(PurchaseOrder.class, id);
    }

    public void saveNew(PurchaseOrder order) {
        entityManager.persist(order);
    }
}
```

Here `PurchaseOrder` is a mapped entity. The code does not need to know which `Session` implementation, persister, or internal cache Hibernate uses. Write operations are expected to run inside an appropriate transaction managed by the application environment.

A JPQL query example:

```java
List<PurchaseOrder> orders = entityManager.createQuery("""
        select o
        from PurchaseOrder o
        where o.status = :status
        order by o.createdAt desc
        """, PurchaseOrder.class)
    .setParameter("status", OrderStatus.CONFIRMED)
    .setMaxResults(20)
    .getResultList();
```

This query language operates on **entities and their attributes**, rather than depending directly on `SessionImpl`, query compilers, or SQL AST objects used underneath by Hibernate.

### Standard Extension Example: AttributeConverter

Suppose the domain has a custom `EmailAddress` type stored as `VARCHAR` in the database. You can use the standard Jakarta Persistence extension point:

```java
public record EmailAddress(String value) {
}

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = true)
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress email) {
        return email == null ? null : email.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : new EmailAddress(dbValue);
    }
}
```

These snippets illustrate two separate Java files (the `EmailAddress` type and the converter). A converter is a **standard extension point**; there is no need to touch Hibernate's internal type descriptor system for this simple case.

Using standard APIs **reduces provider lock-in**, though it does not guarantee identical behavior or performance across databases/providers. Fetch strategies, generated SQL, dialects, transaction isolation, and provider-specific capabilities still need verification in a real runtime environment.

## 4. Second API Tier: Using Hibernate Native APIs With Good Reason

Hibernate publishes many capabilities beyond Jakarta Persistence. For instance, an application intentionally running on Hibernate may need to tune JDBC batch size within a single session.

Given an existing `EntityManager`:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

public final class HibernateBatchTuning {
    public static void configureBatch(EntityManager em, int batchSize) {
        Session session = em.unwrap(Session.class);
        session.setJdbcBatchSize(batchSize);
    }
}
```

`EntityManager.unwrap(Session.class)` is the standard Jakarta Persistence contract for requesting a native provider object. `Session` and `setJdbcBatchSize` are Hibernate-specific APIs; this adapter requires Hibernate as the provider and the corresponding API in the chosen version.

Using native APIs is a sound decision when:

- Functional requirements cannot be expressed cleanly in Jakarta Persistence.
- Hibernate is the officially chosen provider for the application.
- Dependency cost is isolated in a single easy-to-upgrade place.
- The feature is documented by Hibernate as a supported API.

**Do not reach around into `SessionImpl` or `SessionFactoryImpl`** simply because you are already using `Session` or `SessionFactory`. The boundary between the native public API and internal implementations remains an independent boundary.

### Two Different Levels of “Public”

Separate two statements:

- `Session` is a **Hibernate public API**: usable as documented by Hibernate, yet not part of the Jakarta Persistence standard.
- `EntityManager` is a **Jakarta Persistence API**: standardized by specification, which other compliant providers must also support within their claimed compliance scope.

If switching providers is a real architectural requirement, isolate `unwrap` calls inside a Hibernate adapter. If the application is firmly committed to Hibernate, public native APIs deliver practical value without hiding every distinction.

## 5. How Does an SPI Work?

Typical SPI flow:

```text
Application / integration library
    |
    | implements an SPI interface
    | registers via configuration, ServiceLoader, or bootstrap
    v
Hibernate receives the implementation
    |
    | invokes callback at the appropriate lifecycle point
    v
Extension code executes custom behavior
```

The key difference from a regular API is **direction of control**. When calling `EntityManager.find(...)`, the application calls Hibernate. When supplying a `StatementInspector`, Hibernate calls the application-implemented method while preparing SQL.

### SPI Example: StatementInspector

`StatementInspector` is a contract published by Hibernate in package `org.hibernate.resource.jdbc.spi`. It lets you inspect or transform an SQL string right before the JDBC statement is prepared.

An extension counting how many times Hibernate passes an SQL string through the inspector:

```java
import java.util.concurrent.atomic.LongAdder;

import org.hibernate.resource.jdbc.spi.StatementInspector;

public final class CountingStatementInspector
        implements StatementInspector {

    private final LongAdder inspected = new LongAdder();

    @Override
    public String inspect(String sql) {
        inspected.increment();
        return sql; // Keep SQL unchanged.
    }

    public long inspectedSqlCount() {
        return inspected.sum();
    }
}
```

Depending on configuration/bootstrap setup, Hibernate can accept either the class or an instance of the inspector. Example Hibernate property:

```properties
hibernate.session_factory.statement_inspector=com.example.persistence.CountingStatementInspector
```

To use it properly, place the class in the matching package, provide an appropriate constructor, and register the property in configuration actually processed by Hibernate.

**Key points about this example:**

- `StatementInspector` is an extension point for prepared SQL; inspector invocation count **is not an exact measurement of successfully executed SQL statements**.
- If an inspector instance is shared, callback code must be thread-safe across concurrent sessions/threads. That is why `LongAdder` is used instead of a plain `long`.
- Only alter SQL strings when you fully understand SQL constraints, parameters, dialects, and Hibernate's pipeline. For production telemetry, standard logging/metrics are often better suited.
- Just because an SPI interface exists does not mean an application should build an SPI for every minor requirement.

### Other SPIs and Coupling Levels

| Need | Approach | Considerations |
|---|---|---|
| Mapping a value object to a basic column type | Jakarta Persistence `AttributeConverter` | Usually preferred for being standard and simple |
| Observing/adjusting SQL at Hibernate's hook point | `StatementInspector` | Depends on Hibernate SPI; check version documentation |
| Integrating during Hibernate startup | `Integrator` or documented contributor mechanisms | Especially sensitive to bootstrap changes across versions |
| Provisioning connections per tenant | Multitenancy contracts such as `MultiTenantConnectionProvider` in your version | Involves connection lifecycle, transactions, and tenant resolution |
| Supporting specialized JDBC/SQL types | Official type mapping APIs or contributors | Can undergo significant changes across Hibernate generations |

Do not assume an SPI keeps the exact same signature across every Hibernate release: verify the **Javadoc and migration guide for your exact version**. For deep SPIs, integration tests should verify both registration and when the framework actually triggers callbacks.

### An SPI Is Not “Any Interface Inside Hibernate”

An implementation class or internal interface can have `public` methods without being an extension point. Conversely, an SPI in an `.spi` package published by Hibernate may be supported for external implementation.

Therefore, when looking for an extension point, the question is not “Can I import this interface?” but rather:

> “Has Hibernate published this contract for third parties to implement/call, and documented how to register/use it in the version we are running?”

## 6. Why Depending on Internal Implementations Is Dangerous

The following snippet shows unnecessary coupling to a Hibernate implementation:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.internal.SessionImpl;

// Anti-pattern: do not use.
SessionImpl impl = (SessionImpl) entityManager.unwrap(
    org.hibernate.Session.class
);
```

At a particular moment, `SessionImpl` might happen to be the implementation returned by Hibernate. Casting to it, however, ties the application to the **concrete implementation class**, rather than just the `Session` API.

Risks include:

1. **Runtime type failures:** another implementation or wrapper may be returned, causing the cast to fail.
2. **Compile-time incompatibilities:** internal methods or constructors can change signature, move packages, or disappear.
3. **Order-of-execution coupling:** code may end up relying on action queue, flush event, or internal lifecycle details that are not guaranteed to stay fixed.
4. **Painful framework upgrades:** changing versions forces edits inside business logic instead of only inside persistence adapters.
5. **Hard-to-isolate tests:** tests end up mocking complex internal objects.

If you only need Hibernate-supported operations, work through `Session`:

```java
import jakarta.persistence.EntityManager;
import org.hibernate.Session;

Session session = entityManager.unwrap(Session.class);
// Use documented, supported Session methods.
```

If you want to inspect entity metadata, consider the standard metamodel API:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.metamodel.EntityType;

EntityType<PurchaseOrder> orderType =
    entityManager.getMetamodel().entity(PurchaseOrder.class);

orderType.getAttributes().forEach(attribute ->
    System.out.println(attribute.getName())
);
```

The metamodel returns **API-level mapped attributes** without promising to expose raw SQL, persister structures, or engine internals. If a requirement exceeds standard scope, look for an official native API/SPI, or reconsider the design.

### Forms of Internal Coupling to Avoid

- Casting `Session` to `org.hibernate.internal.SessionImpl` or `SessionFactory` to its internal implementation.
- Importing classes directly from `org.hibernate.internal.*` to reach session state, metadata, or the SQL engine.
- Calling parser, AST, or SQL translator classes merely because they appear on the classpath without a public integration contract.
- Writing code that depends on the exact class name or type of lazy-association proxies.
- Accessing the action queue, persisters, bytecode interceptors, or persistence context implementations directly to control flushing.
- Using reflection to reach internal fields/private methods to bypass API boundaries.

Not every interface in `org.hibernate.engine.spi` is strictly “forbidden”: some are contracts for specialized extensions. Yet **a package containing `spi` does not automatically prove stability, and a package without `internal` does not automatically guarantee public API status**.

## 7. How to Tell Whether a Contract Is Supported

You cannot classify safely from the `public` keyword or package name alone. Instead, combine multiple signals:

| Signal | Interpretation |
|---|---|
| Mentioned as an application API in User Guide/Javadoc | Grounded for usage as documented |
| Under `jakarta.persistence.*` | Specification-standard API within matching compliance and version scope |
| `org.hibernate.Session`, `SessionFactory`, or published native APIs | Usable when choosing Hibernate, though provider-coupled |
| Described as an SPI with documented registration/callbacks | Implementable for the matching use case; verify version details |
| Marked `@Incubating` | Evolving API; plan for possible changes in subsequent releases |
| Marked `@Internal` or in an internal implementation package | Should not be used as an application integration contract |
| Marked deprecated | Check replacements and removal schedule; avoid introducing new dependencies when better options exist |
| Found only via IDE decompiler, stack trace, or internal source | Insufficient evidence that it is a supported contract |

In Hibernate, status annotations such as `org.hibernate.Incubating` and `org.hibernate.Internal` are helpful signals when reading docs/APIs. Still, **the absence of an annotation is not an unconditional guarantee of permanent stability**. Decisions should rest on published documentation, version, and framework support scope.

### Stability Levels Also Depend on Version

Even public APIs can change across **major versions** or specification transitions. For instance, the Hibernate ecosystem migrated from `javax.persistence` to `jakarta.persistence` in newer generations aligned with Jakarta Persistence. Many bootstrap SPIs, type systems, and query internals also underwent major changes across Hibernate generations.

This does not mean every Hibernate import carries equal risk. Typical risk grows with depth of framework coupling:

```text
Jakarta Persistence API
         |
         v
Hibernate documented public API
         |
         v
Hibernate supported SPI
         |
         v
Hibernate internal implementation

      Deeper coupling requires tighter version control
```

The arrows show **coupling tendency**, not a rigid rule for every single method. A mature supported SPI can carry less risk than an incubating native API; inspect each specific contract.

## 8. Enforcing Boundaries in Source Code Structure

A maintainable option is organizing code by feature and keeping Hibernate integrations inside an application boundary layer.

```text
com.example.orders
├── domain
│   ├── PurchaseOrder.java
│   └── OrderStatus.java
├── application
│   ├── OrderService.java
│   └── OrderRepository.java
└── persistence
    ├── JpaOrderRepository.java
    ├── HibernateBatchTuning.java
    └── CountingStatementInspector.java
```

Here, the service interacts with the business contract `OrderRepository`:

```java
package com.example.orders.application;

import java.util.Optional;

public interface OrderRepository {
    Optional<PurchaseOrder> findById(Long id);
    void add(PurchaseOrder order);
}
```

Adapter implemented using Jakarta Persistence:

```java
package com.example.orders.persistence;

import java.util.Optional;
import jakarta.persistence.EntityManager;

public final class JpaOrderRepository implements OrderRepository {
    private final EntityManager em;

    public JpaOrderRepository(EntityManager em) {
        this.em = em;
    }

    @Override
    public Optional<PurchaseOrder> findById(Long id) {
        return Optional.ofNullable(em.find(PurchaseOrder.class, id));
    }

    @Override
    public void add(PurchaseOrder order) {
        em.persist(order);
    }
}
```

The snippets omit imports for `OrderRepository` and `PurchaseOrder` to keep focus on boundaries. They assume entity mappings already exist and transactions are handled at the appropriate layer.

With this design, when adding a Hibernate-specific capability, changes usually stay inside `persistence`. `OrderService` never needs to know about `Session`, `StatementInspector`, or Hibernate's implementation.

This is an **architectural choice scaled to complexity**: a small application can use repositories directly with `EntityManager` without adding ceremonial interfaces. The goal is confining meaningful dependencies, not creating abstractions merely to inflate class count.

### Practical Import Policies

Policies can be applied by code area:

- **Domain/application:** avoid importing Hibernate-specific APIs unless business rules genuinely demand it; ideally stay unaware of persistence implementation.
- **Repository/persistence adapter:** use `jakarta.persistence.*` first; allow documented native APIs when needed.
- **Integration/extension package:** allow approved SPIs, annotated with version and integration purpose.
- **Everywhere in application code:** avoid direct references to `org.hibernate.internal.*` and other internal implementations.

In large codebases, import rules can be guarded with static dependency checks such as ArchUnit or build rules with an approved exception list. Avoid blindly banning all `org.hibernate.*` imports if the project has legitimate native API needs.

## 9. Decision Sequence When Needing a New Capability

Suppose a team wants to “control how Hibernate does X.” Walk through these steps in order:

**Step 1 — Define the need in behavioral terms.** For example, “load 20 orders with customer names in one pass” differs from “grab the persister managing the customer attribute.” The first is a business query requirement with reasonable query APIs; the second reaches straight for internals.

**Step 2 — Look for a Jakarta Persistence standard solution.** Can JPQL `JOIN FETCH`, entity graphs, query projections, `AttributeConverter`, `@Version`, or transaction APIs handle it?

**Step 3 — Look for a Hibernate public API.** If the standard falls short, check your version's User Guide/Javadoc for a documented native API solving it.

**Step 4 — Use an SPI only when Hibernate needs to call an extension.** For example, SQL inspection or genuine type-system extension. Verify registration and callback lifecycles.

**Step 5 — If only internal paths remain, revisit the design.** Can the work move to SQL/queries, be handled in the adapter, use official events/hooks, or be recognized as unsupported by Hibernate? If an internal workaround is truly unavoidable, isolate it and treat it as technical debt with a replacement plan rather than letting it leak into the domain.

Illustrative decisions:

| Requirement | Preferred path | Why |
|---|---|---|
| Look up entity by key | `EntityManager.find` | Standard, direct API |
| Filter and paginate entities | JPQL/Criteria, `setMaxResults` and `setFirstResult` | Queries over public contracts |
| Adjust how an association loads | Entity graph or appropriate fetch join | Controls query behavior rather than poking proxies |
| Map a simple value object | `AttributeConverter` | Standard extension point |
| Tune a Hibernate-specific capability | Supported `Session`/`SessionFactory` API | Deliberate use of native capability |
| Inspect SQL before preparing statements | `StatementInspector` | Official extension callback |
| Inspect entity field names | Jakarta Persistence metamodel | No need to read internal persisters |
| Access action queue directly to force SQL order | Redesign transactions, mappings, flushes; check supported APIs | Action queue is an implementation mechanism |

## 10. Managing Risk When Relying on SPIs and Hibernate-Specific APIs

Some systems genuinely need deep integrations. To keep those dependencies maintainable:

### Document Version and Contract Used

Record in technical docs: exact Hibernate version, API/SPI used, Javadoc/User Guide link for that version, and what behavior the extension must guarantee. Do not rely on random examples found from older versions.

### Isolate Dependencies in an Adapter or Integration Module

Types such as `SessionFactoryImplementor`, `Integrator`, or deep bootstrap helpers, if genuinely required, should not appear in business service interfaces. Keep them behind an application-owned contract.

### Treat Version Upgrades as Integration Changes

When upgrading Hibernate, read the release notes and migration guide, checking:

- Jakarta Persistence namespace and supported Java versions.
- API name/signature changes, deprecation/incubating status.
- Extension registration or bootstrap mechanisms.
- Flush behavior, query translation, fetching, type mapping, and dialect changes where relevant.
- Re-running integration tests against the actual database the project uses.

For SPI extensions, the most valuable tests verify **end-to-end behavior**: whether the extension registers, callbacks fire at the right moment, and transactions and SQL remain correct. Avoid tests asserting proxy class names or internal implementations unless genuinely part of product requirements.

### Prefer Supported Observability Channels

If the goal is counting queries, spotting N+1 issues, diagnosing flushes, or inspecting SQL, use logging, Hibernate's published statistics, and JDBC/database observability tools. Reading internal fields of the persistence context directly creates risk without commensurate business value.

## 11. Common Misconceptions

**“Any class declared `public` belongs to the public API.”**  
Incorrect. The `public` modifier governs Java visibility; **API/SPI/internal** describes design intent and support contracts.

**“A package containing `spi` is guaranteed to be permanently stable.”**  
False. SPIs are integration extension points; stability depends on the specific contract, API status, and Hibernate version.

**“Any import of `org.hibernate.*` means using internals.”**  
False. `Session` and many other types are Hibernate native public APIs. Evaluate each type by its documentation and intended purpose.

**“Using Jakarta Persistence means you can swap providers with zero code changes.”**  
Not guaranteed. Standard APIs reduce surface-level coupling, yet SQL dialects, loading behavior, schema generation, query extensions, and provider settings can still differ.

**“Deep customization requires subclassing an internal implementation class.”**  
Usually not. Look first for documented SPIs, extension hooks, converters, interceptors, or public APIs. Subclassing internals can rely on constructors and invariants the framework never promised to preserve.

**“Passing tests on the current version proves internal usage is safe.”**  
Tests only verify one configuration at one point in time. Implementation-coupled code can still break when changing provider wrappers, Hibernate versions, or runtime conditions.

## 12. Situational Summary

Writing business logic to save and find orders? **Start with the Jakarta Persistence API.** Need a Hibernate-published capability absent from the standard? **Use Hibernate's native public API**, isolated in an appropriate adapter. Writing an integration library for Hibernate to invoke during lifecycle/SQL/type-system processing? **Use a documented SPI**, record the version, and test extension behavior. Seeing `SessionImpl`, persisters, or action queues in the debugger? **Treat them as implementation details**, never turning internal mechanics into application contracts.

The API–SPI–internal boundary clarifies responsibility: **the application depends on supported behavioral promises; Hibernate owns the implementation**. Maintaining this boundary lets you harness ORM power while keeping complexity and future upgrade costs under control.
