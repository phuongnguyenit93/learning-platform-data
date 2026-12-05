# Transforming Values Before Matching

In Query by Example (QBE), the probe holds the sample values, while `ExampleMatcher` describes how to use those values to build search conditions. Data received from a form is often not yet in the right format: emails with leading/trailing spaces, lowercase country codes, or empty strings that need to be treated as no filter. Value transformation prepares each property's input before the data store performs matching.

Spring Data Commons provides the `ExampleMatcher.PropertyValueTransformer` abstraction and the `withTransformer(...)` method for this need. This lesson focuses on how to use that shared abstraction, while distinguishing it from write-time data normalization, storage type conversion, and query operators supported by each Spring Data store.

## 1. Identifying Which Value Is Transformed

Suppose the system stores emails under an internal policy: trimmed at both ends and converted to lowercase. A user enters:

```text
Value in probe:       "  LINH@EXAMPLE.COM  "
Value used to search: "linh@example.com"
Stored value:         "linh@example.com"
```

The transformer processes the value taken from the probe to produce the search value. It does not modify stored records and is not a data update call.

The processing flow can be pictured as follows:

```text
Search input
      |
      v
Probe and ExampleMatcher configuration
      |
      v
Store reads properties, applies transformer and matcher rules
      |
      v
Query condition appropriate for the store
      |
      v
Results from repository
```

The diagram shows component roles; query-building details are handled by the module integrating with the data store. Do not assume every store uses the same query expressions or the same string-handling mechanism.

Three points to keep clear:

- A transformer receives the value of a specified property path.
- The transformer's result supplies the value for matching; it does not arbitrarily define a new query operator.
- Transforming the search input does not automatically normalize stored data under the same rule.

## 2. The `withTransformer` API and the `Optional` Contract

Register a transformer using the probe's Java property name:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withTransformer("email", source -> source.map(value ->
        ((String) value).trim().toLowerCase(Locale.ROOT)
    ));
```

The snippet uses `ExampleMatcher` from `org.springframework.data.domain` and `Locale` from `java.util`.

The callback's two data types are:

```text
Input:   Optional<Object>
Output:  Optional<Object>
```

`PropertyValueTransformer` behaves as a function from `Optional<Object>` to `Optional<Object>`. Using `Optional` makes it possible to represent the absence of a value instead of forcing the callback to always receive and return a concrete object.

| Component | Meaning in Use |
| --- | --- |
| `"email"` | Property path in the Java model, not an arbitrary column name |
| `source` present | Property value to prepare for the query |
| `source` empty | Absent value case; the callback must handle it safely |
| `Optional.of(value)` | Value available for the store to continue building the matching condition |
| `Optional.empty()` | No value remains after transformation; condition creation is further subject to the null policy |
| Returning Java `null` | Violates the callback contract; do not use to represent an absent value |

Do not call `source.get()` before checking presence. Using `source.map(...)` as in the initial example safely propagates the empty case.

The value inside `Optional` is declared as `Object`. That does not mean you can arbitrarily return a type incompatible with the property. For a `String` `email`, return a `String`. For an `Integer` `age`, keep a value compatible with `Integer` and the data types the store can query.

### `ExampleMatcher` Returns a New Configuration

Matcher configuration methods return a new matcher. Retain the return value or chain calls:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll();

matcher = matcher.withTransformer("email", source -> source.map(value ->
    ((String) value).trim().toLowerCase(Locale.ROOT)
));
```

If you only call `matcher.withTransformer(...)` and keep using the old `matcher` variable, the new configuration is not applied to the `Example`.

## 3. Full Example: Finding Customers by Email and Country Code

Suppose the application follows two data conventions:

1. Emails used for lookup are stored trimmed and lowercased per application policy.
2. Country codes are stored trimmed and uppercased, such as `VN`.

Lowercasing emails must be a domain policy decision; do not treat it as a rule that holds for every email system. If the product must preserve the originally entered form, you can store the display value separately from the normalized lookup value.

### 3.1. Model Used as the Probe

```java
public class Customer {

    private String id;
    private String email;
    private String countryCode;

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getCountryCode() {
        return countryCode;
    }

    public void setCountryCode(String countryCode) {
        this.countryCode = countryCode;
    }
}
```

This model serves to illustrate the shared API. In real integration, add mapping, identifier configuration, and object instantiation requirements according to the store in use. For instance, JPA entity mapping and MongoDB document mapping are the responsibility of their respective modules, not replaced by Spring Data Commons.

### 3.2. Creating an `Example` with Per-Property Transformers

