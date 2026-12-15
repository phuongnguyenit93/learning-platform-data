# Writing API Contract Descriptions, Inputs, Outputs, and Exceptions

> **Module:** `JAVA_VERSION_JAVA23` · **Chapter:** Documentation Quality.
>
> **Goal:** write Javadoc precise enough so API users know **what is allowed to be passed, what result is returned, and which conditions cause the call to fail**; distinguish the public contract from implementation details; use standard Markdown documentation comments (`///`) introduced in Java 23; and verify quality with `javadoc`, `javac`, and tests based on the documented clauses.

**Current scope (2026-11-29):** **JEP 467 — Markdown Documentation Comments** was standardized in **JDK 23** and continues to be supported on newer JDKs. The Javadoc tags `@param`, `@return`, `@throws`, `{@link ...}`, and ways of expressing preconditions/postconditions remain valid. **No `--enable-preview` is needed** for `///`. We do not use experimental APIs, removed flags, or legacy Security Manager techniques to verify contracts.

**Core message:** API documentation is not an explanation of *how* the code works; it is a **contract between the caller and the implementer** about what can be expected, including error cases. A sentence like "Returns the total amount" is insufficient if it does not clearly state **currency unit, negative values, rounding, number of decimal places, `null` handling, and side effects**.

## 1. What makes an API contract sufficient?

The contract of a public API is the set of guarantees the caller is entitled to rely upon when complying with the published conditions. For example:

~~~text
                 CALLER
                     │
           Inputs + initial state
                     │
         ┌───────────▼──────────────┐
         │    Contracted API        │
         │ Preconditions            │
         │ Behavior                 │
         │ Postconditions           │
         │ Errors / Exceptions      │
         │ Side effects             │
         └───────────┬──────────────┘
                     │
           Result + final state
                     ▼
                 CALLER
~~~

A public method should at minimum answer:

| Question | Information to express | Example |
| --- | --- | --- |
| **Purpose** | Observable behavior | "Calculates the shipping fee based on the order subtotal." |
| **Valid inputs** | `null`, range, format, unit, length, data stability | "`subtotal` is non-`null`, non-negative, at most 2 decimal places." |
| **Preconditions** | Requirements before calling | "`itemCount` in [1, 100]." |
| **Return value** | Meaning, range, `null`/empty, ordering, mutability | "Always returns a new `Quote` with amounts at scale 2." |
| **State / side effects** | Does it write files, update DB, mutate input, use network, log? | "Does not mutate the input collection." |
| **Exceptions** | Type and **condition** that triggers it | "`IllegalArgumentException` if quantity is out of range." |
| **Environmental conditions** | Encoding, timezone, threads, I/O, implementation variance | "Reads the file using UTF-8 encoding." |
| **Concurrency** | Thread-safety, blocking, caching, or synchronization | "Does not mutate shared state; I/O may block." |

Contract clauses should be **clear enough to translate into tests**. If reading a description does not suggest valid inputs, invalid inputs, and expected results to verify, that documentation is usually still too vague.

### 1.1. A contract is different from narrating source code

**Weak description:**

~~~java
/// Checks quantity and adds the fee.
public static BigDecimal calculate(BigDecimal subtotal, int quantity) {
    // ...
}
~~~

This sentence only states **what the implementation is doing**; it does not help users know:

- Is `null` accepted?
- Is quantity `0` or negative accepted?
- Is the fee added before or after a discount?
- Can the result be negative or `null`?
- Does an input error result in returning a default value or throwing an exception?

**Contract-based description:**

~~~java
/// Calculates the total payable amount after adding the handling fee.
///
/// The result is non-negative and has a scale of exactly two decimal places;
/// the method does not mutate the input objects.
///
/// @param subtotal amount before fee, non-`null`, non-negative,
///        at most two decimal places
/// @param quantity number of items, from 1 to 100
/// @return total amount after fee, non-`null`
/// @throws NullPointerException if `subtotal` is `null`
/// @throws IllegalArgumentException if `subtotal` is negative,
///         has more than two decimal places, or `quantity` is outside [1, 100]
public static BigDecimal calculate(
        BigDecimal subtotal, int quantity) {
    // Documentation illustration only, not a complete method.
    throw new UnsupportedOperationException("illustration only");
}
~~~

**Note:** the method here **only illustrates how to write the comment**; the `UnsupportedOperationException` body does not yet conform to the description. **Do not use it as implementation sample code**. Section 7 provides a complete program in which the Javadoc and behavior match.

## 2. Precondition, postcondition, invariant, and failure behavior

These are four layers of meaning that should be distinguished:

| Concept | Question | Example |
| --- | --- | --- |
| **Precondition** | What must the caller guarantee? | Input is non-`null`, date is valid ISO, items are non-empty |
| **Postcondition** | If the call succeeds, what is true? | Total equals subtotal + fee; returned list contains no `null` |
| **Invariant** | What is always true about an object in a valid state? | A `Quote` has non-negative monetary amounts with scale 2 |
| **Failure behavior** | On violation or environmental failure, what happens? | Throws `IllegalArgumentException` / `IOException`, writes no partial output |

### 2.1. Distinguishing "always true" promises from "typical" behavior

- **Contractual:** "The result is **never `null`**."
- **Noncontractual:** "The current implementation typically uses a `HashMap`." Do not promise iteration order if the API has no ordering requirement.
- **Contractual:** "If the file cannot be read, throws `IOException`."
- **Needs qualification:** "The method never throws any other exception." Java has unchecked exceptions and errors that a library cannot exhaustively list.

Do not turn every line of current code into a public promise. **Documenting an implementation detail** such as a specific collection name or caching algorithm can inadvertently turn replacing the implementation into a documentation breaking change, even when the method signature stays the same.

### 2.2. Contracts must be observable

A reliable test should verify things like:

~~~text
Given input: subtotal = 120.00, quantity = 2, express = false
When: quote(...)
Then: fee = 0.00, total = 120.00
And: returned Quote is non-null, amounts scale 2
And: original BigDecimal/input unchanged
~~~

If you want to verify performance, you need **quantitative requirements and measurement context**; do not write "always fast", "constant time", or "thread-safe" without basis. For security/cryptographic APIs, claims like "constant time" require specialized evidence, not just a Javadoc statement.

## 3. Writing the opening sentence and Markdown Javadoc `///` structure

In JDK 23+, a Markdown doc comment consists of **consecutive lines** starting with `///`. A blank line *inside* the content should be written as an empty `///` line:

~~~java
/// Finds a record by identifier.
///
/// Returns empty if not found; does not throw an error when
/// `id` is valid but does not yet exist.
///
/// @param id identifier to look up, non-`null` and non-empty
/// @return an `Optional` containing the record if found
/// @throws NullPointerException if `id` is `null`
/// @throws IllegalArgumentException if `id` is empty
Optional<String> findById(String id) {
    // Comment structure illustration, not yet an implementation.
    throw new UnsupportedOperationException("illustration only");
}
~~~

**Current rules:**

