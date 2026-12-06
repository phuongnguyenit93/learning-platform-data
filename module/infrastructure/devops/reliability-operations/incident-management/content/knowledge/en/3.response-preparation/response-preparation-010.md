# Testing Rollback, Traffic Shifting, and Data Recovery Capabilities

> **Chapter:** Response Preparation  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

A system may deploy automatically in minutes, boast a "Rollback" button, and run nightly backups yet still **fail to recover safely during an incident**. For instance: the old version cannot read data modified by a recent migration; traffic shifts to a backup region lacking recent order records; or a database restore succeeds technically while leaving paid transactions with no matching orders.

Therefore, during **response preparation**, teams must **test actual capabilities**, not just inventory tools. Three critical capabilities are:

1. **Rollback:** Reverting an application, configuration, or feature to a known-good state within compatibility and safety bounds.
2. **Traffic shifting / failover:** Steering requests or workloads to another region, cluster, version, or provider without causing overload or breaking correctness.
3. **Data recovery:** Restoring trustworthy data state from backups, snapshots, transaction logs, or other mechanisms, then **verifying completeness and consistency of business outcomes**.

These are **mitigation and recovery** options inside DEVOPS_INCIDENT_MANAGEMENT, never unconditional buttons. They must connect to impact detection, severity triage, Incident Command, approval authority, emergency communications, recovery verification, and blameless postmortems.

**Learning objectives:** After this lesson, learners will be able to:

- Distinguish app/config rollback from data recovery and failover, defining each option's limits.
- Set scenario-based RTO/RPO targets and design measurements for **actual elapsed time** and **actual data loss**.
- Assess version compatibility, schema migrations, message/event formats, idempotency, and irreversible changes before rolling back.
- Test traffic shifts incrementally, verifying destination capacity, health checks, sessions, caches, queues, and single-writer enforcement.
- Prove backups can **restore**, decryption keys remain accessible, and data is complete and business-reconcilable.
- Design safe drills with preconditions, authority, stop conditions, evidence, drill rollback, and improvement actions.
- Decide when to declare mitigated, recovered, or ongoing backlog data handling.

## 1. Never Equate "Having a Plan" with "A Proven Plan"

| Claimed capability | Insufficient evidence | Required verification test |
| --- | --- | --- |
| **Rollback exists** | CI/CD shows a rollback button | Target release is schema/data compatible; rollback is scoped and outcome-measured |
| **Backup region exists** | Region B has cluster and load balancer | Region B serves simulated realistic load with sufficient capacity and data; failback works |
| **Backups exist** | Backup job reports Success | Copy is readable, decryptable, restorable in isolation, and passes correctness checks |
| **Replication exists** | Replica shows healthy | Lag, data-loss potential, single-writer selection, and split-brain prevention verified |
| **Runbook exists** | Doc lists a few steps | Authorized on-call responder completes drill via runbook with stops and approvals |
| **Monitoring exists** | Dashboard shows green | Data is fresh, measures user journeys, detects backlogs and data errors |
| **On-call exists** | Schedule lists names | Responders receive pages, hold rights, and have backup coordination paths |

A **PASS** holds only for the **scenario, timestamp, region, version, and bounds** tested. Never claim "DR tested" after merely opening a console or restoring a tiny backup onto a laptop.

### 1.1. Three Axes for Evaluating a Recovery Option

1. **Executable:** Tools, connectivity, identity, permissions, data, and accountable owner exist.
2. **Safe and accurate:** Keeps transaction loss within accepted bounds, avoids dual writers, avoids double charges, and leaks zero data.
3. **Delivers user outcomes:** Login, ordering, payment, booking, or reporting truly succeeds end-to-end—not just a Running container.

Strong operational capability meets all three, potentially within **explicitly documented bounds**. A fast option risking data loss is not a good option simply because it hits a time target.

## 2. Picking Scenarios by User Journey and Consequence

Before testing rollbacks or region shifts, specify **which services, users, data states, and risks**. The same technical move can be harmless for read-only info services yet dangerous for payments or bookings.

| Scenario | Expected impact | Options to evaluate | Key risks |
| --- | --- | --- | --- |
| New release causes 5xx | Users cannot finish requests | App rollback, toggle flag, canary | Incompatible schema/contracts |
| Wrong routing config | One traffic segment times out | Config rollback or traffic shift | Wrong endpoints exposed, duplicate calls, stale cache |
| Region loses capacity | Multiple journeys stop | Region shift, degrade features, vendor align | Stale data, capacity shortfall, split-brain |
| DB accidentally deleted/corrupted | Wrong business records | Isolated PITR/restore/reconciliation | Losing valid updates after restore point |
| Queue replayed or consumer fails | Delayed or duplicate processing | Controlled pause/replay, DLQ handling | Duplicates, wrong ordering, downstream harm |
| Payment provider degrades | Unclear transaction states | Conditional provider switch, degrade | Double charging, lost idempotency info |
| IAM/control plane fails | Cannot run recovery actions | Emergency access process, alternate coordination | Bypassing controls or missing audit |

**Never choose actions solely by alert labels.** When queues lag while main journeys stay intact, monitoring may beat failing over the whole stack. When evidence shows one payment deducted without an order, prioritize data integrity even if 5xx is low.

### 2.1. Minimum Scenario Profile

- **Scenario ID** and title by failure assumption, e.g., "checkout rollout breaks after migration".
- **Journeys/products** and affected regions, tenants, user cohorts.
- **RTO, RPO, SLO** and approved business deadlines for the scenario, if any.
- **Dependency diagram**: data, payment, identity, DNS, network, traffic gateway, queue, IAM.
- **Owners and on-call routes**: proposer, executor, approver, observer, IC, Comms.
- **Test assumptions**, prohibited actions, and environment limits.
- **Acceptance evidence**: recovery time, data loss, end-to-end outcome, and backlogs.

Never write "Region A down" without specifying **AZ disconnect, load balancer fault, primary DB failure, or full control-plane outage**. Each follows a different recovery path.

## 3. RTO, RPO, and Recovery Evidence

### 3.1. Targets That Must Not Be Misunderstood

| Term | Design meaning | Illustrative example |
| --- | --- | --- |
| **RTO (Recovery Time Objective)** | Target time limit to restore service/function after disruption per scenario | Restore ordering journey within 45-minute target |
| **RPO (Recovery Point Objective)** | Max acceptable data loss expressed as time gap between recovery point and outage | Accept recovery point at most 5 minutes prior for eligible data |
| **SLO / SLI** | User-service quality target and metric; distinct from RTO/RPO | Valid order completion rate, p95 latency |
| **Actual recovery time** | Observed elapsed time from defined start mark to meeting recovery criteria | First impact to evidenced recovered_at |
| **Actual data loss** | Business records/events genuinely missing or unrecoverable | Transactions needing reconciliation, lost or wrong records |
| **MTTR** | Average repair/recovery time per org definition; not a per-incident SLA | Stats across incidents under consistent measurement |

