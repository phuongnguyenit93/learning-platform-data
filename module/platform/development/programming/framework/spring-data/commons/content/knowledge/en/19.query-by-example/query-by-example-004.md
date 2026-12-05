# Impact of Primitive Types on Example Conditions

In Spring Data Commons, Query by Example (QBE) creates search conditions from a sample object called a **probe** and matching rules in `ExampleMatcher`. A detail that easily causes wrong results is that Java primitive properties always have a value: `boolean` can be `false`, while `int` can be `0`, even when the developer never called a setter.

As a result, a probe that appears to specify only a country can simultaneously require customers to be inactive and have priority zero. This lesson explains that mechanism and how to build example conditions that match the search intent.

## 1. Objectives and Scope

After this lesson, you will be able to:

- Explain why primitive types introduce unintended conditions in QBE.
- Distinguish Java default values, business values, and the state of not providing a filter.
- Choose between wrapper types such as `Boolean` and `Integer` and ignoring property paths.
- Build an `Example` from a search DTO while still filtering accurately for `false` and `0`.
- Recognize mapping and Spring Data module limits when applying the examples.

`Example`, `ExampleMatcher`, and `QueryByExampleExecutor` are shared abstractions in Spring Data. Whether QBE can execute, which property types are supported, and how conditions are translated to the data store depend on the specific module. The condition expressions in this article describe logical meaning and do not claim every data store generates identical SQL.

## 2. QBE Observes Current Values, Not Setter Call History

An `Example<T>` combines two components:

```java
Example<T> example = Example.of(probe, matcher);
```

- **Probe** supplies the values to match.
- **Matcher** specifies how properties enter conditions, which paths to ignore, how `null` is handled, and how conditions are combined.

By default, QBE ignores properties with `null` values. However, primitive types cannot hold `null`, so mapped primitive properties supported by QBE still participate in matching unless explicitly excluded.

QBE cannot distinguish the following two snippets by the value of `active`:

```java
Customer first = new Customer();

Customer second = new Customer();
second.setActive(false);
```

If `active` is a `boolean` without a custom initializer, both objects have `active == false`. The probe carries no record that no setter was called on the first object while the second was explicitly set to `false`.

The key takeaway is that **not assigning a value in source code does not mean omitting it from QBE conditions**.

## 3. Default Values of Java Properties

The following table applies to **object fields** when no initializer, constructor, or other initialization mechanism changes the value:

| Property Type | Default Value | Meaning When Included in QBE |
| --- | --- | --- |
| `boolean` | `false` | Search for property equal to `false` |
| `byte`, `short`, `int` | `0` | Search for property equal to zero |
| `long` | `0L` | Search for property equal to zero |
| `float`, `double` | `0.0` | Use numeric zero as the sample value, if the type is supported |
| `char` | `'\u0000'` | Use the default character as the sample value, if the type is supported |
| `Boolean`, `Integer`, `Long`, and other wrappers | `null` | Ignored under the default null-ignoring policy |
| `String` and other reference types | `null` | Ignored under the default null-ignoring policy |

Field default-value rules do not apply to uninitialized local variables. Java requires local variables to be assigned before being read.

In addition, `0`, `false`, and the default null character are not special QBE directives. They are real values. Likewise, the empty string `""` does not become `null` on its own and is not guaranteed to be ignored.

### 3.1. Actual Values Can Differ from Java Defaults

Consider this declaration:

```java
private boolean active = true;
private int priority = 1;
```

A freshly instantiated probe can carry `active == true` and `priority == 1`. Those values can also enter the conditions. QBE reads the current state of the probe regardless of whether that state came from an initializer, constructor, builder, or setter.

Therefore, replacing `0` with another business default does not solve the optional-filter problem.

## 4. Example: Intending to Filter Only by Country, Unintentionally Adding Two Conditions

Suppose the application has a `Customer` data type with the following properties. To focus on Spring Data Commons, mapping annotations are omitted; a real application must declare mapping appropriate to the storage module in use.

```java
public class Customer {

    private Long id;
    private String country;
    private boolean active;
    private int priority;

    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    public String getCountry() {
        return country;
    }

    public void setCountry(String country) {
        this.country = country;
    }

    public boolean isActive() {
        return active;
    }

    public void setActive(boolean active) {
        this.active = active;
    }

    public int getPriority() {
        return priority;
    }

    public void setPriority(int priority) {
        this.priority = priority;
    }
}
```

Creating the search probe:

