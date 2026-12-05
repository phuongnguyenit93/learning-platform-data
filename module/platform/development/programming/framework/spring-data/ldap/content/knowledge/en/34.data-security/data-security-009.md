# Limiting Broad Queries, Returned Data, and Request Frequency

> **Chapter:** Data Security  
> **Module:** SPRING_DATA_LDAP — accessing LDAP directory services via Spring Data LDAP using repositories and mapping hierarchical entries to Java objects. Learners understand DNs, objectClass, schemas, repository/LdapTemplate queries, CRUD, safe filters, connection security, and directory testing.

LDAP Search can return thousands of entries and vast numbers of attribute values. A seemingly harmless employee lookup endpoint can accidentally allow users to enumerate the entire directory, download unnecessary photos/certificates, or fire hundreds of queries per second. A syntactically valid filter can still be overly broad, CPU-intensive, or leak data.

Protecting LDAP searches requires simultaneously constraining **search scope, entry counts, processing time, returned attributes, response size, page counts, and request frequency**. Application-level limits must align with directory server ACLs and administrative limits. Capping results only in the UI does not stop the server from scanning a massive subtree to find them.

This lesson guides you through building allowlisted search APIs, setting limits with JNDI `SearchControls` and Spring LDAP, implementing bounded pagination, minimizing returned data, throttling requests, handling limit errors, and testing enumeration/denial-of-service scenarios.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify overly broad queries and expensive filters.
2. Restrict base DNs, search scopes, and allowed entry types.
3. Construct filters via safe APIs rather than concatenating input strings.
4. Set count limits and time limits on every SearchRequest.
5. Understand that `0` in JNDI `SearchControls` means unlimited.
6. Return only required attributes and map them to minimal DTOs.
7. Paginate using the LDAP Paged Results Control while still bounding total pages/results.
8. Distinguish client limits, server limits, and network timeouts.
9. Enforce rate and concurrency limits by caller, tenant, and endpoint.
10. Handle `sizeLimitExceeded`, `timeLimitExceeded`, `adminLimitExceeded`, and server-busy errors.
11. Design retries, caches, and backpressure that do not amplify load while the directory is degraded.
12. Test enumeration, oversized responses, expensive filters, and pagination abuse.

## 2. Why Are Broad LDAP Queries a Security Risk?

A `SearchRequest` can ask the server to traverse a large region of the DIT, evaluate filters across many entries, and return many attribute values. The cost is not merely the final entry count.

~~~text
Client request
     |
     v
API validation / authorization
     |
     v
Build LDAP SearchRequest
     |
     +--> base DN + scope
     +--> filter evaluation
     +--> server index / directory scan
     +--> result limits
     +--> selected attributes
     |
     v
LDAP response entries + controls
     |
     v
DTO mapping / serialization
     |
     v
HTTP response
~~~

A broad query can cause:

- **Enumeration:** callers systematically probe all users, groups, or email addresses.
- **Resource exhaustion:** unindexed filters force the server to scan huge numbers of entries.
- **Memory pressure:** the application collects all results into a `List` and serializes a huge JSON payload.
- **Network saturation:** returning photos, certificates, group memberships, or long attributes needlessly.
- **Accountability gap:** logs fail to show which actor ran broad searches or exceeded quotas.
- **Availability impact:** many concurrent heavy queries slow down logins, authorization, and provisioning.
- **Data exposure:** users can read attributes beyond business intent if the bind identity or ACLs are too broad.

An endpoint returning only 20 results can still be expensive if the server must scan millions of entries to find those 20. Therefore, result caps must work alongside base/scope, indexing, timeouts, and quotas.

## 3. Scoping Searches via the Base DN

The Base DN defines the starting point of a `SearchRequest`. The application should choose the base per use case rather than accepting it arbitrarily from clients.

Examples:

| Use case | Suggested Base DN |
|---|---|
| Find users | `ou=people,dc=example,dc=org` |
| Find groups | `ou=groups,dc=example,dc=org` |
| Find devices | `ou=devices,dc=example,dc=org` |
| Read a known entry | Specific DN of the entry |
| Full directory sync | Dedicated administrative process, not a public search endpoint |

Never let an API accept a `baseDN` parameter and pass it straight to `LdapTemplate`. Users could switch the base to search sensitive OUs or widen scope to another naming context.

Map each use case/tenant to a server-configured base DN. Even when tenants have separate subtrees, server-side ACLs must still ensure a bind identity cannot read another tenant's data.

