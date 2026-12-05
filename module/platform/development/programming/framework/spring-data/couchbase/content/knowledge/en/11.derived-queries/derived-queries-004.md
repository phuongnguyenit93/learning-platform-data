# String Queries and Case-Insensitive Conditions

In **SPRING_DATA_COUCHBASE**, search screens frequently filter documents by customer name, email, city, or string-formatted codes. Beyond exact equality, users may need to find names that **start with**, **end with**, or **contain** a character sequence, and sometimes want to ignore letter casing. Spring Data Couchbase lets you express many of these conditions through repository method names (*derived queries*).

This lesson belongs to the **Derived Queries** chapter and explores **string queries and case-insensitive conditions**. It connects method names to document mapping and SQL++; covers wildcards, Vietnamese Unicode, indexes, pagination, and query consistency. This is one part of the Couchbase data access layer: bucket/scope/collection determine where data is read, `CouchbaseTemplate` and `@Query` support more complex queries, while TTL, CAS, transactions, and reactive APIs shape the behavior of flows that consume the results.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **exact**, **prefix**, **suffix**, **substring**, and **pattern** matching.
2. Write and read `findBy...`, `StartingWith`, `EndingWith`, `Containing`, and `Like` methods using Java property names.
3. Understand the meaning of `IgnoreCase`/`AllIgnoreCase` and verify support in your Spring Data Couchbase version before using them.
4. Express case-insensitive conditions using `LOWER`/`UPPER` in SQL++, or use a pre-normalized field.
5. Distinguish case-insensitivity from Vietnamese accent-insensitivity, and recognize Unicode concerns.
6. Handle `%` and `_` wildcards, empty inputs, `NULL`/`MISSING`, and edge-case data.
7. Choose indexes and pagination strategies, and recognize when to switch to Couchbase Full Text Search (FTS).

## 2. Document Model and Repository

Suppose the CRM application uses bucket `app`, scope `crm`, and collection `customers`. Sample document:

```json
{
  "display_name": "Lan Anh",
  "email": "lan.anh@example.test",
  "status": "ACTIVE",
  "city": "HANOI"
}
```

The document ID, such as `customer::1001`, belongs to Couchbase key metadata and is not necessarily stored as an `id` field inside JSON.

Entity declaration:

```java
package example.crm;

import org.springframework.data.annotation.Id;
import org.springframework.data.couchbase.core.mapping.Collection;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;
import org.springframework.data.couchbase.core.mapping.Scope;

@Document
@Scope("crm")
@Collection("customers")
public class Customer {
    @Id
    private String id;

    @Field("display_name")
    private String displayName;

    @Field
    private String email;

    @Field
    private String status;

    @Field
    private String city;

    protected Customer() {
        // For document mapping.
    }

    // Business constructors and getters/setters omitted.
}
```

A repository can declare common string lookup needs:

```java
package example.crm;

import java.util.List;
import java.util.Optional;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CustomerRepository
        extends CouchbaseRepository<Customer, String> {

    Optional<Customer> findByEmail(String email);
    List<Customer> findByDisplayName(String displayName);

    List<Customer> findByDisplayNameStartingWith(String prefix);
    List<Customer> findByDisplayNameEndingWith(String suffix);
    List<Customer> findByDisplayNameContaining(String fragment);
    List<Customer> findByDisplayNameLike(String pattern);

    List<Customer> findByStatusAndDisplayNameStartingWith(
        String status, String prefix
    );
}
```

These examples use standard Spring Data keyword names to convey intent. **You must verify which keywords and SQL++ translations are supported in the Spring Data Couchbase version you are using**: support can differ from Spring Data JPA or change across versions. Do not treat a compiling Java signature as proof that Couchbase's query creator will execute it as expected.

**Mapping reminder:** the method writes `DisplayName` matching the Java property `displayName`; `@Field("display_name")` maps it to the JSON field `display_name`. Do not use the physical name `display_name` directly in the method name.

## 3. Four Types of String Lookups

| Match type | Illustrative method | Intent |
| --- | --- | --- |
| Exact equality | `findByDisplayName("Lan Anh")` | String equals `Lan Anh` exactly. |
| Starts with | `findByDisplayNameStartingWith("Lan")` | String has prefix `Lan`. |
| Ends with | `findByDisplayNameEndingWith("Lan")` | String has suffix `Lan`. |
| Contains substring | `findByDisplayNameContaining("Lan")` | `Lan` appears anywhere. |
| Custom pattern | `findByDisplayNameLike("Lan%")` | Follows `LIKE` pattern syntax. |

