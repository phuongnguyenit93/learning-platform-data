# Virtual List View and Server Support Requirements in Spring LDAP

An administration UI may need to display tens of thousands of LDAP accounts ordered by name, allowing operators to **jump to position 2,001**, inspect a small slice around that position, or scroll through a long list without loading the entire directory. Calling `LdapTemplate.search(...)` and then sorting and slicing the list in Java is unsuitable: the application must receive far too many entries, hit server resource limits, and produce wrong results when data changes.

**Virtual List View (VLV)** is an LDAP extension using *search controls* to ask the server to return **a small window within a sorted result set**. Unlike simple pagination, VLV targets list browsing by **position** or **sort value**, with one critical requirement: **the LDAP server must support both VLV and Server-Side Sorting (SSS)** for the specific query.

This lesson belongs to the **Advanced Search** chapter of **SPRING_LDAP**. You will understand VLV requests/responses, how to discover `supportedControl` on the Root DSE, use `VirtualListViewControlAggregateDirContextProcessor` with `LdapTemplate`, manage offsets and context cookies, distinguish VLV from Simple Paged Results, handle unsupported servers, assess schema/index/ACL impacts, and design safe directory-access tests.

## 1. The Problem: Browsing a Very Large LDAP List

Suppose an LDAP server has the DIT:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=an
│   ├── uid=binh
│   ├── uid=chi
│   └── ... tens of thousands of entries
├── ou=groups
└── ou=services
~~~

A sample entry:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an
cn: Nguyen Van An
sn: Nguyen
mail: an@example.org
~~~

UI requirement: "Sort by `cn`, display 20 people at a time, and allow jumping quickly to the entries around position 1,001." There are three different approaches:

| Approach | What does the server do? | Limitations |
| --- | --- | --- |
| Load everything and slice in Java | Returns a huge set to the client | Consumes memory/bandwidth; easily hits size limits and read permissions |
| Simple Paged Results (RFC 2696) | Returns sequential pages via a paging cookie | Suited for sequential iteration; not an API for jumping to an arbitrary position in a sorted list |
| **Virtual List View + Server-Side Sort** | Sorts the result set and returns a window around a target position/value | Requires server support for controls, matching/indexes, and navigation state |

VLV suits UIs with **positioned lists**; Simple Paged Results is usually better for **sequential reads** or batch processing. You do not need VLV when each query returns only a few entries.

### VLV Does Not Replace a Search Filter

VLV still runs inside an LDAP SearchRequest with:

- **Search base:** e.g., `ou=people,dc=example,dc=org`.
- **Search scope:** e.g., `SUBTREE_SCOPE` to include child OUs.
- **Filter:** e.g., `(objectClass=inetOrgPerson)` or `(&(objectClass=inetOrgPerson)(departmentNumber=DEV))`.
- **Sorting:** a sort attribute accepted by the server, e.g., `cn`.
- **VLV window:** the slice of results the client wants to receive.

VLV **only selects a window from the result set matching the filter and scope**; it is not a way to bypass ACLs, schema, or expand a search outside the authorized base.

## 2. VLV Is an LDAP Protocol Control, Not a Filter

LDAPv3 allows attaching **controls** to a SearchRequest. VLV is not a filter string like `(uid=*)`, not an attribute inside an entry, and not a Spring Boot HTTP parameter.

Key OIDs:

| Control | Request OID | Response OID |
| --- | --- | --- |
| **VLV** | `2.16.840.1.113730.3.4.9` | `2.16.840.1.113730.3.4.10` |
| **Server-Side Sorting (SSS)** | `1.2.840.113556.1.4.473` | `1.2.840.113556.1.4.474` |
| **Simple Paged Results** | `1.2.840.113556.1.4.319` | Same RFC 2696 control mechanism |

**VLV is not a core feature every LDAPv3 server is required to implement.** Traditional VLV mechanics are described in scrolling-view *Internet-Draft* documents; do not call it a mandatory default feature of RFC 4511. Specific behavior can vary by server product, version, plugins/indexes, and administrative policy.

The crucial rule in the traditional VLV model: **a VLV request must be accompanied by a Server-Side Sorting request**. Otherwise, the server may report `sortControlMissing (60)` in the VLV response or reject the request.

~~~mermaid
sequenceDiagram
    participant UI as Navigation UI
    participant App as Spring LDAP service
    participant LDAP as LDAP server
    UI->>App: Fetch 20 entries around offset=101
    App->>LDAP: Search(base, scope, filter) + SSS(cn) + VLV(offset=101)
    LDAP->>LDAP: Filter by ACL/filter; sort and slice window
    LDAP-->>App: SearchResultEntry[] and response controls
    App->>App: Check SSS/VLV result, contentCount/contextID
    App-->>UI: 20 rows + window metadata
~~~

**Never re-sort a single returned page in Java and treat that as server-side sorting.** VLV relies on the server-computed order of the **entire result set**, whereas sorting individual windows in Java makes pages inconsistent.

## 3. Components of a VLV Request

The VLV request control model is typically described as:

~~~text
VirtualListViewRequest ::= SEQUENCE {
    beforeCount  INTEGER,
    afterCount   INTEGER,
    target       CHOICE {
        byOffset {
            offset        INTEGER,  -- 1-based position
            contentCount  INTEGER   -- previously known total size info
        },
        greaterThanOrEqual AssertionValue
    },
    contextID    OCTET STRING OPTIONAL
}
~~~

