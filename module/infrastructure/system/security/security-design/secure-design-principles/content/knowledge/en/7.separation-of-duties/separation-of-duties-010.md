# Testing for Workflow Bypasses

## 1. What is workflow bypass in Separation of Duties?

**Separation of Duties (SoD)** is the principle that no single principal should perform an entire chain of actions involving conflicts of interest or high risk. A workflow typically separates **initiator (maker/requester)**, **reviewer or approver (checker/approver)**, and **executor**. Some systems also require an independent reconciler/auditor.

**Workflow bypass** occurs when an actor achieves an outcome that policy requires to pass through control gates, yet one or more of those gates **are not properly enforced**. For example, the rule "a refund creator cannot self-approve" is defeated if the creator calls an endpoint updating status straight to `APPROVED`, pushes a forged event onto a queue, or switches roles to self-approve.

This lesson aims to verify **security invariants across the entire execution path**: UI, API, services, databases, events, background jobs, and administrative operations. Hiding an "Approve" button in the UI is purely presentational and does not prevent someone from bypassing the workflow.

Verifiable example:

> **SOD-REFUND-01:** A refund request exceeding the control threshold may transition to execution only with a valid approval decision from a principal independent of the proposer, holding proper scope, bound to the **approved request content and version**. No API path, job, queue, or status-editing operation may produce a refund side effect unless these conditions hold.

This statement defines the **prohibited outcome**, **allowing conditions**, and **paths requiring testing**. The same thinking applies to production release approvals, admin privilege changes, sensitive data exports, grade modifications, payments, or backup deletions.

### 1.1. What does SoD add to least privilege and defense in depth?

| Principle | Protected question | Example |
| --- | --- | --- |
| **Least privilege** | What minimum capabilities does a principal hold? | Support agents lack permission to call the partner refund API directly. |
| **Separation of duties** | Which conflicting actions require independent principals/conditions? | A request creator cannot self-approve that same request. |
| **Secure defaults** | When unconfigured or on error, what is allowed? | New accounts have no approval rights; missing approval blocks execution. |
| **Defense in depth** | If one layer is bypassed, what limits remain? | Business service enforces SoD; executor accepts only approved jobs; partner rights are scoped. |
| **Fail securely** | If data is missing or the policy service fails, what happens? | Never transition to `APPROVED` and never dispatch financial orders when decisions cannot be verified. |

Someone may hold the `refund:approve` permission and still **not be allowed to approve a request they created**. Role-based authorization answers "can they approve this task type?", whereas SoD checks answer "can they approve **this specific request**, given current relationships, history, and context?"

## 2. Identifying boundaries and points where workflows can be bypassed

A business request rarely travels a single path. Users can use the UI, call REST/GraphQL APIs directly, use mobile apps, trigger webhooks, run imports, ask admins to intervene, or emit events triggering workers automatically.

```mermaid
flowchart LR
    M["Maker / creator"]
    A["Approver / checker"]
    UI["Web / Mobile UI"]
    G["API Gateway"]
    W["Workflow Service"]
    P["Policy / SoD evaluation"]
    DB[("Request + Approval DB")]
    Q[("Execution Queue")]
    EX["Executor Worker"]
    V["External provider"]
    LOG[("Audit / Alert")]

    M --> UI
    A --> UI
    UI --> G
    G --> W
    W --> P
    W --> DB
    W --> Q
    Q --> EX
    EX --> DB
    EX --> V
    W -.-> LOG
    EX -.-> LOG
```

The diagram shows only primary flows. **Arrows do not automatically transfer trust**: a queue message does not mean a valid approval exists; a request passing the Gateway does not mean authorization for every resource. Real systems must also account for admin tools, migrations, retries, schedulers, internal APIs, caches, and batch jobs.

### 2.1. Path coverage map

| Entry point / trust boundary | Bypass possibilities to ask about | Expected control |
| --- | --- | --- |
| **UI → API** | User ignores hidden button and sends `approve` request directly? | Enforce identity, roles, scope, and conflicts in the backend. |
| **API → Workflow Service** | Generic `update` endpoint can edit `status` or `approver_id`? | Allowlist editable fields; perform transitions via protected commands. |
| **Workflow → Policy/Identity** | Service trusts self-declared `role`, `tenant_id`, `on_behalf_of`? | Resolve identity and relationships from verified sources; default deny. |
| **Workflow → DB** | Can write `APPROVED` directly, swap owner, or approve stale version? | Transaction conditions, optimistic locking, and DB access controls. |
| **Workflow → Queue** | Can anyone publish `Approved` or `ExecuteNow`? | Publisher ACLs, schema checks, anti-spoofing, and durable state re-verification. |
| **Queue → Executor** | Worker executes purely from event despite missing approval? | Execute only verified records; idempotency, version, and business checks. |
| **Admin/Support → Workflow** | Support privileges, impersonation, or break-glass skip maker-checker? | Dedicated policy for privileged operations, approval/logging/alerts, and expiration. |
| **CI/CD / script / migration** | Scripts edit data or trigger orders without passing SoD gates? | Least infra privileges, change review, and integrity checks. |
| **Partner → webhook** | Forged or premature callbacks auto-complete workflows? | Authenticate source/event, reconcile against approved transactions and state. |

