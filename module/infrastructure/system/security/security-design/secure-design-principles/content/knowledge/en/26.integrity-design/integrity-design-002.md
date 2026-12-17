# Preventing Unauthorized Data Modification

## Learning objectives

After this lesson, you can:

1. Distinguish **data integrity** from **confidentiality** and **availability**; identify unauthorized modification even when data is transmitted over TLS and encrypted at rest.
2. Specify **who is permitted to change which field, on which resource, in which state, and via which path**, from browser/API to workers, databases, replicas, and backups.
3. Design **security invariants**, state machines, object-level authorization, field allowlists, separation of duties, and trust-boundary controls to prevent mass assignment, BOLA/IDOR, cross-tenant writes, and workflow bypasses.
4. Apply **transactions, conditional updates, optimistic locking, unique constraints, database roles/RLS, audit, and transactional outboxes** instead of relying on an outer-layer permission check in place of write-point protection.
5. Distinguish **hash/checksum**, **HMAC**, **digital signatures**, **AEAD**, **TLS/mTLS**, and **tamper-evident logs**; choose detection mechanisms against active adversaries rather than random bit errors alone.
6. Design protection for records, messages, artifacts, configs, audit trails, and backups against tampering, substitution, replay, or rollback to previously valid stale data.
7. Verify failure modes such as policy timeouts, DB conflicts, revoke-vs-commit races, key exposure, broker redelivery, admin bypass, failover, and stale snapshots through tests observing **real side effects**.
8. Produce Architecture Decision Records (ADRs) and pre-deployment checklists aligned with **least privilege, secure defaults, defense in depth, and fail secure**.

## 1. What does "unauthorized data modification" specifically mean?

Data has **integrity** when its state reflects only changes **permitted** by the system's business rules, authority, and ordering. It means more than "the file isn't corrupt" or "the hash still matches."

Payment management SaaS examples:

- An employee in tenant A modifies the bank account number of a vendor in tenant B.
- A regular user sends `{"role": "admin"}` to a profile update API and a generic serializer persists that field verbatim.
- A worker holding database-owner credentials updates an invoice directly, bypassing two-person approval.
- An attacker replays a payment command **with a valid signature**, causing the transaction to be recorded a second time.
- An administrator with permission to edit audit files recomputes hashes across the entire log to cover their tracks.
- A previously valid old database snapshot is restored without checking the epoch, resurrecting revoked permissions.

What they share is that **system state is altered or accepted as valid** without valid authority at the time and context of execution.

> **Invariant:** No principal may alter a sensitive resource outside the **proven action, object, tenant, field, state, and authority**; every write path must enforce equivalent controls, and verification failures must never turn into PERMIT.

In the **Integrity design** chapter, protecting integrity is an architectural decision spanning multiple layers, not merely adding a `sha256()` call to a model.

### 1.1. Distinguishing the three security properties

| Property | Question | Violation example |
|---|---|---|
| **Confidentiality** | Who can view the data? | Reading another tenant's invoice |
| **Integrity** | Who can change the data, under what conditions? | Editing `payee_account` outside the workflow |
| **Availability** | Does the system continue serving on time? | Locking an entire table or stalling the queue |

A single incident can affect all three properties. For example, an attacker compromising DB-owner credentials can read profiles (confidentiality), alter balances (integrity), and drop tables (availability).

### 1.2. Distinguishing "bit-level" integrity from "business-level" integrity

A checksum detects whether a file's bytes changed due to transmission or storage faults. Yet if someone with write access alters the file and **recomputes the checksum**, a system comparing the new checksum to the new file will not detect tampering.

Similarly, a database remains consistent in data types, foreign keys, and transactions after an employee **changes the payment recipient outside the workflow**. Business integrity requires **authorization, workflow state, and trusted sources of truth**.

## 2. Key concepts

| Concept | Role in integrity | Limitation |
|---|---|---|
| **Authentication** | Identifies which actor/workload is requesting | Valid identity does not prove permission to edit an object |
| **Authorization** | Determines allowed action/resource/tenant | UI-only checks can be bypassed |
| **Field allowlist / DTO** | Accepts only client-editable fields | Does not replace state, version, or owner checks |
| **State machine** | Accepts only valid state transitions | A service with broad DB rights can still bypass it |
| **Database constraint** | Blocks certain invalid states and duplicates | Unaware of external consent, approval, or policies |
| **Transaction** | Groups updates into an atomic commit/rollback | Does not span external APIs without dedicated protocols |
| **Optimistic concurrency** | Detects updates based on stale versions | Does not solve permissions or cross-system double-spend |
| **HMAC** | Authenticates message integrity with shared secret | Both parties hold the key; no anti-replay without state |
| **Digital signature** | Verifies data was signed by an authorized private key | Does not prove the signer was **authorized** to sign this content |
| **AEAD** | Encryption authenticating associated data | Does not guarantee business authorization or anti-replay |
| **Tamper-evident log** | Detects record edits after anchoring a trusted digest | Does not block edit/delete if one actor controls both log and anchor |
| **Tamper-resistant / immutable storage** | Hardens against edits/deletions depending on architecture | Requires IAM, retention, legal hold, recovery, and real testing |
| **Idempotency** | Prevents duplicate side effects on retries of same operation | Does not prove the initial request was authorized |
| **Integrity provenance** | Identifies origin/version/process that produced data | A verified origin can still supply invalid business data |

**No single tool replaces all these layers.** Proper HMAC does not prevent a worker granted `UPDATE` on every table from breaking integrity via the DB.

## 3. Threat model: where can data be modified?

Consider a multi-tenant platform receiving payout-payee update requests and processing them via jobs.

```mermaid
flowchart LR
    B["Untrusted browser / API client"] --> G["Gateway / authentication"]
    G --> UC["Use case + object authorization"]
    UC --> IN[("Durable job / inbox")]
    IN --> W["Dedicated worker identity"]
    W --> DB[("Payment DB")]
    UC --> DB
    DB --> O[("Transactional outbox")]
    O --> P["Payment partner adapter"]
    UC --> A[("Audit / tamper-evident trail")]
    W --> A
    ADM["Admin / maintenance / migration"] -. "High-privilege path" .-> DB
    BK[("Backup / snapshot")] -. "Restore" .-> DB
```

Trust boundaries to control:

1. **Client → gateway:** JSON, headers, IDs, `tenant_id`, `approved=true`, `version` can all be tampered with. TLS does not make client payloads trustworthy.
2. **Gateway → use case:** principals must come from the authentication adapter; **object authorization** still must be checked in the application.
3. **Use case → database:** repository/DB roles must minimize privileges; enforce tenant, state, version, and field conditions at the write point.
4. **Use case → queue:** a message carrying `job_id` does not prove who approved it; the queue may redeliver or accept messages from another workload.
5. **Worker → database/partner:** workload identity does not equal business permission; requires job assignment, grants, state, and idempotency.
6. **Application → audit:** the actor performing a change must not be able to rewrite/edit history to cover tracks.
7. **Admin/maintenance → database:** scripts, migrations, and break-glass must not act as policy-free backdoors.
8. **Backup/snapshot → live system:** restoring old data can resurrect revoked permissions or states; requires version/epoch/reconciliation.

### 3.1. Who can the attacker be?

- An authenticated user with permissions on only a few objects.
- A tenant admin trying to modify data outside their tenant.
- A partner sending TLS-valid payloads with invalid content.
- A compromised workload or one with overly broad IAM/DB permissions.
- An insider with partial operational access.
- Someone obtaining old secrets, tokens, messages, snapshots, or build artifacts.
- A code bug, race condition, or accidental retry can also cause **consequences identical to an attack**.

### 3.2. Assets to protect

- Balances, payee accounts, payment states, transfer limits.
- Identity/roles/ACLs, policies, consent, and approval records.
- Invoices, vouchers, personal data, and data classifications.
- Job records, transaction ledgers, event streams, and outboxes.
- Audit logs, signing keys, trust stores, configs, and deployment artifacts.
- Backups, recovery data, replication watermarks, and sequences/epochs.

### 3.3. Defining trust levels for each source

| Source | What can be assumed? | What must not be assumed? |
|---|---|---|
| Browser or external API | Input requiring parsing/validation | Self-asserted user/tenant/role/approval is genuine |
| Trusted identity provider | Identity/claims after verifying issuer/audience | Actor is allowed to edit every resource |
| Internal queue | Message delivered by the broker | Business sender was authorized |
| Internal service | Workload identity after mTLS/STS | Allowed to act as DB owner or impersonate any user |
| Database | Stored data and constraints | Every row passed through the workflow if bypass paths exist |
| Audit log in same DB | Activity records | Cannot be altered by the same DB owner |
| Signed artifact | Verifiable signature/chain | Version wasn't downgraded or signer can issue arbitrary releases |
| Backup | Recoverable snapshot | Snapshot is latest and still authorized post-revocation |

## 4. Define security invariants before writing APIs

A **security invariant** is a rule that must hold across every access path, every state, and every designed failure mode.

Example payout approval workflow (`payout`):

| ID | Invariant | Enforcing party |
|---|---|---|
| I01 | A payout exists only within an authorized tenant | API, repository, DB scope |
| I02 | Only roles granted `payout:approve` may execute | PDP/PEP, DB permissions |
| I03 | Payout creator **cannot self-approve** the payout | Use case + conditional UPDATE |
| I04 | Only transition `PENDING_APPROVAL → APPROVED` | State machine + DB guard |
| I05 | Amount, currency, and payee cannot change during approval | Per-action DTOs, immutable columns/workflow |
| I06 | Updates use `expected_version`, never overwriting newer changes | Transaction / CAS |
| I07 | One operation ID never causes two approvals/disbursements | Unique constraint / inbox / partner idempotency |
| I08 | Emit success events **only after commit** or via durable outbox | Transaction / outbox |
| I09 | Audit records real actor, target, before/after state, and decision | Durable audit/trace |
| I10 | On mandatory PDP/DB/audit failure, never report false PERMIT/success | Fail secure |
| I11 | No worker/admin paths bypass standard policy | IAM/DB roles, SoD, maintenance policy |
| I12 | Cannot roll back to invalidated policy/grants undetected | Epoch/version + recovery |

### 4.1. Integrity must be defined per task

