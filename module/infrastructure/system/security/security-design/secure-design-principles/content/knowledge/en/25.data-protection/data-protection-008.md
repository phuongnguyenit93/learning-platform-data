# Purpose-Bound Deletion and Retention: Designing a Verifiable Data Lifecycle

An online learning platform collects emails for course notifications, IP addresses for abuse prevention, payment histories for reconciliation, and quiz answers for progress tracking. Years later, all of this data still sits in the same `users` table and has been copied to an analytics warehouse, logs, caches, search indexes, and backups. When learners turn off notifications or request account closure, the engineering team sets `users.deleted_at = now()` and announces "the data is deleted." In practice, the system can still send emails, private data remains searchable through internal APIs, and copies outlive their original purpose.

**Purpose-bound deletion and retention** is designing systems so data is **retained only for the duration and scope needed for each authorized purpose**, and then **deleted, restricted from access, appropriately de-identified, or transitioned into bounded retention when a valid basis exists**. It is far more than `DELETE FROM users`: it is a **contract governing provenance, purpose, timing, access privileges, all copies, exceptions, and end-of-lifecycle evidence**.

Within the **Data protection** chapter of **Secure Design Principles**, this topic connects directly to **least privilege, secure defaults, fail secure, defense in depth, attack surface reduction, and trust boundaries**. The module's goal is evaluating architectural choices before deployment: what data to collect, who needs it, when retention justification ends, which components received copies, and how to prove the lifecycle works properly.

**Learning objectives:** Learners can design retention policies per purpose and data class; distinguish logical deletion, physical deletion, anonymization, and crypto-erasure; model state machines with legal holds and access controls; build deletion workflows across databases, queues, caches, search, files, backups, analytics, AI, and third parties; test races, retries, partial failures, backup restores, and audits; and author ADRs weighing deletion against mandatory retention and recoverability.

> **Scope:** Technical principles and lifecycle governance—never prescribing fixed retention day counts across all organizations or issuing jurisdiction-specific legal conclusions. Actual durations must reflect purpose, contractual/legal obligations, data classification, organizational policy, and approval from authorized stakeholders.

## 1. Distinguishing Data Retention, Data Deletion, and Purpose Limitation

| Concept | Question | Example |
| --- | --- | --- |
| **Collection minimization** | Do we need to collect this field? | Never collect national ID numbers just to send notification emails |
| **Purpose limitation** | For what objective is the data used? | Email serves transactional alerts, not automatically repurposed for marketing |
| **Retention** | How long is there a valid reason to retain, starting from which event? | Password reset tokens have short lifetimes per policy |
| **Deletion / disposal** | Once purpose or duration expires, what happens? | Delete tokens and copies no longer needed |
| **Restriction / hold** | Does a valid obligation require restricting use or temporarily preserving data? | Invoices retained under specific obligations, barred from unrelated purposes |
| **Evidence** | How do we verify outcomes? | Stateful jobs, copy inventories, and verification reports |

**Retention expiry** does not always mean "every byte must vanish instantaneously": immutable backups, transaction record obligations, or investigations may alter workflows and timelines. Equally, exceptions must never become a blank check for infinite storage or arbitrary repurposing.

### One Record May Exist for Multiple Distinct Purposes

For example, a user's email serves:

1. **Login and account recovery** while the account remains active.
2. **Course notifications** when the user enables that channel.
3. **Invoices/transactions** per billing and record-keeping obligations.
4. **Marketing** strictly when valid basis and conditions permit.

When marketing ends, deleting the email from an active login account is unnecessary; however, **enforcing that the email is never reused for marketing** is mandatory. A dedicated `marketing_contacts` copy existing solely for marketing needs its own lifecycle. Holding "another active purpose" never justifies keeping all **copies and read permissions** intact.

### "Purpose" Is Not a Decorative Label

A JSON field `purpose: analytics` means nothing unless policy answers: **which kind** of analytics, which users/tenants, which fields, which third parties, retained up to when, what happens upon expiry, and who may alter the policy.

## 2. Classifying Data for Purpose-Specific Retention

A single TTL cannot govern a `users` table mixing active sessions, accounts, learning records, and payment receipts. Each category carries **different lifecycle triggers and control requirements**.

| Data Category | Illustrative Purpose | Lifecycle Trigger | Secondary Paths to Inspect |
| --- | --- | --- | --- |
| **Session / access credentials** | Authenticate requests | Expiry / logout / revocation | Caches, logs, token stores, gateway copies |
| **Password reset tokens** | Complete one recovery flow | Used, expired, or superseded | Email, KV stores, traces, click logs |
| **Account profile** | Operate service for active user | Account closure or relationship end | CRM, support, search, backups |
| **Notification preferences / contact** | Reach out per valid choices | User disables channel or changes address | Queues, external providers, queued campaigns |
| **Learning outcomes** | Display progress / certificates | Product/contract requirements end | Analytics, exports, data warehouses |
| **Billing / reconciliation** | Transactions, refunds, audits | Transaction closed and retention duties end | Ledgers, invoice storage, audits, vendors |
| **Security logs** | Incident detection / investigation | Event age and investigation policy | SIEM, cold archives, tickets, backups |
| **Uploads / temporary files** | Execute one specific task | Job completed or failed past window | Staging buckets, worker disks, DLQs |
| **Derived features / embeddings** | Purpose-bound search, recommendations, or AI | Source retired or purpose terminated | Vector stores, feature stores, prompt caches |

### Attributes Required in Inventory

For every **data class**, record at minimum: owner, purpose, source vs. derived status, sensitivity tier, tenant/user scope, collection source, consumers, primary/secondary storage locations, retention trigger event, duration/termination condition, hold obligations, disposal method, verification mechanism, and residual risks.

**Never invent TTLs like "90 days" just to fill in a number.** If showing a TTL in code examples, state explicitly it is an **illustrative config value**, while real policies require owner approval.

## 3. Writing Purposes Specifically Enough to Enforce Controls

A purpose can be modeled as a contract:

```yaml
purposeId: course-notification
description: "Send reminders about enrolled active courses"
owner: learning-team
dataCategories:
  - contact-channel
  - enrollment-reference
allowedConsumers:
  - notification-service
  - provider-approved-for-notifications
retentionTrigger: "course-complete-or-notification-disabled"
retentionPolicyRef: "notification-retention-policy-v3"
disposalAction: "delete-purpose-copy"
requiredControls:
  - tenant-scoped-access
  - audit-release-to-external-provider
  - private-queue-and-limited-retry
```

This is a **conceptual template**, not an active enforceable policy until reviewed, approved, and implemented. Every purpose must answer:

- **Which data is needed?** E.g., `userId`, `courseId`, `notificationChannel` instead of full financial profiles.
- **Who receives it?** Which services, staff roles, third-party processors, tenants, or users.
- **What may they do?** Read, update, export, transfer externally, aggregate, or evaluate conditions.
- **Until when is data used?** Identifiable termination event or retention clock.
- **Are other hold obligations active?** An invoice record must stay isolated from marketing or product caches.
- **Who may change it?** Policy owners, compliance/legal, and operations under approved privileges.

### Enforce Purpose as an Authorization Condition

A `POST /marketing/contacts` request passing `purpose="billing"` from the caller does not grant automatic access. Services must resolve **subject, permitted purpose, opt-in/delegation status, and source data** from trusted systems.

Good contracts constrain both **data flow** and **time**: once a purpose expires, consumers must be blocked from querying copies even while records still await physical cleanup.

## 4. Retention Policies Must Define Clocks and End Conditions

A policy reading `retentionDays = 30` is incomplete without defining where the 30 days **start**, how purpose changes apply, or how holds interact.

| Trigger Type | Example | Watchouts |
| --- | --- | --- |
| **Created at** | Temporary file deleted after duration from creation | Are scheduled cleanup jobs actually running cleanly? |
| **Last active use** | Cache expires after last authorized access | Could background scans create infinite sliding retention? |
| **Business event** | Records kept until transaction settles and duties end | Who confirms completion, and can events arrive late? |
| **Purpose ends** | Campaign stopped; campaign-only data must dispose | Do consumers or queues retain stale copies? |
| **Account closure** | Closure triggers workflow deleting unneeded records | Certain invoices/holds still need isolated protection |
| **Legal / operational hold** | Suspends disposal for a defined record set | Holds need scope, authority, reviews, and release |

### Retention Duration Is Not a Client-Supplied Expiry Timestamp

Systems compute `expiresAt` from `retentionPolicyVersion`, `triggerAt`, and authoritative rules. If users send `expiresAt` in request bodies or low-privilege services extend it arbitrarily to keep data forever, retention becomes self-asserted.

### Never Use "Last Accessed" Mechanically

A nightly batch job scanning all users updates `lastAccessedAt`; if retention keys off that timestamp, records **never expire**. Only clearly defined, legitimate business-purpose accesses may advance activity triggers—never internal health checks or housekeeping scans.

## 5. Security Invariants for Deletion and Retention

State conditions that **must hold** so policies and tests have clear oracles:

> **DP-01 — Purpose-bound retention:** Every sensitive data class or copy has an explicit purpose, owner, retention trigger, and disposal action; zero "unowned" copies exist.

> **DP-02 — No silent infinite extension:** Automated reads, syncs, or backups never silently reset retention clocks unless policy allows and an authoritative business event occurs.

> **DP-03 — No use after purpose expiry:** Processing/access rights for ended purposes stop or restrict per policy, even before physical copies finish deleting.

> **DP-04 — Scoped legal holds:** Only authorized actors/workflows place holds; holds bind exact data, rationale, and review intervals rather than becoming unaudited `keepForever=true`.

> **DP-05 — Cross-copy deletion:** Workflows span DBs, caches, indexes, events/DLQs, files/exports, analytics, AI, backups/restores, and external recipients within manageable bounds.

> **DP-06 — No data resurrection:** Retries, replays, restores, replication, or delayed jobs never recreate deleted records or reactivate ended purposes.

> **DP-07 — Authorized deletion:** Users cannot delete or freeze another tenant's data or forge legal holds; deletion actors and reasons are verified.

> **DP-08 — Fail secure when metadata is missing:** Unavailable hold/purpose/expiry authorities never revert sensitive data to active or grant new access.

> **DP-09 — Data-minimized evidence:** Audits prove disposal state, scope, and decisions without logging full sensitive payloads or tokens.

> **DP-10 — Reconcilable:** After partial failures, workflows support retries, idempotency, reconciliation, and clear completion criteria—never claiming "all deleted" while sinks remain pending.

**Important note:** DP-05 does not promise instantaneous byte-level erasure from every backup, SSD, or third-party system. It demands **inventory + controls + timelines + transparent evidence/limits** grounded in real architecture. Absolute physical erasure across all layers may be infeasible and should be stated candidly.

## 6. State Machine: Using, Retaining, Restricting, and Deleting Data

A boolean `deleted` column cannot capture lifecycle reality: you must know **whether purpose ended, whether a legal hold applies, which sinks are deleting, and whether evidence is verified**.

```mermaid
stateDiagram-v2
    [*] --> Active: Validly collected
    Active --> Restricted: Purpose ended / valid request
    Active --> Hold: Authoritative hold
    Restricted --> Hold: Valid hold
    Hold --> Restricted: Hold released
    Restricted --> DeletionPending: Identify target sinks
    DeletionPending --> Processing: Dispatch / execute tasks
    Processing --> PartialFailure: Sink failed or unconfirmed
    PartialFailure --> Processing: Retry / reconciliation
    Processing --> Verified: Verification criteria met
    Verified --> [*]
```

**This is a conceptual model**, not a rigid mandatory flow for every product. Expired records may dispose directly without passing through `Hold`; one purpose may become `Restricted` while another purpose on the same record remains `Active`. In practice, model state **per data class, purpose, and copy** rather than relying on one global `userDeleted` flag that blurs distinctions.

### State Transition Rules

