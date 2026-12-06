# Distinguishing Service Restoration from Data Recovery Completion

A service can accept requests again, pass health checks, and allow users to log in while underlying data remains missing, stale, duplicated, or unreconciled. Conversely, data may be fully restored and verified in an isolated environment while the service still cannot open because routing, permissions, capacity, or dependencies aren't ready. These two states relate closely yet are not synonymous.

In incident management, declaring an incident resolved as soon as the API returns 200 risks overlooking ACKed-but-missing transactions, partner-captured payments, un-replayed events, or unverified tenant data. Waiting until every secondary dataset and report finishes before restoring any user journey can prolong an outage needlessly. The team must clearly define **which service level has been restored**, **which data has been proven right**, **what remains uncertain**, and **who owns residual work**.

This lesson belongs to the **Data Incidents** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It teaches how to separate service restoration from data recovery completion; coordinate two aligned workstreams; reopen services in controlled tiers; verify completeness, correctness, durability, and freshness; manage uncertain transactions; classify restored, rebuilt, reconstructed, unknown, or accepted-loss data; pass recovery gates; communicate accurately; hand off monitoring; and close incidents on solid evidence.

> **Principle:** Service restoration proves a journey is permitted to operate within accepted risk. Data recovery completion proves in-scope data satisfies committed integrity, completeness, consistency, and freshness criteria. **You may reopen parts of a service before all data recovery completes, provided you explicitly document scope, limits, risks, owners, and stop conditions.**

Severity levels, timestamps, datasets, and examples here are illustrations. They never replace SLOs, RPO/RTO, data policies, legal obligations, or organizational approval authorities. Any decision to enable writes, replay, repair, accept data loss, or declare resolved must follow proper authority with evidence and a decision log.

## 1. Two Distinct Outcomes: Working Service vs. Trustworthy Data

### 1.1. What Is Service Restoration?

Service restoration brings one or more service journeys back to a defined operational level—either full service or controlled degraded mode.

Typical evidence includes functioning ingress, routing, authentication, and authorization; APIs or workers processing permitted request types; databases/dependencies meeting required availability; SLIs (availability, latency, error rate) back within bounds; stable capacity, queues, connection pools, and storage; end-to-end user journey checks passing; and degraded-mode limits published to users and support.

Service restoration answers: **Which journeys can users execute right now, under what conditions, and with what limitations?**

### 1.2. What Is Data Recovery Completion?

Data recovery completion concludes that data in incident scope has been restored or reconstructed, verified against contracts, and had discrepancies resolved.

Typical evidence includes identified system of record and recovery point; trustworthy backup/replication/event lineage; classified ACKed and uncertain transactions; passing key sets, versions, relationships, and business invariants; reconciled payments, object storage, queues, CDC, and downstreams; explicitly logged missing, duplicate, mismatch, unknown, and accepted-loss items; audited repairs/replays with post-action checks; and owners, deadlines, and re-escalation triggers for unfinished work.

Data recovery completion answers: **Which data is verified, against what criteria, and what remains unknown or risk-accepted?**

### 1.3. Comparison Table

| Aspect | Service Restoration | Data Recovery Completion |
|---|---|---|
| Focus | Ability to serve user journeys | Accuracy, completeness, and trustworthiness of data |
| Metrics | Availability, latency, error rate, successful journeys | Completeness, accuracy, consistency, durability, freshness |
| Evidence | Health checks, synthetics, canaries, routes, capacity | Recovery points, key/version diffs, ledgers, invariants |
| Scope | Can reopen selected features | Must specify tenants, tables, events, transactions, and time windows |
| Primary risk | Outage recurrence or broken degraded mode | Lost/duplicated/corrupted data, side effects, incomplete audits |
| Lead | IC and service/app/platform owners | Data owner, DBA, reconciliation lead, business owner |
| End state | Permitted journeys running stably | Data scope meets criteria or residual risk formally accepted |

A service can be partially restored while data recovery continues. Never misrepresent one state as the other.

## 2. Two-Workstream Model Within One Incident

### 2.1. Split Responsibilities, Keep One Incident Commander

Major data incidents typically run two parallel workstreams:

- **Service restoration workstream:** contain faults, restore infra, route traffic, open degraded modes, verify user journeys, and stabilize SLIs.
- **Data recovery workstream:** preserve evidence, select recovery points, restore/replay, reconcile, repair data, verify business invariants, and manage residual data risks.

