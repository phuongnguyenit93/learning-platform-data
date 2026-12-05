# Sort Properties, Null Values, and Data Needed in Projections

## Lesson objectives

A scroll query can return the first window's content properly and still fail when creating the next position. With keyset scrolling, the system needs to read sort key values from the result to construct the continuation condition. Therefore, Sort selection, null handling, and projection shape must be designed together.

After this lesson, you will be able to:

- Explain why keyset scrolling requires an ordering that sufficiently distinguishes elements.
- Identify which properties must be present in the projection result.
- Recognize the risks of null sort keys or missing fields.
- Distinguish null-first/null-last ordering hints from the ability to build a valid keyset condition.
- Separate the projection used for scroll queries from the API's public DTO.

Spring Data Commons provides `ScrollPosition`, `Window`, and general metadata. The examples apply only in release lines and storage modules that support keyset scrolling with the corresponding query form and projection.

## 1. Offset and keyset use different data to continue

Offset scrolling uses a position within the result set. Keyset scrolling uses key values at the already-read point to determine the part of the result coming after that point.

| Mechanism | Core information to continue |
| --- | --- |
| Offset scrolling | Offset position per the scroll contract |
| Keyset scrolling | Values of the properties in the effective ordering |

Example ordering:

```text
publishedAt DESC, id DESC
```

After a window, the keyset marker needs to hold enough information corresponding to:

```text
publishedAt of the marker element
id of the marker element
```

Knowing only id or only publishedAt may not suffice to continue accurately under the chosen order.

This is why a projection serving keyset cannot be designed based solely on the columns users want to see. Some data is also needed for the navigation mechanism.

## 2. Starting from a sufficiently distinguishing order

Use an article domain:

```text
Article
├── id: Long
├── tenantId: String
├── title: String
└── publishedAt: Instant, may be null while still a draft
```

The screen only reads articles that already have a publication timestamp, newest first:

```text
Filter:
    tenantId = current tenant
    publishedAt is not null

Order:
    publishedAt DESC
    id DESC
```

In the example, id is non-null and unique within a tenant scope. Properties must be mapped properly according to the store.

### 2.1. Do not use timestamp alone if timestamps can collide

Suppose the filtered data is as follows:

| id | publishedAt |
| --- | --- |
| 210 | 2026-11-25T08:00:00Z |
| 209 | 2026-11-25T08:00:00Z |
| 208 | 2026-11-25T08:00:00Z |
| 207 | 2026-11-25T08:00:00Z |
| 206 | 2026-11-25T07:59:00Z |
| 205 | 2026-11-25T07:58:00Z |

The first window has three elements 210, 209, 208. If the marker only retains timestamp 08:00 and the next fetch searches for timestamps earlier than 08:00, article 207 is skipped.

Adding id to the ordering distinguishes articles with the same timestamp. The marker after article 208 is the pair:

```text
(2026-11-25T08:00:00Z, 208)
```

The next read still fetches article 207 at the same timestamp with a smaller id.

### 2.2. Effective ordering may have identifier keys appended

In keyset mechanisms supported by modules, Spring Data may append the identifier key or missing identifier key parts to ensure a sufficiently unique ordering.

When designing a projection, you must account for the keys of the effective ordering, not just the properties you wrote first in Sort. With composite identifiers, data requirements may include multiple components.

Declaring `publishedAt DESC, id DESC` explicitly in the example helps readers see both the direction and the secondary key, rather than relying only on the infrastructure possibly appending keys implicitly.

## 3. Key values are used to build the continuation condition

With two non-null properties, sorted descending by publishedAt then id, the conceptual condition after marker `(t, k)` is:

```text
 publishedAt < t
 OR (publishedAt = t AND id < k)
```

When combined with the tenant filter, the structure must keep the entire continuation branch inside the same scope:

```text
 tenantId = current tenant
 AND publishedAt is not null
 AND (
      publishedAt < t
      OR (publishedAt = t AND id < k)
 )
```

This is an expression explaining semantics, not a SQL statement to use verbatim for every store. The module's query creator performs the appropriate translation.

### Ascending/descending direction determines comparison operators

For two non-null keys `a`, `b` and marker `(x, y)`:

| Order | Conceptual condition to continue forward |
| --- | --- |
| `a ASC, b ASC` | `a > x OR (a = x AND b > y)` |
| `a ASC, b DESC` | `a > x OR (a = x AND b < y)` |
| `a DESC, b ASC` | `a < x OR (a = x AND b > y)` |
| `a DESC, b DESC` | `a < x OR (a = x AND b < y)` |