```java
import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

Customer probe = new Customer();
probe.setCountry("VN");

ExampleMatcher matcher = ExampleMatcher.matchingAll();
Example<Customer> example = Example.of(probe, matcher);
```

Assuming these properties are mapped normally and supported by the module, the probe has the state:

| Property | Current Value | Participates in Condition? |
| --- | --- | --- |
| `id` | `null` | No, because `null` is ignored by default |
| `country` | `"VN"` | Yes |
| `active` | `false` | Yes |
| `priority` | `0` | Yes |

The original intent was to filter only by country. Yet the actual logical condition is equivalent to:

```text
country matches "VN"
AND active = false
AND priority = 0
```

How `String` is matched also depends on the matcher and module. The important point in this example is the emergence of two unintended numeric and boolean conditions.

If the repository supports `QueryByExampleExecutor<Customer>`, the example can be executed via:

```java
Iterable<Customer> result = customerRepository.findAll(example);
```

Here, `customerRepository` is a repository configured by the application with a module that supports QBE. Not every repository or every data store has this capability by default.

## 5. Why Ignoring Null Does Not Eliminate false and 0

This is a common attempted fix that does not address the root cause:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues();
```

`withIgnoreNullValues()` only affects properties with a `null` value. In the probe above:

```text
active   = false  → not null
priority = 0      → not null
```

Therefore, both can still generate conditions.

Nor does `withIncludeNullValues()` turn primitive types into optional filters. It requests including `null` properties in matching per module capabilities, which may add conditions for `id`, `country`, or other reference properties.

A related consequence: with a null-ignoring matcher, using a wrapper type and leaving it `null` expresses **do not apply that filter**. It does not express **find records whose property is null**. Those two needs must be designed separately; do not enable including all null values if you only want to match null on a single property.

## 6. Approach 1: Explicitly Ignore Properties Not Used for Searching

If the current operation only searches by country, exclude the primitive fields from the example:

```java
Customer probe = new Customer();
probe.setCountry("VN");

ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnoreNullValues()
    .withIgnorePaths("active", "priority");

Example<Customer> example = Example.of(probe, matcher);
```

Remaining condition meaning:

```text
country matches "VN"
```

`withIgnorePaths(...)` takes **property paths on the domain object**, not column names in the database. If the Java field is `active` while the storage column is `is_active`, the path to use is still `active`.

This approach fits when:

- The domain keeps primitive types to enforce business invariants.
- A search screen only supports a fixed set of properties.
- Some values on the probe are initialized by the constructor but are not search criteria.

Be careful when reusing matchers: if a matcher always ignores `active`, calling `probe.setActive(true)` will not bring `active` back into the condition. The value on the probe is still excluded by the path-ignoring rule.

`ExampleMatcher` is immutable. Configuration methods return a new matcher, so you must retain the return value:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll();
matcher = matcher.withIgnorePaths("active", "priority");
```

If you only call `matcher.withIgnorePaths(...)` and discard the result, the old `matcher` variable does not receive the new configuration.

## 7. Approach 2: Use Wrapper Types When the Model Truly Allows Absent Values

If a property on the object used as a probe can represent an unset state, wrapper types support the three required states:

| Wrapper Property | Value | Meaning with Null-Ignoring Matcher |
| --- | --- | --- |
| `Boolean active` | `null` | Do not filter by active status |
| `Boolean active` | `false` | Filter inactive customers |
| `Boolean active` | `true` | Filter active customers |
| `Integer priority` | `null` | Do not filter by priority |
| `Integer priority` | `0` | Filter priority equal to zero |
| `Integer priority` | Another number | Filter by that exact value |

For example, if the domain is designed with wrapper types and assigns no default values:

```java
public class CustomerProfile {
    private String country;
    private Boolean active;
    private Integer priority;

    // Getters and setters corresponding to the three properties.
}
```

A new probe with only `country` set leaves the remaining two properties `null`, so they are ignored by default.

However, changing a domain field from `boolean` to `Boolean` merely for search convenience can affect invariants, null handling, mapping, and write paths. Use wrapper types in the domain only when that fits the model. A separate search DTO is usually better when the entity still requires non-null values.

You cannot simply create an arbitrary DTO and pass that DTO directly to the entity repository: the probe type must be compatible with the domain type supported by the QBE repository. The DTO should be converted into a domain probe alongside building the corresponding matcher.

## 8. Approach 3: Optional DTO, Primitive Domain, Matcher Built from Input

This approach cleanly separates search data from persisted data:

- The DTO uses `Boolean` and `Integer` to preserve whether the user supplied each filter.
- The domain continues to use `boolean` and `int`.
- When the DTO has a value, set that value on the probe.
- When the DTO has no value, add the corresponding path to the ignore list.

### 8.1. Declaring the Filter

The example below uses Java 17+ `record` syntax; you can substitute a standard DTO class if the project targets another Java version.

```java
public record CustomerFilter(
    String country,
    Boolean active,
    Integer priority
) {}
```

Input convention in the example:

```text
country = null   → do not filter by country
active = null    → do not filter by active status
priority = null  → do not filter by priority level
```

If the application wants to treat blank strings as omitted values, normalize them explicitly at the input boundary or in the converter. QBE does not enforce that rule automatically.

### 8.2. Creating an Example from the Filter

The snippet below uses the `Customer` class from earlier:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.domain.Example;
import org.springframework.data.domain.ExampleMatcher;

public final class CustomerExamples {

    private CustomerExamples() {}

    public static Example<Customer> from(CustomerFilter filter) {
        Customer probe = new Customer();
        probe.setCountry(filter.country());

        List<String> ignoredPaths = new ArrayList<>();

        if (filter.active() != null) {
            probe.setActive(filter.active());
        } else {
            ignoredPaths.add("active");
        }

        if (filter.priority() != null) {
            probe.setPriority(filter.priority());
        } else {
            ignoredPaths.add("priority");
        }

        ExampleMatcher matcher = ExampleMatcher.matchingAll()
            .withIgnoreNullValues();

        if (!ignoredPaths.isEmpty()) {
            matcher = matcher.withIgnorePaths(
                ignoredPaths.toArray(new String[0])
            );
        }

        return Example.of(probe, matcher);
    }
}
```

The method assumes `filter` is non-null. Validating the DTO, such as constraining the allowed range of `priority`, belongs to the application's input validation step.

Usage:

```java
// Filter only by country; active and priority are ignored.
Example<Customer> byCountry = CustomerExamples.from(
    new CustomerFilter("VN", null, null)
);

// Filter inactive customers; priority is ignored.
Example<Customer> inactive = CustomerExamples.from(
    new CustomerFilter("VN", false, null)
);

// Filter exact priority 0; active is ignored.
Example<Customer> zeroPriority = CustomerExamples.from(
    new CustomerFilter("VN", null, 0)
);
```

Here, the `!= null` check is the deciding point. Do not use `true` or positive numbers to detect whether the user supplied a filter.

### 8.3. Two Wrong Ways to Check Input

```java
if (Boolean.TRUE.equals(filter.active())) {
    probe.setActive(true);
}
```

The condition above only accepts `true`, so it cannot implement a filter that also supports selecting `false`. If the rest of the code ignores `active` when the branch does not execute, the request to search for `false` is lost.

Similarly:

```java
if (filter.priority() != null && filter.priority() > 0) {
    probe.setPriority(filter.priority());
}
```

This snippet drops `0`, even though `0` can be a valid priority level. If the business domain allows negative numbers, it drops those values as well. Checking whether data was supplied and checking whether the value is valid are two separate concerns.

## 9. Checking Against a Small Dataset

Suppose the data store contains the following records, with country matched by exact country code:

| Customer | country | active | priority |
| --- | --- | --- | --- |
| C01 | VN | `true` | `0` |
| C02 | VN | `false` | `0` |
| C03 | VN | `false` | `2` |
| C04 | TH | `false` | `0` |
| C05 | VN | `true` | `2` |

Expected logical results:

| Way of Creating Probe | Effective Conditions | Results |
| --- | --- | --- |
| `new Customer()`, set only `country = "VN"`, no ignored fields | Country VN, inactive, priority 0 | C02 |
| Set country VN and ignore `active`, `priority` | Country VN | C01, C02, C03, C05 |
| `CustomerFilter("VN", false, null)` via converter | Country VN, inactive | C02, C03 |
| `CustomerFilter("VN", null, 0)` via converter | Country VN, priority 0 | C01, C02 |
| `CustomerFilter("VN", true, 0)` via converter | Country VN, active, priority 0 | C01 |

This table shows that ignoring a field and filtering a field by its default value produce two different result sets.

When the DTO has every property set to `null`, the converter above produces a probe with no business conditions on the listed properties. If the module accepts an empty example, it may return the entire dataset visible to the query. The application must explicitly decide whether unfiltered search is allowed and apply suitable pagination. Access-control constraints must be enforced independently rather than relying on whether the user supplied a QBE filter.

## 10. Do Not Switch to matchingAny to Fix Extra Conditions

`matchingAll()` combines selected conditions with AND semantics. `matchingAny()` combines them with OR semantics; it does not remove unintended conditions.

If the probe has:

```text
country = "VN"
active = false
priority = 0
```

then `matchingAny()` can produce the meaning:

```text
country matches "VN"
OR active = false
OR priority = 0
```

In the dataset from the previous section, C04 in country TH also satisfies the condition. Changing the combination mode widens the results rather than restoring the intent to filter only by country.

To remove a condition, ignore the right property or design an appropriate absent-value representation.

## 11. Additional Cases to Watch on the Probe

### 11.1. Primitive ID

If the domain declares `long id`, a new probe can hold `id == 0`. When the ID property is included in QBE by the module, this value can introduce an extra condition requiring ID equal to zero.

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("id", "active", "priority");
```

