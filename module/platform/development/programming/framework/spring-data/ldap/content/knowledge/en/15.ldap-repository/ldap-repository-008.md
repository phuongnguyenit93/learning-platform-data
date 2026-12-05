# Multi-Entry Operations and Resulting LDAP Request Count

> **Chapter:** LDAP Repository  
> **Module:** SPRING_DATA_LDAP — accessing an LDAP directory service via Spring Data LDAP, mapping hierarchical entries to Java objects, querying via repository/LdapTemplate, and performing safe CRUD.

When an application processes a list of a few hundred or several thousand users, the question is not just whether the repository has a `saveAll()` or `findAllById()` method, but **how many LDAP requests each call generates**, how many entries the server returns, whether extra lookups are triggered per entry, and how the number of round trips affects latency.

LDAP is a client–server protocol. A single SearchRequest can return multiple entries in one search; conversely, Add, Modify, and Delete normally act on **a single specified entry**. Thus, reading multiple entries can combine conditions into one SearchRequest, whereas writing or deleting multiple entries typically requires multiple separate LDAP operations.

Spring Data LDAP provides repository abstractions for operating on entities, yet **a convenient method name does not automatically mean a bulk command at the protocol layer**. You must understand requests/responses, inspect the implementation for your Spring Data LDAP version, and measure against a real directory.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish Java repository call count, LDAP request count, response message count, and returned entry count.
2. Estimate request counts for `findById`, `findAll`, `findAllById`, `saveAll`, and `deleteAll`.
3. Recognize N+1 LDAP operations when reading a list and then looking up each entry individually.
4. Use a single SearchRequest with a combined filter to retrieve multiple entries by key list.
5. Paginate results using the LDAP paged results control when supported by the server.
6. Understand why writing/deleting across multiple DNs typically remains multiple LDAP requests.
7. Choose between `LdapRepository` and `LdapTemplate` based on requirements and request-count limits.
8. Design batch size limits, timeouts, retries, idempotency, and concurrency.
9. Test and observe request counts at the LDAP layer rather than merely counting Java method calls.

## 2. Distinguishing Different Kinds of "Counts"

A Java API may be invoked only once yet generate many LDAP requests; conversely, a single LDAP SearchRequest can return hundreds of entries.

| Concept | Example | How to Interpret |
|---|---|---|
| Java method call | `repository.findAll()` | One application method invocation |
| LDAP request operation | SearchRequest, AddRequest, ModifyRequest, DeleteRequest | One protocol request sent to the directory |
| LDAP response message | SearchResultEntry, SearchResultDone, SearchResultReference | Responses for a search or operation |
| Entry returned | 500 employees from one search | Number of data objects, not request count |
| Network round trip | Client sends request and receives reply | Depends on connection, latency, and exchange pattern |
| TCP connection | Opened or reused LDAP connection | Not equal to LDAP operation count |

Example:

~~~text
Application calls once:
  ldapTemplate.search(...)

LDAP protocol:
  1 SearchRequest
  500 SearchResultEntry
  1 SearchResultDone
~~~

This is still **one SearchRequest**, even though the server returns many response messages and entries. When paging is enabled, a single logical query can require multiple SearchRequests, one per page.

Another key point: the LDAP protocol has no standard operation named `LookupRequest`. When an application calls `LdapTemplate.lookup(...)`, the JNDI provider implements entry-read semantics using appropriate LDAP operations, typically a `baseObject`-scope search; measure on your actual provider instead of guessing request counts from method names.

## 3. Does an LDAP Operation Affect One or Multiple Entries?

Basic operations have different scopes:

| LDAP Operation | Typical Scope | Can Return Multiple Entries? |
|---|---|---|
| Search | One base, scope, and filter | **Yes**, returns multiple matching entries |
| Add | One new DN | No |
| Modify | One DN | No; may contain multiple ModificationItems for that same entry |
| Delete | One DN | No |
| ModifyDN | One entry whose RDN/location changes | No |
| Compare | One DN and one assertion | No |

Therefore:

- One SearchRequest can read multiple users if filter and scope fit.
- One ModifyRequest can update multiple attributes on **the same entry**.
- Updating email on 100 different DNs typically requires 100 ModifyRequests.
- Deleting 100 different entries typically requires 100 DeleteRequests.
- LDAP does not provide a general bulk CRUD request to submit a list of 100 DNs in a single standard operation.

