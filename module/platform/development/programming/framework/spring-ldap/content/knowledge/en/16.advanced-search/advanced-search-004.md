# Paged Results Control for LDAP Pagination

## Learning Objectives

In the **Advanced Search** chapter of Spring LDAP, this lesson explains how to retrieve LDAP search results in batches using the **Simple Paged Results Control** (RFC 2696). Upon completion, you will be able to:

- Explain why LDAP pagination uses a **control and cookie**, rather than passing a page number/offset like relational databases.
- Describe the request/response loop for **OID `1.2.840.113556.1.4.319`** and recognize the termination condition.
- Use `LdapTemplate.search(...)` together with `PagedResultsDirContextProcessor`, `SearchControls`, and `AttributesMapper` to fetch multiple pages.
- Keep the base DN, filter, search scope, and search options consistent across requests in the same pagination sequence.
- Understand limitations regarding server support, page size, performance, result ordering, and cookies, while knowing how to test and handle errors safely.

This lesson applies to **Spring LDAP** when searching directory data via `ContextSource` and `LdapTemplate`. When using JNDI, `LdapClient`, or ODM, the semantics of LDAP paged results are still governed by the server and RFC 2696, even if the calling API differs.

## 1. Why Do LDAP Searches Need Pagination?

Suppose `ou=people,dc=example,dc=org` contains 30,000 employee entries. An application needs to synchronize `uid`, `cn`, and `mail` daily. A single query attempting to fetch all results at once can run into problems:

- The server limits the number of entries returned per request or per search session.
- The client receives too much data at once, increasing memory usage and processing time.
- Server-side connections and resources are held for a long time.
- If an error occurs near the end, tracking progress and recovering becomes harder.

The **Simple Paged Results Control** splits one logical search into multiple requests. The client asks for *approximately* 100 entries per page; the server returns a batch of results along with a **cookie** for requesting the next page. The page size is a request/hint to the server, not a guarantee of the exact count in every response.

Illustration for a dataset of 235 entries with page size = 100:

~~~text
Client                         LDAP server
  | Request size=100, cookie=""   |
  | ----------------------------> |
  | <---- 100 entries + cookie A  |
  |                               |
  | Request size=100, cookie=A    |
  | ----------------------------> |
  | <---- 100 entries + cookie B  |
  |                               |
  | Request size=100, cookie=B    |
  | ----------------------------> |
  | <---- 35 entries + cookie=""  |
  |                               |
  |    End of paging sequence     |
~~~

The `100 / 100 / 35` split is a typical scenario, not a fixed rule: the server may return pages smaller than the page size or enforce its own limits. **The standard termination condition is an empty cookie returned by the server**, not `page.size() < pageSize`.

### How Does LDAP Pagination Differ From LIMIT/OFFSET?

| Criterion | Paged Results Control (LDAP) | LIMIT/OFFSET Pagination (Typical SQL) |
| --- | --- | --- |
| How to request the next page | Resend the cookie returned by the server | Specify an offset or page number |
| Arbitrary jump to page 10 | No direct page-jump mechanism in RFC 2696 | Can specify an offset directly |
| State | Cookie represents server-managed pagination state | Offset is a numeric position |
| Result ordering | Does not guarantee stable order by itself | Depends on `ORDER BY` |
| Termination | Empty cookie | Determined by app/DB based on row count |
| Main constraint | LDAP server must support the control; requests must belong to the same search | SQL engine and query plan |

In systems requiring UI elements like "Page 1, 2, 3..." or jumping straight to an arbitrary page, design the application API to accommodate this **cursor-based paging** model.

## 2. RFC 2696: Control Structure and Cookie

The Simple Paged Results Control is identified by the OID:

~~~text
1.2.840.113556.1.4.319
~~~

This is an LDAP **control** attached to a Search operation—not a filter and not an LDAP entry attribute.

At the protocol level, the control value has the logical structure:

~~~text
realSearchControlValue ::= SEQUENCE {
    size     INTEGER (0..maxInt),
    cookie   OCTET STRING
}
~~~

In a **request**:

- `size` is the desired number of entries per page, typically a positive integer suited to system load and server policy.
- `cookie` is empty on the first request; from the second page onward, it must carry the cookie received from the previous response.

In a **response**:

- `size` may be an estimate of the total matching entries, or **0 if the server provides no estimate**. Never treat this as an exact total in all cases.
- A non-empty `cookie` means the server still holds state to retrieve the next page. An empty cookie signals the end of the sequence.

