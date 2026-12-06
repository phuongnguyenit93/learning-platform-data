# Verifying Compatible Cache Providers, Envers, and Bytecode Enhancement Tools

A Hibernate application can compile cleanly yet still fail at startup because its cache provider is no longer compatible with Hibernate's SPI. Envers can create revisions in development yet fail on deployment because its artifact version is out of sync with Hibernate core. Bytecode enhancement can run on a developer's machine yet be skipped in CI, causing lazy attributes or dirty tracking to behave differently across environments.

These issues commonly appear when upgrading Hibernate, the JDK, Spring Boot, a cache provider, or build plugins. Compatibility must be verified across **the entire build-time and runtime chain**, not just by looking at the primary dependency version.

This lesson focuses on three integration groups:

- **Cache provider:** `RegionFactory`, cache SPI, JCache/provider modules, concurrency strategies, serialization, clustering, and invalidation.
- **Envers:** artifact versions, Hibernate event integration, audit schemas, revision metadata, transaction semantics, and upgrade compatibility.
- **Bytecode enhancement:** build-time/runtime tools, plugin versions, enhancement configuration, class outputs, and lazy-loading/dirty-tracking/association-management behavior.

The goal is establishing a reproducible verification process: identify actual resolved versions, cross-check support matrices, inspect the dependency graph, build enhanced classes, boot `SessionFactory`, run smoke/integration tests, and roll out incrementally with rollback capability.

## 1. Compatibility Is Not Just a Version Number

A Hibernate application has many components with their own compatibility contracts:

| Component | Example | Risk when mismatched |
|---|---|---|
| Hibernate ORM core | `hibernate-core` | SPI/API, mappings, SQL generation |
| Jakarta Persistence API | `jakarta.persistence-api` | Annotation/API namespace and version |
| JDK | Java runtime/compiler | Bytecode level, modules/classloaders |
| Spring Boot/framework | Spring ORM, Spring Data JPA | Version management, bootstrap |
| JDBC driver | PostgreSQL/MySQL/Oracle driver | SQL types, metadata, transactions |
| Database | PostgreSQL, Oracle, SQL Server | Dialect capabilities and schema |
| Cache integration | `hibernate-jcache`, provider integration | `RegionFactory`/SPI compatibility |
| Cache provider | Ehcache, Infinispan, other providers | API, serialization, clustering |
| Envers | `hibernate-envers` | Hibernate event SPI, audit mappings |
| Enhancement tool | Gradle/Maven plugin or agent | Build-time instrumentation |
| Build tool | Gradle/Maven | Plugin API, toolchain, and task wiring |

A configuration is compatible only when **all components that must integrate support one another in the same combination**.

For example, a cache provider may support the JCache API while its Hibernate integration module does not yet support the Hibernate ORM major version in use. Envers may share the `org.hibernate.envers` package yet have an artifact version incompatible with core. A Gradle enhancement plugin may load yet run on a JDK unsupported by the plugin.

Therefore, never conclude "compatible" solely because dependencies resolve cleanly.

## 2. Distinguishing Build-Time, Bootstrap-Time, and Runtime Compatibility

```text
Build time
  |
  +-- JDK compiler / Gradle / Maven
  +-- Hibernate enhancement plugin
  +-- generated and enhanced class files
  |
Application packaging
  |
  +-- hibernate-core
  +-- hibernate-envers
  +-- cache integration module
  +-- cache provider
  +-- JDBC driver
  |
Bootstrap time
  |
  +-- SessionFactory / EntityManagerFactory
  +-- RegionFactory initialization
  +-- Envers listeners / audit metadata
  +-- Dialect and JDBC metadata
  |
Runtime
  |
  +-- cache get/put/invalidation
  +-- audit revisions and transactions
  +-- enhanced lazy loading / dirty tracking
```

Three checkpoints need separate verification:

- **Build-time:** Does the plugin run, which classes are enhanced, and is the compiler target compatible?
- **Bootstrap-time:** Does Hibernate load the right `RegionFactory`, Envers, and enhancement metadata?
- **Runtime:** Do cache operations, audit writes, lazy loading, and transaction behaviors work properly under concurrency?

A compile test verifies only part of build-time. A test constructing `SessionFactory` verifies only part of bootstrap. Runtime tests are required for each integration.

## 3. Identifying the Actual Hibernate Version in Use

In projects using Spring Boot or dependency management, the directly declared version is not always the final runtime version.

Gradle example:

```kotlin
dependencies {
    implementation("org.hibernate.orm:hibernate-core")
}
```

A framework BOM or dependency constraints may select another version. Inspect the resolved dependency graph.

Reference inspection commands:

```bash
./gradlew dependencies --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency hibernate-core \
  --configuration runtimeClasspath
```

For each integration:

```bash
./gradlew dependencyInsight \
  --dependency hibernate-envers \
  --configuration runtimeClasspath

./gradlew dependencyInsight \
  --dependency hibernate-jcache \
  --configuration runtimeClasspath
```

Configuration names may differ if the project uses custom source sets. Choose the configuration that actually packages the production application, not just test runtime.

Record:

- Hibernate core version.
- Envers version.
- Cache integration module version.
- Cache provider version.
- Jakarta Persistence API version.
- JDK used for compile and runtime.
- Spring Boot/framework version.
- JDBC driver and database server versions.
- Enhancement plugin version.

This is the baseline for cross-checking compatibility matrices.

## 4. Read the Dependency Graph Instead of Only the Build File

A dependency can appear multiple times via transitive dependencies:

```text
application
  +-- spring-boot-starter-data-jpa
  |     +-- hibernate-core: version A
  |
  +-- hibernate-envers: version B
  |
  +-- cache-integration
        +-- hibernate-core: version C
```

If A, B, and C differ, Gradle may pick one version via conflict resolution. The build can still succeed while runtime encounters `NoSuchMethodError`, `ClassNotFoundException`, `AbstractMethodError`, or incompatible behavior.

Do not merely check whether an artifact is present; check **which version was selected and why that version was chosen**.

Useful commands:

```bash
./gradlew dependencyInsight \
  --dependency org.hibernate.orm:hibernate-core \
  --configuration runtimeClasspath

./gradlew dependencies \
  --configuration runtimeClasspath
```

When needed, inspect `compileClasspath`, `runtimeClasspath`, `testRuntimeClasspath`, and any custom configuration used by enhancement/build plugins. The plugin classpath does not necessarily show up in the application runtime dependency graph.

