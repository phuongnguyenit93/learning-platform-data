# Distinguishing Public APIs from Volatile SPIs and Internal APIs

## 1. Why Does Distinguishing APIs Matter When Using Hibernate?

Hibernate ORM provides many classes and interfaces for applications to work with the persistence context, transactions, mappings, SQL generation, events, the type system, and JDBC. Looking from Java code, many classes can be imported, many methods are `public`, and some internal classes even have inviting names like `SessionImpl`, `EntityPersister`, or `JdbcCoordinator`.

However, **being able to call a class does not mean it is an API contract that an application should depend on long-term**.

When upgrading Hibernate from one version to another, an application can encounter:
- Compile errors because a method or class changed packages or signatures.
- `NoSuchMethodError` or `NoClassDefFoundError` when the runtime loads binaries built against a different version.
- Behavioral changes even though the code still compiles.
- Custom integrations breaking because extension points changed.
- Reflection failing because fields, constructors, or internal structures were refactored.
- A feature that previously worked but was never promised as a public contract being removed.

For example, the following code depends on an implementation class:

~~~java
Session session = entityManager.unwrap(Session.class);

SessionImpl implementation = (SessionImpl) session;
// Accessing implementation-specific state...
~~~

`SessionImpl` is an implementation detail of Hibernate. An application usually only needs the public `Session` contract:

~~~java
Session session = entityManager.unwrap(Session.class);
session.flush();
~~~

The second approach still depends on Hibernate rather than only Jakarta Persistence, but it depends on an abstraction published by Hibernate as an API.

This lesson belongs to the **Upgrade and Compatibility** chapter in the *Data Persistence Relational Access ORM Hibernate* module. The goal is to recognize the commitment level of an API, choose the appropriate extension point, and reduce upgrade costs.

### 1.1. Learning Outcomes

After this lesson, you can:

1. Distinguish portable Jakarta Persistence APIs, Hibernate public APIs, SPIs, and internal implementations.
2. Understand why package names, the `public` modifier, and appearing in Javadocs are not enough to conclude an API is stable.
3. Recognize signals such as `@Incubating`, `@Internal`, `@Deprecated`, and version-specific migration notes.
4. Choose public extension points for SQL inspection, events, interceptors, types, and custom functions.
5. Avoid depending on internal classes, reflection, and implementation details.
6. Evaluate source, binary, behavioral, configuration, and database compatibility.
7. Establish a controlled Hibernate upgrade process.
8. Design dependency and integration tests to detect incompatibilities early.

## 2. API, SPI, and Implementation Are Three Different Contract Levels

These terms frequently appear in framework documentation, though not always used uniformly. For Hibernate, they can be understood practically as follows.

### 2.1. API — Application Programming Interface

A **public API** consists of the types and operations that a library intentionally exposes for consumers to use. It defines how an application calls the library without needing to know the concrete implementation.

Hibernate/JPA examples:
- `jakarta.persistence.EntityManager`
- `jakarta.persistence.EntityManagerFactory`
- `jakarta.persistence.Query`
- `org.hibernate.Session`
- `org.hibernate.SessionFactory`
- `org.hibernate.Hibernate`

Applications can call these contracts to persist/find/remove entities, execute queries, flush, clear, or check lazy initialization.

An API is not necessarily portable across ORMs. `EntityManager` is a Jakarta Persistence API; `Session` is a Hibernate-specific public API. Both can be public APIs, yet their **compatibility scopes differ**.

### 2.2. SPI — Service Provider Interface

An SPI is a contract designed to be **implemented by a provider or extension**, or for the framework to call back into an implementation registered by the application.

Examples depending on Hibernate version and extension use case:
- `org.hibernate.integrator.spi.Integrator`
- Certain contracts in `org.hibernate.boot.spi`
- Extension contracts in the event, type, or service infrastructure.

An SPI is typically needed for:
- Registering event listeners.
- Integrating external frameworks/modules.
- Contributing custom types or SQL functions.
- Participating in bootstrap metadata or service lifecycle.

An SPI can be an official extension point, but its stability level **should not be assumed equal to a high-level API**. An SPI is usually closer to internals because it must describe details the framework needs for extensions to work.

Some SPIs are supported by Hibernate under clear compatibility policies; others may change across major versions or carry warning annotations. You must check Javadocs, migration guides, and the status of each contract.

### 2.3. Internal Implementation

An internal implementation is a class or method that serves Hibernate's own internal execution. It is not designed as a contract for external applications.

Common examples in the source tree/packages:
- `org.hibernate.internal.*`
- `org.hibernate.engine.internal.*`
- `org.hibernate.boot.internal.*`
- Implementation classes such as `SessionImpl`, `SessionFactoryImpl`.
- Internal classes coordinating the persistence context, SQL AST, JDBC coordination, or entity persisters.

An internal class may:
- Have a public constructor.
- Implement a public interface.
- Appear in Javadocs.
- Be used by a legacy extension.
- Remain unchanged across several releases.

None of those **automatically turns it into a supported public API**.

### 2.4. Comparison Table

| Level | Primary consumer | Appropriate dependency level | Upgrade risk |
|---|---|---|---|
| Jakarta Persistence API | Java applications using JPA | Very suitable for code needing portability | Per spec/provider support |
| Hibernate public API | Applications intentionally using Hibernate | Suitable when Hibernate-specific behavior is accepted | Per Hibernate compatibility policy |
| Hibernate SPI | Extensions/frameworks integrating with Hibernate | Use when no high-level API meets the need | Requires careful version/migration tracking |
| Internal implementation | Hibernate itself | Avoid direct dependency in application code | High; internal refactors can break code anytime |

### 2.5. There Is No Rule "API = Interface, SPI = Class"

An API can be a class, interface, annotation, or enum. An SPI can also be an interface, abstract class, callback, or service contract.

Examples:
- `Session` is a public API interface.
- `Hibernate` is a public API utility class.
- `@SoftDelete` is a Hibernate-specific annotation.
- `Integrator` is an SPI interface.
- `SessionImpl` is an implementation class.

Consider the **intent and compatibility contract**, not just the Java construct.

## 3. Jakarta Persistence API and Hibernate Public API

### 3.1. Jakarta Persistence API: The Choice for Portability

Types in the `jakarta.persistence` namespace are defined by the Jakarta Persistence specification.

Example:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.LockModeType;
import jakarta.persistence.Persistence;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.Version;
~~~

A service using portable APIs:

~~~java
@Service
public class UserService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public User create(User user) {
        entityManager.persist(user);
        return user;
    }

    @Transactional(readOnly = true)
    public User find(Long id) {
        return entityManager.find(User.class, id);
    }
}
~~~

This code can run across multiple JPA providers if mappings and queries only use features supported by the provider per the spec.

**Portable does not mean every provider performs identically or exposes every extension.** However, the specification creates a better shared contract than calling Hibernate implementation classes directly.

### 3.2. Hibernate Public API: Use When Specific Capabilities Are Needed

