# Handling Eventual Consistency and External Changes

## 1. A Valid LDAP Change Still Shows Stale Data in the Application

Suppose an enterprise manages employees in LDAP and uses a Spring Boot application to manage workspaces. The system includes an LDAP directory with a replica, a profile cache, and a database holding an employee projection.

At 10:00, an administrator uses an external IdM tool outside the application to change employee Lan's email from **lan-old@example.org** to **lan@example.org**. The LDAP server accepts the operation. However:

- The replica that the application reads from has not yet received the change.
- The Spring Boot cache still holds the old email.
- The sync job has not reached this record yet, so PostgreSQL is not updated either.
- The user opens the profile page at 10:01 and still sees the old address.

Nothing is necessarily broken in that scenario. The systems are simply **observing the same change at different times**. This is an example of **eventual consistency**: if updates stop occurring and all propagation, refresh, and reconciliation mechanisms keep working, copies will eventually converge toward the state published by the authoritative source.

Yet **eventual consistency does not mean tolerating unbounded staleness**. Designers must specify each data category, allowed lag, how external changes are detected, and how sensitive operations are protected when fresh state cannot be verified.

In the **Application Design** chapter of **Spring LDAP**, this lesson focuses on consistency boundaries when working with **DNs, schemas, filters, and entries** via **ContextSource**, **LdapTemplate**, **LdapClient**, or ODM. Examples use Java 17 and OpenLDAP; deployment rules must be adapted to your real topology and schema.

## 2. Distinguishing Layers That Can Hold Stale State

~~~mermaid
flowchart LR
    ADMIN["IdM / external administrator"]
    PRIMARY[("LDAP primary writer")]
    REPLICA[("LDAP replica")]
    READER["Spring LDAP adapter"]
    CACHE["Profile cache"]
    SYNC["Sync / reconciliation"]
    DB[("Application projection DB")]
    USE["Use case / REST"]

    ADMIN --> PRIMARY
    PRIMARY -. "replication" .-> REPLICA
    REPLICA --> READER
    READER --> CACHE
    READER --> SYNC --> DB
    CACHE --> USE
    DB --> USE
~~~

| Boundary | Where Data Can Be Stale | Common Refresh Mechanisms |
| --- | --- | --- |
| **LDAP write → replica** | Directory replica has not applied the write yet | Server replication; lag monitoring and endpoint selection |
| **LDAP → application cache** | **cn/mail** lookup results still within TTL | Expire-after-write, invalidation, re-read |
| **LDAP → SQL projection** | Sync batch, event, or checkpoint not yet processed | Incremental feed, polling, reconciliation |
| **Projection → session/token** | Session holds permissions computed at an earlier time | Revalidation rules, session/token revocation, or short sessions |
| **Application → external tools** | App-written changes not yet visible to other systems | Verification mechanisms, event emission, and propagation SLAs |

An SQL transaction guarantees consistency within the application's database, but **does not automatically encompass LDAP, LDAP replicas, caches, or message brokers**. Modifying a single LDAP entry may be executed atomically by the server within that entry's scope, yet no automatic transaction spans all of these systems.

**Key design point:** if a use case reads from a projection, it reads *previously observed data*, not necessarily the directory's current state.

## 3. Identifying the Primary Data Source and Authorized Writers

Build a **data ownership map** before deciding on bidirectional synchronization. For example:

| Field / Rule | Authoritative Write Source | What the Application May Do |
| --- | --- | --- |
| **uid**, entry identifier, account status | LDAP / IdM | Read, reference, reflect status |
| **cn**, **mail** under HR policy | HR/IdM → LDAP | Display and cache within freshness bounds |
| Organizational LDAP groups | LDAP / IdM | Read as policy facts according to the specific schema |
| **OWNER/EDITOR/VIEWER** in workspaces | Business application | Update internally via app aggregates and transactions |
| Operational action history | Application / audit system | Retain per retention policy; never cascade-delete when LDAP drops an entry |

If IdM owns **mail** yet the application still allows editing email, there must be a write command through an authorized port or a workflow submitting a request to IdM. **Never update an SQL copy and assume it will always sync back to LDAP.**

