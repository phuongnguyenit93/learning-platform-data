# Data retention

## 1. Data retention is a security requirement

Data retention defines why data is kept, for how long, in what state, who may use it, and how it must be handled when no retention basis remains.

A complete retention requirement contains more than a day count. It must specify data type, clock-start event, related copies, end-of-term action, and enforcement evidence.

For instance, “keep support cases for 90 days” leaves too much unspecified:

- 90 days from creation, last edit, or case closure?
- Do conversations and attachments share the same duration?
- How are copies in search indexes, export files, and backups handled?
- At expiration, are reads blocked immediately or left waiting for a deletion job?
- If an evidence-preservation hold exists, who may place and lift it?
- How do we prove data is neither deleted early nor kept overdue?

In security requirements design, retention balances two risk groups. Keeping too long expands the data exposed to leaks, misuse, or unintended recovery. Deleting too early can destroy evidence, break recoverability, or disrupt justified business operations.

The goal is turning those needs into measurable, verifiable conditions across the data lifecycle.

## 2. Distinguish retention from related mechanisms

| Concept | Meaning | What must not be assumed |
| --- | --- | --- |
| Retention policy | Rules for keeping and disposing of data by type, purpose, and condition | Not automatically enforced merely by being documented |
| TTL | Lifetime a mechanism attaches to a record or object | May govern only access expiration or cleanup schedules; does not prove all copies deleted |
| Cache expiry | End of reuse window for a cache entry | Does not govern lifetime of source data |
| Archive | Moving data to another state or storage tier | Data still exists and still needs access control, retention limits, end-of-life handling |
| Soft delete | Marking data hidden from normal flows | Source data may remain intact and recoverable |
| Logical deletion | Removing data from accessibility under a logical model | Does not prove unrecoverability from storage media or other copies |
| Media sanitization | Processing storage media to make recovery infeasible per selected assurance level | Cannot be inferred solely from a delete API returning success |
| Backup retention | Rules for keeping and destroying recovery copies | Does not allow turning backups into unbounded historical archives |
| Anonymization | Processing to limit identifiability within evaluated context | Dropping names or swapping tokens is insufficient to claim anonymity |