Fields:

| Field | Practical meaning |
| --- | --- |
| **`beforeCount`** | Number of entries requested **before** the target |
| **`afterCount`** | Number of entries requested **after** the target |
| **`target.byOffset.offset`** | Target position in the sorted set, **1-based** |
| **`target.byOffset.contentCount`** | List size info known by the client; `0` can represent unknown |
| **`target.greaterThanOrEqual`** | Selects the window by comparing a value in sort order instead of numeric position |
| **`contextID`** | Opaque state data provided by the server to link browsing steps, if present |

Example: a list has positions `1..1000`, and the user wants a window around target `101`:

~~~text
targetOffset = 101
beforeCount = 2
afterCount  = 3

Expected positions (if enough entries exist):
99, 100, [101], 102, 103, 104
~~~

In the example above, the window contains **at most 6 entries** because it includes the target entry itself: `2 + 1 + 3`. Near the start or end of the list, the server may return fewer entries or adjust the effective position per its capabilities/protocol.

### 1-Based Offset and Off-by-One Errors

In web frontends, arrays and pages are usually indexed from **0**, whereas VLV's `byOffset.offset` starts at **1**.

| UI | Illustrative VLV target offset |
| --- | --- |
| First row, index `0` | `1` |
| 21st row, index `20` | `21` |
| 101st row, index `100` | `101` |

If the UI paginates 20 rows per page and the first page is numbered 0, the starting position for `pageIndex` is `pageIndex * 20 + 1`. Always check for overflow and valid offset bounds; never add blindly in all cases.

### Selecting by Value, Not Only by Offset

`greaterThanOrEqual` is useful for behaviors like "jump to the part of the list starting near the letter N" when the sort criterion matches. This is **not an attribute equality filter**, but a way to locate a position based on value within VLV's sort order.

Not every client API offers equal support for both target-selection modes. When using Spring LDAP's processor API in the examples below, we focus on **offset-based windows**; sending other assertion target types may require client- or provider-specific APIs/controls.

## 4. VLV Response: Position, Count, and Context Cookie

A VLV response control may return:

~~~text
VirtualListViewResponse ::= SEQUENCE {
    targetPosition         INTEGER,
    contentCount           INTEGER,
    virtualListViewResult  ENUMERATED,
    contextID              OCTET STRING OPTIONAL
}
~~~

| Field | Interpretation |
| --- | --- |
| `targetPosition` | Target position determined by the server in the result set |
| `contentCount` | List count/size from the response; may be an estimate depending on the server |
| `virtualListViewResult` | VLV processing status; must not be ignored |
| `contextID` | Opaque token the server may return for the client to pass in subsequent requests |

**`contentCount` is not a permanent total guarantee or an immutable snapshot.** When entries are added/deleted, filters change, user permissions change, or queries hit another server/replica, totals and positions can shift. A server may also return an estimated count.

Notable VLV-specific result codes:

- `success (0)` — control processed successfully.
- `sortControlMissing (60)` — mandatory Server-Side Sort request missing.
- `offsetRangeError (61)` — requested offset falls outside the valid range of the server/result set.
- Limit statuses such as time limit, access rights, busy, or unwilling-to-perform may also be returned depending on implementation.

**A VLV error in the response control does not necessarily surface as a Java exception for the entire search.** The application must inspect the control response, SSS status, and errors exposed by the processor/client, rather than assuming a returned `List` suffices.

### Context Cookie Is Not a Paged Results Cookie

VLV `contextID` is opaque binary data, which Spring LDAP can wrap in `VirtualListViewResultsCookie`. It is **different** from the Simple Paged Results (RFC 2696) cookie and must never be swapped between the two APIs.

When handling the cookie:

- Preserve the exact bytes returned by the server; never parse, increment, or alter its contents.
- Reuse it only with a **compatible query context**: same base, scope, filter, sort, identity, and server/session per policy.
- Never assume the cookie persists forever, never expires, or works across replicas.
- Never treat the cookie as an access token or print it into public logs; the application still needs proper authorization.
- When the cookie expires or data changes too much, be prepared to restart a browsing session rather than looping infinitely.

## 5. Mandatory Requirements on the LDAP Server

VLV is a **server-side** feature. Adding the Spring LDAP dependency or instantiating a `DirContextProcessor` **does not enable VLV on the server**.

You normally need to verify these requirements:

| Requirement | Why it matters |
| --- | --- |
| LDAP server advertises the VLV request OID | Lets clients know the control can be sent |
| Server also supports the SSS request OID | VLV requires server-side result ordering |
| Bind user is permitted to search and use controls | ACLs/administrative limits can block certain operations |
| Sort key is supported by the schema | Attribute ordering/matching rules affect sorting |
| Appropriate indexes/config for filter and sort | Servers may require VLV/sort indexes or impose limits under load |
| Valid search base/scope | Controls do not replace DNs, search filters, subtrees, and permissions |
| Execution stays within server memory, CPU, and time thresholds | Even a small window may require the server to process a large set |
| Response controls are read and checked by the client | Never ignore sort or VLV errors |

