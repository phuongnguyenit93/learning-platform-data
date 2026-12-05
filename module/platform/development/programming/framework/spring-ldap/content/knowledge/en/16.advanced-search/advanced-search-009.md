# Choosing a Search Strategy Based on DIT Size in Spring LDAP

An LDAP application may run smoothly when a directory has only a few hundred entries, yet the exact same query on a tree holding millions of entries can become slow, resource-heavy, or rejected by the server. Always falling back to a single formula—such as searching from the top base DN with a broad `(objectClass=*)` filter—leaves performance and reliability overly vulnerable to directory size and structure.

In Spring LDAP, choosing a search strategy should be based on **DIT size, target branch, filter selectivity, actual server indexes, returned data volume, and how results are consumed**. This lesson explains how to choose among direct DN lookup, one-level search, subtree search, bounded search, and pagination when working across diverse directory servers.

After this lesson, you will be able to:

- Assess the size and structure of a DIT (*Directory Information Tree*) before designing a search.
- Pick `OBJECT_SCOPE`, `ONELEVEL_SCOPE`, or `SUBTREE_SCOPE` to fit the problem.
- Combine base DN, selective filters, attribute projection, and indexes to reduce cost.
- Distinguish interactive queries, single-entry lookups, and large-volume scan jobs.
- Design strategies using Spring LDAP's `LdapTemplate`, `LdapQueryBuilder`, callbacks, and the Paged Results Control while respecting LDAP server limits.

## 1. What Is DIT Size and Why Does It Affect Search?

The DIT is a tree of LDAP entries, each having a unique DN within its naming context. For example:

```text
dc=example,dc=org
├── ou=people
│   ├── ou=hanoi
│   │   ├── uid=an
│   │   └── uid=binh
│   └── ou=danang
│       └── uid=chi
├── ou=groups
│   └── cn=developers
└── ou=service
    └── uid=sync-reader
```

When designing a query, observe at least **three kinds of size**:

| Factor | Question to answer | Impact |
| --- | --- | --- |
| Total DIT entry count | How many entries exist in the entire directory? | Hints at system scale, yet insufficient to judge a single search |
| Entries within search base and scope | How many entries under `ou=people` fall within the search scope? | Determines how much data the server may have to examine |
| Matching entries and attribute size | How many entries are actually returned? How large is each entry? | Determines bandwidth, client memory, and result-processing time |

Two systems both holding 1 million entries can behave very differently under search. System A places 900,000 users in a single `ou=people` branch; System B partitions entries across regional branches. Looking up a user under `ou=hanoi` on B can be far lighter than scanning all of `ou=people` on A, provided the tree structure, filter, and indexes support it.

**DIT size does not equal the cost of every query.** An exact DN lookup can be fast in a huge tree, whereas an unselective filter over an entire subtree can be expensive even in a smaller tree.

### Three Quantities to Distinguish

- **Search region size**: how many entries fall inside the base and scope. For instance, `ONELEVEL_SCOPE` typically examines a different set than `SUBTREE_SCOPE`.
- **Filter selectivity**: how many candidates the filter eliminates. `(uid=an.nguyen)` may be highly selective, while `(objectClass=person)` may match most user entries.
- **Result materialization cost**: number of returned entries multiplied by attribute volume, Java mapping work, and downstream sink cost.

A planning estimate—**not a formula for actual query runtime**—is:

```text
Expected result entries ≈ entries in scope × filter match ratio
Expected data volume    ≈ result entries × size per result
```

Actual runtime also depends on indexes, caches, ACLs, tree depth, server configuration, network, load, and filter complexity.

## 2. Choosing a Strategy by Purpose and Scale

There is no universal threshold such as "over 10,000 entries requires paging" applicable to every directory server. Limits depend on the server and configuration. The table below serves as a **decision framework**, while size columns are illustrative examples rather than fixed rules:

| Scenario | Preferred strategy | Rationale |
| --- | --- | --- |
| Exact DN of one entry is known, even in a huge DIT | `lookup`/`getAttributes` by DN | Accesses that exact entry without scanning a subtree |
| Listing direct children of a small OU | `ONELEVEL_SCOPE` and minimal attributes | Avoids traversing deeper child levels |
| Finding a user by `uid` within a known region | Narrowest valid base + equality filter; verify index | Minimizes scope and result count |
| Interactive search UI that could match thousands of entries | Selective filter, bounded results, paging if needed | Avoids loading every entry into one UI page |
| Scanning a medium or large branch for export | Paged search + per-page or per-entry processing | Bounds heap usage and per-search limits |
| Full-DIT report across multiple naming contexts or referrals | Split by naming context/OU, paginate, reconcile | "Whole DIT" is not necessarily a single search |
| Frequent sync on a very large directory | Prefer incremental change tracking if supported by server; plan full scans carefully | Reduces repeated full-tree scans and server load |

### Quantitative Examples for Intuition

- A branch with **a few hundred entries**: a search with a specific filter returning a small list is usually enough if the server allows it.
- A branch with **tens of thousands of entries**: pay attention to search base, indexes, count/time limits, and how results are consumed; UIs must not pull everything at once.
- A branch with **hundreds of thousands to millions of entries**: bulk scans require pagination, bounded memory, execution time budgets, cancellation, and recovery mechanisms.

These examples never replace measuring response latency on your actual server. An indexed exact-match query can perform well on a massive tree; an unindexed substring filter can crawl on a small tree.

## 3. Choose Base DN and Search Scope Before Tuning Filters

An LDAP search request has three core components: **base DN**, **scope**, and **filter**. Start by narrowing the tree to examine before refining filter predicates.

For example, finding Hanoi users in a DIT partitioned under `ou=hanoi,ou=people,dc=example,dc=org`. If the application knows users reside only under the Hanoi branch, select that base instead of `dc=example,dc=org`.

| Scope | Behavior | Suitable use case |
| --- | --- | --- |
| `OBJECT_SCOPE` | Examines only the base entry | Reading or checking an entry whose DN is known |
| `ONELEVEL_SCOPE` | Only direct children of the base | Listing accounts directly inside one OU |
| `SUBTREE_SCOPE` | Base and all descendants | Searching across nested child OUs; branch-level reporting |

Visualize it:

```text
base = ou=people,dc=example,dc=org

OBJECT_SCOPE:        ou=people
ONELEVEL_SCOPE:      ou=hanoi, ou=danang
SUBTREE_SCOPE:       ou=people, child OUs, and every uid beneath them
```

If user entries sit under `ou=hanoi` and `ou=danang`, searching for users with `ONELEVEL_SCOPE` from `ou=people` will **not** find `uid` entries nested one level deeper. A narrow scope helps **only when it matches the data layout**.

### Do Not Pick Scope Based on Size Alone

A large directory may still need `SUBTREE_SCOPE` to cover users across multiple OUs. The solution then is **partitioning the search** or using appropriate filters/indexes and pagination—not switching to `ONELEVEL_SCOPE` and silently missing entries.

If an entry's exact name is already known, a direct DN lookup is clearer than a subtree search. When only an attribute like `uid` is known and its OU location varies, searching remains necessary.

## 4. Lookup by DN: The Right Choice for Exact Identity

Suppose `ContextSource` configures base DN `dc=example,dc=org`. You want the entry with full DN:

```text
uid=an,ou=hanoi,ou=people,dc=example,dc=org
```

Spring LDAP can use a **relative** DN and `lookupContext`:

```java
import javax.naming.Name;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.support.LdapNameBuilder;

public final class PersonLookupService {
    private final LdapTemplate ldapTemplate;

    public PersonLookupService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public String findCommonName(String uid) {
        Name relativeDn = LdapNameBuilder.newInstance("ou=hanoi,ou=people")
                .add("uid", uid)
                .build();

        DirContextOperations entry = ldapTemplate.lookupContext(relativeDn);
        return entry.getStringAttribute("cn");
    }
}
```

Here `LdapNameBuilder` encodes the RDN value syntactically correctly, even when `uid` contains characters requiring escaping. Never concatenate user input directly into a DN string.

**Trade-offs:** `lookupContext` is convenient when you want the adapter and entry attributes. If you need only a couple of attributes, consider `lookup` overloads that restrict returned attributes in your Spring LDAP version. A DN lookup still requires ACLs and throws an error when the entry is absent; it is not user authentication.

## 5. Choosing Selective, Index-Friendly Filters

