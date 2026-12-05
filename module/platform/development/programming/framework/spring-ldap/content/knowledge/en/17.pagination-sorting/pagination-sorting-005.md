# SortControlDirContextProcessor and Sort Keys in Spring LDAP

When searching for a list of users in a directory service, results may appear in a different order across consecutive queries. If the application wants to display a directory sorted by name or combine pagination with sorting, setting an LDAP filter alone is not enough. **Spring LDAP** supports requesting **server-side sorting** via an LDAP control; in earlier versions, the commonly encountered class is `SortControlDirContextProcessor`.

This lesson belongs to the **Pagination and Sorting** chapter and focuses on choosing **sort keys**, applying `SortControlDirContextProcessor` with `LdapTemplate`, verifying whether the server actually sorted the results, understanding LDAP schema limitations, and combining sorting properly with pagination. The end of the lesson also introduces the replacement API provided since Spring LDAP 4.1 to avoid depending on the deprecated class.

## 1. Why Sort on the LDAP Server?

Suppose the directory contains three users:

```ldif
dn: uid=u03,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Chi
sn: Tran
uid: u03

dn: uid=u01,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: An
sn: Nguyen
uid: u01

dn: uid=u02,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
cn: Binh
sn: Le
uid: u02
```

With the filter `(objectClass=inetOrgPerson)`, a regular LDAP search **does not guarantee** entries are returned in `uid`, `cn`, or DN order. If the UI needs results sorted by `cn`, the application has two options:

| Approach | Where Is Data Sorted? | Limitations |
| --- | --- | --- |
| Fetch all entries then use a Java `Comparator` | Application side | Must download the entire result set; uses more memory; hard to combine cleanly with server-side count limits and pagination. |
| Send LDAP **Server Side Sort Control** | LDAP server side, before returning results | Server must support the control and an appropriate matching rule; must inspect the sort response. |

With many entries and server-side pagination, the sort control is usually the appropriate choice. However, requesting sorting **does not automatically make a 100-entry capped query complete**, nor does it create pagination on its own.

## 2. What Is a Sort Key?

A **sort key** is the *LDAP attribute name* that the server uses as the sorting criterion. For example:

- `cn`: the entry's common name;
- `sn`: the user's surname;
- `uid`: the user identifier if the directory/schema supports sorting on it;
- `givenName`: given name, when the schema and server allow the corresponding ordering.

When sorting by `cn`, the sample values may appear in the order `An`, `Binh`, `Chi`. Actual ordering of uppercase/lowercase letters, Vietnamese diacritics, and special characters depends on the **ordering matching rule**, schema, and server implementation. Do not assume it matches Java's `String.compareTo()` or `Collator`.

### Distinguishing Sort Keys from Filters and Returning Attributes

| Concept | Example | Purpose |
| --- | --- | --- |
| Search filter | `(objectClass=inetOrgPerson)` | Selects **which entries** match. |
| Search base | `ou=people` | Specifies the **tree branch** to search. |
| Returning attributes | `cn`, `uid` | Selects **which fields** are returned to the application. |
| Sort key | `cn` | Asks the server to **order** results by this attribute. |

A sort key can be used by the server even if the attribute is omitted from returning attributes, though to display or verify the order you should request that attribute back. Read permissions and server policies can still restrict sorting capabilities.

Do not pass `"cn ASC"` or `"sn DESC"` as the sort key to `SortControlDirContextProcessor(String)`: this API expects an **attribute name**, not SQL syntax.

## 3. How Does the LDAP Server Side Sort Control Work?

RFC 2891 defines two LDAP controls:

| Control | OID | Role |
| --- | --- | --- |
| **Sort request** | `1.2.840.113556.1.4.473` | Client requests search results sorted by one or more sort keys. |
| **Sort response** | `1.2.840.113556.1.4.474` | Server reports whether sorting succeeded, along with a result code. |

An overall request flow:

```text
Application
  ├─ base: ou=people
  ├─ filter: (objectClass=inetOrgPerson)
  └─ sort request: key = cn
           │
           ▼
LDAP server supporting sort control
  ├─ applies filter, search scope, and limit policies
  ├─ uses ordering rule to sort results
  └─ returns entries along with sort response control
           │
           ▼
Spring LDAP reads results and sort status
```

