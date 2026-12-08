# Search wildcard limits: bounding wildcards to protect business search

## 1. Lesson objectives

In the **Search Rules** chapter of the **Business Logic Security** module (service code: `SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`), **search wildcard limits** are rules governing how callers may use wildcard characters and search modes capable of expanding the result set.

Wildcards can serve legitimate needs such as searching by a record-code prefix. However, an overly broad or expensive query can enable bulk data harvesting, object enumeration, search resource exhaustion, or denial of service to other business functions.

The goal is not to block every special character. You must define the API syntax, literal representation, permitted modes, scope, cost, and how results are returned.

After this lesson, you will be able to:

- Distinguish wildcards, literals, prefixes, substrings, and search expressions.
- Understand why parameter binding alone does not eliminate wildcard semantics.
- Design search modes and per-field/per-permission limits instead of executing raw patterns.
- Preserve tenant, object scope, counts, and pagination under broad queries.
- Enforce execution cost limits beyond simple page size or rate limits.
- Test both data exposure and resource-intensive query behavior.

## 2. Wildcards do not mean the same thing across layers

| Context | Potential examples | What must be defined |
|---|---|---|
| SQL LIKE patterns | `%` and `_` | Which characters are wildcards, and how escaping is configured |
| Glob or search API syntax | `*` or `?` | Which forms and positions the API actually supports |
| `PREFIX` mode | Term is the leading portion to match | Whether the caller sends a literal or appends wildcards |
| `CONTAINS` mode | Match a string appearing anywhere inside | Which fields, permissions, and execution budgets are granted |
| Regex | A separate pattern language | Must not be treated as a simple wildcard |
| Full-text queries | Engine-specific tokens/operators | Needs a dedicated contract; never forward raw input across languages |

Not every `*` in JSON or `%` in data is a wildcard. Meaning arises from the parser and the query constructed by the backend.

A product code genuinely containing `_` or `%` needs a proper way to be searched literally, rather than being banned merely because it collides with an engine symbol.

### 2.1. Three distinct matching modes

~~~text
EXACT:
  matches the exact value per the normalization/comparison contract.

PREFIX:
  matches values starting with the supplied literal.

CONTAINS:
  matches the literal appearing at any position.
~~~

`PREFIX` and `CONTAINS` should not be collapsed into "just wrap the input in wildcard symbols." They have different result sets and different cost profiles.

### 2.2. Raw wildcards can match far more than the caller intends

If input is placed directly into a pattern:

~~~text
long, specific prefix
    → likely a small set.

pattern consisting mostly of wildcards
    → can match most of the dataset within scope.
~~~

Leading or middle wildcards can force an engine to perform much more work than a well-supported prefix search. Exact cost depends on the engine, indexes, data, and query plan; there is no single universal performance rule for every backend.

## 3. Threats to business logic

| Behavior | Risk |
|---|---|
| Sending patterns matching nearly every record | Harvesting data far more broadly than intended by quick lookup |
| Probing many short prefixes | Incrementally enumerating customer/record directories |
| Combining wildcards with counts/facets | Inferring existence, distributions, or unauthorized counts |
| Repeating expensive patterns concurrently | Saturating shared workers, connections, or search resources |
| Stepping through cursors indefinitely to bypass page caps | Turning interactive search into an ungranted export |
| Switching from field-specific search to all fields | Exposing or probing sensitive fields outside the contract |
| Dropping scope when the pattern is empty | Querying across an entire tenant or platform unintentionally |
| Retrying variants after timeouts | Old work continues running while new work piles up |

A wildcard does not by itself break a tenant condition in a properly structured query. For example, `tenant=A AND field LIKE pattern` still preserves boundary A.

Risk arises when the application lacks scope, drops conditions, allows overly broad extraction within a large scope, or fails to protect resources against permitted yet overly expensive queries.

### 3.1. Authorization must still apply to every search

An actor permitted to `READ` certain records is not implicitly allowed to search across all records and filter afterward.

Search requires the same tenant, object/field scope, and disclosure policy as other read paths. That applies to lists, counts, autocomplete, facets, snippets, and exports alike.

Good wildcard limits cannot compensate for a query missing object-level authorization.

