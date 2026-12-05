# Paginating Subtree Searches with Server Controls

## 1. Practice Problem and Target Outcomes

An enterprise manages tens of thousands of employees in an LDAP directory. A Spring Boot application uses **Spring LDAP** to read user entries under **ou=people,dc=example,dc=org**, syncing display names and emails into an internal system. With only a few dozen entries, a single **LdapTemplate.search()** returning a list is sufficient. However, when a subtree contains tens of thousands of entries, an unpaginated query can hit server size limits, timeouts, high memory consumption, and recovery difficulties if an error occurs mid-run.

The goal of this **Integrated Practice** lab is to implement **server-side paginated LDAP subtree searches**, using the **Simple Paged Results Control (RFC 2696)** via Spring LDAP's **PagedResultsDirContextProcessor**. Learners will:

1. Distinguish **search scope**, **page size**, **server size limit**, and **page cookie**.
2. Configure **ContextSource** with TLS and a least-privilege read account.
3. Write a subtree query using **LdapTemplate**, **SearchControls**, and a server control.
4. Process multiple pages using cookies until the server confirms no more data remains.
5. Map attributes to a DTO without leaking JNDI into the business layer.
6. Bound resources, handle errors, and distinguish an empty result from an incomplete scan.
7. Test against an LDAP server that actually supports paged results, including data changes between pages.

**Lab deliverables:** a component that reads page by page and forwards batches to a consumer; a test suite verifying results and failure handling; and an operational checklist prior to running against a live directory.

## 2. Understanding DIT Structure and Subtree Search

A **DIT (Directory Information Tree)** is a tree of entries identified by **DN (Distinguished Name)**. For example:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=lan
│   ├── uid=minh
│   ├── uid=hoa
│   └── uid=an
├── ou=groups
│   └── cn=staff
└── ou=services
    └── cn=sync-reader
~~~

When **ContextSource** has base **dc=example,dc=org**, the search base parameter **ou=people** in **LdapTemplate** is normally interpreted as a name *relative to the configured base*. Do not append **dc=example,dc=org** again unless a custom ContextSource configuration and API explicitly use absolute DNs.

Standard JNDI search scopes:

| Scope | Coverage | Example When Base Is ou=people |
| --- | --- | --- |
| **OBJECT_SCOPE** | Only the base entry itself | `ou=people` itself |
| **ONELEVEL_SCOPE** | Direct child entries of the base | `uid` entries directly under `ou=people` |
| **SUBTREE_SCOPE** | Base and all descendant levels | Including `uid` entries in nested OUs if the filter matches |

This lab selects **SUBTREE_SCOPE** to find users at all levels under **ou=people**. A fixed filter **(objectClass=inetOrgPerson)** restricts the returned entry type. In practice, a stricter filter may be needed to exclude technical accounts and out-of-scope OUs.

## 3. Why Result Limits and Pagination Are Not the Same

Suppose the server holds 12,000 employees and enforces a default limit of 1,000 entries per search.

- **Unpaginated search:** a single request may be rejected, throw **SizeLimitExceededException**, or return truncated results depending on server/client handling. Never treat the first 1,000 records as all 12,000 records.
- **Application-side pagination after search:** calling search to fetch every entry and then slicing the list into batches of 200 in Java. This **does not reduce** the limit or load of the initial LDAP operation.
- **LDAP server-side pagination:** the client sends a request with page size 200 via the **Simple Paged Results Request Control**; the server returns a chunk of results and a cookie so the client can request the next page.

~~~mermaid
sequenceDiagram
    participant App as Spring LDAP client
    participant Server as LDAP server
    App->>Server: Subtree search + pageSize=200, empty cookie
    Server-->>App: Page 1 + cookie C1
    App->>Server: Same search + pageSize=200, cookie C1
    Server-->>App: Page 2 + cookie C2
    App->>Server: Same search + pageSize=200, cookie C2
    Server-->>App: Last page + empty cookie
    Note over App: Only now treat the scan as complete
