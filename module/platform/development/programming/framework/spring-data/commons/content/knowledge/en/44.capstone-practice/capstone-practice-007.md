# Writing a Shared Fragment and Verifying Dispatch Order

A repository can combine multiple capabilities: base store CRUD, query methods, supported executors, and application custom fragments. When extending a repository, simply having an implementation exist is not enough; you must know which fragment a method dispatches to and which domains a fragment can be reused across.

In the **Capstone Practice** chapter of the **SPRING_DATA_COMMONS** module, this lesson builds a multi-ID lookup fragment shared between two repositories, then creates a controlled method conflict to verify dispatch order. The practice connects the fragment mechanism with generics, metadata, CRUD, and store limits, while distinguishing implementation precedence from a business processing pipeline.

## 1. Practice Contract and Scope

Choose the `findExistingInOrder` capability: accept a list of IDs and return existing entities ordered by the first appearance of each ID in the input.

Specific rules:

1. Consider only entities with a `Long` identifier whose mapped ID property is named `id` in the JPA example.
2. Input list must not be `null`, must not contain `null`, and has at most `200` elements before deduplication.
3. Duplicate IDs produce at most one entity in the result.
4. Non-existent IDs are skipped.
5. An empty list returns an empty result without querying storage.
6. Results follow input order after deduplication, never relying on store return order.
7. No data writes are performed.

Logic example:

```text
Input:           [C, A, missing, B, A]
Expected result: [C, A, B]
```

`A`, `B`, and `C` are fixture labels, not hardcoded IDs.

### 1.1. An Intentional Scope Limit

This fragment is reusable across domains sharing the lesson's `Long` ID contract. It is not yet a generic lookup library for arbitrary ID types, composite keys, or every data model.

Reordering and input validation can stay store-independent. Actual entity loading is extracted into a gateway; the example gateway uses JPA. Thus, do not label an implementation using `EntityManager` as a universal persistence implementation for all datastores.

## 2. Practice Architecture

```text
ProductRepository or CustomerRepository
                  |
                  v
OrderedLookup<T>
                  |
                  v
OrderedLookupImpl<T>
                  |
                  v
LookupOrdering: validate, deduplicate, order by requested IDs
                  |
                  v
BatchLookupGateway
                  |
                  v
JpaBatchLookupGateway -> JPA -> test database
```

Select a configured JPA store along with a dedicated test database for the `Product` and `Customer` entities. Both entities have `Long` IDs and implement a small ID-reading contract:

```java
public interface Identified {

    Long getId();
}
```

The repository domain root remains `Product` or `Customer`. `Identified` simply gives the algorithm a typed way to read the ID; it does not turn entities into an optimized projection or a single shared domain root.

The code snippets are components of this practice. Entity mappings, fixture factories, and the datasource must be provided in the practice environment; this lesson does not assume these class names alone form a complete application.

## 3. Creating the Fragment Interface and Gateway

### 3.1. Interface Reused Across Repositories

```java
import java.util.List;

public interface OrderedLookup<T extends Identified> {

    List<T> findExistingInOrder(Class<T> domainType, List<Long> ids);
}
```

The `Class<T>` parameter makes the domain type explicit per call. For example, a repository binding `T` to `Product` accepts `Product.class` under the method's type contract.

This is a design choice so you do not need to store the current domain in a shared mutable field or infer it from proxy classes. Do not use raw types to pass an arbitrary class bypassing the generic contract.

### 3.2. Data-Loading Gateway

```java
import java.util.List;

public interface BatchLookupGateway {

    <T extends Identified> List<T> loadByIds(
            Class<T> domainType, List<Long> ids);
}
```

The gateway returns found entities without promising the same order as the ID list. The ordering algorithm lives in a separate component.

The example gateway only supports entities satisfying the stated mapping contract. For composite keys, different ID property names, or another store, a corresponding implementation and verification are needed.

## 4. Writing a Common Algorithm Testable in Isolation

