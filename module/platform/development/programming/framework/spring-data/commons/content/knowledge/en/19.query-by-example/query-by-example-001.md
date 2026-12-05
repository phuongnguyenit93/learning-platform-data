# Probe, Example, and ExampleMatcher

## 1. What Need Does Query by Example Solve?

A search screen often has many optional fields: customer last name, city, active status. Users may fill in one, two, or none of the fields. If every combination required its own derived query method name, the repository would easily end up with many nearly identical methods.

Query by Example, abbreviated as QBE, lets you describe part of this need using a probe object and matching rules. The application populates the target values into the object, creates an Example, and passes the Example to a repository that supports QBE execution.

The three core components are:

| Component | Role | Question It Answers |
| --- | --- | --- |
| Probe (the example object) | Holds the values used as matching inputs | Which values to match? |
| ExampleMatcher | Defines how values and properties are interpreted | How to match them? |
| Example<T> | Combines the probe with the matcher into a query input | Which search configuration to hand to the executor? |

Within the scope of **SPRING_DATA_COMMONS**, these abstractions belong to the shared infrastructure. Each data store module is responsible for translating an Example into a concrete query. Do not assume that every module supports QBE or that every matching mode has the same capabilities across all data stores.

## 2. Mental Model of a QBE Query

You can picture the flow as:

```text
Search input
    → set values on probe
    → choose rules via ExampleMatcher
    → Example.of(probe, matcher)
    → QueryByExampleExecutor executes
    → results per repository contract
```

For example, the probe contains:

```text
lastName = "ng"
city     = "HCM"
active   = true
```

The matcher specifies:

```text
lastName: starts with, case-insensitive
city:     exact string match
active:   value match
null:     ignore
combine:  all conditions must match
```

The query intent is:

```text
lastName starts with "ng" under ignoreCase rule
AND city matches "HCM"
AND active = true
```

This is a logical description to understand Example, not a literal SQL string that Commons always generates verbatim. How it is expressed in SQL, a document query, or another mechanism is decided by the module and data store.

## 3. A Probe Is a Domain Object Holding Search Values

Suppose the domain type `Customer` is mapped with corresponding properties and accessors:

| Property | Illustrative Type | Assumed Initial Value |
| --- | --- | --- |
| `id` | `Long` | `null` |
| `firstName` | `String` | `null` |
| `lastName` | `String` | `null` |
| `city` | `String` | `null` |
| `active` | `Boolean` | `null` |
| `age` | `Integer` | `null` |

In the example, wrapper types Boolean and Integer make it possible to distinguish an unspecified condition from concrete values such as false or 0.

Creating a probe:

```java
Customer probe = new Customer();
probe.setLastName("ng");
probe.setCity("HCM");
probe.setActive(Boolean.TRUE);
```

A probe is a Customer instance used as a template. Creating a probe and setting values does not call `save`, does not insert a record into the database, and does not run a query on its own.

QBE evaluates property values according to the matcher. It does not know whether a user typed into a field or whether a constructor initialized that value, unless the application explicitly expresses the difference through the model and ignore rules.

You do not need to load a real Customer from the database to use as a probe. For a search screen, creating a fresh instance and explicitly setting only the searchable properties is usually easier to control than reusing a stateful entity.

## 4. Example<T> Binds a Probe with a Matcher

The main types live in `org.springframework.data.domain`:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll();
Example<Customer> example = Example.of(probe, matcher);
```

You can also use the default matcher:

```java
Example<Customer> example = Example.of(probe);
```

In that case, you need to understand the default behavior rather than assuming every value will be interpreted like an arbitrary filter.

Key points:

- By default, properties with null values are ignored.
- Evaluated properties are typically combined requiring all of them to match.
- Non-null values, including false, 0, or an empty string, do not automatically mean "no condition selected."
- The default string strategy and level of support depend on the module. If you need a specific matching style, declare it explicitly and verify that it is supported.

An Example is an input descriptor; execution happens in the repository. Creating an Example neither proves that matching data exists nor confirms that a query ran successfully.

### 4.1. Do Not Treat Example as a Deep Copy of the Probe

Example holds a reference to the probe; do not assume `Example.of` deep-copies the entire domain object and freezes its values.

```java
Example<Customer> example = Example.of(probe, matcher);