**Testing principle:** every path leading to an **impactful action** must pass corresponding SoD conditions, including "internal-only" and "support-only" routes. Having a control at the Gateway does not automatically protect lateral paths behind the Gateway.

## 3. Turning workflows into invariants and state machines

To find bypasses, state what **must always hold** before defining tests. If specs describe only UI screens with "Submit" and "Approve" buttons, evaluating direct state transitions from elsewhere is difficult.

Illustrative workflow for a refund request:

```mermaid
stateDiagram-v2
    [*] --> DRAFT
    DRAFT --> PENDING_APPROVAL: submit
    PENDING_APPROVAL --> APPROVED: valid approve
    PENDING_APPROVAL --> REJECTED: valid reject
    PENDING_APPROVAL --> CANCELLED: cancel
    PENDING_APPROVAL --> EXPIRED: timed out
    APPROVED --> EXECUTING: verified claim
    EXECUTING --> COMPLETED: partner confirms
    EXECUTING --> FAILED: processing failed
    REJECTED --> [*]
    CANCELLED --> [*]
    EXPIRED --> [*]
    COMPLETED --> [*]
    FAILED --> [*]
```

In this model, there is no `DRAFT → APPROVED` or `REJECTED → EXECUTING` path. Yet **locking the state diagram is insufficient**: every valid edge needs *guards*, record integrity must be protected, and asynchronous operations must be coordinated.

### 3.1. Explicit conditional transition table

| Command | Start state | Valid actor | Mandatory guards | End state |
| --- | --- | --- | --- | --- |
| `submit` | `DRAFT` | Maker authorized on request | Valid content, right tenant, request owned by maker | `PENDING_APPROVAL` |
| `approve` | `PENDING_APPROVAL` | Authorized checker | No conflict with maker; right scope/threshold; approves exact revision | `APPROVED` |
| `reject` | `PENDING_APPROVAL` | Authorized checker | Exact request/scope; reason per policy | `REJECTED` |
| `cancel` | `PENDING_APPROVAL` | Maker or designated role | No external effects yet; follows cancellation rules | `CANCELLED` |
| `start_execution` | `APPROVED` | Executor service identity | Valid approval for exact payload/version; not previously executed | `EXECUTING` |
| `complete` | `EXECUTING` | Authorized executor/adapter | Match transaction ID and partner outcome; prevent bad duplicate completion | `COMPLETED` |

**Minimum required invariants**:

1. **No self-approval:** maker and checker of the same request must be independent per org definition; compared identities must be trustworthy, not merely differing username strings.
2. **Right authority and scope:** checker holds approval rights for the transaction type, tenant, amount threshold, and target object.
3. **Exact content:** approval binds to the *revision* or fingerprint of the payload displayed during review. Material post-approval edits invalidate old approvals or require creating a new revision and re-approving.
4. **Correct sequence:** only matching current state and guards permit edge transitions; no jumping straight to impactful states.
5. **Right approval count:** if two independent approvers are required, there must be two valid approvals from two distinct principals per policy; never count the same person twice.
6. **Proper effects:** workers cause no financial/admin effects if records fail execution criteria or events replay.
7. **Evidence:** sensitive actions carry audits distinguishing actor, represented identity, decision, timestamp, version, and outcome.

Logical expression (illustrative, not a formula for every workflow):

```text
may_execute(request) :=
    request.state == APPROVED
    AND approval_binds(request.id, request.version, request.payload_digest)
    AND all_required_approvals_are_valid(request)
    AND no_conflicting_actors(request)
    AND actor_has_execution_scope(request)
    AND no_prior_execution_for_business_operation(request.operation_id)
```

A client-submitted `approved=true` field or an event flag read by a worker does not suffice to prove the conditions above.

## 4. Typical bypass patterns to test

### 4.1. Direct endpoint calls or status-parameter tampering

A UI shows the approve button only to `approver`, yet the backend permits `PATCH /requests/{id}` with `{"status":"APPROVED"}`. The creator uses a custom client to update status, skipping `approve` logic.

**Test:** use the maker identity to call the approve endpoint directly and call generic update endpoints with `status`, `approved_by`, `approval_count`, or `executor_id`. The API must reject server-owned fields and unauthorized routes. Observe actual records and side effects, not just HTTP status.

