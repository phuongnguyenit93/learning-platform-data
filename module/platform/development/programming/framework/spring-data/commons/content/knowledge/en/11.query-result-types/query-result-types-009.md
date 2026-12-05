# Building Clear Result Contracts for Empty and Error Cases

A query that finds no records and a query that cannot execute are two situations that must be expressed separately. If both are turned into an empty list or `Optional.empty()`, the caller can no longer tell whether data is genuinely absent or the system failed to read data.

In the **Query Result Types** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson builds contracts from repository signatures to how services handle results. Commons provides the shared abstractions; concrete return types, mappings, and exceptions still need to align with the data store module in use.

## 1. Start with the States That Must Be Distinguished

For a ticket-lookup requirement, there are at least the following situations:

| Situation | Nature | Example representation |
| --- | --- | --- |
| Query succeeds, expected number of records found | Normal result. | `Optional.of(ticket)`, non-empty List. |
| Query succeeds, no matching data | Absent result. | `Optional.empty()`, empty List. |
| Input fails to meet contract | Invalid request. | Validation error or specified exception. |
| Multiple results when contract allows at most one | Cardinality expectation mismatch. | Cardinality error. |
| Read operation could not complete | Access or execution failure. | Exception or corresponding error signal. |

An empty result is only trustworthy when the corresponding operation completed successfully under its contract.

In this lesson, **cardinality** is the number of results the method allows: zero or one, exactly one per business requirement, or multiple elements.

## 2. Choosing Signatures by Cardinality Semantics

Suppose `Ticket` has:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Technical identifier. |
| `tenantId` | `String` | Organization owning the ticket. |
| `externalRef` | `String` | Business reference code within the tenant. |
| `status` | `TicketStatus` | For example `OPEN`, `CLOSED`. |

Illustrative repository, with domain mapping and store already configured:

```java
import java.util.List;
import java.util.Optional;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    Optional<Ticket> findByTenantIdAndExternalRef(
        String tenantId,
        String externalRef
    );

    List<Ticket> findByTenantIdAndStatus(
        String tenantId,
        TicketStatus status
    );

    Page<Ticket> findByTenantIdAndStatus(
        String tenantId,
        TicketStatus status,
        Pageable pageable
    );
}
```

The contracts of the three methods differ:

- Looking up by tenant and reference code expects at most one ticket.
- Looking up by tenant and status allows multiple tickets; zero tickets is a normal result.
- The paginated form provides content for a range together with `Page` metadata.

`Optional<T>` expresses at most one result. If none exists, it returns empty; if more than one exists, the query method may report `IncorrectResultSizeDataAccessException` under Spring Data's general contract. See [Repository query return types](https://docs.spring.io/spring-data/commons/reference/repositories/query-return-types-reference.html).

Declaring `Optional` does not create a unique constraint in the database. If the reference code must be unique per tenant, design an appropriate constraint in the store where supported.

## 3. `Optional.empty` Expresses Absence Only

The call:

```java
Optional<Ticket> result =
    repository.findByTenantIdAndExternalRef(
        "ACME",
        "SUP-101"
    );
```

has three outcomes to read separately:

```text
0 matching tickets -> Optional.empty()
1 matching ticket  -> Optional containing ticket
more than 1        -> violates at-most-one contract
```

In addition, execution can throw an error before a valid Optional can be created.

`Optional` is not a box holding both success and exceptions. When the data store is unreachable, do not assume the repository will automatically return `Optional.empty()`.

### Do Not Use `get` Without Defining an Absence Policy

```java
// Does not express business policy when no ticket exists.
Ticket ticket = result.get();
```

If no data exists, this call raises an error from Optional rather than a meaningful business outcome.

Depending on the use case, pick one of two explicit contracts:

```java
// Absence is a normal outcome of the lookup operation.
Optional<Ticket> lookupTicket(String tenantId, String externalRef);
```

or:

```java
// Use case requires the ticket to exist.
Ticket requireTicket(String tenantId, String externalRef);
```

In the second form, the service can use `orElseThrow` to raise a business exception. There is no need to force the repository to treat absence as an error in every use case.

### Do Not Use `First` to Mask Unintended Duplicate Data

Changing a query expected to be unique into `findFirst...` can make the system pick one record out of many matches, yet it fails to solve the fact that data violated the uniqueness requirement.