Example over a set of documents:

| ID | `display_name` | `status` |
| --- | --- | --- |
| `c01` | Lan Anh | ACTIVE |
| `c02` | LAN PHUONG | ACTIVE |
| `c03` | Thanh Lan | SUSPENDED |
| `c04` | Lân Nguyễn | ACTIVE |
| `c05` | Lan-Anh | ACTIVE |
| `c06` | Bình Minh | ACTIVE |

When matching is **case-sensitive** and does not strip accents automatically, we expect:

| Condition | ID set |
| --- | --- |
| Equals `Lan Anh` | `{c01}` |
| Starts with `Lan` | `{c01, c05}` |
| Ends with `Lan` | `{c03}` |
| Contains `Lan` | `{c01, c03, c05}` |
| Starts with `LAN` | `{c02}` |
| Contains `lan` | `{}` |

ID sets are unordered: if the repository does not declare `Sort`/`OrderBy`, SQL++ does not guarantee a stable result order. The results above assume typical case-sensitive string semantics; when implementing, test the actual query generated by the framework.

### 3.1. Why Is `findById` Different from `findByDisplayName`?

`findById("customer::1001")` typically uses Couchbase's **key-value** path to retrieve a document by key. By contrast, `findByDisplayName("Lan Anh")` is usually translated to **SQL++** and needs an index covering the content field. They may look like ordinary Java repository methods, yet they use different access paths and have different consistency characteristics.

## 4. `LIKE` and Wildcards

You can visualize string conditions in SQL++ as:

```sql
-- Illustrates semantics only, not verbatim Spring Data-generated SQL++.
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`display_name` LIKE "Lan%";
```

| Illustrative SQL++ condition | Meaning |
| --- | --- |
| `display_name = "Lan Anh"` | Exact match. |
| `display_name LIKE "Lan%"` | Starts with Lan. |
| `display_name LIKE "%Lan"` | Ends with Lan. |
| `display_name LIKE "%Lan%"` | Contains Lan. |
| `display_name LIKE "L_n"` | Letter `L`, any single character, then `n`. |

Two common `LIKE` wildcards:

- `%` matches any sequence of characters, including an empty string.
- `_` matches a single character at one position.

For instance, `"Lan%"` matches `Lan`, `Lan Anh`, and `Lan-Anh`, whereas `"%Lan%"` also matches `Thanh Lan`.

### 4.1. `Like` Differs from `Containing`

```java
repository.findByDisplayNameLike("Lan%");
repository.findByDisplayNameContaining("Lan");
```

In the first example, the parameter is a **pattern**: the caller explicitly supplies `%`. In the second example, the parameter describes a **substring**; the library's query creator interprets it according to the `Containing` keyword.

Do not manually add `%` to a `Containing` argument assuming the framework treats that as the literal intent. Always verify wildcard and escaping rules on your actual Couchbase version.

### 4.2. Parameter Binding Does Not Automatically Escape Wildcards

Suppose a user wants to search for the exact phrase `Mai 100%`. The `%` sign has special meaning in a `LIKE` pattern, so passing the raw string into a search pattern without escaping can match unintended names.

Recommended workflow for **literal search**:

1. Choose an escape character supported by the SQL++ expression and API in use.
2. Escape special characters in the input—at minimum `%`, `_`, and the escape character itself if present.
3. Only then add wildcards for prefix, suffix, or contains matching.
4. Bind the complete pattern as a query parameter; never concatenate user input directly into SQL++.

**Two separate concerns:** parameter binding prevents user input from altering SQL++ syntax structure; wildcard escaping lets users search for `%` or `_` as literal text characters. One mechanism does not automatically replace the other.

Java and SQL++ have multiple escaping layers. Do not copy `ESCAPE` syntax from another SQL dialect without testing it on Couchbase. Write tests with `100%`, `A_B`, and the escape character itself.

## 5. Case-Insensitive Conditions

A user enters `lan` but expects to see both `Lan Anh` and `LAN PHUONG`. That is **case-insensitive search**: ignoring uppercase/lowercase differences.

Distinguish this clearly from other expectations:

- `Lan` and `Lân`: differ in Vietnamese diacritics, even if by a single circumflex.
- `Lan Anh` and `LanAnh`: differ in whitespace.
- `Lan Anh` and `Lan-Anh`: differ in punctuation.
- `Lan` and `Lancelot`: involves prefix/substring matching, not letter case.

Do not automatically treat these pairs as equivalent unless business rules specify it.

### 5.1. `IgnoreCase` and `AllIgnoreCase` in Method Names

Across Spring Data modules, common naming conventions to express case-insensitivity intent are:

```java
// Intent examples: must verify Spring Data Couchbase support.
List<Customer> findByDisplayNameIgnoreCase(String name);

List<Customer> findByDisplayNameContainingIgnoreCase(String fragment);

List<Customer> findByStatusAndDisplayNameContainingIgnoreCase(
    String status, String fragment
);
```

`IgnoreCase` typically applies to its corresponding string condition; `AllIgnoreCase` means applying that rule to all relevant string conditions in Spring Data's general grammar:

```java
// Use only if your Couchbase version actually supports it.
List<Customer> findByStatusAndCityAllIgnoreCase(
    String status, String city
);
```

**Important limitation:** not every Spring Data module supports every modifier. How Spring Data Couchbase handles `IgnoreCase` or `AllIgnoreCase` can also depend on version. Therefore, check the documentation for your exact version, test with `Lan`/`LAN`/`lan` data, and observe the generated SQL++. If the modifier is unsupported or does not behave as desired, use the explicit approaches in the next section.

### 5.2. Expressing Intent with SQL++ `LOWER`/`UPPER`

SQL++ example for exact comparison after lowercasing:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE LOWER(c.`display_name`) = LOWER($name);
```

Prefix-matching example:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE LOWER(c.`display_name`) LIKE LOWER($prefixPattern);
```

Assume `$prefixPattern` is bound to `"lan%"` after appropriate escaping. Similarly, substring search can use `"%lan%"`.

These SQL++ queries **illustrate logic** and are not complete `@Query` snippets you can drop verbatim into every Spring Data Couchbase version. Pay attention to projections for entity mapping, metadata, discriminator, and parameter-binding syntax for your framework/configuration.

The advantage of explicit SQL++ is seeing clearly where `LOWER` is applied. However, calling a function on the queried field can affect index usage if the index stores only raw values.

## 6. Pre-Normalized Search Fields

When case-insensitive searches are very frequent, you can store an extra dedicated field for searching:

```json
{
  "display_name": "Lan Anh",
  "display_name_fold": "lan anh",
  "status": "ACTIVE"
}
```

Example simple Java rule:

```java
import java.util.Locale;

public static String foldForSearch(String input) {
    return input == null
        ? null
        : input.toLowerCase(Locale.ROOT);
}
```

Add a property to the entity:

```java
@Field("display_name_fold")
private String displayNameFold;
```

Query that property in the repository:

```java
List<Customer> findByDisplayNameFoldStartingWith(String prefixFold);
```

The service also normalizes input before calling:

```java
String prefixFold = foldForSearch(userPrefix);
List<Customer> results =
    repository.findByDisplayNameFoldStartingWith(prefixFold);
```

The benefit is that an index can be placed directly on `display_name_fold`. In return, you must:

1. Update the normalized field **whenever the display name changes**.
2. Backfill existing documents.
3. Preserve `display_name` to display the original name accurately.
4. Clearly define Unicode normalization, whitespace, and diacritic rules per business needs.
5. Test equivalence between normalization rules at write time and query time.

`toLowerCase(Locale.ROOT)` is a common lowercasing example, not a perfect Unicode case-folding solution for all languages. Do not assume it always matches SQL++ `LOWER` across every Unicode character.

### 6.1. Case-Insensitive Email Lookups

Email is often searched case-insensitively by account policy, though application rules must be distinguished from email address standards. The domain part is case-insensitive; the local-part can be case-sensitive per standard, even though many email providers ignore case in practice.

If you choose to normalize the entire email for login/lookup, the application must apply it consistently across account creation, verification, duplicate checks, and queries. **A secondary index does not enforce uniqueness by itself**; `findByEmailIgnoreCase` or a normalized field does not replace a uniqueness enforcement mechanism in the write workflow.

## 7. Letter Case and Vietnamese Diacritics