When two systems are both permitted to write an attribute, define a conflict policy:

1. Which system holds ultimate authority?
2. Can we check an expected value/version before writing?
3. Can events arrive duplicated or out of order?
4. How do we prevent an app-originated change from looping back to the app as a new write command?
5. When reconciliation cannot resolve a conflict, is the record flagged for manual review?

A "last write wins" rule is often wrong if event arrival order differs from source modification order.

## 4. Freshness Is a Per-Use-Case Contract

Instead of simply saying "the system is eventually consistent," define the **maximum allowed staleness** for each behavior:

| Use Case | Illustrative Freshness Contract | When Unmet |
| --- | --- | --- |
| Display employee name | May lag up to 5 minutes | Show cached data or a refreshing indicator |
| Display contact email | May lag up to 1 minute per ops policy | Reload source; avoid using stale email for critical actions |
| Invite a new member to a workspace | Must verify account ID at a sufficiently trusted source | Defer or return a temporary error |
| Check confidential document read access | Revocation must take effect within security SLA | Deny when unable to verify per policy |
| Password authentication | Use current bind/IdP mechanism | Never use a profile cache as authentication evidence |
| Generate group statistics report | May use a periodic snapshot | Publish the snapshot timestamp |

The durations in the table are **examples**, not universal recommendations. If the system requires revoking permissions within 30 seconds while a replica can lag by 2 minutes, a 30-second cache TTL will not solve the problem.

A latency budget to consider:

~~~text
Data staleness at point of use can be affected by:
  Update lag from the field-owning system into LDAP
  + LDAP replication lag to the read endpoint
  + Sync job/queue lag into the projection
  + Lifetime of data in cache/sessions
~~~

This model is for **budget allocation and measurement**, not an exact sum if stages run concurrently. Notably, dropped events, stalled jobs, or prolonged ACL errors can keep data from **ever converging**; alerting and reconciliation are mandatory.

## 5. Immutable Identifiers, DNs, and Entry Locations Are Different Things

A person may move from:

~~~text
uid=lan,ou=engineering,dc=example,dc=org
~~~

to:

~~~text
uid=lan,ou=operations,dc=example,dc=org
~~~

The DN changes, while the source identity remains the same entry if the directory preserves its ID. **Never use a DN, email, or login name as an immutable identifier by default.** Many OpenLDAP servers provide **entryUUID**; Active Directory typically uses **objectGUID** (binary data). Verify the schema, attribute readability, and stability for your specific server.

~~~java
// domain/DirectorySubject.java
package com.example.identity.domain;

import java.util.Objects;

public record DirectorySubject(String sourceId, String entryId) {
    public DirectorySubject {
        Objects.requireNonNull(sourceId, "sourceId");
        Objects.requireNonNull(entryId, "entryId");
        if (sourceId.isBlank() || entryId.isBlank()) {
            throw new IllegalArgumentException("Invalid directory subject");
        }
    }
}
~~~

In the target database, a unique constraint on **(source_id, entry_id)** preserves identity links across renames and moves. **currentDn**, **login**, **displayName**, and **email** are mutable attributes, not historical reference keys.

If an entry is deleted and recreated with the same login, or moved to another directory, the ID may change. Never automatically merge two entries into one person solely because they share an email; use an authorized migration and reconciliation procedure.

## 6. Data Model Carrying Observation Metadata

A projection storing only the **current email** without knowing when and where it was observed makes it hard to tell fresh data from stale data. Where freshness must be evaluated, store **observedAt** and version metadata *if the source genuinely provides one*.

~~~java
// application/DirectorySnapshot.java
package com.example.identity.application;

import com.example.identity.domain.DirectorySubject;
import java.time.Instant;

public record DirectorySnapshot(
        DirectorySubject subject,
        String login,
        String displayName,
        String email,
        String sourceRevision,
        Instant observedAt
) {}
~~~

Distinguish:

- **sourceRevision:** a version/change token if the **LDAP server or feed genuinely supplies one**. The value may be an opaque token; never use lexicographical comparison to conclude which is newer.
- **observedAt:** when the application observed the entry. It reflects read time, **not when the data was modified in LDAP**.
- **lastSyncedAt:** when the projection successfully committed in SQL. Distinct from when the attribute changed at the source.
- **currentDn:** if needed for entry operations, store it as adapter/infrastructure-projection metadata; DNs can change after a rename/move and need not appear in business ports.
- **projectionState:** an application-managed state such as CURRENT, STALE, or NEEDS_RECONCILIATION; never masquerade as LDAP account status.

The operational attribute **modifyTimestamp** helps record change metadata if supported by the server and readable by the principal. However, this timestamp **does not guarantee global ordering**, does not solve all replication cases, and cannot represent deleted entries. Do not treat it as a compare-and-swap mechanism or global watermark unless the server guarantees it.

## 7. Port for Reading Currently Observable State

Example using a **DirectoryCurrentReader** independent of Spring LDAP. The port is defined around durable identities, avoiding forcing the domain to build filters or DNs:

~~~java
// application/DirectoryCurrentReader.java
package com.example.identity.application;

import com.example.identity.domain.DirectorySubject;
import java.util.Optional;

public interface DirectoryCurrentReader {
    Optional<DirectorySnapshot> findBySubject(DirectorySubject subject);
}
~~~

**Optional.empty()** means only **no matching entry within the completed query scope**. It does not assert that the account was deleted across every directory branch or that the system is authorized to disable it. If the server times out, bind lacks permissions, the search base is wrong, or mapping misses required attributes, the adapter must raise a dedicated infrastructure/data error—never an empty Optional.

For applications with multiple directories, **sourceId** must resolve to a valid ContextSource/reader. Never allow users to pass arbitrary LDAP URLs, raw filters, or DNs to widen the lookup scope.

## 8. Reading Data with LdapTemplate in the Adapter Layer

The OpenLDAP example below looks up a subject by **entryUUID** within **ou=people**. This is an **assumption about schema and search scope**; verify whether the server supports equality searches on that attribute, returns operational attributes, and whether entries can move outside that scope.

~~~java
// infrastructure/ldap/SpringLdapCurrentReader.java
package com.example.identity.infrastructure.ldap;

import com.example.identity.application.DirectoryCurrentReader;
import com.example.identity.application.DirectorySnapshot;
import com.example.identity.domain.DirectorySubject;
import java.time.Clock;
import java.time.Instant;
import java.util.List;
import java.util.Optional;
import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.LdapQueryBuilder;
import org.springframework.stereotype.Repository;

@Repository
public final class SpringLdapCurrentReader
        implements DirectoryCurrentReader {

    private final LdapTemplate ldap;
    private final Clock clock;

    public SpringLdapCurrentReader(LdapTemplate ldap, Clock clock) {
        this.ldap = ldap;
        this.clock = clock;
    }

    @Override
    public Optional<DirectorySnapshot> findBySubject(
            DirectorySubject subject) {
        if (!"corp-openldap".equals(subject.sourceId())) {
            throw new IllegalArgumentException("Unsupported directory source");
        }

        LdapQuery query = LdapQueryBuilder.query()
                .base("ou=people")
                .attributes("entryUUID", "uid", "cn",
                            "mail", "modifyTimestamp")
                .where("entryUUID").is(subject.entryId());

        List<DirectorySnapshot> rows = ldap.search(
                query,
                (ContextMapper<DirectorySnapshot>) context -> {
                    DirContextOperations entry =
                            (DirContextOperations) context;
                    String id = required(entry, "entryUUID");
                    String login = required(entry, "uid");
                    Instant observedAt = clock.instant();

                    return new DirectorySnapshot(
                            new DirectorySubject("corp-openldap", id),
                            login,
                            entry.getStringAttribute("cn"),
                            entry.getStringAttribute("mail"),
                            entry.getStringAttribute("modifyTimestamp"),
                            observedAt);
                });

        if (rows.size() > 1) {
            throw new IllegalStateException(
                    "Directory returned multiple entries for a single stable ID");
        }
        return rows.stream().findFirst();
    }

    private static String required(
            DirContextOperations entry, String attribute) {
        String value = entry.getStringAttribute(attribute);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException(
                    "Missing required attribute: " + attribute);
        }
        return value;
    }
}
~~~