One Incident Commander (IC) coordinates both, keeping one unified timeline and decision log. Each workstream has its own lead updating on the same cadence.

```mermaid
flowchart TD
    IC["Incident Commander"] --> S["Service restoration lead"]
    IC --> D["Data recovery lead"]
    S --> S1["Containment / capacity / routing"]
    S --> S2["Degraded mode / canary / user journeys"]
    S --> S3["Service SLI / stability"]
    D --> D1["Preserve evidence / choose recovery point"]
    D --> D2["Restore / replay / reconciliation"]
    D --> D3["Integrity / completeness / residual risk"]
    S1 --> G["Joint recovery decision gates"]
    S2 --> G
    S3 --> G
    D1 --> G
    D2 --> G
    D3 --> G
    G --> H["Monitoring / handoff / resolution"]
```

Two workstreams do not mean two independent incidents. A service change can generate new data; a data repair can alter service behavior. The IC maintains the shared picture.

### 2.2. Never Let One Workstream Declare Completion for Both

The service lead can confirm APIs, routing, and user journeys pass criteria. The data lead can confirm a set of tables/tenants is reconciled. The IC combines both inputs to update incident state per policy.

Example:

- Service: checkout is operating in read-only history mode with new orders queued durably.
- Data: outage-window transactions still leave 12 payment intents uncertain; ledger completeness cannot yet be concluded.

Accurate reporting says **checkout restored with limits; reconciliation of 12 payment intents remains open**. Never say "all data recovered."

### 2.3. Track States Separately

| Service State | Data State | Meaning |
|---|---|---|
| Down | At risk | Outage active and data may be impacted |
| Degraded | Investigating | Some journeys work; data scope being defined |
| Restored with limits | Recovering | Service usable; restore/replay/reconciliation ongoing |
| Stable | Partially verified | SLIs stable; some data domains verified |
| Stable | Residual reconciliation | Service stable; specific transactions/consumers/tenants need work |
| Restored | Verified for defined scope | Both service and defined data scope pass |
| Restored | Unknown / accepted risk | Service running while managed evidence gaps persist |

Never collapse both into one green/red indicator. Log state, scope, confidence, owner, and next review.

## 3. Why Can a Service Work Before Data Is Complete?

### 3.1. Services Touch Only a Slice of Data

An API may serve logins and profile views while payment ledgers or analytics remain unreconciled. Working journeys do not prove every data domain is right.

### 3.2. Caches and Read Models Can Mask Data Errors

Caches may serve valid-looking stale values briefly; search indexes may lag rebuilding; dashboards may still show pre-incident snapshots. Health checks rarely read the system of record.

### 3.3. Eventual Consistency

CDC or queues take time to catch up. If freshness fits the contract, the service may run with explicit stale-data labels and limits. If events were skipped or exceeded freshness SLOs, that is a data defect needing resolution.

### 3.4. External Side Effects Sit Outside the DB

Payment providers may have captured funds, emails sent, or shipments booked even if DB restore rolled back prior to those actions. The service runs while side effects await reconciliation.

### 3.5. New Data Created During Degraded Mode

When a service accepts new writes into durable queues, new intents must tie cleanly to the old recovery point. Upon reopening the DB, establish replay ordering and prevent collisions with old-source transactions.

## 4. Why Can Data Be Recovered While the Service Still Cannot Open?

Common scenarios:

- DB restored, yet app versions are schema-incompatible;
- Data integrity passes, yet DNS, proxies, or connection pools point wrongly;
- Credentials, KMS keys, certificates, or authorization lack readiness;
- Huge queue/CDC backlogs would overload systems if traffic opens;
- Target DB/volume capacity cannot handle full production load;
- Read paths work, yet write paths lack fencing or transaction boundaries;
- Payment, object, or identity dependencies remain unverified;
- Security containment forbids reconnecting yet;
- Synthetic tests or user journeys still fail.

That is why two gate sets are needed. **Passing data integrity does not auto-authorize opening the service**, just as green service health never proves data integrity.

## 5. Tiering Service Restoration States

### 5.1. Four Illustrative Service State Levels

