# Full Synchronization and Chunking Data into Processing Groups

## Learning Objectives

After this lesson, you will be able to:

1. Explain **full synchronization** between an LDAP directory and a target system, distinguishing it from incremental synchronization.
2. Accurately define the "full" scope: **search base**, **scope**, `objectClass`, LDAP filter, attributes to read, and bind account permissions.
3. Distinguish **LDAP server-side paging** from application-level **processing/write batching**.
4. Design a flow that reads page by page, normalizes entities, and performs **retry-safe batch upserts** without buffering every entry in memory.
5. Use `LdapTemplate`, `SingleContextSource`, and Spring LDAP's paged results control when supported by the server.
6. Handle checkpoints, retries, data mutating across pages, deletion of absent data, and reconciliation of a sync run.
7. Plan security, observability, and testing against a real directory to avoid losing or mis-syncing data.

This lesson belongs to the **Data Synchronization** chapter of the `SPRING_DATA_LDAP` module. In this module, Java applications access an LDAP directory service using repositories and map hierarchical entries to Java objects; data synchronization also depends on DNs, `objectClass`, schemas, querying with `LdapTemplate`, CRUD, safe LDAP filters, secure connections, and directory testing.

## 1. What Is Full Sync and How Is the "Full" Scope Defined?

**Full sync** means re-reading all entries belonging to **a defined source dataset**, then reconciling and updating the corresponding state in the target system. For example, an HR management application wants to build a read-only replica of accounts under `ou=people` for internal search.

An LDAP entry might look like:

```ldif
dn: uid=an.nguyen,ou=people,dc=example,dc=org
objectClass: top
objectClass: person
objectClass: organizationalPerson
objectClass: inetOrgPerson
uid: an.nguyen
cn: An Nguyen
sn: Nguyen
mail: an.nguyen@example.org
```

"Sync all LDAP users" **does not mean** reading every entry under the directory root regardless of data type, permissions, or business rules. Before running, you must answer:

| Scope Property | Illustrative Value | Purpose |
| --- | --- | --- |
| `ContextSource` base DN | `dc=example,dc=org` | Root that Spring LDAP relative DNs are anchored to |
| Search base | `ou=people` | User branch to synchronize |
| Search scope | `SUBTREE_SCOPE` | Read entries in nested OUs as well |
| Filter | `(&(objectClass=inetOrgPerson)(uid=*))` | Select only matching entries |
| Returned attributes | `uid`, `cn`, `sn` | Request only necessary data |
| Bind account | Read-only service account | Determines which entries/attributes are actually visible |
| Target | Table `directory_person` | Destination storing the replicated data |

The complete definition of the source set is **entries matching base + scope + filter that are visible to the bind account** at the times the server processes the queries. If permissions change or an LDAP branch falls outside the base, the client may fail to read data even though the entries exist.

> **Principle:** Never treat "0 results returned" as proof that the directory deleted all users. A wrong search base, revoked read access, paging errors, or a modified filter can also produce abnormal counts.

### 1.1. Full Sync vs. Incremental Sync

| Characteristic | Full Sync | Incremental Sync |
| --- | --- | --- |
| Data read | Entire defined source set | Changes since a supported timestamp/cookie/event |
| Pros | Can rebuild the replica, supports relative completeness checks | Lower load when most data is unchanged |
| Challenges | High read cost, multiple pages, careful deletion handling | Requires change-tracking mechanism and reliable checkpoint rules |
| Best suited for | Initial data bootstrap, periodic reconciliation, drift recovery | Frequent updates when the server provides a suitable mechanism |

Incremental sync is not a built-in universal API on `LdapRepository`; some directories support changelogs, persistent search, syncrepl/DirSync, or vendor-specific mechanisms. This lesson focuses on **full sync and group/batch processing** without assuming every server has an incremental change feed.

## 2. Three Units to Distinguish: Entry, LDAP Page, and Write Batch

A system with 100,000 entries should not load them all into a `List<PersonEntry>` just to update a target table. Separate three layers:

- **Entry:** a single source record with a DN and LDAP attributes.
- **LDAP page:** a chunk of results returned via the **LDAP Simple Paged Results control**; size is requested by the client and governed by server capability and policy.
- **Application batch (processing/write batch):** a set of records normalized and written to the target system in one transaction or batch call.

