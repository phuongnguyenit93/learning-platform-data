# withIncludeNullValues, withIgnoreNullValues, and Fields to Ignore

In Query by Example (QBE), a probe object (*probe*) does more than supply values to match. Properties currently holding `null`, default values of primitive types, and the list of ignored paths also determine which records the query actually returns.

This lesson explains how to combine `ExampleMatcher.withIgnoreNullValues()`, `withIncludeNullValues()`, and `withIgnorePaths(...)` in Spring Data Commons. The goal is to construct an `Example` that accurately expresses the search requirement while recognizing the limits when handing that request to each Spring Data store module.

## 1. Three Components That Determine QBE Conditions

A QBE query relies on three main components:

- **Probe:** the domain object holding the example values.
- **ExampleMatcher:** the rules for selecting properties and how they are matched.
- **Store module:** the component that translates `Example` into a concrete query, such as a module for relational or document databases.

```java
Example<Customer> example = Example.of(probe, matcher);
Iterable<Customer> customers = repository.findAll(example);
```

`Example`, `ExampleMatcher`, and `QueryByExampleExecutor` are shared abstractions in Spring Data Commons. Commons does not access databases itself and does not guarantee that every data store implements them identically.

For a property that the store module supports querying via QBE, you can visualize the condition-selection flow as follows:

```text
Is property in ignoredPaths?
    Yes -> ignore the property.
    No  -> check the property's value.

Is the value null?
    Yes -> IGNORE: create no condition for the property.
           INCLUDE: include null-matching requirement in Example.
    No  -> use the value and corresponding matching rule.
```

Ignoring a property is different from requiring the property to have a `null` value. If `phone` is ignored, a customer who has a phone number can still match. If `phone` participates with a `null` value, the result must satisfy how the store module interprets that `null`-matching requirement.

## 2. Model Used in the Examples

Consider a customer model with the following properties. Names in the table are Java property names used when calling `withIgnorePaths`.

| Property | Java Type | Meaning |
| --- | --- | --- |
| `id` | `Long` | Identifier managed by the data store |
| `email` | `String` | Customer email |
| `phone` | `String` | Phone number, possibly absent |
| `city` | `String` | City |
| `active` | `Boolean` | Active status |
| `loyaltyPoints` | `Integer` | Loyalty points |

The code snippets below assume `Customer` has a no-arg constructor and corresponding getters and setters. In implementation, add mapping for the store in use, such as entity mapping for JPA or document mapping for MongoDB. This lesson focuses on QBE configuration and does not prescribe a single mapping across all stores.

The repository can expose QBE capability via the shared interface:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

This interface can only be used when the corresponding repository factory and store module support QBE for that model. Adding a Commons interface does not automatically create query capabilities that the store has not implemented.

The examples below use:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
```

To make it easier to observe the two properties `phone` and `city`, several examples intentionally ignore `id`, `active`, and `loyaltyPoints`. This omission is a choice for each illustrative query, not a rule to always ignore those properties in every application.

## 3. withIgnoreNullValues: Null Means Add No Filter

By default, `ExampleMatcher` ignores `null` values. Calling `withIgnoreNullValues()` makes this intent explicit when reading code.

```java
Customer probe = new Customer();
probe.setEmail("lan@example.com");
// phone, city, and other reference properties remain null.

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id", "active", "loyaltyPoints");

