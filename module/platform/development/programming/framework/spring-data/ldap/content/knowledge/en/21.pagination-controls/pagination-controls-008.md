# Server-Side Sorting via Controls When Supported

In **Spring Data LDAP**, a query can match many entries within the same naming context. Applications often need to display a directory sorted by name, employees by ID, groups by name, or results ordered by multiple keys. Loading the entire result set into Java before sorting forces the application to hold and process all data in memory. Fetching just one page and sorting that page alone may produce an order that does not represent **the global order of the entire result set**.

LDAP provides a dedicated mechanism for this requirement: the **Server Side Sort control**, defined in **RFC 2891**. The client sends a sort request control alongside the LDAP SearchRequest to ask the directory server to sort results by one or more attributes. The server sends a response control reporting whether sorting succeeded or failed.

Spring LDAP integrates this control via `LdapTemplate` and `DirContextProcessor`. Starting in Spring LDAP **4.1 and later**, the modern API is `SortControlExchange` paired with `ControlExchangeDirContextProcessor`. Older releases provide `SortControlDirContextProcessor`, which is deprecated as of 4.1.

After this lesson, you will be able to:

- Distinguish server-side sorting via LDAP controls from client-side sorting in Java.
- Identify the RFC 2891 request OID and response OID.
- Declare one or more sort keys and understand their priority order.
- Attach a sort control to a search through Spring LDAP.
- Read the response control to verify the server actually sorted the results.
- Choose how to handle servers that do not support sorting or cannot apply a matching rule.
- Combine server-side sorting with paged results properly.
- Avoid pitfalls involving schemas, multi-valued attributes, missing values, server limits, security, and performance.

## 1. At Which Layer Should LDAP Results Be Sorted?

Suppose the directory contains these entries:

```ldif
dn: uid=mai,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: mai
cn: Mai Tran
sn: Tran
mail: mai@example.org

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Lan Nguyen
sn: Nguyen
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: minh
cn: Minh Pham
sn: Pham
mail: minh@example.org
```

The application searches for all `inetOrgPerson` entries under `ou=people` and wants them sorted by `cn`:

```text
LDAP server
    |
    v
SearchRequest + SortRequestControl(cn)
    |
    v
Find matching entries
    |
    v
Sort by ordering matching rule of cn
    |
    v
Return SearchResultEntry items in order
    |
    v
SearchResultDone + SortResponseControl
```

Expected results:

| Order | UID | CN |
| ---: | --- | --- |
| 1 | `lan` | Lan Nguyen |
| 2 | `mai` | Mai Tran |
| 3 | `minh` | Minh Pham |

**Server-side sorting** means the directory server applies the sorting rules before sending results back to the client. The client does not need to download the entire result set to compare entries itself. However, server-side sorting **does not automatically paginate**, does not automatically raise size limits, and does not guarantee the server can sort every attribute.

### 1.1. Comparison with Sorting in Java

| Approach | Where sorting happens | Characteristics |
| --- | --- | --- |
| `list.sort(...)` | Client | Requires downloading all items to be sorted into the application |
| `Comparator.comparing(Person::getCn)` | Client | Uses Java comparison rules |
| Sorting each page in Java | Client, after each fetch | Sorts only within each page, producing no global order |
| Sort control + paged results | Directory server | Server sorts the result set and client receives pages if the server supports both |

If there are 10,000 entries and the client fetches the first page of 100 entries and calls `sort(...)`, the output is only sorted within those **100 fetched entries**. An entry that belongs first alphabetically might sit on another page and never appear on page one. Server-side sorting lets the server establish global ordering before splitting into pages.

### 1.2. When Should You Use Server-Side Sorting?

Appropriate when:

- The directory contains many entries and consistent ordering across the entire search set is required.
- The application needs to combine sorting with paged results.
- The LDAP schema/matching rule comparison semantics are the desired semantics.
- The server supports the control and can index/sort the sort keys.

Client-side sorting remains reasonable when the dataset is already bounded small and loaded in full, or when business-specific ordering cannot be expressed via LDAP matching rules. Do not assume one sorting approach fits every endpoint. Always determine the **result set**, **required ordering**, and **where processing cost should live**.

## 2. RFC 2891 and the Two LDAP Controls