### 3.2. Small queries are not guaranteed to have small costs

A short pattern can expand vastly. Conversely, a long string can still carry wildcards in positions that make the query expensive.

Input length caps must be paired with query type, field, selectivity, and execution budgets. Do not just put `maxlength` on an input box and consider the job done.

## 4. Choose an explicit search contract

A controllable design might use:

~~~json
{
  "field": "REQUEST_CODE",
  "mode": "PREFIX",
  "term": "REQ-2026",
  "pageSize": 20
}
~~~

In this mode, `term` is a literal prefix. The server constructs the appropriate query; the client does not need to send `%` or `*` to request prefix matching.

### 4.1. Fields carry different authority

| Input/condition | Role |
|---|---|
| `field` | Choice from server-permitted fields |
| `mode` | Choice from modes permitted for the actor/field |
| `term` | Literal data or pattern with a published grammar |
| `pageSize` | Desired size within server limits |
| Effective tenant/scope | Sourced from verified authorization context |
| Deadline/cost/concurrency budget | Established by the server |
| Sort/facet/total options | Allowed only with an explicit contract and permission |

Never accept `allowedFields` or `unrestricted=true` from the client as authority to broaden queries.

### 4.2. Blank search and "list all" are two distinct actions

A missing, empty, or whitespace-only term must not automatically become a match-all pattern.

If the product needs a browse screen or default list, define a dedicated endpoint/action, scope, and limits. Offering a curated list of public suggestions also does not justify running wildcards over private data.

Never use a "when the query isn't understood, search everything" fallback just to keep the UI populated.

## 5. Limits by field, mode, and permission

An illustrative policy:

| Field | Supported modes | Sample conditions |
|---|---|---|
| `REQUEST_CODE` | `EXACT`, `PREFIX` | Prefix has at least 6 valid literal code points; proper record scope |
| `PRODUCT_CODE` | `EXACT`, `PREFIX` | Minimum 3-code-point prefix; permitted product set |
| `CUSTOMER_NAME` | `EXACT`, controlled `PREFIX` | Customer search permission; narrow scope; minimum prefix per name/language policy |
| `DESCRIPTION` | No raw wildcards in general API | If needed, use content search with dedicated contract/budget |
| `SENSITIVE_ACCOUNT_REFERENCE` | `EXACT` with dedicated permission | No `PREFIX`/`CONTAINS` by default |
| `INTERNAL_AUDIT_CONTENT` | Not searchable via this public API | Investigation capability with dedicated permission and scope if granted |

The numbers are examples, not universal safety thresholds. Valid short codes can still be searched using `EXACT`.

### 5.1. Minimum length must measure the true literal

If a wildcard syntax permits a trailing `*`, do not count `*` toward the specific character count.

When escaping for a backend, do not measure the escaped string since it is longer than the literal data.

For example, a literal containing one `%` character may become two characters in the escaped pattern. That does not turn it into a real two-character prefix.

Counting conventions must be explicit: bytes, code units, code points, or another unit. Never use `String.length` and describe it as user-perceived characters when the two concepts differ.

### 5.2. Avoid a single mechanical threshold across all languages/fields

A prefix threshold suited to record codes may not fit short personal names.

Designs can combine `EXACT` mode, extra scope constraints, alternate fields, or a controlled search flow rather than forcing users to pad wildcards to meet length limits.

A sufficiently long prefix threshold also does not guarantee a small result set. Data distribution, indexing, and effective scope must still be evaluated.

### 5.3. Broad roles do not remove all cost limits

Operators allowed to view broad datasets may require broader queries. That capability should come with its own contract for fields, timing, concurrency, and exports—not a flag disabling all limits.

Data access permissions and resource consumption permissions are related dimensions, not identical ones.

## 6. If legacy wildcard syntax must be supported

A system migrating from a legacy UI may need to accept:

~~~text
ABC*
~~~

A restricted grammar can specify:

~~~text
Allow at most one trailing *.
Everything before * must be a valid literal prefix.
No leading or middle wildcards.
No wildcard-only patterns.
No other operators, regexes, or field expressions.
~~~

Forms like `*ABC`, `A*BC`, or `**` are rejected under this contract.

### 6.1. Parse into intent; never forward raw patterns to the engine

