# Semantics of Equality, Comparison, Ordering, and Localization Rules

In declarative programming, we regularly write conditions like "two values are equal," "retrieve records above a threshold," "sort by name," or "select only resources in the desired state." These seemingly simple expressions yield reliable results only when we understand the exact semantics of equality, comparison, ordering, and language- or locale-specific data representation.

Two strings may differ in bytes yet represent the same letter under Unicode; two monetary amounts may share the same numeric value yet differ in decimal scale; two timestamps may represent the same instant in time yet display as different calendar dates in two timezones. Conversely, two visually identical names may be distinct character strings. If a specification omits these rules, SQL, Java Stream, inference engines, DSLs, and desired-state controllers can produce differing outputs even while each engine faithfully obeys its own semantics.

This lesson focuses on four questions: **when are two values considered equal, what does comparison mean, by what rules is order defined, and how does locale affect reading, writing, and displaying data**.

## 1. Equality Has More Than One Meaning

### Value Equality and Object Identity

In many languages, distinguish among:

- **Identity:** whether two references point to the exact same object.
- **Value equality:** whether two objects contain the same value per the data type's rules.
- **Structural equality:** whether corresponding components of two structures are equal per chosen rules.

Java example:

```java
String a = new String("hello");
String b = new String("hello");

boolean sameObject = (a == b);      // false: two distinct objects
boolean sameValue = a.equals(b);    // true: string contents are equal
```

The `==` operator on reference types checks whether two references point to the same object. The `equals` method checks equality as defined by the class. For primitive types, `==` compares values. Thus, you must know the data type before interpreting a comparison.

In a declarative model, the condition "is the selected customer the same as the logged-in customer?" might mean comparing stable IDs, comparing full profiles, or checking the same in-memory object. The specification must pick the right concept. Typically, business logic should compare identity keys or meaningful attributes rather than relying on memory addresses.

### Equality by Fields and Business Semantics

Two records may match on some fields while differing on others. For instance, two order lines can share `product_id` yet differ in `warehouse_id`, `unit_price`, or `lot_number`. Whether they count as the same line item depends on the goal.

Therefore, define the **comparison key** for each operation:

- Customer deduplication may rely on `customer_id`.
- Transaction grouping may rely on account and posting date.
- Comparing two deployment configurations may ignore auto-updated timestamp fields.
- Comparing two addresses may require normalizing whitespace, abbreviations, and address components beforehand.

No single universal `equals` suits every purpose. Two objects can be equal by ID yet differ in content, equal in displayed content yet differ in ID, or business-equivalent after normalization.

### Equality in Java: equals and hashCode

When a Java class defines `equals`, it must obey the basic contract: reflexive, symmetric, transitive, consistent, and unequal to `null`. If two objects are equal under `equals`, they must share the same `hashCode`.

```java
record CustomerKey(String tenantId, String customerId) {}

CustomerKey k1 = new CustomerKey("north", "C-17");
CustomerKey k2 = new CustomerKey("north", "C-17");

System.out.println(k1.equals(k2)); // true
```

With `record`, Java automatically generates `equals` and `hashCode` from its components. This is convenient for immutable value keys. For custom classes, deliberately choose which fields participate in equality; never include mutable fields in `hashCode` if objects serve as `HashMap` keys or `HashSet` elements.

If two objects are equal yet have different `hashCode` values, hash-based structures may fail to locate elements or retain unintended duplicates. This is a data-semantics bug, not merely a performance issue.

### Equality and Ordering Can Disagree

Java also provides `Comparable` and `Comparator` to define ordering. A comparator can return 0 for two values considered order-equivalent, even when `equals` returns `false`.

The classic example is `BigDecimal`:

```java
BigDecimal x = new BigDecimal("2.0");
BigDecimal y = new BigDecimal("2.00");

System.out.println(x.equals(y));       // false: different scales
System.out.println(x.compareTo(y));    // 0: numeric values are equal
```

`BigDecimal.equals` compares both value and scale; `compareTo` compares numeric value. This has practical consequences: `HashSet` relies on `equals`/`hashCode`, whereas `TreeSet` uses comparator ordering to detect duplicates when comparison returns 0. Both sets can produce different element counts on the same data.

When defining a data type, decide whether `compare(a,b) == 0` should agree with `a.equals(b)`. If not, document the implications for sorting, ordered sets, and data keys.

## 2. Equality and NULL in SQL

### NULL Means Unknown, Not a Regular Value