**Seeing the OID in Root DSE is a necessary discovery signal, not a guarantee that every VLV search will succeed.** The server may require dedicated indexes, restrict VLV to specific bases/attributes, or reject broad queries. A proxy or virtual directory may also handle controls differently from the backend.

### Do Not Infer Support From Vendor Name Alone

Some LDAP servers support VLV out of the box, some support it in specific versions/configurations, and others do not support it or require plugins/indexes. The right approach is to **read capabilities from the actual endpoint you connect to and test real queries**. Never claim "any Active Directory/OpenLDAP/LDAP server works with VLV" without verifying the exact version and configuration.

## 6. Discovering Capabilities via the Root DSE

The **Root DSE** is the special entry with empty DN `""` at the server root, distinct from naming contexts like `dc=example,dc=org`. It commonly publishes `supportedControl` values.

Look for at least:

~~~text
supportedControl: 2.16.840.1.113730.3.4.9
supportedControl: 1.2.840.113556.1.4.473
~~~

Note that **the Root DSE is not the entry at `dc=example,dc=org`**. If the application's `LdapContextSource` sets `base=dc=example,dc=org`, querying `.base("")` in a query builder may still target the configured naming context root rather than the Root DSE. Therefore, use a connection or tool capable of querying the empty DN at the server root level.

### Checking With `ldapsearch` in a Lab Environment

Illustrative command using OpenLDAP utilities:

~~~bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -s base -b "" supportedControl
~~~

If the server requires authentication to read the Root DSE, use a read-only account and enter the password via a safe prompt:

~~~bash
ldapsearch -x \
  -H "ldaps://ldap.example.org:636" \
  -D "cn=app-reader,ou=services,dc=example,dc=org" \
  -W -s base -b "" supportedControl
~~~

This command only **reads metadata** and writes nothing to the directory. Configure the proper CA/truststore and **never disable TLS verification** to bypass certificate errors. The `-W` flag prompts interactively for the password, keeping secrets out of shell history.

When reading the response:

- **Both** VLV request OID and SSS request OID present → viable basis to test VLV in the lab directory.
- SSS present **without VLV** → use server-side sorting or another pagination mechanism; do not assume VLV by default.
- No `supportedControl` visible → check Root DSE read permissions, proxies, server version, and official docs. Never interpret "empty" as "supported."
- OIDs present yet real requests fail → check indexes, limits, permissions, sort keys, and response controls before enabling the feature.

### Separate Capability Checks From Business Requests

Discover capabilities during startup or controlled health checks, caching per endpoint/configuration with an appropriate TTL. In a cluster with multiple LDAP backends, **support may be heterogeneous**: a VLV request routed to another replica might not behave identically to the first server.

Avoid running a large data search on every HTTP request just to "test whether the server supports VLV." Check capabilities proactively, bound scope, and prepare a fallback in advance.

## 7. Spring LDAP Processors Supporting VLV

Spring LDAP provides classes in `org.springframework.ldap.control`:

| Class | Role |
| --- | --- |
| `VirtualListViewControlDirContextProcessor` | Handles VLV requests/responses |
| `SortControlDirContextProcessor` | Handles Server-Side Sort |
| **`VirtualListViewControlAggregateDirContextProcessor`** | Combines the VLV processor and the required Sort processor |
| `VirtualListViewResultsCookie` | Holds the context cookie, target position, and content count from the response |
| `PagedResultsDirContextProcessor` | **Simple Paged Results** mechanism, distinct from VLV |

Using the **aggregate processor** is the straightforward option when VLV and SSS are needed together. `LdapTemplate.search(...)` has overloads accepting a `DirContextProcessor`; Spring LDAP calls the processor before and after the search to attach request controls and read response controls.

This is **not** `LdapQueryBuilder.where(...).is(...)` syntax. The query builder defines filter/base/scope; the processor attaches **additional controls to that search request**.

### Execution Order Within a Single Search

~~~text
LdapTemplate.search(base, filter, SearchControls, mapper, processor)
  ├─ Acquire context from ContextSource
  ├─ processor.preProcess(context)
  │    └─ Add Sort request + VLV request to LdapContext
  ├─ Send SearchRequest
  ├─ Iterate SearchResultEntry items in the window
  ├─ mapper converts each entry to a Java DTO
  ├─ processor.postProcess(context)
  │    └─ Read response controls and cookie/status
  └─ Return DTOs and metadata to the service
~~~

The processor holds **state tied to a single search**, so instantiate a new one per request/window. Never store a mutable processor instance in a singleton shared across threads.

## 8. Java Example: Fetching the First Window With Spring LDAP

Assume `LdapContextSource.base=dc=example,dc=org`, the service account has search rights only under `ou=people`, and the server supports VLV/SSS for the `cn` attribute.

~~~java
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.VirtualListViewControlAggregateDirContextProcessor;
import org.springframework.ldap.control.VirtualListViewResultsCookie;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

record PersonRow(String dn, String uid, String commonName, String mail) {}

record VlvWindow(
        List<PersonRow> rows,
        int targetPosition,
        int reportedContentCount,
        VirtualListViewResultsCookie cookie) {}

public class PersonDirectoryBrowser {

    private final LdapTemplate ldapTemplate;