| Level | Description | Permitted Actions |
|---|---|---|
| **S0 — Unavailable** | Journeys unresponsive | Containment, comms, recovery prep |
| **S1 — Degraded** | Subset of journeys work with limits | Read-only, queuing, tenant/feature limits per policy |
| **S2 — Restored with guardrails** | Priority journeys active under canaries/load caps | Gradual expansion tied to stop conditions and monitoring |
| **S3 — Stable service** | SLIs and user journeys stable over defined window | Operational handoff while data workstream continues |

This model is illustrative; map it to your organization's severity and service-state definitions.

### 5.2. Defining a Restored Journey

Never log "service restored" just because one endpoint works. Specify journeys (login, history lookup, order creation, payment, refund, file download); tenant/region/customer scope; operating mode (read-only, write-queued, limited write, normal); data freshness (real-time, delayed, snapshot as-of time); feature/quota/retry/manual-review restrictions; stop triggers (duplicates, mismatches, SLI breaches, queue age); and owner plus review time.

### 5.3. Read-Only Is Not a Harmless State

Read-only mode can mislead users if balances, inventory, or permissions are stale. Show explicit as-of timestamps, prevent users from treating unverified numbers as live truth, and block decisions relying on stale snapshots when business rules forbid it.

## 6. Tiering Data Recovery States

### 6.1. Data States to Track Separately

| Data State | Meaning | Evidence / Actions Needed |
|---|---|---|
| **At risk** | Potentially impacted; scope unclear | Preserve logs, backups, audits; bound blast radius |
| **Recovering** | Restore, replay, or rebuild underway | Log recovery point, input manifest, owner, progress |
| **Technically restored** | DB/storage booted and passed basic technical checks | Schemas, permissions, indexes, engine/recovery state |
| **Partially verified** | Slice of scope reconciled | Record checked tenants/tables/transactions and coverage |
| **Reconstructed** | Rebuilt from ledgers/events/partners | Log sources, methods, versions, approvals |
| **Verified for scope** | Defined scope passes completeness/correctness/invariants | Evidence, cutoffs, confidence, verifier |
| **Residual / unknown** | Evidence gaps or unfinished items remain | Owner, deadline, impact, re-escalation trigger |
| **Accepted loss / risk** | Losses or uncertainties formally accepted under authority | Business approval, impact, remediation/notice |

Never substitute technically restored for verified for scope. Never reclassify unknown as accepted loss just to close an incident—authorized sign-off is mandatory.

### 6.2. Data Recovery Can Combine Multiple Methods

- Backup/PITR restore;
- Projection/index/cache rebuild;
- Idempotent event replay;
- Reconstruction from ledgers or independent sources;
- Payment-provider/partner reconciliation;
- Selective repair with allowlists and version guards;
- Manual review or business compensation.

Record the method per data domain. One domain may be verified while another stays recovering.

### 6.3. Separating Complete from Acceptable

Residual data issues might not block service operations, provided the organization documents affected scope and counts/values; impact on customers, finances, compliance, and reporting; why immediate completion is impossible; remaining risk; who holds risk-acceptance authority; remediation plan and deadline; and incident-reopen triggers.

**Accepted risk does not equal data fully recovered.** Report them separately.

## 7. Defining Data Recovery Completion by Scope

### 7.1. Each Data Domain Needs a Completion Contract

| Domain | Example Completion Criteria |
|---|---|
| **Orders** | Complete key set up to cutoff; valid lifecycle states; zero out-of-contract duplicates |
| **Payments / ledgers** | Intents, captures, refunds, ledger postings, and provider references reconciled; uncertain transactions resolved |
| **Inventory** | Reservations, shipments, on-hand, and allocations match rules |
| **Customer / profiles** | Accurate owners/tenants; ACKed updates verified |
| **Objects / files** | Metadata, object IDs, versions, hashes/sizes, and retention match |
| **Identity / access** | Grants/revocations and policy versions accurate; revoked rights never restored |
| **CDC / search / caches** | Checkpoints, event sequences, freshness, and sink states meet contracts |
| **Analytics / reports** | Cutoffs, late events, transform versions, and source-transaction reconciliation clear |

Criteria require data/business owner confirmation. No single completeness threshold fits all data.

### 7.2. Separating Complete from Acceptable

Residual data issues may remain while service runs, yet require logging affected scope and counts/values; impact on customers, finances, compliance, and reporting; why completion waits; remaining risk; authorized risk acceptor; remediation plan and deadline; and reopen conditions.

