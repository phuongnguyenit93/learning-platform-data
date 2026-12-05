# Comparing Callbacks, Projections, Aggregate Boundaries, and New Features by Version

When upgrading Spring Data Neo4j (SDN), several differences go beyond renaming packages or annotations. How SDN tracks entity lifecycles, how repositories build queries, how projections limit the loaded graph, and how mapping stops at aggregate boundaries all directly affect read/write behavior. If you only fix imports so the code compiles without checking these differences, the application may drop callbacks, load too many relationships, or overwrite unhydrated data.

This lesson compares SDN 5.x, 6.x, 7.x, and 8.x, focusing on callbacks, projections, aggregate roots, and aggregate boundaries. The goal is to identify which APIs need replacement, which features appeared in which version, and what tests to run before promoting an upgrade to production.

## 1. Change Map Across SDN Generations

| Generation | Mapping Foundation | Main Lifecycle | Projections and Aggregates | What to Watch When Upgrading |
| --- | --- | --- | --- | --- |
| SDN 5.x | Neo4j-OGM, `SessionFactory`, `Session`, OGM annotations | OGM events: `PRE_SAVE`, `POST_SAVE`, `PRE_DELETE`, `POST_DELETE` | Repository aggregate roots and Spring Data projections; no `@Node.aggregateBoundary` yet | Callbacks/events are tied to OGM `Session`; custom Cypher via `session.query()` does not emit OGM persistence events |
| SDN 6.0–6.0.1 | Mapping integrated into Spring Data, Neo4j Java Driver, `Neo4jClient`/`Neo4jTemplate` | Imperative/reactive entity callbacks introduced in SDN | Interface/DTO/dynamic projections; graph mapping by domain type | Major migration from SDN+OGM; new callback API stabilized in 6.0.2 |
| SDN 6.0.2–6.0.x | SDN 6 architecture | Imperative/reactive `BeforeBindCallback` in new package | Read projections by domain type; `saveAs` persistence projection not yet available | Old callback package under `repository.event` and default callback registrar deprecated |
| SDN 6.1–6.3 | Continuation of SDN 6 architecture | `AfterConvertCallback` shared across imperative/reactive from 6.3 | `saveAs(entity, Projection.class)` from 6.1; predicate-based `saveAs` from 6.3 | Entities can be saved by projection, though the returned object may not be fully hydrated |
| SDN 7.x | Continuation of SDN 6 mapping and Driver architecture | Preserves new callback API, imperative/reactive | Interface, DTO, dynamic, multi-level projections, and projection persistence | Verify Spring Data/Spring Framework/Driver via BOM; no aggregate boundary API like the 8.0 line yet |
| SDN 8.0+ | Continuation of modern SDN APIs | Callback and projection APIs continue to be maintained | Adds `@Node(aggregateBoundary = ...)` to limit traversal and mapping at entity boundaries | Review declared boundaries because they alter data loaded and written through graph mapping |

These milestones highlight key API changes, not a complete compatibility table across all Neo4j Server, Java, Spring Boot, and Driver versions. During an actual upgrade, use the Spring Boot BOM or Spring Data release train as your primary dependency management source; do not upgrade SDN, Spring Data Commons, and Neo4j Java Driver independently with mismatched versions.

## 2. SDN 5.x: Neo4j-OGM-Based Lifecycle

SDN 5.x uses Neo4j-OGM as its object-graph mapping layer. Domain models typically use OGM annotations such as `@NodeEntity`, `@RelationshipEntity`, `@StartNode`, and `@EndNode`. `SessionFactory` creates `Session` instances, and OGM manages synchronizing the object graph with Neo4j.

Neo4j-OGM provides four lifecycle events:

| OGM Event | Timing |
| --- | --- |
| `PRE_SAVE` | Before saving an entity |
| `POST_SAVE` | After saving an entity |
| `PRE_DELETE` | Before deleting an entity |
| `POST_DELETE` | After deleting an entity |

