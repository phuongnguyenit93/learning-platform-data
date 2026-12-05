# Per-Entry Error Handling, Retries, and Resuming from Checkpoints

## 1. Why One Failing Entry Should Not Lose an Entire Sync Batch

In **Spring Data LDAP**, an application typically reads entries from a directory using `LdapRepository` or `LdapTemplate`, maps DNs and attributes to Java objects, and writes a replica to a database, search index, or IAM system. When syncing large numbers of entries, errors can arise from schema mismatches, ACLs, flaky connections, entries renamed/deleted mid-scan, or temporary downstream outages.

Consider a batch of 1,000 entries:

~~~text
Entries 001 ... 120: processed successfully
Entry 121: employeeNumber conversion failed
Entries 122 ... 1000: can still be processed normally
~~~

If the job aborts completely at entry 121 and always restarts from the beginning next time, the system wastes resources and repeatedly hits the same failure. Conversely, if the job skips the failing entry and advances the checkpoint past it, data can drift out of sync permanently.

This lesson presents how to design **per-entry error handling**, controlled retries, durable progress tracking, and resume-after-restart. The goal is **state convergence** with retry-safe execution while retaining errors that require human or workflow remediation.

After this lesson, learners will be able to:

- Distinguish a single-entry error, a Search page error, and a directory-wide LDAP source outage.
- Classify transient faults, non-retryable data/permission errors, and ambiguous write outcomes.
- Persist per-entry progress and batch checkpoints in a recoverable way.
- Design retries with exponential backoff, jitter, max attempts, and deadlines.
- Handle failing entries using replayable quarantine/dead-letter storage.
- Guarantee idempotent upserts without creating duplicate records or events on retry.
- Resume after restarts without skipping unprocessed entries.
- Test partial failures, paging errors, lost responses, and downstream failures.

> **Principle:** Advance the checkpoint only when all work prior to that boundary has succeeded or has been durably stored in a replayable error state per policy. Never arbitrarily use the maximum timestamp of succeeded entries as the checkpoint.

## 2. Distinguishing Errors at Three Scopes

Not every failure during a sync run has the same blast radius.

| Scope | Examples | Response |
| --- | --- | --- |
| **Entry-level** | An entry lacks a required attribute, DN disappears mid-processing, unparseable value | Record error for that entry; other independent entries may continue |
| **Page/batch-level** | Invalid paging cookie, Search hits size/time limit, a page is not fully read | Do not mark scan complete; resume/re-scan from a safe window |
| **Source/system-level** | Widespread LDAP disconnect, bind failure, expired certificate, target database down | Halt or throttle batch; retry per system policy while holding the old checkpoint |

A failure reading Alice's `mail` does not necessarily block syncing Bob. However, if the Search enumeration itself breaks mid-page, the job does not know what undiscovered entries remain. That is a broader-scope failure and must not be treated as a single-entry error.

### 2.1. Separating Entry Discovery from Data Application

A helpful architecture splits the flow into:

~~~text
LDAP scan / discovery
   |
   v
Candidate list: stable ID + DN + source version
   |
   v
Durable batch manifest
   |
   +--> Entry A --> fetch/map --> apply --> SUCCESS
   |
   +--> Entry B --> fetch/map --> RETRY_WAIT
   |
   +--> Entry C --> fetch/map --> QUARANTINED
   |
   +--> Entry D --> fetch/map --> SUCCESS
   |
   v
Verify batch completion
   |
   v
Commit checkpoint
~~~

The discovery stage is responsible for capturing the complete candidate set within the scan scope and window. The per-entry stage is responsible for fetching details, transforming, and writing downstream.

If a mapper throws an exception during Search enumeration and aborts the scan, the job cannot assume all candidates were discovered. You can mitigate this risk by having the discovery mapper extract only minimal identifying info, then fetching/mapping details per DN individually. If even reading DN or stable ID fails, mark the scan incomplete or record a traceable discovery error—never ignore it silently.

## 3. Designing Durable Per-Entry State

A job keeping processed entries only in RAM loses progress whenever the process restarts. Persist each candidate's state in durable storage (typically the application database).

### 3.1. Recommended States

| State | Meaning | Counts Toward Batch Completion? |
| --- | --- | --- |
| `DISCOVERED` | Candidate recorded in the manifest | No |
| `PENDING` | Ready for processing | No |
| `IN_PROGRESS` | Worker actively processing, holds lease | No |
| `RETRY_WAIT` | Transient failure, scheduled retry time set | No |
| `SUCCEEDED` | Target data durably persisted | Yes |
| `QUARANTINED` | Unrecoverable automatically; payload/metadata saved for replay | Only if batch policy allows completion when errors are durably stored |
| `SKIPPED_BY_POLICY` | Entry excluded by an approved rule | Only when rule and reason are recorded |
| `FAILED_FINAL` | Retries exhausted or unrecoverable failure | No, unless batch policy explicitly accepts this failure |

Never conflate `QUARANTINED` with `SUCCEEDED`. A batch may be allowed to advance its checkpoint once failing entries are durably captured in a replayable dead-letter queue, yet their data status remains **not yet successfully synced**. Dashboards and reports must reflect that distinction.

### 3.2. Data to Persist per Entry

| Field | Purpose |
| --- | --- |
| `runId` | Batch/scan currently processing |
| `sourceId` | Directory or partition identifier |
| `stableEntryId` | `entryUUID`, `objectGUID`, or contract-defined stable key |
| `currentDn` | DN observed during the scan |
| `sourceVersion` | Observed timestamp/revision, if available |
| `status` | Processing state |
| `attemptCount` | Number of attempts tried |
| `nextAttemptAt` | Earliest time eligible for retry |
| `leaseOwner`, `leaseUntil` | Worker holding the entry and lease expiration |
| `lastErrorCode` | Normalized error code |
| `lastErrorAt` | Timestamp of most recent error |
| `completedAt` | Time succeeded or finalized per policy |
| `payloadHash` | Hash of sync payload to detect content changes |
| `updatedAt` | Time progress record was updated |