1. **The first sentence** must describe what the API does. Javadoc uses the first sentence in **summary tables/indexes**, so it should be concise and meaningful.
2. The **main description** continues by explaining the commitments the caller needs to know: units, ordering, side effects, boundary rules.
3. After the **first block tag** such as `@param`, the main description ends; everything after belongs to block tags.
4. Place `///` **before the first annotation/modifier/token of the declaration**. If the comment is inserted between `@Override` and `public`, it does not attach properly to the declaration.
5. Markdown code spans, links, and code fences prevent `@param` inside literal regions from being processed as a Javadoc tag.
6. `/** ... */` is still supported; there is no need to convert all legacy documentation immediately. Only the comment closest to the declaration is recognized as the element's documentation.

**No** `--enable-preview` is needed for `///` in JDK 23 or newer JDKs. The feature was standardized under **JEP 467**. When source uses another preview feature, the preview flag is only for **that** feature, not for Javadoc Markdown.

### 3.1. Summaries more readable than the method name

| Weak first sentence | Better first sentence |
| --- | --- |
| "Method to get invoice." | "Returns the invoice with the given ID if it exists." |
| "Set value." | "Replaces the timeout for requests started after this call." |
| "Calculate price." | "Calculates the total amount in VND, rounded to the nearest dong." |
| "Parse date." | "Parses an ISO-8601 date, rejecting invalid dates." |
| "Save file." | "Writes UTF-8 content to the target file and replaces existing content." |

The second sentence must still be backed by **detailed clauses**: input bounds, failure, overwrite policy, locale/zone, scale, or rounding mode. Do not just rephrase the first sentence and declare the contract sufficient.

## 4. Documenting inputs: `@param` must state conditions, not repeat the type

**Syntax** `@param name description`; the parameter name must match the name in the Java declaration. For generic methods, use `@param <T> type parameter description`.

Example:

~~~java
/// Selects names matching the prefix.
///
/// @param <T> type of objects in the result collection
/// @param values source list, non-`null`,
///        must not contain `null` elements
/// @param prefix prefix to check, non-`null`;
///        an empty string selects all elements
/// @return new list preserving source order, non-`null`
<T> List<T> filterByPrefix(List<T> values, String prefix) {
    throw new UnsupportedOperationException("illustration only");
}
~~~

This is only an **example of tags and descriptions**, not an implementation; for an arbitrary generic type, assuming a "name" requires designing a `Function<T,String>` or concrete type bound before implementation. Do not copy that incomplete signature into production.

### 4.1. Checklist of questions for each parameter

| Input category | What to document? | Contract example |
| --- | --- | --- |
| Object reference | Is `null` valid? If not, which exception? | `customer` must not be `null` |
| Text | Trimming, case sensitivity, blank, length, Unicode? | Allows `"  A-01  "` and normalizes to `"A-01"` |
| Number | Min/max, inclusive/exclusive, units, overflow? | `quantity` in [1, 100] |
| Decimal | Scale, rounding, representation | `amount` is non-negative and has at most 2 decimal places |
| List/map | `null` elements, duplicates, empty, ordering? | Duplicates are removed, keeping first appearance order |
| Path/URI | Relative path, charset, schema, side effects? | Reads file as UTF-8; does not create the file |
| Time | `Instant`, `LocalDate`, `ZoneId`, DST semantics? | Deadline evaluated as UTC `Instant` |
| Enum/flags | Which values are valid, combinations? | `express=true` does not apply free shipping |
| Callback | How many times can it be called, concurrently? | Callback may be invoked multiple times |
| Mutable object | Is it modified or retained after return? | Neither modifies nor retains a reference to caller's collection |

### 4.2. `null` and an empty collection are two different cases

Do not write vaguely:

~~~text
@param items items to process
@return result list
~~~

Write according to one of the policies **actually implemented in code**:

- **Policy A:** `items == null` → `NullPointerException`; `items.isEmpty()` → empty list.
- **Policy B:** `items == null` and an empty list are both treated as "no data". Choose this only if business logic genuinely requires it and implements it consistently.
- **Policy C:** `null` elements are ignored (or rejected), which must be documented separately rather than inferred from the `null` collection policy.

You cannot conclude a method "supports `null`" merely from a reference type in Java; Java by default does not encode nullability into the type system for all public APIs. If a project uses tool-specific nullness annotations, it must **explicitly state the annotation set/toolchain**; do not assume a single `@NonNull` annotation in Java SE.

### 4.3. Boundary values and endpoint inclusion

For ranges, explicitly state **whether endpoints are included**:

- `count` in **[1, 100]** means `1 <= count <= 100`.
- `rate` in **[0, 1)** means `0 <= rate < 1`.
- `index` in **[0, size)** are the indices of the collection.
- **Non-negative** `amount` differs from **positive**: `0` may be accepted.
- `LocalDate` is a calendar date, **not** an instant with a time zone.

A common bug is documentation stating "count from 1 to 100" while the implementation uses `count < 100`; that is a **contract bug**, not a wording bug. Turn each boundary into a test.

## 5. Outputs and `@return`: meaning matters more than data type

For methods returning a type other than `void`, documentation should include `@return`. Important details that cannot be seen solely from the method signature:

| Return type | What needs to be stated |
| --- | --- |
| `int` or `long` | Unit, range, overflow/bounds, sentinel |
| `BigDecimal` | Currency/scale/rounding; can the value be negative? |
| `String` | External encoding, normalization, case, can it be empty? |
| `Optional<T>` | Does `empty` mean "not found" or "not yet computed"? |
| `List<T>` | Ordering, duplicates, mutability, can it contain `null`? |
| `Map<K,V>` | `null` keys/values, ordering, snapshot/live view |
| `Stream<T>` | Lazy, single-use, ordering, resource closing, side effects |
| `CompletableFuture<T>` | Normal completion result, exceptional completion, cancellation |
| `Path`/`URI` | Absolute/relative, normalization, existence, ownership |
| `record` | Meaning of each component and invariants of the result |

**Do not promise "returns an `ArrayList`" just because you use `new ArrayList<>()`**, if callers do not need to depend on the implementation. Promise intentional properties such as **modifiable/unmodifiable**, **ordering**, **snapshot**, and **no nulls**.

### 5.1. "Never returns `null`" and `Optional`

A finder might choose:

~~~java
/// Finds an order by ID.
///
/// @param id order ID, non-`null`
/// @return `Optional.empty()` when ID is valid but no result exists;
///         otherwise contains the non-`null` order
/// @throws NullPointerException if `id` is `null`
Optional<Order> find(String id) { /* implementation */ }
~~~

The snippet above **only illustrates the contract**, where `Order` and the method body must be defined by the project. **Do not use `Optional` for an invalid argument** if the contract says that case must throw an exception. `Optional.empty()` typically represents **valid absence**, not a mechanism to hide I/O errors.

### 5.2. Snapshot or live view?

~~~text
List<String> result = api.getNames();

SNAPSHOT:
  result does not change when internal data in api continues to change.