RFC 2891 defines two controls:

| Control | OID | Role |
| --- | --- | --- |
| Sort Request Control | `1.2.840.113556.1.4.473` | Client asks the server to sort search results |
| Sort Response Control | `1.2.840.113556.1.4.474` | Server reports the outcome of the sort operation |

The request control carries a list of sort keys. Each key specifies:

- `attributeType`: attribute used for sorting.
- `orderingRule`: matching rule for comparison; optional—if omitted, the attribute's schema ordering matching rule is used.
- `reverseOrder`: reverses the sort direction; defaults to `false`.

The sort key list is ordered from **highest to lowest priority**. The server compares by the first key first; if two entries compare equal on that key, the server falls back to the next key.

### 2.1. Multiple Sort Keys Example

Suppose we want to sort by:

1. `sn` ascending.
2. If `sn` ties, sort by `givenName` ascending.
3. If still tied, sort by `uid` ascending.

```text
SortKeyList:
  1. sn
  2. givenName
  3. uid
```

Example:

| SN | Given name | UID |
| --- | --- | --- |
| Nguyen | An | an01 |
| Nguyen | Lan | lan02 |
| Nguyen | Lan | lan08 |
| Pham | Minh | minh01 |
| Tran | Mai | mai01 |

The final `uid` sort key stabilizes ordering when names collide. This is a useful **tie-breaker** for pagination, provided `uid` has valid values and is unique within the search scope.

### 2.2. Response Control Is Independent of Search Results

A crucial rule in RFC 2891: **the sort result code is independent of the LDAP Search operation's result code**.

```text
SearchResultDone:
  LDAP operation result = success (0)
  SortResponseControl:
    sortResult = noSuchAttribute (16)
```

The Search can complete and return entries even though the server failed to sort by the requested key. If the client only checks that the LDAP operation succeeded without throwing, it can mistake unsorted results for sorted results.

Therefore, **you must inspect `SortResponseControl`**. Never infer that results were sorted merely because the search threw no exception, the list happens to look ordered, or the server returned `SearchResultDone success`.

## 3. Sort Keys and Schema Matching Rules

The server does not necessarily compare attributes the same way Java calls `String.compareTo(...)`. The LDAP sort control uses the **ordering matching rule** associated with the attribute type or the rule explicitly supplied by the client.

| Attribute | Expected data type | What to verify |
| --- | --- | --- |
| `cn` | Directory String | Ordering rule and case-sensitivity comparison |
| `sn` | Directory String | Surname ordering rule |
| `uid` | Directory String | Identifier comparison rules |
| `employeeNumber` | Integer or Directory String depending on schema | If stored as a string, ordering may be lexical |
| `modifyTimestamp` | Generalized Time | Whether the server has the corresponding ordering matching rule |

### 3.1. String Order Differs from Numeric Order

If `employeeNumber` is stored as a string:

```text
2
10
100
20
```

Lexicographical sorting can yield:

```text
10
100
2
20
```

If business logic requires numeric order, the attribute needs a numeric syntax and ordering matching rule. **Converting to a Java number after reading does not change how the server already sorted the entries**.

### 3.2. Default Ordering Rule

When the request omits `orderingRule`, the server uses the schema-defined ordering matching rule for that attribute. This is usually the right choice because the directory knows the syntax and comparison semantics of its data.

Do not pick a matching rule OID arbitrarily. If the rule is incompatible with the attribute type, the server may return `inappropriateMatching (18)`. If the attribute does not exist or is unrecognized, you may encounter `noSuchAttribute (16)` or another server-specific error.

### 3.3. Missing Values and Multi-Valued Attributes

RFC 2891 states that an entry missing a value for a sort key is treated as having a `NULL` value. For a sort key:

- In ascending order, `NULL` values sort after valid values.
- In reverse order, `NULL` values may sort before valid values.

If a sort key attribute has multiple values, RFC 2891 states the server should use the **lowest value** according to the attribute's ordering rule, unless another control affects ordering.

Consequently, avoid using a multi-valued attribute as a sort key when business logic expects a single primary value that the schema does not unambiguously enforce.

## 4. `SortControlExchange` in Spring LDAP 4.1+

Spring LDAP **4.1** introduced:

- `org.springframework.ldap.control.SortControlExchange`
- `org.springframework.ldap.control.ControlExchangeDirContextProcessor`

`SortControlExchange` pairs the request control and response control. `ControlExchangeDirContextProcessor` attaches the request control to `LdapContext` before the search and retrieves the response control afterward.

This is the API recommended by Spring LDAP to replace the deprecated `SortControlDirContextProcessor`.

### 4.1. Example: Finding Employees Sorted by CN

Assume `LdapContextSource` is configured with base `dc=example,dc=org`. We search for `inetOrgPerson` entries under `ou=people` and ask the server to sort by `cn`:

```java
import java.util.List;
import javax.naming.NamingException;
import javax.naming.directory.SearchControls;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;
import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;
import org.springframework.ldap.core.LdapTemplate;

public List<PersonSummary> findPeopleSortedByCn(
        LdapTemplate ldapTemplate) throws NamingException {

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(
            new String[] {"uid", "cn", "sn", "mail"});
    controls.setCountLimit(200);
    controls.setTimeLimit(3_000);

    SortControlExchange exchange =
            new SortControlExchange("cn", "uid");

    ControlExchangeDirContextProcessor<SortControl, SortResponseControl>
            processor =
            new ControlExchangeDirContextProcessor<>(exchange);

    List<PersonSummary> people = ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            personSummaryMapper(),
            processor);

    SortResponseControl response = processor.getExchange().getResponse();
    if (response == null || !response.isSorted()) {
        throw new IllegalStateException(
                "LDAP server did not confirm the requested sort");
    }
    return people;
}
```

This example follows the Spring LDAP 4.1+ API. `personSummaryMapper()` is an application-defined mapper returning DTOs; its implementation is omitted to keep focus on the control.

**Key points to understand:**

- `new SortControlExchange("cn", "uid")` declares the sort attributes in priority order.
- `ControlExchangeDirContextProcessor` executes the request/response control lifecycle.
- `LdapTemplate.search(..., processor)` invokes the processor around the search operation.
- `processor.getExchange().getResponse()` retrieves the received response control.
- If the response is missing or `isSorted()` does not succeed, the application must not return the list claiming it is "sorted".

`SortResponseControl.isSorted()` can throw `NamingException` when the sort result is an error. In a real service, translate this into an appropriate business or infrastructure exception while preserving the result code for observability.

### 4.2. Create a Fresh Processor per Search

Never store a `ControlExchangeDirContextProcessor` or an exchange holding an old response in a singleton field and reuse it across requests. The processor holds the response control state for a single search; instantiating a new one per search prevents mixing responses across concurrent queries.

### 4.3. Explicit Response Verification

```java
SortResponseControl response = processor.getExchange().getResponse();

if (response == null) {
    throw new IllegalStateException(
            "Directory omitted the sort response control");
}

if (response.getResultCode() != 0) {
    String failedAttribute = response.getAttributeID();
    throw new IllegalStateException(
            "LDAP sort failed; resultCode="
                    + response.getResultCode()
                    + ", attribute="
                    + failedAttribute);
}
```

Result code `0` means sorting succeeded. If the response control is absent, RFC 2891 recommends the client assume the sort control was ignored. Never silently fall back to unsorted data if your API contract guarantees strict ordering.

## 5. Older Spring LDAP: `SortControlDirContextProcessor`

In Spring LDAP versions prior to 4.1, you may encounter:

```java
import org.springframework.ldap.control.SortControlDirContextProcessor;
```

Example:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});

SortControlDirContextProcessor processor =
        new SortControlDirContextProcessor("cn");

List<PersonSummary> people = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        personSummaryMapper(),
        processor);

