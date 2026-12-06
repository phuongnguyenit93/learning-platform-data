# Synchronizing Information When Webhooks Are Lost, Delayed, or Out of Order

An **Internal Developer Platform (IDP)** receives signals from Git providers, CI/CD, Kubernetes, cloud providers, and identity systems to update the service catalog, deployment statuses, resource inventory, and workflows. Webhooks let the IDP react quickly to changes. Yet webhooks are not guaranteed to be delivered exactly once, in order, or at all: endpoints can go down briefly, providers can exhaust retries and give up, networks can time out, queues can build backlogs, and consumers can process newer events before older ones.

If an IDP relies solely on webhooks, the service catalog may keep deleted repositories, older deployments may overwrite newer statuses, created resources may remain pending in the portal, or recently transferred services may still display the old owner. A success webhook can also arrive before the provider's read API has reached consistency.

This lesson belongs to the **System Integration** chapter, module `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`. The goal is to design an Internal Developer Platform **as an internal product** with a reliable service catalog, templates, self-service API, policy guardrails, platform operations, and developer experience.

**Core principle:** webhooks are signals indicating something may have changed; authoritative APIs/change feeds/snapshots supply the state to be verified. The IDP must detect gaps, re-read data via cursors/revisions, apply conditional updates, and run periodic reconciliation. Freshness and completeness must be surfaced so developers know how current the data is.

## 1. Why Webhooks Cannot Be the Only Sync Mechanism

Suppose a Git provider sends a `repository.renamed` webhook at 10:00. The IDP ingress has a broken deployment from 09:58 to 10:20. The provider retries for 10 minutes and stops. Once ingress recovers, the IDP never receives the rename event; the service catalog keeps showing the old name even though the repository was renamed.

Another scenario: CI emits `RUNNING` revision 8, then `SUCCEEDED` revision 10. Revision 10 arrives first; revision 8 arrives late. If the consumer uses "last received wins," status regresses from `SUCCEEDED` back to `RUNNING`.

| Failure | Possible Cause | Consequence |
| --- | --- | --- |
| Lost webhook | Retry horizon expired, endpoint down, subscription disabled | Projection is never updated |
| Delayed webhook | Queue backlog, retries/backoff, network partition | Portal shows stale status |
| Out-of-order webhook | Multiple workers, distinct partitions, async providers | State regression |
| Duplicate webhook | At-least-once delivery, lost ACK | Repeated side effects if lacking idempotency |
| Missing webhook fields | Notification-only payload or schema version drift | Projection lacks required information |
| Event arrives before read API | Event published before read model converged | Read-after-notification sees stale data |
| Poison event | Corrupt payload or decoder failure | Partition/consumer stalls |
| Lost subscription | Expired secret, changed endpoint, config drift | No further signals arrive |

Webhooks excel at **low-latency notifications**. They do not guarantee that every change is delivered, never dropped, or always ordered. An independent read path is needed to detect and repair discrepancies.

## 2. Distinguishing Notifications, Event Logs, and Authoritative State

Three concepts are frequently confused:

| Component | Role | Question |
| --- | --- | --- |
| Notification/webhook | Reports that something may have just occurred | Which aggregate needs refreshing? |
| Event log/change feed | Lists changes ordered by sequence/cursor | What changes happened since the checkpoint? |
| Authoritative state/API | Live state managed by the authoritative source | What does the resource actually look like now? |
| IDP projection | Copy serving portal/workflows/search | How far has the IDP verified and synced? |

A `deployment.completed` webhook may contain only a deployment ID. The IDP uses it to wake an adapter, then calls the provider API to read state, revision, resource UID, and health. When a provider exposes a change feed, workers can pull all changes since the latest cursor instead of reading only the object named in the webhook.

**Never treat a notification payload as a complete snapshot** unless the provider contract explicitly specifies snapshot/version semantics and guarantees them. For critical operations, record source references and verification timestamps.

## 3. Selecting the Source of Truth Per Data Category

A system may have many sources, yet each field or domain fact needs a clear authority.

| Data | Potential Authority | Role of Webhooks |
| --- | --- | --- |
| Repository ID, default branch, Git visibility | Git provider | Signals repository changed |
| Service owner under internal governance | Service catalog / ownership workflow | Raises drift/proposal signals |
| Build status and artifact digest | CI provider + artifact registry/provenance | Signals pipeline transitions |
| Deployment rollout/replica health | Kubernetes or deployment controller | Wakes observers |
| Cloud database state/UID | Cloud control plane | Signals operation/resource transitions |
| User/group membership | Identity provider | Signals directory changes |
| Production approval | Approval/policy system | Never inferred from build webhooks |
| Desired configuration | IDP catalog/policy or chosen GitOps source | Signals revision changes |

Do not pick a single global authority for every field. For example, a Git provider may be authoritative for repository metadata while having no authority over internal team ownership. Kubernetes is authoritative for observed pod state, while desired replicas may be governed by a GitOps controller.

When two sources disagree, never automatically pick the newest timestamp. Use the authority matrix, resource identity, revisions, and policies; if unresolved, flag drift/`NEEDS_REVIEW`.

## 4. Hybrid Sync Model: Webhooks + Change Feeds + Reconciliation

A resilient architecture typically combines three paths:

1. **Fast webhooks:** wake workers, persist in inbox, attach aggregate ID and trigger reason.
2. **Incremental change feeds/polling:** read changes past cursors/watermarks to fill gaps.
3. **Full reconciliation:** periodically compare projections against source inventories to catch missing/extra/stale records.

~~~mermaid
flowchart TD
    WH["Provider webhook"] --> IN["Verify + durable inbox"]
    IN --> Q["Refresh queue"]
    FEED["Change feed / polling"] --> Q
    TIMER["Scheduled reconciliation"] --> Q
    Q --> SCH["Fair scheduler + rate limiter"]
    SCH --> READ["Read authoritative API"]
    READ --> NORM["Normalize + validate revision"]
    NORM --> CAS["Conditional projection update"]
    CAS --> CAT[("Catalog / inventory projection")]
    CAT --> PORTAL["Developer portal / workflows"]
    READ --> AUDIT["Sync evidence + audit"]
~~~

Webhooks minimize latency; feeds/polling catch up; reconciliation checks completeness. Because multiple paths can trigger refreshes for one resource, upserts/refreshes must be idempotent and coordinated per aggregate.

## 5. Aggregate Identification and Ordering Keys

Event ordering only makes sense within a single aggregate, such as one repository, pipeline run, deployment, or cloud resource. Never try to force every event across an entire provider into a single global order.

Illustrative aggregate key:

~~~text
aggregateKey = provider + account + resourceType + immutableResourceId
~~~

Use immutable provider IDs or UIDs instead of display names, mutable URLs, or reusable resource names. For pipeline events, the aggregate can be `project + pipeline + run ID`; do not lump independent runs into a single aggregate.

| Aggregate | Stable Key | Example Changes |
| --- | --- | --- |
| Repository | provider installation + repository ID | rename, transfer, archive |
| Pipeline run | project ID + run ID | queued, running, completed |
| Deployment | cluster/account + deployment UID | progressing, available, failed |
| Cloud resource | account + region + provider UID | creating, available, deleting |
| Identity object | directory/tenant + immutable object ID | member added, group changed |

If an event lacks full identity, resolve it via integration bindings and authoritative lookups. Never match resources by name alone, since two tenants can share names or new resources can reuse deleted names.

## 6. Sequences, Revisions, and Versions: Preventing State Regression

Prefer meaningful ordering signals provided by the source:
- Monotonic sequence numbers within a stream/aggregate.
- Resource versions or generations.
- ETag/version tokens.
- Change-feed cursors tied to snapshots.
- Pipeline run/deployment attempt revisions.

Never assume every provider offers gapless or global sequences. Some versions compare only within one resource; some opaque tokens cannot be incremented or compared.

When source revisions are ordered, apply compare-and-set style conditions:

~~~sql
UPDATE resource_projection
SET observed_state = :new_state,
    source_revision = :new_revision,
    observed_at = now()
WHERE tenant_id = :tenant_id
  AND provider_resource_id = :resource_id
  AND source_revision < :new_revision;
~~~

This is SQL pseudocode. Define revision types and compare strictly per contract; never run lexicographical string comparisons on numeric revisions or opaque tokens. If revisions match yet payloads differ, record a conflict and re-verify. If revisions lack ordering, read authoritative state and apply state machines/preconditions rather than comparing arbitrary timestamps.

## 7. Never Use Event Timestamps as Absolute Ordering

Timestamps typically differ:
- `occurredAt`: when the provider says the event happened.
- `publishedAt`: when the provider published the notification.
- `receivedAt`: when ingress received the request.
- `processedAt`: when the worker started/finished processing.
- `observedAt`: when the IDP read the authoritative API.

Clock skew, queue delays, retries, and timezones can deliver timestamps out of order. A later-arriving event is not necessarily newer; even a newer `occurredAt` does not guarantee a newer source revision if source clocks drift.

Use timestamps to measure latency/freshness and aid investigation. Use source sequences/revisions, generations, ETags, or authoritative re-reads to govern state transitions. If only timestamps exist, apply clock-skew tolerances and verify live state.

## 8. Ordering Strategies: Partition, Serialize, or Reconcile

Three common strategies:

| Strategy | How It Works | When It Fits | Limitations |
| --- | --- | --- | --- |
| Partition by aggregate | Same aggregate routes to one queue partition | Brokers supporting keyed ordering | Retries/rebalances still require version guards |
| Per-aggregate serialization | Distributed lock/lease per resource | Mutations requiring strict sequence | Lowers throughput for that aggregate |
| Optimistic concurrency | CAS via revision/ETag | Providers with versions/preconditions | Conflicts require re-read/retry |
| State machine | Permits valid transitions only | Pipeline/deployment lifecycles | Requires explicit transition definitions |
| Latest-state refresh | Events merely wake; worker reads latest state | Notification webhooks lacking ordered feeds | May skip intermediate transitions |
| Reconciliation | Compares source vs. projection and repairs drift | Catch-up/completeness | Does not replace audit logs if every transition matters |

Intermediate events need not all be processed if the goal is current-state projection. For example, a delayed `RUNNING` after `SUCCEEDED` can simply be audited as stale and skipped. However, if events form a financial/audit ledger or every transition carries business meaning, consume ordered event logs strictly per contract.

## 9. Webhook Gap Detection: Spotting Delivery Gaps