// Do not do this after finalizing the query input.
probe.setCity("HN");
```

Mutating the probe can make the input of a later execution differ from the intent when the Example was created. Create and finalize the probe per request, then keep it stable while the Example is in use.

A matcher can be reused according to its immutable contract; a mutable probe should not be shared arbitrarily across concurrent requests.

## 5. ExampleMatcher Defines How Matching Works

A matcher for the customer search example:

```java
import org.springframework.data.domain.ExampleMatcher;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id")
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withMatcher(
                "lastName",
                ExampleMatcher.GenericPropertyMatchers
                        .startsWith()
                        .ignoreCase());
```

Step-by-step meaning:

| Configuration | Meaning |
| --- | --- |
| `matchingAll()` | Included conditions must all match together |
| `withIgnorePaths("id")` | Do not use id as a condition, even if the probe has an id value |
| `withIgnoreNullValues()` | Ignore null properties |
| `withStringMatcher(EXACT)` | Set the global string rule to exact matching per module capabilities |
| `withMatcher("lastName", ...)` | Customize lastName specifically to starts-with and ignoreCase |

Per-property configuration can override the corresponding global options. Therefore, city still uses the global string rule, while lastName has its own matching behavior.

Property path names must match the domain model. Using a SQL column name or a field name from a different search DTO is not necessarily a valid path for the Customer probe.

### 5.1. Matcher Is Immutable

The `with...` methods return a new matcher. You must retain the returned instance:

```java
ExampleMatcher base = ExampleMatcher.matchingAll();

base.withIgnoreCase(); // The new matcher is discarded.

ExampleMatcher caseInsensitive = base.withIgnoreCase();
```

The base variable still references the previous configuration. This rule makes it possible to derive multiple variants from a shared matcher without accidentally modifying a matcher used elsewhere.

## 6. Executing with QueryByExampleExecutor

If the module's repository implementation supports QBE, you can mix the executor into the interface:

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, Long>,
                QueryByExampleExecutor<Customer> {
}
```

Declaring the interface does not give a module that lacks QBE support an implementation on its own. You must confirm the capabilities of the module in use.

A complete example using all components:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setLastName("ng");
probe.setCity("HCM");
probe.setActive(Boolean.TRUE);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIgnorePaths("id")
        .withIgnoreNullValues()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withMatcher(
                "lastName",
                ExampleMatcher.GenericPropertyMatchers
                        .startsWith()
                        .ignoreCase());

Example<Customer> example = Example.of(probe, matcher);

Iterable<Customer> customers = repository.findAll(example);

for (Customer customer : customers) {
    System.out.println(customer.getId());
}
```

According to the QueryByExampleExecutor contract, `findAll(example)` returns Iterable. A specific repository may provide a more convenient return type via a module-specific interface, but you should not assume every executor returns List.

## 7. Checking Results Against a Small Dataset

Suppose we have these records:

| id | firstName | lastName | city | active | age |
| --- | --- | --- | --- | --- | --- |
| 101 | An | Nguyễn | HCM | true | 28 |
| 102 | Bình | Nguyễn | HCM | false | 35 |
| 103 | Chi | Ngô | HN | true | 30 |
| 104 | Dũng | Trần | HCM | true | 40 |
| 105 | Lan | Nguyễn | HN | true | 22 |

With the probe and matcher above, the intent is to receive record 101:

- 101 matches the last name prefix, city, and active.
- 102 does not match active.
- 103 and 105 do not match city.
- 104 does not match the lastName prefix.

The example assumes the module can execute starts-with and ignoreCase as requested. Actual collation and string handling rules still need to be checked against the data store in use.

`ignoreCase` is not synonymous with stripping Vietnamese diacritics or normalizing every Unicode form. Do not infer that searching `nguyen` will automatically match `Nguyễn` just because ignoreCase is enabled.

## 8. Null, Empty Strings, and Default Values Differ

### 8.1. Null Is Ignored by Default

In the main probe, firstName and age are null so they do not become conditions under the chosen matcher. They are not interpreted as requiring `firstName IS NULL` or `age IS NULL`.

This is a convenient way to represent unselected search fields, provided the domain object does not assign unintended default values on its own.

### 8.2. Empty Strings Are Not Automatically Ignored

```java
probe.setCity("");
```

This is a non-null value. With the EXACT matcher, the matching intent can become finding an empty city as interpreted by the module, rather than omitting the city condition.

Therefore, form inputs should go through an explicit decision step: blank strings are ignored, kept as-is, or treated as invalid.

Example of normalizing before setting on the probe:

```java
String normalizedCity = cityInput == null ? null : cityInput.trim();