~~~text
ABC*
    → SearchMode.PREFIX, literal=ABC
    → same policy/compiler as explicit PREFIX mode.
~~~

Never convert `*` into a regex or native query string and execute it directly.

If users need to search for a literal `*`, provide an explicit literal mode or a clearly specified escaping mechanism. Avoid inventing multiple ambiguous escaping layers across UI and backend.

### 6.2. Engine characters are not automatically API operators

If the API grammar supports only a trailing `*`, `%` or `_` do not become wildcards simply because the backend uses `LIKE`.

They must be treated as literals whenever the contract permits that data. If a field has a stricter grammar disallowing those characters, reject them as field validation errors rather than accidentally executing an expanded query.

Similarly, colons, parentheses, or boolean keywords should not be passed into a search DSL as commands when the API expects literals.

### 6.3. Normalization and parsing must share one contract

Specify clearly which normalization applies to each field and before which step.

Never validate a pattern in one form and let a later layer normalize it into a new operator. Never re-normalize after escaping in a way that alters character meaning.

Duplicate or conflicting input sources across query string and body must be decoded consistently so the validator never sees one term while the search engine executes another.

## 7. Parameter binding does not remove wildcard semantics

### 7.1. Two distinct goals

Parameter binding protects how a value is placed into a statement so it is not treated as SQL syntax when used properly.

With `LIKE`, however, pattern characters inside the bound value itself retain pattern semantics unless handled.

~~~sql
WHERE request_code LIKE :pattern
~~~

If `:pattern` contains a broad-matching wildcard, the query can still match broadly without any SQL injection.

Both parameter binding and contract-compliant pattern construction are required.

### 7.2. Example using an explicit escape character

This conceptual example selects `!` as the escape character:

~~~sql
SELECT r.request_id, r.request_code
FROM purchase_request r
WHERE r.tenant_id = :verified_tenant_id
  AND r.branch_id IN (:authorized_branch_ids)
  AND r.request_code LIKE :pattern ESCAPE '!';
~~~

Exact syntax, collation, and runtime behavior must be confirmed on the chosen backend. Values are bound; fields/columns come from server-permitted mappings.

This is not a complete query for every policy. Other scopes and projections must still apply as needed.

### 7.3. Escape the literal before appending the server-owned wildcard

~~~java
String escapeLikeLiteral(String literal) {
    return literal
            .replace("!", "!!")
            .replace("%", "!%")
            .replace("_", "!_");
}

String prefixPattern(String literal) {
    return escapeLikeLiteral(literal) + "%";
}
~~~

Order matters: escape the original `!` character before inserting `!` escapes for `%` and `_`.

For example, the literal `A_10%` becomes:

~~~text
escaped literal: A!_10!%
prefix pattern:  A!_10!%%
~~~

In this illustrative SQL contract, the trailing `%` appended by the server is the prefix wildcard; the `%` from the original data is escaped.

Never add `%` to both ends if the API permits only `PREFIX`.

### 7.4. Identifiers are not value parameters

The client chooses a field from an allowed enum or registry. The server maps it to a known column or query component.

Never concatenate a client's raw `fieldName` into SQL or a DSL and assume binding `:pattern` protects the entire query.

Sort fields, directions, facets, and operators must follow equivalent contracts.

## 8. Java illustration of a compiler for EXACT/PREFIX

This code is an outline using hypothetical types, not a standalone search application. The decoder has already bounded size and validated required fields prior to this step.

~~~java
CompiledSearch compile(
        VerifiedSearchContext context,
        SearchCommand command) {

    var field = fields.requireAllowed(
            context, command.field());
    var rule = searchRules.requireFor(
            context, field, command.mode());

    var literal = normalizers.forField(field)
            .normalize(command.term());

    terms.requireNonEmpty(literal);
    terms.requireWithinLength(literal, rule.maxTermLength());

    if (command.mode() == PREFIX) {
        int literalLength = literal.codePointCount(
                0, literal.length());
        terms.requireMinimumPrefix(
                literalLength, rule.minimumPrefixLength());
    }

    int pageSize = pages.requireAllowedSize(
            command.pageSize(), rule.maxPageSize());

    String boundValue = switch (command.mode()) {
        case EXACT -> literal;
        case PREFIX -> escapeLikeLiteral(literal) + "%";
    };

    return new CompiledSearch(
            field.serverColumn(),
            command.mode(),
            boundValue,
            pageSize,
            context.authorizedScope(),
            budgets.assign(context, rule));
}
~~~

