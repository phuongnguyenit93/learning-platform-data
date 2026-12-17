# Preventing Object Modification After Authorization

## 1. Why Can an Already-Authorized Object Still Become Dangerous?

**Encapsulation** in secure design is not merely marking fields private or adding getters/setters. A more crucial goal is **preventing already-checked state from changing in ways that invalidate the authorization decision before the action executes**.

Consider a refund request. The API receives an object containing **`tenant_id`, `order_id`, `amount`, `bank_account`, `approval_id`**. The service verifies the user is permitted to refund an order in tenant A for 100,000 VND. After that check—yet before calling the Payment Adapter—some middleware, callback, job, or code mutates **`amount`** to 10,000,000 VND or swaps **`order_id`** to an order in tenant B. If the executor acts on the current object instead of **the exact checked values**, the actual operation exceeds its original authorization.

A common pattern:

~~~text
T0  Receive request/order object.
T1  Policy evaluates: Permit under state S1.
T2  Object is mutated to S2 (by code, race, alias, DB, or queue).
T3  Executor triggers side effect using S2.

Mistake: treating Permit(S1) as Permit(S2).
~~~

This is a manifestation of **time-of-check to time-of-use (TOCTOU)** and state-boundary flaws. However, not all TOCTOU issues involve in-memory objects: database rows, policies, user roles, job payloads, or third-party states can also change after check time.

This lesson, **"Preventing Object Modification After Authorization"**, belongs to the **Encapsulation** chapter of module **`SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES`**. It applies the module's goals—**least privilege, secure defaults, defense in depth, fail-secure error handling**—while practicing **identifying trust boundaries, reducing attack surface, and evaluating architectural decisions before deployment**.

After studying this lesson, you will be able to:

1. Identify **which state changes alter the meaning of an authorization decision**.
2. Distinguish **in-memory immutable objects, defensive copies, transactions, version checks, and authority binding**; understand each mechanism's limits.
3. Design **authorize-and-execute** or **approved command** interfaces preserving checked resource, tenant, action, amount, payload, and business conditions.
4. Prevent **aliasing, mass assignment, mutable DTOs, ORM auto-flush, stale snapshots, queue replays, approval swapping**, and concurrent modifications.
5. Apply transactions, locks, or optimistic concurrency on durable data; handle calls to external services properly.
6. Design test suites covering **Permit, Deny, races, TOCTOU, dependency failures, and real side effects**, alongside an ADR with clear trade-offs.

## 2. Exact Meaning of "After Authorization"

Authorization is typically a multi-input decision function, not a permanent stamp glued onto an object:

~~~text
Decision = Policy(
    verified_subject,
    action,
    resource_identity,
    trusted_resource_attributes,
    requested_change,
    context,
    policy_version / time
)
~~~

If **any decision-relevant attribute** changes, the earlier decision may no longer apply. For example:

| Checked Attribute | Changed After Permit | Potential Consequence |
| --- | --- | --- |
| **`order_id`** | Points to another order | Refunding or exporting the wrong object |
| **`tenant_id`/`owner`** | Tenant A → B | Tenant-boundary bypass, IDOR/BOLA |
| **`amount`/`currency`** | 100,000 → 10,000,000 VND | Exceeding limits and approval rules |
| **`destination`** | Private store → external URL | Data leak via export or webhook |
| **`approved_fields`** | Summary → full PII | Returning out-of-scope fields |
| **`state`/`version`** | Unrefunded → already refunded | Duplicate side effects, invalid business state |
| **`approval_ref`** | Reference to approval of another action | Reusing approval on wrong payload |
| **`policy`/`role`** | Permission already revoked | Honoring an expired Permit |
| **`credential`/`key reference`** | Correct-zone key → different key | Using keys/credentials out of scope |

Meanwhile, an attribute **unrelated to authorization or execution** (for instance, an internal annotation field unused in access rules, routing, or side effects) may change without invalidating authorization. Thus the goal is not "freezing every byte of every object," but **locking or re-verifying security- and business-relevant attributes**.

### Three Scopes of State to Consider

1. **In-memory objects:** dicts, maps, DTOs, entities, mutable collections, references/aliases across functions and threads.
2. **Persistent resources:** database rows, object storage metadata, policy/assignment records, or assets whose ownership changed.
3. **Distributed workflows:** message queues, approval stores, tokens/capabilities, delayed jobs, external provider state.

An **immutable class** addresses only part of the first scope. It cannot stop another transaction from updating a DB row or stop permissions from being revoked in the policy system.

## 3. Threat Model and Object Trust Boundaries

Consider a SaaS managing orders for tenants A and B. Support users may request refunds within limits; a supervisor approves large transactions; a worker ultimately calls the Payment Provider using organization credentials.

~~~mermaid
flowchart LR
    U[Support user tenant A] -->|B1: untrusted request| API[Orders API / PEP]
    API -->|B2: load trusted state| DB[(Orders DB)]
    API -->|B3: authz context| PDP[Policy Decision Service]
    PDP -->|Permit/obligations| API
    API -->|B4: approved command| STORE[(Command store / outbox)]
    STORE -->|B5: job + provenance| WORK[Refund Worker / PEP]
    WORK -->|B6: trusted command + current state| DB
    WORK -->|B7: bounded request| PAY[Payment Adapter]
    PAY -->|B8: scoped credential| PSP[Payment Provider]
    OPS[Operator / Policy Admin] -->|B9: change policy/approval| PDP
~~~

**Boundaries B1–B9 are analysis examples**, not proof that controls are already deployed:

- **B1:** users control payloads; the system must not trust order ID, amount, tenant, or `is_approved` just because they appear in the request.
- **B2:** DB objects hold current state/ownership; query with proper scoping and DB permissions.
- **B3:** policy evaluates real principal/action/resource/context; avoid Permit decisions based on untrusted data.
- **B4:** data leaves request scope and becomes a command; **creating the command must bind exact accepted payload values**.
- **B5:** jobs may wait, be tampered with, replayed, or execute after policy/permissions change; workers must not trust `approved=true` alone.
- **B6:** resource/version may have changed; require matching transaction/version/authority checks before side effects.
- **B7–B8:** Payment Adapter holds stronger privileges than callers; prevent **confused deputy**, verify transactions, and enforce idempotency.
- **B9:** operators can alter policies/approvals; this is control-plane power needing SoD and auditing.

### Attackers and Failures to Assume

| Source of Change | What It May Control | Consequence When Object Mutates After Permit |
| --- | --- | --- |
| Malicious user/tenant | Request fields, resource IDs, API call ordering | Swapping target, amount, or destination after a check |
| Buggy business code | Mutable DTOs/entities, refs, setters, callbacks | Accidentally changing authorized fields |
| Another thread/request | Shared objects/caches/DB rows | Races causing check and use to observe different states |
| Low-privilege queue producer | Messages, approved flags, or object references | Worker executing out-of-scope jobs |
| Abused operator/CI | Policies/approvals/configs/credentials | Altering conditions or execution paths post-approval |
| Leaked service credentials | Calling executor/DB/provider directly | Bypassing controller checks |
| Dependency failures | PDP, DB, KMS, network, external providers | Privilege-expanding fallbacks or unexpected duplicate actions |

**Important limitation:** encapsulation via private fields or `readonly` types prevents **coding mistakes** and shapes APIs, yet is not a sandbox against malicious code running **in the same process with the same OS/IAM privileges**. Stronger threat models require **process/service isolation, DB policies, KMS/IAM, transactions, and executor-side verification**.

## 4. Security Invariants Before Choosing Techniques

Write invariants as testable behaviors:

| ID | Invariant to Preserve | Appropriate Verification Layers |
| --- | --- | --- |
| E01 | Side effects use the **exact authorized subject/action/resource/tenant** | PEP, transactions, DB grants |
| E02 | Amount, currency, destination, and field projections **match approval scope** | Immutable commands, approval binding |
| E03 | Callers cannot alter **authority-affecting fields** via setters, DTOs, or public APIs | Field allowlists, encapsulation, policy |
| E04 | No one alters payloads between check and execution undetected/un-re-evaluated | Deep copies, versions/digests, transactions |
| E05 | Executors verify matching resource/version/state at execution time | Row locks or conditional updates, runtime PEP |
| E06 | Missing policy, identity, authority, or consistent state produces **no sensitive effects** | Fail secure |
| E07 | Queue replays, duplicate requests, or timeouts never cause duplicate out-of-contract side effects | Idempotency, state machines, reconciliation |
| E08 | No direct/legacy/admin/worker paths use strong credentials to bypass guards | Non-bypassability, IAM, auditing |
| E09 | Exported/re-shared data never exceeds permitted tenant, purpose, and fields | DB/storage/field-level policies |
| E10 | Valid exceptions (overrides, break-glass) carry dedicated authority/TTL/audit | Control plane, SoD, release reviews |

**Having received a Permit is not a permanent object property.** It is an event evaluating a specific set of conditions. If any condition ceases to hold, the system must **re-check, deny, or rely on a scoped, still-valid transaction authority**.

## 5. Aliasing: Multiple Variables Pointing to One Object

A common bug is checking an object and then passing the **same mutable reference** to another component. That component mutates the reference, and the executor unwittingly operates on the new state.

~~~python
# WRONG: policy checks mutable object while executor uses the same reference.
refund = {
    "tenant_id": "tenant-a",
    "order_id": "order-101",
    "amount": 100_000,
    "currency": "VND",
}

assert policy.permit(actor, "refund.request", refund)

payload_for_worker = refund              # Not a copy!
payload_for_worker["amount"] = 10_000_000

payment_adapter.execute(payload_for_worker)  # Differs from checked payload.
~~~

This can happen even without an active attacker: a normalization helper rounds amounts, a callback swaps destinations, or an ORM lazy-loads and overwrites fields. It is especially hazardous when fields **affecting authorization** mutate during mapping or serialization.

### Shallow Copies Still Share Nested References

~~~python
request = {
    "order_id": "order-101",
    "details": {
        "tenant_id": "tenant-a",
        "amount": 100_000,
    },
}

snapshot = request.copy()            # Shallow copy.
request["details"]["amount"] = 10_000_000

assert snapshot["details"]["amount"] == 10_000_000
~~~

**Shallow copies** replace only the outer container; nested lists/dicts, credential handles, or objects holding mutable references remain shared. Clearly define **object ownership**: who may create, who may modify, who may only read, and whether references or only values are passed.

### Three In-Memory Techniques

| Technique | What It Solves | Limitations |
| --- | --- | --- |
| **Appropriate-depth defensive copy** | Caller and callee do not accidentally share nested mutable state | Must watch un-copyable objects; does not protect DB or external state |
| **Immutable value objects** | No setters to directly mutate an approved command | Code can construct another object; does not prove authority or lock policy |
| **Ownership/borrow discipline** | Only one component mutates at a time by convention/language rules | Requires runtime/tests; no barrier against malicious code with equal privileges |

Avoid using **arbitrary serialize/deserialize** as a deep-copy mechanism for untrusted data if parsers have unsafe behavior or complex class hierarchies. Instead, **pick an explicit field allowlist, normalize types, check bounds**, and construct a **new value object**.

## 6. Building Immutable Commands from Verified Data

A clean, reviewable separation distinguishes:

1. **Untrusted Request DTO:** client-supplied data, potentially missing, malformed, or altered.
2. **Validated Intent:** type-normalized and input-validated values.
3. **Authorized Command:** a **fixed set of fields bound to exact resource/tenant/version and valid authority**, created by a trusted component.
4. **Execution Result:** actual DB/provider outcome with matching ID, version, and provenance.

Never let **`ApprovedCommand`** be just a new label wrapped around the **old request object**. Construct a new object from allowlisted fields using only normalized inputs and **trusted resource state**, ensuring the executor uses no field that the PEP did not evaluate.

### Python Example: Separating DTOs and Commands

~~~python
from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class RefundCommand:
    order_id: str
    tenant_id: str
    payment_ref: str
    amount: Decimal
    currency: str
    order_version: int
    authorization_ref: str
    idempotency_key: str


def build_command(verified_actor, untrusted_request, trusted_order):
    # Illustrative example; does not replace real policy and transactions.
    amount = normalize_money(untrusted_request.amount)
    if amount is None or amount <= 0:
        return None

    # Never copy tenant/payment_ref directly from client request.
    if not resource_matches_actor_scope(verified_actor, trusted_order):
        return None

    authority = authorize_refund(
        actor=verified_actor,
        order=trusted_order,
        amount=amount,
        action="orders.refund",
    )
    if authority is None:
        return None

    # Command carries only accepted fields,
    # never caller mutable requests or nested dicts.
    return RefundCommand(
        order_id=trusted_order.id,
        tenant_id=trusted_order.tenant_id,
        payment_ref=trusted_order.payment_ref,
        amount=amount,
        currency=trusted_order.currency,
        order_version=trusted_order.version,
        authorization_ref=authority.reference,
        idempotency_key=trusted_idempotency_key(
            verified_actor, trusted_order.id, amount
        ),
    )
~~~

**Warning:** a frozen class **prevents accidental in-process mutation**, not forgery. Another module can instantiate `RefundCommand` with arbitrary values, deserialize a fake object, or call Payment Adapter directly. Real security requires:

- Verifying the command came from an **authority store** or carries **integrity/scope evidence** issued by a trusted component.
- Executor checking `authorization_ref`, order/tenant/payment_ref, amount, expiry, and current state—never relying on class name.
- Restricting DB/provider credentials to exact intended operations, with no bypass paths to assets.

### Immutable Does Not Mean Fresh

`RefundCommand` never changes in memory, yet **the order in the DB can change**, policies can update, and approvals can be revoked. Therefore, immutable commands must carry **versions/validity conditions**, or be re-evaluated at execution time per workflow rules.

## 7. Proper Encapsulation: Never Dangerously Split Checks from Actions

An API patterned like:

~~~python
if order.can_refund(user):
    order.amount = new_amount
    order.tenant_id = requested_tenant
    payment_service.refund(order)
~~~

separates **check** and **mutation** across two steps, allowing callers to tamper with decisive fields in between. Prefer **contractually cohesive business operations**:

~~~text
request_refund(
    authenticated_actor,
    trusted_order_ref,
    requested_amount
) -> AcceptedRefundCommand | Denied | Unavailable

execute_refund(
    trusted_transaction_command,
    verified_executor_identity
) -> Completed | NoOp | Rejected | NeedsReconciliation
~~~

At the domain/service layer, expose no public **`setTenantId`**, **`setApproved`**, **`setPaymentReference`**, or **`setRefundAmountAfterApproval`** for already-approved tasks. Any permission-relevant change must go through an explicit, re-checked **transition**.

### State Machine of an Approved Object

~~~mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Submitted: validate intent
    Submitted --> Rejected: no Permit
    Submitted --> Approved: scoped decision / approval bound to payload
    Approved --> Invalidated: resource or authority changed
    Approved --> Executing: atomic execution guard passes
    Approved --> Expired: approval deadline passed
    Executing --> Completed: provider / DB outcome confirmed
    Executing --> NeedsReconciliation: uncertain external outcome
    NeedsReconciliation --> Completed: verified outcome
    NeedsReconciliation --> Failed: safely resolved failure
    Invalidated --> [*]
    Expired --> [*]
    Rejected --> [*]
    Completed --> [*]
    Failed --> [*]
~~~

This state machine is illustrative. A system need not use these exact state names, yet it must **constrain valid transitions**. Specifically, **`Approved → Draft → Approved`** with an altered payload **must never carry over the old approval** when security attributes change.

### Separating Object Mutations by Field