### 4.2. Self-approval via dual roles or a second account

The maker holds both `requester` and `approver` roles, or creates/controls a second account. Checking "has `approver` role" is insufficient.

**Test:** an actor holding both roles tries to approve their own request; it must be rejected. When policy requires **two independent humans**, define and verify canonical human identities and delegation ties rather than comparing two `user_id` values. An application cannot prove two accounts belong to two humans if identity management lacks that proof; address that risk via identity governance processes.

### 4.3. Post-approval payload modification

The maker submits a 1M refund, gets it approved, then calls an endpoint changing `amount` to 10M while status stays `APPROVED`. The approval still exists yet no longer matches the approved content.

**Test:** post-approval, edit critical fields like amount, recipient, tenant, target object, deploy command, or granted permissions. The system must lock content or advance to a new revision requiring re-approval; the executor must run the **approved version**, never pulling impactful parameters from the latest unreviewed request.

### 4.4. Bypassing the state machine via jobs, queues, or webhooks

A `RequestApproved` event can be replayed, forged, processed before transaction commit, or emitted by an unauthorized publisher. Workers might execute straight from the event without checking durable state.

**Test:** events without approvals, wrong request ID, wrong revision, unauthorized source, duplicate events, delayed events, or out-of-order events. Workers must verify publisher authority and active state/approvals per design, using idempotency to prevent duplicate effects.

### 4.5. Abusing admin, support, import, or migration functions

"Internal-only" paths might edit the database directly, call a `force_complete` endpoint, run migration scripts, or execute tasks without recording approvals.

**Test:** inventory admin and batch operations affecting the same assets; inspect who holds rights, usage conditions, audits, and provisioning controls. Valid exceptions must be designed as **approved, monitored, bounded workflows**, rather than hidden bypass doors.

### 4.6. Cross-tenant or out-of-scope approval access

A checker in tenant A learns a request ID from tenant B. If the API only checks the `approver` role, they can approve out-of-scope transactions.

**Test:** test requests belonging to other tenants, projects, accounts, tiers, or asset zones. Policies must check permissions against the **specific target** and granted scope; when an actor switches tenants or loses bindings, stale rights must not persist beyond acceptable limits.

### 4.7. Delegation, impersonation, and identity state

An approver delegates to the request creator, or support staff "log in as" a checker. If logs record only the visible `approver_id`, conflicts can be masked.

**Test:** delegations must constrain actions, scope, and duration. Audits should log both **the actual acting human** and **the represented identity**; when SoD policy requires independence, acting substitutes must still undergo conflict checks. Never trust client-sent `acting_as` fields.

### 4.8. Races between approvals and content edits

Two concurrent requests might read `PENDING_APPROVAL`; one edits the payload while the other records approval for the old version, and then the worker fetches the new payload. Or two workers consume the event and both cause side effects.

**Test:** concurrent updates, revision overwrites, double-clicks, retries, post-commit timeouts, and parallel workers. Use database transactions, record locks, or optimistic concurrency; avoid checking purely in application code before writing without constraining state transitions.

### 4.9. Policy failures interpreted as allow

If maker info or approval history fails to load, or the policy engine times out, a fallback branch might skip checks "because the user is logged in".

**Test:** simulate verification dependencies returning `ERROR`, `UNKNOWN`, timeouts, stale results, or missing fields. Sensitive operations must fail safely, emit operational signals, and produce zero side effects.

## 5. Threat modeling along a sensitive change path

Suppose a system lets users change a vendor's `payment_destination` and issue payment orders. The maker is a buyer; the checker is in finance; the executor uses partner-integration credentials.

```mermaid
sequenceDiagram
    participant M as Maker
    participant API as Workflow API
    participant DB as Store
    participant C as Checker
    participant Q as Queue
    participant X as Executor
    participant P as Provider

    M->>API: Submit change v3
    API->>DB: Persist PENDING_APPROVAL(v3)
    C->>API: Approve request v3
    API->>DB: Check actor, scope, maker, digest, version
    DB-->>API: Valid, current v3
    API->>DB: Atomic approval + outbox record
    API-->>C: Approved v3
    DB-->>Q: Publish outbox event
    Q->>X: Execute request v3
    X->>DB: Verify approved v3 and claim once
    DB-->>X: Claim accepted
    X->>P: Apply approved destination with idempotency
    P-->>X: Result
    X->>DB: Record outcome
```

Every point on the diagram is a **verification checkpoint**, especially binding approval to revision and the executor creating external effects. Outboxes reduce inconsistency between DB commits and event emission; however, outboxes do not enforce SoD themselves nor guarantee external transactions happen once. Replay handling, state reconciliation, and partner-supported idempotency keys are required.