Actual comparisons must align with the data types, collation, and store mapping. Do not reconstruct a cursor yourself using a Java comparator and assume it is always equivalent to how the backend sorts strings.

The table shows why values for all keys are required: missing one value leaves part of the continuation condition no longer properly defined.

## 4. Null keys break comparison assumptions

Standard keyset scrolling requires sort properties to have non-null values. Nulls cause issues in both key extraction and continuation condition semantics.

In relational systems, expressions such as:

```text
publishedAt < NULL
publishedAt = NULL
```

do not behave like comparisons against an ordinary timestamp. SQL uses three-valued logic; dedicated conditions are needed when checking nulls.

In document stores, a null value and a missing field can even be distinct states, with separate comparison and matching rules.

Therefore, a null key can lead to position-creation errors or unexpected continuation results. Do not wait until an exception occurs to consider the design unsuitable.

### 4.1. nullsFirst or nullsLast does not fix keyset on its own

An Order with a hint placing nulls last does not supply a finite value for a null key. The keyset mechanism still needs to be able to construct a predicate equivalent to that exact ordering.

Furthermore, support for null-ordering hints depends on the store and query form. You cannot conclude that:

```text
Requested NULLS LAST
        ⇒ every nullable key works for keyset
```

Where nulls are placed and building continuation conditions across the null region are two issues that must be supported together.

### 4.2. Non-null annotations do not alter existing data

A getter annotated non-null does not automatically populate old records that are currently null or documents missing the field. You must protect data through write flows, mappings, and appropriate constraints.

Auditing also populates only the configured fields in situations where it actually participates. Do not use the presence of auditing as proof that every timestamp property used for sorting already has a value, especially for legacy imported data or data written via another path.

## 5. Choosing a policy for data missing a key

For Article with null publishedAt in drafts, there are multiple choices depending on business needs:

| Policy | When it may fit | What to keep clear |
| --- | --- | --- |
| Only scroll articles that already have a publication timestamp | List of published articles | Excluding drafts from scope is intentional |
| Pick another key that always has a value | List needs both drafts and published articles | Meaning of the new order must satisfy requirements |
| Store a normalized property dedicated to sorting | A specific priority rule is defined | Every write path must keep this property consistent |
| Use a different query approach with suitable null handling | Cannot satisfy standard keyset assumptions | Check capability and cost per store |

Do not silently drop drafts just to make the query error-free if the screen needs drafts too. First determine the valid dataset of the feature.

If using a fallback value, ensure the same value is used for sorting, key extraction, and the continuation predicate. Adding an expression like `COALESCE` only in ORDER BY while still extracting or comparing the original nullable field can create two different semantics.

A separately stored sort property or a specialized query implementation may be more suitable, yet must be supported by the module. Do not assume every declared query or every expression can participate in automatic keyset mechanisms.

## 6. Projections must retain enough data for keys

Projection for the Article example:

```java
import java.time.Instant;

interface ArticleScrollRow {

    Long getId();

    String getTitle();

    Instant getPublishedAt();
}
```

Role of each property:

| Property | Role in example | Needed for keyset? |
| --- | --- | --- |
| `publishedAt` | Primary sort key | Yes |
| `id` | Secondary key distinguishing same-timestamp articles | Yes |
| `title` | Screen content | Not a key, yet application needs to display it |
| `tenantId` | Fixed filter condition of the query | Not automatically required solely for being a filter; must preserve appropriate query context |

If tenantId is part of the identifier key or effective ordering in another model, data requirements must be revisited for that model.

### 6.1. Projections with only display data may miss keys

Example insufficient for ordering by publishedAt then id:

```java
interface ArticleTitleOnly {
    String getTitle();
}
```

Users may only want to see title, yet the keyset mechanism also needs publishedAt and id to build the continuation position.

A first window returning title successfully does not prove the next marker can be built. Missing keys may only surface when the infrastructure extracts the keyset or when the caller requests an element's position.

Do not rely on the assumption that because the backend already used the sort column in ORDER BY, the projection definitely supplies that column to the extraction mechanism too. What the backend uses to sort and what is materialized through the projection are two contracts that must match.

### 6.2. Names and types must preserve semantics

If the original key is Instant, the projection should supply the corresponding property with a type understood by mapping/keyset extraction. A getter returning only a formatted date string does not automatically substitute for the original timestamp value.

Similarly, rounding timestamps, truncating fractional seconds, or converting decimals to a lossy type can cause the marker to no longer match the sorted boundary accurately.

Aliases, nested paths, and DTO constructors must be designed according to the store's mapping rules. Renaming a getter to a similar-sounding name does not guarantee the framework automatically links it to the key to be extracted.