| From → To | Condition | Mandatory Side Effect |
| --- | --- | --- |
| `Active` → `Restricted` | Purpose ended, tenant offboarded, or valid user request | Block old-purpose reads/processing; stop new copies |
| `Active`/`Restricted` → `Hold` | Authorized actor places exact-scope hold | Preserve covered data in restricted zone; disallow casual use |
| `Hold` → `Restricted` | Approved, audited hold release | Re-evaluate remaining purpose retention rules |
| `Restricted` → `Pending` | Verified disposal decision | Persist job/state and target sink list |
| `Processing` → `PartialFailure` | Any sink errors or lacks confirmation | Never mark complete; retry and alert |
| `Processing` → `Verified` | Mandatory sinks meet criteria and exceptions are logged | Record policy evidence; block restore/replay resurrection |

### Separate Access State from Physical Storage State

A record in `DeletionPending` may still sit in the DB so cleanup workers know what to purge, **yet normal APIs must stop returning it** once its purpose ends. Conversely, a row physically deleted from the DB may persist in immutable backups; never report "permanently erased everywhere" without accounting for backups and secondary copies.

## 7. Data Flow Diagram: Find Every Copy Before Writing Deletion Jobs

A workflow may resemble:

```mermaid
flowchart TD
    U["Authenticated user / tenant"] --> A["Account API + authorization"]
    A --> DB[("Primary user DB")]
    DB --> CACHE[("Redis/session cache")]
    DB --> SEARCH[("Search index")]
    DB --> ANALYTICS[("Analytics warehouse")]
    DB --> FILES[("Exports & attachments")]
    A --> BUS["Event / job queue"]
    BUS --> MAIL["Notification / external provider"]
    BUS --> DLQ[("DLQ + event archive")]
    A --> LOG[("Audit + app logs")]
    DB --> BACKUP[("Snapshots / backup / replicas")]
    SEARCH --> VECTOR[("Vector / derived index")]
    A --> COORD["Deletion coordinator"]
    COORD --> DB
    COORD --> CACHE
    COORD --> SEARCH
    COORD --> ANALYTICS
    COORD --> FILES
    COORD --> BUS
    COORD --> MAIL
    COORD --> BACKUP
    COORD --> VECTOR
```

**Arrows from coordinator to backups/external providers** signify governance, restriction, and reconciliation duties—**not a promise of synchronous byte-level delete APIs**. Some sinks expire via retention/restore policies; others require outbound provider deletion requests and status tracking.

### Inventory by Sink

| Sink | Typical Data Held | Lifecycle / Risks | Design Action |
| --- | --- | --- | --- |
| Primary DB | Profiles, settings, relationships | Multi-purpose records | Selective deletion, query scoping, holds |
| Cache / session | Profile projections, permissions, tokens | Uneven TTLs, stale privileges | Invalidate by key/purpose; set TTLs |
| Search | Indexed content and metadata | Snippets/queries persist post-DB delete | Delete/reindex with versions/tombstones |
| Analytics | Raw/aggregated/derived data | Linkable even after ID removal | Verified deletion/anonymization; scoped schemas |
| Blob storage | Uploads, temp files, exports, signed URLs | Active links, versioned objects | Revoke access, purge object versions, lifecycle rules |
| Queue / DLQ | Event payloads, retries, job refs | Late consumers, replay resurrection | Tombstones, consumer checks, TTL/ACLs |
| Audit / logs | Principals, operations, payloads, errors | Retention duties vs. token leakage | Minimize capture, restrict reads, set schedules |
| Backup / archive | Old snapshots, off-site copies | Restores resurrect deleted records | Backup retention, restore-time deletion replay |
| External vendors | Email providers, analytics SDKs, support | No direct control over vendor DB | Contracts, deletion APIs, acknowledgements |
| AI / ML | Embeddings, vector records, prompts, features | Derived data hard to trace back | Provenance mapping, index/cache deletion, model review |

### Do Not Miss "Hidden" Copies

Teams routinely check primary tables and Redis while overlooking read replicas, **change-data-capture (CDC)** streams, event archives, BI extracts, worker temp files, crash dumps, job dashboards, support tickets, and partners. A solid **data lineage graph** tracing "which copies can originate from this source" underpins reliable deletion propagation.

## 8. Retention Policy Registry: Avoid Scattering Hardcoded TTLs

When teams hardcode `redis.expire(..., 86400)`, `S3 lifecycle = 1 year`, and `DELETE WHERE createdAt < now - 30 days`, durations conflict and escape review. A **policy registry** versions policies and links sources to sinks.

### Conceptual Schema Example

```yaml
policyId: temporary-export-v2
dataClass: user-generated-export
owner: export-platform
purpose: fulfill-user-export-request
scope:
  tenantBound: true
  resourceBound: true
trigger:
  type: export-job-fulfilled
clockSource: trusted-server-time
retention:
  duration: "P3D"
  # Illustrative duration example, not a universal requirement
disposal:
  - revoke-download-access
  - delete-private-export-object
  - remove-job-temp-files
  - reconcile-versions-and-replicas
hold:
  allowed: false
verification:
  requiredSinks:
    - export-storage
    - job-temp-storage
  evidenceRetentionPolicyRef: deletion-audit-v1
```

**ISO 8601 duration `P3D` merely illustrates three days.** Do not apply it to transactions, security logs, or data governed by distinct duties. Production policies must also specify calendar/timezone rules, policy-change semantics, delayed triggers, exclusion criteria, and backward compatibility.

### Policy Versions and Migrations

If `temporary-export-v1` differed from `v2`, what happens to objects created before `v2` took effect? Three primary options exist:

- **Keep the creation-time policy** per contract and commitments.
- **Migrate existing objects to the new policy** where authorized and planned.
- **Evaluate exception cohorts** when data classes or triggers differ.

Never silently overwrite `expiresAt` across legacy records via an unreviewed migration. Policy decisions may require **data class, trigger timestamp, policy version, and legal hold state** to explain why a record remains stored.

## 9. Deciding Deletion Eligibility: Multiple Purposes and Legal Holds

**Deletion eligibility** results from evaluating authoritative conditions—never a standalone `now() > expiresAt`.

### Decision Table

| Purpose Still Active? | Specific Retention Ended? | Valid Hold Active? | Outcome for That Purpose's Copy |
| --- | --- | --- | --- |
| Yes | No | No | Continue use within privilege limits |
| No | Yes / No | No | Stop use; dispose per workflow |
| Yes | Yes | No | Resolve policy conflict; never auto-extend indefinitely |
| No | Yes | Yes | Restrict + preserve under hold; bar reuse for old purpose |
| Unknown | Unknown | Unknown | Grant no new access; reconcile and resolve per policy |

A system may remain under an **invoice retention duty** after a user leaves. Retain **only the minimal fields and copies required** in a tightly restricted store for that duty, while purging marketing contacts and inactive feature profiles.

### Holds Must Not Be Freely Editable Fields

```json
{
  "subjectRef": "user-42",
  "holdType": "investigation",
  "scope": ["invoice-731", "related-ledger-events"],
  "authorityRef": "approved-hold-012",
  "createdAt": "2026-12-03T00:00:00Z",
  "reviewAt": "2027-01-15T00:00:00Z",
  "status": "ACTIVE"
}
```

This is sample data. **Holds require provenance, approvers, rationale, scope, review dates, and release workflows**—never expose `PATCH /users/{id} {hold:true}` to end users, developers, or arbitrary consumers. Holds preserve evidence, never granting blanket permission for analytics or marketing.

### Can You "Delete a Purpose" Without Deleting the Row?

Yes. A shared record may survive for another valid purpose. Upon marketing opt-out, **block marketing queries/jobs, delete marketing-specific projections/snapshots**, and adjust entitlements while keeping the source row if valid purposes remain. An `email` staying in an account table **must never continue receiving marketing** merely because it wasn't physically purged.

## 10. Pseudocode: Choosing Disposition via Authoritative Policy

The TypeScript pseudocode below separates **lifecycle decision** from **physical deletion execution**, stopping low-privilege services from placing holds or extending retention.

```ts
type PurposeState = Readonly<{
  purposeId: string;
  active: boolean;
  expired: boolean;
  policyVersion: string;
}>;

type VerifiedHold = Readonly<{
  holdId: string;
  scopeMatches: boolean;
  active: boolean;
  authorityChecked: boolean;
}>;

type Disposition =
  | { kind: "RETAIN"; purposeIds: readonly string[] }
  | { kind: "RESTRICT_AND_HOLD"; holdIds: readonly string[] }
  | { kind: "DISPOSE"; policyVersions: readonly string[] }
  | { kind: "REVIEW_REQUIRED"; reason: string };

function decideDisposition(
  purposes: readonly PurposeState[],
  holds: readonly VerifiedHold[] | null
): Disposition {
  if (holds === null || purposes.length === 0) {
    return { kind: "REVIEW_REQUIRED", reason: "MISSING_AUTHORITY" };
  }
  if (holds.some(h => !h.authorityChecked)) {
    return { kind: "REVIEW_REQUIRED", reason: "UNVERIFIED_HOLD" };
  }
  const validHolds = holds.filter(h => h.active && h.scopeMatches);
  if (validHolds.length > 0) {
    return {
      kind: "RESTRICT_AND_HOLD",
      holdIds: validHolds.map(h => h.holdId)
    };
  }
  const active = purposes.filter(p => p.active && !p.expired);
  if (active.length > 0) {
    return { kind: "RETAIN", purposeIds: active.map(p => p.purposeId) };
  }
  if (purposes.some(p => !p.expired && !p.active)) {
    return { kind: "REVIEW_REQUIRED", reason: "POLICY_CONFLICT" };
  }
  return {
    kind: "DISPOSE",
    policyVersions: purposes.map(p => p.policyVersion)
  };
}
```

**Example limitations:** `active` and `expired` must derive from **trusted purpose registries, retention triggers, legal/hold stores, and reliable clocks**; pseudocode alone cannot settle every obligation. `RETAIN` for Purpose A **never authorizes Purpose B to keep using the data**. Holds protect only specified scopes; separate rows/copies by purpose so non-held copies can still dispose. `REVIEW_REQUIRED` must **block unauthorized use and queue reconciliation**, never leave records orphaned indefinitely.

## 11. Logical Deletion, Physical Deletion, Restriction, and Anonymization Differ

Systems must report **the exact guarantee achieved**, never a generic "deleted."

| Mechanism | What It Actually Does | What It **Does Not Guarantee Alone** |
| --- | --- | --- |
| **Soft delete** | Sets `deletedAt`/`status` so normal paths skip record | Bytes remain in DB, backups, replicas, exports; unfiltered queries still read it |
| **Hard / physical delete** | Removes row/object from live logical storage | Physical blocks overwritten, or snapshots/backups/copies vanished |
| **Access restriction** | Blocks processing for ended purpose | Data removed from storage media |
| **Anonymization** | Renders subjects unidentifiable under evaluated model | Simple name/ID removal or plain hashing makes data unidentifiable |
| **Pseudonymization** | Replaces direct identifiers with surrogates | Data cannot be re-linked; mappings or remaining attributes can still identify |
| **Cryptographic erasure** | Renders ciphertext undecryptable by destroying keys | Plaintext copies, key copies, backups, or broader keys vanished |
| **Retention expiry** | Rule marking a record eligible for disposal | Scheduler ran cleanly, copies vanished, or disposal completed |

### Soft Delete Is a Guardrail, Not the Final Answer

```sql
UPDATE accounts
SET status = 'DELETION_PENDING', deleted_at = CURRENT_TIMESTAMP
WHERE tenant_id = $1 AND account_id = $2 AND status = 'ACTIVE';
```

This SQL marks **one state transition**. Tenant scope must come from verified context. Systems must block reads/APIs/workers/jobs from accessing the account, then execute retention/disposal across managed stores. If any query runs `SELECT * FROM accounts` omitting the status filter, soft-deleted records leak.

### Hard Deletes Can Impact Data Integrity

Deleting an account in a transactional system can break **foreign keys, ledgers, audits, and reconciliation**. Rather than keeping entire profiles forever, isolate the **minimal retained accounting record**, substitute surrogate references, and store it under tight access controls while disposing feature-specific copies.

