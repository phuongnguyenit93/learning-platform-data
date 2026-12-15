# Deleting inaccurate data: Ensuring accuracy, handling discrepancies, and controlling deletion across the lifecycle

> **Chapter:** Accuracy and quality  
> **Topic:** Deleting inaccurate data  
> **Context:** Data classification and minimization systems must ensure information is used for the right person, right purpose, and right time. When data is wrong, fixing, restricting use, or deleting it must coordinate with sensitivity labels, masking, access control, retention, copies, logs, backups, and test data.

## Learning objectives

After this lesson, learners can:

1. Distinguish **inaccurate data**, **stale data**, **data no longer needed**, **misattributed data**, **duplicate records**, and **disputed data**.
2. Choose appropriately among **rectify**, **supplement**, **flag disputed**, **restrict use**, **remove from active flows**, **physical deletion**, and **controlled separate evidence retention**.
3. Design workflows to detect, verify, approve, execute, notify, and verify handling of inaccurate data without destroying evidence or weakening system security.
4. Identify **source of truth**, error origin, subject–record links, derived assets, and copies needing remediation.
5. Apply **versioning, optimistic locking, outbox/tombstones, idempotency, reconciliation, and preventing resurrection of inaccurate data**.
6. Distinguish **logical deletion**, **physical deletion**, **hiding from results**, **revoking access**, **stopping sharing**, and **retention expiration**, understanding each mechanism's limits.
7. Handle discrepancies across databases, APIs, caches, search indexes, events, warehouses, file exports, logs, backups, test environments, and partners.
8. Write policy-as-code, handling pseudocode, Given–When–Then tests, and metrics proving inaccurate data no longer affects authorized tasks.

## 1. Why care about inaccurate data?

**Inaccurate data** is information that fails to reflect reality, has the wrong source/subject, wrong context, or lacks sufficient reliability for a **defined processing purpose**. Accuracy goes beyond typos: a validly formatted phone number belonging to someone else is still wrong; a formerly right address may now be stale; an OCR extraction reading exact characters yet attached to the wrong profile is a serious discrepancy.

For example, a delivery platform mistakenly saves Person A's phone number on Person B's order. If the system fixes only the screen display without updating exports, events, caches, and partner apps, Person A still gets unwanted calls while Person B misses delivery. If all traces are deleted without reviewing obligations or incident evidence, the system loses its ability to explain what happened.

**Deleting inaccurate data** is an important option to stop bad info from continuing to be used. However, **not all inaccurate data should be deleted immediately or completely**. Sometimes you must fix the source, retain originals as restricted-access evidence, or flag as unverified before deciding.

### 1.1. Three guiding principles

- **Fit for purpose:** assess data against reality and active tasks; a historical record showing "value declared at the time" differs from current data.
- **Contain harm first:** bad data causes bad decisions, exposure, or safety risks. Restrict use/sharing when needed during investigation.
- **Verifiable handling:** know which copies were fixed/deleted, which remain in backups/partners, and whether wrong values can resurface.

## 2. Distinguishing accuracy, completeness, consistency, and timeliness

High-quality data systems require multiple dimensions:

| Quality dimension | Question | Discrepancy example |
| --- | --- | --- |
| **Accuracy** | Does the value reflect the true event/subject per purpose? | Phone number assigned to wrong person |
| **Completeness** | Is essential data present for the task? | Drop location missing on home-delivery order |
| **Consistency** | Do systems represent one fact uniformly? | Profile updated yet stale events revert it |
| **Timeliness/Freshness** | Is info fresh enough for the decision? | Delivery address changed before dispatch |
| **Validity** | Valid type, domain, format, constraints? | Invalid date or non-existent area code |
| **Uniqueness** | Duplicate objects/records? | Two profiles for one account |
| **Integrity/Lineage** | Are links and sources right? | Person A's profile linked to Person B's documents |
| **Fitness for purpose** | Is accuracy/precision suitable for the task? | Report needs only area code yet keeps exact GPS coordinates |

**Validly formatted data is not automatically accurate.** Enough digits do not prove right ownership. **Incomplete data does not always require collecting more**: if a field is unneeded for the task, leaving it blank aligns cleanly with minimization.

### 2.1. Deleting wrong data differs from simple typo fixes

An inaccurate value may already have fed **access decisions, risk scoring, automated decisions, reports, downloads, and partners**. Fixing or deleting at the source column is the **starting point**, rarely the finish line.

## 3. Classifying inaccurate-data scenarios

Common cases:

| Type | Example | Initial evaluation direction |
| --- | --- | --- |
| **Wrong value** | Delivery date mistyped | Correct properly, reconcile copies |
| **Wrong subject/link** | A's document attached to B's profile | Isolate read paths immediately, verify link, fix/remove link |
| **Untrusted source** | Update from unauthenticated webhook | Assess source and permissions; reject update |
| **Outdated** | Old contact address | Stop active use; retain history only if needed |
| **Duplicate** | Two records for one person with differing details | Resolve identity and merge carefully |
| **Wrong derived output** | OCR misreads character or model mispredicts | Fix/retract derived result; assess keeping source |
| **Wrong by context** | Valid billing address used as delivery address | Fix purpose/link; do not delete address blindly |
| **Out-of-purpose collection** | Storing birth date just "for later" | Review necessity; stop processing and delete per policy |
| **Disputed** | Contradictory claims not yet verified | Flag, restrict usage, route to review |
| **Tampered data** | Attacker alters payout account | Investigate integrity, preserve evidence, lock usage paths |

### 3.1. Do not infer "wrong" from simple disagreement

Two sources can give differing values because they recorded at **different times or for different purposes**. Residential and delivery addresses differing is not automatically a bug. Check **field semantics, effective times, and authoritative sources** before deleting either.

### 3.2. Critical case: misattribution to the wrong person

Attaching Person A's data to Person B is both a **quality bug** and a potential **disclosure of A's info to viewers of B's profile**. Prioritize blocking wrongful viewing/sharing, assess impact, then fix mappings and copies. Never just swap display names while leaving A's attachments inside B's profile.

## 4. Delete, fix, supplement, restrict, and preserve history: non-interchangeable actions

| Action | Goal | What remains unresolved |
| --- | --- | --- |
| **Rectification / edit** | Replace wrong value with verified value | Stale copies may persist |
| **Supplement** | Add missing context to avoid misreading | Old data may still be misused out of context |
| **Mark disputed** | Flag for review when evidence lacks | Does not determine which value is right |
| **Restrict / quarantine** | Pause usage, release, or decisions | Not synonymous with deleting content |
| **Unlink** | Remove wrong link between subject and asset | Source asset may still belong to the right subject |
| **Logical delete / tombstone** | Prevent record from serving as active data | Values may persist in storage |
| **Physical delete** | Remove data from specific storage | Backups, caches, files, logs, recipients may stay untouched |
| **Revoke access** | Block new access via a channel | Does not recall already downloaded files |
| **Expire/retire** | End lifecycle per policy | Must check which copies hold retention exceptions |
| **Retain restricted evidence** | Preserve controlled minimal proof | Requires separate permissions, purpose, and expiry |