## 4. Choosing the Narrowest Search Scope

LDAP supports three fundamental search scopes:

| Scope | Coverage | When to use |
|---|---|---|
| `OBJECT` | Only the entry at the base DN | Reading a single exact entry |
| `ONELEVEL` | Direct child entries of the base | Listing users inside one OU |
| `SUBTREE` | Base and all descendants | Hierarchical search only when genuinely needed |

For example, if all users sit directly under `ou=people`, `ONELEVEL` avoids scanning unrelated child OUs. When searching users across sub-OUs is necessary, `SUBTREE` may be required, yet base, filters, time, and results must still be bounded.

Do not default to `SUBTREE` for every endpoint. Nor should you switch to `OBJECT` when a use case genuinely needs multiple entries; match scope to DIT structure and the API contract.

With Spring LDAP's query builder, scope can be set explicitly:

~~~java
LdapQuery query = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .where("objectClass").is("inetOrgPerson");
~~~

The base in this example is relative to the `ContextSource` base DN. Verify `ContextSource` configuration and never concatenate base DNs from raw input.

## 5. Identifying Overly Broad or Expensive Filters

The filters below differ in scope and cost:

| Filter | Risk | Safer alternative |
|---|---|---|
| `(objectClass=*)` | Typically matches nearly every entry with an `objectClass` | Add specific `objectClass` and narrow base/scope |
| `(uid=*)` | Presence filter can return huge numbers of users | Require valid prefix/identifier or restrict use case |
| `(cn=*lan*)` | Substring search can be expensive without suitable indexes | Use equality/prefix per business requirement |
| `(mail=*)` | Can enumerate every entry with an email | Restrict to authorized administrative jobs |
| `(&(objectClass=person)(uid=lan))` | Narrows by `objectClass` and UID | Suits single-identity lookup with proper base/scope |
| `(\|(uid=a)(uid=b)... very many values)` | Large filter with many OR branches | Split into small batches and cap element count |

There is no rule that every substring filter is slow; performance depends on the directory server, indexes, and matching rules. Nevertheless, public endpoints should not allow users to construct arbitrary wildcard or presence filters.

Check server-side indexes for attributes used in equality/prefix searches. Index configuration is server-specific; Spring Data LDAP annotations do not create indexes automatically.

## 6. Never Accept Raw LDAP Filters from Clients

An API like this is very dangerous:

~~~java
public List<Person> search(String filterFromRequest) {
    return ldapTemplate.search(
            "",
            filterFromRequest,
            personMapper);
}
~~~

Callers can submit broad filters, deeply nested ORs, wildcards, or filters targeting unintended attributes. If filters are concatenated from strings, LDAP filter injection also arises.

Instead:

1. The API accepts defined business parameters, such as `uid` or `email`.
2. Validate length, charset, format, and access permissions.
3. Choose `objectClass`, base, and scope from server-side configuration.
4. Use `EqualsFilter`/`LdapQueryBuilder` to encode assertion values.
5. Set count/time limits and attribute projections.
6. Verify authorization before sending the `SearchRequest`.

Example building a structured filter:

~~~java
AndFilter filter = new AndFilter();
filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
filter.and(new EqualsFilter("uid", validatedUid));

String encodedFilter = filter.encode();
~~~

`EqualsFilter` encodes assertion values per LDAP filter syntax. Never concatenate `validatedUid` directly into `"(uid=...)"`, even after format validation.

**DN escaping and filter escaping are two different things.** Use `LdapNameBuilder`/`LdapEncoder` for DNs in context; use the Filter API for assertion values inside search filters.

## 7. Input Validation and Attribute Allowlisting

Input validation must enforce size bounds before constructing filters:

~~~java
public String validateUid(String uid) {
    if (uid == null || uid.isBlank()) {
        throw new IllegalArgumentException("uid is required");
    }

    if (uid.length() > 64) {
        throw new IllegalArgumentException("uid is too long");
    }

    if (!uid.matches("[A-Za-z0-9._-]+")) {
        throw new IllegalArgumentException("invalid uid format");
    }

    return uid;
}
~~~

The regex above is only an example for an app's UID convention. Do not apply it to DNs, emails, display names, or attributes containing Unicode if the schema/contract permits those characters.

Returned attributes also need an allowlist. Never let clients supply arbitrary attribute names like:

~~~text
?attributes=uid,cn,mail,userPassword,member,*
~~~