**Accepted risk never means data fully recovered.** Report both states separately.

### 7.3. Never Hide Critical Domains Behind Averages

99.99% record match can still miss one high-value payment, one VIP tenant, or a wrongly restored access grant. Pair percentages with materiality and consequence breakdowns.

## 8. RPO/RTO Do Not Replace Integrity Criteria

### 8.1. RPO Covers Recovery Point; Integrity Covers Accuracy

RPO measures acceptable time-span of data loss under a defined scenario. It proves neither that every ACKed transaction survived nor that recovered data is corruption-free.

For example, a recovery point sits inside a 15-minute RPO, yet a payment ACKed earlier is absent. Time-wise the target passed; for durability and business correctness, a mismatch still requires investigation.

### 8.2. RTO Covers Service Time; Data Completion May Take Longer

If RTO targets priority journeys, a service may hit RTO in degraded mode while ledger or CDC reconciliation takes hours more. That is valid only when RTO definitions and service scope permit it.

Never alter RTO definitions post-incident to turn a miss into a pass. Log actual RTO per contract alongside separate timestamps for data recovery completion.

### 8.3. Four Timestamps to Record

- **`T_service_restored`:** when journeys pass service restoration criteria;
- **`T_data_verified`:** when mandatory data scope passes validation;
- **`T_residual_closed`:** when residuals are fixed or formally accepted;
- **`T_incident_resolved`:** when IC/approvers close the incident per policy.

These timestamps often differ. If residual data tasks spin off into problem/follow-up tracking, record links, owners, and deadlines.

## 9. Verifying Service Restoration

### 9.1. Technical Gates

- Ingress, DNS, proxies, service discovery, and certificates accurate;
- Authentication/authorization and secrets functional;
- App/DB versions compatible;
- DB roles, pools, and connection budgets sound;
- Queues, workers, CDC, and schedulers in approved states;
- CPU, memory, I/O, storage, network, and capacity stable;
- Zero legacy writers or unintended bypass routes;
- Monitoring, logs, traces, and alerts have coverage.

### 9.2. User Journey Gates

Synthetic tests must reflect real journeys with controlled side effects: logins and access checks; data reads showing accurate freshness/cutoffs; request/order creation in permitted modes; read-after-write per contract; payments or sensitive operations tested only via approved test/sandbox paths; file upload/download if in scope; and support/admin workflows plus audits.

A lone health endpoint returning 200 never substitutes for end-to-end journeys.

### 9.3. Stability Window

Pick windows aligned with traffic, workload types, and policy. Track latency, errors, saturation, queue age, retries, storage, replication, cache hit rates, and customer signals. Avoid one rigid minute count for all services.

Stability under low off-peak load does not prove recovery at normal capacity.

## 10. Verifying Data Recovery

### 10.1. Technical Data Gates

- Backup chains, WAL/log lineages, and recovery points valid;
- DBs, schemas, extensions, and permissions accurate;
- Indexes, constraints, and integrity checks pass;
- Replication/CDC checkpoints, sequences, and DLQs inspected;
- Key/tenant mappings and partition coverage verified;
- Snapshot consistency and cutoffs clear;
- Audit/transaction evidence preserved.

### 10.2. Business Data Gates

- Key-set completeness and duplicate checks pass;
- Versions, ordering, and sequences valid;
- Business invariants hold;
- Payment, order, inventory, identity, and object references reconciled;
- ACKed and uncertain transactions classified;
- External side effects assigned owners;
- Unknown, lost, and reconstructed sets logged and approved;
- User-visible data shows right states and freshness.

### 10.3. Coverage and Confidence

Log by tenant, table, partition, time window, transaction class, event stream, object version, and business invariant. Each conclusion cites source, consistency point, method, expected/compared/mismatch/unknown counts, telemetry freshness, and verifier.

Never claim "100% data recovered" without a defined denominator covering every in-scope domain.

## 11. Managing New Writes While Data Recovery Remains Open

### 11.1. Available Operating Modes

| Mode | Fits When | Conditions |
|---|---|---|
| **Read-only** | Write path unsafe | Reads carry freshness labels; block actions relying on stale data |
| **Durable write queue** | Can capture intents while main DB isn't ready | Durable queues, idempotency, quotas, ordering, replay plans |
| **Limited writes** | Specific journeys/domains verified | Operation/tenant allowlists, guardrails, reconciliation |
| **Normal writes** | Sources, writers, and data contracts pass gates | Single writer, backups, monitoring, end-to-end validation |
| **Manual processing** | Low volume controllable by operations | Audits, dual control, reconciliation, strict caps |