### 6.3. Computed getters do not automatically become persistence keys

A projection default method computing a display string from title and timestamp does not automatically provide a queryable field usable for keyset.

The continuation condition needs to rely on the exact values the store actually uses in ordering. If you want to sort by a computed value, you need a query and key-extraction mechanism supporting that value, rather than just adding a Java getter.

## 7. Illustrative repository with a complete projection

```java
import org.springframework.data.domain.ScrollPosition;
import org.springframework.data.domain.Window;
import org.springframework.data.repository.Repository;

interface ArticleScrollRepository extends Repository<Article, Long> {

    Window<ArticleScrollRow>
    findFirst3ByTenantIdAndPublishedAtIsNotNullOrderByPublishedAtDescIdDesc(
            String tenantId, ScrollPosition position);
}
```

This example assumes the store supports derived queries, keyset scrolling, and the corresponding interface projection. The ScrollPosition signature is a general abstraction; the calls below deliberately use a keyset position.

First read:

```java
Window<ArticleScrollRow> window = repository
        .findFirst3ByTenantIdAndPublishedAtIsNotNullOrderByPublishedAtDescIdDesc(
                tenantId,
                ScrollPosition.keyset()
        );
```

Constraints expressed together:

- Read only the right tenant.
- Read only articles with non-null publishedAt.
- Sort descending by publishedAt then id.
- Projection provides both keys and title needed for display.
- Maximum window size is three under the supported scrolling contract.

Create position and continue reading:

```java
if (!window.isEmpty() && window.hasNext()) {
    ScrollPosition nextPosition =
            window.positionAt(window.size() - 1);

    Window<ArticleScrollRow> nextWindow = repository
            .findFirst3ByTenantIdAndPublishedAtIsNotNullOrderByPublishedAtDescIdDesc(
                    tenantId,
                    nextPosition
            );

    // Process nextWindow according to the application flow.
}
```

Do not manually grab the last id and build a position containing only id when the ordering also includes publishedAt. Use the position provided by Window to preserve full metadata needed by the scrolling mechanism.

With the stated data, the first window consists of 210, 209, 208; the next window still fetches 207 before 206 and 205.

## 8. Internal data for cursor differs from public data

You may need publishedAt to build the cursor yet not want to expose that field in the response. This does not force removing it from the repository projection.

Separate three layers:

```text
Repository projection:
    id, title, publishedAt
        ↓
Create continuation position from original Window
        ↓
Public DTO:
    only the fields the API wants to return
```

Example DTO using a Java record in a project with a suitable language level:

```java
record ArticleView(Long id, String title) {

    static ArticleView from(ArticleScrollRow row) {
        return new ArticleView(row.getId(), row.getTitle());
    }
}
```

Handling the result:

```java
import java.util.List;
import java.util.Optional;
import java.util.stream.Collectors;

Optional<ScrollPosition> nextPosition =
        !window.isEmpty() && window.hasNext()
                ? Optional.of(window.positionAt(window.size() - 1))
                : Optional.empty();

List<ArticleView> items = window.getContent().stream()
        .map(ArticleView::from)
        .collect(Collectors.toList());
```

`nextPosition` is internal data for the API layer to encode according to the application's cursor contract. Do not treat serializing a raw ScrollPosition with an arbitrary JSON tool as a stable default communication format.

The important point is that the position is obtained from the Window holding all keys, before you are left with only a list of DTOs missing publishedAt. Do not construct a new Window yourself from minimal DTOs and expect the dropped keys to still be inferred.

The external API can keep the cursor as a token and the list as a separate DTO. Fields needed for the query mechanism do not automatically have to become public fields.

## 9. Distinguishing three causes of a missing key

| Cause | Example | Fix approach |
| --- | --- | --- |
| Stored data is genuinely null or missing | Legacy record has no publishedAt yet | Choose appropriate data policy, backfill, or business filter |
| Projection does not materialize the key | Only declared title getter | Add key properties to the projection/mapping |
| Transformation loses key semantics | Converting Instant to a truncated date | Keep values and types suited for cursor creation |

All three situations can look like a missing value during extraction, yet the fixes differ.

Adding `@Nullable` to a getter does not make the data sufficient for keyset. Adding a non-null annotation does not create missing values either. You need to determine whether the gap comes from the storage source, the query, or the mapping process.

When debugging errors, examine the selected query content, the effective sort, and the projection object the position builder actually sees. Checking only that a column exists in the database is not enough.

## 10. Stability, context, and performance

