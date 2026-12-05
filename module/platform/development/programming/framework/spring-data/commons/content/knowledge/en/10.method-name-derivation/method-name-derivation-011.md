# PartTree and Checking Method Names Before Blaming the Database

A repository failing to build a query does not necessarily mean an SQL, schema, or connection error. For derived queries, the method name must be parsed and checked against the Java model before the module can construct a query for the data store.

In the **Method Name Derivation** chapter of Spring Data Commons (`SPRING_DATA_COMMONS`), this lesson uses `PartTree` to inspect that parsing step. The goal is to isolate errors with evidence: what structure the name is parsed into, which property cannot be resolved, and what still needs verification against a real repository.

## 1. What Does PartTree Check?

`PartTree` belongs to the package:

```java
org.springframework.data.repository.query.parser
```

Its basic inputs are a name string and a domain class:

```java
PartTree tree = new PartTree(methodName, Ticket.class);
```

The resulting object describes information such as condition branches, property paths, operators, distinct flag, operation kind, and static sorting. The constructor takes the domain class to resolve referenced properties. See the [PartTree API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/parser/PartTree.html).

Distinguish these layers:

| Layer | Question |
| --- | --- |
| Name parsing | Which conditions and sorts is the name parsed into? Do the Java properties exist? |
| Query method contract | Are parameters, return type, and special parameters valid? |
| Per-module query building | Can the mapping and operators be translated into a store query? |
| Execution | Do connections, permissions, schema, data, and query plans satisfy requirements? |

Calling `new PartTree(...)` directly on a plain POJO requires no database connection. Yet parser success only provides evidence at the name-parsing layer; it does not prove all remaining layers are right.

Commons supplies shared abstractions. JPA, MongoDB, and other modules add query building and execution according to their own capabilities.

## 2. Before Parsing, Confirm the Method Actually Uses Name Derivation

Do not feed every repository method into `PartTree` and treat every failure as an application bug.

| Method Type | How to Handle When Diagnosing |
| --- | --- |
| Truly selected derived query | Parse the name with the corresponding domain class. |
| Method using an active declared query | Read the selected query definition and check binding. |
| Base CRUD method | Check the base method contract and identifier metadata. |
| Default method or custom fragment | Inspect the method body or implementation. |

For example, a freely named method can work thanks to a module's `@Query`. Parsing that free-form name alone does not prove the query declaration is broken.

Another example is `findById`: the base CRUD signature queries by the property mapped as the identifier. That property might be named `pk`, not `id`.

If the domain class only has `pk`, manually parsing the string `findById` may fail because it sees no Java property `id`, even though the base CRUD call remains completely valid under the module's mapping.

Therefore, the first step is determining the active execution path and query lookup strategy. A name that "looks like a derived query" is not enough to conclude which query source is active.

## 3. A Minimal Check Program Without a Database

The example below uses POJOs purely for name parsing. It declares no entities, tables, or collections.

In a project that already has Spring Data Commons and required dependencies, you can place this code in a Java class to inspect the parsed structure:

```java
import java.time.Instant;

import org.springframework.data.repository.query.parser.Part;
import org.springframework.data.repository.query.parser.PartTree;

public class PartTreeProbe {

    public static void main(String[] args) {
        String methodName =
            "findTop3ByStatusAndQueueCodeOrderByCreatedAtDescIdDesc";

        PartTree tree = new PartTree(methodName, Ticket.class);

        System.out.println("distinct=" + tree.isDistinct());
        System.out.println("count=" + tree.isCountProjection());
        System.out.println("exists=" + tree.isExistsProjection());
        System.out.println("delete=" + tree.isDelete());
        System.out.println("maxResults=" + tree.getMaxResults());

        int groupIndex = 0;

        for (PartTree.OrPart group : tree) {
            System.out.println("OR group " + groupIndex++);

            for (Part part : group) {
                System.out.printf(
                    "  %s | %s | args=%d%n",
                    part.getProperty().toDotPath(),
                    part.getType().name(),
                    part.getNumberOfArguments()
                );
            }
        }

        tree.getSort().forEach(order ->
            System.out.printf(
                "sort: %s %s%n",
                order.getProperty(),
                order.getDirection()
            )
        );
    }

    static class Ticket {
        Long id;
        String tenantId;
        String queueCode;
        TicketStatus status;
        TicketPriority priority;
        Instant createdAt;
    }

    enum TicketStatus {
        OPEN, CLOSED
    }

    enum TicketPriority {
        LOW, HIGH
    }
}
```