Some directories offer vendor extensions or specialized features, but never assume `LdapRepository`/`LdapTemplate` uses them automatically. Specifically, the atomicity of multiple changes inside **one ModifyRequest** is not a transaction across multiple entries.

## 4. Estimating Request Counts for Repository Operations

The table below describes a **typical model for planning**, not a replacement for inspecting source/traces of the exact Spring Data LDAP version you run.

| Method / Flow | Common LDAP Pattern | Initial Estimate |
|---|---|---:|
| `findByUid(uid)` | One SearchRequest with UID filter | 1 search |
| `findAll()` | One SearchRequest for repository scope | 1 search if unpaged/no continuation |
| `findById(id)` | Read entry by DN, typically base-scope read/search | About 1 read |
| Calling `findById` in a loop of N IDs | One read per ID | About N reads |
| `findAllById(ids)` | May iterate per ID depending on implementation | Check version; possibly N reads |
| `save(entity)` | Add or write operation per repository/ODM semantics | At least one write operation for the entry on write path |
| `saveAll(entities)` | Usually processes per entity; no standard bulk Add | Possibly N writes |
| `deleteById(id)` | Deletes one DN | 1 DeleteRequest |
| Deleting N IDs individually | One DeleteRequest per DN | N deletes |
| `deleteAll(entities)` | Usually iterates delete per entity | Possibly N deletes |
| Search then look up details per result | One search plus N reads | 1 + N reads |

**Why only "estimates"?** Spring Data LDAP can change implementations between versions; base repository classes, entity mapping, existence checks, exception handling, referrals, and connection providers can all alter actual operation counts. A method's API docs do not necessarily promise a fixed LDAP request count. When performance matters, measure using LDAP server logs/protocol traces or client instrumentation.

## 5. One SearchRequest Returning Multiple Entries: Reading Efficiently

Suppose you need profiles for 3 employees by UID:

~~~text
lan
binh
minh
~~~

Simple but request-heavy approach:

~~~java
List<PersonSummary> people = new ArrayList<>();

for (String uid : uids) {
    repository.findByUid(uid).forEach(people::add);
}
~~~

If each finder creates one search, three UIDs produce three SearchRequests. For N UIDs, request count scales with N.

If searching multiple UIDs within the same OU, you can build an OR filter:

~~~text
(&
  (objectClass=inetOrgPerson)
  (|(uid=lan)(uid=binh)(uid=minh))
)
~~~

A single SearchRequest can return all matching entries. Using Spring LDAP's `OrFilter` and `EqualsFilter`, assertion values are encoded per filter syntax:

~~~java
import java.util.List;

import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;

public List<PersonSummary> findPeopleByUids(
        LdapTemplate ldapTemplate,
        List<String> uids) {

    if (uids == null || uids.isEmpty()) {
        return List.of();
    }

    OrFilter anyUid = new OrFilter();

    for (String uid : uids) {
        if (uid == null || uid.isBlank()) {
            throw new IllegalArgumentException("UID must not be blank");
        }
        anyUid.or(new EqualsFilter("uid", uid));
    }

    AndFilter filter = new AndFilter();
    filter.and(new EqualsFilter("objectClass", "inetOrgPerson"));
    filter.and(anyUid);

    return ldapTemplate.search(
            "ou=people",
            filter.encode(),
            (AttributesMapper<PersonSummary>) attrs ->
                    new PersonSummary(
                            requiredText(attrs, "uid"),
                            requiredText(attrs, "cn"),
                            requiredText(attrs, "sn")));
}

private static String requiredText(
        javax.naming.directory.Attributes attrs,
        String name) throws javax.naming.NamingException {

    javax.naming.directory.Attribute attribute = attrs.get(name);
    if (attribute == null || attribute.size() != 1) {
        throw new IllegalStateException(
                "Missing or ambiguous LDAP attribute: " + name);
    }

    Object raw = attribute.get();
    if (!(raw instanceof String text)) {
        throw new IllegalStateException(
                "Expected text value for LDAP attribute: " + name);
    }
    return text;
}

public record PersonSummary(String uid, String cn, String sn) {
}
~~~

In this example, `EqualsFilter` and `OrFilter` construct the filter representation instead of concatenating strings from user data. Search base `ou=people` is the DN relative to the base configured on `ContextSource`.