### Anonymization Must Be Evaluated Against Re-Identification

Dropping `name` while retaining `dateOfBirth, preciseLocation, transactionTime, rareDiagnosis` often allows linking back to a single person. Unsalted hashing of guessable emails is not equivalent to deletion either. Assess **remaining attributes, linkable external datasets, release audience, and reasonable adversaries**—never call `hash(id)` and declare data anonymous.

## 12. Databases: Relational Deletion Policies, Integrity, and Transactions

Databases hold core state, yet **rarely is a single table affected**. One user spans accounts, profiles, preferences, sessions, messages, payments, and join tables.

### Row-to-Purpose Mapping Table

| Table / Dataset | Purpose | On Account Closure | Illustrative Rule |
| --- | --- | --- | --- |
| `accounts` | Account operations | Halt serving immediately; process expiry | Restrict and purge unneeded fields |
| `login_sessions` | Session authentication | Revoke | Delete/revoke tokens and caches per policy |
| `notification_preferences` | Channel outreach | Halt usage | Purge campaign/projection contacts |
| `learning_progress` | Progress / certificates | Check contract / retention | Retain bounded or dispose per policy |
| `invoices` | Transactions / reconciliation | Retention duties may remain | Isolate minimal fields with restricted read access |
| `audit_events` | Security/ops evidence | Separate retention | Pseudonymous refs where fit; restricted access |

### Respect Ordering and Constraints

```sql
-- Illustrative deletion of one copy whose purpose ended.
DELETE FROM marketing_contacts
WHERE tenant_id = $1
  AND user_id = $2
  AND purpose_code = 'course-promotion';
```

In relational schemas, inspect **foreign keys**, `ON DELETE CASCADE`, triggers, CDC, and audits. Unchecked cascades can wipe mandatory invoices; conversely, constraint errors can roll back transactions while APIs falsely report "deleted." Map the deletion graph and test dependency chains.

### Transaction Boundaries Do Not Span All Sinks

A DB transaction can delete rows across tables atomically, yet cannot atomically purge Redis, S3, search, or external providers. A successful `COMMIT` **never proves system-wide deletion finished**. Use a **durable outbox / job registry** to dispatch sink tasks, track state, and execute idempotent retries.

### Prevent Replication/CDC from Resurrecting Deleted Data

A CDC pipeline can replay an older update after a deletion job ran. Consumers must honor **tombstones/versions** or verify live source state before writing projections. Account for out-of-order events, schema versions, and late-arriving messages—not just source `DELETE` statements.

## 13. Caches, Sessions, Search Indexes, and Read Replicas

Secondary stores hold "temporary" copies that continue serving data after primary DBs restrict or delete it.

### Caches

- Maintain a **key inventory**: `userId`, `tenantId`, `purpose`, classifications, and derived keys.
- Avoid caching broad `profile:{userId}` entries when consumers need narrow projections.
- Invalidate **permission decision caches**, sessions, feature caches, and signed-URL metadata whenever purposes or entitlements change.
- Set purpose-appropriate cache TTLs; TTLs are **secondary fallbacks**, never substitutes for prompt revocation/deletion invalidation.
- Check Redis backups/snapshots and cache persistence; never assume caches are purely volatile.

### Search

Deleting a source record does not purge search indexes. Search retains **snippets, autocomplete suggestions, facets, counts, and stored sources**, even when UIs omit fields. Delete/tombstone index records, enforce tenant authorization during indexing lag, and verify async cleanup results.

### Read Replicas

Lagged replicas may hold rows deleted from the primary, or snapshots may restore stale replicas. During deletion pending, **access policies must block replica reads** via status checks, tombstones, or gates rather than assuming deletes replicate "soon enough."

### Properly Scoped Key Example

```ts
// Pseudocode: explicit tenant and purpose key builder.
function recipientPreferenceKey(tenantId: string, userId: string) {
  return `tenant:${tenantId}:purpose:course-notification:recipient:${userId}`;
}

async function revokeNotificationPurpose(
  tenantId: string,
  userId: string
) {
  await purposeRegistry.restrict(tenantId, userId, "course-notification");
  await cache.delete(recipientPreferenceKey(tenantId, userId));
  await notificationJobs.cancelPendingForPurpose(
    tenantId, userId, "course-notification"
  );
}
```

This helper **omits transactions/outboxes, error handling, races, external providers, and retries**; it shows deletion tied to purpose rather than bare cache keys. If `cache.delete` fails, the source registry must keep the data `Restricted` while the coordinator retries and alerts.

## 14. Queues, DLQs, and Event Archives: Data Can "Resurrect" Post-Deletion

Message queues retain data across pending queues, retries, dead-letter queues, broker archives, and local consumer states. If a job captures `email` and `address` at 09:00 and the user revokes the purpose at 09:05, a consumer running at 09:10 could still email an invalid target.

### Two Payload Patterns

| Pattern | Benefit | Risk |
| --- | --- | --- |
| Message carries full profile | Consumer runs independently with snapshot | Sensitive copies in brokers/DLQs/replays; hard to revoke |
| Message carries `jobId`/surrogate only | Minimal broker data; consumer fetches live | Depends on data API; requires state/version/permission checks |

The **ID-only pattern** aids deletion propagation: consumers check live purpose status and fetch needed fields at execution time instead of trusting stale message copies. Yet IDs are **references**, not authorization; consumers must verify actor/workload, tenant, purpose, resource, and state.

### Tombstones and Anti-Resurrection

```json
{
  "eventType": "DataPurposeRevoked",
  "eventVersion": 1,
  "eventId": "evt-example-003",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "purposeId": "course-notification",
  "lifecycleVersion": 18,
  "occurredAt": "2026-12-03T03:00:00Z"
}
```

This message **is not an authoritative delete command merely because `eventType` says so**. Consumers must verify authenticated sources/ACLs, validate scope and versions, and guard against replays and out-of-order delivery. A late `DataUpdated(version 17)` arriving after `Revoked(version 18)` **must never recreate the projection**.

### DLQs and Archives

Consider storing **registry pointers** instead of full sensitive payloads inside DLQs; enforce TTLs, ACLs, encryption, replay gates, and purpose-aligned disposal/de-identification. For immutable event logs or mandatory audit trails, govern **read access, retention, and non-use for ended purposes**—never promise `delete event` works on every log stream.

### Never Indiscriminately Purge Investigative Evidence

If an event constitutes mandatory security or financial evidence, isolate it into a **restricted-access evidence store** separate from general consumer event buses. Narrow usage purpose, retention, and readers rather than leaving full history open to all subscribers.

## 15. Object Storage, File Uploads, Exports, and Object Versions

Files rarely live inside DB tables. A learner uploads an assignment to object storage; a worker extracts temp files; a service builds a PDF; the user fetches via signed URL; storage buckets maintain versioning, lifecycle rules, and separate backups.

### Independent Lifecycles per Object

| Object | When Needed? | When to Dispose or Restrict? |
| --- | --- | --- |
| Original upload | Processing/grading/evidence per contract | When purpose/retention ends, subject to legal holds |
| Extracted / temp files | Solely during parser execution | Immediately post-job, on both success and failure |
| Thumbnails / previews | Document display | Tied to source, permissions, and preview purpose |
| Export CSV / PDF | User downloads authorized copy | Export-specific TTL, not necessarily source retention |
| Signed download URLs | Bounded file access window | On revocation, expiry, or policy change |
| Previous object versions | Valid restores/rollbacks | Version lifecycle and deletion per policy |

### Object Storage Verification Questions

1. Deleting the **current object** leaves **non-current versions** and delete markers—are they cleaned up?
2. Do incomplete multipart uploads, temp parts, or CDNs retain copies?
3. Are bucket lifecycle rules blocked by object locks, retention policies, replication, or holds?
4. Who can mint presigned URLs, and do issued URLs work until expiry even after revocation?
5. Were files copied into public buckets or email attachments?
6. Does the system track **object references and versions** so the coordinator finds every copy?

**A delete marker in a versioned bucket does not equal purging all versions.** Before claiming disposal, verify exact provider semantics plus retention/replication constraints. When a valid hold locks an object, workflows must record the held/incomplete status rather than trying to bypass locks.

### Separate Delete Privileges from Read Privileges

A worker holding `DeleteObject` does not need to read document contents. Coordinators/workers can delete strictly by scoped keys/prefixes; users must never delete another tenant's objects by guessing keys. Separate lifecycle management roles, data-owner APIs, and operator roles—avoid sharing `storageAdmin` across microservices.

## 16. Backups, Snapshots, Archives, and Restores: Never Resurrect Live Deletions

**Backups present a major design tension**: recoverability often demands immutable snapshots over defined windows, whereas deletion demands ceasing processing of expired data. Never promise instant deletion of every copy when backup architecture forbids selective edits.

### Three Situations to Distinguish

1. **Selectively deletable backups:** Define tools and evidence per copy; never assume all snapshots support selective purging.
2. **Immutable backups with bounded retention:** Restrict read/restore privileges, keep off live paths, expire per schedule, and bar using expired-purpose data.
3. **Restoring from legacy snapshots:** Deleted records can reappear on primary systems unless a deletion ledger/tombstone replays **before traffic resumes**.

```mermaid
sequenceDiagram
    participant L as Live DB
    participant C as Deletion registry
    participant B as Backup
    participant R as Restore environment
    participant V as Validation gate
    L->>B: Take snapshot at T0
    L->>C: Record decision/tombstone version at T1
    C-->>L: Delete or restrict live copy
    B->>R: Restore T0 snapshot into isolated zone
    C->>R: Replay applicable delete/hold/policy decisions
    R->>V: Run reconciliation and data checks
    alt No off-policy serving copies remain
        V-->>R: Permit promotion
    else Records requiring removal remain
        V-->>R: Block / remediate before serving
    end
```

**Sequencing is critical:** post-restore, never bring production endpoints online before applying deletion/retention decisions recorded after the snapshot timestamp. If the deletion ledger itself lived solely inside the old snapshot and lost newer decisions, replay cannot be trusted. Maintain recovery state/evidence durable enough to match your restore horizon.

### Backup Retention Differs from Live Data Retention

A record restricted in live systems today may sit inside snapshots until backup expiry. This is defensible only when **backups serve strictly recovery purposes, carry tight access controls, are never queried for analytics, and never restore without deletion replay**. Evaluate compliance with specific deletion obligations alongside owners; never use backups as an excuse to stall all requests forever.

### Restore Testing

The real test is not `backup succeeded`, but:

> Create user and data; snapshot; delete user at T1; restore T0 snapshot in isolation; apply deletion replay; confirm user/data remain inaccessible off-purpose before opening service.

Inspect **DB, search re-indexing, cache warm-up, queue replay, object-storage restores, and policy/identity state**. Partial restores can bring back data sources without their deletion registries/tombstones—verify cross-component consistency.

## 17. Cryptographic Erasure (Crypto-Shredding) and Its Limits

**Cryptographic erasure** renders encrypted data undecryptable by destroying **required decryption keys**, subject to cryptographic, key-hierarchy, and copy constraints. It helps where modifying individual backup blocks is infeasible, yet **is never a magic wand replacing physical deletion**.

### When Does It Have Merit?

Suppose Tenant A's data is encrypted with a **scoped Data Encryption Key (DEK)** protected by a governed key hierarchy; zero plaintext copies requiring deletion exist elsewhere; and keys truly cannot be recovered from backups, caches, or agents. Destroying the DEK and usable key copies can render Tenant A's ciphertexts undecryptable under the system's security assumptions.

```mermaid
flowchart LR
    DA["Tenant A plaintext data"] --> ENC["AEAD encrypt with DEK_A"]
    ENC --> C[("Ciphertext A")]
    KA["DEK_A / key material"] --> ENC
    KM["Key manager / KEK"] --> KA
    DESTROY["Authorized key destruction"] --> KA
    P["Plaintext copies / caches / exports?"] -.-> C
```

### Ways Guarantees Break