Never reopen writes just because users demand immediate access. Verify where new data lands, how it orders against the recovery point, and how duplicates are prevented.

### 11.2. Linking New Queues to the Recovery Point

When queuing requests while restoring a DB, capture business intent IDs, idempotency keys, receipt timestamps, schema versions, and sequence numbers. When replaying the queue, check against transactions already in the old source or partners to avoid double processing.

### 11.3. Never Allow Uncontrolled Dual Writers

Before opening write paths, confirm old writers are fenced, new endpoints hold authority, jobs/workers/proxies route cleanly, and bypass credentials are handled. DNS flips or pod restarts do not prove fencing.

## 12. Handling Uncertain Transactions and Side Effects

### 12.1. Transaction Classification

| State | Meaning | Handling |
|---|---|---|
| **Confirmed committed** | Evidence via commits/ledgers/providers | Must exist or follow approved reconciliation plan |
| **Confirmed failed before commit** | Evidence of rollback/rejection pre-effect | Do not replay as success |
| **Uncertain** | Timeouts/resets or missing ACKs/receipts | Check transaction IDs, idempotency keys, providers |
| **Reconstructed** | Rebuilt from events/ledgers/partners | Verify ordering, versions, side effects |
| **Accepted loss** | Data loss approved per policy | Log impact, approver, notice, remediation |

### 12.2. Side Effects Outside the Database

Payment captures, refunds, emails/SMS, shipments, webhooks, entitlements, and file uploads do not roll back with DB restores. For each, gather provider references, statuses, owners, completed actions, pending actions, and choose no-op, reversal, compensation, or replay.

Never retry payments simply because a local DB row is absent. Never resend emails or shipments without verifying whether the first attempt finished.

### 12.3. Reconciliation After Service Reopens

The data workstream can continue after service restoration while tracking uncertain transaction IDs; DLQs and queue backlogs; skipped/duplicate events; payment/partner settlements; object metadata vs. existence; tenant/permission mismatches; cache/search/report freshness; and manual degraded-mode actions.

Set cadence and owners. If mismatches breach thresholds or hit critical data, reopen or escalate the incident per policy.

## 13. Metrics to Monitor Separately

### 13.1. Service Metrics

- Availability by journey and tenant;
- p50/p95/p99 latency;
- Error rates and timeouts;
- Saturation: CPU, memory, I/O, connections;
- Queue age/backlogs and retry rates;
- Successful synthetics/user journeys;
- Degraded feature/traffic shares;
- Support contacts and customer impact.

### 13.2. Data Metrics

- Expected vs. compared key counts;
- Missing, extra, duplicate, value, and version mismatches;
- ACKed, uncertain, and reconstructed transactions;
- Recovery points and achieved RPO;
- CDC/replication watermarks, DLQs, skipped events;
- Business invariant violations;
- Missing objects / hash mismatches;
- Domain-level coverage and confidence;
- Residual unknown, lost, and accepted-risk items;
- Contract-defined data freshness.

### 13.3. Never Blend Both Dashboards into One Signal

A combined dashboard can display both metric groups side by side, yet never use service availability as a proxy for data integrity, or passing data validation as a proxy for service readiness.

## 14. PostgreSQL: Read-Only Queries to Track Both States

Examples use read-only SQL over authorized monitoring snapshots/views with assumed schemas. Bound scope and load; never run full scans on strained production systems.

### 14.1. Data Recovery Progress by Domain

```sql
SELECT
    data_domain,
    recovery_state,
    COUNT(*) AS work_items,
    MAX(updated_at) AS latest_update
FROM recovery_work_items
GROUP BY data_domain, recovery_state
ORDER BY data_domain, recovery_state;
```

Illustrative table. When work items vary in weight, counts alone do not reflect % completion—weight by scope and criticality.

### 14.2. Remaining Uncertain Transactions

```sql
SELECT
    domain_name,
    COUNT(*) AS uncertain_count,
    MIN(first_seen_at) AS oldest_uncertain,
    MAX(last_checked_at) AS latest_check
FROM transaction_reconciliation_snapshot
WHERE reconciliation_state = 'UNCERTAIN'
GROUP BY domain_name
ORDER BY uncertain_count DESC;
```