**Request count:** for a small UID list without paging, this is typically one SearchRequest instead of N searches. The server still returns one response entry per person and one search-done message. If UID is not unique within the search base, results may contain multiple entries for one UID; the application must handle that explicitly.

### When Should You Avoid a Huge OR Filter?

A filter with thousands of OR branches can:

- Exceed server or proxy filter/request size limits.
- Degrade query planning/index efficiency.
- Increase directory CPU and memory usage.
- Produce an oversized response.
- Complicate retries or diagnostics when part of the data behaves unexpectedly.

Split lists into **bounded chunks**, time each search, and tune chunk size to the server. Splitting 1,000 UIDs into 10 chunks may produce 10 SearchRequests — still far fewer than 1,000 individual reads.

## 6. Search Scope, Projection, and Result Limits

A good query not only reduces request count, but also limits the volume of data the server must process and return.

~~~java
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

LdapQuery peopleQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "sn", "mail")
        .countLimit(500)
        .timeLimit(2000)
        .where("objectClass").is("inetOrgPerson");
~~~

Meaning:

- `base("ou=people")`: restricts the search branch.
- `searchScope(...)`: selects OBJECT, ONELEVEL, or SUBTREE per DIT structure.
- `attributes(...)`: requests only required attributes.
- `countLimit(500)`: caps returned entries per query configuration.
- `timeLimit(2000)`: caps search duration in milliseconds in the corresponding Spring LDAP API.

Verify method names and limit enforcement with your project's Spring LDAP version. The directory server may also impose stricter limits of its own. **Count limit is not pagination**: it truncates results; iterating an entire large dataset requires paging or a query-partitioning strategy.

If an application only needs 3 attributes yet fetches full entries, it wastes bandwidth and risks exposing sensitive attributes. Minimal projection reduces payload size and clarifies the DTO contract.

## 7. Paging: One Logical Query Can Become Multiple SearchRequests

With tens of thousands of entries, never load everything at once by default. The LDAP Paged Results Control lets you request one page at a time when the server supports that control.

Spring LDAP provides `PagedResultsDirContextProcessor`. Illustrative example:

~~~java
import java.util.ArrayList;
import java.util.List;

import org.springframework.ldap.control.PagedResultsDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;

public List<PersonSummary> findAllPaged(
        LdapTemplate ldapTemplate,
        LdapQuery query) {

    int pageSize = 200;
    PagedResultsDirContextProcessor processor =
            new PagedResultsDirContextProcessor(pageSize);

    List<PersonSummary> all = new ArrayList<>();

    do {
        List<PersonSummary> page = ldapTemplate.search(
                query,
                (AttributesMapper<PersonSummary>) attrs ->
                        new PersonSummary(
                                requiredText(attrs, "uid"),
                                requiredText(attrs, "cn"),
                                requiredText(attrs, "sn")),
                processor);

        all.addAll(page);
    } while (processor.hasMore());

    return all;
}
~~~

Assuming 1,000 entries and a page size of 200, this may take around 5 SearchRequests (one per page), depending on how the server issues cookies and actual results. This is a **paged traversal flow**, not a single request returning 1,000 entries.

Conditions and limitations:

- The server must support Paged Results Control (RFC 2696) and permit its use.
- The page cookie must be preserved and resent properly across continuations.
- Handle expired cookies, server restarts, context changes, or aborted queries.
- Results between pages can shift under concurrent writes; paging does not create a directory-wide consistent snapshot.
- Do not assume SQL-style offset paging; LDAP paging typically uses continuation cookies.
- Bound page size and total traversal time to avoid sustained load.

If queries go through a load balancer, verify whether servers/pools handle cookies across node switches. Some paging implementations require cookies to return to the same server/session.

## 8. N+1 LDAP Requests: Symptoms and Elimination

N+1 occurs when an application fetches a list with one SearchRequest and then triggers an additional request per entry to fetch extra details.

~~~java
List<PersonSummary> people = ldapTemplate.search(
        peopleQuery, summaryMapper);

List<PersonDetail> details = new ArrayList<>();

for (PersonSummary person : people) {
    // Each iteration may trigger another LDAP read.
    details.add(directoryService.findDetail(person.uid()));
}
~~~

If the Search returns N entries and each `findDetail` issues a lookup/search, total reads are approximately:

\[
Q = 1 + N
\]

For 500 people, that could mean 501 LDAP reads instead of one query fetching all fields.

### Approach 1: Fetch All Needed Attributes in the Initial Projection