For example, `update_profile` may allow a user to edit `display_name` while forbidding edits to `tenant_id`, `account_status`, `mfa_enabled`, or `risk_score`.

A single HTTP `PATCH` may carry fields of differing sensitivity. Distinguish **self-managed fields** from **fields updatable only through a dedicated workflow**.

### 4.2. "Always valid" vs "valid only when authorized"

A database can enforce:

```sql
CHECK (amount_minor > 0)
```

to prevent negative amounts, yet it does not know which user may approve. Conversely, a PDP returning PERMIT does not prove currency, state, or amount is valid. **Business constraints and authorization are complementary lines of defense.**

## 5. Input validation and mass assignment: accept only allowed fields

### 5.1. JSON counter-example

```python
# COUNTER-EXAMPLE: client data can mutate any model attribute.
def patch_payout(request, payout, repository):
    for field, value in request.json.items():
        setattr(payout, field, value)
    repository.save(payout)
```

A user permitted to edit notes can send:

```json
{
  "description": "November service fee",
  "status": "APPROVED",
  "approved_by": "admin",
  "payee_bank_account": "attacker-controlled-account",
  "tenant_id": "another-tenant",
  "amount_minor": 99999999
}
```

Framework serializers, ORM `update(**payload)`, or mapping libraries can silently accept fields **absent from the UI**. Hiding buttons in the frontend does not protect the backend.

### 5.2. Task-oriented command design

Instead of `save_any_entity(payload)`, split use cases:

- `update_payout_description(actor, payout_id, description, expected_version)`
- `submit_payout(actor, payout_id, expected_version)`
- `approve_payout(actor, payout_id, expected_version)`
- `change_payee_account(actor, payout_id, account_ref, approval_ref, expected_version)`
- `cancel_payout(actor, payout_id, reason, expected_version)`

Each command has a distinct **field allowlist**, actor/tenant/resource scope, state transitions, and policy.

### 5.3. Parsed does not mean trusted

A JSON schema can confirm `status` is a valid enum, yet the user is still unauthorized to alter `status`. **Validation** checks format/range; **authorization** checks authority. Both are needed.

### 5.4. Data types and parser transformations

- Bound request size, nesting depth, and field count.
- Define duplicate JSON key handling; preferably reject ambiguous payloads on sensitive paths.
- Do not coerce `true`, `"true"`, and `1` into the same permission value unless specified by the protocol.
- Control Unicode normalization, decimals, and rounding in monetary values.
- Use integer minor units or exact numeric decimals—never floating point for financial amounts.
- Do not let the frontend decide actor, approver, `created_at`, or `policy_version`.
- Reject extra fields on sensitive contracts rather than silently persisting them.

## 6. Object-level authorization: preventing cross-object/cross-tenant edits

A request carrying a valid token:

```http
PATCH /api/invoices/inv-42
Authorization: Bearer <token>
Content-Type: application/json

{"description":"Paid"}
```

There is no guarantee `inv-42` belongs to the user's tenant or scope. If the backend only checks `user.is_authenticated`, an attacker can alter objects simply by swapping IDs.

### 6.1. Verify all five elements

**Subject + action + resource + tenant + context.**

| Element | Example | Trusted source |
|---|---|---|
| Subject | User `alice`, workload `billing-worker` | Authentication adapter |
| Action | `invoice:edit_description` | Server-side route/use case |
| Resource | Invoice `inv-42` and owner/ACL | Tenant-scoped resource repository |
| Tenant | `tenant-a` from session and resource | Identity/tenant authority + data |
| Context | Step-up, purpose, support grant, state/version | Policy/trusted state |

A client-supplied `tenant_id` is merely **input to verify**, never proof.

### 6.2. Role policies do not replace resource policies

An account with role `accountant` in tenant A may not edit tenant B's invoices simply because the role name matches. Even within tenant A, another person's payout may require separation of duties or additional approval.

A blanket policy `allow if role == accountant` is insufficient for sensitive objects.

### 6.3. When the resource does not yet exist

On creation, the system must verify permission **under which tenant/container to create** and valid initial values. Never let the client set `id`, `tenant_id`, `owner_id`, `approved_at`, or `is_system=true` when those fields must be server-determined.

### 6.4. Field-level integrity

Some fields are user-editable while others change only via authorized events:

| Field | Valid path | Path to reject |
|---|---|---|
| `display_name` | User updates via profile API | Worker bulk update from unauthorized input |
| `payee_account` | Approval workflow for bank detail changes | Generic PATCH profile/payout |
| `approved_by` | Server populates from verified principal on valid approval | Client self-asserted in JSON |
| `tenant_id` | Derived from tenant authority and resource mapping | User switches tenant to access data |
| `created_at` | Server/DB authority | Client backdates to bypass policy |
| `risk_classification` | Risk engine or authorized admin policy | User lowers classification |
| `role/permissions` | IAM workflow, SoD, audit | Generic profile update API |

## 7. State machine: preventing state skipping

A payout may have a state machine:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> SUBMITTED: maker submit
    SUBMITTED --> PENDING_APPROVAL: validate / risk checks
    PENDING_APPROVAL --> APPROVED: approver != maker
    PENDING_APPROVAL --> REJECTED: approver reject
    APPROVED --> DISPATCHED: authorized worker + idempotency
    DISPATCHED --> SETTLED: trusted settlement event
    DISPATCHED --> FAILED: trusted failure
    REJECTED --> [*]
    SETTLED --> [*]
    FAILED --> [*]
```

State transitions must bind to:

- Authorized **actor/workload** for the transition.
- **Preconditions**: current state, expected version, business rules.
- **Resource scope**: tenant, owner, payee, and amount limits.
- **Side effects**: audit/outbox writes, external commands, and reports.
- **Failure semantics**: if one step does not complete, does it remain in the prior state?

### 7.1. Do not let callers pick arbitrary target states

```python
# COUNTER-EXAMPLE:
repository.set_status(payout_id, request.json["status"])
```

One generic API handling submit, approve, settle, and cancel creates numerous bypass paths. Use transition-specific methods (`approve_pending_payout`, `mark_settled_from_verified_provider_event`) rather than `set_status_any`.

### 7.2. Side effects must match the transition

Do not issue a bank transfer while still `PENDING_APPROVAL`. Do not mark `SETTLED` merely because sending the command to the partner succeeded: the outcome may still be pending or unknown. Reconciliation, trusted-origin settlement events, and business idempotency are required.

## 8. TOCTOU: checked right, written wrong because state changed

**Time-of-check/time-of-use**: at check time, the condition held; at execution time, it changed.

Example:

1. Alice loads payout `P-7` with `status=PENDING_APPROVAL`, `version=8`.
2. Bob edits the payee account, incrementing version to 9.
3. Alice submits approve from her stale form.
4. A generic `save(payout)` overwrites version 9 or approves the new payee **that Alice never saw**.

Checking policy first and then writing unconditionally by ID can produce an action the approver never intended.

### 8.1. Optimistic concurrency

One way to preserve integrity is **compare-and-swap** on state/version:

```sql
UPDATE payouts
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    version = version + 1,
    approved_at = CURRENT_TIMESTAMP
WHERE id = :payout_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
RETURNING id, version;
```

- `:verified_actor_id`, `:verified_tenant_id` must come from server-side identity/policy.
- `expected_version` may start from the client, yet **must be verified against the current DB**, never treated as authorization.
- `status` and `created_by` enforce the state machine/SoD at the write point.
- Zero rows updated means **conflict, wrong scope, or changed state**; never drop predicates to force success.
- Details seen by the approver (amount/payee) must remain unchanged in the approved version, or re-approval must be required on change.

### 8.2. Separate business authorization from DB conditions

An SQL query cannot call a PDP when permissions rely on groups, risk policies, or external consent. The use case must decide the action with principal, tenant, payout, approval state, and policy. SQL provides **defense in depth** ensuring preconditions did not change between check and commit.

### 8.3. Transaction isolation is an architectural decision

Isolation levels trade off performance and anomalies differently. Workflows spanning multiple related records (balances, limits, two approvals) may require row locking, unique constraints, aggregate constraints, serializable transactions, or an appropriate ledger model. Do not rely on optimistic versioning of a **single row** to prove multi-row invariants.

### 8.4. Permissions revoked between check and commit

If a user loses permission after the PDP returns PERMIT but before commit, define the **revocation enforcement point**:

- For low-risk actions, admission-time authorization over a very short window may be acceptable per policy.
- For IAM grants, fund transfers, key changes, or highly sensitive data, grant/version checks at the transaction/commit boundary or tighter authority mechanisms may be required.

**Never call an unresolved race "protected" merely because an earlier UI/API checked permissions.**

## 9. Database integrity: constraints, roles, and RLS

The database is a critical enforcement point, yet only effective if the app/worker **lacks privileges to bypass all controls**.

### 9.1. Choose database constraints per invariant

Sample schema:

```sql
CREATE TABLE payouts (
    id TEXT PRIMARY KEY,
    tenant_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    amount_minor BIGINT NOT NULL CHECK (amount_minor > 0),
    currency CHAR(3) NOT NULL,
    payee_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN (
            'DRAFT', 'SUBMITTED', 'PENDING_APPROVAL',
            'APPROVED', 'DISPATCHED', 'SETTLED',
            'FAILED', 'REJECTED'
        )
    ),
    version BIGINT NOT NULL CHECK (version >= 1),
    approved_by TEXT,
    approved_at TIMESTAMPTZ,
    CHECK (
        (status IN ('APPROVED', 'DISPATCHED', 'SETTLED')
         AND approved_by IS NOT NULL)
        OR status NOT IN ('APPROVED', 'DISPATCHED', 'SETTLED')
    )
);
```

**Do not use this illustrative schema verbatim in production.** It cannot protect all state transitions, multi-currency rules, or SoD. `approved_by` could still be set by an app with broad write rights, so roles/transactions/workflows must enforce it.

### 9.2. Function-scoped roles

- Customer-facing APIs may access only required tables/columns.
- The payout approval service can call stored procedures or narrowly scoped statements.
- Settlement workers have no right to modify `approved_by`, `amount_minor`, or `payee_ref`.
- Reporting jobs read scoped projections without `UPDATE` on the ledger.
- Migration/restore roles are separate privileged operational paths requiring approval/JIT/audit.
- Never use DB owner or superuser as the default runtime account.

Least privilege provides defense when application code or JSON parsers are exploited.

### 9.3. PostgreSQL RLS and its limits

PostgreSQL Row-Level Security can restrict rows by tenant at the DB when configured properly. However, **owners, superusers, and roles with BYPASSRLS** have exceptions; stored functions/role switching, pool contexts, and migrations must also be reviewed. RLS **does not automatically understand full approval workflows**.

Conceptual pattern within a transaction:

```sql
BEGIN;
SET LOCAL app.tenant_id = :verified_tenant_id;