In this illustrative configuration, **ContextSource.base = dc=example,dc=org**, so **base("ou=people")** is relative. If an entry can move to another subtree, this query will miss it; you need a broader search scope permitted by ACLs or a change feed that updates entry locations. Never infer DELETE solely from an empty result inside a narrow branch.

The example uses an application-configured **Clock** bean (Spring Boot does not auto-register a Clock bean for every project):

~~~java
// In an application @Configuration class:
@org.springframework.context.annotation.Bean
java.time.Clock directoryClock() {
    return java.time.Clock.systemUTC();
}
~~~

**LdapQueryBuilder** escapes filter values; when building DNs from dynamic components, use **LdapNameBuilder**. Never concatenate filter strings or split DNs on commas. For Active Directory, change the mapper to binary **objectGUID** and write queries suited to AD capabilities; do not copy the OpenLDAP code mechanically.

This example focuses on the observation contract and omits exception mapping. In production, **org.springframework.ldap** and JNDI exceptions must be translated in the adapter into application exceptions like **DirectoryUnavailable**, **DirectoryAccessDenied**, or **DirectoryInvalidData**.

## 9. Application Service Reconciling Each Subject

A refresh task can read the latest state and update only directory-owned fields through a **DirectoryProjectionWriter** port:

~~~java
// application/DirectoryProjectionWriter.java
package com.example.identity.application;

public interface DirectoryProjectionWriter {
    void observe(DirectorySnapshot snapshot);
}
~~~

~~~java
// application/DirectoryProfileRefresh.java
package com.example.identity.application;

import com.example.identity.domain.DirectorySubject;
import org.springframework.stereotype.Service;

@Service
public final class DirectoryProfileRefresh {
    public enum Outcome { OBSERVED, NOT_FOUND_IN_SCOPE }

    private final DirectoryCurrentReader current;
    private final DirectoryProjectionWriter projection;

    public DirectoryProfileRefresh(
            DirectoryCurrentReader current,
            DirectoryProjectionWriter projection) {
        this.current = current;
        this.projection = projection;
    }

    public Outcome refresh(DirectorySubject subject) {
        return current.findBySubject(subject)
                .map(snapshot -> {
                    projection.observe(snapshot);
                    return Outcome.OBSERVED;
                })
                .orElse(Outcome.NOT_FOUND_IN_SCOPE);
    }
}
~~~

**DirectoryProjectionWriter** is implemented by an SQL/JPA adapter. This adapter must upsert by **(sourceId, entryId)** and **write only directory-owned fields**. Never overwrite workspace roles, personal settings, action counts, or audit history owned by the application.

**NOT_FOUND_IN_SCOPE is not a delete command.** An entry might have just moved OUs, a replica might be lagging, or search permissions might have changed. Deletion/deactivation requires an authoritative event or a full reconciliation process with dedicated safety thresholds.

This snippet only demonstrates the data boundary; if multiple workers observe from different replicas concurrently, **reading and writing SQL in arrival order can regress data to an older version**. To control this, the projection must compare source-guaranteed versions, serialize processing per subject, or re-verify against an authoritative source before overwriting.

## 10. Detecting Changes Made by External Tools

An application that invalidates its cache only when **the app itself** performs a modify will miss edits from IdM, ops scripts, or an LDAP console. There are three strategy groups:

| Mechanism | Advantages | Limitations / Conditions |
| --- | --- | --- |
| **Change notification / incremental feed** | Low latency when supported by source | Controls and cookies depend on server, ACLs, retention, and failover |
| **Polling with a watermark** | Easy starting point for small workloads | Timestamp granularity limits, replication lag, and deletions are hard to get right |
| **Periodic full reconciliation** | Recovers dropped events and detects drift | Resource-intensive; requires paging and false-delete guardrails |

**RFC 4533 LDAP Content Synchronization** may be supported on some OpenLDAP servers; Active Directory **DirSync** is a different mechanism. Never assume every LDAP server exposes a uniform change feed. Use an LDAP control only after the adapter verifies server support, cookie semantics, resume mechanics, and replica affinity.