Hibernate public APIs live in `org.hibernate` and published related packages. Example:

~~~java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Hibernate;
~~~

You can unwrap from JPA:

~~~java
Session session = entityManager.unwrap(Session.class);

session.flush();
boolean initialized = Hibernate.isInitialized(entity.getChildren());
~~~

This is a reasonable choice when:
- The application chooses Hibernate as its primary provider.
- An API unavailable in Jakarta Persistence is needed.
- Hibernate publishes a suitable contract with documentation/Javadoc.
- The team accepts coupling to the Hibernate version.

You do not need to avoid every `org.hibernate.*` import. The point is to **use the right supported contract**, not ban all provider-specific APIs.

### 3.3. Hibernate Annotations Can Still Be Public APIs

Some Hibernate mapping features are outside Jakarta Persistence but are provided as documented annotations/classes, such as in `org.hibernate.annotations`.

Applications can use them when accepting the portability trade-off. Distinguish:
- Hibernate-specific yet published as an API.
- Hibernate SPI intended for extensions.
- Internal implementation.
- Annotations/classes marked incubating/internal.

The package name `org.hibernate.annotations` does not guarantee every type inside has the same compatibility level. Check each annotation in the Javadoc for the version you use.

### 3.4. Portability and Stability Are Two Separate Questions

| Question | Example |
|---|---|
| Is it portable across JPA providers? | `EntityManager` and spec-compliant JPQL |
| Is it a Hibernate public API? | `Session` |
| Is it an SPI? | `Integrator` |
| Is it marked experimental/internal? | Types with `@Incubating` or `@Internal` |
| Is it stable across major versions? | Must check the specific contract/version policy |

A Hibernate-specific API can still be stable within Hibernate's scope. A specification feature can also change when upgrading the Jakarta Persistence major version. Do not equate portability with stability.

## 4. Identifying Packages and Types with Different Risk Levels

### 4.1. Root Package org.hibernate

Many key public APIs live directly under `org.hibernate`, such as `Session`, `SessionFactory`, `Hibernate`, `Interceptor`, and `Transaction`.

This is usually a good starting point when you need a Hibernate-specific API.

However, **do not apply a rule like "in root means definitely stable"**. Status annotations, Javadocs, and version-specific documentation still matter.

### 4.2. Package org.hibernate.boot

Public bootstrap APIs help construct metadata, registries, and `SessionFactory`.

Examples:
- `org.hibernate.boot.MetadataSources`
- `org.hibernate.boot.Metadata`
- `org.hibernate.boot.registry.StandardServiceRegistryBuilder`

Applications that bootstrap Hibernate themselves can use these per official documentation. Subpackages `*.spi` or `*.internal` must be evaluated separately.

### 4.3. Package org.hibernate.boot.spi

This contains contracts intended for service providers/integrations. Some extension points are intentionally SPIs; do not interpret `spi` as "never use".

When depending on one:
- Clarify why an SPI is needed instead of a high-level public API.
- Read the type's Javadoc and migration notes.
- Check stability annotations.
- Keep integration tests for bootstrap.
- Assess porting cost when the Hibernate major version changes.

### 4.4. Package org.hibernate.engine.spi

Important contracts for advanced integrations appear here, though this area is also close to engine internals.

Types like `SharedSessionContractImplementor`, `SessionFactoryImplementor`, `PersistenceContext`, or `EntityEntry` often appear in advanced integrations and Hibernate internals.

Do not simply see `public interface` and use it in every service/repository. Ask:
- Is this an extension contract required by docs, or an exposed internal type?
- Is there a higher-level API?
- Is it marked with `@Incubating`/`@Internal`?
- Does Hibernate guarantee compatibility for this use case?

### 4.5. Packages Containing internal

Packages such as `org.hibernate.internal`, `org.hibernate.engine.internal`, and `org.hibernate.boot.internal` are strong signals not to depend on them directly.

Example:

~~~java
// Do not build application code on this implementation:
import org.hibernate.internal.SessionImpl;
~~~

Replace with the public contract:

~~~java
Session session = entityManager.unwrap(Session.class);
~~~

### 4.6. Packages That Can Be Confusing

| Package/type | Initial assessment | Action needed |
|---|---|---|
| `jakarta.persistence.*` | Specification API | Follow Jakarta Persistence version/provider support |
| `org.hibernate.Session` | Hibernate public API | Read Javadoc for your Hibernate version |
| `org.hibernate.annotations.*` | Hibernate-specific extension API | Check each type/annotation individually |
| `org.hibernate.boot.*` | Bootstrap API and related types | Distinguish main package from `.spi`/`.internal` |
| `org.hibernate.*.spi` | SPI/extension contracts | Read compatibility notes and stability level |
| `org.hibernate.engine.spi.*` | Advanced engine-facing contracts | Use cautiously; look for higher-level APIs |
| `org.hibernate.*.internal.*` | Implementation detail | Avoid dependency |
| `org.hibernate.testing.*` | Hibernate testing infrastructure | Do not assume it is an application runtime API |

This is a heuristic for starting an investigation, not a substitute for per-class documentation.

## 5. The public Modifier Does Not Mean a Public Contract

The Java compiler checks language-level accessibility only. It does not know whether Hibernate commits to keeping a class stable across releases.

Example:

~~~java
public class SessionImpl implements Session {
    // Implementation details...
}
~~~

A class may be `public` to:
- Allow access by other frameworks/modules in the same distribution.
- Support internal serialization/reflection.
- Serve as an implementation of an interface.
- Serve specialized integrations.

That does not mean external applications should instantiate or cast to that class.

### 5.1. Why Do Implementation Classes Need to Be public?

A large framework has many modules, package boundaries, and service loading. Java visibility is not the sole mechanism for expressing support contracts. A type may technically need to be `public` while remaining an implementation detail according to the documentation.

### 5.2. Interfaces Are Not Automatically Stable Either

An interface in `*.spi` may be implemented by an application, yet Hibernate can still adjust the SPI across versions or per annotation status.

Do not deduce:
- interface ⇒ stable API.
- `public` ⇒ supported.
- `final` ⇒ stable.
- Has Javadoc ⇒ public compatibility guarantee.

Read the contract and version notes.

## 6. Status Annotations and Documentation to Read

### 6.1. @Incubating

Hibernate uses `@Incubating` to mark an API/feature that is under development and subject to change. This signals you should be more cautious than with a stabilized API.

When encountering a type or method with this annotation:
- Check the Javadoc notes on compatibility.
- Identify the first release that introduced the feature.
- Check migration guides/release notes in subsequent versions.
- Avoid exposing that type through your application's public interfaces if unnecessary.
- Write dedicated tests for integrations relying on the feature.
- Estimate replacement cost before adopting it into long-lived foundations.

Do not assume `@Incubating` means "unusable". It means **do not rely on the same stability expectations as an established supported API**.

### 6.2. @Internal

If a type/method is marked `@Internal`, it is a strong indication that it is meant for Hibernate internals or is not a contract for application code.

Illustrative example:

~~~java
// Pseudocode: type/method marked internal by documentation.
@Internal
public class SomeEngineHelper {
}
~~~

Do not build an extension by accessing it simply because the compiler allows it. Look for an alternative public API/SPI or consult maintainers if a use case truly needs an internal hook.

### 6.3. @Deprecated

`@Deprecated` indicates the API is discouraged from use. Still, you must read:
- What is the recommended replacement API?
- Which version introduced the deprecation?
- Is `forRemoval=true` set?
- What is the planned or actual removal version?
- Are there behavioral differences when switching to the replacement?

Java example:

~~~java
@Deprecated(since = "6.x", forRemoval = true)
public void oldOperation() {
}
~~~

This only illustrates how Java expresses deprecation; it does not claim a specific Hibernate method carries that exact annotation/version.

**Do not delete deprecated code mechanically** if the replacement has different semantics. Transitions must include behavior tests.

### 6.4. Javadoc and Migration Guides Matter More Than Names

When deciding to depend on a type:
1. Open the Javadoc for the exact Hibernate version.
2. Read the class-level and method-level notes.
3. Check the package summary.
4. Check annotations.
5. Find migration guides from the current version to the target version.
6. Check release notes for changes or deprecations of the feature.
7. Check how official examples use that API.

Do not read only the `current` documentation page and apply it to a project running an older Hibernate version.

### 6.5. Incubating and Deprecated Can Coexist

A new replacement API may be incubating while the old API is already deprecated. In that case, evaluate the trade-off:
- Use the old deprecated API temporarily with a migration plan.
- Use the new incubating API and accept changes in a later release.
- Choose another, more stable extension point.
- Move the logic to the application layer to avoid depending on either.

Record the decision in a code/architecture note so future upgrades know why the dependency exists.

## 7. Choose Public Extension Points Instead of Internal Hooks

When customizing Hibernate, the first step is identifying **the event or behavior to extend**. Then find the documented extension point.

### 7.1. Jakarta Persistence Lifecycle Callbacks

For simple entity lifecycle logic, JPA callbacks are usually portable:

~~~java
@Entity
@EntityListeners(UserAuditListener.class)
public class User {

    @Id
    private Long id;

    @PrePersist
    void beforeInsert() {
        // Prepare simple state before persist.
    }

    @PreUpdate
    void beforeUpdate() {
        // Prepare simple state before update.
    }
}
~~~

Or a listener class:

~~~java
public class UserAuditListener {

    @PrePersist
    public void beforeInsert(User user) {
        user.setCreatedAt(Instant.now());
    }
}
~~~

Callbacks are not suitable for all side effects:
- Do not send emails/HTTP requests directly inside a callback.
- Bulk JPQL/native DML does not invoke per-entity callbacks like entity lifecycle operations do.
- Ordering/cascade semantics must follow the JPA specification.
- If an after-commit event is needed, use a transaction-aware event/outbox pattern.

### 7.2. Hibernate Interceptor

`org.hibernate.Interceptor` is a Hibernate-specific extension API for callbacks/inspection related to entity state and lifecycle.

Conceptual example:

~~~java
public class AuditInterceptor implements Interceptor {

    @Override
    public boolean onFlushDirty(
            Object entity,
            Object id,
            Object[] currentState,
            Object[] previousState,
            String[] propertyNames,
            Type[] types) {
        // Inspect/change state per the version's contract.
        return false;
    }
}
~~~

This is illustrative code, not a copy-paste template for all Hibernate versions: signatures and method overloads can change. Read the Javadoc for your exact version before implementing.

`Interceptor` is useful when logic must observe many entity operations at the Hibernate layer, but:
- It is Hibernate-specific.
- It can affect many entities across `SessionFactory`/session scope depending on registration.
- You need to understand thread safety and state sharing.
- It is not a replacement for DB constraints.
- Do not assume it runs for bulk/native DML like entity dirty checking.

### 7.3. Event System and Integrator SPI

Hibernate has an event infrastructure to register listeners for operations such as load, persist, delete, flush, or collection events.

In advanced integrations, the `Integrator` SPI can be used during bootstrap to register listeners/services. This is an extension point for framework/module integration, not an invitation to access every internal registry.

When using it:
- Confirm the event type/listener contract in your Hibernate version.
- Check listener ordering and registration.
- Do not rely on undocumented invocation order.
- Do not store mutable request state in a singleton listener.
- Check whether bulk DML/native SQL bypasses the event path.
- Write integration tests for both lifecycle and transaction behavior.

If the use case is just `@PrePersist` or an application domain event, do not pull in the entire SPI event system unnecessarily.

### 7.4. StatementInspector for SQL Inspection

`org.hibernate.resource.jdbc.spi.StatementInspector` is an extension contract to inspect the SQL statement string prepared by Hibernate.

~~~java
import org.hibernate.resource.jdbc.spi.StatementInspector;

public class SqlTaggingInspector implements StatementInspector {

    @Override
    public String inspect(String sql) {
        // Can record fingerprints or return adjusted SQL
        // according to supported use cases.
        return sql;
    }
}
~~~

It can be registered via the corresponding Hibernate configuration, for example:

~~~properties
hibernate.session_factory.statement_inspector=com.example.SqlTaggingInspector
~~~

Notes:
- The inspector receives the SQL text, not all bound parameter values.
- Do not use it as a security firewall or row-level authorization.
- Do not assume it counts network round trips.
- Keep the implementation thread-safe if the instance is shared.
- Avoid logging raw SQL with literals/PII or modifying SQL with unsafe regex.

### 7.5. TypeContributor/UserType for Custom Type Mapping

When custom data type mapping is needed, Hibernate provides type extension contracts such as `UserType` or `TypeContributor` depending on the version.

Before implementing:
- Check if Hibernate already has a suitable built-in mapping.
- Check if a Jakarta Persistence `AttributeConverter` is sufficient.
- Read the type system/migration notes for the exact major version.
- Test JDBC binding, extraction, null handling, `equals`/`hashCode`, and schema validation.
- Check behavior with native queries, caching, and dirty checking.

If you are only converting a value object to/from a scalar database column, `AttributeConverter` is usually simpler and more portable than a custom Hibernate type.

### 7.6. FunctionContributor for SQL Functions

When contributing an SQL function for HQL/JPQL translation, Hibernate 6 provides extension contracts for function registration such as `FunctionContributor` in supported versions.

Before using:
- Check if the function already exists in the Dialect.
- Determine if the function is portable or DB-specific.
- Register via the bootstrap/`ServiceLoader` mechanism documented for your version.
- Test generated SQL on a real database.
- Monitor API changes across Hibernate major versions.

Do not manipulate the internal SQL AST/function registry via reflection if a suitable contributor contract exists.

### 7.7. Extension Selection Table

