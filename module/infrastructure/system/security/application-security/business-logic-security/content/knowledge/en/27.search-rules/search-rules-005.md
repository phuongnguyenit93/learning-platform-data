# Search sensitive fields: controlling search over sensitive fields

In the **Search Rules** chapter, protecting sensitive fields is not just omitting them from the JSON response. If a field is still used for keyword matching, filtering, sorting, or generating suggestions, callers can infer information even without ever receiving the field's raw value.

In the Business Logic Security module, search must enforce permissions by object, tenant, field, and business purpose. Finding a result does not by itself prove the caller is authorized to edit a payee bank account, verify an identity, or execute the next workflow step on that object.

This lesson uses supplier search as its example. Procurement staff may search by display name and code within their assigned scope; looking up by payee bank account or investigation data requires separate policies and flows.

After this lesson, you will be able to:

- Distinguish permission to read a field from permission to use that field as a search condition.
- Identify leakage through hits, counts, sorting, ranking, highlights, and suggestions.
- Design a general search API with an explicit set of permitted fields.
- Design sensitive lookups with appropriate scope, purpose, and limits.
- Test indexes, caches, and metadata so they do not open an unauthorized read path.

## 1. Withholding a field can still leak that field's information

Suppose the response returns only:

```json
{
  "items": [
    {
      "id": "supplier-17",
      "displayCode": "SUP-017",
      "displayName": "Nhà cung cấp thử nghiệm"
    }
  ],
  "totalCount": 1
}
```

The caller sends:

```http
GET /suppliers?bankAccountNumber=000012340000
```

If the API uses that parameter to search against bank account numbers, the supplier's appearance confirms a link between the object and the queried value. Stripping `bankAccountNumber` from the response does not erase the information the match disclosed.

Similarly, a word appearing solely in an investigation note can cause a supplier to show up as a full-text search hit. The caller learns that the object is associated with that word even though the note itself is never returned.

The question to ask is:

> Which attributes is the caller permitted to use to discover, confirm, or infer information about objects in the search set?

This is a dedicated authorization decision, not merely a serializer configuration.

## 2. Separate the permissions associated with a field

| Permission type | Question | Example |
| --- | --- | --- |
| Read value | Allowed to receive the field's contents? | Read full payee bank account |
| Match lookup | Allowed to ask which object holds this value? | Exact lookup for a bank account |
| Range or condition filter | Allowed to use the field to narrow the set? | Filter risk score above a threshold |
| Sort or rank | Allowed to let the field affect ordering? | Sort by internal risk score |
| Aggregate | Allowed to count, group, or summarize by the field? | Count suppliers by investigation status |
| Suggest or excerpt | Allowed to feed the field's values or terms into auxiliary features? | Autocomplete or highlights from notes |

Someone allowed to read a value when opening a specific record is not automatically allowed to run reverse lookups across the entire organization. Permission to discover a set of objects can be broader than permission to view pre-assigned records.

Conversely, a workflow may allow an exact lookup while returning only minimal results rather than the full value. That must be intentionally defined along with scope, purpose, and usage limits.

Never infer all of the permissions above from a single `canViewSupplier` flag or a generic employee role.

## 3. Classify data and search needs

For suppliers, an illustrative policy could be:

| Field | General search | Sensitive flow |
| --- | --- | --- |
| `displayCode` | Per contract, within permitted tenant and scope | No extra permission needed solely because it is a code |
| `displayName` | Text search via supported mechanism | Still scoped data, not public by default |
| `status` | Permitted status filter | Not used to infer an unreadable internal investigation status |
| `contactEmail` | Only if business policy allows | May need dedicated rules on match type and scope |
| `bankAccountNumber` | Excluded from general search | Exact lookup within an authorized business workflow |
| `taxIdentifier` | Not automatically included in every query | Subject to specific permission and purpose |
| `internalRiskScore` | Not filterable or sortable by regular callers | Analyzed under specialized permissions |
| `investigationNote` | Excluded from general keywords, suggestions, and highlights | Controlled investigation flow if supported by product |

Classification must cover nested fields, aliases, and derived data. A `searchText` field concatenating name, email, bank account, and notes can still expose sensitive data even if the API does not accept the original field names.

Never assume all data present in an index is permitted for everyone to use. Indexes serve query execution; they do not define access policy on their own.

## 4. The authorized object set must wrap every search condition

General search must preserve the relation:

```text
results = objects within permitted tenant and scope
          INTERSECT search criteria over permitted fields
```

Do not use keywords to select data globally first and then attempt to strip out-of-scope hits. That approach easily lets counts, ranking, or suggestions reflect data removed in a later step.