Example<Customer> example = Example.of(probe, matcher);
Iterable<Customer> result = repository.findAll(example);
```

In the model above, `phone` and `city` generate no conditions. Semantically, the only remaining condition is:

```text
email matches "lan@example.com"
```

This example does not require the customer to have an empty `phone` or `city`. Nor does it require those two properties to be non-`null`.

This configuration suits a search form with many optional filters: if the user does not enter a city, the system does not filter by city. However, handle separately the case where the form submits an empty string instead of `null` for an unentered field.

### null, Empty String, and Whitespace Are Three Different Values

```java
probe.setPhone(null);   // Ignored when IGNORE null.
probe.setPhone("");     // Non-null value; may produce a condition.
probe.setPhone("   ");  // Still a non-null value.
```

`withIgnoreNullValues()` does not trim strings and does not convert empty strings into `null`. If the UI treats a whitespace-only string as no filter, normalize it at the input mapping step:

```java
static String optionalText(String value) {
    if (value == null) {
        return null;
    }
    String normalized = value.trim();
    return normalized.isEmpty() ? null : normalized;
}
```

Apply this normalization only when it matches business rules. If the user needs to search specifically for an empty string, converting an empty string to `null` will lose that intent.

## 4. withIncludeNullValues: Every Remaining Evaluated Null Matters

`withIncludeNullValues()` switches the matcher's `null` handling to `INCLUDE`.

```java
Customer probe = new Customer();
probe.setEmail("lan@example.com");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("id", "active", "loyaltyPoints");

Example<Customer> example = Example.of(probe, matcher);
Iterable<Customer> result = repository.findAll(example);
```

In the example model, the expected meaning is:

```text
email matches "lan@example.com"
AND phone matches null
AND city matches null
```

Here is a common misconception: `withIncludeNullValues()` does not target only the single `null` property the developer happens to care about. It applies the `INCLUDE` policy to all `null` values still evaluated by the matcher and store module.

With JPA and supported basic properties, the `null`-matching condition is typically expressed using `IS NULL`, not the SQL comparison `= NULL`. You can use the following expression to explain the example's intent, though do not treat it as the exact SQL generated:

```sql
WHERE email = :email
  AND phone IS NULL
  AND city IS NULL
```

### Searching Only for Null phone Without Filtering by city

If the requirement is "find this email, phone number not yet recorded, regardless of city," you must ignore `city`:

```java
Customer probe = new Customer();
probe.setEmail("lan@example.com");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("id", "city", "active", "loyaltyPoints");

Example<Customer> example = Example.of(probe, matcher);
Iterable<Customer> result = repository.findAll(example);
```

Then `phone` still participates as `null`, while `city` does not participate. A record with `city = "Huế"` can still match if it satisfies the other two conditions.

## 5. withIgnorePaths: Excluding Properties from Example

`withIgnorePaths(...)` accepts property paths on the domain object:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id", "phone");
```

When a path is ignored, its value does not become a condition, even when that value is non-`null`:

```java
Customer probe = new Customer();
probe.setEmail("lan@example.com");
probe.setPhone("0900000000");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id", "phone");

Example<Customer> example = Example.of(probe, matcher);
// phone is not used to filter even though probe.phone has a value.
```

### Java Property Names, Not Column Names

If the mapping declares Java property `phoneNumber` corresponding to column `phone_number`, the ignored path must be:

```java
.withIgnorePaths("phoneNumber")
```

Do not use the SQL column name or a mapped field name in place of the domain property name. If the property name changes during refactoring, the path strings must also be updated. Do not rely on an invalid path always failing loudly; how it is handled can depend on the module and execution path.

For nested properties, you can use paths such as `address.city` when the store module supports that structure. Support for traversing relationships, querying collections, and handling a `null` parent object cannot be inferred from dot syntax alone. Check against the specific mapping and store.

### Properties That Commonly Need Review for Ignoring

| Property Group | Risk When Entering the Probe | How to Handle |
| --- | --- | --- |
| `id` | Narrows the search to one identifier; with INCLUDE may require id to be null | Ignore when searching by business criteria |
| `version` | Default or stale value skews the search scope | Ignore if version is not a filter |
| Auditing metadata such as `createdAt`, `updatedBy` | Copying an entity drags along timestamps or modifiers | Include only when users actually filter on them |
| Primitive technical properties | `false` or `0` becomes an unintended condition | Ignore or design a suitable probe |
| Relationships and collections | Uneven QBE support across stores | Verify support and query needs beforehand |
| `tenantId`, access permissions | Ignoring them may widen data into another scope | Keep or enforce constraints in an appropriate mechanism |

