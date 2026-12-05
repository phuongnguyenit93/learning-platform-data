# Splitting Subject and Condition at the By Keyword

In the **Method Name Derivation** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), the first step when reading a derived query is determining how the method name is divided into parts. If the boundary is placed incorrectly, a reader might mistake a descriptive word for a filter condition, or mistake sorting information for a business parameter.

This lesson uses the repository abstractions of Commons to explain the name-parsing rules. Translating that structure into a concrete query, operator support, projections, and return types belong to the data store module. The examples assume that the module in use supports the illustrated derived query forms.

## 1. Name Reading Model: Subject, By, and What Follows

Consider the method name:

```text
findTicketsByStatusAndQueueCodeOrderByCreatedAtDesc
```

It can be marked as:

```text
findTickets | By | StatusAndQueueCodeOrderByCreatedAtDesc
     │        │                    │
  subject  delimiter        predicate part
```

In this lesson's presentation, the **subject** column does not include the `By` delimiter, so the split position is easy to see. Spring Data documentation also often describes the opening part in forms like `find…By`, `exists…By`.

The three parts have distinct roles:

| Component | Question to Answer |
| --- | --- |
| Subject | Is this a find, count, existence check, or delete operation? Are any supported flags or result limits present? |
| `By` delimiter | Where does the condition expression begin? |
| Following part, or predicate | Which properties participate in conditions, which operators are used, and is there static sorting? |

In the example, `findTickets` opens a find operation. `StatusAndQueueCode` expresses conditions on two properties. `OrderByCreatedAtDesc` expresses static sorting, not a comparison condition.

For derived query patterns with a valid prefix, the first `By` serves as the delimiter starting the criteria part. The subject/predicate rule is described in [Spring Data Commons — Query Creation](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-methods.query-creation).

## 2. Data Model Used in the Examples

Suppose `Ticket` is mapped according to the data store module, with the following Java properties:

| Property | Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Ticket identifier. |
| `status` | `TicketStatus` | For example `OPEN`, `CLOSED`. |
| `queueCode` | `String` | Processing queue code. |
| `createdAt` | `Instant` | Creation timestamp. |
| `archived` | `boolean` | Whether the ticket has been archived. |

Illustrative repository:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface TicketRepository extends CrudRepository<Ticket, Long> {

    List<Ticket> findTicketsByStatus(TicketStatus status);

    List<Ticket> findByStatusAndQueueCode(
        TicketStatus status,
        String queueCode
    );

    long countByStatus(TicketStatus status);

    boolean existsByQueueCode(String queueCode);
}
```

This is a repository contract, not a complete standalone application. The mapping of `Ticket`, the `TicketStatus` enum, and connection configuration belong to module setup.

The names `Status` and `QueueCode` in the predicate are resolved from properties of the model. Do not default to using SQL column names like `queue_code` when naming derived methods.

The domain type here comes from `CrudRepository<Ticket, Long>`. The word `Tickets` in `findTicketsByStatus` is not a mechanism for selecting a table or collection.

## 3. The Subject Starts with the Operation Kind

Common prefix forms can be read as follows:

| Name Pattern | Intent at the Name-Parsing Level |
| --- | --- |
| `find…By`, `read…By`, `get…By`, `query…By`, `search…By`, `stream…By` | Query operation group for retrieving data. |
| `count…By` | Count matching results. |
| `exists…By` | Check whether matching results exist. |
| `delete…By`, `remove…By` | Delete by condition. |

Do not infer from the table that every prefix accepts every return type across every module. For instance, streaming result support and how deletion executes must follow the module's contract.

Compare:

```java
List<Ticket> findByStatus(TicketStatus status);

long countByStatus(TicketStatus status);