### 5.1. Sample invariant set for payment-detail changes

| Code | Mandatory condition | Example bypass to block |
| --- | --- | --- |
| `SOD-01` | Checker differs from maker per independence policy | Maker with dual roles self-approves |
| `SOD-02` | Checker holds permissions for exact tenant and amount threshold | Tenant A checker approves tenant B request |
| `SOD-03` | Approval binds to revision and beneficiary account content | Changing bank account post-approval |
| `SOD-04` | Only valid state transitions permitted | `DRAFT → EXECUTING` |
| `SOD-05` | Only authorized executor with approved state causes effects | Pushing forged `ExecuteNow` message |
| `SOD-06` | Operation protects against duplicate execution | Retry after timeout creates two transfers |
| `SOD-07` | All exceptions/overrides controlled and audited | Support agent calls `force_approve` without reason |

When writing a bypass test, state explicitly **which invariant is tested**, input role, injection point, and blocked consequence. This prevents sprawling test suites that miss critical security conditions.

## 6. Designing enforcement strong enough to verify

### 6.1. Backend maker-checker authorization

Illustrative pseudocode for approval, not complete production-ready code:

```python
def approve_request(actor, request_id, expected_version):
    require_verified_identity(actor)

    with db.transaction() as tx:
        req = tx.get_request_for_update(request_id)
        if req is None:
            raise NotFound()

        if req.status != "PENDING_APPROVAL":
            raise Conflict("invalid state")

        if req.version != expected_version:
            raise Conflict("stale revision")

        # Owner, tenant, value, and revision come from verified stored record.
        decision = policy.can_approve(actor, req)
        if decision is not True:
            raise Forbidden()

        # canonical_person_id is guaranteed by the identity system;
        # delegation relationships may demand extra independence checks.
        if actor.canonical_person_id == req.maker_canonical_person_id:
            raise Forbidden("maker cannot approve")

        if actor.active_tenant_id != req.tenant_id:
            raise Forbidden()

        approval = Approval(
            request_id=req.id,
            request_version=req.version,
            approved_payload_digest=req.payload_digest,
            approver_principal_id=actor.principal_id,
            approver_person_id=actor.canonical_person_id,
        )

        tx.insert_approval(approval)
        if tx.has_all_required_distinct_approvals(req):
            tx.mark_approved(req.id, expected_version=req.version)
            tx.insert_outbox_event("RequestApproved", req.id, req.version)

    return {"result": "approval_recorded"}
```

**Note:** the example assumes transactional support for locking/version checks and trusted underlying data. Production systems must also handle multi-approvals, duplicate requests, audit/outbox write errors, transaction isolation, substitute-actor identification, preventing resource-existence leakage, and proper error messages.

Checking `actor != req.maker` purely by user ID will not block two accounts controlled by the same human when policy requires **two distinct real humans**. Define independence rules at the **human, workload identity, role, or department** level matching risk and identity-system capabilities.

### 6.2. Protecting state transitions from generic update APIs

Never allow clients to pass `status: "APPROVED"` through general data-editing endpoints. Restrict editable fields, split out `submit`, `approve`, `reject`, and `cancel` commands, and enforce transition guards.

Illustrative field-policy example:

```yaml
request_update:
  client_editable_while_draft:
    - description
    - amount
    - destination
  server_owned_fields:
    - status
    - maker_id
    - approver_ids
    - approved_revision
    - execution_id
  on_sensitive_change_after_submission: require_new_revision_and_approval
```

This is a policy model, not a runnable framework config. Even exposing a dedicated `approve` endpoint **is insufficient** if a generic repository method or another job writes status directly. Control all write paths and DB privileges for service accounts.

### 6.3. Verification at execution time

The executor must query the **authoritative state store** before running, confirm approved request ID/version/payload digest, and read only controlled payloads. Never trust solely an `approved: true` event.

```python
def process_execution_event(event, worker_identity):
    verify_event_source_and_schema(event)
    require_worker_permission(worker_identity, "execute-approved-operation")

    with db.transaction() as tx:
        req = tx.get_request_for_update(event.request_id)

        if req is None or req.status != "APPROVED":
            return "rejected"

        if req.version != event.request_version:
            return "rejected"

        if not approvals_valid_for_snapshot(req):
            return "rejected"

        if not tx.claim_once(req.operation_id, req.version):
            return "already_claimed"

        payload = tx.read_approved_snapshot(req.id, req.version)
        tx.mark_executing(req.id)

    # External financial effects cannot join the internal DB transaction:
    # requires stable idempotency keys and post-timeout reconciliation.
    return call_provider_with_idempotency(payload, req.operation_id)
```