```mermaid
flowchart LR
    A["LDAP directory"] --> B["Paged LDAP search"]
    B --> C["Page 1"]
    B --> D["Page 2"]
    B --> E["Page N"]
    C --> F["Normalize, validate"]
    D --> F
    E --> F
    F --> G["Bounded-size batch upsert"]
    G --> H["Staging / target table"]
    H --> I["Reconcile, publish sync version"]
```

The two sizes do not have to be equal. For example:

```text
LDAP page size:       200 entries / LDAP call
Application batch:    100 records / DB write transaction
Maximum in-flight:      2 batches / worker
```

If you pick 200 entries per page and 100 records per write batch, one page can be split into **two target transactions**. Conversely, do not accumulate 20 pages into one giant list before writing just to optimize SQL statement counts.

### 2.1. Why "Fetch Everything Then Split the List" Does Not Solve the Problem

```java
// Unsuitable when the directory is very large.
List<PersonEntry> all = repository.findAll();
List<List<PersonEntry>> chunks = partition(all, 500);
```

This is **pseudocode**: `partition` is not a standard Java method, and the exact `findAll()` repository signature may not return `List`. The problem is not the method name, but **loading the entire dataset into the JVM before chunking**. That approach does nothing to reduce peak memory, initial search latency, or the risk of hitting the LDAP server size limit.

The solution must start at the **source retrieval mechanism**: LDAP returns one page at a time, and the application processes the current page before requesting the next.

## 3. Why Does LDAP Need Server-Side Paging?

LDAP directories typically enforce limits such as:

- Maximum entries the server returns in a single search.
- Maximum search time.
- Server memory and resources allocated per request.
- Attribute read permissions and search scope limits.
- Query limits imposed by the client, JNDI provider, or LDAP environment.

If a search matches 50,000 entries while the server returns at most 1,000 results per request, a normal `LdapTemplate.search(...)` call can hit the limit or return incomplete results. Slicing the list **after the search** does not bypass this limit.

The **LDAP Simple Paged Results control**, specified in **RFC 2696**, lets the client suggest a page size and retrieve subsequent pages using a server-provided **cookie**. This control has OID `1.2.840.113556.1.4.319`.

### 3.1. Cookie Lifecycle of a Paged Search

```mermaid
sequenceDiagram
    participant App as Java sync worker
    participant LDAP as LDAP server
    App->>LDAP: Search + pageSize=200 + empty cookie
    LDAP-->>App: Page 1 + cookie C1
    App->>App: Process/write page 1
    App->>LDAP: Same search + cookie C1
    LDAP-->>App: Page 2 + cookie C2
    App->>App: Process/write page 2
    App->>LDAP: Same search + cookie C2
    LDAP-->>App: Last page + empty cookie
    App->>App: Mark scan complete
```

Rules:

1. The first page requests with an empty cookie.
2. Subsequent pages send back the **latest cookie** from the previous response while keeping the relevant search parameters identical; never modify the cookie contents.
3. An empty cookie in the final response indicates no more pages remain.
4. The cookie is an **opaque token**, not a numeric page offset or entry identifier.
5. The `estimated result size` from the server (if present) is only an **estimate** and must not be treated as an exact entry count.
6. The server might not support the control; the client must detect and handle that instead of assuming every page returns valid data.

**A cookie is not a durable recovery checkpoint**: RFC 2696 does not guarantee it remains valid after closing the connection, restarting a job, or switching servers. Modern Spring LDAP requires subsequent calls in a paging sequence to use **the same underlying connection**. Therefore, never persist the cookie to a DB and assume you can resume from page 17 tomorrow.

### 3.2. Paging Does Not Mean a Consistent Snapshot

RFC 2696 warns: if the result set mutates while the client iterates across multiple pages, an entry may appear multiple times or be missed. For example:

```text
T0: Start scanning 10,000 users
T1: Read pages 1..5
T2: Admin moves an OU or adds/deletes entries
T3: Read pages 6..n
```

**A paging pass does not automatically provide snapshot isolation or a directory-wide transaction.** Therefore:

- Upserts must be **idempotent** so duplicate entries do not create multiple records.
- Never conclude an entry "was deleted" merely because it did not appear in an uncontrolled scan pass.
- When strong consistency is required, study directory-specific snapshot/changelog/reconciliation mechanisms or temporarily stabilize the source via governance procedures.
- For continuously changing sources, combining full scans with incremental sync or running a follow-up reconciliation pass is a common strategy.

## 4. Relevant Spring Data LDAP and Spring LDAP Components