If the required data lives on the same entry, add the attributes to the query:

~~~java
LdapQuery detailQuery = query()
        .base("ou=people")
        .searchScope(SearchScope.SUBTREE)
        .attributes("uid", "cn", "sn", "mail", "telephoneNumber")
        .where("objectClass").is("inetOrgPerson");
~~~

The mapper builds the full DTO from a single search result. No per-DN follow-up lookups are needed.

### Approach 2: Batch Conditions by Group

If data comes from entries of the same type and has a search key, use an OR filter or combined condition. Split into chunks if the filter grows too large.

### Approach 3: Verify Whether Separate Lookups Are Truly Necessary

Some attributes may only be readable by a different service account or have distinct ACLs. If security boundaries force using multiple context sources, higher request count is a consequence of security isolation; do not merge privileges solely to reduce requests.

**Not every N+1 can be eliminated with one filter.** If data spans different entries, LDAP does not offer arbitrary SQL-style joins. Applications must choose among multiple searches, controlled caching, materialized attributes, or an appropriate directory design.

## 9. `findAllById` and Multi-Key Lookups

`findAllById(ids)` is a convenient `CrudRepository` API, but do not assume it always converts an ID list into a single OR filter. Exact behavior depends on the repository implementation and version.

Two common strategies exist:

**Strategy A — read each ID individually:**

~~~java
List<DirectoryPerson> found = new ArrayList<>();

for (Name id : ids) {
    repository.findById(id).ifPresent(found::add);
}
~~~

If each `findById` issues one read, N IDs produce N reads. Pros: simple, straightforward per-item error handling, and no oversized filter.

**Strategy B — search by multiple keys:**

Use an OR filter on a searchable attribute such as `uid`, as in Section 5. With N UIDs and a suitably small chunk, one SearchRequest can cover that chunk.

| Criterion | Per-ID Reads | OR Search |
|---|---|---|
| Request count | Usually scales with N | Usually one search per chunk |
| Filter size | Small | Grows with number of IDs |
| Missing entries | Easy to identify per ID | Must diff requested IDs against returned results |
| Complex DNs | Can read directly by DN | Requires an appropriate searchable attribute |
| Duplicate UIDs | Each specific DN is unambiguous | May return multiple entries if UID is non-unique |
| ACLs / search base | Can vary per DN | Search base and permissions affect the whole query |
| Efficiency at scale | Many round trips | Often more efficient if filters and indexes fit |

If repository IDs are full DNs, never turn DNs into unsafe filter strings yourself. Use DN parse/build APIs; if batching by attribute, confirm the business key attribute and its uniqueness beforehand.

## 10. `saveAll`: Multiple Entities Do Not Mean a Single Bulk Add/Modify

`saveAll(entities)` lets callers pass an iterable of entities and receive results. However, the LDAP protocol has no standard AddRequest or ModifyRequest carrying a list of multiple DNs.

Example:

~~~java
List<DirectoryPerson> people = loadPeopleToCreate();

List<DirectoryPerson> saved = repository.saveAll(people);
~~~

Do not assume this is one LDAP request. The implementation may process each entity individually and issue the corresponding operation. When N entries need creation, the wire-level pattern usually resembles:

~~~text
AddRequest DN-1
AddRequest DN-2
AddRequest DN-3
...
AddRequest DN-N
~~~

If the repository performs existence checks, mapping, or pre/post processing, the request count can be even higher. Always measure on your exact library version.

### Explicit Multi-Entry Creation with `LdapTemplate`

~~~java
for (CreatePersonRequest request : requests) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", request.uid())
            .build();

    Attributes attrs = new BasicAttributes(true);
    Attribute objectClass = new BasicAttribute("objectClass");
    objectClass.add("top");
    objectClass.add("person");
    objectClass.add("organizationalPerson");
    objectClass.add("inetOrgPerson");

    attrs.put(objectClass);
    attrs.put("uid", request.uid());
    attrs.put("cn", request.cn());
    attrs.put("sn", request.sn());

    ldapTemplate.bind(dn, null, attrs);
}
~~~

Each `bind` performs an Add operation for one DN. This code shows the structure; validate inputs, parent OU, duplicate DNs, and ACLs before running. If the 5th request fails, the first four entries may already be created; the loop does not roll back automatically.

**One write failure does not mean the whole batch failed.** Define a partial-success policy, record per-DN successes/failures, and support safe continuation.