Distinguish:
- Provider delivery IDs and retry histories.
- Stable occurrence event IDs.
- Stream sequences or change cursors.
- Ingress receipts and durable inbox commits.
- Consumer projection updates.

If a provider supplies gapless sequences within a scope, the IDP can spot gaps: receiving 100, 101, and 104 suggests 102–103 may be missing. However, sequences may be filtered, partitioned, or reset; treat missing numbers as gaps only when the contract guarantees continuity within that scope.

When a gap appears:
1. Record observed sequence/cursor and aggregate scope.
2. Mark the projection/stream `DEGRADED` or `CATCHING_UP`.
3. Request the change feed starting from the last committed sequence.
4. If the cursor remains valid, replay missing changes.
5. If the cursor expired or sequences cannot recover, launch a snapshot/full resync.
6. Never fabricate dummy events to fill sequence numbers.
7. After catching up, run reconciliation and update `lastVerifiedAt`.

If a provider lacks sequences or delivery histories, lost webhooks cannot be proven from ingress metrics alone. Use periodic lists/change feeds and inventory comparisons to catch divergence.

## 10. Cursors and Watermarks: Durable Sync Progress

Change feeds may return opaque cursors. Cursors are provider-issued checkpoints; clients store them verbatim without decoding or computing values. Watermarks can be timestamps/sequences when providers define clear semantics.

Checkpoints should bind to:
- Provider, integration, tenant, account/project scope.
- Feed name, filters, sorting, API version, and page size.
- Cursor or watermark.
- Snapshot ID/revision if available.
- Scan generation and checkpoint version.
- Last committed event/resource key.
- `lastReceivedAt`, `lastAppliedAt`, `lastVerifiedAt`.
- Status: `RUNNING`, `CAUGHT_UP`, `EXPIRED`, `FAILED`, or `PARTIAL`.
- Lease/fencing tokens and retry metadata.

Advance cursors only after all records prior to the cursor have durably persisted. If a consumer crashes after persisting records but before committing the cursor, replaying must stay safe via upserts/dedup. Committing cursors before records risks losing changes permanently.

### Cursor Expiry

Cursors can expire due to change-feed retention limits. When a provider returns cursor expired/invalid:
- Never retry the old token indefinitely.
- Mark the old scan generation `EXPIRED/INCOMPLETE`.
- Start a new generation from a snapshot/full list per contract.
- Deduplicate by immutable resource ID and revision.
- Never mix data from two snapshots without tracking generation.
- After full scan, reconcile missing/extra records and establish a fresh checkpoint.

## 11. Snapshot Bootstraps Must Not Race with Change Feeds

When installing a new integration, the IDP needs an initial full inventory. Simply listing a snapshot and subscribing to the change feed afterward risks losing changes made in between.

A sound flow when the provider supports snapshot cursors:
1. Open a snapshot or obtain starting cursor `C0`.
2. Read the entire snapshot bound to `C0`.
3. Commit projections and the snapshot checkpoint.
4. Replay the change feed from `C0` up to the present.
5. Apply changes by revision/UID.
6. Reconcile and declare `CAUGHT_UP`.

~~~mermaid
sequenceDiagram
    participant I as IDP sync worker
    participant P as Provider
    participant D as Projection DB

    I->>P: Start snapshot / get cursor C0
    P-->>I: Snapshot ID + C0
    loop Pages in snapshot
        I->>P: Read next snapshot page
        P-->>I: Records + next page token
        I->>D: Upsert records + page checkpoint
    end
    I->>P: Read change feed from C0
    P-->>I: Changes C0..Cnow
    I->>D: Apply by revision and commit cursor
    I->>D: Mark initial sync CAUGHT_UP
~~~

If the provider does not support snapshot cursors:
- Record scan start timestamp `T0`.
- List inventory with an overlap window around `T0` per API support.
- After the scan, read changes since `T0` or re-list resources with `updatedAt >= T0`.
- Deduplicate and compare revisions.
- Run an extra reconciliation pass.
- Document best-effort guarantees and freshness; never claim snapshot consistency.

## 12. Incremental Sync and Full Reconciliation

| Mechanism | Scope | Purpose |
| --- | --- | --- |
| Webhook refresh | Single referenced resource/aggregate | Low latency |
| Incremental feed | Changes since cursor/watermark | Efficient catch-up |
| Targeted poll | Single pending operation/resource | Progress verification |
| Periodic full scan | Full scope | Detect missing/extra records |
| Repair scan | Identified broken scopes/records | Projection recovery |
| Audit/reconciliation | Compare state against authority | Detect drift and stale data |

Incremental sync is cheaper yet depends on cursor retention and event completeness. Full scans spend more quota yet catch dropped events, deleted resources, or mislinked mappings. Choose cadence based on freshness SLOs, API costs, criticality, and quotas; avoid running continuous full scans needlessly.

Reconciliation must enforce rate limiters, concurrency caps, tenant fairness, and checkpoints. A repair sweep must never starve foreground deploy/provisioning quotas.

## 13. Handling Deletions: Tombstones, Absence, and Eventual Consistency

A resource absent from one page is not necessarily deleted. APIs may filter, paginate mid-flight, revoke permissions, or lag behind eventual consistency.

Conclude deletion only with solid evidence:
- Provider emits an explicit delete event with a trusted resource UID/revision.
- Change feed includes a tombstone/delete record.
- API returns `404` under verified semantics and past the consistency window.
- A complete full scan succeeds across the full scope with full permissions and list completeness guarantees.

