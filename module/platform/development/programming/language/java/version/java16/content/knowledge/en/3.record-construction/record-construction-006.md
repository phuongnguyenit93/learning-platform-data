# Normalizing Parameters Directly Inside a Compact Constructor

> **Chapter:** Record Construction  
> **Module:** `JAVA_VERSION_JAVA16` — explore Java 16 improvements that remain useful in modern Java, especially `record`. This lesson focuses on how to normalize the implicit parameters of a compact constructor before the compiler assigns them to component fields.

## Learning Objectives

After this lesson, you will be able to:

- Explain why parameters can be reassigned inside a compact canonical constructor.
- Distinguish **normalization** from **validation**.
- Normalize strings, identifiers, numeric values, and collections according to a data contract.
- Choose the right order of null checks, normalization, and validation.
- Use `Locale.ROOT` and Unicode normalization in the right context.
- Understand why normalization should produce consistent, predictable results without unintended information loss.
- Write tests for both input values and the values actually stored in the record.

## 1. What Is Parameter Normalization in a Compact Constructor?

A record describes data through components in its header. For example:

```java
public record UserName(String value) {}
```

When no constructor is declared, Java generates the canonical constructor. If you need to normalize data before storing it, you can write a compact canonical constructor:

```java
public record UserName(String value) {
    public UserName {
        value = value.strip();
    }
}
```

In a compact constructor, the parameter list is not written explicitly. The compiler derives parameter `value` from the `String value` component in the record header.

This parameter can be reassigned. When the constructor body completes normally, the compiler automatically assigns **the final value of the parameter** to the component field `this.value`. Therefore, the statement:

```java
value = value.strip();
```

adjusts the value that will be stored in the record. You do not write `this.value = ...` in a compact constructor.

Usage example:

```java
UserName userName = new UserName("  Linh  ");

System.out.println(userName.value()); // Linh
```

The record stores the string with leading and trailing whitespace removed, rather than storing the raw input string.

## 2. Distinguishing Normalization and Validation

These two operations often sit side by side in a constructor, yet they serve different purposes:

- **Normalization:** transforms data into a consistent representation accepted by the system, such as trimming surrounding whitespace or uppercasing technical codes.
- **Validation:** decides whether the data satisfies business rules, such as a name not being empty or a quantity being greater than 0.

Example:

```java
import java.util.Objects;

public record ProductCode(String value) {
    public ProductCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(java.util.Locale.ROOT);

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

In the example:

1. `Objects.requireNonNull` rejects `null`.
2. `strip()` removes leading and trailing whitespace.
3. `toUpperCase(Locale.ROOT)` normalizes case using a locale-neutral rule.
4. The `isEmpty()` check validates the string after normalization.

Not every piece of data should be normalized automatically. If whitespace, letter case, or Unicode characters carry meaningful distinctions in the domain, reject invalid input instead of silently altering it. Normalization is part of the data type's contract and should be chosen deliberately.

## 3. Processing Order: Null, Normalization, Validation

For reference components, handle null before invoking methods on the value. A common order:

1. Check for null on required components.
2. Normalize according to defined rules.
3. Validate the post-normalization value.
4. Reassign the implicit parameter with the final value.

Example:

```java
import java.util.Objects;