Illustrative SQL when the caller is allowed to search across both name and code:

```sql
SELECT id, display_code, display_name, status
FROM supplier
WHERE tenant_id = :authorized_tenant_id
  AND department_id IN (:authorized_department_ids)
  AND (
       display_name LIKE :literal_pattern ESCAPE '!'
       OR display_code LIKE :literal_pattern ESCAPE '!'
  )
ORDER BY display_name, id
LIMIT :validated_limit;
```

Syntax and text comparison mechanisms must suit the database engine. Values are bound; patterns are built according to literal-search contracts, handling wildcard characters when they are not caller-controlled.

Prepared statements prevent mixing data into SQL syntax, yet do not by themselves restrict fields, tenants, or wildcard semantics. Field names and sort orders must also be mapped from permitted choices rather than concatenating raw input into query structure.

An empty department set must yield an empty result or an appropriate authorization error, never dropping the scope condition.

## 5. General search APIs need a narrow schema

Example:

```http
POST /suppliers/search
Content-Type: application/json

{
  "query": "thiết bị",
  "searchFields": ["DISPLAY_NAME", "DISPLAY_CODE"],
  "matchMode": "TEXT",
  "limit": 20
}
```

`searchFields` is a caller proposal, not a list the engine should trust immediately. In this example contract, only those two fields are usable in the general search flow; other fields are rejected before query execution.

Points to specify:

- Do not accept field-name wildcards like `*` without a dedicated safety contract for them.
- Do not accept raw query languages or arbitrary condition graphs merely because the backend supports them.
- Distinguish the set of searchable fields from the set of returned fields.
- Omitted fields must have an explicit server default; submitting an empty field set must not become search-all-fields.
- Bound query length, page size, sorting, filters, and expansion cost appropriately.

A pitfall to avoid is stripping all disallowed fields, seeing the remaining list is empty, and falling back to the engine's search-all-fields behavior. A forbidden request thereby turns into the broadest possible query.

Choosing `POST` helps avoid placing sensitive values in URLs, yet does not create security by itself: request bodies can still be captured by proxies, tracing, or application logs. Permissions and logging configurations must still be handled separately.

## 6. Java illustration: constructing a controlled general search plan

This snippet uses Java 16+ records. `VerifiedSearchScope` is built from server-side identity, membership, and policy; it is never bound from the request body. This is a general search plan, not an API for every kind of lookup.

```java
import java.util.Objects;
import java.util.Set;
import java.util.UUID;

enum SupplierSearchField {
    DISPLAY_NAME,
    DISPLAY_CODE,
    CONTACT_EMAIL,
    BANK_ACCOUNT_NUMBER,
    TAX_IDENTIFIER,
    INVESTIGATION_NOTE
}

enum MatchMode {
    TEXT, EXACT, PREFIX, FUZZY
}

record GeneralSearchInput(
        String query,
        Set<SupplierSearchField> searchFields,
        MatchMode matchMode,
        int limit) {
}

record VerifiedSearchScope(
        UUID tenantId,
        UUID principalId,
        Set<UUID> departmentIds,
        boolean maySearchSuppliers) {
}

record GeneralSearchPlan(
        UUID tenantId,
        UUID principalId,
        Set<UUID> departmentIds,
        String literalQuery,
        Set<SupplierSearchField> searchFields,
        int limit,
        boolean matchNone) {
}

final class SupplierSearchPolicy {
    private static final Set<SupplierSearchField> GENERAL_FIELDS = Set.of(
            SupplierSearchField.DISPLAY_NAME,
            SupplierSearchField.DISPLAY_CODE);

    private SupplierSearchPolicy() {
    }

    static GeneralSearchPlan planGeneral(
            VerifiedSearchScope scope, GeneralSearchInput input) {
        Objects.requireNonNull(scope);
        Objects.requireNonNull(input);
        require(scope.maySearchSuppliers(), "SEARCH_NOT_ALLOWED");

        UUID tenant = Objects.requireNonNull(scope.tenantId());
        UUID principal = Objects.requireNonNull(scope.principalId());
        Set<UUID> departments = Set.copyOf(scope.departmentIds());
        Set<SupplierSearchField> fields = Set.copyOf(input.searchFields());
        String query = Objects.requireNonNull(input.query()).strip();

        require(!query.isEmpty() && query.length() <= 120,
                "INVALID_QUERY_LENGTH");
        require(input.limit() >= 1 && input.limit() <= 50,
                "INVALID_SEARCH_LIMIT");
        require(input.matchMode() == MatchMode.TEXT,
                "UNSUPPORTED_GENERAL_MATCH_MODE");
        require(!fields.isEmpty() && GENERAL_FIELDS.containsAll(fields),
                "SEARCH_FIELD_NOT_ALLOWED");

        return new GeneralSearchPlan(tenant, principal, departments,
                query, fields, input.limit(), departments.isEmpty());
    }

    private static void require(boolean valid, String code) {
        if (!valid) {
            throw new SecurityException(code);
        }
    }
}
```