**The cookie is opaque data.** The client must not parse its contents, invent one, increment it like an offset, or reuse one query's cookie for another query. A cookie may be tied to specific search state and a specific server, and may expire over time or when connections/servers change.

### Lifecycle of a Paged Search Session

1. The client sends a Search with filter, base DN, scope, and the paged results request control with `cookie=""`.
2. The server returns the page's entries and a paged results response control carrying a cookie.
3. If the cookie is non-empty, the client sends a Search with **the same scope and search criteria**, carrying the received cookie.
4. Repeat until the server returns an empty cookie.
5. To abort a paged sequence early, RFC 2696 permits an abandon/cancel request with `size=0` and the current cookie; exact mechanics depend on the LDAP API/client. Never assume simply breaking out of the loop immediately cleans up all server-side state.

This differs from calling a normal search repeatedly: if you start with an empty cookie each time, you are starting **multiple new searches** and may repeatedly read only the first page.

## 3. What Components Does Spring LDAP Provide?

Spring LDAP provides **`org.springframework.ldap.control.PagedResultsDirContextProcessor`** to drive pagination inside `LdapTemplate`.

| Component | Role |
| --- | --- |
| `LdapTemplate` | Executes LDAP Searches via a configured `ContextSource` |
| `SearchControls` | Selects scope, limits, and attributes to retrieve |
| `AttributesMapper<T>` | Maps a set of LDAP attributes into an application object |
| `PagedResultsDirContextProcessor` | Attaches the paged results request control, reads the response control, and manages the cookie |
| `hasMore()` | Indicates whether the processor received state showing more pages remain |
| `PagedResultsCookie` | Data type provided by Spring LDAP to carry the paging cookie when needed |
| `ContextSource` | Configures server, base DN, bind account, TLS, and contexts used by `LdapTemplate` |

Typically, an application creates **one processor per traversal of a logical search**, calls `LdapTemplate.search(...)` repeatedly with that same processor, and continues while `processor.hasMore()` returns `true`.

Note: the processor holds cookie state, so **never share a single instance across parallel queries**. Give each thread/job an independent processor to avoid mixing pagination state.

## 4. Full Example: Reading All UIDs Page by Page

Suppose the server holds the following directory tree:

~~~ldif
dn: ou=people,dc=example,dc=org
objectClass: top
objectClass: organizationalUnit
ou: people

dn: uid=lan,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: lan
cn: Lan Tran
sn: Tran
mail: lan@example.org

dn: uid=minh,ou=people,dc=example,dc=org
objectClass: inetOrgPerson
uid: minh
cn: Minh Nguyen
sn: Nguyen
mail: minh@example.org
~~~

Assume `ContextSource` is already configured with base DN `dc=example,dc=org`. In `LdapTemplate.search`, the base argument `"ou=people"` is interpreted **relative to the base DN in `ContextSource`**. Java example:

~~~java
import java.util.List;
import java.util.function.Consumer;

import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.stereotype.Service;

@Service
public class PeoplePagingService {

    private static final int PAGE_SIZE = 100;
    private final LdapTemplate ldapTemplate;

    public PeoplePagingService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public void processUidPages(Consumer<List<String>> onPage) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.ONELEVEL_SCOPE);
        controls.setReturningAttributes(new String[] {"uid"});

        // Processor belongs exclusively to one traversal.
        PagedResultsDirContextProcessor paging =
            new PagedResultsDirContextProcessor(PAGE_SIZE);

        AttributesMapper<String> uidMapper =
            attrs -> (String) attrs.get("uid").get();

        do {
            List<String> page = ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                uidMapper,
                paging
            );

            // Can persist to DB, batch-process, or push into a pipeline.
            onPage.accept(page);
        } while (paging.hasMore());
    }
}
~~~

Calling it from the application layer:

~~~java
peoplePagingService.processUidPages(page -> {
    for (String uid : page) {
        System.out.println("Found uid: " + uid);
    }
});
~~~

Printing UIDs here is for illustration; in real applications avoid logging identifying data unnecessarily. Replace it with controlled batch processing such as updating a sync table.

### Explaining the Code

**1. `SearchControls.ONELEVEL_SCOPE`:** searches entries that are **direct children** of `ou=people`. If nested branches are also needed, choose `SUBTREE_SCOPE`; if only the base entry itself is needed, use `OBJECT_SCOPE`. Scope directly affects the number of results.