Never store bind passwords, tokens, full sensitive entries, or raw exceptions containing secrets in the progress table. If payloads must be stored for replay, enforce encryption, restricted access, and retention.

### 3.3. Illustrative Java Model

~~~java
import java.time.Instant;
import java.util.UUID;

public record EntryWorkItem(
    UUID runId,
    String sourceId,
    String stableEntryId,
    String currentDn,
    String sourceVersion,
    int attemptCount,
    EntryWorkStatus status,
    Instant nextAttemptAt
) {}

public enum EntryWorkStatus {
    DISCOVERED,
    PENDING,
    IN_PROGRESS,
    RETRY_WAIT,
    SUCCEEDED,
    QUARANTINED,
    SKIPPED_BY_POLICY,
    FAILED_FINAL
}
~~~

This is an illustrative application model; stable ID and source version depend on the directory. If a directory lacks `entryUUID` or `objectGUID`, DN can serve as a fallback key, but document the limitation: renames may generate new candidates and require reconciliation to merge.

## 4. Fetching Candidates from LDAP with Spring LDAP

### 4.1. Discovery Reads Only Essential Identifiers

Example with `ContextSource.base=dc=example,dc=org`, entries under `ou=people`, and a server supporting `entryUUID` and `modifyTimestamp`:

~~~java
import java.util.List;
import javax.naming.Name;

import org.springframework.ldap.core.ContextMapper;
import org.springframework.ldap.core.DirContextOperations;
import org.springframework.ldap.core.LdapTemplate;
import org.springframework.ldap.query.LdapQuery;
import org.springframework.ldap.query.SearchScope;

import static org.springframework.ldap.query.LdapQueryBuilder.query;

public record SyncCandidate(
    Name dn,
    String stableId,
    String modifyTimestamp
) {}

public final class LdapCandidateReader {

    private final LdapTemplate ldapTemplate;

    public LdapCandidateReader(LdapTemplate ldapTemplate) {
        this.ldapTemplate = ldapTemplate;
    }

    public List<SyncCandidate> discover() {
        LdapQuery ldapQuery = query()
            .base("ou=people")
            .searchScope(SearchScope.SUBTREE)
            .attributes("entryUUID", "modifyTimestamp")
            .where("objectClass").is("inetOrgPerson");

        return ldapTemplate.search(
            ldapQuery,
            (ContextMapper<SyncCandidate>) context -> {
                DirContextOperations entry =
                    (DirContextOperations) context;

                return new SyncCandidate(
                    entry.getDn(),
                    entry.getStringAttribute("entryUUID"),
                    entry.getStringAttribute("modifyTimestamp")
                );
            }
        );
    }
}
~~~

This example retrieves a candidate set; production code must add incremental filters, paging, time limits, and proper referral handling. Operational attributes are requested explicitly because you must never assume they appear alongside user attributes.

`entryUUID` is not available on every directory. Active Directory may require an adapter for binary `objectGUID`. Never force both identifier types through the same string parser without normalization.

### 4.2. What If the Discovery Mapper Fails?

`LdapTemplate.search` invokes the mapper while iterating results. If the mapper throws an unhandled exception, the Search may abort before returning the complete list. Therefore:

- Keep the discovery mapper as minimal and conversion-free as possible.
- Validate DN and stable ID before writing the candidate.
- Do not run complex business parsing inside the discovery callback.
- If an entry's identifier cannot be read, record a discovery error if the entry can be identified; otherwise mark the scan incomplete.
- Set `scanComplete=true` only after all pages are read and the Search finishes cleanly.

A candidate with a DN but missing stable ID can be quarantined or handled under a fallback policy. Never skip it silently and treat the scan as complete.

## 5. Manifest and Checkpoint: Batch Progress Requires Proof

### 5.1. Distinguish Scan Checkpoint from Entry Progress

These two states mean different things:

- **Scan checkpoint:** the source boundary that has been completely discovered, such as the timestamp window up to `upperBound`.
- **Entry progress:** the processing state of each candidate within that scan.

Do not overload a single `lastProcessedTimestamp` field for both. If 100 entries share the same timestamp—99 succeed and 1 fails—saving that timestamp as the checkpoint can prevent the final entry from ever being re-read.

### 5.2. Batch Manifest Model

Each scan creates one record:

| Field | Meaning |
| --- | --- |
| `runId` | Batch ID |
| `lowerBound` | Lower bound of the read window |
| `upperBound` | Upper bound chosen prior to scanning |
| `scanStartedAt` | Start timestamp |
| `scanCompletedAt` | Time all pages finished reading |
| `scanComplete` | Whether discovery completed cleanly |
| `candidateCount` | Number of persisted candidates |
| `successCount` | Number of entries applied |
| `retryCount` | Number of entries awaiting retry |
| `quarantineCount` | Number of quarantined entries |
| `checkpointStatus` | Uncommitted, committed, or blocked |

A run may commit its checkpoint only when:

1. Discovery completed without truncation from size/time limits or page errors.
2. Every candidate has reached a policy-defined terminal state.
3. Quarantined entries are durably recorded and replayable, if policy permits advancing the checkpoint.
4. Downstream has committed the corresponding data.
5. No worker still holds an unfinished lease.
6. The checkpoint is updated atomically via version/lease checks so two jobs never overwrite each other.

### 5.3. Why Not Use the Highest Succeeded Timestamp?