if (normalizedCity != null && !normalizedCity.isEmpty()) {
    probe.setCity(normalizedCity);
}
```

This is an application policy, not automatic behavior of Example.

### 8.3. Primitives Have No Unselected State

If the domain uses:

```java
private boolean active;
private int age;
```

A new instance normally starts with active equal to false and age equal to 0. They are not null, so they can participate in matching even when the user has not selected those two criteria.

Ways to handle this include:

- Ignoring the corresponding paths when you do not want to filter on those properties.
- Designing the model with wrapper types if it fits the data semantics and mapping.
- Using a separate input DTO to track selected criteria, then building the probe and matcher intentionally.

`withIgnoreNullValues()` does not turn false or 0 into null.

### 8.4. Constructors and Field Initializers Can Also Create Conditions

If an entity assigns city, status, or a timestamp on instantiation, those values can appear in the probe. QBE does not automatically distinguish between user-entered values and initialization values meant for entity creation.

In particular, do not use an already-loaded entity or an input object containing various metadata fields directly as a probe without reviewing which properties will participate.

## 9. When You Want to Match Null Values

You can use `withIncludeNullValues()` to request that null properties be included in matching logic. In supporting modules, this corresponds to checking for missing or null values according to the data store's semantics.

Keep in mind this is a broad setting, not scoped only to the single field the author happens to have in mind.

Example using the same six-property model in this guide:

```java
Customer probe = new Customer();
probe.setCity("HCM");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withIncludeNullValues()
        .withIgnorePaths("id", "firstName", "lastName", "age")
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT);

Example<Customer> example = Example.of(probe, matcher);
```

Ignored paths do not participate. The remaining two properties are city with value HCM and active currently null. The intent is:

```text
city matches "HCM"
AND active is null
```

If you do not ignore the other properties, they can become additional null conditions. In document stores, you also need to understand how the module and database distinguish or combine a missing field with a field whose value is null.

Do not turn on include-null merely to "search more thoroughly" without clearly determining what every null in the probe means.

## 10. Combining Conditions: matchingAll and matchingAny

`matchingAll()` requires all included conditions to match. `matching()` is the standard way to create a matcher with match-all semantics.

`matchingAny()` requires at least one condition to match.

Still using the probe with lastName, city, and active:

| Combination Mode | Logical Intent |
| --- | --- |
| matchingAll | Last name has prefix ng AND city HCM AND active true |
| matchingAny | Last name has prefix ng OR city HCM OR active true |

With the sample dataset, matchingAny can return all five records: each record matches at least one of the three criteria. It does not mean swapping AND for OR only across a subset of fields the caller has in mind.

QBE is not an arbitrary Boolean expression builder. Do not use a single matcher assuming it can express:

```text
active = true
AND (lastName starts with "ng" OR city = "HCM")
```

A structure with grouped conditions like the above requires another suitable query mechanism, such as an explicit query or a predicate API supported by the module.

If a mandatory condition must always be true, do not assume `matchingAny()` will still keep that condition ANDed with the remaining ones.

## 11. String Matching Options

ExampleMatcher provides string strategies to describe search intent:

| Strategy | Intent |
| --- | --- |
| DEFAULT | Use the default handling decided by the module |
| EXACT | Match the entire string value |
| STARTING | String starts with the probe value |
| ENDING | String ends with the probe value |
| CONTAINING | String contains the probe value |
| REGEX | Match by regular expression if supported by the module |

Not every store supports the entire table. For instance, regex capability cannot be inferred merely from the enum having a REGEX value.

You can configure string properties globally or customize individual paths. Choose the appropriate scope:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
        .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
        .withMatcher(
                "lastName",
                ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase());
```

In this example, lastName uses contains and ignoreCase; other string properties still follow the global configuration. This approach is usually clearer than enabling CONTAINING for every string when a few fields such as codes or statuses require exact matching.

Collation, index usability, and character handling in the data store can affect results and performance. A more flexible matcher does not mean a cheaper query by default.

## 12. Reading One, Reading Many, Counting, and Checking Existence

QueryByExampleExecutor provides operations with distinct meanings:

```java
Iterable<Customer> matches = repository.findAll(example);

long total = repository.count(example);

boolean exists = repository.exists(example);

Optional<Customer> single = repository.findOne(example);
```