For search queries, the filter determines how many entries can match. Different filters optimize differently depending on the LDAP server, schema, and index configuration.

| Filter | Typical selectivity expectation | Notes |
| --- | --- | --- |
| `(uid=an.nguyen)` | Usually high if UIDs are mostly unique within the branch | An equality index can accelerate this if configured on the server |
| `(&(objectClass=inetOrgPerson)(uid=an.nguyen))` | High thanks to `uid`, while constraining entry type | Verify target entries and actual indexes |
| `(objectClass=inetOrgPerson)` | May match a huge number of entries | Appropriate when genuinely scanning many accounts |
| `(mail=*@example.org)` | Can be unselective; requires substring matching | Performance depends on substring indexes and schema |
| `(cn=*nguyen*)` | Potentially expensive, especially without suitable indexes | Avoid as a default query across the whole DIT |
| `(uid=*)` | Checks attribute presence only | Does not guarantee few results |
| OR filter for two UIDs | Combines multiple OR predicates | Many OR branches can be costly; measure carefully |

**Never assume a filter is fast from syntax alone.** An equality filter on an unindexed attribute can be expensive; a substring filter on a properly indexed attribute can sometimes perform well. Creating or tuning indexes is an LDAP server administration task, not an automatic side effect of `LdapTemplate`.

An example OR syntax in an LDAP filter is `(|(uid=an)(uid=binh))`: the `|` operator combines sub-predicates.

### Safe Filters With Spring LDAP

Use `LdapQueryBuilder` to separate input data from filter structure:

```java
import java.util.List;
import javax.naming.directory.Attribute;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;

public final class UidSearchService {
    private final LdapTemplate ldapTemplate;

    public UidSearchService(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<String> findCommonNames(String uid) {
        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("cn")
                .where("uid").is(uid);

        return ldapTemplate.search(
                query,
                (AttributesMapper<String>) attrs -> {
                    Attribute cn = attrs.get("cn");
                    return cn == null ? null : (String) cn.get();
                });
    }
}
```

In this example, `uid` is a **filter value**, encoded by the builder according to LDAP filter syntax; do not use `Rdn.escapeValue(...)`, which is meant for **DNs/RDNs**. This search returns a list, appropriate when the application knows the result count is small. If `uid` is not constrained to be unique across the branch, multiple entries may match.

**Further optimization:** if the exact OU is known, narrow the base to that branch. For frequently executed filters, work with LDAP administrators to verify indexes and actual search execution rather than guessing from Java code.

## 6. Limiting Returning Attributes to Shrink Each Result

Separate two kinds of cost:

- **Locating entries** based on scope, filter, and indexes.
- **Transferring entry attributes** over the network and instantiating Java objects on the client.

Even with a well-indexed filter, a query returning 100,000 entries with dozens of attributes each still consumes heavy bandwidth and heap. If you need only `uid` and `cn`, request only those two attributes.

Direct example using JNDI `SearchControls`:

```java
import javax.naming.directory.SearchControls;

SearchControls controls = new SearchControls();
controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
controls.setReturningAttributes(new String[] { "uid", "cn" });
controls.setReturningObjFlag(false);
controls.setCountLimit(100);    // Limit entries the client wants to receive.
controls.setTimeLimit(5000);   // Client-side time limit (ms).
```

Notes:

1. `setReturningAttributes` affects only **which attributes are returned**, not filter selectivity.
2. `setCountLimit(100)` fits a business-bounded query. For a job scanning an entire branch, never set an arbitrary count limit and treat the first 100 entries as the whole set.
3. `setTimeLimit(...)` helps guard against runaway searches, yet does not replace connect/read timeouts and server policies.
4. Omitted attributes may be absent from the entry, unrequested, or hidden by ACLs; do not draw wrong conclusions solely from returned attributes.
5. LDAP operational attributes are not necessarily returned by default; request them explicitly if permitted and truly needed.

### Bandwidth and Entry Size

A directory storing profile photos, certificates, or binary attributes can generate huge payloads if the application asks for too many attributes. For list screens, load only the fields needed for the list; fetch detailed attributes when the user actually opens an item.

## 7. Interactive Search: Result Limits Are a Business Requirement

For user autocomplete or picker screens, the system usually needs only a small result set. For example, the user types `an` and the application returns 20 suggestions. The fact that the server might match 20,000 entries **does not mean the UI should load all 20,000 entries**.