Suppose candidates are:

~~~text
Alice  modifyTimestamp=10:00:00  SUCCEEDED
Bob    modifyTimestamp=10:00:00  RETRY_WAIT
Carol  modifyTimestamp=10:00:01  SUCCEEDED
~~~

If the checkpoint is set to `10:00:01`, a future `modifyTimestamp > checkpoint` filter would drop Bob. Standard LDAP filters use `>=` ordering; even with `>=`, advancing the checkpoint while lagging replicas exist can still miss data.

**A checkpoint must represent a completely processed boundary**, not the largest timestamp of an arbitrary record. With timestamp polling, keep inclusive bounds and overlap, and manifest candidates to track entries sharing timestamps.

### 5.4. Example Safe Window Calculation

Suppose the committed checkpoint is `10:00`, overlap is 5 minutes, settle lag is 2 minutes, and the job starts at `10:10`:

~~~text
lowerInclusive = 09:55
upperExclusive = 10:08

Search candidates from lowerInclusive
Manifest records candidates inside the settled window
Save run manifest
Commit upperExclusive once the run satisfies completion policy
~~~

Overlap re-reads boundaries; idempotency handles duplicate candidates. Settle lag reduces the chance of reading brand-new edits before replicas converge. Measure these intervals against real topology; they offer no absolute guarantee if replication lag exceeds overlap.

When a worker fetches an entry by DN after discovery, the entry might have been edited again so its `modifyTimestamp` is newer than `upperExclusive`. For **latest-state** sync goals, you may upsert the newer snapshot provided you record the actual version read; the next scan will observe the candidate again and idempotency handles the duplicate. If you require a point-in-time snapshot strictly at `upperExclusive`, stage payloads during the scan or use a snapshot/change-feed mechanism with appropriate semantics; a regular LDAP Search does not provide a transactional snapshot.

## 6. Processing Each Entry and Isolating Failures

### 6.1. Never Let One Entry Failure Abort the Loop

Once candidates are durably persisted, workers process each entry independently:

~~~java
import java.util.UUID;
import org.springframework.ldap.CommunicationException;
import org.springframework.ldap.core.LdapTemplate;

public final class EntryProcessor {

    private final LdapTemplate ldapTemplate;
    private final EntryProgressStore progressStore;
    private final EntryApplier entryApplier;
    private final RetryPolicy retryPolicy;

    public EntryProcessor(
            LdapTemplate ldapTemplate,
            EntryProgressStore progressStore,
            EntryApplier entryApplier,
            RetryPolicy retryPolicy) {
        this.ldapTemplate = ldapTemplate;
        this.progressStore = progressStore;
        this.entryApplier = entryApplier;
        this.retryPolicy = retryPolicy;
    }

    public void process(SyncCandidate candidate, UUID runId) {
        try {
            PersonEntry person = ldapTemplate.findByDn(
                candidate.dn(), PersonEntry.class
            );

            // EntryApplier writes snapshot and SUCCEEDED in the same DB transaction.
            entryApplier.applyAndMarkSucceeded(runId, candidate, person);

        } catch (CommunicationException ex) {
            progressStore.scheduleRetry(
                runId,
                candidate.stableId(),
                retryPolicy.nextAttempt(ex)
            );

        } catch (PermanentEntryException ex) {
            progressStore.quarantine(
                runId,
                candidate.stableId(),
                ex.getSafeErrorCode()
            );

        } catch (RuntimeException ex) {
            progressStore.recordUnexpectedFailure(
                runId,
                candidate.stableId(),
                ex
            );
        }
    }
}
~~~

`EntryProgressStore`, `EntryApplier`, `RetryPolicy`, `PermanentEntryException`, and `PersonEntry` must be implemented for your real system. The example highlights the principle: **failures are scoped to the specific candidate** rather than invalidating the entire batch.

In production code, ensure `recordUnexpectedFailure` never silently marks success. Unclassified exceptions should keep an incomplete state per policy and raise alerts.

### 6.2. Watch Out for Exceptions Inside Mapper Callbacks

If `findByDn` or a mapper throws, catch only around individual candidates after discovery has persisted the manifest. If a large Search's mapper throws mid-enumeration, that is a discovery/batch error that can halt the Search.

Separate them cleanly:

1. Search to collect DN and stable ID.
2. Persist all candidates into the manifest.
3. Workers fetch details per DN.
4. Map/validate each entry and apply downstream.
5. Persist per-entry status.

That way, an entry with a malformed attribute can be quarantined without blocking other candidates. Still, if the Search cannot read DNs/stable IDs or gets truncated, batch discovery remains incomplete.

## 7. Classifying Errors to Decide Whether to Retry

Retries only help when the cause is transient. Retrying schema or credential errors does not make bad data valid.

| Error Class | Examples | Policy |
| --- | --- | --- |
| **Transient transport** | `CommunicationException`, socket reset, timeout | Bounded retry after discarding the broken context and obtaining a fresh connection |
| **Server temporarily unavailable** | LDAP result `unavailable`, `busy` | Backoff, reduce concurrency, retry within deadline |
| **Pool/resource** | Cannot borrow context, pool exhausted | Check saturation/leaks; avoid retry loops that worsen load |
| **Authentication/configuration** | Invalid credentials, TLS trust/hostname failure | Halt or trip circuit; fix secret/certificate |
| **Authorization** | Insufficient access rights | Quarantine/block and request ACL fix |
| **Schema/data** | Object class violation, invalid attribute syntax, conversion error | Quarantine; fix data or mapping |
| **Conflict/race** | Entry already exists, DN changed, attribute value changed | Re-read state and resolve; never blindly retry the raw command |
| **Not found** | DN vanished or moved | Re-resolve by stable ID and policy; may be a valid delete/move |
| **Downstream transient** | Database timeout, HTTP 503, queue unavailable | Retry downstream independently; avoid re-reading LDAP if snapshot is safely staged |
| **Unknown** | Unclassified exception | Keep incomplete state, log safely, investigate |

