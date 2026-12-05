# String Matching, ignoreCase, and Per-Property Customization

In Query by Example (QBE), placing a string into the probe object is not enough to express the exact search requirement. The value `"An"` can mean matching the entire name, starting with "An", ending with "An", or containing "An" anywhere. Whether letter case is sensitive or ignored is also a separate decision.

This lesson belongs to the **Query by Example** chapter of **SPRING_DATA_COMMONS**, focusing on how to use `ExampleMatcher` to express those choices. It is a shared Spring Data abstraction: the matcher expresses intent, while each data store's Spring Data module translates that intent into a concrete query. Therefore, understanding the API must go hand in hand with understanding the limits of the store in use.

After this lesson, you will be able to:

- Choose the string matching mode suited to the business requirement.
- Configure `ignoreCase` globally or per property.
- Combine multiple rules in a single `Example`, including nested property paths.
- Distinguish matcher configuration from data normalization and data store comparison rules.
- Avoid unintended conditions from `null`, empty strings, and primitive types.

## 1. Separating the Probe Object from Matching Rules

A QBE query has three components:

| Component | Role |
|---|---|
| Probe | The example object containing the values to search for |
| `ExampleMatcher` | Rules for property selection, string matching, case sensitivity, and value handling |
| `Example<T>` | Combines the probe with the matcher to pass to the repository |

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setDisplayName("An");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers.startsWith().ignoreCase()
    );

Example<Customer> example = Example.of(probe, matcher);
~~~

The intent of this example is: select customers whose `displayName` starts with `"An"`, ignoring case differences according to the store's comparison capabilities.

Code snippets in this lesson assume `Customer` is a valid domain type mapped by the Spring Data module in use. The model has the following properties with standard getters and setters:

| Java Property | Type | Meaning |
|---|---|---|
| `id` | `Long` | Identifier |
| `displayName` | `String` | Display name |
| `email` | `String` | Email address |
| `accountCode` | `String` | Account code |
| `active` | `Boolean` | Active status |
| `address` | `Address` | Address object having a `city` property of type `String` |

How `Address` is mapped depends on the store; for example, it may be an embeddable value in JPA or an embedded document in MongoDB. Examples using the `address.city` path assume the store supports accessing that property via QBE.

Unused values in the probe are left `null`. Under the default null-ignoring policy, they do not generate search conditions.

## 2. String Matching Modes

`ExampleMatcher.StringMatcher` describes the matching mode for string properties. The helper methods on `GenericPropertyMatchers` configure individual properties directly.

| Intent | `StringMatcher` | Per-Property Configuration |
|---|---|---|
| Use store's default behavior | `DEFAULT` | Omit match mode or use `storeDefaultMatching()` |
| Equal to the entire string | `EXACT` | `exact()` |
| Starts with the sample string | `STARTING` | `startsWith()` |
| Ends with the sample string | `ENDING` | `endsWith()` |
| Contains the sample string | `CONTAINING` | `contains()` |
| Matches a regular expression | `REGEX` | `regex()`, if supported by the store |

For example, with probe `displayName = "An"` and case-sensitive comparison:

| Stored Value | `EXACT` | `STARTING` | `ENDING` | `CONTAINING` |
|---|---|---|---|---|
| `An` | Yes | Yes | Yes | Yes |
| `Anh` | No | Yes | No | Yes |
| `Binh An` | No | No | Yes | Yes |
| `Lan Anh` | No | No | No | Yes |
| `an` | No | No | No | No |

The table depicts the intended semantics; actual results are also affected by string comparison in the store. If `ignoreCase` is enabled, the `an` row is expected to match the probe `An` when the store can enforce that rule.

### 2.1. Exact Matching Does Not Imply Case Sensitivity

The two independent configuration axes are:

1. **Match scope:** full string, prefix, suffix, or substring.
2. **Case:** whether to ignore differences between uppercase and lowercase letters.

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "email",
        ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase()
    );