Events can be fired for nodes, relationships, and related objects affected by save/delete operations. They fire only when using OGM `Session.save()` or `Session.delete()`. Executing Cypher directly via `Session.query()` does not trigger these persistence events.

Example listener using the legacy OGM API:

```java
import org.neo4j.ogm.session.event.Event;
import org.neo4j.ogm.session.event.EventListener;

public class ProductOgmListener implements EventListener {

    @Override
    public void onPreSave(Event event) {
        Object entity = event.getObject();
        // Validate or prepare entity before OGM saves it.
    }

    @Override
    public void onPostSave(Event event) {
        Object entity = event.getObject();
        // React after OGM saves the entity.
    }

    @Override
    public void onPreDelete(Event event) {
        // Handle before OGM deletes the object.
    }

    @Override
    public void onPostDelete(Event event) {
        // Handle after OGM deletes the object.
    }
}
```

This is an example for legacy SDN+OGM code. Do not carry Neo4j-OGM's `EventListener` into SDN 6+ and expect repositories or `Neo4jClient` to invoke it. After removing OGM, lifecycles and callbacks should migrate to Spring Data `EntityCallback` or appropriate application/domain events.

## 3. SDN 6+: Major Mapping and Callback Changes

SDN 6 is an architectural major release. OGM functionality moved into Spring Data Neo4j's own mapping infrastructure; applications operate through the Neo4j Java Driver, `Neo4jClient`, `ReactiveNeo4jClient`, `Neo4jTemplate`, and `ReactiveNeo4jTemplate`. SDN 6 also supports imperative and reactive transactions, immutable entities, and Java record mapping.

Common changes when migrating from SDN 5:

| SDN 5.x | SDN 6+ |
| --- | --- |
| `org.neo4j.ogm.annotation.NodeEntity` | `org.springframework.data.neo4j.core.schema.Node` |
| `@RelationshipEntity` | `@RelationshipProperties` |
| `@StartNode`, `@EndNode` | `@TargetNode` with mapped relationship property |
| OGM `SessionFactory` / `Session` | Neo4j `Driver`, SDN `Neo4jClient`, `Neo4jTemplate` |
| OGM `EventListener` | Spring Data `EntityCallback` or application/domain events |
| OGM session query | `Neo4jClient` or custom repository queries |

Not every API has a one-to-one replacement. Migrate by intent: modify entities before writing using `BeforeBindCallback`; enrich data after mapping using `AfterConvertCallback`; publish business notifications using domain/application events; queries not returning domain entities can use `Neo4jClient` and DTO mapping.

## 4. New Callback: `BeforeBindCallback`

`BeforeBindCallback<T>` is invoked before SDN converts an entity into a record/map for binding to a write statement. The callback receives the entity and must return the entity to continue through the persistence pipeline. You can return the modified instance itself or a new instance if the entity is immutable.

This API reached stable status in SDN 6.0.2. The correct package is:

```java
org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback
```

Example normalizing a product name before saving:

```java
import org.springframework.core.annotation.Order;
import org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback;
import org.springframework.stereotype.Component;

@Component
@Order(100)
public class NormalizeProductCallback implements BeforeBindCallback<Product> {

    @Override
    public Product onBeforeBind(Product product) {
        product.setName(product.getName().trim());
        return product;
    }
}
```

Callbacks are discovered as Spring beans in the application context. There is no need to register them with an OGM `SessionFactory`. For immutable entities, create and return a new instance containing all fields to persist; if you ignore the return value or forget to copy fields, saved data may be incomplete.

### 4.1. Post-Mapping Callback: `AfterConvertCallback`

`AfterConvertCallback<T>`, introduced in SDN 6.3.0, is invoked after a record has been converted into an entity and its associations have been processed. It is useful for adding computed values or normalizing objects after reading. This API has no separate reactive counterpart and is used for both imperative and reactive workloads:

```java
import org.springframework.data.neo4j.core.mapping.Neo4jPersistentEntity;
import org.springframework.data.neo4j.core.mapping.callback.AfterConvertCallback;
import org.springframework.stereotype.Component;
import org.neo4j.driver.types.MapAccessor;

@Component
public class ProductAfterConvertCallback implements AfterConvertCallback<Product> {

    @Override
    public Product onAfterConvert(
        Product product,
        Neo4jPersistentEntity<Product> entity,
        MapAccessor source
    ) {
        product.setDisplayName(product.getName().toUpperCase());
        return product;
    }
}
```

Verify the callback signature against the API of the SDN version in use. Do not copy a callback from a different major version just because the interface name looks identical. Avoid placing side effects such as sending emails or making HTTP calls inside read/write callbacks; callbacks should focus on entity mapping.

### 4.2. Imperative and Reactive Callbacks Are Not Interchangeable

SDN provides two sets of pre-bind callbacks and one shared post-convert callback:

| Callback | Imperative | Reactive |
| --- | --- | --- |
| Before bind | `BeforeBindCallback<T>` | `ReactiveBeforeBindCallback<T>` |
| After convert | `AfterConvertCallback<T>` | Shared `AfterConvertCallback<T>` |
| Return value | Entity | Reactive before-bind callback returns `Publisher`/reactive type; `AfterConvertCallback` returns entity |

For pre-bind callbacks, reactive persistence consults `ReactiveBeforeBindCallback`; do not implement the imperative callback and expect `ReactiveNeo4jRepository` to invoke it automatically. `AfterConvertCallback` is the exception: the same callback serves both workloads. Do not call `.block()` inside a reactive callback to wait on synchronous logic; compose into `Mono`/`Flux` within the pipeline.

Reactive before-bind callback example:

```java
import org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback;
import org.springframework.stereotype.Component;
import reactor.core.publisher.Mono;

@Component
public class ReactiveNormalizeProductCallback
        implements ReactiveBeforeBindCallback<Product> {

    @Override
    public Mono<Product> onBeforeBind(Product product) {
        return Mono.fromSupplier(() -> {
            product.setName(product.getName().trim());
            return product;
        });
    }
}
```

## 5. Legacy Callback Package Change in SDN 6.0.2

In early SDN 6.0 releases, some new callbacks resided under `org.springframework.data.neo4j.repository.event`. Starting in SDN 6.0.2, that package was deprecated and callbacks officially moved to `org.springframework.data.neo4j.core.mapping.callback`.

| Old API | API to Use Since 6.0.2 |
| --- | --- |
| `org.springframework.data.neo4j.repository.event.BeforeBindCallback` | `org.springframework.data.neo4j.core.mapping.callback.BeforeBindCallback` |
| `org.springframework.data.neo4j.repository.event.ReactiveBeforeBindCallback` | `org.springframework.data.neo4j.core.mapping.callback.ReactiveBeforeBindCallback` |
| `org.springframework.data.neo4j.repository.event.AuditingBeforeBindCallback` | `org.springframework.data.neo4j.core.mapping.callback.AuditingBeforeBindCallback` |
| `org.springframework.data.neo4j.repository.event.ReactiveAuditingBeforeBindCallback` | `org.springframework.data.neo4j.core.mapping.callback.ReactiveAuditingBeforeBindCallback` |
| `Neo4jDefaultCallbacksRegistrar` | No manual registration needed; infrastructure registers default callbacks automatically |

When upgrading from SDN 6.0.1 or earlier to 6.0.2+, search for all `repository.event` imports and switch to the new package. Do not keep declaring the deprecated default callback registrar merely to enable auditing.

## 6. Callbacks, Application Events, and Domain Events Serve Different Purposes

Not every action after saving an entity belongs in an entity callback:

| Mechanism | When to Use | Characteristics |
| --- | --- | --- |
| `BeforeBindCallback` | Modify an entity right before persistence | Runs inside the persistence pipeline, returns the entity to be written |
| `AfterConvertCallback` | Modify an entity after reading and mapping | Runs after the entity and associations are converted |
| Spring application event | Notify another component of an event | Can be configured asynchronously; not suitable by default for logic that must run synchronously with persistence |
| `@DomainEvents` on aggregate root | Emit domain events from repository operations | Tied to aggregate root; can clean up events after publishing via `@AfterDomainEventPublication` |

Example aggregate root publishing a domain event:

```java
import java.util.Collection;
import java.util.List;

import org.springframework.data.domain.AfterDomainEventPublication;
import org.springframework.data.domain.DomainEvents;

public class PurchaseOrder {

    private String orderNumber;

    private final List<Object> domainEvents = new java.util.ArrayList<>();

    public void confirm() {
        // Update domain state...
        domainEvents.add(new PurchaseOrderConfirmed(orderNumber));
    }

    @DomainEvents
    Collection<Object> domainEvents() {
        return List.copyOf(domainEvents);
    }

    @AfterDomainEventPublication
    void clearDomainEvents() {
        domainEvents.clear();
    }
}

record PurchaseOrderConfirmed(String orderNumber) {
}
```

`@DomainEvents` is invoked by Spring Data when repositories execute operations such as `save`, `saveAll`, `delete`, and `deleteAll`. If you need guarantees aligned with commit boundaries, design appropriate transaction/event publication—such as transactional event listeners or an outbox; do not treat `@DomainEvents` itself as an exactly-once message broker.

## 7. Projections: Limiting Returned Data

Repositories normally return the declared domain type. Projections let you return a smaller view to reduce the properties and relationships transferred over Bolt, especially when an entity has many associations.

SDN supports interface-based projections, class-based/DTO projections (including Java records), closed/open projections, dynamic projections, and multi-level projections.

Projections are built against the repository's domain type. Interface projections create proxies whose accessors must match entity properties. DTO projections instantiate value objects directly without proxies.

### 7.1. Interface-Based Projections

Example fetching only order summary fields and customer display name:

```java
public interface OrderSummary {

    String getOrderNumber();

    String getStatus();

    CustomerSummary getCustomer();

    interface CustomerSummary {
        String getDisplayName();
    }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PurchaseOrderRepository
        extends Neo4jRepository<PurchaseOrder, Long> {

    List<OrderSummary> findByStatus(String status);
}
```

SDN creates a projection proxy backed by `PurchaseOrder`. Accessors such as `getOrderNumber()` and `getStatus()` must correspond to properties on the domain type; nested projections can restrict fields on `Customer`.

### 7.2. Closed and Open Projections

Closed projections declare only accessors matching existing properties on the aggregate. SDN knows the exact properties required and can optimize the generated query.

Open projections use `@Value`/SpEL to compute properties from `target`:

```java
import org.springframework.beans.factory.annotation.Value;

public interface CustomerNameView {

    @Value("#{target.firstName + ' ' + target.lastName}")
    String getFullName();
}
```

Because SpEL can access any property on `target`, SDN cannot narrow the query to a small field list as with closed projections. If you only need to concatenate two fields already included in the projection, consider a `default` method instead of SpEL.

### 7.3. DTO Projections and Custom Queries

DTO projections fit responses with aggregated values or fields not on the entity:

```java
public record OrderReportRow(
    String orderNumber,
    long lineCount,
    long totalQuantity
) {
}
```

The query must return aliases matching the component names exactly:

```java
@Query("""
    MATCH (o:PurchaseOrder {status: $status})
    OPTIONAL MATCH (o)-[:CONTAINS]->(line:OrderLine)
    RETURN o.orderNumber AS orderNumber,
           count(line) AS lineCount,
           coalesce(sum(line.quantity), 0) AS totalQuantity
    """)
List<OrderReportRow> findReportRows(String status);
```

