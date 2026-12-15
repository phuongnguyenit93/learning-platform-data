# Secure deletion

## 1. Secure deletion is a requirement about data and recoverability

Secure deletion aims to terminate the ability to access or recover target data within a defined scope and assurance level. When specifying it, state who might try to recover the data, what permissions or tools they hold, and which copies fall under the system's responsibility.

An account vanishing from the UI does not prove its profile was removed from databases, search indexes, object storage, logs, and backups. Conversely, destroying entire physical storage devices is not an appropriate mechanism for deleting one customer in an active multi-tenant system.

In the security requirements module, the problem must translate into verifiable questions:

- Which data qualifies for deletion and who is authorized to request it?
- When must permission to use the data cease?
- Which copies are deleted directly, which wait out retention, and which require key handling?
- What mechanism prevents data from reappearing via retries, replays, syncs, or restores?
- What evidence suffices to conclude completion at each level?

NIST defines media sanitization by making access to target data infeasible for a given level of effort. Refer to [NIST SP 800-88 Rev. 2 — Guidelines for Media Sanitization](https://csrc.nist.gov/pubs/sp/800/88/r2/final) when building requirements at the storage-media layer.

Specifications must link application-level deletion to storage lifecycles. A phrase like “permanently delete after 24 hours” must state where the clock starts, where deletion occurs, and how “permanent” is proven.

## 2. Distinguish states and assurance levels

| Concept | Meaning | What is not proven by that action alone |
|---|---|---|
| Access suppression | Stops users or workloads from using data | Bytes or copies may still exist |
| Soft delete | Marks deleted status, often retaining recovery | Source data may remain fully intact |
| Logical deletion from store | Removes records or links via storage system APIs | Data may persist in old versions, free space, or backups |
| Media sanitization | Processes data on storage media per selected assurance level | Requires defining media scope and suitable technique |
| Cryptographic erase | Processes related keys so plaintext recovery becomes infeasible in defined model | Must prove encryption conditions, key scope, and key copies |
| Anonymization | Transforms data to achieve non-identifiability in evaluated context | Results require separate assessment; swapping names or IDs is insufficient |

At the storage-media layer, NIST distinguishes **clear**, **purge**, and **destroy**: respectively aiming against simple recovery via standard interfaces; against recovery with state-of-the-art laboratory techniques; and rendering media unusable while protecting target data. See [NIST SP 800-88 Rev. 2, section 3.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r2.pdf).

Choose levels by media type and risk. Never map an SQL command or a “Delete” button directly to purge or destroy guarantees.

An API may return “deletion request accepted” immediately upon creating a workflow. Separate that message from “removed from operational systems” and “processed across all in-scope copies.”

## 3. Mapping data and copies

### 3.1. Scope does not stop at primary records

Suppose a service stores user profiles and document attachments. A deletion request can affect:

| Storage location | Data that may exist | Questions to specify |
|---|---|---|
| Primary database | Profiles, relationships, child tables | Deletion criteria, foreign keys, separately retained data? |
| Read replicas | Copies of source data | When do deletions propagate; how are lagging replicas handled? |
| Caches | Values, query results | Can stale data be served or reloaded from old sources? |
| Search indexes | Content and snippets | Do document deletes, refreshes, and rebuilds honor deletion state? |
| Object storage | Files, thumbnails, previews | Are there versions, cross-region copies, or incomplete uploads? |
| Queues and dead-letter queues | Event payloads, failed tasks | Can replays recreate data or retain raw payloads too long? |
| Analytics stores | ETL tables, materialized views | Are there linking identifiers or traces requiring handling? |
| Exports and staging | CSVs, PDFs, temp files | Who holds artifacts, distribution limits, and cleanup rules? |
| Logs and traces | Request payloads or errors | Do they hold data needing deletion; retention and read rights? |
| Snapshots, backups, archives | Point-in-time data images | How long until the last copy expires; how are restores handled? |
| Devices or external recipients | Downloads, partner integrations | What authority and mechanisms exist; where do responsibilities end? |
| Key systems | Direct keys, wrapped keys, key copies | Do any paths still allow decrypting target data? |

Inventories must bind to owners and outcome-confirmation mechanics. If a downstream system stays uninventoried, coordinators cannot claim everything is handled merely by counting what they know.

### 3.2. Target deletion scope precisely

Requirements must distinguish deleting an account, a business profile, a document, a tenant, or an expired retention range. One person may span multiple tenants, while one record may contain multiple people's info.

Never rely solely on current email as the deletion key if emails can change or be reassigned. Use stable IDs and context accurately identifying target data, including tenant and object version or generation where needed.

For aggregates or models built from source data, projects must define relationships to subjects and applicable rules. Never promise deleting one source row removes all influence of that row from every derived output.

## 4. Risks, retention, and deletion eligibility

### 4.1. Threat model

| Risk | Scenario | Requirement objective |
|---|---|---|
| R1: data remains usable | APIs, caches, or search return content after deletion anchor | Stop serving within defined deadline |
| R2: restored from copies | Backups or object versions still hold data | Govern copy lifecycles and block state-violating restores |
| R3: recreated via events | Consumers replay old profile-creation events | Enforce deletion state and ordering rules |
| R4: out-of-scope data loss | Deletion job hits wrong tenant or uses shared keys | Check permissions and isolate blast radius |
| R5: silent partial failure | Downstream system times out while job reports done | Per-destination status and controlled retries |
| R6: recovered from media | Party with device or storage privileges recovers residual data | Sanitization method matching threat model |
| R7: decryption path survives | Keys in caches, backups, or other wrappings stay usable | Cover all in-scope key recovery paths |
| R8: evidence creates new copy | Deletion logs write full deleted records | Minimize audit data and manage retention |

### 4.2. Retention rules and exceptions must resolve first

Projects may hold retention rules from business, contractual, or applicable obligations. When data sits under a managed hold, workflows must identify decision makers, held portions, expiration, and usage restrictions during the hold.

One hold must not automatically freeze unrelated data. Conversely, deletion workers must never override holds just to hit time metrics. Status must reflect delayed items alongside reasons and re-evaluation schedules.

Distinguish:

- User grace/undo periods if the product offers one.
- Time the request becomes eligible for execution.
- Access-suppression cutoff.
- Operational-store processing deadline.
- Long-term in-scope copy expiration deadline.

If the product allows recovery for seven days, label that phase accurately as pending or soft delete. Never describe data as irreversibly deleted right when the waiting period begins.

## 5. Deletion workflows in distributed systems

### 5.1. From request to execution plan

An illustrative flow:

```mermaid
flowchart LR
    A["Authenticate and check scope"] --> B["Check eligibility and holds"]
    B --> C["Record request and suppress access"]
    C --> D["Plan per store"]
    D --> E["Execute, retry, and reconcile"]
    E --> F["Complete operational stores"]
    F --> G["Track long-term copies"]
    G --> H["Verify and conclude per scope"]
```

Persist enough state to resume if coordinators or workers crash. Designs may pair an outbox tying request writes to emitted events with safely re-runnable jobs. Specific choices must fit the system's transactional guarantees.

Workers must authenticate tasks and verify tenant and target from trusted sources. An `approved: true` field in a message does not prove the sender had deletion authority.

### 5.2. Idempotency and indeterminate outcomes

A delete call may succeed in storage yet time out before the worker receives a response. Retrying must neither widen scope nor erase valid newer data created afterward.

Pseudocode describing requirements, not production code:

```text
handleDeletionTask(task):
    authenticateTaskSource(task)
    verifyTenantAndTargetGeneration(task)
    verifyCurrentDeletionEligibility(task)

    if taskResultAlreadyVerified(task.id):
        return recordedResult

    applyApprovedDeletionAction(task.target)
    verifyResultForThisStore(task.target)
    recordResultWithoutRawPayload(task.id)
```

A “not found” status can be a valid result on a rerun. However, it can also stem from a wrong ID, wrong region, or missing list permissions. Success validation must respect API contracts and destination scope.

If one destination fails, coordinators must retain incomplete status, retry schedules, and overdue alerts. Never flip the whole request to completed just because messages entered a queue.

### 5.3. Preventing resurrection by writes or replays

After source deletion, consumers may process stale messages and recreate profiles. Thus, workflows need mechanisms to block rewrites or recognize deletion requests for that exact data generation.

Deletion ledgers, tombstones, object versions, or watermarks can fit depending on design. Such state must survive long enough to cover all active recovery and replay sources, while carrying its own policy to avoid keeping unneeded identifiers forever.

Tombstones preserve state and ordering only. They do not delete payloads in queues, backups, or other stores.

If a user creates a new account after deleting an old one, distinguish object generations. Old deletion tasks must never accidentally delete valid data of a new account reusing the same email address.

## 6. Deletion in databases, object storage, and derived copies

### 6.1. Databases: query results differ from data on storage

A successful `DELETE` proves target rows were handled transactionally. It does not prove old row versions, recovery logs, or snapshots lost the data.

For instance, PostgreSQL notes `UPDATE` and `DELETE` do not immediately remove old row versions due to MVCC; `VACUUM` reclaims space for reuse. See [PostgreSQL — Routine Vacuuming, Recovering Disk Space](https://www.postgresql.org/docs/current/routine-vacuuming.html#VACUUM-FOR-SPACE-RECOVERY).

Never treat space-reclamation tools as full-system secure-deletion certification. Requirements must consider replicas, transaction logs, snapshots, and underlying media per project accountability.

### 6.2. Object storage: versions belong in scope

An API reporting a current object missing can still hold prior versions. In versioned Amazon S3 buckets, simple deletes insert delete markers while earlier versions remain and require explicit version deletion. See [Amazon S3 — Deleting object versions](https://docs.aws.amazon.com/AmazonS3/latest/userguide/DeletingObjectVersions.html).

Object storage specifications must cover versions, replicas, thumbnails, previews, exported artifacts, and incomplete multipart uploads where applicable. S3 details are examples; real systems must verify contracts of the exact service used.

If retention locks or holds prevent deleting versions, workflows must record appropriate waiting status. Never convert a delete-denied error into success.

### 6.3. Caches, search, and analytics stores

Cache deletion must prevent refilling from lagging replicas or stale query results. Search indexes must handle documents, snippets, and rebuild streams. Analytics stores need linking keys or rules sufficient to isolate in-scope records accurately.

Collect per-destination evidence: test data unreadable via defined paths, scope-accurate reconciliation results, and store processing states. Checking only the primary API misses other access paths the project remains accountable for.

## 7. Storage media and appropriate assurance levels

### 7.1. Techniques must match media types

Sanitization requirements must weigh device type, write mechanics, tool capabilities, and risk when media is reused or decommissioned.

Overwriting a file through a filesystem does not necessarily overwrite every block that ever held data. Copy-on-write, snapshots, or underlying block management can preserve old copies. On flash and SSDs, over-provisioned blocks and wear leveling prevent normal writes from reaching all historical locations.

Therefore, never mandate a universal overwrite-pass count across all devices as proof of secure deletion. Use accepted techniques matched to specific media and operational conditions; consult hardware specifications and organizational policies.

### 7.2. Cloud and managed services

In cloud environments, tenants rarely control individual physical drives directly. Requirements must split responsibilities:

- Applications identify and handle logical data, copies, access permissions, and self-managed key lifecycles.
- Storage services provide deletion, retention, versioning, and contract guarantees.
- Media operators handle physical sanitization or destruction within their assigned scope.

Application-layer evidence can include API results and inventory reconciliation. Media-layer evidence can include sanitization records from the responsible provider. Link both evidence types to committed scope rather than letting a “delete succeeded” call stand in for both.

### 7.3. Media reuse or decommissioning

Procedures must accurately identify assets, current custodians, applied techniques, outcomes, and handoff points. Failed media unable to undergo the selected technique needs an alternate risk-appropriate branch.

Never hand media outside control boundaries solely because a wipe job was scheduled. Release criteria must rest on verified results and formal sign-off.

## 8. Cryptographic erase: key scope defines deletion scope

### 8.1. Conditions requiring specification

The idea behind cryptographic erase is removing decryption capability for target data by handling keys. To use this as a conclusion basis, projects must establish:

- Everywhere target data was encrypted prior to writing.
- Whether plaintext copies, exports, temp files, or keys sit outside processing scope.
- Which keys directly encrypt data vs. wrap or enable recovering those keys.
- How key copies, versions, key caches, and key backups are handled.
- What evidence proves no key recovery path remains within the defined model.

Key deletion cannot erase plaintext copies already sent outside control boundaries. Likewise, rotating current keys does not prove historical data is undecryptable if old key versions remain retained to read backups.

### 8.2. Envelope encryption and shared keys

Illustrative model:

```text
Wrapping key K
    ├── wrapped DEK-A → data A
    └── wrapped DEK-B → data B

DEK: data encryption key
K: key used to wrap DEKs in this example
```

If DEK-A is deleted only from the live database while backups retain DEK-A wrapped under K, keeping K can still restore decryption capability for data A.

Destroying a shared K breaks decryption for data B outside deletion scope. Hence, key granularity must align with deletion units and surviving recovery requirements.

Designs can establish dedicated key boundaries per object or deletion group. Still, projects must verify every recovery path, blast radius, and operational cost. Adding a key box to a diagram does not automatically satisfy cryptographic erase.

### 8.3. Disabling, scheduling deletion, and key destruction are different states

Disabled keys can be re-enabled by admins. Keys scheduled for deletion can sit in waiting windows or remain cancelable depending on the service. Workflows must reflect real states.

For example, AWS KMS distinguishes disabling, scheduling deletion, and actual key deletion; scheduled deletion enforces a mandatory waiting period. The service also notes effects on already-extracted data keys can differ from KMS key state. See [AWS KMS — Delete an AWS KMS key](https://docs.aws.amazon.com/kms/latest/developerguide/deleting-keys.html).

Thus, “cannot decrypt via live KMS API” must separate from “key cannot be recovered.” If processes hold plaintext DEKs in memory or components keep copies, changing KMS status has not closed all decryption paths.

Projects must not declare cryptographic erase complete merely because an API request succeeded. Require final status, key-scope audits, and evidence for chosen conditions.

## 9. Backups, retention, and preventing data resurrection

### 9.1. Immutable copies require enforceable policies

Backups may disallow deleting individual records or carry immutability locks. Requirements must then state retention limits, access controls, permitted restore cases, and post-restore deletion enforcement.

Never promise instant per-record erasure from every backup if the architecture cannot deliver it. Controlled expiration lifecycles or appropriate encryption designs are valid options, provided assurance levels and completion times are explicitly stated.

Inventory full backups, incrementals, archive logs, snapshots, cross-region replicas, and copies made for restore drills. New copies of old backups must never silently stretch lifetimes past contracts.

### 9.2. Restore into isolated zone then reconcile

Simulated scenario:

```text
09:00  backup captures profile P
09:15  eligible deletion request for P is accepted
10:00  P is processed in operational stores
11:00  system needs to restore the 09:00 backup
```

Procedures must keep the recovery environment closed to users. Before allowing reads, apply deletions occurring after the snapshot and check derived copies to be rebuilt.

Deletion ledgers or equivalent decision sources must be protected, recoverable fresh enough, and scoped adequately. If the ledger itself restores back before the deletion request, the system loses reconciliation information.

Illustrative flow principle:

```text
restore snapshot inside isolated zone
    → verify deletion decision source
    → apply active requests up to chosen watermark
    → handle replays and rebuilt indexes
    → verify outcomes
    → allow serving
```

If decision-source freshness cannot be proven, remain closed per policy. Never open access first and promise a cleanup job will run later.

### 9.3. Retention calculates from the last surviving copy's lifecycle

Suppose operational cleanup takes at most one day. Meanwhile, a fresh snapshot might still capture the data. If snapshots live up to 30 days and expiration cleanup adds up to one day, total bounds from eligible request time can reach:

```text
1 day operational store processing
+ 30 days max lifetime of last snapshot containing data
+ 1 day expiration processing
= 32 days
```

This is an example calculation. It holds only when no extra copies, archives, restore copies, or replication jobs extend the chain beyond those assumptions.

Specifications must clarify calculation anchors. “Backups kept 30 days” does not automatically mean deleted data vanishes within 30 days of request receipt.

## 10. Measurable requirement examples and risk links

### 10.1. Context and assumptions

Suppose a multi-tenant document service has a database, cache, search index, versioned object storage, and backups. Application logs must contain no document payloads. An unheld dataset follows this illustrative deletion process:

- `t0` is when an authenticated, eligible request is durably recorded.
- New read requests across system-controlled serving paths are denied from `t0 + 60 seconds`.
- In-scope databases, caches, search indexes, and object versions are processed within at most 24 hours from `t0`.
- Backup chains follow section 9.3's math; copies still holding data resolve within at most 32 days from `t0`.
- Failed or overdue tasks alert within at most 15 minutes of detection or deadline breach.
- Deletion-request audits retain 90 days holding only approved metadata, never deleted content.
- Anti-resurrection ledgers remain long enough to cover all valid restore and replay sources per separate design duration.

**These deadlines are lesson assumptions, not default mandates from NIST or general regulations.** Before committing, projects must confirm storage capabilities, external services, and actual retention policies.

The 60-second limit applies to new requests. If needing to halt active streams or jobs already reading data, add separate requirements for re-check points and limits on already-sent portions.

### 10.2. Requirement and acceptance evidence matrix

| Code | Risk | Specific requirement | Acceptance evidence |
|---|---|---|---|
| SD-01 | R4 | Authenticate requester and check deletion rights on right tenant, object, and data generation | Swapping tenant or ID to out-of-scope object is denied; zero deletion tasks created for that object |
| SD-02 | R4 | Check retention and holds; ineligible parts get separate status and reasons | Held test sets delay only exact held scope; workers never override holds or report full completion |
| SD-03 | R1 | Block new read requests from `t0 + 60 seconds` across all in-contract serving paths | Check APIs, search, caches, and downloads; nodes lacking fresh state cannot serve overdue stale data |
| SD-04 | R1, R5 | Process operational stores within 24h and record per-destination results | Reconcile known records, indexes, caches, and objects; destination timeouts keep request incomplete |
| SD-05 | R2 | Process in-scope object versions, derived copies, and replicas | Multi-version test data and previews unreadable via defined paths; delete markers alone count insufficient |
| SD-06 | R3 | Retries or stale replays never recreate deleted data or delete newer generations | Test duplicate messages, late messages, and new accounts reusing emails; per-generation state stays accurate |
| SD-07 | R2 | Cover backups within assumed 32 days; pending copies prevent full-scope completion claims | Inventories and expiration schedules match; drill restores tracked without extending data lifetimes |
| SD-08 | R2, R3 | Restores reconcile deletion decision source before opening service | Restore pre-`t0` snapshot in test env; target data never reappears after opening service |
| SD-09 | R4, R7 | When choosing cryptographic erase, verify key scope and all related recovery paths | Undecryptable via designed paths; key copies, wrappings, and caches reconciled; out-of-scope data stays usable |
| SD-10 | R5 | Support retries, error states, and alerts within defined 15-minute limit | Simulate failing destinations and overdue tasks; alerts fire with zero false completion claims |
| SD-11 | R8 | Audits omit source content; dedicated retention and read rights enforced | Test success and failure paths with test data; only approved metadata retained for defined window |
| SD-12 | R6 | Before media handoff, obtain sanitization results and appropriate sign-off | Records link exact assets, techniques, outcomes, accountable owners, and handoff state |

Requirements for cryptographic erase or media apply only when inside project design and responsibility. Never treat applying one method as excuse to ignore copies that method does not protect.

### 10.3. Acceptance criteria for recovery

```gherkin
Given snapshot B was created before deletion request D
And D was durably recorded at t0 and remains active
When B is restored inside the isolated zone
Then data belonging to D is processed before opening service
And rebuilt indexes never surface data belonging to D
And if ledger freshness cannot be proven, service remains closed
```

### 10.4. Acceptance criteria for partial failure

```gherkin
Given request D covers database, search, and object storage
When database and search verify completion
And object storage returns a temporary error
Then D does not receive full-scope completed status
And object storage task retries per policy
And D remains blocked from data use per defined timeline
And retries never alter another tenant's data
```

These are criteria for building project tests. They are not declarations that any real system has passed them.

## 11. Verification, evidence, and completion status

### 11.1. Select evidence matching committed assurance

Confirming a record is absent via an API is evidence for that tested path. It does not prove data vanished from storage media or unexamined backups.

A plan can include:

- Recognizable test data across every destination in inventory.
- Pre-execution checks on deletion rights and data scope.
- Reconciliation of target counts and per-step outcomes.
- Observing retries, lagging replicas, offline stores, and replays.
- Restore drills from snapshots predating deletion requests.
- Evaluating key conditions if using cryptographic erase.
- Media records if performing sanitization or hardware handoff.

For media, inspect tool output and check whether the technique fits data, hardware, and assurance level. A tool reporting success is insufficient if scope was wrong. See the distinction between verification and validation in [NIST SP 800-88 Rev. 2, section 4.5](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-88r2.pdf).

### 11.2. Result records must not create more data to delete

Illustrative status report:

```json
{
  "requestId": "deletion-example-17",
  "scopeRef": "scope-example-a",
  "policyVersion": "deletion-policy-example-3",
  "accessSuppressed": true,
  "operationalStores": "VERIFIED",
  "backupScope": "PENDING_EXPIRY",
  "overallStatus": "PENDING",
  "evidenceRef": "evidence-example-83"
}
```

Values are fabricated data. In real systems, references and metadata also need classification, permission restrictions, and retention.

Never write full pre-deletion profiles into audits to prove a job ran. Email hashes also do not become unlinkable data; retain only reconciliation identifiers genuinely needed for approved purposes.

### 11.3. Completion must match committed scope

Distinct statuses may be needed such as access suppressed, operational stores processed, awaiting backup expiration, retained under policy, failed, or full-scope verified.

If valid copies remain under exceptions, reports must state limits and accountable owners. Never turn “request sent to partner” into “partner verified deletion” without contract-compliant evidence.

## 12. Specification phrases needing clarification

| Still-vague statement | What to add |
|---|---|
| “Permanently delete” | Data, copies, capable recovery actors, assurance level, and evidence |
| “Run DELETE and done” | Old versions, recovery logs, replicas, caches, indexes, and backups |
| “Overwrite multiple times” | Media type, storage abstraction layers, and appropriate technique |
| “Delete object” | Versions, derived copies, replication, holds, and incomplete uploads |
| “Destroy key to delete” | Which keys, blast radius, key copies, decryption paths, final state |
| “Backups kept 30 days” | Calculation anchor, last snapshot containing data, secondary copies, expiration time, restore controls |
| “Job succeeded” | Per-destination outcomes, pending destinations, verification evidence, full-scope completion criteria |
| “Store full audit” | Retained metadata, prohibited log fields, access rights, separate retention |

Secure deletion requirements must connect **deletion conditions → data and copy scope → method → deadlines → anti-resurrection → evidence → completion status**. Only when that chain is explicit can engineering verify what the system truly deleted and what obligations remain to track.