## 5. Hibernate Core and Ecosystem Modules

Modules that integrate deeply with Hibernate typically require version alignment with core, for example:

- `hibernate-envers`
- `hibernate-jcache`
- Provider-specific Hibernate integration artifacts
- Extensions using Hibernate internal SPIs

A safe practical rule is using **the same release/version line published as compatible by the vendor**, unless official documentation specifies another combination.

Gradle example using a single version variable:

```kotlin
val hibernateVersion = "<hibernate-version>"

dependencies {
    implementation(
        "org.hibernate.orm:hibernate-core:$hibernateVersion"
    )
    implementation(
        "org.hibernate.orm:hibernate-envers:$hibernateVersion"
    )
    implementation(
        "org.hibernate.orm:hibernate-jcache:$hibernateVersion"
    )
}
```

This is a version-management pattern, not a recommendation to include JCache if the application does not need caching. Declare only the modules actually used.

If the Spring Boot BOM manages Hibernate, prefer the version set supported by that Spring Boot release. Overriding core, Envers, and provider integrations individually can break the combination tested by the framework.

## 6. Jakarta Persistence and Namespace Migration

A major boundary when upgrading Hibernate is moving from Java EE `javax.persistence` to Jakarta `jakarta.persistence`.

Example:

```java
// Jakarta namespace
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.OneToMany;
```

An old module might still import:

```java
import javax.persistence.Entity;
import javax.persistence.Id;
```

Do not mix both namespaces in the same entity model. The `javax.persistence.Entity` annotation is not the same class as `jakarta.persistence.Entity`, even though their simple names match.

When crossing major versions:

- Update source imports.
- Check JPA API dependencies.
- Verify the framework version uses the Jakarta namespace.
- Check custom converters, listeners, and integrations.
- Check test fixtures, generated sources, and enhancement outputs.
- Verify the persistence provider bootstraps properly.
- Do not keep both API artifacts expecting Hibernate to understand both automatically.

Some legacy libraries only support `javax.persistence`; upgrade the library or intentionally stay on the legacy stack. Updating imports without updating framework/provider dependencies is insufficient.

## 7. Use BOMs or Dependency Constraints Intentionally

If the framework provides a BOM, the BOM is normally the primary source of version alignment. When managing Hibernate directly, use the platform/BOM published for that release line or centralized dependency constraints.

Generic Gradle platform example:

```kotlin
dependencies {
    implementation(
        platform("org.hibernate.orm:hibernate-platform:<version>")
    )

    implementation("org.hibernate.orm:hibernate-core")
    implementation("org.hibernate.orm:hibernate-envers")
}
```

Confirm the artifact/BOM actually exists and fits your chosen release before using it. Do not assume every Hibernate major/minor publishes the same BOM artifact or that every framework permits overrides.

Another option is a version catalog/constraints keeping modules aligned. What matters is **a single authoritative place managing versions**, rather than letting individual modules choose separate versions.

## 8. Do Not Force Versions via Resolution Strategy to Mask Conflicts

Risky example:

```kotlin
configurations.all {
    resolutionStrategy.force(
        "org.hibernate.orm:hibernate-core:<some-version>"
    )
}
```

`force` can make the build resolve, yet it does not prove integrations are compatible. A cache module may have compiled against a different SPI version, Envers may call a removed method, or the framework may rely on an older API.

If forcing is needed to handle a dependency conflict:

1. Identify which dependency pulls the old/new version.
2. Check release notes and the compatibility matrix.
3. Update the conflicting module.
4. Run dependency insight.
5. Run bootstrap and integration tests.
6. Document the reason/owner of the override.
7. Set an expiration to remove the override if it is only a workaround.

Do not use `force` as the default solution for Hibernate upgrades.

## 9. Cache Provider Verification Matrix

Cache integration consists of at least two layers:

```text
Hibernate ORM
    |
    v
Hibernate cache integration module
    |
    v
Cache API / provider adapter
    |
    v
Cache implementation
    |
    v
Local heap / off-heap / remote cluster
```

For example, with JCache:

- Hibernate integration module (e.g., `hibernate-jcache`).
- JCache API.
- Provider implementing JCache.
- Cache manager and region configuration.

With Infinispan or a direct integration provider, the dependency chain and supported versions may differ.

You must verify both the **Hibernate integration artifact** and the **cache engine/provider**. Simply having the provider core JAR at runtime does not prove Hibernate can instantiate a compatible `RegionFactory`.

## 10. Verifying RegionFactory and the Cache SPI

Hibernate cache integration uses `RegionFactory` and related SPIs to create regions and execute cache operations.

A common configuration looks like:

```properties
hibernate.cache.use_second_level_cache=true
hibernate.cache.region.factory_class=<region-factory-class>
```

With Spring Boot:

```properties
spring.jpa.properties.hibernate.cache.use_second_level_cache=true
spring.jpa.properties.hibernate.cache.region.factory_class=<region-factory-class>
```

Exact class names are provider/version-specific. Do not grab a `RegionFactory` class from an old tutorial and reuse it across every Hibernate version.

Questions to verify:

- Does the provider officially support the running Hibernate major/minor?
- Does the `RegionFactory` implement the right SPI version?
- Does it use Hibernate internal classes?
- Does the provider require a separate artifact or module?
- Is the JDK/runtime version within the supported range?
- Does the provider support the concurrency strategies the application needs?
- Does the provider support the query cache/timestamps region?

A class can exist on the classpath yet still throw `NoSuchMethodError` when Hibernate invokes an SPI method with a changed signature.

## 11. Verifying JCache Integration

When using JCache, dependencies typically include the Hibernate JCache integration module and a provider implementing the JCache API.

Conceptual configuration example:

```kotlin
dependencies {
    implementation(
        "org.hibernate.orm:hibernate-jcache:$hibernateVersion"
    )

    implementation("<jcache-api-coordinate>:<api-version>")
    runtimeOnly("<cache-provider-coordinate>:<provider-version>")
}
```

Exact coordinates depend on the JCache provider and version. The JCache API namespace/package is a separate contract; do not assume migrating from `javax.persistence` to `jakarta.persistence` means all JCache artifacts change namespaces identically.

Verify:

- Hibernate JCache module matches core.
- Provider implements the right JCache API version.
- Provider is discovered via service loader/classpath.
- Cache manager is created with the intended URI/configuration.
- Region names and expiry/capacity settings take effect.
- Startup does not silently fall back to another provider.
- Runtime logs confirm the right provider class.

