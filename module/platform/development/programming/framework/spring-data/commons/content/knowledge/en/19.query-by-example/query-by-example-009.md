# Limits on Condition Groups, Relationships, Collections, and Nested Properties

Query by Example (QBE) fits well when search requirements can be described by a sample object and property matching rules. When requirements introduce nested AND/OR groups, conditions over collection elements, or complex relationship traversal, you must verify whether QBE can still express the intent accurately.

In Spring Data Commons, `Example`, `ExampleMatcher`, and `QueryByExampleExecutor` provide the shared abstractions. Each store module is responsible for translating those abstractions into actual queries. Therefore, separate two questions: **can the matcher express the condition**, and **does the store in use support that data structure, mapping, and query operation**.

This lesson establishes the boundaries for using QBE, explains common misunderstandings around relationships and nested properties, and illustrates how to switch to an appropriate mechanism when requirements exceed what Example can express.

## 1. From Probe to Property Conditions

An Example consists of a probe and a matcher:

```java
Example<Employee> example = Example.of(probe, matcher);
```

The probe supplies values. The matcher specifies paths to ignore, how to handle `null`, string matching rules, and how participating conditions are combined.

Suppose after applying the matcher and mapping, three property conditions remain:

```text
P1: status equals "ACTIVE"
P2: fullName contains "An"
P3: address.city equals "Huế"
```

The two basic combination modes are:

| Matcher | Interpretation |
| --- | --- |
| `matchingAll()` | `P1 AND P2 AND P3` |
| `matchingAny()` | `P1 OR P2 OR P3` |

A single Example provides no API to assemble arbitrary expression trees such as:

```text
P1 AND (P2 OR P3)
```

This is a limit on condition expressiveness, present even when the underlying database fully supports that complex query. It cannot be overcome by changing mapping or adding getters to the probe.

Nor is QBE a general-purpose query language. Do not assume a sample value can on its own express requirements like numeric ranges, negation, aggregations, subqueries, or element existence conditions.

## 2. Model Used for Discussion

The examples use the following employee model:

| Type | Notable Properties |
| --- | --- |
| `Employee` | `Long id`, `String fullName`, `String status`, `Boolean active`, `Integer level` |
| `Employee` | `Department department`, `Address address` |
| `Employee` | `Set<String> skills`, `List<WorkItem> workItems` |
| `Department` | `Long id`, `String code`, `String name` |
| `Address` | `String city`, `String country` |
| `WorkItem` | `Long id`, `String state`, `Integer priority` |

Code snippets assume each class has a no-arg constructor and appropriate getters/setters. `Boolean` and `Integer` are used to represent omitted filters with `null`.

This is a conceptual model, not a mapping usable verbatim across every data store. In the JPA illustrations, assume `Employee` and `Department` are entities, `address` is an embeddable object, and `workItems` is a validly mapped collection association. In document stores, some objects may be embedded directly in the document rather than existing as inter-table relationships.

At the Commons level, a QBE repository can be declared as follows if supported by the store:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface EmployeeRepository
        extends CrudRepository<Employee, Long>,
                QueryByExampleExecutor<Employee> {
}
```

Snippets constructing Examples use:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
```

Whether a repository returns multiple records is unrelated to whether it can filter a collection property inside each record. Those are two separate concerns.

## 3. Condition Groups: Flat AND or OR Cannot Replace an Expression Tree

Business requirement:

> Find only ACTIVE employees who also satisfy at least one of two criteria: name contains An or city is Huế.

The accurate expression is:

```text
status = "ACTIVE"
AND (fullName contains "An" OR address.city = "Huế")
```

If you put all three values on the probe and use `matchingAll()`, the query becomes:

```text
status = "ACTIVE"
AND fullName contains "An"
AND address.city = "Huế"
```

Results are overly narrowed: an ACTIVE employee named An in Hà Nội should have been selected but is excluded.

If you switch to `matchingAny()`, the query becomes:

```text
status = "ACTIVE"
OR fullName contains "An"
OR address.city = "Huế"
```

Results are overly broadened: an INACTIVE employee in Huế can still be selected.

