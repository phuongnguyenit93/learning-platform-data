# Sort direction validation: validating sort direction per contract

## 1. A small parameter can alter query structure

An API accepts `sortBy` and `direction`, then concatenates them directly into the query. The UI only sends `ASC` or `DESC`, yet callers can send other strings, multiple values, or extra sorting syntax.

Even when not leading to injection, inconsistent direction interpretation can corrupt the next page, return the wrong cached response, or cause clients to process a different record set than intended.

**Sort direction validation** is validating and converting sort direction input into a bounded domain value, then using that value consistently across queries, pagination, and responses.

In business logic security, sort direction may only alter presentation ordering within the permitted scope. It must not widen tenants, select secret fields, rewrite business priority, or alter action permissions.

Primary goals:

- Accept only direction values published by the contract.
- Prevent client strings from controlling SQL or query structure beyond granted capabilities.
- Distinguish missing parameters from invalid data.
- Keep direction synchronized with tiebreakers, cursors, and caches.
- Protect scope/fields and query budget independently of direction validity.

## 2. Defining ASC and DESC within a specific contract

### 2.1. Ascending/descending depends on the field's ordering relation

`ASC` and `DESC` apply to a defined ordering relation for the field. They do not themselves define text collation, business status order, or null placement.

For instance, with valid timestamps, ascending usually puts earlier instants first. For statuses such as `DRAFT`, `APPROVED`, `PAID`, alphabetical order can differ from the desired workflow order.

Do not use direction to paper over a field lacking clear sort semantics.

### 2.2. Sample input contract

In this lesson, an endpoint chooses:

```text
Parameter: direction
Occurrences: at most one
Values: ASC or DESC, accepting ASCII case differences
Normalized value: ASC or DESC
Default when parameter absent: DESC
Empty string, explicit null, other values, or duplicate parameter: reject
No whitespace or extra syntax accepted
```

This is an illustrative choice. An API might accept only lowercase or another enum form, provided all layers agree on the same contract.

### 2.3. Do not assume all representations are equivalent

`ascending`, `down`, `true`, `1`, or `-1` do not automatically carry valid meaning merely because a storage library supports a similar representation.

If the API wishes to support aliases or numbers, map them explicitly to the internal value set. Do not implicitly expose all engine configuration options to the client.

### 2.4. Defaults are not how every error is handled

Missing `direction` may use `DESC`. However, `direction=` or an unknown value must be handled per contract, not silently turned into the default.

Silent fallbacks can trick clients into thinking they received a different ordering and mask invalid submissions. They also hinder diagnostics when caches or cursors use a different interpretation.

## 3. Trust boundaries and query construction

### 3.1. Do not concatenate raw direction into SQL

An error-prone pattern:

```text
sql = baseSql + " ORDER BY " + clientField + " " + clientDirection
```

The direction parameter here is no longer just an ascending/descending choice; it can become part of the query syntax.

Blocking only semicolons or certain keywords does not form a complete contract. A string can append expressions or sort options without needing a new statement.

### 3.2. Parameter binding does not replace structural keyword mapping

Value placeholders are not a general mechanism for substituting column names or `ASC`/`DESC` keywords. Writing `ORDER BY :field :direction` does not automatically mean those placeholders are interpreted as the intended structural tokens.

Select structure from server-defined fragments/enums, while binding filter and cursor values appropriately. Do not treat all string concatenation identically: concatenating fixed constants from an allowlist differs from concatenating arbitrary caller data.

### 3.3. A valid direction does not protect the sort field

`direction=ASC` with `sortBy` set to a secret field can still create an ordering inference channel. An arbitrary field can also cause expensive queries or incorrect mappings.

You need a sort field allowlist scoped by endpoint and permissions, mapping public fields to server-controlled expressions. Do not use client-supplied field names directly as internal column/path names.

### 3.4. After normalization, use only the normalized value

A validator checking prefixes or a sanitized string copy does not protect later steps if SQL still uses the original raw value.

If logic merely maps a prefix to a fixed constant, it may avoid certain injection risks while still accepting out-of-contract data. Do not conflate preventing injection with defining proper grammar.

The parsed enum value must be the input to the planner/repository, not just a flag permitting the raw string to proceed.

## 4. Representations and parameter sources to inspect

### 4.1. Repeated parameters

```http
GET /expense-requests?direction=ASC&direction=DESC
```

If the validation layer takes the first value while the mapper or cache takes the last, the request has two interpretations. This lesson's pattern rejects all duplicate occurrences, even with identical values.

The adapter must capture the full list of values without losing repetition before validation runs.

### 4.2. Aliases and conflicting sources

A system might support `direction`, `order`, `descending`, or a direction embedded in a cursor. Establish one canonical interpretation and rules for conflicting sources.