The compiler must preserve the distinction: `EXACT` uses contract-compliant equality comparison, while `PREFIX` uses a properly escaped pattern. Never take the `EXACT` `boundValue` and feed it into `LIKE` unintentionally.

`SearchCommand` does not contain `unrestricted`, `allowedTenantIds`, or raw SQL. `VerifiedSearchContext` comes from a verified authorization source.

This code protects query structure and semantics at one layer only. Execution budgets, actual scope enforcement, and response disclosure still require implementation.

## 9. Scope must exist in the actual query

### 9.1. Broad patterns must not drop tenant/object scope

A logical query must preserve the form:

~~~text
mandatory tenant boundary
AND authorized object scope
AND allowed field/mode predicate
AND accepted client filters
~~~

Never drop scope when:

- The term is empty or fails to parse.
- The list of permitted branches/projects is empty.
- A query builder produces no predicate.
- The backend reports an unsupported pattern.
- The caller requests a wildcard across all fields.

An empty scope set must produce an empty result or denial per contract, never "no filter."

### 9.2. OR conditions must preserve boundaries

If an API allows searching across multiple permitted fields, maintain explicit logical grouping:

~~~text
tenant/scope AND (field-A predicate OR field-B predicate)
~~~

Never let an `OR` branch escape the tenant boundary or touch a field the caller is not allowed to search.

Writing the tenant condition first in a query does not automatically guarantee the engine executes it first for performance. Both logical correctness and actual query plans/backend behavior must be verified.

### 9.3. Do not merely filter rows after the engine computes metadata

One pattern that leaks data:

~~~text
Search engine searches over a broad set.
Engine returns totals, facets, snippets, or suggestions.
Application strips unauthorized rows.
Application still returns metadata from the broad set.
~~~

Hidden rows can still have their existence or classifications leaked by totals or facets.

Apply scope where queries are evaluated and verify results against current policy. Never return counts, highlights, or debug explanations broader than the permitted view.

### 9.4. Indexes with ACLs still require freshness management

A search index may hold tenant and ACL attributes, yet membership or ownership can change after indexing.

Define freshness commitments, update mechanisms, and verification at data disclosure time. If rechecking against an authoritative source is required, summaries and counts must also have a valid basis.

Do not claim immediate revocation merely because a document once had a `tenantId` field. Nor assume hiding a field from output suffices if callers can still search or filter on that field to probe values.

## 10. Multi-layered cost limits

### 10.1. Page size does not cap total work

Returning 20 rows may require scanning or ranking huge amounts of data. Exact counts, facets, sorting, or pattern expansion can cost far more than returning the rows.

Consider controls at each layer:

| Layer | Applicable limits |
|---|---|
| Decode | Request size, term size, and filter structure |
| Query semantics | Field/mode, wildcard position, minimum literal prefix |
| Complexity | Clause/filter counts, field expansion, supported operators |
| Execution | Deadlines/cancellation and available backend budgets |
| Concurrency | In-flight resource-consuming searches per actor/tenant |
| Output | Page size, total rows scanned, fields/snippets |
| Aggregates | Separate permissions and quotas for exact counts/facets/sorts |
| Exports | Dedicated jobs/actions with appropriate limits and auditing |

Specific measurement and enforcement capabilities depend on the backend. Never promise a single universal flag that blocks every expensive query.

### 10.2. Thresholds must reflect representative workloads

For instance, a max page size of 50 is merely a product choice. Test common prefixes, skewed data, large tenants, low-selectivity filters, and broad permissions.

A rare prefix can be fast while an equal-length prefix matches most of the dataset. Therefore, minimum length does not replace an execution budget.

Testing only on sample datasets with a few dozen rows easily misses issues when deployed against real-world data volumes.

### 10.3. Rate limits do not replace concurrency or cost limits

Two queries both counted as one request can have vastly different costs.