Instead, the API selects a fixed projection per use case. When multiple views are needed, define distinct DTOs/projections and matching permissions.

Allowlists reduce data exposure risk, yet do not replace directory server ACLs. If the bind identity can read every attribute, a coding bug can still expose data.

## 8. Setting Limits with JNDI `SearchControls`

JNDI `SearchControls` configures scope, maximum entry count, server processing time, and returned attributes.

~~~java
SearchControls controls = new SearchControls();

controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
controls.setCountLimit(100);
controls.setTimeLimit(2_000);
controls.setReturningAttributes(
        new String[] {"uid", "cn", "mail"});
controls.setReturningObjFlag(false);
controls.setDerefLinkFlag(false);
~~~

Meaning:

- `setSearchScope`: selects `OBJECT`, `ONELEVEL`, or `SUBTREE`.
- `setCountLimit`: caps the number of entries returned for the search.
- `setTimeLimit`: caps `SearchRequest` processing time in milliseconds.
- `setReturningAttributes`: requests only the listed attributes.
- `setReturningObjFlag(false)`: prevents JNDI from reconstructing Java objects from entries.
- `setDerefLinkFlag(false)`: avoids dereferencing aliases by default.

**Critical warning:** in JNDI `SearchControls`, `countLimit = 0` means no entry limit, and `timeLimit = 0` means no time limit. Never use `0` when your goal is resource protection.

Client-side `SearchControls` do not replace server-side administrative limits. The server may enforce lower limits, return errors, or truncate results per policy. Also configure timeouts at the connection/network layer; `SearchControls` `timeLimit` does not cover connect, bind, and response-reading phases.

## 9. Bounded Search Example with `LdapTemplate`

The example below searches only a single UID under `ou=people`, capped at 100 entries, 2 seconds, and three attributes:

~~~java
public List<PersonSummary> findPeopleByUid(String rawUid) {
    String uid = validateUid(rawUid);

    AndFilter filter = new AndFilter();
    filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    filter.and(new EqualsFilter("uid", uid));

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setCountLimit(100);
    controls.setTimeLimit(2_000);
    controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"});
    controls.setReturningObjFlag(false);

    return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            controls,
            (AttributesMapper<PersonSummary>) attrs ->
                    new PersonSummary(
                            (String) attrs.get("uid").get(),
                            (String) attrs.get("cn").get(),
                            attrs.get("mail") == null
                                    ? List.of()
                                    : readStringValues(attrs, "mail")));
}
~~~

This example illustrates a UID lookup use case; in practice, at most one result may be returned if `uid` is guaranteed unique under that base. The cap of 100 still acts as a safety ceiling against duplicate data or schema errors returning many entries.

Here `mail` is mapped to a list because the schema can allow multiple values. `readStringValues` must iterate and close `NamingEnumeration`; never silently pick the first element when the contract allows multiple emails.

A minimal helper can be written as:

~~~java
private List<String> readStringValues(
        Attributes attributes,
        String attributeName) throws NamingException {

    Attribute attribute = attributes.get(attributeName);
    if (attribute == null) {
        return List.of();
    }

    List<String> values = new ArrayList<>(attribute.size());
    NamingEnumeration<?> all = attribute.getAll();
    try {
        while (all.hasMore()) {
            Object value = all.next();
            if (!(value instanceof String text)) {
                throw new IllegalStateException(
                        "Unexpected LDAP value type");
            }
            values.add(text);
        }
    } finally {
        all.close();
    }
    return List.copyOf(values);
}
~~~

If UID is a unique key, receiving more than one entry should signal an identity conflict rather than picking the first match.

Never return raw `Attributes` or `DirContextAdapter` directly in a REST response. Map to a DTO containing only required fields.

## 10. Count Limit Does Not Cap How Many Entries the Server Scans

`countLimit` primarily caps how many entries are returned to the client. It does not guarantee the server evaluates the filter across only that many entries.

For example, searching a subtree with one million entries using a filter on an unindexed attribute and returning 20 matches can still force the server to scan/evaluate a huge portion of the subtree to locate those matches.

Therefore, combine:

- Narrow Base DN.
- Smallest scope.
- Equality/prefix filters with matching indexes.
- Server administrative limits.
- Search time limits.
- Count limits.
- Concurrency and request-rate limits.