Do not block query parameters while letting a field in the body, header, or cursor pass straight to the engine. If aliases are unsupported, do not leave an undocumented fallback behind.

### 4.3. Whitespace, Unicode, and locale

If the contract only accepts ASCII `ASC`/`DESC` without whitespace, reject representations outside that set. Do not guess the meaning of a character that looks like a Latin letter.

Case folding should follow rules independent of environment locale. Checking the alphabet first also prevents accidentally widening the grammar through unintended Unicode transformations.

Do not apply this ASCII rule broadly to general user content. It suits a small protocol enum specifically, not a reason to reject Vietnamese names.

### 4.4. Size limits before processing

A direction needs only a few characters. Do not accept a huge string and then uppercase it, run regexes, or log it verbatim.

Check types and lengths early, keeping HTTP stack decoding consistent. Do not re-parse the same data in a later layer in a way that yields values the validator never checked.

## 5. Java illustration: parsing into a bounded enum

The example follows the contract in section 2. Exceptions are application types; `values` must preserve the distinction between an absent parameter and an empty-value parameter.

```java
enum SortDirection {
    ASC,
    DESC;

    static SortDirection fromQueryValues(List<String> values) {
        if (values == null || values.isEmpty()) {
            return DESC;
        }
        if (values.size() != 1) {
            throw new InvalidSortDirection("DUPLICATE_SORT_DIRECTION");
        }

        String raw = values.get(0);
        if (raw == null || (raw.length() != 3 && raw.length() != 4)) {
            throw new InvalidSortDirection("INVALID_SORT_DIRECTION");
        }

        for (int i = 0; i < raw.length(); i++) {
            char c = raw.charAt(i);
            boolean asciiLetter = (c >= 'A' && c <= 'Z')
                    || (c >= 'a' && c <= 'z');
            if (!asciiLetter) {
                throw new InvalidSortDirection("INVALID_SORT_DIRECTION");
            }
        }

        return switch (raw.toUpperCase(Locale.ROOT)) {
            case "ASC" -> ASC;
            case "DESC" -> DESC;
            default -> throw new InvalidSortDirection("INVALID_SORT_DIRECTION");
        };
    }
}
```

Key characteristics:

- Defaults only when absent; errors never become the default.
- Rejects duplicates before choosing a value.
- Bounds length prior to string transformation.
- Accepts only the intended alphabet and two tokens.
- After parsing, downstream layers receive an enum rather than raw direction.

Adapters for JSON/forms or internal entry points need matching contracts. Do not deserialize a broad map and cast `direction` differently from the protected HTTP path.

### 5.1. Do not pass the raw value alongside the enum for reuse

Minimal raw input may be retained for policy-bounded diagnostics, but the planner must never pick it as a keyword.

A wrapper holding both `validatedDirection` and `rawDirection` that accidentally uses the raw field breaks the boundary. Design method signatures so only necessary validated values reach the execution layer.

## 6. Mapping to fixed orders and continuations

### 6.1. An example supporting only non-null createdAt

Suppose an endpoint exposes public sort field `createdAt`, corresponding data is non-null, and `id` is a unique tiebreaker within scope.

```java
record SortSql(String orderBy, String continuationPredicate) {}

SortSql createdAtSql(SortDirection direction) {
    return switch (direction) {
        case ASC -> new SortSql(
                "e.created_at ASC, e.id ASC",
                "(e.created_at > :afterTime "
                        + "OR (e.created_at = :afterTime AND e.id > :afterId))");
        case DESC -> new SortSql(
                "e.created_at DESC, e.id DESC",
                "(e.created_at < :afterTime "
                        + "OR (e.created_at = :afterTime AND e.id < :afterId))");
    };
}
```

All fragments are server-defined. Timestamps, IDs, tenant, filters, and page limits are still validated and bound per contract, never concatenated from raw requests.

Add the continuation predicate only when a valid cursor/position is present. In every branch, keep mandatory scope predicates intact.

### 6.2. Tiebreaker direction must be defined

The example chooses `id` in the same direction as the primary field. A design may choose mixed-direction tuples, provided the comparator and cursor predicate match that exact tuple.

Do not flip `ORDER BY` to `DESC` while still using the `ASC` continuation comparison. Results can duplicate, skip, or move in the wrong direction.

### 6.3. Scope must not depend on direction

Queries still require tenant, owner/grant, and field policies just like any other query. Do not let a `DESC` branch use a different repository missing filters or let a reverse branch enable an admin mode.

Direction only selects ordering within the permitted set. Counts, facets, and metadata must not turn global in another sort direction either.

### 6.4. Query builders/ORMs do not replace field policies

A builder API can help construct safe sort structures, but still needs constraints on which fields, relations, and options clients may choose.

Do not infer that because `direction` is an enum, arbitrary property paths or expressions can be accepted. Map only choices approved by the endpoint and current permissions.