When forced to poll by **modifyTimestamp**, understand the caveats: resolution may be coarse, multiple writes can share the same timestamp, deleted entries vanish from queries, and a naive watermark can skip changes under replication lag. An *overlap window* and idempotent upserts reduce risk, yet full reconciliation is still needed and this mechanism must not be advertised as true CDC.

Events can arrive duplicated, lost, or out of order. If the source provides reliably ordered per-subject revisions, use them to ignore stale events. Otherwise, treat an event as a signal **to re-read current state**, rather than blindly applying stale event payloads as new writes.

## 11. Handling External Changes While a Cache Is Active

Suppose the application caches email for 5 minutes. An IdM tool changes the email in LDAP, yet the application does not know to invalidate. Until the TTL expires, requests may read the old email.

Options include:

- **Expire-after-write:** set an absolute lifetime per cache entry, never extending it just because users keep reading it.
- **Event invalidation:** upon receiving a trusted change notification, evict keys by subject and secondary indexes such as login/email.
- **Periodic refresh:** refresh high-priority subjects on a load-bounded schedule.
- **Per-use-case cache bypass:** sensitive operations call a reader with stricter freshness instead of reusing the profile cache.
- **Conditional stale-if-error:** permit only for low-risk display data, paired with timestamps and maximum stale age limits.

**Negative caches** (not-found results) can also go stale immediately when a new account is created. Keep negative TTLs short and invalidate after provisioning whenever events can be trusted.

An important race condition: Request A begins loading a stale version from an LDAP replica; Event B signals an update and invalidates the cache; Request A finishes late and can reintroduce the stale entry. One-shot invalidation **does not by itself enforce ordering**. Where stronger guarantees are needed, maintain a per-subject version/epoch, reject late loads from an older epoch, and test interleaved load–invalidate sequences.

In multi-instance applications, invalidating one node's cache does not clear other nodes. You need a broadcast mechanism, a suitable shared cache, or short defensive TTLs. Even distributed caches still require freshness policies and personal-data protection.

## 12. Read-Your-Writes: What Does the App See Right After Writing?

A use case writes **mail=lan@example.org** to the LDAP writer, then immediately reads back from an LDAP replica. The replica may still return the old email even though the server write succeeded.

~~~mermaid
sequenceDiagram
    participant User as User
    participant App as Application
    participant Writer as LDAP writer
    participant Replica as LDAP replica
    participant Cache as Cache/projection

    User->>App: Change email to new address
    App->>Writer: modifyAttributes(mail=new)
    Writer-->>App: Success
    App->>Replica: lookup immediately after write
    Replica-->>App: mail=old (not yet replicated)
    App->>Cache: Writing from stale read regresses UI state
~~~

Establish the contract explicitly:

1. **Acknowledgement:** the write server confirmed the command; the app can return "change accepted" along with sync status if other read paths still lag.
2. **Read-your-writes:** if the caller genuinely needs to see the new version immediately, route to a sufficiently consistent reader, or use the server-confirmed write data within the immediate interaction scope without mistaking it for global replica state.
3. **Verification:** for critical operations, verify against an authoritative read source using the stable ID and expected conditions; never treat one stale replica read as proof that the modify failed.
4. **Unknown outcome:** if the write times out, the server may have committed the change before dropping the response. Do not blindly retry. Re-read from an appropriate source; if still indeterminate, record a state pending reconciliation.

Even after receiving success, an external administrator might edit the email again immediately afterward. If a use case must guarantee the email will not be overwritten, design explicit ownership policies and concurrent-update controls.

## 13. Conflicts Between Application Changes and External Changes

Consider this sequence:

| Time | Actor | Action |
| --- | --- | --- |
| T0 | Application | Reads **mail=a@example.org** |
| T1 | Administrator | Changes it to **mail=b@example.org** |
| T2 | Application | Based on stale data, writes **mail=c@example.org** |
| T3 | Sync job | Receives delayed event saying email is b |

If the application writes at T2 without conflict checks, the administrator's T1 change can be lost. If the sync job applies the T3 event after T2 based purely on arrival time, the projection can revert to b.

Ways to handle this:

- **Single authoritative writer:** if IdM owns email, the application only submits change requests to IdM instead of writing LDAP directly.
- **Expected value/version:** conditional commands based on expected state; read-before-write alone is not atomic under races.
- **LDAP assertion control (RFC 4528)** if supported by server and library: the condition is evaluated atomically on the server during modify. Test your server version, assertion-failure exceptions, and actual ACL/semantics.
- **Per-subject serialized operations** in the application: reduces races among app workers, though it cannot lock out external tools editing LDAP directly.
- **Version-aware projection:** apply events only when the source provides guaranteed ordered revisions, or re-read current state when events serve solely as notifications.
- **Manual conflict resolution:** for legally or security-sensitive fields, route to a reconciliation queue when evidence is insufficient to pick a winner automatically.

Do not use **modifyTimestamp** as a compare-and-swap token unless the server provides an atomic conditional protocol for it. Never pick "highest timestamp wins" across clocks without shared trust.

## 14. External Deletions, Account Locks, and OU Moves

An external change can mean something very different from an attribute update:

| Event | Risk When Viewed Through a Stale Cache/Replica | Appropriate Policy |
| --- | --- | --- |
| **RENAME / MOVE OU** | Old DN disappears, mistaken for user deletion | Keep stable ID; update location when entry is found |
| **DISABLE/LOCK** | App still permits old permissions | Dedicated freshness and access-revocation workflow |
| **DELETE entry** | Projection stays alive, old sessions remain valid | Tombstone/deprovision per authoritative source |
| **DELETE then CREATE with same login** | New person mistakenly merged into old person's history | Distinguish using stable ID |
| **Group change** | Stale group cache keeps granting access | Invalidate/revalidate per permission SLA |
| **Search misses entry due to ACL/replica fault** | Mass accidental deprovisioning | Separate absence, unavailable, permission, and schema errors |

**Never mark an account deleted from a single empty lookup.** When reconciling via full scan, verify **all pages were read completely**, with the same search scope/filter and zero size-limit or ACL errors; enforce guardrails before large-scale changes. With sources supporting reliable tombstones or change feeds, follow the source's deletion semantics rather than guessing from missing data.

When an account is disabled, workspace data and audit logs may still need to be retained per retention schedules. Revoking access and deleting personal data are **two distinct decisions**.

## 15. Authorization Is a Consistency-Sensitive Case

Attributes like **member/memberOf**, account-lock flags, and group memberships may govern access control. LDAP servers represent groups through varying schemas; **memberOf** is not present on every server, and nested groups are not automatically expanded by every search.

If permissions must be revoked within 30 seconds:

1. Identify which source knows about the revocation first (IdM, LDAP writer, authorization server).
2. Measure replication lag to the reader your app queries; if it exceeds the SLA, change the read/authorization architecture.
3. Check how long sessions/tokens live and whether revocation mechanisms exist.
4. Put strict bounds on dedicated entitlement caches; never share a 5-minute profile cache for security decisions.
5. When unable to verify, follow a fail-closed policy or explicit security rule; never assume the user still holds access.

**A 30-second TTL on a projection cannot fix a 2-minute replica lag.** Freshness must be evaluated end-to-end across the whole system, not just the cache layer.

## 16. Fault Tolerance and Operations When LDAP Is Unavailable

LDAP connections are typically configured via **ContextSource**. Spring Boot example:

~~~yaml
spring:
  ldap:
    urls:
      - ldaps://ldap.example.org:636
    base: dc=example,dc=org
    username: ${LDAP_BIND_DN}
    password: ${LDAP_BIND_PASSWORD}
~~~

Ensure:

- **LDAPS** or **StartTLS** operates with a valid truststore, certificates, and hostname verification; never disable TLS verification to work around incidents.
- Read accounts hold minimal ACLs; write accounts have separate scoped permissions when needed. Never store credentials in code, logs, or message payloads.
- **Connect/read timeouts**, search scopes, size limits, paging, and referrals are configured appropriately for the server.
- **Pooling** is compatible with TLS/StartTLS and connection bind state; never improperly reuse a connection authenticated under another principal.
- The adapter translates **javax.naming.NamingException** and **org.springframework.ldap** exceptions into meaningful application errors. **Never return Optional.empty() when LDAP times out or bind fails.**
- Retries use backoff and attempt limits. For timed-out modifies, verify state before deciding to retry.