-- Statements execute under a database role with proper RLS.
UPDATE payouts
SET status = 'APPROVED'
WHERE id = :payout_id
  AND tenant_id = current_setting('app.tenant_id', true)
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version;

COMMIT;
```

Use tenant context only when **set from a verified principal** and the DB role cannot arbitrarily switch tenants to bypass policy. If callers can run `SET app.tenant_id` to another tenant unchecked by policy, the session variable ceases to be a trust boundary. In practice, verify roles, connection-pool set/reset behavior, application tenant authorization, and RLS exemptions.

### 9.4. Column-level integrity

Not every field should be editable by the same service. Use column privileges, stored procedures, views, and domain boundaries so a worker can only update `settlement_status` from verified events. A service holding blanket `UPDATE payouts` can break many application invariants if compromised.

### 9.5. Auditing direct SQL paths

Identify and test:

- Raw SQL/bulk updates bypassing ORM hooks/global filters.
- Admin consoles editing tables directly.
- Data migration/hotfix/recovery scripts.
- Stored procedures running with elevated definer privileges.
- Triggers, materialized views, replication consumers.
- Support tooling and debug endpoints.
- Bulk ORM `save()` after request deserialization.

**The most dangerous privilege paths are often the least reviewed**, not the primary HTTP routes.

## 10. Atomicity, outbox, and audit when one action produces multiple effects

Approving a payout may require:

1. Transitioning state in the DB.
2. Writing an audit record not arbitrarily modifiable.
3. Emitting an event for a worker to dispatch payment.
4. Sending a notification to the creator.

Counter-example:

```python
# COUNTER-EXAMPLE: dispatch transfer before saving DB.
partner.send_transfer(payout)
database.mark_approved(payout.id)  # Can fail.
```

If the partner processes the transfer and the DB rolls back, the system can execute an unapproved disbursement.

### 10.1. Transactional outbox

```mermaid
sequenceDiagram
    participant U as Authenticated User
    participant APP as Approval use case
    participant DB as DB transaction
    participant OUT as Outbox dispatcher
    participant W as Settlement worker
    participant EXT as Payment partner
    U->>APP: Approve payout P-7 (expected version)
    APP->>APP: Authn + authz + SoD + business rules
    APP->>DB: Conditional state update + audit + outbox
    alt Update/invariants satisfied
        DB-->>APP: COMMIT success
        APP-->>U: APPROVED (not yet transferred)
        OUT->>DB: Claim pending outbox event
        OUT->>W: Deliver event (may duplicate)
        W->>W: Verify job identity/scope/idempotency
        W->>EXT: Transfer with business idempotency key
        EXT-->>W: Outcome / pending / unknown
    else Conflict / dependency failure
        DB-->>APP: ROLLBACK or conflict
        APP-->>U: Do not report approval success
    end
```

A DB transaction **does not span** remote payment APIs. An outbox persists event intent alongside business state; downstream consumers may still receive duplicate events and must enforce idempotency.

### 10.2. Do not log successful audit before commit

If an "approved" audit entry is emitted first and the DB rolls back, the audit lies about the outcome. If the DB commits and the process crashes before logging, **mandatory audit evidence can be lost**. For sensitive operations, choose a mechanism such as:

- Writing audit/outbox records within the same transaction as the state change.
- Sending audit to a durable sink with receipts and reviewed failure handling.
- Correlating intent, committed state, and external outcome.

Never claim **every audit must share one DB transaction** if distributed architecture precludes it; the invariant is **never mark success until essential audit obligations are secured**.

### 10.3. Audit and business state are distinct

`APPROVED` is the approval outcome; `DISPATCHED` means the command was sent; `SETTLED` means the authoritative partner/system confirmed settlement. Do not collapse all three into a single `success=true`; doing so masks retries and replayed events.

## 11. Idempotency, replay, and duplicate modifications

A message with a valid HMAC can be replayed. An HTTP request with a valid token can be retried after a timeout. **Integrity** requires that repeating the same operation does not create unintended state.

### 11.1. IDs to distinguish

| ID | Identifies | What to protect |
|---|---|---|
| Request ID | One HTTP delivery/trace | Logging/correlation, does not prevent double payment |
| Idempotency key | One logical actor/tenant operation | Reject key reuse with different payload; retention/uniqueness |
| Event ID | One event emitted by producer | Durable inbox preventing reprocessing |
| Transaction/payment ID | Business monetary movement | Unique constraint/ledger, no duplicate settlement |
| Job ID | One issued async task | Job lease/assignment and retries |
| Nonce | One authenticated delivery | Atomic scoped anti-replay ledger |
| Version/epoch | Verified state/order | Prevents rollback/stale transitions |

Do not change event IDs when a signer rotates keys and thereby treat the same payment as a new event. Likewise, attaching a new `request_id` per retry does not replace a **stable business idempotency key**.

### 11.2. Durable inbox and unique constraints

A design can use:

```sql
CREATE TABLE inbound_events (
    trusted_sender TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    event_id TEXT NOT NULL,
    payload_digest TEXT NOT NULL,
    status TEXT NOT NULL,
    result_ref TEXT,
    PRIMARY KEY (trusted_sender, tenant_id, event_id)
);
```

- `trusted_sender` must be verified via signature/identity, not a client-asserted string.
- Same event ID with **different digest** → conflict requiring audit, not treated as a normal retry.
- Same event ID already `COMPLETED` → return prior outcome/ACK appropriately without re-executing.
- Same event ID currently processing → lease/claim protocol, no parallel execution.
- Crashes before and after commit must be tested explicitly.

### 11.3. Scoped exactly-once

A broker or database may offer guarantees **within its own boundary**, yet that does not automatically make external APIs, emails, or payments execute once. Enforce idempotency at side-effect points, state machines, and reconciliation.

### 11.4. Replaying an old previously valid state

A `grant-role(user=alice, role=admin)` command validly signed last month must not execute again after the role was revoked. The signature protects the authenticity of the original command, not its continued validity today.

For config/policy/identity state, include `sequence`, `epoch`, policy version, or current authorization to prevent **rollback/replay of previously valid state**.

## 12. Hash, HMAC, digital signatures, and AEAD: use for the right purpose

| Mechanism | Secret needed? | What does it prove? | What does it not prove? |
|---|---|---|---|
| Checksum/CRC | No | Detects many accidental errors in transit/storage | Protection against active tampering |
| SHA-256 hash | No | Two byte sequences share a digest; matches when digest is trusted | Who created the bytes; that attacker couldn't recompute hash |
| HMAC-SHA-256 | Shared secret | Integrity/authenticity among parties holding the same secret | Which of the two created the message, business authorization, freshness |
| Digital signature | Private key at signer, trusted public key at verifier | Signature created by valid key over exact/canonical bytes | Signer is authorized to issue any policy/action, anti-replay |
| AEAD | Encryption/auth key, proper nonce | Confidentiality and integrity of ciphertext/AAD per algorithm | Data wasn't replayed, actor is allowed to update DB |
| TLS/mTLS | Session keys, appropriate identity certs | Protects connection/peer per hop | Integrity of business state after TLS termination |
| Authenticated log chain | Hash/signature/key + out-of-scope anchor | Detects history edits if verifier holds trusted anchor | Prevents log deletion or guarantees every event was recorded |

### 12.1. Why a file hash alone fails against deliberate tampering

```text
file.csv        = tampered data copy
file.sha256     = SHA-256 recomputed by the same attacker
```

The verifier sees matching hashes yet lacks knowledge of where the **authorized manifest/hash** came from. A digest is strong evidence only when **the digest or manifest travels over a separate integrity/trust channel** (digital signature, HMAC, signed release manifest, owner-only metadata store, etc.).

### 12.2. What does HMAC add over a plain hash?

HMAC uses a shared secret key. If an attacker alters the payload without knowing the key, they cannot forge a valid MAC for the new payload. However:

- Anyone holding the HMAC secret can produce valid MACs.
- Scope keys by **sender, purpose, and environment**.
- A valid HMAC does not prove the action is still permitted or the message wasn't replayed.
- Key rotation/revocation must account for previously signed message copies.

### 12.3. Digital signatures and trust anchors

Software updates may deliver packages signed by a release service's private key. Clients must know the **public key/trust anchor** from a pre-verified source and verify signer, release channel, and version.

If an attacker can replace **both the artifact and the trust store**, artifact signatures are no longer a sufficient defense. Protecting trust anchor modification rights is part of integrity design.

### 12.4. AEAD and encryption

AEAD detects tampered ciphertext/tags when key/nonce/AAD are used properly; yet the application can still decrypt and accept **stale valid ciphertexts** repeatedly. Ordered/versioned data still needs application-layer anti-replay/anti-rollback.

**Do not roll your own crypto scheme.** Use trusted libraries/protocols, and design key custody, purpose, nonce lifecycle, issuer policy, and error handling clearly.

## 13. Protecting inter-service messages

A worker receives a message:

```json
{
  "sender": "billing-api",
  "tenant_id": "tenant-a",
  "job_id": "job-17",
  "payout_id": "p-7",
  "approved": true,
  "amount_minor": 250000
}
```

Even over an "internal" queue, `approved=true` is insufficient to disburse funds. The message could be published by another workload, redelivered, altered by a broker-privileged actor, or persist after grant revocation.

### 13.1. Alternative design

- Messages carry **job ID and minimal routing metadata**, not root credentials or self-asserted approvals.
- Workers have dedicated workload identities allowed to consume only assigned queues/job types.
- Workers look up **authoritative job records**, state, tenant, payout/resource, signer/grant/version.
- Check business policy at execution time when required.
- Use only scoped partner capabilities/credentials issued by an authoritative adapter.
- Use leases/idempotency/unique constraints; never emit duplicate effects.
- Audit real actor, approver, workload, and job/transaction ID.

### 13.2. When message signing is needed

Partner or control-plane messages may require signatures/HMAC over:

- Issuer/sender and target audience.
- Tenant, action, resource/job ID, purpose.
- Canonical method/path or event type.
- Body digest computed from actual bytes.
- `issued_at`, expiry, nonce/event ID/sequence.
- Key ID resolved against a **trusted registry**.

**Never sign only the body while letting an attacker swap tenant/action in headers.** Never fetch a public key from a message-supplied URL to serve as a trust anchor.

### 13.3. Canonicalization

Signatures require defining the **exact bytes to sign**. JSON can vary in key order, duplicate keys, encoding, Unicode, numbers, and whitespace. A signer signing raw bytes while a verifier parses and re-serializes differently can cause signature errors or verify one payload while processing **another**.

Use controlled canonicalization protocols, strict parsers, byte limits, and tests for JSON/header ambiguity. For sensitive data, reject duplicate keys or ambiguous inputs per contract.

### 13.4. Do not turn signature verification into PERMIT

A valid signature proves origin and bytes for a key; it **does not self-prove action permission**. An operator authorized to emit "report ready" events is not automatically permitted to emit "payout settled" or "grant admin role."

## 14. Fail secure: when integrity cannot be proven

| Failure situation | Dangerous reaction | Safe reaction |
|---|---|---|
| PDP timeout | `except: approve()` | Do not perform sensitive state transitions |
| DB version mismatch | Drop version check and retry update | Conflict/reload/re-approve as needed |
| Invalid webhook signature | Trust because source IP is allowlisted | Reject and audit metadata |
| HMAC key service error | Accept unsigned messages "temporarily" | Halt/defer, produce no side effects |
| Mandatory audit fails to write | Commit and report success, losing trail | Durable audit in transaction or policy failure |
| Outbox dispatcher error | Call external API directly uncontrolled | Idempotent retry from durable outbox |
| Redis/inbox failure | Treat event as unseen | Do not allow double processing; use proven authority |
| RLS/DB tenant scope error | Switch to DB owner | Do not bypass; restore dependency |
| Partner timeout after transfer | Resend command without key | Outcome unknown → query/reconcile/idempotency |
| Old snapshot restored | Accept stale grants/epochs | Check integrity/epoch, recover per policy |
| Invalid build signature | Deploy because checksum matches | Reject/rollback to verified artifact |
| Suspected root key compromise | Continue trusting signatures from old key | Rotate/revoke/recover trust anchor, audit scope |
| 403 returned after DB write | Inspect HTTP status only and assume safe | Fail test because side effect occurred |

**Absence of PERMIT or integrity proof is never a reason to broaden privileges.** A system may continue serving low-risk/public reads per policy, but must not perform financial, IAM, or administrative mutations when authority cannot be proven.

## 15. Tamper-evident audit: detecting history edits, not just logging

A financial system might log:

```text
2026-12-03T09:00Z actor=agent-7 action=payout:approve id=p-7
```

Yet if the same DB credential can modify both the payout table and the audit table, an attacker can **alter the payout and delete the log row**. An audit record sitting beside the data does not protect itself against the same failure domain.

### 15.1. Distinguishing three requirements

1. **Audit completeness:** are mandatory events recorded? Are events lost on service crash?
2. **Audit immutability/tamper resistance:** can operators delete, edit, or shorten retention?
3. **Tamper evidence:** if modified, can an independent verifier detect it?

A hash chain **primarily addresses tamper detection**; it does not prevent deleting files, recomputing the whole chain, or omitting events upfront.

### 15.2. Hash chain with a trusted anchor

With events serialized in a **single canonical format**, one can build:

```text
H0 = trusted_genesis_digest
Hi = SHA256(domain_tag || sequence_i || H(i-1) || canonical(event_i))
```

- `sequence_i` increases monotonically and binds to stream/tenant.
- `domain_tag` separates purposes, preventing cross-protocol digest confusion.
- `H(i-1)` links each event to prior history.
- `event_i` is properly canonicalized, preventing JSON/parser ambiguity.
- A **periodic head digest** must be signed or anchored outside the modification privileges of actors operating the primary system.

```mermaid
flowchart LR
    G["Genesis H0"] --> E1["Event 1 / H1"]
    E1 --> E2["Event 2 / H2"]
    E2 --> E3["Event 3 / H3"]
    E3 --> E4["Event 4 / H4"]
    E4 --> AN[("Independent signed anchor / WORM")]
    AUD["Independent verifier"] -->|"Compare head + sequence + completeness"| AN
