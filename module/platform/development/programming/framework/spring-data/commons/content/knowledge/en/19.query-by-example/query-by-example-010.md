# Distinguishing Query Probe Objects from Writable Entities

Query by Example (QBE) uses a sample object, called a **probe**, to express the values to search for. The probe typically shares the same Java type as the entity managed by the repository. This exact type similarity easily leads to a dangerous mistake: an object meant for searching gets passed into a write path as if it were a complete, valid entity authorized for update.

In Spring Data Commons, `Example<T>` and `ExampleMatcher` describe queries. They do not validate a write operation, do not grant permission to modify data, and do not turn the probe into a read-only object. This lesson clarifies that boundary so search and write flows through repositories are structured with proper responsibilities, accounting for each store's object lifecycle.

## 1. Same Java Type, Different Roles

Suppose the repository manages `Customer`. A search request carrying only name and active status can be turned into:

```java
Customer probe = new Customer();
probe.setName("Linh");
probe.setActive(Boolean.TRUE);

Example<Customer> example = Example.of(probe);
```

This object may lack an identifier, fields required at creation time, a version used for optimistic locking, or values that must be preserved during updates. Missing those details can be completely reasonable for a query.

Meanwhile, an entity entering a write flow must satisfy the requirements of that specific operation. Creation and update also have different requirements.

| Object or Role | Purpose | What Cannot Be Inferred Automatically |
| --- | --- | --- |
| Filter DTO | Receives permitted search criteria | Not sufficient data to create or update an entity |
| Probe of type `Customer` | Supplies sample values for QBE | Does not prove the entity is valid to write |
| `Example<Customer>` | Combines probe with matching rules | Does not grant write permission or lock the probe |
| Entity read from repository | Represents data read per store mapping | Does not automatically prove caller is allowed to modify it |
| Entity prepared for creation | Holds initial business state | Not valid merely because it was instantiated with `new` |
| Entity updated under control | Holds changes verified appropriately | Still requires store write and concurrency mechanisms |

"Allowed to be written" covers at least three aspects: the operation is permitted by business rules, the caller has authorization to perform it, and the object's state fits the storage mechanism. The compiler checks none of these three merely through the `Customer` type.

## 2. `Example` Neither Deep-Copies Nor Protects the Probe

Think of `Example` as a query configuration consisting of a probe and a matcher. Do not treat `Example.of(...)` as taking a deep snapshot of the entire entity.

```java
Customer probe = new Customer();
probe.setCity("Hà Nội");

Example<Customer> example = Example.of(probe);

// Mutates the very object referenced by example.
probe.setCity("Đà Nẵng");
```

In the `Example` API, `getProbe()` exposes the probe again. Therefore, even though `Example` and `ExampleMatcher` configurations are immutable, a mutable probe can still be modified through its reference. Changing values before the repository builds the query can change the effective criteria.

Good practice is:

- Create a dedicated probe for each search.
- Finish assigning values before creating and executing the `Example`.
- Do not use a probe as a stateful object shared across requests.
- Do not pass a probe over to a creation or update service.
- Reuse a matcher only when its configuration and callbacks are safe to share.

Do not try to "mark read-only" by wrapping an entity in `Example`. That abstraction is not meant to guard setters or prevent `save(...)` from accepting an entity.

## 3. Why `save(probe)` Can Cause Unintended Consequences

Consider the snippet:

```java
Customer probe = new Customer();
probe.setCity("Đà Nẵng");

Iterable<Customer> matches = repository.findAll(Example.of(probe));

// Wrong responsibility: probe only holds a search criterion.
repository.save(probe);
```

The `save` call does not know the variable is named `probe` or that it was created for searching. It accepts an entity matching the repository's type and processes it according to mapping, new-state detection, and the implementation's save behavior.

Possible consequences include:

- Inserting a new record containing only a few search values.
- Being rejected for missing required fields or violating constraints.
- Updating or overwriting existing data if the object carries a matching identifier.
- Losing data on properties absent from the search form, depending on the store's write mechanism.

Do not assume that `null` properties on an entity passed to `save(...)` always mean "keep the old value." `save(...)` is not a universal PATCH contract over non-null fields. How nulls, aggregates, and related objects are handled depends on the store and mapping.

### 3.1. Having an Identifier Does Not Equal Update Authorization

An identifier serves to identify an entity. It does not prove that:

- The record still exists at write time.
- The caller belongs to the record's authorized data scope.
- The caller has permission to modify the changed properties.
- The current business state allows updates.
- The object holds the right version to prevent overwriting concurrent changes.

