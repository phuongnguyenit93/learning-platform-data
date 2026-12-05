# Limitations of Inferring Changes from `modifyTimestamp` in LDAP Data Synchronization

## 1. The Problem: Incremental Sync Without Re-reading the Entire Directory

In **Spring Data LDAP**, a Java application can use `LdapRepository` and `LdapTemplate` to query LDAP entries, map attributes and DNs to Java objects, and persist a copy in an internal database, search index, or IAM system. A directory typically has a hierarchical tree like:

~~~text
dc=example,dc=org
├── ou=people
│   ├── uid=alice
│   └── uid=bob
└── ou=groups
    ├── cn=reviewers
    └── cn=developers
~~~

As entry counts grow, a periodic sync job commonly asks: **"Since the last run, which entries have changed?"**

An intuitive approach is reading the `modifyTimestamp` operational attribute, saving a timestamp (*watermark*), and searching for entries whose `modifyTimestamp` is at or after that mark:

~~~text
(&(objectClass=inetOrgPerson)(modifyTimestamp>=20261126090000Z))
~~~

This technique is *timestamp-based polling*. It can reduce read cost in some environments, but **it is not equivalent to a change log** and **does not automatically guarantee accurate synchronization**. If an application relies on it as proof that "all changes have been received," it can miss deletions, OU moves, group updates, or changes that have not yet appeared on the replica being read.

**Lesson objectives:**

- Understand how `modifyTimestamp` is defined in the LDAP schema and how it must be read.
- Identify cases where timestamp polling can miss or duplicate events.
- Design watermarks using **inclusive bounds (`>=`)**, overlap windows, idempotency, checkpoints, and reconciliation.
- Apply `LdapTemplate` to build safe filters, read operational attributes, and process results by DN/stable identifier.
- Know when to switch to **LDAP Content Synchronization**, a changelog, or a vendor-specific mechanism instead of continuing to infer changes from timestamps.

> **Principle:** `modifyTimestamp` is a **state attribute of an existing entry**; it is not an immutable event stream or a global sequence pointer for every change in the directory.

## 2. What Does `modifyTimestamp` Actually Tell You?

RFC 4512 defines `modifyTimestamp` as an **operational attribute** reflecting the time an entry was last modified via the protocol, such as a Modify operation. In the standard schema, it has the following properties:

| Property | Meaning |
| --- | --- |
| Name | `modifyTimestamp` |
| Attribute type OID | `2.5.18.2` |
| Syntax | `GeneralizedTime` — syntax OID `1.3.6.1.4.1.1466.115.121.1.24` |
| Equality matching rule | `generalizedTimeMatch` |
| Ordering matching rule | `generalizedTimeOrderingMatch` |
| Multiplicity | `SINGLE-VALUE` |
| Client-modifiable | `NO-USER-MODIFICATION` |
| Classification | `USAGE directoryOperation`, operational attribute |
| Value | Last entry modification time recorded by the server |

Example value:

~~~text
modifyTimestamp: 20261126153045Z
~~~

This means **November 26, 2026 at 15:30:45 UTC**, when the server uses second-precision UTC representation as above. `GeneralizedTime` also has other valid representations per RFC 4517, such as fractional seconds or offsets; applications should use a proper parser rather than comparing strings manually.

Clearly understand the scope of what it tells you:

1. **Entry-level timestamp**, not per-attribute modification timestamps.
2. **Current value**: two Modify operations occurring between two polls may leave only the timestamp of the last one.
3. **Does not record operation type**: you cannot tell whether an email changed, a rename occurred, a group updated, or another attribute was written.
4. **Does not record change details**: from the timestamp alone, you do not know the previous value.
5. **Does not replace deletion history**: deleted entries usually disappear from normal Search results.
6. **Not guaranteed to be supported or observed identically** across all LDAP servers, replication topologies, or ACL configurations.

Under the LDAP information model, `modifyTimestamp` appears on entries that have been modified via the protocol; **do not assume newly created entries always carry `modifyTimestamp`**. `createTimestamp` is a separate operational attribute recording entry creation time when maintained by the server. Servers may populate both for a new entry depending on their implementation, but a sync job must verify this instead of assuming it.

### 2.1. How `modifyTimestamp` Differs from `createTimestamp` and `modifiersName`

| Attribute | What It Represents | Limitations |
| --- | --- | --- |
| `createTimestamp` | When the entry was created | Insufficient for subsequent edits; may not be returned |
| `modifyTimestamp` | When the entry was last modified | Does not represent deleted entries or intermediate edits |
| `creatorsName` | DN of the identity that created the entry, if provided by server | Not a stable event identifier key |
| `modifiersName` | DN of the identity that last modified the entry, if available | Does not explain which attribute changed; may be ACL-restricted |

These attributes are useful for **data reconciliation, operational lookup, or candidate filtering**, but cannot replace an audit log system when per-operation traceability is required.

## 3. Reading Operational Attributes: Do Not Confuse "Not Returned" with "Does Not Exist"

Unlike user attributes such as `uid`, `cn`, and `mail`, operational attributes are **not returned by default** in many Search operations. RFC 4512 specifies that clients must request them by name or via an LDAP-supported mechanism.

Example checking an entry with a real service account:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" \
  dn uid cn createTimestamp modifyTimestamp modifiersName
~~~