A request to "delete inaccurate data" must become a **scoped decision**: delete **values**, **links**, **copies**, stop **task usage**, or fix **source fields**.

### 4.1. Distinguish hiding in UI from true deletion

Setting `hidden=true` or skipping UI rendering blocks only certain display paths. Databases, search indexes, other APIs, exports, logs, providers, or backups may still hold and serve the data. **Never claim complete deletion just because a screen no longer displays a value.**

## 5. Security and safety impacts of inaccurate data

Inaccurate data affects all three security properties simultaneously:

- **Confidentiality:** A's data mislinked to B leaks info when B accesses it.
- **Integrity:** wrong data causes bad payments, wrong identities, or flawed decisions.
- **Availability:** mistakenly deleting data needed for care, safety, or recovery blocks operations.

Some errors directly endanger **human safety**: wrong allergy records, misassigned emergency contacts, leaking protected locations, wrong school pickup schedules, or bad verification records blocking essential services.

| Illustrative impact tier | Example | Reference response |
| --- | --- | --- |
| Low | Wrong display description affecting no decisions | Fix with source logging |
| Medium | Stale contact address fails transaction | Block stale use, fix and sync downstream |
| High | Person A's document appears in B's profile | Restrict access, urgent handling, audit sharing paths |
| Very high | Wrong data affects safety workflows or vital rights | Trigger authorized incident track, protect individuals, preserve evidence |

These tiers are a **reference model**, not a mandatory standard. Consider **likelihood, blast radius, vulnerable individuals, reversibility, and time-to-harm**.

## 6. Sources of truth and evidence: who decides right from wrong?

A **System of record / source of truth** is designated accountable for valid state of an attribute in a given context. Not all info about a person shares one single source.

Examples:

| Attribute | Possible reference source | Notes |
| --- | --- | --- |
| Delivery status | Delivery execution system | May differ from customer-facing status due to lag |
| Contact email | Current subject-verified value | Do not infer from emails in old exports |
| Delivery address for Order X | Checkout or valid update for Order X | Do not automatically pull general profile address |
| Document verification status | Authorized verification workflow | Raw OCR output is not automatic truth |
| Classification label | Catalog/owner approved | Scanner proposals do not replace final decisions |
| Document issuance timestamp | Event/document recording system | Historical records may need preservation |

### 6.1. Provenance must answer

- Which actor/source supplied the value?
- When was it recorded, and from when is it effective?
- Which workflow verified it?
- Are there versions or superseding records?
- Which transforms ran: normalization, OCR, merge, inference?
- Which decisions and transfers used it?
- Which owner approves edits/deletions?

**Never copy sensitive documents into broad-access tickets or audits just as proof.** Use role-restricted references, verification statuses, and review records.

## 7. Signals detecting inaccurate data

Detection origins include:

1. Subject requests editing/deleting wrong info.
2. Staff spot contradictions during tasks.
3. Validation, uniqueness, or referential integrity fails.
4. Source–consumer cross-checks diverge.
5. Low OCR confidence or mismatched extractions.
6. Out-of-order events or overly stale snapshot updates.
7. Audits detect actors/services editing fields out of bounds.
8. Complaints that someone else received wrong alerts, docs, or access.
9. Incident response discovers data tampering.
10. Data quality monitors detect spikes in missing/mismatched records.

### 7.1. Mismatch alone does not confirm error

A consumer holding `PENDING` while source says `DELIVERED` may reflect **sync lag**, not forged records. Inspect timestamps, versions, event ordering, TTLs, and consistency before ordering deletion.

### 7.2. Never run high-risk auto-deletion heuristics

Finding two people sharing a name or address **does not justify merging/deleting a person**. Matching rules have false positives and false negatives; irreversible actions need proportionate evidence.

## 8. Standard remediation workflow

Lifecycle from detection to verification:

~~~mermaid
flowchart TD
    A[Detect or receive inaccurate-data report] --> B[Identify asset, person, purpose, usage locations]
    B --> C{Immediate harm risk?}
    C -->|Yes| D[Restrict access/use/sharing appropriately]
    C -->|No| E[Gather minimal evidence]
    D --> E
    E --> F[Verify source, version, authority, disputes]
    F --> G{Permitted decision}
    G -->|Rectify| H[Fix value/link at source]
    G -->|Delete| I[Delete data or defined scope]
    G -->|Retain restricted| J[Keep minimal evidence for separate purpose]
    G -->|Disputed| K[Pending review, bar from risky decisions]
    H --> L[Notify downstream and update copies]
    I --> L
    J --> L
    K --> M[Recheck and close/reopen on new evidence]
    L --> N[Verify API, DB, events, cache, files, providers]
    N --> O[Reconcile backup/restore and audit state]
    O --> P[Close case with evidence and explicit boundaries]
~~~

### 8.1. Questions before acting

- Is this the **right record and right subject**?
- Is the bug proven, or is the data disputed?
- Which purposes rely on the wrong value?
- Do automated decisions/access rights depend on it?
- Where did the data spread?
- Must documents/records remain intact for integrity or independent duties?
- Will removing wrong links affect someone else's profile?
- Post-edit/delete, could old values return from events, imports, or backups?
- Who holds approval authority and when is verification complete?

## 9. Authenticating correction or deletion requests

User requests can be genuine or forged. Never let an unauthenticated caller delete documents on someone else's profile merely by knowing a phone number or order code.

Steps:

1. Verify actor and session from trusted sources.
2. Check permissions/links across record, tenant, asset, and field.
3. Determine whether the request updates current info, fixes historical errors, or deletes part of a record.
4. Collect the **least-data evidence sufficient to verify**; avoid requiring ID photos for minor errors by default.
5. Separate subjects editing their own info from authorized representatives acting on someone's behalf.
6. For requests impacting others, verify scope and avoid leaking record existence via error responses.
7. Notify status via safe channels without echoing sensitive values.
8. Route specialist/exception cases to controlled review.

### 9.1. Requester interface

Forms may ask for **`fieldRef`, discrepancy type, replacement value if truly needed, and minimal description**. Never force users to upload unneeded full packets; never log dispute text into analytics or crash logs.

### 9.2. Deletion requests and privacy

Rights and duties around editing, restricting, or deleting data **depend on applicable frameworks, party roles, record types, and concrete conditions**. Never assume every deletion request must be granted completely, nor refuse all requests merely because backups exist. Assess against policies and verified obligations.

## 10. Decision matrix: when to delete vs. fix?

| Scenario | Action at active source | Retained copies/conditions |
| --- | --- | --- |
| Current contact address wrong, new address verified | Replace active value, stop using old | History only if separate need/obligation exists |
| Person A's doc attached to B's profile | Block access, unlink from B; re-link rightly if authorized | Minimal controlled investigation evidence |
| OCR output wrong, source photo right | Fix derived output, invalidate old version | Source photo follows independent lifecycle |
| Two records are true duplicates | Merge per checked rules, retire one record | Keep minimal mapping to prevent duplicates and explain |
| Two records look duplicate yet uncertain | Mark disputed, do not auto-delete | Review via trusted sources |
| Stale event overwrote newer value | Restore newer version, block stale replay | Historical events per retention/event policy |
| Notes lack remaining purpose | Stop collecting, remove/delete from active stores | Check retention/exceptions per copy |
| Immutable document holds historically entered error | Do not silently edit original content | Add erratum/revision and restrict access |
| Logs hold raw inaccurate data | Stop logging, evaluate handling existing logs | Security/investigation audits may carry separate duties |
| Backups hold old record | Do not serve old values post-restore | Backup lifecycles and deletion manifests/reconciliation |

