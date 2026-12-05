# IsNull, IsNotNull, True, False, In, and NotIn

Spring Data Neo4j lets you express many filter conditions directly in repository method names. The keywords `IsNull`, `IsNotNull`, `True`, `False`, `In`, and `NotIn` make it easy to query missing data, boolean values, and value sets without writing Cypher for every case.

To use them properly, you need to understand both Spring Data's method-name parsing rules and Cypher semantics. Neo4j does not store properties with `null` values; a missing property evaluates to `null` during comparison. Therefore, null checks, boolean checks, and list membership behave differently in some ways from what many developers are used to in SQL.

## 1. Domain and repository example

Suppose an application manages users. A person may not have provided an email yet, an account can be enabled or disabled, and status belongs to a defined set of values.

```java
public enum AccountStatus {
    PENDING,
    ACTIVE,
    SUSPENDED,
    CLOSED
}
```

```java
import org.springframework.data.neo4j.core.schema.Id;
import org.springframework.data.neo4j.core.schema.Node;

@Node("Person")
public class Person {

    @Id
    private String personId;

    private String name;

    private String email;

    private Boolean enabled;

    private AccountStatus status;
}
```

`email` is an optional property; `enabled` uses `Boolean` so it can represent `true`, `false`, and an unset state; `status` describes the account status. The repository can declare the following conditions:

```java
import java.util.Collection;
import java.util.List;

import org.springframework.data.neo4j.repository.Neo4jRepository;

public interface PersonRepository extends Neo4jRepository<Person, String> {

    List<Person> findByEmailIsNull();

    List<Person> findByEmailIsNotNull();

    List<Person> findByEnabledTrue();

    List<Person> findByEnabledFalse();

    List<Person> findByStatusIn(Collection<AccountStatus> statuses);

    List<Person> findByStatusNotIn(Collection<AccountStatus> statuses);
}
```

The `findBy` prefix identifies a query method. The remaining part is parsed into property names (`email`, `enabled`, `status`) and trailing condition keywords. Property names must match the persistent properties of the Java entity; if a field uses `@Property` to map to a different name in Neo4j, the method name still uses the Java field name.

## 2. `IsNull`: finding nodes without a property

`IsNull` finds entities where the corresponding property has no value:

```java
List<Person> findByEmailIsNull();
```

Semantically equivalent Cypher condition:

```cypher
MATCH (p:Person)
WHERE p.email IS NULL
RETURN p
```

In Neo4j, a property with a `null` value is not stored as a key-value pair. If a property was never created, or was removed by assigning `null`, the expression `p.email IS NULL` evaluates to true. Thus, `IsNull` is commonly used to find profiles without an email, records without an assigned code, or incomplete data.

Node example:

```cypher
CREATE (:Person {personId: "P-01", name: "An"})
CREATE (:Person {personId: "P-02", name: "Bình", email: "binh@example.test"})
```

`findByEmailIsNull()` will find `P-01` because that node does not have an `email` property.

Spring Data also supports the shorter form `findByEmailNull()`. However, `IsNull` is usually more readable and makes the null-check intent clear.

Do not use `= null` comparisons in Cypher. Use `IS NULL`; ordinary comparison against `null` yields unknown under Cypher's three-valued logic.

## 3. `IsNotNull`: selecting only nodes with a property

`IsNotNull` is the opposite condition:

```java
List<Person> findByEmailIsNotNull();
```

Equivalent Cypher:

```cypher
MATCH (p:Person)
WHERE p.email IS NOT NULL
RETURN p
```

This method only returns nodes that have an `email` property with a non-null value. It fits cases where you need accounts with an email address, nodes with a business code, or populated fields.

You can write the shorter form `findByEmailNotNull()`. Just like `IsNull`, prefer the full form when method names need to be clear during code review.

Note: `IsNotNull` checks for property existence, not whether the email format is valid or deliverable. Format validation, email verification, and authentication status remain separate business rules.

## 4. `True` and `False`: filtering boolean values

For boolean properties, you can place the keyword at the end of the method name without passing a parameter:

```java
List<Person> findByEnabledTrue();

List<Person> findByEnabledFalse();
```

Semantically, the two methods correspond to:

```cypher
MATCH (p:Person)
WHERE p.enabled = true
RETURN p
```

```cypher
MATCH (p:Person)
WHERE p.enabled = false
RETURN p
```