## 12. Ehcache, Infinispan, and Provider-Specific Modules

There is no single cache provider configuration shared across all engines.

For each provider, maintain a compatibility record:

| Item | What to record |
|---|---|
| Provider name/version | Packaged release |
| Hibernate integration artifact | Artifact and version |
| Supported Hibernate range | Per provider documentation |
| JDK range | Compile/runtime support |
| API | JCache or direct SPI |
| Clustering | Local, replicated, distributed |
| Serialization | Format and compatibility |
| Transactions | Transactional integration yes/no |
| Expiry/eviction | Capacity, TTL, policy |
| Upgrade path | Is rolling upgrade supported? |

Ehcache can be used via JCache integration in some setups; Infinispan has its own integrations/release lines. Do not infer compatibility from provider names or a random configuration snippet online.

If the provider publishes an official compatibility matrix, record the specific release line. If docs support only certain Hibernate minors, pick an officially supported combination rather than guessing by major number.

## 13. Cache Provider Startup Smoke Test

A small bootstrap test should create `SessionFactory`/`EntityManagerFactory` and verify the cache provider actually initialized.

Conceptual example:

```java
@Test
void sessionFactoryStartsWithExpectedCacheProvider() {
    SessionFactory sessionFactory =
        entityManagerFactory.unwrap(SessionFactory.class);

    assertNotNull(sessionFactory);
    assertNotNull(sessionFactory.getCache());
}
```

A more thorough smoke test:

1. Boot `SessionFactory`.
2. Load a cacheable entity.
3. Close the `Session`.
4. Open a new `Session` and reload the entity.
5. Check L2 hits or provider metrics.
6. Confirm database `SELECT` count drops.
7. Evict the entry/region in the test.
8. Reload and verify miss/put semantics.
9. Shut down `SessionFactory` and confirm clean provider lifecycle termination.

Successful startup does not prove cache behavior. Actually execute put/get/eviction operations.

## 14. Checking the Cache Provider's Concurrency Strategy

Hibernate defines common strategies:

- `READ_ONLY`
- `READ_WRITE`
- `NONSTRICT_READ_WRITE`
- `TRANSACTIONAL`

Not every provider supports all strategies with identical guarantees.

Verify:

- Does `READ_ONLY` protect immutable data as expected?
- Does `READ_WRITE` use soft locks or a provider-specific mechanism?
- Is the `NONSTRICT_READ_WRITE` stale window acceptable for the business?
- Does `TRANSACTIONAL` require JTA/XA or provider transaction integration?
- Does rollback leave cache state consistent?
- How are concurrent updates across multiple nodes handled?

Do not pick `TRANSACTIONAL` just because the name sounds safer. If the provider/transaction manager does not satisfy its contract, startup or runtime behavior can break.

## 15. Cache Serialization and Rolling Deployments

Distributed caches can serialize entries over the network or to a persistence tier.

When upgrading Hibernate or the entity model:

- Class names/packages may change.
- Entity field types may change.
- Serialization formats may change.
- Hibernate cache entry formats/internal metadata may change across major versions.
- New nodes may fail to read entries written by old nodes.
- Old nodes may fail to read new entries.

Do not assume cache entries are compatible across a Hibernate major upgrade.

Common strategies:

- Evict/clear the cache during deployment if the provider/architecture permits.
- Create a new region namespace/version.
- Disable the cache during the transition window.
- Avoid sharing regions across mixed-version nodes unless supported by the provider.
- Warm the cache after deployment stabilizes.
- Test serialization/deserialization with the exact class versions.

Cached data is reconstructible; do not let rolling deployments depend on serialized internal state with no compatibility guarantee.

## 16. Query Cache and Timestamps Region

When the query cache is enabled, Hibernate also manages query result regions and timestamps/invalidation metadata.

Check:

- Can the provider create query cache regions?
- Is the timestamps region configured properly and not expiring prematurely?
- Do update query spaces invalidate results accurately?
- Does native SQL declare query spaces/synchronized spaces where needed?
- Do multiple nodes preserve invalidation semantics?
- Does cache restart avoid serving stale results outside policy?

A query cache provider starting cleanly does not prove invalidation works. Test read → cache hit → write → re-read across separate `Session`s and verify fresh results.

## 17. Envers Is on the Same Release Line as Hibernate ORM

Envers integrates deeply with Hibernate's event system. In modern ORM releases, the dependency is typically:

```kotlin
dependencies {
    implementation(
        "org.hibernate.orm:hibernate-envers:$hibernateVersion"
    )
}
```

This is the alignment pattern. Use the same release/version published as compatible with the running `hibernate-core`.

Avoid situations like:

```text
hibernate-core   6.x.y
hibernate-envers 5.x.z
```

or core and Envers on two different release lines without explicit documented support.

Errors may appear as `NoSuchMethodError`, `ClassNotFoundException`, listener registration failures, mapping metadata errors, audit query runtime errors, or revision entity instantiation failures.

Cleanly resolving the Envers artifact is not enough; run audit persist/update/delete operations and read history.

## 18. Verify the Envers Module Is Actually Present at Runtime

Run dependency inspection on the production configuration:

```bash
./gradlew dependencyInsight \
  --dependency hibernate-envers \
  --configuration runtimeClasspath
```

Then confirm the runtime classpath/package includes the corresponding module. If Envers is declared only in a test configuration, integration tests may pass while production packaging lacks the module.

If deploying as an executable JAR/container, check:

- The Envers module is packaged.
- There are no duplicate Hibernate core JARs.
- The classloader/container does not prioritize a different Hibernate version.
- Framework dependency management does not unintentionally exclude the Envers module.

## 19. Check Jakarta/Java Imports in Envers Code

Envers annotations/APIs reside in `org.hibernate.envers`, for example:

```java
import org.hibernate.envers.Audited;
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;
```

Entities still use Jakarta Persistence annotations on the corresponding Hibernate/Jakarta stack:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
```

When upgrading from a `javax.persistence` stack, check custom revision entities, revision listeners, converters, entity listeners, and test utilities. A custom listener compiled against an old API may be incompatible with the new Jakarta runtime.

## 20. Envers Bootstrap and Audit Metadata

A smoke test should:

1. Boot `EntityManagerFactory`.
2. Persist an `@Audited` entity.
3. Commit the transaction.
4. Open a new transaction.
5. Use `AuditReader` to retrieve revisions.
6. Verify the `ADD` revision.
7. Update the entity and commit.
8. Verify the `MOD` revision.
9. Remove the entity per hard-delete mapping and verify `DEL` semantics.
10. Roll back a change and verify no committed audit record exists.

Example:

```java
AuditReader reader =
    AuditReaderFactory.get(entityManager);