```java
import org.springframework.stereotype.Component;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashMap;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;

@Component
public class LookupOrdering {

    private final BatchLookupGateway gateway;

    public LookupOrdering(BatchLookupGateway gateway) {
        this.gateway = gateway;
    }

    public <T extends Identified> List<T> load(
            Class<T> domainType, List<Long> ids, boolean reverse) {
        if (domainType == null || ids == null) {
            throw new IllegalArgumentException("Missing domain or ID list");
        }
        if (ids.size() > 200) {
            throw new IllegalArgumentException("Maximum 200 IDs per call");
        }

        LinkedHashSet<Long> uniqueIds = new LinkedHashSet<>();
        for (Long id : ids) {
            if (id == null) {
                throw new IllegalArgumentException("ID must not be null");
            }
            uniqueIds.add(id);
        }
        if (uniqueIds.isEmpty()) {
            return List.of();
        }

        List<T> loaded = gateway.loadByIds(
                domainType, new ArrayList<>(uniqueIds));
        Map<Long, T> byId = new HashMap<>();
        for (T entity : loaded) {
            if (entity == null || entity.getId() == null
                    || !uniqueIds.contains(entity.getId())) {
                throw new IllegalStateException("Gateway returned out-of-contract data");
            }
            if (byId.putIfAbsent(entity.getId(), entity) != null) {
                throw new IllegalStateException("Gateway returned duplicate ID");
            }
        }

        List<Long> requestedOrder = new ArrayList<>(uniqueIds);
        if (reverse) {
            Collections.reverse(requestedOrder);
        }

        List<T> result = new ArrayList<>();
        for (Long id : requestedOrder) {
            T entity = byId.get(id);
            if (entity != null) {
                result.add(entity);
            }
        }
        return List.copyOf(result);
    }
}
```

Notable decisions:

- `LinkedHashSet` deduplicates while preserving input order.
- The store receives only the set of IDs to load; results are never assumed ordered.
- No field like `currentDomain` holds per-call state.
- The `reverse` parameter supports the second variant in the dispatch experiment.
- It never loads the entire table and filters in memory.

This algorithm enforces a size bound per the practice contract. If a use case needs thousands of IDs, separately design batching, parameter limits, and multi-batch read semantics rather than arbitrarily removing the limit.

## 5. Implementing a Properly Scoped JPA Gateway

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Repository;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Repository
public class JpaBatchLookupGateway implements BatchLookupGateway {

    @PersistenceContext
    private EntityManager entityManager;

    @Override
    @Transactional(readOnly = true)
    public <T extends Identified> List<T> loadByIds(
            Class<T> domainType, List<Long> ids) {
        if (ids.isEmpty()) {
            return List.of();
        }

        String entityName = entityManager.getMetamodel()
                .entity(domainType).getName();

        return entityManager.createQuery(
                "select e from " + entityName + " e where e.id in (:ids)",
                domainType)
                .setParameter("ids", ids)
                .getResultList();
    }
}
```

This example retrieves the entity name from the metamodel and binds the ID list as a parameter. The `e.id` path relies on the lesson's mapping assumption; do not apply it verbatim to entities with different ID property names.

An appropriate persistence unit and transaction manager are required. If multiple stores or datasources exist, configure the gateway to target the right resource. `readOnly = true` expresses read intent; it does not create a universal guarantee that every datastore forbids writes or returns an identical snapshot.

The `IN` query must not be treated as the source of result ordering. `LookupOrdering` is what enforces the example's `C, A, B` contract.

## 6. Adding a Dispatch Trace for the Practice

To distinguish "looks like the right result" from "the right implementation was actually invoked", use a small probe in the practice environment:

```java
import org.springframework.stereotype.Component;

import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

@Component
public class DispatchProbe {

    private final ConcurrentLinkedQueue<String> calls =
            new ConcurrentLinkedQueue<>();

    public void record(String fragment) {
        calls.add(fragment);
    }

    public List<String> snapshot() {
        return List.copyOf(calls);
    }

    public void clear() {
        calls.clear();
    }
}
```

The probe is an observation tool for the exercise, not business auditing data. Tests sharing the same probe must be isolated rather than running concurrently and clearing each other's traces. When taking this design into a real application, replace it with appropriate observability or drop unnecessary instrumentation.

Primary fragment:

```java
import java.util.List;

public class OrderedLookupImpl<T extends Identified>
        implements OrderedLookup<T> {

    private final LookupOrdering ordering;
    private final DispatchProbe probe;

    public OrderedLookupImpl(LookupOrdering ordering, DispatchProbe probe) {
        this.ordering = ordering;
        this.probe = probe;
    }

    @Override
    public List<T> findExistingInOrder(Class<T> domainType, List<Long> ids) {
        probe.record("ordered");
        return ordering.load(domainType, ids, false);
    }
}
```

The implementation does not store a repository's `T` in mutable state. The domain type is passed on each invocation and checked against the gateway's mapping.

## 7. Composing the Same Fragment into Two Repositories

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, Long>, OrderedLookup<Product> {
}
```

```java
public interface CustomerRepository
        extends CrudRepository<Customer, Long>, OrderedLookup<Customer> {
}
```

The practice configuration must register:

- Mappings for `Product` and `Customer`, both implementing `Identified`.
- The JPA module's repository factory.
- The `LookupOrdering`, `DispatchProbe`, and `JpaBatchLookupGateway` beans.
- The `OrderedLookupImpl` fragment implementation within the appropriate discovery scope.

Under default conventions, the implementation name is formed from the **fragment interface** name plus the `Impl` postfix. Therefore, `OrderedLookup` maps to `OrderedLookupImpl`, without needing separate `ProductRepositoryImpl` and `CustomerRepositoryImpl` classes.