If your tool/server supports the operational-attribute selector, you can also test with `+`:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "uid=alice,ou=people,dc=example,dc=org" \
  -s base "(objectClass=*)" "*" "+"
~~~

Explanation:

- `*` requests normal **user attributes**.
- `+` requests **operational attributes** per supported LDAP convention.
- `1.1` can be used to request no attributes.
- `dn` is the entry identity displayed by the client, not a user attribute in `Attributes`.
- `-W` prompts interactively for the password; never put secrets on the command line or in CI logs.
- LDAPS must use a **verified CA/truststore and matching certificate hostname**.

If `modifyTimestamp` is absent from results, investigate whether the entry has no value per server behavior, the attribute wasn't requested, the account lacks read permission, the server does not maintain the attribute, or the app is hitting a different replica/endpoint. **Never default a missing timestamp to `1970-01-01` or the job execution time** just to skip over missing cases.

### 3.1. Checking Schema and Server Support for Time-Based Filtering

The server needs an appropriate **ordering matching rule** to evaluate `modifyTimestamp>=...` filters. In the standard schema, `modifyTimestamp` has `generalizedTimeOrderingMatch`, however:

- ACLs may affect reading or filtering by the attribute in Searches.
- Directory vendors may restrict this filter type, indexing, or query pattern in production config.
- Search time and result count limits remain governed by server policy.
- A request spanning multiple naming contexts/referrals may behave differently from a Search on a single server.

Test **against the target directory** with entries having known timestamps, including exact boundary cases.

## 4. `>=` Is Not Strictly "Changed After Timestamp"

LDAP filters support the **greater-than-or-equal** (`>=`) operator for attributes with an ordering matching rule. Standard filter syntax has no standalone `>` operator.

~~~text
(modifyTimestamp>=20261126090000Z)
~~~

This introduces two commonly overlooked problems:

1. **Inclusive boundary**: an entry with a timestamp equal to `20261126090000Z` will appear again on the next poll.
2. **Multiple entries sharing a timestamp**: timestamps are not necessarily a unique key or a total ordering of changes.

Example:

| Entry | `modifyTimestamp` Value |
| --- | --- |
| `uid=alice,ou=people,...` | `20261126090000Z` |
| `uid=bob,ou=people,...` | `20261126090000Z` |
| `uid=carol,ou=people,...` | `20261126090000Z` |

If a job reads only Alice, then bumps the watermark to `20261126090001Z` or applies an assumed "strictly greater than boundary" condition, Bob and Carol can be missed.

**Basic mitigation:** use `>=`, accept re-reading entries at the boundary, and handle them **idempotently** downstream. However, `>=` **only solves one boundary edge case**—it does not automatically fix late-arriving changes from replication or edits timestamped earlier than the watermark.

### 4.1. Never Use Timestamps as Event Sequence Numbers

A `modifyTimestamp` like `20261126090000Z` represents time, not a server-guaranteed sequence number, transaction ID, or cursor. Two operations can share the same displayed value depending on precision. Therefore:

~~~text
Avoid:
  eventId = modifyTimestamp
  checkpoint = max(modifyTimestamp)
  nextQuery = only timestamp strictly greater than checkpoint
~~~

Even a composite `(timestamp, DN)` checkpoint **still does not** yield an accurate change stream if:

- The DN can change after a rename.
- Search result ordering is not guaranteed by the server.
- Deleted entries stop being returned.
- A change reaches a replica late with a timestamp older than the saved checkpoint.

## 5. Changes That Timestamp Polling Can Miss

### 5.1. Delete: Entry Disappears, Leaving Nothing to Match

Suppose the job already synced Alice into an internal table:

~~~text
Local index:
  uid=alice -> Alice Nguyen
~~~

Later an administrator deletes Alice's entry in the directory. A Search:

~~~text
(modifyTimestamp>=20261126090000Z)
~~~

does not emit an "Alice was deleted event," because Alice's entry is no longer in the current result set.

**Consequence:** the replica may retain a deleted user. If that cache drives authorization, the system may preserve invalid permissions.

To detect deletions, you need one of these mechanisms:

- A change feed/sync control supporting **delete state**.
- A server/vendor-supplied changelog or tombstone mechanism, if available and properly configured.
- Periodic reconciliation of **the entire entry set within the authorized management scope** to verify items that no longer exist.
- A trusted event stream from the system responsible for account lifecycle.

Never "delete every entry absent from an incremental poll": **an incremental Search inherently returns only a subset**, not the entire directory state.

### 5.2. Rename and OU Move: DN Is Not an Immutable ID

Suppose:

~~~text
Before: uid=alice,ou=people,dc=example,dc=org
After:  uid=alice,ou=contractors,dc=example,dc=org
~~~

LDAP ModifyDN changes an entry's **location/name**. If syncing by DN as the primary key:

- When the entry appears at the new DN, the job may treat it as **a brand-new user**.
- The old DN record may linger in the cache because no explicit delete event arrived.
- If the Search uses base `ou=people` only, an entry moved to `ou=contractors` can **vanish completely** from the Search scope.

Never assume `modifyTimestamp` is reliably updated as expected after every ModifyDN on every server/replica. Verify real directory behavior and implement detection for objects **leaving the dataset**.