List<Number> revisions =
    reader.getRevisions(ProductCategory.class, categoryId);

assertFalse(revisions.isEmpty());
```

This is an illustrative API. Read using an `EntityManager` backed by the Hibernate provider and an appropriate transaction/context.

## 21. Audit Schemas Are Also Part of Compatibility

Envers can generate audit tables and a revision metadata table. When upgrading Hibernate/Envers, check:

- Audit table names.
- Revision table/sequence names.
- Column types.
- Identifier mappings.
- Foreign key behavior.
- Audit strategy in use.
- Modified flag columns if enabled.
- Custom revision entity schema.
- Naming strategy and default schema.
- Database dialect/version.

Do not use `hbm2ddl.auto=update` as a production audit schema migration strategy. Version DDL using Flyway/Liquibase or a controlled migration process.

If using `ddl-auto=validate`, verify it validates the schema actually required by Envers in the running version; validation does not replace testing audit writes.

## 22. Audit Strategies and Migration Across Versions

Envers has audit strategies, commonly the default strategy and validity strategy. They carry different schema/query trade-offs.

When changing strategies or upgrading versions:

- Check requirements for adding revision-end/validity columns.
- Check indexes for audit query patterns.
- Plan migrations for legacy audit data.
- Test as-of-revision queries before and after migration.
- Check deletion rows and `store_data_at_delete` policy.
- Verify revision numbers/timestamps are not misinterpreted.
- Benchmark audit queries on large tables.

Do not just change the strategy property and deploy. Some changes require schema/data migrations and can affect historical queries.

## 23. Custom RevisionEntity and RevisionListener

Applications can store actor, tenant, correlation ID, or extra metadata in the revision entity.

Conceptual example:

```java
@Entity
@RevisionEntity(ActorRevisionListener.class)
public class AuditRevision {

    @Id
    @GeneratedValue
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    private String actor;
}
```

Check compatibility:

- Annotation imports match the Envers version.
- Revision number type fits the API.
- Listener has a constructor/lifecycle supported by Envers.
- Listener context propagation works in web requests and background jobs.
- Column lengths/nullability match data.
- Migrations created the columns/indexes.
- Do not rely on Spring injection inside listeners if Envers instantiates them differently.
- Transaction rollbacks leave no committed revisions.

A listener using `ThreadLocal` must clean up properly, especially with thread pools or asynchronous execution.

## 24. Envers and Cascades/Soft Delete

When upgrading versions, do not test only standalone entities. Test aggregates:

- Parent persisted with audited children.
- Child removed from collection with `orphanRemoval`.
- Parent hard-deleted with cascade.
- Parent soft-deleted via `@SoftDelete` or custom `@SQLDelete`.
- Native SQL/bulk DML.
- Rollbacks.
- Restores.
- Entity with a relation to an unaudited target.
- Collection audit mappings.

Soft delete is not automatically equivalent to Envers `DEL`. If the mapping expresses it as updating a flag, the audit event may be `MOD` depending on implementation/version. Test and document actual behavior.

Bulk JPQL/native SQL can bypass Envers listeners. Do not infer from explicit `remove` tests that bulk deletes also write audit history.

## 25. What Is Bytecode Enhancement?

Hibernate bytecode enhancement transforms entity classes at build time or via a runtime agent to add behaviors the ORM needs, such as:

- Lazy loading for basic attributes when supported by mapping and enhancement.
- Inline dirty tracking.
- Association management.
- Field interception and state tracking.

Not every application needs every enhancement option enabled. Identify which features are used and verify the output classes were actually transformed.

Having `@Basic(fetch = LAZY)` in source does not prove bytecode was enhanced or that Hibernate can lazy-load that field.

## 26. Build-Time vs Runtime Enhancement

Two common approaches:

**Build-time enhancement:** a plugin runs after compilation or in the build pipeline and transforms `.class` files before packaging.

**Runtime enhancement/agent:** a JVM agent or runtime instrumentation transforms classes on load, when configured and supported.

Build-time is usually easier to control in CI/containers because the artifact already contains enhanced classes. Runtime agents require controlling startup flags, classloaders, and deployment environments.

Do not arbitrarily enable both mechanisms. Pick one supported path and inspect the post-build artifact.

## 27. Gradle Hibernate Enhancement Plugin

Hibernate provides a Gradle plugin in supported release lines, typically applied via the corresponding Hibernate ORM plugin ID.

Illustrative example:

```kotlin
plugins {
    id("org.hibernate.orm") version "<hibernate-version>"
}

hibernate {
    enhancement {
        enableLazyInitialization = true
        enableDirtyTracking = true
        enableAssociationManagement = true
    }
}
```

Exact DSL and option availability depend on plugin version. Cross-check the documentation for your exact Hibernate release; do not copy this block into an older plugin version without checking.

Points to confirm:

- Plugin version matches Hibernate ORM version.
- Gradle wrapper version is supported by the plugin.
- JDK running Gradle is supported by the plugin.
- Enhancement task is wired into the build lifecycle.
- Main and test entity classes are processed as intended.
- Incremental builds do not skip modified classes.
- Clean builds produce identical outputs locally and in CI.

## 28. Maven Enhancement Plugin

For Maven, Hibernate provides a corresponding enhancement plugin in supported release lines.

Conceptual configuration:

```xml
<plugin>
    <groupId>org.hibernate.orm.tooling</groupId>
    <artifactId>hibernate-enhance-maven-plugin</artifactId>
    <version>HIBERNATE_VERSION</version>
    <executions>
        <execution>
            <goals>
                <goal>enhance</goal>
            </goals>
        </execution>
    </executions>