According to the [custom repository fragment model](https://docs.spring.io/spring-data/commons/reference/repositories/custom-implementations.html), multiple repositories can share the same fragment. Implementation classes must lie within the appropriate discovery or registration mechanism; distinguish component scanning for helper beans from fragment discovery.

### 7.1. Reusability Verification

Prepare `Product` A, B, C and `Customer` X, Y. Capture the actual IDs returned when creating fixtures.

Invoke:

```java
products.findExistingInOrder(Product.class, productIds);
customers.findExistingInOrder(Customer.class, customerIds);
```

Verify:

- Calling on `Product` returns only the expected `Product` instances.
- Calling on `Customer` returns only the expected `Customer` instances.
- Both calls follow the exact same deduplication, missing-ID skipping, and ordering rules.
- No domain state from the first call leaks into the subsequent call.

Having overlapping numeric IDs across both tables is useful to verify that `domainType` is genuinely honored rather than an implementation accidentally hardcoding `Product`.

## 8. Creating a Controlled Conflict to Observe Precedence

Add a second fragment with the exact same signature, but returning reversed order:

```java
import java.util.List;

public interface ReverseOrderedLookup<T extends Identified> {

    List<T> findExistingInOrder(Class<T> domainType, List<Long> ids);
}
```

```java
import java.util.List;

public class ReverseOrderedLookupImpl<T extends Identified>
        implements ReverseOrderedLookup<T> {

    private final LookupOrdering ordering;
    private final DispatchProbe probe;

    public ReverseOrderedLookupImpl(
            LookupOrdering ordering, DispatchProbe probe) {
        this.ordering = ordering;
        this.probe = probe;
    }

    @Override
    public List<T> findExistingInOrder(Class<T> domainType, List<Long> ids) {
        probe.record("reverse");
        return ordering.load(domainType, ids, true);
    }
}
```

Two experimental repositories differing only in fragment order:

```java
public interface ProductOrderedFirstRepository
        extends CrudRepository<Product, Long>,
                OrderedLookup<Product>,
                ReverseOrderedLookup<Product> {
}
```

```java
public interface ProductReverseFirstRepository
        extends CrudRepository<Product, Long>,
                ReverseOrderedLookup<Product>,
                OrderedLookup<Product> {
}
```

Both fragments share the same method signature and compatible return type, making the Java declarations valid. When composing the repository, Spring Data uses fragment declaration order to resolve the matching implementation; custom implementations also take higher precedence over base implementations and repository aspects as documented in the reference model.

### 8.1. Expectations for the Selected Input

With input `[C, A, missing, B, A]`:

| Repository | Expected result | Expected fragment trace |
| --- | --- | --- |
| `ProductOrderedFirstRepository` | C, A, B | ordered |
| `ProductReverseFirstRepository` | B, A, C | reverse |

These are expectations for the practice exercise that must be verified on your running configuration and version. They are not metrics collected from a test run here.

## 9. Verifying Through Real Repository Proxies

The following assertions use JUnit Jupiter. Assume fixtures created `aId`, `bId`, `cId`, and a guaranteed non-existent `missingId`; both repositories and `DispatchProbe` are injected in a real JPA test context.

```java
List<Long> request = List.of(cId, aId, missingId, bId, aId);

probe.clear();
List<Product> first = orderedFirst.findExistingInOrder(
        Product.class, request);

assertEquals(List.of(cId, aId, bId),
        first.stream().map(Product::getId).toList());
assertEquals(List.of("ordered"), probe.snapshot());

probe.clear();
List<Product> second = reverseFirst.findExistingInOrder(
        Product.class, request);

assertEquals(List.of(bId, aId, cId),
        second.stream().map(Product::getId).toList());
assertEquals(List.of("reverse"), probe.snapshot());
```

You can obtain `missingId` by saving and then deleting a separate fixture and syncing changes. Do not guess a large number assuming it does not exist.

When checking ordering, compare `List`s sequentially. Comparing `Set`s only checks membership, allowing both implementations to pass even when you are trying to differentiate dispatch policies.

### 9.1. Three Test Levels with Distinct Goals

| Level | Focus | What it does not prove |
| --- | --- | --- |
| `LookupOrdering` unit test | Input validation, deduplication, and ordering with a fake gateway | Repository discovery and dispatch |
| Gateway integration test | Query loads right entities by domain and ID | Fragment composition |
| Repository proxy integration test | Results plus implementation trace through real repository | Identical behavior for every query or every other store |

Instantiating `new OrderedLookupImpl(...)` directly in tests can be useful at the unit level. It cannot replace calling through the repository proxy when the goal is verifying composition.

### 9.2. Data and Probe Must Be Reset per Scope

Each test case needs isolated fixtures or an explicit reset mechanism. With JPA, consider flushing and clearing to avoid misreading stale state remaining only in the persistence context.

The probe is cleared before each observation block, and tests running in an experimental context must not be written to concurrently by other tests. A thread-safe queue does not automatically create event-ownership isolation across tests.

## 10. Fragment Order Is Not an Automatic Processing Chain

A common misconception:

```text
OrderedLookup -> ReverseOrderedLookup -> base CRUD
```

When multiple implementations provide the same signature, composition picks the winning implementation by precedence. It does not invoke `OrderedLookup` and then chain into `ReverseOrderedLookup` to combine both behaviors.

Observing only `"ordered"` in the first repository and only `"reverse"` in the second repository confirms this behavior.

### 10.1. If You Want Validate-Then-Save, Design an Explicit Coordination Path

Do not have a `Validation` fragment and an `Audit` fragment both declare `save` expecting both to execute sequentially. If a business pipeline is needed, express it through an orchestrating service or an implementation that calls its collaborators explicitly.

Nor should you place `@Order` on helper beans as a direct substitute for the composition order declared on the repository.

### 10.2. Overriding CRUD Requires More Care Than a New Method

A fragment can intentionally provide:

```java
public interface GuardedSave<T> {
    <S extends T> S save(S entity);
}
```

When composed properly with a matching signature, the custom implementation can take precedence over base `save`. That is a different extension experiment from the new read method in this lesson.

Never have a custom `save` call back into `repository.save(entity)` on the same repository proxy to "delegate downward": it can loop right back into the custom method and recurse. Calling base implementations or using persistence APIs must be designed per module while preserving new-entity detection, versioning, and auditing.

The baseline exercise uses a new method to observe composition without altering CRUD. If extending to override `save`, write dedicated cases for creation, update, and version errors.

## 11. Reusability Limits and Invocation Metadata

### 11.1. Shared Contract vs. Shared Persistence Implementation

`OrderedLookup` and `LookupOrdering` depend only on the `Identified` contract and the gateway. `JpaBatchLookupGateway` uses JPQL with `EntityManager`, making it JPA-specific.

When switching stores, keeping the algorithm does not mean keeping the same gateway. Re-verify how ID sets are queried, ID types, parameter limits, and module capabilities.

A shared fragment does not automatically enforce tenancy or access permissions either. If entities are tenant-scoped, the gateway or lookup contract must carry and enforce that predicate; this lesson assumes the practice dataset already has an established scope.

### 11.2. Why Does This Lesson Pass `Class<T>` Explicitly?

If you want to drop this parameter, an advanced approach uses repository invocation metadata to resolve the domain type. Spring Data provides invocation context APIs and the [RepositoryMetadataAccess](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/support/RepositoryMetadataAccess.html) marker in supported versions.

Invocation metadata is not exposed by default because it carries overhead. Accessing [RepositoryMethodContext](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/core/RepositoryMethodContext.html) also requires running inside an active repository call with an appropriately configured factory.

Do not call that context from a unit test invoking the implementation directly and assume data will always be present. Nor should you enable metadata on every repository just to solve a case where passing an explicit argument is simpler.

### 11.3. Statelessness Does Not Guarantee All Collaborators Are Safe

Having both implementations avoid storing the current domain in a field is a good trait for reuse. Gateways, probes, and other dependencies still have lifecycles that must be managed.

If caching is added later, include both the domain type and meaningful predicates in the cache key. Caching solely by numeric ID can mix up `Product` and `Customer` when two tables share matching IDs.

## 12. Practice Completion Test Suite

| Case | Expectation |
| --- | --- |
| Single domain with reversed IDs | Results match input order, not database order |
| Duplicate IDs | Each existing ID appears only once |
| Missing IDs | Skipped while remaining items stay in order |
| Empty list | Empty result without calling the gateway |
| `null` or over 200 elements | Rejected per input contract |
| `Product` then `Customer` | Does not reuse the wrong domain from the prior call |
| Two fragments, `OrderedLookup` first | Normal order, trace contains only `ordered` |
| Swapped fragment order | Reversed order, trace contains only `reverse` |
| Wrong postfix or out-of-scope implementation | Verification case shows fragment was not composed as intended |
| Base CRUD | Still saves and finds by ID accurately when not intentionally overridden |

When a case fails, isolate the layer first: algorithm, gateway, discovery, or dispatch. Do not reorder interfaces to hide a gateway returning the wrong domain, or mock the repository to bypass an unloaded fragment.

The complete outcome of this lesson is a reusable capability with a clear contract and observable dispatch evidence through a real repository. The practitioner must be able to explain which implementation a method routes to, why the competing implementation did not run, and which parts must change when switching stores. That forms the foundation for extending repositories while keeping CRUD, queries, and related metadata clear.