Similarly, `id == null` does not by itself prove an entity is a valid creation request.

Spring Data has abstractions and strategies for detecting new entities, including mechanisms involving metadata, identifiers, versions, or `Persistable.isNew()`. Exact usage belongs to each module and configuration. Do not build write-authorization rules on a blanket formula like "has an ID so it is definitely an authorized update."

### 3.2. Ignoring ID During Matching Does Not Strip ID from the Entity

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id", "version");
```

The configuration above only says those property paths do not participate in QBE matching. It does not clear the `id` value, does not remove the version from the object, and does not change how a `save(probe)` call will handle the entity.

The same principle applies to other ignored fields: "exclude from query" is a read configuration, not a write-protection policy.

## 4. Be Careful Using a Loaded Entity as a Probe

A seemingly convenient way to reuse an object is to load an entity and modify a few fields to use it as a probe:

```java
Customer customer = repository.findById(customerId)
    .orElseThrow(() -> new IllegalArgumentException("Not found"));

// Mutating a loaded entity just to prepare a filter.
customer.setCity("Đà Nẵng");

Example<Customer> example = Example.of(customer);
```

This approach has two independent problems.

First, the probe may carry too many criteria: ID, version, name, tenant, status, and other values loaded from the data store. Search results will be affected by every populated property not excluded by the matcher.

Second, calling setters can interact with the store's change-tracking mechanism.

| Context | What to Understand |
| --- | --- |
| JPA with entity still managed in persistence context | Mutating properties can be detected by dirty checking and written on flush or commit, even without an explicit `save` |
| JPA with detached entity | Lacks the same auto-flush behavior of a managed entity; passing the entity into merge or save can still carry unintended changes |
| Stores typically returning materialized objects like MongoDB | Do not assume JPA-like dirty checking; risk remains if the mutated object is passed onward into a write operation |
| Other modules or custom repositories | Must understand the lifecycle and save contract of the actual implementation |

For JPA, pay attention to transaction and persistence context scope when determining whether an entity is still managed. Looking only at "the object was just returned by a repository" is not enough to draw conclusions across every application setup.

Nor is a transaction marked `readOnly` a universal write-permission gate across all stores. Its effect depends on the transaction manager, provider, and configuration; do not use it to excuse mutating an entity to build a filter.

A cleaner solution is constructing a fresh probe from permitted filters instead of turning a business entity into a search object.

## 5. Separating Filters, Probes, and Write Commands in Design

A controllable flow can be structured as follows:

```text
Search request
    -> filter DTO
    -> create dedicated probe + matcher
    -> Example
    -> QBE-capable repository
    -> read results

Data change request
    -> write command DTO
    -> check permissions and business rules
    -> create new entity or load entity to modify
    -> mutate allowed properties
    -> write operation via store mechanism
```

The filter DTO and write command DTO may share some field names, yet they should not be unified merely to reuse a single class.

For example, `active = null` in a filter can mean do not filter by status. In an update command, `active = null` needs its own contract: reject, preserve existing value, or clear the value if business rules allow. Do not copy QBE semantics into write operations.

Using a dedicated DTO type also helps restrict which fields are accepted from users. However, a DTO does not replace authorization checks, validation, or data constraints. If a method still copies every field from the DTO onto an entity unchecked, the responsibility boundary is broken all the same.

## 6. Example: Building a Dedicated Probe for a Customer Search Screen

The example below illustrates the shared Spring Data Commons API. When using a concrete store, add the mapping and entity requirements mandated by that module.

### 6.1. Entity and Filterable Values

Suppose the `Customer` model has these properties:

| Property | Type | Role in Example |
| --- | --- | --- |
| `id` | `String` | Identifier managed by write flow |
| `version` | `Long` | Value for versioning mechanism if configured and supported by store |
| `tenantId` | `String` | Data scope obtained from trusted context |
| `name` | `String` | Prefix search criterion |
| `city` | `String` | Exact matching criterion |
| `active` | `Boolean` | `null` means no filter, `true` or `false` filters |

The property name `version` does not enable optimistic locking on its own. The corresponding mapping or annotation must be supported and configured properly for the store.

Minimal Java code needed to follow the snippets below:

```java
public class Customer {