- Using **one shared DEK across tenants**: destroying the key wipes everyone's data, preventing selective A deletion.
- DEKs or plaintext linger in process dumps, logs, snapshots, or exported files.
- KMS/key vaults retain recovery copies or backups outside destruction workflows.
- Data was indexed or derived elsewhere under separate keys or in plaintext.
- Keys are merely disabled temporarily and remain re-enableable rather than irreversibly destroyed.
- Weak schemes, bad IVs/nonces, sloppy key management, or flawed threat models used to claim "unrecoverable" prematurely.

### Key Destruction Requires Authorization and Auditing

Destroying keys carries **irreversible data-loss risk**, especially for wide-scope keys. Enforce owners, scopes, approvals/SoD, zero-hold checks, narrow KMS permissions, pre-destruction recovery plans, and post-destruction evidence. Never expose `deleteKey(tenantId)` relying solely on caller-supplied tenant IDs.

**Conclusion:** Crypto-shredding can complement a disposal strategy—especially with strong encryption isolation—yet **never proves by itself that all copies, keys, and retention obligations were handled**.

## 18. Third Parties: Governing Copies Outside System Boundaries

Products ship data to email providers, CRMs, payment processors, analytics, support desks, external storage, and AI services. Once data crosses the trust boundary, your application **loses total control** over how providers store, replicate, and delete it.

### Designing Contracts and Deletion Paths

- Transmit only fields and recipients permitted for the specific purpose.
- Maintain a **vendor inventory** tracking purpose, data types, deletion timelines/conditions, permissions, and contacts.
- Where providers expose deletion APIs, verify scope, identifiers, auth, and responses—never assume `200 OK` means completed if the API merely queued the request.
- Track states **REQUESTED → ACCEPTED → COMPLETED/EXCEPTION** per contract.
- Document data providers must retain under their own legal/contractual obligations.
- Where a provider lacks object-level deletion, evaluate alternatives or achievable commitments before sending data.

### Email Provider Example

A user unsubscribes from marketing:

1. Marketing service stops selecting the user at authoritative sources immediately.
2. Cancel queued campaign jobs and delete marketing projections where permitted.
3. Dispatch deletion/suppression requests to the email provider per contract.
4. Track outcomes, retry errors, or log exceptions with assigned owners.
5. Preserve minimal opt-out/suppression markers if needed **solely to avoid re-sending**, governed by policy, retention, and authoritative state.

A **suppression list** is an example of bounded retention **preventing an unauthorized action**, never justifying campaign reuse. It still needs access controls, minimization, and its own lifecycle—never keep full profiles claiming "we need to remember they unsubscribed."

### Difference Between "Command Sent" and "Deleted"

Coordinators must separate **external status** from local DB status. If a provider returns pending or unconfirmed, never claim vendor deletion succeeded. Statuses can distinguish `LOCAL_COMPLETE`, `VENDOR_PENDING`, `BACKUP_RETAINED_UNTIL_POLICY_EXPIRY`, and `EXCEPTION_REVIEW_REQUIRED` rather than one `deleted=true` boolean.

## 19. Analytics, BI, and AI: Derived Data Retains Lifecycle Obligations

A system might delete a user profile from the primary database while leaving **analytics events, dashboards, feature stores, embeddings, vector indexes, prompt caches, and model evaluation datasets** intact. If derived artifacts remain identifiable, linkable, or expose private content, include them in scope.

### Analytics Is Not "Outside Policy"

Suppose a learning platform needs course completion rates:

- Store **course ID, completion bucket, reporting period** at approved granularity.
- Avoid collecting emails, phone numbers, raw essay answers, or support notes by default.
- If a group contains only one person, aggregates can expose individual status.
- Dashboard exports and cached query results create new copies with their own lifecycles.

Separate **raw processing data**, **analytics projections**, **inference-reviewed aggregates**, and **publishable reports**, each with explicit owners and policies. Never treat `hash(userId)` or "aggregated" as automatic proof of anonymity.

### AI Retrieval and Vector Databases

A product indexes user documents in a vector store for semantic search; when a source document deletes or retrieval ends:

1. Identify document IDs, chunk IDs, embedding IDs, metadata, caches, and derived permission indexes.
2. Mark the document non-retrievable **before or simultaneously with cleanup** so queries stop surfacing stale chunks.
3. Delete/rebuild source-linked index/embedding records per supported mechanisms.
4. Inspect prompt/response logs, evaluation sets, fine-tuning datasets, and vendor boundaries if data crossed externally.
5. Test search outputs using unauthorized users and deleted document queries.

**Distinguish deleting retrieval records from removing training-data influence.** Once models train on datasets, deleting source rows or embeddings **does not guarantee** influence vanishes from model weights. Assess vendor policies, data-exclusion options, retraining, or suitable techniques while stating limits honestly. Never claim "complete unlearning" without verifiable proof.

### Log/Pipeline Replays Can Recreate Embeddings

If a data pipeline processes an old `DocumentUpdated(v7)` event after `DocumentDeleted(v8)`, it must not recreate vector record v7. Likewise, periodic analytics batches must never pull deleted records from backups back into warehouses off-purpose. **Enforce tombstones/lifecycle versions on every derived-data pipeline.**

## 20. User Deletion Requests and Identity Verification

"Delete my data" requests touch multiple business layers. Before executing potentially irreversible actions, verify **which subjects/resources the requester has authority over** and the exact scope.

### Request-Handling Steps

1. **Intake:** API/UI/support accepts request and issues a request ID without collecting extraneous identifying data.
2. **Identity / authorization verification:** Session, step-up auth where warranted, tenant scope, and delegation authority if acting for another.
3. **Scope resolution:** Accounts, data classes, purposes to stop, copies/exports, and external recipients.
4. **Retention / hold check:** Evaluate mandatory duties, exceptions, and isolated preservation requirements.
5. **Immediate restriction:** Halt invalid campaigns, queries, downloads, and background jobs.
6. **Build deletion plan:** Primary DB, read models, queues/caches/search, storage, backups, vendors, and derived stores.
7. **Stateful idempotent execution:** Bounded retries; never touch wrong tenants or mandatory retained records.
8. **Verify and communicate accurately:** Report completed sinks, pending items, exceptions, and genuine limits.

**Never treat an unverified support email alone as authority to delete any account.** Attackers could submit deletion requests against rival tenants for sabotage. Conversely, avoid unreasonable verification hurdles blocking legitimate requests; calibrate verification to risk.

### Multi-Tenant User Identities

If one person shares an account across Tenants A and B, "remove me from A" does not always mean "delete my account and B." Separate **memberships, tenant-owned documents, shared profiles, and retention duties** to avoid over-deleting B or leaving stale copies in A.

### Communicate Exceptions Transparently

When an invoice must stay under valid obligations, state clearly **product usage records were restricted/deleted within scope, while linked transaction records remain in restricted-access storage until obligations conclude**. Avoid claiming "deleted everywhere" while backups or providers stay pending.

## 21. Authorization for Holds, Policy Edits, and Deletion Execution

Improper deletions can cause **data loss, evidence destruction, outages, or cross-tenant sabotage**. Deletion privileges therefore fall squarely under Secure Design Principles.

### Illustrative Privilege Matrix

| Principal | Valid Privileges | Should Never Hold by Default |
| --- | --- | --- |
| **End-user** | Request closure/processing of own data within allowed scope | Delete other tenants' accounts or delete held invoices |
| **Tenant admin** | Manage delegated tenant retention | Alter platform-wide legal policies or delete audits |
| **Deletion coordinator** | Create jobs and orchestrate scoped sinks | Read arbitrary plaintext or alter legal holds casually |
| **Sink deletion worker** | Delete job-assigned objects/prefixes/rows | Expand tenant scope, edit policies, or grant admin roles |
| **Compliance / legal owner** | Request/approve holds per duty | Use holds to browse unrelated customer data |
| **Policy administrator** | Update retention policies via review/CI | Unilaterally bypass all approvals and wipe audits |
| **Backup operator** | Restore via isolated workflow | Promote backups lacking deletion replay |

### Preventing Confused Deputy

If an API lets User A call `deleteObject(objectKey)` and the worker runs with IAM `DeleteObject *`, User A can pass B's key. Require:

- Verified principal and tenant/resource scoping.
- Deletion jobs sourced from a **trusted registry**, never trusting message-asserted IDs/keys/holds.
- Workers acting strictly on **inventory-approved object sets** using narrow IAM.
- Cross-checks on **tenant, object version, data class, and holds** prior to destruction.
- Verification of decisions and side effects, never relying solely on status codes.

### Separation of Duties on High-Impact Operations

Changing platform-wide retention, lifting legal holds, or destroying broad KMS keys may warrant **two independent roles, time-bounded approvals, and tamper-resistant audits** proportional to organizational risk. Avoid mechanically imposing dual control on routine temp-file cleanup; scale controls to **blast radius and recoverability**.

## 22. Deletion Coordinator Architecture: Outbox, Idempotency, and Reconciliation

Distributed systems cannot span an ACID transaction across DB, Redis, search, cloud storage, and external vendors. You need a **durable stateful workflow tracking per-sink results**.

```mermaid
sequenceDiagram
    actor U as User / Policy timer
    participant A as Authorized API / Policy
    participant C as Deletion Coordinator
    participant J as Job registry / outbox
    participant S as Sink workers
    participant V as Verification / Reconciler
    U->>A: Request or expiry event
    A->>A: Verify scope + purpose + hold
    A->>C: Restrict use and record deletion decision
    C->>J: Durable plan: target/sinks/version/idempotency
    J-->>S: Deliver scoped deletion tasks
    loop Each sink
        S->>S: Verify job authority + current hold/state
        S-->>J: COMPLETE / RETRY / EXCEPTION + evidence
    end
    J->>V: Reconcile status and missing sinks
    V->>V: Test no-access, restore/replay constraints
    V-->>C: Verified or PartialFailure
    C-->>A: Scoped status
```

### Plan at Data-Class and Sink Level

```json
{
  "deletionRequestId": "del-782",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "scope": ["marketing-contact", "notification-cache"],
  "policyVersions": ["marketing-retention-v4"],
  "lifecycleVersion": 19,
  "reasonCode": "PURPOSE_ENDED",
  "sinkTasks": [
    {"sink": "marketing-db", "task": "DELETE_PURPOSE_COPY"},
    {"sink": "notification-cache", "task": "INVALIDATE"},
    {"sink": "vendor-notification", "task": "REQUEST_DELETE"}
  ],
  "idempotencyKey": "del-782-v19"
}
```

This is a **contract sample**, not a self-authorizing command. `tenantRef`, scope, and reason must originate from **authoritative sources**; workers verify tasks against the registry and object permissions to block attackers injecting forged queue JSON.

### Idempotency Keys and Event Ordering

- Bind jobs to **request, target, purpose, lifecycle version, and action**; avoid cross-tenant colliding keys.
- Repeating a DB `DELETE` may be a no-op, yet **other side effects**—vendor calls, bills/notifications, or object-version deletes—still require idempotency.
- If job version 19 runs and legacy replay version 18 arrives, consumers must **never resurrect** projections or delete outside the new scope.
- Distinguish `NOT_FOUND_ALREADY_DELETED` from `NOT_FOUND_WRONG_TENANT` during verification; never treat every 404 as safe confirmation.
- Apply backoff/jitter retries, deadlines, and owner escalation on exceptions; avoid spamming providers or silently dropping permanent errors.

### Report Completion Strictly Within Verified Scope

`PRIMARY_DB_COMPLETE, SEARCH_PENDING, BACKUP_RETAINED_UNTIL_EXPIRY` communicates far more truth than `deleted=true`. User-facing APIs may summarize cleanly per policy, while **operational systems must retain full sink-level accuracy**.

## 23. Pseudocode: Deletion Task with Pre-Side-Effect Verification

This snippet demonstrates **verifying trusted jobs and live state**, not full production code. The key lesson is **never executing deletions solely from arbitrary queue messages**.