Do not merely count; prioritize critical transactions by monetary value, customer impact, and obligations.

### 14.3. Service Journeys by Operating Mode

```sql
SELECT
    journey_name,
    operating_mode,
    success_count,
    failure_count,
    observed_at
FROM service_journey_status_snapshot
ORDER BY observed_at DESC, journey_name;
```

Pair snapshot tables with official SLIs/telemetry. Never trust a status table updated solely by the failing component itself as independent proof.

### 14.4. Data Mismatches by Category

```sql
SELECT
    data_domain,
    mismatch_type,
    COUNT(*) AS mismatch_count,
    MAX(detected_at) AS latest_detected
FROM reconciliation_findings
WHERE finding_status IN ('OPEN', 'UNDER_REVIEW')
GROUP BY data_domain, mismatch_type
ORDER BY data_domain, mismatch_count DESC;
```

Shows recorded findings only; it cannot spot mismatches outside coverage. Reports require expected scope and coverage denominators.

## 15. Incident Command, Roles, and Decision Authority

### 15.1. Role Assignment

| Role | Responsibilities |
|---|---|
| **Incident Commander (IC)** | Severity, priorities, coordinating both workstreams, state/handoff decisions per policy |
| **Service Restoration Lead** | Infra, routing, capacity, degraded modes, SLIs, user journeys |
| **Data Recovery Lead** | Recovery points, restore/replay, reconciliation, coverage, residual data risks |
| **Database / Platform Owner** | Writer authority, backups/replication, schemas, storage, technical integrity |
| **Data / Business Owner** | Systems of record, invariants, transaction acceptance, data-loss/risk approvals |
| **Application / Integration Owner** | Idempotency, queues, CDC, side effects, client behavior, compatibility |
| **Security / Privacy Owner** | Access, tenant isolation, keys, audits, notification obligations |
| **Communications Lead / Scribe** | Decision log, status updates, knowns/unknowns, handoffs |

### 15.2. Decisions to Log Separately

- Whether the service opens read-only, limited-write, or normal-write;
- Which journeys/tenants sit in reopen scope;
- Recovery points and RPO trade-offs;
- Which data domains are verified, partial, unknown, or accepted-loss;
- Which transactions are replayed, repaired, or compensated;
- Who accepted residual risks;
- When to transition to monitoring and when the incident resolves;
- Reopen and re-escalation conditions.

The IC never substitutes for business/data owners when accepting data loss or business discrepancies.

### 15.3. Minimum Decision Log

Every decision needs timezone-aware timestamps, evidence IDs, scope, before/after state, evaluated options and trade-offs, proposer/approver/operator/verifier, stop conditions, next review, and handoff recipient.

## 16. Communication: Never Call "Service Restored" "Data Recovered"

### 16.1. Phrasing

| Avoid Saying | Say Instead |
|---|---|
| "System fully recovered" when APIs return | "Journeys A/B are operating again; domain C data reconciliation continues" |
| "Data is safe because DB is healthy" | "Database passed health checks; completeness and business reconciliation are under verification" |
| "RPO met so zero data lost" | "Recovery point sits inside target RPO; ACKed/uncertain transactions remain under reconciliation" |
| "Queue fully processed" | "Queue drained to watermark; checking DLQs, duplicates, and business effects" |
| "Incident resolved" with unowned unknowns | "Service stable; residual data findings stay open with assigned owners and deadlines" |
| "Zero errors seen" | "No mismatches within checked scope; coverage and unverified areas stated separately" |

### 16.2. Internal Update Template

> **16:20 ICT — INC-DATA-RECOVERY-EXAMPLE — Service Restored with Limits**
>
> **Service:** Login, history lookup, and new request submission via durable queue active across two regions. Payment capture remains capped; latency and error rates within canary bounds.
>
> **Data:** DB restored and technically validated. Orders domain reconciled up to 15:45 ICT cutoff; payments domain holds 7 uncertain transactions; object storage holds 23 metadata references under check.
>
> **Risks:** Full data recovery not concluded. Uncertain payment transactions have not been retried or re-captured.
>
> **Actions:** Data and payment owners reconciling the 7 transactions; storage owner checking 23 objects; service lead watching canaries and queue age.
>
> **Status:** Service restoration achieved for listed journeys; data recovery remains in progress for remaining domains.
>
> **Next update:** Following transaction reconciliation and object verification results.