Tombstones preserve memory of deleted resources:

~~~json
{
  "providerResourceId": "db-71",
  "resourceUid": "uid-71",
  "deletedAt": "2026-12-01T10:15:00Z",
  "sourceRevision": 42,
  "deletionSource": "provider-change-feed",
  "syncGeneration": 9
}
~~~

Retain tombstones long enough to prevent old events from resurrecting deleted resources. If the same name is recreated with a different UID, treat it as a brand-new resource. Never wipe projections solely on a single read timeout, 403, or partial scan.

## 14. Webhook Refresh Queues: Coalesce Signals, Read Latest State

If one resource generates 30 webhooks in a minute, the IDP does not need 30 API calls. For current-state projections, coalesce by aggregate key:
- Persist each event/inbox record for audit and dedup.
- Enqueue the aggregate key into a refresh queue.
- If the key is already pending, increment a dirty generation or mark it needing another refresh.
- Worker reads the latest authoritative state once.
- After committing, check the dirty generation; if newer events arrived during the read, schedule another pass.

~~~text
onWebhook(event):
    persistInbox(event)
    markAggregateDirty(event.aggregateKey, event.sourceRevision)

refreshWorker(key):
    generation = claimDirtyGeneration(key)
    current = readAuthoritativeState(key)
    applyIfNewer(current)
    if dirtyGeneration(key) > generation:
        enqueue(key)
~~~

Pseudocode. Coalescing cuts request volume and backlogs, yet suits only current-state projections. If every event represents a non-skippable business transition, consumers must process ordered event logs sequentially.

Never clear the dirty marker before the refresh commits. If webhooks arrive while a worker is reading, a generation counter or dirty flag version ensures a follow-up pass runs.

## 15. Incremental Change-Feed Sync Algorithm

An incremental sync loop should follow a clear sequence:

1. Load current checkpoint per integration/account/feed.
2. Acquire a lease so only one worker owns the stream scope.
3. Read a page from the committed cursor.
4. Validate each record's scope, schema, source identity, and revision.
5. Upsert projection or tombstone via conditional updates.
6. Record any per-item errors/partial states.
7. Commit record changes and next cursor atomically if sharing a database.
8. Continue to the next page up to batch/deadline bounds.
9. Mark `CAUGHT_UP` when the provider signals no further pages.
10. If backlog remains, persist `nextAttemptAt` and resume in the next worker run.

~~~typescript
async function syncFeed(scope) {
  let checkpoint = await store.loadCheckpoint(scope);

  while (!checkpoint.done) {
    const page = await provider.readChanges({
      scope,
      cursor: checkpoint.cursor,
      limit: 200
    });

    await store.transaction(async tx => {
      for (const change of page.items) {
        await applyChangeConditionally(tx, change);
      }

      await tx.saveCheckpoint({
        scope,
        cursor: page.nextCursor,
        generation: checkpoint.generation,
        status: page.nextCursor ? "RUNNING" : "CAUGHT_UP"
      });
    });

    checkpoint = await store.loadCheckpoint(scope);
  }
}
~~~

Pseudocode; production requires bounded pages per invocation, cancellation, rate limiters, retry budgets, and leases/fencing. If a page contains failing records, checkpoint policies must prevent skipping unprocessed items: persist item errors in batch state, or advance cursors only once all records are processed or safely quarantined.

## 16. Polling Fallback: When Providers Lack Webhooks or Change Feeds

Some providers offer only list/get APIs. Polling then becomes the primary sync mechanism:
- Poll using `updatedSince`/filters if semantics are reliable.
- Apply an overlap window to reduce boundary misses.
- Sort by `updatedAt + immutable ID` where APIs support it.
- Deduplicate by resource ID + source revision.
- Paginate fully and checkpoint.
- Run periodic full scans to verify completeness.
- Persist the last successful poll timestamp and per-resource observation timestamps.

Illustrative overlap window:

~~~text
pollFrom = lastSuccessfulWatermark - overlapDuration
pollTo = providerCurrentTime
~~~

With a 10-minute overlap, each poll re-reads a trailing slice of recent updates. Real overlap durations depend on provider consistency, mutation frequency, clock skew, quotas, and latency. Overlaps lower risk without guaranteeing completeness if late updates exceed the window; full reconciliation remains necessary.

Never rely solely on local clocks as watermarks if providers supply source timestamps. When providers lack `updatedSince`, schedule full paginated lists and compare versions/hashes, optimizing with targeted polling for pending resources.

## 17. Checkpoints and Projections Must Commit in the Right Order

In incremental feeds, advancing a cursor before saving projections risks losing changes permanently on crash. Committing projections before cursors means a crash causes feed replays to reprocess records; therefore upserts and conditional revisions must be idempotent.

When sharing a database, commit projections/tombstones, per-item outcomes, and checkpoints in a single transaction. Across separate stores, maintain a durable sync journal or replay-safe design.

| Crash Point | Expected Behavior |
| --- | --- |
| Before fetching page | Resume from committed cursor |
| After fetch, before transaction | Re-fetch same page |
| Mid-transaction | Roll back both projection and checkpoint |
| After commit, before worker ACK | Replay page; conditional upsert prevents regression |
| After checkpoint, before event publish | Outbox/journal guarantees publish/replay |
| Worker lease expires | New worker takes over; fencing blocks stale commits |