SQL uses three-valued logic in many conditional expressions: `TRUE`, `FALSE`, and `UNKNOWN`. Ordinary comparisons with `NULL` usually yield `UNKNOWN`:

```sql
SELECT
  NULL = NULL AS ordinary_equality,
  NULL <> 5    AS ordinary_inequality;
```

These results are neither `TRUE` nor `FALSE` under standard SQL semantics; they are `UNKNOWN`. Hence, never use `column = NULL` to check for missing values. Instead write:

```sql
SELECT *
FROM customers
WHERE email IS NULL;
```

In `WHERE`, only rows whose condition evaluates to `TRUE` are retained. Rows evaluating to `UNKNOWN` do not appear either. That is why a seemingly simple filter can drop records unexpectedly.

### Null-Safe Comparison

Some DBMSs support the `IS NOT DISTINCT FROM` operator to compare two values while treating two `NULL`s as equivalent:

```sql
-- Syntax supported by some DBMSs; verify the dialect in use.
SELECT *
FROM source_rows s
JOIN target_rows t
  ON s.external_code IS NOT DISTINCT FROM t.external_code;
```

If both codes are `NULL`, this null-safe predicate treats them as matching. If the DBMS lacks that syntax, use a dialect-appropriate equivalent expression. Do not substitute `COALESCE(column, 'UNKNOWN')` if `'UNKNOWN'` could be a valid value or collapse distinct values together.

### NULL Affects Aggregation and Deduplication

Aggregates like `SUM` generally skip `NULL`; `COUNT(column)` counts non-null values while `COUNT(*)` counts rows. `GROUP BY` and `DISTINCT` also have specific SQL rules for handling `NULL`. When writing reports, specify whether "unknown amount" should be ignored, treated as 0, or invalidate the total.

For example:

```sql
SELECT
  COUNT(*) AS row_count,
  COUNT(discount_amount) AS known_discount_count,
  SUM(discount_amount) AS total_known_discount
FROM order_discounts;
```

These three columns answer three different questions. Specifications must choose the business question before picking the SQL function.

## 3. String Comparison: Characters, Unicode Normalization, and Collation Rules

### Visually Identical Strings May Differ in Data

Unicode allows a character to be encoded as multiple code-point sequences. For example, accented letters can be represented as a single precomposed code point or as a base character plus combining diacritics. Two strings may render identically while differing in code-point sequences and UTF-8 bytes.

To compare consistently, applications can normalize strings to a Unicode form such as NFC before storing or comparing:

```java
import java.text.Normalizer;

String canonical(String value) {
    return Normalizer.normalize(value, Normalizer.Form.NFC);
}
```

Unicode normalization is not the same as stripping accents, trimming whitespace, or lowercasing. Those are separate rules and should be applied only when business logic requires them. For example, people's names should retain accents; technical identifiers may follow specific casing rules.

### Collation Governs Text Comparison and Sorting

A collation is a set of rules defining string comparison, usually covering alphabetical order, case and accent sensitivity, and language or regional conventions. Binary comparison based on raw code points can differ from linguistic comparison.

For example, the ordering of `a`, `A`, `á`, `ă`, `đ`, or `z` depends on collation rules. Some collations treat `A` and `a` as equivalent under case-insensitive comparison; others distinguish them. Some collations treat accented characters as close to base letters at primary strength while distinguishing them at secondary strength.

In SQL, collation can be configured at the database, table, column, or expression level depending on the DBMS. Syntax and behavior vary across dialects. Therefore, never assume every `VARCHAR` column compares under the same rules across environments.

```sql
-- Conceptual example; exact collation names depend on the DBMS.
SELECT customer_name
FROM customers
ORDER BY customer_name;
```

This query orders only according to the active collation. If a stable order is required for pagination or exports, add a unique secondary criterion such as `customer_id`:

```sql
SELECT customer_id, customer_name
FROM customers
ORDER BY customer_name, customer_id;
```

### Do Not Treat Lowercasing as a Universal Solution

Converting every string to lowercase before comparing looks simple, yet case conversion can depend on locale. Some languages have special rules for `I` and `i`. Java's zero-argument `String.toLowerCase()` uses the environment's default locale; if normalizing language-independent technical codes, use `Locale.ROOT` or an explicitly defined case-folding rule.

```java
String normalizedCode = code.toLowerCase(Locale.ROOT);
```