LIVE VIEW:
  result reflects changes in api and may have its own
  concurrency/iterator rules.
~~~

Both cases share the same `List<String>` signature. If the library allows callers to mutate the result, the impact must be described. If the result is an **unmodifiable snapshot**, state it clearly:

> Returns an unmodifiable list in first-appearance order; subsequent modifications to the source collection do not affect the result.

`List.copyOf(...)` is a valid option for creating an unmodifiable list, but it **rejects `null` elements** and for an already-unmodifiable input may reuse the instance; therefore do not promise **"always creates a new instance"** if the code simply uses `List.copyOf`.

### 5.3. Machine format vs display string

Documentation for APIs returning dates/numbers/money must specify:

- Does it return **`Instant`** or **`LocalDate`**? The two types are not interchangeable.
- Is a monetary amount **VND/USD**, and under what scale and rounding rules?
- Is a date string **ISO-8601 machine format** or formatted per `Locale`?
- Is the default time zone taken from the OS/JVM or supplied via `ZoneId` by the caller?

Date patterns, month names, and number separators under **CLDR/tzdb** can change across JDK versions. Do not advertise "always returns the exact same string across every JDK" if using `DateTimeFormatter.ofLocalized...` or `NumberFormat` without pinning the contract.

## 6. Exceptions: `@throws` describes why it happens, not just the class name

**Syntax:** `@throws ExceptionType specific condition`.

| Category | Example | How to write the contract |
| --- | --- | --- |
| **Checked** | `IOException`, `SQLException` | Declared `throws` in signature; docs explain failure cases |
| **Unchecked — input** | `NullPointerException`, `IllegalArgumentException` | Describe input conditions causing the error |
| **Unchecked — state** | `IllegalStateException` | State which state forbids the action |
| **Unchecked — index** | `IndexOutOfBoundsException` | State the valid index range |
| **Unchecked — unsupported** | `UnsupportedOperationException` | Only when an operation is unsupported by contract |
| **Error** | `OutOfMemoryError`, `StackOverflowError` | Usually **not** included in normal API contracts, as they are outside normal control |

### 6.1. Checked exceptions must be explained

Example:

~~~java
/// Reads the first line of a text file using UTF-8.
///
/// @param path file path, non-`null`
/// @return `Optional.empty()` if the file exists but is empty;
///         otherwise contains the first line (which may be an empty string)
/// @throws NullPointerException if `path` is `null`
/// @throws IOException if the file cannot be opened, decoded, or read
public static Optional<String> firstLine(Path path) throws IOException {
    // implementation in the complete example in section 7
    throw new UnsupportedOperationException("illustration only");
}
~~~

Writing only `@throws IOException I/O error` is too generic; at a minimum state **opening, decoding, or reading the file**. If machine-critical, you can add policies on retries, partial files, encoding, and closing resources.

**Javadoc mechanism:** if a checked exception is in the `throws` clause but lacks `@throws`, the standard doclet may still include the exception name in the HTML **without a description**. A page listing an exception name **does not mean the documentation is sufficiently detailed**.

### 6.2. Unchecked exceptions are still worth documenting

~~~java
/// Accesses an element by position.
///
/// @param index index, in [0, size)
/// @return the element at the given position
/// @throws IndexOutOfBoundsException if `index` is out of range
T get(int index);
~~~

The snippet above is an **illustrative signature in a generic interface**. Declaring `throws IndexOutOfBoundsException` in the method signature is not required because it is an unchecked exception; it can and should still be documented with `@throws` if the caller needs to know/adjust the input.

**Do not infer that only the listed unchecked exceptions can be thrown.** For instance, resource errors, JVM errors, or lower-layer failures can arise. Documentation should describe the exceptions in the **intentional contract**, not attempt to list every exception that has ever appeared in a stack trace.

### 6.3. Distinguishing invalid input from absence

| Scenario | Recommended contract | Why |
| --- | --- | --- |
| `id == null` when contract requires an ID | `NullPointerException` | API misuse |
| `id == ""` and contract forbids empty | `IllegalArgumentException` | Precondition violation |
| Valid ID but no record found | `Optional.empty()` | Valid absence |
| Cannot connect to DB | Exception or exceptional completion | Infrastructure error, not "not found" |
| File exists but is empty | `Optional.empty()` per specific contract | No lines of data |
| File does not exist | `IOException` or subtype `NoSuchFileException` | Do not fabricate empty content |
| Validation fails with multiple errors | Choose a clear exception/result model | Callers can handle consistently |

An API that conflates "not found", "bad input", and "broken infrastructure" by returning `null` for all of them makes it hard for callers to retry, log, and distinguish real data.

### 6.4. Exception conditions may overlap

Suppose `subtotal` both has a scale greater than 2 and is negative. The contract can describe **both conditions** leading to `IllegalArgumentException`. When multiple conditions are invalid, the API does not necessarily guarantee **validation order** if the contract does not specify one. Do not write unit tests that depend on the exact **exception message text** if the message is not published as part of the public contract.

## 7. Complete sample program: documentation matching Java 23 behavior

**File:** `ApiContractDemo.java` · **Requirement:** JDK 23+ · **Status:** standard Java; Javadoc Markdown from JDK 23. Requires no preview, external dependencies, or database.

The example includes: a fee calculation method, a collection normalization method, a file-reading method with a checked exception, and a result record. Every clause is implemented so it can be turned into tests.

~~~java
import java.io.BufferedReader;
import java.io.IOException;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

/// Operations demonstrating how to write clear API contracts.
///
/// Each method publishes valid inputs, results, and exceptions.
///
/// @since 1.0
public final class ApiContractDemo {
    private ApiContractDemo() { }

    /// Immutable shipping quote result.
    ///
    /// All monetary amounts are non-negative and have scale 2.
    ///
    /// @param subtotal normalized merchandise amount, non-negative
    /// @param shippingFee shipping fee, non-negative
    /// @param grandTotal sum of merchandise and fee, non-negative
    public record Quote(
            BigDecimal subtotal,
            BigDecimal shippingFee,
            BigDecimal grandTotal) {

        /// Creates a valid quote from three monetary amounts.
        ///
        /// @param subtotal merchandise amount, non-negative, scale 2
        /// @param shippingFee shipping fee, non-negative, scale 2
        /// @param grandTotal total equal to the two amounts above, scale 2
        /// @throws NullPointerException if any amount is `null`
        /// @throws IllegalArgumentException if any amount is negative,
        ///         has an invalid scale, or grandTotal does not equal subtotal plus fee
        public Quote {
            Objects.requireNonNull(subtotal, "subtotal");
            Objects.requireNonNull(shippingFee, "shippingFee");
            Objects.requireNonNull(grandTotal, "grandTotal");
            if (subtotal.signum() < 0 || shippingFee.signum() < 0
                    || grandTotal.signum() < 0) {
                throw new IllegalArgumentException("negative amount");
            }
            if (subtotal.scale() != 2 || shippingFee.scale() != 2
                    || grandTotal.scale() != 2
                    || grandTotal.compareTo(
                            subtotal.add(shippingFee)) != 0) {
                throw new IllegalArgumentException("invalid quote");
            }
        }
    }