**RPO is not restore duration.** A 01:00 backup restored by 01:15 still loses updates between 01:00 and the failure without supplemental logs. **RTO never starts when the engineer hits restore** if users were already disrupted earlier.

### 3.2. Example Measuring with Consistent Milestones

Suppose:

- 09:00: First user-impact signal in telemetry.
- 09:04: Alert received.
- 09:08: Incident declared, IC coordinates.
- 09:12: Decision made to roll back.
- 09:17: Rollback command finishes.
- 09:23: User journey returns to target and holds steady over observation window.
- 09:35: Backlog data reconciled, confirming zero uncontrolled lingering impact.

By this exercise's definition, **elapsed time from first impact to functional recovery at 09:23 is 23 minutes**, not the 5-minute command execution. If recovered criteria require finishing reconciliation at 09:35, recovered_at must follow policy and scope rather than ignoring data cleanup.

### 3.3. Evaluating RPO with Real Data

For continuously written enterprise data:

1. Record the actual restorable **recovery point** (backup, snapshot, log position).
2. Identify the **latest data timestamp present** in the restored copy.
3. Cross-check transactions **accepted/committed by the system** missing from that recovery point.
4. Compute the time gap and count of business-meaningful records.
5. Check whether missing data can be **replayed or reconciled** from another authoritative source rather than assuming permanent loss.

Never claim "RPO=0" simply because synchronous replication is configured: prove **commit semantics, failover, fencing, and real data** under the tested scenario. For financial or sensitive data, acceptable loss rules are stricter and set by business/compliance owners.

## 4. Common Preconditions Before Any Recovery Test

Every good test starts by confirming **it can abort**, **won't touch unintended production**, and **knows what to measure**.

### 4.1. Role Assignments

| Role | Responsibility during test |
| --- | --- |
| **Exercise Controller / Test Lead** | Manages scope, injects, stop conditions, holds abort authority |
| **Service Owner / Technical Lead** | Assesses system state, options, technical risks, and verification |
| **Data Owner / Database Lead** | Approves data plan, replication, restore, reconciliation, loss limits |
| **Traffic / Platform Owner** | Verifies routing, target capacity, DNS, LB/service mesh, failback |
| **IAM / Security** | JIT/break-glass access, auditing, test-data protection, permissions |
| **Incident Commander** | In coordinated game days, maintains shared awareness and cross-team decisions |
| **Communications Lead** | Marks comms clearly as drill; follows incident process if real impact hits |
| **Scribe / Observer** | Logs timestamps, decisions, logs, evidence, blockers, outcomes |

Small tests do not require eight separate people. Yet whenever root rights, production routing edits, or real data are involved, **appropriate approvals and oversight** must be set beforehand.

### 4.2. Precondition Checklist

- [ ] Defined **test ID, environment, target region/cluster/resources**, schedule, and traffic bounds.
- [ ] Named **test approver**, primary owner, observer, and abort authority.
- [ ] Captured **baselines** for journey SLIs, error rates, latency, request volume, lag, and data state.
- [ ] Fresh measurement tools plus **independent monitoring** if primary telemetry might fail.
- [ ] Identified recent changes, schemas/versions, sessions, caches, and external dependencies.
- [ ] Checked capacity, quotas, network, encryption keys, and JIT permissions if needed.
- [ ] Defined **blast-radius bounds**, revert plan, and irreversible conditions.
- [ ] Prepared safe test data and synthetic transactions causing zero real charges or unwanted notices.
- [ ] Confirmed no active major production incident competes for resources.
- [ ] Active coordination channel, timeline, and **EXERCISE/TEST** labels to prevent false alarms.

If any key precondition is missing, **postpone or narrow the test**—never hand-wave completion verbally.

## 5. Rollback Types and What Must Be Proven

**Rollback** is not a single uniform operation. Reverting app images, toggling feature flags, and restoring databases operate at different layers.

| Rollback type | Change scope | Preconditions and risks |
| --- | --- | --- |
| **Application binary / deployment** | Revert code/container to prior version | Schemas, API contracts, event formats, login sessions, new states must stay compatible |
| **Configuration** | Revert routing, timeouts, feature settings | Old config still valid with current dependencies; secrets/versions handled |
| **Feature flag** | Disable/narrow a new feature | Working fallback exists, skips no mandatory steps, handles already-created data |
| **Infrastructure configuration** | Revert gateway, autoscaler, network, or resource settings | Changes can have wide blast radius; track scope, dependencies, rollback chain |
| **Database schema / data** | Reverse migration or restore data | Many changes cannot safely reverse; may need forward fix, PITR, reconciliation |
| **Traffic routing** | Shift traffic from new version/region back | Sessions, data, capacity, caches, and consistency must hold |

**Application rollback does not roll back data.** Old code may boot cleanly yet misread new columns, new events, or committed transaction states—requiring compatibility planning or a forward fix.

### 5.1. Parameters to Record Before a Rollback Test

1. **Current release** and **target known-good release**, linking verified/signed artifacts.
2. **Schema/contract deltas** between target and current: tables, columns, enums, event payloads, APIs.
3. **Executed migrations** and whether destructive edits or new-format writes occurred.
4. **Affected traffic/cohort** and ability to limit blast radius via canary/feature flag.
5. **Expected execution time** and post-change observation criteria.
6. **Abort/revert or forward-fix plan** if rollback proves unsafe.
7. **Authorized roles and approvals** per environment/risk.
8. **Verification checks** via user journeys and downstream data.

Every item needs a real source (repo, deploy history, migration logs, data owner). Never treat "the old version ran fine last week" as sufficient proof to roll back today.

## 6. Testing Application and Configuration Rollbacks

### 6.1. Progressive Test Path

1. **Static review:** Inspect versions, changelogs, migrations, manifests, and feature flags.
2. **Dry-run / preview where supported:** Confirm exact target resources; avoid hitting wrong clusters/accounts.
3. **Sandbox or production-like staging:** Deploy current release, simulate required data/configs, then roll back.
4. **Canary within approved bounds:** Route a small, safe test-traffic slice to the target version where applicable.
5. **Verification:** Inspect functionality, dependencies, SLIs, logs, per-cohort metrics, and data correctness.
6. **Evaluate expand or abort:** Follow approved criteria, not merely "no alerts seen".
7. **Cleanup and record:** Restore test config, archive deploy/change IDs, rights, and evidence.

**Never roll back all of production "just to see if it works"** without scope and approval. Match test tiers to risk.

### 6.2. Testing Forward-Moved Schemas and Data

Suppose:

- **v1** writes payment states as three values: PENDING, PAID, FAILED.
- **v2** adds REQUIRES_RECONCILIATION and populates a new column.
- Migrations updated existing rows; v2 already wrote new values.

Rolling code back v2 → v1 can break v1 when reading **new states**, even though v1's image worked fine earlier. Tests must verify **backward/forward compatibility**, especially for:

| Component | Verification question |
| --- | --- |
| Database schema | Can old code still read/write after migration? |
| Enum / field values | Are there new values old code cannot parse? |
| API contracts | Can newer clients/consumers talk to old endpoints or formats? |
| Event schemas | Can old consumers process new messages without dropping data? |
| Cache / sessions | Do sessions and caches written by v2 work with v1? |
| Background jobs | Will v2 jobs keep running post-rollback and corrupt state? |
| Feature flags | Does toggling off return users to a valid journey? |

### 6.3. The Expand–Migrate–Contract Pattern

To reduce rollback risk, phase data changes:

1. **Expand:** Add compatible schema/API structures without dropping old ones.
2. **Migrate / backfill:** Copy/transform data under control, measuring correctness and partial errors.
3. **Switch:** Point code/traffic to the new path with a safe fallback back.
4. **Contract:** Drop old fields/paths only after no consumer relies on them and the rollback window closes.

This is a **compatibility design strategy**, not proof every migration is reversible. Dropping columns, changing semantics, or lossy transforms may demand **forward fixes or restore/reconciliation**, with no simple rollback command.

### 6.4. PASS Criteria for a Rollback Test

A rollback test **PASSES** when:

- Exact target version/resource/scope was selected;
- an authorized operator executed with audit trails;
- critical journeys returned to target over the defined window;
- zero new data corruption, consumer/queue breakage, or contract errors occurred;
- final state of releases, configs, and traffic is fully explainable;
- follow-up items have owners.

If the binary rolled back yet payment journeys could not be proven accurate, score **PASS WITH LIMITATIONS** or **FAIL** per criteria—never automatic PASS.

## 7. Example Safe Rollback Runbook

The snippet below illustrates **decision logic**, not an executable script for a specific tool.

~~~yaml
runbook_id: rb-checkout-release-rollback
service_id: checkout-api
environment: production
owner_team: commerce-reliability
trigger:
  - verified_checkout_journey_degradation
  - credible_correlation_with_recent_release

preconditions:
  - identify_current_and_target_release
  - confirm_schema_and_event_compatibility
  - confirm_no_data_loss_or_duplicate_payment_risk
  - verified_observability_for_affected_cohorts
  - authorized_operator_and_required_approval

scope:
  first_stage: approved_canary_or_limited_cohort
  target_region: explicitly_selected
  forbidden_default: all_regions

stop_conditions:
  - unexpected_data_corruption
  - rising_error_rate_outside_test_scope
  - loss_of_reliable_verification_signals
  - inability_to_recover_or_observe_target_state

verification:
  - valid_checkout_success_ratio
  - p95_checkout_latency
  - payment_order_consistency
  - queue_age_and_dead_letter_count
  - affected_region_and_payment_method_coverage

audit:
  require_incident_or_change_id: true
  record_actor_approver_timestamp: true
  record_previous_and_target_versions: true
  require_post_action_summary: true
~~~

**This is illustrative YAML for authoring and reviewing runbooks**, not runnable schema. Live operations must point to **versioned deploy tools with permissions and approvals**; keep passwords and keys out of YAML.

## 8. Traffic Shifting: From Routes to User Outcomes

Traffic shifting is more than flipping 100% of requests to another IP. Systems may use:

- **Load balancer or gateway weights:** Shift ratios across backends/regions.
- **Service mesh / canary routing:** Steer by header, cohort, version, or weight.
- **DNS routing:** Change records/answers, subject to TTLs, resolver caches, and long-lived connections.
- **Global traffic management:** Steer regions using health/routing rules and target capacity.
- **Queue / consumer routing:** Shift async processing locations, requiring order/idempotency care.
- **Provider switching:** Switch external integrations like payment or notification vendors.

Each mechanism has distinct **convergence lag, state risks, and recovery criteria**. DNS edits do not move all clients instantly; changing LB weights does not move already-established connections or sessions off old backends.

### 8.1. Checking Easily Overlooked Components

| Component | Pre-shift question | Consequence if skipped |
| --- | --- | --- |
| **Capacity / quota** | Can destination handle gradual and expected peak load? | Moves failure from old region to new |
| **Session affinity** | Do users hold region-pinned sessions; are they portable? | Forced logouts, lost carts |
| **DNS / cache / connections** | Will TTLs and persistent sockets keep splitting traffic? | Users receive inconsistent outcomes |
| **Data and replication** | What data does target read/write, what is lag, is there one writer? | Lost/duplicated transactions, split-brain |
| **Queues / consumers** | Do both regions read the same queues; could events replay? | Duplicate emails, orders, background jobs |
| **Secrets / certificates** | Are required keys, certs, IAM, and KMS ready? | Target boots yet fails every transaction |
| **Vendor dependencies** | Does vendor allow target region, endpoints/callbacks correct? | External calls fail despite healthy backend |
| **Telemetry** | Are metrics split by version/region with independent user checks? | Blind to whether to continue or halt |
| **Failback** | When can traffic return, must data resync first? | Re-triggers outage or creates two data sources |

### 8.2. Active–Passive vs. Active–Active

**Active–passive:** Region B accepts traffic after verifying capacity and write authority. Key risks are **data freshness, cold-start capacity, and ensuring Region A stopped writing**.

**Active–active:** Both regions serve concurrently by design, requiring proven cross-region data handling, conflict resolution, and idempotency. You cannot turn a single-writer system into active–active merely by "turning on two regions".

In both topologies, establish **source of truth, commit points, and valid write authority** before shifting data-mutating workloads.

## 9. Testing Incremental Traffic Shifts with Safety Limits

### 9.1. Percentage-Step Testing Strategy

In a hypothetical approved setting, traffic might step **1% → 5% → 20% → 50% → 100%**. Those percentages are **examples of incremental discipline**, not universal rules; some data models or architectures forbid splitting regions this way.

At each step:

1. Check **valid request completion, p95/p99 latency, errors, saturation, business outcomes**.
2. Compare by **source/destination, cohort, payment method, tenant/region**.
3. Monitor **CPU, sockets, DB pools, quotas, queue age, cache misses, and vendor limits**.
4. Verify routing actually hits target on real requests or safe probes, not just config diffs.
5. Note observation window; if errors cross thresholds, **halt expansion**.
6. Verify clean ability to step back before advancing further.

For payments, bookings, and stateful data, step traffic only after proving **each request/transaction executes logically once** or uses safe deduplication. Never mirror live payment charges to two providers concurrently just to test.

### 9.2. Distinguishing Test Traffic Types

| Type | When used | Warning |
| --- | --- | --- |
| **Synthetic requests** | Test prepared safe journeys | Avoid real charges/notices; use dedicated test data |
| **Canary traffic** | Test an approved measurable cohort | Only safe when data/contracts stay compatible |
| **Mirrored / shadow traffic** | Compare processing on a side-effect-free path | Never mirror payment/order writes into live-committing targets |
| **Failover rehearsal** | Controlled shift after confirming fencing/capacity | Needs dual-write prevention, lag checks, failback plan |
| **Load / capacity test** | Verify destination holds load | Never exceed prod limits or exhaust quotas |