Spring Data also allows `findByEnabledIsTrue()` and `findByEnabledIsFalse()`. `True`/`False` are condition keywords, not boolean parameters passed to the method.

### Distinguishing `False` from `NotTrue`

With a `Boolean` field, three states can exist:

| Value in graph | `findByEnabledTrue()` | `findByEnabledFalse()` |
| --- | --- | --- |
| `true` | Returned | Not returned |
| `false` | Not returned | Returned |
| Property does not exist | Not returned | Not returned |

`False` only matches the boolean value `false`; it does not mean "not true" inclusive of missing data. In Cypher, comparing against a missing property returns `null` (unknown), and `WHERE` only keeps rows where the condition evaluates to true.

If business logic needs both `false` and unset values, express the condition explicitly:

```cypher
MATCH (p:Person)
WHERE p.enabled = false OR p.enabled IS NULL
RETURN p
```

You can use `@Query` for this combined condition, or split into separate repository methods and merge results in the service layer if appropriate. Do not replace `False` with `NotTrue` based on assumed semantics.

With a primitive `boolean` field, Java only has `true` and `false`; it cannot represent a missing property. Use `Boolean` when the domain genuinely has an unset state. If the property is required, validate on write to avoid missing data.

## 5. `In`: finding values within a set

`In` filters entities whose property belongs to the parameter collection:

```java
List<Person> findByStatusIn(Collection<AccountStatus> statuses);
```

Method call:

```java
List<Person> activeOrPending = repository.findByStatusIn(
    List.of(AccountStatus.ACTIVE, AccountStatus.PENDING)
);
```

Equivalent Cypher condition:

```cypher
MATCH (p:Person)
WHERE p.status IN $statuses
RETURN p
```

`$statuses` is a parameter bound from the collection; do not concatenate values directly into the Cypher string. This is both clearer and avoids escaping bugs and injection risks.

`In` fits requirements such as:

- Finding accounts in one of several allowed statuses.
- Fetching people whose IDs appear in a selected list.
- Finding products matching a set of SKUs sent by a UI filter.

Parameters typically use `Collection<T>`, `Iterable<T>`, or a collection type supported by your Spring Data version. Element types should be compatible with the entity property type so conversion does not fail.

## 6. `NotIn`: excluding a set of values

`NotIn` returns entities whose property value is not in the collection:

```java
List<Person> findByStatusNotIn(Collection<AccountStatus> excludedStatuses);
```

Example:

```java
List<Person> notClosedOrSuspended = repository.findByStatusNotIn(
    List.of(AccountStatus.CLOSED, AccountStatus.SUSPENDED)
);
```

Equivalent Cypher condition:

```cypher
MATCH (p:Person)
WHERE p.status NOT IN $excludedStatuses
RETURN p
```

`NotIn` is useful when excluding certain statuses from results, such as omitting closed or suspended accounts. However, it does not automatically include nodes lacking the `status` property. If `p.status` does not exist, `p.status NOT IN $excludedStatuses` evaluates to `null`, so the node is excluded by `WHERE`.

If you also need nodes without a status, write it explicitly:

```cypher
MATCH (p:Person)
WHERE p.status IS NULL
   OR p.status NOT IN $excludedStatuses
RETURN p
```

In a repository, you can use `@Query` for this combined case to express the business rule accurately.

## 7. Null semantics in `In` and `NotIn`

Cypher uses three-valued logic: an expression can evaluate to `true`, `false`, or `null` (unknown). In a `WHERE` clause, only rows evaluating to `true` are kept. Therefore, missing values and null elements in lists can yield unexpected results if you think purely in binary true/false logic.

Cases to watch out for:

| Scenario | `value IN $values` | `value NOT IN $values` |
| --- | --- | --- |
| Value in list, list has no nulls | `true` | `false` |
| Value not in list, list has no nulls | `false` | `true` |
| `value` missing or null | `null` | `null` |
| Value does not match and list contains a null element | `null` | `null` |

For example, the list `['ACTIVE', null]` does not mean "ACTIVE or any value". If the node's value is not `ACTIVE`, the `IN` check can evaluate to `null` because the null element cannot be definitively compared. In `WHERE`, that row is not kept.

Therefore:

- Do not pass collections containing null elements unless business logic intentionally relies on unknown semantics.
- Do not pass a null collection itself in place of an empty list.
- Validate and strip null values in the service layer before calling the repository.
- If missing-property nodes must be included, add an explicit `IS NULL` branch.

## 8. Empty collections and optional inputs

Empty collections have specific semantics in Cypher:

```cypher
"ACTIVE" IN []       // false
"ACTIVE" NOT IN []   // true
```

Consequently, `findByStatusIn(List.of())` typically returns no nodes with a non-null status. `findByStatusNotIn(List.of())` may return all nodes with a non-null `status`. Nodes missing `status` are still excluded because the comparison yields null.

Do not assume an empty list means "ignore this filter". If no status is selected in the UI and business logic wants all results returned, handle that explicitly in the service layer:

```java
public List<Person> searchByStatuses(Collection<AccountStatus> statuses) {
    if (statuses == null || statuses.isEmpty()) {
        return personRepository.findAll();
    }
    return personRepository.findByStatusIn(statuses);
}
```

If an empty list is supposed to mean "no status is allowed", preserve `In` semantics and optionally return an empty list early to avoid an unnecessary query. The decision must follow the API contract, not assumptions about the method name.

## 9. Combining multiple keywords in a derived query

Conditions can be combined with `And` and `Or` following repository naming rules:

```java
List<Person> findByEnabledTrueAndEmailIsNotNull();

List<Person> findByStatusInAndEnabledTrue(Collection<AccountStatus> statuses);

List<Person> findByEmailIsNullOrEnabledFalse();
```

The first example finds enabled accounts that already have an email. The second filters by a list of statuses while requiring `enabled = true`. The third retrieves users without an email or whose accounts are disabled.

When conditions grow long, have multiple `Or`/`And` groups, or combine null checks with lists in complex logic, consider `@Query`. An explicit Cypher statement can be easier to verify than an overly long, hard-to-read method name.

## 10. Keyword reference table

| Keyword | Example method name | Cypher semantics |
| --- | --- | --- |
| `IsNull` / `Null` | `findByEmailIsNull()` | `email IS NULL` |
| `IsNotNull` / `NotNull` | `findByEmailIsNotNull()` | `email IS NOT NULL` |
| `True` / `IsTrue` | `findByEnabledTrue()` | `enabled = true` |
| `False` / `IsFalse` | `findByEnabledFalse()` | `enabled = false` |
| `In` | `findByStatusIn(statuses)` | `status IN $statuses` |
| `NotIn` | `findByStatusNotIn(statuses)` | `status NOT IN $statuses` |

The property name in the method is the Java property name. For example, if an entity has `@Property("account_status") private AccountStatus status;`, the method name is still `findByStatusIn(...)`, not `findByAccount_statusIn(...)`.

## 11. Testing edge cases

When testing derived queries, do not create only a single matching node. Create test data for each case to verify null semantics and collection semantics.

| Test data | Expectation |
| --- | --- |
| `email` does not exist | Matches `IsNull`, does not match `IsNotNull` |
| `email` has a valid string | Matches `IsNotNull`, does not match `IsNull` |
| `enabled = true` | Matches `True` |
| `enabled = false` | Matches `False` |
| `enabled` does not exist | Matches neither `True` nor `False` |
| `status` in list | Matches `In`, does not match `NotIn` |
| `status` outside list | Does not match `In`, matches `NotIn` |
| `status` does not exist | Matches neither `In` nor `NotIn` |
| Empty input collection | Verify exact API contract for `In` and `NotIn` |
| Collection with null element | Strip nulls or intentionally test unknown semantics |

If a derived query returns unexpected results, check the property name, parameter type, actual stored data, and Cypher semantics in turn. You can write an equivalent Cypher query to compare against the repository output. For performance-critical queries, inspect execution plans with `EXPLAIN` or `PROFILE` and create indexes on frequently filtered properties when appropriate.

## Conclusion

`IsNull` and `IsNotNull` check whether a property is missing or present; `True` and `False` match the corresponding boolean values; `In` and `NotIn` compare a property against a parameter collection. In Neo4j, missing properties evaluate to null during comparison, and Cypher uses three-valued logic, so `False` does not include null, `NotIn` does not automatically return nodes missing the property, and collections containing null can turn a condition into unknown. Define empty/null input semantics clearly, combine keywords purposefully, and test edge cases so derived queries remain readable and predictable.