| Employee | Status | Name Contains An? | In Huế? | Business Requirement | matchingAll | matchingAny |
| --- | --- | --- | --- | --- | --- | --- |
| E1 | ACTIVE | Yes | No | Include | Exclude | Include |
| E2 | ACTIVE | No | Yes | Include | Exclude | Include |
| E3 | INACTIVE | No | Yes | Exclude | Exclude | Include |
| E4 | ACTIVE | Yes | Yes | Include | Include | Include |

Per-property matcher configuration, such as using `contains()` for name, only changes how that value is matched. It does not create an OR group inside an AND group.

Similarly, a string field containing the text `"An OR Bình"` is just string data matched according to the matcher. It does not become two logical branches. QBE does not parse probe content as a query expression.

## 4. Nested Properties Differ from Nested Condition Groups

Two uses of the word "nested" must be separated cleanly:

| Concept | Example | Meaning |
| --- | --- | --- |
| Nested property path | `address.city` | Navigating to a value inside an object structure |
| Nested condition group | `A AND (B OR C)` | Combining predicates as a logical tree |

The fact that a store supports the path `address.city` does not mean the matcher supports the group `(B OR C)`.

### Example: Filtering a Nested Property

Assume the store supports mapping and traversing `address.city` in QBE:

```java
Address address = new Address();
address.setCity("Huế");

Employee probe = new Employee();
probe.setAddress(address);
probe.setStatus("ACTIVE");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withIgnorePaths("id", "skills", "workItems")
        .withMatcher("address.city",
                ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase());

Example<Employee> example = Example.of(probe, matcher);
Iterable<Employee> result = repository.findAll(example);
```

The intent is for `status` to match ACTIVE exactly and `address.city` to match Huế under case-insensitive rules supported by the store. Other reference properties remain `null` and are ignored.

`withMatcher("address.city", ...)` configures the path; it does not populate a value for `address.city`. If the probe has no `address` object, adding the matcher configuration neither creates the parent object nor generates a city criterion.

Paths use domain property names. If the column storing city is named `city_name` while the Java property is `city`, configuration still uses `address.city`, not `address.city_name`.

## 5. To-One Associations: Can Be Supported, Require Understanding Traversal

In a JPA model, to-one associations such as `@ManyToOne` or `@OneToOne` can participate in QBE when supported by the store module. For example, finding employees in the department with code ENG:

```java
Department department = new Department();
department.setCode("ENG");

Employee probe = new Employee();
probe.setDepartment(department);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withIgnorePaths("id", "department.id", "skills", "workItems");

Example<Employee> example = Example.of(probe, matcher);
Iterable<Employee> result = repository.findAll(example);
```

Here, department code is the sample value on the path `department.code`. The newly created `Department` object serves only as a probe for the query; you do not need to save it just to search. Do not issue write operations merely to make the sample object "valid" like a managed entity.

However, understand these limits:

- Traversing an association may require a join at the store layer. Join type, handling of absent associations, and OR scenarios are not fully governed by a single generic Commons setting.
- Assigning an entire `Department` loaded from the database onto the probe can drag `id`, `name`, and other properties into the criteria. Then you are no longer searching solely by `code`.
- Getters, constructors, or primitive fields in the associated model can supply extra default values, creating unintended conditions.
- Bidirectional association graphs can form cycles. Do not use a complex entity graph directly as a probe expecting QBE to ignore every unrelated branch on its own.

Build a minimal probe from controlled search inputs. Metadata fields such as version, creation timestamp, and modifier must also be reviewed if they appear in the probe graph. Auditing does not automatically mark those fields as ignored in QBE.

### Filtering by Association Is Not Eager Loading

Filtering employees by `department.code` is a record-selection requirement. It does not simultaneously specify that the entire department or work-item collection must be fetched under a particular loading strategy.

Do not use `withMatcher("department.code", ...)` as a substitute for a fetch plan, entity graph, or relationship access optimization. If reading lazy properties after the query triggers extra queries, solve that with the store's data-loading mechanisms. Projections and fetch strategies are separate decisions from which conditions the matcher expresses.

## 6. null on Parent Objects vs. Child Paths

Consider two distinct probes:

```java
Employee first = new Employee();
first.setAddress(null);
```

```java
Address emptyAddress = new Address();

Employee second = new Employee();
second.setAddress(emptyAddress);
```