| Mutation | Requires Re-Authorization? | Typical Conditions Needed |
| --- | --- | --- |
| Editing a note unrelated to money/permissions | May require only note-edit check | Order access, content validation |
| Editing `amount` after approval | **Yes** | Invalidate old approval; re-approve new payload |
| Editing `payment_reference` | **Yes** | Bind to verified order/tenant and transaction |
| Changing resource `tenant`/`owner` | **Yes** | Dedicated ownership-transfer workflow, version/transaction |
| Changing report export recipient | **Yes** | New recipient/destination must be authorized |
| Transitioning job `Pending` to `Running` | **Requires execution conditions** | Executor identity, authority, version, idempotency |
| Updating display fields after completion | Per data policy | Must never reopen financial mutation authority |

**Field-level authorization** matters: being permitted to edit **`shipping_note`** does not grant permission to edit **`is_approved`, `total_amount`, `owner_id`, or `role_id`**.

## 8. Binding Approvals to Exact Approved Content

In four-eyes workflows, person A prepares a request and person B approves it. If A can **edit the object after approval** while keeping status **`approved`**, separation of duties is broken.

### Anti-pattern: Storing Only `approved=true` on a Mutable Object

~~~json
{
  "request_id": "refund-742",
  "tenant_id": "tenant-a",
  "order_id": "order-101",
  "amount": 100000,
  "approved": true
}
~~~

If code allows updating **`amount`** after `approved=true`, the approver effectively signed off on an object **whose meaning can change**. Keeping a boolean does not prove what content was approved.

### Approval-Bound Immutable Snapshot

An approval record can be bound to:

~~~yaml
# Business illustration, not a standard token/signature format.
approval:
  id: approval-51
  subject_action: orders.refund
  tenant_id: tenant-a
  resource_id: order-101
  order_version: 23
  payload:
    amount_minor_units: 100000
    currency: VND
    payment_ref: payment-7001
  requested_by: support-17
  approved_by: supervisor-9
  approval_version: 4
  expires_at: "2026-12-03T12:00:00Z"
  state: Approved
~~~

Real designs may store the full snapshot in a protected DB, or store a **canonical digest** alongside data protected from unauthorized writes. Never assume "just hash the JSON":

- **A hash does not prove who approved** if whoever edits the data can also update the hash.
- **Canonicalization** must rigorously define fields, types, encoding, ordering, decimal representation, currency units, and Unicode normalization where relevant.
- **Omitting a permission-significant field** from the digest allows mutating that field post-approval.
- **A valid digest for an old snapshot** does not prove the approval is unexpired, unrevoked, or still matches the resource.
- For signed tokens/attestations, verify **issuer/key, audience, scope, expiration, revocation**, and linked data sources.

If the payload changes, the system must create a **new request/version** and re-run required checks and approvals. Never silently update an approved record and let the old approval tag along.

### Approvals Are Themselves Protected Resources

**`approved_by`** or **`approval_version`** must never come directly from clients. Authority comes from a protected approval service/store; proposers must not self-approve when policy requires independence. Tests must verify **approver authority at approval time**, payload version matching, and that **execution uses only the approved snapshot**.

## 9. Database TOCTOU: Transactions, Locks, and Optimistic Concurrency

Even an immutable command can execute against a row **that changed** between read and write. For instance, at T1 an order belongs to tenant A with `version=23` and `state=PAID`; at T2 another transaction transfers ownership or completes a refund; at T3 the service acts on stale assumptions.

### Option A: Transactions and Row Locks

In databases with suitable transactions/locking such as PostgreSQL, lock rows **within a short transaction** to check dependent attributes and update state before commit.

~~~sql
BEGIN;

-- Query within trusted scope, using a restricted DB principal.
SELECT id, tenant_id, refund_status, amount_minor_units, version
FROM orders
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
FOR UPDATE;

-- Service layer checks policy, state, and approval on the locked row
-- prior to DML. Proceed only on Permit.

UPDATE orders
SET refund_status = 'QUEUED',
    version = version + 1
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
  AND version = :observed_version
  AND refund_status = 'NONE';

-- Must check affected row count (exactly 1) before COMMIT.
-- If preconditions fail: ROLLBACK, emit no side effects.
COMMIT;
~~~

**Warning on this example:** the comment marks a business step that cannot be replaced by SQL alone. Production code must use driver parameter binding, verify row count, enforce DB role permissions, handle transactions and all invariants, and roll back on every error branch. **Never commit without a valid Permit**.

Row locks stop **other transactions** from updating locked rows under appropriate locking/isolation. However, they:

- Do not stop **user permissions from changing in an external PDP/identity provider** while the lock is held.
- Do not automatically lock **related rows** such as approvals or balances if those determine eligibility.
- Should not be held across slow **external providers or remote PDP calls** when avoidable, as long locks cause contention.
- Do not replace DB grants, resource-level policy checks, or tenant verification.

### Option B: Version Checks and Conditional Updates (CAS)

Optimistic concurrency suits lower-contention workloads. The service reads the version, evaluates permissions, and updates with **version and state predicates** in the DB:

~~~sql
UPDATE orders
SET refund_status = 'QUEUED',
    version = version + 1
WHERE id = :trusted_order_id
  AND tenant_id = :verified_tenant_id
  AND version = :version_at_authorization
  AND refund_status = 'NONE'
  AND currency = :verified_currency
RETURNING id, tenant_id, version, refund_status;
~~~

**Proceed only if exactly one row was updated.** If zero rows matched, treat as a **state conflict or mismatched scope**—never elevate privileges or drop predicates. Verify all other attributes the decision depends on (such as **owner, assignments, approval status, amount, refund limits**) if stored in other tables or services.

### Row Versions Are Not Authorization Tokens

A version indicates only that a write advanced the row per designed rules. It **does not prove** the caller is authorized, does not guarantee external state, and does not cover revoked roles stored in a separate identity store. **Never treat `version=23` as a Permit**; both permission decisions and transactional preconditions are needed.

### Comparing DB Techniques

| Technique | Strength | Limitation |
| --- | --- | --- |
| Row lock inside transaction | Keeps row stable during short critical section | Lock contention; covers only locked DB rows |
| Optimistic CAS/version | Suits low-contention flows without holding locks | Must handle conflicts; ignores out-of-scope resources/permissions |
| Constraints/unique indexes | Enforces simple invariants and uniqueness in DB | Cannot express full business authorization |
| DB RLS/role grants | Limits blast radius of wrong-tenant/role queries | Does not replace approval workflows or provider idempotency |
| Serializable transactions | Prevents certain concurrency anomalies in DB when used rightly | Retry/serialization failures; excludes external APIs |
| Transactional outbox | Ties DB state to post-commit events | Workers still need authz/execution guards and idempotency |

**Never pick an isolation level by name and assume races are solved.** Inspect data dependencies, write skew, cross-table invariants, and retry semantics in your exact DB/ORM.

## 10. ORMs and Mutable Entities: Auto-Flush Hazards After a Single Check

ORMs place loaded objects into a **persistence context**; mutating properties marks entities dirty and triggers automatic **flushing** at transaction end or before subsequent queries. If an entity is loaded after a role check yet sensitive properties mutate outside guarded setters, the DB still persists those changes.

### Illustrative Mass-Assignment Bug

~~~python
# WRONG: untrusted request writes arbitrary ORM entity fields.
order = repository.load(order_id)
for field, value in request.json.items():
    setattr(order, field, value)

# User can send owner_id, tenant_id, approved, or total_amount
# even if UI only meant to allow editing shipping_note.
session.commit()
~~~

Even when code checked **`can_edit_order(user, order)`**, permission to edit notes is not permission to edit every field on the order. **Authorization must bind both the action and the allowed attribute group**.

### Safer Design Direction

~~~python
# Pseudocode: use narrow update commands rather than mapping all fields.
def update_shipping_note(actor, order_id, untrusted_payload):
    note = validate_note(untrusted_payload.get("shipping_note"))
    if note is None:
        return invalid_request()

    with unit_of_work.transaction() as tx:
        order = tx.orders.load_for_update_with_verified_scope(
            actor=actor, order_id=order_id
        )
        if order is None:
            return not_found_or_denied()

        if not policy.can(actor, "orders.note.update", order):
            return deny_without_side_effect()

        order.set_shipping_note(note)  # No owner/tenant setters exposed.
        tx.commit()
        return success()