### 10.1. Keys must follow the same comparison rules

If sorting uses a collation or a normalized value, the continuation condition and key extraction must follow the exact same rule. Do not use a transformed display value to reconstruct keys under a different rule.

A cursor is also tied to the set of conditions and ordering. Changing tenant, filter, sort direction, or key structure and reusing an old marker is no longer continuing the same query.

### 10.2. Changing keys can still shift elements

Keyset avoids many deep-offset and index-drift issues, yet does not create a snapshot on its own. If an article's publishedAt is edited between two reads, the article can move across the marker boundary.

You must choose fields sufficiently stable for task requirements and evaluate data insertions, edits, or deletions separately. Non-null keys complete in the projection are a prerequisite for this design, not a guarantee that all concurrent mutations are harmless.

### 10.3. Indexes must be considered alongside filters and ordering

The illustrative query path filters tenant then sorts publishedAt and id. An appropriate index must be weighed against the exact filter, ordering, direction, and backend capabilities.

A projection having all keys does not mean the query is supported by an index or becomes a covering query. Conversely, adding display fields to the projection can affect the amount of data read, even while keyset remains correct.

You must observe actual queries and execution plans. A Commons abstraction does not automatically create the same index strategy for relational stores and document stores.

## 11. Test data cases to verify

| Case | Purpose |
| --- | --- |
| Multiple articles with same publishedAt, boundary inside that group | Detect missing secondary key or equality condition |
| Article with null publishedAt | Verify proper exclusion or handling policy |
| Document missing the timestamp field entirely | Distinguish missing data from non-null assumption |
| Projection missing publishedAt or id | Test position-creation capability, not just reading content |
| Timestamps with close sub-second values | Detect precision loss during mapping or token creation |
| Partial final window and empty window | Test navigation and calling positionAt |
| Same values in another tenant | Verify data scope across all keyset branches |
| Converting projection to minimal DTO | Ensure position was captured properly before dropping internal fields |
| Updating sort key between two reads | Evaluate consistency and stability requirements |

On a stable dataset, traversing the entire set should preserve exact order, lose no elements at colliding-key boundaries, and avoid duplicate reads due to missing tie-breaking criteria.

Having the first query succeed is not enough. You must verify the next marker can be built and used to read the proper subsequent window.

## 12. Check your understanding

### Exercise 1: Fetching title only

The list only displays title, yet the sort is `publishedAt DESC, id DESC`. Is a repository projection with only a title getter sufficient for keyset?

**Answer hint:** No. It must provide publishedAt along with id and any other effective keys. You can drop publishedAt in the external DTO after creating the position from the complete Window.

### Exercise 2: Colliding-timestamp group

The window ends at article id 208 at 08:00. Article id 207 was also published at 08:00. If you only use a condition of timestamp less than 08:00, what happens?

**Answer hint:** Article 207 is skipped. You need both the timestamp-equality branch and secondary-key comparison in the right direction.

### Exercise 3: Nulls last

You requested placing null publishedAt at the end. Can you conclude keyset across null articles will automatically work?

**Answer hint:** No. Null ordering and continuation conditions must be supported together. The hint does not create a non-null key value or resolve null-comparison logic.

### Exercise 4: Non-null getter

The projection declares the timestamp getter with a non-null contract, yet legacy imported data has null values. Does the annotation fix that data automatically?

**Answer hint:** No. You need to fix the data and write paths or choose an appropriate filter/policy. Type contracts do not backfill the data store automatically.

### Exercise 5: Display date string

The projection only returns publishedAt as a date string without time. Can it be used instead of Instant to continue keyset along the full timestamp?

**Answer hint:** There is no basis to treat them as equivalent. You have lost precision and may change comparison rules. Retain the properly mapped value for the key; format for the UI in a later step.

### Exercise 6: Filters and projections

TenantId is only used as a fixed condition, not in the sort or identifier key of the example. Is it mandatory to put it into the projection solely because the query filters by tenant?

**Answer hint:** Not automatically. The projection needs enough keys for extraction and data used by the application. The tenant context still must be preserved for the next query; if the key model differs, projection requirements must be re-evaluated.

## Key takeaways

- Keyset continuation relies on key values, so ordering, source data, and projection must align.
- Use a sufficiently unique secondary key so elements are not lost inside groups sharing the same primary key.
- Null keys or missing fields are not fixed merely by nullsFirst/nullsLast or nullability annotations.
- Internal projections need to retain all effective sort keys with appropriate names, types, and precision.
- Create the position from the complete Window before mapping to a public DTO; preserve the same filters, ordering, and context when continuing.