Policy when the directory fails:

| Operation Type | Design Recommendation |
| --- | --- |
| Displaying historical profiles | May use stale cache within published limits |
| Creating accounts or writing attributes | Return temporary unavailability or unverified state; avoid duplicate writes |
| Projection synchronization | Preserve checkpoint, alert on lag, bounded retries |
| Sensitive authorization decisions | Follow established security policy; never grant access from stale data |
| User authentication | Use proper bind/IdP; never cache passwords or auth outcomes like profiles |

**LDAP authentication bind** can affect failure counters and account-lockout policies. Never aggressively retry password binds, and never confuse them with **LdapTemplate.bind** used for creating entries.

## 17. Reconciliation and Convergence Monitoring

A change feed can stall, cookies can expire, events can drop, or schemas can change. Therefore **eventual consistency** requires a **periodic reconciliation** path.

Suggested workflow:

1. Select the search scope and directory-owned attributes; verify permissions and read server.
2. Scan using rate-limited paging/batching; never load a massive directory into memory at once.
3. Map entries by **sourceId + stableId**, recording observed state and source/version if available.
4. Compare the projection against the **completely read** source state. Flag discrepancies for repair.
5. Before proposing bulk deletions, trigger guardrails and check for ACL, scan-scope, or replication faults.
6. Update checkpoints **after** the target applies changes, ensuring idempotent replay.
7. Measure outcomes and alert whenever actual lag exceeds the freshness SLA.

Key metrics:

| Metric | Meaning |
| --- | --- |
| **Last successful observation** | When a subject was last successfully read |
| **Sync lag / checkpoint age** | How far behind the projection is relative to observed source |
| **Cache age / stale-read count** | Frequency of stale reads and data age distribution |
| **Replication lag** | Delay between writer and replica if exposed by the server |
| **Unknown-outcome command count** | Write commands still unverified after timeouts |
| **Conflict / invalidation delay** | Conflict counts and invalidation propagation time across nodes |
| **Reconciliation mismatch count** | Projections differing from source after a valid full scan |
| **False-deprovision guardrail activation** | Anomalies caught before bulk locks/deletions |

Avoid using **login, email, or DN** as metric labels due to cardinality and personal-data leakage. Record source ID, operation, error code, correlation ID, and sensitive diagnostics only in access-controlled logs.

## 18. Testing Strategy for Eventual Consistency

### 18.1. Use Case and Projection Unit Tests

Stub **DirectoryCurrentReader** per invocation: return email A, then email B, or throw **UNAVAILABLE**. Verify:

- Only directory-owned fields are updated; workspace roles in SQL remain untouched.
- A refresh returning **NOT_FOUND_IN_SCOPE** does not delete the account.
- Timeouts are never turned into "entry deleted."
- Two workers updating the same subject do not overwrite a newer version when reliable revisions exist.
- Duplicate or late events do not create duplicate rows.
- Caches invalidate properly on change; slow in-flight loads respect race-handling policies.

### 18.2. Integration Tests with a Suitable Directory

| Scenario | What to Verify |
| --- | --- |
| External admin edits **mail** | Projection picks up the change via feed/TTL/reconciliation |
| **DN/OU** changes while stable ID stays | Business links remain intact |
| LDAP replica returns stale data right after modify | Read-your-writes follows defined policy |
| **entryUUID** missing or unreadable | Mapping/ACL error; never fabricates an ID from DN |
| Two sources edit email concurrently | Conflict policy prevents unintended overwrites |
| Entry deleted, replica still sees it | Does not rush to deprovision before reliable evidence |
| Full scan times out mid-paging | Never treats missing remainder as DELETE |
| Group membership revoked | Authorization meets SLA or denies when unable to verify |
| LDAP timeout, bad credentials, TLS error | Errors classified; never turned into Optional.empty |
| Search with special characters in filter | Query builder escapes safely |

An embedded LDAP server may suffice to test mappers, yet testing **replication, RFC 4533, AD DirSync, assertion controls, or failover** must run against servers supporting real mechanics. Never extrapolate production semantics from mocks or overly simple test servers.