| Original string | Standard lowercase |
| --- | --- |
| `Lan` | `lan` |
| `LAN` | `lan` |
| `Lân` | `lân` |
| `LẮM` | `lắm` |
| `Đức` | `đức` |

`Lan` and `Lân` remain distinct after lowercasing. If the UI expects typing `lan` to also return `Lân`, that is an **accent-insensitive** requirement, which differs from case-insensitive.

For accent-insensitive search, you can normalize an additional search field using explicit rules; avoid mutating the original name. Keep in mind:

- Unicode can store visually identical characters in different composition forms (`NFC` vs. `NFD`).
- Stripping combining marks generically can cause words with different meanings to collide.
- The characters `đ`/`Đ` do not automatically turn into `d`/`D` simply by removing combining marks.
- FTS analyzers can have their own tokenization, lowercasing, and diacritic rules; configure and test them against real Vietnamese text.

Removing accents for search convenience does not mean the stripped name can be used to identify people, reconcile records, or issue official documents. Keep original data intact and ensure each field serves its exact purpose.

## 8. Combining String Conditions with Other Fields

Requirement: "Find ACTIVE customers whose name starts with Lan."

```java
List<Customer> findByStatusAndDisplayNameStartingWith(
    String status, String prefix
);
```

```java
List<Customer> results =
    repository.findByStatusAndDisplayNameStartingWith("ACTIVE", "Lan");
```

Illustrative logic:

```sql
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`display_name` LIKE "Lan%";
```

Given the table in Section 3 and case-sensitive matching, the result is `{c01, c05}`. `c02` has uppercase `LAN`; `c03` has `Lan` at the end but status SUSPENDED.

If both status and name should ignore case, distinguish between applying case-insensitivity to **one field** versus **both fields**. Do not assume `IgnoreCase` applies to every condition in the method name. When a method name contains many `And`/`Or` clauses or needs complex logical grouping, explicit SQL++ or `CouchbaseTemplate` usually prevents misgrouped conditions.

## 9. Indexes: Difference Between Prefix and Substring

Methods filtering on document strings typically go through **SQL++** and indexes. Index usability depends on the condition pattern:

| Query pattern | Optimization direction |
| --- | --- |
| `display_name = ?` | Secondary index on the search field. |
| `display_name LIKE "Lan%"` | Prefix can use an index range scan if supported by the index; verify with `EXPLAIN`. |
| `display_name LIKE "%Lan"` | Leading wildcard usually prevents efficient ordered index access. |
| `display_name LIKE "%Lan%"` | Substring search is generally hard to narrow with a standard B-tree index. |
| `LOWER(display_name) = ?` | May require an expression index or a pre-normalized field. |
| Multi-word, fuzzy search, ranking | Consider Couchbase FTS. |

Suppose Spring Data's generated entity query has a `_class` discriminator and uses the JSON field `display_name`. Some **illustrative** indexes:

```sql
-- Status filter combined with name prefix.
CREATE INDEX ix_customers_type_status_name
ON `app`.`crm`.`customers`(
    `_class`,
    `status`,
    `display_name`
);

-- If the actual query filters by LOWER(display_name).
CREATE INDEX ix_customers_type_lower_name
ON `app`.`crm`.`customers`(
    `_class`,
    LOWER(`display_name`)
);

-- If the application stores a normalized field.
CREATE INDEX ix_customers_type_name_fold
ON `app`.`crm`.`customers`(
    `_class`,
    `display_name_fold`
);
```

This is not a mandatory list of indexes. Applications may customize the discriminator or the query creator may generate a different structure. Indexes carry storage, update, and resource costs; inspect the actual SQL++, access patterns, and execution plans before deciding.

### 9.1. Running `EXPLAIN`

```sql
EXPLAIN
SELECT c.*
FROM `app`.`crm`.`customers` AS c
WHERE c.`status` = "ACTIVE"
  AND c.`display_name` LIKE "Lan%";
```

When testing, include Spring Data's auto-generated conditions, inspect the chosen index, scanned item count, and sort/fetch cost on representative data. Compare prefix `"Lan%"` against substring `"%Lan%"`; do not assume both have similar cost just because both use `LIKE`.

### 9.2. When to Switch to Full Text Search?

`LIKE "%...%"` works for some simple searches, but when the product requires tokenization, fuzzy matching, multi-field search, relevance-ranked results, or autocomplete suggestions, Couchbase **Full Text Search (FTS)** is usually a better fit.