When the server provides a relatively stable identifier across renames—such as `entryUUID` in some LDAP directories or `objectGUID` in Active Directory—use that identifier as the replica key. **You must still handle out-of-scope moves and deletions**; a stable ID does not generate change events on its own.

### 5.3. Editing a Group Does Not Mean Editing the Member

Example:

~~~text
dn: cn=reviewers,ou=groups,dc=example,dc=org
objectClass: groupOfUniqueNames
uniqueMember: uid=alice,ou=people,dc=example,dc=org
~~~

When adding Bob to `uniqueMember`, the entry directly modified is **the group `cn=reviewers`**, not necessarily Alice or Bob.

If a job searches only `ou=people` with:

~~~text
(&(objectClass=inetOrgPerson)(modifyTimestamp>=...))
~~~

it may **see zero changes**, even though application permissions derived from membership changed.

Syncing group permissions usually requires reading **group entries** (`member`, `uniqueMember`, or vendor equivalents), updating the relationship graph, resolving nested groups, and invalidating caches. Backlink attributes such as `memberOf` are also not guaranteed across all directories and do not automatically reflect all group changes with identical semantics.

### 5.4. An Entry Modified Multiple Times Between Two Polls

Suppose:

~~~text
09:00:00  Alice's mail is a@example.org
09:00:05  mail changed to temp@example.org
09:00:08  mail changed to new@example.org
09:01:00  sync job runs
~~~

The job sees **only the final state** `new@example.org`. `modifyTimestamp` contains no history of the two intermediate edits, who made them, old values, or business reasons.

This is usually adequate for **final-state snapshot sync**, but **insufficient** for:

- Audit systems that must record every operation.
- Ordered event replay for dispatching notifications.
- Investigating who changed which attribute.
- Downstream systems that must execute an action for **each mutation**, even if subsequently overwritten.

### 5.5. New Entries and `createTimestamp`

RFC 4512 describes `createTimestamp` as creation time and `modifyTimestamp` as last modification time. Never assume every newly added entry always has `modifyTimestamp` populated like `createTimestamp`.

If a job filters only by:

~~~text
(modifyTimestamp>=20261126090000Z)
~~~

a brand-new entry without `modifyTimestamp` (depending on server storage behavior) may be skipped. When the directory supports both, consider filtering on **created or modified**:

~~~text
(|(createTimestamp>=20261126090000Z)
  (modifyTimestamp>=20261126090000Z))
~~~

Line breaks above are purely for readability: the actual filter sent to the server must be **a single valid LDAP filter string**. Also verify read/search permissions and schema semantics for `createTimestamp`.

### 5.6. Replication Lag, Failover, and Server Clocks

Consider a topology with node A and replica B:

~~~mermaid
sequenceDiagram
    participant Writer as LDAP node A
    participant Replica as LDAP replica B
    participant Job as Sync from B
    Writer->>Writer: 09:00:03 modifies Alice
    Job->>Replica: 09:00:10 polls changes since 09:00:05
    Replica-->>Job: Alice not visible yet
    Job->>Job: Saves checkpoint 09:00:10
    Writer-->>Replica: 09:00:20 replicates Alice's change
    Job->>Replica: 09:01 polls since 09:00:10
    Replica-->>Job: Alice has timestamp 09:00:03, missed by filter
~~~

In this example, the job advanced its checkpoint past the entry's modification timestamp **before the replica received that change**. Pure timestamp polling can miss Alice permanently without a lookback window or reconciliation.

Other sources of drift include:

- Replicas having different states at Search time.
- Failover switching the job to a lagging node or one with different timestamp behavior.
- Clock skew between server and client.
- Timestamp precision/formatting differences across directory versions.
- Long-running Searches while entries continue mutating.

**There is no universal guarantee** that timestamps across nodes provide a globally monotonic order matching replication order. Strong sync guarantees require a meaningful server-issued **change cursor/change sequence/sync cookie**, not just UTC string comparisons.

## 6. Decision Table: Which Questions Can `modifyTimestamp` Answer?

| Question | Answerable with `modifyTimestamp` Alone? | Explanation |
| --- | --- | --- |
| When was this existing entry last modified? | **Yes, if maintained and readable** | That is the attribute's exact meaning |
| Are there **existing** entries with timestamp ≥ X? | **Conditionally** | Requires proper Search filter and ACLs |
| Which new entries appeared since X? | **Not reliably** | Must also inspect `createTimestamp` and server Add behavior |
| Which entries were deleted? | **No** | Deleted entries disappear from regular Searches |
| Which users moved to another OU? | **Incompletely** | DN changes; entries may leave scope |
| Did a group's membership change? | **Only when checking the group entry itself** | Person entry timestamps are insufficient |
| Which attribute changed? | **No** | Only reveals the final modification timestamp |
| How many edits occurred in an interval? | **No** | Intermediate edits are not retained in the attribute |
| What is the exact order of two edits across two nodes? | **Not guaranteed** | Timestamps are not a global sequence |
| Can you reconstruct an audit trail? | **No** | Requires a dedicated audit/change log |

## 7. Building Safe Candidate Queries with `LdapTemplate`

### 7.1. Searching with `>=` and Explicit Operational Attributes

Spring LDAP provides **`LdapQueryBuilder`**, supporting `.gte(String)` to express `>=` with proper escaping. You can combine `AndFilter`, `OrFilter`, and `GreaterThanOrEqualsFilter` to express:

~~~text
(&(objectClass=inetOrgPerson)
  (|(createTimestamp>=CUT_OFF)
    (modifyTimestamp>=CUT_OFF)))
~~~

Below is a Java example in a Spring Boot application where `LdapTemplate` has `ContextSource.base=dc=example,dc=org`:

~~~java
import java.time.Instant;
import java.time.ZoneOffset;
import java.time.format.DateTimeFormatter;
import java.util.List;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.filter.AndFilter;
import org.springframework.ldap.filter.EqualsFilter;
import org.springframework.ldap.filter.GreaterThanOrEqualsFilter;
import org.springframework.ldap.filter.OrFilter;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public final class LdapChangeCandidateReader {

    private static final DateTimeFormatter UTC_SECONDS =
        DateTimeFormatter.ofPattern("uuuuMMddHHmmss'Z'")
            .withZone(ZoneOffset.UTC);

    private final LdapTemplate ldapTemplate;

    public LdapChangeCandidateReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public record Candidate(
        String relativeDn,
        String stableId,
        String uid,
        String createdAtRaw,
        String modifiedAtRaw
    ) {}

    public List<Candidate> findSince(Instant lowerInclusive) {
        String boundary = UTC_SECONDS.format(lowerInclusive);

        OrFilter changes = new OrFilter()
            .or(new GreaterThanOrEqualsFilter(
                "createTimestamp", boundary))
            .or(new GreaterThanOrEqualsFilter(
                "modifyTimestamp", boundary));

        AndFilter filter = new AndFilter()
            .and(new EqualsFilter("objectClass", "inetOrgPerson"))
            .and(changes);

        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes(
                "uid", "createTimestamp", "modifyTimestamp", "entryUUID"
            )
            .timeLimit(5000)
            // Used solely as a safety cap in this example.
            // Production requires paging + completeness checks.
            .countLimit(500)
            .filter(filter);

        return ldapTemplate.search(
            ldapQuery,
            (ContextMapper<Candidate>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new Candidate(
                    entry.getDn().toString(),
                    entry.getStringAttribute("entryUUID"),
                    entry.getStringAttribute("uid"),
                    entry.getStringAttribute("createTimestamp"),
                    entry.getStringAttribute("modifyTimestamp")
                );
            }
        );
    }
}
~~~

**Accurately interpreting this example:**

- `createTimestamp` and `modifyTimestamp` are **explicitly requested** because they are operational attributes; never assume `attributes("*")` includes them.
- `entryUUID` is a common identifier on some LDAP servers, but **is not universally present across all directories**. Active Directory may use `objectGUID`; choose an adapter per actual server.
- `relativeDn` is not immutable across renames. DNs returned by Spring LDAP must be interpreted relative to the `ContextSource` base.
- `GreaterThanOrEqualsFilter` and filter builders properly encode assertion values. **Never concatenate untrusted input** into a filter.
- `.countLimit(500)` is an **illustrative limit**; **never** treat capped results as proof that all candidates were processed. Production jobs must track pages and completeness or mark the batch **incomplete**.
- `.timeLimit(5000)` is a JNDI-level search time limit; you must still configure connect/read timeouts and handle server errors.
- A server may not support or permit reading `entryUUID` or operational attributes; start with a capability smoke test and adjust your adapter accordingly.
- Note that this Search only reads entries **currently under `ou=people`**; it cannot self-detect entries that moved away or were deleted.

**This example is a candidate reader, not a complete synchronization system.** It does not decide checkpoints, retries, deletions, safe paging, or reactions to schema/ACL changes.

### 7.2. Testing the Filter with `ldapsearch`

With a known fixed boundary:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -D "uid=app-reader,ou=service-accounts,dc=example,dc=org" -W \
  -b "ou=people,dc=example,dc=org" -s sub \
  "(&(objectClass=inetOrgPerson)(|(createTimestamp>=20261126090000Z)(modifyTimestamp>=20261126090000Z)))" \
  dn uid createTimestamp modifyTimestamp entryUUID
~~~

Here `>=` is evaluated by the **server's matching rule**, not Java lexicographic string comparison. With `GeneralizedTime`, representations with different timezones or fractional precisions may not sort accurately under plain string comparisons.

During development, create entries with known timestamps (or modify them in a test directory) to verify exact boundary behavior using the same bind account. If the server disallows filtering on that attribute, select an officially supported mechanism rather than downloading the whole directory and filtering in Java at scale.

## 8. Why `createTimestamp OR modifyTimestamp` Is Still Not Enough

Combining both timestamps only reduces the risk of **missing surviving new entries**. It does not solve:

- **Deletions and renames moving out of the search base**.
- **Multiple edits to the same entry** between two polls.
- **Result size limits**, truncated results, or skipped pages.
- **Replication lag exceeding the lookback window**.
- **Clock/timestamp skew** across nodes.
- **ACL changes** hiding part of the directory.
- **Replicas keyed by DN** without rename handling.
- **Entries losing the filtered `objectClass`**: they can drop out of the result set without triggering a delete event in this query.
- **Attributes modified without expected timestamp updates** in vendor-specific or internal mechanisms.

Therefore, never describe the output of the query above as "all changes since timestamp X." The accurate description is **"currently accessible entries matching the filter whose timestamps fall in the queried window."**