~~~

**Page size** is the number of entries the client requests per page; the server still enforces its own policies and limits. **Cookie** is an opaque byte array issued by the server, not a page number or offset. Never edit a cookie, transfer a cookie from one query to another, or assume it persists across restarts.

## 4. Simple Paged Results Control – RFC 2696

LDAP Simple Paged Results has OID **1.2.840.113556.1.4.319**. A request carrying this control includes:

- **size:** desired page size.
- **cookie:** empty on the first request; thereafter, the cookie returned by the server in the previous response.

The response control contains an **estimated result size** (an estimate, which may be 0) and a **cookie** for the next call. An **empty cookie** indicates the server has no further pages in that search context. The estimated count is **not** a valid basis for declaring a full scan complete.

Search calls across pages must preserve the **same base, scope, filter, and relevant attributes/search options**. Some servers bind the cookie to session state or the specific connection; testing against your actual topology and pool configuration is mandatory.

**Key caveat:** RFC 2696 **does not guarantee a consistent snapshot** of the entire subtree when entries are created, deleted, or moved during a scan. Entries may appear twice or disappear between pages; pagination is a way to bound result chunks, **not automatically a CDC sync mechanism or transaction**.

## 5. Preparing the LDAP Server and Test Data

Recommended environment:

| Component | Role |
| --- | --- |
| Java 17+ and compatible Spring Boot | Runs the Java application |
| Spring LDAP using **LdapTemplate** | Sends searches and receives controls |
| LDAP server supporting RFC 2696 | Performs actual server-side pagination |
| Test directory with **ou=people** OU | Controlled search scope |
| Dedicated LDAP read account | Read permission restricted to the subtree and needed attributes |
| TLS/LDAPS or StartTLS | Protects credentials and data in transit |
| JUnit 5 test suite | Verifies integration and error cases |

Test data can include 5–7 **inetOrgPerson** entries, each with **uid**, **cn**, **sn**, and **mail**. If the server supports the operational attribute **entryUUID**, request it explicitly and verify the bind account is allowed to read it.

Sample entry:

~~~ldif
dn: uid=lan,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: lan
cn: Nguyen Lan
sn: Nguyen
mail: lan@example.org
~~~

**Schema note:** values like **entryUUID** are server-managed and must not be manually declared during LDIF import. Active Directory uses **objectGUID** (binary); the **entryUUID** mapper example in this lesson only applies when the schema/server supports it.

Before coding, confirm the server actually supports **Simple Paged Results** (check supported controls and run a paginated search). Do not rely on the server accepting a TCP connection as proof that the control works.

## 6. Configuring ContextSource and Secure Connections

Spring Boot configuration example using **LDAPS**:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Prerequisites before running:

1. **Use TLS properly:** valid truststore, certificate and hostname verification. Never disable TLS checks to bypass certificate errors.
2. **Never hard-code secrets:** supply bind DN/password via runtime secret configuration.
3. **Least-privilege read access:** the service account reads only the target subtree and needed attributes; no group-edit or password-read rights.
4. **Timeouts:** configure connect timeout, read timeout, and per-search execution time limit; **SearchControls.setTimeLimit** does not replace network read timeouts.
5. **Pooling:** verify connection retention, bind state, and TLS/StartTLS handling. Never mix sessions of different principals.
6. **Resource limits:** cap page size, maximum pages, and maximum total entries per scan.

This lab uses **LdapTemplate** for direct control access. **LdapClient** or ODM can assist with entry manipulation or mapping, but when you need server controls for paged results, choose an API capable of sending and receiving the corresponding control. Never assume an API that supports plain searches also implements paging.

## 7. Designing the DTO and Page-Processing Contract

The business layer does not need to see cookies, JNDI **SearchControls**, **DirContextOperations**, or **NamingException**. The infrastructure layer maps attributes into a neutral DTO:

~~~java
// domain/DirectoryPerson.java
package com.example.paging.domain;

public record DirectoryPerson(
        String directorySource,
        String stableEntryId,
        String login,
        String displayName,
        String email
) {}
~~~

A batch-receiving interface:

~~~java
// application/DirectoryPageSink.java
package com.example.paging.application;

import com.example.paging.domain.DirectoryPerson;
import java.util.List;

@FunctionalInterface
public interface DirectoryPageSink {
    void accept(List<DirectoryPerson> page);
}
~~~

Assuming downstream persistence in SQL, the sink can perform an **idempotent upsert** per record keyed by **(directorySource, stableEntryId)**. Never accumulate a List holding all results just to re-slice it into pages. For read-only display apps, the sink can process a page immediately and discard it from memory.

We publish **ScanStats** only after **all** pages are read successfully; if an error occurs mid-way, **never return a "scan completed" status with partial data**.

~~~java
// application/ScanStats.java
package com.example.paging.application;

public record ScanStats(int pagesRead, long entriesRead) {}
~~~

## 8. Implementing Spring LDAP PagedResultsDirContextProcessor

Spring LDAP supports control handling through **DirContextProcessor**. **PagedResultsDirContextProcessor** manages the cookie across search requests inside a loop; check exact API compatibility with your project's Spring LDAP version.

The code below uses the **LdapTemplate.search(base, filter, SearchControls, ContextMapper, DirContextProcessor)** overload. The goal is to read one page at a time and pass batches to the consumer without holding the entire dataset in RAM.

~~~java
// infrastructure/ldap/SpringLdapSubtreePager.java
package com.example.paging.infrastructure.ldap;

import com.example.paging.application.DirectoryPageSink;
import com.example.paging.application.ScanStats;
import com.example.paging.domain.DirectoryPerson;
import java.util.List;
import javax.naming.directory.SearchControls;
import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;

public final class SpringLdapSubtreePager {

    private static final String SOURCE = "corp-openldap";
    private static final String BASE = "ou=people";
    private static final String FILTER = "(objectClass=inetOrgPerson)";
    private static final int PAGE_SIZE = 200;
    private static final int MAX_PAGES = 500;
    private static final long MAX_ENTRIES = 100_000L;

    private final LdapTemplate ldap;

    public SpringLdapSubtreePager(LdapTemplate ldap) {
        this.ldap = ldap;
    }

    public ScanStats scan(DirectoryPageSink sink) {
        SearchControls controls = new SearchControls();
        controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
        controls.setReturningAttributes(
                new String[] { "uid", "cn", "mail", "entryUUID" });
        controls.setTimeLimit(15_000);

        PagedResultsDirContextProcessor paging =
                new PagedResultsDirContextProcessor(PAGE_SIZE);

        int pages = 0;
        long entries = 0;

        do {
            List<DirectoryPerson> page = ldap.search(
                    BASE,
                    FILTER,
                    controls,
                    (ContextMapper<DirectoryPerson>) context -> {
                        DirContextOperations entry =
                                (DirContextOperations) context;
                        return new DirectoryPerson(
                                SOURCE,
                                required(entry, "entryUUID"),
                                required(entry, "uid"),
                                entry.getStringAttribute("cn"),
                                entry.getStringAttribute("mail"));
                    },
                    paging);

            pages++;
            entries += page.size();
            if (pages > MAX_PAGES || entries > MAX_ENTRIES) {
                // Must not mark scan complete if limit is exceeded.
                throw new DirectoryScanLimitException(
                        "Subtree scan budget exceeded");
            }

            sink.accept(List.copyOf(page));
        } while (paging.hasMore());

        return new ScanStats(pages, entries);
    }

    private static String required(
            DirContextOperations entry, String attributeName) {
        String value = entry.getStringAttribute(attributeName);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing LDAP attribute: " + attributeName);
        }
        return value;
    }
}
~~~