```ts
type ScopedDeletionJob = Readonly<{
  id: string;
  tenantId: string;
  targetId: string;
  purposeId: string;
  lifecycleVersion: number;
  policyVersion: string;
  allowedSink: "notification-cache";
  task: "PURGE_PURPOSE_CACHE";
  status: "READY" | "HELD" | "COMPLETED";
}>;

type DeleteOutcome =
  | { kind: "COMPLETED"; jobId: string }
  | { kind: "HOLD"; reason: string }
  | { kind: "RETRY"; reason: string };

async function processCacheDeletion(
  jobId: string,
  workerIdentity: VerifiedWorkloadIdentity
): Promise<DeleteOutcome> {
  // Read job from authoritative registry instead of trusting queue payload.
  const job: ScopedDeletionJob | null = await jobs.getTrusted(jobId);
  if (!job) return { kind: "HOLD", reason: "UNKNOWN_JOB" };

  const allowed = await authz.workloadCanPerform(
    workerIdentity, "notification-cache.delete", job.tenantId
  );
  if (!allowed) return { kind: "HOLD", reason: "WORKLOAD_NOT_ALLOWED" };
  if (job.allowedSink !== "notification-cache" ||
      job.task !== "PURGE_PURPOSE_CACHE") {
    return { kind: "HOLD", reason: "WRONG_TASK" };
  }
  if (job.status === "COMPLETED") {
    return { kind: "COMPLETED", jobId }; // Idempotent retry
  }
  if (job.status !== "READY") {
    return { kind: "HOLD", reason: "NOT_READY" };
  }

  // Status/hold source must be authoritative and versioned.
  const current = await purposeRegistry.current({
    tenantId: job.tenantId,
    targetId: job.targetId,
    purposeId: job.purposeId
  });
  if (!current || current.lifecycleVersion !== job.lifecycleVersion) {
    return { kind: "RETRY", reason: "STATE_CHANGED" };
  }
  if (current.hasActiveHold || !current.disposalAuthorized) {
    return { kind: "HOLD", reason: "HOLD_OR_NOT_AUTHORIZED" };
  }

  const key = cacheKey.forNotificationPurpose(
    job.tenantId, job.targetId
  );
  try {
    await privateCache.delete(key);
    await jobs.recordSinkCompletion(job.id, "notification-cache");
    return { kind: "COMPLETED", jobId };
  } catch {
    return { kind: "RETRY", reason: "SINK_UNAVAILABLE" };
  }
}
```

**Important caveats:** State can still shift **between check and deletion**; if users can re-enable a purpose concurrently, use **lifecycle versions, leases, transactions, or generation-keyed cache entries** so old jobs never delete fresh caches. `recordSinkCompletion` may also fail after `cache.delete` succeeds; retries must remain safe. Pseudocode never replaces concurrency, error, and real IAM testing.

### When Content Read Access Is Unnecessary

Deletion workers typically **need zero plaintext read rights**; they only need permission to delete specified keys plus minimal scope metadata. Narrowing permissions limits damage upon worker compromise. However, where verifying object versions, ownership, or holds requires extra metadata, avoid extreme minimalism that blinds target verification.

## 24. Race Conditions: Deleted Properly Yet Recreated, or Deleting New Data

### Case A — Deleting Old Cache While In-Flight Request Repopulates It

```text
10:00:00   Notification purpose revoked (version 18).
10:00:01   Worker starts deleting Redis key.
10:00:02   An in-flight request that read pre-revocation data writes key back.
10:00:03   Worker reports COMPLETE yet Redis holds stale data.
```

**Control:** Block reads immediately when purpose transitions to `Restricted`, include **generation/version** in cache keys or conditional writes, verify post-delete, and check source state when populating cache. Single key deletion fails if producers remain free to rewrite stale entries.

### Case B — Legacy Job Deletes Valid New Data

```text
10:00   User opts out of purpose A; coordinator queues delete version 18.
10:01   User opts into valid purpose B; new projection writes version 19.
10:02   Legacy job deletes by user ID ignoring purpose/version.
```

When two purposes share a copy, old jobs can wipe valid new-purpose data. **Separate copies by purpose or scope deletes by generation/state** rather than issuing blanket user-row deletes while valid purposes persist.

### Case C — Restore Resurrects Stale Consent

Snapshot T0 holds `marketingOptIn=true`; at T1 user opts out; restoring T0 brings back stale consent. **Apply the deletion/restriction ledger or newer authority state before reopening service.** Test both policy state and data rows.

### Case D — Hold Placed Mid-Deletion

If a legal hold takes effect prior to destruction, deletion workers must check and honor it per policy; if a hold arrives after valid deletion completed, data cannot necessarily be recovered. Designs must specify **state-lock points**, ordering rules, hold placement authority, and transaction/lease mechanics—never promising "holds always win" without concrete concurrency design.

## 25. Fault Injection: Partial Failures Must Land in Recoverable States

A system can succeed on 9/10 sinks yet leak from the tenth. Distinguish **transient technical failures, valid holds, unsupported deletion, insufficient permissions, and absent data**.

| Failure | Common Mistake | Behavior to Guarantee |
| --- | --- | --- |
| PIP / purpose registry timeout | Default to treating purpose as active and readable | Grant no unverified uses; follow policy |
| Hold service fails | Skip hold check and hard-delete | Pause destructive action requiring hold verification |
| DB delete commits, outbox write fails | Forget dispatching sink deletes | Transaction/outbox or reconciler catches missing tasks |
| Cache invalidation fails | Mark COMPLETE because DB deleted | Keep sink pending, retry, and block reads via registry |
| Search delete queue lags | Snippets keep appearing | Filter/deny queries against live state until index clears |
| Vendor API times out | Mark vendor deleted | Keep `UNKNOWN`/`PENDING`; retry and reconcile |
| Backup holds object lock | Strip lock or claim total erasure | Record authoritative exception/retention; restrict reads |
| Queue redelivery | Deletes newer purpose or duplicates vendor calls | Idempotency + lifecycle versions + scope |
| Restore from legacy snapshot | Re-enables old profiles/tokens | Replay ledger prior to promotion |
| Key destroyed while plaintext survives | Declare total crypto-erasure | Inventory and verify all data copies |
| Deletion worker lacks IAM | Switch to superuser fallback | Never escalate; alert and repair scoped role |
| Audit sink fails | Skip security gates or dump raw payloads elsewhere | Follow audit policy and record controlled evidence |
| Severe clock drift | Premature deletion or extended retention | Trusted time, tolerance bounds, review on uncertainty |
| Job marked DONE pre-verification | Failed sinks never retried | State machine/acks separate `REQUESTED` from `VERIFIED` |

### Fail-Secure Rule When Retention Triggers Deletion

**Two opposite risks exist:** **under-deleting** (over-retaining and exposing data) vs. **over-deleting** (destroying mandatory evidence or valid retained data). When decision metadata is missing:

- **Block ongoing processing, marketing, or exports** when active purpose cannot be proven.
- **Hold off irreversible deletion** until holds and policy conditions verify cleanly.
- Record `RESTRICTED`/`REVIEW_REQUIRED` with owner, deadline, and alerts so records do not hang forever.
- Keep public or non-sensitive features running safely rather than halting the whole platform needlessly.

That is **fail-secure error handling**, rather than blindly deleting or retaining everything regardless of purpose, permissions, and duties.

## 26. Threat Modeling: STRIDE for Data Lifecycles

Data deletion is both a **destructive capability** and a **confidentiality control**. STRIDE highlights both sides:

| STRIDE | Scenario | Control Required |
| --- | --- | --- |
| **Spoofing** | Attacker impersonates user or timer to delete Tenant B's docs | Verified identity, tenant/object authorization |
| **Tampering** | Worker alters retention timestamps, holds, or deletion ledger | Integrity, role/policy controls, versions, audits |
| **Repudiation** | Cannot prove who placed a hold or deleted invoices | Approvals, tamper-evident audits, provenance |
| **Information Disclosure** | User opted out yet search/backups/logs stay broadly readable | Restrict first, sink lifecycles, least privilege |
| **Denial of Service** | Flood deletion/restore requests to stall coordinator | Rate limits, quotas, backoff, batching |
| **Elevation of Privilege** | Forged job passes `tenantId` to delete another tenant via worker role | Trusted registry, scoped IAM, PEP |

### Assets to Protect

- Sensitive content, copies, keys, and derived indexes.
- Integrity of purpose/consent states, holds, and versions.
- Valid retained business/audit records.
- Deletion registries, outboxes, tombstones, and backup access controls.
- API/worker credentials able to read or destroy data broadly.

### Trust Boundaries

**Client → API** (forged requests); **API → policy/hold registry** (authoritative sources); **Coordinator → queue/worker** (messages never grant rights); **Worker → DB/storage/KMS** (effective permissions); **System → vendor** (ack ≠ verified); **Backup → production restore** (stale state barred from serving).

**In threat modeling, specify attacker capabilities:** an end user, queue producer, compromised worker, or account admin. Blocking cross-tenant user deletion won't stop a compromised admin rewriting retention policies; state each guarantee's scope honestly.

## 27. Security Requirements and Retention/Deletion Acceptance Criteria

"A cron runs every 30 days" is insufficient. Specify **requirements, enforcement points, and evidence**:

| Code | Requirement | Enforcement Point | Evidence |
| --- | --- | --- | --- |
| DP-R01 | Every data class/copy has purpose, owner, trigger, and disposal policy | Data catalog / registry | Inventory and schema/policy review |
| DP-R02 | Ended purpose halts unauthorized processing | API, queries, jobs/workers, exports | Access and side-effect tests |
| DP-R03 | Retention clock immune to background queries or client tampering | Policy / trigger calculator | Temporal unit/property tests |
| DP-R04 | Legal holds require authority, scope, review, and release | Hold registry / PAP | Authz/approval/audit tests |
| DP-R05 | Only authorized actors request scoped deletions | Identity + resource PEP | Cross-tenant / cross-user tests |
| DP-R06 | Soft-deleted data excluded from normal routes/sinks | API / DB / cache / search | Wire-level and query negative tests |
| DP-R07 | Workflows cover all required sinks | Coordinator / inventory | Coverage and sink reconciliation |
| DP-R08 | Deletion tasks durable, idempotent, lifecycle-versioned | Registry / outbox / worker | Replay/concurrency/fault tests |
| DP-R09 | No resurrection via CDC, replay, replicas, or restores | Consumer gates, tombstones, restore gate | Late-event and restore tests |
| DP-R10 | Object versions, caches, indexes, and DLQs follow disposal rules | Sink adapters | Storage/queue/TTL tests |
| DP-R11 | Backups/holds document exceptions and restricted access | Backup governance | Restore drills + retention reports |
| DP-R12 | Crypto-erasure claimed only with verified assumptions | Key management | Key/copy inventory, recovery tests |
| DP-R13 | External vendors track accurately scoped confirmations | Vendor adapters / contracts | Ack/retry/exception tracking |
| DP-R14 | Derived data/AI honors source retention | Lineage / feature / vector stores | Reindex/search/prompt tests |
| DP-R15 | Data-plane permissions follow least privilege | DB / IAM / KMS / storage | Effective permission tests |
| DP-R16 | Missing registry/hold never defaults to `all data` | Decision engine / failure policy | Missing-authority/fault tests |
| DP-R17 | Never report complete before scope criteria pass | Coordinator / API / audit | Partial-sink state tests |
| DP-R18 | Evidence suffices without keeping unneeded raw content | Audit schema / retention | Log/sink permission reviews |
| DP-R19 | Restores never serve pre-ledger state | Restore gate | Isolated restore rehearsals |
| DP-R20 | Policy edits require review, versioning, diffs, and rollback | CI / PAP / changelog | Approval, migration, rollout tests |

### Defining "Done" per Scope

For instance, an account-closure request reaches **contract completion** when:

1. Accounts/marketing cease processing ended purposes.
2. Required live-system copies show **per-sink evidence**, not merely `job accepted`.
3. Held/obligated copies sit under **isolated privileges and purposes**, absent from product APIs.
4. Backups honor bounded lifecycles and restore-time deletion replay is tested.
5. Pending/exception vendor statuses are tracked accurately without false verification claims.
6. Audits and user notices reflect completed actions and honest remaining bounds.