Auditing only populates or updates metadata according to application configuration. It does not automatically mark those properties as ignored paths in QBE. Likewise, QBE does not replace authorization or tenant isolation mechanisms.

## 6. Comparison Table of the Three Settings

For each supported property, you can read the configuration as follows:

| Value in Probe | Null Handling | In ignoredPaths? | Meaning |
| --- | --- | --- | --- |
| `null` | IGNORE | No | No condition created from the property |
| `null` | INCLUDE | No | Requires matching null per store module |
| `"Huế"` | IGNORE or INCLUDE | No | Matches the value according to the corresponding rule |
| `null` | IGNORE or INCLUDE | Yes | Property is ignored |
| `"Huế"` | IGNORE or INCLUDE | Yes | Property is ignored |
| `false` of type `boolean` | IGNORE or INCLUDE | No | Non-null value; can produce a condition for false |
| `0` of type `int` | IGNORE or INCLUDE | No | Non-null value; can produce an equals-0 condition |

`ignoredPaths` decides whether to exclude a property from matching altogether. Meanwhile, `null` handling decides the meaning of `null` values among properties that are still evaluated.

## 7. Primitive Default Values Are Not Treated as Null

A common source of bugs is using primitive fields in a search object:

```java
class CustomerProbe {
    private boolean active; // Defaults to false.
    private int loyaltyPoints; // Defaults to 0.
    // Getters/setters omitted.
}
```

Even without calling setters, these two values exist. `withIgnoreNullValues()` does not filter them out because they are not `null`.

The snippet above only illustrates data-type behavior. `Example` must use the domain type supported by the repository; you cannot simply pass an unrelated `CustomerProbe` DTO into a `CustomerRepository` typed for `Customer`.

In the `Customer` model of this lesson, using `Boolean` and `Integer` allows representing "no filter provided" with `null`. If the actual model uses primitives and cannot be changed, ignore the paths whenever the corresponding filters are not requested:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnoreNullValues()
        .withIgnorePaths("id", "active", "loyaltyPoints");
```

Ignore these fields only in queries that do not need to filter on them. When the requirement is "inactive customers," `active = false` is a valid condition and must be kept.

Beyond primitives, values initialized in a constructor can also create unintended conditions, such as `active = true` or `city = "Hà Nội"`. A newly constructed probe is not synonymous with a probe containing no filter values.

## 8. Search Inputs Must Distinguish Three States

A search requirement often needs to express three distinct intents:

| Intent | Example with phone | How to Express |
| --- | --- | --- |
| No filter | Include both customers with and without a phone number | Ignore the path or use null with IGNORE |
| Filter by value | Find number `0900000000` | Assign the value and keep the path |
| Find null values | Find customers without a phone number | INCLUDE null and keep the path |

A single `String phone` field in a DTO, where `null` means both "not provided" and "find null," is insufficient to distinguish all three intents. Additional state is needed at the API or service layer.

The example below models filtering `phone` while also allowing filtering `city` when provided. In this method, `null` for `city` explicitly means do not filter by city.

```java
enum PhoneMode {
    ANY,
    EQUALS,
    IS_NULL
}
```

```java
static Example<Customer> customerExample(
        PhoneMode phoneMode,
        String phone,
        String city) {

    if (phoneMode == null) {
        throw new IllegalArgumentException("phoneMode is required");
    }

    Customer probe = new Customer();
    probe.setCity(city);

    ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id", "email", "active", "loyaltyPoints");

    if (city == null) {
        matcher = matcher.withIgnorePaths("city");
    }

    switch (phoneMode) {
        case ANY:
            matcher = matcher.withIgnoreNullValues()
                    .withIgnorePaths("phone");
            break;
        case EQUALS:
            if (phone == null) {
                throw new IllegalArgumentException(
                        "phone must be provided when using EQUALS");
            }
            probe.setPhone(phone);
            matcher = matcher.withIgnoreNullValues();
            break;
        case IS_NULL:
            // probe.phone remains null.
            matcher = matcher.withIncludeNullValues();
            break;
        default:
            throw new IllegalArgumentException("Invalid PhoneMode");
    }

    return Example.of(probe, matcher);
}
```

Illustrative calls:

```java
// Filter by city, do not filter by phone number.
Example<Customer> first = customerExample(PhoneMode.ANY, null, "Huế");