~~~

This configuration still requires the entire email value to match. It only adds the requirement to ignore case. For instance, under an email comparison policy chosen by the application, `"An@Example.com"` can match `"an@example.com"`; `"other-an@example.com"` does not become a match merely because it contains a similar substring.

Do not infer from this example that every system must treat full email addresses as case-insensitive. The application must define that policy before choosing a matcher.

### 2.2. Do Not Add SQL Wildcards to the Probe

~~~java
probe.setDisplayName("An");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers.contains()
    );
~~~

Pass `"An"` and use `contains()` to express "contains An." Do not rewrite the probe as `"%An%"` out of SQL `LIKE` habit.

A probe is not a SQL query string. How patterns are represented and special characters are escaped depends on the Spring Data module. Similarly, `contains()` does not turn user strings into regular expressions; to use regex, select the corresponding match mode and confirm store support.

## 3. Global Configuration

Use global configuration when most string properties share the same policy:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase();
~~~

If the probe has:

~~~java
probe.setDisplayName("an");
probe.setEmail("example.com");
~~~

then the search intent is:

~~~text
displayName contains "an", ignoring case
AND
email contains "example.com", ignoring case
~~~

This global policy is convenient for a free-text search screen. However, it is usually too broad for identifiers or emails that require full-value comparison.

`withIgnoreCase()` applies the global case-insensitivity policy to string properties included in the example. It does not:

- Convert numeric fields into strings for comparison.
- Strip Vietnamese diacritics.
- Trim leading or trailing whitespace.
- Modify stored data.
- Set comparison rules for all other repository queries.

## 4. Per-Property Customization and Precedence

Per-property configuration overrides global options for the settings it specifies. Options not set specifically continue to inherit from the global configuration or defaults.

~~~java
import static org.springframework.data.domain.ExampleMatcher
    .GenericPropertyMatchers.exact;
import static org.springframework.data.domain.ExampleMatcher
    .GenericPropertyMatchers.startsWith;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase()
    .withMatcher("displayName", startsWith())
    .withMatcher("email", exact())
    .withMatcher("accountCode", exact().caseSensitive());
~~~

The configuration above can be read as a table:

| Property | Effective Match Mode | Case Sensitivity | Configuration Source |
|---|---|---|---|
| `displayName` | Starts with | Ignored | Custom match mode, case inherited from global config |
| `email` | Exact | Ignored | Custom match mode, case inherited from global config |
| `accountCode` | Exact | Case-sensitive required | Both configured specifically |
| Other string properties populated on probe | Contains | Ignored | Global configuration |

An equivalent lambda-based style:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withStringMatcher(ExampleMatcher.StringMatcher.CONTAINING)
    .withIgnoreCase()
    .withMatcher("displayName", property -> property.startsWith())
    .withMatcher("email", property -> property.exact())
    .withMatcher(
        "accountCode",
        property -> property.exact().caseSensitive()
    );
~~~

`caseSensitive()` expresses a choice at the matcher level. Against a data store using a case-insensitive collation, the equality check generated by the store may still be case-insensitive. Verify the store's execution behavior if account codes strictly must distinguish `"ABC"` from `"abc"`.

### 4.1. Ignore Case Only for Specific Properties

If only name and city should ignore case, you can list the paths explicitly:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreCase("displayName", "address.city")
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers.contains()
    )
    .withMatcher(
        "address.city",
        ExampleMatcher.GenericPropertyMatchers.exact()
    );
~~~

`withIgnoreCase("displayName", "address.city")` enables case-insensitive matching specifically for those properties. It is not equivalent to calling `withIgnoreCase()` and automatically excluding all remaining fields.

Path names must be the model's Java property names, such as `displayName`. Do not replace them with SQL column names like `display_name` or UI label names.

### 4.2. Group Rules for a Property in One Call

Group a property's options in a single call for readability:

~~~java
.withMatcher("displayName", property ->
    property.startsWith().ignoreCase())
~~~

When the matcher grows longer, this style helps readers see the full policy for a field without hunting across multiple configuration calls targeting the same path.

## 5. ExampleMatcher Is Immutable

The `with...` methods return a new matcher. They do not mutate the current matcher in place.

An example that fails to reflect the intent:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll();
matcher.withIgnoreCase();

Example<Customer> example = Example.of(probe, matcher);
~~~

The result of `withIgnoreCase()` was discarded; `example` still receives the original matcher.

Correct usage:

~~~java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreCase();
~~~

Or retain the returned value when adding configuration:

~~~java
matcher = matcher.withMatcher(
    "displayName",
    ExampleMatcher.GenericPropertyMatchers.contains()
);
~~~

Immutability allows reusing a base configuration to derive multiple matchers. However, the probe is an ordinary domain object: do not treat `Example.of(probe, matcher)` as deep-copying the probe. Create a separate probe per search and avoid mutating it after creating the `Example`.

## 6. Combined Example in a Customer Search Screen

Suppose a search screen accepts the following filters:

| Input | Policy |
|---|---|
| Name | Starts with, ignoring case |
| Email | Full value, ignoring case per application convention |
| Account code | Full value, case-sensitive required |
| City | Full value, ignoring case |
| Active status | Equal to `Boolean` value, ignored if unselected |

The application normalizes string inputs by trimming leading/trailing whitespace and turning empty strings into `null`. This is a search-screen policy decision, not automatic QBE behavior.