Track the authenticated principal/tenant and shared resources. IP can serve as an auxiliary signal, but not as the sole model for an application where multiple users share a network or multiple clients share one account.

Related endpoints such as search, count, autocomplete, and export need budgets aligned with the same business surface. Do not guard one endpoint while leaving an auxiliary endpoint able to run unbounded broad queries.

### 10.4. Client timeouts do not prove a query has stopped

The HTTP server may time out while the search engine or database keeps working.

Use proper cancellation/deadline mechanisms and verify that backend work actually stops or is bounded. Monitor lingering work after clients disconnect.

Do not release concurrency quotas just because the response ended while the expensive work continues. Connections and sessions must return to a safe state before reuse under actual runtime mechanics.

### 10.5. Output truncation must not misrepresent results

If the system returns partial results upon hitting a limit, the response must accurately reflect:

~~~text
partial/truncated per contract
actual number of disclosed rows
whether count is exact, estimated, or unavailable
whether continuation is supported
~~~

Never return `results=[]` as if there were no matches when the query was actually canceled or left incomplete.

Never set `hasMore=false` without basis. If a cursor is returned, continuation must remain subject to budgets and scope rather than bypassing initial query limits.

## 11. Pagination must not become a covert export

### 11.1. Limiting a single page does not bound an entire search session

If each page is small yet callers can fetch indefinitely and request exact totals on every page, interactive search can be abused as a broad export.

Depending on the product, you may need:

- Caps on total results or pagination depth per search.
- Search sessions/cursors bound to the query and budget.
- A separate export endpoint for large sets with corresponding permissions.
- Mechanisms to narrow queries that exceed the contract.

These limits do not replace object-level permissions; they add functional usage boundaries.

### 11.2. Cursors must be bound to the query and view

Cursors can bind tenant, actor/view scope, field, mode, normalized literal, sort, result version, and validity according to design.

Never allow a cursor from a specific query to swap in an empty term or broader pattern. Never serve one operator's cursor to another user without verifying permissions.

When permissions or queries no longer match, require restarting or reject per contract. Never fall back to browsing everything.

### 11.3. Broad-permission export paths must be explicitly granted

If the business needs to export all results within scope, that is a valid feature. It requires its own action, row/field scope, budgets, scheduling, and auditing.

Never enable leading wildcards or unlimited pagination for every user just to satisfy an operations reporting need.

## 12. Caches and errors must not broaden queries unintentionally

### 12.1. Caches preserve scope and semantics

Dependencies may include:

~~~text
tenant and view scope
actor/authorization sources if results depend on them
field, mode, and canonical literal
filters/sort/pagination
relevant permission, projection, and data versions
~~~

Never cache solely by term. The same prefix across two tenants or two users with different permissions can yield different results.

A cache hit does not waive revocation commitments. Caches also need capacity bounds; the number of distinct terms can grow very large.

### 12.2. Never cache errors as empty results

A timeout or unreachable authorization source does not mean matching data does not exist.

Storing such a failure as a successful empty search can mislead clients or prevent users from finding valid records. The contract must distinguish no match, blocked query, and dependency/execution failure.

### 12.3. Public errors should guide narrowing without leaking data

Illustrative codes:

~~~text
SEARCH_QUERY_INVALID
SEARCH_MODE_NOT_ALLOWED
SEARCH_QUERY_TOO_BROAD
SEARCH_BUDGET_EXCEEDED
SEARCH_CURSOR_NOT_USABLE
SEARCH_DEPENDENCY_UNAVAILABLE
~~~

Errors may inform callers that a prefix violates a field's published rule or ask for narrower scope. Avoid returning "your query matched 12,345 out-of-scope customer records" to explain why it was blocked.

Errors must terminate safely—never triggering a simpler yet broader query, nor forwarding the raw pattern to a fallback engine.

## 13. Testing wildcards against contracts and real backends

### 13.1. Fixtures separating literals from patterns

Prepare illustrative product codes:

~~~text
P1: A_10%X, readable by actor.
P2: AB10ZX, same tenant and readable by actor.
P3: A_10%Z, different tenant.
P4: A_10%Y, same tenant but outside object scope.
~~~

If the field permits these characters, a `PREFIX` search with literal `A_10%` must match only values genuinely starting with that literal within scope, such as P1.