    public PersonDirectoryBrowser(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public VlvWindow firstWindow() {
        int pageSize = 20;

        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(new String[] {
                "uid", "cn", "mail"
        });
        controls.setTimeLimit(3000);

        // Aggregate combines Sort(cn) with VLV.
        VirtualListViewControlAggregateDirContextProcessor processor =
                new VirtualListViewControlAggregateDirContextProcessor(
                        "cn", pageSize);

        List<PersonRow> rows = ldapTemplate.search(
                "ou=people",
                "(objectClass=inetOrgPerson)",
                controls,
                (ContextMapper<PersonRow>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;

                    return new PersonRow(
                            entry.getDn().toString(),
                            entry.getStringAttribute("uid"),
                            entry.getStringAttribute("cn"),
                            entry.getStringAttribute("mail"));
                },
                processor);

        VirtualListViewResultsCookie cookie = processor.getCookie();
        if (cookie == null) {
            throw new IllegalStateException(
                    "VLV response metadata is unavailable");
        }

        return new VlvWindow(
                List.copyOf(rows),
                cookie.getTargetPosition(),
                cookie.getContentCount(),
                cookie);
    }
}
~~~

**Conditions to run:** the application provides an `LdapTemplate` bean backed by a valid `ContextSource`; the server actually supports both controls; your Spring LDAP version contains these classes; schema permits reading/sorting `cn`; and server ACLs/TLS/limits are satisfied.

Explanation:

1. `SearchControls.SUBTREE_SCOPE` searches across the entire `ou=people` subtree.
2. `setReturningAttributes(...)` loads only fields needed for display; `mail` may be absent so the mapper allows `null`.
3. A static filter selects users by `objectClass`. For dynamic filters, use `LdapQueryBuilder` or filter builders to escape values rather than concatenating strings.
4. The aggregate processor **sends Sort and VLV together**, without requiring you to hand-encode BER for the VLV control.
5. `cookie.getContentCount()` is **the value reported by the server in the response**, not a guaranteed exact count at all times.
6. `entry.getDn()` is the DN in Spring LDAP's context; understand `ContextSource`'s base before using it as an identifier in another system.
7. In this example, the server selects the window and sorts; the mapper only converts returned entries into DTOs.

**Adjustments needed for production:** the code above illustrates the happy path, and having a cookie does not replace checking sort/VLV status. In real deployments, detect and classify response control errors, unsupported conditions, timeouts, invalid cookies, zero-entry states, and server-side limits. Never serialize raw `VirtualListViewResultsCookie` into frontend JSON; manage it on the backend with proper permissions and expiration.
## 9. Moving to the Next Window and Using Server Metadata

In the Spring LDAP API shown in section 8, the aggregate processor also offers a constructor taking:

~~~java
new VirtualListViewControlAggregateDirContextProcessor(
        sortKey, pageSize, targetOffset, listSize, previousCookie);
~~~

For example, the user wants to jump to position **21** in the `cn`-sorted list with `pageSize=20` and the previous window's result held in `previous`:

~~~java
// Method added to PersonDirectoryBrowser from section 8.
public VlvWindow windowAt(int targetOffset, VlvWindow previous) {
    final int pageSize = 20;

    if (targetOffset < 1 || targetOffset > 100_000) {
        throw new IllegalArgumentException("Invalid VLV offset");
    }
    if (previous == null || previous.cookie() == null) {
        throw new IllegalArgumentException(
                "A valid previous VLV context is required");
    }

    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(new String[]{"uid", "cn", "mail"});
    controls.setTimeLimit(3000);

    VirtualListViewControlAggregateDirContextProcessor processor =
            new VirtualListViewControlAggregateDirContextProcessor(
                    "cn",
                    pageSize,
                    targetOffset,
                    previous.reportedContentCount(),
                    previous.cookie());

    List<PersonRow> rows = ldapTemplate.search(
            "ou=people",
            "(objectClass=inetOrgPerson)",
            controls,
            (ContextMapper<PersonRow>) context -> {
                DirContextOperations entry =
                        (DirContextOperations) context;
                return new PersonRow(
                        entry.getDn().toString(),
                        entry.getStringAttribute("uid"),
                        entry.getStringAttribute("cn"),
                        entry.getStringAttribute("mail"));
            },
            processor);

    VirtualListViewResultsCookie next = processor.getCookie();
    if (next == null) {
        throw new IllegalStateException("Missing VLV response");
    }
    return new VlvWindow(
            List.copyOf(rows),
            next.getTargetPosition(),
            next.getContentCount(),
            next);
}
~~~

This snippet illustrates **just a single follow-up step**; `previous` here comes from the exact same base/filter/sort and query identity. In production, verify VLV/SSS status, handle possible cookie expiration, and validate metadata before navigating.

Important rules when using this code:

- `targetOffset` is **1-based**; with 20 entries per window, ideal starting offsets are `1`, `21`, `41`, etc.
- `listSize` is the `contentCount` from the previous response; **never substitute `rows.size()` as the total list size**.
- `previous.cookie()` wraps the server context ID and metadata—it is **not** an HTTP browser cookie.
- Projected attributes, filter, scope, and sort must stay compatible with the browsing session; never reuse an `ou=people` cookie for `ou=groups`.
- Bound the offset at the API layer to prevent absurd requests or unnecessary load; `100,000` is an **illustrative policy**, not a protocol limit.
- If the server mutates the list or the cookie becomes invalid, the application needs a mechanism to **restart the browsing session**, inform the UI, or switch to another paging approach.

### What If the UI Wants to Jump Very Far Ahead?

VLV expresses the desire to select a window at a given position without necessarily fetching every preceding page. Still, this **does not mean O(1) complexity** or constant cost: the server may still have to filter/sort the result set or consult prebuilt indexes.

Some servers only perform VLV efficiently when both the sort key and search filter are properly indexed; for very broad queries, distant jumps may be rejected due to size/time/admin limits.

## 10. Ensuring Consistent Ordering: Sort Keys, Matching Rules, and Indexes

VLV is meaningful only when the server produces a relatively stable sort order. With user names, two entries can share the same `cn`:

~~~ldif
dn: uid=an,ou=people,dc=example,dc=org
cn: Nguyen Van An
uid: an

dn: uid=an.hr,ou=people,dc=example,dc=org
cn: Nguyen Van An
uid: an.hr
~~~

If sorted only by `cn`, these two entries **tie on the sort key**. Their relative order may be unspecified, causing one row to appear in two different windows or be skipped when data changes.

| Issue | Consequence | Appropriate design |
| --- | --- | --- |
| Non-unique sort key | Order among tied entries can be unstable | Use a secondary key or stable identifier when supported by API/server |
| Sort key missing on some entries | Positions become unpredictable | Filter/enforce data so sort attributes exist, or define missing-value rules |
| Unexpected schema/matching rule | Case sensitivity or character order differs from UI | Test against the actual schema/server in operation |
| Sort lacks a proper index | High CPU/memory or server limit errors | Coordinate with admins on index/sort configuration |
| Data updated during browsing | Offsets shift; entries may duplicate or disappear | Accept appropriate consistency or use server-supported session/cookie mechanisms |
| Sorting a single page in Java | Does not create a global order | Rely on Server-Side Sort within the same SearchRequest |

Spring LDAP's aggregate processor accepts a single `String` `sortKey`; if business logic requires a **multi-key tie-breaker**, check the capabilities of the Server-Side Sort API/provider and configure an appropriate processor. Never assume a single `cn` key always yields a strict total order.

### VLV and Access Control

A server may deny the bind account read access to certain attributes. If the application sorts on an ACL-hidden attribute or a sensitive internal attribute, search behavior may differ from running as an administrator.

Request only attributes needed for display, while ensuring the sort key is valid and authorized. Never elevate the bind account to full admin privileges just to "make VLV work."

## 11. Comparing VLV With Simple Paged Results

Both mechanisms reduce the number of entries returned **per call**, yet they should not be equated:

| Criterion | Virtual List View + SSS | Simple Paged Results |
| --- | --- | --- |
| Focus | **Window at a position** in a sorted list | **Sequential forward traversal** across pages |
| Protocol | VLV controls and Sort control | RFC 2696, OID `1.2.840.113556.1.4.319` |
| Jump to position `1,001`? | Possible, if supported by server and prerequisites are met | Not supported by paging cookies |
| Server-Side Sort required? | **Yes** under the VLV model | Not required by RFC 2696, though sorting may be desired for UI |
| Total count metadata | VLV `contentCount`, may be an estimate | Cookie and optional size estimate if provided by server |
| State token | VLV `contextID` | Dedicated Paged Results cookie |
| Best suited for | LDAP directory browsers, scroll/jump lists | Sequential reads, synchronization, batch processing |
| Server availability | Not uniformly supported | More common, though OID must still be verified |
| Duplicates/skips when dataset changes | Can occur | Must also account for consistency on mutating data |

**Never send VLV and Simple Paged Results simultaneously expecting them to interoperate reliably across every server.** Control interaction is implementation-specific and must be tested if your system truly has special requirements.

For **exporting an entire directory or syncing data**, prefer Simple Paged Results, dedicated LDAP sync mechanisms, or another strategy instead of VLV. For a UI viewing 20 rows around a specific position in a sorted set, VLV can be a better fit.

## 12. Designing a Fallback When the LDAP Server Does Not Support VLV

A system targeting diverse directories should not assume VLV is always available. Example strategy:

~~~mermaid
flowchart TD
    A["API requests list browsing"] --> B["Check cached capability"]
    B --> C{"VLV and SSS available?"}
    C -->|Yes| D["Attempt bounded VLV + SSS search"]
    D --> E{"Server succeeded?"}
    E -->|Yes| F["Return VLV window + metadata"]
    E -->|No| G["Classify error, record telemetry"]
    C -->|No| H["Choose alternative paging strategy"]
    G --> H
    H --> I{"Simple Paged Results supported?"}
    I -->|Yes| J["PagedResultsDirContextProcessor"]
    I -->|No| K["Bounded search without promising random access"]
    J --> L["Return cursor/next token"]
    K --> L
~~~

A good fallback must **never silently alter API semantics**:

1. When VLV is supported, the UI can request arbitrary positions.
2. When only Simple Paged Results is available, the UI should switch to "Next/Previous" or cursor style; never pretend it can jump directly to page 1000.
3. When neither is available, return only a small subset under a narrow base/filter and strict limits; never pull the entire LDAP tree into memory.
4. If the request uses a **critical control** that the server does not support, handle `unavailableCriticalExtension (12)` properly instead of treating unpaged results as success.
5. Automatic fallbacks may require limits on permissions, cost, duration, and UI notices; never fall back into an unbounded whole-tree query.

### Distinguishing "No VLV" From "VLV Error"

A server may advertise both OIDs yet still fail a specific query due to indexes, permissions, schema, size/time limits, or unsuccessful control responses. Never globally flag a server as "VLV unsupported" immediately after a single failed request.

| Issue category | Resolution |
| --- | --- |
| Root DSE does not advertise VLV | Avoid VLV or review server/provider config with administrators |
| Missing SSS control | Fix the client to send Sort and VLV together |
| Unsuitable sort key | Pick a server-supported attribute; inspect schema/indexes |
| VLV returns `offsetRangeError` | Fix the offset or reload list metadata |
| Expired/invalid cookie | Request a fresh initial window for the current filter/sort |
| ACL denied | Resolve permissions per policy; do not escalate service privileges |
| Server busy/time limit | Narrow base/filter, reduce load, apply bounded retries by error type |
| Unsupported critical control | Use the designed alternative strategy or report unsupported |
| Missing/duplicate results on changing data | Check consistency and sort-key stability before blaming the mapper |

## 13. Crucial Consistency Limitations

VLV does not automatically provide an immutable transactional snapshot across multiple HTTP requests.

Suppose the initial sorted list is:

~~~text
1  An
2  Binh
3  Chi
4  Dung
5  Ha
6  Lan
~~~

The user views the first window, and another process inserts `Bao` in the middle. The updated list becomes:

~~~text
1  An
2  Bao
3  Binh
4  Chi
5  Dung
6  Ha
7  Lan
~~~

If the application fetches the next window using the old offset without appropriate context/consistency handling, the user may see a duplicated or skipped entry.

Effects to anticipate:

- **Filter membership changes:** new entries can enter or leave the matching set.
- **Sort key changes:** an entry can shift from one position to another.
- **Replication lag:** two different backends may observe different counts and orders.
- **Context cookie:** may help the server retain context or optimize traversal, yet does not guarantee a consistent snapshot across all times/servers.
- **ACL changes:** visible entries can change, shifting counts and offsets accordingly.

For workflows **requiring zero omissions or duplicates**, such as data sync or audit exports, evaluate an approach based on immutable identifiers and proper sync/snapshot mechanisms rather than treating VLV as a transactional cursor.

## 14. Error Handling and Operational Monitoring

| Symptom | Possible cause | What to check |
| --- | --- | --- |
| `unavailableCriticalExtension (12)` | Server does not support the critical control | `supportedControl` and actual endpoint |
| `sortControlMissing (60)` in VLV response | Search lacked a matching sort control | Attach aggregate Sort + VLV and inspect responses |
| `offsetRangeError (61)` | Position outside valid bounds | Convert 0-based → 1-based offset; refresh count |
| Unsuccessful sort response | Unsupported sort attribute/rule or resource limits | Sort key, schema, indexes, and SSS result |
| Missing VLV cookie | Server omitted it or processor got no valid response | Inspect response controls; do not assume success |
| `timeLimitExceeded (3)` or timeout | Sort/search too broad | Filter, base, indexing, time limit |
| `adminLimitExceeded (11)` | Exceeded server operational limit | Narrow scope; coordinate with admins |
| `insufficientAccessRights (50)` | Bind account lacks privileges | ACLs, sort attributes, search base |
| `noSuchObject (32)` | Search base does not exist | `ContextSource.base` and relative DN |
| Anomalous list results | Stale cookie, tied sort keys, data changes, or different replica | Target position, sort, identity, and server |
| TLS or authentication failure | Certificates, bind DN/secret, endpoint | TLS/truststore, secret rotation, pooling |

### What Should You Measure?

An LDAP browser service can safely track **non-sensitive metrics**:

- Latency per VLV search, timeout rate, and error outcomes.
- Search base/scope at a safe category level, window size, and allowlisted sort key.
- Actual entries received vs. requested window size.
- Server-reported `targetPosition`, `contentCount`, and cookie reset counts, when permitted by data policy.
- VLV success rate vs. fallback rate.
- Serving LDAP endpoint/replica and capability version if available.

Never log **bind passwords**, sensitive entry attributes, full employee DNs, or raw cookie bytes in general logs. For metadata that could reveal organization size, enforce appropriate visibility and audit policies.

## 15. Security: VLV Does Not Bypass ACLs or Justify Broad Queries

Spring LDAP acquires contexts from `ContextSource`; simple service binds require **LDAPS or StartTLS with verified certificates**, proper CA, and hostname validation. Secrets must come from managed storage rather than hardcoded source strings.

Principles:

1. **Least privilege:** the search account may read only required OUs and attributes.
2. **Narrow base:** search under `ou=people` rather than the entire naming context if the UI only needs employees.
3. **Safe filters:** for user input, use `LdapQueryBuilder`/filter builders; never concatenate raw filter strings.
4. **Sort key allowlist:** never accept arbitrary attribute names from requests. Allow only fields verified for schema, indexes, and access rights.
5. **Bounded page size:** enforce a sensible small cap (e.g., 20–100 depending on the system), plus bounds on offset and total request cost.
6. **API authorization:** who may view the list must be enforced at both the application **and** LDAP ACLs; VLV does not turn internal records into public data.
7. **Cookies and state:** never let clients tamper with `contextID` bytes or reuse cookies from another privilege level.
8. **Timeouts/pooling:** never mix authentication contexts across users; check compatibility of controls, TLS, and pooling in your provider.
9. **Never expose counts publicly by default:** even displaying total headcount may require authorization.

An application can store the VLV cookie in a server-side session, issue a short-lived application reference token to the UI, and bind that token to the user, filter, sort, and base. If the frontend must store a cursor, design separate authentication and authorization checks; never treat an LDAP `contextID` as a security token.

## 16. Testing: From Capabilities to Real Behavior

Unit tests can verify offset arithmetic and how the service constructs processors, yet they **cannot prove the server supports VLV**. You need integration tests against an LDAP server with the feature and proper indexes enabled.

### Unit Testing 1-Based Offsets

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class VlvOffsetTest {
    static int startOffset(int zeroBasedPageIndex, int pageSize) {
        if (zeroBasedPageIndex < 0 || pageSize <= 0
                || pageSize > 100) {
            throw new IllegalArgumentException("Invalid page");
        }
        long offset = (long) zeroBasedPageIndex * pageSize + 1L;
        if (offset > Integer.MAX_VALUE) {
            throw new IllegalArgumentException("Offset overflow");
        }
        return (int) offset;
    }

    @Test
    void firstPageStartsAtOne() {
        assertEquals(1, startOffset(0, 20));
    }

    @Test
    void thirdPageStartsAtFortyOne() {
        assertEquals(41, startOffset(2, 20));
    }

    @Test
    void rejectsInvalidPageSize() {
        assertThrows(IllegalArgumentException.class,
                () -> startOffset(3, 0));
    }
}
~~~

This only tests converting application indices to VLV target offsets; it creates no VLV controls and connects to no LDAP server.

### Unit Testing the Metadata Wrapper

Spring LDAP provides `VirtualListViewResultsCookie` holding the context cookie, target position, and content count:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertArrayEquals;

import org.junit.jupiter.api.Test;
import org.springframework.ldap.control.VirtualListViewResultsCookie;

class VlvCookieTest {
    @Test
    void keepsServerMetadata() {
        byte[] opaque = new byte[]{0x01, 0x02, 0x03};
        VirtualListViewResultsCookie cookie =
                new VirtualListViewResultsCookie(opaque, 21, 1200);

        assertArrayEquals(opaque, cookie.getCookie());
        assertEquals(21, cookie.getTargetPosition());
        assertEquals(1200, cookie.getContentCount());
    }
}
~~~

This test verifies working with the wrapper, **not that 1200 is an actual entry count**. The context cookie in the example is merely dummy bytes; the application must never fabricate a cookie and send it to the server as if it had been issued.

### Essential Integration Test Scenarios

Prepare a lab LDAP server with:

- At least dozens or hundreds of `inetOrgPerson` entries in `ou=people`.
- Several entries sharing the same `cn` to test sort stability.
- UIDs and CNs whose ordering is easy to inspect; avoid real personal data.
- A read-only account authorized to search `uid` and `cn` per policy.
- VLV and SSS controls supported by the server, with appropriate index/sort configuration.

| Scenario | Expected outcome to verify |
| --- | --- |
| Root DSE advertises VLV and SSS | Both OIDs are accurately detected |
| First window of 20 entries | Returns the expected feasible window size and readable metadata |
| Window starting at 21 | No off-by-one error; verify position from response |
| Offset near the end of the list | Does not return more entries than exist or assume 20 are always returned |
| Out-of-bounds offset | Handles `offsetRangeError`/server behavior clearly |
| Missing sort control | Observe how the server rejects or reports missing sort |
| Unsupported sort key | Never treats unsorted results as valid VLV output |
| Server lacks VLV support | Fallback works without loading all entries |
| Tampered/invalid cookie | Reset flow works; never blindly reused across different filters |
| Two users with different ACLs | No leakage of results/cookies across identities |
| Data mutated between two calls | Handles possible duplicates/skips cleanly |
| Broad query triggers limit | Handles size/time/admin limits without escalating privileges |
| Different LDAP backends | Verifies capabilities and cookie compatibility |

Never test by suddenly loading an entire production DIT. Server-side sort and VLV over large datasets can consume substantial resources even though each response contains few entries.

## 17. Lab Exercise: Building a Fallback-Capable LDAP Browser UI

An HR system holds 50,000 profiles under `ou=people`. A web screen displays 25 people at a time, sorted by a name attribute, and supports jumping to an arbitrary page when infrastructure permits. The application uses Spring LDAP with `ContextSource.base=dc=example,dc=org`.

### Tasks

1. List the **two request OIDs** the server must support to use VLV under the traditional model.
2. Explain why enabling the VLV control without Server-Side Sort is wrong.
3. If the UI numbers pages starting at 0, which VLV target offset does page 4 (`pageIndex=3`) with `pageSize=25` start at?
4. Does `contentCount=50000` in the response guarantee that every subsequent request will still see exactly 50,000 entries?
5. Can `contextID` be arbitrarily resent with a different filter or to a different server?
6. Which Spring LDAP class combines VLV and SSS?
7. If Root DSE lists only `1.2.840.113556.1.4.319` and no VLV OID, what should the UI do?
8. Why can a non-unique `cn` make scrolling behavior unstable?
9. If a user enters a search keyword, should you concatenate it directly into `(cn=*...*)` or use a safe builder?
10. If the app receives a list yet the response control reports VLV failure, can the call be considered successful?

### Answers and Explanations

| Question | Answer |
| --- | --- |
| 1 | VLV `2.16.840.1.113730.3.4.9` and SSS `1.2.840.113556.1.4.473` |
| 2 | There is no reliable global order for VLV positioning; the server may return `sortControlMissing` |
| 3 | `3 * 25 + 1 = 76`, because VLV offsets are 1-based |
| 4 | No. It is metadata for that server evaluation; the result set may change and counts may be estimated |
| 5 | No. The opaque cookie is tied to request/server context according to provider rules |
| 6 | `VirtualListViewControlAggregateDirContextProcessor` |
| 7 | Consider `PagedResultsDirContextProcessor` with a cursor/next UI; do not promise random access |
| 8 | Entries sharing the same sort key can shift order between windows; a secondary/stable key is needed |
| 9 | Use `LdapQueryBuilder`/filter builders, and restrict wildcards, base, scope, and allowed fields |
| 10 | No. Always inspect sort/VLV outcomes, handle errors, or fall back per contract |

### Fallback Design Exercise

Fill in the corresponding behavior:

~~~text
Capability check outcome:
A. VLV + SSS available
B. Paged Results available, no VLV
C. Neither mechanism available

Requirements:
- Which feature is enabled?
- May the UI jump to an arbitrary page?
- What limits prevent excessive load?
~~~

Hints:

- **A:** use VLV with verified filter/sort/indexes; enable position jumping only when queries actually succeed.
- **B:** use Simple Paged Results with a cursor; the UI primarily navigates sequentially.
- **C:** restrict searches tightly and warn that large-list browsing is unsupported; never pull all entries and simulate "fake pagination."

## 18. Production Readiness Checklist for VLV

- [ ] Confirm whether **positional random-access** is genuinely required.
- [ ] Inspect the Root DSE of **the exact LDAP endpoint**, checking both VLV OID and SSS OID.
- [ ] Verify the server/indexes/ACLs actually execute VLV for the chosen filter, base, and sort key.
- [ ] Use `VirtualListViewControlAggregateDirContextProcessor` to attach both VLV and Sort.
- [ ] Send only safe filters, allowlisted sort keys, and bounded search base/scope.
- [ ] Convert 0-based UI offsets to 1-based VLV target offsets and guard against overflow.
- [ ] Never treat `contentCount` as an immutable exact total or the cookie as a guaranteed snapshot.
- [ ] Manage cookies on the backend, bound to query and identity; handle expired cookies.
- [ ] Inspect response controls and errors; never treat a non-null `List` as success.
- [ ] Provide a fallback to Simple Paged Results or bounded search, and reflect actual capabilities in the UI.
- [ ] Monitor timeouts, indexes, search cost, admin limits, and server capacity under heavy load.
- [ ] Protect connections with LDAPS/StartTLS, verify certificates, and store secrets safely.
- [ ] Unit-test offset/cookie logic; integration-test VLV/SSS, unsupported servers, and mutating data on an LDAP lab.

## 19. Key Takeaways

- **Virtual List View** lets you request **a window around a position or value** inside a **server-side sorted** result set; it is neither an LDAP filter nor Java list slicing.
- **Server-Side Sort is an essential companion** to VLV. The client must send both VLV and SSS controls; the server must support them **in practice**, not just syntactically.
- **Discover capabilities via Root DSE `supportedControl`** and verify in a lab directory. Spring LDAP provides VLV and aggregate processors, yet a Java dependency cannot enable a feature disabled on the server.
- **VLV offsets are 1-based; `contentCount` and `contextID` are server metadata**, not immutable count guarantees or tokens portable across arbitrary servers/queries.
- **VLV differs from RFC 2696 Simple Paged Results**: VLV targets positions in a sorted list, whereas paging targets sequential traversal via cookies.
- **Schema, matching rules, indexes, ACLs, sort-key uniqueness, and mutating data** all affect results. A small window does not prove server processing is cheap.
- Always implement **safe fallbacks, resource limits, TLS, and integration tests** before enabling VLV in a production UI.

### References

- [Spring LDAP — Javadoc package `org.springframework.ldap.control`](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/control/package-summary.html)
- [Spring LDAP — VirtualListViewControlAggregateDirContextProcessor](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/control/VirtualListViewControlAggregateDirContextProcessor.html)
- [Spring LDAP — VirtualListViewResultsCookie](https://docs.spring.io/spring-ldap/docs/current/api/org/springframework/ldap/control/VirtualListViewResultsCookie.html)
- [Spring LDAP — Processing the DirContext](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html)
- [IETF Internet-Draft — LDAP Extensions for Scrolling View Browsing of Search Results](https://datatracker.ietf.org/doc/html/draft-ietf-ldapext-ldapv3-vlv-09)
- [RFC 2891 — LDAP Control Extension for Server Side Sorting of Search Results](https://www.rfc-editor.org/rfc/rfc2891)
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696)
- [RFC 4512 — LDAP Directory Information Models, Root DSE](https://www.rfc-editor.org/rfc/rfc4512)