### 7.1. Distinguishing `CommunicationException` from Data Errors

JNDI has `javax.naming.CommunicationException`; Spring LDAP has `org.springframework.ldap.CommunicationException`. When using `LdapTemplate`, JNDI exceptions are typically translated into Spring LDAP's exception hierarchy.

A communication error does not clarify whether the LDAP server processed a write. For reads, bounded retries are safe. For Add/Modify/Delete, treat the outcome as **ambiguous** and reconcile first.

By contrast, `insufficientAccessRights`, `invalidCredentials`, `objectClassViolation`, and data-parsing failures must not be retried continuously with the same request. They require fixing permissions, secrets, schema, or data.

### 7.2. Classifying via the Cause Chain

Exceptions can be wrapped across multiple layers. Normalize errors based on:

- Outermost exception type.
- Root cause / cause chain.
- LDAP result code if present.
- Operation being executed (Search, Add, Modify, Delete).
- Connection and pool health.
- Whether downstream has committed.

Do not match solely on exception message strings, as messages vary across JDKs/providers and may contain sensitive data.

## 8. Retrying with Exponential Backoff, Jitter, and Deadlines

### 8.1. Backoff Formula

~~~text
cap(n) = min(maxDelay, baseDelay * 2^n)
delay  = random(0, cap(n))
~~~

Example with `baseDelay=500ms`, `maxDelay=30s`:

| Retry Attempt | Cap Before Jitter | Delay Range |
| --- | ---: | ---: |
| 1 | 0.5 s | 0–0.5 s |
| 2 | 1 s | 0–1 s |
| 3 | 2 s | 0–2 s |
| 4 | 4 s | 0–4 s |
| 5 | 8 s | 0–8 s |
| 6 | 16 s | 0–16 s |
| 7 onward | 30 s | 0–30 s |

Jitter prevents multiple workers from retrying simultaneously after an outage. Never allow backoff to grow unbounded; enforce **max attempts**, **max elapsed time**, and **job deadline**.

### 8.2. Java Backoff with Jitter

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class ExponentialBackoff {

    private final Duration baseDelay;
    private final Duration maxDelay;

    public ExponentialBackoff(
            Duration baseDelay,
            Duration maxDelay) {
        this.baseDelay = baseDelay;
        this.maxDelay = maxDelay;
    }

    public Duration delayForRetry(int retryNumber) {
        if (retryNumber < 1) {
            throw new IllegalArgumentException("retryNumber must be >= 1");
        }

        long base = baseDelay.toMillis();
        long cap = maxDelay.toMillis();

        int exponent = Math.min(retryNumber - 1, 30);
        long exponential = base * (1L << exponent);
        long bounded = Math.min(cap, exponential);

        long jitter = ThreadLocalRandom.current()
            .nextLong(Math.max(1L, bounded + 1L));

        return Duration.ofMillis(jitter);
    }
}
~~~

This snippet simplifies arithmetic for ordinary delay values. Production implementations should guard against overflow on extreme `Duration` values and avoid `base * multiplier` overflow, or use a battle-tested retry library standardized by your project.

### 8.3. Stop Retrying Once Deadlines Expire

An entry might configure:

- Maximum 5 retry attempts.
- Maximum total retry duration of 10 minutes.
- Maximum 3 seconds per LDAP Search.
- Next retry timestamp persisted in the database.

If the batch deadline expires, keep `RETRY_WAIT` and let a scheduler/subsequent run pick it up. Never sleep threads for minutes per entry; persist `nextAttemptAt` and re-enqueue the entry when due.

### 8.4. Concurrency Limits

When the LDAP server is sluggish, adding more workers can worsen the outage. Limit:

- Candidates simultaneously `IN_PROGRESS`.
- Concurrent LDAP connections borrowed.
- Retry requests per second.
- Concurrent retries against the same source/partition.
- Workers updating the same stable ID.

Pair with a circuit breaker or pause switch per source when system error rates cross thresholds. A circuit breaker protects the LDAP source—it must never mark pending entries as succeeded.

## 9. Idempotency: Retrying Without Creating Duplicates

### 9.1. Why Retries Produce At-Least-Once Processing

Suppose a worker writes target data successfully, then crashes before updating progress:

~~~text
1. Upsert Alice into database: SUCCESS
2. Process crashes
3. Progress remains IN_PROGRESS
4. Another worker reclaims lease and processes Alice again
~~~

This is **at-least-once** behavior: an entry may be processed multiple times. If downstream uses plain inserts, duplicate records appear.

The fix is **idempotent upsert** keyed by stable ID and source version or content comparison. Persist success status and target data in the same database transaction whenever possible.

### 9.2. Local Transaction for Target Data and Progress

Example service backed by a target database:

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class EntryApplier {

    private final LocalDirectoryRepository localRepository;
    private final EntryProgressStore progressStore;

    public EntryApplier(
            LocalDirectoryRepository localRepository,
            EntryProgressStore progressStore) {
        this.localRepository = localRepository;
        this.progressStore = progressStore;
    }

    @Transactional
    public void applyAndMarkSucceeded(
            UUID runId,
            SyncCandidate candidate,
            PersonEntry person) {

        localRepository.upsert(
            candidate.stableId(),
            candidate.dn(),
            person
        );

        progressStore.markSucceeded(
            runId,
            candidate.stableId()
        );
    }
}
~~~