Character and item caps are contract examples and do not guarantee every query is cheap. The executor maps only approved fields to fixed query structures and must return empty results when `matchNone` is true.

`literalQuery` is text to match per contract, never syntax for the engine. A string like `bankAccountNumber:...` must not switch the target field set if the API does not support that language.

This example does not configure JSON parsing, wildcard escaping, collation, pagination, or rate limiting. Those must be implemented and tested at their respective layers. A record name does not prevent misuse if a controller lets clients supply `VerifiedSearchScope` or an executor drops conditions from the plan.

## 7. Full-text indexes must not silently widen field scope

An engine may support searching across multiple fields, a default field, or a composite field. Whenever new data is added to an index, check whether it inadvertently enters general queries.

For example, suppose `searchText` is built from:

```text
displayName + displayCode + bankAccountNumber + investigationNote
```

Even if the response returns only name and code, a query matching the note portion still leaks an association between the supplier and the keyword. Removing a field from returned data does not remove its effect on matching.

Points to review:

- The default fields that queries actually target.
- Aliases, derived fields, or content merged from other sources.
- Nested branches or expanded relationships included in search.
- Highlight and snippet configurations.
- Whether scoring, boosting, and explain output use sensitive data.
- Processes for adding fields or rebuilding indexes.

Never use approximate naming rules like "any field starting with `display` is searchable" if that could scoop up new private structures. Use semantic identifiers and server-controlled mappings.

If a flow does not need to search over sensitive data, do not index that data into the flow's query path just for configuration convenience.

## 8. Counts, sorting, and ranking are also observation channels

Callers do not need to view the full value to infer an attribute:

- Presence or absence of hits for a chosen condition.
- Counts shifting as filter thresholds change.
- Supplier ordering when sorting by an internal score.
- Scores or explanations showing a term matched an investigation field.
- Facets or statistical buckets revealing a sensitive status exists.

If a user is not permitted to use `internalRiskScore`, omitting it from `_source` while allowing range filters or sorting still leaks information.

Ranking must also be evaluated. An algorithm may use internal signals for approved purposes, yet ordering and scores must not be treated as harmless metadata by default. Assess how much callers can observe and steer queries.

Do not rely on suppressing small counts as a substitute for field-level authorization. Multiple closely spaced queries can still reveal relationships or differences between groups.

If metadata cannot be computed within the permitted scope, handle it per contract—such as omitting that metadata. Never return global numbers alongside a filtered hit list and conclude permissions were upheld.

## 9. Suggestions, autocomplete, and query history require separate policies

Auxiliary features often draw from different data sources than hits:

| Feature | Potential leak source |
| --- | --- |
| Autocomplete | Values from sensitive fields or other tenants' data |
| Spelling correction | Terms from internal notes or dictionaries built across the entire index |
| Popular queries | Histories of users with sensitive-lookup privileges |
| Highlights | Excerpts from fields the caller cannot read |
| Related searches | Out-of-scope relationships or object groups |

For example, finance staff once entered a bank account number during reconciliation. If that string enters shared suggestions for all employees, data leaks even if the original lookup endpoint is properly authorized.

Scope must travel with suggestion data and its caches. Never filter hits by tenant while using a system-wide dictionary or popular-query list.

Test cases where zero hits are returned yet suggestions or highlights appear. Auxiliary data must never act as an alternate read path for a blocked field.

## 10. Sensitive lookups require an action with an explicit purpose

If business operations need lookup by payee bank account, design a dedicated endpoint:

```http
POST /suppliers/bank-account-lookups
Content-Type: application/json

{
  "bankId": "bank-test-1",
  "accountNumber": "000012340000",
  "purposeCode": "PAYMENT_RECONCILIATION",
  "caseId": "case-17",
  "limit": 10
}
```

The values above are test data. The endpoint must verify:

- The actor holds the corresponding lookup permission for the tenant and object scope.
- The linked case or task exists, remains relevant, and the actor is authorized to handle it.
- The purpose is valid for the action, not merely an enum-valid string.
- Match type and limits comply with policy.
- Data source, normalization, and bank reference have valid semantics.
- Appropriate quotas, auditing, and minimal response apply.