Three points to remember:

1. A search can succeed at the protocol level while **the sort request fails**. The sort result code is reported **separately** in the sort response control.
2. If the server does not support the sort control and the request is marked **critical**, the server must reject it instead of silently returning unsorted data. If non-critical, the server may ignore the control.
3. If the sort response control is missing, the application **must not assume** the server sorted the results.

Code `0` in the sort response means success. Other codes may indicate attribute, matching rule, access permission, or administrative limit errors; details appear in the error-handling section.

## 4. Using SortControlDirContextProcessor with LdapTemplate

`SortControlDirContextProcessor` lives in `org.springframework.ldap.control`. It implements `DirContextProcessor` to attach the request control before the search and parse the response control afterward. This API exists in Spring LDAP 3.x and remains present in some 4.x releases; **starting in Spring LDAP 4.1, the class is marked deprecated**, with the newer alternative covered in section 8.

Key methods:

| API | Meaning |
| --- | --- |
| `new SortControlDirContextProcessor("cn")` | Requests sorting by a single attribute, `cn`. |
| `setCritical(true)` | Marks the sort control as required (inherited method). |
| `isSorted()` | Checks whether the response confirmed the server sorted the results. |
| `getResultCode()` | Reads the result code from the sort response control. |
| `getSortKey()` | Reads the **configured attribute name**, not an entry's attribute value. |

**Important:** This class is **stateful**; create a new instance for each search. Never declare a singleton `SortControlDirContextProcessor` shared across threads.

### Java Example: Finding Users Sorted by cn

Suppose `ContextSource` has base DN `dc=example,dc=org`, `LdapContextSource` is configured, and an `LdapTemplate` with search permissions is created. The example below sorts by `cn`:

```java
import java.util.List;
import javax.naming.directory.Attribute;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.SortControlDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public class SortedPeopleSearch {
    private final LdapTemplate ldapTemplate;

    public SortedPeopleSearch(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findNamesSortedByCn() {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {"cn"});
        controls.setTimeLimit(5_000); // 5,000 ms

        SortControlDirContextProcessor sort =
                new SortControlDirContextProcessor("cn");

        // Avoid silently accepting an unsorted list.
        sort.setCritical(true);

        AttributesMapper<String> mapper = attrs -> {
            Attribute cn = attrs.get("cn");
            return cn == null ? "(missing cn)" : cn.get().toString();
        };

        List<String> names = ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                mapper,
                sort);

        if (!sort.isSorted()) {
            throw new IllegalStateException(
                    "LDAP server did not confirm sorting; result code = "
                            + sort.getResultCode());
        }

        return names;
    }
}
```

**Part-by-part explanation:**

1. `SearchControls.SUBTREE_SCOPE` limits the search scope to the subtree under `ou=people`. Because `ContextSource` already has base `dc=example,dc=org`, the string `ou=people` is a relative DN.
2. `setReturningAttributes(new String[] {"cn"})` limits the returned attributes; this is distinct from limiting the entry count.
3. `new SortControlDirContextProcessor("cn")` specifies the attribute the server should sort by.
4. `setCritical(true)` requires the server to reject the request if it cannot support the control, preventing the application from inadvertently displaying unsorted results as sorted.
5. The `ldapTemplate.search(base, filter, controls, mapper, processor)` overload lets `DirContextProcessor` configure and inspect LDAP controls.
6. `isSorted()` is checked **after the search completes**, never called beforehand as a final result.

If the server rejects a critical control, `search(...)` may **throw an exception before returning a list**. In that case the `if (!sort.isSorted())` branch does not execute; handle the search error at the service/API layer according to business requirements. Never infer that results are sorted simply because no exception occurred if the server returned no sort confirmation.

> **Note:** Some servers lack an ordering rule for an attribute or disallow sorting due to resource limits. Verify server-side sort support, schema, and permissions in your deployment environment rather than assuming `cn` is always sortable.

## 5. Checking Responses and Handling Sort Errors

Every LDAP search has its own result; the sort response control also carries a separate **sortResult**. With `SortControlDirContextProcessor`, inspect both `isSorted()` and `getResultCode()`:

```java
SortControlDirContextProcessor sort =
        new SortControlDirContextProcessor("sn");

// Read values only after calling ldapTemplate.search(..., sort):
if (sort.isSorted()) {
    // Confirmed that the server sorted by sn.
} else {
    int sortCode = sort.getResultCode();
    // Record the error code or missing response status,
    // and handle per application policy.
}
```

Common RFC 2891 sort error codes:

| Code | Result Name | Interpretation |
| --- | --- | --- |
| `0` | `success` | Server confirmed sorting succeeded as requested. |
| `3` | `timeLimitExceeded` | Could not finish sorting within the time limit. |
| `11` | `adminLimitExceeded` | Exceeded resource/administrative limits allocated for sorting. |
| `16` | `noSuchAttribute` | Sort key is unrecognized by the server. |
| `18` | `inappropriateMatching` | Ordering matching rule is invalid or incompatible with the attribute. |
| `50` | `insufficientAccessRights` | Not permitted to perform the sort request. |
| `53` | `unwillingToPerform` | Server refuses to perform sorting under current conditions. |

Sometimes no sort response control is received at all (for example, the server ignored a non-critical control or the search failed before constructing a response); in that case `isSorted()` does not confirm success. In some implementations, `getResultCode()` may retain an initial sentinel such as `-1` when no response was received. **Never treat `-1` as a standard LDAP result code**.

Another cause is **lack of server support for the control**. You can inspect the Root DSE `supportedControl` attribute to see whether the server advertises OID `1.2.840.113556.1.4.473`. However, advertising the OID does not prove every attribute can serve as a sort key; you still must inspect the sort response.

### Criticality Determines Behavior When Unsupported

| Criticality | When Server Does Not Support Sort Control | What the Application Must Do |
| --- | --- | --- |
| `true` | Server returns an error such as `unavailableCriticalExtension` per RFC. | Catch the appropriate exception and report that the feature is unavailable. |
| `false` | Server may ignore the sort request and return an unsorted list. | Check `isSorted()`; never label results as "sorted" without confirmation. |

Do not use `try/catch(Exception)` to fall back to sorting each page individually after an LDAP sort error: if each page is sorted in isolation, global order will be wrong.

## 6. Choosing Sort Keys and Data Ordering

### 6.1. Choosing Sortable Attribute Names

A sort key must be a **schema-valid attribute description**, and the server must have a compatible **ordering matching rule** to compare values. An attribute usable in an equality filter is not guaranteed to support the ordering you expect.

Directory examples:

- `sn`: may be appropriate for sorting by surname when the directory supports ordering on this attribute.
- `cn`: suitable for sorting by display name, though behavior with Vietnamese diacritics, casing, and multi-valued attributes must be tested.
- `uid`: often useful as a secondary tie-breaker if supported by the server, especially when multiple people share the same display name.
- Binary attributes such as `jpegPhoto` are generally unsuitable as sort keys.

Never take a raw sort key string directly from an HTTP parameter and attach it to a request control unchecked. Enforce an **allowlist** of attribute names verified against your schema and server:

```java
import java.util.Set;

Set<String> allowed = Set.of("cn", "sn", "uid");
if (!allowed.contains(sortKeyFromUser)) {
    throw new IllegalArgumentException("Unsupported sort key");
}

SortControlDirContextProcessor sort =
        new SortControlDirContextProcessor(sortKeyFromUser);
```

This snippet uses `Set.of` and therefore requires Java 9+. `sortKeyFromUser` here is an input already extracted from a method call or request; it must be assigned before running this snippet. An allowlist both prevents invalid requests and helps the application guard against expensive sorts.

### 6.2. Missing Values, Multi-Valued Attributes, and Duplicate Sort Keys

According to RFC 2891:

| Data | General Rule |
| --- | --- |
| Entry missing the sort attribute | Treated as `NULL`; in an ascending single-key sort, entries lacking the key usually appear **after** entries with a value. |
| Reverse sort on a single key | Entries lacking the key are typically placed **first**. |
| Multi-valued attribute | The server **should** use the lowest value according to the ordering rule when an entry has multiple values and no other control alters ordering. |
| Two entries with the same sort key | Relative order between them may be unstable without an additional tie-breaker key. |