**Never choose physical deletion solely because a field is flagged "invalid."** First verify purpose, record, evidence sources, and action impact.

## 11. Protecting integrity of history and records

Systems sometimes must record **what happened**, even when data was once wrong:

- Issued transaction receipts may need historical content preserved alongside amended versions.
- Security events need evidence to trace tampering.
- Decision histories may require knowing which policy version or data was used.
- Append-only mechanisms may disallow mutating originals, requiring correction events instead.

### 11.1. "Stop using wrong data as current" differs from "erase all evidence"

You can retain **historical/voided/replaced** records in restricted-access vaults with clear purpose and retention while removing those values from active APIs, notifications, reports, and decision models. This avoids two extremes:

- Keeping inaccurate data forever and acting on it as truth.
- Blindly deleting records needed for integrity, investigations, or approved obligations.

### 11.2. Point-in-time accuracy

Suppose current phone is B while yesterday's was A. A historical receipt recording A when issued **can be historically accurate** even though A is no longer active contact. Data models should separate `valid_at`, `recorded_at`, `effective_from/to`, and current status where appropriate.

Never rewrite all history to B just so everything looks uniform.

## 12. Defining deletion scope: more than one DB column

A field can traverse a chain:

~~~mermaid
flowchart LR
    A[User / input source] --> B[(Primary DB)]
    B --> C[Cache / search index]
    B --> D[Event broker / DLQ]
    B --> E[Data warehouse]
    B --> F[File export / PDF]
    D --> G[Consumers / partners]
    F --> H[Email / devices]
    B --> I[Backup / restore]
    C --> J[API / UI]
    E --> K[Analytics / AI]
~~~

A **deletion scope** should describe:

| Dimension | Question |
| --- | --- |
| Subject | Who owns the record; was it attached to the wrong person? |
| Asset/field | Deleting a field, record, link, or whole asset? |
| Purpose | Which activities must stop using it? |
| Version | Which wrong version, and which new version supersedes? |
| Data category/classification | Sensitive data, attachments, or derived assets involved? |
| Lineage | Which systems, caches, events, files, or model features received it? |
| Recipients | Which parties received it and need notification? |
| Retention | Which copies must delete vs. stay under controlled obligations? |
| Operational state | Could jobs/queues/imports/replays recreate the value? |
| Verification | What evidence proves remediation/deletion within each scope? |

**Never delete Person A's record merely because it was misattached to Person B.** In that case, the primary goal may be **unlinking from B** and restoring proper ownership rather than deleting A's valid asset.

## 13. Preventing identity and tenant misattribution

Some bugs evade key and format checks:

- API lets clients supply `tenantId` unchecked for queries.
- Import job joins on email instead of stable IDs.
- Two people with identical names get merged.
- OCR binds documents by file order instead of `documentRef`.
- Event consumer uses `orderRef` without tenant namespace.
- CRM-to-warehouse mapping shifts keys during schema migration.

### 13.1. Technical controls

- Verify identities/tenants from trusted server-side sources.
- Use stable keys and composite constraints where fitting.
- Check **actor–record–tenant** links on every read and edit path.
- Review entity-resolution algorithms; never auto-merge on a weak field.
- Track link provenance and version every mapping.
- Test cross-tenant, identical names, stale mappings, and duplicate external IDs.
- On detecting misattribution, prioritize blocking disclosure and fixing the link graph.

### 13.2. Referential integrity helps yet is insufficient

Foreign keys verify referenced keys exist; they **do not guarantee Person A truly owns Document X**. Business validation, link evidence, and audits are required.

## 14. Database: consistent edits and deletions in one transaction

A pattern marks the case, updates the active record, and writes an outbox event in the **same transaction** so consumers later receive invalidation/correction commands. Still, distributed deletion requires steps beyond the source DB transaction.

### 14.1. Optimistic locking example

~~~sql
-- Illustrative SQL showing concept, not a production migration.
-- Record, tenant, and field permissions verified beforehand.

UPDATE customer_contacts
SET contact_value = :verified_new_value,
    version = version + 1,
    verified_at = CURRENT_TIMESTAMP
WHERE contact_ref = :approved_contact_ref
  AND tenant_id = :trusted_tenant_id
  AND version = :expected_version
  AND review_state = 'CORRECTION_APPROVED';

-- 0 rows updated: version changed, record out of scope,
-- or review conditions failed; re-read and handle conflict.
~~~

**Optimistic locking** stops handlers using stale data from overwriting fresh fixes. Never treat **0 rows updated** as success and emit deletion events; inspect the cause first.

### 14.2. Transactional outbox

One transaction can:

1. Verify record state and permissions.
2. Update or mark active values invalidated.
3. Update related tables within transaction constraints.
4. Insert an **outbox record** carrying only `assetRef`, version, action, and needed scope.
5. Commit; a separate worker emits events from outbox with retries and audits.

Updating the DB then publishing events outside the transaction risks mid-crash divergence where consumers keep serving stale data. Outbox closes that gap yet **never guarantees all consumers applied it**; idempotency and reconciliation remain required.

## 15. Logical delete, hard delete, tombstones, and unlinking

### 15.1. Logical delete

A record can be flagged:

~~~text
record_id = C-DEMO-001
lifecycle_state = INVALIDATED
invalidated_at = timestamp
replacement_ref = C-DEMO-002
~~~

Illustrative data. **Logical delete** leaves values on disk; direct table reads or exports may still see them. Every query path and eventual lifecycle disposal must enforce checks.

### 15.2. Hard delete

**Physical/hard delete** removes records or fields from specific storage. Account for:

- Foreign keys and dependent data;
- Indexes, materialized views, search snapshots;
- Proper transactions and rollbacks;
- Replication, transaction logs, and backups;
- Obligations to keep evidential records;
- Consumer behavior referencing old IDs.

**Hard deleting from primary DB does not remove all copies.**

### 15.3. Tombstone

A **tombstone** signals "this value/object was removed or invalidated", used in distributed systems to stop consumers from serving or resurrecting stale data.

Example event:

~~~json
{
  "eventType": "ContactInvalidated",
  "assetRef": "CONTACT-DEMO-042",
  "subjectRef": "SUBJECT-DEMO-007",
  "recordVersion": 12,
  "reasonCode": "WRONG_SUBJECT_ASSOCIATION",
  "eventRef": "EVENT-DEMO-301"
}
~~~

The example event uses reference codes, **omitting original contact values**. Tombstones can still link to individuals and require proper permissions and retention.