~~~java
// infrastructure/ldap/DirectoryScanLimitException.java
package com.example.paging.infrastructure.ldap;

public final class DirectoryScanLimitException
        extends RuntimeException {
    public DirectoryScanLimitException(String message) {
        super(message);
    }
}
~~~

### Component-by-Component Explanation

**SearchControls.SUBTREE_SCOPE** traverses all descendant branches under the base. **BASE** is relative to ContextSource; the filter is fixed on objectClass to return only person entries. **setReturningAttributes** cuts payload size and states explicitly which attributes the mapper requires. **setTimeLimit(15_000)** sets a JNDI search time limit; configure network timeouts separately and benchmark against a real server.

**PagedResultsDirContextProcessor(PAGE_SIZE)** prepares the request control. The same **paging** instance must be reused across the entire loop because it stores the newly returned cookie for the next page. **paging.hasMore()** indicates whether more pages exist per the processed response control; **do not stop simply because a page returned fewer than PAGE_SIZE entries** or because the estimate is 0.

**DirectoryPageSink** receives one page at a time. If the sink writes to SQL, use short transactions, idempotent handling, and error propagation so the scan is never marked complete if the sink fails. MAX_PAGES/MAX_ENTRIES guardrails protect load; if hit, treat the scan as **incomplete** and raise an error.

**Deployment detail to verify with your server:** some directories require the cookie to be sent over the same LDAP connection or session. If LdapTemplate opens and closes contexts between pages and the server rejects cross-connection cookies, configure a **single-context** scope using the appropriate Spring LDAP mechanism (such as **SingleContextSource**) and test connection affinity. Never assume pooling automatically guarantees the same connection.

**Never use a DN as a business key:** `entryUUID` is an example of a stable ID on many OpenLDAP servers. When an entry is moved or renamed, match on **directorySource + stableEntryId**. A DN from **entry.getDn()** may be relative; never reconstruct it from login if you need to modify an entry later.

## 9. Verifying Server Controls and Supported Permissions

Before running the scanner in production, verify **the control is actually processed by the server**:

- The LDAP server advertises the control or accepts paginated searches in real tests.
- Searches return RFC 2696 response controls and the processor captures the cookie.
- Subsequent pages advance using the previous server cookie rather than repeating the same entries infinitely.
- The final page returns an empty cookie and the loop terminates.
- Wrong ACLs, non-existent search bases, mismatched filters, or differing schemas produce distinguishable results/errors.
- When the server does not support the control, **fail explicitly**; never silently fall back to an unpaginated search on large datasets.

If a library or server cannot work with PagedResultsDirContextProcessor in your project context, select an LDAP client/control implementation capable of sending **Simple Paged Results** properly. Never replace it with in-memory Java list slicing and call it server-side pagination.

### Testing with LDAP CLI Tools

In a test environment where **ldapsearch** supports paged results:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "cn=sync-reader,ou=services,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  -E "pr=2/noprompt" \
  "(objectClass=inetOrgPerson)" uid cn mail entryUUID
~~~

The command uses **-W** for interactive password entry, avoiding passwords on the command line. Syntax depends on the **ldapsearch** build, and **-E pr=...** must be supported by the tool. Do not treat a zero exit code as sufficient: inspect the unique IDs returned and verify read access to operational attributes.

## 10. Filters, DNs, and Input Protection

In the code example, the filter is a constant with no user input. If the application needs to search by department or login prefix, **never concatenate HTTP parameters into LDAP filter strings**.

~~~java
// LdapQueryBuilder builds filters with value escaping.
org.springframework.ldap.query.LdapQuery query =
        org.springframework.ldap.query.LdapQueryBuilder.query()
                .base("ou=people")
                .where("uid").is(userProvidedLogin);
~~~