if (!processor.isSorted()) {
    throw new IllegalStateException(
            "LDAP server did not sort the results");
}
```

`SortControlDirContextProcessor` exposes `isSorted()` and `getResultCode()` to inspect the response. This class is stateful, so **create a new instance for each search**.

**Version note:** this API exists in Spring LDAP 3.3, but was deprecated in Spring LDAP 4.1 and replaced by `SortControlExchange` with `ControlExchangeDirContextProcessor`. When using Spring Boot, verify the Spring LDAP version managed by the BOM before picking imports; never mix 4.1+ examples into a 3.x-only project.

## 6. Criticality: Must the Server Sort or May It Ignore?

The sort request control has a **criticality** flag:

| Criticality | Behavior when server lacks support or cannot sort |
| --- | --- |
| `TRUE` | Server must perform the sort or reject the search; must not return results as if sorted |
| `FALSE` | Server may ignore the sort control and return unsorted search results |

If sorting is mandatory under your API contract, use a fail-closed policy: never return results that have not been confirmed sorted.

### 6.1. JNDI `SortControl` When Explicit Criticality Is Needed

JNDI provides `javax.naming.ldap.SortControl`:

```java
import javax.naming.ldap.Control;
import javax.naming.ldap.LdapContext;
import javax.naming.ldap.SortControl;
import javax.naming.ldap.Control;
import javax.naming.ldap.SortKey;

SortControl sortControl = new SortControl(
        new SortKey[] {
            new SortKey("sn"),
            new SortKey("givenName"),
            new SortKey("uid")
        },
        Control.CRITICAL);

LdapContext context = (LdapContext) contextSource.getReadOnlyContext();
try {
    context.setRequestControls(new Control[] {sortControl});
    // Execute context.search(...), consume NamingEnumeration completely,
    // then retrieve context.getResponseControls().
} finally {
    context.close();
}
```

This is a direct JNDI example demonstrating creating the control with explicit criticality. When using `LdapTemplate`, prefer your version's control-exchange API; if you need custom criticality parameters not exposed by a wrapper, implement a custom `ControlExchange` or appropriate `DirContextProcessor`.

### 6.2. `SortControlExchange` and Criticality

The public constructor of `SortControlExchange` accepts the list of attribute names to sort by. It is a convenient abstraction for exchanging requests/responses; if a use case requires lower-level parameter control such as reverse `SortKey`, matching rules, or specific criticality, check your Spring LDAP version's API and construct a custom JNDI request control if needed.

Never infer criticality solely from the server returning results. Regardless of the control's criticality, **the response control must still be checked** before claiming results are sorted.

## 7. Descending Order and Custom Matching Rules

JNDI's `SortKey` lets you specify ascending/descending direction and a matching rule:

```java
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortKey;

SortKey[] keys = {
    new SortKey("modifyTimestamp", false, null),
    new SortKey("uid", true, null)
};

SortControl sortControl = new SortControl(
        keys,
        Control.CRITICAL);
```

Meaning:

- `modifyTimestamp` descending (most recent first).
- On timestamp ties, `uid` ascending.
- `null` for the matching rule means using the attribute's schema-default ordering matching rule.

If a specific matching rule is required, pass its name or OID:

```java
SortKey lastNameKey = new SortKey(
        "sn",
        true,
        "2.5.13.3");
```

The OID in the example is a common matching rule; **use it only when supported by your server and compatible with the attribute's syntax**. Never blindly copy an OID from an example into every schema.

### 7.1. Multiple Keys with Different Directions

Business example:

1. Priority descending on an attribute with an appropriate ordering rule.
2. Creation date ascending.
3. UID ascending for stability.

```java
SortKey[] keys = {
    new SortKey("priority", false, null),
    new SortKey("createTimestamp", true, null),
    new SortKey("uid", true, null)
};
```

Attribute names and matching rules must exist in the schema. If `priority` is stored as a string, the server may sort lexically instead of numerically; check syntax before using it.

## 8. Server-Side Sort and Paged Results

The sort control and paged results are **two independent controls**:

- RFC 2891: sorts the entire result set.
- RFC 2696: splits the result set into pages and continues via cookies.

When combined, RFC 2891 requires the sort key list to be sent in **every SearchRequest of the same paging sequence** and **remain unchanged** across requests. The server must sort the entire result set before returning pages; sorting each page individually would break global ordering.

```text
Search page 1: filter F, sort cn+uid, page size 100
       |
       v
Server sorts entire result set
       |
       v
Return entries 1..100 + cookie A + sort response
       |
       v
Search page 2: filter F, sort cn+uid, cookie A
       |
       v
Return entries 101..200 + cookie B + sort response
       |
       v