With custom queries, a DTO can include properties beyond the domain type if the returned record contains matching field names. Extra properties must be simple types or known persistent entities; maps are not supported like regular DTO properties. Use explicit aliases to avoid mapping errors.

### 7.4. Dynamic and Multi-Level Projections

Dynamic projections allow choosing the return type at call time:

```java
<T> List<T> findByStatus(String status, Class<T> projectionType);
```

For instance, callers can pass `PurchaseOrder.class` or `OrderSummary.class`. Do not override `findAll()` from the base repository and change its return type expecting a projection; base methods still dispatch to the base implementation. Define dedicated query methods or use `@Query` appropriately.

Multi-level projections can nest other projections to constrain each layer. SDN does not traverse infinite graph loops; projection queries are generated along acyclic paths. `RelationshipProperties` are also treated as entities when applying projections.

## 8. Projections Are Not Just for Reads: `saveAs`

Starting in SDN 6.1, `Neo4jTemplate`/`Neo4jOperations` can use a projection as a blueprint for save operations:

```java
OrderWriteView saved =
    neo4jTemplate.saveAs(order, OrderWriteView.class);
```

Projections can restrict which properties and relationships are updated. The predicate-based `saveAs(entity, includeProperty)` API was introduced in SDN 6.3 and acts like a dynamic projection on write.

Important notes:

- To update properties of a related entity, include the association property in the projection/predicate.
- The object returned from a projection save may not be fully hydrated.
- Do not pass that partial returned object into another full save without reloading the required data first.
- If a relationship is omitted from the projection, write operations may alter or remove relationships unintentionally depending on persistence semantics.

When migrating from SDN 6.1/6.3 to 7.x or 8.x, test `saveAs` calls on graphs with multiple relationships. Do not treat read projections and write projections as equally harmless operations.

## 9. Aggregate Roots in Spring Data Neo4j

A repository manages a domain type treated as the aggregate root. For example, `PurchaseOrderRepository` manages `PurchaseOrder`; entities/relationships mapped from `PurchaseOrder` form the graph that SDN loads or saves according to the domain model.

In a graph database, a node may be referenced by many other nodes. If every relationship is modeled bidirectionally and mapping traverses the entire graph, queries may load excessive data or hit large multi-branch subgraphs. An aggregate root is therefore the starting point of persistence operations, not a claim that all connected nodes belong exclusively to one root.

For instance, a `Customer` may relate to many `PurchaseOrder` nodes. When loading a `PurchaseOrder`, the application might only need the `Customer` ID to link the graph, without loading the customer's entire profile and all other orders.

```mermaid
flowchart TD
    O[PurchaseOrder aggregate root] --> L1[OrderLine]
    O --> L2[OrderLine]
    O --> C[Shared Customer]
    C --> O2[Another PurchaseOrder]
    C --> O3[Another PurchaseOrder]
```

Do not turn the graph into an unbounded bidirectional object graph. Choose relationship directions per use case and use projections or aggregate boundaries to bound hydrated data.

## 10. `aggregateBoundary` in SDN 8.0+

SDN 8.0 adds `aggregateBoundary` on `@Node`. This attribute accepts one or more classes considered boundaries during mapping. When SDN encounters a boundary entity, it uses only that entity's `@Id` and does not traverse further relationships or fetch other properties.

Example where `PurchaseOrder` keeps its link to `Customer` without hydrating the entire `Customer`:

```java
import java.util.List;

import org.springframework.data.neo4j.core.schema.GeneratedValue;
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;
import org.springframework.data.neo4j.core.schema.Relationship;

@Node(aggregateBoundary = {Customer.class})
public class PurchaseOrder {

    @Id
    @GeneratedValue
    private Long id;

    private String orderNumber;

    private String status;

    @Relationship(type = "PLACED_BY")
    private Customer customer;

    @Relationship(type = "CONTAINS")
    private List<OrderLine> lines;
}
```