`purposeCode` does not grant permission on its own. If simply sending `purpose=investigation` lets a caller search everything, the system is letting callers choose their own access level.

In the example, lookup uses an exact match on a normalized key, providing no wildcards, prefixes, or autocomplete. If the product requires partial matching, it needs a dedicated policy addressing scope and inference risks rather than deriving it from exact-lookup permission.

## 11. Normalization, masking, and index protection

Identifiers must preserve their semantics. Never cast account numbers to integers and strip leading zeros. Never assume identical strings across two banks or identifier schemes denote the same object.

Normalization must follow the data type and issuing source. Cases involving letters, separators, or distinct formatting rules need an explicit contract; never apply an arbitrary character-stripping rule across all countries or systems.

Masking most of a value in the response reduces returned data, yet does not erase the information confirmed by a successful lookup. The last four digits are also neither a unique identifier nor proof that the caller owns the account.

Encryption at rest protects a different threat boundary than search authorization. If the application can decrypt or query derived indexes, it must still verify who is permitted to exercise that capability.

If an indexing scheme is used to search protected values, design and security-review it for the specific requirement. A plain hash does not make predictable values or equality relations harmless; indexes, metadata, and access rights still need protection.

Never add prefix-search tokens or derived data from secrets without evaluating what information they disclose. Search utility and disclosure level are decisions that must be made together.

## 12. Permission changes and lagging index updates

A search index can be an eventually consistent projection of source data. A supplier changing departments, a document becoming restricted, or a revoked membership may not be reflected immediately.

Questions to answer:

- Against which data and at what point in time are permissions checked?
- How far do ACLs or security labels in the index remain valid?
- What guarantees do caches, epochs, or revocation events meet?
- Do counts, facets, and suggestions enforce the exact same permission boundaries as hits?

Reloading hits from the database and filtering permissions can block returning certain records, yet it does not automatically fix counts, scores, or suggestions already computed from stale out-of-scope data.

Design the combination of sources and checks to satisfy the committed freshness contract. Never claim instant revocation everywhere just because a detail endpoint blocks access while search still returns traces of the object.

If data required to establish authorization is unavailable, never default to searching the entire index. Reject or constrain results to a contractually guaranteed scope, never silently dropping security conditions.

## 13. Usage limits and cost controls are an auxiliary layer

An exact lookup with page size 1 can still be called repeatedly to confirm many values. Conversely, a normal keyword can trigger an expensive query if unbounded fuzzy matching, wildcards, or wide field expansion are permitted.

You may need:

- Rate limits per actor, tenant, purpose, or action group.
- Caps on concurrent work and searchable data scope.
- Bounds on query length, field count, filters, page size, and result windows.
- Sensitive-lookup quotas stored at the proper level, not per session alone.
- Monitoring for repeated similar or sequential queries across an identifier set.

Caps must come from server policy. Clients must not raise permissions or quotas via `trustedClient`, self-declared row limits, or an unsubstantiated newly created case.

Minimum query lengths, masking, or rate limits do not replace prohibiting out-of-scope fields. If a query is semantically unauthorized, slowing it down does not resolve the leak.

Across multiple instances, quota checks and consumption need appropriate consistency. Retries or switching devices must not reset limits defined per actor or tenant.

## 14. Caches, URLs, logs, and tracing can retain sensitive values

A search request containing bank account numbers or personal identifiers can land in URLs, access logs, traces, error reports, or UI history.

Design must specify:

- Transmission channels and where requests may be recorded.
- Which fields are stripped or masked in logs and telemetry.
- Who may view lookup history and results.
- Whether caches store queries or responses, and under what scope.
- Data retention and deletion policies suited to system requirements.

Never let a cache keyed solely by query string be shared across tenants, actors, or action types. Privileged lookup results must not be served from cache to general searches simply because the query value matches.

Query fingerprints can aid correlation or statistics, yet can still reveal that multiple requests used the same value or a guessable value. Do not assume every hash is safe public metadata.

Errors must not return raw internal queries, full `_source` documents, or details of unauthorized records. Audits can record field category, purpose, actor, scope, and task identifier without recording the searched secret verbatim.

## 15. A match result is not proof of ownership or change permission

Suppose a lookup finds a supplier associated with the queried bank account. That does not prove the caller owns the account or is authorized to change the payee account on an order.

Subsequent actions still require:

```text
action permission on the exact target object
compatible tenant and relationship
valid state, version, and snapshot
verification proof or approval per policy
transactionality and idempotency if side effects occur
```