## 11. Updating Multiple Entries: N ModifyRequests, Yet Multiple Changes on One Entry Can Be Grouped

Suppose you update email addresses for three employees:

~~~text
uid=lan,ou=people,...
uid=binh,ou=people,...
uid=minh,ou=people,...
~~~

You can loop:

~~~java
for (MailUpdate update : updates) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", update.uid())
            .build();

    ModificationItem[] changes = {
        new ModificationItem(
                DirContext.REPLACE_ATTRIBUTE,
                new BasicAttribute("mail", update.mail()))
    };

    ldapTemplate.modifyAttributes(dn, changes);
}
~~~

For N entries, this is roughly N ModifyRequests. However, if the same entry needs multiple attribute updates, bundle all changes into **one `ModificationItem` array**:

~~~java
ModificationItem[] changes = {
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("cn", "Tran Lan")),
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("sn", "Tran")),
    new ModificationItem(
            DirContext.REPLACE_ATTRIBUTE,
            new BasicAttribute("mail", "lan@example.org"))
};

ldapTemplate.modifyAttributes(personDn, changes);
~~~

This is one ModifyRequest for one DN containing three attribute modifications. Per LDAP Modify semantics, modifications in the same request are applied atomically on that entry. This does not extend to a transaction across multiple DNs.

### Do Not Read and Re-Write Entire Entries Just to Edit One Field

Loading 500 entries, changing one field, and calling `repository.save(...)` per entry both generates extra requests and risks overwriting fields unnecessarily. For targeted updates, `LdapTemplate.modifyAttributes(...)` sends only the attributes that need changing.

## 12. Deleting Multiple Entries and Partial Completion Risks

Deleting N entries typically requires N DeleteRequests:

~~~java
for (String uid : uids) {
    Name dn = LdapNameBuilder.newInstance("ou=people")
            .add("uid", uid)
            .build();

    ldapTemplate.unbind(dn);
}
~~~

A loop can abort partway if a DN is missing, ACLs deny deletion, or an entry has children. In that case:

- Some earlier entries were already deleted.
- The current entry failed.
- Subsequent entries have not been processed.
- There is no automatic rollback of prior DeleteRequests.

For large-scale deletions, require a **dry-run**, an approved DN list, small batch sizes, auditing, and per-entry outcomes. Never call `deleteAll()` on a repository without verifying the exact scope and implementation semantics; avoid confusing "delete all in an iterable" with "delete the whole directory".

If an entry with children needs deletion, standard LDAP Delete will not recursively delete subtrees. Define a separate subtree-handling policy; never turn batch deletion into an unapproved cascade.

## 13. A Batch Loop Is Not a Transaction

Example:

~~~java
for (MailUpdate update : updates) {
    ldapTemplate.modifyAttributes(
            personDn(update.uid()),
            modificationFor(update.mail()));
}
~~~

If the 4th operation fails, the first three may already be committed. A Java loop does not create an LDAP transaction.

| Mechanism | Guarantee Scope |
|---|---|
| One ModifyRequest with multiple ModificationItems | One entry, one Modify operation |
| N ModifyRequests in a loop | N entries; may partially succeed |
| `saveAll(...)` | Convenience API; no default transaction/bulk protocol |
| Server-specific LDAP transaction extension | Only when server/client support it and the app uses that extension explicitly |
| Application-designed saga/compensation | Multi-step orchestration; requires undo logic and state tracking |

Do not assume Spring's `@Transactional` creates ACID transactions across multiple LDAP entries. A Spring transaction manager built for relational databases does not magically turn a set of LDAP operations into a transaction.

If all-or-nothing across multiple entries is required, investigate your directory and client's specific transaction extensions or design orchestration/compensation workflows. Most LDAP applications should embrace **controlled partial success** with resumability.

## 14. Batch Size Limits and Chunking

An oversized batch can produce huge filters, massive responses, memory spikes, and directory overload. Chunking keeps this under control:

~~~java
public static <T> List<List<T>> chunks(List<T> input, int size) {
    if (size <= 0) {
        throw new IllegalArgumentException("Chunk size must be positive");
    }

    List<List<T>> result = new ArrayList<>();
    for (int start = 0; start < input.size(); start += size) {
        int end = Math.min(start + size, input.size());
        result.add(input.subList(start, end));
    }
    return result;
}
~~~

Example:

~~~java
for (List<String> uidChunk : chunks(uids, 50)) {
    List<PersonSummary> page =
            findPeopleByUids(ldapTemplate, uidChunk);
    process(page);
}
~~~

With 1,000 UIDs and a chunk size of 50, there are roughly 20 SearchRequests if each chunk executes as one OR search without extra paging.

Choose chunk size based on:

- Directory or proxy filter/request size limits.
- Average number of results per filter.
- Matching/indexing complexity.
- Observed latency and throughput.
- Application memory limits.
- LDAP connection and HTTP/job timeouts.
- Per-chunk retryability.

There is no single optimal chunk size for every directory. Start small, measure, increase gradually, and enforce a configurable ceiling.

## 15. Concurrency: Parallelism Does Not Reduce Request Count

You can run 100 ModifyRequests sequentially or run some requests in parallel. If modifying 100 DNs, total ModifyRequests remains roughly 100; concurrency only redistributes timing and load.

| Execution Strategy | Request Count | Impact |
|---|---|---|
| Sequential 100 Modifies | 100 | Easy to control; total latency can be high |
| 5 parallel workers, 20 Modifies each | 100 | Can reduce wall-clock time; increases concurrent load |
| 100 concurrent workers | 100 | Risks exhausting connection pool and overloading server |
| One Modify with 100 attribute changes on same DN | 1 ModifyRequest | Valid only when all changes target the same entry |

When concurrency is needed, enforce strict bounds (for example 4–8 workers as a starting benchmark, not a blind production default), size the connection pool adequately, set timeouts and backpressure, and halt when error rates rise.

**Never run unbounded parallelism** by spawning one future/thread per entry. LDAP servers have finite connections, worker threads, request queues, and processing capacity. Concurrent requests also raise conflict risk if multiple threads update the same entry.

## 16. Idempotency and Retries for Batches

A batch may be interrupted mid-way after processing part of its items. On rerun, determine which operations are safe to retry:

| Operation | Possible Retry Symptom | Policy |
|---|---|---|
| Add entry | DN already exists (68) | Read/reconcile identity; do not blindly treat every duplicate as success |
| Replace attribute with same value | Usually repeats the same desired effect | Check for other actors and business semantics |
| Add value to multi-valued attribute | Value already exists (20) | Handle duplicate per idempotency contract |
| Remove value | Value no longer present (16) | Distinguish already-complete from abnormal state |
| Delete entry | Entry no longer exists (32) | May be treated as reaching target state per contract |
| ModifyDN | Source missing or destination exists (68/32) | Re-read source/destination and verify identity |

When a timeout occurs after sending a write request, the client may **not know whether the server executed the operation**. That is an unknown outcome; never assume the write did not happen merely by looking at the exception.

A resilient batch job should persist:

- Batch ID and start timestamp.
- Entry's stable business ID and DN at operation time.
- Per-entry status: pending/success/failed/skipped.
- Operation type and validated change payload.
- Classified error code, attempt count, and retry timestamp.
- Checkpoints to resume after process interruption.

Do not log passwords, entire sensitive entries, or unnecessary attribute values in the ledger.

## 17. Search Limits and Paging Affect Request Count

A SearchRequest can return multiple entries, yet the server may enforce:

- **Size limit:** caps returned entries.
- **Time limit:** caps processing time.
- **Administrative limit:** caps imposed by admin policy.
- **Referral:** returns redirection to another naming context/server.
- **Paged Results Control:** returns pages as the client continues with a cookie.
- **Access control:** returns only entries/attributes the bind identity may read.

Consequently, if `findAll()` returns only 500 entries out of 2,000, do not immediately assume the repository is buggy. The server may have hit a size limit, the search scope may not cover all branches, or the caller may lack read permissions for part of the data.

A single `findAll()` call does not necessarily traverse the entire directory. Check API, limit, and paging behavior for your library version. When reading large datasets, use controlled paging rather than raising limits indefinitely.

## 18. Estimating Total Requests for a Workflow

Suppose a job must:

1. Find 1,000 employees by status.
2. Update each employee's `description` attribute.
3. Add an attribute for 50 members of a special group.
4. Delete 10 expired entries.

An estimate using page size 200:

| Step | Design | Estimated LDAP Requests |
|---|---|---:|
| Read 1,000 employees | Paged Search, 200 entries/page | 5 SearchRequests |
| Update 1,000 entries | One ModifyRequest/entry | 1,000 ModifyRequests |
| Update 50 special members | One ModifyRequest/entry | 50 ModifyRequests |
| Delete 10 entries | One DeleteRequest/entry | 10 DeleteRequests |
| **Total** | Excluding retries/referrals/health checks | **1,065 requests** |

If Step 1 uses an unpaged SearchRequest and the server permits returning 1,000 entries, the search count drops to 1; however, the response is larger and risks hitting size/time limits. If each per-entry update performs an extra pre-read lookup before Modify, total requests increase by up to 1,000 reads.

The optimization goal is not always the absolute minimum request count. Balance **server load, response size, safety, ACLs, resumability, and consistency**.

## 19. At Which Layer Should You Observe Request Counts?

Counting `repository.saveAll()` once is not enough to know how many requests the server received. Combine multiple signals:

| Measurement Source | What It Observes | Limitations |
|---|---|---|
| Application metrics | Service/repository call counts, method latency | Does not always reflect underlying LDAP operations |
| Spring LDAP instrumentation/wrappers | `LdapOperations` invocations | One method can trigger multiple JNDI actions |
| JNDI/provider debug or protocol trace | Client/protocol activity | Very verbose; must be bounded and log-protected |
| LDAP server access logs | Operations received by server, DN/base, result codes per config | Requires server setup and ops access |
| Network capture in test environments | LDAPMessages and round trips | TLS encrypts payloads; deep inspection requires proper decryption setup |

Application metrics you can define yourself:

- `ldap_operations_total{operation="search|add|modify|delete"}`.
- `ldap_operation_duration`.
- `ldap_entries_returned`.
- `ldap_batch_items_total`.
- `ldap_batch_failures_total`.
- `ldap_page_count`.
- `ldap_connection_wait_duration`.

These are **suggested metric names**, not claims that Spring Data LDAP emits all of them out of the box. Never use personal UIDs, emails, or DNs as high-cardinality metric labels. Log batch IDs, operation types, durations, sanitized endpoints, and result codes.

### A Measurement Principle

Benchmark the same workload across alternatives:

- N calls to `findByUid`.
- One OR search.
- `findAll` with full projection.
- `findAll` followed by per-entry lookups.
- `saveAll` vs. `save` loop vs. `LdapTemplate.bind`.
- Sequential Modify loop vs. bounded concurrency.

Record **LDAP request count, total entries, error count, p50/p95 latency, and server load**. An approach that reduces request count yet slows down server search or returns excessive payloads may not be a better choice.

## 20. Testing Batches and Request Counts

Three layers of testing are useful:

| Test | Purpose | Real LDAP? |
|---|---|---|
| Service unit test | Verify chunking, filters, validation, retries, per-item results | No |
| LDAP integration test | Verify schema, Add/Modify/Delete/Search, ACLs | Yes, a test directory |
| Protocol/count test | Count actual operations, verify paged search and N writes | Preferably server logs/traces; multiple nodes if needed |

### Batch Functional Tests

Test these cases:

- Empty list: zero LDAP requests sent.
- Single ID: accurate result.
- N valid IDs: complete results.
- Some non-existent IDs: missing-result contract is clearly defined.
- Duplicate UIDs or filters returning multiple entries: no arbitrary selection.
- One entry rejected by ACL: remaining items handled per partial-success policy.
- Target DN already exists: Add reports duplicate; no unintended overwrite.
- Entry has children: Delete rejected per server rules.
- Search exceeds count/time limit: incomplete results clearly surfaced.
- Expired paging cookie: job stops/resumes cleanly.

### Measuring Request Count via Server Logs

On your test LDAP server, enable access logging per product guidelines. Run the same batch ID and dataset for each strategy. Compare actual Search/Add/Modify/Delete counts instead of inferring them from Java line counts.

If mocking `LdapTemplate`, mocks prove how many times the service invoked methods, **not the exact number of LDAP protocol messages**, because a single method can perform multiple internal steps. Keep these two test tiers distinct.

## 21. Common Errors