| Component | Role in This Lesson |
| --- | --- |
| `LdapRepository<T>` | Convenient business entity queries, mapping entries to Java objects |
| `LdapTemplate` / `LdapOperations` | Flexible search methods, including overloads accepting `SearchControls` and `DirContextProcessor` |
| `ContextSource` / `LdapContextSource` | Provides context, URL, base DN, bind credentials, and TLS |
| `DirContextProcessor` | Applies request/response controls to search operations |
| `PagedResultsControlExchangeDirContextProcessor` | Manages the Simple Paged Results control in modern Spring LDAP |
| `SingleContextSource` | Keeps the same connection across paging calls; releases when the callback finishes |
| `AttributesMapper<T>` / ODM | Converts returned attributes into Java objects for the target system |

**Do not equate repository pagination with LDAP paging controls.** Familiar pagination APIs from JPA do not share identical semantics on LDAP, and support varies across Spring Data LDAP versions. For large full syncs, `LdapTemplate` and dedicated LDAP controls give you clearer boundary control.

### 4.1. Note on API Versions

Per current Spring LDAP documentation, the recommended processor name is `PagedResultsControlExchangeDirContextProcessor`. The older `PagedResultsDirContextProcessor` class is deprecated in newer APIs. When adapting examples, check your project's dependency version and corresponding Java API; do not rely on class names remembered from outdated Spring LDAP guides.

## 5. Full Sync Example: Reading LDAP Page by Page and Processing in Batches

The following example assumes:

- `ContextSource` is configured with base DN `dc=example,dc=org`, LDAPS/StartTLS transport, and a read-capable bind account.
- The server supports LDAP Simple Paged Results.
- Target entries are `inetOrgPerson` under `ou=people`.
- The target system implements `SnapshotSink` to open a run, perform **retry-safe upserts**, and persist run state.
- Java 17+ is used for `record`.

### 5.1. Data Contract and Write Sink

```java
// Public declarations reside in separate .java files in the project.
public record PersonRow(String uid, String commonName, String surname) {}
```

```java
import java.util.List;

public interface SnapshotSink {

    // ID of a new scan run, not an LDAP cookie.
    String startRun();

    // Must be idempotent; re-invoking with the same run + data is allowed.
    void upsertAndMarkSeen(String runId, List<PersonRow> batch);

    // Marks scan completion only; DOES NOT automatically delete data.
    void finishScan(String runId);

    // Incomplete run; forbidden to infer deleted items from this run.
    void markIncomplete(String runId);
}
```

`SnapshotSink` is an **illustrative application-defined interface**, not a built-in Spring LDAP API. When backed by a database, `upsertAndMarkSeen` needs an appropriate transaction: **writing the new version and marking "seen in this run" must commit atomically**, avoiding states where data exists without the seen marker or vice versa.

If the target is not a database but a search index or external API, you need retries, idempotency keys, and reconciliation suited to that system.

### 5.2. Sync Class Using Paged LDAP Search

```java
import java.util.List;
import java.util.Objects;
import javax.naming.directory.SearchControls;

import org.springframework.ldap.control.PagedResultsControlExchangeDirContextProcessor;
import org.springframework.ldap.core.AttributesMapper;
import org.springframework.ldap.core.ContextSource;
import org.springframework.ldap.core.support.SingleContextSource;

public final class FullDirectorySync {

    private static final int PAGE_SIZE = 200;

    private final ContextSource contextSource;
    private final SnapshotSink sink;

    public FullDirectorySync(
            ContextSource contextSource, SnapshotSink sink) {
        this.contextSource = contextSource;
        this.sink = sink;
    }

    public void synchronize() {
        String runId = sink.startRun();
        boolean completed = false;

        try {
            SingleContextSource.doWithSingleContext(
                contextSource,
                operations -> {
                    SearchControls controls = new SearchControls();
                    controls.setSearchScope(
                        SearchControls.SUBTREE_SCOPE
                    );
                    controls.setReturningAttributes(
                        new String[] {"uid", "cn", "sn"}
                    );

                    PagedResultsControlExchangeDirContextProcessor paging =
                        new PagedResultsControlExchangeDirContextProcessor(
                            PAGE_SIZE
                        );

                    do {
                        List<PersonRow> page = operations.search(
                            "ou=people",
                            "(&(objectClass=inetOrgPerson)(uid=*))",
                            controls,
                            (AttributesMapper<PersonRow>) attributes ->
                                new PersonRow(
                                    (String) Objects.requireNonNull(
                                        attributes.get("uid")
                                    ).get(),
                                    (String) Objects.requireNonNull(
                                        attributes.get("cn")
                                    ).get(),
                                    (String) Objects.requireNonNull(
                                        attributes.get("sn")
                                    ).get()
                                ),
                            paging
                        );

                        // Sink executes upsert in its own transaction;
                        // do not accumulate every page into a single List.
                        sink.upsertAndMarkSeen(runId, page);
                    } while (paging.hasMore());

                    return null;
                },
                true,   // Use getReadOnlyContext to access LDAP
                false,  // Do not silently ignore PartialResultException
                false   // Do not silently ignore NameNotFoundException
            );

            sink.finishScan(runId);
            completed = true;
        } finally {
            if (!completed) {
                sink.markIncomplete(runId);
            }
        }
    }
}
```