`Customer` remains its own separate node entity:

```java
@Node
public class Customer {

    @Id
    private String customerId;

    private String displayName;

    private String email;
}
```

With the boundary on `PurchaseOrder`, SDN uses only `Customer`'s ID when crossing that association; it does not load `Customer` properties or continue traversing `Customer`'s graph. If a use case needs `displayName`, use an appropriate projection or a separate query to fetch the `Customer` view.

`aggregateBoundary` is not a transaction boundary, database boundary, or security boundary. It does not start separate transactions, enforce access control, or prevent custom Cypher from accessing the graph. It is a mapping rule that limits the portion of the graph tracked by SDN during entity operations.

### 10.1. Projections and Aggregate Boundaries Can Work Together

Projections limit data for a single query/result type. Aggregate boundaries declare traversal limits at the entity mapping level. An interface projection can still request additional properties or relationships of an entity placed at a boundary; that projection can reach beyond the declared boundary. Always inspect actual queries and projections rather than assuming an aggregate boundary blocks every data-loading path.

### 10.2. When Should You Use an Aggregate Boundary?

| Situation | How to Handle It |
| --- | --- |
| Related entity has many graph branches and only its ID is needed | Use an aggregate boundary |
| Screen needs a small set of fields varying by use case | Use an interface/DTO projection |
| Report needs counts/sums or computed fields | Use a custom query and DTO projection |
| Business flow must update multiple independent aggregates | Design clear services/transactions; do not use boundaries in place of transactions |
| Query needs custom data beyond domain mapping | Use `Neo4jClient` with custom mapping |

## 11. Distinguishing Aggregate Root, Aggregate Boundary, and Projection

| Concept | What Does It Determine? | Scope |
| --- | --- | --- |
| Aggregate root | Which domain type a repository starts persistence/queries from | Domain/repository |
| `aggregateBoundary` | Whether mapping stops traversal and keeps only the ID of certain classes | Entity mapping |
| Projection | Which properties and relationships a query/save operation needs | Per query or save operation |
| Transaction boundary | Which changes commit/roll back together | Transaction manager |

For example, `PurchaseOrder` is the repository's aggregate root. `Customer` may be an aggregate boundary so only its ID is retained in `PurchaseOrder`'s mapping. `OrderSummary` is a projection for the UI. These three concepts can coexist without replacing one another.

## 12. New Features to Cross-Check by Version

| Feature | Version Milestone | Upgrade Implication |
| --- | --- | --- |
| SDN no longer depends on standalone Neo4j-OGM | SDN 6.0 | Migrate `Session`/OGM to Driver, Client, Template, and Spring Data mapping |
| Reactive transactions and reactive repositories | SDN 6.0 | Imperative and reactive can coexist in one binary; pick the right APIs |
| Immutable entities and Java record mapping | SDN 6.0 generation; Java 15 records were still in preview when SDN 6.0 launched | Review constructors, property population, and callbacks returning new instances; Java 8 projects use immutable classes/withers instead of records |
| New callback APIs | `BeforeBindCallback` stable from SDN 6.0.2; `AfterConvertCallback` from SDN 6.3 | Move old `repository.event` package to `core.mapping.callback`; `AfterConvertCallback` has no separate reactive counterpart |
| `saveAs(entity, Projection.class)` | SDN 6.1 | Projections can act as persistence blueprints |
| Predicate-based `saveAs` | SDN 6.3 | Fields to save can be specified via predicates |
| `@Node.aggregateBoundary` | SDN 8.0 line | Limits traversal and mapping at boundary classes |
| Multi-level projections and relationship properties | SDN 6+; continued in 7.x/8.x | Review graph depth, aliases, and relationships actually loaded |

Do not read this table as an exhaustive list of every feature in each major release. It focuses on APIs directly related to callbacks, projections, and aggregate boundaries. When reading patch/minor release notes, also check deprecations, mapping bug fixes, and Driver compatibility.