Never raise `countLimit` merely because a user reports "missing results." First inspect scope, filter, server limits, and business requirements. If a use case genuinely needs bulk data export, move it to a controlled administrative job.

## 11. Limits in `LdapQueryBuilder`

Spring LDAP's query builder allows attaching limits directly to the query:

~~~java
LdapQuery ldapQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.ONELEVEL)
        .countLimit(100)
        .timeLimit(2_000)
        .attributes("uid", "cn", "mail")
        .where("objectClass").is("inetOrgPerson")
        .and("uid").is(validatedUid);

List<PersonSummary> people =
        ldapTemplate.search(ldapQuery, personSummaryMapper);
~~~

This keeps base, scope, filter, limits, and projection together in one place. Check the API/Javadoc of your exact Spring LDAP version before copying, as overloads and parameter types can vary across releases.

Whether using `SearchControls` or `LdapQueryBuilder`, enforce limits on the server request and keep application-layer bounds. Never rely on a controller taking just the first 10 elements from an already fully loaded `List`.

## 12. Projection: Return Only Required Attributes

An LDAP entry can hold many attributes: photos, certificates, group memberships, operational info, audit data, and authentication attributes. If a use case only displays name, email, and UID, request only those three attributes.

Example projection:

~~~java
controls.setReturningAttributes(
        new String[] {"uid", "cn", "mail"});
~~~

Do not request the following in routine searches without a clear use case and authorization:

- `userPassword` or equivalent credential attributes.
- `jpegPhoto`, `userCertificate`, and binary blobs.
- `member`/`uniqueMember` when only displaying group metadata.
- Operational attributes unnecessary for business logic.
- Attributes containing sensitive PII.
- Wildcards `*` or `+` to pull all user/operational attributes.

Some LDAP servers handle operational attributes separately; `*` and `+` have distinct semantics. Public APIs should use an allowlist of explicit attribute names instead of accepting wildcards from clients.

Projection reduces response bytes and memory, yet the server must still process the filter. Combine it with indexes, scopes, and time limits.

## 13. Limiting Returned Data Size

Capping entry counts alone is not enough. A single entry can hold a multi-valued attribute with thousands of values or a huge binary value.

Design a multi-dimensional response budget:

| Limit | Policy example | Purpose |
|---|---|---|
| Entry count | Max 100 entries/page | Bounds object count |
| Page count | Max 10 pages/request workflow | Prevents unbounded enumeration |
| Attribute allowlist | `uid`, `cn`, `mail` | Reduces data exposure |
| Attribute value count | Cap displayed `member` values | Avoids huge lists |
| Attribute value length | Cap strings per schema/use case | Blocks abnormal payloads |
| Binary attributes | Omit in search lists | Avoids heavy responses |
| HTTP response size | Byte limit at API/gateway | Protects heap and network |
| Processing time | Overall workflow deadline | Prevents holding workers indefinitely |

The numbers above are illustrative; determine them based on real load, schemas, and server policies. There is no universal attribute-value count limit applicable to every LDAP server.

When binary downloads are needed, create a separate endpoint with authorization, quotas, streaming, and auditing. Never bundle binaries into list-search endpoints.

## 14. Pagination with LDAP Paged Results Control

RFC 2696 defines the Paged Results Control to split `SearchResult` sets into pages. Spring LDAP provides `PagedResultsDirContextProcessor` to work with this control.

Pagination bounds how much data is processed per batch, yet **does not cap total results**. A client can keep sending cookies to drain the entire directory unless the application enforces a page cap.

Illustrative skeleton:

~~~java
private static final int PAGE_SIZE = 100;
private static final int MAX_PAGES = 10;
private static final long MAX_ENTRIES = 1_000;