State clearly the assurance level of end-of-lifecycle actions. NIST describes media sanitization by making access to target data on media infeasible for a given level of effort; that goal differs from merely hiding a record from a UI. [NIST SP 800-88 Rev. 2](https://csrc.nist.gov/pubs/sp/800/88/r2/final).

### One piece of data can traverse multiple states

~~~text
Active business service
    -> restricted retention or archival
    -> eligible for disposal
    -> blocked from normal use
    -> deleting across relevant locations
    -> complete within verified scope
~~~

States for data preservation holds or error-handling queues may also be needed. Every state requires explicit access permissions and transition conditions. “Archived” or “soft deleted” should not be terminal states when policy requires deletion.

## 3. From objectives and threat model to retention requirements

### 3.1. Assets needing protection

Beyond primary business content, examine:

- Identifying data, correspondence, and attachments.
- Access logs, audits, traces, and debug data.
- Objects in file stores, old versions, and cross-region copies.
- Search indexes, caches, reports, export files, and derived data.
- Queues, retry records, and dead-letter queues.
- Snapshots, recovery copies, and data restored into temporary environments.
- Retention policies, timestamp anchors, and hold or deletion orders.
- Cryptographic keys if end-of-life access restrictions depend on keys.

Fields governing retention decisions also require integrity protection. If users can arbitrarily edit start anchors, they can prolong retention or trigger premature deletion.

### 3.2. Illustrative risk table

| Threat or mistake | Consequence | Outcome to specify |
| --- | --- | --- |
| Broad collection without disposal schedule | Sensitive data store grows forever | Each data group has approved purpose, owner, and duration |
| Anchoring on technical reads or updates | Old data never reaches expiration | Authoritative business anchor not reset out of policy |
| Deletion jobs touch only primary tables | Data stays readable via search, exports, or caches | Scope covers inventoried copies and access paths |
| Unauthorized actors shorten audit retention | Loss of investigative evidence | Policy edits and exception deletes properly authorized and audited |
| Keeping everything “just in case” of disputes | Unbounded data retention | Scoped, justified, owner-assigned, reviewed holds |
| Restoring old backups | Expired data returns to active use | Reconcile retention before reopening restored data |
| Accidental deletion on missing metadata | Needed data lost | Defined handling for indeterminate state, alerts, resolution deadlines |
| Cleanup fails while reporting success | Overdue data stays undetected | Per-store status reporting, alerts, and reconciliation |
| Providers keep extra copies | Deletion claims fail reality | Clear processor accountability and verification evidence |

Good requirements connect risk to behavior, enforcement point, and measurement. “Has a cleanup job” describes only an implementation fragment.

## 4. Establish bases, purposes, and accountable owners

### 4.1. Never pick day counts arbitrarily

Sources for retention requirements can include approved business needs, investigative needs, recovery goals, and obligations determined by authorized teams.

For each data group, record:

1. For which purpose data is kept.
2. Who is accountable for purpose and duration.
3. Requirement source and applicable version.
4. Conditions starting, ending, or altering duration.
5. Actions when purpose ends or duration expires.
6. Handling of exceptions and conflicts.

This lesson uses hypothetical durations to illustrate specification methods; it does not establish legal retention periods for specific record types.

### 4.2. Distinguish minimum retention from maximum limits

One requirement may forbid deleting before a certain point. Another may cap keeping data past a certain point.

Never apply a blanket “pick the longest duration” rule everywhere. Doing so may satisfy a minimum retention rule while violating an applicable maximum storage limit.

If requirements genuinely applying to the same data and purpose have incompatible windows, escalate to owners and authorized teams for resolution. Systems must never silently pick a day count or drop one requirement source.

First also examine whether content, fields, or purposes can be split. Keeping transaction evidence does not necessarily require keeping entire conversations and attachments just as long.

### 4.3. Changing purpose is not an unconditional reset

If data must be kept for another purpose, establish the basis for the new purpose, the exact scope needed, and permitted access rights.

Never auto-extend all records simply because a team might want data later. Policy changes must create traceable decisions, not unowned config edits.

## 5. Inventory data by flow, not only by primary table

### 5.1. Every copy needs a rule or inheritance relationship

A record can appear in many places:

~~~mermaid
flowchart LR
    A["Ingestion source"] --> B["Business store"]
    B --> C["Replicas and caches"]
    B --> D["Events and queues"]
    D --> E["Analytics and search stores"]
    B --> F["Managed export files"]
    B --> G["Snapshots and backups"]
    G --> H["Isolated recovery zone"]
    H --> I["Reconcile retention before use"]
~~~

The diagram highlights enforcement points. Never assume deleting at B automatically deletes at C, D, E, F, and G.

Inventories should record data type, storage location, owner, copy-creation path, purpose, duration, disposal mechanism, access rights, and evidence collection method.

Copies serving the same purpose may inherit the source deadline. Data serving a different purpose requires a separate decision. For instance, minimal investigative audits can carry a different duration than the case content they reference, yet must never copy the whole case into audits.

### 5.2. Derived data is not automatically out of scope

Reports, summary tables, embeddings, or pseudonymized datasets can still contain sensitive content or enable linkage.

Determine whether derived data links back to sources, what detail remains, and whether it must update or delete when sources expire.

If wanting to retain an aggregate dataset because it meets identifiability-reduction goals, document evaluation criteria and matching evidence. Never treat a table named “anonymous” as verification output.

### 5.3. Exports and external processors

Files exported to users or partners can leave directly controlled boundaries. Requirements must state actual enforcement capability and evidence limits.

For system-managed exports, specify access expiration, object retention, download controls, and old-version handling. An expired download link does not prove the file was deleted.

For copies already downloaded to other environments, define accountability, disposal request mechanisms, and available evidence. Never report “all copies deleted” based solely on deleting links at the source.

## 6. Specify time cleanly enough to implement

### 6.1. Pick trustworthy start anchors

Examples of distinct anchors:

| Data group | Policy-aligned anchor | Risk if chosen poorly |
| --- | --- | --- |
| Closed cases | Valid closure event | Counting from creation may delete active cases |
| Temporary import files | Ingestion or task completion per contract | Retries can keep files forever |
| Audit events | Event or ingestion timestamp per chosen rule | Late-arriving events skew calculations |
| Share links | Link issuance timestamp | Reading should not auto-extend beyond policy |
| Backups | Defined backup creation time | Confusing backup age with age of records inside |

Never anchor on `updated_at` across all edits if maintenance jobs, reindexing, or metadata updates bump that timestamp.

Business anchors require authoritative sources, protection against arbitrary tampering, and needed change history.

### 6.2. Separate three timestamps

Define:

~~~text
T_anchor: defined business anchor
T_eligible: time data becomes eligible under policy
T_deadline: hard deadline to finish committed action

T_eligible = T_anchor + retention_duration
T_deadline = T_eligible + maximum_processing_delay
~~~

These formulas illustrate fixed-duration policies. Calendar-month, year-end, or event-triggered policies need matching definitions.

The window from `T_eligible` to `T_deadline` is approved processing lag, not an invisible exception. State how data may be read or used during this window.

If wanting to block access at `T_eligible` while allowing 24 hours for disposal, write two separate requirements. Never rely on a daily batch job to claim APIs block right on time if APIs never check expiration.

### 6.3. Units, clocks, and boundaries

Specifications must lock down:

- Whether “day” means a 24-hour cycle or calendar days in a specific time zone.
- Standard used to store and compare timestamps.
- At exact expiration, whether checks use `>` or `>=`.
- Handling of future, missing, or invalid timestamps and late-arriving data.
- Clock sources and acceptable clock-skew limits.
- Whether batch schedules, retries, and reconciliation fit within maximum lag.

If promising one-minute precision while scan intervals and clock skew exceed one minute, the design has not proven compliance.

### 6.4. Data missing anchors or policies

Never default to immediate deletion, and never silently retain forever.

A policy can require restricting access, routing records to an exception queue, alerting owners, and resolving within a dedicated deadline. Final decisions must rely on authoritative sources.

During legacy data imports, plan how to determine anchors and bounded uncertainty. Never use migration date as creation date if that stretches retention out of policy.

## 7. Data preservation holds and controlled exceptions

### 7.1. Separate hold state from usage permissions

A preservation command—often called a hold—temporarily blocks destruction within a defined scope. Holds can serve investigations or directives issued by authorized teams.

A hold does not grant everyone read access or permission to reuse data for new purposes. Access permissions during holds remain strictly governed.

A hold record requires:

- Reference ID, request source, and authorizing party.
- Data scope, tenant, versions, or selection criteria.
- Effective start timestamp.
- Owner, review schedule, and end conditions.
- Access-restriction details if applicable.
- Audits for placing, editing, and lifting holds.

Never use a system-wide hold flag to solve narrow exceptions. Broader scopes demand stronger justification and impact analysis.

### 7.2. Race conditions between placing holds and deletion

A candidate list generated at 01:00 can become invalid by 01:10 if a hold takes effect in between.

Before irreversible actions, verify current conditions under the chosen consistency model. Checking holds once at batch start and deleting unboundedly afterward may violate policy.

Define commit points for holds and decision points for deletions. If destruction finished before the hold took effect, the system must never report preserving that data; accurately report what is no longer available.

### 7.3. Lifting holds does not start a fresh retention cycle

If original expiration has passed, once a hold lifts, data returns to evaluation and disposal per approved policy.

Never restart the full duration from hold-lift date unless a separate justified rule specifies so. Also cap maximum backlog-processing time post-hold rather than leaving data queued indefinitely.

### 7.4. Expired objects currently in use

Long-running jobs, streams, exports, and batches need explicit semantics. May reads continue if jobs started before expiration? Must re-checks happen before emitting more data or writing outputs?

An authorization granted hours earlier should not automatically permit creating new copies after expiration. Any business exception needs explicit scope and limits.

## 8. From requirements to deletion and storage mechanisms

### 8.1. Separate desired outcomes from technology names

Mechanisms include datastore TTLs, object-storage lifecycles, batch jobs, deletion events, partition drops, or key handling.

Requirements still state outcomes: which data is blocked, which data is removed from each store, within how long, and how proven.

For example, “enable 30-day lifecycle” is insufficient if old versions, replicas, or export files sit outside the rule. Verify exact semantics of chosen mechanisms and any lags they permit.

### 8.2. Handle cross-record relationships

Deleting a profile can leave orphaned files, populated indexes, or dangling foreign references.

Identify object groups processed together and which minimal metadata may remain. If keeping tombstones to prevent data re-ingestion, keep tombstones minimal with dedicated access control and expiration.

A tombstone retaining full deleted content merely moves data elsewhere.

### 8.3. Durability, idempotency, and partial failures

Retries must never delete a newly created object reusing a recycled key. Deletion commands should bind to exact objects, versions, or data generations per design.

When one location finishes while another fails, state must show the missing portion. Never record overall `completed` merely because the primary store API succeeded.

Orchestration must support bounded retries, reconciliation, and escalation when overdue. Error queues also need retention limits and must never become permanent stores of original data.

### 8.4. Encrypted data and key destruction

Encryption reduces certain access risks without eliminating retention requirements.

If using key destruction as part of end-of-lifecycle disposal, identify all data sharing that key, key copies, wrapping keys, caches, and plaintext copies. Never call disabling an administrative key “irreversible destruction” if recovery workflows can re-enable it.

Shared keys affect multiple data groups. Key-destruction granularity must match retention units and hold scopes, not merely operational convenience.

## 9. Backups, immutable copies, and preventing data resurrection

### 9.1. Backup age differs from record age

A backup taken today can contain records created years ago. Keeping backups for 14 days describes backup lifecycle, not proof that data inside obeyed source retention.

If overdue data remains in primary stores, new backups keep capturing it. Therefore, never configure backup retention alone while ignoring active-system retention.

Maintain separate deadlines for active data and approved residual bounds inside recovery copies.

### 9.2. Immutable copies must be evaluated at architecture selection

An immutable snapshot or medium may not allow deleting single records. If selecting that mechanism anyway, requirements must state:

- Which data may persist inside copies.
- Why and for how long that persistence is accepted.
- Who may access it and for what purpose.
- When the copy ceases to be recoverable.
- Mandatory actions upon restore.
- What evidence confirms the copy reached end of life.

Never commit to “immediate deletion across all copies” alongside an architecture incapable of it, then treat backup windows as undocumented exceptions.

If requirement sources disallow that residual persistence, change architecture or resolve the conflict with authorities before committing.

### 9.3. Restore into an isolated zone

A procedure can include:

1. Select backup copy and identify applicable policies.
2. Restore into an access-restricted zone closed to business traffic.
3. Load authoritative policy states, holds, and processing history.
4. Recompute data eligible for disposal as of restore time.
5. Remove or restrict data per current requirements.
6. Inspect replicas, indexes, and outputs to be rebuilt.
7. Open service only after security conditions pass.

Never run cleanup based solely on dates inside the backup. Backups can miss deletions or policy changes occurring after creation.

If maintaining an anti-resurrection catalog, define minimal identifiers, authoritative sources, access controls, and lifetimes covering all recoverable old copies. That catalog need not keep deleted contents.

### 9.4. Measure residual bounds honestly

For example, active stores have a 24-hour processing limit after `T_eligible`. Each backup may exist at most 14 days from its defined creation anchor, including destruction execution time.

Expressed formally:

~~~text
T_live_purged <= T_eligible + 24 hours

For every backup b still containing the data:
T_backup_unusable(b) <= T_backup_created(b) + 14 days
~~~

Provided no backup source continues capturing that data after `T_live_purged`, final residual bounds derive from the last capture point plus max backup age.

Without proving that condition, never claim data vanishes completely after “24 hours plus 14 days.”

Marking a backup expired and the moment it actually becomes unrecoverable can differ. Committed deadlines must include the underlying mechanism's lag.

## 10. Logs, audits, and processing evidence

### 10.1. Each log type has a distinct purpose

Debug logs, operational traces, and security audits may require different lifetimes. Never apply a very long duration to all logs just because one audit class needs longer retention.

OWASP emphasizes that logs, temporary debug logs, and copies or extracts thereof must follow applicable retention limits—avoiding both premature destruction and overdue retention. Retention scope therefore includes investigative extracts too. [OWASP Logging Cheat Sheet, Disposal of logs](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs).

From design onward, trim unneeded log contents. Log retention policies are no excuse for recording passwords, access tokens, or full sensitive profiles.

### 10.2. Record evidence without retaining disposed data

Useful evidence can include:

- Command IDs and batch IDs.
- Data group, tenant, and processed store scopes.
- Policy version and evaluation anchor.
- Counts of eligible, held, completed, and failed objects.
- Start time, end time, and per-store acknowledgments.
- Executing actor and exception reason codes.

If per-object identifiers are needed for reconciliation, assess the minimal data to retain and the retention limit of that evidence itself.

Never dump full deleted contents into “deleted” events. Pre-cleanup table snapshots taken as evidence are themselves copies requiring governance.

### 10.3. Semantics of completion states

Distinguish:

- Command accepted.
- Eligibility evaluated.
- Normal access blocked.
- Live stores within scope processed.
- Backups retained under approved exception.
- Committed end-of-lifecycle processing complete.

State names and APIs must reflect real results. Never use one `deleted` flag to represent all assurance levels at once.

An API returning not-found proves behavior for that access path, not that every copy or storage medium has been handled.

## 11. Protecting retention policies and mechanisms

### 11.1. Authorize high-impact actions

Identify who may:

- Define or alter policies.
- Assign data groups and edit business anchors.
- Place, edit, or lift holds.
- Run exception deletions or bulk deletions.
- Pause processing jobs during incidents.
- Restore data and reopen business traffic.

Data read rights do not grant retention-modification rights. Job-execution rights also do not permit shortening audit lifetimes or bypassing holds.

For high-impact scopes, separation of duties or extra controls may be needed per risk assessment. Controls must match data sensitivity and recoverability.

### 11.2. Versioned policies with deterministic impact

When shrinking retention from 180 days to 90 days, does the system apply it to legacy records? If so, large volumes may immediately become eligible for disposal.

When lengthening retention, already-destroyed data does not return. Backups still holding data should also not repopulate live stores merely because the new policy is longer.

Changes need effective timestamps, retroactivity rules, hold handling, capacity plans, and reconciliation evidence.

### 11.3. Keep policies aligned across deployments

Old deployments, separate batch services, and admin tools can drift onto different rules. Maintain an authoritative policy source and version-skew detection.

Software rollbacks must never silently restore expired data or reapply old schedules against current decisions.

When mandatory policies cannot be fetched, specify behavior. Never default to bulk deletion or indefinite retention to mask system failures.

## 12. Example from retention matrix to acceptance criteria

### 12.1. Scope and assumptions

Suppose a customer support platform holds case content, attachments, temporary import files, audits, and backups.

Numbers below are illustrative choices for this lesson. In the example:

- One day equals 24 hours; anchors are stored and compared in UTC.
- For closed cases, the anchor is the active valid closure event.
- Reopening a case before expiration must be an authorized, audited business action; the next valid closure sets the anchor per policy.
- Reading cases, updating indexes, and migrating data never shift anchors.
- Expired data is blocked from normal use; active-store disposal has at most 24-hour lag.
- Valid holds are evaluated before destruction; read permissions follow separate policy.

Never “reopen” a destroyed case to prolong retention. New cases or re-collected data need their own basis and lifecycle.

### 12.2. Illustrative matrix

| Data group | Purpose | Expiration anchor | Example retention window | Action at expiration |
| --- | --- | --- | --- | --- |
| Closed case content | Support reconciliation for chosen window | Valid closure event | 90 days | Block normal reads; process active stores within 24h if no hold |
| Attachments | Supplement case handling | Valid closure event | 30 days | Block downloads; purge content and in-scope versions within 24h if no hold |
| Temporary import files | Complete ingestion task | Trusted ingestion timestamp | 24 hours | Block use after expiration and purge within 24h; unfinished tasks route to owner-assigned exception |
| Minimal audits | Trace actions | System event-recording timestamp | 180 days | Forbid arbitrary early delete; dispose at expiration accounting for holds |
| Recovery backups | Incident recovery | Defined backup creation anchor | Max age 14 days | Unrecoverable past limit; control restore zones |

This table does not replace a full specification. Every row also needs store inventory, owner, disposal method, evidence, and exception validation.

For instance, audits anchored at recording time must specify how late-arriving events are flagged—never letting callers pick timestamps to expire events early.

### 12.3. Measurable requirement set

| ID | Requirement | Acceptance criteria |
| --- | --- | --- |
| RT-01 | Every data group in inventory has purpose, owner, anchor, versioned policy, and end-of-life handling | No inventoried store or flow lacks rules; exceptions have status and resolution deadlines |
| RT-02 | Business anchors never change from reads, technical retries, indexing, or migrations | Running these operations does not extend deadlines; anchor edits occur only via audited valid events |
| RT-03 | Expired data is blocked from normal use within at most 60 seconds after `T_eligible` | All new read, download, and export decisions in scope after cutoff deny, even with warm caches |
| RT-04 | Eligible unheld data is processed in active stores within at most 24 hours after `T_eligible` | Verified per primary store, replica, index, cache, object store, and system-managed export |
| RT-05 | Never destroy data before mandatory minimum retention or while an active hold applies | Tested at time boundaries and concurrent hold placement; irreversible actions require all checks passed |
| RT-06 | Placing, editing, and lifting holds enforce authorization and write audits | Unauthorized actors cannot alter state; lifting holds never auto-resets retention anchors |
| RT-07 | Partial deletion failures never report full-scope completion | State highlights failing locations, reconciles retries, and alerts when overdue |
| RT-08 | Backups never exceed defined 14-day max age and restores never resurrect expired data | Verify backup status; old restores open only after reapplying retention, holds, and disposal history |
| RT-09 | Missing anchors or policies enter exception handling; never silently deleted or kept forever | Owner alerted within 15 minutes of detection; resolution decision within 48 hours per workflow |
| RT-10 | Disposal evidence omits raw deleted content and carries its own retention limit | Reconcile commands and outcomes without building an auxiliary source store; audit reads restricted |
| RT-11 | Policy edits carry versions, effective dates, and retroactivity rules | Old and new records evaluate under right versions; rollbacks never reverse completed disposals |
| RT-12 | Overdue data and processing errors are monitored per store type | Can identify oldest overdue object, blast radius, and owner; successful-job counts never replace effective-state metrics |

RT-03 permits a 60-second blocking lag instead of instantaneous exact-second cutoffs. If business needs demand immediate cutoffs at `T_eligible`, change the requirement and prove a supporting mechanism.

RT-04 excludes backup residuals governed separately under RT-08. When reporting to users or auditors, state exact scope rather than collapsing everything into “everything deleted.”

## 13. Example of a traceable requirement with clear boundaries

~~~yaml
requirement_id: RT-04
risk_id: TH-RETENTION-03
risk: Expired data remains in secondary stores and may be accessed or leaked
data_scope:
  - Closed case contents
  - Attachments in matching policy group
policy_source: Owner-approved retention matrix
time_model:
  timestamp_basis: UTC
  day_definition: 24 hours
  anchor: Valid closure event under active policy
  eligible_at: Closure anchor plus group retention duration
  maximum_processing_delay_hours: 24
eligibility:
  - Reached expiration
  - No active hold at destruction decision point
required_behavior:
  - Process in-scope data at each inventoried active store
  - Create no new copies to evade expiration
  - Report incomplete when any store fails or stays unverified
enforcement_scope:
  - Business store and replicas
  - Search indexes and caches
  - Object storage and in-scope versions
  - Exports remaining under system management
separate_requirements:
  - Block normal use per RT-03
  - Backup handling and restore conditions per RT-08
verification:
  - Unexpired data stays intact
  - Eligible data processed before deadline
  - Concurrent holds respected
  - Failure in one store not masked by success elsewhere
evidence:
  - Policy version and evaluation anchors
  - Per-store outcomes
  - Action audits and reconciliation state
owner: Case team, data team, and storage operations team
~~~

This is an illustrative specification, not deployment config. Real systems tie each `enforcement_scope` item to concrete inventories, enforcement mechanisms, and accountable owners.

An RT-04 measurement can use:

~~~text
For each eligible, unheld object x:
    completion_time(x, live_scope) <= eligible_at(x) + 24 hours

Record completion_time only once every store in live_scope acknowledges
or is verified by an approved equivalent mechanism.
~~~

If a store goes unobserved, status is unverified or failed per procedure; never treat silence as proof of deletion.

## 14. Risk-based verification and operational design

### 14.1. Time-boundary testing

Prepare test data at these points:

- Just before `T_eligible`.
- Exactly at `T_eligible`.
- Past access-blocking cutoff.
- Just before and after disposal deadline.
- With pre-expiration holds and holds placed near destruction time.
- Missing anchors, future anchors, or undefined rules.

Use controllable clocks inside test environments where appropriate. Never shift system clocks on live serving infrastructure just to run tests.

Test both allowed and forbidden behavior. Observing old data disappear alone does not prove the system does not delete still-needed data prematurely.

### 14.2. Copy-scope testing

Create recognizable synthetic data via normal business paths, age or simulate it to expiration, then inspect per inventory:

1. Read and download APIs.
2. Primary store and related replicas.
3. Search, caches, and file stores.
4. Queues, retries, and system-managed exports.
5. In-scope analytics sets or derived data.
6. Backups still holding data and residual rules.
7. Post-recovery reopening conditions.

Never rely solely on “affected rows” from one delete statement to conclude whole-system compliance.

Canary string searches spot some copies, yet data can be normalized, chunked, or transformed. Pair schema, data-flow, and storage inspection rather than treating a negative search as absolute proof.

### 14.3. Authorization and race-condition testing

Test actors with read rights but no policy-edit rights, batch-operator actors, and cross-tenant unauthorized actors.

Concurrency cases to include:

- Hold placed after candidate selection yet before destruction.
- Hold lifted while an older batch sits queued.
- Case validly reopened before expiration during retention evaluation.
- Retried delete commands after object or version changed.
- Policy updated mid-batch.
- Lagging consumer still processing stale events.

Designs must define deterministic outcomes by decision point and version rather than depending randomly on execution order.

### 14.4. Fault and recovery testing

Induce outages per store, delete API errors, quotas, lost events, mid-run batch crashes, and process restarts.

Results must prove:

- Ineligible data is never mistakenly deleted.
- Holds are never bypassed because state sources are temporarily unreachable.
- Full-scope completion is never reported when errors remain.
- Retries never alter command semantics.
- Alerts fire within specified deadlines.
- Expired data never re-emerges via restores, replays, or index rebuilds.

When restoring old snapshots, also test when current policy systems are unreachable. If mandatory conditions cannot be verified, data must remain closed rather than opening under an unspecified permissive assumption.

### 14.5. Test data and evidence

Use synthetic data, test tenants, and appropriately isolated stores. Irreversible destruction runs only against test-designated objects.

Reports should capture anchors, policy versions, enforcement points, results, and unverified portions. Never copy real data into reports to prove deletion.

Test cases prove behavior for exercised scope. Whole-system commitments also require matching inventories, configurations, operational runbooks, and monitoring evidence.

### 14.6. Operational metrics must reflect effectiveness

Useful metrics include:

| Metric | What to know |
| --- | --- |
| Eligible uncompleted objects | Broken down by data type, store, and hold state |
| Max overdue lag | Catches tail violations hidden by averages |
| Objects missing anchors or policies | Tracks unevaluable items instead of omitting them from reports |
| Per-store processing failures | Identifies secondary stores or regions holding lingering data |
| Overdue holds and reviews | Catches prolonged exceptions lacking review |
| Backups exceeding max age | Verifies destruction results, not just schedule configs |
| Unreconciled restores or replays | Prevents reopening unverified data |
| Inventory coverage | Shows how many stores and consumers metrics represent |

When committed to a hard upper bound, reporting p95 or averages alone does not prove every object complies. Track boundary violations and blind spots explicitly.

When expiring volumes outpace cleanup capacity, pair backlog burn-down with risk prioritization and capacity plans. Never push configured deadlines outward just to make overdue counts vanish.

## 15. Misleading requirement statements

| Phrasing | What is missing | How to clarify |
| --- | --- | --- |
| Retain data for 90 days | Start anchor, scope, and expiration action | State data group, event, access rights, and deadline |
| Delete immediately upon expiration | “Immediately” lacks measurement points and bounds | Specify blocking lag, disposal lag, and measurement points |
| Use `updated_at` as anchor everywhere | Technical edits extend retention forever | Use authoritative business events |
| Pick longest duration to be safe | May violate maximum retention limits | Resolve by requirement sources and owner decisions |
| Archiving ends retention duty | Data still exists | Apply limits and permissions to archival tiers |
| Soft delete is complete deletion | Still readable or recoverable via other paths | State assurance level and copies to process |
| 14-day backups mean data lasts 14 days | New backups keep capturing overdue data | Govern both sources and final capture anchors |
| Holds let everyone keep reading | Confuses preservation with usage permission | Separate destruction blocks from read authorization |
| Lifting hold restarts retention from scratch | Unjustified extension | Re-evaluate per original anchor and approved policy |
| Successful job means compliant | Can miss secondary stores or partial errors | Reconcile outcomes across scope and deadlines |
| Encrypted so safe to keep forever | Purpose and residual risks remain | Apply lifecycles to data, keys, and copies |
| Restores return snapshot directly to use | Can resurrect expired data | Isolate and reapply authoritative state before opening |

A trustworthy retention requirement answers which data must stay, why, until when, who can use it in each phase, and what evidence proves end-of-lifecycle handling. Those answers must stay consistent from threat model and storage architecture through testing and operations.