Even `Locale.ROOT` is not a complete replacement for full Unicode case folding in all linguistic matching tasks. For searching personal names, place names, or multilingual text, choose an appropriate collation or search analyzer instead of hand-rolling accent-stripping and lowercasing.

### Visible Characters vs. Technical Characters

Strings may contain ordinary spaces, non-breaking spaces, zero-width characters, or homoglyphs from different scripts. This matters when validating usernames, product codes, domain names, or identifiers. Specifications should state whether whitespace is trimmed, whether control characters are allowed, whether Unicode normalization runs, and how confusable characters are detected.

In particular, never ignore invisible characters in identity keys or security checks. Two codes that look identical on screen can be two distinct values, causing reconciliation bugs or spoofing.

## 4. Ordering and Comparison Can Be Total or Partial

### Total Order

A total order lets every pair of elements be compared: for any two values A and B, either A precedes B, B precedes A, or the two are order-equivalent. Integers, normalized dates, and strings under a defined collation can usually be sorted in a total order.

When sorting is needed, specify:

- Sort key and ascending/descending direction.
- Rules for null or missing values.
- Secondary criteria when two elements tie on the primary key.
- Collation rules if keys are text.
- Order stability when keys are equal.

In Java, comparators can chain multiple criteria:

```java
Comparator<Customer> byRegionThenName =
    Comparator.comparing(Customer::region)
              .thenComparing(Customer::name, String.CASE_INSENSITIVE_ORDER)
              .thenComparing(Customer::id);
```

This is an illustrative example. `String.CASE_INSENSITIVE_ORDER` is not a full linguistic collation; if names must sort according to Vietnamese or another language, use a `Collator` with the appropriate locale and add ID as a tie-breaker to stabilize the order.

### Stable Sorting and Tie-Breakers

A stable sorting algorithm preserves the relative order of input elements whose comparison keys are equal. However, that does not guarantee stable output across runs if the initial input order is nondeterministic.

For example, a paginated SQL query sorting solely by `created_at` may return orders with identical timestamps in varying orders across runs. Adding a unique `order_id` to `ORDER BY` makes the order deterministic:

```sql
SELECT order_id, created_at
FROM orders
ORDER BY created_at DESC, order_id DESC
OFFSET 0 ROWS FETCH NEXT 50 ROWS ONLY;
```

Pagination syntax varies by DBMS, yet the principle stays the same: the sort key must be sufficient to establish the order the application relies on.

### Partial Order

In a partial order, not every pair of elements is comparable. For instance, the "is a subset of" relation among sets: `{a}` is a subset of `{a,b}`, whereas `{a}` and `{b}` have no before/after relationship under this criterion.

Similarly, states or constraints in a logic system may lack a natural order. If an engine needs an ordering for display, pick an extra criterion rather than pretending the business relation inherently has a unique order.

In constraint models, multiple solutions may be equally valid without any solution being "greater" than another. The engine then needs an optimization objective or tie-breaking rule if the application expects a single output.

### Order Is Not Priority

`ORDER BY` sorts results; priority in a scheduler decides which task receives resources first. The two concepts can relate yet do not replace each other. A query may sort orders by descending value without implying high-value orders must execute first in the system. Specifications should name display order, processing order, and priority separately.

## 5. How Do Locale and Localization Affect Data?

A locale typically combines language, region, and sometimes script or variant information. BCP 47 locale tags such as `vi-VN`, `en-US`, and `en-GB` select appropriate formatting, collation, and display conventions. Locale is a context for presentation and text processing; it should not silently alter the meaning of stored business values.

### Numbers and Separators

Different regions use different decimal and grouping separators. `1,234.56` and `1.234,56` can represent the same numeric value under two conventions. If a program parses strings using the machine's default locale, the same input can be interpreted differently on different hosts.

In Java, pass an explicit locale when parsing or formatting human-facing data:

```java
NumberFormat format = NumberFormat.getNumberInstance(Locale.forLanguageTag("vi-VN"));
String display = format.format(1234567.89);
```

Internal values should be stored as numeric types rather than formatted strings compared lexicographically. When accepting user input, parse with the chosen locale, check for errors, and convert to a canonical numeric type before applying business rules.

### Currency and Rounding

Currency formatting depends on locale and currency: symbol, symbol placement, decimal digits, and display rules. Monetary calculations, however, must rely on currency codes and defined rounding policies, not display strings.