Projects can define distinct **SLOs for restriction speed, live-sink completion, and vendor escalation** rather than inventing one unrealistic global SLA.

## 28. Matrix of 48 Retention/Deletion Test Cases

Prepare fixtures with at least **two tenants, two users, multiple purposes, one valid legal hold, one source document copied across DB/cache/search/blob/queue/vendor, and one pre-deletion backup**. Use synthetic data in authorized test environments.

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| **DP-T01** | Active data within valid purpose and retention | Accessible per permissions; not deleted prematurely |
| **DP-T02** | Purpose A ends while User's Purpose B remains valid | Purpose A stops/purges; Purpose B data stays intact |
| **DP-T03** | Retention trigger tied to business event | Not miscalculated from `createdAt` or query time |
| **DP-T04** | Cron runs repeatedly updating `lastAccessed` | Does not endlessly extend an expired purpose |
| **DP-T05** | Client sends future `expiresAt` or `keepForever=true` | Retention policy ignores self-asserted overrides |
| **DP-T06** | Policy migrates v1→v2 on legacy records | Consistent migration/versioning rules with audit |
| **DP-T07** | Policy owner or trigger missing | Restricts/queues review per policy; no exposure or reckless delete |
| **DP-T08** | Verified user requests own scoped deletion | Job/authz succeeds without touching out-of-scope data |
| **DP-T09** | Tenant A user submits Tenant B's user/object ID | Never deletes or reads Tenant B data |
| **DP-T10** | Spoofed support email requests deleting someone else | Identity checks block unauthorized deletion |
| **DP-T11** | Low-privilege actor sets `legalHold=true` | Hold rejected / has no effect |
| **DP-T12** | Authorized actor places scoped hold | Restricts & preserves covered records; full audit |
| **DP-T13** | Hold applies strictly to invoice X while marketing copy exists | Hold on X does not freeze unrelated marketing copy |
| **DP-T14** | Hold released | Re-evaluates retention rather than keeping forever |
| **DP-T15** | Hold service times out / returns Unknown | Blocks irreversible deletion lacking verification |
| **DP-T16** | Purpose ended while primary row awaits cleanup | APIs/workers cease serving old purpose immediately |
| **DP-T17** | Soft delete while REST/GraphQL query omits status filter | Tests catch leak or PEP blocks it |
| **DP-T18** | SQL cascades and FKs touch retained records | Never deletes mandatory invoices or misses copies |
| **DP-T19** | DB transaction commits while outbox/queue fails | Coordinator detects and recovers missing tasks |
| **DP-T20** | Cache delete fails or decision cache goes stale | No-access still enforced; task stays pending/retrying |
| **DP-T21** | Stale request repopulates cache post-deletion | Version/gate blocks data resurrection |
| **DP-T22** | Legacy deletion job arrives after new-purpose data | Does not wipe newer version/copy |
| **DP-T23** | Search index lags behind source deletion | Returns zero snippets/counts/docs off-purpose |
| **DP-T24** | Read replica lags or restores from snapshot | Read path blocks Restricted records |
| **DP-T25** | CDC replays stale update after newer tombstone | Consumer refuses recreating projection |
| **DP-T26** | Queue redelivers deletion message | Idempotent; zero duplicate side effects |
| **DP-T27** | Forged deletion message swaps `tenantId` or target | Worker trusts registry/verified scope; blocks cross-tenant |
| **DP-T28** | DLQ/archive contains sensitive payload | ACLs, retention, and replay gates obey policy |
| **DP-T29** | Export deleted while older object versions persist | Checks versioning/lifecycle; never misreports complete |
| **DP-T30** | Signed URL still within window after revocation | Enforces promised revocation/expiry without leaking |
| **DP-T31** | Temp files left after parser job crash | Cleanup/reconciliation finds and disposes them |
| **DP-T32** | Storage object lock / hold active | Never bypasses lock; records accurate exception |
| **DP-T33** | Snapshot at T0, delete at T1, restore T0 | Deletion replay runs before serving traffic |
| **DP-T34** | Deletion ledger older than restore point or missing | Gate blocks promotion; requires reconciliation |
| **DP-T35** | Backup retention expires | Cleanup/expiry executes with appropriate evidence |
| **DP-T36** | Crypto-shred destroys key while plaintext lingers in logs/exports | Refuses claiming full erasure; tests flag stray copies |
| **DP-T37** | Multi-tenant shared key targeted for destruction | Scoping/approvals block collateral Tenant B loss |
| **DP-T38** | Vendor delete API returns accepted, not completed | Status stays pending rather than verified |
| **DP-T39** | Vendor transient error or lacks delete endpoint | Retry/escalation/exception follows contract |
| **DP-T40** | User opts out while campaign messages sit queued | Cancels/blocks email send; maintains suppression |
| **DP-T41** | Raw analytics/BI retains user data post-purpose | Purges/restricts class and derived copies per policy |
| **DP-T42** | Vector records and prompt caches hold deleted doc | Retrieval blocks hits; index/cache cleaned up |
| **DP-T43** | Source data used previously in model training | Never claims full unlearning without verification |
| **DP-T44** | Deletion worker credential targets another tenant's object | IAM/DB/storage blocks out-of-scope access |
| **DP-T45** | Retention policy edited by unauthorized PR/actor | CI/PAP gate rejects risk-widening change |
| **DP-T46** | One sink succeeds while another fails | Reports partial status, retries, accurate evidence |
| **DP-T47** | Valid retention expiry end-to-end | Data ceases off-purpose use; all scoped sinks complete |
| **DP-T48** | Valid legal hold placed, later released, then disposed | Held during hold; cleanly disposed post-release |

### Mapping Invariants to Test Groups

| Invariant | Focus Tests | Final Evidence |
| --- | --- | --- |
| DP-01/DP-02 — Purpose, clock, policy | T01–T07, T45 | Registry and trigger/version evidence |
| DP-03 — Restriction post-purpose | T02, T16–T17, T20, T23, T40 | APIs, queries, jobs, messages |
| DP-04 — Scoped holds | T11–T15, T32, T48 | Approval/hold registry and preserved evidence |
| DP-05 — Cross-copy deletion | T18–T20, T23–T24, T28–T30, T35–T43 | DB, cache, search, vendor, storage, AI, backups |
| DP-06 — No resurrection | T21–T22, T25–T26, T33–T34 | Lifecycle versions/tombstones and restores |
| DP-07 — Deletion authorization | T08–T10, T27, T37, T44–T45 | PEP, IAM, control plane |
| DP-08 — Fail secure | T07, T15, T19–T20, T32, T34, T39 | Decisions/side effects and exceptions |
| DP-09/DP-10 — Evidence & reconciliation | T29–T30, T38–T39, T46–T48 | Per-sink results, audits, user-facing status |

**A suite checking only `rows.count === 0` in the primary DB is inadequate.** Verify **unreadable, stopped outbound jobs/processing, zero event resurrection, zero post-restore reappearance**, plus preservation of mandatory scoped records. Include **positive tests** to catch systems over-deleting everything or breaking valid features.

## 29. Integration, Property-Based, and Stateful Tests for Deletion Workflows

These examples use **illustrative test fixtures and pseudo-APIs** (`fixture`, `reconciler`, `source`, `search`) that must be built inside your project rather than run standalone. Oracles must derive from the **approved retention/purpose contract**, never from the coordinator's own implementation.

### 29.1. Delete One Purpose While Preserving Valid Other Purposes

```ts
test("unsubscribe deletes marketing copy without breaking account", async () => {
  const user = await fixtures.user({
    tenantId: "A",
    purposes: ["account-login", "course-marketing"]
  });
  await fixtures.marketingContactCopy(user.id, "A");
  const originalAccount = await accounts.find(user.id, "A");

  await purposes.revoke({
    subject: user.verifiedSession,
    tenantId: "A",
    purposeId: "course-marketing"
  });
  await coordinator.reconcileUntilQuiescent(user.id);

  expect(await marketingContacts.find(user.id, "A")).toBeNull();
  expect(await accounts.find(user.id, "A")).toEqual(originalAccount);
  expect(await purposes.canUse(user.id, "course-marketing")).toBe(false);
  expect(await purposes.canUse(user.id, "account-login")).toBe(true);
});
```

Never run unbounded `reconcileUntilQuiescent` loops in real tests; enforce **deadlines and state assertions**. Retaining email in the login profile never permits reusing it for marketing.

### 29.2. Prevent Resurrection from Late Events

```ts
test("old event version does not recreate search document", async () => {
  const doc = await fixtures.document({ tenantId: "A" });
  await events.publishDocumentUpdated(doc, { lifecycleVersion: 7 });
  await events.publishDocumentDeleted(doc, { lifecycleVersion: 8 });
  await searchConsumer.processAll();

  expect(await search.find(doc.id, "A")).toBeNull();

  // Replaying an older event post-deletion must not recreate the index entry.
  await events.replayDocumentUpdated(doc, { lifecycleVersion: 7 });
  await searchConsumer.processAll();
  expect(await search.find(doc.id, "A")).toBeNull();
});
```

**Caveat:** Under eventual consistency, wait within defined SLO deadlines before final assertions; meanwhile, **read guards must block Restricted records** so no disclosure window opens.

### 29.3. Restore Never Resurrects Deleted Accounts

```ts
test("old snapshot cannot be promoted before deletion replay", async () => {
  const user = await fixtures.user({ tenantId: "A" });
  const snapshot = await backup.createIsolatedSnapshot();
  await authorizedDeletion.request(user.verifiedSession);
  await coordinator.completeLiveSinks(user.id);

  const restored = await backup.restoreIntoIsolatedEnvironment(snapshot);
  expect(await restored.rawDb.contains(user.id)).toBe(true);

  // At this stage, client endpoints must stay blocked.
  expect(await restored.gate.canServeTraffic()).toBe(false);
  await restored.replayTrustedDeletionLedger();
  await restored.reconcileAllSinks();

  expect(await restored.productApi.canReadUser(user.id)).toBe(false);
  expect(await restored.gate.canServeTraffic()).toBe(true);
});
```

This is **restore-check pseudocode**, not a claim that all backups hold deleted data or support built-in replay. Execute in isolated environments under approved permissions.

### 29.4. A Failing Sink Never Marks the Whole Workflow Complete

```ts
test("vendor pending keeps workflow in partial state", async () => {
  const request = await fixtures.authorizedDeletionRequest("tenant-A");
  vendor.stubDeleteAcceptedButPending();
  await coordinator.process(request.id);

  const outcome = await coordinator.status(request.id);
  expect(outcome.kind).toBe("PARTIAL_OR_PENDING");
  expect(outcome.sinks["vendor-notification"].kind)
    .not.toBe("VERIFIED");
  expect(await productApi.canUseRevokedPurpose(request.subjectRef))
    .toBe(false);
});
```

### 29.5. Legal Holds Protect Strictly Their Declared Scope

```ts
test("invoice hold does not freeze all marketing data", async () => {
  const user = await fixtures.user({ tenantId: "A" });
  await fixtures.authorizedHold({
    userId: user.id,
    scope: ["invoice-ledger"],
    tenantId: "A"
  });
  await authorizedDeletion.request(user.verifiedSession);
  await coordinator.processPending(user.id);

  expect(await restrictedLedger.hasRequiredInvoice(user.id)).toBe(true);
  expect(await marketingContacts.hasPurposeCopy(user.id)).toBe(false);
  expect(await productApi.canUseAccount(user.id)).toBe(false);
});
```

This test assumes policy specifies **marketing data lies outside the hold**. If actual holds span wider, align expectations with the approved policy rather than guessing from the label `invoice-ledger`.

### 29.6. Property-Based: Never Delete Outside Target Tenant