P2 detects whether `_` and `%` are misinterpreted as wildcards. P3/P4 detect missing tenant or object scope.

Do not just unit-test a `replace` function and assume the engine shares the exact semantics. Verify escaping configuration, parameter binding, and actual query execution against the target backend.

### 13.2. Scenario matrix

| Scenario | What to verify |
|---|---|
| `EXACT` with valid short code | Not wrongly subjected to `PREFIX` minimum length |
| `PREFIX` just below threshold | Blocked before business query per policy |
| `PREFIX` meets threshold but matches too commonly | Execution budget still enforced |
| Literal containing `%`, `_`, or escape character | Not expanded beyond literal meaning |
| Typed `PREFIX` containing a real `*` if allowed by field | Not converted into raw wildcard syntax of another API |
| Legacy wildcard-only query | Blocked per grammar |
| Legacy leading, middle, or repeated wildcard | Never reaches engine as an arbitrary pattern |
| Disallowed field/mode | Does not fall back to all-fields or `CONTAINS` |
| Missing/empty/whitespace term | Does not become match-all outside contract |
| Overly long term or too many filters | Rejected early without unnecessary query allocation/compilation |
| Input changing meaning after normalization | Validator and compiler use identical representation |
| Empty branch/project scope | Does not drop filter and return all data |
| Multi-field `OR` pattern | Branches remain inside tenant/scope and permitted fields |
| Rows filtered while totals/facets remain broad | Tests catch out-of-scope metadata |
| Search index has stale permissions | Outputs/counts honor freshness commitment without preserving indefinite access |
| Small page yet expensive query | Page size is not treated as proof of low cost |
| HTTP timeout or client disconnect | Backend work canceled/bounded by design, not just early response |
| Aborted/truncated query | Does not report no match or `hasMore=false` without basis |
| Cursor swaps term/field/tenant | Does not broaden query or scope outside contract |
| Cache from another actor/tenant | Does not return cross-scope data |
| Dependency/query failure | Not cached as a successful empty search |
| Autocomplete/count/legacy APIs | Do not become bypasses around primary limits |
| Broad wildcard export | Requires proper action, field scope, and export budget |

### 13.3. Verify no backend calls for early-rejected queries

Grammar errors, unsupported modes, or policy-violating prefixes can be rejected prior to data queries.

Tests should confirm no fallback branch still calls the backend with an empty or broader pattern.

However, a mock verifying the repository was not called proves only the early rejection branch. It does not replace performance and authorization testing for allowed queries.

### 13.4. End-to-end literal testing

With fixtures P1–P4:

~~~text
Input:
  field = PRODUCT_CODE
  mode = PREFIX
  term = A_10%

Expected:
  Only records matching the exact literal prefix and scope are disclosed.
  No P2 from wildcard semantics.
  No P3/P4 from tenant/object scope.
  Counts/snippets/cursors do not leak P3/P4.
~~~

Include a case where the escape character actually appears in data to catch misordered escaping or double escaping.

If the backend/collation has custom comparison rules, expected results must match the defined field contract rather than assumptions from a different engine.

### 13.5. Cost testing with representative data

Prepare datasets featuring:

- Rare prefixes and very common prefixes of identical length.
- Small and large tenants.
- Skewed name/code distributions.
- Selective and non-selective filters.
- Queries with sorting/counts/facets across supported permissions.
- Multiple valid requests running concurrently.

Measure metrics exposed by the backend, such as latency, resource consumption, active job counts, or pattern expansion. Acceptance criteria must align with system budgets rather than a universal millisecond threshold.

Verify that deadline/cancellation mechanisms actually halt or bound backend work. Throwing a timeout in an HTTP handler does not prove the underlying query stopped.

### 13.6. Testing pagination and related quotas

A multi-page traversal must preserve the canonical query, tenant, permissions, and session-wide caps if defined by the contract.

Attempt reusing cursors with different literals, modes, sort orders, and actors. The server must never silently continue across a broader set.

Verify search, autocomplete, count, and export paths so none provide a less-controlled avenue for the same bulk extraction goal.

If valid default browse/suggestion lists exist, verify they draw from a dedicated set/scope rather than running wildcards over all data when `q` is empty.