An appropriate flow:

1. Pick a base DN scoped to the object group the UI is authorized to search.
2. Filter on a properly indexed field, enforcing input length limits and safe escaping.
3. Request only attributes needed for display and identifying the selection.
4. Apply count and time limits; if not narrow enough, ask the user to refine criteria or implement pagination.
5. Indicate "more results exist" instead of misleadingly showing "only 20 users found."

Capping at 20, 50, or 100 entries is a **UI design decision**, not a universal default page size for every scenario.

### Should You Use `cn=*an*` Substring Queries?

Substring searches can be useful, yet on a large branch they can match a vast candidate set. Consider prefix matching, input normalization, or a dedicated search index if the product requires full-text or fuzzy search. LDAP is **not** a general-purpose full-text search engine; matching rules vary across schemas and servers.

Avoid automatically turning every UI query into `(cn=*{input}*)`, especially when a user enters a single character against the entire DIT. Measure selectivity and enforce thresholds.

## 8. Batch Search: Streaming and Pagination Are Two Layers of Solution

When exporting all of `ou=people`, a single `List<User>` may exceed the heap. Yet switching to a callback to process entry-by-entry still **does not overcome an LDAP server's size limit**.

| Problem | Solution | What still must be checked |
| --- | --- | --- |
| App retains all results in RAM | Callback per entry or bounded per-page `List` | Bounded sink/queue; never re-accumulate unboundedly |
| Server caps entries per search | Paged Results Control if supported, or valid query partitioning | Server policy, cookie, time limit |
| Overly broad or unindexed search | Partition by OU/naming context and improve filters | Completeness and deduplication across branches |
| Operation takes minutes or hours | Batched job, checkpoints, bounded retries | Data mutations occurring mid-scan |
| Frequent repeated syncs | Investigate server change-tracking/changelog mechanisms | APIs vary widely across server products |

### Callbacks Instead of Collecting Everything Into a `List`

A Spring LDAP example processing each result as it arrives while maintaining only a counter:

```java
import java.util.concurrent.atomic.AtomicLong;
import javax.naming.directory.SearchControls;
import javax.naming.directory.SearchResult;

import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.core.NameClassPairCallbackHandler;

public long countMatchingEntries(LdapTemplate ldapTemplate) {
    SearchControls controls = new SearchControls();
    controls.setSearchScope(SearchControls.SUBTREE_SCOPE);
    controls.setReturningAttributes(new String[] { "uid" });

    AtomicLong count = new AtomicLong();

    ldapTemplate.search(
            "ou=people",
            "(&(objectClass=inetOrgPerson)(uid=*))",
            controls,
            (NameClassPairCallbackHandler) pair -> {
                SearchResult result = (SearchResult) pair;
                if (result.getAttributes().get("uid") != null) {
                    count.incrementAndGet();
                }
            });

    return count.get();
}
```

This snippet assumes `ldapTemplate` is configured; `countMatchingEntries` belongs inside an appropriate Java service class. The return value is **the count of entries seen by the callback**, **not** an absolute count of the entire directory. If the server capped the search or the application aborted, the count is incomplete; if filters or ACLs hid entries, you cannot infer DIT size from that count either.

Even with a callback, the provider may buffer some data and hold network resources. Avoid slow work inside the callback or pushing into an unbounded queue.

### Paged Results Control

When the server supports **Simple Paged Results (RFC 2696)**, the client requests one page at a time using the server-returned cookie to continue. Flow example:

```text
Search with page size 250, initial empty cookie
   ↓
Server returns page 1 and next cookie
   ↓
Client processes entries or writes small batches
   ↓
Send page 2 search with cookie
   ↓
... until response cookie is empty
```

Spring LDAP provides `PagedResultsDirContextProcessor` in `org.springframework.ldap.control` to support this control on compatible versions. When selecting APIs, verify `LdapTemplate.search(...)` overloads, `DirContextProcessor` support, and context/cookie lifecycles in your library version.

Strategically, a **bounded per-page `List`** remains a valid pattern: process one page of 250 entries and release it before requesting the next page. There is no need to force every codebase into reactive streams when page size already bounds memory.