    /// Calculates the total amount after adding the shipping fee.
    ///
    /// Currency: **USD**, considering merchandise subtotal only; excludes tax.
    /// Standard orders (non-express) qualify for free shipping
    /// when subtotal is at least 100.00 USD. Standard fee is 2.50 USD;
    /// express fee is always 8.00 USD.
    ///
    /// The result always contains amounts at scale 2; does not silently round
    /// inputs with more than two decimal places.
    /// Does not modify caller state.
    ///
    /// @param subtotal merchandise amount in USD, non-`null`, non-negative,
    ///        at most 2 decimal places
    /// @param itemCount number of items, from 1 to 100
    /// @param express `true` to select express shipping, never free
    /// @return non-`null` `Quote`, total equals subtotal plus fee
    /// @throws NullPointerException if `subtotal` is `null`
    /// @throws IllegalArgumentException if `subtotal` is negative,
    ///         has more than 2 decimal places, or `itemCount` is outside [1, 100]
    public static Quote quote(
            BigDecimal subtotal, int itemCount, boolean express) {
        Objects.requireNonNull(subtotal, "subtotal");
        if (subtotal.signum() < 0) {
            throw new IllegalArgumentException("negative subtotal");
        }
        if (subtotal.scale() > 2) {
            throw new IllegalArgumentException("too many decimal places");
        }
        if (itemCount < 1 || itemCount > 100) {
            throw new IllegalArgumentException("invalid itemCount");
        }

        BigDecimal normalized =
                subtotal.setScale(2, RoundingMode.UNNECESSARY);
        BigDecimal fee;
        if (express) {
            fee = new BigDecimal("8.00");
        } else if (normalized.compareTo(
                new BigDecimal("100.00")) >= 0) {
            fee = new BigDecimal("0.00");
        } else {
            fee = new BigDecimal("2.50");
        }
        return new Quote(normalized, fee, normalized.add(fee));
    }

    /// Normalizes codes, removes duplicates, and preserves first-appearance order.
    ///
    /// Each code is stripped at both ends with `strip()`; comparison is **case-sensitive**.
    /// Empty input returns an empty list.
    /// Does not mutate the passed collection; the result is an unmodifiable list
    /// containing no `null` values and independent of subsequent changes to the input.
    ///
    /// @param input list of codes, non-`null`; elements must also
    ///        not be `null` or whitespace-only
    /// @return unmodifiable list preserving first-appearance order of codes
    /// @throws NullPointerException if the list or any code is `null`
    /// @throws IllegalArgumentException if a code is empty after `strip()`
    public static List<String> normalizedIds(List<String> input) {
        Objects.requireNonNull(input, "input");
        LinkedHashSet<String> unique = new LinkedHashSet<>();
        for (String raw : input) {
            Objects.requireNonNull(raw, "id");
            String id = raw.strip();
            if (id.isEmpty()) {
                throw new IllegalArgumentException("blank id");
            }
            unique.add(id);
        }
        return List.copyOf(unique);
    }

    /// Reads the first line of a UTF-8 text file.
    ///
    /// A file that exists but has no lines is treated as absent;
    /// an empty first line is still an empty string.
    /// The method does not create or modify the file and closes
    /// the reading resource before returning.
    ///
    /// @param file file path, non-`null`
    /// @return `Optional.empty()` if the file is empty; otherwise
    ///         contains the first line without line-termination characters
    /// @throws NullPointerException if `file` is `null`
    /// @throws IOException if the file cannot be opened, decoded, or read
    public static Optional<String> firstLine(Path file)
            throws IOException {
        Objects.requireNonNull(file, "file");
        try (BufferedReader reader = Files.newBufferedReader(
                file, StandardCharsets.UTF_8)) {
            return Optional.ofNullable(reader.readLine());
        }
    }

    /// Runs a few valid scenarios to illustrate the contract.
    ///
    /// @param args command-line arguments, unused
    public static void main(String[] args) {
        Quote result = quote(new BigDecimal("120.00"), 2, false);
        System.out.println(result);
        System.out.println(normalizedIds(
                List.of(" A-01 ", "B-02", "A-01")));
    }
}
~~~

**Expected output:**

~~~text
Quote[subtotal=120.00, shippingFee=0.00, grandTotal=120.00]
[A-01, B-02]
~~~

Study commands on **full JDK 23** or a newer JDK:

~~~bash
java --version
javac --release 23 -encoding UTF-8 ApiContractDemo.java
java ApiContractDemo
javadoc -encoding UTF-8 -Xdoclint:all -d docs ApiContractDemo.java
~~~

**How the run works:** `javac --release 23` requires a compiler supporting Java 23; `javadoc` is a tool from **the JDK you are running** and may apply version-specific checks. If an actual project still targets JDK 21, **do not** bring `///` into an old Javadoc toolchain assuming JEP 467 existed in JDK 21.

### 7.1. Mapping each clause to code

| Javadoc clause | Execution path in source |
| --- | --- |
| `subtotal` must not be `null` | `Objects.requireNonNull(subtotal, ...)` |
| Non-negative | `subtotal.signum() < 0` → `IllegalArgumentException` |
| At most 2 decimal places | `subtotal.scale() > 2` → rejected |
| `itemCount` in [1, 100] | Both-end range checks |
| No silent rounding | `setScale(2, RoundingMode.UNNECESSARY)` after validation |
| Free shipping when standard and at least 100.00 | `!express` branch selecting fee 0.00 |
| Express always has fee 8.00 | `express` branch precedes free-shipping logic |
| Result scale 2 | `normalized` and `fee` both scale 2 |
| Duplicates removed, first order preserved | `LinkedHashSet` |
| Result list is unmodifiable | `List.copyOf(unique)` |
| Empty file returns `Optional.empty()` | `Optional.ofNullable(reader.readLine())` |
| Unopenable/unreadable file throws `IOException` | `Files.newBufferedReader` / `readLine` |
| Reader is closed | `try-with-resources` |

**Transparent boundary:** the `Quote` record has a **compact constructor** validating all components upon creation, even when callers use `new Quote(...)` instead of `quote(...)`. Thus "all monetary amounts are non-negative and scale 2" is a **true data-type invariant**, not an accidental condition of one factory. `Objects.requireNonNull` rejects nulls; value, scale, and addition checks uphold the invariant.

### 7.2. Counterexample: writing an invariant without enforcing it on record creation

If you only have the record below while **promising in Javadoc** "every object has a valid total and non-negative amounts", that is a **false contract**, because the default canonical constructor does not check these relationships:

~~~java
// Counterexample: only holds data, DOES NOT enforce business invariants.
record UncheckedQuote(
        BigDecimal subtotal,
        BigDecimal shippingFee,
        BigDecimal grandTotal) { }
~~~