`First` or `Top` fits when business logic genuinely requires picking one element by an explicit criterion, such as the latest ticket. That is a different contract from "this code must uniquely identify one ticket".

## 4. An Empty Collection Is a Normal Outcome of Multi-Element Queries

Example:

```java
List<Ticket> openTickets =
    repository.findByTenantIdAndStatus(
        "ACME",
        TicketStatus.OPEN
    );
```

If there are no OPEN tickets, an empty list accurately describes the query result. There is no need to return null or insert a dummy ticket object.

Spring Data specifies that query methods returning collections, corresponding collection variants, wrappers, and streams use an appropriate empty representation instead of null. See [Null Handling of Repository Methods](https://docs.spring.io/spring-data/commons/reference/repositories/null-handling.html).

With a standard List result from repository infrastructure:

```java
if (openTickets.isEmpty()) {
    // No tickets matched the successfully executed query.
}
```

Preserve the same contract if writing a custom fragment or adapter. A custom implementation returning null can break assumptions that callers rely upon.

`Optional<List<Ticket>>` usually introduces a confusing extra layer of absence for a multi-element search. If an empty List already expresses "no elements", do not add Optional purely out of habit; also do not assume every nested wrapper combination is supported by the module.

### Multi-ID Lookups Do Not Necessarily Include Every Requested ID

The `CrudRepository.findAllById(...)` contract permits skipping unfound IDs and does not guarantee result order matches input order. See [CrudRepository API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html).

Example:

```text
Requested IDs:    101, 102, 999
Possible result:  ticket 102, ticket 101
Missing ID:       999
```

If a use case requires every ID to exist, the service must compare the requested ID set with the received ID set and specify how missing IDs are reported.

Do not pair the first position of the result with the first ID of the input. If the input contains duplicate IDs, also decide whether comparison is based on the deduplicated ID set or another contract.

## 5. Nullability and Inputs Are Two Parts of the Same Contract

A query method returning `Ticket` directly may express absence via null, or be constrained against returning null under nullability configuration.

A standalone signature example:

```java
Ticket findByTenantIdAndExternalRef(
    String tenantId,
    String externalRef
);
```

does not give the reader enough information to ignore package or method nullability conventions.

If a non-null contract is enabled and a result violates it, the infrastructure can throw an exception instead of returning null. Annotation mechanics depend on the Spring Data/Spring Framework version; read the configuration your project uses.

Do not infer that simply changing the prefix `find` to `get` automatically creates a "must exist" contract. Module-specific base methods can also carry their own semantics and must be read from their documentation.

### Null Input Does Not Mean Not Found

`CrudRepository.findById(null)` violates the non-null ID contract and throws `IllegalArgumentException`, instead of returning `Optional.empty()`.

Similarly, if a service requires a non-blank reference code, a blank code is invalid input. It must not be turned into a "no ticket exists" conclusion.

Distinguish:

```text
Valid code, no matching data     -> not found.
Code fails to meet contract      -> input error.
Cannot read the data store       -> read operation error.
```

If a filter allows null to express a special condition, that meaning must be defined per query and module; do not assume by default that null always means "ignore condition".

## 6. An Empty Page Does Not Necessarily Mean the Entire Search Set Is Empty

With pagination, separate two numbers:

- Number of elements on the current page.
- Total number of matching elements reported by Page.

Suppose 42 tickets match and the page size is 20. Valid page indices containing content are 0, 1, and 2 in this fixed dataset.

If page index 5 is requested, the content can be empty even though the total count is still 42:

```text
content:          []
numberOfElements: 0
totalElements:   42
totalPages:      3
```

Therefore:

```java
page.getContent().isEmpty()
```

is insufficient to conclude that zero tickets match across the entire search set.

With `Slice`, the contract does not supply a total count like Page. With List taking `Pageable`, you only receive the slice's content without full pagination metadata.

The application must define a policy for out-of-range pages: return empty content with metadata, redirect, or report an out-of-range request per the API contract. Do not turn a successful query into a database error.

Nor should you construct `Page.empty(pageable)` inside an access-error catch block and report that the query succeeded with no data.

## 7. Services Turn Absence into an Intentional Business Outcome

A repository can keep an `Optional<Ticket>` contract, while the service decides which use cases strictly require existence.

```java
import java.util.List;

public final class TicketService {

    private final TicketRepository repository;

    public TicketService(TicketRepository repository) {
        this.repository = repository;
    }

    public Ticket requireTicket(
        String tenantId,
        String externalRef
    ) {
        requireText(tenantId, "tenantId");
        requireText(externalRef, "externalRef");

        return repository.findByTenantIdAndExternalRef(
            tenantId,
            externalRef
        ).orElseThrow(() ->
            new TicketNotFoundException(externalRef)
        );
    }

    public List<Ticket> searchByStatus(
        String tenantId,
        TicketStatus status
    ) {
        requireText(tenantId, "tenantId");

        if (status == null) {
            throw new IllegalArgumentException("status is required");
        }

        return repository.findByTenantIdAndStatus(
            tenantId,
            status
        );
    }

    private static void requireText(String value, String name) {
        if (value == null || value.trim().isEmpty()) {
            throw new IllegalArgumentException(name + " is required");
        }
    }

    public static final class TicketNotFoundException
            extends RuntimeException {

        public TicketNotFoundException(String externalRef) {
            super("Ticket not found: " + externalRef);
        }
    }
}
```

This is a service-policy example, not a default validation rule of Commons:

- `requireTicket` throws a business exception when the query succeeds with no ticket.
- `searchByStatus` allows returning an empty List.
- Missing inputs are rejected before calling the repository.
- Repository errors are not converted into not-found just because the service uses Optional.

If the repository throws an access error or a result-size error, the `orElseThrow` expression is not used to turn those errors into `TicketNotFoundException`. It only handles a valid empty Optional.

### Avoid Checking `exists` Before Reading Just to Express Not-Found

There is no need to structure lookups by default as:

```text
exists?
  -> if yes: call query to fetch data
  -> if no: report missing
```

Two reads increase operation count and data can change between them. One query returning Optional followed by an absence policy usually expresses the contract more clearly.

If a use case needs extra concurrency or transaction guarantees, design according to module capabilities; Optional itself provides no such guarantee.

## 8. Keep Access Errors Separate from Empty Results

The following snippet destroys critical information:

```java
try {
    return repository.findByTenantIdAndExternalRef(
        tenantId,
        externalRef
    );
} catch (org.springframework.dao.DataAccessException ex) {
    // Contract violation: every error is represented as not found.
    return Optional.empty();
}
```

Similarly:

```java
try {
    return repository.findByTenantIdAndStatus(tenantId, status);
} catch (Exception ex) {
    return java.util.Collections.emptyList();
}
```

makes a failed read produce the exact same observable result as a successful search with zero elements.

Spring's `DataAccessException` hierarchy enables classifying access errors without forcing application code to depend directly on every concrete persistence API. See [DataAccessException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DataAccessException.html).

Several classification directions:

| Situation group | Contract handling approach |
| --- | --- |
| No result under at-most-one contract | Express absence via Optional or service policy. |
| Unexpected multiple results | Preserve cardinality error; review data, query, or constraints. |
| Resource unreachable | Preserve operation failure error, or translate to a dedicated application error. |
| Invalid persistence API usage | Fix contract/configuration; do not report not found. |
| Error identified as transient | Apply retry policy only where appropriate for the operation and cause. |

Not every `DataAccessException` shares the same cause or can be fixed by retrying. If translating an infrastructure error into an application exception, preserve the `cause` for diagnosis.

Also consider the method's contract when interpreting an `EmptyResultDataAccessException`: it may relate to a result required to be non-null. Do not treat the exception name as sufficient information to convert every case across the system into "ticket does not exist".

## 9. If Errors Must Be Represented as Data, Give Them a Dedicated State

An application may represent errors at the application layer via exceptions, or use an explicit result type. What matters is that states are never conflated.

Conceptual model example for a single-ticket lookup:

```text
Found(ticket)
Missing
Failed(errorCode)
```

Invariants to maintain:

- `Found` always holds a valid ticket.
- `Missing` expresses a successful lookup operation with no ticket.
- `Failed` carries a stable error code and never pretends data is absent.
- Invalid inputs have a dedicated policy instead of mixing with `Missing`.

This is an application-layer design; it does not mean Spring Data automatically supports arbitrary custom wrappers as query method return types.

For a multi-element search API, a successful response can be expressed as:

```json
{
  "items": []
}
```

Whereas an application error response has its own structure, for example:

```json
{
  "code": "TICKET_QUERY_UNAVAILABLE",
  "message": "Unable to query tickets at this time.",
  "requestId": "req-42"
}
```

This is an illustrative schema. If using HTTP, status codes and response schemas must be decided at the API layer per application contracts; repository types do not decide them on their own.

Do not expose stack traces or raw driver error strings as business messages to callers. Operations still need causes and context to distinguish empty search counts from failed access counts.

If the system intentionally serves cached data or fallback results when the primary source fails, express that policy and freshness explicitly; never label an unreadable source as "no data".

## 10. For Incremental Results, Errors Can Occur After Partial Delivery

For a materialized List, the caller typically receives the entire collection after the operation finishes. With a Stream or module-supported reactive result, errors can occur during the consumption phase.

Example:

```java
import java.util.stream.Stream;

try (Stream<Ticket> tickets = repository.streamByStatus(
        TicketStatus.OPEN
    )) {

    tickets.forEach(this::process);
}
```

This is an illustrative streaming query method, applicable only when supported by the module and resource contract; `process` represents application processing.

Distinguish:

```text
Read completed, zero elements emitted   -> empty result.
Read incomplete, source errored        -> operation failed.
Partially processed, then errored      -> partial progress without completion.
```

Catching errors only around the call that creates the Stream can miss errors raised during traversal. Error-handling and resource-closing scopes must cover the consumption phase.

If the application promises a complete result, do not report success merely because some elements were processed before the source failed. If partial results or checkpoint resumption are supported, that must be a separate contract with clear progress information.

With reactive types, an empty completion signal differs from an error signal. Do not habitually apply fallbacks returning an empty source when errors need to be surfaced to the caller.

## 11. Document the Contract Right Next to the Query Method

A useful description does not merely repeat the method name. It states cardinality, absence, inputs, and errors meaningful to callers.

Example declaration inside a repository:

```java
/**
 * Find a ticket by tenant and business reference code.
 *
 * The business contract expects the code to be unique within each tenant.
 * Not found: returns Optional.empty().
 * Multiple results: does not arbitrarily pick one ticket to return.
 *
 * Callers must provide valid tenantId and externalRef values.
 * Query failures must not be represented as an empty result.
 */
Optional<Ticket> findByTenantIdAndExternalRef(
    String tenantId,
    String externalRef
);
```

Input descriptions should be paired with an enforcement mechanism, such as service-layer validation or project-supported nullability/validation. Writing a comment does not automatically enforce every condition at runtime.

For paginated searches, also document:

- Applied filter conditions and ordering.
- Out-of-range page policy.
- Meaning of total count and current page content.
- Who is responsible for validating page, size, and sort.

For custom fragments, verify the implementation preserves invariants such as never returning null for collections and never swallowing access errors.

## 12. Verify Contracts with Scenarios That Distinguish Meaning

Do not test only the single-ticket happy path. A minimal verification matrix for this lesson's use case can be:

| Scenario | What to observe |
| --- | --- |
| One ticket matches tenant and code | Present Optional; service `require` returns ticket. |
| No matching ticket | Empty Optional; service `require` throws defined not-found error. |
| Two tickets match a supposedly unique code | Does not silently pick the first record. |
| Multi-element search with no matches | Empty List, not null. |
| Null ID passed to `findById` | Input contract error, not empty Optional. |
| Out-of-range page while matching set has data | Empty page content distinguished from zero total count. |
| Read operation fails | Caller sees failure, not a fake empty result. |
| Streaming source fails after a few elements | Does not report full job completion. |
| Custom fragment or mock used | Simulated results honor return-type and error contracts. |

In service tests, separate three repository scenarios: returning data, returning an empty representation, and throwing an error. A test checking only `Optional.empty()` has not verified the access-failure branch.

In integration tests, use the appropriate module and data store type to verify properties such as unique constraints, mappings, and real exception translation.

For any new method, write down two concrete questions beforehand: "What does the caller receive when no data exists?" and "What does the caller receive when data cannot be read?" If both questions have the exact same answer without an explicit business policy, the contract is losing information.