These two writes are atomic only if they share **the same transaction manager/database transaction**. The LDAP Search happened outside this transaction; there is no automatic distributed transaction across LDAP and the database.

If the database upsert succeeds but the progress write fails inside the same transaction, both roll back. If using two distinct databases or services, use an outbox/saga and idempotency keys.

### 9.3. Idempotency Keys

A common key:

~~~text
(sourceId, stableEntryId)
~~~

To detect whether a specific state has already been applied, you can store:

~~~text
(sourceId, stableEntryId, sourceVersion, payloadHash)
~~~

However:

- `modifyTimestamp` is not a unique event ID; multiple edits can share one timestamp.
- DN changes on rename, so it is not a stable key.
- Stable IDs can differ across two directories or be regenerated on export/import.
- If syncing current snapshots, comparing payload hashes works well.
- If you must capture **every single modification**, timestamp polling and payload hashes are insufficient; use a changelog/sync mechanism with proper cursors and event semantics.

### 9.4. Never Emit Duplicate Events

If a notification must also be sent after upserting, write the message into a **transactional outbox** inside the same transaction as the replica and progress. Downstream consumers use the idempotency key to avoid duplicate delivery or side effects.

Never fire emails/notifications directly between writing the database and updating the checkpoint and hope the process doesn't crash. The notification could go out while progress remains unrecorded, causing a repeat notification after restart.

## 10. Entries That Cannot Self-Heal: Quarantine and Dead-Letter

### 10.1. When to Quarantine

Examples:

- Entry lacks a required attribute per business mapping.
- Date/time value fails to parse per verified schema/vendor rules.
- Stable ID is unreadable or non-unique per contract.
- Schema violation or mismatched `objectClass`.
- DN contains invalid references.
- ACL denies reading a required attribute.
- Failures exceed retry limits and need operator investigation.

Never quarantine widespread system outages (such as the entire LDAP endpoint being down) and mark every candidate as bad data. Source outages must pause/hold the batch.

### 10.2. What Should a Dead-Letter Record Contain?

| Field | Purpose |
| --- | --- |
| `deadLetterId` | Error record identifier |
| `sourceId`, `stableEntryId` | Source and target object |
| `observedDn` | DN when the error occurred |
| `runId` | Batch that encountered the error |
| `errorCategory`, `errorCode` | Normalized error classification |
| `attemptCount` | Attempts tried |
| `firstFailedAt`, `lastFailedAt` | Error timeline |
| `sourceVersion`, `payloadHash` | Version/hash for reconciliation |
| `replayStatus` | Pending, replaying, resolved, rejected |
| `safeDiagnostic` | Technical details scrubbed of secrets/sensitive data |

Store raw payloads only when genuinely required for replay and permitted by data policy. Otherwise store stable ID, DN, version, and reason; during replay, re-read LDAP to get the latest state.

### 10.3. Replaying After Data Remediation

Replay workflow:

1. Operators fix the schema, ACL, source data, or mapping.
2. Dead-letter transitions to `REPLAY_PENDING`.
3. A worker claims the record with a lease.
4. Re-read the entry from LDAP by stable ID / current DN.
5. Check the current version/state; do not assume the old payload is still current.
6. Apply an idempotent upsert.
7. Mark `RESOLVED` and log an audit record.
8. Run reconciliation if the record belonged to an older batch past the checkpoint.

Replays must follow the exact same security rules and retry bounds as normal processing. Never expose an arbitrary endpoint letting callers submit raw DNs and payloads directly to the directory.

## 11. Resuming After Restart: Overall Algorithm

A worker can stop due to deployments, crashes, node restarts, or network drops. On startup, do not always jump straight to the latest timestamp.

~~~mermaid
flowchart TD
    A["Read checkpoint and incomplete runs"] --> B["Acquire lease for run/partition"]
    B --> C["Check scanComplete and manifest"]
    C --> D{"Manifest complete?"}
    D -->|No| E["Re-scan from safe window, upsert candidates"]
    D -->|Yes| F["Fetch PENDING / due RETRY_WAIT / expired leases"]
    E --> F
    F --> G["Claim each entry with lease"]
    G --> H["Fetch LDAP + validate + map"]
    H --> I{"Processing outcome"}
    I -->|Success| J["Atomic upsert + mark SUCCEEDED"]
    I -->|Transient| K["Save RETRY_WAIT and nextAttemptAt"]
    I -->|Permanent| L["Save QUARANTINED / FAILED_FINAL"]
    J --> M{"Any non-terminal entries left?"}
    K --> M
    L --> M
    M -->|Yes| F
    M -->|No| N["Evaluate batch completion policy"]
    N --> O{"Scan complete and progress valid?"}
    O -->|No| P["Hold checkpoint; alert"]
    O -->|Yes| Q["Commit checkpoint via compare-and-set"]
~~~

Detailed steps:

1. Read the committed checkpoint and any incomplete runs.
2. Acquire a lease per source/partition so two schedulers never advance checkpoints concurrently.
3. If the manifest is incomplete, restart discovery from the safe lower bound and upsert candidates by stable key.
4. Claim candidates atomically (e.g., update status if `PENDING` or lease expired).
5. Fetch the entry from LDAP, map/validate, and apply downstream.
6. Record `SUCCEEDED` in the same transaction as the downstream upsert when possible.
7. For transient errors, persist `RETRY_WAIT` and `nextAttemptAt`; never block a sleeping thread.
8. For permanent errors, quarantine and raise alerts/tickets per policy.
9. Once all candidates are terminal, evaluate batch completion policy; `QUARANTINED` permits advancing the checkpoint only if dead-letter records are durably stored and have a replay process.
10. Commit the checkpoint using compare-and-set or optimistic versioning so a newer checkpoint from another worker is never overwritten.
11. Release the lease and emit metrics.