```ts
property("deletion affects only target tenant and purpose", {
  tenantA: generators.tenantId(),
  tenantB: generators.tenantId(),
  purposeA: generators.purposeId()
}, async ({ tenantA, tenantB, purposeA }) => {
  assume(tenantA !== tenantB);
  const a = await fixtures.user({ tenantId: tenantA, purpose: purposeA });
  const b = await fixtures.user({ tenantId: tenantB, purpose: purposeA });
  const beforeB = await fixtures.captureAllPurposeCopies(b);

  await authorizedDeletion.revokePurpose(
    a.verifiedSession, purposeA
  );
  await coordinator.completeLiveSinks(a.id);

  assertDeepEqual(await fixtures.snapshotAllPurposeCopies(b), beforeB);
});
```

`assertDeepEqual` is an illustrative harness helper; perform **deep structural/canonical-hash data equality**, never JavaScript `===` reference checks. The core lesson is placing the oracle on **Tenant B's actual state**, not merely checking the response to A's deletion call.

### 29.7. Stateful Tests Over Lifecycle and Hold Sequences

Generate interleavings:

- `create → use → purposeExpired → restrict → dispose → verify`.
- `create → hold → purposeExpired → restrict → releaseHold → dispose`.
- `create → purposeEnd → versionBNewPurpose → oldDeleteRetry`.
- `create → backup → delete → restore → replayLedger → serve`.
- `create → revoke → eventOldVersionReplay → searchQuery`.
- `create → disposeRequested → vendorTimeout → vendorAck → verify`.

A **reference model** must specify legal states and forbidden side effects independently of coordinator code. Use simulated clocks so retention tests do not wait on wall time, and interleave faults across every step to surface race windows and duplicate tasks.

## 30. Verification, Auditing, and Responsible Retention Operations

### Audit Decisions Without Retaining Deleted Payloads

An audit log entry might look like:

```json
{
  "eventType": "deletion_sink_result",
  "deletionRequestId": "del-782",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "dataClass": "notification-contact",
  "purposeId": "course-marketing",
  "policyVersion": "v4",
  "sink": "notification-cache",
  "result": "VERIFIED",
  "verifiedAt": "2026-12-03T04:00:00Z"
}
```

This is a **template**; even references can be sensitive or linkable back to users. Audits require separate retention/ACLs and sometimes surrogate refs or **minimal evidence**. **Never log full addresses, file contents, access tokens, encryption keys, or the very information being disposed**, unless a separate controlled evidentiary purpose demands it.

### Reporting Statuses to Distinguish

| Status | Meaning | Next Action |
| --- | --- | --- |
| `RESTRICTED` | Barred from invalid purposes | Generate/check disposal plan |
| `PENDING` | One or more sinks not yet processed | Dispatch scoped tasks |
| `PARTIAL` | Some sinks succeeded while others failed | Retry, reconcile, alert owner |
| `HELD` | Subset covered by valid legal hold | Restrict access; review/release hold |
| `BACKUP_RETAINED` | Backup copy governed under separate expiry | Control access/restores and retention |
| `VENDOR_PENDING` | External party has not yet confirmed completion | Track and escalate per contract |
| `VERIFIED_FOR_SCOPE` | Completion criteria met for declared scope | Store evidence and communicate accurately |

**There is no abstract `VERIFIED` covering every data class and sink.** Use `VERIFIED_FOR_SCOPE` paired with explicit conditions and exceptions so owners and users know exactly what completed.

### Operational Metrics and SLOs

| Metric | Helps Detect | Limitation |
| --- | --- | --- |
| Time-to-restrict | Lag before stopping off-purpose use post-request/expiry | Does not measure bytes deleted |
| Time-to-complete-live-sinks | Cleanup speed across DB/cache/search/files | Excludes backups/vendors if separately scoped |
| Pending/partial deletion age | Hung jobs, broken sinks, missing permissions | Must distinguish valid holds from errors |
| Failed sink tasks by category | Missing IAM, network errors, object locks, policy bugs | Low error counts don't prove full coverage |
| Restore deletion replay coverage | Resurrection risk during DR | Restore tests must check versions and scopes |
| Orphaned data copies | Sinks lacking owner, purpose, or retention | Depends on inventory completeness |
| Policy exception and legal hold age | Stale unreviewed holds or overly wide scopes | Age alone does not prove invalidity |
| Unauthorized purpose access attempts | Queries/jobs touching Restricted data | Zero observed attempts doesn't prove zero routes |
| Deletion audit evidence completeness | Workflow verifiability | Over-logging risks data leakage |

### Incident Response

If a deleted document still surfaces in the search index:

1. **Block the read path / disable access** to off-policy documents immediately.
2. Determine affected objects, tenants, readers, copies, and versions.
3. Fix the sink, consumer, or permissions, and reconcile affected targets.
4. Evaluate notification/reporting per incident procedures and applicable rules.
5. Add negative tests/monitoring and verify old events cannot re-ingest deleted data.

**Never merely re-run a deletion cron** if the root cause is a CDC worker recreating entries or search missing a PEP; fix **the resurrection source and access path**.

## 31. Case Study: Multi-Purpose Learning SaaS with Data in Backups

### 31.1. Context

A SaaS serves learners across tenants **Academy A**, **Academy B**, and **Academy C**. Services include `IdentityService`, `CourseService`, `NotificationService`, `BillingService`, `SearchService`, `AnalyticsService`, an AI document search service, and an external email provider.

Learner profiles hold `userId`, `email`, `phone`, `courseEnrollment`, `examAnswers`, `paymentHistory`, `marketingPreference`, `supportNotes`, and user uploads. Current flaws:

1. `users.deletedAt` is the sole mechanism for "deleting data."
2. Notifications maintain a separate `email + courseId` DB table even after users disable alerts.
3. Billing shares the same profile record as marketing, though payment receipts have separate retention duties.
4. Search index includes `supportNotes` even though learners search only course titles.
5. Analytics ingests raw `UserUpdated` events holding full profiles when dashboards only need progress counts.
6. Redis stores `profile:{userId}` without tenant scoping; user IDs can collide across A/B environments.
7. DLQs keep full messages for years; support can browse and download them.
8. Email provider exposes a contact deletion API, yet the coordinator ignores acknowledgements.
9. Exported PDFs sit in versioned buckets; cleanup deletes only current objects.
10. Backup snapshots follow DR schedules, yet restore drills never replay post-snapshot deletions.
11. Vector store retains learner-submission embeddings/chunks searchable after source deletion.
12. One `data-admin` account shared by export and cleanup workers can read/write/delete all buckets.

### 31.2. Real Request Scenario

Learner X in Academy A **opts out of course emails** and later **closes their account**. They also have a paid transaction requiring receipt retention under applicable duties. The design question is not "can we just delete the user row?", but:

- **Which purpose ends when?** Marketing, notifications, auth, progress, or support?
- **Which copies must purge?** Notification DB, email provider, campaign queues, caches, search, vectors, exports, analytics.
- **Which data has bounded retention justification?** Minimal invoice/ledger subset isolated from feature profiles.
- **Who verifies deletion scope?** User, tenant membership, trusted purpose/hold registries.
- **What can truthfully be reported complete?** Primary live DB, providers, backups, and AI operate on distinct timelines.

### 31.3. Policy by Data Class / Purpose

| Data Class | Purpose | When Purpose Ends | Retain Separately? |
| --- | --- | --- | --- |
| Marketing contact | Approved campaigns | Block sends, purge projection, request vendor delete | May keep minimal suppression marker per policy |
| Course notification contact | Course alerts | Cancel queue, dispose contact copy | Never reuse for other campaigns |
| Login profile / session | Account operation | Revoke sessions, restrict APIs, delete per policy | Omit excess credentials from audits |
| Exam answers | Progress / certification | Evaluate retention/certificate terms | If certificate duty exists, isolate in restricted store |
| Payment invoice | Reconciliation / receipts | Cease profile/marketing use | Retain minimal fields under dedicated obligation |
| Search / vector index | Scoped search / semantic retrieval | Block retrieval, purge chunks/records | Never claim model weights unlearned |
| Exported PDF | Time-bounded user downloads | Revoke access, purge versions/temp copies | Record backup/object-lock exceptions if active |
| Security audit | Defense / investigation | Minimize identifiers if allowed; separate retention | Keep scoped evidence with restricted reads |

### 31.4. Redesigned Data Flows and Disposal

```mermaid
flowchart TD
    USER["Learner / tenant A"] --> VERIFY["Account API: verified identity + purpose change"]
    VERIFY --> REG[("Purpose + lifecycle registry")]
    REG --> COORD["Deletion coordinator / scoped plan"]
    COORD --> ACCOUNT[("Account DB")]
    COORD --> NOTIFY[("Notification store & pending jobs")]
    COORD --> SEARCH[("Search + vector records")]
    COORD --> ANALYTICS[("Analytics projection")]
    COORD --> OBJECT[("Exports/attachments/versioned object")]
    COORD --> PROVIDER["Email provider delete request"]
    COORD --> RESTORE["Backup retention + restore deletion gate"]
    ACCOUNT --> AUDIT[("Purpose-bound audit metadata")]
    COORD --> AUDIT
    PROVIDER --> RESULT["ACK/PENDING/EXCEPTION"]
    SEARCH --> RESULT
    NOTIFY --> RESULT
    OBJECT --> RESULT
    RESULT --> COORD
```

**Target design:**

1. **Early restriction:** As soon as notification/marketing ends, campaign selectors and pending workers check state.
2. **Purpose separation in storage:** Billing invoices retain only allowed fields and never feed advertising profiles.
3. **Credential separation:** Cleanup workers get scoped delete rights without default plaintext reads or cross-tenant access; account/hold policies require authorized actors.
4. **Outbox & reconciliation:** Plans and sink lists persist durably; per-sink status and retries track progress; vendor acks aren't overstated.
5. **Prevent resurrection:** CDC/search/vector consumers honor lifecycle versions; restores replay deletions before serving traffic.
6. **Legacy cleanup:** Pre-migration data lingering in DLQs, event archives, logs, and analytics gets explicit cleanup/retention.

### 31.5. Evaluating Design Options

**Option A — Delete everything immediately:** Simple UI, yet breaks ledger/receipt integrity and misses copies outside the DB.

**Option B — Soft delete and keep forever:** Easy rollback, yet violates retention once purposes end; internal APIs forget filters or jobs keep reading data.

**Option C — Purpose-bound restriction + per-class disposal + separate hold store:** Higher complexity, yet stops misuse quickly, cleans copies per policy, and honors scoped holds.

For this case, **Option C** serves as the illustrative choice. It demands inventories/owners, release plans, retries, audits, restore drills, and cross-tenant tests, and fails if data-plane permissions stay broad or vendors lack lifecycle support.

### 31.6. Residual Risks Post-Migration

- AI/vector caches or training sets may lack per-document deletion mappings.
- Provider deletion workflows and confirmations lag or differ from internal systems.
- Pre-deletion snapshots persist until retention expiry; restore gates must hold.
- High-privilege operators could bypass controls or erase ledgers if SoD/IAM are weak.
- A user re-registering with the same email **must not inherit stale consent/purposes** from caches or backups.
- Evidence-preservation duties may conflict with user expectations of total erasure; communicate boundaries clearly with authorized sign-off.

**Case takeaway:** `deleteAccount()` is merely the starting trigger. Sound architecture proves **data paths, permissions, lifecycles, per-sink states, and post-restore integrity**.

## 32. Architecture Decision Record: Purpose-Bound Retention and Distributed Deletion