public ExportResult exportPeople(Consumer<PersonSummary> consumer) {
    PagedResultsDirContextProcessor processor =
            new PagedResultsDirContextProcessor(PAGE_SIZE);

    LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.ONELEVEL)
            .timeLimit(2_000)
            .attributes("uid", "cn", "mail")
            .where("objectClass").is("inetOrgPerson");

    int pageNumber = 0;
    long entriesProcessed = 0;
    byte[] previousCookie = null;
    long deadlineNanos =
            System.nanoTime() + Duration.ofSeconds(20).toNanos();

    while (true) {
        if (System.nanoTime() >= deadlineNanos) {
            return new ExportResult(
                    pageNumber, entriesProcessed, false);
        }

        List<PersonSummary> page =
                ldapTemplate.search(
                        ldapQuery,
                        personSummaryMapper,
                        processor);

        for (PersonSummary person : page) {
            if (entriesProcessed >= MAX_ENTRIES) {
                return new ExportResult(
                        pageNumber, entriesProcessed, false);
            }
            consumer.accept(person);
            entriesProcessed++;
        }
        pageNumber++;

        byte[] nextCookie = processor.getCookie();
        boolean hasMore = nextCookie != null && nextCookie.length > 0;

        if (!hasMore) {
            return new ExportResult(
                    pageNumber, entriesProcessed, true);
        }

        if (previousCookie != null
                && Arrays.equals(previousCookie, nextCookie)) {
            throw new IllegalStateException(
                    "LDAP paging cookie did not advance");
        }
        previousCookie = nextCookie.clone();

        if (pageNumber >= MAX_PAGES
                || entriesProcessed >= MAX_ENTRIES) {
            return new ExportResult(
                    pageNumber, entriesProcessed, false);
        }
    }
}

public record ExportResult(
        int pages, long entries, boolean complete) {
}
~~~

This is an illustrative skeleton; verify your Spring LDAP version's API and how the processor updates cookies/response controls. The snippet assumes `MAX_ENTRIES` is declared alongside `PAGE_SIZE` and `MAX_PAGES`, with imports for `Arrays`, `Duration`, and DTOs/mappers. The 20-second overall deadline is measured via `nanoTime`; per-`SearchRequest` `timeLimit` is still set separately. Production code must return an **incomplete/limit reached** status if stopped at any quota, never reporting the export as complete.

A smaller page size alone does not reduce total data if clients keep fetching pages. Always cap total pages, total entries, deadlines, and export permissions.

## 15. Paging Cookies Are Control State, Not Access Rights

A Paged Results cookie is opaque server-issued state to resume a search. The application must never:

- Let clients craft or modify cookies.
- Accept cookies from another user or another tenant.
- Reuse a cookie with a different base DN or filter.
- Log raw cookies verbatim.
- Store cookies indefinitely.
- Let clients loop endlessly merely by replaying cookies.

If exposing a cursor in a REST API, generate an application-signed/encrypted cursor token bound to user/tenant, query fingerprint, page state, expiration, and quota. The raw LDAP cookie should stay server-side or be integrity-protected inside the token.

When a client submits a cursor, verify the caller still holds permission for the same query scope. Never treat possession of a cookie as proof of authorization.

## 16. Server-Side Administrative Limits

Client controls are one defense layer. The LDAP server needs its own policy to restrict searches from bind identities.

Examples:

- OpenLDAP provides per-database/per-identity limits and configurations such as `olcLimits`.
- Active Directory enforces LDAP query policies such as max returned entries, query duration, and search resource caps.
- Other directory products offer their own admin limits, maximum page sizes, query durations, or operation caps.

Parameter names, defaults, and applicability depend on product/version. Never copy OpenLDAP config into Active Directory or vice versa.

Configure server limits to protect the directory even when an application has bugs or is compromised. App-side `countLimit` is not enough because an attacker with a leaked credential can bypass app code and send LDAP requests directly.

## 17. Bind Identity and ACLs Restrict Readable Data

Use least-privilege reader service accounts:

- Search accounts read only the OUs and attributes serving their use cases.
- Provisioning accounts hold write rights only on required OUs.
- Directory admin accounts stay separate from runtime applications.
- Never use Directory Manager/domain admin for routine searches.
- ACLs must constrain both entries and attributes.

An application projection might return only `uid`, `cn`, and `mail`, yet its bind identity can still hold read permission on every attribute. If another endpoint has a flaw, sensitive data can still leak. Server-side ACLs are a defense layer independent of DTOs.

If distinct search privileges are needed, consider separate service accounts or `ContextSource` beans per use case. Never accept bind credentials from clients.

## 18. Request Rate Limiting

Rate limiting prevents a caller from sending too many `SearchRequest`s within a time window.

Quota dimensions can include:

| Dimension | Example |
|---|---|
| User/service principal | Searches per minute |
| Tenant/business unit | Total requests and returned entries |
| Endpoint/use case | UID lookup differs from bulk export |
| Source IP/API client | Detect misbehaving or abusive clients |
| Query cost class | Presence/subtree searches get tighter quotas than exact lookups |
| Export jobs | Concurrent jobs and total page budget |