Continue until cookie is empty
```

### 8.1. Do Not Sort Each Page After Receiving It

Wrong:

```text
Page 1 -> client sorts 100 entries
Page 2 -> client sorts 100 entries
Page 3 -> client sorts 100 entries
```

This does not guarantee global ordering across pages.

Right:

```text
Server sorts entire result set
       |
       v
Server splits into page 1, page 2, page 3
       |
       v
Client reads each page by cookie
```

### 8.2. Connections and Cookies

Paged results rely on server-issued cookies. To continue a paging sequence, the client must follow server/provider requirements for reusing connections/contexts. Spring LDAP provides `SingleContextSource` to execute multiple searches over the same context:

```java
SingleContextSource.doWithSingleContext(
        contextSource,
        operations -> {
            // Create paged-results processor.
            // Keep sort key list identical in every iteration.
            // Search next page with cookie from previous response.
            return readAllPages(operations);
        });
```

This is abbreviated code; cookie/processor details depend on your Spring LDAP version's paging API. When using `PagedResultsControlExchangeDirContextProcessor` (Spring LDAP 4.1+), keep the sort key list identical throughout the loop and inspect the sort response on each response page as required by your server.

**Never change sort keys between pages** of the same result set. To switch from `cn` to `uid`, start a new search/paging sequence.

### 8.3. Sorting Does Not Bypass Result Limits

Server-side sorting does not override:

- Client `countLimit`.
- Server administrative size limits.
- Search time limits.
- ACLs and read permissions.
- Server resource limits.

A search with a sort control can still return `sizeLimitExceeded` or `timeLimitExceeded`. Paging must never be viewed as a way to bypass permissions or evade administrative limits.

## 9. Sort Keys, Tie-Breakers, and Pagination Stability

If sorting by `cn` when multiple people share the same CN, ordering among them can be unstable without a secondary key. When combined with pagination, this can shift entries across pages on subsequent queries, or cause duplicates/omissions when data changes.

Choose a stable secondary key:

```java
SortControlExchange exchange =
        new SortControlExchange("cn", "uid");
```

If `uid` is unique within the naming context, it serves as a better tie-breaker. If multiple OUs can share the same UID, choose an attribute or key unique across the search scope.

**Stable sorting is not the same as a consistent snapshot.** If the directory changes between pages, the result set can still shift depending on server and controls; RFC 2696 does not automatically create a transactional snapshot of the entire result set.

## 10. Search Scope and Sort Keys

Sorting applies only to entries that match the base, scope, and filter.

| Search scope | Entries considered |
| --- | --- |
| `OBJECT_SCOPE` | Only the entry at the base itself |
| `ONELEVEL_SCOPE` | Direct child entries |
| `SUBTREE_SCOPE` | Base and all entries beneath it |

Example:

```java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(
        new String[] {"uid", "cn", "sn"});