**Shadow traffic** is safe only when the shadow path causes zero side effects or write-blocking is proven. Calling it "just test traffic" never prevents double-charging cards.

### 9.3. A Traffic-Shift Decision Tree

~~~mermaid
flowchart TD
    A["Traffic shift proposed"] --> B{"Target data fresh enough and write ownership clear?"}
    B -->|"No / unknown"| C["Stop; page Data Owner, check lag/fencing"]
    B -->|"Yes"| D{"Target capacity, rights, and dependencies verified?"}
    D -->|"Not yet"| E["Do not expand; fix gaps first"]
    D -->|"Yes"| F["Shift small approved scope"]
    F --> G{"User SLIs, data, and saturation healthy?"}
    G -->|"No"| H["Stop, dial back if safe; re-evaluate"]
    G -->|"Yes"| I["Observe representative window, step up if permitted"]
    I --> J{"Recovery criteria met and still safe?"}
    J -->|"No"| H
    J -->|"Yes"| K["Log new state, failback plan, confirm recovery"]
~~~

**Single-side write authority** is standard for single-writer architectures. Systems genuinely built for multi-writer consistency must substitute runbooks matching their consistency model.

## 10. Fencing, Replication, and Split-Brain Prevention

### 10.1. Why Failover Is Not Just Changing an Address

Suppose Region A's primary DB loses connectivity with Region B. Region B cannot be sure A stopped accepting writes while DNS or stale clients still reach A. Promoting B without **fencing** A risks **two writers** applying divergent updates.

**Fencing** prevents the old primary from performing valid writes or blocks clients from writing to it by system design. Implementation depends on technology: quorum/consensus, leases/epochs, STONITH, write-access locks, or platform failover tooling. No single command fits every database.

### 10.2. Facts to Verify Before Shifting

- **Replication mode:** Sync, async, logical/physical, multi-region, or custom.
- **Replication lag / replay position:** Last applied log position at target; any unhandled gaps?
- **Write ownership:** What grants write authority, how are primaries elected and fenced on network partition?
- **Quorum / consensus:** What happens when two sides partition—could quorum fail?
- **Pending transactions:** Were app-ACKed transactions durably committed at target?
- **Connection drain:** Will clients holding Region A sockets drop, retry, or migrate?
- **Failback path:** When Region A returns, how is data reconciled/resynced before allowing writes again?

**Never treat instantaneous lag=0 as a zero-data-loss guarantee** without knowing commit semantics. When ownership and data cannot be proven, pausing writes, serving read-only, or degrading features per policy may be safer.

### 10.3. Signals to Abort Failover Immediately

- Cannot confirm valid single writer or signs of dual-region writes appear.
- Replication lag breaches bounds or data consistency cannot be measured.
- Target shows worse error rates/capacity post-shift.
- Encryption keys, secrets, or data permissions fail in the new region.
- Observability drops or post-shift verification becomes untrustworthy.
- Corrupted user data, double charges, or uncontrolled event replays appear.

Upon hitting a stop condition, **IC and data owners** re-evaluate. Never blindly bounce traffic back to the old region if that creates a second writer; follow a dedicated **safe failback plan**.

## 11. Backups, Snapshots, Replication, and PITR Differ

Various mechanisms shrink RPO or speed up recovery, yet they **do not substitute for one another**.

| Mechanism | Strengths | Limits to test |
| --- | --- | --- |
| **Full backup** | Rebuilds data from an independent copy | Slow restore; recent post-backup updates missing |
| **Incremental / differential backup** | Cuts storage between fulls | Chain-dependent; must prove all pieces remain readable |
| **Snapshot** | Fast volume/storage restore under right conditions | May be crash-consistent rather than app-consistent; multi-volume sync |
| **WAL / binlog / transaction log** | Enables replay to chosen timestamp (PITR) if chain holds | Missing or corrupt log breaks target recovery point |
| **Continuous replication** | Keeps hot standby and speeds region shift | Replicates **bad data and accidental deletes** too; not a separate backup |
| **Immutable / offline backup** | Resists unauthorized tampering/deletion by design | Still needs decryption keys, identity, retention, restore tests |
| **Logical export** | Handy for migrating/restoring data subsets | Restoring relations, schemas, and order can be complex |

**Replication is not a backup.** An accidental `DELETE` replicates rapidly, wiping both regions together. Recovering from mistakes requires retention-protected backups/logs.

### 11.1. Backup Verification Conditions

1. **Backup coverage:** Are databases, object stores, metadata, secret references, configs, and recovery logs all included?
2. **Consistency:** Is the copy consistent at storage, database, or cross-system journey level?
3. **Recoverability:** Can it restore cleanly; are engine formats/versions still supported?
4. **Isolation:** Can prod permissions delete/alter backups, or sit backups in a separate failure domain?
5. **Retention:** Long enough to rewind before late-detected corruption?
6. **Encryption and keys:** Do keys work if a region, IdP, or KMS degrades?
7. **Chain integrity:** Are fulls, incrementals, and transaction logs unbroken?
8. **Access and audit:** Who can read/restore data, log actions, and revoke rights?
9. **Restore destination:** Do resources/capacity/budget exist to restore in isolation?
10. **Business validation:** Are independent sources ready to reconcile counts, states, transactions, and links?

Never treat a backup file checksum as proof that a restored system runs user journeys properly.

## 12. Point-in-Time Recovery (PITR)

### 12.1. Principles

PITR combines a base backup with transaction logs to restore a database **to a chosen moment**. For an accidental deletion at 10:15, a point right before the mistake may be targeted, depending on log granularity and commit mechanics.

**Catch:** Rolling the entire DB back before 10:15 **wipes valid transactions** written afterward. For localized logic errors on one table, teams often prefer restoring **into an isolated environment**, extracting and reconciling fixes rather than overwriting production outright.

### 12.2. Decision Questions

| Question | Why it matters |
| --- | --- |
| When did corruption start, and how reliable is that timestamp? | Picking the wrong restore point brings bad data back |
| Are logs intact from base backup to recovery point? | Broken chains prevent reaching the target time |
| Does the DB span shards/clusters or external systems? | Restoring one place alone misaligns transaction states |
| Did valid transactions happen after the recovery point? | Need plans to preserve/replay/reconcile valid writes |
| Are payments, bookings, or regulated records involved? | Cannot casually write off data loss inside RPO as fine |
| Are rights, decryption keys, and restore targets ready? | Unreadable backups are useless backups |
| Can we test in isolation first? | Prevents damaging live production while investigating |

**RPO is a design target**, never automatic permission to discard sensitive data. Accepting any data loss/re-entry requires **business/technical authority and compliance checks**.