With search APIs using **SearchControls + DirContextProcessor**, dynamic filters must be constructed and encoded using a safe LDAP filter API before passing to the overload. Keep attribute names, search base, and operation type under application control; never accept raw filters from clients.

DNs follow a different grammar from filters. When building a DN:

~~~java
javax.naming.Name dn =
        org.springframework.ldap.support.LdapNameBuilder.newInstance()
                .add("ou", "people")
                .add("uid", userProvidedLogin)
                .build();
~~~

**Do not split a DN with split(",")**, because an RDN can contain escaped commas. Do not use DN or email as a default stable identity; an entry's name can change when moved across OUs.

## 11. Pagination Does Not Provide a Consistent Snapshot

Suppose you read page 1 and an external administrator moves **uid=lan** to another OU, adds a new user, and deletes an entry while page 2 is being generated.

Depending on the server, the following can happen:

- An entry appears on two pages or is skipped when ordering/traversal paths shift.
- Two pages reflect observations from two different points in time.
- An entry deleted after page 1 is read will not appear in subsequent pages.
- A page cookie may expire or become invalid if the server/context changes.

**Do not assume a paged search run is a point-in-time snapshot.** If results feed a SQL sync, the sink must upsert by stable ID and be idempotent to tolerate duplicate records. Detecting deletions requires a **change feed/tombstone** or a full reconciliation process with guardrails—never infer deletions from the IDs observed in an interrupted scan.

Some servers support **server-side sort controls (RFC 2891)** to improve deterministic ordering alongside paging. Even so, sorting **does not create a transactional snapshot**; combining controls requires testing because server support varies.

## 12. Checkpoints, Recovery, and Are Cookies Bookmarks?

A common question: "Can we store page 7's cookie in PostgreSQL and resume from page 8 tomorrow?"

**Never treat RFC 2696 paging cookies as durable checkpoints by default.** A cookie belongs to a specific search context and server. It can expire, be valid only for a single session, or be rejected by another replica. Across restarts or failovers, choose an appropriate strategy:

1. **Re-scan from the beginning** with the same scope/filter and write **idempotently** to the projection. Fits moderate data volumes and periodic scans.
2. **Use a server-supported incremental sync mechanism**, such as RFC 4533 LDAP Content Synchronization or AD DirSync, if the problem requires durable change checkpoints. These are **different controls** with their own cookies and semantics.
3. **Reconcile by stable ID**, checking record counts and anomaly thresholds before declaring a scan complete.

If a scan fails on page 5, never record **completed=true**, never delete unseen records, and never treat the first 4 pages as the entire directory. Because downstream upserts run per page, re-scanning from the start must safely handle already-written entries.

To manage deletions via full scans, you can use a **generation ID**: tag every ID seen during the current scan; only after **all pages succeed** compare unseen IDs, backed by policies to prevent false deletes when replicas, ACLs, or scopes change.

## 13. Pagination Errors and Exception Handling

A robust scanner cares about more than just the result list. Errors must be distinguished:

| Error or Result | Interpretation | Handling |
| --- | --- | --- |
| Valid final page, empty cookie | Server confirms no further results | Complete scan |
| Page with 0 entries but continuing cookie | Server signals more pages exist | Follow control and check progress; guard against infinite loops |
| **CommunicationException** or timeout | Unclear if all entries were read | Mark scan incomplete, bounded retry |
| **SizeLimitExceededException** | Search hit a limit, not the last page | Fail; inspect server limits and paging control |
| **NoPermissionException** / bad bind | Lacks subtree/attribute read permission | Fail and alert on configuration/ACL |
| **NameNotFoundException** on search base | Base missing or malformed | Configuration error; do not treat subtree as empty |
| Mapper missing **entryUUID** | Data/schema/ACL violates contract | Fail or quarantine per policy; do not fabricate ID from DN |
| Invalid/expired cookie | Paging session disrupted | Start a new scan; never guess offsets |
| SQL sink fails on page N | Not all data applied | Stop, do not mark complete; rerun idempotently |
| Page count exceeds budget | Possible misconfiguration or oversized directory | Fail and require controlled adjustment |