## 7. Nulls, collation, and multi-field sorts

### 7.1. ASC/DESC does not define null placement

Datastores can have differing defaults for nulls. If nullable fields are supported, the contract must state where nulls sit and how cursors handle nulls.

Do not let clients slip `NULLS FIRST`, `NULLS LAST`, or other syntax into the direction string. To support it, use a separate validated/mapped structural option.

### 7.2. Collation and domain order are separate concerns

Text sorting can depend on collation, accents, casing, and storage format. Changing direction does not fix inconsistencies between client, DB, and cursor comparators.

For business statuses/priorities, dedicated server-side order mappings may be needed. Do not assume alphabetical order is the business-required order.

For multi-currency money, define sorting semantics instead of comparing numbers across different units as one quantity.

### 7.3. Multi-sort requires per-element validation

If supporting a list of fields, each element needs a valid field and direction, clear priority order, and a bound on element count.

Specify rules for duplicate fields, missing directions, and appended tiebreakers. Do not accept an arbitrary `sort` string and pass it whole to the engine simply because the first token was checked.

### 7.4. Reversing a single page is not sorting the whole set in reverse

Fetching the 25 newest records and reversing the array is not the same as querying the 25 oldest records. It only reverses the display order of the selected window.

Page reversal may fit a carefully designed backward-paging feature, but does not substitute for the corresponding query and continuation of a new global sort.

## 8. Cursors and cross-page stability

### 8.1. Cursors must bind to the sort tuple

A cursor may need to reference:

```text
sort field + direction + tiebreaker/null policy
+ last position + filter fingerprint
+ tenant/permission context or appropriate binding
+ snapshot/version if the contract provides that guarantee
```

Do not use an `ASC` cursor with a `DESC` query as if the two positions were equivalent. On mismatch, return the contract outcome rather than silently restarting or traversing the wrong slice of data.

### 8.2. Defaults with cursors must be designed clearly

One option is applying default `DESC` on every page when direction is absent, then requiring the parsed tuple to match the cursor. In that case, server-generated next links must include `direction=ASC` if page one chose `ASC`; omitting it can trigger a legitimate contract mismatch.

Another option is taking the tuple from the verified cursor when the parameter is absent, and checking consistency only when the client sends `direction`. This approach requires the parser/planner to preserve the distinction between absent and explicit values.

Do not let two layers apply conflicting rules. Choosing defaults in parser examples must be placed properly within the real pagination contract.

### 8.3. Cursor signatures do not grant read permission

An integrity-protected cursor still must satisfy scope and current conditions. Do not use stale tenant, role, or field permissions inside a cursor to unlock revoked access.

Changing `direction` to a valid value must not make a cursor with an invalid binding usable either.

### 8.4. Tiebreakers do not freeze mutating data

Deterministic ordering supports paging over a stable set, yet inserts, deletes, or sort-field updates between requests can still shift positions.

Clarify whether pagination is live or snapshot-based. Do not promise zero duplicates/omissions under concurrent updates merely because `id` was added to `ORDER BY`.

If a workflow needs a fixed selection set for later execution, use an appropriate snapshot/selection mechanism and re-check action permissions at execution time.

## 9. Caching, field permissions, and business impact

### 9.1. Cache keys must capture effective direction

Caching only by keyword/filter while omitting field or direction can serve a `DESC` page to an `ASC` request. That corrupts results and continuations even within the same tenant.

Use canonical values such as `ASC`/`DESC` to avoid duplicate entries differing only in case treated as equivalent by contract. Tenant, permission scope, projection, cursor, page size, and relevant factors remain necessary per cache design.

### 9.2. Unreturned fields can still be inferred via order

Omitting a field from the response while permitting sorting by it can reveal relative ordering or assist inference alongside other filters. Sort permission must be evaluated together with data policy.

A grammatically valid direction does not legitimize sorting on private attributes. Nor should query roles unlock fields the actor cannot currently select.

### 9.3. Search order does not dictate execution priority

Users may switch `ASC`/`DESC` to browse requests. That does not authorize altering payout priority, approvals, or obligation processing to an order favorable to them.

If the product allows selecting execution order, that is a command capability requiring explicit policy. Do not let a read sort accidentally overwrite priority or be interpreted by batch workers as a mandatory priority rule.

### 9.4. Sort results do not replace command authorization

The top item on a list may still be unapprovable by the actor or have changed basis before the user clicks an action. Commands must re-verify permissions, state, and version.

Do not use an item's appearance on a sorted page as proof of authorization to modify it.

## 10. Cost limits and error behavior

### 10.1. Two valid directions can still have different execution costs

Index utilization, sorting, and paging depend on the datastore and query plan. Do not assume all sort fields are cheap just because direction has two values.