```

If using `ONELEVEL_SCOPE` on `ou=people` while users reside under `ou=contractors,ou=people`, those users are outside the result set and will not be sorted or returned. When entries appear missing, check base/scope/filter before suspecting the sort control.

### 10.1. Sort Keys Do Not Have to Be Returned Attributes

The server can sort by an attribute even if the client omits it from returning attributes. However:

- If the mapper needs to display the value, request that attribute.
- If you want to verify tie-breakers client-side, request the corresponding attribute.
- Do not return sensitive attributes merely because they are sort keys; consider ACLs and ordering side channels.

## 11. Server Limitations, Indexes, and Performance

Server-side sorting offloads sorting work to the directory server; that does not make it free. The server may have to gather, compare, and sort many entries before returning results.

Contributing factors:

- Number of entries matching the filter.
- Whether the sort key has an appropriate index.
- Schema and matching rules.
- Number of sort keys.
- Number of values in multi-valued attributes.
- Server load, memory, and administrative limits.
- Search scope and filter selectivity.

Some directories have special requirements or optimizations for sort-key indexes; others reject sorting on unsupported attributes. Index configuration is **server-specific**, not created via Spring Data LDAP annotations.

### 11.1. Optimize Before Raising Limits

If sorting is slow:

1. Narrow the base DN and search scope.
2. Use selective filters leveraging equality/substring indexes.
3. Request only needed response attributes.
4. Reduce the number of sort keys if business rules allow.
5. Check the sort key's ordering rule and index on the server.
6. Measure latency and server logs before and after changes.

Do not blindly increase timeouts or count limits. Sorting a massive set can exhaust directory CPU/memory and degrade service for other clients.

### 11.2. Security Boundaries

RFC 2891 notes that server-side sorting can be combined with varying filters to incrementally extract a large dataset even when the server enforces an administrative limit per search. Therefore:

- Maintain strict ACLs on entries and attributes.
- Keep administrative limits enforced on the server.
- Do not let clients freely choose arbitrary sort keys or filter on sensitive attributes.
- Apply rate limits and monitor large searches.
- Never use sort controls as a workaround to bypass result limits.

## 12. Sort Control Is Not Java Sort or Spring Data `Sort`

These concepts share the word "sort" but are not equivalent:

| Mechanism | Layer | Sends an LDAP sort control? |
| --- | --- | --- |
| `list.sort(comparator)` | Java client | No |
| `Comparator.comparing(Person::getCn)` | Java client | No |
| Spring Data `Sort`/repository abstraction (if module/version supports it) | Spring Data | Do not assume it does |
| JNDI `SortControl` | LDAP protocol client | Yes |
| Spring LDAP `SortControlExchange` | LDAP protocol client | Yes |
| Spring LDAP `SortControlDirContextProcessor` (legacy API) | LDAP protocol client | Yes |

A repository method returning ordered results does not prove a server-side sort control was sent. When control verification is required, inspect the response control or observe the LDAP request in integration tests.

For explicit sort control usage, `LdapTemplate` and `DirContextProcessor` are the clear integration points. Never assume `Pageable`/`Sort` from an arbitrary Spring Data module translates into RFC 2891 controls unless confirmed by documentation and your exact version.

## 13. Common Sort Error Codes

The sort response control carries its own result code. Notable RFC 2891 codes:

| Result code | Name | Common meaning |
| ---: | --- | --- |
| 0 | `success` | Server sorted by the requested keys |
| 1 | `operationsError` | Internal processing error |
| 3 | `timeLimitExceeded` | Could not finish sorting within allowed time |
| 8 | `strongAuthRequired` | Server requires stronger authentication to return sorted results |
| 11 | `adminLimitExceeded` | Administrative limit exceeded |
| 16 | `noSuchAttribute` | Unrecognized sort attribute |
| 18 | `inappropriateMatching` | Incompatible matching rule |
| 50 | `insufficientAccessRights` | Insufficient permissions to return sorted results |
| 51 | `busy` | Server overloaded |
| 53 | `unwillingToPerform` | Server cannot or refuses to perform sorting |
| 80 | `other` | Other error |

This is the **sort result code inside the response control**, which may differ from the LDAP operation result code of the `SearchRequest`. Log both when provided by the server.

## 14. Handling When the Server Does Not Support Sorting

A server may not support RFC 2891 at all, or may support the control while rejecting a specific attribute/matching rule.

### 14.1. APIs Requiring Guaranteed Order

For example, exporting data in strict order for reconciliation:

- Send the sort control.
- Inspect the response control.
- If the response is missing or the sort result fails, **do not return results as if sorted**.
- Return an appropriate error or switch to another guaranteed processing path.

### 14.2. APIs Where Order Is Only Best-Effort

For example, suggestion lists:

- Unsorted results may be acceptable if the contract permits.
- Record explicitly that fallback occurred.
- If sorting in Java, do so only after fetching **the complete result set to be sorted**.
- Never sort individual pages and claim the entire directory was sorted.

### 14.3. Client-Side Fallbacks Must Be Bounded

If falling back client-side:

- Cap the number of fetched entries.
- Never load an unbounded DIT.
- Never fall back for authorization-sensitive or compliance data where ordering/completeness is mandatory.
- Measure and log `server-sort-success` vs. `client-sort-fallback` states.

## 15. Testing Server-Side Sorting

Unit tests for DTO creation do not prove the LDAP server performed sorting. Integration tests against a control-supporting directory or test server are required.

### 15.1. Preparing Out-of-Order Test Data

Seed entries intentionally out of order:

```ldif
dn: uid=person03,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: person03
cn: Tran Mai
sn: Tran

dn: uid=person01,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: person01
cn: Nguyen Lan
sn: Nguyen