## 13. Testing Restores in an Isolated Environment

### 13.1. End-to-End Sequence from Prep to Acceptance

~~~mermaid
flowchart TD
    A["Pick data-loss/corruption scenario & recovery point"] --> B["Confirm owner, approval, backup chain, keys, isolated target"]
    B --> C{"Backup/log chain complete and safe?"}
    C -->|"No"| D["Mark BLOCKED/FAIL; fix source or strategy"]
    C -->|"Yes"| E["Restore into isolated env, log start time"]
    E --> F["Check engine/schema/indexes and data readability"]
    F --> G["Reconcile rows, transactions, relations, downstream state"]
    G --> H{"Meets required correctness and recovery point?"}
    H -->|"No"| I["Analyze gaps, preserve evidence, never overwrite prod"]
    H -->|"Yes"| J["Test synthetic journeys & report observed RTO/RPO"]
    J --> K["Revoke rights, clean test env, improve runbooks"]
~~~

**Not the test goal:** Using max rights to overwrite production just to see if backups work. Start in an **isolated environment with test/anonymized data** where appropriate, documenting production similarity.

### 13.2. Technical Steps Requiring Evidence

1. **Pick restore point:** Record backup ID, timestamp, transaction log position, and selection rationale.
2. **Verify availability:** Files/volumes exist, checksums/manifests pass, decryption keys and permissions work.
3. **Provision isolated target:** Restricted test network, adequate storage/CPU/IOPS, blocking live webhooks/emails/charges.
4. **Time each stage:** Separate prep, copy, restore, log replay, index rebuild, and app verification.
5. **Check engine/schema:** Versions, extensions, collations, indexes, grants, and app connectivity.
6. **Reconcile correctness:** Row/key/relation counts, sample transactions, ledgers, versions/sequences, and business invariants.
7. **Check cross-system consistency:** Do Order–Payment–Inventory or Appointment–Slot–Payment align?
8. **Run safe end-to-end journeys:** Trigger no real alerts or charges; check defined acceptance flows.
9. **Record actual RTO/RPO:** Time to usable state, newest data timestamp, gaps, and manual steps.
10. **Close out:** Terminate privileged sessions, revoke test rights, handle sensitive test data per policy, archive evidence.

### 13.3. Invariants: Correctness Rules Matter More Than Row Counts

A table with all 10,000 rows can still be broken if orders link to wrong payments or inventory is double-reserved.

| Business domain | Illustrative invariant | Signal needing investigation |
| --- | --- | --- |
| **Ordering** | Every order has a unique ID and valid business state | Missing rows, duplicate IDs, stuck invalid states |
| **Payments** | Each payment attempt has an idempotency key and reconciled status | Double-charged intent or captured without order |
| **Bookings** | One slot never exceeds committed capacity/rules | Two confirmed bookings holding one exclusive slot |
| **Ledgers** | Debits/credits or balance relationships reconcile by design | Sum mismatch, missing entries, unaudited edits |
| **Event pipelines** | Completion events process with proper order/idempotency | Replays emit duplicate notices or double writes |
| **Access rights** | Restore neither expands rights nor leaks secrets | Unexpectedly active legacy accounts/keys |

Invariants must be **confirmed by data/business owners**, never invented solely by operators staring at columns.

## 14. Data Recovery After Logic Bugs and External Risks

### 14.1. Logic Bugs, Infrastructure Loss, and Untrusted Data

- **Hardware / region loss:** May require replica failover or backup restore.
- **Accidental delete/edit:** Replication may have propagated errors; need pre-fault recovery point and valid-record reconciliation.
- **Cross-system bad writes:** Trace transaction boundaries and downstream events, not just one DB restore.
- **Suspected breach / ransomware:** Coordinate with Security per policy, validate clean backups and evidence integrity before returning online; avoid restoring malware or tainted configs to prod.
- **Lost encryption keys or access:** Backups exist yet cannot decrypt; test key custody and reachability.

### 14.2. "Restore Succeeded" Can Create New Failures

Suppose Payment Provider approved a charge at 10:16, and Order Database is restored to 10:14. If the user retries at 10:20, the system lacks the original record and may charge again.

Proper recovery must:

1. **Isolate** transactions occurring after the recovery point.
2. **Preserve external evidence** (payment references, gateway ledgers, event logs, partner data under proper rights).
3. **Reconcile states** and idempotency keys; classify valid/pending/uncertain transactions.
4. **Approve** compensating writes, refunds, event replays, or customer outreach per policy.
5. **Avoid blind retries** or bulk re-execution of side-effecting commands.
6. **Re-measure user outcomes** and assign owners/deadlines to remaining items.

Reconciliation may continue after new transactions work again. Separate **mitigated**, **recovered**, and **closed** by real impact rather than hiding residual cleanup.

## 15. Interdependencies Between Rollback, Traffic Shift, and Restore

These three capabilities are not independent; one move can render another unsafe.

| Initial action | Consequence affecting next option |
| --- | --- |
| Roll back app while DB keeps new schema | Old code misreads rows or emits legacy events |
| Shift traffic to Region B | Clients keep Region A sockets; session & write ownership issues |
| Promote Region B to primary DB | Cannot auto-revert to A; A may hold divergent writes |
| Restore B to earlier point in time | Recent A or external provider txns missing from B |
| Replay queues post-restore | Consumers create duplicate orders/emails/webhooks |
| Toggle feature flag off | Data already created by the new feature persists |
| Switch payment providers | Pending txns on old provider still need reconciliation & idempotency |

### 15.1. Overall Coordination Flow

~~~mermaid
flowchart TD
    A["Detect and verify user impact"] --> B["Declare incident / IC per policy"]
    B --> C{"Main incident source to mitigate?"}
    C -->|"Release/config"| D["Assess rollback + schema/contract compatibility"]
    C -->|"Region/traffic"| E["Assess capacity, routing, replication, fencing"]
    C -->|"Data loss/corruption"| F["Assess backups, PITR, source of truth, reconciliation"]
    D --> G["Approve per risk; set stop conditions"]
    E --> G
    F --> G
    G --> H["Execute in bounded scope; log decision and change ID"]
    H --> I["Measure journey SLIs, data, queues, all affected cohorts"]
    I --> J{"Sufficient recovery & stability evidence?"}
    J -->|"No"| K["Stop/expand investigation, escalate, pick alternate path"]
    K --> C
    J -->|"Yes"| L["Update status, handle backlog, revoke rights, postmortem"]
~~~

Workflows **do not require finishing root-cause investigation before mitigating**. Still, understand mitigation risks, hold valid authority, and track effects. The IC sequences decisions; Technical Lead and data owners evaluate technical safety.

## 16. Designing a Recovery Capability Test Matrix

Matrices should cover **high-consequence scenarios**, not only easy demos.