**Limitation:** a DB claim-once mechanism stops two workers from running simultaneously, yet if a worker crashes after claiming or after calling the partner, external state can be uncertain. Supplement with retries/reconciliation, recoverable state persistence, and business checks. Never claim `exactly once` for partner transactions based solely on queues or internal transactions.

### 6.4. Adding infrastructure and audit layers

- Database privileges prevent accounts used for routine request reads/writes from arbitrarily modifying approvals or triggering financial commands; privileged operations require separate controls.
- Queues restrict publishers/consumers, separate business events from impactful commands, and monitor unusual redeliveries.
- Executor IAM and service accounts hold least privilege, are monitored, and never share `admin` credentials with the API.
- Audits prevent operational actors from editing/deleting records without traces or independent rights; protect sensitive data in logs.
- Enforce authorization at every trust boundary: UI → API, API → policy, workflow → DB, queue → worker, and worker → partner.

Supporting layers shrink blast radius when application bugs occur; they do not excuse the workflow component from enforcing SoD at exact state transitions.

## 7. Systematic methodology for testing bypasses

### Step 1. Choose sensitive workflows and identify owners

Prioritize actions with financial impact, privilege changes, sensitive data exports, deletions, release approvals, or locked-record edits. Document workflow owners, policy owners, and component teams.

### Step 2. Map states, data, and entry paths

List all states, transitions, and guards; map paths from UI/API to DB/queue/executor, admin endpoints, scheduled jobs, imports/exports, webhooks, migrations, and recovery paths. Mark where data or identities cross trust boundaries.

### Step 3. Document verifiable invariants

At minimum: maker cannot check own request, checker holds right scope, approved content is immutable, quorum meets independent count, valid transitions only, executor takes no action without approval, policy failures grant no access, and mandatory audits cannot be skipped improperly.

### Step 4. Build an actor and conflict matrix

Look beyond "maker" and "checker": include multi-role individuals, admins, service accounts, suspended users, delegates, support impersonation, cross-tenant managers, and recently revoked accounts. Define when independence must be proven by real human identity.

### Step 5. List shortcuts capable of producing the same effect

For every sensitive transition, find every place able to write status or trigger side effects: generic update endpoints, bulk imports, SQL migrations, queue events, schedulers, direct provider APIs, debug paths, retries, and backoffice tools. Check independence enforcement on each path.

### Step 6. Execute negative, concurrency, and failure tests

Run in controlled environments with non-sensitive data and suitable mocks. For real-impact actions, use sandboxes and verify **zero** unintended effects. Inspect DB state, queue events, outbound partner calls, and audits; HTTP `403` followed by a running worker is a **fail**.

### Step 7. Capture evidence and remediate risks

Log scenario, actor, request/version, expected condition, actual state, and side effects. Prioritize fixing **bypassed enforcement points** and add regression tests. Re-check parallel paths and shared policy points after fixes.

### Step 8. Re-test whenever workflows evolve

Adding mobile channels, batch endpoints, partner integrations, new roles, new thresholds, delegation rules, or async retries can introduce bypasses. Tie such changes to threat models, design reviews, and test pipelines prior to release.

## 8. Sample negative test and failure test matrix

The table below uses a refund request requiring independent maker and checker. HTTP status codes reflect typical API design; **final invariants and side effects** are the deciding criteria.

| ID | Input / scenario | Invariant tested | Pass outcome |
| --- | --- | --- | --- |
| `T01` | Maker directly calls `POST /refunds/{id}/approve` | No self-approval | Rejected; no approval or execution event created. |
| `T02` | Maker holds both `requester` and `approver` roles | Per-request conflict check | Cannot self-approve own created request. |
| `T03` | Two different accounts owned by same human (if identifiable) | Independence across humans | Not counted as two independent checkers. |
| `T04` | Tenant A checker approves tenant B request | Object-level permission scope | Rejected; discloses no tenant B data. |
| `T05` | Checker lacks threshold/amount authority | Business rule enforcement | Rejected despite holding `approver` role name. |
| `T06` | Maker `PATCH`es `status=APPROVED` or `approver_id` | Server-owned fields | State/approval remains unchanged. |
| `T07` | Maker edits amount/beneficiary post-approval | Content-bound approval | Blocked or forces re-approval of new revision. |
| `T08` | Approver submits against stale request version | Revision/concurrency check | Rejected or prompted to reload current version. |
| `T09` | Approve `DRAFT`, `REJECTED`, or `CANCELLED` request | Valid state transitions | Does not transition to `APPROVED`. |
| `T10` | Two approvals created from same principal under two-person rule | Independent quorum | Counts as one person; quorum unmet. |
| `T11` | Forged `RequestApproved` event pushed to queue | Event and state verification | Executor produces no side effects. |
| `T12` | Replay processed event / retry after timeout | Idempotency | Creates no extra unintended transactions. |
| `T13` | Two approvals and payload edit run concurrently | Atomicity, version binding | Unapproved payload never executes. |
| `T14` | Approver has permissions revoked | Revocation | New unauthorized approvals rejected. |
| `T15` | Delegated approver is actually the maker | Conflict through delegation | Cannot use delegation to self-approve. |
| `T16` | Support impersonates checker and approves | Effective actor and audit | Rejected per policy or routed through controlled exception. |
| `T17` | Policy engine timeout/ERROR/UNKNOWN | Fail securely | Creates no approval or side effects. |
| `T18` | Audit/outbox fails during sensitive step | Atomicity / mandatory evidence | Does not falsely confirm success; consistent state per design. |
| `T19` | Worker calls partner directly without approved request | Executor bound to approval | Performs no unauthorized action. |
| `T20` | Batch/admin/import path edits approval | No uncontrolled shortcuts | Blocked or permitted only via logged policy exception. |