boolean existsByStatus(TicketStatus status);
```

All three share the same `Status` part after `By`, yet they do not produce the same result:

- The first method requests the matching tickets.
- The second method requests the matching count.
- The third method only asks whether at least one matching ticket exists.

Do not read the entire name as a single condition. `count` and `exists` are not properties of `Ticket` in these signatures.

Similarly, a derived method starting with `delete` is a data-modifying operation. Do not change `find` to `delete` as a mere phrasing change while still expecting a read-only operation.

## 4. Descriptive Text in the Subject Does Not Generate Conditions

An easy mistake to make:

```java
List<Ticket> findOpenTicketsByQueueCode(String queueCode);
```

A reader might interpret this as "find open tickets by queue." However, the split is:

```text
findOpenTickets | By | QueueCode
```

`OpenTickets` lies in the subject part. With this name, it is descriptive text and does not automatically generate a `status = OPEN` condition.

In the example, the signature above expresses no additional status condition compared to:

```java
List<Ticket> findTicketsByQueueCode(String queueCode);
```

If you need to filter by status, put that property into the condition part:

```java
List<Ticket> findByStatusAndQueueCode(
    TicketStatus status,
    String queueCode
);
```

Then call:

```java
List<Ticket> tickets = repository.findByStatusAndQueueCode(
    TicketStatus.OPEN,
    "SUPPORT"
);
```

The `OPEN` condition is now expressed via the `status` property and the passed value. There is no automatic translation from the English word `Open` in the subject into an enum value.

By the same principle, the name:

```text
findQueueCodeByStatus
```

does not automatically request selecting only the `queueCode` column or property. The text `QueueCode` before `By` does not replace the projection mechanism. If you need projected results, you must declare the return type and apply projection capabilities appropriate to the module.

A descriptive segment can make the name clearer; it is not a free-form business language that the parser will interpret according to the author's intent.

## 5. Some Elements in the Subject Have Special Meaning

Not everything before `By` is purely descriptive. Keywords such as `Distinct`, `Top`, and `First` have dedicated roles when placed in a supported pattern.

### 5.1. Distinct Is a Query Flag

```java
List<Ticket> findDistinctByStatus(TicketStatus status);
```

The split:

```text
findDistinct | By | Status
```

`Distinct` belongs to the subject and requests distinct semantics according to the module. `Status` remains the condition part.

Do not read `Distinct` as a property named `distinct`, nor treat it as a guarantee to always deduplicate by an arbitrary property. Actual behavior also depends on the query and the chosen result type.

### 5.2. Top or First Limits the Number of Results

```java
List<Ticket> findTop3ByStatusOrderByCreatedAtDescIdDesc(
    TicketStatus status
);
```

This can be read as:

```text
Subject:         findTop3
Condition:       Status
Static sorting:  CreatedAt descending, then id descending
```

Here, `3` is the maximum result limit; it is not a parameter to be passed for the `status` condition.

An example fetching at most one result:

```java
Optional<Ticket> findFirstByStatusOrderByCreatedAtAscIdAsc(
    TicketStatus status
);
```

`Optional` in the example is `java.util.Optional`. For supported limiting forms, omitting the number after `First` or `Top` expresses a limit of one result.

If the requirement asks for the "newest" or "earliest" ticket, the corresponding order must be expressed. Limiting the count alone does not define which ticket comes first.

### 5.3. Place Keywords in the Right Structure

Read `Top3` or `Distinct` according to the supported naming grammar; do not treat them as words that can be placed arbitrarily anywhere.

For example:

```text
findTop3ByStatus
```

places the limit in the subject, whereas:

```text
findByTop3Status
```

places `Top3Status` on the predicate side. The second name is not an alternative way to request three tickets by status; in the stated model, it does not point to a valid property.

## 6. The Part After By Must Be Parsed Further into Structure

For:

```text
findByStatusAndQueueCodeOrderByCreatedAtDesc
```

splitting at `By` only yields:

```text
Subject:         find
Following part:  StatusAndQueueCodeOrderByCreatedAtDesc
```

Then continue parsing:

```text
Status
  And
QueueCode

OrderBy
  CreatedAt Desc
```

In the model being used:

- `Status` and `QueueCode` are two property expressions with the default equality comparison.
- `And` combines the two conditions.
- `OrderBy` starts the static sorting section.
- `CreatedAt` is the property used for sorting; `Desc` is the descending direction.

`OrderBy` does not require passing an extra `createdAt` value to bind. If you need to filter by timestamp, there must be a separate condition expression for that timestamp.

Commons has the `PartTree` class to represent parsed information such as condition parts, sort, count/exists flags, and limits. This API also takes the domain class to validate property expressions. See the [PartTree API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/parser/PartTree.html).

A useful mental model is a query structure, not taking a Java name and string-replacing a few words into SQL.

## 7. Parameter Count Does Not Equal Word Count After By

Consider these independent examples:

```java
List<Ticket> findByStatusAndQueueCode(
    TicketStatus status,
    String queueCode
);

List<Ticket> findByArchivedFalse();

List<Ticket> findByCreatedAtBetween(
    Instant from,
    Instant to
);