    private String id;
    private Long version;
    private String tenantId;
    private String name;
    private String city;
    private Boolean active;

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public String getTenantId() { return tenantId; }
    public void setTenantId(String tenantId) { this.tenantId = tenantId; }

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }

    public Boolean getActive() { return active; }
    public void setActive(Boolean active) { this.active = active; }
}
```

Setters illustrate populating the probe. A real domain model may restrict setters and expose business methods to protect write invariants.

The filter accepts only the three values users are allowed to control:

```java
public final class CustomerFilter {

    private final String name;
    private final String city;
    private final Boolean active;

    public CustomerFilter(String name, String city, Boolean active) {
        this.name = name;
        this.city = city;
        this.active = active;
    }

    public String getName() { return name; }
    public String getCity() { return city; }
    public Boolean getActive() { return active; }
}
```

There is no `id`, `version`, or `tenantId` in this filter DTO. That is a choice for the screen at hand, not a rule that every QBE query must exclude ID. If a use case allows searching by ID, design that criterion explicitly.

### 6.2. Factory Creates Only `Example`, Never Writes Data

```java
import java.util.Objects;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.ExampleMatcher.GenericPropertyMatchers;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> fromFilter(
            CustomerFilter filter,
            String trustedTenantId) {

        Objects.requireNonNull(filter, "filter must not be null");

        if (trustedTenantId == null || trustedTenantId.trim().isEmpty()) {
            throw new IllegalArgumentException("Missing trusted tenant");
        }

        Customer probe = new Customer();
        probe.setTenantId(trustedTenantId);
        probe.setName(trimToNull(filter.getName()));
        probe.setCity(trimToNull(filter.getCity()));
        probe.setActive(filter.getActive());

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id", "version")
            .withIgnoreNullValues()
            .withMatcher("tenantId", GenericPropertyMatchers.exact())
            .withMatcher(
                "name",
                GenericPropertyMatchers.startsWith().ignoreCase()
            )
            .withMatcher("city", GenericPropertyMatchers.exact());

        return Example.of(probe, matcher);
    }

    private static String trimToNull(String value) {
        if (value == null) {
            return null;
        }

        String trimmed = value.trim();
        return trimmed.isEmpty() ? null : trimmed;
    }
}
```

The factory has several intentional traits:

- Each call constructs a new `Customer`, never modifying an entity fetched from the repository.
- Only allowlisted fields are copied onto the probe.
- `Boolean` preserves all three states: unfiltered, filter `true`, and filter `false`.
- Blank strings after trimming become `null`, pairing with the null-ignoring policy.
- `id` and `version` are ignored during matching and are never populated from search input.
- `tenantId` is required from a trusted context and participates in matching alongside other criteria.

The parameter named `trustedTenantId` only states the contract. Calling code must genuinely obtain it from a trustworthy source, such as the application's authentication context. Renaming a user-submitted parameter to "trusted" does not make it trustworthy.

Do not switch `matchingAll()` to `matchingAny()` mechanically. When tenant is a regular QBE criterion, OR combination can produce a meaning like:

```text
belongs to current tenant OR name starts with "Linh"
```

That differs completely from restricting data by tenant and then filtering by name. If business logic needs complex condition groups that QBE cannot express properly, choose another query mechanism from the store. Data-scope controls must be enforced consistently across access paths, not just inside one factory.

### 6.3. Pass `Example` Only to Read Operations

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QueryByExampleExecutor<Customer> {
}
```

Usage in the search flow:

```java
CustomerFilter filter = new CustomerFilter(
    " Linh ",
    "Đà Nẵng",
    Boolean.FALSE
);

Example<Customer> example = CustomerExamples.fromFilter(
    filter,
    currentTenantId
);

Iterable<Customer> customers = repository.findAll(example);
```

`repository` is a repository provided by the application, and `currentTenantId` has been resolved from a trusted context. The store must support QBE and the matching modes used; merely declaring the interface does not add capability to an implementation that lacks support.

In this example, `active = false` is an intentional criterion. If the DTO used primitive `boolean`, the default value `false` could unintentionally become a filter even when the user chose no status.

If all three optional criteria are absent, the query still carries the tenant scope. It may return many records within that tenant. The application must decide whether such broad searches are allowed and apply pagination or limits per the store's capabilities.

## 7. Update Flows Must Have Their Own Contract

Consider a request to change a customer's city. The update flow must accept the target identifier and new value through a dedicated command rather than reusing `CustomerFilter` or extracting the probe from an `Example`.

The code below illustrates the sequence at the service layer; `command`, `actor`, and `writePolicy` represent the command DTO, caller context, and application write policy:

```java
Customer customer = repository.findById(command.getCustomerId())
    .orElseThrow(() -> new IllegalArgumentException("Not found"));

writePolicy.requireCanEdit(actor, customer);

String newCity = validateAndNormalizeCity(command.getNewCity());
customer.setCity(newCity);

Customer saved = repository.save(customer);
```

Here `validateAndNormalizeCity(...)` must enforce the update command's contract, such as rejecting an empty city if business rules forbid it. Do not automatically reuse the filter's `trimToNull(...)` helper, since the two cases can have completely different rules.

Key requirements of this flow include:

- Load the exact target and verify authorization against actual data before modifying.
- Mutate only the properties the command is permitted to control.
- Preserve other entity data according to business rules.
- Define transaction boundaries suitable for the store and required consistency.
- Use concurrency controls such as optimistic locking if supported by the store and required by the domain.

Reading an entity and calling `save` does not solve all concurrency conflicts by itself. Nor does a plain version check in Java replace conditional updates or the store's versioning mechanism.

The `CrudRepository.save(...)` contract allows the returned instance to differ from the input instance. Therefore, use `saved` for data to return or process further, rather than assuming `customer` is always updated in place with generated identifiers, versions, and store-assigned values.

In JPA, a managed entity can also be synchronized via dirty checking within a transaction. Details on whether an explicit `save` call is needed in a specific flow belong to the JPA module's design and mechanics; Spring Data Commons does not define a single managed-entity lifecycle across all stores.

## 8. Query Results Do Not Carry Write Authorization Either

Probes and query results are two distinct groups of objects. Avoiding writing a probe is not enough if code directly mutates every entity returned from a query without a clear business command.

For example:

```java
for (Customer customer : repository.findAll(example)) {
    customer.setActive(Boolean.FALSE);
}
```

In a JPA persistence context still managing these entities, the loop can create changes that get flushed. With stores lacking the same tracking mechanism, it still mutates objects in memory that might be persisted in a subsequent step.

If a screen only needs display data, map results to an output DTO or use a projection supported by the store. That reduces passing entities with setters across layers, though it does not replace access control in the write flow.

Similarly, `exists(example)` only reports existence under the query condition at execution time. It does not grant modification rights, does not lock records, and does not guarantee a uniqueness condition still holds at write time. Uniqueness must be protected by appropriate database and transaction mechanisms.

## 9. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Probe is an entity so it can be saved directly" | Java type only lets the repository accept the object; validity and write permission belong to the write flow |
| "Wrapping in `Example` makes the object read-only" | Example holds the probe for querying; it does not lock setters or forbid save |
| "Ignoring a field in the matcher prevents writing it" | `withIgnorePaths` affects only QBE conditions |
| "Probe lacks fields so save will skip nulls" | Save has no universal PATCH semantics like that |
| "Not calling save guarantees no data write" | Can be false with managed JPA entities under dirty checking |
| "Finding the entity means caller can edit it" | Being able to read data does not grant update permission |
| "Entity with an ID is a valid update" | Identifier does not replace existence, authorization, business, and version checks |
| "A separate DTO solves everything by itself" | Mapping, authorization, validation, and transactions must still be enforced |
| "Adding tenant to probe is always enough" | Condition combination and scope must be applied consistently across relevant access paths |
| "Every Spring Data store tracks changes like JPA" | Object lifecycle and save behavior belong to each store's implementation |

## 10. Exercise to Verify Read/Write Boundaries

You can practice on a QBE-capable store with a small dataset and the following scenarios:

| Scenario | What to Verify |
| --- | --- |
| Search by name with `active = null` | Only selected criteria enter the query |
| Search by `active = false` | Not confused with the unfiltered state |
| Search input includes an ID field outside allowed DTO | No hidden path copies ID into probe or write command |
| Create Example then mutate probe before execution | Observe that Example does not deep-copy the probe |
| Run search with a fresh probe | No write operation occurs just from preparing a filter |
| Mutate managed entity in a controlled JPA experiment | Distinguish dirty checking from explicit save calls |
| Attempt to update a record outside caller's allowed scope | Write flow rejects per application policy |
| Two users update the same record concurrently | Store's conflict-handling mechanism is clearly defined |

When reviewing code, trace where probes are created, where `Example` is executed, and where write operations are called. A probe should stop at the query flow. An entity enters a write flow only after being prepared for the right command, under the right authorization, and through the right storage mechanism; sharing a Java type with a probe does not substitute for those conditions.