</plugin>
```

Coordinates, goals, configuration options, and lifecycle phases must be confirmed against the documentation of your actual plugin version. Some projects configure plugin management in a parent POM; inspect the effective POM and inherited executions.

Do not declare the enhancement plugin in Maven and forget to bind an execution to the right build phase.

## 29. Enhancement Plugin Must Stay Aligned with ORM Release

The enhancement plugin operates on the Hibernate entity model and bytecode conventions. Prefer the plugin version matching the packaged Hibernate ORM release line.

Check:

- Plugin artifact version.
- Core runtime version.
- Enhancement task implementation version.
- JDK target/class file version.
- Gradle/Maven version.
- Entity class output directory.
- Test fixtures and generated classes.

If an older plugin transforms bytecode using conventions different from the new Hibernate runtime, the application may compile and boot while lazy interception/dirty tracking fail to behave as expected.

Do not assume the plugin is an independent tool unrelated to the Hibernate version.

## 30. Enhancement Options and Their Impact

| Option/feature | General effect | What to test |
|---|---|---|
| Lazy initialization | Supports lazy interception for compatible attributes/associations | Unread field does not trigger load; reading triggers properly |
| Dirty tracking | Tracks field changes more efficiently | Changed fields flush |
| Association management | Helps sync both sides of associations in certain mappings | Adding/removing relations and owning side |
| Extended enhancement options | Depends on release/plugin | Enable only with a use case and tests |

Option names and support vary by plugin version. Check the exact DSL/API.

Enhancement does not replace proper mappings. Dirty tracking cannot fix a misdesigned owning side or an un-flushed transaction.

## 31. Testing Lazy Basic Attributes

Example:

```java
@Entity
public class Document {

    @Id
    private Long id;

    private String title;

    @Basic(fetch = FetchType.LAZY)
    @LazyGroup("document-content")
    @Lob
    private byte[] content;
}
```

Lazy loading for basic attributes typically requires bytecode enhancement and matching mapping/provider support. Do not rely solely on `FetchType.LAZY` on a basic field because Jakarta Persistence treats `LAZY` as a hint in many cases when the provider lacks support.

Tests should:

1. Load `Document` in a new `Session`.
2. Do not read `content`.
3. Inspect SQL: is the `content` column selected immediately?
4. Read `content` while the `Session` is open.
5. Observe the secondary `SELECT`/interception.
6. Test behavior when the `Session` closes.
7. Verify serialization/JSON does not accidentally trigger the lazy field.
8. Check cache interaction if the entity is L2-cached.

`@LazyGroup` is Hibernate-specific and its availability/semantics must be checked by version. Use synthetic large payloads for testing rather than tiny entities where differences are obscured.

## 32. Testing Lazy To-One and Association Enhancement

`@ManyToOne(fetch = LAZY)` may rely on proxies or bytecode enhancement depending on mappings, final classes/access strategies, and Hibernate version.

Test:

- Load parent without accessing the association.
- Confirm the association causes no unintended queries.
- Access the association while the `Session` is open.
- Verify the exact query count.
- Test multiple associations and lazy groups.
- Test `getReference()`/proxy behavior if used.
- Test serialization after the `Session` closes.
- Verify `equals`/`hashCode` do not unintentionally dereference proxies.

Do not assert specific internal proxy class names unless they are a public contract. Assert SQL counts and observable behavior.

## 33. Dirty Tracking Enhancement

Hibernate can use inline dirty tracking when classes are enhanced. Tests should compare behavior with enhancement enabled/disabled if the application relies on this feature.

Example:

```java
Document document =
    entityManager.find(Document.class, id);

document.rename("New title");

entityManager.flush();
```

Check:

- `UPDATE` is emitted.
- Database value updates after reload.
- Transaction rollback restores state.
- Changing unmapped fields causes no persistence updates.
- Mutable values such as collections/arrays have supported behavior.
- Reflection/direct field mutation is detected per enhancement semantics.

Do not use internal dirty-tracking methods as a business API. Enhancement is an ORM implementation detail.

## 34. Association Management Enhancement

Certain enhancement options can assist syncing both sides of an association. Still, explicit domain helper methods remain helpful for expressing invariants.

Example:

```java
order.getLines().add(line);
```

This may be handled differently by enhancement depending on configuration/version, so do not assume behavior before verifying enhancement.

Test the same mapping with:

- Enhancement enabled.
- Enhancement disabled if the app needs a fallback.
- Entities created via constructors/builders.
- Replaced collections.
- Detached/merged entities.
- Owning/inverse side after flush.

If the application relies on automatic association management, CI must guarantee enhancement always runs before tests.

## 35. Inspecting Enhanced Class Output

A successful build does not prove the plugin processed classes.

You can inspect bytecode with `javap`:

```bash
javap -p -classpath build/classes/java/main \
  com.example.Document