**Line-by-line explanation:**

1. `SearchControls.SUBTREE_SCOPE` searches inside nested OUs as well, unlike searching only direct children of `ou=people`.
2. `setReturningAttributes(...)` fetches only the three attributes used in the example. For durable ID tracking, add the directory-appropriate attribute (such as `entryUUID` if supported by the server) or use a mapper that extracts the DN.
3. `Objects.requireNonNull(...)` turns missing attributes into an **explicit error**. In a real system, classify invalid entries and decide whether to fail the run or quarantine per policy instead of silently treating missing data as valid.
4. `PagedResultsControlExchangeDirContextProcessor` sends and receives paged results controls; `hasMore()` indicates whether another page remains.
5. `SingleContextSource.doWithSingleContext(...)` ensures paging calls share **the same connection**. The example overload requests a read-only context; verify that both the LDAP server and your Spring LDAP version support this usage.
6. Each `page` is processed before fetching the next page. Memory used for the result list stays bounded to roughly one page rather than growing with the entire directory. If the write batch is smaller than the page size, `SnapshotSink` is responsible for splitting that page into bounded target transactions.
7. `finishScan(runId)` is called only after paging finishes normally and all sync writes return successfully.
8. If any step fails, `markIncomplete(runId)` must mark the run **ineligible for sweeping/deleting target data**.

**Limitations of this example:** This is an illustrative technical skeleton, not a complete production synchronizer. Error handling in `finally` must avoid masking the original exception if `markIncomplete` also fails; real implementations should log both the root failure and cleanup error. If target writes are slow while holding the LDAP connection, cookies/server state may expire—measure load and timeouts.

### 5.3. When You Also Need the DN or a Stable ID

`AttributesMapper` in the example focuses on attribute data. If you need the actual DN, use `ContextMapper`/`DirContextOperations` to obtain the entry's DN. Because DNs can still change on move/rename:

- Never use the full DN as an immutable primary key if the application must track a person across OU moves.
- Only use `uid` as the upsert key if the directory/business configuration **genuinely guarantees** uniqueness and stability within the sync scope.
- If the server provides `entryUUID`, `objectGUID`, or another stable ID, verify read permissions, data type, and behavior across rename/delete/recreate before using it as the key.
- Separate `sourceIdentity` (identifying key) from `lastKnownDn` (current address) and `loginId` (login value).

**If no durable key exists:** Full sync can still run, but DN changes/renames require explicit matching and reconciliation rules. Increasing the page size will not solve that problem.

## 6. Batching Target Writes: Bounded Memory, Transactions, and Idempotency

Reading page by page is only the **first half** of the problem. The second half is writing data without causing overload or duplicate records.

### 6.1. Upsert Instead of Blind Insert

Assuming `sourceKey` has verified uniqueness, a target table design might include:

| Column | Meaning |
| --- | --- |
| `source_key` | Unique key of the source entry; not equated with DN if DN can change |
| `current_dn` | Most recently synced DN |
| `login_id` | Value of `uid` or username |
| `common_name` | Display name |
| `last_seen_run_id` | ID of the latest full sync run that observed the record |
| `sync_state` | Active, missing candidate, quarantined... |
| `updated_at` | Timestamp when the target recorded the update |

A **conceptual, database-agnostic SQL** example:

```sql
-- Pseudocode: ON CONFLICT syntax depends on the database engine.
INSERT INTO directory_person (
    source_key, current_dn, login_id, common_name, last_seen_run_id
)
VALUES (:sourceKey, :dn, :uid, :cn, :runId)
ON CONFLICT (source_key)
DO UPDATE SET
    current_dn = EXCLUDED.current_dn,
    login_id = EXCLUDED.login_id,
    common_name = EXCLUDED.common_name,
    last_seen_run_id = EXCLUDED.last_seen_run_id;
```