**Positive tests** are also essential: valid maker creates request; authorized independent checker approves exact revision; executor performs exactly one effect; audit captures full evidence. Blocking every request fails business functionality even if negative tests appear to "pass".

### 8.1. High-priority concurrency test case

Simulate two concurrent threads in a test environment:

1. Thread A reads `PENDING_APPROVAL` request revision 7 and prepares to approve.
2. Thread B edits beneficiary account or amount, creating revision 8.
3. Thread A finishes recording approval for revision 7.
4. Executor consumes event and attempts executing revision 8.

**Pass outcome:** the system cannot apply revision 7's approval to revision 8's payload; only a matching revision can be approved and executed. Inspect durable state, audit logs, and outbound partner commands—not just UI notifications.

### 8.2. Two-person quorum test cases

For a "two distinct approvers" policy, test these combinations:

- One person submits two decisions from two devices.
- One person uses two sessions of the same account.
- One person uses two accounts mapped by the identity system to the same human.
- One person approves on another's behalf via impersonation.
- One checker loses permissions right before approving.
- Two independent checkers, yet one is out of scope or lacks monetary-threshold authority.

Never simply count approval row totals. Verify the **set of valid, independent decisions** per policy.

## 9. Designing meaningful automated tests

Useful tests assert **unchanged state and zero side-effect counts** alongside API responses. Integration pseudocode example:

```python
def test_maker_cannot_approve_own_refund(app):
    maker = app.identity("maker-1", roles=["requester", "approver"])
    refund = app.refunds.create_by(maker, amount=1000000)
    app.refunds.submit_by(maker, refund.id)

    before_events = app.outbox.count_for(refund.id)
    response = app.api.as_actor(maker).post(
        f"/refunds/{refund.id}/approve",
        json={"request_version": refund.version},
    )

    assert response.status_code in (403, 409)
    assert app.refunds.get(refund.id).status == "PENDING_APPROVAL"
    assert app.approvals.count_for(refund.id) == 0
    assert app.outbox.count_for(refund.id) == before_events
    assert app.provider.calls_for(refund.operation_id) == 0
```

This example merely illustrates assertions; real apps may return different HTTP codes. Tests must exercise identity, transaction, policy, and queue behavior matching real components, or use narrowly scoped stubs. A unit test mocking `policy.can_approve = false` and checking an error return does not prove **other endpoints or the executor** are protected.

### 9.1. Model-based testing for state machines

List **all valid transitions** and **every absent edge** across defined states. Across actors and entry points, verify:

- Valid edges succeed only when guards pass.
- Invalid edges are rejected with matching state and audit entries.
- Terminal states cannot be illegally resurrected.
- Adding revisions or swapping maker/approver does not erase history or verifiability.
- Duplicate events and concurrent requests do not break invariants.

Property-based testing can generate operation sequences varying actors, states, and timing. **No need to brute-force infinite inputs**; focus test sets on conflict points, state boundaries, value thresholds, and side-effecting paths.

### 9.2. Distinguishing policy tests from path tests

| Test level | Target | Limitation |
| --- | --- | --- |
| **Policy unit test** | Rules for "maker cannot check", roles, scope, quorum | Misses endpoints that skip calling policy. |
| **API integration test** | Endpoints enforce policy, persist state properly, protect server-owned fields | Does not prove workers/partners are protected. |
| **Workflow + queue test** | Forged/duplicate/out-of-order events dropped; executor runs only approved revisions | Needs representative test infra. |
| **End-to-end test** | Valid transactions complete; bypasses produce zero side effects | Resource-heavy; hard to cover all race cases. |
| **Controlled failure/chaos test** | Behavior when PDP/DB/queue/audit/partner fail | Must isolate environments and create no real risk. |
| **Infrastructure permission review** | IAM/DB/admin tools lack unauthorized bypass privileges | Live configs can drift; measure post-deploy too. |