// Filter by phone number, do not filter by city.
Example<Customer> second = customerExample(
        PhoneMode.EQUALS, "0900000000", null);

// Filter by city and require phone to be null.
Example<Customer> third = customerExample(PhoneMode.IS_NULL, null, "Huế");
```

In the `IS_NULL` branch, properties not serving the query are explicitly ignored to prevent `INCLUDE` from turning them into `null`-matching conditions. If a new property is later added to `Customer`, review this Example builder: the ignore list does not update automatically when the model changes.

When the number of three-state fields grows, assembling ignore lists can become hard to maintain. At that point, evaluate another query mechanism supported by the store instead of forcing every requirement into QBE.

## 9. Matcher Returns a New Configuration; Probe Must Be Managed Separately

Configuration methods on `ExampleMatcher` return a new matcher. You must use the return value:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll();

matcher.withIncludeNullValues(); // Does not update the matcher variable.

matcher = matcher.withIncludeNullValues(); // Properly updated.
```

Both `null`-handling methods replace the same configuration setting. The last call determines the policy of the resulting matcher:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnoreNullValues();
// Resulting matcher uses IGNORE null.
```

You cannot interpret the chain above as "include null for phone, ignore null for city." `withIgnoreNullValues()` and `withIncludeNullValues()` are matcher-level null-handling settings. To keep a `null`-matching requirement for one path while excluding another path, use an appropriate ignore list or a different query mechanism.

You can reuse a matcher as a base configuration, but create a separate probe per request. Do not treat `Example.of(probe, matcher)` as deep-copying the probe: if you keep mutating the probe object, the meaning of queries using it can change. Sharing a mutable probe across multiple requests also invites data and concurrency bugs.

## 10. matchingAll, matchingAny, and Scope Constraints

Earlier examples used `matchingAll()`: participating conditions are combined so all must hold simultaneously.

With `matchingAny()`, including a `null` value can broaden results:

```java
Customer probe = new Customer();
probe.setCity("Huế");

ExampleMatcher matcher = ExampleMatcher.matchingAny()
        .withIncludeNullValues()
        .withIgnorePaths("id", "email", "active", "loyaltyPoints");

Example<Customer> example = Example.of(probe, matcher);
```

In the illustrative model, the remaining two conditions mean:

```text
city matches "Huế" OR phone matches null
```

Customers in other cities can still match because `phone` is `null`. Switching `matchingAll()` to `matchingAny()` does not turn filters into optional filters; it changes how conditions are combined.

If the application needs a condition like:

```text
 tenantId = current tenant
 AND (city = "Huế" OR phone matches null)