For example, `1.234,50 €` is a presentation; the business value should be represented by an exact decimal number and currency code `EUR`. You cannot directly compare `100` VND with `100` USD merely because their numbers match. Specify units, exchange rates, and conversion timestamps when comparing across currencies.

```java
BigDecimal amount = new BigDecimal("1234.50");
Currency currency = Currency.getInstance("EUR");
```

Do not construct `BigDecimal` from `double` for exact monetary values because binary floating-point representation may not match the intended decimal value. Use decimal strings or a dedicated money type, and define scale/rounding modes at business boundaries.

### Dates, Calendars, and Timezones

Dates may be displayed in day/month/year or month/day/year order; some locales use different calendars or conventions. A calendar date (`LocalDate`) is not the same as an absolute point in time (`Instant`). A single instant can render as different calendar dates depending on timezone.

For instance, an event near midnight UTC may fall on the previous or next day in another region. If a specification says "orders on day 9," clarify which timezone defines the day. If it says "within the last 24 hours," that is a relative duration from an instant, not a calendar date.

```java
LocalDate businessDate = LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh"));
Instant createdAt = Instant.now();
```

Display formatting should use the appropriate locale, while storage and inter-service exchange need canonical formats such as ISO 8601 with offsets or UTC. Never parse ambiguous date strings without knowing the locale and timezone.

### Language, Casing, and Name Sorting

Personal names, place names, and free text require different handling from technical codes. The same name may have accents, capitalization variants, or differing family/given-name order conventions. Case-insensitive or accent-insensitive search can be helpful, yet should be designed as a separate search policy without overwriting original data.

A safe approach is keeping the original text intact, generating normalized search keys per published policy, and storing the locale explicitly if needed. When displaying, use original data formatted for the user's context. When identifying entities, use stable IDs instead of localized names.

### Never Use Translations as Data Keys

Displayed status names like "Đang hoạt động", "Active", or "Actif" are UI labels for users. They should never become key values used in logic. Store stable codes like `ACTIVE` or a corresponding enum and map to labels by locale.

For example:

```json
{
  "status": "ACTIVE",
  "labels": {
    "vi-VN": "Đang hoạt động",
    "en-US": "Active"
  }
}
```

In real applications, translations typically live in resource bundles or dedicated localization systems. The key point is that business expressions compare stable codes; locale selects only labels and presentation.

## 6. How Declarative Engines Apply Comparison Rules

### SQL: Data Types, Collation, and ORDER BY

SQL compares numbers, dates, strings, and nulls according to data-type semantics. For text columns, collation can influence equality, comparisons, and sorting depending on the DBMS. For numeric columns, comparisons are numeric; avoid storing numbers as strings if threshold filtering or numeric sorting is needed.

```sql
SELECT customer_id, display_name
FROM customers
WHERE account_balance >= 1000000
ORDER BY display_name, customer_id;
```

The condition `account_balance >= 1000000` has numeric meaning when the column is numeric. If stored as text, comparisons can turn into string comparisons or require casts, causing data bugs and hurting index usage. `ORDER BY display_name` depends on collation; `customer_id` provides a stable tie-breaker.

### Java Stream: Comparator and Collator

Java Stream uses comparison rules supplied by data types or comparators. For linguistic ordering, `Collator` lets you select a locale:

```java
Collator vietnamese = Collator.getInstance(Locale.forLanguageTag("vi-VN"));

List<String> sortedNames = names.stream()
    .sorted(vietnamese)
    .toList();
```

Accent and case sensitivity levels can be tuned via `Collator` strength. Test with representative names for the target language and policy. If reproducible ordering across JDK versions or environments is needed, control locale/ICU data versions or use normalized sort keys per contract.

### Logic and Constraints: Equality Is Part of the Model

In logic programming, equality can express that two terms denote the same value or satisfy a model identity relation. In Prolog, unification makes two terms match by binding variables; unification differs from comparing already-evaluated values. In constraint solvers, `x = y` forces two variables to take the same value in a solution; `x < y` defines an order relation over the domain.

If a variable represents a name string, the solver still needs to know whether comparison uses code points, normalization, or collation. If a variable represents money, units and currency must be part of the model or validated beforehand. Neglecting these details can yield solutions that are mathematically valid yet semantically wrong for the business.

### DSLs and Desired State: Separating Stable Codes from Display Labels

A DSL should define data types, comparisons, nullability, locale, and defaults explicitly. Do not allow `>` on strings to mean different things across environments because of default collations.

