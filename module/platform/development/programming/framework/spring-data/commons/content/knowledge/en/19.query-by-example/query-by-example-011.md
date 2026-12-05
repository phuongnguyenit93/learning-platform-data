# Comparing ExampleMatcher Semantics with Store Behavior

An `ExampleMatcher` can clearly describe a requirement like "name contains An, ignoring case." However, search results also depend on the Spring Data module, domain type mapping, data store comparison rules, and actual stored data. The same Java configuration is not a guarantee that every store will generate the same query or return the same results in every environment.

In the **Query by Example** chapter of **SPRING_DATA_COMMONS**, this lesson guides comparing two layers: **the semantics expressed by the matcher** and **the behavior executed by the store**. This comparison helps apply shared Spring Data abstractions accurately to each data store's capabilities instead of inferring compatibility merely from Java code compiling cleanly.

After this lesson, you will be able to:

- Distinguish the Commons API contract from the capabilities of a specific Spring Data module.
- Explain differences caused by collation, null values, missing fields, and data mapping.
- Identify what evidence to gather when QBE results differ from expectations.
- Design integration tests verifying search behavior against the store in use.
- Decide when to continue using QBE and when another query mechanism is needed.

## 1. Which Layers Does a QBE Query Pass Through?

The processing flow can be pictured as follows:

~~~text
Business requirement
      |
      v
Probe + ExampleMatcher
      |
      v
Example<T>
      |
      v
Repository and the store's Spring Data module
      |
      v
Query per domain type mapping
      |
      v
Store: data, collation, indexes, null rules...
      |
      v
Results mapped back to objects
~~~

Each layer answers a different question:

| Layer | Question to Answer |
|---|---|
| Business | In what sense does the user mean "search like"? |
| Probe | Which properties actually hold sample values? |
| Matcher | Which properties to ignore, how to combine conditions, how to match strings? |
| Spring Data module | Does it support that configuration and how does it translate it into a query? |
| Mapping | Which column, field, or storage structure corresponds to each Java path? |
| Store | How do comparisons, nulls, collation, and indexes behave? |
| Reading results | What data is returned and how is it mapped back to objects? |

You cannot look at the matcher alone to deduce every behavior underneath.

For example:

~~~java
Customer probe = new Customer();
probe.setDisplayName("An");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers
            .contains().ignoreCase()
    );

Example<Customer> example = Example.of(probe, matcher);
~~~

The intent is: evaluate `displayName`, find strings containing `"An"`, and ignore case differences. The matcher does not directly specify SQL, MongoDB query syntax, index names, or concrete collations.

## 2. Commons Provides the Descriptive Language; Store Modules Provide Execution

`Example`, `ExampleMatcher`, and `QueryByExampleExecutor` belong to the shared abstraction layer. They help applications describe probes and criteria without writing every query manually.

However, QBE support is not just a matter of having an interface:

- The base repository must provide a suitable QBE execution implementation.
- The domain type must be validly mapped by the store.
- The matcher options used must fall within the module's capabilities.
- Store data and configuration must satisfy the comparison policy the application requires.

Example repository declarations across two different applications:

~~~java
// Application using Spring Data JPA
public interface CustomerJpaRepository
        extends JpaRepository<CustomerEntity, Long> {
}
~~~

~~~java
// Application using Spring Data MongoDB
public interface CustomerMongoRepository
        extends MongoRepository<CustomerDocument, String> {
}
~~~

Both domain types may represent the same customer concept while differing in mapping and identifier type. There is no need to force them into one class just to make QBE code look identical.

What can be shared is the search policy, such as "name by prefix, email by full value." Translating that policy into an appropriate `Example` and repository must still respect each application's model.

### 2.1. Successful Compilation Does Not Prove Store Support

`ExampleMatcher.StringMatcher` has a `REGEX` option. That does not mean every adapter executes regex in QBE.

For example:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.REGEX);
~~~

The Java code above builds a matcher cleanly. Yet at execution time:

- Spring Data JPA QBE does not support `REGEX`.
- Spring Data MongoDB supports regex matching in QBE.
- For other modules, verify the capability set of that specific module.