dn: uid=person02,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: person02
cn: Pham Minh
sn: Pham
```

Searching with ascending `cn` must return:

```text
Nguyen Lan
Pham Minh
Tran Mai
```

Do not seed data already sorted, as such a test could pass even when the server ignores the control.

### 15.2. Inspecting the Response Control

Integration tests should:

1. Send a search with sort keys.
2. Read the search result enumeration completely.
3. Verify the response control is present.
4. Confirm `SortResponseControl.isSorted()` is true or result code is 0.
5. Verify actual entry order.
6. Test nonexistent sort keys or invalid matching rules against the test server, verifying the app does not report success.

### 15.3. Testing Criticality

With direct JNDI:

- Criticality `TRUE` on an unsupported server: expect the server to reject the search with `unavailableCriticalExtension`.
- Criticality `FALSE`: server may ignore the sort control and return unsorted results.

Do not merely assert that entries were returned. Verify both the operation result and the sort response.

### 15.4. Testing Combined with Paging

Create at least a few hundred entries and:

- Use a small page size to span multiple pages.
- Keep the sort key list identical across every page request.
- Verify the combined results across all pages preserve global ordering.
- Inspect the sort response control on each page if sent by the server.
- Test changing sort keys between pages in a negative test and verify the application forbids it.
- Simulate data changes between pages to understand snapshot limitations.

### 15.5. Testing Edge Cases

| Scenario | Expectation to verify |
| --- | --- |
| Two entries with identical CN | Secondary sort key provides stable ordering |
| Entry missing CN | NULL placement matches RFC and sort direction |
| Multi-valued attribute | Server uses proper ordering rule, lowest value per RFC if applicable |
| String sort key containing digits | Order matches syntax/matching rule, not assumed numeric |
| Sort key absent from schema | Response control reports appropriate error |
| Account lacks sort permission | Server may reject with permission error |
| Directory lacks control support | Never claim results are sorted |
| Search exceeds time/size limit | Handled independently from sort response |
| Paged result | Sort key list stays unchanged across pages |

## 16. Common Errors

| Symptom | Cause | How to fix |
| --- | --- | --- |
| List looks sorted but response control is absent | Server ignored control or provider omitted response | Do not treat as confirmed; check criticality/server support |
| Search succeeds while sort fails | Search result and sort result are independent codes | Check `SortResponseControl` |
| `unavailableCriticalExtension` | Server does not support critical control or cannot execute it | Check product/version/configuration |
| `noSuchAttribute (16)` | Sort key missing/unrecognized in schema | Check attribute type and spelling |
| `inappropriateMatching (18)` | Ordering rule incompatible with syntax | Remove custom matching rule or pick a compatible rule |
| Numeric-string results in unexpected order | Attribute stored as string, lexical ordering | Fix schema/data model or use numeric type |
| Entries missing CN appear at end/start | NULL sort key value per RFC rules | Handle null per business rules |
| Two entries with identical CN swap positions across calls | Missing tie-breaker | Add stable key such as UID |
| First page lacks smallest name | Client sorted per page or server did not sort globally | Use sort control properly combined with paging |
| Very slow sort | Large result set, missing index, many keys | Narrow query, inspect indexes and server logs |
| Repository returns unsorted results | Repository abstraction does not send desired control | Use `LdapTemplate`/control processor or verify implementation |
| `SortControlDirContextProcessor` deprecated | Using old Spring LDAP API in 4.1+ | Migrate to `SortControlExchange`/`ControlExchangeDirContextProcessor` |
| `getResponse()` is null | Server/provider omitted sort response control | Treat as unconfirmed; verify support and request control |
| Stale response control read again | Reusing stateful processor | Instantiate a fresh processor per search |
| Sorting by unreturned attribute | Confusing sort key with returning attributes | Sort key need not be returned, but add to projection if mapper needs it |
| Using sort to incrementally drain entire directory | Abusing control to bypass administrative limits | Enforce ACLs, server limits, rate limits, and query controls |

## 17. Practice Exercises

**Question 1.** You need to sort employees by `sn`, then `givenName`, and finally `uid`. Explain the priority order of the three sort keys.

*Hint:* The first sort key has highest priority. Subsequent keys are evaluated only when preceding keys compare equal.

**Question 2.** Search returns LDAP result code `success` while `SortResponseControl` reports `noSuchAttribute (16)`. May the API declare the data sorted?

*Hint:* No. Sort result is independent of search result; always inspect the response control.

**Question 3.** What is the difference between criticality `TRUE` and `FALSE` when the server does not support the sort control?

*Hint:* TRUE requires the server to execute the sort or reject the search; FALSE lets the server ignore the control and return unsorted results.

**Question 4.** An entry has two `mail` values. When sorting by `mail`, can you assume the server uses the first value?

*Hint:* No. The RFC specifies the server should use the lowest value per the ordering rule for multi-valued attributes unless another control dictates otherwise.

**Question 5.** You sort page 1, page 2, and page 3 individually in Java. Does that guarantee global ordering?

*Hint:* No. You must sort the entire set before paging, e.g., server-side sort control combined with paged results per RFC.

**Question 6.** The server returns entries without a `SortResponseControl`. Can you assume the control succeeded?

*Hint:* No. RFC 2891 recommends the client assume the control was ignored if the response control is absent.

**Question 7.** `employeeNumber` is stored as a string. Why might `10` sort before `2`?

*Hint:* The server applies the schema's ordering matching rule; strings may be compared lexically. Numeric syntax/matching rules are needed for numeric order.

**Question 8.** A search across the entire naming context with a broad filter sorted by `cn` takes several seconds. List investigation steps before increasing timeouts.

*Hint:* Narrow base/scope/filter, check sort key index, matched entry count, matching rule, and server logs.

**Question 9.** In Spring LDAP 4.1+, which classes replace `SortControlDirContextProcessor`?

*Hint:* `SortControlExchange` paired with `ControlExchangeDirContextProcessor`.

**Question 10.** Why is adding `uid` after `cn` helpful when paginating a directory?

*Hint:* Multiple entries may share the same CN. UID provides a more stable secondary order within the naming context if unique.

## 18. Key Takeaways

- **Server-side sort** is an LDAP control under **RFC 2891**, not a Java `Comparator` and not automatically equivalent to Spring Data `Sort`.
- Request OID is **`1.2.840.113556.1.4.473`**, response OID is **`1.2.840.113556.1.4.474`**.
- Sort keys are declared from highest to lowest priority; the server uses the schema ordering matching rule if the client specifies none.
- Missing values are treated as NULL; multi-valued attributes follow specific RFC sorting rules.
- **Search success does not prove sort success.** Always read `SortResponseControl` and confirm only when result code is 0 / `isSorted()` is true.
- If the response control is missing, assume the sort control was ignored; never treat the list as sorted.
- Criticality TRUE forces the server to sort or reject the search; FALSE allows the server to ignore the control.
- Spring LDAP 4.1+ recommends `SortControlExchange` + `ControlExchangeDirContextProcessor`; `SortControlDirContextProcessor` is deprecated.
- When combining with RFC 2696 paged results, keep the sort key list identical in every page request; the server must sort the whole result set rather than each page individually.
- Sort controls do not replace size/time limits, ACLs, indexes, or administrative policies; sorting large sets can be resource-intensive.
- Add a stable tie-breaker if consistent ordering is needed; sorting does not create a snapshot when the directory mutates.

**Official references:**

- [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891): request/response controls, criticality, sort results, multiple sort keys, NULL values, and paging interaction.
- [Spring LDAP API — SortControlExchange](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/SortControlExchange.html): API introduced in Spring LDAP 4.1 to manage sort requests/responses.
- [Spring LDAP API — ControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html): attaching request controls and reading response controls via `DirContextProcessor`.
- [Spring LDAP API — SortControlDirContextProcessor](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/SortControlDirContextProcessor.html): sort processor API in the Spring LDAP 3.3 line; deprecated as of 4.1.
- [Java API — SortControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/SortControl.html): JNDI sort request control and criticality.
- [Java API — SortKey](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/SortKey.html): attribute ID, sort direction, and matching rule.
- [Java API — SortResponseControl](https://docs.oracle.com/en/java/javase/17/docs/api/java.naming/javax/naming/ldap/SortResponseControl.html): `isSorted()`, result code, and failed attribute.
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html): integrating request/response controls via processors.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): cookies and LDAP result pagination.
- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): repository abstraction and LDAP operations.