Never assume "exactly-once page processing." Build for at-least-once replay, idempotent application, and durable checkpoints.

## 18. Reconciliation Algorithm: Comparing Sources and Projections

Reconciliation can run per provider account, tenant, resource type, or partition:

1. Start a new scan generation, recording scope/filters/snapshot/time.
2. Read the full authoritative inventory with pagination.
3. For each resource, upsert observed state if revision is newer.
4. Record `seenGeneration` or `lastSeenGeneration`.
5. After the scan completes, find projections in scope not seen in this generation.
6. Verify access rights, filters, pagination completeness, and source consistency.
7. Flag candidates as `MISSING/UNCONFIRMED` before deleting.
8. Re-verify via targeted GET or the subsequent scan.
9. Tombstone/delete projections only once evidence and policy are conclusive.
10. Publish generation, completeness, `lastVerifiedAt`, and unresolved difference counts.

A record missing from a partial or failed scan must never be marked deleted. If a provider returns 403 for one project, that scope is `UNKNOWN`; never conflate `UNKNOWN` with absence.

### Reconciliation States

| State | Meaning |
| --- | --- |
| `IN_SYNC` | Projection matches source per verified revision |
| `STALE` | Not refreshed within freshness window |
| `CATCHING_UP` | Replaying cursor/backlog |
| `MISSING_CANDIDATE` | Absent from one complete scan; awaiting verification |
| `DELETION_CONFIRMED` | Tombstone or authoritative deletion evidence |
| `PARTIAL` | Scan encountered item/scope errors |
| `UNKNOWN` | Insufficient permissions or source unavailable |
| `DRIFT` | Values differ; requires policy/owner decision |

Keep `UNKNOWN` strictly separate from `DELETED`. This prevents credential glitches or API outages from wiping valid resources out of the IDP catalog.

## 19. Tombstones, Resurrection, and Resource Identity

Delete events can arrive before create events due to reordering or resource ID reuse. Every resource needs an immutable UID/generation where providers support them.

- Tombstones record resource UID, source revision, deletion evidence, and sync generation.
- Stale events with revisions lower than a tombstone must not resurrect projections.
- Same-named resources with differing UIDs are distinct resources.
- If a provider reuses IDs, use incarnation/generation counters or authoritative re-reads to tell them apart.
- Tombstone retention must outlast webhook retries, feed replays, DLQ re-drives, and disaster recovery windows.

Never use names as identities. In Kubernetes, UIDs distinguish a deleted object from a newly created one in the same namespace/name. For cloud resources, use provider resource IDs/ARNs scoped by account/region plus incarnations as needed.

## 20. Retries, Backoff, and Circuit Breakers During Catch-Up

When a feed API returns 429/503, preserve the cursor and schedule retries per `Retry-After`/backoff policy. Retries must stay within the sync job's deadline and budget. Never spawn thousands of poll jobs while the provider is already rate-limiting.

- Retrying page reads is usually safe while cursors remain valid.
- Expired cursors require restart/resync per contract; never retry stale tokens infinitely.
- 401 may require refreshing credentials per policy.
- 403 usually indicates scope/permission issues; never blindly retry.
- 5xx/network timeouts may be transient.
- Parse/schema errors require quarantine/alerts; never retry infinitely.
- Circuit breakers halt calls to failing providers; half-open probes test recovery.
- Backpressure throttles admission and concurrency when queue age rises.

Waiting for capacity and retry delays both consume sync deadlines. When budget expires, mark `PARTIAL/NEEDS_ATTENTION`, keep checkpoints, and open a repair plan—never mark `CAUGHT_UP`.

## 21. Dead-Letter Queues and Controlled Re-Drive

Poison events or unparseable records can stall consumers. Dead-letter records need:
- Resolved source/integration/tenant scope.
- Event ID/resource ID, cursor/sequence, and payload hash.
- Schema version/decoder version.
- Error category, first/last failure, attempt count.
- Checkpoint/generation and correlation ID.
- Redacted payload or secure reference if allowed by policy.
- Re-drive status, operator/action reference, and timestamp.

Re-driving must verify:
1. Source and signatures/evidence remain valid.
2. Schema/decoder fixes are deployed.
3. Events are not stale or superseded.
4. Dedup/idempotency states and external side effects.
5. Re-application stays strictly inside the same tenant/account scope.
6. Audits record who re-drove and the outcome.

Never advance a stream checkpoint past a poison record if doing so drops subsequent changes silently. Quarantine the item, record a gap marker, and proceed with independent records only when ordering/authority contracts permit.

## 22. Webhook Subscription Health: Catching Broken Notification Channels

Providers can disable webhook subscriptions due to invalid secrets, endpoint timeouts, quotas, or removed configs. IDPs must monitor **subscriptions**, not just ingress traffic:
- Store subscription ID, callback URL reference, event types, and provider account.
- Track subscription expiration/renewal.
- Periodically query provider APIs to confirm subscriptions remain active.
- Track last delivery/successful receipt where exposed by providers.
- Send test events or challenges where supported.
- Alert on inactive subscriptions, expiring secrets, or rising delivery failures.
- Recreate/renew subscriptions via audited, least-privilege workflows.