Output to look for:

```text
distinct=false
count=false
exists=false
delete=false
maxResults=3
OR group 0
  status | SIMPLE_PROPERTY | args=1
  queueCode | SIMPLE_PROPERTY | args=1
sort: createdAt DESC
sort: id DESC
```

How to read it:

- This is a data-retrieval query, not count, exists, or delete.
- `Top3` establishes a maximum limit of three results.
- There is only one OR branch, containing two conditions joined by AND.
- `status` and `queueCode` are the two resolved paths.
- Each equality comparison requires one business argument.
- Static sorting has two criteria and adds no condition arguments.

Methods `getProperty()`, `getType()`, and `getNumberOfArguments()` belong to `Part`. See the [Part API](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/query/parser/Part.html).

For unlimited names, `getMaxResults()` returns null. If using newer APIs such as `getResultLimit()`, check against your project's Commons version; do not change dependencies solely for a diagnostic snippet.

## 4. Using Property Errors to Isolate Issues

Change the tested name to:

```java
new PartTree(
    "findByQueuCode",
    PartTreeProbe.Ticket.class
);
```

The model has `queueCode`, while the method name is missing an `e`. This is a Java property resolution error; editing data in a table will not make a `queuCode` property appear on the class.

An exception chain during repository creation may resemble this illustration:

```text
BeanCreationException: could not create repository bean
  ...
QueryCreationException: could not create query for method
  ...
PropertyReferenceException:
  No property 'queuCode' found for type 'Ticket'
```

Messages and wrapper classes can differ by module, version, and bootstrap setup. What matters is reading the root cause with the property name and the type being resolved.

### Reading Information from the Exception

```java
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.data.repository.query.parser.PartTree;

try {
    new PartTree(
        "findByQueuCode",
        PartTreeProbe.Ticket.class
    );
} catch (PropertyReferenceException ex) {
    System.out.println("missingProperty=" + ex.getPropertyName());
    System.out.println(
        "declaringType=" + ex.getType().getType().getSimpleName()
    );
}
```