**Important:** Paging does not create a consistent snapshot by default. If entries are added, deleted, or moved between OUs across pages, results may have omissions or duplicates depending on the server. Receiving an empty cookie only terminates the current paging sequence; it does not prove no concurrent changes occurred.

## 9. Partitioning Searches by DIT Branch

For a large, cleanly partitioned DIT, work can be split by OU:

```text
dc=example,dc=org
└── ou=people
    ├── ou=hanoi      → job A
    ├── ou=danang     → job B
    └── ou=saigon     → job C
```

Each job uses its own branch's base DN, for example:

```text
Job A: base=ou=hanoi,ou=people,dc=example,dc=org
Job B: base=ou=danang,ou=people,dc=example,dc=org
Job C: base=ou=saigon,ou=people,dc=example,dc=org
```

Branch partitioning offers several benefits: bounded scope, easier count tracking, branch-scoped permissions, and flexible scheduling per job. However, it yields complete coverage only when the tree layout and scope are verified.

### Avoiding Omissions and Duplicates

- If `ou=people` has users sitting **directly under the root**, searching only child OUs will **miss** those entries.
- If two jobs use **overlapping** `SUBTREE_SCOPE` bases, the same entry can be processed multiple times.
- If an entry is **moved** from one OU to another between two jobs, it may appear twice or not at all.
- If the directory has **referrals** or multiple naming contexts, one root search does not automatically traverse all servers.
- If ACLs hide part of the DIT, not seeing an entry does not mean it does not exist.

Define a **non-overlapping** partitioning scheme, handle root-level entries explicitly, record checkpoints, and reconcile using stable IDs. DNs can change on rename/move; if a stable identifier is required, evaluate server-provided attributes such as `entryUUID` or `objectGUID` when supported and readable.

### Should Multiple Jobs Run in Parallel?

Parallelism can boost throughput in some cases, yet it can also overload the LDAP server or exceed connection/quota limits. Load-test with a small worker count, measuring job duration and login-service latency before increasing concurrency. Never assume throughput scales linearly with thread count.

## 10. Measure Before Choosing Thresholds and Optimizing

DIT size is necessary context, yet insufficient on its own; rely on real measurements. Measure these metrics in a production-like environment:

| Metric group | Examples to measure | Significance |
| --- | --- | --- |
| Latency | Median, p95, p99 of representative queries | User experience and tail latency |
| Results | Returned entry count, bytes/entry, requested attributes | Bandwidth and mapping cost |
| Limits | Size/time limits, paging, quotas, referrals | Knowing when results cannot be deemed complete |
| Client resources | Peak heap, GC pauses, active contexts/connections | Whether the app sustains large scans |
| Server resources | CPU, search candidates/entries examined if available, index hits, cache | Whether filters and indexes are effective |
| Data quality | Expected vs. matched entries, duplicates, gaps, mid-page changes | Reliability for syncs and reports |

**Never run an `(objectClass=*)` search across the whole production DIT just to count entries** without proper authorization and planning. It can hit limits, burn resources, or miss branches/replicas. Prefer directory server administrative/monitoring metrics, authorized statistics, or clearly scoped sample queries.

### Decision Flow

```mermaid
flowchart TD
    A[Search needed] --> B{Exact DN known?}
    B -- Yes --> C[Lookup or read attributes by DN]
    B -- No --> D[Pick narrowest business-valid base DN]
    D --> E[Choose OBJECT/ONELEVEL/SUBTREE and filter]
    E --> F{Expected results small and bounded?}
    F -- Yes --> G[Search with count/time limit and minimal attributes]
    F -- No --> H[Check indexes, server limits, paging]
    H --> I[Partition by OU/naming context where appropriate]
    I --> J[Paged search and callback/batch write]
    G --> K[Measure latency, results, and errors]
    J --> K
    C --> K
    K --> L{Missing data, slow, or hitting limits?}
    L -- Yes --> D
    L -- No --> M[Adopt strategy and monitor]
```

At step `F`, "small" means appropriate for the client's actual needs and server policies—**not** a single fixed entry number for every system.

## 11. Common Design Mistakes