| Need | Option to consider first |
|---|---|
| Portable entity callback | JPA lifecycle callbacks / `EntityListener` |
| Domain side effect after commit | Spring transaction event or transactional outbox |
| SQL inspection/tagging | `StatementInspector` |
| Entity state callbacks in Hibernate | `Interceptor` |
| Hibernate event listener integration | Event system / `Integrator` SPI |
| Simple value conversion | JPA `AttributeConverter` |
| Custom Hibernate JDBC type | Version's public type extension contracts |
| Custom HQL SQL function | `FunctionContributor` or documented Dialect API |
| Reading internal Session state | Look for public `Session`/JPA API first; use SPI only when integration truly requires it |
| Changing internal SQL executor | Do not depend on internals; check official extensions or redesign |

## 8. Example: Replacing an Internal Cast with a Public Contract

### 8.1. Reading Entity State

Avoid:

~~~java
SessionImpl session = (SessionImpl) entityManager.unwrap(Session.class);
PersistenceContext context = session.getPersistenceContext();
// Relying on internal entity entries...
~~~

Prefer:
- Use JPA `PersistenceUnitUtil.isLoaded(...)` when only checking load state per JPA.
- Use `Hibernate.isInitialized(...)` when a Hibernate lazy-state check is needed.
- Use `EntityManager.contains(entity)` if the question is whether the entity is managed.
- Use `EntityManager.find`/`getReference` per the needed contract.
- Use queries/projections instead of reading the internal persistence context.

### 8.2. Checking If an Entity Is Managed

~~~java
boolean managed = entityManager.contains(user);
~~~

You do not need an internal `EntityEntry` just to answer this simple question.

### 8.3. Flush and Clear

Use the contract:

~~~java
entityManager.flush();
entityManager.clear();
~~~

or the Hibernate `Session` public API when provider-specific behavior is required. Do not call `ActionQueue` or the persistence context implementation directly to force Hibernate to run pending operations.

### 8.4. Lazy Initialization

Use:

~~~java
boolean loaded = Persistence.getPersistenceUtil()
    .isLoaded(order, "items");
~~~

or:

~~~java
boolean loaded = Hibernate.isInitialized(order.getItems());
~~~

Do not read internal proxy initializer fields via reflection. Proxy/enhancement implementations can change without changing the public loading contract.

### 8.5. Obtaining a JDBC Connection

When you need to execute JDBC work within a Hibernate context, look at the public `Session.doWork(...)`/`doReturningWork(...)`:

~~~java
Session session = entityManager.unwrap(Session.class);

session.doWork(connection -> {
    try (PreparedStatement ps =
            connection.prepareStatement("select 1");
         ResultSet rs = ps.executeQuery()) {
        while (rs.next()) {
            // ...
        }
    }
});
~~~

Do not grab `JdbcCoordinator`, a connection provider implementation, or an internal logical connection just to execute SQL. `doWork` lets Hibernate coordinate work on the appropriate connection per the `Session` contract.

## 9. Signs That Code Depends on Internal APIs

### 9.1. Importing Implementation Classes

~~~java
import org.hibernate.internal.SessionImpl;
import org.hibernate.engine.internal.StatefulPersistenceContext;
~~~

This is a sign to review. Look for a public `Session`/JPA operation or documented SPI.

### 9.2. Casting from Interface to Implementation

~~~java
Session session = entityManager.unwrap(Session.class);
SessionImpl impl = (SessionImpl) session;
~~~

The code is tightly bound to a concrete implementation class. If Hibernate changes the implementation, proxy/wrapper, or `Session` implementation, the cast can fail.

### 9.3. Reflecting into Private Fields/Methods

~~~java
Field field = someHibernateObject.getClass()
    .getDeclaredField("persistenceContext");

field.setAccessible(true);
Object value = field.get(someHibernateObject);
~~~

Risks:
- The field can be renamed/removed.
- The class hierarchy can change.
- Java module/access rules can block reflection.
- Runtime hardening/native image can restrict reflective access.
- Reflection breaks abstraction and is hard to debug.
- A field may not keep the same semantics across versions.

Reflection is not an extension point simply because access succeeds.

### 9.4. Subclassing Internal Implementations

~~~java
class CustomSession extends SessionImpl {
    // Override internal methods...
}
~~~

This is very high coupling:
- Constructors can change.
- Internal invariants can change.
- Overridden hooks may no longer be invoked.
- The internal call graph changes.
- Binary linkage may still succeed while behavior breaks.

Look for an appropriate interceptor/listener/SPI instead of subclassing an implementation.

### 9.5. Relying on Internal SQL or Generated Aliases

For example, test/application code depending on:
- Hibernate-generated aliases like `purchaseor0_`.
- Exact SQL strings with internal whitespace/column ordering.
- Provider-generated temp table/column names.
- Internal identifier generator state.
- Unpublished entity persister metadata.

Those details can change across patch/minor/major releases or by dialect. If the goal is testing behavior, assert results/database state; assert SQL shape only when specifically intentional and isolated by version.

## 10. Compatibility Has Multiple Dimensions

An application can compile cleanly after upgrading Hibernate yet still be behaviorally incompatible.

### 10.1. Source Compatibility

Source compatibility is whether code still compiles against the new API version.

Examples:
- A method is renamed.
- Parameter types change.
- A package/class moves.
- Generic signatures change.
- Deprecated APIs are removed.

The compiler catches many of these if the dependency version is actually updated.

### 10.2. Binary Compatibility

Binary compatibility concerns whether compiled bytecode can link against the new library.

Common errors:
- `NoSuchMethodError`
- `NoSuchFieldError`
- `AbstractMethodError`
- `NoClassDefFoundError`
- `IncompatibleClassChangeError`

For example, the app compiled against Hibernate version A, but the runtime classpath loads version B due to a dependency conflict. Source code compiles on the build machine, yet production loads a different artifact.

### 10.3. Behavioral Compatibility

Code still compiles and loads, but behavior changes:
- Auto-flush timing.
- Lazy/eager fetching behavior.
- Generated SQL or bind parameter types.
- Query result handling.
- Exception type/timing.
- Identifier generation.
- Locking/transaction behavior.
- Dirty checking and type equality semantics.

This is why integration tests must run after upgrading.

### 10.4. Configuration Compatibility

Properties can:
- Be renamed.
- Be deprecated.
- Change defaults.
- Change namespaces.
- No longer be read in the new version.
- Be overridden by Boot auto-configuration.

Do not check only Java imports; check `hibernate.*`, Spring Boot properties, dialect config, naming strategies, cache, and connection settings.

### 10.5. Schema/Database Compatibility

A Hibernate upgrade can affect:
- Dialect selection.
- DDL generation.
- Type mappings.
- Sequence/identity handling.
- Index/constraint DDL.
- SQL function rendering.
- Pagination/locking syntax.
- Migration behavior.

Production schemas should be managed by migrations. Do not let Hibernate modify the production schema automatically when you only intend to upgrade the ORM library.

### 10.6. Integration Compatibility

Other components may depend on Hibernate:
- Spring ORM/Boot.
- Hibernate Envers.
- Hibernate Search.
- Connection pool.
- Cache provider.
- Bytecode enhancement plugin.
- Custom Integrator/Interceptor.
- Observability/tracing agent.