### 15.4. Unlinking is a distinct operation

If A's attachment was mislinked to B, **delete the B–attachment link** rather than blindly deleting the attachment itself (which may validly belong to A). Removing the link must cut wrongful display paths and update search indexes, permission caches, exports, and related consumers.

## 16. Event ordering and preventing resurrection of wrong data

In asynchronous systems, an old event can arrive **after** a correction/deletion event. Applying by arrival order resurrects bad data.

~~~text
T1: ContactUpdated(version=5, value=wrong)
T2: ContactCorrected(version=6, value=right)
T3: ContactInvalidated(version=7)

Consumer delivery order may be:
  version=6 -> version=7 -> version=5

Consumer must not apply version=5 after seeing version=7.
~~~

### 16.1. Basic consumer rule

~~~text
function applyContactEvent(event):
    currentVersion = lookupCurrentVersion(event.assetRef)

    if event.version <= currentVersion:
        acknowledgeDuplicateOrStale(event)
        return

    if event.action == INVALIDATE:
        removeFromActiveReadModel(event.assetRef)
        recordMinimalTombstone(event.assetRef, event.version)
        return

    if event.action == CORRECT:
        applyApprovedProjection(event)
        storeVersion(event.version)
        return

    markNeedsReview(event)

# Must handle gaps, dropped events, out-of-order, partition keys,
# source-of-truth, and policies of each read model type.
~~~

Never treat a **higher version** as valid if the emitting actor or source lacks authority. Versions only order events after authenticating the source.

### 16.2. Replay/backfill

When rebuilding read models from historical events, **filter or apply corrections/tombstones in logical version order**, preventing resurrection of deleted records. If stream retention purges tombstones before old snapshots expire, rebuilds must consult a current-state registry or equivalent reconciler.

## 17. Multi-service deletion sagas

A deletion/correction request spans source DBs, caches, search, reporting, exports, partners, and backups. One global ACID transaction cannot span them all.

### 17.1. Illustrative states

~~~text
RECEIVED
 -> IDENTIFIED
 -> EVIDENCE_REVIEWED
 -> APPROVED_FOR_ACTION
 -> SOURCE_UPDATED
 -> DOWNSTREAM_PENDING
 -> RECONCILING
 -> VERIFIED_COMPLETE

Alternate branches:
RECEIVED -> DISPUTED -> PENDING_REVIEW
RECEIVED -> DENIED_WITH_REASON
DOWNSTREAM_PENDING -> PARTIAL_FAILURE -> RETRY_OR_ESCALATE
~~~

**VERIFIED_COMPLETE** must reflect **verified scope**. If partners have not replied or backups await lifecycle expiry, reports must show open states rather than claiming all data vanished.

### 17.2. Idempotency

Retries of the same request must not create error duplicates or wrongly delete new assets:

- Use verified **`caseRef`/`requestRef`** and asset/version.
- Distinguish retries of one command from fresh requests.
- Update state via preconditions rather than blind "delete if exists."
- Deduplicate events at consumers by `eventRef`/version.
- Store outcomes with sufficient metadata without keeping wrong raw values.
- Recheck before deleting so old commands do not delete freshly re-linked valid records.

### 17.3. Compensation is not always possible

You can roll back a DB write, yet **cannot fully recall** an email/file downloaded by recipients. Thus **impact reduction, limiting early sharing, and pre-release safety checks** are essential design elements.

## 18. Isolating inaccurate data during investigation

When right values are unknown yet continued use causes harm, apply **quarantine or restriction**.

Example:

~~~json
{
  "assetRef": "PROFILE-DEMO-040",
  "fieldRef": "emergencyContact",
  "qualityState": "DISPUTED",
  "effectiveUse": "RESTRICTED_UNTIL_REVIEW",
  "reviewCaseRef": "REVIEW-DEMO-018"
}
~~~

Do not include original contact info in audit events/statuses. Consumers often only need to know **do not use this info for current decisions**.

### 18.1. Restrictions require consumer obligations

- APIs return fitting errors or "verifying" statuses without emitting raw values.
- Notifications stop sending to contacts suspected of misattribution.
- Data warehouses attach quality flags or exclude from decision metrics as needed.
- Search indexes and caches stop serving active copies.
- Safe workflows provide approved fallback paths when values are unavailable.

**Never turn quarantine into indefinite data storage.** Assign owners, review milestones, closure rules, and retention.

## 19. Correction/deletion APIs: clear and safe contracts

APIs should not accept vague **`DELETE /users/{id}`** calls deleting whole profiles when a user merely reports a misattached email.

Illustrative request:

~~~json
{
  "requestType": "CORRECT_OR_REMOVE_INACCURATE_DATA",
  "assetRef": "CONTACT-DEMO-042",
  "fieldRef": "recipientPhone",
  "issueType": "WRONG_SUBJECT_ASSOCIATION",
  "requestedAction": "UNLINK_AND_REVIEW",
  "evidenceRef": "EVIDENCE-DEMO-003"
}
~~~

Case-creation response:

~~~json
{
  "caseRef": "QUALITY-DEMO-019",
  "status": "RECEIVED",
  "scopeReview": "PENDING"
}
~~~

No need to echo the **raw wrong phone number** in the response. Assets, permissions, actors, and evidence are verified server-side; never trust client-supplied `approved=true` or `tenantId`.

### 19.1. Defending against IDOR and existence disclosure

Requesters must not swap `assetRef` to delete someone else's data. APIs must verify actor–tenant–record–field links and return safe statuses avoiding error messages that reveal sensitive records exist.

### 19.2. Never use 200/204 responses as proof of downstream completion

An HTTP response may mean only that the command was **accepted or deleted at source**. Handling caches, warehouses, providers, exports, and backups are **separate steps** that may remain unfinished. Contracts should reflect explicit statuses.

## 20. Caches, search indexes, and materialized views

Fixing the primary DB without refreshing caches lets users keep seeing inaccurate info.

| Component | Risk | Mitigation |
| --- | --- | --- |
| Redis/application cache | Wrong value persists until TTL | Invalidate by asset/version, tune TTL |
| CDN/page cache | Rendered responses keep serving | Purge by exact scope/URL without leaking via cache keys |
| Search index | Derived entries un-reindexed | Delete/update documents and verify queries |
| Materialized views | Unrefreshed snapshots | Refresh or apply corrective updates per policy |
| Client local/offline cache | Devices use stale offline data | TTL, versioning, sync/invalidation upon reconnect |
| Browser cache | Users view old values | Data-appropriate caching headers |
| Feature store | Models consume defective fields | Correction/rebuild per lineage and purpose |

### 20.1. Do not rely on TTL alone when harm is immediate

For misattributed emails or wrong safety info, waiting out cache TTLs is unsuitable. Evaluate **proactive invalidation**, fallbacks, and enforcement capability at each consumer.

### 20.2. Verify on actual read paths

Checking the database updated is not enough. Query APIs, search, UI, and approved read models using synthetic/fixture data to confirm **wrong values no longer serve as current data**.

## 21. Data warehouses, analytics, and derived data

A bad value can flow into reports, summary tables, analytical models, or multi-source profiles.