Bound page sizes, sort field counts, relation depth, ranges, and resource-heavy options. Evaluate representative data and actual plans when adding new sorts.

### 10.2. Do not fall back to a broader path when direction is invalid

An invalid direction must not cause the repository to drop `ORDER BY`, drop pagination, or run a global query. When the contract rejects it, fail before unnecessary work.

If a system intentionally keeps a compatibility fallback, document it clearly and retain all scopes/budgets. Do not use undocumented fallbacks to mask input errors.

### 10.3. Stable errors without leaking internal structure

Return `400` with codes like `INVALID_SORT_DIRECTION`, `DUPLICATE_SORT_DIRECTION`, or cursor errors per contract. Do not return SQL statements, stack traces, or a full list of private system fields.

Supported field information in responses should match the endpoint and caller permissions. Do not turn sort errors into a sensitive-schema discovery API.

### 10.4. Bounded auditing and logging

Record canonical direction, selected field, error code, tenant/actor, and correlation ID as needed. Bound logged raw input to avoid huge logs or structure-forging strings.

A bad sort request may be a client bug or stale alias rather than proof of malicious intent. Observation does not replace validation and must not let requests proceed if mandatory checks fail.

## 11. Testing sort direction validation

| Scenario | Expectation per sample contract |
| --- | --- |
| Missing direction | Uses correct default consistent with cursor contract |
| Permitted `ASC`, `DESC`, and ASCII case variants | Normalized properly to enum |
| Empty, explicit null, whitespace, accents, or numbers | Rejected, never silently defaulted |
| Unsupported alias or misspelled token | Not guessed or accepted by prefix |
| Very long string or non-alphabet characters | Blocked before expensive transforms or queries |
| Direction with extra sort syntax | Never enters query structure as raw string |
| Duplicate `direction` parameter, even identical values | Handled per duplicate rule, no silent first/last-wins |
| Environment locale changes | Grammar/canonical direction unchanged outside contract |
| Valid direction with field outside allowlist/permissions | Does not sort by forbidden field |
| `ASC`/`DESC` with multiple tied field values | Tiebreaker and continuation match tuple |
| `ASC` cursor used with `DESC` or mismatched binding | Does not continue under wrong interpretation |
| Absent parameter on subsequent page | Follows documented default/cursor choice |
| New nullable field or multi-sort | Null policy and each direction fully tested |
| Cache holds opposite-direction page | Does not serve wrong order or next cursor |
| Changing direction across tenant/owner queries | Scope and field permissions never skipped |
| Sending read sort requests | Does not alter priority, owner, approval, or business operations |
| Valid flows in both directions | Returns right order, not blocked indiscriminately |

### 11.1. Check ordering and dataset, not just status codes

On a stable dataset, compare order against the defined comparator and traverse multiple pages to verify tiebreakers/continuations. Returned IDs must match the authorized set per query contract.

Do not test only a single record or completely distinct field values; include multiple records sharing `createdAt` with distinct IDs to catch equality-branch bugs.

### 11.2. Test through the parser and real repository

Send duplicate parameters and boundary representations through the HTTP stack. Unit tests receiving pre-built enums do not prove raw inputs are validated properly.

Integration tests should confirm valid choices produce correct results from the real query source, and invalid inputs never reach expensive search paths or out-of-allowlist structures. Tests need not assert exact SQL strings if behavior can be proven directly.

### 11.3. Separate stable datasets from mutating data

Verify both directions on fixed data first, then test inserts/updates/deletes between pages to confirm published live/snapshot semantics.

Do not treat every order shift under new data as a validation bug. Nor use data volatility as an excuse to accept cursor loops or dropped scopes.

### 11.4. Regression checks when expanding sorting

When adding fields, null policies, aliases, or multi-sort, update mappings, cursor bindings, cache keys, field authorizations, and corresponding tests.

Do not simply add an option to the UI and let a generic binder expose everything underneath. Maintain the contract end to end from parser to query and response.

## 12. Design self-review

Before accepting direction from clients, answer:

1. Are grammar, normalization, and defaults clearly published?
2. How are absence, emptiness, duplicates, aliases, and conflicting sources distinguished?
3. Is any raw direction still used after enum parsing?
4. Do sort fields have allowlists and dedicated permissions, or is only direction protected?
5. Are keywords/order fragments and continuation operators fixed by the server?
6. Do tiebreakers, null policies, and multi-sorts align semantically with cursors?
7. Do absent or changed directions on subsequent pages have deterministic outcomes?
8. Do caches include canonical field/direction along with scope and required conditions?
9. Can changing display order accidentally alter business execution priority or authority?
10. Do tests prove correct order, correct scope, and absence of unintended mutations?

Proper sort direction validation transforms an untrusted string into a small, semantically clear choice used consistently. That choice controls only permitted ordering; it must never become authority to alter query structure, visible data, or business actions.