Do not assume an unsupported option will automatically fall back to `contains()` or be safely ignored.

## 3. Build a Comparison Table Before Concluding There Is a Bug

A useful comparison table separates **intent**, **implementation**, and **observed outcome**.

| Configuration or Data | QBE-Level Intent | What to Compare Against Store |
|---|---|---|
| `exact()` | Match full string value | Does equality distinguish case, accents, or trailing spaces? |
| `startsWith()` | Match string prefix | How does the module translate it and is there a suitable index? |
| `contains()` | Match substring | Does it use LIKE, regex, or something else; how are special characters handled? |
| `ignoreCase()` | Request ignoring case | Does the store implement this via functions, regex, collation, or another mechanism? |
| `caseSensitive()` | Request case-sensitive match | Does the actual comparison satisfy that requirement? |
| Ignore null | Do not use null values as filters | Is the probe actually null or holding a default value? |
| Include null | Include nulls in the example | How does the store distinguish null from a missing field? |
| `address.city` | Nested property config | Is the path mapped, QBE-supported, and populated on the probe? |
| `matchingAll()` | Combine selected conditions with AND | Which conditions actually entered the query? |
| `matchingAny()` | Combine selected conditions with OR | Is any condition overly broad causing extra results? |

This table does not replace module documentation. It helps ask the right questions when verifying behavior.

## 4. String Matching: Same Intent, Different Translations

### 4.1. Example with Customer Name

Suppose the probe holds:

~~~java
probe.setDisplayName("An");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers
            .startsWith().ignoreCase()
    );
~~~

In a relational store, the intent might be expressed using a comparison similar to:

~~~sql
-- Semantic illustration, not guaranteed generated SQL.
WHERE LOWER(display_name) LIKE LOWER(:prefix)
-- :prefix carries the meaning of a pattern starting with "An"
~~~

In a document store, the intent might be expressed using a start-anchored regex pattern with a case-insensitive flag.

Both approaches may return the same results on simple ASCII data, yet still differ in:

- Unicode casing rules.
- Handling of special characters.
- Index usability.
- Representation of missing or null values.
- Execution cost on large datasets.

The examples above only illustrate how intent is expressed. To know the exact query, observe the running adapter and version.

### 4.2. DEFAULT Is Not a Complete Business Policy

If no explicit match mode is set, the matcher may use the store's default behavior. Do not interpret `StringMatcher.DEFAULT` as "every store is guaranteed to use the exact same comparison."

If the requirement is matching the full email, state it explicitly:

~~~java
.withMatcher(
    "email",
    ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase()
)
~~~

If the requirement is matching a name prefix:

~~~java
.withMatcher(
    "displayName",
    ExampleMatcher.GenericPropertyMatchers.startsWith().ignoreCase()
)
~~~

Explicit expression does not remove store differences, yet it reduces ambiguity during comparison.

### 4.3. Probes Hold Data, Not Query Syntax

With `contains()`, set the probe to `"An"`; do not manually rewrite it as `"%An%"`.

`"%"`, `"_"`, `"."`, and `"*"` carry different meanings in SQL LIKE and regex. Modules may escape special characters to implement the chosen match mode. Do not treat characters in the probe as query operators on your own.

If you intentionally use `REGEX` on a supporting store, the sample string can carry genuine regex syntax. In that case, pattern allowlists and query cost must be governed separately; it is not equivalent to an ordinary substring search box.

## 5. ignoreCase Does Not Guarantee Every Linguistic Comparison

### 5.1. Letter Case and Collation

Consider the data:

~~~text
An
an
AN
~~~

`exact().ignoreCase()` expresses the intent to treat case differences as insignificant. The store may fulfill that request via case folding, comparison rules, or query patterns.

Conversely, `exact().caseSensitive()` does not alter a column's or database's collation on its own. If the adapter emits an equality comparison and that comparison runs under a case-insensitive collation, results may still treat `"An"` and `"an"` as equal.