```

you cannot simply put all three values into `matchingAny()`. That structure has nested AND/OR groups, which exceeds the flat combination of a matcher. You need a store-appropriate mechanism, such as Specification in a JPA context or an explicit query, while enforcing access constraints at the appropriate layer.

Another case to control is input that yields no conditions: a probe with all `null` values under IGNORE, or all paths ignored. Do not assume this case returns an empty list. Depending on the store and implementation, the query can be very broad. The service layer should define clearly whether unfiltered searches are allowed or whether such input must be rejected.

## 11. Understanding Null According to Each Data Store's Capabilities

Commons configuration expresses intent at the abstraction level; storage semantics must be checked per store.

| Context | What to Understand |
| --- | --- |
| Relational store, e.g., Spring Data JPA | For supported basic properties, null matching usually becomes an `IS NULL` condition; relationships and special types need separate review |
| Document store, e.g., Spring Data MongoDB | A missing field and a field storing null are two different storage states; inspect the generated QBE query and matching semantics |
| Nested objects | Do not infer that a null parent will always translate to all child properties being null |
| Collections, maps, or element conditions | Do not assume QBE supports them just because the domain object represents that structure |
| Other store modules | Confirm QBE support and mapping behavior before relying on the examples |

In particular, for document data, do not claim that `withIncludeNullValues()` always distinguishes "field exists and equals null" from "field does not exist." If business logic must distinguish those two states, you may need a store-specific operator or query API.

Similarly, `withIgnoreNullValues()` does not mean "only fetch records where the property is non-null." To query `IS NOT NULL`, check field existence, compare ranges, or build complex expressions, choose an API that meets those exact needs. Do not ascribe those meanings to the `null`-ignoring policy.

## 12. Illustrative Dataset for Self-Checking Results

Suppose the following records exist and all other fields are ignored in the Example:

| id | email | phone | city |
| --- | --- | --- | --- |
| 1 | `lan@example.com` | `null` | `Huế` |
| 2 | `lan@example.com` | `null` | `null` |
| 3 | `lan@example.com` | `0900000000` | `Huế` |
| 4 | `minh@example.com` | `null` | `Huế` |

Under typical null semantics for basic properties in a relational store, the configurations yield the following expected results:

| Probe and Matcher | Expected id | Explanation |
| --- | --- | --- |
| email = Lan; IGNORE null; matchingAll | 1, 2, 3 | Only email participates |
| email = Lan; INCLUDE null; matchingAll | 2 | Both phone and city must be null |
| email = Lan; INCLUDE null; ignore city; matchingAll | 1, 2 | Phone must be null, city does not participate |
| city = Huế; INCLUDE null; ignore email; matchingAll | 1, 4 | City matches and phone is null |
| city = Huế; INCLUDE null; ignore email; matchingAny | 1, 2, 3, 4 | City matches or phone is null |

In the table, "email = Lan" is shorthand for `email = "lan@example.com"`. The id sets reflect expected membership, not return order. If deterministic ordering or pagination is needed, request sorting and pagination via the repository API supported by the store; matcher null configuration does not provide those capabilities.

When adopting these examples in an application, observe the actual generated queries and results on the store in use. In particular, test data with null values, empty strings, missing fields, and primitive default values to confirm business rules hold after mapping.

## 13. Common Issues and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Turning on INCLUDE returns no results | Multiple unset properties become null-matching requirements together, including id | Keep only paths meant for filtering; ignore the rest |
| Did not enter phone number, yet results were filtered | Input is an empty string or contains whitespace | Normalize per API convention before building the probe |
| IGNORE null, yet only active = false appears | Model uses primitive boolean or an initializer value | Ignore the field when unfiltered or design a suitable representation |
| Called withIncludeNullValues, behavior unchanged | Discarded the returned new matcher | Reassign the variable or chain the builder calls |
| Records from other cities appear | matchingAny allows another condition, such as phone null, to match | Use matchingAll if all conditions are mandatory |
| Ignored path name has no expected effect | Used column name or post-mapping field name | Use the Java property name and verify the path |
| Cannot distinguish missing field from null | Requirement exceeds what the store's QBE expresses | Use a dedicated query API with field-existence conditions |
| After adding a property, INCLUDE query returns fewer results | New property is null and not yet ignored | Review the Example builder whenever the model changes |

When building an Example, start from the list of required business conditions: which properties are unfiltered, which match values, and which must match `null`. Then choose the null policy and ignored paths to reflect that list. This discipline ensures that extending the repository, adding metadata, or switching stores does not silently alter search semantics.