### 11.1. Leases and Workers Dying Mid-Flight

If a worker claims an entry and crashes, `IN_PROGRESS` must not stick forever. Use a lease:

~~~text
status = IN_PROGRESS
leaseOwner = worker-07
leaseUntil = 10:05:00Z
~~~

Once the lease expires, another worker can reclaim it after verifying downstream state. Do not rely solely on in-memory heartbeats.

Leases need an owner token/version so a stale worker cannot overwrite a newer worker's results after the lease was reassigned. Use optimistic locking/fencing tokens in the progress store.

### 11.2. Conditional Checkpoint Commit

Logical example:

~~~text
UPDATE sync_checkpoint
SET value = :newUpperBound,
    version = version + 1
WHERE source_id = :sourceId
  AND version = :expectedVersion
  AND value = :expectedPreviousBound;
~~~

If zero rows are updated, another worker modified the checkpoint or the version no longer matches. The worker must re-read state and never overwrite a newer mark.

This is a **compare-and-set** in the checkpoint store, not an LDAP operation. A DB transaction should protect both batch-completion verification and checkpoint updates against a single source of truth.

## 12. Paging, Cookies, and Resumption

### 12.1. A Page Cookie Is Not a Business Checkpoint

The LDAP Simple Paged Results Control (RFC 2696) supplies a cookie to continue a Search across pages. The cookie serves **a single Search/paging sequence**; it does not attest that downstream writes succeeded.

Distinguish:

- **Paging cookie:** fetches the next LDAP page.
- **Entry progress:** tracks which candidates were applied.
- **Batch checkpoint:** tracks which source window was processed per policy.
- **RFC 4533 sync cookie:** LDAP Content Synchronization state when supported by the server—distinct from paging cookies.

If a process restarts or connections change, a paging cookie may become invalid per server/session rules. Never save a paging cookie assuming it works across arbitrary nodes or connections.

### 12.2. Resume Strategy When a Cookie Becomes Invalid

For timestamp polling:

1. Keep the latest committed checkpoint.
2. Compute the lower bound with overlap.
3. Re-run discovery from the lower bound to the chosen upper bound.
4. Upsert candidates by stable ID and run ID.
5. Deduplicate repeated candidates.
6. Process remaining non-terminal entries.
7. Commit the upper bound only when the new manifest is complete and entry progress satisfies policy.

For RFC 4533, sync cookies have dedicated protocol semantics. If the server rejects a cookie or requests a refresh, the client must perform a spec-compliant refresh and update its snapshot; never arbitrarily convert cookies into timestamps.

### 12.3. Incomplete Scans Hold the Checkpoint

A Search may encounter:

- `SizeLimitExceededException`.
- `TimeLimitExceededException`.
- Unhandled referrals.
- Broken paging cookies.
- `CommunicationException`.
- Partial server results.
- Mapper failures before all candidates are saved.

In all such cases, never set `scanComplete=true`. You may keep already-discovered candidates to avoid wasted work, but the batch checkpoint **must not advance** until discovery completes or a full compensating re-scan finishes.

## 13. Handling Deletes and Entries Disappearing Mid-Sync

### 13.1. Not Finding an Entry Is Not Always a Confirmed Delete

A candidate may be discovered at T1, yet when a worker fetches at T2, the entry may have:

- Been deleted.
- Been renamed/moved to a new DN.
- Moved outside the search scope.
- Become invisible to the bind account due to ACLs.
- Not yet propagated to the replica being queried.

If `findById(oldDn)` finds nothing, do not automatically delete the local replica by that DN. Resolve by stable ID against the authoritative source or set status `SOURCE_NOT_FOUND_PENDING_RECONCILIATION`.

### 13.2. Tombstones and Deletion Feeds

To sync deletions accurately, use a deletion-tracking mechanism such as tombstones, changelogs, RFC 4533 sync state, or vendor-specific DirSync. Polling `modifyTimestamp` on surviving entries does not generate delete events.

When no delete feed exists, use verified full reconciliation:

1. Scan the complete source scope.
2. Record stable IDs observed in the run.
3. Verify the scan was not truncated, ACLs did not change, and all required partitions/referrals were read.
4. Mark unseen replica entries only as suspected missing.
5. Re-verify against the authoritative source or the next scan pass.
6. Only after the policy grace period, apply deleted/removed state per business rules.

### 13.3. Never Let ACL Errors Turn into Mass Deletions

If the service account suddenly loses read access to `ou=people`, a full scan may return few or zero entries. Never interpret that as "every user was deleted." Monitor result counts, permissions, endpoints, paging, and baselines to catch abnormal scans.

## 14. Concurrency and Update Ordering

### 14.1. Never Process the Same Stable ID Concurrently Without Coordination

Two workers can pick up the same candidate due to overlap or re-scans. Use:

- Unique keys on `(sourceId, stableEntryId)`.
- Leases or atomic claims.
- Optimistic versioning when writing progress.
- Idempotent downstream upserts.
- Fencing tokens so stale workers cannot overwrite newer results.

If multiple runs touch the same stable ID, serialize by key or apply compare-and-set on source version. Never use DN as a lock key if renames can change the DN while locked.

### 14.2. Out-of-Order Updates

Suppose worker A reads an older version of Alice, while worker B reads a newer version and writes first. If A writes afterward, the replica can regress.

Protect with source versions when the directory exposes comparable revisions. `modifyTimestamp` can assist state checks on some directories, though it is not a unique event ID or global cross-replica order. Without a reliable version, serialize per stable ID or re-read the source before applying stale reads.

### 14.3. Decoupling Downstream Retries from LDAP Retries