| Test ID | Simulated fault | Capability tested | Key PASS condition |
| --- | --- | --- | --- |
| **RB-01** | New deploy causes 5xx | App rollback | Old code compatible with data/schema, user SLIs recover, no new errors |
| **RB-02** | Bad routing config | Config rollback | Exact scope selected, before/after measured, unrelated regions untouched |
| **RB-03** | Feature flag breaks flow | Toggle off / degrade | Business fallback works and already-created data handled cleanly |
| **TR-01** | Region A degrades | Bounded traffic shift | Region B holds capacity, routing converges, latency/errors pass |
| **TR-02** | Primary DB A down | Writer failover | Fencing, lag, and data verified; zero split-brain |
| **TR-03** | Region A recovers | Failback | Data synced, single writer preserved, return triggers no recurrence |
| **DR-01** | Storage / DB lost | Restore from backup | Data readable, app runs accurately, recovery time/point measured |
| **DR-02** | Accidental logic delete | Isolated PITR pre-fault | Target data recovered without discarding valid post-fault writes |
| **DR-03** | Broken log/backup chain | Attempt restore with gap | System flags gap and scores FAIL rather than claiming unproven RPO |
| **DR-04** | Queue/events replayed post-restore | Cross-system correctness | Zero duplicate side effects; DLQ/pending owned and planned |
| **OPS-01** | SSO/PAM fails during rollback | Emergency access | Authorized actors and audit intact; zero shared secrets |
| **OPS-02** | Metrics/tracker fail | Backup verification & logging | Trustworthy data, intact timeline, known blind spots |

### 16.1. Outcome Statuses

- **PASS:** Met all criteria within tested scenario and scope, with evidence.
- **PASS WITH LIMITATIONS:** Partially met goals, with explicit documented limits and risks.
- **FAIL:** Failed safety or recovery criteria.
- **BLOCKED:** Cannot run due to missing conditions, approvals, rights, env, or vendor; assigned owner.
- **NOT TESTED:** Unverified; never counted as PASS.

Score **FAIL** if a drill reveals unavoidable split-brain or missing backup chains, even if the team followed the script smoothly. The aim is knowing real capability, not inflating PASS rates.

## 17. Example Structured Game-Day Plan

The YAML below is a **design document**, not automated production-changing commands.

~~~yaml
exercise_id: checkout-recovery-readiness-001
title: Verify rollback, traffic shift, and data recovery
version: "example-1.0"
owner_team: reliability-operations
approvers:
  - commerce-reliability
  - payments-owner
  - data-platform-owner
  - security-iam

scenario:
  user_journey: paid-checkout
  environment: controlled-test
  region_primary: region-a
  region_secondary: region-b
  hypothesized_failure: release_regression_and_replica_lag

goals:
  rto_target_minutes: 45
  rpo_target_minutes: 5
  accept_only_verified_business_outcomes: true
  # Both RTO/RPO numbers are hypothetical targets for exercise only.

prerequisites:
  - approved_test_scope
  - service_dependency_map_verified
  - target_release_and_schema_compatibility_reviewed
  - backup_chain_and_kms_access_verified
  - oncall_and_incident_command_routes_confirmed
  - independent_telemetry_and_reconciliation_available

phases:
  - id: baseline
    objective: capture_current_user_sli_and_data_state
  - id: application_rollback
    objective: test_scoped_rollback_without_data_incompatibility
  - id: traffic_shift
    objective: validate_capacity_routing_and_single_writer
  - id: isolated_restore
    objective: restore_data_and_verify_business_invariants
  - id: end_to_end_verification
    objective: check_user_journey_backlog_and_consistency
  - id: cleanup
    objective: revert_test_changes_revoke_access_and_record_findings

safety:
  allow_production_data_mutation: false
  allow_real_payment_charges: false
  allow_unapproved_external_notifications: false
  require_test_marker: true
  stop_if:
    - unplanned_customer_impact
    - suspected_duplicate_payment
    - unexpected_data_loss_or_corruption
    - cannot_confirm_single_writer
    - loss_of_reliable_observability
    - scope_or_access_violation

evidence:
  - baseline_and_post_change_sli
  - replication_positions_and_restore_point
  - capacity_and_error_rate_by_region
  - order_payment_consistency_checks
  - backup_restore_log_and_elapsed_time
  - role_approval_change_and_audit_references
  - cleanup_and_privileged_access_revocation

result:
  status: NOT_TESTED
  observed_rto_minutes: null
  observed_rpo_minutes: null
  unexpected_effects: []
  evidence_refs: []
  follow_up_actions: []
~~~

In practice, separate **45m/5m targets** from **measured outcomes**. Isolated tests do not prove full peak-production capacity; record limits and run separate capacity checks.

## 18. Synthesis Scenario: Post-Deploy Payment Failures and Region-Shift Risk

### 18.1. Context

A ticketing system includes **Booking API**, **Payment Adapter**, **Ticket Issuer**, **Order Database**, **Event Bus**, and **Notification Worker**. Region A is primary; Region B is backup with async replication. A new Booking API release adds state WAITING_FOR_ISSUANCE and changes the event format. From 09:05:

- Completion rate for "**book ticket and receive valid ticket code**" drops from ~98% to 73%.
- Payment provider still approves charges; Ticket Issuer sees delayed event queues.
- Region A hits intermittent DB connection errors; Region B replica has fluctuating lag.
- One engineer proposes rolling back code; another proposes shifting all traffic to Region B.
- Compatibility between newly written data/events and old code is unverified.

**Recovery objective:** Valid buyers get valid tickets without double charges, slots/tickets are never double-issued, and pending transactions have a resolution plan.

### 18.2. Coordinated Decisions

| Illustrative time | Decision | Why evidence is needed |
| --- | --- | --- |
| **09:06** | Provisional incident declared; Booking/Payments/Data/Ticket Issuer paged | User impact and unclear transaction state risk |
| **09:09** | IC splits code/DB/event workstreams, logs hypotheses | Never infer causality from simultaneous errors |
| **09:12** | Technical Lead proposes rollback | Must confirm old code reads WAITING_FOR_ISSUANCE and new events |
| **09:15** | Data Owner checks replication lag, writer ownership, txn checkpoints | Never promote B if missing writes or split-brain risk exists |
| **09:18** | Evaluates safe degradation or scoped canary | May cut impact without corrupting ticket/money state |
| **09:25** | Authorized measure improves new transactions | Insufficient to claim earlier transactions recovered |
| **09:40** | Reconciles tickets, payment refs, events, backlogs | Must prove business outcomes, not just HTTP 202 |
| **Post-incident** | Updates runbooks, contract tests, failover drills, log evidence | Systemic learning, no personal blame |

Timestamps and percentages are **academic examples**, not SLAs. If major ticket/payment corruption surfaces, adjust severity and pull in specialized roles per policy.

### 18.3. Why Two "Fast" Fixes Can Backfire

**Immediate code rollback:** If old code cannot parse new event formats, Ticket Issuer may drop messages or misbehave. Check compatibility; consider **forward fix** or disabling the new branch with rules for already-created rows.