Therefore, when customer codes strictly must distinguish `"KH-001"` from `"kh-001"`, the contract must cover both storage configuration and actual comparison semantics. Looking only at the `caseSensitive()` call is not enough.

### 5.2. Accent-Insensitivity and Unicode Are Separate Requirements

The following pairs test different concerns:

| Value Pair | Concern to Test |
|---|---|
| `An` and `an` | Letter case |
| `Da Nang` and `Đà Nẵng` | Diacritics and linguistic comparison rules |
| Same accented letter encoded in two Unicode forms | Representation normalization |
| `An` and `An ` | Whitespace and data-type comparison rules |

Do not interpret `ignoreCase` as accent stripping or full-text normalization.

If the product needs accent-insensitive search, design storage and querying explicitly, such as a normalized search field. That field must be kept consistent across creation, updates, and legacy data migration.

### 5.3. Filtering and Sorting Are Two Separate Contracts

Searching with `ignoreCase()` does not automatically produce case-insensitive sorting.

~~~java
repository.findAll(
    example,
    Sort.by("displayName").ascending()
);
~~~

The matcher determines the selected record set. `Sort` describes ordering, while the store decides how to compare for ordering based on its capabilities and configuration.

Two stores may select the exact same set of customers yet sort them differently. When testing the matcher, compare identifier sets; when testing ordering, write a separate test with explicit sort rules.

## 6. Null in the Probe vs. Null in the Store Are Different Questions

### 6.1. Ignoring Null Is a Decision When Building Conditions

~~~java
Customer probe = new Customer();
probe.setDisplayName("An");
// email = null

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues();
~~~

Here, `email = null` means do not add an email filter. It does not mean the query only selects records where email is null.

If every meaningful property is ignored, the probe may end up with no effective conditions. Then the query may select all data. The application must define whether unfiltered searches are allowed or whether at least one criterion is required.

### 6.2. Including Null Requires Understanding the Storage Model

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIncludeNullValues();
~~~

When choosing include-null, review every property on the probe, not just the field the user currently cares about. Unset fields can also enter the conditions.

In a relational database, a column can hold SQL NULL. In a document store, two states can exist:

~~~json
{ "customerKey": "C01", "email": null }
~~~

~~~json
{ "customerKey": "C02" }
~~~

The first document has the `email` field with value null; the second lacks that field altogether.

At the raw MongoDB query level, a filter `{ "email": null }` can match both states. Yet do not conclude from that alone that every QBE query on every store shares that exact behavior. Inspect what filter the module generates and whether the matcher can express "field exists and equals null."

If business logic must distinguish null from missing, a store-specific query may fit better than QBE.

### 6.3. Primitives and Constructors Alter the Probe

~~~java
private boolean active;
~~~

A new object has `active = false` if not reset. That is a value that can enter conditions even though the UI selected no status.

Meanwhile:

~~~java
private Boolean active;
~~~

allows using `null` to represent no filter when the matcher ignores null.

Also check constructors, field initializers, and automatically instantiated child objects. If a constructor sets `active = true`, skipping the setter does not make that field return to null.

Before concluding the store misinterprets the matcher, inspect the actual probe received by the repository.

## 7. Mapping and Property Paths

### 7.1. Use Java Property Names

~~~java
.withMatcher(
    "displayName",
    ExampleMatcher.GenericPropertyMatchers.contains()
)
~~~

`displayName` is the path in the Java model, even if the storage column is named `display_name` or something else specified by mapping.

The Spring Data module uses metadata to translate the path to the store's structure. Do not replace the property name with a column name simply because you saw the column name in SQL logs.

String path names must also be reviewed whenever renaming fields in the model. Surrounding Java code may still compile while path configurations have gone stale.

### 7.2. Nested Properties Do Not Guarantee Querying Every Structure

~~~java
Address address = new Address();
address.setCity("Ha Noi");

Customer probe = new Customer();
probe.setAddress(address);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "address.city",
        ExampleMatcher.GenericPropertyMatchers
            .exact().ignoreCase()
    );
~~~

Check:

1. Is `address.city` a valid path on the domain type?
2. Does the probe actually have a city value?
3. Does the store support traversing that structure via QBE?
4. Does the embedded-object or relationship mapping produce the expected condition?