## 9. Designing Safer Overlapping Watermarks and Checkpoints

A pragmatic polling mechanism can **reduce data-loss risk** by looking back across an overlap window, processing idempotently, and committing the mark only after completion.

### 9.1. Example Time-Window Selection

Suppose:

~~~text
Committed checkpoint: 10:00:00 UTC
Overlap (lookback):   5 minutes
Settle lag:           2 minutes
Job start time:       10:10:00 UTC

lowerInclusive = 09:55:00 UTC
upperExclusive = 10:08:00 UTC
~~~

The new poll queries **candidates from 09:55 onward**, but processes only entries whose effective timestamp falls in the **settled window** (before 10:08). Entries timestamped at 10:08 or later are deferred to the next poll.

Diagram:

~~~text
09:55               10:00               10:08     10:10
  |-------------------|--------------------|---------|
   overlap re-read      window to finalize   settle lag
                    old checkpoint          current time
~~~

**No single overlap/settle-lag value fits every directory.** Choose values based on measured replication lag, node count, clock skew, scan duration, load limits, and SLAs. If desynchronization lasts longer than the overlap, a fixed overlap alone **cannot guarantee** completeness.

### 9.2. Controlled Polling Algorithm

~~~mermaid
flowchart TD
    A["Read committed checkpoint"] --> B["Compute lower=checkpoint-overlap and upper=now-settle"]
    B --> C["Search create/modifyTimestamp >= lower"]
    C --> D{"All pages read cleanly without error?"}
    D -->|No| E["Do not advance checkpoint; retry and alert"]
    D -->|Yes| F["Filter candidates by upper and parse timestamps"]
    F --> G["Upsert replica by stable ID + state"]
    G --> H{"Downstream persisted durably?"}
    H -->|No| E
    H -->|Yes| I["Commit checkpoint/progress"]
    I --> J["Periodic reconciliation and delete/move detection"]
~~~

Steps:

1. **Fetch the committed checkpoint** from durable storage, not just pod-local RAM.
2. Compute `lowerInclusive = checkpoint - overlap`; keep this boundary fixed from start to finish of a single poll.
3. Choose a conservative **upper fence** for the batch; never treat client clock time as exact server time.
4. Search candidates by `createTimestamp` or `modifyTimestamp` with `>= lowerInclusive`. For large sets, use server-supported paging.
5. Parse timestamps properly, handling **boundary inclusion** and entries with missing attributes per policy.
6. **Idempotently upsert** into the replica using a stable identifier when available; keep current DN as a mutable attribute.
7. Only after every page and downstream write succeeds, commit the checkpoint. If the Search hits size/time limits, an invalid cookie, or incomplete pages, **do not advance** the checkpoint.
8. Run **full reconciliation** or use a delete-capable change feed to detect deletions, out-of-scope renames, and changes missed by polling.

If the checkpoint and downstream records reside in the same database, commit them in **a single local transaction**. If they live in separate systems, use idempotency keys, transactional outbox, or reconciled retries; do not pretend two separate calls form a distributed transaction.

### 9.3. Java Example Computing the UTC Window

~~~java
import java.time.Duration;
import java.time.Instant;

public record PollWindow(
    Instant lowerInclusive,
    Instant upperExclusive
) {
    public static PollWindow from(
            Instant committedCheckpoint,
            Instant now,
            Duration overlap,
            Duration settleLag) {

        if (committedCheckpoint == null || now == null
                || overlap.isNegative() || settleLag.isNegative()) {
            throw new IllegalArgumentException("Invalid polling window");
        }

        Instant lower = committedCheckpoint.minus(overlap);
        Instant upper = now.minus(settleLag);

        if (!upper.isAfter(lower)) {
            throw new IllegalArgumentException(
                "Invalid window: upper must be after lower");
        }

        return new PollWindow(lower, upper);
    }
}
~~~

This code **computes the time bounds** only; it does not execute synchronization. In production, account for extreme timestamp bounds, concurrency across overlapping runs, and retry behavior if the client clock shifts.

### 9.4. Handling Duplicate Deliveries

Suppose Alice is returned twice due to the overlap window:

~~~text
Poll 1: id=abc, DN=uid=alice,..., mail=a@example.org, t=10:00:00
Poll 2: id=abc, DN=uid=alice,..., mail=a@example.org, t=10:00:00
~~~

The right handling is to **upsert** the same state or check the replica's version, without emitting two "Alice changed" notifications if business rules expect one notification per actual change. If strict exactly-once event semantics are needed, `modifyTimestamp` alone cannot guarantee them because multiple edits within the timestamp granularity can share the exact same timestamp.

An **idempotency key** may incorporate `(stableEntryId, observedVersion)` when the server provides a suitable revision. By contrast, `(DN, modifyTimestamp)` is only a **heuristic**: DN changes on rename, timestamps can collide, and neither is a unique event ID. Without a reliable revision, use **content/snapshot hash comparison** for final-state convergence and accept that intermediate events cannot all be reconstructed.

## 10. Paging and Search Limits Make Watermarks Even Riskier

When a Search matches more entries than the server allows, the LDAP server may enforce a **size limit**, time limit, or return partial results with an error. Even if the job reads 100 entries, **never treat them as the complete set of candidates**.

### 10.1. Paged Results Control Is Not a Snapshot