**Instant 100% shift to B:** If B lags behind A while A still accepts writes, ticket/money records diverge across regions. Shifting first requires **fencing, lag/commit checks, capacity, routing convergence, and failback rules**. Otherwise, pausing sensitive writes while protecting data and communicating beats splitting state.

**Restore to pre-fault time:** Wipes tickets paid validly after the recovery point. Restore in isolation, reconcile with the payment provider, and run an approved backfill plan.

### 18.4. Certainty-Appropriate Status Message

> "Since approximately 09:05, some customers may see payments succeed without receiving a valid ticket code. Our response team is verifying transaction recording and ticket issuance; root cause is not yet confirmed. If your payment was approved without a ticket, please check status via support before attempting another payment. We will update on the published schedule."

Messages require verification/approval by **Communications and authorized roles**. Once new transactions stabilize, announce only **improved / monitoring** until backlog reconciliation has a solid plan and evidence.

## 19. Closing a Test: Cleanup and Access Hygiene

Many technical game days hit their change goals yet leave **traffic weights, feature flags, snapshots, emergency sessions, or replay jobs** dangling. A test ends properly only when:

1. **Confirm target end state:** Which production configs must revert and who verifies?
2. **Restore approved routing/configs:** Keep canary tests from catching real traffic unintentionally.
3. **Block test side effects:** Disable outbound jobs/webhooks/emails/payments; clean up resources per policy.
4. **Protect or purge test data per policy:** Especially snapshots/backups holding sensitive info, creds, or identities.
5. **Revoke access:** Close JIT/break-glass or vendor accounts, revoke/rotate as needed, log evidence.
6. **Reconcile timeline:** Compile commands, approvals, metrics, outcomes, and failed checks.
7. **Verify post-drill SLIs:** Confirm zero lingering degradation across linked systems.
8. **Create action items:** Every FAIL/BLOCKED/NOT TESTED gets an owner, due date, and re-test.

Aborting a test because a safety guardrail tripped **is not a personal failure**. It is a valuable signal fixing processes without losing real data.

## 20. Test Reports and Readiness Metrics

### 20.1. Minimum Evidence

| Field | What to record |
| --- | --- |
| **Test ID / version / time** | Scenario, doc version, timestamp, and timezone |
| **Scope** | Environment, region, cohort, dataset, app version |
| **Failure assumption / injection** | Live fault injected or tabletop only? |
| **Participants / permissions** | Roles, owners, approvers, abort authority |
| **Baseline evidence** | Pre-test SLIs, data, lag, traffic, capacity |
| **Execution timeline** | Timestamped steps, decisions, change IDs |
| **Result per phase** | PASS, PASS WITH LIMITATIONS, FAIL, BLOCKED, NOT TESTED |
| **Observed RTO/RPO** | Measurement method, timestamps, recovery point, data gaps |
| **Business invariants** | Reconciliation results, missing/duplicate txns, backlogs |
| **Stop / rollback / cleanup** | Safe abort proof, final state, revoked rights |
| **Limitations & action items** | Unproven items, owners, due dates, re-test criteria |

**Never scrub failures from reports** to polish pass rates. Unverified limits dictate which options are actually safe during real outages.

### 20.2. Metrics to Track

- **Recovery capability coverage:** % of critical services/journeys with tested rollback, shift, or restore scenarios.
- **Scenario test pass rate:** Separate full PASS, limited PASS, and NOT TESTED; never conflate test count with readiness.
- **Observed recovery time:** Impact/test start to satisfactory user outcome; break down detection, decision, execution, verification.
- **Observed data loss & RPO gap:** Missing data vs. recovery point, reconcilable share, and unrecoverable loss.
- **Time to authorized action:** Time to obtain properly scoped rights and approvals.
- **Failover convergence:** Time for traffic to reach target cleanly; volume lingering on old paths.
- **Destination capacity headroom:** Safe spare capacity remaining in target region post-shift.
- **Data consistency check pass rate:** % of business invariants passing post-restore/failover.
- **Rollback compatibility coverage:** Tested release/schema/event combinations vs. supported variants.
- **Cleanup & access revocation:** % of tests ending with routing, resources, and special rights verified clean.
- **Action closure with retest:** % of FAIL/BLOCKED items fixed and re-verified rather than merely closed.

Interpret metrics alongside **risk level, service class, data volume, environment, and production fidelity**. Never use execution speed to blame staff or pressure skipping data checks.

## 21. Running Periodic and Change-Triggered Drills

### 21.1. When Must Capabilities Be Re-Tested?

| Change | Affected capability | Re-verification |
| --- | --- | --- |
| Breaking schema migration | App rollback | Backward/forward compatibility and forward-fix plan |
| New payment method / provider | Traffic/provider shift, reconciliation | Idempotency, pending txns, per-method journey |
| DNS / LB / service mesh change | Traffic shift | Routing convergence, TTLs, connection drain, fallback |
| New region or AZ launch | Failover / capacity | Quotas, secrets, data lag, network, health, failback |
| DB engine / version upgrade | Restore & PITR | Backup compatibility, WAL/binlog, extensions, checksums |
| Retention / backup storage change | Data recovery | Recovery points, immutability, keys, chain integrity |
| IAM / SSO / PAM / KMS change | Executing recovery | Emergency access, approvals, audit, revocation |
| Event schema / queue change | Rollback & replay | Consumer compatibility, dedup, order, backlogs |
| Incident breaks an operation | Runbooks / recovery capability | Re-test the exact FAILED branch with real responders |

Teams can run quarterly tabletops and risk-scaled technical drills based on **risk and change velocity**; no single schedule fits every stack. Major data or failover changes should run appropriate validation inside release workflows before trusting recovery plans.

### 21.2. From Game Day to Blameless Postmortem

In post-incident reviews, ask:

- What wrong assumptions did we hold about old code, replication, backup chains, or capacity?
- Why did responders miss risks before shifting regions?
- Did dashboards mask lag or specific customer segments?
- Which approval/access steps slowed recovery and can be improved safely?
- Did any step rely on a runbook author's memory or a single individual?
- Which actions require **re-testing** post-fix, by what objective criteria?

Write action items with **owner, due date, evidence, and re-test**. Avoid "engineers must be more careful"; fix designs, guardrails, observability, docs, rights, and tooling.

## 22. Common Mistakes