The first probe has no parent object. The second probe has a parent object whose child values are `null`. Do not assume they always produce the exact same query on every store.

Under a `null`-ignoring policy, `null` values usually do not become conditions. Yet how an embedded object, association, or subdocument is traversed still depends on the module and mapping.

When `withIncludeNullValues()` is enabled, do not infer that:

```text
address = null
```

is always equivalent to:

```text
address.city = null AND address.country = null
```

In relational databases, a non-existent relationship, a null foreign key, and an embedded object with null columns are distinct scenarios requiring analysis against the mapping. In document databases, a missing parent field, a parent field equal to null, and a subdocument with null fields can also differ.

If the intent is to find employees without a department, or documents where `address.city` is missing while `address` exists, check which store API expresses that exact condition. Do not deduce from the name `withIncludeNullValues()` that every presence and absence requirement is supported.

Similarly, `withIgnorePaths("address.city")` only excludes the city path from matching. It does not exclude all other properties of `address`. If the goal is to ignore the whole branch, configure the appropriate parent path and verify behavior against the mapping in use.

## 7. Collections: A Probe Does Not Express Element Quantification

A collection on a domain object often leads to questions such as:

```text
skills contains "Java"
workItems has at least one element with state = OPEN
all workItems have priority >= 8
no workItems are BLOCKED
workItems has at least 3 elements
```

These are requirements on elements, counts, or quantifiers. You cannot assume assigning a sample collection to the probe expresses them.

```java
Employee probe = new Employee();
probe.setSkills(java.util.Set.of("Java"));

Example<Employee> example = Example.of(probe);
// Do not conclude: this query means skills contains Java.
```

Likewise, adding a `WorkItem` to `probe.workItems` is not a shared QBE syntax for generating an `EXISTS` condition over a one-to-many association.

Specifically in JPA QBE, do not treat collections or maps as supported properties for building element-matching predicates in that manner. For other stores, verify concrete support; even if a store has specific array or document matching behavior, do not treat it as a portable Spring Data Commons contract.

### Common Misconceptions

| Attempt | Invalid Conclusion |
| --- | --- |
| Setting `skills = {"Java"}` | Guarantees checking whether the collection contains Java |
| Putting one sample element in `workItems` | Guarantees checking an element matching the sample exists |
| Setting an empty collection | Guarantees finding records with an empty collection |
| Setting collection to `null` and enabling INCLUDE | Guarantees checking for zero elements |
| Configuring `withMatcher("workItems.state", ...)` | Automatically traverses all elements and creates EXISTS query |
| Using `matchingAll()` across multiple element properties | Guarantees all properties match on the same element |

A dotted path does not automatically add "at least one element" semantics. Nor is an empty collection equivalent to a scalar null value. You need an API with explicit operators for those requirements.

## 8. Same Element or Different Elements?

The requirement "has an OPEN work item with priority at least 8" must be understood as two conditions applied to **the same work item**.

Suppose an employee has:

| Work Item | state | priority |
| --- | --- | --- |
| W1 | OPEN | 2 |
| W2 | DONE | 9 |

This employee does not satisfy the requirement, because no single element is both OPEN and has priority at least 8.

The following two expressions are not equivalent:

```text
EXISTS workItem: state = OPEN AND priority >= 8
```

```text
(EXISTS workItem: state = OPEN)
AND (EXISTS workItem: priority >= 8)
```

The second expression allows W1 to satisfy the first condition and W2 to satisfy the second. QBE provides no general API to declare element variable scopes and this EXISTS structure.

In SQL, the intent can be illustrated with a correlated subquery. Table and column names below are purely illustrative:

```sql
SELECT e.*
FROM employee e
WHERE EXISTS (
    SELECT 1
    FROM work_item w
    WHERE w.employee_id = e.id
      AND w.state = 'OPEN'
      AND w.priority >= 8
)
```

In MongoDB, conditions on the same array element typically require an operator such as `$elemMatch` if data is embedded in a suitable structure. Do not treat two conditions on two array paths as automatically guaranteeing the same element.

Clarify "same element," "every element," and "possibly different elements" before choosing an API. Mistakes here cause wrong business semantics, not merely performance issues.

## 9. Matcher Configurations Do Not Expand the Query Language