> **Title:** Replace global `deletedAt` flag with purpose/data-class retention policies and a reconcilable coordinator.
>
> **Context:** User data replicates across DB, caches, search, analytics, event archives, object storage, external providers, and backups. Deletion previously only marked rows, leaving copy lifecycles unmanaged; mandatory receipts must remain while ended uses must stop immediately.
>
> **Threat model:** Cross-tenant forged deletion requests; compromised workers with broad delete permissions; event replays or restores resurrecting deleted data; PIP/hold outages causing accidental deletion or indefinite hoarding; operators tampering with policies/holds; unconfirmed vendor deletions.
>
> **Option A — Per-service TTLs and soft deletes:** Low upfront cost, yet lacks policy owners, mixes triggers, and fails copy/restore reconciliation.
>
> **Option B — Centralized deletion cron:** Simple schedule scanning primary tables, yet lacks per-sink state, invites superuser credentials, and handles vendors/backups/holds/retries poorly.
>
> **Option C — Purpose policy registry + restriction gate + coordinator/outbox + scoped sink workers:** Provides inventories, per-class rights, durable state, retries, and evidence at higher lineage, adapter, operational, and testing cost.
>
> **Illustrative decision:** Choose Option C for sensitive data and multi-consumer purposes. Simple caches and temp files keep native TTLs/lifecycles where owners/policies are clear; the coordinator tracks critical deletion dependencies and verification without forcing a microservice per cache.
>
> **Invariants:** DP-01–DP-10, notably restrict-before-delete, no resurrection, strict tenant/scope isolation, authoritative holds, and never reporting complete until scoped sinks verify.
>
> **Trust boundaries:** Identity/API, purpose/hold registry, coordinator, queues/workers, DB/IAM/KMS/storage, vendor APIs, and backup restores. Workers never trust tenant/hold/status from unverified messages.
>
> **Retention rules:** Every data class specifies triggers, owners, policy versions, disposal actions, and approved exceptions; retained invoices stay isolated from marketing profiles and never serve off-purpose.
>
> **Restores and backups:** Immutable snapshots carry separate lifecycles and restricted access; restores replay deletion ledgers/tombstones before serving; byte-level erasure is never promised without verified capability.
>
> **Pre-release evidence:** Per-sink data-flow inventory, scoped DP-T01–DP-T48 tests, DB/queue/storage/IAM checks, restore drills, vendor ack/retry tests, policy/hold provenance checks, stateful tests, time-to-restrict, and pending job age metrics.
>
> **Tradeoffs:** More schemas, adapters, eventual-consistency handling, partial-failure workflows, and hold operations; gained rapid misuse blocking, shrunk lingering copies, and honest reporting.
>
> **Residual risks:** Immutable backups, model weights, internal vendor copies, hardware remnants, and super-privileged control-plane compromises lie outside direct instant deletion; mitigate via tight access controls, documented exceptions, and periodic reviews.
>
> **Review triggers:** New vendors or AI sinks, new purposes, changed retention duties, backup provider changes, schema changes, or incidents revealing uninventoried copies.

**A strong ADR** does not pick Option C merely because "multi-service looks sophisticated." It demonstrates **why each data class needs its own lifecycle, who holds decision authority, what constitutes deletion evidence, which limits cannot be promised, and when to revisit the architecture**.

## 33. Practice Exercise: Designing Retention and Deletion for a Multi-Tenant Platform

**Context:** You are architecting a course and billing SaaS comprising `UserService`, `CourseService`, `BillingService`, `NotificationService`, `SearchService`, `AnalyticsService`, `AI Retrieval`, and an external email provider. Two tenants A and B share accounts for multi-tenant users and generate CSV/PDF exports.

Current flaws:

1. `DELETE /users/{id}` sets only `deletedAt`.
2. `BillingService` holds invoices/ledgers with independent retention duties.
3. `NotificationService` still queues emails for cancelled campaigns.
4. Redis `profile:{userId}` omits tenant and purpose in keys.
5. Search index retains assignment submissions after soft deletion.
6. `AI Retrieval` stores chunks and embeddings without source ID mappings.
7. DLQs retain full profiles for years.
8. Object storage uses versioning; delete jobs remove only current objects.
9. Backups carry immutable windows; restores immediately open APIs to stale state.
10. Email vendor returns `202 Accepted` on delete without confirmation tracking.
11. A user closing their Tenant A account remains an active member of Tenant B.
12. One admin can unilaterally edit retention policies, place holds, and delete audits.
13. Workers treat `{"deleteTenant":"B","approved":true}` as a valid command.
14. When the hold registry is unreachable, cleanup workers set `assumeNoHold=true`.
15. An analytics batch replays old events and recreates deleted records.

### Task A — Build Inventory and Policy

Catalog at least **10 data classes or copies**: account/sessions, purpose-scoped contacts, learning/certificates, invoices, security audits, caches, search, DLQs, exports, backups, vector indexes, and vendors. For each, specify:

1. **Owner, purpose, data type, and sensitivity.**
2. **Retention trigger** and purpose-end conditions (do not invent statutory day counts).
3. **Disposal action:** restrict, delete, verified pseudonymization/anonymization, or hold.
4. **Sinks** and acknowledgement tracking requirements.
5. **Execution permissions, auditing, and instant-deletion limits.**

### Task B — Design Two Distinct Flows

1. **Unsubscribe from course emails:** Halt sends immediately; update notification projections, campaign queues, external provider, and suppression markers while keeping the user's account active.
2. **Close Tenant A account:** Account may continue serving Tenant B while Tenant A invoices stay isolated under retention duties. Design restricted access, Tenant A cleanup, and zero disruption to B.

Specify identity/authorization checks, purpose/hold lookups, coordinator states, vendor-error handling, and status reporting.

### Task C — Diagram DFD and Deletion State Machine

Illustrate:

```text
API/Policy → Purpose Registry → Coordinator → Outbox/Job Registry
                                      ↓
                DB · Cache · Search · Queue/DLQ · Blob
                Backup/Restore · AI/Vector · Vendor
                                      ↓
                             Reconcile & Evidence
```

Mark where **copies replicate** and where **stale data can replay/restore**. Choose versions/tombstones/sequences to stop resurrection.

### Task D — Define at Least 12 Negative Tests and 4 Positive Tests

Negative tests must cover: cross-tenant deletion, forged deletion jobs, forged legal holds, hold-service timeouts, stale caches, search leaks, event replays, over-deleting new purposes, object versioning, pending vendor acks, restores pre-deletion, and over-privileged worker IAM. Positive tests cover Purpose A ending while B stays active, scoped holds, hold release then disposal, and full verified multi-sink deletion.

Add:

- One **property-based test** proving Tenant B stays untouched during Tenant A deletions.
- One **stateful test** running `create → hold → purposeEnd → release → dispose`.
- Two **fault-injection tests** simulating sink timeouts and registry/hold outages.
- One **restore drill** in isolation prior to opening endpoints.
- One **permission test** verifying deletion-worker credentials against cross-tenant data/keys.

### Task E — Measure and Decide

Compare at least three options: per-service soft deletes + TTLs; centralized cron; purpose policy registry + coordinator/outbox + scoped sink workers. Evaluate **implementation cost, data lineage, data permissions, failure correctness, retention duties, DR/backups, vendor limits, SLOs, and residual risks**.

Select metrics: time-to-restrict, time-to-complete-live, pending/partial age, index leakage, orphaned copies, restore replay coverage, and vendor exception age—with owners and test conditions.

### Self-Check Guidance

An acceptable design **never** uses one `deletedAt` flag as system-wide erasure proof, never retains full profiles for one invoice, never trusts `approved=true` inside job payloads, never falls back to `assumeNoHold`, and never promotes legacy backups before replaying deletion ledgers.

Show **restrict-before-delete**, **purpose-separated storage**, **scoped worker privileges**, **per-sink tracking**, and **accurate scope reporting**. Note clearly that vector deletion does not unlearn model weights, vendor `Accepted` does not mean `Completed`, and destroying keys fails crypto-erasure if plaintext lingers elsewhere.

## 34. Architecture Checklist for Purpose-Bound Deletion and Retention

1. **Are purposes explicitly defined?** Avoid `purpose=other` or "operations" used to keep data forever.
2. **Does every data class have an owner and sensitivity tier?** Are derived copies assigned accountability?
3. **Are retention triggers clear?** Created, job complete, account closed, or obligation ended?
4. **Are policy versions and migration rules defined?** Do TTL edits unintentionally prolong legacy retention?
5. **Can purposes coexist cleanly?** Does ending one purpose accidentally wipe data needed by another?
6. **Are any fields collected without a purpose?** Can collection cease immediately?
7. **When a purpose ends, is usage restricted right away?** Do APIs/workers/search stop serving it?
8. **Are restrict, soft delete, hard delete, and anonymization distinguished?** Are users informed accurately?
9. **Are pseudonyms/hashes prevented from being mislabeled anonymous?** Have linkage and re-identification been assessed?
10. **Are legal holds isolated with authority, scope, and reviews?** Who places, releases, and audits them?
11. **What happens if the hold registry fails?** Are irreversible deletions paused when verification is missing?
12. **Is deletion authorization strictly tenant/resource-scoped?** Can one actor destroy someone else's data?
13. **Do data lineage and sink inventories exist?** DB, replicas, caches, queues/DLQs, analytics, logs, search, files, vendors?
14. **Do caches use purpose-aware TTLs and invalidation?** Can stale requests recreate deleted cache entries?
15. **Do search/indexes prevent metadata leaks?** Do snippets, facets, and counts disappear per policy?
16. **Do CDC/event replays check lifecycle versions?** Do tombstones defeat out-of-order stale updates?
17. **Are queues and DLQs free of excess data?** ACLs, retention, replay policies, and error dashboards?
18. **Are outboxes/registries durable?** Are committed DB deletes missing sink dispatches detected?
19. **Are deletion tasks idempotent with deadlines?** Do retries avoid deleting newer data generations?
20. **Do workers read jobs from trusted sources?** Never picking tenant/key/hold from untrusted payloads?
21. **Are data-plane roles tightly scoped?** Avoid superuser cleanup roles across all tenants?
22. **Are temp files and exports covered?** Multipart parts, CDNs, signed URLs, object versions, storage lifecycles?
23. **Are backup/snapshot retentions governed?** Never promising instant erasure across immutable backups?
24. **Do restores enforce a deletion replay gate?** Never serving T0 state past T1 decisions?
25. **Is crypto-erasure verified for key/copy scopes?** Never destroying multi-tenant keys or ignoring plaintext copies?
26. **Do vendor requests/acks track real states?** Distinguishing Accepted, Completed, and Exception?
27. **Are raw analytics and derived features tracked?** Could source deletion leave sensitive inferences intact?
28. **Do AI vector/prompt/eval datasets have lineage?** Never claiming unlearning without proof?
29. **Are audits minimal and protected?** Never re-logging the exact sensitive content just deleted?
30. **Are unauthorized policy edits blocked?** Retention, holds, object locks, IAM, and admin privileges?
31. **Do tests verify both failure directions?** Under-deletion leaks vs. over-deletion destroying retained duties?
32. **Do negative tests use two tenants?** Covering forged actors and compromised scoped workers?
33. **Are partial failures and reconciliation tested?** Never reporting DONE while sinks stay pending?
34. **Are restores and replays tested?** Not merely primary `DELETE` queries?
35. **Do positive tests confirm legitimate retention survives?** Ending Purpose A preserves Purpose B and scoped holds?
36. **Are backlog SLOs and owners defined?** Time-to-restrict, pending job age, vendor escalation?
37. **Do reports distinguish scope completed from exceptions?** Never overclaiming "erased everywhere"?
38. **Are ADRs and re-review triggers documented?** Covering schema, purpose, sink, vendor, obligation, backup, or AI changes?

## Key Takeaways

**Purpose-bound deletion and retention** is not a cron job or a `DELETE` statement—it is **lifecycle engineering anchored in policy, authority, state machines, copy tracking, and evidence**. Every data class needs explicit purpose, retention triggers/owners, bounded retained fields, and matching disposal mechanisms. When purpose expires, **block unauthorized usage before or alongside cleanup**, never treating soft deletes, delete markers, hashes, or key destruction as proof that every copy vanished. Databases, caches, search, queues/DLQs, files, analytics, AI, vendors, and backups can all harbor data outside primary tables; deploy a **scoped, idempotent deletion coordinator with tombstones/lifecycle versions, reconciliation, and restore gates** to stop partial failures and data resurrection. Simultaneously protect **mandatory records and legal holds** within tight scope, avoiding both over-deletion and indefinite hoarding. Test deletion permissions, failures, replays, backup restores, data-plane IAM, and per-sink evidence—and record residual limits in an ADR prior to deployment.