**Spring LDAP** normally translates JNDI exceptions into runtime subtypes under **org.springframework.ldap**. Your adapter should translate them into application exceptions such as **DirectoryUnavailable**, **DirectoryAccessDenied**, and **DirectoryScanIncomplete**. Never leak **javax.naming.NamingException** or infrastructure exception types into domain services.

**Avoid catching all Exceptions and returning an empty List.** Doing so can trick a sync job into thinking every account vanished. Always distinguish **genuinely zero entries** from **incomplete read due to error**.

When aborting a paging loop, some LDAP servers retain resources tied to the paged search. RFC 2696 defines sending a request with page size 0 and the current cookie to abandon the sequence when supported. In Spring LDAP implementations, inspect context management APIs and connection lifecycles to **cancel or release** resources properly on abort; never assume an exception automatically closes the server-side paging session.

## 14. Rate Limiting and Observability

Even at 200 entries per page, a job can generate heavy load if it scans hundreds of thousands of entries multiple times per minute.

Design controls should include:

- **PAGE_SIZE** tuned from measurements, e.g., starting around 100–500 rather than a huge default.
- **MAX_PAGES, MAX_ENTRIES, and deadline** per scan, plus per-directory-source quotas.
- **Backpressure:** the sink processes pages at database speed rather than buffering all pages in an unbounded queue.
- **Rate limits and retry/backoff** with jitter; avoid running multiple concurrent full scans over the same subtree unnecessarily.
- **Cancellation** on deployment shutdown; record scan incomplete rather than reporting sync complete.
- **Metrics:** page count, entries per page, per-search latency, total scan duration, retry count, failure codes, duplicate IDs, and time since last successful scan.

Never log full DNs, emails, or cookies at standard log levels; cookies are opaque values, and metric labels containing logins spike cardinality and leak data. Logging **source ID**, **scan ID**, page count, error category, and correlation ID suffices in most cases.

## 15. Unit Testing the Batch Consumer and Business Boundary

No LDAP server is required to test upsert rules and batch consumption. Suppose the application has a repository storing identity projections by **(directorySource, stableEntryId)**:

~~~java
// application/DirectoryProjectionWriter.java
package com.example.paging.application;

import com.example.paging.domain.DirectoryPerson;
import java.util.List;

public interface DirectoryProjectionWriter extends DirectoryPageSink {
    void upsertIdempotently(DirectoryPerson person);

    @Override
    default void accept(List<DirectoryPerson> page) {
        for (DirectoryPerson person : page) {
            upsertIdempotently(person);
        }
    }
}
~~~

Recommended unit tests:

1. Two pages containing the same **stableEntryId** do not create two SQL rows.
2. Page 1 succeeds, page 2 fails: scan is not marked **COMPLETED**.
3. Re-running from the beginning does not overwrite application-owned fields (roles, preferences).
4. Changes to **cn/mail** update from the source of truth, while a DN rename keeps the same stable ID.
5. Exceptions thrown by the sink are not swallowed by the scanner to return a successful **ScanStats**.
6. Records missing an ID raise an error or quarantine clearly instead of deriving an ID from login/DN.

Unit tests cannot prove the server actually returns cookies; dedicated integration tests are required for RFC 2696.

## 16. Integration Testing with a Paging-Capable LDAP Server

This is a mandatory part of the practice lab. Prepare a test LDAP server with 7 **inetOrgPerson** entries in the subtree, page size **2**, and another entry outside **ou=people**.