Never apply one flat quota across all query types. An exact UID lookup in `ONELEVEL` scope is far cheaper than a subtree search with a substring filter on an unindexed attribute.

Enforce rate limits at the API gateway and/or application service. Across multiple app instances, system-wide quotas need distributed counters or a shared gateway; per-instance in-memory limiters enforce only locally.

## 19. Concurrency Limits and Backpressure

Rate limits control requests over time; concurrency limits control requests running simultaneously.

Example:

~~~text
Incoming search requests
          |
          v
   Per-user rate limiter
          |
          v
   Global concurrency cap
          |
          v
    LDAP connection pool
          |
          v
      LDAP server
~~~

Principles:

- Cap concurrent searches per endpoint.
- Cap concurrent bulk export workers.
- Apply bounded queues/backpressure when load exceeds capacity.
- Never let requests wait indefinitely on a connection pool.
- Separate interactive workloads (login/lookup) from bulk reconciliation/export whenever possible.
- Enforce an overall deadline and cancel work when clients disconnect.
- Under overload, return 429/503 per contract instead of queuing endlessly.

A connection pool only reuses connections and caps connection count; it does not automatically limit request rate or filter cost. One connection can execute many operations over time.

## 20. Multi-Layer Timeouts

A search can block at multiple stages:

1. Waiting for a connection pool to yield a context.
2. TCP/TLS handshake.
3. Bind/authentication.
4. Server-side filter evaluation.
5. Server returning entries and controls.
6. Client draining the `NamingEnumeration`.
7. Application mapping DTOs and serializing the response.

`SearchControls` `timeLimit` primarily caps server-side search time. It does not replace connection timeouts, read/socket timeouts, pool acquisition timeouts, or HTTP deadlines.

Order timeouts consistently: pool wait and connect time must fit inside the request budget; server search limits must be shorter than the overall deadline; the application still needs time to process the response and return controlled errors.

Do not set client timeouts so short that clients routinely abort while the server keeps grinding through queries. Upon timeout, connections/contexts may need to be closed or evicted from the pool depending on provider behavior.

## 21. Handling `sizeLimitExceeded` and `timeLimitExceeded`

LDAP defines standard result codes:

| Result code | Name | Handling meaning |
|---:|---|---|
| 3 | `timeLimitExceeded` | Server stopped the search due to exceeding time limit |
| 4 | `sizeLimitExceeded` | Search exceeded entry count limit |
| 11 | `adminLimitExceeded` | Exceeded server administrative limit |
| 12 | `unavailableCriticalExtension` | Server does not support critical control/extension |
| 50 | `insufficientAccessRights` | Bind identity lacks sufficient permissions |
| 51 | `busy` | Server temporarily busy |
| 52 | `unavailable` | Directory unavailable |

Depending on the JNDI provider and Spring LDAP version, errors are translated into exceptions in the `NamingException`/`DataAccessException` hierarchy. Log the underlying result code where possible and distinguish limit errors from connectivity errors.

When a search hits a limit:

- Never treat the returned subset as complete.
- Never mark a sync batch as finished.
- Never raise the limit automatically and retry endlessly.
- Record the query fingerprint, base/scope, page, duration, and limit hit.
- Narrow the filter/base or move to quota-controlled pagination/admin jobs.
- If full data is required, resume from a controlled cursor/checkpoint or explicitly report incomplete.

## 22. Retries When LDAP Is Busy or Overloaded

Retries can worsen an outage if unbounded.

| Error | Retry? | Direction |
|---|---|---|
| Invalid filter / invalid DN | No | Fix input/code |
| Insufficient access rights | No automatic retry | Fix ACLs/bind identity |
| Size/time/admin limit | No endless retries of same query | Narrow query or adjust job policy |
| Temporary busy / unavailable | Bounded | Exponential backoff + jitter |
| Connection reset | Conditional | Reconnect, cap attempts, monitor unknown outcomes |
| Client cancelled | No | Stop processing and release resources |
| Unavailable critical extension | Do not repeat identical request | Check server capabilities or drop feature per policy |

Even for read-only `SearchRequest`s, retries create repeated load. Use small retry counts, jittered backoff, circuit breakers, and global concurrency caps.

Never retry individual pages concurrently across many workers while the server returns `busy`. Slow down temporarily and resume from a valid cookie/checkpoint state.

## 23. Caching and Sensitive Data

Caching reduces repeated searches, at the trade-off of freshness and access control.