List<Ticket> findByStatusOrderByCreatedAtDesc(
    TicketStatus status
);
```

With operators supported by the module:

| Predicate Part | Business Values to Pass in the Example |
| --- | --- |
| `StatusAndQueueCode` | Two values: status and queue code. |
| `ArchivedFalse` | No values: the false check is already in the name. |
| `CreatedAtBetween` | Two values: both ends of the range. |
| `StatusOrderByCreatedAtDesc` | One status value; sorting takes no additional value. |

`Instant` in the signature is `java.time.Instant`. You cannot count camel-case segments to deduce the number of arguments.

A method can also accept special parameters:

```java
Page<Ticket> findByStatus(
    TicketStatus status,
    Pageable pageable
);
```

In this signature, `Page` and `Pageable` belong to `org.springframework.data.domain`. `Pageable` controls result retrieval; it does not correspond to a second condition after `Status`.

Therefore, when examining a signature, you must cross-check the name, operators, types, and the role of each parameter. The `By` boundary alone does not supply all binding information.

## 8. Complete Walkthrough of a Real-World Method

Consider the contract:

```java
List<Ticket> findTop3ByStatusAndQueueCodeOrderByCreatedAtDescIdDesc(
    TicketStatus status,
    String queueCode
);
```

Read step by step:

1. `find`: this is a data-retrieval query.
2. `Top3`: requests at most three results.
3. `By`: ends the subject part.
4. `StatusAndQueueCode`: requires matching both status and queue.
5. `OrderByCreatedAtDescIdDesc`: sorts by timestamp descending, then identifier descending.
6. `List<Ticket>`: a multi-ticket result type, subject to the stated limit.

Assume the following fixed data; timestamps are on the same day in the same time zone:

| id | status | queueCode | createdAt |
| --- | --- | --- | --- |
| 105 | OPEN | SUPPORT | 10:05 |
| 104 | CLOSED | SUPPORT | 10:04 |
| 103 | OPEN | BILLING | 10:03 |
| 102 | OPEN | SUPPORT | 10:02 |
| 101 | OPEN | SUPPORT | 10:01 |
| 100 | OPEN | SUPPORT | 10:00 |

Call:

```java
List<Ticket> tickets =
    repository.findTop3ByStatusAndQueueCodeOrderByCreatedAtDescIdDesc(
        TicketStatus.OPEN,
        "SUPPORT"
    );
```

The matching set consists of 105, 102, 101, 100. After sorting and limiting, the result is 105, 102, 101.

Observations to separate clearly:

- Ticket 104 is excluded due to status, even though it belongs to the right queue.
- Ticket 103 is excluded due to queue, even though it has the right status.
- Ticket 100 satisfies the condition but falls outside the three-result limit.
- If only two tickets match, the result has two elements; `Top3` does not fabricate extra data.

If you replace the subject with `findOpenTickets` while omitting `Status` from the predicate, closed tickets can appear in the result. A name that sounds natural in plain language can still express the wrong business intent.

## 9. Two Occurrences of By Do Not Share the Same Role

The name:

```text
findByStatusOrderByCreatedAtDesc
```

contains the word `By` in two places:

```text
find | By | Status OrderBy CreatedAt Desc
       ↑              ↑
  delimiter      part of the OrderBy keyword
```

Do not apply the idea "whenever you see the substring `By`, split into another query." In this name there is only one subject; `OrderBy` sits inside the remainder to describe sorting.

Similarly:

```java
List<Ticket> findAllByOrderByCreatedAtDescIdDesc();
```

The name is read as:

```text
Subject:         findAll
Filter condition: none
Static sorting:  createdAt DESC, id DESC
```

Another form:

```java
List<Ticket> findTop3ByOrderByCreatedAtDescIdDesc();
```

Here there is a limit of three results and sorting, but no business filter condition. The sequence `ByOrderBy` is not an error simply because two `By` segments appear close together.

Details on how the parser distinguishes the prefix, predicate, and `OrderBy` can be viewed in the [Spring Data Commons PartTree source code](https://github.com/spring-projects/spring-data-commons/blob/main/src/main/java/org/springframework/data/repository/query/parser/PartTree.java).

### Use Exact Capitalization and Structure

Derived query names use keywords with specific spellings:

```text
findByStatus
```

Do not change it to:

```text
findbyStatus
```

and expect the prefix to still be parsed the same way. Just because Java allows declaring a method name does not mean that name expresses the intended derived query structure.

## 10. Important Exception: Reserved CRUD Signatures

Rules for reading derived queries do not override the contract of base methods such as `findById`.

Suppose another model, `LegacyTicket`, is mapped as follows:

| Property | Role |
| --- | --- |
| `pk` of type `Long` | Recognized by the module as the technical identifier. |
| `id` of type `Long` | A regular business property. |

Repository:

```java
import java.util.Optional;

import org.springframework.data.repository.CrudRepository;