This is a **standalone counterexample** used to explain the risk, not code to substitute into the main program. A caller can easily write `new UncheckedQuote(null, new BigDecimal("-1"), new BigDecimal("999"))` without being rejected by this constructor. If a type-level invariant is needed, use a compact constructor **with validation and `@throws` Javadoc** like `ApiContractDemo.Quote` in section 7.

**Lesson learned:** data-type invariants must be enforced across **every construction path of the type**, not only via a single factory method. Code and public contract descriptions must match.

## 8. Testing from the contract: valid, boundary, invalid, and state

An API can have edge cases untouched by happy-path samples. For `ApiContractDemo`, the proposed matrix is:

| ID | Input | Contract expectation |
| --- | --- | --- |
| Q01 | `quote(120.00, 2, false)` | `fee=0.00`, `total=120.00` |
| Q02 | `quote(99.99, 2, false)` | `fee=2.50`, `total=102.49` |
| Q03 | `quote(100.00, 1, false)` | `fee=0.00` |
| Q04 | `quote(100.00, 1, true)` | `fee=8.00`, `total=108.00` |
| Q05 | `quote(0, 1, false)` | Succeeds, `subtotal=0.00` |
| Q06 | `quote(-1, 1, false)` | `IllegalArgumentException` |
| Q07 | `quote(1.234, 1, false)` | `IllegalArgumentException` (no rounding) |
| Q08 | `quote(null, 1, false)` | `NullPointerException` |
| Q09 | `quote(10.00, 0, false)` | `IllegalArgumentException` |
| Q10 | `quote(10.00, 101, false)` | `IllegalArgumentException` |
| N01 | `normalizedIds([" A ", "B", "A"])` | `["A", "B"]`, preserves order |
| N02 | `normalizedIds([])` | Empty unmodifiable list |
| N03 | `normalizedIds(null)` | `NullPointerException` |
| N04 | `normalizedIds(["A", null])` | `NullPointerException` |
| N05 | `normalizedIds([" A ", "   "])` | `IllegalArgumentException` |
| N06 | Mutate input list after call | Result snapshot unchanged |
| N07 | `result.add("X")` | `UnsupportedOperationException` |
| F01 | UTF-8 file with `hello` on first line | `Optional.of("hello")` |
| F02 | 0-byte file | `Optional.empty()` |
| F03 | File with an empty line then content | `Optional.of("")` |
| F04 | Non-existent file | `IOException` or subtype |
| F05 | `firstLine(null)` | `NullPointerException` |
| F06 | Invalid UTF-8 bytes | I/O decoding failure, possibly `MalformedInputException` |

### 8.1. Do not test only the exception message

Avoid tests like:

~~~text
assert exception.getMessage().equals("invalid itemCount")
~~~

unless **the message text** is published as part of the API contract. In this example, what is promised is **the exception type and triggering condition**, not the exact English string from the implementation.

Also do not catch an overly broad exception and treat any failure as valid:

~~~java
try {
    ApiContractDemo.quote(new BigDecimal("-1.00"), 1, false);
    throw new AssertionError("Expected IllegalArgumentException");
} catch (RuntimeException ignored) {
    // WRONG: may have caught a completely different runtime error.
}
~~~

A better test catches only **`IllegalArgumentException`** after the target call and puts an explicit failure check:

~~~java
boolean failedAsDocumented = false;
try {
    ApiContractDemo.quote(new BigDecimal("-1.00"), 1, false);
} catch (IllegalArgumentException expected) {
    failedAsDocumented = true;
}
if (!failedAsDocumented) {
    throw new AssertionError("Negative amount must be rejected");
}
~~~

This is an **illustrative test snippet inside a method/class**; it does not require JUnit. In a real project, JUnit 5 `assertThrows` can be used, though **JUnit is not a built-in Java SE library** and must be declared as a dependency.

### 8.2. Checking `equals` and `BigDecimal` scale

Java `BigDecimal.equals` distinguishes scale:

~~~java
System.out.println(new BigDecimal("1.0")
        .equals(new BigDecimal("1.00"))); // false
System.out.println(new BigDecimal("1.0")
        .compareTo(new BigDecimal("1.00"))); // 0
~~~

If the contract promises **scale exactly 2**, tests must verify `amount.scale() == 2` and numeric value. Do not compare blindly and conclude the code is wrong for using `equals` when only numeric value matters.

### 8.3. Testing record invariants

For the **`Quote` record with compact constructor** in the complete program in section 7:

- `new Quote(null, ..., ...)` must fail.
- `new Quote(0.00, -1.00, -1.00)` must fail.
- `new Quote(1.00, 2.00, 4.00)` must fail because the sum does not match.
- `new Quote(1.00, 2.00, 3.00)` succeeds.

The compact constructor's Javadoc already explains these failures via `@throws`, so callers know how to predict behavior even when not using the `quote(...)` factory.

## 9. Method, constructor, record, and generic API contracts

| Element | Documentation to write |
| --- | --- |
| **Class/interface** | Role, invariants, thread-safety, lifecycle, extensibility |
| **Constructor** | Preconditions for initial state, input errors, and initialization failures |
| **Method** | Behavior, `@param`, `@return`, `@throws`, side effects |
| **Generic method** | `@param <T>` for type parameter and actual bounds |
| **Record** | `@param component` describing each component, constructor invariants |
| **Overload** | Differences in units, default behavior, exceptions |
| **Callback API** | Invocation conditions, exceptions from callback, concurrent invocation |
| **Async API** | Meaning of normal/exceptional completion/cancellation |
| **Resources** | Whether caller or callee closes stream/channel, state after close |

### 9.1. Constructors have no `@return`

~~~java
/// Creates a counter with a starting value.
///
/// @param initial initial value, non-negative
/// @throws IllegalArgumentException if `initial` is negative
public Counter(int initial) {
    if (initial < 0) {
        throw new IllegalArgumentException("negative");
    }
    this.value = initial;
}
~~~

This is a **code snippet inside class `Counter`** with a matching `value` field; constructors have no return type and no `@return`. Javadoc associates `@param` and `@throws` with the constructor.

### 9.2. `void` methods still have postconditions

~~~java
/// Sets the timeout for newly started requests.
///
/// Does not affect requests already sent.
///
/// @param timeout wait duration, must be positive
/// @throws NullPointerException if `timeout` is `null`
/// @throws IllegalArgumentException if `timeout` is not positive
public void setTimeout(Duration timeout) { /* ... */ }
~~~

There is no `@return`, yet **postconditions** and **side effects** matter more than ever. This snippet is an **illustrative signature**, requiring implementation code that honors the contract.

### 9.3. Overloads: do not write vague shared docs

~~~java
/// Parses an ISO-8601 date.
///
/// @param text date string, non-`null`
/// @return parsed date
/// @throws DateTimeParseException if text is not a valid ISO date
LocalDate parseDate(String text);

/// Parses a date using the supplied formatter.
///
/// @param text date string, non-`null`
/// @param formatter formatter, non-`null`
/// @return parsed date
/// @throws NullPointerException if an argument is `null`
/// @throws DateTimeParseException if text does not match formatter
LocalDate parseDate(String text, DateTimeFormatter formatter);
~~~