| Symptom | Possible cause | Adjustment |
| --- | --- | --- |
| Search is very slow even for one account | Broad subtree and unselective filter | Lookup by DN if known, or narrow base and check indexes |
| Users under child OUs are missing | `ONELEVEL_SCOPE` used on parent OU | Use `SUBTREE_SCOPE` or query the specific child OU |
| UI receives far too many users | Missing result/attribute limits | Cap per UI need; require refinement or paging |
| Sync job runs out of heap | Collecting every result into one `List` | Use callbacks or bounded per-page lists |
| Callback processes only 1,000 of 30,000 entries | Server enforces size limit | Paginate as supported by server; check errors and completeness |
| Search returns entries missing `mail` | Attribute not requested, lacks permission, or no value | Check attribute list and ACLs; do not blame the server by default |
| Count is lower than dashboard figure | Different scope, ACLs, referrals, data drift, or server limits | Align naming context, timing, filter, and permissions |
| Duplicates across OU jobs | Overlapping scopes or entries moved mid-scan | Design non-overlapping partitions, stable IDs, and idempotent writes |
| Name filter works in staging yet crawls in production | Different entry volume, indexes, cache, or limits | Benchmark in an environment with comparable structure and load |
| Paging finishes yet target lacks records | Concurrent updates, sink failures, ACLs, or incomplete scope | Reconcile, checkpoint, and design proper re-sync strategy |

## 12. Practice: Choosing Strategies for Three DITs

Suppose you have access to three test directories:

**Scenario A: 500 entries, single flat OU.** A user enters a UID and the application displays `cn`. If you know the exact DN, prefer a lookup. If the DN is unknown, search within that OU using an equality filter `(uid=...)` and return only needed attributes. There is no need to scan all attributes of all 500 entries to find one person.

**Scenario B: 70,000 entries partitioned across `ou=hanoi`, `ou=danang`, and `ou=saigon`.** An administrator wants to list Hanoi employees. Choose base `ou=hanoi,ou=people,...`, a scope matching the actual structure, and an appropriate user-type filter. Cap results for UI screens; if exporting the entire branch, verify paging, use callbacks/batch writes, and verify completeness.

**Scenario C: 1,200,000 entries across multiple naming contexts and replicas.** A nightly job must sync HR changes. First check whether the directory server offers an incremental sync mechanism; if a full scan is unavoidable, plan branch partitioning, server-supported pagination, checkpoints, idempotency, load throttling, ACLs, and referrals. Evaluate how renames/moves affect your sync key.

### Self-Check Questions

**Question 1.** A DIT has one million entries. Is pagination mandatory when you already know an account's exact DN?

**Answer:** No. A DN lookup targets a single entry. Pagination is for multi-result queries.

**Question 2.** Does searching from `ou=people` with `ONELEVEL_SCOPE` find users under `ou=hanoi,ou=people`?

**Answer:** No, if they are direct children of `ou=hanoi`. `ONELEVEL_SCOPE` from `ou=people` inspects only immediate children of `ou=people`.

**Question 3.** Does `setReturningAttributes(new String[]{"uid"})` make the filter `(uid=an)` use an index faster?

**Answer:** Not directly. It shrinks returned payload; index usage depends on the filter and server configuration.

**Question 4.** Why does a callback not solve an LDAP server's size limit on its own?

**Answer:** A callback changes how the client consumes received results. The server still enforces search limits; retrieving multiple batches requires paging or valid search partitioning.

**Question 5.** If a job partitioned by child OUs finishes scanning every child branch, can you conclude it covered all of `ou=people`?

**Answer:** Only if the partitioning model misses no entries directly under the root, no other branches/referrals were skipped, and full read permissions exist—and you must still account for entries moved mid-scan.

**Question 6.** Is an equality filter on `uid` always faster than a substring filter on `cn`?

**Answer:** Never guaranteed absolutely. Equality is typically easier to optimize, yet real performance depends on indexes, schema, data distribution, and directory server configuration.

## Key Takeaways

**Choose a search strategy based on actual needs and DIT shape, not total entry count alone.** When the DN is known, prefer direct lookup. When searching, pick the narrowest base and scope that still cover the target data, write selective filters, and request minimal attributes. For interactive queries, enforce meaningful UI limits; for large scans, combine pagination, streaming/batching, valid branch partitioning, checkpoints, and reconciliation. Always account for size/time limits, ACLs, referrals, indexes, and concurrent updates before declaring results complete.