### 18.3. Timeline Failure Injection

Simulate:

1. T0: app reads A; T1: external admin writes B; T2: replica still holds A; T3: cache expires; T4: projection sees B.
2. Email update commits on writer but response is lost; verify the app does not blindly retry and records an unverified state.
3. Delete event arrives before rename event; consumer uses source/version policy or re-reads rather than deleting prematurely.
4. Two instances refresh concurrently, one reads an older state and finishes later; projection/cache handles it according to freshness rules.
5. Full reconciliation aborts partway through data; guardrail blocks deleting unscanned entries.

Consider a test passing only when the final state, freshness metadata, and uncertainty responses all satisfy the use case contract.

## 19. Common Design Mistakes

| Mistake | Impact | Fix |
| --- | --- | --- |
| Treating eventual consistency as "any staleness is fine" | No SLA, hard to monitor | Define a freshness contract per feature |
| Invalidating only after app-initiated writes | Misses external admin/IdM edits | Feeds, bounded polling, and reconciliation |
| Using DN as an immutable key | Moves/renames break links | Stable ID + directory source |
| Using **modifyTimestamp** as a global version | Overwrites due to replica/clock resolution | Use guaranteed source revisions or re-reads |
| Treating empty lookup as DELETE | Outages/ACLs/scopes trigger accidental deletions | Separate NOT_FOUND_IN_SCOPE, infra errors, and authoritative deletes |
| Reading replica right after write and seeing old data | App reports write failure even though writer succeeded | Read-your-writes policy and reading from an appropriate source |
| Making authorization decisions from profile cache | Revoked permissions stay active | Separate authorization freshness policy |
| Retrying every LDAP modify after timeout | Duplicate writes or unintended overwrites | Unknown outcome + readback/reconciliation |
| Relying on TTL alone for permission SLAs | Replica lag still violates SLA | Measure end-to-end chain and redesign authorization flow |
| Applying events strictly in arrival order | Late old events overwrite newer state | Source revisions or event-as-invalidation |
| Turning every LDAP error into Optional.empty | Hides outages and permission errors | Error translation in adapter |
| Never testing external modifications | System only works when app is the sole actor | Integration tests with independent admin/IdM edits |

## 20. Design Exercise

A company uses OpenLDAP as its account store, a Spring Boot app with PostgreSQL and Caffeine caching, plus two LDAP replicas. Administrators can edit LDAP directly via IdM. Display names may lag by 5 minutes; email used for sensitive notices may lag by at most 1 minute; sensitive group permissions must be revoked within 30 seconds. Occasionally a replica lags beyond 2 minutes and the sync job drops an event.

Complete the following:

1. **Draw the data flow** covering LDAP writer, replicas, Spring LDAP adapter, cache, projection, and API. Pinpoint where lag occurs.
2. **Create a primary-source table** for email, name, groups, account status, and workspace roles.
3. **Define freshness contracts** separately for UI, email sending, and authorization; handle replicas exceeding SLA bounds.
4. **Design DirectoryCurrentReader** by stable ID; explain why **NOT_FOUND_IN_SCOPE** is insufficient to delete a user.
5. **Select external-change observation mechanisms**: supported feed, bounded polling, and full reconciliation for dropped events.
6. **Design email conflict handling** when both the app and external admin edit concurrently; show why naive read-before-write fails under races.
7. **Test timeline scenarios** across post-write reads, OU renames, replica lag, duplicate/out-of-order events, failed full scans, cache invalidations, and LDAP outages.
8. **Design telemetry** measuring sync lag, stale reads, conflicts, and pre-deprovision guardrails.

Before releasing to production, clearly answer: **Which source is authoritative? How stale can data get? How are external changes detected? When verification fails, should operations proceed or stop?**

**Conclusion:** handling eventual consistency in Spring LDAP means managing lag and external changes outside the application's direct control. Separate authoritative data sources, stable identities, LDAP read adapters, caches, projections, and authorization; add freshness contracts, change observation, reconciliation, and unknown-outcome handling. Once consistency boundaries are measured and properly tested, the application can support latency-tolerant display features while enforcing strict rules for identity and access control.