```java
import java.util.Locale;
import java.util.Optional;
import java.util.function.UnaryOperator;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;
import org.springframework.data.domain.ExampleMatcher.GenericPropertyMatchers;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> byContact(
            String rawEmail,
            String rawCountryCode) {

        if (isBlank(rawEmail) && isBlank(rawCountryCode)) {
            throw new IllegalArgumentException(
                "At least one non-empty search criterion is required"
            );
        }

        Customer probe = new Customer();
        probe.setEmail(rawEmail);
        probe.setCountryCode(rawCountryCode);

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnorePaths("id")
            .withIgnoreNullValues()
            .withMatcher("email", GenericPropertyMatchers.exact())
            .withMatcher("countryCode", GenericPropertyMatchers.exact())
            .withTransformer("email", source -> normalizeText(
                source,
                value -> value.trim().toLowerCase(Locale.ROOT)
            ))
            .withTransformer("countryCode", source -> normalizeText(
                source,
                value -> value.trim().toUpperCase(Locale.ROOT)
            ));

        return Example.of(probe, matcher);
    }

    private static Optional<Object> normalizeText(
            Optional<Object> source,
            UnaryOperator<String> normalizer) {

        if (!source.isPresent()) {
            return Optional.empty();
        }

        Object raw = source.get();
        if (!(raw instanceof String)) {
            throw new IllegalArgumentException(
                "This transformer only accepts String properties"
            );
        }

        String normalized = normalizer.apply((String) raw);
        if (normalized == null) {
            throw new IllegalArgumentException(
                "Normalizer must not return null"
            );
        }

        if (normalized.isEmpty()) {
            return Optional.empty();
        }

        return Optional.of(normalized);
    }

    private static boolean isBlank(String value) {
        return value == null || value.trim().isEmpty();
    }
}
```

Each choice in the example serves a specific purpose:

- `matchingAll()` requires all retained conditions to hold together.
- `withIgnorePaths("id")` states clearly that the identifier is not a filter for this screen.
- `withIgnoreNullValues()` selects the policy of ignoring absent values.
- `exact()` expresses the intent to match the full email and country code.
- Each transformer applies the rule specific to its own property.
- Whitespace-only strings become `Optional.empty()` after normalization.
- The check at the start of the method prevents both filters being empty and leading to an overly broad query.

`trim()` here strips ordinary ASCII-range leading/trailing whitespace. If the product must handle Unicode whitespace variants or special characters, specify the exact character set and use an appropriate normalizer; do not assume `trim()` strips every whitespace-like character.

### 3.3. Executing Through a Repository That Supports QBE

```java
import org.springframework.data.repository.CrudRepository;
import org.springframework.data.repository.query.QueryByExampleExecutor;

public interface CustomerRepository
        extends CrudRepository<Customer, String>,
                QueryByExampleExecutor<Customer> {
}
```

Usage in a service could look like:

```java
Example<Customer> example = CustomerExamples.byContact(
    "  LINH@EXAMPLE.COM  ",
    " vn "
);

Iterable<Customer> customers = repository.findAll(example);
```

Here `repository` is a `CustomerRepository` provided by the application. Before integrating, confirm that the Spring Data module and repository implementation in use support QBE along with the selected matchers. Adding `QueryByExampleExecutor` to the interface does not automatically add QBE support to a store that lacks it.

With stored data adhering to the two conventions at the start of the example, the intended search meaning is:

```text
email equals "linh@example.com"
AND
countryCode equals "VN"
```

This is a condition description, not a guarantee that every store generates the same SQL statement. Actual comparison also depends on string rules, collation, and data store capabilities.

## 4. Distinguishing Transformers from String Matching Rules

A transformer answers: "Which value will be used to search?" A string matcher answers: "How is that value compared?"

| Need | Suitable Configuration or Processing Layer |
| --- | --- |
| Trim whitespace from input values | Transformer or input normalization step |
| Normalize an identifier code to uppercase | Transformer per business domain policy |
| Compare the entire string | `GenericPropertyMatchers.exact()` if supported by the store |
| Compare prefix or substring | `startsWith()` or `contains()` if supported by the store |
| Ignore case during matching | `ignoreCase()` per store capabilities |
| Normalize all records on write | Data write flow and storage policy |
| Convert a property to another storage type | Store's conversion/mapping mechanism |

For instance, a name field may need whitespace trimmed at both ends while still searching by prefix and ignoring case:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        GenericPropertyMatchers.startsWith().ignoreCase()
    )
    .withTransformer("displayName", source -> source.map(value ->
        ((String) value).trim()
    ));