These are **two sample declarations in an interface**; runnable source must place them in an interface/class and declare imports. When an overload may differ in behavior, the documentation must state the difference, not merely write "Same as above."

## 10. Synchronous APIs, asynchronous APIs, and exception conditions

A synchronous method throwing `IOException`:

~~~java
String read(Path path) throws IOException;
~~~

means something different from an asynchronous method returning `CompletableFuture<String>`:

~~~java
CompletableFuture<String> readAsync(Path path);
~~~

The latter may:

- Throw an exception **immediately on invocation** to reject input/configuration.
- Complete the future **exceptionally** after I/O begins.
- Be subject to cancellation that the caller must handle.
- Complete on a specific thread/executor or make no executor commitment.
- Have callbacks execute concurrently and have distinct resource lifetime rules.

Therefore **do not write** `@throws IOException` on an async method only to imply that file errors occur synchronously. State clearly which exceptions are thrown **immediately** and which arrive via **exceptional completion**.

### 10.1. Async contract example (illustrative)

~~~java
/// Starts loading UTF-8 content from the configured data source.
///
/// The future completes with the loaded content, or completes
/// exceptionally if I/O fails. The content is not modified
/// after the future completes.
///
/// @param key data source key, non-`null` and non-blank
/// @return non-`null` future; if completed normally,
///         contains non-`null` content
/// @throws NullPointerException if `key` is `null`
/// @throws IllegalArgumentException if `key` is blank
CompletableFuture<String> loadAsync(String key);
~~~

This is an **illustrative signature**, without an implementation. If the contract needs to mention `CompletionException`, `CancellationException`, retries, or timeouts, document them specifically according to the **decided implementation/API**. Do not promise "automatically retries three times" if the code does not exist.

## 11. General contract, `@apiNote`, `@implSpec`, and `@implNote`

Distinguish these description layers:

| Section | Purpose | What to include |
| --- | --- | --- |
| **Main API specification** | Obligations **every valid implementation** must obey | Pre/postconditions, results, exceptions, nullability, side effects |
| **`@apiNote`** | Explanations, usage examples, design rationale; **adds no mandatory requirements** | Friendly calling tips, use cases |
| **`@implSpec`** | Obligations or behavior **of the default/specific implementation** | Describes how a default method behaves |
| **`@implNote`** | Implementation notes subject to change | Caching, algorithms/heuristics, or unguaranteed performance characteristics |

These are extended tags used in JDK documentation; **they are not three tags in the universal standard tag list** of the JavaDoc Comment Specification. If used in project documentation with the standard doclet, **configure custom tags** so names and labels render properly.

Example (illustrative source in an interface):

~~~java
/// Returns a displayable service name for users.
///
/// The result is non-`null` and non-empty.
///
/// @apiNote
/// Use this name in the UI; do not use it as the service identity.
///
/// @implSpec
/// The default implementation returns `id()`.
///
/// @implNote
/// An implementation may cache the computed name.
default String displayName() {
    return id();
}
~~~

**Must be placed in an interface with an `id()` method returning `String` and appropriate imports.** To generate HTML with the standard doclet supporting these three tags, Bash example:

~~~bash
javadoc -d docs -Xdoclint:all \
  -tag "apiNote:a:API Note:" \
  -tag "implSpec:a:Implementation Requirements:" \
  -tag "implNote:a:Implementation Note:" \
  Service.java
~~~

That is a **project-optional configuration example**, not a mandatory requirement when using only `@param`, `@return`, and `@throws`. On Windows PowerShell, write on a single line or use PowerShell line-continuation syntax; do not copy Bash's `\` as a PowerShell escape.

### 11.1. Do not hide commitments inside implementation notes

**WRONG:**

~~~text
@implNote Results are never null.
~~~

If callers must rely on that, it is an **API contract** and belongs in the **main description or `@return`**. Do not leave a public guarantee appearing only in notes about changeable implementation details.

**Likewise, do not** use `@implSpec` to require all independent implementations to share a cache or use the same sorting algorithm, unless the API genuinely contracts that.

## 12. Inheriting documentation in interfaces and overrides

Javadoc supports `{@inheritDoc}` to inherit the description/`@param`/`@return`/`@throws` from the overridden method. This is useful when the implementation **preserves the contract**.

~~~java
interface Repository<T> {
    /// Finds a record by key.
    ///
    /// @param key key, non-`null`
    /// @return `Optional.empty()` if not found
    /// @throws NullPointerException if `key` is `null`
    Optional<T> find(String key);
}

final class InMemoryRepository<T> implements Repository<T> {
    /// {@inheritDoc}
    @Override
    public Optional<T> find(String key) {
        Objects.requireNonNull(key, "key");
        return Optional.empty();
    }
}
~~~

These are **two sample types in the same package**, requiring `java.util.Optional` and `java.util.Objects` imports to compile. The implementation only represents an always-empty repository to illustrate the contract. Inheriting docs is valid because the behavior **does not violate the interface contract**.

**Cautions:**

- `{@inheritDoc}` does not fix an implementation that violates the contract.
- If an override adds a checked exception to the method signature (where Java permits), document that exception properly.
- Do not use inheritDoc if the override has important different semantics callers must know, such as committed blocking/caching or concurrency behavior.
- `{@inheritDoc}` can be used in specific Javadoc sections, **not in arbitrary positions/tags**.
- For types across different packages/modules, linking info may require appropriate build config; verify actual HTML.

## 13. Non-functional clauses that can be part of a contract

### 13.1. Side effects and data ownership

An API operating on files/DBs should specify:

- Does it create a new file? Overwrite? Write atomically?
- If an error occurs midway, is the file partially written?
- Who closes the stream or connection?
- Does it retain input references for later tasks?
- Does it emit events/logs/audits or make network requests?

Do not promise "atomic write" merely because `Files.writeString` is used. If atomic file replacement is genuinely needed, explicitly design temporary files, `Files.move` with appropriate options, filesystem support handling, and failure modes. Such guarantees must be **verified on supported OSes/filesystems**, not inferred from Javadoc alone.

### 13.2. Thread-safety and consistency

An API may be:

- Thread-safe, linearizable, immutable, or only support sequential access.
- Providing snapshot semantics or a weakly consistent iterator.
- Invoking callbacks on the caller's thread or another executor.
- Mutating shared state at the request/application level.

**Do not write "thread-safe" by intuition.** Describe the scope of the guarantee, e.g., "`get` calls may run concurrently; updates synchronize with each `put` call", and write appropriate concurrency tests. `final` on a class or `record` does not prove all referenced objects are deeply immutable.

### 13.3. Locale, time zone, and time

Example:

~~~java
/// Returns the invoice date in the specified time zone.
///
/// @param instant exact point in time, non-`null`
/// @param zone IANA/offset time zone used for interpretation, non-`null`
/// @return calendar date corresponding to `instant` in `zone`
/// @throws NullPointerException if an argument is `null`
LocalDate invoiceDate(Instant instant, ZoneId zone);
~~~