**2. `setReturningAttributes(new String[] {"uid"})`:** requests only the attribute needed, reducing payload and processing overhead. If the mapper needs `cn` or `mail`, include them in the returning attributes list.

**3. Filter `(objectClass=inetOrgPerson)`:** matches entries of the corresponding type. Keep the filter and base identical across the entire pagination sequence.

**4. `PagedResultsDirContextProcessor(PAGE_SIZE)`:** the processor attaches the request control and captures the cookie after `LdapTemplate.search` finishes.

**5. `onPage.accept(page)`:** processes each batch immediately instead of appending everything into one huge list. This is a major advantage of pagination for large sync jobs.

**6. `while (paging.hasMore())`:** continues based on the processed cookie state, even when the latest page contained fewer than `PAGE_SIZE` entries.

This example **assumes the server supports the Simple Paged Results Control** and every entry matching the filter has a `uid` attribute. If the actual schema or entry types do not guarantee `uid`, the mapper must check `attrs.get("uid")` before calling `get()`.

## 5. What If You Want UID, Name, and Email?

Applications often want to map LDAP data into a DTO. Using a Java record:

~~~java
public record PersonSummary(String uid, String cn, String mail) {}
~~~

We can replace the mapper in the example above with:

~~~java
import javax.naming.directory.Attribute;
import javax.naming.directory.Attributes;
import org.springframework.ldap.core.AttributesMapper;

static String firstValueOrNull(Attributes attrs, String attributeId)
        throws javax.naming.NamingException {
    Attribute attr = attrs.get(attributeId);
    return attr == null ? null : (String) attr.get();
}

AttributesMapper<PersonSummary> personMapper = attrs ->
    new PersonSummary(
        firstValueOrNull(attrs, "uid"),
        firstValueOrNull(attrs, "cn"),
        firstValueOrNull(attrs, "mail")
    );
~~~

At the same time, update the configuration line:

~~~java
controls.setReturningAttributes(
    new String[] {"uid", "cn", "mail"}
);
~~~

And receive `List<PersonSummary>` inside the loop:

~~~java
List<PersonSummary> page = ldapTemplate.search(
    "ou=people",
    "(objectClass=inetOrgPerson)",
    controls,
    personMapper,
    paging
);
~~~

The snippets in this section are **corresponding replacements** inside the service, not a standalone Java file concatenated top-to-bottom. LDAP attributes can be multi-valued or non-string types: when processing real data, mappers must follow the schema and business rules.

## 6. Choosing Page Size and Search Limits

**Page size** should be chosen based on load and server capability, not "bigger is always better." For example, you might start testing at 100–500 entries per page, measure response latency, memory, and server-configured limits, and tune from there.

Three types of limits can coexist:

| Limit | Level applied | Key takeaway |
| --- | --- | --- |
| `PAGE_SIZE` of the paged results control | **Desired** number of entries in one page | Neither a guarantee of returned count nor of total readable entries |
| `SearchControls.setCountLimit(...)` | Search limit sent with the request | Can stop or fail the search early; never use it instead of cookies |
| Server-side size/time/administrative limits | LDAP server policy | May reject, cap, or terminate searches even when the client requests paging |

Example:

~~~java
SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] {"uid", "cn"});

// Do not set countLimit to PAGE_SIZE to "paginate".
// Page size is managed by PagedResultsDirContextProcessor.
~~~

**Do not set `setCountLimit(PAGE_SIZE)` thinking it sets entries per page.** Count limit semantically bounds the entire Search operation; depending on the server/implementation, it can terminate or fail pagination early. To retrieve pages, configure the page size on the processor and test against the target server.

### Controlling Resources Across Multiple Pages

A background job reading tens of thousands of entries needs to:

- Limit concurrent paging jobs and open LDAP connections.
- Process in batches and release consumed data; avoid collecting every page into an unbounded `List`.
- Configure sensible timeouts on both the LDAP client and service layer, accounting for page size and downstream processing speed.
- Record processed page/entry counts, latency, and error codes (while avoiding exposure of personal data).
- Plan for cancellation or overload; per the RFC, cancelling a paged search uses the current cookie and size 0 if supported by the client/API.

Do not reuse the same `PagedResultsDirContextProcessor` for a new sync after the previous job finishes; a new traversal must start with an empty cookie and fresh state.