### 16.3. Customer Communications

Specify which features work, which remain limited, which data may lag or await verification if user-impacting, safe user actions per approved guidance, and next update time. Never expose sensitive details or claim zero data loss before proof arrives.

## 17. Handoff When Service Stabilizes While Data Workstream Continues

### 17.1. Handoff Record

A solid handoff includes incident ID and links to timeline/decision log; service state and reopened journeys/tenants/regions; active degraded modes and caps; per-domain data states; verified recovery points/cutoffs and actual RPO; lists of uncertain transactions/records/objects; verified vs. open findings; owners, deadlines, next reviews, and escalation triggers; monitoring dashboards/alerts and contact channels; conditions to reconvene the incident bridge; and incoming recipient confirmation.

### 17.2. Handoff Is Not Closure

Service operations can take over SLI and guardrail maintenance. Data owners continue reconciliation, repairs, and business sign-offs. Problem management tracks long-term remediation. Every item needs a named owner—never just "Data team to follow up."

### 17.3. When Must the Incident Reopen?

- Mismatches impact payments, balances, access, or critical data;
- Duplicate external side effects or missing ACKed transactions surface;
- Data recovery uncovers a wider blast radius than expected;
- Service degraded mode errors out or breaches caps;
- Queue replays write corrupted new data;
- Old writers or stale consumers keep writing;
- Residual risks lack an accepting owner or breach deadlines/triggers.

## 18. Eight Scenarios for Practicing the Two-State Distinction

### Scenario A — Green APIs While Payments Unreconciled

**Observation:** Checkout returns 200 and new orders create cleanly; 15 pre-outage payment intents timed out with unclear provider state.

**Service state:** Can be restored with limits if checkout avoids duplicate captures and payment flows follow policy caps.

**Data state:** Payments domain unverified; 15 uncertain intents.

**Decision:** Block automatic capture retries. Payment owner reconciles provider references, ledgers, and idempotency; IC communicates exact service scope.

### Scenario B — DB Restored Yet Routing Unready

**Observation:** Recovery target passes technical and business validation; DNS/proxies still point to old endpoints.

**Service state:** Not yet restored.

**Data state:** Potentially verified for defined scope.

**Decision:** Service lead finishes route/canary gates while keeping the data target protected—never mistake data completion for service readiness.

### Scenario C — Read-Only Works Yet Balances May Be Stale

**Observation:** Users view snapshot balances; ledger reconciliation still carries backlog.

**Service state:** Degraded/read-only if policy permits showing as-of timestamps while blocking transactions relying on stale balances.

**Data state:** Partially verified or recovering.

**Decision:** Display freshness clearly, restrict actions, prioritize ledger reconciliation.

### Scenario D — Queue Accepts New Writes During Restore

**Observation:** API accepts 2,000 intents into a durable queue while DB restores to pre-outage cutoff.

**Service state:** Can be restored in queued-write mode if queues are durable and UX is clear.

**Data state:** Not complete until queues replay in order with idempotency checked against old-source records.

**Decision:** Preserve manifests/sequences, dedupe prior to applying, watch queue age and customer status.

### Scenario E — Data Verified Yet Service Capacity Insufficient

**Observation:** Orders/ledgers/objects reconciled; target DB lacks IOPS for peak load.

**Service state:** Degraded or unavailable per journey.

**Data state:** Verified for scope.

**Decision:** Infra owner adds capacity or throttles traffic; never open full traffic merely because data gates passed.

### Scenario F — Search Index Stale While Transaction DB Is Right

**Observation:** DB and ledgers match; search index misses post-cutoff events.

**Service state:** Can open transactional journeys if they don't rely on search, or if search carries stale/limited notices.

**Data state:** Transaction domain verified; search projection recovering.

**Decision:** Rebuild projection side-effect-free, keep freshness alerts active, and avoid calling full data recovery complete if search is in required scope.

### Scenario G — 99.99% Match With One High-Value Payment Unknown

**Observation:** Nearly all records align; one major payment's capture status remains unknown.

**Service state:** Can run within policy-approved limits.

**Data state:** Payments domain unverified; high-impact residual unknown.