## 13. Migration Process from SDN 5.x to SDN 6+

This is the largest migration step because the entire mapping stack changes:

1. Record all Neo4j-OGM dependencies, drivers, and transports currently in use.
2. List all entities using OGM annotations, relationship entities, custom converters, and ID strategies.
3. List all `EventListener`, `@PostLoad`, OGM events, and `Session.query()` call sites.
4. Migrate mapping annotations to `org.springframework.data.neo4j.core.schema`.
5. Replace `SessionFactory`/`Session` with Driver, Client, Template, and repository infrastructure.
6. Migrate pre-save events to `BeforeBindCallback`; migrate post-mapping events to `AfterConvertCallback` if matching the lifecycle.
7. Migrate reactive workloads to their corresponding reactive callbacks.
8. Audit projections and custom queries to ensure domain entities are not under-hydrated.
9. Re-test transactions, relationship directions, optimistic locking, and ID generation.
10. Run integration tests against the exact Neo4j server/Driver compatible with the new release train.

In particular, OGM events used to fire for multiple related objects during a single save. The new `BeforeBindCallback<T>` is bound to a specific domain type and runs at the checkpoint before binding the entity. Do not assume the callback invocation count or the set of objects receiving callbacks will match legacy OGM events identically; write tests verifying every side effect that must be preserved.

## 14. Migration Process from SDN 6.x to 7.x/8.x

For minor/major upgrades within modern SDN's architecture, you do not have to rewrite all mappings as when leaving OGM, but you still need to check:

- Do callbacks use the new package, or do they still import deprecated packages?
- Do imperative and reactive callbacks match the persistence API in use?
- Do projection interfaces have getters matching domain properties?
- Do DTO constructor/component names match aliases in custom queries?
- Do write projections persist all required relationships?
- Is `@Node.aggregateBoundary` supported by the target version?
- Do boundaries change graph hydration for entities shared across multiple repositories?
- Does any custom `@Query` return a partial domain object that is later passed to a full save?
- Are Driver, Spring Data Commons, Spring Framework, and Spring Boot aligned under the BOM?

When upgrading from SDN 7.5 to 8.0+, review entities where `aggregateBoundary` is added. When upgrading from 6.0.1 to 6.0.2+, fix deprecated callback imports. When upgrading from 6.0 to 6.1 or 6.3, consider `saveAs` where needed; there is no need to convert every repository to projection persistence.

## 15. Common Post-Upgrade Errors

| Symptom | Common Cause | How to Handle It |
| --- | --- | --- |
| Callbacks are no longer invoked | Still using OGM `EventListener` after moving to SDN 6+ | Switch to `BeforeBindCallback`/`AfterConvertCallback` |
| Reactive callbacks do not run | Only registered imperative callbacks | Implement the corresponding reactive callback |
| Compile warnings about deprecated callbacks | Importing from `repository.event` | Switch to `core.mapping.callback` |
| Immutable entity misses callback changes | Callback mutates object or ignores returning a new instance | Return the newly constructed instance |
| DTO projection has null fields | Query aliases do not match constructor/component names | Match aliases precisely to the DTO |
| Interface projection misses properties | Getter does not match property in domain type | Fix the accessor or use a DTO/custom query |
| Queries still load too deep into the graph | Broad projections or bidirectional relationship mappings | Use narrower projections, aggregate boundaries, or dedicated queries |
| Projection save drops relationships | Projection omitted associations that needed to stay | Load and include all required associations before saving |
| Custom query returns partial entity and save loses data | SDN treats domain models as the desired state to persist | Return projections/DTOs or hydrate fully before writing |
| `aggregateBoundary` fails to compile | Running an SDN version prior to 8.0 | Upgrade to a supported version or use projections |
| Transactions/callbacks behave differently than before | Changes in persistence API and transaction manager | Test against real Neo4j with realistic transaction boundaries |