`Optional` belongs to `java.util.Optional`. Each line above is a separate execution call; they are not four free views over a single already-loaded result.

| Operation | When Appropriate | Things to Remember |
| --- | --- | --- |
| findAll | Need the matching records | Result set may be large |
| count | Only need the count | No need to load full entities just to count in the application |
| exists | Only need to know whether a matching record exists | Does not replace a data-reading contract |
| findOne | Condition is expected to match at most one record | Multiple results cause a cardinality error, rather than silently picking the first element |

`findOne` may throw `IncorrectResultSizeDataAccessException` if there is more than one result. Creating a probe does not make a condition unique by itself.

## 13. Adding Sorting and Pagination

Example describes matching conditions. Sort and Pageable are separate inputs for controlling ordering and pagination.

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.domain.Sort;

Pageable pageable = PageRequest.of(
        0,
        20,
        Sort.by(
                Sort.Order.asc("lastName"),
                Sort.Order.asc("firstName"),
                Sort.Order.asc("id")));

Page<Customer> page = repository.findAll(example, pageable);
```

The example assumes the module supports this execution form. Using id as a secondary key makes the ordering deterministic when multiple customers share the same last and first names.

Keep these distinctions clear:

- A matcher does not define result ordering on its own.
- `withIgnorePaths("id")` only removes id from matching conditions; it does not forbid using id in sort and does not strip id from returned data.
- Page contains pagination metadata, which may incur a count query cost depending on the implementation.
- Example is not a projection. Ignoring email or age in matching conditions does not mean only the remaining fields are fetched from the database.

If you need projections combined with QBE, you must use a mechanism supported by the module and version, such as the corresponding fluent query capability. Do not switch the probe type to an arbitrary DTO and assume QBE will query the entity using that DTO.

## 14. Building a Probe from Search Input

A clean way to organize code is to separate UI search data from the domain object. A search DTO expresses the chosen criteria; a service translates it into a probe and matcher.

Even without creating a separate DTO in the example, you can encapsulate the logic in a helper method:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public Example<Customer> customerExample(
        String lastNamePrefix,
        String city,
        Boolean active) {

    Customer probe = new Customer();

    String prefix = lastNamePrefix == null
            ? null : lastNamePrefix.trim();
    String normalizedCity = city == null ? null : city.trim();

    if (prefix != null && !prefix.isEmpty()) {
        probe.setLastName(prefix);
    }

    if (normalizedCity != null && !normalizedCity.isEmpty()) {
        probe.setCity(normalizedCity);
    }

    if (active != null) {
        probe.setActive(active);
    }

    ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id", "firstName", "age")
            .withIgnoreNullValues()
            .withStringMatcher(ExampleMatcher.StringMatcher.EXACT)
            .withMatcher(
                    "lastName",
                    ExampleMatcher.GenericPropertyMatchers
                            .startsWith()
                            .ignoreCase());

    return Example.of(probe, matcher);
}
```

The method assumes the remaining properties of Customer have their initial states as shown in the model table. It deliberately selects three search criteria instead of feeding every field from an input object into the query.

`active = false` is still a valid criterion and is set on the probe. `active = null` means do not filter by status under this method's contract.

If none of the three criteria are selected, the Example may contain no restricting conditions under this configuration. The application must decide whether that represents a paginated view-all request or invalid input. QBE does not impose a product policy for an empty form.

## 15. Capability Boundaries of QBE

QBE fits conditions based on property values, especially searches with many simple optional criteria. It does not replace a full query language.

Limits to keep in mind:

1. **No arbitrary grouped Boolean expressions.** matchingAll and matchingAny are not a freely nestable AND/OR tree.
2. **No automatic range expressions.** Setting age to 18 does not mean age greater than or equal to 18. Non-string types are typically matched for exact values according to module capabilities.
3. **No automatic IN generation from arbitrary collections.** Matching collections and maps is not a general QBE capability.
4. **No full join and aggregation API.** Requirements for grouping, aggregations, special joins, or complex conditions may need another tool.
5. **String capabilities depend on the store.** Starts-with, contains, ignoreCase, and regex must be verified explicitly.

Some modules support nested property access via paths such as `address.city` for suitable relationships or structures. This does not imply support for arbitrary collection traversal or nested logical groups. You also need to evaluate what data is fetched and how the query executes when nested properties are involved.