**Decision:** Escalate to business/finance owners; never mask risk behind an average percentage.

### Scenario H — Service Stable; Residual Handed Off to Problem Management

**Observation:** Priority journeys stable; analytics reports lack a non-transactional window with a valid rebuild source.

**Service state:** Stable.

**Data state:** Transactional domains verified; analytics residual owned with a plan.

**Decision:** Transfer residual only if policy allows, an owner accepts it, deadlines/triggers are clear, and comms avoid claiming analytics finished.

## 19. Drills and Blameless Postmortems

### 19.1. Six Tabletop Drills

**Exercise A — Green API, Unreconciled Ledger.** Draft status updates separating service and data states and decide which features can open.

**Exercise B — Data Restored Yet Service Routes Broken.** Identify missing service gates, protect the data target, and avoid declaring service restored.

**Exercise C — Degraded Mode Builds New Queue.** Define manifests, idempotency, ordering, and reconciliation between queued requests and old-source transactions.

**Exercise D — One High-Value Unknown Payment Inside 99.99% Coverage.** Stratify risk, identify approvers, and draft comms.

**Exercise E — Search Stale While Transaction DB Accurate.** Identify search-dependent journeys, freshness labels, rebuild plans, and data completion scope.

**Exercise F — Service Operations Accepts Handoff While Data Workstream Stays Open.** Write handoff records, owners/deadlines, alerts, and incident-reopen triggers.

### 19.2. Postmortem Questions

- Why were health checks or API 200s treated as proof of data recovery?
- Were service restoration criteria defined per journey, mode, and tenant?
- Did data completion criteria define systems of record, cutoffs, coverage, and invariants?
- Did both workstreams have clear leads and cadences?
- Were ACKed/uncertain transactions and external side effects classified?
- Did degraded mode generate unbridled new data or queues?
- Were users informed of stale or unverified data?
- Did residual unknowns get owners, deadlines, and escalation triggers?
- Were target RPO/RTO reported separately from achieved values?
- Did handoffs have explicit recipient sign-offs and dashboards/alerts?
- When did the incident shift to monitoring, resolve, or reopen?
- Did dashboards separate service SLIs from data integrity signals?

Improvements should carry owners, deadlines, and acceptance criteria: dual service/data status models, domain recovery gates, two-workstream dashboards, degraded-mode contracts, transaction reconciliation automation, freshness alerts, handoff templates, residual-risk policies, and regular tabletops. Focus on fixing systems and processes, never blaming individuals.

## 20. Checklist for Separating Service Restoration and Data Recovery Completion

- [ ] Tracked **service state** and **data state** separately.
- [ ] Assigned one IC coordinating both workstreams with clear leads and cadences.
- [ ] Defined service restoration by journey, tenant, region, and operating mode.
- [ ] Checked technical gates: routing, auth, dependencies, capacity, writers, observability.
- [ ] Tested user journeys directly; never relied on lone health endpoints.
- [ ] Degraded/read-only/queued-write modes enforce caps, freshness labels, and stop conditions.
- [ ] Data recovery defines systems of record, recovery points, cutoffs, and scope.
- [ ] Checked completeness, accuracy, consistency, durability, uniqueness, and freshness per domain.
- [ ] Reconciled ACKed/uncertain transactions, external side effects, and new queues.
- [ ] Classified missing, duplicate, mismatch, unknown, reconstructed, and accepted-loss items.
- [ ] Reported RPO and RTO separately from data integrity and data completion timestamps.
- [ ] Never declared all data recovered based solely on technical restore or service health.
- [ ] Residual risks document impact, approvers, owners, deadlines, and triggers.
- [ ] Dashboards monitor service metrics and data metrics independently.
- [ ] Handoffs include recipient confirmation, work items, monitoring, and reopen triggers.
- [ ] Incident closure obeys policy, recovery gates, and formal residual-risk acceptance.
- [ ] Communications distinguish reopened journeys from verified data.
- [ ] Postmortem drives owned improvement actions with acceptance criteria.

**Remember:** Service restored means designated journeys operate within approved conditions. Data recovered means designated data scopes passed completeness, correctness, consistency, and business invariant checks. Services can reopen with limits while reconciliation continues, provided states stay separated, unknowns stay transparent, owners are assigned, and re-escalation triggers remain active. Claim each outcome only with the exact evidence that proves it.