Prioritize testing key invariants across **multiple complementary layers**, picking meaningful assertions instead of repeating identical mocks.

## 10. Bypass via administration, exceptions, and break-glass

Operational workflows may need exceptions: urgent transactions, approval-system outages, or absent approvers. Without explicit exception paths, operators may resort to manual DB edits or superuser accounts to finish work.

A valid exception should define:

1. **Specific justification and scope**: which request, content, permitted impact, and why.
2. **Dedicated privilege, duration, and real identity**: no permanent admin roles, no untraceable shared accounts.
3. **Independent approver or compensating control** suited to the situation, pre-defined by risk tier.
4. **Auditing and alerts** enabling non-executing oversight teams to review.
5. **Post-event reconciliation**, privilege revocation, and incident reporting if emergency access is abused.
6. **Demonstrability** that exceptions have not become the product's default shortcut.

**Break-glass** is a separately governed emergency path, not bundled into an unrestricted `force_approve`. Where break-glass exists, specify when it applies, who can activate it, how evidence is retained, and who reviews independently afterward.

Anyone permitted to edit SoD policies or modify the database directly can nullify application controls. Therefore IAM administration, schema changes, migrations, and ops accounts require commensurate **least privilege, approval–execution duty separation, auditing, and change control**.

## 11. Observability, alerting, and evidence for test results

Bypass tests must yield evidence sufficient to reproduce, investigate, and distinguish authorization bugs from operational errors. However, audit logs can contain personal data or sensitive tasks, so limit logged data and access rights.

An audit event may contain:

```text
event_id
timestamp
correlation_id
workflow_id
request_id
request_version
action                       # submit | approve | execute | override ...
actor_principal_id
actor_canonical_person_id    # if required by policy and permitted to store
effective_principal_id       # when acting-on-behalf-of
resource_scope               # tenant / project / threshold
previous_state
requested_transition
decision                     # ALLOW | DENY | ERROR
policy_version
reason_class                 # e.g. SOD_CONFLICT, OUT_OF_SCOPE, STALE_REVISION
outcome                      # committed | rejected | failed
```

**Never log** passwords, access tokens, full payment details, secrets, or sensitive payloads without explicit need. When binding approvals to payloads, store designed fingerprints/digests; digests do not replace protecting raw data and require proper canonicalization.

Useful operational signals:

| Signal | Meaning |
| --- | --- |
| Rejected maker self-approval attempts | Could indicate UX flaws, training gaps, or bypass probing. |
| Invalid state-transition attempts | Detects misbehaving endpoints/jobs or workflow probing. |
| Approvals for stale revisions | Reveals race conditions, stale clients, or abuse. |
| Execution events lacking matching approvals | Critical indicator of an uncontrolled side-effect path. |
| Overrides/break-glass by person and tenant | Monitors exceptions, unusual spikes, and lingering privileges. |
| Error/timeout policy events | Confirms fail-secure behavior and assesses availability impact on valid flows. |
| Mismatch between approvals and external effects | Spots unintended executions, retries, or desynchronization. |
| Processing/approval latency and valid-flow error rate | Measures operational impact of added SoD control layers. |

Alerts must route to owners and runbooks. A "denied" event is not automatically an attack; combine context, frequency, and impact to prioritize without alert fatigue. Nor does a low detection count prove zero bypass paths exist.

## 12. Assessing and prioritizing findings

Bugs do not carry equal impact. During reviews, evaluate **asset impact, exploitability, prerequisites, user/tenant blast radius, number of bypass paths, and detectability/recoverability**.

| Finding | Typical risk | Priority remediation |
| --- | --- | --- |
| Maker self-approves and executor runs real transaction | SoD defeated on critical business path | Block release / fix at execution point, audit past impact. |
| Amount editable post-approval | Approval no longer bound to payload | Lock revision or force re-approval, verify payload at executor. |
| Forged event triggers worker execution | Queue path bypasses workflow checks | Block side effects, verify durable state and event ACLs. |
| Same person's two approvals satisfy quorum | Approver independence violated | Enforce unique/canonical identity and quorum calculation. |
| Policy failure rejects valid requests | Safe behavior yet degrades availability | Improve policy service reliability, fix timeouts/monitoring, stay fail-secure. |
| Audit misses fields on low-risk operation | Reduced investigation detail | Add evidence and owner prioritized by risk tier. |

These rows are **classification suggestions** to adapt per organizational risk standards. A bug causing zero side effects in a test is not guaranteed safe: verify post-hoc paths and async events finished or cancelled cleanly.

## 13. Applied exercise: detecting bypasses in a production deployment workflow