For example, misattributing A's address to B causes:

- Regional order counts to miscalculate;
- Reconciliation reports to credit wrong tenants;
- Risk scores built from mislinked history;
- Dashboards holding unfixed snapshots;
- CSV files already exported externally.

### 21.1. More than deleting one warehouse row

Trace **data lineage**:

~~~text
Source field -> ETL mapping -> Warehouse column
             -> Derived metric -> Dashboard
             -> Export snapshot -> Recipient
~~~

Post-correction, you may need to **recompute aggregates, invalidate features, fix mappings, and issue notices on flawed reports**. Never assume all historical metrics must change: reports capturing "data as known at that time" may need versioning/annotations rather than silently rewriting history.

### 21.2. Do not create superfluous data during reconciliation

Reconciliation can use **`assetRef`, row counts, versions, fitting checksums, and metadata**. If raw values are needed to arbitrate, use restricted viewers—never dump full raw tables into tickets, logs, or broad-access reconciliation tables.

### 21.3. Derived data can remain sensitive

Hashes, tokens, embeddings, feature vectors, or aggregates can link back to individuals. Deleting/fixing sources does not automatically eliminate derived risks. Check whether derivatives still **carry/imply wrong values** and apply proper updates.

## 22. Events, exports, PDFs, images, and released files

Files or images may persist in:

- Object storage, file servers;
- Email attachments, helpdesk tickets;
- Signed URLs or download caches;
- Laptops, partner devices;
- PDFs with text layers, annotations;
- Source images, thumbnails, crops, and OCR text;
- Message brokers, DLQs, replay topics.

### 22.1. Exported files do not auto-update when sources change

Editing a phone number in the DB does not update downloaded CSV/XLSX files. If an old export remains under an active purpose, **assess correction notices or replacement files** for appropriate recipients. Never promise recalling every downloaded file when technical/workflow controls cannot enforce it.

### 22.2. PDFs and formal documents

When bugs appear in issued documents, workflows may require **errata, version revocation, reissuance, and marking old copies superseded** depending on document nature. Never use simple redaction to alter historical records without proper trails. When stripping sensitive content from released PDFs, verify **text layers, embedded files, annotations, and metadata**.

### 22.3. Signed URLs and download rights

Revoking download grants or expiring links prevents new fetches, yet does not delete files already saved by recipients. Treat **lifecycles of originals and released copies** as distinct concerns.

## 23. Logs, audits, and evidence: avoid retaining inaccurate values

A common pitfall is deleting a wrong field from the DB while **loggers captured full request/response bodies**, leaving bad values inside APM, search logs, or support tickets.

### 23.1. Audit metadata sample

~~~json
{
  "event": "data_quality.correction.applied",
  "caseRef": "QUALITY-DEMO-019",
  "assetRef": "CONTACT-DEMO-042",
  "fieldRef": "recipientPhone",
  "action": "UNLINK",
  "reasonCode": "WRONG_SUBJECT_ASSOCIATION",
  "sourceVersion": 11,
  "resultVersion": 12,
  "policyRef": "accuracy-remediation-v2",
  "downstreamState": "RECONCILIATION_PENDING"
}
~~~

Never copy wrong phone numbers into audits—especially when belonging to someone else. **`assetRef` and `caseRef` remain linkable to personal data**, requiring their own permissions, retention, and purpose.

### 23.2. What if logs already hold inaccurate data?

- Stop logging raw payloads at loggers/gateways/APM.
- Identify storage locations and systems that indexed/replicated them.
- Evaluate handling per retention policies, investigation needs, and deletion/minimization feasibility.
- Separate needed evidential records from routine operational logs where required.
- Ensure tickets, alerts, dashboards, and log exports stop expanding exposure.
- Document **handled scope and parts unable to be purged immediately**.

Never blindly destroy evidence needed for active investigations; equally, never cite "audit needs" to retain all raw values forever.

## 24. Backups, restores, and deleted data

Backups exist for system recovery. Old snapshots can preserve bad values even after primary DBs were corrected/deleted.

### 24.1. Do not equate "deleted in active" with "deleted in backups"

- **Active source:** serves no discrepancies, carries current fixes.
- **Backups:** may be immutable archives protected until lifecycle expiry.
- **Restore:** can resurrect wrong values into active systems unless reconciled.
- **Deletion registry/manifest:** supplies references/versions and post-recovery actions if architecture needs them.
- **Operational evidence:** records which copies were handled, which keep separate schedules, and interim safeguards.

### 24.2. Safe restore process

~~~text
restore backup -> place in controlled zone
               -> apply active corrections/deletions/tombstones
               -> update labels and newer policy versions
               -> rebuild indexes/caches/read models
               -> verify defective records are no longer served
               -> only then open traffic per plan
~~~

Never use backups as a loophole to recover records past processing authority. Equally, never destroy backups needed for resilience without reviewing obligations and operational safety.

## 25. Test data and non-production environments

A data bug can spread to staging or CI if QA copies production to reproduce it. This duplicates wrong info and can expose personal data in weaker environments.

Practices:

1. Generate **synthetic fixtures** simulating defects by default.
2. Use reference codes and dummy values with clear recognizable patterns.
3. If exceptional cases require real data, review purpose, scope, masking, permissions, expiry, and cleanup.
4. Never attach production database dumps to broad-access bug reports.
5. Ensure test data never flows into analytics providers, APM, or long-term snapshots.
6. When fixing bugs, verify ETL/export jobs never reuse defective samples as production data.
7. Test deletion/correction correctness across APIs, events, caches, reports, and restores.

**A `test_only` label never turns real data into fake data.** Judge by origin, content, and linkability.

## 26. AI/OCR and inaccurate data from extraction/inference

AI or OCR can produce wrong information in completely valid formats:

- OCR misreads one character in an ID number.
- Model attributes Person A's details to Person B.
- Wrong field extracted across two document pages.
- Summary drops context, turning unverified opinion into fact.
- Embeddings/feature stores retain old representations post-correction.

### 26.1. Separate source from derived output

When OCR errs while the source image is right, typically **fix/invalidate the OCR copy** rather than deleting the source image just because text failed. Still, if the image was over-collected beyond need, review its separate retention and permissions.

### 26.2. Never let unverified values become the source of truth

Model outputs need provenance, confidence where fitting, versions, and review states. High-impact decisions need controls preventing **autonomous action on unverified data**. High confidence never proves absolute accuracy.

### 26.3. Updating derivatives and machine learning limits

If bad data fed features, embeddings, or model training, deleting one source row **does not automatically purge its influence from every artifact**. Assess lineage, rebuild/retrain feasibility, or measures matching model type, permissions, impact, and obligations; **never promise "complete unlearning" without technical proof**.

## 27. Inaccurate data already shared with partners

Once data leaves the organization, fixing/deleting depends on **recipient lists, permissions, contracts/sharing terms, technical channels, and real responses**.

### 27.1. Minimal notification

A correction/deletion notice can carry:

~~~json
{
  "eventType": "SharedDataCorrectionNotice",
  "shareRef": "SHARE-DEMO-021",
  "assetRef": "CONTACT-DEMO-042",
  "action": "INVALIDATE_PREVIOUS_VALUE",
  "effectiveVersion": 12,
  "scopeRef": "ACTIVE_DELIVERY_ONLY",
  "reasonCode": "ACCURACY_REMEDIATION"
}
~~~

No need to include the bad value in the notice. If recipients need the accurate value, they can query it **through an authorized, purpose-scoped path**, avoiding broadcasting raw contacts to all recipients.

### 27.2. Tracking acknowledgments

| Recipient state | Meaning |
| --- | --- |
| NOTIFIED | Remediation request sent |
| ACKNOWLEDGED | Partner logged receipt of request |
| APPLIED | Partner reports remediation applied |
| VERIFIED | Evidence exists within fitting scope |
| REJECTED_WITH_REASON | Partner cites conditions/exceptions blocking immediate processing |
| UNREACHABLE/PENDING | Unverified, must keep tracking |

**ACKNOWLEDGED differs from VERIFIED.** A webhook HTTP 200 proves only the endpoint answered, not that every downstream copy updated or deleted.

### 27.3. Avoid sending fixes to recipients no longer authorized

Never automatically send verbatim corrected data to every recipient who saw bad data. A partner may have finished its task or lost permission for that field. An invalidation notice may suffice; sending new data requires separate permission checks.

## 28. Policy-as-code for handling inaccurate data

The pseudo-YAML below illustrates principles, **not a runnable policy engine**:

~~~yaml
policy_id: inaccurate_data_remediation
version: 2
taxonomy_ref: company-classification-v2

defaults:
  unknown_owner_or_subject: review_required
  uncertain_accuracy: restrict_high_impact_use
  unapproved_destructive_action: deny
  reuse_invalidated_value: forbidden
  raw_personal_data_in_operational_log: forbidden

cases:
  - issue_type: WRONG_VALUE
    permitted_actions:
      - verify_source
      - rectify
      - invalidate_old_read_models
    require:
      - trusted_actor_and_record_relationship
      - evidence_review
      - version_precondition

  - issue_type: WRONG_SUBJECT_ASSOCIATION
    permitted_actions:
      - temporarily_restrict_access
      - unlink_wrong_relationship
      - correct_lineage
      - notify_approved_recipients
    require:
      - subject_mapping_review
      - tenant_scope_verification
      - downstream_reconciliation

  - issue_type: UNNECESSARY_STALE_VALUE
    permitted_actions:
      - stop_new_collection
      - retire_active_value
      - delete_eligible_copies
    require:
      - purpose_and_retention_review
      - copy_inventory

  - issue_type: HISTORICAL_IMMUTABLE_RECORD
    permitted_actions:
      - add_correction_annotation
      - restrict_active_use
      - create_superseding_record
    require:
      - evidence_and_integrity_review

execution:
  use_idempotency_key: true
  use_versioned_correction_events: true
  never_publish_unverified_raw_values: true
  track_copy_level_status: true
  reconcile_after_restore: true
  avoid_unapproved_delete_of_other_subjects: true

audit:
  capture_case_and_policy_refs: true
  capture_action_scope_and_result: true
  do_not_duplicate_inaccurate_raw_values: true
~~~

Referenced policies must link to **owners, sources of truth, data classifications, recipients, retention, and evidence**. Never let clients self-assert `verified=true` to bypass review.

### 28.1. Do not apply a single DELETE decision to all error types

`WRONG_VALUE` and `WRONG_SUBJECT_ASSOCIATION` require distinct actions. Policies must reflect action impact on **the true data owner** and on recoverability/evidence.

## 29. Safe orchestration pseudocode

~~~text
function processInaccurateDataCase(actorToken, request):
    actor = verifyIdentityAndAuthorization(actorToken)
    asset = resolveTrustedAssetRef(request.assetRef)
    scope = verifyTenantSubjectAndFieldScope(actor, asset, request)

    if actor invalid or scope invalid:
        return SAFE_REJECTION

    case = createOrLoadIdempotentCase(
        request.caseRef, asset.ref, request.issueType
    )

    evidence = collectMinimalAuthorizedEvidence(case)
    decision = reviewAccuracyAndApplicableRetention(
        case, asset, evidence, sourceOfTruth(asset)
    )

    if decision == DISPUTED or decision == INSUFFICIENT:
        restrictHighRiskUseWhenAppropriate(asset, case)
        return REVIEW_PENDING

    plan = buildScopedRemediationPlan(
        decision.action,
        currentAssetVersion(asset),
        affectedRelationships(asset),
        approvedRecipients(asset),
        eligibleCopiesAndExceptions(asset)
    )

    authorizeDestructiveOrCorrectiveAction(actor, plan)

    transaction:
        verifyExpectedVersionAndState(plan)
        applyCorrectionUnlinkOrEligibleDeletion(plan.sourceChanges)
        persistMinimalDecisionMetadata(case, plan)
        appendVersionedOutboxEvents(plan)
    commit

    for target in plan.downstreamTargets:
        dispatchIdempotentRemediation(target, plan)
        trackAppliedAndVerifiedStatus(target)

    reconcileCachesIndexesExportsAndReadModels(plan)
    scheduleBackupRestoreReconciliation(plan)

    if allRequiredControlsVerified(plan):
        markCaseCompleteWithExplicitScope(plan)
    else:
        markCasePartiallyCompleteWithOutstandingTargets(plan)

    return caseStatusWithoutRawSensitiveValues(case)

# Illustrative design. Must standardize transactions,
# concurrency, evidence sources, retries, timeouts,
# safe operations, error handling, and per-target permissions.
~~~

### 29.1. Separate request, plan, and execution

- **Request:** user reports bug; never an unrestricted DELETE command.
- **Decision:** trusted owner/workflow selects action post-verification.
- **Plan:** specifies asset/field/version, source, copies, exceptions, recipients.
- **Execution:** workers execute with idempotency and state tracking.
- **Verification:** test real runtime behavior, not merely job `SUCCESS`.

### 29.2. Failure modes to anticipate

- Worker crashes after updating source yet before notifying downstream.
- Duplicate or out-of-order events.
- Concurrent edits shift source version.
- Cache invalidation succeeds yet search indexing fails.
- Provider receives request and times out leaving uncertainty whether applied.
- Exported file already left system and cannot be deleted remotely.
- Backup restores older version.
- New evidence invalidates initial conclusions.

The right goal is **reconcilable, verifiable state**, rather than forcing every system into one global distributed transaction.

## 30. End-to-end testing for deleting inaccurate data