`ExampleMatcher` has many useful settings, but each has a defined scope:

| Setting | Purpose | Does Not Provide |
| --- | --- | --- |
| `matchingAll()` | Combines evaluated conditions with AND | Arbitrary nested AND/OR groups |
| `matchingAny()` | Combines evaluated conditions with OR | Mandatory constraints outside the OR group |
| `contains()` for strings | Chooses string content matching if supported by store | Collection membership check |
| `withIgnorePaths(...)` | Excludes paths from Example | Joins, EXISTS, or negative conditions |
| `withIncludeNullValues()` | Includes null in matching per store | Arbitrary field-existence or empty-collection checks |
| `withTransformer(...)` | Transforms or drops a property's sample value | Returning a Criteria tree or arbitrary predicate |

For instance, a transformer can normalize a search value. It does not turn `level = 8` in the probe into `level >= 8`. Range comparisons require a query mechanism that supports that operator.

Nor is a matcher the place to enforce constraints like `tenantId = current AND (A OR B)` by switching the whole Example to `matchingAny()`. Mandatory constraints and optional branches must keep their proper logical structure in an appropriate API; the access-control layer must protect data scope accordingly.

## 10. Switching to Specification in a JPA Context

When an application uses Spring Data JPA, `Specification` is an option for dynamic conditions needing explicit logical groups or joins. This is a capability of the JPA module, not a mandatory contract across every Spring Data store.

### 10.1. Preserving AND/OR Grouping

The repository exposes Specification capability:

```java
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.repository.CrudRepository;

public interface EmployeeJpaRepository
        extends CrudRepository<Employee, Long>,
                JpaSpecificationExecutor<Employee> {
}
```

Assuming `address` is an embeddable object on the `Employee` entity, the earlier business condition can be expressed as:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.data.jpa.domain.Specification;

Specification<Employee> activeAndNameOrCity = (root, query, cb) ->
        cb.and(
                cb.equal(root.get("status"), "ACTIVE"),
                cb.or(
                        cb.like(
                                cb.lower(root.<String>get("fullName")),
                                "%an%"),
                        cb.equal(root.get("address").get("city"), "Huế")
                )
        );

Page<Employee> page = jpaRepository.findAll(
        activeAndNameOrCity,
        PageRequest.of(0, 20, Sort.by("id")));
```

Values in the example are constants to keep focus on condition grouping. With real user input in a LIKE expression, define how wildcard characters are escaped or handled per search requirements.

The predicate structure directly mirrors `ACTIVE AND (name OR city)`. If `address` is an association instead of an embeddable, design the corresponding join; do not copy path access verbatim while ignoring mapping.

### 10.2. Conditions on the Same Element of a Collection Association

Suppose `workItems` is a valid collection association on the `Employee` entity. You can use a single join for both conditions on the work item:

```java
import jakarta.persistence.criteria.Join;
import jakarta.persistence.criteria.JoinType;
import org.springframework.data.jpa.domain.Specification;

Specification<Employee> hasOpenHighPriorityWorkItem =
        (root, query, cb) -> {
            Join<Employee, WorkItem> item =
                    root.join("workItems", JoinType.INNER);

            query.distinct(true);

            return cb.and(
                    cb.equal(item.get("state"), "OPEN"),
                    cb.ge(item.<Integer>get("priority"), 8)
            );
        };