FTS has its own indexes/analyzers and API; it does not happen automatically from a `findByDisplayNameContaining` method running via SQL++. If using FTS, evaluate tokenization, lowercasing, diacritics, index consistency, and Vietnamese language characteristics. Do not treat FTS and `LIKE` as equivalent in result sets.

## 10. Handling `NULL`, `MISSING`, and Unusual Inputs

The three documents below are distinct:

```json
{"display_name": null}
```

```json
{}
```

```json
{"display_name": ""}
```

`NULL` means the field exists with null; `MISSING` means the field does not exist; `""` is an empty string. The condition `display_name LIKE "Lan%"` should not be expected to match any of the cases above.

If business logic needs to find "records without a name," define whether empty strings and whitespace-only strings count, then write appropriate SQL++. `IS NULL` is not synonymous with `IS MISSING`.

### 10.1. Empty Input Can Become a Full-Collection Pattern

If an application turns an empty prefix into `"%"`, the query can match many documents that have a valid string field. Therefore, the service layer should define:

1. Whether `null` input is rejected or means "do not apply filter."
2. Whether leading/trailing whitespace is trimmed.
3. Minimum length required to trigger a search.
4. Maximum input length and maximum allowed page size.
5. Whether `%` and `_` are treated as literals or intentional user wildcards.

Validation example:

```java
public static String validatedPrefix(String input) {
    if (input == null) {
        throw new IllegalArgumentException("Prefix is missing");
    }

    String prefix = input.strip();

    if (prefix.length() < 2) {
        throw new IllegalArgumentException("Prefix is too short");
    }

    if (prefix.length() > 100) {
        throw new IllegalArgumentException("Prefix is too long");
    }

    return prefix;
}
```

The 2- and 100-character limits are only examples; the product should set thresholds based on UX, Unicode data, and real load.

## 11. Pagination, Sorting, and Return Types

A `Containing` search can match tens of thousands of documents, so never return an unbounded `List<Customer>` to a search UI by default.

You can declare:

```java
import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;

Page<Customer> findByStatusAndDisplayNameStartingWith(
    String status,
    String prefix,
    Pageable pageable
);
```

Invocation:

```java
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;

var page = repository.findByStatusAndDisplayNameStartingWith(
    "ACTIVE",
    "Lan",
    PageRequest.of(
        0,
        20,
        Sort.by(Sort.Direction.ASC, "displayName")
    )
);
```

`PageRequest` is 0-indexed; `Sort` takes the Java property `displayName`, while SQL++ and the index reference the JSON field `display_name`. If multiple documents share the same name, include a secondary sort criterion for stable pages. `Page` queries may issue an additional count query; weigh the cost on large result sets.

| Return type | When to use |
| --- | --- |
| `Optional<Customer>` | Expecting at most one document, backed by business constraints. |
| `List<Customer>` | Small or controlled result sets. |
| `Page<Customer>` | Need pagination and total element count. |
| `long countByStatus(...)` | Only need the count without loading entities. |
| `boolean existsByEmail(...)` | Only checking whether a matching document exists; does not replace uniqueness enforcement. |

## 12. Consistency, TTL, CAS, Transactions, and Reactive

### 12.1. Renamed Just Now, Not Yet Found by New Name

```text
save(customer)                     -> succeeds via key-value
findById(customer.id)              -> lookup by document ID
findByDisplayNameStartingWith(...) -> SQL++ lookup via index
```

Query indexes may reflect writes later than the key-value path. If business rules require immediately finding a newly written record, consider an appropriate query scan consistency level (such as `REQUEST_PLUS` equivalent when supported by the API) or read by ID. Stronger consistency levels can increase latency.

### 12.2. TTL, CAS, and Transactions

- **TTL:** Expired documents may disappear from subsequent searches even when the search string stays the same.
- **CAS/optimistic locking:** Reading a result does not lock the document for a later write. When updating `display_name` and `display_name_fold`, handle conflicts and keep both fields in sync.
- **Transactions:** A `findBy...` followed by `save(...)` sequence is not automatically an atomic transaction. For multi-step business logic requiring atomicity, use the SDK/Spring Data Couchbase transaction API.

### 12.3. Same Filters in a Reactive Repository