## 7. Is a Cookie a "Page Number" or an "API Token"?

No. An LDAP cookie is typically server-generated data meaningful only to a specific search session. Some systems allow passing cookies across HTTP requests, though doing so requires careful thought:

1. **Never inspect or modify cookie bytes.** If persisted, preserve exact bytes; never truncate strings or apply encodings that corrupt the bytes.
2. **Bind the cookie to the exact same query.** Base DN, filter, scope, and relevant controls must remain compatible across subsequent calls.
3. **Never use user A's cookie for user B.** Cookies may relate to data, sessions, and permissions; never share them across identities or security contexts.
4. **Watch server affinity.** Behind a load balancer, each request might hit a different server; a cookie may be rejected by another server.
5. **Handle expiration.** Server restarts, reconnects, session changes, or timeouts can invalidate a cookie; you may need to restart the search.
6. **Never treat a cookie as authorization.** Enforce permissions on every request, protect transport with TLS, and avoid logging cookies as routine debug output.

Spring LDAP provides `PagedResultsCookie` to represent cookies in supporting APIs. However, "wrapping a cookie into an HTTP token and storing it for days" is a custom application design; there is no guarantee that every LDAP server keeps cookies valid for long durations or across different connections.

### If You Need a Search UI With a Next Button

An API can return an application-layer continuation token bound to the user, filter, and search scope. The API must store/manage the cookie safely within a controlled session and handle expired tokens. If the UI demands jumping arbitrarily to page 20, LDAP paged results **do not provide an offset** for direct jumps; consider a dedicated search store or a "Next"-based UI design.

## 8. Consistency and Result Ordering

Pagination **does not guarantee a consistent snapshot** across multiple requests. Between page 1 and page 2, an account may be created, deleted, renamed (DN changed), or modified.

Example:

~~~text
Time T1: receive page 1 with uid=a, b, c
Time T2: admin renames/moves an entry
Time T3: receive page 2 over the mutated dataset
~~~

Depending on the server, search state, and pagination implementation, the application may observe duplicate entries, skipped entries, or shifted ordering. RFC 2696 **does not turn a Search sequence into a consistent read transaction**.

Furthermore, the Simple Paged Results Control **does not sort** results. If the application requires meaningful ordering, evaluate combining a **server-side sorting control** supported by your LDAP server and library; even with sorting, concurrent mutations must still be handled at the business layer.

For periodic synchronization:

- Pick a stable identifier when provided by the server (e.g., `entryUUID` or equivalent), rather than assuming the DN is immutable.
- Make the receiver idempotent: processing the same entry multiple times must not create duplicate records.
- Schedule retries, reconciliation, or delta-sync strategies suited to data requirements.
- Never use the entry count from a single paged pass as absolute proof of total users in the directory.

## 9. Common Errors and Troubleshooting

| Symptom | Possible cause | How to check/fix |
| --- | --- | --- |
| Always receives the first page | Creating a new processor/cookie each loop iteration | Create the processor once for the whole search sequence |
| Server reports control unsupported | RFC 2696 unsupported or restricted by policy | Check Root DSE `supportedControl` and server configuration |
| Missing data at the end | Stopping when `page.size() < PAGE_SIZE` | Terminate only based on cookie state/`hasMore()` |
| Cookie rejected mid-sequence | Expired, wrong server/connection, query or permission changed | Keep criteria identical, check server affinity; restart safely if needed |
| `SizeLimitExceededException` or blocked results | Server enforces limit; client set improper count limit | Review search policy, `SearchControls`, and permissions |
| `NameNotFoundException` on search | Base DN does not exist or wrong relative base | Verify `ContextSource.base` and search base |
| Missing expected attributes | `setReturningAttributes(...)` omitted required fields, or ACL restricted | Add attributes and verify permissions |
| Missing/duplicate entries in changing data | Entries mutated between pages | Use idempotent processing and reconciliation strategies |
| Permission/timeout/TLS errors | Bind lacks privileges, server overloaded, or insecure connection | Classify exceptions; verify account, timeouts, and TLS |

### Checking Server Support

An LDAP server's Root DSE typically publishes `supportedControl`. If it contains the OID:

~~~text
1.2.840.113556.1.4.319
~~~

then the server advertises support for the Simple Paged Results Control. Actual usability still depends on permissions, limits, and server configuration. Never assume a successful LDAP connection implies pagination is allowed.