A single nested property does not share the same capabilities as a collection or map. Do not infer from the `address.city` example that QBE will express "there exists at least one element of orders matching both conditions" across every store.

### 7.3. Data Types and Converters Also Affect Behavior

Two fields with the same Java type name do not necessarily share the same storage representation. For example, an enum status might be persisted as a string, an integer, or a converted value.

For date/time, numeric, or custom value types, verify both mapping and converters. QBE mainly uses equality comparisons for non-string values; a single sample value does not automatically express a date range, greater-than, or less-than.

If the requirement is "created this month," do not place a single date on the probe hoping the store infers the entire date range.

## 8. Global Configuration and Per-Property Configuration

Before analyzing the store, determine the effective matcher for each path.

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase()
    .withMatcher(
        "email",
        ExampleMatcher.GenericPropertyMatchers.exact()
    )
    .withMatcher(
        "accountCode",
        ExampleMatcher.GenericPropertyMatchers
            .exact().caseSensitive()
    );
~~~

Meaning:

| Property | Match Mode | Case Sensitivity |
|---|---|---|
| Other strings populated on probe | Contains | Ignored per global config |
| `email` | Full value | Inherits ignore case |
| `accountCode` | Full value | Case-sensitive per property config |

A per-property configuration overrides only the options it explicitly sets. Do not read `withMatcher("email", exact())` as "clear all global configuration for email."

In addition, `ExampleMatcher` is immutable:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll();

// Returned new matcher is discarded.
matcher.withIgnoreCase();
~~~

The correct way is keeping the return value:

~~~java
matcher = matcher.withIgnoreCase();
~~~

These bugs happen before translating into a store query. They do not need an explanation involving collation or indexes.

## 9. A Complete Example for Comparison