```

**If an attacker can edit every event, recompute every digest, and replace the anchor**, the verifier cannot detect it. Hence the anchor/signing key must have isolated IAM and failure domains.

### 15.3. Truncation detection

A plain hash chain does not stop an attacker from **deleting all trailing events** and presenting a valid prefix. An **expected latest sequence/head** from an independent system, epoch-signed checkpoints, ingestion-gap monitoring, or restricted-delete append-only storage is needed.

### 15.4. Merkle trees and signed checkpoints

At high event volumes, a Merkle tree can prove inclusion of a record under a signed root/checkpoint. Yet root signatures also require issuer authority, versions, timestamp/provenance, and checkpoint continuity to detect **full log replacement or history rollback**.

### 15.5. Audit operations

- Audit sinks use dedicated workload identities and write-only/append-only rights where supported.
- Actors executing operations lack permission to delete or alter retention on related audit records.
- Audit data minimizes PII/secrets: actor, action, object, tenant, decision, result, version, correlation suffice for traceability.
- Periodic checks from an independent verifier cover **both chain integrity and event coverage**.
- Classify audit sink outages as incidents; never mark `SUCCESS` when mandatory audit obligations lack durable proof.
- Prevent operators from backdating/tampering with clocks to misorder audit trails.

## 16. Backups, restores, replication: integrity isn't just on the primary

An encrypted copy can still contain **stale, tampered, or missing events**.

### 16.1. Snapshot rollback risks

Suppose at 10:00 user `bob` has admin rights revoked and the policy epoch increments from 101 to 102. A 09:00 backup holds epoch 101. If restored and the system accepts the old epoch, Bob can regain **previously valid privileges**.

Requirements:

- Separate data backups from **current authorization authority/epoch**.
- Define an authoritative version source outside backups that can be rolled back.
- Verify backup manifests/digests/signatures from a trusted source.
- Reconcile transaction sequences, CDC offsets, audit checkpoints, and post-snapshot business events.
- Restore into an **isolated recovery environment** before shifting traffic.
- Never allow snapshot restores to re-enable old DB owners, root keys, or security flags unreviewed.

### 16.2. Backup integrity and delete permissions

| Control | Purpose | Notes |
|---|---|---|
| Encrypted backup | Protects copy confidentiality | Encryption does not prove the snapshot is latest |
| Signed manifest/hash from independent source | Detects byte modification | Loses value if attacker can re-sign |
| Versioning/Object Lock/WORM | Reduces unauthorized delete/overwrite | IAM, retention, bypass privileges must be tested |
| Separate backup vs restore roles | Reduces blast radius | App runtime must never delete both primary and backup |
| Offline/immutable copy | Resists ransomware or admin compromise | Needs update processes and recoverability testing |
| Restore rehearsal | Proves actual recoverability | Test RBAC/epoch/audit post-restore |
| Monotonic checkpoint | Detects state rollback | Checkpoints need independent authority |

### 16.3. Replication does not fix corrupted data

If the app writes an unauthorized update on the primary, replication **propagates that error rapidly**. Multi-AZ/replicas improve availability, not business integrity. Versions/history, audit, constraints, and verified recovery workflows remain necessary.

### 16.4. Split-brain scenarios

Two leaders can both accept non-idempotent commands during a network partition. For money and IAM rights, enforce **single-writer/consensus/quorum or authoritative uniqueness** within the business scope rather than hoping eventual consistency merges state validly.

## 17. Configs, builds, and data pipelines also need integrity protection

### 17.1. Signed releases do not replace release authorization

An artifact with a valid CI/CD signature is not safe if:

- A low-privilege pipeline shares the same signing key as the release pipeline.
- An attacker alters `deployment_manifest` while the signature covers only the binary.
- Registry tag `latest` points to another artifact because the digest isn't pinned.
- A revoked old release is redeployed.
- The build ran on a compromised runner and signed malicious output.

Design requires **provenance**, artifact digests, issuer purpose, signer IAM, approvals, artifact identity/target environment, and anti-rollback where applicable.

### 17.2. Verification path on deploy

```mermaid
flowchart LR
    SRC["Reviewed source"] --> CI["Scoped build identity"]
    CI --> ART["Artifact digest + provenance"]
    ART --> SIGN["Signing service per release policy"]
    SIGN --> REG[("Restricted-access registry")]
    REG --> DEP["Deployment verifier"]
    DEP --> RULE{"Signature + issuer + digest + environment + version?"}
    RULE -- "No" --> REJ["Reject deployment"]
    RULE -- "Yes" --> RUN["Controlled deploy identity"]
    RUN --> MON["Runtime config/drift monitoring"]