```

Depending on Hibernate version, enhanced classes may implement interfaces or contain internal methods for interception/dirty tracking. Internal names and layouts must not be hardcoded as public compatibility contracts.

You can use Hibernate's enhancement testing utilities/APIs if provided by the release line, or write behavioral tests proving lazy fields and dirty tracking actually work.

Check the right output directory: a plugin might transform classes in `build/classes` while packaging reads artifacts from another directory if a custom Gradle task is misconfigured.

## 36. Clean Builds and Incremental Builds

Bytecode enhancement usually runs on compiled class files. Incremental builds can hide problems:

- An old class was enhanced in a previous build.
- The plugin was dropped from the task graph while stale artifacts lingered.
- The IDE compiler produces outputs different from Gradle.
- CI caches restore old class files.
- Main classes are enhanced while test entities are not.

Reference verification sequence:

```bash
./gradlew clean classes
./gradlew test
./gradlew clean build
```

This is a project execution guide, not a confirmation result. In CI, verify the enhancement task appears in the build graph and clean builds yield consistent outputs.

## 37. Enhancement and Generated/Proxy Classes

Classes generated by annotation processors, the Kotlin compiler, Lombok, or code generators can have lifecycles distinct from plain Java sources.

Check:

- Are Kotlin-generated entity classes supported by the plugin?
- Do `final` classes/methods affect interception?
- Are Lombok-generated accessors compatible with the access strategy?
- Are generated sources compiled before enhancement?
- Do test fixtures contain separate entity classes?
- Do shaded/relocated JARs alter metadata/class loading?
- Does the build plugin handle module path/classpath properly?

If using Kotlin, verify plugin/`all-open`/`no-arg` configuration and specific Hibernate enhancement compatibility. Do not assume a Java plugin treats all Kotlin class outputs identically to Java.

## 38. Enhancement and final Classes

Proxy-based lazy loading can be restricted by `final` classes/methods or constructors/access modifiers depending on proxy strategy. Bytecode enhancement can support additional lazy interception scenarios, yet you should not generalize that the `final` modifier no longer matters.

Check your mappings, class shapes, and active enhancement mode. Actually test association lazy loading rather than inferring from annotations.

If the framework requires non-final entity classes or no-arg constructors, enforce that contract explicitly in code style/build validation.

## 39. Java Toolchain and Bytecode Level

The build plugin runs on one JDK; the application may run on another JDK. Check:

- JDK running Gradle/Maven.
- Java toolchain used for compilation.
- `sourceCompatibility`/`targetCompatibility` or `options.release`.
- Production runtime JDK.
- Plugin minimum/maximum JDK.
- Bytecode class file version.
- Cache provider and framework runtime support.

Gradle toolchain example:

```kotlin
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}
```

This is only an example. Choose a JDK supported simultaneously by Hibernate, the framework, the cache provider, and build plugins. A plugin may fail to run on a newer JDK even when the application targets older bytecode.

## 40. Checking Framework Integration

Spring Boot, Quarkus, Micronaut, or a Jakarta EE server may manage Hibernate bootstrap and dependency versions.

With Spring Boot:

- Check which Hibernate ORM version the Boot release line manages.
- Inspect the `spring-boot-starter-data-jpa` dependency graph.
- Confirm Envers/cache modules have aligned versions.
- Check `HibernatePropertiesCustomizer` and provider bootstrap.
- Verify `EntityManagerFactory` startup in the application context.
- Confirm test slices do not accidentally use different config from production.

If the Boot BOM manages Hibernate, avoid overriding a single module without clear justification and integration tests.

With an application server, check server-provided Hibernate/JPA modules and classloader delegation. Bundling a different core version inside a WAR can cause duplicate classes/SPI conflicts.

## 41. Checking JDBC Driver and Dialect After Upgrade

Cache/Envers/enhancement do not operate independently of the database stack. A Hibernate upgrade can change SQL generation or require different JDBC metadata/driver capabilities.

Check:

- JDBC driver version supported by the database server.
- Hibernate `Dialect` matching the release line.
- Database version within supported range.
- Identifier/sequence behavior.
- Timestamp/timezone mappings.
- JSON/LOB/array types.
- Batch statements and generated keys.
- DDL/migration compatibility.

Do not pair a new Hibernate version with an old driver just because the app still connects. Smoke tests should persist/update/delete entities, run audit queries, and execute cache lookups on the real DBMS.

## 42. Startup Logs Are an Evidence Source

At startup, collect controlled logs to verify:

- Hibernate core version.
- `Dialect`/database version.
- `RegionFactory` implementation.
- Cache provider/cache manager.
- Envers listeners/audit metadata initialization if logged.
- Schema validation/migration outcome.
- Warnings about missing cache regions or unsupported configuration.

Do not rely on a single log line. The provider may initialize while region config is wrong; Envers may load while audit tables are missing; the enhancement plugin may run while packaging uses stale classes.

## 43. Common Compatibility Errors and Classification

| Symptom | Likely category | Investigation direction |
|---|---|---|
| `NoSuchMethodError` in cache package | SPI/module version mismatch | Dependency insight, provider matrix |
| `ClassNotFoundException` `RegionFactory` | Missing integration artifact or wrong class name | Runtime classpath, provider docs |
| `AbstractMethodError` on cache access | Provider implements old SPI | Hibernate/provider release alignment |
| `SessionFactory` boot fails on Envers | Envers/core mismatch or listener/mapping error | Artifact versions, bootstrap logs |
| Audit table/column missing | Migration/schema drift | Envers DDL, Flyway/Liquibase |
| `@Audited` creates no revisions | Envers not bootstrapped or path bypassed | Runtime artifact, transactions, native/bulk path |
| Lazy basic field loads eagerly | Enhancement did not run or unsupported mapping | Build task/output, SQL capture |
| Dirty tracking differs from CI | Class output not consistently enhanced | Clean build, task graph, artifacts |
| Fails only in container | Different JDK/classloader/provider config | Runtime image, service loader, module path |
| Stale cache across nodes | Cluster invalidation/serialization | Provider topology and consistency tests |
| `ClassCastException` in JCache | Duplicate API/provider classloaders | Dependency graph, classloaders |
| Mixed `javax`/`jakarta` types | Namespace mismatch | Imports, framework/API artifacts |

Classifying before fixing prevents adding exclusions or forced versions that worsen the issue.

## 44. Inspecting the Classpath and Duplicate Artifacts in Packaged Apps

Gradle `runtimeClasspath` is an important source, yet final artifacts can be altered by packaging/containers.

Check:

- Fat JAR contains a single Hibernate core version.
- No stale Envers exists in application server shared libs.
- Provider integration module is not excluded.
- JCache API is not packaged across colliding classloaders.
- Spring Boot nested JARs contain the right versions.
- Container image does not pull libraries from a shared directory.
- Native image/reflection configuration if using native compilation.

A clean Gradle dependency graph does not guarantee the server runtime will not load another JAR from a parent classloader.

## 45. Compatibility Test Matrix for Cache Providers

A practical test suite:

| Test | What to prove |
|---|---|
| Bootstrap | `RegionFactory`/provider initializes |
| L2 put/hit | Second `Session` reads cached entity |
| Eviction | Entity/region eviction works |
| Read-only | No write path violates contract |
| Read-write | Concurrent updates/rollbacks behave properly |
| Query cache | Hits and invalidation by query spaces work |
| Timestamps region | Writes invalidate stale query results |
| Cluster | Node B sees invalidations from Node A |
| Restart | Cache loss/recovery matches policy |
| Serialization | Entries are compatible with current classes/models |
| Failure | Provider timeout/outage does not cascade failures |
| Multi-tenant | Same IDs never bleed tenant state |

Run tests with the exact provider, JDK, Hibernate, and database versions of the deployment target.

## 46. Compatibility Test Matrix for Envers

| Test | What to prove |
|---|---|
| Bootstrap | Envers module loads |
| ADD | Persist creates the right revision |
| MOD | Update creates a new snapshot |
| DEL | Hard delete creates a deletion revision per policy |
| Soft delete | `RevisionType`/state matches mapping |
| Delete data | `DEL` row has/lacks property values per config |
| Rollback | No committed audit state exists |
| Relations | Parent/child/collection history is accurate |
| Custom revision | Actor/tenant/correlation metadata is accurate |
| Native/bulk | Bypass behavior is understood and controlled |
| Schema migration | Audit tables/columns/sequences are compatible |
| Historical query | `AuditReader` returns accurate snapshots by revision |

Do not test only revision counts; verify `RevisionType`, snapshot values, revision metadata, and transaction outcomes.

## 47. Compatibility Test Matrix for Enhancement

| Test | What to prove |
|---|---|
| Build task | Enhancement runs in CI |
| Clean build | Outputs reproduce from clean source |
| Lazy basic | Unread field does not load unintentionally |
| Lazy to-one | Association loads at the right time |
| Dirty tracking | Changed state flushes |
| Rollback | Database state is not corrupted |
| Association management | Both sides sync per config |
| Serialization | Does not accidentally trigger lazy loads |
| Packaging | JAR contains enhanced classes |
| Runtime JDK | Class loading and interception work |
| IDE vs CI | No dependence on stale local outputs |
| Upgrade | Classes rebuild under the new plugin |

Behavioral tests matter more than asserting internal method names of the bytecode enhancer.

## 48. Combined Smoke Test After Upgrading Hibernate

You can write a small integration test exercising all three integrations:

1. Boot the application context/`SessionFactory`.
2. Confirm the cache provider initialized.
3. Persist an audited, cacheable entity.
4. Commit.
5. Open a new `Session`, reload the entity, and verify an L2 hit.
6. Update the entity and commit.
7. Query Envers revisions, confirming `ADD`/`MOD`.
8. Load an entity with a lazy basic field; inspect SQL before/after accessing the field.
9. Delete/soft-delete the entity per mapping.
10. Check current visibility and audit semantics.
11. Roll back an update and confirm no committed revision exists.
12. Close `SessionFactory` and confirm resource lifecycle cleanup.

This smoke test does not replace the full test matrix, yet it catches many bootstrap and runtime incompatibilities.

## 49. Upgrading Hibernate Major Versions Layer by Layer

When upgrading a major version, avoid changing core, provider, Envers, enhancement, JDK, and framework simultaneously without checkpoints.

A practical sequence:

1. Lock target JDK/framework and Hibernate release line.
2. Read migration guides/release notes.
3. Align `hibernate-core`, Envers, and integration modules.
4. Confirm the cache provider supports the target SPI.
5. Upgrade the enhancement plugin and test a clean build.
6. Update namespaces/APIs if the major version requires it.
7. Run schema validation and migrations on a test DB.
8. Run smoke/integration tests per integration.
9. Benchmark cache behavior and lazy loading.
10. Canary deployment and observe.
11. Only then expand rollout.

If one layer fails, you can isolate which compatibility boundary needs attention.

## 50. Cache Clusters in Rolling Upgrades

Rolling upgrades are sensitive when multiple application versions share a distributed cache.

```text
Old application node (Hibernate version A)
            |
            v
      Shared cache region
            ^
            |