`last_seen_run_id` must be updated in the same transaction as the data. If a page is reprocessed, the upsert updates the same key without creating duplicate rows. If an entry appears twice across pages because the source mutated mid-scan, the result still stays a single row per key.

### 6.2. Small Write Batches and Backpressure

If a page contains 200 entries and the database allows 100 rows per transaction:

```text
LDAP Page 1: 200 entries
  ├── Write batch 1: 100 rows -> commit
  └── Write batch 2: 100 rows -> commit

LDAP Page 2: 200 entries
  ├── Write batch 3: 100 rows -> commit
  └── Write batch 4: 100 rows -> commit
```

There is no single optimal page size or batch size for every system. Measure throughput, bind/TLS overhead, attribute payload size, target write speed, and connection hold times.

**Backpressure** means reading the next page from LDAP only when the writer has finished or still has capacity to accept data. If a worker fetches 100 pages before the database catches up, paging no longer protects application memory.

In an asynchronous pipeline:

- Queues must have a **bounded capacity**.
- Producers pause when consumers fall behind.
- Never retain thousands of `PersonEntry` objects in memory.
- Define how cookies/connections are held and paging session timeouts behave if consumers are slow.
- Run parallel workers only over **non-overlapping source partitions**; never share a single search's cookie across multiple workers.

### 6.3. Chunk Processing vs. Paging

| Mechanism | Problem Solved | Does Not Automatically Guarantee |
| --- | --- | --- |
| LDAP paging | Server does not have to return all results at once | Consistent snapshot, durable retries, or deduplication |
| Target write batching | Bounds transactions, lowers peak memory, controls load | That the source is not missing entries |
| Partitioning by OU or filter | Distributes work across workers | That partitions cover everything without overlap |
| Run/batch checkpointing | Tracks which parts of the target were written | That an LDAP paging cookie can be reused after restart |
| Reconciliation | Identifies new/absent data | Safety when source scan fails or ACLs change |

## 7. "Full Sync" Does Not Mean Immediately Deleting Every Unseen Record

This is the single largest data-loss risk in LDAP sync systems.

**The dangerous pattern:**

```text
1. Start reading LDAP.
2. Receive 4 of 10 pages.
3. Connection times out or paging cookie expires.
4. Delete all target users absent from the 4 pages read so far.
```

Users on pages 5–10 **were never deleted in LDAP**, yet they get wiped from the target database.

### 7.1. Run ID and the Mark-and-Sweep Model

A safer approach:

1. **Start:** Create a new `runId` with status `RUNNING`. Leave the currently served dataset untouched.
2. **Read + stage:** Read pages, upsert by key, and stamp `lastSeenRunId = runId`.
3. **Complete scan:** Mark `SCAN_COMPLETED` only when the server reports no more pages and every batch has committed.
4. **Validate:** Evaluate record counts, scan scope, errors, churn rate, and other data-quality checks.
5. **Publish:** Publish the new dataset version only after all validations pass.
6. **Reconcile absences:** Rows unseen in the new run are **absence candidates**, not assumed deleted at source.
7. **Soft-delete / re-verify:** Only after grace-period rules, a supplemental check, or a reliable event signal should records transition to inactive/deleted per policy.

```mermaid
flowchart TD
    A["New run: RUNNING"] --> B["Paged LDAP search"]
    B --> C["Upsert + lastSeenRunId"]
    C --> D{"All pages done and all batches committed?"}
    D -->|No, error occurred| E["INCOMPLETE: do not sweep"]
    D -->|Yes| F["SCAN_COMPLETED"]
    F --> G{"Validation passed?"}
    G -->|No| H["QUARANTINED: investigate"]
    G -->|Yes| I["Publish / reconcile"]
    I --> J["Not seen -> missing candidate"]
    J --> K["Verify / grace -> inactive per policy"]
```

**Never let an `INCOMPLETE` run trigger a sweep.** Even a completed run cannot guarantee zero missed entries if the source changed during paging: define business-appropriate consistency levels and reconciliation policies.

### 7.2. Example Safeguard Thresholds

Suppose normal runs see 100,000 accounts, whereas a new run sees only 35,000:

```text
previousAcceptedRun: 100,000 active users
currentScan:          35,000 matched entries
drop ratio:           65%
action:               Quarantine; do not deactivate 65,000 users
```

Thresholds like "more than a 5% drop requires review" are merely **policy examples**; real thresholds depend on the organization, restructuring events, and historical baselines. Do not mistake a statistical check for proof that the source snapshot is consistent.