If you fetch and durably persist a snapshot in a staging table, transient target database errors can retry **only the downstream apply step** without querying LDAP again. This lowers load and keeps identical payloads across retries.

If you do not store snapshots, retries fetch the latest state—often fine for final-state convergence, though it cannot guarantee replaying the original payload. Clarify whether the system needs **latest state** or **event history**.

## 15. Observability, Alerting, and Runbook

Metrics to track:

| Metric | Meaning |
| --- | --- |
| `sync_run_started_total`, `sync_run_completed_total` | Batches started/completed |
| `sync_scan_complete` | Whether discovery read all entries |
| `sync_candidate_total` | Candidates discovered |
| `sync_entry_success_total` | Entries applied successfully |
| `sync_entry_retry_total` | Retry attempts |
| `sync_entry_quarantine_total` | Entries requiring separate remediation |
| `sync_entry_in_progress` | Active leases |
| `sync_checkpoint_lag_seconds` | Checkpoint lag behind source |
| `sync_oldest_retry_age_seconds` | Longest-waiting retry entry |
| `sync_dead_letter_pending` | Unreplayed failures |
| `ldap_search_latency` | Search latency |
| `ldap_communication_exception_total` | LDAP transport failures |
| `ldap_size_limit_total` | Searches hitting result limits |
| `sync_reconciliation_mismatch_total` | Discrepancies found during reconciliation |

Alert when:

- A run exceeds its SLA duration without completing.
- Checkpoint stalls while the source continues changing.
- Failure or quarantine rates spike.
- The retry queue grows faster than drain rate.
- A partition repeatedly hits size/time limits.
- Expired `IN_PROGRESS` leases rise.
- Candidate counts drop abnormally compared to baseline.
- Downstream commits succeed while progress commits fail.

### 15.1. Runbook for Error Spikes

1. Identify whether failures cluster in the LDAP source, mapper, permissions, or downstream.
2. Check `scanComplete`, page count, and checkpoint; hold the checkpoint if scan is incomplete.
3. Classify the cause chain and LDAP result codes.
4. On communication outages, lower concurrency, back off, and inspect pool/TLS/DNS/server health.
5. On schema/mapping errors, quarantine bad entries and fix the adapter; never retry infinitely.
6. On ACL errors, verify bind identity and least-privilege permissions.
7. On downstream failures, pause apply while keeping saved staging/progress intact.
8. After recovery, replay by stable ID and idempotency key.
9. Run reconciliation to catch missed entries or regressed state.
10. Commit the checkpoint only once the batch meets completion policy.

Never log bind passwords, raw tokens, full LDAP entries, or sensitive payloads just for debugging. Log error codes, operation IDs, source IDs, and stable IDs in compliance with data protection policies.

## 16. Testing Per-Entry Errors and Resumption

Mocked unit tests help verify retry policies and state machines, but integration tests against an LDAP directory are required to verify real Searches, DNs, schemas, ACLs, and paging.

### 16.1. Test Matrix

| Scenario | Simulation | Expected Outcome |
| --- | --- | --- |
| Single-entry parse failure | Malformed attribute on one entry | Entry quarantined; other candidates proceed |
| Transient communication fault | Drop network once | Broken context discarded; entry enters retry wait |
| Widespread LDAP outage | Stop server | Batch holds checkpoint; circuit breaker/pause activates |
| Invalid credentials | Wrong bind password | Stops retry loop; emits config alert |
| Insufficient access | Revoke read on an OU | Scan is not marked complete |
| Downstream timeout | Simulate transient DB failure | Retries apply or preserves staging without redundant LDAP reads |
| Crash after upsert | Kill process before progress commit | Retry creates no duplicates |
| Crash after claim | Kill worker while `IN_PROGRESS` | Lease expires; another worker reclaims |
| Broken paging cookie | Invalidate cookie mid-scan | Re-scans safe window; deduplicates manifest |
| Size limit | Server truncates Search | `scanComplete=false`, checkpoint held |
| Duplicate candidates | Overlap produces same stable ID | Unique key/upsert prevents duplication |
| Shared timestamps | Multiple entries share timestamp | Manifest keyed by stable ID drops none |
| Rename during fetch | Old DN no longer exists | Resolves via stable ID/reconciliation |
| Delete | Entry vanishes after discovery | Waits for delete feed or reconciliation |
| Poison entry | Unrecoverable bad data | Replayable dead-letter created |
| Concurrent claims | Two workers race for one candidate | Lease/atomic claim grants only one valid worker |
| Stale worker late write | Lease already reassigned | Fencing/version blocks overwrite |
| Successful replay | Fix schema/mapping and replay | Record becomes resolved with zero duplicates |

### 16.2. Testing Idempotency Across Crashes

Key scenario:

~~~text
1. Candidate Alice is claimed
2. Database upsert succeeds
3. Process crashes before marking SUCCEEDED
4. Lease expires
5. New worker reclaims Alice
6. Upsert by stable ID
7. Mark SUCCEEDED in the same transaction as upsert
~~~

Expected result: only **one logical record** exists for Alice. If outbox events are used, consumers must also deduplicate by idempotency key.

### 16.3. Testing That Checkpoints Never Skip Failing Entries

Fixture:

~~~text
Alice: 10:00:00Z -> SUCCEEDED
Bob:   10:00:00Z -> RETRY_WAIT
Carol: 10:00:01Z -> SUCCEEDED
~~~

Expected:

- The checkpoint must not advance past the run while Bob has neither succeeded nor been quarantined per policy.
- If policy permits advancing on quarantine, Bob's dead-letter record must exist durably and be replayable.
- Once Bob replays cleanly, the error closes and reconciliation confirms downstream accuracy.
- Never use `max(modifyTimestamp)` from Alice/Carol as proof that Bob finished.