## 14. Practical case: limit 20 still leaks data and exhausts resources

A UI advertises "search by code prefix" with a max page size of 20. Meanwhile, the backend constructs:

~~~text
pattern = "%" + clientTerm + "%"
~~~

and only filters unauthorized rows after the engine returns the total.

A caller sends a term that carries wildcard meaning to the backend. Multiple flaws appear together:

1. The API does not specify whether `term` is a literal or a pattern.
2. The backend executes `CONTAINS` even though the UI describes `PREFIX`.
3. Pattern characters in the input are mishandled.
4. Small page size does not constrain the work of computing the total.
5. Broad counts are returned after rows are filtered.
6. Timeouts cause clients to retry while old queries keep running.

A proper design:

~~~text
Field/mode permitted by the server.
Literal normalized and validated per policy.
Query compiler escapes per engine and adds only permitted operators.
Tenant/object scope sits inside the actual query.
Counts/outputs remain strictly within granted scope.
Execution/concurrency budgets are enforced.
Errors never convert into broader queries or false no-match responses.
~~~

Simply adding a "no `%` allowed" check does not fix the whole problem. Legitimate data may require literal `%` searches, while other APIs may use different wildcards or expensive modes even with zero symbols.

### 14.1. Search limits do not promise to prevent all legitimate data copying

If an actor is granted permission to read many objects, they have legitimate access paths. Wildcard limits protect search contracts, cost, and bulk harvesting surfaces, without replacing data-access policy.

Combine row/field scope, export actions, quotas, and audits as needed. Never claim a prefix threshold alone stops every form of enumeration.

## 15. Audit and operational signals

Useful information to capture:

~~~text
actor/tenant and search action
accepted field/mode
canonical query shape as needed
relevant scope/permission version
page/cursor or search session
cost class, deadline, and execution outcome
disclosed row count, count basis, and partial flag
reason code when a query is blocked
~~~

Terms may contain names, account numbers, or sensitive data. Never log every raw query or raw token verbatim by default.

Hashing a short prefix does not automatically anonymize it. Select minimal monitoring fields, protect log access, and set retention periods.

Patterns worth watching include sequences of short prefixes, repeated blocked queries, high concurrency, lingering work after timeouts, or shifting to count/autocomplete when main search is throttled.

Signals must be interpreted in business context. Someone looking up many codes may be doing legitimate work; the aim is detecting out-of-contract use and calibrating limits with evidence.

Never make every raw term or `resourceId` an unbounded metric label.

## 16. Wildcard limits specification template

~~~text
Action and searchable field set:
Supported modes per field/actor:
Whether term is literal or pattern:
Wildcard/escape grammar if any:
Normalization and literal prefix counting method:

Missing/empty/whitespace handling and exact short codes:
Minimum/maximum term, operator/clause/field limits:
Compiler and backend parameter binding:
Tenant, row/field scope, and ACL freshness:

Page size, total results/pagination depth:
Granted counts/facets/sorts/snippets:
Execution deadlines, cancellation, and concurrency budgets:
Caching, cursors, and exports:
Partial/truncated/no-match/error behavior:

Auditing, sensitive data handling, and representative tests:
Corresponding autocomplete/count/legacy paths:
~~~

## 17. Self-check questions

1. Does the API treat `term` as a literal or native pattern, and is that clear to clients?
2. What does parameter binding protect against, and which wildcard semantics does it leave intact?
3. Is minimum prefix measured on the literal before or after escaping/adding operators?
4. Why can a small page size still produce an expensive query?
5. Do empty terms or empty scopes cause the query builder to drop filters?
6. Do totals, facets, snippets, and suggestions enforce the exact same permissions as rows?
7. Does the backend query actually halt when the HTTP handler times out?
8. Can cursors or exports bypass interactive search limit contracts?
9. Which tests distinguish a genuine `%`/`_` character in data from a wildcard?
10. Are thresholds calibrated to specific fields, languages, and data distributions, or just one generic number?

The guiding principle is that **callers choose a search intent within the contract, while the server decides execution syntax, scope, and permitted budgets**. Wildcards, pagination, and auxiliary paths must all remain inside that boundary.