A full scan can return fewer records because LDAP ACLs were recently modified; **losing read permission does not equal deleting users**.

## 8. Checkpoints, Retries, and Recovery When Jobs Are Interrupted

### 8.1. What Should Be Checkpointed?

A useful run record might include:

```text
runId:             2026-11-26T01:00:00Z-sync-001
status:            RUNNING | SCAN_COMPLETED | INCOMPLETE | ACCEPTED
source:            ldap-people-primary
searchBase:        ou=people
filterVersion:     people-v3
pageSize:          200
pagesRead:         12
recordsSeen:       2400
recordsUpserted:   2380
startedAt:         ...
finishedAt:        ...
validation:        ...
```

These fields are **run governance metadata**, not the contents of an LDAP cookie. Never write full LDAP filters containing personal data or credentials into public logs.

### 8.2. Retrying at Two Different Scopes

**Retrying a target write batch:** If a DB transaction experiences a transient failure, you can retry **the same in-memory batch** when operations are idempotent with bounded attempts; avoid partial writes via an explicit transaction.

**Retrying the entire LDAP scan:** If the cookie expires, the connection drops, or the server refuses to resume, the safe path is usually to **start a new scan with a new `runId`**. Upserts from the failed run must be marked incomplete or stay in unpublished staging; do not attempt to resume from `pagesRead=12` by reusing the old cookie.

RFC 2696 requires treating the cookie as opaque and makes no guarantee it can be reused after a session ends. Trying to "skip the first 12 pages from the start" is also inaccurate recovery: the result set may have changed, and LDAP search order is not guaranteed to be immutable.

### 8.3. Error Classification

| Error | Interpretation | Appropriate Response |
| --- | --- | --- |
| LDAP server lacks paging control support | Cannot use the assumed paging algorithm | Halt/quarantine; evaluate valid partitioning or server-side solutions |
| Expired cookie / changed context | Cannot resume paging sequence | Close session, mark run incomplete, start a new run |
| LDAP timeout or network interruption | Unclear whether all data was received | Halt scan, emit telemetry, do not sweep |
| `SizeLimitExceededException` / server limit | Results may be incomplete | Do not treat results as a full scan |
| Schema / mapping missing mandatory attribute | Some entries cannot be converted | Fail or quarantine per policy; never silently delete |
| DB deadlock / timeout | Target write temporarily failed | Retry idempotent batch with bounded backoff |
| Incorrect LDAP permissions | Source results missing/wrong scope | Investigate bind ACLs before reconciling |
| Multiple workers on same source/target | Competing runs overwriting `lastSeen` state | Use a lease/lock or strict run-ordering rules |

Some referral or LDAP partial-result situations may not surface as explicit exceptions if the client enables ignoring exceptions. For full sync, **never silently ignore inaccessible result partitions** when business rules require completeness.

## 9. Partitioning Data for Parallel Processing

Paging processes **one search sequence**. When data is very large, multiple workers may be needed, but you must define **non-overlapping partitions that accurately cover the source set**.

### 9.1. Partitioning by LDAP Branch

Example DIT:

```text
dc=example,dc=org
├── ou=employees
│   ├── ou=engineering
│   └── ou=sales
└── ou=contractors
```

You could define three partitions:

| Partition | Search Base | Additional Condition |
| --- | --- | --- |
| P1 | `ou=engineering,ou=employees` | `(objectClass=inetOrgPerson)` |
| P2 | `ou=sales,ou=employees` | `(objectClass=inetOrgPerson)` |
| P3 | `ou=contractors` | `(objectClass=inetOrgPerson)` |

This is only a valid business partition **if** all desired users live strictly in those three branches and no users sit directly under `ou=employees` or other branches requiring sync. You must verify **coverage**, rather than inferring it from a diagram.

Pros: each worker has its own search base and cookie; worker count can be tuned to server limits. Cons: an entry moved between OUs mid-scan may be seen twice or missed by all partitions.

### 9.2. Partitioning by Attribute Value

Another idea is splitting users by `uid` ranges or initial letters. However, LDAP matching rules and range comparison behavior vary by schema and server. Never assume filters starting with A–F, G–M... are **exhaustive and non-overlapping**, especially with Unicode, missing `uid` values, and multi-valued attributes.

If partitioning by value is required, prove the **disjoint + exhaustive** rule by testing on the real directory, or use a server-supported partitioning/range mechanism.

### 9.3. Managing Concurrent Load