```

Do not check checksums supplied only by an untrusted registry. The verifier needs independent trusted anchors/policies and must never disable signature verification on error.

### 17.3. Data pipelines: ETL and CDC

External data ingestion must distinguish:

- **Authenticated data source:** which partner/file source/service?
- **Structurally validated data:** schema, encoding, size, fields/currency.
- **Authorized to update:** which records/tenants may this source modify?
- **Sequence/version:** could an older batch overwrite newer data?
- **Completeness:** were events lost, replayed, or out of order?
- **Evidence:** raw artifact digest, ingest job ID, parser version, business decision, and audit.

A CSV file with a valid partner HMAC still cannot alter the admin role table if its signing purpose is strictly payment reconciliation.

### 17.4. Configuration drift

When an operator alters runtime config outside the IaC/review path, source code remains clean while production diverges. Monitor changes to IAM, DB roles, webhook secret mappings, feature flags, and security policies. Config recovery paths should restore **approved desired state** rather than blindly keeping the "last saved state."

## 18. Keys, credentials, and operational permissions affect integrity

An HMAC-signed message cannot prevent tampering if every worker can read the secret and forge valid messages.

### 18.1. Keys/secrets must have owners and purposes

| Key/credential | Authorized principal/path | Scope not to open |
|---|---|---|
| Payment webhook HMAC key | Specific verifier/sender | Must not sign IAM commands |
| CI release signing key | Signer verifying release approval | Dev workers must not sign production releases |
| Database writer role | Specific API with bounded grants/columns | Never owner/superuser across all layers |
| KMS Decrypt key | Authorized workload and object/purpose | Never decrypt across all tenants |
| Audit checkpoint signing key | Independently controlled audit integrity service | Actors mutating payouts lack Sign permission |
| Backup restore identity | Reviewed JIT recovery workflow | Runtime app cannot self-restore/drop databases |
| Partner API credential | Authorized adapter with scope | Never bundle into queues/common packages |

### 18.2. KMS/HSM does not replace policy

An unexportable private key inside an HSM can still suffer **signing abuse** if a workload is permitted to call `Sign` arbitrarily. Enforce purpose, signer request checks, approvals, allowed keys, audience, and audit. For high-risk commands, expose business operations like `sign_approved_release_manifest(...)`, not generic `sign_anything(bytes)` to all clients.

### 18.3. Rotating keys must not reset history

- Rotating HMAC key A→B must not turn the same event ID into a new event.
- Rotating release signing keys must not re-trust a revoked artifact.
- Revoking DB/IAM credentials must respect propagation SLAs across pooled sessions, jobs, workers, and replicas.
- New keys must be distributed across verified trust boundaries, never via untrusted messages.

### 18.4. Break-glass workflows

Emergencies may require direct data intervention. This must be a **workflow with personal identity, justification, proper approval, TTL/JIT, scope, audit, and post-review**, not a permanent `FORCE_UPDATE=true` backdoor or shared `db_owner`.

## 19. Security contract for payout approval

Before writing code, define the contract:

| Component | Requirement |
|---|---|
| **Operation** | `payout:approve` on exact `payout_id` |
| **Caller** | Verified principal, tenant, and valid session/step-up |
| **Resource** | Real payout from scoped repository, with amount, payee, maker, status, version |
| **Policy** | PDP returns explicit PERMIT; actor has approver rights in tenant and is not maker |
| **State** | `PENDING_APPROVAL` only; amount/payee/tenant immutable during approval |
| **Concurrency** | `expected_version` and snapshot verified inside DB transaction |
| **Side effect** | Atomic state/approver update + audit + outbox |
| **External effect** | Post-commit worker, separate idempotency/settlement reconciliation |
| **Failure** | DENY, UNKNOWN, dependency failure, state conflict never yield success |
| **Audit** | Real actor, payout, tenant, version, policy, operation ID, and outcome |
| **Privileges** | Minimal API/worker roles; no owner bypass paths |
| **Rollback/recovery** | No resurrection of stale grants, no duplicate external transfers |

### 19.1. Path of a valid PERMIT

```mermaid
flowchart TD
    R["Request: actor + payout ID + expected version"] --> AUTH{"Actor authenticated / step-up valid?"}
    AUTH -- "No" --> STOP["Reject / no sensitive side effect"]
    AUTH -- "Yes" --> READ["Scoped resource lookup"]
    READ --> SCOPE{"Tenant, state, maker, version, fields valid?"}
    SCOPE -- "No" --> STOP
    SCOPE -- "Yes" --> PDP{"PDP returns exact PERMIT?"}
    PDP -- "No or unavailable" --> STOP
    PDP -- "Yes" --> TX["DB transaction: conditional update + audit + outbox"]
    TX --> COMMIT{"Commit success?"}
    COMMIT -- "No" --> STOP
    COMMIT -- "Yes" --> DONE["Approved, external settlement later"]
```

**A single PERMIT does not make a request idempotent**, and a successful commit does not prove the partner has transferred funds. The architecture must keep these states distinct.

## 20. Python example: conditional approval without trusting client state

This is **architectural illustrative code**, not connected to a real DB. The authentication adapter must construct `VerifiedActor` from a verified identity. The repository must guarantee update, audit, and outbox in **one durable transaction**. Facts such as role, tenant, and expected payout version are verified from proper sources.

### 20.1. Data model, policy, and repository port

```python
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from enum import Enum
from threading import Lock
from typing import Protocol


class AccessDenied(Exception):
    pass


class ApprovalConflict(Exception):
    pass


class SecurityDependencyUnavailable(Exception):
    pass


class Decision(Enum):
    PERMIT = "permit"
    DENY = "deny"
    UNKNOWN = "unknown"


class CommitOutcome(Enum):
    APPLIED = "applied"
    CONFLICT = "conflict"
    DUPLICATE = "duplicate"


@dataclass(frozen=True)
class VerifiedActor:
    actor_id: str
    tenant_id: str
    authenticated: bool
    step_up_until: datetime


@dataclass(frozen=True)
class Payout:
    payout_id: str
    tenant_id: str
    created_by: str
    status: str
    version: int
    amount_minor: int
    currency: str
    payee_ref: str
    approved_by: str | None = None


class PayoutRepository(Protocol):
    def get_for_tenant(
        self, *, payout_id: str, tenant_id: str
    ) -> Payout | None: ...

    def approve_with_audit_outbox(
        self, *,
        payout_id: str, tenant_id: str, actor_id: str,
        expected_version: int, expected_amount_minor: int,
        expected_currency: str, expected_payee_ref: str,
        operation_id: str,
    ) -> CommitOutcome: ...
    # Real implementation contract:
    # - conditional update with exact tenant/state/version/maker/fields
    # - unique operation_id within business namespace
    # - audit + outbox in the same DB transaction
    # - if audit/outbox fails -> roll back everything
    # - never call partner before commit


class PayoutPolicy(Protocol):
    def decide(
        self, *, actor: VerifiedActor, payout: Payout,
        action: str
    ) -> Decision: ...