Do not assume ordering by `cn` is stable enough when multiple people share the same name. When pairing with pagination, add a discriminating secondary key (such as `uid`) if supported by the server, or consider a schema-appropriate unique key. This reduces records shifting between pages, although it **does not eliminate** shifts caused by concurrent data updates.

### 6.3. Multiple Keys and Descending Sort

RFC 2891 supports a **prioritized list of keys**, with an optional ordering rule and a `reverseOrder` flag per key. However, the constructor:

```java
new SortControlDirContextProcessor("cn");
```

accepts only **a single attribute name string**. Do not pass an expression like `"sn,cn"` or `"cn DESC"` expecting descending order or multi-key sorting; that is not valid syntax for this API.

When multiple keys or reverse sorting are required, use the newer multi-key API (see section 8) or drop down to JNDI `javax.naming.ldap.SortControl` and `SortKey` to control individual rules and sort directions. Exact capabilities still depend on the LDAP server.

## 7. Relationship Between Sorting and Pagination

Sorting and pagination are two distinct controls/capabilities:

- **Sort Control (RFC 2891):** defines the ordering of the result set.
- **Simple Paged Results (RFC 2696):** splits results into pages and uses a cookie to retrieve the next page.
- **Count limit and time limit:** cap entry count or processing time; they create neither sorting nor pagination.

RFC 2891 requires that when server-side sorting is combined with paged results, the server applies the sort order across the **entire result set** rather than sorting each page independently. The client must send the **exact same sort key list on every subsequent page request**, and should check the sort response on every page.

Example:

```text
Dataset sorted by cn:
An, Binh, Chi, Dung, Ha, Lan, Minh

Correct (sort entire set, then split with page size 3):
  Page 1: An, Binh, Chi
  Page 2: Dung, Ha, Lan
  Page 3: Minh

Wrong (grab arbitrary groups of three, then sort each page):
  Page 1: Chi, Dung, Minh
  Page 2: An, Binh, Lan
  Page 3: Ha
```

When using Spring LDAP for pagination:

1. The server must support both sort and paged result controls.
2. Both controls must be applied on the **same search request**; if using `AggregateDirContextProcessor`, verify that processors do not overwrite one another's controls and that your Spring LDAP version supports the combination.
3. Query base, search scope, filter, and **sort keys must remain consistent** across pages.
4. Paged results normally require reusing the same LDAP connection via `SingleContextSource` or appropriate transaction/context configuration so the cookie remains valid.
5. If a page fails to confirm successful sorting, do not append it to a list and claim the entire dataset is sorted.

In an application with continuous directory reads and writes, even results sorted by multiple keys can shift while pages are being fetched. Design report or sync consistency to match real operational requirements.

## 8. Since Spring LDAP 4.1: Replacement API

In **Spring LDAP 4.1+**, `SortControlDirContextProcessor` is marked **deprecated**; Spring documentation recommends using `ControlExchangeDirContextProcessor` combined with `SortControlExchange`. The older API remains useful when reading legacy codebases and earlier library versions, whereas new 4.1+ applications should use the new API.

Example replacing the sort processor in `findNamesSortedByCn()` from section 4 (reusing `controls`, `mapper`, and `ldapTemplate`):

```java
import javax.naming.ldap.SortControl;
import javax.naming.ldap.SortResponseControl;

import org.springframework.ldap.control.ControlExchangeDirContextProcessor;
import org.springframework.ldap.control.SortControlExchange;

// API introduced in Spring LDAP 4.1.
ControlExchangeDirContextProcessor<SortControl, SortResponseControl> sort =
        new ControlExchangeDirContextProcessor<>(
                new SortControlExchange("sn", "givenName"));

List<String> names = ldapTemplate.search(
        "ou=people",
        "(objectClass=inetOrgPerson)",
        controls,
        mapper,
        sort);

SortResponseControl response = sort.getExchange().getResponse();

if (response == null || !response.isSorted()) {
    throw new IllegalStateException(
            "LDAP server did not confirm sorting by sn, givenName");
}
```