| Test Case | Acceptance Criterion |
| --- | --- |
| Subtree search with small page size | Receives all 7 valid IDs across **multiple pages**, excluding entries outside subtree |
| Nested OU under ou=people | Entry in child OU is found by **SUBTREE_SCOPE** |
| ONELEVEL_SCOPE comparison | Grandchild entries are not returned |
| Filter matches exact objectClass | Excludes **groupOfNames** or organizationalUnit entries |
| Request control works | Server accepts RFC 2696 control, returns response cookies, and stops on empty cookie |
| Entry count not divisible by page size | Loop terminates cleanly without dropping the last page |
| Entry added/moved mid-scan | Test acknowledges non-snapshot semantics; reconciliation remains safe |
| Size limit or unsupported control | Scanner fails clearly and never marks complete |
| Service account lacks permission | Permission error stays distinct from an empty result |
| LDAP timeout or dropped connection | Scan incomplete; retries do not wipe target data |
| Disabled TLS or invalid certificate | Connection fails per policy; TLS verification is never bypassed |
| Special characters in uid | If filter is dynamic, query is escaped; no LDAP injection |

Do not assert that **every page strictly contains 2 entries** across all servers. Assert the **final set of stable IDs**, total records processed, cookie progression, and termination condition. Result ordering must not be assumed stable without a verified server-side sort mechanism.

For OpenLDAP, request read permission on **entryUUID**; for AD, adapt mapping to **objectGUID**. An embedded test LDAP server can verify searches and mappers, but if it does not support RFC 2696 it **cannot validate** server-side pagination; use a compatible server/control.

## 17. Extension Exercise: From Scanning to Reliable Synchronization

Suppose the system must sync 100,000 entries into PostgreSQL every night and may be interrupted mid-run. Add:

1. **Run ID and state:** RUNNING, COMPLETED, FAILED, or ABORTED. Mark COMPLETED only after the last page and successful sink processing.
2. **Idempotent upsert:** unique key on source + stable ID, separating LDAP-owned columns from application-owned columns.
3. **Generation reconciliation:** never mark unseen records deleted before a full scan completes.
4. **Load guardrails:** page size, max pages, timeouts, concurrent scan cap, and backoff.
5. **Recovery:** when a cookie expires after a restart, re-scan from the start using idempotent upserts; never try to resume by page number.
6. **Delta sync:** if full scans create too much load, evaluate a server-supported change feed such as RFC 4533 or AD DirSync; do not confuse their cookies with RFC 2696.
7. **Security:** control the bind account, TLS, ACLs, and avoid logging credentials or cookies.

### Grading Checklist

| Criterion | Passing Condition |
| --- | --- |
| Server-side paging | Uses RFC 2696 control and cookies returned by the LDAP server |
| Subtree search | Uses SearchControls.SUBTREE_SCOPE with correct base/filter |
| Termination condition | Driven by cookie/hasMore, not by page size |
| Memory protection | Streams each batch to the sink without buffering everything in a List |
| Identification | Includes source ID and stable entry ID |
| Error handling | Never marks complete on timeout, size limit, mapper error, or sink error |
| Idempotency | Reruns or duplicate entries do not create duplicate rows |
| Security | LDAPS/StartTLS, secret-backed credentials, least-privilege ACLs |
| Observability | Tracks page count, entry count, duration, failures, and scan status |
| Testing | Integration tests against a control-supporting server, not mocks alone |

## 18. Summary

**Paginating subtree searches with a server control** is not splitting a Java list into chunks. It is a sequence of LDAP searches carrying the **Simple Paged Results Control**, server-managed cookies, and a properly managed query lifecycle.

In Spring LDAP, **LdapTemplate + SearchControls.SUBTREE_SCOPE + PagedResultsDirContextProcessor** provides a solid pattern for practicing the mechanism. Production implementations must verify server support, connection affinity, resource limits, TLS, and schemas; treat paging cookies as opaque values; distinguish completed scans from failed scans; and never assume a scan yields a consistent snapshot. When feeding a synchronization pipeline, add stable IDs, idempotent upserts, and reconciliation so the application stays safe even as the directory changes between pages.