Do not open hundreds of parallel paged searches simply because the application has many threads:

- The server may limit outstanding searches and time out cookies.
- Each paging sequence ties up a dedicated connection; many workers hold connections open longer.
- Query load can degrade authentication systems and production applications.
- Concurrent write batches can contend on DB locks for the same `sourceKey`.
- If workers fall behind, enforce backpressure and cap active partitions.

Start with low concurrency, measure p95 latency, error rate, and throughput, then tune according to **SLOs and actual capacity limits**.

## 10. Data Reconciliation and Quality Assurance

After every full sync, monitor at least:

| Metric | Question |
| --- | --- |
| `runs_completed / runs_incomplete` | Which sync runs completed validly? |
| `pages_read` | Did it actually reach the final empty cookie? |
| `entries_seen` | How many entries were read from LDAP, including any duplicates? |
| `distinct_source_keys` | How many unique source keys were recognized? |
| `rows_inserted / rows_updated` | How many target records changed? |
| `missing_candidates` | How many older records were unseen in the new run? |
| `mapping_errors / rejected_entries` | Which entries failed schema/mapping validation? |
| `page_latency / target_batch_latency` | Is the bottleneck in LDAP or the DB? |
| `source_access_errors` | Were there lost read permissions, referrals, timeouts, or size limits? |

**Distinguish the counts:** `entries_seen` can exceed `distinct_source_keys` if the source mutated during paging or partitions overlapped. `rows_inserted` will not equal source entry counts when the target already holds existing records.

Never put DNs, emails, `uid` values, or filters containing user data into metric tags: they have **high cardinality** and can leak sensitive data. For audits requiring per-entry traceability, use access-controlled log stores with defined retention and masking/encryption policies.

### 10.1. Reconciliation Testing

A test suite should verify:

1. A 5-entry source dataset produces 5 unique keys.
2. Re-running on identical data creates zero duplicate records.
3. Changing `cn` on one entry updates exactly one target record.
4. Changing DN while keeping stable ID (if server-supported) does not create a "new user."
5. Failing after 2 of 3 pages does not delete unscanned target entries.
6. Losing read permission on a branch quarantines the run instead of blindly deleting users.
7. Adding an entry between two pages does not break idempotency.
8. The final page stops only when the cookie is empty, not merely when a page has fewer entries than `pageSize`.
9. Queue/batch backpressure prevents unbounded memory growth.
10. Two competing runs are serialized by lock/lease or handled via defined run ordering.

## 11. Security and Permissions of the Sync Tool

Full sync can read large amounts of personal data, so ensure:

- **LDAPS or StartTLS** with proper certificate verification; never disable TLS validation.
- **Read-only** service account restricted to required OUs and attributes.
- Do not read `userPassword` or sensitive attributes not required for synchronization.
- Send only needed columns to the target system, applying encryption and access control at the target.
- Never build raw LDAP filters by concatenating user input; use builder/binding APIs or vetted static filters.
- Enforce timeouts, load caps, job cancellation, and avoid peak directory authentication hours.
- Re-audit read permissions and returned attributes whenever LDAP configuration changes.
- Manage credentials via a secret store; never hardcode in code, LDIF, or telemetry.

Target **delete permissions** are especially sensitive: never let a worker account that only needs LDAP read access arbitrarily hard-delete the entire user cache when a scan fails. Separate staging write permissions from publish/deactivate permissions where architecture and workflows allow.

## 12. Common Design Mistakes

| Symptom | Issue | Remediation |
| --- | --- | --- |
| `findAll()` then split the List into groups | Entire dataset is already loaded into RAM | Use LDAP paging or source partitioning |
| Using `setCountLimit(500)` and calling it "pagination" | Entry count limit does not fetch subsequent pages | Use the RFC 2696 paged results control |
| Treating the cookie as a page number for checkpoints | Cookie is not an offset; can expire/bind to connection | Start a new run after errors; track batch status separately |
| Opening a new connection per page | Paging cookie/session may become invalid | Use `SingleContextSource` or proper connection retention |
| Stopping when a page has fewer items than page size | Server may return partial pages for internal reasons | Stop based on `hasMore()`/empty cookie |
| Appending to a master List before upserting | Peak memory grows with total entries | Process one page and release it |
| Treating `uid` as an immutable ID across all servers | `uid` can change/collide; DN can change | Use a guaranteed stable key or explicit reconciliation |
| Deleting all unseen records when a scan fails | Confusing "not seen" with "deleted" | Run status, mark-and-sweep with validation |
| Ignoring ACL/size limit/referral errors | Full scan may miss parts of the source set | Fail/quarantine when results are incomplete |
| 20 workers paging the exact same scope | High load and duplicate writes | Non-overlapping partitions, bounded concurrency |
| Adding `objectClass` filter while forgetting target branch | Valid business entries omitted | Verify source scope and schema |
| Running tests directly against production LDAP | High load, personal data exposure | Use a test directory with synthetic LDIF |