| Error / Symptom | Cause | Resolution |
|---|---|---|
| `saveAll()` slower than expected | N separate write operations, possibly extra reads/lookups | Trace protocol, bound batches, eliminate redundant steps |
| `findAllById()` generates many requests | Implementation reads one ID at a time | Use an attribute-based OR search when safe |
| `findAll()` returns partial results | Size limit, scope, ACLs, or missing paging | Check result codes/limits and paged control |
| Single search returns oversized payload | Overly broad projection | Request only required attributes |
| Search + per-entry lookup | N+1 operations | Fetch all needed attributes in initial Search |
| OR filter fails | Filter too long or invalid assertion | Chunk lists and use filter builders |
| Batch delete halts midway | Error on one DN, ACL, or non-leaf entry | Record per-entry outcomes and resume |
| Batch add partially creates entries | No multi-entry transaction | Maintain partial-success ledger and reconcile |
| Retries create duplicates | Unknown outcome after timeout | Reconcile DN before retrying |
| Parallelism overloads directory | Concurrency exceeds pool/server capacity | Bound workers, apply backpressure |
| Mock tests give wrong request count | Mocks count method calls, not protocol messages | Inspect server logs/traces |
| `@Transactional` still yields partial writes | No corresponding LDAP transaction manager | Design explicit multi-entry semantics |

## 22. Hands-On Exercise

**Scenario:** an HR system using Spring Data LDAP has 5,000 entries under `ou=people`. A job needs to look up employees from a UID list, update one attribute, and delete a batch of expired entries. The directory enforces search limits and connection pool bounds.

Perform on an isolated test directory:

1. Seed a dataset of at least 500 `inetOrgPerson` entries with `uid`, `cn`, `sn`, and `mail`.
2. Write a job calling `findByUid` in a loop for 100 UIDs; record Java call counts and actual SearchRequest counts.
3. Write an OR filter using `OrFilter` + `EqualsFilter` for the same 100 UIDs; compare request count and latency.
4. Scale up to 1,000 UIDs; determine filter limits and choose a chunk size.
5. Compare a minimal-projection search against a full-attribute search.
6. Implement paged `findAll` with page size 100 and count the SearchRequests.
7. Compare `findAllById` in your Spring Data LDAP version against OR search; document the actual implementation behavior.
8. Execute `saveAll` for 100 new entries and measure Add/Modify request counts; never assume API call count equals protocol count.
9. Update 100 entries, comparing one ModifyRequest per entry against multiple ModificationItems on the same entry.
10. Delete 50 entries, intentionally fail one item, and observe partial completion.
11. Run the batch sequentially and then with bounded concurrency; compare p50/p95, errors, and server load.
12. Interrupt the job mid-batch, restart it, and verify idempotency/checkpointing.
13. Create an N+1 test: search a list then look up each entry; fix it with full-attribute projection.
14. Write a report detailing request count, entries returned, response size, latency, and errors for each approach.

**Completion criteria:** learners can explain why one SearchRequest can return multiple entries while multiple Adds/Modifies/Deletes generally require multiple operations; know how to combine read queries, paginate, avoid N+1, measure actual request counts, and handle partial success in write batches.

## 23. Summary and References

When working with multiple entries, distinguish **one repository call**, **one LDAP request**, **multiple response entries**, and **multiple round trips**. One SearchRequest can return many entries; a standard LDAP write/delete operation generally affects only one DN. `saveAll`, `findAllById`, and `deleteAll` are repository-layer APIs, not promises that the directory receives a single bulk protocol request.

To reduce requests responsibly:

- Combine read conditions with safe OR filters when schema/search base allow.
- Fetch only needed attributes and use the narrowest search scope.
- Paginate large datasets.
- Avoid N+1 via complete attribute projection in Search.
- Bundle multiple ModificationItems for the same entry without confusing that with a multi-DN batch.
- Chunk lists, bound concurrency, and configure timeouts and retries.
- Track per-item status to handle partial success/resumption.
- Measure at the LDAP server/protocol layer when exact request counts matter.

References:

- [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/): LdapRepository, ODM, and repository queries.
- [Spring LDAP Reference](https://docs.spring.io/spring-ldap/reference/): LdapTemplate, LdapQueryBuilder, mapping, paging, and LDAP operations.
- [Spring Data Commons — CrudRepository](https://docs.spring.io/spring-data/commons/docs/current/api/org/springframework/data/repository/CrudRepository.html): contracts for findAll, findAllById, saveAll, deleteAll.
- [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511): Search, Add, Modify, Delete, ModifyDN, and request/response structures.
- [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696): paged results control and continuation cookies.
- [RFC 4515 — LDAP Search Filter](https://www.rfc-editor.org/rfc/rfc4515): filter syntax and escaping.