When requirements go beyond these limits, move to a query mechanism suited to the module rather than putting dummy values into the probe or trying to interpret a matcher as an operator it does not provide.

## 16. Common Pitfalls

| Symptom | Possible Cause | Where to Check |
| --- | --- | --- |
| No results even though data looks right | Primitives, initializers, or other fields became conditions | List all probe values and non-ignored paths |
| Empty form returns huge number of records | All values were ignored so no conditions remain | Define empty-form policy and result limits |
| Wanted to skip city, but query searches empty string | Set city to empty string instead of null or ignore path | Input normalization and criterion-selection rules |
| Enabled include-null and lost all results | Multiple null fields became conditions together | Check all null properties and ignore paths |
| Enabled ignoreCase but no effect as expected | Discarded new matcher or expected diacritic stripping | Check assignment, per-property config, and collation |
| matchingAny returns overly broad results | Every criterion participates in OR | Write out desired logical expression before choosing matcher |
| findOne reports multiple results | Condition does not guarantee uniqueness | Choose findAll or add business-correct criteria |
| Ignored field in matcher but data still includes it | Confused matching condition with projection | Separate query condition design from result shape |
| Changing probe alters later query results | Shared mutable object | Create probe per request and keep it stable |
| REGEX does not run | Module does not support that strategy | Check store capabilities or use another query mechanism |

## 17. Integration Verification Cases

A representative dataset should include null values, false, 0, empty strings, accented names, and multiple records matching only part of the criteria.

| Case | What to Verify |
| --- | --- |
| One criterion has a value | Query applies only the selected criterion |
| Multiple criteria with matchingAll | Conditions are combined with AND |
| Same probe with matchingAny | Results reflect OR across the exact scope |
| Null property with ignore-null | That property does not become a condition |
| Null property with include-null | Null value matched per store semantics |
| active false and age 0 | Not skipped as unselected values |
| Blank string from form | Follows input normalization policy |
| id present in probe but ignored | Does not accidentally filter by id |
| with method called | New matcher is actually used |
| Multiple results with findOne | Does not silently return an arbitrary result |
| With sorting and multiple pages | Content, order, and metadata match expectations |
| Store with custom string rules | Results match actual collation and support |

Code that only builds an Example in memory does not prove the module's query is correct. You must verify execution against a representative data store and configuration before deploying in an application.

## 18. Self-Assessment Scenarios

### A. Why Are Only Inactive Customers Returned?

The domain uses primitive boolean active, so a new probe instance has active equal to false. The user only enters a city, yet all results are inactive customers.

Explain how the default value became a condition and give two ways to represent an unselected active filter.

### B. Include-Null Makes the Query Too Strict

The team wants to find customers without an age so they enable withIncludeNullValues, while the probe still has several other null properties.

List the conditions that may have been added unintentionally. Design a matcher or suitable query mechanism to express the requirement accurately.

### C. Wanting AND with an OR Group

The requirement is active customers whose last name starts with ng or who live in HCM. The author selects matchingAny for all three fields.

Write the actual expression the matcher describes. Explain why another mechanism is needed if active must always be a mandatory condition.

### D. Search String Not Ignored

The UI sends city as three spaces. The service puts the raw value into the probe and uses EXACT.

Identify the input policy that must be decided before creating the Example and the difference between null, a blank string, and a real city.

### E. Reused Probe

A service stores a probe in a shared field and mutates its properties per search request.

Analyze the impact of mutable state and the fact that Example holds the probe. Propose a way to construct stable query inputs for each request.

### F. Wanting Age Between 18 and 30

The team sets age to 18 and expects ExampleMatcher to interpret it as a lower bound.

Explain the actual meaning of the probe value and choose the type of query mechanism to consider for an age range.

## 19. Practical Workflow

1. Identify allowed search criteria and the meaning of an unselected value.
2. Create a fresh probe with deliberate source values.
3. Choose matchingAll or matchingAny according to the logical expression actually required.
4. Configure null handling, ignore paths, and string matching at the right scope.
5. Create the Example and keep the probe stable while in use.
6. Execute using a QueryByExampleExecutor supported by the module.
7. Add sorting, pagination, or another result mechanism per its own contract.
8. Verify results against data containing nulls, default values, and partial matches.

The probe supplies the values, ExampleMatcher supplies the rules, and Example binds those two parts into a query input. Understanding these three roles clearly helps you use QBE properly for simple searches and recognize when a requirement calls for a different query tool.