The LDAP Simple Paged Results Control (RFC 2696) uses a **cookie** to continue a Search. It scans results across multiple pages, but does not freeze a directory snapshot while updates continue occurring.

Risks:

- Entries created, modified, or moved between pages.
- Cookies tied to connection/server state; node switches or failovers can invalidate them.
- Some servers lack paging support or limit concurrent paging sessions.
- Page size and total result count **do not** guarantee every entry appears exactly once.
- Without a stable server-side sort, result order does not prove all earlier timestamps have been exhausted.

With Spring LDAP, you can apply `PagedResultsControlExchangeDirContextProcessor` on supported versions and `SingleContextSource.doWithSingleContext(...)` to hold the same connection across pages. However, **holding a connection does not turn polling into a snapshot transaction**.

### 10.2. Checkpoints Must Depend on Completion State

**Wrong:**

~~~text
read page 1 -> save checkpoint = max(modifyTimestamp(page 1))
read page 2 -> timeout
restart from the saved checkpoint
~~~

Without guaranteed ordering and with shared timestamps, unread entries can hold timestamps **earlier** than the saved checkpoint.

**Better:** persist page progress only as temporary state if the cookie mechanism allows/supports it; advance the **committed business watermark** only after the entire batch finishes and downstream data is durably saved. If a run fails, restart from the committed `lowerInclusive` and handle duplicates cleanly.

Never treat a paging cookie as a long-lived token portable across LDAP servers. If durable resume is required, choose a change-feed/cookie mechanism with server-side guarantees.

## 11. Choosing an Identity Key to Keep Replicas Consistent

The DN is an **entry location**, not an immutable identifier. On rename:

~~~text
id=abc, DN before = uid=alice,ou=people,dc=example,dc=org
id=abc, DN after  = uid=alice,ou=contractors,dc=example,dc=org
~~~

If the source provides a stable ID:

- Key the replica record by that ID.
- Treat DN as an updatable attribute.
- If the entry moves to an OU outside the search base, you still need a **scope-exit signal** or reconciliation to remove it from the internal dataset.
- Never assume `entryUUID` and `objectGUID` share the same Java type, byte ordering, or query semantics. Map according to your directory's definition.
- If no stable ID is exposed, evaluate whether business requirements tolerate rename and delete constraints; **never** pretend `uid` is an immutable ID by assumption.

A local storage model:

| Column | Content |
| --- | --- |
| `sourceDirectory` | Normalized directory/partition name |
| `sourceStableId` | Trusted server ID if available |
| `currentDn` | Current DN, mutable |
| `uid`, `cn`, `mail` | Business attributes to synchronize |
| `observedModifyTimestamp` | Tracking metadata, not a change ID |
| `lastSeenAt` | Timestamp when the sync job observed the entry |
| `reconciliationState` | Active, suspected missing, confirmed gone, ... |

`lastSeenAt` is managed by the **sync client** and `modifyTimestamp` is managed by the **directory**. They serve distinct purposes and must never be swapped.

## 12. Full Reconciliation: The Essential Safety Layer When You Only Have Timestamps

Even when incremental polling runs smoothly for days, you still need a mechanism to detect drift against the **current state** of the directory.

Periodic reconciliation example:

1. Scan all entries within the authorized scope using appropriate paging/controls, collecting **stable ID, DN, and required attributes**.
2. Compare against the internal replica by stable ID.
3. For a missing ID, **do not delete immediately**. Verify scan completeness, ACLs, topology, size/time limits, node failures, and out-of-scope moves.
4. Mark deleted/out-of-scope only after policy-defined verification.
5. Update DN if the ID still exists under a new DN.
6. Separately reconcile **groups and membership attributes** when permissions depend on groups.
7. Record read counts, missing counts, error rates, and scan timestamps.

### Why Not Delete Based on "Absent in One Scan"?

Reads can be incomplete because:

- The bind identity lost read access to an OU.
- A directory node failed or a referral went unhandled.
- The server truncated results due to a limit.
- Paging timed out before finishing a page.
- Replication state differed across nodes.
- The Search filter on `objectClass`/attributes excluded entries unexpectedly.

Thus, **absence from results does not prove deletion**. For replicas driving authorization, enforce a fail-safe policy when source health is uncertain instead of letting stale permissions persist indefinitely.

## 13. When Should You Use LDAP Sync/DirSync/Changelog Instead of `modifyTimestamp`?

Dedicated mechanisms provide server-side **change state** or cursors and are usually far more suitable when detecting deletes, handling renames, or running continuous synchronization.

| Mechanism | Meaning | What to Verify |
| --- | --- | --- |
| `modifyTimestamp` polling | Scans existing entries matching create/modify timestamps | Lacks delete events, history, and cursor; needs overlap & reconciliation |
| **RFC 4533 LDAP Content Synchronization** | Sync Request/State/Done controls, `syncCookie`, add/modify/delete/present states | Server support, scope, cookies, and refresh requirements |
| **Server Changelog / Retro Changelog** | Retains partial change history when configured | Schema, retention, ordering, access rights, replayability |
| **Microsoft AD DirSync** | AD-specific change mechanism using cookies/controls | Permissions, partitions, schema, AD delete/tombstone constraints |
| **IAM / SCIM / event feed** | Business event source with purpose-built IDs/cursors | Reliability, SLA, idempotency, policy, and data scope |
| **Periodic full reconciliation** | Compares current-state snapshots | Cost, completeness, absence verification |