Never set `bankVerified=true` solely because a value matched a search result. Verification is a workflow with its own evidence sources.

If the client selects a supplier from an older search result, order creation or update commands must re-verify permissions and relationships at the execution boundary. An ID appearing on a page once does not grant perpetual usage rights.

Legacy APIs, imports, mobile clients, and workers must maintain the exact same boundary. Do not leave an internal raw-field or query support path bypassing policies enforced on the new search screen.

## 16. Sensitive search test matrix

Prepare fixtures in which one marker appears only in an investigation note, one value appears only in a bank account, and distinct markers belong to another tenant. Include control cases searching permitted names or codes to prove the index and routes are ready.

| Test case | Expected outcome |
| --- | --- |
| Search permitted name or code within scope | Returns expected objects and valid fields |
| Keyword exists only in internal note | General search leaks neither hits nor metadata from the note |
| Request bank account, identifier, or investigation field on general route | Does not query outside permitted field set |
| Send alias, nested field, or field-name wildcard | Opens no alternate path to the same sensitive attribute |
| Filter or sort by unauthorized risk score | Creates no inference channel via membership or ordering |
| Zero hits, yet engine holds sensitive suggestions | Returns no out-of-scope suggestions, excerpts, or internal terms |
| Query valid tenant-B data from scope A | Returns no hits, counts, or traces outside scope |
| Empty permitted department set | Does not become tenant-wide search |
| Authorized staff runs exact lookup with valid case | Succeeds within proper scope |
| Same actor self-declares another purpose for broader access | Purpose does not replace permissions or case checks |
| Use prefix or wildcard on an exact-only flow | Does not widen match type |
| Read access to a field on one specific record | Does not grant reverse-lookup permission across the entire system |

Inspect the actual JSON, counts, ordering, scores if returned, facets, highlights, and suggestions. Looking for canaries only in `items` misses many leak channels.

Expected results must derive from independent permission tables and fixture data rather than relying solely on the production query builder. Markers must not accidentally appear in permitted fields, or tests cannot pinpoint the match source.

## 17. Testing caching, permission freshness, and post-lookup effects

Important integration scenarios:

| Scenario | What to verify |
| --- | --- |
| Privileged user runs lookup first; regular user queries next | Cache never serves privileged response or metadata |
| Tenant A warms cache; tenant B queries identical value | Never crosses tenant scope |
| Permission revoked while stale index or token remains | Behavior honors freshness SLA across search and metadata |
| Supplier changes department or access becomes restricted | Hits and auxiliary data stop using old scope per contract |
| Reindexing or adding new fields | Sensitive fields do not automatically enter general search |
| Lookup retried or sent across multiple sessions | Actor/tenant quotas do not reset outside policy |
| Stale search result used to change payee bank account | Command still verifies permissions, version, and approvals independently |
| Log or error trace generated on blocked query | Does not store or expose raw sensitive data unnecessarily |
| Workers or reports use the same index | Do not drop policies due to broad technical credentials |

With eventually consistent indexes, wait on contract-bound readiness conditions instead of arbitrary sleeps. Separate static-data tests from permission-change tests so oracles do not conflate the two semantics.

Search is normally a read operation and must not create verification decisions, ownership transfers, or payment operations simply because a query matched. Access logs or quota counters may change by design; distinguish those from prohibited business side effects.

Audits should link actor, verified tenant, lookup type, field group, purpose and case, relevant policy/version, permitted outcome, and correlation ID. Never rely on logging the raw search value as the sole explanation for a decision.

## 18. How to protect search over sensitive fields

1. Classify fields across reading, matching, filtering, sorting, aggregation, and suggestions.
2. Define the permitted object set by tenant and relationships before applying query criteria.
3. Enforce explicit schemas and field mappings for general search—never raw DSLs or search-all-fields fallbacks.
4. Audit indexes, derived fields, ranking, counts, highlights, and suggestions.
5. Separate sensitive lookups into dedicated actions with permissions, purpose, match mode, and minimal responses.
6. Normalize identifiers with proper semantics and protect both underlying data and derived indexes.
7. Define permission freshness across caches and stale indexes rather than filtering hits while ignoring metadata.
8. Bound usage, cost, and data recorded in logs or caches.
9. Test inference through results as well as downstream commands acting on search outputs.

A field is protected when the system controls both returning its value and every way that value can be used to discover information. Sound scope, clear field-usage permissions, and tested auxiliary channels keep search productive without turning it into an unauthorized read path for sensitive data.