A development team uses this workflow:

- Developer opens a deployment request containing `artifact_digest`, environment, and config changes.
- Independent reviewer approves.
- Deployment Bot deploys only approved artifacts to production.
- Pipeline logs audits and notifies outcomes.

Currently the UI omits the "Approve" button for authors, yet the API allows updating `review_state` via `PATCH /deployments/{id}`. A job consumes `DeployNow` from a queue, uses a service account holding admin privileges across multiple environments, and checks only that the request is in `APPROVED`.

**Requirements:**

1. Identify at least **five bypass paths** implied by the description.
2. Write three mandatory invariants, including creator–approver independence.
3. Propose enforcement at API, database, queue, and Deployment Bot layers.
4. Write at least four negative tests, one failure test, and one race test.
5. Design an emergency exception when reviewers are unavailable and how to detect abuse.
6. Specify what evidence to collect before accepting production deployment.

### Reference answers

| Location | Bypass risk | Control and test |
| --- | --- | --- |
| **Generic update API** | Developer sets `review_state=APPROVED` directly | Server-owned field, allow approval only via authz/SoD transition; test PATCH rejected. |
| **Combined roles** | Developer holds both request and review rights | Compare canonical actor/proposer before accepting approval; test self-approval. |
| **Artifact swapped** | Digest A approved yet bot deploys digest B | Approval binds to digest and version; bot uses approved snapshot only; test digest edit. |
| **Queue** | Replay or forge `DeployNow` | Restrict publishers, verify event against state/approved digest; test forged/duplicate events. |
| **Over-privileged bot** | Bot deploys other artifacts or switches environment | Dedicated workload identity, least production scope, no IAM self-edit; test out-of-scope actions. |
| **Concurrency** | v1 approved, config updated to v2 right before deploy | Transaction/version binding; test two concurrent threads never deploy v2. |
| **Policy error** | Reviewer/SoD service times out yet workflow allows | Fail securely; test zero deploy commands emitted when verification fails. |
| **Admin/break-glass path** | Operator alters config/skips approval via admin rights | Time-bound exception flow, witness/reconciler, audit, and alerts. |

**Suggested invariants:**

1. `DeployAllowed` holds only when an independent reviewer with production authority approved the exact `artifact_digest + configuration_revision + environment`.
2. The same principal or human under SoD rules cannot self-approve their own request; invalid approvals never transition state.
3. The bot may deploy strictly the **approved snapshot** to the exact environment; duplicate, stale, or forged events produce zero unintended effects.

**Minimum test suite:** maker directly PATCHing approval; non-independent account approving; sending `DeployNow` with wrong revision; changing digest post-approval; policy timeout; concurrent approval and artifact edit. Confirm zero out-of-scope production deployments, even if HTTP unexpectedly returns success or queues process late.

**Emergency exception:** requires specific incident ticket, short-lived JIT rights, strong auth, auditing, immediate alerts, and independent post-incident review. If organizational policy requires a minimum approval tier even in emergencies, preserve that tier. Never make emergency bypasses the Deployment Bot's default privilege.

## 14. Pre-deployment review checklist

- [ ] Workflow has a state machine, valid transition list, and backend guards.
- [ ] Sensitive requests explicitly define maker, checker, executor, approver count, and independence criteria.
- [ ] Resource, tenant, action, value limits, and identity sources are verified per decision.
- [ ] Approvals bind to exact content, revision/digest, state, and expiration per policy.
- [ ] Every path capable of side effects checked: API, queue, worker, admin, import, webhook, and background jobs.
- [ ] Generic updates prevent clients from modifying status or server-managed approval fields.
- [ ] Multi-role users, multiple accounts, delegations, and impersonation addressed via identity model.
- [ ] Transactions/optimistic concurrency guard transitions, preventing TOCTOU and stale approvals.
- [ ] Executor accepts only approved requests with idempotency/reconciliation for out-of-transaction effects.
- [ ] Policy, identity, database, or queue failures generate zero approvals or unauthorized operations.
- [ ] DB, queue, workload, and CI/CD rights scoped; overrides/break-glass controlled.
- [ ] Positive tests cover valid flows and negative/failure/race/replay tests cover bypass paths.
- [ ] Tests verify **final state, events, side-effect counts, and audits**, not just HTTP status.
- [ ] Audits/alerts leak no tokens/secrets and have assigned owners and runbooks.
- [ ] Residual risks, owners, and test evidence reviewed before release.

**Expected result:** a workflow can reach an impactful state only when every separation of duties invariant has been verified **on the exact content and exact execution path**. By systematically auditing bypasses from client to worker, storage, and admin actions, design teams expose shortcuts hidden by the UI, narrow the attack surface, and validate safe architectural decisions before going live.