public record DisplayName(String value) {
    public DisplayName {
        Objects.requireNonNull(value, "value");

        value = value.strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

Do not call `strip()` first and check for null afterward:

```java
// WRONG ORDER
public record DisplayName(String value) {
    public DisplayName {
        value = value.strip(); // Throws NullPointerException if value is null.

        if (value == null) {
            throw new IllegalArgumentException("value is required");
        }
    }
}
```

The trailing null check can never run if `strip()` already threw an exception. Using `Objects.requireNonNull(value, "value")` identifies required components right at the start of the constructor.

If null is permitted by the domain, express that explicitly. Not every reference component must be non-null; sometimes `null` has a distinct meaning, and the constructor should preserve or convert it per the published contract.

## 4. Trimming Leading and Trailing Whitespace with strip()

`String.strip()` removes characters recognized by `Character.isWhitespace` from the beginning and end of a string. This method has existed since Java 11, so it works normally in Java 16 and modern Java versions.

```java
public record AccountName(String value) {
    public AccountName {
        value = value.strip();

        if (value.isEmpty()) {
            throw new IllegalArgumentException("account name is required");
        }
    }
}
```

Example:

```java
AccountName a = new AccountName("  alice  ");
AccountName b = new AccountName("alice");

System.out.println(a.value());       // alice
System.out.println(a.equals(b));     // true
```

After normalization, both instances have the same component value, so the record-provided value equality considers them equal.

### strip(), stripLeading(), stripTrailing(), and trim()

You can choose an operation according to policy:

| Method | Behavior |
| --- | --- |
| `strip()` | Removes whitespace from both start and end. |
| `stripLeading()` | Removes only from the start of the string. |
| `stripTrailing()` | Removes only from the end of the string. |
| `trim()` | Uses the legacy rule based on characters with code point less than or equal to U+0020. |

For modern Java applications, `strip()` is usually a better fit when the requirement is removing whitespace per `Character.isWhitespace`. However, `strip()` does not remove every Unicode character that looks like whitespace; for instance, certain special space characters are not recognized by `Character.isWhitespace`. If data comes from multiple sources or has specific Unicode rules, clearly define the character set to handle and test those cases.

Do not apply `strip()` mechanically to every string. For example, whitespace may be a valid part of free-form content or digitally signed data; altering it could change the meaning or invalidate a signature.

## 5. Case Normalization with Locale.ROOT

For technical codes independent of user language, you can normalize uppercase or lowercase using `Locale.ROOT`:

```java
import java.util.Locale;
import java.util.Objects;

public record CountryCode(String value) {
    public CountryCode {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{2}")) {
            throw new IllegalArgumentException("expected two ASCII letters");
        }
    }
}
```

`Locale.ROOT` prevents case conversion results from depending on the host machine's default locale. This suits protocol codes, technical codes, or keys defined independently of human language.

Similarly, lowercase normalization:

```java
import java.util.Locale;
import java.util.Objects;

public record FeatureKey(String value) {
    public FeatureKey {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toLowerCase(Locale.ROOT);

        if (!value.matches("[a-z][a-z0-9-]*")) {
            throw new IllegalArgumentException("invalid feature key");
        }
    }
}
```

Notes:

- `Locale.ROOT` is a neutral locale for Java case-conversion rules; it is not a full Unicode case-folding algorithm for all search systems.
- Do not automatically lowercase emails, personal names, place names, or natural-language content unless the business contract allows it.
- If an identifier allows only ASCII, validate the character set after normalization rather than assuming all Unicode letters map to A-Z.
- Comparison and normalization rules must remain consistent everywhere keys are created, stored, and queried.

## 6. Unicode Normalization When Consistent Representation Is Needed

In Unicode, a user-perceived character can be represented by multiple different code point sequences. For instance, an accented letter can be encoded as a precomposed code point or a base letter followed by combining marks.

If the domain needs to treat canonically equivalent Unicode representations as the same value, you can use `java.text.Normalizer`:

```java
import java.text.Normalizer;
import java.util.Objects;

public record SearchLabel(String value) {
    public SearchLabel {
        value = Normalizer.normalize(
                Objects.requireNonNull(value, "value").strip(),
                Normalizer.Form.NFC
        );

        if (value.isEmpty()) {
            throw new IllegalArgumentException("value must not be blank");
        }
    }
}
```

`Normalizer.Form.NFC` normalizes using Canonical Composition. Common forms:

| Form | General purpose |
| --- | --- |
| `NFC` | Canonical decomposition followed by composition into precomposed forms where possible. |
| `NFD` | Canonical decomposition. |
| `NFKC` | Compatibility decomposition followed by composition. |
| `NFKD` | Compatibility decomposition. |

NFC is usually suitable when you want to normalize canonical equivalence while preserving compatibility distinctions. NFKC/NFKD can erase certain formatting or symbol distinctions; use them only when the data contract allows it.

Not every system needs Unicode normalization. Choose a form according to business rules, protocol specifications, or storage requirements. If the value is used as a security key, login identifier, or signed data, also consider anti-spoofing rules, confusables, and allowed character restrictions; NFC alone does not address all those concerns.

## 7. Normalizing Numbers and Decimal Values

Numeric normalization usually brings equivalent representations into one consistent form. With `BigDecimal`, `1.0` and `1.00` have the same numeric value but different scales; `equals()` treats them as unequal, whereas `compareTo()` treats them as equal.

If scale carries no meaning in the component, you can normalize with `stripTrailingZeros()`:

```java
import java.math.BigDecimal;
import java.util.Objects;

public record UnitPrice(BigDecimal amount) {
    public UnitPrice {
        amount = Objects.requireNonNull(amount, "amount")
                .stripTrailingZeros();

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }
    }
}
```

Example:

```java
UnitPrice a = new UnitPrice(new BigDecimal("1.00"));
UnitPrice b = new UnitPrice(new BigDecimal("1.0"));

System.out.println(a.amount());       // 1
System.out.println(a.equals(b));     // true
```

After normalization, both `BigDecimal` components have representations equal under `equals()`. However, be careful: scale sometimes has business meaning, such as the number of entered decimal digits or currency rounding rules. When scale matters, do not blindly call `stripTrailingZeros()`; instead validate the scale or apply the published rounding policy.

For money, use `BigDecimal` instead of `double` when exact decimal representation is required. Also clearly define the currency, valid scale, rounding mode, and when rounding occurs.

## 8. Normalizing Collections and Mutable Data

Collection components often require defensive copying so the record does not hold a reference to a data structure that the caller can mutate.

Example:

```java
import java.util.List;
import java.util.Objects;

public record SearchRequest(String query, List<String> tags) {
    public SearchRequest {
        query = Objects.requireNonNull(query, "query").strip();
        tags = List.copyOf(Objects.requireNonNull(tags, "tags"));

        if (query.isEmpty()) {
            throw new IllegalArgumentException("query is required");
        }
    }
}
```

`List.copyOf` creates a list that cannot be modified via ordinary collection mutation operations and detaches the list structure from the input source.

```java
import java.util.ArrayList;
import java.util.List;

List<String> source = new ArrayList<>(List.of("java", "record"));
SearchRequest request = new SearchRequest("compact", source);

source.add("changed");

System.out.println(request.tags()); // [java, record]

// request.tags().add("new"); // UnsupportedOperationException
```

For other collections, choose an appropriate copy method. For example, `Set.copyOf` or `Map.copyOf` creates an unmodifiable collection from the input data. Remember that `copyOf` methods do not make inner elements deeply immutable. If elements are mutable, their state can still change after the record is created.

If element order matters, choose a collection and copy mechanism that preserves the desired order. Do not use `Set` if the domain requires ordering or allows duplicate elements.

## 9. Normalizing Multiple Related Components

Some rules require normalizing components before checking relationships between them. For example, currency code and amount:

```java
import java.math.BigDecimal;
import java.util.Locale;
import java.util.Objects;
import java.util.Set;

public record Money(BigDecimal amount, String currency) {
    private static final Set<String> SUPPORTED =
            Set.of("VND", "USD", "EUR");

    public Money {
        amount = Objects.requireNonNull(amount, "amount")
                .stripTrailingZeros();

        currency = Objects.requireNonNull(currency, "currency")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (amount.signum() < 0) {
            throw new IllegalArgumentException("amount must be non-negative");
        }

        if (!SUPPORTED.contains(currency)) {
            throw new IllegalArgumentException("unsupported currency");
        }

        if ("VND".equals(currency)
                && amount.stripTrailingZeros().scale() > 0) {
            throw new IllegalArgumentException(
                    "VND amount must be a whole number"
            );
        }
    }
}
```

Here, the constructor normalizes `amount` and `currency` first, then validates the value range and corresponding policy. The whole-number rule for VND is a domain-specific example; a real system must explicitly decide how to handle fractional amounts, rounding, and scale as required.

When multiple components depend on one another, normalize all involved values before checking relationships. Avoid comparing a normalized value with one still in raw form if that could produce inconsistent results.

## 10. Normalization Should Be Stable and Idempotent

A good normalization is usually **idempotent**: applying it multiple times produces the same result as applying it once.

Conceptually, a normalization function `N` should satisfy:

```text
N(N(value)) = N(value)
```

Example:

```java
public record FeatureKey(String value) {
    public FeatureKey {
        value = value.strip().toLowerCase(java.util.Locale.ROOT);
    }
}
```

After the first normalization, the string has already had surrounding whitespace stripped and been lowercased under the same rule. Repeating the normalization does not change the result.

Idempotence is useful when data passes through multiple application layers, is read and used to reconstruct a record, or is sent across multiple services. It reduces the risk that each processing step mutates the data further.

However, not all transformations are idempotent. For instance, appending a suffix on every run or applying incremental encoding changes the result on each application. Avoid putting such operations in a constructor if the goal is merely representation normalization.

## 11. Normalization Can Affect equals() and hashCode()

Records generate `equals()` and `hashCode()` based on component values. Thus, normalization inside the constructor directly affects how two records compare.

```java
public record UserName(String value) {
    public UserName {
        value = value.strip().toLowerCase(java.util.Locale.ROOT);
    }
}
```

```java
UserName a = new UserName(" Alice ");
UserName b = new UserName("alice");

System.out.println(a.equals(b)); // true
System.out.println(a.hashCode() == b.hashCode()); // true
```

Two different inputs normalize to the same component value, so the records are equal. This can be the desired behavior for case-insensitive usernames.

However, if the domain is case-sensitive, lowercasing loses information and causes two distinct values to become equal. Therefore, decide the equality policy before choosing normalization. Once a record is used as a key in a `HashMap` or element in a `HashSet`, changing normalization policy can affect lookup and deduplication behavior.

## 12. Compact Constructor vs. Full Canonical Constructor

Parameter normalization can be done in both canonical constructor forms:

| Characteristic | Compact canonical | Full canonical |
| --- | --- | --- |
| Parameters | Derived from the record header | Explicitly declared |
| Normalization | Reassign implicit parameters | Assign normalized value to field |
| Component field assignment | Compiler assigns after body completes normally | Explicitly assign with `this.field = ...` |
| Suitable for | Concise component validation and normalization | Needing explicit control over each field's assignment |

Compact example:

```java
public record UserName(String value) {
    public UserName {
        value = value.strip();
    }
}
```

Equivalent full canonical example:

```java
public record UserName(String value) {
    public UserName(String value) {
        this.value = value.strip();
    }
}
```

The two declarations are alternative versions of each other. In the full form, you must assign every `final` component field exactly once on every execution path that completes normally. In the compact form, the compiler performs the assignment after the constructor body completes normally.

## 13. Common Mistakes

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Calling `strip()` before checking null | Throws NPE inside string method with unclear message. | Check null first. |
| Lowercasing every string | May lose meaningful case distinctions. | Only normalize according to the component's contract. |
| Using default locale for technical codes | Results may vary by host machine. | Use `Locale.ROOT` when rules are language-independent. |
| Assuming `strip()` removes all whitespace-like Unicode characters | Some special characters are not in `Character.isWhitespace`. | Define the character set to handle and test it. |
| Using NFKC without evaluating impact | May erase meaningful compatibility distinctions. | Choose the Unicode form according to the contract. |
| Normalizing BigDecimal even when scale matters | Loses original decimal precision information. | Define scale and rounding policy. |
| Keeping a mutable input collection as-is | Callers can mutate state observable through the record. | Use an appropriate defensive copy. |
| Thinking `copyOf` creates deep immutability | Mutable inner elements can still change. | Protect element types too when needed. |
| Non-idempotent normalization | Each processing pass can further alter the data. | Design a stable normalization. |
| Normalization altering equality unintentionally | Records may become equal when the domain needs them distinct. | Decide equality semantics before normalizing. |

## 14. Testing Normalization

Tests should verify the **stored value**, not only assert that the constructor does not throw an exception.

JUnit Jupiter example:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class UserNameTest {

    @Test
    void stripsAndLowercasesValue() {
        UserName user = new UserName("  Alice  ");

        assertEquals("alice", user.value());
    }

    @Test
    void normalizationIsIdempotent() {
        String once = new UserName("  Alice ").value();
        String twice = new UserName(once).value();

        assertEquals(once, twice);
    }

    @Test
    void rejectsNull() {
        assertThrows(
                NullPointerException.class,
                () -> new UserName(null)
        );
    }
}
```

Cases to include in your test suite:

- Normal inputs.
- Leading/trailing whitespace.
- Empty string after normalization.
- Null for required components.
- Case handling per policy.
- Equivalent Unicode representations if the application normalizes Unicode.
- Numeric or scale boundary values.
- Input collection mutated after the record is created.
- Idempotence of normalization.
- Post-normalization equality and hash code.

For Unicode tests, use explicit string literals or code points to make the input form and expected form clear. Avoid relying on terminal rendering, because two Unicode strings with different code points can look identical.

## 15. Practice Exercises

### Exercise 1: Normalizing a product code

Write a record `Sku(String value)` with these rules:

- Reject null.
- Trim surrounding whitespace.
- Convert to uppercase using `Locale.ROOT`.
- After normalization, must match the pattern `AA-0000`.

**Reference answer:**

```java
import java.util.Locale;
import java.util.Objects;

public record Sku(String value) {
    public Sku {
        value = Objects.requireNonNull(value, "value")
                .strip()
                .toUpperCase(Locale.ROOT);

        if (!value.matches("[A-Z]{2}-[0-9]{4}")) {
            throw new IllegalArgumentException("invalid SKU");
        }
    }
}
```

### Exercise 2: Unicode NFC normalization

Write a record `NormalizedText(String value)` to reject null, strip surrounding whitespace, and normalize to NFC.

**Reference answer:**

```java
import java.text.Normalizer;
import java.util.Objects;

public record NormalizedText(String value) {
    public NormalizedText {
        value = Normalizer.normalize(
                Objects.requireNonNull(value, "value").strip(),
                Normalizer.Form.NFC
        );
    }
}
```

### Exercise 3: Normalizing a collection

Write a record `Labels(List<String> values)` to reject null and store an unmodifiable list.

**Reference answer:**

```java
import java.util.List;
import java.util.Objects;

public record Labels(List<String> values) {
    public Labels {
        values = List.copyOf(Objects.requireNonNull(values, "values"));
    }
}
```

If each label also has its own rules, normalize or validate each element before creating the resulting list. `List.copyOf` does not normalize elements automatically.

### Exercise 4: Should we lowercase?

A record stores a user's display name. The system needs to preserve the letter casing the user entered, while removing leading and trailing whitespace.

**Answer:** Use only `strip()`. Do not call `toLowerCase(Locale.ROOT)` because it alters the display casing and can discard information the domain wants to preserve.

## Key Takeaways

A compact constructor lets you normalize components by reassigning implicit parameters. When the constructor body completes normally, the compiler assigns those final values to the component fields. Distinguish normalization from validation, check for null before use, choose string/Unicode/numeric/collection policies according to the data contract, and consider the impact on equality. Normalization should be stable, predictable, and tested through the actual values returned by accessors.

## References

- [Java Language Specification — `8.10.4.2, Compact Constructor Declarations](https://docs.oracle.com/javase/specs/jls/se25/html/jls-8.html#jls-8.10.4.2).
- [Java API — String.strip()](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/String.html#strip()).
- [Java API — Normalizer](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/text/Normalizer.html).
- [Java API — Locale.ROOT](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/Locale.html#ROOT).
- [JEP 395 — Records (finalized in Java 16)](https://openjdk.org/jeps/395).