`SortControlExchange("sn", "givenName")` requests primary sorting by `sn`, then by `givenName` when entries share the same `sn`, **provided the server supports those keys**. This snippet illustrates the new API and belongs **inside a method** where `controls`, `mapper`, and `ldapTemplate` are already defined; it is not a standalone class.

`SortControlExchange` holds both the request and response controls; `ControlExchangeDirContextProcessor.getExchange().getResponse()` returns a `SortResponseControl` or `null`. If a response is present and `response.isSorted()` is true, the server confirmed sorting succeeded. For error details when response is non-null, call `response.getResultCode()`.

**Version difference:** `SortControlExchange` and `ControlExchangeDirContextProcessor` were introduced in **Spring LDAP 4.1**. Projects on Spring LDAP 3.x should continue using the version-appropriate API or write a corresponding JNDI processor; do not copy the snippet above verbatim into 3.x.

## 9. Hands-On Practice with a Test Directory

Prepare a test LDAP server with user entries and configure `LdapContextSource` with base `dc=example,dc=org`. Use an account with read permissions on those entries and enable TLS per system configuration. Before testing sorting, verify that the server supports the RFC 2891 sort request control OID.

Steps:

1. Search all entries under `ou=people` without a sort control and record the returned `uid` and `cn` values.
2. Repeat the search with the same base/filter/scope using `SortControlDirContextProcessor("cn")`; record the order along with `isSorted()` and `getResultCode()`.
3. Run again with sort key `sn` if supported by the server. Note how the order differs from `cn`.
4. Request sorting on a non-schema attribute, e.g., `unknownSortKey`. Observe the sort response result or the exception when the control is critical.
5. Disable criticality in the test environment and observe whether the server returns an unsorted list when sorting is unsupported.
6. If the server supports paged results, split the results into small pages, keep sort keys identical across queries, and verify the order of **all combined pages**.

**Self-assessment questions:**

- Why can LDAP search order not be inferred from DN names or entry positions in the tree?
- What does `SortControlDirContextProcessor.getSortKey()` return? Is it the attribute value of the first entry?
- Why must you check `isSorted()` after the search instead of assuming the server honored the sort request?
- What is the effect of criticality when the server does not support the sort control?
- Why can sorting by `cn` be unstable when multiple entries share the same name?
- If you sort each LDAP page in Java after fetching it, can that guarantee global order across the full result set?
- Why can you not use `SortControlDirContextProcessor("cn DESC")` to enable descending sort?

## 10. Key Takeaways

- A **sort key** is the LDAP attribute name the server uses to order results, such as `cn` or `sn`; ordering depends on matching rules and server support.
- `SortControlDirContextProcessor("cn")` requests server-side sorting in Spring LDAP versions that provide it. It is **stateful**, must be instantiated per search, and requires checking `isSorted()` / `getResultCode()` after results arrive.
- Enable **critical** when business logic requires sorted results; a normal search response alone does not prove sorting succeeded.
- Sorting and pagination are distinct mechanisms; when combined, the server must sort the **global result set**, and pages must keep identical sort keys while properly handling cookies.
- On **Spring LDAP 4.1+**, use `ControlExchangeDirContextProcessor` and `SortControlExchange` as the recommended replacement for the legacy class.

## References

- [Spring LDAP Javadoc 3.3 — SortControlDirContextProcessor](https://docs.spring.io/spring-ldap/docs/3.3.x/api/org/springframework/ldap/control/SortControlDirContextProcessor.html)
- [Spring LDAP Reference — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [Spring LDAP Javadoc — LdapOperations](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapOperations.html)
- [Spring LDAP 4.1 — SortControlExchange](https://docs.spring.io/spring-ldap/reference/4.1-SNAPSHOT/api/java/org/springframework/ldap/control/SortControlExchange.html)
- [Spring LDAP 4.2 — ControlExchangeDirContextProcessor](https://docs.spring.io/spring-ldap/reference/4.2-SNAPSHOT/api/java/org/springframework/ldap/control/ControlExchangeDirContextProcessor.html)
- [RFC 2891 — LDAP Server Side Sorting](https://www.rfc-editor.org/rfc/rfc2891)
- [RFC 2696 — LDAP Simple Paged Results](https://www.rfc-editor.org/rfc/rfc2696)