If a provider lacks delivery-check APIs, combine heartbeats/test events with periodic reconciliation. Never treat "no webhooks in 1 hour" as an outage if the aggregate had no changes; correlate subscription state, expected activity, and source polling.

## 23. Freshness and Completeness Are Two Different SLOs

Developers need to know both how fresh the catalog is and how complete its coverage is.

| Metric | Meaning | Illustrative Target Example |
| --- | --- | --- |
| Event-to-observed latency | Provider event → authoritative read | p95 under 60 seconds |
| Projection freshness | Age since last verification | p95 under 5 minutes |
| Change-feed lag | Cursor/sequence distance behind source head | Under 2 minutes |
| Reconciliation completeness | Scopes scanned and verified cleanly | 99.9% daily |
| Unknown scope ratio | Inventory unverified due to perms/outages | Below chosen operational threshold |
| Catch-up recovery time | Backlog recovery duration post-outage | Per integration RTO/SLO |
| Stale regression count | Number of backward state overwrites | Zero |

Numbers above are examples only, not defaults for any provider. Set SLOs by criticality, quotas, and developer expectations. Never conflate freshness with completeness: recently refreshed data can still miss resources; yesterday's complete scan may already be stale today.

The portal can show `lastVerifiedAt`, sync status (`IN_SYNC/STALE/CATCHING_UP/PARTIAL/UNKNOWN`), and source references so developers gauge confidence accurately.

## 24. Multi-Tenant Fairness and Quotas During Reconciliation

Running full scans across many tenants can burn provider quotas. Schedulers need:
- Global provider/account budgets.
- Per-tenant concurrency and request budgets.
- Reserved capacity for foreground deploys/provisioning.
- Fair queuing or weighted round-robin.
- Page/item/byte/duration caps per scan.
- Adaptive scheduling based on freshness SLOs and queue age.
- Pausing/throttling background scans on 429s, open circuits, or rising foreground latency.

Never configure independent per-worker local rate limiters when provider quotas are shared. Aggregate replicas and concurrent scans must fit within true quota scopes. One large tenant must never monopolize a shared provider integration's capacity.

## 25. Source-Side Outbox and CDC: Boosting Event Publication Reliability

When the IDP owns an emitting system, transactional outboxes prevent dual-writes: update domain state and write outbox rows in one transaction, then relay to publish. When sources support CDC, reading database change logs beats relying on best-effort webhooks.

However:
- Outbox relays can publish duplicates after ACK loss; consumers still deduplicate.
- CDC requires managing log retention, replication slots, schema evolution, and offsets.
- Database restores/offset rewinds can replay records; idempotency remains vital.
- Event logs/CDC do not replace authoritative re-reads when external resources need verification.
- For third-party providers owning their state, the IDP cannot inject outboxes into vendor databases.

Pick mechanisms based on source ownership, delivery contracts, and latency/completeness goals.

## 26. Preventing Sync Loops and Feedback Loops

A mutation written to a provider by the IDP can emit a webhook right back to the IDP. If consumers mistake it for a new external change and write again, infinite sync loops occur.

Prevent with:
- Correlation/causation IDs for IDP-initiated operations.
- Desired revisions/operation keys.
- Actor/source metadata.
- Desired vs. observed comparisons.
- Conditional updates triggered only on meaningful differences.
- Provider request IDs/resource UIDs linking callbacks to commands.
- Loop detection/max propagation depth where event chains can cycle.

Never ignore every event triggered by a service account; those might carry real drift or out-of-workflow mutations. Verify origin and expected operation, then verify state. Suppress follow-up writes only once proven to reflect the exact intended mutation.

## 27. End-to-End Example: Git Webhook Lost During Ingress Outage

1. Git provider emits `repository.renamed`, while ingress is down.
2. Provider exhausts its delivery window; the IDP has no inbox record.
3. Ingress recovers and subscription health checks report active.
4. Scheduled incremental feed reads changes from the last committed cursor.
5. Change feed returns the rename event or a newer resource revision.
6. Adapter maps the immutable repository ID to the catalog entity.
7. Conditional projection update applies by revision.
8. Reconciliation verifies repository inventory and owner mappings.
9. Portal updates display name, `lastVerifiedAt`, and sync status.
10. Metrics record gap duration and recovery time.

If the provider lacks a change feed, a full inventory scan detects that the live name differs from the projection. The IDP updates the projection from authoritative GET/list calls and persists evidence. Do not fabricate missed webhooks if current-state sync suffices; if transition audits are needed, record reconciliation as the source rather than faking an event.

## 28. End-to-End Example: Out-of-Order Deployment Events

CI/controller emits:
- Attempt 3: `RUNNING`, revision 8.
- Attempt 3: `SUCCEEDED`, revision 10.
- Attempt 2: `FAILED`, revision 7 arrives late.

IDP steps:
1. Resolve deployment/pipeline aggregate and attempt ID.
2. Verify source revision and authoritative run state.
3. Apply revision 10 if attempt 3 remains the desired/current attempt.
4. Record revision 7 as `STALE` in audit without overwriting state.
5. Query deployment controller to verify rollout/health.
6. Declare `READY` only when deployment states and policy checks pass.
7. Reconciliation continues checking desired vs. observed drift.