Under RFC 4533, LDAP Content Synchronization supports states such as `add`, `modify`, `delete`, and `present`, plus a cookie to resume sync sessions. This is **a separate protocol mechanism**, not a feature synthesized from `modifyTimestamp` alone.

### 13.1. Sync Cookies Differ from Timestamps

- **Timestamps** denote a point in time; the client must infer which records changed past that point.
- **Sync cookies** are state tokens issued by the server for the sync protocol—typically **opaque** with semantics specific to the server/partition.
- When a cookie becomes invalid or the server requests a refresh, the client must **refresh its state** per the specification; never manually advance a timestamp and ignore the error.
- Never substitute an RFC 2696 Paged Results cookie for an RFC 4533 sync cookie; they are **two completely different controls**.

### 13.2. Inspect `supportedControl` Before Choosing an Architecture

RootDSE advertises controls supported by the server:

~~~bash
ldapsearch -LLL -x \
  -H ldaps://ldap.example.org:636 \
  -b "" -s base "(objectClass=*)" supportedControl
~~~

The RFC 4533 Sync Request Control OID is `1.3.6.1.4.1.4203.1.9.1.1`. However, seeing that OID in `supportedControl` **does not prove** your service account has permission to use it, that the server retains history long enough, or that cookies survive failover. Validate using real connections, permissions, and topology tests.

## 14. Testing Scenarios That Are Easy to Miss

A solid test suite should **interact with a real embedded/containerized directory** rather than only mocking repositories.

| Test Case | Initial State | Action | Expected Result |
| --- | --- | --- | --- |
| Simple update | Alice exists | Modify `mail` | Poll returns current entry and updates replica |
| New entry | Carol absent | Add Carol | Job catches Carol even if `modifyTimestamp` differs from `createTimestamp` on Add |
| Timestamp collision | Alice & Bob share timestamp | Modify both within same second | `>=` + idempotency processes both |
| Rapid consecutive edits | Alice changes `mail` twice | Poll after edits | Captures final state; **do not** expect both intermediate events |
| Delete | Bob already synced | Delete Bob | Timestamp poll misses directly; reconciliation/change feed must handle |
| Rename within scope | Alice changes RDN | ModifyDN | Updates DN via stable ID without creating a duplicate |
| Move out of scope | Alice moves to another OU | ModifyDN | Scan of `ou=people` omits Alice; handle scope exit |
| Group membership | Reviewers contains Alice | Add Bob to `uniqueMember` | Polling people alone is insufficient; must poll/sync groups |
| Replica lag | Node A edited, node B stale | Poll B, then replicate | Update is not lost because checkpoint jumped past timestamp |
| Search size limit | More entries than cap | Limit results | Batch must not be marked complete |
| Paging interrupted | Cookie/mid-page error | Timeout/restart | Checkpoint does not advance to a partial state |
| ACL reduced | Job loses read on an OU | Rescan | Does not assume entire OU was deleted |
| Clock skew | Client/server clocks differ | Poll with upper fence | Guarantees hold only per tested policy with monitoring |
| Failover | Switch from LDAP A to B | Continue polling | Detects drift and supports refresh/reconciliation |

### 14.1. Testing the `>=` Boundary

Suppose your test fixture/directory lets you observe two entries sharing the same `modifyTimestamp` at second resolution. Verify:

~~~text
Checkpoint = 20261126090000Z
Query      = (modifyTimestamp>=20261126090000Z)

Must return:
  uid=alice, modifyTimestamp=20261126090000Z
  uid=bob,   modifyTimestamp=20261126090000Z
~~~

If the server assigns timestamps itself and tests cannot set arbitrary operational values, perform Modifications close together and inspect actual timestamps, or separate **checkpoint-algorithm unit tests** from **server integration tests**. Never expect clients to write `modifyTimestamp` directly, as it is `NO-USER-MODIFICATION`.

### 14.2. Simulating Replication Boundaries in Tests

For unit testing your polling strategy, simulate:

~~~text
Committed checkpoint: 10:00
Replica has not yet received Alice's change at 09:58
Poll at 10:10 starting from checkpoint-overlap=09:55
Replica receives Alice before the next poll
Next poll starting from new-checkpoint-overlap=10:03
~~~

If Alice only arrives on the replica at 10:12 with `modifyTimestamp=09:58`, polling **still misses her**. This proves a 5-minute overlap merely **reduces** risk and cannot offer an absolute guarantee if replication lags too far behind.

When strict accuracy is mandatory, choose a mechanism with server-side sync state/cursors or strong reconciliation aligned with business needs.

### 14.3. Testing Downstream Error Handling

Even when LDAP returns complete results, writing to a database or queue can fail:

1. Simulate a database failure right after writing a subset of candidates.
2. Verify **the checkpoint did not advance**.
3. Re-run the batch with the same time window.
4. Prove upserts create no duplicate users or spurious notifications.
5. Check logs/alerts and bounded retry counts.

Never log full LDAP entry payloads, bind passwords, or raw cookies for debugging; log only metadata permitted by operational policy.

## 15. Observability and Alerting in Production

A good sync job must know **how much it read and whether it read enough**.

Useful metrics:

- `last_successful_checkpoint` and elapsed time since last commit.
- `poll_started_at`, `poll_finished_at`, `batch_duration`.
- Entries read, entries upserted, and entries skipped by the upper fence.
- Page count, paging errors, server size/time limits, referrals, and ACL errors.
- Rate of entries missing `createTimestamp`/`modifyTimestamp` or stable ID.
- Observed change propagation latency across nodes and deviation from SLO.
- Reconciliation diff count and "suspected deleted" ratio.
- Failovers, retries, certificate/bind errors, and LDAP source health status.

If the job encounters any of the following, **stop advancing the checkpoint and raise an alert**:

- Unable to read all pages or results were truncated.
- Timestamp parser rejects values per verified schema.
- Sudden sharp drop in entry count caused by ACL/endpoint issues.
- Replica lag exceeds configured safety bounds.
- Unvalidated changes to topology, base DN, or permissions.
- Unable to durably commit downstream results.

## 16. Security and Access Control for the Sync Job

- Use **LDAPS or StartTLS** with certificate validation; never send bind passwords in cleartext LDAP over untrusted networks.
- Service account needs only **search/read** rights on required OUs and attributes; avoid granting write/admin privileges merely because the job needs `modifyTimestamp`.
- Operational attributes like `modifyTimestamp`, `createTimestamp`, and `entryUUID` may require explicit read ACLs.
- Sync only strictly necessary personal data: `uid`, `cn`, `mail`, or groups as needed; never pull `userPassword`, photos, or certificates by default.
- Use `LdapQueryBuilder` or Spring LDAP `Filter` classes to escape assertion values; never concatenate raw input into filters.
- If the replica serves **authorization**, establish fail-safe policies, TTLs, and revocation rules when sync fails; never let stale privileges endure indefinitely.
- Protect checkpoints/cookies and operational logs with appropriate access controls; these values can expose directory structure or infrastructure state.
- Testing deletes, moves, and group changes must run against an **LDAP test directory**, never against production with admin credentials.

## 17. Self-Check Questions

1. Why is `modifyTimestamp` neither an event ID nor a change sequence number?
2. Under RFC 4512, is `modifyTimestamp` a user attribute or an operational attribute? When is it returned?
3. Why might a new entry need to be detected via `createTimestamp`?
4. In LDAP filters, why is `>=` typically used instead of `>`? How does this affect checkpointing?
5. When Alice and Bob share the same timestamp, whom might a naive second-resolution watermark job miss?
6. When Alice's entry is deleted, why doesn't `(modifyTimestamp>=X)` return a delete event on its own?
7. When Alice moves from `ou=people` to `ou=contractors`, why does DN-based synchronization risk duplicating or losing her?
8. Which entry is updated when Bob is added to `uniqueMember`? Is a job scanning only people entries sufficient?
9. Why can two `mail` edits within the same minute produce only a single observable state?
10. Describe the scenario where replica B receives a change late with a timestamp older than the saved checkpoint.
11. What do an overlap window and settle lag help with? Why can't they guarantee 100% accuracy?
12. Why must `countLimit(500)` never be used to conclude "everything is synced" when a query returns 500 entries?
13. Why is a Simple Paged Results cookie not equivalent to an RFC 4533 sync cookie?
14. When should you use LDAP Content Synchronization or a vendor changelog instead of timestamp polling?
15. Why must a checkpoint only be committed after the entire batch and downstream writes succeed?
16. If a full scan misses an OU due to an ACL change, why shouldn't corresponding local records be deleted immediately?
17. When a directory provides `entryUUID`/`objectGUID`, how does using it improve rename handling? What limitations remain?
18. How should an application caching group memberships for admin access react if LDAP temporarily goes down?
19. Propose a test distinguishing a valid zero-change result from a Search that failed due to size/time limits.
20. If you must retain a history of **every attribute change**, why can't you rely solely on `modifyTimestamp` and polling?

## 18. Summary

**`modifyTimestamp` reports the last modification time of an existing LDAP entry**, provided the server maintains it and grants access. It does **not** tell you which entries were deleted, does not store modification history, does not automatically surface side effects on related entries, and does not guarantee a global change order across replicas.

For incremental sync in Spring Data LDAP, you can use `LdapTemplate` with `>=` filters on `createTimestamp`/`modifyTimestamp` to find **change candidates**, but only alongside **complete result reading, durable checkpoints, idempotency, overlap windows, error handling, and full reconciliation**. These measures improve state convergence—they **do not** turn timestamp polling into an exact change feed.

If business requirements demand consistent delete/rename detection, continuous processing, or full operation history, evaluate **LDAP Content Synchronization (RFC 4533)**, server DirSync/changelogs, or an event source designed for that purpose. Sound design starts by clearly establishing the guarantees your LDAP data and sync mechanism genuinely provide.

### References

- [RFC 4512 — LDAP Directory Information Models: operational attributes](https://www.rfc-editor.org/rfc/rfc4512).
- [RFC 4517 — LDAP Syntaxes and Matching Rules: Generalized Time](https://www.rfc-editor.org/rfc/rfc4517).
- [RFC 4511 — LDAPv3 Protocol: Search and controls](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533).
- [RFC 2696 — Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
- [RFC 4530 — entryUUID LDAP Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530).
- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP Reference — Basic Usage](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