### 16.4. Testing Incomplete Scans

Simulate a Search returning two pages then failing on page three:

- Candidates from the first two pages remain saved in the manifest.
- The run keeps `scanComplete=false`.
- The checkpoint does not advance.
- After recovery, the job re-scans from the lower bound or resumes with a server-valid cookie.
- Duplicate candidates are deduplicated by stable ID.
- Only when the entire Search completes is `scanComplete` marked true.

## 17. Common Mistakes

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Aborting whole batch on one bad entry | Delays independent entries | Isolate errors per candidate after discovery |
| Skipping bad entries and advancing checkpoint | Permanent sync drift | Retry or durably dead-letter |
| Checkpoint = max succeeded timestamp | Drops same-timestamp or late entries | Batch manifest + contiguous completion |
| Storing progress only in RAM | Restarts lose state | Durable progress store |
| Retrying every exception | Amplifies load and repeats schema/ACL errors | Classify transient vs. permanent vs. ambiguous |
| Immediately retrying writes after timeouts | Duplicate Add/Modify side effects | Re-read state and apply idempotency |
| Inserting instead of upserting | Duplicates on crash/replay | Unique stable ID + upsert |
| Persisting progress before target data | Checkpoint advances while data is missing | Single transaction or outbox |
| Marking scan complete after first page | Drops candidates on later pages | Confirm all pages and Search result |
| Saving paging cookie as durable checkpoint | Cookies expire or break on reconnect | Overlapping re-scan or protocol sync cookie |
| Treating DN as stable ID | Renames create duplicates | `entryUUID`/`objectGUID` or business key |
| Quarantining every LDAP failure | Masks outages as corrupt data | Distinguish source-wide vs. entry-level faults |
| Treating unseen entries as deleted | False deletions from ACLs/scope/lag | Tombstones or full reconciliation |
| Stale worker continuing after lease expiry | Overwrites newer updates | Fencing tokens / optimistic versioning |
| Having no replay process | Dead-letter becomes a permanent graveyard | Remediation, replay, and audit workflow |

## 18. Self-Check Questions

1. Why shouldn't a mapping error on one entry necessarily halt the entire batch?
2. Distinguish entry-level failure, page-level failure, and source-level failure.
3. Why separate discovery from per-entry detail fetching and mapping?
4. Which states belong in an entry's progress record?
5. When can a `QUARANTINED` entry allow a batch to advance its checkpoint?
6. Why must you not use the maximum timestamp of succeeded entries as the checkpoint?
7. How does a manifest differ from a checkpoint?
8. Under what conditions can `entryUUID` and `objectGUID` serve as stable keys?
9. Why is DN a poor key when renames or moves occur?
10. When can `CommunicationException` be retried? When is reconciliation needed?
11. Why shouldn't `invalidCredentials` and `insufficientAccessRights` be retried continuously?
12. How do exponential backoff and jitter prevent retry storms?
13. Why must retries enforce max attempts, deadlines, and concurrency limits?
14. In which crash scenario can at-least-once processing produce duplicates?
15. What keys and versions does an idempotent upsert need?
16. Why should progress and target data commit in the same database transaction?
17. When using two separate storage systems, what problem do outbox/saga patterns solve?
18. What fields does a dead-letter record need for safe replay?
19. Why isn't a paging cookie a business checkpoint?
20. If a Search hits a size limit or fails on the final page, how must the checkpoint behave?
21. When a candidate disappears between discovery and fetch, why shouldn't the replica be deleted immediately?
22. What failures do leases and fencing tokens prevent when workers restart?
23. How do you prevent a stale worker from overwriting a newer snapshot?
24. When should you use an RFC 4533 sync cookie instead of timestamp polling?
25. Design a test proving a batch does not skip a `RETRY_WAIT` entry.

## 19. Summary

Reliable directory synchronization requires **separating scanning, per-entry progress, and batch checkpoints**. Discovery must be verified complete; every candidate tracks durable state; transient errors retry with backoff/jitter; data or permission errors go to quarantine; target writes perform idempotent upserts; and checkpoints advance only once the batch meets its completion policy.

After a restart, workers read the manifest and progress store to resume unfinished entries, reclaim expired leases, and deduplicate rediscovered candidates. If a paging cookie becomes invalid, safely re-scan the overlapping window—never confuse page cookies with business cursors. Deletions require tombstones/change feeds or verified reconciliation.

**Exactly-once does not come for free from repositories, checkpoints, or retries alone.** The practical target is at-least-once execution paired with idempotent effects, durable state, replayability, fencing, and error observability. With this design, a single failing entry never stalls independent entries, and the system recovers from restarts or outages without silently dropping data.

### References

- [Spring LDAP Reference — Basic Usage and LdapTemplate](https://docs.spring.io/spring-ldap/reference/basic-usage.html).
- [Spring LDAP Reference — Advanced LDAP Queries](https://docs.spring.io/spring-ldap/reference/query-builder-advanced.html).
- [Spring LDAP Reference — Paging and Controls](https://docs.spring.io/spring-ldap/reference/).
- [Spring Data LDAP Reference — Repository Query Methods](https://docs.spring.io/spring-data/ldap/reference/ldap/query-methods.html).
- [RFC 4511 — LDAPv3 Protocol: Search and Controls](https://www.rfc-editor.org/rfc/rfc4511).
- [RFC 2696 — LDAP Simple Paged Results Control](https://www.rfc-editor.org/rfc/rfc2696).
- [RFC 4533 — LDAP Content Synchronization Operation](https://www.rfc-editor.org/rfc/rfc4533).
- [RFC 4530 — entryUUID LDAP Operational Attribute](https://www.rfc-editor.org/rfc/rfc4530).