In desired-state systems, the engine compares actual state with desired state. If a field is normalized prior to comparison, the normalization rule must be stable. For instance, differing key orders in JSON may be meaningless; differing array element orders may or may not matter depending on the schema. Raw byte-for-byte comparison can trigger spurious diffs, causing a controller to repeatedly update a resource even when semantic state has not changed.

## 7. Designing Testable Equality and Localization Rules

### Step 1: Choose the Right Data Types

Store numbers as numeric types, dates as date/time types, money as decimals paired with currency, statuses as enums or stable codes, and text as Unicode. Data types allow the engine to apply proper operations and avoid lexicographic string comparisons where numeric order is intended.

### Step 2: Define Equality for Each Purpose

Document whether two entities match by ID, by field set, by normalized content, or by collation. Specify handling for `NULL`, missing values, whitespace, casing, accents, and Unicode equivalence.

### Step 3: Define Ordering and Tie-Breakers

Document sort keys, direction, null placement, collation, stability, and secondary keys. For pagination, results must have a sufficiently deterministic order so rows neither repeat nor vanish across pages when data is unchanged.

### Step 4: Separate Canonical Data from Presentation Data

Store canonical values and stable codes. Format numbers, dates, currencies, and labels by locale only at display or input boundaries. Never use translated strings as keys, and never compute with formatted strings.

### Step 5: Test Across Locales and Edge Cases

Build test datasets covering:

- Precomposed vs. combining Unicode strings that render identically.
- Casing, accents, special whitespace, and confusable characters.
- Names containing language-specific characters.
- Numbers with decimal and grouping separators across locales.
- Dates near midnight, day rollovers, and daylight saving transitions where applicable.
- Null values, boundary threshold values, monetary amounts with differing scales, and multiple currencies.
- Multiple records sharing the same primary sort key to verify tie-breakers.

Verify both output correctness and consistency across components: application, database, batch jobs, APIs, and controllers. One rule should not be implemented with conflicting interpretations.

### Step 6: Guard Against Environment and Version Changes

Machine default locales, database collations, and Unicode data can shift across OS, runtime, library, or version upgrades. Configure locales explicitly, record required collations/versions, and run regression tests during upgrades. If sort order feeds pagination, reports, or data signatures, collation changes can alter results significantly.

## 8. Common Misconceptions

**"Two strings that look alike are equal."** Not always true. Unicode allows visually equivalent encodings; invisible characters and characters from different scripts can also look identical.

**"`==` and `equals` in Java are the same."** Not for object references. `==` tests object identity; `equals` tests equality as defined by the class.

**"A comparator returning 0 means `equals` returns true."** Not required. `BigDecimal` is the classic counterexample; ordered structures like `TreeSet` use comparators to determine element equivalence.

**"`NULL = NULL` is true in SQL."** False for ordinary comparisons. The result is `UNKNOWN`; use `IS NULL` or an appropriate null-safe operator when needed.

**"Stable sorting always gives identical results across runs."** Not if initial input order is unstable or the comparator lacks a deterministic tie-breaker.

**"Just lowercasing strings achieves case-insensitive comparison."** Insufficient across all languages. Case mapping and collation depend on locale and Unicode rules.

**"Locale only affects presentation."** Locale can also affect parsing, collation, casing rules, and date interpretation. Identify where locale applies and where locale-independent canonical data is required.

**"Formatted strings can be used in calculations."** Do not do this. Parse into canonical data types before calculating, comparing, or storing.

## 9. Check Your Understanding

1. Why can two Java objects have identical contents while `==` returns `false`?
2. How do `BigDecimal("2.0")` and `BigDecimal("2.00")` differ under `equals`, `compareTo`, `HashSet`, and `TreeSet`?
3. Why cannot `WHERE column = NULL` replace `WHERE column IS NULL`?
4. Two Unicode strings can look identical while differing in bytes. Where should we normalize, and what original data should be preserved?
5. Why may `ORDER BY created_at` be insufficient for stable pagination? What should the secondary criterion be?
6. When parsing `1.234,56`, why must you know the locale? In what form should the parsed value be stored?
7. Why should code `ACTIVE` be used in logic instead of labels like "Đang hoạt động" or "Active"?
8. When upgrading a database or runtime, which tests help detect unintended collation or locale changes?

Rules for equality, comparison, ordering, and localization are part of data semantics. Specifying them explicitly and consistently across engines ensures queries, pipelines, solvers, and controllers produce predictable, testable results across languages, regions, and environments.