```

This snippet applies to a model with a `String` `displayName` property. If inputs can be whitespace-only, add a criterion-dropping policy like the helper in the full example.

Do not manually add `%` to values to simulate `contains()`:

```java
// Avoid: depends on how the store interprets or escapes the percent character.
.withTransformer("displayName", source -> source.map(value ->
    "%" + value + "%"
));
```

The `%` character does not share the same semantics across SQL, regular expressions, and string search in different stores. Express matching behavior using a supported matcher instead of embedding query syntax into data.

Similarly, converting the search value to lowercase is not equivalent to configuring case-insensitive matching on the data store side. If a record stores `Linh@Example.com`, a transformer producing `linh@example.com` is not enough to guarantee finding that record under a case-sensitive comparison.

## 5. `null`, Empty Strings, and `Optional.empty()`

This is the most error-prone area when designing transformers.

### 5.1. An Empty String Is Still a Value

In Java, `""` and `null` differ. If a transformer returns `Optional.of("")`, the matcher still receives a string value. You cannot assume QBE will interpret that as a request to ignore the property. How stores represent empty strings can also vary.

If the product defines an empty search box as "do not filter by that field," actively turn normalized empty strings into `Optional.empty()` and pick the matching null policy.

### 5.2. The Meaning of an Absent Value Depends on the Null Handler

With a null-ignoring policy like in the example, an absent value after transformation drops the corresponding criterion in QBE implementations that support this mechanism. Do not generalize that into a rule that "`Optional.empty()` always removes the condition."

If you switch to `withIncludeNullValues()`, an absent value may be interpreted as a condition matching null data according to the store's implementation. To ignore a property regardless of its value and null policy, use `withIgnorePaths(...)`.

| Input or Result | Policy in Example | Query Intent |
| --- | --- | --- |
| Email `"  LINH@EXAMPLE.COM "` | Normalize then exact match | Filter by `linh@example.com` |
| Email `"   "` | Normalize to absent, ignore null | Do not filter by email |
| Email `null` | Keep absent, ignore null | Do not filter by email |
| Country code `" vn "` | Normalize then exact match | Filter by `VN` |
| Both inputs empty | Validate before creating `Example` | Reject search request lacking criteria |

The table describes the example's policy, not a substitute for verifying the integrated store's behavior.

### 5.3. Watch Out for Primitive Properties

A larger probe might include `boolean enabled` or `int score`. These fields always carry default values such as `false` or `0`; they cannot represent absence with `null`.

If they are outside the search scope, declare that explicitly:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id", "enabled", "score");
```

If business logic must distinguish "no filter" from "filter by false," consider wrapper types such as `Boolean` in an appropriate model or design a separate probe-building step. A transformer on email will not remove conditions originating from other properties.

## 6. Do Not Mutate the Probe Inside a Transformer

A transformer should be a pure function: same input yields same output, no side effects, and no dependence on mutable state.

Do not write:

```java
.withTransformer("email", source -> {
    probe.setEmail("linh@example.com");
    auditService.recordSearch();
    return source;
});
```

This snippet both mutates the search object and records an event right during condition construction. That makes behavior unpredictable if the matcher is reused, the query is re-executed, or the repository takes different code paths.

Keep transformers solely focused on computing the returned value. Handle business logging, authorization checks, and search auditing in the service or an appropriate layer. Spring Data entity auditing is also a separate responsibility from QBE value transformation.

Do not use callbacks to invoke another repository, call remote APIs, or look up rapidly changing translation tables. If you need to map an external code to an internal code, complete that step before creating the probe and handle errors right during input preparation.

`ExampleMatcher` can be reused when its callbacks are safe to share. However, a probe is usually a mutable object, and `Example.of(...)` does not promise to deep-copy the probe. Therefore, do not mutate the probe after creating the `Example`, especially across concurrent threads.

## 7. Property Paths, Data Types, and Support Boundaries

### 7.1. Use Model Property Names

`withTransformer("email", ...)` references the Java property `email`. It does not rename the queried property and does not map `email` onto another field such as `emailNormalized`.

If the model has a dedicated lookup field, populate the value on that exact field in the probe and configure the transformer for that exact property path.

For nested properties, you may see configuration like:

```java
.withTransformer("address.city", source -> source.map(value ->
    ((String) value).trim()
));
```

Use this only when both the model and the store support that path in QBE. Dot syntax does not automatically enable querying arbitrary associations, collections, maps, or array elements.