| Test case | Expected outcome |
| --- | --- |
| Current email wrong, new value verified | Active source fixed properly, old value barred from further use |
| Wrong email belongs to someone else | Wrong email neither leaked nor logged into audits/notifications |
| A's attachment mislinked to B | Unlink and revoke viewing from B; A's asset not wrongly deleted |
| Two people sharing a name | No auto-merge/deletion on one weak attribute |
| Unverified suspicion only | Mark disputed/restrict per policy, no blind edits |
| Version 5 event arrives after version 7 tombstone | Consumer never reapplies old value |
| Concurrent edits to same field | Optimistic lock detects conflict |
| Another user's API sends `assetRef` | Authorization denies without disclosing existence |
| Repeated correction case submission | Idempotent, no duplicate bad processing |
| Worker fails mid-way | Reconciles pending targets, never reports complete |
| Search and cache hold stale values | Invalidation/reindex verified via real API reads |
| Warehouse holds wrong aggregates | Recomputed/annotated per purpose and lineage |
| Raw requests in error logs | Stop further logging; handle emitted logs per policy |
| Old CSV export carries defects | Notification/replacement plan within feasible scope |
| Signed URL revoked | Blocks new downloads, never claims deleting saved copies |
| Backup restored from pre-correction | Wrong data not served post-reconciliation |
| Wrong OCR/photo output | Fix derived asset, never auto-delete valid original photos |
| Provider returns 200 to delete webhook | Not marked VERIFIED from ACK alone |
| New consumer replays old stream | Never recreates invalidated values |
| Safety-impacting incident | Priority response track, harm containment, evidence preservation |
| Record under retention exception | No blind deletion; restrict use and log decision source |
| Unit tests build fake profiles | Zero production data needed |
| System lacks identifiable owner | Halt destructive action, route to review |
| Correction requires relabeling | Preserve versions/provenance and enforce access controls |

### 30.1. Given–When–Then

~~~text
Given:
  - document belongs to Subject A
  - mapping bug displays document under Profile B
  - B lacks permission to view A's document
When:
  - system confirms WRONG_SUBJECT_ASSOCIATION
Then:
  - read path from Profile B is blocked first
  - wrong link is removed or fixed in proper transaction
  - search, caches, exports, and consumers are audited
  - A's valid document is not wrongly deleted
  - audit records minimal metadata only

Given:
  - contact version 7 was invalidated
  - a ContactUpdated version 5 event is replayed
When:
  - consumer processes stale event
Then:
  - consumer does not restore raw value
  - current version/tombstone stays intact
  - replay monitored if anomalous

Given:
  - source deleted inaccurate info
  - backup snapshot predates fix
When:
  - operator restores system
Then:
  - deletion/correction registry applies before opening read models
  - stale indexes/caches rebuild properly
  - wrong record never surfaces on authorized APIs
~~~

Testing must span **source, event broker, database, API, search/cache, warehouse, files, partners, and restores**, including error paths, retries, timeouts, and race conditions. Unit tests on a single-row delete helper are insufficient.

## 31. Metrics measuring quality and deletion effectiveness

| Metric | Governance question | Interpretation limits |
| --- | --- | --- |
| Inaccurate-data cases by type | Which bug types occur most? | May rise due to better detection |
| Share of cases with owner/source-of-truth | Are decisions governed? | Having an owner does not prove data is right |
| Time to block wrongful usage | Is harm contained promptly? | Must segment by impact |
| Time to verify source/subject | Bottleneck in evidence or workflow? | Never optimize by skipping verification |
| Version-accurate fix/delete rate | Avoiding overwrites/races? | Must check business logic |
| Pending downstream copy count | Were known copies handled? | Cannot cover all external copies |
| Replay bug-recurrence rate | Controlling tombstones/versions? | Test rebuild scenarios |
| Wrongful deletions or unlinks | Causing harm during remediation? | Rare errors remain severe |
| Reconciled reports/aggregates ratio | Are derived assets updated? | Does not mean AI models updated |
| Retention exceptions with owners | Clear retention reason and review milestone? | Never allow indefinite raw storage |
| Raw values spotted in logs/tests | Controlling secondary copies? | Scanners may miss items |
| Scoped VERIFIED case rate | Runtime evidence present? | Never treat ACK as VERIFIED |
| Fixes/deletions reverted by backups | Do restores protect lifecycles? | Run periodic restore drills |

A dashboard showing **0 defect cases** may just mean the system detects nothing or users lack reporting paths. Track **coverage, false positives/negatives, complaints, impacts, and evidence reliability**.

### 31.1. Metrics must follow the same data protection policies

Never embed wrong phone numbers, sensitive docs, or person names in metric labels. Use `caseRef` and properly scoped aggregates; references still need permissions and retention.

## 32. Incident response when inaccurate data causes harm

If inaccurate data leaks info or harms safety, do not merely open a routine DQ ticket. Workflow:

1. **Stop ongoing harm:** block wrongful sharing paths, restrict access, or switch to approved fallbacks.
2. **Scope impact:** who is affected, which data, since when, which recipients received it.
3. **Preserve minimal evidence:** sufficient for investigation, isolated from public logs.
4. **Verify sources and permissions:** avoid edits/deletions that erase trails or hit wrong people.
5. **Execute correction/deletion/unlink** under an accountable plan.
6. **Notify affected individuals/parties** per workflows and applicable conditions.
7. **Remediate copies:** events, logs, files, caches, partners, backups/restores.
8. **Root-cause review:** mappings, ownership, concurrency, schemas, OCR, authorization.
9. **Regression tests:** replays, imports, schema changes, race conditions.
10. **Close incident with clear verified scope** and follow-ups for unresolved items.

### 32.1. Separating data quality from security incidents

Not every discrepancy is a security incident. Yet **attaching Person A's dossier to B**, unauthorized edits, or safety-impacting defects may require security/privacy/safety incident tracks. Owners must evaluate by impact, not just error codes.

## 33. Common pitfalls

**Pitfall 1 — "Wrong means DELETE right away."**  
Can lose evidence, delete someone else's data, or break historical integrity.

**Pitfall 2 — "Fixing the primary DB is enough."**  
API caches, indexes, events, warehouses, files, logs, and partners keep old data.

**Pitfall 3 — "Same name means same person."**  
Bad merges expose and misattribute even more data.

**Pitfall 4 — "No longer shown means deleted."**  
Hiding/soft-deletes do not remove data from storage or all read paths.

**Pitfall 5 — "Tombstones exist so replays are safe."**  
Consumers can still apply stale events without version, ordering, and rebuild controls.

**Pitfall 6 — "HTTP 200 from partner proves deletion."**  
ACK does not mean downstream stores/copies executed the command.

**Pitfall 7 — "Keep all raw values for audit."**  
Audits become new sensitive copies needing minimization.

**Pitfall 8 — "Backups holding old data don't matter."**  
Restores resurrect wrong values unless reconciled before serving.

**Pitfall 9 — "Valid-format OCR means accurate info."**  
Outputs can misread characters, swap pages, or attach to wrong dossiers.

**Pitfall 10 — "One universal TTL handles all copies."**  
Sources, documents, caches, logs, exports, providers, and backups serve different purposes.

**Pitfall 11 — "Highest version is always trustworthy."**  
Unauthorized events can carry high versions; verify sources first.

**Pitfall 12 — "Just delete raw data; derived artifacts are harmless."**  
Features, tokens, aggregates, or model artifacts may still reflect wrong values.

**Pitfall 13 — "More deletions prove better quality."**  
The goal is data that is **accurate, sufficient, necessary, and validly used**, not maximum deletions.