You can verify independently in a test environment using an LDAP client supporting RFC 2696, such as OpenLDAP's `ldapsearch` (syntax and flags vary by distribution):

~~~bash
ldapsearch -H ldaps://ldap.example.org \
  -D "cn=reader,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" \
  -s one -E pr=100/noprompt \
  "(objectClass=inetOrgPerson)" uid cn
~~~

This command requests multiple pages of size 100 and should only be run in environments you are authorized to access. Depending on the system, you may need TLS trust configuration and awareness of LDAP server limits. Never place passwords directly in shell history; `-W` prompts interactively.

## 10. Integration Testing With Controlled Data

Test against a dedicated LDAP server (or an embedded instance supporting paged results). Mocking `LdapTemplate` does not prove the server actually issues cookies and handles pages properly.

Create an `ou=people` OU and several `inetOrgPerson` entries with unique `uid`s. Then run these cases:

| Test case | Setup | Expectation |
| --- | --- | --- |
| No results | Valid filter matching zero entries | Receives 0 entries, terminates cleanly |
| Fewer than page size | 2 entries, page size 5 | Receives all 2 entries, stops |
| Equal to page size | 5 entries, page size 5 | Does not infer stop condition from size; follows cookie |
| Exceeds page size | 8 entries, page size 3 | Collects all 8 unique UIDs as a set |
| Multiple pages | 235 entries, page size 100 | Collects all 235 UIDs across pages when data is static |
| Narrower filter | Only a subset matches the filter | Receives only matching entries |
| Different scopes | Child OUs exist under `ou=people` | `ONELEVEL_SCOPE` and `SUBTREE_SCOPE` yield expected sets |
| Returning attributes | Request only `uid` | Mapper does not rely on `mail`, which is omitted from responses |
| Unsupported control | Server without paged results | Unsupported error/behavior detected; never silently treated as complete |
| Stop/timeout between pages | Simulate failure after first page | Does not report sync complete; has a valid retry or resume plan |
| Concurrent data changes | Rename/move an entry mid-scan | App does not assume a snapshot and handles duplicates/skips |

When asserting results, compare the **actual set of UIDs** against the seeded set and check occurrence counts per UID. Never rely on return order unless server-side sorting was requested.

### Hands-On Practice

1. Seed 12 test entries under `ou=people`. Use page size 5 and record how many times `search` is called until `hasMore()` returns `false`.
2. Switch from `SearchControls.ONELEVEL_SCOPE` to `SUBTREE_SCOPE`. When do the results differ?
3. Change the filter to `(&(objectClass=inetOrgPerson)(mail=*))`. If email comes from dynamic input, how would you construct and escape the LDAP filter safely (hint: use Spring LDAP's `AndFilter`, `EqualsFilter`, or `PresentFilter`)?
4. Deliberately recreate the processor inside the loop. Explain why the application may repeatedly read the first page and how to prevent it.
5. Suppose the server returns only 40 results for a page size of 100, yet returns a non-empty cookie. Should the client stop?
6. If a network error occurs after page two, how should you design retries to avoid losing or duplicating synced records?

## 11. Key Takeaways

The **Simple Paged Results Control** is a cookie-based pagination mechanism at the LDAP protocol level. In Spring LDAP, configure a `PagedResultsDirContextProcessor` for one logical search and pass that same processor into `LdapTemplate.search(...)` on each iteration until `hasMore()` returns `false`. Keep filter, base DN, scope, and relevant controls consistent; distinguish page size from entry count limits; and process results in batches.

Pagination helps manage load and retrieve large datasets, yet it **does not automatically provide sorting, a consistent snapshot, offsets for page jumping, or indefinite cookie validity**. In real deployments, verify server capabilities, read permissions, resource limits, TLS connections, and safe idempotent re-run mechanisms.

## References

- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): pagination protocol, cookie, size, and termination/abandon semantics.
- [RFC 4511 — Lightweight Directory Access Protocol](https://www.rfc-editor.org/rfc/rfc4511): LDAP Search, controls, and search results.
- [Spring LDAP — Reference Documentation](https://docs.spring.io/spring-ldap/reference/): guides for searching, request/response processing, and context management.
- [Spring LDAP — PagedResultsDirContextProcessor API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/control/PagedResultsDirContextProcessor.html): processor and cookie state.
- [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/core/LdapTemplate.html): `search(...)` overloads accepting `DirContextProcessor`.