Assume the `Customer` domain type has properties `id`, `customerKey`, `displayName`, `email`, `accountCode`, `active`, plus getters/setters. `active` uses `Boolean`; unselected filters are left null.

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class CustomerSearchExamples {

    private CustomerSearchExamples() {
    }

    public static Example<Customer> create(
            String name,
            String email,
            Boolean active) {

        Customer probe = new Customer();
        probe.setDisplayName(trimToNull(name));
        probe.setEmail(trimToNull(email));
        probe.setActive(active);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id", "customerKey", "accountCode")
            .withMatcher(
                "displayName",
                ExampleMatcher.GenericPropertyMatchers
                    .startsWith().ignoreCase()
            )
            .withMatcher(
                "email",
                ExampleMatcher.GenericPropertyMatchers
                    .exact().ignoreCase()
            );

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
~~~

This example makes three explicit decisions:

- Normalize inputs before building conditions.
- Use only permitted properties as filters.
- Configure distinct matching modes for name and email.

The `trimToNull` helper here uses `trim()`, not a full Unicode whitespace normalizer. Adjust that policy if the data domain requires it.

The call:

~~~java
Example<Customer> example = CustomerSearchExamples.create(
    " an ",
    "AN@EXAMPLE.COM",
    Boolean.TRUE
);
~~~

is interpreted at the business level as:

~~~text
displayName starts with "an", ignoring case
AND email equals "AN@EXAMPLE.COM", ignoring case
AND active = true
~~~

There are no conditions on `id`, `customerKey`, or `accountCode`.

If results are wrong, you can inspect each component above in sequence. Using a minimal probe makes tracing the root cause much easier than passing an object populated from the entire form directly.

## 10. Verifying Behavior Against a Real Store

### 10.1. Separate Configuration Checks from Execution Checks

There are two distinct questions:

| Question | Appropriate Test Type |
|---|---|
| Does the Example factory preserve the right probe and matcher? | Condition-builder unit check |
| Does the store execute the search requirement accurately? | Integration test with repository and real store |

A mock repository returning a hardcoded list does not prove `ignoreCase()` or `contains()` is properly supported by the store. It only checks interactions or surrounding logic.

When changing stores or upgrading module versions, only tests running through the adapter and data store provide evidence of query behavior.

### 10.2. Small Dataset That Distinguishes Hypotheses

Use a dataset containing both records that must match and records that must be excluded:

| customerKey | displayName | email | active |
|---|---|---|---|
| `C01` | `An` | `An@Example.com` | `true` |
| `C02` | `an` | `an@other.com` | `false` |
| `C03` | `Binh An` | `binh.an@example.com` | `true` |
| `C04` | `Anh` | `anh@example.com` | `true` |
| `C05` | `Binh` | `binh@example.com` | `true` |

Assume the store supports the match modes under test and performs standard case-insensitive matching for these ASCII strings:

| Probe and Matcher | Expected Key Set |
|---|---|
| Name `an`, `startsWith().ignoreCase()` | `C01, C02, C04` |
| Name `an`, `contains().ignoreCase()` | `C01, C02, C03, C04` |
| Name `an`, `exact().ignoreCase()` | `C01, C02` |
| Email `AN@EXAMPLE.COM`, `exact().ignoreCase()` | `C01` |
| Only `active = false` | `C02` |
| Prefix name `an` AND `active = true` | `C01, C04` |

Having `C03` distinguishes prefix matching from substring matching. Having `C05` catches queries that accidentally stop filtering by name.

### 10.3. Example Order-Independent Result Assertion

The snippet below assumes `repository` implements `QueryByExampleExecutor<Customer>`, the dataset above is loaded, and the test includes JUnit Jupiter:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.StreamSupport;

import org.junit.jupiter.api.Test;
import org.springframework.data.domain.Example;

@Test
void findsActiveCustomersByNamePrefix() {
    Example<Customer> example = CustomerSearchExamples.create(
        "an",
        null,
        Boolean.TRUE
    );

    Iterable<Customer> rows = repository.findAll(example);

    Set<String> actualKeys = StreamSupport
        .stream(rows.spliterator(), false)
        .map(Customer::getCustomerKey)
        .collect(Collectors.toSet());

    Set<String> expectedKeys = new HashSet<>(
        Arrays.asList("C01", "C04")
    );

    assertEquals(expectedKeys, actualKeys);
}
~~~

This is an illustrative test method body inside an integration test class, not a complete store bootstrap configuration. Repository setup, domain mapping, and fixture loading must follow the application's module.

Comparing key sets verifies filter conditions without depending on default ordering. If the application also needs to verify ordering or duplicate counts, write a separate test suited to that check.

### 10.4. Additional Environment-Dependent Cases

Beyond the ASCII test suite, include a dedicated group of scenarios:

- Case sensitivity on account codes when stores use different collations.
- Cities with and without diacritics.
- Empty strings, whitespace, and trailing spaces.
- Null values versus missing fields in document stores.
- Nested properties with a value versus without a parent object.
- Special characters inside search strings.
- Matcher modes unsupported by the module.

Do not preset an expectation that results "must match everywhere" for scenarios where store contracts differ. First decide which behavior the application wants, then configure or choose queries to achieve that behavior.

## 11. Gathering Evidence When Results Differ from Expectations

A practical investigation moves from input toward output:

1. **Pin down the requirement:** write down the business criteria and expected key set on a small dataset.
2. **Inspect the probe:** verify values after normalization, especially nulls, blank strings, and fields with defaults.
3. **Inspect the effective matcher:** check match mode, case sensitivity, ignored paths, and `matchingAll/Any`.
4. **Inspect the mapping:** confirm property names, embedded objects, converters, and storage types.
5. **Observe the query:** use logging or diagnostic tools suited to the module.
6. **Compare the store:** examine raw data, collation, and how comparisons run.
7. **Evaluate indexes:** once results are correct, inspect the execution plan and query cost.

An evidence record should include:

| Information | Purpose |
|---|---|
| Spring Data module and store versions | Identify the execution environment |
| Normalized probe | Know the exact queried values |
| Effective matcher | Know the requested rules |
| Relevant mappings | Understand paths and data types |
| Query and parameter values | Inspect how the adapter translated it |
| Sample data | Reproduce matching and non-matching records |
| Actual vs. expected results | Pinpoint where the contract diverged |

Query logs may omit parameter values unless corresponding observation settings are enabled. Do not read a SQL statement with placeholders and guess bound values without confirming them.

When sharing evidence from real data, include only necessary fields and mask personal information. The goal is reproducing the comparison, not copying entire customer records.

## 12. Indexes, Pagination, and Consistency Live Outside the Matcher

### 12.1. Same Results Do Not Imply Same Performance

Two stores can both return `C01, C02, C04` while one uses an efficient index and the other scans many records.

Factors to measure include:

| Option | Potential Impact |
|---|---|
| `exact()` | Usually suits specific lookups, depending on comparison type and indexes |
| `startsWith()` | Can leverage suitable indexes, depending on translation and store |
| `contains()` or `endsWith()` | Risk reading lots of data due to lacking a fixed prefix |
| `ignoreCase()` | May alter query expressions and index usability |
| Regex | Depends on pattern, anchoring, and store characteristics |

Performance cannot be proven just by inspecting the matcher configuration.

### 12.2. Pagination Does Not Fix Filter Conditions

~~~java
repository.findAll(
    example,
    PageRequest.of(
        0,
        20,
        Sort.by("displayName").ascending()
            .and(Sort.by("id").ascending())
    )
);
~~~

The example assumes the repository exposes a QBE method accepting `Pageable`, such as `JpaRepository`, and the domain type has a sortable `id` property.

Ordering with a tie-breaker key resolves positions among records sharing the same name within a fixed dataset. It does not turn the query into an immutable snapshot while data is concurrently inserted or modified.

Total-element metadata on a `Page` may also require a separate count query depending on execution. Consistency across reads depends on transactions and the store, not `ExampleMatcher`.

## 13. When Is Another Query Mechanism Needed?

QBE fits filter forms based on sample values and matching rules supported by the module.

Switch to another mechanism when requirements involve:

- Condition groups like `active = true AND (name matches q OR email matches q)`.
- Numeric ranges, date ranges, or greater-than / less-than comparisons.
- Conditions on collections, maps, or structures unsupported by QBE.
- Distinguishing field existence from null values.
- Regex on a module that does not support regex via QBE.
- Full-text search, relevance ranking, or language analyzers.
- Store-specific comparisons that the matcher cannot express adequately.

In a JPA application, consider Specification or declared queries. In MongoDB, use queries or the module's criteria API. The exact choice rests on the expression to represent and data store capabilities.

A shared abstraction is helpful when it describes the requirement adequately. Choosing a store-specific API for a requirement beyond QBE's scope is a sound design decision.

## 14. Comparison Exercise

Against your application's store, carry out these steps:

1. Write one sentence describing the policy for name, email, status, and account code.
2. Create a probe containing only properties belonging to that policy.
3. Run the scenarios from the dataset table in section 10; compare the resulting key sets.
4. Add mixed-case, accented, null, and empty-string data to map behavioral boundaries.
5. Observe at least one generated query; point out which part corresponds to each matcher condition.
6. Pick one scenario whose result depends on the store, then state explicitly which behavior the application actually needs.
7. Check whether QBE expresses that policy completely or whether a different query is needed.

Complete the tracking table:

| Scenario | Matcher Meaning | Observed Behavior | Meets Business Requirement? | Adjustment |
|---|---|---|---|---|
| Prefix name, ignore case | Record before running | Record actual key set | Yes/No | Matcher, data, or query |
| Case-sensitive code | Record before running | Record actual comparison rule | Yes/No | Mapping, collation, or query |
| Null email | Record before running | Distinguish null vs. missing field if applicable | Yes/No | Null policy or another API |
| Unaccented city | Record before running | Record results with accented strings | Yes/No | Normalization or dedicated search |

What to build is the habit of linking business requirements with execution evidence: the probe reveals the values, the matcher reveals the rules, the module reveals the translation capability, and the store reveals the actual comparison. When those four pieces are compared clearly, using Query by Example becomes explainable, verifiable, and maintainable as the application changes storage environments.