## 34. End-to-end scenario: wrong contacts and attachments in a delivery system

A delivery platform stores:

~~~text
orders(
  order_ref,
  tenant_id,
  customer_ref,
  recipient_phone,
  delivery_address,
  status,
  updated_at,
  version
)

order_documents(
  document_ref,
  order_ref,
  subject_ref,
  object_storage_ref,
  extraction_ref,
  review_state
)
~~~

A CRM sync job matches profiles using **`externalCustomerCode`** without tenant namespacing. Two customers in two tenants share the same external code. Result:

- Customer A's order gets Customer B's phone number.
- An ID attachment of B appears on A's profile.
- Notification Service sends status updates to B's number.
- Search index and shipping cache retain the wrong phone.
- An old event keeps replaying after support fixes the phone.
- Warehouse already generated regional reports from the wrong address.
- Reconciliation CSVs and error logs hold old values.
- QA copied a production snapshot before the bug surfaced.
- Backups hold the old state; a partner downloaded the document.

### 34.1. Root-cause and impact breakdown

| Component | Issue | Priority |
| --- | --- | --- |
| CRM mapping | External key lacks tenant distinction | Fix matching logic and reference data |
| Order source | Wrong-subject phone | Stop using, verify true contact, versioned fix |
| Document link | B's attachment visible under A | Block disclosure, unlink, restore permissions |
| Notification | B receives wrong alerts | Halt wrong sends, review issued messages |
| Search/shipping cache | Keeps serving old phone | Invalidate/reindex and test read paths |
| Event consumer | Replays wrong data | Versioning and tombstones/invalidation |
| Warehouse | Reports carry wrong numbers | Recompute or issue amended version |
| CSV/exports | Issued files | Notify within fitting scope, handle system-controlled files |
| Logs | Hold raw phone | Stop logging, handle per policy and investigation needs |
| QA snapshot | Real data in non-production | Inventory, apply handling, replace with synthetic |
| Backups | Pre-correction snapshots | Reconcile on restore, backup lifecycle |
| External partner | Received document | Notify remediation and track ACK/APPLIED/VERIFIED |

### 34.2. Safe remediation sequence

1. Confirm incident, actors, and affected tenants without dumping sensitive info into general tickets.
2. Block or restrict paths displaying B's attachment on A's profile.
3. Pause sending notifications to suspected phone until verified.
4. Check contact and attachment sources of truth—never verify solely from a non-unique CRM code.
5. Fix mapping keys to `tenant + externalCustomerCode` and add collision tests.
6. Unlink B's attachment from A's profile, preserving the asset under its rightful owner if valid.
7. Fix contact source with versioning; emit outbox correction events without raw wrong phones.
8. Verify consumers block stale versions after tombstones/corrections.
9. Invalidate caches, reindex search, and verify shipping apps.
10. Assess exports, files, emails, and providers; notify relevant recipients within approved scope.
11. Recompute or annotate flawed warehouse reports, keeping bounded versions as needed.
12. Handle logs, QA snapshots, object versions, and backups/restores per policy and verified obligations.
13. Test APIs/errors/logs/events/restores with synthetic colliding data.
14. Document VERIFIED vs. still PENDING targets, never treating ACK as completion.

### 34.3. Acceptance criteria

- Customer A cannot view Customer B's attachments or contacts across any tested API/UI.
- B's legitimate document remains intact under the right profile, not wrongly deleted.
- Current data is corrected with versions guarding concurrent edits.
- Notifications stop sending to wrong phones.
- Old event replays never restore invalidated contacts.
- Caches/search/warehouse are handled within scope.
- Files and recipients holding wrong data reflect realistic statuses and open steps.
- Logs/audits create no extra raw phone copies to prove remediation.
- Backup restores never revive bad mappings before traffic opens.
- Tenant collisions never recur in tests sharing external codes.
- Synthetic staging data reproduces the bug without copying customer records.
- Case closure states **what was verified and what could not be confirmed**.

### 34.4. Practice questions

1. Why does fixing the phone number without handling the attachment remain an incident?
2. Why did `externalCustomerCode` without tenant namespacing cause errors?
3. Why not just delete B's document photo altogether?
4. When must contact usage be blocked prior to verification?
5. Why can an old event make the wrong contact reappear?
6. Is an HTTP 200 from a partner enough for VERIFIED status?
7. How should the data warehouse handle inaccurate historical aggregates?
8. Why do logs holding raw phones need a dedicated handling track?
9. How do you control data after restoring backups?
10. What criteria allow closing the case, and what must stay PENDING?

## 35. Checklist for handling inaccurate data

Before marking a case **resolved**, verify:

- **Issue:** Discrepancy type identified; missing/old/wrong/mislinked not conflated.
- **Identity:** Actor, tenant, subject, and asset verified.
- **Evidence:** Trusted source and version used; supporting data minimized.
- **Impact:** Integrity, confidentiality, availability, and human safety evaluated.
- **Immediate containment:** Measures stopping wrongful use/sharing active when needed.
- **Decision:** Edit, unlink, invalidate, delete, or retain evidence chosen explicitly.
- **Authorization:** Executor holds permissions for action, exact field, and asset.
- **History:** Immutable documents and historical versions handled properly.
- **Source update:** Transaction/version preconditions checked via row count/result.
- **Outbox:** Scoped correction/deletion events without superfluous raw values.
- **Ordering:** Consumers block stale/replayed events.
- **Idempotency:** Safe retries never wrongly delete new data.
- **Database:** Rows/fields, links, indexes, and constraints consistent.
- **Cache/search:** No longer serving wrong values.
- **Analytics:** Derived data and reports reviewed.
- **Recipients:** Parties who received data have clear handling statuses.
- **Files:** Exports/PDFs/images/thumbnails/OCR have dedicated plans.
- **Logs:** Wrong values not duplicated into error/audit/tickets.
- **Backups:** Controls prevent resurrecting wrong data on restore.
- **Non-production:** Test/CI data uses synthetic fixtures or approved exceptions.
- **Retention:** Retained copies carry rationale, permissions, and schedules.
- **Verification:** Real runtime checks and target-level statuses, not job success alone.
- **Prevention:** Root cause fixed with regression tests added.
- **Transparency:** Reports state exact verified scope and unverifiable boundaries.

## 36. Summary

**Deleting inaccurate data** is not a lone DELETE statement. It is a process of **verifying discrepancies, stopping continued use of bad info, choosing appropriate edit/delete/unlink/restriction actions, retaining minimal evidence when needed, and remediating across copies**.

The practice chain is: **detect → verify subject, source, and purpose → assess impact → restrict use if needed → choose per-data-type action → apply at versioned, authorized source → notify via outbox/tombstones → reconcile caches/indexes/events/warehouses/files/partners → inspect logs, backups, tests, and retention → verify and prevent recurrence**.

A system succeeds when **inaccurate data is no longer treated as current truth in authorized tasks, other people's valid data is not wrongly deleted, necessary evidence stays scoped and protected, and copy-level outcomes are reported honestly and verifiably**.