```java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public interface ReactiveCustomerRepository
        extends ReactiveCouchbaseRepository<Customer, String> {

    Mono<Customer> findByEmail(String email);

    Flux<Customer> findByDisplayNameStartingWith(String prefix);

    Flux<Customer> findByStatusAndDisplayNameContaining(
        String status, String fragment
    );
}
```

`Mono<Customer>` represents at most one result; `Flux<Customer>` represents multiple results. Reactive programming does not change keyword parsing, index requirements, or SQL++ index freshness. Do not call `block()` inside a reactive web pipeline unless you have an appropriate blocking-isolation architecture.

## 13. Practice Exercise: Customer Name Search Box

**Requirement:** The user enters part of a name; search only ACTIVE customers, case-insensitively, without accent stripping yet. Sort results ascending by name, at most 20 documents per page.

**Step 1 — Choose semantics.** Entering `"lan"` must match `Lan Anh`, `LAN PHUONG`, and `Lan-Anh`. `Thanh Lan` must be excluded because status is SUSPENDED; `Lân Nguyễn` must not automatically be treated as equivalent to `lan` when accent-insensitivity is not requested.

**Step 2 — Choose API.** If your Spring Data Couchbase version supports and passes tests for combined modifiers, you can declare the intent as:

```java
Page<Customer> findByStatusAndDisplayNameContainingIgnoreCase(
    String status,
    String fragment,
    org.springframework.data.domain.Pageable pageable
);
```

If the keyword is unsupported or behaves differently from expectations, use SQL++ `LOWER(display_name) LIKE ...` with an explicitly bound/escaped pattern, or use a `display_name_fold` field normalized on write.

**Step 3 — Design indexes and inspect the plan.** Check `EXPLAIN` on the actual SQL++, especially when substring matching uses a leading wildcard. If the UI needs fuzzy search, relevance ranking, or multiple tokens, evaluate FTS.

**Step 4 — Limit results.** Use `Pageable`, enforce page-size limits at the service/controller layer, define a tie-breaker sort when names collide, and measure count-query overhead.

**Step 5 — Test edge cases.**

| Data or input | Expectation to verify |
| --- | --- |
| `lan`, `Lan`, `LAN` | Identical results when case-insensitivity is truly active. |
| `Lan` and `Lân` | Distinct when only ignoring letter case. |
| `Lan Anh` and `Lan-Anh` | Punctuation is not stripped automatically. |
| `Mai 100%` | `%` does not act as a wildcard when searching literally. |
| `A_B` | `_` is not misinterpreted. |
| Empty or whitespace-only input | Does not accidentally scan the whole collection. |
| `display_name = null` or missing field | Follows the `NULL`/`MISSING` handling contract. |
| Multiple people sharing the same name | Return type and pagination remain accurate. |
| Search right after saving a new name | Query consistency meets immediate-read expectations. |

### Self-Check Questions

1. **How does `StartingWith("Lan")` differ from `Containing("Lan")`?** — Prefix only matches at the start of the string; contains matches at any position.
2. **Why does `IgnoreCase` not automatically strip Vietnamese accents?** — Case folding does not remove tone marks or diacritics.
3. **Why is `LIKE "%lan%"` usually harder to optimize than `LIKE "lan%"`?** — A leading wildcard reduces the ability to use index key ordering to bound the scan range.
4. **Is parameter binding alone enough to search literally for `100%`?** — Not enough; you must also escape pattern wildcard semantics.
5. **What if `ContainingIgnoreCase` is not supported by your Couchbase version?** — Use explicit SQL++ with `LOWER` and a corresponding index, or use a pre-normalized search field.

## 14. Key Takeaways

Method names using `findBy...`, `StartingWith`, `EndingWith`, `Containing`, and `Like` express different string-matching modes. Case-insensitive conditions can be expressed with `IgnoreCase`/`AllIgnoreCase` **when supported by your Spring Data Couchbase version**, or via SQL++ `LOWER`/`UPPER` and a pre-normalized field. **Case-insensitive is not synonymous with accent-insensitive** and does not automatically normalize punctuation, whitespace, or fuzzy matching.

A reliable implementation aligns **Java properties and JSON names**, Unicode and wildcard rules, **indexes**, return types, pagination, and consistency. For multi-word queries, typo tolerance, or relevance ranking over large document sets, consider FTS rather than stretching derived queries or overusing leading-wildcard `LIKE`.