Build `SUCCEEDED` does not equal deployment `READY`. Each lifecycle boundary maintains its own authority and transitions.

## 29. Metrics and Audits for Sync Correctness

| Metric | Question |
| --- | --- |
| `webhook_delivery_received_total{source,type}` | How many notifications reached ingress? |
| `webhook_delivery_lag_seconds{source}` | How delayed are incoming events? |
| `webhook_subscription_status{provider}` | Are subscriptions still active? |
| `sync_feed_cursor_lag{provider,feed}` | How far behind is the feed cursor? |
| `sync_cursor_expired_total{provider,feed}` | Are cursor expirations climbing? |
| `sync_gap_detected_total{provider,scope}` | Were confirmed sequence gaps spotted? |
| `sync_reconciliation_scans_total{provider,result}` | Are scans completing, partial, or failing? |
| `sync_records_missing_total{provider,type}` | Are projections missing resources? |
| `sync_records_extra_total{provider,type}` | Do projections retain absent resources? |
| `sync_stale_updates_rejected_total{provider,type}` | How many stale updates were blocked? |
| `sync_tombstones_total{provider,type}` | How many deletions were verified? |
| `sync_checkpoint_age_seconds{provider,feed}` | How old are checkpoints? |
| `sync_projection_freshness_seconds{provider,type}` | How old is portal data? |
| `sync_catchup_duration_seconds{provider}` | How long does backlog recovery take? |
| `sync_partial_scopes_total{provider,reason}` | Which scopes remain unverified? |

Keep labels low-cardinality; never put raw cursors, resource UIDs, tenant IDs, or event IDs into metric labels. Controlled audit/log/trace stores record scan generations, cursor hashes, aggregate IDs, source revisions, provider request IDs, received/observed timestamps, sync outcomes, and quarantine reasons.

## 30. Runbook: Lost Webhooks or Inactive Subscriptions

1. Identify provider, integration/account, event types, and suspected loss window.
2. Check subscription status, expiration, endpoint, secrets/certificates, and provider delivery logs.
3. Check ingress health, signature failures, 4xx/5xx, queue lag, and durable inbox commits.
4. Check whether the provider offers a change feed, audit log, or change-listing API since checkpoint.
5. If cursors remain valid, run incremental catch-up from the committed cursor.
6. If cursors expired or no feed exists, launch a full reconciliation generation.
7. Throttle concurrency/rates to respect quotas and protect foreground operations.
8. Upsert by immutable ID/revision; handle tombstones and owner mappings.
9. Verify missing candidates via targeted GETs or a subsequent scan before deleting.
10. Update `lastVerifiedAt`, completeness, and sync status; alert if scopes remain `UNKNOWN/PARTIAL`.
11. Repair subscriptions/secrets/endpoints and monitor delivery health post-recovery.
12. Document recovery duration, repaired record counts, and root cause.

## 31. Runbook: Delayed Events or State Regression

1. Gather aggregate ID, event ID, source revision/sequence, `occurredAt`, `receivedAt`, and `appliedAt`.
2. Verify provider contract: are revisions ordered within this scope, or can they reset/filter?
3. Compare event revision against projection revision and an authoritative GET.
4. Check attempt/generation/UID to avoid confusing old resources with new ones.
5. If the event is stale, audit and refuse state regression.
6. If the event reflects unverified side effects, query authoritative state.
7. If sequences/cursors are missing, run targeted refreshes or incremental feeds.
8. Check worker partitions/leases and optimistic concurrency conflicts.
9. Reconcile the aggregate afterward; expose `PARTIAL/STALE` if evidence remains insufficient.
10. Add tests covering out-of-order arrivals, clock skew, and concurrent workers.

## 32. Synchronization Fault Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Webhook lost during ingress outage | Change feed/full scan discovers changes |
| Provider retries expire before ingress recovers | Reconciliation still catches up |
| Webhook overlaps with scheduled poll | Single idempotent projection effect |
| Revision 10 arrives before revision 8 | Revision 8 never regresses state |
| Newer event timestamp with older revision | Timestamp never overrides revision |
| Cursor commits prior to projection | Test must fail; transaction blocks losing records |
| Crash after projection commit before cursor commit | Safe replay, zero regression |
| Expired cursor | Opens generation resync; never loops on stale token |
| Snapshot and feed mutate concurrently | Bootstrap cursor misses zero changes |
| Full scan hits 403 on one scope | Scope marked `UNKNOWN/PARTIAL`; zero deletions |
| Resource absent from a single page | Never concludes deleted |
| Explicit tombstone arrives, then old create arrives | Never resurrects old resource |
| Same-named resource gets new UID | Recognized as distinct new resource |
| Provider returns 429 during catch-up | Honors `Retry-After` and backpressure |
| Poison event in feed | Quarantined with gap marker/re-drive |
| Worker lease expires while stale worker continues | Fencing/CAS blocks stale commit |
| Webhook subscription disabled | Health monitor detects and alerts |
| IDP update echoes webhook back | Correlation/desired state prevents feedback loop |
| Concurrent multi-tenant full scans | Fairness and global quotas upheld |
| Provider API outage during reconciliation | Never marks complete/deleted |

## 33. Scenario Exercises

### Exercise 1 — Ingress Outage

A repository rename webhook is lost because ingress failed for 30 minutes while the provider retried for only 10 minutes. How does the IDP recover?