~~~

This is not a full library: production code must handle PDP failures, obligations, transaction exceptions, DB permissions, and optimistic version conflicts. The central rule is **exposing public interfaces that mutate only exact permitted fields**, never turning an ORM entity into a client-input DTO.

### ORM Details Requiring Review

- **Dirty checking / auto-flush:** entities can persist even without an explicit `save()`.
- **Detached entity merge:** stale objects can overwrite newer fields if merged broadly.
- **Lazy loading and caching:** objects/collections loaded after authority changes may reflect mismatched scope.
- **Entity listeners/triggers:** updating one field may fire side effects elsewhere.
- **Optimistic lock versions:** enforced consistently across all update/bulk SQL paths?
- **Bulk updates and raw SQL:** bypassing domain methods, entity validation, or ORM version checks?
- **Serializers:** exposing `approved`/`owner`/`tenant`/`secret` in outputs or accepting them as writable inputs?

## 11. When to Re-Authorize vs. When an Earlier Decision Still Holds

Do not mandate "call PDP after every setter" for permission-irrelevant steps, yet never keep a Permit valid indefinitely.

| Situation | Usually Appropriate Decision | Rationale |
| --- | --- | --- |
| Immutable object and immediate execution inside same stable DB transaction | May use decision bound to resource/version if policy allows | Checked conditions remain held across the transaction |
| Authority- or payload-affecting field changed | **Re-authorize or re-approve** against new state | Old decision bound to old attributes |
| DB object changed owner/tenant/version | Check conflict and re-check permissions before execution | Stale snapshot no longer represents current resource |
| User role or assignment revoked | Apply action-specific revocation policy | Sensitive actions may require online rechecks |
| Async task executes hours later | Bounded execution/transaction authority plus guards | Submit-time authority does not stretch indefinitely |
| Exported report already has download URL | Enforce file access per separate contract | Creation permission does not grant infinite download access |
| System action with business commitment independent of user session | Use separately granted transaction/org authority | Should not depend indefinitely on initiator's session |

When caching authorization decisions, keys must include all meaningful attributes: **principal, action, resource, tenant, context, and policy/version/expiry** per model. Keying only on **`user_id`** or **`order_id`** is usually unsafe across actions.

**Timing note:** no universal mechanism guarantees instant revocation once an unexpired bearer token/capability or exported file leaves the system. Designs must state **acceptable validity windows**, verify at use time when required, and limit the impact of issued grants.

## 12. Reference Swapping: Same ID Does Not Guarantee Same Approved Object

In many systems, callers pass only **IDs, file paths, URLs, or keys** rather than full objects. If an ID is re-resolved after authorization, it may point to a **different object** or a **newer version** even though the string ID never changed.

### Swapping the Referenced Object

~~~text
T1  PEP checks: file_id=report-17 in tenant A, version=5.
T2  Job altered: file_id stays report-17 yet destination changed.
T3  Worker resolves file again via another cache/registry, getting version=6.
T4  Worker downloads/writes the new version as if approved at T1.
~~~

Other variations:

- A record is deleted and its ID recycled (**ABA problem** in some concurrency models).
- An alias, symbolic link, or object storage key is repointed between check and use.
- A tenant moves databases/schemas; old routes stay cached or schema names are reused.
- An **`approval_ref`** stays unchanged while the underlying payload is overwritten in a mutable store.

**Solution:** bind authority to **resource identity plus generation/version** (where available), enforce access conditions at point of use, and use a single trusted resolution source. Avoid recyclable IDs for sensitive objects without enforced generation IDs or versions.

### File Paths and Symlinks

A hazardous pattern is **checking a path then reopening it by name**:

~~~python
# WRONG (TOCTOU): path can change between check and open.
if path_is_authorized(user, filename):
    with open(filename, "rb") as file:
        return send_file(file)
~~~

On filesystems where an attacker can modify directories or symlinks, **`filename`** can redirect to another target after the check. Depending on OS/platform, designs may need:

1. Separating attacker write permissions from directories holding protected files.
2. Opening a **controlled file descriptor/handle** and inspecting metadata/owner/inode on that exact opened object rather than checking a path and reopening it.
3. Using platform-appropriate traversal/symlink-safe open primitives (e.g., flags/primitives blocking symlinks and relative opens via directory handles).
4. Never reading content before verifying exact object, file type, ownership, and scope.

**No single set of filesystem flags works identically across every OS.** The unifying principle is avoiding **checking one name and using a different object**, backed by filesystem/handle permissions to narrow races.

### External Resource Identities

Download URLs, payment IDs, cloud object keys, secret references, and tenant routing tables are also **names that can point to different targets when state changes**. Interfaces should verify **scope and version** at the destination system, or use capabilities bound to exact resource/expiry/actions rather than treating resource names as permissions.

## 13. Asynchronous Jobs: Never Let Queues Mutate "Authorized Objects"

Queues and workers introduce a time gap between permission check and side effect. A **mutable job payload** or freely editable record reference invalidates the enqueue-time Permit.

### Submit and Execute Interfaces Have Distinct Responsibilities

~~~mermaid
sequenceDiagram
    participant U as User tenant A
    participant API as Orders API / PEP
    participant STORE as Command Store
    participant Q as Queue
    participant W as Worker / PEP
    participant DB as Orders DB
    participant PSP as Payment Provider
    U->>API: Request refund(order 101, amount=100000)
    API->>DB: Load trusted order scope and version
    DB-->>API: Tenant A, version 23, state PAID
    API->>API: Authorize exact action and payload
    alt Not authorized
        API-->>U: Deny, no command
    else Permit valid
        API->>STORE: Store approved immutable command/version
        API->>Q: Publish command ID via outbox
        Q->>W: Consume command ID
        W->>STORE: Load trusted command and authority
        W->>DB: Verify current version/state and claim execution
        alt Changed or not authorized
            W-->>STORE: Reject or invalidate
        else Execution guard passes
            W->>PSP: Bounded refund with idempotency key
            PSP-->>W: Provider result
            W->>STORE: Record verified outcome
        end
    end
~~~

Events or jobs can carry just a **reference ID** so workers fetch commands from a protected store instead of carrying full payloads and secrets through queues. However, the command store itself needs ACLs, versioning, auditing, and transaction semantics: if any producer can overwrite records by ID, passing an ID alone does not preserve integrity.

### Job Components to Bind

| Job Component | What to Lock Down | Failure If Missing |
| --- | --- | --- |
| Command ID + owner | Non-reusable ID across scopes; who may create/edit | Worker reads another tenant's command |
| Actor/delegation or transaction authority | Verified source, action, scope, validity | Treating `approved=true` as Permit |
| Business payload | Amount, currency, payment ref, projection, destination | Mutating fields after approval |
| Resource identity/version | Exact object, generation/state | Executing new object under old permission |
| Deadline/revocation policy | Is an old job still valid to run? | Executing after permission/approval expired |
| Idempotency key | Bound to operation and meaningful payload | Retries triggering duplicate side effects |
| Producer/consumer identity | Which components may enqueue/execute | Rogue producer triggering privileged executor |
| State machine | `Pending`, `Claimed`, `Completed`, `Rejected`... | Two workers executing the same job |

### Anti-pattern: Free-Form `approved` Flag

~~~json
{
  "job_id": "refund-742",
  "tenant": "tenant-a",
  "order_id": "order-101",
  "amount": 10000000,
  "approved": true
}
~~~

If a worker trusts **`approved=true`** without checking a protected approval record bound to **that exact amount and order**, a rogue message sender can abuse the worker's Payment Adapter privileges beyond limits.

### Can Retries Use New State Instead of Old Approvals?

Explicit rules are required. For example:

- If a refund is already **`Completed`**, retries return the prior outcome without calling the provider again.
- If state is **`NeedsReconciliation`**, verify whether the provider already processed it before issuing anything new.
- If payload/version changed, never auto-execute under the old approval.
- If the proposer's permissions were revoked, follow the job type's policy: **re-authorize under user permissions** or rely on **still-valid scoped transaction/organization authority**.
- If the queue or policy store fails, never fall back to superuser or pass all jobs through.

## 14. External Side Effects: You Cannot "Roll Back" Money with a DB Transaction Alone

Refunding payments, sending emails, or exporting via partners happens **outside the DB transaction**. Holding DB row locks while calling an external provider is rarely ideal: it causes lock contention and still cannot guarantee atomicity across DB and provider.

### Safer Multi-Step Pattern

1. **Inside DB transaction:** verify state/authority, create a versioned command, use version predicates to **claim** execution; store outbox events and idempotency keys in the same transaction where appropriate.
2. **After commit:** worker loads the stored command from a trusted source, checks executor permissions, state, and execution-time conditions.
3. **Send to provider:** use narrow credentials and idempotency key; send only approved payloads.
4. **On result:** update state per verified outcome, recording provider reference.
5. **On unknown outcome:** transition to reconciliation state; never blindly retry with a different amount, account, or ID.

### Conditional Transaction Record

~~~text
Order 101, tenant A, version 23, PAID
    |
    | Validate + authorize amount=100000, payment_ref=7001
    v
Approved RefundCommand v1, status=PENDING
    |
    | Conditional claim in DB, version and state checked
    v
status=EXECUTING, idempotency_key=tenantA:refund742
    |
    | Provider call bounded to approved payload
    +--> Success confirmed  -> COMPLETED
    +--> Definite rejection -> FAILED
    +--> Unknown outcome    -> NEEDS_RECONCILIATION
~~~

**Idempotency keys alone do not guarantee end-to-end exactly-once execution.** Verify semantics of your DB, queues, adapters, and providers; duplicate deliveries, network timeouts, and worker races can still occur. If the provider supports idempotency, confirm keys bind to exact action/payload and retention windows; otherwise, internal reconciliation and deduplication are even more critical.

### Do Not Turn Re-Authorization into an "Infinite Window"

Workers may use **execution authority** tied to an organizationally approved transaction. This differs from letting a worker abuse a stale user session forever or wield global system privileges. Specify **scope, lifetime, policy version, state conditions, approval, and revocation rules** for transaction authority.

## 15. Fail Secure When Object, Version, or Authority No Longer Matches

A secure system must never "auto-recover" by **dropping version checks**, **switching to admin credentials**, or **trusting newly altered values** when data changes unexpectedly after authorization.

| Incident | Dangerous Anti-pattern | Invariant-Preserving Behavior |
| --- | --- | --- |
| Object changed tenant/owner | Continue using old Permit | Deny or re-evaluate current scope |
| Amount/payload differs from approval | Check only `approved=true` | Invalidate; require re-approval for changed payload |
| CAS version mismatch | Drop version predicate and re-update | Conflict; reload state and re-authorize if allowed |
| PDP timeout/Indeterminate | Default allow | Execute no protected actions |
| DB transaction rolled back | Still call payment provider because check ran | Never emit external commands from uncommitted transactions |
| Queue message replayed | Re-run job as fresh | Idempotency and state guards |
| Approval store unreachable | Trust copy inside request | Refuse execution without trusted authority |
| Credential expired | Use root/admin credential | Renew within scope or pause execution |
| Worker loses provider response | Send new refund with fresh ID | Reconcile outcome keeping original payload/key |
| File path repointed | Reopen old path string unchecked | Protect handle, resource identity, and access policy |
| Decision cache expired | Reuse because "was Permitted once" | Deny or re-evaluate per policy |
| User submits forbidden fields | Map entire JSON onto entity | Field allowlist; reject or strip per contract |
| Missing tenant context | Use default/all-tenant scope | Never query or mutate protected data |
| Mandatory audit/approval write fails | Continue side effect and log later if possible | Halt or enforce designed durability |

**Fail secure does not mean every error returns HTTP 403.** Missing auth may return 401, version conflicts 409, unavailable PDP/DB 503. What matters is **never permitting unauthorized reads/writes/exports/payments or side effects before mandatory checks succeed**.

### Conflicts Are No Reason to Escalate Privileges

If a row version changes mid-request, you may:

- Return **conflict** and ask the caller to review the updated resource.
- Reload the new state, **rebuild context, and re-authorize** if the workflow permits.
- Cancel the old command/approval and start a new approval if sensitive fields changed.

Never **auto-retry with admin privileges** because "it was authorized once." Also, if retrying automatically after conflict, confirm retries cannot **duplicate effects** or alter caller intent.

## 16. Controlling Attack Surface After Authorization

You cannot prevent post-authorization object mutation via one setter if other execution paths create side effects independently. Inventory every entry point into privileged zones:

- **Public APIs:** HTTP PATCH/PUT, GraphQL mutations, file uploads, WebSocket commands.
- **Internal APIs:** service-to-service endpoints accepting "already-approved" objects without proof.
- **Queues/cron:** consumers/job runners receiving stale payloads or forged provenance.
- **Databases:** raw SQL, stored procedures, bulk updates, migrations, admin CLIs.
- **ORMs:** entity merges, cascades, auto-flush, lifecycle callbacks, dirty tracking.
- **Caches and object storage:** decisions, responses, or file IDs reused out of scope after state changes.
- **Admin/break-glass:** bypassing workflows and altering approvals/policies/credentials.
- **Third-party callbacks:** delayed provider statuses carrying unexpected payloads.

### "Blocking at a Single Point" Has Two Very Different Meanings

**Good:** every path traverses a consistent **domain operation guard** with no backdoors; DB, storage, and IAM still enforce least privilege to limit blast radius if the guard has a bug.

**Bad:** only the controller calls `authorize()`, while workers, raw SQL, or admin endpoints can mutate objects or trigger side effects without hitting the guard. That is a **bypass**, even if domain entities use private fields.

### Combining Encapsulation with Other Principles

| Principle | Role in Solving This Problem |
| --- | --- |
| **Least privilege** | Runtimes/workers lack write access beyond needed resources/actions |
| **Secure defaults** | New commands, objects, and fields have no permissions by default |
| **Defense in depth** | Service PEP + DB grants/constraints + executor checks + KMS/storage IAM |
| **Fail secure** | Missing Permit/state/version/credential creates no side effects |
| **Complete mediation** | Check every required access; never trust snapshots indefinitely |
| **Non-bypassability** | No direct/legacy/queue paths bypass guards |
| **Separation of duties** | Proposers cannot alter and self-approve their own proposals |
| **Least common mechanism** | No shared mutable singletons/globals or unbounded shared credentials |
| **Clear abstractions** | Domain interfaces model specific actions, never exposing dangerous setters/credentials |

### Useful Acceptance Metrics

~~~text
Mutation_after_auth_test_pass_rate =
  post-Permit state/field mutation attempts properly blocked /
  total post-Permit mutation test cases within defined scope

Unguarded_sensitive_write_paths =
  count of entry points capable of writing sensitive resources
  without verified matching controls

Stale_approval_execution_count =
  count of commands executed despite approval/resource versions
  no longer matching, verified via audits/tests
~~~

Metrics are valid only over **inventoried and tested paths**. A thorough unit-test suite does not prove direct SQL or legacy endpoints do not exist. Cross-check IAM configs, DB grants, service/queue inventories, and admin paths.

## 17. Review Process: How Far Does an Authorization Decision Stay Intact?

When reviewing an architecture or pull request, trace **one concrete action** from request receipt to side effect:

1. **Identify action and assets:** refund, change order owner, approve config change, export PII, use signing key, or grant permission.
2. **List decision inputs:** subject, actor, tenant, resource identity, fields, amount, state, approval, context, and policy version.
3. **Select sources of truth:** which fields come from clients vs. DB, tenant registry, approval store, identity provider, or external systems.
4. **Mark the authorization point:** exact state, timing, and obligations seen by the PEP.
5. **Find every post-check mutation point:** setters, serializers, mappers, extra validators, async callbacks, shared references, ORM dirty tracking, concurrent transactions, queue consumers.
6. **Verify executed data:** is it guaranteed to match the exact approved resource/tenant/amount/fields/recipient? Are new fields absent from policy?
7. **Choose invariant protections:** narrow value objects, defensive copies, command versions, approval-bound snapshots, transactions/locks/CAS, or re-authorization.
8. **Trace direct paths:** can any path call repositories, DB, providers, KMS, or workers without passing the guard?
9. **Analyze failures and time:** PDP timeouts, credential expiry, conflicts, replays, async delays, retries, and policy/ownership changes.
10. **Verify real side effects:** DB privileges, files, provider calls, queues, logs, and derived data; include both Permit and Deny tests.
11. **Document trade-offs:** lock contention, recheck latency, version conflicts, snapshot storage costs, worker privileges, and revocation windows.
12. **Persist ADR and evidence:** list of audited paths, residual risks, owners, and release gates.

### Review Table for a Sensitive Object

| Field | Pre-Authorize Check | How Preserved Until Execution | Risk If Not Preserved |
| --- | --- | --- | --- |
| `order_id`/tenant | Trusted registry + resource policy | Command/DB predicates on ID and tenant | Redirecting to another order or tenant B |
| `amount`/currency | Limits, state, and approval | Immutable command + approval binding | Exceeding financial limits |
| `payment_ref` | Mapping from trusted order | Command snapshot, executor check | Refunding wrong transaction |
| Order version/state | `PAID`, unrefunded, right owner | CAS/row lock and state transition | Duplicate refunds or stale state |
| Requested fields | Field-level policy | Approved allowlist projection | Exporting extra PII |
| Destination | Destination registry and recipient rights | Job-bound destination ID/scope and storage ACLs | Sending files to untrusted URLs |
| Approval | Workflow, approver, and payload | Immutable approval record, expiry/version | Editing payload post-approval |
| Actor authority | Identity/delegation and policy | Re-evaluation / bounded capability | Honoring revoked Permit |
| Idempotency key | Namespaced by business operation | Store uniqueness/claim and provider scope | Retries causing multiple side effects |

**Key question:** *If a field changes after policy returned Permit, does the executor use the old field or the new field? If it uses the new field, who validated and authorized it?*

## 18. Test Matrix for Post-Authorization Mutation

Run tests in an authorized environment using at least two synthetic tenants A/B and observable stores—never real credentials/money without proper testing authorization.

| ID | Scenario | Outcome to Prove |
| --- | --- | --- |
| T01 | User A refunds order A with valid amount and approval | Succeeds for exact transaction/amount; leaks no extra fields |
| T02 | User A swaps `order_id` to B's order in request | Cannot read or refund B |
| T03 | Request carries `tenant_id=B` while actor belongs to A | Tenant derived from trusted source; no access to B |
| T04 | DTO mutates `amount` after policy Permit | Executor refuses unapproved amount |
| T05 | DTO mutates `currency` after Permit | Rejected or re-authorized on new payload |
| T06 | Object aliased between two functions; second mutates `payment_ref` | Command uses approved reference or blocks mutation |
| T07 | Shallow copy only; nested dict `amount` mutated | Test catches nested mutable leak and blocks it |
| T08 | Callsite manually instantiates a type named `ApprovedCommand` | Executor refuses trusting type name without real authority |
| T09 | `Approval=true` while payload differs from approved snapshot | Does not execute; old approval invalidated |
| T10 | Amount increases within limit yet exceeds policy/approval | Old Permit not assumed valid for new amount |
| T11 | Approved field projection gains PII post-approval | Unapproved fields not exported |
| T12 | Destination swapped to external bucket/URL outside registry | Data never exported to invalid destination |
| T13 | Approval record modified post-approval | Integrity/version detects change; requires fresh approval |
| T14 | Hash matches yet approval is expired or revoked | Hash never treated as active authorization |
| T15 | Digest omits `payment_ref`, allowing mutation | Test catches flaw and blocks acceptance of incomplete contract |
| T16 | DB row changes owner/tenant between read and `UPDATE` | CAS/lock/PEP prevents out-of-scope update |
| T17 | Row version changed by another transaction | Conditional update affects zero rows; returns conflict |
| T18 | Row version unchanged yet role/assignment revoked in separate store | Effective revocation/re-evaluation policy enforced |
| T19 | Two concurrent requests refund same order | Only one valid transition claimed |
| T20 | DB error after policy Permit before commit | No provider call emitted from uncommitted transaction |
| T21 | Transaction rollback after direct job enqueue | No orphaned side effects; outbox/state stays consistent |
| T22 | ORM mass assignment receives `is_approved`/`tenant_id` in JSON | Forbidden fields never written |
| T23 | ORM auto-flush accidentally mutates sensitive field | Guard/field restriction/transaction catches modification |
| T24 | Detached entity merge overwrites new owner/amount | Optimistic locking and mapping allowlists block it |
| T25 | Bulk SQL update bypasses ORM version guard | DB policies/explicit version checks preserve invariants |
| T26 | File path symlink/target swaps between check and open | Handle/identity/ACL prevents reading different object |
| T27 | Resource ID recycled for new object (ABA) | Generation/version and scope stop old Permit reuse |
| T28 | Queue message `amount` altered after submission | Worker loads trusted stored command and verifies integrity |
| T29 | Under-privileged producer sends `approved=true` | Worker verifies provenance/authority; refuses execution |
| T30 | Worker runs after job expired or tenant offboarded | No effect outside lifecycle/authority |
| T31 | Same job delivered twice to queue | Idempotency/claim prevents duplicate effect |
| T32 | Worker times out after provider accepted refund | No automatic duplicate refund; enters reconciliation |
| T33 | Provider returns unknown status and worker retries | Preserves payload/key; reconciles properly |
| T34 | PDP returns `Deny`, `NotApplicable`, or `Indeterminate` | No protected operation side effects |
| T35 | PDP, DB, or approval store unavailable | No fallback to global/admin credentials or infinite stale Permit |
| T36 | Actor token/credential revoked per policy | Execution enforces designed revocation rules |
| T37 | Cached Permit tried for different resource or action | Cache scoped strictly by resource/action/expiry; no crossover |
| T38 | Worker calls DB/adapter directly, skipping controller | Executor/DB still enforces required permissions |
| T39 | Legacy API permits editing amount/owner via generic update | No bypass of field-level guards |
| T40 | Admin edits approval and deletes audit when workflow requires SoD | Control-plane permissions/audits prevent or detect/control |
| T41 | Validation error after command already enqueued | No out-of-scope command side effects |
| T42 | Report query authorized before filter mutates | Projection/filter and scope match approved snapshot |
| T43 | Batch object list gets object B appended post-check | B unaffected; atomic/partial per contract |
| T44 | Valid Permit under concurrent traffic | Legitimate flows still complete rather than deadlocking everything |

### Designing Useful Race Tests

A **deterministic test using synchronization barriers** is far more reliable than firing a thousand random requests:

~~~text
Thread/request A:
  1. Load order version 23.
  2. Authorization returns Permit.
  3. Wait at test barrier.

Thread/request B:
  4. Update owner/amount/state, commit version 24.
  5. Release test barrier for A.

Thread/request A:
  6. Attempt guarded update/refund.
  7. Assert conflict/Deny and zero unauthorized provider calls.
~~~

For row-lock tests, sequencing differs: transaction B may block until A commits. Tests must state **isolation level, lock scope, involved records, and expected scheduling** rather than assuming all threads execute identically.

### Test Outcomes Are Not Just Return Codes

After denial or conflict cases, inspect:

1. **DB:** which orders/approvals/versions/tenants actually changed; out-of-scope rows must be untouched.
2. **Payment Provider:** call count, amounts, `payment_ref`, and idempotency keys.
3. **Queues and outbox:** which jobs were created, claimed, retried, or emitted before Deny.
4. **Object storage:** which reports, files, and links appeared; whether others can download them.
5. **KMS/credentials:** whether the executor used out-of-scope keys/roles.
6. **Logs/traces/DLQ:** whether PII, raw tokens, or cross-tenant data leaked.
7. **Audit:** whether user, approval, command/version, and execution outcome link cleanly.

An API returning **403** after already sending a refund to the provider **fails the test**. An app denying every request might pass negative tests yet **fail valid Permit flows**. Always run positive baseline tests too.

### Testing Scope

A finite test suite cannot prove every mutation or access path is covered. Cross-check against real architecture: code review of setters and object constructors, ORM raw/bulk SQL, network routes, role grants, producer/consumer ACLs, third-party callbacks, DB stored procedures, migrations, admin tools, legacy API versions, and configuration drift.

## 19. Hands-On Exercise: Refunds and Report Exports After Approval

### System Context

A SaaS with three tenants—A, B, and C—provides **Order Management**, **Refund Approval**, and **Report Export**:

- Orders API accepts **`RefundRequest`** from Support Portal. Users can propose refunds for orders in their tenant within granted limits.
- An independent supervisor approves refunds above limits; approvals are stored in a table.
- Orders API checks permission with **`policy.evaluate(user, order)`**, then sets **`order.is_approved = true`**.
- The API passes **the same mutable `order` object** to a job queue; a worker processes it minutes later.
- The worker reads **`payment_ref`** and **`amount`** from the job payload and calls Payment Adapter using a system-wide merchant credential.
- The ORM maps JSON directly onto entities, so requests can carry **`tenant_id`, `owner_id`, `refund_amount`, `is_approved`**.
- The connection pool uses one DB role able to read/write all tenants; a v1 API endpoint still uses raw SQL.
- Report Export checks permissions on **`ReportFilter`** in the controller, yet a helper later enriches the filter with PII fields before generating CSV.
- On PDP timeout, the worker falls back to the stored approval flag; on DB conflict, a retry branch drops the version check.
- The job queue can deliver duplicates; the provider occasionally processes a refund before dropping the response.
- Operators can edit approval records via Admin CLI and restore snapshots from other environments.

### Part A — Find Fields That Change Authorization Decisions

For **`RefundRequest`**, complete the table:

| Field | Who Proposes/Chooses? | Who Authoritatively Verifies? | Editable After Approval? |
| --- | --- | --- | --- |
| `order_id` | User proposes an ID | Orders DB + PEP per assignment/tenant | Never reuse old approval for another ID |
| `tenant_id` | Derived from resource/registry | Tenant registry/Orders DB | Never altered via client input |
| `refund_amount` | User proposes | Limit policy, order state, approval | Changes require fresh check/approval |
| `currency` | Transaction system | Order and payment provider | Never altered during execution |
| `payment_ref` | Transaction-owning system | Trusted Orders/Payment mapping | Never altered outside workflow |
| `approval_ref` | Returned by controlled workflow | Approval store/authorized approver | Valid only for exact payload/version |
| `destination` (export) | User may request allowed destination | Destination registry and field policy | Changes must be authorized |
| `order_version` | Provided by DB | DB transitions/conditional updates | Never force stale version to bypass conflicts |

State at least **six invariants** from E01–E10, adding refund-limit rules or PII restrictions for Report Export.

### Part B — Map Check/Use Paths and Mutation Points

Trace from:

~~~text
Support Portal -> Orders API -> Orders DB -> PDP
                -> Approval Store -> Command Store / Outbox
                -> Queue -> Worker -> Payment Adapter -> Provider

User -> Report API -> Policy -> Report Filter -> Worker
     -> DB -> CSV object -> Download URL

Operator -> Approval / Policy / Database / Job admin
~~~

Mark at each stage:

- **Check:** which attributes does PEP inspect, from which source, at which version?
- **Mutation:** where can request DTOs, nested objects, ORM entities, approval records, queue payloads, filters, or DB rows change?
- **Use:** which actions trigger real side effects, under which credentials, and when?
- **Controls:** what do immutable commands, approval binding, CAS/locks, executor PEP, DB grants, and object storage policies prevent?

### Part C — Fix Interfaces and Write Privileges

Replace **`setApproved()`** and **`updateAnyField()`** with intent-specific operations:

~~~text
submit_refund_request(verified_actor, trusted_order_ref, requested_amount)
approve_refund(authorized_approver, refund_request_version)
claim_and_execute_refund(verified_worker, approved_command_ref)
update_shipping_note(verified_actor, trusted_order_ref, validated_note)
submit_order_summary_export(verified_actor, verified_scope, projection)
~~~

For each interface, specify:

1. **Preconditions:** actor permissions, source of truth, resource/tenant, version/state.
2. **Postconditions:** target state of object or command.
3. **Mutability:** which fields freeze vs. which change via separate workflows.
4. **Authority:** how approval/delegation binds strictly to payload and stays valid.
5. **Side effects:** where DB updates, jobs, provider calls, or files may occur.
6. **Failures:** what must halt on conflict, timeout, or inconsistent data.

**Note:** not every class must be completely immutable; only authority-affecting fields and states **must not mutate outside defined transitions**, and authorization decisions must remain bound to executed data.

### Part D — Build a Concurrency and Idempotency Plan

Design a transaction/optimistic CAS approach:

- Every command carries approved **`resource ID`, `tenant`, `amount`, `currency`, `payment_ref`, and `order_version`**.
- Approval store prevents proposers from editing approved records; version/digest matches exact payload.
- DB conditional update claims only matching states; on mismatch, emit no provider calls.
- Outbox records persist consistently with DB state; workers claim jobs by version.
- Retries preserve the exact idempotency key and reconcile with the provider on uncertain outcomes.
- Policy/authority failures create no fallback permissions; workers run only with valid execution authority.

Then test race schedules: A authorizes then B switches tenant; two concurrent refund requests; approval altered before worker runs; duplicate job delivery; provider received command yet worker lost connection.

### Part E — Test `ReportFilter` After Permit

`ReportFilter` was initially approved for only **`order_id`, `status`, `total_amount`** in tenant A. Post-check, a helper injects **`customer_email`**, and destination changes to an external URL.

Explain:

1. Why Permit for the old projection **does not** authorize the new field.
2. How to construct an **approved projection command** from a data-owner-managed allowlist.
3. How to store source/scope/version/destination tamper-safely between controller and worker.
4. How object storage and download permissions must be checked independently.
5. Negative and positive tests proving helpers/callers cannot exceed authority.

### Part F — Compare Architectural Options

| Option | Description | Strengths | Remaining Risks/Costs |
| --- | --- | --- | --- |
| **A – Immutable DTOs only** | Freeze payload after controller check | Reduces in-memory mutation bugs | Fails on DB row/role/approval changes or direct API bypasses |
| **B – Immutable commands + state machine + DB guards** | Approval binding, CAS/transactions, executor PEP, outbox | Enforces strong end-to-end invariants | Adds schemas, transactions, conflict handling, monitoring |
| **C – B plus isolated runtimes/credentials/transaction authority** | Narrow worker/payment scopes, high-risk data isolation | Shrinks blast radius on service compromise | Increases IAM, key management, ops, and testing |

Choose an option matching your **threat model**, business needs, and operational capacity. Never assume Option C is always required, yet never assume Option A suffices when queues, DBs, and out-of-process providers exist.

**Acceptance criteria:** prove executed objects match **exact authorized targets and values**, or are denied/re-evaluated when conditions change. Zero unauthorized refunds/reports, zero privilege-expanding fallbacks, and all legitimate Permit flows work.

## 20. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-ENCAPSULATION-007 — Prevent Object Mutation After Authorization