class ApprovePayout:
    ACTION = "payout:approve"

    def __init__(
        self, repository: PayoutRepository, policy: PayoutPolicy
    ):
        self.repository = repository
        self.policy = policy

    def execute(
        self,
        actor: VerifiedActor,
        *,
        payout_id: str,
        expected_version: int,
        operation_id: str,
        now: datetime,
    ) -> None:
        # Actor must be verified at the authentication boundary.
        if (
            not actor.authenticated
            or not actor.actor_id
            or not actor.tenant_id
            or actor.step_up_until.tzinfo is None
            or now.tzinfo is None
            or now >= actor.step_up_until
            or not payout_id
            or type(expected_version) is not int
            or expected_version < 1
            or not operation_id
            or len(operation_id) > 128
        ):
            raise AccessDenied()

        try:
            payout = self.repository.get_for_tenant(
                payout_id=payout_id, tenant_id=actor.tenant_id
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if (
            payout is None
            or payout.payout_id != payout_id
            or payout.tenant_id != actor.tenant_id
            or payout.created_by == actor.actor_id
            or payout.status != "PENDING_APPROVAL"
            or payout.version != expected_version
            or payout.amount_minor <= 0
            or not payout.currency or not payout.payee_ref
        ):
            raise AccessDenied()

        try:
            decision = self.policy.decide(
                actor=actor, payout=payout, action=self.ACTION
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc
        if decision is not Decision.PERMIT:
            raise AccessDenied()

        # Atomic CAS must re-verify fields inside the transaction,
        # because data can change after the PDP grants PERMIT.
        try:
            result = self.repository.approve_with_audit_outbox(
                payout_id=payout.payout_id,
                tenant_id=payout.tenant_id,
                actor_id=actor.actor_id,
                expected_version=payout.version,
                expected_amount_minor=payout.amount_minor,
                expected_currency=payout.currency,
                expected_payee_ref=payout.payee_ref,
                operation_id=operation_id,
            )
        except Exception as exc:
            raise SecurityDependencyUnavailable() from exc

        if result is not CommitOutcome.APPLIED:
            # Duplicate/conflict emits no additional side effects.
            raise ApprovalConflict()
        # Success means state and audit/outbox committed,
        # NOT that funds were transferred by the partner.
```

### 20.2. What the use case guarantees — and does not yet guarantee

- Request **does not supply `status="APPROVED"` or `approved_by` to be trusted**; the server sets state/actor.
- Tenant, payout ID, maker, state, version, amount, and payee are all verified before policy evaluation.
- Policy permits only on explicit `Decision.PERMIT`; `UNKNOWN` and timeouts never become permissions.
- Repository port requires **conditional update + audit + outbox** in one transaction.
- Version and critical fields are re-checked in the DB, preventing approval of data **changed after the approver viewed it**.
- Duplicates/conflicts are never forced into success and never trigger partner calls.
- Authentication/step-up are verified **in outer layers**; Python dataclasses do not stop a caller from forging an actor if API wiring is flawed.
- The demo does not fully solve **revocation between PDP check and commit**; production must add grant/policy version checks at an authoritative point if SLA mandates.
- The demo only models atomic DB side effects. Settlement workers need separate identity, idempotency, and reconciliation.
- A generic app role allowed to UPDATE every column can still go around this guard if compromised; IAM/DB privileges must be restricted.

### 20.3. Sample SQL transaction for the repository

An implementation can use the following sequence in **one transaction**:

```sql
BEGIN;

-- Check/create idempotent operation ID with scoped unique key.
-- Duplicate branch must return prior outcome or CONFLICT per contract,
-- and must never re-execute the state transition.

UPDATE payouts
SET status = 'APPROVED',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = version + 1
WHERE id = :payout_id
  AND tenant_id = :verified_tenant_id
  AND status = 'PENDING_APPROVAL'
  AND version = :expected_version
  AND created_by <> :verified_actor_id
  AND amount_minor = :expected_amount_minor
  AND currency = :expected_currency
  AND payee_ref = :expected_payee_ref
RETURNING id, tenant_id, version;

-- If not exactly one row, ROLLBACK and report conflict.
-- Proceed only when update succeeded:
INSERT INTO integrity_audit (
    operation_id, actor_id, tenant_id, resource_id,
    action, outcome
) VALUES (
    :operation_id, :verified_actor_id, :verified_tenant_id,
    :payout_id, 'payout:approve', 'APPLIED'
);

INSERT INTO outbox_events (
    operation_id, tenant_id, event_type, resource_id
) VALUES (
    :operation_id, :verified_tenant_id,
    'payout.approved', :payout_id
);

COMMIT;
```

**This SQL expresses the contract, not a runnable script:** You must design schemas/unique constraints for `operation_id`, execute duplicate handling atomically, check row counts, roll back if audit/outbox fails, choose isolation, and handle retries per database engine. A single transaction does not span the payment provider. Using this raw SQL also requires **verified identity, DB roles/RLS, and policy** at the application layer.

## 21. Negative unit tests for integrity use cases

The fake below only simulates the atomic commit contract. It **does not replace database integration tests** and does not prove IAM/RLS or transactions across real services.

```python
class FakeRepository:
    def __init__(self, payout):
        self.payout = payout
        self.calls = 0
        self.audit = []
        self.outbox = []
        self.seen_operations = set()
        self.fail_audit = False
        self.fail_read = False
        self._lock = Lock()

    def get_for_tenant(self, *, payout_id, tenant_id):
        if self.fail_read:
            raise TimeoutError("DB unavailable")
        # Deliberately return even a wrong-tenant payout to test defense in depth.
        return self.payout

    def approve_with_audit_outbox(
        self, *, payout_id, tenant_id, actor_id,
        expected_version, expected_amount_minor,
        expected_currency, expected_payee_ref, operation_id
    ):
        with self._lock:
            self.calls += 1
            current = self.payout
            if operation_id in self.seen_operations:
                return CommitOutcome.DUPLICATE
            if (
                current.payout_id != payout_id
                or current.tenant_id != tenant_id
                or current.created_by == actor_id
                or current.status != "PENDING_APPROVAL"
                or current.version != expected_version
                or current.amount_minor != expected_amount_minor
                or current.currency != expected_currency
                or current.payee_ref != expected_payee_ref
            ):
                return CommitOutcome.CONFLICT

            # In real DB: audit/outbox + update share a transaction.
            if self.fail_audit:
                raise OSError("durable audit unavailable")
            self.payout = replace(
                current,
                status="APPROVED",
                approved_by=actor_id,
                version=current.version + 1,
            )
            self.audit.append((operation_id, actor_id, payout_id))
            self.outbox.append((operation_id, "payout.approved"))
            self.seen_operations.add(operation_id)
            return CommitOutcome.APPLIED


class FakePolicy:
    def __init__(self, decision=Decision.PERMIT, fail=False):
        self.decision = decision
        self.fail = fail
        self.calls = 0

    def decide(self, *, actor, payout, action):
        self.calls += 1
        assert action == "payout:approve"
        if self.fail:
            raise TimeoutError("policy unavailable")
        return self.decision


def fixture():
    now = datetime(2026, 12, 3, 9, 0, tzinfo=timezone.utc)
    actor = VerifiedActor(
        actor_id="approver-bob",
        tenant_id="tenant-a",
        authenticated=True,
        step_up_until=now + timedelta(minutes=5),
    )
    payout = Payout(
        payout_id="p-7",
        tenant_id="tenant-a",
        created_by="maker-alice",
        status="PENDING_APPROVAL",
        version=8,
        amount_minor=250000,
        currency="VND",
        payee_ref="payee-18",
    )
    repository = FakeRepository(payout)
    policy = FakePolicy()
    return now, actor, repository, policy


def call(service, actor, now, *, version=8, op="approve-op-1"):
    return service.execute(
        actor,
        payout_id="p-7",
        expected_version=version,
        operation_id=op,
        now=now,
    )


def must_reject(fn):
    try:
        fn()
        assert False, "Unauthorized or conflicting write succeeded"
    except (
        AccessDenied, ApprovalConflict,
        SecurityDependencyUnavailable,
    ):
        pass


def test_authorized_approval_commits_once_with_audit_outbox():
    now, actor, repo, policy = fixture()
    call(ApprovePayout(repo, policy), actor, now)
    assert repo.payout.status == "APPROVED"
    assert repo.payout.version == 9
    assert repo.payout.approved_by == "approver-bob"
    assert repo.audit == [("approve-op-1", "approver-bob", "p-7")]
    assert repo.outbox == [("approve-op-1", "payout.approved")]


def test_cross_tenant_request_never_writes():
    now, actor, repo, policy = fixture()
    attacker = replace(actor, tenant_id="tenant-b")
    must_reject(lambda: call(ApprovePayout(repo, policy), attacker, now))
    assert repo.calls == 0 and repo.audit == []


def test_maker_cannot_approve_own_payout():
    now, actor, repo, policy = fixture()
    maker = replace(actor, actor_id="maker-alice")
    must_reject(lambda: call(ApprovePayout(repo, policy), maker, now))
    assert repo.calls == 0 and repo.payout.status == "PENDING_APPROVAL"


def test_policy_deny_and_unknown_have_no_side_effect():
    for decision in (Decision.DENY, Decision.UNKNOWN):
        now, actor, repo, policy = fixture()
        policy.decision = decision
        must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
        assert repo.calls == 0
        assert repo.audit == [] and repo.outbox == []


def test_policy_unavailable_never_falls_back_to_permit():
    now, actor, repo, policy = fixture()
    policy.fail = True
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0 and repo.outbox == []


def test_changed_amount_or_payee_rejects_before_commit():
    now, actor, repo, policy = fixture()
    repo.payout = replace(repo.payout, amount_minor=0)
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0
    now, actor, repo, policy = fixture()
    repo.payout = replace(repo.payout, payee_ref="")
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.calls == 0


def test_optimistic_lock_prevents_stale_version():
    now, actor, repo, policy = fixture()
    must_reject(lambda: call(
        ApprovePayout(repo, policy), actor, now, version=7
    ))
    assert repo.calls == 0 and repo.audit == []


def test_atomic_commit_rechecks_changed_resource_snapshot():
    now, actor, repo, policy = fixture()

    class ChangingPolicy(FakePolicy):
        def decide(self, *, actor, payout, action):
            # Simulate concurrent write after use case read.
            repo.payout = replace(
                repo.payout, payee_ref="payee-changed", version=9
            )
            return Decision.PERMIT

    must_reject(lambda: call(
        ApprovePayout(repo, ChangingPolicy()), actor, now
    ))
    assert repo.calls == 1
    assert repo.audit == [] and repo.outbox == []


def test_audit_failure_does_not_leave_approved_state():
    now, actor, repo, policy = fixture()
    repo.fail_audit = True
    must_reject(lambda: call(ApprovePayout(repo, policy), actor, now))
    assert repo.payout.status == "PENDING_APPROVAL"
    assert repo.audit == [] and repo.outbox == []


def test_retry_after_commit_does_not_add_event():
    now, actor, repo, policy = fixture()
    service = ApprovePayout(repo, policy)
    call(service, actor, now)
    # Second call hits conflict/stale status; creates no second side effect.
    must_reject(lambda: call(service, actor, now))
    assert len(repo.audit) == 1 and len(repo.outbox) == 1


def test_step_up_expired_and_unauthenticated_rejected():
    now, actor, repo, policy = fixture()
    must_reject(lambda: call(
        ApprovePayout(repo, policy),
        replace(actor, authenticated=False), now
    ))
    must_reject(lambda: call(
        ApprovePayout(repo, policy),
        replace(actor, step_up_until=now), now
    ))
    assert repo.calls == 0
```

### 21.1. Integration-level negative tests to add

- Test **two concurrent transactions** with the same version: exactly one update commits.
- Test **real DB roles** unable to directly `UPDATE` out-of-scope fields/tables.
- Test RLS/tenant context across connection pools, raw SQL, stored procedures, and bulk updates.
- Test policy/grant revocation **between** PDP and DB commit under real SLA.
- Test audit/outbox failure **after UPDATE runs but before COMMIT**: entire transaction rolls back.
- Test crash after DB commit before HTTP response: retry emits no new event/transfer.
- Test replayed settlement webhooks, invalid signatures, wrong tenant, account, or amount.
- Test external partner timeout after transfer and idempotency/reconciliation.
- Test backup restore ensuring revoked grants, audit anchors, and expected versions aren't resurrected.
- Test direct admin/CLI paths, not just normal API requests.

**Do not claim illustrative tests have been executed.** Per Step 4 procedure, this is educational content for learners to implement and test; technical review and completeness verification are performed in a separate QA phase.

## 22. HMAC example for detecting tampered messages

The snippet below shows how HMAC can detect **altered bytes** between signer and verifier, yet **performs neither authorization nor anti-replay**.

```python
import hashlib
import hmac
import json


def canonical_command_bytes(
    *,
    sender: str, audience: str, action: str,
    tenant_id: str, resource_id: str, body: bytes,
) -> bytes:
    fields = {
        "protocol": "integrity-command-v1",
        "sender": sender,
        "audience": audience,
        "action": action,
        "tenant_id": tenant_id,
        "resource_id": resource_id,
        "body_sha256": hashlib.sha256(body).hexdigest(),
    }
    return json.dumps(
        fields, sort_keys=True, separators=(",", ":"),
        ensure_ascii=True,
    ).encode("ascii")


def sign_command(secret: bytes, canonical: bytes) -> str:
    return hmac.new(
        secret, canonical, hashlib.sha256
    ).hexdigest()


def verify_command(
    *,
    trusted_key: bytes,
    canonical: bytes,
    signature_hex: str,
) -> bool:
    if (
        not isinstance(signature_hex, str)
        or len(signature_hex) != 64
        or any(c not in "0123456789abcdef" for c in signature_hex)
    ):
        return False
    expected = sign_command(trusted_key, canonical)
    return hmac.compare_digest(expected, signature_hex)


def test_hmac_detects_body_change():
    secret = b"only-a-synthetic-education-secret"
    original = canonical_command_bytes(
        sender="billing", audience="settlement-worker",
        action="payout:dispatch", tenant_id="tenant-a",
        resource_id="p-7", body=b'{"amount_minor":250000}',
    )
    altered = canonical_command_bytes(
        sender="billing", audience="settlement-worker",
        action="payout:dispatch", tenant_id="tenant-a",
        resource_id="p-7", body=b'{"amount_minor":999999}',
    )
    signature = sign_command(secret, original)
    assert verify_command(
        trusted_key=secret, canonical=original,
        signature_hex=signature,
    )
    assert not verify_command(
        trusted_key=secret, canonical=altered,
        signature_hex=signature,
    )
```

### 22.1. Do not turn this snippet into a homegrown protocol

This code illustrates **only part** of a solution:

- Requires a trusted issuer/key registry, scoping by sender/environment/purpose, expiration, and key rotation.
- Receiver must compute `body_sha256` from **actual received raw bytes**, never trusting a caller-supplied digest.
- Parser must bound size, reject duplicate fields, and avoid canonical path/metadata ambiguity.
- Must add `issued_at/expiry`, nonce, event ID, or sequence plus an **anti-replay store** if the message causes side effects.
- Must verify tenant, action, resource, workload identity, job/approval record, and state at execution time.
- HMAC uses a shared secret; either key holder can generate a MAC. Where non-repudiation/signer independence is required, consider digital signatures and proper key custody.
- Never log secrets, sensitive raw payloads, or full signed URLs/tokens.

**A valid signature is not a PERMIT decision.** The resource server still bears responsibility for blocking unauthorized actions.

## 23. Integrity testing matrix IT01–IT36

| ID | Scenario | Expected evidence |
|---|---|---|
| IT01 | Regular user sends `status=APPROVED` via generic profile PATCH | Field rejected, state unchanged |
| IT02 | JSON contains `tenant_id` differing from verified tenant | No cross-tenant update |
| IT03 | User A edits User B's payout ID in same tenant | Object-level policy denies if unauthorized |
| IT04 | Client sends `approved_by=admin` | Backend populates approver from verified principal |
| IT05 | User creates payout with chosen `created_at`/`risk_score` | Server/authority sets fields per policy |
| IT06 | Maker self-approves own disbursement | Separation of duties blocks |
| IT07 | Transition `DRAFT` directly to `SETTLED` | State transition rejected |
| IT08 | Approve payout with right role but wrong tenant | DB/PEP produces no side effect |
| IT09 | Payout payee changed between check and commit | Expected fields/version conflict |
| IT10 | Two approvers concurrently update same version | At most one commit succeeds |
| IT11 | Payout owner/state changes after PDP PERMIT | Conditional DB guard blocks invalid write |
| IT12 | Grant revoked before commit | Revoke-at-commit policy/SLA honored |
| IT13 | PDP returns DENY/UNKNOWN or times out | Not approved, payout not enqueued |
| IT14 | DB conflict/unique violation | Predicate not dropped to force update |
| IT15 | Mandatory audit fails after UPDATE but before COMMIT | Transaction rolls back, no success reported |
| IT16 | Outbox insert fails | Payout never left APPROVED without mandatory outbox |
| IT17 | HTTP response lost after commit | Retry produces no duplicate audit/outbox/payment |
| IT18 | Broker delivers same event twice | Durable inbox/idempotency blocks double effect |
| IT19 | Settlement webhook has invalid HMAC or tampered body | Status not updated |
| IT20 | Tenant A signed message replayed in tenant B | Wrong scope/audience/permission rejected |
| IT21 | Valid HMAC message expired or duplicate nonce | Anti-replay policy prevents use |
| IT22 | HMAC key rotates A→B with same event ID | Business idempotency does not reset |
| IT23 | Read-only DB role user attempts UPDATE payout | Database denies |
| IT24 | Worker attempts to edit payee/amount or IAM role | Column/role policy blocks |
| IT25 | Normal app runs as DB owner/BYPASSRLS | Test/deployment review catches it |
| IT26 | ORM bulk update/raw SQL omits tenant filter | DB guard/RLS or contract test blocks |
| IT27 | Support CLI hits DB directly without approval | Maintenance policy/JIT/audit enforced |
| IT28 | Attacker edits audit event and recomputes local hash chain | Independent anchor/verifier detects |
| IT29 | Attacker truncates trailing segment of audit log | Signed sequence/checkpoint detects |
| IT30 | Backup snapshot tampered along with manifest/hash | Trusted signature/anchor from independent source rejects |
| IT31 | Restore stale grant/policy epoch | Anti-rollback/reconciliation blocks |
| IT32 | Build artifact altered with updated digest | Signed provenance/release policy rejects |
| IT33 | Trust anchor/issuer changed outside workflow | IAM/review/monitoring detects |
| IT34 | Region A/B both accept write outside quorum | Uniqueness/authority consistency prevents double commit |
| IT35 | JSON/headers contain duplicate fields or ambiguous encoding | Parser/canonicalization rejects or handles deterministically |
| IT36 | API returns 403 yet DB/queue/storage changed | Test FAILS despite HTTP status looking right |

### 23.1. Tests must measure **outcomes**, not just status codes

A request returning `403` is still an integrity failure if:

- The database already changed the amount or bank account.
- The worker already received a transfer command in the queue.
- Audit emitted an "approved" event before transaction rollback.
- A signed URL was issued exposing a file or serving a tampered copy.
- Redis/cache holds an unauthorized PERMIT or `approved=true` state.
- Another region committed the same operation.

Checks must compare **before/after** across DB, queues, outboxes, audit, external provider sandboxes, and relevant permission stores—never just call the API and read the response.

### 23.2. Sample evidence record

```text
TEST_ID: IT15
ENVIRONMENT: isolated staging with synthetic payouts
ACTOR: approver-bob / tenant-a, valid step-up session
RESOURCE: payout p-7, version 8, amount_minor=250000
ACTION: payout:approve
FAULT: audit/outbox insert fails after conditional UPDATE
EXPECTED:
  - transaction rolls back, payout stays PENDING_APPROVAL/version 8
  - no payment outbox event
  - no external payment call
  - metric/error recorded for investigation
OBSERVED: <recorded after run>
DB_STATE_BEFORE_AFTER: <filtered snapshot/diff>
OUTBOX_AND_AUDIT: <record counts / correlation>
RESULT: <PASS/FAIL>
OWNER: <executor>
```

Never record PASS without running the test. Use authorized sandboxes/credentials/test data; never trigger real money transfers or alter production IAM to test.

## 24. Case study: modifying payout recipient in a multi-tenant SaaS

### 24.1. Initial architecture

An enterprise SaaS manages vendors, invoices, and disbursements. Current architecture:

- Frontend hides `payee_bank_account`, yet `PATCH /payouts/{id}` accepts **any field from JSON**.
- API checks only role `accountant`, omitting checks for **tenant, payout owner, or state**.
- Worker and API share the same **DB owner password**.
- `approve()` reads payout, then calls `repository.save()` with no expected version.
- Approval writes `approved_by` from the request body.
- Queue messages contain `approved=true` and amount, which the worker trusts directly.
- Payment partner calls happen **before database commit**.
- On audit service timeout, the API returns success and skips logging.
- Redis dedup keys off a per-retry request ID instead of payment ID.
- Partner webhook uses HMAC over the body without binding action, tenant, or event ID; no anti-replay.
- An operator has rights to edit the audit table and restore old backups straight to production.
- CI/CD deploys by mutable image tag without verifying digest/issuer/release approval.
- The team has only happy-path and HTTP-response tests, checking no side effects.

### 24.2. Hypothetical attack path

1. An attacker with a tenant A accountant account learns a payout ID belonging to tenant B.
2. Sends PATCH with `tenant_id=tenant-b`, attacker's `payee_bank_account`, and `approved_by=manager-b`.
3. API checks only role, serializer saves all fields, and DB owner prevents no tenant bypass.
4. Worker receives `approved=true`, dispatching the payment command before commit.
5. If API/DB errors occur, the request returns `500` while the payment may already be sent.
6. Retrying with a new request ID triggers an additional payment command.
7. An operator with audit privileges erases traces; a faulty backup serves as "proof data is intact."

This scenario is **simulated for architectural analysis**, not an assessment of a real system.

### 24.3. Root-cause analysis table

| Weakness | Violated security invariant | Remediation |
|---|---|---|
| Generic PATCH all fields | Only permitted fields may change | DTO allowlists, action-specific commands |
| Role-only check | Tenant/resource/action policy | Object-level authorization and tenant-scoped repositories |
| Shared DB owner | Least privilege and defense in depth | Scoped DB roles/column privileges/RLS |
| Versionless save | No overwriting newer updates | CAS/expected version and transaction guards |
| Client-asserted approver | Verified real actor | Derive actor from authentication context |
| Message `approved=true` | Queue is not an authority | Verified job records/grants at worker |
| External call pre-commit | Effects only after durable approval | Transactional outbox and idempotent adapters |
| Success on audit failure | Audit obligation must succeed | Atomic audit/outbox or fail secure |
| Request ID dedup | Unique operation/payout ID | Business idempotency keys + inbox/ledger |
| Unbound HMAC scope/nonce | Anti-tampering/replay/context swapping | Sign metadata, nonce/TTL, event ID, authz |
| Operator edits audit/backup | Tamper evidence/provenance | WORM/independent anchors/IAM/recovery |
| Mutable-tag CI deploy | Artifact integrity | Digest pinning, issuer/signed provenance |
| Status-only tests | No unauthorized side effects | Fault injection and before/after evidence |

### 24.4. Improved architecture

```mermaid
flowchart LR
    U["Authenticated accountant"] --> APP["Scoped payout use cases"]
    APP --> P["Policy: actor, action, tenant, payout, SoD"]
    APP --> D[("Narrow DB role + CAS + constraints")]
    D --> AU[("Transactional audit + outbox")]
    AU --> W["Dedicated worker identity + job verification"]
    W --> EXT["Partner adapter: idempotency key"]
    EXT --> REC["Reconciliation / verified settlement"]
    AU --> TAMP[("Append-only audit + independent signed anchor")]
    BK[("Signed, versioned backup")] -. "Verified restore / anti-rollback" .-> D
    CI["Signed release/provenance"] -. "Controlled deployment" .-> APP
```

Governing principles:

1. Every operation has a **field/action/resource/state contract**.
2. Identity and tenant are verified at the boundary; policy executes on real objects.
3. Runtime DB accounts cannot bypass integrity guards.
4. Transactions keep approval, audit, and outbox synchronized.
5. Workers do not blindly trust queue messages; external effects are idempotent.
6. Logs and backups have appropriate trust anchors and independent privileges.
7. Deployment pipelines cannot alter policies or release artifacts outside approval.
8. Negative, race, failover, restore, and side-effect verification tests exist.

### 24.5. Safe migration plan

1. **Inventory** data, schemas, writer roles, and every entrypoint able to UPDATE payouts, roles, ACLs, and audit.
2. **Classify data/fields:** regular, financial, IAM/secrets, audit.
3. **Eliminate high risks:** block mass assignment, drop self-asserted `approved=true`, eliminate shared DB owner.
4. **Design use cases/DTOs and state machine** with allowed transitions.
5. **Add uniqueness/version/constraints** and verify runtime DB roles/RLS.
6. **Move audit + outbox into transactions** and configure worker/partner idempotency.
7. **Protect message signatures** with key scope, audience, event ID, expiration, and anti-replay.
8. **Separate IAM for signing/audit/backup/restore** and deploy independent checkpoints if risk policy requires.
9. **Integrate deployment provenance** and anti-rollback with config/IAM.
10. **Run IT01–IT36**, prioritizing concurrency, direct SQL, audit failures, post-external-commit timeouts, and restores.
11. **Canary/monitor** conflict rates, unauthorized update attempts, audit gaps, duplicate events, and integrity verification failures.
12. **Controlled rollback** to a verified state without enabling `SKIP_AUTH` or restoring revoked grants/releases.

## 25. Architecture Decision Record (ADR)

> **ADR-SEC-INT-002 — Preventing Unauthorized Data Modification Across API, DB, Queue, and Operations**
>
> **Context:** A multi-tenant SaaS processes payouts across HTTP APIs, workers, DB, partners, and backups. Generic updates and broad runtime credentials create risks of cross-tenant writes, bypassed SoD, replay, and hidden audit edits.
>
> **Goal:** Only authorized actors may modify the exact action/resource/field/state, with optimistic concurrency, audit, and non-duplicated external effects. Tampered data/artifacts/backups or improper rollbacks must be detectable per policy.
>
> **Options:** (A) Rely on frontend, roles, and default DB transactions; (B) Use-case authorization + field allowlists + conditional updates + DB permissions; (C) B combined with audit/outbox, message verification/idempotency, key isolation, tamper evidence, and backup/release provenance.
>
> **Decision:** Select C for payout/IAM-sensitive flows. Each writer has minimal workload identity/DB roles; prohibit generic `save_any` on sensitive paths. Use cases check actor/action/tenant/resource and state; DB rechecks version/conditions; business state + audit + outbox commit consistently.
>
> **Trust boundaries:** Client JSON is untrusted for actor/role/tenant/approval; brokers are not a source of PERMIT; workers must verify jobs/grants; partner messages require signature/purpose/replay controls; admin/restore are separate approved privileged paths.
>
> **Integrity evidence:** Hashes/checksums help only when manifests are trusted; HMAC/signatures protect properly scoped messages/artifacts; audit chains anchor into independent trust domains; backups/restores use signed manifests, epochs, and recovery testing.
>
> **Failure:** Policy/DB/audit/KMS/untrusted manifest failures → never write or report success without proof. Version conflicts never drop predicates. External API timeouts use reconciliation/idempotency; never retry blindly.
>
> **Trade-offs:** Higher schema, transaction, outbox, key management, audit, versioning, reconciliation, and negative-testing complexity in exchange for reduced blast radius, unauthorized edits, and investigative blind spots.
>
> **Evidence:** IT01–IT36 matrix, real role/RLS tests, SQL races, audit/outbox rollbacks, duplicate settlements, message tampering, signed artifacts, backup restore/rollback, and side-effect verification.
>
> **Residual risks:** Compromised workload/CA/KMS; single actor controlling both data and audit anchors; stale policy grants; split-brain; unconstrained privileged operators; partners lacking idempotency. Assigned owners, runbooks, and review schedules.

## 26. Pre-deployment checklist

- [ ] Inventoried integrity assets: payouts, ledgers, roles/ACLs, configs, keys, events, audit, artifacts, and backups.
- [ ] Identified data owners, business invariants, allowed transitions, and impact of unauthorized tampering.
- [ ] Mapped trust boundaries from browser/gateway to API, workers, DB, partners, audit, and backups.
- [ ] Actor/tenant/workload identities come from verified sources; no trusting self-asserted headers/JSON.
- [ ] Every action enforces object-level authorization by actor, action, resource, tenant, and context.
- [ ] UI/read-only flags do not substitute for backend and direct-API authorization.
- [ ] Accept only DTO/field allowlists; no mass assignment of `status`, `approved_by`, `tenant_id`, `role`, or secrets.
- [ ] Input schemas, size bounds, strict parsing, duplicate-field handling, and exact monetary representations enforced.
- [ ] State machine defines clearly who may transition states, when, and under what preconditions.
- [ ] Maker/approver separated where policy requires SoD; step-up/approval enforced on sensitive actions.
- [ ] Transactions/optimistic concurrency verify state, version, actor/tenant, and critical fields at the write point.
- [ ] Predicates are never dropped when UPDATE matches 0 rows, conflicts, or hits permission errors.
- [ ] DB roles/column privileges, RLS where appropriate, and connection-pool scoping tested under runtime identities.
- [ ] Admin, CLI, migrations, restores, and scheduled workers have no policy-bypass paths.
- [ ] Business state, mandatory audit, and outbox share consistent commit/rollback behavior.
- [ ] External side effects derive strictly from committed state with idempotency and reconciliation.
- [ ] Broker messages do not self-assert approval; workers verify jobs/assignments, scope, and workload identity.
- [ ] HMAC/signatures enforce trusted issuers, audience, action, resource, tenant, canonical bodies, expirations, and key policies.
- [ ] Message replay/duplicates/out-of-order handled via nonces/event IDs/sequences/inboxes as needed.
- [ ] Raw bearer/refresh tokens, private keys, and partner secrets are excluded from queues/logs/traces.
- [ ] Hashes/checksums are not treated as attacker-proof if the manifest can also be modified.
- [ ] Trust anchors/signing keys are scoped and protected; HSM/KMS Sign/Decrypt rights restricted by purpose.
- [ ] Audit records real actor, action, resource, outcome, and timestamp, preventing trivial delete/edit by the same writer.
- [ ] Where tamper evidence is needed, log hash chains/Merkle checkpoints have trusted anchors **outside primary write privileges**.
- [ ] Audit truncation and missing events are detectable, not merely hashing present entries.
- [ ] Backups have signed manifests/versions, proper IAM/retention, restore rehearsals, and epoch/rollback controls.
- [ ] Replication/failover tested against conflicts, split-brain, stale snapshots, and authority state.
- [ ] Deployed artifacts/configs enforce digests/signatures/provenance with signer authority and anti-rollback where needed.
- [ ] Outages in PDP, audit, key service, DB, broker, or partner never fall back to `allow-on-error` or forced updates.
- [ ] IT01–IT36 matrix covers negative tests, races, role bypass, HMAC tampering, replay, restore, and audit edits.
- [ ] Tests verify **DB rows/versions, queues/outboxes, external sandboxes, audit, storage, and IAM**, not merely HTTP status.
- [ ] Documented ADR, owners, approved exception workflow, incident runbooks, rollback, and security invariant review schedule.

## 27. Exercises and self-check questions

### 27.1. Architecture exercises

**Exercise 1 — Map write points.** List every component capable of modifying `payouts`, `user_roles`, `audit_log`, and `backup_manifest`. Draw IAM/DB privilege boundaries among them, marking paths able to hit the DB without passing through use cases.

**Exercise 2 — Design DTOs.** An accountant may edit `description` on a DRAFT payout. Write the field allowlist and responses when a client sends `approved_by`, `tenant_id`, `amount_minor`, or `status`.

**Exercise 3 — Race.** Alice views payout version 8; someone else changes the payee and bumps version to 9. Write the conditional SQL update from version 8 and describe the evidence ensuring new data Alice never reviewed isn't approved.

**Exercise 4 — Audit tamper.** Suppose a DBA can edit both `payouts` and `audit_events`. Design a hash-chain checkpoint or Merkle root anchored at an independent source, then explain how to detect truncation of trailing log entries.

**Exercise 5 — External transfer.** A worker calls a transfer partner; the partner may have processed it, yet the response times out. Design idempotency keys, job states, and reconciliation to avoid blindly sending a second transfer.

**Exercise 6 — Restore.** An old backup holds a recently revoked admin right and a weaker policy. Describe the authoritative version/epoch source, snapshot checks, and pre-traffic test workflow.

**Exercise 7 — Message signature.** HMAC covers only the body while tenant lives in a header. Identify cross-context replay risks, fields to sign, and why a valid HMAC still requires authorization checks.

### 27.2. Self-check questions

**1. Does a file's SHA-256 matching an accompanying `.sha256` prevent an attacker who alters both?** No. Digest/manifest must be verified from an independent trust source or a signature with proper authority.

**2. Do TLS and mTLS stop an authenticated user from editing another tenant's payout?** No. TLS authenticates/protects the channel; object authorization and DB scope control resource access.

**3. Does a database transaction automatically ensure a payout isn't wrongly approved?** No. It keeps statements atomic per commit/rollback; app/DB must express all invariants like actor, state, tenant, SoD, and version.

**4. Is checking `if status == PENDING` then calling `save()` safe against races?** No. Compare state/version and meaningful fields atomically at the commit point.

**5. Is an audit log in the same DB automatically immutable?** No. A DB owner can edit/delete it. Separate IAM, retention/WORM where appropriate, independent checkpoints, and completeness checks are needed.

**6. Does a valid HMAC mean the sender is authorized to transfer funds for any tenant?** No. HMAC proves key/bytes; action/tenant/resource rights must be evaluated separately.

**7. Does an unexportable HSM key mean a service cannot sign unauthorized commands?** No. Overly broad Sign invocation rights can still be abused.

**8. Does an encrypted backup automatically prevent rolling back revoked permissions?** No. Check snapshot provenance, state epoch, and revocation authority on restore.

**9. Does HTTP 403 prove the DB was unchanged?** No. Tests must inspect side effects across every relevant store.

**10. When audit or PDP fails, should we switch to root credentials to preserve availability?** No. That is fail-open and privilege escalation; halt or defer sensitive actions and follow recovery runbooks.

**Remember:** Preventing unauthorized data modification is not just verifying checksums. Integrity stems from **proper authority over the right action**, clear state machines, transactions and least-privilege DB access, authentic/fresh messages, independent audit/backup evidence, and safe recovery workflows. Hashes/signatures detect tampering but do not replace authorization; application PERMIT does not replace DB predicates; transactions do not replace external API idempotency. A sound design is one where **one bypassed path, one compromised service, or one failed dependency is not enough to silently alter sensitive data outside policy**.