## 16. Pre-Completion Migration Checklist

1. Clearly identify current and target SDN major/minor versions.
2. Use a proper dependency BOM instead of pinning incompatible versions individually.
3. Ensure no Neo4j-OGM imports remain in SDN 6+ modules once migrated away from OGM.
4. Ensure no callbacks remain in packages deprecated since SDN 6.0.2.
5. Ensure imperative/reactive callbacks match the repositories/template in use.
6. Ensure callbacks return the proper instance to persist, especially for immutable entities.
7. Ensure projection interface accessors match domain properties.
8. Ensure DTO projection constructors/components match query aliases exactly.
9. Ensure custom query projections return all required data; never save partial objects as full entities.
10. Ensure projection persistence updates only intentionally selected fields/relationships.
11. Design aggregate roots and graph relationships per use case without loading the entire graph.
12. Use `aggregateBoundary` only on supported versions and back it with mapping tests.
13. Test save/load/delete, auditing, optimistic locking, and relationship directions.
14. Check query counts, graph depth, and performance before and after upgrading.
15. Verify domain events, transaction commit/rollback, and external side effects.

## Conclusion

When comparing SDN across versions, treat SDN 5.x OGM events and SDN 6+ `EntityCallback`s as two different lifecycles. The new callbacks stabilized in SDN 6.0.2; projection-based `saveAs` appeared in 6.1 and predicate-based save projections in 6.3. Projections constrain properties/relationships per query or save operation, while aggregate roots define repository entry points. Starting in SDN 8.0, `@Node.aggregateBoundary` adds a way to limit traversal and mapping at related entities. Safe upgrades require verifying callbacks, projection aliases, graph depth, relationship persistence, and transaction behavior together on the exact target SDN/Driver versions.

## References

- [Spring Data Neo4j 5.0.5 — Neo4j-OGM persistence events](https://docs.spring.io/spring-data/neo4j/docs/5.0.5.RELEASE/reference/pdf/spring-data-neo4j-reference.pdf)
- [Neo4j — Spring Data Neo4j 6 major version and architecture](https://neo4j.com/docs/getting-started/languages-guides/java/spring-data-neo4j/)
- [Spring Data Neo4j 6.0.2 API — `BeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/docs/6.0.2/api/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j 6.0.x API — Deprecated callback types](https://docs.spring.io/spring-data/neo4j/docs/6.0.x/api/deprecated-list.html)
- [Spring Data Neo4j 7.5.13 API — `Neo4jOperations.saveAs`](https://docs.spring.io/spring-data/neo4j/reference/7.5/api/java/org/springframework/data/neo4j/core/Neo4jOperations.html)
- [Spring Data Neo4j 7.5.13 API — `BeforeBindCallback`](https://docs.spring.io/spring-data/neo4j/reference/7.5/api/java/org/springframework/data/neo4j/core/mapping/callback/BeforeBindCallback.html)
- [Spring Data Neo4j 8.1.0 API — `AfterConvertCallback`](https://docs.spring.io/spring-data/neo4j/reference/api/java/org/springframework/data/neo4j/core/mapping/callback/AfterConvertCallback.html)
- [Spring Data Neo4j 8.0.9 API — `@Node.aggregateBoundary`](https://docs.spring.io/spring-data/neo4j/reference/8.0/api/java/org/springframework/data/neo4j/core/schema/Node.html)
- [Spring Data Neo4j 8.2.0 — Projections and aggregate boundaries](https://docs.spring.io/spring-data/neo4j/reference/projections/sdn-projections.html)
- [Spring Data Neo4j 8.2.0 — Repository projections](https://docs.spring.io/spring-data/neo4j/reference/repositories/projections.html)
- [Spring Data Commons — Entity callbacks](https://docs.spring.io/spring-data/commons/reference/entity-callbacks.html)