New application node (Hibernate version B)
```

If serialized entry formats or provider integrations differ, new nodes may fail to read old entries, and old nodes may fail to read new entries.

Options:

- Do not allow mixed-version nodes to share cache regions unless supported.
- Disable/clear cache at the migration boundary.
- Separate region prefixes by application version.
- Synchronous rollout or blue/green with separate caches.
- Warm the new cache after traffic switches.
- Verify provider support for rolling upgrades via docs and integration tests.

Do not use a production cache to exchange internal Hibernate state between two major versions without a compatibility guarantee.

## 51. Envers Schema Migration and Rolling Deployments

During rollout, old and new app versions may write audit tables concurrently. A non-backward-compatible migration can break the old version.

Use expand-and-contract when needed:

1. Add new columns/tables compatible with the old app.
2. Deploy an app version able to read/write the expanded schema.
3. Migrate historical data if needed.
4. Confirm all nodes upgraded.
5. Switch to the new behavior.
6. Drop legacy schema structures only in a later release.

For audit data, preserving history matters more than simplifying DDL. Do not truncate or rebuild audit tables to "fix compatibility" without a retention/export/restore plan.

## 52. Enhancement Outputs and Rolling Deployments

Enhanced class files are part of the application artifact. Avoid having one node run classes enhanced by plugin version A while another runs plugin B uncontrollably.

In CI:

- Build immutable artifacts.
- Record Hibernate/plugin/JDK versions.
- Do not re-enhance already enhanced artifacts.
- Do not pick up compiled classes from local developer caches.
- Verify checksums/artifact provenance.
- Deploy the exact artifact that was tested.
- When upgrading the plugin, rebuild all entities and test class outputs.

If bytecode enhancement alters class shapes, do not mix partial class files in a running deployment.

## 53. Dependency Locking and Reproducible Builds

Gradle dependency locking prevents the same build file from resolving different versions over time or as repository metadata changes.

Reference command:

```bash
./gradlew dependencies --write-locks
```

Exact lock/configuration mechanics depend on Gradle setup. Combine with dependency verification/checksums and repository allowlists.

Record:

- Gradle wrapper version.
- JDK toolchain.
- Hibernate/provider versions.
- Plugin versions.
- Lockfiles.
- Dependency verification metadata.
- Container base image.
- Database migration version.

Reproducible builds separate code bugs from dependency drift.

## 54. Avoiding Duplicate Classes and Classloader Conflicts

Some environments have a classloader hierarchy:

```text
Application classloader
    |
    +-- packaged Hibernate core
    |
Server/shared classloader
    |
    +-- server Hibernate/JPA modules
```

If both provide `org.hibernate.*`, class identity can diverge even with identical class names. Provider SPI casts or service loading can fail.

Check:

- Application server module exclusions/dependencies.
- Spring Boot executable JAR classpath.
- JCache provider service loader.
- Thread context classloader at bootstrap.
- Shaded JARs.
- OSGi/module paths if applicable.

Do not fix classloader errors by adding the same JAR again. Identify which location loads each class.

## 55. Observing Class Origins and Provider Classes at Runtime

In diagnostic environments, you can log the code source of a class:

```java
Class<?> type = org.hibernate.Version.class;