```

The example applies both conditions to the same join variable `item`. `distinct` expresses removing duplicate employees when multiple work items match; execution behavior and cost must be evaluated on the actual query.

This illustrates a read query using the JPA Specification API with the `jakarta.persistence` namespace. Do not treat it as shared code for MongoDB or every dependency generation. When pagination or large-collection optimization is needed, consider an EXISTS subquery instead of a join, and inspect both the data query and the count query.

## 11. Choosing a Mechanism by Store and Requirement Type

| Requirement | Does QBE Fit? | Direction to Take |
| --- | --- | --- |
| Optional filtering on a few scalar properties by sample values | Usually fits | QBE with explicit matcher |
| Matching properties inside an embedded object | May fit | QBE if the store supports the mapping and path |
| Filtering by a to-one association | Store-dependent | Check module QBE; use another API if join control is needed |
| `A AND (B OR C)` | Not directly expressible with a flat matcher | Specification, Querydsl, or explicit module query |
| Range comparisons, negation, or aggregate conditions | Probe alone is insufficient | Choose an API with corresponding operators |
| Existence of a collection element satisfying multiple conditions | No shared QBE semantics | EXISTS, join, or suitable array operator |
| Filtering data stored in another document | Cannot infer from a Java object reference | Use query, reference, or aggregation mechanisms supported by the store |
| Reports with grouping, aggregates, multiple data sources | Usually beyond QBE | Store-specific query and dedicated result model |

A derived query method fits when conditions are simple, stable, and the method name remains readable. Do not force a complex dynamic expression into an overly long method name just to avoid an explicit query API.

With MongoDB, `Criteria`, declared queries, or aggregations may fit depending on the requirement. Having `address` embedded in the same document differs from `department` referencing another document. Do not infer that QBE will automatically perform a join simply because the Java model has a `Department department` field.

With JPA, Specification, Querydsl, or `@Query` are options to weigh given existing dependencies and architecture. Pick the simplest mechanism that expresses the requirement accurately, then optimize based on mapping, indexes, and actual data.

## 12. Do Not Use Post-Query Filtering to Mask QBE Limits

A tempting workaround is using QBE for an approximate search and filtering the rest in Java:

```java
// Pattern to avoid if treated as a complete paginated query:
// 1. Read a page via QBE.
// 2. Further filter condition groups or collections in memory.
// 3. Return the original page and totalElements.
```

Suppose the initial query returns 20 employees, of whom only 6 satisfy the remaining condition. This approach can cause:

- The page only contains 6 elements even though other valid records sit on later pages.
- `totalElements` reflects the initial QBE condition, not the final business condition.
- Sorting and pagination are no longer computed over the entire valid record set.
- Traversing lazy associations to filter collections can trigger many extra queries.

Similarly, running two Examples and merging results to simulate OR requires handling deduplication, ordering, pagination, and total record counts. Simply merging two separate pages does not yield a valid page of the combined final result set.

In-memory filtering can be reasonable for a small dataset deliberately loaded in full with no database-level pagination contract. However, that is an architectural decision to document explicitly, not a new expressive capability of QBE.

## 13. Scenarios to Self-Check API Choices

### Scenario A: Finding Employees by Optional Details

Inputs are `status`, `active`, and `address.city`; omitted fields do not filter. All provided conditions must match.

QBE is a good candidate if the store supports `address.city`. Use `matchingAll()`, handle `null` explicitly, and build a minimal probe. Handle the zero-filters case separately to avoid an unintentionally broad query.

### Scenario B: ACTIVE and Matching Name or City

The condition is `status = ACTIVE AND (nameMatch OR cityMatch)`.

A flat matcher cannot express the logical grouping accurately. Switch to an API supporting predicate composition or an explicit structured query.

### Scenario C: Has an OPEN High-Priority Work Item

Conditions apply to the same element of `workItems`.

Do not put a one-element collection into the probe to simulate EXISTS. Choose an API that targets the same element, control record duplication, and verify pagination results if applicable.

### Scenario D: Filtering by Department and Immediately Returning Department Name

This involves two requirements: filtering by association and result shape or loading strategy.

QBE can cover the filtering part if the store supports that association. Fetching related data must be designed separately using the store's projection, fetch, or query features. Succeeding at filtering does not prove the loading strategy is optimal.

### Scenario E: Finding Records Without an Address

First define "without": null association, embedded columns all null, missing field, or empty subdocument.

Only after pinpointing the storage state should you choose a QBE configuration or dedicated query. Do not use a single `null` value in the probe as a catch-all symbol for every kind of absence.

## 14. Key Points for Repository Design

QBE shines when the sample object reflects a relatively simple set of property conditions. Nested paths may be supported, yet they do not bring along logical grouping, collection traversal, relationship loading strategies, or joins across every data store type.

Before extending a repository, write the business requirement as a clear expression: which group is mandatory, which branches are alternatives, which conditions apply to the same element, and whether the data resides in the same record or another relationship. Then check against the capabilities of Commons and the store module in use.

If the condition cannot be expressed directly and verifiably, switch to an appropriate query API. This choice preserves search semantics, pagination metadata, and data scope as the application evolves.