### 7.2. Transformers Are Not Arbitrary Type Converters

Suppose property `age` is an `Integer`. Do not return the string `"18"` expecting the store to fix every type mismatch. Even less should you supply a DTO like `AgeRange(18, 30)` in place of an age value hoping to generate a range condition.

If a form submits age as a string, the processing flow should be:

```text
Input string
    -> validate and parse into Integer
    -> set Integer on probe
    -> use QBE with semantics supported by the store
```

For dates and times, establish the time zone and business unit before querying. Truncating a timestamp to the start of the day and using equality matching is not equivalent to finding all records on that day.

### 7.3. Do Not Stretch QBE into an Arbitrary Query Language

A transformer cannot on its own express:

- Value ranges such as age from 18 to 30.
- Nested condition groups with arbitrary Boolean expressions.
- Arbitrary joins or collection matching.
- Full-text search, accent stripping, or relevance ranking.
- A new operator merely by returning a special object or string.

When requirements exceed the store's QBE capabilities, choose a suitable query mechanism provided by that module, such as derived queries, explicit queries, or dynamic query APIs. Base the choice of mechanism on the semantics you need to express, not on callback length.

## 8. Input Normalization vs. Stored Data Normalization

Suppose the data store currently contains three values:

```text
linh@example.com
Linh@Example.com
  linh@example.com
```

The transformer only converts the input to `linh@example.com`. In a case-sensitive and whitespace-sensitive comparison, there is no basis for expecting all three records to match.

A consistent design must decide:

1. Is data normalized right at write time?
2. Must the originally entered value be kept for display?
3. Is there a separate field for lookup or uniqueness constraints?
4. How will legacy data be normalized?
5. Do the store's comparison rules and indexes align with that rule?

`Locale.ROOT` keeps casing rules for technical codes independent of the host machine's default locale. Even so, it is not an automatic choice for every natural-language text. Personal names, Vietnamese content, and identifier codes may require different policies.

Nor does normalizing parameter values alone guarantee a query will always use an index. Collation, store-side operations for case-insensitive matching, matcher types, and index structures can all affect execution plans.

## 9. Common Issues and Fixes

| Symptom | Possible Cause | Fix |
| --- | --- | --- |
| Whitespace still prevents matching | Discarded returned matcher or wrong property path | Reassign matcher, verify property name and actual `Example` passed |
| Lowercased email still not found | Stored data has a different form; comparison is case-sensitive | Check storage policy, collation, and store's `ignoreCase()` support |
| Cleared search box yet results are filtered oddly | Returned `Optional.of("")` or include-null is active | Define criterion-dropping policy explicitly, use empty with matching null handler |
| Query returns too much data | All conditions were dropped after normalization | Check remaining active filters before calling repository |
| Class-cast error occurs | Used string transformer on a non-string property | Separate transformers by property type and verify value contract |
| Results differ across machines | Used default locale for case conversion | Pick an explicit locale matching business policy |
| Unintended `false` or `0` condition appears | Probe has primitive properties not yet ignored | Use `withIgnorePaths(...)` or design data to represent absence |
| Data changes during search | Transformer has side effects or probe mutated after example creation | Keep callbacks pure and keep probe immutable during execution |

Do not log raw emails, phone numbers, or sensitive data directly just to observe a transformer. When diagnosing issues, prefer logging the property name, whether the criterion was retained, and appropriately masked values.

## 10. Practice and Behavior Verification

Use the application's QBE-capable store and prepare data following the chosen policy. You can check these scenarios one by one:

| Scenario | What to Observe |
| --- | --- |
| Enter `"  LINH@EXAMPLE.COM  "` and `" vn "` | Resulting search values are normalized email and code `VN` |
| Enter only country code | No unintended email condition appears |
| Enter whitespace-only email and valid country code | Email is treated as missing criterion per chosen null handler |
| Leave both fields blank | Input validation rejects before calling repository |
| Record exists with email stored outside normalization rules | Distinguish effect of stored data vs. matcher |
| Switch to include null in a separate example | Observe how the store interprets absent values without old assumptions |
| Model gains an extra primitive field | No filter leaks beyond the search screen's scope |

When unit-testing the callback alone, focus on input values, output values, and data types. When testing against the repository, focus on the set of records actually matched in the target store. The two test layers answer two different questions: what the transformer prepares and how the store interprets the condition.

`withTransformer` fits when per-property values need adjustment before matching in QBE. Using it effectively requires aligning three decisions: input normalization rules, the matcher used for comparison, and the actual capabilities of the data store.