System.out.println(
    type.getProtectionDomain()
        .getCodeSource()
        .getLocation()
);
```

For the provider:

```java
System.out.println(
    regionFactory.getClass().getName()
);
```

How `RegionFactory` is retrieved depends on the bootstrap/API version; do not access internal service registries just to log if a supported management/diagnostics API exists.

The goal is verifying which JAR actually loaded, not just which artifact was declared in the build file.

## 56. Warnings to Investigate Before Production

Do not ignore:

- Deprecated cache SPI/API warnings.
- Unsupported region factory warnings.
- Cache region creation warnings.
- Missing timestamps region warnings.
- Envers audit schema validation warnings.
- Duplicate revision metadata mappings.
- Enhancement tasks unexpectedly skipped/up-to-date after a clean build.
- Class verification errors.
- Reflection/module access warnings.
- JDBC metadata/dialect warnings.
- Mixed Jakarta/Javax classes.
- Provider serialization exceptions.

Some warnings do not fail startup yet cause features to fall back or silently lose intended behavior.

## 57. Rollback Plan

An upgrade requires a rollback plan covering both code and persistent state.

**Cache provider:**
- Can the cache be disabled or switched to a separate region namespace?
- Can the old cache cluster still run with the old app?
- Do serialized entries need clearing?
- Does the database have capacity when the cache is off?

**Envers:**
- Is the audit schema migration backward-compatible?
- Can the old app read the new schema?
- Is backup/export of audit data needed?
- Are revision numbering and history preserved?

**Enhancement:**
- Can the old pre-built artifact be redeployed?
- Was an immutable pre-upgrade artifact retained?
- Are partially enhanced class files avoided?
- Can CI reproduce the old artifact?

Do not roll back code and forget altered schema/cache state. Test rollback in staging before deployment.

## 58. Compatibility Record Template

Maintain a table reviewed with every Hibernate upgrade:

| Component | Actual version | Supported combination | Evidence |
|---|---|---|---|
| JDK | ... | ... | Vendor support matrix |
| Gradle/Maven | ... | ... | Plugin compatibility docs |
| Spring Boot/framework | ... | ... | Framework BOM/release notes |
| Hibernate core | ... | ... | Hibernate release notes |
| Jakarta Persistence | ... | ... | ORM compatibility docs |
| JDBC driver | ... | ... | Driver/database matrix |
| Database | ... | ... | ORM dialect support |
| Envers | ... | ... | Same supported ORM release |
| Cache integration | ... | ... | Provider matrix |
| Cache provider | ... | ... | Provider docs |
| Enhancement plugin | ... | ... | Plugin release docs |
| Runtime image | ... | ... | CI/deployment artifact |

The Evidence column should contain links or checked release notes, verification date, and responsible owner. If no compatibility statement is found, write **unknown/unverified** instead of guessing "probably works".

## 59. Pre-Upgrade Compatibility Verification Workflow

```mermaid
flowchart TD
    A["Choose target Hibernate release"] --> B["Lock JDK + framework + DB"]
    B --> C["Cross-check official compatibility matrices"]
    C --> D["Align core, Envers, cache integration"]
    D --> E["Inspect dependency graph/classpath"]
    E --> F["Upgrade enhancement plugin and clean build"]
    F --> G["Validate schema + migrations"]
    G --> H["Cache provider smoke/integration tests"]
    H --> I["Envers audit/history tests"]
    I --> J["Enhancement behavior tests"]
    J --> K{"All integrations pass?"}
    K -->|No| L["Isolate version/SPI/config"]
    L --> C
    K -->|Yes| M["Canary + monitoring + rollback"]
```

Do not mark compatible merely because compile/unit tests pass. Integrations must run against the actual runtime classpath and DB/provider.

## 60. Cache Provider Checklist

- Hibernate core version recorded.
- Integration artifact version within supported matrix.
- Provider version/API supported.
- `RegionFactory` class matches the release.
- No duplicate Hibernate/JCache classes.
- `SessionFactory` starts and creates regions.
- L2 put/hit/miss/eviction work.
- Query cache and timestamps invalidation work if used.
- Concurrency strategies satisfy consistency requirements.
- Serialization and cluster invalidation tested.
- Provider outage/restart behavior defined.
- Cache namespace/clear plan ready for rolling upgrades.
- Cache metrics and alerts configured.

## 61. Envers Checklist

- `hibernate-envers` on the same compatible release line as core.
- Module present in runtime artifact.
- Jakarta/Javax imports consistent.
- Envers bootstrap/listeners work.
- `ADD`/`MOD`/`DEL` behaviors verified.
- Soft-delete semantics confirmed per mapping.
- Custom revision entity/listener work.
- Audit schema managed by migrations.
- Historical queries return accurate snapshots.
- Rollback creates no committed history.
- Native/bulk DML bypass controlled.
- Parent/child/collection auditing tested.
- Rolling deployments do not break audit schemas.
- Retention/backup policy preserves history.

## 62. Bytecode Enhancement Checklist

- Enhancement plugin version aligned with ORM release.
- Gradle/Maven/JDK supported.
- Plugin execution actually included in build lifecycle.
- Clean CI build produces enhanced classes.
- Packaged artifact contains right class outputs.
- Lazy basic fields tested via SQL observation.
- Lazy to-one/associations tested.
- Dirty tracking tested.
- Association management tested if enabled.
- Behavior tested with rollback/serialization.
- Kotlin/Lombok/generated classes tested if present.
- No double enhancement or stale compiled outputs.
- Runtime classloader loads the right artifact.
- Deployment uses an immutable tested artifact.

## 63. Conclusion

Verifying compatibility of cache providers, Envers, and enhancement tools requires viewing Hibernate as an integration ecosystem rather than a single dependency.

- **Cache providers** must be compatible with Hibernate's cache SPI/`RegionFactory`, cache API, JDK, serialization, and cluster topology. Successful startup is not enough; verify hits/misses, invalidation, transaction behavior, and rolling-upgrade policies.
- **Envers** must be aligned with the Hibernate core release line and Jakarta Persistence stack. Audit tables, revision metadata, custom listeners, soft deletes, rollbacks, and historical queries must be tested on migrated schemas.
- **Bytecode enhancement** must run via a compatible plugin/tool, produce right class files in clean CI builds, and be packaged/deployed consistently. Test lazy loading, dirty tracking, and association behaviors rather than trusting task logs alone.
- **Dependency graphs and classpaths** must have zero version conflicts, duplicate classes, or unexpected server-provided Hibernate modules.
- **Framework, JDK, JDBC driver, and database** are all part of the compatibility matrix. No standalone Hibernate version guarantees every integration will work.

The practical rule is to record actual versions, cross-check official support docs, align related artifacts, inspect runtime classpaths, run smoke/integration tests for each integration, and deploy via canary with a clear rollback plan. Whenever a combination lacks compatibility evidence, mark it unverified and resolve it before broad rollout. That makes Hibernate upgrades reproducible, observable, and controlled rather than relying on luck at startup.