public interface LegacyTicketRepository
        extends CrudRepository<LegacyTicket, Long> {

    Optional<LegacyTicket> findByPk(Long pk);

    Optional<LegacyTicket> findLegacyTicketById(Long businessId);
}
```

Then:

```java
repository.findById(10L);
```

is a base CRUD call by the technical identifier, namely `pk` in the assumed mapping.

Whereas:

```java
repository.findLegacyTicketById(10L);
```

is a derived query with descriptive text `LegacyTicket` in the subject, avoiding collision with the reserved name; the `Id` part resolves to the business property `id`.

Adding descriptive text here is useful for disambiguating method names, even though that text does not generate any extra condition. Other reserved ID-based signatures include `existsById` and `deleteById`; do not assume they always target a property whose Java name is literally `id`.

## 11. Do Not Apply the By Rule to Every Repository Execution Path

Before analyzing a name, determine which execution path the method belongs to:

| Method Type | Appropriate Way to Read |
| --- | --- |
| Base CRUD method | Read the base repository contract. |
| Query method actually derived from name | Apply subject, `By`, predicate rules. |
| Method with an active declared query | Read the query definition chosen by the module. |
| Default method or custom fragment with implementation | Read the corresponding method body or implementation. |

For example, `findAll()` inherited from `CrudRepository` does not need `By` to work. Do not use that as evidence that every name starting with `find` can omit `By`.

In the `Ticket` model above, a custom-made name:

```java
List<Ticket> findTicketsForQueue(String queueCode);
```

does not express a `queueCode` condition under the derived query rules being studied. The parser does not automatically translate `ForQueue` into `ByQueueCode`. Without an appropriate declaration or implementation, such a name may fail to resolve into the desired query.

The query lookup strategy may select a declared query instead of deriving from the name. Therefore, when investigating actual behavior, seeing a name that "looks like a derived query" is not enough to conclude that the executed query was generated from that name.

## 12. How to Self-Check a Method Name

When adding a query method, you can verify the contract with the following checklist of questions:

1. Does the method actually use name derivation, or is it handled by another path?
2. Does the opening prefix match the intended operation type?
3. Where is the `By` boundary located?
4. Is text before the boundary purely descriptive, or does it contain special keywords?
5. Do the properties after the boundary exist in the domain model?
6. Has `OrderBy` been separated from the filter conditions?
7. Do the number and types of business parameters match the operators?
8. Are the return type and special parameters supported by the module?

Errors show up in different ways:

| Symptom | Where to Investigate |
| --- | --- |
| Cannot resolve property | Check the predicate, property spelling, and model mapping. |
| Query runs but misses a condition | Check whether the condition was placed in the descriptive part before `By`. |
| Argument count mismatch | Separate condition operators, sorting, and special parameters before counting. |
| Queries the wrong ID | Check reserved signatures and which property is mapped as the identifier. |
| Changing descriptive text does not change results | Determine whether the changed part actually participates in conditions. |

Not every discrepancy causes an error when creating the repository. `findOpenTicketsByQueueCode` can be a valid derived query yet lack the status condition the author intended. Thus, reading the grammar accurately is only part of the job; you also need to check against business intent.

## 13. Practice Splitting Names

Using the lesson's `Ticket` model, mark the subject, condition, and sort yourself before reading the explanation table:

| Method Name | Subject | Condition | Static Sorting |
| --- | --- | --- | --- |
| `findTicketsByStatus` | `findTickets` | `status` equals the passed value. | None. |
| `countByQueueCode` | `count` | `queueCode` equals the passed value. | None. |
| `existsByStatusAndQueueCode` | `exists` | Both status and queue match. | None. |
| `findTop3ByStatusOrderByCreatedAtDescIdDesc` | `findTop3` | Status matches. | `createdAt DESC, id DESC`. |
| `findOpenTicketsByQueueCode` | `findOpenTickets` | Only queue code matches. | None. |
| `findAllByOrderByCreatedAtDesc` | `findAll` | No filter condition. | `createdAt DESC`. |

Finally, compare two requirements:

**Requirement A:** retrieve tickets in the `SUPPORT` queue, with no status constraint.

```java
List<Ticket> findTicketsByQueueCode(String queueCode);
```

**Requirement B:** retrieve only open tickets in the `SUPPORT` queue.

```java
List<Ticket> findByStatusAndQueueCode(
    TicketStatus status,
    String queueCode
);
```

For B, the caller passes `TicketStatus.OPEN`. The business difference is placed in the predicate and parameter values, so it can be read and verified directly from the repository contract.