- Cache low-churn metadata such as OU lists or public application display info.
- Cache by identity/tenant and access permissions; never key solely by `uid` when results depend on the caller.
- Use shorter TTLs for membership/authorization data.
- Invalidate when source data changes if reliable events exist.
- Never cache `userPassword`, credentials, tokens, or unnecessary sensitive fields.
- Never use stale caches for sensitive authorization decisions when policy mandates live checks.
- Bound cache size and guard against cache stampedes.

Caches do not replace ACLs and should not become an uncontrolled mirror of LDAP data. Track cache hits/misses via aggregate metrics without putting PII in labels.

## 24. Safe Logging and Observability

Monitor query health and usage without logging sensitive data.

Suggested metrics:

- `ldap_search_requests_total{use_case,result}`
- `ldap_search_duration_seconds{use_case}`
- `ldap_search_entries_returned{use_case}`
- `ldap_search_limit_reached_total{limit_type}`
- `ldap_search_response_bytes`
- `ldap_search_pages_total{use_case}`
- `ldap_search_rate_limited_total{use_case}`
- `ldap_search_in_flight`
- `ldap_connection_pool_wait_seconds`
- `ldap_search_retry_total{reason}`

Never use DNs, UIDs, emails, full filters, raw cookies, or attribute values as metric labels. They create high cardinality and can contain PII.

Logs may record:

- Correlation/request ID.
- Use case and endpoint.
- Configured base alias, scope, and query class.
- Redacted filter template.
- Count/time limits, page size, and result count.
- Result code and duration.
- Protected caller/service principal identifiers.

Never log bind passwords, `userPassword`, certificate bytes, full member lists, or raw filters with user data.

## 25. Testing Against Enumeration and Query Abuse

A test suite should verify both application limits and server behavior.

| Scenario | Expected outcome |
|---|---|
| Client alters Base DN | Rejected or ignored; allowlisted base used |
| Client sends raw filter | API rejects it |
| Overlong UID | Validation rejects before LDAP call |
| UID contains filter special chars | Safely encoded or rejected by validation |
| Disallowed `SUBTREE` scope | Cannot be enabled via request |
| `countLimit` equal to 0 | Never configured on public endpoints |
| Query exceeds `countLimit` | Reports incomplete/limit reached |
| Server `timeLimitExceeded` | Never treats partial results as complete |
| Client replays cookie | Blocked by page cap/rate limit |
| Another tenant's cookie | Rejected |
| Request exceeds quota | Returns 429/503 per policy |
| High concurrency requests | Concurrency cap/backpressure engages |
| Non-allowlisted binary attribute | Not returned |
| Bind identity lacks ACL | Server denies reading attribute |
| LDAP busy/unavailable | Bounded retries; no retry storm |
| Unindexed filter in test | Caught by timeout/alert/cost policy |

Use a test directory with realistic data volume and production-like indexes. Mocking `LdapTemplate` only tests query-building code; it does not prove the server enforces size/time/admin limits.

## 26. Example Testing `SearchControls` Limits

A unit test can verify the application sets limits before calling LDAP. With Spring LDAP, mock/spy `LdapTemplate` or extract the `SearchControls` builder for testing:

~~~java
SearchControls controls = buildPersonSearchControls();

assertEquals(
        SearchControls.ONELEVEL_SCOPE,
        controls.getSearchScope());

assertEquals(100L, controls.getCountLimit());
assertEquals(2_000, controls.getTimeLimit());

assertArrayEquals(
        new String[] {"uid", "cn", "mail"},
        controls.getReturningAttributes());

assertFalse(controls.getReturningObjFlag());
~~~

The configuration helper should centralize policy constants:

~~~java
static SearchControls buildPersonSearchControls() {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
    controls.setCountLimit(100);
    controls.setTimeLimit(2_000);
    controls.setReturningAttributes(
            new String[] {"uid", "cn", "mail"});
    controls.setReturningObjFlag(false);
    controls.setDerefLinkFlag(false);
    return controls;
}
~~~

Unit tests prove the application remembers to set limits. Integration tests are still required to confirm the LDAP server enforces controls and returns the expected result codes.

## 27. Runbook When Queries Hit Limits

When metrics show queries frequently hitting limits:

1. Identify the use case and caller—do not start by raising limits.
2. Check whether the base DN and scope are wider than necessary.
3. Check whether filters use overly broad presence/substring/OR clauses.
4. Check whether queried attributes have appropriate indexes.
5. Check whether projections pull binary or large multi-valued data.
6. Compare app-side count/time limits with server-side administrative limits.
7. Inspect concurrency, pool wait times, and retries.
8. Reproduce against a representative dataset in a test environment.
9. Refactor the query or move to a quota/checkpointed export job.
10. Adjust server limits only after load evaluation and operational approval.

If queries serve login or authorization, never let bulk exports compete for the same quota/connection pool without workload isolation. Prioritize critical interactive flows and throttle background jobs.

## 28. Practice Exercise

**Scenario:** An employee search API currently lets clients send UID, base DN, scope, and a raw LDAP filter. The API serializes all attributes to JSON. An internal client can send requests continuously.

Implement against a test LDAP server:

1. Redesign the API to accept only allowlisted business parameters.
2. Fix the base DN per use case and select `ONELEVEL` or `OBJECT` scope appropriately.
3. Use `AndFilter`/`EqualsFilter` to build filters; never concatenate strings from input.
4. Validate UID length/format and cap elements in OR filters.
5. Set `SearchControls` `countLimit`, `timeLimit`, `returningAttributes`, and `returningObjFlag`.
6. Write a DTO containing only `uid`, `cn`, and `mail`.
7. Add LDAP Paged Results with a fixed page size and `MAX_PAGES`.
8. When `MAX_PAGES` is reached, return an incomplete status instead of pretending all entries were fetched.
9. Create an API cursor bound to caller, tenant, query fingerprint, and expiration.
10. Add per-principal/per-tenant rate limits and a concurrency cap.
11. Simulate `sizeLimitExceeded`, `timeLimitExceeded`, `adminLimitExceeded`, and `busy`.
12. Implement bounded retries with backoff/jitter for transient errors.
13. Verify the bind identity can read only permitted OUs/attributes.
14. Confirm `userPassword`, binary photos, and unneeded group memberships are never returned.
15. Measure response bytes, query duration, entries/page, pages/request, and limit-reached counts.
16. Simulate a client replaying cookies and firing concurrent requests; verify quotas/backpressure.
17. Write a runbook for handling limit-hitting queries without blindly raising limits.

**Completion criteria:** The API rejects arbitrary raw filters/bases/scopes, every search has time/entry/projection limits, pagination has total quotas, request rate and concurrency are bounded, server ACLs/administrative limits are verified, and partial results are never treated as complete.

## 29. Summary and References

Securing LDAP Search requires multi-layer limits. Base DN and scope define the search region; filters and indexes govern server cost; count/time limits bound a single request; projections and response budgets minimize payloads; page caps, rate limits, and concurrency caps prevent enumeration and overload.

Principles to remember:

- Never accept arbitrary raw LDAP filters, base DNs, or scopes from clients.
- Use allowlists and the Filter API to encode assertion values.
- Choose the narrowest base/scope that satisfies the use case.
- Set `countLimit` and `timeLimit`; avoid `0` in `SearchControls` because it means unlimited.
- Return only necessary attributes and map to DTOs.
- Pagination does not replace caps on total pages or results.
- Cookies are control state, not authorization tokens.
- Combine client controls with server administrative limits and ACLs.
- Rate limits, concurrency caps, backpressure, and bounded retries must work together.
- Never treat partial results caused by limits as complete data.
- Log redacted query metadata, never PII or credentials.
- Test against a real directory server with representative data.

References:

- [RFC 4511 — Lightweight Directory Access Protocol: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): `SearchRequest`, `SearchResult`, limits, and LDAP controls.
- [RFC 4515 — LDAP String Representation of Search Filters](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping assertion values.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): Paged Results Control and cookies.
- [Java SE — SearchControls](https://docs.oracle.com/en/java/javase/21/docs/api/java.naming/javax/naming/directory/SearchControls.html): search scope, count limit, time limit, and returning attributes.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): `LdapTemplate`, query builder, filter API, and paged results processor.
- [OpenLDAP Administrator's Guide — Limits](https://www.openldap.org/doc/admin26/limits.html): per-identity/per-database search limits in OpenLDAP.
- [Microsoft Learn — LDAP policies](https://learn.microsoft.com/en-us/troubleshoot/windows-server/active-directory/view-set-ldap-policy-using-ntdsutil): LDAP query policies and administrative limits in Active Directory.
- [OWASP — LDAP Injection](https://owasp.org/www-community/attacks/LDAP_Injection): filter injection risks and mitigations.