Ignore only properties that do not belong to the current search operation. If the user is actually searching by ID, the ID condition must be retained and properly validated.

Just because an ID is auto-generated on save does not mean QBE will automatically ignore ID on the probe. ID generation on write and condition generation for search are two separate mechanisms. Check the mapping together with the QBE capabilities of the module in use.

### 11.2. Nested Objects

A nested property may not participate while its enclosing object is `null`. However, if code pre-initializes that object, primitive fields inside it also carry default values.

For instance, if `address` is initialized and has `int buildingNumber`, the probe can hold `address.buildingNumber == 0`. With nested paths supported by the module, consider ignoring:

```java
ExampleMatcher matcher = ExampleMatcher.matchingAll()
    .withIgnorePaths("address.buildingNumber");
```

This example does not guarantee every module supports every kind of association or nested structure. First determine which properties are actually mapped and usable in QBE for that data store.

### 11.3. Conversion or Binding Losing Input Information

If the request-receiving DTO already uses `boolean active`, omitting `active` may turn into `false` right when the DTO is constructed. At that point, forwarding to the probe cannot recover the lost distinction.

For optional filters, preserve the ability to represent absence from the start using wrapper types or an explicit presence-tracking mechanism. If you need to distinguish omitted, explicitly null, and value provided, a single wrapper field is not enough; the input contract must represent those states separately.

### 11.4. Reusing an Entity Read from the Data Store

An entity loaded from the store typically holds more values than the criteria a user chose. Using that entity directly as a probe can pull ID, status, and other properties into matching.

Create a new probe from the filter and configure the matcher accordingly. If you ever reuse an object, understand every property that will participate in conditions.

## 12. Choosing an Implementation Approach

| Scenario | Suitable Approach |
| --- | --- |
| Operation searches only on a few fixed properties | Use `withIgnorePaths` for properties outside the condition |
| Domain genuinely accepts an unset state | Consider wrapper types and a null-ignoring matcher |
| Domain needs primitives, screen has optional filters | Wrapper DTO, convert to probe and build ignore list |
| Need to search specifically for `false` or `0` | Keep the value and keep the property in the matcher |
| Need numeric ranges, greater-than comparisons, or complex AND/OR groups | Choose a query mechanism suited to the module; QBE is not a general-purpose tool for all conditions |

QBE typically fits equality criteria and string matching per module capabilities. Do not use a primitive value on the probe to implicitly express a condition like `priority >= 0`; having `0` on the probe does not automatically create a greater-than-or-equal operator.

## 13. Self-Check Exercises

Using the `Customer` model in this lesson, determine the effective conditions before predicting query results:

1. The probe only sets `country = "VN"`, default matcher: which properties still generate conditions?
2. The matcher calls `withIgnoreNullValues()`: is `active = false` excluded?
3. The DTO receives `active = false`, `priority = null`: which paths must the converter keep and ignore?
4. The domain changes to `Boolean active`, but the constructor assigns `true`: does a new probe ignore `active` by default?
5. The user sends `priority = 0`: why can you not use `priority > 0` to check whether the filter was supplied?

Answer hints:

1. `country`, `active`, and `priority` participate; `id` is null and ignored.
2. No. `false` is not null.
3. Keep `active` to filter `false`; ignore `priority`. `country` participates if it has a value.
4. No. Its current value is `true`, no longer null.
5. Because `0` is a supplied and potentially valid value; checking only positive numbers drops that criterion.

The guiding principle is keeping two pieces of information separate: **whether the user selected a criterion** and **what value they want to search for**. Primitive types can only hold the second piece; with QBE, the matcher or filter model must supply the other.