| Mistake | Consequence | Improvement |
| --- | --- | --- |
| Hitting rollback without checking schemas/events | Old code misreads/writes or breaks consumers | Compatibility tests and expand–migrate–contract |
| Equating code rollback with data rollback | New-format data stays incompatible | Separate data migration / forward-fix plans |
| Shifting 100% traffic immediately on region fault | Target overloads or lacks fresh data | Capacity tests, canary where valid, lag/fencing |
| Assuming DNS edits switch every client instantly | Cached resolvers & stale sockets split writes | Measure convergence, sessions, TTLs, draining |
| Failing over primary DB without fencing | Split-brain, dual writers | Failover runbook with single-writer/quorum guardrails |
| Using replication as backup | Deletes/corruptions replicate rapidly | Independent backups, retention, PITR tests |
| Trusting backup job Success alone | Missing logs/keys prevent restore | End-to-end restore rehearsals |
| Testing restores by overwriting prod | May wipe valid live data | Isolated test first, approvals, reconciliation plan |
| Measuring RTO from hitting restore button | Hides detection, decision, verification time | Explicit end-to-end measurement milestones |
| Claiming RPO=0 from config labels | Real lag/commit gaps exist | Reconcile recovery point against evidenced txns |
| Replaying queues without idempotency | Duplicate notices, orders, or charges | Dedup, authoritative state, data owner |
| Treating API HTTP 200 as recovered | Bad data/txns or backlogs remain | User-outcome SLIs and invariants |
| Mirroring live payment traffic | Triggers double side effects | Shadow only proven write-blocked paths |
| Drilling while telemetry is broken | Blind to impact, hard to abort | Stop conditions and independent signals |
| Never testing failback | Returning to old region causes recurrence/split-brain | Dedicated failback design, sync, fencing |
| Leaving test rights/traffic active | Long-term risk after game day | Cleanup checklist, audit, final confirmation |
| Marking untested branches as PASS | False sense of security | NOT TESTED/BLOCKED with verification plans |

## 23. Practical Exercise

**Context:** A medical booking system comprises **Appointment API, Identity, Slot Database, Payment Adapter, Notification Worker, and Event Bus**. Region A is primary; Region B is backup. DB replicates asynchronously. A new release modifies booking event format and adds a slot status field. Nightly full backups and continuous transaction logs exist, though PITR has not been drilled in three months.

In a simulated drill:

- **A — 09:05:** New release spikes booking errors; on-call proposes immediate rollback.
- **B — 09:10:** Region A loses connectivity intermittently; Region B shows replication lag with unclear last commit position.
- **C — 09:14:** Evidence shows some buyers had payments approved without receiving booking codes.
- **D — 09:20:** An earlier faulty command updated a batch of slots wrongly in DB; replica applied the change too.
- **E — 09:30:** API dashboard looks normal yet Notification Worker shows backlog and users report missing notices.

**Tasks:**

1. Build an **option-selection table** (rollback / traffic shift / restore / forward fix) matching symptoms and risks for A–E. Do not assume all should execute.
2. Identify which code versions, event schemas, and migrations need checking before rolling back A; describe an incompatible old-code scenario.
3. Design a rollback test with **safe scope, baseline, permissions, stop conditions, and outcome verification**.
4. Diagram data and routing between regions; specify how to prove **fencing, single writer, replication lag, capacity, and failback** before shifting traffic in B.
5. Explain why **RPO** and **RTO** differ; specify how to measure a simulated recovery and which evidence to retain.
6. For C, write **invariants** for Appointment–Slot–Payment and idempotency rules preventing double charges/bookings.
7. For D, explain why replication does not replace backups; plan an **isolated PITR restore** reconciling valid post-fault updates before touching live data.
8. For E, define **mitigated/recovered/closed** criteria, separating booking confirmation from post-processing notices.
9. Write a **YAML test case** covering persona, scope, failure assumption, RTO/RPO targets, steps, pass/fail, approval, stop condition, evidence, and cleanup.
10. Design a tabletop/game day with IC, Technical Lead, Data Owner, Traffic Owner, Security, and Comms; include at least four injects and three action items with owners/due dates/re-test criteria.

**Self-check hints:**

- Code rollback post-migration can be unsafe; check **schema/contract compatibility**—sometimes forward fixes win.
- For region failover, **replication lag and writer ownership** are higher safety gates than fast routing swaps.
- Approved payments lacking booking codes need **authoritative reconciliation**, not blind retries.
- Logic bugs in Slot Database likely replicated; use **PITR/backups**, not failover alone.
- Notification Worker backlog may not block booking outcomes if SMS is post-processing, yet stays customer impact to track.
- PASS results bind to **environment, data, time, and evidence**, never extrapolating tabletops to live production.

## 24. Acceptance Checklist for Rollback, Traffic Shifting, and Data Recovery

- [ ] Documented **critical journeys, dependency graphs, service owners, RTO/RPO**, and user-outcome criteria.
- [ ] Every measure has **runbooks, permissions/approvals, activation rules, stop conditions, owners**, and escalations.
- [ ] Rollbacks tested against relevant **versions, configs, schemas, events, APIs, sessions, and background jobs**.
- [ ] **Irreversible or lossy migrations** have forward-fix / restore / reconciliation plans.
- [ ] Feature flags or degradation skip no mandatory steps and introduce zero data corruption.
- [ ] Traffic shifts verified **routing convergence, DNS/cache/sessions, capacity, quotas, secrets, health checks, and vendors**.
- [ ] For data-mutating systems, verified **replication lag, commit semantics, fencing, and writer ownership**.
- [ ] **Safe failback plan** exists once primary region recovers—never one-way failover only.
- [ ] Backup inventory/chains, encryption keys, retention, and restore targets thoroughly checked.
- [ ] Executed scenario-based **isolated restore rehearsals** with elapsed-time and recovery-point evidence.
- [ ] Reconciled **business invariants, valid transactions, events/queues/retries/DLQs, and downstream data**.
- [ ] **Observed RTO/RPO** defined with crisp milestones; limits and data gaps honestly logged.
- [ ] Tests use **approved environments/scopes, baselines, observers, stop conditions, and test rollbacks**.
- [ ] Fresh, reliable telemetry catches errors/side effects post-change.
- [ ] When SSO/PAM/control plane breaks, emergency access and rights follow **audited policy**, zero shared credentials.
- [ ] Production change decisions record **approver, executor, timestamp, change ID, and outcome** in the timeline.
- [ ] Communications have templates for **investigating/mitigating/partial recovery/recovered**, avoiding guessed causes or ETAs.
- [ ] **Mitigated/recovered/closed** criteria remain separate and grounded in user functions, data, backlogs, and open items.
- [ ] Post-game-day, **routing, test resources, special rights, and test data** are cleaned/revoked per policy.
- [ ] Results table tracks **PASS/PASS WITH LIMITATIONS/FAIL/BLOCKED/NOT TESTED** with evidence and limits.
- [ ] Gaps receive **owners, due dates, and re-tests**; runbooks update after changes/incidents blamelessly.

**Key takeaway:** Recoverability is not proven by having a rollback button, a multi-region load balancer, or green backup jobs. It is proven when responders can **pick the right option under uncertainty, hold execution authority, control data consequences, measure user impact, and confirm recovery with evidence**—including halting an unsafe plan. That turns rollback, traffic shifting, and data recovery into dependable Incident Management capabilities instead of paper hopes.