`PropertyReferenceException` holds details on the missing name, the examined type, and the already-resolved path segment. See [PropertyReferenceException source, Commons 3.5.x branch](https://github.com/spring-projects/spring-data-commons/blob/3.5.x/src/main/java/org/springframework/data/mapping/PropertyReferenceException.java).

When encountering this error, check:

1. Property spelling in the method name.
2. Whether the domain class matches the repository under inspection.
3. Whether a property was renamed without updating the query method.
4. Whether a column or storage field name was confused with the Java property name.
5. Whether the error occurs at a root property or on a nested path segment.

Do not conclude that the entire system never touched the database from a single stack trace snippet. The narrower conclusion is that the observed cause involves property resolution, so fix it at that layer.

## 5. Checking Nested Paths and Ambiguous Splits

Suppose another model has:

```java
class Shipment {
    Address address;
    String addressZip;
}

class Address {
    String zipCode;
}
```

You want to filter by `address.zipCode` and name it:

```text
findByAddressZipCode
```

Resolution can pick `addressZip` first, then look for `code` inside that property's type. In this model, `addressZip` is `String` and has no `code` path as intended.

This is a case where property names exist, yet the split point does not match the author's intent.

You can mark the traversal boundary explicitly:

```java
PartTree tree = new PartTree(
    "findByAddress_ZipCode",
    Shipment.class
);

for (Part part : tree.getParts()) {
    System.out.println(part.getProperty().toDotPath());
}
```

Path to observe:

```text
address.zipCode
```

The underscore in the example marks the property traversal point; it is neither SQL column notation nor Boolean parentheses.

Path precedence and underscore usage are explained in [Spring Data Commons — Property Expressions](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html#repositories.query-methods.query-property-expressions).

When testing actual paths, use the query method's real domain class. A rewritten POJO missing an ambiguous property can produce different results from the application's real model.

## 6. Successful Parsing Can Still Violate Business Logic

Consider:

```java
PartTree tree = new PartTree(
    "findByTenantIdAndStatusOrPriority",
    PartTreeProbe.Ticket.class
);
```

All properties exist. When iterating by each `OrPart`, you see:

```text
Branch 0:
  tenantId
  status

Branch 1:
  priority
```

The structure is:

```text
(tenantId matches AND status matches)
OR
priority matches
```

It is not:

```text
tenantId matches
AND
(status matches OR priority matches)
```

`PartTree` accepts a syntactically valid structure; it does not know the business requirement that every branch must belong to the same tenant.

If you only call `getParts()` to get a flat list of properties, you might see `tenantId`, `status`, and `priority` all present yet miss the grouping bug. When checking AND/OR structure, iterate `PartTree` by each `OrPart`.

Similarly:

```text
findOpenTicketsByQueueCode
```

can parse into a single condition on `queueCode`. The words `OpenTickets` in the subject do not automatically add `status = OPEN`.

Thus, the criterion "does not throw an exception" differs from "the condition tree matches the requirement."

## 7. Things PartTree Does Not Validate on Its Own

The constructor only receives a name and a domain class. It does not receive the `Method` object, actual argument list, return type, or repository configuration.

### Missing Parameters for an Operator

```java
PartTree tree = new PartTree(
    "findByCreatedAtBetween",
    PartTreeProbe.Ticket.class
);
```

The parser resolves `createdAt` with the `BETWEEN` operator, and the corresponding `Part` reports needing two arguments.

Yet the following signature is still missing one value:

```java
// Wrong parameter contract for BETWEEN.
List<Ticket> findByCreatedAtBetween(Instant from);
```

To confirm the signature is right, check that both range endpoints are present with matching types:

```java
List<Ticket> findByCreatedAtBetween(
    Instant from,
    Instant to
);
```

### Invalid Special Parameter Combinations

The name `findByStatus` parses cleanly, yet the following query method signature has a problem:

```java
Page<Ticket> findByStatus(
    TicketStatus status,
    Pageable pageable,
    Sort sort
);
```

`Pageable` already carries sort information. The query method infrastructure does not allow combining `Pageable` and `Sort` separately like this. Parsing the name alone does not see that combination.

### Mapping and Module Support

A property existing on a class is not necessarily a queryable property under the active mapping. Likewise, having the parser recognize an operator does not guarantee every store can translate that operator into a valid query.

| What the Parser Already Shows | What Still Must Be Verified |
| --- | --- |
| Java path resolves | Persistence mapping and ability to query that path. |
| Operator is recognized | Module supports that operator for the property type used. |
| Argument count needed per Part | Actual signature has enough bindable parameters with matching types. |
| Static sorting in the name | Ability to apply sorting per query and store. |
| `count`, `exists`, `delete`, `distinct` flags | Return types and module execution semantics. |
| Result limit | Selected data matches the expected order and business intent. |

Commons documentation also distinguishes general parser capabilities from datastore-specific capabilities; see [Defining Query Methods](https://docs.spring.io/spring-data/commons/reference/repositories/query-methods-details.html).

## 8. Adding Structural Tests for Contracts That Must Stay Stable

A long query name can still compile after being edited into the wrong meaning. Structural tests help lock down critical contract parts such as limits, conditions, and sorting.

Example using JUnit 5, placed in the same package as the `PartTreeProbe` class above:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.Arrays;
import java.util.List;
import java.util.stream.Collectors;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Sort;
import org.springframework.data.mapping.PropertyReferenceException;
import org.springframework.data.repository.query.parser.PartTree;

class DerivedQueryStructureTest {

    @Test
    void newestTicketsKeepTheirLimitAndOrder() {
        PartTree tree = new PartTree(
            "findTop3ByStatusAndQueueCodeOrderByCreatedAtDescIdDesc",
            PartTreeProbe.Ticket.class
        );

        List<String> paths = tree.getParts().stream()
            .map(part -> part.getProperty().toDotPath())
            .collect(Collectors.toList());

        assertEquals(
            Arrays.asList("status", "queueCode"),
            paths
        );

        assertEquals(Integer.valueOf(3), tree.getMaxResults());

        assertEquals(
            Sort.by(
                Sort.Order.desc("createdAt"),
                Sort.Order.desc("id")
            ),
            tree.getSort()
        );
    }

    @Test
    void misspelledQueuePropertyIsRejected() {
        assertThrows(
            PropertyReferenceException.class,
            () -> new PartTree(
                "findByQueuCode",
                PartTreeProbe.Ticket.class
            )
        );
    }
}
```

These tests do not need to bootstrap a repository or datasource. They verify the parsed structural contract, not the returned data.

If you use them in a real project, obtain the exact method name and real domain class of the repository being protected. A string copied into a test can be forgotten when the real method is renamed. You can retrieve the name via reflection when appropriate, while keeping independent business expectations for conditions, limits, and ordering.

There is no need to write parser tests for every simple CRUD method. Prioritize names with risk of unintended path, grouping, or limit changes.

## 9. Isolation Workflow When a Repository Reports an Error

### Step 1: Capture the Exact Method and Root Cause

Record the full signature, domain type, store module, and the meaningful cause segment in the exception chain.

A `BeanCreationException` only says the bean could not be created. A `QueryCreationException` indicates query creation failed, yet by itself does not distinguish property, binding, or module query errors.

Do not read only the outermost exception name; nor grab only the last line and lose the method and path involved.

### Step 2: Identify the Query Source

Check whether the method uses name derivation, a named query, an annotation query, base CRUD, or a fragment. Apply `PartTree` when it is genuinely on the name-derivation path.

### Step 3: Check the Name Structure Against the Java Model

Inspect:

- The paths of each `Part`.
- `OrPart` groups and AND conditions within each group.
- Operator kinds and required bind argument counts.
- Static sorting, limits, and count/exists/delete/distinct flags.

If a path is wrong, fix the name or model to match the intended contract before looking at SQL.

### Step 4: Cross-Check the Signature

Check the count and types of business arguments, special parameters like `Pageable` and `Sort`, and the return type.

Do not count a special parameter as a condition value simply because it appears in the Java argument list.

### Step 5: Inspect Mapping and Module-Generated Queries

Once the name and signature align, inspect module capabilities, entity/document mappings, conversions, and relevant provider errors.

When an error is detected can vary by module and bootstrap mode. Do not assume every query error appears at startup or always waits until the first call.

### Step 6: Evaluate Execution Errors When Evidence Points There

When errors point to connections, store statements, schemas, permissions, or data constraints, investigate those areas. When a query runs slowly, inspect the actual query and execution plan; `PartTree` does not measure performance.

For integration tests, use the module and data store type matching the application to verify required behavior. Parser tests and integration tests answer different questions.

## 10. An End-to-End Diagnostic Case

Suppose a service fails to start because a repository declares:

```java
List<Ticket> findByQueuCodeAndStatus(
    String queueCode,
    TicketStatus status
);
```

The domain class has `queueCode`, while the stack trace states `queuCode` was not found.

### First Piece of Evidence

Parsing that name with the domain class triggers a property resolution error. This explains the observed failure without needing to hypothesize a missing table column.

Fix the name:

```java
List<Ticket> findByQueueCodeAndStatus(
    String queueCode,
    TicketStatus status
);
```

### Next Piece of Evidence

The tree should have one branch with two parts:

```text
queueCode | SIMPLE_PROPERTY | args=1
status    | SIMPLE_PROPERTY | args=1
```

The signature needs two business arguments in the corresponding order. Only then use the real repository to verify mapping and results.

### Conditions to Confirm Behavior

An integration dataset should have at least:

| Ticket | queueCode | status | Searching SUPPORT and OPEN |
| --- | --- | --- | --- |
| A | SUPPORT | OPEN | Selected. |
| B | SUPPORT | CLOSED | Excluded. |
| C | BILLING | OPEN | Excluded. |

Three records properly distinguish having both conditions from accidentally dropping one condition or turning `And` into `Or`.

If the parser is right yet the integration query still fails, proceed from the new module or database cause. Do not use a successful parse result to cut short verification of the entire query.

## 11. Practice Reading Evidence

Using the properties in `PartTreeProbe.Ticket`, predict before testing:

| Name to Check | What Can Be Concluded at the Parser Layer |
| --- | --- |
| `findByQueueCode` | Has a condition on `queueCode`, needs one argument. |
| `findByQueuCode` | Cannot resolve property under the stated model. |
| `findByCreatedAtBetween` | Recognizes a range on `createdAt`, needs two arguments. |
| `findTop3ByOrderByCreatedAtDescIdDesc` | No filter condition; has limit three and static sorting. |
| `findByTenantIdAndStatusOrPriority` | Two OR branches; tenant appears only in the branch with status. |
| `findOpenTicketsByQueueCode` | Only has the `queueCode` condition; does not auto-add OPEN status. |

After each prediction, separate two answers:

1. What has the parser proven about the name and Java model?
2. What still has to be checked across the signature, module, and data store?

Recording observations this way helps fix the immediate cause while keeping the boundaries of a database-free check clear.