Upgrade the appropriate version matrix; do not bump `hibernate-core` alone and hope all extensions are compatible.

### 10.7. Summary Table

| Compatibility | Question | How to detect |
|---|---|---|
| Source | Does the code still compile? | Compile/build |
| Binary | Does runtime bytecode link properly? | Runtime smoke test, dependency tree |
| Behavioral | Did SQL/transactions/fetches change? | Integration/regression tests |
| Configuration | Are properties/defaults still right? | Config audit, startup logs |
| Schema | Are DDL/types/indexes still right? | Migrations and DB tests |
| Integration | Are Spring/extensions/caches compatible? | Version matrix, context tests |
| Performance | Did query counts/plans/latency change? | Baseline benchmark/APM |

## 11. Why Do Major Version Upgrades Easily Expose Internal Dependencies?

A major release is typically when a library may change public APIs per its migration policy and refactor internal implementations more aggressively.

Hibernate ORM has undergone major changes across major generations, for example:
- Migrating the Jakarta Persistence ecosystem from `javax.persistence` to `jakarta.persistence` in the Hibernate 6 generation.
- Changing the type system and SQL generation architecture.
- Changing APIs/mappings/deprecations across versions.
- Adjusting Dialect and integration contracts.

If an application depends on `Session`/JPA public contracts, migration may require bounded edits. If an application directly reads `EntityPersister`, `PersistenceContext` internals, or `SessionImpl` fields, an internal refactor can break packages across the codebase.

**Internal does not mean guaranteed to change in every release; it means the application should not rely on a stability promise unless documentation explicitly states one.**

## 12. Controlled Hibernate Upgrade Process

### 12.1. Step 1 — Record the Baseline

Before changing versions:
- Current Hibernate ORM version.
- Jakarta Persistence version.
- Spring Boot/Spring Framework version.
- Database engine/version.
- JDBC driver.
- Cache/Envers/Search/extensions.
- Bytecode enhancement plugin.
- Custom types, listeners, interceptors, integrators.
- Current migration version.
- Query/performance baseline.
- Passing integration tests.

Save the dependency tree/lockfile and test reports for comparison.

### 12.2. Step 2 — Read Migration Guides Across Each Major

Read:
- Release notes for every major/minor traversed.
- Migration guides.
- Deprecation/removal notes.
- Javadocs of the target version.
- Compatibility notes of the Spring Boot/platform BOM.
- Notes for the database dialect and extension modules.

Do not skip intermediate breaking changes merely because the latest target version compiles.

### 12.3. Step 3 — Find All Internal Imports

Search the repository for:

~~~text
org.hibernate.internal
org.hibernate.engine.internal
org.hibernate.boot.internal
SessionImpl
SessionFactoryImpl
PersistenceContext
EntityPersister
JdbcCoordinator
~~~

This list is a starting point for review, not every occurrence has to be deleted: a custom extension might be documented as requiring an SPI type. Classify each dependency:
- Public API.
- Documented SPI.
- Incubating/deprecated.
- Internal/reflective.
- Present only in test code.

### 12.4. Step 4 — Find Reflection and Assumptions

Search for:
- `getDeclaredField`
- `getDeclaredMethod`
- `setAccessible`
- Casts on `unwrap(...).getClass()`
- Class-name strings in configuration.
- `META-INF/services` registrations.
- Custom dialects/interceptors/listeners.
- SQL assertions hard-coding aliases.

Check XML/configuration/`ServiceLoader` files as well, not only Java imports.

### 12.5. Step 5 — Find Replacement Contracts

For each unstable dependency:
1. Identify the exact use case.
2. Look for a higher-level API.
3. Read the Hibernate extension guide.
4. Check for an equivalent SPI.
5. Identify behavioral differences.
6. Write tests before replacing.
7. Keep an implementation adapter to bound coupling.

Do not replace `SessionImpl` with another SPI just to make it compile; replace it with the API matching the actual need.

### 12.6. Step 6 — Upgrade Dependencies Consistently

If using Spring Boot, let the Boot BOM manage the Hibernate version unless there is a verified compatibility reason to override.

Do not mix:
- `hibernate-core` version A.
- `hibernate-envers` version B.
- `hibernate-spatial` version C.
- An integration module built for a different major version.

Inspect dependency insight/tree to verify runtime does not load multiple versions or a version different from the compile classpath.

### 12.7. Step 7 — Run Build and Integration Tests

A reasonable order:
1. Compile main/test sources.
2. Run unit tests.
3. Boot the Spring `ApplicationContext`.
4. Run JPA repository tests.
5. Run database-specific Testcontainers tests.
6. Run migration tests on an empty database.
7. Run transaction/locking/concurrency tests.
8. Compare SQL/query counts and performance baseline.
9. Inspect warning/deprecation logs.

If tests only run on H2 while production uses PostgreSQL, that is insufficient to prove dialect-specific behavior.

### 12.8. Step 8 — Roll Out and Observe

In staging/canary environments:
- Watch startup warnings and SQL errors.
- Monitor connection pool, lock waits, and deadlocks.
- Compare query fingerprints and p95/p99.
- Monitor optimistic lock failures.
- Check cache behavior.
- Confirm migrations/schema are right.
- Have a rollback plan compatible with the schema and application versions.

## 13. Structuring Code to Limit Hibernate Coupling

### 13.1. Place Provider-Specific Code Behind an Adapter

Instead of letting the entire domain/application depend on Hibernate:

~~~text
application/
  service/
  domain/

persistence/
  jpa/
    UserRepositoryAdapter.java
    HibernateSessionAdapter.java
    HibernateSqlInspector.java
~~~

Example:

~~~java
public interface PersistenceOperations {
    void flush();
    boolean isInitialized(Object association);
}
~~~

Hibernate implementation:

~~~java
@Component
public class HibernatePersistenceOperations
        implements PersistenceOperations {

    private final EntityManager entityManager;

    public HibernatePersistenceOperations(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    public void flush() {
        entityManager.flush();
    }

    @Override
    public boolean isInitialized(Object association) {
        return Hibernate.isInitialized(association);
    }
}
~~~

This example shows coupling grouped inside a persistence adapter. You do not need an abstraction for every Hibernate method; create one when it protects a valuable boundary or when provider portability is truly a requirement.

### 13.2. Do Not Wrap All of JPA/Hibernate into a Custom Framework

Another anti-pattern is creating dozens of wrappers for every `EntityManager` method. This:
- Obscures standard semantics.
- Creates a hard-to-understand internal API.
- Increases boilerplate.
- Does not actually reduce coupling if the wrappers expose Hibernate types directly.

Keep standard JPA APIs directly in the persistence layer when sufficient; isolate only significant extension/provider-specific logic.

### 13.3. Do Not Expose Hibernate SPIs in Domain APIs

Avoid application public method signatures like:

~~~java
public void process(SessionFactoryImplementor factory) {
    // ...
}
~~~

A domain/service API should not force consumers to know internal SPI types. Place the integration in an infrastructure module or use an application-owned interface with a small contract.

### 13.4. Version-Specific Adapters

If an SPI is mandatory and may change across Hibernate majors, isolate it:

~~~text
hibernate-integration/
  v6/
    Hibernate6Integrator.java
    Hibernate6EventRegistration.java
  application/
    DomainEventPublisher.java
~~~

Creating a `v6` module is not necessary for every application; the idea is keeping version-specific changes in one place rather than scattered across the codebase.

## 14. Dependency Management and Classpath Hygiene

### 14.1. Let the Platform BOM Manage Versions

Spring Boot normally provides dependency management for Hibernate. If the app uses Boot, prefer the version supported by the Boot release train.

If an override is necessary:
- Confirm the Boot version supports the target Hibernate.
- Confirm the JPA API version.
- Align all Hibernate modules.
- Check transitive dependencies.
- Run the full integration suite.
- Record the reason and review date.

### 14.2. Inspect the Dependency Tree

Gradle:

~~~bash
./gradlew dependencyInsight --dependency hibernate-core --configuration runtimeClasspath
./gradlew dependencies --configuration testRuntimeClasspath
~~~

Maven:

~~~bash
mvn dependency:tree -Dincludes=org.hibernate
~~~

Look for:
- Two versions of the same group/artifact.
- Forced/strictly pinned dependencies.
- Runtime version differing from compile version.
- Incompatible extension modules.
- Leftover Hibernate 5 artifacts in a Hibernate 6/7 application.

### 14.3. Do Not Accidentally Compile Against Implementation Artifacts

If the application imports an internal class, the `hibernate-core` compile dependency makes the class accessible; the compiler does not warn that it is an unsupported contract.

Safeguards include:
- Code review rules for `org.hibernate.*.internal`.
- Static analysis/import allowlists.
- ArchUnit rules preventing application/domain modules from depending on internal packages.
- CI dependency/source scans.
- ADRs documenting permitted SPIs.

### 14.4. ArchUnit Rule Example

~~~java
@AnalyzeClasses(packages = "com.example")
class HibernateBoundaryTest {

    @ArchTest
    static final ArchRule noHibernateInternals =
        noClasses()
            .should().dependOnClassesThat()
            .resideInAnyPackage(
                "org.hibernate..internal.."
            );
}
~~~

This rule illustrates preventing dependencies on packages with an `internal` segment. You may need to adjust the package pattern/allowlist depending on your ArchUnit version and project. If an integration module is allowed to use an SPI, create a separate rule rather than banning all `org.hibernate.*`.

## 15. When Is Depending on an SPI Acceptable?

Not every SPI dependency is wrong. A framework integration may need to register an event listener or custom service that no high-level public API satisfies.

Use an SPI when:
- There is a concrete use case, not merely because the SPI "lets you do more".
- Hibernate documentation or the extension guide specifies the contract.
- No simpler public API exists.
- The team understands lifecycle, thread-safety, ordering, and transaction semantics.
- Tests run against supported Hibernate versions.
- There is an owner tracking migration guides.
- There is an adapter/isolated module for changes during upgrades.
- There is a plan if the SPI is deprecated or changed.

### 15.1. Cost Assessment Before Choosing an SPI

| Question | If the answer is "no" |
|---|---|
| Is there official documentation for this extension point? | Find another approach or confirm with maintainers |
| Does a higher-level API satisfy the need? | Avoid the SPI if unnecessary |
| Are there tests on the target DB/Hibernate? | Not enough evidence to deploy |
| Is there an upgrade owner? | Risk of the dependency being forgotten |
| Can the implementation be isolated? | Refactoring may spread widely |
| Are thread/lifecycle semantics known? | Not ready for global extension registration |

### 15.2. What If an Internal API Is Unavoidable?

This is an exception case, for example when an integration lacks an official hook. Before deciding:
- Check official issues/discussions or ask maintainers.
- Document the internal type/version in an ADR.
- Pin the specific Hibernate version.
- Add integration tests guarding the behavior.
- Use controlled reflection only when no alternative exists and you understand Java module/security implications.
- Place the adapter in a separate module.
- Define which upgrade version will trigger a re-review.
- Do not treat a passing build today as a support guarantee from Hibernate.

This is **intentionally accepted technical debt**, requiring an owner and a review deadline.

## 16. Case Study: Hibernate 5 → 6 and javax → jakarta

A major example of compatibility is migrating from the legacy Hibernate generation using Java EE/JPA namespaces to the Jakarta namespace.

### 16.1. Package Imports Change

Before:

~~~java
import javax.persistence.Entity;
import javax.persistence.EntityManager;
import javax.persistence.ManyToOne;
~~~

After:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.EntityManager;
import jakarta.persistence.ManyToOne;
~~~

This is not only an import rename; dependencies and ecosystem integrations must move together to Jakarta-compatible versions.

### 16.2. Cannot Mix Both Persistence APIs

If an entity uses `javax.persistence.Entity` while the target Hibernate version expects `jakarta.persistence.Entity`, the old annotation is not the equivalent annotation the provider looks for.

Check:
- Imports in main/test sources.
- Leftover `javax.persistence` dependencies.
- XML mapping namespaces.
- Custom annotations/listeners.
- Test libraries and code generation.
- Spring Boot version.

### 16.3. Hibernate 6 Changes More Than the Namespace

Major changes also include:
- Type system and JDBC type handling.
- Query/SQL generation.
- Dialect behavior.
- Custom type extensions.
- Deprecated API removals.
- Native SQL and result mapping behavior.

Do not treat search-and-replace namespace conversion as a completed migration. Run integration tests on a real DB, especially for native queries, custom types, identifier generation, and schemas.

### 16.4. Custom Types/SPIs Need Separate Review

Code using `UserType`, `BasicType`, `TypeContributor`, `Dialect`, or internal type registries may require version-specific migration. Do not copy an old implementation and just change imports. Read the migration guide on the type system and corresponding examples for the target version.

## 17. API Stability and SemVer: Do Not Over-Infer

A library may use semantic versioning, its own versioning policy, or multiple modules with different release cadences. Do not apply generic SemVer rules without reading Hibernate's policy.

Things to check:
- Hibernate ORM's versioning scheme.
- Public API compatibility policy.
- SPI compatibility notes.
- Major/minor release notes.
- Supported Jakarta Persistence version.
- Module compatibility matrix.
- JDK baseline.
- Deprecated/removed APIs.

**Staying within the same major version does not guarantee every internal implementation remains unchanged.** Conversely, a public API may be supported across multiple major versions per policy while still having deprecations to address.

Do not promise "public APIs never change"; rely on the concrete compatibility policy and release notes.

## 18. Testing Strategy to Catch Compatibility Problems

### 18.1. Compile Tests

Catches:
- Removed imports.
- Changed method signatures.
- Deprecated API warnings if compiler warnings are enabled.
- Type incompatibilities.

Does not catch behavioral differences.

### 18.2. Context/Bootstrap Tests

Boot the Spring `ApplicationContext`/`SessionFactory` to catch:
- Failed SPI registration.
- Service loading unable to find a class.
- Incorrect dialect/bootstrap configuration.
- Type contributor/interceptor initialization failures.
- Dependency linkage errors.

### 18.3. Database Integration Tests

Use Testcontainers with the production database engine to check:
- Migrations.
- SQL generation.
- Native queries.
- Constraints/indexes.
- Flush/commit.
- Locking/isolation.
- Lazy/eager fetching.
- Custom types/functions.

### 18.4. Regression Tests for Extension Points

If there is a listener/interceptor/`Integrator`:
- Assert it is registered exactly once.
- Assert events fire in the right cases.
- Assert bulk DML/native SQL behavior per design.
- Assert transaction rollbacks do not produce invalid side effects.
- Assert listener thread safety/tenant isolation.
- Assert bootstrap and shutdown cleanup.

### 18.5. Performance Baseline

An API may keep working while query counts or execution plans change. Monitor:
- SQL fingerprints.
- `SELECT`/`UPDATE` counts.
- JDBC batches.
- Entity/collection fetches.
- p95/p99 latency.
- DB CPU/locks.
- Heap and persistence context size.

Do not compare only the runtime of a single test on a laptop; use a representative dataset and environment.

## 19. Troubleshooting When Upgrading Hibernate

| Symptom | Possible cause | Investigation direction |
|---|---|---|
| `cannot find symbol` | Public API changed/removed or wrong dependency | Javadocs, migration guide, compile classpath |
| `NoSuchMethodError` | Runtime artifact version differs from compile version | Dependency tree/runtime classpath |
| `NoClassDefFoundError` | Missing module or class moved packages | Align Hibernate modules and integrations |
| `ClassCastException: SessionImpl` | Code casts to concrete implementation | Use `Session` contract or adapter |
| `IllegalAccessException` during reflection | Java module/security or field access changed | Remove internal reflection, use extension point |
| `Integrator` not loaded | `ServiceLoader`/config/registration changed | Check SPI docs and `META-INF/services` |
| Listener does not run | Event type/order/registration changed or code uses bulk DML | Check event lifecycle and query path |
| Custom `Type` fails to compile | Type system/API changed | Migration guide and target-version extension examples |
| Different SQL than before | Dialect/query translation/version behavior | Log SQL, DB integration test, release notes |
| Native query mapping error | Result mapping/type inference changed | Explicit mapping, test on real DB |
| Lazy behavior differs | Fetch plan/proxy/enhancement change | Integration tests and SQL traces |
| Flush timing differs | Flush mode/query spaces/provider behavior | Test transaction boundaries and SQL order |
| Schema validation fails | Mapping/DDL type differs | Migration/schema diff; do not auto-update production |
| Spring context fails to start | Boot/Hibernate version matrix mismatch | Use compatible Boot BOM |
| Envers/Search incompatible | Different extension module version | Align module release train |
| New deprecation warning | API being replaced | Find replacement, plan migration |
| `@Incubating` API disappears | Feature lacked stability guarantee | Replace with stable API or update adapter |
| Query count increases | Fetch strategy/SQL generation changed | JDBC trace, fetch plan, regression budget |
| Performance drops despite passing tests | Plan/row volume/lock behavior changed | `EXPLAIN`, DB telemetry, benchmark |
| Remaining internal package imports | Application coupled to implementation | Source scan/ArchUnit rule |
| Tests pass on H2, fail on PostgreSQL | Dialect/constraint semantics differ | Testcontainers with production DB |

## 20. Checklist for Evaluating an API Before Depending on It

Before importing or implementing a Hibernate type, ask:

1. Does it belong to Jakarta Persistence or is it Hibernate-specific?
2. Does the Javadoc call it a public API, an extension point, or internal?
3. Does the package contain `.spi` or `.internal`?
4. Are there `@Incubating`, `@Internal`, `@Deprecated`, or migration notes?
5. Is there a higher-level public API that meets the use case?
6. Is it used in the Hibernate documentation's extension guide?
7. What does the current version's compatibility policy say?
8. Is the API exposed in domain/application interfaces?
9. Can it be isolated inside an adapter/module?
10. Are there integration tests running against the target Hibernate/DB version?
11. Have thread safety, lifecycle, and transaction semantics been checked?
12. Who is responsible for tracking release notes and upgrades?

## 21. Practice Exercises

### Exercise 1 — Does public Mean Supported API?

A `public` class in `org.hibernate.internal` can be imported.

**Question:** Should it be used in a repository?

**Answer:** By default, no. `public` is only Java accessibility; the package and compatibility contract show it is an implementation detail.

### Exercise 2 — API or SPI?

`Session` is an interface that applications call to operate on a Hibernate Session.

**Answer:** Hibernate public API.

### Exercise 3 — Jakarta or Hibernate-Specific?

`EntityManager` belongs to the `jakarta.persistence` package.

**Answer:** Jakarta Persistence API, which carries a portability contract across providers supporting the spec.

### Exercise 4 — Integrator

An extension implements `org.hibernate.integrator.spi.Integrator`.

**Answer:** This is an SPI for integration/bootstrap; track version contracts and migration guides.

### Exercise 5 — @Incubating

A method carries the `@Incubating` annotation.

**Question:** Can it be considered stable because it is public?

**Answer:** No. The annotation signals the API is evolving and may change; check Javadocs/release notes.

### Exercise 6 — @Internal

A helper is marked `@Internal`.

**Question:** Should you use it if it solves a problem very quickly?

**Answer:** Only consider it as exceptional technical debt after searching for a public API/SPI and accepting the upgrade cost; do not treat it as a supported contract.

### Exercise 7 — SessionImpl

Code casts `Session` to `SessionImpl` just to call `flush()`.

**Answer:** Use `Session.flush()` or `EntityManager.flush()`; no implementation cast is needed.

### Exercise 8 — Checking Managed Entity

Code accesses an internal `EntityEntry` to know if an entity is still managed.

**Answer:** Use `EntityManager.contains(entity)` for this question.

### Exercise 9 — Lazy Initialization

Code reads a private proxy initializer field via reflection.

**Answer:** Use `Hibernate.isInitialized()` or JPA `PersistenceUtil.isLoaded()` per the required semantics.

### Exercise 10 — SQL Inspection

The application needs to inspect SQL strings before Hibernate sends them to JDBC.

**Answer:** Look at `StatementInspector`, do not access the internal JDBC coordinator.

### Exercise 11 — Lifecycle Callback

The application only needs to set `createdAt` before insert.

**Answer:** JPA `@PrePersist` or an application/domain factory is usually enough; the Hibernate event SPI is unnecessary.

### Exercise 12 — After-Commit Email

The application wants to send an email after the order-creation transaction commits.

**Answer:** Use a transaction-aware event/outbox pattern; do not send emails inside `@PrePersist` or a pre-commit listener.

### Exercise 13 — Custom SQL Function

The application wants to register a function for HQL.

**Answer:** Check built-in Dialect/APIs and `FunctionContributor` in supported Hibernate versions; avoid modifying the internal SQL AST registry.

### Exercise 14 — Custom Value Type

A value object converts to a `VARCHAR`.

**Answer:** Check JPA `AttributeConverter` before writing a custom Hibernate `UserType`.

### Exercise 15 — NoSuchMethodError

The build compiles cleanly, yet production fails with `NoSuchMethodError`.

**Answer:** Check the runtime dependency tree; runtime may be loading a different Hibernate artifact version than the compile classpath.

### Exercise 16 — Deprecated Method

A method is deprecated, yet its replacement has different behavior.

**Answer:** Read migration notes, write regression tests, and migrate according to semantics; do not rename mechanically.

### Exercise 17 — javax and jakarta

An entity uses `javax.persistence.Entity`, while the target Hibernate expects Jakarta Persistence.

**Answer:** This is a namespace/API generation mismatch; update all compatible dependencies/imports/integrations.

### Exercise 18 — Hibernate 6 Upgrade

A custom type uses an internal type registry from Hibernate 5.

**Answer:** Read the type system migration guide, find the public type extension contract for the target version, and test JDBC binding/extraction.

### Exercise 19 — Internal Dependency Scan

The repository has many `org.hibernate.engine.internal` imports.

**Answer:** Classify each dependency, find replacement APIs/SPIs, and consider adding an ArchUnit/source rule to prevent new ones.

### Exercise 20 — H2 Passes, PostgreSQL Fails

A query uses `ON CONFLICT ... RETURNING`.

**Answer:** This is PostgreSQL-specific SQL; use a PostgreSQL Testcontainer to verify syntax/semantics.

### Exercise 21 — Is SPI Always Forbidden?

A framework integration needs `Integrator` to register a listener.

**Answer:** No. Use documented SPIs when needed, but isolate them, track compatibility, and test bootstrap/event behavior.

### Exercise 22 — Reflected Field Renamed

After upgrading, `getDeclaredField("persistenceContext")` fails.

**Answer:** The code depended on internal structure; replace with a public API/SPI rather than hunting for the new field name.

### Exercise 23 — API Present in Javadoc

An internal class has a public Javadoc page.

**Answer:** Javadoc visibility does not create a compatibility guarantee; read the package/annotations/contract.

### Exercise 24 — Dependency BOM

Spring Boot manages the Hibernate version, yet the build file overrides `hibernate-core` alone.

**Answer:** There is a risk of version mismatch with Envers/extensions/Spring integration; check the Boot compatibility matrix and align module versions.

### Exercise 25 — Can a Public API Still Change Behavior?

After upgrading, the code compiles, but auto-flush happens at a different query boundary.

**Answer:** This is a behavioral compatibility issue; check release notes, flush mode/query spaces, and integration tests.

### Exercise 26 — Performance Regression

Query count increased after upgrading despite zero compile errors.

**Answer:** Compare SQL fingerprints, fetch plans, execution plans, cache state, and JDBC timings; passing compilation does not prove performance is preserved.

### Exercise 27 — Internal API Exception

No public/SPI extension point meets the requirement, so the team must use an internal hook.

**Answer:** Record an ADR/technical debt entry, pin the version, isolate the adapter, add integration tests, and assign an owner to track upgrades.

### Exercise 28 — When to Choose JPA Over Hibernate API?

The application needs the ability to swap providers in the future and does not need Hibernate-specific features in the service layer.

**Answer:** Prefer the Jakarta Persistence API at boundaries; keep provider-specific code inside an infrastructure adapter.

## 22. Summary

### 22.1. Quick Reference Table

| Category | Example | Decision |
|---|---|---|
| Jakarta Persistence API | `EntityManager`, `Query`, `@Version` | Prefer for portability |
| Hibernate public API | `Session`, `SessionFactory`, `Hibernate` | Use when Hibernate-specific features are needed |
| Hibernate annotations/API | `@SoftDelete` and published extensions | Check stability/version notes per type |
| Hibernate SPI | `Integrator`, documented listener/type extension contracts | Use for deliberate integrations; isolate and test |
| Internal implementation | `SessionImpl`, `org.hibernate.*.internal.*` | Avoid direct dependencies |
| Incubating API | Types/methods with `@Incubating` | Accept deliberate risk of change |
| Deprecated API | `@Deprecated` | Have a migration plan, find replacement |

### 22.2. Three Principles

**One:** Java accessibility is not a compatibility contract. A `public` class can still be an internal implementation.

**Two:** Not every Hibernate-specific API is bad. `Session`, `StatementInspector`, or a documented SPI can be the right choice; what matters is knowing which contract you depend on.

**Three:** Upgrading is not just making code compile. You must verify binary classpaths, behavior, configuration, schemas, integrations, and performance on the real stack.

### 22.3. Decision Flow

~~~text
Need to extend Hibernate?
          |
          v
Is there a suitable Jakarta Persistence API?
      /               \
    Yes                No
    |                   |
    v                   v
Use JPA        Is there a Hibernate public API?
                       /       \
                     Yes        No
                     |           |
                     v           v
               Use API     Is there a documented SPI?
                               /       \
                             Yes        No
                             |           |
                             v           v
                       Isolate SPI  Re-evaluate design /
                       + test       internal exception
~~~

### 22.4. Official References

- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — User Guide and API/Javadocs by version.
- [Hibernate ORM 6.6 Javadocs](https://docs.hibernate.org/orm/6.6/javadocs/) — classification of public types, annotations, and SPI contracts.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — APIs and extension mechanisms.
- [Hibernate ORM Migration Guides](https://hibernate.org/orm/releases/) — release notes and migration changes per release.
- [Hibernate Integrator Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/integrator/spi/Integrator.html) — bootstrap integration SPI.
- [Hibernate StatementInspector Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/resource/jdbc/spi/StatementInspector.html) — SQL inspection contract.
- [Hibernate Interceptor Javadoc](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Interceptor.html) — entity/session interception.
- [Hibernate Incubating annotation](https://docs.hibernate.org/orm/6.6/javadocs/org/hibernate/Incubating.html) — API stability signal.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — portable persistence contract.
- [Spring Boot Dependency Versions](https://docs.spring.io/spring-boot/reference/dependency-versions.html) — dependency management/version alignment.
- [Spring Boot Data JPA](https://docs.spring.io/spring-boot/reference/data/sql.html#data.sql.jpa-and-spring-data) — Hibernate/JPA integration.
- [ArchUnit User Guide](https://www.archunit.org/userguide/html/000_Index.html) — enforce architecture boundaries.

> Package names and API examples in this lesson are oriented toward Hibernate ORM 6.x, specifically the linked 6.6 Javadocs. Check the exact Javadoc/migration guide for the version your application uses; extension signatures and stability annotations may differ across releases. Do not infer that a type is stable solely from its package name or `public` modifier.