The code should perform `instant.atZone(zone).toLocalDate()`. Do not use `ZoneId.systemDefault()` while promising in documentation "always uses the tenant's time zone." DST/tzdb rules can differ across JDK builds; the contract must take an explicit **zone ID** rather than relying on an ambiguous JVM default.

### 13.4. Security and authorization errors

An API handling sensitive data must document authorization by **user/tenant identity**, insufficient-permission handling, message/log exposure, timeouts, and rate limits if they are part of the public contract. Do not rely on **Security Manager**-based controls for new code: **JEP 486** permanently disabled it in **JDK 24**. Viable security principles are **least privilege, service authorization, and process/container isolation** according to the threat model.

## 14. Reviewing documentation from both sides of the API

**Caller perspective:**

1. Do I know immediately when to call this method?
2. Do I know all valid inputs and how `null`/empty are handled?
3. Can I understand units, normalization, return values, ordering, and mutability?
4. Can I distinguish valid absence from I/O/system errors?
5. Do I know which exceptions are caller errors vs which require retry/logging?
6. Do I know whether I must close resources or when callbacks may run?

**Implementer perspective:**

1. Can the implementation be swapped **without breaking commitments**?
2. Does any clause mistakenly turn an implementation detail into an API requirement?
3. Do overriding methods uphold interface preconditions/postconditions?
4. Are invalid input cases handled consistently?
5. Could races/TOCTOU/resource leaks prevent upholding a documented promise?
6. Are there tests proving key boundaries and failure modes?

### 14.1. Examples of reviewing spec vs test mismatches

| Javadoc says | Code does | Conclusion |
| --- | --- | --- |
| "Returns an unmodifiable list" | `return new ArrayList<>(...)` | **Contract violation** |
| "If not found, returns `Optional.empty`" | `return null` | **Contract violation** |
| "If input is null, throws NPE" | `Objects.requireNonNull(input)` | Consistent |
| "Reads UTF-8" | `Files.newBufferedReader(path, UTF_8)` | Consistent |
| "Never writes to a file" | `Files.writeString(...)` | **Contract violation** |
| "Does not silently round" | `setScale(2, HALF_UP)` | **Wrong if it accepts scale>2 without failing** |
| "Preserves initial order" | Returns results from `HashSet` | **No ordering guarantee** |
| "No side effects" | Increments a global counter | **Wrong or undocumented** |

Do not change Javadoc to "match the code" if the code violates a **business requirement**. Conversely, do not alter the implementation merely to defend an **unintended** promise made by an earlier doc author. Determine the **source of truth for intended behavior** of the API and the consumers depending on it.

## 15. Tooling: compiler warnings, DocLint, and behavior verification

Commands on **JDK 23+**:

~~~bash
# Check syntax and documentation comment placement.
javac --release 23 -encoding UTF-8 \
      -Xlint:dangling-doc-comments ApiContractDemo.java

# Check Javadoc content and generate HTML.
javadoc -encoding UTF-8 -Xdoclint:all \
        -d docs ApiContractDemo.java
~~~

**Distinguishing what each tool proves:**

| Tool | What it proves | What it does not prove |
| --- | --- | --- |
| `javac -Xlint:dangling-doc-comments` | Detects many misplaced documentation comments | Whether `@param` content matches business rules |
| `javadoc -Xdoclint:all` | Checks missing tags, bad links, HTML/Markdown syntax, and references per doclet | That all exception conditions are enforced as described |
| IDE Javadoc inspection | Flags wrong param names, missing tags, doc readability depending on plugin | Binary/runtime behavior across all JDKs |
| Unit tests / contract tests | Behavior for the executed test cases | All inputs and all implementations |
| Integration tests | I/O, network, database, OS policies, and runtime behavior | Untested edge cases |
| API review and semantic diff | Detects changes in the meaning of the public contract | Full replacement for testing |

**Why is DocLint not enough?** It can verify that `@throws IOException` is present, but cannot prove the code actually throws `IOException` under the stated condition or avoids throwing an unexpected `IllegalStateException`. Contract-based testing and code review remain mandatory.

### 15.1. Additional checks on Javadoc HTML

- Is the summary paragraph **accurate** and not cut off at an unintended punctuation mark?
- Does `@param` display the exact names of every parameter and type parameter?
- Does `@return` state value properties rather than merely repeating the type?
- Does `@throws` output the meaningful exceptions for callers?
- Do Markdown tables/code fences render clearly without losing indentation?
- Do links like `[BigDecimal]` or `{@link java.util.Optional}` resolve?
- Do overloaded methods have the right detail pages/sections?
- Are private members hidden due to **doc export scope**, rather than a comment placement error?
- Are custom `@apiNote`/`@implSpec` tags configured appropriately if used?

Do not disable `-Xdoclint` entirely just to avoid a few warnings from legacy code; instead fix high-risk API docs incrementally with an owner and deadline.

## 16. Common mistakes in API contracts

| Mistake | Impact | Fix |
| --- | --- | --- |
| Writing only "Gets value" | Caller does not know nullability/meaning | Document behavior and range |
| `@param` only repeats name/type | No precondition | State bounds, null, units, normalization |
| `@return` only says "result" | Unknown mutability/order/empty | Document postconditions |
| Not documenting checked exceptions | Caller does not know when I/O errors happen | `@throws IOException` and conditions |
| Omitting important unchecked exceptions | Caller cannot distinguish bad input from bad state | `@throws IAE/NPE/ISE` per contract |
| Listing every exception in stack traces | Locked into implementation | Document only meaningful exceptions |
| Using `null` for absence, network errors, invalid input | Swallows errors and hinders retries | Clearly separate `Optional`/exceptions |
| Promising a new instance when using `List.copyOf` | Inaccurate guarantees | Promise an unmodifiable snapshot |
| Omitting file writes or network calls | Caller hit by unexpected side effects | State I/O and failure behavior |
| Promising order with unordered `HashMap/HashSet` | Test flakiness | Pick an ordered collection or drop the guarantee |
| Writing "thread-safe" without measuring/designing | Concurrency risk | Define semantics and test |
| Placing comment after `@Override` | Javadoc does not attach to the method | Move `///` before the annotation |
| Real blank line inside `///` | Documentation splits into groups | Insert an empty `///` line |
| Mistaking `@apiNote` for mandatory spec | Consumers misunderstand the contract | Put commitments in main description/tags |
| Relying solely on `javadoc -Xdoclint` | Behavior bugs go undetected | Add contract tests |
| Equating JDK 23 with preview | Using unnecessary flags | JEP 467 is **standard from JDK 23** |
| Claiming Java 23 should still be used for new production runtimes | Ignores support lifecycle | Use a JDK with an appropriate support policy |

## 17. API documentation publication checklist

Before merging a public API, review:

1. First sentence description is **short and accurate**.
2. Main description expresses **observable behavior**.
3. Every parameter has **`@param`** with a name matching the signature.
4. Generic type params have **`@param <T>`** when applicable.
5. Reference inputs have clear `null` and empty policies.
6. Numbers/strings have **range**, scale, units, case/Unicode rules if needed.
7. Collections state `null` elements, duplicate/order, and input mutability policies.
8. For non-`void`, **`@return`** states meaning/null/empty/mutability.
9. For records/constructors, invariants are **enforced in code**.
10. Checked exceptions and significant unchecked exceptions have **`@throws`** and conditions.
11. Side effects, I/O, blocking, timeouts, and resource ownership are documented if present.
12. Threading/cancellation/async contracts are documented if supported by the API.
13. No internal classes, legacy flags, or unnecessary preview APIs are used.
14. `///` is placed directly before declarations, and blank lines use the proper prefix.
15. Compiler lint and Javadoc DocLint succeed on the target JDK.
16. Test cases cover normal, boundary, invalid, exception, and concurrency cases as needed.
17. **Generated HTML** and links have been reviewed.
18. **Semantic compatibility** has been checked when modifying a public API with existing consumers.

A useful criterion: a reviewer should be able to **write tests from the documentation without looking at the method body**. If not, strengthen the contract before marking the documentation "complete".

## 18. Exercises and self-check scenarios

**Exercise 1 — improve description.** Rewrite the documentation for `int percentage(int part, int total)` with range, division-by-zero rules, rounding, `@return`, and `@throws`. If the business rounding policy is unknown, ask/define it rather than guessing.

**Exercise 2 — null/empty.** Design `List<String> parseIds(String text)`: is `null` allowed, how are empty strings handled, duplicates/order? Write at least 5 corresponding test cases.

**Exercise 3 — BigDecimal.** Based on `ApiContractDemo.quote`, test values `0`, `0.00`, `99.99`, `100.00`, `120.00`, `-1`, `1.234`. Verify the result's scale.

**Exercise 4 — unmutated input.** Call `normalizedIds` with a mutable `ArrayList`, then mutate the input afterward. Verify the result remains unchanged and elements cannot be added to it.

**Exercise 5 — checked vs unchecked.** Run `firstLine` on a 0-byte file, a file with a blank line, a non-existent file, a `null` path, and corrupted UTF-8 data. Classify `Optional.empty`, `IOException`, and `NullPointerException`.

**Exercise 6 — record invariant.** Compare the two `Quote` versions in sections 7 and 7.2. Prove why the unchecked record fails to stop callers from creating a mismatched total. Add documentation for the compact constructor.

**Exercise 7 — exception order.** Multiple arguments are invalid simultaneously. Decide whether validation order should be promised; if not, write tests that require only **the published exception type** and avoid depending on exception messages.

**Exercise 8 — async.** Design the contract for `CompletableFuture<byte[]> download(URI uri)`, distinguishing exceptions thrown before returning the future from subsequent exceptional completion; state size/time/cancellation policies.

**Exercise 9 — inheritance.** Write a repository interface with `find` and an `{@inheritDoc}` implementation. Add a stricter precondition in the implementation and explain why this can break the interface contract.

**Exercise 10 — extended tags.** Create an interface with a default method separating main spec, `@apiNote`, `@implSpec`, and `@implNote`. Use the appropriate `javadoc -tag` options and inspect the HTML.

**Exercise 11 — contract vs implementation.** An API documents "returns a list in insertion order", while the implementation uses `HashSet`. Propose fixing the code or the contract based on actual requirements, without assuming every set preserves order.

**Exercise 12 — Javadoc Markdown.** Write a method with `///`, `@param`, `@return`, `@throws`, and a Markdown code fence; try placing the comment after `@Override` and run `-Xlint:dangling-doc-comments` to detect it.

**Exercise 13 — timezone.** Design `LocalDate invoiceDate(Instant timestamp, ZoneId zone)`. Why not take the OS default timezone? Test with two different zones on the same instant.

**Exercise 14 — CI.** Design a pipeline containing compiler checks, Javadoc DocLint, contract tests, and API review. Give an example where docs have all required tags yet logic is still wrong and DocLint does not detect it.

**Exercise 15 — compatibility review.** An old API returned `null` when no record existed; the new API wants to return `Optional.empty`. What kind of change is this to source/binary/behavioral contracts? Plan consumer migration.

## 19. Authoritative references still applicable

1. [OpenJDK JEP 467 — Markdown Documentation Comments](https://openjdk.org/jeps/467): `///` is standard syntax since Java 23, requiring no preview.
2. [Oracle JDK 23 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/23/docs/specs/javadoc/doc-comment-spec.html): main description structure, `@param`/`@return`/`@throws`, override/inheritDoc, and Markdown.
3. [Oracle JDK 27 — JavaDoc Documentation Comment Specification](https://docs.oracle.com/en/java/javase/27/docs/specs/javadoc/doc-comment-spec.html): reference for rules still applying in newer JDKs.
4. [Oracle JDK 23 — Markdown in Documentation Comments](https://docs.oracle.com/en/java/javase/23/javadoc/using-markdown-documentation-comments.html): CommonMark, inline links/tags, Markdown code spans, code fences, and custom tags.
5. [Oracle JDK 23 — The javadoc Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javadoc.html): generating HTML, `-Xdoclint`, `-tag`, and documentation output options.
6. [Oracle JDK 23 — The javac Command](https://docs.oracle.com/en/java/javase/23/docs/specs/man/javac.html): compiler `-Xlint:dangling-doc-comments` and source/release modes.
7. [Oracle — Requirements for Writing Java API Specifications](https://www.oracle.com/java/technologies/javase/api-specifications.html): describing behavior, null/argument ranges, return ranges, state changes, and exception causes.
8. [Oracle — How to Write Doc Comments for the Javadoc Tool](https://www.oracle.com/java/technologies/javase/writing-doc-comments.html): guidance on first sentences, exception contracts, and tag placement (read with pre-JDK 23 context; use the current spec as standard).
9. [Oracle JDK 23 — BigDecimal API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/math/BigDecimal.html): scale, compareTo/equals, and rounding semantics.
10. [Oracle JDK 23 — List API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/List.html): `List.copyOf` and unmodifiable/null-handling guarantees.
11. [Oracle JDK 23 — Optional API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/util/Optional.html): representing absence instead of masquerading infrastructure errors.
12. [Oracle JDK 23 — Files API](https://docs.oracle.com/en/java/javase/23/docs/api/java.base/java/nio/file/Files.html): I/O, UTF-8, and checked IOException.

**Remember:** quality Javadoc must define **preconditions for `@param`**, **postconditions for `@return`**, **trigger conditions for `@throws`**, along with side effects, mutability, ordering, and threading when relevant. **`///` is standard from JDK 23**, suitable for modern JDKs without preview. `javadoc`/DocLint tools can catch structural errors, **not prove business promises are accurate**. Therefore, turn each clause into a test and verify the code upholds it before publishing the API.