**Hint:** check subscription health, pull change feed from the committed cursor; if unavailable, run full inventory reconciliation and authoritative GETs. Never assume the provider keeps retrying.

### Exercise 2 — State Regression

`SUCCEEDED` revision 10 was applied; `RUNNING` revision 8 arrives afterward. What does the consumer do?

**Hint:** revision guards/state machines reject stale updates and log stale audits; optionally read authoritative state to confirm.

### Exercise 3 — Conflicting Timestamps

A late-arriving event carries a newer `occurredAt` yet a lower source revision. Which signal wins?

**Hint:** trustworthy source revisions beat timestamps. Timestamps primarily measure latency; verify authority and aggregate scope.

### Exercise 4 — Expired Cursor

The feed cursor expires after a 7-day outage, leaving the checkpoint on an old page. How to recover?

**Hint:** mark old generation incomplete, open a new snapshot/full resync, deduplicate by UID/revision, and reconcile before declaring caught up.

### Exercise 5 — Resource Vanishes from Scan

A repository is absent from a scan while one organization returns 403. Delete it from the catalog?

**Hint:** no. Unreadable scopes are `UNKNOWN/PARTIAL`, not absence/deletion. Restore permissions and rescan.

### Exercise 6 — Snapshot Race

A repository is created after a snapshot begins yet before it finishes. How to avoid missing it?

**Hint:** bind snapshot cursor `C0` and replay the change feed from `C0`; if unsupported, use overlap windows + second pass + full reconciliation and document best-effort semantics.

### Exercise 7 — Delete Then Recreate with Same Name

Old resource UID A is deleted; a new resource with the same name and UID B is created. How do projections handle this?

**Hint:** tombstone UID A; create a distinct record for UID B. Never use display names as identities.

### Exercise 8 — Webhook Storm

One repository emits 100 events in 20 seconds, each triggering a GET. How do you reduce load?

**Hint:** coalesce refreshes per aggregate, track dirty generations, perform latest-state reads, and apply rate limiters; retain inbox/audit events if semantics require.

### Exercise 9 — Full Reconciliation Exhausts Quota

Background scans push foreground deploys into 429 errors. What must the scheduler change?

**Hint:** global provider budgets, reserved foreground capacity, tenant fairness, scan budgets, and adaptive concurrency.

### Exercise 10 — Feedback Loop

The IDP updates metadata, and the provider immediately sends a webhook reflecting that exact mutation. How do you stop loops without missing real drift?

**Hint:** correlation/causation IDs, operation keys, desired revisions, and desired/observed comparisons; suppress only when verified as the exact intended mutation.

## 34. Resilient Sync Implementation Checklist

1. Assign authority per field/domain fact.
2. Treat webhooks as notifications unless contracts guarantee snapshot semantics.
3. Persist durable inboxes and deduplicate events by scope.
4. Use immutable resource IDs/UIDs and aggregate keys.
5. Prefer source sequences/revisions/generations/ETags; never order by receive time.
6. Separate `occurredAt`, `publishedAt`, `receivedAt`, `processedAt`, and `observedAt`.
7. Use partitioning/serialization/CAS/state machines matching ordering needs.
8. Implement change feeds/cursors or polling fallbacks.
9. Commit checkpoints only after projection records commit.
10. Design gapless snapshot bootstraps paired with change feeds.
11. Use overlap windows when providers support only timestamp polling.
12. Combine incremental sync with periodic full reconciliation.
13. Distinguish `IN_SYNC`, `STALE`, `CATCHING_UP`, `PARTIAL`, `UNKNOWN`, and `DELETED`.
14. Use tombstones to block stale events from resurrecting deleted resources.
15. Delete projections only after complete scans and strong deletion evidence.
16. Coalesce webhook refreshes when only current-state projections are needed.
17. Enforce bounded retries, `Retry-After`, circuit breakers, and backpressure.
18. Manage poison events, DLQs, and controlled re-drives.
19. Monitor subscription health, secret expiry, and delivery histories.
20. Publish freshness and completeness SLOs separately.
21. Enforce fair scheduling and global provider quotas for reconciliation.
22. Prevent feedback loops via correlation and desired-state comparisons.
23. Emit metrics for cursor lag, gaps, stale updates, partial scans, and recovery time.
24. Maintain runbooks for lost webhooks, cursor expiry, state regressions, and permission gaps.
25. Test crashes, reordering, replays, delete/recreate, snapshot races, and provider outages.
26. Explicitly document guarantees whenever providers lack sequences, change feeds, or snapshots.

## Key Takeaways

**Webhooks deliver speed; reconciliation delivers correctness and recoverability.** Notifications are not sources of truth; revisions/sequences and authoritative reads block state regression; cursors/checkpoints enable catch-up; snapshot bootstraps and overlap windows curb races; tombstones guard deletions; full reconciliation recovers missed changes; and freshness/completeness metrics tell developers how trustworthy the catalog really is.

For an Internal Developer Platform, **ingest webhooks durably → wake per-aggregate refreshes → read authoritative state/change feeds → apply conditional revisions → commit projections with checkpoints → catch up across gaps → reconcile periodically → verify deletions and surface sync health**. Thus Git, CI, Kubernetes, cloud, and identity integrations keep service catalogs and workflows accurate even when webhooks are lost, delayed, duplicated, or out of order.