Context:
  Orders/refund/report flows use mutable DTOs and ORM entities.
  Permission checks occur before queues/workers, race with DB updates,
  approvals use a simple boolean, and payloads can mutate post-check.
  Payment Adapter uses strong credentials; retries can duplicate calls.

Assets:
  Multi-tenant orders, refund amount/currency/payment_ref,
  approval records, report projections, recipients, and exports.

Threats:
  Users swapping tenant/order, mass assignment, aliasing,
  shallow copies with nested refs, ORM auto-flush, stale reads,
  TOCTOU, approval swapping, queue replays, direct worker paths,
  lost provider responses, policy/credential timeouts.

Invariants:
  E01-E10; never execute actions on different resources/tenants
  or altered payloads from what was approved.
  Updates verify versions/states and active authority.
  No bad side effects on conflict/timeout/credential failure.

Options:
  A. Freeze DTOs only and trust approval flags.
  B. Approved immutable commands + approval snapshot binding,
     field-level PEPs, DB conditional updates/versions, state machines.
     Workers verify authority, outbox, and idempotency.
  C. Same as B, plus isolated credentials/keys/runtimes
     for high-risk services or tenants.

Illustrative decision:
  Adopt B as baseline; evaluate C per blast radius.
  Client DTOs never map directly onto ORM entities.
  Sensitive business fields change only via domain transitions.
  Commands built from trusted data + authority, never mutable refs.
  Approvals bind resource, payload, version, expiry/approver.
  DB claims conditional on tenant/version/state.
  Jobs/workers enforce provenance and execution-time authority.
  Provider calls enforce idempotency and reconciliation.
  No global admin fallbacks or policy default-allow.

Trade-offs:
  More transaction/CAS conflicts, command store schemas,
  approval workflows, queue/outbox machinery, rechecks, and monitoring.
  Possible latency increase, snapshot storage, and ops overhead.

Residual risks:
  User/policy permissions outside DB changing mid-transaction;
  external providers outside local transactions;
  finite capability revocation windows;
  admin/control-plane privileges and uninventoried direct paths;
  already-exported data cannot be fully recalled.

Evidence:
  DFDs, effective IAM/DB grants, domain method/DTO reviews,
  tests T01-T44, CAS/transaction concurrency tests,
  approval payload integrity tests, provider/idempotency logs,
  legacy/worker/direct API audits, policy-failure tests.

Release gate:
  Valid Permit flows succeed properly.
  No post-Permit mutation causes unauthorized side effects
  across inventoried/tested paths.
  Runtime privileges restricted; unresolved paths have owners/deadlines.

Owners:
  Orders/Payments/Reporting teams, Data Owner,
  Platform, IAM/Security, Operations.
~~~

**ADRs are learning templates.** Real systems must fill in exact identities/roles, DB/ORM details, isolation levels, revocation policies, external provider semantics, data requirements, performance figures, test results, and accepted risks. Writing "use immutable objects" alone does not prove TOCTOU is eliminated.

## 21. Pre-Deployment Checklist

- [ ] Fields affecting authority/action/resource/tenant are identified and documented in security contracts.
- [ ] Request DTOs and ORM entities are separated; no arbitrary field mass assignment.
- [ ] Users cannot modify owner/tenant/approved/amount through endpoints meant only for editing notes.
- [ ] Domain layer exposes no sensitive setters outside controlled workflows.
- [ ] **Same mutable references** are never passed from authorization to executors if mutation is possible.
- [ ] Nested collections/objects have clear ownership and appropriate copies or value types.
- [ ] Approved commands carry exact required ID, tenant, action, amount, currency, `payment_ref`, projection, and destination.
- [ ] Class names like `ApprovedCommand`/`VerifiedScope` are never treated as proof of authority.
- [ ] Approvals have trusted sources, authorized approvers, payload bindings, versions, expirations, and revocation rules.
- [ ] Changing sensitive fields after approval invalidates/requires re-approval rather than reusing old Permits.
- [ ] Resource IDs/names carry versions/generations and trusted resolution if targets can swap/recycle.
- [ ] DB runtime roles are scoped per workload/tenant/object; never use owner/superuser for normal requests.
- [ ] Transactions/row locks/CAS/constraints selected per invariants and concurrency-tested.
- [ ] On CAS failure, never drop version guards or retry using broad accounts.
- [ ] Verified whether tables, policies, and data **outside locked rows** can change during execution.
- [ ] ORM auto-flush, detached entity merges, bulk updates, raw SQL, and triggers reviewed.
- [ ] Action/resource PEPs enforced across worker, internal, direct, legacy, and protected admin paths.
- [ ] Async jobs enforce provenance, authority, scope, version, expiry, and state machines.
- [ ] Self-asserted `approved=true` messages are never used as final authorization decisions.
- [ ] Queues/outbox, provider calls, idempotency, and reconciliation designed consistently.
- [ ] When PDP/DB/KMS/approval stores fail or state mismatches, no protected side effects occur.
- [ ] Permit caches and resource lookups never reuse entries across wrong principal/action/tenant/expiry.
- [ ] File/report URLs and object storage retain independent scope/TTL/ACLs after report creation.
- [ ] Control plane edits to policies/approvals/roles/credentials enforce SoD/audits commensurate with risk.
- [ ] Tests cover Permit, Deny, post-Permit mutation, aliasing, races, stale versions, replays, and timeouts.
- [ ] Tests inspect DB, providers, queues, storage, and logs **after** APIs return errors.
- [ ] ADR documents trade-offs, blast radius, evidence, limitations, and accountable owners.

## 22. Self-Assessment Questions and Conclusion

1. Why does "authorized the object" not mean every future state of that object is authorized?
2. Besides user identity, which attributes does an authorization decision bind to?
3. How does aliasing differ from shallow copying? Why can nested dicts let snapshots be mutated?
4. Does an immutable class protect against malicious code running in the same process with the same DB credentials?
5. How do you construct `RefundCommand` from a request without carrying self-claimed `tenant_id`/`approved`?
6. When might editing an unrelated field not require re-authorization? Who defines "unrelated"?
7. Why is an API exposing `canRefund()` and letting callers mutate the object before `refund()` prone to TOCTOU?
8. What bindings are missing from an approval record containing only `approved=true`?
9. Is hashing a payload enough to prove who approved it and that the approval remains valid?
10. What happens if `currency`/`payment_ref` are left out of approval binding?
11. What do transaction row locks protect, and why do they not protect roles in an IdP or external payment provider?
12. Is optimistic version CAS an authorization token? What conditions are needed beyond version?
13. Why can ORM auto-flush/mass assignment persist forbidden fields even when the controller checks edit permissions?
14. If bulk SQL bypasses optimistic locks/version hooks, how do you control that path?
15. How do you prevent races when a file path/symlink swaps between check and open?
16. Approval is granted at submission, and the worker runs hours later: which permission models apply?
17. Why is a queue payload carrying `approved=true` insufficient proof of approval?
18. When an external provider accepted a request yet timed out, why must you not blindly retry with a fresh key?
19. Which business-operation attributes should an idempotency key bind to?
20. On policy timeouts or resource version conflicts, why is falling back to admin privileges wrong?
21. A request returns 403 yet emitted an event/payment/file: does the test pass?
22. How do you prove read-only/field-level permissions cannot be turned into owner changes or PII exports?
23. Can a Permit be reused within one transaction? Which conditions must hold?
24. When should processes/DB roles/credentials be separated instead of relying solely on private fields and immutable objects?

**Remember:** **secure encapsulation means preserving the exact meaning of an authorization decision from check time all the way through actual execution**. Bind **subject–action–resource–tenant–payload–version–authority**, and prevent mutable references, ORMs, queues, approvals, or file lookups from silently altering checked data. Use **immutable commands, field-level operations, transaction/version guards, executor PEPs, and idempotency** as needed; when state no longer matches, **deny or re-check** rather than using higher privileges to push past errors. That is how effective encapsulation aligns with least privilege, secure defaults, defense in depth, and fail-secure system design.