## 13. Practical Exercise

An application has `ContextSource` base `dc=example,dc=org`. Its goal is to sync `inetOrgPerson` users under `ou=people` to a database, expecting 80,000 entries. The directory supports paged results.

Tasks:

**A.** Choose a retrieval strategy. Why shouldn't you use a single repository call and split the resulting list into chunks of 200?

**B.** Explain the roles of page size 200 and write batch size 50. When a page returns 200 entries, how many write batches can occur?

**C.** While reading page 12, the job loses its LDAP connection. Should you reuse a saved cookie to resume after restarting?

**D.** The previous run saw 80,000 accounts, while the new run (hit by an ACL error) received only 9,000. May you mark 71,000 accounts as deleted?

**E.** The directory moves a user from `ou=people` to `ou=alumni`. The application wants to preserve the same business identity across the move. Which key is more suitable than DN if the directory provides a stable ID?

**F.** Why can two partitions `ou=employees` and `ou=engineering,ou=employees` cause duplicate processing?

### Suggested Answers

- **A:** Use server-side paged results or valid source partitioning. Splitting an already-loaded list does not reduce RAM usage or avoid LDAP size limits.
- **B:** Page size limits entries per LDAP request; batch size limits rows committed per target transaction. One page of 200 can split into **4 batches of 50** (assuming no entries are filtered/quarantined).
- **C:** Not by default. RFC 2696 cookies are opaque and bound to the paging session; after disconnect/restart, you usually must start a **new run** while relying on idempotent target writes.
- **D:** No. Incomplete runs or ACL changes must be quarantined; never sweep or deactivate records based on unreliable absences.
- **E:** `entryUUID` or another stable ID if provided by the server and preserved across rename/move; never assume an attribute exists on every LDAP server.
- **F:** If the search on `ou=employees` uses subtree scope, it already includes entries under `ou=engineering,ou=employees`. The two partitions overlap.

## 14. Key Takeaways

Full sync in Spring Data LDAP is far more than calling `findAll()`. To synchronize large datasets safely, you need to:

- **Define the source set precisely** by base DN, scope, filter, schema, and read permissions.
- **Page on the LDAP server** using the paged results control when supported; keep an appropriate connection across the cookie sequence and never treat cookies as durable checkpoints.
- **Process and write in bounded batches**, idempotently, with backpressure; never hold the entire dataset in the JVM.
- **Persist `runId` and completion status**, distinguishing incomplete scans from valid sync runs.
- **Never delete or deactivate absent records** when the source is mutating, the scan failed, ACLs are wrong, or reconciliation has not run.
- **Use an appropriate identity key**, instrument metrics, and test against a real directory to catch DN changes, duplicates, paging/timeouts, and permission changes.

## References

1. [Spring LDAP — Processing the DirContext / Paged Search Results](https://docs.spring.io/spring-ldap/reference/processing-the-dircontext.html) — paged results and reusing a connection across multiple pages.
2. [Spring LDAP — SingleContextSource API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/support/SingleContextSource.html) — `doWithSingleContext`.
3. [Spring LDAP — PagedResultsControlExchangeDirContextProcessor API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/control/PagedResultsControlExchangeDirContextProcessor.html) — processor managing the modern control.
4. [Spring LDAP — LdapTemplate API](https://docs.spring.io/spring-ldap/reference/api/java/org/springframework/ldap/core/LdapTemplate.html) — `search` and `DirContextProcessor`.
5. [RFC 2696 — LDAP Control Extension for Simple Paged Results Manipulation](https://www.rfc-editor.org/rfc/rfc2696.html) — cookies, ending search sequences, and limitations when the source mutates.
6. [Spring Data LDAP Reference](https://docs.spring.io/spring-data/ldap/reference/) — repositories, ODM, and queries.
7. [RFC 4511 — LDAP: The Protocol](https://www.rfc-editor.org/rfc/rfc4511.html) and [RFC 4512 — LDAP: Directory Information Models](https://www.rfc-editor.org/rfc/rfc4512.html).