~~~java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class CustomerExamples {

    private CustomerExamples() {
    }

    public static Example<Customer> forSearch(
            String displayName,
            String email,
            String accountCode,
            String city,
            Boolean active) {

        Customer probe = new Customer();
        probe.setDisplayName(trimToNull(displayName));
        probe.setEmail(trimToNull(email));
        probe.setAccountCode(trimToNull(accountCode));
        probe.setActive(active);

        String normalizedCity = trimToNull(city);
        if (normalizedCity != null) {
            Address address = new Address();
            address.setCity(normalizedCity);
            probe.setAddress(address);
        }

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues()
            .withIgnorePaths("id")
            .withMatcher(
                "displayName",
                ExampleMatcher.GenericPropertyMatchers
                    .startsWith().ignoreCase()
            )
            .withMatcher(
                "email",
                ExampleMatcher.GenericPropertyMatchers
                    .exact().ignoreCase()
            )
            .withMatcher(
                "accountCode",
                ExampleMatcher.GenericPropertyMatchers
                    .exact().caseSensitive()
            )
            .withMatcher(
                "address.city",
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

`trim()` here is a simple policy; it does not handle every kind of Unicode whitespace. For multilingual input data, define the normalization scope explicitly rather than assuming every whitespace character has been stripped.

The method can be invoked as follows:

~~~java
Example<Customer> example = CustomerExamples.forSearch(
    " an ",
    "AN@EXAMPLE.COM",
    "KH-001",
    "da nang",
    Boolean.TRUE
);
~~~

The condition intent is:

~~~text
displayName starts with "an", ignoring case
AND email equals "AN@EXAMPLE.COM", ignoring case
AND accountCode equals "KH-001", case-sensitive
AND address.city equals "da nang", ignoring case
AND active = true
~~~

Having name use `startsWith` and email use `exact` does not change how properties are combined. `matchingAll()` requires all conditions included in the example to hold together.

If replaced with `matchingAny()`, conditions are combined with OR semantics. In that case, a record matching only the city could be selected even if it matches neither email nor account code. Do not use `matchingAny()` when the actual requirement is combining multiple mandatory filters.

### 6.1. Calling a Repository That Supports QBE

The example below selects Spring Data JPA as a concrete adapter:

~~~java
import org.springframework.data.jpa.repository.JpaRepository;

public interface CustomerRepository
        extends JpaRepository<Customer, Long> {
}
~~~

`Customer` must be a valid JPA entity; `Address` must be mapped appropriately so that the `address.city` path can be queried.

~~~java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

Page<Customer> page = repository.findAll(
    example,
    PageRequest.of(
        0,
        20,
        Sort.by("displayName").ascending()
            .and(Sort.by("id").ascending())
    )
);
~~~

The matcher determines which records match. `PageRequest` determines the page and page size; `Sort` determines ordering. Ignoring case while filtering does not automatically produce case-insensitive sorting.

The QBE API belongs to the shared Spring Data layer, but repository declarations, mappings, and support for each matcher option must be verified against the specific module. Do not mechanically swap base repository names across stores.

## 7. Nested Properties Need Both Configuration and Probe Data

The `address.city` path only describes how to match. It does not create a city value to query on its own.

~~~java
Customer probe = new Customer();

Address address = new Address();
address.setCity("Ha Noi");
probe.setAddress(address);

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "address.city",
        ExampleMatcher.GenericPropertyMatchers.exact().ignoreCase()
    );
~~~

If `address` is `null` and the policy ignores `null`, merely declaring a matcher for `address.city` does not create a condition "city equals Ha Noi."

Distinguish three layers:

1. The model has a valid property and path.
2. The probe carries the target value on that path.
3. The store can translate comparing that path into a query.

A single nested property is not synonymous with a collection. Do not assume a matcher for `orders.productName` can query an order collection via QBE. Requirements involving collections or complex condition groups need a query mechanism explicitly supported by the store.

## 8. null, Empty Strings, and Default Values

### 8.1. null Usually Means Do Not Participate in Conditions

With `withIgnoreNullValues()`, a probe with `email = null` will not filter by email.

~~~java
Customer probe = new Customer();
probe.setDisplayName("An");
// email remains null
~~~

A per-property matcher for email will not force the field into the query if its value has already been excluded by the null policy.

If you need to search for stored `null` values, choose the appropriate policy and verify how the store supports that query. Do not turn on `withIncludeNullValues()` carelessly for an entire multi-field object, because other null properties will also become conditions.

### 8.2. Empty String Is Not null

A probe with `displayName = ""` still holds a string value.

- With `exact()`, the intent is to find an empty name.
- With `startsWith()` or `contains()`, an empty sample can make the condition match very broadly across string values.
- With `"   "`, the matcher does not strip whitespace automatically.

Therefore, explicitly decide whether a blank search input means "do not filter" or "search for an empty string." The `trimToNull` helper in the example implements the first choice.

### 8.3. Primitives Easily Produce Unintended Conditions

If you use:

~~~java
private boolean active;
~~~

then a new instance defaults to `active = false`; this field cannot represent "filter not selected" with `null`. QBE can include that value in the example even when the user only entered a name.

For a screen with three states ("all", "active", "inactive"), `Boolean` is more convenient:

| Probe Value | Meaning with Null-Ignoring Policy |
|---|---|
| `null` | Do not filter by status |
| `true` | Active status only |
| `false` | Inactive status only |

If the model uses primitive types or has fields initialized by default, inspect and exclude paths outside the search criteria using `withIgnorePaths(...)`.

The same issue arises if a constructor sets `active = true`, auto-generates a code, or instantiates a nested object with default values. "Not calling a setter" does not guarantee the property is absent on the probe.

## 9. Value Normalization and withTransformer

Beyond configuring how comparison works, `ExampleMatcher` lets you transform probe values per property via `withTransformer`.

~~~java
import java.util.Optional;

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withMatcher(
        "displayName",
        ExampleMatcher.GenericPropertyMatchers.contains().ignoreCase()
    )
    .withTransformer("displayName", optionalValue -> {
        if (!optionalValue.isPresent()) {
            return Optional.empty();
        }

        Object rawValue = optionalValue.get();
        if (!(rawValue instanceof String)) {
            return optionalValue;
        }

        String trimmed = ((String) rawValue).trim();
        if (trimmed.isEmpty()) {
            return Optional.empty();
        }

        return Optional.of((Object) trimmed);
    });
~~~

The transformer receives the value as `Optional<Object>` and returns the value to use for that property. In the example, a whitespace-only string becomes empty; under this matcher's null-ignoring policy, it no longer contributes a condition.

Distinguish the roles:

| Mechanism | Question Answered |
|---|---|
| Input normalization or transformer | Which sample value will be used? |
| `contains()`, `startsWith()`, `exact()` | What relationship must the stored value have to the sample value? |
| `ignoreCase()` | Should case differences be ignored during comparison? |

A transformer applies to the probe value; it does not normalize all stored data. Lowercasing the probe alone does not guarantee finding uppercase stored data if the query still performs case-sensitive comparison.

Choose where to normalize according to application design. If input has already been fully normalized before creating the probe, there is no need to repeat the same work in a transformer.

## 10. Letter Case, Vietnamese Diacritics, and Collation

The following three requirements are distinct:

| Requirement | Example |
|---|---|
| Case-insensitive | `An` matches `an` |
| Accent/diacritic-insensitive | `Đà Nẵng` matches `Da Nang` |
| Unicode normalization | Strings with identical visual appearance but different encodings are handled consistently |

`ignoreCase` only expresses the first requirement. It does not guarantee the remaining two.

Consequently, in the search example, `city = "da nang"` does not automatically match stored `"Đà Nẵng"`. If the product needs accent-insensitive search, design a store-appropriate solution such as a normalized search field, a deliberately chosen collation, or a dedicated search engine.

Collation can affect case comparison, diacritics, and string ordering. Natural languages also have casing rules that cannot be evaluated completely using just a few ASCII examples.

Do not rely on in-memory runs or a single test database to claim every store will return the exact same results.

## 11. Data Store-Dependent Support

Spring Data Commons defines the abstraction. It does not guarantee every Spring Data module supports every option in `StringMatcher`.

A few points to keep in mind when applying this:

- Spring Data JPA supports common matching styles such as exact, starts-with, ends-with, and contains; JPA QBE does not support `REGEX`.
- Spring Data MongoDB can express several string matching styles via regex queries, including case-insensitive options. That translation does not turn a probe using `contains()` into an arbitrary user-written regex.
- Other stores have their own capability sets and mappings; the existence of an enum value in Commons does not prove a given store implements it.

When configuring an unsupported match mode, do not assume the framework will silently fall back to a similar style. Choose a different query API or a configuration supported by the store.

Nor is regex synonymous with full-text search. If requirements include multi-word matching, relevance ranking, typo correction, or language analyzers, evaluate dedicated search capabilities rather than cramming everything into QBE.

## 12. Performance and Scope of Use

The easiest options to write are not always the best suited for large datasets.

| Option | Point to Evaluate |
|---|---|
| `exact()` | Usually more favorable for identifier lookups; still depends on indexes and comparison semantics |
| `startsWith()` | Can leverage suitable index structures; depends on store, collation, and translation |
| `contains()`, `endsWith()` | Risk scanning large amounts of data because patterns lack a fixed prefix |
| `ignoreCase()` | May introduce transformations or comparisons that change index usability |
| `regex()` | Cost depends on pattern, anchoring, and store capabilities |

You cannot conclude that having an index automatically makes a `contains().ignoreCase()` query fast. Inspect the actual generated query and execution plan on the data store during implementation.

For search screens, you can enforce a minimum length for name queries, cap page size, and prefer `startsWith()` if it satisfies the need. If all normalized inputs are blank, an example with no conditions can select the entire dataset. The application must explicitly decide whether to allow that operation or require at least one filter.

QBE is also not the right tool for every expression. A requirement like:

~~~text
(active = true)
AND (displayName starts with q OR email equals q)
~~~

has combined AND/OR groups that a single `matchingAll()` or `matchingAny()` across the whole example cannot express adequately. In that case, use a mechanism suited to the module, such as Specification or an explicit query in a JPA application.

## 13. Common Pitfalls

| Symptom | Cause to Check | How to Fix |
|---|---|---|
| Name "An" does not find "Binh An" | Using `exact()` or `startsWith()` | Choose `contains()` if business logic expects it |
| Searching exact email returns many other addresses | Set global `CONTAINING` without overriding email | Use `exact()` for email |
| Case-insensitive setting has no effect | Discarded return value of `withIgnoreCase()` | Reassign the new matcher or chain calls |
| Account code case sensitivity behaves wrongly | Store/collation rules do not meet requirement | Check mapping, comparison rules, and index design |
| Cannot find accented names with unaccented input | Confused `ignoreCase` with diacritic stripping | Design a dedicated accent-insensitive search policy |
| Searching by name only returns inactive customers | Probe has unintended `boolean active = false` | Use `Boolean` or ignore the path |
| Matcher for city does not filter results | Probe lacks `address.city` | Instantiate child object and set search value |
| Entering whitespace produces unexpected results | Blank string is still treated as a value | Normalize per input convention |
| Path configuration behaves wrongly | Used column name instead of Java property name | Use the model's property path |
| Regex does not run on JPA | Store does not support that match mode | Choose another suitable query mechanism |

## 14. Practice and Self-Check

Create the illustrative dataset below in the store you are studying. The table only shows properties used in the exercises:

| id | displayName | email | accountCode | address.city | active |
|---|---|---|---|---|---|
| 1 | `An` | `an@example.com` | `KH-001` | `Da Nang` | `true` |
| 2 | `Anh` | `anh@example.com` | `KH-002` | `Ha Noi` | `true` |
| 3 | `Binh An` | `binh.an@example.com` | `KH-003` | `Da Nang` | `false` |
| 4 | `an` | `an@other.com` | `kh-001` | `DA NANG` | `true` |
| 5 | `Đà Nẵng Travel` | `travel@example.com` | `KH-005` | `Đà Nẵng` | `true` |

Execute each query with a fresh probe to avoid carrying over values from previous steps:

1. Set only `displayName = "an"`, using `startsWith().ignoreCase()`. With standard case-insensitive behavior, rows 1, 2, and 4 are expected to match.
2. Keep the value `"an"` but switch to `contains().ignoreCase()`. Row 3 is added because the name contains "An" at the end.
3. Set only `email = "AN@EXAMPLE.COM"`, using `exact().ignoreCase()`. Expect only row 1.
4. Combine prefix name `"an"` with step 3's email using `matchingAll()`. Still expect only row 1.
5. Switch the same probe from step 4 to `matchingAny()`. Expect rows 1, 2, and 4; explain why email is no longer a mandatory filter.
6. Set only `accountCode = "KH-001"`, using `exact().caseSensitive()`. Verify whether the store distinguishes row 1 from row 4. If not, determine the actual comparison rules instead of concluding the matcher guarantees it on its own.
7. Set only `address.city = "da nang"`, using `exact().ignoreCase()`. Rows 1 and 4 are expected to match when ignoring case; whether row 5 matches depends on the store's diacritic handling, not `ignoreCase`.
8. Pass `displayName = "   "` through `CustomerExamples.forSearch` and leave remaining inputs `null`. Recognize this as a probe with no effective filter; decide the allow-or-reject policy at the application layer.

When testing against a real store, inspect both the results and the generated query. The core questions are: which values entered the probe, which properties participate in conditions, which per-property rules override global rules, and what comparison the store actually executes.

With QBE, clean configuration usually starts with a minimal probe and matching policies aligned with business needs: names may search by prefix or substring, emails may require full-value equality, and account codes may require case sensitivity. Keeping those decisions separate lets you reuse Spring Data Commons abstractions while applying each data store's capabilities accurately.
